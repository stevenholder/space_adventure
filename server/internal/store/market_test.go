package store

import (
	"context"
	"errors"
	"testing"
)

func TestMarketBrowse(t *testing.T) {
	ctx := context.Background()
	db := openMigrated(t)
	if err := db.PutPlayer(ctx, &Player{Name: "Trader", Token: "secret"}); err != nil {
		t.Fatal(err)
	}
	p, err := db.GetPlayer(ctx, "secret")
	if err != nil {
		t.Fatal(err)
	}
	for i := 1; i <= 10; i++ {
		l := Lot{ID: NewCharacterID(), Place: "haven", Price: int64(i), Rating: i * 9, Kind: "weapon", Label: "field rifle", Asset: MarketAsset{Stack: Stack{Item: "weapon.pulse.field", Qty: 11 - i}}}
		if err := db.Save(ctx, Move{Market: &MarketChange{"list", p.CharacterID, l}}); err != nil {
			t.Fatal(err)
		}
	}
	check := func(q MarketQuery, count int, price int64) {
		t.Helper()
		rows, err := db.Lots(ctx, q)
		if err != nil || len(rows) != count || count > 0 && rows[0].Price != price {
			t.Fatalf("query %+v returned %+v, %v", q, rows, err)
		}
	}
	q := MarketQuery{Place: "haven", Search: "RiFLe", Kind: "weapon", Budget: -1}
	check(q, MarketPage+1, 1)
	q.Page = 1
	check(q, 2, 9)
	q.Page = 0
	q.Sort = "quality"
	check(q, MarketPage+1, 10)
	q.Budget = 10
	check(q, 2, 10)
	q.Search = "%"
	check(q, 0, 0)
	q.Search = ""
	q.Place = "frontier"
	check(q, 0, 0)
	q.Place = "haven"
	q.Mine = true
	q.Actor = "stranger"
	check(q, 0, 0)
}

func TestMarketRace(t *testing.T) {
	ctx := context.Background()
	db, err := Open("sqlite://" + t.TempDir() + "/lots.db")
	if err != nil {
		t.Fatal(err)
	}
	defer db.DB.Close()
	if err = db.Migrate(ctx); err != nil {
		t.Fatal(err)
	}
	create := func(name string) *Player {
		p := &Player{Name: name, Token: name, Credits: 50}
		if err := db.PutPlayer(ctx, p); err != nil {
			t.Fatal(err)
		}
		row, err := db.GetPlayer(ctx, name)
		if err != nil {
			t.Fatal(err)
		}
		return row
	}
	seller, a, b := create("Seller"), create("Alpha"), create("Bravo")
	lot := Lot{ID: NewCharacterID(), Place: "haven", Price: 25, Asset: MarketAsset{Stack: Stack{Item: "mat.parts", Qty: 2}}}
	if err = db.Save(ctx, Move{Bag: seller, Market: &MarketChange{"list", seller.CharacterID, lot}}); err != nil {
		t.Fatal(err)
	}
	results := make(chan error, 2)
	for _, p := range []*Player{a, b} {
		p.Credits = 0
		p.Inventory = Stacks{lot.Asset.Stack}
		go func() { results <- db.Save(ctx, Move{Bag: p, Market: &MarketChange{"buy", p.CharacterID, lot}}) }()
	}
	x, y := <-results, <-results
	if !(x == nil && errors.Is(y, ErrLotGone) || y == nil && errors.Is(x, ErrLotGone)) {
		t.Fatalf("buyers: %v %v", x, y)
	}
	a, err = db.GetPlayer(ctx, "Alpha")
	if err != nil {
		t.Fatal(err)
	}
	b, err = db.GetPlayer(ctx, "Bravo")
	if err != nil {
		t.Fatal(err)
	}
	if a.Credits+b.Credits != 50 || len(a.Inventory)+len(b.Inventory) != 1 {
		t.Fatal("loser's bag or wallet was committed")
	}
}
