package server

import (
	"math"
	"testing"
	"time"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// deckWorld is the test world with a deck 4 m over the ground, 200 m from the port.
func deckWorld(t *testing.T, st *store.Store) (*Server, string, sim.Vec) {
	t.Helper()
	s, err := newTestWorld()
	if err != nil {
		t.Fatal(err)
	}
	from := sim.SpawnState(s.terrain).Pos
	side, _ := yawBasis(terrain.Normalize(from))
	up := terrain.Normalize(from.Add(side.Scale(200)))
	_, ahead := yawBasis(up)
	top := up.Scale(s.terrain.SampleRadius(up) + 4)
	c, q := top.Sub(up.Scale(.2)), sim.QuatFromBasis(terrain.Cross(up, ahead), up, ahead)
	s.solid = append(s.solid, protocol.Collider{Kind: protocol.ColliderBox, Half: [3]float32{5, .2, 15},
		Center: [3]float32{float32(c[0]), float32(c[1]), float32(c[2])}, Quat: [4]float32{float32(q[0]), float32(q[1]), float32(q[2]), float32(q[3])}})
	s, url := serveStrictWorld(t, s, st, false)
	return s, url, top
}

// A vehicle left on a deck stands there, rests, and is there after a restart;
// who gets out of it is on the deck too.
func TestVehicleOnADeck(t *testing.T) {
	r := &ride{t: t, st: openTestStore(t)}
	structureRows(t, r.st)
	var top sim.Vec
	r.s, r.url, top = deckWorld(t, r.st)
	r.a, r.kade = joinToken(t, r.s, r.url, "tok-kade")
	r.b, r.ana = joinToken(t, r.s, r.url, "tok-ana")
	r.v = bring(r.s, r.kade, "vehicle.rover")
	r.put(top)
	if got := r.sit(r.a, 1); got != protocol.SeatGranted {
		t.Fatalf("no seat: %d", got)
	}
	r.out(r.a)
	r.s.mu.Lock()
	if d := r.kade.entity.State.Pos.Len() - top.Len(); math.Abs(d) > .1 {
		t.Errorf("out of it %.2f m over the deck", d)
	}
	r.s.mu.Unlock()
	eventually(t, "it rests", func() bool {
		r.s.mu.Lock()
		defer r.s.mu.Unlock()
		return r.v.rest.still >= restTicks
	})
	r.s.mu.Lock()
	if d := sim.Vec(r.v.ent.Pos).Sub(top).Len(); d > .01 {
		t.Errorf("parked, it is %.3f m from where it was put", d)
	}
	r.s.mu.Unlock()
	r.s.CloseAll()

	s, _, _ := deckWorld(t, r.st)
	time.Sleep(1200 * time.Millisecond)
	s.mu.Lock()
	defer s.mu.Unlock()
	v := s.vehicles[r.v.ID]
	if v == nil || v.ent == nil || sim.Vec(v.ent.Pos).Sub(top).Len() > .01 || !v.atRest() {
		t.Fatalf("after a restart: %+v", v)
	}
}
