package defs

import (
	"math"
	"slices"
	"strings"
	"testing"

	"space-adventure/server/internal/frontier"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

// A truck gets along every way with what the rules stand beside it: nothing reaches over
// the edge, from the ground to over a truck's roof. Nothing floats, nothing stands in a
// place, there is little of it, and it is the same each time.
func TestRoadsideLeavesTheRoadsClear(t *testing.T) {
	reg, err := LoadPlanet("conflict")
	if err != nil {
		t.Fatal(err)
	}
	w, err := frontier.Open()
	if err != nil {
		t.Fatal(err)
	}
	for _, id := range roadPieces(w.Nodes) {
		if len(reg.kit[id].Solids) == 0 {
			t.Errorf("no solids of %s", id)
		}
	}
	field := BuildTerrain(reg)
	cs, ps, err := ComposeRoadside(reg, field)
	if err != nil {
		t.Fatal(err)
	}
	if again, props, _ := ComposeRoadside(reg, field); !slices.Equal(cs, again) || !slices.EqualFunc(ps, props, func(a, b protocol.Prop) bool { return a.Asset == b.Asset && a.Pos == b.Pos && a.Quat == b.Quat }) {
		t.Error("the second time it is not the same")
	}
	r := newRoadside(reg.kit, w, field)
	long := 0.
	for _, way := range r.ways {
		r.dress(way)
		if way.Kind == "road" || way.Kind == "track" || way.Kind == "trail" {
			long += way.long() / 1000
		}
	}
	t.Logf("%.0f km of roads and trails: %d pieces, %d solids, %v", long, len(ps), len(cs), r.count)
	if n := float64(r.count["scene"]) / long; n < .8 || n > 2.2 {
		t.Errorf("%.1f scenes a kilometre", n)
	}
	for _, rule := range []string{"signpost", "board", "lamp", "sign_bend", "sign_bridge", "rail", "marker", "stone", "drain", "cairn"} {
		if r.count[rule] == 0 {
			t.Errorf("no %s anywhere", rule)
		}
	}
	datum := field.Datum()
	for _, p := range ps {
		at := terrain.Vec{float64(p.Pos[0]), float64(p.Pos[1]), float64(p.Pos[2])}
		over := at.Len() - field.SampleRadius(terrain.Normalize(at))
		if hung := strings.HasPrefix(p.Asset, "struct.wild.to_"); !hung && math.Abs(over) > .35 {
			t.Errorf("%s is %.2f m over the ground", p.Asset, over)
		}
	}
	g, struck := newGrid(cs), map[string]bool{}
	points := 0
	for _, way := range w.Ways() {
		q := road{Way: way, at: []float64{0}}
		for i := 0; i+1 < len(way.Points); i++ {
			q.at = append(q.at, q.at[i]+way.Points[i+1].Dir.Sub(way.Points[i].Dir).Len()*datum)
		}
		for s := 0.; s < q.long(); s += .5 {
			p := r.on(&q, s)
			for _, k := range []float64{-1, -.75, -.5, -.25, 0, .25, .5, .75, 1} {
				dir, h := r.beside(p, k*(way.Width/2+.15), 0)
				points++
				for _, c := range g[cube(dir.Scale(datum+h+1))] {
					if lo, hi, ok := pierce(c, dir.Scale(datum), dir); ok && lo < h+4.5 && hi > h+.05 && !struck[way.ID] {
						struck[way.ID] = true
						t.Errorf("something stands on %s at %.0f m, %.1f m from its middle", way.ID, s, k*way.Width/2)
					}
				}
			}
		}
	}
	t.Logf("%d points of the ways looked at", points)
}
