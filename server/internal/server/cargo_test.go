package server

import (
	"math"
	"testing"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/freight"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// cargoHost is a place with the ships of the freight, and models for all of
// them: one that is missing in the data has the shuttle's, in its own size.
func cargoHost(t *testing.T, place string) *Server {
	t.Helper()
	s, err := NewPlanet(place)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(s.CloseAll)
	for i := range s.reg.Freight.Ways {
		for kind, id := range s.reg.Freight.Ways[i].Ships {
			if s.reg.Vehicles[id] != nil {
				continue
			}
			def := *s.reg.Vehicles["ship.shuttle"]
			def.ID, def.Hull = id, defs.VehicleHull{Spheres: def.Hull.Spheres}
			def.Hull.Box.Center, def.Hull.Box.Half = [3]float64{0, 7, 0}, [3]float64{18, 9, 22}
			if kind == freight.Carrier {
				def.Hull.Box.Center, def.Hull.Box.Half = [3]float64{0, 6, 0}, [3]float64{14, 14, 88}
			}
			s.reg.Vehicles[id] = &def
		}
	}
	if err := s.SetStore(openTestStore(t)); err != nil {
		t.Fatal(err)
	}
	if err := s.SetFreight("1"); err != nil {
		t.Fatal(err)
	}
	return s
}

// at steps the ships to sec seconds after the run of a mover began.
func (s *Server) cargoStep(faction string, run freight.Run, sec float64) {
	s.lots.told[faction].runs = []freight.Run{run}
	s.ferries.at = float64(run.Since)/1000 + sec
	s.stepCargo()
}

// The lift is at the yard until it is sent, at the station when it is due, stands
// there while it is unloaded, and at home while it is loaded; it comes to
// nothing solid on the way, and never jumps.
func TestCargoLift(t *testing.T) {
	for _, w := range []string{"tidemark", "cinderbank", "ilex"} {
		s := cargoHost(t, w)
		s.mu.Lock()
		c := s.lots.ships[0]
		if c.mover.ID != freight.Lift || len(s.lots.ships) != 2 {
			t.Fatalf("%s has %d ships", w, len(s.lots.ships))
		}
		f := c.way.Faction
		s.stepCargo()
		v := s.vehicles[c.id]
		if v == nil || v.ent == nil || v.bank().Public != sim.PublicFreight {
			t.Fatalf("%s: no lift at the yard", w)
		}
		at := func() sim.Vec { return sim.Vec(v.ent.Pos) }
		stands := func() bool { return v.ent.Flags&protocol.FlagGrounded != 0 }
		home, berth := at(), sim.Vec(c.st.At(c.x, 0, liftBerth))
		if h := home.Len() - s.reg.Planet.Radius; !stands() || math.Abs(h-c.way.Yard.Height) > 2 {
			t.Errorf("%s: it stands %v, %.1f m up", w, stands(), h)
		}
		solids := c.st.Colliders()
		for _, run := range []freight.Run{{ID: "lift", State: "out", Since: 1e9, Due: 1e9 + 60000}, {ID: "lift", State: "back", Since: 1e9 + 61000, Due: 1e9 + 121000}} {
			last, fastest := at(), 0.0
			for i := 0; i <= 60*20; i++ {
				s.cargoStep(f, run, float64(i)/20)
				step := at().Sub(last).Len() * 20
				fastest, last = max(fastest, step), at()
				for _, b := range solids {
					if d := boxGap(b, at(), sim.Quat(v.ent.Quat), c.def.Hull.Box.Center, c.def.Hull.Box.Half); d {
						t.Fatalf("%s %s: in a wall of the station after %.1f s, %v", w, run.State, float64(i)/20, inFerry(at(), sim.Vec(c.st.Pos), sim.QuatFromBasis(terrain.Tangent(c.st.Pos))))
					}
				}
			}
			end := berth
			if run.State == "back" {
				end = home
			}
			if at().Sub(end).Len() > .01 || fastest > 90 {
				t.Errorf("%s %s: ends %.2f m off, at most %.0f m/s", w, run.State, at().Sub(end).Len(), fastest)
			}
			if run.State == "back" {
				s.cargoStep(f, run, 6)
				if !stands() || at().Sub(berth).Len() > .01 {
					t.Errorf("%s: it does not wait to be unloaded", w)
				}
				s.cargoStep(f, run, 46)
				if !stands() || at().Sub(home).Len() > .01 {
					t.Errorf("%s: it does not wait to be loaded", w)
				}
			}
		}
		s.lots.told[f].runs = nil
		s.stepCargo()
		if !stands() || at().Sub(home).Len() > .01 {
			t.Errorf("%s: it is not at home between two trips", w)
		}
		s.mu.Unlock()
	}
}

// boxGap is whether a hull standing at pos meets the box b.
func boxGap(b protocol.Collider, pos sim.Vec, q sim.Quat, mid, half [3]float64) bool {
	// Points of the hull every 4 m, in the box's frame.
	bq := sim.Quat{float64(b.Quat[0]), float64(b.Quat[1]), float64(b.Quat[2]), float64(b.Quat[3])}
	bc := sim.Vec{float64(b.Center[0]), float64(b.Center[1]), float64(b.Center[2])}
	if bc.Sub(pos).Len() > sim.Vec(half).Len()+sim.Vec(mid).Len()+math.Hypot(math.Hypot(float64(b.Half[0]), float64(b.Half[1])), float64(b.Half[2])) {
		return false
	}
	n := [3]int{}
	for i := range n {
		n[i] = int(math.Ceil(half[i]/2)) + 1
	}
	for x := range n[0] {
		for y := range n[1] {
			for z := range n[2] {
				f := func(i, k int) float64 { return mid[i] - half[i] + 2*half[i]*float64(k)/float64(n[i]-1) }
				p := inFerry(pos.Add(sim.Rotate(q, sim.Vec{f(0, x), f(1, y), f(2, z)})), bc, bq)
				if math.Abs(p[0]) < float64(b.Half[0]) && math.Abs(p[1]) < float64(b.Half[1]) && math.Abs(p[2]) < float64(b.Half[2]) {
					return true
				}
			}
		}
	}
	return false
}

// The freighter lies at the home pier, is seen to leave, is nowhere, is seen to
// come to the Frontier's, and the same back. The two hosts do not talk.
func TestCargoFreighter(t *testing.T) {
	there := cargoHost(t, "conflict")
	for _, w := range []string{"tidemark", "cinderbank", "ilex"} {
		home := cargoHost(t, w)
		f := home.lots.ships[1].way.Faction
		var pier *cargoShip
		for _, c := range there.lots.ships {
			if c.way.Faction == f {
				pier = c
			}
		}
		if pier == nil {
			t.Fatalf("no pier for %s", f)
		}
		berth := home.lots.ships[1]
		out := freight.Run{ID: "carrier", State: "out", Since: 1e9, Due: 1e9 + 300000}
		back := freight.Run{ID: "carrier", State: "back", Since: 1e9 + 301000, Due: 1e9 + 601000}
		for _, c := range []struct {
			run         freight.Run
			sec         float64
			home, there string
		}{
			{out, 0, "stands", ""}, {out, 1, "flies", ""}, {out, 39, "flies", ""}, {out, 41, "", ""}, {out, 259, "", ""}, {out, 261, "", "flies"}, {out, 300, "", "flies"},
			{back, 0, "", "stands"}, {back, 59, "", "stands"}, {back, 61, "", "flies"}, {back, 101, "", ""}, {back, 184, "", ""}, {back, 186, "flies", ""}, {back, 224, "flies", ""}, {back, 226, "stands", ""}, {back, 300, "stands", ""},
		} {
			for _, h := range []struct {
				s    *Server
				ship *cargoShip
				want string
			}{{home, berth, c.home}, {there, pier, c.there}} {
				h.s.mu.Lock()
				h.s.cargoStep(f, c.run, c.sec)
				is := ""
				if v := h.s.vehicles[h.ship.id]; v != nil && v.ent != nil {
					if is = "flies"; v.ent.Flags&protocol.FlagGrounded != 0 {
						is = "stands"
					}
				}
				h.s.mu.Unlock()
				if is != h.want {
					t.Errorf("%s %s after %v s at %s: %q, want %q", f, c.run.State, c.sec, h.s.Place(), is, h.want)
				}
			}
		}
		// Every step of what is seen: no wall, no jump, and at rest at the end.
		for _, h := range []struct {
			s        *Server
			ship     *cargoShip
			run      freight.Run
			from, to float64
		}{{home, berth, out, 0, 39.9}, {there, pier, out, 260.1, 300}, {there, pier, back, 0, 99.9}, {home, berth, back, 185.1, 300}} {
			h.s.mu.Lock()
			solids, last := h.ship.st.Colliders(), sim.Vec{}
			for sec := h.from; sec <= h.to+.001; sec += .1 {
				h.s.cargoStep(f, h.run, sec)
				v := h.s.vehicles[h.ship.id]
				at := sim.Vec(v.ent.Pos)
				if last != (sim.Vec{}) && at.Sub(last).Len() > 100./10 {
					t.Fatalf("%s %s: jumps %.0f m after %.1f s", f, h.run.State, at.Sub(last).Len(), sec)
				}
				last = at
				for _, b := range solids {
					if boxGap(b, at, sim.Quat(v.ent.Quat), h.ship.def.Hull.Box.Center, h.ship.def.Hull.Box.Half) {
						t.Fatalf("%s %s: in a wall of %s after %.1f s", f, h.run.State, h.ship.st.ID, sec)
					}
				}
			}
			h.s.mu.Unlock()
		}
	}
}

// Nobody gets aboard, whoever stands under it is put aside, and who stands in it
// when it leaves stays behind.
func TestCargoMovesNobody(t *testing.T) {
	s := cargoHost(t, "tidemark")
	who := ferryRider(s, 1, sim.Vec{})
	s.mu.Lock()
	defer s.mu.Unlock()
	defer delete(s.clients, who.id) // nobody is at the other end of them
	s.stepCargo()
	c := s.lots.ships[0]
	v := s.vehicles[c.id]
	who.entity.State.Pos = sim.Vec(v.ent.Pos).Add(terrain.Normalize(sim.Vec(v.ent.Pos)).Scale(.1))
	run := freight.Run{ID: "lift", State: "out", Since: 1e9, Due: 1e9 + 60000}
	was := who.entity.State.Pos
	s.cargoStep("compact", run, .1)
	if d := who.entity.State.Pos.Sub(was).Len(); d < 25 || d > 200 {
		t.Errorf("who stood in it is %.0f m from there", d)
	}
	// Under the berth it comes home to.
	back := freight.Run{ID: "lift", State: "back", Since: 1e9 + 61000, Due: 1e9 + 121000}
	s.cargoStep("compact", back, 20)
	who.entity.State.Pos = was
	for sec := 20.; sec <= 60; sec += .05 { // it closes in for the last 40 m
		s.cargoStep("compact", back, sec)
	}
	if d := who.entity.State.Pos.Sub(was).Len(); d < 25 {
		t.Errorf("who stood on its pad is %.0f m from there", d)
	}
	for seat := 1; seat <= v.bank().Def.Crew; seat++ {
		if !v.bank().ForCrew(uint16(seat)) {
			t.Errorf("seat %d is for anybody", seat)
		}
	}
}
