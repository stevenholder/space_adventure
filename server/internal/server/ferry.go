// The scheduled shuttles (docs/SHUTTLE.md): each between a port and a station
// over the same planet, or a base on it. Where one is follows from the clock
// alone, and none ever leaves its host.
package server

import (
	"math"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

const (
	ferryID    = "ferry." // and the line: the id of its vehicle's record
	ferryShut  = 4.0      // seconds before it leaves that the ramp closes
	ferryClear = 8.0      // seconds before it lands that its pad is cleared
	clockEvery = 60       // seconds between two tellings of the time
	ferryCases = 6        // freight cases its rack holds
)

// What the event ferry says.
const (
	ferryBoarding = "boarding" // it stands, and leaves at the tick
	ferryAway     = "away"     // it lands at the tick
)

type ferryNote struct {
	Line    string  `json:"line"`
	Vehicle string  `json:"vehicle"`
	State   string  `json:"state"`
	Tick    uint32  `json:"tick"`
	Cases   int     `json:"cases"`
	Leg     float64 `json:"leg"` // seconds from a landing to the next, at the other end
	// End is where it stands or lands at Tick, 0 the port and 1 the far end, and
	// Next when it lands at the other one.
	End  int    `json:"end,omitempty"`
	Next uint32 `json:"next,omitempty"`
	// For the instruments: the name of the far end, and where it stands at the
	// port and there, in this host's coordinates.
	Name  string     `json:"name"`
	Stops [2]sim.Vec `json:"stops"`
}

// ferries are the shuttles as this host sees them. Under s.mu.
type ferries struct {
	at    float64        // Unix seconds at this tick
	clock func() float64 // the real ones; a test has its own
	lines []*ferry
}

type ferry struct {
	*defs.Ferry
	dock *defs.Station // at the far end, nil for a base on the ground
	id   string        // of its vehicle's record
	at   float64       // seconds since it last left the port
	open bool          // the ramp is down
	note ferryNote
	ent  *sim.Ent // its body in the last tick
	late sim.Vec  // how far it still is from where it ought to be
}

func newFerries(reg *defs.Registry) ferries {
	var w ferries
	for i := range reg.Ferries {
		f := &ferry{Ferry: &reg.Ferries[i], id: ferryID + reg.Ferries[i].ID, open: true}
		f.dock = reg.StationOf(f.Ferry)
		w.lines = append(w.lines, f)
	}
	return w
}

// ferryOf is the line that v flies, nil for any other vehicle.
func (s *Server) ferryOf(v *vehicle) *ferry {
	for _, f := range s.ferries.lines {
		if v != nil && v.ID == f.id {
			return f
		}
	}
	return nil
}

// ---- the path --------------------------------------------------------------

// ferryPath is the way up from the port's pad to a station's. The way down
// is the same one backwards.
type ferryPath struct {
	port, over, mouth, hover, pad sim.Vec
	level                         [2]sim.Quat // standing on either pad
}

func (s *Server) ferryPath(f *ferry) ferryPath {
	st := f.dock
	var p ferryPath
	port, nose := s.ferryEnd(f.Port)
	p.port = port
	p.over = port.Add(terrain.Normalize(port).Scale(25))
	pad := st.Pads[*f.Far.Pad]
	at := func(y, z float64) sim.Vec { return sim.Vec(st.At(pad[0], y, z)) }
	p.pad, p.hover, p.mouth = at(0, pad[1]), at(2.2, pad[1]), at(2.2, st.Half[1]+38)
	_, _, north := terrain.Tangent(st.Pos)
	for i, end := range [][2]sim.Vec{{p.port, nose}, {p.pad, north}} {
		up := terrain.Normalize(end[0])
		ahead := terrain.Normalize(end[1].Sub(up.Scale(end[1].Dot(up))))
		p.level[i] = sim.QuatFromBasis(terrain.Cross(up, ahead), up, ahead)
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

// Of a line between two places on the planet.
const (
	ferryHeight = 120.0 // over the ground's datum, clear of the hills (TestFerryLines)
	ferryClimb  = 6.0   // degrees the nose is up on the climb, and before it comes down
)

// ferryEnd is a pad on the planet, and which way the nose points on it.
func (s *Server) ferryEnd(e defs.FerryEnd) (pos, ahead sim.Vec) {
	up := sim.Vec{0, 1, 0}
	if e.Zone != "" {
		up = terrain.Normalize(sim.Vec(s.reg.Zones[e.Zone].OriginDir))
	}
	// The zone's frame, and again at the pad (defs.ComposeZone).
	level := func(v, up sim.Vec) sim.Vec { return terrain.Normalize(v.Sub(up.Scale(v.Dot(up)))) }
	north := level(sim.Vec{0, 0, 1}, up)
	r := s.reg.Planet.Radius
	dir := terrain.Normalize(up.Scale(r).Add(terrain.Cross(up, north).Scale(e.At[0])).Add(north.Scale(e.At[1])))
	if s.terrain.Fine != nil { // not on one level all over
		r = s.terrain.SampleRadius(dir)
	}
	north = level(north, dir)
	sin, cos := math.Sincos(e.Yaw * math.Pi / 180)
	return dir.Scale(r + e.Height), north.Scale(cos).Add(terrain.Cross(dir, north).Scale(sin))
}

// ferryOver is where a line on the planet has it, t (0 to 1) of the way from the
// port to the base, and how it lies. It rises straight up, turns onto its
// course, and turns again before it comes down.
func (s *Server) ferryOver(f *ferry, t float64, back bool) (sim.Vec, sim.Quat) {
	leg := func(from, to float64) float64 { return eased((t - from) / (to - from)) }
	from, nose := s.ferryEnd(f.Port)
	to, noseTo := s.ferryEnd(f.Far)
	a, b := terrain.Normalize(from), terrain.Normalize(to)
	arc := math.Acos(max(-1, min(1, a.Dot(b))))
	// Up and along the great circle, at an angle along it.
	ahead := terrain.Normalize(b.Sub(a.Scale(a.Dot(b))))
	at := func(angle float64) (up, course sim.Vec) {
		sin, cos := math.Sincos(angle)
		return a.Scale(cos).Add(ahead.Scale(sin)), ahead.Scale(cos).Sub(a.Scale(sin))
	}
	turned := func(angle float64, nose sim.Vec) float64 { // from the course, towards the left hand
		up, course := at(angle)
		return math.Atan2(terrain.Cross(up, course).Dot(nose), course.Dot(nose))
	}
	near := func(d float64) float64 { return math.Remainder(d, 2*math.Pi) } // the short way round
	way := 0.0
	if back {
		way = math.Pi
	}
	first := turned(0, nose)
	yaw := first + near(way-first)*leg(.06, .3) + near(turned(arc, noseTo)-way)*leg(.7, .94)
	up, course := at(arc * leg(.06, .94))
	sin, cos := math.Sincos(yaw)
	z := course.Scale(cos).Add(terrain.Cross(up, course).Scale(sin))
	pitch := ferryClimb * math.Pi / 180 * (leg(.08, .2) - leg(.3, .42) + leg(.58, .7) - leg(.8, .92))
	q := sim.QuatMul(sim.QuatFromBasis(terrain.Cross(up, z), up, z), sim.Quat{-math.Sin(pitch / 2), 0, 0, math.Cos(pitch / 2)})
	r := s.reg.Planet.Radius
	return up.Scale(r + f.Port.Height*(1-leg(0, .35)) + f.Far.Height*leg(.65, 1) + ferryHeight*(leg(0, .35)-leg(.65, 1))), q
}

// ferryAt is its place, speed and attitude at seconds after it left the port.
func (s *Server) ferryAt(f *ferry, at float64) (pos, vel sim.Vec, q sim.Quat) {
	var path ferryPath
	if f.dock != nil {
		path = s.ferryPath(f)
	}
	where := func(at float64) (sim.Vec, sim.Quat) {
		out, home := at/f.Flight, (at-f.Flight-f.Stand[1])/f.Flight
		up, back := min(1, out), home >= 0
		if back {
			up = max(0, 1-home)
		}
		switch {
		case f.dock == nil:
			return s.ferryOver(f, up, back)
		case back:
			return path.at(up, -ferryPitch)
		}
		return path.at(up, ferryPitch)
	}
	const dt = .01
	pos, q = where(at)
	before, _ := where(max(0, at-dt))
	after, _ := where(min(f.Round(), at+dt))
	return pos, after.Sub(before).Scale(1 / (2 * dt)), q
}

// ferryStands is its place and attitude on the pad at an end, 0 the port.
func (s *Server) ferryStands(f *ferry, end int) (sim.Vec, sim.Quat) {
	pos, _, q := s.ferryAt(f, float64(end)*f.Flight)
	return pos, q
}

// ---- the service -----------------------------------------------------------

// stepFerries moves them on by a tick. Under s.mu, after the world stepped.
func (s *Server) stepFerries(tick uint32) {
	// The clock runs with the ticks, or it would jump about with their jitter,
	// and is led back to the real one.
	w := &s.ferries
	if w.clock == nil {
		w.clock = func() float64 { return float64(time.Now().UnixMicro()) / 1e6 }
	}
	w.at += sim.DT
	if off := w.clock() - w.at; math.Abs(off) > .25 {
		w.at += off
	} else {
		w.at += off * .01
	}
	for _, f := range w.lines {
		s.stepFerry(f, tick)
	}
	if tick%(clockEvery*sim.TickHz) == 0 {
		s.broadcast(s.clockFrame())
	}
}

// unix is the time that everything goes by that others can see too: the
// shuttles and how the planets turn (docs/SOLAR-SYSTEM.md "The clock"). Under s.mu.
func (s *Server) unix() float64 {
	if s.ferries.at == 0 { // before the first tick
		return float64(time.Now().UnixMicro()) / 1e6
	}
	return s.ferries.at
}

// clockFrame tells the time. Under s.mu.
func (s *Server) clockFrame() []byte {
	return protocol.EncodeEvent(protocol.Event{EventID: protocol.EventClock, Data: encodeJSON(map[string]float64{"at": s.unix()})})
}

func (s *Server) stepFerry(f *ferry, tick uint32) {
	// It leaves the port at 0, stands at the far end from there on, and at the
	// port from home on.
	there, back := f.Flight, f.Flight+f.Stand[1]
	home, round := back+f.Flight, f.Round()
	f.at = math.Mod(s.ferries.at-f.Offset, round)
	in := func(at float64) uint32 { // the tick in which it is so far, the next time
		return tick + uint32(math.Round(math.Mod(at-f.at+round, round)*sim.TickHz))
	}
	away := f.at < there || f.at >= back && f.at < home
	end := 0 // where it stands, or lands next
	if f.at < back {
		end = 1
	}
	lands, leaves := [2]float64{home, there}, [2]float64{round, back}
	note := ferryNote{State: ferryBoarding, Tick: in(leaves[end]), Leg: f.Flight + f.Stand[1-end], End: end, Next: in(lands[1-end])}
	if away {
		note.State, note.Tick = ferryAway, in(lands[end])
	}
	landings := 2 * int(math.Floor((s.ferries.at-f.Offset-there)/round))
	if f.at < there || f.at >= home {
		landings++
	}
	note.Cases = (landings*5 + 3) % (ferryCases + 1)
	s.ferrySays(f, note)
	stay := math.Mod(leaves[end]-f.at+round, round) // seconds until it leaves
	f.open = !away && stay > ferryShut

	pos, vel, q := s.ferryAt(f, f.at)
	for n, at := range lands {
		if left := math.Mod(at-f.at+round, round); left > 0 && left < ferryClear {
			s.clearFerryPad(f, n, left < 2)
		}
	}
	v := s.vehicles[f.id]
	if v == nil || v.ent == nil {
		v = s.standFerry(f, f.at)
		f.ent, f.late = v.ent, sim.Vec{}
	}
	e, sh := v.ent, v.ent.Data.(*sim.ShipState)
	if e != f.ent {
		f.ent, f.late = e, sim.Vec(e.Pos).Sub(pos)
	}
	if !away && !f.open {
		s.seatFerry(f, v, end)
	}
	f.late = f.late.Scale(.97)
	e.Pos, e.Vel, e.Quat, e.Flags = [3]float64(pos.Add(f.late)), [3]float64(vel), [4]float64(q), 0
	if !away {
		e.Pos, e.Vel, e.Flags = [3]float64(pos), [3]float64{}, protocol.FlagGrounded
	} else if s.isSpace(pos) {
		e.Flags = protocol.FlagSpace
	}
	sh.Grounded, sh.Space = e.Flags&protocol.FlagGrounded != 0, e.Flags&protocol.FlagSpace != 0
}

// ferrySays tells everybody when it leaves or lands, if that is news.
func (s *Server) ferrySays(f *ferry, n ferryNote) {
	n.Line, n.Vehicle, n.Name, n.Stops = f.ID, f.Vehicle, f.Name, f.note.Stops
	if n.Stops[0] == (sim.Vec{}) { // they do not move
		for end := range n.Stops {
			n.Stops[end], _ = s.ferryStands(f, end)
		}
	}
	old := f.note
	f.note = n
	if old.State != n.State || old.End != n.End || old.Cases != n.Cases || math.Abs(float64(old.Tick)-float64(n.Tick)) > sim.TickHz/2 {
		s.broadcast(f.frame())
	} else {
		f.note.Tick, f.note.Next = old.Tick, old.Next // what they were told
	}
}

func (f *ferry) frame() []byte {
	return protocol.EncodeEvent(protocol.Event{EventID: protocol.EventFerry, Data: encodeJSON(f.note)})
}

// standFerry puts it into the world.
func (s *Server) standFerry(f *ferry, at float64) *vehicle {
	def := s.reg.Vehicles[f.Vehicle]
	pos, _, q := s.ferryAt(f, at)
	v := s.addVehicle(&vehicle{Vehicle: store.Vehicle{ID: f.id, Def: def.ID, Health: def.Health, Stacks: store.Stacks{}}, public: true, temp: true})
	s.stand(v, 0, pos, q)
	return v
}

// ferryFoot is the ground in front of its ramp at an end, clear of everybody.
func (s *Server) ferryFoot(f *ferry, end int, c *client) sim.State {
	const back = 13.5 // behind its middle
	if end == 1 && f.dock != nil {
		pad := f.dock.Pads[*f.Far.Pad]
		return s.clearSpawnAt(c.id, s.onDeck(f.dock, [2]float64{pad[0], pad[1] - back}))
	}
	pos, q := s.ferryStands(f, end)
	if end == 1 && f.Far.Height > 0 { // a deck, which the search for a free spot does not know
		st := sim.SpawnStateAt(s.terrain, terrain.Normalize(pos))
		for _, x := range []float64{0, 1.1, -1.1, 2.2, -2.2, 3.3, -3.3} {
			st.Pos = pos.Add(sim.Rotate(q, sim.Vec{x, .05, -12.8}))
			if spot, ok := s.findSpawn(c.id, st); ok && spot.Pos == st.Pos {
				break
			}
		}
		return st
	}
	return s.clearSpawnAt(c.id, sim.SpawnStateAt(s.terrain, terrain.Normalize(pos.Add(sim.Rotate(q, sim.Vec{0, 0, -back})))))
}

// setDown takes a passenger out of it, or puts anybody who is in its way aside.
func (s *Server) setDown(f *ferry, end int, c *client) {
	seat := c.seat
	s.freeSeat(c)
	c.sat = nil
	c.entity.State = s.ferryFoot(f, end, c)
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
func (s *Server) seatFerry(f *ferry, v *vehicle, end int) {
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
		fit := !c.vitals.Downed() && !c.vitals.Dead()
		if !fit || int(seat) > bank.Crew() {
			s.setDown(f, end, c)
			continue
		}
		s.seat(c, v, seat)
		c.send(msg{data: protocol.EncodeSeatResult(protocol.SeatResult{EntityID: v.ent.ID, Seat: seat, Result: protocol.SeatGranted})})
	}
}

// underFerry is whether p, in its frame, is where it or its ramp stands.
func underFerry(p sim.Vec, margin float64) bool {
	return math.Abs(p[0]) < 4.2+margin && p[1] > -3 && p[1] < 7 && p[2] > -12-margin && p[2] < 8+margin
}

// onFerryPad is whether p is on or beside a pad of the shuttles on this planet.
func (s *Server) onFerryPad(p sim.Vec) bool {
	for _, f := range s.ferries.lines {
		for end := range 2 {
			if pos, q := s.ferryStands(f, end); underFerry(inFerry(p, pos, q), 4.5) {
				return true
			}
		}
	}
	return false
}

// clearFerryPad moves what is parked on its pad at an end out of its way, and at
// the last moment whoever stands there.
func (s *Server) clearFerryPad(f *ferry, end int, last bool) {
	pos, q := s.ferryStands(f, end)
	under := func(p sim.Vec, margin float64) bool { return underFerry(inFerry(p, pos, q), margin) }
	if last {
		for _, c := range s.clients {
			if c.seat == 0 && c.entity != nil && under(c.entity.State.Pos, .5) {
				s.setDown(f, end, c)
			}
		}
	}
	for _, v := range s.vehicles {
		if s.ferryOf(v) != nil || v.ent == nil || v.busy() || !under(sim.Vec(v.ent.Pos), 3.5) || !last && !v.atRest() {
			continue
		}
		s.moveFromPad(f, end, v, pos, q)
	}
}

func (s *Server) moveFromPad(f *ferry, end int, v *vehicle, pad sim.Vec, lies sim.Quat) {
	e := v.ent
	at, q, ok := sim.Vec{}, sim.Quat{0, 0, 0, 1}, true
	if end == 1 && f.dock != nil {
		if at, q, ok = s.freePad(f.dock); !ok && v.bank().Empty() { // no room: as if it had been towed
			if v.public {
				s.removeVehicle(v)
			} else {
				s.leaveWorld(v, store.VehicleTowed)
			}
			return
		} else if !ok { // outside the hangar's mouth
			at = sim.Vec(f.dock.At(f.dock.Pads[*f.Far.Pad][0]+40, 2.2, f.dock.Half[1]+78))
		}
	} else {
		var taken []sim.Vec
		for z := -12.0; z <= 12; z += 6 { // its own footprint
			taken = append(taken, pad.Add(sim.Rotate(lies, sim.Vec{0, 0, z})))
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
