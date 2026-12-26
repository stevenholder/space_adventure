package sim

import (
	"math"

	"space-adventure/server/internal/protocol"
)

// Solids is everything static that is solid, by place: a planet with cities has
// too many to look at all of them for every step and every shot. What comes back
// is in the order of the list, so a body that steps against it ends where it
// would against all of them. Mirrored in client/shared/Sim/Solids.cs.
type Solids struct {
	list  []protocol.Collider
	balls []solidBall // around each
	cells map[[3]int16][]int32
}

type solidBall struct {
	at Vec
	r  float64
}

const (
	solidCell = 48.0
	// SolidReach is how far from its position a mover can touch something in one
	// tick: 4 m of hull, 6 m of flight, and room for pushes from one thing into
	// the next.
	SolidReach = 25.0
)

// ColliderBall is a sphere around a collider.
func ColliderBall(c protocol.Collider) (at Vec, r float64) {
	at, r = Vec{float64(c.Center[0]), float64(c.Center[1]), float64(c.Center[2])}, float64(c.Half[0])
	if c.Kind != protocol.ColliderSphere {
		r = Vec{float64(c.Half[0]), float64(c.Half[1]), float64(c.Half[2])}.Len()
	}
	return at, r
}

func solidKey(p Vec) [3]int16 {
	return [3]int16{int16(math.Floor(p[0] / solidCell)), int16(math.Floor(p[1] / solidCell)), int16(math.Floor(p[2] / solidCell))}
}

// NewSolids sorts list by place: every collider is in all the cells from where it
// can be reached.
func NewSolids(list []protocol.Collider) *Solids {
	s := &Solids{list: list, balls: make([]solidBall, len(list)), cells: map[[3]int16][]int32{}}
	for i, c := range list {
		at, r := ColliderBall(c)
		s.balls[i] = solidBall{at, r}
		r += SolidReach
		lo, hi := solidKey(at.Sub(Vec{r, r, r})), solidKey(at.Add(Vec{r, r, r}))
		for x := lo[0]; x <= hi[0]; x++ {
			for y := lo[1]; y <= hi[1]; y++ {
				for z := lo[2]; z <= hi[2]; z++ {
					// the nearest point of the cell
					var d2 float64
					for k, v := range [3]int16{x, y, z} {
						d := at[k] - math.Max(float64(v)*solidCell, math.Min(float64(v+1)*solidCell, at[k]))
						d2 += d * d
					}
					if d2 < r*r {
						k := [3]int16{x, y, z}
						s.cells[k] = append(s.cells[k], int32(i))
					}
				}
			}
		}
	}
	return s
}

// Len is how many there are.
func (s *Solids) Len() int { return len(s.list) }

// Near appends what is within reach of a mover at pos.
func (s *Solids) Near(out []protocol.Collider, pos Vec) []protocol.Collider {
	return s.Within(out, pos, SolidReach)
}

// Within is Near with another reach, SolidReach at most.
func (s *Solids) Within(out []protocol.Collider, pos Vec, reach float64) []protocol.Collider {
	for _, i := range s.cells[solidKey(pos)] {
		b := &s.balls[i]
		x, y, z, r := b.at[0]-pos[0], b.at[1]-pos[1], b.at[2]-pos[2], b.r+reach
		if x*x+y*y+z*z < r*r {
			out = append(out, s.list[i])
		}
	}
	return out
}

// Along appends what the line from a to b could hit, in no order that matters.
func (s *Solids) Along(out []protocol.Collider, a, b Vec) []protocol.Collider {
	ab := b.Sub(a)
	length := ab.Len()
	n := int(length/(1.5*SolidReach)) + 1 // so that every point is within reach of one looked from
	var last [3]int16
	start := len(out)
	for k := range n + 1 {
		p := a.Add(ab.Scale(float64(k) / float64(n)))
		key := solidKey(p)
		if k > 0 && key == last {
			continue
		}
		last = key
	next:
		for _, i := range s.cells[key] {
			c := &s.balls[i]
			t := 0.0
			if length > 0 {
				t = math.Max(0, math.Min(1, c.at.Sub(a).Dot(ab)/(length*length)))
			}
			if d := c.at.Sub(a.Add(ab.Scale(t))); d.Dot(d) > (c.r+.01)*(c.r+.01) {
				continue
			}
			for _, o := range out[start:] {
				if o == s.list[i] {
					continue next
				}
			}
			out = append(out, s.list[i])
		}
	}
	return out
}
