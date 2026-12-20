package store

import (
	"context"
	"fmt"
)

// UIDBlock is how many item uids one ReserveUIDs call hands out (and the
// Postgres sequence's increment, migration 009).
const UIDBlock = 1000

// ReserveUIDs reserves the next UIDBlock item uids and returns the first:
// [start, start+UIDBlock) are this caller's, for ever (Phase 29). Postgres
// draws from item_uid_seq; SQLite bumps the one-row item_uid table in one
// statement (single connection, so no race).
func (s *Store) ReserveUIDs(ctx context.Context) (int64, error) {
	var start int64
	var err error
	if s.Dialect == "postgres" {
		err = s.DB.QueryRowContext(ctx, `SELECT nextval('item_uid_seq')`).Scan(&start)
	} else {
		err = s.DB.QueryRowContext(ctx,
			`UPDATE item_uid SET next = next + $1 WHERE id = 1 RETURNING next - $1`, UIDBlock).Scan(&start)
	}
	if err != nil {
		return 0, fmt.Errorf("store: reserving item uids: %w", err)
	}
	return start, nil
}
