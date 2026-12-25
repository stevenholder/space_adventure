// Command meshload measures one game server under load (docs/SERVER-MESH.md,
// #254). It never runs in production.
//
//	meshload -url ws://127.0.0.1:18400/ws -metrics http://127.0.0.1:18401/metrics -n 32
//	meshload cross -url ws://127.0.0.1:18400/ws -db postgres://… -n 32 -crossings 1000
//	meshload line -url ws://127.0.0.1:18400/ws -n 1000
//	meshload relay -listen 127.0.0.1:18410 -to ws://127.0.0.1:18400/ws
//
// The bots join as guests (SA_GUESTS=1), each from its own claimed address:
// the server's per-address limits are for players, and one machine plays them
// all here. Both only work on a server with nothing in front of it.
package main

import (
	"bytes"
	"context"
	"encoding/binary"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"math"
	"math/rand"
	"net"
	"net/http"
	"net/url"
	"os"
	"slices"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"github.com/gorilla/websocket"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

const tickHz = 20

// mixes is what the bots do. Every mix sends one input per tick, like a
// client does.
var mixes = map[string]string{
	"crowd":  "walk about within a few metres of the landing area",
	"spread": "sprint away from it, each on a heading of its own",
	"fight":  "crowd, with the rifle out and firing (needs SA_START to seed one)",
	"storm":  "crowd, and a quarter of the bots reconnect every five seconds",
}

func main() {
	run := runLoad
	args := os.Args[1:]
	if len(args) > 0 && args[0] == "relay" {
		run, args = runRelay, args[1:]
	} else if len(args) > 0 && args[0] == "cross" {
		run, args = runCross, args[1:]
	} else if len(args) > 0 && args[0] == "line" {
		run, args = runLine, args[1:]
	}
	if err := run(args); err != nil {
		fmt.Fprintln(os.Stderr, "meshload:", err)
		os.Exit(1)
	}
}

// load is one run's shared state. Samples count only while measuring.
type load struct {
	url, run, mix string
	seed          int64
	measuring     atomic.Bool

	joined, bytes, snaps, skipped, shots, refused, dropped atomic.Int64

	mu    sync.Mutex
	rtt   []float64 // ms: ping to pong, through the client's own queue
	gap   []float64 // ms: between two snapshots of one connection
	joins []float64 // ms: dial to the first snapshot holding our own body
}

func (l *load) sample(to *[]float64, ms float64) {
	l.mu.Lock()
	*to = append(*to, ms)
	l.mu.Unlock()
}

type quantiles struct {
	N             int
	P50, P95, P99 float64
	Max           float64
}

func quantile(v []float64) quantiles {
	if len(v) == 0 {
		return quantiles{}
	}
	slices.Sort(v)
	at := func(q float64) float64 { return round(v[min(len(v)-1, int(q*float64(len(v))))]) }
	return quantiles{len(v), at(.5), at(.95), at(.99), round(v[len(v)-1])}
}

func round(v float64) float64 { return math.Round(v*1000) / 1000 }

func runLoad(args []string) error {
	fs := flag.NewFlagSet("meshload", flag.ContinueOnError)
	target := fs.String("url", "", "game server, ws://host:port/ws")
	metrics := fs.String("metrics", "", "its metrics page, http://host:port/metrics")
	n := fs.Int("n", 2, "clients")
	mix := fs.String("mix", "crowd", "crowd, spread, fight or storm")
	dur := fs.Duration("dur", time.Minute, "measured time, after the warm-up")
	warm := fs.Duration("warmup", 5*time.Second, "time between the last join and the measurement")
	seed := fs.Int64("seed", 1, "seed of the bots' choices")
	label := fs.String("label", "", "copied into the report")
	delta := fs.Bool("delta", true, "ask for snapshots that carry only what changed, as the game does")
	remote := fs.Bool("remote", false, "allow a target that is not loopback: only a throwaway namespace of your own")
	if err := fs.Parse(args); err != nil {
		return err
	}
	if mixes[*mix] == "" {
		return fmt.Errorf("unknown mix %q", *mix)
	}
	if err := safeTarget(*target, *remote); err != nil {
		return err
	}

	if *delta {
		*target += "?delta=1"
	}
	l := &load{url: *target, run: fmt.Sprintf("meshload-%d", time.Now().UnixNano()), mix: *mix, seed: *seed}
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	var wg sync.WaitGroup
	for i := range *n {
		wg.Go(func() { l.bot(ctx, i) })
		time.Sleep(20 * time.Millisecond)
	}
	for wait := time.Now(); l.joined.Load() < int64(*n); time.Sleep(20 * time.Millisecond) {
		if time.Since(wait) > 30*time.Second {
			return fmt.Errorf("%d of %d clients joined in 30 s", l.joined.Load(), *n)
		}
	}
	time.Sleep(*warm)

	before, err := scrape(*metrics)
	if err != nil {
		return err
	}
	l.measuring.Store(true)
	start := time.Now()
	time.Sleep(*dur)
	l.measuring.Store(false)
	secs := time.Since(start).Seconds()
	after, err := scrape(*metrics)
	if err != nil {
		return err
	}
	cancel()
	wg.Wait()

	out := map[string]any{
		"label": *label, "clients": *n, "mix": *mix, "seconds": round(secs), "seed": *seed,
		"rtt_ms": quantile(l.rtt), "snapshot_gap_ms": quantile(l.gap),
		"egress_kib_per_s_per_client": round(float64(l.bytes.Load()) / 1024 / secs / float64(*n)),
		"snapshots_skipped_pct":       round(100 * float64(l.skipped.Load()) / float64(max(1, l.snaps.Load()+l.skipped.Load()))),
		"connections_lost":            l.dropped.Load(),
	}
	if *mix == "fight" {
		out["shots_per_s"] = round(float64(l.shots.Load()) / secs)
	}
	if *mix == "storm" {
		out["rejoin_ms"] = quantile(l.joins)
		out["rejoin_refused_seated"] = l.refused.Load()
	}
	if after != nil {
		out["server"] = serverReport(before, after, secs)
	}
	enc := json.NewEncoder(os.Stdout)
	return enc.Encode(out)
}

// safeTarget is a guard, not a formality: the bots write rows and open many
// sockets.
func safeTarget(target string, remote bool) error {
	u, err := url.Parse(target)
	if err != nil || u.Hostname() == "" || !remote && !local(u.Hostname()) {
		return fmt.Errorf("-url must be a loopback address, not %q", target)
	}
	if u.Port() == "18080" {
		return errors.New("port 18080 belongs to the kind cluster")
	}
	h := u.Hostname()
	if strings.HasSuffix(h, "sunwarddivide.com") || strings.HasSuffix(h+".", ".space-adventure.") || strings.Contains(h, ".space-adventure.svc") || u.Scheme == "wss" {
		return errors.New("never against the public game")
	}
	return nil
}

func local(host string) bool {
	ip := net.ParseIP(host)
	return host == "localhost" || ip != nil && ip.IsLoopback()
}

// errSeated is close 4001: the last connection's seat is not free yet.
var errSeated = errors.New("already playing")

// bot plays one client until ctx ends, reconnecting whenever it must.
func (l *load) bot(ctx context.Context, i int) {
	rng := rand.New(rand.NewSource(l.seed + int64(i)*7919))
	first := true
	began := time.Now() // of the join under way, over refused attempts
	for ctx.Err() == nil {
		err := l.session(ctx, i, rng, &first, began)
		if errors.Is(err, errSeated) {
			if l.measuring.Load() {
				l.refused.Add(1)
			}
			time.Sleep(50 * time.Millisecond)
			continue // began stands: the wait is part of the rejoin
		}
		if err != nil && ctx.Err() == nil {
			l.dropped.Add(1)
			fmt.Fprintf(os.Stderr, "bot %d: %v\n", i, err)
			time.Sleep(200 * time.Millisecond)
		}
		began = time.Now()
	}
}

func (l *load) session(ctx context.Context, i int, rng *rand.Rand, first *bool, began time.Time) error {
	head := http.Header{"CF-Connecting-IP": {fmt.Sprintf("10.99.%d.%d", i/250, i%250+1)}}
	conn, _, err := websocket.DefaultDialer.DialContext(ctx, l.url, head)
	if err != nil {
		return err
	}
	defer conn.Close()
	var wmu sync.Mutex
	send := func(b []byte) error {
		wmu.Lock()
		defer wmu.Unlock()
		conn.SetWriteDeadline(time.Now().Add(5 * time.Second))
		return conn.WriteMessage(websocket.BinaryMessage, b)
	}
	if err := send(protocol.EncodeHello(protocol.Hello{
		ClientVer: protocol.VersionPhase29, Name: fmt.Sprintf("bot %d", i), Token: fmt.Sprintf("%s-%d", l.run, i),
	})); err != nil {
		return err
	}

	var pos atomic.Pointer[terrain.Vec]
	quit := make(chan struct{})
	defer close(quit)
	seated := make(chan struct{})
	go func() {
		select {
		case <-seated:
			l.play(ctx, i, rng, conn, send, &pos, quit)
		case <-ctx.Done():
			conn.Close()
		case <-quit:
		}
	}()

	var self, lastTick uint32
	var lastAt time.Time
	for {
		_, b, err := conn.ReadMessage()
		if err != nil {
			switch {
			case websocket.IsCloseError(err, 4001):
				return errSeated
			case ctx.Err() != nil || websocket.IsCloseError(err, websocket.CloseNormalClosure) || errors.Is(err, net.ErrClosed):
				return nil // we closed it
			}
			return err
		}
		now := time.Now()
		on := l.measuring.Load()
		if on {
			l.bytes.Add(int64(len(b)))
		}
		typ, p, err := protocol.DecodeServerFrame(b)
		if err != nil {
			return err
		}
		switch typ {
		case protocol.MsgHelloAck:
			ack, err := protocol.DecodeHelloAck(p)
			if err != nil {
				return err
			}
			self = ack.EntityID
		case protocol.MsgPong:
			pong, err := protocol.DecodePong(p)
			if err != nil {
				return err
			}
			if on {
				// The server echoes the stamp unread, so it can be µs.
				l.sample(&l.rtt, float64(uint32(now.UnixMicro())-pong.TSMs)/1000)
			}
		case protocol.MsgEvent:
			if on && len(p) >= 6 && binary.LittleEndian.Uint32(p) == self &&
				binary.LittleEndian.Uint16(p[4:]) == protocol.EventShotFired {
				l.shots.Add(1)
			}
		case protocol.MsgSnapshot, protocol.MsgSnapshotDelta:
			rows := p[8:]
			if typ == protocol.MsgSnapshotDelta {
				rows = p[8 : 8+int(p[7])*protocol.EntitySize] // our own come first
			}
			at, ok := find(rows, self)
			if !ok {
				continue
			}
			tick := binary.LittleEndian.Uint32(p)
			pos.Store(&at)
			if lastTick == 0 {
				close(seated)
				if *first {
					*first = false
					l.joined.Add(1)
				} else if on {
					l.sample(&l.joins, float64(now.Sub(began).Microseconds())/1000)
				}
			} else if on {
				l.snaps.Add(1)
				l.skipped.Add(int64(tick-lastTick) - 1)
				l.sample(&l.gap, float64(now.Sub(lastAt).Microseconds())/1000)
			}
			lastTick, lastAt = tick, now
		}
	}
}

// find is id's position in the exact rows of a snapshot, without decoding the rest:
// 128 bots reading every row would measure the bots.
func find(p []byte, id uint32) (terrain.Vec, bool) {
	for off := 0; off+protocol.EntitySize <= len(p); off += protocol.EntitySize {
		if binary.LittleEndian.Uint32(p[off:]) != id {
			continue
		}
		var v terrain.Vec
		for k := range v {
			v[k] = float64(math.Float32frombits(binary.LittleEndian.Uint32(p[off+4+4*k:])))
		}
		return v, true
	}
	return terrain.Vec{}, false
}

// play sends what a player at the keyboard would, until quit. Closing the
// socket is how it ends the session.
func (l *load) play(ctx context.Context, i int, rng *rand.Rand, conn *websocket.Conn, send func([]byte) error, pos *atomic.Pointer[terrain.Vec], quit chan struct{}) {
	defer func() {
		conn.WriteControl(websocket.CloseMessage, websocket.FormatCloseMessage(websocket.CloseNormalClosure, ""), time.Now().Add(time.Second))
		conn.Close()
	}()
	cmd := func(seq, op uint16, data string) {
		_ = send(protocol.EncodeCmd(protocol.Cmd{Seq: seq, Opcode: op, Data: []byte(data)}))
	}
	if l.mix == "fight" {
		cmd(1, protocol.OpEquip, `{"slot":"primary","item":"weapon.pulse"}`)
	}
	time.Sleep(time.Duration(rng.Intn(50)) * time.Millisecond) // not in step with each other
	t := time.NewTicker(time.Second / tickHz)
	defer t.Stop()
	heading := rng.Float64() * 2 * math.Pi
	if l.mix == "spread" {
		heading = float64(i) * 2.399963 // the golden angle: evenly round the pad
	}
	var in protocol.Input
	for k := 1; ; k++ {
		select {
		case <-ctx.Done():
			return
		case <-quit:
			return
		case <-t.C:
		}
		if l.mix != "spread" && k%30 == 0 {
			heading += rng.Float64()*2 - 1 + math.Pi // back the way we came, roughly
		}
		in.Seq = uint16(k)
		in.MoveX, in.MoveY, in.ActionMask = 0, 1, 0
		if l.mix == "spread" {
			in.ActionMask = protocol.ActionSprint
		}
		look := bearing(*pos.Load(), heading)
		in.LookDir = [3]float32{float32(look[0]), float32(look[1]), float32(look[2])}
		if send(protocol.EncodeInput(in)) != nil {
			return
		}
		if k%10 == 0 && send(protocol.EncodePing(protocol.Ping{TSMs: uint32(time.Now().UnixMicro())})) != nil {
			return
		}
		if l.mix == "fight" {
			if k%4 == 0 && send(protocol.EncodeFire(protocol.Fire{Seq: in.Seq, Dir: in.LookDir})) != nil {
				return
			}
			if k%100 == 0 {
				cmd(uint16(k), protocol.OpReload, `{}`)
			}
		}
		if l.mix == "storm" && k%100 == 0 && rng.Intn(4) == 0 {
			return
		}
	}
}

// bearing is the unit vector along the ground at p, turned by a.
func bearing(p terrain.Vec, a float64) terrain.Vec {
	up := terrain.Normalize(p)
	ref := terrain.Vec{1, 0, 0}
	if math.Abs(up[0]) > 0.9 {
		ref = terrain.Vec{0, 0, 1}
	}
	east := terrain.Normalize(terrain.Cross(ref, up))
	north := terrain.Cross(up, east)
	return east.Scale(math.Cos(a)).Add(north.Scale(math.Sin(a)))
}

// runRelay terminates the client's WebSocket and carries each message to the
// server on another one: the least a session gateway does. It stays a
// measuring tool: it authenticates nothing.
func runRelay(args []string) error {
	fs := flag.NewFlagSet("meshload relay", flag.ContinueOnError)
	listen := fs.String("listen", "127.0.0.1:18410", "loopback address to listen on")
	to := fs.String("to", "", "game server, ws://host:port/ws")
	if err := fs.Parse(args); err != nil {
		return err
	}
	if host, _, err := net.SplitHostPort(*listen); err != nil || !local(host) {
		return fmt.Errorf("-listen must be a loopback address, not %q", *listen)
	}
	var up websocket.Upgrader
	pump := func(dst, src *websocket.Conn) {
		var buf bytes.Buffer
		for {
			kind, r, err := src.NextReader()
			if err != nil {
				code := websocket.CloseNormalClosure
				var ce *websocket.CloseError
				if errors.As(err, &ce) && ce.Code != websocket.CloseNoStatusReceived && ce.Code != websocket.CloseAbnormalClosure {
					code = ce.Code // 4001 and the rest must reach the client
				}
				dst.WriteControl(websocket.CloseMessage, websocket.FormatCloseMessage(code, ""), time.Now().Add(time.Second))
				return
			}
			buf.Reset()
			if _, err := buf.ReadFrom(r); err != nil || dst.WriteMessage(kind, buf.Bytes()) != nil {
				return
			}
		}
	}
	http.HandleFunc("/ws", func(w http.ResponseWriter, r *http.Request) {
		server, _, err := websocket.DefaultDialer.DialContext(r.Context(), *to, http.Header{"CF-Connecting-IP": r.Header["Cf-Connecting-Ip"]})
		if err != nil {
			http.Error(w, "upstream", http.StatusBadGateway)
			return
		}
		defer server.Close()
		client, err := up.Upgrade(w, r, nil)
		if err != nil {
			return
		}
		defer client.Close()
		done := make(chan struct{}, 2)
		go func() { pump(server, client); done <- struct{}{} }()
		go func() { pump(client, server); done <- struct{}{} }()
		<-done
	})
	return http.ListenAndServe(*listen, nil)
}
