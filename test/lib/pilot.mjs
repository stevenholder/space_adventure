/**
 * A player on the bare wire that walks, boards, and flies between places
 * (docs/SERVER-MESH.md "A crossing"): t53, t55, t56, t58 and t59.
 */
import { MSG, OP, EVENT, ACTION, SEAT, decodeEvent, PROTOCOL_VERSION, encodeInput, encodeBoard, encodeCmd, frame,
  decodeSnapshot, SnapshotTable, decodeSpawn, decodeSeatResult, decodeCmdResult, quatRotate, quatMul, norm3, len3, dot3, TYPE_SHIP } from './wire.mjs'

const url = `ws://127.0.0.1:${process.env.SA_PORT ?? 18300}/ws`
const NAMES = { 0x000a: 'terrain', 0x0012: 'colliders', 0x0013: 'props' }
export const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
export const sub = (a, b) => a.map((x, i) => x - b[i])
export const add = (a, b) => a.map((x, i) => x + b[i])
const conj = (q) => [-q[0], -q[1], -q[2], q[3]]

/** From the axes of a place of `defs` to the system's, t in the servers' Unix seconds (docs/SOLAR-SYSTEM.md). */
export function turnOf (place, t) {
  if (!place?.day) return [0, 0, 0, 1]
  const n = t / place.day.length, half = Math.PI * (n - Math.floor(n))
  return [...place.day.pole.map((x) => x * Math.sin(half)), Math.cos(half)]
}

function hello (name, token) {
  const n = Buffer.from(name), t = Buffer.from(token), b = Buffer.alloc(10 + n.length + t.length)
  b.writeUInt16LE(PROTOCOL_VERSION, 0); b.writeUInt32LE(n.length, 2); n.copy(b, 6)
  b.writeUInt32LE(t.length, 6 + n.length); t.copy(b, 10 + n.length)
  return frame(MSG.HELLO, b)
}

/** A player that sends an input every tick; steer() says which. */
export function play (name, token, query = '?mesh=1&delta=1') {
  const ws = new WebSocket(url + query)
  ws.binaryType = 'arraybuffer'
  const table = new SnapshotTable()
  const c = { ws, hellos: 0, id: 0, ents: new Map(), spawns: new Map(), phases: [], ferries: {}, place: [], party: [], accepts: false, results: new Map(), seats: [], seq: 0, cmds: 0,
    acks: [], vehicles: null, taken: [], alarms: [], ends: [], queues: [], lifts: [], ports: [], chat: [], pongs: 0, defs: null, path: [], closed: null, back: { turn: [0, 0, 0, 1], offset: [0, 0, 0] }, told: null, steer: () => [[0, 0, 0, 0], 0], mode: 0, tick: 0, waited: 0 }
  c.me = () => c.ents.get(c.id)
  c.ship = () => c.ents.get(c.me()?.parentId ?? 0)
  c.clock = () => c.told.at + (performance.now() - c.told.when) / 1000 // the servers' time
  ws.addEventListener('open', () => ws.send(hello(name, token)))
  ws.addEventListener('close', (e) => { c.closed = e.code; clearInterval(c.timer) })
  ws.addEventListener('message', (ev) => {
    const b = Buffer.from(ev.data), typ = b.readUInt16LE(0), p = b.subarray(2)
    if (typ === MSG.HELLO_ACK) { c.hellos++; c.id = p.readUInt32LE(8) }
    if (typ === MSG.DEFS) c.defs = JSON.parse(p.subarray(4, 4 + p.readUInt32LE(0)).toString())
    if (typ === MSG.SPAWN) { const s = decodeSpawn(p); c.spawns.set(s.entityId, s) }
    if (typ === MSG.DESPAWN) c.spawns.delete(p.readUInt32LE(0))
    if (typ === MSG.SEAT_RESULT) c.seats.push(decodeSeatResult(p))
    if (typ === MSG.CMD_RESULT) { const r = decodeCmdResult(p); c.results.set(r.seq, r) }
    if (typ === MSG.WAR) c.onWar?.(JSON.parse(p.toString()))
    if (typ === MSG.FREIGHT) c.onFreight?.(JSON.parse(p.toString()))
    if (typ === MSG.QUEUE) c.queues.push(JSON.parse(p.toString()))
    if (typ === MSG.PONG) c.pongs++
    if (typ === MSG.EVENT && decodeEvent(p).eventId === EVENT.CHAT) c.chat.push([decodeEvent(p).entityId, ...Buffer.from(decodeEvent(p).data).toString().split('\0')])
    if (typ === MSG.PLACE_DATA) c.place.push(NAMES[p.readUInt16LE(0)])
    if (typ === MSG.TRANSFER) {
      const t = JSON.parse(p.toString())
      c.phases.push({ ...t, at: performance.now(), path: c.path.length })
      if (t.phase === 'arrive') {
        c.id = t.ids[c.id]; c.spawns.clear(); c.ents.clear()
        const turn = quatMul(c.back.turn, conj(t.turn ?? [0, 0, 0, 1])) // here to there undone, then as before
        c.back = { turn, offset: sub(c.back.offset, quatRotate(turn, t.offset)) }
        ws.send(frame(MSG.TRANSFER_READY, Buffer.from(JSON.stringify({ id: t.id }))))
      }
    }
    if (typ === MSG.EVENT) {
      const e = decodeEvent(p)
      c.onEvent?.(e)
      if (e.eventId === EVENT.CLOCK) c.told = { ...JSON.parse(Buffer.from(e.data).toString()), when: performance.now() }
      if (e.eventId === 0x0009) c.party = JSON.parse(Buffer.from(e.data).toString()).members
      if (e.eventId === EVENT.VEHICLES) c.vehicles = JSON.parse(Buffer.from(e.data).toString())
      if (e.eventId === EVENT.VEHICLE_ALARM) c.alarms.push(JSON.parse(Buffer.from(e.data).toString()))
      if (e.eventId === EVENT.CHANNEL_END) c.ends.push(JSON.parse(Buffer.from(e.data).toString()))
      if (e.eventId === EVENT.VEHICLE_TAKEN) c.taken.push(JSON.parse(Buffer.from(e.data).toString()))
      if (e.eventId === EVENT.LIFT) c.lifts.push({ entity: e.entityId, at: performance.now(), ...JSON.parse(Buffer.from(e.data).toString()) })
      if (e.eventId === EVENT.PORT) c.ports.push(JSON.parse(Buffer.from(e.data).toString()))
      if (e.eventId === EVENT.FERRY) { // one for each line; c.ferry is the station's
        const note = JSON.parse(Buffer.from(e.data).toString())
        c.ferries[note.line] = note
        if (note.line === 'station') c.ferry = note
      }
      if (e.eventId === 0x000B && c.accepts) c.cmd(OP.PARTY_RESPOND, { accept: true })
    }
    if (typ === MSG.SNAPSHOT || typ === MSG.SNAPSHOT_DELTA) {
      const s = typ === MSG.SNAPSHOT ? decodeSnapshot(p) : table.apply(p)
      if (!s.entities) return // it builds on one we do not have
      c.ents = new Map(s.entities.map((e) => [e.id, e])); c.acks.push(s.ackSeq); c.tick = s.tick
      if (c.ship()) c.path.push(add(quatRotate(c.back.turn, c.ship().pos), c.back.offset)) // in the coordinates it began in
    }
  })
  c.timer = setInterval(() => {
    if (ws.readyState !== 1) return
    if (!c.me()) { // it may stand in the login line: a silent connection is dropped
      if (c.waited++ % 20 === 0) ws.send(frame(MSG.PING, Buffer.alloc(4)))
      return
    }
    const [v, mask] = c.steer()
    c.seq = (c.seq + 1) & 0xffff
    ws.send(frame(MSG.INPUT, encodeInput(v[0], v[1], [v[2], v[3], v[4] ?? 0], mask, c.seq, c.mode)))
  }, 50)
  c.cmd = async (op, body = {}) => {
    const seq = ++c.cmds
    ws.send(frame(MSG.CMD, encodeCmd(seq, op, JSON.stringify(body))))
    return until(() => c.results.get(seq), 3000)
  }
  return c
}
export const until = async (f, ms = 10000) => { for (const end = Date.now() + ms; Date.now() < end; await sleep(20)) { const v = await f(); if (v) return v } return null }

/** Turns the ship's nose along dir() and thrusts once it points there. */
export const flyAlong = (c, dir, boost = true) => () => {
  const s = c.ship()
  if (!s) return [[0, 0, 0, 0], 0]
  const d = quatRotate(conj(s.quat), norm3(dir()))
  const turn = (x) => Math.max(-2, Math.min(2, 3 * x))
  return [[d[2] > 0.95 ? 1 : 0, 0, turn(Math.atan2(d[0], d[2])), turn(-Math.atan2(d[1], d[2]))], boost ? ACTION.BOOST : 0]
}

/** Up from the port and out, round Haven Station, which hangs over it. */
export const climb = (p) => len3(p) < 2650 ? add(norm3(p), [0.4, 0, 0.45]) : p
export const skyward = (c) => flyAlong(c, () => climb(c.ship().pos))

/** The same with the cruise drive's key on. */
export const cruiseAlong = (c, dir) => () => { const [v, mask] = flyAlong(c, dir)(); return [v, mask | ACTION.CRUISE] }

/** Flies with the velocity want(); without thrust the nose rests along it, or along rest. */
export const flyAt = (c, want, rest) => () => {
  const s = c.ship()
  if (!s) return [[0, 0, 0, 0], 0]
  const w = want(), missing = sub(w, s.vel), hold = len3(missing) < 1
  const [v, mask] = flyAlong(c, () => !hold ? missing : len3(w) > 1 ? w : rest, len3(w) > 40)()
  if (hold) v[0] = 0
  return [v, mask]
}

/** The same steering, rolled until the ship's top is up. */
export const levelled = (c, steer) => () => {
  const [v, mask] = steer(), s = c.ship()
  if (!s) return [v, mask]
  const up = quatRotate(conj(s.quat), norm3(s.pos))
  v[1] = Math.max(-1, Math.min(1, 1.5 * Math.atan2(-up[0], up[1])))
  return [v, mask]
}

/** Walks to at() and stops within near metres. */
export const walkTo = (c, at, near = 1) => () => {
  const p = c.me().pos, up = norm3(p), d = sub(at(), p), k = dot3(d, up), flat = d.map((x, i) => x - k * up[i])
  return [[0, len3(flat) > near ? 1 : 0, ...norm3(flat)], ACTION.SPRINT]
}

/** The same, along whatever stands in the way: a longer way each time, on the other side. */
export function walkAround (c, at, near = 1) {
  const walk = walkTo(c, at, near)
  let left = 0, side = 1, long = 20, stuck = 0
  return () => {
    const [v, mask] = walk()
    stuck = left <= 0 && len3(c.me().vel) < 1.5 ? stuck + 1 : 0
    if (stuck > 8) { left = long; long *= 1.7; side = -side; stuck = 0 }
    if (left-- > 0) { v[0] = side; v[1] = 0.2 }
    return [v, mask]
  }
}

/** The ships of the player called name that c knows. */
export const shipsOf = (c, name) => [...c.spawns.values()].filter((s) => s.entityType === TYPE_SHIP && s.data.split('\0')[1] === name).map((s) => s.entityId)

const GROUNDED = 1
/** On foot: stands. In a pilot's seat: engines off, it falls or drifts. */
export const still = () => [[0, 0, 0, 0], ACTION.ENGINES_OFF]

/** Walks to a ship and takes its stick, or another seat. False: could not. */
export async function boardShip (c, ship, seat = 1) {
  const near = () => len3(sub(c.ents.get(ship).pos, c.me().pos))
  c.steer = walkAround(c, () => c.ents.get(ship).pos, 5)
  await until(() => near() <= 5, 40000)
  const n = c.seats.length
  c.ws.send(frame(MSG.BOARD, encodeBoard(ship, seat)))
  await until(() => c.seats.length > n)
  c.steer = still
  c.mode = 1
  return c.seats[n]?.result === 0 && !!await until(() => c.ship(), 2000)
}

/** The owner opens the ship to everybody, and it does not lock itself. */
export const unlock = async (c, ship) => (await c.cmd(OP.VEHICLE_LOCK, { vehicle: ship, locked: false, auto: false }))?.status === 0

/** From open space onto the station's pad i. False: not down there. */
export async function land (c, station, i) {
  const at = (x, y, z) => add(station.pos, [x, y, z]), x = station.pads[i][0]
  const to = (goal, most, there, ms) => {
    c.steer = levelled(c, flyAt(c, () => { const d = sub(goal, c.ship().pos), l = len3(d), v = Math.min(most, 1 + Math.sqrt(4 * l)); return d.map((k) => k / l * v) }, [0, 0, -1]))
    return until(() => c.ship() && there(sub(c.ship().pos, goal)), ms)
  }
  await to(at(x * 4, 40, 700), 78, (d) => len3(d) < 40, 90000)
  await to(at(x, 6, 110), 30, (d) => len3(d) < 6, 60000)
  // Level, and straight at a point behind the mouth: a ship on its side, or one
  // that still sinks when the engine stops, hits the edge of the floor.
  await to(at(x, 6, 10), 7, (d) => d[2] < 26, 60000)
  c.steer = still // engine off: it sails through the field and sets itself down
  return !!await until(() => c.ship().flags & GROUNDED && len3(c.ship().vel) < 0.05, 15000)
}

/** Out of the seat. */
export async function stepOut (c) {
  const n = c.seats.length
  c.mode = 0
  c.ws.send(frame(MSG.DISEMBARK, Buffer.alloc(0)))
  await until(() => c.seats.length > n)
  return c.seats[n]?.result === SEAT.GRANTED && !!await until(() => c.me().parentId === 0, 2000)
}
