package server

import (
	"math"
	"testing"

	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

func TestHavenLookoutWalk(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	defer s.CloseAll()
	axis := sim.Vec{0, math.Cos(.8), math.Sin(.8)}
	east := sim.Vec{1, 0, 0}
	north := terrain.Cross(east, axis)
	up := terrain.Normalize(axis.Scale(1500).Add(east.Scale(32)).Add(north.Scale(11.6)))
	east = terrain.Normalize(terrain.Cross(up, north))
	north = terrain.Cross(east, up)
	base := up.Scale(s.terrain.SampleRadius(up))
	point := func(a, r float64) sim.Vec {
		return base.Sub(east.Scale(r * math.Cos(a))).Add(north.Scale(r * math.Sin(a)))
	}
	st := sim.SpawnStateAt(s.terrain, point(0, 5))
	look := east
	walk := func(a, r, h float64) {
		t.Helper()
		for tick := 0; tick < 60; tick++ {
			d := point(a, r).Sub(st.Pos)
			d = d.Sub(up.Scale(d.Dot(up)))
			alt := st.Pos.Sub(base).Dot(up)
			if d.Len() < .17 && math.Abs(alt-h) < .41 {
				return
			}
			if tick == 59 {
				t.Fatalf("blocked at angle %.3f radius %.2f: wanted %.2f, height %.3f, delta %.3f", a, r, h, alt, d.Len())
			}
			look = sim.Step(&st, sim.Input{MoveY: 1, Look: d, Colliders: s.solid}, look, s.terrain, sim.DT)
		}
	}
	walk(0, 2.18, 0)
	for i := 1; i <= 96; i++ {
		walk(float64(i)*math.Pi/16, 2.18, .16*float64(i))
	}
	walk(.75, 2.2, 15.36)
	walk(.18, 4.42, 15.36)
	walk(.8, 2.18, 15.36)
	for i := 96; i >= 0; i-- {
		walk(float64(i)*math.Pi/16, 2.18, .16*float64(i))
	}
	walk(0, 5, 0)
}
