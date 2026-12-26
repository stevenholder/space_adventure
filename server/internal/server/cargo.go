// The two cargo ships of the home leg (docs/INTERPLANETARY.md "The two cargo
// ships of the home leg"): the lift between a home world's yard and its station,
// and the line freighter from there to the Frontier.
//
// They stand and fly by the runs of the freight alone (freight.go) and by the
// clock, and nothing follows from where they are: no lot moves because a ship does.
// Nobody but their crew is ever aboard.
package server

import (
	"math"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/freight"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

const (
	cargoShut  = .06 // of a trip it stands with its doors closing
	cargoStays = .2  // of the way back it stands with them open: it is unloaded
	cargoLoads = .25 // of the way back, its end, it stands where it began, open: it is loaded
	cargoSeen  = 40. // seconds of a freighter's trip that it is seen, first and last
	cargoAside = 88. // m the freighter slides to or from its pier
	cargoSlide = 15. // seconds that takes
	cargoSpeed = 2.4 // m/s², along its keel

	liftBerth    = -22.  // z of its middle at a station
	carrierBerth = -152. // at a home station
	carrierPier  = -126. // at the Frontier's
)

// cargoShip is one mover of one faction as this host sees it. Under s.mu.
type cargoShip struct {
	way   *freight.Way
	mover *freight.Mover
	def   *defs.Vehicle
	st    *defs.Station // here
	x     float64       // of its axis there
	home  bool          // this host has the stop before it; else it comes from elsewhere
	id    string        // of its vehicle's record
	stood bool          // in the last tick
	// swept is whether its berth was cleared for the landing that comes.
	swept bool
}

// newCargo is every ship this host flies: those whose model there is.
func (s *Server) newCargo(f *freightState) (out []*cargoShip) {
	for _, w := range f.ways {
		add := func(kind, station string, x float64, home bool) {
			def := s.reg.Vehicles[w.Ships[kind]]
			for _, st := range s.stations {
				if def == nil || st.ID != station {
					continue
				}
				for i := range f.rules.Movers {
					if m := &f.rules.Movers[i]; m.ID == kind {
						out = append(out, &cargoShip{way: w, mover: m, def: def, st: st, x: x, home: home, id: "freight." + kind + "." + w.Faction})
					}
				}
			}
		}
		if s.Place() == w.Home {
			add(freight.Lift, w.Station, w.Berth, true)
			add(freight.Carrier, w.Station, w.Berth, true)
		}
		if s.Place() == f.rules.Frontier {
			add(freight.Carrier, w.Pier, w.PierX, false)
		}
	}
	return out
}

// leg is where a mover is at now, Unix ms: how far of its way out (0 to 1) or
// back. A mover without a run stands at the stop before it.
func leg(runs []freight.Run, id string, now float64) (part float64, back bool) {
	for _, r := range runs {
		if r.ID == id {
			return max(0, min(1, (now-float64(r.Since))/max(1, float64(r.Due-r.Since)))), r.State == "back"
		}
	}
	return 0, false
}

// cargoAt is its place and attitude at a part of its leg: here whether it is to
// be seen at all, stands whether it is open to its berth.
func (s *Server) cargoAt(c *cargoShip, part float64, back bool) (pos sim.Vec, q sim.Quat, here, stands bool) {
	if c.mover.ID == freight.Lift {
		up := 0.0 // of the way from the yard to the station
		switch {
		case !back:
			stands = part == 0
			up = (part - cargoShut) / (1 - cargoShut)
		case part < cargoStays:
			up, stands = 1, true
		default:
			stands = part >= 1-cargoLoads
			up = 1 - (part-cargoStays-cargoShut)/(1-cargoStays-cargoShut-cargoLoads)
		}
		pos, q = s.liftPath(c).at(max(0, min(1, up)), 0)
		return pos, q, true, stands
	}
	// The freighter: t seconds since it closed its hatches here, or until it has
	// come to rest here.
	seen := min(.5, cargoSeen/c.mover.Trip)
	t, comes := -1.0, false
	switch {
	case c.home && !back:
		here, stands, t = part < seen, part == 0, part/seen*cargoSeen
	case c.home:
		off := min(.5, cargoSeen/max(1, c.mover.Back))
		here, stands, comes, t = part > 1-cargoLoads-off, part >= 1-cargoLoads, true, (1-cargoLoads-part)/off*cargoSeen
	case !back:
		here, comes, t = part > 1-seen, true, (1-part)/seen*cargoSeen
	default:
		off := min(.5, cargoSeen/max(1, c.mover.Back))
		here, stands, t = part < cargoStays+off, part < cargoStays, (part-cargoStays)/off*cargoSeen
	}
	if !here {
		return pos, q, false, false
	}
	out := math.Copysign(1, c.x) // the way its nose points, along the station's x
	z := carrierBerth
	if !c.home {
		z = carrierPier
	}
	t = max(0, t-cargoShut*cargoSeen)
	along := .5 * cargoSpeed * math.Pow(max(0, t-cargoSlide/3), 2)
	if comes {
		along = -along
	}
	east, up, _ := terrain.Tangent(c.st.Pos)
	nose := sim.Vec(east).Scale(out)
	pos = sim.Vec(c.st.At(c.x+out*along, 0, z-cargoAside*eased(t/cargoSlide)))
	return pos, sim.QuatFromBasis(terrain.Cross(up, nose), up, nose), true, stands
}

// yardOf is the middle of its hall on the transfer plane, and the way out.
func (s *Server) yardOf(c *cargoShip) (hall, ahead sim.Vec) {
	y := &c.way.Yard
	return s.ferryEnd(defs.FerryEnd{Zone: y.Zone, At: y.At, Yaw: y.Yaw, Height: y.Height})
}

// liftPath is the lift's way from the yard's transfer plane to the station.
func (s *Server) liftPath(c *cargoShip) *ferryPath {
	var p ferryPath
	hall, ahead := s.yardOf(c)
	up := terrain.Normalize(hall)
	p.port = hall.Add(ahead.Scale(c.way.Yard.Out)) // level with the hall, not with the ground under it
	p.over = p.port.Add(up.Scale(30))
	at := func(z float64) sim.Vec { return sim.Vec(c.st.At(c.x, 0, z)) }
	p.mouth, p.hover, p.pad = at(liftBerth+60), at(liftBerth), at(liftBerth)
	p.level[0] = sim.QuatFromBasis(terrain.Cross(up, ahead), up, ahead)
	p.level[1] = sim.QuatFromBasis(terrain.Tangent(c.st.Pos))
	if dot := func() (n float64) {
		for i, v := range p.level[0] {
			n += v * p.level[1][i]
		}
		return
	}(); dot < 0 { // the short way round
		for i := range p.level[1] {
			p.level[1][i] *= -1
		}
	}
	return &p
}

// stepCargo moves them on by a tick. Under s.mu, after stepFerries.
func (s *Server) stepCargo() {
	if s.lots == nil {
		return
	}
	now := s.ferries.at * 1000 // led by the ticks, so that they do not jitter
	for _, c := range s.lots.ships {
		part, back := leg(s.lots.told[c.way.Faction].runs, c.mover.ID, now)
		pos, q, here, stands := s.cargoAt(c, part, back)
		v := s.vehicles[c.id]
		if !here {
			if v != nil {
				s.removeVehicle(v)
			}
			c.stood, c.swept = false, false
			continue
		}
		if v == nil || v.ent == nil {
			v = s.addVehicle(&vehicle{Vehicle: store.Vehicle{ID: c.id, Def: c.def.ID, Health: c.def.Health, Stacks: store.Stacks{}},
				public: true, temp: true, rail: sim.PublicFreight})
			s.stand(v, 0, pos, q)
		}
		e, sh := v.ent, v.ent.Data.(*sim.ShipState)
		if stands && c.stood && [3]float64(pos) == e.Pos {
			continue // nothing about it changes
		}
		if stands != c.stood && !stands {
			s.clearCargo(c, pos, q) // whoever is in it stays behind
		}
		if !stands { // it lands with nobody under it
			if berth, lies, ok, _ := s.cargoAt(c, 1, back); ok && !c.swept && berth.Sub(pos).Len() < 40 && c.lands(back) {
				c.swept = true
				s.clearCargo(c, berth, lies)
			}
		} else {
			c.swept = false
		}
		vel := pos.Sub(sim.Vec(e.Pos)).Scale(sim.TickHz)
		if vel.Len() > 400 { // the first tick, or its run was news
			vel = sim.Vec{}
		}
		e.Pos, e.Vel, e.Quat, e.Flags = [3]float64(pos), [3]float64(vel), [4]float64(q), 0
		if stands {
			e.Vel, e.Flags = [3]float64{}, protocol.FlagGrounded|protocol.FlagEnginesOff
		} else if s.isSpace(pos) {
			e.Flags = protocol.FlagSpace
		}
		sh.Grounded, sh.Space = stands, e.Flags&protocol.FlagSpace != 0
		c.stood = stands
	}
}

// liftStands is whether a lift stands at its yard here, its door open. Under s.mu.
func (s *Server) liftStands() bool {
	if s.lots == nil {
		return false
	}
	for _, c := range s.lots.ships {
		if v := s.vehicles[c.id]; c.mover.ID == freight.Lift && c.stood && v != nil && v.ent != nil {
			if hall, _ := s.yardOf(c); hall.Sub(sim.Vec(v.ent.Pos)).Len() < 100 {
				return true
			}
		}
	}
	return false
}

// lands is whether its way out, or back, ends on this host.
func (c *cargoShip) lands(back bool) bool {
	return c.mover.ID == freight.Lift || c.home == back
}

// clearCargo puts whoever is in or under one that stands there, and what is
// parked there, out of its way.
func (s *Server) clearCargo(c *cargoShip, pos sim.Vec, q sim.Quat) {
	box := c.def.Hull.Box
	in := func(p sim.Vec, margin float64) bool {
		p = inFerry(p, pos, q)
		return math.Abs(p[0]-box.Center[0]) < box.Half[0]+margin && math.Abs(p[1]-box.Center[1]) < box.Half[1]+2 &&
			math.Abs(p[2]-box.Center[2]) < box.Half[2]+margin
	}
	yard := c.mover.ID == freight.Lift && pos.Sub(sim.Vec(c.st.Pos)).Len() > 300
	front, _ := s.yardOf(c)
	for _, who := range s.clients {
		if who.seat != 0 || who.entity == nil || !in(who.entity.State.Pos, 0) {
			continue
		}
		if yard {
			_, ahead := s.yardOf(c) // before the hall, on the ring road
			who.entity.State = s.clearSpawnAt(who.id, sim.SpawnStateAt(s.terrain, terrain.Normalize(front.Sub(ahead.Scale(c.way.Yard.Road)))))
		} else {
			who.entity.State = s.clearSpawnAt(who.id, s.onDeck(c.st, c.st.Arrive))
		}
		who.entity.PrevLook = who.entity.State.Facing
	}
	for _, v := range s.vehicles {
		if v.rail != "" || v.ent == nil || v.busy() || !in(sim.Vec(v.ent.Pos), 3) {
			continue
		}
		at, lies, ok := s.freePad(c.st)
		if yard {
			at, lies = s.parkNear(v.def(s.reg), front, sim.Quat(v.ent.Quat), []sim.Vec{pos})
			ok = true
		} else if !ok {
			at = sim.Vec(c.st.At(0, 2.2, c.st.Half[1]+78)) // before the hangar's mouth
		}
		v.ent.Pos, v.ent.Quat, v.ent.Vel = [3]float64(at), [4]float64(lies), [3]float64{}
		if sh, is := v.ent.Data.(*sim.ShipState); is {
			sh.Omega, sh.Grounded, sh.Space, v.ent.Flags = sim.Vec{}, ok, !ok, protocol.FlagGrounded
			if !ok {
				v.ent.Flags = protocol.FlagSpace
			}
		}
		s.vehicleChanged(v)
	}
}
