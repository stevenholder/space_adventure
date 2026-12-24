package server

// Issue #163: a machine whose output was hauled away looks empty and can be
// picked up while it still owes its queuers XP. Every queuer, online or not,
// must end up with exactly what their units earned, and nobody else's.

import (
	"context"
	"database/sql"
	"database/sql/driver"
	"errors"
	"fmt"
	"net/http"
	"net/http/httptest"
	"path/filepath"
	"reflect"
	"strings"
	"sync/atomic"
	"testing"
	"time"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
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
	if _, err := w.s.chestMoveFor(&client{ident: &identity{}}, w.smelter.ID, "in", func(in *store.Player) error {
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
	if got := row.Skills.XP["smithing"]; !meshTests() && got != 5+2*xp { // a mesh pays the inbox; the restarts below collect it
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
			// Her seat stays taken until her last save is done.
			left := len(w.s.clients) == 1 && w.s.seats[ana] == nil
			w.s.mu.Unlock()
			if left {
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
	singleHostOnly(t, "a SQLite trigger is the fault")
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
	// Picked up again in that world, with the store well: paid at last, once.
	w2 := newStillWorld(t, st)
	c := w2.join(t, kade)
	give(c)
	w2.pickUp(t, c, smelterKey)
	w2.settled(t)
	wantAfterRestarts(t, w2.s, st, map[string]int64{kade: xp, ana: 2 * xp})
	machineGone(t, st)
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

// stillWorld is a server on a store whose tick and sweep never run: a test
// makes each step itself, so the order between them is the test's. Reading
// the store while it stands is what a hard crash at that moment would leave.
type stillWorld struct {
	s   *Server
	url string
}

func newStillWorld(t *testing.T, st *store.Store) *stillWorld {
	t.Helper()
	s, err := New(terrain.Generate(1337), 1337)
	if err != nil {
		t.Fatal(err)
	}
	if err := s.SetStore(st); err != nil {
		t.Fatal(err)
	}
	s.SetGuests(false)
	mux := http.NewServeMux()
	mux.HandleFunc("/ws", s.HandleWS)
	ts := httptest.NewServer(mux)
	t.Cleanup(ts.Close)
	t.Cleanup(s.CloseAll)
	return &stillWorld{s, "ws" + strings.TrimPrefix(ts.URL, "http") + "/ws"}
}

// eventually polls cond for up to 5 s.
func eventually(t *testing.T, what string, cond func() bool) {
	t.Helper()
	for deadline := time.Now().Add(5 * time.Second); !cond(); time.Sleep(2 * time.Millisecond) {
		if time.Now().After(deadline) {
			t.Fatalf("never happened: %s", what)
		}
	}
}

// join seats token and returns its session once it is in the world.
func (w *stillWorld) join(t *testing.T, token string) (c *client) {
	t.Helper()
	ha, err := protocol.DecodeHelloAck(hello(t, w.url, token, "").nextOf(t, protocol.MsgHelloAck))
	if err != nil {
		t.Fatal(err)
	}
	eventually(t, token+" published", func() bool {
		w.s.mu.Lock()
		defer w.s.mu.Unlock()
		c = w.s.clients[ha.EntityID]
		return c != nil
	})
	return c
}

// machine puts an empty-looking smelter that owes debt into the world only:
// storing it is the test's business.
func (w *stillWorld) machine(owner string, debt map[string]int64) {
	owed := map[string]map[string]int64{}
	for token, xp := range debt {
		owed[token] = map[string]int64{"smithing": xp}
	}
	addMachine(w.s, "structure.smelter", ground(w.s, sim.Vec{0, 1, 0}), owner, &machineState{XPOwed: owed})
}

// pickUp lands c's finished pick-up channel on structure key and waits for the
// machine to leave the world (its debt is written first, in the background).
func (w *stillWorld) pickUp(t *testing.T, c *client, key string) {
	t.Helper()
	e := structureByKey(t, w.s, key)
	w.s.mu.Lock()
	c.pickup = pickUpState{structure: e.ID, pending: true}
	w.s.mu.Unlock()
	give(c)
	w.s.drainPickUps([]*client{c})
	eventually(t, "the machine left the world", func() bool {
		w.s.mu.Lock()
		defer w.s.mu.Unlock()
		return w.s.world.Ents[e.ID] == nil
	})
}

// owe leaves things as a pick-up does the moment the machine is gone and
// nobody is paid yet: the debt in its row and in settling.
func (w *stillWorld) owe(t *testing.T, owner string, debt map[string]int64) {
	t.Helper()
	owed := map[string]map[string]int64{}
	for token, xp := range debt {
		owed[token] = map[string]int64{"smithing": xp}
	}
	if err := w.s.store.PutStructure(context.Background(), &store.Structure{ID: smelterKey, Owner: owner,
		Item: "structure.smelter", Machine: encodeMachine(&machineState{XPOwed: owed})}); err != nil {
		t.Fatal(err)
	}
	w.s.mu.Lock()
	w.s.settling = map[string]map[string]map[string]int64{smelterKey: owed}
	w.s.mu.Unlock()
}

func (w *stillWorld) owing() bool {
	w.s.mu.Lock()
	defer w.s.mu.Unlock()
	return len(w.s.settling) > 0
}

func (w *stillWorld) settled(t *testing.T) {
	t.Helper()
	eventually(t, "the debt is settled", func() bool { return !w.owing() })
	w.s.sessionMu.Lock() // the settlement has let go: the sheets are paid too
	w.s.sessionMu.Unlock()
}

// wantRow checks what the store holds right now.
func wantRow(t *testing.T, st *store.Store, when, token string, want int64) {
	t.Helper()
	if got := rowXP(t, st, token); got != want {
		t.Errorf("%s: %s's row holds %d smithing XP, want %d", when, token, got, want)
	}
}

// Review R1: an autosave right after the payment, before any XP sweep, must
// not put the older sheet back. No shutdown: the store is read as a crash
// would leave it, then a fresh world loads it.
func TestPickUpAutosaveBeforeSweepKeepsAward(t *testing.T) {
	st := openTestStore(t)
	kade, _, _ := structureRows(t, st)
	w := newStillWorld(t, st)
	c := w.join(t, kade)
	w.machine(kade, map[string]int64{kade: 7})
	w.pickUp(t, c, smelterKey)
	w.settled(t)
	wantRow(t, st, "settled", kade, 7)
	c.ident.save(context.Background()) // the autosave; the sweep has not run
	wantRow(t, st, "autosaved", kade, 7)
	if got := newStillWorld(t, st).join(t, kade).ident.Snapshot().Skills.XP["smithing"]; got != 7 {
		t.Errorf("after the crash %d smithing XP, want 7", got)
	}
}

// Review R1: an autosave that took its copy before the pick-up and is still
// on its way to the store must land before the payment, not over it.
func TestPickUpWaitsForSaveInFlight(t *testing.T) {
	singleHostOnly(t, "it takes SQLite's only connection")
	ctx := context.Background()
	st := openTestStore(t)
	kade, _, _ := structureRows(t, st)
	w := newStillWorld(t, st)
	c := w.join(t, kade)
	w.owe(t, kade, map[string]int64{kade: 7})
	time.Sleep(100 * time.Millisecond) // the join has read what he missed
	conn, err := st.DB.Conn(ctx)       // SQLite's only one: every store call now queues
	if err != nil {
		t.Fatal(err)
	}
	defer conn.Close()
	queued := st.DB.Stats().WaitCount
	saved := make(chan struct{})
	go func() { defer close(saved); c.ident.save(ctx) }()
	eventually(t, "the old sheet waits at the store", func() bool { return st.DB.Stats().WaitCount == queued+1 })
	go w.s.settlePickUp(smelterKey, nil)
	eventually(t, "the settlement started", func() bool {
		if w.s.sessionMu.TryLock() {
			w.s.sessionMu.Unlock()
			return false
		}
		return true
	})
	time.Sleep(100 * time.Millisecond)
	if n := st.DB.Stats().WaitCount - queued; n != 1 {
		t.Errorf("%d store calls queued: the settlement did not wait for the save in flight", n)
	}
	conn.Close()
	<-saved
	w.settled(t)
	wantRow(t, st, "both landed", kade, 7)
}

// Review R2: the player disconnects between the sweep taking their XP and
// adding it to the sheet. The final save must have it.
func TestDisconnectDuringXPSweepKeepsAward(t *testing.T) {
	st := openTestStore(t)
	kade, _, _ := structureRows(t, st)
	w := newStillWorld(t, st)
	c := w.join(t, kade)
	w.s.mu.Lock()
	c.awardLocked("smithing", 7)
	w.s.mu.Unlock()
	left := make(chan struct{})
	taken := false
	w.s.xpTaken = func(got *client) {
		taken = got == c
		go func() { defer close(left); c.teardown() }()
		eventually(t, "the session left the world", func() bool {
			w.s.mu.Lock()
			defer w.s.mu.Unlock()
			return w.s.clients[c.id] == nil
		})
		select {
		case <-left:
			t.Error("the final save did not wait for the XP the sweep had taken")
		case <-time.After(200 * time.Millisecond):
		}
	}
	w.s.skillsTick()
	if !taken {
		t.Fatal("setup: the sweep took nothing")
	}
	<-left
	wantRow(t, st, "disconnected", kade, 7)
}

// Review R2, the other end: a touch that runs as the session is torn down
// leaves the debt on the machine, since nothing would save the award.
func TestMachineKeepsDebtWhenToucherIsLeaving(t *testing.T) {
	st := openTestStore(t)
	kade, _, _ := structureRows(t, st)
	w := newStillWorld(t, st)
	c := w.join(t, kade)
	m := &machineState{XPOwed: map[string]map[string]int64{kade: {"smithing": 7}}}
	c.teardown()
	w.s.mu.Lock()
	defer w.s.mu.Unlock()
	if paid := w.s.payMachineXPLocked(c, m); paid != nil || m.XPOwed[kade]["smithing"] != 7 {
		t.Errorf("paid %v to a closed session, still owed %v", paid, m.XPOwed)
	}
}

// Review R3, after #217: a token has one seat, guest or account, so two
// sessions of one player can no longer overlap (a second hello is closed
// 4001; TestJoin_OneSeatPerToken). What is left of the case is the
// sequence: the settled XP is in the row through the session's saves, its
// leaving, and a reconnect's saves.
func TestPickUpAcrossAReconnect(t *testing.T) {
	ctx := context.Background()
	st := openTestStore(t)
	kade, _, _ := structureRows(t, st)
	const ana = "tok-guest"
	if err := st.PutPlayer(ctx, &store.Player{Token: ana, Name: "Ana"}); err != nil {
		t.Fatal(err)
	}
	w := newStillWorld(t, st)
	w.s.SetGuests(true)
	owner := w.join(t, kade)
	a := w.join(t, ana)
	w.machine(kade, map[string]int64{ana: 7})
	w.pickUp(t, owner, smelterKey)
	w.settled(t)
	a.ident.save(ctx)
	wantRow(t, st, "autosaved", ana, 7)
	a.teardown()
	wantRow(t, st, "left", ana, 7)
	c := w.join(t, ana) // the reconnect, once the old session has gone
	c.ident.save(ctx)
	wantRow(t, st, "the reconnect autosaved", ana, 7)
	w.s.CloseAll()
	wantRow(t, st, "closed", ana, 7)
}

// Review R3: a session that is not in the world but has a save still to come
// (leaving, or a join not yet published) is paid like any other.
func TestPickUpPaysSessionOutsideTheWorld(t *testing.T) {
	st := openTestStore(t)
	kade, ana, _ := structureRows(t, st)
	w := newStillWorld(t, st)
	owner, a := w.join(t, kade), w.join(t, ana)
	w.s.mu.Lock()
	delete(w.s.clients, a.id) // leave's first half
	w.s.mu.Unlock()
	w.machine(kade, map[string]int64{ana: 7})
	w.pickUp(t, owner, smelterKey)
	w.settled(t)
	a.teardown() // ...and its final save
	wantRow(t, st, "left", ana, 7)
	w.s.mu.Lock()
	n := len(w.s.seated)
	w.s.mu.Unlock()
	if n != 1 {
		t.Errorf("%d sessions still seated, want only the owner's", n)
	}
}

// Review R3: a (re)connect that is reading its row as the pick-up lands. The
// payment waits for it to be seated, so it cannot start from the unpaid row.
func TestPickUpWaitsForJoinReadingItsRow(t *testing.T) {
	singleHostOnly(t, "it takes SQLite's only connection")
	ctx := context.Background()
	st := openTestStore(t)
	kade, ana, _ := structureRows(t, st)
	w := newStillWorld(t, st)
	w.owe(t, kade, map[string]int64{ana: 7})
	conn, err := st.DB.Conn(ctx) // SQLite's only one: every store call now queues
	if err != nil {
		t.Fatal(err)
	}
	defer conn.Close()
	queued := st.DB.Stats().WaitCount
	hello(t, w.url, ana, "")
	eventually(t, "the join waits for its row", func() bool { return st.DB.Stats().WaitCount == queued+1 })
	go w.s.settlePickUp(smelterKey, nil)
	eventually(t, "the settlement started", func() bool {
		if st.DB.Stats().WaitCount > queued+1 {
			return true // it went past the join: the check below says so
		}
		if w.s.sessionMu.TryRLock() {
			w.s.sessionMu.RUnlock()
			return false
		}
		return true
	})
	if n := st.DB.Stats().WaitCount - queued; n != 1 {
		t.Errorf("%d store calls queued: the settlement did not wait for the join", n)
	}
	conn.Close()
	w.settled(t)
	var a *client
	eventually(t, "Ana published", func() bool {
		w.s.mu.Lock()
		defer w.s.mu.Unlock()
		for _, c := range w.s.clients {
			if c.ident.token == ana {
				a = c
			}
		}
		return a != nil
	})
	a.ident.save(ctx)
	wantRow(t, st, "joined and autosaved", ana, 7)
}

// Review R4: the machine's row never reached the store, or is older than the
// debt. Its absence is no proof of payment: everyone is paid in full, once.
func TestPickUpOfMachineTheStoreMissed(t *testing.T) {
	for _, tc := range []struct {
		name string
		old  map[string]int64 // the stored row's debt; nil = no row
	}{{"no row", nil}, {"a row from before the last units", map[string]int64{"tok-ana": 7}}} {
		t.Run(tc.name, func(t *testing.T) {
			ctx := context.Background()
			st := openTestStore(t)
			kade, ana, _ := structureRows(t, st)
			w := newStillWorld(t, st)
			c := w.join(t, kade)
			if tc.old != nil {
				w.machine(kade, tc.old)
				w.s.persistStructure(smelterKey)
				w.s.mu.Lock()
				for _, e := range w.s.world.Ents {
					if st := structureOf(e); st != nil && st.Key == smelterKey {
						w.s.world.Remove(e.ID)
					}
				}
				w.s.mu.Unlock()
			}
			w.machine(kade, map[string]int64{kade: 7, ana: 14})
			w.pickUp(t, c, smelterKey)
			w.settled(t)
			wantRow(t, st, "settled", kade, 7)
			wantRow(t, st, "settled", ana, 14)
			if rows, err := st.ListStructures(ctx); err != nil || len(rows) != 0 {
				t.Errorf("rows left behind: %+v, %v", rows, err)
			}
			wantAfterRestarts(t, w.s, st, map[string]int64{kade: 7, ana: 14})
		})
	}
}

// Review B2: the store refuses the machine's row from the day it is placed.
// The pick-up is refused in words and the machine stays, since nothing durable
// holds the debt; with the store well again, the same pick-up pays it.
func TestPickUpRefusedWhileStoreCannotHoldTheDebt(t *testing.T) {
	singleHostOnly(t, "a SQLite trigger is the fault")
	ctx := context.Background()
	st := openTestStore(t)
	kade, ana, _ := structureRows(t, st)
	w := newStillWorld(t, st)
	a, c := joinToken(t, w.s, w.url, kade)
	if _, err := st.DB.ExecContext(ctx, `CREATE TRIGGER no_insert BEFORE INSERT ON structure
		BEGIN SELECT RAISE(ABORT, 'store down'); END`); err != nil {
		t.Fatal(err)
	}
	w.machine(kade, map[string]int64{kade: 7, ana: 14})
	give(c)
	e := structureByKey(t, w.s, smelterKey)
	w.s.mu.Lock()
	c.pickup = pickUpState{structure: e.ID, pending: true}
	w.s.mu.Unlock()
	w.s.drainPickUps([]*client{c})
	if end := nextPickUpEnd(t, a); end.OK || end.Reason != "try_again" {
		t.Fatalf("pick_up_end %+v, want try_again", end)
	}
	if n := sim.CountItem(&store.Player{Inventory: c.ident.Snapshot().Inventory}, "structure.smelter"); n != 0 {
		t.Errorf("%d smelters in the bag after a refusal", n)
	}
	w.s.mu.Lock()
	owed := w.s.machineOf(e).XPOwed
	stands := w.s.world.Ents[e.ID] != nil
	w.s.mu.Unlock()
	if !stands || owed[kade]["smithing"] != 7 || owed[ana]["smithing"] != 14 || w.owing() {
		t.Fatalf("after the refusal: in the world %v, owes %v, settling %v", stands, owed, w.owing())
	}
	if _, err := st.DB.ExecContext(ctx, `DROP TRIGGER no_insert`); err != nil {
		t.Fatal(err)
	}
	w.pickUp(t, c, smelterKey)
	w.settled(t)
	wantRow(t, st, "paid at last", ana, 14)
	wantAfterRestarts(t, w.s, st, map[string]int64{kade: 7, ana: 14})
}

// Review B2: by the time the machine leaves the world its row holds the whole
// debt, so a crash before the payment brings it back with everything owed.
func TestPickUpDebtIsDurableBeforeTheMachineGoes(t *testing.T) {
	singleHostOnly(t, "a SQLite trigger is the fault")
	ctx := context.Background()
	st := openTestStore(t)
	kade, ana, _ := structureRows(t, st)
	w := newStillWorld(t, st)
	c := w.join(t, kade)
	if _, err := st.DB.ExecContext(ctx, `CREATE TRIGGER no_delete BEFORE DELETE ON structure
		BEGIN SELECT RAISE(ABORT, 'store down'); END`); err != nil {
		t.Fatal(err)
	}
	w.machine(kade, map[string]int64{kade: 7, ana: 14}) // never written
	w.pickUp(t, c, smelterKey)
	owed := newStillWorld(t, st).s // the store as a crash leaves it, read by a fresh boot
	got := owed.machineOf(structureByKey(t, owed, smelterKey)).XPOwed
	if want := map[string]map[string]int64{kade: {"smithing": 7}, ana: {"smithing": 14}}; !reflect.DeepEqual(got, want) {
		t.Errorf("after the crash the machine owes %v, want %v", got, want)
	}
	// Still running: the payment is tried again without waiting for shutdown.
	if _, err := st.DB.ExecContext(ctx, `DROP TRIGGER no_delete`); err != nil {
		t.Fatal(err)
	}
	for deadline := time.Now().Add(2 * storeTimeout); w.owing() && time.Now().Before(deadline); {
		time.Sleep(20 * time.Millisecond)
	}
	w.settled(t)
	wantRow(t, st, "retried", kade, 7)
	wantRow(t, st, "retried", ana, 14)
}

// Review B1: a queuer's command holds their sheet and waits to write a
// structure while the settlement is at the store. Both must finish.
func TestPickUpSettlesBesideAQueuersCommand(t *testing.T) {
	singleHostOnly(t, "it takes SQLite's only connection")
	st := openTestStore(t)
	kade, _, _ := structureRows(t, st)
	w := newStillWorld(t, st)
	c := w.join(t, kade)
	addMachine(w.s, "structure.assembler", ground(w.s, sim.Vec{0, 1, 0}), kade, &machineState{})
	other := structureByKey(t, w.s, "m_structure.assembler")
	w.owe(t, kade, map[string]int64{kade: 7})
	conn, err := st.DB.Conn(context.Background()) // SQLite's only one
	if err != nil {
		t.Fatal(err)
	}
	defer conn.Close()
	queued := st.DB.Stats().WaitCount
	done := make(chan struct{}, 2)
	go func() { w.s.settlePickUp(smelterKey, nil); done <- struct{}{} }()
	eventually(t, "the settlement is at the store", func() bool { return st.DB.Stats().WaitCount == queued+1 })
	go func() {
		c.ident.Mutate(func(p *store.Player) { // as doCmd does
			if _, err := w.s.machineRequest(c, p, other.ID, machineReq{Action: "peek"}); err != nil {
				t.Error(err)
			}
		})
		done <- struct{}{}
	}()
	eventually(t, "the command holds the sheet", func() bool {
		if c.ident.mu.TryLock() {
			c.ident.mu.Unlock()
			return false
		}
		return true
	})
	conn.Close()
	for range 2 {
		select {
		case <-done:
		case <-time.After(5 * time.Second):
			t.Fatal("deadlock between the settlement and the command")
		}
	}
	c.ident.save(context.Background())
	wantRow(t, st, "both done", kade, 7)
}

// lossyDB is SQLite whose next commit lands without an answer; from then on no
// transaction starts until it is well. Plain writes, a sheet's save among
// them, go through all along.
type lossyDB struct {
	drv        driver.Driver
	path       string
	lose, down atomic.Bool
	refused    atomic.Int32
}

func (d *lossyDB) Driver() driver.Driver { return d.drv }
func (d *lossyDB) Connect(context.Context) (driver.Conn, error) {
	c, err := d.drv.Open(d.path)
	return lossyConn{c, d}, err
}

type lossyConn struct {
	driver.Conn
	db *lossyDB
}

func (c lossyConn) Begin() (driver.Tx, error) {
	if c.db.down.Load() {
		c.db.refused.Add(1)
		return nil, errors.New("store down")
	}
	tx, err := c.Conn.Begin() //nolint:staticcheck // the only one driver.Conn has
	return lossyTx{tx, c.db}, err
}

type lossyTx struct {
	driver.Tx
	db *lossyDB
}

func (tx lossyTx) Commit() error {
	err := tx.Tx.Commit()
	if tx.db.lose.CompareAndSwap(true, false) {
		tx.db.down.Store(true)
		return errors.New("connection lost")
	}
	return err
}

func openLossyStore(t *testing.T) (*store.Store, *lossyDB) {
	t.Helper()
	path := filepath.Join(t.TempDir(), "lossy.db")
	st, err := store.Open("sqlite://" + path)
	if err != nil {
		t.Fatal(err)
	}
	if err := st.Migrate(context.Background()); err != nil {
		t.Fatal(err)
	}
	d := &lossyDB{drv: st.DB.Driver(), path: path}
	st.DB.Close()
	st.DB = sql.OpenDB(d)
	st.DB.SetMaxOpenConns(1)
	t.Cleanup(func() { st.Close() })
	return st, d
}

// Review B3: the payment lands, its answer is lost and the retries fail. Until
// the store says which it was, no save and no join may go by the unpaid sheet:
// Kade autosaves, Ana disconnects, Bo logs in, and nobody loses the award or
// gets it twice.
func TestPickUpCommitUnknownHoldsStaleSaves(t *testing.T) {
	ctx := context.Background()
	st, db := openLossyStore(t)
	kade, ana, _ := structureRows(t, st)
	const bo = "tok-bo"
	if err := st.PutPlayer(ctx, &store.Player{Token: bo, Name: "Bo", AccountID: "acc3"}); err != nil {
		t.Fatal(err)
	}
	w := newStillWorld(t, st)
	k, a := w.join(t, kade), w.join(t, ana)
	w.owe(t, kade, map[string]int64{kade: 7, ana: 14, bo: 21})
	db.lose.Store(true)
	go w.s.settlePickUp(smelterKey, nil)
	eventually(t, "a retry failed", func() bool { return db.refused.Load() > 0 })
	wantRow(t, st, "landed unanswered", kade, 7)
	saved, left := make(chan struct{}), make(chan struct{})
	go func() { defer close(saved); k.ident.save(ctx) }()
	go func() { defer close(left); a.teardown() }()
	joining := hello(t, w.url, bo, "")
	time.Sleep(200 * time.Millisecond)
	w.s.mu.Lock()
	if n := len(w.s.seated); n != 2 {
		t.Errorf("%d sessions seated, want 2: a join read its row while the payment was unconfirmed", n)
	}
	w.s.mu.Unlock()
	select {
	case <-saved:
		t.Error("an autosave went by the unpaid sheet")
	case <-left:
		t.Error("a final save went by the unpaid sheet")
	default:
	}
	wantRow(t, st, "unconfirmed", kade, 7)
	wantRow(t, st, "unconfirmed", ana, 14)
	db.down.Store(false)
	w.settled(t)
	<-saved
	<-left
	joining.nextOf(t, protocol.MsgHelloAck)
	wantRow(t, st, "confirmed and saved", kade, 7)
	wantRow(t, st, "confirmed and left", ana, 14)
	wantAfterRestarts(t, w.s, st, map[string]int64{kade: 7, ana: 14, bo: 21})
}

// Review B3, the server closing before the store answers: it does close, and
// the final save of the unpaid sheet is dropped, not written over the award.
func TestPickUpCommitUnknownAtShutdown(t *testing.T) {
	st, db := openLossyStore(t)
	kade, _, _ := structureRows(t, st)
	w := newStillWorld(t, st)
	w.join(t, kade)
	w.owe(t, kade, map[string]int64{kade: 7})
	db.lose.Store(true)
	go w.s.settlePickUp(smelterKey, nil)
	eventually(t, "a retry failed", func() bool { return db.refused.Load() > 0 })
	w.s.CloseAll()
	wantRow(t, st, "closed", kade, 7)
	db.down.Store(false)
	wantAfterRestarts(t, newStillWorld(t, st).s, st, map[string]int64{kade: 7})
}
