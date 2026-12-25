package server

// Phase 33 vendor caps (GDD "The vendor"; ROADMAP C240): a stock row with
// `daily` sells at most that many per character per UTC day, a refused buy
// hands its reservation back, and the count resets on a new day.

import (
	"encoding/json"
	"math"
	"strconv"
	"testing"
	"time"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/store"
)

func TestVendorDailyCap(t *testing.T) {
	s := &Server{}
	day1 := time.Date(2026, 12, 20, 23, 0, 0, 0, time.UTC)
	p := &store.Player{Credits: 10_000}
	npc := shopNPC()
	npc.Stock[0].Daily = 5
	w := testWorld(p, npc, 1.0)
	now := day1
	w.Daily = func(item string, n, limit int) (int, bool) { return s.dailyTakeLocked("kade", item, n, limit, now) }
	w.DailyBack = func(item string, n int) { s.dailyBackLocked("kade", item, n, now) }
	w.DailyLeft = func(item string, limit int) int { return s.dailyLeftLocked("kade", item, limit, now) }
	buy := func(seq uint16, qty int) protocol.CmdResult {
		t.Helper()
		return handleCmd(newCmdRate(now), now, protocol.Cmd{Seq: seq, Opcode: protocol.OpShopBuy,
			Data: []byte(`{"npc":1,"item":"widget","qty":` + strconv.Itoa(qty) + `}`)}, w)
	}
	r := buy(1, 3)
	var b struct {
		DailyLeft int `json:"daily_left"`
	}
	_ = json.Unmarshal(r.Data, &b)
	if r.Status != protocol.StatusOK || b.DailyLeft != 2 {
		t.Fatalf("first buy: %d %s", r.Status, r.Data)
	}
	if r := buy(2, 3); r.Status != protocol.StatusRefused || !json.Valid(r.Data) || string(r.Data) != `{"reason":"daily_limit"}` {
		t.Fatalf("past the cap: %d %s", r.Status, r.Data)
	}
	// A buy the shop refuses (no credits) does not spend the cap.
	p.Credits = 0
	if r := buy(3, 2); r.Status != protocol.StatusRefused {
		t.Fatalf("broke buy: %d %s", r.Status, r.Data)
	}
	if left := s.dailyLeftLocked("kade", "widget", 5, now); left != 2 {
		t.Fatalf("a refused buy spent the cap: %d left", left)
	}
	p.Credits = 10_000
	// Nor does one for a quantity there is no such thing as, either way.
	for i, qty := range []int{0, -1, -5, -100, math.MinInt, 1001, math.MaxInt} {
		if r := buy(uint16(10+i), qty); r.Status != protocol.StatusRefused || string(r.Data) != `{"reason":"bad_qty"}` {
			t.Fatalf("buy of %d: %d %s", qty, r.Status, r.Data)
		}
		if left := s.dailyLeftLocked("kade", "widget", 5, now); left != 2 {
			t.Fatalf("a buy of %d changed the cap: %d left", qty, left)
		}
	}
	if r := buy(4, 2); r.Status != protocol.StatusOK {
		t.Fatalf("the last two: %d %s", r.Status, r.Data)
	}
	// Another character has its own cap; the next UTC day starts over.
	if left := s.dailyLeftLocked("ana", "widget", 5, now); left != 5 {
		t.Fatalf("ana's cap: %d", left)
	}
	now = day1.Add(2 * time.Hour)
	if r := buy(5, 5); r.Status != protocol.StatusOK {
		t.Fatalf("next day: %d %s", r.Status, r.Data)
	}
	if p.Credits != 10_000-700 {
		t.Fatalf("credits %d, want 9300", p.Credits)
	}
}
