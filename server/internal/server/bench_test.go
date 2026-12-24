package server

import (
	"context"
	"testing"
	"time"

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
	w.Reg.InvSlots = 2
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
}
