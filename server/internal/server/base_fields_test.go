package server

import (
	"math"
	"slices"
	"testing"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// The landing fields inside the faction bases (docs/HAVEN.md "Landing fields
// of the bases"), each in its zone's tangent frame.
func TestHavenBaseFields(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	defer s.CloseAll()
	for _, base := range []struct {
		zone           string
		x, z, deck     float64
		yaw            float64 // where the nose points, degrees from +Z towards +X
		way            [][2]float64
		trail          [][2]float64 // from Haven through the base's own gate
		crew           string
		sealed         bool       // nobody gets onto the deck but by its walkway
		walkway, waywd [2]float64 // the middle and the half width of the opening in the edge
		entry          float64    // how far the entrance walk reaches from the zone's middle along yaw: who stands on it is inside
	}{
		{
			zone: "compact", x: 34, z: -38, deck: 2.4, yaw: 180, crew: "npc.haven.bosun", sealed: true,
			way:     [][2]float64{{0, -4}, {0, 13}, {2, 14.4}, {22, 14.4}, {24, 12}, {24, 5}, {24, -10}, {24, -19}, {27.5, -19.6}, {34, -24.4}, {34, -26.4}},
			trail:   [][2]float64{{-3, -40}, {0, -28}, {0, -16}, {0, -4}},
			walkway: [2]float64{24, -17}, waywd: [2]float64{2.2, 3},
		},
		{
			zone: "league", x: -8.69, z: -41.29, yaw: 197.325, crew: "npc.haven.yardmaster",
			way:   [][2]float64{{0, 0}, {3.5, -2.1}, {-.65, -15.5}, {-1.84, -19.33}, {-5.17, -30.03}},
			trail: [][2]float64{{-38.2, 11.9}, {-11.46, 3.57}, {0, 0}},
		},
		{
			zone: "assembly", x: 28.55, z: -9.22, deck: 2, yaw: 71.037, crew: "npc.haven.ranger", sealed: true, entry: 21,
			way: [][2]float64{{30, 13}, {18, 6.2}, {-2.84, -.98}, {-.89, -6.65}, {1.06, -12.32}, {3.01, -18}, {11.52, -15.07},
				{13, -20}, {11.52, -15.07}, {9, -10.4}, {11.52, -15.07}, {17.39, -13.05}},
			trail:   [][2]float64{{46.16, 23.9}, {30, 13}, {18, 6.2}, {6.6, 2.3}},
			walkway: [2]float64{14.4, -14}, waywd: [2]float64{2.6, 2.6},
		},
	} {
		t.Run(base.zone, func(t *testing.T) {
			up := terrain.Normalize(sim.Vec(s.reg.Zones[base.zone].OriginDir))
			north, east := yawBasis(up)
			at := func(x, z, h float64) sim.Vec {
				d := terrain.Normalize(up.Scale(terrain.HavenRadius).Add(east.Scale(x)).Add(north.Scale(z)))
				return d.Scale(s.terrain.SampleRadius(d) + h)
			}
			local := func(p sim.Vec) (x, z, h float64) {
				k := terrain.HavenRadius / p.Dot(up)
				return p.Dot(east) * k, p.Dot(north) * k, p.Len() - s.terrain.SampleRadius(terrain.Normalize(p))
			}
			var solid []protocol.Collider
			for _, col := range s.solid {
				if (sim.Vec{float64(col.Center[0]), float64(col.Center[1]), float64(col.Center[2])}).Sub(at(0, 0, 0)).Len() < 110 {
					solid = append(solid, col)
				}
			}
			walk := func(t *testing.T, stops [][2]float64, h float64) float64 {
				t.Helper()
				p := sim.SpawnState(s.terrain)
				p.Pos, p.Grounded = at(stops[0][0], stops[0][1], h), true
				look := p.Facing
				for _, stop := range stops[1:] {
					for i := 0; ; i++ {
						x, z, _ := local(p.Pos)
						if math.Hypot(stop[0]-x, stop[1]-z) < .35 {
							break
						}
						if i == 25*sim.TickHz {
							t.Fatalf("blocked on the way to %v at %.1f, %.1f", stop, x, z)
						}
						goal := at(stop[0], stop[1], p.Pos.Len()-terrain.HavenRadius)
						look = sim.Step(&p, sim.Input{MoveY: 1, Look: goal.Sub(p.Pos), Colliders: solid}, look, s.terrain, sim.DT)
					}
				}
				_, _, h = local(p.Pos)
				return h
			}
			sn, cs := math.Sincos(base.yaw * math.Pi / 180)
			// Metres to the right of the nose and ahead of the middle.
			pad := func(right, ahead float64) (x, z float64) {
				return base.x + right*cs + ahead*sn, base.z - right*sn + ahead*cs
			}
			t.Run("base to ramp", func(t *testing.T) {
				if fx, fz := pad(0, -11.8); math.Hypot(fx-base.way[len(base.way)-1][0], fz-base.way[len(base.way)-1][1]) > .7 {
					t.Fatalf("the way does not end at the foot of the ramp, %.1f, %.1f", fx, fz)
				}
				if h := walk(t, base.way, 0); math.Abs(h-base.deck) > .06 {
					t.Fatalf("%.2f m up at the ramp, the deck is at %.2f", h, base.deck)
				}
				back := slices.Clone(base.way)
				slices.Reverse(back)
				walk(t, back, base.deck)
			})
			t.Run("trail from Haven", func(t *testing.T) {
				walk(t, base.trail, 0)
				back := slices.Clone(base.trail)
				slices.Reverse(back)
				walk(t, back, 0)
			})
			hit := func(p sim.Vec, r float64) bool {
				return slices.ContainsFunc(solid, func(col protocol.Collider) bool { return sim.ColliderWithin(p, r, col) })
			}
			t.Run("clear pad", func(t *testing.T) {
				for r := 0.; r <= 13.5; r += .5 {
					n := math.Ceil(1 + 4*math.Pi*r)
					for i := 0.; i < n; i++ {
						a, b := math.Sincos(2 * math.Pi * i / n)
						x, z := pad(r*a, r*b)
						if base.deck > 0 && !hit(at(x, z, base.deck-.2), .01) {
							t.Fatalf("no deck at %.1f, %.1f", x, z)
						}
						if g := at(x, z, 0).Len() - terrain.HavenRadius; math.Abs(g) > .1 {
							t.Fatalf("the ground is %.2f m off the datum at %.1f, %.1f", g, x, z)
						}
						for h := .2; h < 25; h += 1.2 {
							if hit(at(x, z, base.deck+h), .15) {
								t.Fatalf("something solid %.1f m over the pad at %.1f, %.1f", h, x, z)
							}
						}
					}
				}
				for side := -2.; side <= 2; side++ {
					x, z := pad(side, -13.5)
					if hit(at(x, z, base.deck+sim.BodySphereH), sim.BodyRadius+.05) {
						t.Fatalf("no room to be put down at %.1f, %.1f", x, z)
					}
				}
			})
			t.Run("edge", func(t *testing.T) {
				if base.deck == 0 {
					t.Skip("on the ground")
				}
				for i := 0.; i < 90; i++ {
					a, b := math.Sincos(2 * math.Pi * i / 90)
					p := sim.SpawnState(s.terrain)
					x, z := pad(12.5*a, 12.5*b)
					p.Pos, p.Grounded = at(x, z, base.deck), true
					look := p.Facing
					fx, fz := pad(60*a, 60*b)
					for n := 0; n < 5*sim.TickHz; n++ {
						look = sim.Step(&p, sim.Input{MoveY: 1, ActionMask: sim.ActionSprint, Look: at(fx, fz, base.deck).Sub(p.Pos), Colliders: solid}, look, s.terrain, sim.DT)
						px, pz, h := local(p.Pos)
						if math.Abs(px-base.walkway[0]) < base.waywd[0] && math.Abs(pz-base.walkway[1]) < base.waywd[1] {
							break
						}
						if h < base.deck-.3 {
							t.Fatalf("walked off the edge at %.1f, %.1f", px, pz)
						}
					}
				}
			})
			t.Run("sealed", func(t *testing.T) {
				if !base.sealed {
					t.Skip("on the ground, or open to its own garden")
				}
				sn, cs := math.Sincos(base.yaw * math.Pi / 180)
				ran := 0
				defer func() { t.Logf("%d of 240 starts have room", ran) }()
				for i := 0.; i < 240; i++ {
					a, b := math.Sincos(2 * math.Pi * i / 120)
					r := 18 + 6*math.Floor(i/120) // from close by, and from farther off with a run
					p := sim.SpawnState(s.terrain)
					x, z := pad(r*a, r*b)
					if hit(at(x, z, sim.BodySphereH), sim.BodyRadius) {
						continue
					}
					ran++
					p.Pos, p.Grounded = at(x, z, 0), true
					look := p.Facing
					for n := 0; n < 6*sim.TickHz; n++ {
						look = sim.Step(&p, sim.Input{MoveY: 1, ActionMask: sim.ActionSprint | sim.ActionJump, Look: at(base.x, base.z, 0).Sub(p.Pos), Colliders: solid}, look, s.terrain, sim.DT)
						px, pz, h := local(p.Pos)
						if along, off := px*sn+pz*cs, px*cs-pz*sn; along > 0 && along < base.entry && math.Abs(off) < 3.2 {
							break // on the entrance walk, rails included: already through the gate
						}
						if h > base.deck-.2 && math.Hypot(px-base.x, pz-base.z) < 14.2 {
							t.Fatalf("climbed onto the deck at %.1f, %.1f from %.1f, %.1f", px, pz, x, z)
						}
					}
				}
			})
			t.Run("crew", func(t *testing.T) {
				found := false
				for tick := 0; tick < ticksOf(60); tick++ {
					s.tick()
					for _, r := range s.residents {
						if r.ent.Def != base.crew {
							continue
						}
						found = true
						if x, z, h := local(sim.Vec(r.ent.Pos)); math.Hypot(x-base.x, z-base.z) < 13.5 || math.Abs(h-base.deck) > .06 {
							t.Fatalf("%s at %.1f, %.1f, %.2f m up", base.crew, x, z, h)
						}
					}
				}
				if !found {
					t.Fatalf("no %s", base.crew)
				}
			})
		})
	}
}
