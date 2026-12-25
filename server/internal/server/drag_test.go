package server

import (
	"context"
	"encoding/binary"
	"fmt"
	"math"
	"testing"
	"time"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// TestGrabAndDrag: the last 20 s of a bleed do not crawl; anybody may take
// hold of a downed player, walks slowly with them, and lets go.
func TestGrabAndDrag(t *testing.T) {
	st := openTestStore(t)
	kade, ana, _ := structureRows(t, st)
	joss := "tok-joss"
	if err := st.PutPlayer(context.Background(), &store.Player{Token: joss, Name: "Joss", AccountID: "acc3"}); err != nil {
		t.Fatal(err)
	}
	s, url := newStrictWorld(t, st, false)
	a, ca := joinToken(t, s, url, kade)
	b, cb := joinToken(t, s, url, ana)
	_, cc := joinToken(t, s, url, joss)
	pos, f := contestedSpot(t, s)
	standAt(s, ca, pos, f, sim.Vec{})
	standAt(s, cb, beside(s, pos, f, 1.5), f, sim.Vec{})
	standAt(s, cc, beside(s, pos, f, -1.5), f, sim.Vec{})
	target := fmt.Sprintf(`{"target":%d}`, cb.entity.ID)
	seq := uint16(0)
	refused := func(c *pClient, op uint16, body, want string) {
		t.Helper()
		seq++
		if r := refusal(t, c.cmd(t, seq, op, body)); r != want {
			t.Fatalf("op %#x %s: %q, want %q", op, body, r, want)
		}
	}
	dragged := func(c *pClient) uint32 {
		t.Helper()
		return binary.LittleEndian.Uint32(c.event(t, protocol.EventDrag).Data)
	}
	refused(a, protocol.OpGrab, target, "not_downed")
	refused(a, protocol.OpGrab, fmt.Sprintf(`{"target":%d}`, ca.entity.ID), "self")

	s.mu.Lock()
	s.hurtPlayer(cb.entity.ID, sim.Strike{Damage: 110, Type: "kinetic", Pen: 1}, sim.ZoneTorso, 0, false, false)
	cb.vitals.BleedTicks, cb.crawled = 401, true
	crawls := cb.flags(s.tickNo)&protocol.FlagIncap == 0 && !cb.incapacitated()
	cb.vitals.BleedTicks = 400
	lies := cb.flags(s.tickNo)&protocol.FlagIncap != 0 && cb.incapacitated()
	from := cb.entity.State.Pos
	cb.input.Store(&protocol.Input{MoveY: 1, LookDir: [3]float32{float32(f[0]), float32(f[1]), float32(f[2])}})
	s.mu.Unlock()
	if !crawls || !lies {
		t.Fatalf("20.05 s left crawls %v, 20 s left lies %v", crawls, lies)
	}
	time.Sleep(500 * time.Millisecond)
	s.mu.Lock()
	moved, turned := cb.entity.State.Pos.Sub(from).Len(), cb.entity.State.Facing.Dot(f)
	cb.vitals.BleedTicks = 900
	cb.input.Store(&protocol.Input{LookDir: [3]float32{float32(f[0]), float32(f[1]), float32(f[2])}})
	s.mu.Unlock()
	if moved > 0.02 || turned > -0.99 {
		t.Fatalf("an incapacitated body moved %.2f m by itself, faces %.2f of its look (rolled over: -1)", moved, turned)
	}
	refused(b, protocol.OpGrab, target, "downed")
	standAt(s, ca, beside(s, pos, f, -1), f, sim.Vec{})
	refused(a, protocol.OpGrab, target, "out_of_range")
	standAt(s, ca, pos, f, sim.Vec{})

	seq++
	a.cmdOK(t, seq, protocol.OpGrab, target)
	if x, y := dragged(a), dragged(b); x != cb.entity.ID || y != x {
		t.Fatalf("the drag event names %d and %d, want %d", x, y, cb.entity.ID)
	}
	s.mu.Lock()
	late := s.worldFrames(cc)
	s.mu.Unlock()
	replayed := false
	for _, fr := range late {
		replayed = replayed || string(fr) == string(dragFrame(ca))
	}
	if !replayed {
		t.Fatal("somebody who joins is not told of the hold")
	}
	refused(a, protocol.OpGrab, target, "busy")
	refused(a, protocol.OpRevive, target, "dragging")
	refused(a, protocol.OpUse, `{"item":"consumable.medkit"}`, "dragging")
	refused(a, protocol.OpWield, `{"slot":"melee"}`, "dragging")

	// Forward along f, sprint and jump held: 1.6 m/s, the body a metre behind.
	s.mu.Lock()
	ca.input.Store(&protocol.Input{MoveY: 1, ActionMask: protocol.ActionSprint | protocol.ActionJump | protocol.ActionCrouch,
		LookDir: [3]float32{float32(f[0]), float32(f[1]), float32(f[2])}})
	s.mu.Unlock()
	time.Sleep(2 * time.Second)
	s.mu.Lock()
	speed, gap := ca.entity.State.Vel.Len(), ca.entity.State.Pos.Sub(cb.entity.State.Pos)
	fa, fb := ca.flags(s.tickNo), cb.flags(s.tickNo)
	away := cb.entity.State.Facing.Dot(terrain.Normalize(gap))
	height := cb.entity.State.Pos.Len() - s.terrain.SampleRadius(terrain.Normalize(cb.entity.State.Pos))
	ca.input.Store(&protocol.Input{LookDir: [3]float32{float32(f[0]), float32(f[1]), float32(f[2])}})
	s.mu.Unlock()
	if math.Abs(speed-sim.DragSpeed) > 0.1 || gap.Len() < 0.95 || gap.Len() > 1.3 || away > -0.95 || math.Abs(height) > 0.1 {
		t.Fatalf("dragging: %.2f m/s, the body %.2f m off, facing %.2f, %.2f m over the ground", speed, gap.Len(), away, height)
	}
	if fa&0xD0 != protocol.FlagDragging || fb&protocol.FlagHeld == 0 || fb&protocol.FlagDowned == 0 {
		t.Fatalf("flags %#x and %#x", fa, fb)
	}

	seq++
	a.cmdOK(t, seq, protocol.OpLetGo, `{}`)
	if x := dragged(a); x != 0 {
		t.Fatalf("let go says %d", x)
	}

	// It ends by itself when the body is stood up, and when they are torn apart.
	for _, end := range []func(){
		func() { sim.Revive(&cb.vitals, 25) },
		func() { ca.entity.State.Pos = pos.Add(f.Scale(30)) },
		func() { cb.vitals.BleedTicks = 0; sim.Kill(&ca.vitals) },
	} {
		standAt(s, ca, pos, f, sim.Vec{})
		standAt(s, cb, beside(s, pos, f, 1.5), f, sim.Vec{})
		s.mu.Lock()
		cb.vitals = sim.Vitals{BleedTicks: 900, BleedMax: 900}
		ca.drags, cb.heldBy = cb, ca
		end()
		s.stepDrags(s.tickNo)
		over := ca.drags == nil && cb.heldBy == nil
		ca.vitals.DeadTicks, ca.vitals.Health = 0, 100
		s.mu.Unlock()
		if !over || dragged(a) != 0 {
			t.Fatal("the hold goes on")
		}
	}
}

// TestDragOverTheBorder: a stranger's hold ends at the edge of a safe zone, a
// party member's does not, and either may drag somebody in.
func TestDragOverTheBorder(t *testing.T) {
	st := openTestStore(t)
	kade, ana, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	_, ca := joinToken(t, s, url, kade)
	_, cb := joinToken(t, s, url, ana)
	s.mu.Lock()
	defer s.mu.Unlock()
	z := s.reg.Zones["relay"]
	up := terrain.Normalize(terrain.Vec(z.OriginDir))
	_, right := yawBasis(up)
	at := func(m float64) sim.Vec { // that far from the middle of the zone
		k := (z.SafeRadius + m) / s.reg.Planet.Radius
		return ground(s, up.Scale(math.Cos(k)).Add(right.Scale(math.Sin(k))).Scale(s.reg.Planet.Radius))
	}
	if !s.safeAt([3]float64(at(-0.1))) || s.safeAt([3]float64(at(0.1))) {
		t.Fatal("no border here")
	}
	for _, c := range []struct {
		name     string
		party    bool
		from, to float64
		crosses  bool
	}{
		{"a stranger, out", false, -0.05, 1.5, false},
		{"their party, out", true, -0.05, 1.5, true},
		{"a stranger, in", false, 0.05, -1.5, true},
	} {
		ca.party, cb.party = nil, nil
		if c.party {
			ca.party = &party{members: []*client{ca, cb}}
			cb.party = ca.party
		}
		ca.entity.State = sim.State{Pos: at(c.to), Facing: right, Grounded: true}
		cb.entity.State = sim.State{Pos: at(c.from), Facing: right, Grounded: true}
		cb.vitals = sim.Vitals{BleedTicks: 900, BleedMax: 900}
		ca.drags, cb.heldBy = cb, ca
		s.list = []*client{ca, cb}
		s.stepDrags(s.tickNo)
		crossed := s.safeAt([3]float64(cb.entity.State.Pos)) != (c.from < 0)
		if crossed != c.crosses || (ca.drags != nil) != c.crosses {
			t.Errorf("%s: crossed %v, held %v, want both %v", c.name, crossed, ca.drags != nil, c.crosses)
		}
	}
	ca.party, cb.party = nil, nil
}
