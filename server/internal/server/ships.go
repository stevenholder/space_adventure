// Phase 5 — ship ownership, gateway side (GDD "Ownership"); Phase 24 —
// the same rule for every vehicle item (GDD "Buildings and the dock").
//
// Ownership IS having the vehicle item (ship.v1, vehicle.rover): crafting
// it at a dock, refusals, inventory and reconnect persistence are the bag
// machinery unchanged. This file only makes the world agree with the
// inventory — one vehicle per owner per item, spawned when the item lands
// (a craft, a buy) and on join: in front of the owner's dock when they have
// one, else on the legacy pad (ships) or beside the world rover (rovers).

package server

import (
	"math"
	"slices"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// ownerKey is the stable identity a vehicle is keyed by: the token when the
// session has one, else a per-session key — an ephemeral player's
// "persistence" is the session, so their vehicle's is too.
func (c *client) ownerKey() string {
	if c.ident != nil && c.ident.token != "" {
		return c.ident.token
	}
	return "session:" + c.entity.Name
}

// hasVehicleItem reports whether p carries item.
func hasVehicleItem(p store.Player, item string) bool {
	for _, st := range p.Inventory {
		if st.Item == item && st.Qty > 0 {
			return true
		}
	}
	return false
}

// vehicleEntity is the world entity kind a vehicle item spawns: the entity
// def ("ship" or "vehicle") whose asset is the item's. "" = none.
func (s *Server) vehicleEntity(item string) string {
	it, ok := s.reg.Items[item]
	if !ok || it.Kind != "vehicle" {
		return ""
	}
	for _, def := range []string{"ship", "vehicle"} {
		if ed, ok := s.reg.Entities[def]; ok && ed.Asset != "" && ed.Asset == it.Asset {
			return def
		}
	}
	return ""
}

// ownedVehicle reports e's owner when it is an owned ship or rover.
func ownedVehicle(e *sim.Ent) (owner string, ok bool) {
	switch v := e.Data.(type) {
	case *sim.ShipState:
		return v.Owner, true
	case *sim.VehicleState:
		return v.Owner, true
	}
	return "", false
}

// ensureShip is ensureVehicle for the ship item.
func (s *Server) ensureShip(owner string) { s.ensureVehicle(owner, sim.ShipItemID) }

// ensureVehicle spawns owner's vehicle for item if the world does not hold
// one already, or only out of the owner's reach. Called after a craft, a
// purchase and on join — idempotent paths to the same invariant: item in
// inventory ⇒ vehicle in world. Reads s.world (not the per-tick worldEnts cache), so two calls inside one tick
// still spawn one.
func (s *Server) ensureVehicle(owner, item string) {
	kind := s.vehicleEntity(item)
	if kind == "" || owner == "" {
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()

	var ships, all []sim.Vec
	var dock *sim.Ent
	var adrift uint32 // an empty ship in space: its owner, on foot, could never reach it
	for _, id := range s.world.Order() {
		e := s.world.Ents[id]
		if e == nil {
			continue
		}
		if o, ok := ownedVehicle(e); ok {
			sh, isShip := e.Data.(*sim.ShipState)
			if o == owner && isShip == (kind == "ship") {
				if isShip && sh.Space && sh.Empty() {
					adrift = id
					continue
				}
				return // already in the world
			}
			all = append(all, sim.Vec(e.Pos))
			if isShip {
				ships = append(ships, sim.Vec(e.Pos))
			}
			continue
		}
		if st := structureOf(e); st != nil && dock == nil && st.Owner == owner && s.reg.Items[e.Def].Station == "dock" {
			dock = e
		}
	}

	if adrift != 0 {
		s.world.Remove(adrift)
	}

	var pos sim.Vec
	var quat sim.Quat
	switch {
	case dock != nil:
		dp := sim.Vec(dock.Pos)
		pos, quat = sim.SpawnAtDock(s.terrain, dp, yawForward(structureOf(dock).Yaw, terrain.Normalize(dp)), all)
	case kind == "ship":
		pos, quat = sim.SpawnShip(s.terrain, ships)
	default:
		pos, quat = sim.SpawnOwnedRover(s.terrain, all)
	}
	if crowded(pos, all) { // the row is full
		pos, quat = s.parkNear(pos, quat, all)
	}
	e := &sim.Ent{
		ID:     s.nextWorldID(),
		Kind:   sim.EntityKind(protocol.EntityTypeVehicle),
		Pos:    [3]float64(pos),
		Quat:   [4]float64(quat),
		Health: s.reg.Entities[kind].MaxHealth,
		Def:    kind,
	}
	if kind == "ship" {
		e.Kind = sim.EntityKind(protocol.EntityTypeShip)
		e.Flags = protocol.FlagGrounded
		sh := sim.NewShipState(owner)
		sh.OwnerName = s.ownerNames[owner]
		e.Data = sh
	} else {
		v := sim.NewVehicleState()
		v.Owner = owner
		v.OwnerName = s.ownerNames[owner]
		e.Data = v
	}
	s.world.Add(e)
	// syncWorldEnts announces it to every connected client on the next
	// tick; worldEnts itself is rebuilt there too, from world.Order().
}

// parkSep is how far apart vehicles are parked: no two hulls (a ship is 7.6 m
// long) touch, whichever way they face. Two put into one another are thrown
// far apart, up to where nobody can reach them.
const parkSep = 8.0

func crowded(p sim.Vec, taken []sim.Vec) bool {
	return slices.ContainsFunc(taken, func(o sim.Vec) bool { return o.Sub(p).Len() < parkMinSep })
}

// parkMinSep is what the rows keep (sim padMinSep): side by side.
const parkMinSep = 6.0

// parkNear is the nearest clear ground around a place in a full row, in rings
// of 10 m. Under s.mu.
func (s *Server) parkNear(at sim.Vec, quat sim.Quat, taken []sim.Vec) (sim.Vec, sim.Quat) {
	up := terrain.Normalize(at)
	ahead := yawForward(0, up)
	side := terrain.Cross(up, ahead)
	for r := 10.0; r <= 150; r += 10 {
		n := int(2 * math.Pi * r / 10)
		for i := range n {
			a := 2 * math.Pi * float64(i) / float64(n)
			dir := terrain.Normalize(at.Add(ahead.Scale(r * math.Cos(a))).Add(side.Scale(r * math.Sin(a))))
			if !s.terrain.Walkable(dir) {
				continue
			}
			p := dir.Scale(s.terrain.SampleRadius(dir))
			clear := func(o sim.Vec) bool { return o.Sub(p).Len() >= parkSep }
			ok := !slices.ContainsFunc(taken, func(o sim.Vec) bool { return !clear(o) })
			for _, c := range s.clients {
				ok = ok && (c.entity == nil || clear(sim.Vec(c.entity.State.Pos)))
			}
			for _, e := range s.world.Ents { // buildings and people
				ok = ok && clear(sim.Vec(e.Pos))
			}
			middle := p.Add(dir.Scale(sim.ShipBoxH))
			for _, c := range s.solid {
				ok = ok && !sim.ColliderWithin(middle, parkSep/2, c)
			}
			if ok {
				forward := terrain.Normalize(ahead.Sub(dir.Scale(ahead.Dot(dir))))
				return p, sim.QuatFromBasis(terrain.Cross(dir, forward), dir, forward)
			}
		}
	}
	return at, quat
}

// syncOwnedVehicles is the per-client hook: make the world match the
// inventory, one vehicle per vehicle item carried. Safe to call often;
// ensureVehicle early-returns. Called with s.mu NOT held.
func (s *Server) syncOwnedVehicles(c *client) {
	if c.ident == nil || c.entity == nil || s.inSpace() { // in space it came by ship, and a rover has no ground
		return
	}
	p := c.ident.Snapshot()
	owner := c.ownerKey()
	s.mu.Lock()
	if s.ownerNames == nil {
		s.ownerNames = map[string]string{}
	}
	s.ownerNames[owner] = p.Name // the spawn row's owner name (spawnData)
	s.mu.Unlock()
	seen := map[string]bool{}
	for _, st := range p.Inventory {
		if st.Qty > 0 && !seen[st.Item] && s.reg.Items[st.Item].Kind == "vehicle" {
			seen[st.Item] = true
			s.ensureVehicle(owner, st.Item)
		}
	}
}
