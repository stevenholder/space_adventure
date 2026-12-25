package mesh

import (
	"bufio"
	"context"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"slices"
	"strings"
	"sync"
	"syscall"
	"testing"
	"time"

	"space-adventure/server/internal/store"
)

// These tests need Postgres (`make test-pg`). Each names the row of the
// failure matrix in docs/SERVER-MESH.md it proves.

var (
	haven = Place{ID: "haven"}
	space = Place{ID: "space"}
	ctx   = context.Background()
)

// world is an empty migrated database with characters kade and vex in haven,
// each with a rifle and a bank.
type world struct {
	t  *testing.T
	st *store.Store
	db *DB
}

func newWorld(t *testing.T) *world {
	t.Helper()
	dsn := os.Getenv("TEST_DATABASE_URL")
	if dsn == "" {
		t.Skip("TEST_DATABASE_URL not set; run `make test-pg`")
	}
	st, err := store.Open(dsn)
	if err != nil {
		t.Fatal(err)
	}
	clear := func() {
		st.DB.Exec(`DROP SCHEMA public CASCADE`)
		st.DB.Exec(`CREATE SCHEMA public`)
	}
	clear()
	if err := st.Migrate(ctx); err != nil {
		t.Fatal(err)
	}
	db, err := Open(dsn)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { db.Close(); clear(); st.Close() })
	w := &world{t, st, db}
	for i, name := range []string{"kade", "vex"} {
		uid := int64(10 * (i + 1))
		w.ok(st.PutPlayer(ctx, &store.Player{Token: "tok-" + name, CharacterID: name, Name: name, AccountID: "acc", Credits: 100, Planet: "haven",
			Inventory: store.Stacks{{Item: "weapon.pulse", Qty: 1, UID: uid + 1}, {Item: "mat.parts", Qty: 5}}}))
		w.ok(st.PutStructure(ctx, &store.Structure{ID: "bank:tok-" + name, Owner: "tok-" + name, Item: "bank", Stacks: store.Stacks{{Item: "weapon.smg", Qty: 1, UID: uid + 2}}}))
	}
	return w
}

func (w *world) ok(err error) {
	w.t.Helper()
	if err != nil {
		w.t.Fatal(err)
	}
}

func (w *world) want(err, target error) {
	w.t.Helper()
	if !errors.Is(err, target) {
		w.t.Fatalf("got %v, want %v", err, target)
	}
}

func (w *world) host(places ...Place) *Host {
	w.t.Helper()
	h, err := w.db.Register(ctx, HostInfo{Addr: "x", Build: "b", DataHash: "data", Capacity: 64})
	w.ok(err)
	for _, p := range places {
		w.ok(h.TakePlace(ctx, p))
	}
	w.ok(h.SetState(ctx, "ready"))
	return h
}

func (w *world) take(h *Host, name string, p Place) *Taken {
	w.t.Helper()
	c, err := h.TakeCharacter(ctx, "tok-"+name, p)
	w.ok(err)
	return c
}

// kill ends h's lease as time would, without h knowing.
func (w *world) kill(h *Host) {
	w.t.Helper()
	w.exec(`UPDATE mesh_host SET lease_until_ms = 1 WHERE host_uid = $1`, h.UID)
}

func (w *world) exec(q string, args ...any) {
	w.t.Helper()
	_, err := w.st.DB.Exec(q, args...)
	w.ok(err)
}

func (w *world) count(q string, args ...any) (n int64) {
	w.t.Helper()
	w.ok(w.st.DB.QueryRow(q, args...).Scan(&n))
	return n
}

func (w *world) credits(name string) int64 {
	w.t.Helper()
	return w.count(`SELECT credits FROM player WHERE character_id = $1`, name)
}

// save saves c with credits n.
func save(h *Host, c *Taken, n int64) error {
	row := c.Row.Clone()
	row.Credits = n
	return h.Save(ctx, Save{Place: c.Place, Characters: []CharacterSave{{Character: c.Character, Row: &row, Storage: c.Storage}}})
}

// audit is what must hold after every test: every item uid once, one owner,
// no arrival without its committed transfer.
func (w *world) audit(uids ...int64) {
	w.t.Helper()
	var got []int64
	add := func(stacks []store.Stack) {
		for _, s := range stacks {
			if s.UID != 0 {
				got = append(got, s.UID)
			}
		}
	}
	for _, name := range []string{"kade", "vex"} {
		p, err := w.st.GetPlayer(ctx, "tok-"+name)
		w.ok(err)
		if p != nil {
			add(p.Inventory)
		}
	}
	rows, err := w.st.ListStructures(ctx)
	w.ok(err)
	for _, r := range rows {
		add(r.Stacks)
	}
	vehicles, err := store.ReadVehicles(ctx, w.st.DB, "1 = 1")
	w.ok(err)
	for _, v := range vehicles {
		add(v.Stacks)
	}
	slices.Sort(got)
	if len(uids) == 0 {
		uids = []int64{11, 12, 21, 22}
	}
	if !slices.Equal(got, uids) {
		w.t.Errorf("item uids %v, want %v", got, uids)
	}
	if n := w.count(`SELECT count(*) FROM (SELECT arrival_id FROM player UNION ALL SELECT arrival_id FROM vehicle) p WHERE arrival_id IS NOT NULL AND NOT EXISTS
		(SELECT 1 FROM mesh_transfer t WHERE t.id = p.arrival_id AND t.state = 'committed')`); n != 0 {
		w.t.Errorf("%d arrivals without their transfer", n)
	}
}

// arrivals is what a source sends for travellers.
func (w *world) arrivals(cs ...*Taken) (out []Arrival) {
	w.t.Helper()
	for _, c := range cs {
		row := c.Row.Clone()
		row.Token = ""
		a := Arrival{CharacterID: c.ID, Row: &row}
		for _, st := range c.Storage {
			key, ok := StorageKey(c.token, st.ID)
			if !ok {
				w.t.Fatalf("no storage key for %q", st.ID)
			}
			st.ID, st.Owner = key, ""
			a.Storage = append(a.Storage, st)
		}
		out = append(out, a)
	}
	return out
}

func snap(json string) Snapshot { return Snapshot{Version: SnapshotVersion, Tick: 7, JSON: json} }

func chars(cs ...*Taken) (out []*Character) {
	for _, c := range cs {
		out = append(out, c.Character)
	}
	return out
}

// crossing is kade (and vex) reserved from haven to space.
func (w *world) crossing(names ...string) (src, dst *Host, tr *Transfer, cs []*Taken) {
	w.t.Helper()
	src, dst = w.host(haven), w.host(space)
	for _, n := range names {
		cs = append(cs, w.take(src, n, haven))
	}
	tr, err := src.Reserve(ctx, haven, space, "", chars(cs...))
	w.ok(err)
	return src, dst, tr, cs
}

// ---- ownership ------------------------------------------------------------

func TestTakeSaveRelease(t *testing.T) {
	w := newWorld(t)
	h := w.host(haven)
	c := w.take(h, "kade", haven)
	if c.ID != "kade" || c.Epoch != 1 || len(c.Row.Inventory) != 2 || len(c.Storage) != 1 {
		t.Fatalf("taken: %+v", c)
	}
	// F16: a second login finds a live owner, on this host or another.
	_, err := h.TakeCharacter(ctx, "tok-kade", haven)
	w.want(err, ErrHeld)
	_, err = h.TakeCharacter(ctx, "tok-nobody", haven)
	w.want(err, ErrNoCharacter)

	if n, err := Online(ctx, w.st.DB); err != nil || n != 1 {
		t.Errorf("online: %d, %v", n, err)
	}
	w.ok(save(h, c, 90))
	row := c.Row.Clone()
	row.Credits, row.Pos = 80, [3]float64{1, 2, 3}
	w.ok(h.Save(ctx, Save{Place: haven, Characters: []CharacterSave{{Character: c.Character, Row: &row, Release: true,
		Safe: &SafePlace{Place: "haven", Pos: row.Pos, Quat: [4]float64{0, 0, 0, 1}}}}}))
	w.want(save(h, c, 1), ErrNotOwner) // released: over
	if n, err := Online(ctx, w.st.DB); err != nil || n != 0 {
		t.Errorf("online after leaving: %d, %v", n, err)
	}
	c = w.take(h, "kade", haven)
	if c.Epoch != 2 || c.Row.Credits != 80 || c.Safe == nil || c.Safe.Pos != row.Pos || c.Rev != 2 {
		t.Fatalf("taken again: %+v safe %+v", c, c.Safe)
	}
	// A character is only taken where it is, by whoever holds that place.
	other := w.host(space)
	_, err = other.TakeCharacter(ctx, "tok-vex", space)
	w.want(err, ErrNoCharacter)
	_, err = other.TakeCharacter(ctx, "tok-vex", haven)
	w.want(err, ErrPlaceLost)
	w.audit()
}

// F21: of two hosts for one place the second gets nothing while the first
// lives; F12: once it is dead the place and its characters move, and the old
// host can write neither.
func TestTakeover(t *testing.T) {
	w := newWorld(t)
	a := w.host(haven)
	c := w.take(a, "kade", haven)
	b := w.host()
	w.want(b.TakePlace(ctx, haven), ErrHeld)
	w.kill(a)
	w.ok(b.TakePlace(ctx, haven))
	c2 := w.take(b, "kade", haven)
	w.ok(save(b, c2, 55))
	w.want(save(a, c, 1), ErrPlaceLost)
	w.want(a.Renew(ctx), ErrLeaseLost)
	if n := w.credits("kade"); n != 55 {
		t.Fatalf("credits %d, want the new owner's 55", n)
	}
	w.audit()
}

// F21, at the same moment.
func TestOnePlaceHolderInARace(t *testing.T) {
	w := newWorld(t)
	var wg sync.WaitGroup
	var mu sync.Mutex
	won := 0
	for range 6 {
		h := w.host()
		wg.Go(func() {
			err := h.TakePlace(ctx, haven)
			mu.Lock()
			defer mu.Unlock()
			if err == nil {
				won++
			} else if !errors.Is(err, ErrHeld) {
				t.Errorf("a loser got %v", err)
			}
		})
	}
	wg.Wait()
	if won != 1 {
		t.Fatalf("%d hosts hold haven", won)
	}
}

// F23: the lease is over and nobody has taken anything: still no write.
func TestExpiredHostWritesNothing(t *testing.T) {
	w := newWorld(t)
	src, dst, tr, cs := w.crossing("kade")
	w.kill(src)
	w.want(save(src, cs[0], 1), ErrLeaseLost)
	w.want(src.Renew(ctx), ErrLeaseLost)
	w.want(src.SetState(ctx, "ready"), ErrLeaseLost)
	w.want(src.Extend(ctx, tr.ID), ErrLeaseLost)
	_, err := src.Abort(ctx, tr.ID)
	w.want(err, ErrLeaseLost)
	_, err = src.TakeCharacter(ctx, "tok-vex", haven)
	w.want(err, ErrLeaseLost)
	_, err = dst.Commit(ctx, tr.ID, snap("{}"), w.arrivals(cs[0])) // F24: the source's lease
	w.want(err, ErrLeaseLost)
	if n := w.credits("kade"); n != 100 {
		t.Fatalf("credits %d", n)
	}
	w.audit()
}

// F30: the lease ends while a renewal, a save and a commit wait for a lock.
func TestLeaseEndsWhileWaiting(t *testing.T) {
	for _, what := range []string{"renew", "save", "commit"} {
		t.Run(what, func(t *testing.T) {
			w := newWorld(t)
			src, dst, tr, cs := w.crossing("kade")
			w.exec(`UPDATE mesh_host SET lease_until_ms = `+dbNow+` + 700 WHERE host_uid = $1`, src.UID)
			hold, err := w.st.DB.Begin()
			w.ok(err)
			_, err = hold.Exec(`SELECT 1 FROM mesh_host WHERE host_uid = $1 FOR UPDATE`, src.UID)
			w.ok(err)
			done := make(chan error, 1)
			go func() {
				switch what {
				case "renew":
					done <- src.Renew(ctx)
				case "save":
					done <- save(src, cs[0], 1)
				case "commit":
					_, err := dst.Commit(ctx, tr.ID, snap("{}"), w.arrivals(cs[0]))
					done <- err
				}
			}()
			time.Sleep(1200 * time.Millisecond)
			select {
			case err := <-done:
				t.Fatalf("it did not wait: %v", err)
			default:
			}
			w.ok(hold.Rollback()) // the row did not change
			w.want(<-done, ErrLeaseLost)
			if n := w.credits("kade"); n != 100 {
				t.Fatalf("credits %d", n)
			}
		})
	}
}

// #284: an edit of somebody who plays is refused, also when it meets a renewal
// at the last moment of a lease; a dead host's character is free.
func TestEditWaitsForTheHost(t *testing.T) {
	w := newWorld(t)
	h := w.host(haven)
	kade := w.take(h, "kade", haven)
	edit := func(name string) error {
		return h.db.EditCharacter(ctx, "tok-kade", name, "hair.none", "skin.01", "suit.slate", "char.player")
	}
	w.want(edit("Kade2"), ErrHeld)
	w.exec(`UPDATE mesh_host SET lease_until_ms = `+dbNow+` + 100 WHERE host_uid = $1`, h.UID)
	renewal, err := w.st.DB.Begin()
	w.ok(err)
	_, err = renewal.Exec(`UPDATE mesh_host SET lease_until_ms = `+dbNow+` + 15000 WHERE host_uid = $1`, h.UID)
	w.ok(err)
	time.Sleep(300 * time.Millisecond) // over, for whoever does not wait
	done := make(chan error, 1)
	go func() { done <- edit("Kade2") }()
	time.Sleep(300 * time.Millisecond)
	w.ok(renewal.Commit())
	w.want(<-done, ErrHeld)
	w.ok(save(h, kade, 1))
	w.kill(h)
	w.ok(edit("Kade2"))
	w.want(h.db.EditCharacter(ctx, "tok-nobody", "X", "hair.none", "skin.01", "suit.slate", "char.player"), ErrNoCharacter)
}

// F25: a takeover that starts during a save waits for it and reads it, even
// when the lease ends while the save still holds its locks.
func TestTakeoverWaitsForASave(t *testing.T) {
	w := newWorld(t)
	a := w.host(haven)
	c := w.take(a, "kade", haven)
	b := w.host()
	w.exec(`UPDATE mesh_host SET lease_until_ms = `+dbNow+` + 600 WHERE host_uid = $1`, a.UID)
	saving, finish, saved := make(chan struct{}), make(chan struct{}), make(chan error, 1)
	go func() { // a save, stopped with all its locks held and its checks passed
		saved <- w.db.tx(ctx, "saving", func(t *tx) error {
			err := t.fence(a, haven)
			if err == nil {
				row := c.Row.Clone()
				row.Credits = 77
				c.Rev++
				err = t.saveRow(a, &CharacterSave{Character: c.Character, Row: &row})
			}
			if err == nil {
				err = t.live(a.UID)
			}
			close(saving)
			<-finish
			return err
		})
	}()
	<-saving
	time.Sleep(700 * time.Millisecond) // the lease is over
	if n := w.count(`SELECT count(*) FROM mesh_host WHERE host_uid = $1 AND lease_until_ms <= `+dbNow, a.UID); n != 1 {
		t.Fatal("the lease still runs")
	}
	took := make(chan error, 1)
	go func() { took <- b.TakePlace(ctx, haven) }()
	select {
	case err := <-took:
		t.Fatalf("the takeover did not wait: %v", err)
	case <-time.After(300 * time.Millisecond):
	}
	close(finish)
	w.ok(<-saved)
	w.ok(<-took)
	if c2 := w.take(b, "kade", haven); c2.Row.Credits != 77 {
		t.Fatalf("the new owner read %d credits, not the save's 77", c2.Row.Credits)
	}
}

// F11: a save that timed out lands after a newer one.
func TestLateSaveIsRefused(t *testing.T) {
	w := newWorld(t)
	h := w.host(haven)
	c := w.take(h, "kade", haven)
	old := *c.Character
	w.ok(save(h, c, 90))
	late := *c
	late.Character = &old
	w.want(save(h, &late, 1), ErrStale)
	if n := w.credits("kade"); n != 90 {
		t.Fatalf("credits %d", n)
	}
}

// F17: an edit or a delete from the site ends the host's right to save, and
// a save never brings a deleted character back.
func TestEditAndDeleteEndOwnership(t *testing.T) {
	w := newWorld(t)
	src, dst, tr, cs := w.crossing("kade", "vex")
	w.ok(w.st.EditCharacter(ctx, "tok-kade", "Kade2", "hair.none", "skin.01", "suit.slate", "char.player"))
	w.want(save(src, cs[0], 1), ErrNotOwner)
	if c := w.take(src, "kade", haven); c.Row.Name != "Kade2" { // and logs in again
		t.Fatalf("taken %+v", c.Row)
	}
	w.ok(w.st.DeletePlayer(ctx, "tok-vex"))
	w.want(save(src, cs[1], 1), ErrNotOwner)
	_, err := dst.Commit(ctx, tr.ID, snap("{}"), w.arrivals(cs...))
	w.want(err, ErrNotOwner)
	if n := w.count(`SELECT count(*) FROM player`); n != 1 {
		t.Fatalf("%d characters, want 1", n)
	}
	w.audit(11, 12)
}

// F28: a host of haven neither reads, overwrites nor deletes a building of
// another place, even with its id; nor does a character write another's storage.
func TestBuildingsStayInTheirPlace(t *testing.T) {
	w := newWorld(t)
	w.ok(w.st.PutStructure(ctx, &store.Structure{ID: "s_1", Owner: "x", Item: "structure.chest", Planet: "space"}))
	h := w.host(haven)
	mine := store.Structure{ID: "s_2", Owner: "tok-kade", Item: "structure.chest", Stacks: store.Stacks{{Item: "mat.parts", Qty: 2}}}
	w.ok(h.Save(ctx, Save{Place: haven, Put: []store.Structure{mine}}))
	w.want(h.Save(ctx, Save{Place: haven, Put: []store.Structure{{ID: "s_1", Owner: "y", Item: "structure.bench"}}}), ErrIDTaken)
	w.ok(h.Save(ctx, Save{Place: haven, Delete: []string{"s_1", "bank:tok-kade"}}))
	got, err := h.Buildings(ctx, haven)
	w.ok(err)
	if len(got) != 1 || got[0].ID != "s_2" || got[0].Planet != "haven" || len(got[0].Stacks) != 1 {
		t.Fatalf("haven's buildings: %+v", got)
	}
	if n := w.count(`SELECT count(*) FROM structure WHERE id = 's_1' AND item = 'structure.chest' AND planet = 'space'`); n != 1 {
		t.Fatal("space's chest was touched")
	}
	c := w.take(h, "kade", haven)
	for _, st := range []store.Structure{{ID: "bank:tok-vex", Owner: "tok-vex"}, {ID: "bank:tok-vex", Owner: "tok-kade"}, {ID: "s_2", Owner: "tok-kade"}} {
		if err := h.Save(ctx, Save{Place: haven, Characters: []CharacterSave{{Character: c.Character, Row: c.Row, Storage: []store.Structure{st}}}}); err == nil {
			t.Errorf("kade wrote %+v", st)
		}
	}
	w.audit()
}

// A grant from a host that does not own the character is collected once.
func TestInbox(t *testing.T) {
	w := newWorld(t)
	a, b := w.host(haven), w.host(space)
	g := Grant{ID: "g1", CharacterID: "kade", JSON: `{"xp":5}`}
	for range 2 { // repeated: still one
		w.ok(b.Save(ctx, Save{Place: space, Grants: []Grant{g, {ID: "g2", CharacterID: "deleted", JSON: "{}"}}}))
	}
	c := w.take(a, "kade", haven)
	if len(c.Inbox) != 1 || c.Inbox[0] != g {
		t.Fatalf("inbox %+v", c.Inbox)
	}
	collect := Save{Place: haven, Characters: []CharacterSave{{Character: c.Character, Row: c.Row, Collect: []string{"g1"}}}}
	w.ok(a.Save(ctx, collect))
	w.ok(a.Save(ctx, collect)) // the answer to the first was lost
	// So was the payer's: it pays again, after the grant was collected.
	w.ok(b.Save(ctx, Save{Place: space, Grants: []Grant{g}}))
	collect.Characters[0].Release = true
	w.ok(a.Save(ctx, collect))
	if c = w.take(a, "kade", haven); len(c.Inbox) != 0 {
		t.Fatalf("paid twice: %+v", c.Inbox)
	}
	w.exec(`UPDATE mesh_inbox SET collected_ms = 1`)
	w.ok(w.db.Sweep(ctx))
	if n := w.count(`SELECT count(*) FROM mesh_inbox`); n != 0 {
		t.Fatal("a collected grant was kept")
	}
}

// Every answer can be lost after the database did the work. Asking again has
// to go on from there, not refuse for ever.
func TestLostAnswers(t *testing.T) {
	w := newWorld(t)
	h := w.host(haven)
	delete(h.places, haven) // as if TakePlace had failed
	w.ok(h.TakePlace(ctx, haven))
	c := w.take(h, "kade", haven)
	h.lose("tok-kade") // as if TakeCharacter had
	c = w.take(h, "kade", haven)
	_, err := h.TakeCharacter(ctx, "tok-kade", haven)
	w.want(err, ErrHeld) // but what it knows it has, it has
	_, err = h.TakeCharacter(ctx, "tok-kade", haven)
	w.want(err, ErrHeld)
	if c.Epoch != 2 {
		t.Fatalf("epoch %d", c.Epoch)
	}

	// A character that left and came back, its return's answer lost.
	w.exec(`UPDATE player SET owner_host = NULL WHERE character_id = 'kade'`)
	c = w.take(h, "kade", haven)
	if len(h.taken) != 1 {
		t.Fatalf("taken %v", h.taken)
	}
	if _, err = h.TakeCharacter(ctx, "tok-nobody", haven); len(h.taken) != 1 {
		t.Fatalf("a refused take left its mark: %v (%v)", h.taken, err)
	}

	// A save that was written while the host saw a timeout.
	gone, cancel := context.WithCancel(ctx)
	cancel()
	row := c.Row.Clone()
	if err := h.Save(gone, Save{Place: haven, Characters: []CharacterSave{{Character: c.Character, Row: &row}}}); err == nil {
		t.Fatal("a cancelled save worked")
	}
	w.exec(`UPDATE player SET save_rev = $1 WHERE character_id = 'kade'`, c.Rev)
	w.ok(save(h, c, 33))
	if n := w.credits("kade"); n != 33 {
		t.Fatalf("credits %d", n)
	}
	w.audit()
}

// A save and a delete lock in the same order: neither is a deadlock's victim.
func TestSaveAndDeleteDoNotDeadlock(t *testing.T) {
	w := newWorld(t)
	h := w.host(haven)
	for range 25 {
		w.ok(w.st.PutPlayer(ctx, &store.Player{Token: "tok-x", CharacterID: "x", Name: "x", AccountID: "acc", Planet: "haven"}))
		c := w.take(h, "x", haven)
		for _, id := range []string{"cargo:tok-x:b", "bank:tok-x", "cargo:tok-x:a"} {
			c.Storage = append(c.Storage, store.Structure{ID: id, Owner: "tok-x", Item: "bank"})
		}
		w.ok(save(h, c, 1))
		var wg sync.WaitGroup
		wg.Go(func() {
			for n := int64(2); ; n++ {
				if err := save(h, c, n); err != nil {
					if !errors.Is(err, ErrNotOwner) {
						t.Errorf("save: %v", err)
					}
					return
				}
			}
		})
		if err := w.st.DeletePlayer(ctx, "tok-x"); err != nil {
			t.Errorf("delete: %v", err)
		}
		wg.Wait()
		h.lose("tok-x")
		if n := w.count(`SELECT count(*) FROM structure WHERE owner = 'tok-x'`); n != 0 {
			t.Fatalf("%d rows of a deleted character", n)
		}
	}
}

// What a host does for characters it is playing: a write to the hold alone,
// a payment by token, and finding out that one was edited meanwhile.
func TestWhilePlaying(t *testing.T) {
	w := newWorld(t)
	h := w.host(haven)
	kade, vex := w.take(h, "kade", haven), w.take(h, "vex", haven)
	hold := kade.Storage[0]
	hold.Stacks = append(hold.Stacks, store.Stack{Item: "mat.parts", Qty: 9})
	w.ok(h.Save(ctx, Save{Place: haven, Characters: []CharacterSave{{Character: kade.Character, Storage: []store.Structure{hold}}},
		Grants: []Grant{{ID: "g", Token: "tok-vex", JSON: "{}"}, {ID: "none", Token: "tok-gone", JSON: "{}"}}}))
	if n := w.credits("kade"); n != 100 {
		t.Fatalf("a storage write changed the row: %d credits", n)
	}
	both := []*Character{kade.Character, vex.Character}
	lost, err := h.Check(ctx, both)
	w.ok(err)
	if len(lost) != 0 {
		t.Fatalf("lost %v", lost)
	}
	car := func(id, place, state string) store.Vehicle {
		return store.Vehicle{ID: id, Def: "vehicle.rover", Owner: "vex", Planet: place, State: state, Pos: [3]float64{1, 2, 3}, Rev: 1, MadeMs: 1, UsedMs: 1}
	}
	for _, v := range []store.Vehicle{car("here", "haven", store.VehicleWorld), car("there", "space", store.VehicleAway), car("towed", "space", store.VehicleTowed)} {
		w.ok(store.MakeVehicle(ctx, w.st.DB, &v))
	}
	inbox, elsewhere, err := h.News(ctx, haven, []string{"kade", "vex"})
	w.ok(err)
	if len(inbox) != 1 || inbox[0].CharacterID != "vex" {
		t.Fatalf("inbox %+v", inbox)
	}
	if len(elsewhere) != 2 || elsewhere[0].ID != "there" || elsewhere[0].Pos[2] != 3 || elsewhere[0].Owner != "vex" || elsewhere[1].State != store.VehicleTowed {
		t.Fatalf("elsewhere %+v", elsewhere)
	}
	w.ok(w.st.EditCharacter(ctx, "tok-kade", "Kade2", "hair.none", "skin.01", "suit.slate", "char.player"))
	if lost, err = h.Check(ctx, both); err != nil || len(lost) != 1 || lost[0].ID != "kade" {
		t.Fatalf("lost %v, %v; want kade", lost, err)
	}
	w.want(h.Save(ctx, Save{Place: haven, Characters: []CharacterSave{{Character: kade.Character, Storage: []store.Structure{hold}}}}), ErrNotOwner)
	if n, err := LiveHosts(ctx, w.st.DB); err != nil || n != 1 {
		t.Fatalf("%d live hosts, %v", n, err)
	}
	w.audit()
}

// A host stops itself 10 s after its last good renewal, 5 s before anybody
// can take over.
func TestLive(t *testing.T) {
	h := &Host{db: &DB{lease: leaseFor}, good: time.Now()}
	if h.RenewEvery() != 5*time.Second || !h.Live() {
		t.Fatalf("a new host renews every %v, live %v", h.RenewEvery(), h.Live())
	}
	h.good = time.Now().Add(-9500 * time.Millisecond)
	if !h.Live() {
		t.Fatal("stopped too early")
	}
	h.good = time.Now().Add(-10 * time.Second)
	if h.Live() {
		t.Fatal("still running after 10 s without a renewal")
	}
}

// A clean shutdown leaves nothing to wait for.
func TestRelease(t *testing.T) {
	w := newWorld(t)
	a, b := w.host(haven), w.host()
	w.ok(a.Release(ctx))
	w.ok(b.TakePlace(ctx, haven))
	w.want(a.Renew(ctx), ErrLeaseLost)
}

func TestNeedsPostgres(t *testing.T) {
	if _, err := Open("sqlite:///tmp/x.db"); err == nil {
		t.Fatal("the mesh opened SQLite")
	}
}

// ---- crossings ------------------------------------------------------------

// A crew crosses together with everything; F5 the source is gone after the
// commit; F7, F9 a commit asked twice; F10 the old source saves; then the
// first save retires the snapshot.
func TestCrossing(t *testing.T) {
	w := newWorld(t)
	src, dst, tr, cs := w.crossing("vex", "kade")
	w.ok(src.Extend(ctx, tr.ID))
	list := w.arrivals(cs...)
	list[1].Row.Credits = 60 // kade, not yet saved at the freeze
	list[1].Row.Pos = [3]float64{4, 5, 6}
	moved, err := dst.Commit(ctx, tr.ID, snap(`{"ship":1}`), list)
	w.ok(err)
	w.audit()
	again, err := dst.Commit(ctx, tr.ID, snap(`{"ship":2}`), list)
	w.ok(err)
	if len(moved) != 2 || len(again) != 2 || *moved[0] != *again[0] || moved[0].ID != "kade" || moved[0].Epoch != 2 || moved[0].Place != space {
		t.Fatalf("moved %+v, again %+v", moved, again)
	}
	w.want(save(src, cs[1], 1), ErrNotOwner)
	committed, err := src.Abort(ctx, tr.ID)
	w.ok(err)
	if !committed || w.credits("kade") != 60 {
		t.Fatalf("committed %v, credits %d", committed, w.credits("kade"))
	}
	w.kill(src)

	var first Save
	first.Place = space
	for i, c := range moved {
		first.Characters = append(first.Characters, CharacterSave{Character: c, Row: list[1-i].Row, Arrived: true, Safe: &SafePlace{Place: "space"}})
	}
	w.ok(dst.Save(ctx, first))
	w.exec(`UPDATE mesh_transfer SET expires_ms = 1`)
	w.ok(w.db.Sweep(ctx))
	if n := w.count(`SELECT count(*) FROM mesh_transfer`); n != 0 {
		t.Fatal("a finished transfer was kept")
	}
	w.audit()
}

// The vehicle a crew sits in moves with them, in the same commit, or none of
// them does (docs/VEHICLES.md "On the mesh"). Whose it is does not matter.
func TestCrossingInAVehicle(t *testing.T) {
	w := newWorld(t)
	src, dst, none, cs := w.crossing("kade")
	tr, err := src.Reserve(ctx, haven, space, "ship", chars(cs...))
	w.ok(err)
	ship := store.Vehicle{ID: "ship", Def: "ship.v1", Owner: "vex", OwnerName: "Vex", State: store.VehicleWorld, Health: 400,
		Rev: 1, Stacks: store.Stacks{{Item: "weapon.dmr", Qty: 1, UID: 31}}, MadeMs: 1, UsedMs: 1}
	uids := []int64{11, 12, 21, 22, 31}
	w.ok(src.Save(ctx, Save{Place: haven, Make: []store.Vehicle{ship}}))
	there := func(place string) {
		t.Helper()
		rows, err := store.ReadVehicles(ctx, w.st.DB, "planet = $1", place)
		w.ok(err)
		if len(rows) != 1 || rows[0].Owner != "vex" || len(rows[0].Stacks) != 1 {
			t.Fatalf("in %s: %+v", place, rows)
		}
		w.audit(uids...)
	}
	frozen := ship
	frozen.Rev, frozen.Pos = 2, [3]float64{1, 2, 3}
	cross := snap(`{}`)
	cross.Vehicle = &frozen

	// Somebody wrote it after the freeze, or it is not there: nobody moves.
	late := ship
	late.Rev = 5
	w.ok(src.Save(ctx, Save{Place: haven, Vehicles: []store.Vehicle{late}}))
	_, err = dst.Commit(ctx, tr.ID, cross, w.arrivals(cs...))
	w.want(err, ErrNotOwner)
	// Another vehicle than the one reserved, or none where there is one.
	_, err = dst.Commit(ctx, tr.ID, snap(`{}`), w.arrivals(cs...))
	w.want(err, ErrTransfer)
	_, err = dst.Commit(ctx, none.ID, cross, w.arrivals(cs...))
	w.want(err, ErrTransfer)
	if n := w.count(`SELECT count(*) FROM player WHERE character_id = 'kade' AND planet = 'haven' AND arrival_id IS NULL`); n != 1 {
		t.Fatal("kade went without the ship")
	}
	there("haven")

	frozen.Rev = 6
	for range 2 { // the answer to the first was lost
		_, err = dst.Commit(ctx, tr.ID, cross, w.arrivals(cs...))
		w.ok(err)
		there("space")
	}
	late.Rev = 7
	w.want(src.Save(ctx, Save{Place: haven, Vehicles: []store.Vehicle{late}}), store.ErrVehicleStale)

	// Its whole crew is deleted before anybody saved: the row stays, and the
	// crossing with it, until the vehicle is written.
	w.ok(w.st.DeletePlayer(ctx, "tok-kade"))
	w.exec(`UPDATE mesh_transfer SET expires_ms = 1`)
	w.ok(w.db.Sweep(ctx))
	uids = []int64{21, 22, 31}
	there("space")
	rows, err := dst.Vehicles(ctx, space)
	w.ok(err)
	if len(rows) != 1 || rows[0].ArrivalID != tr.ID || rows[0].Pos != frozen.Pos {
		t.Fatalf("the next host reads %+v", rows)
	}
	rows[0].Rev++
	w.ok(dst.Save(ctx, Save{Place: space, Vehicles: rows}))
	w.ok(w.db.Sweep(ctx))
	if n := w.count(`SELECT (SELECT count(*) FROM mesh_transfer) + (SELECT count(*) FROM vehicle WHERE arrival_id IS NOT NULL)`); n != 0 {
		t.Fatal("the crossing is not over")
	}
	rows[0].Rev++
	w.ok(dst.Save(ctx, Save{Place: space, Drop: rows, Notes: []store.Note{{ID: "n", CharacterID: "vex", JSON: `{"taken":{}}`}}}))
	w.audit(21, 22)
	if n := w.count(`SELECT count(*) FROM mesh_inbox WHERE character_id = 'vex'`); n != 1 {
		t.Fatal("no note")
	}
}

// F2, F3, F20, F24: every way a commit is refused leaves the source owning.
func TestCommitRefused(t *testing.T) {
	for name, spoil := range map[string]struct {
		do   func(w *world, src, dst *Host, tr *Transfer)
		want error
	}{
		"expired":          {func(w *world, _, _ *Host, _ *Transfer) { w.exec(`UPDATE mesh_transfer SET expires_ms = 1`) }, ErrTransfer},
		"aborted":          {func(w *world, src, _ *Host, tr *Transfer) { _, err := src.Abort(ctx, tr.ID); w.ok(err) }, ErrTransfer},
		"destination dead": {func(w *world, _, dst *Host, _ *Transfer) { w.kill(dst) }, ErrLeaseLost},
		"destination place lost": {func(w *world, _, _ *Host, _ *Transfer) {
			w.exec(`UPDATE mesh_place SET epoch = epoch + 1 WHERE place = 'space'`)
		}, ErrPlaceLost},
		"source place lost": {func(w *world, _, _ *Host, _ *Transfer) {
			w.exec(`UPDATE mesh_place SET epoch = epoch + 1 WHERE place = 'haven'`)
		}, ErrPlaceLost},
	} {
		t.Run(name, func(t *testing.T) {
			w := newWorld(t)
			src, dst, tr, cs := w.crossing("kade")
			spoil.do(w, src, dst, tr)
			_, err := dst.Commit(ctx, tr.ID, snap("{}"), w.arrivals(cs...))
			w.want(err, spoil.want)
			if n := w.count(`SELECT count(*) FROM player WHERE character_id = 'kade' AND owner_host = $1 AND owner_epoch = 1 AND planet = 'haven' AND arrival_id IS NULL`, src.UID); n != 1 {
				t.Fatal("kade is not the source's any more")
			}
			if name != "source place lost" {
				w.ok(save(src, cs[0], 42)) // and plays on there
			}
			w.audit()
		})
	}
	w := newWorld(t)
	_, dst, tr, cs := w.crossing("kade")
	_, err := dst.Commit(ctx, tr.ID, Snapshot{Version: SnapshotVersion + 1}, w.arrivals(cs...))
	w.want(err, ErrSnapshot)
	other, err := w.db.Register(ctx, HostInfo{DataHash: "other data"})
	w.ok(err)
	w.kill(dst)
	w.ok(other.TakePlace(ctx, space))
	src := w.host()
	w.exec(`UPDATE mesh_place SET host_uid = $1 WHERE place = 'haven'`, src.UID)
	src.places[haven] = 1
	_, err = src.Reserve(ctx, haven, space, "", nil)
	w.want(err, ErrIncompatible)
}

// F1, F19: a draining host is no destination; one that leaves ends its open
// crossings, and nobody has moved.
func TestDrain(t *testing.T) {
	w := newWorld(t)
	src, dst, tr, cs := w.crossing("kade")
	w.ok(dst.SetState(ctx, "draining"))
	_, err := src.Reserve(ctx, haven, space, "", chars(cs...))
	w.want(err, ErrNotReady)
	w.ok(dst.Release(ctx))
	if n := w.count(`SELECT count(*) FROM mesh_transfer WHERE id = $1 AND state = 'aborted'`, tr.ID); n != 1 {
		t.Fatal("the reservation outlived its destination")
	}
	w.ok(save(src, cs[0], 42))

	next := w.host(space)
	back, err := src.Reserve(ctx, haven, space, "", chars(cs...))
	w.ok(err)
	w.ok(src.Release(ctx))
	_, err = next.Commit(ctx, back.ID, snap("{}"), w.arrivals(cs...))
	if err == nil {
		t.Fatal("a commit from a host that left")
	}
	w.audit()
}

// F8: commit and abort race; exactly one wins, and both know which.
func TestCommitAbortRace(t *testing.T) {
	w := newWorld(t)
	src, dst := w.host(haven), w.host(space)
	c := w.take(src, "kade", haven)
	commits := 0
	for i := range 30 {
		tr, err := src.Reserve(ctx, haven, space, "", []*Character{c.Character})
		w.ok(err)
		var moved []*Character
		var commitErr, abortErr error
		var committed bool
		var wg sync.WaitGroup
		wg.Go(func() { moved, commitErr = dst.Commit(ctx, tr.ID, snap("{}"), w.arrivals(c)) })
		wg.Go(func() {
			time.Sleep(time.Duration(i%6) * 500 * time.Microsecond)
			committed, abortErr = src.Abort(ctx, tr.ID)
		})
		wg.Wait()
		w.ok(abortErr)
		if committed != (commitErr == nil) {
			t.Fatalf("round %d: the abort says committed=%v, the commit %v", i, committed, commitErr)
		}
		if !committed {
			w.want(commitErr, ErrTransfer)
			w.ok(save(src, c, int64(i)))
			continue
		}
		commits++
		// Back home for the next round.
		w.ok(dst.Save(ctx, Save{Place: space, Characters: []CharacterSave{{Character: moved[0], Row: c.Row, Arrived: true, Release: true}}}))
		w.exec(`UPDATE player SET planet = 'haven' WHERE character_id = 'kade'`)
		c = w.take(src, "kade", haven)
	}
	t.Logf("%d of 30 committed", commits)
	w.audit()
}

// F6, F27: the destination dies after the commit, before its first save. The
// next host gets everyone still in the game, with the snapshot; F26: a login
// meanwhile takes nobody.
func TestRecover(t *testing.T) {
	w := newWorld(t)
	_, dst, tr, cs := w.crossing("kade", "vex")
	_, err := dst.Commit(ctx, tr.ID, snap(`{"ship":"here"}`), w.arrivals(cs...))
	w.ok(err)
	next := w.host()
	w.want(next.TakePlace(ctx, space), ErrHeld)
	w.kill(dst)
	w.ok(next.TakePlace(ctx, space))
	_, err = next.TakeCharacter(ctx, "tok-kade", space)
	w.want(err, ErrTransfer)
	w.ok(w.st.DeletePlayer(ctx, "tok-vex"))

	got, err := next.Recover(ctx, space)
	w.ok(err)
	if len(got) != 1 || got[0].Snapshot != snap(`{"ship":"here"}`) || len(got[0].Characters) != 1 || got[0].Characters[0].ID != "kade" || got[0].Characters[0].Epoch != 3 {
		t.Fatalf("recovered %+v", got)
	}
	// Dead again before saving: still recoverable, by the next one.
	w.kill(next)
	third := w.host(space)
	got, err = third.Recover(ctx, space)
	w.ok(err)
	if len(got) != 1 {
		t.Fatalf("recovered %+v the second time", got)
	}
	c := got[0].Characters[0]
	w.exec(`UPDATE mesh_transfer SET expires_ms = 1`)
	w.ok(w.db.Sweep(ctx))
	w.audit(11, 12) // the snapshot is still there
	w.ok(third.Save(ctx, Save{Place: space, Characters: []CharacterSave{{Character: c.Character, Row: c.Row, Arrived: true}}}))
	if got, err = third.Recover(ctx, space); err != nil || len(got) != 0 {
		t.Fatalf("recovered %+v, %v after the first save", got, err)
	}

	// The database goes back to before that save (F31) while the host lives.
	late := func(want error) *Recovered {
		t.Helper()
		r, err := third.RecoverLate(ctx, space, "tok-kade")
		if want != nil {
			w.want(err, want)
		} else {
			w.ok(err)
		}
		return r
	}
	late(ErrTransfer)
	w.exec(`UPDATE player SET arrival_id = '` + tr.ID + `' WHERE token = 'tok-kade'`)
	late(ErrHeld) // it is still played here
	third.lose("tok-kade")
	if r := late(nil); len(r.Characters) != 1 || r.Characters[0].Epoch <= c.Epoch {
		t.Fatalf("recovered %+v late", r)
	}
	late(ErrHeld)
}

// ---- two processes --------------------------------------------------------

// TestHostProcess is not a test: TestPausedProcess runs it as a second
// server that saves without pause.
func TestHostProcess(t *testing.T) {
	if os.Getenv("MESH_CHILD") == "" {
		t.Skip("run by TestPausedProcess")
	}
	db, err := Open(os.Getenv("TEST_DATABASE_URL"))
	if err != nil {
		t.Fatal(err)
	}
	db.lease = 1500 * time.Millisecond
	h, err := db.Register(ctx, HostInfo{DataHash: "data"})
	if err == nil {
		err = h.TakePlace(ctx, haven)
	}
	if err != nil {
		t.Fatal(err)
	}
	c, err := h.TakeCharacter(ctx, "tok-kade", haven)
	if err != nil {
		t.Fatal(err)
	}
	for n := int64(1000); ; n++ {
		if n%20 == 0 {
			if err := h.Renew(ctx); err != nil {
				fmt.Println("CHILD renew:", err)
			}
		}
		if err := save(h, c, n); err != nil {
			fmt.Println("CHILD refused:", err)
			return
		}
		fmt.Println("CHILD saved", n)
	}
}

// F4, F12 with a real process: it is frozen in the middle of its work, its
// lease runs out, another host takes over and saves, and it wakes up.
func TestPausedProcess(t *testing.T) {
	w := newWorld(t)
	for round := range 3 {
		child := exec.Command(os.Args[0], "-test.run=^TestHostProcess$")
		child.Env = append(os.Environ(), "MESH_CHILD=1")
		out, err := child.StdoutPipe()
		w.ok(err)
		w.ok(child.Start())
		t.Cleanup(func() { child.Process.Kill(); child.Wait() })
		lines := make(chan string, 100000)
		go func() {
			for s := bufio.NewScanner(out); s.Scan(); {
				lines <- s.Text()
			}
			close(lines)
		}()
		for range 50 + 7*round {
			select {
			case <-lines:
			case <-time.After(10 * time.Second):
				t.Fatal("the other process does not save")
			}
		}
		w.ok(child.Process.Signal(syscall.SIGSTOP))

		h := w.host()
		began := time.Now()
		for err = ErrHeld; errors.Is(err, ErrHeld); time.Sleep(20 * time.Millisecond) {
			err = h.TakePlace(ctx, haven)
			if time.Since(began) > 10*time.Second {
				t.Fatal("no takeover in 10 s")
			}
		}
		// It may have been frozen holding its row; the database ends that
		// transaction, and the statement that waited for it with a timeout.
		for err != nil && time.Since(began) < 10*time.Second {
			err = h.TakePlace(ctx, haven)
		}
		w.ok(err)
		c := w.take(h, "kade", haven)
		w.ok(save(h, c, 5))
		w.ok(child.Process.Signal(syscall.SIGCONT))
		last := ""
		for l := range lines {
			if strings.HasPrefix(l, "CHILD") {
				last = l
			}
		}
		if !strings.HasPrefix(last, "CHILD refused:") {
			t.Fatalf("the woken process ended with %q", last)
		}
		if n := w.credits("kade"); n != 5 {
			t.Fatalf("credits %d: the woken process wrote over the new owner", n)
		}
		w.ok(h.Save(ctx, Save{Place: haven, Characters: []CharacterSave{{Character: c.Character, Row: c.Row, Release: true}}}))
		w.ok(h.Release(ctx))
		t.Logf("round %d: taken over in %v; it woke to %q", round, time.Since(began).Round(time.Millisecond), last)
	}
	w.audit()
}

// lose is a host without its note that it has a character.
func (h *Host) lose(token string) {
	h.mu.Lock()
	defer h.mu.Unlock()
	delete(h.taken, token)
}
