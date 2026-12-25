package sim

import (
	"math"
	"math/rand"
	"testing"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/terrain"
)

func TestAimSpeedIgnoresSprint(t *testing.T) {
	for _, mask := range []uint16{ActionAim, ActionAim | ActionSprint} {
		f := flatField(terrain.HavenRadius)
		s := SpawnState(f)
		prev := s.Facing
		for i := 0; i < 30; i++ {
			prev = Step(&s, Input{MoveY: 1, Look: s.Facing, ActionMask: mask, SprintMult: 1.3}, prev, f, DT)
		}
		if d := s.Vel.Len() - WalkSpeed*AimMoveMult; d < -1e-3 || d > 1e-9 {
			t.Fatalf("mask %#x: aimed speed %f, want %f", mask, s.Vel.Len(), WalkSpeed*AimMoveMult)
		}
	}
}

func bloomWeapon() defs.Weapon {
	return defs.Weapon{FireInterval: 0.15, SpreadBase: 1.2, SpreadMax: 3.5, SpreadPerShot: 0.2, SpreadDecay: 6, SpreadAds: 0.2}
}

func TestBloomGrowsHeldAndDecaysAfterGrace(t *testing.T) {
	wp := bloomWeapon()
	var b Bloom
	tick := uint32(100)
	if c := b.Shot(wp, tick, 1); c != 1.2 {
		t.Fatalf("first shot cone %v, want spread_base 1.2", c)
	}
	// Held trigger at cadence (3 ticks = 0.15 s < 1.25·0.15): only grows.
	for i := 1; i <= 20; i++ {
		tick += 3
		c := b.Shot(wp, tick, 1)
		want := math.Min(1.2+0.2*float64(i), 3.5)
		if math.Abs(c-want) > 1e-9 {
			t.Fatalf("shot %d cone %v, want %v", i, c, want)
		}
	}
	// Capped at spread_max − spread_base.
	if math.Abs(b.Deg-2.3) > 1e-9 {
		t.Fatalf("bloom %v, want capped 2.3", b.Deg)
	}
	// A 1 s pause: grace is ceil(0.1875·20) = 4 ticks, decay 6 deg/s for 16
	// ticks = 4.8 deg > 2.3, so the cone is back at base.
	tick += 20
	if c := b.Shot(wp, tick, 1); math.Abs(c-1.2) > 1e-9 {
		t.Fatalf("after pause cone %v, want 1.2", c)
	}
	// Partial recovery: bloom 0.2 + 0.2 = 0.4, then a 5-tick gap is 1 tick
	// past the 4-tick grace = 0.3 deg of decay.
	b.Shot(wp, tick+3, 1)
	if math.Abs(b.Deg-0.4) > 1e-9 {
		t.Fatalf("bloom %v, want 0.4", b.Deg)
	}
	if c := b.Shot(wp, tick+3+5, 1); math.Abs(c-(1.2+0.4-0.3)) > 1e-9 {
		t.Fatalf("partial decay cone %v, want 1.3", c)
	}
	b.Reset()
	if b.Deg != 0 || b.LastTick != 0 {
		t.Fatalf("reset left %+v", b)
	}
}

func TestStanceMult(t *testing.T) {
	wp := bloomWeapon()
	cases := []struct {
		st   Stance
		want float64
	}{
		{Stance{}, 1},
		{Stance{Aiming: true}, 0.2},
		{Stance{Moving: true}, 1.5},
		{Stance{Airborne: true}, 2},
		{Stance{Moving: true, Airborne: true}, 2},
		{Stance{Aiming: true, Moving: true}, 0.3},
	}
	for _, c := range cases {
		if got := c.st.Mult(wp); math.Abs(got-c.want) > 1e-12 {
			t.Fatalf("%+v mult %v, want %v", c.st, got, c.want)
		}
	}
	st := StanceOf(false, State{Pos: Vec{0, 150, 0}, Vel: Vec{1.5, 9, 0}, Grounded: true})
	if !st.Moving || st.Airborne {
		t.Fatalf("1.5 m/s horizontal (radial ignored) = %+v", st)
	}
	st = StanceOf(false, State{Pos: Vec{0, 150, 0}, Vel: Vec{0.5, 9, 0}, Grounded: true})
	if st.Moving {
		t.Fatalf("0.5 m/s horizontal reads as moving")
	}
}

func TestHeadshot(t *testing.T) {
	const shooterID, tick = uint32(1), uint32(100)
	head := targetDef()
	head.Headshots = true
	wp := testWeapon()
	wp.HeadshotMult = 2

	// The shooter's eye is at y = 1.7; a target at z = 10 has head zone
	// y ∈ [1.5, 1.8 + r]. Aim level (y 1.7) is a head hit, aim at y ≈ 1.0
	// a body hit.
	shoot := func(dir [3]float64, enable bool, d defs.EntityDef) Hit {
		w := NewWorld()
		h := NewHistory(0)
		newShooter(w, h, shooterID, tick)
		addTarget(w, h, 2, tick, 0, 10)
		_, hit, ok := ResolveShot(w, h, Shot{Shooter: shooterID, Dir: dir, Tick: tick, Headshots: enable},
			wp, defOf(map[string]defs.EntityDef{"target": d}), rand.New(rand.NewSource(1)))
		if !ok {
			t.Fatalf("no hit for dir %v", dir)
		}
		return hit
	}
	if hit := shoot([3]float64{0, 0, 1}, true, head); !hit.Headshot || hit.Damage != 50 {
		t.Fatalf("head-height shot = %+v, want headshot 50", hit)
	}
	if hit := shoot([3]float64{0, -0.07, 1}, true, head); hit.Headshot || hit.Damage != 25 {
		t.Fatalf("body shot = %+v, want 25 no headshot", hit)
	}
	if hit := shoot([3]float64{0, 0, 1}, false, head); hit.Headshot || hit.Damage != 25 {
		t.Fatalf("headshots disabled (NPC fire) = %+v, want 25", hit)
	}
	if hit := shoot([3]float64{0, 0, 1}, true, targetDef()); hit.Headshot || hit.Damage != 25 {
		t.Fatalf("def without headshots = %+v, want 25", hit)
	}
	// Default multiplier when the weapon omits it.
	wp.HeadshotMult = 0
	if hit := shoot([3]float64{0, 0, 1}, true, head); hit.Damage != 50 {
		t.Fatalf("default headshot_mult damage %d, want 50", hit.Damage)
	}
}
