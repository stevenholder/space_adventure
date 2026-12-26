package server

import (
	"encoding/json"
	"math"
	"slices"
	"testing"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

func TestSoutheast(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	defer s.CloseAll()
	t.Run("Login frame", func(t *testing.T) {
		frame, err := protocol.ParseDefs(s.defsF[2:])
		if err != nil {
			t.Fatal(err)
		}
		var world struct {
			Security []defs.SecurityZone
			NPCs     map[string]json.RawMessage
		}
		if err = json.Unmarshal(frame.Data, &world); err != nil {
			t.Fatal(err)
		}
		if world.NPCs["npc.nera"] == nil {
			t.Fatal("shop missing from defs")
		}
		for _, id := range []string{"south00", "south01", "south02", "south03", "south04"} {
			if !slices.ContainsFunc(world.Security, func(z defs.SecurityZone) bool { return z.Zone == id && z.Security == "safe" }) {
				t.Fatalf("%s missing from the unscaled login payload", id)
			}
		}
		t.Logf("defs %d/%d bytes", len(frame.Data), defs.MaxPayload)
	})
	f, err := terrain.Decode(s.terrain.Encode())
	if err != nil {
		t.Fatal(err)
	}
	site := terrain.Southeast.Sites[0]
	x, u, z := terrain.Tangent(site.Up)
	point := func(e, n, h float64) sim.Vec {
		return terrain.Normalize(u.Scale(1514).Add(x.Scale(-e)).Add(z.Scale(n))).Scale(1514 + h)
	}
	if f.SampleRadius(u) > terrain.HavenSea {
		t.Fatal("dry riverbed under gates")
	}
	t.Run("Parked freight", func(t *testing.T) {
		v := s.reg.Vehicles["vehicle.truck.neutral"]
		at := point(0, 0, 0)
		q := sim.QuatFromBasis(z, u, x.Scale(-1))
		body := sim.VehicleCollider(v, at, q)
		p := sim.DisembarkState(v, s.terrain, at, q, s.collidersNear(0, at))
		if math.Abs(p.Pos.Len()-1514) > .1 {
			t.Fatal("dismounted below deck")
		}
		for _, end := range []float64{-20, 20} {
			goal := point(end, 3.6, 0)
			for i := 0; goal.Sub(p.Pos).Len() > .5; i++ {
				if i > 400 {
					t.Fatal("pedestrian blocked beside stopped truck")
				}
				cs := append(s.collidersNear(0, p.Pos), body)
				sim.Step(&p, sim.Input{MoveY: 1, Look: goal.Sub(p.Pos), Colliders: cs}, p.Facing, s.terrain, sim.DT)
			}
		}
	})
	t.Run("Inspection", func(t *testing.T) {
		p := sim.State{Pos: point(-85, 0, 0), Grounded: true, Facing: z}
		for _, q := range [][3]float64{{-74, 0, 0}, {-74, -11, 0}, {-53, -11, -7}, {53, -11, -7}, {74, -11, 0}, {74, -28, 0}, {62, -28, 0}, {62, -20, 0}, {62, -28, 0}, {74, -28, 0}, {74, 0, 0}, {85, 0, 0}, {85, 29, 0}} {
			target := point(q[0], q[1], q[2])
			for i := 0; i < 800; i++ {
				d := target.Sub(p.Pos)
				if d.Len() < .6 {
					break
				}
				sim.Step(&p, sim.Input{MoveY: 1, Look: d, Colliders: s.collidersNear(0, p.Pos)}, p.Facing, s.terrain, sim.DT)
				if i == 799 {
					t.Fatalf("to %v blocked at %.1f %.1f %.1f", q, -p.Pos.Dot(x), p.Pos.Dot(z), p.Pos.Len()-1514)
				}
			}
		}
	})
	// Waypoints are east, north, height over the district's datum. Each walk
	// starts on a lane. Use the same swept movement as a connected player.
	for _, visit := range []struct {
		name  string
		site  int
		stops [][3]float64
	}{
		{"Market keeper", 1, [][3]float64{{9, -13, 0}, {5, -8, .24}, {-10, -8, .24}, {-10, 7, .24}, {-30, 7, .24}, {-31, 11.1, .24}}},
		{"Pump shop", 1, [][3]float64{{27, -13, 0}, {27, 4, 0}, {27, 15, 0}, {25, 17, 0}}},
		{"Boarding house", 1, [][3]float64{{9, -13, 0}, {5, -8, .24}, {-39, -8, .24}, {-39, 21, .24}, {-38, 34, 0}}},
		{"Lookout", 2, [][3]float64{{0, 0, 0}, {6, 5, 0}, {27, 5, 14}, {25, 9, 14}}},
		{"Patrol room", 2, [][3]float64{{0, 0, 0}, {13, -30, 0}, {24, -30, 0}, {24, -24, 0}}},
		{"Bunks", 2, [][3]float64{{0, 0, 0}, {-24, 12, 0}, {-24, 23, 0}}},
		{"Glasshouse", 3, [][3]float64{{0, 0, 0}, {-13, 14, 0}, {-13, 26, 0}}},
		{"Packing bench", 3, [][3]float64{{30, 0, 0}, {30, 13, 0}, {30, 26, 0}}},
		{"Survey", 4, [][3]float64{{0, 0, 0}, {0, 19, 0}, {0, 28, 0}}},
	} {
		t.Run(visit.name, func(t *testing.T) {
			site := terrain.Southeast.Sites[visit.site]
			west, u, north := terrain.Tangent(site.Up)
			base := 1500 + site.Level
			at := func(v [3]float64) sim.Vec {
				return terrain.Normalize(u.Scale(base).Add(west.Scale(-v[0])).Add(north.Scale(v[1]))).Scale(base + v[2])
			}
			p := sim.State{Pos: at(visit.stops[0]), Grounded: true, Facing: north}
			p.Pos = terrain.Normalize(p.Pos).Scale(f.SampleRadius(terrain.Normalize(p.Pos)))
			for _, dest := range visit.stops[1:] {
				goal := at(dest)
				for tick := 0; p.Pos.Sub(goal).Len() > .63; tick++ {
					if tick == 700 {
						t.Fatalf("blocked before %v at %.2f %.2f height %.2f", dest, -p.Pos.Dot(west), p.Pos.Dot(north), p.Pos.Len()-base)
					}
					sim.Step(&p, sim.Input{MoveY: 1, Look: goal.Sub(p.Pos), Colliders: s.collidersNear(0, p.Pos)}, p.Facing, s.terrain, sim.DT)
				}
			}
			if visit.name == "Market keeper" {
				for _, e := range s.worldEnts {
					if e.Def != "npc.nera" {
						continue
					}
					look := cmdWorld{Pos: p.Pos, Up: terrain.Normalize(p.Pos), Look: north}
					if !inRange(look, s.reg.NPCs[e.Def], e.Pos) {
						t.Fatal("out of trading range from the customer side")
					}
					if sim.Rotate(e.Quat, sim.Vec{0, 0, 1}).Dot(north) > -.99 {
						t.Fatal("Nera turned away from the aisle")
					}
					return
				}
				t.Fatal("no market keeper")
			}
		})
	}
	for _, way := range terrain.Southeast.Roads {
		t.Run(way.Name, func(t *testing.T) {
			var path []sim.Vec
			grade := 0.
			for j, b := range way.Path[1:] {
				a := way.Path[j]
				m := int(math.Ceil(1500 * a.Sub(b).Len()))
				for k := range m {
					d := terrain.Normalize(a.Add(b.Sub(a).Scale(float64(k) / float64(m))))
					if math.Abs(f.SampleRadius(d)-s.terrain.SampleRadius(d)) > .0001 || !s.safeAt(d.Scale(1500)) {
						t.Fatal("unsafe or mismatched terrain")
					}
					if d.Sub(u).Len()*1500 > 99 {
						if f.SampleRadius(d) < 1499 {
							t.Errorf("submerged at %v", d)
							return
						}
						if len(path) > 0 {
							grade = max(grade, math.Abs(f.SampleRadius(d)-f.SampleRadius(path[len(path)-1])))
						}
					}
					path = append(path, d)
				}
			}
			path = append(path, way.Path[len(way.Path)-1])
			t.Logf("peak rise per metre %.3f", grade)
			if way.Width >= 4 && grade > .15 {
				t.Errorf("grade %.2f too steep", grade)
			}
			for _, reverse := range []bool{false, true} {
				if reverse {
					slices.Reverse(path)
				}
				a := path[0]
				r := f.SampleRadius(a)
				if a.Sub(u).Len()*1500 < 99 {
					r = 1514
				}
				p := sim.State{Pos: a.Scale(r), Grounded: true, Facing: path[1].Sub(a)}
				for k, target := range path {
					for ticks := 0; terrain.Normalize(p.Pos).Sub(target).Len()*1500 > .8; ticks++ {
						if ticks == 75 {
							t.Fatalf("walker reverse=%t blocked at %d/%d", reverse, k, len(path))
						}
						sim.Step(&p, sim.Input{MoveY: 1, Look: target.Scale(p.Pos.Len()).Sub(p.Pos), Colliders: s.collidersNear(0, p.Pos)}, p.Facing, s.terrain, sim.DT)
					}
				}
			}
			slices.Reverse(path)
			if way.Width < 4 {
				return
			}
			for _, reverse := range []bool{false, true} {
				if reverse {
					slices.Reverse(path)
				}
				a := path[0]
				h := terrain.Normalize(terrain.Cross(terrain.Cross(a, path[1]), a))
				v := sim.NewVehicleState(s.reg.Vehicles["vehicle.truck.neutral"])
				r := f.SampleRadius(a)
				if a.Sub(u).Len()*1500 < 99 {
					r = 1514
				}
				e := sim.Ent{Pos: a.Scale(r), Quat: sim.QuatFromBasis(terrain.Cross(a, h), a, h), Data: v}
				ctx := sim.StepCtx{Terrain: s.terrain, CollidersFor: s.collidersNear}
				k, idle := 0, 0
				for k < len(path) {
					pos := sim.Vec(e.Pos)
					d := terrain.Normalize(pos)
					if d.Sub(path[k]).Len()*1500 < 3 {
						k++
						idle = 0
						continue
					}
					target := path[k].Sub(d)
					dir := terrain.Normalize(target.Sub(d.Scale(d.Dot(target))))
					forward := sim.Rotate(e.Quat, sim.Vec{0, 0, 1})
					v.Steer = max(-1., min(1., -d.Dot(terrain.Cross(forward, dir))*6))
					v.Throttle = 0
					if forward.Dot(dir) > .8 && sim.Vec(e.Vel).Len() < 5 {
						v.Throttle = 1
					}
					sim.StepRover(&e, sim.DT, ctx)
					idle++
					if idle > 220 {
						t.Errorf("reverse=%t stuck at %d/%d %v height %.1f", reverse, k, len(path), d, pos.Len()-1500)
						break
					}
				}
			}
		})
	}
}

func TestReedmarketShift(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	defer s.CloseAll()
	var shop *sim.Ent
	for _, e := range s.worldEnts {
		if e.Def == "npc.nera" {
			shop = e
		}
	}
	if shop == nil || s.reg.NPCs[shop.Def].Kind != "shop" || len(s.reg.NPCs[shop.Def].Stock) == 0 {
		t.Fatal("missing market service")
	}
	observer := &client{entity: &entity{State: sim.State{Pos: shop.Pos}}}
	s.list = []*client{observer}
	visits := make([]int, len(s.residents))
	for i := 0; i < ticksOf(60); i++ {
		s.tickNo++
		s.stepResidents()
		for j, r := range s.residents {
			if r.deckRadius == 0 {
				continue
			}
			if r.direction != 1 || r.ent.Asleep {
				t.Fatalf("worker %s stuck or asleep", r.ent.Def)
			}
			if r.pause > 0 && r.next == (visits[j]+1)%len(r.stops) {
				visits[j]++
			}
		}
	}
	observer.entity.State.Pos = sim.Vec{0, 1500, 0}
	s.tickNo += sightEvery - s.tickNo%sightEvery
	s.stepResidents()
	count := 0
	for i, r := range s.residents {
		if r.deckRadius == 0 {
			continue
		}
		count++
		if visits[i] < len(r.stops) || !r.ent.Asleep || r.ent.Vel != [3]float64{} {
			t.Errorf("%s visited %d stops, asleep %t", r.ent.Def, visits[i], r.ent.Asleep)
		}
	}
	if count != 6 {
		t.Fatalf("%d district workers", count)
	}
}
