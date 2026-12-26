// Phase 31 — PvP and soft death (docs/GDD.md "PvP and zone security",
// "Soft death", "Safe storage", "Guards"; PROTOCOL.md `downed`,
// `channel_end`, `revive`, `execute`, `give_up`).
//
// Zones carry a security: inside a safe zone's radius players cannot hurt
// players and a death drops nothing; everywhere else (the wilderness
// included) is contested. Health 0 is DOWNED, not dead: the body crawls and
// bleeds; anyone revives it, anyone hostile-capable executes it. A death in
// contested space drops the bag as one lootable structure; the bank keeps
// what is put in it whatever happens.
package server

import (
	"cmp"
	"encoding/json"
	"math"
	"sort"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// Phase 31 numbers (GDD "Soft death"; defaults, open to review).
const (
	reviveReach    = 2.0  // m, feet to feet, to start a revive or execute
	reviveKeep     = 2.5  // m: the channel breaks past this
	reviveBareSecs = 4.0  // a revive with nothing in the bag
	reviveBarePct  = 25   // ... stands the body up at this % health
	executeSecs    = 2.0  // the execute channel
	aggressorSecs  = 60.0 // a player who hurt a player is an aggressor this long
	bagLifeSecs    = 300.0
	bankSlots      = 60
	bankItem       = "npc.bank"
	bagItem        = "bag.body"
)

// downChannel is one player's running revive or execute on a downed body.
// Zero = none. Guarded by s.mu.
type downChannel struct {
	target uint32
	kind   uint8 // protocol.ChannelRevive / ChannelExecute
	ticks  int
	total  int
	from   [3]float64
	item   string // the revive consumable used up at the end ("" bare hands)
	pct    int
	moving bool // the channel survives the channeller moving (a stim)
}

// death is a player death waiting for its bag drop outside s.mu (the strip
// needs the identity, which never nests under s.mu).
type death struct {
	c         *client
	pos       [3]float64
	contested bool
}

// ---- zone security --------------------------------------------------------

// safeAt reports whether pos lies inside a safe zone: within its
// safe_radius of arc from the zone's origin. Everything else is contested, and
// so is all of open space but a station's deck: the zones are the ground's.
func (s *Server) safeAt(pos [3]float64) bool {
	if s.terrain.At(terrain.Vec(pos)).Deck != nil {
		return true // a station's deck
	}
	if s.space {
		return false
	}
	unit := terrain.Normalize(terrain.Vec(pos))
	for _, z := range s.reg.Zones {
		if z.Security != "safe" {
			continue
		}
		dot := unit.Dot(terrain.Normalize(terrain.Vec(z.OriginDir)))
		if dot > 1 {
			dot = 1
		} else if dot < -1 {
			dot = -1
		}
		if math.Acos(dot)*s.reg.Planet.Radius <= z.SafeRadius {
			return true
		}
	}
	return false
}

// homeOrigin is where c comes back: in the supply war its faction's capital, as the
// nearest safe ground may be an enemy's, and otherwise that ground.
func (s *Server) homeOrigin(c *client) terrain.Vec {
	if f := s.factionOf(c); s.war != nil && f != "" {
		for i := range s.war.Places {
			if p := &s.war.Places[i]; p.Kind == "capital" && p.Owner == f {
				return s.nearestSafeOrigin([3]float64(s.war.middle(i)))
			}
		}
	}
	return s.nearestSafeOrigin([3]float64(c.entity.State.Pos))
}

// nearestSafeOrigin is the origin of the safe zone nearest pos by arc (the
// pad, spawn_dir, when there is none): where a dead player respawns. Zone
// ids break an exact tie, so it is the same every run.
func (s *Server) nearestSafeOrigin(pos [3]float64) terrain.Vec {
	unit := terrain.Normalize(terrain.Vec(pos))
	best, bestDot, bestID := terrain.SpawnDir, -2.0, ""
	for id, z := range s.reg.Zones {
		if z.Security != "safe" {
			continue
		}
		o := terrain.Normalize(terrain.Vec(z.OriginDir))
		if d := unit.Dot(o); d > bestDot || (d == bestDot && id < bestID) {
			best, bestDot, bestID = o, d, id
		}
	}
	return best
}

// pvpOK is the border rule: a player hurts another player only when BOTH
// stand in contested space at the moment it lands (positions this tick,
// never rewound — a shot fired from safe into contested, or the reverse,
// does nothing). Never yourself. Party membership is no filter: friendly
// fire is on wherever PvP is. Caller holds s.mu.
func (s *Server) pvpOK(a, b *client) bool {
	if a == nil || b == nil || a == b || a.entity == nil || b.entity == nil {
		return false
	}
	return !s.safeAt([3]float64(a.entity.State.Pos)) && !s.safeAt([3]float64(b.entity.State.Pos))
}

// pvpBodies are the players a's weapon may hit: on foot, standing or
// downed, PvP allowed — sorted by id so a tie resolves the same every run.
// Nil when a stands in safe space. Caller holds s.mu.
func (s *Server) pvpBodies(a *client) []sim.Body {
	if a == nil || s.safeAt([3]float64(a.entity.State.Pos)) {
		return nil
	}
	pd := s.reg.Entities["player"]
	var out []sim.Body
	for _, b := range s.clients {
		if b.entity == nil || b.seat != 0 || b.vitals.Dead() || (b.vitals.Health <= 0 && !b.vitals.Downed()) || !s.pvpOK(a, b) {
			continue
		}
		out = append(out, sim.Body{ID: b.entity.ID, Feet: sim.Vec(b.entity.State.Pos),
			Height: b.entity.State.HitHeight(pd.Hitbox.Height), Radius: pd.Hitbox.Radius, Headshots: pd.Headshots})
	}
	sort.Slice(out, func(i, j int) bool { return out[i].ID < out[j].ID })
	return out
}

// markAggressor flags c for aggressorSecs: safe-zone guards hunt it.
// Caller holds s.mu.
func (s *Server) markAggressor(c *client) {
	if c != nil {
		c.aggressorUntil = s.tickNo + uint32(aggressorSecs*sim.TickHz)
	}
}

func (s *Server) aggressor(c *client) bool { return c.aggressorUntil > s.tickNo }

// fightSecs is how long after a hit a player is in a fight: long enough to
// stop a quit between two shots, short enough that nobody waits for it.
const fightSecs = 10.0

// inFight reports whether something hurt c, or c hurt a player, just now: the
// body of who quits then stays, as after a lost connection (outlive). A downed
// or dead one has nothing left to escape from. Caller holds s.mu.
func (s *Server) inFight(c *client) bool {
	return c.fightUntil > s.tickNo && !c.vitals.Downed() && !c.vitals.Dead()
}

// ---- player damage --------------------------------------------------------

// hurtPlayer applies a strike to a player and broadcasts the outcome — the
// one door every player damage goes through (NPC rounds, swings and
// blasts, and since Phase 31 other players). head: the head multiplier
// already applied (a headshot); blast: an area hit. Both decide whether a
// kill is soft (downed) or instant (sim.Hurt). Caller holds s.mu.
func (s *Server) hurtPlayer(victimID uint32, st sim.Strike, zone sim.Zone, attacker uint32, head, blast bool) {
	c, ok := s.clients[victimID]
	if !ok {
		return
	}
	// Phase 30: the cached protection (gear.go), never an identity read
	// under s.mu. A hit the vitals refuse (invulnerable, dead) costs no wear.
	struck, lay := sim.Resolve(st, zone, &c.gear), c.vitals.Downed()
	applied, out := sim.Hurt(&c.vitals, struck.Damage, head, blast)
	if out == sim.OutNone {
		return
	}
	for _, w := range struck.Wear {
		c.owe(w.UID, w.Amount)
	}
	c.entity.Health = c.vitals.Health
	if a := s.clients[attacker]; a != nil && a != c {
		s.markAggressor(a) // a player hurt a player (Phase 31 guards)
		a.fightUntil = s.tickNo + uint32(fightSecs*sim.TickHz)
		s.hurtMember(a, c)
		switch side := s.factionOf(c); {
		case out == sim.OutDied && lay:
			s.felledOwn(a, side, -10, whyExecute)
		case out == sim.OutDied || out == sim.OutDowned:
			s.felledOwn(a, side, -5, whyDown)
		}
	}
	if attacker != 0 && attacker != victimID { // not a fall
		c.fightUntil = s.tickNo + uint32(fightSecs*sim.TickHz)
	}
	s.broadcast(protocol.EncodeEvent(protocol.Event{
		EntityID: victimID, EventID: protocol.EventHit,
		Data: protocol.HitData(attacker, v3f32(c.entity.State.Pos), uint16(applied),
			healthU16(c.vitals.Health), sim.HitFlags(head, struck)),
	}))
	switch out {
	case sim.OutHurt:
		s.cancelChannelQueued(c, "hit")
	case sim.OutDowned:
		s.cancelChannelQueued(c, "hit")
		s.broadcastDowned(victimID)
	case sim.OutBled:
		s.broadcastDowned(victimID)
	case sim.OutDied:
		s.onPlayerDeath(c, attacker)
	}
}

// onPlayerDeath runs once when c's vitals turned dead (an instant kill, an
// execute, a bleed-out, giving up): the death event, the bag drop queued,
// the durability hit, every channel by or on c ended. Caller holds s.mu.
func (s *Server) onPlayerDeath(c *client, killer uint32) {
	deaths.Inc()
	c.entity.Health = 0
	s.broadcast(protocol.EncodeEvent(protocol.Event{
		EntityID: c.entity.ID, EventID: protocol.EventDeath, Data: appendU32(nil, killer),
	}))
	s.broadcastDowned(c.entity.ID) // clears any bleed bar: 0/0
	// The strip needs the identity, which never nests under s.mu: queue it
	// for tick() to drain after the lock drops. So does the death's
	// durability hit on worn gear (Phase 30).
	c.deathWear = true
	pos := [3]float64(c.entity.State.Pos)
	s.pendingDeaths = append(s.pendingDeaths, death{c: c, pos: pos, contested: !s.safeAt(pos)})
	s.cancelChannelQueued(c, "died")
}

// broadcastDowned sends the `downed` event for body id (a player or an
// NPC): its bleed, and the latest channel anyone runs on it. 0/0 when it
// is no longer downed. Caller holds s.mu.
func (s *Server) broadcastDowned(id uint32) {
	var left, max int
	if c := s.clients[id]; c != nil {
		left, max = c.vitals.BleedTicks, c.vitals.BleedMax
	} else if n := s.npcOf(id); n != nil && n.ent.Flags&protocol.FlagDowned != 0 {
		left, max = n.downTicks, ticksOf(sim.NPCBleedSecs)
	}
	var actor uint32
	var kind uint8
	var total int
	if left > 0 {
		for _, oc := range s.clients {
			if oc.down.target == id && (actor == 0 || oc.entity.ID < actor) {
				actor, kind, total = oc.entity.ID, oc.down.kind, oc.down.total
			}
		}
	}
	s.broadcast(protocol.EncodeEvent(protocol.Event{
		EntityID: id, EventID: protocol.EventDowned,
		Data: protocol.DownedData(clampU16(left), clampU16(max), actor, kind, clampU16(total)),
	}))
}

func clampU16(v int) uint16 {
	if v < 0 {
		return 0
	}
	if v > math.MaxUint16 {
		return math.MaxUint16
	}
	return uint16(v)
}

// stepPlayerVitals advances every player's bleed, death timer and
// regeneration, and returns them to the spawn point on the tick they
// respawn: at the safe zone nearest where the body lies, or in the faction's capital. Caller holds s.mu.
func (s *Server) stepPlayerVitals() {
	for _, c := range s.clients {
		if s.chooses(c) {
			continue
		}
		respawned, bledOut := sim.StepVitals(&c.vitals, sim.DT)
		if bledOut {
			s.onPlayerDeath(c, 0)
		}
		if respawned && s.inSpace() {
			if c.seat == 0 {
				s.standInSpace(c)
			}
		} else if respawned {
			at := sim.SpawnStateAt(s.terrain, s.terrain.Dry(s.homeOrigin(c)))
			if st, ok := s.warRespawn(c); ok {
				at = st
			}
			c.entity.State = s.clearSpawnAt(c.entity.ID, at)
		}
		c.entity.Health = c.vitals.Health
	}
}

// drainDeaths drops each contested death's bag where the body fell.
// Called with s.mu NOT held.
func (s *Server) drainDeaths(deaths []death) {
	for _, d := range deaths {
		if !d.contested {
			continue // C235: no bag in a safe zone
		}
		var bag []store.Stack
		d.c.ident.Mutate(func(p *store.Player) { bag = sim.StripBag(p) })
		if len(bag) == 0 {
			continue
		}
		s.mu.Lock()
		s.spawnBagLocked(d.c.entity.Name, d.pos, bag)
		s.mu.Unlock()
		go s.persistMove(d.c) // before a looter's bag is saved with the same items
		s.refreshGear(d.c)    // the bag weighed something
	}
}

// lieAt is where something that is dropped lies: on the ground, or on water that
// nobody can dive in.
func (s *Server) lieAt(up terrain.Vec) sim.Vec {
	r := s.terrain.SampleRadius(up)
	if d := s.terrain.WaterDepth(up); d > sim.SwimDepth {
		r += d - lieDraught
	}
	return up.Scale(r)
}

// lieDraught is how deep what floats lies in the water: its top shows.
const lieDraught = 0.25

// spawnBagLocked puts a dead body's bag in the world: a structure anyone
// may loot (chest_take), lasting bagLifeSecs. Caller holds s.mu.
//
// ponytail: bags are not persisted — a restart inside the 5 minutes loses
// it. A store row with an expiry when a playtest loses one.
func (s *Server) spawnBagLocked(name string, pos [3]float64, stacks []store.Stack) uint32 {
	up := terrain.Normalize(terrain.Vec(pos))
	ground := s.lieAt(up)
	e := s.newStructureEnt(bagItem, ground, &structureState{OwnerName: name, Stacks: stacks,
		Bag: true, ExpiresTick: s.tickNo + uint32(bagLifeSecs*sim.TickHz)})
	s.world.Add(e)
	s.syncWorldEnts()
	return e.ID
}

// sweepBags takes expired or emptied bags out of the world, once a
// second. Caller holds s.mu.
func (s *Server) sweepBags(tick uint32) {
	if tick%uint32(sim.TickHz) != 0 {
		return
	}
	var gone []uint32
	for _, id := range s.world.Order() {
		if st := structureOf(s.world.Ents[id]); st != nil && st.Bag && (tick >= st.ExpiresTick || len(st.Stacks) == 0) {
			gone = append(gone, id)
		}
	}
	for _, id := range gone {
		s.world.Remove(id)
	}
}

// ---- NPC soft death -------------------------------------------------------

// npcFell is the one place an NPC's health reaching 0 under player c is
// decided (Phase 31): a humanoid archetype goes DOWN for NPCBleedSecs
// unless the hit was an instant kill (headshot, or blast overkill past its
// max health); a downed one hit again is finished. Kill XP, loot and
// mission credit come once, at death — returned as the kill to pay (nil
// while it only went down). c nil = no player (a bleed-out pays whoever
// downed it). Caller holds s.mu.
func (s *Server) npcFell(c *client, skill string, id uint32, head, blast bool, overkill int) *kill {
	e := s.world.Ents[id]
	n := s.npcOf(id)
	if e == nil || n == nil {
		return s.killLocked(c, skill, id) // a target, or anything without a brain
	}
	if e.Flags&protocol.FlagDowned != 0 {
		// Finishing damage: dead now, the finisher gets the kill.
		e.Flags &^= protocol.FlagDowned
		n.downTicks, n.downBy = 0, nil
		s.broadcastDowned(id)
		s.endChannelsOn(id, "gone")
		return s.killLocked(c, skill, id)
	}
	s.felledOwn(c, sideOf(n.ent.Def), -5, whyDown)
	if n.arch.Headshots && !sim.InstantKill(head, blast, overkill, n.arch.MaxHealth) {
		e.Flags |= protocol.FlagDowned
		e.Vel = [3]float64{}
		n.downTicks = ticksOf(sim.NPCBleedSecs)
		n.downBy, n.downSkill = c, skill
		n.clearLeg()
		s.broadcastDowned(id)
		return nil
	}
	return s.killLocked(c, skill, id)
}

// stepDownedNPC bleeds a downed NPC one tick; at 0 it dies (the sim marks
// it dead on this tick's step) and whoever downed it gets the kill.
// Caller holds s.mu.
func (s *Server) stepDownedNPC(n *npcAI) {
	n.downTicks--
	if n.downTicks > 0 {
		return
	}
	n.ent.Flags &^= protocol.FlagDowned
	by, skill := n.downBy, n.downSkill
	n.downBy = nil
	s.broadcastDowned(n.ent.ID)
	s.endChannelsOn(n.ent.ID, "gone")
	if by != nil && s.clients[by.entity.ID] == by {
		if k := s.killLocked(by, skill, n.ent.ID); k != nil {
			s.pendingKills = append(s.pendingKills, *k)
		}
	}
}

// killLocked is a world entity's death under player c: the loot hooks and
// kill XP, and the kill to pay (mission and bounty credit, after the lock).
// c nil: nobody to credit. Caller holds s.mu.
func (s *Server) killLocked(c *client, skill string, id uint32) *kill {
	if c == nil {
		return nil
	}
	arch := s.npcArchetypeOf(id)
	kills.WithLabelValues(cmp.Or(arch, "target")).Inc()
	if n := s.npcOf(id); n != nil {
		n.lootExtra = c.lootExtra + c.lootCharm
		if s.inDiscoveredPOI(c, n.ent.Pos) {
			n.lootExtra = c.lootExtraPOI + c.lootCharm
		}
	}
	kxp := s.reg.Awards.KillXP
	if arch == "npc.warlord" {
		kxp = s.reg.Awards.KillXPWarlord
	}
	c.awardLocked(skill, kxp)
	if e := s.world.Ents[id]; e != nil {
		s.slain(c, e)
	}
	return &kill{killer: c, members: append([]*client{}, s.partyMembers(c)...), arch: arch, victim: id}
}

// ---- revive / execute / give up ------------------------------------------

// downedTarget resolves id as a downed body: its feet, the player (nil for
// an NPC) and whether it is downed at all. Caller holds s.mu.
func (s *Server) downedTarget(id uint32) (pos [3]float64, pc *client, found, downed bool) {
	if pc = s.clients[id]; pc != nil && pc.entity != nil {
		return [3]float64(pc.entity.State.Pos), pc, true, pc.vitals.Downed()
	}
	if n := s.npcOf(id); n != nil {
		return n.ent.Pos, nil, true, n.ent.Flags&protocol.FlagDowned != 0
	}
	if e := s.world.Ents[id]; e != nil {
		return e.Pos, nil, true, false
	}
	return [3]float64{}, nil, false, false
}

// reviveItems are the revive consumables, best first (the higher health).
func (s *Server) reviveItems() []string {
	var ids []string
	for id, it := range s.reg.Items {
		if it.Consumable != nil && it.Consumable.Revive != nil {
			ids = append(ids, id)
		}
	}
	sort.Slice(ids, func(i, j int) bool {
		a, b := s.reg.Items[ids[i]].Consumable.Revive, s.reg.Items[ids[j]].Consumable.Revive
		if a.Health != b.Health {
			return a.Health > b.Health
		}
		return ids[i] < ids[j]
	})
	return ids
}

// softDeathCmd handles revive, execute and give_up: they read and write
// other bodies, which cmdWorld's one-player view cannot (like party ops).
func (s *Server) softDeathCmd(c *client, req protocol.Cmd) protocol.CmdResult {
	reply := func(status uint8, data []byte) protocol.CmdResult {
		return protocol.CmdResult{Seq: req.Seq, Opcode: req.Opcode, Status: status, Data: data}
	}
	refuse := func(reason string) protocol.CmdResult {
		return reply(protocol.StatusRefused, encodeJSON(map[string]string{"reason": reason}))
	}
	var body struct {
		Target uint32 `json:"target"`
		Item   string `json:"item"`
	}
	if len(req.Data) > 0 && !decodeStrict(req.Data, &body) {
		return reply(protocol.StatusMalformed, nil)
	}
	if req.Opcode == protocol.OpGiveUp {
		s.mu.Lock()
		defer s.mu.Unlock()
		if !c.vitals.Downed() {
			return refuse("not_downed")
		}
		sim.Kill(&c.vitals)
		s.onPlayerDeath(c, 0)
		return reply(protocol.StatusOK, []byte("{}"))
	}

	// A revive's consumable comes out of the bag at the end; which one is
	// read now, before s.mu (the identity never nests under it).
	item, pct, secs, moving := "", reviveBarePct, reviveBareSecs, false
	if req.Opcode == protocol.OpRevive {
		snap := c.ident.Snapshot()
		pick := body.Item
		if pick != "" {
			it, ok := s.reg.Items[pick]
			if !ok || it.Consumable == nil || it.Consumable.Revive == nil {
				return refuse("unusable")
			}
			if sim.CountItem(&snap, pick) == 0 {
				return refuse(sim.ReasonNotOwned)
			}
		} else {
			for _, id := range s.reviveItems() {
				if sim.CountItem(&snap, id) > 0 {
					pick = id
					break
				}
			}
		}
		if pick != "" {
			r := s.reg.Items[pick].Consumable.Revive
			item, pct, secs, moving = pick, r.Health, r.Seconds, r.Moving
		}
	} else {
		secs = executeSecs
	}

	s.mu.Lock()
	defer s.mu.Unlock()
	switch {
	case c.vitals.Downed():
		return refuse("downed")
	case c.vitals.Dead():
		return refuse("dead")
	case c.seat != 0:
		return refuse("busy")
	}
	if body.Target == c.entity.ID {
		return refuse("self")
	}
	pos, pc, found, downed := s.downedTarget(body.Target)
	if !found {
		return reply(protocol.StatusNotFound, nil)
	}
	if !downed {
		return refuse("not_downed")
	}
	if req.Opcode == protocol.OpRevive && pc == nil {
		return refuse("wrong_target") // NPC allies do not revive (ponytail: no NPC revives at all)
	}
	if vecDist(pos, [3]float64(c.entity.State.Pos)) > reviveReach {
		return refuse("out_of_range")
	}
	if req.Opcode == protocol.OpExecute && pc != nil && !s.pvpOK(c, pc) {
		return refuse("safe_zone")
	}
	if s.channelling(c) {
		return refuse("busy")
	}
	kind := protocol.ChannelRevive
	if req.Opcode == protocol.OpExecute {
		kind = protocol.ChannelExecute
	}
	ticks := ticksOf(secs)
	c.down = downChannel{target: body.Target, kind: kind, ticks: ticks, total: ticks,
		from: [3]float64(c.entity.State.Pos), item: item, pct: pct, moving: moving}
	s.broadcastDowned(body.Target)
	out := map[string]any{"target": body.Target, "seconds": secs}
	if kind == protocol.ChannelRevive {
		out["item"], out["health_pct"] = item, pct
	}
	return reply(protocol.StatusOK, encodeJSON(out))
}

// endDownChannel stops c's revive/execute with reason and tells c (the
// `channel_end` event) and everyone (the target's `downed`). Caller holds
// s.mu.
func (s *Server) endDownChannel(c *client, reason string) {
	ch := c.down
	if ch.target == 0 {
		return
	}
	c.down = downChannel{}
	kind := "revive"
	if ch.kind == protocol.ChannelExecute {
		kind = "execute"
	}
	b, _ := json.Marshal(map[string]any{"target": ch.target, "kind": kind, "reason": reason})
	c.send(msg{data: protocol.EncodeEvent(protocol.Event{EntityID: c.entity.ID, EventID: protocol.EventChannelEnd, Data: b})})
	if _, _, _, downed := s.downedTarget(ch.target); downed {
		s.broadcastDowned(ch.target)
	}
}

// endChannelsOn ends every channel on body id. Caller holds s.mu.
func (s *Server) endChannelsOn(id uint32, reason string) {
	for _, oc := range s.clients {
		if oc.down.target == id {
			s.endDownChannel(oc, reason)
		}
	}
}

// revived is a finished revive that uses something up: it leaves the bag after
// the lock drops, and only then is the body up.
type revived struct {
	c      *client
	item   string
	target uint32
}

// stepDownChannels runs every revive/execute one tick. Returns the
// finished revives whose item is owed. Caller holds s.mu.
func (s *Server) stepDownChannels() []revived {
	var due []revived
	for _, c := range s.clients {
		ch := &c.down
		if ch.target == 0 {
			continue
		}
		pos, pc, found, downed := s.downedTarget(ch.target)
		switch {
		case c.vitals.Downed() || c.vitals.Dead():
			s.endDownChannel(c, "downed")
			continue
		case !found || !downed:
			s.endDownChannel(c, "gone")
			continue
		case !ch.moving && vecDist(ch.from, [3]float64(c.entity.State.Pos)) > gatherMoveTol:
			s.endDownChannel(c, "moved")
			continue
		case vecDist(pos, [3]float64(c.entity.State.Pos)) > reviveKeep:
			s.endDownChannel(c, "range")
			continue
		case ch.kind == protocol.ChannelExecute && pc != nil && !s.pvpOK(c, pc):
			s.endDownChannel(c, "safe_zone")
			continue
		}
		ch.ticks--
		if ch.ticks > 0 {
			continue
		}
		if ch.kind == protocol.ChannelRevive && ch.item != "" {
			due = append(due, revived{c: c, item: ch.item, target: ch.target})
			continue
		}
		target, kind, pct := ch.target, ch.kind, ch.pct
		s.endDownChannel(c, "done")
		if kind == protocol.ChannelRevive {
			s.standUp(target, pc, pct)
			continue
		}
		// Execute.
		if pc != nil {
			if sim.Kill(&pc.vitals) {
				s.markAggressor(c)
				s.hurtMember(c, pc)
				s.felledOwn(c, s.factionOf(pc), -10, whyExecute)
				s.endChannelsOn(target, "gone")
				s.onPlayerDeath(pc, c.entity.ID)
			}
			continue
		}
		if k := s.npcFell(c, "athletics", target, false, false, 0); k != nil {
			s.pendingKills = append(s.pendingKills, *k)
		}
	}
	return due
}

// standUp revives pc, the body target. Caller holds s.mu.
func (s *Server) standUp(target uint32, pc *client, pct int) bool {
	if pc == nil || !sim.Revive(&pc.vitals, pct) {
		return false
	}
	pc.entity.Health = pc.vitals.Health
	s.broadcastDowned(target)
	s.endChannelsOn(target, "gone")
	return true
}

// drainRevives ends each revive that uses something up: the item first, then
// the body. What was moved out of the bag meanwhile revives nobody, and what
// revived nobody goes back. s.mu NOT held.
func (s *Server) drainRevives(due []revived) {
	for _, r := range due {
		took := false
		r.c.ident.Mutate(func(p *store.Player) { took = sim.TakeItem(p, r.item, 1) == nil })
		s.mu.Lock()
		up := false
		if ch := r.c.down; ch.target == r.target && ch.ticks <= 0 {
			_, pc, _, _ := s.downedTarget(r.target)
			why := "no_item"
			if took {
				why = "gone"
				if pc != nil && pc.vitals.Downed() {
					why = "done"
				}
			}
			s.endDownChannel(r.c, why)
			up = why == "done" && s.standUp(r.target, pc, ch.pct)
		}
		s.mu.Unlock()
		if took && !up {
			r.c.ident.Mutate(func(p *store.Player) { _ = sim.AddItem(p, r.item, 1, s.reg) })
		}
		s.refreshGear(r.c)
	}
}

// downedAllowed are the cmds a downed player may still send, and a dead one
// until the respawn: looking at the bag and sheet, talking, the party, giving
// up, cancelling. Everything else (use, shops, crafting, gathering, chests,
// loot, equipping, dropping, placing) is refused `downed` or `dead`.
var downedAllowed = map[uint16]bool{
	protocol.OpInventory: true, protocol.OpSkills: true, protocol.OpChat: true,
	protocol.OpPartyInvite: true, protocol.OpPartyRespond: true, protocol.OpPartyLeave: true,
	protocol.OpMissionList: true, protocol.OpMissionAbandon: true,
	protocol.OpGiveUp: true, protocol.OpGatherCancel: true, protocol.OpWield: true, protocol.OpRespawnAt: true,
}

// downedRefusal is the cmd gate: a refusal for a downed or dead player's cmd
// that is not allowed, ok=false to let it through.
func (s *Server) downedRefusal(c *client, req protocol.Cmd) (protocol.CmdResult, bool) {
	s.mu.Lock()
	downed, dead := c.vitals.Downed(), c.vitals.Dead()
	s.mu.Unlock()
	if !downed && !dead || downedAllowed[req.Opcode] {
		return protocol.CmdResult{}, false
	}
	why := "downed"
	if dead {
		why = "dead"
	}
	return protocol.CmdResult{Seq: req.Seq, Opcode: req.Opcode, Status: protocol.StatusRefused,
		Data: encodeJSON(map[string]string{"reason": why})}, true
}

// ---- the bank -------------------------------------------------------------

func bankKey(owner string) string { return "bank:" + owner }

// isBank reports whether e is a bank terminal NPC.
func (s *Server) isBank(e *sim.Ent) bool {
	return e != nil && e.Kind == sim.EntityKind(protocol.EntityTypeNPC) && s.reg.NPCs[e.Def].Kind == "bank"
}

// bankInfoLocked is structureFor for a bank terminal: c's own bank as a
// chest. Caller holds s.mu.
func (s *Server) bankInfoLocked(c *client, e *sim.Ent) structureInfo {
	// Reach, not the 20° aim cone at chest height: the terminal stands taller
	// than a chest, and a player looking at its screen from 2 m failed the
	// cone ("too far away") while the client offered "F · open Bank
	// Terminal" (playtest 2026-12-20). Feet to feet within interactDist.
	info := structureInfo{Item: defs.Item{ID: bankItem, Name: "Bank"}, Pos: sim.Vec(e.Pos), Mine: true,
		Bank: true, Slots: bankSlots, Empty: true, Reach: interactDist}
	if b := s.banks[bankKey(c.ownerKey())]; b != nil {
		info.Empty = len(b.Stacks) == 0
	}
	return info
}

// bankMoveLocked is chestMove for c's bank: f runs on its contents, the
// bank is created on first use. Returns the contents after and the key to
// persist ("" for a session-only guest). Caller holds s.mu.
func (s *Server) bankMoveLocked(c *client, f func(chest *store.Player) error) ([]store.Stack, string, error) {
	owner := c.ownerKey()
	key := bankKey(owner)
	b := s.banks[key]
	if b == nil {
		b = &bankBox{Key: key, Owner: owner, Item: bankItem}
	}
	chest := store.Player{Inventory: append([]store.Stack{}, b.Stacks...)}
	if err := f(&chest); err != nil {
		return nil, "", err
	}
	b.Stacks = chest.Inventory
	if s.banks == nil {
		s.banks = map[string]*bankBox{}
	}
	s.banks[key] = b
	if c.ident == nil || c.ident.token == "" {
		key = "" // a guest's bank lives as long as the session
	}
	return append([]store.Stack{}, b.Stacks...), key, nil
}

// chestMoveFor is cmdWorld.ChestMove for c: a bank terminal opens c's
// bank, anything else the structure / hold chest. Under c's identity, s.mu
// NOT held.
func (s *Server) chestMoveFor(c *client, id uint32, side string, f func(chest *store.Player) error) ([]store.Stack, error) {
	s.structWriteMu.Lock()
	defer s.structWriteMu.Unlock()
	s.mu.Lock()
	if s.isBank(s.world.Ents[id]) {
		out, key, err := s.bankMoveLocked(c, f)
		s.mu.Unlock()
		if err == nil {
			s.writeMoveLocked(c.ident.copyLocked(), key)
		}
		return out, err
	}
	s.mu.Unlock()
	return s.chestMove(c, id, side, f)
}

// loadBankLocked takes a stored bank row at boot. Caller holds s.mu.
func (s *Server) loadBankLocked(r store.Structure) error {
	bank := store.Player{Inventory: r.Stacks}
	if err := sim.Normalize(&bank, s.reg); err != nil {
		return err
	}
	if s.banks == nil {
		s.banks = map[string]*bankBox{}
	}
	s.banks[r.ID] = &bankBox{Key: r.ID, Owner: r.Owner, Item: r.Item, Stacks: bank.Inventory}
	return nil
}

// withSlots is reg with its bag size replaced by n (a bank's 60 slots for
// sim.Transfer into it). ponytail: a shallow copy per put, not a slots
// parameter threaded through every inventory helper.
func withSlots(reg *defs.Registry, n int) *defs.Registry {
	r := *reg
	r.InvSlots = n
	return &r
}
