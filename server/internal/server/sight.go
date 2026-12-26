package server

import (
	"cmp"
	"slices"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
)

// On a planet with a world file live thousands of people. A player is told of
// those near enough to be drawn, and who is far from every player stands still
// (docs/PROTOCOL.md "What a player is told of").
const (
	sightIn  = 550.0 // m: they appear. The client draws nobody beyond 500 m
	sightOut = 620.0 // and are forgotten again
	wakeIn   = 700.0

	sightEvery = 10 // ticks between two looks around
	sightStep  = 30 // m a player moves before the next look comes early
	sightBatch = 24 // how many appear in one tick, the nearest first
)

// far reports whether e is one of those a player is told of only when near:
// people, animals, resource nodes, loot and shots. Players, vehicles and what
// players have built are few, and the map shows them. Under s.mu.
func (s *Server) far(e *sim.Ent) bool {
	if s.pack == nil || e.Shown {
		return false
	}
	switch uint16(e.Kind) {
	case protocol.EntityTypeNPC, protocol.EntityTypeNode, protocol.EntityTypeLoot, protocol.EntityTypeProjectile:
		return true
	}
	return false
}

// told is whether c knows of e. Under s.mu.
func (s *Server) told(c *client, e *sim.Ent) bool { return !s.far(e) || c.sees[e.ID] }

// tell sends frame, which is about e, to those who know of it. Under s.mu.
func (s *Server) tell(e *sim.Ent, frame []byte) {
	for _, c := range s.clients {
		if s.told(c, e) {
			c.send(msg{data: frame})
		}
	}
}

// inSight is whether e, new to c, is near enough. Under s.mu.
func (s *Server) inSight(c *client, e *sim.Ent) bool {
	return !s.far(e) || distSq(e.Pos, c.entity.State.Pos) < sightIn*sightIn
}

// see notes that c is being told of e. Under s.mu.
func (s *Server) see(c *client, e *sim.Ent) {
	if s.far(e) {
		if c.sees == nil {
			c.sees = map[uint32]bool{}
		}
		c.sees[e.ID] = true
		c.appeared = append(c.appeared, e.ID)
	}
}

// entFrames is everything a client must know about e before it comes in a
// snapshot. Under s.mu.
func (s *Server) entFrames(frames [][]byte, e *sim.Ent) [][]byte {
	frames = append(frames, protocol.EncodeSpawn(protocol.Spawn{
		EntityID:   e.ID,
		EntityType: uint16(e.Kind),
		Data:       spawnData(e),
	}))
	frames = append(frames, s.loadFrames(e)...)
	// An NPC archetype can wear armor and hair (npcs.json `worn`): same event as
	// a player's, right after the spawn it belongs to.
	if a, ok := s.reg.NPCs[e.Def]; ok {
		if h := s.npcHeld(e.ID, a); h != "" {
			frames = append(frames, equippedFrame(e.ID, h))
		}
		for _, slot := range wornSlots {
			if item := a.Worn[slot]; item != "" {
				frames = append(frames, wornFrame(e.ID, slot, item))
			}
		}
		if hair := a.Worn[slotHair]; hair != "" { // a look, not an equipment slot
			frames = append(frames, wornFrame(e.ID, slotHair, hair))
		}
	}
	return frames
}

// lookAround tells the players of who came into their sight and who left it,
// and lets those sleep whom nobody can see. After syncWorldEnts. Under s.mu.
func (s *Server) lookAround(tick uint32) {
	if s.pack == nil {
		return
	}
	if tick%sightEvery == 0 || tick == 1 {
		for _, e := range s.worldEnts {
			if e.Kind != sim.EntityKind(protocol.EntityTypeNPC) {
				continue
			}
			asleep := true
			for _, c := range s.clients {
				if distSq(e.Pos, c.entity.State.Pos) < wakeIn*wakeIn {
					asleep = false
					break
				}
			}
			if asleep && !e.Asleep {
				e.Vel = [3]float64{}
			}
			e.Asleep = asleep
		}
	}
	for _, c := range s.list {
		if c.more || (tick+c.id)%sightEvery == 0 || distSq(c.lookedFrom, c.entity.State.Pos) > sightStep*sightStep {
			s.look(c)
		}
	}
}

func (s *Server) look(c *client) {
	type near struct {
		e *sim.Ent
		d float64
	}
	c.lookedFrom = c.entity.State.Pos
	var in []near
	var frames [][]byte
	for _, e := range s.worldEnts {
		if !s.far(e) {
			continue
		}
		d := distSq(e.Pos, c.entity.State.Pos)
		if c.sees[e.ID] {
			if d > sightOut*sightOut {
				delete(c.sees, e.ID)
				c.vanished = append(c.vanished, e.ID)
				frames = append(frames, protocol.EncodeDespawn(protocol.Despawn{EntityID: e.ID}))
			}
		} else if d < sightIn*sightIn {
			in = append(in, near{e, d})
		}
	}
	c.more = len(in) > sightBatch
	if c.more {
		slices.SortFunc(in, func(a, b near) int { return cmp.Compare(a.d, b.d) })
		in = in[:sightBatch]
	}
	for _, n := range in {
		frames = s.entFrames(frames, n.e)
		s.see(c, n.e)
	}
	if len(frames) > 0 {
		c.send(msg{replay: frames})
	}
}

func distSq(a, b [3]float64) float64 {
	x, y, z := a[0]-b[0], a[1]-b[1], a[2]-b[2]
	return x*x + y*y + z*z
}
