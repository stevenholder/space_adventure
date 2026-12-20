package sim

import (
	"testing"

	"space-adventure/server/internal/store"
)

// TestStripBag (C234): the bag is everything carried and not worn,
// instances whole; worn gear, the worn mod stack and credits stay.
func TestStripBag(t *testing.T) {
	rifle := store.Stack{Item: "weapon.pulse", Qty: 1, UID: 7, Quality: 63, Dur: 90, DurMax: 104, Maker: "Kade"}
	spare := store.Stack{Item: "weapon.pulse", Qty: 1, UID: 8, Quality: 50, Dur: 100, DurMax: 100}
	suit := store.Stack{Item: "armor.suit.scout", Qty: 1, UID: 9, Quality: 50, Dur: 100, DurMax: 100}
	p := &store.Player{Credits: 500,
		Inventory: []store.Stack{rifle, {Item: "ammo.cell", Qty: 90}, spare, suit, {Item: "mat.ore.iron", Qty: 7}, {Item: "mod.scope", Qty: 2}},
		Equipped:  map[string]store.Stack{"primary": rifle, "chest": suit, "mod": {Item: "mod.scope", Qty: 1}}}
	bag := StripBag(p)
	if len(bag) != 3 || bag[0].Item != "ammo.cell" || bag[0].Qty != 90 || bag[1] != spare || bag[2].Item != "mat.ore.iron" || bag[2].Qty != 7 {
		t.Fatalf("bag %+v, want ammo 90, the spare rifle whole, ore 7", bag)
	}
	if len(p.Inventory) != 3 || p.Inventory[0] != rifle || p.Inventory[1] != suit || p.Inventory[2].Item != "mod.scope" || p.Credits != 500 {
		t.Fatalf("kept %+v credits %d, want the worn rifle, suit and mod stack", p.Inventory, p.Credits)
	}
	if p.Equipped["primary"].UID != 7 || p.Equipped["chest"].UID != 9 {
		t.Fatalf("worn map changed: %+v", p.Equipped)
	}
	if again := StripBag(p); len(again) != 0 {
		t.Fatalf("second strip %+v", again)
	}
}
