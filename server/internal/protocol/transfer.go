package protocol

import (
	"encoding/binary"
	"encoding/json"
	"errors"
)

// The phases of a crossing (docs/SERVER-MESH.md "Wire").
const (
	PhaseApproach = "approach"
	PhaseCancel   = "cancel"
	PhaseHold     = "hold"
	PhaseArrive   = "arrive"
	PhaseRefused  = "refused"
)

// Transfer tells a client where its crossing stands; each field only where the
// phase has it.
type Transfer struct {
	ID     string            `json:"id"`
	Phase  string            `json:"phase"`
	Place  string            `json:"place,omitempty"`
	Offset *[3]float64       `json:"offset,omitempty"` // new position = turn·old + offset
	Turn   *[4]float64       `json:"turn,omitempty"`   // x, y, z, w; absent: not turned
	Spin   *[3]float64       `json:"spin,omitempty"`   // rad/s: new velocity = turn·old + spin × (position − the planet's middle)
	IDs    map[uint32]uint32 `json:"ids,omitempty"`    // entity ids, old to new
	Reason string            `json:"reason,omitempty"`
}

// What a player can wait for (docs/PLAYER-LIMITS.md "Wire").
const (
	QueueGame    = "game"
	QueuePlace   = "place"
	QueueArrival = "arrival"
)

// Queue tells a client where it stands in a line. Position 1 is next, 0 is that
// the waiting is over.
type Queue struct {
	For      string `json:"for"`
	Place    string `json:"place,omitempty"`
	Position int    `json:"position"`
	Of       int    `json:"of"`
	Seconds  int    `json:"seconds,omitempty"` // expected wait; 0: nobody can say
}

// EncodeQueue is a queue frame.
func EncodeQueue(q Queue) []byte { return jsonFrame(MsgQueue, q) }

// DecodeQueue reads a queue frame's payload.
func DecodeQueue(p []byte) (q Queue, err error) {
	return q, json.Unmarshal(p, &q)
}

func jsonFrame(typ uint16, v any) []byte {
	b, _ := json.Marshal(v) // plain structs only
	return append(putU16(nil, typ), b...)
}

// EncodeTransfer is a transfer frame.
func EncodeTransfer(t Transfer) []byte { return jsonFrame(MsgTransfer, t) }

// DecodeTransfer reads a transfer frame's payload.
func DecodeTransfer(p []byte) (t Transfer, err error) {
	return t, json.Unmarshal(p, &t)
}

// EncodeTransferReady says that the client has put up the place of transfer id.
func EncodeTransferReady(id string) []byte {
	return jsonFrame(MsgTransferReady, map[string]string{"id": id})
}

// DecodeTransferReady reads a transfer_ready frame's payload.
func DecodeTransferReady(p []byte) (id string, err error) {
	var v struct {
		ID string `json:"id"`
	}
	if err = json.Unmarshal(p, &v); err == nil && v.ID == "" {
		err = errors.New("protocol: transfer_ready without an id")
	}
	return v.ID, err
}

// EncodePlaceData wraps a whole terrain, colliders or props frame as part of
// the place ahead.
func EncodePlaceData(frame []byte) []byte {
	return append(putU16(nil, MsgPlaceData), frame...)
}

// TypeOf is a frame's message type, 0 for none.
func TypeOf(frame []byte) uint16 {
	if len(frame) < 2 {
		return 0
	}
	return binary.LittleEndian.Uint16(frame)
}
