package server

import (
	"encoding/json"
	"fmt"
	"slices"
	"testing"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// owned makes a vehicle of character char's that stands nowhere yet. Under s.mu.
func owned(s *Server, def, char, name string) *vehicle {
	v := s.newVehicle(s.reg.Vehicles[def])
	v.Owner, v.OwnerName = char, name
	return v
}

// bring makes c one and puts it where theirs are put.
func bring(s *Server, c *client, def string) *vehicle {
	s.mu.Lock()
	defer s.mu.Unlock()
	v := s.giveVehicle(c, s.reg.Vehicles[def])
	v.Port = defs.NoPort
	s.deliverTowed(c)
	s.syncWorldEnts()
	return v
}

func rowsOf(t *testing.T, st *store.Store) []store.Vehicle {
	t.Helper()
	rows, err := store.ReadVehicles(t.Context(), st.DB, "1 = 1")
	if err != nil {
		t.Fatal(err)
	}
	return rows
}

// firstRow is the only vehicle's row, empty as long as the server has not written it.
func firstRow(t *testing.T, st *store.Store) (v store.Vehicle) {
	t.Helper()
	if rows := rowsOf(t, st); len(rows) > 0 {
		v = rows[0]
	}
	return v
}

// ride is one vehicle of Kade's, and Ana, in a world with a store.
type ride struct {
	t    *testing.T
	st   *store.Store
	s    *Server
	url  string
	a, b *pClient
	kade *client
	ana  *client
	v    *vehicle
	seq  uint16
}

// eachKind runs f for every vehicle there is: no rule asks which one it is
// (C269).
func eachKind(t *testing.T, f func(r *ride)) {
	reg, err := defs.Load()
	if err != nil {
		t.Fatal(err)
	}
	for id, def := range reg.Vehicles {
		if def.Crew > 0 {
			continue // the shuttle: ferry_test.go
		}
		t.Run(id, func(t *testing.T) {
			r := &ride{t: t, st: openTestStore(t)}
			structureRows(t, r.st)
			r.s, r.url = newStrictWorld(t, r.st, false)
			r.a, r.kade = joinToken(t, r.s, r.url, "tok-kade")
			r.b, r.ana = joinToken(t, r.s, r.url, "tok-ana")
			r.v = bring(r.s, r.kade, id)
			f(r)
		})
	}
}

// put stands the vehicle at pos, at rest, with both of them beside it.
func (r *ride) put(pos sim.Vec) {
	up := terrain.Normalize(pos)
	ahead, side := yawBasis(up)
	if r.v.ent.Def != sim.ShipID {
		ahead = side // its side to them: the truck is longer than they are away
	}
	r.s.mu.Lock()
	e := r.v.ent
	e.Pos, e.Vel, e.Quat = [3]float64(pos), [3]float64{}, [4]float64(sim.QuatFromBasis(terrain.Cross(up, ahead), up, ahead))
	r.s.mu.Unlock()
	r.near(r.kade, pos)
	r.near(r.ana, pos)
	r.settle()
}

func (r *ride) near(c *client, pos sim.Vec) {
	up := terrain.Normalize(pos)
	side, ahead := yawBasis(up)
	// Each in their own place: two bodies on one point push each other along
	// for ever.
	along := -1.5
	switch c {
	case r.kade:
		along = 0
	case r.ana:
		along = 1.5
	}
	at := pos.Add(side.Scale(r.aside())).Add(ahead.Scale(along))
	standAt(r.s, c, ground(r.s, at), side.Scale(-1), sim.Vec{})
}

// aside is how far from its middle one stands beside it, well within reach.
func (r *ride) aside() float64 {
	if r.v.ent.Def == sim.ShipID {
		return 4
	}
	return 3
}

func (r *ride) settle() {
	eventually(r.t, "it stands", func() bool {
		r.s.mu.Lock()
		defer r.s.mu.Unlock()
		return r.v.atRest()
	})
}

func (r *ride) sit(p *pClient, seat uint16) uint8 {
	r.t.Helper()
	p.ws.sendFrame(r.t, protocol.EncodeBoard(protocol.Board{VehicleID: r.v.ent.ID, Seat: seat}))
	return p.seat(r.t)
}

func (r *ride) out(p *pClient) {
	r.t.Helper()
	p.ws.sendFrame(r.t, protocol.EncodeDisembark())
	if got := p.seat(r.t); got != protocol.SeatGranted {
		r.t.Fatalf("getting out: %d", got)
	}
}

// seat is the next seat_result, keeping the events before it.
func (p *pClient) seat(t *testing.T) uint8 {
	t.Helper()
	for range 500 {
		typ, payload := p.ws.next(t)
		switch typ {
		case protocol.MsgEvent:
			if ev, err := protocol.DecodeEvent(payload); err == nil {
				p.events = append(p.events, ev)
			}
		case protocol.MsgSeatResult:
			res, err := protocol.DecodeSeatResult(payload)
			if err != nil {
				t.Fatal(err)
			}
			return res.Result
		}
	}
	t.Fatal("no seat_result")
	return 0
}

// hold puts qty ore from c's bag into the vehicle, or takes it out for less
// than none.
func (r *ride) hold(p *pClient, qty int) protocol.CmdResult {
	r.seq++
	op := uint16(protocol.OpChestPut)
	if qty < 0 {
		op, qty = protocol.OpChestTake, -qty
	}
	return p.cmd(r.t, r.seq, op, fmt.Sprintf(`{"structure":%d,"item":"mat.ore.iron","qty":%d}`, r.v.ent.ID, qty))
}

func (r *ride) ore(n int) {
	r.t.Helper()
	give(r.kade, store.Stack{Item: "mat.ore.iron", Qty: n})
	if res := r.hold(r.a, n); res.Status != protocol.StatusOK {
		r.t.Fatalf("putting ore in: %d %s", res.Status, res.Data)
	}
}

// open leaves the vehicle unlocked, and so it stays when they get out.
func (r *ride) open() {
	r.s.mu.Lock()
	defer r.s.mu.Unlock()
	r.v.Locked, r.v.AutoLock = false, false
}

func (r *ride) ownerIs(c *client) {
	r.t.Helper()
	r.s.mu.Lock()
	defer r.s.mu.Unlock()
	if r.v.Owner != c.char || r.v.OwnerName != c.entity.Name || r.v.bank().Name != c.entity.Name {
		r.t.Fatalf("it is %s's (%s), want %s's", r.v.OwnerName, r.v.Owner, c.entity.Name)
	}
}

// gone waits until nobody has c's login.
func (r *ride) leave(p *pClient, c *client) {
	r.t.Helper()
	p.ws.conn.Close()
	eventually(r.t, "the sign-out", func() bool {
		r.s.mu.Lock()
		defer r.s.mu.Unlock()
		_, on := r.s.seats[c.seatToken]
		return !on
	})
}

func (r *ride) contested() sim.Vec {
	r.t.Helper()
	pos, _ := contestedSpot(r.t, r.s)
	return pos
}

func (r *ride) port() sim.Vec { return sim.SpawnState(r.s.terrain).Pos }

// C261: it is where it was left, with what is in it, whoever is online, and
// after a restart.
func TestVehicleStays(t *testing.T) {
	eachKind(t, func(r *ride) {
		r.put(r.contested())
		r.ore(9)
		at := sim.Vec(r.v.ent.Pos)
		r.leave(r.a, r.kade)
		time.Sleep(1200 * time.Millisecond) // the world looks once a second
		r.s.mu.Lock()
		if r.v.ent == nil || sim.Vec(r.v.ent.Pos).Sub(at).Len() > 0.1 {
			t.Errorf("it left with its owner: %+v", r.v.ent)
		}
		r.s.mu.Unlock()
		r.s.CloseAll()

		s, url := newStrictWorld(r.t, r.st, false)
		check := func(when string) {
			s.mu.Lock()
			defer s.mu.Unlock()
			v := s.vehicles[r.v.ID]
			own := 0
			for _, o := range s.vehicles {
				if !o.public { // the rover, and the ship a station puts out within a second
					own++
				}
			}
			if own != 1 || v == nil || v.ent == nil {
				r.t.Fatalf("%s: %d vehicles, it is %+v", when, own, v)
			}
			if d := sim.Vec(v.ent.Pos).Sub(at).Len(); d > 0.1 || len(v.Stacks) != 1 || v.Stacks[0].Qty != 9 || v.Owner != r.kade.char {
				r.t.Fatalf("%s: %.2f m away, %s's, with %+v", when, d, v.OwnerName, v.Stacks)
			}
		}
		check("after a restart")
		joinToken(r.t, s, url, "tok-kade")
		check("with its owner back")
	})
}

// C262: taking the controls in contested space is stealing.
func TestVehicleStolen(t *testing.T) {
	eachKind(t, func(r *ride) {
		r.put(r.contested())
		r.ore(9)
		r.open()
		r.a.events = nil
		if got := r.sit(r.b, 1); got != protocol.SeatGranted {
			r.t.Fatalf("the controls: %d", got)
		}
		r.ownerIs(r.ana)
		var n struct{ ID, Def, By string }
		if err := json.Unmarshal(r.a.event(r.t, protocol.EventVehicleTaken).Data, &n); err != nil || n.ID != r.v.ID || n.Def != r.v.Def || n.By != "Ana" {
			r.t.Fatalf("Kade is told %+v %v", n, err)
		}
		r.list(r.a, 0)
		if row := r.list(r.b, 1)[0]; row.ID != r.v.ID || row.Entity != r.v.ent.ID || row.State != "world" || row.Pos == nil {
			r.t.Fatalf("Ana has %+v", row)
		}
		// She drives off with what is in it.
		was := sim.Vec(r.v.ent.Pos)
		for seq := uint16(1); seq <= 40; seq++ {
			r.b.ws.sendFrame(r.t, protocol.EncodeInput(protocol.Input{MoveX: 1, MoveY: 1, LookDir: [3]float32{0, 2, 0}, Seq: seq, Mode: 1}))
			rowOf(r.t, r.b.ws, r.v.ent.ID)
		}
		r.s.mu.Lock()
		moved := sim.Vec(r.v.ent.Pos).Sub(was).Len()
		r.s.mu.Unlock()
		if moved < 1 {
			r.t.Errorf("it moved %.2f m", moved)
		}
		eventually(r.t, "the row is hers", func() bool {
			rows := rowsOf(r.t, r.st)
			return len(rows) == 1 && rows[0].Owner == r.ana.char && len(rows[0].Stacks) == 1 && rows[0].Stacks[0].Qty == 9
		})

		// Taken back while she is not there, she reads it when she is.
		r.leave(r.b, r.ana)
		r.put(r.contested())
		if !r.v.Locked {
			r.t.Error("it did not lock itself behind the thief")
		}
		r.open()
		if got := r.sit(r.a, 1); got != protocol.SeatGranted {
			r.t.Fatalf("taking it back: %d", got)
		}
		r.ownerIs(r.kade)
		eventually(r.t, "the row is his", func() bool { return firstRow(r.t, r.st).Owner == r.kade.char })
		b, _ := joinToken(r.t, r.s, r.url, "tok-ana")
		if err := json.Unmarshal(b.event(r.t, protocol.EventVehicleTaken).Data, &n); err != nil || n.ID != r.v.ID || n.By != "Kade" {
			r.t.Fatalf("Ana reads %+v %v", n, err)
		}
	})
}

// list waits until p is told that it has n vehicles.
func (r *ride) list(p *pClient, n int) []vehicleRow {
	r.t.Helper()
	for {
		var rows []vehicleRow
		if err := json.Unmarshal(p.event(r.t, protocol.EventVehicles).Data, &rows); err != nil {
			r.t.Fatal(err)
		}
		if len(rows) == n {
			return rows
		}
	}
}

// alone is whether it takes nobody but its driver.
func (r *ride) alone() bool { return len(r.s.reg.Vehicles[r.v.Def].Seats) == 1 }

// C263: not in a safe zone, unless they are together.
func TestVehicleSafe(t *testing.T) {
	eachKind(t, func(r *ride) {
		r.put(r.port())
		r.ore(9)
		r.open()
		if got := r.sit(r.b, 1); got != protocol.SeatLocked {
			r.t.Fatalf("a stranger at the controls: %d", got)
		}
		if why := refusal(r.t, r.hold(r.b, -3)); why != "not_yours" {
			r.t.Fatalf("a stranger at the hold: %s", why)
		}
		if r.alone() {
			if got := r.sit(r.b, 2); got != protocol.SeatInvalid {
				r.t.Fatalf("a second seat in a %s: %d", r.v.Def, got)
			}
		} else {
			if got := r.sit(r.b, 2); got != protocol.SeatGranted {
				r.t.Fatalf("a stranger as a passenger: %d", got)
			}
			if got := r.sit(r.b, 1); got != protocol.SeatLocked {
				r.t.Fatalf("over from the other seat: %d", got)
			}
			r.out(r.b)
		}
		if got := r.sit(r.a, 1); got != protocol.SeatGranted {
			r.t.Fatalf("its owner: %d", got)
		}
		r.out(r.a)

		r.a.cmdOK(r.t, 100, protocol.OpPartyInvite, fmt.Sprintf(`{"target":%d}`, r.b.id))
		r.b.event(r.t, protocol.EventPartyInvited)
		r.b.cmdOK(r.t, 100, protocol.OpPartyRespond, `{"accept":true}`)
		r.near(r.ana, sim.Vec(r.v.ent.Pos))
		if res := r.hold(r.b, -3); res.Status != protocol.StatusOK {
			r.t.Fatalf("the party at the hold: %d %s", res.Status, res.Data)
		}
		if got := r.sit(r.b, 1); got != protocol.SeatGranted {
			r.t.Fatalf("the party at the controls: %d", got)
		}
		r.ownerIs(r.kade)
	})
}

// C264: nobody is trapped in a vehicle without anybody at the controls.
func TestVehiclePilotGone(t *testing.T) {
	eachKind(t, func(r *ride) {
		if r.alone() {
			return // there is no passenger to trap
		}
		r.put(r.port())
		r.open()
		if r.sit(r.a, 1) != protocol.SeatGranted || r.sit(r.b, 2) != protocol.SeatGranted {
			r.t.Fatal("they do not get in")
		}
		if got := r.sit(r.b, 1); got != protocol.SeatOccupied {
			r.t.Fatalf("off the pilot's knees: %d", got)
		}
		r.leave(r.a, r.kade)
		r.s.mu.Lock() // in mid-flight, over the safe zone
		e := r.v.ent
		e.Pos = [3]float64(r.port().Add(terrain.Normalize(r.port()).Scale(30)))
		e.Flags &^= protocol.FlagGrounded
		if ship, ok := e.Data.(*sim.ShipState); ok {
			ship.Grounded = false
		}
		r.s.mu.Unlock()
		if got := r.sit(r.b, 1); got != protocol.SeatGranted {
			r.t.Fatalf("the controls of a falling %s: %d", r.v.Def, got)
		}
		r.ownerIs(r.kade)
		r.settle()
		r.out(r.b)
		if got := r.sit(r.b, 1); got != protocol.SeatLocked {
			r.t.Fatalf("landed, from outside: %d", got)
		}
		// Leaning on another hull it is never grounded, and still not to be had
		// from a passenger's seat.
		if got := r.sit(r.b, 2); got != protocol.SeatGranted {
			r.t.Fatalf("along for the ride: %d", got)
		}
		r.s.mu.Lock()
		defer r.s.mu.Unlock()
		e = r.v.ent
		e.Flags &^= protocol.FlagGrounded
		e.Vel = [3]float64{}
		r.v.look()
		r.v.look()
		if ok, _ := r.s.controls(r.ana, r.v, true); ok || !r.v.atRest() {
			r.t.Fatal("propped on something on safe ground, a stranger may fly it")
		}
		e.Pos[1] += 5
		r.v.look()
		if ok, _ := r.s.controls(r.ana, r.v, true); !ok {
			r.t.Fatal("falling, nobody may catch it")
		}
	})
}

// C265: alone in open space, it waits for whoever was in it.
func TestVehicleAway(t *testing.T) {
	eachKind(t, func(r *ride) {
		r.put(r.port())
		if got := r.sit(r.a, 1); got != protocol.SeatGranted {
			r.t.Fatal(got)
		}
		// Up there without the simulation: a rover does not fly.
		high := r.port().Add(terrain.Normalize(r.port()).Scale(700)) // the ground is no obstacle
		r.kade.ident.Mutate(func(p *store.Player) { p.Credits = 5 }) // and saved
		r.leave(r.a, r.kade)
		sweep := func(ago time.Duration) {
			r.s.mu.Lock()
			defer r.s.mu.Unlock()
			if r.v.ent != nil {
				r.v.ent.Pos, r.v.ent.Flags, r.v.empty = [3]float64(high), protocol.FlagSpace, time.Now().Add(-ago)
			}
			r.s.sweepVehicles(uint32(sim.TickHz))
		}
		sweep(vehicleAlone - time.Second)
		if r.v.ent == nil {
			r.t.Fatal("away too early")
		}
		sweep(vehicleAlone)
		if r.v.ent != nil || r.v.State != store.VehicleAway {
			r.t.Fatalf("%s, %+v", r.v.State, r.v.ent)
		}
		r.s.CloseAll() // and the next server knows as much

		s, url := newStrictWorld(r.t, r.st, false)
		s.mu.Lock()
		v := s.vehicles[r.v.ID]
		if v == nil || v.ent != nil || v.State != store.VehicleAway {
			r.t.Fatalf("after the restart: %+v", v)
		}
		s.mu.Unlock()
		p, c := joinToken(r.t, s, url, "tok-kade")
		s.mu.Lock()
		if v.ent == nil || c.seatVehicle != v.ent.ID || c.seat != 1 || v.bank().Seats[1] != p.id {
			r.t.Fatalf("came back in seat %d of %d, it is %+v", c.seat, c.seatVehicle, v.ent)
		}
		if d := sim.Vec(v.ent.Pos).Sub(high).Len(); d > 30 { // it falls for a tick or two
			r.t.Errorf("%.0f m from where it was", d)
		}
		s.mu.Unlock()
	})
}

// Left lying about it is towed, and stands at the port, or the dock, when its
// owner comes. Nobody's is gone then.
func TestVehicleTowed(t *testing.T) {
	eachKind(t, func(r *ride) {
		r.s.mu.Lock()
		r.s.ports = nil // hangar_test.go
		main := &r.s.reg.Ports[slices.IndexFunc(r.s.reg.Ports, func(p defs.Port) bool { return p.ID == "haven.port" })]
		main.Main = false
		r.s.mu.Unlock()
		r.put(r.contested())
		r.ore(9)
		old := func(d time.Duration) {
			r.s.mu.Lock()
			defer r.s.mu.Unlock()
			r.v.UsedMs = time.Now().Add(-d).UnixMilli()
			r.v.empty = time.Now()
			r.s.sweepVehicles(uint32(sim.TickHz))
		}
		old(vehicleIdle - time.Hour)
		if r.v.State != store.VehicleWorld {
			r.t.Fatal("towed too early")
		}
		old(vehicleIdle)
		if r.v.State != store.VehicleTowed || r.v.ent != nil {
			r.t.Fatalf("after a week: %s", r.v.State)
		}
		r.leave(r.a, r.kade)
		r.a, r.kade = joinToken(r.t, r.s, r.url, "tok-kade")
		r.s.mu.Lock()
		if r.v.ent == nil || sim.Vec(r.v.ent.Pos).Sub(r.port()).Len() > 60 || len(r.v.Stacks) != 1 {
			r.t.Fatalf("at the port: %+v with %+v", r.v.ent, r.v.Stacks)
		}
		r.s.leaveWorld(r.v, store.VehicleAway)
		r.s.mu.Unlock()
		old(vehicleAway - time.Hour)
		if r.v.State != store.VehicleAway {
			r.t.Fatal("towed too early")
		}
		old(vehicleAway)
		if r.v.State != store.VehicleTowed {
			r.t.Fatalf("after a day: %s", r.v.State)
		}
		pos, f := siteSpot(r.t, r.s)
		placeDock(r.s, pos, f, "tok-kade", "Kade")
		r.leave(r.a, r.kade)
		joinToken(r.t, r.s, r.url, "tok-kade")
		r.s.mu.Lock()
		if at := placeTarget(r.s, pos, f); r.v.ent == nil || sim.Vec(r.v.ent.Pos).Sub(at).Len() > sim.DockClear+r.v.def(r.s.reg).Hull.Box.Half[2]+.1 {
			r.t.Errorf("at the dock: %+v", r.v.ent)
		}
		r.s.setOwner(r.v, "", "")
		r.s.mu.Unlock()
		old(vehicleIdle)
		eventually(r.t, "nobody's is gone", func() bool { return len(rowsOf(r.t, r.st)) == 0 })
	})
}

// Removed while a save of it is on its way, a vehicle is dropped all the same.
func TestVehicleRemovedDuringASave(t *testing.T) {
	eachKind(t, func(r *ride) {
		eventually(r.t, "it is saved", func() bool { return len(rowsOf(r.t, r.st)) == 1 })
		var w vehicleWrite
		r.s.structWriteMu.Lock()
		r.s.mu.Lock()
		w.add(r.s, r.v)
		r.s.removeVehicle(r.v)
		r.s.mu.Unlock()
		w.done(r.s, nil)
		r.s.structWriteMu.Unlock()
		eventually(r.t, "its row is gone", func() bool { return len(rowsOf(r.t, r.st)) == 0 })
	})
}

// A deleted character's vehicles are nobody's: whoever sits down has them, in
// a safe zone too.
func TestVehicleOfNobody(t *testing.T) {
	eachKind(t, func(r *ride) {
		r.put(r.port())
		r.ore(9)
		if _, err := r.st.DeleteAccount(r.t.Context(), "acc1"); err != nil {
			r.t.Fatal(err)
		}
		r.s.Kick([]string{"tok-kade"})
		eventually(r.t, "it is nobody's", func() bool {
			r.s.mu.Lock()
			defer r.s.mu.Unlock()
			return r.v.Owner == "" && string(spawnData(r.v.ent)) == r.v.Def
		})
		if got := r.sit(r.b, 1); got != protocol.SeatGranted {
			r.t.Fatalf("the controls: %d", got)
		}
		r.ownerIs(r.ana)
		eventually(r.t, "the row is hers", func() bool {
			rows := rowsOf(r.t, r.st)
			return len(rows) == 1 && rows[0].Owner == r.ana.char && len(rows[0].Stacks) == 1
		})
	})
}

// A guest without a token has one for the session. What is left of it when
// they go lasts a minute, or is whoever's takes it.
func TestVehicleOfAGuest(t *testing.T) {
	s, url := newTestServer(t)
	a := dialWS(t, url)
	c := published(s, joinSeat(t, a, "drifter"))
	v := bring(s, c, "vehicle.rover")
	a.conn.Close()
	eventually(t, "it is nobody's", func() bool {
		s.mu.Lock()
		defer s.mu.Unlock()
		return len(s.clients) == 0 && v.Owner == "" && v.temp && v.ent != nil
	})
	s.mu.Lock()
	defer s.mu.Unlock()
	v.empty = time.Now().Add(-loanerStay)
	s.sweepVehicles(uint32(sim.TickHz))
	if s.vehicles[v.ID] != nil || v.ent != nil {
		t.Fatal("it is still there")
	}
}

// C268: the first start with a database from before.
func TestVehiclesFromItems(t *testing.T) {
	st := openTestStore(t)
	kade, _, _ := structureRows(t, st)
	p, err := st.GetPlayer(t.Context(), kade)
	if err != nil {
		t.Fatal(err)
	}
	p.Inventory = store.Stacks{{Item: "ship.v1", Qty: 1, UID: 5}, {Item: "vehicle.rover", Qty: 1, UID: 6}, {Item: "mat.ore.iron", Qty: 2}}
	if err := st.PutPlayer(t.Context(), p); err != nil {
		t.Fatal(err)
	}
	if err := st.PutStructure(t.Context(), &store.Structure{ID: "cargo:" + kade + ":ship.v1", Owner: kade, Item: "ship.v1",
		Stacks: store.Stacks{{Item: "mat.ore.iron", Qty: 9}}}); err != nil {
		t.Fatal(err)
	}
	for range 2 {
		w, err := newTestWorld()
		if err != nil {
			t.Fatal(err)
		}
		if err := w.ConvertVehicles(t.Context(), st); err != nil {
			t.Fatal(err)
		}
		s, url := serveStrictWorld(t, w, st, false)
		_, c := joinToken(t, s, url, kade)
		if n := count(c, "mat.ore.iron"); n != 2 || len(c.ident.Snapshot().Inventory) != 2 { // and the issued undersuit
			t.Fatalf("the bag: %+v", c.ident.Snapshot().Inventory)
		}
		s.mu.Lock()
		got := map[string]int{}
		for _, v := range s.vehicles {
			if v.Owner == c.char { // stored at the port
				got[v.Def] += 1 + len(v.Stacks)
			}
		}
		s.mu.Unlock()
		if len(got) != 2 || got["ship.v1"] != 2 || got["vehicle.rover"] != 1 {
			t.Fatalf("his vehicles: %v", got)
		}
		s.CloseAll()
	}
}

// #404: whoever leans on a vehicle that stands there with nobody at the
// controls, player or creature, does not move it.
func TestParkedStaysPut(t *testing.T) {
	eachKind(t, func(r *ride) {
		r.put(r.contested())
		box := r.v.def(r.s.reg).Hull.Box
		var npc *sim.Ent
		r.s.mu.Lock()
		for _, e := range r.s.worldEnts {
			if e.Kind == sim.EntityKind(protocol.EntityTypeNPC) && e.Health > 0 {
				npc = e
				break
			}
		}
		r.s.mu.Unlock()
		if npc == nil {
			t.Fatal("no creature in this world")
		}
		// lean puts a body half into its side, tick after tick, and says how far
		// the vehicle went.
		lean := func(to func(at sim.Vec)) float64 {
			r.s.mu.Lock()
			from := sim.Vec(r.v.ent.Pos)
			r.s.mu.Unlock()
			for range 20 {
				r.s.mu.Lock()
				q := sim.Quat(r.v.ent.Quat)
				to(sim.Vec(r.v.ent.Pos).Add(sim.Rotate(q, sim.Vec{box.Half[0] + 0.1, 0, 0})))
				r.s.mu.Unlock()
				time.Sleep(50 * time.Millisecond)
			}
			r.s.mu.Lock()
			defer r.s.mu.Unlock()
			return sim.Vec(r.v.ent.Pos).Sub(from).Len()
		}
		ana := func(at sim.Vec) { r.ana.entity.State.Pos = at }
		if d := lean(ana); d > 0.01 {
			t.Errorf("a player pushed it %.2f m", d)
		}
		r.near(r.ana, sim.Vec(r.v.ent.Pos))
		if d := lean(func(at sim.Vec) { npc.Pos = at }); d > 0.01 {
			t.Errorf("a creature pushed it %.2f m", d)
		}
	})
}
