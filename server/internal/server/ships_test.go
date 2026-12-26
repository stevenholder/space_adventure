package server

import (
	"fmt"
	"slices"
	"testing"
	"time"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
)

func shipsInWorld(s *Server) []*sim.Ent {
	s.mu.Lock()
	defer s.mu.Unlock()
	var out []*sim.Ent
	for _, e := range s.worldEnts {
		if sh, ok := e.Data.(*sim.ShipState); ok && !sh.Rail {
			out = append(out, e)
		}
	}
	return out
}

// waitShips polls until n ships are in the worldEnts cache.
func waitShips(t *testing.T, s *Server, n int) []*sim.Ent {
	t.Helper()
	deadline := time.Now().Add(2 * time.Second)
	for time.Now().Before(deadline) {
		if ships := shipsInWorld(s); len(ships) == n {
			return ships
		}
		time.Sleep(20 * time.Millisecond)
	}
	ships := shipsInWorld(s)
	t.Fatalf("%d ships in world, want %d", len(ships), n)
	return ships
}

// aimAt points the player's look at a world position (the shop cmd's
// interaction re-check is eye-to-eye WITH the look cone, so a buyer must
// actually face the shopkeeper).
func aimAt(t *testing.T, s *Server, ws *wsClient, id uint32, target sim.Vec) {
	t.Helper()
	c := published(s, id)
	s.mu.Lock()
	me := c.entity.State.Pos
	s.mu.Unlock()
	d := target.Sub(me)
	l := d.Len()
	if l < 1e-9 {
		return
	}
	look := d.Scale(1 / l)
	ws.sendFrame(t, protocol.EncodeInput(protocol.Input{
		LookDir: [3]float32{float32(look[0]), float32(look[1]), float32(look[2])}, Seq: 999,
	}))
	time.Sleep(120 * time.Millisecond) // two ticks: input applied, look live
}

func sendCmd(t *testing.T, ws *wsClient, seq uint16, opcode uint16, body string) protocol.CmdResult {
	t.Helper()
	ws.sendFrame(t, protocol.EncodeCmd(protocol.Cmd{Seq: seq, Opcode: opcode, Data: []byte(body)}))
	r, err := protocol.ParseCmdResult(ws.nextOf(t, protocol.MsgCmdResult))
	if err != nil {
		t.Fatal(err)
	}
	return r
}

// After a restart everybody comes back at once: more ships than the row has
// slots, all in one tick. Each gets ground of its own and stays there.
func TestManyShipsPark(t *testing.T) {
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
	was := map[uint32]sim.Vec{}
	s.mu.Lock()
	for id, e := range s.world.Ents {
		if v := s.vehicleOf(e); v != nil && !v.temp && v.Def == sim.ShipID {
			was[id] = sim.Vec(e.Pos)
		}
	}
	s.mu.Unlock()
	if len(was) != n {
		t.Fatalf("%d ships parked", len(was))
	}
	s.mu.Lock()
	s.ferries.clock = func() float64 { return 240000 + 176 + float64(s.tickNo)*sim.DT } // the station's shuttle comes in
	s.mu.Unlock()
	for range 200 {
		s.tick()
	}
	ships := slices.DeleteFunc(shipsInWorld(s), func(e *sim.Ent) bool { _, ok := was[e.ID]; return !ok }) // not the station's loaner
	if len(ships) != n {
		t.Fatalf("%d ships", len(ships))
	}
	for i, a := range ships {
		if d := sim.Vec(a.Pos).Sub(was[a.ID]).Len(); d > 1 {
			t.Errorf("ship %d moved %.1f m", a.ID, d)
		}
		for _, b := range ships[:i] {
			if d := sim.Vec(a.Pos).Sub(sim.Vec(b.Pos)).Len(); d < 6 {
				t.Errorf("ships %d and %d are %.1f m apart", a.ID, b.ID, d)
			}
		}
	}
}

// A ship pilot's input is read as flight fields and actually flies the
// ship — mode by occupancy and kind, not by the byte.
func TestPilotInputFliesShip(t *testing.T) {
	s, url := newTestServer(t)
	a := dialWS(t, url)
	aID := joinSeat(t, a, "pilot")

	bring(s, published(s, aID), sim.ShipID)
	ship := waitShips(t, s, 1)[0]
	teleportNear(s, aID, sim.Vec(ship.Pos), 3)

	a.sendFrame(t, protocol.EncodeBoard(protocol.Board{VehicleID: ship.ID, Seat: 1}))
	if r := seatResult(t, a); r.Result != protocol.SeatGranted {
		t.Fatalf("board: %d", r.Result)
	}

	start := sim.Vec(ship.Pos)
	// The last input from on foot, a look along +Z, is no lift.
	for seq := uint16(1); seq <= 10; seq++ {
		a.sendFrame(t, protocol.EncodeInput(protocol.Input{MoveX: 1, LookDir: [3]float32{0, 0, 1}, Seq: seq}))
		rowOf(t, a, ship.ID)
	}
	s.mu.Lock()
	lay := sim.Vec(ship.Pos).Sub(start).Len()
	s.mu.Unlock()
	if lay > 0.05 {
		t.Fatalf("ship moved %.2f m by its pilot's last step on foot", lay)
	}
	// Mode 1: v = [thrust, roll, yaw_rate, pitch_rate, lift]; nose-up + thrust.
	for seq := uint16(11); seq <= 70; seq++ {
		a.sendFrame(t, protocol.EncodeInput(protocol.Input{
			MoveX: 1, LookDir: [3]float32{0, 2, 0}, Seq: seq, Mode: 1,
		}))
		rowOf(t, a, ship.ID)
	}
	s.mu.Lock()
	moved := sim.Vec(ship.Pos).Sub(start).Len()
	s.mu.Unlock()
	if moved < 2 {
		t.Fatalf("ship moved %.2f m under pilot input, want > 2", moved)
	}
}
