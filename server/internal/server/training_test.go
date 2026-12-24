package server

import (
	"context"
	"encoding/binary"
	"encoding/json"
	"math"
	"os"
	"reflect"
	"testing"
	"time"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/store"
)

func stationJoin(t *testing.T, url, token string) (*wsClient, stationView) {
	t.Helper()
	c := hello(t, url, token, "ignored")
	if typ, _ := c.next(t); typ != protocol.MsgHelloAck {
		t.Fatalf("first frame %d", typ)
	}
	v := stationRead(t, c)
	if v.Workshop == nil || len(v.Workshop.Recipes) != 4 || v.Workshop.Recipes[0].ID != pulserRecipe {
		t.Fatal("station missing its workbench recipe")
	}
	recipe := v.Workshop.Recipes[0]
	if len(v.Workshop.Items) != len(recipe.Inputs)+2 || v.Workshop.Items[recipe.Output.Item].Name == "" {
		t.Fatal("station should expose scrap, parts and the pistol")
	}
	for _, part := range recipe.Inputs {
		if v.Workshop.Items[part.Item].Name == "" {
			t.Fatalf("missing training component %s", part.Item)
		}
	}
	return c, v
}
func stationRead(t *testing.T, c *wsClient) stationView {
	t.Helper()
	typ, b := c.next(t)
	var v stationView
	if typ != protocol.MsgStation || json.Unmarshal(b, &v) != nil {
		t.Fatalf("unexpected station frame %x", typ)
	}
	return v
}
func stationSend(t *testing.T, c *wsClient, q stationRequest) {
	t.Helper()
	b, _ := json.Marshal(q)
	c.sendFrame(t, append(binary.LittleEndian.AppendUint16(nil, protocol.MsgStation), b...))
}
func stationDo(t *testing.T, c *wsClient, action string) stationView {
	t.Helper()
	stationSend(t, c, stationRequest{Action: action})
	return stationRead(t, c)
}

// stationPass lets d pass on the station's clock without sleeping. The
// clients' earlier messages are handled first, at the time they were sent:
// a move gets no answer, so each client pings and waits for the pong. Any
// station frame before it is an answer the test did not expect.
func stationPass(t *testing.T, w *Server, d time.Duration, clients ...*wsClient) {
	t.Helper()
	for _, c := range clients {
		c.sendFrame(t, protocol.EncodePing(protocol.Ping{}))
		if typ, b := c.next(t); typ != protocol.MsgPong {
			t.Fatalf("unexpected frame %x before the clock moved: %s", typ, b)
		}
	}
	w.stationSkip.Add(int64(d))
}
func waitRelease(t *testing.T, w *Server, token string) {
	t.Helper()
	until := time.Now().Add(3 * time.Second)
	for time.Now().Before(until) {
		w.mu.Lock()
		gone := w.seats[token] == nil
		w.mu.Unlock()
		if gone {
			return
		}
		time.Sleep(10 * time.Millisecond)
	}
	t.Fatal("session not released")
}

func salvageKit(t *testing.T, w *Server, order [4]int, afterFirst func(), clients ...*wsClient) {
	t.Helper()
	mask := 0
	move := func(x, z float64) {
		stationPass(t, w, time.Second, clients...)
		for _, c := range clients {
			stationSend(t, c, stationRequest{Action: "move", X: x, Z: z})
		}
	}
	for i, index := range order {
		x := salvagePoints[index].x
		mask |= 1 << index
		parts := 1
		if mask&(1<<shelfModule) != 0 && i > 0 {
			parts++
		}
		if index != 0 {
			if index == 1 {
				move(6, 6)
				move(4, 6)
			} else {
				move(10.2, 6)
			}
			move(x, 6)
			move(x, 4)
			move(x, 3)
		} else {
			move(x, 6)
		}
		for _, c := range clients {
			if i == 0 {
				stationSend(t, c, stationRequest{Action: "gather", Module: 1})
				if v := stationRead(t, c); v.Busy != "" || len(v.Bag) != 0 {
					t.Fatal("out-of-reach motor accepted")
				}
			}
			stationSend(t, c, stationRequest{Action: "gather", Module: index + 1})
			v := stationRead(t, c)
			if index == shelfModule {
				if v.Busy != "" || len(v.Bag) != parts || v.Bag[parts-1].Item != "comp.magazine" {
					t.Fatalf("loose magazine: %+v", v)
				}
				stationSend(t, c, stationRequest{Action: "gather", Module: index + 1})
				if len(stationRead(t, c).Bag) != parts {
					t.Fatal("duplicate magazine")
				}
				continue
			}
			if v.Module != index+1 || v.Busy != "gather" || v.Duration <= 0 {
				t.Fatalf("gather %d: %+v", i, v)
			}
		}
		stationPass(t, w, 4*time.Second, clients...)
		for _, c := range clients {
			v := stationDo(t, c, "poll")
			if v.Salvaged != mask || len(v.Bag) != parts || (i < 3 && v.Step != "salvage") {
				t.Fatalf("partial salvage %+v", v)
			}
		}
		if i == 0 {
			if afterFirst != nil {
				afterFirst()
			}
			for _, c := range clients {
				if v := stationDo(t, c, "gather"); v.Busy != "" || len(v.Bag) != parts {
					t.Fatal("depleted module yielded twice")
				}
			}
		}
		if index != 0 {
			move(x, 4)
			move(x, 6)
			if index == 1 {
				move(4, 6)
				move(6, 6)
			} else {
				move(10.2, 6)
			}
		}
		move(8, 6)
	}
}

func TestStationTwoPlayers(t *testing.T) {
	ctx := context.Background()
	st := openTestStore(t)
	if dsn := os.Getenv("STATION_TEST_DATABASE_URL"); dsn != "" {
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
	live := map[string]*store.Player{}
	for _, id := range []string{"Alba", "Bex", "Cy"} {
		p := store.Player{Token: id, Name: id, AccountID: "owner-" + id, Credits: 72, Inventory: []store.Stack{{Item: "ammo.cell", Qty: 9}}}
		create := st.CreateTrainee
		if id == "Cy" {
			create = st.PutPlayer
		}
		if err := create(ctx, &p); err != nil {
			t.Fatal(err)
		}
		var err error
		live[id], err = st.GetPlayer(ctx, id)
		if err != nil {
			t.Fatal(err)
		}
	}
	world, url := newStrictWorld(t, st, false)
	a, first := stationJoin(t, url, "Alba")
	b, second := stationJoin(t, url, "Bex")
	if !reflect.DeepEqual(first, second) || first.Step != "salvage" || world.OnlineCount() != 0 {
		t.Fatal("public seat or wrong start")
	}
	wantClosedCode(t, hello(t, url, "Alba", "duplicate"), protocol.CloseAlreadyPlaying)
	if stationDo(t, a, "craft").Notice == "" {
		t.Fatal("craft before salvage")
	}
	for _, op := range []string{"party", "chat", "trade", "drop", "store", "deploy", "hit"} {
		if stationDo(t, b, op).Notice == "" {
			t.Fatal(op)
		}
	}
	// Two independent network clients walk the same path at walking speed.
	walk := func(w *Server, x, z, dx, dz float64, clients ...*wsClient) {
		for i := 1; i <= 12; i++ {
			stationPass(t, w, 300*time.Millisecond, clients...)
			for _, c := range clients {
				stationSend(t, c, stationRequest{Action: "move", X: x + dx*float64(i), Z: z + dz*float64(i)})
			}
		}
	}
	// Through the walls, then 3 m of clear deck at once.
	for _, to := range [][2]float64{{20, 6}, {8, 15}} {
		stationSend(t, a, stationRequest{Action: "move", X: to[0], Z: to[1]})
		if v := stationRead(t, a); !v.Reset || v.X != 8 || v.Z != 18 {
			t.Fatalf("allowed teleport to %v", to)
		}
	}
	walk(world, 8, 18, 0, -1, a, b)
	// Quit at the motor without interacting. Neither an objective change
	// nor a later message should be needed to save the last accepted move.
	stationSend(t, a, stationRequest{Action: "move", X: 8.125, Z: 6, Aim: [3]float64{1, 0, 0}})
	a.conn.Close()
	waitRelease(t, world, "Alba")
	a, arrived := stationJoin(t, url, "Alba")
	if arrived.Step != "salvage" || len(arrived.Bag) != 0 || arrived.X != 8.125 || arrived.Z != 6 || arrived.Pose == nil || arrived.Pose.Aim[0] != 1 {
		t.Fatalf("lost walk to salvage before interaction: %q (%g, %g)", arrived.Step, arrived.X, arrived.Z)
	}
	stationPass(t, world, time.Second, a)
	stationDo(t, a, "gather")
	stationSend(t, a, stationRequest{Action: "move", X: 8, Z: 7})
	if v := stationRead(t, a); v.Busy != "" || len(v.Bag) != 0 || v.Reset {
		t.Fatal("moving must cancel salvage")
	}
	// Jumping in place must interrupt work just like walking away.
	stationDo(t, b, "gather")
	stationPass(t, world, 200*time.Millisecond, b)
	stationSend(t, b, stationRequest{Action: "move", X: 8, Y: .7, Z: 6})
	if v := stationRead(t, b); v.Reset || v.Busy != "" || len(v.Bag) != 0 {
		t.Fatal("jump did not cancel salvage")
	}
	stationSend(t, b, stationRequest{Action: "move", X: 8, Y: 6, Z: 6})
	if v := stationRead(t, b); !v.Reset {
		t.Fatal("accepted above-ceiling move")
	}
	// B keeps working while A reconnects with one completed pickup.
	pilots := []*wsClient{a, b}
	salvageKit(t, world, [4]int{1, 0, 2, 3}, func() {
		a.conn.Close()
		waitRelease(t, world, "Alba")
		a, arrived = stationJoin(t, url, "Alba")
		pilots[0] = a
		if arrived.Step != "salvage" || arrived.Salvaged != 2 || len(arrived.Bag) != 1 {
			t.Fatal("partial salvage lost")
		}
	}, pilots...)
	av, bv := stationDo(t, a, "poll"), stationDo(t, b, "poll")
	if av.Step != "bench" || len(av.Bag) != 2 || av.Bag[0].Item != "mat.scrap" || av.Bag[0].Qty != 3 || !reflect.DeepEqual(av.Bag, bv.Bag) {
		t.Fatalf("independent kits %+v %+v", av, bv)
	}
	t.Log("both players reclaimed four components across four shared locations")
	walk(world, 8, 6, 1, 0, a, b)
	for _, c := range []*wsClient{a, b} {
		if v := stationDo(t, c, "recover"); v.Bag[0].Qty != 3 || len(v.Bag) != 2 {
			t.Fatal("recovery bypassed refinement")
		}
		if stationDo(t, c, "craft").Step != "bench" {
			t.Fatal("premature pistol")
		}
	}
	for _, part := range []string{"barrel", "grip", "receiver"} {
		q := stationRequest{Action: "craft", Recipe: "training.recipe.comp." + part}
		for _, c := range []*wsClient{a, b} {
			stationSend(t, c, q)
			if v := stationRead(t, c); v.Step != "crafting" || v.Order == nil || v.Order.Recipe != q.Recipe {
				t.Fatalf("component start %+v", v)
			}
		}
		stationPass(t, world, 6*time.Second, a, b)
		for _, c := range []*wsClient{a, b} {
			if v := stationDo(t, c, "collect"); v.Step != "bench" || v.Bag[len(v.Bag)-1].Item != "comp."+part {
				t.Fatalf("component collect %+v", v)
			}
			stationSend(t, c, q)
			if stationRead(t, c).Step != "bench" {
				t.Fatal("duplicate component")
			}
		}
	}
	for _, c := range []*wsClient{a, b} {
		v := stationDo(t, c, "craft")
		if v.Step != "crafting" || v.Order == nil || v.Busy != "" || len(v.Bag) != 0 {
			t.Fatalf("escrow %+v", v)
		}
	}
	stationPass(t, world, 450*time.Millisecond, a)
	a.conn.Close()
	waitRelease(t, world, "Alba")
	a, av = stationJoin(t, url, "Alba")
	if av.Step != "crafting" || av.Order == nil || av.Order.Remaining <= 0 || av.Order.Remaining >= av.Order.Duration {
		t.Fatalf("lost order %+v", av)
	}
	if v := stationDo(t, a, "collect"); v.Notice == "" || len(v.Bag) != 0 {
		t.Fatal("early collect")
	}
	stationPass(t, world, time.Second, a, b)
	stationSend(t, b, stationRequest{Action: "move", X: 20, Z: 8})
	a.conn.Close()
	waitRelease(t, world, "Alba")
	stationPass(t, world, 9*time.Second, b)
	a, av = stationJoin(t, url, "Alba")
	if av.Order == nil || av.Order.Remaining != 0 || len(av.Bag) != 0 {
		t.Fatal("offline output not waiting")
	}
	if v := stationDo(t, b, "collect"); v.Notice == "" || v.Order == nil {
		t.Fatal("remote pickup")
	}
	stationSend(t, b, stationRequest{Action: "move", X: 20, Z: 6})
	av, bv = stationDo(t, a, "collect"), stationDo(t, b, "collect")
	for _, v := range []stationView{av, bv} {
		if v.Step != "equip" || len(v.Bag) != 1 || v.Bag[0].Item != "weapon.sidearm" || v.Bag[0].UID == 0 || len(v.Held) != 0 {
			t.Fatalf("output %+v", v)
		}
	}
	if av.Bag[0].UID == bv.Bag[0].UID {
		t.Fatal("shared weapon")
	}
	t.Logf("%s: offline and walk-away orders collected once, distinct pistol UIDs %d and %d", st.Dialect, av.Bag[0].UID, bv.Bag[0].UID)
	if v := stationDo(t, a, "recover"); !reflect.DeepEqual(v.Bag, av.Bag) {
		t.Fatal("recovery duplicated weapon")
	}
	if v := stationDo(t, a, "equip"); !v.Equipped {
		t.Fatal(v)
	}
	a.conn.Close()
	b.conn.Close()
	waitRelease(t, world, "Alba")
	waitRelease(t, world, "Bex")
	world.CloseAll()
	next, addr := newStrictWorld(t, st, false)
	a, restored := stationJoin(t, addr, "Alba")
	b, other := stationJoin(t, addr, "Bex")
	if restored.Step != "range" || !restored.Equipped || !reflect.DeepEqual(restored.Bag, av.Bag) || !reflect.DeepEqual(other.Bag, bv.Bag) || other.Equipped {
		t.Fatal("restart drift")
	}
	b.conn.Close()
	waitRelease(t, next, "Bex")
	if restored.X != 20 || restored.Z != 6 {
		t.Fatalf("equip moved pilot on restart: (%g,%g)", restored.X, restored.Z)
	}
	walk(next, 20, 6, 1, 0, a)
	walk(next, 32, 6, 0, -5.5/12, a)
	if v := stationDo(t, a, "refill"); v.Reserve != 24 {
		t.Fatal(v)
	}
	if v := stationDo(t, a, "reload"); v.Busy != "reload" {
		t.Fatal(v)
	}
	stationPass(t, next, 1500*time.Millisecond, a)
	if v := stationDo(t, a, "poll"); v.Loaded != 12 {
		t.Fatal(v)
	}
	for i := -1; i <= 1; i++ {
		stationPass(t, next, 220*time.Millisecond, a)
		x := float64(i) * 3.75
		length := math.Hypot(x, 15.18)
		stationSend(t, a, stationRequest{Action: "fire", Aim: [3]float64{x / length, 0, -15.18 / length}})
		restored = stationRead(t, a)
		if i == -1 {
			a.conn.Close()
			waitRelease(t, next, "Alba")
			a, restored = stationJoin(t, addr, "Alba")
			if restored.Step != "range" || restored.Hits != 1 || !restored.Reloaded || !restored.Equipped ||
				!reflect.DeepEqual(restored.Bag, av.Bag) || restored.Loaded+restored.Reserve != 0 {
				t.Fatalf("lost range progress or retained temporary rounds: %+v", restored)
			}
			stationDo(t, a, "refill")
			stationDo(t, a, "reload")
			stationPass(t, next, 1500*time.Millisecond, a)
			if v := stationDo(t, a, "poll"); v.Loaded != 12 {
				t.Fatal(v)
			}
		}
	}
	if restored.Step != "qualified" || restored.Hits != 7 || restored.Loaded+restored.Reserve != 0 {
		t.Fatalf("range %+v", restored)
	}
	a.conn.Close()
	waitRelease(t, next, "Alba")
	a, restored = stationJoin(t, addr, "Alba")
	if restored.Step != "qualified" || restored.X != 32 || restored.Z != .5 {
		t.Fatal(restored)
	}
	replay, v := stationJoin(t, addr+"?replay=1", "Cy")
	if !v.Replay || v.Step != "salvage" {
		t.Fatal("replay")
	}
	wantClosedCode(t, hello(t, addr, "Cy", "live"), protocol.CloseAlreadyPlaying)
	walk(next, 8, 18, 0, -1, replay)
	salvageKit(t, next, [4]int{2, 3, 0, 1}, nil, replay)
	if v := stationDo(t, replay, "poll"); len(v.Bag) != 2 || v.Step != "bench" {
		t.Fatal(v)
	}
	if v := stationDo(t, a, "poll"); v.Step != "qualified" {
		t.Fatal(v)
	}
	replay.conn.Close()
	waitRelease(t, next, "Cy")
	if cp, _, err := st.LoadTraining(ctx, "Cy"); err != nil || cp != nil {
		t.Fatal("replay persisted")
	}
	if again, fresh := stationJoin(t, addr+"?replay=1", "Cy"); fresh.Step != "salvage" || len(fresh.Bag) != 0 {
		t.Fatal("replay did not start empty")
	} else {
		again.conn.Close()
		waitRelease(t, next, "Cy")
	}
	for id, original := range live {
		got, err := st.GetPlayer(ctx, id)
		if err != nil || !reflect.DeepEqual(got, original) {
			t.Fatalf("public state changed for %s", id)
		}
	}
	observer := hello(t, addr, "Cy", "ignored")
	if wantSeated(t, observer) != "Cy" || next.OnlineCount() != 1 {
		t.Fatal("public visibility")
	}
	if v := stationDo(t, a, "poll"); v.Step != "qualified" {
		t.Fatal("public message leaked")
	}
	if err := st.DeletePlayer(ctx, "Alba"); err != nil {
		t.Fatal(err)
	}
	next.Kick([]string{"Alba"})
	wantClosed(t, a)
	if cp, _, err := st.LoadTraining(ctx, "Alba"); err != nil || cp != nil {
		t.Fatal("orphan checkpoint")
	}
	observer.conn.Close()
	waitRelease(t, next, "Cy")
	t.Log("restart, equip, three hits, reload, qualification, isolated replay, public join and deletion passed")
}

func TestStationIdleAndBoundary(t *testing.T) {
	ctx := context.Background()
	st := openTestStore(t)
	p := store.Player{Token: "private", AccountID: "owner", Name: "Solo"}
	if err := st.CreateTrainee(ctx, &p); err != nil {
		t.Fatal(err)
	}
	w, url := newStrictWorld(t, st, false)
	w.stationTimeout = 100 * time.Millisecond
	a, _ := stationJoin(t, url, p.Token)
	time.Sleep(170 * time.Millisecond)
	stationSend(t, a, stationRequest{Action: "poll"})
	wantClosed(t, a)
	waitRelease(t, w, p.Token)
	b, v := stationJoin(t, url, p.Token)
	if v.Step != "salvage" {
		t.Fatal("idle cleanup erased state")
	}
	b.sendFrame(t, binary.LittleEndian.AppendUint16(nil, protocol.MsgCmd))
	b.conn.SetReadDeadline(time.Now().Add(testTimeout))
	if _, _, err := b.conn.ReadMessage(); err == nil {
		t.Fatal("public command reached station")
	}
	waitRelease(t, w, p.Token)
	now := time.Now()
	runner := trainingRoom{x: 8, z: 18, lastMove: now}
	if !runner.move(8, 17.25, now.Add(100*time.Millisecond)) || runner.move(8, 16.25, now.Add(200*time.Millisecond)) {
		t.Fatal("sprint travel budget")
	}
	r := trainingRoom{x: 19, z: 18, credit: 2.5, lastMove: time.Now()}
	if r.move(21, 18, time.Now()) {
		t.Fatal("walked through closed skip gate")
	}
	r.state.Step = "skipped"
	if !r.move(21, 18, time.Now()) {
		t.Fatal("confirmed shortcut blocked")
	}
}
