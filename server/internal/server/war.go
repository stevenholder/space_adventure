package server

import (
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"maps"
	"math"
	"slices"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/frontier"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/war"
)

// The supply war of a place that has one (docs/FRONTIER-WAR.md). The model is
// internal/war; here is what players see and do of it, and how it is saved.
type warState struct {
	*war.War
	marks map[string][]defs.Mark // of each place, in the world
	roads []road                 // of each link
	turns map[[3]int]turn        // from one road to another in a place (turns.go)
	told  map[string]warPlace    // as everybody was last told
	dirty bool                   // changed since it was saved
	saved time.Time

	convoys map[int64]*convoy // by job: what somebody is near to (convoy.go)
	posts   [][]*post         // of each place: its garrison (capture.go)
	begun   uint32            // the tick the garrisons were last looked at
	here    map[string]map[string]int
	hereNew map[string]bool
	pay     []*client                 // for a place they took
	trucks  map[string]map[int64]bool // that each faction was last told of
}

const (
	warEvery     = 20 // ticks between two steps, and two messages
	warSave      = 5 * time.Second
	counterReach = 5.0
	freightItem  = "freight." // + supply or raw
	storeMarkup  = 1.2
	kindStore    = "store" // an NPC's kind
	haulCases    = 10      // sold: a point of standing
)

// warKey is the row the war is kept in: one of the place's buildings, so that it
// is written with the bags it traded with, and only by the host that has the place.
func (s *Server) warKey() string { return "war:" + s.reg.Planet.ID }

// warRow is what is saved. Places by id: the plan may get more of them.
type warRow struct {
	SavedMs int64                     `json:"saved_ms"`
	Now     float64                   `json:"now"`
	Next    [3]float64                `json:"next"` // trucks, home, attack
	Border  int                       `json:"border"`
	NextJob int64                     `json:"next_job"`
	Sums    war.Sums                  `json:"sums"`
	Places  map[string]warPlaceRow    `json:"places"`
	Jobs    []warJobRow               `json:"jobs"`
	Stores  map[string]map[string]int `json:"stores"`
	Left    map[string]int            `json:"left"`
}

type warPlaceRow struct {
	Owner string     `json:"owner"`
	By    string     `json:"by"`
	Bar   float64    `json:"bar"`
	Stock [2]float64 `json:"stock"`
	Taken float64    `json:"taken"`
}

type warJobRow struct {
	ID      int64    `json:"id"`
	Squad   bool     `json:"squad,omitempty"`
	Faction string   `json:"faction"`
	Good    string   `json:"good"`
	Cases   int      `json:"cases"`
	Way     []string `json:"way"`
	Leg     int      `json:"leg"`
	At      float64  `json:"at"`
	Wait    float64  `json:"wait"`
}

// newWar is the war of this place, nil where there is none.
func newWar(reg *defs.Registry, marks map[string][]defs.Mark) (*warState, error) {
	if reg.War == nil {
		return nil, nil
	}
	roads, streets, err := layRoads(reg)
	if err != nil {
		return nil, err
	}
	links := slices.Clone(reg.War.Links)
	for i := range links {
		links[i].Length = roads[i].length()
	}
	w, err := war.New(reg.War.Rules, reg.War.Sites, links, time.Now().UnixNano())
	if err != nil {
		return nil, err
	}
	for _, row := range reg.War.Rules.Store {
		if it, ok := reg.Items[row.Item]; !ok || row.Price == 0 && it.Value == 0 {
			return nil, errors.New("war: the store sells an unknown item, or one without a price: " + row.Item)
		}
	}
	turns := turnsOf(reg.War.Sites, links, roads, streets)
	w.Turn = func(place, from, to int) (cut, through, joins float64) {
		if t, ok := turns[[3]int{place, from, to}]; ok {
			return t.cutIn, t.length(), t.cutOut
		}
		return 0, 0, 0
	}
	return &warState{War: w, marks: marks, roads: roads, turns: turns, told: map[string]warPlace{}, saved: time.Now(),
		convoys: map[int64]*convoy{}, posts: make([][]*post, len(w.Places)), here: map[string]map[string]int{}, hereNew: map[string]bool{}, trucks: map[string]map[int64]bool{}}, nil
}

// road is a way as it lies, from the first place of its link to the second.
type road struct {
	at   []sim.Vec
	past []float64 // m from the start
	wide float64
}

func (r road) length() float64 { return r.past[len(r.past)-1] }

// layRoads finds the way of every link in the world file, and the streets of the places.
func layRoads(reg *defs.Registry) ([]road, map[string][]road, error) {
	w := reg.War
	world, err := reg.Made()
	if err != nil {
		return nil, nil, err
	}
	out, err := world.Outline()
	if err != nil {
		return nil, nil, err
	}
	roads := make([]road, len(w.Ways))
	for _, way := range out.Ways {
		i := slices.Index(w.Ways, way.ID)
		if i < 0 {
			continue
		}
		r := road{wide: way.Width}
		for k, p := range way.Points() {
			at := sim.Vec(p.Dir.Scale(frontier.Radius + p.H))
			past := 0.
			if k > 0 {
				past = r.past[k-1] + at.Sub(r.at[k-1]).Len()
			}
			r.at, r.past = append(r.at, at), append(r.past, past)
		}
		roads[i] = r
	}
	for i, r := range roads {
		if len(r.at) < 2 {
			return nil, nil, fmt.Errorf("war: no road %s in the world file", w.Ways[i])
		}
	}
	return roads, streetsOf(out), nil
}

// mark is where in place p the mark id is; without one, where the first of or is.
func (w *warState) mark(p int, id string, or ...string) (defs.Mark, bool) {
	for _, want := range append([]string{id}, or...) {
		for _, m := range w.marks[w.Places[p].ID] {
			if m.ID == want {
				return m, true
			}
		}
	}
	return defs.Mark{}, false
}

// counter is where p trades. A place without a site does it in its middle.
func (w *warState) counter(p int) (defs.Mark, bool) {
	m, ok := w.mark(p, "counter", "capture")
	if !ok {
		m.Pos = [3]float64(w.middle(p))
	}
	return m, ok
}

// ---- saving ----------------------------------------------------------------

// warRowLocked is the war as a row. Under s.mu.
func (s *Server) warRowLocked() store.Structure {
	w := s.war
	row := warRow{SavedMs: nowMs(), Now: w.Now, Next: [3]float64{w.NextTrucks, w.NextHome, w.NextAttack}, Border: w.Border, NextJob: w.NextJob,
		Sums: w.Sums, Places: map[string]warPlaceRow{}, Stores: w.Stores, Left: w.Left}
	for _, p := range w.Places {
		row.Places[p.ID] = warPlaceRow{p.Owner, p.By, p.Bar, p.Stock, p.Taken}
	}
	for _, j := range w.Jobs {
		r := warJobRow{ID: j.ID, Squad: j.Squad, Faction: j.Faction, Good: j.Good.String(), Cases: j.Cases, Leg: j.Leg, At: j.At, Wait: j.Wait}
		for _, p := range j.Way {
			r.Way = append(r.Way, w.Places[p].ID)
		}
		row.Jobs = append(row.Jobs, r)
	}
	w.dirty, w.saved = false, time.Now()
	return store.Structure{ID: s.warKey(), Item: "war", Planet: s.reg.Planet.ID, Stacks: []store.Stack{}, Machine: string(encodeJSON(row))}
}

// loadWarLocked goes on from a saved war. What the plan does not have any more is
// left out, and what is new in it starts as on the first day. Under s.mu.
func (s *Server) loadWarLocked(r store.Structure) error {
	if s.war == nil || r.ID != s.warKey() {
		log.Printf("war: %s is not of this place", r.ID)
		return nil
	}
	var row warRow
	if err := json.Unmarshal([]byte(r.Machine), &row); err != nil {
		return err
	}
	w := s.war
	w.Now, w.NextTrucks, w.NextHome, w.NextAttack = row.Now, row.Next[0], row.Next[1], row.Next[2]
	w.Border, w.NextJob, w.Sums = row.Border, max(row.NextJob, 1), row.Sums
	for id, p := range row.Places {
		if i := w.Find(id); i >= 0 {
			w.Set(i, p.Owner, p.By, p.Bar, p.Stock, p.Taken)
		}
	}
	for f, items := range row.Stores {
		if w.Stores[f] != nil {
			for item, n := range items {
				w.Stores[f][item] = n
			}
			w.Left[f] = row.Left[f]
		}
	}
	for _, j := range row.Jobs {
		job := &war.Job{ID: j.ID, Squad: j.Squad, Faction: j.Faction, Cases: j.Cases, Leg: j.Leg, At: j.At, Wait: j.Wait}
		job.Good, _ = war.GoodOf(j.Good)
		for _, id := range j.Way {
			job.Way = append(job.Way, w.Find(id))
		}
		w.Resume(job)
	}
	w.News = nil
	w.CatchUp(time.Since(time.UnixMilli(row.SavedMs)).Seconds())
	log.Printf("war: goes on after %.0f h, %d on the road", w.Now/3600, len(w.Jobs))
	return nil
}

// ---- each second -----------------------------------------------------------

// warPlace is a place as players are told of it.
type warPlace struct {
	Owner  string  `json:"owner"`
	Bar    float64 `json:"bar"`
	By     string  `json:"by"`
	Supply int     `json:"supply"`
	Raw    int     `json:"raw"`
	State  string  `json:"state"`
	Cut    bool    `json:"cut"`
}

// warPlaceSent is a place on the wire.
type warPlaceSent struct {
	warPlace
	Marks map[string][3]float64 `json:"marks,omitempty"` // only when somebody comes
	Here  *map[string]int       `json:"here,omitempty"`  // who is at the capture point
}

type warTruck struct {
	ID     int64    `json:"id"`
	From   string   `json:"from"`
	To     string   `json:"to"`
	Way    []string `json:"way"`
	At     float64  `json:"at"`
	Good   string   `json:"good"`
	Cases  int      `json:"cases"`
	Entity uint32   `json:"entity"`
	State  string   `json:"state"`

	Faction string `json:"faction"`
}

type warNews struct {
	Kind  string `json:"kind"`
	Place string `json:"place"`
	By    string `json:"by"`
	From  string `json:"from,omitempty"`
}

type warFrame struct {
	Full   bool                    `json:"full,omitempty"`
	Rules  map[string]any          `json:"rules,omitempty"` // with Full
	Places map[string]warPlaceSent `json:"places,omitempty"`
	Trucks []warTruck              `json:"trucks,omitempty"`
	Gone   []int64                 `json:"gone,omitempty"`
	News   []warNews               `json:"news,omitempty"`
}

func (w *warState) placeNow(i int) warPlace {
	p := &w.Places[i]
	return warPlace{Owner: p.Owner, Bar: math.Round(p.Bar), By: p.By, Supply: int(p.Stock[war.Supply]), Raw: int(p.Stock[war.Raw]), State: w.State(i), Cut: w.Cut(i)}
}

func (w *warState) truckNow(j *war.Job) warTruck {
	t := warTruck{ID: j.ID, From: w.Places[j.Way[0]].ID, To: w.Places[j.To()].ID, Good: j.Good.String(), Cases: j.Cases, State: "driving", Faction: j.Faction}
	for i, p := range j.Way {
		t.Way = append(t.Way, w.Places[p].ID)
		if i < j.Leg {
			t.At += w.Links[w.Between(j.Way[i], j.Way[i+1])].Length
		}
	}
	on := j.At
	if road := w.Road(j); road >= 0 {
		on = min(on, w.Links[road].Length) // the client knows the roads and not the turns
	}
	t.At = math.Round((t.At+on)*10) / 10
	if j.Wait > 0 {
		t.State = "stopped"
	}
	if c := w.convoys[j.ID]; c != nil && len(c.cars) > 0 {
		t.Entity = c.cars[0].ent.ID
		switch {
		case c.doing == fights || c.doing == boards:
			t.State = "fighting"
		case c.speed == 0:
			t.State = "stopped"
		}
	}
	return t
}

// stepWar lets the war go on and tells who listens. Under s.mu, once a tick.
func (s *Server) stepWar(tick uint32) (save bool) {
	w := s.war
	if w == nil || tick%warEvery != 0 {
		return false
	}
	w.Step(warEvery * sim.DT)
	w.dirty = true
	s.stepGarrisons(tick)

	changed := warFrame{Places: map[string]warPlaceSent{}}
	for i := range w.Places {
		id := w.Places[i].ID
		if now := w.placeNow(i); now != w.told[id] || w.hereNew[id] {
			w.told[id] = now
			sent := warPlaceSent{warPlace: now}
			if w.hereNew[id] {
				sent.Here = w.hereNow(id)
				delete(w.hereNew, id)
			}
			changed.Places[id] = sent
		}
	}
	for _, n := range w.News {
		if n.Kind != "delivered" || n.Job == 0 {
			changed.News = append(changed.News, warNews{n.Kind, w.Places[n.Place].ID, n.By, n.From})
			continue
		}
		changed.News = append(changed.News, warNews{n.Kind, w.Places[n.Place].ID, n.By, ""})
	}
	w.News = w.News[:0]
	frames := map[string][]byte{}
	for _, c := range s.clients {
		l := c.link.Load()
		if l == nil || !l.war {
			continue
		}
		f := s.factionOf(c)
		if frames[f] == nil {
			fr := s.warFor(f, changed)
			now := map[int64]bool{}
			for _, t := range fr.Trucks {
				now[t.ID] = true
			}
			for id := range w.trucks[f] {
				if !now[id] {
					fr.Gone = append(fr.Gone, id)
				}
			}
			slices.Sort(fr.Gone)
			w.trucks[f] = now
			frames[f] = protocol.EncodeWar(encodeJSON(fr))
		}
		c.send(msg{data: frames[f]})
	}
	return time.Since(w.saved) >= warSave
}

// hereNow is who stands at a place's capture point, by faction; "" are guests.
func (w *warState) hereNow(id string) *map[string]int {
	m := maps.Clone(w.here[id])
	if m == nil {
		m = map[string]int{}
	}
	delete(m, raiders)
	return &m
}

// warFor is fr with what only faction f is told: its trucks, and what
// happened to what is its own.
func (s *Server) warFor(f string, fr warFrame) warFrame {
	w := s.war
	news := fr.News
	fr.News = nil
	for _, n := range news {
		if n.Kind == "taken" || n.Kind == "attacked" || f != "" && n.By == f {
			fr.News = append(fr.News, n)
		}
	}
	fr.Trucks = nil
	for _, j := range w.Jobs {
		if c := w.convoys[j.ID]; !j.Squad && (f != "" && j.Faction == f || c != nil) {
			fr.Trucks = append(fr.Trucks, w.truckNow(j))
		}
	}
	return fr
}

// warFrames is what somebody who comes is told. Under s.mu.
func (s *Server) warFrames(c *client, l *link) [][]byte {
	if s.war == nil || l == nil || !l.war {
		return nil
	}
	all := warFrame{Full: true, Places: map[string]warPlaceSent{}}
	for i := range s.war.Places {
		id := s.war.Places[i].ID
		p := warPlaceSent{warPlace: s.war.placeNow(i)}
		p.Marks = map[string][3]float64{}
		for _, m := range []string{"counter", "recruit", "store"} {
			if at, ok := s.war.mark(i, m); ok {
				p.Marks[m] = at.Pos
			}
		}
		at, _ := s.war.capturePoint(i)
		p.Marks["capture"] = [3]float64(at)
		if at, ok := s.war.counter(i); !ok {
			p.Marks["counter"] = at.Pos
		}
		if s.war.here[id] != nil {
			p.Here = s.war.hereNow(id)
		}
		all.Places[id] = p
	}
	r := s.war.Rules
	all.Rules = map[string]any{"kinds": r.Kinds, "price": map[string]float64{"supply": r.Price.Supply, "raw": r.Price.Raw, "fee": r.Price.Fee},
		"supplied": r.Supplied, "truck": map[string]float64{"speed": r.Truck.Speed},
		"capture": map[string]float64{"radius": r.Capture.Radius, "seconds": r.Capture.Seconds}, "draw": r.Draw}
	return [][]byte{protocol.EncodeWar(encodeJSON(s.warFor(s.factionOf(c), all)))}
}

// ---- freight ---------------------------------------------------------------

type freightReq struct {
	Place   string `json:"place"`
	Good    string `json:"good"`
	Qty     int    `json:"qty"`
	Vehicle uint32 `json:"vehicle"` // its hold instead of the bag
}

type freightAnswer struct {
	Stock     int          `json:"stock"`
	Holds     int          `json:"holds"`
	Buy       int          `json:"buy"`  // what the next case costs
	Sell      int          `json:"sell"` // and brings
	Cases     int          `json:"cases"`
	Credits   int64        `json:"credits"`
	Inventory store.Stacks `json:"inventory"`
	Hold      store.Stacks `json:"hold,omitempty"`
}

func freightErr(reason string) error { return sim.RefusalError{Reason: reason} }

// freight buys (Qty > 0) or sells cases at a place's counter, or says what they cost.
// p is c's own row, held by the command; s.mu is NOT held.
func (s *Server) freight(c *client, p *store.Player, req freightReq) (*freightAnswer, error) {
	s.structWriteMu.Lock()
	defer s.structWriteMu.Unlock()
	s.mu.Lock()
	locked := true
	unlock := func() {
		if locked {
			locked = false
			s.mu.Unlock()
		}
	}
	defer unlock()
	w := s.war
	if w == nil {
		return nil, freightErr("no_war")
	}
	i := w.Find(req.Place)
	good, ok := war.GoodOf(req.Good)
	if i < 0 || !ok || w.Holds(i, good) == 0 {
		return nil, freightErr("not_here")
	}
	at, _ := w.counter(i)
	if c.seat != 0 || sim.Vec(at.Pos).Sub(c.entity.State.Pos).Len() > counterReach {
		return nil, freightErr("out_of_range")
	}
	switch owner := w.Places[i].Owner; {
	case owner == "":
		return nil, freightErr("not_yours")
	case s.factionOf(c) != "" && s.factionOf(c) != owner:
		return nil, freightErr("enemy")
	}
	item := freightItem + req.Good
	keys := []string{s.warKey()}
	box, reg := p, s.reg
	var v *vehicle
	if req.Vehicle != 0 {
		v = s.holdOf(s.world.Ents[req.Vehicle])
		if v == nil || sim.Vec(v.ent.Pos).Sub(sim.Vec(at.Pos)).Len() > 30 {
			return nil, freightErr("out_of_range")
		}
		if shut := s.shut(c.char, v); shut != "" {
			return nil, freightErr(shut)
		}
		box = &store.Player{Inventory: slices.Clone(v.Stacks)}
		if n := int((v.def(s.reg).Cargo - sim.StacksKg(s.reg, v.Stacks)) / s.reg.Items[item].Weight); req.Qty > n {
			req.Qty = n
			if n <= 0 {
				return nil, freightErr(reasonTooHeavy)
			}
		}
		keys = append(keys, v.ID)
	}
	n, credits := w.Trade(i, good, req.Qty, false)
	switch {
	case req.Qty > 0:
		if n == 0 {
			return nil, freightErr("no_stock")
		}
		if int64(credits) > p.Credits {
			return nil, freightErr("no_money")
		}
		if err := sim.AddStack(box, store.Stack{Item: item, Qty: n}, reg); err != nil {
			return nil, err
		}
	case req.Qty < 0:
		if n == 0 {
			return nil, freightErr("no_room")
		}
		if have := sim.CountItem(box, item); have < -n {
			if have == 0 {
				return nil, freightErr(sim.ReasonNotOwned)
			}
			n, credits = w.Trade(i, good, -have, false)
		}
		if _, err := sim.TakeStacks(box, item, -n); err != nil {
			return nil, err
		}
	}
	if n != 0 {
		w.Trade(i, good, n, true)
		if n < 0 {
			c.hauled -= n
			s.addStanding(c, w.Places[i].Owner, c.hauled/haulCases, whyHaul)
			c.hauled %= haulCases
		}
		p.Credits -= int64(credits)
		if v != nil {
			v.Stacks, v.UsedMs = box.Inventory, nowMs()
		}
	}
	price := w.Price(i, good)
	out := &freightAnswer{Stock: int(w.Places[i].Stock[good]), Holds: int(w.Holds(i, good)), Cases: n, Credits: p.Credits, Inventory: p.Inventory,
		Buy: int(math.Ceil(price * (1 + w.Rules.Price.Fee))), Sell: int(price)}
	if v != nil {
		out.Hold = slices.Clone(v.Stacks)
	}
	unlock()
	if n != 0 {
		s.writeMoveLocked(c.ident.copyLocked(), keys...) // both sides, or neither
	}
	return out, nil
}

// storeRow is a line of a faction's store.
type storeRow struct {
	Item  string `json:"item"`
	Qty   int    `json:"qty"`
	Price int64  `json:"price"`
	Rank  int    `json:"rank"`
}

// warStore lists what f's store has. Under s.mu.
func (s *Server) warStore(f string) (rows []storeRow) {
	for _, r := range s.war.Rules.Store {
		price := r.Price
		if price == 0 {
			price = int64(math.Ceil(float64(s.reg.Items[r.Item].Value) * storeMarkup))
		}
		rows = append(rows, storeRow{r.Item, s.war.Stores[f][r.Item], price, r.Rank})
	}
	return rows
}

type storeReq struct {
	NPC  uint32 `json:"npc"`
	Item string `json:"item"`
	Qty  int    `json:"qty"`
}

type storeAnswer struct {
	Rows      []storeRow   `json:"rows"`
	Credits   int64        `json:"credits"`
	Inventory store.Stacks `json:"inventory"`
}

// factionStore lists what the store of c's faction has, and sells Qty of Item out of it.
// p is c's own row, held by the command; s.mu is NOT held.
func (s *Server) factionStore(c *client, p *store.Player, req storeReq) (*storeAnswer, error) {
	s.structWriteMu.Lock()
	defer s.structWriteMu.Unlock()
	out, err := func() (*storeAnswer, error) {
		s.mu.Lock()
		defer s.mu.Unlock()
		if s.war == nil {
			return nil, freightErr("no_war")
		}
		e := s.world.Ents[req.NPC]
		if e == nil || s.reg.NPCs[e.Def].Kind != kindStore {
			return nil, freightErr("wrong_npc")
		}
		f := sideOf(e.Def)
		switch {
		case c.seat != 0 || vecDist(e.Pos, c.entity.State.Pos) > interactDist:
			return nil, freightErr("out_of_range")
		case s.factionOf(c) != f:
			return nil, freightErr("enemy")
		}
		if req.Item != "" {
			rows := s.warStore(f)
			i := slices.IndexFunc(rows, func(r storeRow) bool { return r.Item == req.Item })
			switch {
			case i < 0 || req.Qty < 1 || rows[i].Qty < req.Qty:
				return nil, freightErr("no_stock")
			case c.allies.With[f] < rows[i].Rank:
				return nil, freightErr("standing")
			case p.Credits < rows[i].Price*int64(req.Qty):
				return nil, freightErr("no_money")
			}
			if err := sim.AddItem(p, req.Item, req.Qty, s.reg); err != nil {
				return nil, err
			}
			p.Credits -= rows[i].Price * int64(req.Qty)
			s.war.Stores[f][req.Item] -= req.Qty
		}
		return &storeAnswer{s.warStore(f), p.Credits, p.Inventory}, nil
	}()
	if err == nil && req.Item != "" {
		s.writeMoveLocked(c.ident.copyLocked(), s.warKey()) // both sides, or neither
	}
	return out, err
}

// composeMark turns a zone's marks into the world's.
func warMarks(out map[string][]defs.Mark, place string, ps []defs.Placement) {
	for _, p := range ps {
		if p.Type == defs.MarkEntity {
			out[place] = append(out[place], defs.Mark{ID: p.Def, Pos: p.Pos, Forward: forwardOf(p.Quat)})
		}
	}
	// The plain names first, in the order of the file.
	slices.SortStableFunc(out[place], func(a, b defs.Mark) int { return len(a.ID) - len(b.ID) })
}
