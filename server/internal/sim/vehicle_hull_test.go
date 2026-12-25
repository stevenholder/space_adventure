package sim

import (
	"testing"

	"space-adventure/server/internal/defs"
)

// A body that ends up inside a hull leaves by the nearest face. If that is the
// underside, the ground puts it straight back and it is stuck in the vehicle:
// the box has to reach far enough down that a side or the roof is nearer.
func TestHullNeverPushesABodyDown(t *testing.T) {
	reg, err := defs.Load()
	if err != nil {
		t.Fatal(err)
	}
	for id, v := range reg.Vehicles {
		if id == "ship.v1" || len(v.Hull.Rooms) > 0 {
			continue // the ship keeps its first numbers; rooms are walked in
		}
		at := Vec{0, BodySphereH, 0}
		hit, n, _ := nearestBox(at, BodyRadius, VehicleCollider(v, Vec{}, Quat{0, 0, 0, 1}), Vec{0, 1, 0})
		if !hit || n[1] < -0.5 {
			t.Errorf("%s: a body in the middle is pushed %v (hit %v), want up or sideways", id, n, hit)
		}
	}
}
