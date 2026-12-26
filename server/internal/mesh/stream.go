package mesh

import (
	"context"
	"crypto/hmac"
	"crypto/sha256"
	"database/sql"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"strings"
	"time"
)

// What a gateway and a host say to each other (SERVER-MESH "Connections").
const (
	StreamPath = "/mesh/stream" // one WebSocket per player
	IdlePath   = "/mesh/idle"   // POST: who is idle, and what to do about it
	GuestPath  = "/mesh/guest"  // POST: make a guest's row (SA_GUESTS)
	SignHeader = "X-SA-Mesh"    // the signed Stream, or the signature of a guest

	// POST a signed Call, from the host a ship leaves to the one it enters.
	ReservePath = "/mesh/reserve" // room for everyone aboard; repeated to keep it
	CancelPath  = "/mesh/cancel"  // they turned away
	PreparePath = "/mesh/prepare" // the frozen ship: check, commit, carry on

	// NeighboursPath takes the ships one host has near the border of another,
	// every tick while there are any.
	NeighboursPath = "/mesh/neighbours"

	// EndPath saves and disconnects the characters named, and answers when
	// that is done: the site of any host edits only who plays nowhere.
	EndPath = "/mesh/end"

	// CloseNotOwner ends a stream the host cannot serve: it does not have the
	// character. The gateway looks again; a client never sees this code.
	CloseNotOwner = 4409

	// CloseNoRoom ends a login the place has no room for, before the host has
	// taken the character (PLAYER-LIMITS "Logging in"). A client never sees it.
	CloseNoRoom = 4412

	// Room, in a Stream: how much of a place's room a login may use. Empty is
	// an ordinary login, which leaves the reserve alone.
	RoomRecent = "recent" // the reserve too
	RoomAlways = "always" // also past the cap

	// MinSecret is the shortest shared secret taken.
	MinSecret = 16

	signedFor = 30 * time.Second
)

// Stream is the header a gateway opens a player's stream with. It names the
// character, never the token.
type Stream struct {
	CharacterID string `json:"character_id"`
	Epoch       int64  `json:"epoch"`
	HostUID     string `json:"host_uid"`
	StreamID    string `json:"stream_id"`
	ClientIP    string `json:"client_ip"`
	Expires     int64  `json:"expires"` // Unix ms
	// Transfer is set on a stream opened ahead of an arrival: the host does
	// not have the character yet, and speaks first.
	Transfer string `json:"transfer,omitempty"`
	Room     string `json:"room,omitempty"`
}

// NewStream is a header for route r, good for the next half minute.
func NewStream(r Route, clientIP string) Stream {
	return Stream{CharacterID: r.CharacterID, Epoch: r.Epoch, HostUID: r.HostUID, StreamID: newID(), ClientIP: clientIP,
		Expires: time.Now().Add(signedFor).UnixMilli()}
}

// Guest is a request for a guest's row. Guests' tokens are made up by
// development tools; an account's token never travels like this.
type Guest struct {
	Token   string `json:"token"`
	Name    string `json:"name"`
	HostUID string `json:"host_uid"`
	Expires int64  `json:"expires"`
}

// NewGuest is a request to host for a guest's row.
func NewGuest(token, name, host string) Guest {
	return Guest{token, name, host, time.Now().Add(signedFor).UnixMilli()}
}

// Call is what one host asks of another about a crossing.
type Call struct {
	HostUID    string          `json:"host_uid"`
	Expires    int64           `json:"expires"`
	Transfer   string          `json:"transfer"`
	Characters []string        `json:"characters,omitempty"` // reserve, end
	Ship       string          `json:"ship,omitempty"`       // reserve: which it is, the same at every asking
	Ferry      bool            `json:"ferry,omitempty"`      // reserve: the shuttle, whose passengers cannot wait
	Version    int             `json:"version,omitempty"`    // prepare, and all below
	Tick       int64           `json:"tick,omitempty"`
	Snapshot   json.RawMessage `json:"snapshot,omitempty"`
}

// NewCall is a call to host about a transfer.
func NewCall(host, transfer string) Call {
	return Call{HostUID: host, Transfer: transfer, Expires: time.Now().Add(signedFor).UnixMilli()}
}

// Idle asks a host who is idle there. Those picked are warned, and sent away
// when that did not help.
type Idle struct {
	HostUID string   `json:"host_uid"`
	Expires int64    `json:"expires"`
	Pick    []string `json:"pick,omitempty"` // character IDs
}

// NewIdle is a question to host.
func NewIdle(host string, pick []string) Idle {
	return Idle{host, time.Now().Add(signedFor).UnixMilli(), pick}
}

// Idler is one in the answer.
type Idler struct {
	ID      string  `json:"id"`
	Seconds float64 `json:"seconds"`
}

func (i *Idle) forHost() (string, int64)   { return i.HostUID, i.Expires }
func (s *Stream) forHost() (string, int64) { return s.HostUID, s.Expires }
func (g *Guest) forHost() (string, int64)  { return g.HostUID, g.Expires }
func (c *Call) forHost() (string, int64)   { return c.HostUID, c.Expires }

// ErrUnsigned: the header or body is not from a gateway of this mesh, is too
// old, or is for another host.
var ErrUnsigned = errors.New("mesh: not signed for this host")

func mac(secret, body []byte) []byte {
	m := hmac.New(sha256.New, secret)
	m.Write(body)
	return m.Sum(nil)
}

// Sign renders v with its signature.
func Sign(secret []byte, v any) string {
	body, _ := json.Marshal(v) // plain structs only
	enc := base64.RawURLEncoding
	return enc.EncodeToString(body) + "." + enc.EncodeToString(mac(secret, body))
}

// Verify reads what Sign rendered into v, which has to be for host uid.
func Verify(secret []byte, signed, uid string, v interface{ forHost() (string, int64) }) error {
	enc := base64.RawURLEncoding
	b, m, ok := strings.Cut(signed, ".")
	body, err1 := enc.DecodeString(b)
	sum, err2 := enc.DecodeString(m)
	if !ok || err1 != nil || err2 != nil || len(secret) < MinSecret || !hmac.Equal(sum, mac(secret, body)) || json.Unmarshal(body, v) != nil {
		return ErrUnsigned
	}
	if host, expires := v.forHost(); host != uid || time.Now().UnixMilli() > expires {
		return ErrUnsigned
	}
	return nil
}

// Route is where a character's stream goes. HostUID is empty while no live
// host has the character or its place.
type Route struct {
	CharacterID string
	AccountID   string // "" for a guest; Locate only
	Epoch       int64
	HostUID     string
	Addr        string

	// Locate only, for the login line (docs/PLAYER-LIMITS.md).
	Place    string
	Playing  bool // it stands in the world now
	Recent   bool // it did in the last 5 minutes
	Training bool // it goes to the private training, not into its place
}

// recently is how long somebody who left goes before others.
const recently = 5 * time.Minute

// Locate finds the host for the character that key opens (store.TokenOf): its
// owner if that lives, else whoever holds its place. ErrNoCharacter: it opens
// none. Only a gateway
// asks; the answer may be old when it is used, and the host decides.
func (d *DB) Locate(ctx context.Context, key string) (r Route, err error) {
	err = d.sql.QueryRowContext(ctx, `SELECT c.character_id, COALESCE(c.account_id, ''), c.owner_epoch,
			COALESCE(o.host_uid, h.host_uid, ''), COALESCE(o.addr, h.addr, ''),
			c.planet, o.host_uid IS NOT NULL, c.played_ms > `+dbNow+` - $2,
			EXISTS (SELECT 1 FROM training s WHERE s.token = c.token AND s.revision >= 0)
		FROM player c
		LEFT JOIN mesh_host o ON o.host_uid = c.owner_host AND o.lease_until_ms > `+dbNow+`
		LEFT JOIN mesh_place p ON p.place = c.planet AND p.instance = c.instance
		LEFT JOIN mesh_host h ON h.host_uid = p.host_uid AND h.lease_until_ms > `+dbNow+`
		WHERE c.login_key = $1 OR c.token = $1 AND c.login_key IS NULL`, key, recently.Milliseconds()).
		Scan(&r.CharacterID, &r.AccountID, &r.Epoch, &r.HostUID, &r.Addr, &r.Place, &r.Playing, &r.Recent, &r.Training)
	if errors.Is(err, sql.ErrNoRows) {
		return r, ErrNoCharacter
	}
	if err != nil {
		return r, fmt.Errorf("mesh: locating a character: %w", err)
	}
	return r, nil
}

// Players is the place of every character that a live host has. Whoever is in
// private training is not among them.
func (d *DB) Players(ctx context.Context) (map[string]string, error) {
	rows, err := d.sql.QueryContext(ctx, `SELECT c.character_id, c.planet FROM player c JOIN mesh_host o ON o.host_uid = c.owner_host
		WHERE o.lease_until_ms > `+dbNow)
	if err != nil {
		return nil, fmt.Errorf("mesh: listing players: %w", err)
	}
	defer rows.Close()
	in := map[string]string{}
	for rows.Next() {
		var id, place string
		if err := rows.Scan(&id, &place); err != nil {
			return nil, fmt.Errorf("mesh: listing players: %w", err)
		}
		in[id] = place
	}
	return in, rows.Err()
}

// Hosts is the live host of every place, by the place.
func (d *DB) Hosts(ctx context.Context) (map[string]Route, error) {
	rows, err := d.sql.QueryContext(ctx, `SELECT p.place, h.host_uid, h.addr FROM mesh_place p JOIN mesh_host h USING (host_uid)
		WHERE h.lease_until_ms > `+dbNow)
	if err != nil {
		return nil, fmt.Errorf("mesh: listing hosts: %w", err)
	}
	defer rows.Close()
	at := map[string]Route{}
	for rows.Next() {
		var place string
		var r Route
		if err := rows.Scan(&place, &r.HostUID, &r.Addr); err != nil {
			return nil, fmt.Errorf("mesh: listing hosts: %w", err)
		}
		at[place] = r
	}
	return at, rows.Err()
}

// Owner is the live host that has the character of token; HostUID is empty when
// none does.
func (d *DB) Owner(ctx context.Context, token string) (r Route, err error) {
	err = d.sql.QueryRowContext(ctx, `SELECT c.character_id, c.owner_epoch, COALESCE(o.host_uid, ''), COALESCE(o.addr, '')
		FROM player c LEFT JOIN mesh_host o ON o.host_uid = c.owner_host AND o.lease_until_ms > `+dbNow+`
		WHERE c.token = $1`, token).Scan(&r.CharacterID, &r.Epoch, &r.HostUID, &r.Addr)
	if errors.Is(err, sql.ErrNoRows) {
		return r, ErrNoCharacter
	}
	if err != nil {
		return r, fmt.Errorf("mesh: looking for a character's host: %w", err)
	}
	return r, nil
}

// HostOf is the live host that holds p. ErrPlaceLost: there is none.
func (d *DB) HostOf(ctx context.Context, p Place) (r Route, err error) {
	err = d.sql.QueryRowContext(ctx, `SELECT h.host_uid, h.addr FROM mesh_place p JOIN mesh_host h USING (host_uid)
		WHERE p.place = $1 AND p.instance = $2 AND h.lease_until_ms > `+dbNow, p.ID, p.Instance).Scan(&r.HostUID, &r.Addr)
	if errors.Is(err, sql.ErrNoRows) {
		return r, ErrPlaceLost
	}
	if err != nil {
		return r, fmt.Errorf("mesh: locating a host: %w", err)
	}
	return r, nil
}

// Ping is whether the database answers.
func (d *DB) Ping(ctx context.Context) error { return d.sql.PingContext(ctx) }

// Token is the credential of a character, for its host alone. ErrNoCharacter:
// deleted.
func (h *Host) Token(ctx context.Context, characterID string) (token string, err error) {
	err = h.db.sql.QueryRowContext(ctx, `SELECT token FROM player WHERE character_id = $1`, characterID).Scan(&token)
	if errors.Is(err, sql.ErrNoRows) {
		return "", ErrNoCharacter
	}
	if err != nil {
		return "", fmt.Errorf("mesh: reading a character: %w", err)
	}
	return token, nil
}
