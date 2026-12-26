// Package war is the supply war on the Contested Frontier (docs/FRONTIER-WAR.md):
// who holds which place, what is in its stores, and what is on the road between
// them. It knows nothing of players, entities or the wire; the server tells it
// what happened near somebody and shows what it says.
//
// It is deterministic: the same steps from the same state give the same war.
package war

import (
	"fmt"
	"math"
	"math/rand"
	"slices"
)

// Good is what is in a case.
type Good int

const (
	Supply Good = iota
	Raw
)

func (g Good) String() string { return [...]string{"supply", "raw"}[g] }

// GoodOf is the good with that name.
func GoodOf(name string) (Good, bool) {
	switch name {
	case "supply":
		return Supply, true
	case "raw":
		return Raw, true
	}
	return 0, false
}

// Kind is what a kind of place makes and uses in an hour, and holds.
type Kind struct {
	Supply      float64 `json:"supply"`
	Raw         float64 `json:"raw"`
	Turns       float64 `json:"turns"`
	Uses        float64 `json:"uses"`
	HoldsSupply float64 `json:"holds_supply"`
	HoldsRaw    float64 `json:"holds_raw"`
	Pays        float64 `json:"pays"` // times the price of supply: more, further out
	PaysRaw     float64 `json:"pays_raw"`
	Falls       bool    `json:"falls"` // NPCs alone can take it
}

func (k Kind) holds(g Good) float64 {
	if g == Raw {
		return k.HoldsRaw
	}
	return k.HoldsSupply
}

// Row is a line of the factions' stores: raw cases become each items, until
// there are target of them. rank is the standing a buyer needs.
type Row struct {
	Item   string
	Each   int
	Cases  int
	Target int
	Rank   int
	Price  int64 // 0: 1.2 times the item's value
}

// Rules is server/data/war.json.
type Rules struct {
	Factions []string
	Kinds    map[string]Kind
	Start    float64
	Supplied float64
	Price    struct{ Supply, Raw, Fee float64 }
	Truck    struct {
		Every   float64
		Most    int
		Cases   int
		Speed   float64
		Loading float64
		Risk    float64
	}
	Home    struct{ Every, Keep, Most float64 }
	Capture struct {
		Radius, Seconds, Back, Stock float64
		Standing, Credits            int
		Near                         float64
	}
	Attack struct {
		Every, Quiet float64
		People       int
		Speed        float64
	}
	Store []Row
	Draw  []string // vehicles a place lends
}

// Check says what is wrong with r.
func (r *Rules) Check() error {
	if len(r.Factions) < 2 || r.Truck.Speed <= 0 || r.Truck.Every <= 0 || r.Capture.Seconds <= 0 || r.Home.Every <= 0 || r.Attack.Every <= 0 {
		return fmt.Errorf("war: factions, or a time or speed that is 0")
	}
	for id, k := range r.Kinds {
		if k.HoldsSupply <= 0 || k.Pays <= 0 || (k.HoldsRaw > 0) != (k.PaysRaw > 0) {
			return fmt.Errorf("war: %s holds or pays nothing", id)
		}
	}
	for _, row := range r.Store {
		if row.Item == "" || row.Each <= 0 || row.Cases <= 0 || row.Target <= 0 {
			return fmt.Errorf("war: store row %+v", row)
		}
	}
	return nil
}

// Place is one of the 42.
type Place struct {
	ID, Kind string
	Owner    string // "": nobody
	Bar      float64
	By       string // who the bar belongs to
	Stock    [2]float64
	Taken    float64 // when it last changed hands

	kind  Kind
	links []int // of War.Links
	cut   bool
}

// Link is a way between two places.
type Link struct {
	A, B   int
	Kind   string
	Length float64 // m
}

// Trucks is whether trucks can use it.
func (l Link) Trucks() bool { return l.Kind == "road" || l.Kind == "track" }

func (l Link) other(p int) int {
	if l.A == p {
		return l.B
	}
	return l.A
}

// Job is a truck of a faction with its load, or a squad that goes to attack.
type Job struct {
	ID      int64
	Squad   bool
	Faction string
	Good    Good
	Cases   int
	Way     []int   // places, the first is where it started
	Leg     int     // it is between Way[Leg] and Way[Leg+1]
	At      float64 // m from Way[Leg]
	Wait    float64 // s until it leaves
	// Seen: somebody is near, and the server moves it (Move) and says how it
	// ends. Not saved.
	Seen bool
}

// To is where it goes.
func (j *Job) To() int { return j.Way[len(j.Way)-1] }

// News is something players hear of.
type News struct {
	Kind  string // taken, attacked, delivered, lost, short, cut
	Place int
	By    string // the faction it is about
	From  string // taken: whose it was
	Job   int64
}

// Sums is where cases came from and went, since the war began.
type Sums struct{ Made, Used, Lost, Home, Bought, Sold float64 }

// War is the state of it. Not safe for concurrent use.
type War struct {
	Rules  *Rules
	Places []Place
	Links  []Link
	Jobs   []*Job
	Stores map[string]map[string]int // faction, item
	Left   map[string]int            // raw at home that was not enough for a thing yet
	Now    float64                   // s since it began
	Sums   Sums
	News   []News // since the last time somebody took them
	Wrecks []*Job // lost where nobody saw it; the server takes them too
	// Turn is how trucks pass through a place from one link to another whose ends are apart: they
	// leave the first cut metres before its end, go through metres and join the second joins on.
	Turn func(place, from, to int) (cut, through, joins float64)

	NextJob    int64
	NextTrucks float64
	NextHome   float64
	NextAttack float64
	Border     int // whose turn it is
	quiet      map[int]float64

	rng *rand.Rand
}

// Site is a place as the planet's file has it.
type Site struct{ ID, Kind, Owner string }

// New is the war on its first day.
func New(r *Rules, sites []Site, links []Link, seed int64) (*War, error) {
	if err := r.Check(); err != nil {
		return nil, err
	}
	w := &War{Rules: r, Links: links, Stores: map[string]map[string]int{}, Left: map[string]int{}, quiet: map[int]float64{},
		NextJob: 1, NextTrucks: r.Truck.Every, NextHome: r.Home.Every, NextAttack: r.Attack.Every, rng: rand.New(rand.NewSource(seed))}
	for _, s := range sites {
		k, ok := r.Kinds[s.Kind]
		if !ok || s.Owner != "" && !slices.Contains(r.Factions, s.Owner) {
			return nil, fmt.Errorf("war: %s is a %q of %q", s.ID, s.Kind, s.Owner)
		}
		p := Place{ID: s.ID, Kind: s.Kind, Owner: s.Owner, By: s.Owner, kind: k, Taken: -r.Attack.Quiet}
		if s.Owner != "" {
			p.Bar = 100
			p.Stock = [2]float64{math.Floor(k.HoldsSupply * r.Start), math.Floor(k.HoldsRaw * r.Start)}
		}
		w.Places = append(w.Places, p)
	}
	for i, l := range links {
		if l.A < 0 || l.B < 0 || l.A >= len(sites) || l.B >= len(sites) || l.A == l.B || l.Length <= 0 {
			return nil, fmt.Errorf("war: link %+v", l)
		}
		w.Places[l.A].links = append(w.Places[l.A].links, i)
		w.Places[l.B].links = append(w.Places[l.B].links, i)
	}
	for _, f := range r.Factions {
		w.Stores[f] = map[string]int{}
	}
	w.connect()
	return w, nil
}

// Find is the index of the place with that id, -1 for none.
func (w *War) Find(id string) int {
	return slices.IndexFunc(w.Places, func(p Place) bool { return p.ID == id })
}

// State is supplied, short or out; "" for a place of nobody.
func (w *War) State(p int) string {
	a := &w.Places[p]
	switch {
	case a.Owner == "":
		return ""
	case a.Stock[Supply] >= w.Rules.Supplied*a.kind.HoldsSupply:
		return "supplied"
	case a.Stock[Supply] >= 1:
		return "short"
	}
	return "out"
}

// Cut is whether no road joins p to its owner's capital.
func (w *War) Cut(p int) bool { return w.Places[p].cut }

// Garrison is which part of its guards p has.
func (w *War) Garrison(p int) float64 {
	switch w.State(p) {
	case "supplied", "":
		return 1
	case "short":
		return .5
	}
	return .25
}

// Works is whether the people and machines of p have something to do: a town turns raw into supply while it has raw
// and room for what it makes, a camp digs and a capital makes while there is room, and elsewhere stores are handled
// while there are any. In whole cases, as the client counts them (WarState.Works); one short of full is full, or a
// full town would stop and start with every case it uses.
func (w *War) Works(p int) bool {
	a := &w.Places[p]
	raw, supply := math.Floor(a.Stock[Raw]), math.Floor(a.Stock[Supply])
	switch {
	case a.kind.Turns > 0:
		return raw >= 1 && supply < a.kind.HoldsSupply-1
	case a.kind.Raw > 0:
		return raw < a.kind.HoldsRaw-1
	case a.kind.Supply > 0:
		return supply < a.kind.HoldsSupply-1
	}
	return supply >= 1
}

// Holds is how much of g has room in p.
func (w *War) Holds(p int, g Good) float64 { return w.Places[p].kind.holds(g) }

// connect finds which places are cut off.
func (w *War) connect() {
	seen := make([]bool, len(w.Places))
	var todo []int
	for i := range w.Places {
		if w.Places[i].Kind == "capital" {
			seen[i] = true
			todo = append(todo, i)
		}
	}
	for len(todo) > 0 {
		p := todo[0]
		todo = todo[1:]
		for _, l := range w.Places[p].links {
			q := w.Links[l].other(p)
			if !seen[q] && w.Links[l].Trucks() && w.Places[q].Owner == w.Places[p].Owner {
				seen[q] = true
				todo = append(todo, q)
			}
		}
	}
	for i := range w.Places {
		a := &w.Places[i]
		cut := a.Owner != "" && !seen[i]
		if cut && !a.cut {
			w.News = append(w.News, News{Kind: "cut", Place: i, By: a.Owner})
		}
		a.cut = cut
	}
}

// Step lets dt seconds pass, at most a minute at once.
func (w *War) Step(dt float64) {
	w.Now += dt
	for i := range w.Places {
		w.work(i, dt/3600)
	}
	for _, j := range slices.Clone(w.Jobs) {
		if !j.Seen {
			w.drive(j, dt)
		}
	}
	if w.Now >= w.NextTrucks {
		w.NextTrucks = w.Now + w.Rules.Truck.Every
		for _, f := range w.Rules.Factions {
			w.dispatch(f)
		}
	}
	if w.Now >= w.NextHome {
		w.NextHome = w.Now + w.Rules.Home.Every
		w.sendHome()
	}
	if w.Now >= w.NextAttack {
		w.NextAttack = w.Now + w.Rules.Attack.Every
		w.attack()
	}
}

// CatchUp lets time pass that the server was away, at most an hour.
func (w *War) CatchUp(seconds float64) {
	for seconds = min(seconds, 3600); seconds > 0; seconds -= 30 {
		w.Step(min(seconds, 30))
	}
}

// work is what a place makes and uses in h hours.
func (w *War) work(i int, h float64) {
	p := &w.Places[i]
	if p.Owner == "" {
		return
	}
	k, was := p.kind, w.State(i)
	turned := min(k.Turns*h, p.Stock[Raw], k.HoldsSupply-p.Stock[Supply])
	p.Stock[Raw] -= turned
	p.Stock[Supply] += turned
	dug := min(k.Raw*h, k.HoldsRaw-p.Stock[Raw])
	made := min(k.Supply*h, k.HoldsSupply-p.Stock[Supply])
	used := min(k.Uses*h, p.Stock[Supply]+made)
	p.Stock[Raw] += dug
	p.Stock[Supply] += made - used
	w.Sums.Made += dug + made
	w.Sums.Used += used
	if now := w.State(i); now != was && (now == "out" || now == "short" && was == "supplied") {
		w.News = append(w.News, News{Kind: "short", Place: i, By: p.Owner})
	}
}

// sendHome is the capitals' shuttle with raw freight, and what is made of it.
func (w *War) sendHome() {
	for i := range w.Places {
		p := &w.Places[i]
		if p.Kind != "capital" {
			continue
		}
		n := math.Floor(min(w.Rules.Home.Most, p.Stock[Raw]-w.Rules.Home.Keep))
		if n < 1 {
			continue
		}
		p.Stock[Raw] -= n
		w.Sums.Home += n
		w.Left[p.Owner] += int(n)
		for store := w.Stores[p.Owner]; ; {
			best, least := -1, 1.0
			for k, row := range w.Rules.Store {
				if full := float64(store[row.Item]) / float64(row.Target); full < least {
					best, least = k, full
				}
			}
			if best < 0 || w.Left[p.Owner] < w.Rules.Store[best].Cases {
				break
			}
			w.Left[p.Owner] -= w.Rules.Store[best].Cases
			store[w.Rules.Store[best].Item] += w.Rules.Store[best].Each
		}
		w.Left[p.Owner] = min(w.Left[p.Owner], 200) // the store is full
	}
}

// Price is what the next case of g costs at p, before the fee.
func (w *War) Price(p int, g Good) float64 {
	base := w.Rules.Price.Supply * w.Places[p].kind.Pays
	if g == Raw {
		base = w.Rules.Price.Raw * w.Places[p].kind.PaysRaw
	}
	h := w.Holds(p, g)
	if h == 0 {
		return 0
	}
	return base * (2 - 1.5*min(w.Places[p].Stock[g]/h, 1))
}

// Trade is somebody buying (n > 0) or selling (n < 0) cases at p: how many of
// them it could be, and what they cost or bring. With do it is done.
func (w *War) Trade(p int, g Good, n int, do bool) (cases int, credits int) {
	a := &w.Places[p]
	stock, sum := a.Stock[g], 0.0
	least := 0.0
	if g == Supply {
		least = w.Rules.Supplied * a.kind.HoldsSupply
	}
	h := w.Holds(p, g)
	at := func(stock float64) float64 {
		was := a.Stock[g]
		a.Stock[g] = stock
		defer func() { a.Stock[g] = was }()
		return w.Price(p, g)
	}
	for ; cases < n && stock-1 >= least; cases++ {
		stock--
		sum += at(stock) * (1 + w.Rules.Price.Fee)
	}
	for ; cases > n && stock+1 <= h; cases-- {
		sum -= at(stock)
		stock++
	}
	if do {
		a.Stock[g] = stock
		if cases > 0 {
			w.Sums.Bought += float64(cases)
		} else {
			w.Sums.Sold -= float64(cases)
		}
	}
	if cases > 0 {
		return cases, int(math.Ceil(sum))
	}
	return cases, int(math.Ceil(sum)) // negative: rounded towards nothing
}

// Take uses n supply of p, for a respawn, a vehicle or a repair.
func (w *War) Take(p int, n float64) bool {
	a := &w.Places[p]
	if a.Stock[Supply] < n {
		return false
	}
	a.Stock[Supply] -= n
	w.Sums.Used += n
	return true
}

// All is every case there is on this planet: with Sums it never changes.
func (w *War) All() (n float64) {
	for i := range w.Places {
		n += w.Places[i].Stock[Supply] + w.Places[i].Stock[Raw]
	}
	for _, j := range w.Jobs {
		n += float64(j.Cases)
	}
	return n
}

// Set puts a place back as it was saved.
func (w *War) Set(p int, owner, by string, bar float64, stock [2]float64, taken float64) {
	a := &w.Places[p]
	if a.Kind == "capital" || owner != "" && !slices.Contains(w.Rules.Factions, owner) {
		owner, by, bar = a.Owner, a.Owner, a.Bar
	}
	a.Owner, a.By, a.Bar, a.Taken = owner, by, bar, taken
	for g := range stock {
		a.Stock[g] = max(0, min(stock[g], a.kind.holds(Good(g))))
	}
	w.connect()
}

// Resume puts a saved job back on the road, if there still is one.
func (w *War) Resume(j *Job) bool {
	if len(j.Way) == 0 || j.Leg < 0 || j.Leg >= len(j.Way) || j.At < 0 {
		return false
	}
	for i, p := range j.Way {
		if p < 0 || i > 0 && w.link(j.Way[i-1], p, !j.Squad) < 0 {
			w.Sums.Lost += float64(j.Cases)
			return false
		}
	}
	w.Jobs = append(w.Jobs, j)
	w.NextJob = max(w.NextJob, j.ID+1)
	return true
}
