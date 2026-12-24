package defs

import (
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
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
func loadSystem(fsys fs.FS) ([]Place, error) {
	raw, err := fs.ReadFile(fsys, "system.json")
	if errors.Is(err, fs.ErrNotExist) {
		return nil, nil
	}
	if err != nil {
		return nil, fmt.Errorf("defs: read system.json: %w", err)
	}
	var f struct {
		Places []Place `json:"places"`
	}
	if err := json.Unmarshal(raw, &f); err != nil {
		return nil, fmt.Errorf("defs: parse system.json: %w", err)
	}
	seen, spaces := map[string]bool{}, 0
	for _, p := range f.Places {
		if p.ID == "" || seen[p.ID] {
			return nil, fmt.Errorf("defs: system.json: place %q is unnamed or there twice", p.ID)
		}
		seen[p.ID] = true
		if p.Space() {
			spaces++
		} else if p.Enter <= p.Radius || p.Leave <= p.Enter {
			return nil, fmt.Errorf("defs: system.json: %s: want radius < enter < leave", p.ID)
		}
	}
	if spaces != 1 {
		return nil, fmt.Errorf("defs: system.json: %d places are space, want one", spaces)
	}
	return f.Places, nil
}
