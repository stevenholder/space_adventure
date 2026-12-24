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
	GuestPath  = "/mesh/guest"  // POST: make a guest's row (SA_GUESTS)
	SignHeader = "X-SA-Mesh"    // the signed Stream, or the signature of a guest

	// CloseNotOwner ends a stream the host cannot serve: it does not have the
	// character. The gateway looks again; a client never sees this code.
	CloseNotOwner = 4409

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
}

// NewStream is a header for route r, good for the next half minute.
func NewStream(r Route, clientIP string) Stream {
	return Stream{r.CharacterID, r.Epoch, r.HostUID, newID(), clientIP, time.Now().Add(signedFor).UnixMilli()}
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

// Verify reads what Sign rendered into v, a *Stream or *Guest for host uid.
func Verify(secret []byte, signed, uid string, v any) error {
	enc := base64.RawURLEncoding
	b, m, ok := strings.Cut(signed, ".")
	body, err1 := enc.DecodeString(b)
	sum, err2 := enc.DecodeString(m)
	if !ok || err1 != nil || err2 != nil || len(secret) < MinSecret || !hmac.Equal(sum, mac(secret, body)) || json.Unmarshal(body, v) != nil {
		return ErrUnsigned
	}
	var host string
	var expires int64
	switch v := v.(type) {
	case *Stream:
		host, expires = v.HostUID, v.Expires
	case *Guest:
		host, expires = v.HostUID, v.Expires
	}
	if host != uid || time.Now().UnixMilli() > expires {
		return ErrUnsigned
	}
	return nil
}

// Route is where a character's stream goes. HostUID is empty while no live
// host has the character or its place.
type Route struct {
	CharacterID string
	Epoch       int64
	HostUID     string
	Addr        string
}

// Locate finds the host for the character of token: its owner if that lives,
// else whoever holds its place. ErrNoCharacter: no such token. Only a gateway
// asks; the answer may be old when it is used, and the host decides.
func (d *DB) Locate(ctx context.Context, token string) (r Route, err error) {
	err = d.sql.QueryRowContext(ctx, `SELECT c.character_id, c.owner_epoch,
			COALESCE(o.host_uid, h.host_uid, ''), COALESCE(o.addr, h.addr, '')
		FROM player c
		LEFT JOIN mesh_host o ON o.host_uid = c.owner_host AND o.lease_until_ms > `+dbNow+`
		LEFT JOIN mesh_place p ON p.place = c.planet AND p.instance = c.instance
		LEFT JOIN mesh_host h ON h.host_uid = p.host_uid AND h.lease_until_ms > `+dbNow+`
		WHERE c.token = $1`, token).Scan(&r.CharacterID, &r.Epoch, &r.HostUID, &r.Addr)
	if errors.Is(err, sql.ErrNoRows) {
		return r, ErrNoCharacter
	}
	if err != nil {
		return r, fmt.Errorf("mesh: locating a character: %w", err)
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
