package sim

import (
	"space-adventure/server/internal/defs"
	"testing"
)

var testVehicles = func() map[string]*defs.Vehicle {
	reg, err := defs.Load()
	if err != nil {
		panic(err)
	}
	return reg.Vehicles
}()

// A seat past the first two, an unknown vehicle and one without a row must not
// panic: a vehicle's numbers come from data now.
func TestVehicleWithoutARow(t *testing.T) {
	at := Vec{0, 150, 0}
	if p := ComposeSeat(nil, at, Quat{0, 0, 0, 1}, 1); p != at {
		t.Fatalf("seat of nothing at %v", p)
	}
	var b SeatBank
	if b.ValidSeat(1) || b.SeatOf(7) != 0 || b.hull() != nil {
		t.Fatal("a vehicle without a row has seats")
	}
	if VehicleDef(&Ent{}) != nil {
		t.Fatal("an entity that is no vehicle has a row")
	}
}
