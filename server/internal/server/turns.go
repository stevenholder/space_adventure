package server

import (
	"container/heap"
	"math"
	"slices"
	"strings"

	"space-adventure/server/internal/frontier"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/war"
)

// The roads of a place do not all end in one point: a capital's stop at its ring, 260 m
// apart. turn is how a truck gets from one to the next: it leaves the first cutIn metres
// before its end, follows the place's own streets, and joins the second cutOut metres on.
type turn struct {
	road          // empty: the two meet
	cutIn, cutOut float64
}

const (
	turnReach = 450.0 // m of each road that are looked at; a street is looked at as a whole
	turnStep  = 2.0   // m between the points of the search
	turnGap   = 4.0   // m: two ways so near are joined there
	turnWide  = 6.0   // m: a street for trucks
)

// from is the road seen from the end that is at a.
func (r road) from(a bool) road {
	if a {
		return r
	}
	out := road{wide: r.wide, at: slices.Clone(r.at)}
	slices.Reverse(out.at)
	for _, m := range slices.Backward(r.past) {
		out.past = append(out.past, r.length()-m)
	}
	return out
}

func roadOf(at []sim.Vec, wide float64) road {
	r := road{at: at, past: []float64{0}, wide: wide}
	for i := range at[1:] {
		r.past = append(r.past, r.past[i]+at[i+1].Sub(at[i]).Len())
	}
	return r
}

// turnsOf finds the turns of every place, from each road to each other: by place, first and second link.
func turnsOf(sites []war.Site, links []war.Link, roads []road, streets map[string][]road) map[[3]int]turn {
	out := map[[3]int]turn{}
	for p, site := range sites {
		var here []int
		var ways []road
		for i, l := range links {
			if l.Trucks() && (l.A == p || l.B == p) {
				here, ways = append(here, i), append(ways, roads[i].from(l.A == p))
			}
		}
		for i, in := range here {
			for k, on := range here {
				if i != k && ways[i].at[0].Sub(ways[k].at[0]).Len() > .5 {
					if t, ok := findTurn(append(slices.Clone(ways), streets[site.ID]...), len(ways), i, k); ok {
						out[[3]int{p, in, on}] = t
					} else { // straight on: mostly the street that both meet, whose corner is rounded
						out[[3]int{p, in, on}] = turn{road: roadOf([]sim.Vec{ways[i].at[0], ways[k].at[0]}, 0)}
					}
				}
			}
		}
	}
	return out
}

type turnSpot struct {
	at   sim.Vec
	way  int
	past float64
}

type turnHeap []struct {
	far float64
	i   int
}

func (h turnHeap) Len() int           { return len(h) }
func (h turnHeap) Less(i, k int) bool { return h[i].far < h[k].far }
func (h turnHeap) Swap(i, k int)      { h[i], h[k] = h[k], h[i] }
func (h *turnHeap) Push(x any) {
	*h = append(*h, x.(struct {
		far float64
		i   int
	}))
}
func (h *turnHeap) Pop() any { q := *h; x := q[len(q)-1]; *h = q[:len(q)-1]; return x }

// findTurn is the shortest way from far out on ways[in] to far out on ways[on]. The first
// roads of ways are roads, seen from here, and the others streets.
func findTurn(ways []road, roads, in, on int) (turn, bool) {
	var spots []turnSpot
	first := make([]int, len(ways))
	for k, r := range ways {
		first[k] = len(spots)
		long := r.length()
		if k < roads {
			long = min(long, turnReach)
		}
		for i := range int(long/turnStep) + 1 {
			spots = append(spots, turnSpot{r.point(float64(i) * turnStep), k, float64(i) * turnStep})
		}
	}
	last := func(k int) int {
		if k+1 < len(first) {
			return first[k+1] - 1
		}
		return len(spots) - 1
	}
	far, before := make([]float64, len(spots)), make([]int, len(spots))
	for i := range far {
		far[i], before[i] = math.Inf(1), -1
	}
	from, to := last(in), last(on)
	far[from] = 0
	open := &turnHeap{{0, from}}
	for open.Len() > 0 {
		x := heap.Pop(open).(struct {
			far float64
			i   int
		})
		if x.far > far[x.i] {
			continue
		}
		if x.i == to {
			break
		}
		a := spots[x.i]
		for k := range spots {
			b := spots[k]
			cost := 0.0
			if a.way == b.way {
				if k != x.i-1 && k != x.i+1 {
					continue
				}
				cost = turnStep
			} else if d := a.at.Sub(b.at).Len(); d < turnGap {
				cost = 3*d + 1 // where they are nearest
			} else {
				continue
			}
			if x.far+cost < far[k] {
				far[k], before[k] = x.far+cost, x.i
				heap.Push(open, struct {
					far float64
					i   int
				}{far[k], k})
			}
		}
	}
	if math.IsInf(far[to], 1) {
		return turn{}, false
	}
	var way []turnSpot
	for i := to; i >= 0; i = before[i] {
		way = append(way, spots[i])
	}
	slices.Reverse(way)
	i, k := 0, len(way)-1
	for i+1 < k && way[i+1].way == in {
		i++
	}
	for k-1 > i && way[k-1].way == on {
		k--
	}
	var at []sim.Vec
	for _, s := range way[i : k+1] {
		at = append(at, s.at)
	}
	return turn{roadOf(at, 0), way[i].past, way[k].past}, true
}

// streetsOf are the places' own streets that carry trucks.
func streetsOf(o frontier.Outline) map[string][]road {
	out := map[string][]road{}
	for _, w := range o.Ways {
		if w.Width >= turnWide && !strings.Contains(w.ID, "-") && w.Kind != "yard" && w.Kind != "foot" { // of a place, not between two
			var at []sim.Vec
			for _, p := range w.Points() {
				at = append(at, sim.Vec(p.Dir.Scale(frontier.Radius+p.H)))
			}
			if len(at) > 1 {
				out[w.ID] = append(out[w.ID], roadOf(at, w.Width))
			}
		}
	}
	return out
}
