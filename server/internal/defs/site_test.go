package defs

import (
	"math"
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

// A site's file takes the place of all the people of its zone: no capital may lose its clerks.
func TestCapitalsHaveTheirServices(t *testing.T) {
	reg, err := LoadPlanet("frontier")
	if err != nil {
		t.Fatal(err)
	}
	for id, owner := range map[string]string{"watch": "compact", "crossing": "league", "vigil": "assembly"} {
		here := map[string]int{}
		for _, e := range reg.Zones[id].Entities {
			here[e.Def]++
		}
		for _, who := range []string{"quartermaster", "bank", "workbench", "forge", "dispatcher", owner + ".recruiter", owner + ".quartermaster"} {
			if n := here["npc."+who]; n != 1 { // the marks place the faction's own two: a site file must not list them too
				t.Errorf("%s has %d of %s, want one", id, n, who)
			}
		}
	}
}
