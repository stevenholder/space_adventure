// The v2 wire messages (docs/PROTOCOL.md "Message types"), encoded and
// decoded byte-for-byte against the Go server.
//
// NO UnityEngine — see Wire.cs. This is a transliteration of the protocol
// table, not a redesign: field order, widths and names follow the document so
// that a disagreement with Go is traceable to one row of one table.
//
// Frames carry their own u16 type and no length prefix, because the WebSocket
// transport preserves message boundaries. Every encoder here returns a FULL
// frame including that type. Phase 2's first cut had the TypeScript encoders
// return bare payloads, which put a seq on the wire where the type belonged
// and was invisible to both sides' own unit tests (test/t12-codec-parity.mjs
// exists because of it), so this file never returns a payload alone.

using System;
using System.Collections.Generic;
using Newtonsoft.Json;

namespace SpaceAdventure.Net
{
    /// <summary>Message type ids (PROTOCOL.md "Message types").</summary>
    public static class Msg
    {
        public const ushort Hello = 0x0001;
        public const ushort HelloAck = 0x0002;
        public const ushort Input = 0x0003;
        public const ushort Snapshot = 0x0004;
        public const ushort Spawn = 0x0005;
        public const ushort Despawn = 0x0006;
        public const ushort Event = 0x0007;
        public const ushort Ping = 0x0008;
        public const ushort Pong = 0x0009;
        public const ushort Terrain = 0x000A;
        public const ushort Board = 0x000B;      // Phase 4
        public const ushort Disembark = 0x000C;  // Phase 4
        public const ushort SeatResult = 0x000D; // Phase 4
        public const ushort Cmd = 0x000E;
        public const ushort CmdResult = 0x000F;
        public const ushort Defs = 0x0010;
        public const ushort Props = 0x0013;
        public const ushort Station = 0x0014;
        public const ushort Fire = 0x0011;
        public const ushort Colliders = 0x0012;
        // The crossing to another host, only on a connection opened with
        // ?mesh=1 (docs/SERVER-MESH.md "Wire").
        public const ushort Transfer = 0x0015;
        public const ushort TransferReady = 0x0016;
        public const ushort PlaceData = 0x0017;
        /// <summary>Only on a connection opened with ?queue=1 (docs/PLAYER-LIMITS.md "Wire").</summary>
        public const ushort Queue = 0x0018;
        /// <summary>Only on a connection opened with ?delta=1 (<see cref="SnapshotTable"/>).</summary>
        public const ushort SnapshotDelta = 0x0019;
        /// <summary>Only on a connection opened with ?pack=1, before `terrain`: which world file (docs/FRONTIER.md).</summary>
        public const ushort Pack = 0x001A;
        /// <summary>The supply war of this place (docs/FRONTIER-WAR.md): JSON through the end of the frame, with ?war=1.</summary>
        public const ushort War = 0x001B;
        /// <summary>The faction's sealed freight between the worlds (docs/INTERPLANETARY.md): JSON through the end of the frame, with ?freight=1.</summary>
        public const ushort Freight = 0x001C;
    }

    /// <summary>WebSocket close codes the server sends (PROTOCOL.md "Close codes").</summary>
    public static class CloseCode
    {
        /// <summary>Policy violation: this token may not play here (no character, deleted, kicked).</summary>
        public const int Refused = 1008;
        /// <summary>#216: the token is already seated on another connection; the first keeps it.</summary>
        public const int AlreadyPlaying = 4001;
        /// <summary>Try again later: no room and no way to wait, or no host has the place.</summary>
        public const int TryLater = 1013;
        /// <summary>Sent away for being idle while others waited. Not to be answered with a reconnect.</summary>
        public const int Idle = 4002;
    }

    /// <summary>entity_type values (PROTOCOL.md constants).</summary>
    public static class EntityType
    {
        public const ushort Player = 0x0001;
        public const ushort Ship = 0x0002;     // Phase 5
        public const ushort Npc = 0x0003;
        public const ushort Target = 0x0004;
        public const ushort Vehicle = 0x0005;  // Phase 4
        public const ushort Loot = 0x0006;
        public const ushort Projectile = 0x0007;
        public const ushort Node = 0x0008;      // Phase 12: ore/wreck node; health = yields left
        public const ushort Structure = 0x0009; // Phase 23: a placed bench/forge/chest; def = item id, data = item id "\0" owner name
    }

    /// <summary>action_mask bits.</summary>
    public static class Action
    {
        public const ushort Sprint = 0x0001;
        public const ushort Jump = 0x0002;
        public const ushort Boost = 0x0004; // Phase 5
        public const ushort Aim = 0x0008; // Phase 28: aiming down sights (on foot)
        public const ushort Cruise = 0x0010; // cruise drive (mode 1), a level
        public const ushort EnginesOff = 0x0020; // the pilot has switched them off (mode 1), a level
        public const ushort Crouch = 0x0040; // on foot, a level (docs/MOVES.md)
        public const ushort Lamp = 0x0100; // our lamp is on (every mode), a level
        public const ushort Roll = 0x0080; // on foot, in one input for each press
    }

    /// <summary>Entity row flag bits.</summary>
    public static class EntityFlags
    {
        public const byte ResidentMask = 0xc0;
        public const byte ResidentActive = 0x40;
        public const byte ResidentCarrying = 0x80;
        public const byte ResidentExchange = 0xc0;
        public const byte Grounded = 0x01;
        public const byte Sprinting = 0x02;
        public const byte EnginesOff = 0x02; // the same bit on a ship: its engines do not run
        public const byte Dead = 0x04;
        public const byte Firing = 0x08;
        public const byte Space = 0x10; // Phase 5: ship in the space regime
        public const byte Downed = 0x20; // Phase 31: down, bleeding out (health 0, Dead clear)
        // On a ship the two high bits are the cruise drive, not a resident's activity.
        public const byte Cruising = 0x40;
        public const byte Charging = 0x80;
        // On a player who is not downed, these bits together are its move (docs/MOVES.md).
        public const byte MoveMask = 0xd0;
        public const byte Crouched = 0x40;
        public const byte Rolling = 0x80;
        public const byte Sliding = 0xc0;
        public const byte Climbing = 0x10;
        // On a downed player: past crawling, and dragged by somebody.
        public const byte Incap = 0x10;
        public const byte Held = 0x40;

        /// <summary>A player row's flags as Sim.Move; anything else is standing.</summary>
        public static byte MoveOf(byte flags) =>
            (flags & (Dead | Downed)) != 0 ? Sim.Move.None : (flags & MoveMask) switch
            {
                Crouched => Sim.Move.Crouch,
                Rolling => Sim.Move.Roll,
                Sliding => Sim.Move.Slide,
                Climbing => Sim.Move.Climb,
                _ => Sim.Move.None,
            };
    }

    /// <summary>cmd opcodes.</summary>
    public static class Op
    {
        public const ushort Market = 0x0035;
        public const ushort ShopList = 0x0001;
        public const ushort ShopBuy = 0x0002;
        public const ushort Equip = 0x0003;
        public const ushort Inventory = 0x0004;
        public const ushort Reload = 0x0005;
        // Phase 10 (PROTOCOL.md): parties and missions, JSON bodies.
        public const ushort PartyInvite = 0x0006;
        public const ushort PartyRespond = 0x0007;
        public const ushort PartyLeave = 0x0008;
        public const ushort MissionList = 0x0009;
        public const ushort MissionAccept = 0x000A;
        public const ushort MissionAbandon = 0x000B;
        public const ushort MissionTurnin = 0x000C;
        public const ushort MissionShare = 0x000D;
        public const ushort Skills = 0x000E; // Phase 11: the full sheet
        // Phase 12 (PROTOCOL.md): the artisan loop.
        public const ushort ShopSell = 0x000F;
        public const ushort Gather = 0x0010;
        public const ushort GatherCancel = 0x0011;
        public const ushort Craft = 0x0012;
        public const ushort Use = 0x0013; // Phase 13: a consumable or a worn ability
        public const ushort ShopBuyback = 0x0014; // Phase 13: re-buy a sale at what the shop paid
        public const ushort Wield = 0x0015; // {"slot":"primary"|"melee"}: which weapon is in hand
        public const ushort Chat = 0x0016; // Phase 20: {"text":"..."}, one world channel
        // Phase 23 (PROTOCOL.md): placeable stations. 0x001A is Phase 24's deliver.
        public const ushort Place = 0x0017;     // {"item"} -> {"structure","inventory"}
        public const ushort ChestPut = 0x0018;  // {"structure","item","qty"} -> {"inventory","chest"}
        public const ushort ChestTake = 0x0019; // same body and result
        public const ushort Deliver = 0x001A;   // Phase 24: {"structure","item","qty"} -> {"bill","pct","inventory"}; qty 0 = peek
        public const ushort PickUp = 0x001B;    // {"structure"} -> {"seconds"}; the channel ends with pick_up_end
        public const ushort Drop = 0x001C;      // Phase 29: {"uid"} or {"item","qty"} -> {"inventory","equipped","drops"}; lands 2 m ahead
        public const ushort Repair = 0x001D;    // Phase 30: {"uid","station"} -> {"item","cost","inventory"} at a bench
        // Phase 31 (PROTOCOL.md): soft death. gather_cancel also ends a revive/execute channel.
        public const ushort Revive = 0x001E;    // {"target","item"} -> {"target","seconds","item","health_pct"}
        public const ushort Execute = 0x001F;   // {"target"} -> {"target","seconds"}
        public const ushort GiveUp = 0x0020;    // {} -> {}
        public const ushort Machine = 0x0021;   // {structure,action,...} -> machine view (Phase 33)
        public const ushort Mod = 0x0022;       // Phase 32: {weapon,slot,attach} | {weapon,slot,strip:true} -> {inventory,equipped,weapon,stats}
        public const ushort VehicleLock = 0x0024;   // {vehicle, locked?, auto?} -> {locked,auto}: the owner's
        public const ushort VehicleBreach = 0x0025; // {vehicle,uid} -> {seconds,inventory}; ends with channel_end, kind breach
        public const ushort Loot = 0x0026;      // target + action (view, take with slot/item, all) -> contents, inventory, equipped, collected, remaining
        public const ushort Grab = 0x0027;      // {target}: take hold of a downed player (docs/MOVES.md)
        public const ushort LetGo = 0x0028;     // {}
        public const ushort Emote = 0x0029;     // {id} -> {}, and an `act` of kind Emote for everybody
        public const ushort VehicleFetch = 0x002A; // {vehicle: its id} -> {pad} | {position,of}; "" leaves the line (docs/HANGARS.md)
        public const ushort VehicleStore = 0x002B; // {vehicle: its id} -> {pad} | {}
        // The supply war (docs/FRONTIER-WAR.md "On the wire"); bodies and answers in War.cs.
        public const ushort Pledge = 0x0030;
        public const ushort Freight = 0x0031;
        public const ushort Draw = 0x0032;
        public const ushort RespawnAt = 0x0033;
        public const ushort FactionStore = 0x0034;
        public const ushort Ammo = 0x0023;      // Phase 32: {weapon,type} -> {inventory,equipped,weapon,stats}
    }

    /// <summary>cmd_result status codes.</summary>
    public static class Status
    {
        public const byte Ok = 0;
        public const byte UnknownOpcode = 1;
        public const byte Malformed = 2;
        public const byte Refused = 3;
        public const byte RateLimited = 4;
        public const byte NotFound = 5;
    }

    /// <summary>event_id values.</summary>
    public static class EventId
    {
        public const ushort Explosion = 0x0001; // a thrown charge bursts: pos f32x3, radius f32, item id
        public const ushort ShotFired = 0x0002;
        public const ushort Hit = 0x0003;
        public const ushort Death = 0x0004;
        public const ushort LootDropped = 0x0005;
        public const ushort Equipped = 0x0006; // Phase 3.5
        // Phase 10: JSON payloads.
        public const ushort MissionProgress = 0x0007;
        public const ushort MissionComplete = 0x0008;
        public const ushort PartyUpdate = 0x0009;
        public const ushort PriorityOffer = 0x000A;
        public const ushort PartyInvited = 0x000B;
        public const ushort MissionShared = 0x000C; // data = the full template
        public const ushort SkillXP = 0x000D; // Phase 11: {skill,xp,level,next_at,leveled}
        public const ushort GatherEnd = 0x000E; // Phase 12: {node,reason,item,qty}
        public const ushort Worn = 0x000F; // armor: "slot=item", item empty = cleared
        public const ushort Attack = 0x0010; // an attack starts (NPC wind-up or a melee swing): entity = attacker, data = u32 target (0 = none)
        public const ushort Chat = 0x0011; // Phase 20: entity = speaker, data = name + "\0" + text
        public const ushort CraftEnd = 0x0012; // Phase 22: {recipe,reason,item,qty} — gather_end's shape, one per finished unit
        public const ushort PickUpEnd = 0x0013; // Phase 23: {structure,ok,inventory} or {structure,ok:false,reason}
        public const ushort Gear = 0x0014; // Phase 30: {kg,cap,load,sprint,heaviest,zones,inventory,equipped}, on change
        public const ushort Downed = 0x0015; // Phase 31: broadcast, DownedEvent's 11 bytes
        public const ushort Deployed = 0x0017; // character has completed the station handoff
        public const ushort Vehicles = 0x0018; // our own vehicles: [{id,def,entity,place,state,port,kg,pos,locked,auto}], on joining and on change
        public const ushort Ferry = 0x001B; // the scheduled shuttle: {state,tick,cases,leg} (docs/SHUTTLE.md)
        public const ushort VehicleTaken = 0x0019; // somebody stole one of ours: {id,def,by}
        public const ushort VehicleAlarm = 0x001A; // {state,def,entity} to all in the place; more to its owner and their party
        public const ushort ChannelEnd = 0x0016; // Phase 31: unicast to the channeller, {target,kind,reason}
        public const ushort Act = 0x001C; // a player does something others see: ActEvent (docs/MOVES.md)
        public const ushort Lift = 0x001E; // a port's lift moves entity_id: LiftNote (docs/HANGARS.md)
        public const ushort Port = 0x001F; // the line of a port's lifts: PortNote
        public const ushort Standing = 0x0020; // our own {faction,rank,standing:{faction:n},left}, on joining and on change (docs/FRONTIER-WAR.md)
        public const ushort Clock = 0x0022; // the servers' time: {at}, Unix seconds (docs/SOLAR-SYSTEM.md)
        public const ushort Load = 0x0021; // the cases of freight in a vehicle's hold: LoadEvent
        public const ushort Drag = 0x001D; // u32 target, 0: let go. entity_id drags it (docs/MOVES.md)
    }

    /// <summary>`act`: u8 kind, u16 ticks (0: the motion's own length), then what it is about, UTF-8 (docs/MOVES.md "Shown actions").</summary>
    public readonly struct ActEvent
    {
        public const byte Stop = 0, Reload = 1, Throw = 2, Use = 3, Work = 4, Reach = 5, Emote = 6;

        public readonly byte Kind;
        public readonly ushort Ticks;
        public readonly string Detail;

        private ActEvent(byte kind, ushort ticks, string detail) { Kind = kind; Ticks = ticks; Detail = detail; }

        public static bool TryParse(byte[] data, out ActEvent act)
        {
            act = default;
            if (data == null || data.Length < 3) return false;
            act = new ActEvent(data[0], (ushort)(data[1] | data[2] << 8), WireReader.Utf8.GetString(data, 3, data.Length - 3));
            return true;
        }
    }

    /// <summary>`load`: u16 supply, u16 raw, the cases of freight in a vehicle's hold (docs/PROTOCOL.md).</summary>
    public readonly struct LoadEvent
    {
        public readonly ushort Supply, Raw;

        private LoadEvent(ushort supply, ushort raw) { Supply = supply; Raw = raw; }

        public static bool TryParse(byte[] data, out LoadEvent load)
        {
            load = default;
            if (data == null || data.Length < 4) return false;
            load = new LoadEvent((ushort)(data[0] | data[1] << 8), (ushort)(data[2] | data[3] << 8));
            return true;
        }
    }

    /// <summary>collider kinds.</summary>
    public static class ColliderKind
    {
        public const byte Box = 0;
        public const byte Sphere = 1;
        public const byte Tread = 2;
    }

    public static class Wire
    {
        /// <summary>Protocol version this client speaks (PROTOCOL.md v2).</summary>
        public const ushort VersionPhase2 = 2;

        /// <summary>Phase 29: item instances (inventory/equipped carry uid'd objects). What hello sends and hello_ack must echo.</summary>
        public const ushort VersionPhase29 = 3;

        /// <summary>Max WebSocket message size; a larger frame closes with 1009.</summary>
        public const int MaxMessageSize = 64 * 1024;
        /// <summary>Phase 33: what the server may send in one message (the defs payload outgrew 64 KiB).</summary>
        public const int MaxServerMessageSize = 256 * 1024;

        /// <summary>Bytes in one snapshot entity row. Fixed, and asserted on decode.</summary>
        public const int EntitySize = 54;

        /// <summary>Bytes in one collider row.</summary>
        public const int ColliderSize = 42;

        /// <summary>Splits a frame into its type and a reader over the payload.</summary>
        public static ushort ReadFrameType(byte[] frame, out WireReader payload)
        {
            if (frame == null || frame.Length < 2)
            {
                throw new WireException($"frame: need 2 bytes of type, have {frame?.Length ?? 0}");
            }
            ushort type = (ushort)(frame[0] | (frame[1] << 8));
            payload = new WireReader(frame, 2, frame.Length - 2);
            return type;
        }
    }

    // ---- C→S encoders ------------------------------------------------------

    public static class Encode
    {
        /// <summary>`hello`: u16 client_ver | u32 name_len | name | u32 token_len | token.</summary>
        public static byte[] Hello(string name, string token)
            => new WireWriter(64)
                .U16(Msg.Hello)
                .U16(Wire.VersionPhase29)
                .LengthPrefixedUtf8(name)
                .LengthPrefixedUtf8(token)
                .ToArray();

        /// <summary>
        /// `input`: f32 v[5] | u16 action_mask | u16 seq | u8 mode.
        ///
        /// The mode byte is LAST and optional — appended, not prepended, so
        /// every field kept the offset it has had since Phase 1 and a 24-byte
        /// payload still reads as mode 0. This client always writes the 25-byte
        /// form; the server accepts exactly 24 or exactly 25 and rejects
        /// anything else, because a wrong length is nearly always a field
        /// alignment bug rather than a longer message.
        /// </summary>
        public static byte[] Input(float moveX, float moveY,
                                   float lookX, float lookY, float lookZ,
                                   ushort actionMask, ushort seq, byte mode = 0)
            => new WireWriter(27)
                .U16(Msg.Input)
                .F32(moveX).F32(moveY)
                .F32(lookX).F32(lookY).F32(lookZ)
                .U16(actionMask).U16(seq).U8(mode)
                .ToArray();

        /// <summary>`ping`: u32 ts_ms. The server echoes it as `pong`.</summary>
        public static byte[] Ping(uint tsMs)
            => new WireWriter(6).U16(Msg.Ping).U32(tsMs).ToArray();

        /// <summary>
        /// `board`: u32 vehicle_id | u16 seat. An event, not command state:
        /// sent once per request, answered by a unicast `seat_result`
        /// (PROTOCOL "board / disembark").
        /// </summary>
        public static byte[] Board(uint vehicleId, ushort seat)
            => new WireWriter(8)
                .U16(Msg.Board).U32(vehicleId).U16(seat)
                .ToArray();

        /// <summary>`disembark`: no payload — the server knows the seat.</summary>
        public static byte[] Disembark()
            => new WireWriter(2).U16(Msg.Disembark).ToArray();

        /// <summary>`transfer_ready`: UTF-8 JSON. The place of that transfer is put up.</summary>
        public static byte[] TransferReady(string id)
            => new WireWriter(64)
                .U16(Msg.TransferReady)
                .Bytes(WireReader.Utf8.GetBytes(JsonConvert.SerializeObject(new { id })))
                .ToArray();

        /// <summary>`cmd`: u16 seq | u16 opcode | u32 data_len | UTF-8 JSON body.</summary>
        public static byte[] Cmd(ushort seq, ushort opcode, string json)
            => new WireWriter(32)
                .U16(Msg.Cmd).U16(seq).U16(opcode)
                .LengthPrefixedUtf8(json)
                .ToArray();

        /// <summary>
        /// `fire`: u16 seq | f32 dir[3]. `seq` is the input.seq in effect when
        /// the trigger was pulled — the server rewinds by how far back that
        /// input executed, so sending a stale or invented seq changes where the
        /// shot lands (PROTOCOL.md "fire"; GDD "Lag compensation").
        /// </summary>
        public static byte[] Fire(ushort seq, float dirX, float dirY, float dirZ)
            => new WireWriter(16)
                .U16(Msg.Fire).U16(seq)
                .F32(dirX).F32(dirY).F32(dirZ)
                .ToArray();
    }

    // ---- S→C decoded messages ---------------------------------------------

    public struct HelloAck
    {
        public ushort ServerVer;
        public ushort TickHz;
        public uint WorldSeed;
        public uint EntityId;
    }

    /// <summary>One snapshot row — PROTOCOL.md's 54-byte entity, exactly.</summary>
    public struct EntityRow
    {
        public uint Id;
        public float PosX, PosY, PosZ;
        public float QuatX, QuatY, QuatZ, QuatW;
        public float VelX, VelY, VelZ;
        public uint ParentId; // Phase 4; zero until then
        public ushort Seat;   // Phase 4; zero until then
        public ushort Health;
        public byte Flags;
        public sbyte PitchQ;

        public bool Grounded => (Flags & EntityFlags.Grounded) != 0;
        public bool Sprinting => (Flags & EntityFlags.Sprinting) != 0;
        public bool Dead => (Flags & EntityFlags.Dead) != 0;
        public bool Firing => (Flags & EntityFlags.Firing) != 0;
        public bool Space => (Flags & EntityFlags.Space) != 0;
        public bool Downed => (Flags & EntityFlags.Downed) != 0;
        /// <summary>Of a player only: down and past crawling; down and dragged by somebody.</summary>
        public bool Incap => Downed && (Flags & EntityFlags.Incap) != 0;
        public bool Held => Downed && (Flags & EntityFlags.Held) != 0;
        /// <summary>Of a player only: Sim.Move.</summary>
        public byte Move => EntityFlags.MoveOf(Flags);
        /// <summary>Of a ship only.</summary>
        public bool Cruising => (Flags & EntityFlags.Cruising) != 0;
        public bool Charging => (Flags & EntityFlags.Charging) != 0;

        /// <summary>
        /// View pitch in radians, un-quantising PROTOCOL's i8. Visual only —
        /// hit resolution never reads it, the server uses its own record of the
        /// shooter's aim.
        /// </summary>
        public float Pitch => PitchQ * ((float)Math.PI / 2f) / 127f;
    }

    public struct Snapshot
    {
        public uint Tick;
        public ushort AckSeq;
        public EntityRow[] Entities;
    }

    public struct Spawn
    {
        public uint EntityId;
        public ushort EntityType;
        public byte[] Data; // display name for a player; archetype id otherwise
        public string DataUtf8 => WireReader.Utf8.GetString(Data ?? Array.Empty<byte>());
    }

    public struct EventMsg
    {
        public uint EntityId;
        public ushort EventId;
        public byte[] Data;
    }

    /// <summary>
    /// A decoded `hit` event (0x0003): u32 shooter | f32 point[3] | u16 damage |
    /// u16 health_after | u8 flags (Phase 28, optional). A 20-byte payload — every
    /// hit that is not a player's hitscan shot, and any pre-Phase-28 server — reads
    /// as flags 0. Bit 0 of flags is a headshot. Phase 30: every hit carries
    /// flags; bit 1 armored, bit 2 stopped (pen &lt; class), bits 4-6 the zone.
    /// </summary>
    public struct HitEvent
    {
        public const byte FlagHeadshot = 0x01;
        public const byte FlagArmored = 0x02;
        public const byte FlagStopped = 0x04;
        /// <summary>Zones in bits 4-6: 0 unknown, then these.</summary>
        public static readonly string[] ZoneNames = { "", "head", "torso", "arms", "legs", "spread" };

        public uint Victim;
        public uint Shooter;
        public SpaceAdventure.Sim.Vec3 Point;
        public int Damage;
        public int HealthAfter;
        public byte Flags;

        public bool Headshot => (Flags & FlagHeadshot) != 0;
        public bool Armored => (Flags & FlagArmored) != 0;
        /// <summary>Armor stopped it (pen below class); armored and not stopped = penetrated.</summary>
        public bool Stopped => Armored && (Flags & FlagStopped) != 0;
        public string Zone { get { int z = (Flags >> 4) & 7; return z < ZoneNames.Length ? ZoneNames[z] : ""; } }

        /// <summary>False when the payload is shorter than the 20-byte base layout.</summary>
        public static bool TryParse(EventMsg ev, out HitEvent hit)
        {
            hit = default;
            if (ev.Data == null || ev.Data.Length < 20) return false;
            var r = new WireReader(ev.Data);
            hit.Victim = ev.EntityId;
            hit.Shooter = r.ReadU32();
            hit.Point = new SpaceAdventure.Sim.Vec3(r.ReadF32(), r.ReadF32(), r.ReadF32());
            hit.Damage = r.ReadU16();
            hit.HealthAfter = r.ReadU16();
            hit.Flags = r.Remaining > 0 ? r.ReadU8() : (byte)0;
            return true;
        }
    }

    /// <summary>
    /// Phase 31 `downed` event (0x0015), entity = the downed body, 11 bytes LE:
    /// u16 bleed_left_ticks | u16 bleed_max_ticks | u32 actor_id | u8 channel |
    /// u16 channel_ticks. bleed_max 0 = no longer downed (revived, or dead: the
    /// snapshot's dead flag says which). Ticks are 20 Hz.
    /// </summary>
    public struct DownedEvent
    {
        public const byte ChannelNone = 0, ChannelRevive = 1, ChannelExecute = 2;
        public const double TickSeconds = 0.05;

        public uint Body;
        public int BleedLeft;
        public int BleedMax;
        public uint Actor;
        public byte Channel;
        public int ChannelTicks;

        public bool Down => BleedMax > 0;

        public static bool TryParse(EventMsg ev, out DownedEvent d)
        {
            d = default;
            if (ev.Data == null || ev.Data.Length < 11) return false;
            var r = new WireReader(ev.Data);
            d.Body = ev.EntityId;
            d.BleedLeft = r.ReadU16();
            d.BleedMax = r.ReadU16();
            d.Actor = r.ReadU32();
            d.Channel = r.ReadU8();
            d.ChannelTicks = r.ReadU16();
            return true;
        }
    }

    /// <summary>
    /// A channel's end, as gather_end (0x000E, `node`) and craft_end (0x0012,
    /// `recipe`) carry it: JSON {node|recipe, reason, item, qty}. reason
    /// "done" is a finished unit (a craft keeps running if more are owed);
    /// anything else ends the channel. Fails soft: a body this client cannot
    /// read is a blank end, never a throw in the message loop.
    /// </summary>
    public sealed class ChannelEnd
    {
        public string Node = "";
        public string Recipe = "";
        public string Reason = "";
        public string Item = "";
        public int Qty;

        public static ChannelEnd Parse(byte[] data) =>
            Parse(data == null ? "" : WireReader.Utf8.GetString(data));

        public static ChannelEnd Parse(string json)
        {
            var e = new ChannelEnd();
            try
            {
                var o = Newtonsoft.Json.Linq.JObject.Parse(string.IsNullOrEmpty(json) ? "{}" : json);
                e.Node = o["node"]?.ToString() ?? "";
                e.Recipe = (string)o["recipe"] ?? "";
                e.Reason = (string)o["reason"] ?? "";
                e.Item = (string)o["item"] ?? "";
                e.Qty = (int?)o["qty"] ?? 0;
            }
            catch (Newtonsoft.Json.JsonException) { }
            catch (FormatException) { }
            catch (InvalidCastException) { }
            catch (ArgumentException) { }
            return e;
        }
    }

    /// <summary>
    /// The decoded `terrain` message. Named apart from Sim.TerrainField on
    /// purpose: this is the wire payload, that is the sampled field built from
    /// it, and the two live in assemblies a single file often references
    /// together.
    /// </summary>
    public struct TerrainMsg
    {
        public ushort FaceGrid;
        public float RadiusMin, RadiusMax;
        public ushort[] Radii; // 6 * FaceGrid * FaceGrid, face-major
    }

    public struct CmdResult
    {
        public ushort Seq;
        public ushort Opcode;
        public byte StatusCode;
        public string Body; // UTF-8 JSON
        public bool Ok => StatusCode == Status.Ok;
    }

    /// <summary>
    /// `seat_result` (Phase 4): the unicast answer to one board or disembark
    /// request. EntityId is the vehicle for board, the requester's own body
    /// for disembark. The authoritative occupancy change is what the next
    /// snapshot's parent_id/seat say — this only explains the refusal.
    /// </summary>
    public struct SeatResult
    {
        public const byte Granted = 0;
        public const byte Occupied = 1;
        public const byte OutOfRange = 2;
        public const byte Invalid = 3;
        /// <summary>Somebody else's controls in a safe zone, or a locked vehicle (docs/VEHICLES.md).</summary>
        public const byte Locked = 4;

        public uint EntityId;
        public ushort Seat;
        public byte Result;
        public bool Ok => Result == Granted;
    }

    /// <summary>
    /// `transfer`: where a crossing to another host stands (docs/SERVER-MESH.md
    /// "Wire"). Each field is there only in the phases that have it.
    /// </summary>
    public sealed class Transfer
    {
        public const string Approach = "approach";
        public const string Cancel = "cancel";
        public const string Hold = "hold";
        public const string Arrive = "arrive";
        public const string Refused = "refused";

        [JsonProperty("id")] public string Id;
        [JsonProperty("phase")] public string Phase;
        [JsonProperty("place")] public string Place;
        /// <summary>New position = turn·old + offset, x y z. Doubles: places lie far apart.</summary>
        [JsonProperty("offset")] public double[] Offset;
        /// <summary>x y z w; null: neither place turns.</summary>
        [JsonProperty("turn")] public double[] Turn;
        /// <summary>rad/s: new velocity = turn·old + spin × (position − the planet's middle).</summary>
        [JsonProperty("spin")] public double[] Spin;
        /// <summary>Entity ids of all that travelled, old to new.</summary>
        [JsonProperty("ids")] public Dictionary<uint, uint> Ids;
        [JsonProperty("reason")] public string Reason;
    }

    /// <summary>`queue`: where we stand in a line (docs/PLAYER-LIMITS.md "Wire").</summary>
    public sealed class Queue
    {
        public const string Game = "game";
        public const string OfPlace = "place";
        public const string Arrival = "arrival";

        [JsonProperty("for")] public string For;
        [JsonProperty("place")] public string Place;
        /// <summary>1 is next; 0: the waiting is over.</summary>
        [JsonProperty("position")] public int Position;
        [JsonProperty("of")] public int Of;
        /// <summary>The expected wait, 0 when nobody can say.</summary>
        [JsonProperty("seconds")] public int Seconds;
    }

    /// <summary>
    /// One piece of zone dressing (PROTOCOL `props`): a model id from
    /// art/manifest.json, where it stands, and how it is turned.
    ///
    /// Visual only. Props carry no collider and the sim never sees them, so a
    /// client that dropped this message entirely would still agree with the
    /// server about everything that can be walked into or shot.
    /// </summary>
    public struct Prop
    {
        public string Asset;
        public float PosX, PosY, PosZ;
        public float QuatX, QuatY, QuatZ, QuatW;
        public float Scale;
    }

    public struct Collider
    {
        public byte Kind;
        public float CenterX, CenterY, CenterZ;
        public float HalfX, HalfY, HalfZ; // sphere: HalfX is the radius
        public float QuatX, QuatY, QuatZ, QuatW;
    }

    // ---- S→C decoders ------------------------------------------------------

    public static class Decode
    {
        public static HelloAck HelloAck(WireReader r)
        {
            var h = new HelloAck
            {
                ServerVer = r.ReadU16("hello_ack server_ver"),
                TickHz = r.ReadU16("hello_ack tick_hz"),
                WorldSeed = r.ReadU32("hello_ack world_seed"),
                EntityId = r.ReadU32("hello_ack entity_id"),
            };
            r.ExpectEnd("hello_ack");
            return h;
        }

        public static Snapshot Snapshot(WireReader r)
        {
            var s = new Snapshot
            {
                Tick = r.ReadU32("snapshot tick"),
                AckSeq = r.ReadU16("snapshot ack_seq"),
            };
            int count = r.ReadU16("snapshot count");
            // Check the whole body up front. Sizing the array from a count the
            // payload cannot back is how a truncated frame becomes a
            // multi-megabyte allocation.
            int need = count * Wire.EntitySize;
            if (r.Remaining != need)
            {
                throw new WireException(
                    $"snapshot: {count} entities need {need} bytes, {r.Remaining} present");
            }
            var rows = new EntityRow[count];
            for (int i = 0; i < count; i++)
            {
                rows[i] = EntityRow(ref r);
            }
            s.Entities = rows;
            return s;
        }

        /// <summary>One exact row (54 bytes).</summary>
        internal static EntityRow EntityRow(ref WireReader r) => new EntityRow
        {
            Id = r.ReadU32("entity id"),
            PosX = r.ReadF32("pos.x"), PosY = r.ReadF32("pos.y"), PosZ = r.ReadF32("pos.z"),
            QuatX = r.ReadF32("quat.x"), QuatY = r.ReadF32("quat.y"),
            QuatZ = r.ReadF32("quat.z"), QuatW = r.ReadF32("quat.w"),
            VelX = r.ReadF32("vel.x"), VelY = r.ReadF32("vel.y"), VelZ = r.ReadF32("vel.z"),
            ParentId = r.ReadU32("parent_id"),
            Seat = r.ReadU16("seat"),
            Health = r.ReadU16("health"),
            Flags = r.ReadU8("flags"),
            PitchQ = r.ReadI8("pitch_q"),
        };

        public static Spawn Spawn(WireReader r)
        {
            uint id = r.ReadU32("spawn entity_id");
            ushort type = r.ReadU16("spawn entity_type");
            uint len = r.ReadU32("spawn data_len");
            if (len > (uint)r.Remaining)
            {
                throw new WireException($"spawn: data_len {len} exceeds {r.Remaining} remaining");
            }
            var sp = new Spawn { EntityId = id, EntityType = type, Data = r.ReadBytes((int)len, "spawn data") };
            r.ExpectEnd("spawn");
            return sp;
        }

        public static uint Despawn(WireReader r)
        {
            uint id = r.ReadU32("despawn entity_id");
            r.ExpectEnd("despawn");
            return id;
        }

        public static EventMsg Event(WireReader r)
        {
            uint id = r.ReadU32("event entity_id");
            ushort ev = r.ReadU16("event event_id");
            uint len = r.ReadU32("event data_len");
            if (len > (uint)r.Remaining)
            {
                throw new WireException($"event: data_len {len} exceeds {r.Remaining} remaining");
            }
            var e = new EventMsg { EntityId = id, EventId = ev, Data = r.ReadBytes((int)len, "event data") };
            r.ExpectEnd("event");
            return e;
        }

        public static uint Pong(WireReader r)
        {
            uint ts = r.ReadU32("pong ts_ms");
            r.ExpectEnd("pong");
            return ts;
        }

        public static TerrainMsg Terrain(WireReader r)
        {
            var t = new TerrainMsg
            {
                FaceGrid = r.ReadU16("terrain face_grid"),
                RadiusMin = r.ReadF32("terrain radius_min"),
                RadiusMax = r.ReadF32("terrain radius_max"),
            };
            int n = 6 * t.FaceGrid * t.FaceGrid;
            if (r.Remaining != n * 2)
            {
                throw new WireException(
                    $"terrain: face_grid {t.FaceGrid} needs {n * 2} bytes of radii, {r.Remaining} present");
            }
            var radii = new ushort[n];
            for (int i = 0; i < n; i++) radii[i] = r.ReadU16("radius");
            t.Radii = radii;
            return t;
        }

        public static CmdResult CmdResult(WireReader r)
        {
            var c = new CmdResult
            {
                Seq = r.ReadU16("cmd_result seq"),
                Opcode = r.ReadU16("cmd_result opcode"),
                StatusCode = r.ReadU8("cmd_result status"),
            };
            c.Body = r.ReadLengthPrefixedUtf8("cmd_result data");
            r.ExpectEnd("cmd_result");
            return c;
        }

        public static Defs Defs(WireReader r)
        {
            string json = r.ReadLengthPrefixedUtf8("defs data");
            r.ExpectEnd("defs");
            return SpaceAdventure.Net.Defs.Parse(json);
        }

        public static SeatResult SeatResult(WireReader r)
        {
            var s = new SeatResult
            {
                EntityId = r.ReadU32("seat_result entity_id"),
                Seat = r.ReadU16("seat_result seat"),
                Result = r.ReadU8("seat_result result"),
            };
            r.ExpectEnd("seat_result");
            return s;
        }

        /// <summary>`transfer`: UTF-8 JSON to the end of the frame.</summary>
        public static Transfer Transfer(WireReader r)
        {
            Transfer t;
            try
            {
                t = JsonConvert.DeserializeObject<Transfer>(r.ReadUtf8(r.Remaining, "transfer"));
            }
            catch (JsonException e)
            {
                throw new WireException($"transfer: {e.Message}");
            }
            if (t == null || string.IsNullOrEmpty(t.Phase)) throw new WireException("transfer: no phase");
            if (t.Phase == Net.Transfer.Arrive && (t.Offset == null || t.Offset.Length != 3 || t.Ids == null
                || t.Turn is { Length: not 4 } || t.Spin is { Length: not 3 } || (t.Turn == null) != (t.Spin == null)))
            {
                throw new WireException("transfer: an arrival without its offset or ids, or half a turn");
            }
            return t;
        }

        /// <summary>`queue`: UTF-8 JSON to the end of the frame.</summary>
        public static Queue Queue(WireReader r)
        {
            Queue q;
            try
            {
                q = JsonConvert.DeserializeObject<Queue>(r.ReadUtf8(r.Remaining, "queue"));
            }
            catch (JsonException e)
            {
                throw new WireException($"queue: {e.Message}");
            }
            if (q == null || string.IsNullOrEmpty(q.For)) throw new WireException("queue: for nothing");
            return q;
        }

        /// <summary>
        /// `place_data`: u16 type | that message's payload, for the place
        /// ahead. Returns the type, and in <paramref name="inner"/> a reader
        /// for the decoder of that type.
        /// </summary>
        public static ushort PlaceData(WireReader r, out WireReader inner)
        {
            ushort type = r.ReadU16("place_data type");
            inner = r;
            return type;
        }

        /// <summary>
        /// Decodes `props`. Variable-length rows, unlike colliders, so this
        /// cannot check the total size up front -- it walks the count and lets
        /// the reader's own bounds checks catch a truncated frame.
        /// </summary>
        public static Prop[] Props(WireReader r)
        {
            int count = r.ReadU16("props count");
            return PropRows(r, count);
        }

        /// <summary>The rows of `props` in a world file, which counts them in a u32.</summary>
        public static Prop[] PropRows(WireReader r)
        {
            int count = (int)r.ReadU32("props count"); // first: the reader is passed by value
            return PropRows(r, count);
        }

        private static Prop[] PropRows(WireReader r, int count)
        {
            var list = new Prop[count];
            for (int i = 0; i < count; i++)
            {
                list[i] = new Prop
                {
                    PosX = r.ReadF32("prop pos.x"),
                    PosY = r.ReadF32("prop pos.y"),
                    PosZ = r.ReadF32("prop pos.z"),
                    QuatX = r.ReadF32("prop quat.x"),
                    QuatY = r.ReadF32("prop quat.y"),
                    QuatZ = r.ReadF32("prop quat.z"),
                    QuatW = r.ReadF32("prop quat.w"),
                    Scale = r.ReadF32("prop scale"),
                    Asset = r.ReadU16Utf8("prop asset"),
                };
            }
            r.ExpectEnd("props");
            return list;
        }

        public static Collider[] Colliders(WireReader r)
        {
            int count = r.ReadU16("colliders count");
            return ColliderRows(r, count);
        }

        /// <summary>The rows of `colliders` in a world file, which counts them in a u32.</summary>
        public static Collider[] ColliderRows(WireReader r)
        {
            int count = (int)r.ReadU32("colliders count"); // first: the reader is passed by value
            return ColliderRows(r, count);
        }

        private static Collider[] ColliderRows(WireReader r, int count)
        {
            int need = count * Wire.ColliderSize;
            if (r.Remaining != need)
            {
                throw new WireException(
                    $"colliders: {count} rows need {need} bytes, {r.Remaining} present");
            }
            var list = new Collider[count];
            for (int i = 0; i < count; i++)
            {
                byte kind = r.ReadU8("collider kind");
                r.ReadU8("collider _pad"); // sent as 0, keeps the row 4-byte aligned
                list[i] = new Collider
                {
                    Kind = kind,
                    CenterX = r.ReadF32("center.x"), CenterY = r.ReadF32("center.y"), CenterZ = r.ReadF32("center.z"),
                    HalfX = r.ReadF32("half.x"), HalfY = r.ReadF32("half.y"), HalfZ = r.ReadF32("half.z"),
                    QuatX = r.ReadF32("quat.x"), QuatY = r.ReadF32("quat.y"),
                    QuatZ = r.ReadF32("quat.z"), QuatW = r.ReadF32("quat.w"),
                };
            }
            return list;
        }
    }
}
