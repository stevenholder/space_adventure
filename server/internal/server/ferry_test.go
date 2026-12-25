package server

import (
	"math"
	"slices"
	"testing"
	"time"

	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// The scheduled shuttle (docs/SHUTTLE.md).

// ferryHosts are both ends without a database: enough for all but a crossing.
func ferryHosts(t *testing.T) (haven, space *Server) {
	t.Helper()
	haven, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	if space, err = NewSpace(); err != nil {
		t.Fatal(err)
	}
	for id, s := range map[string]*Server{"haven": haven, "space": space} {
		s.mesh = &meshState{place: mesh.Place{ID: id}, here: s.reg.PlaceByID(id), secret: testSecret, trips: map[uint32]*trip{}}
	}
	return haven, space
}

// ferryStep takes it to sec seconds after it left the port.
func ferryStep(s *Server, sec float64) *vehicle {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.ferry.clock = func() float64 { return 240000 + sec }
	s.tickNo++
	s.stepFerry(s.tickNo)
	s.syncWorldEnts()
	return s.vehicles[ferryID]
}

func TestFerryRound(t *testing.T) {
	haven, space := ferryHosts(t)
	var last, lastV sim.Vec
	top := 0.0
	solids := map[*Server][]protocol.Collider{haven: haven.solid, space: space.solid}
	for i := 0; i < 240*sim.TickHz; i++ {
		sec := float64(i) / sim.TickHz
		a, b := ferryStep(haven, sec), ferryStep(space, sec)
		// It is always somewhere, and in two places at once only between the
		// two borders.
		if a == nil && b == nil {
			t.Fatalf("at %.1f s it is nowhere", sec)
		}
		v, s := a, haven
		if a == nil {
			v, s = b, space
		}
		pos := sim.Vec(v.ent.Pos)
		if a != nil && b != nil {
			if d := pos.Sub(sim.Vec(b.ent.Pos)).Len(); d > .01 || pos.Len() < 2740 || pos.Len() > 2860 {
				t.Fatalf("at %.1f s both have it, %.2f m apart at %.0f m", sec, d, pos.Len())
			}
		}
		if i > 0 {
			vel := pos.Sub(last).Scale(sim.TickHz)
			if top = max(top, vel.Len()); i > 1 && vel.Sub(lastV).Len()*sim.TickHz > 25 {
				t.Fatalf("at %.2f s it accelerates by %.0f m/s2", sec, vel.Sub(lastV).Len()*sim.TickHz)
			}
			lastV = vel
		}
		last = pos
		if i%4 != 0 {
			continue
		}
		// Nothing solid is in the way of its body.
		for x := -4.0; x <= 4; x += 4 {
			for z := -7.0; z <= 7; z += 3.5 {
				at := pos.Add(sim.Rotate(sim.Quat(v.ent.Quat), sim.Vec{x, 3.6, z}))
				for _, c := range solids[s] {
					if sim.ColliderWithin(at, 2.5, c) {
						t.Fatalf("at %.1f s, %v is in %+v", sec, at, c)
					}
				}
			}
		}
	}
	t.Logf("top speed %.0f m/s", top)
	if top > 200 {
		t.Errorf("too fast: %.0f m/s", top)
	}
}

func TestFerryTimetable(t *testing.T) {
	haven, space := ferryHosts(t)
	for _, c := range []struct {
		sec           float64
		haven, space  string
		hTick, sTick  float64 // seconds from then
		hHere, sHere  bool
		hOpen, sOpen_ bool
	}{
		{0, ferryAway, ferryAway, 180, 60, true, false, false, false},
		{70, ferryAway, ferryBoarding, 110, 50, false, true, false, true},
		{117, ferryAway, ferryBoarding, 63, 3, false, true, false, false},
		{175, ferryAway, ferryAway, 5, 125, true, false, false, false},
		{181, ferryBoarding, ferryAway, 59, 119, true, false, true, false},
		{237, ferryBoarding, ferryAway, 3, 63, true, false, false, false},
	} {
		h, s := ferryStep(haven, c.sec), ferryStep(space, c.sec)
		if haven.ferry.note.State != c.haven || space.ferry.note.State != c.space {
			t.Errorf("at %v s: %s and %s", c.sec, haven.ferry.note.State, space.ferry.note.State)
		}
		if haven.ferry.note.Cases != space.ferry.note.Cases {
			t.Errorf("at %v s: %d and %d cases", c.sec, haven.ferry.note.Cases, space.ferry.note.Cases)
		}
		for _, x := range []struct {
			s    *Server
			want float64
		}{{haven, c.hTick}, {space, c.sTick}} {
			if got := float64(x.s.ferry.note.Tick-x.s.tickNo) / sim.TickHz; math.Abs(got-x.want) > .6 {
				t.Errorf("at %v s: in %.1f s, want %v", c.sec, got, x.want)
			}
		}
		if (h != nil) != c.hHere || (s != nil) != c.sHere {
			t.Errorf("at %v s: here %v, there %v", c.sec, h != nil, s != nil)
		}
		if haven.ferryOpen() != c.hOpen || space.ferryOpen() != c.sOpen_ {
			t.Errorf("at %v s: open %v and %v", c.sec, haven.ferryOpen(), space.ferryOpen())
		}
	}
}

// rider is somebody with a stream, on foot at a place of the shuttle's frame.
func ferryRider(s *Server, at sim.Vec) *client {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.nextID++
	c := &client{srv: s, id: s.nextID, char: "c", done: make(chan struct{}), ident: &identity{mesh: &meshSession{}}}
	pos, _, q := s.ferryAt(0)
	st := sim.SpawnState(s.terrain)
	st.Pos = pos.Add(sim.Rotate(q, at))
	c.entity = &entity{ID: c.id, State: st, PrevLook: st.Facing, Health: 100}
	c.vitals = sim.Vitals{Health: 100}
	s.clients[c.id] = c
	return c
}

func (s *Server) ferryPart(c *client) sim.Vec {
	pos, _, q := s.ferryAt(0)
	return inFerry(c.entity.State.Pos, pos, q)
}

// One walks in over the ramp, sits down, gets up, and walks out again.
func TestFerryWalkIn(t *testing.T) {
	for _, s := range func() []*Server { a, b := ferryHosts(t); return []*Server{a, b} }() {
		sec := 200.0
		if s.inSpace() {
			sec = 80
		}
		v := ferryStep(s, sec)
		c := ferryRider(s, sim.Vec{0, 0, -14})
		walk := func(z, secs float64) {
			t.Helper()
			for range int(secs * sim.TickHz) {
				s.mu.Lock()
				s.dynColliders = sim.AppendVehicleColliders(s.dynColliders[:0], v.def(s.reg), sim.Vec(v.ent.Pos), sim.Quat(v.ent.Quat))
				s.dynOwners = s.dynOwners[:0]
				for range s.dynColliders {
					s.dynOwners = append(s.dynOwners, v.ent.ID)
				}
				ahead := sim.Rotate(sim.Quat(v.ent.Quat), sim.Vec{0, 0, z})
				c.input.Store(&protocol.Input{MoveY: 1, LookDir: [3]float32{float32(ahead[0]), float32(ahead[1]), float32(ahead[2])}})
				c.step(s.terrain, s.collidersNear(c.id, c.entity.State.Pos))
				s.mu.Unlock()
			}
		}
		walk(1, 6)
		if p := s.ferryPart(c); math.Abs(p[1]-1.4) > .1 || p[2] < 1.5 || p[2] > 3 {
			t.Fatalf("%s: walked in to %v", s.Place(), p)
		}
		if s.board(c, protocol.Board{VehicleID: v.ent.ID, Seat: 1}); c.seat != 0 {
			t.Fatal("took the pilot's seat")
		}
		if s.board(c, protocol.Board{VehicleID: v.ent.ID, Seat: 5}); c.seat != 5 {
			t.Fatalf("no seat on the bench: %d", c.seat)
		}
		if s.disembark(c); c.seat != 0 || math.Abs(s.ferryPart(c)[1]-1.4) > .1 {
			t.Fatalf("got up into seat %d at %v", c.seat, s.ferryPart(c))
		}
		walk(-1, 6)
		if p := s.ferryPart(c); math.Abs(p[1]) > .3 || p[2] > -12 {
			t.Fatalf("%s: walked out to %v", s.Place(), p)
		}
	}
}

// When the ramp shuts, those inside get seats while there are any; nobody gets
// in or out after that. Those who cannot come are set down, and it flies.
func TestFerryLeavesRegardless(t *testing.T) {
	s, _ := ferryHosts(t)
	s.mesh.noTravel = false
	v := ferryStep(s, 230)
	var in []*client
	for i := range 8 {
		in = append(in, ferryRider(s, sim.Vec{0, 1.4, -6 + float64(i)}))
	}
	outside := ferryRider(s, sim.Vec{0, 0, -13})
	s.mu.Lock()
	s.closing = true // so that the crossing is refused without a database
	s.mu.Unlock()
	ferryStep(s, 236.5)
	sat := 0
	for _, c := range in {
		if c.seat > 2 {
			sat++
		} else if p := s.ferryPart(c); p[2] > -11 {
			t.Errorf("without a seat, at %v", p)
		}
	}
	if sat != 6 || outside.seat != 0 {
		t.Fatalf("%d sat down, the one outside in %d", sat, outside.seat)
	}
	first := in[slices.IndexFunc(in, func(c *client) bool { return c.seat != 0 })]
	if s.disembark(first); first.seat == 0 {
		t.Fatal("got out with the ramp shut")
	}
	if s.board(outside, protocol.Board{VehicleID: v.ent.ID, Seat: 3}); outside.seat != 0 {
		t.Fatal("got in with the ramp shut")
	}
	v = ferryStep(s, 240.1)
	for _, c := range in {
		if p := c.entity.State.Pos; c.seat != 0 || s.terrain.SampleRadius(terrain.Normalize(p))-p.Len() > .1 {
			t.Errorf("left in seat %d at %v", c.seat, p)
		}
	}
	if v == nil || v.ent.Flags&protocol.FlagGrounded != 0 {
		t.Fatal("it did not leave")
	}
	if v = ferryStep(s, 240+45); v != nil {
		t.Fatal("it is still here")
	}
}

// What stands on its pad is moved when it comes in.
func TestFerryPadIsKept(t *testing.T) {
	for _, s := range func() []*Server { a, b := ferryHosts(t); return []*Server{a, b} }() {
		sec := 173.0
		if s.inSpace() {
			sec = 53
		}
		s.mu.Lock()
		pos, _, q := s.ferryAt(0)
		parked := owned(s, sim.ShipID, "kade", "Kade")
		s.stand(parked, 0, pos.Add(sim.Vec{1, 0, -6}), q)
		if at, ok := s.freePad(); s.inSpace() && (!ok || at.Sub(pos).Len() < 5) {
			t.Fatalf("a ship may park on its pad: %v", at)
		}
		s.mu.Unlock()
		c := ferryRider(s, sim.Vec{0, 0, 2})
		ferryStep(s, sec)
		if d := sim.Vec(parked.ent.Pos).Sub(pos).Len(); d < 9.9 || d > 60 {
			t.Errorf("%s: the ship is %.1f m from the pad", s.Place(), d)
		}
		ferryStep(s, sec+6)
		if p := s.ferryPart(c); p[2] > -11 {
			t.Errorf("%s: somebody stands under it at %v", s.Place(), p)
		}
	}
}

// Somebody rides up and down, with everything they carry.
func TestFerryRide(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	t0 := time.Now()
	start := 235.0
	for _, s := range []*sector{r.haven, r.space} {
		s.mu.Lock()
		s.reg.PlaceByID("space").Station = r.space.station
		s.ferry.clock = func() float64 { return 240000 + start + time.Since(t0).Seconds() }
		s.mu.Unlock()
	}
	f := fly(t, r.url, "?mesh=1")
	board := func(s *sector) {
		t.Helper()
		eventually(t, "a seat", func() bool {
			c := s.pilot()
			s.mu.Lock()
			v := s.vehicles[ferryID]
			if v == nil || v.ent == nil || c == nil {
				s.mu.Unlock()
				return false
			}
			if c.seat == 0 {
				c.entity.State = s.ferryFoot(c)
			}
			c.entity.State.Pos = sim.Vec(v.ent.Pos).Add(sim.Vec{0, 1.4, -3})
			s.mu.Unlock()
			s.board(c, protocol.Board{VehicleID: v.ent.ID, Seat: 4})
			return c.seat == 4
		})
	}
	board(r.haven)
	f.await(protocol.PhaseApproach, 1)
	// The way to the border and from it is only time.
	skip := func(to float64) {
		for _, s := range []*sector{r.haven, r.space} {
			s.mu.Lock()
		}
		start = to - time.Since(t0).Seconds()
		r.haven.mu.Unlock()
		r.space.mu.Unlock()
	}
	eventually(t, "it takes off", func() bool { return time.Since(t0).Seconds()+start > 241 })
	skip(240 + 19)
	f.await(protocol.PhaseArrive, 1)
	c := r.space.pilot()
	r.space.mu.Lock()
	v := r.space.vehicles[ferryID]
	want, _, _ := r.space.ferryAt(r.space.ferry.since)
	if v == nil || c.seat != 4 || c.seatVehicle != v.ent.ID || !v.ent.Data.(*sim.ShipState).Rail || sim.Vec(v.ent.Pos).Sub(want).Len() > 400 {
		t.Fatalf("in space: seat %d of %+v, want it near %v", c.seat, v, want)
	}
	r.space.mu.Unlock()
	skip(240 + 59.5)
	eventually(t, "it lands", func() bool {
		r.space.mu.Lock()
		defer r.space.mu.Unlock()
		return r.space.ferryOpen() && r.space.vehicles[ferryID].ent.Flags&protocol.FlagGrounded != 0
	})
	f.send(protocol.EncodeDisembark())
	eventually(t, "on the deck", func() bool {
		r.space.mu.Lock()
		defer r.space.mu.Unlock()
		return c.seat == 0 && r.space.terrain.At(c.entity.State.Pos).Deck != nil
	})
	board(r.space)
	skip(240 + 115.5)
	f.await(protocol.PhaseApproach, 2)
	eventually(t, "it takes off again", func() bool { return time.Since(t0).Seconds()+start > 361 })
	skip(240 + 120 + 36)
	f.await(protocol.PhaseArrive, 2)
	if p := r.place(); p != "haven" {
		t.Errorf("home is %s", p)
	}
}
