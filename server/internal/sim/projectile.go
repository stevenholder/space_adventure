// NPC ranged-attack projectile (docs/GDD.md "Phase 3 — NPC combat at an
// encampment" -> NPC archetype table, `projectile_speed`). A projectile is
// just another Ent (Kind EntityTypeProjectile) whose Data is *ProjectileState
// and whose Pos/Vel already carry its position and direction of travel —
// this file only adds the per-tick behaviour: move, collide, expire.
package sim

import (
	"encoding/binary"
	"math"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

// ProjectileState rides in Ent.Data.
type ProjectileState struct {
	Owner  uint32 // never damaged by its own shot
	Damage int
	// Phase 30: the round's damage type and pen ("" reads as energy pen 2).
	Type      string
	Pen       float64
	Speed     float64
	LifeTicks int // remaining
	// Thrown charges (GDD "Throwables"): Falls bends the path under
	// Gravity, and a non-empty Burst (the thrown item id) makes ANY stop --
	// a body, a wall, the ground, running out of life -- a burst through
	// ctx.Burst at that point instead of a direct hit.
	Falls bool
	Burst string
}

func init() {
	RegisterStep(EntityKind(protocol.EntityTypeProjectile), StepProjectile)
}

// Body is a projectile target that lives outside World: a connected
// player. A strike calls StepCtx.HitBody instead of touching health here.
type Body struct {
	ID     uint32
	Feet   Vec
	Height float64
	Radius float64
	// Headshots (Phase 31): a hitscan shot's head multiplier applies (the
	// player def's headshots).
	Headshots bool
}

// HitboxMost is how far the hull of anything reaches from its place at most, in
// metres: a round asks no more about who is farther off than that.
const HitboxMost = 10

// LifeTicksForRange derives LifeTicks from a weapon's max_range and
// projectile_speed, in whole ticks (GDD "LifeTicks is derived from
// range/speed in TICKS, not accumulated seconds" — summing dt instead
// would land a hair short/long and need an epsilon to paper over it).
func LifeTicksForRange(rangeM, speed float64) int {
	if speed <= 0 {
		return 0
	}
	return int(math.Ceil(rangeM / speed * TickHz))
}

// StepProjectile advances one projectile by dt (docs/GDD.md, weapon
// `projectile_speed`):
//
//  1. Move Speed*dt along Vel's direction, in a straight line — no gravity.
//  2. Test the SWEPT SEGMENT from the previous to the new position against
//     every damageable, alive entity's capsule except Owner and itself, and
//     every player Body (ctx.Bodies); the nearest hit along the segment
//     wins. A Body hit goes to ctx.HitBody rather than damaging here. A point test at the new position
//     alone would miss a body the projectile passed through mid-tick.
//  3. Stop on the terrain (|newPos| below the sampled radius) or a static
//     collider, whichever the tick's endpoint lands past.
//  4. On a hit: apply damage, emit EventHit, remove itself.
//  5. Otherwise, if LifeTicks has just reached 0: remove itself silently.
//  6. Otherwise: commit the new position.
func StepProjectile(e *Ent, dt float64, ctx StepCtx) {
	state, ok := e.Data.(*ProjectileState)
	if !ok || state == nil {
		return
	}

	prev := Vec(e.Pos)
	vel := Vec(e.Vel)
	if state.Falls {
		vel = vel.Sub(terrain.Normalize(prev).Scale(Gravity * dt))
	}
	dir := terrain.Normalize(vel)
	segLen := state.Speed * dt
	if state.Falls {
		segLen = vel.Len() * dt
	}
	next := prev.Add(dir.Scale(segLen))
	if ctx.Along != nil {
		ctx.Colliders = ctx.Along(prev, next)
	}
	if state.Burst != "" {
		stepBurst(e, state, prev, dir, segLen, next, vel, ctx)
		return
	}

	// Step 1 — the wall between here and there. Step 3 used to test only
	// the END point, and a gunner's round covers more than a wall's
	// thickness per tick, so shots tunnelled through the kit walls and hit
	// whoever stood behind them. The swept test gives the distance, so a
	// capsule beyond the wall is not a hit.
	wallT, wallHit := SegmentColliderHit([3]float64(prev), [3]float64(dir), segLen, ctx.Colliders)

	// Step 2 — swept segment vs. damageable capsules (except Owner/self).
	if ctx.World != nil && ctx.DefOf != nil && dir != (Vec{}) {
		bestT := math.Inf(1)
		if wallHit {
			bestT = wallT
		}
		var bestID uint32
		found := false
		for _, victim := range ctx.World.list {
			id, reach := victim.ID, segLen+HitboxMost
			if d := Vec(victim.Pos).Sub(prev); d.Dot(d) > reach*reach || id == e.ID || id == state.Owner {
				continue
			}
			if victim.Health <= 0 || victim.Flags&protocol.FlagDead != 0 {
				continue
			}
			def := ctx.DefOf(victim)
			if !def.Damageable || ctx.Spares != nil && ctx.Spares(state.Owner, victim) {
				continue
			}
			feet := Vec(victim.Pos)
			up := terrain.Normalize(feet)
			head := feet.Add(up.Scale(def.Hitbox.Height))
			t, hit := rayCapsule(prev, dir, feet, head, def.Hitbox.Radius)
			if !hit || t < 0 || t > segLen || t >= bestT {
				continue
			}
			bestT, bestID, found = t, id, true
		}
		// The players: not World ents, so the server hands them in as
		// Bodies and owns the damage (armor, invulnerability, the death
		// timer all live behind its damagePlayer). Nearest along the
		// segment still wins, against walls and world ents alike.
		hitBody := false
		var hitB Body
		for _, b := range ctx.Bodies {
			if b.ID == state.Owner {
				continue
			}
			head := b.Feet.Add(terrain.Normalize(b.Feet).Scale(b.Height))
			t, hit := rayCapsule(prev, dir, b.Feet, head, b.Radius)
			if !hit || t < 0 || t > segLen || t >= bestT {
				continue
			}
			bestT, bestID, found, hitBody, hitB = t, b.ID, true, true, b
		}
		strike := state.strike()
		if hitBody {
			if ctx.HitBody != nil {
				up := terrain.Normalize(hitB.Feet)
				z := ZoneOf(prev.Add(dir.Scale(bestT)), hitB.Feet, up, hitB.Height, hitB.Radius, dir)
				ctx.HitBody(bestID, state.Owner, strike, z)
			}
			ctx.World.Remove(e.ID)
			return
		}
		if found {
			victim := ctx.World.Ents[bestID]
			before := victim.Health
			point := prev.Add(dir.Scale(bestT))
			def := ctx.DefOf(victim)
			vf := Vec(victim.Pos)
			z := ZoneOf(point, vf, terrain.Normalize(vf), def.Hitbox.Height, def.Hitbox.Radius, dir)
			var pr *Protection
			if ctx.Protect != nil {
				pr = ctx.Protect(bestID)
			}
			st := Resolve(strike, z, pr)
			dmg, flags := st.Damage, HitFlags(false, st)
			victim.Health -= dmg
			if victim.Health < 0 {
				victim.Health = 0
			}
			if ctx.Events != nil {
				// PROTOCOL.md gives `hit` a 20-byte body. This emitted the
				// header alone, which reads as a truncated frame to anything
				// that parses the documented layout. It went unnoticed because
				// the branch needs a projectile to strike a damageable WORLD
				// entity, and until camp NPCs became damageable the only one
				// was a range dummy no gunner can reach.
				data := make([]byte, 0, 21)
				data = binary.LittleEndian.AppendUint32(data, state.Owner)
				for i := 0; i < 3; i++ {
					data = binary.LittleEndian.AppendUint32(data, math.Float32bits(float32(point[i])))
				}
				data = binary.LittleEndian.AppendUint16(data, uint16(before-victim.Health))
				data = binary.LittleEndian.AppendUint16(data, uint16(victim.Health))
				data = append(data, flags)
				*ctx.Events = append(*ctx.Events, protocol.Event{
					EntityID: bestID,
					EventID:  protocol.EventHit,
					Data:     data,
				})
			}
			ctx.World.Remove(e.ID)
			return
		}
	}
	if wallHit {
		if ctx.World != nil {
			ctx.World.Remove(e.ID)
		}
		return
	}

	// Step 3 — stop on the terrain or a static collider at the new position.
	if ctx.Terrain != nil {
		up := terrain.Normalize(next)
		if next.Len() < ctx.Terrain.SampleRadius(up) {
			if ctx.World != nil {
				ctx.World.Remove(e.ID)
			}
			return
		}
	}
	if len(ctx.Colliders) > 0 {
		up := terrain.Normalize(next)
		for i := range ctx.Colliders {
			if hit, _, _ := nearest(next, 0, ctx.Colliders[i], up); hit {
				if ctx.World != nil {
					ctx.World.Remove(e.ID)
				}
				return
			}
		}
	}

	// Step 5 — expiry.
	state.LifeTicks--
	if state.LifeTicks <= 0 {
		if ctx.World != nil {
			ctx.World.Remove(e.ID)
		}
		return
	}

	// Step 6 — commit.
	e.Pos = [3]float64(next)
	e.Vel = [3]float64(dir.Scale(state.Speed))
}

// stepBurst is StepProjectile for a thrown charge: the same swept tests
// (walls, world capsules, player bodies), the ground and expiry, but every
// stop ends in ctx.Burst at the stopping point.
func stepBurst(e *Ent, state *ProjectileState, prev, dir Vec, segLen float64, next, vel Vec, ctx StepCtx) {
	stopT := math.Inf(1)
	if t, hit := SegmentColliderHit([3]float64(prev), [3]float64(dir), segLen, ctx.Colliders); hit {
		stopT = t
	}
	if ctx.World != nil && ctx.DefOf != nil {
		for _, id := range ctx.World.order {
			if id == e.ID || id == state.Owner {
				continue
			}
			v := ctx.World.Ents[id]
			if v == nil || v.Health <= 0 || v.Flags&protocol.FlagDead != 0 {
				continue
			}
			def := ctx.DefOf(v)
			if !def.Damageable {
				continue
			}
			feet := Vec(v.Pos)
			t, hit := rayCapsule(prev, dir, feet, feet.Add(terrain.Normalize(feet).Scale(def.Hitbox.Height)), def.Hitbox.Radius)
			if hit && t >= 0 && t <= segLen && t < stopT {
				stopT = t
			}
		}
	}
	for _, b := range ctx.Bodies {
		if b.ID == state.Owner {
			continue
		}
		t, hit := rayCapsule(prev, dir, b.Feet, b.Feet.Add(terrain.Normalize(b.Feet).Scale(b.Height)), b.Radius)
		if hit && t >= 0 && t <= segLen && t < stopT {
			stopT = t
		}
	}
	at, stop := next, false
	if !math.IsInf(stopT, 1) {
		at, stop = prev.Add(dir.Scale(stopT)), true
	} else if ctx.Terrain != nil {
		up := terrain.Normalize(next)
		if r := ctx.Terrain.SampleRadius(up); next.Len() < r {
			at, stop = up.Scale(r), true // on the surface, not under it
		}
	}
	state.LifeTicks--
	if stop || state.LifeTicks <= 0 {
		if ctx.Burst != nil {
			ctx.Burst(at, state.Owner, state.Burst)
		}
		if ctx.World != nil {
			ctx.World.Remove(e.ID)
		}
		return
	}
	e.Pos = [3]float64(next)
	e.Vel = [3]float64(vel)
}

// strike is the round as armor sees it.
func (st *ProjectileState) strike() Strike {
	s := Strike{Damage: st.Damage, Type: st.Type, Pen: st.Pen}
	if s.Type == "" {
		s.Type = "energy"
	}
	if s.Pen <= 0 {
		s.Pen = 2
	}
	return s
}
