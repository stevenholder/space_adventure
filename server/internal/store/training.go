package store

import (
	"context"
	"database/sql"
	"encoding/json"
	"errors"
)

// StationPose is local to the private deck, never the public planet.
type StationPose struct {
	X, Z float64
	Aim  [3]float64
}

// SaveTraining cannot write the live character, currency, skills or loaded ammo.
type Training struct {
	Order    *BenchOrder  `json:",omitempty"`
	Pose     *StationPose `json:",omitempty"`
	Step     string
	Salvaged int
	Deployed bool `json:",omitempty"`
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
	if state.Deployed || rev < 0 {
		return errors.New("deployment requires a grant transaction")
	}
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

// DeployTraining consumes one cleared checkpoint and updates the existing owned
// character in the same transaction. Revision -1 is terminal even for stale writers.
// grant must use only the supplied row and in-memory data, never call the store.
func (s *Store) DeployTraining(ctx context.Context, token string, rev int64, step string, grant func(*Player) error) (*Player, error) {
	if rev < 0 || (step != "qualified" && step != "skipped") {
		return nil, errors.New("not cleared")
	}
	tx, err := s.DB.BeginTx(ctx, nil)
	if err != nil {
		return nil, err
	}
	defer tx.Rollback()
	var raw string
	if err = tx.QueryRowContext(ctx, "SELECT checkpoint FROM training WHERE token=$1 AND revision=$2", token, rev).Scan(&raw); err != nil {
		return nil, err
	}
	var before Training
	if json.Unmarshal([]byte(raw), &before) != nil || before.Step != step || before.Deployed {
		return nil, errors.New("invalid clearance")
	}
	receipt, err := json.Marshal(Training{Step: step, Deployed: true})
	if err != nil {
		return nil, err
	}
	r, err := tx.ExecContext(ctx, "UPDATE training SET revision=-1, checkpoint=$1 WHERE token=$2 AND revision=$3", string(receipt), token, rev)
	if err != nil {
		return nil, err
	}
	if n, err := r.RowsAffected(); err != nil || n != 1 {
		return nil, errors.New("clearance changed")
	}
	p, err := scanPlayer(tx.QueryRowContext(ctx, playerSelect+" WHERE token=$1 AND account_id IS NOT NULL", token))
	if err != nil {
		return nil, err
	}
	if err = grant(p); err != nil {
		return nil, err
	}
	inv, err := EncodeStacks(p.Inventory)
	if err != nil {
		return nil, err
	}
	eq, err := encodeEquipped(p.Equipped)
	if err != nil {
		return nil, err
	}
	r, err = tx.ExecContext(ctx, "UPDATE player SET inventory=$1,equipped=$2,pos_x=$3,pos_y=$4,pos_z=$5 WHERE token=$6 AND account_id=$7", string(inv), string(eq), p.Pos[0], p.Pos[1], p.Pos[2], token, p.AccountID)
	if err != nil {
		return nil, err
	}
	if n, err := r.RowsAffected(); err != nil || n != 1 {
		return nil, errors.New("character changed")
	}
	if err = tx.Commit(); err != nil {
		return nil, err
	}
	return p, nil
}
