package server

import (
	"testing"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// Crouch and roll over the wire (docs/MOVES.md): the row's flags, no sprint
// flag while crouched, a crouched eye for the NPCs, and no shot in a roll.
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
	if !fired() {
		t.Error("a shot after the roll was dropped")
	}
}
