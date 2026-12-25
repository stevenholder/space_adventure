package sim

import (
	"math"
	"math/rand"
	"testing"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/terrain"
)

// runMoves steps a body n ticks and returns it.
func runMoves(s *State, f *terrain.Field, n int, in Input) {
	for i := 0; i < n; i++ {
		in.Look = s.Facing
		Step(s, in, s.Facing, f, DT)
	}
}

func TestCrouchSpeeds(t *testing.T) {
	for _, c := range []struct {
		mask uint16
		want float64
	}{{ActionCrouch, 2}, {ActionCrouch | ActionAim, 1.5}, {ActionCrouch | ActionSprint, 2}} {
		f := flatField(terrain.HavenRadius)
		s := SpawnState(f)
		runMoves(&s, f, 30, Input{MoveY: 1, ActionMask: c.mask, SprintMult: 1.3})
		if d := math.Abs(s.Vel.Len() - c.want); d > 1e-3 || s.Move != MoveCrouch {
			t.Errorf("mask %#x: %.3f m/s, move %d; want %.1f, crouched", c.mask, s.Vel.Len(), s.Move, c.want)
		}
	}
}

// A slide needs a sprint at speed, runs slide_ticks, then waits.
func TestSlide(t *testing.T) {
	f := flatField(terrain.HavenRadius)
	s := SpawnState(f)
	runMoves(&s, f, 1, Input{MoveY: 1, ActionMask: ActionSprint | ActionCrouch})
	if s.Move != MoveCrouch {
		t.Fatalf("from a stand: move %d, want a crouch", s.Move)
	}
	runMoves(&s, f, 30, Input{MoveY: 1, ActionMask: ActionSprint})
	n := 0
	for ; n < 40; n++ {
		runMoves(&s, f, 1, Input{MoveX: 1, ActionMask: ActionSprint | ActionCrouch})
		if s.Move != MoveSlide {
			break
		}
	}
	if n != SlideTicks || s.Move != MoveCrouch || s.MoveWait == 0 {
		t.Fatalf("slid %d ticks, then move %d, wait %d", n, s.Move, s.MoveWait)
	}
}

// A roll goes the way the keys say, no shorter for a held key, and one press
// is one roll: the next cannot begin before move_wait.
func TestRoll(t *testing.T) {
	f := flatField(terrain.HavenRadius)
	s := SpawnState(f)
	from, to := s.Pos, s.Pos
	rolled := 0
	for i := 0; i < RollTicks+MoveWaitTicks; i++ {
		runMoves(&s, f, 1, Input{MoveY: 1, ActionMask: ActionRoll})
		if s.Move == MoveRoll {
			rolled++
			to = s.Pos
		}
	}
	if d := to.Sub(from).Len(); math.Abs(d-RollTicks*RollSpeed*DT) > 0.01 {
		t.Errorf("rolled %.2f m", d)
	}
	if rolled != RollTicks {
		t.Errorf("%d ticks of rolling in roll_ticks + move_wait, want %d", rolled, RollTicks)
	}
	runMoves(&s, f, 2, Input{ActionMask: ActionRoll})
	if s.Move != MoveRoll {
		t.Error("no roll after the wait")
	}
	for _, load := range []uint8{LoadOver, LoadPinned, LoadDowned} {
		b := SpawnState(f)
		runMoves(&b, f, 1, Input{MoveY: 1, ActionMask: ActionRoll, Load: load})
		if b.Move != MoveNone {
			t.Errorf("load %d rolls", load)
		}
	}
	runMoves(&s, f, 1, Input{Load: LoadDowned})
	if s.Move != MoveNone || s.MoveTicks != 0 {
		t.Error("going down does not end a roll")
	}
}

// A shot meets the body as it was at the rewound tick, and leaves from the
// shooter's own eye.
func TestShotMeetsTheRecordedShape(t *testing.T) {
	stand := State{}
	crouched := State{Move: MoveCrouch}
	w := NewWorld()
	h := NewHistory(0)
	up := [3]float64{0, 1, 0}
	h.RecordBody(100, 1, [3]float64{}, up, 1.8, stand.EyeHeight())
	h.RecordBody(101, 1, [3]float64{}, up, crouched.HitHeight(1.8), crouched.EyeHeight())
	h.RecordBody(100, 2, [3]float64{0, 0, 10}, up, 1.8, stand.EyeHeight())
	h.RecordBody(101, 2, [3]float64{0, 0, 10}, up, crouched.HitHeight(1.8), crouched.EyeHeight())
	body := []Body{{ID: 2, Feet: Vec{0, 0, 10}, Height: 1.8, Radius: 0.35}}
	shoot := func(tick uint32) (Ray, bool) {
		ray, _, hit := ResolveShot(w, h, Shot{Shooter: 1, Dir: [3]float64{0, 0, 1}, Tick: tick, Bodies: body},
			testWeapon(), defOf(nil), rand.New(rand.NewSource(1)))
		return ray, hit
	}
	if ray, hit := shoot(100); !hit || math.Abs(ray.Origin[1]-1.7) > 1e-9 {
		t.Errorf("standing: hit %v from %.2f m", hit, ray.Origin[1])
	}
	if ray, hit := shoot(101); !hit || math.Abs(ray.Origin[1]-1.1) > 1e-9 {
		t.Errorf("both crouched: hit %v from %.2f m", hit, ray.Origin[1])
	}
	h.RecordBody(101, 1, [3]float64{}, up, 1.8, stand.EyeHeight())
	if _, hit := shoot(101); hit {
		t.Error("a level shot from a standing eye hits a crouched body")
	}
}

func TestCrouchedCone(t *testing.T) {
	wp := defs.Weapon{SpreadBase: 1}
	base := Stance{}.Mult(wp)
	for _, c := range []struct {
		name string
		st   Stance
		want float64
	}{
		{"still", Stance{Crouched: true}, base * StanceCrouched},
		{"moving", Stance{Crouched: true, Moving: true}, Stance{Moving: true}.Mult(wp)},
		{"in the air", Stance{Crouched: true, Airborne: true}, Stance{Airborne: true}.Mult(wp)},
	} {
		if got := c.st.Mult(wp); math.Abs(got-c.want) > 1e-12 {
			t.Errorf("%s: %g, want %g", c.name, got, c.want)
		}
	}
}
