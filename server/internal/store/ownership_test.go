package store

import (
	"context"
	"os"
	"path/filepath"
	"testing"
)

// before012 is a database at migration 011, as the build before wrote it.
func before012(t *testing.T, s *Store) {
	t.Helper()
	ctx := context.Background()
	if _, err := s.DB.ExecContext(ctx, `CREATE TABLE schema_version (version INTEGER PRIMARY KEY, applied_ms BIGINT NOT NULL)`); err != nil {
		t.Fatal(err)
	}
	all, err := s.loadMigrations()
	if err != nil {
		t.Fatal(err)
	}
	for _, m := range all {
		if m.version < 12 {
			if err := s.applyMigration(ctx, m); err != nil {
				t.Fatal(m.name, err)
			}
		}
	}
	for _, q := range []string{
		oldPut("t1", "Kade", 7, `'acc'`), oldPut("t2", "Vex", 8, `'acc'`), oldPut("g1", "KADE", 9, `NULL`),
		`INSERT INTO structure (id, owner, owner_name, item, x, y, z, yaw, placed_ms, stacks, planet, machine)
		 VALUES ('s_1', 't1', 'Kade', 'structure.chest', 1, 2, 3, 0, 5, '[]', 'home', '')`,
	} {
		if _, err := s.DB.ExecContext(ctx, q); err != nil {
			t.Fatal(err)
		}
	}
}

// oldPut is PutPlayer's statement in the build before 012.
func oldPut(token, name string, credits int, account string) string {
	return `INSERT INTO player (token, name, credits, inventory, equipped, missions, skills, pos_x, pos_y, pos_z, created_ms, updated_ms, body, hair, skin, suit, planet, account_id)
	 VALUES ('` + token + `', '` + name + `', ` + string(rune('0'+credits)) + `, '[{"item":"mat.parts","qty":3}]', '{}', '{}', '{"xp":{"mining":4}}', 1.5, 2.5, 3.5, 11, 12, 'char.ubc', 'hair.crop', 'skin.03', 'suit.red', 'home', ` + account + `)
	 ON CONFLICT (token) DO UPDATE SET credits = excluded.credits, inventory = excluded.inventory`
}

// Migration 012 keeps every row, gives each character its own id, keeps the
// name index, and leaves the tables usable for the build before it.
func TestMigrateOwnership(t *testing.T) {
	run := func(t *testing.T, s *Store) {
		ctx := context.Background()
		before012(t, s)
		if err := s.Migrate(ctx); err != nil {
			t.Fatal(err)
		}
		ids := map[string]bool{}
		for token, credits := range map[string]int64{"t1": 7, "t2": 8, "g1": 9} {
			p, err := s.GetPlayer(ctx, token)
			if err != nil || p == nil {
				t.Fatalf("%s: %v, %v", token, p, err)
			}
			if p.Credits != credits || len(p.Inventory) != 1 || p.Skills.XP["mining"] != 4 || p.Pos != [3]float64{1.5, 2.5, 3.5} ||
				p.CreatedMs != 11 || p.Body != "char.ubc" || p.Hair != "hair.crop" || p.Skin != "skin.03" || p.Suit != "suit.red" ||
				(p.AccountID == "acc") != (token != "g1") {
				t.Errorf("%s changed: %+v", token, p)
			}
			ids[p.CharacterID] = true
		}
		if len(ids) != 3 || ids[""] {
			t.Fatalf("character ids %v; want three different ones", ids)
		}
		var instance int
		if err := s.DB.QueryRowContext(ctx, `SELECT instance FROM structure WHERE id = 's_1' AND planet = 'home'`).Scan(&instance); err != nil || instance != 0 {
			t.Fatalf("the chest: instance %d, %v", instance, err)
		}
		if err := s.PutPlayer(ctx, character("t9", "kade", "other")); err != ErrNameTaken {
			t.Fatalf("the name index is gone: %v", err)
		}

		// The build before 012, rolled back onto this database.
		kept, _ := s.GetPlayer(ctx, "t1")
		for _, q := range []string{oldPut("t1", "Kade", 5, `'acc'`), oldPut("t3", "Nova", 6, `'acc'`)} {
			if _, err := s.DB.ExecContext(ctx, q); err != nil {
				t.Fatalf("the older build cannot write: %v", err)
			}
		}
		p, _ := s.GetPlayer(ctx, "t1")
		made, _ := s.GetPlayer(ctx, "t3")
		if p.Credits != 5 || p.CharacterID != kept.CharacterID || made.CharacterID == "" {
			t.Fatalf("after the older build: %+v, %+v", p, made)
		}

		// A save never changes the id, whatever the copy says.
		p.CharacterID = "forged"
		if err := s.PutPlayer(ctx, p); err != nil {
			t.Fatal(err)
		}
		if p, _ = s.GetPlayer(ctx, "t1"); p.CharacterID != kept.CharacterID {
			t.Fatal("a save changed the character id")
		}
	}
	t.Run("sqlite", func(t *testing.T) {
		s, err := Open("sqlite://" + filepath.Join(t.TempDir(), "old.db"))
		if err != nil {
			t.Fatal(err)
		}
		defer s.Close()
		run(t, s)
	})
	t.Run("postgres", func(t *testing.T) {
		dsn := os.Getenv("TEST_DATABASE_URL")
		if dsn == "" {
			t.Skip("TEST_DATABASE_URL not set; run `make test-pg`")
		}
		s, err := Open(dsn)
		if err != nil {
			t.Fatal(err)
		}
		ResetPostgres(s)
		t.Cleanup(func() { ResetPostgres(s); s.Close() })
		run(t, s)
	})
}

// Deleting a character takes its mesh rows; editing one raises its epoch.
func TestOwnershipFollowsDeleteAndEdit(t *testing.T) {
	eachEngine(t, func(t *testing.T, s *Store) {
		ctx := context.Background()
		for _, tok := range []string{"t1", "t2"} {
			p := character(tok, "N"+tok, "acc")
			p.CharacterID = "id-" + tok
			if err := s.PutPlayer(ctx, p); err != nil {
				t.Fatal(err)
			}
			for _, q := range []string{
				`INSERT INTO mesh_party (party_id, character_id, joined_ms) VALUES ('p', $1, 1)`,
				`INSERT INTO mesh_inbox (id, character_id, grant_json) VALUES ($1, $1, '{}')`,
			} {
				if _, err := s.DB.ExecContext(ctx, q, p.CharacterID); err != nil {
					t.Fatal(err)
				}
			}
		}
		left := func() (n int) {
			if err := s.DB.QueryRowContext(ctx, `SELECT (SELECT count(*) FROM mesh_party) + (SELECT count(*) FROM mesh_inbox)`).Scan(&n); err != nil {
				t.Fatal(err)
			}
			return n
		}
		if _, err := s.DB.ExecContext(ctx, `UPDATE player SET owner_host = 'h', arrival_id = 'a'`); err != nil {
			t.Fatal(err)
		}
		if err := s.EditCharacter(ctx, "t1", "New", "hair.none", "skin.01", "suit.slate", "char.player"); err != nil {
			t.Fatal(err)
		}
		var epoch int
		if err := s.DB.QueryRowContext(ctx, `SELECT owner_epoch FROM player WHERE token = 't1'`).Scan(&epoch); err != nil || epoch != 1 {
			t.Fatalf("epoch after an edit: %d, %v; want 1", epoch, err)
		}
		var free bool
		if err := s.DB.QueryRowContext(ctx, `SELECT owner_host IS NULL AND arrival_id IS NULL FROM player WHERE token = 't1'`).Scan(&free); err != nil || !free {
			t.Fatalf("an edited character still has an owner (%v)", err)
		}
		if err := s.DeletePlayer(ctx, "t1"); err != nil {
			t.Fatal(err)
		}
		if n := left(); n != 2 {
			t.Fatalf("%d mesh rows after deleting t1, want t2's 2", n)
		}
		if _, err := s.DeleteAccount(ctx, "acc"); err != nil {
			t.Fatal(err)
		}
		if n := left(); n != 0 {
			t.Fatalf("%d mesh rows after deleting the account, want 0", n)
		}
	})
}
