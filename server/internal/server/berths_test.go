package server

import (
	"testing"
	"time"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
)

const canWait = "?mesh=1&queue=1"

// fill keeps n seats of x's place taken until the returned func.
func (x *sector) fill(n int) (free func()) {
	x.mu.Lock()
	defer x.mu.Unlock()
	x.mesh.expect["filler"] = &expected{chars: make([]string, n), until: time.Now().Add(time.Hour)}
	return func() {
		x.mu.Lock()
		defer x.mu.Unlock()
		delete(x.mesh.expect, "filler")
	}
}

// askNow makes a ship that waits ask at once, not in five seconds.
func (x *sector) askNow(token string) {
	c := x.player(token)
	x.mu.Lock()
	defer x.mu.Unlock()
	if t := x.mesh.trips[c.seatVehicle]; t != nil {
		t.asked = time.Time{}
	}
}

// hover stops a ship where it is.
func (x *sector) hover(token string, at sim.Vec) {
	c := x.player(token)
	x.mu.Lock()
	defer x.mu.Unlock()
	e, _ := x.vehicleByID(c.seatVehicle)
	e.Pos, e.Vel = [3]float64(at), [3]float64{}
}

// inLine waits until the last thing f heard of the line is this.
func (f *flyer) inLine(place string, position, of int) (q protocol.Queue) {
	f.t.Helper()
	want := protocol.Queue{For: protocol.QueueArrival, Place: place, Position: position, Of: of}
	for end := time.Now().Add(15 * time.Second); time.Now().Before(end); time.Sleep(5 * time.Millisecond) {
		f.mu.Lock()
		if n := len(f.line); n > 0 {
			q = f.line[n-1]
		}
		f.mu.Unlock()
		if got := q; got.For != "" {
			if got.Seconds = 0; got == want {
				return q
			}
		}
	}
	f.t.Fatalf("%+v, want %+v", q, want)
	return q
}

// Two ships want into a full place. They wait near the border, wherever they
// are heading; the first gets its turn, a minute to come, and crosses; the
// second moves up. One whose pilot gets up is out, and one that lands or flies off.
func TestArrivalLine(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	r.character("tok-wren", "Wren", "haven")
	r.limitAll(`{"places": {"space": {"cap": 1, "reserve": 0}}}`)
	free := r.space.fill(1)
	f, w := fly(t, r.url, canWait), flyAs(t, r.url, canWait, "tok-wren", "Wren")
	near := r.haven.mesh.here.Leave - 100
	r.launch(r.haven, up.Scale(near), up, 40)
	f.inLine("space", 1, 1)
	r.launchAs("tok-wren", r.haven, sim.Vec{near, 0, 0}, sim.Vec{1, 0, 0}, 40)
	w.inLine("space", 2, 2)
	r.haven.hover(pilotToken, up.Scale(near-500))
	r.haven.hover("tok-wren", sim.Vec{near - 500, 0, 0})
	r.haven.askNow(pilotToken)
	f.inLine("space", 1, 2)

	free()
	r.haven.askNow("tok-wren") // there is room, but it is not its turn
	time.Sleep(300 * time.Millisecond)
	w.inLine("space", 2, 2)
	r.haven.askNow(pilotToken)
	if q := f.inLine("space", 0, 0); q.Seconds != 60 {
		t.Errorf("its turn comes with %d seconds", q.Seconds)
	}
	f.await(protocol.PhaseApproach, 1)
	r.haven.askNow("tok-wren")
	w.inLine("space", 1, 1) // what is kept for the first is no room for it
	time.Sleep(time.Second)
	r.haven.mu.Lock()
	kept := len(r.haven.mesh.trips) == 2 // it hovers, and has its minute
	r.haven.mu.Unlock()
	if !kept {
		t.Error("the room was given back while the ship may still come")
	}
	r.launch(r.haven, up.Scale(near), up, 40)
	f.await(protocol.PhaseArrive, 1)
	r.haven.askNow("tok-wren")
	w.inLine("space", 1, 1)

	c := r.haven.player("tok-wren")
	r.haven.mu.Lock()
	r.haven.freeSeat(c) // out of the pilot's seat
	r.haven.mu.Unlock()
	w.inLine("space", 0, 0)

	for _, x := range []struct {
		trip     trip
		gap      float64
		grounded bool
		want     bool
	}{
		{trip{waits: true}, 4900, false, true},
		{trip{waits: true}, 5100, false, false},
		{trip{waits: true}, 100, true, false},
		{trip{called: time.Now().Add(-50 * time.Second)}, 4900, false, true},
		{trip{called: time.Now().Add(-70 * time.Second)}, 4900, false, false},
		{trip{}, 100, false, false},
	} {
		if got := x.trip.stays(&sim.ShipState{Grounded: x.grounded}, x.gap); got != x.want {
			t.Errorf("%+v at %.0f m, grounded %v: stays %v", x.trip, x.gap, x.grounded, got)
		}
	}
}

// Its turn came and it did not: the next one has it.
func TestArrivalTurnMissed(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	r.character("tok-wren", "Wren", "haven")
	r.limitAll(`{"places": {"space": {"cap": 1, "reserve": 0}}}`)
	free := r.space.fill(1)
	f, w := fly(t, r.url, canWait), flyAs(t, r.url, canWait, "tok-wren", "Wren")
	near := r.haven.mesh.here.Leave - 100
	r.launch(r.haven, up.Scale(near), up, 40)
	f.inLine("space", 1, 1)
	r.launchAs("tok-wren", r.haven, sim.Vec{near, 0, 0}, sim.Vec{1, 0, 0}, 40)
	w.inLine("space", 2, 2)
	r.haven.hover(pilotToken, up.Scale(near-500))
	r.haven.hover("tok-wren", sim.Vec{near - 500, 0, 0})
	free()
	r.haven.askNow(pilotToken)
	f.await(protocol.PhaseApproach, 1)
	c := r.haven.pilot()
	r.haven.mu.Lock()
	r.haven.mesh.trips[c.seatVehicle].called = time.Now().Add(-berthHold)
	r.haven.mu.Unlock()
	f.await(protocol.PhaseCancel, 1)
	eventually(t, "the room is free", func() bool {
		r.space.mu.Lock()
		defer r.space.mu.Unlock()
		return len(r.space.mesh.expect) == 0
	})
	r.haven.askNow("tok-wren")
	w.await(protocol.PhaseApproach, 1)
}

// The rules of the line itself: a crew waits for room for all of it and holds
// up those behind, one that can never fit does not, who is not heard of is out,
// and a login does not take what a ship waits for.
func TestBerths(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	r.character("tok-a", "Anna", "haven")
	r.limitAll(`{"places": {"haven": {"cap": 6, "reserve": 1}}}`)
	x := r.haven
	free := x.fill(3)
	ask := func(ship string, n int) meshAnswer {
		x.mu.Lock()
		defer x.mu.Unlock()
		return x.inLine(ship, n, false)
	}
	want := func(what string, a meshAnswer, position, of int) {
		t.Helper()
		if a.Position != position || a.Of != of {
			t.Errorf("%s: %+v, want %d of %d", what, a, position, of)
		}
	}
	want("a crew of four, with room for two", ask("a/1", 4), 1, 1)
	want("one alone behind it", ask("b/1", 1), 2, 2)
	want("a crew that never fits", ask("c/1", 6), 0, 0)
	want("the crew again", ask("a/1", 4), 1, 2)
	a := r.wait("tok-a")
	a.wantQueue("place", "haven", 1, 1) // the reserve and more is free
	if _, err := r.st.DB.Exec(`UPDATE player SET played_ms = $1 WHERE token = 'tok-a'`, time.Now().UnixMilli()); err != nil {
		t.Fatal(err)
	}
	b := r.wait("tok-a")
	b.wantQueue("place", "haven", 1, 1) // it keeps the place it had, as an ordinary player
	b.conn.Close()
	x.mu.Lock()
	x.mesh.line[0].heard = time.Now().Add(-berthForget - time.Second)
	x.mu.Unlock()
	if got := ask("b/1", 1); got.Reason != "" {
		t.Errorf("the crew was not heard of, and the next one still waits: %+v", got)
	}
	free()
}
