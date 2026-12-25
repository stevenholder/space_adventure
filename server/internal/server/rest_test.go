package server

import (
	"fmt"
	"testing"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// Parked ships rest, and do not when something happens to them: one of them is
// put in the air, what one stands on goes, another vehicle comes close.
func TestParkedShipsRest(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	defer s.CloseAll()
	const n = 40
	for i := range n {
		s.mu.Lock()
		s.park(owned(s, sim.ShipID, fmt.Sprintf("owner %d", i), ""), nil)
		s.mu.Unlock()
	}
	resting := func() (n int) {
		for _, e := range shipsInWorld(s) {
			if s.rests(e) {
				n++
			}
		}
		return n
	}
	ticks := func(n int) {
		for range n {
			s.tick()
		}
	}
	ticks(8 * sim.TickHz)
	s.moving = nil // no shuttle now
	if got := resting(); got < n-5 {
		t.Fatalf("%d of %d parked ships rest", got, n)
	}

	ships := shipsInWorld(s)
	under, over := ships[0], ships[1]
	up := terrain.Normalize(under.Pos)
	ground := sim.Vec(over.Pos).Len()
	over.Pos = [3]float64(sim.Vec(over.Pos).Add(terrain.Normalize(over.Pos).Scale(3)))
	ticks(1)
	if s.rests(over) {
		t.Fatal("a ship in the air rests")
	}
	ticks(4 * sim.TickHz)
	if h := sim.Vec(over.Pos).Len() - ground; h > 0.1 || over.Flags&protocol.FlagGrounded == 0 {
		t.Fatalf("it fell to %.2f m over where it stood", h)
	}

	// On the other one's back, until that is towed.
	over.Pos, over.Quat, over.Vel = [3]float64(sim.Vec(under.Pos).Add(up.Scale(6))), under.Quat, [3]float64{}
	ticks(10 * sim.TickHz)
	stood := sim.Vec(over.Pos).Len()
	if low := sim.Vec(under.Pos).Len(); stood < low+1 {
		t.Fatalf("it is %.2f m over the one it stands on", stood-low)
	}
	s.mu.Lock()
	s.leaveWorld(s.vehicleOf(under), "towed")
	s.mu.Unlock()
	ticks(4 * sim.TickHz)
	if fell := stood - sim.Vec(over.Pos).Len(); fell < 1 {
		t.Fatalf("it fell %.2f m when the ship under it went", fell)
	}

	// A ship that moves wakes those around it.
	ticks(3 * sim.TickHz)
	a := shipsInWorld(s)[5]
	s.moving = []ball{{sim.Vec(a.Pos).Add(sim.Vec{8, 0, 0}), 5}}
	if s.rests(a) {
		t.Fatal("a ship rests beside one that moves")
	}
}
