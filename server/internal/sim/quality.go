// Item instances (Phase 29, docs/GDD.md "Item instances"): a unique item's
// identity (a uid issued once, ever) and its quality. Stats stay the def's;
// quality scales them through QualityMult.
package sim

import (
	"math"
	"sync/atomic"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/store"
)

// BaseQuality is a vendor's or a loot table's instance: the def exactly.
const BaseQuality = 50

// ReasonNoUID refuses a grant when no uid could be issued (the store's
// sequence is unreachable). The client shows it as "try again".
const ReasonNoUID = "try_again"

// QualityMult is the quality curve: linear, f(50) = 1, f(100) = 1.15,
// f(1) ≈ 0.853 (±15 % at the ends, ROADMAP Phase 29 decisions). Quality 0
// (a stackable, or nothing) reads as 50.
func QualityMult(q int) float64 {
	if q <= 0 {
		return 1
	}
	q = min(q, 100)
	return 1 + 0.15*float64(q-BaseQuality)/BaseQuality
}

// ScaleByQuality is a def stat as an instance of quality q has it,
// rounded, never below 1 for a positive stat.
func ScaleByQuality(v, q int) int {
	if v <= 0 {
		return v
	}
	return max(1, int(math.Round(float64(v)*QualityMult(q))))
}

// CraftQuality is a crafted instance's quality from the recipe skill's
// level: 25 at level 1 rising to 100 at 99, rounded — deterministic and
// monotone (Phase 29). Phase 33 crafts use GradedQuality.
func CraftQuality(level int) int {
	level = max(1, min(level, 99))
	return min(100, 25+(75*(level-1)+49)/98)
}

// SkillTerm is the Phase 29 skill curve rescaled to 10–70: 10 at level 1,
// 70 at 99, rounded, monotone (Phase 33).
func SkillTerm(level int) int {
	level = max(1, min(level, 99))
	return 10 + (60*(level-1)+49)/98
}

// GradedQuality is a crafted instance's quality (Phase 33, ROADMAP "Grade
// and quality"): clamp(SkillTerm(level) + 6 × the mean component grade,
// 1, 100), rounded. A mean of 0 (nothing graded went in) reads as grade 1.
// Level 1 with grade-1 inputs is 16 (Crude); level 99 with grade 5 is 100.
func GradedQuality(level int, meanGrade float64) int {
	if meanGrade < 1 {
		meanGrade = 1
	}
	return max(1, min(100, SkillTerm(level)+int(math.Round(6*meanGrade))))
}

// QualityTier names a quality's band: five even bands of 20.
func QualityTier(q int) string {
	switch {
	case q <= 20:
		return "Crude"
	case q <= 40:
		return "Standard"
	case q <= 60:
		return "Fine"
	case q <= 80:
		return "Superior"
	}
	return "Masterwork"
}

// localUID is the process-local uid source for a server with no store
// (every session ephemeral): it counts DOWN from -1, so its uids can never
// equal a sequence-issued one (always positive) even in one process.
var localUID atomic.Int64

func newUID(reg *defs.Registry) int64 {
	if reg != nil && reg.NewUID != nil {
		return reg.NewUID()
	}
	return localUID.Add(-1)
}

// NewInstance mints one instance of a unique item: a fresh uid, quality
// clamped to 1–100, full durability (the def's dur_max × the quality
// curve), maker and skin. A uid source that fails refuses try_again.
func NewInstance(reg *defs.Registry, item, skin, maker string, quality int) (store.Stack, error) {
	uid := newUID(reg)
	if uid == 0 {
		return store.Stack{}, refuse(ReasonNoUID)
	}
	q := max(1, min(quality, 100))
	dm := ScaleByQuality(reg.Items[item].MaxDur(), q)
	return store.Stack{Item: item, Qty: 1, UID: uid, Quality: q, Dur: dm, DurMax: dm, Maker: maker, Skin: skin}, nil
}

// Normalize migrates a loaded bag (and its worn map) to Phase 29 on load,
// idempotently: an old skinned item id becomes its base item + skin; a
// stack of a unique def becomes qty instances at BaseQuality; an equipped
// slot naming an item id becomes the first such instance not already worn
// (dropped when none is left); a worn uid the bag no longer holds is
// unworn. A chest's contents migrate the same way (a Player with no
// worn map).
func Normalize(p *store.Player, reg *defs.Registry) error {
	var out []store.Stack
	for _, st := range p.Inventory {
		if rs, ok := reg.Reskin[st.Item]; ok {
			st.Item, st.Skin = rs.Item, rs.Skin
		}
		def, known := reg.Items[st.Item]
		if !known || !def.Unique || st.UID != 0 {
			out = append(out, st)
			continue
		}
		for range max(st.Qty, 1) {
			inst, err := NewInstance(reg, st.Item, st.Skin, "", BaseQuality)
			if err != nil {
				return err
			}
			out = append(out, inst)
		}
	}
	p.Inventory = out
	for slot, held := range p.Equipped {
		if held.UID != 0 {
			continue
		}
		if rs, ok := reg.Reskin[held.Item]; ok {
			held.Item, held.Skin = rs.Item, rs.Skin
		}
		if !reg.Items[held.Item].Unique {
			p.Equipped[slot] = store.Stack{Item: held.Item, Qty: 1}
			continue
		}
		delete(p.Equipped, slot)
		for _, st := range p.Inventory {
			if st.Item == held.Item && st.UID != 0 && st.Skin == held.Skin && wornIn(p, st.UID) == "" {
				p.Equipped[slot] = st
				break
			}
		}
	}
	PruneEquipped(p)
	return nil
}
