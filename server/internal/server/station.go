// The stations over a host's planet (docs/SERVER-MESH.md "The station"): a deck over which the ground rules hold, so
// that ships land there and people step out, walk and come back to it. Open space
// has none, and nobody is on foot there.
package server

import (
	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// padClear is how far a parked ship keeps from the next: its length and some.
const padClear = 9.0

// onDeck is a body standing at x, z of a station's floor.
func (s *Server) onDeck(st *defs.Station, at [2]float64) sim.State {
	p := sim.Vec(st.At(at[0], 0, at[1]))
	return sim.SpawnStateAt(s.terrain.At(p), terrain.Normalize(p))
}

// canStepOut is whether a seated body has something to stand on where it gets
// out: always on a planet, never in space. From a ship over a deck, or resting
// half over its edge, it is the deck, not the ground far below. Under s.mu.
func (s *Server) canStepOut(c *client) bool {
	ship, _ := s.vehicleByID(c.seatVehicle)
	if f := s.ferryOf(s.vehicleOf(ship)); f != nil {
		return f.open
	}
	if s.inSpace() || ship == nil || !s.terrain.NearDeck(ship.Pos, padClear) {
		return !s.inSpace()
	}
	st := sim.DisembarkState(sim.VehicleDef(ship), s.terrain, sim.Vec(ship.Pos), sim.Quat(ship.Quat), s.collidersNear(ship.ID, sim.Vec(ship.Pos)))
	return s.terrain.At(st.Pos).Deck != nil
}

// noGround is whether nothing can lie or stand where c is: open space, and the
// deck of a station, from which it would end up on the planet below.
func (s *Server) noGround(c *client) bool {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.inSpace() || s.terrain.At(c.entity.State.Pos).Deck != nil
}

// stationKeep seats whoever is on foot in space in a loaner: there is nothing
// out there to stand on. Under s.mu.
func (s *Server) stationKeep(c *client) {
	if s.space && c.seat == 0 && !c.vitals.Dead() {
		s.standInSpace(c)
	}
}

// savedHere is the character's saved place if it is in this one, nil if not.
// saved is the row's, for a single host.
func (s *Server) savedHere(c *client, saved *store.SafePlace) *store.SafePlace {
	if c.taken != nil {
		saved = c.taken.Safe
	}
	if saved == nil || saved.Place != s.Place() {
		return nil
	}
	return saved
}

// standOnStation puts a joining character that left on foot on a station's deck
// back where it stood. Under s.mu, before the character is published.
func (s *Server) standOnStation(c *client, safe *store.SafePlace) {
	if safe == nil || !safe.Foot || s.terrain.At(safe.Pos).Deck == nil {
		return
	}
	p := sim.Vec(safe.Pos)
	c.entity.State = s.clearSpawnAt(c.entity.ID, sim.SpawnStateAt(s.terrain.At(p), terrain.Normalize(p)))
	c.entity.PrevLook = c.entity.State.Facing
}

// standInSpace seats a character that sits in nothing in a loaner, close to
// Haven and with nobody else aboard. Under s.mu.
func (s *Server) standInSpace(c *client) {
	v := s.newLoaner()
	s.stand(v, 0, s.openSpace(), sim.Quat{0, 0, 0, 1})
	s.syncWorldEnts()
	s.seat(c, v, 1)
}
