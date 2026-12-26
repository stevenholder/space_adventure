// Phase 4 — board/disembark validation, occupancy, control repoint
// (ROADMAP tasks 8 and 10). The rules are GDD "Seats and occupancy",
// applied to the rover as written; the wire semantics are PROTOCOL
// "board / disembark": events, processed in receive order, every request
// answered by a unicast seat_result, and the occupancy change itself is
// whatever the next snapshot says.

package server

import (
	"time"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// boardDist is board_dist (GDD "Seats and occupancy"): the requesting body
// must be within 8 m of the vehicle origin, server-measured at the tick the
// request is processed.
const boardDist = 8.0

// board handles one board request, from outside or from another seat of the
// same vehicle. First request processed wins the seat; the loser is told no.
// Who may sit where is docs/VEHICLES.md "Who may do what": taking the controls
// of somebody's vehicle, where that is allowed, makes it yours.
func (s *Server) board(c *client, b protocol.Board) {
	s.mu.Lock()
	result := protocol.SeatInvalid
	ent, bank := s.vehicleByID(b.VehicleID)
	v := s.vehicleOf(ent)
	inside := c.seat != 0
	if v != nil && bank.ValidSeat(b.Seat) && (!inside || c.seatVehicle == b.VehicleID) &&
		!c.vitals.Downed() && !c.vitals.Dead() && c.drags == nil { // Phase 31: no boarding from the ground
		ok, theirs := true, false
		if b.Seat == 1 {
			ok, theirs = s.controls(c, v, inside)
		}
		f := s.ferryOf(v)
		switch {
		case !inside && sim.Vec(ent.Pos).Sub(c.entity.State.Pos).Len() > boardDist:
			result = protocol.SeatOutOfRange
		case bank.Seats[b.Seat] != 0 || v.busy() || bank.ForCrew(b.Seat):
			result = protocol.SeatOccupied
		case !ok || !inside && s.shutTo(c, v) || f != nil && !inside && !f.open:
			result = protocol.SeatLocked
		default:
			bank.Seats[c.seat] = 0 // index 0 is no seat
			bank.Seats[b.Seat] = c.entity.ID
			c.seatVehicle, c.seat = b.VehicleID, b.Seat
			c.sat = s.seatedIn(c, v)
			result = protocol.SeatGranted
			v.UsedMs, v.empty = nowMs(), time.Time{}
			if theirs {
				s.take(c, v)
			}
			s.vehicleChanged(v)
		}
	}
	c.send(msg{data: protocol.EncodeSeatResult(protocol.SeatResult{
		EntityID: b.VehicleID, Seat: b.Seat, Result: result,
	})})
	s.mu.Unlock()
	if result == protocol.SeatGranted {
		s.comesBackTo(c)
	}
}

// seatedIn is the place to come back to of somebody who signs out where c sits.
func (s *Server) seatedIn(c *client, v *vehicle) *store.SafePlace {
	return &store.SafePlace{Place: s.Place(), Pos: v.ent.Pos, Quat: v.ent.Quat, Vehicle: v.ID, Seat: c.seat}
}

// comesBackTo puts where c sits on its row. A mesh host does that with every
// save (safePlace). No lock held; only c's own reader changes c.sat now.
func (s *Server) comesBackTo(c *client) {
	if s.mesh == nil && c.ident != nil {
		c.ident.Mutate(func(p *store.Player) { p.Safe = c.sat })
	}
}

// heldShip is a ship whose crossing is being decided (travel.go).
func heldShip(e *sim.Ent) bool {
	v, ok := e.Data.(*sim.ShipState)
	return ok && v.Held
}

// disembark frees the requester's seat and places the body per the GDD
// disembark rule. Always available, at any speed — C32: nobody is trapped.
func (s *Server) disembark(c *client) {
	s.mu.Lock()
	if c.seat == 0 || !s.canStepOut(c) {
		c.send(msg{data: protocol.EncodeSeatResult(protocol.SeatResult{
			EntityID: c.entity.ID, Result: protocol.SeatInvalid,
		})})
		s.mu.Unlock()
		return
	}
	seat := c.seat
	if ent, bank := s.vehicleByID(c.seatVehicle); bank != nil {
		st := sim.DisembarkState(bank.Def, s.terrain, sim.Vec(ent.Pos), sim.Quat(ent.Quat), s.collidersNear(ent.ID, sim.Vec(ent.Pos)))
		c.entity.State = st
		c.entity.PrevLook = st.Facing
	}
	s.freeSeat(c)
	c.sat = nil
	c.send(msg{data: protocol.EncodeSeatResult(protocol.SeatResult{
		EntityID: c.entity.ID, Seat: seat, Result: protocol.SeatGranted,
	})})
	s.mu.Unlock()
	s.comesBackTo(c)
}

// freeSeat releases c's seat if it holds one. Nothing else happens on purpose:
// the vehicle's input zeroes next tick (tick() resets it every tick), so the
// same step runs with zero input and it coasts to a stop. Caller holds s.mu.
func (s *Server) freeSeat(c *client) {
	if c.seat == 0 {
		return
	}
	if ent, bank := s.vehicleByID(c.seatVehicle); bank != nil {
		bank.Seats[c.seat] = 0
		if v := s.vehicleOf(ent); v != nil {
			v.UsedMs = nowMs()
			s.lockItself(v)
			s.vehicleChanged(v)
		}
	}
	c.seatVehicle, c.seat = 0, 0
}

// sitBack puts a joining character back into the vehicle it signed out in, in
// its own seat or the next free one that is not the controls. False: it is not
// here any more, or full. Under s.mu, before c is published.
func (s *Server) sitBack(c *client, safe *store.SafePlace) bool {
	if safe == nil || safe.Vehicle == "" || safe.Place != s.Place() {
		return false
	}
	v := s.vehicles[safe.Vehicle]
	if v == nil || v.gone || v.State == store.VehicleTowed || v.busy() {
		return false
	}
	if v.ent == nil { // away: it is back where it was, with whoever was in it
		s.stand(v, 0, sim.Vec(v.Pos), sim.Quat(v.Quat))
		s.syncWorldEnts()
	}
	bank := v.bank()
	free := func(seat uint16) bool {
		if !bank.ValidSeat(seat) || bank.Seats[seat] != 0 || bank.ForCrew(seat) {
			return false
		}
		if seat != 1 {
			return true
		}
		// The controls of what somebody took meanwhile are not theirs to sit
		// down at without anybody seeing it.
		ok, theirs := s.controls(c, v, true)
		return ok && (!theirs || !v.atRest())
	}
	seat := safe.Seat
	for n := uint16(2); !free(seat); n++ {
		if int(n) > bank.Crew() {
			return false
		}
		seat = n
	}
	s.seat(c, v, seat)
	return true
}

// seat sits a joining character down. Under s.mu.
func (s *Server) seat(c *client, v *vehicle, seat uint16) {
	e, bank := v.ent, v.bank()
	bank.Seats[seat] = c.id
	v.UsedMs, v.empty = nowMs(), time.Time{}
	c.seatVehicle, c.seat = e.ID, seat
	c.sat = s.seatedIn(c, v)
	c.shipPos, c.shipQuat = e.Pos, e.Quat
	c.entity.State.Pos = sim.ComposeSeat(bank.Def, sim.Vec(e.Pos), sim.Quat(e.Quat), seat)
	c.entity.State.Grounded = false
}

// vehicleByID finds a world vehicle (rover OR ship — anything whose state
// carries seats) and its seat bank. Non-vehicles and unknown ids return
// nil — a board request naming a shopkeeper is result 3, not a panic.
// Caller holds s.mu.
func (s *Server) vehicleByID(id uint32) (*sim.Ent, *sim.SeatBank) {
	for _, e := range s.worldEnts {
		if e.ID == id {
			if v, ok := e.Data.(sim.Seater); ok {
				return e, v.Bank()
			}
			return nil, nil
		}
	}
	return nil, nil
}
