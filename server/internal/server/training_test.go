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
	if v.Workshop == nil || len(v.Workshop.Recipes) != 1 || v.Workshop.Recipes[0].ID != pulserRecipe {
		t.Fatal("station missing its workbench recipe")
	}
	recipe := v.Workshop.Recipes[0]
	if len(v.Workshop.Items) != len(recipe.Inputs)+1 || v.Workshop.Items[recipe.Output.Item].Name == "" {
		t.Fatal("station should expose only the parts and the pistol")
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
	for _, c := range []*wsClient{a, b} {
		if v := stationDo(t, c, "gather"); v.Busy != "gather" {
			t.Fatalf("gather %+v", v)
		}
	}
	stationPass(t, world, 2100*time.Millisecond, a, b)
	av, bv := stationDo(t, a, "poll"), stationDo(t, b, "poll")
	if av.Step != "bench" || len(av.Bag) != 4 || !reflect.DeepEqual(av.Bag, bv.Bag) {
		t.Fatalf("independent kits %+v %+v", av, bv)
	}
	t.Log("both players reclaimed four components at the same motor")
	walk(world, 8, 6, 1, 0, a, b)
	for _, c := range []*wsClient{a, b} {
		v := stationDo(t, c, "craft")
		if v.Step != "crafting" || len(v.Held) != 4 || len(v.Bag) != 0 {
			t.Fatalf("escrow %+v", v)
		}
	}
	stationPass(t, world, 450*time.Millisecond, a)
	a.conn.Close()
	waitRelease(t, world, "Alba")
	a, av = stationJoin(t, url, "Alba")
	if av.Step != "bench" || len(av.Held) != 0 || !reflect.DeepEqual(av.Bag, bv.Bag) {
		t.Fatalf("refund %+v", av)
	}
	if v := stationDo(t, a, "craft"); v.Busy != "craft" {
		t.Fatal(v)
	}
	stationPass(t, world, 4*time.Second, a, b)
	for _, c := range []*wsClient{a, b} {
		stationSend(t, c, stationRequest{Action: "poll"})
	}
	stationPass(t, world, 4100*time.Millisecond, a, b)
	av, bv = stationDo(t, a, "poll"), stationDo(t, b, "poll")
	for _, v := range []stationView{av, bv} {
		if v.Step != "equip" || len(v.Bag) != 1 || v.Bag[0].Item != "weapon.sidearm" || v.Bag[0].UID == 0 || len(v.Held) != 0 {
			t.Fatalf("output %+v", v)
		}
	}
	if av.Bag[0].UID == bv.Bag[0].UID {
		t.Fatal("shared weapon")
	}
	t.Logf("%s: interrupted craft refunded once, distinct pistol UIDs %d and %d", st.Dialect, av.Bag[0].UID, bv.Bag[0].UID)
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
	stationDo(t, replay, "gather")
	stationPass(t, next, 2100*time.Millisecond, replay)
	if v := stationDo(t, replay, "poll"); len(v.Bag) != 4 || v.Step != "bench" {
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
	r := trainingRoom{x: 19, z: 18, credit: 2.5, lastMove: time.Now()}
	if r.move(21, 18, time.Now()) {
		t.Fatal("walked through closed skip gate")
	}
	r.state.Step = "skipped"
	if !r.move(21, 18, time.Now()) {
		t.Fatal("confirmed shortcut blocked")
	}
}
