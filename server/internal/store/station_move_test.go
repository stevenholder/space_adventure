package store

import (
	"context"
	"os"
	"path/filepath"
	"testing"
)

// Migration 023 takes who and what is on Haven Station's deck down with it, and
// leaves everybody else in open space alone (docs/SOLAR-SYSTEM.md).
func TestMigrateStationOverHaven(t *testing.T) {
	run := func(t *testing.T, s *Store) {
		ctx := context.Background()
		all, err := s.loadMigrations()
		if err != nil {
			t.Fatal(err)
		}
		if _, err := s.DB.ExecContext(ctx, `CREATE TABLE schema_version (version INTEGER PRIMARY KEY, applied_ms BIGINT NOT NULL)`); err != nil {
			t.Fatal(err)
		}
		for _, m := range all {
			if m.version < 23 {
				if err := s.applyMigration(ctx, m); err != nil {
					t.Fatal(m.name, err)
				}
			}
		}
		people := map[string]struct {
			place  string
			pos    [3]float64
			safe   *SafePlace
			now    string
			height float64
		}{
			"deck":    {"space", [3]float64{12, 5350, -14}, &SafePlace{Place: "space", Pos: [3]float64{12, 5350, -14}, Foot: true}, "haven", 2500},
			"parked":  {"space", [3]float64{-20, 5351.25, 6}, &SafePlace{Place: "space", Pos: [3]float64{-20, 5350, 6}, Vehicle: "v-pad", Seat: 1}, "haven", 2501.25},
			"unknown": {"space", [3]float64{0, 5350, 0}, nil, "haven", 2500},
			"flying":  {"space", [3]float64{0, 5350, 900}, &SafePlace{Place: "space", Pos: [3]float64{0, 5350, 900}, Vehicle: "v-far", Seat: 1}, "space", 5350},
			"port":    {"haven", [3]float64{0, 1500, 20}, nil, "haven", 1500},
		}
		for token, c := range people {
			p := character(token, token, "acc-"+token)
			p.Planet, p.Pos, p.Safe = c.place, c.pos, c.safe
			if err := s.PutPlayer(ctx, p); err != nil {
				t.Fatal(err)
			}
		}
		for _, v := range []Vehicle{
			{ID: "v-pad", Planet: "space", State: VehicleWorld, Pos: [3]float64{-20, 5350, 6}, Quat: [4]float64{0, 0, 0, 1}},
			{ID: "v-far", Planet: "space", State: VehicleAway, Pos: [3]float64{0, 5350, 900}, Quat: [4]float64{0, 0, 0, 1}},
			{ID: "v-stored", Planet: "space", State: VehicleTowed},
		} {
			v.Def, v.Owner, v.Health, v.Stacks = "ship.v1", "me", 400, Stacks{{Item: "mat.parts", Qty: 3}}
			if err := MakeVehicle(ctx, s.DB, &v); err != nil {
				t.Fatal(err)
			}
		}
		if err := s.Migrate(ctx); err != nil {
			t.Fatal(err)
		}

		for token, c := range people {
			p, err := s.GetPlayer(ctx, token)
			if err != nil {
				t.Fatal(err)
			}
			if p.Planet != c.now || p.Pos != [3]float64{c.pos[0], c.height, c.pos[2]} {
				t.Errorf("%s is in %s at %v", token, p.Planet, p.Pos)
			}
			if (p.Safe == nil) != (c.safe == nil) {
				t.Errorf("%s comes back at %+v", token, p.Safe)
			} else if s := p.Safe; s != nil {
				want := *c.safe
				if want.Place = c.now; c.now == "haven" {
					want.Pos[1] -= 2850
				}
				if *s != want {
					t.Errorf("%s comes back at %+v, want %+v", token, *s, want)
				}
			}
		}
		for id, want := range map[string]Vehicle{
			"v-pad":    {Planet: "haven", State: VehicleWorld, Pos: [3]float64{-20, 2500, 6}},
			"v-far":    {Planet: "space", State: VehicleAway, Pos: [3]float64{0, 5350, 900}},
			"v-stored": {Planet: "haven", State: VehicleTowed, Port: "space.haven-station"},
		} {
			got, err := ReadVehicles(ctx, s.DB, `id = $1`, id)
			if err != nil || len(got) != 1 {
				t.Fatal(got, err)
			}
			if v := got[0]; v.Planet != want.Planet || v.State != want.State || v.Pos != want.Pos || v.Port != want.Port || len(v.Stacks) != 1 {
				t.Errorf("%s: %+v", id, v)
			}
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
		defer s.Close()
		ResetPostgres(s)
		t.Cleanup(func() { ResetPostgres(s) })
		run(t, s)
	})
}
