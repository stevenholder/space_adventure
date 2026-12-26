package server

import (
	"encoding/json"
	"os"
	"path/filepath"
	"testing"

	"space-adventure/server/internal/defs"
)

// The roads and the turns of the shipped planet as the trucks have them, for the war's own tests, which have
// no buildings (docs/FRONTIER-BALANCE.md): SA_BALANCE_OUT is the folder that gets roads.json.
func TestWarRoads(t *testing.T) {
	reg, err := defs.LoadPlanet("frontier")
	if err != nil {
		t.Fatal(err)
	}
	w, err := newWar(reg, nil)
	if err != nil {
		t.Fatal(err)
	}
	type through struct {
		Place, From, To, Cut, Through, Joins any
	}
	var out struct {
		Links []float64
		Turns []through
	}
	for _, l := range w.Links {
		out.Links = append(out.Links, l.Length)
	}
	for k := range w.turns {
		cut, long, joins := w.Turn(k[0], k[1], k[2])
		out.Turns = append(out.Turns, through{k[0], k[1], k[2], cut, long, joins})
		if long < 0 || cut < 0 || joins < 0 || cut > w.Links[k[1]].Length || joins > w.Links[k[2]].Length {
			t.Errorf("%s from way %d to %d: leaves %.0f m before its end, %.0f m through, %.0f m on", w.Places[k[0]].ID, k[1], k[2], cut, long, joins)
		}
	}
	t.Logf("%d ways, %d turns", len(out.Links), len(out.Turns))
	if dir := os.Getenv("SA_BALANCE_OUT"); dir != "" {
		raw, err := json.Marshal(out)
		if err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(filepath.Join(dir, "roads.json"), raw, 0o644); err != nil {
			t.Fatal(err)
		}
	}
}
