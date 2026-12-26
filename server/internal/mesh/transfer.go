package mesh

import (
	"context"
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"slices"
	"strings"
	"time"

	"space-adventure/server/internal/store"
)

// SnapshotVersion is the one snapshot layout this build writes and reads.
const SnapshotVersion = 2

// ErrSnapshot: a snapshot of a layout this build does not know.
var ErrSnapshot = errors.New("mesh: unknown snapshot version")

// ErrIncompatible: the two hosts run different contracts or game data.
var ErrIncompatible = errors.New("mesh: the hosts are not compatible")

// ErrNotReady: the destination takes nobody now.
var ErrNotReady = errors.New("mesh: the destination is not ready")

// Transfer is one crossing of everyone aboard one ship.
type Transfer struct {
	ID      string
	From    Place
	To      Place
	ToHost  string
	ToAddr  string // where that host listens
	Members []Member
	Vehicle string // the one they sit in; "" for a loaner, which has no row

	fromHost           string
	fromEpoch, toEpoch int64
}

// Member is one traveller and the epoch the source owns it at.
type Member struct {
	CharacterID string `json:"character_id"`
	Epoch       int64  `json:"epoch"`
}

// Snapshot is what the source froze. JSON holds what no player row can: the
// ship, seats, health, cooldowns, velocities, input number, positions already
// in the destination's coordinates.
type Snapshot struct {
	Version int
	Tick    int64
	JSON    string
	// Vehicle is the one they sit in, as JSON has it, for Commit to move with
	// them; nil when it has no row (a loaner).
	Vehicle *store.Vehicle
}

// Reserve opens a crossing for travellers of from, all owned by h, in vehicle
// ("" for a loaner), to the host that holds to now. The caller then asks that host for room, by the
// transfer's ID, and aborts if there is none.
// ErrPlaceLost: nobody live holds to. ErrNotReady: its host is starting or
// draining.
func (h *Host) Reserve(ctx context.Context, from, to Place, vehicle string, travellers []*Character) (*Transfer, error) {
	tr := &Transfer{ID: newID(), From: from, To: to, Vehicle: vehicle, fromHost: h.UID}
	for _, c := range travellers {
		if c.Place != from {
			return nil, ErrPlaceLost
		}
		tr.Members = append(tr.Members, Member{c.ID, c.Epoch})
	}
	slices.SortFunc(tr.Members, func(a, b Member) int { return strings.Compare(a.CharacterID, b.CharacterID) })
	members, err := json.Marshal(tr.Members)
	if err != nil {
		return nil, err
	}
	err = h.db.tx(ctx, "reserving", func(t *tx) error {
		if err := t.fence(h, from); err != nil {
			return err
		}
		tr.fromEpoch, _ = h.epochOf(from)
		// Read, not locked: the commit locks and checks both sides.
		var contract int
		var hash, state string
		err := t.row(`SELECT p.host_uid, h.addr, p.epoch, h.contract, h.data_hash, h.state FROM mesh_place p JOIN mesh_host h USING (host_uid)
			WHERE p.place = $1 AND p.instance = $2 AND h.lease_until_ms > `+dbNow, to.ID, to.Instance).Scan(&tr.ToHost, &tr.ToAddr, &tr.toEpoch, &contract, &hash, &state)
		if errors.Is(err, sql.ErrNoRows) {
			return ErrPlaceLost
		}
		if err != nil {
			return err
		}
		if contract != Contract || hash != h.Info.DataHash {
			return ErrIncompatible
		}
		if state != "ready" {
			return ErrNotReady
		}
		if _, err := t.exec(`INSERT INTO mesh_transfer (id, state, src_host, src_place, src_instance, src_epoch,
				dst_host, dst_place, dst_instance, dst_epoch, members, expires_ms, vehicle_id)
			VALUES ($1, 'reserved', $2, $3, $4, $5, $6, $7, $8, $9, $10, `+dbNow+` + $11, NULLIF($12, ''))`,
			tr.ID, h.UID, from.ID, from.Instance, tr.fromEpoch, tr.ToHost, to.ID, to.Instance, tr.toEpoch, string(members), reserveFor.Milliseconds(), vehicle); err != nil {
			return err
		}
		return t.live(h.UID)
	})
	if err != nil {
		return nil, err
	}
	return tr, nil
}

// Extend keeps a reservation while the ship keeps coming.
func (h *Host) Extend(ctx context.Context, id string) error {
	return h.db.tx(ctx, "extending", func(t *tx) error {
		if err := t.lockHosts(h.UID); err != nil {
			return err
		}
		if err := t.one(ErrTransfer, `SELECT 1 FROM mesh_transfer WHERE id = $1 AND src_host = $2 FOR UPDATE`, id, h.UID); err != nil {
			return err
		}
		if err := t.one(ErrTransfer, `UPDATE mesh_transfer SET expires_ms = `+dbNow+` + $2
			WHERE id = $1 AND state = 'reserved' AND expires_ms > `+dbNow, id, reserveFor.Milliseconds()); err != nil {
			return err
		}
		return t.live(h.UID)
	})
}

// Abort ends a crossing that has not committed. Only after a nil error may
// the source move the travellers again. committed: it lost to the commit, and
// they are the destination's.
func (h *Host) Abort(ctx context.Context, id string) (committed bool, err error) {
	err = h.db.tx(ctx, "aborting", func(t *tx) error {
		if err := t.lockHosts(h.UID); err != nil {
			return err
		}
		var state string
		err := t.row(`SELECT state FROM mesh_transfer WHERE id = $1 AND src_host = $2 FOR UPDATE`, id, h.UID).Scan(&state)
		if errors.Is(err, sql.ErrNoRows) {
			return ErrTransfer
		}
		if err != nil {
			return err
		}
		committed = state == "committed"
		if state == "reserved" {
			if _, err := t.exec(`UPDATE mesh_transfer SET state = 'aborted' WHERE id = $1`, id); err != nil {
				return err
			}
		}
		return t.live(h.UID)
	})
	return committed, err
}

// Arrival is one traveller's part of a commit: the row and storage as the
// source froze them. Row.Pos is in the destination's coordinates.
type Arrival struct {
	CharacterID string
	Row         *store.Player // Token empty: a snapshot never carries it
	Storage     []store.Structure
}

// StorageKey is how a snapshot names a bank row, without the token that is part
// of the row's id: "bank".
func StorageKey(token, id string) (string, bool) {
	return "bank", id == "bank:"+token
}

// Commit moves everyone in transfer id to h, the destination, in one
// transaction: from it on they are h's, and before it the source's. Asked
// again after it committed, it answers the same characters.
//
// arrivals' Storage rows have StorageKey ids and no owner.
func (h *Host) Commit(ctx context.Context, id string, snap Snapshot, arrivals []Arrival) ([]*Character, error) {
	if snap.Version != SnapshotVersion {
		return nil, ErrSnapshot
	}
	arrivals = slices.Clone(arrivals)
	slices.SortFunc(arrivals, func(a, b Arrival) int { return strings.Compare(a.CharacterID, b.CharacterID) })
	var out []*Character
	err := h.db.tx(ctx, "committing a transfer", func(t *tx) error {
		tr, _, err := t.transfer(id, "")
		if err != nil {
			return err
		}
		if tr.ToHost != h.UID {
			return ErrTransfer
		}
		// Every lock first, in everyone's order.
		if err := t.shareHosts(tr.fromHost, tr.ToHost); err != nil {
			return err
		}
		type side struct {
			host  string
			place Place
			epoch int64
		}
		sides := []side{{tr.fromHost, tr.From, tr.fromEpoch}, {tr.ToHost, tr.To, tr.toEpoch}}
		slices.SortFunc(sides, func(a, b side) int { return a.place.compare(b.place) })
		var refused error
		for _, s := range sides {
			if err := t.lockPlace(s.host, s.place, s.epoch); errors.Is(err, ErrPlaceLost) {
				refused = err
			} else if err != nil {
				return err
			}
		}
		_, state, err := t.transfer(id, `FOR UPDATE`)
		if err != nil {
			return err
		}
		if state == "committed" {
			out, err = t.committed(h, tr)
			return err
		}
		if refused != nil {
			return refused
		}
		if len(arrivals) != len(tr.Members) {
			return ErrTransfer
		}
		if snap.Vehicle == nil && tr.Vehicle != "" || snap.Vehicle != nil && snap.Vehicle.ID != tr.Vehicle {
			return ErrTransfer // not what was reserved
		}
		tokens := make([]string, len(arrivals))
		for i, m := range tr.Members {
			if arrivals[i].CharacterID != m.CharacterID {
				return ErrTransfer
			}
			err := t.row(`SELECT token FROM player WHERE character_id = $1 AND owner_host = $2 AND owner_epoch = $3
				AND planet = $4 AND instance = $5 FOR UPDATE`, m.CharacterID, tr.fromHost, m.Epoch, tr.From.ID, tr.From.Instance).Scan(&tokens[i])
			if errors.Is(err, sql.ErrNoRows) {
				return ErrNotOwner
			}
			if err != nil {
				return err
			}
		}
		for i := range arrivals {
			c, err := t.arrive(h, tr, tokens[i], &arrivals[i])
			if err != nil {
				return err
			}
			out = append(out, c)
		}
		if snap.Vehicle != nil {
			if err := t.moveVehicle(tr, snap.Vehicle); err != nil {
				return err
			}
		}
		// Every lock is held: now the clock.
		if err := t.one(ErrTransfer, `UPDATE mesh_transfer SET state = 'committed', committed_ms = `+dbNow+`,
				snapshot = $2, snapshot_version = $3, src_tick = $4
			WHERE id = $1 AND state = 'reserved' AND expires_ms > `+dbNow, id, snap.JSON, snap.Version, snap.Tick); err != nil {
			return err
		}
		if err := t.live(tr.fromHost); err != nil {
			return err
		}
		return t.live(h.UID)
	})
	if err != nil {
		return nil, err
	}
	h.remember(out...)
	return out, nil
}

// moveVehicle takes the row of what they sit in along, if it is still in the
// source's world and nobody wrote it since the source froze it.
func (t *tx) moveVehicle(tr *Transfer, v *store.Vehicle) error {
	stacks, err := store.EncodeStacks(v.Stacks)
	if err != nil {
		return err
	}
	return t.one(ErrNotOwner, `UPDATE vehicle SET planet = $5, instance = $6, stacks = $7, rev = $4, used_ms = $8, arrival_id = $9,
			x = $10, y = $11, z = $12, qx = $13, qy = $14, qz = $15, qw = $16
		WHERE id = $1 AND planet = $2 AND instance = $3 AND state = 'world' AND rev < $4 RETURNING 1`,
		v.ID, tr.From.ID, tr.From.Instance, v.Rev, tr.To.ID, tr.To.Instance, string(stacks), v.UsedMs, tr.ID,
		v.Pos[0], v.Pos[1], v.Pos[2], v.Quat[0], v.Quat[1], v.Quat[2], v.Quat[3])
}

// arrive writes one traveller's row as h's.
func (t *tx) arrive(h *Host, tr *Transfer, token string, a *Arrival) (*Character, error) {
	doc, err := store.EncodePlayer(a.Row)
	if err != nil {
		return nil, err
	}
	c := &Character{ID: a.CharacterID, Place: tr.To, token: token}
	if err := t.row(`UPDATE player SET credits = $2, inventory = $3, equipped = $4, missions = $5, skills = $6,
			pos_x = $7, pos_y = $8, pos_z = $9, updated_ms = $10, played_ms = $10, planet = $11, instance = $12,
			owner_host = $13, owner_epoch = owner_epoch + 1, save_rev = save_rev + 1, arrival_id = $14, bench_order = $15,
			faction = $16, faction_left = $17, standing = $18
		WHERE token = $1 RETURNING owner_epoch, save_rev`,
		token, a.Row.Credits, doc.Inventory, doc.Equipped, doc.Missions, doc.Skills,
		a.Row.Pos[0], a.Row.Pos[1], a.Row.Pos[2], time.Now().UnixMilli(), tr.To.ID, tr.To.Instance,
		h.UID, tr.ID, doc.BenchOrder, a.Row.Allegiance.Faction, a.Row.Allegiance.Left, doc.Standing).Scan(&c.Epoch, &c.Rev); err != nil {
		return nil, err
	}
	storage := slices.Clone(a.Storage)
	slices.SortFunc(storage, func(a, b store.Structure) int { return strings.Compare(a.ID, b.ID) })
	for _, st := range storage {
		if st.ID != "bank" {
			return nil, ErrSnapshot
		}
		st.ID = "bank:" + token
		st.Owner = token
		if err := t.putOwn(token, tr.To, &st); err != nil {
			return nil, err
		}
	}
	return c, nil
}

// committed is the answer to a repeated Commit: the travellers that are still
// h's from this very transfer.
func (t *tx) committed(h *Host, tr *Transfer) (out []*Character, err error) {
	for _, m := range tr.Members {
		c := &Character{ID: m.CharacterID, Place: tr.To}
		err := t.row(`SELECT token, owner_epoch, save_rev FROM player WHERE character_id = $1 AND owner_host = $2 AND owner_epoch = $3`,
			m.CharacterID, h.UID, m.Epoch+1).Scan(&c.token, &c.Epoch, &c.Rev)
		if errors.Is(err, sql.ErrNoRows) {
			continue
		}
		if err != nil {
			return nil, err
		}
		out = append(out, c)
	}
	return out, nil
}

// transfer reads a transfer, with lock as the row lock ("" for none).
func (t *tx) transfer(id, lock string) (*Transfer, string, error) {
	tr := &Transfer{ID: id}
	var state, members string
	err := t.row(`SELECT state, src_host, src_place, src_instance, src_epoch, dst_host, dst_place, dst_instance, dst_epoch, members, COALESCE(vehicle_id, '')
		FROM mesh_transfer WHERE id = $1 `+lock, id).Scan(&state, &tr.fromHost, &tr.From.ID, &tr.From.Instance, &tr.fromEpoch,
		&tr.ToHost, &tr.To.ID, &tr.To.Instance, &tr.toEpoch, &members, &tr.Vehicle)
	if errors.Is(err, sql.ErrNoRows) {
		return nil, "", ErrTransfer
	}
	if err != nil {
		return nil, "", err
	}
	return tr, state, json.Unmarshal([]byte(members), &tr.Members)
}

// shareHosts keeps both hosts from being taken over during a commit.
func (t *tx) shareHosts(uids ...string) error {
	slices.Sort(uids)
	for _, uid := range slices.Compact(uids) {
		if err := t.one(ErrLeaseLost, `SELECT 1 FROM mesh_host WHERE host_uid = $1 FOR SHARE`, uid); err != nil {
			return err
		}
	}
	return nil
}

// Recovered is one crossing that committed to a host that died before its
// first save.
type Recovered struct {
	TransferID string
	Snapshot   Snapshot
	Characters []*Taken // those still in the game
}

// Recover takes over every such crossing into p, which h holds. The caller
// rebuilds ship, seats and state from the snapshot and makes the first save
// with Arrived set, all of a crossing in one Save.
func (h *Host) Recover(ctx context.Context, p Place) ([]Recovered, error) {
	rows, err := h.db.sql.QueryContext(ctx, `SELECT DISTINCT arrival_id FROM player
		WHERE arrival_id IS NOT NULL AND planet = $1 AND instance = $2 AND owner_host <> $3 ORDER BY arrival_id`, p.ID, p.Instance, h.UID)
	if err != nil {
		return nil, err
	}
	var ids []string
	for rows.Next() {
		var id string
		if err := rows.Scan(&id); err != nil {
			rows.Close()
			return nil, err
		}
		ids = append(ids, id)
	}
	if err := rows.Err(); err != nil {
		return nil, err
	}
	var out []Recovered
	for _, id := range ids {
		r, err := h.recoverOne(ctx, p, id)
		if errors.Is(err, ErrHeld) {
			continue // its owner lives, and will save
		}
		if err != nil {
			return out, err
		}
		if len(r.Characters) > 0 {
			for _, c := range r.Characters {
				h.remember(c.Character)
			}
			out = append(out, *r)
		}
	}
	return out, nil
}

// RecoverLate takes over the crossing that token's character is in the middle
// of, after Recover ran: the database went back to before the first save
// (SERVER-MESH F31), and its owner is dead by now, or is h, which has dropped
// those characters. ErrHeld: someone still has one of them. ErrTransfer: the
// character is in no such crossing, or not any more.
func (h *Host) RecoverLate(ctx context.Context, p Place, token string) (*Recovered, error) {
	var id string
	err := h.db.sql.QueryRowContext(ctx, `SELECT arrival_id FROM player
		WHERE token = $1 AND arrival_id IS NOT NULL AND planet = $2 AND instance = $3`, token, p.ID, p.Instance).Scan(&id)
	if errors.Is(err, sql.ErrNoRows) {
		return nil, ErrTransfer
	}
	if err != nil {
		return nil, fmt.Errorf("mesh: looking for an arrival: %w", err)
	}
	r, err := h.recoverOne(ctx, p, id)
	if err != nil {
		return nil, err
	}
	for _, c := range r.Characters {
		h.remember(c.Character)
	}
	return r, nil
}

// hasAny is whether h has one of these characters, or is taking it.
func (h *Host) hasAny(tokens []string) bool {
	h.mu.Lock()
	defer h.mu.Unlock()
	return slices.ContainsFunc(tokens, func(t string) bool { return h.taken[t] != nil })
}

func (h *Host) recoverOne(ctx context.Context, p Place, id string) (*Recovered, error) {
	out := &Recovered{TransferID: id}
	err := h.db.tx(ctx, "recovering a transfer", func(t *tx) error {
		epoch, ok := h.epochOf(p)
		if !ok {
			return ErrPlaceLost
		}
		owners, err := t.strings(`SELECT DISTINCT owner_host FROM player WHERE arrival_id = $1 AND owner_host IS NOT NULL`, id)
		if err != nil {
			return err
		}
		if err := t.lockHosts(h.UID, owners...); err != nil {
			return err
		}
		if err := t.lockPlace(h.UID, p, epoch); err != nil {
			return err
		}
		if err := t.row(`SELECT snapshot, snapshot_version, src_tick FROM mesh_transfer WHERE id = $1 AND state = 'committed' FOR UPDATE`, id).
			Scan(&out.Snapshot.JSON, &out.Snapshot.Version, &out.Snapshot.Tick); err != nil {
			return err
		}
		if out.Snapshot.Version != SnapshotVersion {
			return ErrSnapshot
		}
		now, err := t.strings(`SELECT owner_host FROM player WHERE arrival_id = $1 ORDER BY character_id FOR UPDATE`, id)
		if err != nil {
			return err
		}
		for _, o := range now {
			if !slices.Contains(owners, o) {
				return ErrHeld // somebody was faster
			}
		}
		tokens, err := t.strings(`SELECT token FROM player WHERE arrival_id = $1 ORDER BY character_id`, id)
		if err != nil {
			return err
		}
		if h.hasAny(tokens) {
			return ErrHeld
		}
		for _, o := range owners {
			if o == h.UID {
				continue
			}
			if err := t.dead(o); err != nil {
				return err
			}
		}
		for _, token := range tokens {
			c, err := t.take(h, token, p)
			if err != nil {
				return err
			}
			out.Characters = append(out.Characters, c)
		}
		return t.live(h.UID)
	})
	return out, err
}

func (t *tx) strings(q string, args ...any) ([]string, error) {
	rows, err := t.QueryContext(t.ctx, q, args...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var out []string
	for rows.Next() {
		var s string
		if err := rows.Scan(&s); err != nil {
			return nil, err
		}
		out = append(out, s)
	}
	return out, rows.Err()
}

// Sweep deletes finished transfers that no character needs any more, and
// grants collected long ago.
func (d *DB) Sweep(ctx context.Context) error {
	if _, err := d.sql.ExecContext(ctx, `DELETE FROM mesh_inbox WHERE collected_ms < `+dbNow+` - $1`, keepDone.Milliseconds()); err != nil {
		return err
	}
	_, err := d.sql.ExecContext(ctx, `DELETE FROM mesh_transfer t WHERE expires_ms < `+dbNow+` - $1
		AND NOT EXISTS (SELECT 1 FROM player p WHERE p.arrival_id = t.id)
		AND NOT EXISTS (SELECT 1 FROM vehicle v WHERE v.arrival_id = t.id)`, keepDone.Milliseconds())
	return err
}
