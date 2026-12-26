package war

import (
	"fmt"
	"math"
	"math/rand"
	"slices"
	"strings"
	"testing"
)

// boot is the mean of xs, a number for each run, and its 95% interval when whole runs are drawn again
// 10,000 times. The draws are the same every time.
func boot(xs []float64) (m, lo, hi float64) {
	rng, means := rand.New(rand.NewSource(1)), make([]float64, 10000)
	for i := range means {
		for range xs {
			means[i] += xs[rng.Intn(len(xs))] / float64(len(xs))
		}
	}
	slices.Sort(means)
	return mean(xs), means[len(means)*25/1000], means[len(means)*975/1000-1]
}

// gap is the paired difference of what f says of the two, run for run. Runs in which one of them has
// nothing to divide by are left out.
func gap(runs []*score, a, b string, f func(s *score, faction string) (float64, bool)) (xs []float64) {
	for _, s := range runs {
		if x, ok := f(s, a); ok {
			if y, ok := f(s, b); ok {
				xs = append(xs, x-y)
			}
		}
	}
	return xs
}

// flag says what the plan's trigger makes of a gap: whether the mean is over it, and whether the whole
// interval lies on one side of nothing.
func flag(m, lo, hi, most float64) string {
	switch {
	case math.Abs(m) <= most:
		return "within"
	case lo > 0 || hi < 0:
		return "**over**"
	}
	return "over, uncertain"
}

// card is the scorecard of section 4 of the plan (M5) for runs without players: what can be counted here,
// apart for the two windows, by objective first and pooled last.
func card(runs []*score) string {
	b := new(strings.Builder)
	fs := runs[0].r.w.Rules.Factions
	share := func(win int, measure string) func(*score, string) (float64, bool) {
		return func(s *score, f string) (float64, bool) {
			v := s.sum(win, f, measure)
			return 100 * v.value / v.of, v.of > 0
		}
	}
	for win, w := range windows {
		fmt.Fprintf(b, "\nScorecard, %s, %d runs. Mean and 95%% interval over whole runs\n", w.name, len(runs))

		// Control: of the time one of the two sides held it, which.
		side := func(s *score, x crossing) (float64, bool) {
			one, two := s.sum(win, x.sides[0], "held", x.id).value, s.sum(win, x.sides[1], "held", x.id).value
			return 100 * one / (one + two), one+two > 0
		}
		fmt.Fprintf(b, "\n| Control | first side's share %% | runs it was held | trigger 40 to 60 |\n|---|---|---|---|\n")
		line := func(name string, xs []float64) {
			if len(xs) == 0 {
				fmt.Fprintf(b, "| %s | nobody held it | 0 | – |\n", name)
				return
			}
			m, lo, hi := boot(xs)
			fmt.Fprintf(b, "| %s | %.0f (%.0f to %.0f) | %d of %d | %s |\n", name, m, lo, hi, len(xs), len(runs), flag(m-50, lo-50, hi-50, 10))
		}
		for _, x := range crossings {
			var xs []float64
			for _, s := range runs {
				if v, ok := side(s, x); ok {
					xs = append(xs, v)
				}
			}
			line(fmt.Sprintf("%s, %s / %s", x.id, x.sides[0], x.sides[1]), xs)
		}
		// Each crossing of a border weighs the same, and each border of a faction.
		border := func(s *score, k int) (float64, bool) {
			sum, n := 0.0, 0.0
			for _, x := range crossings[3*k : 3*k+3] {
				if v, ok := side(s, x); ok {
					sum, n = sum+v, n+1
				}
			}
			return sum / n, n > 0
		}
		for k, name := range []string{"X", "Y", "Z"} {
			var xs []float64
			for _, s := range runs {
				if v, ok := border(s, k); ok {
					xs = append(xs, v)
				}
			}
			line(fmt.Sprintf("border %s, %s / %s", name, crossings[3*k].sides[0], crossings[3*k].sides[1]), xs)
		}
		control := func(s *score, f string) (float64, bool) {
			sum, n := 0.0, 0.0
			for k := range 3 {
				if v, ok := border(s, k); ok {
					switch f {
					case crossings[3*k].sides[0]:
						sum, n = sum+v, n+1
					case crossings[3*k].sides[1]:
						sum, n = sum+100-v, n+1
					}
				}
			}
			return sum / n, n > 0
		}

		fmt.Fprintf(b, "\n| Between factions | highest | lowest | gap, paired | trigger |\n|---|---|---|---|---|\n")
		for _, m := range []struct {
			name     string
			f        func(*score, string) (float64, bool)
			most     float64
			relative bool
		}{
			{"control of both borders %", control, 10, false},
			{"loads accepted %", share(win, "accepted"), 10, false},
			{"cases accepted an hour (demand not matched)", func(s *score, f string) (float64, bool) {
				return s.sum(win, f, "accepted").value / (w.to - float64(win)*windows[0].to) * 3600, true
			}, 15, true},
			{"outposts and crossings short or out %", share(win, "not ready"), 10, false},
			{"places behind them short or out %", share(win, "rear not ready"), 10, false},
			{"places cut off %", share(win, "cut"), 10, false},
			{"attacks won %", share(win, "attacks won"), 10, false},
		} {
			var has []string
			means := map[string]float64{}
			for _, f := range fs {
				var xs []float64
				for _, s := range runs {
					if v, ok := m.f(s, f); ok {
						xs = append(xs, v)
					}
				}
				if len(xs) > 0 {
					has, means[f] = append(has, f), mean(xs)
				}
			}
			if len(has) < 2 {
				fmt.Fprintf(b, "| %s | – | – | nothing to compare | – |\n", m.name)
				continue
			}
			slices.SortStableFunc(has, func(x, y string) int {
				switch d := means[y] - means[x]; {
				case d > 0:
					return 1
				case d < 0:
					return -1
				}
				return 0
			})
			top, low := has[0], has[len(has)-1]
			xs, unit := gap(runs, top, low, m.f), ""
			if m.relative {
				for i := range xs {
					xs[i] *= 200 / (means[top] + means[low])
				}
				unit = "% of their mean"
			}
			d, lo, hi := boot(xs)
			fmt.Fprintf(b, "| %s | %s %.1f | %s %.1f | %.1f (%.1f to %.1f)%s | %s |\n", m.name, top, means[top], low, means[low], d, lo, hi, unit, flag(d, lo, hi, m.most))
		}

		fmt.Fprintf(b, "\n| Each faction's minutes %%, all runs | %s |\n|---|---|---|---|\n", strings.Join(fs, " | "))
		for _, what := range []string{"sends supply", "sends raw", "nothing to carry", "nothing it can send", noTruck} {
			fmt.Fprintf(b, "| %s |", what)
			for _, f := range fs {
				n := 0.0
				for _, s := range runs {
					n += s.sum(win, f, "minutes: "+what).value
				}
				fmt.Fprintf(b, " %.1f |", 100*n/(w.to-float64(win)*windows[0].to)*60/float64(len(runs)))
			}
			b.WriteString("\n")
		}
		fmt.Fprintf(b, "\n| Minutes in which a load waits, a run | %s |\n|---|---|---|---|\n", strings.Join(fs, " | "))
		for _, g := range []Good{Supply, Raw} {
			for _, why := range []string{covered, otherFirst, noTruck, isCut, noSender, reserve, noWay, townsFull, homeFull} {
				row, any := fmt.Sprintf("| %s: %s |", g, why), false
				for _, f := range fs {
					n := 0.0
					for _, s := range runs {
						n += s.sum(win, f, g.String()+" waits: "+why).value
					}
					any = any || n > 0
					row += fmt.Sprintf(" %.1f |", n/float64(len(runs)))
				}
				if any {
					fmt.Fprintln(b, row)
				}
			}
		}
	}
	return b.String()
}

// queues names, for each run, the depot with the most freight, and the place that was
// short for the longest at a stretch: whose rows of the trace are worth reading.
func queues(runs []*score) string {
	b := new(strings.Builder)
	fmt.Fprintf(b, "\n| Seed | busiest depot | cases in and out | short the longest | min | rear places that were ever out |\n|---|---|---|---|---|---|\n")
	for _, s := range runs {
		depot, dry := -1, 0
		var out []string
		for i, p := range s.r.w.Places {
			if p.Kind == "depot" && (depot < 0 || s.flow[i] > s.flow[depot]) {
				depot = i
			}
			if !p.kind.Falls && s.sum(0, p.Owner, "rear out", p.ID).value+s.sum(1, p.Owner, "rear out", p.ID).value > 0 {
				out = append(out, p.ID)
			}
			if s.dry[i].most > s.dry[dry].most {
				dry = i
			}
		}
		fmt.Fprintf(b, "| %d | %s | %.0f | %s | %.0f | %s |\n", s.r.seed, s.r.w.Places[depot].ID, s.flow[depot], s.r.w.Places[dry].ID, s.dry[dry].most/60, strings.Join(out, " "))
	}
	return b.String()
}

// The interval holds what it should: nothing where all runs are the same, and it is the same every time.
func TestBoot(t *testing.T) {
	if m, lo, hi := boot([]float64{3, 3, 3}); math.Abs(m-3)+math.Abs(lo-3)+math.Abs(hi-3) > 1e-9 {
		t.Errorf("%v %v %v", m, lo, hi)
	}
	xs := []float64{-1, 0, 1, 2, 3, 4, 5, 6, 7, 8} // s/√n = .96 of the mean, 3.5
	m, lo, hi := boot(xs)
	if math.Abs(m-3.5) > 1e-9 || lo < 1.4 || lo > 2 || hi < 5 || hi > 5.6 {
		t.Errorf("%v %v %v", m, lo, hi)
	}
	if _, l, h := boot(xs); l != lo || h != hi {
		t.Error("another interval the second time")
	}
}
