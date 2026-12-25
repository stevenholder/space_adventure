package server

import (
	"testing"
	"time"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/rate"
	"space-adventure/server/internal/sim"
)

// TestEveryCmdIsLimited: with its budget used up a client gets nothing done,
// whatever the opcode, one that is not there yet included. The client has no
// body: a cmd that got past the limit would panic.
func TestEveryCmdIsLimited(t *testing.T) {
	s := &Server{}
	now := time.Now()
	for op := uint16(0); op < 0x80; op++ {
		c := &client{rate: rate.New(0, 0, now), chatRate: rate.New(0, 0, now)}
		res := s.doCmd(c, protocol.Cmd{Seq: 7, Opcode: op, Data: []byte(`{}`)})
		if res.Status != protocol.StatusRateLimited || res.Seq != 7 || res.Opcode != op {
			t.Errorf("op %#x: %+v", op, res)
		}
	}
}

// TestGesturesHaveABudget: what one player does over and over reaches the
// others no faster than the cmd budget, and a seat is part of it.
func TestGesturesHaveABudget(t *testing.T) {
	srv, url := newTestServer(t)
	a, id := joinClient(t, url, "waver")
	rover := roverOf(t, srv)
	teleportNear(srv, id, sim.Vec(rover.Pos), 3)
	seat := protocol.EncodeBoard(protocol.Board{VehicleID: rover.ID, Seat: 1})
	const tries = 60
	from := time.Now()
	for i := range tries {
		a.sendFrame(t, protocol.EncodeCmd(protocol.Cmd{Seq: uint16(i), Opcode: protocol.OpEmote, Data: []byte(`{"id":"yes"}`)}))
	}
	a.sendFrame(t, seat)
	done := 0
	for range tries {
		r, err := protocol.ParseCmdResult(a.nextOf(t, protocol.MsgCmdResult))
		if err != nil {
			t.Fatal(err)
		}
		switch r.Status {
		case protocol.StatusOK:
			done++
		case protocol.StatusRateLimited:
		default:
			t.Fatalf("status %d %s", r.Status, r.Data)
		}
	}
	if most := cmdRateBurst + cmdRateHz*time.Since(from).Seconds(); float64(done) > most || done < cmdRateBurst {
		t.Errorf("%d of %d gestures, want %v to %.1f", done, tries, cmdRateBurst, most)
	}
	if r := seatResult(t, a); r.Result != protocol.SeatInvalid || r.EntityID != rover.ID {
		t.Errorf("a seat past the budget: %+v", r)
	}
	time.Sleep(300 * time.Millisecond)
	a.sendFrame(t, seat)
	if r := seatResult(t, a); r.Result != protocol.SeatGranted {
		t.Errorf("a seat after a pause: %+v", r)
	}
}

// TestFrameBudget: a line that delivers ten seconds at once is fine; one that
// sends without end is closed.
func TestFrameBudget(t *testing.T) {
	_, url := newTestServer(t)
	a, _ := joinClient(t, url, "pinger")
	ping := protocol.EncodePing(protocol.Ping{TSMs: 1})
	for range 600 {
		a.sendFrame(t, ping)
		a.nextOf(t, protocol.MsgPong)
	}
	go func() {
		for a.conn.WriteMessage(2, ping) == nil {
		}
	}()
	a.conn.SetReadDeadline(time.Now().Add(testTimeout))
	for {
		if _, _, err := a.conn.ReadMessage(); err != nil {
			if n, ok := err.(interface{ Timeout() bool }); ok && n.Timeout() {
				t.Fatal("still open")
			}
			return
		}
	}
}
