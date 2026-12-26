// Placeable stations (Phase 23, docs/GDD.md "Placeable stations"): a bench,
// forge or chest a character puts down in the world and that stays there
// across restarts. The structure is a world Ent (EntityTypeStructure) whose
// Def is the item id and whose Data is *structureState; the store row
// (store.Structure) carries the same state under a stable key.
//
// Locks: the world side lives under s.mu like every other world ent. A
// store write never happens under s.mu: persistStructure takes
// structWriteMu, reads the CURRENT state under s.mu, and writes it after
// releasing s.mu — so whichever persist runs last writes the latest state,
// however the callers interleave.
package server

import (
	"context"
	"crypto/rand"
	"fmt"
	"log"
	"maps"
	"math"
	"slices"
	"strings"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

const (
	// structureCap is how many structures one character may have placed.
	structureCap = 20 // Phase 33: 5 -> 20, machines included
	// placeReach is how far in front of the body a structure lands.
	placeReach = 2.0
	// placeClear is the free radius a structure needs around its centre,
	// and placeProbe how far out the slope is sampled.
	placeClear = 1.5
	placeProbe = 1.5
	// pickUpSeconds is the pick-up channel; demolishSeconds the same
	// channel on a `demolish` item (a site or a dock, Phase 24), which
	// returns nothing.
	pickUpSeconds   = 1.5
	demolishSeconds = 3.0
	// siteXPDivisor: a finished site pays Construction XP of its bill's
	// value over this (craft.json's xp_divisor).
	siteXPDivisor = 2
	// structureAimHeight is where the interact cone points on a structure.
	structureAimHeight = 0.6
)

// reasonNoRoom refuses a place: the ground is too steep or something is
// in the way.
const reasonNoRoom = "no_room"

// placeSlopeMax is the steepest ground a structure sits on (15°).
var placeSlopeMax = 15 * math.Pi / 180

// placeRule is a place's ground rule: the free radius around the centre,
// how far out the slope is probed, and the steepest slope (radians).
type placeRule struct {
	clear, probe, slopeMax float64
}

// defaultPlaceRule is a bench, forge or chest's.
var defaultPlaceRule = placeRule{placeClear, placeProbe, placeSlopeMax}

// placeRuleFor is item's ground rule: a site's from its footprint (Phase
// 24: clear and probe at footprint/2, its own slope), else the default.
func placeRuleFor(it defs.Item) placeRule {
	if st := it.Site; st != nil {
		return placeRule{st.Footprint / 2, st.Footprint / 2, st.SlopeMax * math.Pi / 180}
	}
	return defaultPlaceRule
}

// builtBySite reports whether id is what some site becomes (a dock): it
// is never placed by hand.
func builtBySite(reg *defs.Registry, id string) bool {
	for _, it := range reg.Items {
		if it.Site != nil && it.Site.Becomes == id {
			return true
		}
	}
	return false
}

// siteFamily reports whether id is a site or what one becomes: these do
// not count toward structureCap, and a character has one of them at most.
func siteFamily(reg *defs.Registry, id string) bool {
	return reg.Items[id].Site != nil || builtBySite(reg, id)
}

// siteDelivered is how much of item stacks holds (a site's delivered
// bill: one stack per line).
func siteDelivered(stacks []store.Stack, item string) int {
	n := 0
	for _, st := range stacks {
		if st.Item == item {
			n += st.Qty
		}
	}
	return n
}

// siteRemaining is every bill line's remaining count, zeros included, in
// bill order.
func siteRemaining(site *defs.Site, stacks []store.Stack) []defs.ItemQty {
	out := make([]defs.ItemQty, 0, len(site.Bill))
	for _, q := range site.Bill {
		out = append(out, defs.ItemQty{Item: q.Item, Qty: max(0, q.Qty-siteDelivered(stacks, q.Item))})
	}
	return out
}

// sitePct is a site's completion, 0..100: floor of delivered over needed
// units across every line (each line's delivered capped at its need).
func sitePct(site *defs.Site, stacks []store.Stack) int {
	need, have := 0, 0
	for _, q := range site.Bill {
		need += q.Qty
		have += min(q.Qty, siteDelivered(stacks, q.Item))
	}
	if need <= 0 {
		return 100
	}
	return have * 100 / need
}

// structureState is a placed structure's server state (Ent.Data).
type structureState struct {
	Key       string // the store row id, stable across restarts
	Owner     string // the owning character's token
	OwnerName string
	Yaw       float64
	PlacedMs  int64
	Stacks    []store.Stack // a chest's contents; nil for a station
	// Bag (Phase 31) is a dead body's dropped bag: no owner, anyone takes,
	// nobody puts, gone at ExpiresTick or when emptied; never persisted.
	Bag         bool
	ExpiresTick uint32
	// Machine (Phase 33) is a production machine's buffers, queue and
	// links (machines.go); nil for anything else.
	Machine *machineState
}

// pickUpState is one player's running pick-up channel. Zero = none.
type pickUpState struct {
	structure uint32
	ticks     int
	from      [3]float64
	pending   bool // finished; drainPickUps lands it
	// stored is the machine state storePickUp last wrote, debt and all.
	stored string
}

// structureInfo is what a cmd learns about a structure (cmdWorld).
type structureInfo struct {
	Item  defs.Item
	Pos   sim.Vec
	Mine  bool // the requester placed it
	Party bool // its owner is online in the requester's party
	Empty bool // no chest contents
	// Hold (Phase 30) is a vehicle's cargo hold opened like a chest: its
	// Item is the vehicle item, Reach replaces the 3 m interact check
	// (board_dist: a hull is bigger than a chest).
	Hold   bool
	Reach  float64
	HoldKg float64 // what the hold carries now
	Shut   string  // why the hold does not open, "" when it does
	// Phase 31: Bag is a dropped bag (anyone takes, put is wrong_station);
	// Bank is a bank terminal opening the requester's own bank, Slots its
	// size (0 = the bag's InvSlots).
	Bag   bool
	Bank  bool
	Slots int
}

// inReach is the chest panel's range rule: a hold within its Reach of the
// body, anything else the 3 m interact check.
func inReach(w cmdWorld, st structureInfo) bool {
	if st.Reach > 0 {
		return st.Pos.Sub(w.Pos).Len() <= st.Reach
	}
	return inRangeAt(w, st.Pos, structureAimHeight)
}

// errStructureGone is a structure that vanished between lookup and use.
var errStructureGone = sim.RefusalError{Reason: "not_found"}

func isStructure(e *sim.Ent) bool {
	return e != nil && e.Kind == sim.EntityKind(protocol.EntityTypeStructure)
}

func structureOf(e *sim.Ent) *structureState {
	if !isStructure(e) {
		return nil
	}
	st, _ := e.Data.(*structureState)
	return st
}

// spawnData is a world ent's spawn row data: the def, and for a structure
// NUL and the owner's name (PROTOCOL "spawn").
func spawnData(e *sim.Ent) []byte {
	if st, ok := e.Data.(*sim.LootState); ok && st.Corpse != "" {
		return []byte(fmt.Sprintf("%s\x00%s\x00%d", e.Def, st.Corpse, st.Source))
	}
	if st := structureOf(e); st != nil {
		return []byte(e.Def + "\x00" + st.OwnerName)
	}
	// A vehicle's names its owner like a structure's (`vehicle.rover\0Kade`);
	// nobody's stays bare, and a public one says so (`ship.v1\0\0loaner`).
	if v, ok := e.Data.(sim.Seater); ok {
		switch b := v.Bank(); {
		case b.Public != "":
			return []byte(e.Def + "\x00\x00" + b.Public)
		case b.Name != "":
			return []byte(e.Def + "\x00" + b.Name)
		}
	}
	return []byte(e.Def)
}

// structureCollider is a placed structure's box, from its item's asset.
func (s *Server) structureCollider(e *sim.Ent) (protocol.Collider, bool) {
	if st := structureOf(e); st != nil && st.Bag {
		return protocol.Collider{}, false // Phase 31: a dropped bag is walked over
	}
	return sim.PropCollider(protocol.Prop{
		Asset: s.reg.Items[e.Def].Asset,
		Pos:   v3f32(e.Pos),
		Quat:  v4f32(e.Quat),
		Scale: 1,
	})
}

// yawBasis is the tangent frame yaw is measured in at up: 0 along world +Z
// flattened onto the ground (world +X where +Z is the up axis), positive
// toward up × ref.
func yawBasis(up sim.Vec) (ref, right sim.Vec) {
	ref = up.Scale(-up[2]).Add(sim.Vec{0, 0, 1})
	if ref.Len() < 1e-6 {
		ref = up.Scale(-up[0]).Add(sim.Vec{1, 0, 0})
	}
	ref = terrain.Normalize(ref)
	return ref, terrain.Cross(up, ref)
}

func yawOf(fwd, up sim.Vec) float64 {
	ref, right := yawBasis(up)
	return math.Atan2(fwd.Dot(right), fwd.Dot(ref))
}

func yawForward(yaw float64, up sim.Vec) sim.Vec {
	ref, right := yawBasis(up)
	return ref.Scale(math.Cos(yaw)).Add(right.Scale(math.Sin(yaw)))
}

// newStructureEnt builds the world ent for a structure at pos facing yaw.
func (s *Server) newStructureEnt(item string, pos sim.Vec, st *structureState) *sim.Ent {
	up := terrain.Normalize(pos)
	return &sim.Ent{
		ID:   s.nextWorldID(),
		Kind: sim.EntityKind(protocol.EntityTypeStructure),
		Pos:  [3]float64(pos),
		Quat: quatFromForward([3]float64(yawForward(st.Yaw, up)), [3]float64(pos)),
		Def:  item,
		Data: st,
	}
}

// loadStructures puts every stored structure back into the world (SetStore,
// before serving). A row naming an item that is no longer a structure is
// skipped with a log line, not loaded as something else.
func (s *Server) loadStructures(ctx context.Context) error {
	rows, err := s.storedStructures(ctx)
	if err != nil {
		return err
	}
	var migrated []string
	s.mu.Lock()
	for _, r := range rows {
		changed, err := s.loadRowLocked(r)
		if err != nil {
			s.mu.Unlock()
			return err
		}
		if changed {
			migrated = append(migrated, r.ID)
		}
	}
	s.syncWorldEnts()
	s.mu.Unlock()
	if len(rows) > 0 {
		log.Printf("structures: loaded %d", len(rows))
	}
	// A migrated chest is written back now, so its new uids are the ones
	// the next boot reads.
	for _, key := range migrated {
		s.persistStructure(key)
	}
	return nil
}

// storedStructures is what this server loads: the buildings of its planet and
// every bank, which belongs to a character and not to a planet. Rows of another
// planet stay in the database untouched. On a mesh host it is its place's
// buildings (a bank comes with its character).
func (s *Server) storedStructures(ctx context.Context) ([]store.Structure, error) {
	if s.mesh != nil {
		return s.mesh.host.Buildings(ctx, s.mesh.place)
	}
	return store.ReadStructures(ctx, s.store.DB, `planet = $1 OR id LIKE 'bank:%'`, s.Place())
}

// loadRowLocked puts one stored row into the world; true when an older
// chest's stacks became instances. Under s.mu.
func (s *Server) loadRowLocked(r store.Structure) (migrated bool, err error) {
	if strings.HasPrefix(r.ID, "bank:") { // Phase 31: a character's bank
		if err := s.loadBankLocked(r); err != nil {
			return false, fmt.Errorf("structures: bank %s: %w", store.LogKey(r.ID), err)
		}
		return false, nil
	}
	if strings.HasPrefix(r.ID, "war:") {
		if err := s.loadWarLocked(r); err != nil {
			return false, fmt.Errorf("war: %w", err)
		}
		return false, nil
	}
	it, ok := s.reg.Items[r.Item]
	if !ok || it.Kind != "structure" {
		log.Printf("structures: skipping %s: %q is not a structure item", store.LogKey(r.ID), r.Item)
		return false, nil
	}
	st := &structureState{Key: r.ID, Owner: r.Owner, OwnerName: r.OwnerName,
		Yaw: r.Yaw, PlacedMs: r.PlacedMs}
	if it.Station == "" {
		// Phase 29: an older chest's stacks become instances on load.
		chest := store.Player{Inventory: r.Stacks}
		if err := sim.Normalize(&chest, s.reg); err != nil {
			return false, fmt.Errorf("structures: migrating %s: %w", store.LogKey(r.ID), err)
		}
		migrated = !slices.Equal(chest.Inventory, r.Stacks)
		st.Stacks = chest.Inventory
	}
	if it.Machine != nil {
		m, err := s.decodeMachine(r.Machine)
		if err != nil {
			return false, fmt.Errorf("structures: machine %s: %w", store.LogKey(r.ID), err)
		}
		st.Machine = m
	}
	if s.sunk(r.Pos) {
		r.Pos, migrated = s.above(r.Pos), true
	}
	e := s.newStructureEnt(r.Item, sim.Vec(r.Pos), st)
	// Phase 24: a half-built site's row health is its percent.
	if it.Site != nil {
		e.Health = sitePct(it.Site, st.Stacks)
	}
	s.world.Add(e)
	return migrated, nil
}

// structureRowLocked is key's current store row; false once it left the
// world. Under s.mu.
func (s *Server) structureRowLocked(key string) (store.Structure, bool) {
	if s.war != nil && key == s.warKey() {
		return s.warRowLocked(), true
	}
	for _, e := range s.world.Ents {
		if st := structureOf(e); st != nil && st.Key == key {
			return store.Structure{ID: st.Key, Owner: st.Owner, OwnerName: st.OwnerName, Item: e.Def,
				Pos: e.Pos, Yaw: st.Yaw, PlacedMs: st.PlacedMs, Stacks: append([]store.Stack{}, st.Stacks...),
				Planet: s.reg.Planet.ID, Machine: encodeMachine(st.Machine)}, true
		}
	}
	return store.Structure{}, false
}

// persistStructure writes key's current state, or deletes its row when it
// is no longer in the world. Returns the row as read before and the store's
// error, already logged. Called with s.mu NOT held.
func (s *Server) persistStructure(key string) (store.Structure, error) {
	if s.store == nil || key == "" {
		return store.Structure{}, nil
	}
	s.structWriteMu.Lock()
	defer s.structWriteMu.Unlock()
	s.mu.Lock()
	row, _ := s.structureRowLocked(key)
	s.mu.Unlock()
	return row, s.writeMoveLocked(nil, key)
}

// removeOwnedStructures takes every structure the tokens own out of the
// world and the store (Kick: the character is gone). Called with s.mu NOT
// held.
func (s *Server) removeOwnedStructures(want map[string]bool) {
	s.mu.Lock()
	for _, e := range s.world.Ents {
		if st := structureOf(e); st != nil && want[st.Owner] {
			s.world.Remove(e.ID)
		}
	}
	s.mu.Unlock()
	if s.store == nil {
		return
	}
	s.structWriteMu.Lock()
	defer s.structWriteMu.Unlock()
	ctx, cancel := context.WithTimeout(context.Background(), storeTimeout)
	defer cancel()
	for t := range want {
		if err := s.store.DeleteStructuresByOwner(ctx, t); err != nil {
			log.Printf("structures: deleting for a kicked owner: %v", err)
		}
	}
}

// removeLostStructures takes away what characters that are no more have built
// here (#308). The site runs on every mesh host, and its delete reaches the
// world of its own host and the rows only; a row written after the delete, by a
// party member at the chest for instance, goes with the rest. No lock held.
func (s *Server) removeLostStructures(ctx context.Context) error {
	s.mu.Lock()
	lost := map[string]bool{}
	for _, e := range s.world.Ents {
		if st := structureOf(e); st != nil && st.Owner != "" {
			lost[st.Owner] = true
		}
	}
	for _, c := range s.clients {
		if c.ident != nil {
			delete(lost, c.ident.token) // meshCheck ends the session first
		}
	}
	s.mu.Unlock()
	ctx, cancel := context.WithTimeout(ctx, storeTimeout)
	defer cancel()
	have, err := s.store.Tokens(ctx, slices.Collect(maps.Keys(lost)))
	if err != nil {
		return err
	}
	for token := range have {
		delete(lost, token)
	}
	if len(lost) > 0 {
		log.Printf("structures: removing those of %d deleted character(s)", len(lost))
		s.removeOwnedStructures(lost)
	}
	return nil
}

// structureFor resolves id for requester c — cmdWorld.FindStructure.
func (s *Server) structureFor(c *client, id uint32) (structureInfo, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	e := s.world.Ents[id]
	st := structureOf(e)
	if st == nil {
		if s.isBank(e) {
			return s.bankInfoLocked(c, e), true // Phase 31: your own bank
		}
		if e != nil {
			return s.holdInfo(c, e) // Phase 30: a vehicle's cargo hold
		}
		return structureInfo{}, false
	}
	it, ok := s.reg.Items[e.Def]
	if !ok {
		return structureInfo{}, false
	}
	info := structureInfo{Item: it, Pos: sim.Vec(e.Pos), Empty: len(st.Stacks) == 0 && st.Machine.empty(), Bag: st.Bag}
	if st.Bag {
		info.Reach = interactDist // it lies on the ground: reach, not the aim cone at 0.6 m
	}
	tok := ""
	if c.ident != nil {
		tok = c.ident.token
	}
	info.Mine = tok != "" && tok == st.Owner
	for _, m := range s.partyMembers(c) {
		if m != c && m.ident != nil && m.ident.token != "" && m.ident.token == st.Owner {
			info.Party = true
		}
	}
	return info, true
}

// placeStructure puts item down in front of c: the cap, the ground and the
// clearance, then take (the bag's unit), then the world. Returns the new
// entity id or the refusal. Called with c's identity held and s.mu NOT;
// persists the bag and the structure.
func (s *Server) placeStructure(c *client, item string, take func() error) (uint32, string) {
	s.structWriteMu.Lock()
	defer s.structWriteMu.Unlock()
	s.mu.Lock()
	id, key, reason := s.placeLocked(c, item, take)
	s.mu.Unlock()
	if reason == "" {
		s.writeMoveLocked(c.ident.copyLocked(), key)
	}
	return id, reason
}

func (s *Server) placeLocked(c *client, item string, take func() error) (id uint32, key, reason string) {
	tok := c.ident.token
	it := s.reg.Items[item]
	// The cap counts benches, forges and chests; a site or a dock is its
	// own rule — one of them per character (Phase 24).
	family := siteFamily(s.reg, item)
	n := 0
	for _, e := range s.world.Ents {
		if st := structureOf(e); st != nil && st.Owner == tok {
			if siteFamily(s.reg, e.Def) {
				if family {
					return 0, "", "too_many"
				}
			} else {
				n++
			}
		}
	}
	if !family && n >= structureCap {
		return 0, "", "too_many"
	}
	if c.seat != 0 || c.vitals.DeadTicks > 0 || c.vitals.Downed() {
		return 0, "", reasonNoRoom
	}
	body := c.entity.State.Pos
	up := terrain.Normalize(body)
	f := c.entity.State.Facing
	f = f.Sub(up.Scale(f.Dot(up)))
	if f.Len() < 1e-6 {
		return 0, "", reasonNoRoom
	}
	f = terrain.Normalize(f)
	dir := terrain.Normalize(body.Add(f.Scale(placeReach)))
	target := dir.Scale(s.terrain.SampleRadius(dir))
	if s.terrain.WaterDepth(dir) > sim.SwimDepth || !s.roomForLocked(target, f, placeRuleFor(it), c) {
		return 0, "", reasonNoRoom
	}
	if err := take(); err != nil {
		return 0, "", refusalReason(err)
	}
	st := &structureState{
		Key:       "s_" + rand.Text(), // the world's seeded rng is shared by hosts (SERVER-MESH)
		Owner:     tok,
		OwnerName: c.entity.Name,
		// Faces the placer: its forward points back at the body.
		Yaw:      yawOf(f.Scale(-1), dir),
		PlacedMs: time.Now().UnixMilli(),
	}
	if s.reg.Items[item].Station == "" {
		st.Stacks = []store.Stack{}
	}
	if s.reg.Items[item].Machine != nil {
		st.Machine = &machineState{}
	}
	e := s.newStructureEnt(item, target, st)
	s.world.Add(e)
	return e.ID, st.Key, ""
}

// roomAtLocked is the default place rule: flat ground (≤ 15° at the point
// and 1.5 m out along ±facing and ±right) and nothing within 1.5 m — a
// structure, NPC, node, vehicle or other body by centre (horizontal), a
// wall, rock or solid prop by its surface. Under s.mu.
func (s *Server) roomAtLocked(target, f sim.Vec) bool {
	return s.roomForLocked(target, f, defaultPlaceRule, nil)
}

// roomForLocked is the place rule with r's radius, probe and slope; self
// (the placer, may be nil) is not an obstacle — a site's 3 m clearance
// reaches past the body that stands 2 m from its centre. Under s.mu.
func (s *Server) roomForLocked(target, f sim.Vec, r placeRule, self *client) bool {
	up := terrain.Normalize(target)
	right := terrain.Cross(up, f)
	for _, p := range []sim.Vec{target,
		target.Add(f.Scale(r.probe)), target.Sub(f.Scale(r.probe)),
		target.Add(right.Scale(r.probe)), target.Sub(right.Scale(r.probe))} {
		if s.terrain.Slope(terrain.Normalize(p)) > r.slopeMax {
			return false
		}
	}
	near := func(p [3]float64) bool {
		d := sim.Vec(p).Sub(target)
		d = d.Sub(up.Scale(d.Dot(up)))
		return d.Len() < r.clear
	}
	for _, e := range s.world.Ents {
		switch uint16(e.Kind) {
		case protocol.EntityTypeStructure, protocol.EntityTypeNPC, protocol.EntityTypeNode,
			protocol.EntityTypeTarget, protocol.EntityTypeVehicle, protocol.EntityTypeShip:
			if near(e.Pos) {
				return false
			}
		}
	}
	for _, o := range s.clients {
		if o != self && o.entity != nil && o.seat == 0 && near(o.entity.State.Pos) {
			return false
		}
	}
	for _, col := range s.solid {
		if sim.ColliderWithin(target, r.clear, col) {
			return false
		}
	}
	return true
}

// refusalReason is a sim refusal's reason, else a bare "refused".
func refusalReason(err error) string {
	if re, ok := err.(sim.RefusalError); ok {
		return re.Reason
	}
	return "refused"
}

// chestMove runs f on structure id's chest under s.mu — f also moves the
// requester's own bag, which the cmd path already holds — and persists both
// sides together. Returns the chest after. Under structWriteMu and c's
// identity, s.mu NOT held.
func (s *Server) chestMove(c *client, id uint32, side string, f func(chest *store.Player) error) ([]store.Stack, error) {
	s.mu.Lock()
	if m := s.machineOf(s.world.Ents[id]); m != nil && side != "" {
		// Phase 33: a machine's buffer, run to now first so a take sees
		// what has landed.
		e := s.world.Ents[id]
		keys := s.stepMachineLocked(e, m, nowMs())
		buf := &m.In
		if side == "out" {
			buf = &m.Out
		}
		box := store.Player{Inventory: *buf}
		if err := f(&box); err != nil {
			s.mu.Unlock()
			s.writeMoveLocked(nil, keys...)
			return nil, err
		}
		*buf = box.Inventory
		keys = append(keys, s.stepMachineLocked(e, m, nowMs())...) // a put may start a unit
		keys = append(keys, structureOf(e).Key)
		out := append([]store.Stack{}, (*buf)...)
		s.mu.Unlock()
		s.writeMoveLocked(c.ident.copyLocked(), keys...)
		return out, nil
	}
	st := structureOf(s.world.Ents[id])
	if st == nil {
		if e := s.world.Ents[id]; e != nil {
			// Phase 30: a vehicle's cargo hold.
			out, key, err := s.holdMove(c, e, f)
			s.mu.Unlock()
			if err == nil {
				s.writeMoveLocked(c.ident.copyLocked(), key)
			}
			return out, err
		}
		s.mu.Unlock()
		return nil, errStructureGone
	}
	chest := store.Player{Inventory: st.Stacks}
	if err := f(&chest); err != nil {
		s.mu.Unlock()
		return nil, err
	}
	st.Stacks = chest.Inventory
	out := append([]store.Stack{}, st.Stacks...)
	key := st.Key
	if st.Bag && len(st.Stacks) == 0 {
		s.world.Remove(id) // Phase 31: an emptied bag goes at once
		s.syncWorldEnts()
	}
	s.mu.Unlock()
	s.writeMoveLocked(c.ident.copyLocked(), key)
	return out, nil
}

// pickUpSecondsFor is the pick-up channel on item: a demolish is longer.
func pickUpSecondsFor(it defs.Item) float64 {
	if it.Demolish {
		return demolishSeconds
	}
	return pickUpSeconds
}

// startPickUp begins c's pick-up of id, re-checking under the lock what the
// cmd checked: still there, still c's, still empty (a demolish ignores
// what a site holds), no channel running. "" on success. Called with s.mu
// NOT held.
func (s *Server) startPickUp(c *client, id uint32) string {
	s.mu.Lock()
	defer s.mu.Unlock()
	e := s.world.Ents[id]
	st := structureOf(e)
	switch {
	case st == nil:
		return "not_found"
	case c.ident == nil || st.Owner != c.ident.token:
		return "not_yours"
	case (len(st.Stacks) > 0 || !st.Machine.empty()) && !s.reg.Items[e.Def].Demolish:
		return "not_empty"
	case s.channelling(c):
		return "busy"
	}
	c.pickup = pickUpState{structure: id, ticks: int(math.Round(pickUpSecondsFor(s.reg.Items[e.Def]) * sim.TickHz)),
		from: c.entity.State.Pos}
	return ""
}

// endPickUp clears c's pick-up and sends pick_up_end: ok with the bag, or
// the reason. Under s.mu.
func (s *Server) endPickUp(c *client, reason string, inventory store.Stacks) {
	id := c.pickup.structure
	c.pickup = pickUpState{}
	body := map[string]any{"structure": id, "ok": reason == ""}
	if reason == "" {
		body["inventory"] = inventory
	} else {
		body["reason"] = reason
	}
	c.send(msg{data: protocol.EncodeEvent(protocol.Event{
		EntityID: c.entity.ID, EventID: protocol.EventPickUpEnd, Data: encodeJSON(body),
	})})
}

// stepPickUps runs every pick-up one tick: broken (moved, died) ends it, a
// structure gone ends it not_found, a finished one goes to drainPickUps.
// Under s.mu.
func (s *Server) stepPickUps() []*client {
	var due []*client
	for _, c := range s.clients {
		k := &c.pickup
		if c.entity == nil || k.structure == 0 || k.pending {
			continue
		}
		if end := channelBroken(k.from, c.entity.State.Pos, c.vitals.DeadTicks > 0 || c.vitals.Downed()); end != "" {
			s.endPickUp(c, end, nil)
			continue
		}
		if structureOf(s.world.Ents[k.structure]) == nil {
			s.endPickUp(c, "not_found", nil)
			continue
		}
		k.ticks--
		if k.ticks <= 0 {
			k.pending = true
			due = append(due, c)
		}
	}
	return due
}

// drainPickUps lands each finished pick-up: the item into the bag (or
// no_space, the structure stays) — nothing for a demolish (Phase 24) —
// the structure out of the world, the row deleted. Takes the identity, then s.mu — the cmd path's order. Called
// with s.mu NOT held, on the tick goroutine: the store delete runs in the
// background. A machine that still owes XP (its output hauled away, nobody
// back to collect) pays each queuer as it goes (issue #163): storePickUp
// writes the debt and calls back here to land it, then settlePickUp pays.
func (s *Server) drainPickUps(due []*client) {
	for _, c := range due {
		key, id, unstored, owing := "", uint32(0), false, false
		c.ident.Mutate(func(p *store.Player) {
			s.mu.Lock()
			defer s.mu.Unlock()
			k := c.pickup
			if k.structure == 0 || !k.pending {
				return // cancelled since the tick
			}
			e := s.world.Ents[k.structure]
			st := structureOf(e)
			switch {
			case st == nil:
				s.endPickUp(c, "not_found", nil)
				return
			case st.Owner != c.ident.token:
				s.endPickUp(c, "not_yours", nil)
				return
			}
			demolish := s.reg.Items[e.Def].Demolish
			if (len(st.Stacks) > 0 || !st.Machine.empty()) && !demolish {
				s.endPickUp(c, "not_empty", nil) // a party member filled it mid-channel
				return
			}
			owing = st.Machine != nil && len(st.Machine.XPOwed) > 0
			if owing && s.store != nil && k.stored != encodeMachine(st.Machine) {
				key, id, unstored = st.Key, e.ID, true
				return
			}
			if !demolish {
				if err := sim.AddItem(p, e.Def, 1, s.reg); err != nil {
					s.endPickUp(c, refusalReason(err), nil)
					return
				}
			}
			key = st.Key
			if owing {
				if s.settling == nil {
					s.settling = map[string]map[string]map[string]int64{}
				}
				s.settling[key] = st.Machine.XPOwed
			}
			s.world.Remove(e.ID)
			s.endPickUp(c, "", append([]store.Stack{}, p.Inventory...))
		})
		switch {
		case key == "": // refused
		case unstored:
			go s.storePickUp(c, id, key)
		case owing:
			go s.settlePickUp(key, c)
		default:
			go s.persistMove(c, key)
		}
	}
}

// deliverResult is a deliver's outcome: every bill line's remaining count
// (zeros included) and the completion percent after it.
type deliverResult struct {
	Bill []defs.ItemQty
	Pct  int
}

// deliver moves up to qty of item from c's bag into site id's bill
// (Phase 24) and persists it; qty 0 is a peek. take(item, n) moves at most
// n out of the requester's bag — the cmd path's own player row, already
// held — and returns how many it moved (sim refusal not_owned for none).
// Called with c's identity held and s.mu NOT.
func (s *Server) deliver(c *client, id uint32, item string, qty int, take func(item string, n int) ([]store.Stack, error)) (deliverResult, error) {
	s.structWriteMu.Lock()
	defer s.structWriteMu.Unlock()
	s.mu.Lock()
	res, key, err := s.deliverLocked(c, id, item, qty, take)
	s.mu.Unlock()
	if err == nil && key != "" {
		s.writeMoveLocked(c.ident.copyLocked(), key)
	}
	return res, err
}

// deliverLocked is deliver under s.mu. The returned key is set when the
// row changed. On the last unit the site becomes its Becomes in place:
// same entity id, the def swapped, a despawn then a spawn broadcast, the
// bill's Construction XP (Σ value × qty / 2) to c.
func (s *Server) deliverLocked(c *client, id uint32, item string, qty int, take func(item string, n int) ([]store.Stack, error)) (deliverResult, string, error) {
	e := s.world.Ents[id]
	st := structureOf(e)
	if st == nil {
		return deliverResult{}, "", errStructureGone
	}
	site := s.reg.Items[e.Def].Site
	if site == nil {
		return deliverResult{}, "", errStructureGone
	}
	if qty == 0 {
		return deliverResult{Bill: siteRemaining(site, st.Stacks), Pct: sitePct(site, st.Stacks)}, "", nil
	}
	need := -1
	for _, q := range site.Bill {
		if q.Item == item {
			need = q.Qty - siteDelivered(st.Stacks, item)
		}
	}
	if need <= 0 {
		return deliverResult{}, "", sim.RefusalError{Reason: "not_wanted"}
	}
	taken, err := take(item, min(qty, need))
	if err != nil {
		return deliverResult{}, "", err
	}
	// Phase 33: a bill counts units of any grade; each grade keeps its
	// own stack in what the site holds.
	for _, got := range taken {
		merged := false
		for i := range st.Stacks {
			if st.Stacks[i].Item == got.Item && st.Stacks[i].UID == 0 && sim.GradeOf(st.Stacks[i]) == sim.GradeOf(got) {
				st.Stacks[i].Qty += got.Qty
				merged = true
				break
			}
		}
		if !merged {
			st.Stacks = append(st.Stacks, got)
		}
	}
	res := deliverResult{Bill: siteRemaining(site, st.Stacks), Pct: sitePct(site, st.Stacks)}
	e.Health = res.Pct
	if res.Pct >= 100 {
		var xp int64
		for _, q := range site.Bill {
			xp += s.reg.Items[q.Item].Value * int64(q.Qty)
		}
		into := s.reg.Items[site.Becomes]
		e.Def = into.ID
		e.Health = 0
		st.Stacks = nil
		if into.Station == "" {
			st.Stacks = []store.Stack{}
		}
		s.broadcast(protocol.EncodeDespawn(protocol.Despawn{EntityID: e.ID}))
		s.broadcast(protocol.EncodeSpawn(protocol.Spawn{EntityID: e.ID, EntityType: uint16(e.Kind), Data: spawnData(e)}))
		c.awardLocked("construction", xp/siteXPDivisor)
	}
	return res, st.Key, nil
}
