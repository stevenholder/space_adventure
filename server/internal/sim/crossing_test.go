package sim

import (
	"math"
	"testing"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/terrain"
)

// DN2: whoever crosses, at any hour, keeps place and velocity in the system.
func TestCrossing(t *testing.T) {
	space := &defs.Place{ID: "space", Origin: [3]float64{700, -40, 9}}
	world := &defs.Place{ID: "w", Radius: 1500, Origin: [3]float64{-48500, 32000, -138300},
		Day: &defs.Day{Length: 5400, Pole: terrain.Normalize(terrain.Vec{-.0022, .6428, -.7660})}}
	const t0 = 1.798e9
	at, q := Vec{600, 2300, -1500}, QuatFromBasis(Vec{0, 0, -1}, Vec{0, 1, 0}, Vec{1, 0, 0})
	for h := 0.; h < 24; h += .7 {
		now := t0 + h/24*5400
		out, in := NewCrossing(world, space, now), NewCrossing(space, world, now)
		there := out.Pos(at)
		if d := in.Pos(there).Sub(at).Len(); d > 1e-6 {
			t.Fatalf("hour %.1f: there and back is %v m off", h, d)
		}
		v := Vec{-12, 40, 31}
		if d := in.Vel(out.Vel(v, there), at).Sub(v).Len(); d > 1e-9 {
			t.Fatalf("hour %.1f: there and back is %v m/s off", h, d)
		}
		b := in.Quat(out.Quat(q))
		if d := math.Abs(b[0]*q[0] + b[1]*q[1] + b[2]*q[2] + b[3]*q[3]); math.Abs(d-1) > 1e-9 {
			t.Fatalf("hour %.1f: there and back is another attitude", h)
		}
		// The ground moves by what a point of it does in a second, in space.
		later := NewCrossing(world, space, now+.01).Pos(at).Sub(there).Scale(100)
		if d := later.Sub(out.Vel(Vec{}, there)).Len(); d > .01 {
			t.Fatalf("hour %.1f: the ground moves %v, a ship on it %v", h, later, out.Vel(Vec{}, there))
		}
	}
	if c := NewCrossing(world, world, t0); c.Pos(at) != at || c.Vel(at, at) != at || c.Quat(q) != q {
		t.Error("staying in a place that turns moves it")
	}
	// A place that does not turn is a shift, to the last bit.
	world.Day = nil
	if c := NewCrossing(world, space, t0); c.Pos(at) != at.Add(Vec(world.Origin)).Sub(Vec(space.Origin)) || c.Vel(at, at) != at || c.Quat(q) != q {
		t.Error("a place without a day turns")
	}
}
