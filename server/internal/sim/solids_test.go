package sim

import (
	"math"
	"math/rand"
	"slices"
	"testing"

	"space-adventure/server/internal/protocol"
)

// What a mover or a shot is given is what it would find in the whole list.
func TestSolids(t *testing.T) {
	r := rand.New(rand.NewSource(3))
	at := func() Vec { return Vec{5000 + 300*r.Float64(), 400*r.Float64() - 200, 400*r.Float64() - 200} }
	var list []protocol.Collider
	for range 3000 {
		p, h := at(), .3+r.Float64()*r.Float64()*30
		list = append(list, protocol.Collider{Kind: uint8(r.Intn(2)), Center: [3]float32{float32(p[0]), float32(p[1]), float32(p[2])},
			Half: [3]float32{float32(h), float32(h * r.Float64()), float32(h)}, Quat: [4]float32{0, 0, 0, 1}})
	}
	s := NewSolids(list)
	for range 400 {
		p := at()
		var want []protocol.Collider
		for _, c := range list {
			if o, rad := ColliderBall(c); o.Sub(p).Len() < rad+SolidReach {
				want = append(want, c)
			}
		}
		if !slices.Equal(s.Near(nil, p), want) {
			t.Fatal("not the same near", p)
		}
		q := at()
		d := q.Sub(p)
		l := d.Len()
		d = d.Scale(1 / l)
		a, hitA := SegmentColliderHit([3]float64(p), [3]float64(d), l, list)
		b, hitB := SegmentColliderHit([3]float64(p), [3]float64(d), l, s.Along(nil, p, q))
		if hitA != hitB || hitA && math.Abs(a-b) > 1e-9 {
			t.Fatalf("a shot hits %v %v, in the whole list %v %v", b, hitB, a, hitA)
		}
	}
}
