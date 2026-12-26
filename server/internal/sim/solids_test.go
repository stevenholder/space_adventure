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
		if stop := RayStop(p, d, l, list); hitA && a > 0 && stop > a+1e-6 {
			t.Fatalf("a ray gets %v far, past the wall found at %v", stop, a)
		} else if other := RayStop(p, d, l, s.Along(nil, p, q)); other != stop {
			t.Fatalf("a ray gets %v far, in the whole list %v", other, stop)
		}
		if hitA != hitB || hitA && math.Abs(a-b) > 1e-9 {
			t.Fatalf("a shot hits %v %v, in the whole list %v %v", b, hitB, a, hitA)
		}
	}
}

func TestRayStop(t *testing.T) {
	half := float32(math.Sqrt2 / 2)
	upright := [4]float32{0, 0, 0, 1}
	for _, c := range []struct {
		name string
		col  protocol.Collider
		want float64
	}{
		{"nothing", protocol.Collider{Center: [3]float32{5, 0, 10}, Half: [3]float32{1, 1, 1}, Quat: upright}, 50},
		{"a sheet", protocol.Collider{Center: [3]float32{0, 0, 10}, Half: [3]float32{3, 3, .001}, Quat: upright}, 9.999},
		{"a turned wall", protocol.Collider{Center: [3]float32{0, 0, 10}, Half: [3]float32{.5, 3, 3}, Quat: [4]float32{0, half, 0, half}}, 9.5},
		{"behind", protocol.Collider{Center: [3]float32{0, 0, -10}, Half: [3]float32{1, 1, 1}, Quat: upright}, 50},
		{"around the eye", protocol.Collider{Half: [3]float32{1, 1, 1}, Quat: upright}, 50},
		{"too far", protocol.Collider{Center: [3]float32{0, 0, 60}, Half: [3]float32{1, 1, 1}, Quat: upright}, 50},
		{"a rock", protocol.Collider{Kind: protocol.ColliderSphere, Center: [3]float32{0, 0, 10}, Half: [3]float32{2}}, 8},
		{"beside a rock", protocol.Collider{Kind: protocol.ColliderSphere, Center: [3]float32{3, 0, 10}, Half: [3]float32{2}}, 50},
		{"behind a rock", protocol.Collider{Kind: protocol.ColliderSphere, Center: [3]float32{0, 0, -10}, Half: [3]float32{2}}, 50},
	} {
		if got := RayStop(Vec{}, Vec{0, 0, 1}, 50, []protocol.Collider{c.col}); math.Abs(got-c.want) > 1e-3 {
			t.Errorf("%s: %v, want %v", c.name, got, c.want)
		}
	}
}
