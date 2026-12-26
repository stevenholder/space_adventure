// Phase 4 — stepRover, the ground drive model (GDD "Phase 4 — ground drive
// model", steps 1–10, implemented in order and mirrored line-for-line by
// client/shared/Sim/Drive.cs; C30 diffs the two at ≤ 1e-6 over ≥ 1000
// ticks, so any change here must land in both).
//
// The model is deliberately simpler than flight: no angular velocity state,
// no boost. Yaw comes straight off the steer input, lateral grip does the
// wheels' job, and terrain does the suspension — the rover's origin follows
// the surface exactly like a body's foot point. The tops of boxes and treads
// carry it as the terrain does (floors.go). Airborne it is a ballistic
// brick: no steer, no throttle, no grip.

package sim

import (
	"math"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

// GDD "Ground drive model" rule table. A row of vehicles.json may have its own
// AccelDrive, VmaxDrive and SteerRate, and a brake (VehicleState.numbers).
const (
	AccelDrive     = 8.0                  // accel_drive, m/s²
	VmaxDrive      = 16.0                 // vmax_drive, m/s
	SteerRate      = 1.2                  // steer_rate, rad/s
	Grip           = 6.0                  // grip, 1/s — lateral half-life ~0.12 s
	DampDrive      = 0.8                  // damp_drive, 1/s — coast half-life ~0.87 s
	HoldSpeed      = 0.1                  // hold_speed, m/s — parked is parked
	DriveSlopeMax  = 40.0 * math.Pi / 180 // drive_slope_max
	RoverSpawnDist = 20.0                 // rover_spawn_dist, m
)

// StepRover advances one rover by dt. Input (Throttle/Steer) is read from
// VehicleState, already sanitised by the gateway; a rover with no driver
// steps with zero input and coasts to a stop (GDD "Control handoff").
func StepRover(e *Ent, dt float64, ctx StepCtx) {
	v, ok := e.Data.(*VehicleState)
	if !ok || ctx.Terrain == nil {
		// Tolerant on purpose (see spawner.go): an Ent of the right Kind
		// with no state must not panic the tick loop.
		return
	}

	pos, vel := Vec(e.Pos), Vec(e.Vel)
	ground := ctx.Terrain.ForWheels() // with the water that carries it
	// sanitiseAxis clamps to [−1, 1] and zeroes non-finite, same as mode 0.
	throttle, steer := sanitiseAxis(v.Throttle), sanitiseAxis(v.Steer)

	// 1–2: local up, heading from the quat's forward projected to the
	// tangent plane. Fallback per the GDD: rotate(quat, +Y) projected.
	up := terrain.Normalize(pos)
	h := tangential(Rotate(Quat(e.Quat), Vec{0, 0, 1}), up)
	if h.Len() < EpsDeg {
		h = tangential(Rotate(Quat(e.Quat), Vec{0, 1, 0}), up)
	}
	h = terrain.Normalize(h)
	d := v.numbers()
	w := wheelsOf(pos, up, Quat(e.Quat), v.Grounded, ground)
	wet := ground.Under(pos) > 0
	floats := wet && afloat(ground, pos)

	// 3: steer, grounded only. Positive steer turns toward local +X
	// (right), which is a negative rotation about up by the right-hand
	// rule. Rodrigues, spelled out so the C# mirror is char-for-char.
	if v.Grounded && steer != 0 {
		h = rotateAboutAxis(h, up, -steer*d.Steer*dt)
	}

	// 4: throttle, grounded only, and under the slope cutoff OR pointed
	// downhill: past drive_slope_max uphill throttle is refused, but throttle
	// that would carry the rover downhill still works, so a rover that comes
	// to rest on a scarp can always drive off it ("a rover never wedges").
	// Reverse at half accel, same rule as the flight model's backward thrust.
	// A vehicle with a brake of its own uses that against the way it goes.
	// In water no slope refuses, or a steep bank would hold what came down it; and
	// what floats goes only to the nearer shore (water.go).
	if floats && throttle != 0 && !waterAllows(ground, pos, h, throttle) {
		throttle = 0
	}
	if v.Grounded && throttle != 0 && (wet || w.driveAllowed(ground, up, h, throttle)) {
		a := d.Accel * effMult(v.EffMult)
		if throttle < 0 {
			a = d.Accel * 0.5 * effMult(v.EffMult)
		}
		if d.Brake > 0 && throttle*vel.Dot(h) < 0 {
			a = d.Brake * effMult(v.EffMult)
		}
		vel = vel.Add(h.Scale(throttle * a * dt))
	}

	// 5: gravity, always, along local −up.
	vel = vel.Sub(up.Scale(Gravity * dt))

	// 6: grip and coast, tangent-frame split, grounded only.
	if v.Grounded {
		vr := vel.Dot(up)
		vt := vel.Sub(up.Scale(vr))
		vf := vt.Dot(h)
		vlat := vt.Sub(h.Scale(vf))
		vlat = vlat.Scale(math.Exp(-Grip * dt))
		if throttle == 0 {
			vf *= math.Exp(-DampDrive * dt)
			// Static friction: exponential decay never reaches zero, and a
			// parked rover on any grade would creep downhill forever.
			if vf*vf+vlat.Dot(vlat) < HoldSpeed*HoldSpeed {
				vf = 0
				vlat = Vec{}
			}
		}
		vel = up.Scale(vr).Add(h.Scale(vf)).Add(vlat)
	}

	// 7: clamp tangential speed.
	vr := vel.Dot(up)
	vt := vel.Sub(up.Scale(vr))
	most := d.Vmax
	if floats {
		most = math.Min(most, AfloatVmax)
	}
	if l := vt.Len(); l > most {
		vel = vt.Scale(most / l).Add(up.Scale(vr))
	}

	// 8: integrate.
	pos = pos.Add(vel.Scale(dt))

	// 8b: the hull out of anything solid (structures, rocks, props, bodies,
	// other vehicles), by the pose it started the tick with, but for the floors
	// it drives on. Before step 9, so the follow re-seats whatever the push did
	// to the height.
	var cs []protocol.Collider
	if ctx.CollidersFor != nil {
		cs = ctx.CollidersFor(e.ID, pos)
	}
	lain := false
	if len(cs) > 0 {
		pos, vel, lain = w.resolveHull(pos, vel, Quat(e.Quat), v.hull(), cs, ground)
	}

	// 9: terrain following — the origin point, like a body's foot — or the
	// floor under it that is higher.
	u := terrain.Normalize(pos)
	r := ground.SampleRadius(u)
	n := u
	v.Grounded = pos.Len() <= r+GroundSnap
	on, floor, onBox := pos, u, false
	if len(cs) > 0 {
		v.Grounded = v.Grounded || w.reachesGround(pos, u, r, ground)
		on, floor, onBox = w.floorUnder(pos, u, r, cs)
	}
	switch {
	case onBox && on.Len() > r:
		pos, n, v.Grounded = on, floor, true
		h = h.Sub(u.Scale(h.Dot(n) / n.Dot(u))) // straight up onto it: turned onto it, the nose would leave the ramp's line a little more each tick
	case v.Grounded || onBox:
		pos, n, v.Grounded = u.Scale(r), ground.SurfaceNormal(u), true
		if wet { // as on a box, or a steep bank would hold its nose along the shore
			h = h.Sub(u.Scale(h.Dot(n) / n.Dot(u)))
		}
	}
	// 9a: water too deep for its wheels stops it at its edge. What comes over that
	// in the air, or falls off a bridge, floats.
	if !floats && !onBox && entersDeep(ground, w.from, pos, wet && w.onBox) {
		pos, vel, v.Grounded = w.from, Vec{}, w.grounded
		if u = terrain.Normalize(pos); v.Grounded {
			n = w.n
			h = h.Sub(u.Scale(h.Dot(n) / n.Dot(u)))
		} else {
			n = u
		}
	}
	if rad := vel.Dot(u); v.Grounded && rad < 0 {
		vel = vel.Sub(u.Scale(rad))
	}
	// 9b: it lies on something with its middle over nothing. The wheels at one
	// end still reach it, so it can always drive off ("a rover never wedges").
	if lain && !v.Grounded && throttle != 0 {
		vel = vel.Add(h.Scale(throttle * d.Accel * 0.5 * effMult(v.EffMult) * dt))
	}

	// 10: orientation from the ground normal (radial up when airborne).
	h2 := tangential(h, n)
	if h2.Len() < EpsDeg {
		h2 = tangential(Rotate(Quat(e.Quat), Vec{0, 1, 0}), n)
	}
	h2 = terrain.Normalize(h2)

	e.Pos, e.Vel = [3]float64(pos), [3]float64(vel)
	e.Quat = [4]float64(QuatFromBasis(terrain.Cross(n, h2), n, h2))

	// The wire's grounded flag mirrors the carried state so the client's
	// rover predictor can reconcile it instead of re-deriving it at the
	// snap boundary, where a re-derivation can disagree by one tick.
	if v.Grounded {
		e.Flags |= protocol.FlagGrounded
	} else {
		e.Flags &^= protocol.FlagGrounded
	}
}

// numbers is how it drives: its row's own, and the rule table's for the rest.
func (v *VehicleState) numbers() defs.VehicleDrive {
	d := defs.VehicleDrive{}
	if v.Def != nil {
		d = v.Def.Drive
	}
	if d.Vmax == 0 {
		d.Vmax = VmaxDrive
	}
	if d.Accel == 0 {
		d.Accel = AccelDrive
	}
	if d.Steer == 0 {
		d.Steer = SteerRate
	}
	return d
}

// driveAllowed is step 4's slope rule: slope ≤ drive_slope_max, or the
// drive direction (h, reversed for negative throttle) has a positive
// component along the downhill tangent — gravity-down projected onto the
// ground plane at the surface normal n:
//
//	downhill = normalize(g − n·dot(g, n)),  g = −up
//
// On a box or tread the normal is the floor's. Drive.cs DriveAllowed is the
// same expression in the same order.
func (w *wheels) driveAllowed(t *terrain.Field, up, h Vec, throttle float64) bool {
	n := w.n
	if w.onBox {
		if n.Dot(up) >= math.Cos(DriveSlopeMax) {
			return true
		}
	} else {
		if t.Slope(up) <= DriveSlopeMax {
			return true
		}
		n = t.SurfaceNormal(up)
	}
	g := up.Scale(-1)
	downhill := terrain.Normalize(g.Sub(n.Scale(g.Dot(n))))
	dir := h
	if throttle < 0 {
		dir = h.Scale(-1)
	}
	return dir.Dot(downhill) > 0
}

// rotateAboutAxis rotates v about unit axis k by ang (Rodrigues). The C#
// mirror must use this exact expression — not a quaternion — so the two
// sims agree to C30's bar.
func rotateAboutAxis(v, k Vec, ang float64) Vec {
	c, s := math.Cos(ang), math.Sin(ang)
	return v.Scale(c).Add(terrain.Cross(k, v).Scale(s)).Add(k.Scale(k.Dot(v) * (1 - c)))
}
