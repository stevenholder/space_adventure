// Phase 4 — the rover entity: state, deterministic spawn, seat occupancy.
//
// A vehicle is a place, not a mount (GDD "Vehicles and crew"): it exists in
// the world whether or not anyone is aboard, and it is stepped by the same
// per-kind registry as every other world entity. The drive model itself is
// drive.go; this file is the entity's state and its birth.

package sim

import (
	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

// SeatBank is the seat occupancy every crewed vehicle shares. Seats[i] is
// the entity id in seat i, 0 = empty; index 0 is unused so the index IS
// the wire seat number. Def is the vehicle's row: how many of the slots it
// has, where they are, its hull.
type SeatBank struct {
	Seats [defs.MaxSeats + 1]uint32
	Def   *defs.Vehicle
	// ID is the vehicle's own, for as long as it exists (docs/VEHICLES.md);
	// the entity's changes. Name is its owner's, for the spawn row, "" for
	// nobody's.
	// Public is "" for one that can become somebody's, else which kind it is.
	ID     string
	Name   string
	Public string
}

// What the spawn row of a vehicle says that is nobody's and stays so.
const (
	PublicShared = "shared" // with a hold for everybody
	PublicLoaner = "loaner" // without one
	PublicFerry  = "ferry"  // the scheduled shuttle: nobody flies it but its crew
)

// Crew is how many seats there are.
func (b *SeatBank) Crew() int {
	if b.Def == nil {
		return 0
	}
	return len(b.Def.Seats)
}

// hull is what the vehicle is pushed out of solid things by.
func (b *SeatBank) hull() []defs.HullSphere {
	if b.Def == nil {
		return nil
	}
	return b.Def.Hull.Spheres
}

// Empty is whether nobody is aboard.
func (b *SeatBank) Empty() bool { return b.Seats == [len(b.Seats)]uint32{} }

// SeatOf returns the seat the entity occupies, 0 if not aboard.
func (b *SeatBank) SeatOf(id uint32) uint16 {
	for i := 1; i <= b.Crew(); i++ {
		if b.Seats[i] == id {
			return uint16(i)
		}
	}
	return 0
}

// ValidSeat reports whether the seat number exists on this vehicle.
func (b *SeatBank) ValidSeat(seat uint16) bool {
	return seat >= 1 && int(seat) <= b.Crew()
}

// ForCrew is whether the seat is one of an NPC crew's.
func (b *SeatBank) ForCrew(seat uint16) bool { return b.Def != nil && int(seat) <= b.Def.Crew }

// Seater is any Ent.Data that carries seats — the gateway's board/
// disembark/composition code works against this, not a concrete kind.
type Seater interface{ Bank() *SeatBank }

// VehicleDef is e's row in vehicles.json, nil when e is not a vehicle.
func VehicleDef(e *Ent) *defs.Vehicle {
	if v, ok := e.Data.(Seater); ok {
		return v.Bank().Def
	}
	return nil
}

// VehicleState is the rover's kind-specific state in Ent.Data.
type VehicleState struct {
	SeatBank

	// Grounded is carried, not on the wire's f32 triplet (GDD: same rule as
	// the ship's ω/grounded), but mirrored into the flags bit.
	Grounded bool

	// Throttle and Steer are THIS tick's sanitised driver input, written by
	// the gateway before World.Step and zero whenever seat 1 is empty —
	// which makes driver disconnect coast-and-stop fall out for free: the
	// same step runs with zero input (GDD "Control handoff").
	Throttle, Steer float64

	// EffMult is the driver's Driving efficacy (Phase 11), written beside
	// the input each tick; 0 (no driver, or untrained) reads as 1.0. Both
	// sims apply it identically, keeping drive prediction conformant.
	EffMult float64
}

// NewVehicleState builds a ground vehicle's state, parked.
func NewVehicleState(def *defs.Vehicle) *VehicleState {
	return &VehicleState{SeatBank: SeatBank{Def: def}, Grounded: true}
}

func (v *VehicleState) Bank() *SeatBank { return &v.SeatBank }

func init() {
	RegisterStep(EntityKind(protocol.EntityTypeVehicle), StepRover)
}

// SpawnRover builds the parked rover deterministically (GDD "Ground drive
// model", "Deterministic spawn"): a candidate rover_spawn_dist from spawn
// along the spawn bearing, walkable-retry k at +10 m steps, quat basis
// +X = up × forward. Same field, same rover — bug reports stay
// reproducible, exactly like the fixed world seed.
func SpawnRover(t *terrain.Field) (pos Vec, quat Quat) {
	up0 := terrain.Normalize(terrain.SpawnDir)
	p0 := up0.Scale(t.SampleRadius(up0))
	bearing := SpawnState(t).Facing

	cand := up0
	for k := 0; k < 7; k++ {
		dist := RoverSpawnDist + 10*float64(k)
		cand = terrain.Normalize(p0.Add(bearing.Scale(dist)))
		if t.Walkable(cand) {
			break
		}
	}

	pos = cand.Scale(t.SampleRadius(cand))
	forward := tangential(bearing, cand)
	if forward.Len() < EpsDeg {
		forward = tangential(Vec{0, 0, 1}, cand)
	}
	forward = terrain.Normalize(forward)
	right := terrain.Cross(cand, forward) // +X = up × forward
	return pos, QuatFromBasis(right, cand, forward)
}

// SpawnOwnedRover parks an owned rover with no dock to stand at (Phase 24):
// the world rover's scan — rover_spawn_dist from spawn along the spawn
// bearing, +10 m steps — skipping any walkable slot within padMinSep of an
// occupied position (the world rover's own spot is one), as SpawnShip does
// on the pad.
func SpawnOwnedRover(t *terrain.Field, occupied []Vec) (pos Vec, quat Quat) {
	up0 := terrain.Normalize(terrain.SpawnDir)
	return padScan(t, up0, SpawnState(t).Facing, RoverSpawnDist, 10, 7, occupied)
}

// DockSpawnDist is how far in front of a dock's centre its vehicles park:
// clear of the 6 m pad (3 m half-width) by the rover's own half-length.
const DockSpawnDist = 5.5

// SpawnAtDock parks a vehicle at a dock (Phase 24): DockSpawnDist in front
// of dockPos along dockForward, walkable-retry at +2 m steps, skipping any
// slot within padMinSep of an occupied position; it faces away from the
// dock (along dockForward).
func SpawnAtDock(t *terrain.Field, dockPos, dockForward Vec, occupied []Vec) (pos Vec, quat Quat) {
	return padScan(t, dockPos, dockForward, DockSpawnDist, 2, 7, occupied)
}

// padScan is the shared parking scan: from the ground point under from,
// along bearing, candidates at dist0 + step·k (k < n); the first walkable
// one clear of occupied by padMinSep wins (the last one tried otherwise).
// The vehicle faces along bearing, quat basis +X = up × forward.
func padScan(t *terrain.Field, from, bearing Vec, dist0, step float64, n int, occupied []Vec) (pos Vec, quat Quat) {
	up0 := terrain.Normalize(from)
	p0 := up0.Scale(t.SampleRadius(up0))
	cand := up0
	for k := 0; k < n; k++ {
		cand = terrain.Normalize(p0.Add(bearing.Scale(dist0 + step*float64(k))))
		if !t.Walkable(cand) {
			continue
		}
		slot := cand.Scale(t.SampleRadius(cand))
		free := true
		for _, o := range occupied {
			if slot.Sub(o).Len() < padMinSep {
				free = false
				break
			}
		}
		if free {
			break
		}
	}
	pos = cand.Scale(t.SampleRadius(cand))
	forward := tangential(bearing, cand)
	if forward.Len() < EpsDeg {
		forward = tangential(Vec{0, 0, 1}, cand)
	}
	forward = terrain.Normalize(forward)
	right := terrain.Cross(cand, forward) // +X = up × forward
	return pos, QuatFromBasis(right, cand, forward)
}
