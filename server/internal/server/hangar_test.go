package server

import (
	"encoding/json"
	"fmt"
	"math"
	"slices"
	"testing"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// atPort is Kade with a vehicle, and Ana, at Haven Port.
func atPort(t *testing.T, def string) (*ride, *port) {
	t.Helper()
	r := &ride{t: t, st: openTestStore(t)}
	structureRows(t, r.st)
	world, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	r.s, r.url = serveStrictWorld(t, world, r.st, false)
	r.a, r.kade = joinToken(t, r.s, r.url, "tok-kade")
	r.b, r.ana = joinToken(t, r.s, r.url, "tok-ana")
	r.v = bring(r.s, r.kade, def)
	return r, r.s.ports[0]
}

// park stands v at x, z in d's frame, turned by yaw degrees.
func (r *ride) parkOn(d *pad, v *vehicle, x, z, yaw float64) {
	r.s.mu.Lock()
	defer r.s.mu.Unlock()
	p := ground(r.s, d.pos.Add(sim.Rotate(d.quat, sim.Vec{x, 0, z})))
	q := sim.QuatMul(d.quat, sim.Quat{0, math.Sin(yaw * math.Pi / 360), 0, math.Cos(yaw * math.Pi / 360)})
	if v.ent == nil {
		r.s.stand(v, 0, p, q)
		r.s.syncWorldEnts()
	}
	v.ent.Pos, v.ent.Quat, v.ent.Vel = p, q, [3]float64{}
}

func (r *ride) atKiosk(c *client, p *port, back float64) {
	k := p.kiosks[0]
	_, _, north := terrain.Tangent(k)
	at := k.Sub(north.Scale(back))
	if c == r.ana {
		at = at.Add(terrain.Cross(terrain.Normalize(k), north).Scale(1.2))
	}
	standAt(r.s, c, ground(r.s, at), north, sim.Vec{})
}

func (r *ride) order(p *pClient, op uint16, id string) protocol.CmdResult {
	r.seq++
	return p.cmd(r.t, r.seq, op, fmt.Sprintf(`{"vehicle":%q}`, id))
}

func (r *ride) want(res protocol.CmdResult, status uint8, body string) {
	r.t.Helper()
	if res.Status != status || string(res.Data) != body {
		r.t.Fatalf("answered %d %s, want %d %s", res.Status, res.Data, status, body)
	}
}

func why(reason string) string { return `{"reason":"` + reason + `"}` }

// hurry lets d's lift arrive.
func (r *ride) hurry(d *pad) {
	r.t.Helper()
	r.s.mu.Lock()
	d.began -= liftTicks
	r.s.mu.Unlock()
	eventually(r.t, "the lift arrives", func() bool {
		r.s.mu.Lock()
		defer r.s.mu.Unlock()
		return d.v == nil
	})
}

// port is the next event of that kind which f takes.
func portEvent[T any](t *testing.T, p *pClient, event uint16, f func(T) bool) T {
	t.Helper()
	for {
		var n T
		if err := json.Unmarshal(p.event(t, event).Data, &n); err != nil {
			t.Fatal(err)
		}
		if f(n) {
			return n
		}
	}
}

// C282, C283, C287: into the port and out of it, each kind there is, whatever
// way it stands; with what is in it, through a restart, and in one place
// whenever the server dies.
func TestHangarRound(t *testing.T) {
	reg, err := defs.Load()
	if err != nil {
		t.Fatal(err)
	}
	for id, def := range reg.Vehicles {
		if def.Crew > 0 {
			continue
		}
		t.Run(id, func(t *testing.T) {
			r, p := atPort(t, id)
			d := p.pads[1]
			r.parkOn(d, r.v, 1, -.7, 140)
			r.near(r.kade, sim.Vec(r.v.ent.Pos))
			r.settle()
			r.ore(9)
			row := func(what string, ok func(store.Vehicle) bool) {
				t.Helper()
				eventually(t, what, func() bool { return ok(firstRow(t, r.st)) })
			}
			r.want(r.order(r.a, protocol.OpVehicleStore, r.v.ID), protocol.StatusRefused, why("out_of_range"))
			r.atKiosk(r.kade, p, 1.5)
			r.atKiosk(r.ana, p, 1.5)
			r.want(r.order(r.b, protocol.OpVehicleStore, r.v.ID), protocol.StatusRefused, why("not_yours"))
			r.want(r.order(r.a, protocol.OpVehicleFetch, r.v.ID), protocol.StatusRefused, why("in_world"))
			ent := r.v.ent.ID
			r.want(r.order(r.a, protocol.OpVehicleStore, r.v.ID), protocol.StatusOK, `{"pad":2}`)
			if ev := r.b.event(t, protocol.EventLift); ev.EntityID != ent {
				t.Errorf("the lift moves %d, want %d", ev.EntityID, ent)
			}
			r.want(r.order(r.a, protocol.OpVehicleStore, r.v.ID), protocol.StatusRefused, why("busy"))
			row("on its way down it still stands there", func(v store.Vehicle) bool { return v.State == store.VehicleWorld && len(v.Stacks) == 1 })
			eventually(t, "it is turned to the pad", func() bool {
				r.s.mu.Lock()
				defer r.s.mu.Unlock()
				nose := sim.Rotate(sim.Quat(r.v.ent.Quat), sim.Vec{0, 0, 1}).Dot(sim.Rotate(d.quat, sim.Vec{0, 0, 1}))
				return sim.Vec(r.v.ent.Pos).Sub(d.pos).Len() < 1e-6 && math.Abs(math.Abs(nose)-1) < 1e-9
			})
			r.hurry(d)
			row("stored", func(v store.Vehicle) bool {
				return v.State == store.VehicleTowed && v.Port == "haven.port" && len(v.Stacks) == 1 && v.Stacks[0].Qty == 9
			})
			r.want(r.order(r.a, protocol.OpVehicleStore, r.v.ID), protocol.StatusRefused, why("not_here"))
			r.s.CloseAll()

			world, err := NewHaven()
			if err != nil {
				t.Fatal(err)
			}
			r.s, r.url = serveStrictWorld(t, world, r.st, false)
			p = r.s.ports[0]
			r.a, r.kade = joinToken(t, r.s, r.url, "tok-kade")
			var news []vehicleRow
			if err := json.Unmarshal(r.a.event(t, protocol.EventVehicles).Data, &news); err != nil || len(news) != 1 || news[0].Port != "haven.port" || news[0].Kg <= 0 {
				t.Fatalf("its owner reads %+v, %v", news, err)
			}
			r.v = r.s.vehicles[r.v.ID]
			if r.v == nil || r.v.ent != nil {
				t.Fatalf("after the restart: %+v", r.v)
			}
			r.want(r.order(r.a, protocol.OpVehicleFetch, r.v.ID), protocol.StatusRefused, why("out_of_range"))
			r.atKiosk(r.kade, p, 1.5)
			r.want(r.order(r.a, protocol.OpVehicleFetch, r.v.ID), protocol.StatusOK, `{"pad":1}`)
			row("on its way up it stands there", func(v store.Vehicle) bool { return v.State == store.VehicleWorld && v.Port == "" })
			d = p.pads[0]
			r.near(r.kade, d.pos.Add(sim.Rotate(d.quat, sim.Vec{2, 0, 0}))) // against the box, in reach
			if got := r.sit(r.a, 1); got != protocol.SeatOccupied {
				t.Errorf("boarding on the lift: %d", got)
			}
			r.hurry(d)
			r.settle()
			if got := r.sit(r.a, 1); got != protocol.SeatGranted {
				t.Errorf("boarding: %d", got)
			}
			if len(r.v.Stacks) != 1 || r.v.Stacks[0].Qty != 9 || sim.Vec(r.v.ent.Pos).Sub(d.pos).Len() > .3 {
				t.Errorf("it came up at %v with %+v", r.v.ent.Pos, r.v.Stacks)
			}
			// From the seat, on the pad; the driver ends up beside it.
			r.want(r.order(r.a, protocol.OpVehicleStore, r.v.ID), protocol.StatusOK, `{"pad":1}`)
			r.s.mu.Lock()
			if r.kade.seat != 0 || r.kade.sat != nil || d.over(r.kade.entity.State.Pos, 0) || d.in(r.kade.entity.State.Pos).Len() > 8 {
				t.Errorf("the driver: seat %d at %v", r.kade.seat, d.in(r.kade.entity.State.Pos))
			}
			r.s.mu.Unlock()
		})
	}
}

// The ports in the factions' bases on Haven, two of them on a deck: into each
// at its kiosk and out of it, and it stands on the floor at that height.
func TestHangarBases(t *testing.T) {
	for _, id := range []string{"haven.breakwater", "haven.kiln", "haven.canopy"} {
		t.Run(id, func(t *testing.T) {
			r, _ := atPort(t, "ship.scout.lumen")
			p := r.s.ports[slices.IndexFunc(r.s.ports, func(p *port) bool { return p.ID == id })]
			d, k := p.pads[0], p.Kiosks[0]
			r.s.mu.Lock()
			if r.v.ent == nil {
				r.s.stand(r.v, 0, d.pos, d.quat)
				r.s.syncWorldEnts()
			}
			r.v.ent.Pos, r.v.ent.Quat, r.v.ent.Vel = d.pos, d.quat, [3]float64{}
			r.s.mu.Unlock()
			at, front := r.s.ferryEnd(defs.FerryEnd{Zone: p.Zone, At: k.At, Height: k.Height, Yaw: k.Yaw})
			standAt(r.s, r.kade, at.Add(front.Scale(1.2)), front.Scale(-1), sim.Vec{})
			r.settle()
			r.want(r.order(r.a, protocol.OpVehicleStore, r.v.ID), protocol.StatusOK, `{"pad":1}`)
			r.hurry(d)
			eventually(t, "stored there", func() bool {
				v := firstRow(t, r.st)
				return v.State == store.VehicleTowed && v.Port == id
			})
			r.want(r.order(r.a, protocol.OpVehicleFetch, r.v.ID), protocol.StatusOK, `{"pad":1}`)
			r.hurry(d)
			r.settle()
			r.s.mu.Lock()
			first, tick := sim.Vec(r.v.ent.Pos), r.s.tickNo
			r.s.mu.Unlock()
			eventually(t, "two seconds go by", func() bool { r.s.mu.Lock(); defer r.s.mu.Unlock(); return r.s.tickNo > tick+40 })
			r.s.mu.Lock()
			defer r.s.mu.Unlock()
			if off := d.in(sim.Vec(r.v.ent.Pos)); off.Len() > .1 || !r.v.atRest() || sim.Vec(r.v.ent.Pos).Sub(first).Len() > .05 {
				t.Errorf("it stands %v from the pad, %v from where it came up", off, sim.Vec(r.v.ent.Pos).Sub(first).Len())
			}
			if h := d.pos.Len() - terrain.HavenRadius - p.Pads[0].Height; math.Abs(h) > .1 {
				t.Errorf("the pad is %.2f m off its floor", h)
			}
			if at := r.kade.entity.State.Pos; !p.within(at, 3) {
				t.Error("who called it does not stand at the kiosk any more")
			}
		})
	}
}

// C285: the line is served in turn, and who goes away loses only their own place.
func TestHangarLine(t *testing.T) {
	r, p := atPort(t, sim.ShipID)
	r.s.mu.Lock()
	r.s.leaveWorld(r.v, store.VehicleTowed)
	hers := owned(r.s, "vehicle.rover", r.ana.char, "Ana")
	var parked []*vehicle
	for _, d := range p.pads {
		o := owned(r.s, "vehicle.truck.neutral", "somebody", "Somebody")
		r.s.stand(o, 0, d.pos, d.quat)
		parked = append(parked, o)
	}
	r.s.syncWorldEnts()
	r.s.mu.Unlock()
	r.atKiosk(r.kade, p, 1.5)
	r.atKiosk(r.ana, p, 1.5)
	r.want(r.order(r.a, protocol.OpVehicleFetch, r.v.ID), protocol.StatusOK, `{"of":1,"position":1}`)
	r.want(r.order(r.b, protocol.OpVehicleFetch, hers.ID), protocol.StatusOK, `{"of":2,"position":2}`)
	r.want(r.order(r.a, protocol.OpVehicleFetch, r.v.ID), protocol.StatusRefused, why("busy"))
	portEvent(t, r.b, protocol.EventPort, func(n portNote) bool { return n.Line == 2 && n.Position == 2 && n.Vehicle == hers.ID })

	r.s.mu.Lock()
	r.s.leaveWorld(parked[2], store.VehicleAway)
	r.s.mu.Unlock()
	if l := portEvent(t, r.b, protocol.EventLift, func(liftNote) bool { return true }); l.Pad != 3 || l.Dir != "out" {
		t.Errorf("the lift: %+v", l)
	}
	portEvent(t, r.b, protocol.EventPort, func(n portNote) bool { return n.Line == 1 && n.Position == 1 })
	if r.v.lift != p.pads[2] {
		t.Error("the first in the line was not served")
	}

	// Ana's own time is up when she is too far off; a new order is at the end again.
	k := p.kiosks[0]
	_, _, north := terrain.Tangent(k)
	standAt(r.s, r.ana, ground(r.s, k.Sub(north.Scale(kioskAway+5))), north, sim.Vec{})
	portEvent(t, r.b, protocol.EventPort, func(n portNote) bool { return n.Reason == portLeft && n.Vehicle == hers.ID })
	portEvent(t, r.a, protocol.EventPort, func(n portNote) bool { return n.Line == 0 })
	r.atKiosk(r.ana, p, 1.5)
	r.want(r.order(r.b, protocol.OpVehicleFetch, hers.ID), protocol.StatusOK, `{"of":1,"position":1}`)
	r.want(r.order(r.b, protocol.OpVehicleFetch, ""), protocol.StatusOK, `{}`)
	portEvent(t, r.a, protocol.EventPort, func(n portNote) bool { return n.Line == 0 })
}

// C284, C288: what stands about goes by itself, on a pad by the lift; what is
// outside, howls or has somebody in it does not.
func TestHangarByItself(t *testing.T) {
	r, p := atPort(t, "vehicle.rover")
	sweep := func(used time.Duration) {
		r.s.mu.Lock()
		defer r.s.mu.Unlock()
		r.v.UsedMs = time.Now().Add(-used).UnixMilli()
		r.s.sweepPorts(time.Now())
	}
	stored := func() bool { r.s.mu.Lock(); defer r.s.mu.Unlock(); return r.v.State == store.VehicleTowed }
	beside := func() { r.parkOn(p.pads[1], r.v, 9, 0, 20); r.settle() }

	beside()
	if sweep(parkedLong - time.Minute); stored() {
		t.Fatal("stored too early")
	}
	r.s.mu.Lock()
	r.v.howling = time.Now().Add(time.Minute)
	r.s.mu.Unlock()
	if sweep(parkedLong); stored() {
		t.Fatal("stored while its alarm went")
	}
	r.s.mu.Lock()
	r.v.howling = time.Time{}
	r.s.mu.Unlock()
	if sweep(parkedLong); !stored() || r.v.Port != "haven.port" {
		t.Fatalf("after ten minutes: %s at %q", r.v.State, r.v.Port)
	}
	portEvent(t, r.a, protocol.EventPort, func(n portNote) bool { return n.Reason == portIdle && n.Vehicle == r.v.ID })

	r.parkOn(p.pads[1], r.v, 0, 0, 0)
	r.settle()
	if sweep(parkedLong); r.v.lift != p.pads[1] {
		t.Fatal("on a pad it does not go down by the lift")
	}
	r.hurry(p.pads[1])

	out := ground(r.s, p.kiosks[0].Add(sim.Vec{defs.PortReach + 30, 0, 0}))
	r.s.mu.Lock()
	r.s.stand(r.v, 0, out, p.pads[0].quat)
	r.s.syncWorldEnts()
	r.s.mu.Unlock()
	r.settle()
	if sweep(parkedLong); stored() {
		t.Fatal("stored though it stands outside")
	}
	r.s.mu.Lock()
	r.s.putAway(p, r.v)
	r.s.syncWorldEnts()
	r.s.mu.Unlock()

	// Brought out and left alone.
	r.atKiosk(r.kade, p, 1.5)
	r.want(r.order(r.a, protocol.OpVehicleFetch, r.v.ID), protocol.StatusOK, `{"pad":1}`)
	r.hurry(p.pads[0])
	r.settle()
	sweepOut := func(ago time.Duration) {
		r.s.mu.Lock()
		defer r.s.mu.Unlock()
		p.pads[0].out = time.Now().Add(-ago)
		r.s.sweepPorts(time.Now())
	}
	if sweepOut(fetchedLong - time.Second); r.v.lift != nil {
		t.Fatal("down again too early")
	}
	if sweepOut(fetchedLong); r.v.lift != p.pads[0] || p.pads[0].up {
		t.Fatal("nobody came for it, and it stays")
	}
	portEvent(t, r.a, protocol.EventPort, func(n portNote) bool { return n.Reason == portUnused })
	r.hurry(p.pads[0])

	// Once somebody has sat in it, it stays.
	r.want(r.order(r.a, protocol.OpVehicleFetch, r.v.ID), protocol.StatusOK, `{"pad":1}`)
	r.hurry(p.pads[0])
	r.near(r.kade, p.pads[0].pos)
	time.Sleep(5 * time.Millisecond)
	if got := r.sit(r.a, 1); got != protocol.SeatGranted {
		t.Fatalf("boarding: %d", got)
	}
	r.out(r.a)
	if sweepOut(fetchedLong); r.v.lift != nil {
		t.Error("it went down though it was used")
	}
}

// C286: whoever stands in the opening is put beside it, and nobody gets in, or
// onto it, while the lift moves.
func TestHangarClear(t *testing.T) {
	r, p := atPort(t, sim.ShipID)
	d := p.pads[1]
	r.parkOn(d, r.v, 0, 0, 0)
	r.settle()
	r.atKiosk(r.kade, p, 1.5)
	standAt(r.s, r.ana, ground(r.s, d.pos.Add(sim.Rotate(d.quat, sim.Vec{3.5, 0, -2}))), sim.Vec{0, 0, 1}, sim.Vec{})
	r.want(r.order(r.a, protocol.OpVehicleStore, r.v.ID), protocol.StatusOK, `{"pad":2}`)
	r.s.mu.Lock()
	where := d.in(r.ana.entity.State.Pos)
	r.s.mu.Unlock()
	if d.over(r.ana.entity.State.Pos, 0) || where.Len() > 8 || where[1] > .5 {
		t.Fatalf("she stands at %v of the pad", where)
	}
	r.s.mu.Lock()
	defer r.s.mu.Unlock()
	r.s.solidLifts()
	for side := 0.0; side < 360; side += 30 { // run and jump at it from all round
		dir := sim.Rotate(d.quat, sim.Vec{math.Sin(side * math.Pi / 180), 0, math.Cos(side * math.Pi / 180)})
		b := sim.SpawnState(r.s.terrain)
		b.Pos = ground(r.s, d.pos.Sub(dir.Scale(8)))
		look := dir
		for i := range 8 * sim.TickHz {
			in := sim.Input{MoveY: 1, Look: dir, Colliders: r.s.collidersFor(0)}
			if i%15 == 0 {
				in.ActionMask = protocol.ActionJump
			}
			look = sim.Step(&b, in, look, r.s.terrain, sim.DT)
			if at := d.in(b.Pos); d.over(b.Pos, -.05) {
				t.Fatalf("from %v degrees one gets in, at %v", side, at)
			}
			if d.in(b.Pos)[2] > 0 && i > 60 {
				break
			}
		}
	}
}

// C289: who comes in the middle of it is told when it began.
func TestHangarJoin(t *testing.T) {
	r, p := atPort(t, sim.ShipID)
	r.parkOn(p.pads[2], r.v, 0, 0, 0)
	r.settle()
	r.atKiosk(r.kade, p, 1.5)
	r.want(r.order(r.a, protocol.OpVehicleStore, r.v.ID), protocol.StatusOK, `{"pad":3}`)
	first := portEvent(t, r.b, protocol.EventLift, func(liftNote) bool { return true })
	r.leave(r.b, r.ana)
	r.b, r.ana = joinToken(t, r.s, r.url, "tok-ana")
	if again := portEvent(t, r.b, protocol.EventLift, func(liftNote) bool { return true }); again != first {
		t.Errorf("told %+v, and who was there %+v", again, first)
	}
}

func TestHangarRefusals(t *testing.T) {
	r, p := atPort(t, "vehicle.utility.neutral")
	d := p.pads[0]
	r.parkOn(d, r.v, 0, 0, 0)
	r.near(r.kade, d.pos)
	r.near(r.ana, d.pos)
	r.settle()
	r.open()
	if r.sit(r.a, 1) != protocol.SeatGranted || r.sit(r.b, 2) != protocol.SeatGranted {
		t.Fatal("they do not get in")
	}
	r.want(r.order(r.a, protocol.OpVehicleStore, r.v.ID), protocol.StatusRefused, why("occupied"))
	r.out(r.b)
	r.s.mu.Lock()
	r.v.alarmed = time.Now()
	r.s.mu.Unlock()
	r.want(r.order(r.a, protocol.OpVehicleStore, r.v.ID), protocol.StatusRefused, why("alarm"))
	r.s.mu.Lock()
	r.v.alarmed = time.Time{}
	r.s.mu.Unlock()
	r.out(r.a)

	// At another port, or somewhere else in the place.
	r.s.mu.Lock()
	r.s.leaveWorld(r.v, store.VehicleTowed)
	r.s.mu.Unlock()
	r.atKiosk(r.kade, p, 1.5)
	saved := r.s.reg.Ports
	r.s.mu.Lock()
	other := saved[0]
	other.ID, other.Main = "haven.other", false
	r.s.reg.Ports = append(slices.Clone(saved), other)
	r.v.Port = "haven.other"
	r.s.mu.Unlock()
	r.want(r.order(r.a, protocol.OpVehicleFetch, r.v.ID), protocol.StatusRefused, why("not_here"))
	r.want(r.order(r.a, protocol.OpVehicleFetch, "nothing"), protocol.StatusRefused, why("not_yours"))
	r.seq++
	if res := r.a.cmd(t, r.seq, protocol.OpVehicleFetch, `{}`); res.Status != protocol.StatusMalformed {
		t.Errorf("without a vehicle: %d", res.Status)
	}
}

// Every pad with a lift is clear, at the stations too.
func TestHangarPorts(t *testing.T) {
	made := map[string]func() (*Server, error){"space": NewSpace, "haven": NewHaven}
	for _, id := range []string{"tidemark", "cinderbank", "ilex"} { // the contested planet's are the same three
		made[id] = func() (*Server, error) { return NewPlanet(id) }
	}
	ports := 0
	for place, build := range made {
		s, err := build()
		if err != nil {
			t.Fatal(err)
		}
		for _, p := range s.newPorts(place) {
			ports++
			if p.Place != place {
				t.Errorf("%s has the port %s", place, p.ID)
			}
			for i, d := range p.pads {
				deck := p.Pads[i].Height
				if s.taken(d, nil) {
					t.Errorf("%s, %s: something stands on pad %d", place, p.ID, d.no)
				}
				for x := -defs.LiftHalfX; x <= defs.LiftHalfX; x += .7 {
					for z := -defs.LiftHalfZ; z <= defs.LiftHalfZ; z += .7 {
						at := d.pos.Add(sim.Rotate(d.quat, sim.Vec{x, 1, z}))
						if ground := s.terrain.At(at); math.Abs(ground.SampleRadius(terrain.Normalize(at))+deck+1-at.Len()) > .1 {
							t.Fatalf("%s: pad %d is not level at %.1f, %.1f", p.ID, d.no, x, z)
						}
						for _, c := range s.solid {
							if sim.ColliderWithin(at, .3, c) {
								t.Fatalf("%s: pad %d is not clear at %.1f, %.1f", p.ID, d.no, x, z)
							}
						}
					}
				}
			}
		}
		s.CloseAll()
	}
	if want := len(made) + 3; ports != want { // Haven has one in each faction's base too
		t.Errorf("%d ports, want %d", ports, want)
	}
}
