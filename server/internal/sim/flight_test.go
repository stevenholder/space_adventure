package sim

import (
	"math"
	"testing"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

func newShip(t *terrain.Field) *Ent {
	pos, quat := SpawnShip(t, nil)
	return &Ent{
		ID:   9500,
		Kind: EntityKind(protocol.EntityTypeShip),
		Pos:  [3]float64(pos),
		Quat: [4]float64(quat),
		Data: NewShipState(testVehicles[ShipID]),
	}
}

func flyTicks(e *Ent, f *terrain.Field, n int, thrust, roll, yaw, pitch float64, boost bool) {
	s := e.Data.(*ShipState)
	ctx := StepCtx{Terrain: f}
	for i := 0; i < n; i++ {
		s.Thrust, s.Roll, s.YawRate, s.PitchRate, s.Boost = thrust, roll, yaw, pitch, boost
		s.Power = thrust != 0 || roll != 0 || yaw != 0 || pitch != 0 // no input here is nobody at the stick
		StepShip(e, DT, ctx)
	}
}

func radiusOf(e *Ent) float64 { return Vec(e.Pos).Len() }

// Pitch up and thrust: the ship must leave the ground, climb through the
// boundary, flip to the space regime, and see gravity/drag stop.
func TestShipClimbsToSpace(t *testing.T) {
	f := terrain.GenerateHaven(19308)
	e := newShip(f)
	s := e.Data.(*ShipState)

	// Nose up: NEGATIVE pitch about local +X (GDD input map, as corrected —
	// positive is nose down by the right-hand rule). ~1.3 rad of pitch, a
	// steep climb without over-rotating past vertical.
	flyTicks(e, f, 25, 1, 0, 0, -1.3, false)
	flyTicks(e, f, 35, 1, 0, 0, 0, false)
	if s.Grounded {
		t.Fatal("still grounded after 3 s of nose-up thrust")
	}
	// Keep thrusting: the boundary is SpaceHeight over the datum.
	flyTicks(e, f, 400, 1, 0, 0, 0, false)
	if !s.Space {
		t.Fatalf("not in space at radius %.1f m", radiusOf(e))
	}
	if e.Flags&protocol.FlagSpace == 0 {
		t.Fatal("space flag not mirrored onto the wire byte")
	}

	// In space, unthrottled: no drag, no gravity — speed holds.
	flyTicks(e, f, 1, 0, 0, 0, 0, false)
	v0 := Vec(e.Vel).Len()
	flyTicks(e, f, 100, 0, 0, 0, 0, false)
	v1 := Vec(e.Vel).Len()
	if math.Abs(v1-v0) > 1e-9 {
		t.Fatalf("space drift changed speed: %.6f -> %.6f", v0, v1)
	}
}

// Running engines hold the ship up, stop its drift, and lift and lower it along
// its own top; coming down on them alone always lands. Switched off, it falls.
func TestShipPower(t *testing.T) {
	f := terrain.GenerateHaven(19308)
	e := newShip(f)
	s := e.Data.(*ShipState)
	pad := radiusOf(e)
	fly := func(n int, thrust, lift float64, power bool) {
		for i := 0; i < n; i++ {
			s.Thrust, s.Lift, s.Power = thrust, lift, power
			StepShip(e, DT, StepCtx{Terrain: f})
		}
	}
	fly(60, 0, 1, true)
	fly(100, 0, 0, true) // it stops
	at := radiusOf(e)
	if at < pad+30 || s.Grounded {
		t.Fatalf("lift took it %.1f m up", at-pad)
	}
	fly(200, 0, 0, true)
	if d := math.Abs(radiusOf(e) - at); d > 0.05 || Vec(e.Vel).Len() > 0.01 {
		t.Fatalf("hands off, it moved %.2f m and does %.2f m/s", d, Vec(e.Vel).Len())
	}
	// What was sideways when the nose turned is gone after a while.
	fwd := Rotate(Quat(e.Quat), Vec{0, 0, 1})
	side := Rotate(Quat(e.Quat), Vec{1, 0, 0})
	e.Vel = [3]float64(side.Scale(30))
	fly(60, 1, 0, true)
	if v := Vec(e.Vel); math.Abs(v.Dot(side)) > 1 || v.Dot(fwd) < 30 {
		t.Fatalf("drift %.1f m/s, ahead %.1f m/s", v.Dot(side), v.Dot(fwd))
	}
	fly(100, 0, 0, true)
	// Down from there at full: it touches down softly, and stays.
	high, bounced := radiusOf(e), false
	for i := 0; i < 600 && !s.Grounded; i++ {
		fly(1, 0, -1, true)
		bounced = bounced || Vec(e.Vel).Dot(terrain.Normalize(Vec(e.Pos))) > 0.1
	}
	if !s.Grounded || bounced {
		t.Fatalf("from %.0f m up it did not land (grounded %v, bounced %v)", high-pad, s.Grounded, bounced)
	}
	// Up again and off: it falls, and the stick is dead.
	fly(60, 0, 1, true)
	if e.Flags&protocol.FlagEnginesOff != 0 {
		t.Fatal("flying, and said to have its engines off")
	}
	fly(1, 1, 1, false)
	if e.Flags&protocol.FlagEnginesOff == 0 {
		t.Fatal("engines off, and nobody is told")
	}
	v0, h0 := Vec(e.Vel).Dot(terrain.Normalize(Vec(e.Pos))), radiusOf(e)
	fly(40, 1, 1, false)
	if v := Vec(e.Vel).Dot(terrain.Normalize(Vec(e.Pos))); v > v0-9 {
		t.Fatalf("engines off at %.0f m: %.1f then %.1f m/s", h0-pad, v0, v)
	}
}

// Hysteresis: hovering exactly at the boundary radius must not flap the
// regime (C35).
func TestSpaceHysteresis(t *testing.T) {
	f := terrain.GenerateHaven(19308)
	e := newShip(f)
	s := e.Data.(*ShipState)
	up := terrain.Normalize(Vec(e.Pos))

	// Park the state exactly at the boundary, airborne, stationary.
	e.Pos = [3]float64(up.Scale(terrain.HavenRadius + SpaceHeight))
	e.Vel = [3]float64{}
	s.Grounded = false

	flips := 0
	last := s.Space
	// Gravity pulls it down through the band; count transitions.
	for i := 0; i < 200; i++ {
		flyTicks(e, f, 1, 0, 0, 0, 0, false)
		if s.Space != last {
			flips++
			last = s.Space
		}
	}
	if flips > 1 {
		t.Fatalf("regime flapped %d times at the boundary", flips)
	}
}

// Soft landing settles; hard landing bounces (C37).
func TestLandingSettleAndBounce(t *testing.T) {
	f := terrain.GenerateHaven(19308)

	drop := func(speed float64) (*ShipState, *Ent) {
		e := newShip(f)
		s := e.Data.(*ShipState)
		up := terrain.Normalize(Vec(e.Pos))
		e.Pos = [3]float64(up.Scale(Vec(e.Pos).Len() + 0.5))
		e.Vel = [3]float64(up.Scale(-speed))
		s.Grounded = false
		flyTicks(e, f, 3, 0, 0, 0, 0, false)
		return s, e
	}

	s, e := drop(4) // under land_speed_max
	if !s.Grounded {
		t.Fatal("soft landing did not settle")
	}
	up := terrain.Normalize(Vec(e.Pos))
	if Vec(e.Pos).Len() < f.SampleRadius(up)-1e-9 {
		t.Fatal("settled under the surface")
	}

	s, e = drop(20) // over land_speed_max
	if s.Grounded {
		t.Fatal("hard landing settled instead of bouncing")
	}
	up = terrain.Normalize(Vec(e.Pos))
	if vr := Vec(e.Vel).Dot(up); vr <= 0 {
		t.Fatalf("hard landing did not reflect: radial vel %.2f", vr)
	}
	if Vec(e.Pos).Len() < f.SampleRadius(up)-1e-9 {
		t.Fatal("hard landing tunnelled")
	}
}

// A grounded ship holds still (land_grip + hold_speed) and an unpiloted
// airborne ship in atmosphere damps to a stop and lands.
func TestUnpilotedShipComesToRest(t *testing.T) {
	f := terrain.GenerateHaven(19308)
	e := newShip(f)
	s := e.Data.(*ShipState)
	flyTicks(e, f, 40, 1, 0, 0, 1.0, false) // messy climb-out
	flyTicks(e, f, 2400, 0, 0, 0, 0, false) // 2 min of nobody at the stick
	if !s.Grounded {
		t.Fatalf("unpiloted ship never landed: radius %.1f, |v| %.2f", radiusOf(e), Vec(e.Vel).Len())
	}
	if v := Vec(e.Vel).Len(); v > 0.01 {
		t.Fatalf("landed ship still moving at %.3f m/s", v)
	}
}

func TestSpawnShipPadAndSeparation(t *testing.T) {
	f := terrain.GenerateHaven(19308)
	p1, q1 := SpawnShip(f, nil)
	p2, q2 := SpawnShip(f, nil)
	if p1 != p2 || q1 != q2 {
		t.Fatal("SpawnShip not deterministic")
	}
	if !f.Walkable(terrain.Normalize(p1)) {
		t.Fatal("pad on unwalkable ground")
	}
	spawn := SpawnState(f).Pos
	if d := p1.Sub(spawn).Len(); d < 10 || d > 100 {
		t.Fatalf("pad %f m from spawn", d)
	}
	// A second owner's ship takes a different slot.
	p3, _ := SpawnShip(f, []Vec{p1})
	if d := p3.Sub(p1).Len(); d < 6 {
		t.Fatalf("second ship %f m from the first, want >= 6", d)
	}
	// The rover parks elsewhere.
	rp, _ := SpawnOwnedRover(f, nil)
	if d := rp.Sub(p1).Len(); d < 6 {
		t.Fatalf("pad %f m from the rover's parking spot", d)
	}
}

// The ship's step tolerates missing state or terrain, like every kind.
func TestShipTolerantStep(t *testing.T) {
	e := &Ent{Kind: EntityKind(protocol.EntityTypeShip), Pos: [3]float64{0, 150, 0}}
	StepShip(e, DT, StepCtx{})
	e.Data = NewShipState(testVehicles[ShipID])
	StepShip(e, DT, StepCtx{})
	if e.Pos != [3]float64{0, 150, 0} {
		t.Fatal("ship moved with no terrain in ctx")
	}
}

// Full collision: a ship flying at 20 m/s toward a wall 10 m ahead stops
// with its hull at the wall's face instead of flying through it.
func TestShipStopsAtWall(t *testing.T) {
	f := flatField(terrain.HavenRadius)
	e := newShip(f)
	up := terrain.Normalize(Vec(e.Pos))
	fwd := Rotate(Quat(e.Quat), Vec{0, 0, 1})
	fwd = terrain.Normalize(fwd.Sub(up.Scale(fwd.Dot(up))))
	// Airborne, 3 m up: a grounded ship's landing grip would stop it short.
	e.Pos = [3]float64(Vec(e.Pos).Add(up.Scale(3)))
	e.Data.(*ShipState).Grounded = false
	start := Vec(e.Pos)
	e.Vel = [3]float64(fwd.Scale(20))
	wallC := start.Add(fwd.Scale(10))
	q := quatFromBasis(terrain.Normalize(terrain.Cross(up, fwd)), up, fwd)
	wall := protocol.Collider{
		Kind:   protocol.ColliderBox,
		Center: [3]float32{float32(wallC[0]), float32(wallC[1]), float32(wallC[2])},
		Half:   [3]float32{6, 6, 0.2},
		Quat:   [4]float32{float32(q[0]), float32(q[1]), float32(q[2]), float32(q[3])},
	}
	ctx := StepCtx{Terrain: f, CollidersFor: func(uint32, Vec) []protocol.Collider { return []protocol.Collider{wall} }}
	for i := 0; i < 60; i++ {
		StepShip(e, DT, ctx)
	}
	along := Vec(e.Pos).Sub(start).Dot(fwd)
	if limit := 10 - 0.2 - (2.40 + 1.40) + 0.01; along > limit {
		t.Fatalf("ship reached %.2f m along its path, want ≤ %.2f (stopped at the wall)", along, limit)
	}
	if along < 4 {
		t.Fatalf("ship only moved %.2f m, want it to fly up to the wall", along)
	}
}

// A box carries a ship as the ground does, wherever on the planet it is: it stops,
// stands there for minutes, and one that flies under it is not lifted onto it.
func TestShipStandsOnBox(t *testing.T) {
	f := flatField(terrain.HavenRadius)
	for _, dir := range []Vec{{0, 1, 0}, {1, .4, -.7}} {
		up := terrain.Normalize(dir)
		east, _, north := terrain.Tangent(up)
		q := quatFromBasis(east, up, north)
		floor := up.Scale(terrain.HavenRadius + 3)
		c := floor.Sub(up.Scale(.2))
		box := protocol.Collider{Kind: protocol.ColliderBox, Center: [3]float32{float32(c[0]), float32(c[1]), float32(c[2])},
			Half: [3]float32{8, .2, 8}, Quat: [4]float32{float32(q[0]), float32(q[1]), float32(q[2]), float32(q[3])}}
		ctx := StepCtx{Terrain: f, CollidersFor: func(uint32, Vec) []protocol.Collider { return []protocol.Collider{box} }}
		drop := func(at Vec, lean float64) (*Ent, *ShipState) {
			e := newShip(f)
			s := e.Data.(*ShipState)
			e.Pos, e.Quat, s.Grounded = [3]float64(at), [4]float64(quatMulSim(q, quatAxisAngle(Vec{1, 0, 0}, lean))), false
			return e, s
		}
		for _, lean := range []float64{0, .3, -.5, 1.2} {
			e, s := drop(floor.Add(up.Scale(3)), lean)
			for range 200 {
				StepShip(e, DT, ctx)
			}
			at := Vec(e.Pos)
			if !s.Grounded || Vec(e.Vel).Len() > 1e-9 || math.Abs(at.Sub(floor).Dot(up)) > .05 || Rotate(Quat(e.Quat), Vec{0, 1, 0}).Dot(up) < .999 {
				t.Errorf("leaning %.1f: grounded %v, %v m/s, %.3f m over the box", lean, s.Grounded, Vec(e.Vel).Len(), at.Sub(floor).Dot(up))
			}
			for range 2400 {
				StepShip(e, DT, ctx)
			}
			if off := Vec(e.Pos).Sub(at).Len(); off > 1e-6 {
				t.Errorf("leaning %.1f: it crept %.3f m in two minutes", lean, off)
			}
		}
		e, s := drop(up.Scale(terrain.HavenRadius+.01), 0) // under it: the ground is its floor
		for range 100 {
			StepShip(e, DT, ctx)
		}
		if over := Vec(e.Pos).Len() - terrain.HavenRadius; over > .2 || !s.Grounded {
			t.Errorf("under the box it stands at %.2f m, grounded %v", over, s.Grounded)
		}
	}
}
