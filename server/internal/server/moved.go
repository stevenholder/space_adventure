package server

import (
	"math"

	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// A planet that was made anew and larger (the Contested Frontier, docs/FRONTIER.md
// "What stood on the small planet") has what was saved on the old one deep in its
// ground. Nothing of that is lost: a vehicle is in the hangar, a building stands on
// the ground above.

// sunkBy is how deep, in metres, nothing gets that was ever put or driven there.
const sunkBy = 100

// sunk is whether pos, of something saved here, is inside a planet.
func (s *Server) sunk(pos sim.Vec) bool {
	if s.inSpace() {
		for i := range s.reg.System {
			if p := &s.reg.System[i]; !p.Space() && s.mesh != nil && pos.Sub(shift(p, s.mesh.here)).Len() < p.Radius-sunkBy {
				return true
			}
		}
		return false
	}
	return s.Place() == "conflict" && pos.Len() > 1 && pos.Len() < s.terrain.SampleRadius(terrain.Normalize(pos))-sunkBy
}

// unbury puts v, just read, into the hangar if it is sunk.
func (s *Server) unbury(v *vehicle) (moved bool) {
	if v.State == store.VehicleTowed || !s.sunk(v.Pos) {
		return false
	}
	v.State, v.Port = store.VehicleTowed, ""
	return true
}

// above is the nearest dry and free ground to the one over pos.
func (s *Server) above(pos sim.Vec) sim.Vec {
	east, _, north := terrain.Tangent(pos)
	stand := func(p sim.Vec) sim.Vec {
		dir := terrain.Normalize(p)
		return dir.Scale(s.terrain.SampleRadius(dir))
	}
	up := terrain.Normalize(pos).Scale(s.terrain.SampleRadius(terrain.Normalize(pos)))
	// Rings that grow: near the place on land, and as far as the shore out at sea.
	for far := 0.0; far < up.Len(); far = max(far+12, far*1.15) {
		for k := range 16 {
			a := float64(k) * math.Pi / 8
			at := stand(up.Add(east.Scale(far * math.Cos(a))).Add(north.Scale(far * math.Sin(a))))
			if s.terrain.WaterDepth(terrain.Normalize(at)) > 0 {
				continue
			}
			if spot, free := s.findSpawn(0, sim.State{Pos: at, Facing: north, Grounded: true}); free {
				return spot.Pos
			}
		}
	}
	return stand(pos)
}
