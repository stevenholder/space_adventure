#!/usr/bin/env node
/**
 * `snapshot_delta` (#486, docs/PROTOCOL.md "Snapshots that carry only what
 * changed") on a live server: three players side by side, one with every row in
 * every snapshot and two with only what changed. Each tick must show both kinds
 * the same world, while somebody walks, turns, fires, leaves and comes back.
 *
 *   make harness ARGS="t64"
 */
import { MSG, SnapshotTable, ACTION, decodeSnapshot, len3 } from './lib/wire.mjs'
import { play, until, sub, still, sleep } from './lib/pilot.mjs'

const checks = []
const check = (name, ok, detail = '') => {
  checks.push(!!ok)
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`)
}
const run = Date.now()

/** Joins and keeps every snapshot by its tick. */
function watch (name, query) {
  const c = play(name, `t64-${name}-${run}`, query), table = new SnapshotTable()
  c.got = new Map(); c.kinds = new Set(); c.fulls = []; c.bytes = 0; c.missed = 0
  c.ws.addEventListener('message', (ev) => {
    const b = Buffer.from(ev.data), typ = b.readUInt16LE(0)
    if (typ !== MSG.SNAPSHOT && typ !== MSG.SNAPSHOT_DELTA) return
    const s = typ === MSG.SNAPSHOT ? decodeSnapshot(b.subarray(2)) : table.apply(b.subarray(2))
    c.kinds.add(typ); c.bytes += b.length
    if (s.full) c.fulls.push(s.tick)
    if (s.entities) c.got.set(s.tick, new Map(s.entities.map((e) => [e.id, e])))
    else c.missed++
  })
  return c
}

const plain = watch('Plain', '?mesh=1'), delta = watch('Delta', '?mesh=1&delta=1')
let mover = watch('Mover', '?mesh=1&delta=1')
await until(() => plain.me() && delta.me() && mover.me())
check('each gets the kind it asked for', plain.kinds.size === 1 && plain.kinds.has(MSG.SNAPSHOT) && delta.kinds.size === 1 && delta.kinds.has(MSG.SNAPSHOT_DELTA))
const from = delta.tick + 1, sent = [plain.bytes, delta.bytes], start = mover.me().pos

mover.steer = () => { const t = Date.now() / 900; return [[0, 1, Math.cos(t), 0.2, Math.sin(t)], ACTION.SPRINT] }
delta.steer = () => [[0, 1, 1, 0, 0.3], 0]
await sleep(4000)
const walked = len3(sub(mover.me().pos, start))
const gone = mover.id
mover.ws.close()
check('the one who left is gone for both', await until(() => !plain.ents.has(gone) && !delta.ents.has(gone), 40000))
mover = watch('Mover2', '?mesh=1&delta=1')
check('somebody new is there for both', await until(() => mover.me() && plain.ents.has(mover.id) && delta.ents.has(mover.id)))
mover.steer = () => [[0, 1, 0.4, 0, -1], ACTION.SPRINT]
await sleep(4000)
delta.steer = still
const to = Math.min(plain.tick, delta.tick)

let ticks = 0, rows = 0, off = 0, spin = 0, fast = 0, wrong = []
for (let t = from; t <= to; t++) {
  const a = plain.got.get(t), b = delta.got.get(t)
  if (!a || !b) continue
  ticks++
  if (a.size !== b.size) wrong.push(`tick ${t}: ${a.size} and ${b.size} rows`)
  for (const [id, e] of a) {
    const d = b.get(id)
    if (!d) { wrong.push(`tick ${t}: ${id} is missing`); continue }
    rows++
    off = Math.max(off, len3(sub(e.pos, d.pos)))
    fast = Math.max(fast, len3(sub(e.vel, d.vel)))
    const same = e.quat.reduce((s, q, i) => s + q * d.quat[i], 0) < 0 ? -1 : 1 // q and -q are one rotation
    spin = Math.max(spin, ...e.quat.map((q, i) => Math.abs(q - same * d.quat[i])))
    for (const k of ['parentId', 'seat', 'health', 'flags', 'pitchQ']) if (e[k] !== d[k]) wrong.push(`tick ${t}: ${id} ${k} ${e[k]} and ${d[k]}`)
    if (id === delta.id && len3(sub(e.pos, d.pos)) > 0) wrong.push(`tick ${t}: our own place is not exact`)
  }
}
check('the walker walked', walked > 3, `${walked.toFixed(1)} m`)
check('every tick shows both the same', ticks > 150 && !wrong.length, `${ticks} ticks, ${rows} rows${wrong.length ? `; ${wrong.length} wrong: ${wrong.slice(0, 3).join('; ')}` : ''}`)
check('places within 2 mm, speeds within 2 cm/s, turns within 0.0001', off < 0.002 && fast < 0.02 && spin < 1e-4, `${(off * 1000).toFixed(2)} mm, ${(fast * 100).toFixed(2)} cm/s, ${spin.toFixed(6)}`)
check('a full one first and every 5 s, and none was missed', delta.fulls.length >= 2 && delta.missed === 0 && delta.fulls.slice(2).every((t, i) => t - delta.fulls[i + 1] === 100), delta.fulls.join())
const [p, d] = [plain.bytes - sent[0], delta.bytes - sent[1]]
check('and it is less than a third of the bytes', d * 3 < p, `${p} and ${d}`)

const bad = checks.filter((ok) => !ok).length
console.log(`${bad ? 'FAILED' : 'OK'}: ${checks.length - bad} checks passed`)
process.exit(bad ? 1 : 0)
