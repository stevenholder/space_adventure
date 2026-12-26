package server

import (
	"context"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"maps"
	"math"
	"net/http"
	"net/http/httptest"
	"os"
	"slices"
	"strings"
	"sync"
	"testing"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
	"space-adventure/server/internal/war"

	"github.com/gorilla/websocket"
)

// front is the frontier with one player on it, whose place and side a test sets.
type front struct {
	*Server
	t   *testing.T
	c   *client
	at  sim.Vec // where the player is held
	url string

	heard sync.Mutex
	loads map[uint32]load // the last `load` they were told of each vehicle
}

func newFront(t *testing.T) *front { return frontOn(t, nil, "") }

// frontOn is newFront with a database, and the player who has that token in it.
func frontOn(t *testing.T, st *store.Store, token string) *front {
	return planetOn(t, "frontier", st, token)
}

// planetOn is frontOn on any planet.
func planetOn(t *testing.T, planet string, st *store.Store, token string) *front {
	s, err := NewPlanet(planet)
	if err != nil {
		t.Fatal(err)
	}
	if st != nil {
		if err := s.SetStore(st); err != nil {
			t.Fatal(err)
		}
	}
	t.Cleanup(s.CloseAll)
	s.SetGuests(true)
	ts := httptest.NewServer(http.HandlerFunc(s.HandleWS))
	t.Cleanup(ts.Close)
	f := &front{Server: s, t: t, url: "ws" + strings.TrimPrefix(ts.URL, "http"), loads: map[uint32]load{}}
	f.c = f.join(token)
	return f
}

// join lets one more player in, who only listens.
func (f *front) join(token string) (c *client) {
	f.t.Helper()
	ws := hello(f.t, f.url+"?pack=1&war=1", token, "Ana")
	ack, err := protocol.DecodeHelloAck(ws.nextOf(f.t, protocol.MsgHelloAck))
	if err != nil {
		f.t.Fatal(err)
	}
	ws.conn.SetReadDeadline(time.Time{}) // the join's own; the test may take longer
	ws.conn.SetWriteDeadline(time.Time{})
	go func() { // somebody who does not listen is dropped
		for {
			_, data, err := ws.conn.ReadMessage()
			if err != nil {
				return
			}
			if typ, body, err := protocol.DecodeFrame(data); err == nil && typ == protocol.MsgEvent {
				if ev, err := protocol.DecodeEvent(body); err == nil && ev.EventID == protocol.EventLoad && len(ev.Data) == 4 {
					f.heard.Lock()
					f.loads[ev.EntityID] = load{binary.LittleEndian.Uint16(ev.Data), binary.LittleEndian.Uint16(ev.Data[2:])}
					f.heard.Unlock()
				}
			}
		}
	}()
	stop := make(chan struct{})
	f.t.Cleanup(func() { close(stop) })
	go func() { // and so is who says nothing (silentTimeout), however slow the machine is
		for ws.conn.WriteMessage(websocket.BinaryMessage, protocol.EncodePing(protocol.Ping{})) == nil {
			select {
			case <-stop:
				return
			case <-time.After(silentTimeout / 5):
			}
		}
	}()
	eventually(f.t, "joined", func() bool {
		f.mu.Lock()
		defer f.mu.Unlock()
		c = f.clients[ack.EntityID]
		return c != nil
	})
	return c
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
		f.c.vitals.Health = 100 // it is shot at, and lives
		f.mu.Unlock()
		f.step()
		if look != nil && func() bool {
			f.mu.Lock()
			defer f.mu.Unlock() // look may end the test
			return look(i)
		}() {
			return
		}
	}
}

// step is a tick, once the player has read most of the last ones.
func (f *front) step() {
	since := time.Now()
	for l := f.c.link.Load(); l != nil && len(l.out) > outQueue/4; {
		if time.Sleep(100 * time.Microsecond); time.Since(since) > time.Minute {
			f.t.Fatal("the player reads no more")
		}
	}
	f.tick()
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
			if ticks > 0 {
				t.Fatalf("tick %d: gone at %.0f of %.0f, leg %d, seen %v, player %.0f m away, %v", i, j.At, length, j.Leg, j.Seen, f.c.entity.State.Pos.Sub(f.war.spot(j, j.At)).Len(), f.war.News)
			}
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
		if h := at.Len() - f.war.spot(j, j.At).Len(); math.Abs(h) > .6 {
			t.Fatalf("tick %d: %.1f m over the road", i, h)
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
	driver := c.crew[0].ent.ID
	f.at = f.at.Scale(-1) // the other side of the planet
	f.run(20, nil)
	if len(f.war.convoys) != 0 || f.world.Ents[driver] != nil {
		t.Fatal("it is still there")
	}
}

// Who sees a truck sees how many cases are in its hold, and every change of it.
func TestLoadIsSeen(t *testing.T) {
	f := newFront(t)
	j := f.job(false, "C0", f.next("C0"))
	j.Good, j.Cases, j.At = war.Raw, 13, 100
	f.at = f.beside(j, 160, 40)
	var c *convoy
	f.run(200, func(int) bool { c = f.war.convoys[j.ID]; return c != nil })
	if c == nil {
		t.Fatal("no truck")
	}
	truck, escort := c.cars[0].ent.ID, c.cars[1].ent.ID
	told := func(want load) {
		t.Helper()
		f.run(12, nil)
		eventually(t, "told of "+fmt.Sprint(want), func() bool {
			f.heard.Lock()
			defer f.heard.Unlock()
			return f.loads[truck] == want
		})
	}
	told(load{0, 13})
	wait := func(s float64) { f.mu.Lock(); j.Wait = s; f.mu.Unlock() }
	wait(f.war.Rules.Truck.Loading / 2) // half of the time to load it is over
	told(load{0, 6})
	wait(0)
	told(load{0, 13})
	f.mu.Lock()
	c.cars[0].Stacks = append(c.cars[0].Stacks[:0:0], store.Stack{Item: "freight.raw", Qty: 4}, store.Stack{Item: "freight.supply", Qty: 2}, store.Stack{Item: "mat.scrap", Qty: 9})
	f.mu.Unlock()
	told(load{2, 4})
	f.mu.Lock()
	c.cars[0].Stacks = store.Stacks{}
	f.mu.Unlock()
	told(load{})
	f.heard.Lock()
	defer f.heard.Unlock()
	if _, ok := f.loads[escort]; ok {
		t.Error("told of the load of a car without one")
	}
}

// People and lines of a place do what its store lets them, and nothing goes into it or out of it for that.
func TestWorkNeedsFreight(t *testing.T) {
	f := newFront(t)
	f.mu.Lock()
	defer f.mu.Unlock()
	town := slices.IndexFunc(f.war.Places, func(p war.Place) bool { return p.Kind == "town" })
	p := &f.war.Places[town]
	ent := &sim.Ent{ID: 1 << 30, Pos: [3]float64{0, 5000, 0}, Quat: [4]float64{0, 0, 0, 1}}
	r := newResident(ent, [][3]float64{{1, 5000, 0}}, map[int]defs.ResidentJob{0: {Action: "service", When: "work"}, 1: {Action: "load", When: "supply"}})
	r.place = p.ID
	for _, c := range []struct {
		stop        int
		supply, raw float64
		does        bool
	}{{0, 50, 20, true}, {0, 50, .9, false}, {0, f.war.Holds(town, war.Supply), 20, false}, {1, 1, 0, true}, {1, 0, 50, false}} {
		p.Stock = [2]float64{c.supply, c.raw}
		r.next, r.carrying = c.stop, false
		r.show(0)
		f.arrive(&r)
		if does := ent.Flags&protocol.ResidentMask != 0; does != c.does || r.waits == c.does || r.pause <= 0 {
			t.Errorf("stop %d with %v: does it %v, waits %v for %d", c.stop, p.Stock, does, r.waits, r.pause)
		}
		if p.Stock != [2]float64{c.supply, c.raw} {
			t.Errorf("the store has %v", p.Stock)
		}
	}
	// it comes: they begin without a step
	p.Stock[war.Supply] = 5
	f.perform(&r)
	if r.waits || ent.Flags&protocol.ResidentMask != protocol.ResidentActive {
		t.Error("they still wait")
	}
}

// Something in the way: a vehicle is driven round, a person is waited for.
func TestConvoyBlocked(t *testing.T) {
	f := newFront(t)
	j := f.job(false, "C0", f.next("C0"))
	j.At = 200
	f.at = f.beside(j, 300, 0)
	var c *convoy
	f.run(5*sim.TickHz, func(int) bool { c = f.war.convoys[j.ID]; return c != nil && c.speed > 5 })
	if c == nil {
		t.Fatal("no truck")
	}
	// who runs in front of it holds it up, for a while
	stood := 0
	f.run(30*sim.TickHz, func(i int) bool {
		ahead, _ := f.pose(j, j.At+convoyLead+6, c.lane)
		f.at = ahead
		if c.speed > convoyCreep+.01 && i > 5*sim.TickHz {
			t.Fatalf("%.1f m/s into who stands there", c.speed)
		}
		if c.speed == 0 {
			stood++
		}
		return stood > 0 && c.speed > 0
	})
	if c.speed == 0 || stood < 15*sim.TickHz {
		t.Fatalf("held up for %d ticks, %.1f m/s", stood, c.speed)
	}
	// and it goes round who only stands there
	f.at = f.beside(j, j.At+convoyLead+20, 0)
	from := j.At
	f.run(40*sim.TickHz, func(int) bool {
		for _, v := range c.cars {
			if d := sim.Vec(v.ent.Pos).Sub(f.at).Len(); d < 1.6 {
				t.Fatalf("it drives over them, %.1f m, lane %.1f", d, c.lane)
			}
		}
		return j.At > from+60
	})
	if j.At <= from+60 {
		t.Fatalf("it does not go round who stands there: %.0f m, lane %.1f", j.At-from, c.lane)
	}
	f.at = f.beside(j, j.At, 30)
	from = j.At
	f.mu.Lock()
	pos, fwd := f.pose(j, from+80, convoyLane)
	f.stand(f.newVehicle(f.reg.Vehicles[escortDef]), 0, pos, poseQuat(pos, fwd))
	f.mu.Unlock()
	left := 0.0
	f.run(40*sim.TickHz, func(i int) bool {
		left = min(left, c.lane)
		for _, v := range c.cars {
			if d := sim.Vec(v.ent.Pos).Sub(pos).Len(); d < 2.4 {
				t.Fatalf("tick %d: it drives through the rover, %.1f m, lane %.1f", i, d, c.lane)
			}
		}
		return j.At > from+130
	})
	if j.At <= from+130 || left > -1.5 {
		t.Fatalf("it did not go round the rover: at %.0f, lane %.1f", j.At, left)
	}
}

// Nobody holds a truck up for good: not who stands just left of the middle, who shuts both
// sides for the truck but not for the escort before it, so that it stops half way over,
// and not who stands beside a parked rover. Two rovers do.
func TestConvoyBlockedForAWhile(t *testing.T) {
	const right, left, none = convoyLane, -convoyLane * 1.2, 99.0
	for _, c := range []struct {
		person float64
		rovers []float64
		stops  bool
	}{{.4, nil, false}, {0, nil, false}, {-.1, nil, false}, {-.2, nil, false}, {-.3, nil, false}, {-.8, nil, false},
		{left, []float64{right}, false}, {right, []float64{left}, false}, {-.2, []float64{right}, false}, {none, []float64{right, left}, true}} {
		f := newFront(t)
		j := f.job(false, "C0", f.next("C0"))
		j.At = 200
		there := 200 + convoyLead + 40
		f.at = f.beside(j, there, c.person)
		f.mu.Lock()
		for _, lane := range c.rovers {
			pos, fwd := f.pose(j, there, lane)
			f.stand(f.newVehicle(f.reg.Vehicles[escortDef]), 0, pos, poseQuat(pos, fwd))
		}
		f.mu.Unlock()
		f.run(100*sim.TickHz, func(int) bool { return j.At > there+20 })
		if stopped := j.At <= there+20; stopped != c.stops {
			t.Errorf("%+v: it is at %.0f m, they at %.0f m", c, j.At, there)
		}
	}
}

// C305: a truck that is attacked stops and its people fight. When they are dead it stands
// open with its cases, which are in no other place any more.
func TestConvoyRaided(t *testing.T) {
	f := newFront(t)
	j := f.job(false, "C0", f.next("C0"))
	j.At = 300
	all := f.war.All()
	f.at = f.beside(j, 340, 25)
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
		for _, n := range c.crew {
			t.Logf("%s %.0f m away, up %.1f, sees %v, state %v, foe %v, asleep %v", n.ent.Def, vecDist(n.ent.Pos, f.c.entity.State.Pos), f.deckAt(sim.Vec(n.ent.Pos)), f.losBetween(n.ent.Pos, f.c.entity.State.Pos), n.brain.State, f.foe("compact", f.c, f.safeAt(f.c.entity.State.Pos)), n.ent.Asleep)
		}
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
	f.at = f.beside(j, 340, 25)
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
	for _, o := range w.posts[x] { // its own garrison stands where the site says
		f.removeNPC(o.n)
	}
	w.posts[x] = nil
	for i := range 4 { // this one stands off the point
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
	counter, _ := w.counter(x)
	w.marks[id] = append([]defs.Mark{markAt("bay", pos, fwd)}, w.marks[id]...) // the first of them, and far away
	if !slices.ContainsFunc(w.marks[id][1:], func(m defs.Mark) bool { return m.ID == "bay" }) {
		w.marks[id] = append(w.marks[id], markAt("bay", sim.Vec(counter.Pos).Add(fwd.Scale(15)), fwd))
	}
	f.at = sim.Vec(counter.Pos)
	f.run(2, nil)
	ent, refused := f.draw(f.c, id, truckDef)
	if refused != "" || !f.vehicleOf(f.world.Ents[ent]).Loan || w.Places[x].Stock[war.Supply] > 50 {
		t.Fatalf("draw: %q", refused)
	}
	if d := vecDist(f.world.Ents[ent].Pos, counter.Pos); d > 30 {
		t.Fatalf("it stands %.0f m from the counter, where nobody can load it", d)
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
		if f.step(); i > 60*sim.TickHz {
			t.Fatal("still dead")
		}
	}
	back := at // a place without a mark for it: at its middle
	if m, ok := w.mark(x, "spawn"); ok {
		back = sim.Vec(m.Pos)
	}
	if d := f.c.entity.State.Pos.Sub(back).Len(); d > 40 {
		t.Fatalf("came back %.0f m from there", d)
	}
}

// C303: a member who does not choose comes back in its own capital, wherever it fell,
// and a guest at the nearest safe ground.
func TestBackInOnesOwnCapital(t *testing.T) {
	f := newFront(t)
	for _, c := range []struct{ side, fell, home string }{
		{"league", "C0", "L0"}, {"assembly", "L0", "A0"}, {"compact", "A0", "C0"}, {"", "L0", "L0"},
	} {
		f.side(c.side)
		f.at = sim.Vec{}
		f.mu.Lock()
		f.c.entity.State.Pos = f.war.middle(f.war.Find(c.fell))
		sim.Kill(&f.c.vitals)
		f.mu.Unlock()
		for i := 0; f.c.vitals.Dead(); i++ {
			if f.step(); i > 60*sim.TickHz {
				t.Fatal("still dead")
			}
		}
		d := f.c.entity.State.Pos.Sub(f.war.middle(f.war.Find(c.home))).Len()
		if !f.safeAt([3]float64(f.c.entity.State.Pos)) || d > 600 {
			t.Errorf("%q fell at %s and came back %.0f m from %s", c.side, c.fell, d, c.home)
		}
	}
}

// C303: and so when it joins.
func TestJoinsInOnesOwnCapital(t *testing.T) {
	st := openTestStore(t)
	if err := st.PutPlayer(context.Background(), &store.Player{Token: "tok-ana", Name: "Ana", Planet: "frontier", Allegiance: store.Allegiance{Faction: "league"}}); err != nil {
		t.Fatal(err)
	}
	f := frontOn(t, st, "tok-ana")
	f.mu.Lock()
	defer f.mu.Unlock()
	if d := f.c.entity.State.Pos.Sub(f.war.middle(f.war.Find("L0"))).Len(); d > 600 || !f.safeAt([3]float64(f.c.entity.State.Pos)) {
		t.Errorf("joined %.0f m from its capital", d)
	}
}

func markAt(id string, pos, fwd sim.Vec) defs.Mark {
	return defs.Mark{ID: id, Pos: [3]float64(pos), Forward: [3]float64(fwd)}
}

func stacksOf(v *vehicle) *store.Player { return &store.Player{Inventory: v.Stacks} }

func setFaction(c *client, name string) { c.allies.Faction = name }

func (f *front) cmd(op uint16, body string) (status uint8, answer map[string]any) {
	f.t.Helper()
	res := f.doCmd(f.c, protocol.Cmd{Seq: 1, Opcode: op, Data: []byte(body)})
	json.Unmarshal(res.Data, &answer)
	return res.Status, answer
}

// C302, C306: cases bought, carried off in a truck and sold are in one place all the time,
// also in the database: a server that starts from it goes on with the same sum.
func TestFreightAndRestart(t *testing.T) {
	st := openTestStore(t)
	if err := st.PutPlayer(context.Background(), &store.Player{Token: "tok-ana", Name: "Ana", Credits: 5000, Planet: "frontier"}); err != nil {
		t.Fatal(err)
	}
	f := frontOn(t, st, "tok-ana")
	w := f.war
	f.mu.Lock()
	w.NextTrucks, w.NextHome, w.NextAttack, w.Jobs = 1e12, 1e12, 1e12, nil
	f.mu.Unlock()
	town := w.Find(f.next("C0"))
	id := w.Places[town].ID
	// everything there is, in the stores and in what the player has
	sum := func(s *Server, carried int) float64 { return math.Round(s.war.All() + float64(carried)) }
	put := func(at sim.Vec) {
		f.mu.Lock()
		defer f.mu.Unlock()
		f.at = at
		f.c.entity.State.Pos = at
	}
	c0, _ := w.counter(w.Find("C0"))
	put(sim.Vec(c0.Pos))
	made := func() float64 { return w.Sums.Made - w.Sums.Used }
	start := sum(f.Server, 0) - made()
	if st, a := f.cmd(protocol.OpFreight, `{"place":"C0","good":"supply","qty":0}`); st != protocol.StatusOK || a["buy"].(float64) <= a["sell"].(float64) {
		t.Fatalf("asking: %d %v", st, a)
	}
	if st, a := f.cmd(protocol.OpFreight, `{"place":"C0","good":"supply","qty":2}`); st != protocol.StatusOK || a["cases"] != 2. {
		t.Fatalf("buying: %d %v", st, a)
	}
	f.mu.Lock()
	pos := sim.Vec(c0.Pos).Add(sim.Vec{10, 0, 0})
	truck := f.giveVehicle(f.c, f.reg.Vehicles[truckDef])
	f.stand(truck, 0, pos, sim.Quat{0, 0, 0, 1})
	ent := truck.ent.ID
	f.mu.Unlock()
	if st, a := f.cmd(protocol.OpFreight, fmt.Sprintf(`{"place":"C0","good":"supply","qty":90,"vehicle":%d}`, ent)); st != protocol.StatusOK || a["cases"] != 90. {
		t.Fatalf("into the truck: %d %v", st, a)
	}
	if now := sum(f.Server, 92) - made(); math.Abs(now-start) > 1 {
		t.Fatalf("%v cases, had %v", now, start)
	}
	there, _ := w.counter(town)
	put(sim.Vec(there.Pos))
	if _, a := f.cmd(protocol.OpFreight, `{"place":"C0","good":"supply","qty":-1}`); a["reason"] != "out_of_range" {
		t.Fatalf("from far away: %v", a)
	}
	before := f.c.ident.player.Credits
	if st, a := f.cmd(protocol.OpFreight, fmt.Sprintf(`{"place":%q,"good":"supply","qty":-2}`, id)); st != protocol.StatusOK || a["cases"] != -2. || f.c.ident.player.Credits <= before {
		t.Fatalf("selling: %d %v", st, a)
	}
	f.mu.Lock()
	want := sum(f.Server, 90) - made()
	owner, bar := "league", 63.0 // of X1, to find again
	x := w.Find("X1")
	w.Set(x, owner, owner, bar, [2]float64{33, 0}, 5)
	want += 33
	f.mu.Unlock()
	f.persistKeys([]string{f.warKey()})

	g, err := NewPlanet("frontier") // the first was killed: nothing is written any more
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(g.CloseAll)
	if err := g.SetStore(st); err != nil {
		t.Fatal(err)
	}
	held := 0
	for _, v := range g.vehicles {
		held += sim.CountItem(&store.Player{Inventory: v.Stacks}, "freight.supply")
	}
	p := g.war.Places[x]
	if held != 90 || p.Owner != owner || p.Bar < bar || p.Bar > bar+5 {
		t.Fatalf("%d in the truck, X1 %+v", held, p)
	}
	if now := sum(g, held) - (g.war.Sums.Made - g.war.Sums.Used); math.Abs(now-want) > 2 {
		t.Fatalf("%v cases, had %v", now, want)
	}
}

// The faction's store sells what was sent home, to who stands well enough.
func TestFactionStore(t *testing.T) {
	f := newFront(t)
	f.side("compact")
	f.mu.Lock()
	n := f.addNPC2("npc.compact.quartermaster", f.c.entity.State.Pos)
	f.war.Stores["compact"]["ammo.cell"] = 100
	f.war.Stores["compact"]["weapon.dmr"] = 1
	f.mu.Unlock()
	f.c.ident.player.Credits = 100000
	if _, a := f.cmd(protocol.OpFactionStore, fmt.Sprintf(`{"npc":%d,"item":"weapon.dmr","qty":1}`, n)); a["reason"] != "standing" {
		t.Fatalf("without rank: %v", a)
	}
	st, a := f.cmd(protocol.OpFactionStore, fmt.Sprintf(`{"npc":%d,"item":"ammo.cell","qty":60}`, n))
	if st != protocol.StatusOK || f.war.Stores["compact"]["ammo.cell"] != 40 || f.c.ident.player.Credits >= 100000 {
		t.Fatalf("buying: %d %v", st, a)
	}
	if _, a := f.cmd(protocol.OpFactionStore, fmt.Sprintf(`{"npc":%d,"item":"ammo.cell","qty":60}`, n)); a["reason"] != "no_stock" {
		t.Fatalf("more than there is: %v", a)
	}
}

// addNPC2 puts somebody there who does not fight. Under mu.
func (f *front) addNPC2(def string, pos sim.Vec) uint32 {
	e := &sim.Ent{ID: f.nextWorldID(), Kind: sim.EntityKind(protocol.EntityTypeNPC), Pos: [3]float64(pos), Quat: [4]float64{0, 0, 0, 1}, Def: def}
	f.world.Add(e)
	return e.ID
}

// C309: a tick with 18 trucks on the road, each with somebody near, and 40 players. It
// measures only when asked to, on a machine that does nothing else: SA_TICK=1.
func TestWarTick(t *testing.T) {
	if os.Getenv("SA_TICK") == "" {
		t.Skip("SA_TICK=1 measures it")
	}
	f := newFront(t)
	w := f.war
	f.job(false, "C0", f.next("C0"))
	w.Jobs = nil
	for i, l := range w.Links {
		if a, b := w.Places[l.A], w.Places[l.B]; l.Trucks() && a.Owner != "" && a.Owner == b.Owner && len(w.Jobs) < 18 {
			w.Jobs = append(w.Jobs, &war.Job{ID: int64(1000 + i), Faction: a.Owner, Way: []int{l.A, l.B}, At: l.Length * .2, Cases: 20})
		}
	}
	ts := httptest.NewServer(http.HandlerFunc(f.HandleWS))
	defer ts.Close()
	for i := range 39 {
		ws := dialFrom(t, "ws"+strings.TrimPrefix(ts.URL, "http")+"?pack=1&war=1&delta=1", fmt.Sprintf("10.0.0.%d", i+1))
		ws.sendFrame(t, protocol.EncodeHello(protocol.Hello{ClientVer: protocol.VersionPhase29, Name: "P"}))
		go func() {
			for {
				if _, _, err := ws.conn.ReadMessage(); err != nil {
					return
				}
			}
		}()
	}
	eventually(t, "all in", func() bool { f.mu.Lock(); defer f.mu.Unlock(); return len(f.clients) == 40 })
	jobs := slices.Clone(w.Jobs)
	var took []time.Duration
	for i := range 60 * sim.TickHz {
		f.mu.Lock()
		all := slices.SortedFunc(maps.Values(f.clients), func(a, b *client) int { return int(a.id) - int(b.id) })
		if len(all) != 40 {
			f.mu.Unlock() // or closing the server waits for ever
			t.Fatalf("tick %d: %d players are left", i, len(all))
		}
		for k, c := range all {
			j := jobs[k%len(jobs)]
			c.entity.State.Pos, c.entity.State.Vel, c.vitals.Health = f.beside(j, j.At+30, 25+float64(k)), sim.Vec{}, 100
		}
		f.mu.Unlock()
		for _, c := range all { // they have read what they were sent
			for l := c.link.Load(); l != nil && len(l.out) > 0; {
				time.Sleep(100 * time.Microsecond)
			}
		}
		from := time.Now()
		f.tick()
		if i > 5*sim.TickHz {
			took = append(took, time.Since(from))
		}
	}
	slices.Sort(took)
	n := len(took)
	t.Logf("%d convoys, %d of the world's things; a tick: median %v, 99 of 100 under %v, longest %v", len(w.convoys), len(f.worldEnts), took[n/2], took[n*99/100], took[n-1])
	if took[n/2] > 5*time.Millisecond {
		t.Error("a tick takes more than 5 ms")
	}
}
