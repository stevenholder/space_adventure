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
import { MSG, SEAT, OP, ACTION, TYPE_SHIP, encodeBoard, frame, norm3, len3, dot3, decodeWorn, EVENT } from './lib/wire.mjs'
import { play, until, flyAlong, sleep, sub, skyward, turnOf } from './lib/pilot.mjs'

const evidence = { checks: [], crossings: [] }
let fails = 0
const check = (name, ok, detail = '') => {
  evidence.checks.push({ name, ok: !!ok, detail })
  if (!ok) fails++
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`)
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
// docs/SOLAR-SYSTEM.md "Lights to carry": the pilot's lamp, as the watcher is told of it.
const lamps = new Map(), switched = []
watcher.onEvent = (e) => {
  if (e.eventId !== EVENT.WORN) return
  const w = decodeWorn(e.data)
  if (w.slot === 'lamp') { lamps.set(e.entityId, w.item); switched.push(w.item) }
}
const lit = () => [...watcher.spawns.values()].some((s) => s.data.split('\0')[0] === 'pilot' && lamps.get(s.entityId) === 'on')
const withLamp = (steer) => () => { const [v, mask] = steer(); return [v, mask | ACTION.LAMP] }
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
a.steer = withLamp(skyward(a))
await until(lit, 3000)
check('its lights are on for the watcher', lit(), switched.join())
await until(() => phase('arrive', 0), 60000)
await sleep(600)
check('approach, hold, arrive', a.phases.map((p) => p.phase).join() === 'approach,hold,arrive', a.phases.map((p) => p.phase + (p.reason ? ':' + p.reason : '')).join())
check('the new place came ahead: no ground', a.place.join() === 'colliders,props', a.place.join())
let r = crossed(0)
// docs/SOLAR-SYSTEM.md "A border that turns": out by how Haven stands, back by the opposite.
const haven = a.defs.system.find((p) => p.id === 'haven')
const turned = (c, n, way) => {
  const at = phase('arrive', n)
  if (!at) return { ok: false, detail: 'it did not arrive' }
  const was = turnOf(haven, c.clock() - (performance.now() - at.at) / 1000), q = at.turn ?? [0, 0, 0, 1]
  const off = 2 * Math.acos(Math.min(1, Math.abs(q[3] * was[3] + way * (q[0] * was[0] + q[1] * was[1] + q[2] * was[2])))) * 180 / Math.PI
  return { ok: off < 0.1 && !at.turn === !haven.day && !at.spin === !haven.day, detail: haven.day ? `${off.toFixed(3)} degrees off, spin ${at.spin}` : 'it stands still' }
}
check('both hosts tell the same time', Math.abs(a.clock() - watcher.clock()) < 0.3, `${(a.clock() - watcher.clock()).toFixed(3)} s apart`)
let t = turned(a, 0, 1)
check('it is turned as Haven is', t.ok, t.detail)
check('one flight: no step longer than the ship flies in a few ticks', r && r.largest_step_m < 20, JSON.stringify(r))
check('held for less than half a second', r && r.held_ms < 500)
check('still in the ship, in space', a.ship() && len3(a.ship().pos) > 2750, a.ship() && `${len3(a.ship().pos).toFixed(0)} m`)
check('nobody else is there', a.spawns.size === 2, `${a.spawns.size} entities told`)
check('the same bag', (await invOf(a)) === before && before)
const beyond = () => len3(watcher.ents.get(ship)?.pos ?? [0, 0, 0])
check('Haven still sees it, on the other side', watcher.spawns.has(ship) && await until(() => beyond() > 2860, 3000), `${beyond().toFixed(0)} m`)
check('with its lights on', lit() && !switched.includes(''), switched.join())

// ---- the line breaks in space --------------------------------------------
const last = a.ship().pos, first = { phases: a.phases, acks: a.acks }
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
t = turned(a, 0, -1)
check('and turned back', t.ok, t.detail)
r = crossed(0)
check('one flight back', r && r.largest_step_m < 20 && r.held_ms < 500, JSON.stringify(r))
check('the same bag again', (await invOf(a)) === before)
const seen = [...watcher.spawns.values()].filter((s) => s.data.endsWith('pilot') && s.entityType === TYPE_SHIP).map((s) => s.entityId)
check('to the watcher it was one ship all along', seen.join() === `${ship}` && beyond() < 2850, `${seen.join()} at ${beyond().toFixed(0)} m, was ${ship}`)
check('nobody put them on again after the new login', !lit(), switched.join())
check('one connection each time', a.hellos === 1 && a.closed === null && watcher.closed === null)

writeFileSync(new URL('./out/t53-crossing.json', import.meta.url), JSON.stringify({ ...evidence, overall: fails ? 'FAIL' : 'PASS' }, null, 1) + '\n')
console.log(`OVERALL: ${fails ? 'FAIL' : 'PASS'} (${evidence.checks.length} checks)`)
process.exit(fails ? 1 : 0)
