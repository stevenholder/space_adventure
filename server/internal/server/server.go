// Package server is the authoritative game server: a WebSocket gateway on
// /ws (PROTOCOL.md) feeding a fixed-tick (20 Hz) simulation. The world is an
// in-memory map of entities, one per connected player in M1; the tick loop
// steps every entity against the shared terrain field and fans out one full
// snapshot per tick, patching the per-client ack_seq into a shared body.
package server

import (
	"context"
	"encoding/binary"
	"fmt"
	"io/fs"
	"log"
	"maps"
	"math"
	"math/rand"
	"net/http"
	"slices"
	"sort"
	"sync"
	"sync/atomic"
	"time"

	"github.com/gorilla/websocket"
	"go.opentelemetry.io/otel/attribute"
	"go.opentelemetry.io/otel/trace"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/gate"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// Tunables (PROTOCOL "Semantics": heartbeat; GDD tick rate).
const (
	// silentTimeout is how long a connection may go without any inbound
	// message before the server drops it (PROTOCOL: "drops connections
	// silent for 10 s"). The client pings every 2 s when idle, so a live
	// client never trips it.
	silentTimeout = 10 * time.Second
	// writeTimeout bounds a single outbound write; a client that stops
	// draining its socket is dead.
	writeTimeout = 10 * time.Second
	// outQueue is the per-connection outbound buffer. Snapshots are full
	// state, so when the queue is full the newest snapshot is dropped
	// rather than blocking the tick loop.
	// 256, up from 32: send() now KILLS a client whose queue overflows
	// (client.go send — the poison-client wedge), so the buffer must absorb
	// any legitimate burst; 256 small frames is cheap insurance against
	// killing a healthy client whose writer is one syscall behind. The join
	// replay grows with the world and is a single entry (msg.replay).
	outQueue = 256
	// worldEntityIDBase is where zone-placed NPC/target entity ids start
	// (see New): far above where player ids, which start at 1 and increment
	// per join, will reach in one server run.
	worldEntityIDBase = 1 << 20
)

// Server owns the world. All methods are safe for concurrent use.
type Server struct {
	stations   []*defs.Station // simulated here, over this planet or out in space
	terrain    *terrain.Field
	seed       uint64
	tickHz     uint16
	terrainF   []byte // pre-encoded terrain frame, sent on every join
	defsF      []byte // pre-encoded defs frame, built once at startup
	collidersF []byte // pre-encoded colliders frame, built once at startup
	// Events raised outside world.Step (the NPC loot roll runs in stepNPCs,
	// before the step allocates its event list) queue here and join the
	// tick's stream. Without this, DropLoot's LootDropped event went to a
	// nil ctx.Events and no client ever saw one.
	pendingEvents []protocol.Event
	war           *warState     // nil: nobody fights over this place (war.go); guarded by mu
	lots          *freightState // nil: none, freight.go

	// Phase 10 bounty machine (bounty.go), guarded by mu.
	bounty         *bountyState
	bountyRepostAt time.Time
	bountyRotation int
	pad            sim.State
	propsF         []byte // pre-encoded props frame, built once at startup
	colliders      []protocol.Collider
	// Per-tick moving obstacles (tick) and the scratch list a body steps
	// against (collidersFor); owned by the tick, under s.mu.
	// solid is everything static a body or vehicle can hit: the shipped
	// colliders plus rocks and props, which clients rebuild themselves.
	solid        []protocol.Collider
	dynColliders []protocol.Collider
	dynOwners    []uint32
	collScratch  []protocol.Collider
	shotScratch  []protocol.Collider // inTheWay
	pack         *pack               // the world file, nil for a place without one (pack.go)
	solidIndex   *sim.Solids         // solid by place
	shotIndex    *sim.Solids         // what stops a shot, by place
	dynBalls     []ball              // around each of dynColliders
	moving       []ball              // the vehicles that moved in the last tick (rest.go)
	zones        []sim.CruiseZone    // where no ship cruises; nil but in open space
	bodies       []sim.Body          // players NPC projectiles can strike this tick (tick)
	fresh        []*sim.Ent          // projectiles fired since the last syncWorldEnts

	reg   *defs.Registry
	world *sim.World // static NPC/target entities, composed from zones
	// worldEnts is a stable-order cache over world.Ents, never mutated after
	// New. It is server-internal only: NPC/target entities are not yet
	// broadcast as spawn/snapshot rows (a client can't render or interact
	// with them until a later task wires that up — see the report), but
	// they must still exist here so MsgFire has something for
	// sim.ResolveShot to hit.
	worldEnts []*sim.Ent
	worldTurn uint64 // of world when worldEnts was made (syncWorldEnts)
	// npcAI is the per-tick AI runner state for the combat NPCs, parallel to
	// the subset of worldEnts that are combat NPCs. Shop NPCs have no entry.
	npcAI     []*npcAI
	residents []resident
	// npcProt caches each archetype's armor (gear.go protectEnt). Under mu.
	npcProt map[string]*sim.Protection
	// vehicles is every vehicle of this place by its id, in the world or not
	// (vehicles.go); vehiclesDue the ones to write after this tick, vehicleNews
	// the characters whose list of them changed. Under mu.
	vehicles    map[string]*vehicle
	vehiclesDue []string
	vehicleNews map[string]bool
	loanerSeen  map[*defs.Station]time.Time // when a loaner last stood there
	ports       []*port                     // where vehicles are stored (hangar.go)
	ferries     ferries                     // the scheduled shuttles (ferry.go)
	// builders is the public id of whoever owns a building, by the token it is
	// under: a machine opens holds for its owner. Under mu.
	builders map[string]string
	// worldID is the next id for a runtime-spawned world entity (projectiles,
	// loot). It continues the zone-placed range so the two never collide.
	worldID uint32
	history *sim.History
	rng     *rand.Rand // ResolveShot's shared RNG; guarded by mu (fire() and tick() both hold it)
	// pendingDeaths are deaths whose bag drop waits for the identity
	// (softdeath.go); guarded by mu, drained by tick() after it unlocks.
	pendingDeaths []death
	// banks is every character's bank by "bank:"+owner (softdeath.go,
	// Phase 31). Under mu.
	banks map[string]*bankBox
	// pendingRefunds are craft units cancelled inside the tick (a hit, a
	// death, a step) whose inputs go back to the bag after it unlocks;
	// craftGen numbers craft channels (craft.go). Both guarded by mu.
	pendingRefunds []refund
	// vendorDaily (Phase 33) is what each character bought today of the
	// stock rows with a daily cap: owner key -> day.
	vendorDaily map[string]*vendorDay
	craftGen    uint64
	// pendingKills are thrown-charge kills (burstLocked, inside the tick)
	// whose mission/bounty credit waits for s.mu to drop, like spills.
	pendingKills []kill

	// store is the persistence backend. It is nil until something wires a
	// *store.Store into New (out of scope here: New's signature is shared
	// with cmd/server/main.go, which does not construct one yet) — every
	// session is therefore ephemeral for now, per PROTOCOL "Identity token"
	// ("An empty or malformed token is treated as absent").
	store *store.Store
	// guests seats tokens that own no account character (SetGuests).
	guests bool
	// kicked holds tokens Kick removed, for a minute: a join that read its
	// row before the delete but publishes after Kick is refused at publish.
	// Guarded by mu.
	kicked map[string]time.Time
	// structWriteMu serialises structure store writes (structures.go
	// persistStructure); never held with s.mu across a store call.
	structWriteMu sync.Mutex
	// space: this is the open space round the planets (NewSpace), not a planet.
	space bool
	// sided: factions fight here, on a planet with a world file (factions.go).
	sided bool
	// mesh is this process as one host of several (mesh.go); nil without
	// SA_MESH=1.
	mesh *meshState
	// seated is every session that may still write its character's row: from
	// the join's row read to the end of the final save, so longer than
	// clients, and two for one token when connections overlap. Guarded by mu.
	seated map[*client]struct{}
	// sessionMu keeps settlePickUp (machines.go) out of a join between
	// reading its row and entering seated, which holds it shared. Lock order:
	// sessionMu, identity.saveMu, identity.mu, structWriteMu, mu.
	sessionMu sync.RWMutex
	// settling is what picked-up machines still owed (token -> skill -> XP),
	// by structure key, until settlePickUp has paid it. The machine's row
	// holds the same debt from before the entry exists. Guarded by mu.
	settling map[string]map[string]map[string]int64
	// xpTaken, set by tests only, runs in the XP sweep between taking a
	// client's awards and adding them to the sheet.
	xpTaken func(*client)

	upgrader websocket.Upgrader
	gate     *gate.Gate

	mu      sync.Mutex
	nextID  uint32
	clients map[uint32]*client
	// Owned character seats include pending, public and private connections.
	seats          map[string]*client
	stationTimeout time.Duration // test override, zero uses trainingIdle
	idleWarning    time.Duration // test override, zero uses idleWarning
	stationSkip    atomic.Int64  // tests only: ns the station clock runs ahead
	streamStay     time.Duration // test override, zero uses the constant
	closing        bool
	// leaving counts leaves whose final save is in flight; CloseAll waits
	// for them, so a disconnect racing a SIGTERM is not saved into a
	// closed database (found by t48 on Postgres, 2026-12-19).
	leaving  sync.WaitGroup
	tickNo   uint32
	list     []*client // tick-scoped, reused
	snaps    snapshots // what this tick tells everybody (snapshot.go)
	snapPool sync.Pool // []byte fan-out buffers
}

// New builds a Server over the generated terrain field. It loads the content
// registry, flattens every zone into t (GDD "Static colliders" -> "The site
// is flattened, not assumed flat"), and composes each zone's colliders and
// entity placements to world space — all before t is encoded for the wire,
// so the terrain payload a client receives already agrees with the
// colliders and target/NPC positions it also receives.
// SetStore attaches the persistence backend.
//
// Kept separate from New so cmd/server owns the DSN and the migration, and so
// a nil store stays a supported mode rather than a special case: without it
// every session is ephemeral, which is exactly what an empty token already
// means (docs/PROTOCOL.md, "Identity token"). Call before serving.
//
// Phase 23: it also loads every placed structure into the world; a store
// that cannot list them fails the boot rather than serving a world that
// is missing them (and would overwrite their rows on the next change).
func (s *Server) SetStore(st *store.Store) error {
	s.store = st
	if st == nil {
		return nil
	}
	// Phase 29: instance uids come from the store's sequence from here on;
	// the first block is read now, so a broken sequence fails the boot.
	uids := &uidBlocks{st: st}
	start, err := uids.reserve()
	if err != nil {
		return err
	}
	uids.next, uids.end = start, start+store.UIDBlock
	s.reg.NewUID = uids.take
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	if err := s.loadStructures(ctx); err != nil {
		return fmt.Errorf("loading structures: %w", err)
	}
	if err := s.loadVehicles(ctx); err != nil {
		return fmt.Errorf("loading vehicles: %w", err)
	}
	return nil
}

// SetGuests lets a server WITH a store seat any token, as before Phase 16
// (SA_GUESTS=1: the kind fleet joins with made-up tokens). A storeless
// server always does — there is nothing to log into. Call before serving.
func (s *Server) SetGuests(on bool) { s.guests = on }

// SetStart overrides what a new character starts with (SA_START, Phase 22:
// prod starts from nothing, a dev fleet's harness buys). Call before
// serving: the registry is read without a lock.
func (s *Server) SetStart(spec string) error { return defs.ApplyStartOverride(s.reg, spec) }

// SetCarryBase overrides the base carry capacity (SA_CARRY_KG). Call before
// serving, like SetStart.
func (s *Server) SetCarryBase(kg float64) { s.reg.CarryBase = kg }

// SetTimeScale runs every channel, machine job and node respawn at f times
// its length (SA_TIME_SCALE, Phase 33: a harness's bootstrap in minutes).
// Never in prod. Call before serving; the placed nodes take it now.
func (s *Server) SetTimeScale(f float64) {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.reg.TimeScale = f
	if err := s.reg.RebuildPayload(); err == nil { // defs constants.time_scale: the client's countdowns
		s.defsF = protocol.EncodeDefs(protocol.Defs{Data: s.reg.Payload})
	}
	for _, e := range s.world.Ents {
		if ns, ok := e.Data.(*sim.NodeState); ok {
			ns.RespawnTotal = int(s.reg.Nodes[e.Def].Respawn * timeScale(s.reg) * sim.TickHz)
		}
	}
}

// Guests reports whether join seats tokens that own no character.
func (s *Server) Guests() bool { return s.guests || s.store == nil }

// NewHaven provides an isolated multiplayer starter world. The planet
// definition owns the seed so the same database always gets the same terrain.
func NewHaven() (*Server, error) {
	reg, err := defs.Load()
	if err != nil {
		return nil, err
	}
	return newWorld(terrain.GenerateHaven(reg.Planet.Seed), reg.Planet.Seed, reg, false)
}

// NewPlanet is the world of a planet: Haven's, or one with a folder of its own
// (defs.Worlds).
func NewPlanet(id string) (*Server, error) {
	reg, err := defs.LoadPlanet(id)
	if err != nil {
		return nil, err
	}
	return newWorld(defs.BuildTerrain(reg), reg.Planet.Seed, reg, false)
}

// NewWorld is Haven with other things standing on it (defs.LoadWorld), for tests
// and development, or another planet where the folder's planets.json names one.
func NewWorld(dir fs.FS) (*Server, error) {
	reg, err := defs.LoadWorld(dir)
	if err != nil {
		return nil, err
	}
	t := terrain.GenerateHaven(reg.Planet.Seed)
	if reg.Planet.ID != "haven" {
		t = defs.BuildTerrain(reg)
	}
	return newWorld(t, reg.Planet.Seed, reg, false)
}

// NewSpace is open space around Haven (docs/SERVER-MESH.md "Places"): the same
// data, and nothing in it but the ships that fly in.
//
// ponytail: the flight model wants a ground, so Haven's is there, at space's
// own origin and out of reach: its border is far above it. A second planet
// needs a sim without ground, or its origin somewhere nobody can fly to.
func NewSpace() (*Server, error) {
	reg, err := defs.Load()
	if err != nil {
		return nil, err
	}
	s, err := newWorld(terrain.GenerateHaven(reg.Planet.Seed), reg.Planet.Seed, reg, true)
	if err != nil {
		return nil, err
	}
	s.space = true
	s.ferries.lines = nil // no line has an end out there
	return s, nil
}

// newWorld builds the world of reg on t; empty leaves out everything that
// stands or lives there.
func newWorld(t *terrain.Field, seed uint64, reg *defs.Registry, empty bool) (*Server, error) {
	// Zone iteration order must be deterministic (world entity ids are
	// assigned in this order), and map range order is not — sort zone ids.
	zoneIDs := make([]string, 0, len(reg.Zones))
	for id := range reg.Zones {
		if !empty {
			zoneIDs = append(zoneIDs, id)
		}
	}
	sort.Strings(zoneIDs)

	// Shared with the `dump` subcommand so the two cannot end up on different
	// planets (defs.BuildTerrain's doc comment has the detail).
	defs.ApplyZoneFlattening(t, reg)

	radiusFn := func(d [3]float64) float64 { return t.SampleRadius(terrain.Vec(d)) }

	world := sim.NewWorld()
	var worldEnts []*sim.Ent
	var residents []resident
	var allColliders []protocol.Collider
	var allProps []protocol.Prop
	marks := map[string][]defs.Mark{} // of each place with a site
	placeOf := map[uint32]string{}    // of each NPC of one
	// World entity ids are drawn from a separate range above where player
	// ids (Server.nextID, starting at 1) will ever reach in a single run, so
	// the two id spaces never collide and player ids keep starting at 1
	// regardless of how many targets/NPCs a zone places.
	worldID := uint32(worldEntityIDBase)
	for _, id := range zoneIDs {
		z := reg.Zones[id]
		cols, placements, props, err := defs.ComposeZone(z, radiusFn)
		if err != nil {
			return nil, fmt.Errorf("compose zone %q: %w", id, err)
		}
		allColliders = append(allColliders, cols...)
		allProps = append(allProps, props...)
		warMarks(marks, z.Place, placements)
		for _, p := range placements {
			if p.Type == defs.MarkEntity {
				continue
			}
			worldID++
			kind := sim.EntityKind(protocol.EntityTypeTarget)
			var data any
			if p.Type == "npc" {
				placeOf[worldID] = z.Place
				kind = sim.EntityKind(protocol.EntityTypeNPC)
				// sim.NPCState carries the post and respawn timer the sim
				// owns; the AI runner's own state lives separately in
				// Server.npcAI, split by which package owns the rule.
				//
				// Whether a placement gets that state at all is one rule, and
				// it lives in sim.CombatStateFor — this loop is a second
				// implementation of sim.SpawnZoneNPCs, and when they disagreed
				// it was this one that ran (see CombatStateFor). Checking for
				// nil rather than assigning straight through is required: a
				// typed nil in an interface is not a nil interface.
				if st := sim.CombatStateFor(p.Def, reg.NPCs[p.Def], p.Pos, p.Quat); st != nil {
					data = st
				}
			}
			if p.Type == "node" {
				// Phase 12: a node's health pool is its yields (defs audit
				// guarantees the def exists).
				kind = sim.EntityKind(protocol.EntityTypeNode)
				nd := reg.Nodes[p.Def]
				ns := sim.NewNodeState(nd.Yields, nd.Respawn*timeScale(reg))
				ns.Grade = p.Grade
				data = ns
			}
			ent := &sim.Ent{
				ID:     worldID,
				Kind:   kind,
				Pos:    p.Pos,
				Quat:   p.Quat,
				Health: reg.Entities[entityDefKind(kind)].MaxHealth,
				Def:    p.Def,
				Data:   data,
			}
			if kind == sim.EntityKind(protocol.EntityTypeNPC) {
				if h := reg.NPCs[p.Def].MaxHealth; h > 0 {
					ent.Health = h
				}
			}
			if kind == sim.EntityKind(protocol.EntityTypeNode) {
				ent.Health = reg.Nodes[p.Def].Yields
			}
			// The watch officer stays at the instrument desk above the quay.
			if p.Def == "npc.haven.controller" {
				ent.Flags |= protocol.ResidentActive
			}
			if len(p.Route) > 0 {
				arch := reg.NPCs[p.Def]
				if p.Type != "npc" || arch.Kind != "resident" || arch.MoveSpeed != 0 || arch.MaxHealth != 0 {
					return nil, fmt.Errorf("invalid civilian route for %s", p.Def)
				}
				r := newResident(ent, p.Route, p.Jobs)
				if z.Even && z.Level != nil && z.Planet == "haven" {
					r.deckRadius = terrain.Vec(p.Pos).Len()
				}
				r.place, r.floor = p.Place, p.Floor
				// Civilian routes stay on the same deck as their authored spawn.
				r.steer.DeckOffset = terrain.Vec(p.Pos).Len() - radiusFn(terrain.Normalize(p.Pos))
				residents = append(residents, r)
			}
			world.Add(ent)
			worldEnts = append(worldEnts, ent)
		}
	}

	if !empty {
		cols, props, err := defs.ComposeBridges(reg, t)
		if err != nil {
			return nil, fmt.Errorf("compose bridges: %w", err)
		}
		allColliders, allProps = append(allColliders, cols...), append(allProps, props...)
		if cols, props, err = defs.ComposeRoadside(reg, t); err != nil {
			return nil, fmt.Errorf("compose roadside: %w", err)
		}
		allColliders, allProps = append(allColliders, cols...), append(allProps, props...)
	}

	// Phase 4: one rover, parked beside the port's outside wall, north of the
	// ore and the junction. A world entity like any other — its step is
	// registered by Kind, its def carries the asset.
	worldID++
	roverUp := terrain.Normalize(sim.Vec{22, reg.Planet.Radius, 10})
	roverRight := terrain.Normalize(terrain.Cross(roverUp, sim.Vec{0, 0, 1}))
	roverPos := roverUp.Scale(t.SampleRadius(roverUp))
	roverQuat := sim.QuatFromBasis(roverRight, roverUp, terrain.Cross(roverRight, roverUp))
	rover := &sim.Ent{
		ID:     worldID,
		Kind:   sim.EntityKind(protocol.EntityTypeVehicle),
		Pos:    [3]float64(roverPos),
		Quat:   [4]float64(roverQuat),
		Health: reg.Vehicles[publicRover].Health,
		Def:    publicRover,
		Data:   sim.NewVehicleState(reg.Vehicles[publicRover]),
	}
	public := &vehicle{Vehicle: store.Vehicle{ID: store.NewVehicleID(), Def: publicRover, State: store.VehicleWorld, Health: rover.Health}, ent: rover, public: true}
	if !empty {
		public.bank().ID = public.ID
		public.bank().Public = sim.PublicShared
		world.Add(rover)
		worldEnts = append(worldEnts, rover)
	}

	// Phase 14: wildlife herds, after the rover and in file order so no
	// earlier entity id moves (GDD "Wildlife — herds and wandering"). Each
	// member is built exactly as the zone loop above builds an NPC
	// placement; the audit guarantees a combat archetype, so CombatStateFor
	// always returns a post.
	wanderOf := map[uint32]float64{}
	herdOf := map[uint32]bool{} // loop defaults: a herd member holds its respawn while its post is occupied
	for _, h := range reg.Herds {
		if empty {
			break
		}
		arch := reg.NPCs[h.Def]
		for _, p := range defs.ComposeHerd(h, radiusFn) {
			if at := terrain.Vec(p.Pos); t.Drowned(at) {
				at = t.Dry(at)
				p.Pos = [3]float64(at.Scale(t.SampleRadius(at)))
			}
			worldID++
			var data any
			if st := sim.CombatStateFor(p.Def, arch, p.Pos, p.Quat); st != nil {
				data = st
			}
			ent := &sim.Ent{
				ID:     worldID,
				Kind:   sim.EntityKind(protocol.EntityTypeNPC),
				Pos:    p.Pos,
				Quat:   p.Quat,
				Health: arch.MaxHealth,
				Def:    p.Def,
				Data:   data,
			}
			world.Add(ent)
			worldEnts = append(worldEnts, ent)
			wanderOf[worldID] = h.Wander
			herdOf[worldID] = true
		}
	}

	var stations []*defs.Station
	for i := range reg.System {
		p := &reg.System[i]
		if empty != p.Space() || !empty && p.ID != reg.Planet.ID {
			continue // of another host
		}
		for _, st := range p.Stations {
			stations = append(stations, st)
			t.AddDeck(st.Deck())
			allColliders = append(allColliders, st.Colliders()...)
			people, err := st.Residents()
			if err != nil {
				return nil, err
			}
			for _, p := range people {
				if arch := reg.NPCs[p.Def]; arch.Kind != "resident" || len(p.Route) == 0 {
					return nil, fmt.Errorf("%s: %s is no resident, or goes nowhere", st.ID, p.Def)
				}
				worldID++
				ent := &sim.Ent{ID: worldID, Kind: sim.EntityKind(protocol.EntityTypeNPC), Pos: p.Pos, Quat: p.Quat, Def: p.Def,
					Health: reg.Entities[entityDefKind(sim.EntityKind(protocol.EntityTypeNPC))].MaxHealth}
				r := newResident(ent, p.Route, p.Jobs)
				r.floor = sim.Vec(p.Floor)
				residents = append(residents, r)
				world.Add(ent)
				worldEnts = append(worldEnts, ent)
			}
		}
	}

	s := &Server{
		stations: stations, loanerSeen: map[*defs.Station]time.Time{},
		terrain: t,
		seed:    seed,
		tickHz:  sim.TickHz,
		upgrader: websocket.Upgrader{
			// Phase 6: no Origin (native clients) passes; a browser origin
			// must be on SA_ALLOWED_ORIGINS (package gate). The identity
			// token stays an unverified bearer per the Deferred table —
			// its trigger is "players other than us", not "a LAN exists".
			CheckOrigin: gate.CheckOrigin,
		},
		gate:      gate.New(),
		clients:   make(map[uint32]*client),
		reg:       reg,
		ferries:   newFerries(reg),
		world:     world,
		worldEnts: worldEnts,
		history:   sim.NewHistory(sim.HistoryTicks),
		rng:       rand.New(rand.NewSource(int64(seed))),
		colliders: allColliders,
		residents: residents,
		worldID:   worldID,
	}
	if !empty {
		s.addVehicle(public)
	}
	var err error
	if s.war, err = newWar(reg, marks); err != nil {
		return nil, err
	}
	for _, e := range worldEnts {
		if e.Kind != sim.EntityKind(protocol.EntityTypeNPC) {
			continue
		}
		if n := newNPCAI(e, reg.NPCs[e.Def]); n != nil {
			n.wander = wanderOf[e.ID] // 0 for every zone NPC
			n.herd = herdOf[e.ID]
			s.npcAI = append(s.npcAI, n)
			if s.war != nil {
				s.war.addPost(placeOf[e.ID], n)
			}
		}
	}
	// The terrain frame is pre-encoded once, AFTER flattening above: it is
	// just the 2-byte type prefix over the field's canonical payload
	// (PROTOCOL "terrain"). Encoding it before flatten would ship a field
	// that disagrees with the colliders/placements just composed against it.
	s.terrainF = frame(protocol.MsgTerrain, t.Encode())
	s.defsF = protocol.EncodeDefs(protocol.Defs{Data: reg.Payload})
	if t.Fine == nil { // else they are in the world file
		s.collidersF = protocol.EncodeColliders(protocol.Colliders{List: allColliders})
	}
	// Rocks are solid: the same scatter the client draws (sim/rocks.go),
	// on the same wire-quantized field it receives, as spheres.
	s.solid = append([]protocol.Collider(nil), s.colliders...)
	if empty {
		// no rocks
	} else if t.Fine != nil {
		w, err := reg.Made()
		if err != nil {
			return nil, err
		}
		s.pack, s.sided = newPack(w, reg.Planet.ID, allColliders, allProps), true
		s.solid = append(s.solid, s.pack.solids...)
	} else if q, err := terrain.Decode(t.Encode()); err == nil {
		for _, r := range sim.RockScatter(q, uint32(s.seed)) {
			s.solid = append(s.solid, sim.RockCollider(r))
		}
	} else {
		return nil, fmt.Errorf("re-decoding terrain for rocks: %w", err)
	}
	// So are the solid dressing props (sim/props.go).
	for _, p := range allProps {
		if p.Asset == "station.landing" {
			s.pad = sim.SpawnStateAt(t, sim.Vec{float64(p.Pos[0]), float64(p.Pos[1]), float64(p.Pos[2])})
		}
		if c, ok := sim.PropCollider(p); ok {
			s.solid = append(s.solid, c)
		}
	}
	// Zone dressing. Visual only and pre-encoded once, exactly like the
	// colliders it sits among -- a client that never decodes this still agrees
	// with the server about everything that can be walked into or shot.
	if t.Fine == nil {
		if len(allProps) > protocol.PropMax {
			return nil, fmt.Errorf("%d props exceeds PropMax %d", len(allProps), protocol.PropMax)
		}
		s.propsF = protocol.EncodeProps(protocol.Props{List: allProps})
	}
	s.ports = s.newPorts(s.Place())
	s.snapPool.New = func() any { return []byte(nil) }
	return s, nil
}

// frame prepends the 2-byte little-endian message type to payload.
func frame(typ uint16, payload []byte) []byte {
	b := make([]byte, 2+len(payload))
	binary.LittleEndian.PutUint16(b[0:2], typ)
	copy(b[2:], payload)
	return b
}

// entityDefKind maps a world entity's Kind back to its defs.Registry.Entities
// key (the generic "player"/"npc"/"target" row, not the specific archetype
// carried in Ent.Def/Data).
func entityDefKind(k sim.EntityKind) string {
	switch uint16(k) {
	case protocol.EntityTypeNPC:
		return "npc"
	case protocol.EntityTypeTarget:
		return "target"
	case protocol.EntityTypeVehicle:
		return "vehicle"
	case protocol.EntityTypeShip:
		return "ship"
	case protocol.EntityTypeNode:
		return "node"
	case protocol.EntityTypeStructure:
		return "structure"
	default:
		return "player"
	}
}

// HandleWS upgrades /ws and runs the connection's reader and writer.
func (s *Server) HandleWS(w http.ResponseWriter, r *http.Request) {
	// LAN exposure gate (Phase 6, C52): per-IP cap and join rate, refused
	// before the upgrade so a flood costs one HTTP response per attempt.
	// HandleWS blocks for the connection's whole life, so the deferred
	// release fires exactly when the socket dies.
	ip := gate.ClientIP(r)
	if !s.gate.Admit(ip, time.Now()) {
		http.Error(w, "too many connections from this address", http.StatusTooManyRequests)
		return
	}
	defer s.gate.Release(ip)

	conn, err := s.upgrader.Upgrade(w, r, nil)
	if err != nil {
		return // the upgrader already answered
	}
	s.serve(newLink(conn, r), r)
}

// serve runs one connection until it dies.
func (s *Server) serve(l *link, r *http.Request) {
	c := &client{srv: s, replay: r.URL.Query().Get("replay") == "1", done: make(chan struct{})}
	c.link.Store(l)
	go c.writer(l)
	c.reader(l)
}

// Registry exposes the content registry for the account site's player
// minting (Phase 7) — read-only after New.
func (s *Server) Registry() *defs.Registry { return s.reg }

// StartPosition is the public fallback for newly minted characters.
func (s *Server) StartPosition() [3]float64 { return [3]float64(sim.SpawnState(s.terrain).Pos) }

// OnlineCount is the landing page's live-connection statistic (Phase 7).
func (s *Server) OnlineCount() int {
	s.mu.Lock()
	defer s.mu.Unlock()
	return len(s.clients)
}

// Run starts the fixed-tick loop and stops it when ctx is done.
func (s *Server) Run(ctx context.Context) {
	t := time.NewTicker(time.Second / time.Duration(s.tickHz))
	defer t.Stop()
	// The scout sweep walks positions against POI discovery radii once a
	// second — its own cadence, its own goroutine, no identity lock under
	// s.mu (missions.go, "lock order").
	scout := time.NewTicker(time.Second)
	defer scout.Stop()
	s.lots.begin(s)
	go func() {
		for {
			select {
			case <-ctx.Done():
				return
			case <-scout.C:
				if !s.mesh.live() {
					continue
				}
				s.scoutSweep()
				s.bountyTick()
				s.skillsTick()
				s.sweepStanding()
			}
		}
	}()
	var lastLog time.Time
	for {
		select {
		case <-ctx.Done():
			return
		case now := <-t.C:
			if !s.mesh.live() {
				continue // nothing that happens now could be saved
			}
			tickLate.Observe(time.Since(now).Seconds())
			s.tick()
			if now.Sub(lastLog) >= 5*time.Second {
				lastLog = now
				s.mu.Lock()
				n, tick := len(s.clients), s.tickNo
				s.countEntities()
				s.mu.Unlock()
				log.Printf("tick %d: %d client(s), %d Hz", tick, n, s.tickHz)
			}
		}
	}
}

// restartStep is how often WarnRestart repeats itself: a client shows a chat
// line for 10 s.
const restartStep = 10 * time.Second

// WarnRestart tells everyone in the world that the server goes down after
// notice, counts down to it, and returns when it is time to call CloseAll
// (GDD "Restarts"). The world keeps running meanwhile. It returns at once
// when nobody is left to warn. The warning is a chat line from entity 0,
// which no player can have, so a client that predates it shows it too.
func (s *Server) WarnRestart(notice time.Duration) {
	for left := notice; left > 0 && s.OnlineCount() > 0; {
		text := fmt.Sprintf("Restarting in %d seconds. Your progress will be saved and you will reconnect.", int(math.Ceil(left.Seconds())))
		s.mu.Lock()
		s.broadcast(chatFrame(0, "SERVER", text))
		s.mu.Unlock()
		// In steps, so the wait ends soon after the last player leaves.
		for next := left - min(left, restartStep); left > next && s.OnlineCount() > 0; {
			nap := min(left-next, 250*time.Millisecond)
			time.Sleep(nap)
			left -= nap
		}
	}
}

// CloseAll shuts the world down: stops admitting work, closes every
// connection (1001, going away) and returns once every session is saved. All
// at once, so a slow store costs one save's timeout, not one a player.
func (s *Server) CloseAll() {
	s.mu.Lock()
	s.closing = true
	cs := make([]*client, 0, len(s.clients))
	for _, c := range s.clients {
		cs = append(cs, c)
	}
	s.clients = make(map[uint32]*client)
	for _, c := range s.seats {
		if c.training != nil {
			cs = append(cs, c)
		}
	}
	s.mu.Unlock()
	var wg sync.WaitGroup
	for _, c := range cs {
		wg.Go(func() {
			c.closeCode(websocket.CloseGoingAway)
			c.teardown()
		})
	}
	wg.Wait()
	s.leaving.Wait() // leaves that began before closing: their saves land first
	// Pick-ups the background had not settled yet (issue #163).
	s.mu.Lock()
	keys := slices.Collect(maps.Keys(s.settling))
	s.mu.Unlock()
	for _, key := range keys {
		s.settlePickUp(key, nil) // sessions are saved: the item is in its bag
	}
	if s.mesh != nil {
		s.mesh.crossing.Wait() // each ship is here or there
	}
	s.lots.end()
	s.lastVehicles()
	s.meshDrain()
	s.stopMesh()
}

// tick advances the whole world by one step and fans out the snapshot.
// Step + encode happen under the world lock (both are fast and lock-free
// internally); fan-out is non-blocking channel sends.
func (s *Server) tick() {
	t0 := time.Now()
	s.mu.Lock()
	locked := time.Now()
	s.tickNo++
	tick := s.tickNo
	s.list = s.list[:0]
	// Vehicle inputs are zero unless a seated driver writes them below —
	// which is the whole of driver-disconnect handling: no driver, zero
	// input, the same step coasts the rover to a stop (GDD "Control
	// handoff").
	for _, e := range s.worldEnts {
		switch v := e.Data.(type) {
		case *sim.VehicleState:
			v.Throttle, v.Steer = 0, 0
		case *sim.ShipState:
			v.Thrust, v.Lift, v.Roll, v.YawRate, v.PitchRate = 0, 0, 0, 0, 0
			v.Boost, v.Cruise, v.Power = false, false, false
		}
	}
	// Everyone else is an obstacle too: on-foot players and live NPCs as
	// body spheres, rovers as hull boxes, at their start-of-tick positions
	// (sim/collide.go "Moving bodies as colliders"). A DOWNED body (health
	// 0, not dead) stays solid, as the client already predicts it: a
	// reviver stops at it instead of walking into it (playtest 2026-12-20).
	s.dynColliders = s.dynColliders[:0]
	s.dynOwners = s.dynOwners[:0]
	s.dynBalls = s.dynBalls[:0]
	s.moving = s.moving[:0]
	for _, c := range s.clients {
		if c.seat == 0 && (c.entity.Health > 0 || c.vitals.Downed()) && c.heldBy == nil {
			s.addSolid(c.entity.ID, []protocol.Collider{sim.BodyCollider(sim.Vec(c.entity.State.Pos), sim.BodyRadius)}, nil)
		}
	}
	for _, e := range s.worldEnts {
		switch {
		case e.Kind == sim.EntityKind(protocol.EntityTypeShip) && e.Flags&protocol.FlagCruising != 0:
			// It passes through other ships, and they through it (GDD "Cruise drive").
			if v := s.vehicleOf(e); v != nil {
				v.rest.still = 0
			}
		case sim.VehicleDef(e) != nil:
			s.solidVehicle(e)
		case e.Asleep: // nobody is there to walk into it
		case e.Kind == sim.EntityKind(protocol.EntityTypeNPC) && (e.Health > 0 || e.Flags&protocol.FlagDowned != 0):
			s.addSolid(e.ID, []protocol.Collider{sim.BodyCollider(sim.Vec(e.Pos), s.reg.NPCs[e.Def].Radius())}, nil)
		case e.Kind == sim.EntityKind(protocol.EntityTypeStructure):
			// Phase 23: a placed bench, forge or chest is solid.
			if col, ok := s.structureCollider(e); ok {
				s.addSolid(e.ID, []protocol.Collider{col}, nil)
			}
		}
	}
	s.solidLifts()
	for _, g := range s.ghosts() { // the pilot's own game stops at it too
		s.addSolid(g.id, []protocol.Collider{sim.VehicleCollider(s.reg.Vehicles[sim.ShipID], g.pos, sim.Quat(g.ship.Quat))}, nil)
		s.moving = append(s.moving, ball{g.pos, reachOf(g.pos, s.dynBalls[len(s.dynBalls)-1:])})
	}
	for _, c := range s.clients {
		if !c.frozen.Load() {
			c.popInput()
		}
		s.stepLamp(c, tick)
		switch {
		case c.heldBy != nil: // stepDrags moves it, after everybody else
		case c.seat == 0:
			c.step(s.terrain, s.collidersNear(c.entity.ID, sim.Vec(c.entity.State.Pos)))
			s.stationKeep(c)
			s.history.RecordBody(tick, c.entity.ID, [3]float64(c.entity.State.Pos), [3]float64(terrain.Normalize(c.entity.State.Pos)),
				c.entity.State.HitHeight(s.reg.Entities["player"].Hitbox.Height), c.entity.State.EyeHeight())
		case c.seat == 1:
			// The control seat's input drives the vehicle; the body itself
			// is attached, not co-simulated (GDD "Seats and occupancy").
			// Mode is a declaration, not authority: occupancy AND the
			// vehicle's kind decide the interpretation (PROTOCOL "input") —
			// a rover driver's v[0..1] are throttle/steer, a ship pilot's
			// v[0..3] are thrust/roll/yaw_rate/pitch_rate plus the boost
			// bit.
			if ent, _ := s.vehicleByID(c.seatVehicle); ent != nil {
				if w := c.input.Load(); w != nil {
					switch v := ent.Data.(type) {
					case *sim.VehicleState:
						v.Throttle, v.Steer = float64(w.MoveX), float64(w.MoveY)
						v.EffMult = c.driveMult
					case *sim.ShipState:
						c.steerShip(v, w)
						for !v.Held && c.nextWaiting() { // a crossing froze it (travel.go)
							sim.StepShip(ent, sim.DT, sim.StepCtx{Terrain: s.terrain, CollidersFor: s.collidersNear, Zones: s.zones})
							c.steerShip(v, c.input.Load())
						}
					}
				}
			}
		}
		c.recordCmdTick(tick)
		s.list = append(s.list, c)
	}
	s.stepDrags(tick)
	s.stepNPCs(tick)
	s.stepConvoys(tick)
	s.stepResidents()
	s.stepPlayerVitals()
	revives := s.stepDownChannels()
	s.sweepBags(tick)
	s.stepLifts()
	s.sweepVehicles(tick)
	yields := s.stepGathers()
	crafts := s.stepCrafts()
	s.stepBreaches()
	pickUps := s.stepPickUps()

	events := s.pendingEvents
	s.pendingEvents = nil
	// NPC rounds strike players too: live, on-foot bodies at their
	// post-move positions, damaged through damagePlayer like a melee hit.
	// A seated player is inside the vehicle's hull.
	s.bodies = s.bodies[:0]
	hb := s.reg.Entities["player"].Hitbox
	for _, c := range s.clients {
		if c.entity != nil && c.seat == 0 && c.entity.Health > 0 {
			s.bodies = append(s.bodies, sim.Body{ID: c.entity.ID, Feet: sim.Vec(c.entity.State.Pos), Height: hb.Height, Radius: hb.Radius})
		}
	}
	s.world.Step(sim.DT, sim.StepCtx{
		Events:       &events,
		World:        s.world,
		Terrain:      s.terrain,
		Along:        s.inTheWay,
		DefOf:        s.entityDef,
		CollidersFor: s.collidersNear,
		Zones:        s.zones,
		Bodies:       s.bodies,
		HitBody:      func(id, attacker uint32, st sim.Strike, z sim.Zone) { s.damagePlayer(id, st, z, attacker) },
		Protect:      s.protectEnt,
		Spares:       s.spares,
		Burst:        s.burstLocked,
		Rests:        s.rests,
	})
	kills := s.pendingKills
	s.pendingKills = nil
	deaths := s.pendingDeaths
	s.pendingDeaths = nil
	for _, e := range s.worldEnts {
		if !e.Asleep {
			s.history.Record(tick, e.ID, e.Pos, [3]float64(terrain.Normalize(terrain.Vec(e.Pos))))
		}
	}
	// Phase 11: metre accumulators for the skill sweep. Deltas come off the
	// same post-step state the snapshot ships, classified by how the metres
	// were earned: sprinting on foot, driving seat 1 of a rover, piloting a
	// ship (which also owns the clean-landing bonus).
	for _, c := range s.list {
		pos := [3]float64(c.entity.State.Pos)
		if c.seat != 0 {
			if ent, _ := s.vehicleByID(c.seatVehicle); ent != nil {
				pos = ent.Pos
			}
		}
		if c.hasLastPos {
			d := sim.Vec{pos[0] - c.lastPos[0], pos[1] - c.lastPos[1], pos[2] - c.lastPos[2]}.Len()
			if d < 5 { // a respawn teleport is not training
				switch {
				case c.seat == 0:
					if w := c.input.Load(); w != nil && w.ActionMask&protocol.ActionSprint != 0 && w.ActionMask&protocol.ActionAim == 0 && c.entity.State.Grounded && c.entity.State.Move == sim.MoveNone && !c.entity.State.Swims() {
						c.sprintMeters += d
					}
				case c.seat == 1:
					if ent, _ := s.vehicleByID(c.seatVehicle); ent != nil {
						switch ent.Kind {
						case sim.EntityKind(protocol.EntityTypeVehicle):
							c.driveMeters += d
						case sim.EntityKind(protocol.EntityTypeShip):
							c.flyMeters += d
							grounded := ent.Flags&protocol.FlagGrounded != 0
							now := float64(tick) / float64(sim.TickHz)
							if !grounded && c.airborneAt == 0 {
								c.airborneAt = now
							}
							if grounded && c.airborneAt > 0 {
								if now-c.airborneAt >= 3 {
									c.awardLocked("piloting", s.reg.Awards.LandingXP)
								}
								c.airborneAt = 0
							}
						}
					}
				}
			}
		}
		c.lastPos = pos
		c.hasLastPos = true
	}

	s.stepFerries(tick)
	s.stepCargo()
	s.stepTravel()
	s.stepNeighbours(tick)

	// Seated bodies compose from the POST-step vehicle transform, so the
	// snapshot's seat position and the vehicle it rides never disagree by a
	// tick. Their lag-comp history records the composed position.
	for _, c := range s.list {
		if c.seat == 0 {
			continue
		}
		if ent, bank := s.vehicleByID(c.seatVehicle); bank != nil {
			c.entity.State.Pos = sim.ComposeSeat(bank.Def, sim.Vec(ent.Pos), sim.Quat(ent.Quat), c.seat)
			c.shipPos, c.shipQuat = ent.Pos, ent.Quat
			c.entity.State.Vel = sim.Vec(ent.Vel)
			c.entity.State.Grounded = ent.Flags&protocol.FlagGrounded != 0
			c.entity.State.Move, c.entity.State.MoveTicks, c.entity.State.MoveWait = sim.MoveNone, 0, 0
		}
		s.history.Record(tick, c.entity.ID, [3]float64(c.entity.State.Pos), [3]float64(terrain.Normalize(c.entity.State.Pos)))
	}
	s.showWork()
	// Announce anything created or destroyed this tick before encoding, so a
	// client never receives a snapshot row for an entity it has not been told
	// the type of.
	s.syncWorldEnts()
	s.lookAround(tick)
	s.stepLoads(tick)

	simmed := time.Now()
	s.snaps.encode(s.snapshotRows(), tick, s.list)
	encoded := time.Now()
	// Fan out under the lock: sendSnapshot is a non-blocking channel
	// send, and copies the shared part.
	for _, c := range s.list {
		c.sendSnapshot(&s.snaps, tick)
	}
	for _, ev := range events {
		f := protocol.EncodeEvent(ev)
		for _, c := range s.list {
			c.send(msg{data: f})
		}
	}
	fanned := time.Now()
	refunds := s.pendingRefunds
	s.pendingRefunds = nil
	// Phase 33: the machines' 1 s step (machines.go); their rows are
	// written after the lock drops.
	var machineKeys []string
	if tick%machineStepTicks == 0 {
		machineKeys = s.stepMachinesLocked()
	}
	gearDue := s.gearDueLocked(tick)
	s.sendVehicleNews()
	saveWar := s.stepWar(tick)
	if tick%warEvery == 0 {
		s.lots.look(s.war)
	}
	var takers []*client
	if s.war != nil {
		s.stepCapture(tick)
		takers, s.war.pay = s.war.pay, nil
	}
	vehiclesDue := s.vehiclesDue
	s.vehiclesDue = nil
	s.mu.Unlock()
	s.drainYields(yields)
	s.drainCrafts(crafts)
	s.drainPickUps(pickUps)
	// Refunds before deaths: a unit cut short by death comes back to the
	// bag and falls with the rest of it.
	s.drainRefunds(refunds)
	s.drainDeaths(deaths)
	s.drainRevives(revives)
	s.drainGear(gearDue)
	s.payKills(kills)
	if len(machineKeys) > 0 {
		go s.persistKeys(machineKeys)
	}
	s.payCapture(takers)
	if saveWar {
		go s.persistKeys([]string{s.warKey()})
	}
	if len(vehiclesDue) > 0 {
		go s.writeVehicles(vehiclesDue)
	}
	step := time.Since(t0)
	tickSeconds.Observe(step.Seconds())
	phaseLock.Observe(locked.Sub(t0).Seconds())
	phaseSim.Observe(simmed.Sub(locked).Seconds())
	phaseEncode.Observe(encoded.Sub(simmed).Seconds())
	phaseFanout.Observe(fanned.Sub(encoded).Seconds())
	phaseAfter.Observe((step - fanned.Sub(t0)).Seconds())
	if step > 5*time.Millisecond {
		log.Printf("slow tick %d: step %s with %d entities", tick, step, len(s.list))
		// Started at t0 so the span covers the tick's real duration.
		_, span := tracer.Start(context.Background(), "tick.slow", trace.WithTimestamp(t0))
		span.SetAttributes(attribute.Int("tick", int(tick)), attribute.Int("entities", len(s.list)))
		span.End()
	}
}

// steerShip gives a ship its pilot's input for one step. What they last sent on
// foot is no flying: the engines run and hold it, until the first input from the seat.
func (c *client) steerShip(v *sim.ShipState, w *protocol.Input) {
	if w.Mode != 1 {
		v.Power = true
		return
	}
	v.Thrust = float64(w.MoveX)
	v.Roll = float64(w.MoveY)
	v.YawRate = float64(w.LookDir[0])
	v.PitchRate = float64(w.LookDir[1])
	v.Lift = float64(w.LookDir[2])
	v.Power = w.ActionMask&protocol.ActionEnginesOff == 0
	v.Boost = w.ActionMask&protocol.ActionBoost != 0
	v.Cruise = w.ActionMask&protocol.ActionCruise != 0
	v.EffMult = c.flightMult
}

// collidersFor is the static colliders plus every moving body but id's own,
// in a scratch slice reused tick to tick (valid until the next call).
func (s *Server) collidersFor(id uint32) []protocol.Collider {
	s.collScratch = append(s.collScratch[:0], s.solid...)
	for i, owner := range s.dynOwners {
		if owner != id {
			s.collScratch = append(s.collScratch, s.dynColliders[i])
		}
	}
	return s.collScratch
}

// ball is a sphere around a collider.
type ball struct {
	at sim.Vec
	r  float64
}

func ballOf(c protocol.Collider) ball {
	at, r := sim.ColliderBall(c)
	return ball{at, r}
}

// inTheWay is what could stop a shot from a to b: what the place is built of, and
// on a planet with a world file its trees and rocks too.
func (s *Server) inTheWay(a, b sim.Vec) []protocol.Collider {
	list := s.colliders
	if s.pack != nil {
		list = s.solid
	}
	if s.shotIndex == nil || s.shotIndex.Len() != len(list) {
		s.shotIndex = sim.NewSolids(list)
	}
	s.shotScratch = s.shotIndex.Along(s.shotScratch[:0], a, b)
	return s.shotScratch
}

// collidersNear is collidersFor without what is out of reach of a mover at
// pos: what every body and vehicle steps against, each tick. The order stays,
// and so does the result (TestCollidersNear). The same scratch slice. A parked
// vehicle does not step against bodies: nobody pushes it away (#404).
func (s *Server) collidersNear(id uint32, pos sim.Vec) []protocol.Collider {
	return s.collidersWithin(id, pos, sim.SolidReach)
}

// collidersWithin is collidersNear with another reach, sim.SolidReach at most.
func (s *Server) collidersWithin(id uint32, pos sim.Vec, reach float64) []protocol.Collider {
	if s.solidIndex == nil || s.solidIndex.Len() != len(s.solid) {
		s.solidIndex = sim.NewSolids(s.solid)
	}
	near := func(b *ball) bool {
		x, y, z, r := b.at[0]-pos[0], b.at[1]-pos[1], b.at[2]-pos[2], b.r+reach
		return x*x+y*y+z*z < r*r
	}
	s.collScratch = s.solidIndex.Within(s.collScratch[:0], pos, reach)
	parked := s.parked(id)
	if len(s.dynBalls) != len(s.dynColliders) { // a test's own colliders
		s.dynBalls = s.dynBalls[:0]
		for _, c := range s.dynColliders {
			s.dynBalls = append(s.dynBalls, ballOf(c))
		}
	}
	held := s.clients[id] != nil && s.clients[id].heldBy != nil // it is pulled through the players
	for i, owner := range s.dynOwners {
		if parked && s.dynColliders[i].Kind == protocol.ColliderSphere {
			continue // a body, the only moving thing that is one: it gives way itself
		}
		if held && s.clients[owner] != nil {
			continue
		}
		if owner != id && near(&s.dynBalls[i]) {
			s.collScratch = append(s.collScratch, s.dynColliders[i])
		}
	}
	// ResolveColliders seats a body on the ground only where there is anything
	// solid at all, and clients always send it the whole list.
	if len(s.collScratch) == 0 && len(s.solid) > 0 {
		s.collScratch = append(s.collScratch, s.solid[0])
	}
	return s.collScratch
}

func healthU16(h int) uint16 {
	if h < 0 {
		return 0
	}
	if h > math.MaxUint16 {
		return math.MaxUint16
	}
	return uint16(h)
}

func v3f32(v [3]float64) [3]float32 {
	return [3]float32{float32(v[0]), float32(v[1]), float32(v[2])}
}

func v4f32(v [4]float64) [4]float32 {
	return [4]float32{float32(v[0]), float32(v[1]), float32(v[2]), float32(v[3])}
}

// playerSpawnData is a player spawn row's data (PROTOCOL "spawn"): the
// name, then NUL and the body id when the body is not the default. A guest
// ("" body) and a char.player character encode exactly as before bodies
// existed, and a reader that stops at the first NUL still reads the name.
func playerSpawnData(e *entity) []byte {
	if e.Body == "" || e.Body == store.DefaultBody {
		return []byte(e.Name)
	}
	return []byte(e.Name + "\x00" + e.Body)
}

// slotHair is the `worn` slot a character's hair rides (GDD "Faces and
// hair (Phase 17)"). It is not an equipment slot: not in wornSlots, not in
// items.json equip_slots, so no equip cmd can set or clear it, and nothing
// that walks the armor slots ever touches it.
const slotHair = "hair"

// slotSkin and slotSuit are hair's siblings (GDD "Skin and suit colours
// (Phase 21)"): palette ids on the `worn` event, not equipment slots.
const (
	slotSkin = "skin"
	slotSuit = "suit"
)

// lookFrames are the `worn` events for e's looks, in order hair, skin,
// suit, faction; none for a guest but its faction, no hair frame for a bald
// (hair.none) character. Skin and suit go out even at their defaults: a character always has
// both. Sent right after every spawn row of e, the way an NPC's worn
// pieces follow its spawn.
func lookFrames(e *entity) [][]byte {
	var out [][]byte
	if e.Hair != "" && e.Hair != store.DefaultHair {
		out = append(out, wornFrame(e.ID, slotHair, e.Hair))
	}
	if e.Skin != "" {
		out = append(out, wornFrame(e.ID, slotSkin, e.Skin))
	}
	if e.Suit != "" {
		out = append(out, wornFrame(e.ID, slotSuit, e.Suit))
	}
	if e.Faction != "" {
		out = append(out, wornFrame(e.ID, slotFaction, e.Faction))
	}
	if e.Lamp != "" {
		out = append(out, wornFrame(e.ID, slotLamp, e.Lamp))
	}
	return out
}

// join registers c as a new player: allocates the entity and identity,
// enqueues the join handshake (hello_ack, terrain, defs, colliders, spawn
// for every existing entity, spawn for self), then publishes c to the world
// so the next tick includes it. The handshake is fully enqueued before
// publication, so the client's stream order is hello_ack, terrain, defs,
// colliders, spawn(s), then snapshots (FIFO per connection; PROTOCOL.md
// "terrain"/"defs"/"colliders").
// clearSpawn is the spawn state moved off anyone already standing on the
// spawn point: two bodies on one point have no sideways way apart, so
// ResolveColliders lifted the second 2*BodyRadius onto the first's head.
// Steps out in 1 m rings, 8 bearings each (beside the spawn first, not in
// front of it), onto the ground there. self is
// the player being placed (0 at join). Caller holds s.mu.
func (s *Server) clearSpawn(self uint32) sim.State {
	return s.clearSpawnAt(self, sim.SpawnState(s.terrain))
}

// clearSpawnAt is clearSpawn around any base state (a safe zone's origin:
// the relay's has its mast on it). A spot is free of standing players, of
// every solid (rocks, zone pieces, NPC bodies, benches) and 1.5 m from any
// world entity (nodes, bags).
func (s *Server) clearSpawnAt(self uint32, st sim.State) sim.State {
	spot, _ := s.findSpawn(self, st)
	return spot
}

func (s *Server) findSpawn(self uint32, st sim.State) (sim.State, bool) {
	side := terrain.Cross(st.Facing, terrain.Normalize(st.Pos))
	ground := s.terrain.At(st.Pos)
	wet := s.terrain.Drowned(st.Pos) // it was in the water before
	free := func(p sim.Vec) bool {
		if !wet && ground.Drowned(p) {
			return false
		}
		for _, seat := range s.seats {
			if seat.landing != nil && seat.landing.Pos.Sub(p).Len() < 2*sim.BodyRadius+0.1 {
				return false
			}
		}
		for _, o := range s.clients {
			if o.entity == nil || o.entity.ID == self || o.seat != 0 || o.entity.Health <= 0 {
				continue
			}
			if o.entity.State.Pos.Sub(p).Len() < 2*sim.BodyRadius+0.1 {
				return false
			}
		}
		chest := p.Add(terrain.Normalize(p)) // 1 m up: clear of the ground and a pad's floor
		for _, col := range s.collidersNear(self, chest) {
			if sim.ColliderWithin(chest, sim.BodyRadius+0.1, col) {
				return false
			}
		}
		for _, id := range s.world.Order() {
			if sim.Vec(s.world.Ents[id].Pos).Sub(p).Len() < 1.5 {
				return false
			}
		}
		return true
	}
	if free(st.Pos) {
		return st, true
	}
	for ring := 1; ring <= 8; ring++ {
		for k := 0; k < 8; k++ {
			a := math.Pi/2 + float64(k)*math.Pi/4 // side first: not in the line everyone spawns facing
			dir := terrain.Normalize(st.Pos.Add(st.Facing.Scale(float64(ring) * math.Cos(a))).Add(side.Scale(float64(ring) * math.Sin(a))))
			p := dir.Scale(ground.ForBodies().SampleRadius(dir))
			if free(p) {
				st.Pos = p
				st.Grounded = ground.Walkable(dir)
				return st, true
			}
		}
	}
	return st, false // ponytail: 64 spots taken, stack them; a bigger search if a crowd ever spawns at once
}

func (s *Server) join(ctx context.Context, c *client, h protocol.Hello) {
	if h.ClientVer != protocol.VersionPhase29 {
		c.fail() // wrong protocol version (PROTOCOL.md "Versioning"): close 1002
		return
	}
	token := h.Token
	if s.store == nil {
		token = "" // no store attached: sessions are ephemeral by design (SetStore)
	}
	// One read serves both the strict check and the identity. Outside s.mu:
	// a store round trip must not stall the tick.
	s.sessionMu.RLock() // from here until the row's session is seated
	defer s.sessionMu.RUnlock()
	if l := c.link.Load(); token != "" && (l == nil || !l.stream) { // attach did it, of a gateway's
		opens, err := callStore(ctx, "store.token_of", func(ctx context.Context) (string, error) {
			return s.store.TokenOf(ctx, token)
		})
		if err != nil {
			c.fail()
			return
		}
		if opens == "" { // the password was changed since
			joinRefused.Inc()
			c.refuse()
			return
		}
		token, h.Token = opens, opens
	}
	var row *store.Player
	if token != "" {
		var err error
		row, err = callStore(ctx, "store.get_player", func(ctx context.Context) (*store.Player, error) {
			return s.store.GetPlayer(ctx, token)
		})
		if err != nil {
			c.fail()
			return
		}
	}
	owned := row != nil && row.AccountID != ""
	if !owned && (!s.Guests() || c.replay) {
		// Phase 16: only an account character is seated. No token in the
		// log — it is the player's whole credential.
		joinRefused.Inc()
		log.Printf("join: refused (has_token=%v row=%v)", token != "", row != nil)
		c.refuse()
		return
	}
	s.mu.Lock()
	if c.entity != nil || s.closing {
		s.mu.Unlock()
		c.fail() // already joined or server shutting down
		return
	}
	// One seat per token (#210, #217): an account character or a guest's
	// token, whoever holds it first keeps it; the second hello is closed
	// 4001 (#216). An empty token is an anonymous ephemeral session and
	// names nobody to collide with.
	if token != "" {
		if s.seats == nil {
			s.seats = make(map[string]*client)
		}
		if s.seats[token] != nil {
			s.mu.Unlock()
			log.Printf("join: refused, already playing (guest=%v)", !owned) // no token: it is the credential
			c.refuseSeated()
			return
		}
		s.seats[token] = c
		c.seatToken = token
	}
	if owned {
		s.mu.Unlock()
		if s.routeTraining(ctx, c, row) {
			return
		}
		s.mu.Lock()
	}
	s.mu.Unlock()
	if !c.deployed && !s.admit(c) {
		return
	}
	c.fresh = row == nil
	row, ok := s.takeCharacter(ctx, c, token, h.Name, row)
	if !ok {
		return
	}
	s.mu.Lock()
	if s.closing {
		s.mu.Unlock()
		c.fail()
		return
	}
	if c.deployed && !s.reserveLanding(c) {
		s.mu.Unlock()
		c.fail()
		return
	}
	s.joinPublic(ctx, c, h, row)
}

// Called with s.mu held, and sessionMu shared since before row was read. Both
// normal joins and boarding publish through this path.
func (s *Server) joinPublic(ctx context.Context, c *client, h protocol.Hello, row *store.Player) {
	token := h.Token
	if s.store == nil {
		token = ""
	}
	owned := row != nil && row.AccountID != ""
	s.nextID++
	id := s.nextID
	c.id = id
	name, body, hair, skin, suit := SanitizeName(h.Name, id), "", "", "", ""
	if owned {
		// A character is named by its row; hello.name is a guest's say.
		// Sanitized at creation already — again here, the row is input too.
		name, body, hair = SanitizeName(row.Name, id), row.Body, row.Hair
		skin, suit = row.Skin, row.Suit
	}
	var spawnState sim.State
	if c.landing != nil {
		spawnState = *c.landing
	} else {
		spawnState = s.clearSpawn(0)
	}
	c.entity = &entity{
		ID:     id,
		Name:   name,
		State:  spawnState,
		Health: s.reg.Entities["player"].MaxHealth,
		Body:   body,
		Hair:   hair,
		Skin:   skin,
		Suit:   suit,
	}
	c.entity.PrevLook = c.entity.State.Facing
	// Vitals must start at full health. Zero-valued Vitals means Health 0, and
	// stepPlayerVitals copies that onto the entity every tick — so a player
	// would join already dead, unable to fire, with nothing on screen saying
	// why. Seed it from the same def the entity's health came from.
	c.vitals = sim.Vitals{Health: c.entity.Health}
	c.rate = newCmdRate(time.Now())
	c.chatRate = newChatRate(time.Now())
	c.ident = newIdentity(ctx, s.store, s.reg, token, name, [3]float64(spawnState.Pos), row)
	c.char = c.ident.player.CharacterID
	if s.mesh == nil && c.ident.player.Planet != s.Place() {
		// A character of another planet lands here with what it carries; its
		// row follows at the next save. A mesh host seats only its own.
		c.ident.player.Planet = s.Place()
	}
	s.nowBuilds(c)
	if c.fresh && (s.mesh == nil || c.sessionOnly()) { // else createGuest did
		s.startVehicles(c.char, name, c.sessionOnly())
	}
	s.meshAttach(c, c.ident)
	c.loadAllegiance()
	if c.landing == nil && s.war != nil && s.factionOf(c) != "" { // not in the enemy's capital
		c.entity.State = s.clearSpawnAt(id, sim.SpawnStateAt(s.terrain, s.homeOrigin(c)))
		c.entity.PrevLook = c.entity.State.Facing
	}
	if s.seated == nil {
		s.seated = map[*client]struct{}{}
	}
	s.seated[c] = struct{}{}

	safe := s.savedHere(c, c.ident.player.Safe)
	if c.landing == nil && !s.sitBack(c, safe) {
		if s.inSpace() {
			s.standInSpace(c)
		} else {
			s.standOnStation(c, safe)
		}
	}
	c.ident.player.Safe = c.sat // nobody else has it yet
	c.ident.start()

	// Built before publishing self, in one step with it: atomic against a
	// simultaneous arrival or teardown.
	frames := s.joinFrames(c)
	if c.deployed {
		frames = append(frames, protocol.EncodeEvent(protocol.Event{EntityID: id, EventID: protocol.EventDeployed}))
	}
	c.send(msg{replay: append(frames, lookFrames(c.entity)...)})

	// Publish, then tell the existing clients a body appeared.
	// Only a row that was still OWNED when read is stale here: a guest-mode
	// rejoin of a deleted character's token is a fresh guest, not a zombie.
	if _, gone := s.kicked[token]; gone && owned {
		s.mu.Unlock()
		c.ident.discard()
		log.Printf("join: refused entity %d (account deleted mid-join)", id)
		c.refuse()
		return
	}
	c.landing = nil
	s.publish(c)
	logins.WithLabelValues("in").Inc()
	s.mu.Unlock()
	s.settleIn(c)
}

// publish makes c one of the players, and tells the others that a body
// appeared. Under s.mu.
func (s *Server) publish(c *client) {
	s.clients[c.id], c.coming = c, false
	frames := append([][]byte{spawnFrame(c.entity)}, lookFrames(c.entity)...) // no looks: a guest
	for _, oc := range s.clients {
		if oc != c {
			for _, f := range frames {
				oc.send(msg{data: f})
			}
		}
	}
}

// settleIn is the rest of a join, once c is published. No lock held.
func (s *Server) settleIn(c *client) {

	// After publishing, so every client that must hear the joiner's weapon
	// is already in s.clients.
	s.syncEquipped(c)
	s.refreshScoutCache(c) // a reconnect arrives with its missions already live
	s.loadSkillCaches(c)   // and with its discoveries already made
	s.offerBounty(c)

	// What was towed is waiting for its owner (GDD "Vehicles").
	s.mu.Lock()
	if s.clients[c.id] == c {
		c.send(msg{data: s.standingFrame(c)})
		s.deliverTowed(c)
		s.hearAlarms(c)
	}
	s.mu.Unlock()
	s.readNotes(c)
	s.refreshParties() // back in the one it was in
}

// spawnFrame is a player's body as everyone learns of it.
func spawnFrame(e *entity) []byte {
	return protocol.EncodeSpawn(protocol.Spawn{EntityID: e.ID, EntityType: protocol.EntityTypePlayer, Data: playerSpawnData(e)})
}

// joinFrames is what a connection is told first: the hello_ack, the world and
// everyone in it, and last its own body. World entities exist from server
// start and never despawn, so it learns them exactly once, here -- the same
// contract PROTOCOL states for any entity already in the world. Under s.mu.
func (s *Server) joinFrames(c *client) [][]byte {
	frames := [][]byte{protocol.EncodeHelloAck(protocol.HelloAck{
		ServerVer: protocol.VersionPhase29,
		TickHz:    s.tickHz,
		WorldSeed: uint32(s.seed),
		EntityID:  c.id,
	}), s.terrainF, s.defsF, s.collidersF, s.propsF}
	if s.pack != nil {
		frames = [][]byte{frames[0], s.pack.frame, s.terrainF, s.defsF}
	} else if s.inSpace() {
		frames = append(frames[:1], frames[2:]...) // no ground (SERVER-MESH "Wire")
	}
	return append(frames, s.worldFrames(c)...)
}

// worldFrames is everyone and everything in the world that c is told of, c last. Under s.mu.
func (s *Server) worldFrames(c *client) (frames [][]byte) {
	c.sees, c.lookedFrom = nil, c.entity.State.Pos
	frames = append(frames, s.clockFrame())
	for _, e := range s.worldEnts {
		if s.inSight(c, e) {
			frames = s.entFrames(frames, e)
			s.see(c, e)
		}
	}
	for _, oc := range s.clients {
		if oc != c {
			frames = append(append(frames, spawnFrame(oc.entity)), lookFrames(oc.entity)...)
		}
	}
	for _, oc := range s.clients {
		if oc.drags != nil {
			frames = append(frames, dragFrame(oc))
		}
	}
	for _, f := range s.ferries.lines {
		if f.note.State != "" {
			frames = append(frames, f.frame())
		}
	}
	frames = append(frames, s.warFrames(c, c.link.Load())...)
	frames = append(frames, s.freightFrames(c, c.link.Load())...)
	frames = append(frames, s.portFrames()...)
	return append(append(frames, s.ghostFrames()...), spawnFrame(c.entity))
}

// offerBounty replays a live unclaimed bounty's offer to c: the broadcast
// happened once, possibly before this connection existed.
func (s *Server) offerBounty(c *client) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if b := s.bounty; b != nil && !b.claimed {
		c.send(msg{data: protocol.EncodeEvent(protocol.Event{
			EntityID: b.entityID,
			EventID:  protocol.EventPriorityOffer,
			Data: encodeJSON(map[string]any{
				"id": b.mission.ID, "poi": b.poi,
				"expires_s": b.mission.ClaimMinutes * 60,
			}),
		})})
	}
}

// Kick disconnects (1008) every session whose token is in tokens and
// discards its identity, so neither autosave nor the disconnect save
// writes the row again. The web site calls it after DeleteAccount: a
// save landing after the delete would re-INSERT the character (Phase 16).
// Blocks while an in-flight save finishes (≤ storeTimeout).
func (s *Server) Kick(tokens []string) {
	if len(tokens) == 0 {
		return
	}
	now := time.Now()
	var hit []*client
	s.mu.Lock()
	if s.kicked == nil {
		s.kicked = map[string]time.Time{}
	}
	for t, at := range s.kicked {
		if now.Sub(at) > time.Minute {
			delete(s.kicked, t) // longer than any join takes
		}
	}
	want := make(map[string]bool, len(tokens))
	for _, t := range tokens {
		if t != "" {
			want[t] = true
			s.kicked[t] = now
		}
	}
	var private []*client
	for token, c := range s.seats {
		if want[token] && c.training != nil {
			private = append(private, c)
		}
	}
	for _, c := range s.clients {
		if c.ident != nil && want[c.ident.token] {
			hit = append(hit, c)
		}
	}
	s.mu.Unlock()
	for _, c := range private {
		c.refuse()
	}
	for _, c := range hit {
		c.ident.discard()
		log.Printf("kick: entity %d (account deleted)", c.id)
		c.refuse()
	}
	// Phase 23: the character's structures leave the world with it (the
	// web handler's delete already took the rows; this sweeps any write
	// that raced it).
	s.removeOwnedStructures(want)
	ctx, cancel := context.WithTimeout(context.Background(), storeTimeout)
	defer cancel()
	if err := s.abandonLost(ctx); err != nil {
		log.Printf("vehicles: whose are left: %v", err) // the next start sees to them
	}
}

// Retag points every live session of token at its edited row (Phase 18):
// without it, the session's next save writes the old name and looks back
// over the web edit. Blocks while an in-flight save finishes, so a save
// that snapshotted the old values has landed by the time it returns; the
// caller writes the edit once more after it.
func (s *Server) Retag(token, name, hair, skin, suit, bodyID string) {
	if token == "" {
		return
	}
	var hit []*client
	s.mu.Lock()
	for _, c := range s.clients {
		if c.ident != nil && c.ident.token == token {
			hit = append(hit, c)
		}
	}
	s.mu.Unlock()
	for _, c := range hit {
		c.ident.retag(name, hair, skin, suit, bodyID)
	}
}

// leave removes c's entity from the world and tells the remaining clients.
func (s *Server) leave(c *client) {
	for {
		c.awaitCrossing()
		s.mu.Lock()
		if !c.frozen.Load() || s.mesh.dead.Load() {
			break
		}
		s.mu.Unlock() // the ship it sits in reached a border just now
	}
	if c.entity == nil || c.moved {
		s.mu.Unlock()
		return
	}
	id := c.entity.ID
	s.leaving.Add(1)
	defer s.leaving.Done()
	s.freeSeat(c)
	s.endDrag(c)
	s.endDrag(c.heldBy)
	if c.sessionOnly() {
		s.ownerLeft(c)
	}
	owed := s.takePending(c, "disconnect")
	// Phase 31: logging out while downed in contested space is dying —
	// the bag drops (no escaping an execute by quitting).
	pos := [3]float64(c.entity.State.Pos)
	quitDowned := c.vitals.Downed() && !s.safeAt(pos)
	s.removeFromParty(c) // roster updates reach the survivors (GDD, Phase 10)
	delete(s.clients, id)
	s.history.Forget(id)
	s.mu.Unlock()

	// The bounty claim survives a member dropping only while ANY claimant
	// remains online; the last disconnect releases it (GDD). Outside s.mu —
	// it walks the claim under its own locking.
	s.bountyClientGone(c)

	if c.ident != nil {
		c.credit(owed)
		if quitDowned && (c.ident.mesh == nil || !c.ident.mesh.lost.Load()) {
			var bag []store.Stack
			// ...and pays the death's durability hit on worn gear, like any
			// other death (loop polish 2: quitting dodged it).
			c.ident.Mutate(func(p *store.Player) { bag = sim.StripBag(p); sim.DeathWearAll(p) })
			if len(bag) > 0 {
				s.mu.Lock()
				s.spawnBagLocked(c.entity.Name, pos, bag)
				s.mu.Unlock()
			}
		}
		c.ident.Close(context.Background())
	}

	f := protocol.EncodeDespawn(protocol.Despawn{EntityID: id})
	s.mu.Lock()
	delete(s.seated, c) // its last save is done
	for _, oc := range s.clients {
		oc.send(msg{data: f})
	}
	s.mu.Unlock()
}

// pending is what a player has coming that is not on their row yet.
type pending struct {
	wear []sim.Wear
	uses []sim.Use
	xp   map[string]int64
	owed []store.Stack
}

// takePending ends c's channel and takes what the sweeps have not paid yet, so
// that the last save here has it: a quick disconnect keeps the shots it fired,
// and a machine XP was collected from will not pay it again (issue #163).
// Under s.mu.
func (s *Server) takePending(c *client, reason string) pending {
	_, owed := s.cancelChannel(c, reason)
	p := pending{c.wearPending, c.usesPending, c.xpPending, owed}
	c.wearPending, c.usesPending, c.xpPending = nil, nil, nil
	return p
}

// credit puts p on c's row. No lock held.
func (c *client) credit(p pending) {
	if len(p.wear) > 0 || len(p.uses) > 0 || p.owed != nil {
		c.ident.Mutate(func(row *store.Player) {
			for _, w := range p.wear {
				sim.WearUID(row, w.UID, w.Amount)
			}
			for _, u := range p.uses {
				sim.UseUID(row, u.UID, u.N, u.Per)
			}
			if p.owed != nil {
				sim.ReturnStacks(row, p.owed, c.srv.reg) // a craft cut short
			}
		})
	}
	c.creditXP(func() map[string]int64 { return p.xp })
	c.srv.saveStanding(c, true)
}

// poseOf copies the requester's position, look, eye height and whether it swims under s.mu: the tick
// writes both in sim.Step while holding it, and a cmd runs on the socket's
// read goroutine (a -race find, 2026-10-06).
func (s *Server) poseOf(c *client) (pos, look sim.Vec, eye float64, swims bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	return c.entity.State.Pos, c.lookDir(), c.entity.State.EyeHeight(), c.seat == 0 && c.entity.State.Swims()
}

// doCmd builds the requester's server-truth cmdWorld and runs their cmd
// through handleCmd (docs/tasks/phase2-wave2.md "W2-14"). It snapshots the
// identity's player row, hands handleCmd a pointer to the copy (safe: the
// copy is only ever touched by this connection's own reader goroutine), and
// writes any mutation back — the same read/mutate/write-back shape
// identity.go's Mutate doc comment calls for.
func (s *Server) doCmd(c *client, req protocol.Cmd) protocol.CmdResult {
	// Before anything else, so that no opcode is without it. Chat has a bucket
	// of its own (chat.go).
	if req.Opcode != protocol.OpChat && !c.rate.Allow(time.Now()) {
		return protocol.CmdResult{Seq: req.Seq, Opcode: req.Opcode, Status: protocol.StatusRateLimited}
	}
	// Party ops read and write OTHER clients, which cmdWorld's one-player
	// view cannot; they take s.mu themselves and never touch the identity.
	if res, refused := s.draggingRefusal(c, req); refused {
		return res
	}
	if res, refused := s.downedRefusal(c, req); refused {
		return res // a downed or dead body uses no items and touches nothing
	}
	switch req.Opcode {
	case protocol.OpPartyInvite, protocol.OpPartyRespond, protocol.OpPartyLeave:
		return s.partyCmd(c, req)
	case protocol.OpMissionList, protocol.OpMissionAccept,
		protocol.OpMissionAbandon, protocol.OpMissionTurnin,
		protocol.OpMissionShare:
		return s.missionCmd(c, req)
	case protocol.OpMarket:
		return s.marketCmd(c, req)
	case protocol.OpSkills:
		return s.skillsCmd(c, req)
	case protocol.OpWield:
		return s.wieldCmd(c, req)
	case protocol.OpDraw, protocol.OpRespawnAt:
		return s.warPlaceCmd(c, req)
	case protocol.OpPledge:
		return s.pledgeCmd(c, req)
	case protocol.OpChat:
		return s.chatCmd(c, req)
	case protocol.OpRevive, protocol.OpExecute, protocol.OpGiveUp:
		return s.softDeathCmd(c, req)
	}
	if (req.Opcode == protocol.OpDrop || req.Opcode == protocol.OpPlace) && s.noGround(c) {
		return protocol.CmdResult{Seq: req.Seq, Opcode: req.Opcode, Status: protocol.StatusRefused,
			Data: encodeJSON(map[string]string{"reason": "no_ground"})}
	}
	switch req.Opcode {
	case protocol.OpVehicleFetch, protocol.OpVehicleStore:
		return s.portCmd(c, req)
	case protocol.OpVehicleLock:
		return s.lockCmd(c, req)
	case protocol.OpVehicleBreach:
		return s.breachCmd(c, req)
	case protocol.OpEmote:
		return s.emoteCmd(c, req)
	case protocol.OpGrab, protocol.OpLetGo:
		return s.dragCmd(c, req)
	}
	pos, look, eye, swims := s.poseOf(c)
	var result protocol.CmdResult
	var before, after string
	var inHand, nowInHand store.Stack
	var wornBefore, wornAfter map[string]string
	var creditsBefore, creditsAfter int64
	c.ident.Mutate(func(p *store.Player) {
		creditsBefore = p.Credits
		inHand = heldItem(p.Equipped, c.wieldMelee.Load())
		before = lookOf(inHand)
		wornBefore = wornOf(p.Equipped)
		prior, priorForge := p.BenchOrder, p.ForgeOrder
		var beforeCraft store.Player
		var collected []store.BenchOrder
		if req.Opcode == protocol.OpCraft {
			beforeCraft = p.Clone()
		}
		result = handleCmd(time.Now(), req, cmdWorld{
			Collected: func(orders []store.BenchOrder) { collected = orders },
			BenchBonus: func(skill string) int {
				s.mu.Lock()
				defer s.mu.Unlock()
				if s.rng.Float64() < kindBonus(s.reg, p, skill, "craft_extra") {
					return 1
				}
				return 0
			},
			Player:  p,
			Reg:     s.reg,
			Pos:     pos,
			Up:      terrain.Normalize(pos),
			Look:    look,
			Eye:     eye,
			Swims:   swims,
			FindNPC: s.findNPC,
			Throw: func(item string, t defs.Throw) {
				s.mu.Lock()
				defer s.mu.Unlock()
				s.throwLocked(c, item, t, c.lookDir())
			},
			FindNode: s.findNode,
			Loot: func(request lootRequest, receipt map[string]int) (int, []store.Stack, string) {
				s.mu.Lock()
				defer s.mu.Unlock()
				return s.lootLocked(c, p, request, receipt)
			},
			Ent: c.entity,
			EntLock: func(f func()) {
				s.mu.Lock()
				defer s.mu.Unlock()
				f()
			},
			Tick: func() uint32 { return s.tickNo }, // under EntLock

			Busy: func() bool {
				s.mu.Lock()
				defer s.mu.Unlock()
				return s.channelling(c)
			},
			Gather: func(node uint32, ticks int, hand bool) bool {
				s.mu.Lock()
				defer s.mu.Unlock()
				ok := s.startGather(c, node, ticks, hand)
				if ok && !hand {
					c.gather.tool = p.Equipped["tool"].Item
				}
				return ok
			},
			Craft: func(at uint32, r defs.Recipe, qty, ticks int, pick sim.Pick, taken []store.Stack) bool {
				s.mu.Lock()
				defer s.mu.Unlock()
				return s.startCraft(c, at, r, qty, ticks, pick, taken)
			},
			OwnsMany: func() bool {
				s.mu.Lock()
				defer s.mu.Unlock()
				return s.ownsMany(c)
			},
			// Inside Mutate: a cancelled unit's inputs go straight back to
			// p, so the cmd's reply already shows them.
			CancelGather: func() bool {
				s.mu.Lock()
				ok, r := s.cancelChannel(c, "cancel")
				s.mu.Unlock()
				if r != nil {
					sim.ReturnStacks(p, r, s.reg)
				}
				return ok
			},
			Rand: func() float64 {
				s.mu.Lock()
				defer s.mu.Unlock()
				return s.rng.Float64()
			},
			Buyback: func() []buybackEntry {
				s.mu.Lock()
				defer s.mu.Unlock()
				return append([]buybackEntry(nil), c.buyback...)
			},
			PushBuyback: func(e buybackEntry) {
				s.mu.Lock()
				defer s.mu.Unlock()
				c.pushBuyback(e)
			},
			PopBuyback: func(item string, uid int64) (buybackEntry, bool) {
				s.mu.Lock()
				defer s.mu.Unlock()
				return c.popBuyback(item, uid)
			},
			Vitals: func() (int, bool) {
				s.mu.Lock()
				defer s.mu.Unlock()
				return c.vitals.Health, c.vitals.DeadTicks > 0
			},
			Heal: func(n int) int {
				s.mu.Lock()
				defer s.mu.Unlock()
				c.vitals.Health += n
				if c.vitals.Health > sim.PlayerMaxHealth {
					c.vitals.Health = sim.PlayerMaxHealth
				}
				c.entity.Health = c.vitals.Health
				return c.vitals.Health
			},
			CoolingFor: func(item string) float64 {
				s.mu.Lock()
				defer s.mu.Unlock()
				return c.coolingFor(item, time.Now())
			},
			StartCooldown: func(item string, secs float64) {
				s.mu.Lock()
				defer s.mu.Unlock()
				if c.cooldowns == nil {
					c.cooldowns = map[string]time.Time{}
				}
				c.cooldowns[item] = time.Now().Add(time.Duration(secs * float64(time.Second)))
			},
			Scan: func(rng float64) []map[string]any {
				s.mu.Lock()
				defer s.mu.Unlock()
				return s.scanLocked(c, rng)
			},
			FindStructure: func(id uint32) (structureInfo, bool) { return s.structureFor(c, id) },
			Place: func(item string, take func() error) (uint32, string) {
				return s.placeStructure(c, item, take)
			},
			ChestMove: func(id uint32, side string, f func(*store.Player) error) ([]store.Stack, error) {
				return s.chestMoveFor(c, id, side, f)
			},
			Machine: func(id uint32, req machineReq) (machineView, error) { return s.machineRequest(c, p, id, req) },
			Daily: func(item string, n, limit int) (int, bool) {
				s.mu.Lock()
				defer s.mu.Unlock()
				return s.dailyTakeLocked(c.ownerKey(), item, n, limit, time.Now())
			},
			DailyBack: func(item string, n int) {
				s.mu.Lock()
				defer s.mu.Unlock()
				s.dailyBackLocked(c.ownerKey(), item, n, time.Now())
			},
			DailyLeft: func(item string, limit int) int {
				s.mu.Lock()
				defer s.mu.Unlock()
				return s.dailyLeftLocked(c.ownerKey(), item, limit, time.Now())
			},
			PickUp:       func(id uint32) string { return s.startPickUp(c, id) },
			Freight:      func(req freightReq) (*freightAnswer, error) { return s.freight(c, p, req) },
			FactionStore: func(req storeReq) (*storeAnswer, error) { return s.factionStore(c, p, req) },
			Deliver: func(id uint32, item string, qty int, take func(string, int) ([]store.Stack, error)) (deliverResult, error) {
				return s.deliver(c, id, item, qty, take)
			},
			Drop: func(st store.Stack) uint32 { return s.dropAhead(c, st) },
		})
		if req.Opcode == protocol.OpCraft && (prior != p.BenchOrder || priorForge != p.ForgeOrder) {
			s.structWriteMu.Lock()
			err := s.writeMoveLocked(c.ident.copyLocked())
			s.structWriteMu.Unlock()
			if err != nil {
				*p = beforeCraft
				result.Status = protocol.StatusRefused
				result.Data = encodeJSON(map[string]string{"reason": "save_failed"})
			} else if len(collected) > 0 {
				s.mu.Lock()
				for _, o := range collected {
					recipe := s.reg.Recipes[o.Recipe]
					awardRecipe(s.reg, recipe, int64(o.Units), c.awardLocked)
				}
				s.mu.Unlock()
			}
		}
		if req.Opcode == protocol.OpDrop && result.Status == protocol.StatusOK {
			// Whoever picks it up saves it too: it must be off this row first (#258).
			s.structWriteMu.Lock()
			s.writeMoveLocked(c.ident.copyLocked())
			s.structWriteMu.Unlock()
		}
		nowInHand = heldItem(p.Equipped, c.wieldMelee.Load())
		after = lookOf(nowInHand)
		wornAfter = wornOf(p.Equipped)
		creditsAfter = p.Credits
	})
	// Commerce trains on credits MOVED at a shop (Phase 11). A buyback only
	// undoes a sale.
	if result.Status == protocol.StatusOK && creditsBefore != creditsAfter &&
		(req.Opcode == protocol.OpShopBuy || req.Opcode == protocol.OpShopSell) {
		if per := s.reg.Awards.CommerceXPPer5cr; per > 0 {
			moved := creditsAfter - creditsBefore
			if moved < 0 {
				moved = -moved
			}
			s.mu.Lock()
			c.awardLocked("commerce", moved/5*per)
			s.mu.Unlock()
		}
	}
	// The primary slot is on no entity row, so a change reaches the other
	// clients only as an `equipped` event (PROTOCOL.md event_id 0x0006).
	// Broadcast outside Mutate: the cmd path takes the identity lock and then
	// s.mu (handleCmd -> findNPC), so taking them the other way round here
	// would invert the order.
	if after != before || inHand.UID != nowInHand.UID {
		s.mu.Lock()
		s.swapped(c, inHand, nowInHand)
		if after != before {
			s.broadcast(equippedFrame(c.entity.ID, after))
		}
		s.mu.Unlock()
	}
	// Armor is visible on the body too (PROTOCOL.md event_id 0x000F): one
	// `worn` event per changed slot, the same way and for the same reason.
	for _, slot := range wornSlots {
		if wornAfter[slot] != wornBefore[slot] {
			f := wornFrame(c.entity.ID, slot, wornAfter[slot])
			s.mu.Lock()
			s.broadcast(f)
			s.mu.Unlock()
		}
	}
	// Phase 30: an equip, a buy or a repair changes armor and weight now,
	// not at the next sweep.
	s.refreshGear(c)
	s.actAfter(c, req, result)
	return result
}

// slotPrimary is the equipment slot the `equipped` event reports. Only the
// slot that is visible in another player's hands goes on the wire.
const slotPrimary = "primary"

// wornSlots are the equipment slots drawn ON the body (GDD "Equipment"), the
// ones the `worn` event reports. Accessories, tools, gadgets and mods are
// not visible and stay off the wire.
var wornSlots = []string{"head", "chest", "legs", "hands", "feet", "back", "under"}

// wornOf is the look of each visible slot of a worn map.
func wornOf(equipped map[string]store.Stack) map[string]string {
	out := make(map[string]string, len(wornSlots))
	for _, slot := range wornSlots {
		out[slot] = lookOf(equipped[slot])
	}
	return out
}

// wornFrame renders the `worn` event: data is "slot=item", item empty when
// the slot was cleared. The slot rides along because a clear has no item to
// look it up from. item is a look (item NUL skin when skinned).
func wornFrame(entityID uint32, slot, item string) []byte {
	return protocol.EncodeEvent(protocol.Event{
		EntityID: entityID,
		EventID:  protocol.EventWorn,
		Data:     []byte(slot + "=" + item),
	})
}

// equippedFrame renders the `equipped` event for a player's primary slot:
// entity_id is the player, data is the item id as UTF-8, empty for "nothing
// equipped" (PROTOCOL.md event_id 0x0006).
func equippedFrame(entityID uint32, item string) []byte {
	return protocol.EncodeEvent(protocol.Event{
		EntityID: entityID,
		EventID:  protocol.EventEquipped,
		Data:     []byte(item),
	})
}

// syncEquipped brings a joining client and the clients already in the world
// into agreement about who is holding what: one `equipped` event per armed
// player replayed to the joiner, and the joiner's own weapon announced to
// everyone else (a reconnecting player arrives already armed, off their
// stored row).
//
// The lock dance is deliberate. Reading an identity takes its mutex, and the
// cmd path already takes that mutex before s.mu, so s.mu is released before
// any Snapshot call and retaken to send.
func (s *Server) syncEquipped(c *client) {
	s.mu.Lock()
	peers := make([]*client, 0, len(s.clients))
	for _, oc := range s.clients {
		if oc != c {
			peers = append(peers, oc)
		}
	}
	s.mu.Unlock()

	frames := make([][]byte, 0, len(peers))
	for _, oc := range peers {
		eq := oc.ident.Snapshot().Equipped
		if item := lookOf(heldItem(eq, oc.wieldMelee.Load())); item != "" {
			frames = append(frames, equippedFrame(oc.entity.ID, item))
		}
		for _, slot := range wornSlots {
			if item := lookOf(eq[slot]); item != "" {
				frames = append(frames, wornFrame(oc.entity.ID, slot, item))
			}
		}
	}
	selfEq := c.ident.Snapshot().Equipped
	self := lookOf(heldItem(selfEq, c.wieldMelee.Load()))

	if len(frames) > 0 {
		c.send(msg{replay: frames}) // up to eight a player: one entry, as in joinPublic
	}
	// The joiner's own armor, to everyone including itself (same reasoning
	// as the weapon below).
	for _, slot := range wornSlots {
		if item := lookOf(selfEq[slot]); item != "" {
			wf := wornFrame(c.entity.ID, slot, item)
			c.send(msg{data: wf})
			s.mu.Lock()
			for _, oc := range peers {
				oc.send(msg{data: wf})
			}
			s.mu.Unlock()
		}
	}
	if self == "" {
		return
	}
	f := equippedFrame(c.entity.ID, self)

	// To the joiner as well as to the peers. A player whose stored row
	// already holds a weapon is told about everyone else's and nothing about
	// their own, so they reconnect with empty hands and no way to find out —
	// re-equipping the same item changes nothing, so it broadcasts nothing
	// either. Every client learns about every armed player, including itself.
	c.send(msg{data: f})

	s.mu.Lock()
	for _, oc := range peers {
		oc.send(msg{data: f})
	}
	s.mu.Unlock()
}

// findNPC looks up a shop NPC's archetype and world position by entity id,
// for cmd.go's inRange/shop rules — cmdWorld.FindNPC.
func (s *Server) findNPC(entityID uint32) (defs.NPC, sim.Vec, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	e := s.world.Ents[entityID]
	if e == nil || e.Kind != sim.EntityKind(protocol.EntityTypeNPC) {
		return defs.NPC{}, sim.Vec{}, false
	}
	// Ent.Def is the archetype id and is set for every placement. Data used to
	// hold it as a bare string, but NPCs now carry *sim.NPCState there, and a
	// type assertion for the old shape fails silently — shop_list then answers
	// StatusNotFound with an empty body, which reads as "the shop is broken"
	// rather than "the lookup changed shape".
	npc, ok := s.reg.NPCs[e.Def]
	if !ok {
		return defs.NPC{}, sim.Vec{}, false
	}
	return npc, sim.Vec(e.Pos), true
}

// findNode looks up a resource node's def, world position and remaining
// yields by entity id — cmdWorld.FindNode (Phase 12).
func (s *Server) findNode(entityID uint32) (defs.Node, sim.Vec, int, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	e := s.world.Ents[entityID]
	if e == nil || e.Kind != sim.EntityKind(protocol.EntityTypeNode) {
		return defs.Node{}, sim.Vec{}, 0, false
	}
	nd, ok := s.reg.Nodes[e.Def]
	if !ok {
		return defs.Node{}, sim.Vec{}, 0, false
	}
	return nd, sim.Vec(e.Pos), e.Health, true
}

// fire resolves one MsgFire request (docs/PROTOCOL.md "fire — shooting"):
// cadence and ammunition are enforced server-side against the shooter's
// equipped weapon and this connection's ephemeral magazine; the rewind is
// bounded by the server's own smoothed RTT/2 (never a client value); a
// resolved shot broadcasts shot_fired always, hit when it lands (death
// follows a tick later from sim.StepTarget's own health check, reused
// rather than duplicated here).
func (s *Server) fire(c *client, f protocol.Fire) {
	if h := c.held(); s.reg.Items[h.Item].Melee != nil {
		m := *s.reg.Items[h.Item].Melee
		m.Damage = sim.ScaleByQuality(m.Damage, h.Quality) // Phase 29
		s.swing(c, f, m, h.UID)
		return
	}
	if k := s.fireLocked(c, f); k != nil {
		// Identity locks are only safe with s.mu released (doCmd's order);
		// the attribution was captured under the lock, the pay happens here.
		s.payKills([]kill{*k})
	}
}

// fireLocked is fire's original body: everything that needs s.mu. It reports
// a kill's attribution so the mission credit can run after release.
func (s *Server) fireLocked(c *client, f protocol.Fire) (k *kill) {
	snap := c.ident.Snapshot()
	// The instance, not the def: swapping one rifle for another is a new
	// magazine (Phase 29).
	primary := fmt.Sprintf("%s#%d", snap.Equipped[slotPrimary].Item, snap.Equipped[slotPrimary].UID)
	wp, ok := sim.WeaponWith(s.reg, &snap)
	if !ok {
		return // nothing equipped, or an unknown item: drop the shot
	}

	s.mu.Lock()
	defer s.mu.Unlock()
	if c.vitals.Downed() || c.vitals.Dead() || c.drags != nil {
		return // Phase 31: a downed body holds no weapon, nor do hands that drag one
	}
	if c.seat == 0 && c.entity.State.HandsBusy() {
		return // a roll or a climb has both hands
	}

	// Seated, only a rover passenger fires: the driver's hands are on the
	// wheel, and a ship's crew is inside a hull.
	eyeHeight := 0.0
	if c.seat != 0 {
		ent, _ := s.vehicleByID(c.seatVehicle)
		if c.seat == 1 || ent == nil || ent.Kind != sim.EntityKind(protocol.EntityTypeVehicle) {
			return
		}
		eyeHeight = sim.SeatEyeAbove(sim.VehicleDef(ent), c.seat)
	}

	tick := s.tickNo
	intervalTicks := uint32(math.Round(wp.FireInterval * sim.TickHz))
	tolerance := uint32(1)
	if c.entity.LastFireTick != 0 {
		minTick := c.entity.LastFireTick + intervalTicks
		if minTick > tolerance {
			minTick -= tolerance
		} else {
			minTick = 0
		}
		if tick < minTick {
			return // too soon: dropped, not queued
		}
	}

	if primary != c.entity.EquippedWeapon {
		c.entity.EquippedWeapon = primary
		c.entity.Magazine, c.entity.Paid = switchMagazine(s.reg, snap.Equipped[slotPrimary], wp), 0
		c.entity.Bloom.Reset() // a weapon switch starts a fresh cone (GDD "Cone of fire")
		c.entity.ReloadUntil = 0
	}
	if c.entity.Magazine <= 0 || tick < c.entity.ReloadUntil || tick < c.entity.SwapUntil {
		return // empty magazine, mid-reload (Phase 32) or mid-swap: dropped
	}

	rewindTicks := c.rewindTicks(tick, f.Seq)
	rewindTick := tick - uint32(rewindTicks)
	// Early-out before spending a round: ResolveShot also needs this sample,
	// but a shot it cannot resolve should not cost the player ammunition.
	// The origin itself comes back on the returned Ray — computing it here as
	// well would be two copies of one rule, free to drift apart.
	if _, _, ok := s.history.At(rewindTick, c.entity.ID); !ok {
		return // no history for this shooter at the rewound tick yet
	}
	dir := sim.Vec{float64(f.Dir[0]), float64(f.Dir[1]), float64(f.Dir[2])}

	c.entity.Magazine--
	c.entity.Paid = min(c.entity.Paid, c.entity.Magazine) // the others go first
	c.entity.LastFireTick = tick
	c.entity.FiringTick = tick

	// Cone of fire (Phase 28, GDD "Cone of fire"): bloom grows per shot and
	// decays lazily from tick numbers; the stance scales it. A seated
	// gunner's stance is 1 — the aim bit is ignored in a seat.
	stanceMult := 1.0
	if c.seat == 0 {
		aiming := false
		if w := c.input.Load(); w != nil {
			aiming = w.ActionMask&protocol.ActionAim != 0
		}
		stanceMult = sim.StanceOf(aiming, c.entity.State).Mult(wp)
	}
	coneDeg := c.entity.Bloom.Shot(wp, tick, stanceMult)
	s.hearShotLocked([3]float64(c.entity.State.Pos), wp.SoundRadius, tick) // Phase 32: NPCs hear it

	shot := sim.Shot{
		Shooter:       c.entity.ID,
		Dir:           [3]float64(dir),
		Tick:          tick,
		RewindTicks:   rewindTicks,
		ConeHalfAngle: coneDeg * math.Pi / 180,
		EyeHeight:     eyeHeight,
		Headshots:     true,
		Protect:       s.protectEnt,
		Bodies:        s.pvpBodies(c), // Phase 31: players, where PvP is on
		Wall:          s.wallAhead,
	}
	// Phase 30: a gun loses 1 durability per ShotsPerWear shots fired,
	// counted on the instance (loop defaults: it survives a reconnect).
	c.use(snap.Equipped[slotPrimary].UID, sim.ShotsPerWear)
	ray, hit, found := sim.ResolveShot(s.world, s.history, shot, wp, s.entityDef, s.rng)

	// Broadcast the ray the SERVER resolved — its rewound origin and its
	// post-spread direction — not the client's aim. The server owns spread, so
	// the client's direction is not where the shot went; drawing it would put
	// every player's tracer along a line that disagrees with the hit markers.
	rayOrigin := sim.Vec(ray.Origin)
	dist := ray.Reach
	if found {
		dist = rayOrigin.Sub(hit.Point).Len()
	}
	s.shotAt(c, rayOrigin, sim.Vec(ray.Dir), dist)
	shotData := make([]byte, 0, 28)
	for i := 0; i < 3; i++ {
		shotData = appendF32(shotData, float32(ray.Origin[i]))
	}
	for i := 0; i < 3; i++ {
		shotData = appendF32(shotData, float32(ray.Dir[i]))
	}
	shotData = appendF32(shotData, float32(dist))
	shotFrame := protocol.EncodeEvent(protocol.Event{
		EntityID: c.entity.ID,
		EventID:  protocol.EventShotFired,
		Data:     shotData,
	})
	for _, oc := range s.clients {
		oc.send(msg{data: shotFrame})
	}

	if found && hit.Body {
		// Phase 31 PvP: the damage is pre-armor and unapplied; the victim's
		// own door applies armor, soft death and the hit event. No XP: a
		// player is not training.
		s.hurtPlayer(hit.Victim, sim.Strike{Damage: hit.Damage, Type: wp.DamageType, Pen: wp.Pen}, hit.Zone, c.entity.ID, hit.Headshot, false)
		return nil
	}
	if found {
		// Phase 28: the trailing u8 flags, bit 0 headshot; Phase 30 adds
		// armored, stopped and the zone (protocol.HitData).
		hitFlags := sim.HitFlags(hit.Headshot, sim.Struck{Zone: hit.Zone, Armored: hit.Armored, Stopped: hit.Stopped})
		hitData := protocol.HitData(c.entity.ID,
			[3]float32{float32(hit.Point[0]), float32(hit.Point[1]), float32(hit.Point[2])},
			uint16(hit.Damage), uint16(hit.HealthAfter), hitFlags)
		hitFrame := protocol.EncodeEvent(protocol.Event{
			EntityID: hit.Victim,
			EventID:  protocol.EventHit,
			Data:     hitData,
		})
		for _, oc := range s.clients {
			oc.send(msg{data: hitFrame})
		}
		c.awardLocked("marksmanship", int64(hit.Damage)*s.reg.Awards.DamageXPPerPoint)
		npc := s.npcOf(hit.Victim)
		if npc != nil {
			c.trainWeapon(s.reg, snap.Equipped[slotPrimary].Item, hit)
		}
		s.provoked(c, npc)
		if hit.HealthAfter == 0 {
			// Phase 31: a humanoid goes down first; the kill (and its XP,
			// loot and credit) lands at death, here or later.
			k = s.npcFell(c, "marksmanship", hit.Victim, hit.Headshot, false, hit.Overkill)
		}
	}
	return k
}

// npcArchetypeOf maps a victim entity id to its archetype id ("npc.grunt"),
// or "" for anything that is not an AI-run NPC. Caller holds s.mu.
func (s *Server) npcArchetypeOf(id uint32) string {
	if n := s.npcOf(id); n != nil {
		return n.arch.ID
	}
	return ""
}

// npcOf finds the AI record behind a world entity id, nil for non-NPCs.
func (s *Server) npcOf(id uint32) *npcAI {
	for _, n := range s.npcAI {
		if n.ent.ID == id {
			return n
		}
	}
	return nil
}

// entityDef is ResolveShot's defOf callback. An NPC's hitbox is its
// archetype's size, not the one "npc" row.
func (s *Server) entityDef(e *sim.Ent) defs.EntityDef {
	if v := sim.VehicleDef(e); v != nil {
		return v.EntityDef(entityDefKind(e.Kind))
	}
	d := s.reg.Entities[entityDefKind(e.Kind)]
	if e.Kind == sim.EntityKind(protocol.EntityTypeNPC) {
		arch := s.reg.NPCs[e.Def]
		d.Hitbox.Radius, d.Hitbox.Height = arch.Radius(), arch.Height()
		d.Headshots = arch.Headshots // humanoid archetypes only (Phase 28)
	}
	return d
}

func appendU32(b []byte, v uint32) []byte { return binary.LittleEndian.AppendUint32(b, v) }

func appendU16(b []byte, v uint16) []byte { return binary.LittleEndian.AppendUint16(b, v) }

func appendF32(b []byte, v float32) []byte {
	return binary.LittleEndian.AppendUint32(b, math.Float32bits(v))
}
