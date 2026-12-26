package war

import (
	"encoding/csv"
	"fmt"
	"os"
	"path/filepath"
	"slices"
	"strconv"
	"strings"
	"testing"
)

// windows are the parts of a day that are counted apart: the land grab, and what comes of it.
var windows = []struct {
	name string
	to   float64 // s
}{{"hour 1", 3600}, {"hours 2-24", 24 * 3600}}

func window(now float64) int {
	return slices.IndexFunc(windows, func(w struct {
		name string
		to   float64
	}) bool {
		return now <= w.to
	})
}

// cell is a line of the scorecard: so much of so much.
type cell struct {
	window                 int
	faction, measure, site string
}

type share struct{ value, of float64 }

// score counts one run.
type score struct {
	r      *trace
	home   []string // whose each place was at the start
	cells  map[cell]*share
	sent   map[string]float64 // when each faction last sent a truck
	digest string
	time   [2]map[string]*tally // by window and faction: seconds, into cells at the end
	waits  map[wait]string      // why a place waits, as last written
	dry    []spell              // how long outposts and crossings were short at a stretch
	flow   []float64            // cases that trucks took from and brought to each place
}

func (s *score) add(faction, measure string, site int, value, of float64) {
	id := ""
	if site >= 0 {
		id = s.r.w.Places[site].ID
	}
	c := cell{window(s.r.w.Now), faction, measure, id}
	if s.cells[c] == nil {
		s.cells[c] = new(share)
	}
	s.cells[c].value += value
	s.cells[c].of += of
}

func b2f(b bool) float64 {
	if b {
		return 1
	}
	return 0
}

// tally is what is counted at every step, for each place.
type tally struct {
	held, unready, out, cut, lost []float64 // unready, out and cut also behind the front
	trucks                        float64
}

// pass counts dt seconds of how it is now.
func (s *score) pass(dt float64) {
	w, win := s.r.w, window(s.r.w.Now)
	if s.time[win] == nil {
		s.time[win] = map[string]*tally{}
		for _, f := range append([]string{""}, w.Rules.Factions...) {
			n := len(w.Places)
			s.time[win][f] = &tally{make([]float64, n), make([]float64, n), make([]float64, n), make([]float64, n), make([]float64, n), 0}
		}
	}
	for i := range w.Places {
		p := &w.Places[i]
		s.dry[i].pass(p.Owner != "" && w.State(i) != "supplied", dt)
		v := s.time[win][p.Owner]
		v.held[i] += dt
		if p.Owner != "" {
			if state := w.State(i); state != "supplied" {
				v.unready[i] += dt
				v.out[i] += dt * b2f(state == "out")
			}
			v.cut[i] += dt * b2f(p.cut)
		}
		if s.home[i] != "" && s.home[i] != p.Owner {
			s.time[win][s.home[i]].lost[i] += dt
		}
	}
	for _, f := range w.Rules.Factions {
		n := 0
		for _, j := range w.Jobs {
			if j.Faction == f && !j.Squad {
				n++
			}
		}
		if n > w.Rules.Truck.Most {
			s.r.wrong("%s has %d trucks on the road", f, n)
		}
		s.time[win][f].trucks += dt * float64(n)
	}
}

// settle puts the seconds of a window, which was so long, into the cells.
func (s *score) settle(win int, long float64) {
	w := s.r.w
	put := func(f, measure string, site int, value, of float64) {
		c := cell{win, f, measure, ""}
		if site >= 0 {
			c.site = w.Places[site].ID
		}
		s.cells[c] = &share{value, of}
	}
	for f, v := range s.time[win] {
		for i := range w.Places {
			if !w.Places[i].kind.Falls {
				if f != "" {
					put(f, "rear not ready", i, v.unready[i], v.held[i])
					put(f, "rear out", i, v.out[i], v.held[i])
				}
				continue
			}
			put(f, "held", i, v.held[i], long)
			if f != "" {
				put(f, "not ready", i, v.unready[i], v.held[i])
				put(f, "out", i, v.out[i], v.held[i])
				put(f, "cut", i, v.cut[i], v.held[i])
			}
			if f != "" && s.home[i] == f {
				put(f, "lost ground", i, v.lost[i], long)
			}
		}
		if f != "" {
			put(f, "trucks", -1, v.trucks, long*float64(w.Rules.Truck.Most))
		}
	}
}

func (s *score) event(e event) {
	w := s.r.w
	switch e.what {
	case "sent":
		if last, ok := s.sent[e.faction]; ok && w.Now-last < w.Rules.Truck.Every-1e-6 {
			s.r.wrong("%s sends a second truck after %.0f s", e.faction, w.Now-last)
		}
		s.sent[e.faction] = w.Now
		for i, p := range e.job.Way {
			if w.Places[p].Owner != e.faction || i > 0 && w.link(e.job.Way[i-1], p, true) < 0 {
				s.r.wrong("job %d has no way", e.job.ID)
			}
		}
		s.flow[e.site] += e.moved
		s.add(e.faction, "sent "+e.job.Good.String(), e.job.To(), e.moved, 1)
	case "delivered":
		s.flow[e.site] += e.moved
		s.add(e.faction, "accepted", e.site, e.moved, float64(e.job.Cases))
	case "lost":
		if e.why == "overflow" {
			s.add(e.faction, "lost by overflow", e.site, e.moved, 1)
			break
		}
		s.add(e.faction, "accepted", e.site, 0, float64(e.job.Cases))
		s.add(e.faction, "lost by "+e.why, e.site, e.moved, 1)
	case "taken":
		s.add(e.faction, "attacks won", e.site, 1, 1)
	case "repelled", "void":
		s.add(e.faction, "attacks won", e.site, 0, 1)
	case "state":
		if strings.HasSuffix(e.why, "to out") {
			s.add(e.faction, "times out", e.site, 1, 1)
		}
	case "shuttled":
		s.add(e.faction, "shuttled home", e.site, e.moved, 1)
	}
}

// day is a world without players for hours, from its first second.
func day(t *testing.T, run string, seed int64, hours float64, prepare func(*War)) *score {
	t.Helper()
	return play(t, run, seed, hours, prepare, nil)
}

// play is day with somebody who does something: then is called after every step.
func play(t *testing.T, run string, seed int64, hours float64, prepare func(*War), then func(*score)) *score {
	t.Helper()
	w := planet(t, seed)
	if prepare != nil {
		prepare(w)
		w.connect()
	}
	r := newTrace(t, w, run, seed)
	s := &score{r: r, cells: map[cell]*share{}, sent: map[string]float64{}, waits: map[wait]string{},
		dry: make([]spell, len(w.Places)), flow: make([]float64, len(w.Places))}
	for _, p := range w.Places {
		s.home = append(s.home, p.Owner)
	}
	r.closed, r.choose = s.event, s.chose
	r.snapshot()
	const dt = 5.0
	steps := int(hours * 3600 / dt)
	for i := range steps {
		r.step(dt)
		if then != nil {
			then(s)
		}
		s.pass(dt)
		if (i+1)%int(60/dt) == 0 {
			r.snapshot()
		}
		if i+1 == int(windows[0].to/dt) || i+1 == steps {
			win := window(w.Now)
			s.settle(win, w.Now-float64(win)*windows[0].to)
			for _, j := range w.Jobs {
				if !j.Squad {
					s.add(j.Faction, "on the road at the end", -1, float64(j.Cases), 1)
				}
			}
			for i, p := range w.Places {
				s.add(p.Owner, "places at the end", i, 1, 1)
			}
		}
	}
	for i, p := range w.Places {
		if then == nil && !p.kind.Falls && p.Owner != s.home[i] {
			t.Errorf("seed %d: %s went to %q without a player", seed, p.ID, p.Owner)
		}
	}
	s.digest = r.digest()
	return s
}

// seeds is SA_BALANCE_SEEDS, as 0-29 or 4 or 1,7; without it the six of TestDays.
func seeds(t *testing.T) (out []int64) {
	t.Helper()
	want := os.Getenv("SA_BALANCE_SEEDS")
	if want == "" {
		want = "0-5"
	}
	for part := range strings.SplitSeq(want, ",") {
		a, b, ok := strings.Cut(part, "-")
		if !ok {
			b = a
		}
		from, err := strconv.ParseInt(a, 10, 64)
		to, err2 := strconv.ParseInt(b, 10, 64)
		if err != nil || err2 != nil || to < from {
			t.Fatalf("SA_BALANCE_SEEDS=%s", want)
		}
		for s := from; s <= to; s++ {
			out = append(out, s)
		}
	}
	return out
}

// sum is all of a measure of a faction in a window, at these sites or, without any, at all.
func (s *score) sum(win int, faction, measure string, sites ...string) (v share) {
	for c, x := range s.cells {
		if c.window == win && c.faction == faction && c.measure == measure && (len(sites) == 0 || slices.Contains(sites, c.site)) {
			v.value += x.value
			v.of += x.of
		}
	}
	return v
}

// over is a column of the report: the mean of the runs, and the lowest and highest.
func over(runs []*score, f func(*score) share, percent bool) string {
	var xs []float64
	for _, s := range runs {
		v := f(s)
		if !percent {
			xs = append(xs, v.value)
		} else if v.of > 0 {
			xs = append(xs, 100*v.value/v.of)
		}
	}
	if len(xs) == 0 {
		return "none"
	}
	mean := 0.0
	for _, x := range xs {
		mean += x / float64(len(xs))
	}
	return fmt.Sprintf("%.1f (%.1f to %.1f)", mean, slices.Min(xs), slices.Max(xs))
}

// report is the scorecard of runs of the same kind, as tables for a pull request.
func report(runs []*score) string {
	b := new(strings.Builder)
	factions := runs[0].r.w.Rules.Factions
	for win, w := range windows {
		fmt.Fprintf(b, "\n%s, %d seeds: mean (lowest to highest)\n\n| | %s |\n|---|---|---|---|\n", w.name, len(runs), strings.Join(factions, " | "))
		for _, m := range []struct {
			name, measure string
			percent       bool
		}{
			{"places at the end", "places at the end", false},
			{"outposts and crossings held, of time %", "held", true},
			{"of these short or out %", "not ready", true},
			{"of these out %", "out", true},
			{"of these cut %", "cut", true},
			{"own outposts lost, of time %", "lost ground", true},
			{"places behind them short or out %", "rear not ready", true},
			{"places behind them out %", "rear out", true},
			{"trucks in use %", "trucks", true},
			{"supply sent, cases", "sent supply", false},
			{"raw sent, cases", "sent raw", false},
			{"cases accepted, of loads ended %", "accepted", true},
			{"cases accepted", "accepted", false},
			{"lost by attack, cases", "lost by attacked", false},
			{"lost in enemy hands, cases", "lost by hostile", false},
			{"lost by overflow, cases", "lost by overflow", false},
			{"on the road at the end, cases", "on the road at the end", false},
			{"shuttled home, cases", "shuttled home", false},
			{"attacks won %", "attacks won", true},
			{"attacks won", "attacks won", false},
		} {
			fmt.Fprintf(b, "| %s |", m.name)
			for _, f := range factions {
				fmt.Fprintf(b, " %s |", over(runs, func(s *score) share { return s.sum(win, f, m.measure) }, m.percent))
			}
			b.WriteString("\n")
		}
		fmt.Fprintf(b, "\n| Crossing, held, of time %% | first side | second side | third | nobody |\n|---|---|---|---|---|\n")
		for _, x := range crossings {
			third := factions[slices.IndexFunc(factions, func(f string) bool { return !slices.Contains(x.sides[:], f) })]
			fmt.Fprintf(b, "| %s, %s / %s |", x.id, x.sides[0], x.sides[1])
			for _, f := range []string{x.sides[0], x.sides[1], third, ""} {
				fmt.Fprintf(b, " %s |", over(runs, func(s *score) share { return s.sum(win, f, "held", x.id) }, true))
			}
			b.WriteString("\n")
		}
	}
	return b.String()
}

// save writes the scorecard of runs, a line for each measure of each, to SA_BALANCE_OUT.
func save(t *testing.T, name string, runs []*score) {
	t.Helper()
	dir := outDir()
	if dir == "" {
		return
	}
	f, err := os.Create(filepath.Join(dir, "scorecard-"+name+".csv"))
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	out := csv.NewWriter(f)
	out.Write(strings.Split("run,seed,window,faction,measure,site,value,of", ","))
	for _, s := range runs {
		var rows [][]string
		for c, x := range s.cells {
			rows = append(rows, []string{s.r.run, strconv.FormatInt(s.r.seed, 10), windows[c.window].name, c.faction, c.measure, c.site, num(x.value), num(x.of)})
		}
		slices.SortFunc(rows, func(a, b []string) int { return slices.Compare(a, b) })
		out.WriteAll(rows)
	}
	if err := out.Error(); err != nil {
		t.Fatal(err)
	}
}

// M1: a day without players for some seeds, every case of it explained, and the scorecard. It
// fails when cases appear or go without a reason, when a truck breaks the rules, or when the
// same seed gives another day. It does not judge the balance: docs/FRONTIER-BALANCE.md does.
func TestFrontierBalance(t *testing.T) {
	hours := 24.0
	if v := os.Getenv("SA_BALANCE_HOURS"); v != "" {
		var err error
		if hours, err = strconv.ParseFloat(v, 64); err != nil || hours <= 1 {
			t.Fatalf("SA_BALANCE_HOURS=%s", v)
		}
		was := windows[1]
		windows[1].name, windows[1].to = "hours 2-"+v, hours*3600
		defer func() { windows[1] = was }()
	}
	var runs []*score
	for _, seed := range seeds(t) {
		s := day(t, "empty", seed, hours, nil)
		runs = append(runs, s)
		t.Logf("seed %d: trace %s, %d rows, ends %s", seed, s.digest, s.r.seq, fronts(s.r.w))
		held := map[string]int{}
		for _, p := range s.r.w.Places {
			held[p.Owner]++
		}
		few, many := len(s.r.w.Places), 0
		for _, f := range s.r.w.Rules.Factions {
			few, many = min(few, held[f]), max(many, held[f])
		}
		if many-few > 1 {
			t.Errorf("seed %d: without a player the factions end with %v places", seed, held)
		}
	}
	if again := day(t, "empty", runs[0].r.seed, hours, nil); again.digest != runs[0].digest {
		t.Errorf("seed %d is %s the first time and %s the second", again.r.seed, runs[0].digest, again.digest)
	}
	save(t, "empty", runs)
	t.Log(report(runs))
	t.Log(card(runs))
	t.Log(queues(runs))
}

// fronts is who holds the outposts and crossings.
func fronts(w *War) string {
	var out []string
	for _, p := range w.Places {
		if p.kind.Falls {
			out = append(out, p.ID+":"+p.Owner)
		}
	}
	return strings.Join(out, " ")
}
