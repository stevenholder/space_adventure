package defs

import "testing"

// Phase 32 (C248): attachments and special ammo come from the recipe tree
// and loot only — no vendor stocks one, each has exactly its recipe (a
// final from components; ammo from a part and a refined), and each drops
// from some loot table.
func TestAttachmentsAreCraftedOrLootedOnly(t *testing.T) {
	reg, err := Load()
	if err != nil {
		t.Fatal(err)
	}
	special := map[string]bool{}
	for id, it := range reg.Items {
		if it.Attach != nil || it.Ammo != nil {
			special[id] = true
		}
	}
	if len(special) != 10 {
		t.Fatalf("%d attachments + ammo types, want 8 + 2", len(special))
	}
	for _, n := range reg.NPCs {
		for _, row := range n.Stock {
			if special[row.Item] {
				t.Errorf("npc %s sells %s", n.ID, row.Item)
			}
		}
	}
	for id := range special {
		var made []Recipe
		for _, r := range reg.Recipes {
			if r.Output.Item == id {
				made = append(made, r)
			}
		}
		if len(made) != 1 {
			t.Errorf("%s: %d recipes", id, len(made))
			continue
		}
		r := made[0]
		for _, in := range r.Inputs {
			tier := reg.Items[in.Item].Tier
			if reg.Items[id].Attach != nil && tier != "component" {
				t.Errorf("%s takes %s (%s), want components only", id, in.Item, tier)
			}
			if reg.Items[id].Ammo != nil && tier != "part" && tier != "refined" {
				t.Errorf("%s takes %s (%s)", id, in.Item, tier)
			}
		}
		looted := false
		for _, entries := range reg.Loot {
			for _, e := range entries {
				looted = looted || e.Item == id
			}
		}
		if !looted {
			t.Errorf("%s drops from no loot table", id)
		}
	}
}
