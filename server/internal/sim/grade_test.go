package sim

// Phase 33 grades (GDD "Grade and quality"; ROADMAP C238, C242): stacks of
// one material in different grades never merge, takes pick their grades,
// the output grade is the floor of the input-weighted mean and the final
// quality the rescaled skill term plus 6 x the mean grade.

import (
	"encoding/json"
	"testing"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/store"
)

func gradeReg() *defs.Registry {
	return &defs.Registry{InvSlots: 6, Items: map[string]defs.Item{
		"mat.ore":   {ID: "mat.ore", Kind: "material", Tier: "raw", StackMax: 50},
		"mat.bar":   {ID: "mat.bar", Kind: "material", Tier: "refined", StackMax: 50},
		"ammo.cell": {ID: "ammo.cell", Kind: "ammo", StackMax: 300},
		"gun":       {ID: "gun", Kind: "weapon", Unique: true, StackMax: 1},
	}}
}

func TestGradeStacksNeverMerge(t *testing.T) {
	reg := gradeReg()
	p := &store.Player{}
	for _, iq := range []defs.ItemQty{{Item: "mat.ore", Qty: 5}, {Item: "mat.ore", Qty: 3, Grade: 3}, {Item: "mat.ore", Qty: 2, Grade: 1}, {Item: "mat.ore", Qty: 4, Grade: 3}} {
		if err := Grant(p, reg, iq, "", BaseQuality); err != nil {
			t.Fatal(err)
		}
	}
	if len(p.Inventory) != 2 || p.Inventory[0].Qty != 7 || GradeOf(p.Inventory[0]) != 1 || p.Inventory[1].Qty != 7 || p.Inventory[1].Grade != 3 {
		t.Fatalf("bag = %+v, want grade 1 x7 and grade 3 x7 as two stacks", p.Inventory)
	}
	if CountItem(p, "mat.ore") != 14 || CountPick(p, "mat.ore", Pick(3)) != 7 || CountPick(p, "mat.ore", Pick(2)) != 0 {
		t.Fatalf("counts: all %d, g3 %d, g2 %d", CountItem(p, "mat.ore"), CountPick(p, "mat.ore", 3), CountPick(p, "mat.ore", 2))
	}
	// An ungraded item ignores a grade; grade 1 is written as absent.
	if err := Grant(p, reg, defs.ItemQty{Item: "ammo.cell", Qty: 10, Grade: 4}, "", BaseQuality); err != nil || p.Inventory[2].Grade != 0 {
		t.Fatalf("ammo grade %+v %v", p.Inventory[2], err)
	}
	raw, _ := json.Marshal(p.Inventory)
	if string(raw) != `[{"item":"mat.ore","qty":7},{"item":"mat.ore","qty":7,"grade":3},{"item":"ammo.cell","qty":10}]` {
		t.Fatalf("wire = %s", raw)
	}
	// A bag one slot short of a new grade refuses it, all or nothing.
	full := &store.Player{Inventory: []store.Stack{{Item: "mat.ore", Qty: 1}}}
	small := *reg
	small.InvSlots = 1
	if err := Grant(full, &small, defs.ItemQty{Item: "mat.ore", Qty: 1, Grade: 2}, "", BaseQuality); err == nil {
		t.Fatal("a second grade fit a one-slot bag")
	}
}

func TestGradePickOrder(t *testing.T) {
	reg := gradeReg()
	mk := func() *store.Player {
		return &store.Player{Inventory: []store.Stack{{Item: "mat.ore", Qty: 3, Grade: 4}, {Item: "mat.ore", Qty: 3}, {Item: "mat.ore", Qty: 3, Grade: 2}}}
	}
	p := mk()
	got, err := TakeStacksPick(p, "mat.ore", 4, PickLow)
	if err != nil || len(got) != 2 || GradeOf(got[0]) != 1 || got[0].Qty != 3 || got[1].Grade != 2 || got[1].Qty != 1 {
		t.Fatalf("low first took %+v (%v)", got, err)
	}
	p = mk()
	got, _ = TakeStacksPick(p, "mat.ore", 4, PickHigh)
	if len(got) != 2 || got[0].Grade != 4 || got[0].Qty != 3 || got[1].Grade != 2 || got[1].Qty != 1 {
		t.Fatalf("high first took %+v", got)
	}
	p = mk()
	if _, err := TakeStacksPick(p, "mat.ore", 4, Pick(2)); err == nil {
		t.Fatal("took 4 of grade 2 from 3")
	}
	if got, _ := TakeStacksPick(p, "mat.ore", 2, Pick(2)); len(got) != 1 || got[0].Grade != 2 || CountPick(p, "mat.ore", 2) != 1 {
		t.Fatalf("exact grade took %+v, left %v", got, p.Inventory)
	}
	// A transfer keeps each grade its own stack on the other side.
	from, to := mk(), &store.Player{}
	if err := TransferPick(from, to, "mat.ore", 0, 9, PickLow, reg); err != nil || len(to.Inventory) != 3 || len(from.Inventory) != 0 {
		t.Fatalf("transfer: %v to=%+v from=%+v", err, to.Inventory, from.Inventory)
	}
}

func TestOutputGradeAndQuality(t *testing.T) {
	reg := gradeReg()
	// Floor of the input-weighted mean: 2x g1 + 1x g4 = 6/3 = 2.0 -> 2;
	// 1x g2 + 1x g3 = 2.5 -> 2; an ungraded input does not count.
	for _, c := range []struct {
		in   []store.Stack
		want int
	}{
		{[]store.Stack{{Item: "mat.ore", Qty: 2}, {Item: "mat.bar", Qty: 1, Grade: 4}}, 2},
		{[]store.Stack{{Item: "mat.ore", Qty: 1, Grade: 2}, {Item: "mat.bar", Qty: 1, Grade: 3}}, 2},
		{[]store.Stack{{Item: "mat.ore", Qty: 1, Grade: 5}, {Item: "ammo.cell", Qty: 30}}, 5},
		{[]store.Stack{{Item: "ammo.cell", Qty: 30}}, 1},
	} {
		if g := OutputGrade(reg, c.in); g != c.want {
			t.Errorf("OutputGrade(%+v) = %d, want %d", c.in, g, c.want)
		}
	}
	// quality = clamp(10..70 skill term + 6 x mean grade, 1, 100).
	for _, c := range []struct {
		level int
		mean  float64
		want  int
	}{{1, 1, 16}, {1, 2, 22}, {1, 5, 40}, {50, 3, 58}, {99, 5, 100}, {99, 1, 76}, {1, 0, 16}} {
		if q := GradedQuality(c.level, c.mean); q != c.want {
			t.Errorf("GradedQuality(%d, %v) = %d, want %d", c.level, c.mean, q, c.want)
		}
	}
	// Deterministic and monotone in both.
	for l := 1; l < 99; l++ {
		if GradedQuality(l+1, 2) < GradedQuality(l, 2) || GradedQuality(l, 3) <= GradedQuality(l, 2) {
			t.Fatalf("not monotone at level %d", l)
		}
	}
}

// A craft unit spends the pick's grades and a failed take leaves the bag
// exactly as it was.
func TestTakeUnitPickAllOrNone(t *testing.T) {
	reg := gradeReg()
	r := defs.Recipe{ID: "r", Inputs: []defs.ItemQty{{Item: "mat.ore", Qty: 2}, {Item: "mat.bar", Qty: 2}}, Output: defs.ItemQty{Item: "gun", Qty: 1}}
	p := &store.Player{Inventory: []store.Stack{{Item: "mat.ore", Qty: 1}, {Item: "mat.ore", Qty: 1, Grade: 5}, {Item: "mat.bar", Qty: 1}}}
	before := append([]store.Stack{}, p.Inventory...)
	if _, err := TakeUnitPick(p, r, PickHigh); err == nil {
		t.Fatal("took a unit with one bar")
	}
	if len(p.Inventory) != len(before) {
		t.Fatalf("a refused take changed the bag: %+v", p.Inventory)
	}
	p.Inventory = append(p.Inventory, store.Stack{Item: "mat.bar", Qty: 1, Grade: 3})
	taken, err := TakeUnitPick(p, r, PickHigh)
	if err != nil || len(p.Inventory) != 0 {
		t.Fatalf("take: %v left %+v", err, p.Inventory)
	}
	if m := MeanGrade(reg, taken); m != 2.5 { // (1+5+1+3)/4
		t.Fatalf("mean grade %v, want 2.5", m)
	}
	ReturnStacks(p, taken, reg)
	if CountPick(p, "mat.ore", 5) != 1 || CountPick(p, "mat.bar", 3) != 1 || CountItem(p, "mat.ore") != 2 {
		t.Fatalf("returned %+v", p.Inventory)
	}
}
