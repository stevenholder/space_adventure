package mesh

import (
	"sync"
	"testing"

	"space-adventure/server/internal/store"
)

// One host moves a lot, however often and at once it is asked, and one that
// lost its place moves nothing (docs/INTERPLANETARY.md I2, I6).
func TestFreightFence(t *testing.T) {
	w := newWorld(t)
	home, frontier := Place{ID: "tidemark"}, Place{ID: "frontier"}
	a := w.host(home)
	l := store.FreightLot{ID: "C-1", Faction: "compact", Class: "ammo", Qty: 6, Depot: "C5",
		FreightSpot: store.FreightSpot{Place: home.ID, State: "origin", SinceMs: 1000}}
	move := func(rev int64, place, state string) []store.FreightRow {
		return []store.FreightRow{{Move: &store.FreightMove{ID: "C-1@" + state, Lot: "C-1", Rev: rev, AtMs: 2000,
			To: store.FreightSpot{Place: place, State: state, SinceMs: 2000}}}}
	}
	_, err := a.PutFreight(ctx, home, []store.FreightRow{{Make: &l}})
	w.ok(err)

	var wg sync.WaitGroup
	got := make([]store.FreightReceipt, 8)
	for i := range got {
		wg.Go(func() {
			out, err := a.PutFreight(ctx, home, move(1, frontier.ID, "carrier"))
			if err != nil {
				t.Errorf("asked at once: %v", err)
				return
			}
			got[i] = out[0]
		})
	}
	wg.Wait()
	for _, r := range got {
		if r != got[0] || r.Rev != 2 {
			t.Fatalf("%+v and %+v", r, got[0])
		}
	}
	if n := w.count(`SELECT count(*) FROM freight_move WHERE lot = 'C-1'`); n != 2 {
		t.Fatalf("%d receipts, want 2", n)
	}

	// It is the Frontier's now, and only of the host that has the Frontier.
	_, err = a.PutFreight(ctx, home, move(2, home.ID, "origin2"))
	w.want(err, store.ErrLotStale)
	_, err = a.PutFreight(ctx, frontier, move(2, frontier.ID, "pier"))
	w.want(err, ErrPlaceLost)
	b := w.host(frontier)
	w.kill(b)
	c := w.host(frontier)
	_, err = c.PutFreight(ctx, frontier, move(2, frontier.ID, "pier"))
	w.ok(err)
	if _, err = b.PutFreight(ctx, frontier, move(3, frontier.ID, "ferry")); err == nil {
		t.Fatal("a host that is gone moved a lot")
	}
	if n := w.count(`SELECT rev FROM freight_lot WHERE id = 'C-1'`); n != 3 {
		t.Fatalf("revision %d, want 3", n)
	}
}
