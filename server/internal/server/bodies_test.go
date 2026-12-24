package server

import (
	"fmt"
	"testing"
	"time"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
)

// Playtest 2026-10-02: bodies walked through each other and through the
// rover. Two players dropped on one spot end up a body-width apart, and a
// player dropped inside the rover ends up out of its hull box.
func TestBodiesCollide(t *testing.T) {
	s, url := newTestServer(t)
	a := dialWS(t, url)
	aID := joinSeat(t, a, "a")
	b := dialWS(t, url)
	bID := joinSeat(t, b, "b")
	rover := roverOf(t, s)
	s.mu.Lock()
	rover0 := sim.Vec(rover.Pos) // the tick writes the rover's pose every step: read it locked
	s.mu.Unlock()

	// Both bodies onto the same point 5 m from the rover, b nudged 5 cm so
	// the push-out has a direction.
	teleportNear(s, aID, rover0, 5)
	teleportNear(s, bID, rover0, 5.05)
	for i := 0; i < 10; i++ {
		rowOf(t, a, aID)
	}
	ra, rb := rowOf(t, a, aID), rowOf(t, a, bID)
	if d := dist32(ra.Pos, rb.Pos); d < 2*sim.BodyRadius-0.05 {
		t.Errorf("two bodies on one spot are %.3f m apart, want ≥ %.2f", d, 2*sim.BodyRadius)
	}

	// a straight into the rover's origin: the hull box shoves it out the
	// shallowest way, which from the middle is up -- it ends standing on the
	// roof, feet at the box's top over the origin, minus the sphere's
	// own offset. Anything less is still inside the hull.
	s.mu.Lock()
	roverPos := rover.Pos // read under the lock: the tick writes it every step
	s.clients[aID].entity.State.Pos = roverPos
	s.mu.Unlock()
	for i := 0; i < 10; i++ {
		rowOf(t, a, aID)
	}
	ra = rowOf(t, a, aID)
	box := s.reg.Vehicles[publicRover].Hull.Box
	out := box.Center[1] + box.Half[1] - sim.BodySphereH + sim.BodyRadius
	if d := dist32(ra.Pos, toF32(roverPos)); d < out-0.01 {
		t.Errorf("a body inside the rover is %.3f m from its origin, want ≥ %.2f (out of the hull)", d, out)
	}
}

// Playtest 2026-12-20: a reviver walked into the DOWNED body (health 0 was
// not an obstacle) and the camera ended inside it. A downed body stays solid:
// walking straight at it stops a body-width short, and the revive still
// lands from where the reviver stopped (reach 2 m).
func TestDownedBodyIsSolid(t *testing.T) {
	st := openTestStore(t)
	kade, ana, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	a, ca := joinToken(t, s, url, kade)
	_, cb := joinToken(t, s, url, ana)
	pos, f := contestedSpot(t, s)
	standAt(s, ca, pos, f, sim.Vec{})
	bpos := ground(s, pos.Add(f.Scale(2)))
	standAt(s, cb, bpos, f, sim.Vec{})
	s.mu.Lock()
	s.hurtPlayer(cb.entity.ID, sim.Strike{Damage: 120, Type: "kinetic", Pen: 1}, sim.ZoneTorso, ca.entity.ID, false, false)
	s.mu.Unlock()
	if !vitalsOf(s, cb).Downed() {
		t.Fatal("b is not downed")
	}

	// Walk straight at the body for 1.5 s: unobstructed that is ~5 m.
	s.mu.Lock()
	ca.input.Store(&protocol.Input{MoveY: 1, LookDir: [3]float32{float32(f[0]), float32(f[1]), float32(f[2])}})
	s.mu.Unlock()
	time.Sleep(1500 * time.Millisecond)
	s.mu.Lock()
	ca.input.Store(&protocol.Input{LookDir: [3]float32{float32(f[0]), float32(f[1]), float32(f[2])}})
	s.mu.Unlock()
	time.Sleep(300 * time.Millisecond)
	s.mu.Lock()
	d := ca.entity.State.Pos.Sub(cb.entity.State.Pos).Len()
	shoved := cb.entity.State.Pos.Sub(bpos).Len()
	s.mu.Unlock()
	t.Logf("reviver stopped %.3f m from the body; body shoved %.3f m", d, shoved)
	if shoved > 0.2 {
		t.Fatalf("the reviver shoved the downed body %.3f m, want it to stop short", shoved)
	}
	if d < 0.6 {
		t.Fatalf("reviver walked into the downed body: %.3f m apart, want ≥ 0.6", d)
	}
	if d > reviveReach {
		t.Fatalf("reviver stopped %.3f m away, beyond the %.1f m reach", d, reviveReach)
	}
	a.cmdOK(t, 1, protocol.OpRevive, fmt.Sprintf(`{"target":%d}`, cb.entity.ID))
	if why := channelEnd(t, a); why != "done" {
		t.Fatalf("revive from %.2f m ended %q", d, why)
	}
	if v := vitalsOf(s, cb); v.Downed() || v.Health <= 0 {
		t.Fatalf("after the revive: downed %v health %d", v.Downed(), v.Health)
	}
}

func toF32(v [3]float64) [3]float32 { return [3]float32{float32(v[0]), float32(v[1]), float32(v[2])} }
