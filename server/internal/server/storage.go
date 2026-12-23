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
	"log"
	"strings"

	"space-adventure/server/internal/store"
)

// persistKeys writes every changed storage row, together: a hold by its cargo
// key, a bank by its bank key, anything else as a structure. s.mu NOT held.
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
	if s.mesh != nil {
		return s.meshWrite(row, keys, nil)
	}
	var put []store.Structure
	var del []string
	seen := map[string]bool{"": true}
	s.mu.Lock()
	for _, key := range keys {
		if seen[key] || s.settling[key] != nil {
			continue // issue #163: that row holds the debt until settlePickUp pays it
		}
		seen[key] = true
		if h, ok := s.holdOrBankLocked(key); ok {
			if h != nil {
				put = append(put, store.Structure{ID: h.Key, Owner: h.Owner, Item: h.Item,
					Stacks: append([]store.Stack{}, h.Stacks...), Planet: s.reg.Planet.ID})
			}
		} else if st, live := s.structureRowLocked(key); live {
			put = append(put, st)
		} else {
			del = append(del, key)
		}
	}
	s.mu.Unlock()
	bag, done := row.begin()
	defer done()
	if len(put) == 0 && len(del) == 0 && bag == nil {
		return nil
	}
	ctx, cancel := context.WithTimeout(context.Background(), storeTimeout)
	defer cancel()
	if err := s.store.SaveMove(ctx, put, del, bag); err != nil {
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

// holdOrBankLocked is key's hold or bank; false when key is neither. Under s.mu.
func (s *Server) holdOrBankLocked(key string) (*cargoHold, bool) {
	switch {
	case strings.HasPrefix(key, "cargo:"):
		return s.cargo[key], true
	case strings.HasPrefix(key, "bank:"):
		return s.banks[key], true
	}
	return nil, false
}
