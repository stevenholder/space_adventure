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
const MaxSeats = 8

// MaxVehicles is how many somebody may own and still make another.
const MaxVehicles = 5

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
	// Crew is how many of the first seats an NPC crew has (docs/SHUTTLE.md).
	Crew int `json:"crew,omitempty"`
	// Drive is how a ground vehicle drives, where it is not as the rover does.
	Drive VehicleDrive `json:"drive,omitzero"`
}

// VehicleDrive is a row's own numbers for sim.StepRover; 0 for the common one.
type VehicleDrive struct {
	Vmax  float64 `json:"vmax,omitempty"`  // m/s
	Accel float64 `json:"accel,omitempty"` // m/s², half of it backwards
	Brake float64 `json:"brake,omitempty"` // m/s² against the way it goes; as accel if left out
	Steer float64 `json:"steer,omitempty"` // rad/s
}

// VehicleSeat is where a seated body's origin and eye are.
type VehicleSeat struct {
	Pos [3]float64 `json:"pos"`
	Eye [3]float64 `json:"eye"`
	Yaw float64    `json:"yaw,omitempty"` // degrees from ahead, how one sits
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
	// Rooms replace Box where there are any: a vehicle one can walk into.
	Rooms []RoomBox `json:"rooms,omitempty"`
}

// RoomBox is one solid part of a vehicle, turned by Pitch degrees about its X.
type RoomBox struct {
	Center [3]float64 `json:"center"`
	Half   [3]float64 `json:"half"`
	Pitch  float64    `json:"pitch,omitempty"`
}

// HullSphere is one sphere of a hull.
type HullSphere struct {
	At [3]float64 `json:"at"`
	R  float64    `json:"r"`
}

// loadVehicles reads vehicles.json into reg, after the items and entity defs.
// The entity defs "vehicle" and "ship" are what a client from before this list
// draws, the first row that moves that way.
func loadVehicles(fsys fs.FS, reg *Registry) error {
	raw, err := fs.ReadFile(fsys, "vehicles.json")
	if err != nil {
		return fmt.Errorf("defs: read vehicles.json: %w", err)
	}
	var f struct {
		Vehicles []json.RawMessage `json:"vehicles"`
	}
	if err := json.Unmarshal(raw, &f); err != nil {
		return fmt.Errorf("defs: parse vehicles.json: %w", err)
	}
	reg.Vehicles = make(map[string]*Vehicle, len(f.Vehicles))
	list, rows := make([]Vehicle, len(f.Vehicles)), map[string]json.RawMessage{}
	for i, row := range f.Vehicles {
		v := &list[i]
		var base struct {
			Like string `json:"like"`
		}
		if err := json.Unmarshal(row, &base); err != nil {
			return fmt.Errorf("defs: parse vehicles.json: %w", err)
		}
		if base.Like != "" {
			like, ok := rows[base.Like]
			if !ok {
				return fmt.Errorf("defs: vehicle %d is like %q, which is not above it", i, base.Like)
			}
			if err := json.Unmarshal(like, v); err != nil { // its own copy of every list
				return fmt.Errorf("defs: parse vehicles.json: %w", err)
			}
		}
		if err := json.Unmarshal(row, v); err != nil {
			return fmt.Errorf("defs: parse vehicles.json: %w", err)
		}
		if err := v.check(); err != nil {
			return fmt.Errorf("defs: vehicle %q: %w", v.ID, err)
		}
		if reg.Vehicles[v.ID] != nil {
			return fmt.Errorf("defs: vehicle %q is there twice", v.ID)
		}
		reg.Vehicles[v.ID], rows[v.ID] = v, row
		if _, ok := reg.Items[v.ID]; ok {
			return fmt.Errorf("defs: vehicle %q is an item too", v.ID)
		}
		typ := "vehicle"
		if v.Moves == MovesAir {
			typ = "ship"
		}
		if _, ok := reg.Entities[typ]; !ok {
			reg.Entities[typ] = v.EntityDef(typ)
		}
	}
	reg.VehicleList = list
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
	case v.Crew < 0 || v.Crew > len(v.Seats):
		return fmt.Errorf("a crew of %d in %d seats", v.Crew, len(v.Seats))
	case v.Cargo < 0 || v.Lock < 0:
		return fmt.Errorf("cargo and lock are not negative")
	case v.Drive.Vmax < 0 || v.Drive.Accel < 0 || v.Drive.Brake < 0 || v.Drive.Steer < 0:
		return fmt.Errorf("the numbers of drive are not negative")
	case v.Drive != VehicleDrive{} && v.Moves != MovesGround:
		return fmt.Errorf("drive is for what moves on the ground")
	}
	for _, h := range v.Hull.Box.Half {
		if h <= 0 {
			return fmt.Errorf("the hull box has no size")
		}
	}
	for _, b := range v.Hull.Rooms {
		if b.Half[0] <= 0 || b.Half[1] <= 0 || b.Half[2] <= 0 {
			return fmt.Errorf("a room box has no size")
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
