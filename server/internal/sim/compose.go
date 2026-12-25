// Seated-body composition (GDD "Seats and occupancy"):
//
//	pos  = vehicle.pos + rotate(vehicle.quat, seat_pos[seat])
//	quat = vehicle.quat, vel = vehicle.vel, grounded = vehicle.grounded
//
// A seated body is attached, not co-simulated: the integrator never steps
// it, the server composes its snapshot transform every tick, and the client
// renders that as given (PROTOCOL: "the client … never re-composes").
// Where the seats are is the vehicle's row in server/data/vehicles.json.

package sim

import (
	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/terrain"
)

// ComposeSeat returns the world pos of a body in the given seat of the
// given vehicle. Invalid seats degrade to the vehicle origin.
func ComposeSeat(v *defs.Vehicle, vehiclePos Vec, vehicleQuat Quat, seat uint16) Vec {
	if v == nil || seat == 0 || int(seat) > len(v.Seats) {
		return vehiclePos
	}
	return vehiclePos.Add(Rotate(vehicleQuat, Vec(v.Seats[seat-1].Pos)))
}

// SeatEyeAbove is how far over the seat its eye is: a seated passenger's shot
// starts there. Along the planet's up, not the vehicle's -- ponytail: off by
// 0.6·sin(tilt) on a slope, a few cm.
func SeatEyeAbove(v *defs.Vehicle, seat uint16) float64 {
	if v == nil || seat == 0 || int(seat) > len(v.Seats) {
		return 0
	}
	return v.Seats[seat-1].Eye[1] - v.Seats[seat-1].Pos[1]
}

// DisembarkState places a body leaving the vehicle, per the GDD disembark
// rule: vehicle_pos + rotate(vehicle_quat, the row's exit) projected
// radially onto the surface, vel = 0, facing = vehicle forward projected
// to the tangent plane (spawn-facing fallback when degenerate).
func DisembarkState(v *defs.Vehicle, t *terrain.Field, vehiclePos Vec, vehicleQuat Quat) State {
	p := vehiclePos
	if v != nil {
		p = p.Add(Rotate(vehicleQuat, Vec(v.Exit)))
	}
	up := terrain.Normalize(p)
	t = t.At(p)
	pos := up.Scale(t.SampleRadius(up))
	if v != nil && len(v.Hull.Rooms) > 0 {
		pos = p // one gets up inside
	}

	facing := tangential(Rotate(vehicleQuat, Vec{0, 0, 1}), up)
	if facing.Len() < EpsDeg {
		facing = tangential(Vec{0, 0, 1}, up)
		if facing.Len() < EpsDeg {
			facing = tangential(Vec{1, 0, 0}, up)
		}
	}
	return State{
		Pos:      pos,
		Vel:      Vec{},
		Grounded: t.Walkable(up),
		Facing:   terrain.Normalize(facing),
	}
}
