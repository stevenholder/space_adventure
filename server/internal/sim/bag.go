// The death bag (Phase 31, docs/GDD.md "Soft death"): dying in contested
// space drops everything carried but not worn as one lootable bag. It
// replaces Phase 12's material spill everywhere.
package sim

import "space-adventure/server/internal/store"

// StripBag takes everything out of p's bag that is not worn and returns
// it, instances whole. Kept: every worn instance (by uid) and the whole
// stack of a worn stackable (the mod slot), and the credits. The rounds
// loaded in the gun's magazine are not in the bag at all (the magazine is
// the connection's), so they stay by construction; the reserve is bag and
// drops.
//
// ponytail: a worn stackable keeps its whole stack, not one unit — the
// mod slot is the only one, and splitting a mod stack is not worth a rule.
func StripBag(p *store.Player) []store.Stack {
	wornUID := map[int64]bool{}
	wornItem := map[string]bool{}
	for _, st := range p.Equipped {
		if st.UID != 0 {
			wornUID[st.UID] = true
		} else if st.Item != "" {
			wornItem[st.Item] = true
		}
	}
	var bag []store.Stack
	kept := make([]store.Stack, 0, len(p.Equipped))
	for _, st := range p.Inventory {
		if (st.UID != 0 && wornUID[st.UID]) || (st.UID == 0 && wornItem[st.Item]) {
			kept = append(kept, st)
			continue
		}
		if st.Qty > 0 {
			bag = append(bag, st)
		}
	}
	p.Inventory = kept
	return bag
}
