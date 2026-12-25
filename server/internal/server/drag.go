// Incapacitated, grab and drag (docs/MOVES.md): the last part of a bleed is
// past crawling, and anybody may take hold of a downed player and pull them
// along the ground.
package server

import (
	"slices"
	"time"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// Defaults, open to review.
const (
	incapBleed = 20.0 // s of bleed left from which a downed player no longer crawls
	grabReach  = 2.0  // m, feet to feet
	dragHold   = 1.0  // m: the body follows at this distance
	dragBreak  = 2.5  // m: the hold is lost
	dragPull   = 3.0  // m/s: the fastest a body is pulled, as it catches up
)

// incapacitated: down, and too far gone to crawl. Caller holds srv.mu.
func (c *client) incapacitated() bool {
	return c.vitals.Downed() && c.vitals.BleedTicks <= int(incapBleed*sim.TickHz)
}

func dragFrame(c *client) []byte {
	target := uint32(0)
	if c.drags != nil {
		target = c.drags.entity.ID
	}
	return protocol.EncodeEvent(protocol.Event{EntityID: c.entity.ID, EventID: protocol.EventDrag, Data: appendU32(nil, target)})
}

// draggingRefusal is the cmd gate of somebody whose hands are full.
func (s *Server) draggingRefusal(c *client, req protocol.Cmd) (protocol.CmdResult, bool) {
	s.mu.Lock()
	dragging := c.drags != nil
	s.mu.Unlock()
	switch req.Opcode {
	case protocol.OpGrab, protocol.OpLetGo:
		dragging = false // they answer themselves
	case protocol.OpWield:
	default:
		dragging = dragging && !downedAllowed[req.Opcode]
	}
	return protocol.CmdResult{Seq: req.Seq, Opcode: req.Opcode, Status: protocol.StatusRefused,
		Data: encodeJSON(map[string]string{"reason": "dragging"})}, dragging
}

// dragCmd is OpGrab and OpLetGo. A downed body has been refused before
// (downedRefusal). s.mu is NOT held.
func (s *Server) dragCmd(c *client, req protocol.Cmd) protocol.CmdResult {
	res := protocol.CmdResult{Seq: req.Seq, Opcode: req.Opcode, Status: protocol.StatusRefused}
	refuse := func(reason string) protocol.CmdResult {
		res.Data = encodeJSON(map[string]string{"reason": reason})
		return res
	}
	if !c.rate.allow(time.Now()) {
		res.Status = protocol.StatusRateLimited
		return res
	}
	var body struct {
		Target uint32 `json:"target"`
	}
	if len(req.Data) > 0 && !decodeStrict(req.Data, &body) {
		res.Status = protocol.StatusMalformed
		return res
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if req.Opcode == protocol.OpLetGo {
		s.endDrag(c)
		res.Status, res.Data = protocol.StatusOK, []byte("{}")
		return res
	}
	pos, held, found, downed := s.downedTarget(body.Target)
	switch {
	case c.vitals.Dead():
		return refuse("dead")
	case c.seat != 0 || c.drags != nil || s.channelling(c):
		return refuse("busy")
	case body.Target == c.entity.ID:
		return refuse("self")
	case !found:
		res.Status = protocol.StatusNotFound
		return res
	case !downed:
		return refuse("not_downed")
	case held == nil:
		return refuse("wrong_target")
	case vecDist(pos, [3]float64(c.entity.State.Pos)) > grabReach:
		return refuse("out_of_range")
	case held.heldBy != nil:
		return refuse("taken")
	}
	c.drags, held.heldBy = held, c
	c.entity.State.EndMove()
	s.broadcast(dragFrame(c))
	res.Status, res.Data = protocol.StatusOK, encodeJSON(map[string]uint32{"target": body.Target})
	return res
}

// endDrag is c letting go of whom it drags; nothing if it drags nobody (or is
// nil). Caller holds s.mu.
func (s *Server) endDrag(c *client) {
	if c == nil || c.drags == nil {
		return
	}
	c.drags.heldBy = nil
	c.drags = nil
	s.broadcast(dragFrame(c))
}

// stepDrags moves every held body after its dragger, through the ground and
// the solid things any body meets but not through the players, and ends the
// holds that are over. Caller holds s.mu.
func (s *Server) stepDrags(tick uint32) {
	for _, a := range s.list {
		b := a.drags
		if b == nil {
			continue
		}
		before := b.entity.State
		off := a.entity.State.Pos.Sub(before.Pos)
		if a.vitals.Downed() || a.vitals.Dead() || a.seat != 0 || !b.vitals.Downed() || off.Len() > dragBreak {
			s.endDrag(a) // it lies where it is until its own next tick
		} else {
			s.pull(b, off)
			if s.safeAt([3]float64(before.Pos)) && !s.safeAt([3]float64(b.entity.State.Pos)) && !slices.Contains(s.partyMembers(a), b) {
				b.entity.State = before // out of a safe zone only by their own party
				s.endDrag(a)
			}
		}
		state := &b.entity.State
		s.history.RecordBody(tick, b.entity.ID, [3]float64(state.Pos), [3]float64(terrain.Normalize(state.Pos)),
			state.HitHeight(s.reg.Entities["player"].Hitbox.Height), state.EyeHeight())
	}
}

// pull moves held body b one tick; off is from it to who drags it. It faces
// away from them, so its head is at their hands.
func (s *Server) pull(b *client, off sim.Vec) {
	b.crawled = false // on its back
	state := &b.entity.State
	in := sim.Input{Load: sim.LoadHeld, Look: off.Scale(-1), Colliders: s.collidersNear(b.entity.ID, state.Pos)}
	up := terrain.Normalize(state.Pos)
	over := off.Sub(up.Scale(off.Dot(up)))
	if d := over.Len(); d > dragHold {
		in.Tow = over.Scale(min((d-dragHold)/sim.DT, dragPull) / d)
	}
	b.entity.PrevLook = sim.Step(state, in, b.entity.PrevLook, s.terrain, sim.DT)
	s.stationKeep(b)
}
