package war

import (
	"fmt"
	"math"
	"testing"
)

// relay is the way of the supplies of a faction to its first crossing (docs/visual/frontier/
// *-CORRIDOR-OPUS.md), and who comes from the other side.
type relay struct {
	faction, rival string
	// Capital, camp, town, depot, outpost and crossing.
	home, camp, town, depot, post, front string
}

var relays = []relay{
	{"compact", "league", "C0", "C8", "C2", "C6", "C10", "X1"},
	{"league", "assembly", "L0", "L8", "L2", "L6", "L10", "Y1"},
	{"assembly", "compact", "A0", "A8", "A2", "A6", "A10", "Z1"},
}

// crossing is one of the nine: the capitals on both sides, the last place before it on each, and
// what leads there.
type crossing struct {
	id     string
	sides  [2]string // factions
	homes  [2]string
	last   [2]string
	way    string
	design [2]float64 // s from each capital, on the design map
}

var crossings = []crossing{
	{"X0", [2]string{"compact", "league"}, [2]string{"C0", "L0"}, [2]string{"C2", "L1"}, "track", [2]float64{438, 441}},
	{"X1", [2]string{"compact", "league"}, [2]string{"C0", "L0"}, [2]string{"C10", "L9"}, "road", [2]float64{321, 324}},
	{"X2", [2]string{"compact", "league"}, [2]string{"C0", "L0"}, [2]string{"C3", "L4"}, "track", [2]float64{447, 445}},
	{"Y0", [2]string{"league", "assembly"}, [2]string{"L0", "A0"}, [2]string{"L2", "A1"}, "track", [2]float64{452, 455}},
	{"Y1", [2]string{"league", "assembly"}, [2]string{"L0", "A0"}, [2]string{"L10", "A9"}, "road", [2]float64{324, 324}},
	{"Y2", [2]string{"league", "assembly"}, [2]string{"L0", "A0"}, [2]string{"L3", "A4"}, "track", [2]float64{433, 433}},
	{"Z0", [2]string{"assembly", "compact"}, [2]string{"A0", "C0"}, [2]string{"A2", "C1"}, "track", [2]float64{437, 437}},
	{"Z1", [2]string{"assembly", "compact"}, [2]string{"A0", "C0"}, [2]string{"A10", "C9"}, "road", [2]float64{324, 325}},
	{"Z2", [2]string{"assembly", "compact"}, [2]string{"A0", "C0"}, [2]string{"A3", "C4"}, "track", [2]float64{436, 438}},
}

// ledger is the six stocks the corridor plans count.
type ledger [6]float64 // camp raw, town raw, then supply of town, depot, outpost, crossing

func (l ledger) sum() (n float64) {
	for _, v := range l {
		n += v
	}
	return n
}

// corridor is a relay in a world in which nothing else moves.
type corridor struct {
	relay
	t                             *testing.T
	r                             *trace
	camp, town, depot, post, last int
	jobs                          map[int64]bool
	moved                         int
}

// corridors is a world with these relays set up: their five places theirs, the opening
// stocks, no losses by chance.
func corridors(t *testing.T, run string, which ...relay) []*corridor {
	t.Helper()
	w := planet(t, 1)
	w.Rules.Truck.Risk = 0
	var cs []*corridor
	for _, y := range which {
		c := &corridor{relay: y, t: t, jobs: map[int64]bool{},
			camp: at(t, w, y.camp), town: at(t, w, y.town), depot: at(t, w, y.depot), post: at(t, w, y.post), last: at(t, w, y.front)}
		for _, p := range []int{c.camp, c.town, c.depot, c.post, c.last} {
			w.Places[p].Owner, w.Places[p].By, w.Places[p].Bar = y.faction, y.faction, 100
		}
		w.Places[c.camp].Stock[Raw], w.Places[c.town].Stock = 20, [2]float64{90, 0}
		w.Places[c.depot].Stock[Supply], w.Places[c.post].Stock[Supply], w.Places[c.last].Stock[Supply] = 190, 39, 30
		cs = append(cs, c)
	}
	w.connect()
	r := newTrace(t, w, run, 1)
	for _, c := range cs {
		c.r = r
		for _, p := range []int{c.camp, c.town, c.depot, c.post, c.last} {
			if w.Cut(p) {
				t.Fatalf("%s is cut off", w.Places[p].ID)
			}
		}
	}
	r.snapshot()
	return cs
}

func (c *corridor) now() ledger {
	p := c.r.w.Places
	return ledger{p[c.camp].Stock[Raw], p[c.town].Stock[Raw], p[c.town].Stock[Supply], p[c.depot].Stock[Supply], p[c.post].Stock[Supply], p[c.last].Stock[Supply]}
}

func (c *corridor) is(when string, want ledger) {
	c.t.Helper()
	have := c.now()
	for i := range want {
		if math.Abs(have[i]-want[i]) > 1e-7 {
			c.t.Fatalf("%s, %s: %v, not %v", c.faction, when, have, want)
		}
	}
}

// haul is one of the four jobs: which stocks it goes between.
type haul struct {
	from, to func(*corridor) int
	good     Good
	out, in  int // columns
}

var hauls = [4]haul{
	{func(c *corridor) int { return c.camp }, func(c *corridor) int { return c.town }, Raw, 0, 1},
	{func(c *corridor) int { return c.town }, func(c *corridor) int { return c.depot }, Supply, 2, 3},
	{func(c *corridor) int { return c.depot }, func(c *corridor) int { return c.post }, Supply, 3, 4},
	{func(c *corridor) int { return c.post }, func(c *corridor) int { return c.last }, Supply, 4, 5},
}

// send is that job at its start: the cases are out of one store and in no other.
func (c *corridor) send(h haul) *Job {
	c.t.Helper()
	w, want := c.r.w, c.now()
	c.r.do(nil, func() { w.send(c.faction, h.from(c), h.to(c), h.good, 20) })
	j := w.Jobs[len(w.Jobs)-1]
	if c.jobs[j.ID] || j.Cases != 20 || j.Faction != c.faction || len(j.Way) != 2 || j.Wait != w.Rules.Truck.Loading || w.coming(h.to(c), h.good) != 20 {
		c.t.Fatalf("%s sends %+v", c.faction, j)
	}
	if l := w.Links[w.Road(j)]; !l.Trucks() {
		c.t.Fatalf("a truck on a %s", l.Kind)
	}
	c.jobs[j.ID] = true
	c.moved += 20
	want[h.out] -= 20
	c.is("at departure", want)
	return j
}

// drive brings all of them there at once, by the normal loading and driving, and looks at every
// second of it. With short it stops before the last one.
func drive(cs []*corridor, h haul, short bool) (jobs []*Job) {
	r := cs[0].r
	w, t := r.w, r.t
	t.Helper()
	const step = 1.0
	var sent []ledger
	var total, left []float64
	half := make([]bool, len(cs))
	for _, c := range cs {
		total = append(total, c.now().sum())
		j := c.send(h)
		jobs, sent = append(jobs, j), append(sent, c.now())
		left = append(left, w.Rules.Truck.Loading+w.Links[w.Road(j)].Length/w.Rules.Truck.Speed)
	}
	for on := true; on; {
		on = false
		w.Now += step
		r.do(nil, func() {
			for i, j := range jobs {
				if left[i] > step {
					w.drive(j, step)
					left[i], on = left[i]-step, true
				}
			}
		})
		for i, c := range cs {
			j := jobs[i]
			if j.Wait > 0 && j.At != 0 {
				t.Fatalf("%s: it drives while it loads: %+v", c.faction, j)
			}
			c.is("on the road", sent[i])
			if sum := c.now().sum() + w.coming(h.to(c), h.good); math.Abs(sum-total[i]) > 1e-7 {
				t.Fatalf("%s: %v cases with the load, %v before", c.faction, sum, total[i])
			}
			half[i] = half[i] || j.At > w.Links[w.Road(j)].Length/2
		}
	}
	if short {
		return jobs
	}
	for i, c := range cs {
		seen := ""
		r.closed = func(e event) {
			if e.job != nil {
				seen += fmt.Sprint(e.job.ID, e.what, e.moved, " ")
			}
		}
		for range 3 { // there with the first of them, and nothing after it
			w.Now += step
			r.do(nil, func() { w.drive(jobs[i], step) })
		}
		r.closed = func(event) {}
		sent[i][h.in] += 20
		c.is("after its arrival", sent[i])
		if seen != fmt.Sprint(jobs[i].ID, "delivered", 20.0, " ") || w.coming(h.to(c), h.good) != 0 || !half[i] {
			t.Fatalf("%s, job %d: %q, half way seen: %v", c.faction, jobs[i].ID, seen, half[i])
		}
	}
	return jobs
}

// halfHour is 30 minutes in the towns, and nowhere else.
func halfHour(cs []*corridor) {
	r := cs[0].r
	for range 60 {
		towns := func(w *War) {
			for _, c := range cs {
				w.work(c.town, 1.0/120)
			}
		}
		r.w.Now += 30
		r.do(towns, func() { towns(r.w) })
	}
}

// M1, M2.1: the ledger of docs/visual/frontier/STILLWATER-, SPINDLE- and REED-GATE-CORRIDOR-OPUS.md,
// each alone and all three in one world, through send and drive. It says nothing about what the
// factions choose to send: TestFrontierBalance does.
func TestSupplyCorridors(t *testing.T) {
	steps := []ledger{
		{20, 0, 90, 190, 39, 30},
		{0, 20, 90, 190, 39, 30},
		{0, 6, 106, 190, 39, 30},
		{0, 6, 86, 210, 39, 30},
		{0, 6, 86, 190, 59, 30},
		{0, 6, 86, 190, 39, 50},
	}
	all := func(cs []*corridor, when string, want ledger) {
		t.Helper()
		sum := 0.0
		for _, c := range cs {
			c.is(when, want)
			sum += c.now().sum()
		}
		if math.Abs(sum-float64(len(cs))*want.sum()) > 1e-7 {
			t.Fatalf("%s: %v cases in all", when, sum)
		}
		cs[0].t.Logf("%-28s %v = %.0f, all %d: %.0f", when, want, want.sum(), len(cs), sum)
	}
	relayed := func(cs []*corridor, last bool) []*Job {
		cs[0].t.Helper()
		all(cs, "opening", steps[0])
		drive(cs, hauls[0], false)
		all(cs, "camp to town", steps[1])
		halfHour(cs)
		all(cs, "town works 30 min", steps[2])
		drive(cs, hauls[1], false)
		all(cs, "town to depot", steps[3])
		drive(cs, hauls[2], false)
		all(cs, "depot to outpost", steps[4])
		return drive(cs, hauls[3], !last)
	}
	sets := map[string][]relay{}
	names := []string{}
	for _, y := range relays {
		names = append(names, y.faction)
		sets[y.faction] = []relay{y}
	}
	names = append(names, "together")
	sets["together"] = relays
	for _, name := range names {
		t.Run(name, func(t *testing.T) {
			cs := corridors(t, "corridor-"+name, sets[name]...)
			relayed(cs, true)
			all(cs, "outpost to crossing", steps[5])
			r := cs[0].r
			ids, moved := map[int64]bool{}, 0
			for _, c := range cs {
				for id := range c.jobs {
					ids[id] = true
				}
				moved += c.moved
			}
			n := float64(len(cs))
			s := r.w.Sums
			if len(ids) != 4*len(cs) || moved != 80*len(cs) || len(r.w.Jobs) != 0 {
				t.Fatalf("%d jobs with %d cases, %d still on the road", len(ids), moved, len(r.w.Jobs))
			}
			if math.Abs(s.Made-6*n) > 1e-7 || math.Abs(s.Used-4*n) > 1e-7 || s.Lost != 0 || s.Home != 0 || s.Bought != 0 || s.Sold != 0 {
				t.Fatalf("sums %+v", s)
			}
			r.snapshot()
			t.Logf("%d jobs, %d case movements, trace %s", len(ids), moved, r.digest())
		})
		t.Run(name+" full", func(t *testing.T) {
			cs := corridors(t, "overflow-"+name, sets[name]...)
			jobs := relayed(cs, false)
			w, r := cs[0].r.w, cs[0].r
			for i, c := range cs {
				n, _ := w.Trade(c.last, Supply, -45, true) // somebody brings it to 75 of 80
				if n != -45 || w.Places[c.last].Stock[Supply] != 75 {
					t.Fatalf("%s: %d brought", c.front, n)
				}
				lost, seen := w.Sums.Lost, ""
				r.closed = func(e event) { seen += fmt.Sprint(e.what, e.why, e.moved, " ") }
				for range 3 {
					r.do(nil, func() { w.drive(jobs[i], 1) })
				}
				r.closed = func(event) {}
				if seen != "delivered5 lostoverflow15 " || w.Places[c.last].Stock[Supply] != 80 || w.Sums.Lost-lost != 15 {
					t.Fatalf("%s: %s, %+v", c.front, seen, w.Sums)
				}
			}
		})
		t.Run(name+" taken", func(t *testing.T) {
			cs := corridors(t, "hostile-"+name, sets[name]...)
			jobs := relayed(cs, false)
			w, r := cs[0].r.w, cs[0].r
			for i, c := range cs {
				seen := ""
				r.closed = func(e event) { seen += fmt.Sprint(e.what, e.why, e.moved, " ") }
				lost := w.Sums.Lost
				r.do(nil, func() { w.Change(c.last, c.rival) })
				if w.Sums.Lost-lost != 15 { // half of the 30 there: the capture's, not the truck's
					t.Fatalf("%s: the capture costs %v", c.front, w.Sums.Lost-lost)
				}
				lost = w.Sums.Lost
				for range 3 {
					r.do(nil, func() { w.drive(jobs[i], 1) })
				}
				r.closed = func(event) {}
				if seen != fmt.Sprintf("takenfrom %s15 statesupplied to short0 losthostile20 ", c.faction) || w.Sums.Lost-lost != 20 || w.Places[c.last].Stock[Supply] != 15 {
					t.Fatalf("%s: %s, %+v", c.front, seen, w.Sums)
				}
			}
		})
	}
}

// The nine crossings on the graph the game is played on: what leads there from each side, and
// that the path between two of them carries a capture and no truck.
func TestCrossings(t *testing.T) {
	w := planet(t, 1)
	if len(w.Places) != 42 || len(w.Links) != 78 {
		t.Errorf("%d places and %d ways", len(w.Places), len(w.Links))
	}
	for _, x := range crossings {
		p := at(t, w, x.id)
		if w.Places[p].Owner != "" || w.Places[p].Kind != "front" {
			t.Errorf("%s is %+v", x.id, w.Places[p])
		}
		for i := range x.sides {
			q := at(t, w, x.last[i])
			l := w.link(q, p, true)
			if w.Places[q].Owner != x.sides[i] || l < 0 || w.Links[l].Kind != x.way || !w.CanTake(p, x.sides[i]) {
				t.Errorf("%s from %s is not a %s of %s", x.id, x.last[i], x.way, x.sides[i])
			}
		}
	}
	for _, x := range [][2]string{{"X1", "X0"}, {"Y1", "Y2"}, {"Z1", "Z0"}} {
		w := planet(t, 1)
		a, b := at(t, w, x[0]), at(t, w, x[1])
		l := w.link(a, b, false)
		if l < 0 || w.Links[l].Trucks() {
			t.Fatalf("%v: %d", x, l)
		}
		// One faction holds the flank and nothing else near the crossing.
		third := map[byte]string{'X': "assembly", 'Y': "compact", 'Z': "league"}[x[0][0]]
		w.Places[b].Owner, w.Places[b].Stock[Supply] = third, 40
		w.connect()
		far, _ := w.ways(b, third)
		if !w.CanTake(a, third) || !w.Cut(b) || !math.IsInf(far[a], 1) {
			t.Errorf("%s from %s: take %v, cut %v, by road %v m", x[0], x[1], w.CanTake(a, third), w.Cut(b), far[a])
		}
		w.Places[a].Owner = third
		if w.connect(); !w.Cut(a) || !math.IsInf(first(w.ways(b, third))[a], 1) {
			t.Errorf("a truck goes from %s to %s by the path", x[1], x[0])
		}
	}
}

func first(far []float64, _ []int) []float64 { return far }
