// Storage writes (issue #258): an item that moves between a bag and a chest,
// a bank, a hold, a machine, a building site or the ground is on both sides'
// rows, or on neither. Written apart, a crash in between left it twice, or
// nowhere.
//
// A command holds its identity, takes structWriteMu before the move and keeps
// it until the rows are written, so no other move can come between the two.
package server

import (
	"context"
	"errors"
	"log"
	"strings"

	"space-adventure/server/internal/store"
)

// persistKeys writes every changed storage row, together: a hold by its
// vehicle's id, a bank by its bank key, anything else as a structure. s.mu NOT held.
func (s *Server) persistKeys(keys []string) {
	s.structWriteMu.Lock()
	defer s.structWriteMu.Unlock()
	s.writeMoveLocked(nil, keys...)
}

// persistMove is persistKeys together with c's bag, for a move that has just
// happened outside a command. c's identity and s.mu NOT held.
func (s *Server) persistMove(c *client, keys ...string) {
	row := c.ident.copyRow()
	s.structWriteMu.Lock()
	defer s.structWriteMu.Unlock()
	s.writeMoveLocked(row, keys...)
}

// writeMoveLocked writes keys' current rows, deleting those no longer in the
// world, and row's bag (nil for none) in one transaction. An error is logged
// here. Under structWriteMu, s.mu NOT held.
func (s *Server) writeMoveLocked(row *rowCopy, keys ...string) error {
	if s.store == nil {
		return nil
	}
	keys = s.withWar(keys)
	if s.mesh != nil {
		return s.meshWrite(row, keys, nil)
	}
	var m store.Move
	var vw vehicleWrite
	seen := map[string]bool{"": true}
	s.mu.Lock()
	for _, key := range keys {
		if seen[key] || s.settling[key] != nil {
			continue // issue #163: that row holds the debt until settlePickUp pays it
		}
		seen[key] = true
		if v := s.vehicles[key]; v != nil {
			vw.add(s, v)
		} else if h, ok := s.bankLocked(key); ok {
			if h != nil {
				m.Put = append(m.Put, store.Structure{ID: h.Key, Owner: h.Owner, Item: h.Item,
					Stacks: append([]store.Stack{}, h.Stacks...), Planet: s.reg.Planet.ID})
			}
		} else if st, live := s.structureRowLocked(key); live {
			m.Put = append(m.Put, st)
		} else {
			m.Del = append(m.Del, key)
		}
	}
	s.mu.Unlock()
	bag, done := row.begin()
	defer done()
	m.Bag, m.Make, m.Vehicles, m.Drop, m.Notes = bag, vw.mk, vw.put, vw.drop, vw.notes
	if len(m.Put) == 0 && len(m.Del) == 0 && bag == nil && len(vw.of) == 0 {
		return nil
	}
	ctx, cancel := context.WithTimeout(context.Background(), storeTimeout)
	defer cancel()
	err := s.store.Save(ctx, m)
	for range 2 {
		if !errors.Is(err, store.ErrVehicleStale) {
			break
		}
		// Its owner was deleted, which counts as a write of the row.
		vw.done(s, err)
		vw = vehicleWrite{}
		s.mu.Lock()
		for _, key := range keys {
			if v := s.vehicles[key]; v != nil {
				vw.add(s, v)
			}
		}
		s.mu.Unlock()
		m.Make, m.Vehicles, m.Drop, m.Notes = vw.mk, vw.put, vw.drop, vw.notes
		err = s.store.Save(ctx, m)
	}
	vw.done(s, err)
	if err != nil {
		shown := make([]string, len(keys))
		for i, key := range keys {
			shown[i] = store.LogKey(key)
		}
		log.Printf("storage: persisting %q: %v", shown, err)
		return err
	}
	row.wrote()
	return nil
}

// begin takes the row's write lock and returns what to write: nil when there
// is nothing to save, the session has ended (its final save has the bag) or a
// newer copy is already written. done releases it; call wrote before, once
// the store has committed. A nil row is fine.
func (r *rowCopy) begin() (bag *store.Player, done func()) {
	if r == nil || r.id.st == nil {
		return nil, func() {}
	}
	r.id.putMu.Lock()
	if r.id.closed || r.rev < r.id.written {
		return nil, r.id.putMu.Unlock
	}
	return &r.p, r.id.putMu.Unlock
}

func (r *rowCopy) wrote() {
	if r != nil && r.id.st != nil && r.rev > r.id.written {
		r.id.written = r.rev
	}
}

// bankBox is what a character keeps at the terminals. Under s.mu.
type bankBox struct {
	Key    string // the store row id
	Owner  string
	Item   string
	Stacks []store.Stack
}

// bankLocked is key's bank; false when key is none. Under s.mu.
func (s *Server) bankLocked(key string) (*bankBox, bool) {
	return s.banks[key], strings.HasPrefix(key, "bank:")
}
