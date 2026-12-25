package server

import (
	"fmt"
	"testing"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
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
	id := sim.DropStack(s.world, "ammo.cell", 2, [3]float64{3, 0, 0}, s.nextWorldID, sim.StepCtx{})
	if _, _, reason := s.lootLocked(c, p, lootRequest{Target: id, Action: "all"}, nil); reason != "out_of_range" {
		t.Fatal(reason)
	}
	c.entity.State.Pos[0] = 3
	if n, left, why := s.lootLocked(c, p, lootRequest{Target: id, Action: "all"}, nil); n != 2 || len(left) != 0 || why != "" {
		t.Fatal(n, left, why)
	}
	if n, _, why := s.lootLocked(c, p, lootRequest{Target: id, Action: "all"}, nil); n != 0 || why != "gone" || len(p.Inventory) != 1 || p.Inventory[0].Qty != 2 {
		t.Fatal("duplicate pickup", p.Inventory)
	}
}

// What a player put down trains nobody who picks it up.
func TestDropTrainsNoScavenging(t *testing.T) {
	s, _ := newTestServer(t)
	c := &client{entity: &entity{}}
	c.entity.State.Pos = sim.Vec(terrain.Normalize(terrain.Vec{1, 0, 0}).Scale(s.terrain.SampleRadius(terrain.Vec{1, 0, 0})))
	pick := func(id uint32) int64 {
		s.mu.Lock()
		defer s.mu.Unlock()
		e := s.world.Ents[id]
		e.Data.(*sim.LootState).HoldTicks = 0
		c.entity.State.Pos = sim.Vec(e.Pos)
		c.xpPending = nil
		if n, _, why := s.lootLocked(c, &store.Player{}, lootRequest{Target: id, Action: "all"}, nil); n != 3 {
			t.Fatal(n, why)
		}
		return c.xpPending["scavenging"]
	}
	if xp := pick(s.dropAhead(c, store.Stack{Item: "ammo.cell", Qty: 3})); xp != 0 {
		t.Errorf("a player's drop trained %d", xp)
	}
	s.mu.Lock()
	id := sim.DropStack(s.world, "ammo.cell", 3, [3]float64(c.entity.State.Pos), s.nextWorldID, sim.StepCtx{})
	s.mu.Unlock()
	if pick(id) == 0 {
		t.Error("found loot trained nothing")
	}
}

func TestLootContainerSelection(t *testing.T) {
	s, _ := newTestServer(t)
	c := &client{entity: &entity{}}
	p := &store.Player{}
	s.mu.Lock()
	defer s.mu.Unlock()
	id := sim.DropStack(s.world, "ammo.cell", 3, [3]float64{}, s.nextWorldID, sim.StepCtx{})
	st := s.world.Ents[id].Data.(*sim.LootState)
	st.More = []store.Stack{{Item: "mat.scrap", Qty: 2}, {Item: "mat.hide", Qty: 1}}
	n, rows, reason := s.lootLocked(c, p, lootRequest{Target: id, Action: "view"}, nil)
	if n != 0 || reason != "" || len(rows) != 3 || len(p.Inventory) != 0 || len(c.xpPending) > 0 {
		t.Fatal("preview changed state", n, rows, reason)
	}
	slot := 1
	take := lootRequest{Target: id, Action: "take", Slot: &slot, Item: "mat.scrap"}
	if !take.valid() || (lootRequest{Target: id, Action: "take"}).valid() {
		t.Fatal("invalid selection accepted")
	}
	n, rows, reason = s.lootLocked(c, p, take, nil)
	if n != 2 || reason != "" || len(rows) != 2 || rows[0].Item != "ammo.cell" || rows[1].Item != "mat.hide" || len(p.Inventory) != 1 || p.Inventory[0].Item != "mat.scrap" {
		t.Fatal(n, rows, reason, p.Inventory)
	}
	if n, _, why := s.lootLocked(c, &store.Player{}, take, nil); why != "changed" || n != 0 {
		t.Fatal("stale selection grabbed another item")
	}
	slot = 0
	take.Item = "ammo.cell"
	n, rows, reason = s.lootLocked(c, p, take, nil)
	if n != 3 || reason != "" || len(rows) != 1 || rows[0].Item != "mat.hide" {
		t.Fatal(n, rows, reason)
	}
	c.entity.State.Pos[0] = 3
	if _, _, why := s.lootLocked(c, p, lootRequest{Target: id, Action: "view"}, nil); why != "out_of_range" {
		t.Fatal("remote preview")
	}
}
