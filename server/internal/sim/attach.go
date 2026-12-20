// Phase 32 weapon customization (docs/GDD.md "Weapon customization"):
// attachments fitted into a weapon instance's slots and the ammo type it
// loads. FoldWeapon is the ONE function that turns an instance (def ×
// quality × wear × attachments × ammo) into the numbers the server uses;
// WeaponWith (mod.go) is it plus the Phase 13 worn mod. Every reader of a
// weapon's numbers goes through them (TestNoWeaponReaderBypassesFold).
package sim

import (
	"math"
	"slices"
	"sort"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/store"
)

// Refusal reasons of the mod and ammo ops (docs/PROTOCOL.md 0x0022/0x0023).
const (
	ReasonNoSlot     = "no_slot"
	ReasonWrongClass = "wrong_class"
	ReasonOccupied   = "occupied"
	ReasonNotYours   = "not_yours"
	ReasonBagFull    = "bag_full"
	ReasonEmptySlot  = "empty"
	ReasonWrongAmmo  = "wrong_ammo"
)

// EffectMult is effect key's multiplier m as an attachment of quality q
// applies it: a gain (m moving the stat the good way) grows with quality
// (1 + (m−1)·QualityMult(q)), a cost shrinks (1 + (m−1)/QualityMult(q)).
// zoom and the flags are not scaled.
func EffectMult(key string, m float64, q int) float64 {
	if slices.Contains(defs.EffectAbsolute, key) {
		return m
	}
	qm := QualityMult(q)
	d := m - 1
	lower := slices.Contains(defs.EffectLowerIsGood, key)
	if (lower && d < 0) || (!lower && d > 0) {
		return 1 + d*qm
	}
	return 1 + d/qm
}

// ApplyAttachments folds the fitted attachments into w, slot by slot in
// defs.AttachSlots order and each attachment's effects in key order (so the
// client's mirror multiplies in the same order and agrees to the bit).
// An attachment naming an unknown item adds nothing.
func ApplyAttachments(w defs.Weapon, reg *defs.Registry, mods []store.Stack) defs.Weapon {
	for _, slot := range defs.AttachSlots {
		for _, m := range mods {
			if m.Slot != slot {
				continue
			}
			a := reg.Items[m.Item].Attach
			if a == nil {
				continue
			}
			keys := make([]string, 0, len(a.Effects))
			for k := range a.Effects {
				keys = append(keys, k)
			}
			sort.Strings(keys)
			for _, k := range keys {
				v := EffectMult(k, a.Effects[k], m.Quality)
				switch k {
				case "spread_ads":
					w.SpreadAds *= v
				case "ads_time":
					w.AdsTime *= v
				case "spread_hip":
					w.SpreadHip *= v
				case "bloom":
					w.SpreadPerShot *= v
				case "recoil_v":
					w.RecoilV *= v
				case "recoil_h":
					w.RecoilH *= v
				case "sound":
					w.SoundRadius *= v
				case "reload":
					w.ReloadTime *= v
				case "magazine":
					w.Magazine = max(1, int(math.Round(float64(w.Magazine)*v)))
				case "falloff":
					w.FalloffStart *= v
					w.FalloffEnd *= v
				case "zoom":
					w.Zoom = v
				case "no_flash":
					w.NoFlash = v > 0
				case "laser":
					w.Laser = v > 0
				}
			}
		}
	}
	return w
}

// ApplyAmmo folds the loaded ammo type into w: damage × the type's damage
// (rounded, at least 1), pen + the type's pen (floored at 0), ammo_item the
// type. "" or the weapon's own ammo_item (or a type it cannot load) is w.
func ApplyAmmo(w defs.Weapon, reg *defs.Registry, ammo string) defs.Weapon {
	if ammo == "" || ammo == w.AmmoItem || !defs.AmmoFits(reg, w, ammo) {
		return w
	}
	a := reg.Items[ammo].Ammo
	w.AmmoItem = ammo
	w.Damage = max(1, int(math.Round(float64(w.Damage)*a.Damage)))
	w.Pen = math.Max(0, w.Pen+a.Pen)
	return w
}

// FoldWeapon is instance st's effective weapon table: the def's, damage by
// quality (Phase 29), spread and recoil grown by wear (Phase 30), then its
// attachments and its ammo type (Phase 32). false when st's item has no
// weapon table. The Phase 13 worn mod is WeaponWith's, on top.
func FoldWeapon(reg *defs.Registry, st store.Stack) (defs.Weapon, bool) {
	if reg == nil {
		return defs.Weapon{}, false
	}
	item, ok := reg.Items[st.Item]
	if !ok || item.Weapon == nil {
		return defs.Weapon{}, false
	}
	w := *item.Weapon
	w.Damage = ScaleByQuality(w.Damage, st.Quality)
	if st.UID != 0 {
		// Phase 30: a worn-out gun (below 25 %) sprays and kicks more.
		k := WeaponWearMult(st.Dur, st.DurMax)
		w.SpreadBase *= k
		w.SpreadMax *= k
		w.SpreadPerShot *= k
		w.RecoilV *= k
		w.RecoilH *= k
	}
	w = ApplyAttachments(w, reg, st.Fitted())
	return ApplyAmmo(w, reg, st.Ammo), true
}

// StackKg is one bag slot's weight: the def's × qty, plus a weapon's fitted
// attachments.
func StackKg(reg *defs.Registry, st store.Stack) float64 {
	kg := reg.Items[st.Item].Weight * float64(max(st.Qty, 1))
	for _, m := range st.Fitted() {
		kg += reg.Items[m.Item].Weight
	}
	return kg
}

// slotOf is where in mods slot is fitted, or -1.
func slotOf(mods []store.Stack, slot string) int {
	for i, m := range mods {
		if m.Slot == slot {
			return i
		}
	}
	return -1
}

// FitAttachment fits the bag instance attach into slot of the bag weapon
// weapon: the attachment leaves the bag and lives in the weapon's mods.
// Refusals: not_yours (either uid not carried, or not a weapon/attachment),
// no_slot (the weapon has no such slot, or the attachment is for another
// slot), wrong_class (the attachment does not fit the weapon's family),
// occupied (something is fitted there). All or nothing.
func FitAttachment(p *store.Player, reg *defs.Registry, weapon int64, slot string, attach int64) (store.Stack, error) {
	wi, ai := indexUID(p.Inventory, weapon), indexUID(p.Inventory, attach)
	if wi < 0 || ai < 0 || weapon == attach {
		return store.Stack{}, refuse(ReasonNotYours)
	}
	gun, att := p.Inventory[wi], p.Inventory[ai]
	wdef, adef := reg.Items[gun.Item], reg.Items[att.Item]
	if wdef.Weapon == nil || adef.Attach == nil {
		return store.Stack{}, refuse(ReasonNotYours)
	}
	if !slices.Contains(wdef.SlotsOf(), slot) || adef.Attach.Slot != slot {
		return store.Stack{}, refuse(ReasonNoSlot)
	}
	if !slices.Contains(adef.Attach.Fits, wdef.Weapon.Family) {
		return store.Stack{}, refuse(ReasonWrongClass)
	}
	mods := gun.Fitted()
	if slotOf(mods, slot) >= 0 {
		return store.Stack{}, refuse(ReasonOccupied)
	}
	att.Slot = slot
	gun = gun.WithFitted(append(slices.Clone(mods), att))
	inv := slices.Clone(p.Inventory)
	inv[wi] = gun
	inv = slices.Delete(inv, ai, ai+1)
	p.Inventory = inv
	PruneEquipped(p) // a worn gun's copy follows the bag's
	return gun, nil
}

// StripAttachment takes what is fitted in slot of the bag weapon back into
// the bag, whole. Refusals: not_yours, no_slot, empty (nothing fitted),
// bag_full (no free slot for it).
func StripAttachment(p *store.Player, reg *defs.Registry, weapon int64, slot string) (store.Stack, error) {
	wi := indexUID(p.Inventory, weapon)
	if wi < 0 || reg.Items[p.Inventory[wi].Item].Weapon == nil {
		return store.Stack{}, refuse(ReasonNotYours)
	}
	gun := p.Inventory[wi]
	if !slices.Contains(reg.Items[gun.Item].SlotsOf(), slot) {
		return store.Stack{}, refuse(ReasonNoSlot)
	}
	mods := gun.Fitted()
	i := slotOf(mods, slot)
	if i < 0 {
		return store.Stack{}, refuse(ReasonEmptySlot)
	}
	att := mods[i]
	att.Slot = ""
	inv := slices.Clone(p.Inventory)
	inv[wi] = gun.WithFitted(slices.Delete(slices.Clone(mods), i, i+1))
	inv, err := applyInstance(inv, att, reg)
	if err != nil {
		return store.Stack{}, refuse(ReasonBagFull)
	}
	p.Inventory = inv
	PruneEquipped(p)
	return inv[wi], nil
}

// SetAmmo picks the ammo type bag weapon weapon loads. Refusals: not_yours,
// wrong_ammo (not an ammo the weapon can load). The standard round is
// stored as "" so a weapon set back to it is the Phase 29 instance again.
// It returns the type the weapon loaded before.
func SetAmmo(p *store.Player, reg *defs.Registry, weapon int64, ammo string) (gun store.Stack, was string, err error) {
	wi := indexUID(p.Inventory, weapon)
	if wi < 0 {
		return store.Stack{}, "", refuse(ReasonNotYours)
	}
	gun = p.Inventory[wi]
	w := reg.Items[gun.Item].Weapon
	if w == nil {
		return store.Stack{}, "", refuse(ReasonNotYours)
	}
	if !defs.AmmoFits(reg, *w, ammo) {
		return store.Stack{}, "", refuse(ReasonWrongAmmo)
	}
	was = LoadedAmmo(reg, gun)
	if ammo == w.AmmoItem {
		ammo = ""
	}
	gun.Ammo = ammo
	p.Inventory = slices.Clone(p.Inventory)
	p.Inventory[wi] = gun
	PruneEquipped(p)
	return gun, was, nil
}

// LoadedAmmo is the ammo item instance st loads (its def's when unset).
func LoadedAmmo(reg *defs.Registry, st store.Stack) string {
	if st.Ammo != "" {
		return st.Ammo
	}
	if w := reg.Items[st.Item].Weapon; w != nil {
		return w.AmmoItem
	}
	return ""
}

// FittedIDs is the attachment item ids fitted to st, in slot order (the
// `equipped` event's tail, so other clients draw them).
func FittedIDs(st store.Stack) []string {
	var out []string
	mods := st.Fitted()
	for _, slot := range defs.AttachSlots {
		if i := slotOf(mods, slot); i >= 0 {
			out = append(out, mods[i].Item)
		}
	}
	return out
}
