package server

import (
	"math"
	"slices"
	"testing"

	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// The scheduled shuttle (docs/SHUTTLE.md).

func ferryHost(t *testing.T) *Server {
	t.Helper()
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	return s
}

// ferryStep takes it to sec seconds after it left the port.
func ferryStep(s *Server, sec float64) *vehicle {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.ferries.clock = func() float64 { return 240000 + sec }
	s.tickNo++
	s.stepFerries(s.tickNo)
	s.syncWorldEnts()
	return s.vehicles[s.stationFerry().id]
}

// One that is taken in from another host (arriveIn) stays the shuttle.
func TestFerryComesInAsOne(t *testing.T) {
	s := ferryHost(t)
	s.mesh = &meshState{place: mesh.Place{ID: "haven"}, here: s.reg.PlaceByID("haven"), secret: testSecret, trips: map[uint32]*trip{}}
	row := ferryStep(s, 5).Vehicle
	s.mu.Lock()
	defer s.mu.Unlock()
	v := s.arriveIn(&shipSnapshot{Vehicle: row, Loaner: true})
	b := s.stand(v, 0, sim.Vec{0, 3000, 0}, sim.Quat{0, 0, 0, 1}).Data.(*sim.ShipState)
	if v.rail != sim.PublicFerry || !b.Rail || b.Public != sim.PublicFerry {
		t.Errorf("rail %q, state %+v", v.rail, b)
	}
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
		c := ferryRider(s, 0, sim.Vec{})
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

// ferryPad is the station line's pad at an end.
func (s *Server) ferryPad(end int) (sim.Vec, sim.Quat) { return s.ferryStands(s.stationFerry(), end) }

func TestFerryRound(t *testing.T) {
	s := ferryHost(t)
	var last, lastV sim.Vec
	top := 0.0
	for i := 0; i < 240*sim.TickHz; i++ {
		sec := float64(i) / sim.TickHz
		v := ferryStep(s, sec)
		if v == nil {
			t.Fatalf("at %.1f s it is nowhere", sec)
		}
		pos := sim.Vec(v.ent.Pos)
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
				for _, c := range s.solid {
					if sim.ColliderWithin(at, 2.5, c) {
						t.Fatalf("at %.1f s, %v is in %+v", sec, at, c)
					}
				}
			}
		}
	}
	t.Logf("top speed %.0f m/s", top)
	if top > 60 {
		t.Errorf("too fast: %.0f m/s", top)
	}
}

func TestFerryTimetable(t *testing.T) {
	s := ferryHost(t)
	f := s.stationFerry()
	for _, c := range []struct {
		sec        float64
		state      string
		end        int
		tick, next float64 // seconds from then
		open       bool
	}{
		{0, ferryAway, 1, 60, 180, false},
		{70, ferryBoarding, 1, 50, 110, true},
		{117, ferryBoarding, 1, 3, 63, false},
		{175, ferryAway, 0, 5, 125, false},
		{181, ferryBoarding, 0, 59, 119, true},
		{237, ferryBoarding, 0, 3, 63, false},
	} {
		ferryStep(s, c.sec)
		if f.note.State != c.state || f.note.End != c.end || f.open != c.open {
			t.Errorf("at %v s: %s at %d, open %v", c.sec, f.note.State, f.note.End, f.open)
		}
		for tick, want := range map[uint32]float64{f.note.Tick: c.tick, f.note.Next: c.next} {
			if got := float64(tick-s.tickNo) / sim.TickHz; math.Abs(got-want) > .6 {
				t.Errorf("at %v s: in %.1f s, want %v", c.sec, got, want)
			}
		}
	}
}

// ferryRider is somebody with a stream, on foot at a place in the frame of the shuttle
// on its pad at an end.
func ferryRider(s *Server, end int, at sim.Vec) *client {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.nextID++
	c := &client{srv: s, id: s.nextID, char: "c", done: make(chan struct{}), ident: &identity{mesh: &meshSession{}}}
	pos, q := s.ferryPad(end)
	st := sim.SpawnState(s.terrain)
	st.Pos = pos.Add(sim.Rotate(q, at))
	c.entity = &entity{ID: c.id, State: st, PrevLook: st.Facing, Health: 100}
	c.vitals = sim.Vitals{Health: 100}
	s.clients[c.id] = c
	return c
}

func (s *Server) ferryPart(end int, c *client) sim.Vec {
	pos, q := s.ferryPad(end)
	return inFerry(c.entity.State.Pos, pos, q)
}

// One walks in over the ramp, sits down, gets up, and walks out again.
func TestFerryWalkIn(t *testing.T) {
	s := ferryHost(t)
	for end, sec := range []float64{200, 80} {
		v := ferryStep(s, sec)
		c := ferryRider(s, end, sim.Vec{0, 0, -14})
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
		if p := s.ferryPart(end, c); math.Abs(p[1]-1.4) > .1 || p[2] < 1.5 || p[2] > 3 {
			t.Fatalf("end %d: walked in to %v", end, p)
		}
		if s.board(c, protocol.Board{VehicleID: v.ent.ID, Seat: 1}); c.seat != 0 {
			t.Fatal("took the pilot's seat")
		}
		if s.board(c, protocol.Board{VehicleID: v.ent.ID, Seat: 5}); c.seat != 5 {
			t.Fatalf("no seat on the bench: %d", c.seat)
		}
		if s.disembark(c); c.seat != 0 || math.Abs(s.ferryPart(end, c)[1]-1.4) > .1 {
			t.Fatalf("got up into seat %d at %v", c.seat, s.ferryPart(end, c))
		}
		walk(-1, 6)
		if p := s.ferryPart(end, c); math.Abs(p[1]) > .3 || p[2] > -12 {
			t.Fatalf("end %d: walked out to %v", end, p)
		}
	}
}

// When the ramp shuts, those inside get seats while there are any; nobody gets
// in or out after that. Who has no seat is set down, and it flies.
func TestFerryLeavesRegardless(t *testing.T) {
	s := ferryHost(t)
	v := ferryStep(s, 230)
	var in []*client
	for i := range 8 {
		in = append(in, ferryRider(s, 0, sim.Vec{0, 1.4, -6 + float64(i)}))
	}
	outside := ferryRider(s, 0, sim.Vec{0, 0, -13})
	ferryStep(s, 236.5)
	sat := 0
	for _, c := range in {
		if c.seat > 2 {
			sat++
		} else if p := s.ferryPart(0, c); p[2] > -11 {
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
	if v = ferryStep(s, 240.1); v.ent.Flags&protocol.FlagGrounded != 0 || first.seat == 0 {
		t.Fatal("it did not leave with them")
	}
}

// What stands on its pad is moved when it comes in.
func TestFerryPadIsKept(t *testing.T) {
	for end, sec := range []float64{173, 53} {
		s := ferryHost(t)
		s.mu.Lock()
		pos, q := s.ferryPad(end)
		parked := owned(s, sim.ShipID, "kade", "Kade")
		s.stand(parked, 0, pos.Add(sim.Vec{1, 0, -6}), q)
		if end == 1 {
			if at, _, ok := s.freePad(s.stations[0]); !ok || at.Sub(pos).Len() < 5 {
				t.Fatalf("a ship may park on its pad: %v", at)
			}
		}
		s.mu.Unlock()
		c := ferryRider(s, end, sim.Vec{0, 0, 2})
		ferryStep(s, sec)
		if d := sim.Vec(parked.ent.Pos).Sub(pos).Len(); d < 9.9 || d > 60 {
			t.Errorf("end %d: the ship is %.1f m from the pad", end, d)
		}
		ferryStep(s, sec+6)
		if p := s.ferryPart(end, c); p[2] > -11 {
			t.Errorf("end %d: somebody stands under it at %v", end, p)
		}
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
			if d := pos.Sub(sim.Vec(s.vehicles[s.stationFerry().id].ent.Pos)).Len(); d < 23 {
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
	c := ferryRider(s, 0, sim.Vec{})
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
