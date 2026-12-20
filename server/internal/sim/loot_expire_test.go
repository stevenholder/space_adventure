package sim

import (
	"testing"

	"space-adventure/server/internal/protocol"
)

// TestLootExpires pins C124's other half (the spill itself is gone since
// Phase 31's bag drop): a drop lasts loot_lifetime ticks and then leaves
// the world — which never happened before Phase 12 registered StepLoot.
func TestLootExpires(t *testing.T) {
	w := NewWorld()
	next := uint32(100)
	var events []protocol.Event
	id := DropStack(w, "mat.ore.iron", 4, [3]float64{0, 150, 0}, func() uint32 { next++; return next }, StepCtx{Events: &events})
	if len(events) != 1 || events[0].EventID != protocol.EventLootDropped || events[0].EntityID != id {
		t.Fatalf("events %v", events)
	}
	dt := 1.0 / TickHz
	for i := 0; i < LootLifetimeTicks-1; i++ {
		w.Step(dt, StepCtx{World: w})
	}
	if w.Ents[id] == nil {
		t.Fatal("drop expired early")
	}
	w.Step(dt, StepCtx{World: w})
	if w.Ents[id] != nil {
		t.Fatal("drop did not expire at loot_lifetime")
	}
}
