// The moves of a body on foot beside walking: crouch, slide and roll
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
	MoveStopped    = 1.5 // m/s left after the colliders: something stopped it

	crouchHeight, crouchEye = 1.3, 1.1
	lowHeight, lowEye       = 1.0, 0.8 // sliding or rolling
)

// HitHeight is the height of the hit capsule of a body that stands `stand` tall.
func (s *State) HitHeight(stand float64) float64 {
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
	}
	return 0
}

// Dashing: a slide or a roll runs, and it moves the body.
func (s *State) Dashing() bool { return s.Move == MoveSlide || s.Move == MoveRoll }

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
func stepMove(s *State, mask uint16, load uint8, wish, up Vec, m mode, sprint, jump bool) {
	if !s.Dashing() && s.MoveWait > 0 {
		s.MoveWait--
	}
	if load != LoadFree && load != LoadOver {
		s.EndMove()
		return
	}
	if s.Dashing() {
		if s.MoveTicks > 0 && m == modeGround && !(s.Move == MoveSlide && jump) {
			return
		}
		s.EndMove()
	}
	crouch := mask&ActionCrouch != 0
	if m == modeGround && s.MoveWait == 0 && load == LoadFree {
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
