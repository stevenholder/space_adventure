package server

import (
	"context"
	"encoding/json"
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

// #475: five orders run one after the other, finished ones wait in the table,
// and taking them leaves the running ones alone, across a save.
func TestBenchQueue(t *testing.T) {
	db := openTestStore(t)
	ctx := context.Background()
	p := &store.Player{Token: "queue-owner", Name: "Bex", Inventory: store.Stacks{{Item: "mat.ore.iron", Qty: 50}, {Item: "mat.scrap", Qty: 50}}}
	if err := db.PutPlayer(ctx, p); err != nil {
		t.Fatal(err)
	}
	w := artisanWorld(p, shopNPC(), 5)
	lookAt(&w, benchAimHeight)
	at := time.Now()
	var xp int
	w.Collected = func(o []store.BenchOrder) { xp += len(o) }
	do := func(body string) (uint8, map[string]any) {
		r := handleCmd(newCmdRate(at), at, protocol.Cmd{Seq: 1, Opcode: protocol.OpCraft, Data: []byte(body)}, w)
		var m map[string]any
		_ = json.Unmarshal(r.Data, &m)
		return r.Status, m
	}
	const order, collect = `{"npc":2,"recipe":"recipe.cells","qty":1}`, `{"npc":2,"collect":true}`
	for i := 0; i < benchQueue; i++ {
		if st, m := do(order); st != protocol.StatusOK {
			t.Fatalf("order %d refused: %v", i+1, m)
		}
	}
	ore := sim.CountItem(w.Player, "mat.ore.iron")
	if st, m := do(order); st == protocol.StatusOK || m["reason"] != "queue_full" || sim.CountItem(w.Player, "mat.ore.iron") != ore {
		t.Fatalf("a sixth order: %v", m)
	}
	if err := db.SaveMove(ctx, nil, nil, w.Player); err != nil {
		t.Fatal(err)
	}
	saved, err := db.GetPlayer(ctx, p.Token)
	if err != nil {
		t.Fatal(err)
	}
	w.Player = saved
	q := w.Player.BenchOrder.Queue()
	if len(q) != benchQueue {
		t.Fatalf("%d orders after a reload", len(q))
	}
	for i := 1; i < len(q); i++ {
		if q[i].StartedMS != q[i-1].ReadyMS {
			t.Fatalf("order %d starts at %d, the one before is ready at %d", i+1, q[i].StartedMS, q[i-1].ReadyMS)
		}
	}
	at = time.UnixMilli(q[1].ReadyMS)
	// Two are stored: there is room in the queue again.
	if st, m := do(order); st != protocol.StatusOK {
		t.Fatalf("stored orders block the queue: %v", m)
	}
	st, m := do(collect)
	if st != protocol.StatusOK || m["orders"] != 2.0 || m["bench"] == nil || xp != 2 {
		t.Fatalf("collect two of six: %v, xp for %d", m, xp)
	}
	cells := sim.CountItem(w.Player, "ammo.cell")
	if left := w.Player.BenchOrder.Queue(); len(left) != 4 || left[0].ReadyMS != q[2].ReadyMS || cells != 60 {
		t.Fatalf("%d orders left, %d cells", len(left), cells)
	}
	if st, _ := do(collect); st == protocol.StatusOK {
		t.Fatal("took a running order")
	}
	at = at.Add(time.Hour)
	if st, m := do(collect); st != protocol.StatusOK || m["orders"] != 4.0 || w.Player.BenchOrder != nil || sim.CountItem(w.Player, "ammo.cell") != 180 {
		t.Fatalf("collect the rest: %v", m)
	}
}
