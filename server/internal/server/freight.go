package server

import (
	"context"
	"errors"
	"fmt"
	"log"
	"maps"
	"slices"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"space-adventure/server/internal/freight"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/store"
)

// The freight between the worlds on this host (docs/INTERPLANETARY.md): once a
// second it reads the lots of the factions it works for, does what is due and
// tells their members. Off without SA_FREIGHT. It only reads the war.

const freightEvery = time.Second

type freightState struct {
	rules  *freight.Rules
	ways   []*freight.Way
	places []string // those this host writes for
	demo   bool

	ships []*cargoShip // cargo.go; under s.mu

	roads atomic.Pointer[map[string]freightRoad] // by depot, as the war has it
	told  map[string]*freightSent                // by faction; under s.mu

	stop context.CancelFunc
	wg   sync.WaitGroup
}

type freightRoad struct {
	trip int64 // ms
	held string
}

type freightSent struct {
	lots map[string]freightLot
	runs []freight.Run
}

// freightLot is a lot as its faction is told of it.
type freightLot struct {
	ID     string `json:"id"`
	Class  string `json:"class"`
	Qty    int64  `json:"qty"`
	Serial string `json:"serial,omitempty"`
	State  string `json:"state"`
	Depot  string `json:"depot"`
	Slot   string `json:"slot"`
	Since  int64  `json:"since"`
	Due    int64  `json:"due,omitempty"`
	Held   string `json:"held"`
}

type freightFrame struct {
	Full bool          `json:"full,omitempty"`
	Lots []freightLot  `json:"lots,omitempty"`
	Gone []string      `json:"gone,omitempty"`
	Runs []freight.Run `json:"runs"`
}

// SetFreight turns the freight on: "1", or "demo" with a demonstration of each
// home world this host has. Call before serving, after SetTimeScale.
func (s *Server) SetFreight(mode string) error {
	switch {
	case mode != "1" && mode != "demo":
		return fmt.Errorf("%q is neither 1 nor demo", mode)
	case s.store == nil:
		return errors.New("it needs a database")
	case s.reg.Freight == nil:
		return errors.New("the data has no freight.json")
	}
	rules := *s.reg.Freight
	if len(s.reg.System) > 0 { // a place that got another name must not end the freight in silence
		for _, w := range rules.Ways {
			for _, id := range []string{w.Home, rules.Frontier} {
				if s.reg.PlaceByID(id) == nil {
					return fmt.Errorf("freight.json: %s goes by %q, which is no place", w.Faction, id)
				}
			}
		}
	}
	rules.Scale = s.reg.TimeScale
	f := &freightState{rules: &rules, demo: mode == "demo", told: map[string]*freightSent{}}
	here := s.Place()
	for i := range rules.Ways {
		w := &rules.Ways[i]
		if here != rules.Frontier && here != w.Home {
			continue
		}
		f.ways = append(f.ways, w)
		f.told[w.Faction] = &freightSent{lots: map[string]freightLot{}, runs: []freight.Run{}}
		if here == w.Home || s.mesh == nil { // the Frontier without the mesh does all of it
			f.places = append(f.places, w.Home)
		}
	}
	if here == rules.Frontier {
		f.places = append(f.places, here)
	}
	if len(f.ways) == 0 {
		return nil
	}
	f.ships = s.newCargo(f)
	s.lots = f
	log.Printf("freight: on (SA_FREIGHT=%s — not for production), for %s", mode, strings.Join(f.places, ", "))
	return nil
}

// look keeps what the trucks need to know of the war. Under s.mu.
func (f *freightState) look(w *warState) {
	if f == nil || w == nil {
		return
	}
	roads := map[string]freightRoad{}
	for _, way := range f.ways {
		home := w.Find(way.Capital)
		for _, id := range way.Depots {
			p := w.Find(id)
			r := freightRoad{held: freight.Route}
			if home >= 0 && p >= 0 {
				if w.Places[p].Owner != way.Faction {
					r.held = freight.Enemy
				} else if far := w.Far(home, p, way.Faction); far >= 0 {
					r = freightRoad{trip: f.rules.Ms(far / w.Rules.Truck.Speed)}
				}
			}
			roads[id] = r
		}
	}
	f.roads.Store(&roads)
}

// road is the trucks' question.
func (f *freightState) road(depot string) (int64, string) {
	roads := f.roads.Load()
	if roads == nil {
		return 0, freight.Route // the first second
	}
	r := (*roads)[depot]
	return r.trip, r.held
}

func (f *freightState) begin(s *Server) {
	if f == nil {
		return
	}
	ctx, stop := context.WithCancel(context.Background())
	f.stop = stop
	f.wg.Go(func() {
		t := time.NewTicker(freightEvery)
		defer t.Stop()
		var said string
		for {
			select {
			case <-ctx.Done():
				return
			case <-t.C:
			}
			if !s.mesh.live() {
				continue
			}
			err := s.stepFreight(ctx)
			if err != nil && ctx.Err() == nil && err.Error() != said { // once, not each second
				log.Printf("freight: %v", err)
			}
			if said = ""; err != nil {
				said = err.Error()
			}
		}
	})
}

func (f *freightState) end() {
	if f != nil && f.stop != nil {
		f.stop()
		f.wg.Wait()
	}
}

// stepFreight reads, does what is due, and tells.
func (s *Server) stepFreight(ctx context.Context) error {
	f := s.lots
	ctx, done := context.WithTimeout(ctx, 10*time.Second)
	defer done()
	for _, w := range f.ways {
		if f.demo && slices.Contains(f.places, w.Home) {
			lots, err := f.rules.Demonstration(w, time.Now().UnixMilli())
			if err != nil {
				return err
			}
			rows := make([]store.FreightRow, len(lots))
			for i := range lots {
				rows[i].Make = &lots[i]
			}
			if err := s.putFreight(ctx, w.Home, rows); err != nil {
				return err
			}
		}
		lots, left, err := s.readFreight(ctx, w.Faction)
		if err != nil {
			return err
		}
		wrote := false
		for _, place := range f.places {
			if place != w.Home && place != f.rules.Frontier {
				continue
			}
			for _, rows := range f.rules.Step(w, place, lots, left, time.Now().UnixMilli(), f.road) {
				// Stale: another host or an earlier try was there. The next look sees it.
				if err := s.putFreight(ctx, place, rows); err != nil && !errors.Is(err, store.ErrLotStale) {
					return err
				}
				wrote = true
			}
		}
		if wrote {
			if lots, left, err = s.readFreight(ctx, w.Faction); err != nil {
				return err
			}
		}
		s.tellFreight(w.Faction, lots, f.rules.Runs(lots, left, time.Now().UnixMilli()))
	}
	f.demo = false // they are made
	return nil
}

func (s *Server) readFreight(ctx context.Context, faction string) ([]store.FreightLot, map[string]int64, error) {
	left, err := store.LotsLeft(ctx, s.store.DB, faction) // first: a lot that lands in between is no lost trip
	if err != nil {
		return nil, nil, err
	}
	lots, err := store.ReadLots(ctx, s.store.DB, `faction = $1 AND state <> $2`, faction, store.LotSplit)
	return lots, left, err
}

func (s *Server) putFreight(ctx context.Context, place string, rows []store.FreightRow) (err error) {
	if s.mesh != nil {
		_, err = s.mesh.host.PutFreight(ctx, s.mesh.place, rows)
	} else {
		_, err = s.store.PutFreight(ctx, place, rows)
	}
	return err
}

// tellFreight sends the members of a faction what changed since the last time.
func (s *Server) tellFreight(faction string, lots []store.FreightLot, runs []freight.Run) {
	s.mu.Lock()
	defer s.mu.Unlock()
	was, now := s.lots.told[faction], map[string]freightLot{}
	var fr freightFrame
	for _, l := range lots {
		row := freightLot{ID: l.ID, Class: l.Class, Qty: l.Qty, Serial: l.Serial, State: l.State, Depot: l.Depot,
			Slot: l.Slot, Since: l.SinceMs, Due: l.DueMs, Held: l.Held}
		if now[l.ID] = row; was.lots[l.ID] != row {
			fr.Lots = append(fr.Lots, row)
		}
	}
	for id := range was.lots {
		if _, ok := now[id]; !ok {
			fr.Gone = append(fr.Gone, id)
		}
	}
	slices.Sort(fr.Gone)
	if fr.Lots == nil && fr.Gone == nil && slices.Equal(runs, was.runs) {
		return
	}
	fr.Runs = runs
	was.lots, was.runs = now, runs
	frame := protocol.EncodeFreight(encodeJSON(fr))
	for _, c := range s.clients {
		if l := c.link.Load(); l != nil && l.freight && s.factionOf(c) == faction {
			c.send(msg{data: frame})
		}
	}
}

// freightFrames is what somebody who comes, or changes sides, is told: all of
// the own faction's, and nothing for who has none. Under s.mu.
func (s *Server) freightFrames(c *client, l *link) [][]byte {
	if s.lots == nil || l == nil || !l.freight {
		return nil
	}
	fr := freightFrame{Full: true, Runs: []freight.Run{}}
	if told := s.lots.told[s.factionOf(c)]; told != nil {
		for _, id := range slices.Sorted(maps.Keys(told.lots)) {
			fr.Lots = append(fr.Lots, told.lots[id])
		}
		fr.Runs = told.runs
	}
	return [][]byte{protocol.EncodeFreight(encodeJSON(fr))}
}
