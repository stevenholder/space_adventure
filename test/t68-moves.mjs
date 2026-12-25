#!/usr/bin/env node
/**
 * Crouch, slide, roll and climb (docs/MOVES.md, parts 4 and 5) on a live server, as another
 * player sees them: the speeds, the flags of the row, no sprint flag and no
 * shot where there should be none, a shot that passes over a crouched player
 * and hits a standing one, and a barrel climbed and stood on.
 *
 *   make harness ARGS="t68"
 */
import { MSG, OP, EVENT, ACTION, FLAG, MOVE, MOVE_MASK, frame, instancesOf, decodeEvent, norm3, len3, dot3 } from './lib/wire.mjs'
import { play, until, sub, add, walkTo, walkAround, sleep } from './lib/pilot.mjs'
import { campRoute, zones, zonePoint, arc } from './lib/world.mjs'

const checks = []
const check = (name, ok, detail = '') => {
  checks.push(!!ok)
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`)
}
const run = Date.now()
const mul = (v, k) => v.map((x) => x * k)
const flat = (v, up) => sub(v, mul(up, dot3(v, up)))
/** The direction at so many metres from the spawn, along the way to the camp: open ground. */
function at (metres) {
  const from = norm3(zones.spawn.dir), to = norm3(campRoute[10]), k = metres / arc(from, to)
  return norm3(add(mul(from, 1 - k), mul(to, k)))
}

/** A player that keeps every tick of one other player, and the events. */
function join (name) {
  const c = play(name, `t68-${name}-${run}`)
  c.log = []; c.events = []
  c.ws.addEventListener('message', (ev) => {
    const b = Buffer.from(ev.data)
    if (b.readUInt16LE(0) === MSG.EVENT) c.events.push(decodeEvent(b.subarray(2)))
    const e = c.watches && c.ents.get(c.watches.id)
    if (e && c.log.at(-1)?.tick !== c.tick) c.log.push({ tick: c.tick, pos: e.pos, flags: e.flags, move: e.flags & MOVE_MASK, speed: len3(flat(e.vel, norm3(e.pos))) })
  })
  return c
}
const go = async (c, metres, ms = 60000) => {
  const spot = () => mul(at(metres), len3(c.me().pos))
  c.steer = walkTo(c, spot, 1)
  const ok = await until(() => len3(flat(sub(spot(), c.me().pos), at(metres))) <= 1.2, ms)
  c.steer = () => [[0, 0, ...out(c)], 0]
  await sleep(300)
  return ok
}
/** Away from the spawn, over the ground. */
const out = (c) => norm3(flat(sub(at(300), at(0)), norm3(c.me().pos)))

const a = join('Ana'), b = join('Bo')
check('both join', await until(() => a.me() && b.me() && a.defs && b.defs))
a.watches = b
const gun = instancesOf((await a.cmd(OP.INVENTORY)).body.inventory, 'weapon.pulse')[0]
check('Ana takes a rifle in hand', (await a.cmd(OP.EQUIP, { slot: 'primary', uid: gun?.uid }))?.status === 0)
const gunB = instancesOf((await b.cmd(OP.INVENTORY)).body.inventory, 'weapon.pulse')[0]
check('Bo too', (await b.cmd(OP.EQUIP, { slot: 'primary', uid: gunB?.uid }))?.status === 0)
check('both walk out of the safe zone', (await Promise.all([go(a, 60), go(b, 66)])).every(Boolean))

/** Bo does this for so long; what Ana saw of it. */
async function seen (mask, ms, move = [0, 1]) {
  const from = a.log.length
  b.steer = () => [[...move, ...out(b)], mask]
  await sleep(ms)
  return a.log.slice(from)
}
const median = (xs) => [...xs].sort((x, y) => x - y)[xs.length >> 1]

// ---- crouched
const crouch = (await seen(ACTION.CROUCH | ACTION.SPRINT, 1500)).slice(15)
check('crouched he walks at 2.0 m/s', Math.abs(median(crouch.map((s) => s.speed)) - 2) < 0.05, `${median(crouch.map((s) => s.speed)).toFixed(2)} m/s`)
check('his row says crouched and not sprinting', crouch.every((s) => s.move === MOVE.CROUCHED && !(s.flags & FLAG.SPRINTING)))
const aimed = (await seen(ACTION.CROUCH | ACTION.AIM, 1000)).slice(12)
check('and 1.5 m/s while aiming', Math.abs(median(aimed.map((s) => s.speed)) - 1.5) < 0.05, `${median(aimed.map((s) => s.speed)).toFixed(2)} m/s`)
const up = (await seen(0, 500, [0, 0])).at(-1)
check('letting go stands him up', up.move === 0)

// ---- a slide out of a sprint
await seen(ACTION.SPRINT, 1200)
const slide = await seen(ACTION.SPRINT | ACTION.CROUCH, 1400)
const slid = slide.filter((s) => s.move === MOVE.SLIDING)
check('a sprint and crouch slide for 18 ticks', Math.abs(slid.length - 18) <= 1, `${slid.length} ticks`)
check('from 8 to 3 m/s', slid[0]?.speed > 7.6 && slid.at(-1)?.speed < 3.6, `${slid[0]?.speed.toFixed(1)} to ${slid.at(-1)?.speed.toFixed(1)} m/s`)
check('and leave him crouched', slide.at(-1).move === MOVE.CROUCHED)
await seen(0, 1200, [0, 0])

// ---- a roll, one press; the trigger does nothing in it
const shots = () => a.events.filter((e) => e.eventId === EVENT.SHOT_FIRED && e.entityId === b.id).length
const fire = (c, dir) => {
  const p = Buffer.alloc(14)
  p.writeUInt16LE(c.seq, 0); dir.forEach((x, i) => p.writeFloatLE(x, 2 + 4 * i))
  c.ws.send(frame(MSG.FIRE, p))
}
const from = a.log.length, before = shots()
let press = true
b.steer = () => { const m = press ? ACTION.ROLL : 0; press = false; return [[1, 0, ...out(b)], m] }
await until(() => (a.ents.get(b.id).flags & MOVE_MASK) === MOVE.ROLLING, 2000)
fire(b, out(b))
await sleep(300)
const inRoll = shots() - before
await sleep(900)
b.steer = () => [[0, 0, ...out(b)], 0]
const rolled = a.log.slice(from).filter((s) => s.move === MOVE.ROLLING)
const way = sub(rolled.at(-1)?.pos ?? [0, 0, 0], rolled[0]?.pos ?? [0, 0, 0])
check('one press rolls 14 ticks at 6.5 m/s', Math.abs(rolled.length - 14) <= 1 && Math.abs(median(rolled.map((s) => s.speed)) - 6.5) < 0.1, `${rolled.length} ticks, ${len3(way).toFixed(1)} m`)
check('sideways, as he pressed', Math.abs(dot3(norm3(way), out(b))) < 0.1)
check('no shot in a roll', inRoll === 0)
fire(b, out(b))
check('but one after it', await until(() => shots() > before, 2000))

// ---- over a crouched player, into a standing one
await Promise.all([go(a, 60), go(b, 66)])
/** Ana, 6 m away, aims level at a point this high over Bo's feet, and fires. */
async function shoot (high) {
  const dir = () => {
    const [p, q] = [a.me().pos, a.ents.get(b.id).pos]
    return norm3(sub(add(q, mul(norm3(q), high)), add(p, mul(norm3(p), 1.7))))
  }
  a.steer = () => [[0, 0, ...dir()], ACTION.AIM]
  await sleep(500)
  const n = a.events.length
  fire(a, dir())
  await sleep(500)
  const now = a.events.slice(n)
  return { fired: now.some((e) => e.eventId === EVENT.SHOT_FIRED && e.entityId === a.id), hit: now.some((e) => e.eventId === EVENT.HIT && e.entityId === b.id) }
}
b.steer = () => [[0, 0, ...out(b)], ACTION.CROUCH]
await sleep(400)
const over = await shoot(1.75), low = await shoot(0.9)
b.steer = () => [[0, 0, ...out(b)], 0]
await sleep(400)
const stands = await shoot(1.75)
check('a shot 1.75 m high passes over him crouched', over.fired && !over.hit, JSON.stringify(over))
check('one 0.9 m high hits him', low.fired && low.hit, JSON.stringify(low))
check('standing, 1.75 m hits him', stands.fired && stands.hit, JSON.stringify(stands))

// ---- a jump at the relay's barrel climbs it, and its top carries him
const relay = zonePoint(zones.relay), front = relay(-11, -2.5), barrel = relay(-8, -2.5)
b.steer = walkAround(b, () => front, 0.5)
check('Bo walks to the relay', await until(() => len3(flat(sub(front, b.me().pos), norm3(front))) < 0.7, 90000))
const to = () => norm3(flat(sub(barrel, b.me().pos), norm3(b.me().pos)))
const bo = (go, mask = 0) => { b.steer = () => [[0, go, ...to()], mask] }
bo(1)   // up to it, and against it
await sleep(1500)
const ground = len3(b.me().pos), rose = (s) => len3(s.pos) - ground
const start = a.log.length
bo(1, ACTION.JUMP)
await until(() => (a.ents.get(b.id).flags & MOVE_MASK) === MOVE.CLIMBING, 2000)
bo(0)
await sleep(1500)
const all = a.log.slice(start), climbed = all.filter((s) => s.move === MOVE.CLIMBING)
check('a jump at a barrel climbs it', Math.abs(climbed.length - 13) <= 1, `${climbed.length} ticks seen`)
check('he stands on it, 0.95 m up', all.slice(-10).every((s) => Math.abs(rose(s) - 0.95) < 0.15 && s.flags & FLAG.GROUNDED && s.move === 0), `${rose(all.at(-1)).toFixed(2)} m`)
b.steer = () => [[0, 1, ...norm3(flat(sub(barrel, front), norm3(barrel)))], 0]
await sleep(1000)
check('and walks off it to the ground', a.log.at(-1).flags & FLAG.GROUNDED && rose(a.log.at(-1)) < 0.5, `${rose(a.log.at(-1)).toFixed(2)} m`)

for (const c of [a, b]) c.ws.close()
console.log(checks.every(Boolean) ? `OVERALL: PASS (${checks.length} checks)` : 'OVERALL: FAIL')
process.exit(checks.every(Boolean) ? 0 : 1)
