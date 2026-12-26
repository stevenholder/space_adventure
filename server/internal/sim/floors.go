// What wheels stand on besides the terrain: the tops of boxes and treads
// (docs/VEHICLES.md "On decks and ramps"). Mirrored line for line by
// client/shared/Sim/Floors.cs, as drive.go is by Drive.cs.
//
// Everything is decided by the plane of a top face and the middle of the
// vehicle, at two moments: where it stood when the tick began, and where it is
// now, against the plane it stood on. A floor is one the middle was not under
// at both. So a deck overhead is none, whatever the speed, and a ramp is one
// from the moment its foot is reached.

package sim

import (
	"math"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

const (
	DriveStep  = 0.35  // drive_step, m: a kerb this high is driven onto, and off
	floorJoint = 0.1   // m: a gap this wide between two floors is none
	onTerrain  = 0.002 // m: over the terrain by less than this is on it
)

// wheels is how a vehicle stood when the tick began.
type wheels struct {
	from     Vec  // its middle
	n        Vec  // the plane it stood on, its own up
	grounded bool // on anything
	onBox    bool // on a box or tread, not the terrain
}

func wheelsOf(pos, up Vec, q Quat, grounded bool, t *terrain.Field) wheels {
	return wheels{from: pos, n: Rotate(q, Vec{0, 1, 0}), grounded: grounded,
		onBox: grounded && pos.Len() > t.SampleRadius(up)+onTerrain}
}

// above is how far up, along u, the plane through top with the normal n is over p.
func above(n, top, p, u Vec) float64 { return top.Sub(p).Dot(n) / n.Dot(u) }

// lift is what p rises over the level tick on the plane it stood on: on a ramp
// a tick goes along the ramp, not into it.
func (w *wheels) lift(p, u Vec) float64 {
	if !w.onBox || w.n.Dot(u) < 0.1 {
		return 0
	}
	return above(w.n, w.from, p, u)
}

// base is how far over p, lifted already, the wheels are: on the terrain that
// is where the terrain is there.
func (w *wheels) base(p, u Vec, t *terrain.Field) float64 {
	if !w.grounded || w.onBox {
		return 0
	}
	return t.SampleRadius(u) - p.Len()
}

// carries is whether c has a top that could carry wheels: its normal and centre.
func carries(c *protocol.Collider, near, u Vec) (n, top Vec, ok bool) {
	if c.Hull {
		return
	}
	n, top, ok = topFace(c, near, u)
	return n, top, ok && n.Dot(u) >= math.Cos(MaxSlope)
}

// resolveHull is ResolveHull but for the floors the vehicle drives on or onto:
// those are step 9's. lain: something holds the hull up from below.
func (w *wheels) resolveHull(pos, vel Vec, q Quat, hull []defs.HullSphere, cs []protocol.Collider, t *terrain.Field) (Vec, Vec, bool) {
	up := terrain.Normalize(pos)
	lift := w.lift(pos, up)
	p, v, lain := pos.Add(up.Scale(lift)), vel, false
	for _, h := range hull {
		off := Rotate(q, Vec(h.At))
		for i := range cs {
			hit, n, depth := nearest(p.Add(off), h.R, cs[i], up)
			if !hit {
				continue
			}
			drives, over := w.drivesOn(&cs[i], cs, p, p.Add(off).Sub(n.Scale(h.R-depth)), up, t)
			if drives {
				continue
			}
			if !w.grounded && over > 0 && over < DriveStep {
				depth = math.Min(depth, over) // held at the edge it slides off, not thrown up from it
			}
			p = p.Add(n.Scale(depth))
			if d := v.Dot(n); d < 0 {
				v = v.Sub(n.Scale(d))
			}
			lain = lain || n.Dot(up) >= math.Cos(MaxSlope)
		}
	}
	return p.Sub(up.Scale(lift)), v, lain
}

// drivesOn is whether c, which the hull touches at at, is a floor for this
// vehicle and not a wall, and how far its top is over the middle. It is one if
// it is no more than a kerb there, or at the middle: a ramp ahead, whose foot
// the middle has not reached yet. So is the deck at the end of
// that ramp, which a long nose reaches first. From beside, a ramp is a wall
// wherever it is higher than a kerb.
func (w *wheels) drivesOn(c *protocol.Collider, cs []protocol.Collider, p, at, up Vec, t *terrain.Field) (bool, float64) {
	n, top, ok := carries(c, at, up)
	if !ok {
		return false, math.Inf(1)
	}
	base, step := w.base(p, up, t), 0.0
	if w.grounded {
		step = DriveStep
	}
	over := w.over(n, top, p, up, base)
	high := above(n, top, at, up) - step // to the plane that has to reach it
	if high <= above(w.n, p.Add(up.Scale(base)), at, up) || over <= step && abreast(c, n, p, up) {
		return true, over
	}
	for i := range cs {
		if !w.grounded || &cs[i] == c {
			continue
		}
		rn, rtop, ok := carries(&cs[i], at, up)
		if ok && above(rn, rtop, at, up) >= high && w.over(rn, rtop, p, up, base) <= step && abreast(&cs[i], rn, p, up) {
			return true, over
		}
	}
	return false, over
}

// over is how far a plane is over the wheels: the least of where it was when
// the tick began and where it is with the middle at p.
func (w *wheels) over(n, top, p, up Vec, base float64) float64 {
	return math.Min(above(n, top, w.from, up), above(n, top, p, up)-base)
}

// abreast is whether p is within the width of c's top, across its slope.
func abreast(c *protocol.Collider, n, p, up Vec) bool {
	across := terrain.Cross(up, n)
	if across.Len() < 1e-3 {
		return true // level
	}
	across = terrain.Normalize(across)
	l := Rotate(Quat{-float64(c.Quat[0]), -float64(c.Quat[1]), -float64(c.Quat[2]), float64(c.Quat[3])}, across)
	wide := math.Abs(l[0])*float64(c.Half[0]) + math.Abs(l[1])*float64(c.Half[1]) + math.Abs(l[2])*float64(c.Half[2])
	d := p.Sub(Vec{float64(c.Center[0]), float64(c.Center[1]), float64(c.Center[2])})
	return math.Abs(d.Dot(across)) <= wide
}

// reaches is the rule of this file: a floor that was over the middle by was
// when the tick began and is by is now. In the air it is one that was crossed.
func (w *wheels) reaches(was, is float64) bool {
	down := GroundSnap
	if w.grounded {
		down = DriveStep
	}
	return math.Min(was, is) <= DriveStep && math.Max(was, is) >= -down
}

// reachesGround is whether a vehicle that leaves a floor is on the terrain, r
// from the centre of the planet, though it is lower than ground_snap: the foot
// of a ramp, or a kerb.
func (w *wheels) reachesGround(pos, u Vec, r float64, t *terrain.Field) bool {
	if !w.onBox {
		return false
	}
	was := t.SampleRadius(terrain.Normalize(w.from)) - w.from.Len()
	return w.reaches(was, r-pos.Len()-w.lift(pos, u))
}

// shipFloor is how far from the centre of the planet the highest top is under a
// ship that came from from to pos. One it was under before is a wall or a roof.
func shipFloor(from, pos Vec, cs []protocol.Collider) (r float64, ok bool) {
	up := terrain.Normalize(pos)
	for i := range cs {
		n, top, carry := carries(&cs[i], pos, up)
		if !carry || above(n, top, from, up) > GroundSnap {
			continue
		}
		if at := pos.Add(up.Scale(above(n, top, pos, up))); at.Len() > r && nearTop(&cs[i], at, floorJoint) {
			r, ok = at.Len(), true
		}
	}
	return r, ok
}

// floorUnder is the highest floor the middle is on, and the point there.
func (w *wheels) floorUnder(pos, u Vec, r float64, cs []protocol.Collider) (on, n Vec, ok bool) {
	lift := w.lift(pos, u)
	base := lift
	if w.grounded && !w.onBox {
		base = r - pos.Len()
	}
	p := pos.Add(u.Scale(lift))
	best := math.Inf(-1)
	for i := range cs {
		fn, top, carry := carries(&cs[i], p, u)
		if !carry {
			continue
		}
		dy := above(fn, top, pos, u)
		if dy <= best || !w.reaches(above(fn, top, w.from, u), dy-base) {
			continue
		}
		if at := pos.Add(u.Scale(dy)); nearTop(&cs[i], at, floorJoint) {
			best, on, n, ok = dy, at, fn, true
		}
	}
	return on, n, ok
}
