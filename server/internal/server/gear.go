// Phase 30 — armor that matters, the server half (docs/GDD.md "Armor and
// damage", "Weight and carrying"; PROTOCOL.md `gear`, `repair`). The rules
// are sim/armor.go's; this file keeps each connection's cached protection
// and carry state fresh, pays the wear hits owe, and tells the owner.
//
// Lock order: the cache (c.gear, c.carry, c.wearPending) lives under s.mu so
// the tick and damagePlayer read it without an identity lock; the identity
// is only touched with s.mu released (the cmd path takes the identity, then
// s.mu, so the reverse would deadlock).
package server

import (
	"encoding/json"
	"math"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// gearSweepTicks is how often the sweep looks for changed rows and owed
// wear: every 0.5 s, so a burst of hits costs at most two `gear` events a
// second however fast it lands.
const gearSweepTicks = 15

// sprintMultWithArmor is the Athletics sprint multiplier with the heaviest
// worn weight class's cut applied. Under s.mu.
func (c *client) sprintMultWithArmor() float64 {
	m := c.sprintMult
	if m <= 0 {
		m = 1
	}
	if a := c.carry.ArmorSprint; a > 0 {
		m *= a
	}
	return m
}

// gearDueLocked lists the clients whose row changed since their gear was
// computed or who owe wear. Each is looked at once in gearSweepTicks, a few in
// every tick: all of them in one made it the slowest. Under s.mu.
func (s *Server) gearDueLocked(tick uint32) []*client {
	var due []*client
	for _, c := range s.clients {
		if c.ident == nil || (tick+c.entity.ID)%gearSweepTicks != 0 {
			continue
		}
		if !c.gearSent || c.ident.gen.Load() != c.gearGen || len(c.wearPending) > 0 || len(c.usesPending) > 0 || c.deathWear {
			due = append(due, c)
		}
	}
	return due
}

// drainGear pays owed wear and refreshes each client's cache. s.mu NOT held.
func (s *Server) drainGear(due []*client) {
	for _, c := range due {
		s.mu.Lock()
		wear := c.wearPending
		c.wearPending = nil
		uses := c.usesPending
		c.usesPending = nil
		death := c.deathWear
		c.deathWear = false
		s.mu.Unlock()
		if len(wear) > 0 || len(uses) > 0 || death {
			c.ident.Mutate(func(p *store.Player) {
				for _, w := range wear {
					sim.WearUID(p, w.UID, w.Amount)
				}
				for _, u := range uses {
					sim.UseUID(p, u.UID, u.N, u.Per)
				}
				if death {
					sim.DeathWearAll(p)
				}
			})
		}
		s.refreshGear(c)
	}
}

// gearZone is one zone of the `gear` event: the guard as the doll draws it.
type gearZone struct {
	Class  float64            `json:"class"`
	Resist map[string]float64 `json:"resist,omitempty"`
	Item   string             `json:"item,omitempty"`
	UID    int64              `json:"uid,omitempty"`
	Slot   string             `json:"slot,omitempty"`
}

// refreshGear recomputes c's protection and carry from its row, stores them
// under s.mu, and sends the owner a `gear` event when anything it shows
// changed. s.mu NOT held.
func (s *Server) refreshGear(c *client) {
	if c.ident == nil {
		return
	}
	gen := c.ident.gen.Load()
	p := c.ident.Snapshot()
	carry := sim.CarryOf(s.reg, &p, skillLevel(&p, "athletics"))
	prot := sim.ProtectionOf(s.reg, p.Equipped)
	var charm float64
	for _, st := range p.Equipped {
		if it, ok := s.reg.Items[st.Item]; ok {
			charm += it.LootExtra
		}
	}

	zones := make(map[string]gearZone, len(sim.BodyZones))
	for _, z := range sim.BodyZones {
		g := prot[z]
		zones[z.String()] = gearZone{Class: round2(g.Class), Resist: round2Map(g.Resist), Item: g.Item, UID: g.UID, Slot: g.Slot}
	}
	body, _ := json.Marshal(map[string]any{
		"kg": carry.Kg, "cap": round2(carry.Capacity), "load": carry.Load,
		"sprint": round2(carry.ArmorSprint), "heaviest": carry.Heaviest,
		"zones": zones, "inventory": p.Inventory, "equipped": p.Equipped,
	})

	s.mu.Lock()
	defer s.mu.Unlock()
	if gen < c.gearGen {
		return // a newer row was stored while this one was being worked out
	}
	c.gear, c.carry, c.gearGen, c.lootCharm = prot, carry, gen, charm
	if c.gearSent && string(body) == c.gearLast {
		return
	}
	c.gearSent, c.gearLast = true, string(body)
	var id uint32
	if c.entity != nil {
		id = c.entity.ID
	}
	c.send(msg{data: protocol.EncodeEvent(protocol.Event{EntityID: id, EventID: protocol.EventGear, Data: body})})
}

func round2(v float64) float64 { return math.Round(v*100) / 100 }

func round2Map(m map[string]float64) map[string]float64 {
	if len(m) == 0 {
		return nil
	}
	out := make(map[string]float64, len(m))
	for k, v := range m {
		out[k] = round2(v)
	}
	return out
}

// protectEnt is a world entity's armor: an NPC's archetype protection
// (worn pieces, natural armor), cached per archetype; nil for anything else
// (a range target wears nothing). Under s.mu.
func (s *Server) protectEnt(id uint32) *sim.Protection {
	n := s.npcOf(id)
	if n == nil {
		return nil
	}
	if p, ok := s.npcProt[n.arch.ID]; ok {
		return p
	}
	p := sim.NPCProtection(s.reg, n.arch)
	if s.npcProt == nil {
		s.npcProt = map[string]*sim.Protection{}
	}
	s.npcProt[n.arch.ID] = &p
	return &p
}

// npcStrike is an archetype's attack as armor sees it: its own type and pen
// when it names them, else the weapon it attacks with (melee for a swing,
// primary for a round), else kinetic pen 2 for a swing and energy pen 2 for
// a round.
func (s *Server) npcStrike(arch defs.NPC, dmg int, ranged bool) sim.Strike {
	st := sim.Strike{Damage: dmg, Type: "kinetic", Pen: 2}
	if ranged {
		st.Type = "energy"
		if w := s.reg.Items[arch.Primary].Weapon; w != nil {
			st.Type, st.Pen = w.DamageType, w.Pen
		}
	} else if m := s.reg.Items[arch.Melee].Melee; m != nil {
		st.Type, st.Pen = m.DamageType, m.Pen
	}
	if arch.DamageType != "" {
		st.Type = arch.DamageType
	}
	if arch.Pen > 0 {
		st.Pen = arch.Pen
	}
	return st
}

// use queues one shot or swing on instance uid for the sweep, merged with
// the last queued use of the same instance. Under s.mu.
func (c *client) use(uid int64, per int) {
	if uid == 0 || per <= 0 {
		return
	}
	if n := len(c.usesPending); n > 0 && c.usesPending[n-1].UID == uid && c.usesPending[n-1].Per == per {
		c.usesPending[n-1].N++
		return
	}
	c.usesPending = append(c.usesPending, sim.Use{UID: uid, N: 1, Per: per})
}

// owe queues wear on instance uid for the sweep. Under s.mu.
func (c *client) owe(uid int64, amount int) {
	if uid != 0 && amount > 0 {
		c.wearPending = append(c.wearPending, sim.Wear{UID: uid, Amount: amount})
	}
}

// repairCmd is OpRepair's rule (cmd.go): an instance in the bag, at a bench
// in range. Station is the bench NPC's or placed bench's entity id.
func repairCmd(w cmdWorld, data []byte, reply func(uint8, []byte) protocol.CmdResult, refuse func(string) protocol.CmdResult) protocol.CmdResult {
	var body struct {
		UID     int64  `json:"uid"`
		Station uint32 `json:"station"`
	}
	if !decodeStrict(data, &body) || body.UID == 0 {
		return reply(protocol.StatusMalformed, nil)
	}
	station := ""
	if npc, pos, ok := w.FindNPC(body.Station); ok {
		if !inRangeAt(w, pos, aimHeight(npc)) {
			return refuse("out_of_range")
		}
		station = npc.Kind
	} else if st, ok := w.findStructure(body.Station); ok && !st.Hold {
		if !inRangeAt(w, st.Pos, structureAimHeight) {
			return refuse("out_of_range")
		}
		station = st.Item.Station
	} else {
		return reply(protocol.StatusNotFound, nil)
	}
	if station != "bench" {
		return refuse("wrong_station")
	}
	st, cost, err := sim.Repair(w.Player, body.UID, w.Reg)
	if err != nil {
		if re, ok := err.(sim.RefusalError); ok && re.Reason == "missing_inputs" {
			return reply(protocol.StatusRefused, encodeJSON(map[string]any{"reason": re.Reason, "cost": cost}))
		}
		return refuse(refusalReason(err))
	}
	return reply(protocol.StatusOK, encodeJSON(map[string]any{
		"item": st, "cost": cost, "inventory": w.Player.Inventory,
	})) // the worn copy arrives in the next `gear` event (a cmd_result is capped at 4 KiB)
}
