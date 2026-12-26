package server

import (
	"math"
	"slices"
	"strings"
	"testing"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// homePier is where the pier of a home station is: x of its lane, and which way
// is away from the station. docs/INTERPLANETARY.md "What is drawn".
type homePier struct {
	s    *Server
	st   *defs.Station
	x    float64
	side float64
}

// homePiers are those that are built.
func homePiers(t *testing.T) []homePier {
	var out []homePier
	for id, x := range map[string]float64{"tidemark": 124, "cinderbank": -140} {
		s, err := NewPlanet(id)
		if err != nil {
			t.Fatal(err)
		}
		s.solidIndex = sim.NewSolids(s.solid)
		out = append(out, homePier{s: s, st: s.stations[0], x: x, side: math.Copysign(1, x)})
	}
	return out
}

// local is p in the station's frame.
func (h *homePier) local(p sim.Vec) sim.Vec {
	east, up, north := terrain.Tangent(h.st.Pos)
	d := p.Sub(h.st.Pos)
	return sim.Vec{d.Dot(east), d.Dot(up), d.Dot(north)}
}

// walk goes from where st stands straight towards x, z of the station until it
// is there, or for as long as the way takes and two seconds. It says how near it came.
func (h *homePier) walk(t *testing.T, st *sim.State, x, z float64) float64 {
	t.Helper()
	near := func() float64 { l := h.local(st.Pos); return math.Hypot(l[0]-x, l[2]-z) }
	var buf []protocol.Collider
	for i := int((near()/sim.WalkSpeed + 2) * sim.TickHz); i > 0 && near() > .15; i-- {
		up := terrain.Normalize(st.Pos)
		d := sim.Vec(h.st.At(x, h.local(st.Pos)[1], z)).Sub(st.Pos)
		look := terrain.Normalize(d.Sub(up.Scale(d.Dot(up))))
		buf = h.s.solidIndex.Near(buf[:0], st.Pos)
		sim.Step(st, sim.Input{MoveY: math.Min(1, near()/(sim.WalkSpeed*sim.DT)), Look: look, Colliders: buf}, look, h.s.terrain, sim.DT)
		at := h.local(st.Pos)
		if h.s.terrain.At(st.Pos).Deck == nil || at[1] < -.01 {
			t.Fatalf("on the way to %.0f %.0f it left the deck at %.1f", x, z, at)
		}
		if !h.s.safeAt(st.Pos) {
			t.Fatalf("on the way to %.0f %.0f it is not safe at %.1f", x, z, at)
		}
	}
	return near()
}

// without is the server's solids less those of the station's pieces with these names.
func (h *homePier) without(names ...string) *sim.Solids {
	bare, gone := *h.st, map[protocol.Collider]bool{}
	bare.Pieces = nil
	for _, c := range h.st.Colliders() {
		gone[c] = true
	}
	for _, p := range h.st.Pieces {
		if !slices.Contains(names, p.Name) {
			bare.Pieces = append(bare.Pieces, p)
		}
	}
	for _, c := range bare.Colliders() {
		gone[c] = false
	}
	var left []protocol.Collider
	for _, c := range h.s.solid {
		if !gone[c] {
			left = append(left, c)
		}
	}
	return sim.NewSolids(left)
}

// One walks from where the shuttle lands through either link, into each room of the public hall and back, but not over the
// bridge: that is the crew's. With its gate and the pier's door open one would walk to the pier.
func TestPierHall(t *testing.T) {
	for _, h := range homePiers(t) {
		t.Run(h.st.ID, func(t *testing.T) {
			st := h.s.onDeck(h.st, h.st.Arrive)
			pass := func(way ...[2]float64) {
				t.Helper()
				for _, w := range way {
					if d := h.walk(t, &st, w[0], w[1]); d > .2 {
						t.Fatalf("no way to %.1f: it stops %.1f m short at %.1f", w, d, h.local(st.Pos))
					}
					if y := h.local(st.Pos)[1]; !st.Grounded || math.Abs(y) > .06 {
						t.Errorf("at %.1f it stands at %.2f", w, y)
					}
				}
			}
			pass([2]float64{-12, -21}, [2]float64{-12, -46}, [2]float64{-12, -74})
			for _, x := range []float64{-24, 0, 24} {
				for _, k := range []float64{1, -1} { // the public side, the quiet one
					pass([2]float64{x, -79 + k*3}, [2]float64{x, -79 + k*7})
					switch {
					case k > 0 && x < 0:
						pass([2]float64{x, -52}, [2]float64{x, -72}) // between the counters
					case k > 0 && x == 0:
						pass([2]float64{x, -70}, [2]float64{x + 1, -65}, [2]float64{x - 1, -65}, [2]float64{x, -72})
					case k > 0:
						pass([2]float64{x - 3.8, -71}, [2]float64{x - 3.8, -52}, [2]float64{x - 3.8, -71}) // round the slings, past the boat
					case x == 0:
						pass([2]float64{x - 4.2, -89}, [2]float64{x - 4.2, -108.6}, [2]float64{x - 4.2, -89})
					default: // past the four berths
						pass([2]float64{x + 2.2, -89}, [2]float64{x + 2.2, -106}, [2]float64{x + 2.2, -89})
					}
					pass([2]float64{x, -79 + k*7}, [2]float64{x, -79 + k*3})
				}
			}
			k := h.side
			pass([2]float64{k * 35.8, -79}, [2]float64{k * 35.6, -73}, [2]float64{k * 34.9, -46.5}, [2]float64{k * 12, -46.5}, [2]float64{k * -34.9, -46.5}, // the gallery round it
				[2]float64{k * -34.9, -79}, [2]float64{k * -34.9, -111.5}, [2]float64{k * 34.9, -111.5}, [2]float64{k * 35.6, -85}, [2]float64{k * 35.8, -79})
			if h.walk(t, &st, k*60, -79); k*h.local(st.Pos)[0] > 38 {
				t.Errorf("one gets on the crew's bridge, to %.1f", h.local(st.Pos))
			}
			solids := h.s.solidIndex
			h.s.solidIndex = h.without("door.bridge", "door.crew")
			pass([2]float64{h.x - k*20, -79}, [2]float64{h.x, -79}, [2]float64{h.x - k*20, -79}, [2]float64{k * 33, -79})
			h.s.solidIndex = solids
			pass([2]float64{12, -79}, [2]float64{12, -46}, [2]float64{12, -21}, h.st.Arrive)
			// Nobody gets off: at every edge of the hall and the links, had they no walls.
			h.s.solidIndex = sim.NewSolids(nil)
			defer func() { h.s.solidIndex = solids }()
			for _, w := range [][4]float64{{0, -79, -60, -79}, {0, -79, 0, -130}, {24, -61, 24, -30}, {-24, -61, -24, -30}, {12, -34, 20, -34}, {-12, -34, -4, -34}} {
				st := h.s.onDeck(h.st, [2]float64{w[0], w[1]})
				h.walk(t, &st, w[2], w[3])
				if p := h.local(st.Pos); !st.Grounded || math.Abs(p[1]) > .01 {
					t.Errorf("off the edge at %.0f: it is at %.1f", w, p)
				}
			}
		})
	}
}

// One walks all over a home station's pier, and out of it nowhere: not through
// the shut mouths, and not over the edge where the shuttle or the freighter lies.
func TestPierWalk(t *testing.T) {
	for _, h := range homePiers(t) {
		t.Run(h.st.ID, func(t *testing.T) {
			at := func(u, z float64) (float64, float64) { return h.x + h.side*u, z }
			st := h.s.onDeck(h.st, [2]float64{h.x, -60})
			// u is metres from the lane away from the station, then z, and the height one ends at.
			for _, w := range [][3]float64{
				{0, -46.5}, {0, -127.5}, {5, -87}, // the lane from one mouth to the other
				{11, -85}, {11.3, -48}, {11.3, -127}, // along the banks
				{18, -124}, {18, -50}, {20, -58}, {12, -58}, // through the lots' places and between their rows
				{29, -58}, {29, -122}, {29, -58}, {11, -58}, // before the racks at the wall
				{0, -70}, {0, -54}, {-14, -54}, {-22, -50}, {-29, -58}, {-14, -54}, {0, -54}, // the hold, by its gate
				{0, -71}, {-20, -72.6}, {0, -72.6}, // beside it
				{0, -79}, {-20, -79}, {-30, -79}, {-10, -79}, // the tally clerks and the crew's door
				{-11, -87}, {-26.5, -87}, {-26.5, -84.8}, {-17, -84.8, 3.8}, // round to the flight, up
				{-14.5, -83, 3.8}, {-15, -76.1, 3.8}, {-22, -76.1, 3.8}, {-24, -79, 3.8}, // the gallery, the controller's room
				{-22, -76.1, 3.8}, {-15, -76.1, 3.8}, {-14.5, -83, 3.8}, {-17, -84.8, 3.8}, {-26.5, -84.8}, // and down
				{-26.5, -87}, {0, -109}, {-20, -109}, {-28, -122}, {-28, -95}, {0, -109}, // the heavy bay
			} {
				x, z := at(w[0], w[1])
				if d := h.walk(t, &st, x, z); d > .2 {
					t.Fatalf("no way to u %.1f z %.1f: it stops %.1f m short at %.1f", w[0], w[1], d, h.local(st.Pos))
				}
				if y := h.local(st.Pos)[1]; !st.Grounded || math.Abs(y-w[2]) > .06 {
					t.Errorf("at u %.1f z %.1f it stands at %.2f, want %.2f", w[0], w[1], y, w[2])
				}
			}
			// Out: the lift's mouth, the freighter's, each wall.
			for _, w := range [][2]float64{{0, -10}, {0, -160}, {60, -58}, {60, -114}, {-60, -58}, {-60, -114}} {
				from := math.Max(-110, math.Min(-60, w[1]))
				x, z := at(0, from)
				if d := h.walk(t, &st, x, z); d > .2 {
					t.Fatalf("not back in the lane: %.1f m short", d)
				}
				x, z = at(w[0], w[1])
				if d := h.walk(t, &st, x, z); d < 5 {
					t.Errorf("one gets out to u %.0f z %.0f", w[0], w[1])
				}
				if p := h.local(st.Pos); math.Abs(p[0]-h.x) > 32 || p[2] > -44 || p[2] < -130 {
					t.Errorf("towards u %.0f z %.0f it stands outside, at %.1f", w[0], w[1], p)
				}
				x, z = at(0, from)
				h.walk(t, &st, x, z)
			}
			// And if the gates were gone, the edge of the deck holds.
			solids := h.s.solidIndex
			h.s.solidIndex = sim.NewSolids(nil)
			defer func() { h.s.solidIndex = solids }()
			for _, w := range [][2]float64{{0, -10}, {0, -160}, {60, -87}, {-60, -87}} {
				st := h.s.onDeck(h.st, [2]float64{h.x, -87})
				x, z := at(w[0], w[1])
				h.walk(t, &st, x, z)
				if p := h.local(st.Pos); !st.Grounded || math.Abs(p[1]) > .01 {
					t.Errorf("off the edge towards u %.0f z %.0f: it is at %.1f", w[0], w[1], p)
				}
			}
		})
	}
}

// What the shuttle, the freighter and a cradle need is free: of everything solid,
// of ships that park and of the passengers' shuttle on its whole round.
func TestPierRoom(t *testing.T) {
	type room struct {
		what     string
		mid, dim [3]float64 // middle and size, u and z as in the plan
	}
	for _, h := range homePiers(t) {
		t.Run(h.st.ID, func(t *testing.T) {
			rooms := []room{
				{"the lift shuttle", [3]float64{0, 7, -22}, [3]float64{36, 18, 44}},
				{"its way in", [3]float64{0, 7, 100}, [3]float64{36, 18, 200}},
				{"the freighter", [3]float64{0, 6, -152}, [3]float64{176, 28, 28}},
				{"its slide to the pier", [3]float64{0, 6, -196}, [3]float64{176, 28, 116}},
				{"its way behind the station", [3]float64{0, 6, -240}, [3]float64{1200, 28, 28}},
				{"a cradle in the lane", [3]float64{0, 5.02, -87}, [3]float64{16, 9.94, 94}},
				{"a cradle in the heavy bay", [3]float64{-13, 4.02, -109}, [3]float64{26, 7.94, 24}},
			}
			east, up, north := terrain.Tangent(h.st.Pos)
			for _, r := range rooms {
				lo := sim.Vec{h.x + h.side*r.mid[0] - r.dim[0]/2, r.mid[1] - r.dim[1]/2, r.mid[2] - r.dim[2]/2}
				hi := lo.Add(sim.Vec{r.dim[0], r.dim[1], r.dim[2]})
				gate := map[int]bool{}
				for i, c := range h.st.Colliders() {
					m := h.local(sim.Vec{float64(c.Center[0]), float64(c.Center[1]), float64(c.Center[2])})
					q := sim.Quat{float64(c.Quat[0]), float64(c.Quat[1]), float64(c.Quat[2]), float64(c.Quat[3])}
					in := true
					for k, axis := range []sim.Vec{east, up, north} {
						reach := 0.
						for j := range 3 {
							var e sim.Vec
							e[j] = 1
							reach += math.Abs(sim.Rotate(q, e).Dot(axis)) * float64(c.Half[j])
						}
						in = in && m[k]+reach > lo[k]+.01 && m[k]-reach < hi[k]-.01
					}
					if in && strings.HasPrefix(r.what, "a cradle") && c.Half[1] == 5 {
						gate[i] = true // it opens for the cradle
					} else if in {
						t.Errorf("%s: a solid at %.1f, half %.1f", r.what, m, c.Half)
					}
				}
				if r.what == "a cradle in the lane" && len(gate) != 4 {
					t.Errorf("%d leaves in the two mouths, want 4", len(gate))
				}
				for _, pad := range append([][2]float64{h.st.Arrive}, h.st.Pads...) {
					if pad[0]+9 > lo[0] && pad[0]-9 < hi[0] && pad[1]+9 > lo[2] && pad[1]-9 < hi[2] {
						t.Errorf("%s: the pad at %v", r.what, pad)
					}
				}
				for _, f := range h.s.ferries.lines {
					for i := 0; i < int(f.Round())*5; i++ {
						pos, _, _ := h.s.ferryAt(f, float64(i)/5)
						p := h.local(pos)
						if p[0]+9 > lo[0] && p[0]-9 < hi[0] && p[1]+9 > lo[1] && p[1]-9 < hi[1] && p[2]+9 > lo[2] && p[2]-9 < hi[2] {
							t.Fatalf("%s: the passengers' shuttle at %d s, %.0f", r.what, i/5, p)
						}
					}
				}
			}
		})
	}
}

// Everybody who works on a home station gets to each of their stops, on its floor.
func TestPierPeople(t *testing.T) {
	for _, h := range homePiers(t) {
		t.Run(h.st.ID, func(t *testing.T) {
			if len(h.st.People) < 15 {
				t.Errorf("%d people", len(h.st.People))
			}
			h.s.tickNo = 2 // no tick of those that look who is near: all are awake
			been := map[uint32]map[int]bool{}
			for range int(400 * sim.TickHz) {
				h.s.stepResidents()
				for i := range h.s.residents {
					r := &h.s.residents[i]
					if r.floor != h.st.Pos {
						continue
					}
					at := h.local(sim.Vec(r.ent.Pos))
					if h.s.terrain.At(sim.Vec(r.ent.Pos)).Deck == nil || math.Abs(at[1]) > .02 {
						t.Fatalf("%s is off the floor at %.2f", r.ent.Def, at)
					}
					if r.stalled > ticksOf(1.5) {
						t.Fatalf("%s is stuck at %.1f on the way to %.1f", r.ent.Def, at, h.local(sim.Vec(r.stops[r.next])))
					}
					if been[r.ent.ID] == nil {
						been[r.ent.ID] = map[int]bool{}
					}
					been[r.ent.ID][r.next] = true
				}
			}
			for i := range h.s.residents {
				if r := &h.s.residents[i]; r.floor == h.st.Pos && len(been[r.ent.ID]) < len(r.stops) {
					t.Errorf("%s went for %d of %d stops", r.ent.Def, len(been[r.ent.ID]), len(r.stops))
				}
			}
		})
	}
}
