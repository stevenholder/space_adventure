package frontier

import "math"

// nature is the land as it would be without anybody on it.
type nature struct {
	land
	h     float64 // metres over the sea
	level float64 // the surface of the lake it is near
	q     float64 // metres to that lake, negative in it; large far away
	rough float64
}

const far = 1e9

// peaks stand where a place needs mountains to be seen from it.
var peaks = []struct{ lon, lat, reach, h float64 }{
	{73, 9, 620, 330}, {61, 29, 760, 420}, {48, 13, 560, 300}, {76, 21, 700, 380}, // around Stillwater
}

// natural is the ground in direction d. open is how far mountains may rise: 0
// beside a road, 1 away from it.
func (g *gen) natural(d Vec, open float64) (n nature) {
	x, y := mapPoint(d)
	n.land = atlas(x, y, g.shelfAt(x, y))
	n.q = far
	s := n.coast
	if s < 0 {
		n.h = -28*(1-math.Exp(s/260)) - math.Min(2, -s*.06)
	} else {
		in := smooth(20, 500, s)
		n.h = 26*(1-math.Exp(-s/420)) + math.Min(2, s*.05)
		// Eye level sees 140 m on a planet this small: without hills there is only sky.
		k := lerp(1, 2.8, open)
		n.h += in * (15*noise(d, 520, 1) + 11*k*noise(d, 260, 2) + 4.2*k*noise(d, 110, 3))
		// Here and there the rock stands out of them in long ribs.
		if rib := in * open * smooth(.05, .5, noise(d, 900, 9)); rib > 0 {
			r := ridge(d, 340, 10)
			n.h += rib * (58*r*r + 16*ridge(d, 120, 12))
			n.rough = .5 * rib
		}
		n.h = math.Max(n.h, math.Min(2, s*.05))
		// The map's mountains, and ranges of their own between the roads.
		m := math.Max(smooth(.34, .92, n.mountain), .8*smooth(.02, .42, noise(d, 1300, 13))) * smooth(60, 700, s) * open
		n.rough = math.Max(n.rough, m)
		a, b, c := ridge(d, 700, 4), ridge(d, 290, 5), ridge(d, 120, 6)
		for _, k := range peaks {
			// Neither a cone nor a table: its foot wanders, and gullies run down it.
			if q := arc(d, Dir(k.lon, k.lat)) / k.reach * (1 + .28*noise(d, 420, 14) + .12*noise(d, 170, 15)); q < 1 {
				p := (1 - q) * smooth(1, .7, q)
				n.h += open * k.h * p * (.72 + .5*a + .42*b*(.4+p) + .16*c)
				n.rough = math.Max(n.rough, open*(1-q))
			}
		}
		n.h += m * (70 + 330*a + 190*b*(.4+a) + 60*c*(.3+b))
		if n.red > .35 { // the League's land is a stair of mesas
			const step = 17.0
			f, t := math.Modf(n.h / step)
			n.h = lerp(n.h, (f+smooth(.62, .95, t))*step+1.5*t, .85*smooth(.35, .7, n.red)*in*(1-m))
		}
	}
	for i, k := range lakes {
		q := n.lake[i]
		if q > 420 || q > n.q {
			continue
		}
		n.level, n.q = k.level, q
		if q < 0 {
			n.h = k.level - .6 - 11*(1-math.Exp(q/150))
		} else {
			n.h = lerp(k.level+math.Min(1.6, q*.06-.6+q*.02), n.h, smooth(70, 420, q))
		}
	}
	if n.polar < 380 {
		ice := 3.2 + 2.2*noise(d, 260, 7) + 1.1*noise(d, 90, 8) + 24*smooth(-600, -2600, n.polar)
		n.h = lerp(ice, n.h, smooth(0, 380, n.polar))
		n.rough *= smooth(0, 380, n.polar)
	}
	return n
}

// detail is what is too small for the map: hummocks and hollows to take cover in.
func detail(d Vec, n nature) float64 {
	a := (.55 + 1.3*n.rough) * smooth(-40, 80, n.coast) * smooth(-10, 60, n.q)
	if n.polar < 0 {
		a *= .5
	}
	if a < .01 {
		return 0
	}
	return a * (2.3*noise(d, 62, 11) + 1.2*noise(d, 29, 12) + .5*noise(d, 13, 13))
}

// shelfAt is the ground that the map keeps out of the sea under the coastal tracks.
func (g *gen) shelfAt(x, y float64) float64 {
	i, j := int(x), int(y)
	if i < 0 || j < 0 || i > 1998 || j > 1998 {
		return 0
	}
	a, b := x-float64(i), y-float64(j)
	at := func(i, j int) float64 { return float64(g.shelf[j*2000+i]) }
	return lerp(lerp(at(i, j), at(i+1, j), a), lerp(at(i, j+1), at(i+1, j+1), a), b)
}

func (g *gen) makeShelf() {
	g.shelf = make([]float32, 2000*2000)
	for _, e := range g.Edges {
		if e.Type != "track" {
			continue
		}
		for i := range 61 {
			x, y := g.curve(e, float64(i)/60)
			u, v := int(math.Round(x)), int(math.Round(y))
			for j := max(0, v-64); j <= min(1999, v+64); j++ {
				for k := max(0, u-64); k <= min(1999, u+64); k++ {
					g.shelf[j*2000+k] = max(g.shelf[j*2000+k], float32(64-math.Hypot(float64(j-v), float64(k-u))))
				}
			}
		}
	}
}

// curve is where the map draws the way of an edge, t from 0 at a to 1 at b.
func (g *gen) curve(e Edge, t float64) (x, y float64) {
	a, b := g.node[e.A], g.node[e.B]
	x, y = mapPoint(Dir(a.Lon, a.Lat))
	u, v := mapPoint(Dir(b.Lon, b.Lat))
	dx, dy, q := u-x, v-y, .14*t*(1-t)
	return x + dx*t + dy*q, y + dy*t - dx*q
}
