package war

import (
	"fmt"
	"maps"
	"math"
	"slices"
	"testing"
)

// This is the rule by which a faction sends its trucks (docs/FRONTIER-WAR.md "Freight") read a second
// time, from the text and not from dispatch, and it also says why a load does not go. TestFrontierBalance
// and TestFrontierMatrix hold it against every choice of every faction: when both agree, the
// reasons are right.

// Why a load stays where it is.
const (
	sentNow    = "sent"
	noTruck    = "no truck free"
	otherFirst = "another load goes first"
	covered    = "enough is on the way"
	isCut      = "cut off"
	noSender   = "nobody has more than half"
	reserve    = "it would take a sender's last quarter"
	noWay      = "no way through places of its own"
	townsFull  = "no town with room"
	homeFull   = "no room in the capital"
)

// wait is a load that somebody could want: supply for a place under half, or raw to
// take away from one with a truckful.
type wait struct {
	site int
	good Good
}

// choice is what a faction does in its minute.
type choice struct {
	send     bool
	from, to int
	good     Good
	cases    int
	far      float64 // m, the shortest
	waits    map[wait]string
}

// reach is how far everything is from p by road through places of f: Bellman and Ford's way.
func reach(w *War, p int, f string) []float64 {
	far := make([]float64, len(w.Places))
	for i := range far {
		far[i] = math.Inf(1)
	}
	far[p] = 0
	for changed := true; changed; {
		changed = false
		for _, l := range w.Links {
			if l.Kind != "road" && l.Kind != "track" {
				continue
			}
			for _, e := range [][2]int{{l.A, l.B}, {l.B, l.A}} {
				if d := far[e[0]] + l.Length; w.Places[e[1]].Owner == f && d < far[e[1]]-1e-9 {
					far[e[1]], changed = d, true
				}
			}
		}
	}
	return far
}

// nearest is the one of these with the shortest way from p, -1 for none.
func nearest(w *War, p int, f string, of []int) (int, float64) {
	far, best := reach(w, p, f), -1
	for _, i := range of {
		if !math.IsInf(far[i], 1) && (best < 0 || far[i] < far[best]-1e-9) {
			best = i
		}
	}
	if best < 0 {
		return -1, 0
	}
	return best, far[best]
}

func explain(w *War, f string) choice {
	c := choice{waits: map[wait]string{}}
	load := float64(w.Rules.Truck.Cases)
	trucks := 0
	onWay := map[wait]float64{}
	for _, j := range w.Jobs {
		if j.Squad {
			continue
		}
		onWay[wait{j.To(), j.Good}] += float64(j.Cases)
		if j.Faction == f {
			trucks++
		}
	}
	free := trucks < w.Rules.Truck.Most
	var ours []int
	for i, p := range w.Places {
		switch {
		case p.Owner != f:
		case !p.cut:
			ours = append(ours, i)
		case p.Stock[Supply] < p.kind.HoldsSupply/2:
			c.waits[wait{i, Supply}] = isCut
		}
	}
	level := func(i int) float64 {
		return (w.Places[i].Stock[Supply] + onWay[wait{i, Supply}]) / w.Places[i].kind.HoldsSupply
	}

	// Supply, outposts and crossings first, then the shortest.
	var short []int
	for _, i := range ours {
		if p := w.Places[i]; p.Stock[Supply] < p.kind.HoldsSupply/2 {
			if level(i) < .5 {
				short = append(short, i)
			} else {
				c.waits[wait{i, Supply}] = covered
			}
		}
	}
	// In front counts as a whole store less. It is one number and not two, because between two places that
	// are equal but for the last digit, rounding decides, and has to do it here as it does there.
	need := func(i int) float64 { return level(i) - b2f(w.Places[i].kind.Falls) }
	slices.SortStableFunc(short, func(a, b int) int {
		switch x, y := need(a), need(b); {
		case x < y:
			return -1
		case x > y:
			return 1
		}
		return 0
	})
	for _, to := range short {
		var half, spare []int
		for _, i := range ours {
			if p := w.Places[i]; i != to && p.Stock[Supply] > p.kind.HoldsSupply/2 {
				half = append(half, i)
				if p.Stock[Supply]-load >= w.Rules.Supplied*p.kind.HoldsSupply {
					spare = append(spare, i)
				}
			}
		}
		from, far := nearest(w, to, f, spare)
		k := wait{to, Supply}
		switch {
		case len(half) == 0:
			c.waits[k] = noSender
		case len(spare) == 0:
			c.waits[k] = reserve
		case from < 0:
			c.waits[k] = noWay
		case !free:
			c.waits[k] = noTruck
		case c.send:
			c.waits[k] = otherFirst
		default:
			room := w.Places[to].kind.HoldsSupply - w.Places[to].Stock[Supply] - onWay[k]
			c.send, c.from, c.to, c.good, c.cases, c.far = true, from, to, Supply, int(math.Floor(min(load, room))), far
			c.waits[k] = sentNow
		}
	}

	// Raw from who has most of it for its size, to the nearest that has room.
	type lot struct {
		from, to int
		full     float64
		far      float64
	}
	var lots []lot
	for _, i := range ours {
		p := w.Places[i]
		spare, want, none := p.Stock[Raw], "town", townsFull
		if p.Kind == "town" {
			spare, want, none = p.Stock[Raw]-100, "capital", homeFull
		}
		if p.Kind != "town" && p.Kind != "camp" || spare < load {
			continue
		}
		var to []int
		for _, q := range ours {
			if o := w.Places[q]; o.Kind == want && o.kind.HoldsRaw-o.Stock[Raw]-onWay[wait{q, Raw}] >= load {
				to = append(to, q)
			}
		}
		if best, far := nearest(w, i, f, to); best >= 0 {
			lots = append(lots, lot{i, best, spare / p.kind.HoldsRaw, far})
		} else {
			c.waits[wait{i, Raw}] = none
		}
	}
	slices.SortStableFunc(lots, func(a, b lot) int {
		switch {
		case a.full > b.full:
			return -1
		case a.full < b.full:
			return 1
		}
		return 0
	})
	for _, l := range lots {
		k := wait{l.from, Raw}
		switch {
		case !free:
			c.waits[k] = noTruck
		case c.send:
			c.waits[k] = otherFirst
		default:
			c.send, c.from, c.to, c.good, c.cases, c.far = true, l.from, l.to, Raw, int(load), l.far
			c.waits[k] = sentNow
		}
	}
	return c
}

// agrees is what is wrong between a choice as explained and the truck that was sent.
func (c choice) agrees(w *War, sent *Job) error {
	switch {
	case sent == nil && !c.send:
		return nil
	case sent == nil:
		return fmt.Errorf("%d %s from %s to %s should go, and nothing does", c.cases, c.good, w.Places[c.from].ID, w.Places[c.to].ID)
	case !c.send:
		return fmt.Errorf("%d %s go from %s to %s, and nothing should", sent.Cases, sent.Good, w.Places[sent.Way[0]].ID, w.Places[sent.To()].ID)
	}
	far := 0.0
	for i := range sent.Way[1:] {
		far += w.Links[w.link(sent.Way[i], sent.Way[i+1], true)].Length
	}
	if sent.Way[0] != c.from || sent.To() != c.to || sent.Good != c.good || sent.Cases != c.cases || math.Abs(far-c.far) > 1e-6 {
		return fmt.Errorf("%d %s from %s to %s over %.1f m, and not %d %s from %s to %s over %.1f m", sent.Cases, sent.Good, w.Places[sent.Way[0]].ID, w.Places[sent.To()].ID, far,
			c.cases, c.good, w.Places[c.from].ID, w.Places[c.to].ID, c.far)
	}
	return nil
}

// chose holds a faction's choice against explain, and counts why loads wait.
func (s *score) chose(was *War, f string, sent *Job) {
	c := explain(was, f)
	if err := c.agrees(was, sent); err != nil {
		s.r.wrong("%s: %v", f, err)
	}
	what := "nothing to carry"
	switch {
	case sent != nil:
		what = "sends " + sent.Good.String()
	case slices.Contains(slices.Collect(maps.Values(c.waits)), noTruck):
		what = noTruck
	case len(c.waits) > 0:
		what = "nothing it can send"
	}
	s.add(f, "minutes: "+what, -1, 1, 1)
	for i := range was.Places {
		for _, g := range []Good{Supply, Raw} {
			k := wait{i, g}
			why := c.waits[k]
			if why != "" {
				s.add(f, g.String()+" waits: "+why, i, 1, 1)
			}
			if was.Places[i].Owner == f && s.waits[k] != why {
				s.waits[k] = why
				if why == "" {
					why = "no more"
				}
				s.r.row(event{"waits", g.String() + ": " + why, f, i, nil, 0})
			}
		}
	}
}

// M2.2: the choice of a faction with one pair of places that has something to send and to want, for each of
// the four legs of the three relays, and with what should stop it.
func TestDispatch(t *testing.T) {
	type stores struct{ from, to [2]float64 } // supply, raw
	still := func(w *War) {                   // nobody else sends or wants
		for i := range w.Places {
			p := &w.Places[i]
			p.Stock = [2]float64{p.kind.HoldsSupply / 2, 0}
		}
	}
	legs := []struct {
		good  Good
		goes  stores
		cases int
	}{
		{Raw, stores{[2]float64{20, 20}, [2]float64{100, 0}}, 20},
		{Supply, stores{[2]float64{101, 0}, [2]float64{199, 0}}, 20},
		{Supply, stores{[2]float64{201, 0}, [2]float64{39, 0}}, 20},
		{Supply, stores{[2]float64{41, 0}, [2]float64{30, 0}}, 20},
	}
	for _, y := range relays {
		way := []string{y.camp, y.town, y.depot, y.post, y.front}
		for k, leg := range legs {
			// what is changed, whether it then goes, and why not
			for _, c := range []struct {
				name string
				do   func(w *War, from, to int)
				why  string
			}{
				{"as it is", func(*War, int, int) {}, sentNow},
				{"the sender has exactly half", func(w *War, from, to int) { w.Places[from].Stock[Supply] = w.Holds(from, Supply) / 2 }, noSender},
				{"a load is on its way there", func(w *War, from, to int) {
					w.Jobs = append(w.Jobs, &Job{ID: 99, Faction: y.faction, Good: leg.good, Cases: 20, Way: []int{from, to}, Wait: 45})
				}, covered},
				{"six trucks are out", func(w *War, from, to int) {
					for i := range 6 {
						w.Jobs = append(w.Jobs, &Job{ID: int64(90 + i), Faction: y.faction, Good: Raw, Cases: 1, Way: []int{at(t, w, y.home), at(t, w, y.depot)}})
					}
				}, noTruck},
				{"the camp has 19", func(w *War, from, to int) { w.Places[from].Stock[Raw] = 19 }, ""},
				{"that town has room for 19", func(w *War, from, to int) {
					w.Places[to].Stock[Raw] = 100
					w.Jobs = append(w.Jobs, &Job{ID: 99, Faction: y.rival, Good: Raw, Cases: 81, Way: []int{from, to}})
				}, townsFull},
				{"somebody in front is shorter", func(w *War, from, to int) {
					for i := range w.Places {
						if p := &w.Places[i]; p.kind.Falls && p.Owner == y.faction && i != to && i != from {
							p.Stock[Supply] = 1
						}
					}
					w.Places[at(t, w, y.home)].Stock[Supply] = 400 // for them
				}, otherFirst},
				{"it is cut off", func(w *War, from, to int) {
					for _, l := range w.Places[to].links {
						if q := w.Links[l].other(to); w.Links[l].Trucks() && w.Places[q].Owner == y.faction {
							w.Places[q].Owner = ""
						}
					}
				}, isCut},
			} {
				raw := leg.good == Raw
				switch c.name { // what only makes sense for the one good
				case "the camp has 19", "that town has room for 19":
					if !raw {
						continue
					}
				case "the sender has exactly half", "a load is on its way there", "it is cut off":
					if raw {
						continue
					}
				case "somebody in front is shorter":
					if k == 3 || k == 2 { // the sender or the place itself is in front
						continue
					}
				}
				w := planet(t, 1)
				x := at(t, w, y.front)
				w.Places[x].Owner, w.Places[x].By = y.faction, y.faction
				still(w)
				from, to := at(t, w, way[k]), at(t, w, way[k+1])
				w.Places[from].Stock, w.Places[to].Stock = leg.goes.from, leg.goes.to
				if k == 1 {
					w.Places[to].Stock[Supply] = 199 // a depot under half
				}
				if raw { // the other towns are full: L8 is nearer to L1 than to the relay's L2
					for i := range w.Places {
						if w.Places[i].Kind == "town" && i != to {
							w.Jobs = append(w.Jobs, &Job{ID: int64(50 + i), Faction: y.rival, Good: Raw, Cases: 190, Way: []int{at(t, w, y.home), i}})
						}
					}
				}
				c.do(w, from, to)
				w.connect()
				told := explain(w, y.faction)
				had := len(w.Jobs)
				was := &War{Rules: w.Rules, Places: slices.Clone(w.Places), Links: w.Links, Jobs: slices.Clone(w.Jobs)}
				w.dispatch(y.faction)
				var sent *Job
				if len(w.Jobs) > had {
					sent = w.Jobs[len(w.Jobs)-1]
				}
				if err := told.agrees(was, sent); err != nil {
					t.Errorf("%s to %s, %s: %v", way[k], way[k+1], c.name, err)
				}
				about := wait{to, Supply}
				if raw {
					about = wait{from, Raw}
				}
				if told.waits[about] != c.why {
					t.Errorf("%s to %s, %s: %q, not %q", way[k], way[k+1], c.name, told.waits[about], c.why)
				}
				if c.why == sentNow && (sent == nil || sent.Way[0] != from || sent.To() != to || sent.Cases != leg.cases || len(sent.Way) != 2) {
					t.Errorf("%s to %s: %+v", way[k], way[k+1], sent)
				}
			}
		}
	}
	// A camp cannot give its supply away: 20 of its 40 would leave less than a quarter.
	w := planet(t, 1)
	still(w)
	w.Places[at(t, w, "C8")].Stock[Supply], w.Places[at(t, w, "C10")].Stock[Supply] = 29, 10
	if c := explain(w, "compact"); c.send || c.waits[wait{at(t, w, "C10"), Supply}] != reserve {
		t.Errorf("a camp with 29: %+v", c)
	}
	if w.dispatch("compact"); len(w.Jobs) != 0 {
		t.Errorf("a camp sends %+v", w.Jobs[0])
	}
}
