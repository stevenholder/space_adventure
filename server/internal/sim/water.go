// Water (docs/FRONTIER.md "Water"): only a place with a world file has any.
// client/shared/Sim/Water.cs is the same rules. The water that carries a body is
// ground to stand on (terrain.Field.ForBodies), so what lands in it, walks out of
// it or is saved in it needs no rule of its own.
package sim

import (
	"math"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

const (
	SwimDepth  = 1.0 // swim_depth: m over the feet; more than this and it swims
	SwimSpeed  = 2.0 // swim_speed, m/s
	SwimAccel  = 8.0 // swim_accel, m/s²
	SwimDrag   = 3.0 // swim_drag, 1/s without a direction
	SwimClimb  = 0.5 // swim_climb: m over the water, the highest edge a swimmer gets out onto
	WadeSlow   = 0.5 // wade_slow: of the speed, for each metre of depth
	DashDepth  = 0.5 // dash_depth: m; no slide and no roll in more
	swimEye    = 0.2 // m, the eyes over the water
	swimHead   = 0.3 // m, the top of the head
	AfloatVmax = 2.0 // afloat_vmax, m/s: a ground vehicle that got into deep water
	shoreStep  = 4.0 // m, a cell of the fine ground
	shoreSteps = 30
)

// Swims is whether the body is in water that carries it, or nearly.
func (s *State) Swims() bool { return s.Water > SwimDepth && s.Move != MoveClimb }

// Wading is what is left of the speed with the feet this deep.
func Wading(under float64) float64 { return 1 - WadeSlow*math.Min(under, SwimDepth) }

// swim is the velocity of a swimmer: the stroke, and its weight, which the water
// takes up at the floating depth.
func (s *State) swim(target, up Vec, dt float64) {
	vr := s.Vel.Dot(up)
	vt := s.Vel.Sub(up.Scale(vr))
	if target.Len() > 0 {
		vt = approach(vt, target, SwimAccel*dt)
	} else {
		vt = vt.Scale(math.Exp(-SwimDrag * dt))
	}
	s.Vel = vt.Add(up.Scale(math.Max(vr-Gravity*dt, -TerminalSpeed)))
}

// bankAhead is how high over at the ground is there, if one can stand on it.
func bankAhead(at Vec, t *terrain.Field) float64 {
	d := terrain.Normalize(at)
	if h := t.SampleRadius(d) - at.Len(); h >= ClimbMin && t.Walkable(d) {
		return h
	}
	return 0
}

// afloat is whether the water carries a ground vehicle here: t is ForWheels.
func afloat(t *terrain.Field, pos Vec) bool {
	return t.Under(pos) >= terrain.WheelDraught-1e-3 && t.WaterDepth(pos) > terrain.WheelDraught
}

// entersDeep is whether wheels that are in the water at to have left the shallows,
// or a ramp that leads into the water, for more than they go through.
func entersDeep(t *terrain.Field, from, to Vec, ramp bool) bool {
	return t.Under(to) > 0 && t.WaterDepth(to) > terrain.WheelDraught && (ramp || t.WaterDepth(from) <= terrain.WheelDraught)
}

// shoreAhead is how many steps from pos along dir the water is no deeper than
// wheels go.
func shoreAhead(t *terrain.Field, pos, dir Vec) int {
	for i := 1; i <= shoreSteps; i++ {
		if t.WaterDepth(pos.Add(dir.Scale(shoreStep*float64(i)))) <= terrain.WheelDraught {
			return i
		}
	}
	return shoreSteps + 1
}

// waterAllows is whether what floats at pos may go the way of its throttle: to the
// nearer shore of the two along h.
func waterAllows(t *terrain.Field, pos, h Vec, throttle float64) bool {
	if throttle < 0 {
		h = h.Scale(-1)
	}
	return shoreAhead(t, pos, h) <= shoreAhead(t, pos, h.Scale(-1))
}

// dryExit is whether one can stand at pos and does not swim there.
func dryExit(t *terrain.Field, pos Vec, cs []protocol.Collider) bool {
	return t.Under(pos) <= SwimDepth && roomFor(pos, terrain.Normalize(pos), cs)
}
