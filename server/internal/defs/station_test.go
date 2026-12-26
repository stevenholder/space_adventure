package defs

import (
	"math"
	"testing"

	"space-adventure/server/internal/terrain"
)

// Haven's station hangs over the port: on its deck there is room for every pad
// and a body, and its walls keep out of both.
func TestHavenStation(t *testing.T) {
	reg, err := Load()
	if err != nil {
		t.Fatal(err)
	}
	haven := reg.PlaceByID("haven")
	if len(haven.Stations) != 1 || reg.PlaceByID("space").Stations != nil {
		t.Fatal("the station turns with Haven, so it is Haven's (docs/SOLAR-SYSTEM.md)")
	}
	st := haven.Stations[0]
	if d := terrain.Normalize(st.Pos).Dot(terrain.SpawnDir); d < 0.99 {
		t.Errorf("the station is not over the port: cos %.2f", d)
	}
	for i, p := range append([][2]float64{st.Arrive}, st.Pads...) {
		for j, q := range st.Pads[:max(0, i-1)] {
			if math.Hypot(p[0]-q[0], p[1]-q[1]) < 9 {
				t.Errorf("pads %d and %d are too close", i-1, j)
			}
		}
		for _, b := range st.Solids {
			if math.Abs(p[0]-b[0]) < b[3]+1.5 && math.Abs(p[1]-b[2]) < b[5]+1.5 && b[1]+b[4] > 0 && b[1]-b[4] < 4 {
				t.Errorf("%v stands in a wall", p)
			}
		}
	}
	if haven.Radius != reg.Planet.Radius || st.Pos[1]-haven.Radius != 1000 || haven.Leave-haven.Radius != 1350 || haven.Enter-haven.Radius != 1250 {
		t.Fatal("Haven surface, crossing bands and station must move together")
	}
	d := st.Deck()
	for _, b := range st.Solids {
		if math.Abs(b[0]) < st.Half[0] && b[1] < 0 && b[1]+b[4] > -1.49 {
			t.Errorf("the hull %v reaches into the ground rules", b)
		}
	}
	if d.Over(terrain.Vec{0, st.Pos[1] - 10, 0}) || !d.Over(st.Pos) || d.Over(terrain.Vec{0, st.Pos[1], 25}) {
		t.Error("the deck is not where its floor is")
	}
}

func TestStationChecked(t *testing.T) {
	ok := Station{ID: "a", Name: "A", Pos: [3]float64{0, 4000, 0}, Half: [2]float64{20, 20}, Height: 10, Pads: [][2]float64{{0, 0}}}
	if err := ok.check(1500); err != nil {
		t.Fatal(err)
	}
	for name, spoil := range map[string]func(*Station){
		"in the air":      func(s *Station) { s.Pos[1] = 300 },
		"no pads":         func(s *Station) { s.Pads = nil },
		"a pad outside":   func(s *Station) { s.Pads = [][2]float64{{30, 0}} },
		"a flat solid":    func(s *Station) { s.Solids = [][6]float64{{0, 0, 0, 1, 0, 1}} },
		"nobody's":        func(s *Station) { s.ID = "" },
		"no floor at all": func(s *Station) { s.Half = [2]float64{} },
	} {
		s := ok
		spoil(&s)
		if s.check(1500) == nil {
			t.Errorf("%s: accepted", name)
		}
	}
}
