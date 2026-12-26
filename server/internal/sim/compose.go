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
	"space-adventure/server/internal/protocol"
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
// radially onto the surface, or onto the floor of cs there that is about as
// high as the vehicle stands; vel = 0, facing = vehicle forward projected
// to the tangent plane (spawn-facing fallback when degenerate). From a vehicle
// on a deck nobody gets out over the railing: the other side, behind and
// ahead of it are tried first; nor into deep water, if one of those is out of it.
func DisembarkState(v *defs.Vehicle, t *terrain.Field, vehiclePos Vec, vehicleQuat Quat, cs []protocol.Collider) State {
	p := vehiclePos
	if v != nil {
		p = p.Add(Rotate(vehicleQuat, Vec(v.Exit)))
	}
	t = t.At(p).ForBodies()
	pos, floor := exitFloor(p, t, cs)
	if _, deck := exitFloor(vehiclePos, t, cs); deck && v != nil && v.Crew == 0 {
		ends := v.Hull.Box.Half[2] + 2*BodyRadius
		for _, at := range []Vec{Vec(v.Exit), {-v.Exit[0], v.Exit[1], v.Exit[2]}, {0, 0, -ends}, {0, 0, ends}, {}} {
			p = vehiclePos.Add(Rotate(vehicleQuat, at))
			pos, floor = exitFloor(p, t, cs)
			if p.Len()-pos.Len() < 1 && roomFor(pos, terrain.Normalize(pos), cs) {
				break
			}
		}
	}
	if v != nil && v.Crew == 0 && t.Under(pos) > SwimDepth {
		ends := v.Hull.Box.Half[2] + 2*BodyRadius
		for _, to := range []Vec{{-v.Exit[0], v.Exit[1], v.Exit[2]}, {0, 0, -ends}, {0, 0, ends}} {
			at := vehiclePos.Add(Rotate(vehicleQuat, to))
			if on, box := exitFloor(at, t, cs); dryExit(t, on, cs) {
				p, pos, floor = at, on, box
				break
			}
		}
	}
	up := terrain.Normalize(p)
	if v != nil && v.Crew > 0 {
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
		Grounded: floor || t.Walkable(up),
		Facing:   terrain.Normalize(facing),
	}
}

// exitFloor is the ground at p, or the highest box or tread top there that is
// over it and no more than a step over p; box says it is one of those.
func exitFloor(p Vec, t *terrain.Field, cs []protocol.Collider) (at Vec, box bool) {
	up := terrain.Normalize(p)
	at = up.Scale(t.SampleRadius(up))
	for i := range cs {
		n, top, ok := carries(&cs[i], p, up)
		if !ok {
			continue
		}
		if on := p.Add(up.Scale(above(n, top, p, up))); on.Len() > at.Len() && on.Len()-p.Len() <= DriveStep && overTop(&cs[i], on) {
			at, box = on, true
		}
	}
	return at, box
}
