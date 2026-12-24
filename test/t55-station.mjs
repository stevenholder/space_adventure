#!/usr/bin/env node
/**
 * Two pilots fly from Haven to the station, land, step out and see each other;
 * one loses the line and is there again; the other flies home
 * (docs/SERVER-MESH.md "The station"). The wire only; t54 docks the real client.
 *
 *   make harness-mesh ARGS="--gateway t55"
 *   make mesh-up; make mesh-forward &  SA_PORT=18300 node test/t55-station.mjs
 *
 * Needs guests, and SA_START with ship.v1.
 */
import { readFileSync, writeFileSync } from 'node:fs'
import { MSG, OP, ACTION, SEAT, frame, len3, quatRotate } from './lib/wire.mjs'
import { play, until, sleep, sub, add, flyAlong, flyAt, walkTo, shipsOf, boardShip } from './lib/pilot.mjs'

const station = JSON.parse(readFileSync(new URL('../server/data/haven/system.json', import.meta.url))).places.find((p) => p.station).station
const at = (x, y, z) => add(station.pos, [x, y, z])
const checks = []
const check = (name, ok, detail = '') => {
  checks.push({ name, ok: !!ok, detail })
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`)
}
const run = Date.now()
const GROUNDED = 1
const still = () => [[0, 0, 0, 0], 0]
const inv = async (c) => JSON.stringify((await c.cmd(OP.INVENTORY))?.body?.inventory)
const phases = (c) => c.phases.map((p) => p.phase + (p.reason ? ':' + p.reason : '')).join()

/** Joins, takes the ship and leaves Haven. */
async function launch (name) {
  const c = play(name, `t55-${name}-${run}`)
  await until(() => c.me() && shipsOf(c, name).length)
  c.bag = await inv(c)
  check(`${name} sits in a ship`, await boardShip(c, shipsOf(c, name).pop()), `seat result ${c.seats.at(-1)?.result}`)
  c.steer = flyAlong(c, () => c.ship().pos)
  await until(() => c.ship() && len3(c.ship().pos) > 1610, 20000)
  return c
}

/** To the station's pad i, down, and out of the seat. */
async function dock (c, name, i) {
  await until(() => c.phases.some((p) => p.phase === 'arrive'), 60000)
  const x = station.pads[i][0]
  const to = async (goal, near, most, ms) => {
    c.steer = flyAt(c, () => { const d = sub(goal, c.ship().pos), l = len3(d), v = Math.min(most, 1 + Math.sqrt(4 * l)); return d.map((k) => k / l * v) }, [0, 0, -1])
    return until(() => c.ship() && len3(sub(goal, c.ship().pos)) < near, ms)
  }
  await to(at(x * 4, 40, 700), 40, 78, 90000)
  await to(at(x, 6, 110), 6, 30, 60000)
  await to(at(x, 5, 34), 3, 7, 60000)
  c.steer = still // engine off: it sails through the field and sets itself down
  const down = await until(() => c.ship().flags & GROUNDED && len3(c.ship().vel) < 0.05, 15000)
  check(`${name} lands on the deck, upright`, down && Math.abs(c.ship().pos[1] - station.pos[1]) < 0.05 && quatRotate(c.ship().quat, [0, 1, 0])[1] > 0.99,
    sub(c.ship().pos, station.pos).map((v) => v.toFixed(2)).join())
  c.dockedShip = c.me().parentId
  const n = c.seats.length
  c.mode = 0
  c.ws.send(frame(MSG.DISEMBARK, Buffer.alloc(0)))
  await until(() => c.seats.length > n)
  check(`${name} steps out`, c.seats[n]?.result === SEAT.GRANTED && await until(() => c.me().parentId === 0, 2000))
}

const a = await launch('ada')
const b0 = launch('bo') // once the first ship is out of the way
const [, bo] = await Promise.all([dock(a, 'ada', 0), b0.then((c) => dock(c, 'bo', 2).then(() => c))])
let b = bo
if (checks.some((c) => !c.ok)) { console.log('OVERALL: FAIL'); process.exit(1) }

// ---- on the deck -----------------------------------------------------------
const feet = (c) => sub(c.me().pos, station.pos)
a.steer = walkTo(a, () => at(-2, 0, -14)); b.steer = walkTo(b, () => at(2, 0, -14))
await until(() => len3(sub(a.me().pos, b.me().pos)) < 7, 15000)
check('they see each other where each says it is', len3(sub(a.ents.get(b.id)?.pos ?? [0, 0, 0], b.me().pos)) < 1 && len3(sub(b.ents.get(a.id)?.pos ?? [0, 0, 0], a.me().pos)) < 1)
const heights = []
a.steer = () => { heights.push(feet(a)[1]); return [[0, 1, 0, 0, 1], ACTION.SPRINT] } // at the open mouth, and on
await sleep(8000)
check('the field at the mouth holds a body in', feet(a)[2] > 23 && feet(a)[2] < 24, feet(a).map((v) => v.toFixed(2)).join())
check('the floor is flat all the way', heights.length > 100 && heights.every((h) => Math.abs(h) < 0.02), `${heights.length} ticks`)
check('nothing can be dropped there', (await a.cmd(OP.DROP, { item: 'ammo.cell', qty: 1 }))?.body?.reason === 'no_ground' || a.results.get(a.cmds)?.status !== 0)

// ---- a line breaks ---------------------------------------------------------
const stood = b.me().pos
b.ws.close()
await until(() => b.closed !== null, 3000)
b = play('bo', `t55-bo-${run}`)
await until(() => b.me())
check('back at the station, on foot, where it stood', b.me().parentId === 0 && len3(sub(b.me().pos, stood)) < 2, feet(b).map((v) => v.toFixed(2)).join())
check('with the same bag', (await inv(b)) === bo.bag)
check('and seen there', await until(() => [...a.ents.values()].some((e) => e.id === b.id && len3(sub(e.pos, b.me().pos)) < 1), 3000))

// ---- home ------------------------------------------------------------------
const seen = a.phases.length
check('ada boards again', await boardShip(a, a.dockedShip), `seat result ${a.seats.at(-1)?.result}`)
a.steer = flyAlong(a, () => [0, a.ship().pos[1] - station.pos[1] > 5 ? 0 : 0.55, 1])
check('and flies out of the mouth', await until(() => a.ship().pos[2] > 80, 30000), sub(a.ship().pos, station.pos).map((v) => v.toFixed(0)).join())
a.steer = flyAlong(a, () => [0.2, -0.4, 1])
await until(() => a.ship().pos[2] > 400, 20000)
a.steer = flyAlong(a, () => a.ship().pos.map((x) => -x))
check('home to Haven', await until(() => a.phases.slice(seen).some((p) => p.phase === 'arrive' && p.place === 'haven'), 90000), phases(a))
check('with the same bag as before', (await inv(a)) === a.bag)
check('on one connection', a.hellos === 1 && a.closed === null)

const fails = checks.filter((c) => !c.ok).length
writeFileSync(new URL('./out/t55-station.json', import.meta.url), JSON.stringify({ checks, overall: fails ? 'FAIL' : 'PASS' }, null, 1) + '\n')
console.log(`OVERALL: ${fails ? 'FAIL' : 'PASS'} (${checks.length} checks)`)
process.exit(fails ? 1 : 0)
