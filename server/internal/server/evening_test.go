package server

import (
	"encoding/json"
	"os"
	"slices"
	"strings"
	"testing"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// A player's first evening, C0 to X1 and back, as ways for the harness to follow over the wire
// (test/t73-first-evening.mjs): on foot, off the bay and round at the end, and along the road.
type eveningWay struct {
	At   [][3]float64 `json:"at"`
	Back []bool       `json:"back,omitempty"` // in reverse to this point
	Pace []float64    `json:"pace,omitempty"` // m/s, on a road
}

func TestEveningWays(t *testing.T) {
	file := os.Getenv("SA_EVENING")
	if file == "" {
		t.Skip("SA_EVENING names the file it writes")
	}
	p := &planetTour{}
	*p = *newTour(t)
	p.berth = .5
	w := p.war
	out := map[string]eveningWay{}
	foot := func(name string, from, to sim.Vec, near float64) {
		dir := terrain.Normalize(from)
		way, long, at := p.search(dir.Scale(p.floorAt(dir, from.Len(), 1)), to, near, 120, false, false)
		if way == nil {
			t.Fatalf("%s: no way on foot, only to %s", name, p.where(at))
		}
		var e eveningWay
		for _, v := range way {
			e.At = append(e.At, v)
		}
		out[name] = e
		t.Logf("%s: %.0f m on foot", name, long)
	}
	yard := func(name string, all []sim.Ent) {
		if all == nil {
			t.Fatalf("%s: no way for a truck", name)
		}
		var e eveningWay
		for i := range all {
			e.At = append(e.At, all[i].Pos)
			back := false
			if i > 0 {
				nose := sim.Rotate(sim.Quat(all[i-1].Quat), sim.Vec{0, 0, 1})
				back = sim.Vec(all[i].Pos).Sub(sim.Vec(all[i-1].Pos)).Dot(nose) < 0
			}
			e.Back = append(e.Back, back)
		}
		out[name] = e
		t.Logf("%s: %d steps in the yard", name, len(all))
	}
	along := func(name string, r road, from, to float64, most func(float64) float64) {
		c := p.newCar(truckDef, r.point(from), sim.Vec{0, 0, 1})
		drive := c.v.Def.Drive
		if drive.Steer == 0 {
			drive.Steer, drive.Vmax = sim.SteerRate, sim.VmaxDrive
		}
		var e eveningWay
		for s := from; s <= to; s++ {
			at, _ := onRoad(r, s, convoyLane)
			e.At = append(e.At, at)
			e.Pace = append(e.Pace, pace(r, convoyLane, s, drive, most))
		}
		out[name] = e
		t.Logf("%s: %.0f m of road", name, to-from)
	}

	cap, x := w.Find("C0"), w.Find("X1")
	mark := func(place int, id string) sim.Vec {
		m, ok := w.mark(place, id)
		if !ok {
			t.Fatalf("no %s", id)
		}
		return sim.Vec(m.Pos)
	}
	home, there := mark(cap, "counter"), mark(x, "counter")
	point, _ := w.capturePoint(x)
	foot("pledge", sim.SpawnState(p.terrain).Pos, mark(cap, "recruit"), 1.6)
	foot("counter", sim.Vec(out["pledge"].At[len(out["pledge"].At)-1]), home, 3)

	// Out of the bay by the counter, to where one of the capital's roads passes it, round the ring and away.
	var bay defs.Mark
	for _, m := range w.marks["C0"] {
		if (m.ID == "bay" || strings.HasPrefix(m.ID, "bay.")) && (bay.ID == "" || sim.Vec(m.Pos).Sub(home).Len() < sim.Vec(bay.Pos).Sub(home).Len()) {
			bay = m
		}
	}
	way := p.warWay(cap, x, "compact")
	type start struct {
		r    road
		most func(float64) float64
		s, d float64
	}
	var starts []start
	for _, l := range w.Links {
		for _, e := range [][2]int{{l.A, l.B}, {l.B, l.A}} {
			if e[0] != cap || !l.Trucks() || e[1] == way[1] {
				continue
			}
			r, begin, most := p.wayRoad(append([]int{e[1]}, way...))
			best := start{r, most, 0, 1e9}
			for s := max(0, begin[1]-turnReach); s < begin[1]+turnReach; s += 2 {
				if d := r.point(s).Sub(sim.Vec(bay.Pos)).Len(); d < best.d {
					best.s, best.d = s, d
				}
			}
			starts = append(starts, best)
		}
	}
	slices.SortFunc(starts, func(a, b start) int { return int(100 * (a.d - b.d)) })
	onto := func(r road, near, within float64, from, fwd sim.Vec) (way []sim.Ent, s float64) {
		for _, more := range []float64{0, 20, 40, 70, 100, -20, -40, -70, -100} {
			to, look := onRoad(r, near+more, convoyLane)
			if way = p.poses(truckDef, from, fwd, to, within, false, func(at, nose sim.Vec) bool {
				return at.Sub(to).Len() < 1.6 && nose.Dot(look) > .93
			}); way != nil {
				return way, near + more
			}
		}
		return nil, 0
	}
	var go1 start
	for _, b := range starts {
		if all, s := onto(b.r, b.s, b.d+100, sim.Vec(bay.Pos), sim.Vec(bay.Forward)); all != nil {
			go1, go1.s = b, s
			yard("bay", all)
			break
		}
	}
	if out["bay"].At == nil {
		t.Fatal("no way out of the bay")
	}

	// The same way with what comes after X1, to where it is best to stop for the counter.
	ways := []road{go1.r}
	full := append([]int{}, way...)
	for _, l := range w.Links {
		for _, e := range [][2]int{{l.A, l.B}, {l.B, l.A}} {
			if e[0] == x && l.Trucks() && !slices.Contains(full, e[1]) {
				r, begin, _ := p.wayRoad(append(slices.Clone(full), e[1]))
				i, _ := slices.BinarySearch(r.past, begin[len(begin)-1]+turnReach)
				ways = append(ways, road{at: r.at[:i], past: r.past[:i], wide: r.wide})
			}
		}
	}
	r, s, _ := stopFor(ways[1:], 4500, there, holdReach)
	from, ring := 0., 0. // where the truck joins it: past the capital's ring
	for on := go1.s; on < go1.s+1500 && ring == 0; on += 2 {
		for m := 0.; m < 60; m++ {
			if r.point(m).Sub(go1.r.point(on)).Len() < .6 {
				from, ring = m, on
				break
			}
		}
	}
	if ring == 0 {
		t.Fatal("the way out of the capital does not meet the road")
	}
	kinds := func(float64) float64 { return 99 }
	along("ring", go1.r, go1.s, ring, kinds)
	along("out", r, from, s, kinds)
	at, fwd := onRoad(r, s, convoyLane)
	dir := terrain.Normalize(at)
	in := p.poses(truckDef, dir.Scale(p.floorAt(dir, at.Len(), 1)), fwd, there, 90, false, func(at, _ sim.Vec) bool { return at.Sub(there).Len() < holdReach-2 })
	yard("yard", in)
	last := in[len(in)-1]
	nose := sim.Rotate(sim.Quat(last.Quat), sim.Vec{0, 0, 1})
	up := terrain.Normalize(sim.Vec(last.Pos))
	beside := sim.Vec(last.Pos).Add(terrain.Cross(nose, up).Scale(-2.6))
	back := r.flip()
	turn, bs := onto(back, back.length()-s, 170, sim.Vec(last.Pos), nose)
	yard("turn", turn)
	along("home", back, bs, back.length()-from, kinds)

	foot("capture", beside, point, 3)
	foot("sell", sim.Vec(out["capture"].At[len(out["capture"].At)-1]), there, 3)
	foot("again", p.warSpawn(x).Pos, beside, 2.5)

	// Somebody to be killed by: down the road to the other side, out of sight of all of this.
	lone := sim.Vec{}
	for _, r := range ways[1:] {
		for m := 0.; m < turnReach && lone == (sim.Vec{}); m += 5 {
			from, _ := slices.BinarySearch(r.past, r.length()-m)
			at := r.at[min(from, len(r.at)-1)]
			near := slices.ContainsFunc(append(slices.Clone(out["out"].At[4500:]), append(out["again"].At, append(out["capture"].At, append(out["sell"].At, out["yard"].At...)...)...)...), func(q [3]float64) bool { return at.Sub(sim.Vec(q)).Len() < 95 })
			if !near {
				lone = at
			}
		}
	}
	if lone == (sim.Vec{}) {
		t.Fatal("no place for the one who kills them")
	}
	foot("lone", there, lone, 3)
	b, err := json.Marshal(out)
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(file, b, 0o644); err != nil {
		t.Fatal(err)
	}
}
