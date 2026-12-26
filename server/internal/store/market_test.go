package store

import (
	"context"
	"errors"
	"testing"
	"time"
)

func TestMarketOnlyOneDelivery(t *testing.T) {
	db := openMigrated(t)
	ctx := context.Background()
	player := func(name string) *Player {
		if err := db.PutPlayer(ctx, &Player{Name: name, Token: name, Inventory: Stacks{{Item: "ammo.cell", Qty: 10}}}); err != nil {
			t.Fatal(err)
		}
		p, err := db.GetPlayer(ctx, name)
		if err != nil {
			t.Fatal(err)
		}
		return p
	}
	owner, x, y := player("Owner"), player("SellerX"), player("SellerY")
	l := Lot{ID: NewCharacterID(), Place: "haven", Bid: 1, Price: 10, Asset: MarketAsset{Stack: Stack{Item: "ammo.cell", Qty: 10}}}
	if err := db.Save(ctx, Move{Market: &MarketChange{"order", owner.CharacterID, l}}); err != nil {
		t.Fatal(err)
	}
	results := make(chan error, 2)
	for _, p := range []*Player{x, y} {
		p.Inventory = nil
		p.Credits = 100
		go func() { results <- db.Save(ctx, Move{Bag: p, Market: &MarketChange{"fill", p.CharacterID, l}}) }()
	}
	a, b := <-results, <-results
	if !(a == nil && errors.Is(b, ErrLotGone) || b == nil && errors.Is(a, ErrLotGone)) {
		t.Fatalf("fill race %v %v", a, b)
	}
	sales, err := db.History(ctx, "haven", "ammo.cell")
	if err != nil || len(sales) != 1 {
		t.Fatalf("history %+v %v", sales, err)
	}
	for _, name := range []string{"SellerX", "SellerY"} {
		p, err := db.GetPlayer(ctx, name)
		if err != nil || (p.Credits == 100) != (len(p.Inventory) == 0) {
			t.Fatalf("settlement %+v %v", p, err)
		}
	}
}

func TestMarketHistory(t *testing.T) {
	db := openMigrated(t)
	ctx := context.Background()
	now := time.Date(2026, 1, 8, 2, 0, 0, 0, time.UTC)
	for _, x := range []struct {
		place            string
		days, qty, price int
	}{
		{"haven", 0, 1, 100}, {"haven", 0, 3, 20}, {"haven", 6, 2, 15}, {"haven", 7, 9, 500}, {"other", 0, 2, 900},
	} {
		_, err := db.DB.ExecContext(ctx, `INSERT INTO market_trade(id,place,product,price,units,rating,traded) VALUES($1,$2,'ore',$3,$4,20,$5)`, NewCharacterID(), x.place, x.price, x.qty, now.AddDate(0, 0, -x.days).UnixMilli())
		if err != nil {
			t.Fatal(err)
		}
	}
	stats, err := db.Demand(ctx, "haven", now)
	if err != nil {
		t.Fatal(err)
	}
	got := stats["ore"]
	if got.Volume != 6 || got.Value != 190 || got.Days != [7]float64{15, 0, 0, 0, 0, 0, 40} {
		t.Fatalf("weekly stats %+v", got)
	}
	sales, err := db.History(ctx, "haven", "ore")
	if err != nil || len(sales) != 4 || sales[3].Price != 500 {
		t.Fatalf("history %+v, %v", sales, err)
	}
}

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
