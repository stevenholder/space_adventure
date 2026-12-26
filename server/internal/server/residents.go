package server

import (
	"math"
	"space-adventure/server/internal/ai"
	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
	"space-adventure/server/internal/war"
)

// yardWakeIn is how near somebody must be for a launch yard's people to go about, m. The city, where most are, is farther.
const yardWakeIn = 160.0

// Routes and occupations are authoritative. Tools and parcels are cosmetic,
// with no inventory, crafting, trade or combat transactions.
type resident struct {
	deckRadius                      float64 // absolute radius of a level boardwalk over uneven terrain
	floor                           sim.Vec // of the plane of a yard, else zero (defs.Placement.Floor)
	ent                             *sim.Ent
	steer                           ai.Steerer
	stops                           [][3]float64
	next, direction, pause, stalled int
	jobs                            map[int]defs.ResidentJob
	job                             defs.ResidentJob
	carrying, waits                 bool
	place                           string // in the supply war
}

func newResident(e *sim.Ent, route [][3]float64, jobs map[int]defs.ResidentJob) resident {
	return resident{ent: e, stops: append(route, e.Pos), jobs: jobs, direction: 1,
		steer: ai.Steerer{Facing: forwardOf(e.Quat), Speed: 1.12 + .09*float64(e.ID%5), TurnRate: math.Pi * 1.5}}
}

func (r *resident) show(state uint8) {
	r.ent.Flags = r.ent.Flags&^protocol.ResidentMask | state
}

// Breakwater's hoist and crew share the snapshot clock (BreakwaterHoist.cs).
// Each shift includes the walk back to the starting mark. The mechanic
// stays off the apron until set-down and leaves before the return lift.
func (r *resident) craneShift(tick uint32) (depart, finish, phase int, ok bool) {
	switch r.jobs[0].Action {
	case "operate":
		// Two transfers per ten-minute cycle. Be at the controls for
		// pickup, parking, reattachment and return to the water.
		return ticksOf(276), ticksOf(42), int(tick % uint32(ticksOf(300))), true
	case "repair":
		// Visit the hull four times while the empty bridle is parked.
		if tick%uint32(ticksOf(600)) >= uint32(ticksOf(240)) {
			return 0, 0, 0, true
		}
		return ticksOf(41), ticksOf(56), int(tick % uint32(ticksOf(60))), true
	default:
		return
	}
}

// canDo is whether what a job takes is there (defs.ResidentJob.When). Nothing of it is used up: what
// people carry about is only to look at. Under s.mu.
func (s *Server) canDo(r *resident) bool {
	if r.job.When == "lift" {
		return s.liftStands()
	}
	if r.job.When == "" || s.war == nil {
		return true
	}
	p := s.war.Find(r.place)
	if p < 0 {
		return true
	}
	switch r.job.When {
	case "raw":
		return s.war.Places[p].Stock[war.Raw] >= 1
	case "supply":
		return s.war.Places[p].Stock[war.Supply] >= 1
	}
	return s.war.Works(p)
}

func (s *Server) arrive(r *resident) {
	r.job = r.jobs[r.next]
	s.perform(r)
}

// perform does the job they stand at, or waits there for what it takes.
func (s *Server) perform(r *resident) {
	if r.waits = !s.canDo(r); r.waits {
		r.pause = ticksOf(3)
		return
	}
	r.do(s.tickNo)
}

func (r *resident) do(tick uint32) {
	r.pause = ticksOf(.5 + .23*float64((int(r.ent.ID)+r.next)%6))
	switch r.job.Action {
	case "load":
		if !r.carrying {
			r.pause = ticksOf(2.3)
			r.show(protocol.ResidentActive)
		}
	case "deliver":
		if r.carrying {
			r.pause = ticksOf(2.3)
			r.show(protocol.ResidentExchange)
		}
	case "shop":
		r.pause = ticksOf(6)
		r.show(protocol.ResidentActive)
	case "operate", "repair":
		_, end, phase, _ := r.craneShift(tick)
		r.pause = end - phase
		if r.pause < 0 {
			r.pause += ticksOf(300)
		}
		if r.pause > 0 {
			r.show(protocol.ResidentActive)
		}
	case "forge", "service", "signal":
		r.pause = ticksOf(9)
		r.show(protocol.ResidentActive)
	case "watch": // stands and looks, without a gesture
		r.pause = ticksOf(7)
	case "meet":
		r.pause = ticksOf(26) // finite wait if the other partner is blocked
	default:
		if r.ent.Def == "npc.haven.trader" && r.next == len(r.stops)-1 {
			r.carrying = false
			r.show(0)
		}
	}
}

// Turn on the spot, around the local gravity axis, even on a 180-degree turn.
func (r *resident) faceStop() {
	p := terrain.Vec(r.ent.Pos)
	up := terrain.Normalize(p)
	project := func(v terrain.Vec) terrain.Vec { return terrain.Normalize(v.Sub(up.Scale(v.Dot(up)))) }
	f := project(r.steer.Facing)
	right := terrain.Cross(up, f)
	goal := project(terrain.Vec(r.job.Face).Sub(p))
	turn := math.Atan2(goal.Dot(right), goal.Dot(f))
	limit := r.steer.TurnRate * sim.DT
	sn, cs := math.Sincos(math.Max(-limit, math.Min(turn, limit)))
	r.steer.Facing = f.Scale(cs).Add(right.Scale(sn))
	r.ent.Quat = quatFromForward(r.steer.Facing, r.ent.Pos)
}

func (s *Server) stepResidents() {
	for i := range s.residents {
		r := &s.residents[i]
		e := r.ent
		// Boardwalk and yard jobs are cosmetic. Use the Frontier wake range without
		// suspending timed Port work, service interactions or persistent freight.
		if (r.deckRadius > 0 || r.floor != sim.Vec{}) && (s.tickNo == 1 || s.tickNo%sightEvery == 0) {
			e.Asleep = true
			reach := wakeIn
			if r.deckRadius == 0 {
				reach = yardWakeIn
			}
			for _, c := range s.list {
				if distSq(e.Pos, c.entity.State.Pos) < reach*reach {
					e.Asleep = false
					break
				}
			}
			if e.Asleep {
				e.Vel = [3]float64{}
			}
		}
		if e.Asleep {
			continue
		}
		if r.pause > 0 {
			if r.job.Action != "" {
				r.faceStop()
			}
			r.pause--
			e.Vel = [3]float64{}
			if r.pause == 0 && r.waits {
				s.perform(r)
			} else if r.pause == 0 {
				switch r.job.Action {
				case "load", "shop":
					r.carrying = true
				case "deliver":
					r.carrying = false
				}
				r.job = defs.ResidentJob{}
				if r.carrying {
					r.show(protocol.ResidentCarrying)
				} else {
					r.show(0)
				}
			}
			continue
		}
		if depart, end, phase, scheduled := r.craneShift(s.tickNo); scheduled && r.next == 0 {
			onShift := phase >= depart && phase < end
			if depart > end {
				onShift = phase >= depart || phase < end
			}
			if !onShift {
				e.Vel = [3]float64{}
				continue
			}
		}
		goal := r.stops[r.next]
		before := vecDist(e.Pos, goal)
		r.steer.Pos = e.Pos
		if r.deckRadius > 0 {
			r.steer.DeckOffset = r.deckRadius - s.terrain.SampleRadius(terrain.Normalize(e.Pos))
		}
		if r.floor != (sim.Vec{}) {
			up := terrain.Normalize(e.Pos)
			r.steer.DeckOffset = r.floor.Dot(r.floor)/up.Dot(r.floor) - s.terrain.SampleRadius(up)
		}
		s.walk(&r.steer, e.ID, goal)
		e.Pos, e.Vel = r.steer.Pos, r.steer.Vel
		e.Quat = quatFromForward(r.steer.Facing, e.Pos)
		after := vecDist(e.Pos, goal)
		if before-after < .005 {
			r.stalled++
		} else {
			r.stalled = 0
		}
		if after < .09 {
			s.arrive(r)
		} else if r.stalled >= ticksOf(2) {
			r.direction = -r.direction
			r.pause = ticksOf(.6)
		} else {
			continue
		}
		r.stalled = 0
		r.next = (r.next + r.direction + len(r.stops)) % len(r.stops)
	}
	// Start both gestures on the same snapshot only after both walkers
	// arrive. A passer-by cannot accidentally trigger a conversation.
	for i := range s.residents {
		a := &s.residents[i]
		if a.job.Action != "meet" || a.ent.Asleep || a.ent.Flags&protocol.ResidentMask != 0 {
			continue
		}
		for j := i + 1; j < len(s.residents); j++ {
			b := &s.residents[j]
			if b.job.Action != "meet" || b.ent.Flags&protocol.ResidentMask != 0 || vecDist(a.ent.Pos, b.ent.Pos) > 2 {
				continue
			}
			a.job.Face, b.job.Face = b.ent.Pos, a.ent.Pos
			a.pause, b.pause = ticksOf(6), ticksOf(6)
			a.show(protocol.ResidentExchange)
			b.show(protocol.ResidentExchange)
			break
		}
	}
}
