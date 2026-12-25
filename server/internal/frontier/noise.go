package frontier

import "math"

func hash(x, y, z int64, seed uint64) float64 {
	h := uint64(x)*0x9e3779b97f4a7c15 ^ uint64(y)*0xc2b2ae3d27d4eb4f ^ uint64(z)*0x165667b19e3779f9 ^ seed*0xff51afd7ed558ccd
	h = (h ^ h>>30) * 0xbf58476d1ce4e5b9
	h = (h ^ h>>27) * 0x94d049bb133111eb
	return float64(h>>11)/(1<<52) - 1
}

// noise is smooth noise in [-1, 1] with bumps about size metres across.
func noise(d Vec, size float64, seed uint64) float64 {
	k := Radius / size
	x, y, z := d[0]*k+1000, d[1]*k+1000, d[2]*k+1000
	fx, fy, fz := math.Floor(x), math.Floor(y), math.Floor(z)
	i, j, l := int64(fx), int64(fy), int64(fz)
	x, y, z = x-fx, y-fy, z-fz
	x, y, z = x*x*x*(x*(6*x-15)+10), y*y*y*(y*(6*y-15)+10), z*z*z*(z*(6*z-15)+10)
	row := func(j, l int64) float64 { a := hash(i, j, l, seed); return a + (hash(i+1, j, l, seed)-a)*x }
	a, b := row(j, l), row(j, l+1)
	a += (row(j+1, l) - a) * y
	b += (row(j+1, l+1) - b) * y
	return a + (b-a)*z
}

// ridge is noise with sharp crests, in [0, 1].
func ridge(d Vec, size float64, seed uint64) float64 {
	v := 1 - math.Abs(noise(d, size, seed))
	return v * v
}
