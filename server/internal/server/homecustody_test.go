package server

import (
	"context"
	"errors"
	"fmt"
	"maps"
	"sync"
	"testing"
	"time"

	"space-adventure/server/internal/freight"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

const sulfur = "mat.sulfur"

// newHomeBook is Cinderbank with a book of its League at the quartermaster of Hearthfall.
func newHomeBook(t *testing.T, st *store.Store, token string) *homeBook {
	b := &homeBook{front: planetOn(t, "cinderbank", st, token), st: st, side: "league", holds: 1000}
	b.front.side(b.side)
	b.clerk = b.of("npc.quartermaster")
	b.put(b.c, first(b.by(b.clerk, 2)), sim.Vec{})
	return b
}

func first(pos, _ sim.Vec) sim.Vec { return pos }

// dead ends a server as a kill does: it writes nothing any more.
func (b *homeBook) dead() {
	b.mu.Lock()
	defer b.mu.Unlock()
	for _, c := range b.clients {
		c.ident.discard()
	}
}

// What a player dug and hands in to a faction is in one place all the time, whatever
// happens on the way (#760, HOME-MANUFACTURING-OPUS.md H1). For no payment, into a
// stand-in for the warehouse: see homebook_test.go.
func TestHomeCustody(t *testing.T) {
	t.Run("harvest", func(t *testing.T) {
		st := openTestStore(t)
		b := newHomeBook(t, st, homePlayer(t, st, "cinderbank", "ana", 0))
		node := b.of("node.sulfur")
		pos, look := b.by(node, 1.5)
		dig := func() (uint8, map[string]any) {
			return b.cmd(protocol.OpGather, fmt.Sprintf(`{"node":%d}`, node))
		}
		stock := func() int {
			b.mu.Lock()
			defer b.mu.Unlock()
			return b.world.Ents[node].Health
		}
		had := stock()

		b.put(b.c, pos, look)
		if s, a := dig(); s != protocol.StatusOK || a["hand"] != true {
			t.Fatalf("digging: %d %v", s, a)
		}
		b.run(100, nil)
		b.put(b.c, first(b.by(node, 2.5)), look) // a step aside, half way
		b.run(200, nil)
		b.want("interrupted", b.c, sulfur, 0, 0)
		if now := stock(); now != had {
			t.Fatalf("an interrupted harvest took %d of the node", had-now)
		}

		full := make([]store.Stack, b.reg.InvSlots)
		for i := range full {
			full[i] = store.Stack{Item: "mat.scrap", Qty: b.reg.Items["mat.scrap"].StackMax}
		}
		b.put(b.c, pos, look)
		give(b.c, full...)
		if s, a := dig(); s != protocol.StatusRefused || a["reason"] != sim.ReasonNoSpace || stock() != had {
			t.Fatalf("with a full bag: %d %v, %d in the node", s, a, stock())
		}
		give(b.c)

		if s, a := dig(); s != protocol.StatusOK {
			t.Fatalf("digging: %d %v", s, a)
		}
		b.run(200, nil)
		if bag, row, _ := b.held(b.c, sulfur); bag != 1 || row != 0 || stock() != had-1 {
			t.Fatalf("dug: %d in the bag, %d in the row, %d of %d in the node", bag, row, stock(), had)
		}
		// Killed before the next autosave: that harvest is gone, and nobody else has it.
		b.dead()
		b = newHomeBook(t, st, "tok-ana")
		b.want("killed before the save", b.c, sulfur, 0, 0)
	})

	t.Run("refused", func(t *testing.T) {
		st := openTestStore(t)
		b := newHomeBook(t, st, homePlayer(t, st, "cinderbank", "ana", 0, store.Stack{Item: sulfur, Qty: 5}, store.Stack{Item: sulfur, Qty: 4, Grade: 3}))
		c, desk := b.c, first(b.by(b.clerk, 2))
		b.holds = 6
		n := 0
		no := func(what, reason string, npc uint32, grade, qty int, rev int64) {
			t.Helper()
			n++
			_, err := b.handIn(c, at("no", n), npc, sulfur, grade, qty, rev)
			b.no(what, err, reason)
			b.want(what, c, sulfur, 9, 0)
			if page, _ := b.read(); page.Rev != 0 || len(page.Done) != 0 {
				t.Fatalf("%s left something in the book: %+v", what, page)
			}
		}
		b.put(c, first(b.by(b.clerk, interactDist+1)), sim.Vec{})
		no("from too far", "out_of_range", b.clerk, 1, 2, 0)
		b.put(c, desk, sim.Vec{})
		c.seat = 1
		no("from a seat", "out_of_range", b.clerk, 1, 2, 0)
		c.seat = 0
		no("to somebody else", "wrong_npc", b.of("npc.forge"), 1, 2, 0)
		for _, side := range []string{"", "compact"} {
			b.front.side(side)
			no("for another faction than "+side, "enemy", b.clerk, 1, 2, 0)
		}
		b.front.side(b.side)
		no("nothing", sim.ReasonBadQty, b.clerk, 1, 0, 0)
		no("less than nothing", sim.ReasonBadQty, b.clerk, 1, -3, 0)
		no("more than one has", sim.ReasonNotOwned, b.clerk, 1, 6, 0)
		no("a grade one has not", sim.ReasonNotOwned, b.clerk, 2, 1, 0)
		no("an old page", "stale", b.clerk, 1, 2, 7)

		r, err := b.handIn(c, "one", b.clerk, sulfur, 3, 4, 0)
		b.yes("the good ones", r, err)
		b.want("the good ones", c, sulfur, 5, 4)
		if _, stock := b.read(); len(stock) != 1 || stock[0].Grade != 3 {
			t.Fatalf("their grade: %+v", stock)
		}
		_, err = b.handIn(c, "two", b.clerk, sulfur, 1, 3, 1)
		b.no("a full store", err, "full")
		b.want("a full store", c, sulfur, 5, 4) // none of it, not a part
		r, err = b.handIn(c, "three", b.clerk, sulfur, 1, 2, 1)
		b.yes("what fits", r, err)
		b.want("what fits", c, sulfur, 3, 6)
	})

	t.Run("twice", func(t *testing.T) {
		st := openTestStore(t)
		ben := homePlayer(t, st, "cinderbank", "ben", 0, store.Stack{Item: sulfur, Qty: 10})
		b := newHomeBook(t, st, homePlayer(t, st, "cinderbank", "ana", 0, store.Stack{Item: sulfur, Qty: 10}))
		c, d := b.c, b.join(ben)
		desk := first(b.by(b.clerk, 2))
		b.mu.Lock()
		setFaction(d, b.side)
		b.mu.Unlock()
		b.put(d, desk, sim.Vec{})

		slow := c.ident.copyRow() // an autosave that has begun, and writes after the hand-in
		one, err := b.handIn(c, "a", b.clerk, sulfur, 1, 3, 0)
		b.yes("once", one, err)
		bag, done := slow.begin()
		if done(); bag != nil {
			t.Fatal("the bag of before the hand-in would be written over it")
		}
		b.put(c, first(b.by(b.clerk, 30)), sim.Vec{}) // the answer does not depend on where one is by now
		again, err := b.handIn(c, "a", b.clerk, sulfur, 1, 3, 0)
		if b.yes("twice", again, err); again != one {
			t.Fatalf("another receipt: %+v, first %+v", again, one)
		}
		b.want("twice", c, sulfur, 7, 3)
		if _, err := b.handIn(c, "a", b.clerk, sulfur, 1, 4, 1); !errors.Is(err, store.ErrLotBody) {
			t.Fatalf("the same id for more: %v", err)
		}
		if _, err := b.handIn(d, "a", b.clerk, sulfur, 1, 3, 1); !errors.Is(err, store.ErrLotBody) {
			t.Fatalf("somebody else's id: %v", err)
		}
		b.want("the same id for something else", c, sulfur, 7, 3)
		b.want("somebody else's id", d, sulfur, 10, 3)
		b.put(c, desk, sim.Vec{})

		// the same eight times at once, while the bag is saved all the time
		stop, saved := make(chan struct{}), make(chan struct{})
		go func() {
			defer close(saved)
			for {
				select {
				case <-stop:
					return
				default:
					c.ident.save(context.Background())
					time.Sleep(time.Millisecond)
				}
			}
		}()
		var wg sync.WaitGroup
		got := make([]homeReceipt, 8)
		for i := range got {
			wg.Go(func() {
				r, err := b.handIn(c, "b", b.clerk, sulfur, 1, 2, 1)
				if err != nil {
					t.Errorf("at once: %v", err)
				}
				got[i] = r
			})
		}
		wg.Wait()
		for _, r := range got {
			if r != got[0] || r.Rev != 2 {
				t.Errorf("two receipts: %+v, %+v", r, got[0])
			}
		}
		b.want("eight times at once", c, sulfur, 5, 5)

		// two players who both saw page 2: one is told to look again
		var errs [2]error
		for i, who := range []*client{c, d} {
			wg.Go(func() { _, errs[i] = b.handIn(who, at("c", i), b.clerk, sulfur, 1, 1, 2) })
		}
		wg.Wait()
		late := 0
		if errs[0] != nil {
			b.no("the later one", errs[0], "stale")
		} else {
			late = 1
			b.no("the later one", errs[1], "stale")
		}
		r, err := b.handIn([]*client{c, d}[late], at("c", late), b.clerk, sulfur, 1, 1, 3)
		b.yes("looked again", r, err)
		b.want("two players", c, sulfur, 4, 7)
		b.want("two players", d, sulfur, 9, 7)
		close(stop)
		<-saved
		b.want("after the saves", c, sulfur, 4, 7)
	})

	t.Run("no answer", func(t *testing.T) {
		st := openTestStore(t)
		b := newHomeBook(t, st, homePlayer(t, st, "cinderbank", "ana", 0, store.Stack{Item: sulfur, Qty: 5}))
		old := b.c
		one, err := b.handIn(old, "a", b.clerk, sulfur, 1, 2, 0) // and the line is cut before the player hears it
		b.yes("once", one, err)
		old.link.Load().conn.Close()
		eventually(t, "the session has ended", func() bool {
			old.ident.putMu.Lock()
			defer old.ident.putMu.Unlock()
			return old.ident.closed
		})
		_, err = b.handIn(old, "b", b.clerk, sulfur, 1, 2, 1)
		b.no("in a session that has ended", err, "gone")
		b.c = b.join("tok-ana")
		b.front.side(b.side)
		b.want("back again", b.c, sulfur, 3, 2)
		again, err := b.handIn(b.c, "a", b.clerk, sulfur, 1, 2, 0)
		if b.yes("asked again", again, err); again != one {
			t.Fatalf("another receipt: %+v, first %+v", again, one)
		}
		b.want("asked again", b.c, sulfur, 3, 2)

		b.put(b.c, first(b.by(b.clerk, 2)), sim.Vec{})
		b.die = "lost" // the database has done it and its answer does not come
		r, err := b.handIn(b.c, "c", b.clerk, sulfur, 1, 1, 1)
		b.yes("the database's answer is lost", r, err)
		b.want("the database's answer is lost", b.c, sulfur, 2, 3)
	})

	for _, when := range []string{"before", "in", "after"} {
		t.Run("killed "+when+" the commit", func(t *testing.T) {
			st := openTestStore(t)
			b := newHomeBook(t, st, homePlayer(t, st, "cinderbank", "ana", 0, store.Stack{Item: sulfur, Qty: 5}))
			b.die = when
			if _, err := b.handIn(b.c, "a", b.clerk, sulfur, 1, 2, 0); !errors.Is(err, errKilled) {
				t.Fatalf("not killed: %v", err)
			}
			b.dead()
			b = newHomeBook(t, st, "tok-ana")
			if when == "after" {
				b.want("after the start", b.c, sulfur, 3, 2)
			} else {
				b.want("after the start", b.c, sulfur, 5, 0)
			}
			r, err := b.handIn(b.c, "a", b.clerk, sulfur, 1, 2, 0) // the client asks again
			if b.yes("asked again", r, err); r.Rev != 1 {
				t.Fatalf("receipt %+v", r)
			}
			b.want("asked again", b.c, sulfur, 3, 2)
		})
	}
}

// A lot that came to a Frontier capital is sold there by the faction's store: how that would
// go with the store's own rules, prices and ranks, in a book of its own beside today's stock
// (#760, HOME-MANUFACTURING-OPUS.md H4).
func TestHomeIssue(t *testing.T) {
	const cell, lot = "ammo.cell", "L-1"
	st := openTestStore(t)
	ana := homePlayer(t, st, "conflict", "ana", 100)
	var clerk sim.Vec
	open := func(token string) *homeBook {
		b := &homeBook{front: frontOn(t, st, token), st: st, side: "league"}
		b.front.side(b.side)
		b.mu.Lock()
		clerk = sim.Vec(b.c.entity.State.Pos)
		b.clerk = b.addNPC2("npc.league.quartermaster", clerk)
		b.mu.Unlock()
		return b
	}
	b := open(ana)
	c := b.c
	legacy := func(b *homeBook) map[string]int {
		b.mu.Lock()
		defer b.mu.Unlock()
		return maps.Clone(b.war.Stores[b.side])
	}
	before := legacy(b)
	money := func(what string, c *client, want int64) {
		t.Helper()
		row, err := st.GetPlayer(t.Context(), c.ident.token)
		if err != nil {
			t.Fatal(err)
		}
		if live := c.ident.Snapshot().Credits; live != want || row.Credits != want {
			t.Fatalf("%s: %d credits, %d in the row, want %d", what, live, row.Credits, want)
		}
	}

	// ---- the lot from Cinderbank: 60 cells, in the stock once, when it is there
	put := func(place string, row store.FreightRow) {
		t.Helper()
		if _, err := st.PutFreight(t.Context(), place, []store.FreightRow{row}); err != nil {
			t.Fatal(err)
		}
	}
	goods := store.Stack{Item: cell, Qty: 60}
	admit := func(what, reason string, lot string, goods store.Stack) {
		t.Helper()
		_, err := b.admit(lot, goods)
		b.no(what, err, reason)
		b.want(what, c, cell, 0, 0)
	}
	put("cinderbank", store.FreightRow{Make: &store.FreightLot{ID: lot, Faction: "league", Class: "ammo", Qty: 60,
		FreightSpot: store.FreightSpot{Place: "cinderbank", State: freight.Home}}})
	admit("a lot nobody made", "no_lot", "L-9", goods)
	admit("a lot still at home", "no_lot", lot, goods)
	put("cinderbank", store.FreightRow{Move: &store.FreightMove{ID: "m1", Lot: lot, Rev: 1, To: store.FreightSpot{Place: "conflict", State: freight.Pier}}})
	admit("a lot on the pier", "not_here_yet", lot, goods)
	put("conflict", store.FreightRow{Move: &store.FreightMove{ID: "m2", Lot: lot, Rev: 2, To: store.FreightSpot{Place: "conflict", State: freight.Capital}}})
	admit("not what is in it", "not_as_sealed", lot, store.Stack{Item: cell, Qty: 61})
	b.side = "compact"
	admit("another faction's lot", "no_lot", lot, goods)
	b.side = "league"
	_, err := b.issue(c, "early", b.clerk, cell, 30, 2)
	b.no("before it is in the stock", err, sim.ReasonNoStock)
	b.die = "between"
	if _, err := b.admit(lot, goods); !errors.Is(err, errKilled) {
		t.Fatalf("not killed: %v", err)
	}
	b.want("killed while it is opened", c, cell, 0, 0)
	one, err := b.admit(lot, goods)
	b.yes("admitted", one, err)
	if again, err := b.admit(lot, goods); err != nil || again != one {
		t.Fatalf("admitted twice: %+v, %v; first %+v", again, err, one)
	}
	b.want("admitted", c, cell, 0, 60)

	// ---- who gets nothing, and that nothing changes then
	n := 0
	no := func(what, reason string, npc uint32, item string, qty int, quote int64) {
		t.Helper()
		n++
		was, page := c.ident.Snapshot(), first2(b.read())
		_, err := b.issue(c, at("no", n), npc, item, qty, quote)
		b.no(what, err, reason)
		now := c.ident.Snapshot()
		if now.Credits != was.Credits || len(now.Inventory) != len(was.Inventory) || first2(b.read()).Rev != page.Rev {
			t.Fatalf("%s changed something", what)
		}
		b.want(what, c, cell, 0, 60)
		money(what, c, was.Credits)
	}
	standing := func(n int) {
		b.mu.Lock()
		c.allies.With = map[string]int{b.side: n}
		b.mu.Unlock()
	}
	credits := func(n int64) {
		c.ident.Mutate(func(p *store.Player) { p.Credits = n })
		c.ident.save(context.Background())
	}
	for _, side := range []string{"", "compact"} { // a guest, a rival; also who left since it saw the price
		b.front.side(side)
		no("of the faction "+side, "enemy", b.clerk, cell, 30, 2)
	}
	b.front.side(b.side)
	c.seat = 1
	no("in a seat", "out_of_range", b.clerk, cell, 30, 2)
	c.seat = 0
	b.put(c, ground(b.Server, clerk.Add(sim.Vec{interactDist + 1, 0, 0})), sim.Vec{})
	no("too far away", "out_of_range", b.clerk, cell, 30, 2)
	b.put(c, clerk, sim.Vec{})
	b.mu.Lock()
	rival := b.addNPC2("npc.compact.quartermaster", clerk)
	b.mu.Unlock()
	no("at another clerk", "wrong_npc", rival, cell, 30, 2)
	no("none", sim.ReasonBadQty, b.clerk, cell, 0, 2)
	no("less than none", sim.ReasonBadQty, b.clerk, cell, -30, 2)
	no("more than there is", sim.ReasonNoStock, b.clerk, cell, 61, 2)
	no("what the store has not", sim.ReasonNoStock, b.clerk, "mat.scrap", 1, 2)
	no("at an old price", "price", b.clerk, cell, 30, 1)
	credits(59)
	no("one credit short", "no_money", b.clerk, cell, 30, 2)
	credits(100)
	standing(-1)
	no("with a standing of -1", "standing", b.clerk, cell, 30, 2)
	standing(0)
	full := make([]store.Stack, b.reg.InvSlots)
	for i := range full {
		full[i] = store.Stack{Item: "mat.scrap", Qty: b.reg.Items["mat.scrap"].StackMax}
	}
	give(c, full...)
	c.ident.save(context.Background())
	no("with a full bag", sim.ReasonNoSpace, b.clerk, cell, 30, 2)
	give(c)
	c.ident.save(context.Background())

	// ---- 30 for 60 credits, killed at every point
	for i, when := range []string{"before", "in", "after"} {
		id := at("buy", i)
		b.die = when
		if _, err := b.issue(c, id, b.clerk, cell, 10, 2); !errors.Is(err, errKilled) {
			t.Fatalf("not killed: %v", err)
		}
		b.dead()
		b = open(ana)
		c = b.c
		r, err := b.issue(c, id, b.clerk, cell, 10, 2)
		if b.yes("killed "+when+" the commit", r, err); r.Paid != 20 {
			t.Fatalf("paid %d", r.Paid)
		}
		b.want("killed "+when+" the commit", c, cell, 10*(i+1), 60-10*(i+1))
		money("killed "+when+" the commit", c, 100-20*int64(i+1))
	}
	r, err := b.issue(c, at("buy", 0), b.clerk, cell, 10, 2)
	b.yes("the first receipt again", r, err)
	if _, err := b.issue(c, at("buy", 0), b.clerk, cell, 20, 2); !errors.Is(err, store.ErrLotBody) {
		t.Fatalf("the same id for more: %v", err)
	}
	b.want("30 bought", c, cell, 30, 30)
	money("30 bought", c, 40)

	// ---- two want the last 30
	var two [2]*client
	for i, name := range []string{"ben", "cy"} {
		two[i] = b.join(homePlayer(t, st, "conflict", name, 75))
		b.mu.Lock()
		setFaction(two[i], b.side)
		b.mu.Unlock()
		b.put(two[i], clerk, sim.Vec{})
	}
	var wg sync.WaitGroup
	var errs [2]error
	for i, who := range two {
		wg.Go(func() { _, errs[i] = b.issue(who, at("last", i), b.clerk, cell, 30, 2) })
	}
	wg.Wait()
	won := 0
	if errs[0] != nil {
		won = 1
	}
	b.yes("the first of two", homeReceipt{}, errs[won])
	b.no("the second of two", errs[1-won], sim.ReasonNoStock)
	b.want("the first of two", two[won], cell, 30, 0)
	b.want("the second of two", two[1-won], cell, 0, 0)
	money("the first of two", two[won], 15)
	money("the second of two", two[1-won], 75)

	// ---- the ranks, and a rifle that is still the same one
	rifle, err := sim.NewInstance(b.reg, "weapon.dmr", "Vulcan", "", 83)
	if err != nil {
		t.Fatal(err)
	}
	for i, g := range []struct {
		goods store.Stack
		rank  int
	}{{store.Stack{Item: "throw.frag", Qty: 1}, 25}, {rifle, 50}} {
		id := at("L", 10+i)
		put("conflict", store.FreightRow{Make: &store.FreightLot{ID: id, Faction: "league", Class: "arms", Qty: 1,
			FreightSpot: store.FreightSpot{Place: "conflict", State: freight.Capital}}})
		r, err := b.admit(id, g.goods)
		b.yes("admitted", r, err)
		b.mu.Lock()
		price, _, _ := b.quote(g.goods.Item)
		b.mu.Unlock()
		credits(price)
		standing(g.rank - 1)
		_, err = b.issue(c, id, b.clerk, g.goods.Item, 1, price)
		b.no(fmt.Sprintf("%s with %d", g.goods.Item, g.rank-1), err, "standing")
		b.want("without the rank", c, g.goods.Item, 0, 1)
		money("without the rank", c, price)
		standing(g.rank)
		r, err = b.issue(c, id, b.clerk, g.goods.Item, 1, price) // a refusal has used up no id
		b.yes("with the rank", r, err)
		b.want("with the rank", c, g.goods.Item, 1, 0)
		money("with the rank", c, 0)
	}
	row, err := st.GetPlayer(t.Context(), ana)
	if err != nil {
		t.Fatal(err)
	}
	for _, s := range row.Inventory {
		if s.Item == rifle.Item && s != rifle {
			t.Errorf("the rifle came as %+v, was %+v", s, rifle)
		}
	}
	if now := legacy(b); !maps.Equal(now, before) {
		t.Errorf("today's stock is %v, was %v", now, before)
	}
}

func first2(p homePage, _ store.Stacks) homePage { return p }
