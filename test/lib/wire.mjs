/**
 * Game wire codec — independent QA implementation of docs/PROTOCOL.md.
 *
 * frame = u16 type | payload, little-endian, one message per WS message.
 * This re-implements the contract from the spec (not from the product
 * source) so the harness is a third party.
 */

export const MSG = {
  HELLO: 0x0001,
  HELLO_ACK: 0x0002,
  INPUT: 0x0003,
  SNAPSHOT: 0x0004,
  SPAWN: 0x0005,
  DESPAWN: 0x0006,
  EVENT: 0x0007,
  PING: 0x0008,
  PONG: 0x0009,
  TERRAIN: 0x000a,
  BOARD: 0x000b,
  DISEMBARK: 0x000c,
  SEAT_RESULT: 0x000d,
  CMD: 0x000e,
  FIRE: 0x0011,
  CMD_RESULT: 0x000f,
  DEFS: 0x0010,
  // The crossing (docs/SERVER-MESH.md "Wire"), with ?mesh=1.
  TRANSFER: 0x0015,
  TRANSFER_READY: 0x0016,
  PLACE_DATA: 0x0017,
  QUEUE: 0x0018,
  SNAPSHOT_DELTA: 0x0019, // instead of SNAPSHOT, with ?delta=1
  WAR: 0x001b, // JSON, with ?war=1 (docs/FRONTIER-WAR.md)
  FREIGHT: 0x001c, // JSON, with ?freight=1 (docs/INTERPLANETARY.md)
}

// seat_result codes (docs/PROTOCOL.md "Constants").
export const SEAT = { GRANTED: 0, OCCUPIED: 1, OUT_OF_RANGE: 2, INVALID: 3, LOCKED: 4 }

// Must track the server: it closes 1002 on any other client_ver
// (docs/PROTOCOL.md "Versioning"). The harness still sends a token-less hello
// on purpose — that is the backward-compatible path, and it stays tested.
export const PROTOCOL_VERSION = 3
// AIM (Phase 28): aiming down sights — on foot half walk speed, sprint
// ignored, and the shot cone x the weapon's spread_ads.
export const ACTION = { SPRINT: 0x0001, JUMP: 0x0002, BOOST: 0x0004, AIM: 0x0008, CRUISE: 0x0010, ENGINES_OFF: 0x0020, CROUCH: 0x0040, ROLL: 0x0080, LAMP: 0x0100 }

// ---------------------------------------------------------------- encode
export function encodeHello(clientVer, name) {
  const nb = Buffer.from(name, 'utf8')
  const out = Buffer.alloc(2 + 4 + nb.length)
  out.writeUInt16LE(clientVer, 0)
  out.writeUInt32LE(nb.length, 2)
  nb.copy(out, 6)
  return out
}

/** input: f32 move_x | f32 move_y | f32 look_dir[3] | u16 action_mask | u16 seq (24 B) */
/**
 * `input` — 25 bytes: f32 v[5] | u16 action_mask | u16 seq | u8 mode.
 *
 * The mode byte is APPENDED, so every field above it sits where it has sat
 * since Phase 1 and the server still accepts a 24-byte payload as mode 0.
 * Several of the self-contained harnesses (t14, t18, t19) deliberately still
 * send 24 bytes: that keeps the compatibility path under live test instead of
 * only under a unit test.
 */
export function encodeInput(moveX, moveY, lookDir, actionMask, seq, mode = 0) {
  const out = Buffer.alloc(25)
  out.writeFloatLE(moveX, 0)
  out.writeFloatLE(moveY, 4)
  out.writeFloatLE(lookDir[0], 8)
  out.writeFloatLE(lookDir[1], 12)
  out.writeFloatLE(lookDir[2], 16)
  out.writeUInt16LE(actionMask & 0xffff, 20)
  out.writeUInt16LE(seq & 0xffff, 22)
  out.writeUInt8(mode & 0xff, 24)
  return out
}

/** Wrap payload into a game frame. */
/** board: u32 vehicle_id | u16 seat (docs/PROTOCOL.md 0x000B). */
export function encodeBoard(vehicleId, seat) {
  const out = Buffer.alloc(6)
  out.writeUInt32LE(vehicleId >>> 0, 0)
  out.writeUInt16LE(seat & 0xffff, 4)
  return out
}

/** disembark: no payload (0x000C). */
export function encodeDisembark() {
  return Buffer.alloc(0)
}

/** seat_result: u32 entity_id | u16 seat | u8 result (0x000D). */
export function decodeSeatResult(p) {
  if (p.length !== 7) throw new Error(`seat_result: ${p.length} bytes, want 7`)
  return { entityId: p.readUInt32LE(0), seat: p.readUInt16LE(4), result: p.readUInt8(6) }
}

export function frame(type, payload) {
  const out = Buffer.alloc(2 + payload.length)
  out.writeUInt16LE(type, 0)
  payload.copy(out, 2)
  return out
}

// ---------------------------------------------------------------- decode
export function decodeHelloAck(p) {
  if (p.length !== 12) throw new Error(`hello_ack: bad size ${p.length}`)
  return {
    serverVer: p.readUInt16LE(0),
    tickHz: p.readUInt16LE(2),
    worldSeed: p.readUInt32LE(4),
    entityId: p.readUInt32LE(8),
  }
}

export function decodeTerrain(p) {
  if (p.length < 10) throw new Error(`terrain: bad size ${p.length}`)
  const faceGrid = p.readUInt16LE(0)
  const radiusMin = p.readFloatLE(2)
  const radiusMax = p.readFloatLE(6)
  const want = 10 + 6 * faceGrid * faceGrid * 2
  if (p.length !== want) throw new Error(`terrain: size ${p.length} != ${want}`)
  const radii = new Uint16Array(6 * faceGrid * faceGrid)
  for (let i = 0; i < radii.length; i++) radii[i] = p.readUInt16LE(10 + 2 * i)
  return { faceGrid, radiusMin, radiusMax, radii, bytes: p.length }
}

/**
 * snapshot: u32 tick | u16 ack_seq | u16 count | entity × count
 * entity: u32 id | f32 pos[3] | f32 quat[4] | f32 vel[3] | u32 parent_id
 *         | u16 seat | u16 health | u8 flags | i8 pitch_q (54 B)
 */
const ENTITY_BYTES = 54

function readEntity(p, o) {
  return {
    id: p.readUInt32LE(o),
    pos: [p.readFloatLE(o + 4), p.readFloatLE(o + 8), p.readFloatLE(o + 12)],
    quat: [p.readFloatLE(o + 16), p.readFloatLE(o + 20), p.readFloatLE(o + 24), p.readFloatLE(o + 28)],
    vel: [p.readFloatLE(o + 32), p.readFloatLE(o + 36), p.readFloatLE(o + 40)],
    parentId: p.readUInt32LE(o + 44),
    seat: p.readUInt16LE(o + 48),
    health: p.readUInt16LE(o + 50),
    flags: p.readUInt8(o + 52),
    pitchQ: p.readInt8(o + 53),
  }
}

export function decodeSnapshot(p) {
  if (p.length < 8) throw new Error(`snapshot: bad size ${p.length}`)
  const tick = p.readUInt32LE(0)
  const ackSeq = p.readUInt16LE(4)
  const count = p.readUInt16LE(6)
  if (p.length !== 8 + ENTITY_BYTES * count) throw new Error(`snapshot: size ${p.length} != ${8 + ENTITY_BYTES * count}`)
  const entities = []
  for (let i = 0; i < count; i++) {
    const o = 8 + i * ENTITY_BYTES
    entities.push(readEntity(p, o))
  }
  return { tick, ackSeq, entities }
}

/**
 * snapshot_delta (#486, only with ?delta=1): our own exact rows, then the packed
 * rows that changed since the tick before. apply() returns the whole snapshot as
 * decodeSnapshot does, our rows first; without `entities` when the frame builds
 * on one we do not have.
 */
export class SnapshotTable {
  constructor() { this.rows = new Map(); this.tick = null }

  apply(p) {
    const s = { tick: p.readUInt32LE(0), ackSeq: p.readUInt16LE(4), full: p[6] === 1 }
    if (p[6] > 1) throw new Error(`snapshot_delta: kind ${p[6]}`)
    let o = 8
    const own = []
    for (let i = 0; i < p[7]; i++, o += ENTITY_BYTES) own.push(readEntity(p, o))
    if (s.full) this.rows.clear()
    else if (this.tick === null || s.tick !== this.tick + 1) { this.tick = null; return s }
    const u8 = () => p.readUInt8(o++)
    const u16 = () => (o += 2, p.readUInt16LE(o - 2))
    const u32 = () => (o += 4, p.readUInt32LE(o - 4))
    const i16 = () => (o += 2, p.readInt16LE(o - 2))
    const i24 = () => (o += 3, p.readIntLE(o - 3, 3))
    const f32 = () => (o += 4, p.readFloatLE(o - 4))
    const id = () => { let v = 0, m = 1, b; do { b = u8(); v += (b & 0x7f) * m; m *= 128 } while (b & 0x80); return v }
    const three = (f) => [f(), f(), f()]
    for (let n = u16(); n > 0; n--) this.rows.delete(id())
    for (let n = u16(); n > 0; n--) {
      const who = id(), mask = u8(), wide = mask & 128
      const e = { ...(this.rows.get(who) ?? { id: who, pos: [0, 0, 0], quat: [0, 0, 0, 0], vel: [0, 0, 0], parentId: 0, seat: 0, health: 0, flags: 0, pitchQ: 0 }) }
      if (mask & 1) e.pos = three(wide ? f32 : () => i24() / 512)
      if (mask & 2) {
        let bits = BigInt(u32()) | BigInt(u16()) << 32n
        e.quat = [0, 0, 0, 0]
        if (bits >> 47n) {
          const big = Number(bits >> 45n & 3n)
          let rest = 1
          for (let i = 0; i < 4; i++) {
            if (i === big) continue
            const c = (Number(bits & 0x7fffn) - 16383) / (Math.SQRT2 * 16383)
            bits >>= 15n
            e.quat[i] = c
            rest -= c * c
          }
          e.quat[big] = Math.sqrt(Math.max(rest, 0))
        }
      }
      if (mask & 4) e.vel = three(wide ? f32 : () => i16() / 64)
      if (mask & 8) { e.parentId = u32(); e.seat = u16() }
      if (mask & 16) e.health = u16()
      if (mask & 32) e.flags = u8()
      if (mask & 64) e.pitchQ = (u8() << 24) >> 24
      this.rows.set(who, e)
    }
    if (o !== p.length) throw new Error(`snapshot_delta: ${p.length - o} bytes left over`)
    this.tick = s.tick
    s.entities = [...own, ...[...this.rows.values()].filter((e) => !own.some((m) => m.id === e.id))]
    return s
  }
}

export function decodeSpawn(p) {
  if (p.length < 10) throw new Error(`spawn: bad size ${p.length}`)
  const entityId = p.readUInt32LE(0)
  const entityType = p.readUInt16LE(4)
  const dataLen = p.readUInt32LE(6)
  const data = p.slice(10, 10 + dataLen).toString('utf8')
  // A player row is `name`, or `name \0 body` for a body other than
  // char.player (GDD "Characters"); `data` stays the raw string.
  const nul = data.indexOf('\0')
  const name = nul < 0 ? data : data.slice(0, nul)
  const body = nul < 0 ? 'char.player' : data.slice(nul + 1)
  return { entityId, entityType, data, name, body }
}

// event (0x0007): u32 entity_id | u16 event_id | u32 data_len | bytes data.
export const EVENT = { SHOT_FIRED: 0x0002, HIT: 0x0003, DEATH: 0x0004, EQUIPPED: 0x0006, SKILL_XP: 0x000d, GATHER_END: 0x000e, WORN: 0x000f, CHAT: 0x0011, CRAFT_END: 0x0012, PICK_UP_END: 0x0013, GEAR: 0x0014, DOWNED: 0x0015, CHANNEL_END: 0x0016, VEHICLES: 0x0018, VEHICLE_TAKEN: 0x0019, VEHICLE_ALARM: 0x001a, FERRY: 0x001b, ACT: 0x001c, DRAG: 0x001d, LIFT: 0x001e, PORT: 0x001f, STANDING: 0x0020, LOAD: 0x0021, CLOCK: 0x0022 }
export function decodeEvent(p) {
  if (p.length < 10) throw new Error(`event: bad size ${p.length}`)
  const entityId = p.readUInt32LE(0)
  const eventId = p.readUInt16LE(4)
  const dataLen = p.readUInt32LE(6)
  return { entityId, eventId, data: p.slice(10, 10 + dataLen) }
}
// `act` (docs/MOVES.md "Shown actions"): u8 kind | u16 ticks | detail, UTF-8.
export const ACT = { STOP: 0, RELOAD: 1, THROW: 2, USE: 3, WORK: 4, REACH: 5, EMOTE: 6 }
export function decodeAct(data) {
  const b = Buffer.from(data)
  return { kind: b.readUInt8(0), ticks: b.readUInt16LE(1), detail: b.subarray(3).toString('utf8') }
}
// A `shot fired` event's data: f32 origin[3] | f32 dir[3] | f32 dist — the
// ray the SERVER resolved (rewound eye, post-spread direction).
export function decodeShotFired(data) {
  const b = Buffer.from(data.buffer ?? data, data.byteOffset ?? 0, data.length)
  const f = (i) => b.readFloatLE(i * 4)
  return { origin: [f(0), f(1), f(2)], dir: [f(3), f(4), f(5)], dist: f(6) }
}

// A `hit` event's data: u32 shooter | f32 point[3] | u16 damage |
// u16 health_after | u8 flags (Phase 28; bit 0 headshot). Phase 30: every
// hit carries flags; bit 1 armored, bit 2 stopped, bits 4-6 the zone
// (HIT_ZONES). A 20-byte form still reads as flags 0.
// Phase 31 `downed` event: u16 bleed_left | u16 bleed_max | u32 actor |
// u8 channel | u16 channel_ticks (ticks, 20 Hz). 0/0 = no longer downed.
export const CHANNEL = { NONE: 0, REVIVE: 1, EXECUTE: 2 }
export function decodeDowned(data) {
  const b = Buffer.from(data)
  return { left: b.readUInt16LE(0), max: b.readUInt16LE(2), actor: b.readUInt32LE(4), channel: b.readUInt8(8), channelTicks: b.readUInt16LE(9) }
}
// Snapshot entity flags (PROTOCOL "flags bits"); Phase 31 adds downed.
export const FLAG = { GROUNDED: 0x01, SPRINTING: 0x02, DEAD: 0x04, FIRING: 0x08, SPACE: 0x10, DOWNED: 0x20, INCAP: 0x10, HELD: 0x40, DRAGGING: 0x50,
  CRUISING: 0x40, CHARGING: 0x80, ENGINES_OFF: 0x02 /* of a ship only */ }
// A player's move (docs/MOVES.md): these bits of its row together, when it is not downed.
export const MOVE_MASK = 0xd0
export const MOVE = { CROUCHED: 0x40, ROLLING: 0x80, SLIDING: 0xc0, CLIMBING: 0x10 }

export const HIT_FLAG = { HEADSHOT: 0x01, ARMORED: 0x02, STOPPED: 0x04 }
export const HIT_ZONES = ['', 'head', 'torso', 'arms', 'legs', 'spread']
export function decodeHit(data) {
  const b = Buffer.from(data.buffer ?? data, data.byteOffset ?? 0, data.length)
  if (b.length < 20) throw new Error(`hit: bad size ${b.length}`)
  const flags = b.length > 20 ? b.readUInt8(20) : 0
  return {
    shooter: b.readUInt32LE(0),
    point: [b.readFloatLE(4), b.readFloatLE(8), b.readFloatLE(12)],
    damage: b.readUInt16LE(16),
    healthAfter: b.readUInt16LE(18),
    flags,
    headshot: (flags & HIT_FLAG.HEADSHOT) !== 0,
    armored: (flags & HIT_FLAG.ARMORED) !== 0,
    stopped: (flags & HIT_FLAG.STOPPED) !== 0,
    zone: HIT_ZONES[(flags >> 4) & 7] ?? '',
  }
}

// A `worn` event's data is `slot=item` (item empty when the slot cleared);
// slot `hair` since Phase 17, `skin` and `suit` since Phase 21.
// Phase 29: a skinned item is `slot=item NUL skin`; `item` stays the def id
// and `skin` is '' when there is none.
export function decodeWorn(data) {
  const s = Buffer.isBuffer(data) ? data.toString('utf8') : String(data)
  const i = s.indexOf('=')
  if (i < 0) return { slot: s, item: '', skin: '' }
  return { slot: s.slice(0, i), ...decodeLook(s.slice(i + 1)) }
}

// An `equipped` event's data (and a `worn` item) is a LOOK (Phase 29): the
// item id, or `item NUL skin` when the instance wears a skin. Phase 32: a
// gun with attachments fitted adds 0x01 + the attachment ids, comma-joined
// in slot order (optic, muzzle, underbarrel, magazine): `mods`.
export function decodeLook(data) {
  let s = Buffer.isBuffer(data) ? data.toString('utf8') : String(data)
  let mods = []
  const t = s.indexOf('\x01')
  if (t >= 0) { mods = s.slice(t + 1).split(',').filter(Boolean); s = s.slice(0, t) }
  const i = s.indexOf('\0')
  return i < 0 ? { item: s, skin: '', mods } : { item: s.slice(0, i), skin: s.slice(i + 1), mods }
}

// Phase 29 item instances: an inventory / chest / equipped entry is a stack
// `{item, qty}` or an instance `{item, qty: 1, uid, quality, dur, dur_max,
// maker, skin, mods}` (every field present; a weapon also carries `uses`, its
// shots/swings toward the next durability point, when non-zero — loop
// defaults 2026-12-20). The instances of `item` in a bag.
export const instancesOf = (inv, item) => (inv ?? []).filter(s => s.uid && (item == null || s.item === item))
// The instance fields that must survive every move, as one comparable string
// (`uses` is left out: firing changes it).
export const instanceKey = s => s ? JSON.stringify([s.uid, s.item, s.quality, s.dur, s.dur_max, s.maker, s.skin]) : 'none'
// Phase 32: a weapon's fitted attachments ride inside it (`mods`, each a
// whole instance + `slot`) with its `ammo` choice; this key covers them too.
export const kitKey = s => s ? JSON.stringify([instanceKey(s), s.ammo ?? '', (s.mods ?? []).map(m => [m.slot, instanceKey(m)])]) : 'none'
// The five quality bands (GDD "Item instances").
export const qualityTier = q => q <= 20 ? 'Crude' : q <= 40 ? 'Standard' : q <= 60 ? 'Fine' : q <= 80 ? 'Superior' : 'Masterwork'

// A `chat` event's data is `name` NUL `text` (Phase 20); split on the first NUL.
export function decodeChat(data) {
  const s = Buffer.isBuffer(data) ? data.toString('utf8') : String(data)
  const i = s.indexOf('\0')
  return i < 0 ? { name: s, text: '' } : { name: s.slice(0, i), text: s.slice(i + 1) }
}

// A `craft_end` event's data is JSON `{recipe, reason, item, qty}` (Phase 22):
// one per finished unit (`done`, item/qty what landed) or the channel's
// early end (the reason, item/qty the unit output that did NOT land).
export function decodeCraftEnd(data) {
  const o = JSON.parse(Buffer.isBuffer(data) ? data.toString('utf8') : Buffer.from(data).toString('utf8'))
  return { recipe: o.recipe, reason: o.reason, item: o.item, qty: o.qty }
}

// A `pick_up_end` event's data is JSON (Phase 23): `{structure, ok: true,
// inventory}` or `{structure, ok: false, reason}` — the end of the owner's
// 1.5 s pick-up channel.
export function decodePickUpEnd(data) {
  const o = JSON.parse(Buffer.isBuffer(data) ? data.toString('utf8') : Buffer.from(data).toString('utf8'))
  return { structure: o.structure, ok: o.ok === true, inventory: o.inventory ?? null, reason: o.reason ?? null }
}

// cmd (0x000E) opcodes — docs/PROTOCOL.md "Constants" (only those a harness here names).
export const OP = {
  INVENTORY: 0x0004, EQUIP: 0x0003, PARTY_INVITE: 0x0006, PARTY_RESPOND: 0x0007, PARTY_LEAVE: 0x0008,
  GATHER: 0x0010, GATHER_CANCEL: 0x0011, CRAFT: 0x0012, CHAT: 0x0016,
  SHOP_LIST: 0x0001,
  // Phase 23 placeable stations; Phase 24 `deliver` (a site's bill).
  PLACE: 0x0017, CHEST_PUT: 0x0018, CHEST_TAKE: 0x0019, DELIVER: 0x001a, PICK_UP: 0x001b,
  // Phase 29: shop verbs by name, and `drop` (bag -> loot 2 m ahead).
  VEHICLE_FETCH: 0x002a, VEHICLE_STORE: 0x002b, // docs/HANGARS.md
  VEHICLE_LOCK: 0x0024, VEHICLE_BREACH: 0x0025,
  SHOP_BUY: 0x0002, SHOP_SELL: 0x000f, SHOP_BUYBACK: 0x0014, DROP: 0x001c, LOOT: 0x0026, GRAB: 0x0027, LET_GO: 0x0028, EMOTE: 0x0029,
  // Phase 30: `repair` at a bench {uid, station}.
  REPAIR: 0x001d,
  // Phase 31: soft death.
  REVIVE: 0x001e, EXECUTE: 0x001f, GIVE_UP: 0x0020, MACHINE: 0x0021, USE: 0x0013,
  // Phase 32: fit/strip an attachment {weapon, slot, attach | strip}; the ammo type {weapon, type}.
  RELOAD: 0x0005, MOD: 0x0022, AMMO: 0x0023,
  // Factions (docs/FRONTIER-WAR.md): `pledge` {npc, join}.
  PLEDGE: 0x0030, FREIGHT: 0x0031, DRAW: 0x0032, RESPAWN_AT: 0x0033, FACTION_STORE: 0x0034,
}

// A `deliver` cmd_result body (Phase 24): `{bill:[{item,qty}...], pct,
// inventory}` — bill is what is still WANTED, every line (zeros included);
// pct is 0..100 by unit count. Takes the parsed body or the raw bytes/string.
export function decodeDeliverResult(body) {
  const o = typeof body === 'string' ? JSON.parse(body)
    : (Buffer.isBuffer(body) || body instanceof Uint8Array) ? JSON.parse(Buffer.from(body).toString('utf8')) : body
  return { bill: o?.bill ?? null, pct: o?.pct ?? null, inventory: o?.inventory ?? null }
}

// entity_type values a harness here names (docs/PROTOCOL.md "Constants").
export const TYPE_SHIP = 2
export const TYPE_NPC = 3
export const TYPE_VEHICLE = 5 // Phase 4 ground vehicle; Phase 24 an owned rover too
export const TYPE_NODE = 8
export const TYPE_STRUCTURE = 9 // Phase 23: spawn data = `<item id>\0<owner name>`; Phase 24: a `site.*` row's health = pct

/** cmd: u16 seq | u16 opcode | u32 data_len | bytes data (UTF-8 JSON; a string/Buffer is sent as is). */
export function encodeCmd(seq, opcode, body) {
  const d = Buffer.isBuffer(body) ? body : Buffer.from(typeof body === 'string' ? body : JSON.stringify(body), 'utf8')
  const out = Buffer.alloc(8 + d.length)
  out.writeUInt16LE(seq & 0xffff, 0)
  out.writeUInt16LE(opcode & 0xffff, 2)
  out.writeUInt32LE(d.length, 4)
  d.copy(out, 8)
  return out
}

/** cmd_result: u16 seq | u16 opcode | u8 status | u32 data_len | bytes data (UTF-8 JSON). */
export function decodeCmdResult(p) {
  if (p.length < 9) throw new Error(`cmd_result: bad size ${p.length}`)
  const dataLen = p.readUInt32LE(5)
  const raw = p.slice(9, 9 + dataLen).toString('utf8')
  return { seq: p.readUInt16LE(0), opcode: p.readUInt16LE(2), status: p.readUInt8(4), raw, body: raw ? JSON.parse(raw) : null }
}

export function decodeDespawn(p) {
  if (p.length !== 4) throw new Error(`despawn: bad size ${p.length}`)
  return { entityId: p.readUInt32LE(0) }
}

// ---------------------------------------------------------------- math
export function norm3(v) {
  const n = Math.hypot(v[0], v[1], v[2])
  return n < 1e-12 ? [0, 0, 0] : [v[0] / n, v[1] / n, v[2] / n]
}

export function len3(v) {
  return Math.hypot(v[0], v[1], v[2])
}

/** wraparound-safe seq comparison (PROTOCOL "seq"): int16(a-b) > 0 */
export function seqNewer(a, b) {
  let d = (a - b) & 0xffff
  if (d >= 0x8000) d -= 0x10000
  return d > 0
}

/** Quaternion helpers (x,y,z,w) — same math as the GDD wire frame. */
export function quatMul(a, b) {
  const [ax, ay, az, aw] = a
  const [bx, by, bz, bw] = b
  return [
    aw * bx + ax * bw + ay * bz - az * by,
    aw * by - ax * bz + ay * bw + az * bx,
    aw * bz + ax * by - ay * bx + az * bw,
    aw * bw - ax * bx - ay * by - az * bz,
  ]
}

export function quatRotate(q, v) {
  const [x, y, z, w] = q
  const [vx, vy, vz] = v
  // t = 2 cross(qv, v)
  const tx = 2 * (y * vz - z * vy)
  const ty = 2 * (z * vx - x * vz)
  const tz = 2 * (x * vy - y * vx)
  return [
    vx + w * tx + (y * tz - z * ty),
    vy + w * ty + (z * tx - x * tz),
    vz + w * tz + (x * ty - y * tx),
  ]
}

export function dot3(a, b) {
  return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

export function angleBetweenDeg(a, b) {
  const d = Math.max(-1, Math.min(1, dot3(a, b) / (len3(a) * len3(b))))
  return (Math.acos(d) * 180) / Math.PI
}
