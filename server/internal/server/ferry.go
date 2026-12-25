// The scheduled shuttle between Haven Port and Haven Station (docs/SHUTTLE.md).
//
// Where it is follows from the clock alone, so its two hosts agree without a
// word: the one it leaves drops it at the border and the other one has it from
// there. Only with passengers is it a crossing like any other (travel.go).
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

const (
	ferryID    = "ferry" // of its record, on every host
	ferryShut  = 4.0     // seconds before it leaves that the ramp closes
	ferryClear = 8.0     // seconds before it lands that its pad is cleared
	ferryCases = 6       // freight cases its rack holds
)

// What the event ferry says.
const (
	ferryNone     = "none"     // no service from here
	ferryBoarding = "boarding" // it stands here, and leaves at the tick
	ferryAway     = "away"     // it lands here at the tick
)

type ferryNote struct {
	State string  `json:"state"`
	Tick  uint32  `json:"tick"`
	Cases int     `json:"cases"`
	Leg   float64 `json:"leg"` // seconds from a landing to the next, at the other end
}

// ferry is the shuttle as this host sees it. Under s.mu.
type ferry struct {
	at    float64        // Unix seconds at this tick
	clock func() float64 // the real ones; a test has its own
	since float64        // seconds since it last landed here
	note  ferryNote
	ent   *sim.Ent // its body in the last tick
	late  sim.Vec  // how far it still is from where it ought to be
}

// ---- the path --------------------------------------------------------------

// ferryPath is the way up from the port's pad to the station's. The way down
// is the same one backwards.
type ferryPath struct {
	port, over, mouth, hover, pad sim.Vec
	level                         [2]sim.Quat // standing on either pad
}

func (s *Server) ferryPath() ferryPath {
	f, st := s.reg.Ferry, s.stationDef()
	dir := terrain.Normalize(sim.Vec{f.Port[0], s.reg.Planet.Radius, f.Port[1]})
	var p ferryPath
	// By the planet's radius and not by the terrain: the space host has none.
	// The port is level at it.
	p.port = dir.Scale(s.reg.Planet.Radius)
	p.over = dir.Scale(s.reg.Planet.Radius + 25)
	pad := st.Pads[f.Pad]
	p.pad = sim.Vec(st.Pos).Add(sim.Vec{pad[0], 0, pad[1]})
	p.hover = p.pad.Add(sim.Vec{0, 2.2, 0})
	p.mouth = p.pad.Add(sim.Vec{0, 2.2, st.Half[1] - pad[1] + 38})
	for i, at := range []sim.Vec{p.port, p.pad} { // nose to +Z
		up := terrain.Normalize(at)
		ahead := terrain.Normalize(sim.Vec{0, 0, 1}.Sub(up.Scale(up[2])))
		p.level[i] = sim.QuatFromBasis(terrain.Cross(up, ahead), up, ahead)
	}
	// All of it in this host's coordinates.
	planet, space := s.ferryPlanet(), s.ferrySpace()
	here := planet
	if s.inSpace() {
		here = space
	}
	for _, at := range []*sim.Vec{&p.port, &p.over} {
		*at = at.Add(shift(planet, here))
	}
	for _, at := range []*sim.Vec{&p.mouth, &p.hover, &p.pad} {
		*at = at.Add(shift(space, here))
	}
	return p
}

// eased goes from 0 to 1 without a jolt at either end.
func eased(t float64) float64 {
	t = max(0, min(1, t))
	return t * t * t * (t*(6*t-15) + 10)
}

// at is where it is t (0 to 1) of the way up, and how it lies. pitch is how
// far the nose is up on the way, in degrees.
func (p *ferryPath) at(t, pitch float64) (sim.Vec, sim.Quat) {
	leg := func(from, to float64) float64 { return eased((t - from) / (to - from)) }
	pos := p.port.
		Add(p.over.Sub(p.port).Scale(leg(0, .1))).
		Add(p.mouth.Sub(p.over).Scale(leg(.03, .78))).
		Add(p.hover.Sub(p.mouth).Scale(leg(.73, .93))).
		Add(p.pad.Sub(p.hover).Scale(leg(.92, 1)))
	q := slerp(p.level[0], p.level[1], leg(.1, .7))
	nose := -pitch * math.Pi / 180 * (leg(.05, .2) - leg(.55, .72))
	return pos, sim.QuatMul(q, sim.Quat{math.Sin(nose / 2), 0, 0, math.Cos(nose / 2)})
}

// slerp between two attitudes less than half a turn apart.
func slerp(a, b sim.Quat, t float64) sim.Quat {
	n := 0.0
	for i := range a {
		a[i] += (b[i] - a[i]) * t // the two ends are 15 degrees apart: straight is close enough
		n += a[i] * a[i]
	}
	for i := range a {
		a[i] /= math.Sqrt(n)
	}
	return a
}

const ferryPitch = 22.0

// ferryAt is its place, speed and attitude since seconds after it landed here.
func (s *Server) ferryAt(since float64) (pos, vel sim.Vec, q sim.Quat) {
	f, path := s.reg.Ferry, s.ferryPath()
	share := func(since float64) (up, pitch float64) {
		switch out, back := (since-f.Stand)/f.Flight, (since-2*f.Stand-f.Flight)/f.Flight; {
		case since < f.Stand:
			up, pitch = 0, ferryPitch
		case back < 0:
			up, pitch = min(1, out), ferryPitch
		default:
			up, pitch = 1-back, -ferryPitch
		}
		if s.inSpace() { // the other end of the same path
			return 1 - up, -pitch
		}
		return up, pitch
	}
	const dt = .01
	pos, q = path.at(share(since))
	before, _ := path.at(share(max(0, since-dt)))
	after, _ := path.at(share(since + dt))
	return pos, after.Sub(before).Scale(1 / (2 * dt)), q
}

// ---- the service -----------------------------------------------------------

func (s *Server) stationDef() *defs.Station {
	for i := range s.reg.System {
		if s.reg.System[i].Station != nil {
			return s.reg.System[i].Station
		}
	}
	return nil
}

// ferryRuns is whether it can take anybody anywhere from here.
func (s *Server) ferryRuns() bool { return s.travels() && s.mesh.secret != nil && !s.mesh.noTravel }

// ferryOpen is whether the ramp is down: one gets in and out.
func (s *Server) ferryOpen() bool {
	return s.ferry.note.State == ferryNone || s.ferry.note.State == ferryBoarding && s.ferry.since < s.reg.Ferry.Stand-ferryShut
}

// stepFerry moves it on by a tick. Under s.mu, after the world stepped.
func (s *Server) stepFerry(tick uint32) {
	f, w := s.reg.Ferry, &s.ferry
	if f == nil || s.stationDef() == nil {
		return
	}
	if !s.ferryRuns() {
		if w.note.State == "" {
			if !s.inSpace() { // it stands at the port, for show
				s.standFerry(0)
			}
			s.ferrySays(ferryNote{State: ferryNone, Cases: 3})
		}
		return
	}
	// The clock runs with the ticks, or it would jump about with their jitter,
	// and is led back to the real one.
	if w.clock == nil {
		w.clock = func() float64 { return float64(time.Now().UnixMicro()) / 1e6 }
	}
	w.at += sim.DT
	if off := w.clock() - w.at; math.Abs(off) > .25 {
		w.at += off
	} else {
		w.at += off * .01
	}
	// Both hosts count from its leaving the port, at every full round.
	half := f.Flight + f.Stand
	round, landed := 2*half, f.Flight
	if !s.inSpace() {
		landed += half
	}
	since := math.Mod(w.at-landed+round, round)
	w.since = since
	leg := int(math.Floor((w.at - f.Flight) / half))
	in := func(sec float64) uint32 { return tick + uint32(math.Round(sec*sim.TickHz)) }
	note := ferryNote{ferryAway, in(round - since), (leg*5 + 3) % (ferryCases + 1), half}
	if since < f.Stand {
		note.State, note.Tick = ferryBoarding, in(f.Stand-since)
	}
	s.ferrySays(note)

	pos, vel, q := s.ferryAt(since)
	r := pos.Len()
	if s.inSpace() {
		r = pos.Sub(shift(s.ferryPlanet(), s.mesh.here)).Len()
	}
	leaving, coming := since >= f.Stand && since < half, since >= round-f.Flight
	here := since < f.Stand
	if p := s.ferryPlanet(); s.inSpace() { // the borders of travel.go
		here = here || leaving && r > p.Enter || coming && r >= p.Leave
	} else {
		here = here || leaving && r < p.Leave || coming && r <= p.Enter
	}
	if left := round - since; left < ferryClear {
		s.clearFerryPad(left < 2)
	}
	v := s.vehicles[ferryID]
	if v == nil || v.ent == nil {
		if !here {
			return
		}
		v = s.standFerry(since)
		w.ent, w.late = v.ent, sim.Vec{}
	}
	e, sh := v.ent, v.ent.Data.(*sim.ShipState)
	if sh.Held {
		return // its crossing is being decided
	}
	if e != w.ent { // it came over the border, late by as long as that took
		w.ent, w.late = e, sim.Vec(e.Pos).Sub(pos)
	}
	if since >= f.Stand-ferryShut && since < f.Stand {
		s.seatFerry(v)
	}
	s.ferryTravel(v, since >= f.Stand-ferryShut && since < half, since >= f.Stand && sh.Grounded, here || coming)
	if sh.Held {
		return
	}
	if !here && !coming { // the other host has it now
		s.removeVehicle(v)
		w.ent = nil
		return
	}
	w.late = w.late.Scale(.97)
	e.Pos, e.Vel, e.Quat, e.Flags = [3]float64(pos.Add(w.late)), [3]float64(vel), [4]float64(q), 0
	if since < f.Stand {
		e.Pos, e.Vel, e.Flags = [3]float64(pos), [3]float64{}, protocol.FlagGrounded
	} else if s.isSpace(pos) {
		e.Flags = protocol.FlagSpace
	}
	sh.Grounded, sh.Space = e.Flags&protocol.FlagGrounded != 0, e.Flags&protocol.FlagSpace != 0
}

// ferryPlanet is the place its port is in.
func (s *Server) ferryPlanet() *defs.Place { return s.reg.PlaceByID(s.reg.Planet.ID) }

// ferrySays tells everybody when it leaves or lands, if that is news.
func (s *Server) ferrySays(n ferryNote) {
	old := s.ferry.note
	s.ferry.note = n
	if old.State != n.State || old.Cases != n.Cases || math.Abs(float64(old.Tick)-float64(n.Tick)) > sim.TickHz/2 {
		s.broadcast(s.ferryFrame())
	} else {
		s.ferry.note.Tick = old.Tick // what they were told
	}
}

func (s *Server) ferryFrame() []byte {
	return protocol.EncodeEvent(protocol.Event{EventID: protocol.EventFerry, Data: encodeJSON(s.ferry.note)})
}

// standFerry puts it into the world.
func (s *Server) standFerry(since float64) *vehicle {
	def := s.reg.Vehicles[s.reg.Ferry.Vehicle]
	pos, _, q := s.ferryAt(since)
	v := s.addVehicle(&vehicle{Vehicle: store.Vehicle{ID: ferryID, Def: def.ID, Health: def.Health, Stacks: store.Stacks{}}, public: true, temp: true})
	s.stand(v, 0, pos, q)
	return v
}

// ferryTravel sees to its passengers' crossing: asked for when the ramp shuts,
// frozen at the border as in travel(). off is the tick in which it takes off,
// here whether this host still flies it. Whoever cannot come is put down.
func (s *Server) ferryTravel(v *vehicle, leaving, off, here bool) {
	t := s.mesh.trips[v.ent.ID]
	sh := v.ent.Data.(*sim.ShipState)
	if leaving {
		for _, who := range sh.Seats {
			if c := s.clients[who]; who != 0 && c != nil && !c.canRide() {
				s.setDown(c)
			}
		}
	}
	if sh.Empty() || !leaving {
		if t != nil {
			s.cancelTrip(t)
		}
	} else if t == nil {
		t = &trip{ship: v.ent.ID, to: s.ferryTo()}
		s.mesh.trips[t.ship] = t
		s.ask(t, sh)
	} else if t.state == tripRefused && !off && here && time.Since(t.asked) >= time.Second {
		s.ask(t, sh)
	} else if t.state == tripReserved && !s.unchanged(t, sh) {
		s.cancelTrip(t) // asked again in the next tick
	} else if t.state == tripReserved && !here {
		s.freeze(t, sh)
		return
	} else if t.state == tripReserved && time.Since(t.extended) >= travelExtend {
		t.extended = time.Now()
		go s.extend(t)
	}
	if t = s.mesh.trips[v.ent.ID]; here && (!off || t == nil || t.state != tripRefused) {
		return
	}
	// ponytail: whoever is refused at the border is back at the start of the
	// flight. Turning round with them would need a timetable of its own.
	if t != nil {
		if t.state != tripRefused {
			s.refuse(t, refusedUnavailable) // they are told why
		}
		s.cancelTrip(t)
	}
	for _, who := range sh.Seats {
		if c := s.clients[who]; who != 0 && c != nil {
			s.setDown(c)
		}
	}
}

// ferryTo is the place at the other end.
func (s *Server) ferryTo() *defs.Place {
	if s.inSpace() {
		return s.ferryPlanet()
	}
	return s.ferrySpace()
}

func (s *Server) ferrySpace() *defs.Place {
	i := slices.IndexFunc(s.reg.System, func(p defs.Place) bool { return p.Station != nil })
	return &s.reg.System[i]
}

// canRide is whether c can cross as a passenger (aboard).
func (c *client) canRide() bool {
	l := c.link.Load()
	return c.ident != nil && c.ident.mesh != nil && (l == nil || l.travel) && !c.vitals.Downed() && !c.vitals.Dead()
}

// ferryFoot is the ground in front of its ramp, clear of everybody.
func (s *Server) ferryFoot(c *client) sim.State {
	const back = 13.5 // behind its middle
	at := s.reg.Ferry.Port
	if s.inSpace() {
		pad := s.station.Pads[s.reg.Ferry.Pad]
		return s.clearSpawnAt(c.id, s.onDeck([2]float64{pad[0], pad[1] - back}))
	}
	dir := terrain.Normalize(sim.Vec{at[0], s.reg.Planet.Radius, at[1] - back})
	return s.clearSpawnAt(c.id, sim.SpawnStateAt(s.terrain, dir))
}

// setDown takes a passenger out of it, or puts anybody who is in its way aside.
func (s *Server) setDown(c *client) {
	seat := c.seat
	s.freeSeat(c)
	c.sat = nil
	c.entity.State = s.ferryFoot(c)
	c.entity.PrevLook = c.entity.State.Facing
	if seat != 0 {
		c.send(msg{data: protocol.EncodeSeatResult(protocol.SeatResult{EntityID: c.id, Seat: seat, Result: protocol.SeatGranted})})
	}
}

// inFerry is where p is in the frame of a ship standing at pos.
func inFerry(p, pos sim.Vec, q sim.Quat) sim.Vec {
	return sim.Rotate(sim.Quat{-q[0], -q[1], -q[2], q[3]}, p.Sub(pos))
}

// seatFerry sits whoever stands in the cabin down when the ramp shuts, or puts
// them out.
func (s *Server) seatFerry(v *vehicle) {
	bank := v.bank()
	for _, c := range s.clients {
		if c.seat != 0 || c.entity == nil {
			continue
		}
		p := inFerry(c.entity.State.Pos, sim.Vec(v.ent.Pos), sim.Quat(v.ent.Quat))
		if math.Abs(p[0]) > 2.2 || p[1] < .9 || p[1] > 4 || p[2] < -7.7 || p[2] > 3.2 {
			continue
		}
		seat := uint16(bank.Def.Crew + 1)
		for int(seat) <= bank.Crew() && bank.Seats[seat] != 0 {
			seat++
		}
		if !c.canRide() || int(seat) > bank.Crew() {
			s.setDown(c)
			continue
		}
		s.seat(c, v, seat)
		c.send(msg{data: protocol.EncodeSeatResult(protocol.SeatResult{EntityID: v.ent.ID, Seat: seat, Result: protocol.SeatGranted})})
	}
}

// clearFerryPad moves what is parked on its pad out of its way, and at the last
// moment whoever stands there.
func (s *Server) clearFerryPad(last bool) {
	pos, _, q := s.ferryAt(0)
	under := func(p sim.Vec, margin float64) bool {
		l := inFerry(p, pos, q)
		return math.Abs(l[0]) < 4.2+margin && l[1] > -3 && l[1] < 7 && l[2] > -12-margin && l[2] < 8+margin
	}
	if last {
		for _, c := range s.clients {
			if c.seat == 0 && c.entity != nil && under(c.entity.State.Pos, .5) {
				s.setDown(c)
			}
		}
	}
	for _, v := range s.vehicles {
		if v.ID == ferryID || v.ent == nil || v.held() || !under(sim.Vec(v.ent.Pos), 3.5) || !last && !v.atRest() {
			continue
		}
		s.moveFromPad(v, pos)
	}
}

func (s *Server) moveFromPad(v *vehicle, pad sim.Vec) {
	e := v.ent
	at, q, ok := sim.Vec{}, sim.Quat{0, 0, 0, 1}, true
	if s.inSpace() {
		if at, ok = s.freePad(); !ok && v.bank().Empty() { // no room: as if it had been towed
			if v.public {
				s.removeVehicle(v)
			} else {
				s.leaveWorld(v, store.VehicleTowed)
			}
			return
		} else if !ok { // outside the hangar's mouth
			at = s.ferryPath().mouth.Add(sim.Vec{40, 0, 40})
		}
	} else {
		var taken []sim.Vec
		for z := -12.0; z <= 12; z += 6 { // its own footprint
			taken = append(taken, pad.Add(sim.Vec{0, 0, z}))
		}
		for _, o := range s.vehicles {
			if o.ent != nil && o != v {
				taken = append(taken, sim.Vec(o.ent.Pos))
			}
		}
		at, q = s.parkNear(v.def(s.reg), pad, sim.Quat(e.Quat), taken)
	}
	e.Pos, e.Quat, e.Vel = [3]float64(at), [4]float64(q), [3]float64{}
	if sh, is := e.Data.(*sim.ShipState); is {
		sh.Omega, sh.Grounded, sh.Space, e.Flags = sim.Vec{}, ok, !ok, protocol.FlagGrounded
		if !ok {
			e.Flags = protocol.FlagSpace
		}
	}
	s.vehicleChanged(v)
}
