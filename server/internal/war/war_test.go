package war

import (
	"encoding/json"
	"fmt"
	"math"
	"os"
	"slices"
	"sync"
	"testing"

	"space-adventure/server/internal/frontier"
)

// chart is the shipped planet, read once.
var chart = sync.OnceValues(func() (sites []Site, links []Link) {
	plan, err := frontier.Load(os.DirFS("../../data/frontier"))
	if err != nil {
		panic(err)
	}
	at := map[string]int{}
	for i, n := range plan.Nodes {
		at[n.ID] = i
		sites = append(sites, Site{n.ID, n.Type, n.Owner})
	}
	for _, e := range plan.Edges {
		a, b := plan.Nodes[at[e.A]], plan.Nodes[at[e.B]]
		d := frontier.Dir(a.Lon, a.Lat).Dot(frontier.Dir(b.Lon, b.Lat))
		links = append(links, Link{at[e.A], at[e.B], e.Type, 1.1 * 5000 * math.Acos(d)})
	}
	return sites, links
})

// planet is the war on the real frontier.
func planet(t testing.TB, seed int64) *War {
	raw, err := os.ReadFile("../../data/war.json")
	if err != nil {
		t.Fatal(err)
	}
	r := new(Rules)
	if err := json.Unmarshal(raw, r); err != nil {
		t.Fatal(err)
	}
	sites, links := chart()
	links = slices.Clone(links)
	turns := surveyed(t, links)
	w, err := New(r, sites, links, seed)
	if err != nil {
		t.Fatal(err)
	}
	w.Turn = turns
	return w
}

// surveyed gives the links the lengths they have on the planet, and the ways through its places, from
// the roads.json of the server's TestWarRoads that SA_BALANCE_ROADS names. Without it a way is 1.1 times the
// great circle, and all of them meet in the middle of a place.
func surveyed(t testing.TB, links []Link) func(place, from, to int) (cut, through, joins float64) {
	file := os.Getenv("SA_BALANCE_ROADS")
	if file == "" {
		return nil
	}
	raw, err := os.ReadFile(file)
	if err != nil {
		t.Fatal(err)
	}
	var roads struct {
		Links []float64
		Turns []struct {
			Place, From, To     int
			Cut, Through, Joins float64
		}
	}
	if err := json.Unmarshal(raw, &roads); err != nil || len(roads.Links) != len(links) {
		t.Fatalf("%s: %v, %d ways", file, err, len(roads.Links))
	}
	for i := range links {
		links[i].Length = roads.Links[i]
	}
	turns := map[[3]int][3]float64{}
	for _, u := range roads.Turns {
		turns[[3]int{u.Place, u.From, u.To}] = [3]float64{u.Cut, u.Through, u.Joins}
	}
	return func(place, from, to int) (cut, through, joins float64) {
		u := turns[[3]int{place, from, to}]
		return u[0], u[1], u[2]
	}
}

// whole checks that no case came from nowhere or went nowhere.
func whole(t *testing.T, w *War, start float64) {
	t.Helper()
	if err := unwhole(w, start); err != nil {
		t.Fatal(err)
	}
}

func unwhole(w *War, start float64) error {
	s := w.Sums
	if d := w.All() - (start + s.Made + s.Sold - s.Used - s.Lost - s.Home - s.Bought); math.Abs(d) > .001 {
		return fmt.Errorf("at %.0f s there are %.3f cases too many: %+v", w.Now, d, s)
	}
	for i := range w.Places {
		p := &w.Places[i]
		if p.Stock[0] < -1e-9 || p.Stock[1] < -1e-9 || p.Stock[0] > w.Holds(i, Supply)+1e-9 || p.Stock[1] > w.Holds(i, Raw)+1e-9 {
			return fmt.Errorf("%s holds %v", p.ID, p.Stock)
		}
	}
	return nil
}

// C301, C307: a day without players, for a few days that go differently.
func TestDays(t *testing.T) {
	for seed := range int64(6) {
		w := planet(t, seed)
		start := w.All()
		owners := map[string]string{}
		for _, p := range w.Places {
			owners[p.ID] = p.Owner
		}
		news := map[string]int{}
		least, most := map[string]float64{}, 0
		for i := range 24 * 3600 / 5 {
			w.Step(5)
			trucks := 0
			for _, j := range w.Jobs {
				if !j.Squad {
					trucks++
				}
			}
			most = max(most, trucks)
			for _, n := range w.News {
				news[n.Kind]++
			}
			w.News = w.News[:0]
			if i%60 == 0 {
				whole(t, w, start)
				for k, p := range w.Places {
					if p.Owner != "" && i > 720 {
						if v, ok := least[p.Kind]; !ok || p.Stock[Supply]/w.Holds(k, Supply) < v {
							least[p.Kind] = p.Stock[Supply] / w.Holds(k, Supply)
						}
					}
				}
			}
		}
		held := map[string]int{}
		var fronts []string
		for i, p := range w.Places {
			if !p.kind.Falls && p.Owner != owners[p.ID] {
				t.Errorf("day %d: %s went to %q without a player", seed, p.ID, p.Owner)
			}
			if p.kind.Falls {
				fronts = append(fronts, p.ID+":"+p.Owner+":"+w.State(i))
			}
			held[p.Owner]++
			if !p.kind.Falls && w.State(i) == "out" {
				t.Errorf("day %d: %s has nothing left", seed, p.ID)
			}
		}
		t.Logf("day %d: %v, news %v, at most %d trucks, least %v, sums %+v, stores %v", seed, held, news, most, least, w.Sums, w.Stores)
		t.Log(fronts)
		for _, f := range w.Rules.Factions {
			if held[f] < 10 {
				t.Errorf("day %d: %s is down to %d places", seed, f, held[f])
			}
		}
		if news["delivered"] < 200 || news["taken"] < 3 {
			t.Errorf("day %d: hardly anything happened: %v", seed, news)
		}
	}
}

func at(t *testing.T, w *War, id string) int {
	t.Helper()
	i := w.Find(id)
	if i < 0 {
		t.Fatal("no " + id)
	}
	return i
}

// C303: a place whose roads are lost runs down, and recovers with them.
func TestCut(t *testing.T) {
	w := planet(t, 1)
	w.NextAttack = math.Inf(1)
	p := at(t, w, "C10")
	w.Places[p].Stock = [2]float64{40, 0}
	var gone []int
	for _, l := range w.Places[p].links {
		if q := w.Links[l].other(p); w.Places[q].Owner == "compact" && w.Links[l].Trucks() {
			w.Places[q].Owner = "league"
			gone = append(gone, q)
		}
	}
	w.connect()
	if !w.Cut(p) {
		t.Fatal("not cut off")
	}
	seen := []string{w.State(p)}
	for range 5 * 3600 / 10 {
		w.Step(10)
		if s := w.State(p); s != seen[len(seen)-1] {
			seen = append(seen, s)
		}
	}
	if !slices.Equal(seen, []string{"supplied", "short", "out"}) || w.Garrison(p) != .25 {
		t.Fatalf("it went through %v", seen)
	}
	for _, q := range gone {
		w.Places[q].Owner = "compact"
	}
	w.connect()
	for range 3600 / 10 {
		w.Step(10)
	}
	if w.State(p) != "supplied" {
		t.Fatalf("an hour later it is %s with %v", w.State(p), w.Places[p].Stock)
	}
}

// C306: the bar, who may take what, and what is left in store.
func TestTake(t *testing.T) {
	w := planet(t, 1)
	x := at(t, w, "X1")
	stand := func(p int, here map[string]int, seconds float64) (taken bool) {
		for range int(seconds * 20) {
			taken = w.Stand(p, here, .05) || taken
		}
		return taken
	}
	one := map[string]int{"compact": 1}
	if stand(x, one, 59) || !stand(x, one, 2) || w.Places[x].Owner != "compact" {
		t.Fatalf("alone, 60 s: %+v", w.Places[x])
	}
	w.Places[x].Stock[Supply] = 41
	if stand(x, map[string]int{"compact": 1, "league": 3}, 100) || w.Places[x].Bar != 100 {
		t.Fatal("it moved while both were there")
	}
	if stand(x, map[string]int{"league": 3}, 59) || !stand(x, map[string]int{"league": 3}, 2) || w.Places[x].Stock[Supply] != 20 {
		t.Fatalf("three of them, 60 s for both halves: %+v", w.Places[x])
	}
	stand(x, map[string]int{"compact": 1}, 30)
	if b := w.Places[x].Bar; math.Abs(b-50) > .5 {
		t.Fatalf("after half: %v", b)
	}
	if stand(x, nil, 61); w.Places[x].Bar != 100 {
		t.Fatalf("it does not come back: %v", w.Places[x].Bar)
	}
	if stand(x, map[string]int{"": 2}, 200) || w.Places[x].Owner != "league" || w.Places[x].Bar > 3 {
		t.Fatalf("guests: %+v", w.Places[x])
	}
	if c := at(t, w, "L0"); stand(c, map[string]int{"compact": 3}, 300) || w.Places[c].Bar != 100 {
		t.Fatal("a capital")
	}
	if l := at(t, w, "L3"); w.CanTake(l, "compact") || stand(l, map[string]int{"compact": 3}, 300) {
		t.Fatal("a town far behind the front")
	}
}

// Buying and selling in one place loses, and a load to a short one pays.
func TestTrade(t *testing.T) {
	w := planet(t, 1)
	a, b := at(t, w, "C0"), at(t, w, "C10")
	start := w.All()
	w.Places[b].Stock[Supply] = 20
	start -= 48 - 20
	n, cost := w.Trade(a, Supply, 50, true)
	if n != 50 {
		t.Fatalf("bought %d", n)
	}
	back, got := w.Trade(a, Supply, -50, false)
	if back != -50 || -got >= cost {
		t.Fatalf("back in the same place: %d for %d, paid %d", back, got, cost)
	}
	sold, got := w.Trade(b, Supply, -50, true)
	if sold != -50 || -got <= cost {
		t.Fatalf("%d where they are short bring %d, paid %d", sold, got, cost)
	}
	if n, _ := w.Trade(b, Supply, -50, true); n != -10 {
		t.Fatalf("it takes %d more than it can hold", n)
	}
	if n, _ := w.Trade(b, Supply, 100, false); n != 60 {
		t.Fatalf("it sells %d, down to its last quarter", n)
	}
	t.Logf("50 cases: %d, then %d", cost, -got)
	whole(t, w, start)
}

func BenchmarkStep(b *testing.B) {
	w := planet(b, 1)
	for b.Loop() {
		w.Step(.05)
		w.News = w.News[:0]
	}
}

// A truck goes through a place between two roads whose ends are apart as far as that is, in
// small steps and in one, and looks where its road ends whether it can go on.
func TestThroughAPlace(t *testing.T) {
	for _, step := range []float64{.6, 7, 1e4} {
		w := planet(t, 1)
		a, b, c := at(t, w, "C0"), at(t, w, "C5"), at(t, w, "C1")
		w.Turn = func(place, from, to int) (cut, through, joins float64) {
			if place != b || from != w.Between(a, b) || to != w.Between(b, c) {
				return 0, 0, 0
			}
			return 10, 50, 20
		}
		one, two := w.Links[w.Between(a, b)].Length, w.Links[w.Between(b, c)].Length
		send := func() *Job {
			j := &Job{Faction: "compact", Cases: 5, Way: []int{a, b, c}, Seen: true}
			w.Jobs = []*Job{j}
			return j
		}
		roll := func(j *Job, m float64) {
			for ; m > 1e-9; m -= step {
				w.Move(j, min(m, step))
			}
		}
		j := send()
		roll(j, one-10+30)
		if j.Leg != 0 || math.Abs(j.At-(one+20)) > 1e-6 {
			t.Errorf("by %g m: in the place it is on leg %d at %.1f of %.1f", step, j.Leg, j.At, one)
		}
		roll(j, 25)
		if j.Leg != 1 || math.Abs(j.At-25) > 1e-6 {
			t.Errorf("by %g m: behind the place it is on leg %d at %.1f", step, j.Leg, j.At)
		}
		if roll(j, two-26); len(w.Jobs) != 1 {
			t.Errorf("by %g m: it is there too early", step)
		}
		if roll(j, 2); len(w.Jobs) != 0 {
			t.Errorf("by %g m: it never gets there", step)
		}
		j = send()
		w.Places[c].Owner = "league"
		roll(j, one+30)
		if j.To() == c {
			t.Errorf("by %g m: it goes on to a place that is lost", step)
		}
	}
}

// Freight between the worlds asks every second how far its depots are. The war
// is the same with and without it (docs/INTERPLANETARY.md I9).
func TestFarChangesNothing(t *testing.T) {
	a, b := planet(t, 3), planet(t, 3)
	depots := [][2]string{{"C0", "C5"}, {"C0", "C6"}, {"L0", "L5"}, {"L0", "L6"}, {"A0", "A5"}, {"A0", "A6"}}
	reached := 0
	for range 24 * 3600 / 5 {
		a.Step(5)
		b.Step(5)
		for _, d := range depots {
			home, to := at(t, b, d[0]), at(t, b, d[1])
			if far := b.Far(home, to, b.Places[home].Owner); (far >= 0) != (b.WayOf(home, to, b.Places[home].Owner) != nil) {
				t.Fatalf("%s to %s is %v m", d[0], d[1], far)
			} else if far > 0 {
				reached++
			}
		}
	}
	if reached == 0 {
		t.Error("no depot was ever within reach")
	}
	say := func(w *War) string {
		out, err := json.Marshal([]any{w.Places, w.Jobs, w.Stores, w.Left, w.Sums, w.Now, w.NextJob})
		if err != nil {
			t.Fatal(err)
		}
		return string(out)
	}
	if say(a) != say(b) {
		t.Error("the war went another way")
	}
}

// Where there is work: the same table is in the client's tests (SimDump, WarState.Works).
func TestWorks(t *testing.T) {
	w := planet(t, 1)
	for _, c := range []struct {
		kind        string
		supply, raw float64
		want        bool
	}{
		{"town", 100, 1, true}, {"town", 100, .9, false}, {"town", 199, 50, false}, {"town", 198.9, 50, true},
		{"camp", 0, 88.9, true}, {"camp", 40, 89, false}, {"capital", 598, 0, true}, {"capital", 599, 600, false},
		{"depot", 1, 0, true}, {"depot", .5, 0, false}, {"outpost", 0, 0, false}, {"front", 3, 0, true},
	} {
		p := slices.IndexFunc(w.Places, func(p Place) bool { return p.Kind == c.kind })
		w.Places[p].Stock = [2]float64{c.supply, c.raw}
		if got := w.Works(p); got != c.want {
			t.Errorf("%s with %v works: %v", c.kind, w.Places[p].Stock, got)
		}
	}
}
