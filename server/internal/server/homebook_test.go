package server

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"math"
	"slices"
	"testing"

	"space-adventure/server/internal/freight"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// What happens to goods between a player's bag and a faction's stock, tried out before
// there is a rule for it (#760, HOME-MANUFACTURING-OPUS.md H1 and H4). None of it is in
// the server: the book below is a stand-in, one row beside the structures with the stock
// and a receipt of every change, written in one transaction with the bag. Its rules are
// those of the freight's ledger (store/freight.go): an id is one change and has one
// receipt, asking again gives that receipt, the same id for something else is refused.

// homeBook is the stand-in at one clerk.
type homeBook struct {
	*front
	st    *store.Store
	side  string
	clerk uint32
	holds int // units it has room for
	// die is where the server is killed in the next change: "before", "in" or "after"
	// its commit. "lost" is a commit that is done and answered with an error.
	die string
}

type homePage struct {
	Rev  int64                  `json:"rev"`
	Done map[string]homeReceipt `json:"done"`
}

// homeAsk is what somebody asks for. Without its id it is the body of the receipt.
type homeAsk struct {
	Kind, Actor, Item string
	Grade, Qty        int
	Quote             int64 // credits for one, of an issue
	From, To          string
}

type homeReceipt struct {
	homeAsk
	Rev  int64 // the book's after it
	Paid int64
}

var errKilled = errors.New("the server is dead")

func homeNo(reason string) error { return sim.RefusalError{Reason: reason} }

func (b *homeBook) key() string { return "test:book:" + b.reg.Planet.ID }

// read is the book as the database has it. It is asked every time: a change that failed
// half way has left nothing in the memory.
func (b *homeBook) read() (homePage, store.Stacks) {
	b.t.Helper()
	page := homePage{Done: map[string]homeReceipt{}}
	rows, err := b.st.ListStructures(context.Background())
	if err != nil {
		b.t.Fatal(err)
	}
	for _, r := range rows {
		if r.ID == b.key() {
			if err := json.Unmarshal([]byte(r.Machine), &page); err != nil {
				b.t.Fatal(err)
			}
			return page, r.Stacks
		}
	}
	return page, nil
}

// near is what both kinds of change ask of the player. Under s.mu.
func (b *homeBook) near(c *client, npc uint32) error {
	e := b.world.Ents[npc]
	switch {
	case e == nil || npc != b.clerk:
		return homeNo("wrong_npc")
	case c.seat != 0 || vecDist(e.Pos, c.entity.State.Pos) > interactDist:
		return homeNo("out_of_range")
	case b.factionOf(c) != b.side:
		return homeNo("enemy")
	}
	return nil
}

// change does one change once. do moves the goods between the stock and the bag and says
// what was paid; c is nil where no player has a part in it.
func (b *homeBook) change(c *client, id string, ask homeAsk, do func(page *homePage, stock, bag *store.Player) (int64, error)) (out homeReceipt, err error) {
	run := func(bag *store.Player) {
		b.structWriteMu.Lock()
		defer b.structWriteMu.Unlock()
		page, stacks := b.read()
		if r, ok := page.Done[id]; ok {
			if out = r; r.homeAsk != ask {
				out, err = homeReceipt{}, store.ErrLotBody
			}
			return
		}
		was := *bag
		bag.Inventory = slices.Clone(bag.Inventory)
		stock := &store.Player{Inventory: stacks}
		paid, no := do(&page, stock, bag)
		if no != nil {
			*bag, err = was, no
			return
		}
		page.Rev++
		r := homeReceipt{homeAsk: ask, Rev: page.Rev, Paid: paid}
		page.Done[id] = r
		doc, _ := json.Marshal(page) //nolint:errcheck // strings and numbers
		m := store.Move{Put: []store.Structure{{ID: b.key(), Item: "test.book", Planet: b.reg.Planet.ID, Stacks: stock.Inventory, Machine: string(doc)}}}
		var row *rowCopy
		if c != nil {
			row = c.ident.copyLocked()
			var done func()
			m.Bag, done = row.begin()
			defer done()
			if m.Bag == nil {
				*bag, err = was, homeNo("gone") // the session has ended
				return
			}
		}
		die := b.die
		b.die = ""
		switch die {
		case "before":
			err = errKilled
			return
		case "in": // the goods are written, then a row that is nobody's stops the transaction
			m.Vehicles = []store.Vehicle{{ID: "nobody", State: store.VehicleTowed, Rev: 7}}
		}
		err = b.st.Save(context.Background(), m)
		switch {
		case die == "in" && !errors.Is(err, store.ErrVehicleStale):
			b.t.Errorf("the transaction was not stopped: %v", err)
		case die == "after" || die == "in":
			err = errKilled
			return
		case die == "lost":
			err = errors.New("no answer from the database")
		}
		if err != nil { // it may have been written all the same: the receipt says so
			if now, _ := b.read(); now.Done[id] != r {
				*bag = was
				return
			}
			err = nil
		}
		row.wrote()
		out = r
	}
	if c == nil {
		run(&store.Player{})
	} else {
		c.ident.Mutate(run)
	}
	return out, err
}

// handIn gives qty of an item out of c's bag to the faction, for nothing. rev is the book's
// as the player saw it.
func (b *homeBook) handIn(c *client, id string, npc uint32, item string, grade, qty int, rev int64) (homeReceipt, error) {
	ask := homeAsk{Kind: "hand-in", Actor: c.ident.token, Item: item, Grade: grade, Qty: qty, From: "bag", To: b.key()}
	return b.change(c, id, ask, func(page *homePage, stock, bag *store.Player) (int64, error) {
		b.mu.Lock()
		err := b.near(c, npc)
		b.mu.Unlock()
		held := 0
		for _, s := range stock.Inventory {
			held += s.Qty
		}
		switch {
		case err != nil:
			return 0, err
		case qty < 1 || qty > sim.MaxQty:
			return 0, homeNo(sim.ReasonBadQty)
		case rev != page.Rev:
			return 0, homeNo("stale")
		case held+qty > b.holds:
			return 0, homeNo("full")
		}
		return 0, sim.TransferPick(bag, stock, item, 0, qty, sim.Pick(grade), b.reg)
	})
}

// admit takes a lot that has come to the capital off the freight's ledger and into the
// stock. These are two transactions. After a crash between them the same call again ends it.
func (b *homeBook) admit(lot string, goods store.Stack) (homeReceipt, error) {
	ls, err := store.ReadLots(context.Background(), b.st.DB, `id = $1`, lot)
	if err != nil {
		return homeReceipt{}, err
	}
	switch {
	case len(ls) != 1 || ls[0].Place != b.reg.Planet.ID || ls[0].Faction != b.side:
		return homeReceipt{}, homeNo("no_lot")
	case ls[0].Qty != int64(goods.Qty):
		return homeReceipt{}, homeNo("not_as_sealed")
	case ls[0].State != freight.Capital && ls[0].State != "opened":
		return homeReceipt{}, homeNo("not_here_yet")
	}
	rev := ls[0].Rev
	if ls[0].State == "opened" {
		rev-- // it asks for the same again
	}
	open := store.FreightMove{ID: "open:" + lot, Lot: lot, Rev: rev, To: store.FreightSpot{Place: b.reg.Planet.ID, State: "opened"}}
	if _, err := b.st.PutFreight(context.Background(), b.reg.Planet.ID, []store.FreightRow{{Move: &open}}); err != nil {
		return homeReceipt{}, err
	}
	if b.die == "between" {
		b.die = ""
		return homeReceipt{}, errKilled
	}
	ask := homeAsk{Kind: "admit", Item: goods.Item, Grade: goods.Grade, Qty: goods.Qty, From: "lot:" + lot, To: b.key()}
	return b.change(nil, "admit:"+lot, ask, func(_ *homePage, stock, _ *store.Player) (int64, error) {
		stock.Inventory = append(stock.Inventory, goods)
		return 0, nil
	})
}

// quote is what the faction's store takes for one, and the standing it asks.
func (b *homeBook) quote(item string) (price int64, rank int, ok bool) {
	for _, r := range b.war.Rules.Store {
		if r.Item == item {
			if price = r.Price; price == 0 {
				price = int64(math.Ceil(float64(b.reg.Items[item].Value) * storeMarkup))
			}
			return price, r.Rank, true
		}
	}
	return 0, 0, false
}

// issue sells qty of an item out of the stock to c, at the price c was told.
func (b *homeBook) issue(c *client, id string, npc uint32, item string, qty int, quote int64) (homeReceipt, error) {
	ask := homeAsk{Kind: "issue", Actor: c.ident.token, Item: item, Qty: qty, Quote: quote, From: b.key(), To: "bag"}
	return b.change(c, id, ask, func(_ *homePage, stock, bag *store.Player) (int64, error) {
		b.mu.Lock()
		err := b.near(c, npc)
		price, rank, sold := b.quote(item)
		with := c.allies.With[b.side]
		b.mu.Unlock()
		pay := price * int64(qty)
		switch {
		case err != nil:
			return 0, err
		case qty < 1 || qty > sim.MaxQty:
			return 0, homeNo(sim.ReasonBadQty)
		case !sold || sim.CountItem(stock, item) < qty:
			return 0, homeNo(sim.ReasonNoStock)
		case with < rank:
			return 0, homeNo("standing")
		case quote != price:
			return 0, homeNo("price")
		case bag.Credits < pay:
			return 0, homeNo("no_money")
		}
		bag.Credits -= pay
		return pay, b.pass(stock, bag, item, qty)
	})
}

// pass moves goods whole, a weapon with its number and quality.
func (b *homeBook) pass(stock, bag *store.Player, item string, qty int) error {
	if !b.reg.Items[item].Unique {
		return sim.TransferPick(stock, bag, item, 0, qty, sim.PickLow, b.reg)
	}
	for range qty {
		i := slices.IndexFunc(stock.Inventory, func(s store.Stack) bool { return s.Item == item })
		if err := sim.Transfer(stock, bag, item, stock.Inventory[i].UID, 1, b.reg); err != nil {
			return err
		}
	}
	return nil
}

// ---- what the tests look at

// put moves a player to a place, looking at what is there.
func (b *homeBook) put(c *client, pos, look sim.Vec) {
	east, _ := yawBasis(pos.Scale(1 / pos.Len()))
	standAt(b.Server, c, pos, east, look)
	if c == b.c {
		b.at = pos
	}
}

// by is d m from an entity.
func (b *homeBook) by(ent uint32, d float64) (pos, look sim.Vec) {
	b.mu.Lock()
	at := sim.Vec(b.world.Ents[ent].Pos)
	b.mu.Unlock()
	east, _ := yawBasis(at.Scale(1 / at.Len()))
	pos = ground(b.Server, at.Add(east.Scale(d)))
	return pos, aimLook(pos, at)
}

// of finds an entity by its def.
func (b *homeBook) of(def string) uint32 {
	b.t.Helper()
	b.mu.Lock()
	defer b.mu.Unlock()
	for id, e := range b.world.Ents {
		if e.Def == def {
			return id
		}
	}
	b.t.Fatalf("no %s", def)
	return 0
}

// held is what is in c's bag now, in its row in the database, and in the stock.
func (b *homeBook) held(c *client, item string) (bag, row, stock int) {
	b.t.Helper()
	p := c.ident.Snapshot()
	saved, err := b.st.GetPlayer(context.Background(), c.ident.token)
	if err != nil {
		b.t.Fatal(err)
	}
	_, stacks := b.read()
	return sim.CountItem(&p, item), sim.CountItem(saved, item), sim.CountItem(&store.Player{Inventory: stacks}, item)
}

func (b *homeBook) want(what string, c *client, item string, bag, stock int) {
	b.t.Helper()
	if live, row, has := b.held(c, item); live != bag || row != bag || has != stock {
		b.t.Fatalf("%s: %d %s in the bag, %d in its row, %d in the stock; want %d, %d, %d", what, live, item, row, has, bag, bag, stock)
	}
}

func (b *homeBook) no(what string, err error, reason string) {
	b.t.Helper()
	var r sim.RefusalError
	if !errors.As(err, &r) || r.Reason != reason {
		b.t.Fatalf("%s: %v, want %s", what, err, reason)
	}
}

func (b *homeBook) yes(what string, r homeReceipt, err error) homeReceipt {
	b.t.Helper()
	if err != nil {
		b.t.Fatalf("%s: %v", what, err)
	}
	return r
}

// homePlayer writes the row of a player who has these things.
func homePlayer(t *testing.T, st *store.Store, planet, name string, credits int64, stacks ...store.Stack) string {
	t.Helper()
	p := &store.Player{Token: "tok-" + name, Name: name, Planet: planet, Credits: credits, Inventory: stacks}
	if err := st.PutPlayer(context.Background(), p); err != nil {
		t.Fatal(err)
	}
	return p.Token
}

func at(id string, n int) string { return fmt.Sprintf("%s-%d", id, n) }
