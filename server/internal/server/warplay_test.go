package server

import (
	"math"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
	"space-adventure/server/internal/war"
)

// front is the frontier with one player on it, whose place and side a test sets.
type front struct {
	*Server
	t   *testing.T
	c   *client
	at  sim.Vec // where the player is held
	off float64 // m over the ground
}

func newFront(t *testing.T) *front {
	s, err := NewPlanet("frontier")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(s.CloseAll)
	s.SetGuests(true)
	ts := httptest.NewServer(http.HandlerFunc(s.HandleWS))
	t.Cleanup(ts.Close)
	ack, err := protocol.DecodeHelloAck(hello(t, "ws"+strings.TrimPrefix(ts.URL, "http")+"?pack=1&war=1", "", "Ana").nextOf(t, protocol.MsgHelloAck))
	if err != nil {
		t.Fatal(err)
	}
	f := &front{Server: s, t: t}
	eventually(t, "joined", func() bool {
		s.mu.Lock()
		defer s.mu.Unlock()
		f.c = s.clients[ack.EntityID]
		return f.c != nil
	})
	return f
}

// side makes the player one of that faction.
func (f *front) side(name string) {
	f.mu.Lock()
	defer f.mu.Unlock()
	setFaction(f.c, name)
}

// run lets n ticks pass with the player held at f.at, and looks after each.
func (f *front) run(n int, look func(i int) (stop bool)) {
	f.t.Helper()
	for i := range n {
		f.mu.Lock()
		if f.at != (sim.Vec{}) {
			f.c.entity.State.Pos, f.c.entity.State.Vel = f.at, sim.Vec{}
		}
		f.c.vitals.Health = max(f.c.vitals.Health, 1)
		f.mu.Unlock()
		f.tick()
		f.mu.Lock()
		stop := look != nil && look(i)
		f.mu.Unlock()
		if stop {
			return
		}
	}
}

// job sends a truck of 20 supply on the way of these places. No others are on the road.
func (f *front) job(squad bool, way ...string) *war.Job {
	f.mu.Lock()
	defer f.mu.Unlock()
	w := f.war
	w.Jobs, w.NextTrucks, w.NextAttack = nil, 1e12, 1e12
	j := &war.Job{ID: w.NextJob, Squad: squad, Faction: w.Places[w.Find(way[0])].Owner, Cases: 20}
	if squad {
		j.Cases = 0
	}
	w.NextJob++
	for _, id := range way {
		j.Way = append(j.Way, w.Find(id))
	}
	w.Jobs = append(w.Jobs, j)
	return j
}

// next is the place of the same owner that is the furthest by one road from id.
func (f *front) next(id string) (to string) {
	w, best := f.war, 0.0
	p := w.Find(id)
	for _, l := range w.Links {
		for _, e := range [][2]int{{l.A, l.B}, {l.B, l.A}} {
			if e[0] == p && l.Trucks() && l.Length > best && w.Places[e[1]].Owner == w.Places[p].Owner {
				to, best = w.Places[e[1]].ID, l.Length
			}
		}
	}
	return to
}

// beside is d metres to the right of the road, m metres on.
func (f *front) beside(j *war.Job, m, d float64) sim.Vec {
	p, _ := f.pose(j, m, d)
	return p
}

// C304: a truck drives the same whether somebody watches or not, on the right side and on
// the ground, and is where its number was when it appears and when it goes.
func TestConvoyDrives(t *testing.T) {
	f := newFront(t)
	j := f.job(false, "C0", f.next("C0"))
	length := f.war.Links[f.war.Road(j)].Length
	j.At = 100
	f.at = f.beside(j, 300, 40)
	var c *convoy
	var last sim.Vec
	ticks, from := 0, 0.0
	f.run(int(length/10+60)*sim.TickHz, func(i int) bool {
		if c = f.war.convoys[j.ID]; c == nil {
			return false
		}
		e := c.cars[0].ent
		at := sim.Vec(e.Pos)
		if want := f.beside(j, j.At, c.lane); at.Sub(want).Len() > 2 && c.doing == drives {
			t.Fatalf("tick %d: %.1f m from where its number is", i, at.Sub(want).Len())
		}
		if last != (sim.Vec{}) && at.Sub(last).Len() > .8 {
			t.Fatalf("tick %d: jumped %.2f m", i, at.Sub(last).Len())
		}
		if h := f.deckAt(at); h > 1 {
			t.Fatalf("tick %d: %.1f m over the ground on a road without a bridge", i, h)
		}
		if gap := at.Sub(sim.Vec(c.cars[1].ent.Pos)).Len(); gap < 3 {
			t.Fatalf("tick %d: truck and escort %.1f m apart", i, gap)
		}
		for _, n := range c.crew {
			if n.ent.In == 0 || vecDist(n.ent.Pos, e.Pos) > 40 {
				t.Fatalf("tick %d: one of the crew is not aboard", i)
			}
		}
		if ticks == 100 {
			from = j.At
		}
		if ticks == 300 && math.Abs(j.At-from-100) > 1 {
			t.Fatalf("%.1f m in 10 s, want 100", j.At-from)
		}
		last = at
		ticks++
		if c.doing == drives {
			f.at = f.beside(j, j.At+60, 40)
		}
		return c.doing == done
	})
	if c == nil || c.doing != done {
		t.Fatalf("it did not arrive: %+v", c)
	}
	f.at = f.at.Scale(-1) // the other side of the planet
	f.run(20, nil)
	if len(f.war.convoys) != 0 || f.world.Ents[c.cars[0].bank().Seats[1]] != nil {
		t.Fatal("it is still there")
	}
}

// Something in the way: a vehicle is driven round, a person is waited for.
func TestConvoyBlocked(t *testing.T) {
	f := newFront(t)
	j := f.job(false, "C0", f.next("C0"))
	j.At = 200
	f.at = f.beside(j, 300, 0)
	f.run(30*sim.TickHz, nil)
	c := f.war.convoys[j.ID]
	if c == nil || c.speed != 0 || j.At > 300 || j.At < 230 {
		t.Fatalf("it did not stop for who stands on the road: %+v at %.0f", c, j.At)
	}
	f.mu.Lock()
	pos, fwd := f.pose(j, 330, convoyLane)
	f.stand(f.newVehicle(f.reg.Vehicles[escortDef]), 0, pos, poseQuat(pos, fwd))
	f.mu.Unlock()
	f.at = f.beside(j, 300, 30)
	left := 0.0
	f.run(40*sim.TickHz, func(int) bool { left = min(left, c.lane); return j.At > 380 })
	if j.At <= 380 || left > -1.5 {
		t.Fatalf("it did not go round the rover: at %.0f, lane %.1f", j.At, left)
	}
}

// C305: a truck that is attacked stops and its people fight. When they are dead it stands
// open with its cases, which are in no other place any more.
func TestConvoyRaided(t *testing.T) {
	f := newFront(t)
	j := f.job(false, "C0", f.next("C0"))
	j.At = 300
	all := f.war.All()
	f.at = f.beside(j, 340, 45)
	f.side("league")
	var c *convoy
	f.run(15*sim.TickHz, func(int) bool {
		c = f.war.convoys[j.ID]
		return c != nil && c.doing == fights && c.speed == 0
	})
	if c == nil || c.doing != fights {
		t.Fatalf("it drives on: %+v", c)
	}
	f.run(3*sim.TickHz, nil)
	shoot := 0
	for _, n := range c.crew {
		if n.ent.In != 0 {
			t.Fatal("somebody stayed in the seat")
		}
		if n.brain.TargetID == f.c.id {
			shoot++
		}
	}
	if shoot == 0 {
		t.Fatal("nobody fights")
	}
	truck := c.cars[0]
	f.mu.Lock()
	if f.shut(f.c.char, truck) == "" {
		t.Fatal("the hold is open while the crew lives")
	}
	for _, n := range c.crew {
		n.ent.Health = 0
	}
	f.mu.Unlock()
	f.run(3, nil)
	if truck.convoy != nil || f.shut(f.c.char, truck) != "" || truck.temp || sim.CountItem(stacksOf(truck), "freight.supply") != 20 {
		t.Fatalf("the truck is not whoever's: %+v", truck)
	}
	if len(f.war.Jobs) != 0 || math.Abs(f.war.All()+f.war.Sums.Lost+f.war.Sums.Used-f.war.Sums.Made-all) > 1 {
		t.Fatal("the cases are in two places, or in none")
	}
	f.run(30*sim.TickHz, nil)
	for _, n := range c.crew {
		if f.world.Ents[n.ent.ID] != nil {
			t.Fatal("the dead crew came back")
		}
	}
}

// The people get on again when nobody threatens them any more, and drive on.
func TestConvoyGoesOn(t *testing.T) {
	f := newFront(t)
	j := f.job(false, "C0", f.next("C0"))
	j.At = 300
	f.at = f.beside(j, 340, 45)
	f.side("league")
	f.run(12*sim.TickHz, nil)
	at := j.At
	f.side("compact")
	f.run(60*sim.TickHz, nil)
	if c := f.war.convoys[j.ID]; c == nil || c.doing != drives || j.At < at+100 {
		t.Fatalf("it stands: %+v, %.0f m on", c, j.At-at)
	}
}

// Six people walk up to a crossing nobody holds and take it, with somebody watching.
func TestSquadTakes(t *testing.T) {
	f := newFront(t)
	w := f.war
	x := w.Find("X1")
	var from string
	for _, l := range w.Links {
		for _, e := range [][2]int{{l.A, l.B}, {l.B, l.A}} {
			if e[0] == x && w.Places[e[1]].Owner != "" && w.CanTake(x, w.Places[e[1]].Owner) {
				from = w.Places[e[1]].ID
			}
		}
	}
	if from == "" {
		t.Fatal("nobody is next to X1")
	}
	j := f.job(true, from, "X1")
	j.At = w.Links[w.Road(j)].Length - 60
	at, _ := w.capturePoint(x)
	up := terrain.Normalize(at)
	f.at = at.Add(terrain.Normalize(terrain.Cross(up, sim.Vec{0, 1, 0})).Scale(60))
	f.at = terrain.Normalize(f.at).Scale(f.terrain.SampleRadius(terrain.Normalize(f.at)))
	f.run(150*sim.TickHz, func(int) bool { return w.Places[x].Owner != "" })
	if w.Places[x].Owner != j.Faction {
		c := w.convoys[j.ID]
		t.Fatalf("not taken: %+v, %+v", w.Places[x], c)
	}
	f.run(40, nil)
	if len(w.Jobs) != 0 {
		t.Fatal("the squad is still on its way")
	}
}

// C303, C306: who takes a place is paid, its guards are the new owner's, and it can be
// respawned at and lends a vehicle while it has supply.
func TestTakeAndUse(t *testing.T) {
	f := newFront(t)
	f.job(false, "C0", f.next("C0")) // no other trucks
	f.war.Jobs = nil
	w := f.war
	f.side("compact")
	x := -1
	for p := range w.Places {
		if w.Places[p].Owner == "" && w.CanTake(p, "compact") {
			x = p
			break
		}
	}
	if x < 0 {
		t.Fatal("nothing next to the Compact")
	}
	at, _ := w.capturePoint(x)
	up := terrain.Normalize(at)
	east := terrain.Normalize(terrain.Cross(sim.Vec{0, 1, 0}, up))
	f.mu.Lock()
	for i := range 4 { // a garrison, which has no site yet
		p := terrain.Normalize(at.Add(east.Scale(30 + float64(i)*3)))
		w.addPost(w.Places[x].ID, f.addNPC("npc.raider.guard", p.Scale(f.terrain.SampleRadius(p)), sim.Quat{0, 0, 0, 1}))
	}
	f.mu.Unlock()
	f.at = at
	f.run(100, nil)
	if w.Places[x].Bar == 0 {
		t.Fatalf("the bar stands still: %+v, here %v", w.Places[x], w.here)
	}
	f.mu.Lock()
	for _, o := range w.posts[x] {
		o.n.ent.Health = 0
	}
	f.mu.Unlock()
	was := f.c.ident.player.Credits
	f.run(70*sim.TickHz, func(int) bool { return w.Places[x].Owner != "" })
	if w.Places[x].Owner != "compact" || f.c.ident.player.Credits != was+int64(w.Rules.Capture.Credits) {
		t.Fatalf("taken: %+v, credits %d, before %d", w.Places[x], f.c.ident.player.Credits, was)
	}
	f.mu.Lock()
	w.Places[x].Stock[war.Supply] = 60
	f.mu.Unlock()
	f.run((garrisonNew+3)*sim.TickHz, nil)
	for _, o := range w.posts[x] {
		if o.n == nil || o.n.ent.Def != "npc.compact.guard" || !o.n.alive() {
			t.Fatalf("no new garrison: %+v", o)
		}
	}
	id := w.Places[x].ID
	pos, fwd := f.pose(&war.Job{Way: []int{w.Find("C0"), w.Find(f.next("C0"))}}, 50, 0)
	w.marks[id] = append(w.marks[id], markAt("bay", pos, fwd))
	ent, refused := f.draw(f.c, id, truckDef)
	if refused != "" || !f.vehicleOf(f.world.Ents[ent]).Loan || w.Places[x].Stock[war.Supply] > 50 {
		t.Fatalf("draw: %q", refused)
	}
	if _, refused = f.draw(f.c, id, truckDef); refused != "one_only" {
		t.Fatalf("a second: %q", refused)
	}
	if refused = f.respawnAt(f.c, id); refused != "not_dead" {
		t.Fatalf("alive: %q", refused)
	}
	f.at = sim.Vec{}
	f.mu.Lock()
	f.c.entity.State.Pos = at.Scale(-1)
	sim.Kill(&f.c.vitals)
	f.mu.Unlock()
	if refused = f.respawnAt(f.c, "L0"); refused != "enemy" {
		t.Fatalf("at the enemy's: %q", refused)
	}
	if refused = f.respawnAt(f.c, id); refused != "" {
		t.Fatalf("respawn_at: %q", refused)
	}
	for i := 0; f.c.vitals.Dead(); i++ {
		if f.tick(); i > 60*sim.TickHz {
			t.Fatal("still dead")
		}
	}
	if d := f.c.entity.State.Pos.Sub(at).Len(); d > 40 {
		t.Fatalf("came back %.0f m from there", d)
	}
}

func markAt(id string, pos, fwd sim.Vec) defs.Mark {
	return defs.Mark{ID: id, Pos: [3]float64(pos), Forward: [3]float64(fwd)}
}

func stacksOf(v *vehicle) *store.Player { return &store.Player{Inventory: v.Stacks} }
