// The server as one host of a mesh (SA_MESH=1, docs/SERVER-MESH.md): it holds
// a lease on one place, loads only that place's buildings, takes each
// character (with bank and holds) when it joins, and every write proves in the
// database that place and characters are still its own. Without the switch
// s.mesh is nil and none of this runs.
//
// Every write goes through meshWrite, one at a time, under structWriteMu.
//
//   - It succeeds: done.
//   - The database did not answer: the write is kept, and is part of the next
//     one, so what moved together is still saved together.
//   - It is refused: a character in it is no longer ours, so what memory says
//     about everything in it is wrong. Those players are disconnected without
//     a save, the buildings are read again, and all go on from the database.
//
// ponytail: one write at a time per host. A writer per building or character
// if a measurement ever shows the queue.
package server

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"maps"
	"slices"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// meshCapacity is what the host has room for unless told otherwise
// (SERVER-MESH "Baseline"): ships are refused beyond it, logins are not.
const meshCapacity = 64

// vehicleStay is how long a vehicle waits for its owner to come back: as long
// as a lost connection is to keep its character (SERVER-MESH "Connections").
const vehicleStay = 10 * time.Second

type meshState struct {
	db    *mesh.DB
	host  *mesh.Host
	place mesh.Place

	dead  atomic.Bool   // the lease or the place is gone, for good
	fatal chan error    // says so, once
	poke  chan struct{} // look at the inboxes now
	stop  context.CancelFunc
	wg    sync.WaitGroup
	end   sync.Once

	state     atomic.Value // string: what this host last said it does
	stateOwed atomic.Bool  // the database did not take it yet

	// idents is every character this host may save, by token, from the join to
	// the end of its last save. Under s.mu.
	idents map[string]*identity
	// left is when each owner of a vehicle still standing here left, by token,
	// and stay how long it stands. Under s.mu.
	left map[string]time.Time
	stay time.Duration
	// Crossings (travel.go, arrive.go). Under s.mu.
	here     *defs.Place // this host's place; nil when the system has none such
	secret   []byte      // for talking to the other hosts; nil until StreamHandler
	capacity int
	noTravel bool
	trips    map[uint32]*trip     // on their way out, by ship
	expect   map[string]*expected // on their way in, by transfer
	crossing sync.WaitGroup       // decisions under way
	late     sync.Mutex           // one recoverLate at a time
	// Ships across a border (neighbours.go). Under s.mu; feeds is never changed.
	feeds  map[*defs.Place]chan *neighbourFrame
	told   map[*defs.Place]bool  // whether the last frame there had any
	heard  map[string]*neighbour // by host
	ghosts map[uint32]*ghost     // by the id here
	twins  map[uint32]twin       // of what crossed to here, by the id here
	// Parties (partymesh.go).
	partyMu   sync.Mutex // one reading of them at a time; before s.mu
	partyStay time.Duration

	// unsaved is what the database has not confirmed yet. Under structWriteMu.
	unsaved meshBatch
}

// meshBatch is what one write covers. Buildings, banks and holds are named by
// key and read when it is written; a bag is the copy its move made.
type meshBatch struct {
	keys   map[string]bool
	rows   map[*identity]*rowCopy
	grants []mesh.Grant
}

func (b *meshBatch) add(row *rowCopy, keys []string, grants []mesh.Grant) {
	if b.keys == nil {
		b.keys, b.rows = map[string]bool{}, map[*identity]*rowCopy{}
	}
	for _, k := range keys {
		if k != "" {
			b.keys[k] = true
		}
	}
	if row != nil && row.id.mesh != nil {
		if old := b.rows[row.id]; old == nil || old.rev < row.rev {
			b.rows[row.id] = row
		}
	}
	b.grants = append(b.grants, grants...)
}

func (b *meshBatch) empty() bool { return len(b.keys) == 0 && len(b.rows) == 0 && len(b.grants) == 0 }

// meshSession is the mesh's part of an identity.
type meshSession struct {
	srv  *Server
	c    *client
	char *mesh.Character
	lost atomic.Bool // the database refused it: nothing of it is saved again
	shut bool        // leaving: its holds are closed. Under s.mu
	away atomic.Bool // handed to another host, or about to be: not written here
	// arrived is set from a crossing until the first save. Under structWriteMu.
	arrived bool
	// crew is a copy of everybody's row who arrived in the same ship, as they
	// came. Made before anybody could change one.
	crew []*rowCopy

	// Grants already on the sheet, and so never paid again; every save
	// collects them. Under identity.mu.
	// ponytail: grows by one short id a payment until the player leaves.
	applied map[string]bool
	collect []string
}

// MeshOptions is how this process takes part.
type MeshOptions struct {
	DSN   string
	Place string // "" is the planet's own id
	Addr  string // where other hosts would reach this one
	Build string
	// Capacity is how many players ships may bring it to; 0 is the default.
	Capacity int
	NoTravel bool // no new crossings, in or out
	// Lease shortens the host lease, for tests; 0 is the contract's 15 s.
	Lease time.Duration
}

// StartMesh registers this process and waits until it holds its place: as long
// as the host before it lives, or its lease runs. Call it after the
// migrations and before SetStore, which then loads only that place.
func (s *Server) StartMesh(ctx context.Context, o MeshOptions) error {
	db, err := mesh.Open(o.DSN)
	if err != nil {
		return err
	}
	if o.Lease > 0 {
		db.SetLease(o.Lease)
	}
	if o.Place == "" {
		o.Place = s.reg.Planet.ID
	}
	if p := s.reg.PlaceByID(o.Place); p != nil && p.Closed != "" {
		db.Close()
		return fmt.Errorf("mesh: %s is not open, no host has it", o.Place)
	}
	if o.Capacity == 0 {
		o.Capacity = meshCapacity
	}
	hash := sha256.Sum256(append([]byte(fmt.Sprintf("%d\n", s.seed)), s.reg.Payload...))
	host, err := db.Register(ctx, mesh.HostInfo{Addr: o.Addr, Build: o.Build, DataHash: hex.EncodeToString(hash[:]), Capacity: o.Capacity})
	if err != nil {
		db.Close()
		return err
	}
	run, stop := context.WithCancel(context.Background())
	m := &meshState{db: db, host: host, place: mesh.Place{ID: o.Place}, idents: map[string]*identity{}, left: map[string]time.Time{}, stay: vehicleStay,
		here: s.reg.PlaceByID(o.Place), capacity: o.Capacity, noTravel: o.NoTravel, trips: map[uint32]*trip{}, expect: map[string]*expected{},
		feeds: map[*defs.Place]chan *neighbourFrame{}, told: map[*defs.Place]bool{}, heard: map[string]*neighbour{}, ghosts: map[uint32]*ghost{}, twins: map[uint32]twin{},
		partyStay: partyStay,
		fatal:     make(chan error, 1), poke: make(chan struct{}, 1), stop: stop}
	m.wg.Go(func() { m.renew(run) })
	for waited := false; ; {
		if err = host.TakePlace(ctx, m.place); err == nil {
			break
		}
		if !errors.Is(err, mesh.ErrHeld) {
			stop()
			m.wg.Wait()
			db.Close()
			return err
		}
		if !waited {
			waited = true
			log.Printf("mesh: %s has a live host, waiting for it to end", o.Place)
		}
		select {
		case <-ctx.Done():
		case <-time.After(host.RenewEvery() / 5):
		}
	}
	s.mesh = m
	m.wg.Go(func() { s.meshUpkeep(run) })
	s.startNeighbours(run, m)
	m.wg.Go(func() { s.partyUpkeep(run) })
	log.Printf("mesh: host %s has %s", host.UID, o.Place)
	return nil
}

// Place is the id new characters and buildings get.
func (s *Server) Place() string {
	if s.mesh != nil {
		return s.mesh.place.ID
	}
	return s.reg.Planet.ID
}

// MeshLost reports the end of this process's right to run the place. Nothing
// it does can be saved after it: end the process. Nil without the mesh.
func (s *Server) MeshLost() <-chan error {
	if s.mesh == nil {
		return nil
	}
	return s.mesh.fatal
}

// MeshState tells the other hosts "ready" or "draining".
func (s *Server) MeshState(state string) {
	if s.mesh == nil {
		return
	}
	s.mesh.state.Store(state)
	s.mesh.tellState()
}

// tellState writes the state down; upkeep repeats it until it is.
func (m *meshState) tellState() {
	ctx, cancel := context.WithTimeout(context.Background(), storeTimeout)
	defer cancel()
	m.stateOwed.Store(false)
	if err := m.host.SetState(ctx, m.state.Load().(string)); err != nil {
		m.stateOwed.Store(true)
		log.Printf("mesh: %v", err)
	}
}

// MeshLive is whether the world runs; false while a mesh host stands still
// without its lease renewed.
func (s *Server) MeshLive() bool { return s.mesh.live() }

// stopMesh gives up the place and the lease, at the end of CloseAll: the next
// host starts at once.
func (s *Server) stopMesh() {
	if s.mesh != nil {
		s.mesh.end.Do(s.endMesh)
	}
}

func (s *Server) endMesh() {
	m := s.mesh
	ctx, cancel := context.WithTimeout(context.Background(), storeTimeout)
	defer cancel()
	if !m.dead.Load() {
		if err := m.host.Release(ctx); err != nil {
			log.Printf("mesh: %v; the next host waits for the lease to run out", err)
		}
		m.dead.Store(true)
	}
	m.stop()
	m.wg.Wait()
	m.db.Close()
}

// live is whether the world may go on (SERVER-MESH "Leases").
func (m *meshState) live() bool { return m == nil || !m.dead.Load() && m.host.Live() }

func (m *meshState) lose(err error) {
	if !m.dead.Swap(true) {
		log.Printf("mesh: this host may write nothing any more: %v", err)
		m.fatal <- err
	}
}

func (m *meshState) renew(ctx context.Context) {
	every := m.host.RenewEvery()
	wait := every
	for {
		select {
		case <-ctx.Done():
			return
		case <-time.After(wait):
		}
		one, cancel := context.WithTimeout(ctx, every)
		err := m.host.Renew(one)
		cancel()
		switch {
		case err == nil:
			wait = every
		case ctx.Err() != nil:
			return
		case errors.Is(err, mesh.ErrLeaseLost):
			m.lose(err)
			return
		default:
			log.Printf("mesh: %v", err)
			wait = every / 5
		}
	}
}

// meshUpkeep looks after the characters played here: it disconnects those the
// site edited or deleted, pays what other hosts owe them, and writes again
// what the database did not take.
func (s *Server) meshUpkeep(ctx context.Context) {
	m := s.mesh
	every := time.NewTicker(m.host.RenewEvery())
	defer every.Stop()
	swept := time.Now()
	for {
		select {
		case <-ctx.Done():
			return
		case <-every.C:
		case <-m.poke:
		}
		if !m.live() {
			continue
		}
		if m.stateOwed.Load() {
			m.tellState()
		}
		s.meshCheck(ctx)
		s.structWriteMu.Lock()
		if !m.unsaved.empty() {
			s.meshWrite(nil, nil, nil)
		}
		s.structWriteMu.Unlock()
		if time.Since(swept) > 10*time.Minute {
			swept = time.Now()
			one, cancel := context.WithTimeout(ctx, storeTimeout)
			if err := m.db.Sweep(one); err != nil {
				log.Printf("mesh: sweeping: %v", err)
			}
			cancel()
		}
	}
}

func (s *Server) meshCheck(ctx context.Context) {
	m := s.mesh
	byChar := map[string]*identity{}
	var chars []*mesh.Character
	s.mu.Lock()
	for _, id := range m.idents {
		if !id.mesh.shut {
			byChar[id.mesh.char.ID] = id
			chars = append(chars, id.mesh.char)
		}
	}
	s.mu.Unlock()
	ctx, cancel := context.WithTimeout(ctx, storeTimeout)
	defer cancel()
	lost, inbox, err := m.host.Check(ctx, chars)
	if err != nil {
		if ctx.Err() == nil {
			log.Printf("mesh: %v", err)
		}
		return
	}
	for _, ch := range lost {
		id := byChar[ch.ID]
		s.mu.Lock()
		leaving := id.mesh.shut
		s.mu.Unlock()
		if !leaving {
			s.meshDrop(id, "edited or deleted on the site")
		}
	}
	owed := map[*identity][]mesh.Grant{}
	for _, g := range inbox {
		owed[byChar[g.CharacterID]] = append(owed[byChar[g.CharacterID]], g)
	}
	for id, grants := range owed {
		c := id.mesh.c
		s.announceXP(c, c.creditXP(func() map[string]int64 { return id.mesh.takeGrants(grants) }))
	}
}

// meshXP is a grant's content.
type meshXP struct {
	XP map[string]int64 `json:"xp"`
}

// takeGrants is the XP of the grants that are not on the sheet yet, and marks
// them as on it. Under identity.mu, together with the change to the sheet.
func (ms *meshSession) takeGrants(grants []mesh.Grant) map[string]int64 {
	sum := map[string]int64{}
	for _, g := range grants {
		if ms.applied[g.ID] {
			continue
		}
		var v meshXP
		if err := json.Unmarshal([]byte(g.JSON), &v); err != nil || len(v.XP) == 0 {
			log.Printf("mesh: grant %s is unreadable and stays: %v", g.ID, err)
			continue
		}
		if ms.applied == nil {
			ms.applied = map[string]bool{}
		}
		ms.applied[g.ID] = true
		ms.collect = append(ms.collect, g.ID)
		for skill, xp := range v.XP {
			sum[skill] += xp
		}
	}
	return sum
}

// meshDrop disconnects a character whose memory here is worth nothing any
// more, without saving it.
func (s *Server) meshDrop(id *identity, why string) {
	if id.mesh.lost.Swap(true) {
		return
	}
	meshRefused.Inc()
	log.Printf("mesh: dropping character %s: %s", id.mesh.char.ID, why)
	go id.mesh.c.fail() // it may hold locks the last steps need
}

// ---- joining and leaving --------------------------------------------------

// takeCharacter makes this host the character's owner and loads its bank and
// holds. The row returned replaces the one read before, which may be older.
// False: the connection has been closed. No lock but sessionMu held.
func (s *Server) takeCharacter(ctx context.Context, c *client, token, name string, row *store.Player) (*store.Player, bool) {
	if s.mesh == nil || token == "" {
		return row, true
	}
	m := s.mesh
	ctx, cancel := context.WithTimeout(ctx, storeTimeout)
	defer cancel()
	if row == nil {
		if err := s.createGuest(ctx, token, name); err != nil {
			log.Printf("mesh: a guest's row: %v", err)
			c.fail()
			return nil, false
		}
	}
	taken, err := m.host.TakeCharacter(ctx, token, m.place)
	switch {
	case errors.Is(err, mesh.ErrTransfer):
		// In the middle of an arrival that nobody here is making: bring it to
		// an end, and let the gateway look again in a moment.
		m.crossing.Add(1)
		go func() {
			defer m.crossing.Done()
			s.recoverLate(token)
		}()
		if !c.notOwner() {
			c.fail()
		}
		return nil, false
	case errors.Is(err, mesh.ErrHeld):
		if c.notOwner() {
			return nil, false
		}
		log.Printf("join: refused, already playing on another host")
		c.refuseSeated()
		return nil, false
	case errors.Is(err, mesh.ErrNoCharacter):
		if c.notOwner() {
			return nil, false
		}
		joinRefused.Inc()
		log.Printf("join: refused, the character is not in %s", m.place.ID)
		c.refuse()
		return nil, false
	case err != nil:
		log.Printf("join: %v", err)
		c.fail()
		return nil, false
	}
	c.taken = taken
	s.mu.Lock()
	for _, r := range taken.Storage {
		if _, err = s.loadRowLocked(r); err != nil {
			break
		}
	}
	s.mu.Unlock()
	if err != nil {
		log.Printf("join: storage of character %s: %v", taken.ID, err)
		c.fail() // the reader releases it
		return nil, false
	}
	return taken.Row, true
}

// meshAttach gives a new identity its character. Under s.mu, before the
// identity is anybody else's.
func (s *Server) meshAttach(c *client, id *identity) {
	if c.taken == nil {
		return
	}
	id.mesh = &meshSession{srv: s, c: c, char: c.taken.Character}
	if id.player.Skills.XP == nil {
		id.player.Skills.XP = map[string]int64{}
	}
	for skill, xp := range id.mesh.takeGrants(c.taken.Inbox) {
		id.player.Skills.XP[skill] += xp
	}
	s.mesh.idents[id.token] = id
}

// holdOpenLocked is whether owner's holds are here to use: a mesh host has
// them only while the owner plays here. Under s.mu.
func (s *Server) holdOpenLocked(owner string) bool {
	if s.mesh == nil || owner == "" || strings.HasPrefix(owner, "session:") {
		return true
	}
	id := s.mesh.idents[owner]
	return id != nil && !id.mesh.shut
}

// sweepVehiclesLocked takes the vehicles of characters that left out of the
// world: owner and hold may be on another host by now. They come back with the
// owner. Not before vehicleStay, so a short disconnect finds them where they
// stood, and not from under a passenger. Their holds are closed meanwhile. It
// looks once a second. Under s.mu.
func (s *Server) sweepVehiclesLocked(tick uint32) {
	if s.mesh == nil || tick%uint32(sim.TickHz) != 0 {
		return
	}
	var gone []uint32
next:
	for _, id := range s.world.Order() {
		e := s.world.Ents[id]
		owner, ok := ownedVehicle(e)
		if !ok || s.holdOpenLocked(owner) || time.Since(s.mesh.left[owner]) < s.mesh.stay {
			continue
		}
		if v, ok := e.Data.(sim.Seater); ok {
			for _, who := range v.Bank().Seats {
				if who != 0 {
					continue next
				}
			}
		}
		gone = append(gone, id)
	}
	for _, id := range gone {
		s.world.Remove(id)
	}
	for owner, at := range s.mesh.left {
		if time.Since(at) > s.mesh.stay {
			delete(s.mesh.left, owner)
		}
	}
}

// meshRelease is an identity's last save: its row, bank and holds, and the end
// of the ownership, tried until the database says yes or no. No lock held.
func (s *Server) meshRelease(id *identity) {
	s.mu.Lock()
	id.mesh.shut = true // from here nothing changes its holds
	s.mu.Unlock()
	id.saveMu.Lock()
	discarded := id.discarded
	id.saveMu.Unlock()
	if !discarded {
		row := id.copyRow()
		for !id.mesh.lost.Load() {
			s.structWriteMu.Lock()
			s.mesh.unsaved.add(row, nil, nil)
			err := s.meshFlush(id)
			s.structWriteMu.Unlock()
			if err == nil {
				s.meshForget(id.token, id)
				return
			}
			if !s.meshAgain() {
				return // the lease ends, and with it the ownership
			}
		}
	}
	s.structWriteMu.Lock()
	delete(s.mesh.unsaved.rows, id)
	s.structWriteMu.Unlock()
	s.releaseUnsaved(id.token, id.mesh.char)
	s.meshForget(id.token, id)
}

// meshAgain waits a moment and says whether another try makes sense.
func (s *Server) meshAgain() bool {
	if s.mesh.dead.Load() || s.isClosing() && !s.mesh.live() {
		return false
	}
	time.Sleep(200 * time.Millisecond)
	return true
}

// releaseUnsaved ends the ownership of a character and changes nothing else.
func (s *Server) releaseUnsaved(token string, char *mesh.Character) {
	defer s.mesh.host.Forget(char) // also when it is not this host's any more
	for {
		s.structWriteMu.Lock()
		ctx, cancel := context.WithTimeout(context.Background(), storeTimeout)
		err := s.mesh.host.Save(ctx, mesh.Save{Place: s.mesh.place, Characters: []mesh.CharacterSave{{Character: char, Release: true}}})
		cancel()
		s.structWriteMu.Unlock()
		if err == nil || errors.Is(err, mesh.ErrNotOwner) || !s.meshAgain() {
			return
		}
	}
}

// meshForget drops what this host kept for a character that left.
func (s *Server) meshForget(token string, id *identity) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.mesh.idents[token] != id {
		return
	}
	delete(s.mesh.idents, token)
	s.mesh.left[token] = time.Now()
	delete(s.banks, bankKey(token))
	for key, h := range s.cargo {
		if h.Owner == token {
			delete(s.cargo, key)
		}
	}
}

// EditCharacter is the site's edit on a mesh host: whichever host has the
// character ends its session first, after a full save. ErrHeld: it could not,
// or the player was back at once each time.
func (s *Server) EditCharacter(ctx context.Context, token, name, hair, skin, suit string) error {
	var err error
	for range 3 {
		var at mesh.Route
		if at, err = s.mesh.db.Owner(ctx, token); err != nil {
			return err
		}
		call := &mesh.Call{Characters: []string{at.CharacterID}}
		var ended error
		switch at.HostUID {
		case "":
		case s.mesh.host.UID:
			_, ended = s.endSessions(ctx, call)
		default:
			one, cancel := context.WithTimeout(ctx, storeTimeout)
			_, ended = s.callHost(one, &mesh.Transfer{ToHost: at.HostUID, ToAddr: at.Addr}, mesh.EndPath, func(c *mesh.Call) { c.Characters = call.Characters })
			cancel()
		}
		if ended != nil {
			log.Printf("mesh: ending a session before an edit: %v", ended)
		}
		if err = s.mesh.db.EditCharacter(ctx, token, name, hair, skin, suit); !errors.Is(err, mesh.ErrHeld) {
			return err
		}
	}
	return err
}

// endSessions disconnects the characters of call after a full save, and
// returns when that is done (mesh.EndPath).
func (s *Server) endSessions(_ context.Context, call *mesh.Call) (string, error) {
	var end []*client
	s.mu.Lock()
	for _, c := range s.seats {
		if c.ident != nil && c.ident.mesh != nil && slices.Contains(call.Characters, c.ident.mesh.char.ID) {
			end = append(end, c)
		}
	}
	s.mu.Unlock()
	for _, c := range end {
		c.refuse()
	}
	return "", nil
}

// awaitLive holds a command while the host may not act (SERVER-MESH F14);
// false when the connection or the server ends first.
func (s *Server) awaitLive(c *client) bool {
	for !s.mesh.live() {
		if s.mesh.dead.Load() || s.isClosing() {
			return false
		}
		select {
		case <-c.done:
			return false
		case <-time.After(50 * time.Millisecond):
		}
	}
	return true
}

// meshDrain writes what is still unsaved at the end, once everybody has left.
func (s *Server) meshDrain() {
	if s.mesh == nil {
		return
	}
	for {
		s.structWriteMu.Lock()
		done := s.mesh.unsaved.empty() || s.meshWrite(nil, nil, nil) == nil
		s.structWriteMu.Unlock()
		if done || !s.meshAgain() {
			return
		}
	}
}

// ---- writing --------------------------------------------------------------

// meshWrite writes keys' present state, a bag and grants, with everything the
// database did not take before. Under structWriteMu, s.mu NOT held.
func (s *Server) meshWrite(row *rowCopy, keys []string, grants []mesh.Grant) error {
	s.mesh.unsaved.add(row, keys, grants)
	return s.meshFlush(nil)
}

// meshFlush writes everything unsaved; for leaving (nil for none) also all its
// storage, and the release. Under structWriteMu, s.mu NOT held.
func (s *Server) meshFlush(leaving *identity) error {
	m := s.mesh
	b := &m.unsaved
	if m.dead.Load() {
		return mesh.ErrLeaseLost
	}
	// Until a crew's first save is in, a save of one is a save of all: a crash
	// after it would leave the others on the far side of the border.
	for _, id := range slices.Collect(maps.Keys(b.rows)) {
		if !id.mesh.arrived {
			continue
		}
		for _, mate := range id.mesh.crew {
			if mate.id.mesh.arrived {
				b.add(mate, nil, nil) // unless a newer one waits already
			}
		}
	}
	save := mesh.Save{Place: m.place, Grants: b.grants}
	chars := map[*identity]*mesh.CharacterSave{}
	part := func(id *identity) *mesh.CharacterSave {
		if chars[id] == nil {
			chars[id] = &mesh.CharacterSave{Character: id.mesh.char}
		}
		return chars[id]
	}
	keys := map[string]bool{}
	s.mu.Lock()
	for key := range b.keys {
		keys[key] = true
	}
	if leaving != nil {
		keys[bankKey(leaving.token)] = true
		for key, h := range s.cargo {
			if h.Owner == leaving.token {
				keys[key] = true
			}
		}
	}
	var buildings []string
	for key := range keys {
		if h, ok := s.holdOrBankLocked(key); ok {
			if h == nil {
				continue
			}
			if id := m.idents[h.Owner]; id != nil && !id.mesh.away.Load() {
				p := part(id)
				p.Storage = append(p.Storage, store.Structure{ID: h.Key, Owner: h.Owner, Item: h.Item,
					Stacks: append([]store.Stack{}, h.Stacks...)})
			}
			continue
		}
		if s.settling[key] != nil {
			continue // meshSettle deletes it, together with paying its debt
		}
		buildings = append(buildings, key)
		if st, live := s.structureRowLocked(key); live {
			save.Put = append(save.Put, st)
		} else {
			save.Delete = append(save.Delete, key)
		}
	}
	s.mu.Unlock()
	for id, row := range b.rows {
		if id.mesh.away.Load() {
			continue
		}
		bag, done := row.begin()
		defer done()
		if bag != nil {
			p := part(id)
			p.Row, p.Collect, p.Arrived = bag, row.collect, id.mesh.arrived
			p.Safe = s.safePlace(id.mesh.c)
		}
	}
	if leaving != nil {
		part(leaving).Release = true
	}
	if len(chars) == 0 && len(save.Put) == 0 && len(save.Delete) == 0 && len(save.Grants) == 0 {
		*b = meshBatch{}
		return nil
	}
	err := error(nil)
	for id, p := range chars {
		if id.mesh.lost.Load() {
			err = mesh.ErrNotOwner
		}
		save.Characters = append(save.Characters, *p)
	}
	if err == nil {
		ctx, cancel := context.WithTimeout(context.Background(), storeTimeout)
		err = m.host.Save(ctx, save)
		cancel()
	}
	switch {
	case err == nil:
		for id, row := range b.rows {
			if p := chars[id]; p != nil && p.Row != nil {
				id.mesh.arrived = false
			}
			row.wrote()
		}
		if leaving != nil {
			leaving.closed = true // begin holds its putMu
		}
		*b = meshBatch{}
	case errors.Is(err, mesh.ErrLeaseLost), errors.Is(err, mesh.ErrPlaceLost):
		m.lose(err)
	case errors.Is(err, mesh.ErrNotOwner), errors.Is(err, mesh.ErrIDTaken):
		*b = meshBatch{}
		for id := range chars {
			s.meshDrop(id, err.Error())
		}
		s.reloadBuildings(buildings)
	default:
		log.Printf("mesh: %d character(s) and %d building(s) not saved yet: %v", len(chars), len(buildings), err)
	}
	return err
}

// safePlace is where a character comes back to. On a planet that is the pad,
// and nothing is written; in space it is where it stands on the station, or
// wherever its ship was.
func (s *Server) safePlace(c *client) *mesh.SafePlace {
	if !s.inSpace() || c == nil {
		return nil
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if e := c.entity; e != nil && c.seat == 0 && s.terrain.At(e.State.Pos).Deck != nil {
		return &mesh.SafePlace{Place: s.mesh.place.ID, Pos: e.State.Pos, Foot: true}
	}
	if c.shipQuat == [4]float64{} {
		return nil
	}
	return &mesh.SafePlace{Place: s.mesh.place.ID, Pos: c.shipPos, Quat: c.shipQuat}
}

// reloadBuildings puts the stored state of keys back into the world after a
// refused write. Under structWriteMu, s.mu NOT held.
func (s *Server) reloadBuildings(keys []string) {
	if len(keys) == 0 {
		return
	}
	m := s.mesh
	var rows []store.Structure
	for {
		ctx, cancel := context.WithTimeout(context.Background(), storeTimeout)
		var err error
		rows, err = m.host.Buildings(ctx, m.place)
		cancel()
		if err == nil {
			break
		}
		log.Printf("mesh: reading refused buildings again: %v", err)
		if !m.live() {
			m.lose(err) // the world shows what is not so, and must not be saved
			return
		}
		time.Sleep(200 * time.Millisecond)
	}
	want := map[string]bool{}
	for _, key := range keys {
		want[key] = true
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	for _, id := range append([]uint32(nil), s.world.Order()...) {
		if st := structureOf(s.world.Ents[id]); st != nil && want[st.Key] {
			s.world.Remove(id)
		}
	}
	for _, r := range rows {
		if want[r.ID] {
			if _, err := s.loadRowLocked(r); err != nil {
				m.lose(err)
				return
			}
		}
	}
	s.syncWorldEnts()
}

// meshSettle is settlePickUp on a mesh host: the makers a machine still owes
// may be played on other hosts, or not at all, so each is paid through the
// inbox, in the transaction that deletes the machine and saves the bag it is
// now in.
func (s *Server) meshSettle(key string, by *client) {
	var row *rowCopy
	if by != nil {
		row = by.ident.copyRow()
	}
	s.structWriteMu.Lock()
	defer s.structWriteMu.Unlock()
	s.mu.Lock()
	debt := s.settling[key]
	delete(s.settling, key)
	s.mu.Unlock()
	if debt == nil {
		return
	}
	var grants []mesh.Grant
	for token, xp := range debt {
		if strings.HasPrefix(token, "session:") || len(xp) == 0 {
			continue
		}
		grants = append(grants, mesh.Grant{ID: rand.Text(), Token: token, JSON: string(encodeJSON(meshXP{xp}))})
	}
	s.meshWrite(row, []string{key}, grants) // kept and tried again if it fails
	select {
	case s.mesh.poke <- struct{}{}:
	default:
	}
}
