// Phase 28 gunplay (docs/GDD.md "Weapons" -> "Cone of fire" and
// "Headshots"): the per-shooter bloom state, the stance multipliers on the
// cone, and the head zone. The server owns all three; the client only draws
// a crosshair from the same numbers.
package sim

import (
	"math"

	"space-adventure/server/internal/defs"
)

const (
	// HeadZone is how far below the crown of a hitbox a hit counts as a
	// headshot, measured along the victim's own up from its feet.
	HeadZone = 0.30
	// MovingSpeed is the horizontal speed above which a shooter is moving
	// (cone × StanceMoving).
	MovingSpeed = 1.0
	// BloomGrace is how many fire_intervals after a shot the bloom holds
	// before it starts to decay: holding the trigger only grows it.
	BloomGrace = 1.25

	StanceMoving   = 1.5
	StanceAirborne = 2.0 // replaces StanceMoving, never stacks with it
	StanceCrouched = 0.8 // crouch_spread: crouched, on the ground, not moving
)

// Stance is how the shooter stood for one shot.
type Stance struct {
	Aiming   bool // the aim bit was set in the input in effect
	Moving   bool // horizontal speed > MovingSpeed
	Airborne bool // not grounded
	Crouched bool
}

// Mult is the cone multiplier for this stance with weapon wp:
// aiming × spread_ads (else × spread_hip, Phase 32), then airborne × 2 or
// else moving × 1.5, or else crouched × 0.8.
func (st Stance) Mult(wp defs.Weapon) float64 {
	m := 1.0
	if st.Aiming {
		ads := wp.SpreadAds
		if ads <= 0 {
			ads = defs.DefaultSpreadAds
		}
		m *= ads
	} else if wp.SpreadHip > 0 {
		m *= wp.SpreadHip // Phase 32: a laser tightens, a scope widens the hip cone
	}
	switch {
	case st.Airborne:
		m *= StanceAirborne
	case st.Moving:
		m *= StanceMoving
	case st.Crouched:
		m *= StanceCrouched
	}
	return m
}

// StanceOf derives the stance from a body's movement state: up is the
// body's radial up, vel its velocity.
func StanceOf(aiming bool, st State) Stance {
	up := st.Pos
	if l := up.Len(); l > 0 {
		up = up.Scale(1 / l)
	}
	horiz := st.Vel.Sub(up.Scale(st.Vel.Dot(up)))
	return Stance{Aiming: aiming, Moving: horiz.Len() > MovingSpeed, Airborne: !st.Grounded, Crouched: st.Move == MoveCrouch}
}

// Bloom is one shooter's cone-of-fire growth, in degrees above spread_base.
// It decays lazily — computed from tick numbers at the next shot, never
// stepped per tick.
type Bloom struct {
	Deg      float64
	LastTick uint32 // tick of the last shot (0 = never fired)
}

// Reset clears the bloom (a weapon switch).
func (b *Bloom) Reset() { *b = Bloom{} }

// Shot accounts one accepted shot on tick and returns the cone half-angle,
// in DEGREES, this shot is drawn from: clamp(base + bloom, base, max) ×
// stanceMult, measured after the decay owed since the last shot and before
// this shot's own spread_per_shot is added.
//
// Decay runs at spread_decay deg/s, but only for the time beyond
// BloomGrace × fire_interval since the last shot (rounded up to whole
// ticks, the server's resolution), so a held trigger never recovers.
// Bloom itself is capped at spread_max − spread_base: the cone is clamped
// there anyway, and an uncapped bloom would make the recovery after a long
// burst outlast any cone it could still affect.
func (b *Bloom) Shot(wp defs.Weapon, tick uint32, stanceMult float64) float64 {
	if b.LastTick != 0 && tick > b.LastTick && b.Deg > 0 {
		elapsed := tick - b.LastTick
		grace := uint32(math.Ceil(BloomGrace*wp.FireInterval*TickHz - 1e-9))
		if elapsed > grace {
			b.Deg -= wp.SpreadDecay * float64(elapsed-grace) / TickHz
			if b.Deg < 0 {
				b.Deg = 0
			}
		}
	}
	cone := wp.SpreadBase + b.Deg
	if cone > wp.SpreadMax {
		cone = wp.SpreadMax
	}
	if cone < wp.SpreadBase {
		cone = wp.SpreadBase
	}
	b.Deg += wp.SpreadPerShot
	if room := wp.SpreadMax - wp.SpreadBase; room >= 0 && b.Deg > room {
		b.Deg = room
	}
	b.LastTick = tick
	return cone * stanceMult
}

// inHeadZone reports whether point lies in the top HeadZone of a hitbox of
// the given height standing on feet along up (the victim's own rewound
// frame). The crown cap above height counts as head too.
func inHeadZone(point, feet, up Vec, height float64) bool {
	return point.Sub(feet).Dot(up) >= height-HeadZone
}
