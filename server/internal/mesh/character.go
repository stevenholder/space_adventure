package mesh

import (
	"context"
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"slices"
	"strings"
	"time"

	"space-adventure/server/internal/store"
)

// Character is the right to save one character, from taking it until it is
// released or moved. Not safe for concurrent use: a host saves a character
// from one goroutine at a time.
type Character struct {
	ID    string // public
	Place Place
	Epoch int64
	Rev   int64 // of the last save that was tried

	token string
}

// Token is the character's credential, for its host's own memory alone.
func (c *Character) Token() string { return c.token }

// Taken is a character as the database has it when a host takes it.
type Taken struct {
	*Character
	Row     *store.Player
	Storage []store.Structure // its bank and holds
	Safe    *SafePlace        // nil: none saved yet
	Inbox   []Grant
	// Vehicles are the ids of its vehicles in the place it was taken in.
	Vehicles []string
}

// SafePlace is where a character comes back.
type SafePlace = store.SafePlace

// Grant is something owed to a character by a host that does not own it.
type Grant struct {
	ID          string
	CharacterID string // public id of who gets it
	JSON        string
	// Token names who gets it when the payer knows no public id: a machine's
	// jobs carry their maker's token. Never set on a grant that was read.
	Token string
}

// ownStorage matches the rows of one character's bank and holds.
const ownStorage = `owner = $1 AND (id LIKE 'bank:%' OR id LIKE 'cargo:%')`

// TakeCharacter makes h the one host that may save token's character, if
// nobody else may. p is where the character is; h must hold it. ErrHeld: it
// is being played, on h or elsewhere. A character left by a dead host in the
// middle of an arrival is Recover's, and refused here with ErrTransfer.
func (h *Host) TakeCharacter(ctx context.Context, token string, p Place) (*Taken, error) {
	// The database may already name h, from a take whose answer was lost: what
	// h has is what it knows it has.
	h.mu.Lock()
	before := h.taken[token]
	if before == taking {
		h.mu.Unlock()
		return nil, fmt.Errorf("mesh: taking a character: %w", ErrHeld)
	}
	h.taken[token] = taking
	h.mu.Unlock()
	var out *Taken
	err := h.db.tx(ctx, "taking a character", func(t *tx) error {
		var old sql.NullString
		err := t.row(`SELECT owner_host FROM player WHERE token = $1`, token).Scan(&old)
		if errors.Is(err, sql.ErrNoRows) {
			return ErrNoCharacter
		}
		if err != nil {
			return err
		}
		if old.String == h.UID && before != nil {
			return ErrHeld
		}
		before = nil // the database knows better: it went to another host
		epoch, ok := h.epochOf(p)
		if !ok {
			return ErrPlaceLost
		}
		if err := t.lockHosts(h.UID, old.String); err != nil {
			return err
		}
		if err := t.lockPlace(h.UID, p, epoch); err != nil {
			return err
		}
		var now, arrival sql.NullString
		err = t.row(`SELECT owner_host, arrival_id FROM player WHERE token = $1 AND planet = $2 AND instance = $3 FOR UPDATE`,
			token, p.ID, p.Instance).Scan(&now, &arrival)
		if errors.Is(err, sql.ErrNoRows) {
			return ErrNoCharacter
		}
		if err != nil {
			return err
		}
		if now != old {
			return ErrHeld // taken since we looked
		}
		if old.String != h.UID {
			if err := t.dead(old.String); err != nil {
				return err
			}
		}
		if arrival.Valid {
			return ErrTransfer
		}
		if out, err = t.take(h, token, p); err != nil {
			return err
		}
		return t.live(h.UID)
	})
	h.mu.Lock()
	defer h.mu.Unlock()
	if err != nil {
		if h.taken[token] == taking {
			h.taken[token] = before
		}
		if h.taken[token] == nil {
			delete(h.taken, token)
		}
		return nil, err
	}
	h.taken[token] = out.Character
	return out, nil
}

// taking marks a character the database is being asked for.
var taking = new(Character)

// Forget notes that h does not play c any more, saved or not. Without it a
// database that names h again, as after a failover that undid a crossing,
// would be told for ever that c is being played. A later take of the same
// character is not touched.
func (h *Host) Forget(c *Character) {
	h.mu.Lock()
	defer h.mu.Unlock()
	if h.taken[c.token] == c {
		delete(h.taken, c.token)
	}
}

// remember notes characters that came to h by a transfer.
func (h *Host) remember(chars ...*Character) {
	h.mu.Lock()
	for _, c := range chars {
		h.taken[c.token] = c
	}
	h.mu.Unlock()
}

// take gives a locked, unowned character to h and reads all of it.
func (t *tx) take(h *Host, token string, p Place) (*Taken, error) {
	c := &Character{Place: p, token: token}
	var safe sql.NullString
	if err := t.row(`UPDATE player SET owner_host = $2, owner_epoch = owner_epoch + 1 WHERE token = $1
		RETURNING character_id, owner_epoch, save_rev, safe_place`, token, h.UID).Scan(&c.ID, &c.Epoch, &c.Rev, &safe); err != nil {
		return nil, err
	}
	out := &Taken{Character: c}
	var err error
	if out.Row, err = store.ReadPlayer(t.ctx, t.Tx, token); err != nil {
		return nil, err
	}
	if out.Storage, err = store.ReadStructures(t.ctx, t.Tx, ownStorage, token); err != nil {
		return nil, err
	}
	if safe.Valid {
		if err := json.Unmarshal([]byte(safe.String), &out.Safe); err != nil {
			return nil, fmt.Errorf("character %s has an unreadable safe place: %w", c.ID, err)
		}
	}
	if out.Vehicles, err = t.strings(`SELECT id FROM vehicle WHERE owner = $1 AND planet = $2 AND instance = $3 AND arrival_id IS NULL`, c.ID, p.ID, p.Instance); err != nil {
		return nil, err
	}
	out.Inbox, err = readInbox(t.ctx, t.Tx, []string{c.ID})
	return out, err
}

func readInbox(ctx context.Context, q store.Queryer, ids []string) (out []Grant, err error) {
	rows, err := q.QueryContext(ctx, `SELECT id, character_id, grant_json FROM mesh_inbox WHERE character_id = ANY($1) AND collected_ms IS NULL ORDER BY id`, ids)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	for rows.Next() {
		var g Grant
		if err := rows.Scan(&g.ID, &g.CharacterID, &g.JSON); err != nil {
			return nil, err
		}
		out = append(out, g)
	}
	return out, rows.Err()
}

// Check says which of the characters being played are not h's any more (edited
// or deleted on the site). One that is released meanwhile counts as lost; the
// caller knows.
func (h *Host) Check(ctx context.Context, chars []*Character) (lost []*Character, err error) {
	if len(chars) == 0 {
		return nil, nil
	}
	ids := make([]string, len(chars))
	for i, c := range chars {
		ids[i] = c.ID
	}
	rows, err := h.db.sql.QueryContext(ctx, `SELECT character_id, owner_epoch FROM player WHERE character_id = ANY($1) AND owner_host = $2`, ids, h.UID)
	if err != nil {
		return nil, fmt.Errorf("mesh: checking characters: %w", err)
	}
	defer rows.Close()
	epochs := map[string]int64{}
	for rows.Next() {
		var id string
		var e int64
		if err := rows.Scan(&id, &e); err != nil {
			return nil, fmt.Errorf("mesh: checking characters: %w", err)
		}
		epochs[id] = e
	}
	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("mesh: checking characters: %w", err)
	}
	for _, c := range chars {
		if e, ok := epochs[c.ID]; !ok || e != c.Epoch {
			lost = append(lost, c)
		}
	}
	return lost, nil
}

// News is what other hosts did that characters played in p have to hear of:
// what waits in their inboxes, and which vehicles they have in other places
// (without the holds).
func (h *Host) News(ctx context.Context, p Place, ids []string) (inbox []Grant, elsewhere []store.Vehicle, err error) {
	if len(ids) == 0 {
		return nil, nil, nil
	}
	if inbox, err = readInbox(ctx, h.db.sql, ids); err != nil {
		return nil, nil, fmt.Errorf("mesh: reading the inbox: %w", err)
	}
	rows, err := h.db.sql.QueryContext(ctx, `SELECT id, def, owner, planet, instance, state, COALESCE(x, 0), COALESCE(y, 0), COALESCE(z, 0), locked <> 0, autolock <> 0
		FROM vehicle WHERE owner = ANY($1) AND NOT (planet = $2 AND instance = $3) ORDER BY id`, ids, p.ID, p.Instance)
	if err != nil {
		return nil, nil, fmt.Errorf("mesh: looking for vehicles elsewhere: %w", err)
	}
	defer rows.Close()
	for rows.Next() {
		var v store.Vehicle
		if err := rows.Scan(&v.ID, &v.Def, &v.Owner, &v.Planet, &v.Instance, &v.State, &v.Pos[0], &v.Pos[1], &v.Pos[2], &v.Locked, &v.AutoLock); err != nil {
			return nil, nil, fmt.Errorf("mesh: looking for vehicles elsewhere: %w", err)
		}
		elsewhere = append(elsewhere, v)
	}
	return inbox, elsewhere, rows.Err()
}

// CharacterSave is one character's part of a Save.
type CharacterSave struct {
	*Character
	// Row is nil for a write to the character's storage only.
	Row *store.Player
	// Storage is its bank and holds as they are now: rows not named here are
	// left alone.
	Storage []store.Structure
	Safe    *SafePlace // nil keeps the one there is
	Arrived bool       // the first save after a crossing: the snapshot is done with
	Release bool       // the last save: nobody plays the character any more
	Collect []string   // inbox grants that Row now includes
}

// Save is one write by a host in one place: everything in it, or nothing.
type Save struct {
	Market     *store.MarketChange
	Place      Place
	Characters []CharacterSave
	Put        []store.Structure // buildings; Planet is ignored, they stand in Place
	Delete     []string          // buildings
	Grants     []Grant           // for characters of any host
	// Vehicles of the place: made, changed and gone (store.Move). Their Planet
	// is ignored too. ErrVehicleStale: one of them was written since.
	Make, Vehicles, Drop []store.Vehicle
	Notes                []store.Note // for whoever owned one
}

// Save writes s if h still may. After any error nothing was written, unless
// the answer to the commit was lost; saving the present state again is right in
// both cases. ErrNotOwner is final: stop playing the character.
func (h *Host) Save(ctx context.Context, s Save) error {
	chars := slices.Clone(s.Characters)
	slices.SortFunc(chars, func(a, b CharacterSave) int { return strings.Compare(a.ID, b.ID) })
	// Every try has its own number: one that failed may have been written, or
	// be written yet.
	for i := range chars {
		chars[i].Character.Rev++
	}
	err := h.db.tx(ctx, "saving", func(t *tx) error {
		if err := t.fence(h, s.Place); err != nil {
			return err
		}
		for i := range chars { // every player lock before any structure lock
			if chars[i].Place != s.Place {
				return ErrPlaceLost
			}
			if err := t.saveRow(h, &chars[i]); err != nil {
				return err
			}
		}
		// Structures by id, whatever is done to them.
		type write struct {
			id string
			do func() error
		}
		var writes []write
		for _, c := range chars {
			for i := range c.Storage {
				writes = append(writes, write{c.Storage[i].ID, func() error { return t.putOwn(c.token, s.Place, &c.Storage[i]) }})
			}
		}
		for i := range s.Put {
			writes = append(writes, write{s.Put[i].ID, func() error { return t.putBuilding(s.Place, &s.Put[i]) }})
		}
		for _, id := range s.Delete {
			writes = append(writes, write{id, func() error { return t.deleteBuilding(s.Place, id) }})
		}
		slices.SortStableFunc(writes, func(a, b write) int { return strings.Compare(a.id, b.id) })
		for _, w := range writes {
			if err := w.do(); err != nil {
				return err
			}
		}
		if err := s.Market.Apply(t.ctx, t.Tx); err != nil {
			return err
		}
		if err := t.putVehicles(&s); err != nil { // after every structure
			return err
		}
		for i := range s.Notes {
			if err := store.PutNote(t.ctx, t.Tx, &s.Notes[i]); err != nil {
				return err
			}
		}
		for _, g := range s.Grants {
			// Repeating a grant is harmless, even after it was collected; one
			// for a deleted character is dropped.
			who, by := g.CharacterID, `character_id`
			if g.Token != "" {
				who, by = g.Token, `token`
			}
			if _, err := t.exec(`INSERT INTO mesh_inbox (id, character_id, grant_json)
				SELECT $1, character_id, $3 FROM player WHERE `+by+` = $2 ON CONFLICT (id) DO NOTHING`, g.ID, who, g.JSON); err != nil {
				return err
			}
		}
		return t.live(h.UID)
	})
	if err != nil {
		return err
	}
	for _, c := range chars {
		if c.Release {
			h.Forget(c.Character)
		}
	}
	return nil
}

// putVehicles writes s's vehicles by id. The first write of one that came by a
// crossing ends that.
func (t *tx) putVehicles(s *Save) error {
	type write struct {
		v  store.Vehicle
		do func(*store.Vehicle) error
	}
	var ws []write
	add := func(vs []store.Vehicle, do func(*store.Vehicle) error) {
		for _, v := range vs {
			v.Planet, v.Instance = s.Place.ID, s.Place.Instance
			ws = append(ws, write{v, do})
		}
	}
	add(s.Make, func(v *store.Vehicle) error { return store.MakeVehicle(t.ctx, t.Tx, v) })
	add(s.Vehicles, func(v *store.Vehicle) error {
		if err := store.PutVehicle(t.ctx, t.Tx, v); err != nil {
			return err
		}
		_, err := t.exec(`UPDATE vehicle SET arrival_id = NULL WHERE id = $1 AND arrival_id IS NOT NULL`, v.ID)
		return err
	})
	add(s.Drop, func(v *store.Vehicle) error { return store.DropVehicle(t.ctx, t.Tx, v) })
	slices.SortStableFunc(ws, func(a, b write) int { return strings.Compare(a.v.ID, b.v.ID) })
	for i := range ws {
		if err := ws[i].do(&ws[i].v); err != nil {
			return err
		}
	}
	return nil
}

// saveRow is the fence's third statement with the row's own columns, and says
// why it was refused. The name and looks are the site's to change, not ours.
func (t *tx) saveRow(h *Host, c *CharacterSave) error {
	safe, err := safeJSON(c.Safe)
	if err != nil {
		return err
	}
	set, args := "", []any{c.Rev, safe, c.Arrived, c.Release, c.ID, h.UID, c.Epoch, c.Place.ID, c.Place.Instance}
	if c.Row != nil {
		doc, err := store.EncodePlayer(c.Row)
		if err != nil {
			return err
		}
		set = `, credits = $10, inventory = $11, equipped = $12, missions = $13, skills = $14,
			pos_x = $15, pos_y = $16, pos_z = $17, updated_ms = $18, played_ms = $18, bench_order = $19, faction = $20, faction_left = $21, standing = $22`
		args = append(args, c.Row.Credits, doc.Inventory, doc.Equipped, doc.Missions, doc.Skills,
			c.Row.Pos[0], c.Row.Pos[1], c.Row.Pos[2], time.Now().UnixMilli(), doc.BenchOrder,
			c.Row.Allegiance.Faction, c.Row.Allegiance.Left, doc.Standing)
	} else if c.Release { // since when nobody plays it (SweepParties)
		set, args = `, updated_ms = $10`, append(args, time.Now().UnixMilli())
	}
	n, err := t.exec(`UPDATE player SET save_rev = $1, safe_place = COALESCE($2, safe_place),
			arrival_id = CASE WHEN $3 OR $4 THEN NULL ELSE arrival_id END, owner_host = CASE WHEN $4 THEN NULL ELSE owner_host END`+set+`
		WHERE character_id = $5 AND owner_host = $6 AND owner_epoch = $7 AND planet = $8 AND instance = $9 AND save_rev < $1`, args...)
	if err != nil {
		return err
	}
	if n != 1 {
		if err := t.one(ErrNotOwner, `SELECT 1 FROM player WHERE character_id = $1 AND owner_host = $2 AND owner_epoch = $3`, c.ID, h.UID, c.Epoch); err != nil {
			return err
		}
		return ErrStale
	}
	if len(c.Collect) > 0 {
		// Only the owner collects, so one that is already collected was so by a
		// save whose answer was lost. Row has it either way.
		if _, err := t.exec(`UPDATE mesh_inbox SET collected_ms = `+dbNow+`
			WHERE character_id = $1 AND id = ANY($2) AND collected_ms IS NULL`, c.ID, c.Collect); err != nil {
			return err
		}
	}
	return nil
}

func safeJSON(s *SafePlace) (any, error) {
	if s == nil {
		return nil, nil
	}
	b, err := json.Marshal(s)
	return string(b), err
}

// putOwn writes one of a character's bank and hold rows. They are the
// character's wherever it is; Planet only records where it last was.
func (t *tx) putOwn(token string, p Place, st *store.Structure) error {
	if st.Owner != token || !strings.HasPrefix(st.ID, "bank:") && !strings.HasPrefix(st.ID, "cargo:") {
		return fmt.Errorf("%q is not this character's storage", store.LogKey(st.ID))
	}
	return t.put(p, st, `structure.owner = excluded.owner`)
}

func (t *tx) putBuilding(p Place, st *store.Structure) error {
	if strings.HasPrefix(st.ID, "bank:") || strings.HasPrefix(st.ID, "cargo:") {
		return fmt.Errorf("%q is a character's, not a building", store.LogKey(st.ID))
	}
	return t.put(p, st, `structure.planet = excluded.planet AND structure.instance = excluded.instance`)
}

func (t *tx) deleteBuilding(p Place, id string) error {
	_, err := t.exec(`DELETE FROM structure WHERE id = $1 AND planet = $2 AND instance = $3
		AND id NOT LIKE 'bank:%' AND id NOT LIKE 'cargo:%'`, id, p.ID, p.Instance)
	return err
}

// put upserts st in p; an existing row is changed only where only holds.
func (t *tx) put(p Place, st *store.Structure, only string) error {
	stacks, err := store.EncodeStacks(st.Stacks)
	if err != nil {
		return err
	}
	return t.one(ErrIDTaken, `INSERT INTO structure (id, owner, owner_name, item, x, y, z, yaw, placed_ms, stacks, machine, planet, instance)
		VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
		ON CONFLICT (id) DO UPDATE SET owner = excluded.owner, owner_name = excluded.owner_name, item = excluded.item,
			x = excluded.x, y = excluded.y, z = excluded.z, yaw = excluded.yaw, placed_ms = excluded.placed_ms,
			stacks = excluded.stacks, machine = excluded.machine, planet = excluded.planet, instance = excluded.instance
		WHERE `+only,
		st.ID, st.Owner, st.OwnerName, st.Item, st.Pos[0], st.Pos[1], st.Pos[2], st.Yaw, st.PlacedMs, string(stacks), st.Machine, p.ID, p.Instance)
}

// EditCharacter is the site's edit of a character nobody plays. ErrHeld: a
// live host has it, and has to end the session first. Otherwise what the
// player drops before that host notices would exist twice (#284).
func (d *DB) EditCharacter(ctx context.Context, token, name, hair, skin, suit, bodyID string) error {
	return d.tx(ctx, "editing a character", func(t *tx) error {
		const owner = `SELECT COALESCE(owner_host, '') FROM player WHERE token = $1`
		read := func(q string) (host string, err error) {
			if err = t.row(q, token).Scan(&host); errors.Is(err, sql.ErrNoRows) {
				err = ErrNoCharacter
			}
			return host, err
		}
		// The host before the character, as everywhere: a renewal under way is
		// waited for, and none comes in between.
		host, err := read(owner)
		if err != nil {
			return err
		}
		if err := t.lockHosts("", host); err != nil {
			return err
		}
		// This lock holds off a login until the edit is in.
		now, err := read(owner + ` FOR UPDATE`)
		if err != nil {
			return err
		}
		if now != "" && now != host {
			return ErrHeld // taken this moment
		}
		if now != "" {
			if err := t.dead(now); err != nil {
				return err
			}
		}
		return store.EditCharacterIn(ctx, t.Tx, token, name, hair, skin, suit, bodyID)
	})
}
