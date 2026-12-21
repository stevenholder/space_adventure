package store

import (
	"context"
	"reflect"
	"testing"
)

// Phase 32 (C244): a weapon's fitted attachments — whole nested instances
// with their slot — and its ammo choice survive the player row (bag and
// equipped) and a structure's stacks (chest, bank, hold) on both engines.
func TestKittedWeaponRoundTrip(t *testing.T) {
	scope := Stack{Item: "att.optic.scope4", Qty: 1, UID: 41, Quality: 88, Dur: 70, DurMax: 115, Maker: "Ana", Slot: "optic"}
	sup := Stack{Item: "att.muzzle.suppressor", Qty: 1, UID: 42, Quality: 50, Dur: 100, DurMax: 100, Slot: "muzzle"}
	gun := Stack{Item: "weapon.pulse", Qty: 1, UID: 40, Quality: 63, Dur: 90, DurMax: 100, Maker: "Kade", Ammo: "ammo.cell.ap"}.WithFitted([]Stack{scope, sup})
	spare := Stack{Item: "weapon.smg", Qty: 1, UID: 43, Quality: 50, Dur: 100, DurMax: 100}.WithFitted([]Stack{{Item: "att.mag.ext", Qty: 1, UID: 44, Quality: 20, Dur: 80, DurMax: 80, Slot: "magazine"}})
	eachEngine(t, func(t *testing.T, s *Store) {
		ctx := context.Background()
		p := sample()
		p.Inventory = []Stack{{Item: "ammo.cell.ap", Qty: 40}, gun, spare}
		p.Equipped = map[string]Stack{"primary": gun}
		if err := s.PutPlayer(ctx, p); err != nil {
			t.Fatal(err)
		}
		got, err := s.GetPlayer(ctx, p.Token)
		if err != nil || got == nil {
			t.Fatalf("GetPlayer: %v %v", got, err)
		}
		if !reflect.DeepEqual(got.Inventory, p.Inventory) || !reflect.DeepEqual(got.Equipped, p.Equipped) {
			t.Fatalf("player round trip:\n got %+v %+v\nwant %+v %+v", got.Inventory, got.Equipped, p.Inventory, p.Equipped)
		}
		if f := got.Inventory[1].Fitted(); len(f) != 2 || f[0] != scope || f[1] != sup {
			t.Fatalf("fitted %+v", f)
		}
		chest := &Structure{ID: "s_9_k", Owner: "tok-a", OwnerName: "Kade", Item: "structure.chest",
			Pos: [3]float64{1, 150, 2}, PlacedMs: 9, Stacks: []Stack{spare, gun}}
		if err := s.PutStructure(ctx, chest); err != nil {
			t.Fatal(err)
		}
		all, err := s.ListStructures(ctx)
		if err != nil || len(all) != 1 || !reflect.DeepEqual(all[0].Stacks, chest.Stacks) {
			t.Fatalf("chest round trip: %+v %v", all, err)
		}
	})
}
