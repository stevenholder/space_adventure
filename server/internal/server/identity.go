// Identity: token -> player row (docs/tasks/phase2-wave2.md "W2-15";
// docs/PROTOCOL.md "Identity token"; docs/ARCHITECTURE.md "Persistence").
//
// The tick loop never touches the database. It reads and writes the
// in-memory store.Player struct that an identity owns; the store is only
// touched on join, on disconnect, and once every saveInterval, and always
// from a goroutine the tick loop never waits on.
package server

import (
	"context"
	"log"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"

	"go.opentelemetry.io/otel/codes"
	"go.opentelemetry.io/otel/trace"
)

// saveInterval is how often a joined session autosaves while connected.
const saveInterval = 30 * time.Second

// storeTimeout bounds a single background store call.
const storeTimeout = 5 * time.Second

// identity is one connection's persistence session. player is mutated by
// the tick loop (credits, inventory, position, ...) and read by the
// background saver, so every access goes through mu.
//
// Concurrency: mutex + snapshot-under-lock. save() takes mu only long
// enough to copy the struct; the copy, not the live struct, is handed to
// the goroutine that calls the store, so the DB round trip never holds the
// lock the tick loop needs.
type identity struct {
	st    *store.Store // nil for an ephemeral session (Token == "")
	mesh  *meshSession // nil without the mesh (mesh.go), and for an ephemeral session
	token string
	// session carries the join span (no deadline, no cancel) so autosaves
	// land in the player's session trace instead of one root trace each.
	session context.Context

	mu     sync.Mutex
	player store.Player
	// gen counts Mutates (Phase 30): the gear sweep re-weighs a row whose
	// gen moved since it last looked.
	gen atomic.Uint64

	stop     chan struct{}
	stopOnce sync.Once
	wg       sync.WaitGroup

	// saveMu is held across a whole save (snapshot + write) so discard can
	// wait out one in flight; discarded (guarded by saveMu) stops every
	// later one. A deleted account's character must never be written back:
	// PutPlayer would re-INSERT it, owned by an account that is gone.
	saveMu    sync.Mutex
	discarded bool

	// Two paths write the row: save, and a move of items between the bag and
	// storage (storage.go). A copy of the row takes the next rev under mu;
	// putMu is held across the store write, and a copy older than the last
	// one written is not written over it. closed: the final save is done, and
	// the row may already be another session's. putMu guards written, closed.
	rev     uint64
	putMu   sync.Mutex
	written uint64
	closed  bool
}

// rowCopy is the row at one moment. rev orders copies of one identity.
type rowCopy struct {
	id  *identity
	p   store.Player
	rev uint64
	// collect names the grants p contains (mesh.go).
	collect []string
}

// copyLocked copies the row for a store write. Under id.mu.
func (id *identity) copyLocked() *rowCopy {
	id.rev++
	r := &rowCopy{id: id, p: id.player.Clone(), rev: id.rev}
	if id.mesh != nil {
		r.collect = id.mesh.collect // only ever appended to
	}
	return r
}

func (id *identity) copyRow() *rowCopy {
	id.mu.Lock()
	defer id.mu.Unlock()
	return id.copyLocked()
}

// loadPlayer reads token's row: nil for an empty token, a missing row, or
// a failed read (logged). Separate from joinIdentity so join can judge the
// row (strict join, Phase 16) from the same single read.
func loadPlayer(ctx context.Context, st *store.Store, token string) *store.Player {
	if token == "" || st == nil {
		return nil
	}
	loaded, err := callStore(ctx, "store.get_player", func(ctx context.Context) (*store.Player, error) {
		return st.GetPlayer(ctx, token)
	})
	if err != nil {
		log.Printf("identity: load %s: %v", store.LogID(token), err)
		return nil
	}
	return loaded
}

// joinIdentity adopts loaded (token's row, from loadPlayer), or builds the
// default loadout, and — for a non-empty token — starts the autosave loop.
// An empty token is an EPHEMERAL session: the server never mints a token,
// so an empty one means no row is ever read or written for it
// (docs/PROTOCOL.md).
func joinIdentity(ctx context.Context, st *store.Store, reg *defs.Registry, token, name string, spawn [3]float64, loaded *store.Player) *identity {
	id := newIdentity(ctx, st, reg, token, name, spawn, loaded)
	id.start()
	return id
}

// start begins the autosaves; there are none for an ephemeral session.
func (id *identity) start() {
	if id.st != nil {
		id.wg.Add(1)
		go id.autosave()
	}
}

// newIdentity is joinIdentity before the first autosave is due.
func newIdentity(ctx context.Context, st *store.Store, reg *defs.Registry, token, name string, spawn [3]float64, loaded *store.Player) *identity {
	id := &identity{token: token, stop: make(chan struct{}),
		session: trace.ContextWithSpanContext(context.Background(), trace.SpanContextFromContext(ctx))}
	id.player = defaultPlayer(reg, token, name, spawn)

	if token == "" {
		return id
	}
	id.st = st
	if loaded != nil {
		id.player = *loaded
		// Phase 29: an older row's stacks of unique items, skin ids and
		// item-id worn slots become instances, lazily, here.
		if err := sim.Normalize(&id.player, reg); err != nil {
			log.Printf("identity: migrating %s: %v", store.LogID(token), err)
		}
		sim.IssueUndersuit(&id.player, reg)
	}
	return id
}

// defaultPlayer builds the starting row for a brand-new or ephemeral
// player: start credits, start items, and the given spawn position.
// NewDefaultPlayer is defaultPlayer for callers outside the gateway — the
// web package mints account players with exactly a joining guest's start
// (Phase 7): one definition of "a new player", not two.
func NewDefaultPlayer(reg *defs.Registry, token, name string, spawn [3]float64) store.Player {
	return defaultPlayer(reg, token, name, spawn)
}

func defaultPlayer(reg *defs.Registry, token, name string, spawn [3]float64) store.Player {
	p := store.Player{
		Token:       token,
		CharacterID: store.NewCharacterID(),
		Name:        name,
		Credits:     reg.StartCredits,
		Equipped:    map[string]store.Stack{},
		Pos:         spawn,
		Planet:      reg.Planet.ID,
	}
	for _, it := range reg.StartItems {
		if err := sim.Grant(&p, reg, defs.ItemQty{Item: it.Item, Qty: it.Qty, Grade: it.Grade}, "", sim.BaseQuality); err != nil {
			log.Printf("start: %s x%d does not fit the new bag: %v", it.Item, it.Qty, err) // a bag full of seeds: the rest still land
		}
	}
	sim.IssueUndersuit(&p, reg)
	return p
}

// Snapshot returns a copy of the current player row. Safe to call from the
// tick loop or any other goroutine. A DEEP copy: a plain struct copy shares
// the Equipped/Inventory/... maps and slices with the live row, and reading
// them after the lock drops raced every Mutate (go test -race, 2026-10-03:
// syncEquipped vs an equip cmd -- a concurrent map read/write is fatal).
func (id *identity) Snapshot() store.Player {
	id.mu.Lock()
	defer id.mu.Unlock()
	return id.player.Clone()
}

// Mutate applies fn to the live player row under the lock. The tick loop
// and cmd handlers use this for every read-modify-write.
func (id *identity) Mutate(fn func(p *store.Player)) {
	id.mu.Lock()
	defer id.mu.Unlock()
	had := id.player.Credits
	fn(&id.player)
	if d := id.player.Credits - had; d > 0 {
		credits.WithLabelValues("earned").Add(float64(d))
	} else if d < 0 {
		credits.WithLabelValues("spent").Add(float64(-d))
	}
	id.gen.Add(1) // Phase 30: the gear sweep re-weighs a changed row
}

// autosave saves every saveInterval until Close stops it.
func (id *identity) autosave() {
	defer id.wg.Done()
	t := time.NewTicker(saveInterval)
	defer t.Stop()
	for {
		select {
		case <-t.C:
			id.save(id.session)
		case <-id.stop:
			return
		}
	}
}

// save snapshots the player row under the lock, then hands the copy to a
// background goroutine bounded by storeTimeout. A failure is logged and
// otherwise ignored: a database outage must not disconnect players
// mid-fight (docs/ARCHITECTURE.md "Persistence").
func (id *identity) save(parent context.Context) {
	if id.st == nil {
		return // ephemeral session: never write a row
	}
	id.saveMu.Lock()
	defer id.saveMu.Unlock()
	if id.discarded {
		return
	}
	row := id.copyRow()
	if id.mesh != nil {
		s := id.mesh.srv
		s.structWriteMu.Lock()
		defer s.structWriteMu.Unlock()
		s.meshWrite(row, nil, nil)
		return
	}
	id.putMu.Lock()
	for row.rev < id.written { // a move wrote a newer bag since the copy
		id.putMu.Unlock()
		row = id.copyRow()
		id.putMu.Lock()
	}
	defer id.putMu.Unlock()
	if _, err := callStore(parent, "store.put_player", func(ctx context.Context) (struct{}, error) {
		return struct{}{}, id.st.PutPlayer(ctx, &row.p)
	}); err != nil {
		log.Printf("identity: save %s: %v", store.LogID(id.token), err)
		return
	}
	id.written = row.rev
}

// discard makes every later save a no-op, after waiting out one in flight.
func (id *identity) discard() {
	id.saveMu.Lock()
	id.discarded = true
	id.saveMu.Unlock()
}

// retag sets the row's name and looks (a web edit, Phases 18 and 21) after
// waiting out a save in flight, so every later save carries them; the live
// entity keeps its old ones until the next join.
func (id *identity) retag(name, hair, skin, suit, bodyID string) {
	id.saveMu.Lock()
	defer id.saveMu.Unlock()
	id.Mutate(func(p *store.Player) { p.Name, p.Hair, p.Skin, p.Suit, p.Body = name, hair, skin, suit, bodyID })
}

// Close stops the autosave loop and performs one final, synchronous save
// (still off the tick loop — Close is called from connection teardown,
// never from tick()) so a clean disconnect is not lost.
func (id *identity) Close(ctx context.Context) {
	id.stopOnce.Do(func() { close(id.stop) })
	id.wg.Wait()
	if id.mesh != nil {
		id.mesh.srv.meshRelease(id)
		return
	}
	id.save(ctx)
	id.putMu.Lock()
	id.closed = true
	id.putMu.Unlock()
}

// callStore runs fn on a background goroutine under a storeTimeout
// deadline and waits for it. It never runs from the tick loop; callers are
// join/save/Close, all off that loop. Returning on ctx.Done() even if fn
// has not finished keeps a stuck driver from hanging the caller forever.
func callStore[T any](parent context.Context, name string, fn func(context.Context) (T, error)) (v T, err error) {
	ctx, span := tracer.Start(parent, name)
	began, op := time.Now(), strings.TrimPrefix(name, "store.")
	defer func() {
		storeSeconds.WithLabelValues(op).Observe(time.Since(began).Seconds())
		if err != nil {
			storeErrors.WithLabelValues(op).Inc()
			span.SetStatus(codes.Error, err.Error())
		}
		span.End()
	}()
	ctx, cancel := context.WithTimeout(ctx, storeTimeout)
	defer cancel()
	type result struct {
		v   T
		err error
	}
	done := make(chan result, 1)
	go func() {
		v, err := fn(ctx)
		done <- result{v, err}
	}()
	select {
	case r := <-done:
		return r.v, r.err
	case <-ctx.Done():
		var zero T
		return zero, ctx.Err()
	}
}
