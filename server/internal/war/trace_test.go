package war

import (
	"crypto/sha256"
	"encoding/csv"
	"fmt"
	"hash"
	"io"
	"math"
	"os"
	"path/filepath"
	"slices"
	"strconv"
	"strings"
	"testing"
)

// trace writes down what happens in a war, seen from outside (docs/FRONTIER-BALANCE.md). It does
// the work of every place a second time on a copy, and then has to explain each case that is
// somewhere else by a truck, a capture or the shuttle. What it cannot explain is an error.
type trace struct {
	t      *testing.T
	w      *War
	run    string
	seed   int64
	seq    int
	start  float64 // all cases there were
	jobs   map[int64]Job
	was    []Place
	sums   Sums
	csv    *csv.Writer
	sum    hash.Hash
	last   string // the last row that was right
	closed func(e event)
	// choose is called with the war as it was when the factions chose what to send, for each of
	// them with the truck it sent, or nil.
	choose func(was *War, faction string, sent *Job)
	stock  [][2]float64 // room for do
	places [2][]Place
}

// event is a row of the trace.
type event struct {
	what, why string
	faction   string
	site      int // -1: none
	job       *Job
	moved     float64 // cases that went in, out or away
}

var traceHead = strings.Split("run,seed,seq,seconds,event,reason,faction,site,owner,cut,raw,supply,holds_raw,holds_supply,job,good,cases,moved,way,leg,at,near", ",")

// outDir is where traces and scorecards go, "" for nowhere.
func outDir() string { return os.Getenv("SA_BALANCE_OUT") }

func newTrace(t *testing.T, w *War, run string, seed int64) *trace {
	t.Helper()
	r := &trace{t: t, w: w, run: run, seed: seed, start: w.All(), jobs: map[int64]Job{}, sum: sha256.New(), closed: func(event) {}}
	r.start -= w.Sums.Made + w.Sums.Sold - w.Sums.Used - w.Sums.Lost - w.Sums.Home - w.Sums.Bought
	out := io.Writer(r.sum)
	if dir := outDir(); dir != "" {
		if err := os.MkdirAll(dir, 0o755); err != nil {
			t.Fatal(err)
		}
		f, err := os.Create(filepath.Join(dir, fmt.Sprintf("trace-%s-%d.csv", run, seed)))
		if err != nil {
			t.Fatal(err)
		}
		t.Cleanup(func() { f.Close() })
		out = io.MultiWriter(out, f)
	}
	r.csv = csv.NewWriter(out)
	r.csv.Write(traceHead)
	w.News = nil
	r.keep()
	return r
}

// digest is the same for two runs in which the same happened.
func (r *trace) digest() string {
	r.csv.Flush()
	if err := r.csv.Error(); err != nil {
		r.t.Fatal(err)
	}
	return fmt.Sprintf("%x", r.sum.Sum(nil))[:16]
}

// keep remembers how it is now.
func (r *trace) keep() {
	r.places[0] = append(r.places[0][:0], r.w.Places...)
	r.was, r.sums = r.places[0], r.w.Sums
	clear(r.jobs)
	for _, j := range r.w.Jobs {
		r.jobs[j.ID] = *j
	}
}

func num(f float64) string { return strconv.FormatFloat(math.Round(f*1000)/1000, 'f', -1, 64) }

func (r *trace) row(e event) {
	r.seq++
	row := []string{r.run, strconv.FormatInt(r.seed, 10), strconv.Itoa(r.seq), num(r.w.Now), e.what, e.why, e.faction}
	if e.site >= 0 {
		p := &r.w.Places[e.site]
		row = append(row, p.ID, p.Owner, strconv.FormatBool(p.cut), num(p.Stock[Raw]), num(p.Stock[Supply]), num(p.kind.HoldsRaw), num(p.kind.HoldsSupply))
	} else {
		row = append(row, "", "", "", "", "", "", "")
	}
	if j := e.job; j != nil {
		var way []string
		for _, p := range j.Way {
			way = append(way, r.w.Places[p].ID)
		}
		good := j.Good.String()
		if j.Squad {
			good = "squad"
		}
		row = append(row, strconv.FormatInt(j.ID, 10), good, strconv.Itoa(j.Cases), num(e.moved), strings.Join(way, "-"), strconv.Itoa(j.Leg), num(j.At), strconv.FormatBool(j.Seen))
	} else {
		row = append(row, "", "", "", num(e.moved), "", "", "", "")
	}
	r.csv.Write(row)
	r.last = strings.Join(row, ",")
	if e.what != "snapshot" {
		r.closed(e)
	}
}

// snapshot is a row for each place.
func (r *trace) snapshot() {
	for i := range r.w.Places {
		r.row(event{what: "snapshot", why: r.w.State(i), faction: r.w.Places[i].Owner, site: i})
	}
}

// step is w.Step(dt), explained.
func (r *trace) step(dt float64) {
	r.t.Helper()
	r.do(func(c *War) {
		for i := range c.Places {
			c.work(i, dt/3600)
		}
	}, func() { r.w.Step(dt) })
}

// do does what may only move cases in ways that have a name. work is what the places
// make and use in it, done to a copy.
func (r *trace) do(work func(*War), f func()) {
	r.t.Helper()
	w := r.w
	r.keep()
	r.places[1] = append(r.places[1][:0], w.Places...)
	c := &War{Rules: w.Rules, Places: r.places[1], Links: w.Links, Sums: w.Sums}
	if work != nil {
		work(c)
	}
	wrecks, turn := len(w.Wrecks), w.NextTrucks
	f()
	news := w.News
	w.News = nil

	// What the places made and used, then what came in, in the order in which it did.
	stock := make([][2]float64, len(w.Places))
	owner := make([]string, len(w.Places))
	cut := make([]bool, len(w.Places))
	for i := range c.Places {
		stock[i], owner[i], cut[i] = c.Places[i].Stock, r.was[i].Owner, r.was[i].cut
	}
	now := map[int64]bool{}
	for _, j := range w.Jobs {
		now[j.ID] = true
		if was, ok := r.jobs[j.ID]; ok {
			switch {
			case !slices.Equal(was.Way, j.Way):
				r.row(event{"rerouted", "way lost", j.Faction, j.To(), j, 0})
			case was.Leg != j.Leg:
				r.row(event{"passed", "", j.Faction, j.Way[j.Leg], j, 0})
			case was.Wait > 0 && j.Wait == 0:
				r.row(event{"left", "loaded", j.Faction, j.Way[0], j, 0})
			}
		}
	}
	ended := map[int64]bool{}
	end := func(id int64) *Job {
		j, ok := r.jobs[id]
		if !ok || ended[id] || now[id] {
			r.wrong("job %d ended twice, or still drives, or never was", id)
		}
		ended[id] = true
		return &j
	}
	squad := func(to int, f string) *Job {
		for _, j := range r.jobs {
			if j.Squad && !now[j.ID] && !ended[j.ID] && j.To() == to && j.Faction == f {
				return end(j.ID)
			}
		}
		return nil
	}
	lost := 0.0
	for _, n := range news {
		switch n.Kind {
		case "delivered":
			j := end(n.Job)
			room := min(float64(j.Cases), max(0, w.Holds(n.Place, j.Good)-stock[n.Place][j.Good]))
			stock[n.Place][j.Good] += room
			lost += float64(j.Cases) - room
			r.row(event{"delivered", "", n.By, n.Place, j, room})
			if over := float64(j.Cases) - room; over > 0 {
				r.row(event{"lost", "overflow", n.By, n.Place, j, over})
			}
		case "lost":
			j, why := end(n.Job), "no way"
			if slices.ContainsFunc(w.Wrecks[wrecks:], func(o *Job) bool { return o.ID == j.ID }) {
				why = "attacked"
			} else if owner[n.Place] != n.By {
				why = "hostile"
			}
			lost += float64(j.Cases)
			r.row(event{"lost", why, n.By, n.Place, j, float64(j.Cases)})
		case "taken":
			s := &stock[n.Place]
			gone := 0.0
			for g := range s {
				keep := math.Floor(s[g] * w.Rules.Capture.Stock)
				gone += s[g] - keep
				s[g] = keep
			}
			lost += gone
			from := owner[n.Place]
			owner[n.Place] = n.By
			r.row(event{"taken", "from " + from, n.By, n.Place, squad(n.Place, n.By), gone})
		case "attacked":
			if j := squad(n.Place, n.From); j != nil {
				r.row(event{"repelled", "garrison", n.From, n.Place, j, 0})
			}
		}
	}
	for _, id := range sorted(r.jobs) {
		if j := r.jobs[id]; !now[id] && !ended[id] {
			if !j.Squad {
				r.wrong("job %d is gone and nobody said how", id)
			}
			r.row(event{"void", "nothing to take", j.Faction, j.To(), &j, 0})
		}
	}
	if r.choose != nil && w.NextTrucks != turn {
		r.chosen(stock)
	}
	for _, j := range w.Jobs {
		if _, ok := r.jobs[j.ID]; ok {
			continue
		}
		if j.Squad {
			r.row(event{"attack", "", j.Faction, j.To(), j, 0})
			continue
		}
		stock[j.Way[0]][j.Good] -= float64(j.Cases)
		why := "short"
		if j.Good == Raw {
			why = "raw to " + w.Places[j.To()].Kind
		}
		r.row(event{"sent", why, j.Faction, j.Way[0], j, float64(j.Cases)})
	}
	for i := range w.Places {
		p := &w.Places[i]
		if home := stock[i][Raw] - p.Stock[Raw]; p.Kind == "capital" && w.Sums.Home > r.sums.Home && home > .5 {
			stock[i][Raw] -= home
			r.row(event{"shuttled", "", p.Owner, i, nil, home})
		}
		if p.cut != cut[i] {
			what := "connected"
			if p.cut {
				what = "cut"
			}
			r.row(event{what, "", p.Owner, i, nil, 0})
		}
		if was, is := stateOf(w, r.was[i]), w.State(i); was != is && was != "" {
			r.row(event{"state", was + " to " + is, p.Owner, i, nil, 0})
		}
		for g := range stock[i] {
			if d := p.Stock[g] - stock[i][g]; math.Abs(d) > 1e-7 {
				r.wrong("%s has %.9f %s more than the trace explains", p.ID, d, Good(g))
			}
		}
	}
	if d := w.Sums.Lost - r.sums.Lost - lost; math.Abs(d) > 1e-7 {
		r.wrong("%.9f more cases were lost than the trace explains", d)
	}
	if d := w.Sums.Made - c.Sums.Made + c.Sums.Used - w.Sums.Used; math.Abs(d) > 1e-7 {
		r.wrong("%.9f cases more were made than the places can make", d)
	}
	if err := unwhole(w, r.start); err != nil {
		r.wrong("%v", err)
	}
}

// chosen shows choose what the factions had before them: every store and truck before the first
// of this minute's left.
func (r *trace) chosen(stock [][2]float64) {
	was := &War{Rules: r.w.Rules, Places: slices.Clone(r.w.Places), Links: r.w.Links, Now: r.w.Now}
	for i := range was.Places {
		was.Places[i].Stock = stock[i]
	}
	sent := map[string]*Job{}
	for _, j := range r.w.Jobs {
		if _, ok := r.jobs[j.ID]; ok {
			was.Jobs = append(was.Jobs, j)
		} else if !j.Squad {
			sent[j.Faction] = j
		}
	}
	for _, f := range r.w.Rules.Factions {
		r.choose(was, f, sent[f])
	}
}

func stateOf(w *War, p Place) string {
	c := War{Rules: w.Rules, Places: []Place{p}}
	return c.State(0)
}

func sorted(m map[int64]Job) (ids []int64) {
	for id := range m {
		ids = append(ids, id)
	}
	slices.Sort(ids)
	return ids
}

// wrong ends the test with what somebody needs to see it again.
func (r *trace) wrong(format string, a ...any) {
	r.t.Helper()
	r.t.Fatalf("run %s, seed %d, at %.1f s: %s\nthe last row that was right: %s", r.run, r.seed, r.w.Now, fmt.Sprintf(format, a...), r.last)
}
