// What a player does, shown to everybody (docs/MOVES.md "Shown actions"): the
// `act` event. Visual only, the server keeps nothing of it but which work it
// has announced.
package server

import (
	"encoding/json"

	"space-adventure/server/internal/protocol"
)

// broadcastAct tells everybody that c does something: kind (protocol.Act*),
// how many ticks it takes (0: the motion's own length) and what. Caller holds s.mu.
func (s *Server) broadcastAct(c *client, kind uint8, ticks int, detail string) {
	data := appendU16([]byte{kind}, uint16(min(max(ticks, 0), 0xffff)))
	s.broadcast(protocol.EncodeEvent(protocol.Event{
		EntityID: c.entity.ID, EventID: protocol.EventAct, Data: append(data, detail...),
	}))
}

// actAfter shows the one motion an accepted cmd is. Work that lasts is
// shownWork's. s.mu is NOT held.
func (s *Server) actAfter(c *client, req protocol.Cmd, res protocol.CmdResult) {
	if res.Status != protocol.StatusOK || c.entity == nil {
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	switch req.Opcode {
	case protocol.OpReload:
		// A full magazine is accepted too, and reloads nothing.
		if left := ticksLeft(c.entity.ReloadUntil, s.tickNo); left > 0 {
			s.broadcastAct(c, protocol.ActReload, int(left), "")
		}
	case protocol.OpUse:
		var used struct {
			Item string `json:"item"`
		}
		if json.Unmarshal(res.Data, &used) != nil {
			return
		}
		kind := protocol.ActUse
		if it := s.reg.Items[used.Item]; it.Consumable == nil {
			return // a gadget's ability: nothing goes to the mouth or the arm
		} else if it.Consumable.Throw != nil {
			kind = protocol.ActThrow
		}
		s.broadcastAct(c, kind, 0, used.Item)
	case protocol.OpLoot:
		var body struct {
			Action string `json:"action"`
		}
		if json.Unmarshal(req.Data, &body) == nil && body.Action != "view" {
			s.broadcastAct(c, protocol.ActReach, 0, "")
		}
	case protocol.OpChestPut, protocol.OpChestTake, protocol.OpDeliver, protocol.OpPlace, protocol.OpDrop:
		s.broadcastAct(c, protocol.ActReach, 0, "")
	}
}

// workOf is the channel c works at and the ticks left of it, "" for none. A
// revive or an execute is not one: the `downed` event names who kneels there.
func (c *client) workOf() (what string, ticks int) {
	switch {
	case c.gather.node != 0:
		if c.gather.tool != "" {
			return "gather:" + c.gather.tool, c.gather.ticks
		}
		return "gather", c.gather.ticks
	case c.craft.active():
		if c.craft.at != 0 {
			return "craft:station", c.craft.ticks + (c.craft.left-1)*c.craft.unitTicks
		}
		return "craft", c.craft.ticks + (c.craft.left-1)*c.craft.unitTicks
	case c.pickup.structure != 0:
		return "pick_up", c.pickup.ticks
	case c.breach.v != nil:
		return "breach", c.breach.ticks
	}
	return "", 0
}

// showWork announces every channel that began or ended since the last tick,
// wherever in the server that was. Caller holds s.mu.
func (s *Server) showWork() {
	for _, c := range s.list {
		if c.entity == nil {
			continue
		}
		what, ticks := c.workOf()
		if what == c.shownWork {
			continue
		}
		c.shownWork = what
		if what == "" {
			s.broadcastAct(c, protocol.ActStop, 0, "")
		} else {
			s.broadcastAct(c, protocol.ActWork, ticks, what)
		}
	}
}

// emotes are the gestures a player can make (docs/MOVES.md "Emotes"); the
// clip each one plays is the client's.
var emotes = map[string]bool{"dance": true, "yes": true, "no": true, "fold_arms": true, "talk": true, "phone": true}

// emoteCmd is OpEmote: everybody sees it, and the server keeps nothing of it.
// A downed body has been refused before (downedRefusal). s.mu is NOT held.
func (s *Server) emoteCmd(c *client, req protocol.Cmd) protocol.CmdResult {
	res := protocol.CmdResult{Seq: req.Seq, Opcode: req.Opcode, Status: protocol.StatusRefused}
	var body struct {
		ID string `json:"id"`
	}
	if !decodeStrict(req.Data, &body) {
		res.Status = protocol.StatusMalformed
		return res
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	switch {
	case !emotes[body.ID]:
		res.Data = encodeJSON(map[string]string{"reason": "unknown"})
	case c.vitals.Dead():
		res.Data = encodeJSON(map[string]string{"reason": "dead"})
	case c.seat != 0 || s.channelling(c):
		res.Data = encodeJSON(map[string]string{"reason": "busy"})
	default:
		res.Status, res.Data = protocol.StatusOK, []byte("{}")
		s.broadcastAct(c, protocol.ActEmote, 0, body.ID)
	}
	return res
}
