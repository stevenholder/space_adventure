package server

import (
	"context"
	"fmt"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// Vehicles on the mesh (docs/VEHICLES.md "On the mesh", C266): they belong to
// their place's host, and a thief takes one across whoever is where.

const (
	thiefToken = "tok-mia"
	ship       = "ship-Kade"
)

// owns is id's owner and place in the database, and how much is in its hold.
func (r *travelRig) owns(id string) (owner, place string, hold int, arriving bool) {
	r.t.Helper()
	rows, err := store.ReadVehicles(context.Background(), r.st.DB, "id = $1", id)
	if err != nil || len(rows) != 1 {
		r.t.Fatalf("%d rows of %s, %v", len(rows), id, err)
	}
	return rows[0].Owner, rows[0].Planet, len(rows[0].Stacks), rows[0].ArrivalID != ""
}

// list is f's last list of vehicles by id, once there was one.
func (f *flyer) list() map[string]vehicleRow {
	f.mu.Lock()
	defer f.mu.Unlock()
	if f.lists == 0 {
		return nil
	}
	out := map[string]vehicleRow{}
	for _, v := range f.vehicles {
		out[v.ID] = v
	}
	return out
}

// stolen is Kade's ship in open space, just taken by Mia, who has nothing.
// Kade stands on the station.
func stolen(t *testing.T) (r *travelRig, kade, mia *flyer, thief string) {
	r = newTravelRig(t, MeshOptions{})
	r.character(thiefToken, "Mia", "haven")
	kade, mia = fly(t, r.url, "?mesh=1"), flyAs(t, r.url, "?mesh=1", thiefToken, "Mia")
	r.launch(r.haven, up.Scale(r.haven.mesh.here.Leave-60), up, 40)
	r.aboard(r.haven, thiefToken, 2)
	kade.await(protocol.PhaseArrive, 1)
	mia.await(protocol.PhaseArrive, 1)
	eventually(t, "the arrival is saved", func() bool { _, at, _, arriving := r.owns(ship); return at == "space" && !arriving })
	kade.quiet.Store(true)
	owner, c := r.space.pilot(), r.space.player(thiefToken)
	r.space.mu.Lock()
	thief = c.char
	r.space.freeSeat(owner)
	owner.sat = nil
	r.space.standInSpace(owner)
	c.arrivedAt = time.Time{} // it may cross again at once
	id := c.seatVehicle
	r.space.mu.Unlock()
	mia.send(protocol.EncodeBoard(protocol.Board{VehicleID: id, Seat: 1}))
	eventually(t, "it is the thief's", func() bool { who, _, _, _ := r.owns(ship); return who == thief })
	eventually(t, "its owner hears of it", func() bool {
		kade.mu.Lock()
		defer kade.mu.Unlock()
		return len(kade.taken) == 1 && kade.taken[0].ID == ship && kade.taken[0].By == "Mia" && len(kade.vehicles) == 0
	})
	return r, kade, mia, thief
}

// home flies the stolen ship to Haven's border.
func (r *travelRig) home() {
	r.t.Helper()
	r.launchAs(thiefToken, r.space, offset().Add(up.Scale(r.haven.mesh.here.Enter+30)), up.Scale(-1), 40)
}

// landed checks that the ship is Haven's and the thief's, once, with its hold.
func (r *travelRig) landed(thief string) {
	r.t.Helper()
	eventually(r.t, "the ship is Haven's, saved", func() bool { _, at, _, arriving := r.owns(ship); return at == "haven" && !arriving })
	c := r.haven.player(thiefToken)
	if c == nil {
		r.t.Fatal("the thief is not in Haven")
	}
	r.haven.mu.Lock()
	v := r.haven.vehicles[ship]
	if v == nil || v.ent == nil || v.Owner != thief || len(v.Stacks) != 1 || c.seat != 1 || c.seatVehicle != v.ent.ID {
		r.t.Errorf("in Haven: %+v, the thief in seat %d", v, c.seat)
	}
	r.haven.mu.Unlock()
	r.space.mu.Lock()
	if r.space.vehicles[ship] != nil {
		r.t.Error("it is in space too")
	}
	r.space.mu.Unlock()
	if who, _, hold, _ := r.owns(ship); who != thief || hold != 1 {
		r.t.Errorf("the row is %q's with %d stack(s)", who, hold)
	}
}

func TestStolenShipCrosses(t *testing.T) {
	r, kade, mia, thief := stolen(t)
	r.home()
	mia.await(protocol.PhaseArrive, 2)
	eventually(t, "space let go", func() bool { return r.space.player(thiefToken) == nil })
	r.landed(thief)
	eventually(t, "the thief has it on the list", func() bool { v, ok := mia.list()[ship]; return ok && v.Place == "haven" && v.Entity != 0 })
	if len(kade.list()) != 0 {
		t.Errorf("Kade's list: %+v", kade.list())
	}
}

// The source dies right after the commit, before it hears of it. The owner was
// there, and comes back to where they stood, without the ship.
func TestStolenShipSourceDies(t *testing.T) {
	r, kade, _, thief := stolen(t)
	r.intercept(r.haven, func(next http.Handler, _ http.ResponseWriter, q *http.Request) bool {
		next.ServeHTTP(httptest.NewRecorder(), q)
		crash(r.space.Server)
		panic(http.ErrAbortHandler)
	})
	r.home()
	eventually(t, "the thief is in Haven", func() bool { return r.haven.player(thiefToken) != nil })
	r.space.private.CloseClientConnections()
	r.space = startSector(t, r.st, "space", MeshOptions{})
	r.landed(thief)
	kade.conn.Close()
	back := fly(t, r.url, "?mesh=1")
	eventually(t, "Kade's list", func() bool { return back.list() != nil })
	c := r.space.pilot()
	if c == nil || len(back.list()) != 0 {
		t.Fatalf("Kade is %+v with %+v", c, back.list())
	}
	r.space.mu.Lock()
	defer r.space.mu.Unlock()
	if c.seatVehicle != r.space.loanerOf(c) {
		t.Errorf("Kade sits in seat %d, not in a loaner", c.seat)
	}
}

// The destination dies before its first save.
func TestStolenShipDestinationDies(t *testing.T) {
	r, _, mia, thief := stolen(t)
	r.haven.structWriteMu.Lock() // no save gets through
	r.home()
	mia.await(protocol.PhaseArrive, 2)
	crash(r.haven.Server)
	r.haven.structWriteMu.Unlock()
	r.haven.private.CloseClientConnections()
	r.haven = startSector(t, r.st, "haven", MeshOptions{})
	r.landed(thief)
}

// The same, and everybody aboard is deleted before the next host comes, more
// than an hour later: the ship is nobody's, where it came in, with its hold.
func TestStolenShipCrewDeleted(t *testing.T) {
	r, _, mia, _ := stolen(t)
	r.haven.structWriteMu.Lock()
	r.home()
	mia.await(protocol.PhaseArrive, 2)
	crash(r.haven.Server)
	r.haven.structWriteMu.Unlock()
	r.haven.private.CloseClientConnections()
	ctx := context.Background()
	if err := r.st.DeletePlayer(ctx, thiefToken); err != nil {
		t.Fatal(err)
	}
	if _, err := r.st.DB.Exec(`UPDATE mesh_transfer SET expires_ms = 1, committed_ms = 1`); err != nil {
		t.Fatal(err)
	}
	if err := r.space.mesh.db.Sweep(ctx); err != nil {
		t.Fatal(err)
	}
	if _, _, _, arriving := r.owns(ship); !arriving {
		t.Fatal("somebody saved it")
	}
	r.haven = startSector(t, r.st, "haven", MeshOptions{})
	eventually(t, "it is saved", func() bool { _, _, _, arriving := r.owns(ship); return !arriving })
	who, at, hold, _ := r.owns(ship)
	r.haven.mu.Lock()
	v := r.haven.vehicles[ship]
	if v == nil || v.ent == nil || who != "" || at != "haven" || hold != 1 {
		t.Errorf("%q's in %s with %d stack(s): %+v", who, at, hold, v)
	}
	r.haven.mu.Unlock()
	if err := r.space.mesh.db.Sweep(ctx); err != nil {
		t.Fatal(err)
	}
	var left int
	if r.scan(&left, `SELECT count(*) FROM mesh_transfer`); left != 0 {
		t.Errorf("%d crossing(s) are kept for nobody", left)
	}
}

// A host that runs finds a vehicle whose crossing has nobody left to bring it.
func TestVehicleArrivesWithNobody(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	v := newRow(r.space.reg.Vehicles[sim.ShipID])
	v.Planet, v.State, v.Pos, v.Quat, v.Rev = "space", store.VehicleWorld, [3]float64{3000, 0, 0}, [4]float64{0, 0, 0, 1}, 1
	if err := store.MakeVehicle(context.Background(), r.st.DB, &v); err != nil {
		t.Fatal(err)
	}
	if _, err := r.st.DB.Exec(`INSERT INTO mesh_transfer (id, state, src_host, src_place, src_instance, src_epoch, dst_host, dst_place, dst_instance, dst_epoch, members, expires_ms)
		VALUES ('tr', 'committed', 'a', 'haven', 0, 1, 'b', 'space', 0, 1, '[]', 1)`); err != nil {
		t.Fatal(err)
	}
	if _, err := r.st.DB.Exec(`UPDATE vehicle SET arrival_id = 'tr' WHERE id = $1`, v.ID); err != nil {
		t.Fatal(err)
	}
	eventually(t, "it is there, and saved", func() bool {
		r.space.mu.Lock()
		here := r.space.vehicles[v.ID]
		r.space.mu.Unlock()
		_, _, _, arriving := r.owns(v.ID)
		return here != nil && !arriving
	})
}

// rover puts one of Kade's onto Haven, whoever is there.
func (r *travelRig) rover(id string) *vehicle {
	r.t.Helper()
	var char string
	r.scan(&char, `SELECT character_id FROM player WHERE token = $1`, pilotToken)
	r.haven.mu.Lock()
	defer r.haven.mu.Unlock()
	v := r.haven.newVehicle(r.haven.reg.Vehicles[publicRover])
	delete(r.haven.vehicles, v.ID)
	v.ID, v.Owner, v.OwnerName = id, char, "Kade"
	r.haven.addVehicle(v)
	r.haven.stand(v, 0, sim.Vec{0, 1501, 0}, sim.Quat{0, 0, 0, 1})
	return v
}

// The owner is in space, the vehicles on Haven: all of them are on the list and
// count toward the five, and one that is stolen there is told within 2 s.
func TestVehiclesElsewhere(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	r.character(thiefToken, "Mia", "haven")
	rover := r.rover("rover-1")
	kade := fly(t, r.url, "?mesh=1")
	flyAs(t, r.url, "?mesh=1", thiefToken, "Mia")
	eventually(t, "both on the list", func() bool { return len(kade.list()) == 2 })
	r.launch(r.haven, up.Scale(r.haven.mesh.here.Leave-60), up, 40)
	kade.await(protocol.PhaseArrive, 1)
	kade.mu.Lock()
	kade.lists = 0
	kade.mu.Unlock()
	eventually(t, "a list in space", func() bool { return kade.list() != nil })
	l := kade.list() // the very first one is whole
	if v := l["rover-1"]; len(l) != 2 || v.Place != "haven" || v.Entity != 0 || v.State != store.VehicleWorld || v.Pos == nil || v.Pos[1] < 1400 {
		t.Errorf("the list in space: %+v", l)
	}
	if v := l[ship]; v.Place != "space" || v.Entity == 0 {
		t.Errorf("the ship on it: %+v", v)
	}
	many := func() bool {
		r.space.mu.Lock()
		defer r.space.mu.Unlock()
		for _, c := range r.space.clients {
			return r.space.ownsMany(c)
		}
		return false
	}
	if many() {
		t.Error("two are too many")
	}
	for _, id := range []string{"rover-2", "rover-3", "rover-4"} {
		r.rover(id)
	}
	eventually(t, "five are the limit, wherever they are", many)

	mia := r.haven.player(thiefToken)
	began := time.Now()
	r.haven.mu.Lock()
	r.haven.take(mia, rover)
	r.haven.mu.Unlock()
	eventually(t, "the owner hears of it", func() bool {
		kade.mu.Lock()
		defer kade.mu.Unlock()
		return len(kade.taken) == 1 && kade.taken[0].ID == "rover-1" && len(kade.vehicles) == defs.MaxVehicles-1
	})
	if d := time.Since(began); d > 2*time.Second {
		t.Errorf("after %v", d)
	}
}

// The owner's character is deleted through another host's site: the vehicle is
// nobody's, and no save under way brings the name back.
func TestOwnerDeletedOnAnotherHost(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	v := r.rover("rover-1")
	eventually(t, "it is saved", func() bool {
		var n int
		r.scan(&n, `SELECT count(*) FROM vehicle WHERE id = 'rover-1'`)
		return n == 1
	})
	r.character("tok-other", "Other", "haven") // the rig wants Kade's row at the end
	var other string
	r.scan(&other, `SELECT character_id FROM player WHERE token = 'tok-other'`)
	r.haven.mu.Lock()
	r.haven.setOwner(v, other, "Other")
	r.haven.mu.Unlock()
	eventually(t, "it is Other's", func() bool { who, _, _, _ := r.owns("rover-1"); return who == other })
	if err := r.st.DeletePlayer(context.Background(), "tok-other"); err != nil {
		t.Fatal(err)
	}
	r.haven.mu.Lock()
	for range 3 { // later numbers than the delete's
		v.Rev++
	}
	r.haven.vehicleChanged(v)
	r.haven.mu.Unlock()
	eventually(t, "it is nobody's", func() bool {
		r.haven.mu.Lock()
		who, dirty := v.Owner, v.dirty
		r.haven.mu.Unlock()
		row, _, _, _ := r.owns("rover-1")
		return who == "" && !dirty && row == ""
	})
}

// A character made on the site of another place's host has what SA_START gives.
func TestStartVehiclesElsewhere(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	r.space.reg.StartVehicles = []string{sim.ShipID, publicRover}
	r.character("tok-new", "New", "haven")
	p := store.Player{Token: "tok-new", Name: "New", Planet: "haven"}
	r.scan(&p.CharacterID, `SELECT character_id FROM player WHERE token = 'tok-new'`)
	r.space.StartVehicles(p)
	n := flyAs(t, r.url, "?mesh=1", "tok-new", "New")
	eventually(t, "they stand there", func() bool {
		up := 0
		for _, v := range n.list() {
			if v.State == store.VehicleWorld && v.Entity != 0 && v.Place == "haven" {
				up++
			}
		}
		return up == 3 // with the one every character of this rig has
	})
}

// C271: a break-in on Haven is told within 2 s to the owner and a member of
// their party, who are in space, to nobody twice, and not who it is.
func TestAlarmElsewhere(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	r.character(thiefToken, "Mia", "haven")
	r.character("tok-bo", "Bo", "haven")
	rover := r.rover("rover-1")
	kade, bo := fly(t, r.url, "?mesh=1"), flyAs(t, r.url, "?mesh=1", "tok-bo", "Bo")
	mia := flyAs(t, r.url, "?mesh=1", thiefToken, "Mia")
	r.launch(r.haven, up.Scale(r.haven.mesh.here.Leave-60), up, 40)
	r.aboard(r.haven, "tok-bo", 2)
	kade.await(protocol.PhaseArrive, 1)
	bo.await(protocol.PhaseArrive, 1)
	if err := r.space.mesh.host.JoinParty(context.Background(), r.space.player(pilotToken).char, r.space.player("tok-bo").char); err != nil {
		t.Fatal(err)
	}

	thief := r.haven.player(thiefToken)
	kit, err := sim.NewInstance(r.haven.reg, breachKit, "Mia", "", 50)
	if err != nil {
		t.Fatal(err)
	}
	give(thief, kit)
	r.haven.mu.Lock()
	for id, z := range r.haven.reg.Zones { // no part of Haven is contested today
		z.Security = "contested"
		r.haven.reg.Zones[id] = z
	}
	r.haven.reg.TimeScale = 0.03
	at := sim.Vec(rover.ent.Pos).Add(sim.Vec{2, 0, 0})
	thief.entity.State.Pos = at
	id := rover.ent.ID
	r.haven.mu.Unlock()
	mia.quiet.Store(true)
	began := time.Now()
	res := r.haven.breachCmd(thief, protocol.Cmd{Opcode: protocol.OpVehicleBreach, Data: []byte(fmt.Sprintf(`{"vehicle":%d,"uid":%d}`, id, kit.UID))})
	if res.Status != protocol.StatusOK {
		t.Fatalf("breaking in: %d %s", res.Status, res.Data)
	}
	heard := func(f *flyer) []alarm {
		f.mu.Lock()
		defer f.mu.Unlock()
		return append([]alarm(nil), f.alarms...)
	}
	for name, f := range map[string]*flyer{"the owner": kade, "their party": bo} {
		eventually(t, name+" hears of it", func() bool { return len(heard(f)) > 0 })
		if d := time.Since(began); d > 2*time.Second {
			t.Errorf("%s after %v", name, d)
		}
		eventually(t, name+" hears how it ends", func() bool {
			l := heard(f)
			return l[len(l)-1].State == alarmOpened || l[len(l)-1].State == alarmFailed
		})
		for _, a := range heard(f) {
			if a.ID != "rover-1" || a.Def != publicRover || a.Place != "haven" || a.Owner != "Kade" || a.Pos == nil || a.Entity != 0 {
				t.Errorf("%s is told %+v", name, a)
			}
		}
		if l := heard(f); len(l) > 2 {
			t.Errorf("%s is told %d times", name, len(l))
		}
	}
	for _, a := range heard(mia) {
		if a.ID != "" || a.Pos != nil || a.Owner != "" {
			t.Errorf("the thief is told %+v", a)
		}
	}
}
