// Phase 32 weapon customization (docs/GDD.md "Weapon customization"): the
// attachment and ammo-type data. The fold that turns a weapon instance, its
// fitted attachments and its loaded ammo into the numbers every reader uses
// is sim.WeaponWith; this file is only the shapes and their audit.
package defs

import (
	"fmt"
	"slices"
)

// Attachment slots, in the order a weapon lists and folds them.
var AttachSlots = []string{"optic", "muzzle", "underbarrel", "magazine"}

// Attach is an attachment item's rule: the weapon slot it is fitted in,
// the weapon families it fits, and its effects. An effect is a multiplier
// on a weapon stat (EffectKeys), except zoom (the ADS magnification) and
// the flags no_flash / laser (1 = on).
type Attach struct {
	Slot    string             `json:"slot"`
	Fits    []string           `json:"fits"`
	Effects map[string]float64 `json:"effects"`
}

// AmmoDef is an ammo type's modifiers on the weapon that loads it: Base is
// the standard round it stands in for (a weapon whose ammo_item is Base
// may load it), Damage a multiplier, Pen added to the weapon's pen.
type AmmoDef struct {
	Base   string  `json:"base"`
	Damage float64 `json:"damage"`
	Pen    float64 `json:"pen"`
}

// EffectLowerIsGood names the multiplier effects where a value below 1 is
// the gain (and above 1 the cost); EffectHigherIsGood the reverse. Every
// effect key is in exactly one of them or in EffectAbsolute.
var (
	EffectLowerIsGood  = []string{"spread_ads", "ads_time", "spread_hip", "bloom", "recoil_v", "recoil_h", "sound", "reload"}
	EffectHigherIsGood = []string{"magazine", "falloff"}
	EffectAbsolute     = []string{"zoom", "no_flash", "laser"}
)

// EffectKnown reports whether k is an effect key.
func EffectKnown(k string) bool {
	return slices.Contains(EffectLowerIsGood, k) || slices.Contains(EffectHigherIsGood, k) || slices.Contains(EffectAbsolute, k)
}

// SlotsOf is the weapon item's attachment slots (none for a non-weapon).
func (it Item) SlotsOf() []string {
	if it.Weapon == nil {
		return nil
	}
	return it.Slots
}

// AmmoFits reports whether weapon w may load ammo item id: its own
// ammo_item, or an ammo type whose base is it.
func AmmoFits(reg *Registry, w Weapon, id string) bool {
	if id == w.AmmoItem {
		return true
	}
	a := reg.Items[id].Ammo
	return a != nil && a.Base == w.AmmoItem
}

// Phase 32 defaults for a weapon row that leaves the keys out.
const (
	DefaultSoundRadius = 45.0 // m
	DefaultAdsTime     = 0.25 // s
)

func applyPhase32Defaults(w *Weapon) {
	if w.SoundRadius <= 0 {
		w.SoundRadius = DefaultSoundRadius
	}
	if w.AdsTime <= 0 {
		w.AdsTime = DefaultAdsTime
	}
	if w.SpreadHip <= 0 {
		w.SpreadHip = 1
	}
}

// auditAttach refuses attachment and ammo data that the fold could not use:
// an unknown slot or effect, a weapon slot list naming an unknown slot, an
// attachment fitting no family, an ammo type with no known base.
func auditAttach(reg *Registry) error {
	families := map[string]bool{}
	for _, it := range reg.Items {
		for _, sl := range it.Slots {
			if !slices.Contains(AttachSlots, sl) || it.Weapon == nil {
				return fmt.Errorf("defs: item %s: slots are weapon slots, one of %v", it.ID, AttachSlots)
			}
		}
		if it.Weapon != nil && len(it.Slots) > 0 {
			if it.Weapon.Family == "" {
				return fmt.Errorf("defs: item %s: a weapon with slots names its family", it.ID)
			}
			families[it.Weapon.Family] = true
		}
	}
	for _, it := range reg.Items {
		if a := it.Attach; a != nil {
			if it.Kind != "attachment" || !it.Unique || !slices.Contains(AttachSlots, a.Slot) || len(a.Fits) == 0 || len(a.Effects) == 0 {
				return fmt.Errorf("defs: item %s: an attachment is a unique kind attachment with a slot, fits and effects", it.ID)
			}
			for _, f := range a.Fits {
				if !families[f] {
					return fmt.Errorf("defs: item %s: fits %q, no weapon of that family", it.ID, f)
				}
			}
			for k, v := range a.Effects {
				if !EffectKnown(k) || v <= 0 {
					return fmt.Errorf("defs: item %s: effect %q=%v (keys %v %v %v, positive)", it.ID, k, v, EffectLowerIsGood, EffectHigherIsGood, EffectAbsolute)
				}
			}
		} else if it.Kind == "attachment" {
			return fmt.Errorf("defs: item %s: kind attachment needs an attach table", it.ID)
		}
		if am := it.Ammo; am != nil {
			if b, ok := reg.Items[am.Base]; !ok || b.Kind != "ammo" || it.Kind != "ammo" || am.Damage <= 0 {
				return fmt.Errorf("defs: item %s: an ammo type names a known base ammo and a positive damage multiplier", it.ID)
			}
		}
	}
	return nil
}
