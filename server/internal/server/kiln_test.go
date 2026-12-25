package server

import (
	"math"
	"testing"

	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

func TestHavenPortRoomsAndKilnApproach(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	defer s.CloseAll()
	walk := func(name string, a, b sim.Vec) {
		t.Helper()
		st := sim.SpawnStateAt(s.terrain, a)
		goal := sim.SpawnStateAt(s.terrain, b).Pos
		look := st.Facing
		for i := 0; i < ticksOf(10); i++ {
			d := goal.Sub(st.Pos)
			if d.Len() < .25 {
				return
			}
			look = sim.Step(&st, sim.Input{MoveY: 1, Look: d, Colliders: s.solid}, look, s.terrain, sim.DT)
		}
		t.Errorf("%s blocked at %v, goal %v", name, st.Pos, goal)
	}
	for _, x := range []float64{-10, 10} {
		walk("crew aisle", sim.Vec{x, 1500, -3}, sim.Vec{x, 1500, -12})
	}
	up := terrain.Vec(s.reg.Zones["league"].OriginDir)
	d := terrain.Normalize(up.Scale(up[1]).Sub(sim.Vec{0, 1, 0}))
	x := terrain.Cross(up, d)
	site := func(i, j float64) sim.Vec {
		return up.Scale(1500).Add(x.Scale(i)).Add(d.Scale(j))
	}
	walk("quarry gate", site(-26, -2), site(-20.7, -2))
	walk("under belt", site(-17, 1), site(-17, 9))
	walk("gantry", site(0, -26), site(0, 5))
	for _, i := range []float64{-5.65, 6.15} {
		walk("smelting bay", site(i+1.8, 5), site(i+1.8, 11))
	}
	walk("mill", site(4, -4.65), site(11, -4.65))
	// The service road is open, but the wall under the incline must block crossing.
	st := sim.SpawnStateAt(s.terrain, site(-26, 5.65))
	look := st.Facing
	for i := 0; i < ticksOf(3); i++ {
		look = sim.Step(&st, sim.Input{MoveY: 1, Look: x, Colliders: s.solid}, look, s.terrain, sim.DT)
	}
	if st.Pos.Dot(x) > -23 {
		t.Fatal("walked through the wall below the conveyor")
	}
	work := 0
	for _, r := range s.residents {
		if math.Abs(terrain.Normalize(r.ent.Pos).Dot(up)-1) < .001 {
			work++
		}
	}
	if work != 9 {
		t.Fatalf("found %d Kiln workers", work)
	}
}
