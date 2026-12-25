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
	s.ferries.clock = func() float64 { return 240000 + sec }
	s.tickNo++
	s.stepFerries(s.tickNo)
	s.syncWorldEnts()
	return s.vehicles[ferryID]
}

// Raised pads: whoever is put down stands on the deck, each in a place of their own.
func TestFerryDeck(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	f := s.ferries.lines[1]
	f.Far.Height = 3
	pos, q := s.ferryStands(f, 1)
	for i := range 4 {
		c := ferryRider(s, sim.Vec{})
		s.setDown(f, 1, c)
		if p := inFerry(c.entity.State.Pos, pos, q); math.Abs(p[1]) > .2 || p[2] > -12 || math.Abs(p[0]) > 3.4 {
			t.Errorf("put down at %v", p)
		}
		for _, o := range s.clients {
			if o != c && o.entity.State.Pos.Sub(c.entity.State.Pos).Len() < 1 {
				t.Errorf("number %d into somebody", i+1)
			}
		}
	}
}

func (s *Server) stationFerry() *ferry { return s.ferries.lines[0] }

// ferryPad is the station line's own pad on this host.
func (s *Server) ferryPad() (sim.Vec, sim.Quat) {
	return s.ferryStands(s.stationFerry(), s.ferryHere())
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
		if haven.stationFerry().note.State != c.haven || space.stationFerry().note.State != c.space {
			t.Errorf("at %v s: %s and %s", c.sec, haven.stationFerry().note.State, space.stationFerry().note.State)
		}
		if haven.stationFerry().note.Cases != space.stationFerry().note.Cases {
			t.Errorf("at %v s: %d and %d cases", c.sec, haven.stationFerry().note.Cases, space.stationFerry().note.Cases)
		}
		for _, x := range []struct {
			s    *Server
			want float64
		}{{haven, c.hTick}, {space, c.sTick}} {
			if got := float64(x.s.stationFerry().note.Tick-x.s.tickNo) / sim.TickHz; math.Abs(got-x.want) > .6 {
				t.Errorf("at %v s: in %.1f s, want %v", c.sec, got, x.want)
			}
		}
		if (h != nil) != c.hHere || (s != nil) != c.sHere {
			t.Errorf("at %v s: here %v, there %v", c.sec, h != nil, s != nil)
		}
		if haven.stationFerry().open != c.hOpen || space.stationFerry().open != c.sOpen_ {
			t.Errorf("at %v s: open %v and %v", c.sec, haven.stationFerry().open, space.stationFerry().open)
		}
	}
}

// rider is somebody with a stream, on foot at a place of the shuttle's frame.
func ferryRider(s *Server, at sim.Vec) *client {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.nextID++
	c := &client{srv: s, id: s.nextID, char: "c", done: make(chan struct{}), ident: &identity{mesh: &meshSession{}}}
	pos, q := s.ferryPad()
	st := sim.SpawnState(s.terrain)
	st.Pos = pos.Add(sim.Rotate(q, at))
	c.entity = &entity{ID: c.id, State: st, PrevLook: st.Facing, Health: 100}
	c.vitals = sim.Vitals{Health: 100}
	s.clients[c.id] = c
	return c
}

func (s *Server) ferryPart(c *client) sim.Vec {
	pos, q := s.ferryPad()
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
				s.dynBalls = nil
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
		pos, q := s.ferryPad()
		parked := owned(s, sim.ShipID, "kade", "Kade")
		s.stand(parked, 0, pos.Add(sim.Vec{1, 0, -6}), q)
		if s.inSpace() {
			if at, _, ok := s.freePad(s.stations[0]); !ok || at.Sub(pos).Len() < 5 {
				t.Fatalf("a ship may park on its pad: %v", at)
			}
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
		s.reg.PlaceByID("space").Stations = r.space.stations
		s.ferries.lines = newFerries(s.reg).lines
		s.ferries.clock = func() float64 { return 240000 + start + time.Since(t0).Seconds() }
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
				c.entity.State = s.ferryFoot(s.stationFerry(), s.ferryHere(), c)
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
	want, _, _ := r.space.ferryAt(r.space.stationFerry(), r.space.stationFerry().at)
	if v == nil || c.seat != 4 || c.seatVehicle != v.ent.ID || !v.ent.Data.(*sim.ShipState).Rail || sim.Vec(v.ent.Pos).Sub(want).Len() > 400 {
		t.Fatalf("in space: seat %d of %+v, want it near %v", c.seat, v, want)
	}
	r.space.mu.Unlock()
	skip(240 + 59.5)
	eventually(t, "it lands", func() bool {
		r.space.mu.Lock()
		defer r.space.mu.Unlock()
		return r.space.stationFerry().open && r.space.vehicles[ferryID].ent.Flags&protocol.FlagGrounded != 0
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

// The lines between the port and the bases, on a host without the mesh: they
// keep their timetable, clear of the ground, of everything solid and of each other.
func TestFerryLines(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	defer s.CloseAll()
	lines := s.ferries.lines[1:]
	if len(lines) != 3 {
		t.Fatalf("%d lines to the bases", len(lines))
	}
	for _, f := range lines {
		for end := range 2 {
			// It stands on something level: the ground, or a deck over it.
			pos, q := s.ferryStands(f, end)
			for r := 0.0; r <= 13.5; r += 1.5 {
				for a := range 12 {
					sin, cos := math.Sincos(float64(a) * math.Pi / 6)
					p := pos.Add(sim.Rotate(q, sim.Vec{r * sin, 0, r * cos}))
					up := terrain.Normalize(p)
					h := p.Len() - s.terrain.SampleRadius(up)
					deck := slices.ContainsFunc(s.solid, func(c protocol.Collider) bool {
						return sim.ColliderWithin(p.Sub(up.Scale(.2)), .1, c) && !sim.ColliderWithin(p.Add(up.Scale(.2)), .1, c)
					})
					if math.Abs(h) > .15 && !deck {
						t.Errorf("%s, end %d: nothing to stand on %.1f m from the middle, %.2f m over the ground", f.ID, end, r, h)
					}
				}
			}
		}
	}
	top := map[string]float64{}
	last, lastV := map[string]sim.Vec{}, map[string]sim.Vec{}
	for i := range 240 * sim.TickHz {
		sec := float64(i) / sim.TickHz
		ferryStep(s, sec)
		for n, f := range lines {
			e := s.vehicles[f.id].ent
			pos, q := sim.Vec(e.Pos), sim.Quat(e.Quat)
			if i > 0 {
				vel := pos.Sub(last[f.ID]).Scale(sim.TickHz)
				top[f.ID] = max(top[f.ID], vel.Len())
				if a := vel.Sub(lastV[f.ID]).Len() * sim.TickHz; i > 1 && a > 12 {
					t.Fatalf("%s at %.2f s accelerates by %.0f m/s2", f.ID, sec, a)
				}
				lastV[f.ID] = vel
			}
			last[f.ID] = pos
			if i%4 != 0 {
				continue
			}
			for _, o := range lines[:n] {
				if d := pos.Sub(sim.Vec(s.vehicles[o.id].ent.Pos)).Len(); d < 40 {
					t.Fatalf("at %.1f s %s and %s are %.0f m apart", sec, f.ID, o.ID, d)
				}
			}
			if d := pos.Sub(sim.Vec(s.vehicles[ferryID].ent.Pos)).Len(); d < 23 {
				t.Fatalf("at %.1f s %s is %.0f m from the station's", sec, f.ID, d)
			}
			grounded := e.Flags&protocol.FlagGrounded != 0
			low := 1e9
			for x := -4.0; x <= 4; x += 4 {
				for z := -7.0; z <= 7; z += 3.5 {
					at := pos.Add(sim.Rotate(q, sim.Vec{x, 3.6, z}))
					low = min(low, at.Len()-3.6-s.terrain.SampleRadius(terrain.Normalize(at)))
					for _, c := range s.solid {
						if sim.ColliderWithin(at, 2.5, c) {
							t.Fatalf("%s at %.1f s, %v is in %+v", f.ID, sec, at, c)
						}
					}
				}
			}
			// Between the two climbs, well over the hills.
			if over := pos.Len() - terrain.HavenRadius; over > ferryHeight-1 && low < 40 || !grounded && low < -.3 {
				t.Fatalf("%s at %.1f s is %.0f m over the ground", f.ID, sec, low)
			}
		}
	}
	t.Logf("top speeds %v", top)
	// The timetable, as everybody is told it.
	for _, c := range []struct {
		line       int
		sec        float64
		state      string
		end        int
		tick, next float64
		open       bool
	}{
		{0, 0, ferryBoarding, 0, 40, 100, true}, // Breakwater's leaves the port 40 s after the full round
		{0, 38, ferryBoarding, 0, 2, 62, false},
		{0, 70, ferryAway, 1, 30, 160, false},
		{0, 101, ferryBoarding, 1, 69, 129, true},
		{0, 200, ferryAway, 0, 30, 140, false},
		{1, 119, ferryBoarding, 0, 1, 61, false},
		{2, 201, ferryAway, 1, 59, 189, false},
	} {
		ferryStep(s, c.sec)
		f := lines[c.line]
		in := func(tick uint32) float64 { return float64(tick-s.tickNo) / sim.TickHz }
		if n := f.note; n.State != c.state || n.End != c.end || f.open != c.open || n.Line != f.ID || n.Vehicle != f.Vehicle ||
			math.Abs(in(n.Tick)-c.tick) > .6 || math.Abs(in(n.Next)-c.next) > .6 {
			t.Errorf("%s at %v s: %+v (in %.1f, %.1f s), open %v", f.ID, c.sec, n, in(n.Tick), in(n.Next), f.open)
		}
		for end, at := range f.note.Stops {
			if pos, _ := s.ferryStands(f, end); at != pos || pos.Len() < 1400 {
				t.Errorf("%s says it stands at %v, end %d is at %v", f.ID, at, end, pos)
			}
		}
	}
}

// Somebody rides from the port to Breakwater without the mesh, seated by the
// crew, and finds the ground at the foot of the ramp when they get out.
func TestFerryLineRide(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	f := s.ferries.lines[1]
	ferryStep(s, 20)
	v := s.vehicles[f.id]
	c := ferryRider(s, sim.Vec{})
	pad, q := s.ferryStands(f, 0)
	c.entity.State.Pos = pad.Add(sim.Rotate(q, sim.Vec{0, 1.4, -3}))
	ferryStep(s, 37)
	if c.seat < 3 || c.seatVehicle != v.ent.ID {
		t.Fatalf("not seated: %d", c.seat)
	}
	if s.disembark(c); c.seat == 0 {
		t.Fatal("got out with the ramp shut")
	}
	ferryStep(s, 70)
	if c.seat < 3 {
		t.Fatal("lost the seat on the way")
	}
	parked := owned(s, sim.ShipID, "kade", "Kade")
	far, lies := s.ferryStands(f, 1)
	s.mu.Lock()
	s.stand(parked, 0, far.Add(sim.Rotate(lies, sim.Vec{1, 0, -6})), lies)
	parked.look() // on a deck it is at rest once it has been seen twice in one place
	parked.look()
	s.mu.Unlock()
	ferryStep(s, 95)
	if d := sim.Vec(parked.ent.Pos).Sub(far).Len(); d < 9.9 || d > 60 {
		t.Errorf("the ship on the base's pad is %.1f m from it", d)
	}
	ferryStep(s, 105)
	if s.disembark(c); c.seat != 0 {
		t.Fatal("does not get out at Breakwater")
	}
	if d := c.entity.State.Pos.Sub(far).Len(); d > 6 {
		t.Errorf("got up %.1f m from the pad's middle", d)
	}
	// Somebody under it as it comes down is put at the foot of its ramp.
	c.entity.State.Pos = far
	ferryStep(s, 240+99)
	if p := inFerry(c.entity.State.Pos, far, lies); p[2] > -11 || math.Abs(p[1]) > .3 {
		t.Errorf("under it, put down at %v", p)
	}
}
