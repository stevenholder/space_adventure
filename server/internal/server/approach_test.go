package server

import (
	"fmt"
	"math"
	"slices"
	"strings"
	"testing"

	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
	"space-adventure/server/internal/war"
)

// designSeconds are the times from a capital to a crossing that the plan of the world was
// drawn by (docs/visual/frontier/world.json, tests).
var designSeconds = []struct {
	at   string
	from [2]string
	s    [2]float64
}{
	{"X0", [2]string{"C0", "L0"}, [2]float64{438, 441}}, {"X1", [2]string{"C0", "L0"}, [2]float64{321, 324}}, {"X2", [2]string{"C0", "L0"}, [2]float64{447, 445}},
	{"Y0", [2]string{"L0", "A0"}, [2]float64{452, 455}}, {"Y1", [2]string{"L0", "A0"}, [2]float64{324, 324}}, {"Y2", [2]string{"L0", "A0"}, [2]float64{433, 433}},
	{"Z0", [2]string{"A0", "C0"}, [2]float64{437, 437}}, {"Z1", [2]string{"A0", "C0"}, [2]float64{324, 325}}, {"Z2", [2]string{"A0", "C0"}, [2]float64{436, 438}},
}

// approach is one side's way to a crossing: a truck of 20 cases, and who drives it.
type approach struct {
	way           []string
	metres, wait  float64 // of a truck of the war, from the capital to the end of its way
	moving        float64
	legs          []float64 // m, of each road with the place behind it
	drive         float64   // s, a player's truck from the capital to where it stops for the counter
	last, lastRun float64   // s and m, the same from the last place before the crossing
	held          []string  // what it had to go round, about 15 s each
	yard          float64   // m more over the place's own ground, at yardSpeed
	sell          float64   // m on foot from there to the counter
	take          float64   // m on foot to the ring of the capture point, from where a truck stops best for that
	capture       float64   // s, from the capital to that stop
	open          []string  // what could not be measured
}

const (
	holdReach = 28.0 // m from the counter: a hold that is sold from has to be within 30
	yardSpeed = 5.0  // m/s
)

// toCounter is how long a player is on the way from the capital to where they sell.
func (a *approach) toCounter() float64 { return a.drive + a.yard/yardSpeed + a.sell/sim.WalkSpeed }

// warWay is the way of f's trucks from one place to another, by the war's own choice.
func (p *planetTour) warWay(from, to int, f string) []int {
	w := *p.war.War // its own places: to is f's here, and nothing else changes
	w.Places = slices.Clone(w.Places)
	w.Places[to].Owner = f
	return w.WayOf(from, to, f)
}

// wayRoad is the whole way as one road: each road with the turn behind it. starts is where on it
// each leg begins, and most how fast a player takes it there. It is wide: one swings out at a junction.
func (p *planetTour) wayRoad(way []int) (all road, starts []float64, most func(s float64) float64) {
	j := &war.Job{Way: way}
	var at []sim.Vec
	add := func(v sim.Vec) {
		if len(at) == 0 || at[len(at)-1].Sub(v).Len() > .3 {
			at = append(at, v)
		}
	}
	var kinds []float64
	from := 0.
	for leg := range len(way) - 1 {
		l := p.war.RoadOf(j, leg)
		r := p.war.roads[l].from(p.war.Links[l].A == way[leg])
		starts = append(starts, 0)
		if len(at) > 1 {
			starts[leg] = roadOf(at, 0).length()
		}
		kinds = append(kinds, map[string]float64{"road": 99, "track": 12}[p.war.Links[l].Kind])
		end, through, next := p.war.Leg(j, leg)
		add(r.point(from))
		for i, m := range r.past {
			if m > from && m < end {
				add(r.at[i])
			}
		}
		add(r.point(end))
		if through > 0 {
			for _, v := range p.war.turns[[3]int{way[leg+1], l, p.war.RoadOf(j, leg+1)}].at {
				add(v)
			}
		}
		from = next
	}
	return roadOf(at, 16), starts, func(s float64) float64 {
		i, _ := slices.BinarySearch(starts, s+.01)
		return kinds[max(i-1, 0)]
	}
}

// haul drives a truck from from to to along r, round what stands in its way, and counts that.
func (p *planetTour) haul(r road, from, to float64, most func(float64) float64) (took float64, held []string, bad string) {
	for s := from; s < to-1; {
		at, t, wrong := p.drive(truckDef, r, convoyLane, s, to, most)
		if took += t; wrong == "" {
			return took, held, ""
		}
		if held = append(held, wrong); len(held) > 12 {
			return took, held, wrong
		}
		a, b := max(4, at-30), min(r.length()-5, at+30)
		if !p.round(truckDef, r, a, b) {
			return took, held, "SHUT " + wrong
		}
		took += (b - at) / 3 // slowly round it
		if strings.Contains(wrong, "stands on") {
			took -= patience // a person sees the corner coming
		}
		s = b
	}
	return took, held, ""
}

// onward are the ways a driver has at the end of way: to stop there, or through the place and
// on to one of its other roads.
func (p *planetTour) onward(way []int) (all []road) {
	r, _, _ := p.wayRoad(way)
	all = append(all, r)
	x := way[len(way)-1]
	for _, l := range p.war.Links {
		for _, e := range [][2]int{{l.A, l.B}, {l.B, l.A}} {
			if e[0] == x && l.Trucks() && !slices.Contains(way, e[1]) {
				r, begin, _ := p.wayRoad(append(slices.Clone(way), e[1]))
				far := begin[len(begin)-1] + turnReach
				i, _ := slices.BinarySearch(r.past, far)
				all = append(all, road{at: r.at[:i], past: r.past[:i], wide: r.wide})
			}
		}
	}
	return all
}

// stopFor is where a truck stops for a point: soonest there, with the rest on foot. With within,
// no further off than that where a road comes so near.
func stopFor(ways []road, from float64, at sim.Vec, within float64) (r road, s, off float64) {
	best := math.Inf(1)
	for _, w := range ways {
		for m := from; m <= w.length()-6; m++ {
			d := w.point(m).Sub(at).Len()
			cost := m/10 + d*1.3/sim.WalkSpeed
			if d > within {
				cost += 1000 + 10*d
			}
			if cost < best {
				r, best, s, off = w, cost, m, d
			}
		}
	}
	return r, s, off
}

// The nine crossings from both sides, the same truck with the same cases: what the war's own
// trucks take, and what a player takes who drives as the simulation lets them (SA_TOUR=1, or
// SA_TOUR=X1). It finds no fault with a difference: it says where one is over a tenth.
func TestTourApproaches(t *testing.T) {
	p := newTour(t)
	w := p.war
	type side struct {
		k, i int
	}
	var sides []side
	for k := range designSeconds {
		sides = append(sides, side{k, 0}, side{k, 1})
	}
	got := make([]approach, len(sides))
	each(t, len(sides), func(n int) (log, bad []string) {
		d, a := designSeconds[sides[n].k], &got[n]
		cap, x := w.Find(d.from[sides[n].i]), w.Find(d.at)
		way := p.warWay(cap, x, w.Places[cap].Owner)
		for _, q := range way {
			a.way = append(a.way, w.Places[q].ID)
		}
		if len(way) < 2 {
			return nil, []string{d.at + ": no way for trucks from " + d.from[sides[n].i]}
		}
		j := &war.Job{Way: way, Faction: w.Places[cap].Owner, Cases: w.Rules.Truck.Cases, Wait: w.Rules.Truck.Loading}
		starts := 0.
		for leg := range len(way) - 1 {
			end, through, next := w.Leg(j, leg)
			a.legs = append(a.legs, end+through-starts)
			a.metres += end + through - starts
			starts = next
		}
		a.wait, a.moving = j.Wait, a.metres/w.Rules.Truck.Speed
		if !asked(d.at) {
			return nil, nil
		}
		if p.zoneOf(d.at).Place == "" {
			a.open = append(a.open, "no site yet")
			return nil, nil
		}
		r, begin, most := p.wayRoad(way)
		last := begin[len(begin)-1]
		mark, _ := w.counter(x)
		counter := sim.Vec(mark.Pos)
		point, ring := w.capturePoint(x)
		ways := p.onward(way)
		foot := func(from, to sim.Vec, near, within float64) (float64, string) {
			how, long, _ := p.walk(from, to, near, within)
			return long, how
		}
		beside := func(r road, s float64) sim.Vec { // the truck, on its right
			at, _ := onRoad(r, s, convoyLane+2.2)
			dir := terrain.Normalize(at)
			return dir.Scale(p.floorAt(dir, at.Len(), 1))
		}
		near := max(last, r.length()-400)
		r, s, off := stopFor(ways, near, counter, holdReach)
		dismount := beside(r, s)
		var why string
		if a.drive, a.held, why = p.haul(r, 4, s, most); why != "" {
			a.open = append(a.open, why)
		}
		a.lastRun = s - last
		if a.last, _, why = p.haul(r, max(last, 4), s, most); why != "" {
			a.open = append(a.open, "from "+a.way[len(a.way)-2]+": "+why)
		}
		if off > holdReach { // on, over the place's own ground
			at, fwd := onRoad(r, s, convoyLane)
			dir := terrain.Normalize(at)
			on := p.steerTo(truckDef, dir.Scale(p.floorAt(dir, at.Len(), 1)), fwd, counter, 60, false, func(at, _ sim.Vec) bool { return at.Sub(counter).Len() < holdReach })
			if on == nil {
				a.open = append(a.open, fmt.Sprintf("a truck gets no nearer to the counter than %.0f m", off))
			} else {
				for i := range on[1:] {
					a.yard += on[i+1].Sub(on[i]).Len()
				}
				dismount = on[len(on)-1]
			}
		}
		if long, how := foot(dismount, counter, 4, 120); how == "walks" {
			a.sell = long
		} else {
			a.open = append(a.open, fmt.Sprintf("on foot to the counter: %q", how))
		}
		r, c, _ := stopFor(ways, near, point, 1e9)
		if a.capture, _, why = p.haul(r, 4, c, most); why != "" {
			a.open = append(a.open, "to the capture point: "+why)
		}
		if long, how := foot(beside(r, c), point, ring-1, 120); how == "walks" {
			a.take = long
		} else {
			a.open = append(a.open, fmt.Sprintf("on foot to the capture point: %q", how))
		}
		return nil, nil
	})
	apart := func(name string, a, b float64) string {
		if a <= 0 || b <= 0 {
			return name + " unmeasured"
		}
		d := math.Abs(a-b) / ((a + b) / 2) * 100
		if d > 10 {
			return fmt.Sprintf("%s %.0f%% OVER", name, d)
		}
		return fmt.Sprintf("%s %.0f%%", name, d)
	}
	for k, d := range designSeconds {
		for i := range 2 {
			a := got[2*k+i]
			line := fmt.Sprintf("%s from %s: design %.0f s | war's truck %.0f m: loading %.0f s, moving %.0f s, waiting 0 s, receipt %.0f s", d.at, strings.Join(a.way, "-"), d.s[i], a.metres, a.wait, a.moving, a.wait+a.moving)
			if a.drive > 0 {
				line += fmt.Sprintf(" | driven: to the counter's stop %.0f s, from the last place %.0f s for %.0f m, held up %d times, then %.0f m = %.0f s over the yard and %.0f m = %.0f s on foot | capture: stop after %.0f s, then %.0f m = %.0f s on foot",
					a.drive, a.last, a.lastRun, len(a.held), a.yard, a.yard/yardSpeed, a.sell, a.sell/sim.WalkSpeed, a.capture, a.take, a.take/sim.WalkSpeed)
			}
			for _, h := range a.held {
				line += "\n        round: " + h
			}
			if len(a.open) > 0 {
				line += " | OPEN: " + strings.Join(a.open, "; ")
			}
			t.Log(line)
		}
		a, b := got[2*k], got[2*k+1]
		line := []string{d.at + " apart:", apart("war's truck", a.wait+a.moving, b.wait+b.moving)}
		if a.drive > 0 || b.drive > 0 {
			line = append(line, apart("driving", a.drive, b.drive), apart("last place to counter", a.last+a.toCounter()-a.drive, b.last+b.toCounter()-b.drive), apart("foot to counter", a.sell, b.sell), apart("foot to capture", a.take, b.take),
				apart("capital to receipt", a.toCounter(), b.toCounter()), apart("capital to capture point", a.capture+a.take/sim.WalkSpeed, b.capture+b.take/sim.WalkSpeed))
		}
		t.Log(strings.Join(line, " "))
	}
}

// Spindle has two levels, 32 m apart: freight on the rim, the capture hall in the wash. Neither
// answers from the other.
func TestSpindleLevels(t *testing.T) {
	f := newFront(t)
	w := f.war
	f.job(false, "L0", "L6")
	w.Jobs = nil
	y := w.Find("Y1")
	f.mu.Lock()
	for _, o := range w.posts[y] {
		f.removeNPC(o.n)
	}
	w.posts[y] = nil
	w.Places[w.Find("L10")].Owner = "league"
	mark, ok := w.counter(y)
	point, _ := w.capturePoint(y)
	f.mu.Unlock()
	if !ok {
		t.Fatal("no counter")
	}
	counter := sim.Vec(mark.Pos)
	if d := counter.Len() - point.Len(); math.Abs(d-32) > 1 {
		t.Fatalf("the counter is %.1f m over the capture point", d)
	}
	f.side("league")
	level := func(at, other sim.Vec) sim.Vec { return terrain.Normalize(at).Scale(other.Len()) }

	for _, c := range []struct {
		name string
		at   sim.Vec
		bar  bool
	}{{"over the hall, as high as the deck", level(point, counter), false}, {"at the counter", counter, false}, {"under the counter", level(counter, point), false}, {"in the hall", point, true}} {
		f.mu.Lock()
		w.Places[y].Bar, w.Places[y].By, w.Places[y].Owner = 0, "", ""
		f.mu.Unlock()
		f.at = c.at
		f.run(5*sim.TickHz, nil)
		if got := w.Places[y].Bar > 0; got != c.bar {
			t.Errorf("%s: the bar is at %.2f", c.name, w.Places[y].Bar)
		}
	}
	f.mu.Lock()
	w.Places[y].Owner, w.Places[y].By, w.Places[y].Bar = "league", "league", 1
	w.Places[y].Stock[war.Supply] = 40
	f.mu.Unlock()
	for _, c := range []struct {
		name string
		at   sim.Vec
		sold bool
	}{{"under the counter", level(counter, point), false}, {"in the hall", point, false}, {"over the hall", level(point, counter), false}, {"at the counter", counter, true}} {
		f.mu.Lock()
		f.c.entity.State.Pos = c.at // and no tick: under the rim is rock, which would push it up
		f.mu.Unlock()
		_, err := f.freight(f.c, &store.Player{Credits: 1000}, freightReq{Place: "Y1", Good: "supply", Qty: 1})
		if out := err != nil && strings.Contains(err.Error(), "out_of_range"); out == c.sold {
			t.Errorf("%s: %v", c.name, err)
		}
	}
}

// Sinter, Spindle and Pollen lie on both sides of longitude 180: a truck and a convoy go over
// it both ways as over any other line.
func TestSpindleSeam(t *testing.T) {
	p := newTour(t)
	w := p.war
	for _, way := range [][]string{{"L10", "Y1", "A9"}, {"A9", "Y1", "L10"}} {
		j := &war.Job{Faction: "league", Cases: 20, Way: []int{w.Find(way[0]), w.Find(way[1]), w.Find(way[2])}}
		_, all := w.ends(j)
		lon := func(at sim.Vec) float64 { return math.Atan2(at[0], at[1]) * 180 / math.Pi }
		was, look := p.pose(j, 0, convoyLane)
		over, longest, bend, sum := 0, 0., 0., 0.
		for m := 1.; m <= all; m++ {
			pos, fwd := p.pose(j, m, convoyLane)
			step := pos.Sub(was).Len()
			sum, longest = sum+step, max(longest, step)
			bend = max(bend, math.Acos(max(-1, min(1, look.Dot(fwd))))*180/math.Pi)
			if step > 2.5 {
				t.Errorf("%v: %.1f m in one step, %.0f m on its way, %s", way, step, m, p.where(pos))
			}
			if math.Abs(lon(pos)-lon(was)) > 180 {
				over++
				t.Logf("%v: over the line %.0f m on its way, %s: a step of %.2f m, longitude %.4f to %.4f", way, m, p.where(pos), step, lon(was), lon(pos))
			}
			was, look = pos, fwd
		}
		if over%2 == 0 {
			t.Errorf("%v: over the line %d times", way, over)
		}
		t.Logf("%v: %.0f m by the war, %.0f m by its steps, the longest %.2f m, no bend over %.0f degrees a metre", way, all, sum, longest, bend)
	}
}
