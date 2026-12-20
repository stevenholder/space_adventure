// Phase 30 cargo holds (docs/GDD.md "Weight and carrying"): an owned rover
// or ship has a hold of its item's `cargo` kg, opened like a chest — the
// same chest_put / chest_take cmds with the vehicle's entity id in
// "structure", the same panel. What is in the hold weighs nothing on you.
//
// Loop polish 2 (2026-12-20): a PUBLIC vehicle (no owner: the spawn rover)
// has a shared hold too, so a new player's first haul needs no dock. Anyone
// may put and take; it is not safe storage (the prompt says so) and lives
// only as long as the server process (key cargo:public:<entity id>).
//
// ponytail: a hold persists as a row of the structure table (id
// "cargo:<owner>:<item>", the vehicle item as its item, no position) rather
// than a table of its own — no migration, and the boot load already reads
// every row. Its own table when holds need a position (Phase 36 wrecks).
package server

import (
	"context"
	"log"
	"slices"
	"strconv"
	"strings"

	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// cargoHold is one vehicle's hold. Under s.mu.
type cargoHold struct {
	Key    string // the store row id
	Owner  string
	Item   string
	Stacks []store.Stack
}

func cargoKey(owner, item string) string { return "cargo:" + owner + ":" + item }

// holdKeyOf is vehicle e's hold row key and owner ("" for a public
// vehicle's shared hold, which is never persisted).
func holdKeyOf(e *sim.Ent, owner, item string) string {
	if owner == "" {
		return "cargo:public:" + strconv.FormatUint(uint64(e.ID), 10)
	}
	return cargoKey(owner, item)
}

// reasonTooHeavy refuses a put that would take a hold past its cargo kg.
const reasonTooHeavy = "too_heavy"

// vehicleItemOf is the vehicle item an owned vehicle entity is ("" for
// none): the lowest item id whose entity is this one's kind.
func (s *Server) vehicleItemOf(e *sim.Ent) string {
	kind := "vehicle"
	if _, ok := e.Data.(*sim.ShipState); ok {
		kind = "ship"
	}
	best := ""
	for id, it := range s.reg.Items {
		if it.Kind == "vehicle" && s.vehicleEntity(id) == kind && (best == "" || id < best) {
			best = id
		}
	}
	return best
}

// holdInfoLocked is structureFor for a vehicle: its hold as a chest. Under
// s.mu.
func (s *Server) holdInfoLocked(c *client, e *sim.Ent) (structureInfo, bool) {
	owner, ok := ownedVehicle(e)
	if !ok {
		return structureInfo{}, false
	}
	item := s.vehicleItemOf(e)
	it, ok := s.reg.Items[item]
	if !ok || it.Cargo <= 0 {
		return structureInfo{}, false
	}
	// A public vehicle's shared hold is everyone's (Mine for all).
	info := structureInfo{Item: it, Pos: sim.Vec(e.Pos), Hold: true, Reach: boardDist,
		Mine: owner == "" || owner == c.ownerKey(), Empty: true}
	if h := s.cargo[holdKeyOf(e, owner, item)]; h != nil {
		info.Empty = len(h.Stacks) == 0
		info.HoldKg = sim.StacksKg(s.reg, h.Stacks)
	}
	for _, m := range s.partyMembers(c) {
		if m != c && m.ownerKey() == owner {
			info.Party = true
		}
	}
	return info, true
}

// holdMoveLocked is chestMove for a vehicle's hold: f runs on its contents,
// the hold is created on first use. Returns the contents after and the row
// key to persist ("" for a session-only owner). Under s.mu.
func (s *Server) holdMoveLocked(e *sim.Ent, f func(chest *store.Player) error) ([]store.Stack, string, error) {
	owner, ok := ownedVehicle(e)
	if !ok {
		return nil, "", errStructureGone
	}
	item := s.vehicleItemOf(e)
	key := holdKeyOf(e, owner, item)
	h := s.cargo[key]
	if h == nil {
		h = &cargoHold{Key: key, Owner: owner, Item: item}
	}
	chest := store.Player{Inventory: slices.Clone(h.Stacks)}
	if err := f(&chest); err != nil {
		return nil, "", err
	}
	h.Stacks = chest.Inventory
	if s.cargo == nil {
		s.cargo = map[string]*cargoHold{}
	}
	s.cargo[key] = h
	if owner == "" || strings.HasPrefix(owner, "session:") {
		key = "" // an ephemeral player's or a public hold lives as long as the process
	}
	return append([]store.Stack{}, h.Stacks...), key, nil
}

// persistHold writes hold key (s.mu NOT held).
func (s *Server) persistHold(key string) {
	if s.store == nil || key == "" {
		return
	}
	s.structWriteMu.Lock()
	defer s.structWriteMu.Unlock()
	s.mu.Lock()
	h := s.cargo[key]
	var row store.Structure
	if h != nil {
		row = store.Structure{ID: h.Key, Owner: h.Owner, Item: h.Item, Stacks: append([]store.Stack{}, h.Stacks...), Planet: s.reg.Planet.ID}
	}
	s.mu.Unlock()
	if h == nil {
		return
	}
	ctx, cancel := context.WithTimeout(context.Background(), storeTimeout)
	defer cancel()
	if err := s.store.PutStructure(ctx, &row); err != nil {
		log.Printf("cargo: persisting %s: %v", key, err)
	}
}

// loadHoldLocked takes a stored hold row at boot (loadStructures). Under
// s.mu.
func (s *Server) loadHoldLocked(r store.Structure) error {
	hold := store.Player{Inventory: r.Stacks}
	if err := sim.Normalize(&hold, s.reg); err != nil {
		return err
	}
	if s.cargo == nil {
		s.cargo = map[string]*cargoHold{}
	}
	s.cargo[r.ID] = &cargoHold{Key: r.ID, Owner: r.Owner, Item: r.Item, Stacks: hold.Inventory}
	return nil
}
