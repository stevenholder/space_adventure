// Package freight is the way of sealed lots from a home world to the depots of
// the Contested Frontier (docs/INTERPLANETARY.md). It keeps nothing: what to do
// next follows from the lots' rows and the time, so a host that starts again
// goes on where the last one was.
//
// A lot waits at a stop, goes aboard a mover, and is at the next stop when the
// trip is over: home, lift, origin, carrier, pier, ferry, capital, truck, depot.
// Each faction has one of each mover, and only that one fills the stop after it.
// So being aboard is the reservation: nothing leaves before there is room.
package freight

import (
	"errors"
	"fmt"
	"slices"

	"space-adventure/server/internal/store"
)

// The stops, in order. Between two of them is the mover with that index.
const (
	Home    = "home"
	Origin  = "origin" // the pier of the home station
	Pier    = "pier"   // that of the Frontier's
	Capital = "capital"
	Depot   = "depot"

	Lift    = "lift"
	Carrier = "carrier"
	Ferry   = "ferry"
	Truck   = "truck"
)

var (
	stops  = [...]string{Home, Origin, Pier, Capital, Depot}
	movers = [...]string{Lift, Carrier, Ferry, Truck}
)

// Why a lot does not go on.
const (
	NoRoom = "no_room"
	Route  = "route" // no way there
	Enemy  = "enemy" // the depot is not the faction's
)

// Mover is what carries lots from one stop to the next.
type Mover struct {
	ID    string  `json:"id"`
	Holds int     `json:"holds"`
	Wait  float64 `json:"wait_s"` // it leaves when full, or when the first has waited so long
	Trip  float64 `json:"trip_s"`
	Back  float64 `json:"back_s"`
}

// Way is one faction's.
type Way struct {
	Faction   string   `json:"faction"`
	Home      string   `json:"home"`
	Station   string   `json:"station"`
	Freighter string   `json:"freighter"`
	Pier      string   `json:"pier"`
	Shuttle   string   `json:"shuttle"`
	Capital   string   `json:"capital"`
	Depots    []string `json:"depots"`
	// Ships are the vehicles seen on the home leg, by mover, and Yard is where
	// the lift stands at home. A ship whose vehicle is not in the data is not
	// seen; the freight goes on without.
	Ships map[string]string `json:"ships"`
	Yard  Yard              `json:"yard"`
	Berth float64           `json:"berth"`  // x of the freight axis of the home station
	PierX float64           `json:"pier_x"` // and of the Frontier's
}

// Yard is a hall at the home capital: At is its middle, x and z in the frame of
// the zone, Yaw turns its way out from +Z towards +X.
type Yard struct {
	Zone   string     `json:"zone"`
	At     [2]float64 `json:"at"`
	Yaw    float64    `json:"yaw"`
	Height float64    `json:"height"` // of the transfer plane over the planet's datum
	Out    float64    `json:"out"`    // from the hall's middle to the lift's
	Road   float64    `json:"road"`   // and the other way to the road before it
}

// Rules is server/data/freight.json.
type Rules struct {
	Frontier string         `json:"frontier"` // the place
	Crates   int64          `json:"crates"`   // on one pallet
	Classes  []string       `json:"classes"`
	Heavies  []string       `json:"heavies"`
	Heavy    int            `json:"heavy"` // the room of one, in pallets
	Holds    map[string]int `json:"holds"`
	Movers   []Mover        `json:"movers"`
	Ways     []Way          `json:"routes"`
	Scale    float64        `json:"-"` // of every time in it; 0 is 1
}

// Ms is how long so many seconds take here.
func (r *Rules) Ms(seconds float64) int64 {
	if r.Scale > 0 {
		seconds *= r.Scale
	}
	return int64(seconds * 1000)
}

// Check says what is wrong with the file.
func (r *Rules) Check() error {
	if r.Frontier == "" || r.Crates < 1 || r.Heavy < 1 || len(r.Classes) == 0 || len(r.Movers) != len(movers) {
		return fmt.Errorf("freight.json: frontier, crates, heavy, classes or movers are missing")
	}
	for i, m := range r.Movers {
		if m.ID != movers[i] || m.Holds < 1 || m.Wait < 0 || m.Trip < 0 || m.Back < 0 {
			return fmt.Errorf("freight.json: mover %d is %+v, want %s", i, m, movers[i])
		}
	}
	for _, s := range stops[1:] {
		if r.Holds[s] < r.Heavy {
			return fmt.Errorf("freight.json: %s holds %d", s, r.Holds[s])
		}
	}
	seen := map[string]bool{}
	for _, w := range r.Ways {
		if w.Faction == "" || w.Home == "" || w.Home == r.Frontier || w.Capital == "" || len(w.Depots) == 0 || seen[w.Faction] {
			return fmt.Errorf("freight.json: the route of %q", w.Faction)
		}
		seen[w.Faction] = true
	}
	return nil
}

// NewLot is one that is ready at its home world.
func (r *Rules) NewLot(w *Way, id, class string, crates int64, serial, depot string, now int64) (store.FreightLot, error) {
	l := store.FreightLot{ID: id, Faction: w.Faction, Class: class, Qty: crates, Serial: serial, Depot: depot,
		FreightSpot: store.FreightSpot{Place: w.Home, State: Home, SinceMs: now}}
	switch heavy := slices.Contains(r.Heavies, class); {
	case heavy && (serial == "" || crates != 1 || depot != w.Capital):
		return l, fmt.Errorf("freight: %s %s is one piece with a serial, for %s", class, id, w.Capital)
	case !heavy && (!slices.Contains(r.Classes, class) || serial != "" || crates < 1 || crates > r.Crates || !slices.Contains(w.Depots, depot)):
		return l, fmt.Errorf("freight: %d of %q for %q", crates, class, depot)
	}
	return l, nil
}

// size is the room a lot takes, in pallets.
func (r *Rules) size(l *store.FreightLot) int {
	if l.Serial != "" {
		return r.Heavy
	}
	return 1
}

// Road says how long a truck takes to a depot, in ms, or why none can go.
type Road func(depot string) (trip int64, held string)

// Step says what the host of place has to write now for w. lots are all of the
// faction's that are not split, the oldest first, wherever they are; left is
// when one last left each state (store.LotsLeft). Each part of the answer is one
// transaction. One that is refused as stale is no harm: read again, and step.
func (r *Rules) Step(w *Way, place string, lots []store.FreightLot, left map[string]int64, now int64, road Road) (out [][]store.FreightRow) {
	at := map[string][]*store.FreightLot{}
	for i := range lots {
		at[lots[i].State] = append(at[lots[i].State], &lots[i])
	}
	for i := range r.Movers {
		m, from, to := &r.Movers[i], stops[i], stops[i+1]
		if aboard := at[m.ID]; len(aboard) > 0 {
			if aboard[0].Place == place {
				out = append(out, r.arrive(m, to, aboard, now, road))
			}
			continue
		}
		host := r.Frontier
		if i < 2 {
			host = w.Home
		}
		if host == place {
			out = append(out, r.leave(m, from, to, at, left[m.ID], now, road))
		}
	}
	return slices.DeleteFunc(out, func(b []store.FreightRow) bool { return len(b) == 0 })
}

// Run is where a mover is while it is not waiting at the stop before it: on its
// way out until due, or on its way back.
type Run struct {
	ID    string `json:"id"`
	State string `json:"state"` // out or back
	Since int64  `json:"since"`
	Due   int64  `json:"due"`
}

// Runs says it of each mover; lots and left are as in Step.
func (r *Rules) Runs(lots []store.FreightLot, left map[string]int64, now int64) []Run {
	out := []Run{}
	for i := range r.Movers {
		m := &r.Movers[i]
		run := Run{ID: m.ID}
		for _, l := range lots {
			if l.State == m.ID {
				run.State, run.Since, run.Due = "out", l.SinceMs, l.DueMs
			}
		}
		if t := left[m.ID]; run.State == "" && t > 0 && now < t+r.Ms(m.Back) {
			run.State, run.Since, run.Due = "back", t, t+r.Ms(m.Back)
		}
		if run.State != "" {
			out = append(out, run)
		}
	}
	return out
}

// Demonstration is what the first runs carry: for each depot a full pallet of
// each class, and for the capital one of each heavy piece.
func (r *Rules) Demonstration(w *Way, now int64) (out []store.FreightLot, err error) {
	add := func(class string, crates int64, serial, depot string) {
		l, bad := r.NewLot(w, "demo-"+depot+"-"+class, class, crates, serial, depot, now)
		out, err = append(out, l), errors.Join(err, bad)
	}
	for _, d := range w.Depots {
		for _, c := range r.Classes {
			add(c, r.Crates, "", d)
		}
	}
	for _, c := range r.Heavies {
		add(c, 1, "demo-"+w.Faction+"-"+c, w.Capital)
	}
	return out, err
}

func move(l *store.FreightLot, to store.FreightSpot, now int64) store.FreightRow {
	return store.FreightRow{Move: &store.FreightMove{ID: fmt.Sprintf("%s@%d", l.ID, l.Rev), Lot: l.ID, Rev: l.Rev, To: to, AtMs: now}}
}

// arrive puts down what m carries, when its time has come. A truck whose depot
// is lost or cut off is back at the capital, which kept its room.
func (r *Rules) arrive(m *Mover, to string, aboard []*store.FreightLot, now int64, road Road) (out []store.FreightRow) {
	for _, l := range aboard {
		if l.DueMs > now {
			return nil
		}
		spot := store.FreightSpot{Place: l.Place, State: to, SinceMs: now}
		if m.ID == Truck {
			if _, held := road(l.Depot); held != "" {
				spot.State, spot.Held = Capital, held
			}
		}
		out = append(out, move(l, spot, now))
	}
	return out
}

// leave loads m with the oldest that fit and sends it off, or says why the
// waiting ones cannot go.
func (r *Rules) leave(m *Mover, from, to string, at map[string][]*store.FreightLot, left, now int64, road Road) []store.FreightRow {
	room := func(depot string) int {
		n := r.Holds[to]
		for _, l := range at[to] {
			if to != Depot || l.Depot == depot {
				n -= r.size(l)
			}
		}
		if to == Capital { // its truck may have to come back
			for _, l := range at[Truck] {
				n -= r.size(l)
			}
		}
		return n
	}
	var load []*store.FreightLot
	var held []store.FreightRow
	depot, trip, free, space := "", r.Ms(m.Trip), m.Holds, 0
	for _, l := range at[from] {
		if m.ID == Truck && l.Serial != "" {
			continue // stays at the capital
		}
		why, there := "", trip
		if m.ID == Truck {
			there, why = road(l.Depot)
		}
		if len(load) == 0 {
			space = room(l.Depot)
		}
		n := r.size(l)
		switch {
		case why == "" && len(load) > 0 && l.Depot != depot && m.ID == Truck:
			if room(l.Depot) < n {
				why = NoRoom
			}
		case why == "" && space < n:
			why = NoRoom
		case why == "" && free >= n:
			load, depot, trip = append(load, l), l.Depot, there
			free, space = free-n, space-n
			continue // it goes, or waits for no reason
		}
		if why != l.Held {
			spot := l.FreightSpot
			spot.Held = why
			held = append(held, move(l, spot, now))
		}
	}
	if len(load) == 0 || now < left+r.Ms(m.Back) && left > 0 || free > 0 && now < load[0].SinceMs+r.Ms(m.Wait) {
		for _, l := range load {
			if l.Held != "" { // nothing is in its way any more
				spot := l.FreightSpot
				spot.Held = ""
				held = append(held, move(l, spot, now))
			}
		}
		return held
	}
	place := load[0].Place
	if m.ID == Carrier {
		place = r.Frontier // from here on it is the other host's
	}
	slots := r.slots(load)
	for i, l := range load {
		held = append(held, move(l, store.FreightSpot{Place: place, State: m.ID, Slot: slots[i], SinceMs: now, DueMs: now + trip}, now))
	}
	return held
}

// slots gives each its position: A, B, … for a heavy piece, and A1 to A3 for
// three pallets.
func (r *Rules) slots(load []*store.FreightLot) []string {
	out := make([]string, len(load))
	next := 0
	for i, l := range load {
		if l.Serial != "" {
			out[i] = string(rune('A' + next))
			next++
		}
	}
	n := 0
	for i, l := range load {
		if l.Serial == "" {
			out[i] = fmt.Sprintf("%c%d", 'A'+next+n/r.Heavy, n%r.Heavy+1)
			n++
		}
	}
	return out
}
