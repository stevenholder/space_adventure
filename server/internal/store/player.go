package store

import (
	"bytes"
	"context"
	"crypto/rand"
	"database/sql"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"maps"
	"slices"
	"strings"
	"time"
)

// Stack is one inventory slot: an item id and how many of it — or, for a
// unique item (Phase 29, defs.Item.Unique), ONE instance: UID != 0, Qty 1,
// and the instance's own quality (1–100), durability, maker (the
// crafter's character name, "" for vendor and loot) and skin. Comparable
// on purpose (== is how a stack is matched).
// Phase 32: a weapon's `mods` holds its fitted attachments, each a whole
// nested instance with its `slot`.
type Stack struct {
	Item    string `json:"item"`
	Qty     int    `json:"qty"`
	UID     int64  `json:"uid,omitempty"`
	Quality int    `json:"quality,omitempty"`
	Dur     int    `json:"dur,omitempty"`
	DurMax  int    `json:"dur_max,omitempty"`
	Maker   string `json:"maker,omitempty"`
	Skin    string `json:"skin,omitempty"`
	// Grade (Phase 33) is a stackable material's grade, 1–5; 0 and 1 are
	// the same grade (1 is written as absent, so a grade-1 stack keeps the
	// Phase 29 shape). Stacks of one item and different grades never merge.
	Grade int `json:"grade,omitempty"`
	// Phase 32 (GDD "Weapon customization"): a weapon instance's fitted
	// attachments, each a whole instance carrying the Slot it is fitted
	// in; Ammo is the ammo item the weapon loads ("" = its def's
	// ammo_item). A weapon with neither is exactly the Phase 29 one.
	// Mods is a pointer so Stack stays comparable: never mutated in place
	// (WithFitted builds a new list), nil when nothing is fitted.
	Mods *[]Stack `json:"mods,omitempty"`
	Slot string   `json:"slot,omitempty"`
	Ammo string   `json:"ammo,omitempty"`
	// Uses (loop defaults, 2026-12-20) is a weapon instance's shots or
	// swings since its last durability point (sim.UseUID): it rides the
	// instance through the store, a reconnect, a restart and a trade, so a
	// short session still wears the gun. Absent (0) in older saves.
	Uses int `json:"uses,omitempty"`
}

// Fitted is the attachments fitted to st (nil when none).
func (st Stack) Fitted() []Stack {
	if st.Mods == nil {
		return nil
	}
	return *st.Mods
}

// WithFitted is st with exactly list fitted (a fresh copy; none = nil).
func (st Stack) WithFitted(list []Stack) Stack {
	if len(list) == 0 {
		st.Mods = nil
		return st
	}
	cp := slices.Clone(list)
	st.Mods = &cp
	return st
}

// UnmarshalJSON reads every Phase 29+ shape; an empty or absent mods list
// is nil, so a loaded bare weapon equals a minted one.
func (st *Stack) UnmarshalJSON(b []byte) error {
	type plain Stack
	var raw struct {
		plain
		Mods []Stack `json:"mods"`
	}
	if err := json.Unmarshal(b, &raw); err != nil {
		return err
	}
	*st = Stack(raw.plain)
	st.Mods = nil
	*st = st.WithFitted(raw.Mods)
	return nil
}

// Instance reports whether st is a unique item's instance.
func (st Stack) Instance() bool { return st.UID != 0 }

// MarshalJSON writes a stack as {item, qty} and an instance with EVERY
// instance field — a dur of 0 is a broken item, not an absent one, and
// mods is [] until Phase 32 fills it.
func (st Stack) MarshalJSON() ([]byte, error) {
	if st.UID == 0 {
		return json.Marshal(struct {
			Item  string `json:"item"`
			Qty   int    `json:"qty"`
			Skin  string `json:"skin,omitempty"`
			Grade int    `json:"grade,omitempty"`
			// Market orders have no instance yet. Preserve their minimum
			// condition and quality, and the hull of a vehicle preview.
			Quality int `json:"quality,omitempty"`
			Dur     int `json:"dur,omitempty"`
			DurMax  int `json:"dur_max,omitempty"`
		}{st.Item, st.Qty, st.Skin, gradeOut(st.Grade), st.Quality, st.Dur, st.DurMax})
	}
	mods := st.Fitted()
	if mods == nil {
		mods = []Stack{}
	}
	return json.Marshal(struct {
		Item    string  `json:"item"`
		Qty     int     `json:"qty"`
		UID     int64   `json:"uid"`
		Quality int     `json:"quality"`
		Dur     int     `json:"dur"`
		DurMax  int     `json:"dur_max"`
		Maker   string  `json:"maker"`
		Skin    string  `json:"skin"`
		Mods    []Stack `json:"mods"`
		Slot    string  `json:"slot,omitempty"` // Phase 32: a fitted attachment's slot
		Ammo    string  `json:"ammo,omitempty"` // Phase 32: the ammo a weapon loads
		Uses    int     `json:"uses,omitempty"` // loop defaults: shots/swings toward the next wear point
	}{st.Item, st.Qty, st.UID, st.Quality, st.Dur, st.DurMax, st.Maker, st.Skin, mods, st.Slot, st.Ammo, st.Uses})
}

// Stacks is a list of stacks as it goes on the wire: a nil list (an empty
// bag, chest, hold, bank or machine buffer) is written as [] and never as
// null, so a reader can always iterate it. Every stack list a cmd_result or
// event carries is a Stacks (Player.Inventory, Structure.Stacks, the machine
// buffers); a bare []Stack is converted with Stacks(x) where it is sent.
type Stacks []Stack

// MarshalJSON writes a nil list as [].
func (s Stacks) MarshalJSON() ([]byte, error) {
	if s == nil {
		return []byte("[]"), nil
	}
	return json.Marshal([]Stack(s))
}

// gradeOut is a grade as written: 1 (and 0) absent.
func gradeOut(g int) int {
	if g <= 1 {
		return 0
	}
	return g
}

// StacksVersion is the inventory / equipped / chest JSON shape (Phase 29):
// v1 was a bare array of {item, qty} (and equipped a slot → item id map);
// v2 wraps them as {"v":2,"stacks":[…]} / {"v":2,"slots":{slot: stack}}.
// Reading takes either; writing is always v2. The rows are migrated to
// instances by the server on load (sim.Normalize), which needs the
// registry the store does not have.
// ponytail: JSON columns kept — move items to rows when the market
// (Phase 34) needs to query them.
const StacksVersion = 2

// EncodeStacks is the v2 column text for a bag or a chest.
func EncodeStacks(stacks []Stack) ([]byte, error) {
	if stacks == nil {
		stacks = []Stack{}
	}
	return json.Marshal(struct {
		V      int     `json:"v"`
		Stacks []Stack `json:"stacks"`
	}{StacksVersion, stacks})
}

// DecodeStacks reads a bag or chest column in either shape.
func DecodeStacks(raw []byte) ([]Stack, error) {
	var out []Stack
	var err error
	if t := bytes.TrimSpace(raw); len(t) > 0 && t[0] == '[' {
		err = json.Unmarshal(t, &out)
	} else {
		var v2 struct {
			Stacks []Stack `json:"stacks"`
		}
		err = json.Unmarshal(raw, &v2)
		out = v2.Stacks
	}
	return out, err
}

// encodeEquipped is the v2 equipped column.
func encodeEquipped(eq map[string]Stack) ([]byte, error) {
	if eq == nil {
		eq = map[string]Stack{}
	}
	return json.Marshal(struct {
		V     int              `json:"v"`
		Slots map[string]Stack `json:"slots"`
	}{StacksVersion, eq})
}

// decodeEquipped reads either shape: v1 slot → item id becomes slot →
// {item} (UID 0), which the server's load migration resolves to the bag's
// instance.
func decodeEquipped(raw []byte) (map[string]Stack, error) {
	var probe map[string]json.RawMessage
	if err := json.Unmarshal(raw, &probe); err != nil {
		return nil, err
	}
	if _, v2 := probe["v"]; v2 {
		var eq struct {
			Slots map[string]Stack `json:"slots"`
		}
		err := json.Unmarshal(raw, &eq)
		return eq.Slots, err
	}
	out := make(map[string]Stack, len(probe))
	for slot, v := range probe {
		var id string
		if err := json.Unmarshal(v, &id); err != nil {
			return nil, err
		}
		if id != "" {
			out[slot] = Stack{Item: id, Qty: 1}
		}
	}
	return out, nil
}

// Player is one row of the `player` table (schema pinned in
// docs/ARCHITECTURE.md, "The `player` table").
//
// Token is a BEARER STRING, not authentication: whoever holds it is this
// player (docs/PROTOCOL.md, "Identity token"). It exists so a reconnect
// restores your own progress, and so the seam real accounts slot into exists
// before there is anything worth stealing.
type Player struct {
	BenchOrder *BenchOrder
	ForgeOrder *BenchOrder
	Token      string
	// CharacterID names the character where the token must not appear: mesh
	// records, streams, metrics (docs/SERVER-MESH.md). Written when the row is
	// created and never changed.
	CharacterID string
	Name        string
	Credits     int64
	Inventory   Stacks
	// Equipped is slot → the worn instance (or {item} for a stackable worn
	// item, the mod). The instance stays in Inventory too: a worn slot is
	// a view of something carried, matched by uid.
	Equipped map[string]Stack
	Pos      [3]float64
	// Planet (Phase 29) is the planet Pos is on; "" saves as DefaultPlanet.
	Planet string
	// Missions is per-mission progress keyed by mission id (Phase 10).
	Missions map[string]*MissionState
	// Skills is Phase 11's sheet: XP per skill id, and the POIs this
	// player has permanently discovered (Recon pays each exactly once).
	Skills SkillsState
	// Allegiance is whom the character fights for (docs/GDD.md "Factions and
	// standing").
	Allegiance Allegiance
	// AccountID owns the row, "" for a guest (NULL). Read-only to
	// PutPlayer on an existing row: SetPlayerAccount owns it.
	AccountID string
	// Safe is where the character comes back, nil for the place's port. A mesh
	// host saves its own (mesh.CharacterSave) and leaves this alone.
	Safe *SafePlace
	// Body is the character's model + gender id; "" saves as char.player.
	Body string
	// Hair is the character's hair piece id (Phase 17); "" saves as hair.none.
	Hair string
	// Skin and Suit are palette ids (Phase 21); "" saves as the default.
	Skin      string
	Suit      string
	CreatedMs int64
	UpdatedMs int64
}

// SafePlace is where a character comes back.
type SafePlace struct {
	Place string     `json:"place"`
	Pos   [3]float64 `json:"pos"`
	Quat  [4]float64 `json:"quat"`
	Foot  bool       `json:"foot,omitempty"` // Pos is the body's own, not its ship's
	// Vehicle and Seat are what it sat in (docs/VEHICLES.md "Signing out").
	Vehicle string `json:"vehicle,omitempty"`
	Seat    uint16 `json:"seat,omitempty"`
}

// Clone is p with every map, slice and mission copied, so the copy can be
// read with no lock held while the original keeps changing.
func (p Player) Clone() Player {
	p.Inventory = slices.Clone(p.Inventory)
	if p.Safe != nil {
		safe := *p.Safe
		p.Safe = &safe
	}
	p.BenchOrder, p.ForgeOrder = p.BenchOrder.clone(), p.ForgeOrder.clone()
	p.Equipped = maps.Clone(p.Equipped)
	if p.Missions != nil {
		ms := make(map[string]*MissionState, len(p.Missions))
		for k, m := range p.Missions {
			if m != nil {
				c := *m
				m = &c
			}
			ms[k] = m
		}
		p.Missions = ms
	}
	p.Skills.XP = maps.Clone(p.Skills.XP)
	p.Skills.Discovered = slices.Clone(p.Skills.Discovered)
	p.Allegiance = p.Allegiance.Clone()
	return p
}

// Allegiance is a character's faction, columns faction and faction_left, and its
// standing with all of them, column standing.
type Allegiance struct {
	Faction string `json:"faction,omitempty"` // "" for none
	Left    int64  `json:"left,omitempty"`    // when it left the last one, unix seconds
	Standing
}

// Standing is the standing column.
type Standing struct {
	With map[string]int `json:"with,omitempty"` // by faction, -100 to 100, 0 left out
	// Today is what Day (days since 1970, UTC) has given already, by reason and
	// faction: some of it is capped.
	Day   int64          `json:"day,omitempty"`
	Today map[string]int `json:"today,omitempty"`
}

// Clone is a with its maps copied.
func (a Allegiance) Clone() Allegiance {
	a.With, a.Today = maps.Clone(a.With), maps.Clone(a.Today)
	return a
}

// SkillsState is the whole skill sheet.
type SkillsState struct {
	XP         map[string]int64 `json:"xp,omitempty"`
	Discovered []string         `json:"discovered,omitempty"`
}

// MissionState is one mission's progress for one player.
type MissionState struct {
	Active bool `json:"active"`
	Count  int  `json:"count"`
	Done   int  `json:"done"`
	// ReadyMs is the unix time from which it can be taken again (0: any time).
	ReadyMs int64 `json:"ready_ms,omitempty"`
}

// DefaultPlanet is what a row without a planet is saved as. The migrations'
// column default is 'home', the starter world before Haven: a row that says so
// is from there (docs/HAVEN.md "A database from the old planet").
const DefaultPlanet = "haven"

// DefaultBody is every player's body until they pick another (Phase 16).
const DefaultBody = "char.player"

// DefaultHair is no hair (Phase 17, migration 006's column default).
const DefaultHair = "hair.none"

// DefaultSkin and DefaultSuit are the bodies as baked (Phase 21,
// migration 007's column defaults).
const (
	DefaultSkin = "skin.01"
	DefaultSuit = "suit.slate"
)

// NewCharacterID makes a character's public id.
func NewCharacterID() string {
	var b [16]byte
	rand.Read(b[:]) // never fails (crypto/rand)
	return hex.EncodeToString(b[:])
}

// ErrNameTaken is the player_character_name index refusing a character name
// another account-owned row already has (case-insensitive).
var ErrNameTaken = errors.New("store: character name taken")

const playerColumns = `token, name, credits, inventory, equipped, missions, skills, pos_x, pos_y, pos_z, created_ms, updated_ms, body, hair, skin, suit, planet, character_id, bench_order, faction, faction_left, standing`

// playerSelect reads account_id last; NULL (a guest) scans as "".
const playerSelect = `SELECT ` + playerColumns + `, COALESCE(account_id, ''), safe_place FROM player`

// GetPlayer returns the row for token, or (nil, nil) when there is none.
// Absence is not an error: a first-time token is the normal case, and making
// the caller distinguish sql.ErrNoRows from a real failure is how a database
// outage gets silently treated as "new player" and wipes someone's progress.
func (s *Store) GetPlayer(ctx context.Context, token string) (*Player, error) {
	return ReadPlayer(ctx, s.DB, token)
}

// Queryer is *sql.DB or *sql.Tx.
type Queryer interface {
	QueryContext(context.Context, string, ...any) (*sql.Rows, error)
	QueryRowContext(context.Context, string, ...any) *sql.Row
}

// ReadPlayer is GetPlayer inside a caller's transaction.
func ReadPlayer(ctx context.Context, q Queryer, token string) (*Player, error) {
	p, err := scanPlayer(q.QueryRowContext(ctx, playerSelect+` WHERE token = $1`, token))
	if errors.Is(err, sql.ErrNoRows) {
		return nil, nil
	}
	return p, err
}

// scanner is *sql.Row or *sql.Rows.
type scanner interface{ Scan(dest ...any) error }

// scanPlayer reads one playerSelect row. sql.ErrNoRows comes back unwrapped
// so GetPlayer can tell absence from failure.
func scanPlayer(row scanner) (*Player, error) {
	var p Player
	var inventory, equipped, missions, skillsCol, order, standing string
	var safe sql.NullString
	err := row.Scan(&p.Token, &p.Name, &p.Credits, &inventory, &equipped, &missions, &skillsCol,
		&p.Pos[0], &p.Pos[1], &p.Pos[2], &p.CreatedMs, &p.UpdatedMs, &p.Body, &p.Hair, &p.Skin, &p.Suit, &p.Planet, &p.CharacterID, &order,
		&p.Allegiance.Faction, &p.Allegiance.Left, &standing, &p.AccountID, &safe)
	if errors.Is(err, sql.ErrNoRows) {
		return nil, err
	}
	if err != nil {
		return nil, fmt.Errorf("store: selecting player: %w", err)
	}

	// A row whose JSON will not parse is corrupt, not empty. Returning an
	// error keeps the session ephemeral instead of handing the player a blank
	// inventory and then overwriting the real one on the next save.
	if safe.Valid {
		if err := json.Unmarshal([]byte(safe.String), &p.Safe); err != nil {
			return nil, fmt.Errorf("store: player %s has an unreadable safe place: %w", LogID(p.Token), err)
		}
	}
	var trays stationOrders
	if err := json.Unmarshal([]byte(order), &trays); err != nil {
		return nil, fmt.Errorf("store: invalid bench order: %w", err)
	}
	p.BenchOrder, p.ForgeOrder = trays.BenchOrder, trays.Forge
	if p.Inventory, err = DecodeStacks([]byte(inventory)); err != nil {
		return nil, fmt.Errorf("store: player %s has unreadable inventory: %w", LogID(p.Token), err)
	}
	if p.Equipped, err = decodeEquipped([]byte(equipped)); err != nil {
		return nil, fmt.Errorf("store: player %s has unreadable equipped: %w", LogID(p.Token), err)
	}
	if err := json.Unmarshal([]byte(missions), &p.Missions); err != nil {
		return nil, fmt.Errorf("store: player %s has unreadable missions: %w", LogID(p.Token), err)
	}
	if err := json.Unmarshal([]byte(skillsCol), &p.Skills); err != nil {
		return nil, fmt.Errorf("store: player %s has unreadable skills: %w", LogID(p.Token), err)
	}
	if err := json.Unmarshal([]byte(standing), &p.Allegiance.Standing); err != nil {
		return nil, fmt.Errorf("store: player %s has an unreadable standing: %w", LogID(p.Token), err)
	}
	if p.Inventory == nil {
		p.Inventory = []Stack{}
	}
	if p.Equipped == nil {
		p.Equipped = map[string]Stack{}
	}
	if p.Missions == nil {
		p.Missions = map[string]*MissionState{}
	}
	if p.Skills.XP == nil {
		p.Skills.XP = map[string]int64{}
	}
	return &p, nil
}

// PlayerJSON is a player row's JSON columns.
type PlayerJSON struct{ Inventory, Equipped, Missions, Skills, BenchOrder, Standing string }

// EncodePlayer renders p's JSON columns.
func EncodePlayer(p *Player) (out PlayerJSON, err error) {
	inventory, err := EncodeStacks(p.Inventory)
	if err != nil {
		return out, fmt.Errorf("store: encoding inventory: %w", err)
	}
	equipped, err := encodeEquipped(p.Equipped)
	if err != nil {
		return out, fmt.Errorf("store: encoding equipped: %w", err)
	}
	missions := []byte("{}")
	if p.Missions != nil {
		if missions, err = json.Marshal(p.Missions); err != nil {
			return out, fmt.Errorf("store: encoding missions: %w", err)
		}
	}
	skills, err := json.Marshal(p.Skills)
	if err != nil {
		return out, fmt.Errorf("store: encoding skills: %w", err)
	}
	var trays *stationOrders
	if p.BenchOrder != nil || p.ForgeOrder != nil {
		trays = &stationOrders{BenchOrder: p.BenchOrder, Forge: p.ForgeOrder}
	}
	order, err := json.Marshal(trays)
	if err != nil {
		return out, err
	}
	standing, err := json.Marshal(p.Allegiance.Standing)
	if err != nil {
		return out, fmt.Errorf("store: encoding standing: %w", err)
	}
	return PlayerJSON{string(inventory), string(equipped), string(missions), string(skills), string(order), string(standing)}, nil
}

// CreatePlayer inserts p's row; one that already exists is an error and stays
// as it is.
func (s *Store) CreatePlayer(ctx context.Context, p *Player) error {
	return putPlayer(ctx, s.DB, p, true)
}

// PutPlayer inserts or updates the row for p.Token, stamping UpdatedMs.
//
// One statement, ON CONFLICT DO UPDATE — supported by both engines
// (SQLite >= 3.24 and Postgres), so there is no dialect branch here. Never
// called from the tick loop: see docs/ARCHITECTURE.md, "Persistence".
func (s *Store) PutPlayer(ctx context.Context, p *Player) error {
	return putPlayer(ctx, s.DB, p, false)
}

func putPlayer(ctx context.Context, db execer, p *Player, createOnly bool) error {
	doc, err := EncodePlayer(p)
	if err != nil {
		return err
	}

	now := time.Now().UnixMilli()
	if p.CreatedMs == 0 {
		p.CreatedMs = now
	}
	p.UpdatedMs = now
	if p.Body == "" {
		p.Body = DefaultBody
	}
	if p.Hair == "" {
		p.Hair = DefaultHair
	}
	if p.Skin == "" {
		p.Skin = DefaultSkin
	}
	if p.Suit == "" {
		p.Suit = DefaultSuit
	}
	if p.Planet == "" {
		p.Planet = DefaultPlanet
	}
	if p.CharacterID == "" {
		p.CharacterID = NewCharacterID()
	}

	// character_id and account_id are written on INSERT only, so a new character is created
	// owned in one statement (the name index checks it there); the update
	// arm leaves it alone, so a game save never orphans or re-homes a row.
	var safe any
	if p.Safe != nil {
		b, err := json.Marshal(p.Safe)
		if err != nil {
			return fmt.Errorf("store: encoding a safe place: %w", err)
		}
		safe = string(b)
	}
	query := `INSERT INTO player (` + playerColumns + `, account_id, safe_place)
		 VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21, $22, NULLIF($23, ''), $24)`
	if !createOnly {
		query += ` ON CONFLICT (token) DO UPDATE SET
		   name = $2, credits = $3, inventory = $4, equipped = $5,
		   missions = $6, skills = $7, pos_x = $8, pos_y = $9, pos_z = $10, updated_ms = $12,
		   body = $13, hair = $14, skin = $15, suit = $16, planet = $17, bench_order = $19,
		   faction = $20, faction_left = $21, standing = $22, safe_place = $24`
	}
	_, err = db.ExecContext(ctx, query,
		p.Token, p.Name, p.Credits, doc.Inventory, doc.Equipped, doc.Missions, doc.Skills,
		p.Pos[0], p.Pos[1], p.Pos[2], p.CreatedMs, p.UpdatedMs, p.Body, p.Hair, p.Skin, p.Suit, p.Planet, p.CharacterID, doc.BenchOrder,
		p.Allegiance.Faction, p.Allegiance.Left, doc.Standing, p.AccountID, safe)
	if err != nil {
		if isUnique(err) {
			return ErrNameTaken
		}
		return fmt.Errorf("store: upserting player: %w", err)
	}
	return nil
}

// isUnique reports a unique-constraint violation. Both engines say "unique"
// somewhere in the message; matching the text beats importing two driver
// error types.
func isUnique(err error) bool {
	return strings.Contains(strings.ToLower(err.Error()), "unique")
}
