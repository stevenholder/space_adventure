package frontier

import (
	"cmp"
	"maps"
	"math"
	"runtime"
	"slices"
	"sync"

	"space-adventure/server/internal/terrain"
)

// The lattice of the world file (docs/FRONTIER.md).
const (
	latticeN     = 512
	latticeBlock = 16
	latticeSub   = 4
	low, high    = Radius - 60, Radius + 760
)

// pull is a point that draws the land around it to its own height, whole within
// near and not at all beyond away.
type pull struct {
	at         Vec // metres
	h          float64
	near, away float64
	fall       Vec // how the ground rises there, metres to a metre
}

// bed is a flat piece of ground, a road's or a pad's, with slopes around it.
type bed struct {
	a, b   Vec // a road's line, metres; a pad's middle is a
	ha, hb float64
	half   float64
	slope  float64 // of the cut and the fill beside it

	pad          bool
	east, north  Vec
	halfE, halfN float64
}

// channel is where water runs or stands: along a line, or inside a polygon.
type channel struct {
	dry    bool // a river's: a wash of sand
	a, b   Vec
	la, lb float64 // its surface, metres over the sea; NaN for a dry cut
	half   float64
	bed    float64 // its floor under the surface; for a site's cut, its height over the sea
	wall   float64 // how steep it rises
	river  bool

	poly  []([2]float64)
	frame Frame
}

type gen struct {
	*Plan
	shelf []float32
	ways  []*Way
	roads int // the first of ways that are edges of the map

	pulls     []pull
	pullIndex *index
	openIndex *index // way points, to keep the mountains off them
	openAt    []Vec
	openRoads int // the first of openAt that is no road
	beds      []bed
	bedIndex  *index
	channels  []channel
	chanIndex *index
	lanes     []*Way
	localH    map[string]float64

	towns   []town
	frosts  []town
	rusts   []town
	opens   []town
	Bridges []Bridge
}

// town is ground where nothing grows by itself.
type town struct {
	at Vec
	r  float64
}

func metres(d Vec) Vec { return d.Scale(Radius) }

const openFar = 900.0

// openness is 0 on the ways and 1 far from them; room is how far that is, in metres.
func (g *gen) openness(d Vec) (open, room float64) {
	p, best := metres(d), openFar
	for _, i := range g.openIndex.at(p) {
		k := 1.0
		if int(i) >= g.openRoads {
			k = 2.3 // a path and what it leads to want less room
		}
		best = math.Min(best, k*p.Sub(g.openAt[i]).Len())
	}
	best += 95*noise(d, 210, 14) + 45*noise(d, 80, 15) // no valley is as even as the road in it
	return math.Pow(smooth(35, 360, best), 1.25), best
}

// macro is the land with the wide valleys that the roads run in.
func (g *gen) macro(d Vec) nature {
	open, room := g.openness(d)
	n := g.natural(d, open, room)
	p := metres(d)
	var sum, weight, all float64
	for _, i := range g.pullIndex.at(p) {
		q := &g.pulls[i]
		s := p.Sub(q.at).Len()
		if s >= q.away {
			continue
		}
		k := 1 - s/q.away
		k = k * k / (s*s + 3000)
		sum += k * (q.h + q.fall.Dot(p.Sub(q.at))*math.Min(1, 60/(s+1)))
		weight += k
		u := math.Max(.02, (s-q.near)/(q.away-q.near))
		u *= u * u
		all += 1/(u*u) - 1
	}
	if weight > 0 { // as near as the nearest, without a crease where two are as near
		n.h = lerp(n.h, sum/weight, 1-smooth(0, 1, math.Pow(1+all, -1./6)))
	}
	return n
}

// ground is the finished ground and the water over it ; river: it is a narrow one, that the lattice could miss.
func (g *gen) ground(d Vec) (h, water float64, wet, river bool) {
	n := g.macro(d)
	p := metres(d)
	h = n.h
	near := far
	bs := g.bedIndex.at(p)
	for _, i := range bs {
		x, _ := g.beds[i].reach(p)
		near = math.Min(near, x)
	}
	h += detail(d, n) * smooth(1, 26, near)
	var sum, weight float64
	for _, i := range bs {
		b := &g.beds[i]
		x, level := b.reach(p)
		if x > 70 {
			continue
		}
		k := 1 / (x + .05)
		k *= k * k * (1 - smooth(45, 70, x))
		sum += k * math.Max(level-b.slope*x, math.Min(level+b.slope*x, h))
		weight += k
	}
	if weight > 0 {
		w := weight / (weight + 1e-6)
		h = lerp(h, sum/weight, w)
	}
	best := 60.0
	if n.q < best {
		best, water, wet = n.q, n.level, true
	}
	var stream *channel // the nearest piece of a river
	flow, surface, pond := 110.0, 0.0, 60.0
	for _, i := range g.chanIndex.at(p) {
		c := &g.channels[i]
		x, level := c.reach(p, d)
		if c.river {
			if x < flow {
				stream, flow, surface = c, x, level
			}
			continue
		}
		if x > 110 {
			continue
		}
		if x < 0 {
			h = math.Min(h, c.bed)
		} else {
			if !math.IsNaN(level) && x < 40 { // a lip, so that the water stays in; none towards a lake
				h = math.Max(h, lerp(h, math.Min(level+.7, c.bed+c.wall*x), smooth(-3.5, -1, n.h-level)))
			}
			h = math.Min(h, math.Max(c.bed+c.wall*x, c.bed))
		}
		if !math.IsNaN(level) {
			pond = math.Min(pond, x)
			if x < best && x < 24 {
				best, water, wet, river = x, level, true, true
			}
		}
	}
	if c := stream; c != nil && (!c.dry || near > 0) {
		if flow < 0 {
			in := 1 - (1+flow/c.half)*(1+flow/c.half)
			h = math.Min(h, surface-.25-(c.bed-.25)*in)
		} else {
			least := surface + math.Min(1, flow*.12) - .2
			keep := smooth(-3.5, -1.5, n.h-surface) * (1 - smooth(30, 60, flow)) * smooth(2, 12, pond)
			h = math.Max(h, lerp(h, least, keep))
			h = math.Min(h, surface+.45+flow*(.35+flow/70))
		}
		if !c.dry && flow < best && flow < 21 {
			water, wet, river = surface, true, true
		}
	}
	return h, water, wet, river
}

// reach is how far p is outside the bed, 0 on it, and how high the bed is there.
func (b *bed) reach(p Vec) (x, h float64) {
	if b.pad {
		q := p.Sub(b.a)
		e, n := math.Max(0, math.Abs(q.Dot(b.east))-b.halfE), math.Max(0, math.Abs(q.Dot(b.north))-b.halfN)
		return math.Max(0, math.Hypot(e, n)-b.half), b.ha
	}
	s, t := toLine(p, b.a, b.b)
	return math.Max(0, s-b.half), lerp(b.ha, b.hb, t)
}

// reach is how far p is outside the channel, negative in it, and its surface there.
func (c *channel) reach(p, d Vec) (x, level float64) {
	if c.poly == nil {
		s, t := toLine(p, c.a, c.b)
		return s - c.half, lerp(c.la, c.lb, t)
	}
	e, n := c.frame.Local(d)
	in, best := false, math.Inf(1)
	for i, a := range c.poly {
		b := c.poly[(i+1)%len(c.poly)]
		if (a[1] > n) != (b[1] > n) && e < (b[0]-a[0])*(n-a[1])/(b[1]-a[1])+a[0] {
			in = !in
		}
		s, _ := toLine(Vec{e, n}, Vec{a[0], a[1]}, Vec{b[0], b[1]})
		best = math.Min(best, s)
	}
	if in {
		best = -best
	}
	return best, c.la
}

// dug is how high the ground can be at most in and beside the channels at d, and
// the water in them; a wash is no obstacle, a road goes through it.
func (g *gen) dug(d Vec) (top, water float64) {
	p := metres(d)
	top, water = far, -far
	flow := 110.0
	for _, i := range g.chanIndex.at(p) {
		c := &g.channels[i]
		x, level := c.reach(p, d)
		if c.dry || x > 110 {
			continue
		}
		if c.river {
			if x < flow {
				flow = x
				t := level + .45 + math.Max(0, x)*(.35+math.Max(0, x)/70)
				if x < 7 {
					t = level - 1
				}
				top, water = math.Min(top, t), math.Max(water, level)
			}
			continue
		}
		if t := c.bed + c.wall*math.Max(0, x); t < top {
			top = t
		}
		if !math.IsNaN(level) && x < 3 {
			water = math.Max(water, level)
		}
	}
	return top, water
}

func (g *gen) addPull(at Vec, h, near, away float64) {
	p := metres(at)
	g.pullIndex.add(len(g.pulls), p, p, away)
	g.pulls = append(g.pulls, pull{at: p, h: h, near: near, away: away})
}

func (g *gen) addBed(b bed, r float64) {
	g.bedIndex.add(len(g.beds), b.a, b.b, r+72)
	g.beds = append(g.beds, b)
}

func (g *gen) addChannel(c channel, r float64) {
	g.chanIndex.add(len(g.channels), c.a, c.b, r+112)
	g.channels = append(g.channels, c)
}

// pad is how high a city has levelled the ground at d, the last pad laid.
func (g *gen) pad(d Vec) (h float64, ok bool) {
	for id, s := range g.Sites {
		n := g.node[id]
		if n == nil || arc(d, Dir(n.Lon, n.Lat)) > 600 {
			continue
		}
		e, r := g.frame(id).Local(d)
		for _, l := range s.Level {
			sin, cos := math.Sincos(l.Yaw * deg)
			x, y := e-l.East, r-l.North
			if math.Abs(x*cos-y*sin) < l.Width/2 && math.Abs(x*sin+y*cos) < l.Depth/2 {
				h, ok = n.Height+l.Height, true
			}
		}
	}
	return h, ok
}

// city: is d in or just outside a capital? The land there is laid out as it is, a small place takes it so.
func (g *gen) city(d Vec) bool {
	return slices.ContainsFunc(g.Nodes, func(n Node) bool { return n.Type == "capital" && arc(d, Dir(n.Lon, n.Lat)) < 420 })
}

// levelled makes a flat pad in the frame of a site.
func (g *gen) levelled(f Frame, l Level, sea float64) {
	s, c := math.Sincos(l.Yaw * deg)
	mid := f.At(l.East, l.North)
	k := Radius / f.R / 2
	b := bed{a: metres(mid), ha: sea + l.Height, slope: cmp.Or(l.Slope, .65), pad: true, halfE: l.Width * k, halfN: l.Depth * k,
		east: f.East.Scale(c).Add(f.North.Scale(-s)), north: f.East.Scale(s).Add(f.North.Scale(c))}
	b.b = b.a
	g.addBed(b, math.Hypot(b.halfE, b.halfN))
}

// where is the frame of a site and its height over the sea.
func (g *gen) where(id string) (Frame, float64) {
	if n := g.node[id]; n != nil {
		return g.frame(id), n.Height
	}
	i := slices.IndexFunc(g.Locals, func(l Local) bool { return l.ID == id })
	return FrameAt(Dir(g.Locals[i].Lon, g.Locals[i].Lat), g.localH[id]), g.localH[id]
}

func newGen(p *Plan) *gen {
	g := &gen{Plan: p, pullIndex: newIndex(240), openIndex: newIndex(320), bedIndex: newIndex(60), chanIndex: newIndex(90)}
	g.makeShelf()
	g.makeWays()
	for k, w := range g.ways {
		if k == g.roads {
			g.openRoads = len(g.openAt)
		}
		for i := 0; i < len(w.Points); i += 6 {
			if k >= g.roads && g.city(w.Points[i].Dir) {
				continue
			}
			m := metres(w.Points[i].Dir)
			g.openIndex.add(len(g.openAt), m, m, openFar)
			g.openAt = append(g.openAt, m)
		}
	}
	for _, l := range g.Locals {
		if g.city(Dir(l.Lon, l.Lat)) {
			continue
		}
		m := metres(Dir(l.Lon, l.Lat))
		g.openIndex.add(len(g.openAt), m, m, openFar)
		g.openAt = append(g.openAt, m)
	}
	bare := func(d Vec) float64 { return g.macro(d).h }

	g.makeCuts()
	// The rivers fall from where they rise, never up again.
	for _, r := range rivers {
		var line []Point
		for _, q := range r.points() {
			line = append(line, Point{Dir: fromMap(q[0], q[1])})
		}
		least, dry := make([]float64, len(line)), len(line)
		for _, id := range append(slices.Clone(r.least), r.dry) {
			if id == "" {
				continue
			}
			at := g.frame(id).Up
			k := 0
			for i := range line {
				if arc(line[i].Dir, at) < arc(line[k].Dir, at) {
					k = i
				}
				if id == r.dry && dry == len(line) && arc(line[i].Dir, at) < 420 {
					dry = i
				}
			}
			for i := range k + 1 {
				least[i] = math.Max(least[i], g.node[id].Height)
			}
		}
		level := far
		half := make([]float64, len(line))
		for i := range line {
			open, room := g.openness(line[i].Dir)
			n := g.natural(line[i].Dir, open, room)
			if n.q < 25 {
				least[i] = math.Max(least[i], n.level)
			}
			// Never higher than the place that it runs through.
			for _, k := range g.Nodes {
				if q := arc(line[i].Dir, g.frame(k.ID).Up); q < 330 {
					level = math.Min(level, k.Height-4.5+math.Max(0, q-200)*.05)
				}
			}
			level = math.Max(least[i], math.Min(level, n.h-1.6))
			line[i].H = level
			half[i] = lerp(5, r.wide/2, math.Sqrt(float64(i)/float64(len(line))))
		}
		for range 30 {
			for i := 1; i < len(line)-1; i++ {
				line[i].H = (line[i-1].H + 2*line[i].H + line[i+1].H) / 4
			}
		}
		for i := 0; i+1 < len(line); i++ {
			g.addChannel(channel{a: metres(line[i].Dir), b: metres(line[i+1].Dir), la: line[i].H, lb: line[i+1].H,
				half: half[i], bed: lerp(1.1, 2.6, float64(i)/float64(len(line))), river: true, dry: i >= dry}, half[i])
			if n := g.natural(line[i].Dir, 1, openFar); i%6 == 0 && n.h > line[i].H-1 {
				g.addPull(line[i].Dir, line[i].H+2.6, half[i]+12, 400)
			}
		}
	}

	g.localH = map[string]float64{}
	for i, w := range g.ways {
		if i >= g.roads { // from its road, which has heights by now, to the site
			road := g.ways[slices.IndexFunc(g.ways[:g.roads], func(o *Way) bool { return o.ID == g.local(w.ID).Via })]
			start := g.ashore(road, w.Points[0].Dir)
			if arc(start.Dir, w.Points[0].Dir) > 9 {
				l := g.local(w.ID)
				start = g.ashore(road, Dir(l.Lon, l.Lat))
				w = g.path(l, start)
				g.ways[i] = w
			}
			end := &w.Points[len(w.Points)-1]
			for k := len(w.Points) - 4; k >= 0; k-- { // a city has streets of its own, up to its edge
				if h, ok := g.pad(w.Points[k].Dir); ok {
					w.Points, w.fixed, start.H = w.Points[k:], w.fixed[k:], h
					break
				}
			}
			w.Points[0].H = start.H
			end.H = math.Max(3, bare(end.Dir))
			run := grades[w.Kind] * .8 * wayStep * float64(len(w.Points)-1)
			end.H = math.Max(start.H-run, math.Min(start.H+run, end.H))
			if h, ok := g.pad(end.Dir); ok { // on what a city has levelled
				end.H = h
			}
			if l := g.local(w.ID); l.Height != 0 {
				end.H = l.Height
			}
			g.localH[w.ID] = end.H
		}
		for k := range w.Points { // where it runs beside another way, it is as high
			m := metres(w.Points[k].Dir)
			near, fixed := 3+w.Width/2, w.fixed[k]
			for _, b := range g.bedIndex.at(m) {
				if x, h := g.beds[b].reach(m); !fixed && x < near {
					near, w.fixed[k], w.Points[k].H = x, true, h
				}
			}
			for _, l := range g.Locals { // and so it is across somebody's yard
				if h, ok := g.localH[l.ID]; ok && !w.fixed[k] && metres(Dir(l.Lon, l.Lat)).Sub(m).Len() < 27 {
					w.fixed[k], w.Points[k].H = true, h
				}
			}
		}
		over := make([]float64, len(w.Points)) // the river under it, or -far
		for k, p := range w.Points {
			over[k] = -far
			if top, water := g.dug(p.Dir); water > top {
				over[k] = water
			}
		}
		land := bare
		if from, to := w.Points[0], w.Points[len(w.Points)-1]; i >= g.roads && g.city(to.Dir) { // straight on over a city's ground
			land = func(d Vec) float64 { return lerp(from.H, to.H, math.Min(1, arc(from.Dir, d)/arc(from.Dir, to.Dir))) }
		}
		g.profile(w, land, func(k int) float64 {
			least := 3.0
			if n := g.natural(w.Points[k].Dir, 0, 0); n.q < 60 {
				least = math.Max(least, n.level+2.5)
			}
			if over[k] > -far {
				least = math.Max(least, over[k]+4)
			}
			return least
		})
		g.build(w)
	}
	for _, l := range g.Locals {
		if _, ok := g.localH[l.ID]; !ok {
			d := Dir(l.Lon, l.Lat)
			g.localH[l.ID] = math.Max(5, bare(d))
			near := 13.0
			for _, w := range g.ways[:g.roads] { // on the road itself
				for i := 0; i+1 < len(w.Points); i++ {
					p, q := w.Points[i], w.Points[i+1]
					a, b, whole := arc(p.Dir, d), arc(q.Dir, d), arc(p.Dir, q.Dir)
					t := 0.0
					if whole > 0 {
						t = math.Max(0, math.Min(1, (a*a-b*b+whole*whole)/(2*whole*whole)))
					}
					if off := math.Sqrt(math.Max(0, a*a-t*t*whole*whole)); off < near {
						near, g.localH[l.ID] = off, p.H+(q.H-p.H)*t
					}
				}
			}
		}
	}
	g.makeSites()
	return g
}

func (g *gen) local(id string) Local {
	return g.Locals[slices.IndexFunc(g.Locals, func(l Local) bool { return l.ID == id })]
}

// build puts a way with its heights on the ground: bridges where the ground is dug
// away under it, a bed everywhere else.
func (g *gen) build(w *Way) {
	n := len(w.Points)
	span, over := make([]bool, n), make([]float64, n)
	for i, p := range w.Points {
		var top float64
		top, over[i] = g.dug(p.Dir)
		span[i] = top < p.H-1.2
	}
	for i := 0; i < n; i++ {
		if !span[i] {
			continue
		}
		j := i
		for k := i; k < min(n, j+6); k++ { // a short piece of bank between two is a pier
			if span[k] {
				j = k
			}
		}
		a, b := max(0, i-1), min(n-1, j+1)
		water := -far
		for k := a; k <= b; k++ {
			span[k] = true
			if over[k] < w.Points[k].H {
				water = math.Max(water, over[k])
			}
		}
		i = b
		if g.laidOut(w.Points[(a+b)/2].Dir) { // it has its decks where its plan draws the way
			continue
		}
		g.Bridges = append(g.Bridges, Bridge{w.ID, w.Points[a], w.Points[b], w.Width, water})
		// A deck is straight: so is the way on it.
		for k := a + 1; k < b; k++ {
			t := float64(k-a) / float64(b-a)
			w.Points[k] = Point{unit(w.Points[a].Dir.Scale(1 - t).Add(w.Points[b].Dir.Scale(t))), lerp(w.Points[a].H, w.Points[b].H, t)}
		}
	}
	for i := 0; i+1 < n; i++ {
		a, b := w.Points[i], w.Points[i+1]
		if !span[i] || !span[i+1] {
			g.addBed(bed{a: metres(a.Dir), b: metres(b.Dir), ha: a.H, hb: b.H, half: w.Width/2 + 1.2, slope: .55}, w.Width/2+1)
		}
		if i%4 == 0 {
			near, away := 34.0, 430.0
			if w.Kind == "path" || w.Kind == "trail" {
				near, away = 12, 230
			} else if w.Kind == "spur" {
				near, away = 20, 300
			}
			if (w.Kind == "path" || w.Kind == "spur") && g.city(a.Dir) {
				near, away = 10, 40
			}
			g.addPull(a.Dir, a.H, near, away)
		}
	}
}

// laidOut says that d is in a site with a file of its own, which has its own bridges.
func (g *gen) laidOut(d Vec) bool {
	for id := range g.Sites {
		if n, l := g.node[id], g.Layouts[id]; n != nil && l != nil && arc(d, g.frame(id).Up) < l.Span/2 {
			return true
		}
	}
	return false
}

// makeCuts digs the basins and gorges of the places on the map: before the roads,
// which must know where they need a bridge.
func (g *gen) makeCuts() {
	for _, n := range g.Nodes {
		f, l := g.frame(n.ID), g.Layouts[n.ID]
		if s := g.Sites[n.ID]; s != nil {
			if s.Frost > 0 {
				g.frosts = append(g.frosts, town{metres(f.Up), s.Frost})
			}
			if s.Open > 0 {
				g.opens = append(g.opens, town{metres(f.Up), s.Open})
			}
			if s.Rust > 0 {
				g.rusts = append(g.rusts, town{metres(f.Up), s.Rust})
			}
			for _, c := range s.Cut {
				g.cut(f, c, n.Height, cmp.Or(c.Wall, 2.5))
			}
			continue
		}
		if n.ID == "Y1" { // the wash under the truss, and the water of Reed Gate
			g.cut(f, Cut{Polygon: shores(f, 200, -200, -84, 84, 14, 0)}, n.Height, .95)
		} else if n.ID == "Z1" {
			water := 0.0
			g.cut(f, Cut{Polygon: shores(f, 460, -186, -122, 122, 24, .75), Depth: -3, Water: &water}, n.Height, .35)
		}
		if len(l.Banks) > 0 { // Stillwater's shores: north, west shore, east shore
			var poly [][2]float64
			for _, b := range l.Banks {
				poly = append(poly, [2]float64{b[1], b[0]})
			}
			last := l.Banks[len(l.Banks)-1]
			poly = append(poly, [2]float64{last[1] - 60, last[0] + 420}, [2]float64{last[2] + 40, last[0] + 420})
			for _, b := range slices.Backward(l.Banks) {
				poly = append(poly, [2]float64{b[2], b[0]})
			}
			water := -6.0
			g.cut(f, Cut{Polygon: poly, Depth: -12, Water: &water}, n.Height, .8)
		}
	}
}

// makeSites levels the pads and digs the basins of every place.
func (g *gen) makeSites() {
	for _, n := range g.Nodes {
		f, l := g.frame(n.ID), g.Layouts[n.ID]
		span := 200.0
		if l != nil {
			span = l.Span
		}
		if n.Type == "capital" || n.Type == "town" {
			g.towns = append(g.towns, town{metres(f.Up), span * .46})
		}
		if l == nil || !l.Heights {
			r := span * .42
			for e := -r; e <= r; e += r / 3 {
				for no := -r; no <= r; no += r / 3 {
					if math.Hypot(e, no) <= r*1.01 {
						g.addPull(f.At(e, no), n.Height, 40, 320)
						if l != nil {
							q := &g.pulls[len(g.pulls)-1]
							q.h += l.Fall[0]*e + l.Fall[1]*no
							q.fall = f.East.Scale(l.Fall[0]).Add(f.North.Scale(l.Fall[1]))
						}
					}
				}
			}
		}
		if n.Type == "capital" { // the port, whatever stands around it
			g.addBed(bed{a: metres(f.Up), b: metres(f.Up), ha: n.Height, half: 150, slope: .5, pad: true, east: f.East, north: f.North}, 150)
		}
		if g.Sites[n.ID] != nil || l == nil {
			continue
		}
		for _, p := range l.Pads {
			h := 0.0
			if l.Heights {
				h = num(p[5])
			}
			if l.Heights && h > 8 {
				continue // a booth up on a bridge or a gallery
			}
			g.levelled(f, Level{num(p[1]), num(p[2]), num(p[3]) + 5, num(p[4]) + 5, h, 0, 0}, n.Height)
		}
		if len(l.Apron) > 0 {
			g.levelled(f, Level{101, 47.5, 116, 80, 0, 0, 0}, n.Height)
		}
		for _, lane := range l.Lanes {
			w := &Way{Kind: "lane", Width: num(lane[0])}
			var pts []Point
			for _, q := range lane[1:] {
				v := q.([]any)
				h := n.Height
				if len(v) > 2 {
					h += num(v[2])
				}
				pts = append(pts, Point{f.At(num(v[0]), num(v[1])), h})
			}
			for i := 0; i+1 < len(pts); i++ {
				if l.Heights && math.Max(pts[i].H, pts[i+1].H) > n.Height+8 {
					continue // stairs
				}
				g.addBed(bed{a: metres(pts[i].Dir), b: metres(pts[i+1].Dir), ha: pts[i].H, hb: pts[i+1].H, half: w.Width/2 + .6, slope: .6}, w.Width)
			}
			w.ID, w.Points = n.ID, pts
			g.lanes = append(g.lanes, w)
		}
	}
	for _, l := range g.Locals {
		at := Dir(l.Lon, l.Lat)
		away := 230.0
		if g.city(at) {
			away = 50
		}
		g.addPull(at, g.localH[l.ID], 34, away)
		if g.Sites[l.ID] != nil {
			continue
		}
		r := map[string]float64{"hamlet": 60, "farm": 52, "mine": 46, "research": 42, "service": 46, "checkpoint": 26, "radio": 22,
			"bunker": 20, "habitat": 18, "cave": 14, "wreck": 16}[l.Type] / 2
		g.addBed(bed{a: metres(at), b: metres(at), ha: g.localH[l.ID], half: r, slope: .4, pad: true, east: FrameAt(at, 0).East, north: FrameAt(at, 0).North}, r)
	}
	for _, id := range slices.Sorted(maps.Keys(g.Sites)) { // in one order, so that every start makes the same planet
		s := g.Sites[id]
		f, h := g.where(id)
		for _, l := range s.Level {
			g.levelled(f, l, h)
		}
		if g.node[id] == nil {
			for _, c := range s.Cut {
				g.cut(f, c, h, cmp.Or(c.Wall, 2.5))
			}
		}
		for _, r := range s.Roads {
			w := &Way{ID: id, Kind: "lane", Width: r.Width}
			for _, p := range r.Points {
				w.Points = append(w.Points, Point{f.At(p[0], p[1]), h + p[2]})
			}
			for i := 0; i+1 < len(w.Points); i++ {
				a, b := w.Points[i], w.Points[i+1]
				g.addBed(bed{a: metres(a.Dir), b: metres(b.Dir), ha: a.H, hb: b.H, half: r.Width/2 + .6, slope: .6}, r.Width)
			}
			g.lanes = append(g.lanes, w)
		}
	}
}

// shores is a ragged basin from north to south, between two banks; it bends west in
// the north.
func shores(f Frame, north, south, west, east, ragged, bend float64) (p [][2]float64) {
	for n := south; n <= north; n += 12 {
		p = append(p, [2]float64{west - bend*math.Max(0, n-130) + ragged*noise(f.At(west, n), 70, 31), n})
	}
	for n := north; n >= south; n -= 12 {
		p = append(p, [2]float64{east - bend*math.Max(0, n-130) + ragged*noise(f.At(east, n), 70, 32), n})
	}
	return p
}

// cut digs a channel or a basin in the frame of a site.
func (g *gen) cut(f Frame, c Cut, sea, wall float64) {
	level := math.NaN()
	if c.Water != nil {
		level = sea + *c.Water
	}
	if len(c.Polygon) > 2 {
		var mid [2]float64
		for _, p := range c.Polygon {
			mid[0] += p[0] / float64(len(c.Polygon))
			mid[1] += p[1] / float64(len(c.Polygon))
		}
		r := 0.0
		for _, p := range c.Polygon {
			r = math.Max(r, math.Hypot(p[0]-mid[0], p[1]-mid[1]))
		}
		at := metres(f.At(mid[0], mid[1]))
		g.addChannel(channel{a: at, b: at, la: level, lb: level, bed: sea + c.Depth, wall: wall, poly: c.Polygon, frame: f}, r)
		return
	}
	for i := 0; i+1 < len(c.Points); i++ {
		a, b := c.Points[i], c.Points[i+1]
		g.addChannel(channel{a: metres(f.At(a[0], a[1])), b: metres(f.At(b[0], b[1])), la: level, lb: level,
			half: c.Width / 2, bed: sea + c.Depth, wall: wall}, c.Width/2)
	}
}

func parallel(n int, do func(i int)) {
	var wg sync.WaitGroup
	next := make(chan int, n)
	for i := range n {
		next <- i
	}
	close(next)
	for range max(1, min(16, runtime.GOMAXPROCS(0))) {
		wg.Go(func() {
			for i := range next {
				do(i)
			}
		})
	}
	wg.Wait()
}

// lattice measures the ground everywhere.
func (g *gen) lattice() *terrain.Fine {
	const n, blocks, m = latticeN, latticeN / latticeBlock, latticeBlock * latticeSub
	f := &terrain.Fine{N: n, Block: latticeBlock, Sub: latticeSub, Low: low, High: high, Tiles: map[int][]uint16{}}
	at := func(face int, row, col, per float64) Vec {
		return terrain.Normalize(terrain.DirOf(face, 2*col/per-1, 2*row/per-1))
	}
	const w = n + 3 // one more all around, for the shore
	type node struct {
		h, water float64
		wet, riv bool
	}
	coarse := make([]node, terrain.NumFaces*w*w)
	parallel(terrain.NumFaces*w, func(i int) {
		face, row := i/w, i%w-1
		for col := -1; col <= n+1; col++ {
			h, water, wet, riv := g.ground(at(face, float64(row), float64(col), n))
			coarse[i*w+col+1] = node{h, water, wet, riv}
		}
	})
	for face := range terrain.NumFaces {
		f.Grid[face], f.Water[face] = make([]uint16, (n+1)*(n+1)), make([]uint16, (n+1)*(n+1))
		for row := range n + 1 {
			for col := range n + 1 {
				i, k := row*(n+1)+col, (face*w+row+1)*w+col+1
				c := coarse[k]
				f.Grid[face][i] = f.Code(Radius + c.h)
				sea, under := false, false
				for dr := -1; dr <= 1; dr++ {
					for dc := -1; dc <= 1; dc++ {
						q := coarse[k+dr*w+dc]
						sea = sea || q.h < .1
						under = under || q.wet && q.h < q.water+.1
					}
				}
				if c.wet && (under || c.riv) {
					f.Water[face][i] = f.Code(Radius + c.water)
				} else if sea {
					f.Water[face][i] = f.Code(Radius)
				} else { // under the bank, so that the water ends where the ground rises out of it
					for _, o := range [8]int{-w - 1, -w, -w + 1, -1, 1, w - 1, w, w + 1} {
						if q := coarse[k+o]; q.wet && (q.riv || q.h < q.water+.1) && c.h > q.water {
							f.Water[face][i] = f.Code(Radius + q.water)
							break
						}
					}
				}
			}
		}
	}
	var keys []int
	for key := range terrain.NumFaces * blocks * blocks {
		face, row, col := key/(blocks*blocks), key/blocks%blocks*latticeBlock, key%blocks*latticeBlock
		for r := row; r <= row+latticeBlock; r++ {
			for c := col; c <= col+latticeBlock; c++ {
				if coarse[(face*w+r+1)*w+c+1].h > -7 {
					keys = append(keys, key)
					r = n * 2
					break
				}
			}
		}
	}
	tiles := make([][]uint16, len(keys))
	for i, key := range keys {
		tiles[i] = make([]uint16, (m+1)*(m+1))
		f.Tiles[key] = tiles[i]
	}
	parallel(len(keys), func(i int) {
		face, row, col := keys[i]/(blocks*blocks), keys[i]/blocks%blocks, keys[i]%blocks
		// An edge beside a block without fine heights lies on the coarse line.
		plain := func(dr, dc float64) bool {
			d := at(face, float64(row)+.5+dr*.501, float64(col)+.5+dc*.501, blocks)
			o, u, v := terrain.FaceOf(d)
			r, c := min(blocks-1, int((v+1)/2*blocks)), min(blocks-1, int((u+1)/2*blocks))
			return f.Tiles[f.TileKey(o, r, c)] == nil
		}
		up, down, left, right := plain(-1, 0), plain(1, 0), plain(0, -1), plain(0, 1)
		for r := range m + 1 {
			for c := range m + 1 {
				y, x := float64(row*m+r)/latticeSub, float64(col*m+c)/latticeSub
				var h float64
				if r%latticeSub == 0 && c%latticeSub == 0 {
					h = coarse[(face*w+int(y)+1)*w+int(x)+1].h
				} else if r == 0 && up || r == m && down {
					a, t := math.Modf(x)
					k := (face*w+int(y)+1)*w + int(a) + 1
					h = lerp(coarse[k].h, coarse[k+1].h, t)
				} else if c == 0 && left || c == m && right {
					a, t := math.Modf(y)
					k := (face*w+int(a)+1)*w + int(x) + 1
					h = lerp(coarse[k].h, coarse[k+w].h, t)
				} else {
					h, _, _, _ = g.ground(at(face, y, x, n))
				}
				tiles[i][r*(m+1)+c] = f.Code(Radius + h)
			}
		}
	})
	return f
}
