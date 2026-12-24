package server

import (
	"context"
	"maps"
	"slices"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/gorilla/websocket"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// watcher is a game that only looks: what it was told of every entity.
type watcher struct {
	conn *websocket.Conn
	mu   sync.Mutex
	id   uint32
	name map[uint32]string // of what is there now
	gone map[uint32]int
	worn map[uint32]map[string]string
	rows map[uint32][]sight
	tick uint32
	seat []protocol.SeatResult
}

type sight struct {
	tick   uint32
	pos    sim.Vec
	vel    sim.Vec
	parent uint32
}

func watch(t *testing.T, url, token, name string) *watcher {
	t.Helper()
	conn, _, err := websocket.DefaultDialer.Dial(url, nil)
	if err != nil {
		t.Fatal(err)
	}
	conn.SetReadLimit(protocol.MaxServerMessageSize)
	t.Cleanup(func() { conn.Close() })
	w := &watcher{conn: conn, name: map[uint32]string{}, gone: map[uint32]int{}, worn: map[uint32]map[string]string{}, rows: map[uint32][]sight{}}
	if err := conn.WriteMessage(websocket.BinaryMessage, protocol.EncodeHello(protocol.Hello{ClientVer: protocol.VersionPhase29, Token: token, Name: name})); err != nil {
		t.Fatal(err)
	}
	go func() {
		for {
			_, b, err := conn.ReadMessage()
			if err != nil {
				return
			}
			w.mu.Lock()
			switch protocol.TypeOf(b) {
			case protocol.MsgHelloAck:
				ha, _ := protocol.DecodeHelloAck(b[2:])
				w.id = ha.EntityID
			case protocol.MsgSpawn:
				sp, _ := protocol.DecodeSpawn(b[2:])
				w.name[sp.EntityID] = string(sp.Data)
			case protocol.MsgDespawn:
				d, _ := protocol.DecodeDespawn(b[2:])
				delete(w.name, d.EntityID)
				w.gone[d.EntityID]++
			case protocol.MsgSeatResult:
				r, _ := protocol.DecodeSeatResult(b[2:])
				w.seat = append(w.seat, r)
			case protocol.MsgEvent:
				if ev, _ := protocol.DecodeEvent(b[2:]); ev.EventID == protocol.EventWorn {
					slot, item, _ := strings.Cut(string(ev.Data), "=")
					if w.worn[ev.EntityID] == nil {
						w.worn[ev.EntityID] = map[string]string{}
					}
					w.worn[ev.EntityID][slot] = item
				}
			case protocol.MsgSnapshot:
				sn, _ := protocol.DecodeSnapshot(b[2:])
				w.tick = sn.Tick
				for _, e := range sn.Entities {
					vec := func(v [3]float32) sim.Vec { return sim.Vec{float64(v[0]), float64(v[1]), float64(v[2])} }
					w.rows[e.ID] = append(w.rows[e.ID], sight{sn.Tick, vec(e.Pos), vec(e.Vel), e.ParentID})
				}
			}
			w.mu.Unlock()
		}
	}()
	go func() { // one that says nothing is taken for dead
		for {
			w.mu.Lock()
			err := conn.WriteMessage(websocket.BinaryMessage, protocol.EncodePing(protocol.Ping{}))
			w.mu.Unlock()
			if err != nil {
				return
			}
			time.Sleep(500 * time.Millisecond)
		}
	}()
	eventually(t, name+" joins", func() bool { w.mu.Lock(); defer w.mu.Unlock(); return w.tick > 0 })
	return w
}

// find is the one entity spawned with data, 0 while there is none.
func (w *watcher) find(t *testing.T, data string) (id uint32) {
	w.mu.Lock()
	defer w.mu.Unlock()
	for k, name := range w.name {
		if name == data {
			if id != 0 {
				t.Errorf("%q is there twice, as %d and %d", data, id, k)
			}
			id = k
		}
	}
	return id
}

// one checks that id was drawn without a break since tick from, and moved as
// its speed says.
func (w *watcher) one(t *testing.T, who string, id, from uint32) {
	t.Helper()
	w.mu.Lock()
	defer w.mu.Unlock()
	if w.gone[id] != 0 {
		t.Errorf("%s: it went away", who)
	}
	last, worst, n := sight{}, 0.0, 0
	for _, r := range w.rows[id] {
		if r.tick < from {
			continue
		}
		if n++; n > 1 {
			if r.tick != last.tick+1 {
				t.Errorf("%s: no row for %d ticks", who, r.tick-last.tick-1)
			}
			worst = max(worst, r.pos.Sub(last.pos.Add(last.vel.Scale(sim.DT))).Len())
		}
		last = r
	}
	if n == 0 || last.tick != w.tick {
		t.Errorf("%s: %d rows, the last at %d of %d", who, n, last.tick, w.tick)
	}
	if worst > 12 { // the ship stands still for a few ticks at the border, then catches up
		t.Errorf("%s: it jumped %.1f m", who, worst)
	}
	t.Logf("%s: %d rows, at most %.2f m off its speed", who, n, worst)
}

func (r *travelRig) character(token, name, place string) {
	r.t.Helper()
	p := NewDefaultPlayer(r.haven.reg, token, name, r.haven.StartPosition())
	p.AccountID, p.Planet, p.Skin = "acc-"+token, place, "skin.3"
	p.Inventory = append(p.Inventory, store.Stack{Item: sim.ShipItemID, Qty: 1})
	if err := r.st.PutPlayer(context.Background(), &p); err != nil {
		r.t.Fatal(err)
	}
}

func TestNeighbours(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	r.character("tok-wren", "Wren", "haven")
	r.character("tok-sol", "Sol", "space")
	wren, sol := watch(t, r.url, "tok-wren", "Wren"), watch(t, r.url, "tok-sol", "Sol")
	const kades, sols = "ship.v1\x00Kade", "ship.v1\x00Sol"

	f := fly(t, r.url, "?mesh=1")
	var at calls
	eventually(t, "Wren sees Sol's ship across the border", func() bool { at.sol = wren.find(t, sols); return at.sol != 0 })
	if sol.find(t, kades) != 0 {
		t.Error("Sol sees a ship that stands on Haven's ground")
	}
	r.launch(r.haven, up.Scale(r.haven.mesh.here.Leave-200), up, 40)
	eventually(t, "Sol sees Kade coming", func() bool { at.there = sol.find(t, kades); return at.there != 0 })
	at.here = wren.find(t, kades)
	since := [2]uint32{wren.now(), sol.now() + 2}

	// A ghost is nothing to sit in.
	sol.mu.Lock()
	err := sol.conn.WriteMessage(websocket.BinaryMessage, protocol.EncodeBoard(protocol.Board{VehicleID: at.there, Seat: 2}))
	sol.mu.Unlock()
	if err != nil {
		t.Fatal(err)
	}

	f.await(protocol.PhaseArrive, 1)
	time.Sleep(700 * time.Millisecond)
	wren.one(t, "Wren, Kade leaving", at.here, since[0])
	sol.one(t, "Sol, Kade arriving", at.there, since[1])
	if wren.find(t, kades) != at.here || sol.find(t, kades) != at.there || wren.find(t, "Kade") == 0 || sol.find(t, "Kade") == 0 {
		t.Error("Kade's ship changed its id for somebody")
	}
	f.mu.Lock()
	ids := f.seen[len(f.seen)-1].IDs
	f.mu.Unlock()
	r.space.mu.Lock()
	for _, e := range r.space.world.Ents {
		if v, ok := e.Data.(*sim.ShipState); ok && v.Owner == "tok-sol" && ids[at.sol] != e.ID {
			t.Errorf("Kade was not told that Sol's ship %d is now %d: %v", at.sol, e.ID, ids)
		}
	}
	r.space.mu.Unlock()
	sol.mu.Lock()
	rider := uint32(0)
	for id, n := range sol.name {
		if n == "Kade" {
			rider = id
		}
	}
	if rows := sol.rows[rider]; len(rows) == 0 || rows[len(rows)-1].parent != at.there {
		t.Error("Kade is not aboard for Sol")
	}
	if len(sol.seat) != 1 || sol.seat[0].Result == protocol.SeatGranted {
		t.Errorf("boarding a ghost: %+v", sol.seat)
	}
	sol.mu.Unlock()

	// And back, with the same names for everybody.
	time.Sleep(travelRetry - time.Since(r.space.pilot().arrivedAt))
	r.launch(r.space, offset().Add(up.Scale(r.haven.mesh.here.Enter+50)), up.Scale(-1), 40)
	time.Sleep(100 * time.Millisecond)
	since = [2]uint32{wren.now() + 2, sol.now()}
	f.await(protocol.PhaseArrive, 2)
	time.Sleep(700 * time.Millisecond)
	wren.one(t, "Wren, Kade coming back", at.here, since[0])
	sol.one(t, "Sol, Kade going back", at.there, since[1])
	if wren.find(t, kades) != at.here || sol.find(t, kades) != at.there {
		t.Error("Kade's ship changed its id on the way back")
	}

	// Far from the border it is gone, and so is somebody who quits.
	r.launch(r.haven, up.Scale(r.haven.mesh.here.Leave-1000), up.Scale(-1), 0)
	eventually(t, "Kade is out of Sol's sight", func() bool { return sol.find(t, kades) == 0 && sol.find(t, "Kade") == 0 })
	sol.conn.WriteControl(websocket.CloseMessage, websocket.FormatCloseMessage(websocket.CloseNormalClosure, ""), time.Now().Add(time.Second))
	eventually(t, "Sol is out of Wren's sight", func() bool { return wren.find(t, "Sol") == 0 })
}

// calls is what everybody is called in TestNeighbours.
type calls struct{ sol, here, there uint32 }

func (w *watcher) now() uint32 {
	w.mu.Lock()
	defer w.mu.Unlock()
	return w.tick
}

// A host that stops talking leaves no ships behind, and a frame that is older
// than the last changes nothing.
func TestNeighboursSilence(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	s := r.haven
	frame := func(tick uint32, pos float64) {
		s.mu.Lock()
		defer s.mu.Unlock()
		n := s.mesh.heard["other"]
		if n == nil {
			n = &neighbour{}
			s.mesh.heard["other"] = n
		}
		if !n.set || tick > n.tick {
			n.frame = &neighbourFrame{Host: "other", Place: "space", Tick: tick, Ships: []neighbourShip{{ID: 7, Pos: sim.Vec{0, pos, 0}, Quat: [4]float64{0, 0, 0, 1}, Data: "ship.v1"}}}
		}
	}
	ghosts := func() []*ghost {
		s.mu.Lock()
		defer s.mu.Unlock()
		return slices.Collect(maps.Values(s.mesh.ghosts))
	}
	frame(100, 1700)
	eventually(t, "the ghost", func() bool { return len(ghosts()) == 1 })
	frame(99, 1900)
	time.Sleep(150 * time.Millisecond)
	if g := ghosts(); len(g) != 1 || g[0].ship.Pos[1] != 1700 {
		t.Errorf("an old frame moved it: %+v", g)
	}
	eventually(t, "the ghost ends", func() bool { return len(ghosts()) == 0 })
}
