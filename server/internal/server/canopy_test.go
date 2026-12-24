package server

import (
	"testing"

	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

func TestHavenCanopyBoardwalk(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	defer s.CloseAll()
	up := terrain.Vec(s.reg.Zones["assembly"].OriginDir)
	d := terrain.Normalize(up.Scale(up[1]).Sub(sim.Vec{0, 1, 0}))
	x := terrain.Cross(up, d)
	point := func(i, j, h float64) sim.Vec {
		return terrain.Normalize(up.Scale(1500).Add(x.Scale(i)).Add(d.Scale(j))).Scale(1500 + h)
	}
	st := sim.SpawnStateAt(s.terrain, point(0, -24, 0))
	look := st.Facing
	walk := func(goal sim.Vec) {
		t.Helper()
		for i := 0; i < ticksOf(14); i++ {
			v := goal.Sub(st.Pos)
			if v.Len() < .18 {
				return
			}
			look = sim.Step(&st, sim.Input{MoveY: 1, Look: v, Colliders: s.solid}, look, s.terrain, sim.DT)
		}
		t.Fatalf("blocked at %.2f %.2f height %.2f toward %.2f %.2f", st.Pos.Dot(x), st.Pos.Dot(d), st.Pos.Len()-1500, goal.Dot(x), goal.Dot(d))
	}
	for _, i := range []float64{-24, 12, 0} {
		walk(point(0, 3, 2))
		walk(point(i, 3, 2))
	}
	walk(point(0, 16, 2))
	walk(point(0, -20, .2))
}
