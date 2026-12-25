package defs

import (
	"math"
	"testing"
	"testing/fstest"

	"space-adventure/server/internal/terrain"
)

// The layout of docs/SERVER-MESH.md "Distance and borders": every home world is
// as far from Haven as the others, and as far from the contested planet.
func TestSystemLayout(t *testing.T) {
	reg, err := Load()
	if err != nil {
		t.Fatal(err)
	}
	if len(reg.Ferries) != 4 { // one to a zone Haven does not have would be left out
		t.Errorf("%d shuttle lines", len(reg.Ferries))
	}
	apart := func(a, b string) float64 {
		p, q := reg.PlaceByID(a), reg.PlaceByID(b)
		if p == nil || q == nil {
			t.Fatalf("no %s or %s", a, b)
		}
		return terrain.Vec(p.Origin).Sub(terrain.Vec(q.Origin)).Len()
	}
	near := func(what string, got, want float64) {
		if math.Abs(got-want) > 250 {
			t.Errorf("%s: %.0f m, want %.0f", what, got, want)
		}
	}
	for _, home := range []string{"tidemark", "cinderbank", "ilex"} {
		near(home+" to Haven", apart(home, "haven"), 150000)
		near(home+" to the contested planet", apart(home, "conflict"), 158114)
	}
	near("Haven to the contested planet", apart("haven", "conflict"), 250000)
	near("Haven to the sun", apart("haven", "sun"), 300000)
	for _, p := range reg.System {
		open := p.ID == "haven" || p.Space()
		if open != (p.Closed == "") {
			t.Errorf("%s: closed %q", p.ID, p.Closed)
		}
		for _, q := range reg.System {
			// Room to fly between any two, borders included.
			if !p.Space() && !q.Space() && p.ID != q.ID && apart(p.ID, q.ID) < p.Enter+q.Enter+50000 {
				t.Errorf("%s and %s are too close", p.ID, q.ID)
			}
		}
	}
	// Haven's daylight (client HavenCoast.cs) comes from where the sun is.
	if d := terrain.Normalize(reg.PlaceByID("sun").Origin).Dot(terrain.Normalize(terrain.Vec{.64, .61, .51})); d < 0.99999 {
		t.Errorf("the sun is not where the light comes from: cos %.5f", d)
	}
}

func TestSystemChecked(t *testing.T) {
	load := func(place string) error {
		_, _, err := loadSystem(fstest.MapFS{"system.json": {Data: []byte(`{"places":[{"id":"space"},` + place + `]}`)}})
		return err
	}
	if err := load(`{"id":"a","radius":10,"enter":20,"closed":"hot"}`); err != nil {
		t.Fatal(err)
	}
	for name, place := range map[string]string{
		"no such reason":         `{"id":"a","radius":10,"enter":20,"closed":"later"}`,
		"a border in the rock":   `{"id":"a","radius":10,"enter":5,"closed":"closed"}`,
		"a way out of it":        `{"id":"a","radius":10,"enter":20,"leave":30,"closed":"closed"}`,
		"an open one without":    `{"id":"a","radius":10,"enter":20}`,
		"open space, but closed": `{"id":"b","closed":"closed"}`,
	} {
		if load(place) == nil {
			t.Errorf("%s: accepted", name)
		}
	}
}
