package store

import (
	"context"
	"crypto/sha256"
	"database/sql"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
)

// Sealed freight (docs/INTERPLANETARY.md "How it moves"). One row a lot says
// who has it, and every change of it leaves a receipt in the same transaction.
// Asking for the same change again gives the first receipt and changes nothing.

var (
	// ErrLotStale: the lot is not at the revision or in the place of who asks.
	ErrLotStale = errors.New("store: the lot has moved on")
	// ErrLotBody: this id was used for something else.
	ErrLotBody = errors.New("store: this id is of another move")
	// ErrLotSplit: a lot cannot be split like that.
	ErrLotSplit = errors.New("store: the lot cannot be split so")
)

// LotSplit is the state of a lot whose children go on in its stead.
const LotSplit = "split"

// Lot is one pallet of a class, or one heavy piece with a serial.
type FreightLot struct {
	ID      string
	Faction string
	Class   string
	Qty     int64
	Serial  string
	Parent  string
	Depot   string
	FreightSpot
	Rev int64
}

// FreightSpot is what a move changes.
type FreightSpot struct {
	Place   string // whose host writes it
	State   string
	Slot    string
	SinceMs int64
	DueMs   int64
	Held    string // why it does not go on
}

// FreightMove asks for To, of a lot that is at Rev.
type FreightMove struct {
	ID   string
	Lot  string
	Rev  int64
	To   FreightSpot
	AtMs int64
}

// FreightReceipt is what a change left behind. Rev is the lot's after it.
type FreightReceipt struct {
	ID    string
	Lot   string
	Rev   int64
	From  string
	To    string
	Place string
	AtMs  int64
}

// lotBody is what was asked, without when: a second try may be later.
func lotBody(parts ...any) string {
	b, _ := json.Marshal(parts) //nolint:errcheck // strings and numbers
	sum := sha256.Sum256(b)
	return hex.EncodeToString(sum[:])
}

// lotReceipt finds the receipt of id; nil if there is none.
func lotReceipt(ctx context.Context, q Queryer, id, body string) (*FreightReceipt, error) {
	r := FreightReceipt{ID: id}
	var was string
	err := q.QueryRowContext(ctx, `SELECT lot, rev, from_state, to_state, place, body, at_ms FROM freight_move WHERE id = $1`, id).
		Scan(&r.Lot, &r.Rev, &r.From, &r.To, &r.Place, &was, &r.AtMs)
	switch {
	case errors.Is(err, sql.ErrNoRows):
		return nil, nil
	case err != nil:
		return nil, fmt.Errorf("store: reading a freight receipt: %w", err)
	case was != body:
		return nil, ErrLotBody
	}
	return &r, nil
}

func putReceipt(ctx context.Context, tx *sql.Tx, faction, body string, r FreightReceipt) error {
	if _, err := tx.ExecContext(ctx, `INSERT INTO freight_move (id, lot, faction, rev, from_state, to_state, place, body, at_ms)
		VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)`, r.ID, r.Lot, faction, r.Rev, r.From, r.To, r.Place, body, r.AtMs); err != nil {
		return fmt.Errorf("store: writing a freight receipt: %w", err)
	}
	return nil
}

// MakeLotIn puts a new lot into the world, once: id is the lot's own.
func MakeLotIn(ctx context.Context, tx *sql.Tx, l FreightLot) (FreightReceipt, error) {
	if l.Qty <= 0 || l.Serial != "" && l.Qty != 1 {
		return FreightReceipt{}, fmt.Errorf("store: lot %q of %d", l.ID, l.Qty)
	}
	id, body := "make:"+l.ID, lotBody(l.Faction, l.Class, l.Qty, l.Serial, l.Parent, l.Depot)
	n, err := changed(tx.ExecContext(ctx, `INSERT INTO freight_lot (id, faction, class, qty, serial, parent, depot, place, state, slot, since_ms, due_ms, held)
		VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13) ON CONFLICT (id) DO NOTHING`,
		l.ID, l.Faction, l.Class, l.Qty, l.Serial, l.Parent, l.Depot, l.Place, l.State, l.Slot, l.SinceMs, l.DueMs, l.Held))
	if err != nil {
		return FreightReceipt{}, fmt.Errorf("store: making a lot: %w", err)
	}
	if n == 0 {
		if r, err := lotReceipt(ctx, tx, id, body); r != nil || err != nil {
			return deref(r), err
		}
		return FreightReceipt{}, ErrLotBody
	}
	r := FreightReceipt{ID: id, Lot: l.ID, Rev: 1, To: l.State, Place: l.Place, AtMs: l.SinceMs}
	return r, putReceipt(ctx, tx, l.Faction, body, r)
}

// MoveLotIn does m for the host that writes place.
func MoveLotIn(ctx context.Context, tx *sql.Tx, place string, m FreightMove) (FreightReceipt, error) {
	if m.To.State == LotSplit {
		return FreightReceipt{}, ErrLotSplit
	}
	body := lotBody(m.Lot, m.Rev, m.To.Place, m.To.State, m.To.Slot, m.To.Held)
	if r, err := lotReceipt(ctx, tx, m.ID, body); r != nil || err != nil {
		return deref(r), err
	}
	faction, from, err := lockLot(ctx, tx, place, m.Lot, m.Rev)
	if errors.Is(err, ErrLotStale) { // or somebody asked for the same at the same moment
		if r, err := lotReceipt(ctx, tx, m.ID, body); r != nil || err != nil {
			return deref(r), err
		}
	}
	if err != nil {
		return FreightReceipt{}, err
	}
	if _, err := tx.ExecContext(ctx, `UPDATE freight_lot SET place = $2, state = $3, slot = $4, since_ms = $5, due_ms = $6, held = $7 WHERE id = $1`,
		m.Lot, m.To.Place, m.To.State, m.To.Slot, m.To.SinceMs, m.To.DueMs, m.To.Held); err != nil {
		return FreightReceipt{}, fmt.Errorf("store: moving a lot: %w", err)
	}
	r := FreightReceipt{ID: m.ID, Lot: m.Lot, Rev: m.Rev + 1, From: from, To: m.To.State, Place: m.To.Place, AtMs: m.AtMs}
	return r, putReceipt(ctx, tx, faction, body, r)
}

// SplitLotIn ends a lot and lets children of these sizes go on where it is.
// They are called after it: C-7.1, C-7.2.
func SplitLotIn(ctx context.Context, tx *sql.Tx, place, id, lot string, rev int64, sizes []int64, nowMs int64) (FreightReceipt, error) {
	body := lotBody("split", lot, rev, sizes)
	if r, err := lotReceipt(ctx, tx, id, body); r != nil || err != nil {
		return deref(r), err
	}
	_, from, err := lockLot(ctx, tx, place, lot, rev)
	if errors.Is(err, ErrLotStale) {
		if r, err := lotReceipt(ctx, tx, id, body); r != nil || err != nil {
			return deref(r), err
		}
	}
	if err != nil {
		return FreightReceipt{}, err
	}
	ls, err := ReadLots(ctx, tx, `id = $1`, lot)
	if err != nil {
		return FreightReceipt{}, err
	}
	whole, sum := ls[0], int64(0)
	for _, n := range sizes {
		if n <= 0 {
			return FreightReceipt{}, ErrLotSplit
		}
		sum += n
	}
	if whole.Serial != "" || len(sizes) < 2 || sum != whole.Qty {
		return FreightReceipt{}, ErrLotSplit
	}
	if _, err := tx.ExecContext(ctx, `UPDATE freight_lot SET state = $2, slot = '', since_ms = $3, due_ms = 0, held = '' WHERE id = $1`, lot, LotSplit, nowMs); err != nil {
		return FreightReceipt{}, fmt.Errorf("store: splitting a lot: %w", err)
	}
	for i, n := range sizes {
		child := whole
		child.ID, child.Parent, child.Qty = fmt.Sprintf("%s.%d", lot, i+1), lot, n
		if _, err := MakeLotIn(ctx, tx, child); err != nil {
			return FreightReceipt{}, err
		}
	}
	r := FreightReceipt{ID: id, Lot: lot, Rev: rev + 1, From: from, To: LotSplit, Place: place, AtMs: nowMs}
	return r, putReceipt(ctx, tx, whole.Faction, body, r)
}

// lockLot raises the revision of a lot that is at rev in place, which also
// holds its row until the transaction ends.
func lockLot(ctx context.Context, tx *sql.Tx, place, lot string, rev int64) (faction, state string, err error) {
	err = tx.QueryRowContext(ctx, `UPDATE freight_lot SET rev = rev + 1 WHERE id = $1 AND rev = $2 AND place = $3 AND state <> $4 RETURNING faction, state`,
		lot, rev, place, LotSplit).Scan(&faction, &state)
	if errors.Is(err, sql.ErrNoRows) {
		return "", "", ErrLotStale
	}
	if err != nil {
		return "", "", fmt.Errorf("store: holding a lot: %w", err)
	}
	return faction, state, nil
}

// ReadLots reads the lots that where picks, the oldest first.
func ReadLots(ctx context.Context, q Queryer, where string, args ...any) ([]FreightLot, error) {
	rows, err := q.QueryContext(ctx, `SELECT id, faction, class, qty, serial, parent, depot, place, state, slot, since_ms, due_ms, held, rev
		FROM freight_lot WHERE `+where+` ORDER BY since_ms, id`, args...)
	if err != nil {
		return nil, fmt.Errorf("store: reading lots: %w", err)
	}
	defer rows.Close()
	var out []FreightLot
	for rows.Next() {
		var l FreightLot
		if err := rows.Scan(&l.ID, &l.Faction, &l.Class, &l.Qty, &l.Serial, &l.Parent, &l.Depot,
			&l.Place, &l.State, &l.Slot, &l.SinceMs, &l.DueMs, &l.Held, &l.Rev); err != nil {
			return nil, fmt.Errorf("store: reading a lot: %w", err)
		}
		out = append(out, l)
	}
	return out, rows.Err()
}

// LotsLeft says when the last lot of a faction left each state.
func LotsLeft(ctx context.Context, q Queryer, faction string) (map[string]int64, error) {
	rows, err := q.QueryContext(ctx, `SELECT from_state, MAX(at_ms) FROM freight_move WHERE faction = $1 AND from_state <> to_state GROUP BY from_state`, faction)
	if err != nil {
		return nil, fmt.Errorf("store: reading freight receipts: %w", err)
	}
	defer rows.Close()
	out := map[string]int64{}
	for rows.Next() {
		var state string
		var at int64
		if err := rows.Scan(&state, &at); err != nil {
			return nil, fmt.Errorf("store: reading a freight receipt: %w", err)
		}
		out[state] = at
	}
	return out, rows.Err()
}

func deref(r *FreightReceipt) FreightReceipt {
	if r == nil {
		return FreightReceipt{}
	}
	return *r
}

func changed(res sql.Result, err error) (int64, error) {
	if err != nil {
		return 0, err
	}
	return res.RowsAffected()
}

// FreightRow is one change to make: exactly one of its parts.
type FreightRow struct {
	Make *FreightLot
	Move *FreightMove
}

// PutFreightIn makes these changes, all or none, for the host that writes place.
func PutFreightIn(ctx context.Context, tx *sql.Tx, place string, rows []FreightRow) ([]FreightReceipt, error) {
	out := make([]FreightReceipt, 0, len(rows))
	for _, row := range rows {
		var r FreightReceipt
		var err error
		if row.Make != nil {
			r, err = MakeLotIn(ctx, tx, *row.Make)
		} else {
			r, err = MoveLotIn(ctx, tx, place, *row.Move)
		}
		if err != nil {
			return nil, err
		}
		out = append(out, r)
	}
	return out, nil
}

// PutFreight is PutFreightIn for a server without the mesh.
func (s *Store) PutFreight(ctx context.Context, place string, rows []FreightRow) (out []FreightReceipt, err error) {
	tx, err := s.DB.BeginTx(ctx, nil)
	if err != nil {
		return nil, fmt.Errorf("store: begin: %w", err)
	}
	defer tx.Rollback() //nolint:errcheck // no-op once committed
	if out, err = PutFreightIn(ctx, tx, place, rows); err != nil {
		return nil, err
	}
	if err := tx.Commit(); err != nil {
		return nil, fmt.Errorf("store: committing freight: %w", err)
	}
	return out, nil
}
