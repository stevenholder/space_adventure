package terrain

import "math"

// Deterministic value noise for the generator (haven.go).

func mix64(z uint64) uint64 {
	z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9
	z = (z ^ (z >> 27)) * 0x94d049bb133111eb
	return z ^ (z >> 31)
}

// hash3 maps a lattice point to a deterministic value in [0, 1).
func hash3(x, y, z int32, seed uint64) float64 {
	h := mix64(uint64(uint32(x))) ^
		mix64(uint64(uint32(y))+0x9e3779b97f4a7c15) ^
		mix64(uint64(uint32(z))+0x517cc1b727220a95) ^
		seed
	return float64(mix64(h)>>11) * (1.0 / (1 << 53))
}

func smoothstep(lo, hi, x float64) float64 {
	if x <= lo {
		return 0
	}
	if x >= hi {
		return 1
	}
	t := (x - lo) / (hi - lo)
	return t * t * (3 - 2*t)
}

// valueNoise3 is trilinear value noise with smoothstep interpolation,
// evaluated at d·freq (d a unit direction vector). Result in [0, 1].
func valueNoise3(d Vec, freq float64, seed uint64) float64 {
	x, y, z := d[0]*freq, d[1]*freq, d[2]*freq
	xi, yi, zi := int32(math.Floor(x)), int32(math.Floor(y)), int32(math.Floor(z))
	fx, fy, fz := x-float64(xi), y-float64(yi), z-float64(zi)
	sx := fx * fx * (3 - 2*fx)
	sy := fy * fy * (3 - 2*fy)
	sz := fz * fz * (3 - 2*fz)
	c000 := hash3(xi, yi, zi, seed)
	c100 := hash3(xi+1, yi, zi, seed)
	c010 := hash3(xi, yi+1, zi, seed)
	c110 := hash3(xi+1, yi+1, zi, seed)
	c001 := hash3(xi, yi, zi+1, seed)
	c101 := hash3(xi+1, yi, zi+1, seed)
	c011 := hash3(xi, yi+1, zi+1, seed)
	c111 := hash3(xi+1, yi+1, zi+1, seed)
	x00 := c000 + (c100-c000)*sx
	x10 := c010 + (c110-c010)*sx
	x01 := c001 + (c101-c001)*sx
	x11 := c011 + (c111-c011)*sx
	y0 := x00 + (x10-x00)*sy
	y1 := x01 + (x11-x01)*sy
	return y0 + (y1-y0)*sz
}

// fbm is fractal value noise (0.5 persistence, lacunarity 2), normalised to
// [0, 1].
func fbm(d Vec, freq float64, octaves int, seed uint64) float64 {
	total, amp, norm := 0.0, 1.0, 0.0
	for i := range octaves {
		total += amp * valueNoise3(d, freq, seed+uint64(i)*0x9e3779b97f4a7c15)
		norm += amp
		amp *= 0.5
		freq *= 2.0
	}
	return total / norm
}
