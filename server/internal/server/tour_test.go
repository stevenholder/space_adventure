package server

import (
	"encoding/json"
	"fmt"
	"io/fs"
	"maps"
	"math"
	"os"
	"runtime"
	"slices"
	"strings"
	"sync"
	"testing"

	"space-adventure/server/data"
	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
	"space-adventure/server/internal/war"
)

// The tour: the whole Contested Frontier as a player uses it, with the simulation the
// server runs and nothing of its own but who holds the wheel. One town
// and one road by default; SA_TOUR=1 goes everywhere, which is some minutes, and SA_TOUR=C3,X1 to
// what has one of these in its name:
//
//	SA_TOUR=A4 go test ./internal/server -run TestTour -v

// planetTour is the shipped planet, made once for all these tests, which only read it.
type planetTour struct {
	*Server
	solids *sim.Solids
	berth  float64 // m that steerTo keeps from everything, once it is out of the bay
}

var onTour = sync.OnceValues(func() (*planetTour, error) {
	s, err := NewPlanet("frontier")
	if err != nil {
		return nil, err
	}
	return &planetTour{Server: s, solids: sim.NewSolids(s.solid)}, nil
})

func newTour(t *testing.T) *planetTour {
	t.Helper()
	p, err := onTour()
	if err != nil {
		t.Fatal(err)
	}
	return p
}

// asked is whether the tour goes to name, a place or a road.
func asked(name string) bool {
	switch want := os.Getenv("SA_TOUR"); want {
	case "":
		return name == "C5" || name == "C5-C1"
	case "1":
		return true
	default:
		return slices.ContainsFunc(strings.Split(want, ","), func(w string) bool { return name == w || slices.Contains(strings.Split(name, "-"), w) })
	}
}

// each runs do for 0 to n, four at a time at most, and logs what each says in order.
func each(t *testing.T, n int, do func(i int) (log, bad []string)) {
	t.Helper()
	type said struct{ log, bad []string }
	out := make([]said, n)
	next := make(chan int)
	var wg sync.WaitGroup
	for range min(4, runtime.GOMAXPROCS(0)) {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for i := range next {
				out[i].log, out[i].bad = do(i)
			}
		}()
	}
	for i := range n {
		next <- i
	}
	close(next)
	wg.Wait()
	for _, o := range out {
		for _, l := range o.log {
			t.Log(l)
		}
		for _, b := range o.bad {
			t.Error(b)
		}
	}
}

// waterAt is how high the water stands there, from the planet's middle; 0 for none one can be in.
func (p *planetTour) waterAt(dir sim.Vec) float64 {
	if p.terrain.Fine == nil {
		return 0
	}
	return p.terrain.Fine.WaterAt(dir)
}

// near is what is solid round a point: what a vehicle or a body steps against there.
func (p *planetTour) near(at sim.Vec) []protocol.Collider { return p.solids.Near(nil, at) }

// around is near for what reaches no further than reach: the same list for a cube of 6 m, kept in cells.
func (p *planetTour) around(cells map[[3]int16][]protocol.Collider, at sim.Vec, reach float64) []protocol.Collider {
	const size = 6.0
	k := [3]int16{int16(math.Floor(at[0] / size)), int16(math.Floor(at[1] / size)), int16(math.Floor(at[2] / size))}
	cs, ok := cells[k]
	if !ok {
		mid := sim.Vec{(float64(k[0]) + .5) * size, (float64(k[1]) + .5) * size, (float64(k[2]) + .5) * size}
		for _, c := range p.near(mid) {
			if o, r := sim.ColliderBall(c); o.Sub(mid).Len() < r+reach+size*.87 {
				cs = append(cs, c)
			}
		}
		if len(cs) == 0 { // never none at all: see collidersNear
			cs = p.solid[:1]
		}
		cells[k] = cs
	}
	return cs
}

// where names a point: the nearest place, and metres east and north of its middle, as in its site file.
func (p *planetTour) where(at sim.Vec) string {
	best, id := math.Inf(1), ""
	var e, n float64
	up := terrain.Normalize(at)
	for k, z := range p.reg.Zones {
		o := terrain.Normalize(sim.Vec(z.OriginDir))
		if d := o.Sub(up).Len(); d < best {
			best, id = d, z.Place
			if id == "" {
				id = k
			}
			level := p.terrain.SampleRadius(o)
			if z.Level != nil {
				level = *z.Level
			}
			east, _, north := terrain.Tangent(o)
			k := level / up.Dot(o)
			e, n = up.Dot(east)*k, up.Dot(north)*k
		}
	}
	return fmt.Sprintf("%s %+.1f %+.1f", id, e, n)
}

// solidAt is the first thing solid within r of a point, "" for none. What is a floor under foot is none.
func solidAt(cs []protocol.Collider, at sim.Vec, r float64) *protocol.Collider {
	for i := range cs {
		if sim.ColliderWithin(at, r, cs[i]) {
			return &cs[i]
		}
	}
	return nil
}

// pieces are all props of the planet, and the solids of each kind of them. Only a failure asks.
var pieces = sync.OnceValues(func() (props []protocol.Prop, kit map[string][][]float64) {
	p, _ := onTour()
	radius := func(d [3]float64) float64 { return p.terrain.SampleRadius(terrain.Vec(d)) }
	for _, z := range p.reg.Zones {
		_, _, ps, _ := defs.ComposeZone(z, radius)
		props = append(props, ps...)
	}
	_, ps, _ := defs.ComposeBridges(p.reg, p.terrain)
	_, qs, _ := defs.ComposeRoadside(p.reg, p.terrain)
	kit = map[string][][]float64{}
	files, _ := fs.Glob(data.Frontier(), "solids/*.json")
	for _, f := range files {
		var k map[string]struct{ Solids [][]float64 }
		raw, _ := fs.ReadFile(data.Frontier(), f)
		_ = json.Unmarshal(raw, &k)
		for id, one := range k {
			kit[id] = one.Solids
		}
	}
	return append(append(props, ps...), qs...), kit
})

// what names the piece a collider is of: the nearest prop that has a solid of that size.
func (p *planetTour) what(c *protocol.Collider) string {
	if c == nil {
		return "nothing"
	}
	if p.reg.Planet.ID != "frontier" {
		return fmt.Sprintf("a solid of %.1f x %.1f x %.1f, %s", 2*c.Half[0], 2*c.Half[1], 2*c.Half[2], p.where(sim.Vec{float64(c.Center[0]), float64(c.Center[1]), float64(c.Center[2])}))
	}
	at := sim.Vec{float64(c.Center[0]), float64(c.Center[1]), float64(c.Center[2])}
	props, kit := pieces()
	best, id := 80.0, "a tree or rock"
	for _, o := range props {
		if d := (sim.Vec{float64(o.Pos[0]), float64(o.Pos[1]), float64(o.Pos[2])}).Sub(at).Len(); d < best && slices.ContainsFunc(kit[o.Asset], func(r []float64) bool {
			return float32(r[4]) == c.Half[0] && float32(r[5]) == c.Half[1] && float32(r[6]) == c.Half[2]
		}) {
			best, id = d, o.Asset
		}
	}
	return fmt.Sprintf("%s (%.1f x %.1f x %.1f, %s)", id, 2*c.Half[0], 2*c.Half[1], 2*c.Half[2], p.where(at))
}

// car is a vehicle with somebody of the tour at the wheel.
type car struct {
	*sim.Ent
	v   *sim.VehicleState
	def *defs.Vehicle
	ctx sim.StepCtx

	cells map[[3]int16][]protocol.Collider
}

func (p *planetTour) newCar(def string, pos, fwd sim.Vec) *car {
	d := p.reg.Vehicles[def]
	c := &car{v: sim.NewVehicleState(d), def: d, ctx: sim.StepCtx{Terrain: p.terrain}}
	c.Ent = &sim.Ent{ID: 1, Def: def, Pos: [3]float64(pos), Data: c.v}
	up := terrain.Normalize(pos)
	fwd = terrain.Normalize(fwd.Sub(up.Scale(fwd.Dot(up))))
	c.Quat = [4]float64(sim.QuatFromBasis(terrain.Cross(up, fwd), up, fwd))
	c.cells = map[[3]int16][]protocol.Collider{}
	c.ctx.CollidersFor = func(_ uint32, at sim.Vec) []protocol.Collider { return p.around(c.cells, at, 7) }
	return c
}

func (c *car) nose() sim.Vec { return sim.Rotate(sim.Quat(c.Quat), sim.Vec{0, 0, 1}) }

func (c *car) speed() float64 {
	up := terrain.Normalize(sim.Vec(c.Pos))
	v := sim.Vec(c.Vel)
	return v.Sub(up.Scale(v.Dot(up))).Len()
}

// floorAt is the ground or the highest deck at most reach over h (from the planet's middle) under dir.
func (p *planetTour) floorAt(dir sim.Vec, h, reach float64) float64 {
	from := dir.Scale(h + reach)
	d := sim.RayStop(from, dir.Scale(-1), reach+30, p.near(dir.Scale(h)))
	floor := p.terrain.SampleRadius(dir)
	if d < reach+30 {
		floor = max(floor, h+reach-d)
	}
	return floor
}

// flip is the road from its other end.
func (r road) flip() road {
	out := road{wide: r.wide}
	long := r.length()
	for i := len(r.at) - 1; i >= 0; i-- {
		out.at, out.past = append(out.at, r.at[i]), append(out.past, long-r.past[i])
	}
	return out
}

// onRoad is s metres along r and lane metres right of its middle, at the road's height, and the way there.
func onRoad(r road, s, lane float64) (pos, fwd sim.Vec) {
	a, b := r.point(s-3), r.point(s+3)
	mid := a.Add(b).Add(r.point(s).Scale(2)).Scale(.25)
	fwd = terrain.Normalize(b.Sub(a))
	up := terrain.Normalize(mid)
	return terrain.Normalize(mid.Add(terrain.Cross(fwd, up).Scale(lane))).Scale(mid.Len()), fwd
}

// upTo is the same speed everywhere.
func upTo(to float64) func(float64) float64 { return func(float64) float64 { return to } }

// drive takes a vehicle along r from from to to, lane metres right of its middle, as fast
// as its bends let it and no faster than most says there. It stops at the first thing that goes wrong,
// and says what and where.
func (p *planetTour) drive(def string, r road, lane, from, to float64, most func(s float64) float64) (at, took float64, wrong string) {
	long := r.length()
	pos, fwd := onRoad(r, from, lane)
	dir := terrain.Normalize(pos)
	c := p.newCar(def, dir.Scale(p.floorAt(dir, pos.Len(), 1)), fwd)
	drive := c.v.Def.Drive
	if drive.Steer == 0 {
		drive.Steer, drive.Vmax = sim.SteerRate, sim.VmaxDrive
	}
	s, best, waited, flew, was := from, from, 0, 0, 0.
	fail := func(format string, a ...any) (float64, float64, string) {
		return s, took, fmt.Sprintf("at %.0f of %.0f m (%s): ", s, long, p.where(sim.Vec(c.Pos))) + fmt.Sprintf(format, a...)
	}
	for to = min(to, long-c.def.Hull.Box.Half[2]-1); s < to; {
		here := sim.Vec(c.Pos)
		for s+.5 < long && here.Sub(r.point(s+.5)).Len() <= here.Sub(r.point(s)).Len() {
			s += .5
		}
		v := c.speed()
		aim, _ := onRoad(r, min(s+min(max(6, .7*v), 12), long), lane)
		up, nose, d := terrain.Normalize(here), c.nose(), aim.Sub(here)
		off := math.Atan2(terrain.Cross(up, nose).Dot(d), nose.Dot(d)) // to the left
		c.v.Steer = max(-1, min(1, -off*3/drive.Steer))
		goal := pace(r, lane, s, drive, most)
		if math.Abs(off) > .5 {
			goal = min(goal, 3)
		}
		c.v.Throttle = max(-1, min(1, (goal-v)*.8))
		if v < .5 && c.v.Throttle < 0 {
			c.v.Throttle = 0
		}
		sim.StepRover(c.Ent, sim.DT, c.ctx)
		took += sim.DT

		here, up = sim.Vec(c.Pos), terrain.Normalize(sim.Vec(c.Pos))
		if now := c.speed(); was-now > 1.2 {
			hit := c.touches(p, c.cells, .15)
			for room := .3; hit == nil && room < 1; room += .15 { // it was pushed out of it
				hit = c.touches(p, c.cells, room)
			}
			return fail("hits %s at %.1f m/s", p.what(hit), was)
		} else {
			was = now
		}
		if flew++; c.v.Grounded {
			flew = 0
		} else if flew > 16 {
			return fail("off the ground for %.1f s", float64(flew)*sim.DT)
		}
		side := here.Sub(r.point(s))
		h := side.Dot(up)
		if side = side.Sub(up.Scale(h)); side.Len() > max(r.wide/2+1, 5) {
			return fail("%.1f m from its middle", side.Len())
		}
		if math.Abs(h) > 2.5 { // the ground lies over it here and there
			return fail("%.1f m over the road", h)
		}
		if w := p.waterAt(up); w > here.Len()+.05 {
			return fail("%.1f m of water", w-here.Len())
		}
		if s > best+.5 {
			best, waited = s, 0
		} else if waited++; waited > patience*sim.TickHz {
			return fail("stands on %.0f degrees, against %s", p.terrain.Slope(up)*180/math.Pi, p.what(c.touches(p, c.cells, .15)))
		}
	}
	return s, took, ""
}

const patience = 6 // s that drive waits before it says that a vehicle stands

// pace is how fast a driver goes at s of r: as fast as it can turn in what comes.
func pace(r road, lane, s float64, drive defs.VehicleDrive, most func(s float64) float64) float64 {
	long, goal := r.length(), min(most(s), drive.Vmax)
	for m := 0.; m < 48; m += 4 {
		_, f0 := onRoad(r, min(s+m, long), lane)
		_, f1 := onRoad(r, min(s+m+8, long), lane)
		bend := math.Acos(max(-1, min(1, f0.Dot(f1)))) / 8
		turn := .4 * drive.Steer / max(bend, 1e-3)
		goal = min(goal, math.Sqrt(turn*turn+2*2*m))
	}
	return goal
}

// touches is what the hull is against, but for the floor.
func (c *car) touches(p *planetTour, cells map[[3]int16][]protocol.Collider, room float64) *protocol.Collider {
	at, q := sim.Vec(c.Pos), sim.Quat(c.Quat)
	cs := p.around(cells, at, 7)
	box := c.def.Hull.Box
	for _, y := range []float64{.55, 1.2, 2.2, box.Center[1] + box.Half[1]} {
		if y < room+.15 { // that is the floor
			continue
		}
		for x := -1.; x <= 1; x++ {
			for z := -1.; z <= 1; z += .25 {
				if hit := solidAt(cs, at.Add(sim.Rotate(q, sim.Vec{x * (box.Half[0] - .1), y, z * (box.Half[2] - .1)})), room+.1); hit != nil {
					return hit
				}
			}
		}
	}
	return nil
}

// steerTo looks for a way for a vehicle from pos, its nose along fwd, to where there says it has
// arrived, at a walk and with what a driver can do: every piece of the way is driven by the
// simulation. Without spot it does not turn standing still, which the game allows. to is where
// that is, about; within is how far from it the search goes. It gives the way, nil for none.
func (p *planetTour) steerTo(def string, pos, fwd, to sim.Vec, within float64, spot bool, there func(at, nose sim.Vec) bool) (way []sim.Vec) {
	for _, e := range p.poses(def, pos, fwd, to, within, spot, there) {
		way = append(way, sim.Vec(e.Pos))
	}
	return way
}

// poses is steerTo with the vehicle itself, at every step of the way.
func (p *planetTour) poses(def string, pos, fwd, to sim.Vec, within float64, spot bool, there func(at, nose sim.Vec) bool) (way []sim.Ent) {
	const ticks, pace = 8, 4.0
	type node struct {
		ent    sim.Ent
		ground bool
		cost   float64
		from   int32
	}
	c := p.newCar(def, pos, fwd)
	swing := 1.0 // the same bend for every vehicle
	if c.v.Def.Drive.Steer == 0 {
		swing = .7 / sim.SteerRate
	}
	up0 := terrain.Normalize(to)
	east, _, north := terrain.Tangent(up0)
	key := func(e *sim.Ent) [4]int16 {
		at, nose := sim.Vec(e.Pos), sim.Rotate(sim.Quat(e.Quat), sim.Vec{0, 0, 1})
		return [4]int16{int16(math.Floor(at.Dot(east))), int16(math.Floor(at.Dot(north))), int16(math.Floor(at.Len() / 2)),
			int16(math.Round(math.Atan2(nose.Dot(east), nose.Dot(north)) / (math.Pi / 12)))}
	}
	nodes := []node{{ent: *c.Ent, ground: true, from: -1}}
	best := map[[4]int16]float64{key(c.Ent): 0}
	var open heapOf
	open.push(1.3*pos.Sub(to).Len(), 0)
	for len(open) > 0 && len(nodes) < 30000 {
		i := open.pop()
		n := nodes[i]
		if n.cost > best[key(&n.ent)] {
			continue
		}
		if there(sim.Vec(n.ent.Pos), sim.Rotate(sim.Quat(n.ent.Quat), sim.Vec{0, 0, 1})) {
			for ; i >= 0; i = int(nodes[i].from) {
				way = append(way, nodes[i].ent)
			}
			slices.Reverse(way)
			return way
		}
		for _, m := range [][3]float64{{1, 0, 1.6}, {1, 1, 1.8}, {1, -1, 1.8}, {-1, 0, 2.6}, {-1, 1, 3}, {-1, -1, 3}, {0, 1, 3}, {0, -1, 3}} {
			if m[0] == 0 && !spot {
				continue
			}
			*c.Ent = n.ent
			c.Data, c.v.Grounded = c.v, n.ground
			c.Vel = [3]float64(c.nose().Scale(pace * m[0]))
			ok := true
			for range ticks {
				c.v.Steer = m[1] * swing
				c.v.Throttle = 0
				if m[0] != 0 {
					c.v.Throttle = max(-1, min(1, m[0]*(pace-c.speed())))
				}
				sim.StepRover(c.Ent, sim.DT, c.ctx)
				if m[0] != 0 && c.speed() < pace*.6 {
					ok = false
					break
				}
			}
			at := sim.Vec(c.Pos)
			up := terrain.Normalize(at)
			if !ok || !c.v.Grounded || at.Sub(to).Len() > within || p.waterAt(up) > at.Len()+.3 || m[0] == 0 && at.Sub(sim.Vec(n.ent.Pos)).Len() > .5 {
				continue
			}
			k, cost := key(c.Ent), n.cost+m[2]
			if old, seen := best[k]; seen && old <= cost {
				continue
			}
			if p.berth > 0 && n.cost > 12 && c.touches(p, c.cells, p.berth) != nil {
				continue
			}
			if m[0] != 0 { // who stops here gets away again
				here, ground := *c.Ent, c.v.Grounded
				c.Vel, c.v.Steer = [3]float64{}, 0
				for range 5 {
					c.v.Throttle = m[0]
					sim.StepRover(c.Ent, sim.DT, c.ctx)
				}
				moved := c.speed()
				*c.Ent = here
				c.Data, c.v.Grounded = c.v, ground
				if moved < .2 {
					continue
				}
			}
			best[k] = cost
			nodes = append(nodes, node{*c.Ent, c.v.Grounded, cost, int32(i)})
			open.push(cost+1.3*at.Sub(to).Len(), len(nodes)-1)
		}
	}
	return nil
}

// heapOf is what to look at next, the least first.
type heapOf []struct {
	f float64
	i int
}

func (h *heapOf) push(f float64, i int) {
	*h = append(*h, struct {
		f float64
		i int
	}{f, i})
	q := *h
	for k := len(q) - 1; k > 0 && q[k].f < q[(k-1)/2].f; k = (k - 1) / 2 {
		q[k], q[(k-1)/2] = q[(k-1)/2], q[k]
	}
}

func (h *heapOf) pop() int {
	q := *h
	i := q[0].i
	q[0] = q[len(q)-1]
	q = q[:len(q)-1]
	for k := 0; ; {
		l := 2*k + 1
		if l+1 < len(q) && q[l+1].f < q[l].f {
			l++
		}
		if l >= len(q) || q[k].f <= q[l].f {
			break
		}
		q[k], q[l], k = q[l], q[k], l
	}
	*h = q
	return i
}

// round is whether a driver gets from from to to along r, past what is in its lane.
func (p *planetTour) round(def string, r road, from, to float64) bool {
	a, fwd := onRoad(r, from, convoyLane)
	b, on := onRoad(r, to, 0)
	dir := terrain.Normalize(a)
	return p.steerTo(def, dir.Scale(p.floorAt(dir, a.Len(), 1)), fwd, b, to-from+10, false, func(at, nose sim.Vec) bool {
		return at.Sub(b).Len() < max(2, r.wide/2-1) && nose.Dot(on) > .8
	}) != nil
}

// onFoot are the trails with stairs or a boardwalk in them: no vehicle goes there.
var onFoot = map[string]bool{"Y1-Y2": true, "Z1-Z0": true}

// The trails that are for feet only, walked from end to end and back.
func TestTourTrails(t *testing.T) {
	p := newTour(t)
	var is []int
	for i, id := range p.reg.War.Ways {
		if onFoot[id] && asked(id) {
			is = append(is, i)
		}
	}
	each(t, 2*len(is), func(k int) (log, bad []string) {
		r, name := p.war.roads[is[k/2]], p.reg.War.Ways[is[k/2]]
		if k%2 == 1 {
			r, name = r.flip(), name+" back"
		}
		stand := func(s float64) sim.Vec {
			at := r.point(s)
			dir := terrain.Normalize(at)
			return dir.Scale(p.floorAt(dir, at.Len(), 1))
		}
		at, all := stand(2), 0.
		for s := 2.; s < r.length()-3; {
			next := min(s+40, r.length()-2)
			how, long, end := p.walk(at, stand(next), 2, 30)
			for more := 6.; how != "walks" && more < 30 && next+more < r.length()-2; more += 6 { // that point may be under a floor
				next += 6
				how, long, end = p.walk(at, stand(next), 2, 30)
			}
			if how != "walks" {
				bad = append(bad, fmt.Sprintf("trail %s: %q from %.0f to %.0f m, as far as %s", name, how, s, next, p.where(end)))
				end = stand(next)
			}
			at, s, all = end, next, all+long
		}
		return append(log, fmt.Sprintf("trail %s: %.0f m on foot", name, all)), bad
	})
}

// Every road, there and back, with a truck and with a rover. The trails are for feet and rovers.
// Where it goes wrong it is tried again at a walk: what only happens at speed is told and is no
// failure. What stands in the lane is one, for the convoys go there; SHUT is what nobody gets
// round.
func TestTourRoads(t *testing.T) {
	p := newTour(t)
	type trip struct {
		def  string
		i    int
		back bool
	}
	var trips []trip
	for i, l := range p.war.Links {
		if !asked(p.reg.War.Ways[i]) {
			continue
		}
		for _, back := range []bool{false, true} {
			if l.Trucks() {
				trips = append(trips, trip{truckDef, i, back})
			}
			if !onFoot[p.reg.War.Ways[i]] && (os.Getenv("SA_TOUR") != "" || !back) {
				trips = append(trips, trip{escortDef, i, back})
			}
		}
	}
	each(t, len(trips), func(k int) (log, bad []string) {
		q := trips[k]
		r, name, lane := p.war.roads[q.i], p.reg.War.Ways[q.i], convoyLane
		if q.back {
			r, name = r.flip(), name+" back"
		}
		kind := p.war.Links[q.i].Kind
		name = kind + " " + name + " " + strings.Split(q.def, ".")[1] + " "
		most := map[string]float64{"road": 99, "track": 12, "trail": 6}[kind]
		if kind == "trail" {
			lane = 0
		}
		long, all := r.length(), 0.
		for s := 4.; s < long-6; {
			at, took, wrong := p.drive(q.def, r, lane, s, long, upTo(most))
			if all += took; wrong == "" {
				break
			}
			from, to := max(4, at-40), min(long, at+25)
			at2, _, slow := p.drive(q.def, r, lane, from, to, upTo(4))
			if slow != "" { // a truck does not get round a sharp corner any faster
				at2, _, slow = p.drive(q.def, r, lane, from, to, upTo(2.5))
			}
			if slow != "" && kind != "trail" { // nor so near to the edge as on the straight
				at2, _, slow = p.drive(q.def, r, lane-.7, from, to, upTo(2.5))
			}
			switch {
			case slow == "":
				log = append(log, name+"at speed "+wrong)
			case !p.round(q.def, r, max(4, at2-30), min(long-5, at2+30)):
				bad = append(bad, name+"SHUT "+slow)
			case kind == "trail", strings.HasSuffix(slow, "from its middle"): // a corner that a truck takes in two goes
				log = append(log, name+"goes round "+slow)
			default:
				bad = append(bad, name+"in its lane "+slow)
			}
			s = max(at, at2) + 25
		}
		return append([]string{fmt.Sprintf("%s%.0f m in %.0f s", name, long, all)}, log...), bad
	})
}

// Every way a convoy can take, metre by metre: the truck and its escort stand on the road and
// inside nothing. A way is legs from place to place, so every leg and every turn from one to the
// next in a place is all of them. The escort passes to the other side at the end of its way.
func TestTourConvoys(t *testing.T) {
	p := newTour(t)
	w := p.war
	var ways [][]int
	for i, l := range w.Links {
		if !l.Trucks() {
			continue
		}
		if asked(p.reg.War.Ways[i]) {
			ways = append(ways, []int{l.A, l.B}, []int{l.B, l.A})
		}
		for k, m := range w.Links {
			for _, e := range [][3]int{{l.A, l.B, m.B}, {l.A, l.B, m.A}, {l.B, l.A, m.B}, {l.B, l.A, m.A}} {
				if k != i && m.Trucks() && (m.A == e[1] || m.B == e[1]) && e[2] != e[1] && w.Between(e[1], e[2]) == k && asked(w.Places[e[1]].ID) {
					ways = append(ways, e[:])
				}
			}
		}
	}
	each(t, len(ways), func(i int) (log, bad []string) {
		j := &war.Job{Way: ways[i], Faction: "compact"}
		name := "convoy"
		for _, q := range ways[i] {
			name += " " + w.Places[q].ID
		}
		long, through, next := w.Leg(j, 0)
		from, to := 0., long
		if long += through; len(ways[i]) > 2 { // only the turn
			from, to = to-60, long+60
		}
		truck, rover := p.newCar(truckDef, sim.Vec{0, 1, 0}, sim.Vec{0, 0, 1}), p.newCar(escortDef, sim.Vec{0, 1, 0}, sim.Vec{0, 0, 1})
		cells := map[[3]int16][]protocol.Collider{}
		c := &convoy{job: j, lane: convoyLane, cars: []*vehicle{{ent: truck.Ent}, {ent: rover.Ent}}}
		last := map[string]float64{}
		was := [2]sim.Vec{}
		for m := from; m <= to; m++ {
			if j.Leg, j.At = 0, m; m > long {
				j.Leg, j.At = 1, next+m-long
			}
			for k, v := range []*car{truck, rover} {
				pos, fwd := p.carAt(c, k)
				say := func(what, format string, a ...any) {
					if at, ok := last[what]; !ok || m-at > 12 {
						bad = append(bad, fmt.Sprintf("%s: the %s %s at %.0f m (%s): ", name, []string{"truck", "escort"}[k], what, m, p.where(pos))+fmt.Sprintf(format, a...))
					}
					last[what] = m
				}
				v.Pos, v.Quat = [3]float64(pos), [4]float64(poseQuat(pos, fwd))
				if hit := v.touches(p, cells, -.15); hit != nil {
					say("stands in something", "%s", p.what(hit))
				}
				up := terrain.Normalize(pos)
				if off := pos.Len() - p.floorAt(up, pos.Len(), 1.5); math.Abs(off) > .49 {
					say("is not on the road", "%+.2f m over it", off)
				}
				if d := pos.Sub(was[k]).Len(); m > from && d > 3.2 { // more than a sharp corner
					say("jumps", "%.1f m", d)
				}
				was[k] = pos
			}
		}
		return []string{name}, bad
	})
}

// walker is a body that the tour walks: what it steps against, near.
type walker struct {
	p     *planetTour
	cells map[[3]int16][]protocol.Collider
}

// stride walks st towards to for ticks, or, with jump, sprints and jumps (or climbs) until it
// stands again. False: it does not stand after that.
func (w *walker) stride(st *sim.State, to sim.Vec, ticks int, jump bool) bool {
	up := terrain.Normalize(st.Pos)
	look := to.Sub(st.Pos)
	look = look.Sub(up.Scale(look.Dot(up)))
	if look.Len() < 1e-6 {
		return false
	}
	st.Facing = terrain.Normalize(look)
	in := sim.Input{MoveY: 1, Look: st.Facing}
	if jump {
		in.ActionMask, ticks = sim.ActionSprint, 40
	}
	for i := range ticks {
		in.Colliders = w.p.around(w.cells, st.Pos, 2)
		if jump && i < 2 {
			in.ActionMask |= sim.ActionJump
		} else {
			in.ActionMask &^= sim.ActionJump
		}
		sim.Step(st, in, st.Facing, w.p.terrain, sim.DT)
		if jump && i > 2 && st.Grounded && st.Move == sim.MoveNone {
			return true
		}
	}
	for i := 0; !st.Grounded && i < 60; i++ { // over an edge: it falls
		in.Colliders = w.p.around(w.cells, st.Pos, 2)
		sim.Step(st, in, st.Facing, w.p.terrain, sim.DT)
	}
	return st.Grounded
}

// walk looks for a way on foot from from to within near metres of to, and says how: "" for
// none, "walks", or "jumps", "swims" if there is no other. Every step is the simulation's.
func (p *planetTour) walk(from, to sim.Vec, near, within float64) (how string, long float64, closest sim.Vec) {
	for _, m := range []struct {
		how         string
		jump, water bool
	}{{"walks", false, false}, {"jumps", true, false}, {"swims", true, true}} {
		_, way, at := p.search(from, to, near, within, m.jump, m.water)
		if how == "" {
			closest = at
		}
		if way > 0 {
			return m.how, way, at
		}
	}
	return "", 0, closest
}

func (p *planetTour) search(from, to sim.Vec, near, within float64, jump, water bool) (way []sim.Vec, long float64, closest sim.Vec) {
	type node struct {
		st   sim.State
		cost float64
		from int32
	}
	east, _, north := terrain.Tangent(terrain.Normalize(to))
	key := func(at sim.Vec) [3]int16 {
		return [3]int16{int16(math.Floor(at.Dot(east) / .5)), int16(math.Floor(at.Dot(north) / .5)), int16(math.Floor(at.Len() / .7))}
	}
	w := walker{p, map[[3]int16][]protocol.Collider{}}
	st := sim.State{Pos: from, Grounded: true, Facing: north}
	nodes := []node{{st, 1e-3, -1}}
	best := map[[3]int16]float64{key(from): 0}
	guess := func(at sim.Vec) float64 { return 1.4 * at.Sub(to).Len() }
	var open heapOf
	open.push(guess(from), 0)
	closest = from
	mid := from.Add(to).Scale(.5)
	for len(open) > 0 && len(nodes) < 400000 {
		i := open.pop()
		n := nodes[i]
		d := n.st.Pos.Sub(to)
		if d.Len() < closest.Sub(to).Len() {
			closest = n.st.Pos
		}
		if d.Len() < near && math.Abs(d.Dot(terrain.Normalize(to))) < 1.2 {
			for ; i >= 0; i = int(nodes[i].from) {
				way = append(way, nodes[i].st.Pos)
			}
			slices.Reverse(way)
			return way, n.cost, n.st.Pos
		}
		for a := range 16 {
			if a >= 8 && !jump {
				break
			}
			sin, cos := math.Sincos(float64(a) * math.Pi / 4)
			next := n.st
			next.Vel = sim.Vec{}
			if !w.stride(&next, n.st.Pos.Add(east.Scale(sin)).Add(north.Scale(cos)), 4, a >= 8) {
				continue
			}
			long := next.Pos.Sub(n.st.Pos).Len()
			if long < .3 || next.Pos.Sub(mid).Len() > from.Sub(to).Len()/2+within {
				continue
			}
			up := terrain.Normalize(next.Pos)
			if !water && (next.Swims() || p.waterAt(up)-next.Pos.Len() > 1) {
				continue
			}
			if a >= 8 {
				long += 2
			}
			k, cost := key(next.Pos), n.cost+long
			if old, seen := best[k]; seen && old <= cost+3 { // near enough: it is not to be the shortest
				continue
			}
			best[k] = cost
			nodes = append(nodes, node{next, cost, int32(i)})
			open.push(cost+guess(next.Pos), len(nodes)-1)
		}
	}
	return nil, 0, closest
}

// ends are where the ways of place i leave its sheet, by the way's name: metres along it from its first end.
func (p *planetTour) ends(i int) map[string]sim.Vec {
	out := map[string]sim.Vec{}
	mid := p.middleOf(i)
	for k, l := range p.war.Links {
		r := p.war.roads[k]
		if l.B == i {
			r = r.flip()
		} else if l.A != i {
			continue
		}
		s := 0.
		for s < r.length()/3 && r.point(s).Sub(mid).Len() < p.reach(i) {
			s += 2
		}
		at := r.point(s)
		dir := terrain.Normalize(at)
		out[p.reg.War.Ways[k]] = dir.Scale(p.floorAt(dir, at.Len(), 1))
	}
	return out
}

func (p *planetTour) middleOf(i int) sim.Vec {
	z := p.zoneOf(p.war.Places[i].ID)
	return terrain.Normalize(sim.Vec(z.OriginDir)).Scale(p.terrain.SampleRadius(terrain.Normalize(sim.Vec(z.OriginDir))))
}

func (p *planetTour) zoneOf(place string) defs.Zone {
	for _, z := range p.reg.Zones {
		if z.Place == place {
			return z
		}
	}
	return defs.Zone{}
}

// reach is how far from its middle place i goes: the edge of its sheet.
func (p *planetTour) reach(i int) float64 {
	if p.war.Places[i].Kind == "capital" {
		return 380
	}
	return 170
}

// everyPlace runs do for the places the tour goes to that have a site.
func (p *planetTour) everyPlace(t *testing.T, do func(i int) (log, bad []string)) {
	var is []int
	for i, q := range p.war.Places {
		if asked(q.ID) && p.zoneOf(q.ID).Place != "" {
			is = append(is, i)
		}
	}
	each(t, len(is), func(k int) (log, bad []string) { return do(is[k]) })
}

// On foot from every road's end to everything a place has for players, and back.
func TestTourPlaces(t *testing.T) {
	p := newTour(t)
	p.everyPlace(t, func(i int) (log, bad []string) {
		id := p.war.Places[i].ID
		goals := map[string]sim.Vec{}
		for _, m := range p.war.marks[id] {
			name := m.ID
			if name != "capture" && name != "counter" && name != "recruit" && name != "store" && !strings.HasPrefix(name, "bay") {
				continue
			}
			if name == "capture" && goals[name] != (sim.Vec{}) {
				continue // of the kit's points the mark is the one that counts, and is the first
			}
			for k := 2; goals[name] != (sim.Vec{}); k++ {
				name = fmt.Sprint(m.ID, " ", k)
			}
			goals[name] = sim.Vec(m.Pos)
		}
		if at, _ := p.war.capturePoint(i); goals["capture"] == (sim.Vec{}) {
			goals["capture"] = at
			bad = append(bad, id+": no capture mark")
		}
		if p.war.Places[i].Kind == "capital" {
			for _, e := range p.worldEnts {
				for _, who := range []string{"bank", "workbench", "forge", "dispatcher", "quartermaster"} {
					if e.Def == "npc."+who && sim.Vec(e.Pos).Sub(p.middleOf(i)).Len() < 400 {
						goals[who] = sim.Vec(e.Pos)
					}
				}
			}
		}
		ends := p.ends(i)
		ways := slices.Sorted(maps.Keys(ends))
		hub := ends[ways[0]]
		try := func(what string, a, b sim.Vec, near float64) {
			how, long, at := p.walk(a, b, near, 90)
			line := fmt.Sprintf("%s: %s: %s %.0f m, %.0f m apart", id, what, how, long, a.Sub(b).Len())
			switch how {
			case "walks":
				log = append(log, line)
			case "":
				bad = append(bad, fmt.Sprintf("%s: %s: no way, only to %s, %.1f m from it", id, what, p.where(at), at.Sub(b).Len()))
			default:
				bad = append(bad, line)
			}
		}
		for _, way := range ways[1:] {
			try("from "+ways[0]+" to "+way, hub, ends[way], 3)
			try("from "+way+" to "+ways[0], ends[way], hub, 3)
		}
		for _, g := range slices.Sorted(maps.Keys(goals)) {
			at := goals[g]
			dir := terrain.Normalize(at)
			at = dir.Scale(p.floorAt(dir, at.Len(), .5))
			if off := goals[g].Len() - at.Len(); math.Abs(off) > .4 {
				bad = append(bad, fmt.Sprintf("%s: %s is %.2f m over the floor", id, g, off))
			}
			if w := p.waterAt(dir) - at.Len(); w > 0 {
				bad = append(bad, fmt.Sprintf("%s: %s lies %.1f m under water", id, g, w))
			}
			near := 1.5
			if len(p.zoneOf(id).Place) > 0 && !slices.Contains([]string{"capture", "counter", "recruit", "store"}, g) {
				near = 3 // to talk to, or to drive
			}
			try("to "+g, hub, at, near)
			try("from "+g, at, hub, 3)
		}
		return log, bad
	})
}

// Where a member comes back at a place: on free ground, dry, and with a way to the road.
func TestTourRespawn(t *testing.T) {
	p := newTour(t)
	p.everyPlace(t, func(i int) (log, bad []string) {
		id := p.war.Places[i].ID
		st := p.warSpawn(i)
		say := func(format string, a ...any) {
			bad = append(bad, fmt.Sprintf("%s: a respawn at %s ", id, p.where(st.Pos))+fmt.Sprintf(format, a...))
		}
		up := terrain.Normalize(st.Pos)
		if w := p.waterAt(up) - st.Pos.Len(); w > 0 {
			say("is %.1f m under water", w)
			return
		}
		w := walker{p, map[[3]int16][]protocol.Collider{}}
		now := st
		for range 2 * sim.TickHz {
			sim.Step(&now, sim.Input{Look: st.Facing, Colliders: w.p.around(w.cells, now.Pos, 2)}, st.Facing, p.terrain, sim.DT)
		}
		if d := now.Pos.Sub(st.Pos); d.Len() > .5 {
			say("moves %.1f m by itself, %.1f up, to %s: %s", d.Len(), d.Dot(up), p.where(now.Pos), p.what(solidAt(p.near(st.Pos), st.Pos.Add(up.Scale(sim.BodySphereH)), sim.BodyRadius)))
		}
		if roof := sim.RayStop(st.Pos.Add(up.Scale(.5)), up, 40, p.near(st.Pos)); roof < 1.3 {
			say("has %.1f m of room", roof+.5)
		}
		ends := p.ends(i)
		way := slices.Sorted(maps.Keys(ends))[0]
		how, long, at := p.walk(now.Pos, ends[way], 3, 90)
		if how == "walks" {
			return []string{fmt.Sprintf("%s: from the spawn at %s to %s: %s %.0f m", id, p.where(st.Pos), way, how, long)}, bad
		}
		say("has no way to %s, %q to %s", way, how, p.where(at))
		return log, bad
	})
}

// A vehicle on loan stands free in every bay, and a driver gets it to a road of the place.
func TestTourBays(t *testing.T) {
	p := newTour(t)
	p.everyPlace(t, func(i int) (log, bad []string) {
		id, n := p.war.Places[i].ID, 0
		for _, m := range p.war.marks[id] {
			if m.ID != "bay" && !strings.HasPrefix(m.ID, "bay.") {
				continue
			}
			n++
			at := sim.Vec(m.Pos)
			name := fmt.Sprintf("%s: %s at %s", id, m.ID, p.where(at))
			up := terrain.Normalize(at)
			if w := p.waterAt(up) - at.Len(); w > 0 {
				bad = append(bad, fmt.Sprintf("%s: %.1f m under water", name, w))
			}
			for _, def := range p.war.Rules.Draw {
				if os.Getenv("SA_TOUR") == "" && def != truckDef {
					continue // the rover gets out where the truck does
				}
				c := p.newCar(def, at, sim.Vec(m.Forward))
				for range 2 * sim.TickHz { // it stands, and settles
					sim.StepRover(c.Ent, sim.DT, c.ctx)
				}
				if d := sim.Vec(c.Pos).Sub(at).Len(); d > .5 {
					bad = append(bad, fmt.Sprintf("%s: a %s there moves %.1f m, away from %s", name, def, d, p.what(c.touches(p, c.cells, .15))))
				}
				// the nearest points of the roads, of several of them
				type goal struct {
					r road
					s float64
					d float64
				}
				var goals []goal
				for k, l := range p.war.Links {
					if !l.Trucks() || l.A != i && l.B != i {
						continue
					}
					r := p.war.roads[k]
					if l.B == i {
						r = r.flip()
					}
					best := goal{r: r, d: 1e9}
					for s := 0.; s < min(r.length()/3, 450); s += 2 {
						if d := r.point(s).Sub(at).Len(); d < best.d {
							best.s, best.d = s, d
						}
					}
					goals = append(goals, best)
					for _, s := range []float64{0, best.s + 50, best.s + 100} { // the nearest may be on a bridge
						goals = append(goals, goal{r, s, r.point(s).Sub(at).Len()})
					}
				}
				slices.SortFunc(goals, func(a, b goal) int { return int(100 * (a.d - b.d)) })
				way, spot, out := []sim.Vec(nil), false, goals[0]
				for _, turn := range []bool{false, true} {
					for _, g := range goals {
						to := g.r.point(g.s)
						out = g
						if way = p.steerTo(def, sim.Vec(c.Pos), c.nose(), to, g.d+80, turn, func(at, _ sim.Vec) bool {
							return at.Sub(to).Len() < 25 && slices.ContainsFunc([]float64{-20, -16, -12, -8, -4, 0, 4, 8, 12, 16, 20}, func(m float64) bool {
								return at.Sub(g.r.point(g.s+m)).Len() < 2.5
							})
						}); way != nil {
							spot = turn
							break
						}
					}
					if way != nil {
						break
					}
				}
				switch {
				case way == nil:
					bad = append(bad, fmt.Sprintf("%s: a %s does not get to the road, %.0f m off at %s", name, def, goals[0].d, p.where(goals[0].r.point(goals[0].s))))
				case spot:
					bad = append(bad, fmt.Sprintf("%s: a %s only gets out by turning on the spot", name, def))
				default:
					log = append(log, fmt.Sprintf("%s: a %s is on the road at %s", name, def, p.where(out.r.point(out.s))))
				}
			}
		}
		if n == 0 {
			bad = append(bad, id+": no bay")
		}
		return log, bad
	})
}
