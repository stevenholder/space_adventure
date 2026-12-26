// Package mesh is durable ownership between servers that share one database:
// host leases, who simulates a place, who may save a character, and moving a
// character from one host to another (docs/SERVER-MESH.md, frozen there).
//
// Postgres only: it stands on row locks and the database's clock. Everything
// here is safe against a host that is slow, paused or cut off, because each
// write proves its right inside its own transaction. Nothing here is called
// from a tick.
//
// The one rule behind every query: LOCK FIRST, then check the time in a
// statement of its own. Postgres tests a WHERE before it waits for a row lock
// and does not test it again unless the row changed, so a lease checked in the
// locking statement can have ended by the time the lock is granted.
package mesh

import (
	"cmp"
	"context"
	"crypto/rand"
	"database/sql"
	"encoding/hex"
	"errors"
	"fmt"
	"slices"
	"strings"
	"sync"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/stdlib"
	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/collectors"
	"github.com/prometheus/client_golang/prometheus/promauto"

	"space-adventure/server/internal/store"
)

// Contract is mesh_host.contract: hosts with different numbers never
// exchange a character.
const Contract = 3

const (
	leaseFor   = 15 * time.Second // how long a lease lasts; see Live and RenewEvery for the rest
	reserveFor = 10 * time.Second // how long a transfer stays reserved
	txTimeout  = "3000"           // ms; a stuck transaction must not block its own takeover
	keepDone   = time.Hour        // a finished transfer can still be asked about
)

// Refusals. None of them changed anything.
var (
	// ErrLeaseLost: this process may write nothing any more, for good.
	ErrLeaseLost = errors.New("mesh: the host's lease has ended")
	// ErrPlaceLost: the place is another host's, or a later lease's.
	ErrPlaceLost = errors.New("mesh: the place is not this host's")
	// ErrNotOwner: the character was taken, moved, edited or deleted.
	ErrNotOwner = errors.New("mesh: the character is not this host's")
	// ErrStale: a newer save of the character is already written.
	ErrStale = errors.New("mesh: a newer save is already written")
	// ErrHeld: the place, or the character, has a live owner.
	ErrHeld = errors.New("mesh: it has a live owner")
	// ErrNoCharacter: no such character, or not in that place.
	ErrNoCharacter = errors.New("mesh: no such character here")
	// ErrTransfer: the transfer is unknown, aborted or expired.
	ErrTransfer = errors.New("mesh: the transfer is over")
	// ErrIDTaken: a building with this id stands somewhere else.
	ErrIDTaken = errors.New("mesh: the building id is taken")
)

// dbNow is the database's clock now, not at the start of the transaction.
const dbNow = `(extract(epoch FROM clock_timestamp()) * 1000)::bigint`

// MaxStore is how many connections the store of a mesh host may open beside
// the pool below: the account site is all that uses it.
const MaxStore = 4

// DB is the mesh's own connection pool on the game's database.
type DB struct {
	sql   *sql.DB
	lease time.Duration // leaseFor, shorter in tests
}

// Open connects to a Postgres that already has migration 012.
func Open(dsn string) (*DB, error) {
	if !strings.HasPrefix(dsn, "postgres://") && !strings.HasPrefix(dsn, "postgresql://") {
		return nil, errors.New("mesh: SA_MESH needs Postgres (docs/SERVER-MESH.md)")
	}
	cfg, err := pgx.ParseConfig(dsn)
	if err != nil {
		return nil, fmt.Errorf("mesh: DATABASE_URL: %w", err)
	}
	cfg.RuntimeParams["statement_timeout"] = txTimeout
	cfg.RuntimeParams["idle_in_transaction_session_timeout"] = txTimeout
	db := stdlib.OpenDB(*cfg)
	db.SetMaxOpenConns(8) // with MaxStore, for every place and the gateway: under Postgres' 100
	db.SetMaxIdleConns(4)
	db.SetConnMaxLifetime(30 * time.Minute)
	return &DB{sql: db, lease: leaseFor}, nil
}

// dbSeconds is every transaction of the mesh, by what it does. A crossing waits
// for reserving, committing and taking; a lease for renewing.
var dbSeconds = promauto.NewHistogramVec(prometheus.HistogramOpts{
	Name: "space_adventure_mesh_db_seconds", Help: "Transactions of the mesh, by what they do.",
	Buckets: []float64{.001, .0025, .005, .01, .025, .05, .1, .25, .5, 1, 2.5, 5},
}, []string{"op"})

// Collector is the state of the connection pool, for a metrics registry.
func (d *DB) Collector() prometheus.Collector { return collectors.NewDBStatsCollector(d.sql, "mesh") }

// SetLease shortens the leases of hosts registered from now on, for tests.
func (d *DB) SetLease(l time.Duration) { d.lease = l }

// SetPool limits d to n connections, for a process that writes little.
func (d *DB) SetPool(n int) { d.sql.SetMaxOpenConns(n) }

// Close closes the pool. Leases run out by themselves; see Host.Release.
func (d *DB) Close() error { return d.sql.Close() }

// Place is one copy of a place. ID is the value of the `planet` columns.
type Place struct {
	ID       string
	Instance int
}

func (p Place) compare(q Place) int {
	return cmp.Or(cmp.Compare(p.ID, q.ID), cmp.Compare(p.Instance, q.Instance))
}

// HostInfo describes a server process to the others.
type HostInfo struct {
	Addr     string // where other hosts and gateways reach it
	Build    string
	DataHash string // of the game data: hosts with different data exchange nobody
	Capacity int
}

// Host is this process's registration: one lease, and the places held under
// it. Once the lease has ended every method answers ErrLeaseLost; register
// again for a new Host.
type Host struct {
	db   *DB
	UID  string
	Info HostInfo

	mu     sync.Mutex
	places map[Place]int64       // the epoch each was taken at
	taken  map[string]*Character // by token; taking while the database is asked
	good   time.Time             // just before the last renewal that worked was sent
}

// Register starts a lease for this process.
func (d *DB) Register(ctx context.Context, info HostInfo) (*Host, error) {
	h := &Host{db: d, UID: newID(), Info: info, places: map[Place]int64{}, taken: map[string]*Character{}, good: time.Now()}
	// Registrations nobody refers to any more, a day after they ended.
	if _, err := d.sql.ExecContext(ctx, `DELETE FROM mesh_host h WHERE lease_until_ms < `+dbNow+` - 86400000
		AND NOT EXISTS (SELECT 1 FROM mesh_place p WHERE p.host_uid = h.host_uid)
		AND NOT EXISTS (SELECT 1 FROM player c WHERE c.owner_host = h.host_uid)`); err != nil {
		return nil, fmt.Errorf("mesh: registering: %w", err)
	}
	if _, err := d.sql.ExecContext(ctx, `INSERT INTO mesh_host
		(host_uid, addr, build, contract, data_hash, state, capacity, lease_until_ms)
		VALUES ($1, $2, $3, $4, $5, 'starting', $6, `+dbNow+` + $7)`,
		h.UID, info.Addr, info.Build, Contract, info.DataHash, info.Capacity, d.lease.Milliseconds()); err != nil {
		return nil, fmt.Errorf("mesh: registering: %w", err)
	}
	return h, nil
}

// SetState says what the host does: "ready" or "draining".
func (h *Host) SetState(ctx context.Context, state string) error {
	return h.db.tx(ctx, "state", func(t *tx) error {
		if err := t.one(ErrLeaseLost, `UPDATE mesh_host SET state = $2 WHERE host_uid = $1`, h.UID, state); err != nil {
			return err
		}
		return t.live(h.UID)
	})
}

// Renew extends the lease. An ended lease stays ended.
func (h *Host) Renew(ctx context.Context) error {
	sent := time.Now()
	err := h.db.tx(ctx, "renewing", func(t *tx) error {
		if err := t.one(ErrLeaseLost, `SELECT 1 FROM mesh_host WHERE host_uid = $1 FOR NO KEY UPDATE`, h.UID); err != nil {
			return err
		}
		return t.one(ErrLeaseLost, `UPDATE mesh_host SET lease_until_ms = `+dbNow+` + $2
			WHERE host_uid = $1 AND lease_until_ms > `+dbNow, h.UID, h.db.lease.Milliseconds())
	})
	if err == nil {
		h.mu.Lock()
		h.good = sent
		h.mu.Unlock()
	}
	return err
}

// RenewEvery is how often to call Renew: every 5 s.
func (h *Host) RenewEvery() time.Duration { return h.db.lease / 3 }

// Live is whether the host may go on simulating: it renewed its lease in the
// last 10 s by its own clock. It spares players from playing on for nothing;
// the protection is in the writes.
func (h *Host) Live() bool {
	h.mu.Lock()
	defer h.mu.Unlock()
	return time.Since(h.good) < h.db.lease/3*2
}

// Renewed is when the last renewal of the lease that worked was sent.
func (h *Host) Renewed() time.Time {
	h.mu.Lock()
	defer h.mu.Unlock()
	return h.good
}

// TakePlace makes this host the one that simulates p, if nobody does or the
// one that did is dead. ErrHeld while it is alive. Taking a place again that
// this host has is harmless, and right after an error: the answer may have
// been lost. It ends the saves that are under way.
func (h *Host) TakePlace(ctx context.Context, p Place) error {
	var epoch int64
	err := h.db.tx(ctx, "taking a place", func(t *tx) error {
		if _, err := t.exec(`INSERT INTO mesh_place (place, instance, epoch) VALUES ($1, $2, 0) ON CONFLICT DO NOTHING`, p.ID, p.Instance); err != nil {
			return err
		}
		var old sql.NullString
		if err := t.row(`SELECT host_uid FROM mesh_place WHERE place = $1 AND instance = $2`, p.ID, p.Instance).Scan(&old); err != nil {
			return err
		}
		if err := t.lockHosts(h.UID, old.String); err != nil {
			return err
		}
		// The holder may have changed before the locks.
		var now sql.NullString
		if err := t.row(`SELECT host_uid, epoch FROM mesh_place WHERE place = $1 AND instance = $2 FOR UPDATE`, p.ID, p.Instance).Scan(&now, &epoch); err != nil {
			return err
		}
		if now != old {
			return ErrHeld
		}
		if old.String != h.UID {
			if err := t.dead(old.String); err != nil {
				return err
			}
		}
		epoch++
		if _, err := t.exec(`UPDATE mesh_place SET host_uid = $3, epoch = $4 WHERE place = $1 AND instance = $2`, p.ID, p.Instance, h.UID, epoch); err != nil {
			return err
		}
		return t.live(h.UID)
	})
	if err != nil {
		return err
	}
	h.mu.Lock()
	h.places[p] = epoch
	h.mu.Unlock()
	return nil
}

// Release gives up every place and the lease, on a clean shutdown and after
// the last save: the next host need not wait for the lease to run out.
func (h *Host) Release(ctx context.Context) error {
	return h.db.tx(ctx, "releasing", func(t *tx) error {
		if _, err := t.exec(`UPDATE mesh_host SET lease_until_ms = 0, state = 'draining' WHERE host_uid = $1`, h.UID); err != nil {
			return err
		}
		if _, err := t.exec(`UPDATE mesh_place SET host_uid = NULL WHERE host_uid = $1`, h.UID); err != nil {
			return err
		}
		// Neither side could commit these now.
		_, err := t.exec(`UPDATE mesh_transfer SET state = 'aborted' WHERE state = 'reserved' AND (src_host = $1 OR dst_host = $1)`, h.UID)
		return err
	})
}

// epochOf is the epoch this host took p at; false if it never did.
func (h *Host) epochOf(p Place) (int64, bool) {
	h.mu.Lock()
	defer h.mu.Unlock()
	e, ok := h.places[p]
	return e, ok
}

// Buildings returns what stands in p, without banks and holds: those belong
// to characters.
func (h *Host) Buildings(ctx context.Context, p Place) ([]store.Structure, error) {
	var out []store.Structure
	err := h.db.tx(ctx, "reading buildings", func(t *tx) (err error) {
		if err = t.fence(h, p); err != nil {
			return err
		}
		if out, err = store.ReadStructures(t.ctx, t.Tx, `planet = $1 AND instance = $2 AND id NOT LIKE 'bank:%' AND id NOT LIKE 'cargo:%'`, p.ID, p.Instance); err != nil {
			return err
		}
		return t.live(h.UID)
	})
	return out, err
}

// Vehicles returns every vehicle of p, in the world or not.
func (h *Host) Vehicles(ctx context.Context, p Place) ([]store.Vehicle, error) {
	var out []store.Vehicle
	err := h.db.tx(ctx, "reading vehicles", func(t *tx) (err error) {
		if err = t.fence(h, p); err != nil {
			return err
		}
		if out, err = store.ReadVehicles(t.ctx, t.Tx, `planet = $1 AND instance = $2`, p.ID, p.Instance); err != nil {
			return err
		}
		return t.live(h.UID)
	})
	return out, err
}

// Stow moves the towed vehicles of from, which has no port of its own, to one of
// another place, and returns how many. That place's host finds them there.
func (h *Host) Stow(ctx context.Context, from Place, to Place, port string) (n int64, err error) {
	err = h.db.tx(ctx, "stowing vehicles", func(t *tx) (err error) {
		if err = t.fence(h, from); err != nil {
			return err
		}
		if n, err = t.exec(`UPDATE vehicle SET planet = $3, instance = $4, port = $5, rev = rev + 1
			WHERE planet = $1 AND instance = $2 AND state = 'towed' AND arrival_id IS NULL`, from.ID, from.Instance, to.ID, to.Instance, port); err != nil {
			return err
		}
		return t.live(h.UID)
	})
	return n, err
}

// VehicleIDs returns the ids of p's vehicles, and for each whether it is still
// to be brought in with its crew: a crossing that no save of its host has
// confirmed, and of which somebody is left.
func (h *Host) VehicleIDs(ctx context.Context, p Place) (map[string]bool, error) {
	out := map[string]bool{}
	rows, err := h.db.sql.QueryContext(ctx, `SELECT id, EXISTS (SELECT 1 FROM player p WHERE p.arrival_id = v.arrival_id) FROM vehicle v WHERE planet = $1 AND instance = $2`, p.ID, p.Instance)
	if err != nil {
		return nil, fmt.Errorf("mesh: listing vehicles: %w", err)
	}
	defer rows.Close()
	for rows.Next() {
		var id string
		var arriving bool
		if err := rows.Scan(&id, &arriving); err != nil {
			return nil, fmt.Errorf("mesh: listing vehicles: %w", err)
		}
		out[id] = arriving
	}
	return out, rows.Err()
}

// LiveHosts counts the hosts whose lease runs. A server without the mesh must
// not start beside one: its saves prove no ownership.
func LiveHosts(ctx context.Context, db *sql.DB) (n int, err error) {
	err = db.QueryRowContext(ctx, `SELECT count(*) FROM mesh_host WHERE lease_until_ms > `+dbNow).Scan(&n)
	return n, err
}

// Online counts the characters that live hosts have, in every place.
func Online(ctx context.Context, db *sql.DB) (n int, err error) {
	err = db.QueryRowContext(ctx, `SELECT count(*) FROM player JOIN mesh_host ON host_uid = owner_host WHERE lease_until_ms > `+dbNow).Scan(&n)
	return n, err
}

func newID() string {
	var b [16]byte
	rand.Read(b[:]) // never fails (crypto/rand)
	return hex.EncodeToString(b[:])
}

// ---- transactions ---------------------------------------------------------

type tx struct {
	*sql.Tx
	ctx context.Context
}

// tx runs f in one transaction. A refusal comes back as it is, any other
// error with what was being done.
func (d *DB) tx(ctx context.Context, doing string, f func(*tx) error) error {
	defer func(began time.Time) { dbSeconds.WithLabelValues(doing).Observe(time.Since(began).Seconds()) }(time.Now())
	raw, err := d.sql.BeginTx(ctx, nil)
	if err != nil {
		return fmt.Errorf("mesh: %s: %w", doing, err)
	}
	defer raw.Rollback() //nolint:errcheck // no-op once committed
	if err := f(&tx{raw, ctx}); err != nil {
		return fmt.Errorf("mesh: %s: %w", doing, err)
	}
	if err := raw.Commit(); err != nil {
		return fmt.Errorf("mesh: %s: committing: %w", doing, err)
	}
	return nil
}

func (t *tx) exec(q string, args ...any) (int64, error) {
	res, err := t.ExecContext(t.ctx, q, args...)
	if err != nil {
		return 0, err
	}
	return res.RowsAffected()
}

func (t *tx) row(q string, args ...any) *sql.Row { return t.QueryRowContext(t.ctx, q, args...) }

// one runs q, which must find or change exactly one row; otherwise refusal.
func (t *tx) one(refusal error, q string, args ...any) error {
	n, err := t.exec(q, args...)
	if err == nil && n != 1 {
		return refusal
	}
	return err
}

// lockHosts locks host rows in uid order, the order everyone uses: self
// against a takeover, each other (dead, it is hoped) against its own writes.
func (t *tx) lockHosts(self string, others ...string) error {
	uids := slices.DeleteFunc(append(others, self), func(u string) bool { return u == "" })
	slices.Sort(uids)
	for _, uid := range slices.Compact(uids) {
		mode := `FOR UPDATE`
		if uid == self {
			mode = `FOR SHARE`
		}
		n, err := t.exec(`SELECT 1 FROM mesh_host WHERE host_uid = $1 `+mode, uid)
		if err != nil {
			return err
		}
		if n == 0 && uid == self {
			return ErrLeaseLost
		}
	}
	return nil
}

// live refuses unless uid's lease runs. Last in a transaction, or at least
// after every lock it waits for.
func (t *tx) live(uid string) error {
	return t.one(ErrLeaseLost, `SELECT 1 FROM mesh_host WHERE host_uid = $1 AND lease_until_ms > `+dbNow, uid)
}

// dead refuses with ErrHeld while uid's lease runs. Its row is locked.
func (t *tx) dead(uid string) error {
	err := t.live(uid)
	switch {
	case err == nil:
		return ErrHeld
	case errors.Is(err, ErrLeaseLost):
		return nil
	}
	return err
}

// lockPlace holds p for h at the epoch h took it.
func (t *tx) lockPlace(uid string, p Place, epoch int64) error {
	return t.one(ErrPlaceLost, `SELECT 1 FROM mesh_place WHERE place = $1 AND instance = $2 AND host_uid = $3 AND epoch = $4 FOR SHARE`,
		p.ID, p.Instance, uid, epoch)
}

// fence is the start of every write by h in p; t.live(h.UID) is its end.
func (t *tx) fence(h *Host, p Place) error {
	epoch, ok := h.epochOf(p)
	if !ok {
		return ErrPlaceLost
	}
	if err := t.lockHosts(h.UID); err != nil {
		return err
	}
	return t.lockPlace(h.UID, p, epoch)
}
