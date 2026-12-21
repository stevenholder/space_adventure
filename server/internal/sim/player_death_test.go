package sim

import "testing"

// step calls StepVitals n times with the fixed sim tick, returning whether
// any of those calls reported a respawn.
func step(v *Vitals, n int) (respawned bool) {
	for i := 0; i < n; i++ {
		if r, _ := StepVitals(v, DT); r {
			respawned = true
		}
	}
	return respawned
}

func TestDamageKills(t *testing.T) {
	v := &Vitals{Health: PlayerMaxHealth}
	applied, out := Hurt(v, 100, true, false) // a headshot kill: no soft death
	if applied != 100 {
		t.Fatalf("applied = %d, want 100", applied)
	}
	if out != OutDied {
		t.Fatalf("out = %v, want OutDied", out)
	}
	if v.Health != 0 {
		t.Fatalf("Health = %d, want 0", v.Health)
	}
	if v.DeadTicks != RespawnDelayTicks {
		t.Fatalf("DeadTicks = %d, want %d", v.DeadTicks, RespawnDelayTicks)
	}
}

func TestRespawnAtExactlyRespawnDelayTicks(t *testing.T) {
	v := &Vitals{Health: PlayerMaxHealth}
	Hurt(v, PlayerMaxHealth, true, false)

	if step(v, RespawnDelayTicks-1) {
		t.Fatalf("respawned before %d ticks elapsed", RespawnDelayTicks)
	}
	if v.DeadTicks != 1 {
		t.Fatalf("DeadTicks = %d, want 1 with one tick left", v.DeadTicks)
	}

	if !step(v, 1) {
		t.Fatalf("did not respawn on tick %d", RespawnDelayTicks)
	}
	if v.Health != PlayerMaxHealth {
		t.Fatalf("Health = %d, want %d on respawn", v.Health, PlayerMaxHealth)
	}
	if v.DeadTicks != 0 {
		t.Fatalf("DeadTicks = %d, want 0 on respawn", v.DeadTicks)
	}
	if v.InvulnTicks != RespawnInvulnTicks {
		t.Fatalf("InvulnTicks = %d, want %d on respawn", v.InvulnTicks, RespawnInvulnTicks)
	}
}

func TestDamageDuringInvulnerabilityIsZero(t *testing.T) {
	v := &Vitals{Health: PlayerMaxHealth}
	Hurt(v, PlayerMaxHealth, true, false)
	step(v, RespawnDelayTicks) // respawn, grants InvulnTicks

	if v.InvulnTicks == 0 {
		t.Fatalf("expected invulnerability right after respawn")
	}
	applied, out := Hurt(v, 50, false, false)
	if applied != 0 || out != OutNone {
		t.Fatalf("Hurt during invuln = (%d, %v), want (0, OutNone)", applied, out)
	}
	if v.Health != PlayerMaxHealth {
		t.Fatalf("Health = %d, want unchanged %d", v.Health, PlayerMaxHealth)
	}

	// A blocked hit must not restart the regen delay: SinceDamageTick is
	// exactly what respawn left it at (0), untouched by the blocked hit.
	if v.SinceDamageTick != 0 {
		t.Fatalf("SinceDamageTick = %d, want 0 (unaffected by the blocked hit)", v.SinceDamageTick)
	}
}

func TestRegenStartsAfterDelayAndCaps(t *testing.T) {
	v := &Vitals{Health: PlayerMaxHealth}
	Hurt(v, 40, false, false) // Health = 60

	// Through the full delay, no regen yet.
	step(v, HealthRegenDelayTicks)
	if v.Health != 60 {
		t.Fatalf("Health = %d during regen delay, want 60 (no regen yet)", v.Health)
	}

	// One full second (20 ticks) past the delay: exactly regen_rate hp.
	step(v, TickHz)
	if v.Health != 60+HealthRegenRate {
		t.Fatalf("Health = %d after 1s of regen, want %d", v.Health, 60+HealthRegenRate)
	}

	// Run well past full: must cap at PlayerMaxHealth, never overshoot.
	step(v, 10*TickHz)
	if v.Health != PlayerMaxHealth {
		t.Fatalf("Health = %d, want capped at %d", v.Health, PlayerMaxHealth)
	}
}

func TestDamageDuringRegenStopsAndRestartsDelay(t *testing.T) {
	v := &Vitals{Health: PlayerMaxHealth}
	Hurt(v, 40, false, false) // Health = 60
	step(v, HealthRegenDelayTicks+TickHz)
	if v.Health != 60+HealthRegenRate {
		t.Fatalf("Health = %d, want %d before interrupting hit", v.Health, 60+HealthRegenRate)
	}
	healthBeforeHit := v.Health

	Hurt(v, 10, false, false)
	if v.Health != healthBeforeHit-10 {
		t.Fatalf("Health = %d after hit, want %d", v.Health, healthBeforeHit-10)
	}

	// Regen must not resume until health_regen_delay elapses again.
	step(v, HealthRegenDelayTicks)
	if v.Health != healthBeforeHit-10 {
		t.Fatalf("Health = %d, regen resumed before the delay restarted", v.Health)
	}
	step(v, TickHz)
	if v.Health != healthBeforeHit-10+HealthRegenRate {
		t.Fatalf("Health = %d, want regen resumed exactly after the restarted delay", v.Health)
	}
}

func TestDamagingDeadPlayerIsInert(t *testing.T) {
	v := &Vitals{Health: PlayerMaxHealth}
	Hurt(v, PlayerMaxHealth, true, false)
	deadTicksBefore := v.DeadTicks

	applied, out := Hurt(v, 30, false, false)
	if applied != 0 || out != OutNone {
		t.Fatalf("Hurt on dead player = (%d, %v), want (0, OutNone)", applied, out)
	}
	if v.Health != 0 {
		t.Fatalf("Health = %d, want 0", v.Health)
	}
	if v.DeadTicks != deadTicksBefore {
		t.Fatalf("DeadTicks = %d, want unchanged %d (not re-killed)", v.DeadTicks, deadTicksBefore)
	}
}

// Phase 31 soft death.

func TestDownedNotDead(t *testing.T) {
	v := &Vitals{Health: PlayerMaxHealth}
	applied, out := Hurt(v, 100, false, false)
	if applied != 100 || out != OutDowned || !v.Downed() || v.Dead() {
		t.Fatalf("Hurt(100) = (%d, %v) downed=%v dead=%v, want (100, OutDowned) downed", applied, out, v.Downed(), v.Dead())
	}
	if v.BleedTicks != BleedFullTicks || v.BleedMax != BleedFullTicks {
		t.Fatalf("bleed %d/%d, want the full %d at zero overkill", v.BleedTicks, v.BleedMax, BleedFullTicks)
	}
}

func TestBleedFormula(t *testing.T) {
	for _, c := range []struct{ overkill, want int }{
		{0, 1200}, {20, 960}, {50, 600}, {75, 300}, {80, 300}, {500, 300}, {-5, 1200},
	} {
		if got := BleedFor(c.overkill, 100); got != c.want {
			t.Errorf("BleedFor(%d) = %d ticks, want %d (60 s × clamp(1 − overkill/100, 0.25, 1))", c.overkill, got, c.want)
		}
	}
	v := &Vitals{Health: 30}
	Hurt(v, 80, false, false) // overkill 50
	if v.BleedTicks != 600 {
		t.Fatalf("30 hp body hit for 80: bleed %d, want 600 (30 s)", v.BleedTicks)
	}
}

func TestInstantDeathCases(t *testing.T) {
	v := &Vitals{Health: 40}
	if _, out := Hurt(v, 50, true, false); out != OutDied {
		t.Fatalf("headshot kill: %v, want OutDied", out)
	}
	v = &Vitals{Health: 40}
	if _, out := Hurt(v, 141, false, true); out != OutDied {
		t.Fatalf("blast overkill 101 > 100: %v, want OutDied", out)
	}
	v = &Vitals{Health: 40}
	if _, out := Hurt(v, 140, false, true); out != OutDowned {
		t.Fatalf("blast overkill exactly 100: %v, want OutDowned", out)
	}
	if _, out := Hurt(&Vitals{Health: 100}, 20, true, false); out != OutHurt {
		t.Fatalf("a headshot that does not kill: %v, want OutHurt", out)
	}
}

func TestBleedOutAndDamageWhileDowned(t *testing.T) {
	v := &Vitals{Health: 10}
	Hurt(v, 10, false, false)
	if _, out := Hurt(v, 10, false, false); out != OutBled || v.BleedTicks != BleedFullTicks-120 {
		t.Fatalf("10 damage while downed: %v, bleed %d, want OutBled and 6 s (120 ticks) shorter", out, v.BleedTicks)
	}
	if v.Health != 0 {
		t.Fatalf("downed health %d, want 0", v.Health)
	}
	var bled bool
	n := 0
	for !bled && n < 5000 {
		_, bled = StepVitals(v, DT)
		n++
	}
	if !bled || n != BleedFullTicks-120 || !v.Dead() || v.DeadTicks != RespawnDelayTicks {
		t.Fatalf("bled out after %d ticks (dead=%v), want exactly %d then the respawn timer", n, v.Dead(), BleedFullTicks-120)
	}
	// A headshot on a downed body finishes it.
	v = &Vitals{Health: 10}
	Hurt(v, 10, false, false)
	if _, out := Hurt(v, 5, true, false); out != OutDied {
		t.Fatalf("headshot on downed: %v, want OutDied", out)
	}
	// No regen while downed.
	v = &Vitals{Health: 10}
	Hurt(v, 10, false, false)
	step(v, HealthRegenDelayTicks+TickHz)
	if v.Health != 0 || !v.Downed() {
		t.Fatalf("health %d while downed, want 0 (no regen)", v.Health)
	}
}

func TestReviveAndKill(t *testing.T) {
	v := &Vitals{Health: 10}
	if Revive(v, 25) {
		t.Fatalf("revived a standing body")
	}
	Hurt(v, 10, false, false)
	if !Revive(v, 25) || v.Health != 25 || v.Downed() {
		t.Fatalf("revive 25 %%: health %d downed %v, want 25 standing", v.Health, v.Downed())
	}
	Hurt(v, 25, false, false)
	if !Kill(v) || !v.Dead() || v.Downed() {
		t.Fatalf("execute a downed body: dead %v downed %v", v.Dead(), v.Downed())
	}
	if Kill(v) {
		t.Fatalf("killed a dead body twice")
	}
	if Revive(v, 60) {
		t.Fatalf("revived a dead body")
	}
}
