package server

import (
	"slices"
	"testing"

	"space-adventure/server/internal/protocol"
)

func TestLamp(t *testing.T) {
	st := openTestStore(t)
	s, url := newStrictWorld(t, st, true)
	_, ca := joinToken(t, s, url, "")
	b, _ := joinToken(t, s, url, "")
	hears := func(what string) {
		t.Helper()
		for range 200 {
			ev, err := protocol.DecodeEvent(b.ws.nextOf(t, protocol.MsgEvent))
			if err != nil {
				t.Fatal(err)
			}
			if ev.EventID == protocol.EventWorn && ev.EntityID == ca.id && string(ev.Data) == what {
				return
			}
		}
		t.Fatalf("the other one never hears %q", what)
	}
	lit := func(w *protocol.Input, tick uint32) string {
		s.mu.Lock()
		defer s.mu.Unlock()
		ca.input.Store(w)
		s.stepLamp(ca, tick)
		return ca.entity.Lamp
	}
	on := &protocol.Input{Mode: 2, ActionMask: protocol.ActionLamp}
	if lit(on, 1_000_000) != lampOn {
		t.Fatal("the lamp is not on")
	}
	hears("lamp=on")
	s.mu.Lock()
	told := slices.ContainsFunc(lookFrames(ca.entity), func(f []byte) bool { return string(f) == string(wornFrame(ca.id, slotLamp, lampOn)) })
	s.mu.Unlock()
	if !told {
		t.Error("who joins is not told")
	}
	if lit(&protocol.Input{}, 1_000_002) != lampOn {
		t.Error("it is switched as fast as inputs come")
	}
	if lit(&protocol.Input{}, 1_000_000+lampEvery) != "" {
		t.Error("the lamp is still on")
	}
	hears("lamp=")
}
