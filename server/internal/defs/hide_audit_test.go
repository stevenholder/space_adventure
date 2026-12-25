package defs

import (
	"math"
	"slices"
	"strings"
	"testing"
)

// Loop defaults (2026-12-20), item 3: hide is a normal wildlife drop.
// Every beast herd (every herd but the mech drones)
// drops hide, a big beast more per kill than a small one, and two clears of
// the starter herd (herd.blobs.east, the "Pest control" cull) give the hide
// the first crafted armor piece needs (scout gloves: 6, through leather,
// strap and weave) with 99 % odds. The recipe stays; the drops carry it.
func TestHideIsAWildlifeDrop(t *testing.T) {
	reg, err := Load()
	if err != nil {
		t.Fatal(err)
	}
	type hideRoll struct {
		qty    int
		chance float64
	}
	hideOf := func(table string) (h hideRoll) {
		for _, e := range reg.Loot[table] {
			if e.Item == "mat.hide" {
				h.qty += e.Qty
				h.chance = e.Chance
			}
		}
		return h
	}
	perKill := func(def string) float64 { h := hideOf(reg.NPCs[def].Loot); return float64(h.qty) * h.chance }

	// The hide the first crafted armor piece takes, from the recipes.
	byOut := map[string]Recipe{}
	for _, r := range reg.Recipes {
		if _, dup := byOut[r.Output.Item+r.Output.Vehicle]; !dup || r.ID < byOut[r.Output.Item+r.Output.Vehicle].ID {
			byOut[r.Output.Item+r.Output.Vehicle] = r
		}
	}
	var hide func(item string, qty int) int
	hide = func(item string, qty int) int {
		if item == "mat.hide" {
			return qty
		}
		r, ok := byOut[item]
		if !ok || refineryRaws[item] {
			return 0
		}
		runs := (qty + r.Output.Qty - 1) / r.Output.Qty
		n := 0
		for _, in := range r.Inputs {
			n += hide(in.Item, in.Qty*runs)
		}
		return n
	}
	need := hide("armor.gloves.scout", 1)
	if need != 6 {
		t.Errorf("scout gloves take %d hide, the audit assumes 6", need)
	}

	world, err := LoadWorld(testDir) // herds of every size; Haven has the starter one
	if err != nil {
		t.Fatal(err)
	}
	var small, big []float64
	for _, h := range slices.Concat(reg.Herds, world.Herds) {
		if strings.HasPrefix(h.Def, "mob.mech.") {
			continue // a machine has no hide
		}
		pk := perKill(h.Def)
		if pk <= 0 {
			t.Errorf("herd %s (%s, loot %s) drops no hide", h.ID, h.Def, reg.NPCs[h.Def].Loot)
		}
		if reg.NPCs[h.Def].MaxHealth >= 80 {
			big = append(big, pk)
		} else {
			small = append(small, pk)
		}
	}
	if len(small) == 0 || len(big) == 0 {
		t.Fatalf("fixture: %d small and %d big beast herds", len(small), len(big))
	}
	if lo, hi := slices.Min(big), slices.Max(small); lo < 2*hi {
		t.Errorf("a big beast drops %.2f hide per kill, under twice a small one's %.2f", lo, hi)
	}

	// Two clears of the starter herd: n kills, each a Bernoulli(chance) of
	// qty hide. P(at least `need` hide) must be ≥ 0.99.
	var starter Herd
	for _, h := range reg.Herds {
		if h.ID == "herd.blobs.east" {
			starter = h
		}
	}
	roll := hideOf(reg.NPCs[starter.Def].Loot)
	if starter.ID == "" || roll.qty == 0 {
		t.Fatalf("starter herd %q drops %+v hide", starter.ID, roll)
	}
	kills := 2 * starter.Count
	atLeast := (need + roll.qty - 1) / roll.qty // successes needed
	p := 0.0
	for k := atLeast; k <= kills; k++ {
		p += binom(kills, k) * math.Pow(roll.chance, float64(k)) * math.Pow(1-roll.chance, float64(kills-k))
	}
	if p < 0.99 {
		t.Errorf("two clears of %s (%d kills, %d hide at %.2f) reach %d hide with p = %.3f, want ≥ 0.99", starter.ID, kills, roll.qty, roll.chance, need, p)
	}
	t.Logf("first armor: %d hide; starter clear expects %.1f; two clears reach it with p = %.4f", need, float64(starter.Count)*float64(roll.qty)*roll.chance, p)
}

func binom(n, k int) float64 {
	r := 1.0
	for i := 1; i <= k; i++ {
		r = r * float64(n-k+i) / float64(i)
	}
	return r
}
