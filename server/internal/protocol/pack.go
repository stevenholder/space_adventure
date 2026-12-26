package protocol

import (
	"encoding/binary"
	"encoding/json"
)

// PackName is the S→C message `pack`: which world file a place has
// (docs/FRONTIER.md "The world file"). JSON to the end of the frame.
type PackName struct {
	Place  string `json:"place"`
	SHA256 string `json:"sha256"`
	Bytes  int    `json:"bytes"`
}

// EncodePack writes the whole frame.
func EncodePack(p PackName) []byte {
	b, _ := json.Marshal(p) // two strings and a number
	return append(binary.LittleEndian.AppendUint16(nil, MsgPack), b...)
}
