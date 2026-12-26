package server

import (
	"math/rand"
	"testing"

	"space-adventure/server/internal/ai"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// Leaving out what a mover cannot reach changes nothing: clients predict
// against the whole list.
func TestCollidersNear(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	defer s.CloseAll()
	s.tick() // fills the moving ones
	rng := rand.New(rand.NewSource(1))
	hits, short := 0, 0
	for i := range 20000 {
		// Around everything there is to hit, so that most of them do.
		c := ballOf(s.solid[rng.Intn(len(s.solid))])
		if len(s.dynColliders) > 0 && i%4 == 0 {
			c = ballOf(s.dynColliders[rng.Intn(len(s.dynColliders))])
		}
		off := sim.Vec{rng.NormFloat64(), rng.NormFloat64(), rng.NormFloat64()}
		pos := c.at.Add(terrain.Normalize(off).Scale(c.r + 3*rng.NormFloat64()))
		vel := sim.Vec{rng.NormFloat64(), rng.NormFloat64(), rng.NormFloat64()}.Scale(20)
		up := terrain.Normalize(pos)
		radius := func(d [3]float64) float64 { return s.terrain.SampleRadius(d) }
		q := sim.Quat{0, 0, 0, 1}
		all := append([]protocol.Collider(nil), s.collidersFor(0)...)
		near := s.collidersNear(0, pos)
		if len(near) < len(all) {
			short++
		}
		// Moved on from pos within the tick, as a ship is.
		at := pos.Add(vel.Scale(sim.DT))
		p1, v1, g1 := sim.ResolveColliders(at, vel, up, false, all, radius)
		p2, v2, g2 := sim.ResolveColliders(at, vel, up, false, near, radius)
		h1, w1 := sim.ResolveHull(at, vel, q, s.reg.Vehicles[sim.ShipID].Hull.Spheres, all)
		h2, w2 := sim.ResolveHull(at, vel, q, s.reg.Vehicles[sim.ShipID].Hull.Spheres, near)
		if p1 != p2 || v1 != v2 || g1 != g2 || h1 != h2 || w1 != w2 {
			t.Fatalf("at %v: body %v or %v, hull %v or %v", pos, p1, p2, h1, h2)
		}
		if h1 != at {
			hits++
		}
	}
	t.Logf("%d solids, %d pushes, %d shorter lists", len(s.solid), hits, short)
	if hits < 5000 || short < 19000 {
		t.Fatal("the comparison did not test much")
	}
}

// A walker comes out where it would against everything near, wherever it is put.
func TestWalk(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	defer s.CloseAll()
	s.tick()
	rng := rand.New(rand.NewSource(2))
	pushed, far := 0, 0
	for range 40000 {
		b := ballOf(s.solid[rng.Intn(len(s.solid))])
		d := terrain.Normalize(b.at.Add(sim.Vec{rng.NormFloat64(), rng.NormFloat64(), rng.NormFloat64()}.Scale(b.r)))
		at := d.Scale(s.terrain.SampleRadius(d))
		goal := [3]float64(at.Add(sim.Vec{rng.NormFloat64(), rng.NormFloat64(), rng.NormFloat64()}.Scale(20)))
		a := ai.Steerer{Pos: [3]float64(at), Facing: [3]float64{0, 1, 0}, Speed: 1 + 8*rng.Float64(), TurnRate: 5, DeckOffset: 5 * rng.Float64()}
		full := a
		s.walk(&a, 0, goal)
		ai.Step(&full, goal, sim.DT, s.terrain, s.collidersNear(0, at))
		if a != full {
			t.Fatalf("from %v: %+v, not %+v", at, a, full)
		}
		if gone := vecDist(a.Pos, [3]float64(at)); gone > walkPushed {
			far++
		} else if gone > .46 {
			pushed++
		}
	}
	t.Logf("%d pushed, %d of them far", pushed+far, far)
	if pushed < 1000 || far < 20 {
		t.Fatal("the comparison did not test much")
	}
}
