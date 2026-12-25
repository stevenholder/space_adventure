package server

import (
	"testing"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// Crouch and roll over the wire (docs/MOVES.md): the row's flags, no sprint
// flag while crouched, a crouched eye for the NPCs, and no shot in a roll or a climb.
func TestMovesOverTheWire(t *testing.T) {
	s, url := newTestServer(t)
	a := dialWS(t, url)
	id := joinSeat(t, a, "a")
	s.mu.Lock()
	c := s.clients[id]
	s.mu.Unlock()
	c.ident.Mutate(func(p *store.Player) {
		if err := sim.AddItem(p, "weapon.pulse", 1, s.reg); err != nil {
			t.Fatalf("AddItem: %v", err)
		}
		p.Equipped[slotPrimary] = store.Stack{Item: "weapon.pulse", Qty: 1}
	})
	const moves = protocol.FlagSliding | 0x10
	seq := uint16(0)
	until := func(mask uint16, want uint8) uint8 {
		t.Helper()
		for i := 0; i < 60; i++ {
			seq++
			a.sendFrame(t, protocol.EncodeInput(protocol.Input{LookDir: [3]float32{0, 0, 1}, MoveY: 1, ActionMask: mask, Seq: seq}))
			if f := rowOf(t, a, id).Flags; f&moves == want {
				return f
			}
		}
		t.Fatalf("mask %#x: the flags never said %#x", mask, want)
		return 0
	}
	eye := func() float64 {
		s.mu.Lock()
		defer s.mu.Unlock()
		return s.candidateEye(id)
	}
	fired := func() bool {
		s.fireLocked(c, protocol.Fire{Seq: seq, Dir: [3]float32{0, 0, 1}})
		s.mu.Lock()
		defer s.mu.Unlock()
		return c.entity.FiringTick != 0
	}

	if f := until(protocol.ActionCrouch|protocol.ActionSprint, protocol.FlagCrouched); f&protocol.FlagSprinting != 0 {
		t.Errorf("crouched and sprinting: flags %#x", f)
	}
	if e := eye(); e != 1.1 {
		t.Errorf("an NPC looks for a crouched player's eye at %g m", e)
	}
	until(protocol.ActionRoll, protocol.FlagRolling)
	if fired() {
		t.Error("a shot in a roll was accepted")
	}
	until(0, 0)
	if e := eye(); e != eyeHeightMeters {
		t.Errorf("standing again, the eye is at %g m", e)
	}
	s.mu.Lock()
	c.entity.State.Move = sim.MoveClimb
	flags := c.entity.State.MoveFlags()
	s.mu.Unlock()
	if fired() || flags != protocol.FlagClimbing {
		t.Errorf("a shot in a climb was accepted, or its flags are %#x", flags)
	}
	s.mu.Lock()
	c.entity.State.Move = sim.MoveNone
	s.mu.Unlock()
	if !fired() {
		t.Error("a shot after the roll was dropped")
	}
}

// One who drags, one who is dragged and one who is down hold jump against a
// crate: none climbs it. Up again with free hands, each does.
func TestFullHandsDoNotClimb(t *testing.T) {
	st := openTestStore(t)
	kade, ana, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	_, ca := joinToken(t, s, url, kade)
	_, cb := joinToken(t, s, url, ana)
	pos, f := contestedSpot(t, s)
	up := terrain.Normalize(pos)
	mid := pos.Add(f.Scale(1.4)).Add(up.Scale(0.4))
	q := sim.QuatFromBasis(sim.Vec{up[1]*f[2] - up[2]*f[1], up[2]*f[0] - up[0]*f[2], up[0]*f[1] - up[1]*f[0]}, up, f)
	s.mu.Lock()
	defer s.mu.Unlock()
	crate := protocol.Collider{Kind: protocol.ColliderBox, Center: [3]float32{float32(mid[0]), float32(mid[1]), float32(mid[2])}, Half: [3]float32{1, 0.5, 1},
		Quat: [4]float32{float32(q[0]), float32(q[1]), float32(q[2]), float32(q[3])}}
	look := [3]float32{float32(f[0]), float32(f[1]), float32(f[2])}
	climbs := func(c *client) bool {
		c.entity.State = sim.State{Pos: pos, Facing: f, Grounded: true}
		c.input.Store(&protocol.Input{MoveY: 1, LookDir: look, ActionMask: protocol.ActionJump})
		for range 5 {
			if c.step(s.terrain, []protocol.Collider{crate}); c.entity.State.Move == sim.MoveClimb {
				return true
			}
		}
		return false
	}
	if !climbs(ca) || !climbs(cb) {
		t.Fatal("the crate cannot be climbed at all")
	}
	for _, bleed := range []int{900, 300} { // crawling, incapacitated
		cb.vitals = sim.Vitals{BleedTicks: bleed, BleedMax: 900}
		if climbs(cb) {
			t.Errorf("downed with %d ticks left it climbs", bleed)
		}
		ca.drags, cb.heldBy = cb, ca
		if climbs(ca) {
			t.Error("one who drags climbs")
		}
		cb.entity.State = sim.State{Pos: pos, Facing: f, Grounded: true}
		for range 5 {
			if s.pull(cb, f.Scale(2)); cb.entity.State.Move != sim.MoveNone {
				t.Fatalf("one who is dragged has move %d", cb.entity.State.Move)
			}
		}
		ca.drags, cb.heldBy = nil, nil
	}
	sim.Revive(&cb.vitals, 25)
	if !climbs(ca) || !climbs(cb) {
		t.Error("with free hands again it does not climb")
	}
}
