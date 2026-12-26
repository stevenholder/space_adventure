package server

import "space-adventure/server/internal/protocol"

// A lamp to carry (docs/SOLAR-SYSTEM.md "Lights to carry"): a flashlight on foot
// and the headlights of what one drives or flies. Whoever carries it says so in
// every input; the others hear of a change by a `worn` event, as of a faction.

const (
	slotLamp = "lamp"
	lampOn   = "on"
	// lampEvery is how many ticks a lamp stays as it is: everybody hears of a switch.
	lampEvery = 5
)

// stepLamp switches c's lamp by its input. Under s.mu.
func (s *Server) stepLamp(c *client, tick uint32) {
	w := c.input.Load()
	if w == nil || c.lampTick != 0 && tick-c.lampTick < lampEvery {
		return
	}
	now := ""
	if w.ActionMask&protocol.ActionLamp != 0 {
		now = lampOn
	}
	if now == c.entity.Lamp {
		return
	}
	c.entity.Lamp, c.lampTick = now, tick
	s.broadcast(wornFrame(c.id, slotLamp, now))
}
