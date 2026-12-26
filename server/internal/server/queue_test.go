package server

import (
	"context"
	"os"
	"path/filepath"
	"slices"
	"testing"
	"time"

	"github.com/gorilla/websocket"

	"space-adventure/server/internal/limits"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
)

// limitAll is the settings file for the gateway and both hosts, and starts the
// gateway's rounds.
func (r *travelRig) limitAll(text string) {
	r.t.Helper()
	path := filepath.Join(r.t.TempDir(), "limits.json")
	if err := os.WriteFile(path, []byte(text), 0o600); err != nil {
		r.t.Fatal(err)
	}
	f := limits.Open(path, 0)
	for _, x := range []*sector{r.haven, r.space} {
		x.mu.Lock()
		x.mesh.limits = f
		x.mu.Unlock()
	}
	r.gate.Limit(f, nil)
	r.gate.IdleEvery = 200 * time.Millisecond
	ctx, stop := context.WithCancel(context.Background())
	r.t.Cleanup(stop)
	go r.gate.Run(ctx)
}

// waiter is a game that can wait.
type waiter struct {
	t    *testing.T
	conn *websocket.Conn
	in   chan []byte // nil frame: closed
	code int
}

func (r *travelRig) wait(token string) *waiter {
	r.t.Helper()
	conn, _, err := websocket.DefaultDialer.Dial(r.url+"?mesh=1&queue=1", nil)
	if err != nil {
		r.t.Fatal(err)
	}
	w := &waiter{t: r.t, conn: conn, in: make(chan []byte, 4096)}
	r.t.Cleanup(func() { conn.Close() })
	_ = conn.WriteMessage(websocket.BinaryMessage, protocol.EncodeHello(protocol.Hello{ClientVer: protocol.VersionPhase29, Token: token, Name: "x"}))
	go func() {
		defer close(w.in)
		for {
			_, data, err := conn.ReadMessage()
			if err != nil {
				if ce, ok := err.(*websocket.CloseError); ok {
					w.code = ce.Code
				}
				return
			}
			switch protocol.TypeOf(data) {
			case protocol.MsgHelloAck, protocol.MsgQueue, protocol.MsgPong, protocol.MsgEvent:
				w.in <- data
			}
		}
	}()
	return w
}

// next is the next frame of type typ; nil if the connection ends first.
func (w *waiter) next(typ uint16) []byte {
	w.t.Helper()
	for timeout := time.After(testTimeout); ; {
		select {
		case data, ok := <-w.in:
			if !ok {
				return nil
			}
			if protocol.TypeOf(data) == typ {
				return data
			}
		case <-timeout:
			w.t.Fatalf("no frame of type %#x", typ)
		}
	}
}

func (w *waiter) wantQueue(what, place string, position, of int) {
	w.t.Helper()
	want := protocol.Queue{For: what, Place: place, Position: position, Of: of}
	var q protocol.Queue
	for range 5 { // it hears of every step on the way there
		data := w.next(protocol.MsgQueue)
		if data == nil {
			w.t.Fatalf("closed with %d", w.code)
		}
		q, _ = protocol.DecodeQueue(data[2:])
		if q.Seconds = 0; q == want {
			return
		}
	}
	w.t.Fatalf("%+v, want %+v", q, want)
}

func (w *waiter) wantIn() {
	w.t.Helper()
	if w.next(protocol.MsgHelloAck) == nil {
		w.t.Fatalf("closed with %d", w.code)
	}
}

// Two wait for a full Haven, and get in one after the other, on the connection
// they waited on. One who cannot wait is told to come again.
func TestQueuePlace(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	for _, tok := range []string{"tok-a", "tok-b", "tok-c"} {
		r.character(tok, "Anna"+tok[4:], "haven")
	}
	r.limitAll(`{"places": {"haven": {"cap": 1}}}`)
	kade := r.wait(pilotToken)
	kade.wantIn()
	a := r.wait("tok-a")
	a.wantQueue("place", "haven", 1, 1)
	b := r.wait("tok-b")
	b.wantQueue("place", "haven", 2, 2)
	if code, _ := knock(t, r.url, "tok-c", "x"); code != websocket.CloseTryAgainLater {
		t.Errorf("one who cannot wait: closed with %d", code)
	}
	// While it waits a ping is answered, and anything else is dropped.
	_ = a.conn.WriteMessage(websocket.BinaryMessage, protocol.EncodeInput(protocol.Input{MoveY: 1, LookDir: [3]float32{0, 0, 1}}))
	_ = a.conn.WriteMessage(websocket.BinaryMessage, protocol.EncodePing(protocol.Ping{TSMs: 7}))
	if a.next(protocol.MsgPong) == nil {
		t.Fatalf("closed with %d", a.code)
	}

	quit := func(w *waiter) {
		_ = w.conn.WriteControl(websocket.CloseMessage, websocket.FormatCloseMessage(websocket.CloseNormalClosure, ""), time.Now().Add(time.Second))
	}
	quit(kade)
	a.wantIn()
	b.wantQueue("place", "haven", 1, 1)
	r.haven.mu.Lock()
	n := len(r.haven.clients)
	r.haven.mu.Unlock()
	if n != 1 {
		t.Errorf("%d in a place for one", n)
	}
	quit(b) // gives up
	c := r.wait("tok-c")
	c.wantQueue("place", "haven", 1, 1)
	quit(a)
	c.wantIn()
}

// A full game keeps out who wants to an empty place; the one who played just
// now goes first; and whoever stands in the world comes back at any time.
func TestQueueGame(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	r.character("tok-a", "Anna", "space")
	r.character("tok-b", "Bea", "haven")
	r.haven.mu.Lock()
	r.haven.streamStay = time.Second
	r.haven.mu.Unlock()
	r.limitAll(`{"players": 1}`)
	kade := r.wait(pilotToken)
	kade.wantIn()
	a := r.wait("tok-a")
	a.wantQueue("game", "", 1, 1)
	if _, err := r.st.DB.Exec(`UPDATE player SET played_ms = $1 WHERE token = 'tok-b'`, time.Now().Add(-time.Minute).UnixMilli()); err != nil {
		t.Fatal(err)
	}
	b := r.wait("tok-b")
	b.wantQueue("game", "", 1, 2)
	a.wantQueue("game", "", 2, 2)
	kade.conn.Close() // lost: the body stands there for a while
	kade = r.wait(pilotToken)
	kade.wantIn()
	kade.conn.Close() // and this time it does not come back
	b.wantIn()
	a.wantQueue("game", "", 1, 1)
	var played int64
	r.scan(&played, `SELECT played_ms FROM player WHERE token = $1`, pilotToken)
	if ago := time.Since(time.UnixMilli(played)); ago > time.Minute {
		t.Errorf("Kade played %v ago", ago)
	}
}

// Who does nothing for long is warned and then sent away, if somebody waits for
// the room and not otherwise. Doing something, or being on the way, helps.
func TestIdle(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	r.character("tok-a", "Anna", "haven")
	r.character("tok-b", "Bea", "haven")
	r.haven.idleWarning, r.space.idleWarning = time.Second, time.Second
	r.limitAll(`{"idle_minutes": 0.02, "places": {"haven": {"cap": 2}}}`) // 1.2 s
	stop := make(chan struct{})
	defer close(stop)
	play := func(w *waiter, busy bool) {
		in := protocol.Input{LookDir: [3]float32{0, 0, 1}}
		for t := time.NewTicker(50 * time.Millisecond); ; in.Seq++ {
			select {
			case <-stop:
				t.Stop()
				return
			case <-t.C:
				if busy {
					in.LookDir[0] = float32(in.Seq%7) / 100
				}
				if w.conn.WriteMessage(websocket.BinaryMessage, protocol.EncodeInput(in)) != nil {
					return
				}
			}
		}
	}
	busy := r.wait("tok-a")
	busy.wantIn()
	go play(busy, true)
	idle := r.wait(pilotToken)
	idle.wantIn()
	go play(idle, false)
	time.Sleep(3 * time.Second)
	r.haven.mu.Lock()
	n := len(r.haven.clients)
	r.haven.mu.Unlock()
	if n != 2 {
		t.Fatalf("%d players: nobody waits, and somebody was sent away", n)
	}

	b := r.wait("tok-b")
	b.wantQueue("place", "haven", 1, 1)
	for warned := false; !warned; {
		data := idle.next(protocol.MsgEvent)
		if data == nil {
			t.Fatalf("closed with %d and no word", idle.code)
		}
		ev, err := protocol.DecodeEvent(data[2:])
		warned = err == nil && ev.EventID == protocol.EventChat
	}
	if idle.next(0) != nil || idle.code != protocol.CloseIdle {
		t.Errorf("closed with %d", idle.code)
	}
	b.wantIn()
	select {
	case _, ok := <-busy.in:
		for ok && len(busy.in) > 0 {
			_, ok = <-busy.in
		}
		if !ok {
			t.Errorf("one who plays was closed with %d", busy.code)
		}
	default:
	}
}

// A pilot who touches nothing on a long way is not idle.
func TestIdleOnTheWay(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	f := fly(t, r.url, "?mesh=1")
	f.quiet.Store(true)
	r.launch(r.haven, sim.Vec(r.haven.StartPosition()), up, 0)
	s := r.haven.Server
	s.mu.Lock()
	defer s.mu.Unlock()
	for _, c := range s.clients {
		c.active.Store(time.Now().Add(-time.Hour).UnixMilli())
		v := s.worldEnts[slices.IndexFunc(s.worldEnts, func(e *sim.Ent) bool { return e.ID == c.seatVehicle })]
		v.Vel = [3]float64{0, 0, 80}
		if d := s.idleFor(c); d > time.Second {
			t.Errorf("idle for %v in a moving ship", d)
		}
		c.active.Store(time.Now().Add(-time.Hour).UnixMilli())
		v.Vel = [3]float64{}
		if d := s.idleFor(c); d < time.Hour {
			t.Errorf("idle for %v in a ship that stands", d)
		}
	}
}

func TestIdleLook(t *testing.T) {
	var c client
	stirs := func(in protocol.Input) bool {
		c.active.Store(0)
		c.noteInput(in)
		return c.active.Load() != 0
	}
	look := func(y float32) protocol.Input { return protocol.Input{LookDir: [3]float32{1, y, 3.4e-8}} }
	if !stirs(look(0)) {
		t.Error("the first look is not noted")
	}
	for _, y := range []float32{-3.392e-7, -3.308e-7, 0} {
		in := look(y)
		in.Seq = 7
		if stirs(in) {
			t.Errorf("the rounding of a look (%v) counts as doing something", y)
		}
	}
	turned := false
	for i := range 10 { // slowly, but it adds up
		turned = stirs(look(float32(i)*3e-5)) || turned
	}
	if !turned {
		t.Error("a slow turn is not noted")
	}
	in := c.lastInput
	in.MoveY = 1
	if !stirs(in) {
		t.Error("a step is not noted")
	}
}
