// Player damage, death, respawn, invulnerability and out-of-combat
// regeneration (docs/GDD.md "Phase 3 — NPC combat at an encampment" ->
// "Player death and respawn"). This file owns the Vitals state machine only
// — it never touches Ent.Pos/Vel/Flags. The caller (whatever steps the
// player entity) reads the return values and moves the body / sets
// protocol.FlagDead / zeroes velocity itself.
package sim

import "math"

const (
	// PlayerMaxHealth is player_max_health from the GDD table.
	PlayerMaxHealth = 100

	// RespawnDelaySecs is respawn_delay: how long a dead player's body stays
	// down before respawn.
	RespawnDelaySecs = 5.0
	// RespawnDelayTicks is that duration in whole ticks. The countdown is
	// integer, not accumulated float seconds: the tick is fixed at 20 Hz, so
	// 5.0 s is exactly 100 ticks, and summing dt instead lands a hair off and
	// needs an epsilon to compare against 5.0. The sim feeds replay and the
	// Go/TS conformance diff, so an integer tick count — exact on both ends
	// by construction — is the only shape that belongs here.
	RespawnDelayTicks = int(RespawnDelaySecs * TickHz)

	// RespawnInvulnSecs is respawn_invuln: immunity granted on respawn.
	RespawnInvulnSecs = 3.0
	// RespawnInvulnTicks is that duration in whole ticks (60 at 20 Hz).
	RespawnInvulnTicks = int(RespawnInvulnSecs * TickHz)

	// HealthRegenDelaySecs is health_regen_delay: how long out of combat
	// before regeneration starts.
	HealthRegenDelaySecs = 8.0
	// HealthRegenDelayTicks is that duration in whole ticks (160 at 20 Hz).
	HealthRegenDelayTicks = int(HealthRegenDelaySecs * TickHz)

	// HealthRegenRate is health_regen_rate in hp/s.
	HealthRegenRate = 8
)

// Phase 31 soft death (docs/GDD.md "Soft death"): health 0 is DOWNED,
// not dead. A downed body crawls and bleeds; a revive stands it up, the
// bleed running out (or an execute, or giving up) kills it.
const (
	// BleedSecs is the bleed bar's full length at zero overkill.
	BleedSecs = 60.0
	// BleedTicks is that in whole ticks (1200 at 20 Hz).
	BleedFullTicks = int(BleedSecs * TickHz)
	// BleedMinFrac is the shortest bleed, as a fraction of BleedSecs.
	BleedMinFrac = 0.25
	// NPCBleedSecs is a humanoid NPC's bleed (Phase 31: short, it lies still).
	NPCBleedSecs = 8.0
)

// Outcome is what one hit did to a body.
type Outcome uint8

const (
	OutNone   Outcome = iota // nothing applied (invulnerable, dead, zero)
	OutHurt                  // health went down, still standing
	OutDowned                // health reached 0: downed, bleeding
	OutBled                  // already downed: the bleed got shorter
	OutDied                  // dead (an instant kill, or the bleed ran out)
)

// Vitals is a player's health state, carried alongside their entity.
type Vitals struct {
	Health          int
	DeadTicks       int // ticks until respawn; 0 when alive
	InvulnTicks     int // ticks of post-respawn immunity remaining
	SinceDamageTick int // ticks since damage was last TAKEN
	// BleedTicks > 0 is downed (Phase 31): ticks left on the bleed bar.
	// BleedMax is the bar's length when it started, for the fraction.
	BleedTicks int
	BleedMax   int
}

// Downed reports whether v is down and bleeding.
func (v Vitals) Downed() bool { return v.BleedTicks > 0 }

// Dead reports whether v is dead (waiting to respawn).
func (v Vitals) Dead() bool { return v.DeadTicks > 0 }

// BleedFor is the bleed bar for a downing hit with overkill points past 0:
// BleedSecs × clamp(1 − overkill/max, BleedMinFrac, 1), in whole ticks.
func BleedFor(overkill, max int) int {
	f := 1 - float64(overkill)/float64(max)
	if f < BleedMinFrac {
		f = BleedMinFrac
	}
	if f > 1 {
		f = 1
	}
	return int(math.Round(BleedSecs * f * TickHz))
}

// InstantKill is the soft-death exception: a headshot that takes the last
// health, or a blast whose overkill is more than max health.
func InstantKill(head, blast bool, overkill, max int) bool {
	return head || (blast && overkill > max)
}

// Hurt applies amount to a player, honouring invulnerability (Phase 31).
// A standing body at 0 goes DOWN with BleedFor(overkill) — unless the hit
// was an InstantKill, then it is dead at once. A downed body loses
// amount × BleedFullTicks / PlayerMaxHealth ticks of bleed (0.6 s per hp);
// an instant kind of hit, or the bleed reaching 0, kills it. applied is
// the health taken (standing) or the hit's full amount (downed: the hit
// marker still shows what landed).
//
// Damage on a dead player, or during InvulnTicks, applies ZERO and leaves
// SinceDamageTick untouched — an invulnerable respawn that still restarts
// the regen clock accomplishes nothing.
func Hurt(v *Vitals, amount int, head, blast bool) (applied int, out Outcome) {
	if amount <= 0 || v.DeadTicks > 0 || v.InvulnTicks > 0 {
		return 0, OutNone
	}
	v.SinceDamageTick = 0
	if v.Downed() {
		if head || blast && amount > PlayerMaxHealth {
			v.die()
			return amount, OutDied
		}
		v.BleedTicks -= amount * BleedFullTicks / PlayerMaxHealth
		if v.BleedTicks <= 0 {
			v.die()
			return amount, OutDied
		}
		return amount, OutBled
	}
	if v.Health <= 0 {
		return 0, OutNone
	}
	applied = amount
	if applied > v.Health {
		applied = v.Health
	}
	v.Health -= applied
	if v.Health > 0 {
		return applied, OutHurt
	}
	overkill := amount - applied
	if InstantKill(head, blast, overkill, PlayerMaxHealth) {
		v.die()
		return applied, OutDied
	}
	v.BleedTicks = BleedFor(overkill, PlayerMaxHealth)
	v.BleedMax = v.BleedTicks
	return applied, OutDowned
}

// Kill is death now (an execute, giving up, a bleed-out): from standing or
// downed. False if v was already dead.
func Kill(v *Vitals) bool {
	if v.DeadTicks > 0 {
		return false
	}
	v.die()
	return true
}

func (v *Vitals) die() {
	v.Health = 0
	v.BleedTicks, v.BleedMax = 0, 0
	v.DeadTicks = RespawnDelayTicks
}

// Revive stands a downed body up at pct % of max health. False if it was
// not downed.
func Revive(v *Vitals, pct int) bool {
	if !v.Downed() {
		return false
	}
	v.BleedTicks, v.BleedMax = 0, 0
	v.Health = PlayerMaxHealth * pct / 100
	if v.Health < 1 {
		v.Health = 1
	}
	v.SinceDamageTick = 0
	return true
}

// StepVitals advances one player's vitals by a tick, handling the respawn
// timer, the Phase 31 bleed and out-of-combat regeneration. respawned is
// the tick they respawn (the caller moves them to the spawn point); bledOut
// is the tick a downed body's bleed ran out (it is dead now).
//
// Regeneration is derived from SinceDamageTick with integer floor-division,
// not from summing dt·rate onto Health: at 8 hp/s and 20 ticks/s a tick is
// worth 0.4 hp, and Health is an int, so the fractional part has to live
// somewhere durable across ticks. Deriving the cumulative amount from the
// tick count (floor(t·rate/TickHz)) and taking the difference from the
// previous tick gives exact, deterministic per-tick gains that sum to
// exactly rate·seconds over any span — the same on both the Go and TS
// conformance runs, with nothing to drift.
func StepVitals(v *Vitals, dt float64) (respawned, bledOut bool) {
	if v.Downed() {
		// Phase 31: the bleed runs; no regeneration while down.
		v.BleedTicks--
		if v.BleedTicks <= 0 {
			v.die()
			return false, true
		}
		return false, false
	}
	if v.DeadTicks > 0 {
		v.DeadTicks--
		if v.DeadTicks == 0 {
			v.Health = PlayerMaxHealth
			v.InvulnTicks = RespawnInvulnTicks
			v.SinceDamageTick = 0
			return true, false
		}
		return false, false
	}

	if v.InvulnTicks > 0 {
		v.InvulnTicks--
	}

	v.SinceDamageTick++

	if v.Health > 0 && v.Health < PlayerMaxHealth && v.SinceDamageTick > HealthRegenDelayTicks {
		t := v.SinceDamageTick - HealthRegenDelayTicks
		cur := t * HealthRegenRate / TickHz
		prev := (t - 1) * HealthRegenRate / TickHz
		if gain := cur - prev; gain > 0 {
			v.Health += gain
			if v.Health > PlayerMaxHealth {
				v.Health = PlayerMaxHealth
			}
		}
	}

	return false, false
}
