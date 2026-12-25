// Hitscan shot resolution (docs/GDD.md, "Weapons" and "Health and damage"
// -> "Lag compensation"). ResolveShot is the single entry point: rewind,
// spread, ray-vs-capsule, falloff, damage — in that order, matching the GDD
// verbatim so a reordering here is a doc-drift bug, not a refactor.
package sim

import (
	"math"
	"math/rand"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

// eyeHeightMeters is terrain.EyeHeightMeters, aliased so call sites read
// locally. The GDD table calls eye_height client-only, but a hitscan shot's
// origin must be server-authoritative, so ResolveShot uses this constant
// rather than any client-supplied eye position. It is distinct from an
// entity's hitbox Height (the capsule used to hit *other* entities) — the
// shooter's own hitbox plays no part in where its eye sits.
const eyeHeightMeters = terrain.EyeHeightMeters

// Shot is a single hitscan shot request to resolve.
type Shot struct {
	// DamageMult scales the weapon's damage before rounding (Phase 11
	// Marksmanship efficacy). 0 means 1: a fresh player is bit-identical.
	DamageMult float64
	// EyeHeight is how far above the shooter's recorded position the shot
	// starts, along its rewound up. 0 means the eye recorded with it, or
	// eyeHeightMeters (a standing body); a seated shooter's recorded position is the seat, whose eye is
	// SeatEyeAbove over it (GDD "Rover seats": seat_eye − seat_pos).
	EyeHeight float64
	// Shooter is the firing entity's id. Only ever used to look up the
	// shooter's OWN rewound history — never trusted as a position.
	Shooter uint32
	// Dir is the aim direction at the moment of firing, before spread. Need
	// not be pre-normalised.
	Dir [3]float64
	// Tick is the server tick the shot resolves on.
	Tick uint32
	// RewindTicks is how far back, in ticks, to rewind shooter and target
	// history for lag compensation. The CALLER must already have clamped
	// this to [0, HistoryTicks] (rewind_max at TickHz) from its own
	// smoothed RTT/2 for the connection. ResolveShot trusts it verbatim and
	// does not re-clamp or otherwise inspect it: it has no client-supplied
	// value of its own to validate against, and re-deriving a clamp here
	// from something the client controls is exactly the hole that lets a
	// client shoot into the past.
	RewindTicks int
	// ConeHalfAngle is the spread cone's current half-angle, in radians, to
	// draw this shot's deviation from. It is the caller's bloom state —
	// spread_base grown by spread_per_shot per shot fired and recovered by
	// spread_decay deg/s, clamped to spread_max (GDD "Weapons"). ResolveShot
	// only draws a random deviation within whatever half-angle it is given
	// here; tracking bloom across shots is the caller's job, not this
	// function's.
	ConeHalfAngle float64
	// Headshots enables the head multiplier (Phase 28): a player's hitscan
	// shot. When set and the winning hit lands in the top HeadZone of a
	// victim whose def has Headshots, damage × wp.HeadshotMult after falloff.
	// False (every other caller) keeps the multiplier at 1.0.
	Headshots bool
	// Protect is the victim's armor (Phase 30): resolved AFTER the head
	// multiplier, at the zone the hit lands in, with the weapon's damage
	// type and pen. Nil, or a nil result, applies none.
	Protect func(victim uint32) *Protection
	// Bodies (Phase 31) are the players this shot may hit: not World ents,
	// tested at their rewound History pose like any target. A body that
	// wins comes back as Hit.Body with the damage BEFORE armor and nothing
	// applied — the server owns player damage (armor, soft death). The
	// caller lists only the players PvP allows (both in contested space).
	Bodies []Body
	// Wall is how far a ray gets before the world stops it (RayStop, hills),
	// at most max. Nil: nothing does.
	Wall func(from, dir Vec, max float64) float64
}

// Ray is the shot as the SERVER actually resolved it: the rewound eye it left
// from and the direction it went after spread was applied.
//
// It is returned whether or not anything was hit, because the `shot fired`
// event needs it either way. Broadcasting the client's own aim instead would
// draw every player a tracer along a line the shot did not take — and since
// the server owns spread, that line disagrees with the hit markers, which
// reads as broken hit registration and sends you debugging the netcode.
type Ray struct {
	Origin [3]float64
	Dir    [3]float64
	Reach  float64 // how far it got: the wall it ended in, or the weapon's range
}

// Hit is the outcome of a shot that hit something.
type Hit struct {
	Victim      uint32
	Point       [3]float64
	Damage      int
	HealthAfter int
	Headshot    bool // the head multiplier applied (Phase 28)
	// Phase 30: where it landed and what armor made of it.
	Zone    Zone
	Armored bool
	Stopped bool
	Wear    []Wear
	// Phase 31: Body is a player hit (Shot.Bodies; Damage is pre-armor and
	// unapplied). Overkill is the damage past the victim's last health
	// when the hit took it to 0 (soft death reads it); 0 otherwise.
	Body     bool
	Overkill int
}

// ResolveShot resolves one hitscan shot against w, per the GDD:
//
//  1. The ray origin is the shooter's own rewound eye position from
//     History — never a client-supplied value. No history sample, no hit.
//  2. Dir is deviated by a random angle within s.ConeHalfAngle, drawn from
//     rng (the server's per-connection RNG — never the client's).
//  3. Every damageable, alive entity except the shooter is tested as a ray
//     against a vertical capsule (that entity's def hitbox radius/height)
//     standing along THAT entity's own rewound up — not the shooter's,
//     which differs on a round world.
//  4. The nearest hit within wp.MaxRange wins, if no wall (s.Wall) is nearer;
//     beyond MaxRange there is no hit at all.
//  5. damage = round(wp.Damage * falloff * head), falloff linear from 1.0 at
//     FalloffStart to FalloffMin at FalloffEnd, clamped at both ends; head
//     is wp.HeadshotMult when s.Headshots, the victim's def has Headshots and
//     the hit point lies within HeadZone of the top of its hitbox (measured
//     along the victim's own rewound up from its rewound feet), else 1.
//  6. Damage is applied and health is clamped at 0.
//
// defOf resolves an entity's EntityDef (hitbox, Damageable) — combat keeps
// no registry of its own, so the caller supplies the lookup.
//
// Iteration follows w.order, never a range over w.Ents: map order is
// randomised per run, which would make which of two overlapping targets is
// hit non-deterministic.
func ResolveShot(w *World, h *History, s Shot, wp defs.Weapon,
	defOf func(*Ent) defs.EntityDef, rng *rand.Rand) (Ray, Hit, bool) {

	rewindTick := s.Tick - uint32(s.RewindTicks)

	eyePos, eyeUp, ok := h.At(rewindTick, s.Shooter)
	if !ok {
		return Ray{}, Hit{}, false
	}
	eh := eyeHeightMeters
	if _, eye := h.ShapeAt(rewindTick, s.Shooter); s.EyeHeight > 0 {
		eh = s.EyeHeight
	} else if eye > 0 {
		eh = eye
	}
	origin := Vec(eyePos).Add(Vec(eyeUp).Scale(eh))

	dir := ShotDirection(s.Dir, s.ConeHalfAngle, rng)
	reach := wp.MaxRange
	if s.Wall != nil {
		reach = min(reach, s.Wall(origin, dir, reach))
	}
	ray := Ray{Origin: [3]float64(origin), Dir: [3]float64(dir), Reach: reach}

	bestT := math.Inf(1)
	var bestID uint32
	var bestPoint, bestFeet, bestUp Vec
	var bestDef defs.EntityDef
	found := false

	for _, id := range w.order {
		if id == s.Shooter {
			continue
		}
		e := w.Ents[id]
		if e == nil || !Hittable(e) {
			continue
		}
		def := defOf(e)
		if !def.Damageable {
			continue
		}
		rpos, rup, ok := h.At(rewindTick, id)
		if !ok {
			continue
		}
		feet := Vec(rpos)
		head := feet.Add(Vec(rup).Scale(def.Hitbox.Height))
		t, hit := rayCapsule(origin, dir, feet, head, def.Hitbox.Radius)
		if !hit || t < 0 || t > reach || t >= bestT {
			continue
		}
		bestT = t
		bestID = id
		bestPoint = origin.Add(dir.Scale(t))
		bestFeet, bestUp, bestDef = feet, Vec(rup), def
		found = true
	}
	bestBody := false
	for _, b := range s.Bodies {
		if b.ID == s.Shooter {
			continue
		}
		rpos, rup, ok := h.At(rewindTick, b.ID)
		if !ok {
			continue
		}
		if tall, _ := h.ShapeAt(rewindTick, b.ID); tall > 0 {
			b.Height = tall // as the shooter saw it, crouched or not
		}
		feet := Vec(rpos)
		head := feet.Add(Vec(rup).Scale(b.Height))
		t, hit := rayCapsule(origin, dir, feet, head, b.Radius)
		if !hit || t < 0 || t > reach || t >= bestT {
			continue
		}
		bestT, bestID, bestBody = t, b.ID, true
		bestPoint = origin.Add(dir.Scale(t))
		bestFeet, bestUp = feet, Vec(rup)
		bestDef = defs.EntityDef{Damageable: true, Headshots: b.Headshots}
		bestDef.Hitbox.Height, bestDef.Hitbox.Radius = b.Height, b.Radius
		found = true
	}

	if !found {
		return ray, Hit{}, false
	}

	mult := s.DamageMult
	if mult <= 0 {
		mult = 1
	}
	head := s.Headshots && bestDef.Headshots &&
		inHeadZone(bestPoint, bestFeet, terrain.Normalize(bestUp), bestDef.Hitbox.Height)
	headMult := 1.0
	if head {
		headMult = wp.HeadshotMult
		if headMult <= 0 {
			headMult = defs.DefaultHeadshotMult
		}
	}
	damage := int(math.Round(float64(wp.Damage) * falloffAt(bestT, wp) * mult * headMult))
	zone := ZoneOf(bestPoint, bestFeet, terrain.Normalize(bestUp), bestDef.Hitbox.Height, bestDef.Hitbox.Radius, dir)
	if bestBody {
		return ray, Hit{Victim: bestID, Point: bestPoint, Damage: damage, Headshot: head, Zone: zone, Body: true}, true
	}
	var struck Struck
	if s.Protect != nil {
		struck = Resolve(Strike{Damage: damage, Type: wp.DamageType, Pen: wp.Pen}, zone, s.Protect(bestID))
		damage = struck.Damage
	}

	victim := w.Ents[bestID]
	overkill := 0
	if victim.Health > 0 && damage >= victim.Health {
		overkill = damage - victim.Health
	}
	victim.Health -= damage
	if victim.Health < 0 {
		victim.Health = 0
	}

	return ray, Hit{
		Victim:      bestID,
		Point:       bestPoint,
		Damage:      damage,
		HealthAfter: victim.Health,
		Headshot:    head,
		Zone:        zone,
		Armored:     struck.Armored,
		Stopped:     struck.Stopped,
		Wear:        struck.Wear,
		Overkill:    overkill,
	}, true
}

// Hittable is a world entity a shot, swing or blast can strike: alive, or
// downed (Phase 31: a downed body takes finishing damage) — never dead.
func Hittable(e *Ent) bool {
	if e.Flags&protocol.FlagDead != 0 {
		return false
	}
	return e.Health > 0 || e.Flags&protocol.FlagDowned != 0
}

// falloffAt returns the damage multiplier at range dist (GDD "Weapons"):
// 1.0 at or below FalloffStart, FalloffMin at or beyond FalloffEnd, linear
// in between, clamped at both ends.
func falloffAt(dist float64, wp defs.Weapon) float64 {
	if dist <= wp.FalloffStart {
		return 1.0
	}
	if dist >= wp.FalloffEnd {
		return wp.FalloffMin
	}
	span := wp.FalloffEnd - wp.FalloffStart
	if span <= 0 {
		return wp.FalloffMin
	}
	frac := (dist - wp.FalloffStart) / span
	return 1.0 + frac*(wp.FalloffMin-1.0)
}

// ShotDirection samples the same firing cone for public shots and practice targets.
func ShotDirection(aim [3]float64, halfAngle float64, rng *rand.Rand) Vec {
	dir := terrain.Normalize(aim)
	if halfAngle > 0 {
		return deviate(dir, halfAngle, rng)
	}
	return dir
}

// deviate rotates the unit vector d by a random angle drawn uniformly from
// [0, halfAngle) around a random azimuth about d — sampling the cone's
// polar angle, per "an angle drawn ... within the current cone half-angle"
// (GDD "Weapons").
func deviate(d Vec, halfAngle float64, rng *rand.Rand) Vec {
	theta := rng.Float64() * halfAngle
	phi := rng.Float64() * 2 * math.Pi

	u, v := perpBasis(d)
	sinT, cosT := math.Sin(theta), math.Cos(theta)
	return d.Scale(cosT).
		Add(u.Scale(math.Cos(phi) * sinT)).
		Add(v.Scale(math.Sin(phi) * sinT))
}

// perpBasis returns two unit vectors orthogonal to d and to each other,
// completing a right-handed basis with d.
func perpBasis(d Vec) (Vec, Vec) {
	ref := Vec{0, 1, 0}
	if math.Abs(d.Dot(ref)) > 0.999 {
		ref = Vec{1, 0, 0}
	}
	u := terrain.Normalize(terrain.Cross(ref, d))
	v := terrain.Cross(d, u)
	return u, v
}

// rayCapsule intersects the ray (ro + t*rd, rd unit) against the capsule of
// radius r standing on segment pa-pb (feet to head), returning the nearest
// such t. t may be negative (capsule behind the ray origin); callers filter
// that, same as any other out-of-range result. Adapted from the standard
// analytic ray/capsule intersection (body cylinder plus two end-cap
// spheres).
func rayCapsule(ro, rd, pa, pb Vec, r float64) (t float64, hit bool) {
	ba := pb.Sub(pa)
	oa := ro.Sub(pa)
	baba := ba.Dot(ba)
	if baba < 1e-12 {
		// Zero-height capsule: a plain sphere at pa.
		return raySphere(ro, rd, pa, r)
	}

	bard := ba.Dot(rd)
	baoa := ba.Dot(oa)
	rdoa := rd.Dot(oa)
	oaoa := oa.Dot(oa)

	a := baba - bard*bard
	if math.Abs(a) < 1e-12 {
		// Ray parallel to the capsule axis: the body-cylinder equation
		// degenerates. Only the end caps can be hit.
		tPA, okPA := raySphere(ro, rd, pa, r)
		tPB, okPB := raySphere(ro, rd, pb, r)
		switch {
		case okPA && okPB:
			if tPA < tPB {
				return tPA, true
			}
			return tPB, true
		case okPA:
			return tPA, true
		case okPB:
			return tPB, true
		default:
			return 0, false
		}
	}

	b := baba*rdoa - baoa*bard
	c := baba*oaoa - baoa*baoa - r*r*baba
	disc := b*b - a*c
	if disc < 0 {
		return 0, false
	}
	tt := (-b - math.Sqrt(disc)) / a
	y := baoa + tt*bard
	if y > 0 && y < baba {
		return tt, true // body cylinder
	}
	if y <= 0 {
		return raySphere(ro, rd, pa, r)
	}
	return raySphere(ro, rd, pb, r)
}

// raySphere returns the near intersection t of ray (ro + t*rd, rd unit)
// with the sphere of radius r centred at c.
func raySphere(ro, rd, c Vec, r float64) (t float64, hit bool) {
	oc := ro.Sub(c)
	b := rd.Dot(oc)
	cc := oc.Dot(oc) - r*r
	disc := b*b - cc
	if disc < 0 {
		return 0, false
	}
	return -b - math.Sqrt(disc), true
}
