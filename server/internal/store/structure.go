package store

import (
	"context"
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"maps"
	"slices"
	"strings"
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
	return ReadStructures(ctx, s.DB, `TRUE`)
}

// ReadStructures returns the rows where matches (portable SQL with $N for
// args), oldest first, inside a caller's transaction if q is one.
func ReadStructures(ctx context.Context, q Queryer, where string, args ...any) ([]Structure, error) {
	rows, err := q.QueryContext(ctx, `SELECT `+structureColumns+` FROM structure WHERE `+where+` ORDER BY placed_ms, id`, args...)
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
			return nil, fmt.Errorf("store: structure %q has unreadable stacks: %w", LogKey(st.ID), err)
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

// execer is *sql.DB or *sql.Tx.
type execer interface {
	ExecContext(context.Context, string, ...any) (sql.Result, error)
}

// SaveMove writes what one move of items changed, all or nothing (issue
// #258): the storage rows in put, the ones gone in del, and p's bag (nil for
// none). Of p's row it writes what a bag's contents are paid from, and
// nothing else: skills belong to DeleteStructurePaying and the full save, the
// name and looks to the web edit. A p with no row yet, or none any more, is
// skipped: this never creates a character.
func (s *Store) SaveMove(ctx context.Context, put []Structure, del []string, p *Player) error {
	return s.Save(ctx, Move{Put: put, Del: del, Bag: p})
}

// Save is SaveMove for a move with vehicles in it. One that is stale
// (ErrVehicleStale) stops the whole of it.
func (s *Store) Save(ctx context.Context, m Move) error {
	tx, err := s.DB.BeginTx(ctx, nil)
	if err != nil {
		return fmt.Errorf("store: begin: %w", err)
	}
	defer tx.Rollback()
	for i := range m.Put {
		if err := putStructure(ctx, tx, &m.Put[i]); err != nil {
			return err
		}
	}
	for _, id := range m.Del {
		if err := deleteStructure(ctx, tx, id); err != nil {
			return err
		}
	}
	if err := putBag(ctx, tx, m.Bag); err != nil {
		return err
	}
	if err := m.Market.Apply(ctx, tx); err != nil {
		return err
	}
	// Vehicles last and by id, as everywhere (docs/SERVER-MESH.md "The fence").
	type write struct {
		v  *Vehicle
		do func(context.Context, execer, *Vehicle) error
	}
	var ws []write
	for i := range m.Make {
		ws = append(ws, write{&m.Make[i], MakeVehicle})
	}
	for i := range m.Vehicles {
		ws = append(ws, write{&m.Vehicles[i], PutVehicle})
	}
	for i := range m.Drop {
		ws = append(ws, write{&m.Drop[i], DropVehicle})
	}
	slices.SortStableFunc(ws, func(a, b write) int { return strings.Compare(a.v.ID, b.v.ID) })
	for _, w := range ws {
		if err := w.do(ctx, tx, w.v); err != nil {
			return err
		}
	}
	for i := range m.Notes {
		if err := PutNote(ctx, tx, &m.Notes[i]); err != nil {
			return err
		}
	}
	if err := tx.Commit(); err != nil {
		return fmt.Errorf("store: saving a move: %w", err)
	}
	return nil
}

// putBag is SaveMove's part of p's row; nil is nothing to do.
func putBag(ctx context.Context, db execer, p *Player) error {
	if p == nil {
		return nil
	}
	doc, err := EncodePlayer(p)
	if err != nil {
		return err
	}
	if _, err := db.ExecContext(ctx,
		`UPDATE player SET credits = $1, inventory = $2, equipped = $3, missions = $4, updated_ms = $5, bench_order = $7 WHERE token = $6`,
		p.Credits, doc.Inventory, doc.Equipped, doc.Missions, time.Now().UnixMilli(), p.Token, doc.BenchOrder); err != nil {
		return fmt.Errorf("store: saving a bag: %w", err)
	}
	return nil
}

// PutStructure inserts or updates the row for st.ID (one ON CONFLICT
// statement, both engines, as PutPlayer).
func (s *Store) PutStructure(ctx context.Context, st *Structure) error {
	return putStructure(ctx, s.DB, st)
}

func putStructure(ctx context.Context, db execer, st *Structure) error {
	raw, err := EncodeStacks(st.Stacks)
	if err != nil {
		return fmt.Errorf("store: encoding stacks: %w", err)
	}
	planet := st.Planet
	if planet == "" {
		planet = DefaultPlanet
	}
	_, err = db.ExecContext(ctx,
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
	return deleteStructure(ctx, s.DB, id)
}

func deleteStructure(ctx context.Context, db execer, id string) error {
	if _, err := db.ExecContext(ctx, `DELETE FROM structure WHERE id = $1`, id); err != nil {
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
// without a row (a deleted character, a tokenless session) is skipped. bag,
// if any, is the character who picked it up: the item reaches their row in the
// same transaction (issue #258).
func (s *Store) DeleteStructurePaying(ctx context.Context, id string, owed map[string]map[string]int64, bag *Player) error {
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
	if err := putBag(ctx, tx, bag); err != nil {
		return err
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
