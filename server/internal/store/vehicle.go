package store

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
	"strings"
)

// Where a vehicle is (docs/VEHICLES.md).
const (
	VehicleWorld = "world" // stands or moves at Pos
	VehicleAway  = "away"  // at Pos, in open space with nobody aboard; not simulated
	VehicleTowed = "towed" // out of the world: stored at Port
)

// Vehicle is one row of the vehicle table: a thing in the world, whoever owns
// it and whether or not they are there.
type Vehicle struct {
	ID        string // random and public
	Def       string // id in vehicles.json
	Owner     string // character id, never the token; "" is nobody's
	OwnerName string
	Planet    string // the place; "" saves as DefaultPlanet
	Instance  int
	State     string
	Port      string     // where it is stored, "" for the main port of the place; only when towed
	Pos       [3]float64 // not kept when towed, as Quat
	Quat      [4]float64
	Health    int
	Locked    bool
	AutoLock  bool
	Stacks    Stacks // the hold
	// Rev counts the writes. A write names a higher one than the row has, or it
	// is late and changes nothing.
	Rev int64
	// ArrivalID is the committed transfer it came by, until its new host saved it.
	ArrivalID string
	MadeMs    int64
	UsedMs    int64 // last sat in or opened
	Loan      bool  // drawn at a place of the frontier: never kept (docs/FRONTIER-WAR.md)
}

// NewVehicleID makes a vehicle's id.
func NewVehicleID() string { return NewCharacterID() }

// ErrVehicleStale refuses a write to a vehicle that is not in that place any
// more, is gone, or was written since.
var ErrVehicleStale = errors.New("store: the vehicle has moved on or changed")

const vehicleColumns = `id, def, owner, owner_name, planet, instance, state, x, y, z, qx, qy, qz, qw, health, locked, autolock, stacks, rev, made_ms, used_ms, port, loan`

// ReadVehicles returns the rows where matches (portable SQL with $N for args)
// in order of id, inside a caller's transaction if q is one.
func ReadVehicles(ctx context.Context, q Queryer, where string, args ...any) ([]Vehicle, error) {
	rows, err := q.QueryContext(ctx, `SELECT `+vehicleColumns+`, arrival_id FROM vehicle WHERE `+where+` ORDER BY id`, args...)
	if err != nil {
		return nil, fmt.Errorf("store: listing vehicles: %w", err)
	}
	defer rows.Close()
	var out []Vehicle
	for rows.Next() {
		var v Vehicle
		var owner, port, arrival sql.NullString
		var at [7]sql.NullFloat64
		var locked, auto, loan int
		var stacks string
		if err := rows.Scan(&v.ID, &v.Def, &owner, &v.OwnerName, &v.Planet, &v.Instance, &v.State,
			&at[0], &at[1], &at[2], &at[3], &at[4], &at[5], &at[6],
			&v.Health, &locked, &auto, &stacks, &v.Rev, &v.MadeMs, &v.UsedMs, &port, &loan, &arrival); err != nil {
			return nil, fmt.Errorf("store: scanning vehicle: %w", err)
		}
		v.Owner, v.ArrivalID, v.Locked, v.AutoLock, v.Loan = owner.String, arrival.String, locked != 0, auto != 0, loan != 0
		if v.State == VehicleTowed {
			v.Port = port.String
		}
		for i := range at {
			if !at[i].Valid && v.State != VehicleTowed {
				return nil, fmt.Errorf("store: vehicle %s is %s and has no position", v.ID, v.State)
			}
			if i < 3 {
				v.Pos[i] = at[i].Float64
			} else {
				v.Quat[i-3] = at[i].Float64
			}
		}
		// Unreadable is corrupt, not empty, as for a chest.
		if v.Stacks, err = DecodeStacks([]byte(stacks)); err != nil {
			return nil, fmt.Errorf("store: vehicle %s has an unreadable hold: %w", v.ID, err)
		}
		if v.Stacks == nil {
			v.Stacks = Stacks{}
		}
		out = append(out, v)
	}
	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("store: listing vehicles: %w", err)
	}
	return out, nil
}

// args is v's row in the order of vehicleColumns.
func (v *Vehicle) args() ([]any, error) {
	stacks, err := EncodeStacks(v.Stacks)
	if err != nil {
		return nil, fmt.Errorf("store: encoding a hold: %w", err)
	}
	planet := v.Planet
	if planet == "" {
		planet = DefaultPlanet
	}
	var owner any
	if v.Owner != "" {
		owner = v.Owner
	}
	var port any
	if v.Port != "" && v.State == VehicleTowed {
		port = v.Port
	}
	at := make([]any, 7) // NULL when towed
	switch v.State {
	case VehicleTowed:
	case VehicleWorld, VehicleAway:
		for i := range at {
			if i < 3 {
				at[i] = v.Pos[i]
			} else {
				at[i] = v.Quat[i-3]
			}
		}
	default:
		return nil, fmt.Errorf("store: vehicle state %q", v.State)
	}
	flag := func(b bool) int {
		if b {
			return 1
		}
		return 0
	}
	out := append([]any{v.ID, v.Def, owner, v.OwnerName, planet, v.Instance, v.State}, at...)
	return append(out, v.Health, flag(v.Locked), flag(v.AutoLock), string(stacks), v.Rev, v.MadeMs, v.UsedMs, port, flag(v.Loan)), nil
}

// MakeVehicle inserts v. Asked again, because the answer to the first time was
// lost, it is PutVehicle.
func MakeVehicle(ctx context.Context, db execer, v *Vehicle) error {
	args, err := v.args()
	if err != nil {
		return err
	}
	return oneVehicle(db.ExecContext(ctx, `INSERT INTO vehicle (`+vehicleColumns+`)
		VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21, $22, $23)
		ON CONFLICT (id) DO UPDATE SET owner = excluded.owner, owner_name = excluded.owner_name, state = excluded.state,
		x = excluded.x, y = excluded.y, z = excluded.z, qx = excluded.qx, qy = excluded.qy, qz = excluded.qz, qw = excluded.qw,
		health = excluded.health, locked = excluded.locked, autolock = excluded.autolock, stacks = excluded.stacks,
		rev = excluded.rev, used_ms = excluded.used_ms, port = excluded.port
		WHERE vehicle.def = excluded.def AND vehicle.planet = excluded.planet AND vehicle.instance = excluded.instance
		AND vehicle.made_ms = excluded.made_ms AND vehicle.rev < excluded.rev`, args...))
}

// PutVehicle writes v over its row, if that is still in v's place and older
// than v.Rev; ErrVehicleStale otherwise. It never makes one, and never changes
// what it is, when it was made or which place it is in.
func PutVehicle(ctx context.Context, db execer, v *Vehicle) error {
	args, err := v.args()
	if err != nil {
		return err
	}
	return oneVehicle(db.ExecContext(ctx, `UPDATE vehicle SET owner = $3, owner_name = $4, state = $7,
		x = $8, y = $9, z = $10, qx = $11, qy = $12, qz = $13, qw = $14,
		health = $15, locked = $16, autolock = $17, stacks = $18, rev = $19, used_ms = $20, port = $21
		WHERE id = $1 AND def = $2 AND planet = $5 AND instance = $6 AND rev < $19`,
		append(args[:19:19], v.UsedMs, args[21])...))
}

// DropVehicle deletes v's row and what is in its hold, under PutVehicle's
// conditions.
func DropVehicle(ctx context.Context, db execer, v *Vehicle) error {
	planet := v.Planet
	if planet == "" {
		planet = DefaultPlanet
	}
	return oneVehicle(db.ExecContext(ctx, `DELETE FROM vehicle WHERE id = $1 AND planet = $2 AND instance = $3 AND rev < $4`,
		v.ID, planet, v.Instance, v.Rev))
}

func oneVehicle(res sql.Result, err error) error {
	if err != nil {
		return fmt.Errorf("store: writing a vehicle: %w", err)
	}
	if n, err := res.RowsAffected(); err != nil {
		return fmt.Errorf("store: writing a vehicle: %w", err)
	} else if n != 1 {
		return ErrVehicleStale
	}
	return nil
}

// abandonVehicles leaves a deleted character's vehicles to nobody; the hold
// stays. Its argument picks the characters. rev goes up, so a save that was on
// its way does not bring the owner back.
const abandonVehicles = `UPDATE vehicle SET owner = NULL, owner_name = '', rev = rev + 1
	WHERE owner IN (SELECT character_id FROM player WHERE `

// Move is what one move of items changed.
type Move struct {
	Market *MarketChange
	Put    []Structure // storage rows
	Del    []string    // the ones gone
	Bag    *Player     // see SaveMove; nil for none
	Make   []Vehicle   // vehicles made
	// Vehicles are the ones changed, Drop the ones gone.
	Vehicles, Drop []Vehicle
	Notes          []Note
}

// Note is something a character is told when it next signs in: a row of
// mesh_inbox, on a single host too. One for a deleted character is dropped.
type Note struct {
	ID, CharacterID, JSON string
	// Party: also for everybody in the character's party, by mesh_party. Not for
	// those in Told, who have heard it already; nor for the character, if there.
	Party bool
	Told  []string
}

// notesOf picks the rows that are a note, not XP owed by a mesh host.
const notesOf = `character_id = $1 AND (grant_json LIKE '{"taken":%' OR grant_json LIKE '{"alarm":%') AND collected_ms IS NULL`

// PutNote writes n, once.
func PutNote(ctx context.Context, db execer, n *Note) error {
	told := []any{n.ID, n.CharacterID, n.JSON}
	but := ""
	for _, id := range n.Told {
		told = append(told, id)
		but += fmt.Sprintf(" AND character_id <> $%d", len(told))
	}
	if _, err := db.ExecContext(ctx, `INSERT INTO mesh_inbox (id, character_id, grant_json)
		SELECT $1, character_id, $3 FROM player WHERE character_id = $2`+but+` ON CONFLICT (id) DO NOTHING`, told...); err != nil {
		return fmt.Errorf("store: leaving a note: %w", err)
	}
	if !n.Party {
		return nil
	}
	if _, err := db.ExecContext(ctx, `INSERT INTO mesh_inbox (id, character_id, grant_json)
		SELECT $1 || '-' || character_id, character_id, $3 FROM mesh_party
		WHERE party_id = (SELECT party_id FROM mesh_party WHERE character_id = $2) AND character_id <> $2`+but+`
		ON CONFLICT (id) DO NOTHING`, told...); err != nil {
		return fmt.Errorf("store: leaving a party a note: %w", err)
	}
	return nil
}

// Notes returns the JSON of what characterID has to be told about its
// vehicles, and forgets it. Not on a mesh host, whose saves collect it.
func (s *Store) Notes(ctx context.Context, characterID string) ([]string, error) {
	return s.texts(ctx, `DELETE FROM mesh_inbox WHERE `+notesOf+` RETURNING grant_json`, characterID)
}

// Characters returns which of these public ids are characters.
func (s *Store) Characters(ctx context.Context, ids []string) (map[string]bool, error) {
	return s.players(ctx, "character_id", ids)
}

// Tokens returns which of these tokens are characters'.
func (s *Store) Tokens(ctx context.Context, tokens []string) (map[string]bool, error) {
	return s.players(ctx, "token", tokens)
}

func (s *Store) players(ctx context.Context, column string, ids []string) (map[string]bool, error) {
	if len(ids) == 0 {
		return nil, nil
	}
	args, marks := make([]any, len(ids)), make([]string, len(ids))
	for i, id := range ids {
		args[i], marks[i] = id, fmt.Sprintf("$%d", i+1)
	}
	found, err := s.texts(ctx, `SELECT `+column+` FROM player WHERE `+column+` IN (`+strings.Join(marks, ", ")+`)`, args...)
	out := map[string]bool{}
	for _, id := range found {
		out[id] = true
	}
	return out, err
}

// Builders maps the token of everybody who owns a structure to the
// character's public id.
func (s *Store) Builders(ctx context.Context) (map[string]string, error) {
	rows, err := s.DB.QueryContext(ctx, `SELECT token, character_id FROM player WHERE token IN (SELECT owner FROM structure)`)
	if err != nil {
		return nil, fmt.Errorf("store: listing builders: %w", err)
	}
	defer rows.Close()
	out := map[string]string{}
	for rows.Next() {
		var token, id string
		if err := rows.Scan(&token, &id); err != nil {
			return nil, fmt.Errorf("store: listing builders: %w", err)
		}
		out[token] = id
	}
	return out, rows.Err()
}

func (s *Store) texts(ctx context.Context, q string, args ...any) ([]string, error) {
	rows, err := s.DB.QueryContext(ctx, q, args...)
	if err != nil {
		return nil, fmt.Errorf("store: %w", err)
	}
	defer rows.Close()
	var out []string
	for rows.Next() {
		var t string
		if err := rows.Scan(&t); err != nil {
			return nil, fmt.Errorf("store: %w", err)
		}
		out = append(out, t)
	}
	return out, rows.Err()
}
