package server

// The skill engine (docs/GDD.md "Skills", Phase 11). Training is the server
// observing what it already knows: damage it resolved, metres it moved you,
// loot it granted, credits it took, ground it watched you discover. Awards
// accumulate under s.mu and FLUSH once a second per player — identity
// mutation and events strictly after s.mu releases, the phase-10 lock order.
//
// Efficacy derives from level as (level−1) × per_level, so a fresh player's
// multipliers are exactly 1.0 and nothing anywhere changes until trained.

import (
	"encoding/json"
	"math"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/skills"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// awardLocked queues XP for one skill. Caller holds s.mu.
func (c *client) awardLocked(skill string, xp int64) {
	if xp <= 0 {
		return
	}
	if c.xpPending == nil {
		c.xpPending = map[string]int64{}
	}
	c.xpPending[skill] += xp
}

// skillsTick runs from the once-a-second sweep goroutine: it converts the
// tick loop's metre accumulators into XP, checks POI
// discovery, then flushes every pending award.
func (s *Server) skillsTick() {
	aw := s.reg.Awards

	type discoveryHit struct {
		c   *client
		poi string
	}

	var discoveries []discoveryHit

	s.mu.Lock()
	for _, c := range s.clients {
		if c.entity == nil {
			continue
		}
		// Metres → XP, keeping the sub-10 m remainder in the accumulator.
		if aw.SprintXPPer10m > 0 {
			steps := int64(c.sprintMeters / 10)
			if steps > 0 {
				c.sprintMeters -= float64(steps) * 10
				c.awardLocked("athletics", steps*aw.SprintXPPer10m)
			}
		}
		if aw.DriveXPPer10m > 0 {
			steps := int64(c.driveMeters / 10)
			if steps > 0 {
				c.driveMeters -= float64(steps) * 10
				c.awardLocked("driving", steps*aw.DriveXPPer10m)
			}
		}
		if aw.FlyXPPer10m > 0 {
			steps := int64(c.flyMeters / 10)
			if steps > 0 {
				c.flyMeters -= float64(steps) * 10
				c.awardLocked("piloting", steps*aw.FlyXPPer10m)
			}
		}

		// POI discovery: entering any layout-zone's mast radius for the
		// first time EVER pays Recon once. The cache mirrors the persisted
		// set for the same reason scoutTargets does.
		for _, id := range s.poisWithin(c.entity.State.Pos, s.discoveryMeters(c)) {
			if c.discovered != nil && c.discovered[id] {
				continue
			}
			if c.discovered == nil {
				c.discovered = map[string]bool{}
			}
			c.discovered[id] = true
			discoveries = append(discoveries, discoveryHit{c, id})
			c.awardLocked("recon", aw.DiscoveryXP)
		}
	}

	var flushes []*client
	for _, c := range s.clients {
		if len(c.xpPending) > 0 {
			flushes = append(flushes, c)
		}
	}
	s.mu.Unlock()

	// Persist discoveries on the sheet.
	for _, d := range discoveries {
		d.c.ident.Mutate(func(p *store.Player) {
			for _, have := range p.Skills.Discovered {
				if have == d.poi {
					return
				}
			}
			p.Skills.Discovered = append(p.Skills.Discovered, d.poi)
		})
	}

	// Flush XP. The batch is taken with the identity already held, so a
	// disconnect either takes it itself or its final save waits for the sheet
	// to have it (issue #163).
	for _, c := range flushes {
		s.announceXP(c, c.creditXP(func() map[string]int64 {
			s.mu.Lock()
			awards := c.xpPending
			c.xpPending = nil
			s.mu.Unlock()
			if s.xpTaken != nil {
				s.xpTaken(c)
			}
			return awards
		}))
	}
}

// xpResult is one skill after an award, as the skill_xp event tells it.
type xpResult struct {
	skill   string
	xp      int64
	level   int
	leveled bool
}

// creditXP adds what take returns to c's sheet. take runs under the
// identity's lock and may take s.mu. Called with s.mu NOT held.
func (c *client) creditXP(take func() map[string]int64) []xpResult {
	var results []xpResult
	c.ident.Mutate(func(p *store.Player) {
		if p.Skills.XP == nil {
			p.Skills.XP = map[string]int64{}
		}
		for skill, add := range take() {
			before := skills.LevelForXP(p.Skills.XP[skill])
			p.Skills.XP[skill] += add
			after := skills.LevelForXP(p.Skills.XP[skill])
			results = append(results, xpResult{skill, p.Skills.XP[skill], after, after > before})
		}
	})
	return results
}

// announceXP tells c's player what creditXP did and applies any level-up.
// A session not in the world (still joining, or leaving) is told nothing: its
// join reads the sheet once published. Called with no lock held.
func (s *Server) announceXP(c *client, results []xpResult) {
	s.mu.Lock()
	in := s.clients[c.id] == c
	s.mu.Unlock()
	if !in {
		return
	}
	leveled := false
	for _, r := range results {
		if r.leveled {
			leveled = true
		}
		data, _ := json.Marshal(map[string]any{
			"skill": r.skill, "xp": r.xp, "level": r.level,
			"next_at": skills.PointsForLevel(r.level + 1), "leveled": r.leveled,
		})
		c.send(msg{data: protocol.EncodeEvent(protocol.Event{
			EventID: protocol.EventSkillXP, Data: data,
		})})
	}
	if leveled {
		s.refreshSkillMults(c)
	}
}

// skillsCmd answers OpSkills with the whole sheet.
func (s *Server) skillsCmd(c *client, req protocol.Cmd) protocol.CmdResult {
	var xp map[string]int64
	var discovered []string
	c.ident.Mutate(func(p *store.Player) {
		xp = make(map[string]int64, len(p.Skills.XP))
		for k, v := range p.Skills.XP {
			xp[k] = v
		}
		discovered = append([]string{}, p.Skills.Discovered...)
	})
	levels := map[string]int{}
	for _, sk := range s.reg.Skills {
		levels[sk.ID] = skills.LevelForXP(xp[sk.ID])
	}
	return protocol.CmdResult{
		Seq: req.Seq, Opcode: req.Opcode, Status: protocol.StatusOK,
		Data: encodeJSON(map[string]any{
			"xp": xp, "levels": levels, "discovered": discovered,
		}),
	}
}

// trainWeapon is called only for NPC hits. Damage beyond the NPC's
// remaining health does not count toward proficiency.
func (c *client) trainWeapon(reg *defs.Registry, item string, hit sim.Hit) {
	if sk := reg.Specialty("weapon", item); sk != nil && hit.Damage > hit.Overkill {
		c.awardLocked(sk.ID, int64(hit.Damage-hit.Overkill))
	}
}

// skillLevel reads one skill's level off a player row.
func skillLevel(p *store.Player, skill string) int {
	return skills.LevelForXP(p.Skills.XP[skill])
}

// efficacyBonus is (level−1)·per_level for the named skill — the fresh-
// player identity: level 1 is exactly 0.
func efficacyBonus(reg *defs.Registry, p *store.Player, skillID string) float64 {
	for _, sk := range reg.Skills {
		if sk.ID == skillID {
			return float64(skillLevel(p, skillID)-1) * sk.Efficacy.PerLevel
		}
	}
	return 0
}

// kindBonus is efficacyBonus only when the skill's efficacy is `kind`:
// Engineering's craft_extra must not also speed its own channel.
func kindBonus(reg *defs.Registry, p *store.Player, skillID, kind string) float64 {
	for _, sk := range reg.Skills {
		if sk.ID == skillID && sk.Efficacy.Kind == kind {
			return efficacyBonus(reg, p, skillID)
		}
	}
	return 0
}

// craftSpeed is the fraction a recipe's channel shrinks (Phase 22): the
// skill's own craft_speed plus every craft_speed synergy aimed at it
// (Smithing → Engineering).
func craftSpeed(reg *defs.Registry, p *store.Player, skillID string) float64 {
	return kindBonus(reg, p, skillID, "craft_speed") + synergyBonusFor(reg, p, "craft_speed", "", skillID)
}

// efficacyMult is 1 + efficacyBonus: exactly 1.0 untrained.
func efficacyMult(reg *defs.Registry, p *store.Player, skillID string) float64 {
	return 1 + efficacyBonus(reg, p, skillID)
}

// synergyBonus sums every declared synergy (skills.json) whose effect is
// `what` at `where` ("" everywhere, "poi" inside a discovered POI):
// (source level−1)·per_level each. Untrained sources contribute 0.
func synergyBonus(reg *defs.Registry, p *store.Player, what, where string) float64 {
	var b float64
	for _, sy := range reg.Synergies {
		if sy.What == what && sy.Where == where {
			b += float64(skillLevel(p, sy.Source)-1) * sy.PerLevel
		}
	}
	return b
}

// synergyBonusFor is synergyBonus restricted to synergies aimed at
// `target` — gather_speed from Engineering helps Mining, not Salvaging.
func synergyBonusFor(reg *defs.Registry, p *store.Player, what, where, target string) float64 {
	var b float64
	for _, sy := range reg.Synergies {
		if sy.What == what && sy.Where == where && sy.Target == target {
			b += float64(skillLevel(p, sy.Source)-1) * sy.PerLevel
		}
	}
	return b
}

// refreshSkillMults recomputes every cached multiplier from the player's
// current levels and stores them under s.mu, where the tick loop reads them
// without an identity lock. The movement step applies effMult's identity for
// any that are still 0/1.0.
func (s *Server) refreshSkillMults(c *client) {
	var sp, dr, fl, le, lp, rr float64
	c.ident.Mutate(func(p *store.Player) {
		sp = efficacyMult(s.reg, p, "athletics")
		dr = efficacyMult(s.reg, p, "driving")
		fl = efficacyMult(s.reg, p, "piloting")
		le = efficacyBonus(s.reg, p, "scavenging") + synergyBonus(s.reg, p, "loot_extra_roll", "")
		lp = le + synergyBonus(s.reg, p, "loot_extra_roll", "poi")
		rr = kindBonus(s.reg, p, "recon", "discovery_range")
	})
	s.mu.Lock()
	c.sprintMult, c.driveMult, c.flightMult = sp, dr, fl
	c.lootExtra, c.lootExtraPOI = le, lp
	c.reconRange = rr
	s.mu.Unlock()
}

// poisNear lists the layout zones whose discovery radius covers pos — the
// same radius the scout sweep and Recon discovery use.
func (s *Server) poisNear(pos [3]float64) []string { return s.poisWithin(pos, scoutDiscoveryMeters) }

// discoveryMeters is how close c must come to discover a POI (first-visit
// Recon XP, scout missions): 84 m stretched by Recon's discovery_range.
// "Inside a discovered POI" (poisNear) stays the fixed 84 m. Caller holds s.mu.
func (s *Server) discoveryMeters(c *client) float64 {
	return scoutDiscoveryMeters * (1 + c.reconRange)
}

// poisWithin lists the layout zones within r metres (great-circle) of pos.
func (s *Server) poisWithin(pos [3]float64, r float64) []string {
	unit := terrain.Normalize(pos)
	var ids []string
	for id, z := range s.reg.Zones {
		if z.Layout == nil {
			continue
		}
		dot := unit.Dot(terrain.Normalize(terrain.Vec(z.OriginDir)))
		if dot > 1 {
			dot = 1
		}
		if math.Acos(dot)*s.reg.Planet.Radius <= r {
			ids = append(ids, id)
		}
	}
	return ids
}

// inDiscoveredPOI reports whether pos lies inside a POI c has discovered.
// Caller holds s.mu (reads c.discovered).
func (s *Server) inDiscoveredPOI(c *client, pos [3]float64) bool {
	for _, id := range s.poisNear(pos) {
		if c.discovered[id] {
			return true
		}
	}
	return false
}

// loadSkillCaches mirrors the persisted discovered set under s.mu at join.
func (s *Server) loadSkillCaches(c *client) {
	var discovered []string
	c.ident.Mutate(func(p *store.Player) {
		discovered = append([]string{}, p.Skills.Discovered...)
	})
	set := make(map[string]bool, len(discovered))
	for _, d := range discovered {
		set[d] = true
	}
	s.mu.Lock()
	c.discovered = set
	s.mu.Unlock()
	s.refreshSkillMults(c) // a reconnecting player arrives already trained
	s.refreshGear(c)       // and already carrying (Phase 30)
}

type lootRequest struct {
	Target uint32 `json:"target"`
	Action string `json:"action"`
	Slot   *int   `json:"slot"`
	Item   string `json:"item"`
}

func (r lootRequest) valid() bool {
	switch r.Action {
	case "take":
		return r.Slot != nil && *r.Slot >= 0 && r.Item != ""
	case "view", "all", "": // Old clients send only the target for take-all.
		return r.Slot == nil && r.Item == ""
	}
	return false
}

// Both preview and transfer run with the identity and world locks held.
func (s *Server) lootLocked(c *client, p *store.Player, req lootRequest, receipt map[string]int) (int, []store.Stack, string) {
	e := s.world.Ents[req.Target]
	if e == nil || e.Kind != sim.EntityKind(protocol.EntityTypeLoot) {
		return 0, nil, "gone"
	}
	st, ok := e.Data.(*sim.LootState)
	if !ok || st.Claimed {
		return 0, nil, "gone"
	}
	if c.seat != 0 || c.entity.State.Pos.Sub(e.Pos).Len() > sim.LootPickupRadius {
		return 0, nil, "out_of_range"
	}
	if st.HoldTicks > 0 {
		return 0, nil, "busy"
	}
	if req.Action == "view" {
		return 0, st.Contents(), ""
	}
	slot := -1
	if req.Action == "take" {
		slot = *req.Slot
		rows := st.Contents()
		if slot >= len(rows) || rows[slot].Item != req.Item {
			return 0, nil, "changed"
		}
	}
	count := sim.CollectLootSlot(s.world, e, c.entity.State.Pos, p, s.reg, receipt, slot)
	if count == 0 {
		return 0, nil, "no_space"
	}
	s.syncWorldEnts()
	if !st.Dropped {
		c.awardLocked("scavenging", int64(count)*s.reg.Awards.PickupXPPerItem)
	}
	if s.world.Ents[req.Target] != nil {
		return count, st.Contents(), ""
	}
	return count, nil, ""
}
