package defs

import (
	"fmt"
	"maps"
	"slices"
	"testing"
)

// What the home worlds could make for the Frontier, what it takes and where that
// comes from (docs/visual/frontier/HOME-MANUFACTURING-OPUS.md, "First PR"). It
// counts and changes nothing: no factory stands yet, and none of it is a rule.

// base is the plain recipe for each thing: no skin, and a specialist's only where there is no other.
func base(reg *Registry) map[string]Recipe {
	out := map[string]Recipe{}
	for _, special := range []bool{false, true} {
		for _, id := range slices.Sorted(maps.Keys(reg.Recipes)) {
			r := reg.Recipes[id]
			k := r.Output.Item + r.Output.Vehicle
			if _, had := out[k]; !had && r.Output.Skin == "" && (r.Specialist != "") == special {
				out[k] = r
			}
		}
	}
	return out
}

// bill is an order worked out against a store: what was made, what is left over.
type bill struct {
	recipes map[string]Recipe
	stock   map[string]int // what there is, then what is left
	raw     map[string]int // what was taken of things nobody makes
	short   map[string]int // and what of them there was not
	seconds float64        // one after the other, no travel, no queue
}

// need takes qty of an item: from the store first, then from as many whole batches as it takes.
func (b *bill) need(t *testing.T, item string, qty int, on []string) {
	if slices.Contains(on, item) {
		t.Fatalf("%s is made of itself: %v", item, on)
	}
	have := min(b.stock[item], qty)
	b.stock[item] -= have
	r, made := b.recipes[item]
	if !made {
		b.raw[item] += have
		if qty > have {
			b.short[item] += qty - have
		}
		return
	}
	if qty -= have; qty == 0 {
		return
	}
	batches := (qty + r.Output.Qty - 1) / r.Output.Qty
	for _, in := range r.Inputs {
		b.need(t, in.Item, in.Qty*batches, append(on, item))
	}
	b.seconds += r.Seconds * float64(batches)
	b.stock[item] += batches*r.Output.Qty - qty
}

// order works out qty of item from what is in stock, or from as much raw as it takes with none.
func order(t *testing.T, reg *Registry, item string, qty int, stock map[string]int) *bill {
	b := &bill{recipes: base(reg), stock: maps.Clone(stock), raw: map[string]int{}, short: map[string]int{}}
	if b.stock == nil {
		b.stock = map[string]int{}
	}
	b.need(t, item, qty, nil)
	return b
}

func (b *bill) left() map[string]int {
	maps.DeleteFunc(b.stock, func(_ string, n int) bool { return n == 0 })
	return b.stock
}

func worth(reg *Registry, raw map[string]int) (n int) {
	for id, q := range raw {
		n += q * int(reg.Items[id].Value)
	}
	return n
}

// The cost sheet of the plan: raw value and work of one batch of each thing the
// faction's store sells or a dock makes, from nothing.
func TestHomeBatchCost(t *testing.T) {
	reg, err := Load()
	if err != nil {
		t.Fatal(err)
	}
	for _, c := range []struct {
		item         string
		yield, value int
		seconds      float64
		left         map[string]int
	}{
		{"ammo.cell", 30, 35, 6, map[string]int{"mat.powder": 1}},
		{"consumable.medkit", 2, 32, 15, map[string]int{"mat.polymer": 1}},
		{"throw.frag", 5, 51, 15, map[string]int{"mat.polymer": 1, "mat.powder": 1}},
		{"weapon.pulse", 1, 256, 147, nil},
		{"weapon.smg", 1, 256, 137, nil},
		{"weapon.dmr", 1, 601, 307, nil},
		{"armor.suit.bulwark", 1, 405, 261, nil},
		{"vehicle.rover", 1, 213, 133, nil},
		{"vehicle.heavy", 1, 324, 218, nil},
		{"ship.v1", 1, 931, 488, nil},
	} {
		r, ok := base(reg)[c.item]
		if !ok {
			t.Errorf("%s has no recipe", c.item)
			continue
		}
		b := order(t, reg, c.item, r.Output.Qty, nil)
		raw := b.short
		if got := worth(reg, raw); r.Output.Qty != c.yield || got != c.value || b.seconds != c.seconds {
			t.Errorf("%s: %d for %d raw in %g s, the plan has %d for %d in %g", c.item, r.Output.Qty, got, b.seconds, c.yield, c.value, c.seconds)
		}
		if c.left != nil && !maps.Equal(b.left(), c.left) {
			t.Errorf("%s leaves %v, the plan has %v", c.item, b.left(), c.left)
		}
		t.Logf("%-20s %3d  raw %4d  %4g s  left %v  needs %v", c.item, r.Output.Qty, worth(reg, raw), b.seconds, b.left(), raw)
	}
}

// Sixty cells: one sulfur, one carbon, six scrap, nine seconds, nothing over; and what
// other amounts leave for the next order.
func TestHomeSixtyCells(t *testing.T) {
	reg, err := Load()
	if err != nil {
		t.Fatal(err)
	}
	basket := map[string]int{"mat.sulfur": 1, "mat.carbon": 1, "mat.scrap": 6}
	b := order(t, reg, "ammo.cell", 60, basket)
	if len(b.short) > 0 || !maps.Equal(b.raw, basket) || b.seconds != 9 || worth(reg, b.raw) != 59 || len(b.left()) > 0 {
		t.Errorf("60 cells: took %v worth %d in %g s, short of %v, left %v", b.raw, worth(reg, b.raw), b.seconds, b.short, b.left())
	}
	basket["mat.scrap"] = 5
	if b = order(t, reg, "ammo.cell", 60, basket); !maps.Equal(b.short, map[string]int{"mat.scrap": 1}) {
		t.Errorf("one scrap too few: short of %v", b.short)
	}
	for _, c := range []struct{ want, over int }{{29, 1}, {30, 0}, {31, 29}, {60, 0}, {61, 29}} {
		b = order(t, reg, "ammo.cell", c.want, nil)
		if over := b.left()["ammo.cell"]; over != c.over {
			t.Errorf("%d cells leave %d, want %d", c.want, over, c.over)
		}
		// what is over is the next order's
		if next := order(t, reg, "ammo.cell", c.over, b.left()); next.seconds > 0 {
			t.Errorf("%d cells: the %d over had to be made again", c.want, c.over)
		}
	}
}

// Where each raw thing comes from on each home world: its nodes, its animals, and
// what the quartermaster in the capital sells for credits, so many a day.
func TestHomeSources(t *testing.T) {
	want := map[string]struct{ nodes, short []string }{ // short: neither dug nor hunted, of what 60 cells take
		"tidemark":   {[]string{"mat.ice", "mat.ore.copper", "mat.ore.iron", "mat.silica"}, []string{"mat.carbon", "mat.sulfur"}},
		"cinderbank": {[]string{"mat.carbon", "mat.ore.copper", "mat.ore.iron", "mat.sulfur"}, nil},
		"ilex":       {[]string{"mat.carbon", "mat.crystal", "mat.resin", "mat.silica"}, []string{"mat.sulfur"}},
	}
	for _, world := range []string{"tidemark", "cinderbank", "ilex"} {
		reg, err := LoadPlanet(world)
		if err != nil {
			t.Fatal(err)
		}
		dug, hunted, sold := map[string]bool{}, map[string]bool{}, map[string]string{}
		for _, z := range reg.Zones {
			for _, e := range z.Entities {
				if e.Type == "node" {
					for _, l := range reg.Loot[reg.Nodes[e.Def].Loot] {
						dug[l.Item] = true
					}
				}
				for _, s := range reg.NPCs[e.Def].Stock {
					if reg.Items[s.Item].Tier == "raw" {
						sold[s.Item] = fmt.Sprintf("%d CR, %d a day", s.Price, s.Daily)
					}
				}
			}
		}
		for _, h := range reg.Herds {
			for _, l := range reg.Loot[reg.NPCs[h.Def].Loot] {
				if reg.Items[l.Item].Tier == "raw" {
					hunted[l.Item] = true
				}
			}
		}
		if got := slices.Sorted(maps.Keys(dug)); !slices.Equal(got, want[world].nodes) {
			t.Errorf("%s: dug %v, want %v", world, got, want[world].nodes)
		}
		stock := map[string]int{}
		for id := range dug {
			stock[id] = 1 << 20
		}
		for id := range hunted {
			stock[id] = 1 << 20
		}
		short := slices.Sorted(maps.Keys(order(t, reg, "ammo.cell", 60, stock).short))
		if !slices.Equal(short, want[world].short) {
			t.Errorf("%s: 60 cells lack %v, want %v", world, short, want[world].short)
		}
		t.Logf("%s: dug %v, hunted %v, sold %v", world, slices.Sorted(maps.Keys(dug)), slices.Sorted(maps.Keys(hunted)), sold)
		for _, item := range []string{"ammo.cell", "consumable.medkit", "throw.frag", "weapon.pulse", "weapon.smg", "weapon.dmr", "armor.suit.bulwark", "vehicle.rover", "vehicle.heavy", "ship.v1"} {
			b := order(t, reg, item, 1, stock)
			var none []string
			for id := range b.short {
				if sold[id] == "" {
					none = append(none, id)
				}
			}
			slices.Sort(none)
			t.Logf("  %-20s lacks %v, of them not sold there %v", item, b.short, none)
		}
	}
}

// What the faction's store takes for a thing beside what its raw is worth. Not a
// failure: a table to decide from.
func TestHomeStorePrices(t *testing.T) {
	reg, err := LoadPlanet("conflict")
	if err != nil {
		t.Fatal(err)
	}
	for _, r := range reg.War.Rules.Store {
		b := order(t, reg, r.Item, base(reg)[r.Item].Output.Qty, nil)
		each := float64(worth(reg, b.short)) / float64(base(reg)[r.Item].Output.Qty)
		price := float64(r.Price)
		if price == 0 {
			price = float64(reg.Items[r.Item].Value) * 1.2
		}
		t.Logf("%-20s store %4.0f  raw %6.1f  work %5.1f s  the store takes %.0f%% of the raw", r.Item, price, each, b.seconds/float64(base(reg)[r.Item].Output.Qty), 100*price/each)
	}
}

// Scrap comes from animals, and they are not killed with bare hands. No home has a weapon
// for somebody who comes with none: nobody sells one, and none can be made of what is dug
// and hunted there. What the nearest one lacks (#760). The station over Haven gives
// every new character a pistol, so this meets whoever lost it.
func TestHomeWeapons(t *testing.T) {
	want := map[string]string{
		"tidemark":   "melee.dagger lacks map[mat.carbon:2 mat.resin:2 mat.sulfur:1]",
		"cinderbank": "melee.dagger lacks map[mat.resin:2]",
		"ilex":       "throw.fire lacks map[mat.sulfur:2]",
	}
	for _, world := range slices.Sorted(maps.Keys(want)) {
		reg, err := LoadPlanet(world)
		if err != nil {
			t.Fatal(err)
		}
		stock := map[string]int{}
		take := func(table string) {
			for _, l := range reg.Loot[table] {
				if reg.Items[l.Item].Tier == "raw" {
					stock[l.Item] = 1 << 20
				}
			}
		}
		for _, z := range reg.Zones {
			for _, e := range z.Entities {
				if e.Type == "node" {
					take(reg.Nodes[e.Def].Loot)
				}
				if n := reg.NPCs[e.Def]; len(n.Stock) > 0 {
					t.Errorf("%s: %s sells something", world, e.Def)
				}
			}
		}
		for _, h := range reg.Herds {
			take(reg.NPCs[h.Def].Loot)
		}
		best, least := "", 1<<20 // the easier recipe first, where two lack as much
		for _, id := range slices.Sorted(maps.Keys(base(reg))) {
			it := reg.Items[id]
			if it.Weapon == nil && it.Melee == nil && (it.Consumable == nil || it.Consumable.Throw == nil) {
				continue
			}
			short, n := order(t, reg, id, 1, stock).short, 0
			for _, q := range short {
				n += q
			}
			if n = 100*n + base(reg)[id].Level; n < least {
				best, least = fmt.Sprintf("%s lacks %v", id, short), n
			}
		}
		if best != want[world] {
			t.Errorf("%s: %s, want %s", world, best, want[world])
		}
		t.Logf("%s: %s", world, best)
	}
}
