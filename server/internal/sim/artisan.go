// Phase 12 artisan rules on the player row: selling to a shop and crafting
// at the bench (docs/GDD.md "shop_sell", "The workbench and recipes"). Both
// build the new inventory in full before assigning, like Buy — a refusal at
// any step leaves p untouched.
package sim

import (
	"maps"
	"math"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/skills"
	"space-adventure/server/internal/store"
)

// Phase 12 refusal reasons.
const (
	ReasonUnsellable       = "unsellable"
	ReasonEquipped         = "equipped"
	ReasonUnknownRecipe    = "unknown_recipe"
	ReasonMissingMaterials = "missing_materials"
	ReasonLocked           = "locked"
)

// SellPrice is what one unit of item fetches: floor(value × rate × (1 +
// bonus)). 0 when the item has no value.
func SellPrice(def defs.Item, rate, bonus float64) int64 {
	if def.Value <= 0 {
		return 0
	}
	return int64(math.Floor(float64(def.Value) * rate * (1 + bonus)))
}

// skinnedDef is def as a skin sells: the skin's value when it names one.
func skinnedDef(def defs.Item, skin string) defs.Item {
	if sk := def.SkinOf(skin); sk != nil && sk.Value > 0 {
		def.Value = sk.Value
	}
	return def
}

// SellAt validates a shop_sell in the GDD's order — qty, item known, item
// has a value, qty owned, not worn — then shrinks the stacks and grows the
// credits atomically. bonus is the resolved sell_bonus synergy.
func SellAt(p *store.Player, npc defs.NPC, item string, qty int, reg *defs.Registry, bonus float64) (int64, error) {
	paid, _, err := Sell(p, npc, item, 0, qty, reg, bonus)
	return paid, err
}

// Sold is one stack or instance a sale took, and what it fetched.
type Sold struct {
	Stack store.Stack
	Price int64
}

// Sell is SellAt that also names an instance (uid != 0: that one, qty 1)
// and returns what left the bag whole, for the buyback (Phase 29). By item
// id a unique def sells unworn instances only; a skinned instance sells at
// its skin's value.
func Sell(p *store.Player, npc defs.NPC, item string, uid int64, qty int, reg *defs.Registry, bonus float64) (int64, []Sold, error) {
	return SellPick(p, npc, item, uid, qty, PickLow, reg, bonus)
}

// SellPick is Sell choosing which grades of a stackable go (Phase 33): a
// sale of graded stacks leaves one buyback row per grade.
func SellPick(p *store.Player, npc defs.NPC, item string, uid int64, qty int, pick Pick, reg *defs.Registry, bonus float64) (int64, []Sold, error) {
	if npc.Kind != "shop" {
		return 0, nil, refuse(ReasonNoStock)
	}
	if uid != 0 {
		st, ok := FindUID(p, uid)
		if !ok {
			return 0, nil, refuse(ReasonNotOwned)
		}
		item, qty = st.Item, 1
	}
	if qty < 1 || qty > MaxQty {
		return 0, nil, refuse(ReasonBadQty)
	}
	def, ok := reg.Items[item]
	if !ok {
		return 0, nil, refuse(ReasonUnknownItem)
	}
	if def.Value <= 0 {
		return 0, nil, refuse(ReasonUnsellable)
	}
	if CountPick(p, item, pick) < qty {
		return 0, nil, refuse(ReasonNotOwned)
	}
	var sold []store.Stack
	if def.Unique {
		// The named instance, or qty unworn ones of the def.
		for _, st := range p.Inventory {
			if len(sold) < qty && st.Item == item && st.UID != 0 && (uid == 0 || st.UID == uid) {
				if wornIn(p, st.UID) != "" {
					if uid != 0 {
						return 0, nil, refuse(ReasonEquipped)
					}
					continue
				}
				sold = append(sold, st)
			}
		}
		if len(sold) < qty {
			return 0, nil, refuse(ReasonEquipped)
		}
	} else {
		for _, held := range p.Equipped {
			if held.Item == item {
				return 0, nil, refuse(ReasonEquipped)
			}
		}
		scratch := store.Player{Inventory: p.Inventory}
		taken, err := TakeStacksPick(&scratch, item, qty, pick)
		if err != nil {
			return 0, nil, err
		}
		sold = taken
	}
	var paid int64
	out := make([]Sold, 0, len(sold))
	for _, st := range sold {
		price := SellPrice(skinnedDef(def, st.Skin), defs.SellRate, bonus) * int64(st.Qty)
		paid += price
		out = append(out, Sold{st, price})
		if st.UID != 0 {
			if _, err := TakeUID(p, st.UID); err != nil {
				return 0, nil, err
			}
		} else if _, err := TakeStacksPick(p, item, st.Qty, Pick(GradeOf(st))); err != nil {
			return 0, nil, err
		}
	}
	p.Credits += paid
	return paid, out, nil
}

// Phase 22 crafts are channels of units (docs/GDD.md "The refinery"): the
// server takes one unit's inputs when the unit starts, lands its output
// when it ends, and hands the inputs back if it is cancelled. These are
// the three moves on the player row; the timing lives in the server.

// CraftCheck refuses in the cmd's order — locked, missing_materials (for
// one unit), no_space (the output once that unit's inputs are out, at the
// grade they make).
func CraftCheck(p *store.Player, r defs.Recipe, level int, reg *defs.Registry) error {
	return CraftCheckPick(p, r, level, PickLow, reg)
}

// CanManufacture gates starting a job only. Finished items carry no skill requirement.
func CanManufacture(p *store.Player, r defs.Recipe, level int) bool {
	return level >= r.Level && (r.Specialist == "" || skills.LevelForXP(p.Skills.XP[r.Specialist]) >= r.Rank)
}

// CraftCheckPick is CraftCheck spending the grades pick names (Phase 33).
func CraftCheckPick(p *store.Player, r defs.Recipe, level int, pick Pick, reg *defs.Registry) error {
	if !CanManufacture(p, r, level) {
		return refuse(ReasonLocked)
	}
	scratch := store.Player{Inventory: p.Inventory}
	taken, err := TakeUnitPick(&scratch, r, pick)
	if err != nil {
		return err
	}
	if r.Output.Vehicle != "" {
		return nil // it needs no room in a bag
	}
	return FitsGrade(scratch.Inventory, r.Output.Item, OutputGrade(reg, taken), r.Output.Qty, reg)
}

// TakeUnit removes one unit's inputs, all or none (missing_materials).
// A consumed input may have been worn (the old drill in the mk2 recipe):
// a slot must not name an item the bag no longer holds.
func TakeUnit(p *store.Player, r defs.Recipe) error {
	_, err := TakeUnitPick(p, r, PickLow)
	return err
}

// TakeUnitPick is TakeUnit spending the grades pick names (Phase 33) and
// returning exactly what left the bag — every grade, every instance — so
// a cancel gives back the very stacks and the output grade is theirs.
func TakeUnitPick(p *store.Player, r defs.Recipe, pick Pick) ([]store.Stack, error) {
	for _, in := range r.Inputs {
		if CountPick(p, in.Item, pick) < in.Qty {
			return nil, refuse(ReasonMissingMaterials)
		}
	}
	var taken []store.Stack
	inv, eq := p.Inventory, maps.Clone(p.Equipped)
	for _, in := range r.Inputs {
		got, err := TakeStacksPick(p, in.Item, in.Qty, pick)
		if err != nil {
			p.Inventory, p.Equipped = inv, eq // all or none
			return nil, err
		}
		taken = append(taken, got...)
	}
	return taken, nil
}

// ReturnStacks puts taken stacks back whole, best effort (a cancelled
// unit: the slots they left are free unless something landed since).
func ReturnStacks(p *store.Player, taken []store.Stack, reg *defs.Registry) {
	for _, st := range taken {
		_ = AddStack(p, st, reg)
	}
}

// MeanGrade is the input-weighted mean grade of the graded stacks among
// taken (Phase 33), 0 when none is graded.
func MeanGrade(reg *defs.Registry, taken []store.Stack) float64 {
	n, sum := 0, 0
	for _, st := range taken {
		if st.UID != 0 || !reg.Items[st.Item].Graded() {
			continue
		}
		n += st.Qty
		sum += st.Qty * GradeOf(st)
	}
	if n == 0 {
		return 0
	}
	return float64(sum) / float64(n)
}

// OutputGrade is a graded output's grade (Phase 33, ROADMAP "Grade and
// quality"): the floor of the input-weighted mean grade, 1 when nothing
// graded went in.
func OutputGrade(reg *defs.Registry, taken []store.Stack) int {
	return max(1, min(defs.MaxGrade, int(math.Floor(MeanGrade(reg, taken)+1e-9))))
}

// LandUnit adds one unit's output plus bonus (craft_extra) and returns how
// many landed; no_space leaves p untouched. The bonus unit only exists for
// stackables: a second chest plate has nowhere to go.
func LandUnit(p *store.Player, r defs.Recipe, bonus int, reg *defs.Registry) (int, error) {
	return LandUnitBy(p, r, bonus, reg, "", BaseQuality)
}

// LandUnitBy is LandUnit for a crafter: a unique output is a new instance
// in the recipe's skin carrying maker and quality (CraftQuality of the
// recipe skill's level).
func LandUnitBy(p *store.Player, r defs.Recipe, bonus int, reg *defs.Registry, maker string, quality int) (int, error) {
	return LandUnitGraded(p, r, bonus, reg, maker, quality, 1)
}

// LandUnitGraded is LandUnitBy with the output grade a stackable output
// lands at (Phase 33; a unique output ignores it — its quality carries
// the grades).
func LandUnitGraded(p *store.Player, r defs.Recipe, bonus int, reg *defs.Registry, maker string, quality, grade int) (int, error) {
	outDef, ok := reg.Items[r.Output.Item]
	if !ok {
		return 0, refuse(ReasonUnknownItem)
	}
	if outDef.StackMax <= 1 || outDef.Kind == "structure" { // a second bench from one bench's inputs is not a bonus
		bonus = 0
	}
	made := r.Output.Qty + bonus
	if err := Grant(p, reg, defs.ItemQty{Item: r.Output.Item, Qty: made, Skin: r.Output.Skin, Grade: grade}, maker, quality); err != nil {
		return 0, err
	}
	return made, nil
}

// ReturnUnit hands a cancelled unit's inputs back by recipe, best effort,
// at grade 1 — the fallback for a caller that did not keep what it took
// (TakeUnitPick's stacks and ReturnStacks are the exact path).
func ReturnUnit(p *store.Player, r defs.Recipe, reg *defs.Registry) {
	for _, in := range r.Inputs {
		_ = AddItem(p, in.Item, in.Qty, reg)
	}
}
