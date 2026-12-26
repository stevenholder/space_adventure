package frontier

import (
	"math"
	"slices"
	"strings"
)

// Point is a point of a way: where, and how high over the sea.
type Point struct {
	Dir Vec
	H   float64
}

// Way is a road, a track, a trail or a path to a local site.
type Way struct {
	ID     string // "C0-C5", or the site it goes to
	Kind   string // road, track, trail, spur, path, lane
	Width  float64
	Points []Point

	fixed []bool // heights that the plan of a site gives
}

// Bridge is where a way leaves the ground: straight from A to B.
type Bridge struct {
	Way   string
	A, B  Point
	Width float64
	Water float64 // under it, metres over the sea
}

const wayStep = 8.0 // metres between the points of a way

var widths = map[string]float64{"road": 12, "track": 7, "trail": 2.5, "spur": 5, "path": 2}
var grades = map[string]float64{"road": .07, "track": .10, "trail": .28, "spur": .12, "path": .32, "lane": .10}

// link is the way from the edge of a site's sheet to its middle, inward.
func (g *gen) link(id, to string) (pts []Point) {
	n, f := g.node[id], g.frame(id)
	if l := g.Layouts[id]; l != nil {
		for _, p := range l.Links[to] {
			h := n.Height
			if len(p) > 2 {
				h += p[2]
			}
			pts = append(pts, Point{f.At(p[0], p[1]), h})
		}
		if k := len(pts) - 1; k > 0 && pts[0].Dir.Dot(f.Up) > pts[k].Dir.Dot(f.Up) {
			slices.Reverse(pts) // the sheets round Stillwater give some of them from the middle outward
		}
	}
	if pts == nil {
		pts = []Point{{f.Up, n.Height}}
	}
	return pts
}

// lay makes a way through points that are far apart: corners rounded, a point every wayStep.
func lay(id, kind string, width float64, head, middle, tail []Point) *Way {
	w := &Way{ID: id, Kind: kind, Width: width}
	pts := slices.Concat(head, middle, tail)
	fix := make([]bool, len(pts))
	for i := range pts {
		fix[i] = i < len(head) || i >= len(pts)-len(tail)
	}
	for range 2 {
		p, q := []Point{pts[0]}, []bool{fix[0]}
		for i := 0; i+1 < len(pts); i++ {
			a, b := pts[i], pts[i+1]
			// no more than 12 m of each leg goes into a corner
			c := math.Min(.25, 12/math.Max(1, arc(a.Dir, b.Dir)))
			at := func(t float64) Point {
				h := lerp(a.H, b.H, t)
				if fix[i] != fix[i+1] { // only one of them has a height
					h = b.H
					if fix[i] {
						h = a.H
					}
				}
				return Point{unit(a.Dir.Scale(1 - t).Add(b.Dir.Scale(t))), h}
			}
			if i > 0 {
				p, q = append(p, at(c)), append(q, fix[i])
			}
			if i+2 < len(pts) {
				p, q = append(p, at(1-c)), append(q, fix[i+1])
			}
		}
		pts, fix = append(p, pts[len(pts)-1]), append(q, fix[len(fix)-1])
	}
	for i := 0; i+1 < len(pts); i++ {
		a, b := pts[i], pts[i+1]
		n := int(math.Ceil(arc(a.Dir, b.Dir) / wayStep))
		for k := range n {
			t := float64(k) / float64(n)
			w.Points = append(w.Points, Point{unit(a.Dir.Scale(1 - t).Add(b.Dir.Scale(t))), lerp(a.H, b.H, t)})
			w.fixed = append(w.fixed, fix[i] && fix[i+1])
		}
	}
	w.Points, w.fixed = append(w.Points, pts[len(pts)-1]), append(w.fixed, true)
	w.fixed[0] = true
	return w
}

// makeWays draws every way over the ground, without heights where the plan has none.
func (g *gen) makeWays() {
	for _, e := range g.Edges {
		head, tail := g.link(e.A, e.B), g.link(e.B, e.A)
		slices.Reverse(head)
		// The curve of the map, moved so that it meets the sheets' edges.
		from, to := head[len(head)-1].Dir, tail[0].Dir
		ra, rb := arc(from, g.frame(e.A).Up), arc(to, g.frame(e.B).Up)
		t0, t1 := 0.0, 1.0
		at := func(t float64) Vec { x, y := g.curve(e, t); return fromMap(x, y) }
		for t0 < .4 && arc(at(t0), g.frame(e.A).Up) < ra {
			t0 += .002
		}
		for t1 > .6 && arc(at(t1), g.frame(e.B).Up) < rb {
			t1 -= .002
		}
		da, db := from.Sub(at(t0)), to.Sub(at(t1))
		var middle []Point
		n := max(3, int(arc(from, to)/40))
		for i := 1; i < n; i++ {
			t := float64(i) / float64(n)
			d := at(lerp(t0, t1, t)).Add(da.Scale(1 - smooth(0, 1, t))).Add(db.Scale(smooth(0, 1, t)))
			d = unit(d)
			// a road that winds a little: nobody builds a kilometre with a ruler
			f := FrameAt(d, 0)
			k := 16 * smooth(0, .15, t) * smooth(1, .85, t)
			middle = append(middle, Point{Dir: f.At(k*noise(d, 260, 21), k*noise(d, 260, 22))})
		}
		g.around(middle)
		g.ways = append(g.ways, lay(e.A+"-"+e.B, e.Type, widths[e.Type], head, middle, tail))
	}
	// A path from each local site to the nearest point of its road.
	g.roads = len(g.ways)
	for _, l := range g.Locals {
		if strings.Contains(l.Access, "air") {
			continue
		}
		at := Dir(l.Lon, l.Lat)
		best, near := math.Inf(1), Point{}
		for _, w := range g.ways[:g.roads] {
			if w.ID == l.Via {
				for _, p := range w.Points {
					if d := arc(p.Dir, at); d < best {
						best, near = d, p
					}
				}
			}
		}
		if math.IsInf(best, 1) {
			continue
		}
		if best < 12 { // on the road itself
			continue
		}
		g.ways = append(g.ways, g.path(l, near))
	}
}

// path is the way from a point of a road to a local site.
func (g *gen) path(l Local, near Point) *Way {
	at := Dir(l.Lon, l.Lat)
	best := arc(near.Dir, at)
	var middle []Point
	n := max(2, int(best/45))
	for i := 1; i < n; i++ {
		t := float64(i) / float64(n)
		d := unit(near.Dir.Scale(1 - t).Add(at.Scale(t)))
		k := math.Min(38, best*.12) * math.Sin(math.Pi*t)
		middle = append(middle, Point{Dir: FrameAt(d, 0).At(k*noise(d, 190, 23)*1.6, k*noise(d, 190, 24)*1.6)})
	}
	g.around(middle)
	return lay(l.ID, l.Access, widths[l.Access], []Point{near}, middle, []Point{{Dir: at}})
}

// ashore is the point of a road nearest to d that is on no bridge: nothing turns off in the middle of one.
func (g *gen) ashore(road *Way, d Vec) Point {
	best, near := math.Inf(1), road.Points[0]
	for _, p := range road.Points {
		if s := arc(p.Dir, d); s < best && !slices.ContainsFunc(g.Bridges, func(b Bridge) bool {
			off, _ := toLine(metres(p.Dir), metres(b.A.Dir), metres(b.B.Dir))
			return b.Way == road.ID && off < 14
		}) {
			best, near = s, p
		}
	}
	return near
}

// around leads a way that the map draws through a lake along its shore.
func (g *gen) around(pts []Point) {
	const shore = 55.0
	for k, l := range lakes {
		mid := FrameAt(fromMap(1000+7*l.x, 1000+7*l.y), 0)
		off := func(d Vec) float64 { x, y := mapPoint(d); return atlas(x, y, 0).lake[k] }
		var in []int
		for i, p := range pts {
			if off(p.Dir) < shore {
				in = append(in, i)
			}
		}
		if len(in) < 2 {
			continue
		}
		turn := func(d Vec) float64 { e, n := mid.Local(d); return math.Atan2(e, n) }
		first, last := in[0], in[len(in)-1]
		a, b := turn(pts[first].Dir), turn(pts[last].Dir)
		b = a + math.Remainder(b-a, 2*math.Pi)
		for i := first; i <= last; i++ {
			s, c := math.Sincos(lerp(a, b, float64(i-first)/float64(last-first)))
			r := 60.0
			for r < 1600 && off(mid.At(r*s, r*c)) < shore {
				r += 4
			}
			pts[i].Dir = mid.At(r*s, r*c)
		}
	}
}

// profile gives a way its heights: near the ground, no steeper than its kind may
// be, and never lower than least says.
func (g *gen) profile(w *Way, ground func(Vec) float64, least func(i int) float64) {
	n := len(w.Points)
	h := make([]float64, n)
	for i, p := range w.Points {
		if w.fixed[i] {
			h[i] = p.H
		} else {
			h[i] = math.Max(least(i), ground(p.Dir))
		}
	}
	step := make([]float64, n) // to the next
	for i := range n - 1 {
		step[i] = grades[w.Kind] * arc(w.Points[i].Dir, w.Points[i+1].Dir)
	}
	// Average over about 100 m, but not into the sites.
	for range 60 {
		prev := h[0]
		for i := 1; i < n-1; i++ {
			v := h[i]
			if !w.fixed[i] {
				h[i] = (prev + 2*v + h[i+1]) / 4
			}
			prev = v
		}
	}
	cone := func(h []float64, sign float64) []float64 { // the smallest slope-limited line over (or under) h
		o := slices.Clone(h)
		for i := 1; i < n; i++ {
			o[i] = sign * math.Max(sign*o[i], sign*o[i-1]-step[i-1])
		}
		for i := n - 2; i >= 0; i-- {
			o[i] = sign * math.Max(sign*o[i], sign*o[i+1]-step[i])
		}
		return o
	}
	up, down := cone(h, 1), cone(h, -1)
	low := make([]float64, n)
	for i := range h {
		h[i] = (up[i] + down[i]) / 2
		low[i] = -far
		if !w.fixed[i] {
			low[i] = least(i)
		}
	}
	low = cone(low, 1)
	// What is fixed wins: from each fixed point the line leaves at the grade allowed.
	hi, lo := make([]float64, n), make([]float64, n)
	for i := range h {
		h[i] = math.Max(h[i], low[i])
		hi[i], lo[i] = far, -far
		if w.fixed[i] {
			hi[i], lo[i] = w.Points[i].H, w.Points[i].H
		}
	}
	hi, lo = cone(hi, -1), cone(lo, 1)
	for i := range h {
		if hi[i] >= lo[i] {
			h[i] = math.Max(lo[i], math.Min(hi[i], h[i]))
		} else {
			h[i] = (hi[i] + lo[i]) / 2 // the two ends are too far apart in height for the grade
		}
		if w.fixed[i] {
			h[i] = w.Points[i].H
		}
		w.Points[i].H = h[i]
	}
}

func unit(v Vec) Vec { return v.Scale(1 / v.Len()) }
