package store

import (
	"context"
	"database/sql"
	"encoding/json"
	"errors"
)

// Only station possessions belong here. No live character row, position,
// currency, skills or loaded ammunition can be written by SaveTraining.
type Training struct {
	Step     string
	Bag      []Stack
	Held     []Stack
	Equipped bool
	Hits     int
	Reloaded bool
}

func (s *Store) CreateTrainee(ctx context.Context, p *Player) error {
	if p.AccountID == "" || p.Token == "" {
		return errors.New("training requires an owned character")
	}
	tx, err := s.DB.BeginTx(ctx, nil)
	if err != nil {
		return err
	}
	defer tx.Rollback()
	if err = putPlayer(ctx, tx, p, true); err != nil {
		return err
	}
	if _, err = tx.ExecContext(ctx, `INSERT INTO training(token,revision,checkpoint) VALUES($1,0,$2)`, p.Token, `{"Step":"salvage"}`); err != nil {
		return err
	}
	return tx.Commit()
}

func (s *Store) LoadTraining(ctx context.Context, token string) (*Training, int64, error) {
	var raw string
	var rev int64
	err := s.DB.QueryRowContext(ctx, `SELECT checkpoint,revision FROM training WHERE token=$1`, token).Scan(&raw, &rev)
	if errors.Is(err, sql.ErrNoRows) {
		return nil, 0, nil
	}
	if err != nil {
		return nil, 0, err
	}
	var state Training
	if err = json.Unmarshal([]byte(raw), &state); err != nil {
		return nil, 0, err
	}
	return &state, rev, nil
}

// Compare-and-swap fences both an expired session and a deleted character.
func (s *Store) SaveTraining(ctx context.Context, token string, rev int64, state Training) error {
	raw, err := json.Marshal(state)
	if err != nil {
		return err
	}
	r, err := s.DB.ExecContext(ctx, `UPDATE training SET checkpoint=$1,revision=revision+1 WHERE token=$2 AND revision=$3`, string(raw), token, rev)
	if err != nil {
		return err
	}
	n, err := r.RowsAffected()
	if err != nil {
		return err
	}
	if n != 1 {
		return errors.New("training checkpoint superseded")
	}
	return nil
}
