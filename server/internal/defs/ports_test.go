package defs

import (
	"cmp"
	"math"
	"slices"
	"testing"
)

func TestPorts(t *testing.T) {
	for _, world := range append([]string{"haven"}, Worlds...) {
		reg, err := LoadPlanet(world)
		if err != nil {
			t.Fatal(err)
		}
		want := map[string][]int{"haven.port": {1, 2, 3, 4}, "haven.breakwater": {1}, "haven.kiln": {1}, "haven.canopy": {1}}
		for _, id := range []string{"space.haven-station", "tidemark.station", "cinderbank.station", "ilex.station", "conflict.compact", "conflict.league", "conflict.assembly"} {
			want[id] = []int{1, 3, 4, 5} // 2 is the shuttle's
		}
		if len(reg.Ports) != len(want) {
			t.Errorf("%s: %d ports, want %d", world, len(reg.Ports), len(want))
		}
		for _, p := range reg.Ports {
			if got := p.Pads; len(got) != len(want[p.ID]) {
				t.Errorf("%s: %s has %d pads", world, p.ID, len(got))
			} else {
				for i, pad := range got {
					if pad.No != want[p.ID][i] {
						t.Errorf("%s: %s: pad %d is number %d", world, p.ID, i, pad.No)
					}
				}
			}
			if main := p.ID == "haven.port" || p.ID == "space.haven-station"; p.Main != main {
				t.Errorf("%s: %s: main is %v", world, p.ID, p.Main)
			}
			for _, k := range p.Kiosks {
				if !kioskStands(reg, p, k) {
					t.Errorf("%s: %s: nothing solid at the kiosk at %v, or no prop", world, p.ID, k.At)
				}
			}
			for i, a := range p.Pads {
				for _, b := range p.Pads[:i] {
					if math.Abs(a.At[0]-b.At[0]) < 2*LiftHalfX && math.Abs(a.At[1]-b.At[1]) < 2*LiftHalfZ {
						t.Errorf("%s: %s: the lifts of %d and %d are in one another", world, p.ID, a.No, b.No)
					}
				}
				for _, k := range p.Kiosks {
					if d := math.Hypot(a.At[0]-k.At[0], a.At[1]-k.At[1]); d > PortReach-10 {
						t.Errorf("%s: %s: pad %d is %.0f m from a kiosk", world, p.ID, a.No, d)
					}
				}
			}
		}
		// Everything a player can own goes through the opening.
		for id, v := range reg.Vehicles {
			if h := v.Hull.Box.Half; v.Crew == 0 && (h[0] > LiftHalfX-.2 || h[2] > LiftHalfZ-.2) {
				t.Errorf("%s: %s is larger than the lift: %v", world, id, h)
			}
		}
	}
}

// kioskStands: one can walk against the kiosk, and on the ground the zone draws
// it, there and turned that way. A station's is drawn from the port itself.
func kioskStands(reg *Registry, p Port, k PortSpot) bool {
	if p.Station {
		return slices.ContainsFunc(reg.System, func(o Place) bool {
			return slices.ContainsFunc(o.Stations, func(st *Station) bool {
				return st.ID == p.ID && slices.Contains(st.Solids, [6]float64{k.At[0], 1.35, k.At[1], 1, 1.35, .4})
			})
		})
	}
	z, ok := reg.Zones[cmp.Or(p.Zone, "relay")]
	if !ok {
		return true // another world's ground
	}
	drawn := slices.ContainsFunc(z.Props, func(o ZoneProp) bool {
		return o.Asset == "haven.field.kiosk" && o.Pos == [3]float64{k.At[0], k.Height, k.At[1]} && o.Yaw == k.Yaw
	})
	return drawn && slices.ContainsFunc(z.Colliders, func(c ZoneCollider) bool {
		return c.Pos == [3]float64{k.At[0], k.Height + 1.35, k.At[1]}
	})
}

func TestPortsChecked(t *testing.T) {
	places := []Place{{ID: "haven", Radius: 1500}}
	good := Port{ID: "a", Name: "A", Place: "haven", Main: true, Pads: []PortSpot{{No: 1}}, Kiosks: []PortSpot{{}}}
	if _, err := makePorts([]Port{good}, places, nil); err != nil {
		t.Fatal(err)
	}
	for what, bad := range map[string]func(*Port){
		"no pad":        func(p *Port) { p.Pads = nil },
		"no kiosk":      func(p *Port) { p.Kiosks = nil },
		"no number":     func(p *Port) { p.Pads = []PortSpot{{}} },
		"twice":         func(p *Port) { p.Pads = []PortSpot{{No: 1}, {No: 1}} },
		"nowhere":       func(p *Port) { p.Place = "mars" },
		"the same id":   func(p *Port) { p.Main = false },
		"a second main": func(p *Port) { p.ID = "b" },
	} {
		p := good
		bad(&p)
		if _, err := makePorts([]Port{good, p}, places, nil); err == nil {
			t.Errorf("%s: no error", what)
		}
	}
}
