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

// invOf decodes an inventory-bearing cmd_result.
func invOf(t *testing.T, r protocol.CmdResult) (inv []store.Stack, eq map[string]store.Stack) {
	t.Helper()
	var body struct {
		Inventory []store.Stack          `json:"inventory"`
		Equipped  map[string]store.Stack `json:"equipped"`
	}
	if err := json.Unmarshal(r.Data, &body); err != nil {
		t.Fatalf("%s: %v", r.Data, err)
	}
	return body.Inventory, body.Equipped
}

func waitPlayerRow(t *testing.T, st *store.Store, token string, ok func(*store.Player) bool) *store.Player {
	t.Helper()
	deadline := time.Now().Add(5 * time.Second)
	for time.Now().Before(deadline) {
		p, err := st.GetPlayer(context.Background(), token)
		if err == nil && p != nil && ok(p) {
			return p
		}
		time.Sleep(20 * time.Millisecond)
	}
	t.Fatalf("row %s never matched", token)
	return nil
}

// C221 (server, SQLite): two rifles with their own uids survive a
// reconnect AND a restart onto a fresh server on the same database; the
// restarted server's next uid is past both (the sequence, not a reuse).
// C223: a v1 row (a skin item id, an item-id worn slot) loads migrated.
func TestInstancesSurviveRestart(t *testing.T) {
	ctx := context.Background()
	st := openTestStore(t)
	kade, _ := putRows(t, st)

	s1, url1 := newStrictWorld(t, st, false)
	a, c := joinToken(t, s1, url1, kade)
	c.ident.Mutate(func(p *store.Player) {
		if err := sim.AddItem(p, "weapon.pulse", 2, s1.reg); err != nil {
			t.Fatal(err)
		}
	})
	inv, _ := invOf(t, a.cmdOK(t, 1, protocol.OpInventory, `{}`))
	if len(inv) != 3 || inv[0].Item != sim.StandardUndersuit {
		t.Fatalf("the issued undersuit and two rifles: %+v", inv)
	}
	inv = inv[1:]
	if inv[0].UID <= 0 || inv[1].UID <= inv[0].UID || inv[0].Item != "weapon.pulse" {
		t.Fatalf("two rifles: %+v (sequence uids are positive)", inv)
	}
	r := a.cmdOK(t, 2, protocol.OpEquip, `{"slot":"primary","uid":`+itoa(inv[1].UID)+`}`)
	if _, eq := invOf(t, r); eq["primary"] != inv[1] {
		t.Fatalf("equip by uid: %s", r.Data)
	}
	a.ws.conn.Close()
	waitPlayerRow(t, st, kade, func(p *store.Player) bool { return len(p.Inventory) == 3 && p.Equipped["primary"].UID == inv[1].UID })

	// Restart: a new server, same database.
	s2, url2 := newStrictWorld(t, st, false)
	b, c2 := joinToken(t, s2, url2, kade)
	inv2, eq2 := invOf(t, b.cmdOK(t, 1, protocol.OpInventory, `{}`))
	if len(inv2) != 3 || inv2[1] != inv[0] || inv2[2] != inv[1] || eq2["primary"] != inv[1] {
		t.Fatalf("after restart %+v %+v, want %+v", inv2, eq2, inv)
	}
	var fresh int64
	c2.ident.Mutate(func(p *store.Player) {
		_ = sim.AddItem(p, "weapon.smg", 1, s2.reg)
		fresh = p.Inventory[3].UID
	})
	if fresh <= inv[1].UID {
		t.Fatalf("restarted server issued uid %d, not past %d", fresh, inv[1].UID)
	}
	b.ws.conn.Close()
	waitPlayerRow(t, st, kade, func(p *store.Player) bool { return len(p.Inventory) == 4 })
	time.Sleep(100 * time.Millisecond) // the session's last save is in

	// C223: an old row loads migrated.
	if _, err := st.DB.ExecContext(ctx, `UPDATE player SET inventory = $1, equipped = $2 WHERE token = $3`,
		`[{"item":"weapon.pulse.dune","qty":1},{"item":"ammo.cell","qty":30}]`, `{"primary":"weapon.pulse.dune"}`, kade); err != nil {
		t.Fatal(err)
	}
	time.Sleep(50 * time.Millisecond)
	d, _ := joinToken(t, s2, url2, kade)
	inv3, eq3 := invOf(t, d.cmdOK(t, 1, protocol.OpInventory, `{}`))
	if len(inv3) != 3 || inv3[2].Item != sim.StandardUndersuit || inv3[0].Item != "weapon.pulse" || inv3[0].Skin != "dune" || inv3[0].UID <= 0 || eq3["primary"] != inv3[0] {
		t.Fatalf("migrated old row: %+v %+v", inv3, eq3)
	}
}

// An old chest row's skin item migrates when the server boots, and the
// migration is written back (the next boot reads the same uid).
func TestChestMigratesOnBoot(t *testing.T) {
	ctx := context.Background()
	st := openTestStore(t)
	kade, _ := putRows(t, st)
	if err := st.PutStructure(ctx, &store.Structure{ID: "s_1", Owner: kade, OwnerName: "Kade", Item: "structure.chest",
		Pos: [3]float64{0, 150, 0}, Stacks: []store.Stack{{Item: "weapon.smg.frost", Qty: 1}}}); err != nil {
		t.Fatal(err)
	}
	newStrictWorld(t, st, false)
	rows, err := st.ListStructures(ctx)
	if err != nil || len(rows) != 1 || len(rows[0].Stacks) != 1 {
		t.Fatalf("rows %+v %v", rows, err)
	}
	got := rows[0].Stacks[0]
	if got.Item != "weapon.smg" || got.Skin != "frost" || got.UID <= 0 || got.Quality != sim.BaseQuality || rows[0].Planet != "haven" {
		t.Fatalf("migrated chest %+v planet %q", got, rows[0].Planet)
	}
	newStrictWorld(t, st, false)
	if again, _ := st.ListStructures(ctx); again[0].Stacks[0] != got {
		t.Fatalf("second boot re-migrated: %+v vs %+v", again[0].Stacks[0], got)
	}
}

// C222 (cmd): one instance through drop → pick up → chest → sell →
// buyback, by uid at every step, keeps uid / quality / maker / skin.
func TestInstanceCmdPaths(t *testing.T) {
	reg, err := defs.Load()
	if err != nil {
		t.Fatal(err)
	}
	gun, _ := sim.NewInstance(reg, "weapon.pulse", "dune", "Kade", 77)
	p := &store.Player{Name: "Kade", Credits: 1000, Inventory: []store.Stack{gun}, Equipped: map[string]store.Stack{}}
	w := testWorld(p, defs.NPC{ID: "trader", Kind: "shop", Stock: []defs.StockRow{{Item: "weapon.pulse", Skin: "dune", Price: 300}}}, 2)
	w.Reg = reg
	lookAt(&w, defs.DefaultNPCEyeHeight)
	c := &client{}
	w.Buyback = func() []buybackEntry { return append([]buybackEntry(nil), c.buyback...) }
	w.PushBuyback = c.pushBuyback
	w.PopBuyback = c.popBuyback
	var ground []store.Stack
	w.Drop = func(st store.Stack) uint32 { ground = append(ground, st); return 9 }
	chest := &store.Player{}
	w.FindStructure = func(id uint32) (structureInfo, bool) {
		return structureInfo{Item: reg.Items["structure.chest"], Pos: sim.Vec{2, planetSurfaceY, 0}, Mine: true}, id == 7
	}
	w.ChestMove = func(id uint32, _ string, f func(*store.Player) error) ([]store.Stack, error) {
		err := f(chest)
		return chest.Inventory, err
	}
	uid := itoa(gun.UID)

	if st, m := run(w, protocol.OpEquip, `{"slot":"primary","uid":`+uid+`}`); st != protocol.StatusOK || m["equipped"] == nil {
		t.Fatalf("equip: %d %v", st, m)
	}
	if st, m := run(w, protocol.OpDrop, `{"uid":`+uid+`}`); st != protocol.StatusOK || len(p.Inventory) != 0 || len(p.Equipped) != 0 || len(ground) != 1 || ground[0] != gun {
		t.Fatalf("drop: %d %v ground %+v", st, m, ground)
	}
	if err := sim.GrantLoot(p, ground[0], reg); err != nil || p.Inventory[0] != gun {
		t.Fatalf("pick up: %v %+v", err, p.Inventory)
	}
	lookAt(&w, structureAimHeight)
	if st, m := run(w, protocol.OpChestPut, `{"structure":7,"uid":`+uid+`}`); st != protocol.StatusOK || len(chest.Inventory) != 1 || chest.Inventory[0] != gun {
		t.Fatalf("chest put: %d %v", st, m)
	}
	if st, m := run(w, protocol.OpChestTake, `{"structure":7,"uid":`+uid+`}`); st != protocol.StatusOK || len(p.Inventory) != 1 || p.Inventory[0] != gun {
		t.Fatalf("chest take: %d %v", st, m)
	}
	lookAt(&w, defs.DefaultNPCEyeHeight)
	if st, m := run(w, protocol.OpShopSell, `{"npc":1,"uid":`+uid+`}`); st != protocol.StatusOK || len(p.Inventory) != 0 || p.Credits != 1070 {
		t.Fatalf("sell: %d %v credits %d", st, m, p.Credits)
	}
	st, m := run(w, protocol.OpShopList, `{"npc":1}`)
	bb, _ := m["buyback"].([]any)
	if st != protocol.StatusOK || len(bb) != 1 || bb[0].(map[string]any)["uid"].(float64) != float64(gun.UID) || bb[0].(map[string]any)["price"].(float64) != 70 {
		t.Fatalf("buyback row: %d %v", st, m)
	}
	if st, m := run(w, protocol.OpShopBuyback, `{"npc":1,"uid":`+uid+`}`); st != protocol.StatusOK || len(p.Inventory) != 1 || p.Inventory[0] != gun || p.Credits != 1000 {
		t.Fatalf("buyback: %d %v %+v", st, m, p.Inventory)
	}
	// A shop row in a skin: a new instance, quality 50, no maker; the
	// unskinned row is not stocked here.
	if st, m := run(w, protocol.OpShopBuy, `{"npc":1,"item":"weapon.pulse","qty":1}`); st != protocol.StatusRefused || m["reason"] != "no_stock" {
		t.Fatalf("unskinned row: %d %v", st, m)
	}
	if st, m := run(w, protocol.OpShopBuy, `{"npc":1,"item":"weapon.pulse","skin":"dune","qty":1}`); st != protocol.StatusOK || len(p.Inventory) != 2 {
		t.Fatalf("buy dune: %d %v", st, m)
	}
	if b := p.Inventory[1]; b.Skin != "dune" || b.Quality != sim.BaseQuality || b.Maker != "" || b.UID == gun.UID || b.UID == 0 {
		t.Fatalf("bought %+v", b)
	}
}

func itoa(n int64) string {
	b, _ := json.Marshal(n)
	return string(b)
}
