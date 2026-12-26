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

	"github.com/prometheus/client_golang/prometheus"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/limits"
	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

type meshState struct {
	db    *mesh.DB
	host  *mesh.Host
	place mesh.Place

	dead  atomic.Bool   // the lease or the place is gone, for good
	fatal chan error    // says so, once
	poke  chan struct{} // look for news now
	stop  context.CancelFunc
	wg    sync.WaitGroup
	end   sync.Once

	state     atomic.Value // string: what this host last said it does
	stateOwed atomic.Bool  // the database did not take it yet

	// idents is every character this host may save, by token, from the join to
	// the end of its last save. Under s.mu.
	idents map[string]*identity
	// arriving are the vehicles whose crossing to here was never saved by the
	// host before this one (RecoverArrivals).
	arriving []store.Vehicle
	// Crossings (travel.go, arrive.go). Under s.mu.
	here     *defs.Place // this host's place; nil when the system has none such
	secret   []byte      // for talking to the other hosts; nil until StreamHandler
	limits   *limits.File
	noTravel bool
	trips    map[uint32]*trip     // on their way out, by ship
	expect   map[string]*expected // on their way in, by transfer
	line     []*berth             // those that wait for room, berths.go
	pace     limits.Pace
	crossing sync.WaitGroup // decisions under way
	late     sync.Mutex     // one recoverLate at a time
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
	ship string // the vehicle they came in, "" for a loaner

	// Grants already on the sheet, and so never paid again; every save
	// collects them. Under identity.mu.
	// ponytail: grows by one short id a payment until the player leaves.
	applied map[string]bool
	collect []string
	notes   []string // not yet read out to the player (readNotes)
}

// MeshOptions is how this process takes part.
type MeshOptions struct {
	DSN   string
	Place string // "" is the planet's own id
	Addr  string // where other hosts would reach this one
	Build string
	// Limits is how many players it takes (docs/PLAYER-LIMITS.md); nil has the
	// defaults.
	Limits   *limits.File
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
	// Not the planet: every one has its own, and ships fly between them.
	data, err := s.reg.MeshData()
	if err != nil {
		db.Close()
		return err
	}
	hash := sha256.Sum256(data)
	host, err := db.Register(ctx, mesh.HostInfo{Addr: o.Addr, Build: o.Build, DataHash: hex.EncodeToString(hash[:]), Capacity: o.Limits.Now().Place(o.Place).Cap})
	if err != nil {
		db.Close()
		return err
	}
	run, stop := context.WithCancel(context.Background())
	m := &meshState{db: db, host: host, place: mesh.Place{ID: o.Place}, idents: map[string]*identity{},
		here: s.reg.PlaceByID(o.Place), limits: o.Limits, noTravel: o.NoTravel, trips: map[uint32]*trip{}, expect: map[string]*expected{},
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
	s.ports = s.newPorts(s.Place()) // only now space is known to be it
	s.zones = sim.CruiseZones(s.reg.System, m.here)
	m.wg.Go(func() { s.meshUpkeep(run) })
	m.wg.Go(func() { o.Limits.Watch(run, o.Place) })
	s.startNeighbours(run, m)
	m.wg.Go(func() { s.partyUpkeep(run) })
	m.wg.Go(func() { s.newsUpkeep(run) })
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

// MeshCollectors is what a mesh host says about its connection to the database:
// the pool, and how old its lease is. Nil without the mesh.
func (s *Server) MeshCollectors() []prometheus.Collector {
	if s.mesh == nil {
		return nil
	}
	return []prometheus.Collector{s.mesh.db.Collector(), prometheus.NewGaugeFunc(prometheus.GaugeOpts{
		Name: "space_adventure_mesh_lease_age_seconds",
		Help: "Since the host's lease was last renewed. It stops the world at 10 s, and loses its place at 15 s.",
	}, func() float64 { return time.Since(s.mesh.host.Renewed()).Seconds() })}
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

// newsEvery is how often a host looks for what others did: an owner hears of a
// theft within 2 s, wherever they are (docs/VEHICLES.md "On the mesh").
const newsEvery = time.Second

// newsUpkeep tells the characters played here what other hosts did: what they
// are owed, and what became of their vehicles elsewhere.
func (s *Server) newsUpkeep(ctx context.Context) {
	every := time.NewTicker(newsEvery)
	defer every.Stop()
	for {
		select {
		case <-ctx.Done():
			return
		case <-every.C:
		case <-s.mesh.poke:
		}
		if s.mesh.live() {
			s.meshNews(ctx)
		}
	}
}

func (s *Server) meshNews(ctx context.Context) {
	byChar := map[string]*identity{}
	var chars []string
	s.mu.Lock()
	for _, id := range s.mesh.idents {
		if !id.mesh.shut {
			byChar[id.mesh.char.ID] = id
			chars = append(chars, id.mesh.char.ID)
		}
	}
	s.mu.Unlock()
	ctx, cancel := context.WithTimeout(ctx, storeTimeout)
	defer cancel()
	inbox, elsewhere, err := s.mesh.host.News(ctx, s.mesh.place, chars)
	if err != nil {
		if ctx.Err() == nil {
			log.Printf("%v", err)
		}
		return
	}
	rows := map[string][]vehicleRow{}
	for i := range elsewhere {
		v := &elsewhere[i]
		rows[v.Owner] = append(rows[v.Owner], s.newsRow(v, v.Planet))
	}
	s.mu.Lock()
	for char, id := range byChar {
		c := id.mesh.c
		if !c.elsewhereKnown || !slices.EqualFunc(c.elsewhere, rows[char], vehicleRow.same) {
			c.elsewhere, c.elsewhereKnown = rows[char], true
			s.tellOwner(char)
		}
	}
	s.mu.Unlock()
	owed := map[*identity][]mesh.Grant{}
	for _, g := range inbox {
		owed[byChar[g.CharacterID]] = append(owed[byChar[g.CharacterID]], g)
	}
	for id, grants := range owed {
		c := id.mesh.c
		s.announceXP(c, c.creditXP(func() map[string]int64 {
			xp, standing := id.mesh.takeGrants(grants)
			s.grantStanding(c, standing)
			return xp
		}))
		s.mu.Lock()
		here := s.clients[c.id] == c // else its join does it
		s.mu.Unlock()
		if here {
			s.readNotes(c)
		}
	}
}

// lookForNews makes newsUpkeep look now.
func (s *Server) lookForNews() {
	select {
	case s.mesh.poke <- struct{}{}:
	default:
	}
}

// meshUpkeep looks after the characters played here: it disconnects those the
// site edited or deleted, and writes again what the database did not take.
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
		}
		if !m.live() {
			continue
		}
		if m.stateOwed.Load() {
			m.tellState()
		}
		s.meshCheck(ctx)
		s.vehicleCheck(ctx)
		if err := s.removeLostStructures(ctx); err != nil && ctx.Err() == nil {
			log.Printf("structures: whose are left: %v", err)
		}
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
	lost, err := m.host.Check(ctx, chars)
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
}

// meshXP is a grant's content.
type meshXP struct {
	XP       map[string]int64 `json:"xp"`
	Standing map[string]int   `json:"standing,omitempty"` // changes (factions.go)
}

// takeGrants is the XP and the standing of the grants that are not on the sheet yet, and marks
// them as on it; notes among them are kept for readNotes. Under identity.mu, together with the change to the sheet.
func (ms *meshSession) takeGrants(grants []mesh.Grant) (map[string]int64, map[string]int) {
	sum, standing := map[string]int64{}, map[string]int{}
	for _, g := range grants {
		if ms.applied[g.ID] {
			continue
		}
		var note ownerNote
		var v meshXP
		if json.Unmarshal([]byte(g.JSON), &note) == nil && len(note.Taken)+len(note.Alarm) > 0 {
			ms.notes = append(ms.notes, g.JSON)
		} else if err := json.Unmarshal([]byte(g.JSON), &v); err != nil || len(v.XP)+len(v.Standing) == 0 {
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
		for faction, by := range v.Standing {
			standing[faction] += by
		}
	}
	return sum, standing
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
	theirs := taken.Vehicles
	if at := taken.Safe; at != nil && at.Vehicle != "" && at.Place == m.place.ID {
		theirs = append(theirs, at.Vehicle)
	}
	s.mu.Lock()
	unknown := slices.ContainsFunc(theirs, func(id string) bool { return s.vehicles[id] == nil })
	s.mu.Unlock()
	if unknown { // a crossing that took it away was undone, or another host's site made it
		s.structWriteMu.Lock()
		s.sameVehicles(nil)
		s.structWriteMu.Unlock()
	}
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
	xp, standing := id.mesh.takeGrants(c.taken.Inbox)
	for skill, n := range xp {
		id.player.Skills.XP[skill] += n
	}
	for faction, by := range standing {
		shiftStanding(&id.player.Allegiance, faction, by)
	}
	s.mesh.idents[id.token] = id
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
	delete(s.banks, bankKey(token))
}

// EditCharacter is the site's edit on a mesh host: whichever host has the
// character ends its session first, after a full save. ErrHeld: it could not,
// or the player was back at once each time.
func (s *Server) EditCharacter(ctx context.Context, token, name, hair, skin, suit, bodyID string) error {
	return editCharacter(ctx, s.mesh.db, s.endAt, token, name, hair, skin, suit, bodyID)
}

// endAt is endSession, of a session here too.
func (s *Server) endAt(ctx context.Context, at mesh.Route) error {
	if at.HostUID == s.mesh.host.UID {
		_, err := s.endSessions(ctx, &mesh.Call{Characters: []string{at.CharacterID}})
		return err
	}
	return endSession(ctx, s.mesh.secret, at)
}

// EndSessions sends away who plays the characters of tokens, wherever that is,
// after a full save.
func (s *Server) EndSessions(ctx context.Context, tokens []string) {
	if s.mesh != nil {
		endAll(ctx, s.mesh.db, s.endAt, tokens)
		return
	}
	var end []*client
	s.mu.Lock()
	for _, token := range tokens {
		if c := s.seats[token]; c != nil {
			end = append(end, c)
		}
	}
	s.mu.Unlock()
	for _, c := range end {
		c.refuse()
	}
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
	err := s.meshFlushOnce(leaving)
	if errors.Is(err, store.ErrVehicleStale) {
		// One vehicle that is not ours must not keep the rest from being saved.
		s.sameVehicles(nil)
		err = s.meshFlushOnce(leaving)
	}
	return err
}

func (s *Server) meshFlushOnce(leaving *identity) error {
	m := s.mesh
	b := &m.unsaved
	if m.dead.Load() {
		return mesh.ErrLeaseLost
	}
	// Until a crew's first save is in, a save of one is a save of all: a crash
	// after it would leave the others on the far side of the border.
	// So is a save of the ship they came in.
	s.mu.Lock()
	for _, key := range slices.Collect(maps.Keys(b.keys)) {
		if v := s.vehicles[key]; v != nil {
			for _, mate := range v.crew {
				if mate.id.mesh.arrived {
					b.add(mate, nil, nil)
				}
			}
		}
	}
	s.mu.Unlock()
	for _, id := range slices.Collect(maps.Keys(b.rows)) {
		if !id.mesh.arrived {
			continue
		}
		b.add(nil, []string{id.mesh.ship}, nil)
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
	}
	var buildings []string
	var vw vehicleWrite
	for key := range keys {
		if v := s.vehicles[key]; v != nil {
			vw.add(s, v)
			continue
		}
		if h, ok := s.bankLocked(key); ok {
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
	save.Make, save.Vehicles, save.Drop, save.Notes = vw.mk, vw.put, vw.drop, vw.notes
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
	if len(chars) == 0 && len(save.Put) == 0 && len(save.Delete) == 0 && len(save.Grants) == 0 && len(vw.of) == 0 {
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
	vw.done(s, err)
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
		for _, v := range vw.of {
			v.crew = nil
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
		s.sameVehicles(vw.of)
	default:
		log.Printf("mesh: %d character(s) and %d building(s) and %d vehicle(s) not saved yet: %v", len(chars), len(buildings), len(vw.of), err)
	}
	return err
}

// safePlace is where a character comes back to: what it sits in, or sat in when
// the connection ended, or where it stands on the station. On foot on a planet
// that is the port.
func (s *Server) safePlace(c *client) *mesh.SafePlace {
	if c == nil {
		return nil
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	at := &mesh.SafePlace{Place: s.mesh.place.ID, Foot: true}
	if c.sat != nil {
		*at = *c.sat
		at.Pos, at.Quat = c.shipPos, c.shipQuat
	} else if e := c.entity; e != nil {
		at.Pos = e.State.Pos
	}
	return at
}

// stowStranded has what was towed in open space, where no port is, stored at the
// station over the first planet. This host then finds it gone and that one finds
// it come (sameVehicles). No lock held.
func (s *Server) stowStranded(ctx context.Context) {
	if !s.inSpace() {
		return
	}
	s.mu.Lock()
	some := false
	for _, v := range s.vehicles {
		some = some || v.stored && !v.gone && !v.dirty && v.State == store.VehicleTowed
	}
	s.mu.Unlock()
	p := s.firstPlanet()
	i := slices.IndexFunc(s.reg.Ports, func(o defs.Port) bool { return o.Station && o.Place == p.ID })
	if !some || i < 0 {
		return
	}
	s.structWriteMu.Lock() // no save is under way
	defer s.structWriteMu.Unlock()
	if n, err := s.mesh.host.Stow(ctx, s.mesh.place, mesh.Place{ID: p.ID}, s.reg.Ports[i].ID); err != nil {
		log.Printf("vehicles: storing what was left in space: %v", err)
	} else if n > 0 {
		log.Printf("vehicles: %d left in space, stored at %s", n, s.reg.Ports[i].Name)
	}
}

// vehicleCheck compares which vehicles are here with what the database says, and
// whose they are with who is left: another host's site may have deleted one. They
// differ after a failover to a standby that had not heard of a crossing: the
// ship is then in two memories, or in none. No lock held.
func (s *Server) vehicleCheck(ctx context.Context) {
	if err := s.abandonLost(ctx); err != nil && ctx.Err() == nil {
		log.Printf("vehicles: whose are left: %v", err)
	}
	s.stowStranded(ctx)
	s.mu.Lock()
	here := map[string]bool{}
	for id, v := range s.vehicles {
		here[id] = v.stored && !v.gone && !v.handed && !v.held()
	}
	s.mu.Unlock()
	ctx, cancel := context.WithTimeout(ctx, storeTimeout)
	defer cancel()
	rows, err := s.mesh.host.VehicleIDs(ctx, s.mesh.place)
	if err != nil {
		if ctx.Err() == nil {
			log.Printf("%v", err)
		}
		return
	}
	same := true
	for id, arriving := range rows {
		if _, ok := here[id]; !ok && !arriving {
			same = false
		}
	}
	for id, sure := range here {
		if _, ok := rows[id]; !ok && sure {
			same = false
		}
	}
	if !same {
		s.structWriteMu.Lock()
		s.sameVehicles(nil)
		s.structWriteMu.Unlock()
	}
}

// sameVehicles makes the vehicles here the ones the database has in this place:
// one it has elsewhere, or not at all, goes, and one it has here and we do not
// know comes. The holds and owners of those in of are read back too: what went
// in or out was a move with a bag that is not ours. Under structWriteMu, s.mu
// NOT held.
func (s *Server) sameVehicles(of []*vehicle) {
	// Looked at before reading: what left by itself after that is not taken for
	// lost, nor what came for unknown.
	s.mu.Lock()
	here := map[string]*vehicle{}
	for id, v := range s.vehicles {
		if v.stored && !v.handed && !v.held() {
			here[id] = v
		}
	}
	s.mu.Unlock()
	ctx, cancel := context.WithTimeout(context.Background(), storeTimeout)
	defer cancel()
	rows, err := s.mesh.host.Vehicles(ctx, s.mesh.place)
	// After the rows: one that is waiting in them and not in this has been
	// brought in meanwhile, or nobody is left to come with it.
	var waiting map[string]bool
	if err == nil {
		waiting, err = s.mesh.host.VehicleIDs(ctx, s.mesh.place)
	}
	if err != nil {
		log.Printf("mesh: reading the vehicles again: %v", err)
		if of != nil {
			s.mesh.lose(err) // the world shows what is not so, and must not be saved
		}
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	for _, r := range rows {
		v := s.vehicles[r.ID]
		delete(here, r.ID)
		switch {
		case v == nil && !waiting[r.ID]:
			log.Printf("vehicle: %s %s is here after all", r.Def, r.ID)
			if err := s.loadVehicle(r); err != nil {
				s.mesh.lose(err)
				return
			}
			if v := s.vehicles[r.ID]; v != nil && r.ArrivalID != "" {
				s.vehicleChanged(v) // which ends that crossing
			}
			s.tellOwner(r.Owner)
		case v == nil: // its crossing is not over
		case slices.Contains(of, v), r.Rev > v.Rev: // or its owner was deleted
			v.Rev = max(v.Rev, r.Rev)
			if slices.Contains(of, v) {
				v.Stacks = r.Stacks
			}
			if v.Owner != r.Owner {
				s.setOwner(v, r.Owner, r.OwnerName)
			}
			if err := s.normalizeHold(v); err != nil {
				s.mesh.lose(err)
				return
			}
		}
	}
	for id, v := range here {
		if s.vehicles[id] != v || v.handed || v.held() {
			continue
		}
		log.Printf("vehicle: %s %s is not here", v.Def, id)
		s.loseVehicle(v)
	}
	s.syncWorldEnts()
}

// loseVehicle forgets v, which has a row in another place or none. Whoever sits
// in it is put down where one arrives. Under s.mu.
func (s *Server) loseVehicle(v *vehicle) {
	for _, c := range s.clients {
		if v.ent == nil || c.seat == 0 || c.seatVehicle != v.ent.ID {
			continue
		}
		c.seatVehicle, c.seat, c.sat = 0, 0, nil
		if s.inSpace() {
			s.standInSpace(c)
		} else {
			c.entity.State = s.clearSpawn(c.entity.ID)
			c.entity.PrevLook = c.entity.State.Facing
		}
	}
	if v.ent != nil {
		s.world.Remove(v.ent.ID)
		v.ent = nil
	}
	delete(s.vehicles, v.ID)
	delete(s.mesh.unsaved.keys, v.ID)
	s.tellOwner(v.Owner)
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
		grants = append(grants, mesh.Grant{ID: rand.Text(), Token: token, JSON: string(encodeJSON(meshXP{XP: xp}))})
	}
	s.meshWrite(row, []string{key}, grants) // kept and tried again if it fails
	s.lookForNews()
}
