package server

import (
	"slices"
	"testing"
	"time"

	"github.com/gorilla/websocket"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// The station over Haven (docs/SERVER-MESH.md "The station"): land, step out,
// come back to it after a break, on another host too, and fly on into space.
func TestHavenStation(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	f := fly(t, r.url, "?mesh=1")
	eventually(t, "the pilot is in", func() bool { return r.haven.pilot() != nil })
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
	deck := sim.Vec(r.haven.stations[0].Pos)

	look := func(read func(c *client) bool) func() bool {
		return func() bool {
			c := r.haven.pilot()
			if c == nil {
				return false
			}
			r.haven.mu.Lock()
			defer r.haven.mu.Unlock()
			return read(c)
		}
	}
	onFoot := look(func(c *client) bool {
		return c.seat == 0 && c.entity.State.Grounded && r.haven.terrain.At(c.entity.State.Pos).Deck != nil
	})

	r.launch(r.haven, deck.Add(sim.Vec{0, 3, 30}), sim.Vec{0, 0, -1}, 12)
	eventually(t, "the ship lands", look(func(c *client) bool {
		e, _ := r.haven.vehicleByID(c.seatVehicle)
		return e != nil && e.Flags&protocol.FlagGrounded != 0 && sim.Vec(e.Vel).Len() < 0.01
	}))
	look(func(c *client) bool {
		e, _ := r.haven.vehicleByID(c.seatVehicle)
		lies := e.Pos
		for at, want := range map[sim.Vec]bool{{20, 1, 6}: true, {20, 3.6, 28.8}: false, {20, -1.6, 26.6}: false, {20, 3.6, 60}: true, {20, -12, 26.6}: true} { // over it, resting past its edge, hanging over it, off it, under it
			if e.Pos = deck.Add(at); r.haven.canStepOut(c) != want {
				t.Errorf("a way out at %v: %v", at, !want)
			}
		}
		e.Pos = lies
		return true
	})()
	f.send(protocol.EncodeDisembark())
	eventually(t, "the pilot stands on the deck", onFoot)
	if !r.haven.safeAt([3]float64(deck)) {
		t.Error("the deck is not safe")
	}
	// What is dropped there would lie on the ground far below.
	for op, data := range map[uint16]string{protocol.OpDrop: `{"item":"ammo.cell","qty":1}`, protocol.OpPlace: `{"item":"structure.bench"}`} {
		if got := r.haven.doCmd(r.haven.pilot(), protocol.Cmd{Opcode: op, Data: []byte(data)}); string(got.Data) != `{"reason":"no_ground"}` {
			t.Errorf("command %#x on the deck: %d %s", op, got.Status, got.Data)
		}
	}

	// The ship is put away at the station's kiosk and comes up by a lift of it.
	port := r.haven.ports[slices.IndexFunc(r.haven.ports, func(p *port) bool { return p.ID == r.haven.stations[0].ID })]
	hangar := func(op uint16) {
		t.Helper()
		c := r.haven.pilot()
		look(func(c *client) bool {
			c.entity.State.Pos = port.kiosks[0].Add(sim.Vec{0, 0, -1.5})
			return true
		})()
		if got := r.haven.portCmd(c, protocol.Cmd{Opcode: op, Data: []byte(`{"vehicle":"ship-Kade"}`)}); got.Status != protocol.StatusOK {
			t.Fatalf("command %#x: %d %s", op, got.Status, got.Data)
		}
	}
	hangar(protocol.OpVehicleStore)
	eventually(t, "the ship is stored at the station", look(func(*client) bool {
		v := r.haven.vehicles["ship-Kade"]
		return v.ent == nil && v.Port == r.haven.stations[0].ID
	}))
	hangar(protocol.OpVehicleFetch)
	time.Sleep(liftTicks * time.Second / sim.TickHz)
	eventually(t, "the lift is up", look(func(*client) bool {
		v := r.haven.vehicles["ship-Kade"]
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
			ship := r.haven.vehicles["ship-Kade"].ent
			if ship == nil || r.haven.terrain.At(ship.Pos).Deck == nil || ship.Flags&protocol.FlagGrounded == 0 {
				t.Errorf("no way home: %+v", ship)
			}
			return true
		})()
		return g
	}

	// The ship stands there meanwhile.
	r.haven.streamStay = 100 * time.Millisecond
	at := quit(f)
	eventually(t, "nobody is on the deck", func() bool {
		r.haven.mu.Lock()
		defer r.haven.mu.Unlock()
		return len(r.haven.clients) == 0 && r.haven.vehicles["ship-Kade"].ent != nil
	})
	f = back(at)

	// Another host takes the place over and knows as much.
	at = quit(f)
	r.haven.CloseAll()
	r.haven = startSector(t, r.st, "haven", MeshOptions{})
	f = back(at)

	// And on into space, where nobody steps out into nothing.
	r.launch(r.haven, up.Scale(2830), up, 40)
	f.await(protocol.PhaseArrive, 1)
	if p := r.place(); p != "space" {
		t.Errorf("it is in %s", p)
	}
	f.send(protocol.EncodeDisembark())
	time.Sleep(200 * time.Millisecond)
	if c := r.space.pilot(); c == nil || c.seat != 1 {
		t.Error("stepped out into open space")
	}
}

// Open space has no station: whoever has no ship there gets a loaner of their
// own, and what was left behind is stored at the station over Haven.
func TestSpaceWithoutAShip(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	fly(t, r.url, "?mesh=1")
	r.launch(r.haven, up.Scale(2830), up, 40)
	eventually(t, "in space", func() bool { return r.space.pilot() != nil })
	c := r.space.pilot()
	eventually(t, "the arrival is saved", func() bool { _, at, _, arriving := r.owns("ship-Kade"); return at == "space" && !arriving })

	r.space.mu.Lock()
	mine := c.seatVehicle
	r.space.freeSeat(c)
	c.sat = nil
	r.space.mu.Unlock()
	eventually(t, "in a loaner", func() bool {
		r.space.mu.Lock()
		defer r.space.mu.Unlock()
		e, _ := r.space.vehicleByID(c.seatVehicle)
		return c.seat == 1 && c.seatVehicle != mine && r.space.vehicleOf(e).temp
	})
	r.space.mu.Lock()
	r.space.leaveWorld(r.space.vehicles["ship-Kade"], store.VehicleTowed) // a day later
	r.space.mu.Unlock()
	eventually(t, "Haven has it, at the station", func() bool {
		r.haven.mu.Lock()
		defer r.haven.mu.Unlock()
		v := r.haven.vehicles["ship-Kade"]
		return v != nil && v.State == store.VehicleTowed && v.Port == "space.haven-station" && len(v.Stacks) == 1
	})
	eventually(t, "and space does not", func() bool {
		r.space.mu.Lock()
		defer r.space.mu.Unlock()
		return r.space.vehicles["ship-Kade"] == nil
	})
}

// C267: nobody at the station is ever without a way home.
func TestStationLoaner(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	st := s.stations[0]
	now := time.Now()
	loaners := func() (out []*vehicle) {
		s.mu.Lock()
		defer s.mu.Unlock()
		s.keepLoaner(now)
		for _, v := range s.byMade() {
			if v.public && v.temp && s.ferryOf(v) == nil {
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
	c.entity.State = s.onDeck(st, st.Arrive)
	if ok, theirs := s.controls(c, first[0], false); !ok || theirs {
		t.Fatalf("the loaner: %v %v", ok, theirs)
	}
	first[0].bank().Seats[1] = c.id
	first[0].ent.Pos = [3]float64{0, 2700, 0}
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
		at, q, ok := s.freePad(st)
		if !ok {
			break
		}
		s.stand(owned(s, sim.ShipID, "kade", "Kade"), 0, at, q)
		n++
	}
	if n != len(st.Pads)-2 { // the loaner's and the shuttle's
		t.Errorf("%d ships on %d pads", n, len(st.Pads))
	}
}

// Open space is nobody's safe ground, whatever planet lies below.
func TestOpenSpaceIsContested(t *testing.T) {
	s, err := NewSpace()
	if err != nil {
		t.Fatal(err)
	}
	stranger := &client{char: "stranger"}
	for _, tc := range []struct {
		name string
		at   sim.Vec
		safe bool
	}{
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
