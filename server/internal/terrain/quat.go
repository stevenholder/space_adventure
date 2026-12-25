package terrain

import "math"

// QuatFromBasis is the rotation (x, y, z, w) that turns the axes into x, y and z.
func QuatFromBasis(x, y, z Vec) [4]float64 {
	m00, m11, m22 := x[0], y[1], z[2]
	tr := m00 + m11 + m22
	var q [4]float64
	switch {
	case tr > 0:
		s := math.Sqrt(tr+1) * 2
		q = [4]float64{(y[2] - z[1]) / s, (z[0] - x[2]) / s, (x[1] - y[0]) / s, 0.25 * s}
	case m00 > m11 && m00 > m22:
		s := math.Sqrt(1+m00-m11-m22) * 2
		q = [4]float64{0.25 * s, (x[1] + y[0]) / s, (z[0] + x[2]) / s, (y[2] - z[1]) / s}
	case m11 > m22:
		s := math.Sqrt(1+m11-m00-m22) * 2
		q = [4]float64{(y[0] + x[1]) / s, 0.25 * s, (y[2] + z[1]) / s, (z[0] - x[2]) / s}
	default:
		s := math.Sqrt(1+m22-m00-m11) * 2
		q = [4]float64{(z[0] + x[2]) / s, (z[1] + y[2]) / s, 0.25 * s, (x[1] - y[0]) / s}
	}
	n := math.Sqrt(q[0]*q[0] + q[1]*q[1] + q[2]*q[2] + q[3]*q[3])
	if n > 0 {
		q = [4]float64{q[0] / n, q[1] / n, q[2] / n, q[3] / n}
	}
	return q
}
