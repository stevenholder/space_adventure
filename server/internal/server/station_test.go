package server

import (
	"slices"
	"space-adventure/server/internal/mesh"
	"testing"
	"time"

	"github.com/gorilla/websocket"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// The station in space (docs/SERVER-MESH.md "The station"): land, step out,
// come back to it after a break, on another host too, and leave again.
func TestHavenStation(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	f := fly(t, r.url, "?mesh=1")
	r.launch(r.haven, up.Scale(2830), up, 40)
	f.await(protocol.PhaseArrive, 1)
	rest := func(f *flyer) { // hands off the stick and engines off: the last input holds
		f.quiet.Store(true)
		time.Sleep(60 * time.Millisecond)
		f.mu.Lock()
		f.seq++
		seq := f.seq
		f.mu.Unlock()
		f.send(protocol.EncodeInput(protocol.Input{Seq: seq, Mode: 1, ActionMask: protocol.ActionEnginesOff}))
	}
	rest(f)
	deck := sim.Vec(r.space.stations[0].Pos)

	look := func(read func(c *client) bool) func() bool {
		return func() bool {
			c := r.space.pilot()
			if c == nil {
				return false
			}
			r.space.mu.Lock()
			defer r.space.mu.Unlock()
			return read(c)
		}
	}
	onFoot := look(func(c *client) bool {
		return c.seat == 0 && c.entity.State.Grounded && r.space.terrain.At(c.entity.State.Pos).Deck != nil
	})

	// Nobody steps out into nothing, and nobody out of a ship that still flies.
	f.send(protocol.EncodeDisembark())
	time.Sleep(200 * time.Millisecond)
	if onFoot() {
		t.Fatal("stepped out into open space")
	}

	r.launch(r.space, deck.Add(sim.Vec{0, 3, 30}), sim.Vec{0, 0, -1}, 12)
	eventually(t, "the ship lands", look(func(c *client) bool {
		e, _ := r.space.vehicleByID(c.seatVehicle)
		return e != nil && e.Flags&protocol.FlagGrounded != 0 && sim.Vec(e.Vel).Len() < 0.01
	}))
	f.send(protocol.EncodeDisembark())
	eventually(t, "the pilot stands on the deck", onFoot)
	if !r.space.safeAt([3]float64(deck)) {
		t.Error("the deck is not safe")
	}

	// Whoever gets off it anyway is brought back, and so are the dead.
	look(func(c *client) bool { c.entity.State.Pos = deck.Add(sim.Vec{0, -300, 0}); return true })()
	eventually(t, "brought back", onFoot)
	look(func(c *client) bool { c.vitals.Health, c.vitals.DeadTicks = 0, 2; return true })()
	eventually(t, "alive on the deck", func() bool {
		return onFoot() && look(func(c *client) bool { return c.vitals.Health > 0 })()
	})

	// The ship is put away at the station's kiosk and comes up by a lift of it.
	hangar := func(op uint16) {
		t.Helper()
		c := r.space.pilot()
		look(func(c *client) bool {
			c.entity.State.Pos = r.space.ports[0].kiosks[0].Add(sim.Vec{0, 0, -1.5})
			return true
		})()
		if got := r.space.portCmd(c, protocol.Cmd{Opcode: op, Data: []byte(`{"vehicle":"ship-Kade"}`)}); got.Status != protocol.StatusOK {
			t.Fatalf("command %#x: %d %s", op, got.Status, got.Data)
		}
	}
	hangar(protocol.OpVehicleStore)
	eventually(t, "the ship is stored at the station", look(func(*client) bool {
		v := r.space.vehicles["ship-Kade"]
		return v.ent == nil && v.Port == r.space.stations[0].ID
	}))
	hangar(protocol.OpVehicleFetch)
	time.Sleep(liftTicks * time.Second / sim.TickHz)
	eventually(t, "the lift is up", look(func(*client) bool {
		v := r.space.vehicles["ship-Kade"]
		return v.ent != nil && !v.busy()
	}))

	quit := func(f *flyer) sim.Vec {
		var at sim.Vec
		look(func(c *client) bool {
			c.entity.State.Pos = deck.Add(sim.Vec{12, 0, -14})
			at = c.entity.State.Pos
			return true
		})()
		time.Sleep(200 * time.Millisecond)
		f.conn.WriteControl(websocket.CloseMessage, websocket.FormatCloseMessage(websocket.CloseNormalClosure, ""), time.Now().Add(time.Second))
		return at
	}
	back := func(at sim.Vec) *flyer {
		t.Helper()
		g := fly(t, r.url, "?mesh=1")
		rest(g)
		eventually(t, "back on foot", onFoot)
		look(func(c *client) bool {
			if d := c.entity.State.Pos.Sub(at).Len(); d > 1.5 {
				t.Errorf("came back %.1f m from where it stood", d)
			}
			ship := r.space.vehicles["ship-Kade"].ent
			if ship == nil || r.space.terrain.At(ship.Pos).Deck == nil || ship.Flags&protocol.FlagGrounded == 0 {
				t.Errorf("no way home: %+v", ship)
			}
			return true
		})()
		return g
	}

	// The ship stands there meanwhile.
	r.space.streamStay = 100 * time.Millisecond
	at := quit(f)
	eventually(t, "nobody is on the deck", func() bool {
		r.space.mu.Lock()
		defer r.space.mu.Unlock()
		return len(r.space.clients) == 0 && r.space.vehicles["ship-Kade"].ent != nil
	})
	f = back(at)

	// Another host takes the place over and knows as much.
	at = quit(f)
	r.space.CloseAll()
	r.space = startSector(t, r.st, "space", MeshOptions{})
	f = back(at)

	// Home again.
	r.launch(r.space, up.Scale(2830), up.Scale(-1), 40)
	f.await(protocol.PhaseArrive, 1)
	if p := r.place(); p != "haven" {
		t.Errorf("home is %s", p)
	}
}

// C267: nobody at the station is ever without a way home.
func TestStationLoaner(t *testing.T) {
	s, err := NewSpace()
	if err != nil {
		t.Fatal(err)
	}
	s.mesh = &meshState{place: mesh.Place{ID: "space"}, here: s.reg.PlaceByID("space")}
	now := time.Now()
	loaners := func() (out []*vehicle) {
		s.mu.Lock()
		defer s.mu.Unlock()
		s.keepLoaner(now)
		for _, v := range s.byMade() {
			if v.public {
				out = append(out, v)
			}
		}
		return out
	}
	first := loaners()
	if len(first) != 1 || !s.onAnyPad(first[0]) || s.holdOf(first[0].ent) != nil {
		t.Fatalf("%d loaners", len(first))
	}

	// Somebody with nothing stands on the deck, and may take it. It stays
	// nobody's.
	c := &client{id: 7, char: "kade", entity: &entity{ID: 7, Name: "Kade"}}
	s.mu.Lock()
	s.standInSpace(c, nil)
	if c.seat != 0 || s.terrain.At(c.entity.State.Pos).Deck == nil {
		t.Fatalf("seat %d at %v", c.seat, c.entity.State.Pos)
	}
	if ok, theirs := s.controls(c, first[0], false); !ok || theirs {
		t.Fatalf("the loaner: %v %v", ok, theirs)
	}
	first[0].bank().Seats[1] = c.id
	first[0].ent.Pos = [3]float64(s.openSpace())
	first[0].ent.Flags = protocol.FlagSpace
	s.mu.Unlock()

	// Another one stands there a minute later, not at once.
	if now = now.Add(loanerStay - time.Second); len(loaners()) != 1 {
		t.Fatal("too early")
	}
	now = now.Add(time.Second)
	two := slices.DeleteFunc(loaners(), func(v *vehicle) bool { return v == first[0] })
	if len(two) != 1 || !s.onAnyPad(two[0]) {
		t.Fatalf("%d more loaners after a minute", len(two))
	}
	// Left empty out there, the first is gone a minute later.
	s.mu.Lock()
	first[0].bank().Seats[1], first[0].empty = 0, time.Now().Add(-loanerStay)
	s.sweepVehicles(uint32(sim.TickHz))
	s.mu.Unlock()
	if got := loaners(); len(got) != 1 || got[0] != two[0] {
		t.Fatalf("%d loaners at the end", len(got))
	}

	// The other pads are for whoever has ships; the last one is not taken twice.
	s.mu.Lock()
	defer s.mu.Unlock()
	n := 0
	for {
		v := owned(s, sim.ShipID, "kade", "Kade")
		if s.park(v, nil); v.ent == nil {
			break
		}
		n++
	}
	if n != len(s.stations[0].Pads)-2 { // the loaner's and the shuttle's
		t.Errorf("%d ships on %d pads", n, len(s.stations[0].Pads))
	}
}

// Open space is nobody's safe ground, whatever planet lies below; a deck is.
func TestOpenSpaceIsContested(t *testing.T) {
	s, err := NewSpace()
	if err != nil {
		t.Fatal(err)
	}
	stranger := &client{char: "stranger"}
	deck := sim.Vec(s.stations[0].Pos)
	for _, tc := range []struct {
		name string
		at   sim.Vec
		safe bool
	}{
		{"on the deck", deck, true},
		{"off the deck", deck.Add(sim.Vec{0, 200, 0}), false},
		{"over Haven", sim.Vec{0, 3000, 0}, false},
		{"far out", sim.Vec{90000, 0, 0}, false},
	} {
		if got := s.safeAt([3]float64(tc.at)); got != tc.safe {
			t.Errorf("%s: safe %v, want %v", tc.name, got, tc.safe)
		}
		v := &vehicle{Vehicle: store.Vehicle{ID: "v", Owner: "owner"}, ent: &sim.Ent{Pos: tc.at, Vel: sim.Vec{0, 0, 30}}}
		if ok, theirs := s.controls(stranger, v, true); !ok || theirs == tc.safe {
			t.Errorf("%s: a passenger takes the controls: %v, theirs %v", tc.name, ok, theirs)
		}
		if got := s.shut("stranger", v) == ""; got == tc.safe {
			t.Errorf("%s: a stranger opens the hold: %v", tc.name, got)
		}
	}
}
