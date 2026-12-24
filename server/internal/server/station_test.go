package server

import (
	"testing"
	"time"

	"github.com/gorilla/websocket"

	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// The station in space (docs/SERVER-MESH.md "The station"): land, step out,
// come back to it after a break, on another host too, and leave again.
func TestHavenStation(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	f := fly(t, r.url, "?mesh=1")
	r.launch(r.haven, up.Scale(2830), up, 40)
	f.await(protocol.PhaseArrive, 1)
	rest := func(f *flyer) { // hands off the stick: the last input holds
		f.quiet.Store(true)
		time.Sleep(60 * time.Millisecond)
		f.mu.Lock()
		f.seq++
		seq := f.seq
		f.mu.Unlock()
		f.send(protocol.EncodeInput(protocol.Input{Seq: seq, Mode: 1}))
	}
	rest(f)
	deck := sim.Vec(r.space.station.Pos)

	look := func(read func(c *client) bool) func() bool {
		return func() bool {
			c := r.space.pilot()
			if c == nil {
				return false
			}
			r.space.mu.Lock()
			defer r.space.mu.Unlock()
			return read(c)
		}
	}
	onFoot := look(func(c *client) bool {
		return c.seat == 0 && c.entity.State.Grounded && r.space.terrain.At(c.entity.State.Pos).Deck != nil
	})

	// Nobody steps out into nothing, and nobody out of a ship that still flies.
	f.send(protocol.EncodeDisembark())
	time.Sleep(200 * time.Millisecond)
	if onFoot() {
		t.Fatal("stepped out into open space")
	}

	r.launch(r.space, deck.Add(sim.Vec{0, 3, 30}), sim.Vec{0, 0, -1}, 12)
	eventually(t, "the ship lands", look(func(c *client) bool {
		e, _ := r.space.vehicleByID(c.seatVehicle)
		return e != nil && e.Flags&protocol.FlagGrounded != 0 && sim.Vec(e.Vel).Len() < 0.01
	}))
	f.send(protocol.EncodeDisembark())
	eventually(t, "the pilot stands on the deck", onFoot)
	if !r.space.safeAt([3]float64(deck)) {
		t.Error("the deck is not safe")
	}

	// Whoever gets off it anyway is brought back, and so are the dead.
	look(func(c *client) bool { c.entity.State.Pos = deck.Add(sim.Vec{0, -300, 0}); return true })()
	eventually(t, "brought back", onFoot)
	look(func(c *client) bool { c.vitals.Health, c.vitals.DeadTicks = 0, 2; return true })()
	eventually(t, "alive on the deck", func() bool {
		return onFoot() && look(func(c *client) bool { return c.vitals.Health > 0 })()
	})

	quit := func(f *flyer) sim.Vec {
		var at sim.Vec
		look(func(c *client) bool {
			c.entity.State.Pos = deck.Add(sim.Vec{12, 0, -14})
			at = c.entity.State.Pos
			return true
		})()
		time.Sleep(200 * time.Millisecond)
		f.conn.WriteControl(websocket.CloseMessage, websocket.FormatCloseMessage(websocket.CloseNormalClosure, ""), time.Now().Add(time.Second))
		return at
	}
	back := func(at sim.Vec) *flyer {
		t.Helper()
		g := fly(t, r.url, "?mesh=1")
		rest(g)
		eventually(t, "back on foot", onFoot)
		look(func(c *client) bool {
			if d := c.entity.State.Pos.Sub(at).Len(); d > 1.5 {
				t.Errorf("came back %.1f m from where it stood", d)
			}
			ship := r.space.shipOf(pilotToken)
			if ship == nil || r.space.terrain.At(ship.Pos).Deck == nil || ship.Flags&protocol.FlagGrounded == 0 {
				t.Errorf("no way home: %+v", ship)
			}
			return true
		})()
		return g
	}

	// The ship is swept away with its owner, and is there again.
	r.space.streamStay, r.space.mesh.stay = 100*time.Millisecond, 100*time.Millisecond
	at := quit(f)
	eventually(t, "the deck is empty", func() bool {
		r.space.mu.Lock()
		defer r.space.mu.Unlock()
		return len(r.space.clients) == 0 && len(r.space.world.Ents) == 0
	})
	f = back(at)

	// Another host takes the place over and knows as much.
	at = quit(f)
	r.space.CloseAll()
	r.space = startSector(t, r.st, "space", MeshOptions{})
	f = back(at)

	// Home again.
	r.launch(r.space, up.Scale(2830), up.Scale(-1), 40)
	f.await(protocol.PhaseArrive, 1)
	if p := r.place(); p != "haven" {
		t.Errorf("home is %s", p)
	}
}

// Somebody without a pad to come back to joins in a ship, not on foot.
func TestHavenStationFull(t *testing.T) {
	s, err := NewSpace()
	if err != nil {
		t.Fatal(err)
	}
	s.mesh = &meshState{place: mesh.Place{ID: "space"}, here: s.reg.PlaceByID("space")}
	n := 0
	for s.parkShip(string(rune('a'+n)), "") {
		n++
	}
	if n != len(s.station.Pads) {
		t.Errorf("%d ships on %d pads", n, len(s.station.Pads))
	}
	c := &client{entity: &entity{ID: 1, Name: "Kade"}}
	c.taken = &mesh.Taken{Safe: &mesh.SafePlace{Place: "space", Pos: s.station.Pos, Foot: true}}
	c.ident = &identity{token: "kade"}
	if s.standInStation(c) {
		t.Error("left on foot without a ship")
	}
	s.boardInSpace(c)
	if c.seat != 1 || s.terrain.At(terrain.Vec(c.shipPos)).Deck != nil {
		t.Errorf("seat %d at %v", c.seat, c.shipPos)
	}
}
