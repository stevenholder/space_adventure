package server

import (
	"context"
	"fmt"
	"slices"
	"testing"
	"time"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// carrying is a world where kade joins with one rifle in the bag.
func carrying(t *testing.T) (st *store.Store, kade string, s *Server, a *pClient, c *client, uid int64) {
	st = openTestStore(t)
	kade, _, _ = structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	rifle, err := sim.NewInstance(s.reg, "weapon.pulse", "Kade", "", 70)
	if err != nil {
		t.Fatal(err)
	}
	p, err := st.GetPlayer(context.Background(), kade)
	if err != nil {
		t.Fatal(err)
	}
	p.Inventory = store.Stacks{rifle}
	if err := st.PutPlayer(context.Background(), p); err != nil {
		t.Fatal(err)
	}
	a, c = joinToken(t, s, url, kade)
	return st, kade, s, a, c, rifle.UID
}

func has(stacks []store.Stack, uid int64) bool {
	return slices.ContainsFunc(stacks, func(s store.Stack) bool { return s.UID == uid })
}

// stored is where the database has uid: what a crash right now leaves.
func stored(t *testing.T, st *store.Store, token string, uid int64) (inBag, inBank bool) {
	t.Helper()
	p, err := st.GetPlayer(context.Background(), token)
	if err != nil {
		t.Fatal(err)
	}
	rows, err := st.ListStructures(context.Background())
	if err != nil {
		t.Fatal(err)
	}
	for _, r := range rows {
		inBank = inBank || r.ID == bankKey(token) && has(r.Stacks, uid)
	}
	return has(p.Inventory, uid), inBank
}

// Issue #258: once a move is answered, a crash finds the item on one side.
func TestMoveIsOnOneSideAfterACrash(t *testing.T) {
	st, kade, s, a, c, uid := carrying(t)
	bank := bankAt(t, s, c)
	a.cmdOK(t, 1, protocol.OpChestPut, fmt.Sprintf(`{"structure":%d,"uid":%d}`, bank, uid))
	if bag, inBank := stored(t, st, kade, uid); bag || !inBank {
		t.Fatalf("after a put: bag %v, bank %v; want the bank only", bag, inBank)
	}
	a.cmdOK(t, 2, protocol.OpChestTake, fmt.Sprintf(`{"structure":%d,"uid":%d}`, bank, uid))
	if bag, inBank := stored(t, st, kade, uid); !bag || inBank {
		t.Fatalf("after a take: bag %v, bank %v; want the bag only", bag, inBank)
	}
}

// A dropped item is off its owner's row before anyone can save picking it up.
func TestDropIsSaved(t *testing.T) {
	st, kade, _, a, _, uid := carrying(t)
	a.cmdOK(t, 1, protocol.OpDrop, fmt.Sprintf(`{"uid":%d}`, uid))
	if bag, _ := stored(t, st, kade, uid); bag {
		t.Fatal("a dropped item is still on the row")
	}
}

// A copy of the row from before a move is never written over the move's.
func TestOlderCopyIsNotWritten(t *testing.T) {
	st, kade, s, _, c, uid := carrying(t)
	old := c.ident.copyRow()
	c.ident.Mutate(func(p *store.Player) { p.Inventory = nil })
	s.persistMove(c)
	s.structWriteMu.Lock()
	err := s.writeMoveLocked(old)
	s.structWriteMu.Unlock()
	if bag, _ := stored(t, st, kade, uid); bag || err != nil {
		t.Fatalf("the older copy was written: %v, %v", bag, err)
	}
	// Nor after the session's final save, when the row may be another's.
	late := c.ident.copyRow()
	c.ident.Close(context.Background())
	late.p.Credits = 987654
	s.structWriteMu.Lock()
	s.writeMoveLocked(late)
	s.structWriteMu.Unlock()
	if p, _ := st.GetPlayer(context.Background(), kade); p.Credits == 987654 {
		t.Fatal("a closed session wrote the row")
	}
}

// Moves and saves of one character at once neither deadlock nor leave the
// item on both sides.
func TestMovesRaceSaves(t *testing.T) {
	st, kade, s, a, c, uid := carrying(t)
	bank := bankAt(t, s, c)
	stop, done := make(chan struct{}), make(chan struct{})
	go func() {
		defer close(done)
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
	for i := range 20 {
		op := []uint16{protocol.OpChestPut, protocol.OpChestTake}[i%2]
		a.cmdOK(t, uint16(i+1), op, fmt.Sprintf(`{"structure":%d,"uid":%d}`, bank, uid))
		if bag, inBank := stored(t, st, kade, uid); bag == inBank {
			t.Fatalf("move %d: bag %v, bank %v", i, bag, inBank)
		}
		time.Sleep(60 * time.Millisecond) // the command rate limit
	}
	close(stop)
	<-done
}
