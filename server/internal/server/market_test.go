package server

import (
	"context"
	"encoding/json"
	"fmt"
	"strings"
	"testing"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

func TestMarketTrade(t *testing.T) {
	st := openTestStore(t)
	kade, ana, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	a, ca := joinToken(t, s, url, kade)
	b, cb := joinToken(t, s, url, ana)
	var npc uint32
	s.mu.Lock()
	for _, e := range s.world.Ents {
		if s.reg.NPCs[e.Def].Kind == "shop" {
			npc = e.ID
			break
		}
	}
	s.mu.Unlock()
	n, target, ok := s.findNPC(npc)
	if !ok {
		t.Fatal("no trader")
	}
	f, _ := yawBasis(terrain.Normalize(target))
	pos := ground(s, target.Add(f.Scale(-2)))
	look := terrain.Normalize(target.Add(terrain.Normalize(target).Scale(n.EyeHeight())).Sub(pos.Add(terrain.Normalize(pos).Scale(eyeHeightMeters))))
	seq := uint16(10)
	call := func(w *pClient, c *client, body string) protocol.CmdResult {
		t.Helper()
		standAt(s, c, pos, f, look)
		seq++
		return w.cmd(t, seq, protocol.OpMarket, fmt.Sprintf(`{"npc":%d,%s}`, npc, body))
	}
	good := func(w *pClient, c *client, body string) []byte {
		t.Helper()
		r := call(w, c, body)
		if r.Status != protocol.StatusOK {
			t.Fatalf("%s: %d %s", body, r.Status, r.Data)
		}
		return r.Data
	}
	gun, _ := sim.NewInstance(s.reg, "weapon.pulse.field", "", "Kade", 83)
	mod, _ := sim.NewInstance(s.reg, "att.mag.ext", "", "Ana", 72)
	gun.Dur = 62
	gun = gun.WithFitted([]store.Stack{mod})
	give(ca, gun, store.Stack{Item: "mat.ore.iron", Grade: 4, Qty: 20})
	cb.ident.Mutate(func(p *store.Player) { p.Credits = 100 })
	start := ca.ident.Snapshot().Credits
	good(a, ca, fmt.Sprintf(`"action":"list","item":"%s","uid":%d,"qty":1,"price":75`, gun.Item, gun.UID))
	good(a, ca, `"action":"list","item":"mat.ore.iron","grade":4,"qty":12,"price":5`)
	if count(ca, gun.Item) != 0 || count(ca, "mat.ore.iron") != 8 {
		t.Fatal("listing did not reserve exact items")
	}
	list := func(filter string) marketRow {
		t.Helper()
		data := good(b, cb, `"action":"browse",`+filter)
		var page struct{ Lots []marketRow }
		if json.Unmarshal(data, &page) != nil || len(page.Lots) != 1 || strings.Contains(string(data), kade) {
			t.Fatalf("browse %s", data)
		}
		return page.Lots[0]
	}
	field := list(`"search":"fIeLd PuLsE"`)
	if match := list(`"product":"weapon.pulse.field"`); match.ID != field.ID {
		t.Fatal("price comparison")
	}
	trade := func(action string, r marketRow) string {
		return fmt.Sprintf(`"action":"%s","id":"%s","price":%d`, action, r.ID, r.Price)
	}
	if refusal(t, call(a, ca, trade("buy", field))) != "lot_unavailable" {
		t.Fatal("self trade")
	}
	if refusal(t, call(b, cb, trade("cancel", field))) != "lot_unavailable" {
		t.Fatal("foreign cancel")
	}
	before := cb.ident.Snapshot()
	cb.ident.Mutate(func(p *store.Player) {
		p.Inventory = make(store.Stacks, s.reg.InvSlots)
		for i := range p.Inventory {
			p.Inventory[i] = store.Stack{Item: "mat.parts", Qty: 1}
		}
	})
	if refusal(t, call(b, cb, trade("buy", field))) != "no_space" || cb.ident.Snapshot().Credits != 100 {
		t.Fatal("full bag charged")
	}
	cb.ident.Mutate(func(p *store.Player) { p.Inventory = before.Inventory })
	good(b, cb, trade("buy", field))
	if refusal(t, call(b, cb, trade("buy", field))) != "lot_unavailable" {
		t.Fatal("repeat buy")
	}
	buyer, err := st.GetPlayer(context.Background(), ana)
	if err != nil {
		t.Fatal(err)
	}
	received, ok := sim.FindUID(buyer, gun.UID)
	if !ok || received.Dur != 62 || received.Quality != 83 || received.Maker != "Kade" || len(received.Fitted()) != 1 || received.Fitted()[0].UID != mod.UID || buyer.Credits != 25 {
		t.Fatalf("buyer %+v %d", received, buyer.Credits)
	}
	good(a, ca, trade("claim", field))
	if refusal(t, call(a, ca, trade("claim", field))) != "lot_unavailable" || ca.ident.Snapshot().Credits != start+75 {
		t.Fatal("payout")
	}
	ore := list(`"kind":"material"`)
	if refusal(t, call(b, cb, trade("buy", ore))) != "not_enough_credits" {
		t.Fatal("whole lot price")
	}
	good(a, ca, trade("cancel", ore))
	if count(ca, "mat.ore.iron") != 20 {
		t.Fatal("lost materials")
	}
	s.mu.Lock()
	v := s.giveVehicle(ca, s.reg.Vehicles["ship.heavy"])
	s.mu.Unlock()
	s.persistKeys([]string{v.ID})
	good(a, ca, fmt.Sprintf(`"action":"list","vehicle":"%s","qty":1,"price":20`, v.ID))
	ship := list(`"kind":"vehicle"`)
	good(b, cb, trade("buy", ship))
	rows, err := store.ReadVehicles(context.Background(), st.DB, "id = $1", v.ID)
	s.mu.Lock()
	owned := s.vehicles[v.ID] != nil && s.vehicles[v.ID].Owner == cb.char
	s.mu.Unlock()
	if err != nil || len(rows) != 1 || rows[0].Owner != cb.char || rows[0].State != store.VehicleTowed || !owned {
		t.Fatal("ship title transfer")
	}
}
