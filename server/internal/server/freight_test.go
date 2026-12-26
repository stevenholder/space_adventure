package server

import (
	"context"
	"encoding/json"
	"strings"
	"testing"
	"time"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/store"
)

// A Frontier alone does the whole way of every faction, tells each of its own
// and nobody else, and goes on after a restart (docs/INTERPLANETARY.md I1, I3, I8).
func TestFreightOnAServer(t *testing.T) {
	st, ctx := openTestStore(t), context.Background()
	start := func() *Server {
		s, err := NewPlanet("conflict")
		if err != nil {
			t.Fatal(err)
		}
		if err := s.SetStore(st); err != nil {
			t.Fatal(err)
		}
		s.SetTimeScale(.001)
		if err := s.SetFreight("demo"); err != nil {
			t.Fatal(err)
		}
		s.mu.Lock()
		s.lots.look(s.war)
		s.mu.Unlock()
		return s
	}
	count := func(where string) int {
		ls, err := store.ReadLots(ctx, st.DB, where)
		if err != nil {
			t.Fatal(err)
		}
		return len(ls)
	}
	until := func(s *Server, what string, done func() bool) {
		t.Helper()
		for end := time.Now().Add(time.Minute); !done(); time.Sleep(5 * time.Millisecond) {
			if time.Now().After(end) {
				t.Fatalf("not after a minute: %s", what)
			}
			if err := s.stepFreight(ctx); err != nil {
				t.Fatal(err)
			}
		}
	}
	told := func(s *Server, faction string, l *link) (fr freightFrame, frames int) {
		c := &client{}
		c.allies.Faction = faction
		s.mu.Lock()
		out := s.freightFrames(c, l)
		s.mu.Unlock()
		if len(out) == 1 {
			if err := json.Unmarshal(out[0][2:], &fr); err != nil || out[0][0] != byte(protocol.MsgFreight) {
				t.Fatalf("%x: %v", out[0][:2], err)
			}
		}
		return fr, len(out)
	}

	s := start()
	until(s, "some are over there", func() bool { return count(`state = 'pier'`) > 0 })
	s.CloseAll()
	s = start()
	defer s.CloseAll()
	until(s, "all have arrived", func() bool { return count(`state = 'depot' OR (state = 'capital' AND serial <> '')`) == 24 })
	if n := count(`true`); n != 24 {
		t.Errorf("%d lots, want 24", n)
	}
	var moves int
	if err := st.DB.QueryRow(`SELECT count(*) FROM freight_move WHERE from_state <> to_state`).Scan(&moves); err != nil {
		t.Fatal(err)
	}
	if want := 18*9 + 6*7; moves != want {
		t.Errorf("%d receipts, want %d", moves, want)
	}

	asks := &link{freight: true}
	for faction, letter := range map[string]string{"compact": "C", "league": "L", "assembly": "A"} {
		fr, n := told(s, faction, asks)
		if n != 1 || !fr.Full || len(fr.Lots) != 8 {
			t.Fatalf("%s is told %d frames, %d lots", faction, n, len(fr.Lots))
		}
		for _, l := range fr.Lots {
			if !strings.HasPrefix(l.Depot, letter) {
				t.Errorf("%s is told of %+v", faction, l)
			}
		}
	}
	if fr, n := told(s, "", asks); n != 1 || len(fr.Lots) != 0 || len(fr.Runs) != 0 {
		t.Errorf("a guest is told %+v", fr)
	}
	if _, n := told(s, "compact", &link{}); n != 0 {
		t.Error("who did not ask is told")
	}
}

func TestSetFreight(t *testing.T) {
	s, err := NewPlanet("conflict")
	if err != nil {
		t.Fatal(err)
	}
	defer s.CloseAll()
	if s.SetFreight("1") == nil {
		t.Error("on without a database")
	}
	if err := s.SetStore(openTestStore(t)); err != nil {
		t.Fatal(err)
	}
	if s.SetFreight("yes") == nil {
		t.Error("a word it does not know")
	}
	rules := *s.reg.Freight
	rules.Frontier = "frontier" // what the Contested Frontier was called before it moved
	s.reg.Freight = &rules
	if err := s.SetFreight("1"); err == nil || !strings.Contains(err.Error(), "no place") {
		t.Errorf("on for a place that is not there: %v", err)
	}
	if s.lots != nil {
		t.Error("on though it was refused")
	}
}

// Two hosts, a home world and the Frontier: the Frontier is away while the
// freighter flies, and each host is killed once on the way
// (docs/INTERPLANETARY.md I1, I4, I5, I6).
func TestFreightBetweenHosts(t *testing.T) {
	st, ctx := openMeshStore(t), context.Background()
	dsn, _ := meshDSN.Load(st)
	host := func(place string) *Server {
		t.Helper()
		s, err := NewPlanet(place)
		if err != nil {
			t.Fatal(err)
		}
		startMesh(t, s, dsn.(string), place) // waits for the lease of a dead one
		if err := s.SetStore(st); err != nil {
			t.Fatal(err)
		}
		s.SetTimeScale(.001)
		if err := s.SetFreight("demo"); err != nil {
			t.Fatal(err)
		}
		s.mu.Lock()
		s.lots.look(s.war)
		s.mu.Unlock()
		return s
	}
	count := func(where string) int {
		t.Helper()
		ls, err := store.ReadLots(ctx, st.DB, where)
		if err != nil {
			t.Fatal(err)
		}
		return len(ls)
	}
	until := func(what string, done func() bool, hosts ...*Server) {
		t.Helper()
		for end := time.Now().Add(time.Minute); !done(); time.Sleep(5 * time.Millisecond) {
			if time.Now().After(end) {
				t.Fatalf("not after a minute: %s", what)
			}
			for _, s := range hosts {
				if err := s.stepFreight(ctx); err != nil {
					t.Fatal(err)
				}
			}
		}
	}

	home := host("tidemark")
	until("the first are at the station", func() bool { return count(`state = 'origin'`) > 0 }, home)
	crash(home)
	home = host("tidemark")
	until("the freighter has left with all it takes", func() bool { return count(`state = 'carrier' AND place = 'conflict'`) > 0 }, home)
	for range 50 { // nobody is there to let it in
		if err := home.stepFreight(ctx); err != nil {
			t.Fatal(err)
		}
		time.Sleep(5 * time.Millisecond)
	}
	if n := count(`state NOT IN ('home','lift','origin','carrier')`); n != 0 {
		t.Fatalf("%d lots went on without the Frontier", n)
	}

	there := host("conflict")
	until("some are at the capital", func() bool { return count(`state = 'capital'`) > 0 }, home, there)
	crash(there)
	next := host("conflict")
	before := count(`true`)
	lots, _, err := there.readFreight(ctx, "compact")
	if err != nil {
		t.Fatal(err)
	}
	for _, l := range lots {
		if l.Place != "conflict" {
			continue
		}
		to := l.FreightSpot
		to.State = "depot"
		if err := there.putFreight(ctx, "conflict", []store.FreightRow{{Move: &store.FreightMove{ID: "late", Lot: l.ID, Rev: l.Rev, To: to}}}); err == nil {
			t.Fatal("a host that lost the Frontier moved a lot")
		}
		break
	}
	until("all have arrived", func() bool { return count(`state = 'depot' OR (state = 'capital' AND serial <> '')`) == 8 }, home, next)
	if n := count(`true`); n != 8 || n != before {
		t.Errorf("%d lots, want 8", n)
	}
	var moves int
	if err := st.DB.QueryRow(`SELECT count(*) FROM freight_move WHERE from_state <> to_state`).Scan(&moves); err != nil {
		t.Fatal(err)
	}
	if want := 6*9 + 2*7; moves != want {
		t.Errorf("%d receipts, want %d", moves, want)
	}
}
