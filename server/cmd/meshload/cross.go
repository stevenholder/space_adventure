package main

// meshload cross: pilots that fly between Haven and open space again and
// again through a gateway, and an audit of the database that must find every
// item once and every total unchanged (docs/SERVER-MESH.md "Load and faults").
//
//	meshload cross -url ws://127.0.0.1:18400/ws -db postgres://… -n 32 -crossings 1000

import (
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"math"
	"math/rand"
	"net"
	"net/http"
	"os"
	"os/signal"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"github.com/gorilla/websocket"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// Haven, and where a pilot turns round, in metres from its centre: 150 past
// the border, either way.
var (
	haven           = havenPlace()
	turnOut, turnIn = haven.Leave + 150, haven.Enter - 150
)

func havenPlace() defs.Place {
	reg, err := defs.LoadHaven()
	if err != nil {
		panic(err)
	}
	return *reg.PlaceByID("haven")
}

type crossing struct {
	urls  []string // gateways: each login takes any
	run   string
	seed  int64
	n     int
	crew  bool
	drop  float64 // the chance, per crossing, to lose the connection near it
	trace bool

	crewed, arrived, logins, lost, cargo, parties, dropped, stranded atomic.Int64

	each []atomic.Int64 // arrivals of each pilot

	mu      sync.Mutex
	freeze  []float64 // ms: hold to arrive
	silence []float64 // ms: last snapshot before an arrival to the first after
	step    []float64 // m: how far the ship jumped over that, beyond its speed
	rejoin  []float64 // ms: a lost connection to the next snapshot
	reasons map[string]int
	pads    chan struct{} // who may stand at Haven's landing area
}

func (x *crossing) add(to *[]float64, v float64) {
	x.mu.Lock()
	*to = append(*to, v)
	x.mu.Unlock()
}

func (x *crossing) count(what string) {
	x.mu.Lock()
	x.reasons[what]++
	x.mu.Unlock()
}

func runCross(args []string) error {
	fs := flag.NewFlagSet("meshload cross", flag.ContinueOnError)
	target := fs.String("url", "", "gateways, ws://host:port/ws, comma-separated")
	metrics := fs.String("metrics", "", "metrics pages of the hosts, comma-separated")
	dsn := fs.String("db", os.Getenv("DATABASE_URL"), "the hosts' database, for the audit")
	n := fs.Int("n", 8, "pilots")
	want := fs.Int64("crossings", 100, "stop after this many arrivals (0: only -dur)")
	dur := fs.Duration("dur", 10*time.Minute, "stop after this long anyway")
	drop := fs.Float64("drop", 0.05, "chance per crossing to lose the connection around it")
	crew := fs.Bool("crew", false, "every fourth pilot rides with another")
	seed := fs.Int64("seed", 1, "seed of the pilots' choices")
	label := fs.String("label", "", "copied into the report")
	remote := fs.Bool("remote", false, "allow a target that is not loopback: only a throwaway namespace of your own")
	trace := fs.Bool("trace", false, "print what each pilot does")
	if err := fs.Parse(args); err != nil {
		return err
	}
	urls := strings.Split(*target, ",")
	for i, u := range urls {
		if err := safeTarget(u, *remote); err != nil {
			return err
		}
		urls[i] = u + "?mesh=1"
	}
	if *dsn == "" {
		return errors.New("-db is needed: without the audit a run proves nothing")
	}
	x := &crossing{urls: urls, run: fmt.Sprintf("meshload-%d", time.Now().UnixNano()), seed: *seed, n: *n, crew: *crew,
		drop: *drop, trace: *trace, reasons: map[string]int{}, each: make([]atomic.Int64, *n), pads: make(chan struct{}, 4)}
	books, err := openBooks(*dsn, x.run)
	if err != nil {
		return err
	}
	defer books.Close()

	var pages []string
	if *metrics != "" {
		pages = strings.Split(*metrics, ",")
	}
	before := make([]series, len(pages))
	for i, p := range pages {
		if before[i], err = scrape(p); err != nil {
			return err
		}
	}
	ctx, cancel := context.WithTimeout(context.Background(), *dur)
	defer cancel()
	stop, unhook := signal.NotifyContext(ctx, os.Interrupt) // ends early, audit included
	defer unhook()
	start := time.Now()
	var wg sync.WaitGroup
	for i := range *n {
		wg.Go(func() { x.pilot(ctx, i) })
	}
	var faults []string // of the audits; the same one is told once
	told := map[string]bool{}
	audit := func(final bool) {
		found, err := books.Audit()
		if err != nil {
			fmt.Fprintln(os.Stderr, "audit:", err) // the database may be the fault under test
			if final {
				faults = append(faults, "the last audit failed: "+err.Error())
			}
			return
		}
		for _, f := range found {
			if !told[f] {
				told[f] = true
				faults = append(faults, f)
				fmt.Fprintf(os.Stderr, "%.0fs AUDIT: %s\n", time.Since(start).Seconds(), f)
			}
		}
	}
	for stop.Err() == nil && (*want == 0 || x.arrived.Load() < *want) {
		select {
		case <-stop.Done():
		case <-time.After(5 * time.Second):
		}
		audit(false)
		fmt.Fprintf(os.Stderr, "%.0fs %d arrivals, %d logins, %d lost\n", time.Since(start).Seconds(), x.arrived.Load(), x.logins.Load(), x.lost.Load())
		each := make([]int64, *n)
		for i := range each {
			each[i] = x.each[i].Load()
		}
		fmt.Fprintln(os.Stderr, "each", strings.Trim(fmt.Sprint(each), "[]")) // mesh-faults.mjs reads it
	}
	secs := time.Since(start).Seconds()
	after := make([]series, len(pages))
	for i, p := range pages {
		if after[i], err = scrape(p); err != nil {
			fmt.Fprintln(os.Stderr, "metrics:", err)
		}
	}
	cancel()
	wg.Wait()
	time.Sleep(12 * time.Second) // a mesh host keeps a lost player for 10 s, then saves
	audit(true)
	if books.Players() < *n {
		faults = append(faults, fmt.Sprintf("%d of %d pilots are in the database", books.Players(), *n))
	}

	out := map[string]any{
		"label": *label, "pilots": *n, "seconds": round(secs), "seed": *seed,
		"arrivals": x.arrived.Load(), "as_passenger": x.crewed.Load(), "freeze_ms": quantile(x.freeze), "silence_ms": quantile(x.silence),
		"arrival_step_m": quantile(x.step), "rejoin_ms": quantile(x.rejoin),
		"logins": x.logins.Load(), "connections_dropped_on_purpose": x.dropped.Load(), "connections_lost": x.lost.Load(),
		"cargo_moves": x.cargo.Load(), "party_changes": x.parties.Load(), "stranded": x.stranded.Load(),
		"answers": x.reasons, "audits": books.audits, "faults": faults,
	}
	for i, p := range pages {
		if after[i] != nil {
			out["host "+p] = map[string]any{
				"server":  serverReport(before[i], after[i], secs),
				"freeze":  delta(before[i], after[i], "space_adventure_mesh_freeze_seconds", ""),
				"refused": after[i]["space_adventure_mesh_refused_total"] - before[i]["space_adventure_mesh_refused_total"],
			}
		}
	}
	if err := json.NewEncoder(os.Stdout).Encode(out); err != nil {
		return err
	}
	if len(faults) > 0 {
		return fmt.Errorf("the audit found %d faults", len(faults))
	}
	if *want > 0 && x.arrived.Load() < *want {
		return fmt.Errorf("%d of %d crossings in %s", x.arrived.Load(), *want, *dur)
	}
	return nil
}

// pilot plays one character until ctx ends, logging in again after each lost
// connection, as the game does.
func (x *crossing) pilot(ctx context.Context, i int) {
	p := &pilot{x: x, i: i, name: pilotName(i), rng: rand.New(rand.NewSource(x.seed + int64(i)*7919))}
	// With -crew, every fourth pilot starts as the passenger of the one before.
	p.crew = -1
	if x.crew && i%4 == 3 {
		p.crew, p.rides = i-1, true
	} else if x.crew && i%4 == 2 && i+1 < x.n {
		p.crew = i + 1
	}
	// Each on a ray of its own, all above Haven's landing area.
	up := terrain.Normalize(terrain.SpawnDir)
	east := bearing(up, float64(i)*2.399963)
	tilt := 0.6 * math.Sqrt((float64(i%64)+0.5)/64)
	p.ray = terrain.Normalize(up.Scale(math.Cos(tilt)).Add(east.Scale(math.Sin(tilt))))
	defer p.leavePad()
	for ctx.Err() == nil {
		began := p.lostAt
		err := p.session(ctx, began)
		if ctx.Err() != nil {
			return
		}
		if p.lostAt.IsZero() || p.seen {
			p.lostAt = time.Now()
		}
		if err != nil {
			if p.seen { // else it never got in: a login refused, not a connection lost
				x.lost.Add(1)
			}
			x.count(shortErr(err))
			if x.trace {
				fmt.Fprintf(os.Stderr, "%s: %v\n", p.name, err)
			}
		}
		time.Sleep(time.Duration(200+p.rng.Intn(300)) * time.Millisecond)
	}
}

// detour is which way to walk after d on the way to the ship: straight on (0)
// for 4 s, then to one side, to the other, each time longer, until whatever
// stands between is passed.
func detour(d time.Duration) float64 {
	side := 1.0
	for leg := 2 * time.Second; ; leg += time.Second {
		if d < 4*time.Second {
			return 0
		}
		if d -= 4 * time.Second; d < leg {
			return side
		}
		d -= leg
		side = -side
	}
}

// Haven's spawn is a walled plaza, 36 m across. ways are the ways out, as
// points (x, z) to walk to: the front gate, where a ship may be parked just
// outside, and the gate on the left.
var ways = [][][2]float64{
	{{0, 10}, {0, 18}, {0, 23}},
	{{0, 10}, {-12, 10}, {-12, 0}, {-24, 0}, {-24, 26}},
}

const wayTime = 20 * time.Second // then the next one

func inPlaza(at terrain.Vec) bool {
	return math.Abs(at[0]) < 19 && at[2] > -15 && at[2] < 23 && at[1] > 0 && at.Len() < haven.Radius+20
}

// heading is which way to walk from at to the ship: out of the plaza first,
// then straight, each leg with detours.
func (p *pilot) heading(now time.Time, at, ship terrain.Vec) terrain.Vec {
	up := terrain.Normalize(at)
	if p.wayAt.IsZero() || inPlaza(at) && now.Sub(p.wayAt) > wayTime {
		p.wayAt, p.legAt, p.leg = now, now, 0
		if p.way++; !inPlaza(at) {
			p.leg = 99
		}
	}
	to := ship
	if way := ways[p.way%len(ways)]; p.leg < len(way) {
		next := terrain.Vec{way[p.leg][0], at[1], way[p.leg][1]}
		if math.Hypot(next[0]-at[0], next[2]-at[2]) < 1.5 {
			p.leg, p.legAt = p.leg+1, now
		}
		to = next
	}
	d := to.Sub(at)
	flat := terrain.Normalize(d.Sub(up.Scale(d.Dot(up))))
	if side := detour(now.Sub(p.legAt)); side != 0 {
		flat = terrain.Cross(up, flat).Scale(side)
	}
	return flat
}

func pilotName(i int) string { return fmt.Sprintf("pilot %03d", i) }

func shortErr(err error) string {
	var ce *websocket.CloseError
	var ne net.Error
	switch {
	case errors.As(err, &ce):
		return fmt.Sprintf("closed %d", ce.Code)
	case errors.Is(err, websocket.ErrBadHandshake):
		return "handshake refused"
	case errors.As(err, &ne) && ne.Timeout():
		return "timeout"
	case errors.Is(err, errStranded):
		return "stranded"
	}
	return "connection failed"
}

var errStranded = errors.New("no ship to fly")

// pilot is one player. Only its session goroutine touches it.
type pilot struct {
	x       *crossing
	i       int
	name    string
	rng     *rand.Rand
	ray     terrain.Vec
	inward  bool
	onPad   bool
	lostAt  time.Time
	crossed time.Time
	seen    bool // this connection has shown our body

	conn   *websocket.Conn
	self   uint32
	ents   map[uint32]protocol.Entity
	spawns map[uint32]protocol.Spawn
	seq    uint16
	cmds   uint16
	party  int
	crew   int  // the pilot this one rides with, or who rides with it; -1: nobody
	rides  bool // wants to ride
	riding bool // sits in a passenger's seat
	way    int  // which of ways to walk, since wayAt; leg of it, since legAt
	leg    int
	wayAt  time.Time
	legAt  time.Time
	since  time.Time
	held   int64 // the uid of the rifle that goes in and out
}

func (p *pilot) send(b []byte) error {
	p.conn.SetWriteDeadline(time.Now().Add(5 * time.Second))
	return p.conn.WriteMessage(websocket.BinaryMessage, b)
}

func (p *pilot) cmd(op uint16, body any) error {
	b, _ := json.Marshal(body)
	p.cmds++
	return p.send(protocol.EncodeCmd(protocol.Cmd{Seq: p.cmds, Opcode: op, Data: b}))
}

func (p *pilot) leavePad() {
	if p.onPad {
		p.onPad = false
		<-p.x.pads
	}
}

// session is one connection. nil: this pilot cut it on purpose.
func (p *pilot) session(ctx context.Context, lostAt time.Time) error {
	x := p.x
	p.seen = false
	if lostAt.IsZero() && !p.onPad { // the first login: wait for room to stand
		select {
		case x.pads <- struct{}{}:
			p.onPad = true
		case <-ctx.Done():
			return nil
		}
	}
	dctx, cancel := context.WithTimeout(ctx, 5*time.Second)
	defer cancel()
	head := http.Header{"CF-Connecting-IP": {fmt.Sprintf("10.98.%d.%d", p.i/250, p.i%250+1)}}
	conn, res, err := websocket.DefaultDialer.DialContext(dctx, x.urls[p.rng.Intn(len(x.urls))], head)
	if err != nil {
		if res != nil {
			res.Body.Close()
		}
		return err
	}
	defer conn.Close()
	p.conn, p.self, p.party = conn, 0, 0
	p.ents, p.spawns = map[uint32]protocol.Entity{}, map[uint32]protocol.Spawn{}
	if err := p.send(protocol.EncodeHello(protocol.Hello{ClientVer: protocol.VersionPhase29, Name: p.name, Token: fmt.Sprintf("%s-%d", x.run, p.i)})); err != nil {
		return err
	}

	frames := make(chan []byte, 256)
	var readErr error
	go func() {
		defer close(frames)
		for {
			conn.SetReadDeadline(time.Now().Add(30 * time.Second))
			_, b, err := conn.ReadMessage()
			if err != nil {
				readErr = err
				return
			}
			select {
			case frames <- b:
			case <-ctx.Done():
				return
			}
		}
	}()
	defer func() { // the reader must not stay behind on a full channel
		conn.Close()
		for range frames {
		}
	}()

	var (
		tick                 = time.NewTicker(time.Second / tickHz)
		holdAt, snapAt       time.Time
		cutAt                time.Time // lose the connection then
		nextCargo, nextParty = p.soon(1, 4), p.soon(3, 15)
		boardAt, noShipSince time.Time
		walkSince, toldAt    time.Time
		lastIn               protocol.Input
		told                 string          // the last thing about a crossing
		before               protocol.Entity // our ship before the arrival
		awaiting             bool
	)
	defer tick.Stop()
	for {
		select {
		case <-ctx.Done():
			conn.WriteControl(websocket.CloseMessage, websocket.FormatCloseMessage(websocket.CloseNormalClosure, ""), time.Now().Add(time.Second))
			return nil
		case b, ok := <-frames:
			if !ok {
				return readErr
			}
			now := time.Now()
			typ, body, err := protocol.DecodeServerFrame(b)
			if err != nil {
				return err
			}
			switch typ {
			case protocol.MsgHelloAck:
				ack, err := protocol.DecodeHelloAck(body)
				if err != nil {
					return err
				}
				p.self = ack.EntityID
				clear(p.ents)
				clear(p.spawns)
				x.logins.Add(1)
			case protocol.MsgSpawn:
				if s, err := protocol.DecodeSpawn(body); err == nil {
					p.spawns[s.EntityID] = s
				}
			case protocol.MsgDespawn:
				if d, err := protocol.DecodeDespawn(body); err == nil {
					delete(p.spawns, d.EntityID)
				}
			case protocol.MsgCmdResult:
				if r, err := protocol.ParseCmdResult(body); err == nil {
					p.result(r)
				}
			case protocol.MsgEvent:
				if e, err := protocol.DecodeEvent(body); err == nil {
					switch e.EventID {
					case protocol.EventPartyInvited:
						if err := p.cmd(protocol.OpPartyRespond, map[string]any{"accept": p.rng.Intn(4) > 0}); err != nil {
							return err
						}
						x.parties.Add(1)
					case protocol.EventPartyUpdate:
						var u struct{ Members []json.RawMessage }
						if json.Unmarshal(e.Data, &u) == nil {
							p.party = len(u.Members)
						}
					}
				}
			case protocol.MsgTransfer:
				t, err := protocol.DecodeTransfer(body)
				if err != nil {
					return err
				}
				if t.Phase != "approach" {
					x.count(strings.TrimSuffix(t.Phase+" "+t.Reason, " "))
				}
				told = fmt.Sprintf("%s %s %s %s", t.Phase, t.Place, t.Reason, now.Format("15:04:05"))
				switch t.Phase {
				case "hold":
					holdAt = now
					before = p.ents[p.ents[p.self].ParentID]
					if p.rng.Float64() < x.drop/2 { // in the middle of it
						cutAt = now.Add(time.Duration(p.rng.Intn(60)) * time.Millisecond)
					}
				case "refused":
					p.inward = !p.inward
				case "arrive":
					p.self = t.IDs[p.self]
					clear(p.ents)
					clear(p.spawns)
					if err := p.send(protocol.EncodeTransferReady(t.ID)); err != nil {
						return err
					}
					x.arrived.Add(1)
					x.each[p.i].Add(1)
					p.crossed = now
					if p.riding {
						x.crewed.Add(1)
					}
					x.add(&x.freeze, ms(now.Sub(holdAt)))
					awaiting = true
					p.inward = t.Place != "haven"
					if p.rng.Float64() < x.drop/2 {
						cutAt = now.Add(time.Duration(p.rng.Intn(1500)) * time.Millisecond)
					}
				}
			case protocol.MsgSnapshot:
				s, err := protocol.DecodeSnapshot(body)
				if err != nil {
					return err
				}
				clear(p.ents)
				for _, e := range s.Entities {
					p.ents[e.ID] = e
				}
				me, ok := p.ents[p.self]
				if !ok {
					continue
				}
				if !p.seen {
					p.seen = true
					if x.trace {
						fmt.Fprintf(os.Stderr, "%s joined %s as %d: seat %d of %d at %.0f m, ships", p.name, now.Format("15:04:05.0"), p.self, me.Seat, me.ParentID, vec(me.Pos).Len())
						for id, s := range p.spawns {
							if s.EntityType == protocol.EntityTypeShip && strings.HasSuffix(string(s.Data), p.name) {
								fmt.Fprintf(os.Stderr, " %d at %.0f m flags %#x", id, vec(p.ents[id].Pos).Len(), p.ents[id].Flags)
							}
						}
						fmt.Fprintln(os.Stderr)
					}
					if !lostAt.IsZero() {
						x.add(&x.rejoin, ms(now.Sub(lostAt)))
					}
				}
				if ship, ok := p.ents[me.ParentID]; ok && awaiting {
					awaiting = false
					gap := now.Sub(snapAt)
					x.add(&x.silence, ms(gap))
					if before.ID != 0 {
						// Offsets are zero: both places share Haven's centre.
						d, v := vec(ship.Pos).Sub(vec(before.Pos)), vec(before.Vel)
						x.add(&x.step, max(0, length(d)-length(v)*gap.Seconds()))
					}
				}
				snapAt = now
			}
		case now := <-tick.C:
			if !cutAt.IsZero() && now.After(cutAt) {
				x.dropped.Add(1)
				return nil // the socket closes without a word
			}
			me, ok := p.ents[p.self]
			if !ok {
				continue
			}
			in := protocol.Input{}
			ship, aboard := p.ents[me.ParentID]
			if x.trace && now.After(toldAt) && now.Sub(p.crossed) > 40*time.Second {
				toldAt = now.Add(10 * time.Second)
				own, has := p.shipOf(p.i)
				fmt.Fprintf(os.Stderr, "%s not crossing: seat %d of %d, own ship %v %d, %.1f m away, flags %#x, speed %.1f, at %.1f m, rides %v, inward %v, last told %s, self %d, input %v, place %.2f, ship %.2f\n",
					p.name, me.Seat, me.ParentID, has, own.ID, vec(own.Pos).Sub(vec(me.Pos)).Len(), own.Flags, vec(own.Vel).Len(), vec(me.Pos).Len(), p.rides, p.inward, told, p.self, lastIn, me.Pos, own.Pos)
			}
			switch {
			case aboard && me.ParentID != 0:
				noShipSince, walkSince = time.Time{}, time.Time{}
				p.riding = me.Seat != 1
				if !p.riding && !p.waitForCrew(ship) {
					in = p.fly(ship)
				} else {
					in.Mode = 1
				}
				if length(vec(ship.Pos)) > haven.Radius+250 {
					p.leavePad()
				}
				if !p.riding && now.After(nextCargo) {
					nextCargo = p.soon(0.3, 2.5)
					if err := p.moveCargo(ship.ID); err != nil {
						return err
					}
				}
				if now.After(nextParty) {
					nextParty = p.soon(5, 20)
					if err := p.changeParty(); err != nil {
						return err
					}
				}
			default:
				own, ok := p.shipOf(p.i)
				seat := uint16(1)
				if p.rides { // the first time only: whoever loses the other flies alone
					if p.since.IsZero() {
						p.since = now
					}
					if now.Sub(p.since) > crewWait {
						p.rides = false
					} else if s, there := p.shipOf(p.crew); there {
						own, ok, seat = s, true, 2
					}
				}
				if !ok {
					if noShipSince.IsZero() {
						noShipSince = now
					}
					if now.Sub(noShipSince) > 8*time.Second { // a new login places it
						x.stranded.Add(1)
						return fmt.Errorf("%w at %.0f m", errStranded, length(vec(me.Pos)))
					}
					break
				}
				noShipSince = time.Time{}
				d := vec(own.Pos).Sub(vec(me.Pos))
				if length(d) < 5 {
					if now.After(boardAt) {
						boardAt = now.Add(time.Second)
						if err := p.send(protocol.EncodeBoard(protocol.Board{VehicleID: own.ID, Seat: seat})); err != nil {
							return err
						}
					}
					break
				}
				in.MoveY, in.ActionMask = 1, protocol.ActionSprint
				if walkSince.IsZero() {
					walkSince, p.wayAt, p.way = now, time.Time{}, -1
				}
				flat := p.heading(now, vec(me.Pos), vec(own.Pos))
				if now.Sub(walkSince) > 45*time.Second {
					p.leavePad() // let the next one try
				}
				in.LookDir = [3]float32{float32(flat[0]), float32(flat[1]), float32(flat[2])}
			}
			p.seq++
			in.Seq = p.seq
			lastIn = in
			if err := p.send(protocol.EncodeInput(in)); err != nil {
				return err
			}
		}
	}
}

func ms(d time.Duration) float64 { return float64(d.Microseconds()) / 1000 }

func vec(v [3]float32) terrain.Vec { return terrain.Vec{float64(v[0]), float64(v[1]), float64(v[2])} }

func length(v terrain.Vec) float64 { return v.Len() }

// soon is a moment between a and b seconds from now.
func (p *pilot) soon(a, b float64) time.Time {
	return time.Now().Add(time.Duration((a + p.rng.Float64()*(b-a)) * float64(time.Second)))
}

const crewWait = 20 * time.Second

// waitForCrew is whether to stay on the ground a little longer for the one
// who rides along.
func (p *pilot) waitForCrew(ship protocol.Entity) bool {
	if p.crew < 0 {
		return false
	}
	if p.since.IsZero() {
		p.since = time.Now()
	}
	for _, e := range p.ents {
		if e.ParentID == ship.ID && e.ID != p.self {
			p.crew = -1
			return false
		}
	}
	return time.Since(p.since) < crewWait
}

func (p *pilot) shipOf(i int) (protocol.Entity, bool) {
	name := pilotName(i)
	for id, s := range p.spawns {
		if s.EntityType == protocol.EntityTypeShip && strings.HasSuffix(string(s.Data), name) {
			e, ok := p.ents[id]
			return e, ok
		}
	}
	return protocol.Entity{}, false
}

// fly steers for the point on the pilot's ray where it turns round: the same
// flight control as test/lib/pilot.mjs flyAt.
func (p *pilot) fly(ship protocol.Entity) protocol.Input {
	at := vec(ship.Pos)
	r := length(at)
	if r > turnOut {
		p.inward = true
	} else if r < turnIn {
		p.inward = false
	}
	goal := p.ray.Scale(turnOut + 60)
	if p.inward {
		goal = p.ray.Scale(turnIn - 60)
	}
	missing := terrain.Normalize(goal.Sub(at)).Scale(78).Sub(vec(ship.Vel))
	in := protocol.Input{Mode: 1, ActionMask: protocol.ActionBoost}
	if length(missing) < 1 {
		return in
	}
	q := ship.Quat
	d := sim.Rotate(sim.Quat{-float64(q[0]), -float64(q[1]), -float64(q[2]), float64(q[3])}, terrain.Normalize(missing))
	turn := func(a float64) float32 { return float32(max(-2, min(2, 3*a))) }
	if d[2] > 0.95 {
		in.MoveX = 1
	}
	in.LookDir = [3]float32{turn(math.Atan2(d[0], d[2])), turn(-math.Atan2(d[1], d[2])), 0}
	return in
}

// moveCargo carries ammunition, and now and then the rifle, between the bag
// and the ship's hold: also during a freeze, when it must wait or be refused.
func (p *pilot) moveCargo(ship uint32) error {
	op := protocol.OpChestPut
	if p.rng.Intn(2) == 0 {
		op = protocol.OpChestTake
	}
	p.x.cargo.Add(1)
	if p.rng.Intn(3) == 0 {
		return p.cmd(protocol.OpInventory, struct{}{}) // result() moves a rifle by its uid
	}
	return p.cmd(op, map[string]any{"structure": ship, "item": "ammo.cell", "qty": 1 + p.rng.Intn(40)})
}

func (p *pilot) changeParty() error {
	p.x.parties.Add(1)
	if p.party > 1 && p.rng.Intn(3) == 0 {
		return p.cmd(protocol.OpPartyLeave, struct{}{})
	}
	for id, s := range p.spawns { // any other player: a map's order is random enough
		if s.EntityType == protocol.EntityTypePlayer && id != p.self {
			return p.cmd(protocol.OpPartyInvite, map[string]any{"target": id})
		}
	}
	return nil
}

func (p *pilot) result(r protocol.CmdResult) {
	if r.Status != protocol.StatusOK {
		var why struct{ Reason string }
		json.Unmarshal(r.Data, &why)
		p.x.count(fmt.Sprintf("cmd %#x status %d %s", r.Opcode, r.Status, why.Reason))
		return
	}
	if r.Opcode != protocol.OpInventory {
		return
	}
	var bag struct {
		Inventory []struct {
			Item string
			UID  int64
		}
	}
	ship := p.ents[p.self].ParentID
	if json.Unmarshal(r.Data, &bag) != nil || ship == 0 {
		return
	}
	for _, s := range bag.Inventory {
		if s.UID != 0 && s.Item == "weapon.dmr" {
			p.held = s.UID
			p.cmd(protocol.OpChestPut, map[string]any{"structure": ship, "uid": s.UID})
			return
		}
	}
	if p.held != 0 { // it is in the hold
		p.cmd(protocol.OpChestTake, map[string]any{"structure": ship, "uid": p.held})
	}
}
