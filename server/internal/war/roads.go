package war

import (
	"math"
	"slices"
)

// link is the way between two neighbours, the first of them if there are more.
func (w *War) link(a, b int, trucks bool) int {
	best := -1
	for _, l := range w.Places[a].links {
		if w.Links[l].other(a) == b && (!trucks || w.Links[l].Trucks()) && (best < 0 || w.Links[l].Length < w.Links[best].Length) {
			best = l
		}
	}
	return best
}

// Between is the link from one place of a way to the next.
func (w *War) Between(a, b int) int {
	if l := w.link(a, b, true); l >= 0 {
		return l
	}
	return w.link(a, b, false)
}

// Road is the link a job is on now.
func (w *War) Road(j *Job) int { return w.RoadOf(j, j.Leg) }

// RoadOf is the link of that leg of a job's way, -1 past the end.
func (w *War) RoadOf(j *Job, leg int) int {
	if leg < 0 || leg+1 >= len(j.Way) {
		return -1
	}
	return w.link(j.Way[leg], j.Way[leg+1], !j.Squad)
}

// ways is how far it is from p to everywhere, over roads through places of
// faction f, and the place before each.
func (w *War) ways(p int, f string) (far []float64, from []int) {
	far, from = make([]float64, len(w.Places)), make([]int, len(w.Places))
	done := make([]bool, len(w.Places))
	for i := range far {
		far[i], from[i] = math.Inf(1), -1
	}
	far[p] = 0
	for range w.Places {
		a := -1
		for i := range far {
			if !done[i] && !math.IsInf(far[i], 1) && (a < 0 || far[i] < far[a]) {
				a = i
			}
		}
		if a < 0 {
			break
		}
		done[a] = true
		for _, l := range w.Places[a].links {
			b := w.Links[l].other(a)
			if w.Links[l].Trucks() && w.Places[b].Owner == f && far[a]+w.Links[l].Length < far[b] {
				far[b], from[b] = far[a]+w.Links[l].Length, a
			}
		}
	}
	return far, from
}

func wayTo(from []int, b int) (way []int) {
	for ; b >= 0; b = from[b] {
		way = append(way, b)
	}
	slices.Reverse(way)
	return way
}

// coming is what is on the road to p.
func (w *War) coming(p int, g Good) (n float64) {
	for _, j := range w.Jobs {
		if !j.Squad && j.Good == g && j.To() == p {
			n += float64(j.Cases)
		}
	}
	return n
}

// dispatch sends at most one truck of f.
func (w *War) dispatch(f string) {
	n := 0
	for _, j := range w.Jobs {
		if j.Faction == f && !j.Squad {
			n++
		}
	}
	if n >= w.Rules.Truck.Most {
		return
	}
	load := float64(w.Rules.Truck.Cases)
	full := func(p int, g Good) float64 { return (w.Places[p].Stock[g] + w.coming(p, g)) / w.Holds(p, g) }
	mine := func(p int) bool { return w.Places[p].Owner == f && !w.Places[p].cut }

	// Supply to who needs it most, outposts and crossings first.
	need := []int{}
	for i := range w.Places {
		if mine(i) && full(i, Supply) < .5 && w.Holds(i, Supply)-w.Places[i].Stock[Supply]-w.coming(i, Supply) >= 1 {
			need = append(need, i)
		}
	}
	front := func(p int) float64 {
		if w.Places[p].kind.Falls {
			return 1
		}
		return 0
	}
	slices.SortStableFunc(need, func(a, b int) int {
		x, y := full(a, Supply)-front(a), full(b, Supply)-front(b)
		switch {
		case x < y:
			return -1
		case x > y:
			return 1
		}
		return 0
	})
	for _, to := range need {
		far, _ := w.ways(to, f)
		best := -1
		for i := range w.Places {
			if i != to && mine(i) && w.Places[i].Stock[Supply] > w.Holds(i, Supply)/2 && w.Places[i].Stock[Supply] >= load+w.Holds(i, Supply)*w.Rules.Supplied &&
				!math.IsInf(far[i], 1) && (best < 0 || far[i] < far[best]) {
				best = i
			}
		}
		if best >= 0 {
			w.send(f, best, to, Supply, min(load, math.Floor(w.Holds(to, Supply)-w.Places[to].Stock[Supply]-w.coming(to, Supply))))
			return
		}
	}

	// Raw from the fullest camp to a town, or from a full town to the capital.
	var from, to int
	most := 0.0
	for i := range w.Places {
		p := &w.Places[i]
		if !mine(i) || p.Kind == "capital" || p.kind.HoldsRaw == 0 {
			continue
		}
		over, want := p.Stock[Raw], "town"
		if p.Kind == "town" {
			over, want = p.Stock[Raw]-100, "capital"
		}
		if over < load || over/p.kind.HoldsRaw <= most {
			continue
		}
		far, _ := w.ways(i, f)
		best := -1
		for k := range w.Places {
			if mine(k) && w.Places[k].Kind == want && w.Holds(k, Raw)-w.Places[k].Stock[Raw]-w.coming(k, Raw) >= load && !math.IsInf(far[k], 1) && (best < 0 || far[k] < far[best]) {
				best = k
			}
		}
		if best >= 0 {
			from, to, most = i, best, over/p.kind.HoldsRaw
		}
	}
	if most > 0 {
		w.send(f, from, to, Raw, load)
	}
}

func (w *War) send(f string, from, to int, g Good, cases float64) {
	_, before := w.ways(from, f)
	way := wayTo(before, to)
	if len(way) < 2 || cases < 1 {
		return
	}
	w.Places[from].Stock[g] -= cases
	w.Jobs = append(w.Jobs, &Job{ID: w.NextJob, Faction: f, Good: g, Cases: int(cases), Way: way, Wait: w.Rules.Truck.Loading})
	w.NextJob++
}

// End takes j off the road. Its cases are the caller's: in a wreck, or lost.
func (w *War) End(j *Job) {
	w.Jobs = slices.DeleteFunc(w.Jobs, func(o *Job) bool { return o == j })
}

// Lose ends j, and its cases are gone from the war: whoever has them now sells
// them again (Trade), or nobody has.
func (w *War) Lose(j *Job) {
	w.End(j)
	w.Sums.Lost += float64(j.Cases)
	if !j.Squad {
		w.News = append(w.News, News{Kind: "lost", Place: j.To(), By: j.Faction, Job: j.ID})
	}
}

// Speed is how fast j goes.
func (w *War) Speed(j *Job) float64 {
	if j.Squad {
		return w.Rules.Attack.Speed
	}
	return w.Rules.Truck.Speed
}

func (w *War) drive(j *Job, dt float64) {
	if j.Wait > 0 {
		used := min(j.Wait, dt)
		j.Wait -= used
		dt -= used
	}
	w.Move(j, dt*w.Speed(j))
}

// Move brings j m metres further, over junctions, and does what happens there.
func (w *War) Move(j *Job, m float64) {
	for m > 0 && slices.Contains(w.Jobs, j) {
		road := w.Road(j)
		if road < 0 {
			w.arrive(j)
			return
		}
		left := w.Links[road].Length - j.At
		if m < left {
			j.At += m
			return
		}
		m -= left
		if !j.Seen && !j.Squad && w.risky(j) && w.rng.Float64() < w.Rules.Truck.Risk {
			j.At = w.Links[road].Length * (.3 + .4*w.rng.Float64()) // somewhere on the way here
			w.Wrecks = append(w.Wrecks, j)
			w.Lose(j)
			return
		}
		j.Leg++
		j.At = 0
		if j.Leg+1 >= len(j.Way) {
			w.arrive(j)
			return
		}
		w.reroute(j)
	}
}

// risky is whether the leg j is on leads past somebody else's ground.
func (w *War) risky(j *Job) bool {
	for _, p := range j.Way[j.Leg : j.Leg+2] {
		for _, l := range w.Places[p].links {
			if w.Places[w.Links[l].other(p)].Owner != j.Faction {
				return true
			}
		}
	}
	return false
}

// reroute looks, at a junction, whether the rest of the way still is j's
// faction's, and finds another, or a place to leave the load at.
func (w *War) reroute(j *Job) {
	if j.Squad {
		if to := &w.Places[j.To()]; to.Owner == j.Faction {
			w.End(j)
		}
		return
	}
	ok := true
	for _, p := range j.Way[j.Leg+1:] {
		ok = ok && w.Places[p].Owner == j.Faction
	}
	if ok {
		return
	}
	here := j.Way[j.Leg]
	far, before := w.ways(here, j.Faction)
	to := j.To()
	if math.IsInf(far[to], 1) {
		to = -1
		for i := range w.Places {
			if w.Places[i].Owner == j.Faction && w.Holds(i, j.Good)-w.Places[i].Stock[j.Good] >= float64(j.Cases) && !math.IsInf(far[i], 1) && (to < 0 || far[i] < far[to]) {
				to = i
			}
		}
	}
	if to < 0 {
		w.Lose(j)
		return
	}
	j.Way, j.Leg, j.At = wayTo(before, to), 0, 0
	if to == here {
		w.arrive(j)
	}
}

func (w *War) arrive(j *Job) {
	to := j.To()
	p := &w.Places[to]
	if j.Squad {
		w.fight(j)
		return
	}
	if p.Owner != j.Faction {
		w.Lose(j) // it drove into their hands
		return
	}
	w.End(j)
	room := min(float64(j.Cases), max(0, w.Holds(to, j.Good)-p.Stock[j.Good]))
	p.Stock[j.Good] += room
	w.Sums.Lost += float64(j.Cases) - room
	w.News = append(w.News, News{Kind: "delivered", Place: to, By: j.Faction, Job: j.ID})
}
