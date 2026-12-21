package sim

import (
	"math"
	"math/rand"
	"testing"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/store"
)

// Phase 29 (GDD "Item instances"), against the shipped registry: weapons,
// armor and tools are unique there.
func realReg(t *testing.T) *defs.Registry {
	t.Helper()
	reg, err := defs.Load()
	if err != nil {
		t.Fatal(err)
	}
	return reg
}

func instances(p *store.Player, item string) []store.Stack {
	var out []store.Stack
	for _, st := range p.Inventory {
		if st.Item == item && st.UID != 0 {
			out = append(out, st)
		}
	}
	return out
}

func TestQualityCurve(t *testing.T) {
	if QualityMult(50) != 1 || QualityMult(0) != 1 {
		t.Fatalf("f(50)=%v f(0)=%v, want 1", QualityMult(50), QualityMult(0))
	}
	if math.Abs(QualityMult(100)-1.15) > 1e-12 || math.Abs(QualityMult(1)-0.853) > 1e-12 {
		t.Fatalf("ends: f(1)=%v f(100)=%v, want 0.853 and 1.15", QualityMult(1), QualityMult(100))
	}
	for q := 2; q <= 100; q++ {
		if QualityMult(q) <= QualityMult(q-1) {
			t.Fatalf("curve not rising at %d", q)
		}
	}
	if ScaleByQuality(25, 50) != 25 || ScaleByQuality(25, 100) != 29 || ScaleByQuality(25, 1) != 21 || ScaleByQuality(1, 1) != 1 {
		t.Fatalf("scale: %d %d %d", ScaleByQuality(25, 50), ScaleByQuality(25, 100), ScaleByQuality(25, 1))
	}
	if CraftQuality(1) != 25 || CraftQuality(99) != 100 || CraftQuality(0) != 25 || CraftQuality(200) != 100 {
		t.Fatalf("craft quality ends: %d %d", CraftQuality(1), CraftQuality(99))
	}
	for l := 2; l <= 99; l++ {
		if CraftQuality(l) < CraftQuality(l-1) {
			t.Fatalf("craft quality falls at level %d", l)
		}
	}
	if CraftQuality(20) <= CraftQuality(1) {
		t.Fatal("craft quality does not rise with skill")
	}
	for q, want := range map[int]string{1: "Crude", 20: "Crude", 21: "Standard", 40: "Standard", 50: "Fine", 61: "Superior", 81: "Masterwork", 100: "Masterwork"} {
		if QualityTier(q) != want {
			t.Errorf("tier(%d) = %s, want %s", q, QualityTier(q), want)
		}
	}
}

func TestUIDsUnique(t *testing.T) {
	reg := realReg(t)
	seen := map[int64]bool{}
	for range 2000 {
		st, err := NewInstance(reg, "weapon.pulse", "", "", BaseQuality)
		if err != nil {
			t.Fatal(err)
		}
		if st.UID == 0 || seen[st.UID] {
			t.Fatalf("uid %d repeated or zero", st.UID)
		}
		if st.UID > 0 {
			t.Fatalf("process-local uid %d: must be negative, never a sequence value", st.UID)
		}
		seen[st.UID] = true
	}
	// A registry pointed at a source uses it; a source that fails refuses.
	reg.NewUID = func() int64 { return 0 }
	p := &store.Player{}
	if err := AddItem(p, "weapon.pulse", 1, reg); reason(err) != ReasonNoUID || len(p.Inventory) != 0 {
		t.Fatalf("failed source: %v %v", err, p.Inventory)
	}
}

// C221 (unit): two rifles in one bag, each its own instance.
func TestTwoRiflesOneBag(t *testing.T) {
	reg := realReg(t)
	p := &store.Player{Equipped: map[string]store.Stack{}}
	if err := AddItem(p, "weapon.pulse", 2, reg); err != nil {
		t.Fatal(err)
	}
	if err := AddItem(p, "ammo.cell", 30, reg); err != nil {
		t.Fatal(err)
	}
	if err := AddItem(p, "ammo.cell", 30, reg); err != nil {
		t.Fatal(err)
	}
	rs := instances(p, "weapon.pulse")
	if len(rs) != 2 || rs[0].UID == rs[1].UID || len(p.Inventory) != 3 || CountItem(p, "ammo.cell") != 60 {
		t.Fatalf("bag: %+v", p.Inventory)
	}
	for _, r := range rs {
		if r.Quality != BaseQuality || r.Maker != "" || r.Dur != r.DurMax || r.DurMax != defs.DefaultDurMax || r.Qty != 1 {
			t.Fatalf("vendor instance: %+v", r)
		}
	}
	if err := EquipUID(p, "primary", "", rs[1].UID, reg); err != nil || p.Equipped["primary"] != rs[1] {
		t.Fatalf("equip by uid: %v %+v", err, p.Equipped)
	}
	// By id with the slot already holding one: it stays.
	if err := Equip(p, "primary", "weapon.pulse", reg); err != nil || p.Equipped["primary"].UID != rs[1].UID {
		t.Fatalf("equip by id kept the worn one? %+v", p.Equipped)
	}
	// Selling by id sells the unworn one; the worn one refuses by uid.
	shop := defs.NPC{Kind: "shop"}
	if _, _, err := Sell(p, shop, "", rs[1].UID, 1, reg, 0); reason(err) != ReasonEquipped {
		t.Fatalf("sell worn: %v", err)
	}
	_, sold, err := Sell(p, shop, "weapon.pulse", 0, 1, reg, 0)
	if err != nil || len(sold) != 1 || sold[0].Stack != rs[0] {
		t.Fatalf("sell by id: %v %+v", err, sold)
	}
	// A vehicle is one per bag.
	if err := AddItem(p, "vehicle.rover", 1, reg); err != nil {
		t.Fatal(err)
	}
	if err := AddItem(p, "vehicle.rover", 1, reg); reason(err) != ReasonNoSpace {
		t.Fatalf("second rover: %v", err)
	}
}

// C222 (unit): one instance through drop → pick up → chest → sell →
// buyback keeps uid, quality, maker and skin.
func TestInstanceMovesWhole(t *testing.T) {
	reg := realReg(t)
	p := &store.Player{Name: "Kade", Credits: 0, Equipped: map[string]store.Stack{}}
	r := defs.Recipe{ID: "recipe.weapon.pulse.dune", Output: defs.ItemQty{Item: "weapon.pulse", Qty: 1, Skin: "dune"}}
	if _, err := LandUnitBy(p, r, 1, reg, p.Name, CraftQuality(40)); err != nil {
		t.Fatal(err)
	}
	orig := p.Inventory[0]
	if orig.Maker != "Kade" || orig.Skin != "dune" || orig.Quality != CraftQuality(40) || len(p.Inventory) != 1 {
		t.Fatalf("crafted: %+v (bonus must not make a second rifle)", p.Inventory)
	}
	if err := EquipUID(p, "primary", "", orig.UID, reg); err != nil {
		t.Fatal(err)
	}

	// Drop: off the bag and the slot, onto the ground whole.
	w := NewWorld()
	next := uint32(100)
	nextID := func() uint32 { next++; return next }
	st, err := TakeUID(p, orig.UID)
	if err != nil || st != orig || len(p.Inventory) != 0 || p.Equipped["primary"].Item != "" {
		t.Fatalf("take: %v %+v %+v", err, p.Inventory, p.Equipped)
	}
	id := DropInstance(w, st, [3]float64{0, 150, 0}, nextID, StepCtx{World: w})
	e := w.Ents[id]
	if TryPickup(w, e, [3]float64{0, 150, 0}, p, reg) {
		t.Fatal("picked up a held drop")
	}
	for range DropHoldTicks {
		StepLoot(e, 0, StepCtx{World: w})
	}
	if !TryPickup(w, e, [3]float64{0, 150, 0}, p, reg) || len(p.Inventory) != 1 || p.Inventory[0] != orig {
		t.Fatalf("pick up: %+v", p.Inventory)
	}

	// Chest in and out.
	chest := &store.Player{}
	if err := Transfer(p, chest, "", orig.UID, 1, reg); err != nil || len(chest.Inventory) != 1 || chest.Inventory[0] != orig || len(p.Inventory) != 0 {
		t.Fatalf("chest put: %v %+v", err, chest.Inventory)
	}
	if err := Transfer(chest, p, "weapon.pulse", 0, 1, reg); err != nil || p.Inventory[0] != orig || len(chest.Inventory) != 0 {
		t.Fatalf("chest take by id: %v %+v", err, p.Inventory)
	}

	// Sell at the skin's value, buy the same instance back.
	paid, sold, err := Sell(p, defs.NPC{Kind: "shop"}, "", orig.UID, 1, reg, 0)
	if err != nil || len(sold) != 1 || sold[0].Stack != orig || paid != 70 {
		t.Fatalf("sell: %v paid %d %+v (dune value 140 × 0.5)", err, paid, sold)
	}
	if err := AddStack(p, sold[0].Stack, reg); err != nil || p.Inventory[0] != orig {
		t.Fatalf("buyback: %v %+v", err, p.Inventory)
	}
}

// Quality reaches the numbers: a worn instance's damage and armor scale.
func TestQualityScalesStats(t *testing.T) {
	reg := realReg(t)
	p := &store.Player{Equipped: map[string]store.Stack{}}
	gun, _ := NewInstance(reg, "weapon.pulse", "", "", 100)
	suit, _ := NewInstance(reg, "armor.suit.bulwark", "", "", 1)
	p.Inventory = []store.Stack{gun, suit}
	if EquipUID(p, "primary", "", gun.UID, reg) != nil || EquipUID(p, "chest", "", suit.UID, reg) != nil {
		t.Fatal("equip")
	}
	wp, ok := WeaponWith(reg, p)
	base := reg.Items["weapon.pulse"].Weapon.Damage
	if !ok || wp.Damage != ScaleByQuality(base, 100) || wp.Damage <= base {
		t.Fatalf("damage %d at q100, base %d", wp.Damage, base)
	}
	// Phase 30: class scales by the quality curve (q1 ≈ 0.853 of the def's).
	if c := ProtectionOf(reg, p.Equipped)[ZoneTorso].Class; math.Abs(c-reg.Items["armor.suit.bulwark"].Armor.Class*QualityMult(1)) > 1e-9 || c >= reg.Items["armor.suit.bulwark"].Armor.Class {
		t.Fatalf("torso class %v at q1", c)
	}
	if gun.DurMax != ScaleByQuality(defs.DefaultDurMax, 100) || suit.DurMax >= defs.DefaultDurMax {
		t.Fatalf("dur_max %d / %d", gun.DurMax, suit.DurMax)
	}
}

// C223 (unit): an old save — stacks of unique items, skin item ids, an
// item-id worn map — migrates on load, and a second pass changes nothing.
func TestNormalizeOldSave(t *testing.T) {
	reg := realReg(t)
	p := &store.Player{
		Inventory: []store.Stack{
			{Item: "weapon.pulse.dune", Qty: 1},
			{Item: "weapon.smg", Qty: 2},
			{Item: "ammo.cell", Qty: 90},
			{Item: "tool.drill", Qty: 1},
		},
		Equipped: map[string]store.Stack{
			"primary": {Item: "weapon.pulse.dune", Qty: 1},
			"tool":    {Item: "tool.drill", Qty: 1},
			"head":    {Item: "armor.helmet.scout", Qty: 1}, // worn, not carried: unworn
		},
	}
	if err := Normalize(p, reg); err != nil {
		t.Fatal(err)
	}
	if len(p.Inventory) != 5 {
		t.Fatalf("bag after: %+v", p.Inventory)
	}
	dune := p.Inventory[0]
	if dune.Item != "weapon.pulse" || dune.Skin != "dune" || dune.UID == 0 || dune.Quality != BaseQuality {
		t.Fatalf("skin item: %+v", dune)
	}
	if smgs := instances(p, "weapon.smg"); len(smgs) != 2 || smgs[0].UID == smgs[1].UID {
		t.Fatalf("a stack of 2 smgs: %+v", smgs)
	}
	if CountItem(p, "ammo.cell") != 90 || p.Inventory[3].UID != 0 {
		t.Fatalf("ammo stays a stack: %+v", p.Inventory)
	}
	if p.Equipped["primary"] != dune || p.Equipped["tool"].UID == 0 || p.Equipped["tool"].Item != "tool.drill" {
		t.Fatalf("worn: %+v", p.Equipped)
	}
	if _, ok := p.Equipped["head"]; ok {
		t.Fatal("a worn item the bag lacks must come off")
	}
	before := store.Player{Inventory: append([]store.Stack{}, p.Inventory...), Equipped: map[string]store.Stack{}}
	for k, v := range p.Equipped {
		before.Equipped[k] = v
	}
	if err := Normalize(p, reg); err != nil {
		t.Fatal(err)
	}
	for i := range p.Inventory {
		if p.Inventory[i] != before.Inventory[i] {
			t.Fatalf("second pass changed %+v", p.Inventory[i])
		}
	}
	for k, v := range before.Equipped {
		if p.Equipped[k] != v {
			t.Fatalf("second pass changed slot %s", k)
		}
	}
}

// A loot table's unique drop is minted at pick-up, quality 50, no maker.
func TestLootTableInstance(t *testing.T) {
	reg := realReg(t)
	reg.Loot = map[string][]defs.LootEntry{"t": {{Item: "weapon.smg", Qty: 1, Chance: 1, Skin: "frost"}}}
	w := NewWorld()
	next := uint32(1)
	DropLoot(w, reg, "t", [3]float64{0, 150, 0}, func() uint32 { next++; return next }, rand.New(rand.NewSource(1)), StepCtx{World: w}, 0)
	p := &store.Player{}
	if !CanFit(p, reg, "t") {
		t.Fatal("room")
	}
	for _, e := range w.Ents {
		if !TryPickup(w, e, [3]float64{0, 150, 0}, p, reg) {
			t.Fatal("pick up")
		}
	}
	if len(p.Inventory) != 1 || p.Inventory[0].UID == 0 || p.Inventory[0].Skin != "frost" || p.Inventory[0].Quality != BaseQuality || p.Inventory[0].Maker != "" {
		t.Fatalf("loot instance: %+v", p.Inventory)
	}
}
