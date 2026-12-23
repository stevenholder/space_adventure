package server

// Issue #163: a machine whose output was hauled away looks empty and can be
// picked up while it still owes its queuers XP. Every queuer, online or not,
// must end up with exactly what their units earned, and nobody else's.

import (
	"context"
	"fmt"
	"reflect"
	"testing"
	"time"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

const smelterKey = "m_structure.smelter"

// pickUpWorld is a running server on st with the character owner standing at
// an empty smelter of theirs (3 m from an empty chest), both rows stored.
type pickUpWorld struct {
	s       *Server
	url     string
	a       *pClient
	c       *client
	smelter *sim.Ent
	chest   *sim.Ent
}

func newPickUpWorld(t *testing.T, st *store.Store, owner string) *pickUpWorld {
	t.Helper()
	w := &pickUpWorld{}
	w.s, w.url = newStrictWorld(t, st, false)
	w.a, w.c = joinToken(t, w.s, w.url, owner)
	pos, f := flatSpot(t, w.s)
	target := placeTarget(w.s, pos, f)
	w.smelter = addMachine(w.s, "structure.smelter", target, owner, &machineState{})
	w.chest = addChest(w.s, "s_chest", besideMachine(w.s, target), owner)
	w.s.persistKeys([]string{smelterKey, "s_chest"})
	standAt(w.s, w.c, pos, f, aimLook(pos, target))
	give(w.c)
	return w
}

// queue queues units one-ore-pair ingots on the smelter as token does over
// the wire (machineRequest, the cmd's own world call), with the ore put in.
func (w *pickUpWorld) queue(t *testing.T, token, name string, units int) {
	t.Helper()
	if _, err := w.s.chestMove(w.smelter.ID, "in", func(in *store.Player) error {
		return sim.AddStack(in, store.Stack{Item: "mat.ore.iron", Qty: 2 * units}, w.s.reg)
	}); err != nil {
		t.Fatal(err)
	}
	c := &client{ident: &identity{token: token}}
	if _, err := w.s.machineRequest(c, &store.Player{Token: token, Name: name}, w.smelter.ID,
		machineReq{Action: "queue", Recipe: "recipe.mat.ingot.iron", Qty: units}); err != nil {
		t.Fatal(err)
	}
}

// finish links the output chest and lets the BACKGROUND step land every job:
// nobody touches the machine, so nothing is paid. It returns with the chest
// holding units ingots, the machine looking empty, and want owed.
func (w *pickUpWorld) finish(t *testing.T, units int, want map[string]int64) {
	t.Helper()
	w.s.mu.Lock()
	m := w.s.machineOf(w.smelter)
	m.LinkOut = "s_chest"
	for i := range m.Jobs {
		m.Jobs[i].UnitMs = 1 // the queue ran on real recipe time until here
	}
	w.s.mu.Unlock()
	for deadline := time.Now().Add(5 * time.Second); ; time.Sleep(20 * time.Millisecond) {
		w.s.mu.Lock()
		empty := m.empty()
		got := map[string]int64{}
		for token, owed := range m.XPOwed {
			got[token] = owed["smithing"]
		}
		ingots := sim.CountItem(&store.Player{Inventory: structureOf(w.chest).Stacks}, "mat.ingot.iron")
		w.s.mu.Unlock()
		if empty {
			if ingots != units || !reflect.DeepEqual(got, want) {
				t.Fatalf("setup: chest has %d ingots, owed %v; want %d and %v", ingots, got, units, want)
			}
			return
		}
		if time.Now().After(deadline) {
			t.Fatal("setup: the queue never finished")
		}
	}
}

// pickUp is the owner's whole pick-up over the wire: cmd, channel, landing.
func (w *pickUpWorld) pickUp(t *testing.T, seq uint16) {
	t.Helper()
	w.a.cmdOK(t, seq, protocol.OpPickUp, fmt.Sprintf(`{"structure":%d}`, w.smelter.ID))
	e := nextPickUpEnd(t, w.a)
	if !e.OK || len(e.Inventory) != 1 || e.Inventory[0] != (store.Stack{Item: "structure.smelter", Qty: 1}) {
		t.Fatalf("pick_up_end %+v, want the smelter in the bag", e)
	}
}

// machineGone waits for the smelter's row to leave the store (background).
func machineGone(t *testing.T, st *store.Store) {
	t.Helper()
	waitRows(t, st, func(rows []store.Structure) bool { return len(rows) == 1 && rows[0].ID == "s_chest" })
}

// sheetXP waits up to 3 s (the sweep is once a second) for c's live sheet to
// hold want smithing XP, then returns what it holds.
func sheetXP(c *client, want int64) int64 {
	for deadline := time.Now().Add(3 * time.Second); ; time.Sleep(50 * time.Millisecond) {
		if got := c.ident.Snapshot().Skills.XP["smithing"]; got == want || time.Now().After(deadline) {
			return got
		}
	}
}

// rowXP is token's stored smithing XP.
func rowXP(t *testing.T, st *store.Store, token string) int64 {
	t.Helper()
	p, err := st.GetPlayer(context.Background(), token)
	if err != nil || p == nil {
		t.Fatalf("row %s: %v %v", token, p, err)
	}
	return p.Skills.XP["smithing"]
}

// wantAfterRestarts shuts the world down cleanly, then twice boots a fresh
// one on the same store, seats every character past an XP sweep and shuts it
// down again. Each must hold exactly want each time: not lost, not paid twice.
func wantAfterRestarts(t *testing.T, s *Server, st *store.Store, want map[string]int64) {
	t.Helper()
	s.CloseAll()
	for boot := 1; boot <= 2; boot++ {
		s, url := newStrictWorld(t, st, false)
		for token, xp := range want {
			_, c := joinToken(t, s, url, token)
			if got := sheetXP(c, xp); got != xp {
				t.Errorf("boot %d: %s holds %d smithing XP, want %d", boot, token, got, xp)
			}
		}
		time.Sleep(1200 * time.Millisecond) // one more sweep: a second payment would land here
		s.CloseAll()
		for token, xp := range want {
			if got := rowXP(t, st, token); got != xp {
				t.Errorf("after boot %d: %s's row holds %d smithing XP, want %d", boot, token, got, xp)
			}
		}
	}
}

// The issue's reproduction: one ingot lands on the background tick and moves
// to the linked chest, and the owner picks the smelter up without opening it.
func TestPickUpPaysXPOwedAfterLinkedOutput(t *testing.T) {
	st := openTestStore(t)
	kade, _, _ := structureRows(t, st)
	w := newPickUpWorld(t, st, kade)
	xp := w.s.reg.Recipes["recipe.mat.ingot.iron"].XP
	w.queue(t, kade, "Kade", 1)
	w.finish(t, 1, map[string]int64{kade: xp})
	w.pickUp(t, 1)
	machineGone(t, st)
	if got := sheetXP(w.c, xp); got != xp {
		t.Errorf("after the pick-up the queuer holds %d smithing XP, want %d", got, xp)
	}
	// A retry finds no machine and pays nothing more.
	pick := fmt.Sprintf(`{"structure":%d}`, w.smelter.ID)
	if r := w.a.cmd(t, 2, protocol.OpPickUp, pick); r.Status != protocol.StatusNotFound {
		t.Errorf("second pick-up: status %d (%s), want not found", r.Status, r.Data)
	}
	if r := w.a.cmd(t, 3, protocol.OpMachine, fmt.Sprintf(`{"structure":%d,"action":"peek"}`, w.smelter.ID)); r.Status != protocol.StatusNotFound {
		t.Errorf("peek at the gone machine: status %d (%s), want not found", r.Status, r.Data)
	}
	wantAfterRestarts(t, w.s, st, map[string]int64{kade: xp})
}

// Three queuers: the owner, Bo online, and Ana, who queued and logged out.
// Each gets their own units' XP on top of what they had; the rest of Ana's
// row is untouched.
func TestPickUpPaysEveryQueuerTheirOwn(t *testing.T) {
	ctx := context.Background()
	st := openTestStore(t)
	kade, ana, _ := structureRows(t, st)
	const bo = "tok-bo"
	before := store.Player{Token: ana, Name: "Ana", AccountID: "acc2", Credits: 41,
		Inventory: []store.Stack{{Item: "mat.parts", Qty: 3}},
		Skills:    store.SkillsState{XP: map[string]int64{"smithing": 5, "mining": 9}, Discovered: []string{"zone.relay"}}}
	for _, p := range []store.Player{before, {Token: bo, Name: "Bo", AccountID: "acc3"}} {
		if err := st.PutPlayer(ctx, &p); err != nil {
			t.Fatal(err)
		}
	}
	w := newPickUpWorld(t, st, kade)
	_, cb := joinToken(t, w.s, w.url, bo)
	xp := w.s.reg.Recipes["recipe.mat.ingot.iron"].XP
	w.queue(t, ana, "Ana", 2)
	w.queue(t, bo, "Bo", 1)
	w.queue(t, kade, "Kade", 3)
	w.finish(t, 6, map[string]int64{ana: 2 * xp, bo: xp, kade: 3 * xp})
	w.pickUp(t, 1)
	machineGone(t, st)
	if got := sheetXP(w.c, 3*xp); got != 3*xp {
		t.Errorf("the owner holds %d smithing XP, want their own %d", got, 3*xp)
	}
	if got := sheetXP(cb, xp); got != xp {
		t.Errorf("Bo holds %d smithing XP, want %d", got, xp)
	}
	row, err := st.GetPlayer(ctx, ana)
	if err != nil {
		t.Fatal(err)
	}
	if got := row.Skills.XP["smithing"]; got != 5+2*xp {
		t.Errorf("offline Ana's row holds %d smithing XP, want %d", got, 5+2*xp)
	}
	if row.Credits != 41 || row.Skills.XP["mining"] != 9 || !reflect.DeepEqual(row.Skills.Discovered, before.Skills.Discovered) ||
		!reflect.DeepEqual(row.Inventory, before.Inventory) || row.Name != "Ana" || row.AccountID != "acc2" {
		t.Errorf("Ana's row changed beyond the XP: %+v", row)
	}
	wantAfterRestarts(t, w.s, st, map[string]int64{ana: 5 + 2*xp, bo: xp, kade: 3 * xp})
}

// The server stops the moment the pick-up ends, before any XP sweep.
func TestPickUpThenImmediateRestartKeepsXP(t *testing.T) {
	st := openTestStore(t)
	kade, ana, _ := structureRows(t, st)
	w := newPickUpWorld(t, st, kade)
	xp := w.s.reg.Recipes["recipe.mat.ingot.iron"].XP
	w.queue(t, kade, "Kade", 1)
	w.queue(t, ana, "Ana", 2)
	w.finish(t, 3, map[string]int64{kade: xp, ana: 2 * xp})
	w.pickUp(t, 1)
	wantAfterRestarts(t, w.s, st, map[string]int64{kade: xp, ana: 2 * xp})
	machineGone(t, st)
}

// A queuer logging in and out while the machine is being picked up is paid
// once, whichever side of their load or final save the pick-up falls on.
func TestPickUpWhileQueuerComesAndGoes(t *testing.T) {
	st := openTestStore(t)
	kade, ana, _ := structureRows(t, st)
	w := newPickUpWorld(t, st, kade)
	const rounds = 12
	for i := range rounds {
		w.s.mu.Lock()
		e := w.s.newStructureEnt("structure.smelter", sim.Vec(w.smelter.Pos), &structureState{
			Key: fmt.Sprintf("m_%d", i), Owner: kade, OwnerName: "Kade",
			Machine: &machineState{XPOwed: map[string]map[string]int64{ana: {"smithing": 7}}}})
		w.s.world.Add(e)
		w.c.pickup = pickUpState{structure: e.ID, pending: true} // the channel just finished
		w.s.mu.Unlock()
		w.s.persistStructure(fmt.Sprintf("m_%d", i))
		give(w.c)

		visit := func() {
			ws := hello(t, w.url, ana, "")
			ws.nextOf(t, protocol.MsgHelloAck)
			time.Sleep(time.Duration(i%4) * time.Millisecond)
			ws.conn.Close()
		}
		if i%2 == 0 {
			visit() // the pick-up meets the log-out
			w.s.drainPickUps([]*client{w.c})
		} else {
			w.s.drainPickUps([]*client{w.c})
			visit() // ...or the log-in
		}
		// Let this round's session and row both finish.
		waitRows(t, st, func(rows []store.Structure) bool { return len(rows) == 2 })
		for deadline := time.Now().Add(5 * time.Second); ; time.Sleep(5 * time.Millisecond) {
			w.s.mu.Lock()
			n := len(w.s.clients)
			w.s.mu.Unlock()
			if n == 1 {
				break
			}
			if time.Now().After(deadline) {
				t.Fatal("Ana never left")
			}
		}
	}
	wantAfterRestarts(t, w.s, st, map[string]int64{ana: rounds * 7, kade: 0})
}

// The store refuses the delete: nobody is paid and the row keeps the debt,
// so the machine a restart brings back still pays each queuer once.
func TestPickUpStoreFailureKeepsTheDebt(t *testing.T) {
	ctx := context.Background()
	st := openTestStore(t)
	kade, ana, _ := structureRows(t, st)
	w := newPickUpWorld(t, st, kade)
	xp := w.s.reg.Recipes["recipe.mat.ingot.iron"].XP
	w.queue(t, kade, "Kade", 1)
	w.queue(t, ana, "Ana", 2)
	w.finish(t, 3, map[string]int64{kade: xp, ana: 2 * xp})
	w.s.persistKeys([]string{smelterKey, "s_chest"})
	if _, err := st.DB.ExecContext(ctx, `CREATE TRIGGER no_delete BEFORE DELETE ON structure
		BEGIN SELECT RAISE(ABORT, 'store down'); END`); err != nil {
		t.Fatal(err)
	}
	w.pickUp(t, 1)
	time.Sleep(1500 * time.Millisecond) // the background write fails, a sweep passes
	w.s.CloseAll()
	if k, a := rowXP(t, st, kade), rowXP(t, st, ana); k != 0 || a != 0 {
		t.Fatalf("paid %d and %d with the machine's row still there", k, a)
	}
	if _, err := st.DB.ExecContext(ctx, `DROP TRIGGER no_delete`); err != nil {
		t.Fatal(err)
	}
	s := bootMachineWorld(t, st)
	owed := s.machineOf(structureByKey(t, s, smelterKey)).XPOwed
	if want := map[string]map[string]int64{kade: {"smithing": xp}, ana: {"smithing": 2 * xp}}; !reflect.DeepEqual(owed, want) {
		t.Fatalf("after the restart the machine owes %v, want %v", owed, want)
	}
}

// Nothing owed: the XP was collected by a touch first, and the pick-up works
// as it always did, adding nothing.
func TestPickUpWithNothingOwed(t *testing.T) {
	st := openTestStore(t)
	kade, _, _ := structureRows(t, st)
	w := newPickUpWorld(t, st, kade)
	xp := w.s.reg.Recipes["recipe.mat.ingot.iron"].XP
	w.queue(t, kade, "Kade", 1)
	w.finish(t, 1, map[string]int64{kade: xp})
	w.a.cmdOK(t, 1, protocol.OpMachine, fmt.Sprintf(`{"structure":%d,"action":"peek"}`, w.smelter.ID))
	if got := sheetXP(w.c, xp); got != xp {
		t.Fatalf("the touch paid %d, want %d", got, xp)
	}
	w.pickUp(t, 2)
	machineGone(t, st)
	wantAfterRestarts(t, w.s, st, map[string]int64{kade: xp})
}
