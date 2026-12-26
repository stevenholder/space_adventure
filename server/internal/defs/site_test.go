package defs

import (
	"encoding/json"
	"io/fs"
	"math"
	"slices"
	"strings"
	"testing"

	"space-adventure/server/data"
	"space-adventure/server/internal/frontier"
	"space-adventure/server/internal/terrain"
)

// No site's levelled ground reaches into another's: the later one would
// flatten the earlier one's edge.
func TestSitesApart(t *testing.T) {
	reg, err := Load()
	if err != nil {
		t.Fatal(err)
	}
	reach := func(z Zone) float64 { return z.FlattenRadius + z.FlattenFalloff }
	for id, z := range reg.Zones {
		for other, o := range reg.Zones {
			if id >= other || reach(z) == 0 || reach(o) == 0 {
				continue
			}
			cos := vDot(vNormalize(z.OriginDir), vNormalize(o.OriginDir))
			if got := math.Acos(max(-1, min(1, cos))) * reg.Planet.Radius; got < reach(z)+reach(o)+10 {
				t.Errorf("%s and %s are %.0f m apart, their sites need %.0f", id, other, got, reach(z)+reach(o)+10)
			}
		}
	}
}

// What stands at the edge of a high pad stands on it: the hall of Red Trestle is up
// steps, 58 m over the sea and 230 m from the middle of the town.
func TestPadsUnderPieces(t *testing.T) {
	reg, err := LoadPlanet("frontier")
	if err != nil {
		t.Fatal(err)
	}
	field := BuildTerrain(reg)
	radius := func(d [3]float64) float64 { return field.SampleRadius(terrain.Vec(d)) }
	z := reg.Zones["crossing"]
	z.Colliders, z.Props, z.Pieces, z.Entities = nil, nil, nil, nil
	for _, n := range []float64{58, 70, 80, 90, 102} { // the steps end 231.9 m west
		z.Entities = append(z.Entities, ZoneEntity{Type: "npc", Def: "npc.bank", Pos: [3]float64{-234, 4, n}})
	}
	_, placed, _, err := ComposeZone(z, radius)
	if err != nil {
		t.Fatal(err)
	}
	for i, p := range placed {
		pos := terrain.Vec(p.Pos)
		if ground := field.SampleRadius(terrain.Normalize(pos)); math.Abs(ground-pos.Len()) > .2 {
			t.Errorf("north %v: the ground is %.1f m off the pad", z.Entities[i].Pos[2], ground-pos.Len())
		}
	}
}

// The ground's generator and the zones measure a place's metres alike, low or high.
func TestGroundAndZonesAgree(t *testing.T) {
	plan, err := frontier.Load(data.Frontier())
	if err != nil {
		t.Fatal(err)
	}
	seen := 0
	for _, n := range plan.Nodes {
		if n.ID != "C0" && n.ID != "L8" && n.ID != "X0" { // 9, 128 and 168 m over the sea
			continue
		}
		seen++
		up := frontier.Dir(n.Lon, n.Lat)
		level := frontier.Radius + n.Height
		z := Zone{ID: n.ID, OriginDir: up, Even: true, Level: &level}
		at := [][2]float64{{250, 0}, {-250, 0}, {0, 250}, {0, -250}, {-150, 200}}
		for _, p := range at {
			z.Entities = append(z.Entities, ZoneEntity{Type: "npc", Def: "npc.bank", Pos: [3]float64{p[0], 0, p[1]}})
		}
		_, placed, _, err := ComposeZone(z, func([3]float64) float64 { return level })
		if err != nil {
			t.Fatal(err)
		}
		f := frontier.FrameAt(up, n.Height)
		for i, p := range at {
			if off := f.At(p[0], p[1]).Scale(level).Sub(terrain.Vec(placed[i].Pos)).Len(); off > .01 {
				t.Errorf("%s %v: the ground is %.2f m from the zone's", n.ID, p, off)
			}
			if e, no := f.Local(terrain.Normalize(terrain.Vec(placed[i].Pos))); math.Hypot(e-p[0], no-p[1]) > .01 {
				t.Errorf("%s %v: back at %.2f, %.2f", n.ID, p, e, no)
			}
		}
	}
	if seen != 3 {
		t.Fatalf("%d of the three places", seen)
	}
}

// A site's file takes the place of all the people of its zone: no capital may lose its clerks. All of them stand in
// the safe zone, with whoever comes to them: a new player joins and buys without being shot at. What is fought
// over, the hall's capture point, stays outside it.
func TestCapitalsHaveTheirServices(t *testing.T) {
	const talk, ring = 5, 12 // metres: how far off one stands to talk, how wide a place is taken
	reg, err := LoadPlanet("frontier")
	if err != nil {
		t.Fatal(err)
	}
	for id, c := range map[string]struct{ site, owner string }{"watch": {"C0", "compact"}, "crossing": {"L0", "league"}, "vigil": {"A0", "assembly"}} {
		z := reg.Zones[id]
		services := []string{"quartermaster", "bank", "workbench", "forge", "dispatcher", c.owner + ".recruiter", c.owner + ".quartermaster"}
		here := map[string]int{}
		for _, e := range z.Entities {
			here[e.Def]++
			if who := strings.TrimPrefix(e.Def, "npc."); slices.Contains(services, who) {
				if off := math.Hypot(e.Pos[0], e.Pos[2]); z.Security != "safe" || off+talk > z.SafeRadius {
					t.Errorf("%s: %s stands %.0f m from the middle, the safe zone ends at %.0f m", id, who, off, z.SafeRadius)
				}
			}
		}
		for _, who := range services {
			if n := here["npc."+who]; n != 1 {
				t.Errorf("%s has %d of %s, not one", id, n, who)
			}
		}
		var s siteFile
		if err := readJSON(data.Frontier(), "sites/"+c.site+".json", &s); err != nil {
			t.Fatal(err)
		}
		fought := false
		for _, m := range s.Marks {
			if m.ID == "capture" {
				fought = math.Hypot(m.East, m.North)-ring > z.SafeRadius
			}
		}
		if !fought {
			t.Errorf("%s: the capture point is in the safe zone, or there is none", id)
		}
	}
}

// Feet stand on a box where they are over its top to a millionth of a metre (sim.overTop).
// A quaternion of five digits is not of length 1, and the feet went 0.55 m into the floor.
func TestSolidsAreTurnedToTheMillionth(t *testing.T) {
	files, err := fs.Glob(data.Frontier(), "solids/*.json")
	if err != nil || len(files) == 0 {
		t.Fatal("no solids", err)
	}
	for _, f := range files {
		raw, err := fs.ReadFile(data.Frontier(), f)
		if err != nil {
			t.Fatal(err)
		}
		var kit map[string]struct{ Solids [][]float64 }
		if err := json.Unmarshal(raw, &kit); err != nil {
			t.Fatal(f, err)
		}
		for id, p := range kit {
			for i, r := range p.Solids {
				if l := math.Sqrt(r[7]*r[7] + r[8]*r[8] + r[9]*r[9] + r[10]*r[10]); math.Abs(l-1) > 1e-7 {
					t.Errorf("%s: the quaternion of solid %d is %.7f long: run node art/tools/solids.mjs --write", id, i, l)
				}
			}
		}
	}
}
