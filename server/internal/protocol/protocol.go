// Package protocol implements the Space Adventure wire contract from
// docs/PROTOCOL.md: WebSocket binary messages, little-endian, one message
// per WebSocket message.
//
// Frame layout:
//
//	frame = u16 type | payload
//
// The WebSocket transport preserves message boundaries, so the frame carries
// no length prefix; the payload runs to the end of the message. Max message
// size is 64 KiB (exceeding it closes the connection with code 1009).
package protocol

import (
	"encoding/binary"
	"errors"
	"fmt"
	"math"
)

// Message type ids (PROTOCOL.md "Message types").
const (
	MsgHello      uint16 = 0x0001
	MsgHelloAck   uint16 = 0x0002
	MsgInput      uint16 = 0x0003
	MsgSnapshot   uint16 = 0x0004
	MsgSpawn      uint16 = 0x0005
	MsgDespawn    uint16 = 0x0006
	MsgEvent      uint16 = 0x0007
	MsgPing       uint16 = 0x0008
	MsgPong       uint16 = 0x0009
	MsgTerrain    uint16 = 0x000A
	MsgBoard      uint16 = 0x000B // Phase 4
	MsgDisembark  uint16 = 0x000C // Phase 4
	MsgSeatResult uint16 = 0x000D // Phase 4
	MsgCmd        uint16 = 0x000E
	MsgCmdResult  uint16 = 0x000F
	MsgDefs       uint16 = 0x0010
	MsgFire       uint16 = 0x0011
	MsgColliders  uint16 = 0x0012
	MsgProps      uint16 = 0x0013
	MsgStation    uint16 = 0x0014
	// A crossing between two hosts (docs/SERVER-MESH.md "Wire"), only for a
	// client that asked for it with ?mesh=1.
	MsgTransfer      uint16 = 0x0015 // S→C JSON Transfer
	MsgTransferReady uint16 = 0x0016 // C→S JSON {"id"}
	MsgPlaceData     uint16 = 0x0017 // S→C u16 type | that message's payload
	MsgQueue         uint16 = 0x0018 // S→C JSON Queue, only with ?queue=1 (docs/PLAYER-LIMITS.md)
	MsgSnapshotDelta uint16 = 0x0019 // S→C, only with ?delta=1 (delta.go)
	MsgPack          uint16 = 0x001A // S→C JSON {"place","sha256","bytes"}, before terrain (docs/FRONTIER.md)
	MsgWar           uint16 = 0x001B // S→C JSON, only with ?war=1 (docs/FRONTIER-WAR.md)
	MsgFreight       uint16 = 0x001C // S→C JSON, only with ?freight=1 (docs/INTERPLANETARY.md)
)

// entity_type values (PROTOCOL.md constants).
const (
	EntityTypePlayer     uint16 = 0x0001
	EntityTypeShip       uint16 = 0x0002 // Phase 5
	EntityTypeNPC        uint16 = 0x0003
	EntityTypeTarget     uint16 = 0x0004
	EntityTypeVehicle    uint16 = 0x0005 // Phase 4
	EntityTypeLoot       uint16 = 0x0006 // Phase 3
	EntityTypeProjectile uint16 = 0x0007 // Phase 3
	EntityTypeNode       uint16 = 0x0008 // Phase 12: ore/wreck node; health = yields left
	EntityTypeStructure  uint16 = 0x0009 // Phase 23: a placed bench/forge/chest; spawn data = item id NUL owner name
)

// action_mask bits (PROTOCOL.md constants).
const (
	ActionSprint     uint16 = 0x0001
	ActionJump       uint16 = 0x0002
	ActionBoost      uint16 = 0x0004 // Phase 5
	ActionAim        uint16 = 0x0008 // Phase 28: aiming down sights (on foot)
	ActionCrouch     uint16 = 0x0040 // on foot, a level (docs/MOVES.md)
	ActionRoll       uint16 = 0x0080 // on foot, in one input for each press
	ActionEnginesOff uint16 = 0x0020 // the pilot has switched the engines off (mode 1), a level
	ActionCruise     uint16 = 0x0010 // cruise drive (mode 1), a level: held while the pilot wants it
	ActionLamp       uint16 = 0x0100 // in every mode, a level: our lamp is on (docs/SOLAR-SYSTEM.md)
)

// hit event flags (PROTOCOL.md "event payloads"): the trailing u8 every
// `hit` carries (Phase 28 hitscan; Phase 30 every source). A 20-byte hit has
// none and reads as 0. Bits 4-6 are the zone (HitZoneShift): 0 unknown,
// 1 head, 2 torso, 3 arms, 4 legs, 5 a blast spread over all four.
const (
	HitFlagHeadshot uint8 = 0x01 // the head multiplier applied
	HitFlagArmored  uint8 = 0x02 // Phase 30: armor (worn or natural) met it
	HitFlagStopped  uint8 = 0x04 // Phase 30: pen < class, armor stopped it (else penetrated)
	HitZoneShift          = 4
	HitZoneMask     uint8 = 0x70
)

// Entity.Flags bits (PROTOCOL.md constants). The top two bits are a civilian's
// activity on an NPC and the cruise drive on a ship: look at the type first.
const (
	ResidentActive   uint8 = 0x40
	ResidentCarrying uint8 = 0x80
	ResidentExchange uint8 = 0xc0
	ResidentMask     uint8 = 0xc0
	FlagGrounded     uint8 = 0x01
	FlagSprinting    uint8 = 0x02
	FlagEnginesOff   uint8 = 0x02 // the same bit on a ship: its engines do not run
	FlagDead         uint8 = 0x04
	FlagFiring       uint8 = 0x08
	FlagSpace        uint8 = 0x10 // Phase 5: the ship is in the space regime
	FlagDowned       uint8 = 0x20 // Phase 31: health 0, down and bleeding (not dead)
	// On a player who is not downed, these bits together are its move.
	FlagCrouched uint8 = 0x40
	FlagDragging uint8 = 0x50
	FlagRolling  uint8 = 0x80
	FlagSliding  uint8 = 0xc0
	FlagClimbing uint8 = 0x10
	// On a downed player: past crawling, and dragged by somebody.
	FlagIncap    uint8 = 0x10
	FlagHeld     uint8 = 0x40
	FlagCruising uint8 = 0x40 // a ship in cruise
	FlagCharging uint8 = 0x80 // a ship whose cruise drive charges
)

// cmd opcodes (PROTOCOL.md constants).
const (
	OpShopList  uint16 = 0x0001
	OpShopBuy   uint16 = 0x0002
	OpEquip     uint16 = 0x0003
	OpInventory uint16 = 0x0004
	OpReload    uint16 = 0x0005
	// Phase 10 (PROTOCOL.md): parties and missions, JSON bodies.
	OpPartyInvite    uint16 = 0x0006
	OpPartyRespond   uint16 = 0x0007
	OpPartyLeave     uint16 = 0x0008
	OpMissionList    uint16 = 0x0009
	OpMissionAccept  uint16 = 0x000A
	OpMissionAbandon uint16 = 0x000B
	OpMissionTurnin  uint16 = 0x000C
	OpMissionShare   uint16 = 0x000D
	OpSkills         uint16 = 0x000E // Phase 11: the full sheet
	// Phase 12 (PROTOCOL.md): the artisan loop.
	OpShopSell     uint16 = 0x000F
	OpGather       uint16 = 0x0010
	OpGatherCancel uint16 = 0x0011
	OpCraft        uint16 = 0x0012
	OpUse          uint16 = 0x0013 // Phase 13: a consumable or a worn ability
	OpShopBuyback  uint16 = 0x0014 // Phase 13: re-buy something sold this session, at what the shop paid
	OpWield        uint16 = 0x0015 // melee: {"slot":"primary"|"melee"} picks the weapon in hand
	OpChat         uint16 = 0x0016 // Phase 20: {"text":"..."}, broadcast as EventChat
	// Phase 23 (PROTOCOL.md): placeable stations.
	OpPlace         uint16 = 0x0017 // {"item"}: put a structure item down in front of you
	OpChestPut      uint16 = 0x0018 // {"structure","item","qty"}: bag -> chest
	OpChestTake     uint16 = 0x0019 // {"structure","item","qty"}: chest -> bag
	OpDeliver       uint16 = 0x001A // Phase 24 {"structure","item","qty"}: bag -> a building site's bill
	OpPickUp        uint16 = 0x001B // {"structure"}: a 1.5 s channel (3 s demolish), ends with EventPickUpEnd
	OpDrop          uint16 = 0x001C // Phase 29 {"uid"} | {"item","qty"}: bag -> loot on the ground, carried whole
	OpRepair        uint16 = 0x001D // Phase 30 {"uid","station"}: repair an instance at a bench (npc or placed)
	OpRevive        uint16 = 0x001E // Phase 31 {"target","item"}: channel a revive on a downed body
	OpExecute       uint16 = 0x001F // Phase 31 {"target"}: channel an execute on a downed body
	OpGiveUp        uint16 = 0x0020 // Phase 31 {}: a downed player dies now
	OpMachine       uint16 = 0x0021 // Phase 33 {structure,action,...}: a machine's queue, links, view
	OpMod           uint16 = 0x0022 // Phase 32 {weapon,slot,attach} | {weapon,slot,strip}: fit or strip an attachment
	OpVehicleLock   uint16 = 0x0024 // {"vehicle","locked","auto"}: the owner locks or unlocks theirs
	OpVehicleBreach uint16 = 0x0025 // {"vehicle","uid"}: break into a locked one with that kit; a channel, ends with EventChannelEnd
	OpLoot          uint16 = 0x0026 // {"target"}: collect a corpse or loose drop
	OpGrab          uint16 = 0x0027 // {"target"}: take hold of a downed player (docs/MOVES.md)
	OpLetGo         uint16 = 0x0028 // {}
	OpEmote         uint16 = 0x0029 // {"id"}: a gesture everybody sees (docs/MOVES.md)
	OpVehicleFetch  uint16 = 0x002A // {"vehicle":<its id, a string>}: bring it up by a lift; "" leaves the line (docs/HANGARS.md)
	OpVehicleStore  uint16 = 0x002B // {"vehicle":<its id>}: put it away at the port it stands at
	OpMarket        uint16 = 0x0035
	OpPledge        uint16 = 0x0030 // {"npc","join"}: join or leave a faction at its recruiter (docs/FRONTIER-WAR.md)
	OpAmmo          uint16 = 0x0023 // Phase 32 {weapon,type}: the ammo type a weapon loads
)

// cmd_result status codes (PROTOCOL.md constants).
const (
	StatusOK            uint8 = 0
	StatusUnknownOpcode uint8 = 1
	StatusMalformed     uint8 = 2
	StatusRefused       uint8 = 3
	StatusRateLimited   uint8 = 4
	StatusNotFound      uint8 = 5
)

// event_id values (PROTOCOL.md constants).
const (
	EventExplosion   uint16 = 0x0001 // a thrown charge bursts: entity = thrower, data = pos f32x3, radius f32, item id UTF-8; broadcast
	EventShotFired   uint16 = 0x0002
	EventHit         uint16 = 0x0003
	EventDeath       uint16 = 0x0004
	EventLootDropped uint16 = 0x0005
	EventEquipped    uint16 = 0x0006 // Phase 3.5 (C16): data = item id, UTF-8 (Phase 29: item NUL skin when skinned; Phase 32: + 0x01 + fitted attachment ids, comma-joined)
	// Phase 10 (PROTOCOL.md): JSON data, unicast unless noted.
	EventMissionProgress uint16 = 0x0007
	EventMissionComplete uint16 = 0x0008
	EventPartyUpdate     uint16 = 0x0009
	EventPriorityOffer   uint16 = 0x000A // broadcast
	EventPartyInvited    uint16 = 0x000B
	EventMissionShared   uint16 = 0x000C // data = the full mission template
	EventSkillXP         uint16 = 0x000D // Phase 11: {skill,xp,level,next_at,leveled}
	EventGatherEnd       uint16 = 0x000E // Phase 12: {node,reason,item,qty}, unicast
	EventWorn            uint16 = 0x000F // armor: data = "slot=item" UTF-8 (item empty = cleared; Phase 29: "slot=item\x00skin" when skinned), broadcast + replayed at join
	EventAttack          uint16 = 0x0010 // an NPC starts an attack (its wind-up) or a body swings a melee weapon: entity = attacker, data = u32 target id (0 = a player swing, no target); broadcast
	EventChat            uint16 = 0x0011 // Phase 20: entity = speaker, data = name "\x00" text (UTF-8); broadcast to all, speaker included
	EventCraftEnd        uint16 = 0x0012 // Phase 22: {recipe,reason,item,qty} per crafted unit or the channel's end, unicast
	EventPickUpEnd       uint16 = 0x0013 // Phase 23: {structure,ok,inventory} or {structure,ok:false,reason}, unicast
	EventGear            uint16 = 0x0014 // Phase 30: {kg,cap,load,sprint,heaviest,zones,inventory,equipped}, unicast on change
	EventDowned          uint16 = 0x0015 // Phase 31: u16 bleed_left | u16 bleed_max | u32 actor | u8 channel | u16 channel_ticks (ticks), broadcast
	EventVehicles        uint16 = 0x0018 // unicast to their owner on join and on every change: JSON list of {id,def,entity,place,state,pos,locked,auto} (docs/VEHICLES.md)
	EventVehicleTaken    uint16 = 0x0019 // unicast to who owned it, at once or at the next sign-in: JSON {id,def,by}
	EventVehicleAlarm    uint16 = 0x001A // JSON {state,def,entity}, broadcast: a break-in howls, on | off; to its owner and their party also {id,place,pos,owner,ago} and opened | failed
	EventFerry           uint16 = 0x001B // to everybody on join and on every change: JSON {state,tick,cases} (docs/SHUTTLE.md)
	EventAct             uint16 = 0x001C // u8 kind | u16 ticks | detail, broadcast: a player does something others see (docs/MOVES.md)
	EventDrag            uint16 = 0x001D // u32 target (0: let go), broadcast and to who joins: entity_id drags it (docs/MOVES.md)
	EventLift            uint16 = 0x001E // JSON {port,pad,dir,tick}, broadcast and to who joins: a port's lift moves entity_id (docs/HANGARS.md)
	EventPort            uint16 = 0x001F // JSON {port,line,position,vehicle,reason}: the line of a port's lifts (docs/HANGARS.md)
	EventClock           uint16 = 0x0022 // JSON {at}: the servers' Unix seconds, on join, on arrival and every minute (docs/SOLAR-SYSTEM.md)
	EventStanding        uint16 = 0x0020 // unicast on join and on every change: JSON {faction,rank,standing,left} (docs/FRONTIER-WAR.md)
	EventLoad            uint16 = 0x0021 // u16 supply | u16 raw: the cases of freight in entity_id's hold, to who sees it, with its spawn and on every change
	EventDeployed        uint16 = 0x0017 // unicast at public spawn for a deployed colonist, no payload
	EventChannelEnd      uint16 = 0x0016 // Phase 31: {target,kind,reason}, unicast to the channelling player
)

// collider kinds (PROTOCOL.md `colliders`).
const (
	ColliderBox    uint8 = 0
	ColliderSphere uint8 = 1
	ColliderTread  uint8 = 2 // oriented box with a walkable top face
)

// VersionM1 is the M1 protocol version (client_ver / server_ver).
const VersionM1 uint16 = 1

// VersionPhase2 is the Phase 2 protocol version (client_ver / server_ver).
const VersionPhase2 uint16 = 2

// VersionPhase29 is the protocol version since item instances (Phase 29):
// inventory, equipped and chest bodies carry instances, `equipped` / `worn`
// event data may carry a NUL and a skin. The version hello must carry.
const VersionPhase29 uint16 = 3

// CloseAlreadyPlaying is the WebSocket close code (an application code,
// 4000-4999) for a hello whose token is already seated on another
// connection (#216): the first connection keeps the seat. Distinct from 1008,
// which still means "this token may not play here" (no such character, a
// deleted one, a kick). PROTOCOL.md "Close codes".
const CloseAlreadyPlaying = 4001

// CloseIdle sends away a player who did nothing for long while others wait
// (docs/PLAYER-LIMITS.md).
const CloseIdle = 4002

// MaxMessageSize is the maximum WebSocket message size in bytes (64 KiB).
const MaxMessageSize = 64 << 10

// MaxServerMessageSize is the cap on a server-to-client message (256 KiB
// for the expanded manufacturing catalog). What a client sends is
// still MaxMessageSize.
const MaxServerMessageSize = 256 << 10

// MaxCmdBody is the cmd/cmd_result JSON body cap in bytes (4 KiB).
const MaxCmdBody = 4 << 10

// ColliderSize is the wire size of one collider row in bytes.
const ColliderSize = 1 + 1 + 3*4 + 3*4 + 4*4 // 42

// ColliderMax is how many colliders one message carries: 252 of the 256 KB a
// server may send at once. A capital with a launch yard and a station with a
// hall and a pier has over 2,000.
const ColliderMax = 6000

// PropMax is how many props one `props` message may carry. Props are hand-
// authored zone dressing, not bulk data -- the two zones that have any carry
// fourteen between them -- so this is a sanity bound on a hand-edited file
// rather than a limit anyone is expected to reach.
const PropMax = 4096

// Errors.
var (
	ErrTooLarge   = errors.New("message exceeds 64 KiB limit")
	ErrBadPayload = errors.New("bad payload")
	ErrUnknownMsg = errors.New("unknown message type")
)

// Hello is the C→S join message: u16 client_ver | u32 name_len | bytes name |
// u32 token_len | bytes token.
type Hello struct {
	ClientVer uint16
	Name      string
	Token     string
}

// MaxTokenLen is the maximum accepted hello token length in bytes.
const MaxTokenLen = 64

// HelloAck is the S→C reply: u16 server_ver | u16 tick_hz | u32 world_seed |
// u32 entity_id.
type HelloAck struct {
	ServerVer uint16
	TickHz    uint16
	WorldSeed uint32
	EntityID  uint32
}

// Input is the C→S command state (queued, one applied per tick):
// f32 v[5] | u16 action_mask | u16 seq | u8 mode.
//
// The five floats are one vector whose meaning Mode selects, so the message
// never changes shape between modes. Mode 0 is on foot, and MoveX/MoveY/
// LookDir are its names for v[0..4].
//
// Mode is the LAST field and it is optional: appending rather than prepending
// left every other field at the offset it has had since Phase 1, and a
// 24-byte payload decodes as mode 0. That is what lets the mode byte land
// without a version flip and without updating every client in lockstep — the
// same shape as Hello, whose payload may end after the name.
type Input struct {
	MoveX      float32
	MoveY      float32
	LookDir    [3]float32
	ActionMask uint16
	Seq        uint16
	Mode       uint8
}

// Entity is one snapshot row (PROTOCOL.md, 54 bytes):
// u32 entity_id | f32 pos[3] | f32 quat[4] | f32 vel[3]
// | u32 parent_id | u16 seat | u16 health | u8 flags | i8 pitch_q
//
// ParentID and Seat are always 0 in Phase 2; Phase 4 fills them in.
type Entity struct {
	ID       uint32
	Pos      [3]float32
	Quat     [4]float32
	Vel      [3]float32
	ParentID uint32
	Seat     uint16
	Health   uint16
	Flags    uint8
	PitchQ   int8
}

// EntitySize is the wire size of one snapshot entity row in bytes.
const EntitySize = 4 + 3*4 + 4*4 + 3*4 + 4 + 2 + 2 + 1 + 1 // 54

// Snapshot is the S→C full state per tick:
// u32 tick | u16 ack_seq | u16 count | entity × count.
// AckSeq is the only per-client field; the server encodes the body once per
// tick and patches those 2 bytes (payload offset 4) per connection.
type Snapshot struct {
	Tick     uint32
	AckSeq   uint16
	Entities []Entity
}

// Spawn is the S→C entity-appearance message:
// u32 entity_id | u16 entity_type | u32 data_len | bytes data
// (M1: data is the sanitized UTF-8 display name).
type Spawn struct {
	EntityID   uint32
	EntityType uint16
	Data       []byte
}

// Despawn is the S→C entity-leave message: u32 entity_id.
type Despawn struct {
	EntityID uint32
}

// Event is the S→C world event message:
// u32 entity_id | u16 event_id | u32 data_len | bytes data.
type Event struct {
	EntityID uint32
	EventID  uint16
	Data     []byte
}

// Ping is the C→S heartbeat: u32 ts_ms (client-local monotonic ms, echoed).
type Ping struct {
	TSMs uint32
}

// Pong is the S→C heartbeat reply: u32 ts_ms (echo of ping).
type Pong struct {
	TSMs uint32
}

// Terrain is the S→C world surface field:
// u16 face_grid | f32 radius_min | f32 radius_max |
// u16 radii[6 × face_grid × face_grid].
// Radii are indexed radii[face·face_grid² + row·face_grid + col]; a code
// decodes to radius_min + code/65535·(radius_max − radius_min) metres.
// Face order: +X, −X, +Y, −Y, +Z, −Z.
type Terrain struct {
	FaceGrid  uint16
	RadiusMin float32
	RadiusMax float32
	Radii     []uint16
}

// ---- frame ----

// DecodeFrame splits a raw WebSocket message into (type, payload).
func DecodeFrame(msg []byte) (uint16, []byte, error) {
	if len(msg) > MaxMessageSize {
		return 0, nil, ErrTooLarge
	}
	return splitFrame(msg)
}

// DecodeServerFrame is DecodeFrame for a message the server sent (Phase
// 33: up to MaxServerMessageSize) — a test client's or a tool's reader.
func DecodeServerFrame(msg []byte) (uint16, []byte, error) {
	if len(msg) > MaxServerMessageSize {
		return 0, nil, ErrTooLarge
	}
	return splitFrame(msg)
}

func splitFrame(msg []byte) (uint16, []byte, error) {
	if len(msg) < 2 {
		return 0, nil, fmt.Errorf("%w: frame is %d bytes", ErrBadPayload, len(msg))
	}
	return binary.LittleEndian.Uint16(msg[:2]), msg[2:], nil
}

// ---- encoders (full frames, type prefix included) ----

func putU16(b []byte, v uint16) []byte {
	return binary.LittleEndian.AppendUint16(b, v)
}

func putU32(b []byte, v uint32) []byte {
	return binary.LittleEndian.AppendUint32(b, v)
}

func putF32(b []byte, v float32) []byte {
	return binary.LittleEndian.AppendUint32(b, math.Float32bits(v))
}

// EncodeHello renders a hello frame.
func EncodeHello(h Hello) []byte {
	b := putU16(nil, MsgHello)
	b = putU16(b, h.ClientVer)
	b = putU32(b, uint32(len(h.Name)))
	b = append(b, h.Name...)
	b = putU32(b, uint32(len(h.Token)))
	return append(b, h.Token...)
}

// EncodeHelloAck renders a hello_ack frame.
func EncodeHelloAck(h HelloAck) []byte {
	b := putU16(nil, MsgHelloAck)
	b = putU16(b, h.ServerVer)
	b = putU16(b, h.TickHz)
	b = putU32(b, h.WorldSeed)
	return putU32(b, h.EntityID)
}

// EncodeInput renders an input frame.
func EncodeInput(in Input) []byte {
	b := putU16(nil, MsgInput)
	b = putF32(b, in.MoveX)
	b = putF32(b, in.MoveY)
	for i := 0; i < 3; i++ {
		b = putF32(b, in.LookDir[i])
	}
	b = putU16(b, in.ActionMask)
	b = putU16(b, in.Seq)
	return append(b, in.Mode)
}

// AppendSnapshotHeader appends the snapshot header (tick, ackSeq, count) to
// buf. It is split from the entity rows so the tick loop can encode the body
// once and patch ack_seq per connection.
func AppendSnapshotHeader(buf []byte, tick uint32, ackSeq uint16, count uint16) []byte {
	buf = append(buf, byte(MsgSnapshot), byte(MsgSnapshot>>8))
	buf = binary.LittleEndian.AppendUint32(buf, tick)
	buf = binary.LittleEndian.AppendUint16(buf, ackSeq)
	return binary.LittleEndian.AppendUint16(buf, count)
}

// AppendEntity appends one snapshot entity row to buf.
func AppendEntity(buf []byte, e Entity) []byte {
	buf = binary.LittleEndian.AppendUint32(buf, e.ID)
	for i := 0; i < 3; i++ {
		buf = putF32(buf, e.Pos[i])
	}
	for i := 0; i < 4; i++ {
		buf = putF32(buf, e.Quat[i])
	}
	for i := 0; i < 3; i++ {
		buf = putF32(buf, e.Vel[i])
	}
	buf = binary.LittleEndian.AppendUint32(buf, e.ParentID)
	buf = binary.LittleEndian.AppendUint16(buf, e.Seat)
	buf = binary.LittleEndian.AppendUint16(buf, e.Health)
	buf = append(buf, e.Flags)
	buf = append(buf, byte(e.PitchQ))
	return buf
}

// EncodeSnapshot renders a full snapshot frame.
func EncodeSnapshot(s Snapshot) []byte {
	b := AppendSnapshotHeader(nil, s.Tick, s.AckSeq, uint16(len(s.Entities)))
	for _, e := range s.Entities {
		b = AppendEntity(b, e)
	}
	return b
}

// EncodeSpawn renders a spawn frame.
func EncodeSpawn(s Spawn) []byte {
	b := putU16(nil, MsgSpawn)
	b = putU32(b, s.EntityID)
	b = putU16(b, s.EntityType)
	b = putU32(b, uint32(len(s.Data)))
	return append(b, s.Data...)
}

// EncodeDespawn renders a despawn frame.
func EncodeDespawn(d Despawn) []byte {
	b := putU16(nil, MsgDespawn)
	return putU32(b, d.EntityID)
}

// EncodeEvent renders an event frame.
func EncodeEvent(e Event) []byte {
	b := putU16(nil, MsgEvent)
	b = putU32(b, e.EntityID)
	b = putU16(b, e.EventID)
	b = putU32(b, uint32(len(e.Data)))
	return append(b, e.Data...)
}

// HitData renders a hitscan `hit` event's data (PROTOCOL.md "event
// payloads"): u32 shooter | f32 point[3] | u16 damage | u16 health_after |
// u8 flags (Phase 28; HitFlagHeadshot). 21 bytes. The other hit sources
// (projectile, melee, NPC melee) still send the 20-byte form without flags,
// which every decoder reads as flags 0.
// Downed channels (the `downed` event's channel byte).
const (
	ChannelNone    uint8 = 0
	ChannelRevive  uint8 = 1
	ChannelExecute uint8 = 2
)

// DownedData is the `downed` event body (Phase 31, 11 bytes LE): ticks of
// bleed left and the bar's full length (both 0: no longer downed), the
// player channelling on the body (0 none), the channel kind and its length.
func DownedData(left, max uint16, actor uint32, channel uint8, channelTicks uint16) []byte {
	b := make([]byte, 0, 11)
	b = binary.LittleEndian.AppendUint16(b, left)
	b = binary.LittleEndian.AppendUint16(b, max)
	b = binary.LittleEndian.AppendUint32(b, actor)
	b = append(b, channel)
	return binary.LittleEndian.AppendUint16(b, channelTicks)
}

func HitData(shooter uint32, point [3]float32, damage, healthAfter uint16, flags uint8) []byte {
	b := make([]byte, 0, 21)
	b = putU32(b, shooter)
	for _, v := range point {
		b = putU32(b, math.Float32bits(v))
	}
	b = putU16(b, damage)
	b = putU16(b, healthAfter)
	return append(b, flags)
}

// EncodePing renders a ping frame.
func EncodePing(p Ping) []byte {
	b := putU16(nil, MsgPing)
	return putU32(b, p.TSMs)
}

// EncodePong renders a pong frame.
func EncodePong(p Pong) []byte {
	b := putU16(nil, MsgPong)
	return putU32(b, p.TSMs)
}

// EncodeTerrain renders a terrain frame. Radii must have length
// 6·face_grid².
func EncodeTerrain(t Terrain) []byte {
	b := putU16(nil, MsgTerrain)
	b = putU16(b, t.FaceGrid)
	b = putF32(b, t.RadiusMin)
	b = putF32(b, t.RadiusMax)
	for _, r := range t.Radii {
		b = putU16(b, r)
	}
	return b
}

// ---- decoders (payload only) ----

func need(b []byte, n int, what string) error {
	if len(b) < n {
		return fmt.Errorf("%w: %s needs %d bytes, have %d", ErrBadPayload, what, n, len(b))
	}
	if len(b) > n {
		return fmt.Errorf("%w: %s has %d trailing bytes", ErrBadPayload, what, len(b)-n)
	}
	return nil
}

func f32(b []byte) float32 {
	return math.Float32frombits(binary.LittleEndian.Uint32(b))
}

// DecodeHello parses a hello payload. A payload that ends after the name
// (no token fields at all) is a token-less hello from an older client, not a
// protocol violation: it parses with Token == "".
func DecodeHello(p []byte) (Hello, error) {
	var h Hello
	if len(p) < 6 {
		return h, fmt.Errorf("%w: hello needs at least 6 bytes", ErrBadPayload)
	}
	h.ClientVer = binary.LittleEndian.Uint16(p[0:2])
	n := binary.LittleEndian.Uint32(p[2:6])
	if uint32(len(p)-6) < n {
		return h, fmt.Errorf("%w: hello name_len %d != payload %d", ErrBadPayload, n, len(p)-6)
	}
	rest := p[6:]
	h.Name = string(rest[:n])
	rest = rest[n:]
	if len(rest) == 0 {
		return h, nil
	}
	if len(rest) < 4 {
		return h, fmt.Errorf("%w: hello token_len needs 4 bytes, have %d", ErrBadPayload, len(rest))
	}
	tn := binary.LittleEndian.Uint32(rest[0:4])
	rest = rest[4:]
	if uint32(len(rest)) != tn {
		return h, fmt.Errorf("%w: hello token_len %d != payload %d", ErrBadPayload, tn, len(rest))
	}
	if tn > MaxTokenLen {
		return h, fmt.Errorf("%w: hello token_len %d exceeds max %d", ErrBadPayload, tn, MaxTokenLen)
	}
	for _, c := range rest {
		if c < 0x21 || c > 0x7E {
			return h, fmt.Errorf("%w: hello token has non-printable byte 0x%02x", ErrBadPayload, c)
		}
	}
	h.Token = string(rest)
	return h, nil
}

// DecodeHelloAck parses a hello_ack payload.
func DecodeHelloAck(p []byte) (HelloAck, error) {
	var h HelloAck
	if err := need(p, 12, "hello_ack"); err != nil {
		return h, err
	}
	h.ServerVer = binary.LittleEndian.Uint16(p[0:2])
	h.TickHz = binary.LittleEndian.Uint16(p[2:4])
	h.WorldSeed = binary.LittleEndian.Uint32(p[4:8])
	h.EntityID = binary.LittleEndian.Uint32(p[8:12])
	return h, nil
}

// DecodeInput parses an input payload.
func DecodeInput(p []byte) (Input, error) {
	var in Input
	// Exactly 24 (pre-mode-byte) or exactly 25. Not a minimum: `need` rejects
	// trailing bytes on purpose, because a payload that is the wrong length is
	// usually a field-alignment bug rather than a longer message, and the
	// silent version of that is every field read one offset out.
	if len(p) != 24 && len(p) != 25 {
		return in, fmt.Errorf("%w: input needs 24 or 25 bytes, have %d", ErrBadPayload, len(p))
	}
	for i, v := range []*float32{&in.MoveX, &in.MoveY, &in.LookDir[0], &in.LookDir[1], &in.LookDir[2]} {
		*v = f32(p[4*i : 4*i+4])
		if math.IsNaN(float64(*v)) || math.IsInf(float64(*v), 0) {
			return Input{}, fmt.Errorf("%w: input float %d is not finite", ErrBadPayload, i)
		}
	}
	in.ActionMask = binary.LittleEndian.Uint16(p[20:22])
	in.Seq = binary.LittleEndian.Uint16(p[22:24])
	// A 24-byte payload predates the mode byte and means mode 0.
	if len(p) >= 25 {
		in.Mode = p[24]
	}
	return in, nil
}

// DecodeSnapshot parses a snapshot payload.
func DecodeSnapshot(p []byte) (Snapshot, error) {
	var s Snapshot
	if len(p) < 8 {
		return s, fmt.Errorf("%w: snapshot needs at least 8 bytes", ErrBadPayload)
	}
	s.Tick = binary.LittleEndian.Uint32(p[0:4])
	s.AckSeq = binary.LittleEndian.Uint16(p[4:6])
	count := binary.LittleEndian.Uint16(p[6:8])
	if err := need(p, 8+int(count)*EntitySize, "snapshot entities"); err != nil {
		return s, err
	}
	s.Entities = make([]Entity, count)
	off := 8
	for i := range s.Entities {
		e := &s.Entities[i]
		e.ID = binary.LittleEndian.Uint32(p[off : off+4])
		for j := 0; j < 3; j++ {
			e.Pos[j] = f32(p[off+4+4*j : off+8+4*j])
		}
		for j := 0; j < 4; j++ {
			e.Quat[j] = f32(p[off+16+4*j : off+20+4*j])
		}
		for j := 0; j < 3; j++ {
			e.Vel[j] = f32(p[off+32+4*j : off+36+4*j])
		}
		e.ParentID = binary.LittleEndian.Uint32(p[off+44 : off+48])
		e.Seat = binary.LittleEndian.Uint16(p[off+48 : off+50])
		e.Health = binary.LittleEndian.Uint16(p[off+50 : off+52])
		e.Flags = p[off+52]
		e.PitchQ = int8(p[off+53])
		off += EntitySize
	}
	return s, nil
}

// DecodeSpawn parses a spawn payload.
func DecodeSpawn(p []byte) (Spawn, error) {
	var s Spawn
	if len(p) < 10 {
		return s, fmt.Errorf("%w: spawn needs at least 10 bytes", ErrBadPayload)
	}
	s.EntityID = binary.LittleEndian.Uint32(p[0:4])
	s.EntityType = binary.LittleEndian.Uint16(p[4:6])
	n := binary.LittleEndian.Uint32(p[6:10])
	if uint32(len(p)-10) != n {
		return s, fmt.Errorf("%w: spawn data_len %d != payload %d", ErrBadPayload, n, len(p)-10)
	}
	s.Data = append([]byte(nil), p[10:]...)
	return s, nil
}

// DecodeDespawn parses a despawn payload.
func DecodeDespawn(p []byte) (Despawn, error) {
	var d Despawn
	if err := need(p, 4, "despawn"); err != nil {
		return d, err
	}
	d.EntityID = binary.LittleEndian.Uint32(p[0:4])
	return d, nil
}

// DecodeEvent parses an event payload.
func DecodeEvent(p []byte) (Event, error) {
	var e Event
	if len(p) < 10 {
		return e, fmt.Errorf("%w: event needs at least 10 bytes", ErrBadPayload)
	}
	e.EntityID = binary.LittleEndian.Uint32(p[0:4])
	e.EventID = binary.LittleEndian.Uint16(p[4:6])
	n := binary.LittleEndian.Uint32(p[6:10])
	if uint32(len(p)-10) != n {
		return e, fmt.Errorf("%w: event data_len %d != payload %d", ErrBadPayload, n, len(p)-10)
	}
	e.Data = append([]byte(nil), p[10:]...)
	return e, nil
}

// DecodePing parses a ping payload.
func DecodePing(p []byte) (Ping, error) {
	var pi Ping
	if err := need(p, 4, "ping"); err != nil {
		return pi, err
	}
	pi.TSMs = binary.LittleEndian.Uint32(p[0:4])
	return pi, nil
}

// DecodePong parses a pong payload.
func DecodePong(p []byte) (Pong, error) {
	var po Pong
	if err := need(p, 4, "pong"); err != nil {
		return po, err
	}
	po.TSMs = binary.LittleEndian.Uint32(p[0:4])
	return po, nil
}

// DecodeTerrain parses a terrain payload.
func DecodeTerrain(p []byte) (Terrain, error) {
	var t Terrain
	if len(p) < 8 {
		return t, fmt.Errorf("%w: terrain needs at least 8 bytes", ErrBadPayload)
	}
	t.FaceGrid = binary.LittleEndian.Uint16(p[0:2])
	t.RadiusMin = f32(p[2:6])
	t.RadiusMax = f32(p[6:10])
	want := 6 * int(t.FaceGrid) * int(t.FaceGrid)
	if len(p) != 10+2*want {
		return t, fmt.Errorf("%w: terrain radii payload %d != expected %d", ErrBadPayload, len(p)-10, 2*want)
	}
	t.Radii = make([]uint16, want)
	off := 10
	for i := range t.Radii {
		t.Radii[i] = binary.LittleEndian.Uint16(p[off : off+2])
		off += 2
	}
	return t, nil
}

// The kinds of an `act` event (docs/MOVES.md "Shown actions").
const (
	ActStop   uint8 = iota // the work is over
	ActReload              // ticks: the weapon's reload
	ActThrow               // detail: the item
	ActUse                 // detail: the item
	ActWork                // a channel: gather, craft, pick_up or breach
	ActReach               // a hand to a chest, a drop, a building
	ActEmote  uint8 = 6    // detail the emote's id
)
