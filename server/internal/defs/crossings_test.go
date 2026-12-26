package defs

import (
	"encoding/json"
	"io/fs"
	"math"
	"slices"
	"strings"
	"testing"

	"space-adventure/server/data"
	"space-adventure/server/internal/frontier"
	"space-adventure/server/internal/terrain"
)

// On foot through the nine crossings, in metres east and north of the node, and up where a
// way goes over or under another: the first three of each end at its capture point, one of
// them over a roof, an upper floor or below. The last is the way round.
var ways = map[string][][][]float64{
	"X0": {
		{{-45, 9}, {-19, 15}, {-13, 20}, {-6, 32.4}, {0, 32.4}, {0, 38, 10.2}, {0, 40.4, 10.2}, {0, 45.5, 10.2}, {0.6, 46.6, 10.2}},                                                                            // up the south stair
		{{54, -11}, {38, -4}, {34, 4}, {33, 20}, {27, 44}, {22, 62}, {10, 66}, {-3, 66}, {-3, 56.4, 10.2}, {-0.2, 55.6, 10.2}, {0.4, 51.4, 10.2}, {2, 50, 10.2}, {2, 47.4, 10.2}, {0.6, 46.6, 10.2}},           // round the back
		{{-36, 48}, {-24, 50}, {-14, 49.4}, {-9, 49.5}, {-3.5, 49.4, 7.1}, {-1.6, 49, 7.1}, {-1.6, 44.4, 7.1}, {-3.5, 44.4, 7.1}, {-3.5, 50.4, 10.2}, {-1.6, 50.8, 10.2}, {-1.4, 48, 10.2}, {0.6, 46.6, 10.2}}, // through the cable room and the hatch
		{{-150, -68}, {-138, -76}, {-122, -78}, {-104, -75}, {-92, -73.8, -5.5}, {-78, -76}, {-64, -78}, {-50, -80}, {-36, -76}, {-14, -71}, {1, -72}, {17, -83}, {4, -105}},                                   // through the ice
	},
	"X1": {
		{{70, 0}, {90, 0}, {96, 9}, {105, 13}, {108, 22}, {113, 33}, {113, 38}, {113, 41.6}, {117.6, 41.8}, {117.6, 44.2}},                                                                                 // the front door, from the bridge
		{{150, 60}, {136, 58}, {124, 55}, {110, 54}, {110, 50}, {113.2, 46.2}, {117.6, 46.2}, {117.6, 44.2}},                                                                                               // the back door, from the trail
		{{100, 30}, {104.9, 36}, {104.9, 41}, {104.9, 47, 3.6}, {106, 48.4, 3.6}, {112, 48.6, 3.6}, {118.2, 50.7, 3.6}, {124.8, 50.7, 0.1}, {124.9, 49.2, 0.1}, {122, 48.4}, {117.6, 46.2}, {117.6, 44.2}}, // the loft, over the outside stair
		{{-118, -6}, {-114, -11}, {-104, -15}, {-93, -15.6}, {-85, -15.4}, {-85, -12, -3.4}, {-80.8, -9, -3.4}, {-79.8, -5.8, -3.4}, {-81, -5.9, -3.4}, {-60, -5.75, -3.4}, {0, -5.75, -3.4}, {60, -5.75, -3.4}, {81, -5.9, -3.4}, {79.8, -5.8, -3.4}, {80.8, -9, -3.4}, {85, -12, -3.4}, {85, -15.4}, {93, -15.6}, {104, -15}, {114, -12}, {118, -6}}, // under the bridge
	},
	"X2": {
		{{-126, 38}, {-136, 50}, {-134, 62}, {-124, 67.4}, {-124, 73}, {-124.7, 73.6}},
		{{-104, 74}, {-110, 88}, {-119, 88}, {-120.6, 83.9}, {-121.4, 82}, {-124.6, 78.6}, {-124.7, 73.6}},
		{{-136, 50}, {-134, 62}, {-132.4, 70}, {-132.4, 77.6, 16.5}, {-131, 78.2, 16.5}, {-127, 78.6, 16.5}, {-125.7, 78, 16.5}, {-125.7, 76.2, 16.5}, {-119.3, 76.2, 13.1}, {-119.2, 75}, {-120.8, 74.6}, {-124.7, 73.6}},
		{{36, -56}, {40, -43}, {41.2, -36}, {41.2, -19}, {41, -10}, {34, 7}},
		{{10, -56}, {12, -34}, {9, -14}, {0, 5}},
	},
}

func TestCrossingsOnFoot(t *testing.T) {
	reg, err := LoadPlanet("frontier")
	if err != nil {
		t.Fatal(err)
	}
	field := BuildTerrain(reg)
	plan, err := frontier.Load(data.Frontier())
	if err != nil {
		t.Fatal(err)
	}
	for id, routes := range ways {
		var site struct {
			People []struct {
				Def                 string
				East, North, Height float64
			}
			Marks []struct {
				ID                  string
				East, North, Height float64
			}
		}
		raw, err := fs.ReadFile(data.Frontier(), "sites/"+id+".json")
		if err != nil {
			t.Fatal(err)
		}
		if err := json.Unmarshal(raw, &site); err != nil {
			t.Fatal(err)
		}
		zone := reg.Zones[strings.ToLower(id)]
		cs, _, _, err := ComposeZone(zone, func(d [3]float64) float64 { return field.SampleRadius(terrain.Vec(d)) })
		if err != nil {
			t.Fatal(err)
		}
		bridges, _, err := ComposeBridges(reg, field)
		if err != nil {
			t.Fatal(err)
		}
		g := newGrid(append(cs, bridges...))
		n := plan.Nodes[slices.IndexFunc(plan.Nodes, func(n frontier.Node) bool { return n.ID == id })]
		frame, sea := frontier.FrameAt(frontier.Dir(n.Lon, n.Lat), n.Height), field.Datum()+n.Height
		// floor is what a body stands on there that comes from height h, and what is over it.
		floor := func(e, no, h float64) (f, over float64) {
			d := frame.At(e, no)
			f, over = field.SampleRadius(d)-sea, math.Inf(1)
			at := d.Scale(sea)
			var hit [][2]float64
			for _, c := range g[cube(d.Scale(sea+h+1))] {
				if lo, hi, ok := pierce(c, at, d); ok {
					hit = append(hit, [2]float64{lo, hi})
					if hi < h+.46 {
						f = max(f, hi)
					}
				}
			}
			for _, q := range hit {
				if q[1] > f+.02 && q[0] < over && q[1] > h+.46 {
					over = q[0]
				}
			}
			return f, over - f
		}
	next:
		for k, r := range routes {
			h, _ := floor(r[0][0], r[0][1], 1)
			if len(r[0]) > 2 {
				h = r[0][2]
			}
			for i := 0; i+1 < len(r); i++ {
				a, b := r[i], r[i+1]
				long := math.Hypot(b[0]-a[0], b[1]-a[1])
				for s := 0.; s < long; s += .2 {
					e, no := a[0]+(b[0]-a[0])*s/long, a[1]+(b[1]-a[1])*s/long
					f, room := floor(e, no, h)
					if f < h-1.2 {
						t.Errorf("%s way %d: a drop of %.2f m at %.1f %.1f, %.1f up", id, k, h-f, e, no, h)
						continue next
					}
					if room < 1.85 {
						t.Errorf("%s way %d: only %.2f m of room at %.1f %.1f, %.1f up", id, k, room, e, no, f)
						continue next
					}
					for _, q := range [][2]float64{{.3, 0}, {-.3, 0}, {0, .3}, {0, -.3}} {
						if _, room := floor(e+q[0], no+q[1], f+.1); room < 1.6 {
							t.Errorf("%s way %d: too narrow at %.1f %.1f, %.1f up", id, k, e, no, f)
							continue next
						}
					}
					if water := field.Fine.WaterAt(frame.At(e, no)) - sea; water-f > 1 {
						t.Errorf("%s way %d: %.1f m of water at %.1f %.1f", id, k, water-f, e, no)
						continue next
					}
					h = f
				}
				if len(b) > 2 && math.Abs(h-b[2]) > .5 {
					t.Errorf("%s way %d: %.2f m up at %v", id, k, h, b)
					continue next
				}
			}
			t.Logf("%s way %d: goes", id, k)
		}
		for _, m := range site.Marks {
			if f, _ := floor(m.East, m.North, m.Height); m.Height != 0 && math.Abs(f-m.Height) > .3 {
				t.Errorf("%s: %s is %.2f m over the floor", id, m.ID, m.Height-f)
			}
			for k := range 3 {
				if end := routes[k][len(routes[k])-1]; m.ID == "capture" && math.Hypot(end[0]-m.East, end[1]-m.North) > 1.5 {
					t.Errorf("%s: way %d does not end at the capture point", id, k)
				}
			}
		}
		for _, p := range site.People {
			if f, room := floor(p.East, p.North, p.Height+.2); math.Abs(f-p.Height) > .45 || room < 1.8 {
				t.Errorf("%s: %s at %.1f %.1f stands %.2f m over the floor, with %.1f m of room", id, p.Def, p.East, p.North, p.Height-f, room)
			}
		}
	}
}
