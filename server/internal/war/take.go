package war

import (
	"math"
	"slices"
)

// CanTake is whether faction f may take p: never a capital, and only next to
// a place it holds that has something left.
func (w *War) CanTake(p int, f string) bool {
	if w.Places[p].Kind == "capital" || !slices.Contains(w.Rules.Factions, f) || w.Places[p].Owner == f {
		return false
	}
	for _, l := range w.Places[p].links {
		q := w.Links[l].other(p)
		if w.Places[q].Owner == f && w.State(q) != "out" {
			return true
		}
	}
	return false
}

// Stand is dt seconds with people at p's capture point: here says how many of
// each faction, "" for guests. True: it changed hands.
func (w *War) Stand(p int, here map[string]int, dt float64) bool {
	a := &w.Places[p]
	if a.Kind == "capital" {
		return false
	}
	sides, one := 0, ""
	for f, n := range here {
		if n > 0 {
			sides++
			one = f
		}
	}
	if sides == 1 && one == "" && a.By == "" {
		return false // guests, where nobody holds anything
	}
	rate := 100 / w.Rules.Capture.Seconds * dt
	if w.State(p) == "out" {
		rate *= 2
	}
	switch {
	case sides > 1:
		return false // nobody wins while both are here
	case sides == 0:
		back := 100 / w.Rules.Capture.Seconds * w.Rules.Capture.Back * dt
		if a.Owner == "" {
			a.Bar = max(0, a.Bar-back)
			if a.Bar == 0 {
				a.By = ""
			}
		} else if a.By == a.Owner {
			a.Bar = min(100, a.Bar+back)
		} else if a.Bar = a.Bar - back; a.Bar <= 0 {
			a.By, a.Bar = a.Owner, -a.Bar
		}
		return false
	}
	switch n := here[one]; {
	case n == 2:
		rate *= 1.5
	case n > 2:
		rate *= 2
	}
	if a.By == one {
		if a.Bar = min(100, a.Bar+rate); a.Bar < 100 || a.Owner == one {
			return false
		}
		w.Change(p, one)
		return true
	}
	if one != "" && one != a.Owner && !w.CanTake(p, one) { // its owner's people win it back
		return false
	}
	if a.Owner != "" && a.By == a.Owner && w.Now >= w.quiet[p] {
		w.quiet[p] = w.Now + 60
		w.News = append(w.News, News{Kind: "attacked", Place: p, By: a.Owner, From: one})
	}
	a.Bar -= rate
	if a.Bar > 0 {
		return false
	}
	if one == "" {
		a.Bar, a.By = 0, "" // guests take nothing
		return false
	}
	a.Bar, a.By = -a.Bar, one
	return false
}

// Change gives p to faction f.
func (w *War) Change(p int, f string) {
	a := &w.Places[p]
	w.News = append(w.News, News{Kind: "taken", Place: p, By: f, From: a.Owner})
	a.Owner, a.By, a.Bar, a.Taken = f, f, 100, w.Now
	for g := range a.Stock {
		keep := math.Floor(a.Stock[g] * w.Rules.Capture.Stock)
		w.Sums.Lost += a.Stock[g] - keep
		a.Stock[g] = keep
	}
	w.connect()
}

// attack sends a squad on the next border. Its two sides have first choice by
// turns, one round of the borders each: with the choice given to whoever has the
// fuller town, one faction lost every race (docs/FRONTIER-WAR.md).
func (w *War) attack() {
	fs := w.Rules.Factions
	for range fs {
		a, b := fs[w.Border%len(fs)], fs[(w.Border+1)%len(fs)]
		if w.Border/len(fs)%2 == 1 {
			a, b = b, a
		}
		w.Border++
		j := w.squad(a, b)
		if j == nil {
			j = w.squad(b, a)
		}
		if j != nil {
			j.ID = w.NextJob
			w.NextJob++
			w.Jobs = append(w.Jobs, j)
			return
		}
	}
}

// squad is the best attack of f on its border with that neighbour, nil for
// none: on a crossing that is not its own, or an outpost of the neighbour.
func (w *War) squad(f, neighbour string) (best *Job) {
	strength := 0.0
	for to := range w.Places {
		p := &w.Places[to]
		if !p.kind.Falls || w.Now-p.Taken < w.Rules.Attack.Quiet || p.Owner != "" && p.Owner != neighbour {
			continue
		}
		if slices.ContainsFunc(w.Jobs, func(j *Job) bool { return j.Squad && j.To() == to }) || !w.CanTake(to, f) || w.lastWay(to, f) {
			continue
		}
		for _, l := range p.links {
			from := w.Links[l].other(to)
			if w.Places[from].Owner != f || w.State(from) != "supplied" || w.Places[from].cut {
				continue
			}
			s := w.Places[from].Stock[Supply] / w.Holds(from, Supply)
			if p.Owner == "" {
				s++ // first what nobody holds
			}
			s += (1 - w.Garrison(to)) / 2
			if best == nil || s > strength {
				best, strength = &Job{Squad: true, Faction: f, Way: []int{from, to}}, s
			}
		}
	}
	return best
}

// lastWay is whether the owner of to would have its capital shut in without it.
func (w *War) lastWay(to int, f string) bool {
	owner := w.Places[to].Owner
	if owner == "" {
		return false
	}
	for i := range w.Places {
		if w.Places[i].Kind != "capital" || w.Places[i].Owner != owner {
			continue
		}
		open := 0
		for _, l := range w.Places[i].links {
			if q := w.Links[l].other(i); q != to && w.Links[l].Trucks() && w.Places[q].Owner == owner {
				open++
			}
		}
		return open == 0
	}
	return false
}

// fight is a squad's arrival with nobody there to see it.
func (w *War) fight(j *Job) {
	w.End(j)
	to := j.To()
	if w.Places[to].Owner == j.Faction || !w.CanTake(to, j.Faction) {
		return
	}
	if w.Places[to].Owner == "" || w.Garrison(to) < .5 {
		w.Change(to, j.Faction)
		return
	}
	w.News = append(w.News, News{Kind: "attacked", Place: to, By: w.Places[to].Owner, From: j.Faction})
}
