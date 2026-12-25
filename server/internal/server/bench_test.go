package server

import (
	"context"
	"testing"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

func TestBenchOfflineTray(t *testing.T) {
	db := openTestStore(t)
	ctx := context.Background()
	p := &store.Player{Token: "tray-owner", Name: "Bex", Inventory: store.Stacks{{Item: "mat.ore.iron", Qty: 6}, {Item: "mat.scrap", Qty: 3}}}
	if err := db.PutPlayer(ctx, p); err != nil {
		t.Fatal(err)
	}
	w := artisanWorld(p, shopNPC(), 5)
	lookAt(&w, benchAimHeight)
	const order = `{"npc":2,"recipe":"recipe.cells","qty":2}`
	const collect = `{"npc":2,"collect":true}`
	if st, _ := run(w, protocol.OpCraft, order); st != 0 {
		t.Fatal("start refused")
	}
	if sim.CountItem(p, "mat.ore.iron") != 2 || sim.CountItem(p, "mat.scrap") != 1 {
		t.Fatal("batch not reserved")
	}
	if st, _ := run(w, protocol.OpCraft, collect); st == 0 {
		t.Fatal("early collection")
	}
	if st, _ := run(w, protocol.OpCraft, `{"npc":2,"recipe":"recipe.cells","qty":1}`); st == 0 {
		t.Fatal("overwrote tray")
	}
	// Start a second batch on the forge while the bench is occupied.
	w.Reg.Items["mat.ingot.iron"] = defs.Item{ID: "mat.ingot.iron", StackMax: 50}
	w.Reg.Recipes["recipe.ingot"] = defs.Recipe{ID: "recipe.ingot", Station: "forge", Skill: "smithing", Level: 1, Seconds: 4,
		Inputs: []defs.ItemQty{{Item: "mat.ore.iron", Qty: 2}}, Output: defs.ItemQty{Item: "mat.ingot.iron", Qty: 1}}
	find := w.FindNPC
	w.FindNPC = func(id uint32) (defs.NPC, sim.Vec, bool) {
		if id == 5 {
			return defs.NPC{ID: "npc.forge", Kind: "forge"}, sim.Vec{2, planetSurfaceY, 0}, true
		}
		return find(id)
	}
	if st, m := run(w, protocol.OpCraft, `{"npc":5,"recipe":"recipe.ingot","qty":1}`); st != 0 || m["forge"] == nil {
		t.Fatalf("forge did not start alongside bench: %v", m)
	}
	save := func() {
		if err := db.SaveMove(ctx, nil, nil, w.Player); err != nil {
			t.Fatal(err)
		}
		saved, err := db.GetPlayer(ctx, p.Token)
		if err != nil {
			t.Fatal(err)
		}
		w.Player = saved
	}
	save()
	if w.Player.BenchOrder == nil || len(w.Player.BenchOrder.Output) == 0 || sim.CountItem(w.Player, "ammo.cell") != 0 {
		t.Fatal("lost escrow on reload")
	}
	when := time.UnixMilli(w.Player.BenchOrder.ReadyMS + 1000)
	take := func() bool {
		result := handleCmd(newCmdRate(when), when, protocol.Cmd{Seq: 1, Opcode: protocol.OpCraft, Data: []byte(collect)}, w)
		return result.Status == protocol.StatusOK
	}
	owner := w.Player
	w.Player = &store.Player{Name: "Other"}
	if take() {
		t.Fatal("another player collected")
	}
	w.Player = owner
	w.Pos[0] = -15
	if take() {
		t.Fatal("remote collection")
	}
	w.Pos[0] = 0
	w.Reg.InvSlots = 1
	if take() || w.Player.BenchOrder == nil || sim.CountItem(w.Player, "ammo.cell") != 0 {
		t.Fatal("full bag lost output")
	}
	w.Reg.InvSlots = 20
	if !take() {
		t.Fatal("pickup refused")
	}
	save()
	if take() || sim.CountItem(w.Player, "ammo.cell") != 60 || w.Player.BenchOrder != nil {
		t.Fatal("repeated collection")
	}
	if w.Player.ForgeOrder == nil || sim.CountItem(w.Player, "mat.ingot.iron") != 0 {
		t.Fatal("bench collection changed the offline forge order")
	}
	when = time.UnixMilli(w.Player.ForgeOrder.ReadyMS + 1000)
	fetch := func() uint8 {
		return handleCmd(newCmdRate(when), when, protocol.Cmd{Seq: 1, Opcode: protocol.OpCraft, Data: []byte(`{"npc":5,"collect":true}`)}, w).Status
	}
	if fetch() != protocol.StatusOK {
		t.Fatal("offline forge pickup refused")
	}
	save()
	if fetch() == protocol.StatusOK || w.Player.ForgeOrder != nil || sim.CountItem(w.Player, "mat.ingot.iron") != 1 {
		t.Fatal("expected exactly one ingot after reloading both trays")
	}
}
