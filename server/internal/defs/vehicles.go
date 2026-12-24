package defs

import (
	"encoding/json"
	"fmt"
	"io/fs"
)

// Ways a vehicle moves (docs/VEHICLES.md): each is a step in both simulations.
const (
	MovesGround = "ground" // sim.StepRover
	MovesAir    = "air"    // sim.StepShip
)

// MaxSeats is the most seats a vehicle may have; it sizes the seat array.
const MaxSeats = 3

// Vehicle is one row of server/data/vehicles.json. Positions are in the
// vehicle's own frame: +Y up, +Z ahead.
type Vehicle struct {
	ID     string        `json:"id"`
	Name   string        `json:"name"`
	Desc   string        `json:"desc"`
	Asset  string        `json:"asset"`
	Moves  string        `json:"moves"`
	Seats  []VehicleSeat `json:"seats"` // Seats[0] is wire seat 1, the controls
	Exit   [3]float64    `json:"exit"`
	Hull   VehicleHull   `json:"hull"`
	Hitbox Hitbox        `json:"hitbox"`
	Health int           `json:"health"`
	Cargo  float64       `json:"cargo"` // kg, 0 for no hold
	Lock   float64       `json:"lock"`  // seconds to break in, 0 for no lock
	Clear  float64       `json:"clear"` // metres kept free where it is put down
}

// VehicleSeat is where a seated body's origin and eye are.
type VehicleSeat struct {
	Pos [3]float64 `json:"pos"`
	Eye [3]float64 `json:"eye"`
}

// VehicleHull is what a vehicle collides with: Box is what bodies and other
// vehicles meet, Spheres what it is itself pushed out of solid things by, in
// order.
type VehicleHull struct {
	Box struct {
		Center [3]float64 `json:"center"`
		Half   [3]float64 `json:"half"`
	} `json:"box"`
	Spheres []HullSphere `json:"spheres"`
}

// HullSphere is one sphere of a hull.
type HullSphere struct {
	At [3]float64 `json:"at"`
	R  float64    `json:"r"`
}

// loadVehicles reads vehicles.json into reg, after the items and entity defs.
// While a vehicle is still owned through an item (#333 to #335), the item's
// hold is the row's; the entity defs "vehicle" and "ship" are what a client
// from before this list draws, the first row that moves that way.
func loadVehicles(fsys fs.FS, reg *Registry) error {
	raw, err := fs.ReadFile(fsys, "vehicles.json")
	if err != nil {
		return fmt.Errorf("defs: read vehicles.json: %w", err)
	}
	var f struct {
		Vehicles []Vehicle `json:"vehicles"`
	}
	if err := json.Unmarshal(raw, &f); err != nil {
		return fmt.Errorf("defs: parse vehicles.json: %w", err)
	}
	reg.Vehicles = make(map[string]*Vehicle, len(f.Vehicles))
	for i := range f.Vehicles {
		v := &f.Vehicles[i]
		if err := v.check(); err != nil {
			return fmt.Errorf("defs: vehicle %q: %w", v.ID, err)
		}
		if reg.Vehicles[v.ID] != nil {
			return fmt.Errorf("defs: vehicle %q is there twice", v.ID)
		}
		reg.Vehicles[v.ID] = v
		if it, ok := reg.Items[v.ID]; ok {
			if it.Kind != "vehicle" || it.Asset != v.Asset {
				return fmt.Errorf("defs: vehicle %q: its item is a %s drawn as %q", v.ID, it.Kind, it.Asset)
			}
			it.Cargo = v.Cargo
			reg.Items[v.ID] = it
		}
		typ := "vehicle"
		if v.Moves == MovesAir {
			typ = "ship"
		}
		if _, ok := reg.Entities[typ]; !ok {
			reg.Entities[typ] = v.EntityDef(typ)
		}
	}
	for id, it := range reg.Items {
		if it.Kind == "vehicle" && reg.Vehicles[id] == nil {
			return fmt.Errorf("defs: item %q: no such vehicle", id)
		}
	}
	reg.VehicleList = f.Vehicles
	return nil
}

func (v *Vehicle) check() error {
	switch {
	case v.ID == "" || v.Name == "" || v.Asset == "":
		return fmt.Errorf("needs an id, a name and an asset")
	case v.Moves != MovesGround && v.Moves != MovesAir:
		return fmt.Errorf("nothing moves by %q", v.Moves)
	case len(v.Seats) < 1 || len(v.Seats) > MaxSeats:
		return fmt.Errorf("%d seats, not 1 to %d", len(v.Seats), MaxSeats)
	case len(v.Hull.Spheres) == 0:
		return fmt.Errorf("no hull spheres")
	case v.Hitbox.Radius <= 0 || v.Hitbox.Height <= 0 || v.Health <= 0 || v.Clear <= 0:
		return fmt.Errorf("hitbox, health and clear are positive")
	case v.Cargo < 0 || v.Lock < 0:
		return fmt.Errorf("cargo and lock are not negative")
	}
	for _, h := range v.Hull.Box.Half {
		if h <= 0 {
			return fmt.Errorf("the hull box has no size")
		}
	}
	for _, s := range v.Hull.Spheres {
		if s.R <= 0 {
			return fmt.Errorf("a hull sphere has no size")
		}
	}
	return nil
}

// EntityDef is the vehicle as an entity of that type. Nothing damages one.
func (v *Vehicle) EntityDef(typ string) EntityDef {
	return EntityDef{Type: typ, Asset: v.Asset, MaxHealth: v.Health, Hitbox: v.Hitbox}
}
