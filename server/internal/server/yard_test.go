package server

import (
	"fmt"
	"math"
	"os"
	"slices"
	"testing"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/freight"
	"space-adventure/server/internal/frontier"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// yardTour is a home world and the frame of its launch yard: U right, h up and V ahead
// of the middle of the hall, metres on one plane (docs/visual/homes/launch).
type yardTour struct {
	*planetTour
	origin, x, up, z sim.Vec
}

func newYardTour(t *testing.T, planet, yard string) *yardTour {
	t.Helper()
	s, err := NewPlanet(planet)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(s.CloseAll)
	y := &yardTour{planetTour: &planetTour{Server: s, solids: sim.NewSolids(s.solid)}}
	y.frame(t, yard)
	return y
}

// frame takes the yard's own.
func (y *yardTour) frame(t testing.TB, yard string) {
	t.Helper()
	zone := y.reg.Zones["capital"]
	i := slices.IndexFunc(zone.Yards, func(d defs.Yard) bool { return d.ID == yard })
	if i < 0 {
		t.Fatalf("no yard %s", yard)
	}
	d := zone.Yards[i]
	y.origin = y.ground(d.Pos[0], d.Pos[2])
	y.up = terrain.Normalize(y.origin)
	east, _, north := terrain.Tangent(y.up)
	sn, cs := math.Sincos(d.Yaw * math.Pi / 180)
	y.z = east.Scale(sn).Add(north.Scale(cs))
	y.x = terrain.Cross(y.up, y.z)
}

// ground is the ground at metres east and north of the zone's middle, the north pole.
func (y *yardTour) ground(e, n float64) sim.Vec {
	d := terrain.Normalize(sim.Vec{e, y.terrain.Datum(), n})
	return d.Scale(y.terrain.SampleRadius(d))
}

func (y *yardTour) at(u, h, v float64) sim.Vec {
	return y.origin.Add(y.x.Scale(u)).Add(y.up.Scale(h)).Add(y.z.Scale(v))
}

func (y *yardTour) local(p sim.Vec) (u, h, v float64) {
	p = p.Sub(y.origin)
	return p.Dot(y.x), p.Dot(y.up), p.Dot(y.z)
}

// walk goes from st to each spot (U, height, V) in turn with the game's own step, at
// a run where it is far, and says where it does not get on.
func (y *yardTour) walk(st *sim.State, look *sim.Vec, spots [][3]float64) error {
	var buf []protocol.Collider
	for _, s := range spots {
		goal := y.at(s[0], s[1], s[2])
		best, still := math.Inf(1), 0
		for {
			up := terrain.Normalize(st.Pos)
			d := goal.Sub(st.Pos)
			over := d.Dot(up)
			d = d.Sub(up.Scale(over))
			if d.Len() < .15 {
				if math.Abs(over) > .45 {
					u, h, v := y.local(st.Pos)
					return fmt.Errorf("at U %.1f V %.1f it stands %.2f m up and not %.2f", u, v, h, s[1])
				}
				break
			}
			if d.Len() < best-.02 {
				best, still = d.Len(), 0
			} else if still++; still > 40 {
				u, h, v := y.local(st.Pos)
				return fmt.Errorf("stuck at U %.1f, %.1f m up, V %.1f, on the way to %v, against %s", u, h, v, s, y.against(st.Pos))
			}
			buf = y.solids.Near(buf[:0], st.Pos)
			*look = d.Scale(1 / d.Len())
			sim.Step(st, sim.Input{Look: *look, MoveY: min(1, d.Len()/(sim.WalkSpeed*sim.DT)), Colliders: buf}, *look, y.terrain, sim.DT)
		}
	}
	return nil
}

// against is the solid nearest to a body's middle, in the yard's frame.
func (y *yardTour) against(p sim.Vec) string {
	mid := p.Add(terrain.Normalize(p).Scale(.7))
	for r := .1; r < 1.5; r += .1 {
		if c := solidAt(y.near(p), mid, r); c != nil {
			u, h, v := y.local(sim.Vec{float64(c.Center[0]), float64(c.Center[1]), float64(c.Center[2])})
			return fmt.Sprintf("a box of %.1f x %.1f x %.1f m at U %.1f, %.1f m up, V %.1f", 2*c.Half[0], 2*c.Half[1], 2*c.Half[2], u, h, v)
		}
	}
	return "nothing"
}

// clear is the first solid in a box of the yard's frame, looked for every half metre.
func (y *yardTour) clear(lo, hi [3]float64) string {
	const step = .5
	for v := lo[2] + step/2; v < hi[2]; v += step {
		var cs []protocol.Collider
		for u := lo[0] + step/2; u < hi[0]; u += step {
			for h := lo[1] + step/2; h < hi[1]; h += step {
				p := y.at(u, h, v)
				if cs == nil || int((h-lo[1])/step)%8 == 0 {
					cs = y.near(p)
				}
				if c := solidAt(cs, p, step/2-.02); c != nil {
					return fmt.Sprintf("U %.1f, %.1f m up, V %.1f: %s", u, h, v, y.against(p))
				}
			}
		}
	}
	return ""
}

// The ways of Outer Quay, as spots in the yard's frame. The atlas's U is to the left of
// who looks out to sea from the hall: IN is at U -28.
const quayFloor, quayPlane, quayDeck = .08, 6., 4.

// The launch yards: all on one plan, each at an angle of its own. Their haul roads go from one angle to another, and a
// street of the city, from its first spot to its last, meets them at join.
type launchYard struct {
	planet, id         string
	angle, first, last float64
	street             [2][2]float64
	join               float64
}

var launchYards = []launchYard{
	{"tidemark", "outer_quay", 343, 285, 353, [2][2]float64{{100, -30}, {236, -30}}, 351},
	{"cinderbank", "trestle_yard", 278, 116, 296, [2][2]float64{{96, -120}, {96, -218}}, 293},
}

func eachYard(t *testing.T, test func(*testing.T, *yardTour, launchYard)) {
	for _, l := range launchYards {
		t.Run(l.id, func(t *testing.T) { test(t, newYardTour(t, l.planet, l.id), l) })
	}
}

var quayWalk = [][3]float64{
	{-28, -.4, -26}, {-28, .08, -17}, {-28, .08, -10}, // from the road through IN
	{-19.5, .08, -5}, {-19.5, .08, 2}, {-19.5, .08, 13.5}, {-33, .08, 13.6}, {-33, .08, 16.65}, // past Dry seal to the stair
	{-31.4, .08, 16.65}, {-21.6, 6, 16.65}, {-17, 6, 14.5}, {-12.6, 6, 8}, {-17, 6, 14.5}, // up to Observe, and to the rail
	{-17, 6, 17}, {-17, 6, 19.5}, {-17, 4, 31}, // out and down to the deck
	{-22, 4, 34}, {-30, 4, 60}, {-30, 4, 96}, {0, 4, 97}, {30, 4, 96}, {30, 4, 60}, {22, 4, 34}, // round the ship
	{17, 4, 31}, {17, 6, 19.5}, {17, 6, 17}, {17, 6, 14.5}, {12.6, 6, 8}, {17, 6, 14.5}, // in to Control
	{21.6, 6, 16.65}, {31.4, .08, 16.65}, {33, .08, 16.65}, {33, .08, 13.6}, // down again
	{19.5, .08, 13.5}, {19.5, .08, 2}, {19.5, .08, -5}, {28, .08, -10}, {28, .08, -17}, {28, -.4, -26}, // and OUT
}

// A person walks the whole of Outer Quay and back again.
func TestLaunchYardWalk(t *testing.T) {
	eachYard(t, func(t *testing.T, y *yardTour, l launchYard) {
		st := sim.SpawnStateAt(y.terrain, y.at(-28, 0, -30))
		look := y.z
		if err := y.walk(&st, &look, quayWalk); err != nil {
			t.Fatal("out: ", err)
		}
		back := slices.Clone(quayWalk)
		slices.Reverse(back)
		if err := y.walk(&st, &look, back); err != nil {
			t.Fatal("back: ", err)
		}
		for name, way := range map[string][][3]float64{
			"the desk of Dry seal":   {{-28, .08, -10}, {-22.4, .08, -2}, {-22.4, .08, 3.4}, {-24.6, .08, 3.6}},
			"the side door at IN":    {{-19.5, .08, -5}, {-19.5, .08, 13.5}, {-33, .08, 14.6}, {-38, -.4, 14.6}},
			"the desk of Dispatch":   {{28, .08, -10}, {22.4, .08, -2}, {22.4, .08, 3.4}, {24.6, .08, 3.6}},
			"the shore, by a stair":  {{-17, 6, 17}, {-17, 4, 31}, {-32, 4, 32}, {-32, 4, 29.6}, {-32, -.2, 22}, {-37, -.4, 20}},
			"the shore on the right": {{17, 6, 17}, {17, 4, 31}, {32, 4, 32}, {32, 4, 29.6}, {32, -.2, 22}, {37, -.4, 20}},
		} {
			st := sim.SpawnStateAt(y.terrain, y.at(way[0][0], way[0][1], way[0][2]))
			st.Pos = y.at(way[0][0], way[0][1]+.02, way[0][2])
			if err := y.walk(&st, &look, way); err != nil {
				t.Errorf("%s: %v", name, err)
				continue
			}
			back := slices.Clone(way)
			slices.Reverse(back)
			if err := y.walk(&st, &look, back); err != nil {
				t.Errorf("back from %s: %v", name, err)
			}
		}
	})
}

// Wherever a person comes to in the yard there is a way back out, on foot or with a
// jump. SA_ALL=1: it goes to every half metre of it.
func TestLaunchYardNoTrap(t *testing.T) {
	if os.Getenv("SA_ALL") == "" {
		t.Skip("SA_ALL=1")
	}
	eachYard(t, func(t *testing.T, y *yardTour, _ launchYard) {
		mid := terrain.Normalize(y.at(0, 0, 38))
		f := frontier.FrameAt(mid, 0)
		f.R = y.terrain.SampleRadius(mid)
		w := &placeWalker{s: y.Server, solids: y.solids, frame: f, reach: 76, cell: .5}
		e, n := f.Local(terrain.Normalize(y.at(-28, 0, -26)))
		start, _ := w.step(y.at(-28, -.4, -26), int(math.Round(e/w.cell)), int(math.Round(n/w.cell)), 0)
		w.flood(start)
		w.back()
		bad := 0
		for _, c := range w.order {
			if !c.home {
				if bad++; bad < 12 {
					u, h, v := y.local(c.pos)
					t.Errorf("no way back from U %.1f, %.1f m up, V %.1f", u, h, v)
				}
			}
		}
		t.Logf("%d spots, %d without a way back", len(w.order), bad)
	})
}

// line is a road through spots of the yard, its corners rounded as a cart takes them.
func (y *yardTour) line(wide float64, spots []sim.Vec) road {
	r := road{wide: wide}
	add := func(p sim.Vec) {
		past := 0.
		if n := len(r.at); n > 0 {
			d := p.Sub(r.at[n-1]).Len()
			if d < .2 {
				return
			}
			past = r.past[n-1] + d
		}
		r.at, r.past = append(r.at, p), append(r.past, past)
	}
	for i, p := range spots {
		if i == 0 || i == len(spots)-1 {
			add(p)
			continue
		}
		a, b := spots[i-1].Sub(p), spots[i+1].Sub(p)
		c := min(5, a.Len()/2, b.Len()/2)
		p0, p1 := p.Add(a.Scale(c/a.Len())), p.Add(b.Scale(c/b.Len()))
		for k := 0.; k <= 8; k++ {
			f := k / 8
			add(p0.Scale((1 - f) * (1 - f)).Add(p.Scale(2 * f * (1 - f))).Add(p1.Scale(f * f)))
		}
	}
	return r
}

func (y *yardTour) ring(angle float64) sim.Vec {
	s, c := math.Sincos(angle * math.Pi / 180)
	return y.ground(242*c, 242*s)
}

// A cart drives from the city and from its other end to the hall, through it past the
// inspection, and back out, both ways round, and past one that stands in its way.
func TestLaunchYardDrive(t *testing.T) {
	eachYard(t, func(t *testing.T, y *yardTour, l launchYard) {
		var ring, spur []sim.Vec
		for a := l.first; a <= l.last; a += 2 {
			ring = append(ring, y.ring(a))
		}
		for k := range 18 {
			f := float64(k) / 17
			spur = append(spur, y.ground(l.street[0][0]+f*(l.street[1][0]-l.street[0][0]), l.street[0][1]+f*(l.street[1][1]-l.street[0][1])))
		}
		in, out := l.angle+6.5, l.angle-6.5
		hall := [][3]float64{{-28, -.4, -23}, {-28, .08, -17}, {-28, .08, -3}, {-15, .08, -3}, {-15, .08, -15}, {21, .08, -15}, {21, .08, -3}, {28, .08, -3}, {28, .08, -17}, {28, -.4, -23}}
		through := []sim.Vec{}
		for _, h := range hall {
			through = append(through, y.at(h[0], h[1], h[2]))
		}
		to := func(from, to float64) (way []sim.Vec) {
			for a, d := from, math.Copysign(2, to-from); (to-a)*d > 0; a += d {
				way = append(way, y.ring(a))
			}
			return append(way, y.ring(to))
		}
		ways := map[string][]sim.Vec{
			"the whole haul road":                  ring,
			"city, haul road":                      append(slices.Clone(spur), to(l.join, l.angle-43)...),
			"its other end, hall, back there":      slices.Concat(to(l.first, in), through, to(out, l.first)),
			"city, hall, city":                     slices.Concat(spur, to(l.join, in), through, to(out, l.join), reversed(spur)),
			"through the hall the other way round": slices.Concat(to(l.angle-43, out), reversed(through), to(in, l.angle-43)),
		}
		for name, way := range ways {
			for _, def := range []string{"vehicle.utility.rivet", "vehicle.truck.neutral"} {
				if def == "vehicle.truck.neutral" && len(way) != len(ring) && name != "city, haul road" {
					continue // the hall's lane is for carts: a truck of 8 m stays on the road
				}
				r := y.line(6, way)
				for _, dir := range []road{r, r.flip()} {
					if at, took, wrong := y.drive(def, dir, 0, 3, dir.length(), upTo(9)); wrong != "" {
						t.Errorf("%s, %s: %s", name, def, wrong)
					} else {
						t.Logf("%s, %s: %.0f m in %.0f s", name, def, at, took)
					}
				}
			}
		}

		// A truck turns in from the road to each of the bays outside, and out again.
		for _, bay := range []float64{-40.6, -45.4, 40.6} { // in the fourth one stands
			on, by := l.angle-2, l.angle
			if bay > 0 {
				on, by = l.angle+2, l.angle
			}
			road, stand := y.ring(on), y.at(bay, 0, -9.4)
			stand = terrain.Normalize(stand).Scale(y.terrain.SampleRadius(terrain.Normalize(stand)))
			along := terrain.Normalize(y.ring(by).Sub(road))
			is := func(to, way sim.Vec, r float64) func(at, nose sim.Vec) bool {
				return func(at, nose sim.Vec) bool { return at.Sub(to).Len() < r && nose.Dot(way) > .9 }
			}
			if way := y.steerTo("vehicle.truck.neutral", road, along, stand, 75, false, is(stand, y.z, 1.2)); way == nil {
				t.Errorf("a truck does not get into the bay at U %.1f", bay)
			}
			if way := y.steerTo("vehicle.truck.neutral", stand, y.z, road, 75, false, is(road, along.Scale(-1), 4)); way == nil {
				t.Errorf("a truck does not get out of the bay at U %.1f", bay)
			}
		}

		// A cart that has stopped: another gets past it on the road and at the desk.
		for name, c := range map[string]struct {
			at   sim.Vec
			way  []sim.Vec
			lane float64
		}{
			"on the road":     {y.ring(l.angle - 23), ring, 2.5},
			"before the desk": {y.at(-28, .08, -6), slices.Concat(to(l.angle-23, in), through[:5]), 2.2},
		} {
			r := y.line(10, c.way)
			var fwd sim.Vec
			best := math.Inf(1)
			for i := 1; i < len(r.at); i++ {
				if d := r.at[i].Sub(c.at).Len(); d < best {
					best, fwd = d, terrain.Normalize(r.at[i].Sub(r.at[i-1]))
				}
			}
			side := terrain.Cross(fwd, terrain.Normalize(c.at)) // to the right
			stood := y.newCar("vehicle.utility.rivet", c.at.Sub(side.Scale(1.5)), fwd)
			box := stood.def.Hull.Box
			mid := sim.Vec(stood.Pos).Add(sim.Rotate(sim.Quat(stood.Quat), sim.Vec(box.Center)))
			solid := protocol.Collider{Kind: protocol.ColliderBox, Half: [3]float32{float32(box.Half[0]), float32(box.Half[1]), float32(box.Half[2])}}
			for i := range 3 {
				solid.Center[i] = float32(mid[i])
			}
			for i := range 4 {
				solid.Quat[i] = float32(stood.Quat[i])
			}
			past := &yardTour{planetTour: &planetTour{Server: y.Server, solids: sim.NewSolids(append(slices.Clone(y.solid), solid))}, origin: y.origin, x: y.x, up: y.up, z: y.z}
			if _, _, wrong := past.drive("vehicle.utility.rivet", r, c.lane, 3, r.length()-8, upTo(5)); wrong != "" {
				t.Errorf("past a cart that stands %s: %s", name, wrong)
			}
		}
	})
}

func reversed(way []sim.Vec) []sim.Vec {
	way = slices.Clone(way)
	slices.Reverse(way)
	return way
}

// What the ground and the pieces leave free: the lift's envelope and the way up from
// it, the lots' way of 16 x 10 m from the hoist to the hold, the ground under the deck;
// and nothing of the city's stands in the yard.
func TestLaunchYardFree(t *testing.T) {
	eachYard(t, func(t *testing.T, y *yardTour, l launchYard) {
		ground := func(u, v float64) float64 {
			h := 0.
			for range 4 {
				p := y.at(u, h, v)
				h += y.terrain.SampleRadius(terrain.Normalize(p)) - p.Len()
			}
			return h
		}
		for _, b := range []struct {
			name   string
			lo, hi [3]float64
		}{
			{"the lift on its stand", [3]float64{-18, quayDeck, 42}, [3]float64{18, quayPlane + 16, 86}},
			{"its way up", [3]float64{-18, quayPlane + 16, 42}, [3]float64{18, 80, 86}},
			{"its way in from the sea", [3]float64{-18, quayPlane + 4, 86}, [3]float64{18, 40, 120}},
			{"the platform's way", [3]float64{-7.9, .34, -11.9}, [3]float64{7.9, 13, 15.9}},
			{"the bridge's way", [3]float64{-8, quayPlane, 18.6}, [3]float64{8, quayPlane + 10, 42}},
		} {
			if in := y.clear(b.lo, b.hi); in != "" {
				t.Errorf("%s is not free at %s", b.name, in)
			}
		}
		top, under := math.Inf(-1), math.Inf(1)
		for u := -36.; u <= 36; u += 2 {
			for v := -18.; v <= 18; v += 2 { // the hall's floor lies on the ground and hides it
				if h := ground(u, v); h > quayFloor || h < -.6 {
					t.Errorf("the ground at U %.0f V %.0f is at %.2f m, under a floor at %.2f", u, v, h, quayFloor)
				}
			}
			for v := 30.; v <= 100; v += 2 {
				top, under = max(top, ground(u, v)), min(under, ground(u, v))
			}
		}
		t.Logf("under the landing deck the ground lies from %.1f to %.1f m, the sea at %.1f", under, top, y.terrain.Sea-y.at(0, 0, 64).Len())
		if top > quayDeck-3 {
			t.Errorf("the ground comes up to %.1f m under a deck at %.1f", top, quayDeck)
		}
		for _, e := range y.worldEnts {
			if slices.ContainsFunc(y.residents, func(r resident) bool { return r.ent == e && r.floor != sim.Vec{} }) {
				continue // its own people: TestLaunchYardPeople
			}
			if u, h, v := y.local(sim.Vec(e.Pos)); math.Abs(u) < 38 && v > -26 && v < 102 && math.Abs(h) < 20 {
				t.Errorf("%s stands in the yard, at U %.1f V %.1f", e.Def, u, v)
			}
		}
	})
}

// The people of the yard go their rounds on its floors, all the way and past nothing solid; those whose work is the lift's
// wait at their posts while it is away.
func TestLaunchYardPeople(t *testing.T) {
	for _, l := range launchYards {
		t.Run(l.id, func(t *testing.T) {
			s := cargoHost(t, l.planet)
			y := &yardTour{planetTour: &planetTour{Server: s, solids: sim.NewSolids(s.solid)}}
			y.frame(t, l.id)
			s.mu.Lock()
			defer s.mu.Unlock()
			s.list = []*client{{entity: &entity{State: sim.State{Pos: y.at(0, .1, -20)}}}}
			c := s.lots.ships[0]
			away := freight.Run{ID: c.mover.ID, State: "out", Since: 1e12, Due: 1e12 + 60_000}
			type round struct {
				*resident
				h            float64
				at           map[int]bool
				did, blocked int
			}
			var all []*round
			for i := range s.residents {
				if r := &s.residents[i]; r.floor != (sim.Vec{}) {
					_, h, _ := y.local(r.ent.Pos)
					all = append(all, &round{resident: r, h: h, at: map[int]bool{}})
				}
			}
			if len(all) != 10 {
				t.Fatalf("%d people", len(all))
			}
			run := func(sec float64) {
				for range ticksOf(sec) {
					s.tickNo++
					s.stepResidents()
					for _, r := range all {
						u, h, v := y.local(r.ent.Pos)
						if math.Abs(h-r.h) > .06 {
							t.Fatalf("%s is %.2f m off the floor at U %.1f V %.1f", r.ent.Def, h-r.h, u, v)
						}
						if r.direction < 0 {
							t.Fatalf("%s gets no further at U %.1f V %.1f, on the way to stop %d", r.ent.Def, u, v, r.next)
						}
						if h < 5 && v > 42 && math.Abs(u) < 18 {
							t.Fatalf("%s is under the lift", r.ent.Def)
						}
						r.at[r.next] = true
						if r.ent.Flags&protocol.ResidentActive != 0 {
							r.did++
						}
						if r.waits {
							r.blocked++
						}
					}
				}
			}
			s.cargoStep(c.way.Faction, away, 30)
			if s.liftStands() {
				t.Fatal("the lift flies and stands")
			}
			run(120)
			waits := 0
			for _, r := range all {
				if r.waits {
					waits++
				}
				r.at, r.blocked = map[int]bool{}, 0
			}
			if waits != 3 {
				t.Errorf("%d wait for the lift, not 3", waits)
			}
			s.lots.told[c.way.Faction].runs = nil
			s.stepCargo()
			if !s.liftStands() {
				t.Fatal("no lift at the yard")
			}
			run(300)
			for _, r := range all {
				if len(r.at) != len(r.stops) || r.blocked > ticksOf(3) {
					t.Errorf("%s was at %d of %d stops, waited %d ticks", r.ent.Def, len(r.at), len(r.stops), r.blocked)
				}
			}
			cost := func(who string) {
				s.tickNo = 0 // they wake or fall asleep in the next
				b := testing.Benchmark(func(b *testing.B) {
					for range b.N {
						s.tickNo++
						s.stepResidents()
					}
				})
				t.Logf("residents with %s: %d us a tick", who, b.NsPerOp()/1000)
			}
			cost("somebody in the yard")
			s.list[0].entity.State.Pos = y.ground(0, 0)
			cost("nobody there")
			for _, r := range all {
				if !r.ent.Asleep {
					t.Errorf("%s goes about for nobody", r.ent.Def)
				}
			}
		})
	}
}
