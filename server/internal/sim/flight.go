// Phase 5 — stepShip: the GDD flight model ("The flight model — M2
// context", steps 1–4) plus the Phase 5 space regime and landing rules,
// mirrored line-for-line by client/shared/Sim/Flight.cs. C34 diffs
// the two at ≤ 1e-6 over ≥ 1000 ticks, so any change lands in both.
//
// One deviation from the pseudocode, deliberate and mirrored: the GDD line
// `q ← normalize(s.quat ⊗ axisAngle(rotate(s.quat, ω) · dt))` post-
// multiplies a WORLD-axis rotation, which contradicts its own comment
// ("rotate about local axes") — ω's components are about local X/Y/Z, and
// the local form is q ⊗ axisAngle(ω · dt). This file implements the local
// form; the GDD line carries the correction note.

package sim

import (
	"math"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

// GDD "Flight model" + "The flight model — M2 context" + "Phase 5" tables.
const (
	FlightAccel      = 12.0
	FlightAccelBoost = 24.0
	FlightVmax       = 40.0
	FlightVmaxBoost  = 80.0
	FlightDamp       = 0.5
	AngvelMax        = 4.0
	AngvelMaxRoll    = 2.0
	AngvelTau        = 0.15

	SpaceHeight  = 110.0 // above the datum
	SpaceHyst    = 10.0
	LandSpeedMax = 8.0
	BounceK      = 0.3
	LandGrip     = 3.0
	FlightAssist = 1.5 // 1/s: how fast running engines stop a drift nobody asked for
	SinkLand     = 5.0 // m/s: on touching down under power, below LandSpeedMax
	SinkEase     = 0.8 // 1/s: and how much more per metre over the ground
	RightRate    = 2.0 // 1/s: how fast a landed ship with its engine off comes upright
)

// SpaceLine is how far from the planet's middle space begins: over the highest
// mountains where the ground is a world file's.
func SpaceLine(t *terrain.Field) float64 {
	if t.Fine != nil {
		return t.Fine.High + 40
	}
	return t.Datum() + SpaceHeight
}

func init() {
	RegisterStep(EntityKind(protocol.EntityTypeShip), StepShip)
}

// StepShip advances one ship by dt. Input is read from ShipState, already
// sanitised by the gateway; a ship with no pilot steps with zero input and
// coasts (in atmosphere) or drifts (in space).
func StepShip(e *Ent, dt float64, ctx StepCtx) {
	s, ok := e.Data.(*ShipState)
	if !ok || ctx.Terrain == nil || s.Held || s.Rail {
		return // tolerant, same rule as every other kind
	}

	thrust, lift := sanitiseAxis(s.Thrust), sanitiseAxis(s.Lift)
	roll := sanitiseAxis(s.Roll)
	yawRate := clampRate(s.YawRate)
	pitchRate := clampRate(s.PitchRate)
	if !s.Power {
		thrust, lift, roll, yawRate, pitchRate = 0, 0, 0, 0, 0
	}
	if s.Cruising { // slow to turn
		yawRate = math.Max(-CruiseTurn, math.Min(CruiseTurn, yawRate))
		pitchRate = math.Max(-CruiseTurn, math.Min(CruiseTurn, pitchRate))
	}

	pos, vel := Vec(e.Pos), Vec(e.Vel)
	q := Quat(e.Quat)
	up := terrain.Normalize(pos)
	ground := ctx.Terrain.At(pos).ForWheels() // a deck's floor, or the planet with the water that carries it

	// 1. Rotation — first-order toward the target, ship frame; ω carried.
	wt := Vec{pitchRate, yawRate, roll * AngvelMaxRoll}
	k := math.Exp(-dt / AngvelTau)
	w := Vec{
		wt[0] + (s.Omega[0]-wt[0])*k,
		wt[1] + (s.Omega[1]-wt[1])*k,
		wt[2] + (s.Omega[2]-wt[2])*k,
	}
	if ang := w.Len() * dt; ang > 1e-12 {
		q = quatNormalize(quatMulSim(q, quatAxisAngle(w.Scale(1/w.Len()), ang)))
	}

	// Over a deck always, on a planet once it is down and nobody turns it.
	if thrust == 0 && lift == 0 && (ground.Deck != nil || s.Grounded && wt == Vec{}) {
		q = righted(q, up, 1-math.Exp(-RightRate*dt))
	}

	fwd, top := Rotate(q, Vec{0, 0, 1}), Rotate(q, Vec{0, 1, 0})

	// 1a. The cruise drive: whether it charges, runs or is off (GDD "Cruise
	// drive").
	room := cruiseRoom(ctx.Zones, pos, fwd)
	switch {
	case !s.Cruise || !s.Power || !s.Space || thrust < 0 || room <= 0:
		s.Charge, s.Cruising = 0, false
	case !s.Cruising:
		if s.Charge++; s.Charge >= CruiseCharge {
			s.Charge, s.Cruising = 0, true
		}
	}

	// 2. Translation — thrust along ship forward, lift along its top. Running
	// engines also stop what nobody asked for: sideways and up or down at once,
	// and in atmosphere forward too. Without them only the air slows it.
	accel := FlightAccel * effMult(s.EffMult)
	cap := FlightVmax
	if s.Boost {
		accel, cap = FlightAccelBoost*effMult(s.EffMult), FlightVmaxBoost
	}
	factor := thrust
	if thrust < 0 {
		factor = 0.5 * thrust
	}
	// Out of cruise it slows down over some ticks, not in one.
	before := vel.Len()
	fast := s.Cruising || before > CruiseFast
	if before > CruiseFast {
		cap = math.Max(cap, before*math.Exp(-dt/CruiseDrop))
	}
	if s.Cruising {
		v, allowed := math.Max(0, vel.Dot(fwd)), math.Min(CruiseVmax, FlightVmaxBoost+room/CruiseEase)
		if v > allowed { // no faster than out of cruise: the edge appears as the nose turns
			v = math.Max(allowed, v*math.Exp(-dt/CruiseDrop))
		} else {
			v += (allowed - v) * (1 - math.Exp(-dt/CruiseUp))
		}
		vel = fwd.Scale(v)
	} else {
		vel = vel.Add(fwd.Scale(accel * factor * dt)).Add(top.Scale(accel * lift * dt))
		if s.Power {
			stop := 1 - math.Exp(-FlightAssist*dt)
			ahead, rise := fwd.Scale(vel.Dot(fwd)), top.Scale(vel.Dot(top))
			side := vel.Sub(ahead).Sub(rise)
			vel = vel.Sub(side.Scale(stop))
			if lift == 0 {
				vel = vel.Sub(rise.Scale(stop))
			}
			if thrust == 0 && !s.Space {
				vel = vel.Sub(ahead.Scale(stop))
			}
		} else if !s.Space {
			vel = vel.Scale(math.Exp(-FlightDamp * dt))
		}
		if l := vel.Len(); l > cap {
			vel = vel.Scale(cap / l)
		}
	}

	// 3. Gravity — airborne, in atmosphere, and only with the engines off. With
	// them on and no thrust it sinks no faster than it can still land from there.
	if !s.Grounded && !s.Space {
		if !s.Power {
			vel = vel.Sub(up.Scale(Gravity * dt))
		} else if thrust == 0 {
			most := SinkLand + SinkEase*math.Max(0, pos.Len()-ground.SampleRadius(up))
			if vr := vel.Dot(up); vr < -most {
				vel = vel.Sub(up.Scale(vr + most))
			}
		}
	}

	// Grounded grip (GDD "Landing"): a landed ship slides to a stop and
	// then holds — thrust still works, which is the takeoff.
	if s.Grounded {
		vel = gripped(vel, up, dt)
	}

	// 4. Integrate, then origin-point contact with the landing rules.
	from := pos
	pos = pos.Add(vel.Scale(dt))
	idle := thrust == 0 && lift == 0
	floor, onFloor, lain := 0.0, false, false
	// 4a: the hull out of anything solid, by this tick's attitude (the
	// rover's step 8b, three spheres for the fuselage). Not at cruise speed:
	// only other ships are out there, and a tick is longer than they are.
	if ctx.CollidersFor != nil && !fast {
		cs := ctx.CollidersFor(e.ID, pos)
		p2, v2 := ResolveHull([3]float64(pos), [3]float64(vel), q, s.hull(), cs)
		push := Vec(p2).Sub(pos)
		pos, vel = Vec(p2), Vec(v2)
		if l := push.Len(); idle && l > 0 && push.Dot(up) >= l*math.Cos(MaxSlope) {
			// 4b: its hull lies on something. It comes upright and slides to a
			// stop, until it stands on it as on the ground.
			lain = true
			if wt == (Vec{}) {
				q = righted(q, up, 1-math.Exp(-RightRate*dt))
			}
			vel = gripped(vel, up, dt)
			if vel.Sub(up.Scale(vel.Dot(up))).Len() < 1e-9 { // stopped: a push out of what leans is no step aside
				pos = from.Add(up.Scale(pos.Sub(from).Dot(up)))
			}
		}
		floor, onFloor = shipFloor(from, pos, cs)
	}
	dir := terrain.Normalize(pos)
	r := ground.SampleRadius(dir)
	if onFloor && floor > r {
		r = floor // the top of a box carries it as the ground does
	}
	if pos.Len() < r {
		pos = dir.Scale(r)
		if vr := vel.Dot(dir); vr < 0 {
			if -vr <= LandSpeedMax {
				// Settle: kill the inward radial, grounded.
				vel = vel.Sub(dir.Scale(vr))
				// On deeper water it floats and has not landed; a pad over it is a floor.
				s.Grounded = r == floor || ground.WaterDepth(dir) <= terrain.WheelDraught
			} else {
				// Hard landing: reflect at bounce_k restitution — the
				// penalty is the bounce; tunnelling is impossible either
				// way, the clamp above already ran.
				vel = vel.Sub(dir.Scale(vr * (1 + BounceK)))
				s.Grounded = false
			}
		}
	}
	if pos.Len() > r+GroundSnap {
		s.Grounded = false
	} else if lain && onFloor && Rotate(q, Vec{0, 1, 0}).Dot(up) > 0.9999 {
		s.Grounded = true // upright, and its hull holds the middle this little over the floor
	}

	// Space regime, hysteresis on the radius (GDD "Space regime"): the
	// transition changes no state but the flag.
	switch {
	case ground.Deck != nil:
		s.Space = false // over a deck it flies as over a planet, and lands
	case pos.Len() >= SpaceLine(ground)+SpaceHyst/2:
		s.Space = true
	case pos.Len() <= SpaceLine(ground)-SpaceHyst/2:
		s.Space = false
	}

	e.Pos, e.Vel = [3]float64(pos), [3]float64(vel)
	e.Quat = [4]float64(q)
	s.Omega = w

	e.Flags = 0
	if s.Grounded {
		e.Flags |= protocol.FlagGrounded
	}
	if s.Space {
		e.Flags |= protocol.FlagSpace
	}
	if !s.Power {
		e.Flags |= protocol.FlagEnginesOff
	}
	if s.Cruising {
		e.Flags |= protocol.FlagCruising
	} else if s.Charge > 0 {
		e.Flags |= protocol.FlagCharging
	}
}

// gripped is vel after a tick of land_grip: what goes along the ground decays.
func gripped(vel, up Vec, dt float64) Vec {
	vr := vel.Dot(up)
	vt := vel.Sub(up.Scale(vr))
	vt = vt.Scale(math.Exp(-LandGrip * dt))
	if vt.Len() < HoldSpeed {
		vt = Vec{}
	}
	return vt.Add(up.Scale(vr))
}

// righted turns q the part k of the way to standing upright. A ship on its
// nose would rest on the hull under the floor and never have landed.
func righted(q Quat, up Vec, k float64) Quat {
	top := Rotate(q, Vec{0, 1, 0})
	axis := terrain.Cross(top, up)
	sin := axis.Len()
	if sin < 1e-9 {
		if top.Dot(up) > 0 {
			return q
		}
		axis, sin = Rotate(q, Vec{0, 0, 1}), 1 // on its back: roll over
		return quatNormalize(quatMulSim(quatAxisAngle(axis, math.Pi*k), q))
	}
	return quatNormalize(quatMulSim(quatAxisAngle(axis.Scale(1/sin), math.Atan2(sin, top.Dot(up))*k), q))
}

// clampRate sanitises a rate input to ±angvel_max, non-finite → 0.
func clampRate(x float64) float64 {
	if math.IsNaN(x) || math.IsInf(x, 0) {
		return 0
	}
	if x > AngvelMax {
		return AngvelMax
	}
	if x < -AngvelMax {
		return -AngvelMax
	}
	return x
}

// quatAxisAngle builds a rotation of ang radians about unit axis. The same
// maths as defs' private copy, deliberately duplicated (Sim depends on
// nothing) and mirrored char-for-char in Flight.cs.
func quatAxisAngle(axis Vec, ang float64) Quat {
	half := ang / 2
	s := math.Sin(half)
	return Quat{axis[0] * s, axis[1] * s, axis[2] * s, math.Cos(half)}
}

// QuatMul is quatMulSim for the other packages.
func QuatMul(a, b Quat) Quat { return quatMulSim(a, b) }

// quatMulSim returns a⊗b (apply b first, then a — Hamilton product).
func quatMulSim(a, b Quat) Quat {
	return Quat{
		a[3]*b[0] + a[0]*b[3] + a[1]*b[2] - a[2]*b[1],
		a[3]*b[1] - a[0]*b[2] + a[1]*b[3] + a[2]*b[0],
		a[3]*b[2] + a[0]*b[1] - a[1]*b[0] + a[2]*b[3],
		a[3]*b[3] - a[0]*b[0] - a[1]*b[1] - a[2]*b[2],
	}
}

func quatNormalize(q Quat) Quat {
	n := math.Sqrt(q[0]*q[0] + q[1]*q[1] + q[2]*q[2] + q[3]*q[3])
	if n == 0 {
		return Quat{0, 0, 0, 1}
	}
	return Quat{q[0] / n, q[1] / n, q[2] / n, q[3] / n}
}
