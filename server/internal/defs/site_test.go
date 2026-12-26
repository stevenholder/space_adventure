package defs

import (
	"math"
	"testing"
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

// A site's file takes the place of all the people of its zone: no capital may lose its clerks.
func TestCapitalsHaveTheirServices(t *testing.T) {
	reg, err := LoadPlanet("frontier")
	if err != nil {
		t.Fatal(err)
	}
	for id, owner := range map[string]string{"watch": "compact", "crossing": "league", "vigil": "assembly"} {
		here := map[string]bool{}
		for _, e := range reg.Zones[id].Entities {
			here[e.Def] = true
		}
		for _, who := range []string{"quartermaster", "bank", "workbench", "forge", "dispatcher", owner + ".recruiter", owner + ".quartermaster"} {
			if !here["npc."+who] {
				t.Errorf("%s has no %s", id, who)
			}
		}
	}
}
