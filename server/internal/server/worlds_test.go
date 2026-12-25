package server

import (
	"testing"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// Every line of the planets beside Haven flies its round (docs/WORLDS.md): from
// the ground under a station to its deck and back, smoothly, through nothing.
func TestWorldLines(t *testing.T) {
	for _, id := range defs.Worlds {
		t.Run(id, func(t *testing.T) {
			t.Parallel()
			s, err := NewPlanet(id)
			if err != nil {
				t.Fatal(err)
			}
			s.solidIndex = sim.NewSolids(s.solid)
			over := func(p sim.Vec) float64 { return p.Len() - s.terrain.At(p).SampleRadius(terrain.Normalize(p)) }
			for _, f := range s.ferries.lines {
				port, _ := s.ferryStands(f, 0)
				if h := over(port); h < -.05 || h > .05 {
					t.Errorf("%s: its port is %.2f m over the ground", f.ID, h)
				}
				deck, q := s.ferryStands(f, 1)
				if h := over(deck); h < -.05 || h > .05 {
					t.Errorf("%s: it lands %.2f m over the deck", f.ID, h)
				}
				if up := sim.Rotate(q, sim.Vec{0, 1, 0}); up.Dot(terrain.Normalize(sim.Vec(f.dock.Pos))) < .999 {
					t.Errorf("%s: it does not stand on the deck", f.ID)
				}
				var last, lastV sim.Vec
				for i := 0; i < int(f.Round())*sim.TickHz; i++ {
					pos, _, q := s.ferryAt(f, float64(i)/sim.TickHz)
					vel := pos.Sub(last).Scale(sim.TickHz)
					if i > 1 && vel.Sub(lastV).Len()*sim.TickHz > 40 {
						t.Fatalf("%s: at %d s it accelerates by %.0f m/s2", f.ID, i/sim.TickHz, vel.Sub(lastV).Len()*sim.TickHz)
					}
					last, lastV = pos, vel
					if i%8 != 0 {
						continue
					}
					for x := -4.0; x <= 4; x += 4 {
						for z := -7.0; z <= 7; z += 3.5 {
							at := pos.Add(sim.Rotate(q, sim.Vec{x, 3.6, z}))
							for _, c := range s.solidIndex.Near(nil, at) {
								if sim.ColliderWithin(at, 2.5, c) {
									t.Fatalf("%s: at %d s it is in %+v", f.ID, i/sim.TickHz, c)
								}
							}
						}
					}
				}
			}
			if s.pack == nil && len(s.solid) > protocol.ColliderMax {
				t.Errorf("%d colliders", len(s.solid))
			}
			// Whoever comes stands in the open, and so does what is parked there.
			spots := []sim.Vec{sim.SpawnState(s.terrain).Pos}
			for range 6 {
				at, _ := sim.SpawnShip(s.terrain, spots[1:])
				spots = append(spots, at)
			}
			for i, p := range spots {
				up := terrain.Normalize(p)
				for _, c := range s.solid {
					if sim.ColliderWithin(p.Add(up.Scale(3)), 2.8, c) {
						t.Errorf("spot %d is in %+v", i, c)
					}
				}
			}
			t.Logf("%d colliders, %d residents", len(s.solid), len(s.residents))
		})
	}
}
