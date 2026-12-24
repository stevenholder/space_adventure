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
	Offset *[3]float64       `json:"offset,omitempty"` // new position = old + offset
	IDs    map[uint32]uint32 `json:"ids,omitempty"`    // entity ids, old to new
	Reason string            `json:"reason,omitempty"`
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
