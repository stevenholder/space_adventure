package server

import (
	"math"
	"os"
	"slices"
	"testing"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// What a tick of the shipped frontier costs with nobody on it, with one player and
// with twenty, each walking in rings about another place. Only when asked for:
// SA_TICK=1, or SA_TICK=paced for twenty ticks a second, as a server has them.
func TestFrontierTick(t *testing.T) {
	if os.Getenv("SA_TICK") == "" {
		t.Skip("SA_TICK=1 measures it")
	}
	for _, r := range []struct {
		players int
		most    time.Duration
	}{{0, time.Millisecond}, {1, 0}, {20, 8 * time.Millisecond}} {
		s, all := onFrontier(t, r.players)
		var places []string
		for id := range s.reg.Zones {
			places = append(places, id)
		}
		slices.Sort(places)
		for i, c := range all {
			d := terrain.Normalize(sim.Vec(s.reg.Zones[places[i*len(places)/len(all)]].OriginDir))
			_, right := yawBasis(d)
			at := ground(s, d.Scale(s.reg.Planet.Radius).Add(right.Scale(30)))
			s.mu.Lock()
			c.entity.State = sim.SpawnStateAt(s.terrain, at)
			s.mu.Unlock()
		}
		var took []time.Duration
		for i := range 40 * sim.TickHz {
			s.mu.Lock()
			for _, c := range all {
				ref, right := yawBasis(terrain.Normalize(c.entity.State.Pos))
				a := float64(i) * .02
				look := ref.Scale(math.Cos(a)).Add(right.Scale(math.Sin(a)))
				c.input.Store(&protocol.Input{MoveY: 1, LookDir: [3]float32{float32(look[0]), float32(look[1]), float32(look[2])}})
				c.vitals.Health = 100
			}
			s.mu.Unlock()
			heard(t, s, all)
			if os.Getenv("SA_TICK") == "paced" {
				time.Sleep(45 * time.Millisecond)
			}
			from := time.Now()
			s.tick()
			if i > 10*sim.TickHz {
				took = append(took, time.Since(from))
			}
		}
		slices.Sort(took)
		n, awake := len(took), 0
		for _, a := range s.npcAI {
			if !a.ent.Asleep {
				awake++
			}
		}
		t.Logf("%d players, %d things, %d fighters awake: median %v, 99 of 100 under %v, longest %v", r.players, len(s.worldEnts), awake, took[n/2], took[n*99/100], took[n-1])
		if r.most > 0 && took[n/2] > r.most {
			t.Errorf("a tick with %d players takes more than %v", r.players, r.most)
		}
	}
}

// No hull is larger than a round allows for when it asks who is near its way.
func TestHitboxMost(t *testing.T) {
	for _, world := range defs.Worlds {
		reg, err := defs.LoadPlanet(world)
		if err != nil {
			t.Fatal(err)
		}
		for id, a := range reg.NPCs {
			if a.Radius()+a.Height() > sim.HitboxMost {
				t.Errorf("%s: %s is %.1f m high", world, id, a.Height())
			}
		}
		for id, e := range reg.Entities {
			if e.Damageable && e.Hitbox.Radius+e.Hitbox.Height > sim.HitboxMost {
				t.Errorf("%s: %s is %.1f m high", world, id, e.Hitbox.Height)
			}
		}
	}
}
