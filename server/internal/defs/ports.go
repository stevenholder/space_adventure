package defs

import (
	"errors"
	"fmt"
	"slices"
)

// Port is a place where vehicles are put away and brought out by a lift
// (docs/HANGARS.md): one on the ground, or a station with a kiosk.
type Port struct {
	ID    string `json:"id"` // a station's is the station's
	Name  string `json:"name"`
	Place string `json:"place"`
	// Main is where what has no port of its own is stored. A place without
	// one puts a towed vehicle down when its owner comes.
	Main bool `json:"main,omitempty"`
	// Zone is whose frame the spots are in, the middle zone's without one.
	Zone    string     `json:"zone,omitempty"`
	Station bool       `json:"station,omitempty"` // they are on its deck
	Pads    []PortSpot `json:"pads"`
	Kiosks  []PortSpot `json:"kiosks"`
}

// PortSpot is x and z in the port's frame, on the floor. Yaw turns the nose of
// a ship, or the front of a kiosk, from +Z towards +X.
type PortSpot struct {
	No     int        `json:"no,omitempty"` // a pad's number, as painted on it
	At     [2]float64 `json:"at"`
	Height float64    `json:"height,omitempty"` // of a deck over the planet's datum
	Yaw    float64    `json:"yaw,omitempty"`
}

// NoPort is what stands for the port of a towed vehicle that none has: it is
// put down when its owner next comes, as what SA_START gives.
const NoPort = "-"

// The opening of a lift's pad, half its size, and how far the ground of a port
// goes from a kiosk.
const (
	LiftHalfX, LiftHalfZ = 4.2, 4.7
	PortReach            = 60.0
)

func (p *Port) check() error {
	if p.ID == "" || p.Name == "" || p.Place == "" {
		return errors.New("needs an id, a name and a place")
	}
	if len(p.Pads) == 0 || len(p.Kiosks) == 0 {
		return errors.New("needs a pad and a kiosk")
	}
	for i, pad := range p.Pads {
		if pad.No < 1 || slices.ContainsFunc(p.Pads[:i], func(o PortSpot) bool { return o.No == pad.No }) {
			return fmt.Errorf("pad number %d is none, or there twice", pad.No)
		}
	}
	return nil
}

// makePorts adds the stations with a kiosk to those on the ground, which
// system.json lists.
func makePorts(ground []Port, places []Place, lines []Ferry) ([]Port, error) {
	out := slices.Clone(ground)
	for _, p := range places {
		for _, st := range p.Stations {
			if len(st.Kiosks) == 0 {
				continue
			}
			port := Port{ID: st.ID, Name: st.Name, Place: p.ID, Main: p.Space(), Station: true, Kiosks: st.Kiosks}
			for i, at := range st.Pads {
				if !slices.ContainsFunc(lines, func(f Ferry) bool {
					return f.Far.Pad != nil && *f.Far.Pad == i && (f.Far.Station == st.ID || f.Far.Station == "" && p.Space())
				}) {
					port.Pads = append(port.Pads, PortSpot{No: i + 1, At: at})
				}
			}
			out = append(out, port)
		}
	}
	seen := map[string]bool{}
	for i := range out {
		p := &out[i]
		err := p.check()
		switch {
		case err != nil:
		case seen[p.ID]:
			err = errors.New("is there twice")
		case !slices.ContainsFunc(places, func(o Place) bool { return o.ID == p.Place }):
			err = fmt.Errorf("is in %q, which is no place", p.Place)
		case p.Main && seen["main "+p.Place]:
			err = fmt.Errorf("is the second main port of %s", p.Place)
		}
		if err != nil {
			return nil, fmt.Errorf("defs: system.json: port %q: %w", p.ID, err)
		}
		seen[p.ID] = true
		seen["main "+p.Place] = seen["main "+p.Place] || p.Main
	}
	return out, nil
}

// PortIn is the port of place that a vehicle with that `port` is stored at (the
// record in docs/HANGARS.md), nil for one that has none.
func (reg *Registry) PortIn(place, port string) *Port {
	var main *Port
	for i := range reg.Ports {
		p := &reg.Ports[i]
		if p.Place != place {
			continue
		}
		if p.ID == port {
			return p
		}
		if p.Main && port != NoPort {
			main = p
		}
	}
	return main
}

// PortsOf is the ports of a place whose zones this world has.
func (reg *Registry) PortsOf(place string) []*Port {
	var out []*Port
	for i := range reg.Ports {
		p := &reg.Ports[i]
		if _, ok := reg.Zones[p.Zone]; p.Place == place && (p.Zone == "" || ok) {
			out = append(out, p)
		}
	}
	return out
}
