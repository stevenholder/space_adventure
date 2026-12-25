package defs

import (
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"math"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

// Place is one place of the system (docs/SERVER-MESH.md "Places"): a planet,
// or open space, which has no radius. Origin is where its local coordinates
// start, in metres in the system's own.
type Place struct {
	ID     string     `json:"id"`
	Name   string     `json:"name"`
	Origin [3]float64 `json:"origin"`
	Radius float64    `json:"radius,omitempty"`
	// A ship leaves a planet for space at Leave metres from its centre, and
	// enters it at Enter, which is closer: on one line it would go back and
	// forth.
	Leave float64 `json:"leave,omitempty"`
	Enter float64 `json:"enter,omitempty"`
	// Closed is why no ship enters it, as the pilot is told on the wire:
	// ClosedYet or ClosedHot. No host has such a place. It is there to be
	// seen and flown up to, and a ship stops at its border.
	Closed string `json:"closed,omitempty"`
	// Station is one that the place's own host simulates.
	Station *Station `json:"station,omitempty"`
}

// Ferry is one line of the scheduled shuttles (docs/SHUTTLE.md): from the
// planet's port to its station, or to a base on the same planet.
type Ferry struct {
	ID      string     `json:"id"`
	Name    string     `json:"name"` // of the far end
	Vehicle string     `json:"vehicle"`
	Flight  float64    `json:"flight"` // seconds from pad to pad
	Stand   [2]float64 `json:"stand"`  // and at the port and the far end
	Offset  float64    `json:"offset"` // seconds it leaves the port after the full round
	Port    FerryEnd   `json:"port"`
	Far     FerryEnd   `json:"far"`
}

// FerryEnd is a pad: x and z in the frame of a zone, the port's without one,
// or a pad of the station, from 0. Yaw turns the nose from +Z towards +X.
// Height is that of a deck over the planet's datum.
type FerryEnd struct {
	Zone   string     `json:"zone,omitempty"`
	At     [2]float64 `json:"at,omitempty"`
	Height float64    `json:"height,omitempty"`
	Yaw    float64    `json:"yaw,omitempty"`
	Pad    *int       `json:"pad,omitempty"`
}

// Round is how long there and back takes, with both stops.
func (f *Ferry) Round() float64 { return 2*f.Flight + f.Stand[0] + f.Stand[1] }

// nowhere is whether an end is in a zone this world does not have, as the bases
// are missing from the test world (test/world): there is no such line there.
func (f *Ferry) nowhere(reg *Registry) bool {
	for _, e := range []FerryEnd{f.Port, f.Far} {
		if _, ok := reg.Zones[e.Zone]; e.Zone != "" && !ok {
			return true
		}
	}
	return false
}

func (f *Ferry) check(reg *Registry) error {
	v := reg.Vehicles[f.Vehicle]
	switch {
	case f.ID == "" || f.Name == "":
		return fmt.Errorf("needs an id and a name")
	case v == nil || v.Moves != MovesAir || v.Crew < 1:
		return fmt.Errorf("%q is no ship with a crew", f.Vehicle)
	case f.Flight < 30 || min(f.Stand[0], f.Stand[1]) < 15:
		return fmt.Errorf("no time to fly or to board")
	case f.Port.Pad != nil:
		return fmt.Errorf("its port is on the ground")
	}
	for _, e := range []FerryEnd{f.Port, f.Far} {
		if e.Height < 0 || e.Height > 10 {
			return fmt.Errorf("a pad %v m up", e.Height)
		}
	}
	if f.Far.Pad == nil {
		return nil
	}
	for i := range reg.System {
		if st := reg.System[i].Station; st != nil && *f.Far.Pad >= 0 && *f.Far.Pad < len(st.Pads) {
			return nil
		}
	}
	return fmt.Errorf("no station has pad %d", *f.Far.Pad)
}

// Values of Place.Closed.
const (
	ClosedYet = "closed" // a planet nobody has built yet
	ClosedHot = "hot"    // the sun
)

// Station is an orbital station (docs/SERVER-MESH.md "The station"): one flat
// deck in a hangar. Pos is the middle of its floor in the place's coordinates;
// everything else is relative to it, in metres.
type Station struct {
	ID     string       `json:"id"`
	Name   string       `json:"name"`
	Pos    [3]float64   `json:"pos"`
	Half   [2]float64   `json:"half"`   // the floor's half size, x and z
	Height float64      `json:"height"` // of the hangar: air and weight end there
	Arrive [2]float64   `json:"arrive"` // where a body without a ship stands, x and z
	Pads   [][2]float64 `json:"pads"`   // where ships are parked, x and z, nose to +Z
	Solids [][6]float64 `json:"solids"` // boxes: middle, half size
}

// Deck is its floor.
func (s *Station) Deck() terrain.Deck {
	return terrain.Deck{Pos: s.Pos, HalfX: s.Half[0], HalfZ: s.Half[1], Height: s.Height}
}

// Colliders is what stops ships, bodies and shots in it.
func (s *Station) Colliders() []protocol.Collider {
	out := make([]protocol.Collider, len(s.Solids))
	for i, b := range s.Solids {
		out[i] = protocol.Collider{Kind: protocol.ColliderBox, Quat: [4]float32{0, 0, 0, 1},
			Center: [3]float32{float32(s.Pos[0] + b[0]), float32(s.Pos[1] + b[1]), float32(s.Pos[2] + b[2])},
			Half:   [3]float32{float32(b[3]), float32(b[4]), float32(b[5])}}
	}
	return out
}

func (s *Station) check() error {
	switch {
	case s.ID == "" || s.Name == "":
		return errors.New("a station without id or name")
	case s.Pos[0] != 0 || s.Pos[2] != 0 || s.Pos[1] < 1000:
		return fmt.Errorf("%s: a deck lies across the +Y axis, far out (terrain.Deck)", s.ID)
	case s.Half[0] <= 0 || s.Half[1] <= 0 || s.Height < 5 || len(s.Pads) == 0:
		return fmt.Errorf("%s: no room", s.ID)
	}
	for _, p := range append([][2]float64{s.Arrive}, s.Pads...) {
		if math.Abs(p[0]) > s.Half[0] || math.Abs(p[1]) > s.Half[1] {
			return fmt.Errorf("%s: %v is not on the deck", s.ID, p)
		}
	}
	for _, b := range s.Solids {
		if b[3] <= 0 || b[4] <= 0 || b[5] <= 0 {
			return fmt.Errorf("%s: a solid without size: %v", s.ID, b)
		}
	}
	return nil
}

// Space is whether p is open space.
func (p *Place) Space() bool { return p.Radius == 0 }

// PlaceByID is nil for a place the system does not have.
func (reg *Registry) PlaceByID(id string) *Place {
	for i := range reg.System {
		if reg.System[i].ID == id {
			return &reg.System[i]
		}
	}
	return nil
}

// loadSystem reads system.json; a world without one is alone.
func loadSystem(fsys fs.FS) ([]Place, []Ferry, error) {
	raw, err := fs.ReadFile(fsys, "system.json")
	if errors.Is(err, fs.ErrNotExist) {
		return nil, nil, nil
	}
	if err != nil {
		return nil, nil, fmt.Errorf("defs: read system.json: %w", err)
	}
	var f struct {
		Places  []Place `json:"places"`
		Ferries []Ferry `json:"ferries"`
	}
	if err := json.Unmarshal(raw, &f); err != nil {
		return nil, nil, fmt.Errorf("defs: parse system.json: %w", err)
	}
	seen, spaces := map[string]bool{}, 0
	for _, p := range f.Places {
		if p.ID == "" || seen[p.ID] {
			return nil, nil, fmt.Errorf("defs: system.json: place %q is unnamed or there twice", p.ID)
		}
		seen[p.ID] = true
		if p.Space() {
			spaces++
			if p.Closed != "" {
				return nil, nil, fmt.Errorf("defs: system.json: %s is space and closed", p.ID)
			}
		} else if p.Closed != "" {
			if p.Closed != ClosedYet && p.Closed != ClosedHot {
				return nil, nil, fmt.Errorf("defs: system.json: %s: closed %q is no reason", p.ID, p.Closed)
			}
			if p.Enter <= p.Radius || p.Leave != 0 {
				return nil, nil, fmt.Errorf("defs: system.json: %s: closed, want radius < enter and no leave", p.ID)
			}
		} else if p.Enter <= p.Radius || p.Leave <= p.Enter {
			return nil, nil, fmt.Errorf("defs: system.json: %s: want radius < enter < leave", p.ID)
		}
		if p.Station == nil {
			continue
		}
		if !p.Space() {
			return nil, nil, fmt.Errorf("defs: system.json: %s has a station, only space can", p.ID)
		}
		if err := p.Station.check(); err != nil {
			return nil, nil, fmt.Errorf("defs: system.json: %w", err)
		}
	}
	if spaces != 1 {
		return nil, nil, fmt.Errorf("defs: system.json: %d places are space, want one", spaces)
	}
	return f.Places, f.Ferries, nil
}
