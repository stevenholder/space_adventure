package store

import (
	"context"
	"encoding/json"
	"reflect"
	"testing"
)

// Loop defaults (2026-12-20): a weapon instance's Uses (shots or swings
// toward its next wear point) survives the player row and a structure's
// stacks on both engines; a stack written before the field existed loads
// with Uses 0.
func TestWeaponUsesRoundTrip(t *testing.T) {
	gun := Stack{Item: "weapon.pulse", Qty: 1, UID: 70, Quality: 50, Dur: 99, DurMax: 100, Uses: 37}
	blade := Stack{Item: "melee.sword", Qty: 1, UID: 71, Quality: 50, Dur: 100, DurMax: 100, Uses: 4}
	eachEngine(t, func(t *testing.T, s *Store) {
		ctx := context.Background()
		p := sample()
		p.Inventory = []Stack{{Item: "ammo.cell", Qty: 40}, gun, blade}
		p.Equipped = map[string]Stack{"primary": gun, "melee": blade}
		if err := s.PutPlayer(ctx, p); err != nil {
			t.Fatal(err)
		}
		got, err := s.GetPlayer(ctx, p.Token)
		if err != nil || got == nil {
			t.Fatalf("GetPlayer: %v %v", got, err)
		}
		if !reflect.DeepEqual(got.Inventory, p.Inventory) || !reflect.DeepEqual(got.Equipped, p.Equipped) || got.Inventory[1].Uses != 37 {
			t.Fatalf("player round trip:\n got %+v %+v\nwant %+v %+v", got.Inventory, got.Equipped, p.Inventory, p.Equipped)
		}
		chest := &Structure{ID: "s_7_u", Owner: "tok-a", OwnerName: "Kade", Item: "structure.chest",
			Pos: [3]float64{1, 150, 2}, PlacedMs: 9, Stacks: []Stack{gun}}
		if err := s.PutStructure(ctx, chest); err != nil {
			t.Fatal(err)
		}
		all, err := s.ListStructures(ctx)
		if err != nil || len(all) != 1 || all[0].Stacks[0].Uses != 37 {
			t.Fatalf("chest round trip: %+v %v", all, err)
		}
	})

	// An old save (no "uses") loads as 0 uses; a fresh gun writes no key.
	old, err := DecodeStacks([]byte(`{"v":2,"stacks":[{"item":"weapon.pulse","qty":1,"uid":9,"quality":50,"dur":100,"dur_max":100,"maker":"","skin":"","mods":[]}]}`))
	if err != nil || len(old) != 1 || old[0].Uses != 0 || old[0].UID != 9 {
		t.Fatalf("old save: %+v %v", old, err)
	}
	b, _ := json.Marshal(Stack{Item: "weapon.pulse", Qty: 1, UID: 9, Dur: 100, DurMax: 100})
	if string(b) != `{"item":"weapon.pulse","qty":1,"uid":9,"quality":0,"dur":100,"dur_max":100,"maker":"","skin":"","mods":[]}` {
		t.Fatalf("a gun with no uses writes %s", b)
	}
}
