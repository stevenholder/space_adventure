package server

import (
	"context"
	"crypto/rand"
	"errors"
	"fmt"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"strings"
	"sync"
	"testing"
	"time"

	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// The mesh needs Postgres (`make test-pg`). With SA_TEST_MESH=1 as well, every
// test of this package that uses a store runs its server as a mesh host.

func meshTests() bool {
	return os.Getenv("SA_TEST_MESH") == "1" && os.Getenv("TEST_DATABASE_URL") != ""
}

// singleHostOnly skips a test that is about the plain server's storage.
func singleHostOnly(t *testing.T, why string) {
	t.Helper()
	if meshTests() {
		t.Skip("not as a mesh host: " + why)
	}
}

// meshWorlds is the last mesh host started on each test store.
var meshWorlds sync.Map

// crash ends a host the way kill -9 does: no more renewals, saves or releases.
func crash(s *Server) {
	s.mesh.dead.Store(true)
	s.mesh.stop()
}

// meshDSN is each test store's database, by store.
var meshDSN sync.Map

// openMeshStore is a store on a new, migrated Postgres database.
func openMeshStore(t *testing.T) *store.Store {
	t.Helper()
	dsn := os.Getenv("TEST_DATABASE_URL")
	if dsn == "" {
		t.Skip("TEST_DATABASE_URL not set; run `make test-pg`")
	}
	admin, err := store.Open(dsn)
	if err != nil {
		t.Fatal(err)
	}
	name := "t_" + strings.ToLower(rand.Text())
	if _, err := admin.DB.Exec(`CREATE DATABASE ` + name); err != nil {
		t.Fatal(err)
	}
	u, err := url.Parse(dsn)
	if err != nil {
		t.Fatal(err)
	}
	u.Path = "/" + name
	st, err := store.Open(u.String())
	if err != nil {
		t.Fatal(err)
	}
	meshDSN.Store(st, u.String())
	t.Cleanup(func() {
		st.Close()
		admin.DB.Exec(`DROP DATABASE ` + name + ` WITH (FORCE)`)
		admin.Close()
	})
	if err := st.Migrate(context.Background()); err != nil {
		t.Fatal(err)
	}
	return st
}

// startTestMesh makes world a mesh host if st is a mesh test's.
func startTestMesh(t *testing.T, world *Server, st *store.Store) {
	t.Helper()
	dsn, ok := meshDSN.Load(st)
	if !ok {
		return
	}
	if old, ok := meshWorlds.Load(st); ok {
		crash(old.(*Server)) // harmless if it was closed
	}
	startMesh(t, world, dsn.(string), "")
	meshWorlds.Store(st, world)
}

func startMesh(t *testing.T, world *Server, dsn, place string) {
	t.Helper()
	startMeshAt(t, world, dsn, place, "")
}

func startMeshAt(t *testing.T, world *Server, dsn, place, addr string) {
	t.Helper()
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
	defer cancel()
	if err := world.StartMesh(ctx, MeshOptions{DSN: dsn, Place: place, Addr: addr, Lease: 3 * time.Second}); err != nil {
		t.Fatalf("mesh: %v", err)
	}
	t.Cleanup(world.CloseAll)
}

// ---- what a mesh host does ------------------------------------------------

// meshWorld is a mesh host for place on st, seating account characters.
func meshWorld(t *testing.T, st *store.Store, place string) (*Server, string) {
	t.Helper()
	s, err := New(terrain.Generate(1337), 1337)
	if err != nil {
		t.Fatal(err)
	}
	dsn, _ := meshDSN.Load(st)
	// Its private side, for gateways (stream_test.go).
	private := http.NewServeMux()
	ps := httptest.NewServer(private)
	t.Cleanup(ps.Close)
	startMeshAt(t, s, dsn.(string), place, strings.TrimPrefix(ps.URL, "http://"))
	if err := s.SetStore(st); err != nil {
		t.Fatal(err)
	}
	private.Handle("/mesh/", s.StreamHandler(testSecret))
	mux := http.NewServeMux()
	mux.HandleFunc("/ws", s.HandleWS)
	ts := httptest.NewServer(mux)
	t.Cleanup(ts.Close)
	ctx, cancel := context.WithCancel(context.Background())
	t.Cleanup(cancel)
	go s.Run(ctx)
	return s, "ws" + strings.TrimPrefix(ts.URL, "http") + "/ws"
}

const chestKey = "s_chest"

// meshRig is kade with one rifle beside his own stored chest, in home.
type meshRig struct {
	t     *testing.T
	st    *store.Store
	s     *Server
	url   string
	a     *pClient
	c     *client
	chest uint32
	uid   int64
	seq   uint16
}

func newMeshRig(t *testing.T) *meshRig {
	t.Helper()
	r := &meshRig{t: t, st: openMeshStore(t)}
	kade, _, _ := structureRows(t, r.st)
	r.s, r.url = meshWorld(t, r.st, "")
	rifle, err := sim.NewInstance(r.s.reg, "weapon.pulse", "Kade", "", 70)
	r.ok(err)
	r.uid = rifle.UID
	p, err := r.st.GetPlayer(context.Background(), kade)
	r.ok(err)
	p.Inventory = store.Stacks{rifle}
	r.ok(r.st.PutPlayer(context.Background(), p))
	r.a, r.c = joinToken(t, r.s, r.url, kade)
	pos, f := flatSpot(t, r.s)
	at := placeTarget(r.s, pos, f)
	r.chest = addChest(r.s, chestKey, at, kade).ID
	r.s.persistKeys([]string{chestKey})
	standAt(r.s, r.c, pos, f, aimLook(pos, at))
	return r
}

func (r *meshRig) ok(err error) {
	r.t.Helper()
	if err != nil {
		r.t.Fatal(err)
	}
}

func (r *meshRig) exec(q string, args ...any) {
	r.t.Helper()
	_, err := r.st.DB.Exec(q, args...)
	r.ok(err)
}

// put moves the rifle from the bag into structure id.
func (r *meshRig) put(id uint32) protocol.CmdResult {
	r.t.Helper()
	r.seq++
	return r.a.cmd(r.t, r.seq, protocol.OpChestPut, fmt.Sprintf(`{"structure":%d,"uid":%d}`, id, r.uid))
}

// where is every place the database has the rifle.
func (r *meshRig) where() (at []string) {
	r.t.Helper()
	rows, err := r.st.DB.Query(`SELECT character_id, inventory::text || equipped::text FROM player UNION ALL SELECT id, stacks::text || machine FROM structure`)
	r.ok(err)
	defer rows.Close()
	for rows.Next() {
		var id, doc string
		r.ok(rows.Scan(&id, &doc))
		if strings.Contains(doc, fmt.Sprintf(`"uid":%d`, r.uid)) {
			if !strings.HasPrefix(id, "bank:") && id != chestKey {
				id = "bag"
			}
			at = append(at, strings.TrimSuffix(id, ":"+r.c.seatToken))
		}
	}
	return at
}

func (r *meshRig) wantAt(want string) {
	r.t.Helper()
	if at := r.where(); len(at) != 1 || at[0] != want {
		r.t.Fatalf("the database has the rifle at %v, want once at %s", at, want)
	}
}

func owner(t *testing.T, st *store.Store, token string) string {
	t.Helper()
	var o string
	if err := st.DB.QueryRow(`SELECT COALESCE(owner_host, '') FROM player WHERE token = $1`, token).Scan(&o); err != nil {
		t.Fatal(err)
	}
	return o
}

// Two hosts on one database, each with its own place: each loads only its own
// buildings, and seats only characters that are there.
func TestMeshTwoPlaces(t *testing.T) {
	r := newMeshRig(t)
	r.ok(r.st.PutStructure(context.Background(), &store.Structure{ID: "s_far", Owner: "tok-ana", Item: "structure.chest", Planet: "space"}))
	r.exec(`UPDATE player SET planet = 'space' WHERE token = 'tok-ana'`)
	s2, url2 := meshWorld(t, r.st, "space")
	structureByKey(t, s2, "s_far")
	for _, e := range s2.world.Ents {
		if st := structureOf(e); st != nil && st.Key == chestKey {
			t.Fatal("the host of space loaded a building of home")
		}
	}
	_, ana := joinToken(t, s2, url2, "tok-ana")
	wantClosed(t, hello(t, url2, r.c.seatToken, "")) // kade is in home
	wantClosed(t, hello(t, r.url, "tok-ana", ""))    // and ana in space
	if owner(t, r.st, "tok-ana") != s2.mesh.host.UID || owner(t, r.st, r.c.seatToken) != r.s.mesh.host.UID {
		t.Fatal("a character is not its host's")
	}

	// A machine in home owes ana: she is paid on the other host, once.
	r.s.mu.Lock()
	r.s.settling = map[string]map[string]map[string]int64{"s_gone": {"tok-ana": {"smithing": 7}, "session:x": {"smithing": 1}}}
	r.s.mu.Unlock()
	r.s.settlePickUp("s_gone", nil)
	if got := sheetXP(ana, 7); got != 7 {
		t.Fatalf("ana has %d smithing XP on her host, want 7", got)
	}
	time.Sleep(2 * s2.mesh.host.RenewEvery()) // it waits in the inbox until a save
	ana.ident.save(context.Background())
	time.Sleep(2 * s2.mesh.host.RenewEvery())
	if got := ana.ident.Snapshot().Skills.XP["smithing"]; got != 7 {
		t.Fatalf("paid again: %d", got)
	}
	ana.teardown()
	if got := rowXP(t, r.st, "tok-ana"); got != 7 || owner(t, r.st, "tok-ana") != "" {
		t.Fatalf("after leaving: %d XP, owner %q", got, owner(t, r.st, "tok-ana"))
	}
}

// F4, F12 with real servers: the host dies right after a move, the next one
// waits for the lease, and has the item on one side.
func TestMeshCrashAfterMove(t *testing.T) {
	r := newMeshRig(t)
	if res := r.put(r.chest); res.Status != protocol.StatusOK {
		t.Fatalf("put: %d %s", res.Status, res.Data)
	}
	crash(r.s)
	r.wantAt(chestKey)
	s2, url2 := meshWorld(t, r.st, "")
	if !has(structureOf(structureByKey(t, s2, chestKey)).Stacks, r.uid) {
		t.Fatal("the rifle is not in the chest on the next host")
	}
	_, c2 := joinToken(t, s2, url2, r.c.seatToken) // the dead host's player
	if has(c2.ident.Snapshot().Inventory, r.uid) {
		t.Fatal("the rifle is in the bag as well")
	}
	r.c.ident.save(context.Background()) // the old host's copy, late
	r.wantAt(chestKey)
}

// A clean stop saves everybody and gives the place up at once.
func TestMeshCleanStop(t *testing.T) {
	r := newMeshRig(t)
	r.c.ident.Mutate(func(p *store.Player) { p.Credits = 4321 })
	r.s.CloseAll()
	if owner(t, r.st, r.c.seatToken) != "" {
		t.Fatal("the character still has an owner")
	}
	began := time.Now()
	s2, url2 := meshWorld(t, r.st, "")
	if d := time.Since(began); d > time.Second+s2.mesh.host.RenewEvery()/2 {
		t.Fatalf("the next host waited %v", d)
	}
	_, c2 := joinToken(t, s2, url2, r.c.seatToken)
	if got := c2.ident.Snapshot().Credits; got != 4321 {
		t.Fatalf("%d credits after the restart", got)
	}
}

// #274, on a mesh host: a write the database did not take is made up for,
// both sides together, and nothing gets ahead of it.
func TestMeshFailedWriteIsRepeated(t *testing.T) {
	r := newMeshRig(t)
	r.exec(`ALTER TABLE structure RENAME TO gone`)
	r.put(r.chest) // answered: the world goes on
	r.c.ident.save(context.Background())
	r.exec(`ALTER TABLE gone RENAME TO structure`)
	r.wantAt("bag") // the autosave did not write the bag without the chest
	eventually(t, "the move is saved", func() bool { at := r.where(); return len(at) == 1 && at[0] == chestKey })
}

// F17: the character is edited behind the host's back (the site runs on every
// host). What it does then is not saved, on either side, and it comes back
// with what the database has.
func TestMeshEditedWhilePlaying(t *testing.T) {
	r := newMeshRig(t)
	if err := r.s.mesh.db.EditCharacter(context.Background(), r.c.seatToken, "Kade One", "hair.none", "skin.01", "suit.slate"); !errors.Is(err, mesh.ErrHeld) {
		t.Fatalf("an edit of somebody who plays: %v", err)
	}
	r.ok(r.st.EditCharacter(context.Background(), r.c.seatToken, "Kade Two", "hair.none", "skin.01", "suit.slate"))
	r.seq++
	r.a.ws.sendFrame(t, protocol.EncodeCmd(protocol.Cmd{Seq: r.seq, Opcode: protocol.OpChestPut, Data: []byte(fmt.Sprintf(`{"structure":%d,"uid":%d}`, r.chest, r.uid))}))
	waitRelease(t, r.s, r.c.seatToken)
	r.wantAt("bag")
	if has(structureOf(structureByKey(t, r.s, chestKey)).Stacks, r.uid) {
		t.Fatal("the chest in the world still has the rifle")
	}
	_, c2 := joinToken(t, r.s, r.url, r.c.seatToken)
	if p := c2.ident.Snapshot(); p.Name != "Kade Two" || !has(p.Inventory, r.uid) {
		t.Fatalf("came back as %+v", p)
	}
	// Idle after an edit: found by the check.
	r.ok(r.st.EditCharacter(context.Background(), r.c.seatToken, "Kade Three", "hair.none", "skin.01", "suit.slate"))
	waitRelease(t, r.s, r.c.seatToken)

	// The site of this host ends the session first: nothing is lost.
	_, c3 := joinToken(t, r.s, r.url, r.c.seatToken)
	c3.ident.Mutate(func(p *store.Player) { p.Credits = 99 })
	r.ok(r.s.EditCharacter(context.Background(), r.c.seatToken, "Kade Four", "hair.none", "skin.01", "suit.slate"))
	if p, err := r.st.GetPlayer(context.Background(), r.c.seatToken); err != nil || p.Name != "Kade Four" || p.Credits != 99 || owner(t, r.st, r.c.seatToken) != "" {
		t.Fatalf("after the edit: %+v, %v", p, err)
	}
}

// F23: the lease is gone and nobody has taken over. The host says so, and
// writes nothing more.
func TestMeshLeaseLost(t *testing.T) {
	r := newMeshRig(t)
	r.exec(`UPDATE mesh_host SET lease_until_ms = 1`)
	r.put(r.chest)
	r.wantAt("bag")
	select {
	case <-r.s.MeshLost():
	case <-time.After(3 * time.Second):
		t.Fatal("the host does not say that it lost its place")
	}
	r.s.mu.Lock()
	before := r.s.tickNo
	r.s.mu.Unlock()
	time.Sleep(200 * time.Millisecond)
	r.s.mu.Lock()
	defer r.s.mu.Unlock()
	if r.s.tickNo != before {
		t.Fatal("the world goes on without a lease")
	}
}

// A vehicle and its hold leave with their owner, who may play elsewhere next,
// and come back with them.
func TestMeshVehicleLeavesWithItsOwner(t *testing.T) {
	r := newMeshRig(t)
	r.s.mu.Lock()
	r.s.mesh.stay = 2 * time.Second
	r.s.mu.Unlock()
	give(r.c, store.Stack{Item: "vehicle.rover", Qty: 1})
	r.s.syncOwnedVehicles(r.c)
	token := r.c.seatToken
	find := func() (veh *sim.Ent) {
		r.s.mu.Lock()
		defer r.s.mu.Unlock()
		for _, e := range r.s.world.Ents {
			if o, ok := ownedVehicle(e); ok && o == token {
				veh = e
			}
		}
		return veh
	}
	ore := func(e *sim.Ent) (string, error) {
		r.s.structWriteMu.Lock()
		defer r.s.structWriteMu.Unlock()
		r.s.mu.Lock()
		_, key, err := r.s.holdMoveLocked(e, func(chest *store.Player) error {
			chest.Inventory = append(chest.Inventory, store.Stack{Item: "mat.ore.iron", Qty: 9})
			return nil
		})
		r.s.mu.Unlock()
		if err == nil {
			err = r.s.writeMoveLocked(nil, key)
		}
		return key, err
	}
	veh := find()
	key, err := ore(veh)
	r.ok(err)
	r.c.teardown()
	if _, err := ore(veh); err == nil {
		t.Fatal("the hold is open without its owner")
	}
	time.Sleep(1200 * time.Millisecond) // the world looks once a second
	_, c := joinToken(t, r.s, r.url, token)
	if find() != veh {
		t.Fatal("a short disconnect lost the rover's place")
	}
	c.teardown()
	eventually(t, "the rover left", func() bool { return find() == nil })
	r.s.mu.Lock()
	kept := r.s.cargo[key]
	r.s.mu.Unlock()
	if kept != nil {
		t.Fatal("the hold is still loaded")
	}
	joinToken(t, r.s, r.url, token)
	eventually(t, "the rover is back", func() bool { return find() != nil })
	r.s.mu.Lock()
	defer r.s.mu.Unlock()
	if h := r.s.cargo[key]; h == nil || len(h.Stacks) != 1 || h.Stacks[0].Qty != 9 {
		t.Fatalf("the hold came back as %+v", h)
	}
}
