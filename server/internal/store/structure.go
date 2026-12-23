package store

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"maps"
	"slices"
	"time"
)

// Structure is one row of the `structure` table (Phase 23, migration 008):
// a bench, forge or chest a character placed in the world. Owner is the
// character's token; OwnerName is the label the world shows. Pos is the
// world-space position, Yaw the facing in radians about the local up.
// Stacks is a chest's contents (empty for a station).
type Structure struct {
	ID        string
	Owner     string
	OwnerName string
	Item      string
	Pos       [3]float64
	Yaw       float64
	PlacedMs  int64
	Stacks    Stacks
	// Planet (Phase 29) the structure stands on; "" saves as DefaultPlanet.
	Planet string
	// Machine (Phase 33, migration 010) is a production machine's state as
	// the server's JSON ("" for anything else); the store does not read it.
	Machine string
}

// Clone is st with its stacks copied, for a write that leaves the lock.
func (st Structure) Clone() Structure {
	st.Stacks = slices.Clone(st.Stacks)
	return st
}

const structureColumns = `id, owner, owner_name, item, x, y, z, yaw, placed_ms, stacks, planet, machine`

// ListStructures returns every placed structure, oldest first (the server
// loads them all at boot).
func (s *Store) ListStructures(ctx context.Context) ([]Structure, error) {
	rows, err := s.DB.QueryContext(ctx, `SELECT `+structureColumns+` FROM structure ORDER BY placed_ms, id`)
	if err != nil {
		return nil, fmt.Errorf("store: listing structures: %w", err)
	}
	defer rows.Close()
	var out []Structure
	for rows.Next() {
		var st Structure
		var stacks string
		if err := rows.Scan(&st.ID, &st.Owner, &st.OwnerName, &st.Item,
			&st.Pos[0], &st.Pos[1], &st.Pos[2], &st.Yaw, &st.PlacedMs, &stacks, &st.Planet, &st.Machine); err != nil {
			return nil, fmt.Errorf("store: scanning structure: %w", err)
		}
		// Unreadable contents are corrupt, not empty: refusing the boot beats
		// loading an empty chest the next change would save over the real one.
		var err error
		if st.Stacks, err = DecodeStacks([]byte(stacks)); err != nil {
			return nil, fmt.Errorf("store: structure %q has unreadable stacks: %w", st.ID, err)
		}
		if st.Stacks == nil {
			st.Stacks = []Stack{}
		}
		out = append(out, st)
	}
	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("store: listing structures: %w", err)
	}
	return out, nil
}

// PutStructure inserts or updates the row for st.ID (one ON CONFLICT
// statement, both engines, as PutPlayer).
func (s *Store) PutStructure(ctx context.Context, st *Structure) error {
	raw, err := EncodeStacks(st.Stacks)
	if err != nil {
		return fmt.Errorf("store: encoding stacks: %w", err)
	}
	planet := st.Planet
	if planet == "" {
		planet = DefaultPlanet
	}
	_, err = s.DB.ExecContext(ctx,
		`INSERT INTO structure (`+structureColumns+`)
		 VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
		 ON CONFLICT (id) DO UPDATE SET
		   owner = $2, owner_name = $3, item = $4, x = $5, y = $6, z = $7,
		   yaw = $8, placed_ms = $9, stacks = $10, planet = $11, machine = $12`,
		st.ID, st.Owner, st.OwnerName, st.Item, st.Pos[0], st.Pos[1], st.Pos[2],
		st.Yaw, st.PlacedMs, string(raw), planet, st.Machine)
	if err != nil {
		return fmt.Errorf("store: upserting structure: %w", err)
	}
	return nil
}

// DeleteStructure removes one structure. Absent is not an error.
func (s *Store) DeleteStructure(ctx context.Context, id string) error {
	if _, err := s.DB.ExecContext(ctx, `DELETE FROM structure WHERE id = $1`, id); err != nil {
		return fmt.Errorf("store: deleting structure: %w", err)
	}
	return nil
}

// ErrCommitUnknown marks a DeleteStructurePaying whose commit failed: it may
// have landed all the same. Every other error means nothing was written.
var ErrCommitUnknown = errors.New("store: commit outcome unknown")

// DeleteStructurePaying removes one structure and adds owed (token -> skill
// -> XP) to those characters' rows, in one transaction: a machine's debt
// leaves its row exactly when it reaches the queuers' (issue #163). With the
// row already gone it pays nothing, so a repeat is harmless; the caller must
// have stored the row first, or that is a debt dropped, not a repeat. A token
// without a row (a deleted character, a tokenless session) is skipped.
func (s *Store) DeleteStructurePaying(ctx context.Context, id string, owed map[string]map[string]int64) error {
	tx, err := s.DB.BeginTx(ctx, nil)
	if err != nil {
		return fmt.Errorf("store: begin: %w", err)
	}
	defer tx.Rollback()
	res, err := tx.ExecContext(ctx, `DELETE FROM structure WHERE id = $1`, id)
	if err != nil {
		return fmt.Errorf("store: deleting structure: %w", err)
	}
	if n, err := res.RowsAffected(); err != nil {
		return fmt.Errorf("store: deleting structure: %w", err)
	} else if n == 0 {
		return nil // an earlier call paid it
	}
	for _, token := range slices.Sorted(maps.Keys(owed)) { // one lock order
		// The write first: it holds the row on both engines, so the sheet
		// read next is the one the last statement replaces.
		res, err := tx.ExecContext(ctx, `UPDATE player SET updated_ms = $1 WHERE token = $2`, time.Now().UnixMilli(), token)
		if err != nil {
			return fmt.Errorf("store: paying owed xp: %w", err)
		}
		if n, err := res.RowsAffected(); err != nil {
			return fmt.Errorf("store: paying owed xp: %w", err)
		} else if n == 0 {
			continue
		}
		var raw string
		if err := tx.QueryRowContext(ctx, `SELECT skills FROM player WHERE token = $1`, token).Scan(&raw); err != nil {
			return fmt.Errorf("store: paying owed xp: %w", err)
		}
		var sheet SkillsState
		if err := json.Unmarshal([]byte(raw), &sheet); err != nil {
			return fmt.Errorf("store: player has unreadable skills: %w", err)
		}
		if sheet.XP == nil {
			sheet.XP = map[string]int64{}
		}
		for skill, xp := range owed[token] {
			sheet.XP[skill] += xp
		}
		out, err := json.Marshal(sheet)
		if err != nil {
			return fmt.Errorf("store: encoding skills: %w", err)
		}
		if _, err := tx.ExecContext(ctx, `UPDATE player SET skills = $1 WHERE token = $2`, string(out), token); err != nil {
			return fmt.Errorf("store: paying owed xp: %w", err)
		}
	}
	if err := tx.Commit(); err != nil {
		return fmt.Errorf("store: paying owed xp: %w: %w", ErrCommitUnknown, err)
	}
	return nil
}

// DeleteStructuresByOwner removes every structure a character placed.
func (s *Store) DeleteStructuresByOwner(ctx context.Context, token string) error {
	if _, err := s.DB.ExecContext(ctx, `DELETE FROM structure WHERE owner = $1`, token); err != nil {
		return fmt.Errorf("store: deleting structures: %w", err)
	}
	return nil
}
