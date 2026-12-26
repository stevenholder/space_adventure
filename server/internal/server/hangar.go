// Vehicles are put away and brought out at a port (docs/HANGARS.md): by a lift
// in one of its pads, or beside them by a tug, which nobody sees. What is
// stored has no body, and its row says at which port. A lift takes liftTicks,
// all of which the vehicle stands in the world, at the pad and out of reach; the
// way up and down is drawn by who looks on.
package server

import (
	"log"
	"math"
	"slices"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

const (
	liftTicks   = 8 * sim.TickHz
	liftTurn    = 1.5              // s in which one that goes down is turned to the pad
	liftHigh    = 2.5              // m that nobody gets over the opening while it moves
	kioskReach  = 3.0              // m
	kioskAway   = defs.PortReach   // m from a kiosk at which one is out of its line
	parkedLong  = 10 * time.Minute // empty on a port's ground: stored
	fetchedLong = 2 * time.Minute  // brought out and not touched: down again
	alarmCools  = 2 * time.Minute  // after a break-in nothing is put away
)

// Why a port says something to a vehicle's owner.
const (
	portIdle   = "idle"
	portUnused = "unused"
	portLeft   = "left"
)

// port is one of this host's place. Under s.mu.
type port struct {
	*defs.Port
	pads   []*pad
	kiosks []sim.Vec
	line   []*order
}

// pad is one with a lift, which moves while v is not nil.
type pad struct {
	no   int
	pos  sim.Vec // its middle, on the floor
	quat sim.Quat

	v     *vehicle
	up    bool
	began uint32 // the tick
	// how one that goes down stood
	fromPos  sim.Vec
	fromQuat sim.Quat

	// fetched is what came up last, at out, if nobody has touched it since.
	fetched *vehicle
	out     time.Time
	used    int64
}

// order is somebody who waits for a pad.
type order struct {
	c *client
	v *vehicle
}

// newPorts is the ports of place. The terrain and the stations are there.
func (s *Server) newPorts(place string) (out []*port) {
	for _, def := range s.reg.PortsOf(place) {
		p := &port{Port: def}
		station := slices.IndexFunc(s.stations, func(st *defs.Station) bool { return st.ID == def.ID })
		if def.Station && station < 0 {
			continue // not simulated here
		}
		at := func(o defs.PortSpot) (sim.Vec, sim.Quat) {
			if def.Station {
				st := s.stations[station]
				return sim.Vec(st.At(o.At[0], 0, o.At[1])), padAxes(st)
			}
			pos, ahead := s.ferryEnd(defs.FerryEnd{Zone: def.Zone, At: o.At, Height: o.Height, Yaw: o.Yaw})
			up := terrain.Normalize(pos)
			pos = up.Scale(s.terrain.SampleRadius(up) + o.Height)
			return pos, sim.QuatFromBasis(terrain.Cross(up, ahead), up, ahead)
		}
		for _, o := range def.Pads {
			pos, q := at(o)
			p.pads = append(p.pads, &pad{no: o.No, pos: pos, quat: q})
		}
		for _, o := range def.Kiosks {
			pos, _ := at(o)
			p.kiosks = append(p.kiosks, pos)
		}
		out = append(out, p)
	}
	return out
}

// portAt is the port with a kiosk within reach of pos.
func (s *Server) portAt(pos sim.Vec, reach float64) *port {
	for _, p := range s.ports {
		if p.within(pos, reach) {
			return p
		}
	}
	return nil
}

func (p *port) within(pos sim.Vec, reach float64) bool {
	return slices.ContainsFunc(p.kiosks, func(k sim.Vec) bool { return k.Sub(pos).Len() <= reach })
}

// in is p in the pad's frame.
func (d *pad) in(p sim.Vec) sim.Vec { return inFerry(p, d.pos, d.quat) }

// over is whether p is in or above the opening, or within margin of it.
func (d *pad) over(p sim.Vec, margin float64) bool {
	at := d.in(p)
	return math.Abs(at[0]) < defs.LiftHalfX+margin && math.Abs(at[2]) < defs.LiftHalfZ+margin && at[1] > -1 && at[1] < 6
}

// box is what stops everybody while the lift moves.
func (d *pad) box() protocol.Collider {
	c := d.pos.Add(sim.Rotate(d.quat, sim.Vec{0, liftHigh / 2, 0}))
	return protocol.Collider{Kind: protocol.ColliderBox, Center: v3f32(c), Quat: v4f32(d.quat),
		Half: [3]float32{defs.LiftHalfX, liftHigh / 2, defs.LiftHalfZ}}
}

// taken is whether another vehicle than but is on d, or partly.
func (s *Server) taken(d *pad, but *vehicle) bool {
	if d.v != nil {
		return true
	}
	for _, v := range s.vehicles {
		if v.ent == nil || v == but || sim.Vec(v.ent.Pos).Sub(d.pos).Len() > 20 {
			continue
		}
		box := v.def(s.reg).Hull.Box
		for x := -1.0; x <= 1; x++ {
			for z := -1.0; z <= 1; z += .25 {
				p := sim.Vec{box.Center[0] + x*box.Half[0], 0, box.Center[2] + z*box.Half[2]}
				if d.over(sim.Vec(v.ent.Pos).Add(sim.Rotate(sim.Quat(v.ent.Quat), p)), 0) {
					return true
				}
			}
		}
	}
	return false
}

// free is the nearest pad to pos that nothing is on, one with nobody on it if
// there is one; nil for none.
func (s *Server) free(p *port, pos sim.Vec) (best *pad) {
	least := math.Inf(1)
	for _, d := range p.pads {
		far := d.pos.Sub(pos).Len()
		if slices.ContainsFunc(s.onFoot(), func(c *client) bool { return d.over(c.entity.State.Pos, sim.BodyRadius) }) {
			far += 1000
		}
		if far < least && !s.taken(d, nil) {
			best, least = d, far
		}
	}
	return best
}

func (s *Server) onFoot() (out []*client) {
	for _, c := range s.clients {
		if c.seat == 0 && c.entity != nil {
			out = append(out, c)
		}
	}
	return out
}

// moves is whether v is on a lift that moves.
func (v *vehicle) moves() bool { return v.lift != nil }

// busy is whether nobody gets in or out of v, or at its hold, just now.
func (v *vehicle) busy() bool { return v.held() || v.moves() }

// ---- the commands -----------------------------------------------------------

// portCmd is vehicle_fetch and vehicle_store.
func (s *Server) portCmd(c *client, req protocol.Cmd) protocol.CmdResult {
	var body struct {
		Vehicle *string `json:"vehicle"`
	}
	if !decodeStrict(req.Data, &body) || body.Vehicle == nil {
		return replyTo(req, protocol.StatusMalformed, nil)
	}
	s.mu.Lock()
	out, reason := map[string]int{}, ""
	stood := c.seat != 0
	switch {
	case s.clients[c.id] != c:
		reason = "out_of_range"
	case req.Opcode == protocol.OpVehicleStore:
		out, reason = s.stow(c, *body.Vehicle)
	case *body.Vehicle == "":
		s.leaveLine(c)
	default:
		out, reason = s.fetch(c, *body.Vehicle)
	}
	stood = stood && c.seat == 0
	s.mu.Unlock()
	if stood {
		s.comesBackTo(c)
	}
	if reason != "" {
		return refuseTo(req, reason)
	}
	return replyTo(req, protocol.StatusOK, encodeJSON(out))
}

// mine is c's vehicle with that id, or why it is not to be had here.
func (s *Server) mine(c *client, id string) (*vehicle, string) {
	v := s.vehicles[id]
	switch {
	case v != nil && !v.gone && v.Owner == c.char && !v.public:
		return v, ""
	case v == nil && slices.ContainsFunc(s.rowsElsewhere(c), func(r vehicleRow) bool { return r.ID == id }):
		return nil, "not_here"
	}
	return nil, "not_yours"
}

func (s *Server) fetch(c *client, id string) (map[string]int, string) {
	p := s.portAt(c.entity.State.Pos, kioskReach)
	if p == nil || c.seat != 0 {
		return nil, "out_of_range"
	}
	v, reason := s.mine(c, id)
	switch {
	case v == nil:
		return nil, reason
	case v.State != store.VehicleTowed:
		return nil, "in_world"
	case s.reg.PortIn(s.Place(), v.Port) != p.Port:
		return nil, "not_here"
	case v.handed || slices.ContainsFunc(s.ports, func(p *port) bool { return p.placeOf(c) >= 0 }):
		return nil, "busy"
	}
	if d := s.free(p, c.entity.State.Pos); d != nil && len(p.line) == 0 {
		s.raise(p, d, v)
		return map[string]int{"pad": d.no}, ""
	}
	p.line = append(p.line, &order{c, v})
	s.tellLine(p)
	return map[string]int{"position": len(p.line), "of": len(p.line)}, ""
}

func (s *Server) stow(c *client, id string) (map[string]int, string) {
	v, reason := s.mine(c, id)
	if v == nil {
		return nil, reason
	}
	driver := v.ent != nil && c.seat == 1 && c.seatVehicle == v.ent.ID
	p := s.portAt(c.entity.State.Pos, kioskReach)
	if driver {
		p = s.portAt(sim.Vec(v.ent.Pos), defs.PortReach)
	}
	switch {
	case p == nil || c.seat != 0 && !driver:
		return nil, "out_of_range"
	case v.ent == nil || !p.within(sim.Vec(v.ent.Pos), defs.PortReach):
		return nil, "not_here"
	case v.busy() || v.handed:
		return nil, "busy"
	}
	for i, who := range v.bank().Seats {
		if who != 0 && !(driver && i == 1) {
			return nil, "occupied"
		}
	}
	d := p.under(v)
	switch {
	case !v.atRest():
		return nil, "moving"
	case v.breaker != nil || !v.howling.IsZero() || time.Since(v.alarmed) < alarmCools:
		return nil, "alarm"
	case driver && d == nil:
		return nil, "out_of_range" // on a pad, from the seat
	case d != nil && s.taken(d, v):
		return nil, "busy"
	}
	if d == nil {
		s.putAway(p, v)
		s.syncWorldEnts()
		return map[string]int{}, ""
	}
	if driver {
		s.freeSeat(c)
		c.sat = nil
		c.entity.State = s.beside(d, c)
		c.entity.PrevLook = c.entity.State.Facing
		c.send(msg{data: protocol.EncodeSeatResult(protocol.SeatResult{EntityID: c.id, Seat: 1, Result: protocol.SeatGranted})})
	}
	s.lower(p, d, v)
	return map[string]int{"pad": d.no}, ""
}

// under is the pad v stands on, nil if it is not on one.
func (p *port) under(v *vehicle) *pad {
	for _, d := range p.pads {
		if at := d.in(sim.Vec(v.ent.Pos)); math.Abs(at[0]) < 2.5 && math.Abs(at[2]) < 2.5 && math.Abs(at[1]) < 1.5 {
			return d
		}
	}
	return nil
}

// ---- the line -----------------------------------------------------------------

// placeOf is c's place in the line, from 0; -1 for none.
func (p *port) placeOf(c *client) int {
	return slices.IndexFunc(p.line, func(o *order) bool { return o.c == c })
}

func (s *Server) leaveLine(c *client) {
	for _, p := range s.ports {
		if i := p.placeOf(c); i >= 0 {
			p.line = slices.Delete(p.line, i, i+1)
			s.tellLine(p)
		}
	}
}

// portNote is the event port.
type portNote struct {
	Port     string `json:"port"`
	Line     int    `json:"line"`
	Position int    `json:"position,omitempty"`
	Vehicle  string `json:"vehicle,omitempty"`
	Reason   string `json:"reason,omitempty"`
}

func (n portNote) frame() []byte {
	return protocol.EncodeEvent(protocol.Event{EventID: protocol.EventPort, Data: encodeJSON(n)})
}

// tellLine tells everybody how long p's line is, and who waits where they are in it.
func (s *Server) tellLine(p *port) {
	for _, c := range s.clients {
		n := portNote{Port: p.ID, Line: len(p.line)}
		if i := p.placeOf(c); i >= 0 {
			n.Position, n.Vehicle = i+1, p.line[i].v.ID
		}
		c.send(msg{data: n.frame()})
	}
}

// tellStored tells v's owner, if they are here, what became of it.
func (s *Server) tellStored(p *port, v *vehicle, reason string) {
	if c := s.clientOf(v.Owner); c != nil {
		c.send(msg{data: portNote{Port: p.ID, Line: len(p.line), Vehicle: v.ID, Reason: reason}.frame()})
	}
}

// ---- the lifts ----------------------------------------------------------------

// liftNote is the event lift.
type liftNote struct {
	Port string `json:"port"`
	Pad  int    `json:"pad"`
	Dir  string `json:"dir"`
	Tick uint32 `json:"tick"`
}

func (d *pad) frame(p *port) []byte {
	n := liftNote{p.ID, d.no, "in", d.began}
	if d.up {
		n.Dir = "out"
	}
	return protocol.EncodeEvent(protocol.Event{EntityID: d.v.ent.ID, EventID: protocol.EventLift, Data: encodeJSON(n)})
}

// raise brings v out on d. It is saved as standing there from now on.
func (s *Server) raise(p *port, d *pad, v *vehicle) {
	v.UsedMs = nowMs()
	s.stand(v, 0, d.pos, d.quat)
	d.fetched = nil
	s.start(p, d, v, true)
}

// lower puts v, which stands on d, away. It is saved as stored when it is down.
func (s *Server) lower(p *port, d *pad, v *vehicle) {
	d.fetched, d.fromPos, d.fromQuat = nil, sim.Vec(v.ent.Pos), sim.Quat(v.ent.Quat)
	s.start(p, d, v, false)
}

func (s *Server) start(p *port, d *pad, v *vehicle, up bool) {
	d.v, d.up, d.began, v.lift = v, up, s.tickNo, d
	v.ent.Vel = [3]float64{}
	s.syncWorldEnts() // whoever hears of the lift knows the vehicle
	for _, c := range s.onFoot() {
		if d.over(c.entity.State.Pos, sim.BodyRadius) {
			c.entity.State = s.beside(d, c)
			c.entity.PrevLook = c.entity.State.Facing
		}
	}
	s.broadcast(d.frame(p))
	log.Printf("hangar: %s %s on pad %d of %s, out %v", v.Def, v.ID, d.no, p.ID, up)
}

// beside is a place for c next to d, on the side it is nearer to: the pads of a
// row are ahead and behind.
func (s *Server) beside(d *pad, c *client) sim.State {
	at := d.in(c.entity.State.Pos)
	at[0] = math.Copysign(defs.LiftHalfX+1.2, at[0])
	at[2] = max(-defs.LiftHalfZ, min(defs.LiftHalfZ, at[2]))
	p := d.pos.Add(sim.Rotate(d.quat, sim.Vec{at[0], 0, at[2]}))
	return s.clearSpawnAt(c.id, sim.SpawnStateAt(s.terrain.At(p), terrain.Normalize(p)))
}

// stepLifts moves them one tick on. Under s.mu.
func (s *Server) stepLifts() {
	for _, p := range s.ports {
		for _, d := range p.pads {
			v := d.v
			if v == nil {
				continue
			}
			if v.ent == nil || v.gone { // it was lost to another host
				v.lift, d.v = nil, nil
				continue
			}
			ran := s.tickNo - d.began
			if !d.up {
				// Its nose stays where it is nearer to, north or south.
				from, to := d.fromQuat, d.quat
				if sim.Rotate(from, sim.Vec{0, 0, 1}).Dot(sim.Rotate(to, sim.Vec{0, 0, 1})) < 0 {
					to = sim.QuatMul(to, sim.Quat{0, 1, 0, 0})
				}
				if from[0]*to[0]+from[1]*to[1]+from[2]*to[2]+from[3]*to[3] < 0 {
					to = sim.Quat{-to[0], -to[1], -to[2], -to[3]}
				}
				t := eased(float64(ran) * sim.DT / liftTurn)
				v.ent.Pos, v.ent.Quat = d.fromPos.Add(d.pos.Sub(d.fromPos).Scale(t)), slerp(from, to, t)
			}
			if ran < liftTicks {
				continue
			}
			v.lift, d.v = nil, nil
			if d.up {
				d.fetched, d.out, d.used = v, time.Now(), v.UsedMs
				v.empty = time.Time{}
			} else {
				s.putAway(p, v)
			}
		}
	}
}

// solidLifts is the lifts' part of what is solid this tick. Their vehicle does
// not step.
func (s *Server) solidLifts() {
	for _, p := range s.ports {
		for _, d := range p.pads {
			if d.v != nil && d.v.ent != nil {
				s.addSolid(d.v.ent.ID, []protocol.Collider{d.box()}, nil)
			}
		}
	}
}

// putAway takes v out of the world and into p.
func (s *Server) putAway(p *port, v *vehicle) {
	s.leaveWorld(v, store.VehicleTowed)
	v.Port = p.ID
}

// sweepPorts is once a second: who gave up waiting, whose turn it is, and what
// stands about. Under s.mu.
func (s *Server) sweepPorts(now time.Time) {
	for _, p := range s.ports {
		n := len(p.line)
		p.line = slices.DeleteFunc(p.line, func(o *order) bool {
			switch {
			case s.clients[o.c.id] != o.c:
				return true
			case o.v.gone || o.v.State != store.VehicleTowed || o.v.Owner != o.c.char:
				return true
			case o.c.seat != 0 || !p.within(o.c.entity.State.Pos, kioskAway):
				o.c.send(msg{data: portNote{Port: p.ID, Line: len(p.line), Vehicle: o.v.ID, Reason: portLeft}.frame()})
				return true
			}
			return false
		})
		for len(p.line) > 0 {
			d := s.free(p, p.line[0].c.entity.State.Pos)
			if d == nil {
				break
			}
			v := p.line[0].v
			p.line = p.line[1:]
			s.raise(p, d, v)
		}
		if len(p.line) != n {
			s.tellLine(p)
		}
		for _, d := range p.pads {
			v := d.fetched
			switch {
			case v == nil:
			case v.ent == nil || v.busy() || !v.bank().Empty() || v.UsedMs != d.used || p.under(v) != d:
				d.fetched = nil
			case now.Sub(d.out) >= fetchedLong && v.atRest() && !s.taken(d, v):
				s.tellStored(p, v, portUnused)
				s.lower(p, d, v)
			}
		}
	}
	for _, v := range s.vehicles {
		if v.ent == nil || v.gone || v.handed || v.busy() || v.public || v.temp || v.Owner == "" || !v.bank().Empty() ||
			now.Sub(time.UnixMilli(v.UsedMs)) < parkedLong || !v.atRest() || v.breaker != nil || !v.howling.IsZero() {
			continue
		}
		p := s.portAt(sim.Vec(v.ent.Pos), defs.PortReach)
		if p == nil {
			continue
		}
		d := p.under(v)
		if d != nil && s.taken(d, v) {
			continue // the next time
		}
		s.tellStored(p, v, portIdle)
		if d != nil {
			s.lower(p, d, v)
		} else {
			s.putAway(p, v)
		}
	}
}

// portFrames is what who joins has to know of the lifts and lines.
func (s *Server) portFrames() (frames [][]byte) {
	for _, p := range s.ports {
		for _, d := range p.pads {
			if d.v != nil && d.v.ent != nil {
				frames = append(frames, d.frame(p))
			}
		}
		if len(p.line) > 0 {
			frames = append(frames, portNote{Port: p.ID, Line: len(p.line)}.frame())
		}
	}
	return frames
}
