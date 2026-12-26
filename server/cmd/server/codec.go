// `server codec` — cross-language wire conformance support.
//
// The Go and TypeScript codecs are two implementations of docs/PROTOCOL.md,
// and each one's unit tests only prove it round-trips ITSELF. That is not the
// property that matters: what matters is that they agree with EACH OTHER.
// Phase 2's first cut compiled on both ends, passed both test suites, and
// still disagreed — the TS encoders returned bare payloads where the Go
// parsers expected a framed message, so the seq would have gone on the wire
// as the message type.
//
// This subcommand is the Go half of test/t12-codec-parity.mjs, the same way
// `server dump` is the Go half of the C5 trajectory diff: a file of hex in,
// a file of hex out, so the comparison is a diff rather than bespoke
// harness code.
//
//	server codec emit <out.hex>    write S→C frames (Go encodes; TS must decode)
//	server codec parse <in.hex>    read C→S frames (TS encoded; Go must parse)
package main

import (
	"encoding/hex"
	"errors"
	"fmt"
	"os"
	"strings"

	"space-adventure/server/internal/protocol"
)

func runCodec(args []string) error {
	if len(args) != 2 {
		return errors.New("usage: server codec emit|parse <file.hex>")
	}
	switch args[0] {
	case "emit":
		return codecEmit(args[1])
	case "parse":
		return codecParse(args[1])
	default:
		return fmt.Errorf("unknown codec mode %q (use emit|parse)", args[0])
	}
}

// codecEmit writes one `name hex` line per S→C message, with values chosen so
// a byte-order or offset slip cannot coincidentally still decode: asymmetric
// seq/opcode, a negative quat component, and a fractional half-extent.
func codecEmit(path string) error {
	var b strings.Builder
	put := func(name string, frame []byte) {
		fmt.Fprintf(&b, "%s %s\n", name, hex.EncodeToString(frame))
	}
	put("cmd_result", protocol.EncodeCmdResult(protocol.CmdResult{
		Seq: 4097, Opcode: protocol.OpShopBuy, Status: protocol.StatusRefused,
		Data: []byte(`{"reason":"insufficient_credits"}`),
	}))
	put("defs", protocol.EncodeDefs(protocol.Defs{
		Data: []byte(`{"items":[{"id":"weapon.pulse","price":250}]}`),
	}))
	put("colliders", protocol.EncodeColliders(protocol.Colliders{List: []protocol.Collider{
		{Kind: protocol.ColliderBox, Center: [3]float32{12, 1.25, 6}, Half: [3]float32{17, 1.25, 0.3}, Quat: [4]float32{0, 0, 0, 1}},
		{Kind: protocol.ColliderSphere, Center: [3]float32{8, 1, 4}, Half: [3]float32{1, 0, 0}, Quat: [4]float32{0.5, -0.5, 0.5, 0.5}},
	}}))
	// Two props, because one row cannot show that the NEXT row starts where
	// this one ended -- and a variable-length row is exactly where that goes
	// wrong. The asset ids are deliberately different lengths.
	put("props", protocol.EncodeProps(protocol.Props{List: []protocol.Prop{
		{Asset: "prop.barrel", Pos: [3]float32{12, 1.25, 6}, Quat: [4]float32{0, 0, 0, 1}, Scale: 1},
		{Asset: "prop.dish", Pos: [3]float32{-8, 0.5, 4}, Quat: [4]float32{0.5, -0.5, 0.5, 0.5}, Scale: 1.5},
	}}))
	// Phase 4: asymmetric values again — id and seat that cannot swap
	// silently, a result code that is not zero.
	put("seat_result", protocol.EncodeSeatResult(protocol.SeatResult{
		EntityID: 0x0A0B0C0D, Seat: 2, Result: protocol.SeatLocked,
	}))
	// Phase 28: a hitscan hit with the trailing flags byte (headshot), and
	// the 20-byte form every other hit source still sends (flags read as 0).
	hit := protocol.HitData(0x01020304, [3]float32{1.5, -2.25, 150.125}, 50, 0x0102, protocol.HitFlagHeadshot)
	put("hit", protocol.EncodeEvent(protocol.Event{EntityID: 0x0A0B0C0D, EventID: protocol.EventHit, Data: hit}))
	put("hit_legacy", protocol.EncodeEvent(protocol.Event{EntityID: 0x0A0B0C0E, EventID: protocol.EventHit, Data: hit[:20]}))
	// Phase 30: armored + stopped, zone 3 (arms) in bits 4-6.
	armored := protocol.HitData(0x01020304, [3]float32{1.5, -2.25, 150.125}, 7, 0x0102,
		protocol.HitFlagArmored|protocol.HitFlagStopped|3<<protocol.HitZoneShift)
	put("hit_armor", protocol.EncodeEvent(protocol.Event{EntityID: 0x0A0B0C0F, EventID: protocol.EventHit, Data: armored}))
	// The crossing (docs/SERVER-MESH.md "Wire"): a frame with every field, one
	// with few, and a whole frame inside place_data.
	put("transfer_arrive", protocol.EncodeTransfer(protocol.Transfer{ID: "t-1", Phase: protocol.PhaseArrive, Place: "space",
		Offset: &[3]float64{-1500.5, 0, 2.25}, IDs: map[uint32]uint32{7: 9, 1048580: 1048577}}))
	put("queue", protocol.EncodeQueue(protocol.Queue{For: protocol.QueuePlace, Place: "haven", Position: 3, Of: 12, Seconds: 260}))
	put("queue_game", protocol.EncodeQueue(protocol.Queue{For: protocol.QueueGame, Position: 1, Of: 2}))
	put("transfer_refused", protocol.EncodeTransfer(protocol.Transfer{ID: "t-2", Phase: protocol.PhaseRefused, Place: "space", Reason: "full"}))
	put("place_data", protocol.EncodePlaceData(protocol.EncodeProps(protocol.Props{List: []protocol.Prop{
		{Asset: "prop.dish", Pos: [3]float32{-8, 0.5, 4}, Quat: [4]float32{0.5, -0.5, 0.5, 0.5}, Scale: 1.5},
	}})))
	put("pack", protocol.EncodePack(protocol.PackName{Place: "frontier", SHA256: strings.Repeat("0a", 32), Bytes: 21743394}))
	// The supply war (docs/FRONTIER-WAR.md): every part of a message once.
	put("war", protocol.EncodeWar([]byte(`{"full":true,"rules":{"kinds":{"front":{"pays":1.8,"uses":12,"holds_supply":80}},"price":{"supply":12,"raw":7,"fee":0.1},"supplied":0.25,"truck":{"speed":10},"capture":{"radius":12,"seconds":60},"draw":["vehicle.rover"]},`+
		`"places":{"X1":{"owner":"","bar":40.5,"by":"league","supply":61,"raw":0,"state":"","cut":false,"here":{"compact":2,"":1},"marks":{"capture":[1.5,-2,5003.25]}}},`+
		`"trucks":[{"id":7,"faction":"compact","from":"C10","to":"X1","way":["C10","X1"],"at":412.5,"good":"supply","cases":20,"entity":168496141,"state":"driving"}],"gone":[6],`+
		`"news":[{"kind":"taken","place":"X1","by":"compact","from":"league"}]}`)))
	put("freight", protocol.EncodeFreight([]byte(`{"full":true,"lots":[{"id":"demo-C5-ammo","class":"ammo","qty":6,"state":"carrier","depot":"C5","slot":"A2","since":1800000000000,"due":1800000300000,"held":""},`+
		`{"id":"demo-C0-tank","class":"tank","qty":1,"serial":"demo-compact-tank","state":"capital","depot":"C0","slot":"","since":1800000000000,"held":"no_room"}],"gone":["demo-C6-ammo"],`+
		`"runs":[{"id":"carrier","state":"out","since":1800000000000,"due":1800000300000}]}`)))
	put("standing", protocol.EncodeEvent(protocol.Event{EntityID: 0x0A0B0C0D, EventID: protocol.EventStanding,
		Data: []byte(`{"faction":"league","rank":25,"standing":{"compact":-12,"league":31,"assembly":0},"left":1766600000}`)}))
	// #486: a full snapshot_delta, one that changes, adds and takes away, and one
	// after a gap. Near and slow, far, fast, and a thing without a rotation.
	rows := []protocol.Entity{
		{ID: 1048577, Pos: [3]float32{1.5, -1499.25, 0.125}, Quat: [4]float32{0, 0, 0, 1}, Vel: [3]float32{-4.5, 0, 0.25}, Health: 100, Flags: 0x41, PitchQ: -7},
		{ID: 300, Pos: [3]float32{150000.5, 2, -3}, Quat: [4]float32{0.5, -0.5, 0.5, 0.5}, Vel: [3]float32{0, 2000, 0}, Health: 5},
		{ID: 9, Pos: [3]float32{-8, 0.5, 4}},
	}
	own := protocol.Entity{ID: 7, Pos: [3]float32{0.1, 0.2, 0.3}, Quat: [4]float32{0, 0, 0, 1}, ParentID: 300, Seat: 1, Health: 88}
	full := append(protocol.AppendDeltaHeader(nil, 100, 258, protocol.SnapshotFull, []protocol.Entity{own}), 0, 0, 3, 0)
	for _, e := range rows {
		full = protocol.AppendPacked(full, e.ID, protocol.Pack(e), protocol.PackedEntity{})
	}
	put("snapshot_full", full)
	moved, back, came := rows[0], rows[1], protocol.Entity{ID: 10, ParentID: 1048577, Seat: 2, PitchQ: 5}
	moved.Pos[1], moved.Health, moved.Quat = -1500, 60, [4]float32{0, 0, 0, -1} // the same rotation: not sent
	back.Pos[0], back.Vel[1] = 10, -1
	delta := append(protocol.AppendDeltaHeader(nil, 101, 259, protocol.SnapshotDelta, []protocol.Entity{own}), 1, 0)
	delta = append(protocol.AppendID(delta, 9), 3, 0)
	delta = protocol.AppendPacked(delta, moved.ID, protocol.Pack(moved), protocol.Pack(rows[0]))
	delta = protocol.AppendPacked(delta, back.ID, protocol.Pack(back), protocol.Pack(rows[1]))
	put("snapshot_delta", protocol.AppendPacked(delta, came.ID, protocol.Pack(came), protocol.PackedEntity{}))
	put("snapshot_gap", append(protocol.AppendDeltaHeader(nil, 103, 260, protocol.SnapshotDelta, nil), 0, 0, 0, 0))
	return os.WriteFile(path, []byte(b.String()), 0o644)
}

// codecParse reads `name hex` lines the TypeScript codec produced and decodes
// them, printing one JSON-ish line per message for the harness to assert on.
// A frame whose type byte does not match its name is an error: that is exactly
// the unframed-encoder bug this exists to catch.
func codecParse(path string) error {
	raw, err := os.ReadFile(path)
	if err != nil {
		return fmt.Errorf("reading %s: %w", path, err)
	}
	for _, line := range strings.Split(strings.TrimSpace(string(raw)), "\n") {
		f := strings.Fields(line)
		if len(f) != 2 {
			return fmt.Errorf("bad line %q", line)
		}
		frame, err := hex.DecodeString(f[1])
		if err != nil {
			return fmt.Errorf("%s: bad hex: %w", f[0], err)
		}
		typ, payload, err := protocol.DecodeFrame(frame)
		if err != nil {
			return fmt.Errorf("%s: DecodeFrame: %w", f[0], err)
		}
		switch f[0] {
		case "cmd", "pledge", "freight", "freight_hold", "draw", "respawn_at", "faction_store":
			if typ != protocol.MsgCmd {
				return fmt.Errorf("cmd: frame type %#04x, want %#04x (encoder did not frame?)", typ, protocol.MsgCmd)
			}
			c, err := protocol.ParseCmd(payload)
			if err != nil {
				return fmt.Errorf("ParseCmd: %w", err)
			}
			fmt.Printf("cmd seq=%d opcode=%d data=%s\n", c.Seq, c.Opcode, c.Data)
		case "fire":
			if typ != protocol.MsgFire {
				return fmt.Errorf("fire: frame type %#04x, want %#04x (encoder did not frame?)", typ, protocol.MsgFire)
			}
			fr, err := protocol.ParseFire(payload)
			if err != nil {
				return fmt.Errorf("ParseFire: %w", err)
			}
			fmt.Printf("fire seq=%d dir=%g,%g,%g\n", fr.Seq, fr.Dir[0], fr.Dir[1], fr.Dir[2])
		case "board":
			if typ != protocol.MsgBoard {
				return fmt.Errorf("board: frame type %#04x, want %#04x (encoder did not frame?)", typ, protocol.MsgBoard)
			}
			bd, err := protocol.DecodeBoard(payload)
			if err != nil {
				return fmt.Errorf("DecodeBoard: %w", err)
			}
			fmt.Printf("board vehicle=%d seat=%d\n", bd.VehicleID, bd.Seat)
		case "disembark":
			if typ != protocol.MsgDisembark {
				return fmt.Errorf("disembark: frame type %#04x, want %#04x (encoder did not frame?)", typ, protocol.MsgDisembark)
			}
			if err := protocol.DecodeDisembark(payload); err != nil {
				return fmt.Errorf("DecodeDisembark: %w", err)
			}
			fmt.Printf("disembark\n")
		case "transfer_ready":
			if typ != protocol.MsgTransferReady {
				return fmt.Errorf("transfer_ready: frame type %#04x, want %#04x (encoder did not frame?)", typ, protocol.MsgTransferReady)
			}
			id, err := protocol.DecodeTransferReady(payload)
			if err != nil {
				return fmt.Errorf("DecodeTransferReady: %w", err)
			}
			fmt.Printf("transfer_ready id=%s\n", id)
		default:
			return fmt.Errorf("unknown message name %q", f[0])
		}
	}
	return nil
}
