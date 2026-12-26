package defs

// Phase 33 tree audits (GDD "The production chain", ROADMAP C237): the
// generated recipes form a four-tier tree — raw -> refined -> part ->
// component -> final — with every final reachable from raws, no cycle, no
// orphan, and the rifle built only through its five components.

import (
	"slices"
	"testing"
)

var tierRank = map[string]int{"raw": 0, "refined": 1, "part": 2, "component": 3, "": 4}

// recipeByOutput is the shipped recipes keyed by output (skins left out:
// a skin is its base's shape at another rarity).
func recipeByOutput(reg *Registry) map[string]Recipe {
	out := map[string]Recipe{}
	for _, r := range reg.recipeList {
		if r.Output.Skin == "" {
			out[r.Output.Item+r.Output.Vehicle] = r // one of the two is empty
		}
	}
	return out
}

func TestTreeTiersAndCounts(t *testing.T) {
	reg := loadAudit(t)
	count := map[string]int{}
	for _, it := range reg.Items {
		count[it.Tier]++
	}
	// The starting vocabulary (ROADMAP: about 10 / 10 / 12 / 20).
	if count["raw"] != 10 || count["refined"] != 11 || count["part"] != 12 || count["component"] != 26 {
		t.Errorf("tiers = raw %d, refined %d, part %d, component %d; want 10 / 11 / 12 / 26",
			count["raw"], count["refined"], count["part"], count["component"])
	}
	for _, r := range reg.recipeList {
		out := reg.Items[r.Output.Item]
		want := out.Tier
		if want == "" {
			want = "final"
		}
		if r.Tier != want {
			t.Errorf("%s: recipe tier %q, item tier %q", r.ID, r.Tier, want)
		}
		basic := r.Output.Item == "structure.fieldbench" || r.Output.Item == "structure.kiln" ||
			r.Output.Item == "tool.drill.crude" || out.Kind == "consumable" || out.Kind == "ammo"
		for _, in := range r.Inputs {
			it := reg.Items[in.Item]
			ok := false
			switch want {
			case "refined":
				ok = it.Tier == "raw" || it.Tier == "refined"
			case "part":
				ok = it.Tier == "refined"
			case "component":
				ok = it.Tier == "part"
			default:
				ok = it.Tier == "component" || it.Unique || basic
			}
			if !ok {
				t.Errorf("%s (%s) takes %s (tier %q)", r.ID, want, in.Item, it.Tier)
			}
		}
	}
}

// Every final is reachable from raws through the tree (no cycle on the
// way), its depth from the raws is at most 4, and every item a recipe
// eats is either a raw, made by a recipe, or a unique final (the drill
// the mk2 eats).
func TestTreeReachableNoCycles(t *testing.T) {
	reg := loadAudit(t)
	byOut := recipeByOutput(reg)
	depth := map[string]int{}
	var walk func(id string, stack []string) int
	walk = func(id string, stack []string) int {
		if d, ok := depth[id]; ok {
			return d
		}
		if slices.Contains(stack, id) {
			t.Fatalf("cycle: %v -> %s", stack, id)
		}
		if reg.Items[id].Tier == "raw" {
			depth[id] = 0
			return 0
		}
		r, ok := byOut[id]
		if !ok {
			t.Fatalf("%s is no raw and no recipe makes it (via %v)", id, stack)
		}
		d := 0
		for _, in := range r.Inputs {
			d = max(d, walk(in.Item, append(stack, id))+1)
		}
		depth[id] = d
		return d
	}
	deepest := 0
	for _, r := range reg.recipeList {
		d := walk(r.Output.Item+r.Output.Vehicle, nil)
		if r.Tier == "final" && r.Output.Item != "tool.drill.mk2" {
			deepest = max(deepest, d)
		}
	}
	// Steel and wiring take a refined, so a final can sit five recipes
	// above the raws; the TIER depth is four (TestTreeTiersAndCounts).
	if deepest < 4 || deepest > 5 {
		t.Errorf("deepest final is %d recipes above the raws, want 4-5", deepest)
	}
	// No orphans: every refined, part and component feeds something.
	eaten := map[string]bool{}
	for _, r := range reg.recipeList {
		for _, in := range r.Inputs {
			eaten[in.Item] = true
		}
	}
	for id, it := range reg.Items {
		if it.Tier != "" && !eaten[id] {
			t.Errorf("%s (%s) is an orphan: no recipe eats it", id, it.Tier)
		}
	}
}

// C237: the pulse rifle is the five weapon components, each made only
// from parts, each part only from refined, each refined from raws.
func TestTreeRifleThroughComponents(t *testing.T) {
	reg := loadAudit(t)
	byOut := recipeByOutput(reg)
	r := byOut["weapon.pulse"]
	var got []string
	for _, in := range r.Inputs {
		got = append(got, in.Item)
	}
	want := []string{"comp.receiver", "comp.barrel", "comp.stock", "comp.grip", "comp.emitter"}
	if !slices.Equal(got, want) {
		t.Fatalf("pulse rifle takes %v, want %v", got, want)
	}
	if r.Station != "assembler" {
		t.Errorf("pulse rifle at %q, want the assembler (rare)", r.Station)
	}
	for _, c := range want {
		for _, p := range byOut[c].Inputs {
			if reg.Items[p.Item].Tier != "part" {
				t.Errorf("%s takes %s, not a part", c, p.Item)
			}
			for _, f := range byOut[p.Item].Inputs {
				if reg.Items[f.Item].Tier != "refined" {
					t.Errorf("%s takes %s, not a refined", p.Item, f.Item)
				}
			}
		}
	}
}

// Each machine serves the tier it is named for, and every recipe past the
// hand is served by some machine or made at a dock.
func TestTreeMachinesServe(t *testing.T) {
	reg := loadAudit(t)
	byOut := recipeByOutput(reg)
	for id, want := range map[string]string{
		"structure.smelter": "mat.steel", "structure.fabricator": "mat.gear",
		"structure.assembler": "weapon.pulse", "structure.chemplant": "mat.polymer",
	} {
		m := reg.Items[id].Machine
		if m == nil || !m.ServesRecipe(byOut[want]) {
			t.Errorf("%s does not serve %s", id, want)
		}
	}
	if reg.Items["structure.smelter"].Machine.ServesRecipe(byOut["comp.receiver"]) {
		t.Error("the smelter serves a component")
	}
	for _, r := range reg.recipeList {
		if r.Station == "hand" || r.Station == "dock" {
			continue
		}
		served := false
		for _, it := range reg.Items {
			served = served || it.Machine.ServesRecipe(r)
		}
		if !served {
			t.Errorf("%s (%s at %s) is served by no machine", r.ID, r.Tier, r.Station)
		}
	}
}
