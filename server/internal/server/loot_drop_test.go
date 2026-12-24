package server

import (
	"fmt"
	"testing"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// TestLootDropReachesWorld: a dead NPC must produce a loot entity in the world.
//
// The wire half of this is covered by syncWorldEnts announcing new entities,
// which was the bug that left gunner projectiles invisible: snapshot rows carry
// no entity_type, so an entity created at runtime and never announced is a row
// the client cannot render. t16 proves projectiles now arrive; a loot drop only
// happens when something dies, which that test does not do, so it is asserted
// here instead of left to chance.
func TestLootDropReachesWorld(t *testing.T) {
	s, _ := newTestServer(t)
	s.mu.Lock()
	defer s.mu.Unlock()

	var victim *npcAI
	for _, n := range s.npcAI {
		if n.arch.Loot != "" {
			victim = n
			break
		}
	}
	if victim == nil {
		t.Fatal("no combat NPC with a loot table in the world")
	}
	before := len(s.world.Order())
	victim.ent.Health = 0
	s.dropNPCLoot(victim)

	after := s.world.Order()
	if len(after) <= before {
		t.Fatalf("no loot entity created: %d -> %d", before, len(after))
	}
	found := false
	for _, id := range after {
		if e := s.world.Ents[id]; e != nil && e.Kind == sim.EntityKind(protocol.EntityTypeLoot) {
			found = true
			loot := e.Data.(*sim.LootState)
			if loot.Source != victim.ent.ID || loot.Corpse != victim.ent.Def || string(spawnData(e)) != fmt.Sprintf("%s\x00%s\x00%d", e.Def, victim.ent.Def, victim.ent.ID) {
				t.Fatal("missing body on loot spawn")
			}
		}
	}
	if !found {
		t.Error("world gained an entity but none of type loot")
	}
}

// Range and single-grant checks for explicit pickup.
func TestLootInteraction(t *testing.T) {
	s, _ := newTestServer(t)
	c := &client{entity: &entity{}}
	p := &store.Player{}
	s.mu.Lock()
	defer s.mu.Unlock()
	id := sim.DropStack(s.world, "ammo.cell", 2, [3]float64{2, 0, 0}, s.nextWorldID, sim.StepCtx{})
	if _, _, reason := s.collectLootLocked(c, p, id, nil); reason != "out_of_range" {
		t.Fatal(reason)
	}
	c.entity.State.Pos[0] = 2
	if n, left, why := s.collectLootLocked(c, p, id, nil); n != 2 || left || why != "" {
		t.Fatal(n, left, why)
	}
	if n, _, why := s.collectLootLocked(c, p, id, nil); n != 0 || why != "gone" || len(p.Inventory) != 1 || p.Inventory[0].Qty != 2 {
		t.Fatal("duplicate pickup", p.Inventory)
	}
}
