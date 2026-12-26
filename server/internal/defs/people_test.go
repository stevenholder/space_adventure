package defs

import (
	"math"
	"slices"
	"testing"

	"space-adventure/server/internal/terrain"
)

// Nobody of a place stands inside something: where they begin and at every spot they go to, their middle keeps
// some air to every solid over their knees. To touch what one works at is allowed. A layout's own tools say
// where to move them: art/tools/sites/layout.py, or places.mjs --people for a small place.
func TestPeopleStandFree(t *testing.T) {
	const air = .12
	later := []string{"Y0", "Y1", "Y2"} // being rebuilt: they come in when that is done (#546)
	reg, err := LoadPlanet("frontier")
	if err != nil {
		t.Fatal(err)
	}
	field := BuildTerrain(reg)
	spots := 0
	for _, z := range reg.Zones {
		if len(z.Pieces) == 0 || slices.Contains(later, z.Place) {
			continue
		}
		cs, ps, _, err := ComposeZone(z, func(d [3]float64) float64 { return field.SampleRadius(terrain.Vec(d)) })
		if err != nil {
			t.Fatal(err)
		}
		g := newGrid(cs)
		for k, e := range z.Entities { // they come first, in the file's order
			p := ps[k]
			if p.Type != "npc" {
				continue
			}
			for i, at := range append([][3]float64{p.Pos}, p.Route...) {
				spots++
				up := terrain.Normalize(terrain.Vec(at))
				least := math.Inf(1)
				for h := .65; h < 1.7; h += .25 {
					b := terrain.Vec(at).Add(up.Scale(h))
					for _, c := range g[cube(b)] {
						q := quat{-float64(c.Quat[0]), -float64(c.Quat[1]), -float64(c.Quat[2]), float64(c.Quat[3])}
						o := q.turn(b.Sub(terrain.Vec{float64(c.Center[0]), float64(c.Center[1]), float64(c.Center[2])}))
						var d [3]float64
						for a := range 3 {
							d[a] = max(0, math.Abs(o[a])-float64(c.Half[a]))
						}
						least = min(least, math.Hypot(math.Hypot(d[0], d[1]), d[2]))
					}
				}
				if least < air {
					from := append([][3]float64{e.Pos}, e.Route...)[i]
					t.Errorf("%s: %s, spot %d at %.1f, %.1f: %.2f m from a solid", z.Place, p.Def, i, from[0], from[2], least)
				}
			}
		}
	}
	t.Logf("%d spots", spots)
}
