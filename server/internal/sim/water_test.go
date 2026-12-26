package sim

import (
	"math"
	"testing"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

const lakeR = 400.0

// lake is a planet whose ground over its north, x metres east of the pole, is
// height(x), with water at height 0 wherever that is under it.
func lake(height func(x float64) float64) *terrain.Field {
	g := &terrain.Fine{N: 160, Block: 16, Sub: 1, Low: lakeR - 40, High: lakeR + 40, Tiles: map[int][]uint16{}}
	for face := range terrain.NumFaces {
		n := g.N + 1
		g.Grid[face], g.Water[face] = make([]uint16, n*n), make([]uint16, n*n)
		for i := range n * n {
			g.Grid[face][i] = g.Code(lakeR + 5)
			if face != terrain.FacePY {
				continue
			}
			d := terrain.DirOf(face, 2*float64(i%n)/float64(g.N)-1, 2*float64(i/n)/float64(g.N)-1)
			g.Grid[face][i] = g.Code(lakeR + height(math.Atan2(d[0], d[1])*lakeR))
			g.Water[face][i] = g.Code(lakeR)
		}
	}
	return terrain.WithFine(g, 1, lakeR, 0)
}

// bank is dry at 1 m up to x = 0, then falls by slope to deep metres.
func bank(slope, deep float64) func(float64) float64 {
	return func(x float64) float64 { return math.Max(-deep, math.Min(1, 1-slope*x)) }
}

func lakeAt(f *terrain.Field, x float64) State {
	up := terrain.Vec{math.Sin(x / lakeR), math.Cos(x / lakeR), 0}
	return State{Pos: up.Scale(f.SampleRadius(up)), Grounded: true, Facing: terrain.Vec{up[1], -up[0], 0}}
}

func eastOf(p Vec) float64 { return math.Atan2(p[0], p[1]) * lakeR }

func walkOn(f *terrain.Field, s *State, ticks int, in Input, each func(i int, was State)) {
	look := s.Facing
	for i := range ticks {
		was := *s
		in.Look = s.Facing
		look = Step(s, in, look, f, DT)
		if each != nil {
			each(i, was)
		}
	}
}

func TestWadeSwimAndOut(t *testing.T) {
	f := lake(bank(.2, 6))
	s := lakeAt(f, -3)
	swam := false
	walkOn(f, &s, 400, Input{MoveY: 1, ActionMask: ActionSprint}, func(i int, was State) {
		v := tangential(s.Vel, terrain.Normalize(s.Pos)).Len()
		depth := f.WaterDepth(s.Pos)
		switch {
		case s.Water > SwimDepth && was.Water > SwimDepth:
			swam = true
			if i > 200 && math.Abs(v-SwimSpeed) > .01 {
				t.Fatalf("tick %d: swims at %.2f m/s", i, v)
			}
			if !s.HandsBusy() {
				t.Fatal("a swimmer's hands are free")
			}
			if eye := s.Pos.Len() + s.EyeHeight() - lakeR; math.Abs(eye-.2) > .02 {
				t.Fatalf("tick %d: eyes %.2f m over the water", i, eye)
			}
		case was.Water > .1 && was.Water <= SwimDepth && i > 30:
			if want := SprintSpeed * (1 - .5*was.Water); v > want+.05 {
				t.Fatalf("tick %d: wades at %.2f m/s in %.2f m, want %.2f", i, v, was.Water, want)
			}
		}
		if s.Water > terrain.BodyDraught+1e-6 || s.Pos.Len() < f.SampleRadius(s.Pos)-1e-6 {
			t.Fatalf("tick %d: %.2f m under water, depth %.2f", i, s.Water, depth)
		}
	})
	if !swam || eastOf(s.Pos) < 35 {
		t.Fatalf("got %.1f m out, swam %v", eastOf(s.Pos), swam)
	}
	s.Facing = s.Facing.Scale(-1)
	walkOn(f, &s, 800, Input{MoveY: 1}, nil)
	if s.Water != 0 || eastOf(s.Pos) > 0 || !s.Grounded {
		t.Fatalf("did not get out: %.1f m east, %.2f under", eastOf(s.Pos), s.Water)
	}
}

func TestFallIntoDeepWater(t *testing.T) {
	f := lake(bank(1, 12))
	for _, h := range []float64{.2, 3, 30} {
		s := lakeAt(f, 40)
		s.Pos = terrain.Normalize(s.Pos).Scale(lakeR + h)
		s.Grounded = false
		walkOn(f, &s, 120, Input{}, func(int, State) {
			if s.Water > terrain.BodyDraught+1e-6 {
				t.Fatalf("from %.1f m: %.2f under water", h, s.Water)
			}
		})
		if math.Abs(s.Water-terrain.BodyDraught) > 1e-6 || s.Vel.Len() > .1 {
			t.Errorf("from %.1f m: floats %.2f deep at %v m/s", h, s.Water, s.Vel.Len())
		}
	}
	s := lakeAt(f, 40) // on the bed, where it stood before there was swimming
	walkOn(f, &s, 1, Input{}, nil)
	if math.Abs(s.Water-terrain.BodyDraught) > 1e-6 {
		t.Errorf("from the bed: %.2f under water", s.Water)
	}
}

func TestSwimmerDoesNothingElse(t *testing.T) {
	f := lake(bank(1, 12))
	for _, mask := range []uint16{ActionRoll, ActionCrouch, ActionJump, ActionSprint | ActionCrouch, ActionAim} {
		s := lakeAt(f, 40)
		walkOn(f, &s, 60, Input{MoveY: 1, ActionMask: mask}, func(i int, _ State) {
			if s.Move != MoveNone || i > 2 && math.Abs(s.Water-terrain.BodyDraught) > .02 {
				t.Fatalf("mask %#x: move %d, %.2f under water", mask, s.Move, s.Water)
			}
		})
		if v := s.Vel.Len(); math.Abs(v-SwimSpeed) > .01 {
			t.Errorf("mask %#x: %.2f m/s", mask, v)
		}
	}
	s := lakeAt(f, 40)
	walkOn(f, &s, 60, Input{MoveY: 1, Load: LoadDowned}, nil)
	if v := s.Vel.Len(); math.Abs(v-CrawlSpeed) > .01 {
		t.Errorf("downed: %.2f m/s", v)
	}
	s = lakeAt(f, 40)
	walkOn(f, &s, 20, Input{Load: LoadPinned, MoveY: 1}, nil)
	if s.Water != terrain.BodyDraught && s.Vel.Len() > .01 {
		t.Errorf("pinned: %.2f m/s", s.Vel.Len())
	}
	// Into the water at a slide or a roll: it ends before the eyes would go under.
	f = lake(bank(.3, 6))
	for _, mask := range []uint16{ActionRoll, ActionSprint | ActionCrouch} {
		s = lakeAt(f, -1)
		s.Vel = s.Facing.Scale(7)
		walkOn(f, &s, 40, Input{MoveY: 1, ActionMask: mask}, func(int, State) {
			if s.Pos.Len()+s.EyeHeight() < lakeR+.04 {
				t.Fatalf("mask %#x: the eyes are under water, move %d in %.2f m", mask, s.Move, s.Water)
			}
		})
	}
}

// A quay whose top is over the water: half a metre is got out onto, more is not.
func TestOutOverAnEdge(t *testing.T) {
	f := lake(bank(1, 12))
	for _, c := range []struct {
		over float64
		out  bool
	}{{.45, true}, {.7, false}} {
		s := lakeAt(f, 40)
		up := terrain.Vec{math.Sin(43 / lakeR), math.Cos(43 / lakeR), 0}
		mid := up.Scale(lakeR + c.over - 4)
		q := QuatFromBasis(terrain.Vec{up[1], -up[0], 0}, up, terrain.Cross(terrain.Vec{up[1], -up[0], 0}, up))
		in := Input{MoveY: 1, ActionMask: ActionJump, Colliders: []protocol.Collider{{Kind: protocol.ColliderBox,
			Center: [3]float32{float32(mid[0]), float32(mid[1]), float32(mid[2])}, Half: [3]float32{2, 4, 6},
			Quat: [4]float32{float32(q[0]), float32(q[1]), float32(q[2]), float32(q[3])}}}}
		on := false
		walkOn(f, &s, 80, in, func(int, State) { on = on || s.Water == 0 && s.Grounded })
		if on != c.out {
			t.Errorf("an edge %.2f m over the water: got out %v", c.over, on)
		}
	}
	// A bank too steep to walk, with level ground on top.
	f = lake(func(x float64) float64 {
		if x < 0 {
			return .4
		}
		return -8
	})
	s := lakeAt(f, 20)
	s.Facing = s.Facing.Scale(-1)
	on := false
	walkOn(f, &s, 400, Input{MoveY: 1, ActionMask: ActionJump}, func(int, State) { on = on || s.Water == 0 && s.Grounded })
	if !on {
		t.Errorf("not out over a steep bank: %.1f m east, %.2f under", eastOf(s.Pos), s.Water)
	}
}

func rover(f *terrain.Field, x float64, v *defs.Vehicle) *Ent {
	s := lakeAt(f, x)
	return &Ent{Pos: s.Pos, Quat: s.OrientationQuat(), Data: NewVehicleState(v)}
}

func TestWaterStopsWheels(t *testing.T) {
	for _, slope := range []float64{.05, .2, .5, .8, 1.1} {
		f := lake(bank(slope, 6))
		e := rover(f, -25, nil)
		v := e.Data.(*VehicleState)
		v.Throttle = 1
		for range 400 {
			StepRover(e, DT, StepCtx{Terrain: f})
			if u := f.Under(e.Pos); u > terrain.WheelDraught+1e-3 {
				t.Fatalf("slope %.2f: the wheels are %.2f m under water", slope, u)
			}
		}
		in := eastOf(e.Pos)
		if l := Vec(e.Vel).Len(); l > 1 {
			t.Errorf("slope %.2f: still %.1f m/s", slope, l)
		}
		if d := f.WaterDepth(e.Pos); slope <= .2 && d > terrain.WheelDraught {
			t.Errorf("slope %.2f: stands where it is %.2f m deep", slope, d)
		}
		v.Throttle = -1
		for range 600 {
			StepRover(e, DT, StepCtx{Terrain: f})
		}
		if f.WaterDepth(e.Pos) > 0 {
			t.Errorf("slope %.2f: could not reverse out: %.1f m east of the bank, was %.1f", slope, eastOf(e.Pos), in)
		}
	}
}

// One that fell off a bridge floats, and gets to the nearer shore only.
func TestFallenVehicle(t *testing.T) {
	f := lake(func(x float64) float64 { return math.Max(-6, math.Min(1, .2*math.Abs(x-30)-7)) }) // 40 m either side of x = 30
	for _, c := range []struct {
		x, throttle float64
		out         bool
	}{{50, 1, true}, {50, -1, false}, {10, -1, true}, {10, 1, false}} {
		e := rover(f, c.x, nil)
		e.Pos = terrain.Normalize(e.Pos).Scale(lakeR + 6)
		v := e.Data.(*VehicleState)
		v.Grounded, v.Throttle = false, c.throttle
		for range 1200 {
			StepRover(e, DT, StepCtx{Terrain: f})
			if u := f.Under(e.Pos); u > terrain.WheelDraught+1e-3 {
				t.Fatalf("%+v: %.2f m under water", c, u)
			}
		}
		if out := f.WaterDepth(e.Pos) < .5; out != c.out {
			t.Errorf("%+v: out %v, at %.1f", c, out, eastOf(e.Pos))
		}
	}
}

func TestShipOnWater(t *testing.T) {
	f := lake(bank(.2, 6))
	for _, c := range []struct {
		x    float64
		down bool
	}{{-3, true}, {7, true}, {60, false}} { // dry, ankle deep, deep
		e := rover(f, c.x, nil)
		e.Pos = terrain.Normalize(e.Pos).Scale(lakeR + 4)
		s := NewShipState(nil)
		s.Grounded, s.Power, s.Lift = false, true, -.2
		e.Data = s
		for range 200 {
			StepShip(e, DT, StepCtx{Terrain: f})
		}
		if s.Grounded != c.down || f.Under(e.Pos) > terrain.WheelDraught+1e-6 {
			t.Errorf("at %.0f: landed %v, %.2f m under water", c.x, s.Grounded, f.Under(e.Pos))
		}
		s.Thrust, s.Lift = 0, 1
		for range 100 {
			StepShip(e, DT, StepCtx{Terrain: f})
		}
		if Vec(e.Pos).Len() < lakeR+10 {
			t.Errorf("at %.0f: did not take off", c.x)
		}
	}
}

// A pad on legs in deep water is ground for a ship, though the water under it is deep.
func TestShipOnAPadOverWater(t *testing.T) {
	f := lake(bank(.2, 6))
	e := rover(f, 60, nil)
	up := terrain.Normalize(e.Pos)
	pad := protocol.Collider{Kind: protocol.ColliderBox, Half: [3]float32{8, .5, 8}}
	for i, v := range up.Scale(lakeR + 1) {
		pad.Center[i] = float32(v)
	}
	for i, v := range e.Quat {
		pad.Quat[i] = float32(v)
	}
	e.Pos = up.Scale(lakeR + 6)
	s := NewShipState(nil)
	s.Grounded, s.Power, s.Lift = false, true, -.2
	e.Data = s
	ctx := StepCtx{Terrain: f, CollidersFor: func(uint32, Vec) []protocol.Collider { return []protocol.Collider{pad} }}
	for range 200 {
		StepShip(e, DT, ctx)
	}
	s.Lift = 0
	for range 100 {
		StepShip(e, DT, ctx)
	}
	if h := Vec(e.Pos).Len() - lakeR; !s.Grounded || h < 1.4 || h > 2.5 {
		t.Errorf("landed %v, %.2f m over the water", s.Grounded, h)
	}
}

func TestOutOfAVehicleByTheWater(t *testing.T) {
	v := &defs.Vehicle{Exit: [3]float64{2.2, 0, 0}}
	v.Hull.Box.Half = [3]float64{1, 1, 2}
	f := lake(bank(1, 6)) // 1 m deep at x = 2
	s := lakeAt(f, 1.5)
	up := terrain.Normalize(s.Pos)
	for _, north := range []float64{1, -1} { // either side towards the water
		ahead := terrain.Vec{0, 0, north}
		q := QuatFromBasis(terrain.Cross(up, ahead), up, ahead)
		st := DisembarkState(v, f, s.Pos, q, nil)
		if d := f.ForBodies().Under(st.Pos); d > SwimDepth {
			t.Errorf("out into %.2f m of water", d)
		}
	}
	s = lakeAt(f, 60)
	st := DisembarkState(v, f, terrain.Normalize(s.Pos).Scale(lakeR-1), s.OrientationQuat(), nil)
	if d := f.Under(st.Pos); math.Abs(d-terrain.BodyDraught) > 1e-6 {
		t.Errorf("out over deep water: %.2f under", d)
	}
}
