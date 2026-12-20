package store_test

// Issue #131: the production upgrade path for structure rows. Production
// runs a pre-Phase-29 schema (migrations 001–008) whose chests hold bare
// {item, qty} stacks and skin items (`weapon.smg.frost`). This builds that
// exact database (the 001–008 files, then rows copied from a database the
// main-branch server wrote over the wire, 2026-12-20), runs this branch's
// Migrate (009, 010) and boots the server on it twice. An external test
// package, so it can boot the server (which imports store).

import (
	"context"
	"math"
	"os"
	"path/filepath"
	"reflect"
	"sort"
	"strconv"
	"strings"
	"testing"

	"space-adventure/server/internal/server"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// mainStructureRows are the structure rows of a main-branch database: a
// chest with uniques (one a skin item) and stacks, a bench, a finished
// dock and another character's dock site part delivered. Values as the
// old server wrote them (docs/QA-STATUS.md "Upgrade path: old chest and
// structure rows").
var mainStructureRows = []struct {
	id, owner, ownerName, item string
	x, y, z, yaw               float64
	placedMs                   int64
	stacks                     string
}{
	{"s_1797789316758_fcb61fe2", "tok-a", "upga", "structure.chest", 1.9998223, 149.76096, 8.228648, -1.5700638, 1797789316758,
		`[{"item":"weapon.smg.frost","qty":1},{"item":"weapon.smg","qty":1},{"item":"armor.helmet.scout","qty":1},{"item":"tool.drill","qty":1},{"item":"mat.parts","qty":7},{"item":"ammo.cell","qty":30},{"item":"mat.ingot.iron","qty":5}]`},
	{"s_1797789319921_f0d244a3", "tok-a", "upga", "structure.bench", 6.198624, 149.7427, 6.225115, 0.0022693714, 1797789319921, `[]`},
	{"s_1797789322087_6c3c89a9", "tok-a", "upga", "structure.dock", 12.177777, 149.50029, 1.1923051, 0.6487966, 1797789322087, `[]`},
	{"s_1797789330326_aacbdf7f", "tok-b", "upgb", "site.dock", 9.720341, 149.10007, -13.218934, 1.4577203, 1797789330326,
		`[{"item":"mat.plate.steel","qty":10},{"item":"mat.core","qty":2}]`},
}

// TestUpgradeMainStructureRows: every structure keeps its id, owner,
// item, place and facing; the chest's uniques become instances (uid,
// quality, dur; the skin item is the base item with `skin`), its stacks
// are unchanged, nothing is lost or duplicated; the migrated chest is
// written back, and a second boot changes nothing.
func TestUpgradeMainStructureRows(t *testing.T) {
	t.Run("sqlite", func(t *testing.T) {
		st, err := store.Open("sqlite://" + filepath.Join(t.TempDir(), "main.db"))
		if err != nil {
			t.Fatal(err)
		}
		t.Cleanup(func() { st.Close() })
		upgradeMainRows(t, st)
	})
	t.Run("postgres", func(t *testing.T) {
		dsn := os.Getenv("TEST_DATABASE_URL")
		if dsn == "" {
			t.Skip("TEST_DATABASE_URL not set; run `make test-pg`")
		}
		st, err := store.Open(dsn)
		if err != nil {
			t.Fatal(err)
		}
		drop := func() {
			for _, tbl := range []string{"player", "account", "web_session", "link_code", "structure", "item_uid", "schema_version"} {
				st.DB.Exec(`DROP TABLE IF EXISTS ` + tbl)
			}
			st.DB.Exec(`DROP SEQUENCE IF EXISTS item_uid_seq`)
		}
		drop()
		t.Cleanup(func() { drop(); st.Close() })
		upgradeMainRows(t, st)
	})
}

// migrateToMain applies migrations 001–008 only: the schema production runs.
func migrateToMain(t *testing.T, st *store.Store) {
	t.Helper()
	ctx := context.Background()
	if _, err := st.DB.ExecContext(ctx, `CREATE TABLE IF NOT EXISTS schema_version (
  version INTEGER PRIMARY KEY, applied_ms BIGINT NOT NULL)`); err != nil {
		t.Fatal(err)
	}
	files, err := filepath.Glob("migrations/0*.sql")
	if err != nil {
		t.Fatal(err)
	}
	sort.Strings(files)
	applied := 0
	for _, f := range files {
		base := filepath.Base(f)
		v, err := strconv.Atoi(base[:3])
		if err != nil || v > 8 || strings.HasSuffix(base, ".postgres.sql") {
			continue // 001–008 have no Postgres overrides
		}
		sqlText, err := os.ReadFile(f)
		if err != nil {
			t.Fatal(err)
		}
		if _, err := st.DB.ExecContext(ctx, string(sqlText)); err != nil {
			t.Fatalf("%s: %v", base, err)
		}
		if _, err := st.DB.ExecContext(ctx, `INSERT INTO schema_version (version, applied_ms) VALUES ($1, 1)`, v); err != nil {
			t.Fatal(err)
		}
		applied++
	}
	if applied != 8 {
		t.Fatalf("applied %d main migrations, want 8", applied)
	}
}

func upgradeMainRows(t *testing.T, st *store.Store) {
	ctx := context.Background()
	migrateToMain(t, st)
	// main's structure columns: no planet, no machine.
	for _, r := range mainStructureRows {
		if _, err := st.DB.ExecContext(ctx,
			`INSERT INTO structure (id, owner, owner_name, item, x, y, z, yaw, placed_ms, stacks)
			 VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)`,
			r.id, r.owner, r.ownerName, r.item, r.x, r.y, r.z, r.yaw, r.placedMs, r.stacks); err != nil {
			t.Fatalf("main row %s: %v", r.id, err)
		}
	}
	if err := st.Migrate(ctx); err != nil {
		t.Fatalf("Migrate over a main database: %v", err)
	}

	boot := func() []store.Structure {
		t.Helper()
		w, err := server.New(terrain.Generate(1337), 1337)
		if err != nil {
			t.Fatal(err)
		}
		if err := w.SetStore(st); err != nil {
			t.Fatalf("boot on the upgraded database: %v", err)
		}
		rows, err := st.ListStructures(ctx)
		if err != nil {
			t.Fatal(err)
		}
		return rows
	}
	rows := boot()

	if len(rows) != len(mainStructureRows) {
		t.Fatalf("%d rows after boot, want %d: %+v", len(rows), len(mainStructureRows), rows)
	}
	byID := map[string]store.Structure{}
	for _, r := range rows {
		byID[r.ID] = r
	}
	for _, m := range mainStructureRows {
		r, ok := byID[m.id]
		if !ok {
			t.Fatalf("structure %s lost", m.id)
		}
		// REAL is float4 on Postgres: a centimetre / a milliradian.
		near := func(a, b, tol float64) bool { return math.Abs(a-b) <= tol }
		if r.Owner != m.owner || r.OwnerName != m.ownerName || r.Item != m.item || r.PlacedMs != m.placedMs ||
			!near(r.Pos[0], m.x, 0.01) || !near(r.Pos[1], m.y, 0.01) || !near(r.Pos[2], m.z, 0.01) || !near(r.Yaw, m.yaw, 1e-3) ||
			r.Planet != store.DefaultPlanet || r.Machine != "" {
			t.Fatalf("structure %s changed: %+v, want %+v", m.id, r, m)
		}
	}

	chest := byID["s_1797789316758_fcb61fe2"].Stacks
	type want struct {
		item, skin string
		qty        int
		unique     bool
	}
	wantChest := []want{
		{"weapon.smg", "frost", 1, true}, {"weapon.smg", "", 1, true}, {"armor.helmet.scout", "", 1, true},
		{"tool.drill", "", 1, true}, {"mat.parts", "", 7, false}, {"ammo.cell", "", 30, false}, {"mat.ingot.iron", "", 5, false},
	}
	if len(chest) != len(wantChest) {
		t.Fatalf("chest %+v: %d stacks, want %d (none lost, none duplicated)", chest, len(chest), len(wantChest))
	}
	uids := map[int64]bool{}
	for i, w := range wantChest {
		got := chest[i]
		if got.Item != w.item || got.Skin != w.skin || got.Qty != w.qty {
			t.Fatalf("chest[%d] = %+v, want %+v", i, got, w)
		}
		if !w.unique {
			if got.UID != 0 {
				t.Fatalf("chest[%d] stack %+v got a uid", i, got)
			}
			continue
		}
		if got.UID <= 0 || uids[got.UID] || got.Quality != sim.BaseQuality || got.Dur <= 0 || got.Dur != got.DurMax {
			t.Fatalf("chest[%d] = %+v, want a fresh instance (own uid, quality %d, full dur)", i, got, sim.BaseQuality)
		}
		uids[got.UID] = true
	}
	if s := byID["s_1797789330326_aacbdf7f"].Stacks; !reflect.DeepEqual(s, store.Stacks{{Item: "mat.plate.steel", Qty: 10}, {Item: "mat.core", Qty: 2}}) {
		t.Fatalf("site deliveries %+v", s)
	}
	for _, id := range []string{"s_1797789319921_f0d244a3", "s_1797789322087_6c3c89a9"} {
		if len(byID[id].Stacks) != 0 {
			t.Fatalf("station %s stacks %+v", id, byID[id].Stacks)
		}
	}

	// The migration was written back (ListStructures above re-read the
	// rows), so a second boot reads the same uids and changes nothing.
	if again := boot(); !reflect.DeepEqual(again, rows) {
		t.Fatalf("second boot changed the rows:\n%+v\nwant\n%+v", again, rows)
	}
}
