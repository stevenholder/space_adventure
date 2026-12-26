package sim

import (
	"math"
	"math/rand"
	"testing"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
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

// crateAhead is a box this high whose near face is 0.4 m in front of s.
func crateAhead(s *State, high float64) []protocol.Collider {
	up := terrain.Normalize(s.Pos)
	at := s.Pos.Add(s.Facing.Scale(1.4)).Add(up.Scale(high / 2))
	q := quatFromBasis(cross(up, s.Facing), up, s.Facing)
	return []protocol.Collider{{Kind: protocol.ColliderBox, Center: [3]float32{float32(at[0]), float32(at[1]), float32(at[2])},
		Half: [3]float32{1, float32(high / 2), 1}, Quat: [4]float32{float32(q[0]), float32(q[1]), float32(q[2]), float32(q[3])}}}
}

// A jump at a crate climbs it and the body stands on top; at a kerb or a wall
// it jumps; over weight it climbs. Pinned, downed, dragging or dragged it does
// not, and a climb that has begun ends.
func TestClimb(t *testing.T) {
	f := flatField(terrain.HavenRadius)
	for _, c := range []struct {
		high float64
		load uint8
		want bool
	}{{0.45, LoadFree, false}, {0.55, LoadFree, true}, {1.25, LoadFree, true}, {1.35, LoadFree, false}, {1, LoadOver, true}, {1, LoadPinned, false},
		{1, LoadDowned, false}, {1, LoadDrag, false}, {1, LoadHeld, false}} {
		s := SpawnState(f)
		ground := s.Pos.Len()
		cs := crateAhead(&s, c.high)
		runMoves(&s, f, 1, Input{ActionMask: ActionJump, Load: c.load, Colliders: cs})
		if (s.Move == MoveClimb) != c.want {
			t.Errorf("%.2f m high, load %d: move %d, want a climb: %v", c.high, c.load, s.Move, c.want)
			continue
		}
		if !c.want {
			continue
		}
		if !s.HandsBusy() || s.HitHeight(1.8) != 1.8 {
			t.Errorf("climbing: hands busy %v, %.1f m high", s.HandsBusy(), s.HitHeight(1.8))
		}
		for _, load := range []uint8{LoadPinned, LoadDowned, LoadDrag, LoadHeld} {
			b := s
			runMoves(&b, f, 3, Input{Load: c.load, Colliders: cs})
			runMoves(&b, f, 1, Input{Load: load, ActionMask: ActionJump, Colliders: cs})
			if b.Move != MoveNone {
				t.Errorf("load %d goes on with move %d", load, b.Move)
			}
		}
		runMoves(&s, f, ClimbTicks+20, Input{Load: c.load, Colliders: cs})
		if d := s.Pos.Len() - ground - c.high; math.Abs(d) > 0.01 || !s.Grounded || s.Move != MoveNone || s.MoveWait != 0 {
			t.Errorf("%.2f m high: ends %.3f m off its top, grounded %v, move %d, wait %d", c.high, d, s.Grounded, s.Move, s.MoveWait)
		}
	}
}

// The top of a block 16 m tall carries wherever on the planet it stands, and so does the crack
// that rounding to float32 leaves between two of them.
func TestTallBlocksCarryFeet(t *testing.T) {
	f, rng, missed := flatField(5000), rand.New(rand.NewSource(1)), 0
	for range 2000 {
		up := terrain.Normalize(Vec{rng.NormFloat64(), rng.NormFloat64(), rng.NormFloat64()})
		ahead := terrain.Normalize(tangential(Vec{rng.NormFloat64(), rng.NormFloat64(), rng.NormFloat64()}, up))
		right := terrain.Cross(up, ahead)
		q, foot := quatFromBasis(right, up, ahead), up.Scale(5010)
		var cs []protocol.Collider
		for _, z := range []float64{-3, 3} {
			m := foot.Sub(up.Scale(8)).Add(ahead.Scale(z))
			cs = append(cs, protocol.Collider{Kind: protocol.ColliderBox, Center: [3]float32{float32(m[0]), float32(m[1]), float32(m[2])},
				Half: [3]float32{2, 8, 3}, Quat: [4]float32{float32(q[0]), float32(q[1]), float32(q[2]), float32(q[3])}})
		}
		for _, z := range []float64{0, 1} { // on the joint, and on a block
			s := State{Pos: foot.Add(ahead.Scale(z)), Grounded: true, Facing: ahead}
			for range 4 {
				Step(&s, Input{Look: ahead, Colliders: cs}, ahead, f, DT)
			}
			if s.Pos.Len() < 5010-.01 {
				missed++
			}
		}
	}
	if missed > 0 {
		t.Errorf("the feet went through %d of 4000 tops", missed)
	}
}
