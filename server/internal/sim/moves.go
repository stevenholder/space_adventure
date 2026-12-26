// The moves of a body on foot beside walking: crouch, slide, roll and climb
// (docs/MOVES.md). Step carries them in State; client/shared/Sim/Moves.cs is
// the same rules in the same order.
package sim

import (
	"math"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

// The moves State.Move takes.
const (
	MoveNone uint8 = iota
	MoveCrouch
	MoveSlide
	MoveRoll
	MoveClimb
)

const (
	CrouchSpeed    = 2.0 // crouch_speed, m/s
	CrouchAimSpeed = 1.5 // m/s while aiming
	SlideFrom      = 6.0 // slide_from: m/s over the ground for a crouch to start a slide
	SlideTicks     = 18  // slide_ticks
	SlideSpeed     = 8.0 // slide_speed at its first tick...
	SlideEndSpeed  = 3.0 // ...and at its last
	RollTicks      = 14  // roll_ticks
	RollSpeed      = 6.5 // roll_speed, m/s
	MoveWaitTicks  = 20  // move_wait: after a slide or roll, before the next
	ClimbMin       = 0.5 // climb_min: m, the ledge over the feet
	ClimbMax       = 1.3 // climb_max
	ClimbReach     = 0.6 // climb_reach: m ahead, along the facing
	ClimbTicks     = 14  // climb_ticks: up first...
	ClimbOver      = 6   // ...and forward in the last of them
	MoveStopped    = 1.5 // m/s left after the colliders: something stopped it

	crouchHeight, crouchEye = 1.3, 1.1
	lowHeight, lowEye       = 1.0, 0.8 // sliding or rolling
)

// HitHeight is the height of the hit capsule of a body that stands `stand` tall.
func (s *State) HitHeight(stand float64) float64 {
	if s.Swims() {
		return math.Min(stand, s.Water+swimHead)
	}
	switch s.Move {
	case MoveCrouch:
		return math.Min(stand, crouchHeight)
	case MoveSlide, MoveRoll:
		return math.Min(stand, lowHeight)
	}
	return stand
}

// EyeHeight is where the body sees and shoots from, over its feet.
func (s *State) EyeHeight() float64 {
	if s.Swims() {
		return s.Water + swimEye
	}
	switch s.Move {
	case MoveCrouch:
		return crouchEye
	case MoveSlide, MoveRoll:
		return lowEye
	}
	return terrain.EyeHeightMeters
}

// MoveFlags is Move as the bits of a player's snapshot row.
func (s *State) MoveFlags() uint8 {
	switch s.Move {
	case MoveCrouch:
		return protocol.FlagCrouched
	case MoveSlide:
		return protocol.FlagSliding
	case MoveRoll:
		return protocol.FlagRolling
	case MoveClimb:
		return protocol.FlagClimbing
	}
	return 0
}

// Dashing: a slide or a roll runs, and it moves the body.
func (s *State) Dashing() bool { return s.Move == MoveSlide || s.Move == MoveRoll }

// HandsBusy: no shot and no swing, a roll, a climb or the water has the hands.
func (s *State) HandsBusy() bool { return s.Move == MoveRoll || s.Move == MoveClimb || s.Swims() }

// EndMove stands the body up; after a slide or a roll the wait starts.
func (s *State) EndMove() {
	if s.Dashing() {
		s.MoveWait = MoveWaitTicks
	}
	s.Move, s.MoveTicks = MoveNone, 0
}

// stepMove decides this tick's move (docs/MOVES.md, "Crouch, slide, roll").
// wish is the direction asked for, any length; sprint and jump are what is
// left of those bits after aim and load.
func stepMove(s *State, mask uint16, load uint8, wish, up Vec, m mode, sprint, jump bool, cs []protocol.Collider, t *terrain.Field) {
	if !s.Dashing() && s.MoveWait > 0 {
		s.MoveWait--
	}
	if load != LoadFree && load != LoadOver {
		s.EndMove()
		return
	}
	if s.Move == MoveClimb {
		if s.MoveTicks > 0 {
			return
		}
		s.EndMove()
	}
	if m == modeSwim { // the one move it has is out of the water
		s.EndMove()
		if jump {
			s.tryClimb(up, cs, s.Water+SwimClimb, t)
		}
		return
	}
	if s.Dashing() {
		if s.MoveTicks > 0 && m == modeGround && s.Water <= DashDepth && !(s.Move == MoveSlide && jump) {
			return
		}
		s.EndMove()
	}
	crouch := mask&ActionCrouch != 0
	if m == modeGround && s.MoveWait == 0 && load == LoadFree && s.Water <= DashDepth {
		if mask&ActionRoll != 0 {
			s.Move, s.MoveTicks, s.MoveTo = MoveRoll, RollTicks, s.Facing
			if wish.Len() > EpsDeg {
				s.MoveTo = terrain.Normalize(wish)
			}
			return
		}
		if over := tangential(s.Vel, up); crouch && sprint && !jump && over.Len() >= SlideFrom {
			s.Move, s.MoveTicks, s.MoveTo = MoveSlide, SlideTicks, terrain.Normalize(over)
			return
		}
	}
	if m == modeGround && jump && s.tryClimb(up, cs, ClimbMax, nil) {
		return
	}
	switch {
	case !crouch || m == modeGround && jump:
		s.Move = MoveNone
	case m != modeAir:
		s.Move = MoveCrouch
	} // in the air it keeps what it was: a bump does not stand it up
}

// dash is the velocity of a running slide or roll, one tick of it used.
func (s *State) dash(up Vec) {
	s.MoveTo = terrain.Normalize(tangential(s.MoveTo, up))
	speed := RollSpeed
	if s.Move == MoveSlide {
		k := float64(SlideTicks-int(s.MoveTicks)) / float64(SlideTicks-1)
		speed = SlideSpeed + (SlideEndSpeed-SlideSpeed)*k
	}
	s.MoveTicks--
	s.Vel = s.MoveTo.Scale(speed)
}

// tryClimb begins a climb when a ledge is in front of a body on the ground:
// the highest box or tread top over the point climb_reach ahead, between
// climb_min and most over the feet and no steeper than max_slope, with
// room for the chest sphere on the way up, across and there. bank is the ground of
// a swimmer, for whom that is a ledge too.
func (s *State) tryClimb(up Vec, cs []protocol.Collider, most float64, bank *terrain.Field) bool {
	at := s.Pos.Add(s.Facing.Scale(ClimbReach))
	high := 0.0
	if bank != nil {
		if h := bankAhead(at, bank); h <= most {
			high = h
		}
	}
	for i := range cs {
		n, top, ok := topFace(&cs[i], at, up)
		if !ok || n.Dot(up) < math.Cos(MaxSlope) {
			continue
		}
		if h := top.Sub(at).Dot(n) / n.Dot(up); h >= ClimbMin && h <= most && h > high && overTop(&cs[i], at.Add(up.Scale(h))) {
			high = h
		}
	}
	if high == 0 {
		return false
	}
	to := at.Add(up.Scale(high))
	for h := 0.0; ; h += BodyRadius {
		h = math.Min(h, high)
		if !roomFor(s.Pos.Add(up.Scale(h)), up, cs) {
			return false
		}
		if h == high {
			break
		}
	}
	if !roomFor(s.Pos.Add(up.Scale(high)).Add(to).Scale(0.5), up, cs) || !roomFor(to, up, cs) {
		return false
	}
	s.Move, s.MoveTicks, s.MoveTo, s.Vel = MoveClimb, ClimbTicks, to, Vec{}
	return true
}

// climb is one tick of a running climb: up first, then forward; at its end
// the body stands on the ledge.
func (s *State) climb(up Vec) {
	left := s.MoveTo.Sub(s.Pos)
	if s.MoveTicks > ClimbOver {
		s.Pos = s.Pos.Add(up.Scale(left.Dot(up) / float64(s.MoveTicks-ClimbOver)))
	} else {
		s.Pos = s.Pos.Add(left.Scale(1 / float64(s.MoveTicks)))
	}
	s.Vel, s.Grounded = Vec{}, true
	if s.MoveTicks--; s.MoveTicks == 0 {
		s.EndMove()
	}
}

// roomFor: a body with its feet here touches nothing but by a hair (a body
// that leans on the crate it climbs does).
func roomFor(feet, up Vec, cs []protocol.Collider) bool {
	c := feet.Add(up.Scale(BodySphereH))
	for i := range cs {
		if hit, _, _ := nearest(c, BodyRadius-0.02, cs[i], up); hit {
			return false
		}
	}
	return true
}

// topFace is the face of a box or tread that carries feet: its normal and
// centre. A tread has its own; a box's is the one that looks up most. False:
// it has none, or it is too far from p to matter.
func topFace(c *protocol.Collider, p, up Vec) (n, top Vec, ok bool) {
	if c.Kind == protocol.ColliderSphere {
		return
	}
	center := Vec{float64(c.Center[0]), float64(c.Center[1]), float64(c.Center[2])}
	half := Vec{float64(c.Half[0]), float64(c.Half[1]), float64(c.Half[2])}
	if d := p.Sub(center); d.Dot(d) > half.Dot(half)+4 {
		return
	}
	q := Quat{float64(c.Quat[0]), float64(c.Quat[1]), float64(c.Quat[2]), float64(c.Quat[3])}
	axis, sign := 1, 1.0
	if c.Kind == protocol.ColliderBox {
		l := Rotate(Quat{-q[0], -q[1], -q[2], q[3]}, up)
		for i := range l {
			if math.Abs(l[i]) > math.Abs(l[axis]) {
				axis = i
			}
		}
		sign = math.Copysign(1, l[axis])
	}
	var out Vec
	out[axis] = sign
	n = Rotate(q, out)
	return n, center.Add(n.Scale(half[axis])), true
}

// topSlack, m: what a collider's float32 loses on a planet. A centre 4 km out is right to a
// quarter of a millimetre, so two floors that join leave a crack; and a quaternion's rounding
// puts the top of a block 16 m tall some micrometres off. Feet must not fall through either.
const topSlack = 1e-3

// overTop: p, a point on the plane of c's top face, lies within the face.
func overTop(c *protocol.Collider, p Vec) bool { return nearTop(c, p, 0) }

// nearTop is overTop for a face that is wider by beyond all round.
func nearTop(c *protocol.Collider, p Vec, beyond float64) bool {
	d := p.Sub(Vec{float64(c.Center[0]), float64(c.Center[1]), float64(c.Center[2])})
	l := Rotate(Quat{-float64(c.Quat[0]), -float64(c.Quat[1]), -float64(c.Quat[2]), float64(c.Quat[3])}, d)
	for i := range l {
		if math.Abs(l[i]) > float64(c.Half[i])+beyond+topSlack {
			return false
		}
	}
	return true
}
