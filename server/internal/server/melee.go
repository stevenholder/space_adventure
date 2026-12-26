// Melee, the weapon swap and thrown charges (docs/GDD.md "Melee",
// "Throwables"; PROTOCOL.md `wield`, `explosion`). A player carries a gun
// in `primary` and a hand weapon in `melee`; `wield` picks which one is in
// the hand, and `fire` does whatever the hand holds -- a hitscan shot or a
// swing. The `equipped` event has always meant "what this body holds", so
// a swap is just another `equipped`.
package server

import (
	"encoding/json"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

const slotMelee = "melee"

// swapTicks is how long another weapon takes to be ready: swap_down 0.2 s and
// swap_up 0.3 s (docs/MOVES.md "Weapon swap"), less 2 ticks for a `fire` that
// arrives a little sooner after its `wield` than it was sent.
const swapTicks = 10 - 2

// swapped starts the swap when what c holds is another weapon than before (a
// mod or a skin on the same one is none). Caller holds s.mu.
func (s *Server) swapped(c *client, before, after store.Stack) {
	if before.Item != after.Item || before.UID != after.UID {
		c.entity.SwapUntil = s.tickNo + swapTicks
	}
}

// heldItem is what a body with these slots holds: the melee weapon when it
// asked for it (or carries no gun), else the gun. Zero when neither.
func heldItem(eq map[string]store.Stack, wantMelee bool) store.Stack {
	if wantMelee && eq[slotMelee].Item != "" {
		return eq[slotMelee]
	}
	if eq[slotPrimary].Item != "" {
		return eq[slotPrimary]
	}
	return eq[slotMelee]
}

// lookOf is what other bodies see of a worn or held stack: the item id, and
// NUL + the skin when it wears one (PROTOCOL `equipped`/`worn`, Phase 29).
// "" for nothing.
func lookOf(st store.Stack) string {
	look := st.Item
	if st.Skin != "" {
		look += "\x00" + st.Skin
	}
	return look + fittedTail(st) // Phase 32: attach.go
}

// held is c's item in hand, off a fresh identity snapshot.
func (c *client) held() store.Stack {
	return heldItem(c.ident.Snapshot().Equipped, c.wieldMelee.Load())
}

// wieldCmd is OpWield: {"slot":"primary"|"melee"} picks the hand. The
// result names the item actually held (a missing weapon falls back to the
// other slot), and a change is broadcast as `equipped`.
func (s *Server) wieldCmd(c *client, req protocol.Cmd) protocol.CmdResult {
	res := protocol.CmdResult{Seq: req.Seq, Opcode: req.Opcode}
	var body struct {
		Slot string `json:"slot"`
	}
	if !decodeStrict(req.Data, &body) || (body.Slot != slotPrimary && body.Slot != slotMelee) {
		res.Status = protocol.StatusMalformed
		return res
	}
	eq := c.ident.Snapshot().Equipped
	before := heldItem(eq, c.wieldMelee.Load())
	c.wieldMelee.Store(body.Slot == slotMelee)
	after := heldItem(eq, c.wieldMelee.Load())
	s.mu.Lock()
	s.swapped(c, before, after)
	if lookOf(after) != lookOf(before) {
		s.broadcast(equippedFrame(c.entity.ID, lookOf(after)))
	}
	s.mu.Unlock()
	res.Status = protocol.StatusOK
	res.Data, _ = json.Marshal(map[string]any{"slot": body.Slot, "item": after.Item})
	return res
}

// kill is one death a player caused, paid after s.mu is released (mission
// and bounty credit take identity locks, which never nest under s.mu).
type kill struct {
	killer  *client
	members []*client
	arch    string
	victim  uint32
}

// payKills runs the credit for kills. s.mu must NOT be held.
func (s *Server) payKills(kills []kill) {
	for _, k := range kills {
		s.missionKillCredit(k.members, k.arch)
		s.bountyResolveKill(k.killer, k.victim)
	}
}

// hitEntLocked lands strike st on world entity id for player c at zone z
// (Phase 30: through the entity's armor): health, the `hit` event, skill
// XP, and on a kill the loot hooks and kill XP. Returns the kill to pay,
// nil when the victim lives. Caller holds s.mu.
func (s *Server) hitEntLocked(c *client, skill string, id uint32, point sim.Vec, st sim.Strike, z sim.Zone) *kill {
	e := s.world.Ents[id]
	if e == nil || !sim.Hittable(e) || st.Damage <= 0 {
		return nil
	}
	struck := sim.Resolve(st, z, s.protectEnt(id))
	dmg := struck.Damage
	before := e.Health
	e.Health -= dmg
	if e.Health < 0 {
		e.Health = 0
	}
	data := protocol.HitData(c.entity.ID, v3f32([3]float64(point)), uint16(dmg), uint16(e.Health), sim.HitFlags(false, struck))
	s.broadcast(protocol.EncodeEvent(protocol.Event{EntityID: id, EventID: protocol.EventHit, Data: data}))
	c.awardLocked(skill, int64(dmg)*s.reg.Awards.DamageXPPerPoint)
	s.provoked(c, s.npcOf(id))
	if e.Health > 0 {
		return nil
	}
	overkill := 0
	if before > 0 {
		overkill = dmg - before
	}
	// Phase 31: a humanoid goes down first (npcFell); a blast's overkill
	// past its max health, or a hit on one already down, kills.
	return s.npcFell(c, skill, id, false, z == sim.ZoneSpread, overkill)
}

// swing resolves a `fire` while a melee weapon is in hand: cadence, then
// every body in the arc — players too where PvP is on (Phase 31). The `attack` event
// (target 0) makes every client play the swing.
func (s *Server) swing(c *client, f protocol.Fire, m defs.Melee, uid int64) {
	s.mu.Lock()
	if c.seat != 0 || c.vitals.Downed() || c.vitals.Dead() || c.drags != nil || c.entity.State.HandsBusy() {
		s.mu.Unlock()
		return // no swinging from a seat, or from the ground
	}
	tick := s.tickNo
	interval := uint32(ticksOf(m.Interval))
	if tick < c.entity.SwapUntil {
		s.mu.Unlock()
		return
	}
	// LastSwingTick holds tick+1 so 0 can mean "never" even on tick 0.
	if c.entity.LastSwingTick != 0 && tick+2 < c.entity.LastSwingTick+interval {
		s.mu.Unlock()
		return // too soon (1 tick tolerance, like fire)
	}
	c.entity.LastSwingTick = tick + 1
	s.broadcastAttack(c.entity.ID, 0)
	// Phase 30: a blade loses 1 durability per SwingsPerWear swings,
	// counted on the instance (loop defaults).
	c.use(uid, sim.SwingsPerWear)

	pos := sim.Vec(c.entity.State.Pos)
	up := terrain.Normalize(pos)
	facing := sim.Vec{float64(f.Dir[0]), float64(f.Dir[1]), float64(f.Dir[2])}
	// ponytail: targets at their CURRENT positions, not rewound like a
	// shot; at 2-3 m reach and a wide arc the lag reads fine. Rewind via
	// s.history if close swings feel like misses.
	var kills []kill
	for _, t := range sim.SwingTargets(s.world, c.entity.ID, pos, up, facing, m, s.entityDef) {
		if k := s.hitEntLocked(c, "athletics", t.ID, t.Point, sim.Strike{Damage: m.Damage, Type: m.DamageType, Pen: m.Pen}, sim.ZoneTorso); k != nil {
			kills = append(kills, *k)
		}
	}
	for _, b := range s.pvpBodies(c) {
		if _, _, ok := sim.InArc(pos, up, facing, m, b.Feet, b.Height, b.Radius); ok {
			s.hurtPlayer(b.ID, sim.Strike{Damage: m.Damage, Type: m.DamageType, Pen: m.Pen}, sim.ZoneTorso, c.entity.ID, false, false)
		}
	}
	s.mu.Unlock()
	s.payKills(kills)
}

// npcSwing lands an NPC's melee weapon on every living, on-foot player in
// its arc (damagePlayer: armor, invulnerability, death), and on its rivals. Caller holds s.mu.
func (s *Server) npcSwing(n *npcAI, facing sim.Vec, m defs.Melee) {
	pos := sim.Vec(n.ent.Pos)
	up := terrain.Normalize(pos)
	for _, b := range s.liveBodies() {
		if _, _, ok := sim.InArc(pos, up, facing, m, b.Feet, b.Height, b.Radius); ok {
			s.damagePlayer(b.ID, s.npcStrike(n.arch, m.Damage, false), sim.ZoneTorso, n.ent.ID)
		}
	}
	if s.sided && sideOf(n.ent.Def) != "" {
		for _, t := range sim.SwingTargets(s.world, n.ent.ID, pos, up, facing, m, s.entityDef) {
			s.strikeRival(n, t.ID, t.Point, s.npcStrike(n.arch, m.Damage, false))
		}
	}
}

// liveBodies are the on-foot, living players as projectile/burst targets.
// Caller holds s.mu.
func (s *Server) liveBodies() []sim.Body {
	hb := s.reg.Entities["player"].Hitbox
	out := make([]sim.Body, 0, len(s.clients))
	for _, c := range s.clients {
		if c.entity != nil && c.seat == 0 && c.entity.Health > 0 {
			out = append(out, sim.Body{ID: c.entity.ID, Feet: sim.Vec(c.entity.State.Pos), Height: c.entity.State.HitHeight(hb.Height), Radius: hb.Radius})
		}
	}
	return out
}

// throwHand is how far ahead of and above the feet a charge leaves the
// hand: at the shoulder, a little in front, clear of the thrower's capsule.
const throwUp, throwAhead = 1.5, 0.5

// throwLocked puts a thrown charge into the world from c's hand along
// look. Caller holds s.mu.
func (s *Server) throwLocked(c *client, item string, t defs.Throw, look sim.Vec) {
	pos := sim.Vec(c.entity.State.Pos)
	up := terrain.Normalize(pos)
	dir := terrain.Normalize(look)
	from := pos.Add(up.Scale(throwUp)).Add(dir.Scale(throwAhead))
	s.worldID++
	e := &sim.Ent{
		ID:   s.worldID,
		Kind: sim.EntityKind(protocol.EntityTypeProjectile),
		Def:  item,
		Pos:  [3]float64(from),
		Vel:  [3]float64(dir.Scale(t.Speed)),
		Data: &sim.ProjectileState{
			Owner: c.entity.ID, Speed: t.Speed, Falls: true, Burst: item,
			LifeTicks: ticksOf(8), // a charge that never lands bursts in the air
		},
	}
	s.world.Add(e)
	s.fresh = append(s.fresh, e)
}

// burstLocked sets off a thrown charge (sim.StepCtx.Burst): the
// `explosion` event, then the area damage. A player's charge hurts world
// entities, and players where PvP is on (Phase 31; never the thrower —
// ponytail: no self-damage); an NPC's hurts players. Caller holds s.mu
// (it runs inside world.Step); kills queue for after the lock.
func (s *Server) burstLocked(at sim.Vec, owner uint32, item string) {
	def, ok := s.reg.Items[item]
	if !ok || def.Consumable == nil || def.Consumable.Throw == nil {
		return
	}
	t := *def.Consumable.Throw
	data := make([]byte, 0, 16+len(item))
	for i := 0; i < 3; i++ {
		data = appendF32(data, float32(at[i]))
	}
	data = appendF32(data, float32(t.Radius))
	data = append(data, item...)
	s.broadcast(protocol.EncodeEvent(protocol.Event{EntityID: owner, EventID: protocol.EventExplosion, Data: data}))

	thrower := s.clients[owner]
	for _, hit := range sim.BurstTargets(s.world, at, t, s.entityDef) {
		dmg := sim.BurstDamage(t, hit.Dist)
		if thrower != nil {
			strike := sim.Strike{Damage: dmg, Type: t.DamageType, Pen: t.Pen}
			if k := s.hitEntLocked(thrower, "marksmanship", hit.ID, hit.Point, strike, sim.ZoneSpread); k != nil {
				s.pendingKills = append(s.pendingKills, *k)
			}
		}
	}
	if thrower != nil {
		for _, b := range s.pvpBodies(thrower) {
			if _, d, ok := sim.InBurst(at, t.Radius, b.Feet, b.Height, b.Radius); ok {
				s.hurtPlayer(b.ID, sim.Strike{Damage: sim.BurstDamage(t, d), Type: t.DamageType, Pen: t.Pen}, sim.ZoneSpread, owner, false, true)
			}
		}
	}
	if thrower == nil {
		for _, b := range s.liveBodies() {
			if _, d, ok := sim.InBurst(at, t.Radius, b.Feet, b.Height, b.Radius); ok {
				s.damagePlayer(b.ID, sim.Strike{Damage: sim.BurstDamage(t, d), Type: t.DamageType, Pen: t.Pen}, sim.ZoneSpread, owner)
			}
		}
	}
}
