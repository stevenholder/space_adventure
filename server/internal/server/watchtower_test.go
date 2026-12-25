package server

import (
	"math"
	"testing"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// The three towers of fitWatchtower. An angle of 0 is the door, a radius is
// from the middle of the shaft, a height from the ground at its foot.
func TestHavenLookoutWalk(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	defer s.CloseAll()
	const floor = 15.36
	consoles := [][2]float64{{-2.61, 3.91}, {2.61, 3.91}} // from the middle of a port tower
	port, breakwater := sim.Vec{0, 1, 0}, sim.Vec{0, math.Cos(.8), math.Sin(.8)}
	for _, tower := range []struct {
		name      string
		axis      sim.Vec
		x, z, yaw float64
		square    [][2]float64 // the way to the door, in the zone's tangent frame
		consoles  [][2]float64
	}{
		{"Breakwater", breakwater, 32, 11.6, 180, nil, [][2]float64{{0, 3.55}, {3.85, .65}}},
		{"port west", port, -13.9, 17, 0, [][2]float64{{0, 3}, {-3, 13}, {-5, 17}}, consoles},
		{"port east", port, 13.9, 17, 180, [][2]float64{{0, 3}, {3, 13}, {5, 17}}, consoles},
	} {
		t.Run(tower.name, func(t *testing.T) {
			east := sim.Vec{1, 0, 0}
			north := terrain.Cross(east, tower.axis)
			ground := func(x, z float64) sim.Vec {
				d := terrain.Normalize(tower.axis.Scale(terrain.HavenRadius).Add(east.Scale(x)).Add(north.Scale(z)))
				return d.Scale(s.terrain.SampleRadius(d))
			}
			base := ground(tower.x, tower.z)
			up := terrain.Normalize(base)
			right := terrain.Normalize(terrain.Cross(up, north))
			ahead := terrain.Cross(right, up)
			out := func(a float64) sim.Vec {
				a += (tower.yaw - 180) * math.Pi / 180
				return ahead.Scale(math.Sin(a)).Sub(right.Scale(math.Cos(a)))
			}
			point := func(a, r float64) sim.Vec { return base.Add(out(a).Scale(r)) }
			height := func(p sim.Vec) float64 { return p.Sub(base).Dot(up) }
			radius := func(p sim.Vec) float64 { return p.Sub(base).Sub(up.Scale(height(p))).Len() }

			st := sim.SpawnStateAt(s.terrain, point(0, 5))
			look := right
			walkTo := func(target sim.Vec, h float64) {
				t.Helper()
				for tick := 0; tick < 90; tick++ {
					d := target.Sub(st.Pos)
					d = d.Sub(up.Scale(d.Dot(up)))
					if d.Len() < .17 && math.Abs(height(st.Pos)-h) < .41 {
						return
					}
					look = sim.Step(&st, sim.Input{MoveY: 1, Look: d, Colliders: s.solid}, look, s.terrain, sim.DT)
				}
				t.Fatalf("blocked at radius %.2f height %.2f on the way to radius %.2f height %.2f",
					radius(st.Pos), height(st.Pos), radius(target), h)
			}
			walk := func(a, r, h float64) {
				t.Helper()
				walkTo(point(a, r), h)
			}
			if len(tower.square) > 0 {
				st = sim.SpawnStateAt(s.terrain, ground(tower.square[0][0], tower.square[0][1]))
				for _, p := range tower.square[1:] {
					walkTo(ground(p[0], p[1]), 0)
				}
				walk(0, 5, 0)
			}
			walk(0, 2.18, 0)
			for i := 1; i <= 96; i++ {
				walk(float64(i)*math.Pi/16, 2.18, .16*float64(i))
			}
			walk(.75, 2.2, floor)
			if tower.name == "Breakwater" { // its consoles stand at the windows
				walk(.18, 4.42, floor)
			} else {
				// Once round, between the consoles and the stairwell rail, with a
				// look out of every window that has no console in front of it.
				for i := 1; i <= 17; i++ {
					a := (float64(i) + .5) * math.Pi / 8
					walk(a, 3.68, floor)
					blocked := false
					for _, c := range tower.consoles {
						blocked = blocked || out(a).Dot(terrain.Normalize(ground(tower.x+c[0], tower.z+c[1]).Sub(base))) > .8
					}
					if !blocked {
						walk(a, 4.9, floor)
						walk(a, 3.68, floor)
					}
				}
			}
			walk(.8, 2.18, floor)
			for i := 96; i >= 0; i-- {
				walk(float64(i)*math.Pi/16, 2.18, .16*float64(i))
			}
			walk(0, 5, 0)
			for i := len(tower.square) - 1; i >= 0; i-- {
				walkTo(ground(tower.square[i][0], tower.square[i][1]), 0)
			}

			if len(tower.square) > 0 {
				// The guard works at both consoles and keeps off the stairs.
				var guard *resident
				for i := range s.residents {
					if h := height(s.residents[i].ent.Pos); radius(s.residents[i].ent.Pos) < 6 && h > 10 {
						guard = &s.residents[i]
					}
				}
				if guard == nil {
					t.Fatal("nobody on watch")
				}
				worked := map[int]bool{}
				for tick := 0; tick < ticksOf(60); tick++ {
					s.tick()
					p := sim.Vec(guard.ent.Pos)
					if r := radius(p); r < 3.13+sim.BodyRadius || r > 4.7 || math.Abs(height(p)-floor) > .02 {
						t.Fatalf("guard at radius %.2f height %.2f", r, height(p))
					}
					if guard.ent.Flags&protocol.ResidentMask == protocol.ResidentActive {
						worked[guard.next] = true
					}
				}
				if len(worked) != 2 || guard.direction != 1 {
					t.Fatalf("guard worked at %d consoles", len(worked))
				}
			}

			// Sprint and jump at the windows, straight and slantwise, and at the
			// shaft wall from every step above the door.
			var near []protocol.Collider
			for _, col := range s.solid {
				c := sim.Vec{float64(col.Center[0]), float64(col.Center[1]), float64(col.Center[2])}
				if c.Sub(base).Len() < 25 {
					near = append(near, col)
				}
			}
			run := func(from sim.Vec, a float64) {
				t.Helper()
				for _, lean := range []float64{-2.5, -1.6, -.8, 0, .8, 1.6, 2.5} {
					p := st
					p.Pos, p.Vel = from, sim.Vec{}
					look := out(a)
					dir := out(a).Add(terrain.Cross(up, out(a)).Scale(lean))
					for tick := 0; tick < 4*sim.TickHz; tick++ {
						look = sim.Step(&p, sim.Input{MoveY: 1, ActionMask: sim.ActionJump | sim.ActionSprint, Look: dir, Colliders: near}, look, s.terrain, sim.DT)
						limit := 3.1
						if height(p.Pos) > floor-.2 {
							limit = 5.5 // over the stairwell rail into the room
						}
						if radius(p.Pos) > limit || height(p.Pos) > floor+1.9 { // the roof
							t.Fatalf("out at angle %.2f, radius %.2f height %.2f", a, radius(p.Pos), height(p.Pos))
						}
					}
				}
			}
			try := func(a, r, h float64) { t.Helper(); run(point(a, r).Add(up.Scale(h)), a) }
			for _, c := range tower.consoles { // from the top of each, all ways
				desk := ground(tower.x+c[0], tower.z+c[1]).Add(up.Scale(floor + 2.08))
				for i := 0; i < 32; i++ {
					run(desk, float64(i)*math.Pi/16)
				}
				if len(tower.square) == 0 {
					continue // Breakwater's are low enough to jump on
				}
				p := st // and no way up there from the floor
				p.Pos = ground(tower.x+c[0]*.8, tower.z+3.14).Add(up.Scale(floor))
				look := desk.Sub(p.Pos)
				for tick := 0; tick < 4*sim.TickHz; tick++ {
					look = sim.Step(&p, sim.Input{MoveY: 1, ActionMask: sim.ActionJump | sim.ActionSprint, Look: desk.Sub(p.Pos), Colliders: near}, look, s.terrain, sim.DT)
					if height(p.Pos) > floor+1.3 {
						t.Fatalf("climbed a console to %.2f", height(p.Pos)-floor)
					}
				}
			}
			for i := 0; i < 128; i++ {
				try(float64(i)*math.Pi/64, 4.4, floor)
			}
			for i := 20; i < 96; i++ {
				try((float64(i)+.5)*math.Pi/16, 2.18, .16*float64(i+1))
			}
		})
	}
}
