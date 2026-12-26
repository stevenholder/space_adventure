package server

import (
	"log"
	"math"
	"slices"
	"time"

	"space-adventure/server/internal/ai"
	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
	"space-adventure/server/internal/war"
)

// What is on the roads of the supply war while somebody is near: a truck and its
// escort with four people, or six who go to take a place (docs/FRONTIER-WAR.md
// "A truck on its way"). Far from everybody a job is only a number (internal/war).
type convoy struct {
	job  *war.Job
	cars []*vehicle // the truck, the escort; none for a squad
	crew []*npcAI
	doing
	since uint32 // the tick it began to do that
	calm  int    // ticks without an enemy
	speed float64
	lane  float64 // m to the right of the road's middle
	want  float64 // the lane it goes to; NaN: there is no way past
	slip  float64 // m to the right for each m ahead: how it changes the lane
	stuck int     // ticks it has waited for something
	push  bool    // it has waited long enough for people, and creeps on
}

type doing int

const (
	drives doing = iota
	fights       // stopped, and the people are off
	boards
	takes // a squad at the place it came for
	done  // it is there; it goes when nobody looks
)

const (
	truckDef  = "vehicle.truck.neutral"
	escortDef = "vehicle.rover"

	convoyIn    = 650.0           // m to the nearest player: it is there
	convoyOut   = 760.0           // and gone again
	convoyLane  = 1.9             // m right of the middle: two trucks pass each other
	convoySlip  = .4              // m sideways for each m on, at most
	convoyPast  = 14.0            // m before a vehicle or a person it stops, to have room to go round
	convoyNear  = 9.0             // with somebody nearer than that it does not
	convoyLead  = 22.0            // m the escort is ahead
	convoyPush  = 20 * sim.TickHz // it waits so long for people who are no enemies
	convoyCreep = 1.5             // m/s
	convoyGoes  = 2.5             // m/s², faster
	convoyStops = 6.0             // and slower
	convoyEnemy = 80.0            // m: an enemy so near stops it
	convoyCalm  = 20 * sim.TickHz
	convoyBoard = 10 * sim.TickHz
	convoyStay  = 180 * sim.TickHz // it stands where it arrived, at most
	roadRound   = 5.0              // m before and after a point that its curve is drawn through
	wreckLane   = 6.5              // m off the middle: beside the road
	wreckStay   = 30 * time.Minute // a truck of nobody's
	wreckSeen   = 300.0
	squadSlot   = 2.5 // m between two rows of a squad
)

var sideNames = map[string]string{"compact": "Breakwater Compact", "league": "Kiln League", "assembly": "Canopy Assembly"}

// ---- where a job is ---------------------------------------------------------

// point is s metres along the road, from its first end.
func (r *road) point(s float64) sim.Vec {
	s = min(max(s, 0), r.length())
	i, _ := slices.BinarySearch(r.past, s)
	i = min(max(i, 1), len(r.at)-1)
	from, to := r.past[i-1], r.past[i]
	k := 0.0
	if to > from {
		k = (s - from) / (to - from)
	}
	return r.at[i-1].Scale(1 - k).Add(r.at[i].Scale(k))
}

// spot is where j's At would be m, along its way, through places and over junctions too.
func (w *warState) spot(j *war.Job, m float64) sim.Vec {
	leg := min(j.Leg, len(j.Way)-2)
	if j.Leg > leg { // it is there
		m += w.Links[w.RoadOf(j, leg)].Length
	}
	for leg > 0 {
		end, through, next := w.Leg(j, leg-1)
		if m >= next {
			break
		}
		leg--
		m += end + through - next
	}
	end, through, next := w.Leg(j, leg)
	for leg+2 < len(j.Way) && m > end+through {
		leg++
		m -= end + through - next
		end, through, next = w.Leg(j, leg)
	}
	l := w.RoadOf(j, leg)
	if m > end && leg+2 < len(j.Way) {
		if t, ok := w.turns[[3]int{j.Way[leg+1], l, w.RoadOf(j, leg+1)}]; ok {
			return t.point(m - end)
		}
	}
	if w.Links[l].A != j.Way[leg] {
		m = w.Links[l].Length - m
	}
	return w.roads[l].point(m)
}

// ends are where j's whole way begins and stops, as spot counts from its leg.
func (w *warState) ends(j *war.Job) (first, last float64) {
	starts := 0.0 // where on the leg's road it began
	for leg := range j.Way[1:] {
		end, through, next := w.Leg(j, leg)
		if leg < j.Leg {
			first -= end + through - starts
		} else {
			last += end + through - starts
		}
		if leg == j.Leg {
			first, last = first+starts, last+starts
		}
		starts = next
	}
	return first, last
}

// pose is where something stands m metres from the leg's beginning, lane metres to the
// right of the middle, and where it looks. On a bridge it is
// at the road's height; past an end of the way it is at that end.
func (s *Server) pose(j *war.Job, m, lane float64) (pos, fwd sim.Vec) {
	w := s.war
	first, last := w.ends(j)
	m = min(max(m, first), last)
	a, b, c := w.spot(j, m-roadRound), w.spot(j, m), w.spot(j, m+roadRound)
	mid := a.Add(b.Scale(2)).Add(c).Scale(.25)
	fwd = terrain.Normalize(c.Sub(a))
	up := terrain.Normalize(mid)
	dir := terrain.Normalize(mid.Add(rightOf(up, fwd).Scale(lane)))
	return dir.Scale(max(s.terrain.SampleRadius(dir), mid.Len())), fwd
}

// rightOf is the right hand of who looks along fwd. The world is right-handed: a body's own
// x axis, Cross(up, fwd), is its left.
func rightOf(up, fwd sim.Vec) sim.Vec { return terrain.Cross(fwd, up) }

// poseQuat stands something on up, its nose along fwd.
func poseQuat(pos, fwd sim.Vec) sim.Quat {
	x := terrain.Normalize(terrain.Cross(terrain.Normalize(pos), fwd))
	return sim.QuatFromBasis(x, terrain.Cross(fwd, x), fwd)
}

// left is how far j still has to go on its last leg, or a lot.
func (w *warState) left(j *war.Job) float64 {
	switch {
	case j.Leg+1 >= len(j.Way):
		return 0
	case j.Leg+2 < len(j.Way):
		return math.Inf(1)
	}
	return w.Links[w.Road(j)].Length - j.At
}

// ---- into the world and out of it -------------------------------------------

// stepConvoys moves what is on the road near players. After stepNPCs, before
// world.Step, which leaves these vehicles alone (rests). Under s.mu.
func (s *Server) stepConvoys(tick uint32) {
	w := s.war
	if w == nil {
		return
	}
	if tick%10 == 0 {
		s.meetConvoys(tick)
	}
	for id, c := range w.convoys {
		switch {
		case len(c.cars) > 0:
			s.stepTruck(c, tick)
		default:
			s.stepSquad(c, tick)
		}
		if w.convoys[id] == c && c.doing == done && (tick-c.since > convoyStay || !s.playerNear([3]float64(c.at(s)), 120)) {
			s.dissolve(c)
		}
	}
	if tick%sim.TickHz == 0 {
		for _, n := range slices.Clone(s.npcAI) { // who fell and does not come back
			if st, ok := n.ent.Data.(*sim.NPCState); ok && n.once && n.ent.Flags&protocol.FlagDead != 0 && st.RespawnTicks <= 2 {
				s.removeNPC(n)
			}
		}
	}
}

func (c *convoy) at(s *Server) sim.Vec {
	if len(c.cars) > 0 {
		return sim.Vec(c.cars[0].ent.Pos)
	}
	p, _ := s.pose(c.job, c.job.At, 0)
	return p
}

// meetConvoys makes bodies for jobs somebody comes near to, and numbers of those
// everybody has left.
func (s *Server) meetConvoys(tick uint32) {
	w := s.war
	nearest := func(p sim.Vec) float64 {
		best := math.Inf(1)
		for _, c := range s.clients {
			best = min(best, distSq(c.entity.State.Pos, p))
		}
		return math.Sqrt(best)
	}
	for _, c := range w.convoys {
		if nearest(c.at(s)) > convoyOut {
			s.dissolve(c)
		}
	}
	for _, j := range w.Jobs {
		if w.convoys[j.ID] != nil {
			continue
		}
		at := w.spot(j, j.At)
		if j.Seen = nearest(at) < convoyIn; j.Seen { // it waits while there is no room for it
			s.appear(j, tick)
		}
	}
	for _, j := range w.Wrecks {
		s.leaveWreck(j)
	}
	w.Wrecks = w.Wrecks[:0]
}

// appear gives j bodies, where it is.
func (s *Server) appear(j *war.Job, tick uint32) {
	c := &convoy{job: j, since: tick, lane: convoyLane, want: convoyLane}
	who := func(i int) string {
		return "npc." + j.Faction + "." + []string{"guard", "guard", "guard", "gunner"}[i%4]
	}
	if j.Squad {
		for i := range s.war.Rules.Attack.People {
			pos, fwd := s.pose(j, j.At-float64(i/2)*squadSlot, float64(i%2*2-1))
			n := s.addNPC(who(i), pos, poseQuat(pos, fwd))
			n.once = true
			c.crew = append(c.crew, n)
		}
		s.war.convoys[j.ID] = c
		return
	}
	rows := []*defs.Vehicle{s.reg.Vehicles[truckDef], s.reg.Vehicles[escortDef]}
	for i, def := range rows {
		pos, _ := s.pose(j, j.At+float64(i)*convoyLead, convoyLane)
		reach := def.Hull.Box.Half[2] + 1
		if s.playerNear([3]float64(pos), reach) || slices.ContainsFunc(s.worldEnts, func(e *sim.Ent) bool {
			d := sim.VehicleDef(e)
			return d != nil && sim.Vec(e.Pos).Sub(pos).Len() < reach+d.Hull.Box.Half[0]
		}) {
			return
		}
	}
	for i, def := range rows {
		pos, fwd := s.pose(j, j.At+float64(i)*convoyLead, convoyLane)
		v := s.newVehicle(def)
		v.temp, v.convoy, v.OwnerName = true, c, sideNames[j.Faction]
		s.stand(v, 0, pos, poseQuat(pos, fwd))
		c.cars = append(c.cars, v)
	}
	c.cars[0].Stacks = store.Stacks{{Item: freightItem + j.Good.String(), Qty: j.Cases}}
	for i := range 4 {
		n := s.addNPC(who(i), sim.Vec(c.cars[0].ent.Pos), sim.Quat(c.cars[0].ent.Quat))
		n.once = true
		c.crew = append(c.crew, n)
	}
	s.sitDown(c)
	s.placeCars(c)
	s.war.convoys[j.ID] = c
}

// dissolve takes c's bodies away; its job, if it still has one, goes on as a number.
func (s *Server) dissolve(c *convoy) {
	c.job.Seen = false
	for _, v := range c.cars {
		v.convoy = nil
		s.removeVehicle(v)
	}
	for _, n := range c.crew {
		s.removeNPC(n)
	}
	delete(s.war.convoys, c.job.ID)
}

// addNPC puts somebody into the world while it runs. Under s.mu.
func (s *Server) addNPC(def string, pos sim.Vec, quat sim.Quat) *npcAI {
	arch := s.reg.NPCs[def]
	e := &sim.Ent{ID: s.nextWorldID(), Kind: sim.EntityKind(protocol.EntityTypeNPC), Pos: [3]float64(pos), Quat: [4]float64(quat), Health: arch.MaxHealth, Def: def,
		Data: sim.CombatStateFor(def, arch, [3]float64(pos), [4]float64(quat))}
	s.world.Add(e)
	n := newNPCAI(e, arch)
	n.steer.DeckOffset = s.deckAt(pos)
	s.npcAI = append(s.npcAI, n)
	return n
}

// deckAt is how high pos is over the ground, 0 on it.
func (s *Server) deckAt(pos sim.Vec) float64 {
	if h := pos.Len() - s.terrain.SampleRadius(terrain.Normalize(pos)); h > .3 {
		return h
	}
	return 0
}

// removeNPC takes n out of the world for good. Not from inside stepNPCs. Under s.mu.
func (s *Server) removeNPC(n *npcAI) {
	s.endChannelsOn(n.ent.ID, "gone")
	s.world.Remove(n.ent.ID)
	s.npcAI = slices.DeleteFunc(s.npcAI, func(o *npcAI) bool { return o == n })
}

func (n *npcAI) alive() bool {
	return n.ent.Health > 0 && n.ent.Flags&(protocol.FlagDead|protocol.FlagDowned) == 0
}

// lying is down or alive: somebody can still finish or help it.
func (n *npcAI) lying() bool { return n.ent.Flags&protocol.FlagDowned != 0 }

// ---- the truck --------------------------------------------------------------

func (s *Server) stepTruck(c *convoy, tick uint32) {
	w, j := s.war, c.job
	up, lies := 0, 0
	for _, n := range c.crew {
		if n.alive() {
			up++
		} else if n.lying() {
			lies++
		}
	}
	if up == 0 {
		if lies == 0 {
			s.loseTruck(c)
		}
		return
	}
	threat := (tick+uint32(j.ID))%5 == 0 && c.doing != done && s.threatened(c)
	switch c.doing {
	case drives, done:
		if threat {
			c.doing, c.since, c.calm = fights, tick, 0
			break
		}
		goal := w.Speed(j)
		if j.Wait > 0 {
			j.Wait -= sim.DT
			goal = 0
		}
		if (tick+uint32(j.ID))%4 == 0 {
			s.chooseLane(c)
		}
		if c.push {
			goal = min(goal, convoyCreep)
		}
		if c.doing == done || math.IsNaN(c.want) {
			goal = 0
		}
		s.roll(c, goal)
	case fights:
		if c.speed > 0 {
			if s.roll(c, 0); c.speed == 0 {
				s.getOff(c)
			}
			break
		}
		for _, n := range c.crew {
			threat = threat || n.alive() && n.brain.TargetID != 0
		}
		if c.calm++; threat {
			c.calm = 0
		}
		if c.calm >= convoyCalm {
			c.doing, c.since = boards, tick
			for i, n := range c.crew {
				n.brain.Post = [3]float64(c.door(s, i))
				n.brain.State, n.brain.TargetID = ai.StateLeash, 0
			}
		}
	case boards:
		if threat {
			c.doing, c.since, c.calm = fights, tick, 0
			break
		}
		all := true
		for _, n := range c.crew {
			all = all && (!n.alive() || vecDist(n.ent.Pos, n.brain.Post) < 3)
		}
		if all || tick-c.since > convoyBoard {
			s.sitDown(c)
			c.doing, c.since = drives, tick
			s.placeCars(c)
		}
	}
}

// threatened is whether an enemy of c's faction is near its truck. Under s.mu.
func (s *Server) threatened(c *convoy) bool {
	at := c.cars[0].ent.Pos
	for _, p := range s.clients {
		if p.vitals.Health > 0 && !p.vitals.Downed() && !p.vitals.Dead() && vecDist(p.entity.State.Pos, at) < convoyEnemy && s.foe(c.job.Faction, p, s.safeAt(p.entity.State.Pos)) {
			return true
		}
	}
	return false
}

// shotAt is a shot of p's from from along dir over dist metres: a convoy it passes
// closely, or hits, takes it as an attack. Under s.mu.
func (s *Server) shotAt(p *client, from, dir sim.Vec, dist float64) {
	if s.war == nil {
		return
	}
	for _, c := range s.war.convoys {
		if c.job.Faction == s.factionOf(p) || len(c.cars) == 0 {
			continue
		}
		for _, v := range c.cars {
			d := sim.Vec(v.ent.Pos).Add(terrain.Normalize(sim.Vec(v.ent.Pos)).Scale(1.5)).Sub(from)
			if along := d.Dot(dir); along > 0 && along < dist+4 && d.Sub(dir.Scale(along)).Len() < 3.5 {
				s.markFoe(p, c.job.Faction)
			}
		}
	}
}

// roll drives c on for a tick, towards the speed goal.
func (s *Server) roll(c *convoy, goal float64) {
	w, j := s.war, c.job
	if c.speed < goal {
		c.speed = min(goal, c.speed+convoyGoes*sim.DT)
	} else {
		c.speed = max(goal, c.speed-convoyStops*sim.DT)
	}
	if c.slip = 0; !math.IsNaN(c.want) && c.speed > 0 {
		step := c.speed * sim.DT
		c.slip = min(max((c.want-c.lane)/step, -convoySlip), convoySlip)
		c.lane += c.slip * step
	}
	if c.speed > 0 && c.doing != done {
		if w.Move(j, c.speed*sim.DT); !slices.Contains(w.Jobs, j) {
			c.doing, c.since = done, s.tickNo // it is there; the cases are in the store
			c.cars[0].Stacks = store.Stacks{}
		}
	}
	s.placeCars(c)
}

// carAt is where car i stands. The escort goes over to the left where the way ends, and
// the truck stops beside it.
func (s *Server) carAt(c *convoy, i int) (pos, fwd sim.Vec) {
	if i == 0 {
		return s.pose(c.job, c.job.At, c.lane)
	}
	left := s.war.left(c.job)
	over := min(max((left-15)/25, 0), 1) // 1 on the road, 0 at the end
	lane := c.lane*over - convoyLane*1.2*(1-over)
	return s.pose(c.job, c.job.At+min(convoyLead, left), lane)
}

// placeCars puts the vehicles and who sits in them where the job is.
func (s *Server) placeCars(c *convoy) {
	for i, v := range c.cars {
		pos, fwd := s.carAt(c, i)
		fwd = terrain.Normalize(fwd.Add(rightOf(terrain.Normalize(pos), fwd).Scale(c.slip))) // the nose to where it goes over
		v.ent.Pos, v.ent.Quat, v.ent.Vel = [3]float64(pos), [4]float64(poseQuat(pos, fwd)), [3]float64(fwd.Scale(c.speed))
		v.ent.Flags |= protocol.FlagGrounded
	}
	for _, n := range c.crew {
		if n.ent.In == 0 {
			continue
		}
		for _, v := range c.cars {
			if v.ent.ID == n.ent.In {
				n.ent.Pos = [3]float64(sim.ComposeSeat(v.def(s.reg), sim.Vec(v.ent.Pos), sim.Quat(v.ent.Quat), n.ent.Seat))
				n.ent.Quat, n.ent.Vel = v.ent.Quat, v.ent.Vel
			}
		}
	}
}

// chooseLane keeps to the right, goes round a vehicle that stands there, and waits (NaN)
// where both sides are shut: for two vehicles across the road as long as they stand
// there, for people a while.
func (s *Server) chooseLane(c *convoy) {
	const over = -convoyLane * 1.2
	goes := c.lane < 0 || c.want == over && !s.inLane(c, c.lane, 2, true) // it is on its way round something
	c.push = false
	switch {
	case s.laneFree(c, convoyLane):
		c.want, c.stuck = convoyLane, 0
	case (goes || c.stuck > 2*sim.TickHz && !s.inLane(c, 0, convoyNear, true) && !s.inLane(c, convoyLane, convoyNear, true)) && s.laneFree(c, over):
		c.want = over
	default:
		sides := []float64{convoyLane, over} // the one it is on first
		if c.lane <= 0 {
			slices.Reverse(sides)
		}
		for _, side := range sides {
			if c.stuck > convoyPush && !s.inLane(c, side, convoyPast, false) {
				c.want, c.push = side, true
				return
			}
		}
		c.want = math.NaN()
		c.stuck += 4
	}
}

// laneFree is whether nothing stands in the lane before or beside c's cars.
func (s *Server) laneFree(c *convoy, lane float64) bool {
	return !s.inLane(c, lane, convoyPast, true) && !s.inLane(c, lane, convoyPast, false)
}

// inLane is whether a person (people), or else a vehicle, is in the lane before or
// beside c's cars, or nearer than room metres before one that stops now.
func (s *Server) inLane(c *convoy, lane, room float64, people bool) bool {
	for i, v := range c.cars {
		half := v.def(s.reg).Hull.Box.Half
		pos, fwd := s.carAt(c, i)
		right := rightOf(terrain.Normalize(pos), fwd)
		gap := half[2] + room + c.speed*c.speed/convoyStops
		hits := func(at [3]float64, long, wide float64) bool {
			d := sim.Vec(at).Sub(pos)
			along, side := d.Dot(fwd), d.Dot(right)
			if along <= -half[2]-long || along >= gap+long || math.Abs(side) > 20 {
				return false
			}
			if along > half[2] { // the road bends: which lane that is there, not straight on
				there, on := s.pose(c.job, c.job.At+float64(i)*convoyLead+along, c.lane)
				side = sim.Vec(at).Sub(there).Dot(rightOf(terrain.Normalize(there), on))
			}
			return math.Abs(side-(lane-c.lane)) < half[0]+.4+wide
		}
		if people {
			for _, p := range s.clients {
				if p.seat == 0 && p.entity.Health > 0 && hits(p.entity.State.Pos, sim.BodyRadius, sim.BodyRadius) {
					return true
				}
			}
			continue
		}
		for _, o := range s.vehicles {
			if o.ent == nil || o.convoy == c {
				continue
			}
			oq, box := sim.Quat(o.ent.Quat), o.def(s.reg).Hull.Box.Half
			ox, oz := sim.Rotate(oq, sim.Vec{1, 0, 0}), sim.Rotate(oq, sim.Vec{0, 0, 1})
			if o.convoy != nil && (o.convoy.doing == done || oz.Dot(fwd) < 0) {
				continue // one that comes towards us keeps to its own side
			}
			if hits(o.ent.Pos, math.Abs(ox.Dot(fwd))*box[0]+math.Abs(oz.Dot(fwd))*box[2], math.Abs(ox.Dot(right))*box[0]+math.Abs(oz.Dot(right))*box[2]) {
				return true
			}
		}
	}
	return false
}

// door is where the i-th of c's crew stands when it has got off.
func (c *convoy) door(s *Server, i int) sim.Vec {
	v := c.cars[i%len(c.cars)].ent
	half := sim.VehicleDef(v).Hull.Box.Half
	side := float64(i/2*2 - 1)
	at := sim.Vec(v.Pos).Add(sim.Rotate(sim.Quat(v.Quat), sim.Vec{side * (half[0] + 1.2), 0, half[2] * .4}))
	dir := terrain.Normalize(at)
	return dir.Scale(s.terrain.SampleRadius(dir) + s.deckAt(sim.Vec(v.Pos)))
}

// getOff is everybody of the crew leaving the vehicles, to fight.
func (s *Server) getOff(c *convoy) {
	for _, v := range c.cars {
		v.bank().Seats = [defs.MaxSeats + 1]uint32{}
	}
	for i, n := range c.crew {
		if n.ent.In == 0 {
			continue
		}
		at := c.door(s, i)
		n.ent.In, n.ent.Seat, n.ent.Pos, n.ent.Vel = 0, 0, [3]float64(at), [3]float64{}
		n.steer.Pos, n.steer.DeckOffset = n.ent.Pos, s.deckAt(at)
		n.steer.Facing = [3]float64(terrain.Normalize(at.Sub(sim.Vec(c.cars[i%len(c.cars)].ent.Pos))))
		n.brain.Post = n.ent.Pos
	}
}

// sitDown puts who is left of the crew into the seats, the truck's wheel first. An
// escort nobody is left for stays behind, for whoever wants a ride.
func (s *Server) sitDown(c *convoy) {
	var up []*npcAI
	for _, n := range c.crew {
		if n.alive() {
			up = append(up, n)
		}
	}
	for _, v := range c.cars {
		v.bank().Seats = [defs.MaxSeats + 1]uint32{}
	}
	if len(up) == 1 && len(c.cars) > 1 {
		s.leaveBehind(c.cars[1])
		c.cars = c.cars[:1]
	}
	for i, n := range up {
		v, seat := c.cars[i%len(c.cars)], uint16(i/len(c.cars)+1)
		v.bank().Seats[seat] = n.ent.ID
		n.ent.In, n.ent.Seat = v.ent.ID, seat
	}
}

// leaveBehind makes a convoy's escort a vehicle for everybody, until it has stood empty for a while.
func (s *Server) leaveBehind(v *vehicle) {
	v.convoy, v.public, v.OwnerName = nil, true, ""
	v.bank().Public = sim.PublicLoaner
	s.setOwner(v, "", "")
}

// loseTruck is the crew's death: the truck is whoever takes it, with its cases.
func (s *Server) loseTruck(c *convoy) {
	v := c.cars[0]
	for _, o := range c.cars[1:] {
		s.leaveBehind(o)
	}
	v.convoy, v.ent.Vel = nil, [3]float64{}
	s.nobodys(v)
	if slices.Contains(s.war.Jobs, c.job) {
		s.war.Lose(c.job)
	}
	delete(s.war.convoys, c.job.ID)
	log.Printf("war: a truck of %s with %d %s is lost near %s", c.job.Faction, c.job.Cases, c.job.Good, s.war.Places[c.job.To()].ID)
}

// nobodys makes v a truck that stands open for whoever comes, and is kept.
func (s *Server) nobodys(v *vehicle) {
	v.temp, v.Locked, v.AutoLock, v.fromWar, v.UsedMs = false, false, false, true, nowMs()
	v.ent.Vel = [3]float64{}
	s.setOwner(v, "", "")
}

// leaveWreck is a truck that was lost where nobody saw it: beside the road, half full.
func (s *Server) leaveWreck(j *war.Job) {
	if j.Cases < 2 {
		return
	}
	pos, fwd := s.pose(j, j.At, wreckLane)
	v := s.newVehicle(s.reg.Vehicles[truckDef])
	v.Stacks = store.Stacks{{Item: freightItem + j.Good.String(), Qty: j.Cases / 2}}
	s.stand(v, 0, pos, poseQuat(pos, fwd))
	s.nobodys(v)
}

// withWar adds the war's row to a write of a vehicle whose hold came out of it, so
// that the cases are never in both. Under structWriteMu, s.mu NOT held.
func (s *Server) withWar(keys []string) []string {
	s.mu.Lock()
	defer s.mu.Unlock()
	for _, k := range keys {
		if v := s.vehicles[k]; v != nil && v.fromWar && s.war != nil {
			v.fromWar = false
			keys = append(slices.Clone(keys), s.warKey())
		}
	}
	return keys
}

// ---- a squad ----------------------------------------------------------------

func (s *Server) stepSquad(c *convoy, tick uint32) {
	w, j := s.war, c.job
	up, busy, lag := 0, false, 0.0
	for i, n := range c.crew {
		if !n.alive() {
			continue
		}
		up++
		if n.brain.TargetID != 0 {
			busy = true
			continue
		}
		slot := sim.Vec(n.brain.Post)
		if c.doing == drives {
			slot, _ = s.pose(j, j.At-float64(i/2)*squadSlot, float64(i%2*2-1))
			n.brain.Post = [3]float64(slot)
		}
		far := vecDist(n.ent.Pos, n.brain.Post)
		lag = max(lag, far)
		switch {
		case far > 40:
			n.ent.Pos = n.brain.Post // it was held up somewhere
		case far > .7:
			n.steer.Speed, n.steer.DeckOffset = w.Speed(j)*1.15, s.deckAt(slot)
			n.stepSteer(s, [3]float64(slot))
		default:
			n.ent.Vel = [3]float64{}
		}
	}
	running := slices.Contains(w.Jobs, j)
	switch {
	case up == 0:
		if running {
			w.Lose(j)
		}
		delete(w.convoys, j.ID)
	case c.doing == drives && !busy && lag < 12:
		if w.left(j) > 1.5 {
			w.Move(j, w.Speed(j)*sim.DT)
			if !slices.Contains(w.Jobs, j) {
				c.doing, c.since = done, tick
			}
			break
		}
		c.doing, c.since = takes, tick
		at, r := w.capturePoint(j.To())
		up := terrain.Normalize(at)
		east := terrain.Normalize(terrain.Cross(sim.Vec{0, 1, 0}, up))
		north := terrain.Cross(up, east)
		for i, n := range c.crew {
			a := 2 * math.Pi * float64(i) / float64(len(c.crew))
			p := terrain.Normalize(at.Add(east.Scale(math.Cos(a) * r * .5)).Add(north.Scale(math.Sin(a) * r * .5)))
			n.brain.Post = [3]float64(p.Scale(s.terrain.SampleRadius(p) + s.deckAt(at)))
		}
	case c.doing == takes && running && (w.Places[j.To()].Owner == j.Faction || !w.CanTake(j.To(), j.Faction) || tick-c.since > 300*sim.TickHz):
		w.End(j)
		c.doing, c.since = done, tick
	}
}
