package store

import (
	"context"
	"errors"
	"os"
	"reflect"
	"strings"
	"testing"
)

// both runs f on SQLite and, with TEST_DATABASE_URL, on Postgres.
func both(t *testing.T, f func(*testing.T, *Store)) {
	t.Run("sqlite", func(t *testing.T) { f(t, openMigrated(t)) })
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
		if err := s.Migrate(context.Background()); err != nil {
			t.Fatal(err)
		}
		f(t, s)
	})
}

func vehicles(t *testing.T, s *Store) []Vehicle {
	t.Helper()
	vs, err := ReadVehicles(context.Background(), s.DB, `TRUE`)
	if err != nil {
		t.Fatal(err)
	}
	return vs
}

func aShip() Vehicle {
	return Vehicle{ID: "v1", Def: "ship.v1", Owner: "char-kade", OwnerName: "Kade", Planet: "space", Instance: 2, State: VehicleWorld,
		Pos: [3]float64{0.1, 150.123456789012, -3}, Quat: [4]float64{0, 0.6, 0, 0.8}, Health: 400, Locked: true,
		Stacks: Stacks{{Item: "mat.parts", Qty: 5}}, Rev: 1, MadeMs: 10, UsedMs: 11}
}

func TestVehicleWrites(t *testing.T) {
	both(t, func(t *testing.T, s *Store) {
		ctx := context.Background()
		v := aShip()
		save := func(m Move) error { return s.Save(ctx, m) }
		if err := save(Move{Vehicles: []Vehicle{v}}); !errors.Is(err, ErrVehicleStale) || len(vehicles(t, s)) != 0 {
			t.Fatalf("a write made a vehicle: %v", err)
		}
		if err := save(Move{Make: []Vehicle{v}}); err != nil {
			t.Fatal(err)
		}
		if got := vehicles(t, s); len(got) != 1 || !reflect.DeepEqual(got[0], v) {
			t.Fatalf("read %+v\nwant %+v", got, v)
		}
		if save(Move{Make: []Vehicle{v}}) == nil {
			t.Fatal("made twice")
		}
		// The same number again, and one from another place, are late.
		late, moved := v, v
		late.Health = 1
		moved.Rev, moved.Instance, moved.Health = 9, 0, 1
		for name, x := range map[string]Vehicle{"rev": late, "place": moved} {
			if err := save(Move{Vehicles: []Vehicle{x}}); !errors.Is(err, ErrVehicleStale) {
				t.Errorf("%s: %v", name, err)
			}
			x.Rev-- // DropVehicle takes the same care
			if err := save(Move{Drop: []Vehicle{x}}); !errors.Is(err, ErrVehicleStale) {
				t.Errorf("drop, %s: %v", name, err)
			}
		}
		// Taken, and then towed: no position is kept.
		v.Rev, v.Owner, v.OwnerName, v.Locked, v.AutoLock, v.UsedMs, v.Stacks = 2, "", "", false, true, 99, Stacks{}
		if err := save(Move{Vehicles: []Vehicle{v}}); err != nil {
			t.Fatal(err)
		}
		if got := vehicles(t, s); !reflect.DeepEqual(got[0], v) {
			t.Fatalf("read %+v\nwant %+v", got[0], v)
		}
		v.Rev, v.State, v.Port = 3, VehicleTowed, "haven.port"
		if err := save(Move{Vehicles: []Vehicle{v}}); err != nil {
			t.Fatal(err)
		}
		if got := vehicles(t, s)[0]; got.State != VehicleTowed || got.Port != "haven.port" || got.Pos != [3]float64{} || got.Quat != [4]float64{} {
			t.Fatalf("towed at %+v", got)
		}
		v.State = "lost"
		v.Rev = 4
		if save(Move{Vehicles: []Vehicle{v}}) == nil {
			t.Fatal("an unknown state was saved")
		}
		if err := save(Move{Drop: []Vehicle{v}}); err != nil || len(vehicles(t, s)) != 0 {
			t.Fatalf("drop: %v", err)
		}
	})
}

// A move between a bag and a hold is all or nothing: a stale vehicle keeps the
// bag as it was.
func TestVehicleMoveIsOne(t *testing.T) {
	both(t, func(t *testing.T, s *Store) {
		ctx := context.Background()
		p := sample()
		if err := s.PutPlayer(ctx, p); err != nil {
			t.Fatal(err)
		}
		v := aShip()
		if err := s.Save(ctx, Move{Make: []Vehicle{v}}); err != nil {
			t.Fatal(err)
		}
		had := len(p.Inventory)
		bag := p.Clone()
		bag.Inventory = bag.Inventory[:1]
		v.Stacks = append(v.Stacks, p.Inventory[1])
		if err := s.Save(ctx, Move{Bag: &bag, Vehicles: []Vehicle{v}}); !errors.Is(err, ErrVehicleStale) {
			t.Fatal(err)
		}
		if got, _ := s.GetPlayer(ctx, p.Token); len(got.Inventory) != had {
			t.Fatal("the bag was written without the hold")
		}
		v.Rev++
		if err := s.Save(ctx, Move{Bag: &bag, Vehicles: []Vehicle{v}}); err != nil {
			t.Fatal(err)
		}
		if got, _ := s.GetPlayer(ctx, p.Token); len(got.Inventory) != 1 || !reflect.DeepEqual(vehicles(t, s)[0].Stacks, v.Stacks) {
			t.Fatal("the move was not saved")
		}
	})
}

// A deleted character's vehicles stay, with their holds, and are nobody's; the
// save that was on its way does not undo it.
func TestVehicleOutlivesOwner(t *testing.T) {
	both(t, func(t *testing.T, s *Store) {
		ctx := context.Background()
		if err := s.CreateAccount(ctx, &Account{ID: "acc", Email: "a@example.com", PwHash: "x"}); err != nil {
			t.Fatal(err)
		}
		var made []Vehicle
		for i, tok := range []string{"t-guest", "t-owned"} {
			p := sample()
			p.Token, p.Name, p.CharacterID = tok, tok, "char-"+tok
			if i == 1 {
				p.AccountID = "acc"
			}
			if err := s.CreatePlayer(ctx, p); err != nil {
				t.Fatal(err)
			}
			v := aShip()
			v.ID, v.Owner = "v-"+tok, p.CharacterID
			made = append(made, v)
		}
		other := aShip()
		made = append(made, other)
		if err := s.Save(ctx, Move{Make: made}); err != nil {
			t.Fatal(err)
		}
		if err := s.DeletePlayer(ctx, "t-guest"); err != nil {
			t.Fatal(err)
		}
		if _, err := s.DeleteAccount(ctx, "acc"); err != nil {
			t.Fatal(err)
		}
		for _, v := range vehicles(t, s) {
			if v.ID == other.ID {
				if v.Owner != other.Owner || v.Rev != other.Rev {
					t.Errorf("somebody else's changed: %+v", v)
				}
				continue
			}
			if v.Owner != "" || v.OwnerName != "" || len(v.Stacks) != 1 || v.State != VehicleWorld {
				t.Errorf("left behind: %+v", v)
			}
		}
		made[0].Rev++
		if err := s.Save(ctx, Move{Vehicles: made[:1]}); !errors.Is(err, ErrVehicleStale) {
			t.Errorf("a save from before the deletion: %v", err)
		}
	})
}

var testKinds = map[string]int{"ship.v1": 400, "vehicle.rover": 200}

func item(id string, uid int64) Stack {
	return Stack{Item: id, Qty: 1, UID: uid, Quality: 50, Dur: 100, DurMax: 100}
}

// fleet is a database with vehicles in every place where one can be.
func fleet(t *testing.T, s *Store) {
	t.Helper()
	ctx := context.Background()
	put := func(tok, name, planet string, inv ...Stack) {
		p := sample()
		p.Token, p.Name, p.CharacterID, p.Planet, p.Inventory, p.Equipped = tok, name, "char-"+tok, planet, inv, map[string]Stack{}
		if err := s.CreatePlayer(ctx, p); err != nil {
			t.Fatal(err)
		}
	}
	gun := item("weapon.pulse", 11).WithFitted([]Stack{{Item: "att.optic", Qty: 1, UID: 12, Slot: "optic"}})
	put("kade", "Kade", "haven", Stack{Item: "mat.parts", Qty: 3}, item("ship.v1", 1), gun)
	put("vex", "Vex", "home", item("vehicle.rover", 2))
	put("mira", "Mira", "home", Stack{Item: "mat.parts", Qty: 9})
	st := func(id, owner, it, machine string, stacks ...Stack) {
		if err := s.PutStructure(ctx, &Structure{ID: id, Owner: owner, OwnerName: owner, Item: it, PlacedMs: 5, Stacks: stacks, Planet: "home", Machine: machine}); err != nil {
			t.Fatal(err)
		}
	}
	st("bank:kade", "kade", "bank", "", item("ship.v1", 3), Stack{Item: "mat.core", Qty: 2})
	st("s_chest", "vex", "structure.chest", "", item("ship.v1", 4), item("armor.vest", 13))
	st("cargo:kade:ship.v1", "kade", "ship.v1", "", item("vehicle.rover", 5), Stack{Item: "mat.ore", Qty: 40, Grade: 3}, item("tool.drill", 14))
	st("cargo:kade:vehicle.rover", "kade", "vehicle.rover", "")                                 // empty: just goes
	st("cargo:mira:ship.v1", "mira", "ship.v1", "", Stack{Item: "mat.ore", Qty: 7})             // she sold the ship
	st("cargo:mira:vehicle.rover", "mira", "vehicle.rover", "")                                 // no rover and nothing in it
	st("cargo:gone:vehicle.rover", "gone", "vehicle.rover", "", Stack{Item: "mat.ore", Qty: 1}) // nobody's
	st("s_m1", "vex", "structure.smelter", `{"in":[{"item":"mat.ore","qty":4},{"item":"ship.v1","qty":1}],"out":[{"item":"ship.v1","qty":1}],`+
		`"held":[{"item":"vehicle.rover","qty":1}],"jobs":[{"recipe":"r","qty":3,"unit_ms":1797789316758123}],"link_in":"cargo:kade:ship.v1","link_out":"s_chest"}`)
	st("s_m2", "mira", "structure.smelter", `{"in":[],"out":[],"jobs":[],"link_in":"cargo:mira:vehicle.rover","link_out":"cargo:vex:vehicle.rover"}`)
}

func TestConvertVehicles(t *testing.T) {
	both(t, func(t *testing.T, s *Store) {
		ctx := context.Background()
		fleet(t, s)
		got, err := s.ConvertVehicles(ctx, testKinds)
		if err != nil {
			t.Fatal(err)
		}
		// Items: 5 ships, 3 rovers. Two holds had nothing to go into.
		if got != (Converted{Done: true, Vehicles: 10, Items: 8, Holds: 3}) {
			t.Errorf("did %+v", got)
		}
		vs := vehicles(t, s)
		count, holds := map[string]int{}, map[string]Vehicle{}
		for _, v := range vs {
			count[v.Owner+" "+v.OwnerName+" "+v.Planet+" "+v.Def]++
			if v.State != VehicleTowed || !v.Locked || !v.AutoLock || v.Health != testKinds[v.Def] || v.MadeMs == 0 {
				t.Errorf("%+v", v)
			}
			if len(v.Stacks) > 0 {
				holds[v.Owner+" "+v.Def] = v
			}
		}
		if want := map[string]int{
			"char-kade Kade haven ship.v1":       2, // bag, bank
			"char-kade Kade haven vehicle.rover": 1, // in the ship's hold
			"char-vex Vex home ship.v1":          3, // chest, and in and out of the smelter
			"char-vex Vex home vehicle.rover":    2, // bag, and held
			"char-mira Mira home ship.v1":        1, // for the hold
			"  home vehicle.rover":               1, // nobody's
		}; !reflect.DeepEqual(count, want) {
			t.Errorf("vehicles %v\nwant %v", count, want)
		}
		if h := holds["char-kade ship.v1"].Stacks; !reflect.DeepEqual(h, Stacks{{Item: "mat.ore", Qty: 40, Grade: 3}, item("tool.drill", 14)}) {
			t.Errorf("Kade's hold %+v", h)
		}
		if len(holds) != 3 || len(holds["char-mira ship.v1"].Stacks) != 1 || len(holds[" vehicle.rover"].Stacks) != 1 {
			t.Errorf("holds %+v", holds)
		}

		sts, err := s.ListStructures(ctx)
		if err != nil {
			t.Fatal(err)
		}
		byID := map[string]Structure{}
		for _, st := range sts {
			byID[st.ID] = st
		}
		if len(byID) != 4 || len(byID["bank:kade"].Stacks) != 1 || byID["s_chest"].Stacks[0].UID != 13 {
			t.Errorf("structures %+v", byID)
		}
		m, err := readMachine(byID["s_m1"].Machine)
		if err != nil {
			t.Fatal(err)
		}
		if string(m.all["link_in"]) != `"`+holds["char-kade ship.v1"].ID+`"` || string(m.all["link_out"]) != `"s_chest"` ||
			len(m.stacks["in"]) != 1 || len(m.stacks["out"]) != 0 || len(m.stacks["held"]) != 0 ||
			!strings.Contains(string(m.all["jobs"]), "1797789316758123") {
			t.Errorf("machine %s", byID["s_m1"].Machine)
		}
		// A link to a hold with no vehicle ends; one to a hold never used is kept.
		if m, _ = readMachine(byID["s_m2"].Machine); m.all["link_in"] != nil {
			t.Errorf("machine %s", byID["s_m2"].Machine)
		}
		linked := ""
		for _, v := range vs {
			if string(m.all["link_out"]) == `"`+v.ID+`"` {
				linked = v.Owner + " " + v.Def
			}
		}
		if linked != "char-vex vehicle.rover" {
			t.Errorf("machine %s is linked to %q", byID["s_m2"].Machine, linked)
		}
		p, _ := s.GetPlayer(ctx, "kade")
		if len(p.Inventory) != 2 || p.Inventory[1].Fitted()[0].UID != 12 {
			t.Errorf("Kade's bag %+v", p.Inventory)
		}

		// Again, and with an item that came back by some other way: once is once.
		again, err := s.ConvertVehicles(ctx, testKinds)
		if err != nil || again.Done || !reflect.DeepEqual(vehicles(t, s), vs) {
			t.Errorf("the second start: %+v, %v", again, err)
		}
	})
}

// What it cannot convert stops the start and changes nothing.
func TestConvertVehiclesRefuses(t *testing.T) {
	for name, q := range map[string]string{
		"a crossing under way":    `UPDATE player SET arrival_id = 'x' WHERE token = 'vex'`,
		"a ship that is worn":     `UPDATE player SET equipped = '{"v":2,"slots":{"mod":{"item":"ship.v1","qty":1}}}' WHERE token = 'vex'`,
		"a ship that is owed":     `INSERT INTO mesh_inbox (id, character_id, grant_json) VALUES ('g', 'char-vex', '{"items":[{"item":"ship.v1","qty":1}]}')`,
		"a bag nobody can read":   `UPDATE player SET inventory = '{' WHERE token = 'mira'`,
		"a machine, unreadable":   `UPDATE structure SET machine = '{' WHERE id = 's_m2'`,
		"a vehicle made too soon": `INSERT INTO vehicle (id, def, planet, state, health, made_ms, used_ms) VALUES ('v', 'ship.v1', 'home', 'towed', 1, 1, 1)`,
	} {
		t.Run(name, func(t *testing.T) {
			both(t, func(t *testing.T, s *Store) {
				ctx := context.Background()
				fleet(t, s)
				if _, err := s.DB.ExecContext(ctx, q); err != nil {
					t.Fatal(err)
				}
				had := len(vehicles(t, s))
				if got, err := s.ConvertVehicles(ctx, testKinds); err == nil || got.Done {
					t.Fatalf("converted: %+v", got)
				}
				sts, err := s.ListStructures(ctx)
				if len(vehicles(t, s)) != had || err != nil || len(sts) != 9 {
					t.Fatalf("something was changed: %d structures, %v", len(sts), err)
				}
				if p, err := s.GetPlayer(ctx, "kade"); err != nil || len(p.Inventory) != 3 {
					t.Fatalf("Kade's bag was changed: %v", err)
				}
			})
		})
	}
}

// Two starts at once: one does it, the other waits and finds it done.
func TestConvertVehiclesTwice(t *testing.T) {
	both(t, func(t *testing.T, s *Store) {
		fleet(t, s)
		type res struct {
			c   Converted
			err error
		}
		ch := make(chan res)
		for range 2 {
			go func() {
				c, err := s.ConvertVehicles(context.Background(), testKinds)
				ch <- res{c, err}
			}()
		}
		a, b := <-ch, <-ch
		if a.err != nil || b.err != nil || a.c.Done == b.c.Done || len(vehicles(t, s)) != 10 {
			t.Fatalf("%+v and %+v, %d vehicles", a, b, len(vehicles(t, s)))
		}
	})
}
