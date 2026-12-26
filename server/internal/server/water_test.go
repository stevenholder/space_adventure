package server

import (
	"math"
	"testing"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// lonLat is a place on the frontier's ground, or in its water as deep as a body floats.
func lonLat(s *Server, lon, lat float64) sim.Vec {
	a, b := lon*math.Pi/180, lat*math.Pi/180
	d := sim.Vec{math.Cos(b) * math.Sin(a), math.Cos(b) * math.Cos(a), math.Sin(b)}
	return d.Scale(s.terrain.ForBodies().SampleRadius(d))
}

// Who swims is shot from the shore and cannot shoot back, floats when down, and comes back dry.
func TestShotInTheWater(t *testing.T) {
	s, all := onFrontier(t, 2)
	ashore, swims := all[0], all[1]
	rifle, _ := sim.NewInstance(s.reg, "weapon.pulse", "", "", sim.BaseQuality)
	for _, c := range all {
		give(c, rifle)
		c.ident.Mutate(func(p *store.Player) { p.Equipped = map[string]store.Stack{"primary": rifle} })
	}
	shore, lake := lonLat(s, 52.42, 19.3), lonLat(s, 52.60, 19.3)
	s.mu.Lock()
	ashore.entity.State, swims.entity.State = sim.SpawnStateAt(s.terrain, shore), sim.SpawnStateAt(s.terrain, lake)
	swims.entity.State.Pos = lake
	s.mu.Unlock()
	ticks := func(n int) {
		for range n {
			s.tick()
		}
	}
	ticks(20)
	if st := swims.entity.State; !st.Swims() || math.Abs(st.Water-terrain.BodyDraught) > .01 {
		t.Fatalf("%.2f m under water, swims %v", st.Water, st.Swims())
	}
	head := func(c *client, over float64) sim.Vec {
		p := c.entity.State.Pos
		return p.Add(terrain.Normalize(p).Scale(over))
	}
	shoot := func(from, at *client, over float64) int {
		look := terrain.Normalize(head(at, over).Sub(head(from, from.entity.State.EyeHeight())))
		s.fire(from, protocol.Fire{Seq: 1, Dir: [3]float32{float32(look[0]), float32(look[1]), float32(look[2])}})
		ticks(10)
		return at.vitals.Health
	}
	if h := shoot(swims, ashore, 1); h != sim.PlayerMaxHealth || swims.entity.LastFireTick != 0 {
		t.Errorf("a swimmer shot: health %d", h)
	}
	for range 30 {
		if shoot(ashore, swims, terrain.BodyDraught+.05); swims.vitals.Downed() || swims.vitals.Dead() {
			break
		}
	}
	if !swims.vitals.Downed() && !swims.vitals.Dead() {
		t.Fatalf("a swimmer is not hit: health %d", swims.vitals.Health)
	}
	ticks(40)
	if w := swims.entity.State.Water; swims.vitals.Downed() && math.Abs(w-terrain.BodyDraught) > .01 {
		t.Errorf("down, %.2f m under water", w)
	}
	for i := 0; swims.vitals.Health < sim.PlayerMaxHealth; i++ {
		if ticks(20); i > 200 {
			t.Fatal("never came back")
		}
	}
	if w := swims.entity.State.Water; w > 0 {
		t.Errorf("came back %.2f m under water", w)
	}
}
