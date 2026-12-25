package server

import (
	"context"
	"os"
	"reflect"
	"testing"

	"space-adventure/server/internal/protocol"

	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

func TestStationBoard(t *testing.T) {
	ctx := context.Background()
	st := openTestStore(t)
	if dsn := os.Getenv("DEPLOYMENT_TEST_DATABASE_URL"); dsn != "" {
		var err error
		st, err = store.Open(dsn)
		if err != nil {
			t.Fatal(err)
		}
		t.Cleanup(func() { st.Close() })
		if err = st.Migrate(ctx); err != nil {
			t.Fatal(err)
		}
	}
	checkStationBoard(t, st, func() (*Server, string) { return newStrictWorld(t, st, false) })
}

// Run the same two live boarding sessions and restart on Haven's actual
// terrain and colliders, with a separate store from the Home fixture.
func TestHavenStationBoard(t *testing.T) {
	st := openTestStore(t)
	checkStationBoard(t, st, func() (*Server, string) {
		world, err := NewHaven()
		if err != nil {
			t.Fatal(err)
		}
		return serveStrictWorld(t, world, st, false)
	})
}

func checkStationBoard(t *testing.T, st *store.Store, start func() (*Server, string)) {
	t.Helper()
	ctx := context.Background()
	s, url := start()
	gun, err := sim.NewInstance(s.reg, "weapon.sidearm", "", "Alba", sim.GradedQuality(1, 1))
	if err != nil {
		t.Fatal(err)
	}
	for _, name := range []string{"Alba", "Bex", "Kit"} {
		p := store.Player{Token: name, Name: name, AccountID: "owner" + name, Planet: s.Place(), Credits: 71, Suit: "suit.test"}
		cp := store.Training{Step: "skipped"}
		if name == "Alba" {
			cp = store.Training{Step: "qualified", Bag: []store.Stack{gun}, Equipped: true, Hits: 7, Reloaded: true}
		}
		if name == "Kit" {
			p.Inventory = []store.Stack{gun, {Item: "ammo.cell", Qty: 37}}
		}
		if err := st.CreateTrainee(ctx, &p); err != nil {
			t.Fatal(err)
		}
		if err := st.SaveTraining(ctx, name, 0, cp); err != nil {
			t.Fatal(err)
		}
	}
	a, _ := stationJoin(t, url, "Alba")
	b, _ := stationJoin(t, url, "Bex")
	// Block all candidate landing positions, then retry after the pad is clear.
	s.mu.Lock()
	old := s.solid
	x := s.pad.Pos
	s.solid = append(s.solid, protocol.Collider{Kind: protocol.ColliderSphere, Center: [3]float32{float32(x[0]), float32(x[1]), float32(x[2])}, Half: [3]float32{12}})
	s.mu.Unlock()
	if v := stationDo(t, a, "board"); v.Notice == "" || v.Step != "qualified" {
		t.Fatal(v)
	}
	s.mu.Lock()
	s.solid = old
	s.mu.Unlock()
	a.conn.Close()
	waitRelease(t, s, "Alba")
	p, _ := st.GetPlayer(ctx, "Alba")
	if len(p.Inventory) != 0 {
		t.Fatal("paid before landing")
	}
	a, _ = stationJoin(t, url, "Alba")
	stationSend(t, a, stationRequest{Action: "board"})
	stationSend(t, b, stationRequest{Action: "board"})
	stationSend(t, a, stationRequest{Action: "board"})
	if wantSeated(t, a) != "Alba" || wantSeated(t, b) != "Bex" {
		t.Fatal("identity")
	}
	check := func(name string) *store.Player {
		p, err := st.GetPlayer(ctx, name)
		if err != nil {
			t.Fatal(err)
		}
		ammo := starterCells
		if name == "Kit" {
			ammo = 37
		}
		if p.Suit != "suit.test" || p.Credits != 71 || len(p.Inventory)-sim.CountItem(p, sim.StandardUndersuit) != 2 || sim.CountItem(p, "weapon.sidearm") != 1 || sim.CountItem(p, "ammo.cell") != ammo || !s.safeAt(p.Pos) || sim.Vec(p.Pos).Sub(s.pad.Pos).Len() > 9 {
			t.Fatalf("bad landing %+v", p)
		}
		w := p.Equipped["primary"]
		if w.UID == 0 || w.Quality != gun.Quality || (name == "Bex") == (w.UID == gun.UID) {
			t.Fatalf("wrong pistol %s %+v", name, w)
		}
		receipt, rev, err := st.LoadTraining(ctx, name)
		if err != nil || rev != -1 || !receipt.Deployed || len(receipt.Bag) != 0 || (name == "Alba") != (receipt.Step == "qualified") {
			t.Fatalf("receipt %+v", receipt)
		}
		return p
	}
	pa, pb := check("Alba"), check("Bex")
	if sim.Vec(pa.Pos).Sub(pb.Pos).Len() < 2*sim.BodyRadius || s.OnlineCount() != 2 {
		t.Fatal("overlapping arrivals")
	}
	a.conn.Close()
	b.conn.Close()
	waitRelease(t, s, "Alba")
	waitRelease(t, s, "Bex")
	k, _ := stationJoin(t, url, "Kit")
	stationSend(t, k, stationRequest{Action: "board"})
	// Drop before the client consumes any acknowledgment.
	k.conn.Close()
	waitRelease(t, s, "Kit")
	check("Kit")
	s.CloseAll()
	next, addr := start()
	for _, name := range []string{"Alba", "Bex", "Kit"} {
		before := check(name)
		c := hello(t, addr, name, "other")
		if wantSeated(t, c) != name {
			t.Fatal("returned to station")
		}
		c.conn.Close()
		waitRelease(t, next, name)
		replay, v := stationJoin(t, addr+"?replay=1", name)
		if !v.Replay || stationDo(t, replay, "board").Notice == "" {
			t.Fatal("replay boarded")
		}
		replay.conn.Close()
		waitRelease(t, next, name)
		if !reflect.DeepEqual(check(name).Inventory, before.Inventory) {
			t.Fatal("repeat grant")
		}
	}
}

func TestStationGrantRollback(t *testing.T) {
	singleHostOnly(t, "a SQLite trigger is the fault")
	ctx := context.Background()
	st := openTestStore(t)
	p := store.Player{Token: "test", AccountID: "owner", Name: "Test"}
	if err := st.CreateTrainee(ctx, &p); err != nil {
		t.Fatal(err)
	}
	grant := func(p *store.Player) error { p.Inventory = []store.Stack{{Item: "ammo.cell", Qty: 24}}; return nil }
	if _, err := st.DeployTraining(ctx, p.Token, 0, "skipped", grant); err == nil {
		t.Fatal("uncleared grant")
	}
	if err := st.SaveTraining(ctx, p.Token, 0, store.Training{Step: "skipped"}); err != nil {
		t.Fatal(err)
	}
	if _, err := st.DB.Exec("CREATE TRIGGER bad BEFORE UPDATE ON player BEGIN SELECT RAISE(ABORT,'test'); END"); err != nil {
		t.Fatal(err)
	}
	if _, err := st.DeployTraining(ctx, p.Token, 1, "skipped", grant); err == nil {
		t.Fatal("expected rollback")
	}
	cp, rev, _ := st.LoadTraining(ctx, p.Token)
	row, _ := st.GetPlayer(ctx, p.Token)
	if rev != 1 || cp.Deployed || len(row.Inventory) != 0 {
		t.Fatal("partial deployment")
	}
	if _, err := st.DB.Exec("DROP TRIGGER bad"); err != nil {
		t.Fatal(err)
	}
	if _, err := st.DeployTraining(ctx, p.Token, 1, "skipped", grant); err != nil {
		t.Fatal(err)
	}
	if _, err := st.DeployTraining(ctx, p.Token, 1, "skipped", grant); err == nil {
		t.Fatal("repeat transaction")
	}
	if st.SaveTraining(ctx, p.Token, -1, *cp) == nil {
		t.Fatal("reopened receipt")
	}
}
