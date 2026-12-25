package frontier

import "math"

// index finds what is near a point of the ground: cubes of space, each with the
// numbers of what reaches into it.
type index struct {
	size  float64
	cells map[[3]int16][]int32
}

func (x *index) key(p Vec) [3]int16 {
	return [3]int16{int16(math.Floor(p[0] / x.size)), int16(math.Floor(p[1] / x.size)), int16(math.Floor(p[2] / x.size))}
}

// add puts number i in every cell within r of the line from a to b.
func (x *index) add(i int, a, b Vec, r float64) {
	var lo, hi Vec
	for k := range lo {
		lo[k], hi[k] = math.Min(a[k], b[k])-r, math.Max(a[k], b[k])+r
	}
	p, q := x.key(lo), x.key(hi)
	mid, reach := a.Add(b).Scale(.5), r+a.Sub(b).Len()/2+x.size*.87
	for i0 := p[0]; i0 <= q[0]; i0++ {
		for i1 := p[1]; i1 <= q[1]; i1++ {
			for i2 := p[2]; i2 <= q[2]; i2++ {
				c := Vec{(float64(i0) + .5) * x.size, (float64(i1) + .5) * x.size, (float64(i2) + .5) * x.size}
				if math.Abs(c.Len()-Radius) < x.size*.87+1 && c.Sub(mid).Len() < reach {
					k := [3]int16{i0, i1, i2}
					x.cells[k] = append(x.cells[k], int32(i))
				}
			}
		}
	}
}

func (x *index) at(p Vec) []int32 { return x.cells[x.key(p)] }

func newIndex(size float64) *index { return &index{size, map[[3]int16][]int32{}} }

// toLine is how far p is from the line a-b, and how far along it the nearest point is.
func toLine(p, a, b Vec) (dist, t float64) {
	ab, ap := b.Sub(a), p.Sub(a)
	if l := ab.Dot(ab); l > 0 {
		t = math.Max(0, math.Min(1, ap.Dot(ab)/l))
	}
	return ap.Sub(ab.Scale(t)).Len(), t
}
