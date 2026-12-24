package defs

import (
	"encoding/json"
	"io/fs"
	"strings"
	"testing"
	"testing/fstest"

	"space-adventure/server/data"
)

// The rover and the ship keep the numbers they had in code (#333).
func TestVehicleRows(t *testing.T) {
	reg, err := Load()
	if err != nil {
		t.Fatal(err)
	}
	r, s := reg.Vehicles["vehicle.rover"], reg.Vehicles["ship.v1"]
	if r == nil || s == nil {
		t.Fatalf("rows %v", reg.Vehicles)
	}
	if r.Moves != MovesGround || len(r.Seats) != 2 || r.Seats[1].Pos != [3]float64{0.35, 0.95, -0.40} || r.Exit != [3]float64{2, 0, 0} ||
		r.Hull.Box.Center != [3]float64{0, 0.75, 0} || r.Hull.Box.Half != [3]float64{0.85, 0.55, 1.12} ||
		len(r.Hull.Spheres) != 2 || r.Hull.Spheres[0] != (HullSphere{At: [3]float64{0, 0.75, 0.55}, R: 0.80}) {
		t.Errorf("rover %+v", r)
	}
	if s.Moves != MovesAir || len(s.Seats) != 3 || s.Seats[0].Pos != [3]float64{0, 1.44, 1.90} || s.Exit != [3]float64{4, 0, 1.5} ||
		s.Hull.Box.Center != [3]float64{0, 1.30, 0} || s.Hull.Box.Half != [3]float64{1.40, 1.30, 3.60} ||
		len(s.Hull.Spheres) != 3 || s.Hull.Spheres[0] != (HullSphere{At: [3]float64{0, 1.30, 2.40}, R: 1.40}) {
		t.Errorf("ship %+v", s)
	}
	// What a client from before the list still reads.
	if e := reg.Entities["vehicle"]; e.Asset != "vehicle.rover.v1" || e.MaxHealth != 200 || e.Hitbox != (Hitbox{1.2, 1.6}) || e.Damageable {
		t.Errorf("vehicle entity %+v", e)
	}
	if e := reg.Entities["ship"]; e.Asset != "ship.v1" || e.MaxHealth != 400 || e.Hitbox != (Hitbox{2.0, 2.6}) || e.Damageable {
		t.Errorf("ship entity %+v", e)
	}
	if reg.Items["vehicle.rover"].Cargo != 400 || reg.Items["ship.v1"].Cargo != 1500 {
		t.Error("the items' holds are not the rows'")
	}
	var p struct{ Vehicles []Vehicle }
	if err := json.Unmarshal(reg.Payload, &p); err != nil || len(p.Vehicles) != 2 || p.Vehicles[0].ID != "vehicle.rover" {
		t.Errorf("payload vehicles %v %v", p.Vehicles, err)
	}
}

func TestVehicleRowsRefused(t *testing.T) {
	good, err := fs.ReadFile(data.FS, "vehicles.json")
	if err != nil {
		t.Fatal(err)
	}
	for name, c := range map[string][2]string{
		"moves":   {`"moves": "air"`, `"moves": "water"`},
		"id":      {`"id": "ship.v1"`, `"id": "ship.v2"`}, // the item ship.v1 has no row
		"twice":   {`"id": "ship.v1"`, `"id": "vehicle.rover"`},
		"asset":   {`"asset": "ship.v1"`, `"asset": "other"`},
		"spheres": {`"r": 1.40`, `"r": 0`},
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
