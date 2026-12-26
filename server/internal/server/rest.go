package server

import (
	"math"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
)

// A ship stays for days after its owner's last visit, so a port has hundreds of
// vehicles that do nothing. One that has not moved for restTicks, with nobody
// at its controls, rests: it is stepped once in restTicks, for whatever changed
// under it, and every tick again while another vehicle moves near it. Bodies do
// not count: a parked vehicle does not give way to them (collidersNear).
const restTicks = sim.TickHz

// restNear is how close two hulls come before the one at rest is stepped again.
const restNear = 2

// resting is what a vehicle's record keeps for it.
type resting struct {
	still     int // ticks since it last moved, or somebody was at its controls
	pos       sim.Vec
	quat      sim.Quat
	colliders []protocol.Collider // its hull at pos and quat
	balls     []ball
	reach     float64 // how far the hull goes from pos at most
}

// reachOf is how far balls go from pos at most.
func reachOf(pos sim.Vec, balls []ball) (r float64) {
	for _, b := range balls {
		r = math.Max(r, b.at.Sub(pos).Len()+b.r)
	}
	return r
}

// solidVehicle adds e's hull to what is solid this tick, from the last one if
// it stands as it did, and notes whether it moves.
func (s *Server) solidVehicle(e *sim.Ent) {
	pos, quat := sim.Vec(e.Pos), sim.Quat(e.Quat)
	v := s.vehicleOf(e)
	if v == nil || v.ent != e { // gone since the last tick
		from := len(s.dynBalls)
		s.addSolid(e.ID, sim.AppendVehicleColliders(nil, sim.VehicleDef(e), pos, quat), nil)
		s.moving = append(s.moving, ball{pos, reachOf(pos, s.dynBalls[from:])})
		return
	}
	r := &v.rest
	if r.colliders == nil || r.pos != pos || r.quat != quat {
		r.colliders = sim.AppendVehicleColliders(r.colliders[:0], sim.VehicleDef(e), pos, quat)
		r.balls = r.balls[:0]
		for _, c := range r.colliders {
			r.balls = append(r.balls, ballOf(c))
		}
		r.reach = reachOf(pos, r.balls)
	}
	turned := 0.0
	for i := range quat {
		turned = math.Max(turned, math.Abs(quat[i]-r.quat[i]))
	}
	moved := !(pos.Sub(r.pos).Len() < 1e-5 && turned < 1e-6)
	if moved {
		s.moving = append(s.moving, ball{pos, r.reach})
	}
	if moved || v.bank().Seats[1] != 0 {
		r.still = 0
	} else {
		r.still++
	}
	r.pos, r.quat = pos, quat
	s.addSolid(e.ID, r.colliders, r.balls)
}

// addSolid adds what id is made of to what is solid this tick.
func (s *Server) addSolid(id uint32, cs []protocol.Collider, balls []ball) {
	s.dynColliders = append(s.dynColliders, cs...)
	if balls == nil {
		for _, c := range cs {
			s.dynBalls = append(s.dynBalls, ballOf(c))
		}
	}
	s.dynBalls = append(s.dynBalls, balls...)
	for range cs {
		s.dynOwners = append(s.dynOwners, id)
	}
}

// rests is whether e is a vehicle that this tick would do nothing to.
func (s *Server) rests(e *sim.Ent) bool {
	v := s.vehicleOf(e)
	if v != nil && (v.convoy != nil || v.moves()) {
		return true // stepConvoys moves it, or stepLifts
	}
	if v == nil || v.ent != e || v.rest.still < restTicks || v.bank().Seats[1] != 0 || (s.tickNo+e.ID*2654435761>>16)%uint32(restTicks) == 0 { // the ids of ships are not evenly spread
		return false
	}
	for i := range s.moving {
		m := &s.moving[i]
		if d, near := m.at.Sub(v.rest.pos), m.r+v.rest.reach+restNear; d.Dot(d) < near*near {
			return false
		}
	}
	return v.rest.pos == sim.Vec(e.Pos) // not put somewhere else since
}
