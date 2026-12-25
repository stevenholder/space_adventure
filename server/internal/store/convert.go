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

// vehicleConversion marks ConvertVehicles as done.
const vehicleConversion = "vehicles"

// Converted is what ConvertVehicles did.
type Converted struct {
	Done     bool // false: an earlier start did it, and nothing was changed
	Vehicles int  // rows made
	Items    int  // of them, from an item
	Holds    int  // holds with something in them that went into a vehicle
}

// ConvertVehicles turns every vehicle that is an item into one that stands in
// the vehicle table, once in a database's life (docs/VEHICLES.md "What players
// have today"). kinds is the health of each vehicle by its id, the item's id.
//
// All of it is one transaction, and before that ends everything is counted
// again: an error means that nothing changed. No server may be running on the
// database, except others waiting here.
func (s *Store) ConvertVehicles(ctx context.Context, kinds map[string]int) (out Converted, err error) {
	tx, err := s.DB.BeginTx(ctx, nil)
	if err != nil {
		return out, fmt.Errorf("store: converting vehicles: %w", err)
	}
	defer tx.Rollback()
	if s.Dialect == "postgres" {
		// The second of two starts waits, and finds it done.
		if _, err := tx.ExecContext(ctx, `LOCK TABLE conversion, player, structure, vehicle, mesh_inbox IN SHARE ROW EXCLUSIVE MODE`); err != nil {
			return out, fmt.Errorf("store: converting vehicles: %w", err)
		}
	}
	c := conversion{ctx: ctx, tx: tx, kinds: kinds, now: time.Now().UnixMilli(), firstOf: map[[2]string]*Vehicle{}}
	var n int
	if err := tx.QueryRowContext(ctx, `SELECT count(*) FROM conversion WHERE name = $1`, vehicleConversion).Scan(&n); err != nil {
		return out, fmt.Errorf("store: converting vehicles: %w", err)
	}
	if n > 0 {
		return out, nil
	}
	if err := c.run(); err != nil {
		return Converted{}, fmt.Errorf("store: converting vehicles, nothing was changed: %w", err)
	}
	if _, err := tx.ExecContext(ctx, `INSERT INTO conversion (name, done_ms) VALUES ($1, $2)`, vehicleConversion, c.now); err != nil {
		return out, fmt.Errorf("store: converting vehicles: %w", err)
	}
	if err := tx.Commit(); err != nil {
		return out, fmt.Errorf("store: converting vehicles: %w", err)
	}
	return Converted{Done: true, Vehicles: len(c.made), Items: c.items, Holds: c.holds}, nil
}

type conversion struct {
	ctx   context.Context
	tx    *sql.Tx
	kinds map[string]int
	now   int64

	owners  map[string]*Player // by token
	made    []*Vehicle
	firstOf map[[2]string]*Vehicle // owner's token and kind
	items   int
	holds   int
}

// tally is every item outside of vehicles by all that tells it apart, and how
// many vehicles there are.
type tally struct {
	items    map[string]int
	vehicles int
}

func (c *conversion) run() error {
	var busy int
	if err := c.tx.QueryRowContext(c.ctx, `SELECT count(*) FROM player WHERE arrival_id IS NOT NULL`).Scan(&busy); err != nil {
		return err
	}
	if busy > 0 {
		return fmt.Errorf("%d character(s) are in the middle of a crossing: start the version before once more, so that it ends", busy)
	}
	before, err := c.count()
	if err != nil {
		return err
	}
	if err := c.bags(); err != nil {
		return err
	}
	if err := c.structures(); err != nil {
		return err
	}
	for _, v := range c.made {
		if err := MakeVehicle(c.ctx, c.tx, v); err != nil {
			return err
		}
	}
	if err := c.nothingLeft(); err != nil {
		return err
	}
	after, err := c.count()
	if err != nil {
		return err
	}
	// A hold without a vehicle got one: the only way there can be more.
	if want := before.vehicles + len(c.made) - c.items; before.vehicles != c.items || after.vehicles != want {
		return fmt.Errorf("%d vehicles before, %d items converted, %d vehicles after, not %d", before.vehicles, c.items, after.vehicles, want)
	}
	if !maps.Equal(before.items, after.items) {
		for k, n := range before.items {
			if after.items[k] != n {
				return fmt.Errorf("%d of %s before, %d after", n, k, after.items[k])
			}
		}
		return errors.New("there are items that were not there before")
	}
	return nil
}

// take makes the vehicles among stacks owner's and returns the rest. It does
// not write into stacks. owner is nil for a character that is no more.
func (c *conversion) take(stacks []Stack, token, planet string) (rest []Stack, found bool) {
	rest = []Stack{}
	for _, st := range stacks {
		if _, ok := c.kinds[st.Item]; !ok {
			rest = append(rest, st)
			continue
		}
		found = true
		for range st.Qty {
			c.items++
			c.make(st.Item, token, planet)
		}
	}
	return rest, found
}

// make adds a towed vehicle of that kind. planet is where it is if its owner
// is no more.
func (c *conversion) make(kind, token, planet string) *Vehicle {
	v := &Vehicle{ID: NewVehicleID(), Def: kind, Planet: planet, State: VehicleTowed, Health: c.kinds[kind],
		Locked: true, AutoLock: true, Stacks: Stacks{}, Rev: 1, MadeMs: c.now, UsedMs: c.now}
	if p := c.owners[token]; p != nil {
		v.Owner, v.OwnerName, v.Planet = p.CharacterID, p.Name, p.Planet
	}
	c.made = append(c.made, v)
	if k := [2]string{token, kind}; c.firstOf[k] == nil {
		c.firstOf[k] = v
	}
	return v
}

// players reads what is needed of every character.
func (c *conversion) players() ([]*Player, error) {
	rows, err := c.tx.QueryContext(c.ctx, `SELECT token, character_id, name, planet, inventory FROM player ORDER BY token`)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var out []*Player
	for rows.Next() {
		var p Player
		var raw string
		if err := rows.Scan(&p.Token, &p.CharacterID, &p.Name, &p.Planet, &raw); err != nil {
			return nil, err
		}
		if p.Inventory, err = DecodeStacks([]byte(raw)); err != nil {
			return nil, fmt.Errorf("the bag of character %s: %w", p.CharacterID, err)
		}
		out = append(out, &p)
	}
	return out, rows.Err()
}

func (c *conversion) bags() error {
	ps, err := c.players()
	if err != nil {
		return err
	}
	c.owners = map[string]*Player{}
	for _, p := range ps {
		c.owners[p.Token] = p
	}
	for _, p := range ps {
		rest, found := c.take(p.Inventory, p.Token, p.Planet)
		if !found {
			continue
		}
		raw, err := EncodeStacks(rest)
		if err != nil {
			return err
		}
		if _, err := c.tx.ExecContext(c.ctx, `UPDATE player SET inventory = $1 WHERE token = $2`, string(raw), p.Token); err != nil {
			return err
		}
	}
	return nil
}

// isHold is whether st is the hold of a vehicle: "cargo:<owner>:<item>".
func (c *conversion) isHold(st *Structure) bool {
	_, ok := c.kinds[st.Item]
	return ok && strings.HasPrefix(st.ID, "cargo:")
}

func (c *conversion) structures() error {
	all, err := ReadStructures(c.ctx, c.tx, `TRUE`)
	if err != nil {
		return err
	}
	// Every vehicle first, wherever it lies: a hold goes into one of them.
	for i := range all {
		st := &all[i]
		rest, found := c.take(st.Stacks, st.Owner, st.Planet)
		m, err := readMachine(st.Machine)
		if err != nil {
			return fmt.Errorf("structure %s: %w", LogKey(st.ID), err)
		}
		inMachine := false
		for _, k := range machineStacks {
			r, f := c.take(m.stacks[k], st.Owner, st.Planet)
			if f {
				inMachine = true
				if err := m.set(k, r); err != nil {
					return err
				}
			}
		}
		if inMachine {
			if st.Machine, err = m.text(); err != nil {
				return err
			}
		}
		st.Stacks = rest
		if (found || inMachine) && !c.isHold(st) {
			if err := putStructure(c.ctx, c.tx, st); err != nil {
				return err
			}
		}
	}
	became := map[string]string{} // a hold's row to its vehicle, "" for none
	for i := range all {
		st := &all[i]
		if !c.isHold(st) {
			continue
		}
		v := c.firstOf[[2]string{st.Owner, st.Item}]
		if len(st.Stacks) > 0 {
			if v == nil {
				v = c.make(st.Item, st.Owner, st.Planet)
			}
			if len(v.Stacks) > 0 {
				return fmt.Errorf("two holds for one %s", v.Def)
			}
			v.Stacks = st.Stacks
			c.holds++
		}
		became[st.ID] = ""
		if v != nil {
			became[st.ID] = v.ID
		}
		if err := deleteStructure(c.ctx, c.tx, st.ID); err != nil {
			return err
		}
	}
	for i := range all {
		st := &all[i]
		if st.Machine == "" {
			continue
		}
		m, err := readMachine(st.Machine)
		if err != nil {
			return err
		}
		changed := false
		for _, k := range []string{"link_in", "link_out"} {
			var to string
			if json.Unmarshal(m.all[k], &to) != nil || !strings.HasPrefix(to, "cargo:") {
				continue
			}
			id, ok := became[to]
			if !ok { // linked before anything was put into the hold: it has no row
				for kind := range c.kinds {
					owner, is := strings.CutSuffix(strings.TrimPrefix(to, "cargo:"), ":"+kind)
					if v := c.firstOf[[2]string{owner, kind}]; is && v != nil {
						id = v.ID
					}
				}
			}
			changed = true
			if id == "" {
				delete(m.all, k)
			} else if m.all[k], err = json.Marshal(id); err != nil {
				return err
			}
		}
		if changed {
			if st.Machine, err = m.text(); err != nil {
				return err
			}
			if err := putStructure(c.ctx, c.tx, st); err != nil {
				return err
			}
		}
	}
	return nil
}

// machineStacks are the lists of items in a machine's JSON (server
// machineState).
var machineStacks = []string{"in", "out", "held"}

// machineDoc is a machine's JSON with everything the conversion does not know
// left as it is.
type machineDoc struct {
	all    map[string]json.RawMessage
	stacks map[string][]Stack
}

func readMachine(raw string) (*machineDoc, error) {
	m := &machineDoc{stacks: map[string][]Stack{}}
	if raw == "" {
		return m, nil
	}
	if err := json.Unmarshal([]byte(raw), &m.all); err != nil {
		return nil, fmt.Errorf("unreadable machine: %w", err)
	}
	for _, k := range machineStacks {
		if m.all[k] == nil {
			continue
		}
		var list []Stack
		if err := json.Unmarshal(m.all[k], &list); err != nil {
			return nil, fmt.Errorf("unreadable machine, %q: %w", k, err)
		}
		m.stacks[k] = list
	}
	return m, nil
}

func (m *machineDoc) set(k string, list []Stack) (err error) {
	m.stacks[k] = list
	m.all[k], err = json.Marshal(list)
	return err
}

func (m *machineDoc) text() (string, error) {
	b, err := json.Marshal(m.all)
	return string(b), err
}

func (c *conversion) count() (t tally, err error) {
	t.items = map[string]int{}
	add := func(list []Stack) error {
		for _, st := range list {
			if _, ok := c.kinds[st.Item]; ok {
				t.vehicles += st.Qty
				continue
			}
			n := st.Qty
			st.Qty = 0
			key, err := json.Marshal(st)
			if err != nil {
				return err
			}
			t.items[string(key)] += n
		}
		return nil
	}
	ps, err := c.players()
	if err != nil {
		return t, err
	}
	for _, p := range ps {
		if err := add(p.Inventory); err != nil {
			return t, err
		}
	}
	sts, err := ReadStructures(c.ctx, c.tx, `TRUE`)
	if err != nil {
		return t, err
	}
	for i := range sts {
		m, err := readMachine(sts[i].Machine)
		if err != nil {
			return t, err
		}
		for _, list := range [][]Stack{sts[i].Stacks, m.stacks["in"], m.stacks["out"], m.stacks["held"]} {
			if err := add(list); err != nil {
				return t, err
			}
		}
	}
	vs, err := ReadVehicles(c.ctx, c.tx, `TRUE`)
	if err != nil {
		return t, err
	}
	t.vehicles += len(vs)
	for i := range vs {
		if err := add(vs[i].Stacks); err != nil {
			return t, err
		}
	}
	return t, nil
}

// nothingLeft looks for a vehicle that is still an item, in every column that
// can hold one, by its text: a place that this conversion does not know of
// stops the start instead of losing somebody's ship.
func (c *conversion) nothingLeft() error {
	for _, kind := range slices.Sorted(maps.Keys(c.kinds)) {
		like := `%"item":"` + kind + `"%`
		for where, q := range map[string]string{
			"a player":        `SELECT count(*) FROM player WHERE inventory LIKE $1 OR equipped LIKE $1`,
			"a structure":     `SELECT count(*) FROM structure WHERE stacks LIKE $1 OR machine LIKE $1`,
			"a hold":          `SELECT count(*) FROM vehicle WHERE stacks LIKE $1`,
			"an owed grant":   `SELECT count(*) FROM mesh_inbox WHERE collected_ms IS NULL AND grant_json LIKE $1`,
			"a training deck": `SELECT count(*) FROM training WHERE checkpoint LIKE $1`,
		} {
			var n int
			if err := c.tx.QueryRowContext(c.ctx, q, like).Scan(&n); err != nil {
				return err
			}
			if n > 0 {
				return fmt.Errorf("%s is still an item in %s (%d rows)", kind, where, n)
			}
		}
	}
	return nil
}
