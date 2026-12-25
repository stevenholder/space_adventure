package server

import (
	"context"
	"slices"
	"time"

	"space-adventure/server/internal/limits"
	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
)

// The line of ships that want into this host's place while it is full
// (docs/PLAYER-LIMITS.md "Arriving at a full place"), and what the host they
// are in does about it. Nobody overtakes: a crew waits until there is room for
// all of it, and the ships behind wait with it.

const (
	berthNear   = 5000.0           // metres from the border within which a ship keeps its place in the line
	berthForget = 15 * time.Second // a ship not heard of for so long is out of it
	berthHold   = time.Minute      // for a ship whose turn it is to come
)

// berth is a ship's place in the line.
type berth struct {
	ship         string // the host it is in, and its number there
	since, heard time.Time
}

// inLine is what a ship with n aboard is told: that there is room, or where it
// stands. whole as in hasRoom. Under s.mu.
func (s *Server) inLine(ship string, n int, whole bool) meshAnswer {
	room := s.mesh.limits.Now().Place(s.mesh.place.ID)
	if !whole {
		room.Cap -= room.Reserve
	}
	now := time.Now()
	s.forgetBerths(now)
	i := slices.IndexFunc(s.mesh.line, func(b *berth) bool { return b.ship == ship })
	if n > room.Cap {
		return meshAnswer{Reason: refusedFull} // it would hold up the others for ever
	}
	at := i
	if i < 0 {
		at = len(s.mesh.line)
	}
	if at == 0 && s.hasRoom(n, whole) {
		if i == 0 {
			waited := now.Sub(s.mesh.line[0].since)
			s.mesh.line = slices.Delete(s.mesh.line, 0, 1)
			s.mesh.pace = append(s.mesh.pace, now)
			limits.Waited.Observe(waited.Seconds())
			s.berthsEnd("in", 1)
		}
		return meshAnswer{}
	}
	if i < 0 {
		s.mesh.line = append(s.mesh.line, &berth{ship: ship, since: now})
		s.berthsEnd("", 0)
	}
	s.mesh.line[at].heard = now
	return meshAnswer{Reason: refusedFull, Position: at + 1, Of: len(s.mesh.line), Seconds: s.mesh.pace.Wait(at+1, now)}
}

// forgetBerths takes out the ships that were not heard of. Under s.mu.
func (s *Server) forgetBerths(now time.Time) {
	n := len(s.mesh.line)
	s.mesh.line = slices.DeleteFunc(s.mesh.line, func(b *berth) bool { return now.Sub(b.heard) > berthForget })
	if n -= len(s.mesh.line); n > 0 {
		s.berthsEnd("lost", n)
	}
}

func (s *Server) berthsEnd(how string, n int) {
	if n > 0 {
		limits.LineEnds.WithLabelValues(how).Add(float64(n))
	}
	limits.Waiting.WithLabelValues(protocol.QueueArrival).Set(float64(len(s.mesh.line)))
}

// ---- where the ship is ----------------------------------------------------

// stays is whether a ship that waits, or whose turn it is, is near enough to
// the border to go on with that, wherever it is heading.
func (t *trip) stays(v *sim.ShipState, gap float64) bool {
	return (t.waits || !t.called.IsZero() && time.Since(t.called) < berthHold) && gap <= berthNear && !v.Grounded
}

// tellLine tells everyone aboard who asked for it where the ship stands: a is
// what the place beyond said, or nothing for that the waiting is over.
func (t *trip) tellLine(a meshAnswer) {
	f := protocol.EncodeQueue(protocol.Queue{For: protocol.QueueArrival, Place: t.to.ID, Position: a.Position, Of: a.Of, Seconds: a.Seconds})
	for _, c := range t.crew {
		if l := c.link.Load(); l != nil && l.queue {
			c.send(msg{data: f})
		}
	}
}

// answered is what the place beyond said about a ship that is not refused for
// another reason. Under s.mu.
func (t *trip) answered(a meshAnswer) {
	switch {
	case a.Position > 0:
		t.waits = true
		t.tellLine(a)
	case a.Reason == "" && t.waits: // its turn
		t.waits, t.called = false, time.Now()
		t.tellLine(meshAnswer{Seconds: int(berthHold.Seconds())})
	}
}

// meshAnswer is what a host says to a call: yes, or why not. With the reason
// full, where the ship stands in the line, if it can wait.
type meshAnswer struct {
	Reason   string `json:"reason"`
	Position int    `json:"position,omitempty"`
	Of       int    `json:"of,omitempty"`
	Seconds  int    `json:"seconds,omitempty"`
}

// whyNot makes an answer of a reason.
func whyNot(do func(context.Context, *mesh.Call) (string, error)) func(context.Context, *mesh.Call) (meshAnswer, error) {
	return func(ctx context.Context, call *mesh.Call) (meshAnswer, error) {
		reason, err := do(ctx, call)
		return meshAnswer{Reason: reason}, err
	}
}
