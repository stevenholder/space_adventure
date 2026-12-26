package defs

import (
	"encoding/json"
	"io/fs"
	"math"
	"reflect"
	"strings"
	"testing"
	"testing/fstest"

	"space-adventure/server/data"
)

// The rover has the numbers of its second model, the ship those of the scout (docs/SCOUT.md).
func TestVehicleRows(t *testing.T) {
	reg, err := Load()
	if err != nil {
		t.Fatal(err)
	}
	r, s := reg.Vehicles["vehicle.rover"], reg.Vehicles["ship.v1"]
	if r == nil || s == nil {
		t.Fatalf("rows %v", reg.Vehicles)
	}
	if r.Moves != MovesGround || len(r.Seats) != 2 || r.Seats[1].Pos != [3]float64{-0.32, 1.08, 0.20} || r.Exit != [3]float64{2.2, 0, 0} ||
		r.Hull.Box.Center != [3]float64{0, 0.975, 0} || r.Hull.Box.Half != [3]float64{1.00, 1.125, 1.80} ||
		len(r.Hull.Spheres) != 3 || r.Hull.Spheres[0] != (HullSphere{At: [3]float64{0, 1.05, 0.80}, R: 1.00}) {
		t.Errorf("rover %+v", r)
	}
	if s.Moves != MovesAir || len(s.Seats) != 1 || s.Seats[0].Eye != [3]float64{0, 2.15, 0.85} || s.Exit != [3]float64{2.4, 0, 0.9} ||
		s.Hull.Box.Half != [3]float64{0.90, 1.25, 4.40} || len(s.Hull.Rooms) != 5 || len(s.Hull.Spheres) != 5 {
		t.Errorf("ship %+v", s)
	}
	// What a client from before the list still reads.
	if e := reg.Entities["vehicle"]; e.Asset != "vehicle.rover.v2" || e.MaxHealth != 200 || e.Hitbox != (Hitbox{1.6, 2.2}) || e.Damageable {
		t.Errorf("vehicle entity %+v", e)
	}
	if e := reg.Entities["ship"]; e.Asset != "ship.scout" || e.MaxHealth != 400 || e.Hitbox != (Hitbox{2.4, 3.0}) || e.Damageable {
		t.Errorf("ship entity %+v", e)
	}
	if r.Cargo != 400 || s.Cargo != 400 {
		t.Error("the holds are not what they were")
	}
	for id := range reg.Vehicles {
		if _, ok := reg.Items[id]; ok {
			t.Errorf("%s is an item", id)
		}
	}
	var p struct{ Vehicles []Vehicle }
	if err := json.Unmarshal(reg.Payload, &p); err != nil || len(p.Vehicles) != len(reg.Vehicles) || p.Vehicles[0].ID != "vehicle.rover" {
		t.Errorf("payload: %d vehicles, %v", len(p.Vehicles), err)
	}
	// "like" is resolved before anybody sees it.
	if a, b := reg.Vehicles["ship.shuttle"], reg.Vehicles["ship.shuttle.rivet"]; b.Asset != b.ID || b.Name == a.Name ||
		len(b.Seats) != 8 || &a.Seats[0] == &b.Seats[0] || len(b.Hull.Rooms) != len(a.Hull.Rooms) || b.Crew != 2 {
		t.Errorf("a shuttle like the first: %+v", b)
	}
}

// The cargo ships of the home leg are the server's alone (docs/INTERPLANETARY.md): both seats are the crew's, nothing is
// kept in them, nobody can lock or make one, and their hold can be walked into. art/tools/freighters.mjs measures the hull.
func TestCargoShipRows(t *testing.T) {
	reg, err := Load()
	if err != nil {
		t.Fatal(err)
	}
	n := 0
	for id, v := range reg.Vehicles {
		if !strings.HasPrefix(id, "ship.lift.") && !strings.HasPrefix(id, "ship.carrier.") {
			continue
		}
		n++
		if v.Asset != id || v.Moves != MovesAir || v.Crew != 2 || len(v.Seats) != 2 || v.Cargo != 0 || v.Lock != 0 || len(v.Hull.Rooms) == 0 {
			t.Errorf("%s: %+v", id, v)
		}
		if _, ok := reg.Recipes["recipe."+id]; ok {
			t.Errorf("%s can be made", id)
		}
	}
	if n == 0 {
		t.Error("no cargo ship")
	}
}

// Four makes of the buggy and of the utility rover. The makes differ in looks
// and size only: what one costs, holds and seats is the same for all four.
func TestGroundVehicleMakes(t *testing.T) {
	reg, err := Load()
	if err != nil {
		t.Fatal(err)
	}
	for kind, want := range map[string]struct {
		seats, level int
		cargo        float64
	}{"buggy": {1, 3, 150}, "utility": {2, 5, 400}} {
		cost := reg.Recipes["recipe.vehicle."+kind+".neutral"].Inputs
		for _, maker := range []string{"neutral", "rivet", "lumen", "switchback"} {
			id := "vehicle." + kind + "." + maker
			v, r := reg.Vehicles[id], reg.Recipes["recipe."+id]
			if v == nil || r.Output.Vehicle != id {
				t.Errorf("%s: row %v, recipe %+v", id, v != nil, r)
				continue
			}
			if v.Moves != MovesGround || !strings.HasPrefix(v.Asset, id+".v") || len(v.Seats) != want.seats || float64(v.Cargo) != want.cargo {
				t.Errorf("%s: %+v", id, v)
			}
			if r.Station != "dock" || r.Level != want.level || len(cost) == 0 || !reflect.DeepEqual(r.Inputs, cost) {
				t.Errorf("%s: recipe %+v", id, r)
			}
			// One gets out beside it and sits inside it, and what it is pushed
			// out of things by is no longer or wider than it is.
			box := v.Hull.Box
			if v.Exit[0] < box.Half[0]+0.4 {
				t.Errorf("%s: gets out at %.2f m, the side is at %.2f", id, v.Exit[0], box.Half[0])
			}
			for _, s := range v.Seats {
				for i, at := range s.Eye {
					if math.Abs(at-box.Center[i]) > box.Half[i] {
						t.Errorf("%s: an eye at %v is outside", id, s.Eye)
					}
				}
			}
			for _, s := range v.Hull.Spheres {
				if math.Abs(s.At[0])+s.R > box.Half[0] || math.Abs(s.At[2])+s.R > box.Half[2] {
					t.Errorf("%s: sphere %+v is outside %v", id, s, box.Half)
				}
			}
		}
	}
}

// The makes of the scout look different and are the same ship.
func TestScoutMakes(t *testing.T) {
	reg, err := Load()
	if err != nil {
		t.Fatal(err)
	}
	plain, cost := reg.Vehicles["ship.v1"], reg.Recipes["recipe.ship.v1"]
	for _, maker := range []string{"rivet", "lumen", "switchback"} {
		id := "ship.scout." + maker
		v, r := reg.Vehicles[id], reg.Recipes["recipe."+id]
		if v == nil || r.Output.Vehicle != id || v.Asset != id || v.Name == plain.Name {
			t.Errorf("%s: row %+v, recipe %+v", id, v, r)
			continue
		}
		same := *v
		same.ID, same.Name, same.Asset = plain.ID, plain.Name, plain.Asset
		if !reflect.DeepEqual(&same, plain) || !reflect.DeepEqual(r.Inputs, cost.Inputs) || r.Station != cost.Station || r.Level != cost.Level {
			t.Errorf("%s is not the same ship: %+v, %+v", id, v, r)
		}
	}
}

func TestVehicleRowsRefused(t *testing.T) {
	good, err := fs.ReadFile(data.FS, "vehicles.json")
	if err != nil {
		t.Fatal(err)
	}
	for name, c := range map[string][2]string{
		"moves":   {`"moves": "air"`, `"moves": "water"`},
		"id":      {`"id": "ship.v1"`, `"id": "mat.parts"`}, // an item
		"twice":   {`"id": "ship.v1"`, `"id": "vehicle.rover"`},
		"spheres": {`"r": 1.25`, `"r": 0`},
		"health":  {`"health": 400`, `"health": 0`},
	} {
		bad := strings.Replace(string(good), c[0], c[1], 1)
		if bad == string(good) {
			t.Fatalf("%s: nothing replaced", name)
		}
		reg, err := Load()
		if err != nil {
			t.Fatal(err)
		}
		if err := loadVehicles(fstest.MapFS{"vehicles.json": {Data: []byte(bad)}}, reg); err == nil {
			t.Errorf("%s: accepted", name)
		}
	}
}
