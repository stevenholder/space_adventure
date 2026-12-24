package server

import (
	"context"
	"reflect"
	"testing"
	"time"

	"space-adventure/server/internal/store"
)

// A fresh range checkpoint lets this exercise the live station protocol
// independently of the timed salvage and fabrication walkthrough.
func TestStationRangeRecovery(t *testing.T) {
	ctx := context.Background()
	st := openTestStore(t)
	p := store.Player{Token: "range", Name: "Range", AccountID: "trainee", Inventory: []store.Stack{{Item: "ammo.cell", Qty: 9}}}
	if err := st.CreateTrainee(ctx, &p); err != nil {
		t.Fatal(err)
	}
	before, err := st.GetPlayer(ctx, p.Token)
	if err != nil {
		t.Fatal(err)
	}
	cp := store.Training{Step: "range", Equipped: true, Bag: []store.Stack{{Item: "weapon.sidearm", UID: 1, Qty: 1}}}
	if err := st.SaveTraining(ctx, p.Token, 0, cp); err != nil {
		t.Fatal(err)
	}
	w, url := newStrictWorld(t, st, false)
	c, v := stationJoin(t, url, p.Token)
	check := func(stage string, loaded, reserve, hits int) {
		t.Helper()
		if v.Step != "range" || !v.Equipped || v.Loaded != loaded || v.Reserve != reserve || v.Hits != hits {
			t.Fatalf("%s: %+v", stage, v)
		}
	}
	check("empty on arrival", 0, 0, 0)
	for i := 0; i < 2; i++ {
		v = stationDo(t, c, "refill")
		check("refills do not stack", 0, 24, 0)
	}
	reload := func() {
		t.Helper()
		if v = stationDo(t, c, "reload"); v.Busy != "reload" {
			t.Fatalf("reload did not start: %+v", v)
		}
		stationPass(t, w, 1500*time.Millisecond, c)
		v = stationDo(t, c, "poll")
		if !v.Reloaded || v.Busy != "" {
			t.Fatalf("reload did not finish: %+v", v)
		}
	}
	fire := func(aim [3]float64) {
		t.Helper()
		stationPass(t, w, 220*time.Millisecond, c)
		stationSend(t, c, stationRequest{Action: "fire", Aim: aim})
		v = stationRead(t, c)
	}
	reload()
	check("first magazine", 12, 12, 0)
	for remaining := 11; remaining >= 0; remaining-- {
		fire([3]float64{.6, 0, -.8})
		check("miss", remaining, 12, 0)
	}
	center := [3]float64{0, 0, -1}
	fire(center)
	check("empty trigger", 0, 12, 0)
	reload()
	check("last magazine", 12, 0, 0)
	fire(center)
	check("center hit after reload", 11, 0, 2)
	v = stationDo(t, c, "refill")
	check("loaded rounds count toward cap", 11, 13, 2)

	stationSend(t, c, stationRequest{Action: "move", X: 32, Z: 2.5})
	v = stationRead(t, c)
	check("leave with loaded pistol", 0, 0, 2)
	v = stationDo(t, c, "refill")
	check("outside the line", 0, 0, 2)
	stationPass(t, w, 600*time.Millisecond, c)
	stationSend(t, c, stationRequest{Action: "move", X: 32, Z: .5})
	v = stationDo(t, c, "refill")
	check("return for free practice", 0, 24, 2)
	// Leave during a partial reload. A cancelled reload must not award
	// ammunition or restart on its own when the player returns.
	if v = stationDo(t, c, "reload"); v.Busy != "reload" {
		t.Fatal("reload on return did not start")
	}
	stationPass(t, w, 600*time.Millisecond, c)
	stationSend(t, c, stationRequest{Action: "move", X: 32, Z: 2.5})
	v = stationRead(t, c)
	check("cancel reload on exit", 0, 0, 2)
	if v.Busy != "" {
		t.Fatal("reload still active after leaving the line")
	}
	stationPass(t, w, 600*time.Millisecond, c)
	stationSend(t, c, stationRequest{Action: "move", X: 32, Z: .5})
	v = stationDo(t, c, "refill")
	check("practice after cancelled reload", 0, 24, 2)
	reload()
	check("reload on return", 12, 12, 2)
	c.conn.Close()
	waitRelease(t, w, p.Token)
	c, v = stationJoin(t, url, p.Token)
	check("resume without practice cells", 0, 0, 2)
	c.conn.Close()
	waitRelease(t, w, p.Token)
	after, err := st.GetPlayer(ctx, p.Token)
	if err != nil {
		t.Fatal(err)
	}
	if !reflect.DeepEqual(before.Inventory, after.Inventory) {
		t.Fatalf("personal inventory changed: %v -> %v", before.Inventory, after.Inventory)
	}
}
