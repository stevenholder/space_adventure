package frontier

import "math"

// The outline of the land, as docs/visual/frontier/atlas.cjs draws it: the same
// numbers, so that the planet has the coast of the map. The map is seen from over
// the north pole; X and Y are degrees from it, Y to the south at longitude 0.

var table = func() (t [65536]float64) {
	seed := int64(273)
	for i := range t {
		seed = seed * 16807 % 2147483647
		t[i] = float64(seed)/2147483647 - .5
	}
	return
}()

func atlasNoise(x, y, s float64) float64 {
	x, y = x/s, y/s
	i, j := math.Floor(x), math.Floor(y)
	a, b := x-i, y-j
	a, b = a*a*(3-2*a), b*b*(3-2*b)
	g := func(k, l float64) float64 { return table[int(int64(k)&255)+256*int(int64(l)&255)] }
	return (g(i, j)*(1-a)+g(i+1, j)*a)*(1-b) + (g(i, j+1)*(1-a)+g(i+1, j+1)*a)*b
}

// mapPoint is where a direction is on the map, in its pixels (7 a degree, the pole at 1000).
func mapPoint(d Vec) (x, y float64) {
	r := 7 * math.Atan2(math.Hypot(d[0], d[1]), d[2]) / deg
	s := math.Hypot(d[0], d[1])
	if s < 1e-12 {
		return 1000, 1000
	}
	return 1000 + r*d[0]/s, 1000 - r*d[1]/s
}

func fromMap(x, y float64) Vec {
	return Dir(math.Atan2(x-1000, 1000-y)/deg, 90-math.Hypot(x-1000, y-1000)/7)
}

// The five lakes of the map: middle, how much each way counts, size, all in degrees, and how high they stand.
var lakes = [5]struct{ x, y, kx, ky, size, level float64 }{
	{65, -37, .8, 1, 9, 14},   // Stillwater
	{-69, -40, .7, 1, 8, 4},   // Reed Gate
	{-10, -102, 1, .62, 6, 0}, // Haven Lock's basin
	{50, 53, 1, 1, 6, 38},     // over Anvil
	{-94, 22, 1, 1, 6, 0},     // the bay under Spore
}

// land is what the map says about a point. Distances are metres, over land positive.
type land struct {
	coast, polar    float64
	lake            [5]float64
	mountain        float64 // 0 on the plain, about 1 on the ridges
	wet, red, noise float64
}

func atlas(x, y, shelf float64) (l land) {
	X, Y := (x-1000)/7, (y-1000)/7
	r, lon := math.Hypot(X, Y), math.Atan2(X, -Y)
	f := atlasNoise(x, y, 80) + .51*atlasNoise(x, y, 35) + .26*atlasNoise(x, y, 15) + .13*atlasNoise(x, y, 7) + .065*atlasNoise(x, y, 3) + .04*atlasNoise(x, y, 1)
	const m = Radius * deg
	c := 109 - r + f*21 + 8*math.Sin(lon*5) + 4*math.Cos(lon*9)
	if shelf > 0 {
		c = math.Max(c, (shelf-24)/4+f*9)
	}
	l.coast = c * m
	for i, k := range lakes {
		l.lake[i] = (math.Hypot((X-k.x)*k.kx, (Y-k.y)*k.ky) - k.size + f*4) * m
	}
	l.polar = (r - 31 + f*17) * m
	l.mountain = math.Abs(f+.2*math.Sin(X*.12))*.65 + math.Max(0, 1-math.Abs(r-43-10*math.Sin(lon*3))/21)*.7 +
		math.Max(0, 1-math.Abs(X-29-9*math.Cos(Y*.1))/13)*.52
	l.red = math.Max(0, math.Min(1, (X+Y*.48-38)/42+f*.55))
	l.wet = math.Max(0, math.Min(1, (-X-10)/46+f*.7))
	l.noise = f
	return l
}

// river is one of the map's, in its pixels: quadratic pieces as SVG has them (Q, then
// T). The second out of Reed Gate is left
// out, and they are bent where a crossing needs its water, or its wash, in one place.
type river struct {
	start [2]float64
	quads [][4]float64 // control and end; a control of 0,0 is the last one mirrored
	wide  float64      // at its mouth
	dry   string       // it seeps away before this place, and is a wash from there on
	least []string     // it stands no lower than the ground of these before it reaches them
}

var rivers = []river{
	{start: [2]float64{1132, 806}, quads: [][4]float64{{1160, 722, 1250, 740}, {0, 0, 1470, 735}}, wide: 16},
	{start: [2]float64{1547, 687}, quads: [][4]float64{{1585, 668, 1604, 625}, {0, 0, 1642, 555}}, wide: 26}, // out of Stillwater
	{start: [2]float64{739, 962}, quads: [][4]float64{{600, 1042, 632, 1122}, {0, 0, 514, 1275}, {430, 1250, 388, 1320}, {0, 0, 239, 1350}}, wide: 30},
	{start: [2]float64{656, 869}, quads: [][4]float64{{525, 874, 506, 720}, {466, 634, 320, 680}, {0, 0, 198, 622}}, wide: 30},
	{start: [2]float64{1094, 1228}, quads: [][4]float64{{1010, 1280, 1067, 1418}, {1095, 1500, 1003, 1590}, {1000, 1612, 1000, 1660},
		{995, 1730, 1014, 1830}, {1016, 1868, 1016, 1935}}, wide: 22, dry: "Y1", least: []string{"Y1", "Y2"}},
	{start: [2]float64{924, 693}, quads: [][4]float64{{810, 627, 906, 528}, {0, 0, 922, 372}, {926, 355, 928, 330}}, wide: 26},
}

// points of the river on the map, close together.
func (r river) points() (out [][2]float64) {
	at, ctl := r.start, r.start
	for _, q := range r.quads {
		c, end := [2]float64{q[0], q[1]}, [2]float64{q[2], q[3]}
		if c == ([2]float64{}) {
			c = [2]float64{2*at[0] - ctl[0], 2*at[1] - ctl[1]}
		}
		n := int(math.Hypot(end[0]-at[0], end[1]-at[1])/.7) + 2
		for i := range n {
			t := float64(i) / float64(n)
			var p [2]float64
			for k := range p {
				p[k] = (1-t)*(1-t)*at[k] + 2*t*(1-t)*c[k] + t*t*end[k]
			}
			out = append(out, p)
		}
		at, ctl = end, c
	}
	return append(out, at)
}
