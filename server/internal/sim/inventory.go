// Inventory, credits and shop-purchase rules (docs/GDD.md, "Items and
// currency" and "Shop NPCs"). Buy and Equip are the validated entry points
// the cmd opcodes call (docs/tasks/phase2-wave2.md "W2-11"); every refusal
// is a machine-readable reason so cmd_result never carries prose
// (docs/PROTOCOL.md).
package sim

import (
	"math"
	"slices"
	"strings"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/store"
)

// RefusalError is a typed, machine-readable refusal from a validated
// inventory/shop operation. Its Reason is exactly the string cmd_result
// puts in {"reason": ...} — never prose for display.
type RefusalError struct{ Reason string }

func (e RefusalError) Error() string { return e.Reason }

// Refusal reasons (docs/GDD.md "Items and currency", "Shop NPCs").
const (
	ReasonBadQty              = "bad_qty"
	ReasonUnknownItem         = "unknown_item"
	ReasonNoStock             = "no_stock"
	ReasonInsufficientCredits = "insufficient_credits"
	ReasonNoSpace             = "no_space"
	ReasonNotOwned            = "not_owned"
	ReasonWrongSlot           = "wrong_slot"
)

func refuse(reason string) error { return RefusalError{Reason: reason} }

// MaxQty is the per-call quantity ceiling (docs/GDD.md "Items and
// currency"): qty must be >= 1 and <= 1000.
const MaxQty = 1000

// applyStack returns a NEW stack slice with qty of item added, honoring
// reg.InvSlots (max stack count) and the item's StackMax (max qty per
// stack). It never mutates stacks in place, so a caller can discard the
// result on error without touching the original slice — the atomicity Buy
// and AddItem depend on. Stackables only: an instance goes through
// applyInstance.
func applyStack(stacks []store.Stack, item string, qty int, stackMax int, invSlots int) ([]store.Stack, error) {
	return applyStackG(stacks, item, 0, qty, stackMax, invSlots)
}

// applyStackG is applyStack for one grade (Phase 33): a stack merges only
// into a stack of the same item AND grade (0 and 1 are one grade), so two
// grades of one material are two slots. grade must already be normalized
// (NormGrade).
func applyStackG(stacks []store.Stack, item string, grade, qty int, stackMax int, invSlots int) ([]store.Stack, error) {
	out := make([]store.Stack, len(stacks))
	copy(out, stacks)

	for i, s := range out {
		if s.Item == item && s.UID == 0 && gradeKey(s.Grade) == grade {
			newQty := s.Qty + qty
			if newQty > stackMax {
				return nil, refuse(ReasonNoSpace)
			}
			out[i] = store.Stack{Item: item, Qty: newQty, Skin: s.Skin, Grade: grade}
			return out, nil
		}
	}

	// No existing stack for this item: a new one is needed, which costs a
	// slot.
	if len(out) >= invSlots {
		return nil, refuse(ReasonNoSpace)
	}
	if qty > stackMax {
		return nil, refuse(ReasonNoSpace)
	}
	out = append(out, store.Stack{Item: item, Qty: qty, Grade: grade})
	return out, nil
}

// applyInstance returns a NEW slice with the instance st appended: one bag
// slot each, any number of one def.
func applyInstance(stacks []store.Stack, st store.Stack, reg *defs.Registry) ([]store.Stack, error) {
	if len(stacks) >= reg.InvSlots {
		return nil, refuse(ReasonNoSpace)
	}
	st.Qty = 1
	return append(slices.Clone(stacks), st), nil
}

// applyAny adds st whole: an instance as itself, a stack merged.
func applyAny(stacks []store.Stack, st store.Stack, reg *defs.Registry) ([]store.Stack, error) {
	if st.UID != 0 {
		return applyInstance(stacks, st, reg)
	}
	def, ok := reg.Items[st.Item]
	if !ok {
		return nil, refuse(ReasonUnknownItem)
	}
	return applyStackG(stacks, st.Item, NormGrade(def, st.Grade), st.Qty, def.StackMax, reg.InvSlots)
}

// Buy validates a shop_buy against npc's stock, in the order docs/GDD.md
// "Shop NPCs" specifies (item existence, stock, affordability, space), then
// debits credits and grants the item ATOMICALLY: the new credits/inventory
// are built in full before anything is assigned onto p, so a failure at any
// step — including the last one — leaves p completely unchanged.
func Buy(p *store.Player, npc defs.NPC, item string, qty int, reg *defs.Registry) error {
	return BuyAt(p, npc, item, qty, reg, 1)
}

// BuyAt is Buy with the unit price scaled by priceMult and rounded to the
// nearest credit (Phase 11 Commerce discount). priceMult 1 is Buy exactly.
func BuyAt(p *store.Player, npc defs.NPC, item string, qty int, reg *defs.Registry, priceMult float64) error {
	return BuySkin(p, npc, item, "", qty, reg, priceMult)
}

// BuySkin is BuyAt for the stock row selling item in skin ("" = its own
// look). A unique item lands as qty new instances at BaseQuality with no
// maker (Phase 29).
func BuySkin(p *store.Player, npc defs.NPC, item, skin string, qty int, reg *defs.Registry, priceMult float64) error {
	if qty < 1 || qty > MaxQty {
		return refuse(ReasonBadQty)
	}

	def, ok := reg.Items[item]
	if !ok {
		return refuse(ReasonUnknownItem)
	}

	if npc.Kind != "shop" {
		return refuse(ReasonNoStock)
	}
	var price int64 = -1
	for _, s := range npc.Stock {
		if s.Item == item && s.Skin == skin {
			price = s.Price
			break
		}
	}
	if price < 0 {
		return refuse(ReasonNoStock)
	}

	if priceMult > 0 && priceMult != 1 {
		price = int64(math.Round(float64(price) * priceMult))
	}
	cost := price * int64(qty)
	if cost > p.Credits {
		return refuse(ReasonInsufficientCredits)
	}

	newInv, err := grant(p.Inventory, reg, def, defs.ItemQty{Item: item, Qty: qty, Skin: skin}, "", BaseQuality)
	if err != nil {
		return err
	}

	// Everything validated and built — swap in atomically.
	p.Credits -= cost
	p.Inventory = newInv
	return nil
}

// Equip refuses unknown_item (not in the registry), not_owned (not in the
// player's inventory) and wrong_slot (the item's def slot does not match
// the requested slot). On success p.Equipped[slot] is the item — for a
// unique def the first carried instance not worn elsewhere (EquipUID
// names one).
func Equip(p *store.Player, slot, item string, reg *defs.Registry) error {
	return EquipUID(p, slot, item, 0, reg)
}

// EquipUID equips the carried instance uid (Phase 29) when uid != 0, else
// Equip's item rule. An empty item and uid 0 is the unequip.
func EquipUID(p *store.Player, slot, item string, uid int64, reg *defs.Registry) error {
	// The slot set is data (items.json equip_slots). A registry with none
	// declared keeps the Phase 2 world: primary only.
	if !SlotKnown(reg, slot) {
		return refuse(ReasonWrongSlot)
	}
	// An empty item is the unequip: the slot goes back to bare.
	if item == "" && uid == 0 {
		delete(p.Equipped, slot)
		return nil
	}
	var worn store.Stack
	if uid != 0 {
		i := indexUID(p.Inventory, uid)
		if i < 0 {
			return refuse(ReasonNotOwned)
		}
		worn = p.Inventory[i]
		item = worn.Item
	}
	def, ok := reg.Items[item]
	if !ok {
		return refuse(ReasonUnknownItem)
	}
	if uid == 0 {
		if def.Unique {
			// By id: the instance already in this slot, else the first not
			// worn elsewhere, else the first (it moves here).
			found := false
			for _, st := range p.Inventory {
				if st.Item != item || st.UID == 0 {
					continue
				}
				if in := wornIn(p, st.UID); in == slot || in == "" {
					worn, found = st, true
					if in == slot {
						break
					}
				} else if !found {
					worn, found = st, true
				}
			}
			if !found {
				return refuse(ReasonNotOwned)
			}
		} else {
			if CountItem(p, item) < 1 {
				return refuse(ReasonNotOwned)
			}
			worn = store.Stack{Item: item, Qty: 1}
		}
	}

	if !SlotAccepts(def.Slot, slot) {
		return refuse(ReasonWrongSlot)
	}
	// One instance is in one slot: a ring worn in accessory1 leaves it when
	// it goes to accessory2. A stackable may sit in two slots while two are
	// carried.
	for other, held := range p.Equipped {
		if other == slot || held.Item != item {
			continue
		}
		if (worn.UID != 0 && held.UID == worn.UID) || (worn.UID == 0 && CountItem(p, item) < 2) {
			delete(p.Equipped, other)
		}
	}

	if p.Equipped == nil {
		p.Equipped = make(map[string]store.Stack, 1)
	}
	p.Equipped[slot] = worn
	return nil
}

// wornIn is the slot holding instance uid, or "".
func wornIn(p *store.Player, uid int64) string {
	for slot, st := range p.Equipped {
		if st.UID == uid {
			return slot
		}
	}
	return ""
}

// indexUID is uid's index in stacks, or -1.
func indexUID(stacks []store.Stack, uid int64) int {
	for i, st := range stacks {
		if uid != 0 && st.UID == uid {
			return i
		}
	}
	return -1
}

// FindUID returns the carried instance uid.
func FindUID(p *store.Player, uid int64) (store.Stack, bool) {
	if i := indexUID(p.Inventory, uid); i >= 0 {
		return p.Inventory[i], true
	}
	return store.Stack{}, false
}

// PruneEquipped keeps every worn slot naming something still carried: an
// instance by uid (refreshed from the bag copy), a stackable by count.
// Whatever left the bag is no longer worn.
func PruneEquipped(p *store.Player) {
	for slot, held := range p.Equipped {
		if held.UID != 0 {
			if st, ok := FindUID(p, held.UID); ok {
				p.Equipped[slot] = st
			} else {
				delete(p.Equipped, slot)
			}
			continue
		}
		if CountItem(p, held.Item) == 0 {
			delete(p.Equipped, slot)
		}
	}
}

// SlotKnown reports whether slot is one the registry declares. With no
// declared set, "primary" is the whole set (Phase 2 registries and tests).
func SlotKnown(reg *defs.Registry, slot string) bool {
	if len(reg.EquipSlots) == 0 {
		return slot == "primary"
	}
	for _, s := range reg.EquipSlots {
		if s == slot {
			return true
		}
	}
	return false
}

// SlotAccepts reports whether an item declared for itemSlot may sit in
// slot. Exact match, except "accessory" items fit any accessoryN slot.
func SlotAccepts(itemSlot, slot string) bool {
	if itemSlot == slot {
		return true
	}
	return itemSlot == "accessory" && strings.HasPrefix(slot, "accessory")
}

// CountItem reports how many of item p is carrying, across its stacks.
func CountItem(p *store.Player, item string) int {
	n := 0
	for _, s := range p.Inventory {
		if s.Item == item {
			n += s.Qty
		}
	}
	return n
}

// TakeItem removes qty of item from p's inventory, emptying stacks as it
// goes and dropping any that reach zero. It is atomic: if p is not carrying
// enough, nothing is removed and the refusal names the shortage. A unique
// def gives up qty instances, unworn ones first. Whatever leaves the bag
// entirely is unworn (PruneEquipped).
func TakeItem(p *store.Player, item string, qty int) error {
	_, err := TakeStacks(p, item, qty)
	return err
}

// TakeStacks is TakeItem returning what left: the instances whole, or one
// {item, qty} for a stackable.
func TakeStacks(p *store.Player, item string, qty int) ([]store.Stack, error) {
	return TakeStacksPick(p, item, qty, PickLow)
}

// TakeStacksPick is TakeStacks choosing which grades of a stackable go
// (Phase 33): PickLow takes the lowest grades first, PickHigh the highest,
// a grade 1–5 only that grade. What left comes back one stack per grade.
func TakeStacksPick(p *store.Player, item string, qty int, pick Pick) ([]store.Stack, error) {
	if qty < 1 || qty > MaxQty {
		return nil, refuse(ReasonBadQty)
	}
	if CountPick(p, item, pick) < qty {
		return nil, refuse(ReasonNotOwned)
	}

	var taken []store.Stack
	out := make([]store.Stack, 0, len(p.Inventory))
	left := qty
	// Instances: unworn first, then worn, in bag order.
	take := map[int64]bool{}
	for pass := 0; pass < 2 && left > 0; pass++ {
		for _, s := range p.Inventory {
			if left > 0 && s.Item == item && s.UID != 0 && !take[s.UID] && (pass == 1 || wornIn(p, s.UID) == "") {
				take[s.UID] = true
				left--
			}
		}
	}
	// Stackables: the stacks pick allows, in pick's grade order (bag order
	// within a grade).
	want := map[int]int{} // bag index -> units taken from it
	for _, i := range pickOrder(p.Inventory, item, pick) {
		if left <= 0 {
			break
		}
		n := min(p.Inventory[i].Qty, left)
		want[i] = n
		left -= n
	}
	for i, s := range p.Inventory {
		if s.UID != 0 && take[s.UID] {
			taken = append(taken, s)
			continue
		}
		if n := want[i]; n > 0 {
			s.Qty -= n
			taken = append(taken, store.Stack{Item: item, Qty: n, Grade: gradeKey(s.Grade)})
		}
		if s.Qty > 0 {
			out = append(out, s)
		}
	}
	p.Inventory = out
	PruneEquipped(p)
	return mergeTaken(taken), nil
}

// Pick says which grades a take uses (Phase 33): PickLow (the default, 0)
// spends the lowest grade first and keeps the good stuff, PickHigh the
// highest first, 1–5 that grade only.
type Pick int

const (
	PickLow  Pick = 0
	PickHigh Pick = -1
)

// ParsePick reads the wire's pick: "high" or a grade 1–5; anything else
// (the empty string, "low") is PickLow.
func ParsePick(s string, grade int) Pick {
	if grade >= 1 && grade <= defs.MaxGrade {
		return Pick(grade)
	}
	if s == "high" {
		return PickHigh
	}
	return PickLow
}

// gradeKey is a stack's grade as compared: 0 and 1 are both grade 1,
// written 0.
func gradeKey(g int) int {
	if g <= 1 {
		return 0
	}
	return min(g, defs.MaxGrade)
}

// GradeOf is a stack's grade 1–5 (a stack of an ungraded item reads 1).
func GradeOf(st store.Stack) int { return max(1, min(st.Grade, defs.MaxGrade)) }

// NormGrade is grade as stored for def: 0 for an ungraded item or grade 1,
// else the grade clamped to MaxGrade.
func NormGrade(def defs.Item, grade int) int {
	if !def.Graded() {
		return 0
	}
	return gradeKey(grade)
}

// pickAllows reports whether pick takes from a stack of grade g.
func pickAllows(pick Pick, g int) bool {
	return pick <= 0 || gradeKey(int(pick)) == gradeKey(g)
}

// pickOrder is the bag indices of item's stackable stacks pick takes from,
// in the order it takes them.
func pickOrder(stacks []store.Stack, item string, pick Pick) []int {
	var idx []int
	for i, s := range stacks {
		if s.Item == item && s.UID == 0 && pickAllows(pick, s.Grade) {
			idx = append(idx, i)
		}
	}
	slices.SortStableFunc(idx, func(a, b int) int {
		ga, gb := GradeOf(stacks[a]), GradeOf(stacks[b])
		if pick == PickHigh {
			return gb - ga
		}
		return ga - gb
	})
	return idx
}

// CountPick is how many of item pick may take: every unit for PickLow and
// PickHigh (and every instance), only that grade's stacks for a grade.
func CountPick(p *store.Player, item string, pick Pick) int {
	if pick <= 0 {
		return CountItem(p, item)
	}
	n := 0
	for _, s := range p.Inventory {
		if s.Item == item && (s.UID != 0 || pickAllows(pick, s.Grade)) {
			n += s.Qty
		}
	}
	return n
}

// mergeTaken folds the stackable parts of a take into one stack.
func mergeTaken(taken []store.Stack) []store.Stack {
	var out []store.Stack
	for _, st := range taken {
		if st.UID == 0 && len(out) > 0 && out[len(out)-1].UID == 0 && out[len(out)-1].Item == st.Item && gradeKey(out[len(out)-1].Grade) == gradeKey(st.Grade) {
			out[len(out)-1].Qty += st.Qty
			continue
		}
		out = append(out, st)
	}
	return out
}

// TakeUID removes the instance uid from p and returns it (not_owned when
// it is not carried). It is unworn.
func TakeUID(p *store.Player, uid int64) (store.Stack, error) {
	i := indexUID(p.Inventory, uid)
	if i < 0 {
		return store.Stack{}, refuse(ReasonNotOwned)
	}
	st := p.Inventory[i]
	p.Inventory = slices.Delete(slices.Clone(p.Inventory), i, i+1)
	PruneEquipped(p)
	return st, nil
}

// AddItem grants qty of item to p's inventory unconditionally (no credits,
// no NPC/stock check) — e.g. start_items on a new player row. It still
// enforces InvSlots/StackMax atomically: on failure p is unchanged. A
// unique def lands as qty NEW instances at BaseQuality, no maker, no skin.
func AddItem(p *store.Player, item string, qty int, reg *defs.Registry) error {
	return Grant(p, reg, defs.ItemQty{Item: item, Qty: qty}, "", BaseQuality)
}

// Grant is AddItem for a new grant with a look, a maker and a quality
// (Phase 29: a craft, a skinned shop row or loot entry). maker and quality
// only mean something for a unique def.
func Grant(p *store.Player, reg *defs.Registry, iq defs.ItemQty, maker string, quality int) error {
	if iq.Qty < 1 || iq.Qty > MaxQty {
		return refuse(ReasonBadQty)
	}
	def, ok := reg.Items[iq.Item]
	if !ok {
		return refuse(ReasonUnknownItem)
	}
	inv, err := grant(p.Inventory, reg, def, iq, maker, quality)
	if err != nil {
		return err
	}
	p.Inventory = inv
	return nil
}

// grant builds the bag with iq added (new instances for a unique def).
func grant(stacks []store.Stack, reg *defs.Registry, def defs.Item, iq defs.ItemQty, maker string, quality int) ([]store.Stack, error) {
	if !def.Unique {
		return applyStackG(stacks, iq.Item, NormGrade(def, iq.Grade), iq.Qty, def.StackMax, reg.InvSlots)
	}
	// Room first: no uid is spent on a refusal.
	if len(stacks)+iq.Qty > reg.InvSlots {
		return nil, refuse(ReasonNoSpace)
	}
	out := stacks
	for range iq.Qty {
		st, err := NewInstance(reg, iq.Item, iq.Skin, maker, quality)
		if err != nil {
			return nil, err
		}
		if out, err = applyInstance(out, st, reg); err != nil {
			return nil, err
		}
	}
	return out, nil
}

// SlotUnder is the undersuit's slot; StandardUndersuit is the issued one.
const (
	SlotUnder         = "under"
	StandardUndersuit = "undersuit.standard"
)

// IssueUndersuit gives a character that carries no undersuit the standard
// one, worn (GDD "Undersuits"). It runs at creation and at every join: it is
// worth nothing and nothing takes it, so a second one gains nobody anything.
// A full bag gets none, and the next join tries again.
func IssueUndersuit(p *store.Player, reg *defs.Registry) {
	if _, ok := reg.Items[StandardUndersuit]; !ok {
		return
	}
	for _, st := range p.Inventory {
		if reg.Items[st.Item].Slot == SlotUnder {
			return
		}
	}
	if AddItem(p, StandardUndersuit, 1, reg) == nil {
		_ = Equip(p, SlotUnder, StandardUndersuit, reg) // it was just granted
	}
}

// AddStack puts st into p's bag WHOLE — an instance keeps its uid,
// quality, maker and skin (a pick-up, a chest take, a buyback). Atomic.
func AddStack(p *store.Player, st store.Stack, reg *defs.Registry) error {
	inv, err := applyAny(p.Inventory, st, reg)
	if err != nil {
		return err
	}
	p.Inventory = inv
	return nil
}

// Fits reports whether qty of item would land in stacks (new instances
// for a unique def), without spending a uid.
func Fits(stacks []store.Stack, item string, qty int, reg *defs.Registry) error {
	return FitsGrade(stacks, item, 0, qty, reg)
}

// FitsGrade is Fits for a stackable of one grade (Phase 33).
func FitsGrade(stacks []store.Stack, item string, grade, qty int, reg *defs.Registry) error {
	def, ok := reg.Items[item]
	if !ok {
		return refuse(ReasonUnknownItem)
	}
	if !def.Unique {
		_, err := applyStackG(stacks, item, NormGrade(def, grade), qty, def.StackMax, reg.InvSlots)
		return err
	}
	if len(stacks)+qty > reg.InvSlots {
		return refuse(ReasonNoSpace)
	}
	return nil
}

// Transfer moves items from one bag to another whole (a chest put or
// take, Phase 29): the instance uid when uid != 0, else qty of item —
// instances of a unique def one by one. A failed add puts everything back;
// a refusal never leaves one side moved.
func Transfer(from, to *store.Player, item string, uid int64, qty int, reg *defs.Registry) error {
	return TransferPick(from, to, item, uid, qty, PickLow, reg)
}

// TransferPick is Transfer taking the grades pick names (Phase 33): each
// grade lands as its own stack.
func TransferPick(from, to *store.Player, item string, uid int64, qty int, pick Pick, reg *defs.Registry) error {
	var moved []store.Stack
	if uid != 0 {
		st, err := TakeUID(from, uid)
		if err != nil {
			return err
		}
		moved = []store.Stack{st}
	} else {
		if CountPick(from, item, pick) < qty {
			return refuse(ReasonNotOwned)
		}
		var err error
		if moved, err = TakeStacksPick(from, item, qty, pick); err != nil {
			return err
		}
	}
	inv := to.Inventory
	for _, st := range moved {
		var err error
		if inv, err = applyAny(inv, st, reg); err != nil {
			for _, back := range moved {
				_ = AddStack(from, back, reg)
			}
			return err
		}
	}
	to.Inventory = inv
	return nil
}
