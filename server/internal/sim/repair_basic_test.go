package sim

import (
	"testing"

	"space-adventure/server/internal/store"
)

// Loop polish 2 (2026-12-20): a starter can afford a repair. Vendor starter
// gear and any Crude/Standard instance (quality <= 40) patch with scrap;
// Fine and better crafted gear keeps the steel-plate / derived rule. The
// dur_max -3 % rule is the same for both.
func TestStarterRepairWithScrap(t *testing.T) {
	reg := realReg(t)
	cases := []struct {
		item    string
		quality int
		want    string
	}{
		{"armor.suit.scout", BaseQuality, "mat.scrap"}, // vendor stock, quality 50
		{"weapon.sidearm", BaseQuality, "mat.scrap"},   // vendor stock
		{"weapon.sidearm", 17, "mat.scrap"},            // a level-1 crafted Pocket Pulser (Crude)
		{"weapon.pulse", 40, "mat.scrap"},              // Standard
		{"weapon.pulse", 41, reg.Items["weapon.pulse"].Repair.Item},
		{"armor.suit.bulwark", BaseQuality, reg.Items["armor.suit.bulwark"].Repair.Item},
	}
	for _, c := range cases {
		inst, err := NewInstance(reg, c.item, "", "", c.quality)
		if err != nil {
			t.Fatal(err)
		}
		p := &store.Player{Inventory: []store.Stack{inst}, Equipped: map[string]store.Stack{}}
		WearUID(p, inst.UID, inst.DurMax/2)
		cost := RepairCost(reg.Items[c.item], p.Inventory[0])
		if cost.Item != c.want || cost.Qty < 1 {
			t.Fatalf("%s q%d: cost %+v, want %s", c.item, c.quality, cost, c.want)
		}
		if err := AddItem(p, cost.Item, cost.Qty, reg); err != nil {
			t.Fatal(err)
		}
		st, paid, err := Repair(p, inst.UID, reg)
		if err != nil || paid != cost || st.Dur != st.DurMax || st.DurMax >= inst.DurMax {
			t.Fatalf("%s q%d: repair %+v paid %+v err %v", c.item, c.quality, st, paid, err)
		}
		t.Logf("%s q%d at half wear: %d %s (dur_max %d -> %d)", c.item, c.quality, cost.Qty, cost.Item, inst.DurMax, st.DurMax)
	}
}
