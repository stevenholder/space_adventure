package defs

import (
	"cmp"
	"hash/fnv"
	"math"
	"slices"
	"strings"

	"space-adventure/server/internal/frontier"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

// What stands along the frontier's roads, by rule: signposts at both ends, a name
// board and a lamp where a small place's way turns off, kilometre stones, a rail
// where the land falls away, marker posts round the outside of a bend, warning
// signs, drains at the low points, cairns along the trails, and every few hundred
// metres something to look at. All of it follows from the map, so every start of
// the server makes the same. Nothing stands on a way, in a place or in a tree.

const (
	verge     = .5 // metres that stay free between the edge of a way and what stands by it
	placeRoom = 8  // round what stands in a place
)

// scene is a group that stands by itself beside a road: its middle piece first, the
// others right of it and on beyond, seen from the road, and turned from facing it.
type scene struct {
	name  string
	where string // roads, trails, or both when it is empty
	land  string // ice, land, or both when it is empty
	room  float64
	parts []part
}

type part struct {
	id               string
	right, off, turn float64
}

var scenes = []scene{
	{"burnt truck", "road", "land", 6, []part{{"common.wreck_truck", 0, 0, 78}, {"common.drums", 5.2, 1.5, 20}}},
	{"rest", "", "land", 6, []part{{"wild.campfire", 0, 0, 0}, {"wild.woodpile", -3.6, 1.6, 40}, {"wild.stores", 3.4, 2, 200}}},
	{"shrine", "", "", 5, []part{{"wild.shrine", 0, 0, 0}, {"wild.cairn", -3, .6, 0}, {"wild.cairn", 3.2, 1, 90}}},
	{"stacked freight", "road", "land", 7, []part{{"FREIGHT", 0, 0, 84}, {"common.pallet", 4.6, -.6, 10}, {"common.crates", 4.8, 2.4, 70}}},
	{"flat tyre", "road", "land", 6, []part{{"wild.rover_jacked", 0, 0, 100}, {"wild.tyres", 4.4, .5, 0}}},
	{"road works", "road", "", 7, []part{{"common.lightmast", 0, 0, 0}, {"common.barrier", -3.4, -1.4, 0}, {"common.barrier", -5.8, -1.2, 8}, {"common.generator", 3.4, .8, 90}}},
	{"standing stones", "", "land", 6, []part{{"wild.menhir", 0, 0, 0}, {"wild.menhir", -3.2, 1.2, 35}, {"wild.menhir", 3.4, 2.2, 300}}},
	{"truck on its side", "road", "land", 7, []part{{"common.wreck_side", 0, 0, 64}, {"wild.scatter", -5.6, .8, 0}}},
	{"flags", "", "", 5, []part{{"wild.flags", 0, 0, 0}, {"wild.cairn", 0, 2.4, 0}}},
	{"survey", "", "", 5, []part{{"wild.tripod", 0, 0, 0}, {"wild.gauge", 3.4, 1, 0}, {"wild.cores", -3.8, 1.4, 160}}},
	{"torn cab", "road", "land", 5, []part{{"common.wreck_cab", 0, 0, 30}, {"wild.engine_rust", 4.4, 1.6, 70}}},
	{"bones", "", "land", 9, []part{{"wild.bones", 0, 0, 70}}},
	{"graves", "", "", 5, []part{{"wild.graves", 0, 0, 0}, {"wild.cairn", 3.6, 1, 0}}},
	{"fallen engine", "", "", 6, []part{{"wild.engine", 0, 0, 50}, {"wild.scatter", 4.4, 1, 0}}},
	{"dead crawler", "road", "ice", 8, []part{{"wild.crawler_ice", 0, 0, 80}, {"wild.drift", -5.5, 1.5, 20}}},
	{"stores in the snow", "", "ice", 6, []part{{"wild.stores", 0, 0, 0}, {"wild.drift", 5, 1.5, 70}}},
	{"walker", "", "land", 8, []part{{"wild.walker", 0, 0, 20}}},
}

// The colours of a side: who holds the place nearest to the road here.
var sideLamp = map[string]string{"compact": "struct.compact.lamp", "league": "struct.league.lamppost", "assembly": "struct.assembly.lamp"}
var sideFreight = map[string]string{"compact": "struct.compact.container", "league": "struct.league.freight", "assembly": "struct.common.crates"}

// boards are the small places with a board where their way turns off.
var boards = []string{"service", "checkpoint", "farm", "mine", "radio", "research", "hamlet"}

// ComposeRoadside stands them in the world: what is solid of them, and what is drawn.
func ComposeRoadside(reg *Registry, field *terrain.Field) (colliders []protocol.Collider, props []protocol.Prop, err error) {
	if reg.Planet.ID != "frontier" || reg.kit == nil {
		return nil, nil, nil
	}
	w, err := frontier.Open()
	if err != nil {
		return nil, nil, err
	}
	r := newRoadside(reg.kit, w, field)
	for _, way := range r.ways {
		r.dress(way)
	}
	return r.cs, r.ps, nil
}

// road is a way with its length measured.
type road struct {
	*frontier.Way
	at []float64 // metres from its start to each point
}

func (r *road) long() float64 { return r.at[len(r.at)-1] }

type spot struct {
	at terrain.Vec // on the datum
	r  float64
}

type cells map[[3]int][]spot

const cellSize = 32.0

func cellOf(p terrain.Vec) [3]int {
	return [3]int{int(math.Floor(p[0] / cellSize)), int(math.Floor(p[1] / cellSize)), int(math.Floor(p[2] / cellSize))}
}

func (c cells) add(at terrain.Vec, r float64) { k := cellOf(at); c[k] = append(c[k], spot{at, r}) }

// near says whether a spot is less than its own radius and r from p; r and it together stay under a cell.
func (c cells) near(p terrain.Vec, r float64) bool {
	k := cellOf(p)
	for x := -1; x <= 1; x++ {
		for y := -1; y <= 1; y++ {
			for z := -1; z <= 1; z++ {
				for _, s := range c[[3]int{k[0] + x, k[1] + y, k[2] + z}] {
					if s.at.Sub(p).Len() < s.r+r {
						return true
					}
				}
			}
		}
	}
	return false
}

type leg struct {
	a, b terrain.Vec
	half float64
	id   string
}

type roadside struct {
	kit    Kit
	w      *frontier.World
	field  *terrain.Field
	datum  float64
	ways   []*road
	legs   map[[3]int][]leg // of all ways, in cells
	plants cells
	places cells // what stands in a place
	own    cells // what stands here already
	owners []frontier.Node
	count  map[string]int // of each rule, for the test
	cs     []protocol.Collider
	ps     []protocol.Prop
}

func newRoadside(kit Kit, w *frontier.World, field *terrain.Field) *roadside {
	r := &roadside{kit: kit, w: w, field: field, datum: field.Datum(), legs: map[[3]int][]leg{},
		plants: cells{}, places: cells{}, own: cells{}, count: map[string]int{}}
	for _, way := range w.Ways() {
		q := &road{Way: way, at: []float64{0}}
		for i := 0; i+1 < len(way.Points); i++ {
			a, b := way.Points[i].Dir.Scale(r.datum), way.Points[i+1].Dir.Scale(r.datum)
			long := b.Sub(a).Len()
			q.at = append(q.at, q.at[i]+long)
			// into every cell that it comes near
			seen := map[[3]int]bool{}
			for s := 0.; ; s = min(long, s+8) {
				k := cellOf(a.Add(b.Sub(a).Scale(s / max(long, 1e-9))))
				if !seen[k] {
					seen[k] = true
					r.legs[k] = append(r.legs[k], leg{a, b, way.Width / 2, way.ID})
				}
				if s >= long {
					break
				}
			}
		}
		if way.Kind != "lane" && q.long() > 60 {
			r.ways = append(r.ways, q)
		}
	}
	slices.SortStableFunc(r.ways, func(a, b *road) int { return cmp.Compare(a.ID, b.ID) })
	for _, p := range w.Flora {
		d := p.Dir()
		r.plants.add(d.Scale(r.datum), w.Reach(p))
	}
	for id, s := range w.Sites {
		var f frontier.Frame
		if k := slices.IndexFunc(w.Nodes, func(n frontier.Node) bool { return n.ID == id }); k >= 0 {
			f = frontier.FrameAt(frontier.Dir(w.Nodes[k].Lon, w.Nodes[k].Lat), w.Nodes[k].Height)
		} else if k := slices.IndexFunc(w.Locals, func(l frontier.Local) bool { return l.ID == id }); k >= 0 {
			f = frontier.FrameAt(frontier.Dir(w.Locals[k].Lon, w.Locals[k].Lat), 0)
		} else {
			continue
		}
		for _, p := range s.Put {
			r.places.add(f.At(p.East, p.North).Scale(r.datum), placeRoom)
		}
	}
	for _, n := range w.Nodes {
		if n.Owner != "" {
			r.owners = append(r.owners, n)
		}
	}
	return r
}

// place is a point of a way: the way on, and right of it.
type place struct {
	up, ahead, right terrain.Vec
	h                float64 // of the way, over the datum
}

func (r *roadside) on(w *road, s float64) place {
	s = max(0, min(w.long(), s))
	i := max(1, min(len(w.at)-1, sortSearch(w.at, s)))
	a, b := w.Points[i-1], w.Points[i]
	t := (s - w.at[i-1]) / max(1e-9, w.at[i]-w.at[i-1])
	up := terrain.Normalize(a.Dir.Scale(1 - t).Add(b.Dir.Scale(t)))
	ahead := b.Dir.Sub(a.Dir)
	ahead = terrain.Normalize(ahead.Sub(up.Scale(ahead.Dot(up))))
	return place{up, ahead, terrain.Cross(up, ahead), a.H + (b.H-a.H)*t}
}

func sortSearch(at []float64, s float64) int {
	i, _ := slices.BinarySearch(at, s)
	return i
}

// beside is a point off metres to the right of a way's middle (to the left if less than 0), and the ground there.
func (r *roadside) beside(p place, off, on float64) (dir terrain.Vec, ground float64) {
	dir = terrain.Normalize(p.up.Scale(r.datum).Add(p.right.Scale(off)).Add(p.ahead.Scale(on)))
	return dir, r.field.SampleRadius(dir) - r.datum
}

// turn is how much a way bends within 16 m before and after s, in radians, to the right.
func (r *roadside) turn(w *road, s float64) float64 {
	a, b := r.on(w, s-16), r.on(w, s+16)
	return math.Asin(max(-1, min(1, b.ahead.Dot(a.right))))
}

// roll is a number from 0 to 1 that belongs to a way, a rule and a count.
func roll(way, rule string, k int) float64 {
	h := fnv.New64a()
	h.Write([]byte(way + "/" + rule + string(rune('A'+k%64)) + string(rune('A'+k/64))))
	x := h.Sum64()
	x ^= x >> 33
	x *= 0xff51afd7ed558ccd
	x ^= x >> 33
	return float64(x>>11) / (1 << 53)
}

// free says whether a round of radius r at dir stands on no way, in no place, no tree and nothing else, on dry ground.
func (r *roadside) free(dir terrain.Vec, size float64) bool {
	at := dir.Scale(r.datum)
	if r.places.near(at, size) || r.plants.near(at, size) || r.own.near(at, size) || r.wet(dir) {
		return false
	}
	return r.offWays(at, size+verge)
}

// offWays says whether at is at least so far from the edge of every way.
func (r *roadside) offWays(at terrain.Vec, far float64) bool {
	k := cellOf(at)
	for x := -1; x <= 1; x++ {
		for y := -1; y <= 1; y++ {
			for z := -1; z <= 1; z++ {
				for _, l := range r.legs[[3]int{k[0] + x, k[1] + y, k[2] + z}] {
					ab := l.b.Sub(l.a)
					t := max(0, min(1, at.Sub(l.a).Dot(ab)/max(1e-9, ab.Dot(ab))))
					if at.Sub(l.a.Add(ab.Scale(t))).Len() < l.half+far {
						return false
					}
				}
			}
		}
	}
	return true
}

func (r *roadside) wet(dir terrain.Vec) bool {
	w := r.w.Fine.WaterAt(dir) - frontier.Radius
	h := r.field.SampleRadius(dir) - r.datum
	return h < .6 || w > 0 && w > h-.3
}

// bridged says whether a way is on a bridge within far metres of s.
func (r *roadside) bridged(p place, far float64) bool {
	for _, b := range r.w.Bridges {
		mid := terrain.Normalize(b.A.Dir.Add(b.B.Dir))
		half := b.B.Dir.Sub(b.A.Dir).Len() * r.datum / 2
		if mid.Sub(p.up).Len()*r.datum < half+far {
			return true
		}
	}
	return false
}

// put stands a piece on the ground at dir, or up metres over it, its front along z.
func (r *roadside) put(id string, dir terrain.Vec, h float64, y, z terrain.Vec) {
	c, p := r.kit.stand(id, dir.Scale(r.datum+h), y, z)
	r.cs, r.ps = append(r.cs, c...), append(r.ps, p)
}

// post stands a slim piece off metres beside s, looking along z, if there is room.
func (r *roadside) post(rule, id string, p place, off float64, z terrain.Vec) bool {
	dir, h := r.beside(p, off, 0)
	if !r.free(dir, .35) || math.Abs(h-p.h) > 2.5 {
		return false
	}
	r.put(id, dir, h, dir, z)
	r.own.add(dir.Scale(r.datum), 1)
	r.count[rule]++
	return true
}

// level says whether the ground within size of dir is even enough to stand something on.
func (r *roadside) level(dir terrain.Vec, size, slack float64) bool {
	e, _, n := terrain.Tangent(dir)
	lo, hi := math.Inf(1), math.Inf(-1)
	for i := range 8 {
		s, c := math.Sincos(float64(i) * math.Pi / 4)
		h := r.field.SampleRadius(terrain.Normalize(dir.Scale(r.datum).Add(e.Scale(s * size)).Add(n.Scale(c * size))))
		lo, hi = min(lo, h), max(hi, h)
	}
	return hi-lo < slack
}

func (r *roadside) owner(d terrain.Vec) string {
	best, who := -2., ""
	for _, n := range r.owners {
		if q := frontier.Dir(n.Lon, n.Lat).Dot(d); q > best {
			best, who = q, n.Owner
		}
	}
	return who
}

func (r *roadside) dress(w *road) {
	switch w.Kind {
	case "road", "track":
		r.signposts(w)
		r.warnings(w)
		r.rails(w)
		r.stones(w)
		r.drains(w)
		r.scenery(w, 620)
	case "trail":
		r.signposts(w)
		r.cairns(w, 110)
		r.scenery(w, 480)
	case "path":
		r.cairns(w, 160)
	case "spur":
		r.turnOff(w)
	}
}

// signposts stand where a way leaves the places at its two ends and name both.
func (r *roadside) signposts(w *road) {
	a, b, ok := strings.Cut(w.ID, "-")
	if !ok || w.long() < 260 {
		return
	}
	edge := w.Width/2 + 1.9
	for _, end := range []struct {
		from, way float64
		off       float64
	}{{0, 1, edge}, {w.long(), -1, -edge}} { // each on the right of who sets out
		for d := 40.; d < w.long()/2; d += 6 {
			s := end.from + end.way*d
			p := r.on(w, s)
			dir, h := r.beside(p, end.off, 0)
			if r.bridged(p, 14) || !r.free(dir, 1.2) || math.Abs(h-p.h) > 1.2 {
				continue
			}
			r.put("struct.wild.signpost", dir, h, dir, p.ahead)
			r.put("struct.wild.to_"+strings.ToLower(b), dir, h+2.8, dir, p.ahead)
			r.put("struct.wild.to_"+strings.ToLower(a), dir, h+2.4, dir, p.ahead.Scale(-1))
			r.own.add(dir.Scale(r.datum), 2)
			r.count["signpost"]++
			break
		}
	}
}

// turnOff is where the way of a small place leaves its road: a board with what it is, and a lamp across the road.
func (r *roadside) turnOff(w *road) {
	kind, _, _ := strings.Cut(w.ID, "-")
	if !slices.Contains(boards, kind) || w.long() < 70 {
		return
	}
	for _, off := range []float64{1, -1} {
		if p := r.on(w, 13); r.post("board", "struct.wild.sign_"+kind, p, off*(w.Width/2+2), p.ahead.Scale(-1)) {
			break
		}
	}
	p := r.on(w, 0)
	lamp := sideLamp[r.owner(p.up)]
	for _, back := range []float64{8.5, 5.5, 10} {
		q := place{terrain.Normalize(p.up.Sub(p.ahead.Scale(back / r.datum))), p.ahead, p.right, p.h}
		if r.post("lamp", lamp, q, 0, p.ahead) {
			break
		}
	}
}

// warnings stand before a sharp bend and before a bridge, on the right of who comes.
func (r *roadside) warnings(w *road) {
	edge := w.Width/2 + 1.3
	put := func(rule string, s, way float64) {
		for _, more := range []float64{0, 6, 12, 18} {
			at := s - way*more
			if at < 20 || at > w.long()-20 {
				return
			}
			if p := r.on(w, at); !r.bridged(p, 8) && r.post(rule, "struct.common."+rule, p, way*edge, p.ahead.Scale(-way)) {
				return
			}
		}
	}
	sharp := func(s float64) bool { return math.Abs(r.turn(w, s)) > .5 }
	last := -400.
	for s := 60.; s < w.long()-60; s += 8 {
		if sharp(s) && s-last > 260 {
			put("sign_bend", s-45, 1)
			out := s
			for out < w.long() && sharp(out) {
				out += 8
			}
			put("sign_bend", out+45, -1)
			last = out
		}
	}
	for _, b := range r.w.Bridges {
		if b.Way != w.ID {
			continue
		}
		for _, end := range []struct {
			d   terrain.Vec
			way float64
		}{{b.A.Dir, 1}, {b.B.Dir, -1}} {
			best, at := math.Inf(1), 0.
			for s := 0.; s < w.long(); s += 8 {
				if q := r.on(w, s).up.Sub(end.d).Len(); q < best {
					best, at = q, s
				}
			}
			put("sign_bridge", at-end.way*38, end.way)
		}
	}
}

// rails run where the land falls away beside the road, and earlier on the outside of a bend; markers
// stand round the other bends, a good step off the road: an escort drives on its very edge there.
func (r *roadside) rails(w *road) {
	const step = 4.
	n := int(w.long() / step)
	for _, side := range []float64{1, -1} {
		need := make([]bool, n)
		for i := range need {
			p := r.on(w, (float64(i)+.5)*step)
			low := p.h
			for _, off := range []float64{3, 5, 7, 9} {
				_, h := r.beside(p, side*(w.Width/2+off), 0)
				low = min(low, h)
			}
			drop, out := p.h-low, -side*r.turn(w, (float64(i)+.5)*step)
			need[i] = drop > 3.4 || out > .22 && drop > 1.8
		}
		for i := 1; i+2 < n; i++ { // no holes of one or two
			if need[i-1] && !need[i] && (need[i+1] || need[i+2]) {
				need[i] = true
			}
		}
		last := -100.
		for i := 0; i < n; i++ {
			j := i
			for j < n && need[j] {
				j++
			}
			if j-i >= 4 {
				for ; i < j; i++ {
					r.rail(w, (float64(i)+.5)*step, side)
				}
			}
			i = max(i, j)
			s := (float64(i) + .5) * step
			if i < n && -side*r.turn(w, s) > .3 && s-last >= 12 {
				if p := r.on(w, s); !r.bridged(p, 10) && r.post("marker", "struct.wild.marker", p, side*(w.Width/2+2.6), p.right.Scale(-side)) {
					last = s
				}
			}
		}
	}
}

func (r *roadside) rail(w *road, s, side float64) {
	p := r.on(w, s)
	off := side * (w.Width/2 + 1)
	if r.bridged(p, 9) {
		return
	}
	a, ha := r.beside(p, off, -2)
	b, hb := r.beside(p, off, 2)
	mid, hm := r.beside(p, off, 0)
	for _, d := range []terrain.Vec{a, mid, b} {
		at := d.Scale(r.datum)
		if r.places.near(at, .5) || r.plants.near(at, .3) || r.wet(d) || !r.offWays(at, .6) {
			return
		}
	}
	if max(math.Abs(ha-p.h), math.Abs(hb-p.h)) > 1.3 || math.Abs(ha-hb) > 1.4 || math.Abs(hm-(ha+hb)/2) > .25 {
		return
	}
	pa, pb := a.Scale(r.datum+ha), b.Scale(r.datum+hb)
	x := terrain.Normalize(pb.Sub(pa))
	z := p.right.Scale(-side)
	y := terrain.Normalize(terrain.Cross(z, x))
	if y.Dot(mid) < 0 {
		y = y.Scale(-1)
	}
	r.put("struct.common.guardrail", mid, pa.Add(pb).Scale(.5).Len()-r.datum, y, z)
	r.own.add(mid.Scale(r.datum), 2)
	r.count["rail"]++
}

// stones stand every kilometre from the way's first end.
func (r *roadside) stones(w *road) {
	for km := 1000.; km < w.long()-150; km += 1000 {
		for _, more := range []float64{0, 5, -5, 10, -10} {
			if p := r.on(w, km+more); !r.bridged(p, 8) && r.post("stone", "struct.common.kmpost", p, w.Width/2+1.1, p.right.Scale(-1)) {
				break
			}
		}
	}
}

// drains lie under the road at its low points, a head on each side.
func (r *roadside) drains(w *road) {
	last := -300.
	for s := 40.; s < w.long()-40; s += 8 {
		p := r.on(w, s)
		if s-last < 220 || r.on(w, s-40).h < p.h+.1 || r.on(w, s+40).h < p.h+.1 || r.bridged(p, 25) {
			continue
		}
		for _, side := range []float64{1, -1} {
			dir, h := r.beside(p, side*(w.Width/2+1.9), 0)
			if math.Abs(p.h-h) > 1.3 || !r.free(dir, 1.2) {
				continue
			}
			z := p.right.Scale(side)
			if h > p.h { // in a cutting it takes the water from the road, on a bank it lets it out
				z = z.Scale(-1)
			}
			r.put("struct.wild.drain", dir, h-.1, dir, z)
			r.own.add(dir.Scale(r.datum), 2)
			r.count["drain"]++
			last = s
		}
	}
}

// cairns show the way where there is no road, now on one side and now on the other.
func (r *roadside) cairns(w *road, every float64) {
	k := 0
	for s := every * .5; s < w.long()-25; s += every {
		k++
		side := 1 - 2*float64(k%2)
		for _, more := range []float64{0, 7, 14, 21} {
			if p := r.on(w, s+more); !r.bridged(p, 6) && r.post("cairn", "struct.common.cairn", p, side*(w.Width/2+1.1), p.right.Scale(-side)) {
				break
			}
		}
	}
}

// scenery is a scene about every so many metres, never the same twice within five.
func (r *roadside) scenery(w *road, every float64) {
	var before []string
	k := 0
	for s := every * (.35 + .4*roll(w.ID, "first", 0)); s < w.long()-120; s += every * (.65 + .7*roll(w.ID, "gap", k)) {
		k++
		for try := range 14 {
			q := scenes[int(roll(w.ID, "scene", k*16+try)*float64(len(scenes)))%len(scenes)]
			p := r.on(w, s+float64(try)*6)
			land := "land"
			if math.Abs(p.up[2]) > .9 {
				land = "ice"
			}
			if q.where == "road" && w.Kind == "trail" || q.land != "" && q.land != land || slices.Contains(before, q.name) {
				continue
			}
			side := 1.
			if roll(w.ID, "side", k*16+try) < .5 {
				side = -1
			}
			if r.scene(w, p, side, q, k) {
				if before = append(before, q.name); len(before) > 5 {
					before = before[1:]
				}
				break
			}
		}
	}
}

func (r *roadside) scene(w *road, p place, side float64, q scene, k int) bool {
	off := side * (w.Width/2 + 2 + q.room*(1+.5*roll(w.ID, "off", k)))
	mid, h := r.beside(p, off, 0)
	if r.bridged(p, 30) || !r.free(mid, q.room) || !r.level(mid, q.room*.8, q.room*.22) || math.Abs(h-p.h) > 2.6 {
		return false
	}
	z := p.right.Scale(-side) // it faces the road
	turned := func(z terrain.Vec, up terrain.Vec, deg float64) terrain.Vec {
		s, c := math.Sincos(deg * math.Pi / 180)
		z = terrain.Normalize(z.Sub(up.Scale(z.Dot(up))))
		return z.Scale(c).Add(terrain.Cross(up, z).Scale(s))
	}
	for i, a := range q.parts {
		id := "struct." + a.id
		if a.id == "FREIGHT" {
			id = sideFreight[r.owner(mid)]
		}
		x := terrain.Cross(z, mid) // right, seen from the road
		dir := terrain.Normalize(mid.Scale(r.datum).Add(x.Scale(a.right)).Sub(z.Scale(a.off)))
		r.put(id, dir, r.field.SampleRadius(dir)-r.datum, dir, turned(z, dir, a.turn+12*(roll(w.ID, "turn", k*8+i)-.5)))
	}
	r.own.add(mid.Scale(r.datum), q.room)
	r.count[q.name]++
	r.count["scene"]++
	return true
}

// roadPieces are the ids that ComposeRoadside may ask for.
func roadPieces(nodes []frontier.Node) (ids []string) {
	ids = []string{"struct.wild.signpost", "struct.wild.marker", "struct.wild.drain", "struct.common.guardrail", "struct.common.kmpost", "struct.common.cairn", "struct.common.sign_bend", "struct.common.sign_bridge"}
	for _, b := range boards {
		ids = append(ids, "struct.wild.sign_"+b)
	}
	for _, n := range nodes {
		ids = append(ids, "struct.wild.to_"+strings.ToLower(n.ID))
	}
	for _, m := range []map[string]string{sideLamp, sideFreight} {
		for _, id := range m {
			ids = append(ids, id)
		}
	}
	for _, s := range scenes {
		for _, p := range s.parts {
			if p.id != "FREIGHT" {
				ids = append(ids, "struct."+p.id)
			}
		}
	}
	return ids
}
