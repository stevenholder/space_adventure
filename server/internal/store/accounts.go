// Phase 7 — accounts and sessions (docs/ROADMAP.md Phase 7); Phase 16
// removed link codes and gave accounts characters.
// Same portable-SQL rules as player.go: $N placeholders, no dialect
// branches, absence is (nil, nil) not an error.

package store

import (
	"context"
	"crypto/rand"
	"database/sql"
	"errors"
	"fmt"
	"time"
)

// Account is one row of `account`. PwHash is the argon2id encoded string —
// hashing lives in the web package; the store never sees a password.
type Account struct {
	ID        string
	Email     string
	PwHash    string
	CreatedMs int64
}

// ErrEmailTaken distinguishes the one constraint violation registration
// cares about from real failures.
var ErrEmailTaken = errors.New("store: email already registered")

func (s *Store) CreateAccount(ctx context.Context, a *Account) error {
	_, err := s.DB.ExecContext(ctx,
		`INSERT INTO account (id, email, pw_hash, created_ms) VALUES ($1, $2, $3, $4)`,
		a.ID, a.Email, a.PwHash, a.CreatedMs)
	if err != nil {
		if isUnique(err) {
			return ErrEmailTaken
		}
		return fmt.Errorf("store: creating account: %w", err)
	}
	return nil
}

func (s *Store) GetAccountByEmail(ctx context.Context, email string) (*Account, error) {
	return s.scanAccount(s.DB.QueryRowContext(ctx,
		`SELECT id, email, pw_hash, created_ms FROM account WHERE email = $1`, email))
}

func (s *Store) GetAccount(ctx context.Context, id string) (*Account, error) {
	return s.scanAccount(s.DB.QueryRowContext(ctx,
		`SELECT id, email, pw_hash, created_ms FROM account WHERE id = $1`, id))
}

func (s *Store) scanAccount(row *sql.Row) (*Account, error) {
	var a Account
	err := row.Scan(&a.ID, &a.Email, &a.PwHash, &a.CreatedMs)
	if errors.Is(err, sql.ErrNoRows) {
		return nil, nil
	}
	if err != nil {
		return nil, fmt.Errorf("store: selecting account: %w", err)
	}
	return &a, nil
}

// SetPassword replaces the hash and drops every session except keep (the
// one that made the change) — C57's "other sessions invalidated".
func (s *Store) SetPassword(ctx context.Context, accountID, pwHash, keepSession string) error {
	tx, err := s.DB.BeginTx(ctx, nil)
	if err != nil {
		return fmt.Errorf("store: begin: %w", err)
	}
	defer tx.Rollback()
	if _, err := tx.ExecContext(ctx,
		`UPDATE account SET pw_hash = $1 WHERE id = $2`, pwHash, accountID); err != nil {
		return fmt.Errorf("store: updating password: %w", err)
	}
	if _, err := tx.ExecContext(ctx,
		`DELETE FROM web_session WHERE account_id = $1 AND id <> $2`, accountID, keepSession); err != nil {
		return fmt.Errorf("store: dropping sessions: %w", err)
	}
	keys, err := loginKeys(ctx, tx, accountID)
	if err != nil {
		return err
	}
	for token := range keys {
		if _, err := tx.ExecContext(ctx, `UPDATE player SET login_key = $1 WHERE token = $2`, rand.Text(), token); err != nil {
			return fmt.Errorf("store: a new login key: %w", err)
		}
	}
	return tx.Commit()
}

// LoginKeys is what opens each character of the account, by its token.
func (s *Store) LoginKeys(ctx context.Context, accountID string) (map[string]string, error) {
	return loginKeys(ctx, s.DB, accountID)
}

func loginKeys(ctx context.Context, q interface {
	QueryContext(context.Context, string, ...any) (*sql.Rows, error)
}, accountID string) (map[string]string, error) {
	rows, err := q.QueryContext(ctx, `SELECT token, COALESCE(login_key, token) FROM player WHERE account_id = $1`, accountID)
	if err != nil {
		return nil, fmt.Errorf("store: login keys: %w", err)
	}
	defer rows.Close()
	keys := map[string]string{}
	for rows.Next() {
		var token, key string
		if err := rows.Scan(&token, &key); err != nil {
			return nil, fmt.Errorf("store: login keys: %w", err)
		}
		keys[token] = key
	}
	return keys, rows.Err()
}

// TokenOf is the token of the character that key opens: key itself, until its
// account changed the password. "": key opened it before that, and opens nothing
// now. A key that names no character is returned as it is (a guest's, or made up).
func (s *Store) TokenOf(ctx context.Context, key string) (string, error) {
	var token, opens string
	err := s.DB.QueryRowContext(ctx, `SELECT token, COALESCE(login_key, token) FROM player WHERE login_key = $1 OR token = $1`, key).Scan(&token, &opens)
	switch {
	case errors.Is(err, sql.ErrNoRows):
		return key, nil
	case err != nil:
		return "", fmt.Errorf("store: a login key: %w", err)
	case opens != key:
		return "", nil
	}
	return token, nil
}

// DeleteAccount is the whole cascade, one transaction: account, sessions,
// and every player the account owns (C57). It returns the tokens of
// the deleted players so the caller can kick live connections.
func (s *Store) DeleteAccount(ctx context.Context, accountID string) ([]string, error) {
	tx, err := s.DB.BeginTx(ctx, nil)
	if err != nil {
		return nil, fmt.Errorf("store: begin: %w", err)
	}
	defer tx.Rollback()

	rows, err := tx.QueryContext(ctx,
		`SELECT token FROM player WHERE account_id = $1 ORDER BY character_id`, accountID)
	if err != nil {
		return nil, fmt.Errorf("store: listing owned players: %w", err)
	}
	var tokens []string
	for rows.Next() {
		var t string
		if err := rows.Scan(&t); err != nil {
			rows.Close()
			return nil, fmt.Errorf("store: scanning token: %w", err)
		}
		tokens = append(tokens, t)
	}
	rows.Close()

	for _, t := range tokens { // as in DeletePlayer
		if _, err := tx.ExecContext(ctx, endOwnership, t); err != nil {
			return nil, fmt.Errorf("store: ending ownership: %w", err)
		}
	}
	for _, q := range []string{
		// Phase 23: the characters' placed structures go with them.
		`DELETE FROM structure WHERE owner IN (SELECT token FROM player WHERE account_id = $1)`,
		`DELETE FROM training WHERE token IN (SELECT token FROM player WHERE account_id = $1)`,
		`DELETE FROM mesh_party WHERE character_id IN (SELECT character_id FROM player WHERE account_id = $1)`,
		`DELETE FROM mesh_inbox WHERE character_id IN (SELECT character_id FROM player WHERE account_id = $1)`,
		abandonVehicles + `account_id = $1)`,
		`DELETE FROM player WHERE account_id = $1`,
		`DELETE FROM web_session WHERE account_id = $1`,
		`DELETE FROM account WHERE id = $1`,
	} {
		if _, err := tx.ExecContext(ctx, q, accountID); err != nil {
			return nil, fmt.Errorf("store: cascade %q: %w", q, err)
		}
	}
	return tokens, tx.Commit()
}

// ---- sessions --------------------------------------------------------------

func (s *Store) CreateSession(ctx context.Context, id, accountID string, createdMs, expiresMs int64) error {
	_, err := s.DB.ExecContext(ctx,
		`INSERT INTO web_session (id, account_id, created_ms, expires_ms) VALUES ($1, $2, $3, $4)`,
		id, accountID, createdMs, expiresMs)
	if err != nil {
		return fmt.Errorf("store: creating session: %w", err)
	}
	return nil
}

// GetSession returns the account id for a live session, "" when absent or
// expired (expired rows are deleted opportunistically).
func (s *Store) GetSession(ctx context.Context, id string, nowMs int64) (string, error) {
	var accountID string
	var expires int64
	err := s.DB.QueryRowContext(ctx,
		`SELECT account_id, expires_ms FROM web_session WHERE id = $1`, id).
		Scan(&accountID, &expires)
	if errors.Is(err, sql.ErrNoRows) {
		return "", nil
	}
	if err != nil {
		return "", fmt.Errorf("store: selecting session: %w", err)
	}
	if nowMs >= expires {
		_, _ = s.DB.ExecContext(ctx, `DELETE FROM web_session WHERE id = $1`, id)
		return "", nil
	}
	return accountID, nil
}

func (s *Store) DeleteSession(ctx context.Context, id string) error {
	if _, err := s.DB.ExecContext(ctx, `DELETE FROM web_session WHERE id = $1`, id); err != nil {
		return fmt.Errorf("store: deleting session: %w", err)
	}
	return nil
}

// ---- account ↔ player ------------------------------------------------------

// AccountPlayers lists the account's characters, oldest first.
func (s *Store) AccountPlayers(ctx context.Context, accountID string) ([]Player, error) {
	rows, err := s.DB.QueryContext(ctx,
		playerSelect+` WHERE account_id = $1 ORDER BY created_ms, token`, accountID)
	if err != nil {
		return nil, fmt.Errorf("store: listing players: %w", err)
	}
	defer rows.Close()
	var out []Player
	for rows.Next() {
		p, err := scanPlayer(rows)
		if err != nil {
			return nil, err
		}
		out = append(out, *p)
	}
	return out, rows.Err()
}

// CountAccountPlayers is the five-per-account check's count.
func (s *Store) CountAccountPlayers(ctx context.Context, accountID string) (int, error) {
	var n int
	if err := s.DB.QueryRowContext(ctx,
		`SELECT COUNT(*) FROM player WHERE account_id = $1`, accountID).Scan(&n); err != nil {
		return 0, fmt.Errorf("store: counting account players: %w", err)
	}
	return n, nil
}

// CharacterNameTaken asks the player_character_name index's question ahead
// of the insert, for a clean 409: is name used by any account-owned row,
// case-insensitively? Guests do not count. The index stays the real guard.
func (s *Store) CharacterNameTaken(ctx context.Context, name string) (bool, error) {
	var n int
	if err := s.DB.QueryRowContext(ctx,
		`SELECT COUNT(*) FROM player WHERE account_id IS NOT NULL AND lower(name) = lower($1)`,
		name).Scan(&n); err != nil {
		return false, fmt.Errorf("store: checking character name: %w", err)
	}
	return n > 0, nil
}

// SetPlayerAccount stamps ownership on a freshly minted account player.
// ErrNameTaken when another account-owned row already has the name.
func (s *Store) SetPlayerAccount(ctx context.Context, token, accountID string) error {
	if _, err := s.DB.ExecContext(ctx,
		`UPDATE player SET account_id = $1 WHERE token = $2`, accountID, token); err != nil {
		if isUnique(err) {
			return ErrNameTaken
		}
		return fmt.Errorf("store: setting player account: %w", err)
	}
	return nil
}

// EditCharacter sets a character's name, hair, skin and suit (Phases 18
// and 21), nothing else: a live session's save must not be raced by a whole-row write of a
// copy read moments earlier. Raising owner_epoch ends a mesh host's right to
// save the character, wherever it plays (docs/SERVER-MESH.md); a server
// without the mesh ignores it and is told by Retag. ErrNameTaken when the name index refuses.
func (s *Store) EditCharacter(ctx context.Context, token, name, hair, skin, suit, bodyID string) error {
	return editCharacter(ctx, s.DB, token, name, hair, skin, suit, bodyID)
}

// EditCharacterIn is EditCharacter in a transaction of the caller's: a mesh
// host first makes sure there that nobody plays the character.
func EditCharacterIn(ctx context.Context, tx *sql.Tx, token, name, hair, skin, suit, bodyID string) error {
	return editCharacter(ctx, tx, token, name, hair, skin, suit, bodyID)
}

func editCharacter(ctx context.Context, db interface {
	ExecContext(context.Context, string, ...any) (sql.Result, error)
}, token, name, hair, skin, suit, bodyID string) error {
	if _, err := db.ExecContext(ctx,
		`UPDATE player SET name = $1, hair = $2, skin = $3, suit = $4, updated_ms = $5,
		   owner_epoch = owner_epoch + 1, owner_host = NULL, arrival_id = NULL, body = $7 WHERE token = $6`,
		name, hair, skin, suit, time.Now().UnixMilli(), token, bodyID); err != nil {
		if isUnique(err) {
			return ErrNameTaken
		}
		return fmt.Errorf("store: editing character: %w", err)
	}
	return nil
}

// DeletePlayer removes one character's row (Phase 18) and, in the same
// transaction, the structures it placed (Phase 23) — what DeleteAccount's
// cascade removes per character. Absent is not an error: the caller sweeps
// twice.
func (s *Store) DeletePlayer(ctx context.Context, token string) error {
	tx, err := s.DB.BeginTx(ctx, nil)
	if err != nil {
		return fmt.Errorf("store: begin: %w", err)
	}
	defer tx.Rollback()
	for _, q := range []string{
		endOwnership, // first: a save locks the player before its structures too
		`DELETE FROM structure WHERE owner = $1`,
		`DELETE FROM training WHERE token = $1`,
		`DELETE FROM mesh_party WHERE character_id = (SELECT character_id FROM player WHERE token = $1)`,
		`DELETE FROM mesh_inbox WHERE character_id = (SELECT character_id FROM player WHERE token = $1)`,
		abandonVehicles + `token = $1)`,
		`DELETE FROM player WHERE token = $1`,
	} {
		if _, err := tx.ExecContext(ctx, q, token); err != nil {
			return fmt.Errorf("store: deleting player: %w", err)
		}
	}
	return tx.Commit()
}

// endOwnership stops every later save by the host that plays the character
// (docs/SERVER-MESH.md) and lets the next login take it. An arrival that was
// not saved yet is over for it, too.
const endOwnership = `UPDATE player SET owner_epoch = owner_epoch + 1, owner_host = NULL, arrival_id = NULL WHERE token = $1`

// CountPlayers is the landing page's public statistic.
func (s *Store) CountPlayers(ctx context.Context) (int64, error) {
	var n int64
	if err := s.DB.QueryRowContext(ctx, `SELECT COUNT(*) FROM player`).Scan(&n); err != nil {
		return 0, fmt.Errorf("store: counting players: %w", err)
	}
	return n, nil
}
