package sim

import (
	"math"
	"testing"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

// course is flat ground with boxes laid out from the spawn: x to the right, z
// ahead of the vehicle, y up, all in metres.
type course struct {
	f         *terrain.Field
	o         Vec
	r, u, fwd Vec
	cs        []protocol.Collider
}

func newCourse() *course {
	f := flatField(50000) // so that 100 m of it are flat to 0.1 m
	u := Vec{0, 1, 0}
	return &course{f: f, o: u.Scale(f.SampleRadius(u)), r: Vec{1, 0, 0}, u: u, fwd: Vec{0, 0, 1}}
}

func (c *course) at(x, y, z float64) Vec {
	return c.o.Add(c.r.Scale(x)).Add(c.u.Scale(y)).Add(c.fwd.Scale(z))
}

// box has its top's middle at x, y, z; pitch lifts its far end, degrees.
func (c *course) box(kind uint8, x, y, z, wide, thick, long, pitch float64) {
	a := pitch * math.Pi / 180
	n := c.u.Scale(math.Cos(a)).Sub(c.fwd.Scale(math.Sin(a)))
	q := quatFromBasis(c.r, n, terrain.Cross(c.r, n))
	m := c.at(x, y, z).Sub(n.Scale(thick / 2))
	c.cs = append(c.cs, protocol.Collider{Kind: kind,
		Center: [3]float32{float32(m[0]), float32(m[1]), float32(m[2])},
		Half:   [3]float32{float32(wide / 2), float32(thick / 2), float32(long / 2)},
		Quat:   [4]float32{float32(q[0]), float32(q[1]), float32(q[2]), float32(q[3])}})
}

// bridge is a ramp up from z, a level deck high above the ground and a ramp
// down, with railings. The ground of a planet falls away from the level: the
// ramps' feet go a little into it. It returns where the deck begins and ends.
func (c *course) bridge(kind uint8, x, z, high, pitch, deck float64) (from, to float64) {
	a := pitch * math.Pi / 180
	run := high / math.Tan(a)
	long := (high + 1) / math.Sin(a) // the foot is 1 m under the ground
	mid := func(end float64) float64 { return end - long/2*math.Cos(a) }
	from, to = z+run, z+run+deck
	c.box(kind, x, high-long/2*math.Sin(a), mid(from), 8, 0.4, long, pitch)
	c.box(kind, x, high, from+deck/2, 8, 0.4, deck, 0)
	c.box(kind, x, high-long/2*math.Sin(a), to+long/2*math.Cos(a), 8, 0.4, long, -pitch)
	for _, side := range []float64{-3.9, 3.9} {
		c.box(protocol.ColliderBox, x+side, high+1.1, from+deck/2, 0.2, 1.1, deck, 0)
	}
	return from, to
}

func (c *course) rover(x, y, z, yaw float64) *Ent {
	a := yaw * math.Pi / 180
	h := c.fwd.Scale(math.Cos(a)).Add(c.r.Scale(math.Sin(a)))
	pos := c.at(x, y, z)
	if y == 0 {
		up := terrain.Normalize(pos)
		pos = up.Scale(c.f.SampleRadius(up))
	}
	up := terrain.Normalize(pos)
	h = terrain.Normalize(tangential(h, up))
	return &Ent{ID: 9000, Kind: EntityKind(protocol.EntityTypeVehicle), Pos: [3]float64(pos),
		Quat: [4]float64(QuatFromBasis(terrain.Cross(up, h), up, h)), Data: NewVehicleState(testVehicles["vehicle.rover"])}
}

func (c *course) step(e *Ent, throttle, steer float64) *VehicleState {
	v := e.Data.(*VehicleState)
	v.Throttle, v.Steer = throttle, steer
	StepRover(e, DT, StepCtx{Terrain: c.f, CollidersFor: func(uint32, Vec) []protocol.Collider { return c.cs }})
	return v
}

func (c *course) where(e *Ent) (x, y, z float64) {
	d := Vec(e.Pos).Sub(c.o)
	return d.Dot(c.r), d.Dot(c.u), d.Dot(c.fwd)
}

func roverUp(e *Ent) Vec { return Rotate(Quat(e.Quat), Vec{0, 1, 0}) }

// tilt is how far the vehicle leans from level, degrees.
func tilt(e *Ent) float64 {
	return math.Acos(math.Min(1, roverUp(e).Dot(terrain.Normalize(Vec(e.Pos))))) * 180 / math.Pi
}

// Over a bridge at full speed: up, across, down and on, without leaving the
// floor for a tick, without losing speed, tilted as the ramp is.
func TestRoverDrivesOverABridge(t *testing.T) {
	for _, kind := range []uint8{protocol.ColliderBox, protocol.ColliderTread} {
		for _, pitch := range []float64{5, 12, 20, 35} {
			for _, high := range []float64{1, 4} {
				c := newCourse()
				from, to := c.bridge(kind, 0, 30, high, pitch, 20)
				e := c.rover(0, 0, 0, 0)
				run := to - from + 2*(from-30)
				seen, last := 0.0, 0.0
				for i := 0; ; i++ {
					if i > 400 {
						t.Fatalf("kind %d, %v deg, %v m: not over it", kind, pitch, high)
					}
					v := c.step(e, 1, 0)
					_, y, z := c.where(e)
					if !v.Grounded {
						t.Fatalf("kind %d, %v deg, %v m: in the air at z %.2f, y %.2f", kind, pitch, high, z, y)
					}
					want := 0.0
					switch {
					case z > from && z < to:
						want = high
					case z > 30+.5 && z <= from:
						want = high - (from-z)*math.Tan(pitch*math.Pi/180)
						if z > 32 && z < from-1 && math.Abs(tilt(e)-pitch) > .5 {
							t.Fatalf("tilted %.2f deg on a ramp of %v", tilt(e), pitch)
						}
					case z >= to:
						want = math.Max(0, high-(z-to)*math.Tan(pitch*math.Pi/180))
					}
					if math.Abs(y-want) > 0.15 && z < 30+run {
						t.Fatalf("kind %d, %v deg, %v m: y %.3f at z %.2f, want %.3f", kind, pitch, high, y, z, want)
					}
					if sp := tangentSpeed(e); sp < last-.05 {
						t.Fatalf("kind %d, %v deg, %v m: slowed from %.2f to %.2f at z %.2f", kind, pitch, high, last, sp, z)
					} else {
						last = sp
					}
					seen = math.Max(seen, y)
					if z > 30+run+10 {
						break
					}
				}
				if math.Abs(seen-high) > .05 {
					t.Errorf("highest at %.2f, the deck is at %v", seen, high)
				}
			}
		}
	}
}

// On the deck it steers, and the railing holds it.
func TestRoverSteersAgainstARailing(t *testing.T) {
	c := newCourse()
	from, _ := c.bridge(protocol.ColliderBox, 0, 30, 4, 12, 60)
	e := c.rover(0, 4, from+5, 0)
	for i := 0; i < 60; i++ {
		s := 0.0
		if i >= 10 && i < 25 {
			s = 1
		}
		v := c.step(e, .6, s)
		x, y, _ := c.where(e)
		if !v.Grounded || math.Abs(y-4) > .05 || math.Abs(x) > 3.8-1+.02 {
			t.Fatalf("tick %d: x %.2f y %.2f grounded %v", i, x, y, v.Grounded)
		}
	}
	if x, _, _ := c.where(e); math.Abs(x) < 2.1 {
		t.Fatalf("x %.2f, want it at the railing", x)
	}
}

// Under a deck it stays on the ground, at any speed.
func TestRoverDrivesUnderADeck(t *testing.T) {
	c := newCourse()
	c.box(protocol.ColliderBox, 0, 3, 40, 40, .4, 20, 0) // 2.6 m clear, the rover is 2.05
	e := c.rover(0, 0, 0, 0)
	for i := 0; i < 150; i++ {
		v := c.step(e, 1, 0)
		if _, y, z := c.where(e); !v.Grounded || y > .1 {
			t.Fatalf("y %.2f at z %.2f, grounded %v", y, z, v.Grounded)
		}
	}
	if _, _, z := c.where(e); z < 60 {
		t.Fatalf("only at z %.1f", z)
	}
	// And beside a ramp's high end, a ramp is a wall.
	c = newCourse()
	c.bridge(protocol.ColliderBox, 0, 30, 4, 12, 20)
	e = c.rover(-15, 0, 44, 90) // where the ramp is 3 m up, into its side
	c.box(protocol.ColliderBox, 0, 2.6, 44, 8, 2.6, 6, 0)
	for i := 0; i < 80; i++ {
		c.step(e, 1, 0)
	}
	if x, y, _ := c.where(e); x > -4.9 || y > .1 {
		t.Fatalf("through the side of a ramp: x %.2f y %.2f", x, y)
	}
}

func TestRoverKerbs(t *testing.T) {
	for _, high := range []float64{.1, .25, .34} {
		c := newCourse()
		c.box(protocol.ColliderBox, 0, high, 20, 10, high+.5, 12, 0)
		for _, throttle := range []float64{.1, .4, 1} {
			e := c.rover(0, 0, 5, 0)
			top := 0.0
			for i := 0; i < 900; i++ {
				v := c.step(e, throttle, 0)
				_, y, z := c.where(e)
				if !v.Grounded {
					t.Fatalf("kerb %v at throttle %v: in the air at z %.2f, y %.2f", high, throttle, z, y)
				}
				top = math.Max(top, y)
				if z > 30 {
					break
				}
			}
			if _, _, z := c.where(e); z < 30 || math.Abs(top-high) > .02 {
				t.Fatalf("kerb %v at throttle %v: z %.2f, highest %.2f", high, throttle, z, top)
			}
		}
	}
	c := newCourse()
	c.box(protocol.ColliderBox, 0, .8, 20, 10, 1.3, 12, 0)
	e := c.rover(0, 0, 5, 0)
	for i := 0; i < 200; i++ {
		c.step(e, 1, 0)
	}
	if _, y, z := c.where(e); z > 14-1.3 || y > .1 {
		t.Fatalf("a block of 0.8 m did not stop it: z %.2f y %.2f", z, y)
	}
}

// Off an edge it falls to the ground, lands and drives on, also when it only
// creeps over it.
func TestRoverFallsOffAnEdge(t *testing.T) {
	for _, throttle := range []float64{.05, .3, 1} {
		c := newCourse()
		c.box(protocol.ColliderBox, 0, 4, 20, 10, .4, 20, 0)
		e := c.rover(0, 4, 24, 0)
		high, fell := 4.0, false
		for i := 0; i < 1200; i++ {
			v := c.step(e, throttle, 0)
			_, y, z := c.where(e)
			if y > high+.02 {
				t.Fatalf("throttle %v: thrown up from %.2f to %.2f at z %.2f", throttle, high, y, z)
			}
			high = math.Min(high, y)
			fell = fell || !v.Grounded
			if v.Grounded && z > 40 {
				break
			}
		}
		if _, y, z := c.where(e); !fell || y > .1 || z < 40 {
			t.Fatalf("throttle %v: fell %v, y %.2f z %.2f", throttle, fell, y, z)
		}
	}
	// Dropped from high up it does not go through.
	c := newCourse()
	c.box(protocol.ColliderBox, 0, 4, 20, 10, .3, 20, 0)
	e := c.rover(0, 30, 20, 0)
	e.Data.(*VehicleState).Grounded = false
	for i := 0; i < 100; i++ {
		c.step(e, 0, 0)
	}
	if _, y, _ := c.where(e); math.Abs(y-4) > .02 {
		t.Fatalf("dropped onto a deck at 4 m it is at %.2f", y)
	}
}

// Parked on a ramp or a deck it does not move at all (rest.go), it starts
// again uphill, and past drive_slope_max it goes only down.
func TestRoverParksOnARamp(t *testing.T) {
	for _, pitch := range []float64{0, 10, 25, 45} {
		c := newCourse()
		c.box(protocol.ColliderBox, 0, 10, 0, 10, .4, 40, pitch)
		e := c.rover(0, 10, 0, 0)
		for i := 0; i < 10; i++ {
			c.step(e, 0, 0)
		}
		was := e.Pos
		for i := 0; i < 40; i++ {
			c.step(e, 0, 0)
		}
		if d := Vec(e.Pos).Sub(Vec(was)).Len(); d > 1e-7 {
			t.Errorf("%v deg: parked, it moved %.3g m in 2 s", pitch, d)
		}
		if math.Abs(tilt(e)-pitch) > .1 {
			t.Errorf("%v deg: tilted %.2f", pitch, tilt(e))
		}
		_, y0, _ := c.where(e)
		for i := 0; i < 20; i++ {
			c.step(e, 1, 0)
		}
		if _, y, z := c.where(e); pitch <= 40 && z < 2 || pitch > 40 && math.Abs(y-y0) > .01 {
			t.Errorf("%v deg: throttle uphill went to z %.2f, y %.2f from %.2f", pitch, z, y, y0)
		}
		if pitch > 40 {
			for i := 0; i < 20; i++ {
				c.step(e, -1, 0)
			}
			if _, y, _ := c.where(e); y > y0-1 {
				t.Errorf("%v deg: it does not drive down off it: y %.2f from %.2f", pitch, y, y0)
			}
		}
	}
}

// Another vehicle's roof is no floor for wheels, whatever its height.
func TestRoverNotOnAHull(t *testing.T) {
	c := newCourse()
	other := VehicleCollider(testVehicles["vehicle.rover"], c.at(0, -1.9, 12), Quat{0, 0, 0, 1})
	c.cs = append(c.cs, other)
	e := c.rover(0, 0, 0, 0)
	for i := 0; i < 60; i++ {
		c.step(e, 1, 0)
		if _, y, _ := c.where(e); y > .1 && e.Flags&protocol.FlagGrounded != 0 {
			t.Fatalf("it stands on a hull, y %.2f", y)
		}
	}
}

// Who gets out on a deck stands on it, on the side where there is room, and
// under it on the ground.
func TestDisembarkOnADeck(t *testing.T) {
	c := newCourse()
	from, _ := c.bridge(protocol.ColliderBox, 0, 30, 4, 12, 60)
	def := testVehicles["vehicle.rover"]
	out := func(e *Ent) (x, y, z float64, s State) {
		s = DisembarkState(def, c.f, Vec(e.Pos), Quat(e.Quat), c.cs)
		d := s.Pos.Sub(c.o)
		return d.Dot(c.r), d.Dot(c.u), d.Dot(c.fwd), s
	}
	for _, at := range []float64{-2.7, 0, 2.7} {
		x, y, _, s := out(c.rover(at, 4, from+20, 0))
		if math.Abs(y-4) > .02 || math.Abs(x) > 3.8-BodyRadius+.03 || math.Abs(x-at) < 1.3 || !s.Grounded {
			t.Errorf("from x %v on the deck: out at x %.2f y %.2f, grounded %v", at, x, y, s.Grounded)
		}
		Step(&s, Input{Colliders: c.cs}, s.Facing, c.f, DT)
		if y := s.Pos.Sub(c.o).Dot(c.u); math.Abs(y-4) > .05 || !s.Grounded {
			t.Errorf("a tick later at y %.2f, grounded %v", y, s.Grounded)
		}
	}
	if _, y, _, _ := out(c.rover(0, 0, from+20, 0)); math.Abs(y) > .1 {
		t.Errorf("under the deck: out at y %.2f", y)
	}
}

// The freight truck by its own numbers (vehicles.json drive): slower away,
// faster in the end, wide in a turn, and its brake is not its reverse.
func TestTruckDrivesByItsRow(t *testing.T) {
	reg, err := defs.Load()
	if err != nil {
		t.Fatal(err)
	}
	f := flatField(50000)
	run := func(id string) (away, top, turn, brake float64) {
		v := NewVehicleState(reg.Vehicles[id])
		s := SpawnState(f)
		up := terrain.Normalize(s.Pos)
		e := &Ent{Kind: EntityKind(protocol.EntityTypeVehicle), Pos: [3]float64(s.Pos), Data: v,
			Quat: [4]float64(QuatFromBasis(terrain.Cross(up, s.Facing), up, s.Facing))}
		drive := func(throttle, steer float64, ticks int) {
			for range ticks {
				v.Throttle, v.Steer = throttle, steer
				StepRover(e, DT, StepCtx{Terrain: f})
			}
		}
		drive(1, 0, 20)
		away = Vec(e.Vel).Len()
		drive(1, 0, 200)
		top = Vec(e.Vel).Len()
		was := Rotate(Quat(e.Quat), Vec{0, 0, 1})
		drive(1, 1, 20)
		turn = math.Acos(was.Dot(Rotate(Quat(e.Quat), Vec{0, 0, 1})))
		drive(1, 0, 100)
		drive(-1, 0, 20)
		return away, top, turn, top - Vec(e.Vel).Len()
	}
	near := func(what string, got, want float64) {
		if math.Abs(got-want) > 0.02*want {
			t.Errorf("%s %.3f, want %.3f", what, got, want)
		}
	}
	away, top, turn, brake := run("vehicle.truck.neutral")
	near("after a second", away, 3.5)
	near("top speed", top, 18)
	near("a second's turn", turn, 0.7)
	near("a second's braking", brake, 6)
	away, top, turn, brake = run("vehicle.rover")
	near("rover: after a second", away, AccelDrive)
	near("rover: top speed", top, VmaxDrive)
	near("rover: a second's turn", turn, SteerRate)
	near("rover: a second's braking", brake, AccelDrive/2)
}
