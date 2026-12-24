package store

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
)

// Where a vehicle is (docs/VEHICLES.md).
const (
	VehicleWorld = "world" // stands or moves at Pos
	VehicleAway  = "away"  // at Pos, in open space with nobody aboard; not simulated
	VehicleTowed = "towed" // nowhere: put down when its owner next comes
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
}

// NewVehicleID makes a vehicle's id.
func NewVehicleID() string { return NewCharacterID() }

// ErrVehicleStale refuses a write to a vehicle that is not in that place any
// more, is gone, or was written since.
var ErrVehicleStale = errors.New("store: the vehicle has moved on or changed")

const vehicleColumns = `id, def, owner, owner_name, planet, instance, state, x, y, z, qx, qy, qz, qw, health, locked, autolock, stacks, rev, made_ms, used_ms`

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
		var owner, arrival sql.NullString
		var at [7]sql.NullFloat64
		var locked, auto int
		var stacks string
		if err := rows.Scan(&v.ID, &v.Def, &owner, &v.OwnerName, &v.Planet, &v.Instance, &v.State,
			&at[0], &at[1], &at[2], &at[3], &at[4], &at[5], &at[6],
			&v.Health, &locked, &auto, &stacks, &v.Rev, &v.MadeMs, &v.UsedMs, &arrival); err != nil {
			return nil, fmt.Errorf("store: scanning vehicle: %w", err)
		}
		v.Owner, v.ArrivalID, v.Locked, v.AutoLock = owner.String, arrival.String, locked != 0, auto != 0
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
	return append(out, v.Health, flag(v.Locked), flag(v.AutoLock), string(stacks), v.Rev, v.MadeMs, v.UsedMs), nil
}

// MakeVehicle inserts v. An id that is there already is an error.
func MakeVehicle(ctx context.Context, db execer, v *Vehicle) error {
	args, err := v.args()
	if err != nil {
		return err
	}
	if _, err := db.ExecContext(ctx, `INSERT INTO vehicle (`+vehicleColumns+`)
		VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21)`, args...); err != nil {
		return fmt.Errorf("store: making a vehicle: %w", err)
	}
	return nil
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
		health = $15, locked = $16, autolock = $17, stacks = $18, rev = $19, used_ms = $20
		WHERE id = $1 AND def = $2 AND planet = $5 AND instance = $6 AND rev < $19`,
		append(args[:19:19], v.UsedMs)...))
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
	Put  []Structure // storage rows
	Del  []string    // the ones gone
	Bag  *Player     // see SaveMove; nil for none
	Make []Vehicle   // vehicles made
	// Vehicles are the ones changed, Drop the ones gone.
	Vehicles, Drop []Vehicle
}
