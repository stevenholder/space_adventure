package server

import (
	"slices"
	"strings"
	"time"

	"space-adventure/server/internal/ai"
	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// Factions, standing, and who fights whom on a planet with a world file
// (docs/GDD.md "Factions and standing", docs/FRONTIER-WAR.md).

// factions can be joined. An NPC's side is one of them or raiders, by the first
// word of its archetype: npc.compact.guard.
var factions = []string{"compact", "league", "assembly"}

const (
	raiders = "raider"

	pledgePrice   = 30             // standing with the faction one leaves
	pledgeWait    = 24 * time.Hour // from then on until the next pledge
	hostileBelow  = -25            // a faction's guards attack who stands worse with it
	standingLimit = 100

	guardCare  = 60.0 // m: how far from one of its guards a member's hurt is its business
	rivalEvery = 10   // ticks between two looks of an NPC for others to fight
)

// Why standing changes. The first two are capped: that much a day with each faction.
const (
	whyKill    = "kill"
	whyHaul    = "haul"
	whyCapture = "capture"
	whyLeave   = "leave"
	whyDown    = "down"
	whyExecute = "execute"
)

var standingADay = map[string]int{whyKill: 20, whyHaul: 10}

// ranks are the standing with one's own faction each begins at: Recruit, Trooper,
// Veteran, Officer. On the wire and in the store's rows a rank is that number.
var ranks = []int{0, 25, 50, 75}

// slotFaction is hair's sibling: the `worn` event says whose somebody is.
const slotFaction = "faction"

// factionOf is c's faction, "" for a guest. Under s.mu.
func (s *Server) factionOf(c *client) string { return c.allies.Faction }

// rankOf is c's rank in its own faction, as the standing it begins at. Under s.mu.
func (s *Server) rankOf(c *client) int {
	rank := 0
	for _, r := range ranks {
		if c.allies.Faction != "" && c.allies.With[c.allies.Faction] >= r {
			rank = r
		}
	}
	return rank
}

// loadAllegiance takes c's faction and standing from its row, before anybody else
// has either. From here on what c has is the truth and the row follows it.
func (c *client) loadAllegiance() {
	c.allies = c.ident.player.Allegiance.Clone()
	c.entity.Faction = c.allies.Faction
}

// standingWith is a's standing with every faction.
func standingWith(a store.Allegiance) map[string]int {
	out := map[string]int{}
	for _, f := range factions {
		out[f] = a.With[f]
	}
	return out
}

// standingFrame is the `standing` event. Under s.mu.
func (s *Server) standingFrame(c *client) []byte {
	return protocol.EncodeEvent(protocol.Event{EntityID: c.id, EventID: protocol.EventStanding, Data: encodeJSON(map[string]any{
		"faction": c.allies.Faction, "rank": s.rankOf(c), "standing": standingWith(c.allies), "left": c.allies.Left})})
}

// shiftStanding moves a standing and says by how much it did.
func shiftStanding(a *store.Allegiance, faction string, by int) int {
	was := a.With[faction]
	now := min(max(was+by, -standingLimit), standingLimit)
	if a.With == nil {
		a.With = map[string]int{}
	}
	a.With[faction] = now
	return now - was
}

// addStanding changes c's standing with faction, tells c, and has it saved with
// the rest of its progress. A gain for a reason in standingADay stops at that much
// a day. Under s.mu.
func (s *Server) addStanding(c *client, faction string, by int, why string) {
	if c == nil || !slices.Contains(factions, faction) {
		return
	}
	a, key := &c.allies, why+"."+faction
	most, capped := standingADay[why]
	if capped = capped && by > 0; capped {
		if day := time.Now().Unix() / 86400; day != a.Day {
			a.Day, a.Today = day, nil
		}
		by = min(by, most-a.Today[key])
	}
	if by = shiftStanding(a, faction, by); by == 0 {
		return
	}
	if capped {
		if a.Today == nil {
			a.Today = map[string]int{}
		}
		a.Today[key] += by
	}
	if c.standOwed == nil {
		c.standOwed = map[string]int{}
	}
	c.standOwed[faction] += by
	c.standDirty = true
	c.send(msg{data: s.standingFrame(c)})
}

// saveStanding puts c's faction and standing on its row, if they changed. What
// changes while a crossing is decided waits for its end: c is given back, or a grant
// is sent after it (departed); leaving is the save before that. No lock held.
func (s *Server) saveStanding(c *client, leaving bool) {
	c.ident.Mutate(func(p *store.Player) {
		s.mu.Lock()
		defer s.mu.Unlock()
		if c.standDirty && (leaving || !c.frozen.Load()) {
			p.Allegiance = c.allies.Clone()
			c.standDirty, c.standOwed = false, nil
		}
	})
}

// sweepStanding is saveStanding for everybody, once a second.
func (s *Server) sweepStanding() {
	var due []*client
	s.mu.Lock()
	for _, c := range s.clients {
		if c.standDirty {
			due = append(due, c)
		}
	}
	s.mu.Unlock()
	for _, c := range due {
		s.saveStanding(c, false)
	}
}

// grantStanding adds what was earned at another host after c had left it (meshXP).
// Under identity.mu, together with the grant's mark on the row; s.mu NOT held.
func (s *Server) grantStanding(c *client, by map[string]int) {
	if len(by) == 0 {
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	for f, n := range by {
		shiftStanding(&c.allies, f, n)
	}
	c.ident.player.Allegiance = c.allies.Clone()
	c.send(msg{data: s.standingFrame(c)})
}

// ---- the recruiter ---------------------------------------------------------

// pledgeCmd is OpPledge: a faction is joined and left at one of its recruiters.
func (s *Server) pledgeCmd(c *client, req protocol.Cmd) protocol.CmdResult {
	res := protocol.CmdResult{Seq: req.Seq, Opcode: req.Opcode, Status: protocol.StatusRefused}
	var body struct {
		NPC  uint32 `json:"npc"`
		Join *bool  `json:"join"`
	}
	if !decodeStrict(req.Data, &body) || body.Join == nil {
		res.Status = protocol.StatusMalformed
		return res
	}
	if reason := s.pledge(c, body.NPC, *body.Join); reason != "" {
		res.Data = encodeJSON(map[string]string{"reason": reason})
		return res
	}
	s.saveStanding(c, false)
	s.mu.Lock()
	defer s.mu.Unlock()
	for _, f := range append(s.warFrames(c, c.link.Load()), s.freightFrames(c, c.link.Load())...) { // what one is told of depends on whose one is
		c.send(msg{data: f})
	}
	res.Status = protocol.StatusOK
	res.Data = encodeJSON(map[string]any{"faction": c.allies.Faction, "standing": standingWith(c.allies)})
	return res
}

func (s *Server) pledge(c *client, npc uint32, join bool) (refused string) {
	s.mu.Lock()
	defer s.mu.Unlock()
	e := s.world.Ents[npc]
	if e == nil || e.Kind != sim.EntityKind(protocol.EntityTypeNPC) || s.reg.NPCs[e.Def].Kind != defs.KindRecruiter {
		return "wrong_npc"
	}
	if c.seat != 0 || vecDist(e.Pos, c.entity.State.Pos) > interactDist {
		return "out_of_range"
	}
	f, a := sideOf(e.Def), &c.allies
	switch {
	case !join && a.Faction != f:
		return "wrong_npc" // only one's own faction lets one go
	case join && a.Faction != "":
		return "already" // of this one, or of another that has to be left first
	case join && a.With[f] < 0:
		return "standing"
	case join && a.Left != 0 && time.Since(time.Unix(a.Left, 0)) < pledgeWait:
		return "too_soon"
	}
	a.Faction = f
	if !join {
		a.Faction, a.Left = "", time.Now().Unix()
	}
	c.entity.Faction, c.standDirty = a.Faction, true
	s.broadcast(wornFrame(c.id, slotFaction, a.Faction))
	if join {
		c.send(msg{data: s.standingFrame(c)})
	} else {
		s.addStanding(c, f, -pledgePrice, whyLeave)
	}
	return ""
}

// ---- who fights whom -------------------------------------------------------

// sideOf is the faction an archetype fights for, or raiders, or "" for all others.
func sideOf(def string) string {
	side, _, ok := strings.Cut(strings.TrimPrefix(def, "npc."), ".")
	if ok && (side == raiders || slices.Contains(factions, side)) {
		return side
	}
	return ""
}

// foe is whether NPCs of side attack c, who stands on safe ground or not. Who hurt
// one of theirs is hunted there too, and on safe ground so is every aggressor, as
// Colony Guards do; but not one of their own back from the war. Under s.mu.
func (s *Server) foe(side string, c *client, safe bool) bool {
	if c.foeUntil[side] > s.tickNo {
		return true
	}
	f := s.factionOf(c)
	if safe && side != raiders && s.aggressor(c) && (f != side || c.outlawUntil > s.tickNo) {
		return true
	}
	return !safe && (side == raiders || f != "" && f != side || c.allies.With[side] < hostileBelow)
}

// rivals is whether two NPCs fight each other: both fighters, of different sides,
// standing, and neither on safe ground. Under s.mu.
func (s *Server) rivals(a, b *sim.Ent) bool {
	x, y := sideOf(a.Def), sideOf(b.Def)
	if _, fights := b.Data.(*sim.NPCState); !fights || x == "" || y == "" || x == y || b.Health <= 0 {
		return false
	}
	return !s.safeAt(a.Pos) && !s.safeAt(b.Pos)
}

// spares is whether a round of owner's flies past victim: NPCs with a side hurt
// no NPC but a rival (sim.StepCtx). Under s.mu.
func (s *Server) spares(owner uint32, victim *sim.Ent) bool {
	o := s.world.Ents[owner]
	return s.sided && o != nil && victim.Kind == sim.EntityKind(protocol.EntityTypeNPC) && sideOf(o.Def) != "" && !s.rivals(o, victim)
}

// markFoe has the guards of side hunt c for as long as an aggressor is. Under s.mu.
func (s *Server) markFoe(c *client, side string) {
	if c.foeUntil == nil {
		c.foeUntil = map[string]uint32{}
	}
	c.foeUntil[side] = s.tickNo + uint32(aggressorSecs*sim.TickHz)
}

// provoked is c hurting n: a guard makes that its business. Under s.mu.
func (s *Server) provoked(c *client, n *npcAI) {
	if n == nil {
		return
	}
	if n.arch.Guard {
		s.markAggressor(c)
	}
	if side := sideOf(n.ent.Def); s.sided && side != "" && side != raiders {
		s.markFoe(c, side)
	}
}

// hurtMember is a hurting c: the guards of c's faction near c turn on a, and it is
// no war if they are not of two factions. Under s.mu.
func (s *Server) hurtMember(a, c *client) {
	side, own := s.factionOf(c), s.factionOf(a)
	if side == "" || side == own {
		a.outlawUntil = a.aggressorUntil
	}
	if !s.sided || side == "" || s.foe(side, c, false) {
		return
	}
	for _, n := range s.npcAI {
		if n.ent.Health > 0 && sideOf(n.ent.Def) == side && vecDist(n.ent.Pos, c.entity.State.Pos) < guardCare {
			s.markFoe(a, side)
			return
		}
	}
}

// felledOwn is a bringing down one of side: it costs who belongs there. Under s.mu.
func (s *Server) felledOwn(a *client, side string, by int, why string) {
	if s.sided && a != nil && side != "" && s.factionOf(a) == side {
		s.addStanding(a, side, by, why)
	}
}

// slain is c having killed the NPC e: its faction likes a rival less. Not on safe
// ground, where the guards do not shoot back at who only passes. Under s.mu.
func (s *Server) slain(c *client, e *sim.Ent) {
	side, own := sideOf(e.Def), s.factionOf(c)
	if s.sided && side != "" && own != "" && side != own && !s.safeAt(e.Pos) {
		s.addStanding(c, own, 1, whyKill)
	}
}

// foes is what one tick's NPCs with a side choose their targets from.
type foes struct {
	players  map[string][]ai.Candidate // by side; the last place is for the one rival
	fighters []*npcAI
}

// foesNow sorts cands, everybody, by whom they are foes of. Nil where no factions
// fight. Under s.mu.
func (s *Server) foesNow(cands []ai.Candidate) *foes {
	if !s.sided {
		return nil
	}
	f := &foes{players: map[string][]ai.Candidate{}}
	for _, n := range s.npcAI {
		if n.ent.Health > 0 && !n.ent.Asleep && sideOf(n.ent.Def) != "" {
			f.fighters = append(f.fighters, n)
		}
	}
	if len(f.fighters) == 0 {
		return nil
	}
	safe := make([]bool, len(cands))
	for i, cd := range cands {
		safe[i] = s.safeAt(cd.Pos)
	}
	for _, side := range append([]string{raiders}, factions...) {
		list := make([]ai.Candidate, len(cands)+1)
		copy(list, cands)
		for i := range cands {
			c := s.clients[cands[i].ID]
			list[i].Alive = cands[i].Alive && c != nil && s.foe(side, c, safe[i])
		}
		f.players[side] = list
	}
	return f
}

// of is whom n may attack this tick: the players who are its foes, and the nearest
// rival it saw when it last looked. The slice is the next NPC's too. Under s.mu.
func (f *foes) of(s *Server, n *npcAI, side string, tick uint32) []ai.Candidate {
	if (tick+n.ent.ID)%rivalEvery == 0 {
		n.rival = f.nearest(s, n)
	}
	list := f.players[side]
	if e := s.world.Ents[n.rival]; e != nil && s.rivals(n.ent, e) {
		list[len(list)-1] = ai.Candidate{ID: e.ID, Pos: e.Pos, Alive: true}
		return list
	}
	return list[:len(list)-1]
}

func (f *foes) nearest(s *Server, n *npcAI) (id uint32) {
	best := n.aggroRadius(s.tickNo)
	for _, o := range f.fighters {
		if d := vecDist(n.ent.Pos, o.ent.Pos); d < best && s.rivals(n.ent, o.ent) && s.sees(n.ent.Pos, o.ent.Pos) {
			best, id = d, o.ent.ID
		}
	}
	return id
}

// strikeRival lands n's blow on the NPC id, if that is one it fights. It has no
// killer to credit: at 0 it is simply dead (sim.StepNPCRespawn). Under s.mu.
func (s *Server) strikeRival(n *npcAI, id uint32, at sim.Vec, st sim.Strike) {
	e := s.world.Ents[id]
	if !s.sided || e == nil || !s.rivals(n.ent, e) {
		return
	}
	struck := sim.Resolve(st, sim.ZoneTorso, s.protectEnt(id))
	e.Health = max(e.Health-struck.Damage, 0)
	s.tell(e, protocol.EncodeEvent(protocol.Event{EntityID: id, EventID: protocol.EventHit,
		Data: protocol.HitData(n.ent.ID, v3f32(at), uint16(struck.Damage), uint16(e.Health), sim.HitFlags(false, struck))}))
}
