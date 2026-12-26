package server

import (
	"context"
	"encoding/json"
	"fmt"
	"math"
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
	"space-adventure/server/internal/limits"
	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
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
	// Haven turns, nine times as fast as it will: its border moves at 30 m/s.
	s.reg.PlaceByID("haven").Day = &defs.Day{Length: 600, Pole: terrain.Normalize(terrain.Vec{0, .6, -.8})}
	if place == "space" && len(s.ferries.lines) != 0 {
		t.Fatal("open space flies Haven's shuttles")
	}
	s.ferries.lines = nil // no shuttle among the ships that are counted
	// A ship for three: no player's has more than one seat now, the scheduled shuttle does.
	ship := s.reg.Vehicles[sim.ShipID]
	ship.Seats = append(ship.Seats, ship.Seats[0], ship.Seats[0])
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
	gate         *gateway.Gateway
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
	r.gate = g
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
	p.Inventory = append(p.Inventory, stacks[0])
	if err := r.st.PutPlayer(context.Background(), &p); err != nil {
		t.Fatal(err)
	}
	if err := r.st.PutStructure(context.Background(), &store.Structure{ID: bankKey(pilotToken), Owner: pilotToken, Item: bankItem, Planet: "haven", Stacks: store.Stacks{stacks[1]}}); err != nil {
		t.Fatal(err)
	}
	p.Planet = "haven"
	r.ship(&p, stacks[2])
	t.Cleanup(func() { r.wantOnce(uids) })
	return r
}

// loanerOf is the loaner c sits in, or no vehicle's id.
func (s *Server) loanerOf(c *client) uint32 {
	if v := s.vehicleOf(s.world.Ents[c.seatVehicle]); v != nil && v.temp && c.seat == 1 {
		return v.ent.ID
	}
	return math.MaxUint32
}

// ship gives p one, towed: it stands where p comes in, or in space high over Haven.
func (r *travelRig) ship(p *store.Player, hold ...store.Stack) {
	r.t.Helper()
	v := store.Vehicle{ID: "ship-" + p.Name, Def: sim.ShipID, Owner: p.CharacterID, OwnerName: p.Name, Planet: p.Planet,
		State: store.VehicleTowed, Port: defs.NoPort, Health: 400, Stacks: hold, MadeMs: 1, UsedMs: time.Now().UnixMilli()}
	if p.Planet == "space" {
		v.State, v.Port, v.Pos, v.Quat = store.VehicleWorld, "", [3]float64{0, 9000, 0}, [4]float64{0, 0, 0, 1}
	}
	if err := store.MakeVehicle(context.Background(), r.st.DB, &v); err != nil {
		r.t.Fatal(err)
	}
	for _, s := range []*sector{r.haven, r.space} { // they have read their vehicles already
		if s.Place() == p.Planet {
			s.mu.Lock()
			err := s.loadVehicle(v)
			s.mu.Unlock()
			if err != nil {
				r.t.Fatal(err)
			}
		}
	}
}

// wantOnce checks what must hold after every test: every item is in the
// database once, and credits are what they were.
func (r *travelRig) wantOnce(uids []int64) {
	r.haven.CloseAll()
	r.space.CloseAll()
	rows, err := r.st.DB.Query(`SELECT inventory::text FROM player UNION ALL SELECT stacks::text FROM structure UNION ALL SELECT stacks FROM vehicle`)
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
	r.scan(&bad, `SELECT count(*) FROM (SELECT arrival_id FROM player UNION ALL SELECT arrival_id FROM vehicle) p
		WHERE arrival_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM mesh_transfer t WHERE t.id = p.arrival_id AND t.state = 'committed')`)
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
	line     []protocol.Queue // what it was told about its place there
	at       []time.Time
	data     []uint16
	acks     []uint16
	path     []sim.Vec // of the ship, in the place it is in
	arrived  []int     // len(path) at each arrival
	stray    int       // rows of a world it has left
	err      error
	party    string       // the last roster: name@id, name>place or name-, in order
	vehicles []vehicleRow // the last list
	lists    int
	taken    []takenNote
	alarms   []alarm
	quiet    atomic.Bool // sends nothing
	mask     atomic.Uint32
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
			in := protocol.Input{MoveX: 1, Seq: f.seq, Mode: 1, ActionMask: uint16(f.mask.Load())}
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
		switch protocol.TypeOf(b) {
		case protocol.MsgHelloAck:
			ha, _ := protocol.DecodeHelloAck(b[2:])
			f.id, f.hellos, f.ship, f.seq = ha.EntityID, f.hellos+1, 0, 0
		case protocol.MsgQueue:
			q, _ := protocol.DecodeQueue(b[2:])
			f.line = append(f.line, q)
		case protocol.MsgPlaceData:
			f.data = append(f.data, protocol.TypeOf(b[2:]))
		case protocol.MsgTransfer:
			tr, _ := protocol.DecodeTransfer(b[2:])
			if tr.Phase == protocol.PhaseArrive {
				// Before await sees it: the gateway drops what is done before.
				f.send(protocol.EncodeTransferReady(tr.ID))
			}
			f.seen, f.at = append(f.seen, tr), append(f.at, time.Now())
			if tr.Phase == protocol.PhaseArrive {
				f.id, f.ship = tr.IDs[f.id], tr.IDs[f.ship]
				f.arrived = append(f.arrived, len(f.path))
			}
		case protocol.MsgEvent:
			switch ev, _ := protocol.DecodeEvent(b[2:]); ev.EventID {
			case protocol.EventPartyUpdate:
				f.party = rosterText(ev.Data)
			case protocol.EventVehicles:
				f.vehicles = nil
				if err := json.Unmarshal(ev.Data, &f.vehicles); err != nil {
					f.t.Errorf("vehicles: %v", err)
				}
				f.lists++
			case protocol.EventVehicleTaken:
				var n takenNote
				if err := json.Unmarshal(ev.Data, &n); err != nil {
					f.t.Errorf("vehicle_taken: %v", err)
				}
				f.taken = append(f.taken, n)
			case protocol.EventVehicleAlarm:
				var a alarm
				if err := json.Unmarshal(ev.Data, &a); err != nil {
					f.t.Errorf("vehicle_alarm: %v", err)
				}
				f.alarms = append(f.alarms, a)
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
			if v, ok := e.Data.(*sim.ShipState); ok && s.vehicleOf(e).Owner == c.char {
				s.freeSeat(c)
				v.Seats[1] = c.id
				c.seat, c.seatVehicle = 1, e.ID
				right := sim.Vec{0, 0, 1}
				up := sim.Vec{dir[1]*right[2] - dir[2]*right[1], dir[2]*right[0] - dir[0]*right[2], dir[0]*right[1] - dir[1]*right[0]}
				right = sim.Vec{up[1]*dir[2] - up[2]*dir[1], up[2]*dir[0] - up[0]*dir[2], up[0]*dir[1] - up[1]*dir[0]}
				e.Pos, e.Vel, e.Quat = [3]float64(pos), [3]float64(dir.Scale(speed)), [4]float64(sim.QuatFromBasis(right, up, dir))
				v.Grounded, v.Space, v.Omega = false, true, sim.Vec{}
				c.sat, c.shipPos, c.shipQuat = s.seatedIn(c, s.vehicleOf(e)), e.Pos, e.Quat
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
	r.space.mu.Lock()
	r.space.builders = nil // as if they had never built when it started
	r.space.mu.Unlock()
	r.launch(r.haven, up.Scale(2790), up, 40)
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
	if n == nil {
		t.Fatal("the pilot is not in space")
	}
	eventually(t, "Haven let go", func() bool { return r.haven.pilot() == nil })
	r.space.mu.Lock()
	if n.vitals.Health != 63 || n.entity.Magazine != 7 || n.coolingFor("use.medkit", time.Now()) < 40 || n.ident.mesh.char.Epoch != epoch+1 {
		t.Errorf("arrived with health %d, %d rounds, cooldown %v, epoch %d after %d", n.vitals.Health, n.entity.Magazine,
			n.coolingFor("use.medkit", time.Now()), n.ident.mesh.char.Epoch, epoch)
	}
	if b, h := r.space.banks[bankKey(pilotToken)], r.space.vehicles["ship-Kade"]; b == nil || h == nil || len(b.Stacks) != 1 || len(h.Stacks) != 1 {
		t.Error("the bank or the hold did not come along")
	}
	if r.space.builders[pilotToken] != n.char {
		t.Error("a machine they build there will not know their vehicle")
	}
	r.space.mu.Unlock()
	r.haven.mu.Lock()
	for _, e := range r.haven.world.Ents {
		if v, ok := e.Data.(*sim.ShipState); ok && !r.haven.vehicleOf(e).temp {
			t.Errorf("a ship of %q is still at Haven", v.Name)
		}
	}
	if len(r.haven.banks)+len(r.haven.seats) != 0 || r.haven.vehicles["ship-Kade"] != nil {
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
	r.launch(r.space, centre.Add(up.Scale(2800)), up.Scale(-1), 40)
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
		if tr.Offset == nil || tr.Turn == nil || tr.Spin == nil || math.Abs(sim.Vec(*tr.Offset).Len()-want.Len()) > 1e-6 {
			t.Fatalf("offset %v, turn %v, spin %v, want %v and both", tr.Offset, tr.Turn, tr.Spin, want)
		}
		if s := sim.Vec(*tr.Spin).Len(); math.Abs(s-2*math.Pi/600) > 1e-9 {
			t.Errorf("a spin of %v", s)
		}
		// One path: no jump longer than the ship flew while it was held.
		if jump := f.path[k].Sub(sim.Rotate(*tr.Turn, f.path[k-1]).Add(*tr.Offset)).Len(); jump > 80*0.5 {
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

// aboard puts token's character into seat of the pilot's ship.
func (r *travelRig) aboard(s *sector, token string, seat uint16) {
	r.t.Helper()
	pilot, c := s.pilot(), s.player(token)
	s.mu.Lock()
	defer s.mu.Unlock()
	_, bank := s.vehicleByID(pilot.seatVehicle)
	if bank == nil || c == nil || bank.Seats[seat] != 0 {
		r.t.Fatalf("no seat %d for %s", seat, token)
	}
	s.freeSeat(c)
	bank.Seats[seat] = c.id
	c.seat, c.seatVehicle = seat, pilot.seatVehicle
}

// A crew goes together, there and back, each on their own connection; one
// whose line broke goes along. The ship stays its owner's.
func TestTravelCrew(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	r.character("tok-wren", "Wren", "haven")
	r.character("tok-sol", "Sol", "haven")
	f, w := fly(t, r.url, "?mesh=1"), flyAs(t, r.url, "?mesh=1", "tok-wren", "Wren")
	sol := flyAs(t, r.url, "?mesh=1", "tok-sol", "Sol")
	r.launch(r.haven, up.Scale(r.haven.mesh.here.Leave-200), up, 40)
	r.aboard(r.haven, "tok-wren", 2)
	r.aboard(r.haven, "tok-sol", 3)
	sol.conn.NetConn().Close()
	for _, x := range []*flyer{f, w} {
		x.await(protocol.PhaseArrive, 1)
		if got := x.phases(); !slices.Equal(got, []string{"approach", "hold", "arrive"}) {
			t.Errorf("phases: %v", got)
		}
	}
	eventually(t, "everybody has let go and arrived", func() bool {
		var n int
		r.scan(&n, `SELECT count(*) FROM player WHERE planet = 'space' AND arrival_id IS NULL AND owner_epoch = 2`)
		return n == 3
	})
	pilot := r.space.pilot()
	r.space.mu.Lock()
	ship, bank := r.space.vehicleByID(pilot.seatVehicle)
	if ship == nil || r.space.vehicleOf(ship).Owner != pilot.char || len(r.space.world.Ents) != 1 {
		t.Fatalf("the ship in space: %+v of %d", ship, len(r.space.world.Ents))
	}
	for seat, token := range map[uint16]string{1: pilotToken, 2: "tok-wren", 3: "tok-sol"} {
		if c := r.space.clients[bank.Seats[seat]]; c == nil || c.ident.token != token || c.seat != seat {
			t.Errorf("seat %d has %+v", seat, c)
		}
	}
	r.space.mu.Unlock()
	// Destination arrival and the source host's in-memory cleanup run
	// independently. Verify both before sending the crew back.
	eventually(t, "Haven releases all departing clients and seats", func() bool {
		r.haven.mu.Lock()
		defer r.haven.mu.Unlock()
		return len(r.haven.clients) == 0 && len(r.haven.seats) == 0
	})
	f.mu.Lock()
	w.mu.Lock()
	if f.ship != ship.ID || w.ship != ship.ID || w.hellos != 1 || w.stray+f.stray != 0 {
		t.Errorf("ship %d is %d and %d to them; %d joins, %d and %d snapshots without themselves", ship.ID, f.ship, w.ship, w.hellos, f.stray, w.stray)
	}
	w.mu.Unlock()
	f.mu.Unlock()

	// The pilot gives the stick to a passenger: it is still his ship.
	r.space.mu.Lock()
	wren := r.space.clients[bank.Seats[2]]
	bank.Seats[1], bank.Seats[2] = bank.Seats[2], bank.Seats[1]
	pilot.seat, wren.seat = 2, 1
	r.space.mu.Unlock()
	time.Sleep(travelRetry - time.Since(wren.arrivedAt))
	r.space.mu.Lock()
	ship.Pos, ship.Vel = [3]float64(offset().Add(up.Scale(r.haven.mesh.here.Enter+30))), [3]float64(up.Scale(-40))
	ship.Quat = [4]float64(sim.QuatFromBasis(sim.Vec{1, 0, 0}, sim.Vec{0, 0, 1}, up.Scale(-1)))
	r.space.mu.Unlock()
	f.await(protocol.PhaseArrive, 2)
	w.await(protocol.PhaseArrive, 2)
	back := r.haven.pilot()
	r.haven.mu.Lock()
	defer r.haven.mu.Unlock()
	e, _ := r.haven.vehicleByID(back.seatVehicle)
	if back.seat != 2 || e == nil || r.haven.vehicleOf(e).Owner != back.char {
		t.Errorf("back in seat %d of %+v", back.seat, e)
	}
}

// F22, Q2: together or not at all.
func TestTravelCrewRefused(t *testing.T) {
	r := newTravelRig(t, MeshOptions{Limits: limits.Open("", 2)})
	r.character("tok-wren", "Wren", "haven")
	f, w := fly(t, r.url, "?mesh=1"), flyAs(t, r.url, "?mesh=1", "tok-wren", "Wren")
	r.space.mu.Lock()
	r.space.mesh.expect["somebody"] = &expected{chars: []string{"x"}, until: time.Now().Add(time.Hour)}
	r.space.mu.Unlock()
	r.launch(r.haven, up.Scale(r.haven.mesh.here.Leave+80), up, 40)
	r.aboard(r.haven, "tok-wren", 2)
	both := func(phase string, n int) { t.Helper(); f.await(phase, n); w.await(phase, n) }
	both("refused:full", 1) // room for one of them

	retry := func(what string, change func(pilot, wren *client, v *sim.ShipState)) {
		t.Helper()
		pilot, wren := r.haven.pilot(), r.haven.player("tok-wren")
		r.haven.mu.Lock()
		e, _ := r.haven.vehicleByID(pilot.seatVehicle)
		change(pilot, wren, e.Data.(*sim.ShipState))
		r.haven.mesh.trips[e.ID].asked = time.Time{} // now, not in five seconds
		r.haven.mu.Unlock()
		both(what, 1)
	}
	retry("refused:downed", func(_, wren *client, _ *sim.ShipState) { wren.vitals.BleedTicks = 1000 })
	retry("refused:unavailable", func(_, wren *client, _ *sim.ShipState) {
		wren.vitals.BleedTicks, wren.link.Load().travel = 0, false
	})
	if r.haven.pilot() == nil || r.haven.player("tok-wren") == nil || r.place() != "haven" {
		t.Fatal("somebody left")
	}
	r.space.mu.Lock()
	delete(r.space.mesh.expect, "somebody")
	r.space.mu.Unlock()
	retry(protocol.PhaseArrive, func(_, wren *client, _ *sim.ShipState) { wren.link.Load().travel = true })
}

// The destination dies before the crew's first save: all of them come back.
func TestTravelCrewRecovered(t *testing.T) {
	t.Run("before any save", func(t *testing.T) { crewRecovered(t, false) })
	t.Run("after a command of one saved", func(t *testing.T) { crewRecovered(t, true) })
}

func crewRecovered(t *testing.T, one bool) {
	r := newTravelRig(t, MeshOptions{})
	r.character("tok-wren", "Wren", "haven")
	f, w := fly(t, r.url, "?mesh=1"), flyAs(t, r.url, "?mesh=1", "tok-wren", "Wren")
	r.space.structWriteMu.Lock() // no save gets through
	r.launch(r.haven, up.Scale(r.haven.mesh.here.Leave-60), up, 40)
	r.aboard(r.haven, "tok-wren", 2)
	f.await(protocol.PhaseArrive, 1)
	w.await(protocol.PhaseArrive, 1)
	if one {
		if err := r.space.meshWrite(r.space.player("tok-wren").ident.copyRow(), nil, nil); err != nil {
			t.Fatal(err)
		}
		var n int
		r.scan(&n, `SELECT count(*) FROM player WHERE planet = 'space' AND arrival_id IS NULL`)
		r.space.structWriteMu.Unlock()
		if n != 2 {
			t.Fatalf("one of them was saved, and with them %d of 2: a crash now would part the crew", n)
		}
		return
	}
	crash(r.space.Server)
	r.space.structWriteMu.Unlock()
	r.space.private.CloseClientConnections()
	r.space = startSector(t, r.st, "space", MeshOptions{})
	pilot, wren := r.space.pilot(), r.space.player("tok-wren")
	if pilot == nil || wren == nil {
		t.Fatal("somebody did not arrive again")
	}
	r.space.mu.Lock()
	defer r.space.mu.Unlock()
	if pilot.seat != 1 || wren.seat != 2 || pilot.seatVehicle != wren.seatVehicle {
		t.Errorf("seats %d and %d of %d and %d", pilot.seat, wren.seat, pilot.seatVehicle, wren.seatVehicle)
	}
}

// A command has its character and waits to write; the crew's first save must
// not have the one and wait for the other.
func TestTravelCrewWhileACommandRuns(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	f := fly(t, r.url, "?mesh=1")
	r.space.structWriteMu.Lock()
	r.launch(r.haven, up.Scale(r.haven.mesh.here.Leave-60), up, 40)
	f.await(protocol.PhaseArrive, 1)
	time.Sleep(200 * time.Millisecond) // it waits to save
	id := r.space.pilot().ident
	id.mu.Lock()
	r.space.structWriteMu.Unlock()
	time.Sleep(50 * time.Millisecond)
	eventually(t, "the command may write", r.space.structWriteMu.TryLock)
	r.space.structWriteMu.Unlock()
	id.mu.Unlock()
	eventually(t, "the arrival is saved", func() bool {
		var n int
		r.scan(&n, `SELECT count(*) FROM player WHERE planet = 'space' AND arrival_id IS NULL`)
		return n == 1
	})
}

// F1: no room. The ship keeps flying, stops at the wall, and crosses when
// there is room again.
func TestTravelFull(t *testing.T) {
	r := newTravelRig(t, MeshOptions{Limits: limits.Open("", 1)})
	r.space.mu.Lock()
	r.space.mesh.expect["somebody"] = &expected{chars: []string{"x"}, until: time.Now().Add(time.Hour)}
	r.space.mu.Unlock()
	f := fly(t, r.url, "?mesh=1")
	r.launch(r.haven, up.Scale(2920), up, 40)
	f.await("refused:full", 1)
	time.Sleep(1500 * time.Millisecond)
	f.mu.Lock()
	h := f.path[len(f.path)-1].Len()
	f.mu.Unlock()
	if h < 2940 || h > 2951 {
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
	r.launch(r.haven, up.Scale(2940), up, 40)
	time.Sleep(1500 * time.Millisecond)
	if h := sim.Vec(r.haven.pilot().shipPos).Len(); len(f.phases()) != 0 || h < 2940 || h > 2951 {
		t.Errorf("phases %v at %.0f m", f.phases(), h)
	}
	r.haven.mu.Lock()
	v := r.haven.world.Ents[r.haven.clients[f.id].seatVehicle].Data.(*sim.ShipState)
	v.Seats[2] = 999
	r.haven.clients[f.id].link.Load().travel = true
	r.haven.mu.Unlock()
	f.await("refused:unavailable", 1)
}

// A closed place, the sun, stops a ship at its border and
// says why. It never asks for a host, and the ship flies away as it came.
func TestTravelClosed(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	f := fly(t, r.url, "?mesh=1")
	r.launch(r.haven, up.Scale(2830), up, 40)
	f.await(protocol.PhaseArrive, 1)
	for _, id := range []string{"sun"} {
		p := r.space.reg.PlaceByID(id)
		if _, asked := r.space.mesh.feeds[p]; asked {
			t.Errorf("%s is told about our ships", id)
		}
		at := shift(p, r.space.mesh.here)
		out := at.Scale(1 / at.Len())
		r.launch(r.space, at.Add(out.Scale(p.Enter+30)), out.Scale(-1), 40)
		f.await("refused:"+p.Closed, 1)
		time.Sleep(4 * time.Second)
		r.space.mu.Lock()
		d := sim.Vec(r.space.world.Ents[r.space.clients[f.id].seatVehicle].Pos).Sub(at).Len()
		r.space.mu.Unlock()
		if want := p.Enter - travelWall; d < want-1 || d > want+5 {
			t.Errorf("%s: the ship is %.0f m from its centre, want it held at %.0f", id, d, want)
		}
	}
	var asked int
	r.scan(&asked, `SELECT count(*) FROM mesh_transfer`)
	if asked != 1 { // the way out of Haven
		t.Errorf("%d transfers", asked)
	}
	r.launch(r.space, up.Scale(4000), up, 40)
	c := r.space.pilot()
	eventually(t, "it flies on", func() bool {
		r.space.mu.Lock()
		defer r.space.mu.Unlock()
		return sim.Vec(c.shipPos).Len() > 4050
	})
}

// C274, C279: a pilot cruises at a world whose host is not up, which is not asked for
// a crossing until the ship is slow; and one whose line breaks in cruise
// leaves a ship that slows down.
func TestTravelCruise(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	f := fly(t, r.url, "?mesh=1")
	r.launch(r.haven, up.Scale(2830), up, 40)
	f.await(protocol.PhaseArrive, 1)
	f.mask.Store(uint32(protocol.ActionCruise))
	p := r.space.reg.PlaceByID("tidemark")
	at := shift(p, r.space.mesh.here)
	out := at.Scale(1 / at.Len())
	// speed is the ship's, and how far it is from the world's centre.
	speed := func() (v, d float64, cruising bool) {
		r.space.mu.Lock()
		defer r.space.mu.Unlock()
		for _, e := range r.space.worldEnts {
			if s, ok := e.Data.(*sim.ShipState); ok && r.space.vehicleOf(e).Owner != "" {
				return sim.Vec(e.Vel).Len(), sim.Vec(e.Pos).Sub(at).Len(), s.Cruising
			}
		}
		t.Fatal("no ship")
		return
	}
	r.launch(r.space, at.Add(out.Scale(p.Enter+5000)), out.Scale(-1), 40)
	top := 0.0
	comes := func() bool {
		v, d, _ := speed()
		top = max(top, v)
		if d < p.Enter+sim.CruiseClear && v > sim.CruiseFast {
			t.Fatalf("%.0f m/s in the zone", v)
		}
		return d < p.Enter+sim.CruiseClear-100
	}
	for end := time.Now().Add(60 * time.Second); !comes(); time.Sleep(20 * time.Millisecond) {
		if time.Now().After(end) {
			t.Fatal("it never comes to the world's zone")
		}
	}
	if got := f.phases(); top < 200 || len(got) != 3 {
		t.Errorf("at most %.0f m/s; phases %v", top, got)
	}

	r.launch(r.space, at.Add(out.Scale(p.Enter+8000)), out, 40)
	for end := time.Now().Add(20 * time.Second); ; time.Sleep(20 * time.Millisecond) {
		if v, _, on := speed(); on && v > 400 {
			break
		} else if time.Now().After(end) {
			t.Fatalf("it does not cruise: %.0f m/s", v)
		}
	}
	f.conn.NetConn().Close()
	// The server notices the broken line at once: from here two seconds.
	time.Sleep(2500 * time.Millisecond)
	if v, _, on := speed(); on || v > sim.CruiseFast {
		t.Errorf("without a pilot it still makes %.0f m/s", v)
	}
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
	r.launch(r.haven, up.Scale(2830), up, 40)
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
	r.launch(r.haven, up.Scale(2830), up, 40)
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
	r.launch(r.haven, up.Scale(2830), up, 40)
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
	r.launch(r.haven, up.Scale(2830), up, 40)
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
	if h < 44 || h > 50 || seat != 1 || at < 2845 {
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

// F31: a standby without the last commits takes over, and has the crossing but
// not the first save after it. The host that made it is alive, and drops the
// pilot, because its saves are refused now. The next login finishes the arrival.
func TestTravelFirstSaveUndone(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	exec := func(q string) {
		t.Helper()
		if _, err := r.st.DB.Exec(q); err != nil {
			t.Fatal(err)
		}
	}
	f := fly(t, r.url, "?mesh=1")
	r.space.structWriteMu.Lock() // no save gets through
	r.launch(r.haven, up.Scale(r.haven.mesh.here.Leave-20), up, 40)
	f.await(protocol.PhaseArrive, 1)
	exec(`CREATE TABLE standby AS SELECT * FROM player`)
	defer exec(`DROP TABLE standby`)
	r.space.structWriteMu.Unlock()
	left := func() (n int) { r.scan(&n, `SELECT count(*) FROM player WHERE arrival_id IS NOT NULL`); return n }
	eventually(t, "the first save", func() bool { return left() == 0 })
	was := r.space.pilot()
	// By then the pilot may have crossed again: the host knows a later epoch.
	exec(`UPDATE player p SET owner_epoch = s.owner_epoch - 1, arrival_id = s.arrival_id, save_rev = s.save_rev, safe_place = s.safe_place FROM standby s WHERE s.token = p.token`)
	if left() != 1 {
		t.Fatal("the database did not go back")
	}
	was.ident.save(context.Background()) // refused
	eventually(t, "the pilot is dropped", func() bool { return r.space.pilot() != was })
	f.conn.Close()

	g := fly(t, r.url, "?mesh=1")
	c := r.space.pilot()
	if c == nil || g.id != c.id {
		t.Fatalf("logged in as %d, the pilot is %+v", g.id, c)
	}
	r.space.mu.Lock()
	ships, seat := 0, c.seat
	for _, v := range r.space.vehicles {
		if !v.public {
			ships++
		}
	}
	r.space.mu.Unlock()
	if ships != 1 || seat != 1 {
		t.Errorf("%d ships, in seat %d", ships, seat)
	}
	eventually(t, "the first save again", func() bool { return left() == 0 })
}

// F31, one step further back: the whole crossing is undone. The host the pilot
// left is alive, has let go of them, and takes them again.
func TestTravelCrossingUndone(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	f := fly(t, r.url, "?mesh=1")
	r.launch(r.haven, up.Scale(r.haven.mesh.here.Leave-300), up, 40)
	r.haven.pilot().ident.Mutate(func(*store.Player) {})
	r.haven.pilot().ident.save(context.Background()) // in the ship
	eventually(t, "the ship is saved where it stands", func() bool {
		var n int
		r.scan(&n, `SELECT count(*) FROM vehicle WHERE state = 'world'`)
		return n == 1
	})
	for _, table := range []string{"player", "vehicle"} {
		if _, err := r.st.DB.Exec(`CREATE TABLE standby_` + table + ` AS SELECT * FROM ` + table); err != nil {
			t.Fatal(err)
		}
		defer r.st.DB.Exec(`DROP TABLE standby_` + table)
	}
	f.await(protocol.PhaseArrive, 1)
	eventually(t, "Haven let go", func() bool { return r.haven.pilot() == nil })
	was := r.space.pilot()
	if _, err := r.st.DB.Exec(`UPDATE player p SET owner_host = s.owner_host, owner_epoch = s.owner_epoch, planet = s.planet,
		arrival_id = s.arrival_id, save_rev = s.save_rev, safe_place = s.safe_place FROM standby_player s WHERE s.token = p.token`); err != nil {
		t.Fatal(err)
	}
	if _, err := r.st.DB.Exec(`UPDATE vehicle v SET planet = s.planet, x = s.x, y = s.y, z = s.z, rev = s.rev, arrival_id = s.arrival_id,
		stacks = s.stacks FROM standby_vehicle s WHERE s.id = v.id`); err != nil {
		t.Fatal(err)
	}
	// The ship alone first: its refusal must not keep anything else unsaved.
	const ship = "ship-Kade"
	r.space.structWriteMu.Lock()
	r.space.mu.Lock()
	r.space.vehicles[ship].crew, was.ident.mesh.arrived = nil, false
	other := r.space.newVehicle(r.space.reg.Vehicles[sim.ShipID])
	r.space.stand(other, 0, r.space.openSpace(), sim.Quat{0, 0, 0, 1})
	r.space.mu.Unlock()
	err := r.space.writeMoveLocked(nil, ship, other.ID)
	r.space.structWriteMu.Unlock()
	var saved int
	r.scan(&saved, `SELECT count(*) FROM vehicle WHERE id = $1`, other.ID)
	r.space.mu.Lock()
	if r.space.vehicles[ship] != nil || was.seatVehicle != r.space.loanerOf(was) || saved != 1 || err != nil {
		t.Errorf("space still has the ship: seat %d, the other saved %d times, %v", was.seat, saved, err)
	}
	r.space.mu.Unlock()
	was.ident.save(context.Background()) // refused
	eventually(t, "the pilot is dropped", func() bool { return r.space.pilot() != was })
	f.conn.Close()
	g := fly(t, r.url, "?mesh=1")
	if c := r.haven.pilot(); c == nil || g.id != c.id || r.place() != "haven" {
		t.Fatalf("logged in as %d in %s, the pilot is %+v", g.id, r.place(), c)
	}
	c := r.haven.pilot()
	r.haven.mu.Lock()
	defer r.haven.mu.Unlock()
	if v := r.haven.vehicles[ship]; v == nil || v.ent == nil || c.seat != 1 || c.seatVehicle != v.ent.ID || len(v.Stacks) != 1 {
		t.Errorf("not back in the ship: seat %d, %+v", c.seat, v)
	}
}

// Somebody who logs out in space comes back in their ship, where it was.
func TestTravelLoginInSpace(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	r.space.streamStay = 200 * time.Millisecond
	f := fly(t, r.url, "?mesh=1")
	r.launch(r.haven, up.Scale(2830), up, 40)
	f.await(protocol.PhaseArrive, 1)
	time.Sleep(500 * time.Millisecond)
	f.conn.WriteControl(websocket.CloseMessage, websocket.FormatCloseMessage(websocket.CloseNormalClosure, ""), time.Now().Add(time.Second))
	eventually(t, "the pilot and the ship are gone", func() bool {
		r.space.mu.Lock()
		defer r.space.mu.Unlock()
		v := r.space.vehicles["ship-Kade"]
		if len(r.space.clients) == 0 && !v.empty.IsZero() {
			v.empty = time.Now().Add(-vehicleAlone)
		}
		return v.ent == nil && v.State == store.VehicleAway
	})
	r.space.mu.Lock()
	last := sim.Vec(r.space.vehicles["ship-Kade"].Pos)
	r.space.mu.Unlock()
	g := fly(t, r.url, "?mesh=1")
	eventually(t, "a snapshot with the ship", func() bool { g.mu.Lock(); defer g.mu.Unlock(); return len(g.path) > 0 })
	g.mu.Lock()
	defer g.mu.Unlock()
	if d := g.path[0].Sub(last).Len(); d > 10 {
		t.Errorf("the ship is %.0f m from where it was", d)
	}
}

// Whoever has been through the training logs in where there is no landing pad
// too: that receipt stays with a character for good.
func TestTravelLoginAfterTraining(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	if _, err := r.st.DB.Exec(`INSERT INTO training (token, revision, checkpoint) VALUES ($1, -1, '{"Step":"qualified","Deployed":true}')`, pilotToken); err != nil {
		t.Fatal(err)
	}
	r.space.streamStay = 200 * time.Millisecond
	f := fly(t, r.url, "?mesh=1")
	r.launch(r.haven, up.Scale(2830), up, 40)
	f.await(protocol.PhaseArrive, 1)
	f.conn.WriteControl(websocket.CloseMessage, websocket.FormatCloseMessage(websocket.CloseNormalClosure, ""), time.Now().Add(time.Second))
	eventually(t, "the pilot is gone", func() bool { r.space.mu.Lock(); defer r.space.mu.Unlock(); return len(r.space.clients) == 0 })
	fly(t, r.url, "?mesh=1")
	eventually(t, "back in space", func() bool { r.space.mu.Lock(); defer r.space.mu.Unlock(); return len(r.space.clients) == 1 })
}

// Of all places, only Haven has the pad that the training lands on.
func TestLoginAfterTrainingEverywhere(t *testing.T) {
	st := openMeshStore(t)
	kade, _, _ := structureRows(t, st)
	if _, err := st.DB.Exec(`INSERT INTO training (token, revision, checkpoint) VALUES ($1, -1, '{"Step":"qualified","Deployed":true}')`, kade); err != nil {
		t.Fatal(err)
	}
	row, err := st.GetPlayer(context.Background(), kade)
	if err != nil {
		t.Fatal(err)
	}
	for _, id := range []string{"haven", "tidemark", "cinderbank", "ilex", "conflict"} {
		s, err := NewPlanet(id)
		if err != nil {
			t.Fatal(err)
		}
		s.store = st
		c := &client{srv: s, done: make(chan struct{})}
		if s.routeTraining(context.Background(), c, row) {
			t.Errorf("%s: back to the training", id)
		}
		if c.deployed != (id == "haven") || c.deployed && !s.reserveLanding(c) {
			t.Errorf("%s: deployed %v, and lands there: %v", id, c.deployed, s.reserveLanding(c))
		}
	}
}

// A snapshot that is not what it should be moves nobody.
func TestTravelBadSnapshot(t *testing.T) {
	s, err := NewSpace()
	if err != nil {
		t.Fatal(err)
	}
	good := shipSnapshot{Vehicle: store.Vehicle{ID: "v", Def: sim.ShipID}, Crew: []traveller{{CharacterID: "a", Seat: 1}}}
	const version = mesh.SnapshotVersion
	for name, change := range map[string]func(*shipSnapshot) int{
		"version":   func(*shipSnapshot) int { return version - 1 },
		"nobody":    func(x *shipSnapshot) int { x.Crew = nil; return version },
		"no ship":   func(x *shipSnapshot) int { x.Vehicle.ID = ""; return version },
		"no flying": func(x *shipSnapshot) int { x.Vehicle.Def = "vehicle.rover"; return version },
		"in the hold": func(x *shipSnapshot) int {
			it := store.Stack{Item: "weapon.pulse", Qty: 1, UID: 5}
			x.Crew[0].Row.Inventory, x.Vehicle.Stacks = store.Stacks{it}, store.Stacks{it}
			return version
		},
		"seat": func(x *shipSnapshot) int { x.Crew[0].Seat = 9; return version },
		"unknown item": func(x *shipSnapshot) int {
			x.Crew[0].Row.Inventory = store.Stacks{{Item: "nope", Qty: 1}}
			return version
		},
		"twice": func(x *shipSnapshot) int {
			it := store.Stack{Item: "weapon.pulse", Qty: 1, UID: 5}
			x.Crew[0].Row.Inventory = store.Stacks{it}
			x.Crew[0].Storage = []store.Structure{{ID: "bank", Stacks: store.Stacks{it}}}
			return version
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
	if _, err := s.readSnapshot(version, raw); err != nil {
		t.Errorf("a good one: %v", err)
	}
}
