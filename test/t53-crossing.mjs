#!/usr/bin/env node
/**
 * One pilot flies from Haven to open space and back on ONE connection, through
 * a gateway and two sector hosts (docs/SERVER-MESH.md "A crossing"). The wire
 * only: the game's own client is not in it.
 *
 *   make harness-mesh ARGS="--gateway t53"
 *   make mesh-up; make mesh-forward &  SA_PORT=18300 node test/t53-crossing.mjs
 *
 * Needs guests, and SA_START with ship.v1.
 */
import { writeFileSync } from 'node:fs'
import { MSG, SEAT, OP, ACTION, TYPE_SHIP, PROTOCOL_VERSION, encodeInput, encodeBoard, encodeCmd, frame,
  decodeSnapshot, decodeSpawn, decodeSeatResult, decodeCmdResult, quatRotate, norm3, len3, dot3 } from './lib/wire.mjs'

const url = `ws://127.0.0.1:${process.env.SA_PORT ?? 18300}/ws`
const TRANSFER = 0x0015, READY = 0x0016, PLACE_DATA = 0x0017
const NAMES = { 0x000a: 'terrain', 0x0012: 'colliders', 0x0013: 'props' }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const sub = (a, b) => a.map((x, i) => x - b[i])
const add = (a, b) => a.map((x, i) => x + b[i])
const conj = (q) => [-q[0], -q[1], -q[2], q[3]]
const evidence = { checks: [], crossings: [] }
let fails = 0
const check = (name, ok, detail = '') => {
  evidence.checks.push({ name, ok: !!ok, detail })
  if (!ok) fails++
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`)
}

function hello (name, token) {
  const n = Buffer.from(name), t = Buffer.from(token), b = Buffer.alloc(10 + n.length + t.length)
  b.writeUInt16LE(PROTOCOL_VERSION, 0); b.writeUInt32LE(n.length, 2); n.copy(b, 6)
  b.writeUInt32LE(t.length, 6 + n.length); t.copy(b, 10 + n.length)
  return frame(MSG.HELLO, b)
}

/** A player that sends an input every tick; steer() says which. */
function play (name, token, query = '?mesh=1') {
  const ws = new WebSocket(url + query)
  ws.binaryType = 'arraybuffer'
  const c = { ws, hellos: 0, id: 0, ents: new Map(), spawns: new Map(), phases: [], place: [], results: new Map(), seats: [], seq: 0, cmds: 0,
    acks: [], path: [], closed: null, origin: [0, 0, 0], steer: () => [[0, 0, 0, 0], 0], mode: 0, tick: 0 }
  c.me = () => c.ents.get(c.id)
  c.ship = () => c.ents.get(c.me()?.parentId ?? 0)
  ws.addEventListener('open', () => ws.send(hello(name, token)))
  ws.addEventListener('close', (e) => { c.closed = e.code; clearInterval(c.timer) })
  ws.addEventListener('message', (ev) => {
    const b = Buffer.from(ev.data), typ = b.readUInt16LE(0), p = b.subarray(2)
    if (typ === MSG.HELLO_ACK) { c.hellos++; c.id = p.readUInt32LE(8) }
    if (typ === MSG.SPAWN) { const s = decodeSpawn(p); c.spawns.set(s.entityId, s) }
    if (typ === MSG.DESPAWN) c.spawns.delete(p.readUInt32LE(0))
    if (typ === MSG.SEAT_RESULT) c.seats.push(decodeSeatResult(p))
    if (typ === MSG.CMD_RESULT) { const r = decodeCmdResult(p); c.results.set(r.seq, r) }
    if (typ === PLACE_DATA) c.place.push(NAMES[p.readUInt16LE(0)])
    if (typ === TRANSFER) {
      const t = JSON.parse(p.toString())
      c.phases.push({ ...t, at: performance.now(), path: c.path.length })
      if (t.phase === 'arrive') {
        c.id = t.ids[c.id]; c.origin = sub(c.origin, t.offset); c.spawns.clear(); c.ents.clear()
        ws.send(frame(READY, Buffer.from(JSON.stringify({ id: t.id }))))
      }
    }
    if (typ === MSG.SNAPSHOT) {
      const s = decodeSnapshot(p)
      c.ents = new Map(s.entities.map((e) => [e.id, e])); c.acks.push(s.ackSeq); c.tick = s.tick
      if (c.ship()) c.path.push(add(c.ship().pos, c.origin)) // in the coordinates it began in
    }
  })
  c.timer = setInterval(() => {
    if (ws.readyState !== 1 || !c.me()) return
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
const until = async (f, ms = 10000) => { for (const end = Date.now() + ms; Date.now() < end; await sleep(20)) { const v = f(); if (v) return v } return null }

/** Turns the ship's nose along dir() and thrusts once it points there. */
const flyAlong = (c, dir, boost = true) => () => {
  const s = c.ship()
  if (!s) return [[0, 0, 0, 0], 0]
  const d = quatRotate(conj(s.quat), norm3(dir()))
  const turn = (x) => Math.max(-2, Math.min(2, 3 * x))
  return [[d[2] > 0.95 ? 1 : 0, 0, turn(Math.atan2(d[0], d[2])), turn(-Math.atan2(d[1], d[2]))], boost ? ACTION.BOOST : 0]
}

const run = Date.now()
const token = `t53-p-${run}`
let a = play('pilot', token)
await until(() => a.me())
const invOf = async (c) => { const r = await c.cmd(OP.INVENTORY); return r?.body && JSON.stringify(r.body.inventory) }

const mine = () => [...a.spawns.values()].filter((s) => s.entityType === TYPE_SHIP && s.data.endsWith('pilot')).map((s) => s.entityId)
const ship = await until(() => mine().pop())
check('the pilot has a ship at Haven', ship)
const near = () => len3(sub(a.ents.get(ship).pos, a.me().pos))
a.steer = () => {
  const p = a.me().pos, up = norm3(p), d = sub(a.ents.get(ship).pos, p), k = dot3(d, up)
  return [[0, near() > 5 ? 1 : 0, ...norm3(d.map((x, i) => x - k * up[i]))], ACTION.SPRINT]
}
if (!await until(() => near() <= 5, 20000)) console.log('  did not reach the ship:', near().toFixed(1), 'm', [a.me(), a.ents.get(ship)].map((e) => e.pos.map(Math.round).join()).join(' to '))
a.ws.send(frame(MSG.BOARD, encodeBoard(ship, 1)))
await until(() => a.seats.length)
check('and sits in it', a.seats[0]?.result === SEAT.GRANTED, `result ${a.seats[0]?.result}`)
if (a.seats[0]?.result !== SEAT.GRANTED) process.exit(1)
const watcher = play('watcher', `t53-w-${run}`) // after: its ship would stand in the way
await until(() => watcher.spawns.has(ship))
const before = await invOf(a)
await sleep(300)

const phase = (p, n) => a.phases.filter((x) => x.phase === p)[n]
const crossed = (n) => {
  const hold = phase('hold', n), at = phase('arrive', n)
  if (!hold || !at) return
  let step = 0
  for (let i = Math.max(1, at.path - 5); i < Math.min(a.path.length, at.path + 5); i++) step = Math.max(step, len3(sub(a.path[i], a.path[i - 1])))
  const r = { to: at.place, held_ms: +(at.at - hold.at).toFixed(1), largest_step_m: +step.toFixed(2) }
  evidence.crossings.push(r)
  return r
}

// ---- out -----------------------------------------------------------------
a.mode = 1
a.steer = flyAlong(a, () => a.ship().pos)
await until(() => phase('arrive', 0), 60000)
await sleep(600)
check('approach, hold, arrive', a.phases.map((p) => p.phase).join() === 'approach,hold,arrive', a.phases.map((p) => p.phase + (p.reason ? ':' + p.reason : '')).join())
check('the new place came ahead: no ground', a.place.join() === 'colliders,props', a.place.join())
let r = crossed(0)
check('one flight: no step longer than the ship flies in a few ticks', r && r.largest_step_m < 20, JSON.stringify(r))
check('held for less than half a second', r && r.held_ms < 500)
check('still in the ship, in space', a.ship() && len3(a.ship().pos) > 1400, a.ship() && `${len3(a.ship().pos).toFixed(0)} m`)
check('nobody else is there', a.spawns.size === 2, `${a.spawns.size} entities told`)
check('the same bag', (await invOf(a)) === before && before)
check('the ship is gone from Haven', await until(() => !watcher.spawns.has(ship), 2000))

// ---- the line breaks in space --------------------------------------------
const last = a.path.at(-1), first = { phases: a.phases, acks: a.acks }
const backwards = (acks) => acks.some((x, i) => i && ((x - acks[i - 1]) << 16 >> 16) < 0)
check('acknowledged inputs only rise', !backwards(first.acks))
a.steer = () => [[0, 0, 0, 0], 0]
a.ws.close(1000)
await until(() => a.closed !== null, 3000)
await sleep(500)
a = play('pilot', token)
await until(() => a.ship())
check('a new login finds the ship in space', a.ship() && len3(sub(a.ship().pos, last)) < 120, a.ship() && `${len3(sub(a.ship().pos, last)).toFixed(0)} m on`)

// ---- and back ------------------------------------------------------------
a.mode = 1
a.steer = flyAlong(a, () => a.ship().pos.map((x) => -x))
await until(() => phase('arrive', 0), 60000)
await sleep(600)
check('back to Haven the same way', a.phases.map((p) => p.phase).join() === 'approach,hold,arrive', a.phases.map((p) => p.phase + (p.reason ? ':' + p.reason : '')).join())
check('its ground came ahead', a.place.join() === 'terrain,colliders,props', a.place.join())
r = crossed(0)
check('one flight back', r && r.largest_step_m < 20 && r.held_ms < 500, JSON.stringify(r))
check('the same bag again', (await invOf(a)) === before)
check('the watcher sees the ship again', await until(() => [...watcher.spawns.values()].some((s) => s.data.endsWith('pilot') && s.entityType === TYPE_SHIP), 2000))
check('one connection each time', a.hellos === 1 && a.closed === null && watcher.closed === null)

writeFileSync(new URL('./out/t53-crossing.json', import.meta.url), JSON.stringify({ ...evidence, overall: fails ? 'FAIL' : 'PASS' }, null, 1) + '\n')
console.log(`OVERALL: ${fails ? 'FAIL' : 'PASS'} (${evidence.checks.length} checks)`)
process.exit(fails ? 1 : 0)
