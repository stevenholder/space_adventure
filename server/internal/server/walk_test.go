package server

import (
	"encoding/json"
	"fmt"
	"io/fs"
	"math"
	"os"
	"slices"
	"strings"
	"sync"
	"testing"

	"space-adventure/server/data"
	"space-adventure/server/internal/frontier"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// A placeWalker goes everywhere in a place that a player's own steps lead to, from cell
// to cell with the game's step, and notes from where there is no way back.
type placeWalker struct {
	s      *Server
	solids *sim.Solids
	frame  frontier.Frame
	reach  float64 // m round the middle of the place
	cell   float64 // m
	cells  map[[3]int]*stand
	order  []*stand
	buf    []protocol.Collider
}

type stand struct {
	key  [3]int // east and north in cells, height in half metres
	pos  sim.Vec
	to   []*stand
	from []*stand
	came *stand
	home bool // from here one gets back to where one came in
}

func (w *placeWalker) key(pos sim.Vec) [3]int {
	e, n := w.frame.Local(terrain.Normalize(pos))
	return [3]int{int(math.Round(e / w.cell)), int(math.Round(n / w.cell)), int(math.Round((pos.Len() - w.frame.R) / .5))}
}

// step walks from pos toward the middle of the cell (x, y) and says where that ends.
func (w *placeWalker) step(from sim.Vec, x, y int, mask uint16) (sim.Vec, bool) {
	goal := w.frame.At(float64(x)*w.cell, float64(y)*w.cell)
	st := sim.State{Pos: from, Grounded: true}
	up := terrain.Normalize(from)
	d := goal.Scale(from.Len()).Sub(from)
	look := terrain.Normalize(d.Sub(up.Scale(d.Dot(up))))
	st.Facing = look
	near := false
	for i := range 24 {
		up = terrain.Normalize(st.Pos)
		d = goal.Scale(st.Pos.Len()).Sub(st.Pos)
		d = d.Sub(up.Scale(d.Dot(up)))
		in := sim.Input{}
		if l := d.Len(); l > .12 {
			look = d.Scale(1 / l)
			in.MoveY = math.Min(1, l/(sim.WalkSpeed*sim.DT))
		} else if st.Grounded {
			near = true
			break
		}
		if i == 0 {
			in.ActionMask = mask
		}
		in.Look = look
		w.buf = w.solids.Near(w.buf[:0], st.Pos)
		in.Colliders = w.buf
		sim.Step(&st, in, look, w.s.terrain, sim.DT)
	}
	return st.Pos, near && !w.sunk(st.Pos)
}

// sunk is whether the feet at pos are in a floor or a stair: the body leans on it with
// its chest, 0.55 m too low. That comes of stairs whose foot is over the ground.
func (w *placeWalker) sunk(pos sim.Vec) bool {
	up := terrain.Normalize(pos)
	if pos.Len()-w.s.terrain.SampleRadius(up) < .05 {
		return false
	}
	knee := pos.Add(up.Scale(sim.BodySphereH - sim.BodyRadius - .05))
	for _, c := range w.buf {
		if c.Kind == protocol.ColliderSphere {
			continue
		}
		q := sim.Quat{-float64(c.Quat[0]), -float64(c.Quat[1]), -float64(c.Quat[2]), float64(c.Quat[3])}
		l := sim.Rotate(q, knee.Sub(sim.Vec{float64(c.Center[0]), float64(c.Center[1]), float64(c.Center[2])}))
		if math.Abs(l[0]) < float64(c.Half[0]) && math.Abs(l[1]) < float64(c.Half[1]) && math.Abs(l[2]) < float64(c.Half[2]) {
			return true
		}
	}
	return false
}

func (w *placeWalker) at(pos sim.Vec) *stand {
	k := w.key(pos)
	for _, dz := range []int{0, 1, -1} {
		if c := w.cells[[3]int{k[0], k[1], k[2] + dz}]; c != nil && math.Abs(c.pos.Len()-pos.Len()) < .45 {
			return c
		}
	}
	return nil
}

func (w *placeWalker) add(pos sim.Vec, came *stand) *stand {
	c := &stand{key: w.key(pos), pos: pos, came: came}
	w.cells[c.key] = c
	w.order = append(w.order, c)
	return c
}

func (w *placeWalker) flood(start sim.Vec) {
	w.cells = map[[3]int]*stand{}
	w.add(start, nil)
	for i := 0; i < len(w.order); i++ {
		w.look(w.order[i])
	}
}

// look finds where one gets from c in a step.
func (w *placeWalker) look(c *stand) {
	for _, d := range around {
		x, y := c.key[0]+d[0], c.key[1]+d[1]
		if math.Hypot(float64(x), float64(y))*w.cell > w.reach {
			continue
		}
		pos, ok := w.step(c.pos, x, y, 0)
		if !ok {
			continue
		}
		t := w.at(pos)
		if t == nil {
			t = w.add(pos, c)
		}
		c.to = append(c.to, t)
		t.from = append(t.from, c)
	}
}

// back marks from where one gets home, on foot or with a jump.
func (w *placeWalker) back() {
	mark := func(c *stand) {
		c.home = true
		for all := []*stand{c}; len(all) > 0; all = all[1:] {
			for _, f := range all[0].from {
				if !f.home {
					f.home = true
					all = append(all, f)
				}
			}
		}
	}
	mark(w.order[0])
	for _, c := range w.order {
		for _, d := range around {
			for far := 1; far <= 3 && !c.home; far++ {
				pos, _ := w.step(c.pos, c.key[0]+d[0]*far, c.key[1]+d[1]*far, sim.ActionJump)
				if q := w.at(pos); q != nil && q.home {
					mark(c)
				}
			}
		}
	}
}

// way is the shortest one from c to goal.
func (w *placeWalker) way(c, goal *stand, not map[*stand]bool) (way []*stand) {
	via := map[*stand]*stand{c: nil}
	for q := []*stand{c}; len(q) > 0; q = q[1:] {
		if q[0] == goal {
			for c := q[0]; via[c] != nil; c = via[c] {
				way = append(way, c)
			}
			slices.Reverse(way)
			return way
		}
		for _, n := range q[0].to {
			if _, been := via[n]; !been && !not[n] {
				via[n] = q[0]
				q = append(q, n)
			}
		}
	}
	return nil
}

// travel walks along way in one go, and gives where it is stuck. Who brushes a corner
// tries another way from where it stands, as a player does.
func (w *placeWalker) travel(pos sim.Vec, way []*stand) (sim.Vec, *stand) {
	st := sim.State{Pos: pos, Grounded: true, Facing: w.frame.East}
	look, not := w.frame.East, map[*stand]bool{}
	for i := 0; i < len(way); i++ {
		c := way[i]
		for still := 0; ; still++ {
			up := terrain.Normalize(st.Pos)
			d := w.frame.At(float64(c.key[0])*w.cell, float64(c.key[1])*w.cell).Scale(st.Pos.Len()).Sub(st.Pos)
			d = d.Sub(up.Scale(d.Dot(up)))
			if d.Len() < .12 {
				break
			}
			if still > 30 {
				here := w.at(st.Pos)
				if here == nil { // slid to where the flood did not come: on from there
					here = w.aside(&st)
				}
				if not[c] = true; here == nil || len(not) > 6 {
					return st.Pos, c
				}
				goal := way[len(way)-1]
				if way, i = w.way(here, goal, not), -1; len(way) == 0 {
					return st.Pos, c
				}
				break
			}
			look = d.Scale(1 / d.Len())
			w.buf = w.solids.Near(w.buf[:0], st.Pos)
			sim.Step(&st, sim.Input{Look: look, MoveY: math.Min(1, d.Len()/(sim.WalkSpeed*sim.DT)), Colliders: w.buf}, look, w.s.terrain, sim.DT)
		}
	}
	return st.Pos, nil
}

// marksOf is where the kit says one works, stands guard, fetches or goes in.
func marksOf(t *testing.T, id string) (marks []mark) {
	b, err := os.ReadFile("../../../art/structs/" + strings.Replace(strings.TrimPrefix(id, "struct."), ".", "_", 1) + ".solids.json")
	var doc struct{ Points []mark }
	if err == nil {
		err = json.Unmarshal(b, &doc)
	}
	if err != nil {
		t.Error(err)
	}
	return doc.Points
}

// aside steps or jumps from st to a stand near by from which one gets home.
func (w *placeWalker) aside(st *sim.State) *stand {
	k := w.key(st.Pos)
	for _, mask := range []uint16{0, sim.ActionJump} {
		for far := 1; far <= 3; far++ {
			for _, d := range around {
				pos, _ := w.step(st.Pos, k[0]+d[0]*far, k[1]+d[1]*far, mask)
				if c := w.at(pos); c != nil && c.home {
					*st = sim.State{Pos: pos, Grounded: true, Facing: st.Facing}
					return c
				}
			}
		}
	}
	return nil
}

type mark struct {
	Name string
	Pos  [3]float64
}

type placedPiece struct {
	ID               string
	East, North, Yaw float64
	Height           *float64
}

// near names the piece whose middle is nearest, and where in its own frame (x right, y ahead).
func near(put []placedPiece, e, n float64) (best string) {
	d := math.Inf(1)
	for _, p := range put {
		if q := math.Hypot(p.East-e, p.North-n); q < d {
			d = q
			sn, cs := math.Sincos(p.Yaw * math.Pi / 180)
			de, dn := e-p.East, n-p.North
			best = fmt.Sprintf("%s (%.1f, %.1f)", p.ID, de*cs-dn*sn, de*sn+dn*cs)
		}
	}
	return best
}

var around = [][2]int{{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}}

// Every small place of the frontier can be walked: a player gets to each spot its pieces
// have for work, guard, stores and doors, and out again, and comes to stand nowhere
// without a way back. One of each kind; SA_ALL=1 walks all of them (ten minutes), and
// SA_WALK=cave,mine-07 those whose names begin so.
func TestSmallPlacesAreWalked(t *testing.T) {
	if _, err := os.Stat("../../../art/structs"); err != nil {
		t.Skip("no art here")
	}
	s, err := NewPlanet("frontier")
	if err != nil {
		t.Fatal(err)
	}
	solids := sim.NewSolids(s.solid)
	names, _ := fs.Glob(data.Frontier(), "sites/*-[0-9][0-9]*.json")
	only, kinds := strings.Split(os.Getenv("SA_WALK"), ","), map[string]bool{}
	var wg sync.WaitGroup
	gate := make(chan bool, 4)
	for _, name := range names {
		id := strings.TrimSuffix(strings.TrimPrefix(name, "sites/"), ".json")
		kind := id[:strings.LastIndex(id, "-")]
		if only[0] != "" {
			if !slices.ContainsFunc(only, func(k string) bool { return strings.HasPrefix(id, k) }) {
				continue
			}
		} else if os.Getenv("SA_ALL") == "" && kinds[kind] {
			continue
		}
		kinds[kind] = true
		wg.Add(1)
		gate <- true
		go func() {
			defer func() { <-gate; wg.Done() }()
			b, _ := fs.ReadFile(data.Frontier(), name)
			var site struct{ Put []placedPiece }
			if err := json.Unmarshal(b, &site); err != nil {
				t.Error(err)
				return
			}
			walkPlace(t, s, solids, id, site.Put)
		}()
	}
	wg.Wait()
	if len(kinds) == 0 {
		t.Error("no place to walk")
	}
}

func walkPlace(t *testing.T, s *Server, solids *sim.Solids, id string, put []placedPiece) {
	middle := terrain.Normalize(sim.Vec(s.reg.Zones[id].OriginDir))
	f := frontier.FrameAt(middle, s.terrain.SampleRadius(middle)-s.reg.Planet.Radius)
	w := &placeWalker{s: s, solids: solids, frame: f, reach: 48, cell: .45}
	// from the first free spot near the middle
	var start sim.Vec
	for k := 0; k < 400 && start == (sim.Vec{}); k++ {
		a, r := float64(k)*2.4, .3*math.Sqrt(float64(k))
		d := f.At(r*math.Cos(a), r*math.Sin(a))
		p := d.Scale(s.terrain.SampleRadius(d))
		if q, ok := w.step(p, 0, 0, 0); (ok || k > 60) && q.Sub(p).Len() < 8 && math.Abs(q.Len()-p.Len()) < .6 {
			start = p
		}
	}
	if start == (sim.Vec{}) {
		t.Errorf("%s: nowhere to begin", id)
		return
	}
	w.flood(start)
	w.back()
	for _, c := range w.order {
		if e, n := f.Local(terrain.Normalize(c.pos)); !c.home {
			t.Errorf("%s: no way back from %s, %.1f m up", id, near(put, e, n), c.pos.Len()-f.R)
			break
		}
	}
	for _, p := range put {
		sn, cs := math.Sincos(p.Yaw * math.Pi / 180)
		foot := s.terrain.SampleRadius(f.At(p.East, p.North))
		if p.Height != nil {
			foot = f.R + *p.Height
		}
		for _, m := range marksOf(t, p.ID) {
			e, n := p.East+cs*m.Pos[0]+sn*m.Pos[2], p.North+cs*m.Pos[2]-sn*m.Pos[0]
			if math.Hypot(e, n) > w.reach-2 {
				continue
			}
			var goal *stand
			best := 1.0
			for _, c := range w.order {
				ce, cn := f.Local(terrain.Normalize(c.pos))
				if q := math.Hypot(ce-e, cn-n); q < best && math.Abs(c.pos.Len()-foot-m.Pos[1]) < 1.2 {
					best, goal = q, c
				}
			}
			if goal == nil {
				t.Errorf("%s: %s of %s is not reached", id, m.Name, p.ID)
				continue
			}
			var in []*stand
			for c := goal; c != nil; c = c.came {
				in = append(in, c)
			}
			slices.Reverse(in)
			end, at := w.travel(in[0].pos, in[1:])
			if at == nil {
				_, at = w.travel(end, w.way(goal, w.order[0], nil))
			}
			if at != nil {
				e, n := f.Local(terrain.Normalize(at.pos))
				t.Errorf("%s: on the way to %s of %s and back one is stuck at %s", id, m.Name, p.ID, near(put, e, n))
			}
		}
	}
}
