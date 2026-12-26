package protocol

import "encoding/binary"

// EncodeWar is the frame of `war` with that JSON in it (docs/FRONTIER-WAR.md).
func EncodeWar(json []byte) []byte {
	return append(binary.LittleEndian.AppendUint16(nil, MsgWar), json...)
}

// The commands of the supply war.
const (
	OpPledge       uint16 = 0x0030 // {"npc","join"}
	OpFreight      uint16 = 0x0031 // {"place","good","qty","vehicle"}
	OpDraw         uint16 = 0x0032 // {"place","vehicle"}
	OpRespawnAt    uint16 = 0x0033 // {"place"}
	OpFactionStore uint16 = 0x0034 // {"npc","item","qty"}
)
