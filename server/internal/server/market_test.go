package server

import (
	"context"
	"encoding/json"
	"fmt"
	"strings"
	"testing"
	"time"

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
		msg := fmt.Sprintf(`{"npc":%d,%s}`, npc, body)
		result := w.cmd(t, seq, protocol.OpMarket, msg)
		// The integration test can send a full trading session in one tick.
		if result.Status == protocol.StatusRateLimited {
			time.Sleep(250 * time.Millisecond)
			standAt(s, c, pos, f, look)
			seq++
			result = w.cmd(t, seq, protocol.OpMarket, msg)
		}
		return result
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
	// Fund, refuse a mismatched grade, settle, collect exactly once.
	good(b, cb, `"action":"order","item":"mat.ore.iron","grade":5,"qty":5,"price":3`)
	bid := list(`"bids":true`)
	active, err := st.Demand(context.Background(), s.Place(), time.Now())
	if err != nil || active["mat.ore.iron"].Wanted != 5 || active["mat.ore.iron"].Funded != 15 || active["mat.ore.iron"].Bid != 3 || active["mat.ore.iron"].Volume != 0 {
		t.Fatalf("open bids %+v, %v", active, err)
	}
	if !bid.Bid || cb.ident.Snapshot().Credits != 10 {
		t.Fatal("credits not reserved")
	}
	fill := trade("fill", bid) + `,"item":"mat.ore.iron","qty":5,"grade":4`
	if refusal(t, call(a, ca, fill)) != "wrong_goods" || count(ca, "mat.ore.iron") != 20 {
		t.Fatal("lower grade accepted")
	}
	good(b, cb, trade("refund", bid))
	if cb.ident.Snapshot().Credits != 25 {
		t.Fatal("refund")
	}
	good(b, cb, `"action":"order","item":"mat.ore.iron","grade":3,"qty":5,"price":3`)
	bid = list(`"bids":true`)
	fill = trade("fill", bid) + `,"item":"mat.ore.iron","qty":5,"grade":4`
	if refusal(t, call(b, cb, fill)) != "lot_unavailable" {
		t.Fatal("self fill")
	}
	good(a, ca, fill)
	if ca.ident.Snapshot().Credits != start+90 || count(ca, "mat.ore.iron") != 15 {
		t.Fatal("payment")
	}
	good(b, cb, trade("collect", bid))
	if count(cb, "mat.ore.iron") != 5 || refusal(t, call(b, cb, trade("collect", bid))) != "lot_unavailable" {
		t.Fatal("delivery")
	}
	stats, err := st.Demand(context.Background(), s.Place(), time.Now())
	if err != nil || stats["mat.ore.iron"].Volume != 5 || stats["mat.ore.iron"].Value != 15 || stats["mat.ore.iron"].Wanted != 0 || stats[gun.Item].Volume != 1 {
		t.Fatalf("history: %v %v", stats, err)
	}
	// Order criteria must survive both the escrow JSON and the public page.
	good(b, cb, `"action":"order","item":"weapon.smg.field","qty":1,"price":7,"quality":70`)
	gear := list(`"bids":true`)
	if gear.Stack.Quality != 70 || gear.Stack.Dur <= 0 {
		t.Fatalf("lost bid criteria: %+v", gear)
	}
	weak, _ := sim.NewInstance(s.reg, gear.Stack.Item, "", "Kade", 60)
	worn, _ := sim.NewInstance(s.reg, gear.Stack.Item, "", "Kade", 80)
	worn.Dur = 1
	fine, _ := sim.NewInstance(s.reg, gear.Stack.Item, "", "Kade", 82)
	give(ca, weak, worn, fine)
	deliver := func(uid int64) string {
		return trade("fill", gear) + fmt.Sprintf(`,"item":"weapon.smg.field","qty":1,"uid":%d`, uid)
	}
	for _, st := range []store.Stack{weak, worn} {
		if refusal(t, call(a, ca, deliver(st.UID))) != "wrong_goods" {
			t.Fatal("invalid quality or condition accepted")
		}
	}
	good(a, ca, deliver(fine.UID))
	good(b, cb, trade("collect", gear))
	persisted := cb.ident.Snapshot()
	if got, ok := sim.FindUID(&persisted, fine.UID); !ok || got.Quality != 82 {
		t.Fatal("buyer lost unique item")
	}
	var history struct{ Sales []store.Execution }
	if err := json.Unmarshal(good(a, ca, `"action":"history","product":"weapon.smg.field"`), &history); err != nil || len(history.Sales) != 1 || history.Sales[0].Rating != 82 {
		t.Fatalf("history %+v %v", history, err)
	}
	cb.ident.Mutate(func(p *store.Player) { p.Credits = 25 })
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
