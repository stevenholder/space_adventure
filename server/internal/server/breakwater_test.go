package server

import (
	"math"
	"testing"

	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// Exercise the same on-foot steering against the authored walls and furniture
// at each angle, including the diagonal Cold Storage doorway.
func TestHavenBreakwaterInteriors(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	defer s.CloseAll()
	axis := sim.Vec{0, math.Cos(.8), math.Sin(.8)}
	east := sim.Vec{1, 0, 0}
	north := terrain.Cross(east, axis)
	for _, room := range []struct {
		name      string
		x, z, yaw float64
	}{
		{"Marine Rescue", -8.35, 6, 0},
		{"Harbour Ops", -2, 19, 0},
		{"Cold Storage", 20.75, 23.08, math.Pi / 4},
	} {
		t.Run(room.name, func(t *testing.T) {
			sn, cs := math.Sincos(room.yaw)
			point := func(x, z float64) sim.Vec {
				dir := axis.Scale(1500).Add(east.Scale(room.x + x*cs + z*sn)).Add(north.Scale(room.z - x*sn + z*cs))
				return terrain.Normalize(dir).Scale(1500)
			}
			st := sim.SpawnStateAt(s.terrain, point(0, -5))
			look := north
			for _, p := range [][2]float64{{0, -2}, {1.76, -1.6}, {1.76, .74}, {1.76, -1.6}, {0, -2}, {0, -5}} {
				target := point(p[0], p[1])
				for i := 0; i < 45 && target.Sub(st.Pos).Len() > .22; i++ {
					look = sim.Step(&st, sim.Input{MoveY: 1, Look: target.Sub(st.Pos), Colliders: s.solid}, look, s.terrain, sim.DT)
				}
				if target.Sub(st.Pos).Len() > .22 {
					t.Fatalf("blocked at %v walking to %v", st.Pos, p)
				}
			}
		})
	}
}
