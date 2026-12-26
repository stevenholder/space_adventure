package defs

import (
	"math"
	"strings"
	"testing"

	"space-adventure/server/internal/frontier"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

// grid finds the colliders near a point: cubes of 16 m.
type grid map[[3]int][]*protocol.Collider

func cube(p terrain.Vec) [3]int {
	return [3]int{int(math.Floor(p[0] / 16)), int(math.Floor(p[1] / 16)), int(math.Floor(p[2] / 16))}
}

func newGrid(cs []protocol.Collider) grid {
	g := grid{}
	for i := range cs {
		c := &cs[i]
		r := math.Sqrt(float64(c.Half[0]*c.Half[0]+c.Half[1]*c.Half[1]+c.Half[2]*c.Half[2])) + 2
		at := terrain.Vec{float64(c.Center[0]), float64(c.Center[1]), float64(c.Center[2])}
		lo, hi := cube(at.Sub(terrain.Vec{r, r, r})), cube(at.Add(terrain.Vec{r, r, r}))
		for x := lo[0]; x <= hi[0]; x++ {
			for y := lo[1]; y <= hi[1]; y++ {
				for z := lo[2]; z <= hi[2]; z++ {
					g[[3]int{x, y, z}] = append(g[[3]int{x, y, z}], c)
				}
			}
		}
	}
	return g
}

// pierce is where the line from p up along d is inside the box c.
func pierce(c *protocol.Collider, p, d terrain.Vec) (from, to float64, ok bool) {
	q := quat{-float64(c.Quat[0]), -float64(c.Quat[1]), -float64(c.Quat[2]), float64(c.Quat[3])}
	o := q.turn(p.Sub(terrain.Vec{float64(c.Center[0]), float64(c.Center[1]), float64(c.Center[2])}))
	v := q.turn(d)
	from, to = math.Inf(-1), math.Inf(1)
	for k := range 3 {
		h := float64(c.Half[k])
		if math.Abs(v[k]) < 1e-9 {
			if math.Abs(o[k]) > h {
				return 0, 0, false
			}
			continue
		}
		a, b := (-h-o[k])/v[k], (h-o[k])/v[k]
		from, to = max(from, min(a, b)), min(to, max(a, b))
	}
	return from, to, from < to
}

// Along every road, track, trail and path, every 2 m, there is ground or a deck, and
// nothing of a bridge stands in the way: a truck gets over all of them, and so does a body.
func TestBridgesCarryTheirWays(t *testing.T) {
	reg, err := LoadPlanet("frontier")
	if err != nil {
		t.Fatal(err)
	}
	for _, id := range bridgePieces() {
		if len(reg.kit["struct.common."+id].Solids) == 0 {
			t.Errorf("no solids of struct.common.%s", id)
		}
	}
	field := BuildTerrain(reg)
	cs, ps, err := ComposeBridges(reg, field)
	if err != nil {
		t.Fatal(err)
	}
	w, err := frontier.Open()
	if err != nil {
		t.Fatal(err)
	}
	t.Logf("%d bridges: %d pieces, %d solids", len(w.Bridges), len(ps), len(cs))
	if len(w.Bridges) < 15 {
		t.Errorf("only %d bridges", len(w.Bridges))
	}
	g := newGrid(cs)
	// floor is what one stands on at d, coming from height h over the datum.
	floor := func(d terrain.Vec, h, step float64) float64 {
		best := field.SampleRadius(d) - field.Datum()
		at := d.Scale(field.Datum())
		for _, c := range g[cube(d.Scale(field.Datum()+h))] {
			if _, top, ok := pierce(c, at, d); ok && top < h+step {
				best = max(best, top)
			}
		}
		return best
	}
	bad, struck := map[string]int{}, map[string]int{}
	n := 0
	for _, way := range w.Ways() {
		if way.Kind == "lane" || way.ID == "Y1-Y2" || way.ID == "Z1-Z0" { // a place sees to its own; these are stairs down from a highway bridge, which their site files bring
			continue
		}
		pts := way.Points
		var last float64
		for i := 0; i+1 < len(pts); i++ {
			a, b := pts[i], pts[i+1]
			long := math.Acos(min(1, a.Dir.Dot(b.Dir))) * field.Datum()
			ahead := terrain.Normalize(b.Dir.Sub(a.Dir))
			for s := 0.; s < long; s += 2 {
				u := s / long
				d, h := terrain.Normalize(a.Dir.Scale(1-u).Add(b.Dir.Scale(u))), a.H+(b.H-a.H)*u
				near := false
				for _, br := range w.Bridges {
					mid := terrain.Normalize(br.A.Dir.Add(br.B.Dir))
					if math.Acos(min(1, mid.Dot(d)))*field.Datum() < math.Acos(min(1, br.A.Dir.Dot(br.B.Dir)))*field.Datum()/2+16 {
						near = near || br.Way == way.ID
					}
				}
				loose := .6 // a path lies less exactly in its bed than a road
				if way.Width < 4 {
					loose = 1.3
				}
				side := terrain.Cross(d, ahead)
				half := min(1.4, way.Width/2-.2)
				if near {
					n++
				}
				for _, k := range []float64{0, -half, half} {
					p := terrain.Normalize(d.Add(side.Scale(k / field.Datum())))
					f := floor(p, h, .35)
					if near && math.Abs(f-h) > loose {
						bad[way.ID+" floor"]++
						t.Logf("%s: at %.0f of %d the floor is %.2f m off the way, %.1f m from its middle", way.ID, s+float64(i)*8, len(pts)*8, f-h, k)
					}
					if k == 0 {
						if near && (i > 0 || s > 0) && math.Abs(f-last) > .35+.35*2 {
							bad[way.ID+" step"]++
							t.Logf("%s: a step of %.2f m at point %d", way.ID, f-last, i)
						}
						last = f
					}
					at := p.Scale(field.Datum())
					for _, c := range g[cube(p.Scale(field.Datum()+h+1))] {
						if lo, hi, ok := pierce(c, at, p); ok && lo < f+2.4 && hi > f+.36 {
							if hit := way.ID + " blocked"; k == 0 || i == struck[hit] { // a corner that one place grazes is steered round
								bad[hit]++
							} else {
								struck[hit] = i
							}
							t.Logf("%s: at point %d something from %.2f to %.2f m over the floor", way.ID, i, lo-f, hi-f)
						}
					}
				}
			}
		}
	}
	// Over each bridge both ways, hand by hand: no edge higher than a wheel climbs, or a foot.
	for _, b := range w.Bridges {
		way, step := b.Way, .36
		if b.Width < 4 {
			step = .46
		}
		if strings.Contains(way, "Z1") || way == "Y1-Y2" { // four ways meet on the platform that Z1's site file brings
			continue
		}
		long := math.Acos(b.A.Dir.Dot(b.B.Dir)) * field.Datum()
		ahead := terrain.Normalize(b.B.Dir.Sub(b.A.Dir))
		side := terrain.Cross(b.A.Dir, ahead)
		half := min(1.4, b.Width/2-.2)
		for _, k := range []float64{0, -half, half} {
			for _, back := range []bool{false, true} {
				last := math.NaN()
				for i := range int((long + 20) / .25) {
					s := -10 + float64(i)*.25
					if back {
						s = long + 10 - float64(i)*.25
					}
					h := b.A.H + (b.B.H-b.A.H)*max(0, min(1, s/long))
					p := terrain.Normalize(b.A.Dir.Add(ahead.Scale(math.Tan(s / field.Datum()))).Add(side.Scale(k / field.Datum())))
					if !math.IsNaN(last) {
						h = max(h, last)
					}
					f := floor(p, h, .6)
					if !math.IsNaN(last) && f-last > step {
						bad[way+" edge"]++
						t.Logf("%s: an edge of %.2f m, %.1f m of %.0f along it, %.1f from its middle, back %v", way, f-last, s, long, k, back)
					}
					last = f
				}
			}
		}
	}
	t.Logf("%d places on bridges and before them", n)
	for k, v := range bad {
		t.Errorf("%s: %d", k, v)
	}
}
