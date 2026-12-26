#!/usr/bin/env node
/**
 * Vehicles are stored at a port and come up by a lift (docs/HANGARS.md, C282
 * C283 C285 C286 C289), over the wire as a client does it: what SA_START gives
 * stands at the port; its owner puts it away at the kiosk, both see the same
 * lift, and nobody walks over the opening; it is there after they were away, and
 * comes up again with what was in it. Then a line for more vehicles than pads.
 *
 *   node test/run-all.mjs t70
 *
 * Needs guests, and SA_START with cells and ship.v1 (vehicle.rover too for two checks more). Haven Port
 * has to be empty but for them: a host of its own.
 */
import { MSG, OP, SEAT, frame, encodeBoard, len3, norm3, dot3 } from './lib/wire.mjs'
import { play, until, sleep, sub, add, walkAround, walkTo, still } from './lib/pilot.mjs'

const checks = []
const check = (name, ok, detail = '') => {
  checks.push(!!ok)
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`)
  if (!ok) finish()
}
function finish () {
  const bad = checks.filter((ok) => !ok).length
  console.log(`OVERALL: ${bad || !checks.length ? 'FAIL' : 'PASS'} (${checks.length} checks)`)
  process.exit(bad || !checks.length ? 1 : 0)
}

const run = Date.now(), J = JSON.stringify, LIFT = 160
const join = async (name) => {
  const c = play(name, `t70-${name}-${run}`)
  if (!await until(() => c.me() && c.vehicles && c.defs, 20000)) check(`${name} joins`, false, `closed ${c.closed}, vehicles ${J(c.vehicles)}`)
  return c
}
const leave = async (c) => { c.ws.close(); await until(() => c.closed !== null); await sleep(400) }
const row = (c, id) => c.vehicles.find((v) => v.id === id)
const refused = (r, why) => r?.status === 3 && r.body.reason === why

let kade = await join('kade')
const ana = await join('ana')
const port = kade.defs.ports.find((p) => p.id === 'haven.port'), radius = kade.defs.planet.radius
// The middle zone's frame is the planet's own: east is x, north z.
const at = ([x, z]) => norm3([x, radius, z]).map((k) => k * radius)
const inPad = (pad, p) => { const d = sub(p, at(pad.at)); return [d[0], dot3(d, norm3(at(pad.at))), d[2]] }
const over = (pad, p) => { const [x, y, z] = inPad(pad, p); return Math.abs(x) < 4.2 && Math.abs(z) < 4.7 && y < 6 }
const goTo = async (c, spot, near = 1, ms = 60000) => {
  if (c.me().pos[2] < 21 && spot[1] > 23) { // from the square through the field gate
    if (!await goTo(c, [0, 18], 1, ms)) return false
    c.steer = walkTo(c, () => at([0, 24.5]), 0.7)
    await until(() => c.me().pos[2] > 23.7, 8000)
  }
  c.steer = walkAround(c, () => at(spot), near)
  const ok = await until(() => len3(sub(c.me().pos, at(spot))) < near + 0.5, ms)
  c.steer = still
  return ok
}
const kiosk = port.kiosks[0].at, front = [kiosk[0], kiosk[1] - 1.6]

check('the port has four pads and a kiosk', port.main && port.pads.length === 4 && port.kiosks.length > 0, J(port))
const ship = kade.vehicles.find((v) => v.def === 'ship.v1'), rover = kade.vehicles.find((v) => v.def === 'vehicle.rover')
check('what a test server gives stands in the world', ship?.entity && !ship.port && (!rover || rover.entity), J(kade.vehicles))
let r = await kade.cmd(OP.VEHICLE_STORE, { vehicle: ship.id })
check('C283 away from a kiosk storing is refused', refused(r, 'out_of_range'), J(r))
check('she puts cells into the ship', await goTo(kade, [ship.pos[0] - 3, ship.pos[2]], 1.5) && (await kade.cmd(OP.CHEST_PUT, { structure: ship.entity, item: 'ammo.cell', qty: 30 }))?.status === 0)
check('her list says how much is in it', await until(() => row(kade, ship.id).kg > 0, 3000), J(row(kade, ship.id)))
check('both walk to the kiosk', await goTo(kade, front) && await goTo(ana, [front[0] - 1.5, front[1]]))
r = await ana.cmd(OP.VEHICLE_STORE, { vehicle: ship.id })
check('C283 nobody else puts it away', refused(r, 'not_yours'), J(r))

// ---- down
r = await kade.cmd(OP.VEHICLE_STORE, { vehicle: ship.id })
const pad = port.pads.find((p) => p.no === r?.body.pad)
check('she puts it away', r?.status === 0 && pad, J(r))
const [a, b] = [await until(() => kade.lifts[0], 2000), await until(() => ana.lifts[0], 2000)]
check('C289 both are told of the same lift', a && b && a.tick === b.tick && a.entity === ship.entity && a.dir === 'in' && a.pad === pad.no, J([a, b]))
const late = await join('late')
check('C289 and who arrives in the middle', await until(() => late.lifts[0]?.tick === a.tick, 2000), J(late.lifts))
ana.ws.send(frame(MSG.BOARD, encodeBoard(ship.entity, 1)))
let inside = false
ana.steer = walkTo(ana, () => at(pad.at), 0.5)
await until(() => { inside ||= over(pad, ana.me().pos) && kade.spawns.has(ship.entity) && ana.tick < a.tick + LIFT; return ana.tick >= a.tick + LIFT }, 12000)
ana.steer = still
check('C286 nobody walks into the opening', !inside, J(inPad(pad, ana.me().pos)))
check('it is gone when it is down', await until(() => !ana.spawns.has(ship.entity), 2000))
check('C282 and stored at that port', await until(() => row(kade, ship.id).port === 'haven.port' && row(kade, ship.id).state === 'towed', 2000), J(row(kade, ship.id)))

// ---- away and back
await leave(kade)
kade = await join('kade')
check('C282 it is there when she comes back, and not in the world', row(kade, ship.id)?.port === 'haven.port' && !row(kade, ship.id).entity, J(kade.vehicles))
if (rover) check('her rover stands where it stood', row(kade, rover.id)?.entity)
r = await kade.cmd(OP.VEHICLE_FETCH, { vehicle: ship.id })
check('C283 away from the kiosk it does not come up', refused(r, 'out_of_range'), J(r))
await goTo(kade, front)
if (rover) {
  r = await kade.cmd(OP.VEHICLE_FETCH, { vehicle: rover.id })
  check('nor what stands in the world', refused(r, 'in_world'), J(r))
}
const n = ana.lifts.length
r = await kade.cmd(OP.VEHICLE_FETCH, { vehicle: ship.id })
const up = port.pads.find((p) => p.no === r?.body.pad)
check('at the kiosk it does', r?.status === 0 && up, J(r))
const lift = await until(() => ana.lifts[n], 2000)
check('everybody sees it', lift?.dir === 'out' && lift.pad === up.no && ana.spawns.has(lift.entity), J(lift))
const spot = inPad(up, (await until(() => kade.ents.get(lift.entity), 2000)).pos)
check('it stands on the pad from the start', len3(spot) < 0.3, J(spot))
await until(() => kade.tick >= lift.tick + LIFT + 2, 12000)
r = await kade.cmd(OP.CHEST_TAKE, { structure: lift.entity, item: 'ammo.cell', qty: 30 }) ?? {}
if (refused(r, 'out_of_range')) {
  await goTo(kade, [up.at[0] - 5.2, up.at[1]], 1)
  r = await kade.cmd(OP.CHEST_TAKE, { structure: lift.entity, item: 'ammo.cell', qty: 30 })
}
check('C282 with what was in it', r?.status === 0, J(r?.body))
const seats = kade.seats.length
kade.ws.send(frame(MSG.BOARD, encodeBoard(lift.entity, 1)))
check('and she gets in', await until(() => kade.seats[seats]?.result === SEAT.GRANTED, 3000), J(kade.seats))

// ---- from the seat
r = await kade.cmd(OP.VEHICLE_STORE, { vehicle: ship.id })
check('from the seat it goes down again', r?.status === 0 && r.body.pad === up.no, J(r))
check('and she stands beside it', await until(() => kade.me().parentId === 0 && !over(up, kade.me().pos), 2000), J(inPad(up, kade.me().pos)))

// ---- the line: five who ask at once for four pads
await leave(kade)
const others = await Promise.all([0, 1, 2, 3, 4].map((i) => join(`line${i}`)))
const theirs = (c) => c.vehicles.find((v) => v.def === 'ship.v1')
for (const [i, c] of others.entries()) c.spot = [front[0] - 1 + 0.8 * (i % 3), front[1] + (i > 2 ? 0.2 : -0.9)]
check('five come to the kiosk', (await Promise.all(others.map((c) => goTo(c, c.spot, 0.6)))).every(Boolean))
// Every ship goes away first, so that every pad is free.
check('and the two others', await goTo(late, [front[0] + 1.5, front[1]], 0.5) && await goTo(ana, [front[0] - 1.5, front[1]], 0.5))
const all = [...others, ana, late]
const said = []
await Promise.all(all.map(async (c) => {
  for (const v of c.vehicles.filter((v) => v.def === 'ship.v1' && v.entity)) await until(async () => { const x = await c.cmd(OP.VEHICLE_STORE, { vehicle: v.id }); if (x?.status !== 0) said.push(x?.raw); return x?.status === 0 || (await sleep(300), false) }, 12000)
}))
check('all of them are put away', await until(() => all.every((c) => theirs(c).port === 'haven.port'), 25000), J([[...new Set(said)], all.map((c) => theirs(c))]))
await sleep(500)
const free = port.pads.filter((p) => ![...ana.ents.values()].some((e) => ana.spawns.get(e.id) && [2, 5].includes(ana.spawns.get(e.id).entityType) && over(p, e.pos))).length
const got = []
for (const c of others) got.push(await c.cmd(OP.VEHICLE_FETCH, { vehicle: theirs(c).id }))
check('C285 a pad for each while there are any, then a place in the line',
  free === 4 && got.every((x) => x?.status === 0) && got.slice(0, 4).every((x) => x.body.pad) && got[4].body.position === 1, `${free} free, ${J(got.map((x) => x?.body))}`)
check('no two on one pad', new Set(got.slice(0, 4).map((x) => x.body.pad)).size === 4)
check('everybody reads how long the line is', await until(() => ana.ports.at(-1)?.line === 1, 2000), J(ana.ports.at(-1)))
await until(() => others[0].tick >= ana.lifts.at(-1).tick + LIFT + 2, 12000)
const seen = ana.lifts.length
r = await others[0].cmd(OP.VEHICLE_STORE, { vehicle: theirs(others[0]).id })
check('one of them puts theirs away again', r?.status === 0, J(r))
const last = await until(() => ana.lifts.slice(seen).find((l) => l.dir === 'out'), 15000)
check('C285 and who waited has the pad', last && last.pad === r.body.pad && await until(() => theirs(others[4]).entity === last.entity, 2000), J(last))
finish()
