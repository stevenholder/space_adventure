// Generic type-tagged entity store. Phase 1 modelled the world as a map of
// player bodies; this adds a container that can also hold NPCs, targets,
// loot and projectiles, each stepped by a per-Kind function. It moves
// nothing from the existing player path — Player bodies keep stepping
// exactly as sim.go already does.
//
// Iteration MUST follow `order`, never range over the Ents map directly: Go
// randomises map iteration order every run, so a sim that visits entities
// in a different order each boot is not reproducible. That breaks the
// Go/TS conformance diff, the circumnavigation replay, and any bug report
// that starts "it only happens sometimes".
package sim

import (
	"slices"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

// EntityKind mirrors protocol.EntityType* values (protocol.EntityTypePlayer,
// EntityTypeNPC, EntityTypeTarget, ...).
type EntityKind uint16

// Ent is one entity in the world: a player body, NPC, target, loot pickup
// or projectile, distinguished by Kind. Data carries kind-specific state
// (e.g. the player's sim.State, a target's respawn timer) and is opaque to
// the store itself.
type Ent struct {
	ID     uint32
	Kind   EntityKind
	Pos    [3]float64
	Vel    [3]float64
	Quat   [4]float64
	Health int
	Flags  uint8
	PitchQ int8
	Def    string // defs id: npc / item / entity-def key
	Data   any    // kind-specific state

	Asleep bool // nobody is near enough to see it: it neither thinks nor moves (server, sight.go)
	// In and Seat: an NPC that rides, as a seated player does; 0 on foot.
	In    uint32
	Seat  uint16
	Shown bool // every player is told of it, wherever they are
}

// StepCtx is passed to every per-Kind step function. It is intentionally
// minimal for now — the per-kind behaviours (NPC AI, target respawn, ...)
// land in later briefs and will grow this struct as they need inputs.
type StepCtx struct {
	// Events, if non-nil, collects world events (e.g. a target's death)
	// emitted by step functions during this Step call. Nil is valid — a
	// caller that doesn't care about events (most tests) simply omits it,
	// and step functions must treat a nil Events as "don't record".
	Events *[]protocol.Event

	// World, Terrain, Colliders and DefOf are the sibling-entity/terrain
	// context a step function needs but cannot reach through its own Ent
	// alone (e.g. a projectile's swept collision against other entities'
	// capsules, or stopping on the ground/a wall). This is the "grow this
	// struct as they need inputs" the doc above anticipates. All four are
	// nil-safe: a step function that doesn't need them (most kinds) simply
	// ignores them, and a caller/test that doesn't set them gets a world
	// with nothing to collide against rather than a panic.
	World     *World
	Terrain   *terrain.Field
	Colliders []protocol.Collider
	DefOf     func(*Ent) defs.EntityDef
	// Along, when set, is what a shot from a to b could hit, instead of Colliders.
	Along func(a, b Vec) []protocol.Collider
	// CollidersFor, when set, is everything solid an entity can hit -- the
	// static colliders plus the moving bodies and vehicles other than id
	// itself, as far as one at pos can touch them this tick. Vehicles push
	// their hulls out of it (ResolveHull). Nil: none.
	CollidersFor func(id uint32, pos Vec) []protocol.Collider
	// Zones is where no ship cruises. Nil: nowhere can one.
	Zones []CruiseZone
	// Bodies are the live, on-foot players a projectile can strike (they
	// are not World ents); HitBody applies such a hit (the server's
	// damagePlayer). Nil: projectiles pass through where players would be.
	Bodies []Body
	// Phase 30: the strike (damage, type, pen) and the zone it landed in;
	// the server's armor applies there.
	HitBody func(id, attacker uint32, s Strike, z Zone)
	// Protect is a world ent's armor (Phase 30, an NPC's worn or natural);
	// nil, or a nil result, is none.
	Protect func(id uint32) *Protection
	// Spares is whether a round of owner's flies past victim. Nil: none does.
	Spares func(owner uint32, victim *Ent) bool
	// Burst sets off a thrown charge (ProjectileState.Burst, the item id)
	// at a point; the server owns the area damage. Nil: it fizzles.
	Burst func(at Vec, owner uint32, item string)
	// Rests is whether World.Step can leave an entity as it is this tick, a
	// parked vehicle. Nil: none.
	Rests func(e *Ent) bool
}

// StepFunc steps a single entity forward by dt.
type StepFunc func(e *Ent, dt float64, ctx StepCtx)

// stepRegistry maps EntityKind to its step function. Unregistered kinds
// fall back to a no-op (see stepDefault) — this brief adds the container
// only, no NPC/target behaviour.
var stepRegistry = map[EntityKind]StepFunc{}

// RegisterStep installs the step function for a Kind. Later briefs call
// this from init() (or explicit setup) to wire in NPC/target/projectile
// behaviour without touching World itself.
func RegisterStep(kind EntityKind, fn StepFunc) {
	stepRegistry[kind] = fn
}

// stepDefault is the no-op used for any Kind with no registered StepFunc.
func stepDefault(e *Ent, dt float64, ctx StepCtx) {}

// World holds all entities in the simulation, keyed by ID, with a parallel
// `order` slice that fixes the iteration order.
type World struct {
	Ents  map[uint32]*Ent
	order []uint32
	list  []*Ent // the same, in that order: a round looks at all of them
	turn  uint64
}

// Turn is another number whenever something was added or removed.
func (w *World) Turn() uint64 { return w.turn }

// NewWorld returns an empty World ready for Add/Remove/Step.
func NewWorld() *World {
	return &World{Ents: make(map[uint32]*Ent)}
}

// Add inserts e into the world. If e.ID already exists, its entry is
// replaced in place and `order` is left unchanged (no duplicate entry).
// Otherwise e.ID is appended to `order`, so Add of a fresh id is always an
// insertion at the end — the deterministic, reproducible order this store
// exists to guarantee.
func (w *World) Add(e *Ent) {
	w.turn++
	if _, exists := w.Ents[e.ID]; !exists {
		w.order = append(w.order, e.ID)
		w.list = append(w.list, e)
	} else {
		w.list[slices.Index(w.order, e.ID)] = e
	}
	w.Ents[e.ID] = e
}

// Remove deletes id from the world, keeping `order` consistent: id is
// dropped from `order` and no stale id is left behind. Removing an id not
// present is a no-op.
func (w *World) Remove(id uint32) {
	if _, exists := w.Ents[id]; !exists {
		return
	}
	w.turn++
	delete(w.Ents, id)
	for i, oid := range w.order {
		if oid == id {
			w.order = append(w.order[:i], w.order[i+1:]...)
			w.list = slices.Delete(w.list, i, i+1)
			break
		}
	}
}

// Step advances every entity by dt, dispatching to the step function
// registered for its Kind (or the no-op default). Entities are visited in
// `order`, never via a map range, so the same World steps identically on
// every run.
func (w *World) Step(dt float64, ctx StepCtx) {
	for _, id := range w.order {
		e, ok := w.Ents[id]
		if !ok || ctx.Rests != nil && ctx.Rests(e) {
			continue
		}
		fn, ok := stepRegistry[e.Kind]
		if !ok {
			fn = stepDefault
		}
		fn(e, dt, ctx)
	}
}

// Order returns the deterministic iteration order of the world's entity ids.
//
// Exported so callers that keep their own parallel cache (the server's
// snapshot list) can rebuild it in the same order the sim steps in. Returns
// the live slice: callers must not mutate it.
func (w *World) Order() []uint32 { return w.order }
