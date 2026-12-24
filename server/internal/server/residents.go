package server

import (
	"math"
	"space-adventure/server/internal/ai"
	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// Routes and occupations are authoritative. Tools and parcels are cosmetic,
// with no inventory, crafting, trade or combat transactions.
type resident struct {
	ent                             *sim.Ent
	steer                           ai.Steerer
	stops                           [][3]float64
	next, direction, pause, stalled int
	jobs                            map[int]defs.ResidentJob
	job                             defs.ResidentJob
	carrying                        bool
}

func newResident(e *sim.Ent, route [][3]float64, jobs map[int]defs.ResidentJob) resident {
	return resident{ent: e, stops: append(route, e.Pos), jobs: jobs, direction: 1,
		steer: ai.Steerer{Facing: forwardOf(e.Quat), Speed: 1.12 + .09*float64(e.ID%5), TurnRate: math.Pi * 1.5}}
}

func (r *resident) show(state uint8) {
	r.ent.Flags = r.ent.Flags&^protocol.ResidentMask | state
}

func (r *resident) arrive() {
	r.job = r.jobs[r.next]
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
	case "forge", "service":
		r.pause = ticksOf(9)
		r.show(protocol.ResidentActive)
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
		if r.pause > 0 {
			if r.job.Action != "" {
				r.faceStop()
			}
			r.pause--
			e.Vel = [3]float64{}
			if r.pause == 0 {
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
		goal := r.stops[r.next]
		before := vecDist(e.Pos, goal)
		r.steer.Pos = e.Pos
		ai.Step(&r.steer, goal, sim.DT, s.terrain, s.collidersNear(e.ID, sim.Vec(e.Pos)))
		e.Pos, e.Vel = r.steer.Pos, r.steer.Vel
		e.Quat = quatFromForward(r.steer.Facing, e.Pos)
		after := vecDist(e.Pos, goal)
		if before-after < .005 {
			r.stalled++
		} else {
			r.stalled = 0
		}
		if after < .09 {
			r.arrive()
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
		if a.job.Action != "meet" || a.ent.Flags&protocol.ResidentMask != 0 {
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
