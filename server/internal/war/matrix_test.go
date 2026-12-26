package war

import (
	"encoding/csv"
	"fmt"
	"math"
	"os"
	"path/filepath"
	"slices"
	"strconv"
	"strings"
	"testing"
)

// finding is one number of a scenario. Never is a thing that did not come before the time was up.
type finding struct {
	scenario, variant string
	seed              int64
	who, measure      string
	value             float64
}

var never = math.NaN()

type findings []finding

func (fs *findings) add(scenario, variant string, seed int64, who, measure string, value float64) {
	*fs = append(*fs, finding{scenario, variant, seed, who, measure, value})
}

// log prints them as a table: a row for each variant and who, a column for each measure; the mean of the
// seeds, with the lowest and highest where they differ, and how many never came.
func (fs findings) log(t *testing.T, title string) {
	t.Helper()
	var measures []string
	type key struct{ variant, who string }
	var rows []key
	seeds := map[int64]bool{}
	for _, f := range fs {
		if !slices.Contains(measures, f.measure) {
			measures = append(measures, f.measure)
		}
		if k := (key{f.variant, f.who}); !slices.Contains(rows, k) {
			rows = append(rows, k)
		}
		seeds[f.seed] = true
	}
	b := new(strings.Builder)
	fmt.Fprintf(b, "\n%s; seeds: %d\n\n| | | %s |\n|---|---|%s\n", title, len(seeds), strings.Join(measures, " | "), strings.Repeat("---|", len(measures)))
	for _, k := range rows {
		fmt.Fprintf(b, "| %s | %s |", k.variant, k.who)
		for _, m := range measures {
			var xs []float64
			n, none := 0, 0
			for _, f := range fs {
				if f.variant == k.variant && f.who == k.who && f.measure == m {
					if n++; math.IsNaN(f.value) {
						none++
					} else {
						xs = append(xs, f.value)
					}
				}
			}
			switch {
			case n == 0:
				b.WriteString(" – |")
				continue
			case len(xs) == 0:
				b.WriteString(" never |")
				continue
			}
			lo, hi := slices.Min(xs), slices.Max(xs)
			fmt.Fprintf(b, " %s", short(mean(xs)))
			if hi-lo > .05 {
				fmt.Fprintf(b, " (%s to %s)", short(lo), short(hi))
			}
			if none > 0 {
				fmt.Fprintf(b, ", never in %d of %d", none, n)
			}
			b.WriteString(" |")
		}
		b.WriteString("\n")
	}
	t.Log(b.String())
}

func short(f float64) string { return strconv.FormatFloat(math.Round(f*10)/10, 'f', -1, 64) }

func mean(xs []float64) (m float64) {
	for _, x := range xs {
		m += x / float64(len(xs))
	}
	return m
}

func (fs findings) save(t *testing.T) {
	t.Helper()
	dir := outDir()
	if dir == "" {
		return
	}
	f, err := os.Create(filepath.Join(dir, "matrix.csv"))
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	out := csv.NewWriter(f)
	out.Write(strings.Split("scenario,variant,seed,who,measure,value", ","))
	for _, x := range fs {
		v := num(x.value)
		if math.IsNaN(x.value) {
			v = "never"
		}
		out.Write([]string{x.scenario, x.variant, strconv.FormatInt(x.seed, 10), x.who, x.measure, v})
	}
	if out.Flush(); out.Error() != nil {
		t.Fatal(out.Error())
	}
}

// front is what a faction has at its two borders: the main crossing, and the outpost and depot before it.
type front struct{ crossing, post, depot string }

var mains = map[string][2]front{
	"compact":  {{"X1", "C10", "C6"}, {"Z1", "C9", "C5"}},
	"league":   {{"X1", "L9", "L5"}, {"Y1", "L10", "L6"}},
	"assembly": {{"Y1", "A9", "A5"}, {"Z1", "A10", "A6"}},
}

func give(w *War, f string, ids ...string) {
	for _, id := range ids {
		p := &w.Places[w.Find(id)]
		p.Owner, p.By, p.Bar = f, f, 100
		if f == "" {
			p.Bar = 0
		}
	}
}

func stock(w *War, id string, cases float64) { w.Places[w.Find(id)].Stock[Supply] = cases }

// quietly is without attacks and losses by chance: a controlled run.
func quietly(w *War) { w.NextAttack, w.Rules.Truck.Risk = math.Inf(1), 0 }

// use is somebody who asks a place of theirs for something, as the server lets them: a respawn (1) or a
// vehicle (10). It says whether they got it.
func (s *score) use(id, what string) bool {
	w := s.r.w
	p := w.Find(id)
	n, may := 1.0, !w.Cut(p) && w.State(p) != "out"
	if what == "draw" {
		n, may = 10, w.State(p) == "supplied"
	}
	if may = may && w.Places[p].Owner != "" && w.Take(p, n); !may {
		n = 0
	}
	why := "refused"
	if may {
		why = "given"
	}
	s.r.row(event{what, why, w.Places[p].Owner, p, nil, n})
	return may
}

// could is use without doing it.
func could(w *War, id, what string) bool {
	p := w.Find(id)
	if what == "draw" {
		return w.State(p) == "supplied"
	}
	return !w.Cut(p) && w.State(p) != "out"
}

// clock keeps the first time, in minutes, at which each thing was so.
type clock map[string]float64

func (c clock) when(what string, now float64, is bool) {
	if _, ok := c[what]; is && !ok {
		c[what] = now / 60
	}
}

func (c clock) at(what string) float64 {
	if v, ok := c[what]; ok {
		return v
	}
	return never
}

// spell is the longest time without a break that something was so.
type spell struct{ now, most float64 }

func (s *spell) pass(is bool, dt float64) {
	if s.now += dt; !is {
		s.now = 0
	}
	s.most = max(s.most, s.now)
}

func supply(w *War, id string) float64 { return w.Places[w.Find(id)].Stock[Supply] }

// approaches is how far freight goes to each crossing from both capitals, on the ways the war has.
func approaches(t *testing.T) (fs findings) {
	for _, x := range crossings {
		for i, f := range x.sides {
			w := planet(t, 1)
			give(w, f, x.id)
			from, to := w.Find(x.homes[i]), w.Find(x.id)
			_, before := w.ways(from, f)
			way := wayTo(before, to)
			// A real truck of the war, loaded and driven, with nobody near and nothing in its way.
			quietly(w)
			j := &Job{ID: 1, Faction: f, Good: Supply, Cases: 20, Way: way, Wait: w.Rules.Truck.Loading}
			w.Jobs = []*Job{j}
			took := 0.0
			for ; len(w.Jobs) > 0; took++ {
				w.drive(j, 1)
			}
			roads := 0.0
			for k := range way[1:] {
				roads += w.Links[w.link(way[k], way[k+1], true)].Length
			}
			who := fmt.Sprintf("%s from %s", x.id, x.homes[i])
			fs.add("approach", "", 0, who, "road m", roads)
			fs.add("approach", "", 0, who, "driving s", took-w.Rules.Truck.Loading)
			fs.add("approach", "", 0, who, "through places s", took-w.Rules.Truck.Loading-roads/w.Rules.Truck.Speed)
			fs.add("approach", "", 0, who, "design s", x.design[i])
		}
	}
	return fs
}

// split is both main crossings of a faction short at once, against each of them alone.
func split(t *testing.T) (fs findings) {
	for _, f := range planet(t, 1).Rules.Factions {
		m := mains[f]
		for _, v := range []struct {
			name string
			have [2]float64
		}{{"19 and 19", [2]float64{19, 19}}, {"18 and 19", [2]float64{18, 19}}, {"19 and 18", [2]float64{19, 18}}, {"only the first", [2]float64{19, 48}}, {"only the second", [2]float64{48, 19}}} {
			c, dry := clock{}, [2]float64{}
			play(t, "split-"+f+"-"+strings.ReplaceAll(v.name, " ", "-"), 1, 1, func(w *War) {
				quietly(w)
				give(w, f, m[0].crossing, m[1].crossing)
				for i := range m {
					stock(w, m[i].crossing, v.have[i])
					stock(w, m[i].depot, 240)
				}
			}, func(s *score) {
				w := s.r.w
				for i, x := range m {
					p := w.Find(x.crossing)
					c.when("sent"+x.crossing, w.Now, w.coming(p, Supply) > 0)
					c.when("got"+x.crossing, w.Now, w.State(p) == "supplied")
					c.when("half"+x.crossing, w.Now, w.Places[p].Stock[Supply] >= 40)
					dry[i] += 5 * b2f(w.State(p) != "supplied") / 60
				}
			})
			for i, x := range m {
				if v.have[i] == 48 {
					continue
				}
				who := f + " " + x.crossing
				fs.add("split", v.name, 1, who, "truck leaves min", c.at("sent"+x.crossing))
				fs.add("split", v.name, 1, who, "supplied again min", c.at("got"+x.crossing))
				fs.add("split", v.name, 1, who, "half full min", c.at("half"+x.crossing))
				fs.add("split", v.name, 1, who, "short min", dry[i])
			}
		}
	}
	return fs
}

// pressure is the same demand at both outposts of everybody, at 15, 30 and 45 minutes, against the
// same day without it.
func pressure(t *testing.T, seeds []int64) (fs findings) {
	for _, seed := range seeds {
		for _, wave := range []int{0, 1, 3} { // draws at each outpost each time
			variant := fmt.Sprintf("%d draws", wave)
			asked, got := map[string]float64{}, map[string]float64{}
			s := play(t, fmt.Sprintf("pressure-%d", wave), seed, 1.5, func(w *War) {
				give(w, "compact", "X1")
				give(w, "league", "Y1")
				give(w, "assembly", "Z1")
				for _, x := range []string{"X1", "Y1", "Z1"} {
					stock(w, x, 48)
				}
			}, func(s *score) {
				if m := s.r.w.Now / 60; m != 15 && m != 30 && m != 45 {
					return
				}
				for f, m := range mains {
					for _, x := range m {
						for range wave {
							asked[f]++
							got[f] += b2f(s.use(x.post, "draw"))
						}
					}
				}
			})
			for _, f := range s.r.w.Rules.Factions {
				in, dry := 0.0, 0.0
				for win := range windows {
					in += s.sum(win, f, "sent supply", mains[f][0].post, mains[f][1].post).value
					dry += s.sum(win, f, "not ready").value
				}
				fs.add("pressure", variant, seed, f, "asked", asked[f])
				fs.add("pressure", variant, seed, f, "refused", asked[f]-got[f])
				fs.add("pressure", variant, seed, f, "sent to the outposts", in)
				fs.add("pressure", variant, seed, f, "outposts and crossings short, min in all", dry/60)
				for _, x := range [][2]string{{"compact", "X1"}, {"league", "Y1"}, {"assembly", "Z1"}} {
					if x[0] == f {
						fs.add("pressure", variant, seed, f, "the crossing at the end", supply(s.r.w, x[1]))
					}
				}
			}
		}
	}
	return fs
}

// isolation is an outpost that loses its depot, then every way, and gets the depot back after 126 minutes.
func isolation(t *testing.T, seeds []int64) (fs findings) {
	third := map[string]string{"compact": "C3", "league": "L3", "assembly": "A3"} // the other town beside it
	for _, y := range relays {                                                    // the depot alone: there are ways round
		var before, after float64
		c := clock{}
		play(t, "depot-"+y.faction, 1, 1, func(w *War) {
			quietly(w)
			give(w, y.faction, y.front)
			stock(w, y.front, 48)
			stock(w, y.post, 21)
			before = reach(w, w.Find(y.home), y.faction)[w.Find(y.post)]
			give(w, "", y.depot)
			w.connect()
			after = reach(w, w.Find(y.home), y.faction)[w.Find(y.post)]
		}, func(s *score) {
			c.when("got", s.r.w.Now, supply(s.r.w, y.post) >= 30)
			if s.r.w.Cut(s.r.w.Find(y.post)) {
				s.r.wrong("%s is cut off, and there are ways round", y.post)
			}
		})
		fs.add("depot lost", "", 1, y.post, "road from the capital before, m", before)
		fs.add("depot lost", "", 1, y.post, "after, m", after)
		fs.add("depot lost", "", 1, y.post, "first load min", c.at("got"))
	}
	const back = 126.0
	sets := [][]relay{{relays[0]}, {relays[1]}, {relays[2]}, relays}
	for _, natural := range []bool{false, true} {
		of := []int64{1}
		if natural {
			of = seeds
		}
		for _, seed := range of {
			for _, set := range sets {
				variant := "alone"
				if len(set) > 1 {
					variant = "all three at once"
				}
				if natural {
					variant += ", with attacks and losses"
				}
				clocks, dry := map[string]clock{}, map[string]*spell{}
				var at12, at126 = map[string]float64{}, map[string]float64{}
				play(t, fmt.Sprintf("isolation-%d-%s-%v", len(set), set[0].faction, natural), seed, 5, func(w *War) {
					if !natural {
						quietly(w)
					}
					for _, y := range set {
						clocks[y.faction], dry[y.faction] = clock{}, new(spell)
						give(w, "", y.depot, y.town, third[y.faction], y.front)
						stock(w, y.post, 21)
					}
				}, func(s *score) {
					w := s.r.w
					for _, y := range set {
						p, c := w.Find(y.post), clocks[y.faction]
						dry[y.faction].pass(w.State(w.Find(mains[y.faction][other(y)].post)) != "supplied", 5)
						if w.Places[p].Owner != y.faction {
							c.when("fell", w.Now, true)
							continue
						}
						if w.Now == 12*60 {
							at12[y.faction] = w.Places[p].Stock[Supply]
						}
						if w.Now <= back*60 && !w.Cut(p) {
							s.r.wrong("%s is not cut off", y.post)
						}
						if w.Now == back*60 {
							at126[y.faction] = w.Places[p].Stock[Supply]
							s.r.do(nil, func() { give(w, y.faction, y.depot); w.connect() })
						}
						if w.Now >= back*60 {
							c.when("joined", w.Now, !w.Cut(p))
							c.when("got", w.Now, w.Places[p].Stock[Supply] >= 10)
							c.when("respawn", w.Now, could(w, y.post, "respawn"))
							c.when("draw", w.Now, could(w, y.post, "draw"))
						}
					}
				})
				for _, y := range set {
					c := clocks[y.faction]
					if !natural && (math.Abs(at12[y.faction]-19) > 1e-6 || math.Abs(at126[y.faction]) > 1e-6) {
						t.Errorf("%s has %v after 12 min and %v after 126", y.post, at12[y.faction], at126[y.faction])
					}
					for _, m := range [][2]string{{"joined", "connected after min"}, {"got", "first load after min"}, {"respawn", "first respawn after min"}, {"draw", "first draw after min"}} {
						fs.add("isolation", variant, seed, y.post, m[1], c.at(m[0])-back)
					}
					fs.add("isolation", variant, seed, y.post, "lost to a squad at min", c.at("fell"))
					fs.add("isolation", variant, seed, y.post, "its other outpost short, min at a stretch", dry[y.faction].most/60)
				}
			}
		}
	}
	return fs
}

// other is which of its faction's mains a relay does not lead to.
func other(y relay) int {
	if mains[y.faction][0].crossing == y.front {
		return 1
	}
	return 0
}

// flank is a main crossing whose roads are blocked for an hour, and one that is lost, and one that is lost
// with the crossing beside it.
func flank(t *testing.T) (fs findings) {
	beside := map[string]string{"X1": "X0", "Y1": "Y2", "Z1": "Z0"}
	for _, y := range relays {
		for _, v := range []string{"blocked for an hour", "lost", "lost with its flank"} {
			c, most, blocked := clock{}, 0, 0.0
			var s *score
			s = play(t, "flank-"+strings.ReplaceAll(v, " ", "-")+"-"+y.front, 1, 2, func(w *War) {
				quietly(w)
				give(w, y.faction, y.front)
				stock(w, y.front, 41)
			}, func(s *score) {
				w, x := s.r.w, s.r.w.Find(y.front)
				on := w.Now >= 600 && w.Now < 4200
				if v == "blocked for an hour" {
					n := 0
					for _, j := range w.Jobs { // what the server does with a truck that stands: it moves it no further
						here := !j.Squad && j.Wait == 0 && j.To() == x && j.Leg+2 == len(j.Way) && j.At > w.Links[w.Road(j)].Length/2
						j.Seen = on && here
						n += int(b2f(j.Seen))
					}
					most, blocked = max(most, n), blocked+5*b2f(n > 0)
					if w.Cut(x) {
						s.r.wrong("a roadblock cuts %s off", y.front)
					}
				} else if w.Now == 600 {
					s.r.do(nil, func() { w.Change(x, y.rival) })
					if v == "lost with its flank" {
						s.r.do(nil, func() { w.Change(w.Find(beside[y.front]), y.rival) })
					}
				}
				c.when("got", w.Now, w.Now > 4200 && w.Places[x].Owner == y.faction && supply(w, y.front) >= 40)
				c.when("short", w.Now, w.Places[x].Owner == y.faction && w.State(x) != "supplied")
			})
			w := s.r.w
			fs.add("flank", v, 1, y.front, "trucks that stand", float64(most))
			fs.add("flank", v, 1, y.front, "short at min", c.at("short"))
			fs.add("flank", v, 1, y.front, "half full again min", c.at("got"))
			if v != "blocked for an hour" {
				fs.add("flank", v, 1, y.front, "may be attacked by who lost it", b2f(w.CanTake(w.Find(y.front), y.faction)))
				ways := 0.0
				for _, l := range w.Places[w.Find(y.front)].links {
					if q := w.Links[l].other(w.Find(y.front)); w.Places[q].Owner == y.faction {
						ways++
					}
				}
				fs.add("flank", v, 1, y.front, "ways there from its own places", ways)
			}
			// From the last outpost to the crossings beside it, for who goes there instead.
			for i, x := range []string{y.front[:1] + "0", y.front[:1] + "2"} {
				w := planet(t, 1)
				give(w, y.faction, x)
				fs.add("flank", v, 1, y.front, fmt.Sprintf("m by road from the outpost to %s", []string{"…0", "…2"}[i]), reach(w, w.Find(y.post), y.faction)[w.Find(x)])
			}
		}
	}
	return fs
}

// comeback is a faction that begins with the main crossings of both its borders.
func comeback(t *testing.T, seeds []int64) (fs findings) {
	for _, f := range planet(t, 1).Rules.Factions {
		for _, seed := range seeds {
			c := clock{}
			share := map[int]float64{}
			s := play(t, "leader-"+f, seed, 24, func(w *War) {
				for _, m := range mains[f] {
					give(w, f, m.crossing)
					stock(w, m.crossing, 48)
				}
			}, func(s *score) {
				w := s.r.w
				for _, m := range mains[f] {
					c.when("lost", w.Now, w.Places[w.Find(m.crossing)].Owner != f)
				}
				if h := w.Now / 3600; h == 1 || h == 6 || h == 24 {
					for i := range crossings {
						share[int(h)] += b2f(w.Places[w.Find(crossings[i].id)].Owner == f)
					}
				}
			})
			fs.add("leader", "", seed, f, "a crossing lost after min", c.at("lost"))
			for _, h := range []int{1, 6, 24} {
				fs.add("leader", "", seed, f, fmt.Sprintf("crossings after %d h, of 9", h), share[h])
			}
			v := s.sum(1, f, "not ready")
			fs.add("leader", "", seed, f, "its places short %", 100*v.value/v.of)
		}
	}
	return fs
}

// M3: the scenarios of docs/visual/frontier/SUPPLY-WAR-MASTER-OPUS.md section 3 that need no buildings and no
// people. Each begins from a fresh world. It fails on a case that nothing explains, on a truck that breaks the
// rules, and on a cut that is none; what it finds of the balance it prints.
func TestFrontierMatrix(t *testing.T) {
	all := seeds(t)
	days := all
	if os.Getenv("SA_BALANCE_SEEDS") == "" {
		days = all[:1] // 24 hours each
	}
	var fs findings
	for _, s := range []struct {
		name string
		run  func(t *testing.T) findings
	}{
		{"How far freight goes from each capital to each crossing", approaches},
		{"Both main crossings of a faction short at once (no attacks, no losses)", split},
		{"The same demand at every outpost at 15, 30 and 45 min", func(t *testing.T) findings { return pressure(t, all) }},
		{"An outpost cut off for 126 min", func(t *testing.T) findings { return isolation(t, all) }},
		{"A main crossing blocked, or lost at 10 min (no attacks, no losses)", flank},
		{"Who begins with both main crossings", func(t *testing.T) findings { return comeback(t, days) }},
	} {
		t.Run(strings.ReplaceAll(strings.Split(s.name, " (")[0], " ", "_"), func(t *testing.T) {
			got := s.run(t)
			got.log(t, s.name)
			fs = append(fs, got...)
		})
	}
	fs.save(t)
}
