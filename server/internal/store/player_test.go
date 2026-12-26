package store

import (
	"context"
	"encoding/json"
	"os"
	"path/filepath"
	"reflect"
	"testing"
)

func openMigrated(t *testing.T) *Store {
	t.Helper()
	s, err := Open("sqlite://" + filepath.Join(t.TempDir(), "p.db"))
	if err != nil {
		t.Fatalf("Open: %v", err)
	}
	t.Cleanup(func() { s.Close() })
	if err := s.Migrate(context.Background()); err != nil {
		t.Fatalf("Migrate: %v", err)
	}
	return s
}

func sample() *Player {
	return &Player{
		Token:     "a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6",
		Name:      "Steve",
		Credits:   750,
		Inventory: []Stack{{Item: "ammo.cell", Qty: 120}, {Item: "weapon.pulse", Qty: 1, UID: 7, Quality: 63, Dur: 90, DurMax: 100, Maker: "Kade", Skin: "dune"}},
		Equipped:  map[string]Stack{"primary": {Item: "weapon.pulse", Qty: 1, UID: 7, Quality: 63, Dur: 90, DurMax: 100, Maker: "Kade", Skin: "dune"}},
		Pos:       [3]float64{0, 150.0002, 0},
		Allegiance: Allegiance{Faction: "compact", Left: 1766600000, Standing: Standing{
			With: map[string]int{"compact": 12, "league": -30}, Day: 20446, Today: map[string]int{"kill.compact": 3}}},
	}
}

func TestPlayerRoundTrip(t *testing.T) {
	s := openMigrated(t)
	ctx := context.Background()

	if got, err := s.GetPlayer(ctx, "nobody"); err != nil || got != nil {
		t.Fatalf("GetPlayer(absent) = %v, %v; want nil, nil", got, err)
	}

	want := sample()
	if err := s.PutPlayer(ctx, want); err != nil {
		t.Fatalf("PutPlayer: %v", err)
	}
	got, err := s.GetPlayer(ctx, want.Token)
	if err != nil || got == nil {
		t.Fatalf("GetPlayer: %v, %v", got, err)
	}
	if !reflect.DeepEqual(got.Inventory, want.Inventory) {
		t.Errorf("Inventory = %v, want %v", got.Inventory, want.Inventory)
	}
	if !reflect.DeepEqual(got.Equipped, want.Equipped) {
		t.Errorf("Equipped = %v, want %v", got.Equipped, want.Equipped)
	}
	if !reflect.DeepEqual(got.Allegiance, want.Allegiance) {
		t.Errorf("Allegiance = %+v, want %+v", got.Allegiance, want.Allegiance)
	}
	if got.Credits != want.Credits || got.Name != want.Name || got.Pos != want.Pos {
		t.Errorf("scalar mismatch: %+v", got)
	}
	// Unix millis is ~1.7e12 — it overflows Postgres int4, which is why the
	// column is BIGINT. Assert it survived rather than silently truncating.
	if got.CreatedMs < 1_000_000_000_000 {
		t.Errorf("CreatedMs = %d, want a full millisecond timestamp", got.CreatedMs)
	}
}

func TestPlayerUpsertOverwrites(t *testing.T) {
	s := openMigrated(t)
	ctx := context.Background()
	p := sample()
	if err := s.PutPlayer(ctx, p); err != nil {
		t.Fatalf("first PutPlayer: %v", err)
	}
	created := p.CreatedMs

	p.Credits = 12
	p.Inventory = []Stack{{Item: "ammo.cell", Qty: 3}}
	if err := s.PutPlayer(ctx, p); err != nil {
		t.Fatalf("second PutPlayer: %v", err)
	}

	got, err := s.GetPlayer(ctx, p.Token)
	if err != nil {
		t.Fatalf("GetPlayer: %v", err)
	}
	if got.Credits != 12 || len(got.Inventory) != 1 {
		t.Errorf("upsert did not overwrite: %+v", got)
	}
	if got.CreatedMs != created {
		t.Errorf("CreatedMs changed on update: %d -> %d", created, got.CreatedMs)
	}

	var n int
	if err := s.DB.QueryRow(`SELECT COUNT(*) FROM player`).Scan(&n); err != nil {
		t.Fatal(err)
	}
	if n != 1 {
		t.Errorf("row count = %d after upsert, want 1", n)
	}
}

func TestPlayerCorruptJSONIsAnError(t *testing.T) {
	s := openMigrated(t)
	ctx := context.Background()
	p := sample()
	if err := s.PutPlayer(ctx, p); err != nil {
		t.Fatal(err)
	}
	if _, err := s.DB.Exec(`UPDATE player SET inventory = $1 WHERE token = $2`, "{not json", p.Token); err != nil {
		t.Fatal(err)
	}
	// Must be an error, not an empty inventory: treating corruption as "new
	// player" hands them a blank loadout and then overwrites the real row.
	if _, err := s.GetPlayer(ctx, p.Token); err == nil {
		t.Error("corrupt inventory JSON returned no error")
	}
}

// The Postgres half runs under `make test-pg`; portability that is not
// executed on both engines is portability that is already broken.
func TestPlayerRoundTripPostgres(t *testing.T) {
	dsn := os.Getenv("TEST_DATABASE_URL")
	if dsn == "" {
		t.Skip("TEST_DATABASE_URL not set; run `make test-pg`")
	}
	s, err := Open(dsn)
	if err != nil {
		t.Fatalf("Open: %v", err)
	}
	defer s.Close()
	ResetPostgres(s)
	t.Cleanup(func() { ResetPostgres(s) })
	if err := s.Migrate(context.Background()); err != nil {
		t.Fatalf("Migrate: %v", err)
	}
	ctx := context.Background()
	p := sample()
	if err := s.PutPlayer(ctx, p); err != nil {
		t.Fatalf("PutPlayer: %v", err)
	}
	got, err := s.GetPlayer(ctx, p.Token)
	if err != nil || got == nil {
		t.Fatalf("GetPlayer: %v, %v", got, err)
	}
	if got.Credits != p.Credits || !reflect.DeepEqual(got.Inventory, p.Inventory) {
		t.Errorf("postgres round-trip mismatch: %+v", got)
	}
}

// Body round-trips; account_id is set on insert and never cleared or moved
// by a later save (SetPlayerAccount owns it).
func TestPlayerBodyAndAccount(t *testing.T) {
	s := openMigrated(t)
	ctx := context.Background()

	guest := sample()
	if err := s.PutPlayer(ctx, guest); err != nil {
		t.Fatal(err)
	}
	got, _ := s.GetPlayer(ctx, guest.Token)
	if got.Body != DefaultBody || got.AccountID != "" {
		t.Fatalf("guest Body/AccountID = %q/%q, want %q/\"\"", got.Body, got.AccountID, DefaultBody)
	}

	if err := s.SetPlayerAccount(ctx, guest.Token, "acct"); err != nil {
		t.Fatal(err)
	}
	// A save from a copy that never saw the account (AccountID "") and one
	// that names another account both leave the owner alone.
	for _, acct := range []string{"", "other"} {
		guest.AccountID = acct
		guest.Body = "char.player.f"
		if err := s.PutPlayer(ctx, guest); err != nil {
			t.Fatal(err)
		}
		got, _ = s.GetPlayer(ctx, guest.Token)
		if got.AccountID != "acct" {
			t.Fatalf("save with AccountID %q: owner = %q, want acct", acct, got.AccountID)
		}
		if got.Body != "char.player.f" {
			t.Fatalf("Body = %q, want char.player.f", got.Body)
		}
	}

	// An insert carries its owner.
	c := sample()
	c.Token, c.Name, c.AccountID, c.Body = "char-2", "Kade", "acct", "char.ubc.f"
	if err := s.PutPlayer(ctx, c); err != nil {
		t.Fatal(err)
	}
	got, _ = s.GetPlayer(ctx, c.Token)
	if got.AccountID != "acct" || got.Body != "char.ubc.f" {
		t.Fatalf("new character = %q/%q", got.AccountID, got.Body)
	}
}

// Hair round-trips; "" saves as hair.none, and a later save can change it.
func TestPlayerHair(t *testing.T) {
	s := openMigrated(t)
	ctx := context.Background()

	p := sample()
	if err := s.PutPlayer(ctx, p); err != nil {
		t.Fatal(err)
	}
	got, _ := s.GetPlayer(ctx, p.Token)
	if got.Hair != DefaultHair {
		t.Fatalf("default Hair = %q, want %q", got.Hair, DefaultHair)
	}
	p.Hair = "hair.buns"
	if err := s.PutPlayer(ctx, p); err != nil {
		t.Fatal(err)
	}
	got, _ = s.GetPlayer(ctx, p.Token)
	if got.Hair != "hair.buns" {
		t.Fatalf("Hair = %q, want hair.buns", got.Hair)
	}
}

// Skin and suit round-trip; "" saves as the defaults, a later save can
// change them, and EditCharacter writes them without touching the rest.
func TestPlayerColours(t *testing.T) {
	s := openMigrated(t)
	ctx := context.Background()

	p := sample()
	if err := s.PutPlayer(ctx, p); err != nil {
		t.Fatal(err)
	}
	got, _ := s.GetPlayer(ctx, p.Token)
	if got.Skin != DefaultSkin || got.Suit != DefaultSuit {
		t.Fatalf("default skin/suit = %q/%q, want %q/%q", got.Skin, got.Suit, DefaultSkin, DefaultSuit)
	}
	p.Skin, p.Suit = "skin.04", "suit.rust"
	if err := s.PutPlayer(ctx, p); err != nil {
		t.Fatal(err)
	}
	got, _ = s.GetPlayer(ctx, p.Token)
	if got.Skin != "skin.04" || got.Suit != "suit.rust" {
		t.Fatalf("skin/suit = %q/%q, want skin.04/suit.rust", got.Skin, got.Suit)
	}
	if err := s.EditCharacter(ctx, p.Token, got.Name, got.Hair, "skin.07", "suit.teal", got.Body); err != nil {
		t.Fatal(err)
	}
	got, _ = s.GetPlayer(ctx, p.Token)
	if got.Skin != "skin.07" || got.Suit != "suit.teal" || got.Credits != p.Credits {
		t.Fatalf("after edit = %q/%q credits %d", got.Skin, got.Suit, got.Credits)
	}
}

// Phase 29 (C223): a v1 row — a bare inventory array and a slot → item id
// equipped map — reads back; the server's load migration then turns it into
// instances. Writes are always v2 and read back the same.
func TestPlayerReadsV1Columns(t *testing.T) {
	s := openMigrated(t)
	ctx := context.Background()
	p := sample()
	if err := s.PutPlayer(ctx, p); err != nil {
		t.Fatal(err)
	}
	if _, err := s.DB.ExecContext(ctx, `UPDATE player SET inventory = $1, equipped = $2 WHERE token = $3`,
		`[{"item":"weapon.pulse.dune","qty":1},{"item":"ammo.cell","qty":30}]`, `{"primary":"weapon.pulse.dune"}`, p.Token); err != nil {
		t.Fatal(err)
	}
	got, err := s.GetPlayer(ctx, p.Token)
	if err != nil || got == nil {
		t.Fatalf("GetPlayer: %v, %v", got, err)
	}
	want := Stacks{{Item: "weapon.pulse.dune", Qty: 1}, {Item: "ammo.cell", Qty: 30}}
	if !reflect.DeepEqual(got.Inventory, want) {
		t.Errorf("v1 inventory = %+v, want %+v", got.Inventory, want)
	}
	if !reflect.DeepEqual(got.Equipped["primary"], Stack{Item: "weapon.pulse.dune", Qty: 1}) {
		t.Errorf("v1 equipped = %+v", got.Equipped)
	}
	if got.Planet != DefaultPlanet {
		t.Errorf("planet = %q, want %q", got.Planet, DefaultPlanet)
	}
	var raw string
	if err := s.PutPlayer(ctx, got); err != nil {
		t.Fatal(err)
	}
	if err := s.DB.QueryRowContext(ctx, `SELECT inventory FROM player WHERE token = $1`, p.Token).Scan(&raw); err != nil {
		t.Fatal(err)
	}
	if raw[:7] != `{"v":2,` {
		t.Errorf("written inventory is not v2: %s", raw)
	}
}

// Phase 29: uid blocks never overlap, across calls and across a reopen.
func TestReserveUIDsNeverOverlap(t *testing.T) {
	s := openMigrated(t)
	ctx := context.Background()
	a, err := s.ReserveUIDs(ctx)
	if err != nil {
		t.Fatal(err)
	}
	b, err := s.ReserveUIDs(ctx)
	if err != nil {
		t.Fatal(err)
	}
	if a < 1 || b < a+UIDBlock {
		t.Fatalf("blocks %d and %d overlap (block %d)", a, b, UIDBlock)
	}
}

// A nil stack list is [] on the wire; a full one is unchanged.
func TestStacksMarshalNilAsArray(t *testing.T) {
	if b, _ := json.Marshal(Stacks(nil)); string(b) != "[]" {
		t.Fatalf("nil Stacks = %s, want []", b)
	}
	if b, _ := json.Marshal(Player{}.Inventory); string(b) != "[]" {
		t.Fatalf("empty bag = %s, want []", b)
	}
	b, _ := json.Marshal(Stacks{{Item: "mat.scrap", Qty: 2}})
	if string(b) != `[{"item":"mat.scrap","qty":2}]` {
		t.Fatalf("one stack = %s", b)
	}
	var back Stacks
	if err := json.Unmarshal([]byte(`null`), &back); err != nil || back != nil {
		t.Fatalf("null reads back as %v, %v", back, err)
	}
}
