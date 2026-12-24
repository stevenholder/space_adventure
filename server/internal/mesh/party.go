package mesh

import (
	"context"
	"errors"
	"fmt"
	"time"
)

// A party outlives connections and places: it is rows in mesh_party, and any
// host that has a member may change it. Hosts read it again every second.

// PartyMax is how many are in one.
const PartyMax = 4

// ErrPartyFull: there is no room for one more.
var ErrPartyFull = errors.New("mesh: the party is full")

// PartyMember is one of a party, wherever they are.
type PartyMember struct {
	PartyID     string
	CharacterID string
	Name        string
	Place       string
	Online      bool // a live host has them
}

// partyTx changes parties one at a time across the mesh: they are few, and a
// change looks at several rows that nobody else would lock.
func (h *Host) partyTx(ctx context.Context, doing string, f func(*tx) error) error {
	return h.db.tx(ctx, doing, func(t *tx) error {
		if _, err := t.exec(`SELECT pg_advisory_xact_lock(hashtext('mesh_party'))`); err != nil {
			return err
		}
		if err := f(t); err != nil {
			return err
		}
		// Whoever is alone is in no party.
		if _, err := t.exec(`DELETE FROM mesh_party WHERE party_id IN (SELECT party_id FROM mesh_party GROUP BY party_id HAVING count(*) < 2)`); err != nil {
			return err
		}
		return t.live(h.UID)
	})
}

// JoinParty puts who into the party of with, which begins if there is none.
// who leaves the one they were in.
func (h *Host) JoinParty(ctx context.Context, with, who string) error {
	return h.partyTx(ctx, "joining a party", func(t *tx) error {
		if _, err := t.exec(`INSERT INTO mesh_party (party_id, character_id, joined_ms)
			SELECT $1, character_id, `+dbNow+` FROM player WHERE character_id = $2 ON CONFLICT (character_id) DO NOTHING`, newID(), with); err != nil {
			return err
		}
		var id string
		var n int
		if err := t.row(`SELECT party_id, (SELECT count(*) FROM mesh_party o WHERE o.party_id = p.party_id AND o.character_id <> $2)
			FROM mesh_party p WHERE character_id = $1`, with, who).Scan(&id, &n); err != nil {
			return ErrNoCharacter // deleted this moment
		}
		if n >= PartyMax {
			return ErrPartyFull
		}
		_, err := t.exec(`INSERT INTO mesh_party (party_id, character_id, joined_ms)
			SELECT $1, character_id, `+dbNow+` + 1 FROM player WHERE character_id = $2
			ON CONFLICT (character_id) DO UPDATE SET party_id = excluded.party_id, joined_ms = excluded.joined_ms
			WHERE mesh_party.party_id <> excluded.party_id`, id, who)
		return err
	})
}

// LeaveParty takes who out of their party, if they are in one.
func (h *Host) LeaveParty(ctx context.Context, who string) error {
	return h.partyTx(ctx, "leaving a party", func(t *tx) error {
		_, err := t.exec(`DELETE FROM mesh_party WHERE character_id = $1`, who)
		return err
	})
}

// SweepParties drops members nobody has played for longer than keep. Their
// last save says since when.
func (h *Host) SweepParties(ctx context.Context, keep time.Duration) error {
	return h.partyTx(ctx, "sweeping parties", func(t *tx) error {
		_, err := t.exec(`DELETE FROM mesh_party p USING player c
			WHERE c.character_id = p.character_id AND c.updated_ms < `+dbNow+` - $1 AND p.joined_ms < `+dbNow+` - $1
			AND NOT EXISTS (SELECT 1 FROM mesh_host o WHERE o.host_uid = c.owner_host AND o.lease_until_ms > `+dbNow+`)`, keep.Milliseconds())
		return err
	})
}

// Parties is every member of the parties that any of chars is in, by party,
// first come first.
func (h *Host) Parties(ctx context.Context, chars []string) (map[string][]PartyMember, error) {
	rows, err := h.db.sql.QueryContext(ctx, `SELECT p.party_id, p.character_id, c.name, c.planet,
			EXISTS (SELECT 1 FROM mesh_host o WHERE o.host_uid = c.owner_host AND o.lease_until_ms > `+dbNow+`)
		FROM mesh_party p JOIN player c USING (character_id)
		WHERE p.party_id IN (SELECT party_id FROM mesh_party WHERE character_id = ANY($1))
		ORDER BY p.joined_ms, p.character_id`, chars)
	if err != nil {
		return nil, fmt.Errorf("mesh: reading parties: %w", err)
	}
	defer rows.Close()
	out := map[string][]PartyMember{}
	for rows.Next() {
		var m PartyMember
		if err := rows.Scan(&m.PartyID, &m.CharacterID, &m.Name, &m.Place, &m.Online); err != nil {
			return nil, fmt.Errorf("mesh: reading parties: %w", err)
		}
		out[m.PartyID] = append(out[m.PartyID], m)
	}
	return out, rows.Err()
}
