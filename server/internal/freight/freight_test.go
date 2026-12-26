package freight

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"math/rand"
	"net/url"
	"os"
	"path/filepath"
	"sync/atomic"
	"testing"

	"space-adventure/server/internal/store"
)

var ctx = context.Background()

// run is the whole chain on a real database.
type run struct {
	tick  int64 // ms a step
	t     testing.TB
	r     *Rules
	st    *store.Store
	now   int64
	down  map[string]bool // hosts that do not run
	road  func(depot string) (int64, string)
	write func(place string, rows []store.FreightRow) error
}

func rules(t testing.TB) *Rules {
	t.Helper()
	b, err := os.ReadFile("../../data/freight.json")
	if err != nil {
		t.Fatal(err)
	}
	r := &Rules{}
	if err := json.Unmarshal(b, r); err != nil {
		t.Fatal(err)
	}
	if err := r.Check(); err != nil {
		t.Fatal(err)
	}
	return r
}

var databases atomic.Int64

// database makes one of its own on the Postgres of dsn, so tests run at once.
func database(t testing.TB, dsn string) string {
	t.Helper()
	all, err := store.Open(dsn)
	if err != nil {
		t.Fatal(err)
	}
	name := fmt.Sprintf("freight_%d_%d", os.Getpid(), databases.Add(1))
	if _, err := all.DB.Exec("CREATE DATABASE " + name); err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() {
		if _, err := all.DB.Exec("DROP DATABASE " + name + " WITH (FORCE)"); err != nil {
			t.Error(err)
		}
		all.Close()
	})
	u, err := url.Parse(dsn)
	if err != nil {
		t.Fatal(err)
	}
	u.Path = "/" + name
	return u.String()
}

func start(t testing.TB) *run {
	t.Helper()
	dsn := os.Getenv("TEST_DATABASE_URL")
	if dsn == "" {
		dsn = "sqlite://" + filepath.Join(t.TempDir(), "f.db")
	} else {
		dsn = database(t, dsn)
	}
	st, err := store.Open(dsn)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { st.Close() })
	if err := st.Migrate(ctx); err != nil {
		t.Fatal(err)
	}
	x := &run{tick: 2000, t: t, r: rules(t), st: st, now: 1_800_000_000_000, down: map[string]bool{},
		road: func(string) (int64, string) { return 240_000, "" }}
	x.write = func(place string, rows []store.FreightRow) error {
		_, err := st.PutFreight(ctx, place, rows)
		return err
	}
	return x
}

func (x *run) lots(where string, args ...any) []store.FreightLot {
	x.t.Helper()
	ls, err := store.ReadLots(ctx, x.st.DB, where, args...)
	if err != nil {
		x.t.Fatal(err)
	}
	return ls
}

func (x *run) make(w *Way, id, class string, crates int64, serial, depot string) {
	x.t.Helper()
	l, err := x.r.NewLot(w, id, class, crates, serial, depot, x.now)
	if err != nil {
		x.t.Fatal(err)
	}
	for range 2 { // asked twice, made once
		if _, err := x.st.PutFreight(ctx, w.Home, []store.FreightRow{{Make: &l}}); err != nil {
			x.t.Fatal(err)
		}
	}
}

// errLost stands for a write whose answer nobody got.
var errLost = errors.New("no answer")

// step is one look of every host that runs. It reads all of it anew, as a
// host does that has just started.
func (x *run) step() {
	x.t.Helper()
	x.now += x.tick
	for i := range x.r.Ways {
		w := &x.r.Ways[i]
		for _, place := range []string{w.Home, x.r.Frontier} {
			if x.down[place] {
				continue
			}
			lots := x.lots(`faction = $1 AND state <> 'split'`, w.Faction)
			left, err := store.LotsLeft(ctx, x.st.DB, w.Faction)
			if err != nil {
				x.t.Fatal(err)
			}
			for _, rows := range x.r.Step(w, place, lots, left, x.now, x.road) {
				if err := x.write(place, rows); err != nil && !errors.Is(err, errLost) && !errors.Is(err, store.ErrLotStale) {
					x.t.Fatal(err)
				}
			}
			x.sound(w)
		}
	}
}

// sound is what must hold at every moment.
func (x *run) sound(w *Way) {
	x.t.Helper()
	used := map[string]int{}
	for _, l := range x.lots(`faction = $1 AND state <> 'split'`, w.Faction) {
		key := l.State
		if l.State == Depot {
			key += " " + l.Depot
		}
		used[key] += x.r.size(&l)
		if at := (l.State == Home || l.State == Lift || l.State == Origin); at != (l.Place == w.Home) {
			x.t.Fatalf("%s is at %s and written by %s", l.ID, l.State, l.Place)
		}
	}
	for _, m := range x.r.Movers {
		if used[m.ID] > m.Holds {
			x.t.Fatalf("%s: %d aboard the %s", w.Faction, used[m.ID], m.ID)
		}
	}
	for _, s := range []string{Origin, Pier} {
		if used[s] > x.r.Holds[s] {
			x.t.Fatalf("%s: %d at the %s", w.Faction, used[s], s)
		}
	}
	if used[Capital]+used[Truck] > x.r.Holds[Capital] {
		x.t.Fatalf("%s: %d at the capital, %d on its truck", w.Faction, used[Capital], used[Truck])
	}
	for _, d := range w.Depots {
		if used[Depot+" "+d] > x.r.Holds[Depot] {
			x.t.Fatalf("%d at %s", used[Depot+" "+d], d)
		}
	}
}

// until steps until done, which must be within so many minutes.
func (x *run) until(minutes int, what string, done func() bool) {
	x.t.Helper()
	for end := x.now + int64(minutes)*60_000; x.now < end; {
		if done() {
			return
		}
		x.step()
	}
	for _, l := range x.lots(`state <> 'split'`) {
		x.t.Logf("%+v", l)
	}
	x.t.Fatalf("after %d min not: %s", minutes, what)
}

func (x *run) receipts(lot string) (n int) {
	x.t.Helper()
	if err := x.st.DB.QueryRow(`SELECT count(*) FROM freight_move WHERE lot = $1 AND from_state <> to_state`, lot).Scan(&n); err != nil {
		x.t.Fatal(err)
	}
	return n
}

// demonstration is a pallet of each class for each depot, a tank and a ship.
func (x *run) demonstration() {
	x.t.Helper()
	for i := range x.r.Ways {
		w := &x.r.Ways[i]
		lots, err := x.r.Demonstration(w, x.now)
		if err != nil {
			x.t.Fatal(err)
		}
		for range 2 { // asked twice, made once
			for _, l := range lots {
				if _, err := x.st.PutFreight(ctx, w.Home, []store.FreightRow{{Make: &l}}); err != nil {
					x.t.Fatal(err)
				}
			}
		}
	}
}

func (x *run) home() bool {
	return len(x.lots(`state = 'depot' OR (state = 'capital' AND serial <> '')`)) == 24
}

// all is what the demonstration must end as (docs/INTERPLANETARY.md I3).
func (x *run) all() {
	x.t.Helper()
	crates, pieces := map[string]int64{}, map[string]int{}
	for _, l := range x.lots(`state <> 'split'`) {
		if l.Serial != "" {
			pieces[l.Depot]++
		} else {
			crates[l.Depot] += l.Qty
		}
		want := 9 // made, and eight states after it
		if l.Serial != "" {
			want = 7
		}
		if n := x.receipts(l.ID); n != want {
			x.t.Errorf("%s has %d receipts, want %d", l.ID, n, want)
		}
	}
	sum := int64(0)
	for _, w := range x.r.Ways {
		if pieces[w.Capital] != 2 {
			x.t.Errorf("%d heavy pieces at %s", pieces[w.Capital], w.Capital)
		}
		for _, d := range w.Depots {
			if sum += crates[d]; crates[d] != 18 {
				x.t.Errorf("%d crates at %s", crates[d], d)
			}
		}
	}
	if sum != 108 {
		x.t.Errorf("%d crates in all", sum)
	}
}

func TestDemonstration(t *testing.T) {
	t.Parallel()
	x := start(t)
	began := x.now
	x.demonstration()
	x.until(120, "everything has arrived", x.home)
	x.all()
	t.Logf("36 crates and 2 heavy pieces a faction: %d min from factory to the last depot", (x.now-began)/60000)
}

// Every write is lost once before it is made and once after: the end is the
// same as without, with the same receipts (I1, I4). No step remembers anything,
// so each is a restart as well.
func TestLostWrites(t *testing.T) {
	t.Parallel()
	x := start(t)
	x.demonstration()
	tried := map[string]int{}
	put, lost := x.write, 0
	x.write = func(place string, rows []store.FreightRow) error {
		id := rows[0].Move.ID
		tried[id]++
		switch tried[id] {
		case 1: // killed before the commit
			lost++
			tx, err := x.st.DB.BeginTx(ctx, nil)
			if err != nil {
				return err
			}
			if _, err := store.PutFreightIn(ctx, tx, place, rows); err != nil {
				tx.Rollback()
				return err
			}
			if err := tx.Rollback(); err != nil {
				return err
			}
			return errLost
		default: // after it, and then asked again as if nothing had come back
			if err := put(place, rows); err != nil {
				return err
			}
			lost++
			if err := put(place, rows); err != nil {
				t.Errorf("asked again: %v", err)
			}
			return errLost
		}
	}
	x.until(180, "everything has arrived", x.home)
	x.all()
	t.Logf("%d answers lost", lost)
}

// The Frontier is down while a freighter arrives: it waits, no second one
// leaves, and it is let in once (I5).
func TestFrontierDown(t *testing.T) {
	t.Parallel()
	x := start(t)
	w := &x.r.Ways[0]
	x.make(w, "C-1", "ammo", 6, "", "C5")
	x.until(20, "the freighter is away", func() bool { return len(x.lots(`state = 'carrier'`)) == 1 })
	x.down[x.r.Frontier] = true
	x.make(w, "C-2", "armor", 6, "", "C5")
	for range 1800 { // an hour
		x.step()
	}
	if ls := x.lots(`state = 'carrier'`); len(ls) != 1 || ls[0].ID != "C-1" || len(x.lots(`state = 'origin'`)) != 1 {
		t.Fatalf("while it is down: %+v", x.lots(`true`))
	}
	x.down[x.r.Frontier] = false
	x.until(60, "both have arrived", func() bool { return len(x.lots(`state = 'depot'`)) == 2 })
	if a, b := x.receipts("C-1"), x.receipts("C-2"); a != 9 || b != 9 {
		t.Errorf("%d and %d receipts, want 9", a, b)
	}
}

// A full depot, a cut road and a lost depot hold their own lots, with a reason,
// and nobody else's (I7).
func TestHeld(t *testing.T) {
	t.Parallel()
	x := start(t)
	w := &x.r.Ways[0]
	x.r.Holds[Depot] = 3
	why := map[string]string{}
	x.road = func(d string) (int64, string) { return 240_000, why[d] }
	held := func(id, state, reason string) func() bool {
		return func() bool { l := x.lots(`id = $1`, id)[0]; return l.State == state && l.Held == reason }
	}
	why["C5"] = Route
	x.make(w, "C-1", "ammo", 6, "", "C5")
	x.make(w, "C-2", "ammo", 6, "", "C6")
	x.until(60, "the open depot has its lot", held("C-2", Depot, ""))
	x.until(1, "the cut one's waits at the capital", held("C-1", Capital, Route))
	why["C5"] = ""
	x.until(20, "it is on its way", held("C-1", Truck, ""))
	why["C5"] = Enemy
	x.until(10, "it is back at the capital", held("C-1", Capital, Enemy))
	why["C5"] = ""
	x.until(30, "it is there", held("C-1", Depot, ""))
	for i := range 4 {
		x.make(w, fmt.Sprintf("C-1%d", i), "weapon", 6, "", "C5")
	}
	x.until(90, "the full depot takes no more", func() bool {
		return len(x.lots(`state = 'depot' AND depot = 'C5'`)) == 3 && len(x.lots(`state = 'capital' AND held = 'no_room'`)) == 2
	})
	for range 900 {
		x.step()
	}
	if n := len(x.lots(`state = 'capital' AND held = 'no_room'`)); n != 2 {
		t.Errorf("%d wait for room, want 2", n)
	}
}

// Whatever fails and whenever, nothing is lost or doubled.
func TestAnyFault(t *testing.T) {
	for seed := range int64(6) {
		t.Run(fmt.Sprint(seed), func(t *testing.T) {
			t.Parallel()
			x := start(t)
			x.tick = 10_000
			rnd := rand.New(rand.NewSource(seed))
			x.demonstration()
			put, why := x.write, map[string]string{}
			x.road = func(d string) (int64, string) { return 240_000, why[d] }
			x.write = func(place string, rows []store.FreightRow) error {
				switch rnd.Intn(4) {
				case 0:
					return errLost
				case 1:
					if err := put(place, rows); err != nil {
						return err
					}
					return errLost
				}
				return put(place, rows)
			}
			for i := range 720 {
				if i%6 == 0 {
					x.down[[]string{"tidemark", "cinderbank", "ilex", x.r.Frontier}[rnd.Intn(4)]] = rnd.Intn(3) == 0
					w := x.r.Ways[rnd.Intn(3)]
					why[w.Depots[rnd.Intn(2)]] = []string{"", "", Route, Enemy}[rnd.Intn(4)]
				}
				x.step()
				if x.home() {
					break
				}
			}
			clear(x.down)
			clear(why)
			x.until(240, "everything has arrived", x.home)
			n := 0
			for _, l := range x.lots(`state <> 'split'`) {
				n += int(l.Qty)
			}
			if n != 108+6 {
				t.Errorf("seed %d: %d crates and pieces, want 114", seed, n)
			}
		})
	}
}
