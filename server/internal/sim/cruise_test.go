package sim

import (
	"math"
	"testing"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

// cruiser is a ship in Haven's open space at pos, its nose along dir.
type cruiser struct {
	*Ent
	s   *ShipState
	ctx StepCtx
}

func havenSystem(t *testing.T) (*defs.Registry, []CruiseZone) {
	t.Helper()
	reg, err := defs.Load()
	if err != nil {
		t.Fatal(err)
	}
	return reg, CruiseZones(reg.System, reg.PlaceByID("space"))
}

func newCruiser(f *terrain.Field, zones []CruiseZone, pos, dir Vec, speed float64) *cruiser {
	e := newShip(f)
	c := &cruiser{e, e.Data.(*ShipState), StepCtx{Terrain: f, Zones: zones}}
	e.Pos, e.Vel = [3]float64(pos), [3]float64(dir.Scale(speed))
	right := cross(Vec{0, 1, 0}, dir)
	if right.Len() < 0.1 {
		right = cross(Vec{0, 0, 1}, dir)
	}
	right = right.Scale(1 / right.Len())
	e.Quat = [4]float64(QuatFromBasis(right, cross(dir, right), dir))
	c.s.Grounded, c.s.Space = false, true
	return c
}

func cross(a, b Vec) Vec {
	return Vec{a[1]*b[2] - a[2]*b[1], a[2]*b[0] - a[0]*b[2], a[0]*b[1] - a[1]*b[0]}
}

func (c *cruiser) fly(n int, cruise bool, thrust float64) {
	for range n {
		c.s.Cruise, c.s.Thrust, c.s.Boost, c.s.Power = cruise, thrust, true, true
		StepShip(c.Ent, DT, c.ctx)
	}
}

func (c *cruiser) speed() float64 { return Vec(c.Vel).Len() }

// C281, C279: no start without zones (a single host, a planet's own place), in
// one, or in the air; and out again, however it ends, below 81 m/s in 2 s and 1 km.
func TestCruiseStartAndDrop(t *testing.T) {
	f := terrain.GenerateHaven(19308)
	reg, zones := havenSystem(t)
	out := Vec{0, 0, 1}
	far := Vec{0, 0, 60000}
	haven := reg.PlaceByID("haven")
	if CruiseZones(reg.System, haven) != nil || CruiseZones(nil, nil) != nil {
		t.Error("a place that is not open space has cruise zones")
	}
	for name, c := range map[string]*cruiser{
		"without zones": newCruiser(f, nil, far, out, 40),
		"near Haven":    newCruiser(f, zones, Vec(haven.Origin).Add(out.Scale(haven.Enter+700)), out, 0),
		"past the edge": newCruiser(f, zones, out.Scale(CruiseEdge+10), out, 40),
	} {
		c.fly(2, true, 0)
		c.Vel = [3]float64{}
		c.fly(CruiseCharge, true, 0)
		if c.s.Cruising || c.s.Charge != 0 || c.Flags&(protocol.FlagCruising|protocol.FlagCharging) != 0 {
			t.Errorf("%s it charges or cruises", name)
		}
	}
	for name, stop := range map[string]func(*cruiser, int){
		"by key":     func(c *cruiser, n int) { c.fly(n, false, 0) },
		"by reverse": func(c *cruiser, n int) { c.fly(n, true, -1) },
		"without a pilot": func(c *cruiser, n int) {
			c.s.Cruise, c.s.Boost = false, false
			for range n {
				StepShip(c.Ent, DT, c.ctx)
			}
		},
	} {
		c := newCruiser(f, zones, far, out, 0)
		c.fly(CruiseCharge-1, true, 0)
		if c.s.Cruising || c.Flags&protocol.FlagCharging == 0 {
			t.Fatal("not charging on the way there")
		}
		c.fly(400, true, 0)
		if !c.s.Cruising || c.speed() < 1990 || c.Flags&protocol.FlagCruising == 0 {
			t.Fatalf("not in cruise: %.0f m/s", c.speed())
		}
		from := Vec(c.Pos)
		stop(c, 40)
		if d := Vec(c.Pos).Sub(from).Len(); c.s.Cruising || c.speed() > FlightVmaxBoost+0.001 || d > 1000 {
			t.Errorf("%s: %.1f m/s after 2 s and %.0f m", name, c.speed(), d)
		}
	}
	// Turned outward near the edge: it slows down over some ticks.
	c := newCruiser(f, zones, Vec{0, 0, CruiseEdge - 1500}, Vec{0.9998, 0, -0.02}, 0)
	c.fly(300, true, 0)
	was := c.speed()
	c.s.YawRate = -CruiseTurn
	for i := 0; i < 400; i++ {
		c.fly(1, true, 0)
		if c.speed() < was*math.Exp(-DT/CruiseDrop)-0.001 {
			t.Fatalf("from %.0f to %.0f m/s in a tick", was, c.speed())
		}
		was = c.speed()
	}
}

// The zones hold every border with room to spare, and do not touch.
func TestCruiseZones(t *testing.T) {
	reg, zones := havenSystem(t)
	n := 0
	for i := range reg.System {
		p := &reg.System[i]
		if p.Space() {
			continue
		}
		if r := zones[n].R; r < p.Enter+600+600 || r < p.Leave {
			t.Errorf("%s: zone %.0f m, enters at %.0f", p.ID, r, p.Enter)
		}
		n++
	}
	if len(zones) != n+1 {
		t.Errorf("%d zones for %d places and a station", len(zones), n)
	}
	for i, a := range zones {
		if d := a.At.Len() + a.R; d > CruiseEdge {
			t.Errorf("zone %d reaches past the edge, %.0f m", i, d)
		}
		for j, b := range zones[:i] {
			if gap := a.At.Sub(b.At).Len() - a.R - b.R; gap < 0 && i != n { // the station's may meet its planet's
				t.Errorf("zones %d and %d overlap by %.0f m", j, i, -gap)
			}
		}
	}
}

// C273, C274: between any two worlds, border to border, with the drive's key
// down all the way: 2 to 5 minutes, and never fast in a zone.
func TestCruiseTrips(t *testing.T) {
	f := terrain.GenerateHaven(19308)
	reg, zones := havenSystem(t)
	space := Vec(reg.PlaceByID("space").Origin)
	for _, a := range reg.System {
		for _, b := range reg.System {
			if a.ID == b.ID || a.Space() || b.Space() {
				continue
			}
			from, to := Vec(a.Origin).Sub(space), Vec(b.Origin).Sub(space)
			dir := to.Sub(from)
			dir = dir.Scale(1 / dir.Len())
			c := newCruiser(f, zones, from.Add(dir.Scale(a.Enter+600)), dir, FlightVmaxBoost)
			ticks := 0
			for ; Vec(c.Pos).Sub(to).Len() > b.Enter; ticks++ {
				in := cruiseRoom(zones, Vec(c.Pos), dir) < 0
				c.fly(1, true, 1)
				if in && c.speed() > CruiseFast {
					t.Fatalf("%s to %s: %.1f m/s in a zone", a.ID, b.ID, c.speed())
				}
				if ticks > 20*600 {
					t.Fatalf("%s to %s: never there", a.ID, b.ID)
				}
			}
			if s := float64(ticks) * DT; s < 120 || s > 300 {
				t.Errorf("%s to %s takes %.0f s", a.ID, b.ID, s)
			} else {
				t.Logf("%s to %s: %d:%02d", a.ID, b.ID, int(s)/60, int(s)%60)
			}
		}
	}
}

// C274: straight at the sun, a world or the station from any side.
func TestCruiseIntoAZone(t *testing.T) {
	f := terrain.GenerateHaven(19308)
	_, zones := havenSystem(t)
	for i, z := range zones {
		for _, dir := range []Vec{{1, 0, 0}, {-1, 0, 0}, {0, 1, 0}, {0, -1, 0}, {0, 0, 1}, {0, 0, -1}} {
			if i == len(zones)-1 && dir == (Vec{0, 1, 0}) {
				continue // to the station from below: Haven is in the way
			}
			c := newCruiser(f, zones, z.At.Sub(dir.Scale(z.R+8000)), dir, 0)
			came := false
			for range 1600 {
				c.fly(1, true, 1)
				d := Vec(c.Pos).Sub(z.At).Len()
				came = came || d < z.R
				if d < z.R && c.speed() > CruiseFast {
					t.Fatalf("zone %d along %v: %.1f m/s, %.0f m inside", i, dir, c.speed(), z.R-d)
				}
			}
			if !came {
				t.Errorf("zone %d along %v: it never came in", i, dir)
			}
		}
	}
}
