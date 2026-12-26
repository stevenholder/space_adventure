package defs

import (
	"bytes"
	"math"
	"regexp"
	"testing"

	"space-adventure/server/internal/terrain"
)

// The planets beside Haven (docs/WORLDS.md): each loads, stands on level ground
// and has its stations and shuttle lines.
func TestWorlds(t *testing.T) {
	haven, err := Load()
	if err != nil {
		t.Fatal(err)
	}
	shared, err := haven.MeshData()
	if err != nil {
		t.Fatal(err)
	}
	for _, id := range Worlds {
		t.Run(id, func(t *testing.T) {
			reg, err := LoadPlanet(id)
			if err != nil {
				t.Fatal(err)
			}
			if data, err := reg.MeshData(); err != nil || id != "frontier" && !bytes.Equal(data, shared) { // it has a system of its own until it takes conflict's place
				t.Errorf("its host would not agree with Haven's on the definitions: %v", err)
			}
			place := reg.PlaceByID(id)
			sites := 1
			if id == "conflict" || id == "frontier" {
				sites = 3
			}
			if len(place.Stations) != sites || len(reg.Zones) != sites && id != "frontier" || len(reg.Ferries) != sites {
				t.Fatalf("%d stations, %d zones, %d lines, want %d of each", len(place.Stations), len(reg.Zones), len(reg.Ferries), sites)
			}
			field := BuildTerrain(reg)
			for i := range reg.Ferries {
				f := &reg.Ferries[i]
				_, st := reg.StationOf(f)
				zone, ok := reg.Zones[f.Port.Zone]
				if st == nil || !ok {
					t.Fatalf("%s goes from %q to %v", f.ID, f.Port.Zone, st)
				}
				if d := terrain.Normalize(st.Pos).Dot(terrain.Normalize(zone.OriginDir)); d < 1-1e-9 {
					t.Errorf("%s is not over %s", st.ID, zone.ID)
				}
				if h := terrain.Vec(st.Pos).Len() - place.Radius; math.Abs(h-1000) > .01 {
					t.Errorf("%s is %.2f m up", st.ID, h)
				}
				cols, ents, props, err := ComposeZone(zone, func(d [3]float64) float64 { return field.SampleRadius(terrain.Vec(d)) })
				if err != nil {
					t.Fatal(err)
				}
				t.Logf("%s: %d colliders, %d entities, %d props", zone.ID, len(cols), len(ents), len(props))
				// Level under everything that stands there.
				level := place.Radius
				if field.Fine != nil {
					level = field.SampleRadius(terrain.Normalize(terrain.Vec(zone.OriginDir)))
				}
				if len(zone.Pieces) > 0 { // a town of a site file has steps and cliffs: nothing in it is buried
					if len(props) != len(zone.Pieces) {
						t.Fatalf("%s: %d props of %d pieces", zone.ID, len(props), len(zone.Pieces))
					}
					rock := regexp.MustCompile(`\.(bluff|crag|crag\w+|rocks|boulders|shrubs?)$`) // stands in the slope
					for i, p := range zone.Pieces {
						if rock.MatchString(p.Asset) {
							continue
						}
						at, top := terrain.Vec{float64(props[i].Pos[0]), float64(props[i].Pos[1]), float64(props[i].Pos[2])}, 0.
						for _, s := range p.Solids {
							top = max(top, s.Center[1]+s.Half[1])
						}
						if over := at.Len() + top - field.SampleRadius(terrain.Normalize(at)); len(p.Solids) > 0 && over < -.5 {
							t.Errorf("%s: the top of %s is %.1f m under the ground", zone.ID, p.Asset, -over)
						}
					}
					continue
				}
				for _, p := range props[:len(zone.Props)] { // a yard stands on its own plane: yard_test.go
					at := terrain.Vec{float64(p.Pos[0]), float64(p.Pos[1]), float64(p.Pos[2])}
					if math.Abs(at.Len()-level) > .06 {
						t.Fatalf("%s stands %.2f m off the level", p.Asset, at.Len()-level)
					}
				}
				for _, e := range zone.Entities {
					for _, at := range append([][3]float64{e.Pos}, e.Route...) {
						for _, c := range zone.Colliders {
							s, k := math.Sincos(c.Yaw * math.Pi / 180)
							dx, dz := at[0]-c.Pos[0], at[2]-c.Pos[2]
							x, z := dx*k-dz*s, dx*s+dz*k
							if c.Pos[1]-c.Half[1] < 1.7 && c.Pos[1]+c.Half[1] > .3 && math.Abs(x) < c.Half[0]+.4 && math.Abs(z) < c.Half[2]+.4 {
								t.Errorf("%s: %s stands at %v in the box at %v", zone.ID, e.Def, at, c.Pos)
							}
						}
					}
				}
			}
			for i, a := range place.Stations {
				for _, b := range place.Stations[:i] {
					if c := terrain.Normalize(a.Pos).Dot(terrain.Normalize(b.Pos)); math.Abs(c+.5) > 1e-6 {
						t.Errorf("%s and %s are not a third of the way round from one another: cos %.4f", a.ID, b.ID, c)
					}
				}
				for _, pad := range append([][2]float64{a.Arrive}, a.Pads...) {
					for _, b := range a.Solids {
						if math.Abs(pad[0]-b[0]) < b[3]+1.5 && math.Abs(pad[1]-b[2]) < b[5]+1.5 && b[1]+b[4] > 0 && b[1]-b[4] < 4 {
							t.Errorf("%s: %v stands in a wall", a.ID, pad)
						}
					}
				}
			}
		})
	}
}
