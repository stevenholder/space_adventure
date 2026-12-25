// The gather channel (Phase 12, docs/GDD.md "The channel"). The death
// spill that lived here is gone: Phase 31's bag drop replaced it
// (softdeath.go).
//
// Channel state lives on the client under s.mu and is stepped in tick().
// Anything that touches the identity — the yield grant — is queued under
// the lock and drained after tick() releases it, the
// same shape as skillsTick's discoveries: identities never nest under s.mu.
package server

import (
	"math"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

const (
	// gatherMoveTol is how far a channelling body may drift from where the
	// channel started before it ends `moved` (GDD `gather_move_tol`).
	gatherMoveTol = 0.5
	// gatherMinChannel floors the channel after efficacy (GDD
	// `gather_min_channel`).
	gatherMinChannel = 1.0
	// handGatherMult is the bare-hands channel (Phase 22, GDD "From
	// nothing"): three times the tool's, one unit per yield, half the XP.
	handGatherMult = 3.0
	// handRefusedTool is the one node tool the hands cannot stand in for:
	// copper keeps the mk2 drill as its gate.
	handRefusedTool = "tool.drill.mk2"
)

// gatherState is one player's running channel. Zero value = not gathering.
type gatherState struct {
	node  uint32
	ticks int
	from  [3]float64
	hand  bool   // no tool worn: one unit per yield, half XP (Phase 22)
	tool  string // the worn tool it is done with, "" by hand
}

// yield is a completed channel waiting for its grant outside s.mu.
type yield struct {
	c     *client
	node  uint32
	def   defs.Node
	items []defs.ItemQty
	hand  bool
}

// gatherDuration is the channel in seconds after efficacy: the node's
// channel × mult (the hands' 3, a crude tool's gather_mult) × (1 − skill
// efficacy − synergies aimed at that skill), floored.
func gatherDuration(reg *defs.Registry, p *store.Player, nd defs.Node, mult float64) float64 {
	bonus := efficacyBonus(reg, p, nd.Skill) + synergyBonusFor(reg, p, "gather_speed", "", nd.Skill)
	d := nd.Channel * mult * (1 - bonus)
	if d < gatherMinChannel {
		d = gatherMinChannel
	}
	return d * timeScale(reg)
}

// timeScale is SA_TIME_SCALE (Phase 33, a harness's knob, never in prod):
// every channel, machine job and node respawn runs at this multiple; 1
// when unset.
func timeScale(reg *defs.Registry) float64 {
	if reg != nil && reg.TimeScale > 0 {
		return reg.TimeScale
	}
	return 1
}

// gatherUnpinned reports whether one unit of the node table's lightest
// entry still keeps p at or under the pinned weight (loop defaults,
// 2026-12-20): a gather may make a body OVERLOADED, never PINNED.
func gatherUnpinned(reg *defs.Registry, p *store.Player, table string) bool {
	entries := reg.Loot[table]
	if len(entries) == 0 {
		return true
	}
	lightest := math.Inf(1)
	for _, e := range entries {
		lightest = min(lightest, reg.Items[e.Item].Weight)
	}
	carry := sim.CarryOf(reg, p, skillLevel(p, "athletics"))
	return lightest <= carry.PinnedRoom()+1e-9
}

// startGather begins c's channel on node for ticks. False when any channel
// is already running (`busy`). Under s.mu.
func (s *Server) startGather(c *client, node uint32, ticks int, hand bool) bool {
	if s.channelling(c) {
		return false
	}
	c.gather = gatherState{node: node, ticks: ticks, from: c.entity.State.Pos, hand: hand}
	return true
}

// channelling reports whether c holds any channel, gather or craft. Under
// s.mu.
func (s *Server) channelling(c *client) bool {
	return c.gather.node != 0 || c.craft.active() || c.pickup.structure != 0 || c.down.target != 0 || c.breach.v != nil
}

// endGather clears c's channel and tells them why. items is the yield on
// "done", nil otherwise. Under s.mu.
func (s *Server) endGather(c *client, reason string, item string, qty int) {
	s.endGatherGrade(c, reason, item, qty, 0)
}

// endGatherGrade is endGather naming the yield's grade (Phase 33: "grade"
// rides gather_end when the yield is graded above 1).
func (s *Server) endGatherGrade(c *client, reason string, item string, qty, grade int) {
	node := c.gather.node
	c.gather = gatherState{}
	body := map[string]any{"node": node, "reason": reason}
	if reason == "done" {
		body["item"], body["qty"] = item, qty
		if grade > 1 {
			body["grade"] = grade
		}
	}
	c.send(msg{data: protocol.EncodeEvent(protocol.Event{
		EntityID: c.entity.ID, EventID: protocol.EventGatherEnd, Data: encodeJSON(body),
	})})
}

// cancelChannel ends whichever channel c holds with reason — gather_cancel
// cancels ANY channel from Phase 22 on. refund is a craft unit's inputs the
// caller owes back to the bag (it may hold the identity; this may not).
// false if nothing was running. Under s.mu.
func (s *Server) cancelChannel(c *client, reason string) (ok bool, refund []store.Stack) {
	if c.gather.node != 0 {
		s.endGather(c, reason, "", 0)
		return true, nil
	}
	if c.craft.active() {
		return true, s.endCraft(c, reason)
	}
	if c.pickup.structure != 0 {
		s.endPickUp(c, reason, nil)
		return true, nil
	}
	if c.down.target != 0 { // Phase 31: a revive or execute
		s.endDownChannel(c, reason)
		return true, nil
	}
	if c.breach.v != nil {
		s.endBreach(c, reason)
		return true, nil
	}
	return false, nil
}

// cancelChannelQueued is cancelChannel from inside the tick, where the
// identity cannot be taken: the refund waits in pendingRefunds for tick()
// to drain after the lock drops. Under s.mu.
func (s *Server) cancelChannelQueued(c *client, reason string) {
	if _, r := s.cancelChannel(c, reason); r != nil {
		s.pendingRefunds = append(s.pendingRefunds, refund{c: c, taken: r})
	}
}

// stepGather advances one channel by a tick and reports how it ended:
// "" while still running, "done" when the yield is due, or the cancel
// reason. Pure, so the rule is testable without a world.
func stepGather(g *gatherState, pos [3]float64, dead bool, nodeHealth int) string {
	if g.node == 0 {
		return ""
	}
	if end := channelBroken(g.from, pos, dead); end != "" {
		return end
	}
	if nodeHealth <= 0 {
		return "depleted"
	}
	g.ticks--
	if g.ticks <= 0 {
		return "done"
	}
	return ""
}

// channelBroken is the cancel rule every channel shares: dying, or moving
// past the tolerance from where it started.
func channelBroken(from, pos [3]float64, dead bool) string {
	if dead {
		return "died"
	}
	dx, dy, dz := pos[0]-from[0], pos[1]-from[1], pos[2]-from[2]
	if math.Sqrt(dx*dx+dy*dy+dz*dz) > gatherMoveTol {
		return "moved"
	}
	return ""
}

// stepGathers runs every channel one tick and returns the yields to grant.
// A yield takes the node's health here, under the lock, so two players on
// one node cannot both take its last one. Under s.mu.
func (s *Server) stepGathers() []yield {
	var due []yield
	for _, c := range s.clients {
		if c.entity == nil || c.gather.node == 0 {
			continue
		}
		e := s.world.Ents[c.gather.node]
		health := 0
		if e != nil {
			health = e.Health
		}
		switch end := stepGather(&c.gather, c.entity.State.Pos, c.vitals.DeadTicks > 0 || c.vitals.Downed(), health); end {
		case "":
		case "done":
			nd := s.reg.Nodes[e.Def]
			if !sim.TakeYield(e) {
				s.endGather(c, "depleted", "", 0)
				continue
			}
			items := sim.RollLoot(s.reg, nd.Loot, s.rng)
			grade := 0
			if ns, ok := e.Data.(*sim.NodeState); ok {
				grade = ns.Grade
			}
			for i := range items {
				if c.gather.hand {
					items[i].Qty = 1 // the hands pull one unit, not the table's count
				}
				if grade > 0 {
					items[i].Grade = grade // Phase 33: the placement grades its yields
				}
			}
			due = append(due, yield{c: c, node: c.gather.node, def: nd, items: items, hand: c.gather.hand})
		default:
			s.endGather(c, end, "", 0)
		}
	}
	return due
}

// drainYields grants the due yields: the bag through the identity, then the
// XP and the gather_end under s.mu. Called with s.mu NOT held.
func (s *Server) drainYields(due []yield) {
	for _, y := range due {
		var got defs.ItemQty
		pinned := false
		y.c.ident.Mutate(func(p *store.Player) {
			// Loop defaults (2026-12-20): land only the units that keep
			// the body off the pinned line; the rest stay in the ground.
			items, _ := sim.FitUnpinned(s.reg, sim.CarryOf(s.reg, p, skillLevel(p, "athletics")), y.items)
			pinned = len(items) == 0 && len(y.items) > 0
			for _, it := range items {
				if sim.Grant(p, s.reg, it, "", sim.BaseQuality) == nil {
					got = it // one entry per node table today; the last lands in the event
				}
			}
		})
		s.mu.Lock()
		if y.c.gather.node == y.node && pinned {
			s.endGather(y.c, sim.ReasonPinned, "", 0) // nothing landed: no XP
		} else if y.c.gather.node == y.node {
			xp := y.def.XP
			if y.hand {
				xp /= 2
			}
			y.c.awardLocked(y.def.Skill, xp)
			s.endGatherGrade(y.c, "done", got.Item, got.Qty, got.Grade)
		}
		s.mu.Unlock()
	}
}

// dropDist is how far ahead of the body a `drop` lands (Phase 29): past
// the 1.5 m interaction radius.
const dropDist = 2.0

// dropAhead puts st on the ground dropDist ahead of c along its facing, as
// loot carried whole (sim.DropInstance). Called with s.mu NOT held.
func (s *Server) dropAhead(c *client, st store.Stack) uint32 {
	s.mu.Lock()
	defer s.mu.Unlock()
	pos := sim.Vec(c.entity.State.Pos)
	up := terrain.Normalize(terrain.Vec(pos))
	fwd := c.lookDir()
	fwd = fwd.Sub(sim.Vec(up).Scale(fwd.Dot(sim.Vec(up))))
	if fwd.Len() < 1e-6 {
		fwd, _ = yawBasis(sim.Vec(up))
	}
	at := terrain.Normalize(terrain.Vec(pos.Add(fwd.Scale(dropDist / fwd.Len()))))
	ground := sim.Vec(at).Scale(s.terrain.SampleRadius(at))
	ctx := sim.StepCtx{World: s.world, Events: &s.pendingEvents}
	id := sim.DropInstance(s.world, st, [3]float64(ground), s.nextWorldID, ctx)
	if e := s.world.Ents[id]; e != nil {
		e.Data.(*sim.LootState).Dropped = true
	}
	s.syncWorldEnts()
	return id
}
