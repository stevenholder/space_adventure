// The stations that a host simulates (docs/SERVER-MESH.md "The station"), open
// space's or those over its planet: a deck over which the ground rules hold, so
// that ships land there and people step out, walk and come back to it.
package server

import (
	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// padClear is how far a parked ship keeps from the next: its length and some.
const padClear = 9.0

// spaceport is the station of open space, nil on a planet: there the ground is
// where one comes back to.
func (s *Server) spaceport() *defs.Station {
	if !s.space || len(s.stations) == 0 {
		return nil
	}
	return s.stations[0]
}

// onDeck is a body standing at x, z of a station's floor.
func (s *Server) onDeck(st *defs.Station, at [2]float64) sim.State {
	p := sim.Vec(st.At(at[0], 0, at[1]))
	return sim.SpawnStateAt(s.terrain.At(p), terrain.Normalize(p))
}

// canStepOut is whether a seated body has something to stand on where it gets
// out: always on a planet, in space only on a deck. Under s.mu.
func (s *Server) canStepOut(c *client) bool {
	ship, _ := s.vehicleByID(c.seatVehicle)
	if f := s.ferryOf(s.vehicleOf(ship)); f != nil {
		return f.open
	}
	if !s.inSpace() {
		return true
	}
	if ship == nil || ship.Flags&protocol.FlagGrounded == 0 {
		return false
	}
	st := sim.DisembarkState(sim.VehicleDef(ship), s.terrain, sim.Vec(ship.Pos), sim.Quat(ship.Quat), nil)
	return s.terrain.At(st.Pos).Deck != nil
}

// stationKeep brings a body back that is on foot in space and not on the
// deck: there is nothing out there to stand on, or to walk back on. Under s.mu.
func (s *Server) stationKeep(c *client) {
	st := s.spaceport()
	if st == nil || s.terrain.At(c.entity.State.Pos).Deck != nil {
		return
	}
	c.entity.State = s.clearSpawnAt(c.entity.ID, s.onDeck(st, st.Arrive))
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

// standInSpace puts a joining character that sits in nothing on the station's
// deck: where it stood, or where one arrives. The loaner takes it home. Under
// s.mu, before the character is published.
func (s *Server) standInSpace(c *client, safe *store.SafePlace) {
	st := s.spaceport()
	if st == nil { // nothing to stand on
		v := s.newLoaner()
		s.stand(v, 0, s.openSpace(), sim.Quat{0, 0, 0, 1})
		s.syncWorldEnts()
		s.seat(c, v, 1)
		return
	}
	at := s.onDeck(st, st.Arrive)
	if safe != nil && safe.Foot && s.terrain.At(safe.Pos).Deck != nil {
		p := sim.Vec(safe.Pos)
		at = sim.SpawnStateAt(s.terrain.At(p), terrain.Normalize(p))
	}
	c.entity.State = s.clearSpawnAt(c.entity.ID, at)
	c.entity.PrevLook = c.entity.State.Facing
}
