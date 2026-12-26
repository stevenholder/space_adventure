package defs

import (
	"cmp"
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"math"
	"slices"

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
	// Day is how it turns; without one it stands still, as open space always does.
	Day *Day `json:"day,omitempty"`
	// Year is how all of them go round the sun together, on open space's row. It moves nothing here: a client's stars drift by it.
	Year *Day `json:"year,omitempty"`
	// Stations are those that the place's own host simulates.
	Stations []*Station `json:"stations,omitempty"`
}

// Ferry is one line of the scheduled shuttles (docs/SHUTTLE.md): from the
// planet's port to a station over it, or to a base on the same planet.
type Ferry struct {
	ID      string     `json:"id"`
	Place   string     `json:"place,omitempty"` // the planet its port is on, Haven without one
	Name    string     `json:"name"`            // of the far end
	Vehicle string     `json:"vehicle"`
	Flight  float64    `json:"flight"` // seconds from pad to pad
	Stand   [2]float64 `json:"stand"`  // and at the port and the far end
	Offset  float64    `json:"offset"` // seconds it leaves the port after the full round
	Port    FerryEnd   `json:"port"`
	Far     FerryEnd   `json:"far"`
}

// FerryEnd is a pad: x and z in the frame of a zone, the port's without one,
// or a pad, from 0, of the station with the id Station.
// Yaw turns the nose from +Z towards +X.
// Height is that of a deck over the planet's datum.
type FerryEnd struct {
	Zone    string     `json:"zone,omitempty"`
	At      [2]float64 `json:"at,omitempty"`
	Height  float64    `json:"height,omitempty"`
	Yaw     float64    `json:"yaw,omitempty"`
	Pad     *int       `json:"pad,omitempty"`
	Station string     `json:"station,omitempty"`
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
	if st := reg.StationOf(f); st == nil || *f.Far.Pad < 0 || *f.Far.Pad >= len(st.Pads) {
		return fmt.Errorf("%s has no station %q with pad %d", f.Planet(), f.Far.Station, *f.Far.Pad)
	}
	return nil
}

// Planet is the id of the place its port is in.
func (f *Ferry) Planet() string {
	if f.Place == "" {
		return "haven"
	}
	return f.Place
}

// StationOf is the station f flies to, over the planet of its port; nil for a
// line between two places on the ground.
func (reg *Registry) StationOf(f *Ferry) *Station {
	p := reg.PlaceByID(f.Planet())
	if f.Far.Pad == nil || p == nil {
		return nil
	}
	for _, st := range p.Stations {
		if st.ID == f.Far.Station {
			return st
		}
	}
	return nil
}

// Values of Place.Closed.
const (
	ClosedYet = "closed" // a planet nobody has built yet
	ClosedHot = "hot"    // the sun
)

// Station is an orbital station (docs/SERVER-MESH.md "The station"): one flat
// deck in a hangar. Pos is the middle of its floor in the place's coordinates;
// everything else is relative to it, in metres: x to the east, y up from the
// planet's centre and z to the north (terrain.Tangent).
type Station struct {
	ID   string `json:"id"`
	Name string `json:"name"`
	// Faction is whose it is and how it looks: compact, league or assembly,
	// nobody's without one.
	Faction string     `json:"faction,omitempty"`
	Pos     [3]float64 `json:"pos"`
	// Hull names the row of system.json `hulls` that has the rest of these.
	Hull   string     `json:"hull,omitempty"`
	Half   [2]float64 `json:"half"`   // the floor's half size, x and z
	Height float64    `json:"height"` // of the hangar: air and weight end there
	// Floors are more deck beside the hangar's, at its height: middle x and z,
	// half size x and z. One walks over where they overlap.
	Floors [][4]float64 `json:"floors,omitempty"`
	// Pieces are models of the kit `home` (docs/INTERPLANETARY.md "What is
	// drawn"): the client draws them, and their solids are here too.
	Pieces []StationPiece `json:"pieces,omitempty"`
	// Model is what the client draws as the hull, where it is not its faction's
	// own station; one with a `links` piece has its rear wall from that.
	Model string `json:"model,omitempty"`
	// Lights are for the client alone: x, y, z, range and energy.
	Lights [][5]float64 `json:"lights,omitempty"`
	// Boards say when the shuttle leaves here and on the ground, for the client
	// alone: x, y, z, the yaw they look towards and how wide they are.
	Boards [][5]float64 `json:"boards,omitempty"`
	// People are the residents who work here, in the station's frame.
	People []ZoneEntity `json:"people,omitempty"`
	Arrive [2]float64   `json:"arrive"`           // where a body without a ship stands, x and z
	Pads   [][2]float64 `json:"pads"`             // where ships are parked, x and z, nose to +Z
	Solids [][6]float64 `json:"solids,omitempty"` // boxes: middle, half size
	// Kiosks make it a port (Port): its pads but the shuttle's have a lift.
	Kiosks []PortSpot `json:"kiosks,omitempty"`

	kit Kit
}

// StationPiece is a model in the station's frame, at rest. Yaw is in degrees from +Z towards +X.
type StationPiece struct {
	Name  string     `json:"name"` // which of them it is, for whoever moves it
	Asset string     `json:"asset"`
	At    [3]float64 `json:"at"`
	Yaw   float64    `json:"yaw,omitempty"`
}

// hull is a row of system.json `hulls`: what a station is like, wherever it is.
// One with Like takes what it does not have itself from that row; Instead then
// replaces solids of it: the first of each is the one that goes, the rest come.
type hull struct {
	Like    string         `json:"like,omitempty"`
	Instead [][][6]float64 `json:"instead,omitempty"`
	Station
}

// dress gives s the shape of the hull it names.
func (s *Station) dress(hulls map[string]hull) error {
	seen := map[string]bool{}
	var instead [][][6]float64
	for name := s.Hull; name != ""; {
		h, ok := hulls[name]
		if !ok || seen[name] {
			return fmt.Errorf("%s: no hull %q, or it is like itself", s.ID, name)
		}
		seen[name] = true
		if s.Height == 0 {
			s.Half, s.Height, s.Arrive = h.Half, h.Height, h.Arrive
		}
		if s.Pads == nil {
			s.Pads = h.Pads
		}
		if s.Kiosks == nil {
			s.Kiosks = h.Kiosks
		}
		if s.Solids == nil {
			s.Solids = h.Solids
		}
		if s.Floors == nil {
			s.Floors = h.Floors
		}
		if s.Pieces == nil {
			s.Pieces = h.Pieces
		}
		if s.Lights == nil {
			s.Lights = h.Lights
		}
		if s.Boards == nil {
			s.Boards = h.Boards
		}
		if s.People == nil {
			s.People = h.People
		}
		if s.Model == "" {
			s.Model = h.Model
		}
		instead = append(instead, h.Instead...)
		name = h.Like
	}
	for _, swap := range instead {
		i := slices.Index(s.Solids, swap[0])
		if i < 0 {
			return fmt.Errorf("%s: no solid %v to replace", s.ID, swap[0])
		}
		s.Solids = append(slices.Delete(slices.Clone(s.Solids), i, i+1), swap[1:]...)
	}
	return nil
}

// Deck is its floor.
func (s *Station) Deck() terrain.Deck {
	return terrain.NewDeck(s.Pos, s.Half[0], s.Half[1], s.Height, s.Floors...)
}

// Colliders is what stops ships, bodies and shots in it.
func (s *Station) Colliders() []protocol.Collider {
	out := make([]protocol.Collider, len(s.Solids))
	east, up, north := terrain.Tangent(s.Pos)
	q := quatFromBasis(east, up, north)
	for i, b := range s.Solids {
		at := s.At(b[0], b[1], b[2])
		out[i] = protocol.Collider{Kind: protocol.ColliderBox, Quat: [4]float32{float32(q[0]), float32(q[1]), float32(q[2]), float32(q[3])},
			Center: [3]float32{float32(at[0]), float32(at[1]), float32(at[2])},
			Half:   [3]float32{float32(b[3]), float32(b[4]), float32(b[5])}}
	}
	for _, p := range s.Pieces {
		half := p.Yaw * math.Pi / 360
		turned := Piece{Asset: p.Asset}
		for _, r := range s.kit[p.Asset].Solids {
			turned.Solids = append(turned.Solids, solidOf(r))
		}
		cs, _ := turned.stand(s.At(p.At[0], p.At[1], p.At[2]), quatMul(q, quat{0, math.Sin(half), 0, math.Cos(half)}))
		out = append(out, cs...)
	}
	return out
}

// At is a point of it in the place's coordinates.
func (s *Station) At(x, y, z float64) terrain.Vec {
	east, up, north := terrain.Tangent(s.Pos)
	return terrain.Vec(s.Pos).Add(east.Scale(x)).Add(up.Scale(y)).Add(north.Scale(z))
}

// Residents are its people as they start out.
func (s *Station) Residents() ([]Placement, error) {
	at := func(p [3]float64) [3]float64 { return [3]float64(s.At(p[0], p[1], p[2])) }
	east, up, north := terrain.Tangent(s.Pos)
	frame := quatFromBasis(east, up, north)
	var out []Placement
	for _, e := range s.People {
		p := Placement{Type: "npc", Def: e.Def, Pos: at(e.Pos), Floor: s.Pos}
		sin, cos := math.Sincos(e.Yaw * math.Pi / 360)
		p.Quat = [4]float64(quatMul(frame, quat{0, sin, 0, cos}))
		for _, stop := range e.Route {
			p.Route = append(p.Route, at(stop))
		}
		var err error
		if p.Jobs, err = e.jobs(at); err != nil {
			return nil, fmt.Errorf("%s: %w", s.ID, err)
		}
		out = append(out, p)
	}
	return out, nil
}

// check is of a station in a place with that radius.
func (s *Station) check(radius float64) error {
	switch {
	case s.ID == "" || s.Name == "":
		return errors.New("a station without id or name")
	case terrain.Vec(s.Pos).Len() < radius+500:
		return fmt.Errorf("%s: too low, at %v", s.ID, s.Pos)
	case s.Half[0] <= 0 || s.Half[1] <= 0 || s.Height < 5 || len(s.Pads) == 0:
		return fmt.Errorf("%s: no room", s.ID)
	}
	for _, p := range append([][2]float64{s.Arrive}, s.Pads...) {
		if math.Abs(p[0]) > s.Half[0] || math.Abs(p[1]) > s.Half[1] {
			return fmt.Errorf("%s: %v is not on the deck", s.ID, p)
		}
	}
	for _, f := range s.Floors {
		if f[2] <= 0 || f[3] <= 0 {
			return fmt.Errorf("%s: a floor without size: %v", s.ID, f)
		}
	}
	for _, p := range s.Pieces {
		if _, ok := s.kit[p.Asset]; !ok {
			return fmt.Errorf("%s: no solids of %q: run node tools/solids.mjs --write in art/", s.ID, p.Asset)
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

// loadSystem reads system.json; a world without one is alone. kit is what is
// solid of the pieces its stations are made of.
func loadSystem(fsys fs.FS, kit Kit) ([]Place, []Ferry, []Port, error) {
	raw, err := fs.ReadFile(fsys, "system.json")
	if errors.Is(err, fs.ErrNotExist) {
		return nil, nil, nil, nil
	}
	if err != nil {
		return nil, nil, nil, fmt.Errorf("defs: read system.json: %w", err)
	}
	var f struct {
		Hulls   map[string]hull `json:"hulls"`
		Places  []Place         `json:"places"`
		Ferries []Ferry         `json:"ferries"`
		Ports   []Port          `json:"ports"` // on the ground
	}
	if err := json.Unmarshal(raw, &f); err != nil {
		return nil, nil, nil, fmt.Errorf("defs: parse system.json: %w", err)
	}
	seen, spaces := map[string]bool{}, 0
	for _, p := range f.Places {
		if p.ID == "" || seen[p.ID] {
			return nil, nil, nil, fmt.Errorf("defs: system.json: place %q is unnamed or there twice", p.ID)
		}
		seen[p.ID] = true
		if p.Year != nil {
			if err := p.Year.check(); err != nil || !p.Space() {
				return nil, nil, nil, fmt.Errorf("defs: system.json: %s has no such year: %w", p.ID, cmp.Or(err, errors.New("open space has it for all")))
			}
		}
		if p.Day != nil {
			if err := p.Day.check(); err != nil || p.Space() {
				return nil, nil, nil, fmt.Errorf("defs: system.json: %s has no such day: %w", p.ID, cmp.Or(err, errors.New("it is space")))
			}
		}
		if p.Space() {
			spaces++
			if p.Closed != "" {
				return nil, nil, nil, fmt.Errorf("defs: system.json: %s is space and closed", p.ID)
			}
		} else if p.Closed != "" {
			if p.Closed != ClosedYet && p.Closed != ClosedHot {
				return nil, nil, nil, fmt.Errorf("defs: system.json: %s: closed %q is no reason", p.ID, p.Closed)
			}
			if p.Enter <= p.Radius || p.Leave != 0 {
				return nil, nil, nil, fmt.Errorf("defs: system.json: %s: closed, want radius < enter and no leave", p.ID)
			}
		} else if p.Enter <= p.Radius || p.Leave <= p.Enter {
			return nil, nil, nil, fmt.Errorf("defs: system.json: %s: want radius < enter < leave", p.ID)
		}
		for _, st := range p.Stations {
			st.kit = kit
			if err := st.dress(f.Hulls); err != nil {
				return nil, nil, nil, fmt.Errorf("defs: system.json: %w", err)
			}
			if p.Space() && len(st.Pieces) > 0 {
				return nil, nil, nil, fmt.Errorf("defs: system.json: %s: pieces in open space, whose colliders are not sent", st.ID)
			}
			if err := st.check(p.Radius); err != nil {
				return nil, nil, nil, fmt.Errorf("defs: system.json: %w", err)
			}
			if r := terrain.Vec(st.Pos).Len(); seen[st.ID] || !p.Space() && r+100 > p.Enter {
				return nil, nil, nil, fmt.Errorf("defs: system.json: %s is there twice, or reaches over %s's border", st.ID, p.ID)
			}
			seen[st.ID] = true
		}
	}
	if spaces != 1 {
		return nil, nil, nil, fmt.Errorf("defs: system.json: %d places are space, want one", spaces)
	}
	ports, err := makePorts(f.Ports, f.Places, f.Ferries)
	return f.Places, f.Ferries, ports, err
}
