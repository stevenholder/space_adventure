package server

import (
	"context"
	"errors"
	"fmt"
	"log"
	"math"
	"slices"
	"strings"
	"time"

	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

type marketRequest struct {
	Bids                                                   bool
	Quality                                                int
	NPC                                                    uint32
	Action, ID, Item, Vehicle, Search, Sort, Kind, Product string
	Price, UID                                             int64
	Grade, Qty, Page                                       int
	Mine, Affordable                                       bool
}

type marketRow struct {
	Bid    bool        `json:"bid"`
	ID     string      `json:"id"`
	Seller string      `json:"seller"`
	Price  int64       `json:"price"`
	Stack  store.Stack `json:"stack"`
	Mine   bool        `json:"mine"`
	Sold   bool        `json:"sold"`
	Port   string      `json:"port,omitempty"`
}

func (s *Server) marketCmd(c *client, req protocol.Cmd) protocol.CmdResult {
	var b marketRequest
	if !decodeStrict(req.Data, &b) || b.Page < 0 || b.Page > 1000000 || len(b.Search) > 200 || len(b.Kind) > 48 || len(b.Product) > 128 {
		return replyTo(req, protocol.StatusMalformed, nil)
	}
	npc, target, ok := s.findNPC(b.NPC)
	pos, look, eye, _ := s.poseOf(c)
	if !ok || npc.Kind != "shop" || !inRange(cmdWorld{Pos: pos, Look: look, Eye: eye, Up: terrain.Normalize(pos)}, npc, target) {
		return refuseTo(req, "out_of_range")
	}
	if c.sessionOnly() || c.ident.st == nil || c.char == "" {
		return refuseTo(req, "account_required")
	}
	place := s.Place()
	if s.mesh != nil && s.mesh.place.Instance != 0 {
		place = fmt.Sprintf("%s/%d", place, s.mesh.place.Instance)
	}
	ctx, cancel := context.WithTimeout(context.Background(), storeTimeout)
	defer cancel()
	q := store.MarketQuery{Actor: c.char, Place: place, Budget: -1}
	if b.Action == "history" {
		sales, err := c.ident.st.History(ctx, place, b.Product)
		if err != nil {
			return marketFailure(req, err)
		}
		return replyTo(req, protocol.StatusOK, encodeJSON(map[string]any{"sales": sales}))
	}
	if b.Action == "browse" {
		q.Bids = b.Bids
		q.Product = b.Product
		q.Search, q.Kind, q.Sort, q.Mine, q.Page = strings.TrimSpace(b.Search), b.Kind, b.Sort, b.Mine, b.Page
		if b.Affordable {
			q.Budget = c.ident.Snapshot().Credits
		}
		lots, err := c.ident.st.Lots(ctx, q)
		if err != nil {
			return marketFailure(req, err)
		}
		rows := []marketRow{}
		for _, l := range lots[:min(len(lots), store.MarketPage)] {
			row := marketRow{Bid: l.Bid == 1, ID: l.ID, Seller: l.Asset.SellerName, Price: l.Price, Stack: l.Asset.Stack, Mine: l.Seller == c.char, Sold: l.Sold != 0}
			if v := l.Asset.Vehicle; v != nil {
				row.Port = v.Port
			}
			rows = append(rows, row)
		}
		fleet := []marketRow{}
		s.mu.Lock()
		for _, v := range s.vehicles {
			if s.saleVehicle(c, v) {
				fleet = append(fleet, marketRow{ID: v.ID, Port: v.Port, Stack: store.Stack{Item: v.Def, Qty: 1, Dur: v.Health, DurMax: v.def(s.reg).Health}})
			}
		}
		s.mu.Unlock()
		stats, err := c.ident.st.Demand(ctx, place, time.Now())
		if err != nil {
			return marketFailure(req, err)
		}
		return replyTo(req, protocol.StatusOK, encodeJSON(map[string]any{"stats": stats, "lots": rows, "more": len(lots) > store.MarketPage, "fleet": fleet}))
	}
	change := store.MarketChange{Action: b.Action, Actor: c.char}
	switch b.Action {
	case "list", "order":
		if b.Grade < 0 || b.Grade > 5 {
			return refuseTo(req, "bad_grade")
		}
		if b.Price < 1 || b.Price > 1000000000 || b.Qty < 1 || b.Qty > 1000000 || b.Price*int64(b.Qty) > math.MaxInt32 {
			return refuseTo(req, "bad_price")
		}
		change.Lot = store.Lot{ID: store.NewCharacterID(), Place: place, Seller: c.char, Price: b.Price}
	case "buy", "claim", "cancel", "fill", "refund", "collect":
		if len(b.ID) != 32 {
			return refuseTo(req, "lot_unavailable")
		}
		q.ID = b.ID
		lots, err := c.ident.st.Lots(ctx, q)
		if err != nil {
			return marketFailure(req, err)
		}
		if len(lots) != 1 {
			return refuseTo(req, "lot_unavailable")
		}
		l := lots[0]
		taking := b.Action == "buy" || b.Action == "fill"
		bid := b.Action == "fill" || b.Action == "refund" || b.Action == "collect"
		closed := b.Action == "claim" || b.Action == "collect"
		if taking == (l.Seller == c.char) || bid != (l.Bid == 1) || closed != (l.Sold == 1) || b.Price != l.Price {
			return refuseTo(req, "lot_unavailable")
		}
		change.Lot = l
	default:
		return replyTo(req, protocol.StatusMalformed, nil)
	}
	var result protocol.CmdResult
	c.ident.Mutate(func(p *store.Player) {
		reason := s.settleLot(c, p, b, &change)
		if reason != "" {
			result = refuseTo(req, reason)
			return
		}
		result = replyTo(req, protocol.StatusOK, encodeJSON(map[string]any{"credits": p.Credits, "inventory": p.Inventory}))
	})
	return result
}

func marketFailure(req protocol.Cmd, err error) protocol.CmdResult {
	log.Printf("market read: %v", err)
	return refuseTo(req, "market_busy")
}

// Only a stowed, empty vehicle which is not waiting for a lift may leave.
func (s *Server) saleVehicle(c *client, v *vehicle) bool {
	if v == nil || v.Owner != c.char || v.State != store.VehicleTowed || !v.stored || v.gone || v.handed || v.Loan || v.public || v.temp || v.busy() || len(v.Stacks) != 0 || v.def(s.reg) == nil {
		return false
	}
	for _, p := range s.ports {
		for _, o := range p.line {
			if o.v == v {
				return false
			}
		}
	}
	return true
}

func (s *Server) takeLot(p *store.Player, b marketRequest, l *store.Lot) string {
	it, ok := s.reg.Items[b.Item]
	if !ok || b.Item == sim.StandardUndersuit || b.Item == "bag.body" || strings.HasPrefix(b.Item, "freight.") {
		return "not_tradeable"
	}
	for _, w := range p.Equipped {
		if w.Item == b.Item && w.UID == b.UID {
			return "equipped"
		}
	}
	for i, st := range p.Inventory {
		if st.Item != b.Item || st.UID != b.UID || max(1, st.Grade) != max(1, b.Grade) || st.Qty < b.Qty {
			continue
		}
		if st.Instance() && b.Qty != 1 {
			return "bad_qty"
		}
		p.Inventory[i].Qty -= b.Qty
		if p.Inventory[i].Qty == 0 {
			p.Inventory = slices.Delete(p.Inventory, i, i+1)
		}
		st.Qty = b.Qty
		l.Asset.Stack = st
		l.Kind = it.Kind
		l.Label = it.Name + " " + it.Kind + " " + it.ID + " " + st.Maker
		if skin := it.SkinOf(st.Skin); skin != nil {
			l.Label += " " + skin.Name
		}
		for _, m := range st.Fitted() {
			l.Label += " " + s.reg.Items[m.Item].Name
		}
		if st.Instance() {
			l.Rating = st.Quality
		} else if it.Graded() {
			l.Rating = sim.GradeOf(st) * 20
		}
		return ""
	}
	return "not_owned"
}

// Buy orders specify one stack, one instance or one stored vehicle.
// Condition is measured against original durability, not a repaired cap.
func (s *Server) prepareOrder(p *store.Player, b marketRequest, l *store.Lot) string {
	st := store.Stack{Item: b.Item, Qty: b.Qty}
	var name string
	if v := s.reg.Vehicles[b.Item]; v != nil {
		if v.Crew != 0 || b.Qty != 1 {
			return "bad_qty"
		}
		st.DurMax = v.Health
		l.Kind, name = "vehicle", v.Name
	} else {
		it, ok := s.reg.Items[b.Item]
		if !ok || it.ID == sim.StandardUndersuit || it.ID == "bag.body" || strings.HasPrefix(it.ID, "freight.") {
			return "not_tradeable"
		}
		if b.Qty > it.StackMax || it.Unique && b.Qty != 1 {
			return "bad_qty"
		}
		l.Kind, name = it.Kind, it.Name
		if it.Unique {
			if b.Quality < 0 || b.Quality > 100 {
				return "wrong_goods"
			}
			st.Quality = b.Quality
			l.Rating = b.Quality
			st.DurMax = sim.ScaleByQuality(it.MaxDur(), max(1, b.Quality))
		} else if it.Graded() {
			st.Grade = max(1, b.Grade)
			l.Rating = st.Grade * 20
		}
	}
	st.Dur = (st.DurMax*9 + 9) / 10
	total := b.Price * int64(b.Qty)
	if p.Credits < total {
		return "not_enough_credits"
	}
	p.Credits -= total
	l.Bid = 1
	l.Asset = store.MarketAsset{Stack: st, SellerName: p.Name}
	l.Label = strings.ToLower(name + " " + l.Kind + " " + b.Item + " " + p.Name)
	return ""
}

// Under the identity lock. Only publish the proposed bag and fleet after
// the conditional lot write, wallet and vehicle changes commit together.
func (s *Server) settleLot(c *client, live *store.Player, b marketRequest, m *store.MarketChange) string {
	id := c.ident
	s.structWriteMu.Lock()
	defer s.structWriteMu.Unlock()
	if s.mesh != nil {
		if id.mesh == nil || id.mesh.away.Load() || id.mesh.lost.Load() || s.meshWrite(id.copyLocked(), nil, nil) != nil {
			return "market_busy"
		}
	}
	row := id.copyLocked()
	p, done := row.begin()
	defer done()
	if p == nil || p.CharacterID != m.Actor {
		return "market_busy"
	}
	l := &m.Lot
	var outgoing *vehicle
	var makeRows, drop []store.Vehicle
	total := l.Price * int64(l.Asset.Stack.Qty)
	switch b.Action {
	case "order":
		if reason := s.prepareOrder(p, b, l); reason != "" {
			return reason
		}
	case "list", "fill":
		wanted := l.Asset.Stack
		if b.Action == "fill" {
			if b.Item != wanted.Item || b.Qty != wanted.Qty {
				return "wrong_goods"
			}
			if p.Credits > math.MaxInt32-total {
				return "credit_limit"
			}
		}
		l.Asset.SellerName = p.Name
		if b.Vehicle == "" {
			if reason := s.takeLot(p, b, l); reason != "" {
				return reason
			}
		} else {
			s.mu.Lock()
			v := s.vehicles[b.Vehicle]
			if !s.saleVehicle(c, v) || b.Qty != 1 {
				s.mu.Unlock()
				return "vehicle_unavailable"
			}
			outgoing = v
			v.handed = true
			copy := v.Vehicle
			copy.Rev++
			def := v.def(s.reg)
			s.mu.Unlock()
			defer func() { s.mu.Lock(); v.handed = false; s.mu.Unlock() }()
			drop = []store.Vehicle{copy}
			l.Asset.Vehicle = &copy
			l.Asset.Stack = store.Stack{Item: copy.Def, Qty: 1, Dur: copy.Health, DurMax: def.Health}
			l.Kind = "vehicle"
			l.Label = def.Name + " " + copy.Def + " " + copy.Port
			l.Rating = 100 * copy.Health / def.Health
		}
		l.Label = strings.ToLower(l.Label + " " + p.Name)
		if b.Action == "fill" {
			st := l.Asset.Stack
			if st.Item != wanted.Item || st.Qty != wanted.Qty || st.Quality < wanted.Quality || sim.GradeOf(st) < sim.GradeOf(wanted) || st.Dur < wanted.Dur {
				return "wrong_goods"
			}
			p.Credits += total
		}
	case "refund", "claim":
		if b.Action == "refund" {
			m.Action = "cancel"
		}
		if p.Credits > math.MaxInt32-total {
			return "credit_limit"
		}
		p.Credits += total
	case "buy", "cancel", "collect":
		if b.Action == "collect" {
			m.Action = "claim"
		}
		if b.Action == "buy" {
			if p.Credits < total {
				return "not_enough_credits"
			}
			p.Credits -= total
		}
		if v := l.Asset.Vehicle; v != nil {
			s.mu.Lock()
			full := s.ownsMany(c)
			s.mu.Unlock()
			if full {
				return reasonTooMany
			}
			v.Owner, v.OwnerName, v.Locked, v.AutoLock = c.char, p.Name, true, true
			v.Rev++
			v.UsedMs = time.Now().UnixMilli()
			makeRows = []store.Vehicle{*v}
		} else if err := sim.AddStack(p, l.Asset.Stack, s.reg); err != nil {
			return err.Error()
		}
	}
	ctx, cancel := context.WithTimeout(context.Background(), storeTimeout)
	defer cancel()
	var err error
	if s.mesh != nil {
		part := mesh.CharacterSave{Character: id.mesh.char, Row: p, Collect: row.collect, Safe: s.safePlace(c)}
		err = s.mesh.host.Save(ctx, mesh.Save{Place: s.mesh.place, Characters: []mesh.CharacterSave{part}, Market: m, Drop: drop, Make: makeRows})
	} else {
		err = id.st.Save(ctx, store.Move{Bag: p, Market: m, Drop: drop, Make: makeRows})
	}
	if errors.Is(err, store.ErrLotGone) {
		return "lot_unavailable"
	}
	if err != nil {
		log.Printf("market settlement: %v", err)
		return "market_busy"
	}
	row.wrote()
	*live = *p
	if outgoing != nil || len(makeRows) > 0 {
		s.mu.Lock()
		if outgoing != nil {
			delete(s.vehicles, outgoing.ID)
		} else {
			v := makeRows[0]
			s.addVehicle(&vehicle{Vehicle: v, stored: true})
		}
		s.tellOwner(c.char)
		s.mu.Unlock()
	}
	return ""
}
