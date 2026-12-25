// Phase 5 — the ship entity: state, deterministic pad spawn, ownership key.
//
// A ship is a place, not a mount, exactly like the rover — a world entity
// stepped by the per-kind registry, whether or not anyone is aboard. The
// flight model itself is flight.go.

package sim

import (
	"math"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

// PadDist is pad_dist (GDD "Phase 5"): the first berth sits this far from
// spawn along the spawn bearing rotated −90° about up — perpendicular to
// the rover's parking bearing, so the two never share ground, and north of the
// port wall and the cart lane (docs/HAVEN.md "Landing field").
const PadDist = 35.0

// Berths is how many the row has, 10 m apart: a fifth would stand in the gate.
const Berths = 4

// padMinSep is the pad scan's occupancy radius: a slot within this of an
// existing ship is skipped, so a second buyer's ship takes the next
// walkable slot (GDD "Ownership").
const padMinSep = 6.0

// ShipState is the ship's kind-specific state in Ent.Data.
type ShipState struct {
	SeatBank

	// Omega is the carried ship-frame angular velocity (about local
	// +X pitch, +Y yaw, +Z roll) — carried, not on the wire, exactly as
	// the GDD flight step specifies; the predicting client carries its own.
	Omega Vec

	// Grounded and Space are carried regime state, mirrored into the
	// flags byte (0x01, 0x10) so the client renders what it predicts.
	Grounded bool
	Space    bool

	// Held stops the ship where it is while its crossing to another host is
	// decided (docs/SERVER-MESH.md). Never on a single host.
	Held bool

	// Rail is a ship that somebody else moves along a path, the scheduled shuttle
	// (docs/SHUTTLE.md): it has no flight model.
	Rail bool

	// This tick's sanitised pilot input, written by the gateway before
	// World.Step and zero whenever seat 1 is empty — the unpiloted ship
	// coasts and stops on the same step, no special case.
	Thrust, Lift, Roll, YawRate, PitchRate float64
	Boost, Cruise                          bool

	// Power is whether the engines run: only with a pilot who has not switched
	// them off. They hold the ship up; without them it falls.
	Power bool

	// Charge is the ticks the cruise drive has charged, Cruising whether it
	// runs (GDD "Cruise drive"). Never both. The charge is not on the wire.
	Charge   int
	Cruising bool

	// EffMult is the pilot's Piloting efficacy (Phase 11), 0 = 1.0 identity.
	// Scales thrust response (handling); both sims apply it the same.
	EffMult float64
}

// NewShipState builds a parked ship's state.
func NewShipState(def *defs.Vehicle) *ShipState {
	return &ShipState{SeatBank: SeatBank{Def: def}, Grounded: true}
}

func (s *ShipState) Bank() *SeatBank { return &s.SeatBank }

// SpawnShip places a ship on the pad (GDD "Phase 5" rule table):
// pad_dist from spawn along the spawn bearing rotated −90° about up,
// walkable-retry k at +10 m steps (Berths of them) — the rover's scan on a different
// bearing — skipping any slot within padMinSep of a position in occupied.
func SpawnShip(t *terrain.Field, occupied []Vec) (pos Vec, quat Quat) {
	up0 := terrain.Normalize(terrain.SpawnDir)
	bearing := rotateAboutAxis(SpawnState(t).Facing, up0, -math.Pi/2)
	return padScan(t, up0, bearing, PadDist, 10, Berths, occupied)
}

// ShipID is the scout ship nobody made in particular: what a station lends.
const ShipID = "ship.v1"

var _ = protocol.EntityTypeShip // the kind flight.go registers against
