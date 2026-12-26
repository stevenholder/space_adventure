// Where a vehicle is put down (docs/VEHICLES.md "Getting one", "Left lying
// about"): in front of a dock, at the place's port, or on a pad of the station.
package server

import (
	"math"
	"slices"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// deliverTowed puts those of c's towed vehicles down that no port has, at their
// dock or where the place's stand. Under s.mu.
func (s *Server) deliverTowed(c *client) {
	var dock *sim.Ent
	key := c.ownerKey()
	for _, id := range s.world.Order() {
		if e := s.world.Ents[id]; s.isDock(e) && structureOf(e).Owner == key {
			dock = e
			break
		}
	}
	for _, v := range s.byMade() {
		if v.Owner != c.char || v.gone {
			continue
		}
		s.tellOwner(c.char)
		if v.OwnerName != c.entity.Name { // renamed on the site
			s.setOwner(v, c.char, c.entity.Name)
		}
		if v.State == store.VehicleTowed && s.reg.PortIn(s.Place(), v.Port) == nil {
			if s.park(v, dock); v.ent == nil {
				v.Port = "" // no room: the main port has it
			}
		}
	}
	s.tellOwner(c.char) // of having none, too
}

// byMade is every vehicle, the oldest first.
func (s *Server) byMade() []*vehicle {
	out := make([]*vehicle, 0, len(s.vehicles))
	for _, v := range s.vehicles {
		out = append(out, v)
	}
	slices.SortFunc(out, func(a, b *vehicle) int {
		if a.MadeMs != b.MadeMs {
			return int(a.MadeMs - b.MadeMs)
		}
		if a.ID < b.ID {
			return -1
		}
		return 1
	})
	return out
}

func (s *Server) isDock(e *sim.Ent) bool {
	return structureOf(e) != nil && s.reg.Items[e.Def].Station == "dock"
}

// park stands v in front of dock, or at the port for nil. At a station with no
// pad free it stays towed. Under s.mu.
func (s *Server) park(v *vehicle, dock *sim.Ent) {
	def := v.def(s.reg)
	if s.inSpace() {
		if at, q, ok := s.freePad(s.spaceport()); ok && def.Moves == defs.MovesAir {
			s.stand(v, 0, at, q)
		}
		return
	}
	var all, ships []sim.Vec
	for _, o := range s.vehicles {
		if o.ent == nil {
			continue
		}
		all = append(all, sim.Vec(o.ent.Pos))
		if o.def(s.reg).Moves == defs.MovesAir {
			ships = append(ships, sim.Vec(o.ent.Pos))
		}
	}
	var pos sim.Vec
	var quat sim.Quat
	switch {
	case dock != nil:
		dp := sim.Vec(dock.Pos)
		pos, quat = sim.SpawnAtDock(s.terrain, def, dp, yawForward(structureOf(dock).Yaw, terrain.Normalize(dp)), all)
	case def.Moves == defs.MovesAir:
		pos, quat = sim.SpawnShip(s.terrain, ships)
	default:
		pos, quat = sim.SpawnOwnedRover(s.terrain, all)
	}
	if crowded(pos, all) { // the row is full
		pos, quat = s.parkNear(def, pos, quat, all)
	}
	s.stand(v, 0, pos, quat)
}

func crowded(p sim.Vec, taken []sim.Vec) bool {
	return slices.ContainsFunc(taken, func(o sim.Vec) bool { return o.Sub(p).Len() < parkMinSep })
}

// parkMinSep is what the rows keep (sim padMinSep): side by side.
const parkMinSep = 6.0

// parkNear is the nearest clear ground around a place in a full row, in rings
// of 10 m, with def.Clear free around it: no two hulls touch, whichever way they
// face. Two put into one another are thrown far apart, up to where nobody can
// reach them. Under s.mu.
func (s *Server) parkNear(def *defs.Vehicle, at sim.Vec, quat sim.Quat, taken []sim.Vec) (sim.Vec, sim.Quat) {
	up := terrain.Normalize(at)
	ahead := yawForward(0, up)
	side := terrain.Cross(up, ahead)
	for r := 10.0; r <= 150; r += 10 {
		n := int(2 * math.Pi * r / 10)
		for i := range n {
			a := 2 * math.Pi * float64(i) / float64(n)
			dir := terrain.Normalize(at.Add(ahead.Scale(r * math.Cos(a))).Add(side.Scale(r * math.Sin(a))))
			if !s.terrain.Walkable(dir) || s.terrain.UnderWater(dir) {
				continue
			}
			p := dir.Scale(s.terrain.SampleRadius(dir))
			if s.onFerryPad(p) {
				continue
			}
			clear := func(o sim.Vec) bool { return o.Sub(p).Len() >= def.Clear }
			ok := !slices.ContainsFunc(taken, func(o sim.Vec) bool { return !clear(o) })
			for _, c := range s.clients {
				ok = ok && (c.entity == nil || clear(sim.Vec(c.entity.State.Pos)))
			}
			for _, e := range s.world.Ents { // buildings and people
				ok = ok && clear(sim.Vec(e.Pos))
			}
			middle := p.Add(dir.Scale(def.Hull.Box.Center[1]))
			for _, c := range s.solid {
				ok = ok && !sim.ColliderWithin(middle, def.Clear/2, c)
			}
			if ok {
				forward := terrain.Normalize(ahead.Sub(dir.Scale(ahead.Dot(dir))))
				return p, sim.QuatFromBasis(terrain.Cross(dir, forward), dir, forward)
			}
		}
	}
	return at, quat
}

// ---- the station ----------------------------------------------------------

// isSpace is whether pos is where a ship is in open space.
func (s *Server) isSpace(pos sim.Vec) bool {
	return s.terrain.At(pos).Deck == nil && pos.Len() >= s.terrain.Datum()+sim.SpaceHeight
}

// padAxes is how a ship stands on a pad of st: level, nose to its north.
func padAxes(st *defs.Station) sim.Quat {
	return sim.QuatFromBasis(terrain.Tangent(st.Pos))
}

// freePad is a pad of st with no ship and nobody on it, and how a ship stands
// there. Under s.mu.
func (s *Server) freePad(st *defs.Station) (sim.Vec, sim.Quat, bool) {
	if st == nil {
		return sim.Vec{}, sim.Quat{}, false
	}
	q := padAxes(st)
next:
	for i, pad := range st.Pads {
		if slices.ContainsFunc(s.ferries.lines, func(f *ferry) bool { return f.dock == st && *f.Far.Pad == i }) {
			continue // the shuttle's
		}
		at := s.onDeck(st, pad).Pos
		for _, v := range s.vehicles {
			if v.ent != nil && sim.Vec(v.ent.Pos).Sub(at).Len() < padClear {
				continue next
			}
		}
		for _, o := range s.clients {
			if o.seat == 0 && o.entity != nil && o.entity.State.Pos.Sub(at).Len() < padClear/2 {
				continue next // not on somebody's head
			}
		}
		return at, q, true
	}
	return sim.Vec{}, q, false
}

// onPad is whether v stands on a pad of st.
func (s *Server) onPad(st *defs.Station, v *vehicle) bool {
	return v.ent.Flags&protocol.FlagGrounded != 0 &&
		slices.ContainsFunc(st.Pads, func(pad [2]float64) bool {
			return s.onDeck(st, pad).Pos.Sub(sim.Vec(v.ent.Pos)).Len() < padClear/2
		})
}

// keepLoaner sees to it that a ship for everybody stands at every station
// (docs/VEHICLES.md "Without a vehicle"). Under s.mu.
func (s *Server) keepLoaner(now time.Time) {
	for _, st := range s.stations {
		s.keepLoanerAt(st, now)
	}
}

func (s *Server) keepLoanerAt(st *defs.Station, now time.Time) {
	there := false
	for _, v := range s.byMade() {
		if !v.public || s.ferryOf(v) != nil || v.ent == nil || !v.bank().Empty() || !s.onPad(st, v) {
			continue
		}
		if there && !v.empty.IsZero() && now.Sub(v.empty) >= loanerStay {
			s.removeVehicle(v) // one is enough, the pads are for others
		}
		there = true
	}
	if there {
		s.loanerSeen[st] = now
		return
	}
	if now.Sub(s.loanerSeen[st]) < loanerStay {
		return
	}
	if at, q, ok := s.freePad(st); ok {
		s.stand(s.newLoaner(), 0, at, q)
		s.loanerSeen[st] = now
	}
}

// newLoaner is a ship that is nobody's and stays so.
func (s *Server) newLoaner() *vehicle {
	v := s.newVehicle(s.reg.Vehicles[sim.ShipID])
	v.public, v.temp = true, true
	return v
}

func (s *Server) onAnyPad(v *vehicle) bool {
	return slices.ContainsFunc(s.stations, func(st *defs.Station) bool { return s.onPad(st, v) })
}
