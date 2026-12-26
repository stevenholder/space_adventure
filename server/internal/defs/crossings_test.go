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
	"Y0": {
		{{-106, -9}, {-107, -5}, {-113, 8}, {-114, 24}, {-107, 37}, {-97, 40}, {-55, 42}, {-42, 36}, {-40, 30.6}, {-29, 30.6}, {-24, 30.6, 14.1}, {-20, 31.6, 14.1}},
		{{103.5, -2}, {110, 9}, {111, 24}, {104, 36}, {94, 38}, {49, 38}, {10, 41}, {-11, 42}, {-11, 38, 14.1}, {-14, 34, 14.1}, {-20, 31.6, 14.1}},
		{{-23.6, 8}, {-23.6, 17.6, .7}, {-22.5, 18.4, .7}, {-22.5, 23.9, 3.4}, {-24.7, 23.9, 3.4}, {-24.7, 18.4, 6}, {-22.5, 18.4, 6}, {-22.5, 23.9, 8.7}, {-24.7, 23.9, 8.7}, {-24.7, 18.4, 11.3}, {-22.5, 18.4, 11.3}, {-22.5, 24.2, 14.1}, {-23.6, 24.8, 14.1}, {-23.6, 28, 14.1}, {-20, 31.6, 14.1}},
		{{73.4, -14}, {73.4, -21.5, 2.7}, {69.7, -21.6, 2.7}, {69.7, -25, 2.7}, {69.8, -34.8, 2.7}, {75.15, -34.8, 2.7}, {75.15, -28.2, 5.7}, {73.25, -28.2, 5.7}, {73.25, -34.8, 8.8}, {75.15, -34.8, 8.8}, {75.15, -28.2, 11.9}, {73.25, -28.2, 11.9}, {73.25, -34.4, 15}, {70, -35, 15}, {69.6, -38, 15}, {66, -43, 15}, {58, -44}, {49, -44, 14}, {49, -32, 14}, {49, -14, 14}, {49, 8, 14}, {49, 38, 14}},
	},
	"Y1": {
		{{-134, 2}, {-124, -14}, {-112, -14, 32}, {-103, -14, 32}, {-101.6, -14, 32}, {-101.5, -12.95, 32}, {-94.3, -12.95, 28.81}, {-94.3, -15.05, 28.81}, {-101.5, -15.05, 25.62}, {-101.5, -12.95, 25.62}, {-94.3, -12.95, 22.43}, {-94.3, -15.05, 22.43}, {-101.5, -15.05, 19.24}, {-101.5, -12.95, 19.24}, {-94.3, -12.95, 16.05}, {-94.3, -15.05, 16.05}, {-101.5, -15.05, 12.86}, {-101.5, -12.95, 12.86}, {-94.3, -12.95, 9.67}, {-94.3, -15.05, 9.67}, {-101.5, -15.05, 6.48}, {-101.5, -12.95, 6.48}, {-94.3, -12.95, 3.29}, {-94.3, -15.05, 3.29}, {-101.5, -15.05, 0.1}, {-101.5, -12.95, 0.1}, {-94, -13, 0.1}, {-90, -14}, {-86, -14}, {-78, -24}, {-76, -38}, {-75, -54.2}, {-71, -54.2, 0.1}, {-67, -52.6, 0.1}, {-60, -50, 0.1}, {-54, -49.5, 0.1}, {-53.6, -43.8, 0.1}, {-50.6, -43.8, 0.1}, {-48.4, -45.9, 0.1}},
		{{140, -9}, {136, -9}, {126, -12}, {115, -23}, {106, -40}, {99, -62}, {91, -84}, {82, -104}, {70, -92}, {52, -78}, {21, -78}, {14.5, -76}, {15.5, -66}, {20, -64}, {19.5, -62}, {17, -62}, {0, -62, 0.4}, {-18, -62}, {-31, -58}, {-32, -45.5}, {-37, -45.5, 0.1}, {-42, -48.5, 0.1}, {-46, -48, 0.1}, {-46.4, -46, 0.1}, {-48.4, -45.9, 0.1}},
		{{-20, -126}, {-21, -76}, {-31, -58}, {-33, -46}, {-34.8, -46.6}, {-34.8, -53.4, 2.9}, {-36, -54, 2.9}, {-51.4, -54, 2.9}, {-51.4, -49.4, 2.9}, {-51.4, -44.2, 0.1}, {-48.4, -45.9, 0.1}},
		{{-20, 60}, {-14, 40}, {-14, -14}, {-26, -36}, {-48, -34}, {-48, -40, 0.1}, {-48.4, -45.9, 0.1}},
	},
	"Y2": {
		{{-122, 38}, {-110, 40}, {-94, 46}, {-68, 54}, {-46, 36}, {-46, 24}, {-41.52, 17.53}, {-36.25, 16.97, 1.75}, {-36.19, 15.61, 1.75}, {-31.13, 14.93, 1.75}, {-28.75, 14.68, 1.75}, {-27.44, 15.64, 1.75}, {-25.45, 15.43, 1.75}},
		{{102, 44}, {90, 51}, {71, 56}, {44, 46}, {26, 34}, {22, 16}, {21, 2}, {19, -3}, {9, -1.4}, {0, -0.6, 1.1}, {-9, -1.5}, {-18.5, -3.6}, {-19, 4}, {-13.39, 11.55}, {-14.73, 14.11}, {-17.45, 15, 1.75}, {-20.68, 16.84, 1.75}, {-22.87, 17.07, 1.75}, {-25.45, 15.43, 1.75}},
		{{44, -53}, {20, -50}, {14.4, -37}, {11.6, -30}, {7.2, -18.8}, {3.6, -9}, {0, 0}, {-4, 9}, {-7, 18}, {-8.6, 30}, {-14, 30}, {-20, 24}, {-24.75, 21.39}, {-25.13, 17.81, 1.75}, {-25.45, 15.43, 1.75}},
		{{-60, -16}, {-56, -34}, {-44, -53}, {-20, -52}, {4, -52}, {36, -53}, {52, -34}, {62, -14}},
	},
}

func TestCrossingsOnFoot(t *testing.T) {
	reg, err := LoadPlanet("conflict")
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
