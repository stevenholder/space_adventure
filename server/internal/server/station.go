// The station that the space host simulates (docs/SERVER-MESH.md "The
// station"): a deck over which the ground rules hold, so that ships land there
// and people step out, walk and come back to it.
package server

import (
	"math"

	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// padClear is how far a parked ship keeps from the next: its length and some.
const padClear = 9.0

// onDeck is a body standing at x, z of the station's floor.
func (s *Server) onDeck(at [2]float64) sim.State {
	p := sim.Vec(s.station.Pos).Add(sim.Vec{at[0], 0, at[1]})
	return sim.SpawnStateAt(s.terrain.At(p), terrain.Normalize(p))
}

// canStepOut is whether a seated body has something to stand on where it gets
// out: always on a planet, in space only on a deck. Under s.mu.
func (s *Server) canStepOut(c *client) bool {
	if !s.inSpace() {
		return true
	}
	ship, _ := s.vehicleByID(c.seatVehicle)
	if ship == nil || ship.Flags&protocol.FlagGrounded == 0 {
		return false
	}
	st := sim.DisembarkState(sim.VehicleDef(ship), s.terrain, sim.Vec(ship.Pos), sim.Quat(ship.Quat))
	return s.terrain.At(st.Pos).Deck != nil
}

// stationKeep brings a body back that is on foot in space and not on the
// deck: there is nothing out there to stand on, or to walk back on. Under s.mu.
func (s *Server) stationKeep(c *client) {
	if s.station == nil || !s.inSpace() || s.terrain.At(c.entity.State.Pos).Deck != nil {
		return
	}
	c.entity.State = s.clearSpawnAt(c.entity.ID, s.onDeck(s.station.Arrive))
}

// savedHere is the character's saved place if it is in this one.
func (s *Server) savedHere(c *client) *mesh.SafePlace {
	if c.taken == nil || c.taken.Safe == nil || c.taken.Safe.Place != s.mesh.place.ID {
		return nil
	}
	return c.taken.Safe
}

// shipOf is owner's ship with nobody at the stick, or nil. Under s.mu.
func (s *Server) shipOf(owner string) *sim.Ent {
	for _, id := range s.world.Order() {
		if v, ok := s.world.Ents[id].Data.(*sim.ShipState); ok && v.Owner == owner && v.Seats[1] == 0 {
			return s.world.Ents[id]
		}
	}
	return nil
}

// standInStation puts a joining character back on the deck where it stood. It
// must have a way home: if its ship is not here any more, one is parked for
// it. False: it did not stand here, or there is no pad free, and it joins in a
// ship. Under s.mu, before the character is published.
func (s *Server) standInStation(c *client) bool {
	safe := s.savedHere(c)
	if s.station == nil || safe == nil || !safe.Foot || s.terrain.At(safe.Pos).Deck == nil {
		return false
	}
	if owner := c.ownerKey(); s.shipOf(owner) == nil && !s.parkShip(owner, c.entity.Name) {
		return false
	}
	p := sim.Vec(safe.Pos)
	c.entity.State = s.clearSpawnAt(c.entity.ID, sim.SpawnStateAt(s.terrain.At(p), terrain.Normalize(p)))
	c.entity.PrevLook = c.entity.State.Facing
	return true
}

// parkShip puts owner's ship on the first pad without a ship on it. Under s.mu.
func (s *Server) parkShip(owner, name string) bool {
next:
	for _, pad := range s.station.Pads {
		at := s.onDeck(pad).Pos
		for _, e := range s.world.Ents {
			if e.Kind == sim.EntityKind(protocol.EntityTypeShip) && sim.Vec(e.Pos).Sub(at).Len() < padClear {
				continue next
			}
		}
		for _, o := range s.clients {
			if o.seat == 0 && math.Hypot(o.entity.State.Pos[0]-at[0], o.entity.State.Pos[2]-at[2]) < padClear/2 {
				continue next // not on somebody's head
			}
		}
		e := s.addShip(0, owner, name, at, sim.Vec{}, [4]float64{0, 0, 0, 1}, s.reg.Vehicles[sim.ShipItemID].Health)
		v := e.Data.(*sim.ShipState)
		v.Grounded, v.Space, e.Flags = true, false, protocol.FlagGrounded
		s.syncWorldEnts()
		return true
	}
	return false
}
