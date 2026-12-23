package store

import (
	"context"
	"math"
	"reflect"
	"testing"
)

func TestStructureRoundTrip(t *testing.T) {
	eachEngine(t, func(t *testing.T, s *Store) {
		ctx := context.Background()
		if got, err := s.ListStructures(ctx); err != nil || len(got) != 0 {
			t.Fatalf("empty ListStructures = %v, %v", got, err)
		}
		chest := &Structure{ID: "s_2_b", Owner: "tok-a", OwnerName: "Kade", Item: "structure.chest",
			Pos: [3]float64{1.5, 150.25, -3}, Yaw: 1.25, PlacedMs: 2,
			Stacks: []Stack{{Item: "mat.parts", Qty: 7}}}
		bench := &Structure{ID: "s_1_a", Owner: "tok-b", OwnerName: "Ana", Item: "structure.bench",
			Pos: [3]float64{0, 150, 0}, PlacedMs: 1}
		for _, st := range []*Structure{chest, bench} {
			if err := s.PutStructure(ctx, st); err != nil {
				t.Fatal(err)
			}
		}
		got, err := s.ListStructures(ctx)
		if err != nil || len(got) != 2 {
			t.Fatalf("ListStructures = %v, %v", got, err)
		}
		if got[0].ID != "s_1_a" || got[1].ID != "s_2_b" {
			t.Fatalf("order %s, %s; want oldest first", got[0].ID, got[1].ID)
		}
		if len(got[0].Stacks) != 0 || got[0].Stacks == nil {
			t.Fatalf("a station's stacks = %#v, want empty", got[0].Stacks)
		}
		c := got[1]
		// REAL is float4 on Postgres: compare positions to a centimetre.
		for i := range c.Pos {
			if math.Abs(c.Pos[i]-chest.Pos[i]) > 0.01 {
				t.Fatalf("pos %v, want %v", c.Pos, chest.Pos)
			}
		}
		if c.Owner != "tok-a" || c.OwnerName != "Kade" || c.Item != "structure.chest" ||
			math.Abs(c.Yaw-1.25) > 1e-4 || c.PlacedMs != 2 || !reflect.DeepEqual(c.Stacks, chest.Stacks) {
			t.Fatalf("round trip %+v", c)
		}

		// Upsert: a chest change rewrites the stacks.
		chest.Stacks = []Stack{{Item: "mat.parts", Qty: 3}, {Item: "mat.scrap", Qty: 1}}
		if err := s.PutStructure(ctx, chest); err != nil {
			t.Fatal(err)
		}
		got, _ = s.ListStructures(ctx)
		if len(got) != 2 || !reflect.DeepEqual(got[1].Stacks, chest.Stacks) {
			t.Fatalf("after upsert %+v", got)
		}

		if err := s.DeleteStructure(ctx, "s_1_a"); err != nil {
			t.Fatal(err)
		}
		if err := s.DeleteStructure(ctx, "absent"); err != nil {
			t.Fatalf("delete absent: %v", err)
		}
		if err := s.DeleteStructuresByOwner(ctx, "tok-a"); err != nil {
			t.Fatal(err)
		}
		if got, _ := s.ListStructures(ctx); len(got) != 0 {
			t.Fatalf("left %+v", got)
		}
	})
}

// Deleting a character or its account takes the structures it placed, in
// the same transaction; another owner's stay.
func TestStructureDeleteCascades(t *testing.T) {
	eachEngine(t, func(t *testing.T, s *Store) {
		ctx := context.Background()
		must := func(err error) {
			t.Helper()
			if err != nil {
				t.Fatal(err)
			}
		}
		must(s.CreateAccount(ctx, &Account{ID: "a", Email: "a@x", PwHash: "h", CreatedMs: 1}))
		must(s.PutPlayer(ctx, character("t1", "Kade", "a")))
		must(s.PutPlayer(ctx, character("t2", "Ana", "a")))
		must(s.PutPlayer(ctx, character("t3", "Other", "b")))
		for i, owner := range []string{"t1", "t1", "t2", "t3"} {
			must(s.PutStructure(ctx, &Structure{ID: "s" + string(rune('0'+i)), Owner: owner,
				OwnerName: owner, Item: "structure.bench", PlacedMs: int64(i)}))
		}
		owners := func() []string {
			got, err := s.ListStructures(ctx)
			must(err)
			var out []string
			for _, st := range got {
				out = append(out, st.Owner)
			}
			return out
		}

		must(s.DeletePlayer(ctx, "t1"))
		if got := owners(); !reflect.DeepEqual(got, []string{"t2", "t3"}) {
			t.Fatalf("after DeletePlayer(t1): owners %v", got)
		}
		if _, err := s.DeleteAccount(ctx, "a"); err != nil {
			t.Fatal(err)
		}
		if got := owners(); !reflect.DeepEqual(got, []string{"t3"}) {
			t.Fatalf("after DeleteAccount(a): owners %v", got)
		}
		if p, _ := s.GetPlayer(ctx, "t2"); p != nil {
			t.Fatal("t2 survived its account")
		}
	})
}

// Issue #163: the row goes and its debt lands on the queuers' sheets
// together, once; the rest of each sheet and a missing character are left be.
func TestDeleteStructurePaying(t *testing.T) {
	eachEngine(t, func(t *testing.T, s *Store) {
		ctx := context.Background()
		for _, p := range []*Player{
			{Token: "tok-a", Name: "Ana", Skills: SkillsState{XP: map[string]int64{"smithing": 5, "mining": 9}, Discovered: []string{"relay"}}},
			{Token: "tok-b", Name: "Bo"},
			{Token: "tok-c", Name: "Cy"},
		} {
			if err := s.PutPlayer(ctx, p); err != nil {
				t.Fatal(err)
			}
		}
		if err := s.PutStructure(ctx, &Structure{ID: "s_1", Owner: "tok-c", Item: "structure.smelter"}); err != nil {
			t.Fatal(err)
		}
		owed := map[string]map[string]int64{"tok-a": {"smithing": 14}, "tok-b": {"smithing": 7, "chemistry": 3}, "tok-gone": {"smithing": 1}}
		for range 2 { // the repeat pays nothing
			if err := s.DeleteStructurePaying(ctx, "s_1", owed, nil); err != nil {
				t.Fatal(err)
			}
		}
		if rows, err := s.ListStructures(ctx); err != nil || len(rows) != 0 {
			t.Fatalf("rows %+v, %v; want none", rows, err)
		}
		for token, want := range map[string]SkillsState{
			"tok-a": {XP: map[string]int64{"smithing": 19, "mining": 9}, Discovered: []string{"relay"}},
			"tok-b": {XP: map[string]int64{"smithing": 7, "chemistry": 3}},
			"tok-c": {XP: map[string]int64{}},
		} {
			p, err := s.GetPlayer(ctx, token)
			if err != nil || p == nil || !reflect.DeepEqual(p.Skills, want) {
				t.Errorf("%s: %+v, %v; want sheet %+v", token, p, err, want)
			}
		}
		if p, err := s.GetPlayer(ctx, "tok-gone"); err != nil || p != nil {
			t.Errorf("a missing character came back: %+v, %v", p, err)
		}
	})
}

// Issue #258: both sides of a move are written, or neither; the skills and
// the name stay the row's own, and a missing character is not created.
func TestSaveMove(t *testing.T) {
	eachEngine(t, func(t *testing.T, s *Store) {
		ctx := context.Background()
		rifle := Stacks{{Item: "weapon.pulse", Qty: 1, UID: 7}}
		row := Player{Token: "tok-a", Name: "Ana", Credits: 5, Inventory: rifle,
			Skills: SkillsState{XP: map[string]int64{"mining": 9}}}
		if err := s.PutPlayer(ctx, &row); err != nil {
			t.Fatal(err)
		}
		if err := s.PutStructure(ctx, &Structure{ID: "s_old", Owner: "tok-a", Item: "structure.chest"}); err != nil {
			t.Fatal(err)
		}
		bag := Player{Token: "tok-a", Name: "Stale", Credits: 4}
		bank := []Structure{{ID: "bank:tok-a", Owner: "tok-a", Item: "bank", Stacks: rifle}}
		state := func() (Player, map[string]int) {
			t.Helper()
			p, err := s.GetPlayer(ctx, "tok-a")
			if err != nil {
				t.Fatal(err)
			}
			rows, err := s.ListStructures(ctx)
			if err != nil {
				t.Fatal(err)
			}
			held := map[string]int{}
			for _, r := range rows {
				held[r.ID] = len(r.Stacks)
			}
			return *p, held
		}

		// The last statement fails: nothing of the move may be left.
		if _, err := s.DB.ExecContext(ctx, `ALTER TABLE player RENAME TO player_away`); err != nil {
			t.Fatal(err)
		}
		err := s.SaveMove(ctx, bank, []string{"s_old"}, &bag)
		if _, back := s.DB.ExecContext(ctx, `ALTER TABLE player_away RENAME TO player`); back != nil {
			t.Fatal(back)
		}
		if p, held := state(); err == nil || len(p.Inventory) != 1 || !reflect.DeepEqual(held, map[string]int{"s_old": 0}) {
			t.Fatalf("after a failed move (%v): bag %+v, rows %v; want it as before", err, p.Inventory, held)
		}

		if err := s.SaveMove(ctx, bank, []string{"s_old"}, &bag); err != nil {
			t.Fatal(err)
		}
		if p, held := state(); len(p.Inventory) != 0 || p.Credits != 4 || p.Name != "Ana" || p.Skills.XP["mining"] != 9 ||
			!reflect.DeepEqual(held, map[string]int{"bank:tok-a": 1}) {
			t.Fatalf("after the move: %+v, rows %v", p, held)
		}
		if err := s.SaveMove(ctx, nil, nil, &Player{Token: "tok-gone"}); err != nil {
			t.Fatal(err)
		}
		if p, _ := s.GetPlayer(ctx, "tok-gone"); p != nil {
			t.Fatal("a missing character was created")
		}
	})
}
