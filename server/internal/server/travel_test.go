package server

import (
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"slices"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"github.com/gorilla/websocket"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/gateway"
	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// Haven and space on two hosts with a gateway in front, and one pilot who
// flies between them (docs/SERVER-MESH.md "A crossing").

const pilotToken = "tok-kade"

// spaceAt is where the tests put space's origin: not at Haven's centre, so
// that a forgotten shift shows.
var spaceAt = [3]float64{200, -300, 100}

type sector struct {
	*Server
	private *httptest.Server
	mux     *http.ServeMux
	// before runs in front of every call another host makes; false: it has
	// answered itself.
	before atomic.Pointer[func(next http.Handler, w http.ResponseWriter, r *http.Request) bool]
}

func startSector(t *testing.T, st *store.Store, place string, o MeshOptions) *sector {
	t.Helper()
	build := NewHaven
	if place == "space" {
		build = NewSpace
	}
	s, err := build()
	if err != nil {
		t.Fatal(err)
	}
	*s.reg.PlaceByID("space") = defs.Place{ID: "space", Name: "Space", Origin: spaceAt}
	if err := s.reg.RebuildPayload(); err != nil {
		t.Fatal(err)
	}
	x := &sector{Server: s, mux: http.NewServeMux()}
	x.private = httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if f := x.before.Load(); f != nil && strings.HasSuffix(r.URL.Path, "/prepare") && !(*f)(x.mux, w, r) {
			return
		}
		x.mux.ServeHTTP(w, r)
	}))
	t.Cleanup(x.private.Close)
	dsn, _ := meshDSN.Load(st)
	o.DSN, o.Place, o.Addr, o.Lease = dsn.(string), place, strings.TrimPrefix(x.private.URL, "http://"), 3*time.Second
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
	defer cancel()
	if err := s.StartMesh(ctx, o); err != nil {
		t.Fatal(err)
	}
	t.Cleanup(s.CloseAll)
	if err := s.SetStore(st); err != nil {
		t.Fatal(err)
	}
	x.mux.Handle("/mesh/", s.StreamHandler(testSecret))
	if err := s.RecoverArrivals(ctx); err != nil {
		t.Fatal(err)
	}
	run, stop := context.WithCancel(context.Background())
	t.Cleanup(stop)
	go s.Run(run)
	s.MeshState("ready")
	return x
}

type travelRig struct {
	t            *testing.T
	st           *store.Store
	haven, space *sector
	url          string
}

func newTravelRig(t *testing.T, space MeshOptions) *travelRig {
	t.Helper()
	r := &travelRig{t: t, st: openMeshStore(t)}
	r.haven = startSector(t, r.st, "haven", MeshOptions{})
	r.space = startSector(t, r.st, "space", space)
	dsn, _ := meshDSN.Load(r.st)
	db, err := mesh.Open(dsn.(string))
	if err != nil {
		t.Fatal(err)
	}
	g, err := gateway.New(db, testSecret, "haven")
	if err != nil {
		t.Fatal(err)
	}
	ts := httptest.NewServer(g.Handler())
	t.Cleanup(func() { g.Close(); ts.Close(); db.Close() })
	r.url = "ws" + strings.TrimPrefix(ts.URL, "http") + "/ws"

	// A pilot with a ship, a rifle in the bag, one in the bank, one in the hold.
	p := NewDefaultPlayer(r.haven.reg, pilotToken, "Kade", r.haven.StartPosition())
	p.AccountID, p.Credits = "acc1", 321
	var uids []int64
	stacks := []store.Stack{}
	for range 3 {
		it, err := sim.NewInstance(r.haven.reg, "weapon.pulse", "Kade", "", 70)
		if err != nil {
			t.Fatal(err)
		}
		uids = append(uids, it.UID)
		stacks = append(stacks, it)
	}
	p.Inventory = append(p.Inventory, store.Stack{Item: sim.ShipItemID, Qty: 1}, stacks[0])
	if err := r.st.PutPlayer(context.Background(), &p); err != nil {
		t.Fatal(err)
	}
	for id, st := range map[string]store.Stack{bankKey(pilotToken): stacks[1], cargoKey(pilotToken, sim.ShipItemID): stacks[2]} {
		item := sim.ShipItemID
		if strings.HasPrefix(id, "bank:") {
			item = bankItem
		}
		if err := r.st.PutStructure(context.Background(), &store.Structure{ID: id, Owner: pilotToken, Item: item, Planet: "haven", Stacks: store.Stacks{st}}); err != nil {
			t.Fatal(err)
		}
	}
	t.Cleanup(func() { r.wantOnce(uids) })
	return r
}

// wantOnce checks what must hold after every test: every item is in the
// database once, and credits are what they were.
func (r *travelRig) wantOnce(uids []int64) {
	r.haven.CloseAll()
	r.space.CloseAll()
	rows, err := r.st.DB.Query(`SELECT inventory::text FROM player UNION ALL SELECT stacks::text FROM structure`)
	if err != nil {
		r.t.Fatal(err)
	}
	defer rows.Close()
	n := map[int64]int{}
	for rows.Next() {
		var doc string
		if err := rows.Scan(&doc); err != nil {
			r.t.Fatal(err)
		}
		for _, uid := range uids {
			n[uid] += strings.Count(doc, fmt.Sprintf(`"uid":%d,`, uid)) + strings.Count(doc, fmt.Sprintf(`"uid": %d,`, uid))
		}
	}
	for _, uid := range uids {
		if n[uid] != 1 {
			r.t.Errorf("item %d is in the database %d times", uid, n[uid])
		}
	}
	var credits, bad int
	r.scan(&credits, `SELECT credits FROM player WHERE token = $1`, pilotToken)
	r.scan(&bad, `SELECT count(*) FROM player p WHERE arrival_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM mesh_transfer t WHERE t.id = p.arrival_id AND t.state = 'committed')`)
	if credits != 321 || bad != 0 {
		r.t.Errorf("%d credits, %d arrivals without a transfer", credits, bad)
	}
}

func (r *travelRig) scan(to any, q string, args ...any) {
	r.t.Helper()
	if err := r.st.DB.QueryRow(q, args...).Scan(to); err != nil {
		r.t.Fatal(err)
	}
}

func (r *travelRig) place() (p string) {
	r.t.Helper()
	r.scan(&p, `SELECT planet FROM player WHERE token = $1`, pilotToken)
	return p
}

// flyer is a game that plays: it reads everything, and sends an input a tick
// with full thrust, whatever happens.
type flyer struct {
	t    *testing.T
	conn *websocket.Conn
	wmu  sync.Mutex
	stop chan struct{}

	mu       sync.Mutex
	seq      uint16
	hellos   int
	id, ship uint32
	seen     []protocol.Transfer
	at       []time.Time
	data     []uint16
	acks     []uint16
	path     []sim.Vec // of the ship, in the place it is in
	arrived  []int     // len(path) at each arrival
	stray    int       // rows of a world it has left
	err      error
	quiet    atomic.Bool // sends nothing
}

func fly(t *testing.T, url, query string) *flyer { return flyAs(t, url, query, pilotToken, "Kade") }

func flyAs(t *testing.T, url, query, token, name string) *flyer {
	t.Helper()
	conn, _, err := websocket.DefaultDialer.Dial(url+query, nil)
	if err != nil {
		t.Fatal(err)
	}
	conn.SetReadLimit(protocol.MaxServerMessageSize)
	f := &flyer{t: t, conn: conn, stop: make(chan struct{})}
	t.Cleanup(func() { conn.Close() })
	f.send(protocol.EncodeHello(protocol.Hello{ClientVer: protocol.VersionPhase29, Token: token, Name: name}))
	go f.read()
	eventually(t, "the join", func() bool { f.mu.Lock(); defer f.mu.Unlock(); return len(f.acks) > 0 })
	go func() {
		for {
			select {
			case <-f.stop:
				return
			case <-time.After(50 * time.Millisecond):
			}
			if f.quiet.Load() {
				continue
			}
			f.mu.Lock()
			f.seq++
			in := protocol.Input{MoveX: 1, Seq: f.seq, Mode: 1}
			f.mu.Unlock()
			f.send(protocol.EncodeInput(in))
		}
	}()
	return f
}

func (f *flyer) send(b []byte) {
	f.wmu.Lock()
	defer f.wmu.Unlock()
	f.conn.SetWriteDeadline(time.Now().Add(testTimeout))
	_ = f.conn.WriteMessage(websocket.BinaryMessage, b)
}

func (f *flyer) read() {
	defer close(f.stop)
	for {
		_, b, err := f.conn.ReadMessage()
		f.mu.Lock()
		if err != nil {
			f.err = err
			f.mu.Unlock()
			return
		}
		var ready string
		switch protocol.TypeOf(b) {
		case protocol.MsgHelloAck:
			ha, _ := protocol.DecodeHelloAck(b[2:])
			f.id, f.hellos, f.ship, f.seq = ha.EntityID, f.hellos+1, 0, 0
		case protocol.MsgPlaceData:
			f.data = append(f.data, protocol.TypeOf(b[2:]))
		case protocol.MsgTransfer:
			tr, _ := protocol.DecodeTransfer(b[2:])
			f.seen, f.at = append(f.seen, tr), append(f.at, time.Now())
			if tr.Phase == protocol.PhaseArrive {
				f.id, f.ship = tr.IDs[f.id], tr.IDs[f.ship]
				f.arrived = append(f.arrived, len(f.path))
				ready = tr.ID
			}
		case protocol.MsgSnapshot:
			sn, err := protocol.DecodeSnapshot(b[2:])
			if err != nil {
				f.t.Errorf("snapshot: %v", err)
			}
			f.acks = append(f.acks, sn.AckSeq)
			mine := false
			for _, e := range sn.Entities {
				if e.ID == f.id {
					f.ship, mine = e.ParentID, true
				}
			}
			for _, e := range sn.Entities {
				if e.ID == f.ship && f.ship != 0 {
					f.path = append(f.path, sim.Vec{float64(e.Pos[0]), float64(e.Pos[1]), float64(e.Pos[2])})
				}
			}
			if !mine {
				f.stray++
			}
		}
		f.mu.Unlock()
		if ready != "" {
			f.send(protocol.EncodeTransferReady(ready))
		}
	}
}

func (f *flyer) phases() (out []string) {
	f.mu.Lock()
	defer f.mu.Unlock()
	for _, tr := range f.seen {
		out = append(out, strings.TrimSuffix(tr.Phase+":"+tr.Reason, ":"))
	}
	return out
}

func (f *flyer) await(phase string, n int) {
	f.t.Helper()
	end := time.Now().Add(15 * time.Second)
	for {
		got := 0
		for _, p := range f.phases() {
			if p == phase {
				got++
			}
		}
		if got >= n {
			return
		}
		if time.Now().After(end) {
			f.t.Fatalf("no %s (%d wanted); had %v, connection: %v", phase, n, f.phases(), f.err)
		}
		time.Sleep(5 * time.Millisecond)
	}
}

func (s *sector) pilot() *client { return s.player(pilotToken) }

func (s *sector) player(token string) *client {
	s.mu.Lock()
	defer s.mu.Unlock()
	for _, c := range s.clients {
		if c.ident.token == token {
			return c
		}
	}
	return nil
}

// launch puts the pilot into their ship at pos, nose and speed along dir.
func (r *travelRig) launch(s *sector, pos, dir sim.Vec, speed float64) {
	r.t.Helper()
	r.launchAs(pilotToken, s, pos, dir, speed)
}

func (r *travelRig) launchAs(token string, s *sector, pos, dir sim.Vec, speed float64) {
	r.t.Helper()
	c := s.player(token)
	if c == nil {
		r.t.Fatal("no pilot to launch")
	}
	eventually(r.t, "the ship is there", func() bool {
		s.mu.Lock()
		defer s.mu.Unlock()
		for _, e := range s.worldEnts {
			if v, ok := e.Data.(*sim.ShipState); ok && v.Owner == token {
				s.freeSeat(c)
				v.Seats[1] = c.id
				c.seat, c.seatVehicle = 1, e.ID
				right := sim.Vec{0, 0, 1}
				up := sim.Vec{dir[1]*right[2] - dir[2]*right[1], dir[2]*right[0] - dir[0]*right[2], dir[0]*right[1] - dir[1]*right[0]}
				right = sim.Vec{up[1]*dir[2] - up[2]*dir[1], up[2]*dir[0] - up[0]*dir[2], up[0]*dir[1] - up[1]*dir[0]}
				e.Pos, e.Vel, e.Quat = [3]float64(pos), [3]float64(dir.Scale(speed)), [4]float64(sim.QuatFromBasis(right, up, dir))
				v.Grounded, v.Space, v.Omega = false, true, sim.Vec{}
				return true
			}
		}
		return false
	})
}

var up = sim.Vec{0, 1, 0}

func offset() sim.Vec { return sim.Vec(spaceAt).Scale(-1) } // Haven to space

func TestTravelThereAndBack(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	f := fly(t, r.url, "?mesh=1")
	c := r.haven.pilot()
	r.haven.mu.Lock()
	c.vitals.Health, c.entity.Magazine, c.entity.EquippedWeapon = 63, 7, "weapon.pulse#1"
	c.cooldowns = map[string]time.Time{"use.medkit": time.Now().Add(time.Minute)}
	r.haven.mu.Unlock()
	epoch := c.ident.mesh.char.Epoch
	r.launch(r.haven, up.Scale(1440), up, 40)
	f.await(protocol.PhaseArrive, 1)
	eventually(t, "the first save", func() bool {
		var n int
		r.scan(&n, `SELECT count(*) FROM player WHERE planet = 'space' AND arrival_id IS NULL AND safe_place IS NOT NULL`)
		return n == 1
	})
	if got := f.phases(); !slices.Equal(got, []string{"approach", "hold", "arrive"}) {
		t.Fatalf("phases there: %v", got)
	}
	n := r.space.pilot()
	if n == nil || r.haven.pilot() != nil {
		t.Fatal("the pilot is not in space, and only there")
	}
	r.space.mu.Lock()
	if n.vitals.Health != 63 || n.entity.Magazine != 7 || n.coolingFor("use.medkit", time.Now()) < 40 || n.ident.mesh.char.Epoch != epoch+1 {
		t.Errorf("arrived with health %d, %d rounds, cooldown %v, epoch %d after %d", n.vitals.Health, n.entity.Magazine,
			n.coolingFor("use.medkit", time.Now()), n.ident.mesh.char.Epoch, epoch)
	}
	if b, h := r.space.banks[bankKey(pilotToken)], r.space.cargo[cargoKey(pilotToken, sim.ShipItemID)]; b == nil || h == nil || len(b.Stacks) != 1 || len(h.Stacks) != 1 {
		t.Error("the bank or the hold did not come along")
	}
	r.space.mu.Unlock()
	r.haven.mu.Lock()
	for _, e := range r.haven.world.Ents {
		if v, ok := e.Data.(*sim.ShipState); ok {
			t.Errorf("a ship of %q is still at Haven", v.OwnerName)
		}
	}
	if len(r.haven.banks)+len(r.haven.cargo)+len(r.haven.seats) != 0 {
		t.Error("Haven kept the bank, the hold or the login")
	}
	r.haven.mu.Unlock()

	// Nothing to step out onto, and nowhere to put a thing down.
	time.Sleep(300 * time.Millisecond)
	f.send(protocol.EncodeDisembark())
	time.Sleep(200 * time.Millisecond)
	r.space.mu.Lock()
	if n.seat != 1 {
		t.Error("the pilot left the ship in space")
	}
	r.space.mu.Unlock()

	time.Sleep(travelRetry - time.Since(n.arrivedAt)) // not back at once
	centre := offset()
	r.launch(r.space, centre.Add(up.Scale(1450)), up.Scale(-1), 40)
	f.await(protocol.PhaseArrive, 2)
	eventually(t, "the save at Haven", func() bool { return r.place() == "haven" })
	time.Sleep(200 * time.Millisecond)

	f.mu.Lock()
	defer f.mu.Unlock()
	if f.hellos != 1 || f.err != nil || f.stray != 0 {
		t.Errorf("%d hello_ack, connection %v, %d snapshots without the pilot", f.hellos, f.err, f.stray)
	}
	if want := []uint16{protocol.MsgColliders, protocol.MsgProps, protocol.MsgTerrain, protocol.MsgColliders, protocol.MsgProps}; !slices.Equal(f.data, want) {
		t.Errorf("place data %v, want %v", f.data, want)
	}
	for i, want := range []sim.Vec{offset(), offset().Scale(-1)} {
		k := f.arrived[i]
		var tr protocol.Transfer
		for _, s := range f.seen {
			if s.Phase == protocol.PhaseArrive {
				if i--; i < 0 {
					tr = s
					break
				}
			}
		}
		if tr.Offset == nil || sim.Vec(*tr.Offset) != want {
			t.Fatalf("offset %v, want %v", tr.Offset, want)
		}
		// One path: no jump longer than the ship flew while it was held.
		if jump := f.path[k].Sub(f.path[k-1].Add(want)).Len(); jump > 80*0.5 {
			t.Errorf("the ship jumped %.1f m", jump)
		} else {
			t.Logf("across the border in one step of %.1f m", jump)
		}
	}
	for i := 1; i < len(f.acks); i++ {
		if d := int16(f.acks[i] - f.acks[i-1]); d < 0 {
			t.Fatalf("acknowledged %d after %d", f.acks[i], f.acks[i-1])
		}
	}
	for i := range f.seen {
		if f.seen[i].Phase == protocol.PhaseHold {
			t.Logf("held for %v", f.at[i+1].Sub(f.at[i]))
		}
	}
}

// F1: no room. The ship keeps flying, stops at the wall, and crosses when
// there is room again.
func TestTravelFull(t *testing.T) {
	r := newTravelRig(t, MeshOptions{Capacity: 1})
	r.space.mu.Lock()
	r.space.mesh.expect["somebody"] = &expected{chars: []string{"x"}, until: time.Now().Add(time.Hour)}
	r.space.mu.Unlock()
	f := fly(t, r.url, "?mesh=1")
	r.launch(r.haven, up.Scale(1570), up, 40)
	f.await("refused:full", 1)
	time.Sleep(1500 * time.Millisecond)
	f.mu.Lock()
	h := f.path[len(f.path)-1].Len()
	f.mu.Unlock()
	if h < 1590 || h > 1601 {
		t.Errorf("the ship is at %.0f m, want it at the wall", h)
	}
	r.space.mu.Lock()
	delete(r.space.mesh.expect, "somebody")
	r.space.mu.Unlock()
	f.await(protocol.PhaseArrive, 1)
	if got := f.phases(); !slices.Equal(got, []string{"refused:full", "approach", "hold", "arrive"}) {
		t.Errorf("phases: %v", got)
	}
}

// A game that did not ask to cross, and a ship with somebody else aboard.
func TestTravelNotAllowed(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	f := fly(t, r.url, "")
	r.launch(r.haven, up.Scale(1590), up, 40)
	time.Sleep(1500 * time.Millisecond)
	if h := sim.Vec(r.haven.pilot().shipPos).Len(); len(f.phases()) != 0 || h < 1590 || h > 1601 {
		t.Errorf("phases %v at %.0f m", f.phases(), h)
	}
	r.haven.mu.Lock()
	v := r.haven.world.Ents[r.haven.clients[f.id].seatVehicle].Data.(*sim.ShipState)
	v.Seats[2] = 999
	r.haven.clients[f.id].link.Load().travel = true
	r.haven.mu.Unlock()
	f.await("refused:unavailable", 1)
}

func (r *travelRig) intercept(s *sector, f func(next http.Handler, w http.ResponseWriter, r *http.Request) bool) {
	s.before.Store(&f)
}

// F3, F20: the destination dies, or has no place any more, when the ship is
// handed over. The pilot flies on at the source on the same connection.
func TestTravelDestinationDies(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	r.intercept(r.space, func(_ http.Handler, w http.ResponseWriter, _ *http.Request) bool {
		panic(http.ErrAbortHandler)
	})
	f := fly(t, r.url, "?mesh=1")
	r.launch(r.haven, up.Scale(1480), up, 40)
	f.await("refused:unavailable", 1)
	f.mu.Lock()
	for i := range f.seen {
		if f.seen[i].Phase == protocol.PhaseHold {
			if d := f.at[i+1].Sub(f.at[i]); d > 2*time.Second {
				t.Errorf("held for %v", d)
			}
		}
	}
	n := len(f.path)
	f.mu.Unlock()
	time.Sleep(600 * time.Millisecond)
	f.mu.Lock()
	moved, hellos := f.path[len(f.path)-1].Sub(f.path[n-1]).Len(), f.hellos
	f.mu.Unlock()
	if moved < 10 || hellos != 1 {
		t.Errorf("flew %.1f m afterwards, %d joins", moved, hellos)
	}
	// The host still works: a command is answered, and it holds the character.
	f.send(protocol.EncodeTransferReady("something else"))
	if c := r.haven.pilot(); c == nil || c.frozen.Load() || r.place() != "haven" {
		t.Error("Haven does not have the pilot")
	}
	// And the next try succeeds.
	r.space.before.Store(nil)
	f.await(protocol.PhaseArrive, 1)
}

// F7: the destination commits and its answer is lost.
func TestTravelLostAnswer(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	r.intercept(r.space, func(next http.Handler, w http.ResponseWriter, q *http.Request) bool {
		next.ServeHTTP(httptest.NewRecorder(), q)
		panic(http.ErrAbortHandler)
	})
	f := fly(t, r.url, "?mesh=1")
	r.launch(r.haven, up.Scale(1480), up, 40)
	f.await(protocol.PhaseArrive, 1)
	eventually(t, "Haven let go", func() bool { return r.haven.pilot() == nil })
	if r.space.pilot() == nil || r.place() != "space" {
		t.Error("the pilot is not in space")
	}
}

// F15, F16: the line breaks while the ship is held. A second login waits for
// the outcome and finds the character where it is.
func TestTravelDisconnectWhileHeld(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	held, on := make(chan struct{}), make(chan struct{})
	var once sync.Once
	r.intercept(r.space, func(_ http.Handler, w http.ResponseWriter, q *http.Request) bool {
		once.Do(func() { close(held) })
		<-on
		return true
	})
	f := fly(t, r.url, "?mesh=1")
	r.launch(r.haven, up.Scale(1480), up, 40)
	<-held
	f.conn.NetConn().Close()
	time.AfterFunc(700*time.Millisecond, func() { close(on) })
	g := fly(t, r.url, "?mesh=1")
	c := r.space.pilot()
	if c == nil || r.haven.pilot() != nil {
		t.Fatal("the pilot did not come back in space")
	}
	g.mu.Lock()
	defer g.mu.Unlock()
	if g.ship == 0 || g.id != c.id {
		t.Errorf("came back as %d in ship %d", g.id, g.ship)
	}
}

// F6, F27: the destination commits and dies before its first save. The next
// host has the ship, the seat and the health as they were.
func TestTravelRecovered(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	f := fly(t, r.url, "?mesh=1")
	c := r.haven.pilot()
	r.haven.mu.Lock()
	c.vitals.Health = 44
	r.haven.mu.Unlock()
	r.space.structWriteMu.Lock() // no save gets through
	r.launch(r.haven, up.Scale(1480), up, 40)
	f.await(protocol.PhaseArrive, 1)
	crash(r.space.Server)
	r.space.structWriteMu.Unlock()
	r.space.private.CloseClientConnections()
	next := startSector(t, r.st, "space", MeshOptions{})
	r.space = next
	n := next.pilot()
	if n == nil {
		t.Fatal("nobody arrived again")
	}
	next.mu.Lock()
	h, seat := n.vitals.Health, n.seat
	at := sim.Vec(n.shipPos).Sub(offset()).Len()
	next.mu.Unlock()
	if h < 44 || h > 50 || seat != 1 || at < 1495 {
		t.Errorf("arrived with health %d in seat %d at %.0f m", h, seat, at)
	}
	g := fly(t, r.url, "?mesh=1")
	if g.id != n.id {
		t.Errorf("the new login is %d, the body %d", g.id, n.id)
	}
	eventually(t, "the first save", func() bool {
		var left int
		r.scan(&left, `SELECT count(*) FROM player WHERE arrival_id IS NOT NULL`)
		return left == 0
	})
}

// Somebody who logs out in space comes back in their ship, where it was.
func TestTravelLoginInSpace(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	r.space.streamStay, r.space.mesh.stay = 200*time.Millisecond, 200*time.Millisecond
	f := fly(t, r.url, "?mesh=1")
	r.launch(r.haven, up.Scale(1480), up, 40)
	f.await(protocol.PhaseArrive, 1)
	time.Sleep(500 * time.Millisecond)
	f.conn.WriteControl(websocket.CloseMessage, websocket.FormatCloseMessage(websocket.CloseNormalClosure, ""), time.Now().Add(time.Second))
	eventually(t, "the pilot and the ship are gone", func() bool {
		r.space.mu.Lock()
		defer r.space.mu.Unlock()
		return len(r.space.clients) == 0 && len(r.space.world.Ents) == 0
	})
	f.mu.Lock()
	last := f.path[len(f.path)-1]
	f.mu.Unlock()
	g := fly(t, r.url, "?mesh=1")
	eventually(t, "a snapshot with the ship", func() bool { g.mu.Lock(); defer g.mu.Unlock(); return len(g.path) > 0 })
	g.mu.Lock()
	defer g.mu.Unlock()
	if d := g.path[0].Sub(last).Len(); d > 10 {
		t.Errorf("the ship is %.0f m from where it was", d)
	}
}

// A snapshot that is not what it should be moves nobody.
func TestTravelBadSnapshot(t *testing.T) {
	s, err := NewSpace()
	if err != nil {
		t.Fatal(err)
	}
	good := shipSnapshot{Crew: []traveller{{CharacterID: "a", Seat: 1}}}
	for name, change := range map[string]func(*shipSnapshot) int{
		"version":      func(*shipSnapshot) int { return 2 },
		"nobody":       func(x *shipSnapshot) int { x.Crew = nil; return 1 },
		"seat":         func(x *shipSnapshot) int { x.Crew[0].Seat = 9; return 1 },
		"unknown item": func(x *shipSnapshot) int { x.Crew[0].Row.Inventory = store.Stacks{{Item: "nope", Qty: 1}}; return 1 },
		"twice": func(x *shipSnapshot) int {
			it := store.Stack{Item: "weapon.pulse", Qty: 1, UID: 5}
			x.Crew[0].Row.Inventory = store.Stacks{it}
			x.Crew[0].Storage = []store.Structure{{ID: "bank", Stacks: store.Stacks{it}}}
			return 1
		},
	} {
		x := good
		x.Crew = slices.Clone(good.Crew)
		v := change(&x)
		raw, _ := json.Marshal(x)
		if _, err := s.readSnapshot(v, raw); err == nil {
			t.Errorf("%s: taken", name)
		}
	}
	raw, _ := json.Marshal(good)
	if _, err := s.readSnapshot(1, raw); err != nil {
		t.Errorf("a good one: %v", err)
	}
}
