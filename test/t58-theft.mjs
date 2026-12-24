#!/usr/bin/env node
/**
 * Vehicles are things in the world (docs/VEHICLES.md, C261 C262 C263 C269): in
 * safe space nobody takes yours, outside whoever sits down at the controls
 * owns it, with what is in the hold, whether you are there or not. The same
 * steps for every row of vehicles.json. Haven is safe all over: there it is that
 * nobody can take one, and that it is there again.
 *
 *   node test/run-all.mjs t58-ship t58-rover         (the old 150 m planet)
 *   make harness-mesh ARGS="--gateway t58-haven"   (Haven)
 *
 * Needs guests, and SA_START with cells and one of each vehicle; the arguments
 * say which to try.
 */
import { MSG, OP, SEAT, frame, encodeBoard, len3, norm3, dot3, quatRotate, TYPE_SHIP } from './lib/wire.mjs'
import { play, until, sleep, sub, walkTo, still, stepOut } from './lib/pilot.mjs'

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

const run = Date.now(), J = JSON.stringify
const join = async (name) => {
  const c = play(name, `t58-${name}-${run}`)
  if (!await until(() => c.me() && c.vehicles && c.defs, 20000)) check(`${name} joins`, false, `closed ${c.closed}, vehicles ${J(c.vehicles)}`)
  return c
}
const leave = async (c) => { c.ws.close(); await until(() => c.closed !== null); await sleep(400) }
const isSafe = (c, pos) => c.defs.security.some((z) => z.security === 'safe' &&
  Math.acos(Math.min(1, dot3(norm3(pos), norm3(z.dir)))) * (c.defs.planet?.radius ?? len3(pos)) <= z.radius)
const wholePlanetSafe = (c) => c.defs.security.some((z) => z.security === 'safe' && z.radius >= 3.14 * c.defs.planet.radius)
const board = async (c, id, seat) => {
  const n = c.seats.length
  c.ws.send(frame(MSG.BOARD, encodeBoard(id, seat)))
  await until(() => c.seats.length > n)
  return c.seats[n]?.result
}
const near = async (c, id) => {
  c.mode = 0
  const walk = walkTo(c, () => c.ents.get(id).pos, 5)
  let left = 0, side = 1, long = 20, stuck = 0
  c.steer = () => { // along whatever stands in the way: a longer way each time, on the other side
    const [v, mask] = walk()
    stuck = left <= 0 && len3(c.me().vel) < 1.5 ? stuck + 1 : 0
    if (stuck > 8) { left = long; long *= 1.7; side = -side; stuck = 0 }
    if (left-- > 0) { v[0] = side; v[1] = 0.2 }
    return [v, mask]
  }
  const ok = await until(() => len3(sub(c.ents.get(id).pos, c.me().pos)) <= 6, 60000)
  c.steer = still
  return ok
}
// Still for a second. Not "grounded": on kind it may lean on a ship another test left.
const resting = async (c, id) => {
  let since = 0
  return until(() => {
    const e = c.ents.get(id)
    if (!e || len3(e.vel) > 0.2) since = 0
    else since ||= Date.now()
    return since && Date.now() - since > 1000
  }, 30000)
}
const nameOn = (c, id) => c.spawns.get(id)?.data.split('\0')[1]

/** Drives, or hops, straight on until the ground is not safe any more. */
async function outOfSafety (c, id, air) {
  const from = c.ents.get(id).pos, row = () => c.ents.get(id)
  c.mode = air ? 1 : 2
  const top = len3(from) + 25
  c.steer = () => {
    if (!air) return [[1, 0, 0, 0], 0]
    const up = norm3(row().pos), nose = dot3(quatRotate(row().quat, [0, 0, 1]), up)
    const want = len3(row().pos) < top ? 0.5 : -0.1 // the nose this far above the horizon
    return [[1, 0, 0, Math.max(-1, Math.min(1, 2 * (nose - want)))], 0]
  }
  let t = 0
  const say = setInterval(() => console.log(`  ${++t * 5} s: ${Math.round(len3(sub(row().pos, from)))} m on, ${Math.round(len3(row().pos))} m from the centre, ${Math.round(len3(row().vel))} m/s, safe ${isSafe(c, row().pos)}`), 5000)
  const out = await until(() => !isSafe(c, row().pos), 90000)
  await sleep(500)
  c.steer = still
  setTimeout(() => clearInterval(say), 20000)
  return out && await resting(c, id) && !isSafe(c, row().pos) && len3(sub(row().pos, from))
}

for (const kind of process.argv.length > 2 ? process.argv.slice(2) : ['ship.v1', 'vehicle.rover']) {
  let ada = await join('ada-' + kind), bo = await join('bo-' + kind)
  const [me, thief] = ['ada-' + kind, 'bo-' + kind]
  const def = ada.defs.vehicles.find((v) => v.id === kind), air = def.moves === 'air'
  const mine = await until(() => ada.vehicles.find((v) => v.def === kind && v.entity))
  check(`${kind}: its owner is told where it stands`, mine && mine.state === 'world' && mine.pos?.length === 3, J(mine))
  const id = mine.entity
  check('and it is in nobody\'s bag', !J((await ada.cmd(OP.INVENTORY)).body).includes(kind) && !ada.defs.items[kind])
  check('everybody reads whose it is', await until(() => nameOn(bo, id) === me, 3000), J(bo.spawns.get(id)?.data))

  // ---- on safe ground
  check('both walk to it', await near(ada, id) && await near(bo, id), `${[ada, bo].map((c) => len3(sub(c.ents.get(id).pos, c.me().pos)).toFixed(1))} m from it`)
  check('safe ground', isSafe(ada, ada.ents.get(id).pos))
  const put = await ada.cmd(OP.CHEST_PUT, { structure: id, item: 'ammo.cell', qty: 30 })
  check('its owner puts 30 cells into the hold', put?.status === 0 && put.body.chest[0].qty === 30, J(put?.body))
  const no = await bo.cmd(OP.CHEST_TAKE, { structure: id, item: 'ammo.cell', qty: 30 })
  check('C263 a stranger is refused the hold', no?.status === 3 && no.body.reason === 'not_yours', J(no))
  const r = await board(bo, id, 1)
  check('C263 and the controls', r === SEAT.LOCKED, `result ${r}`)
  check('but may ride along', await board(bo, id, 2) === SEAT.GRANTED)
  check('and not slide over', await board(bo, id, 1) === SEAT.LOCKED)
  check('its owner takes the controls', await board(ada, id, 1) === SEAT.GRANTED)

  // ---- all of Haven is safe: hers stays hers, whoever sits in it
  if (wholePlanetSafe(ada)) {
    const from = ada.ents.get(id).pos
    ada.mode = air ? 1 : 2
    ada.steer = () => [[1, 0, 0, air ? -0.5 : 0], 0]
    check('she drives a bit', await until(() => len3(sub(ada.ents.get(id).pos, from)) > 6, 15000), `${len3(sub(ada.ents.get(id).pos, from)).toFixed(1)} m`)
    ada.steer = still
    check('and stops', await resting(ada, id))
    const spot = ada.ents.get(id).pos
    await leave(ada)
    check('she signs out, the passenger still may not have the controls', await board(bo, id, 1) === SEAT.LOCKED)
    check('nor the hold', (await bo.cmd(OP.CHEST_TAKE, { structure: id, item: '', qty: 0 }))?.body?.reason === 'not_yours')
    await sleep(1500)
    check('C261 it stays where she left it', len3(sub(bo.ents.get(id).pos, spot)) < 0.5 && nameOn(bo, id) === me)
    ada = await join('ada-' + kind)
    check('she signs in, and sits in it', await until(() => ada.me().parentId && ada.me().seat === 1, 5000), J(ada.seats))
    const again = await until(() => ada.vehicles.find((v) => v.id === mine.id && v.entity), 3000)
    const hold = await ada.cmd(OP.CHEST_TAKE, { structure: again?.entity, item: '', qty: 0 })
    check('C261 with the hold as it was', hold?.body?.chest?.[0]?.qty === 30, J(hold?.body))
    await stepOut(ada); await stepOut(bo)
    await leave(ada); await leave(bo)
    continue
  }

  // ---- out of it
  const went = await outOfSafety(ada, id, air)
  check('they stand outside of the safe ground', went, `${Math.round(went)} m on`)
  check('she gets out', await stepOut(ada))
  check('C262 the passenger takes the controls', await board(bo, id, 1) === SEAT.GRANTED)
  check('C262 it is the passenger\'s', await until(() => nameOn(ada, id) === thief && nameOn(bo, id) === thief, 2000), J(ada.spawns.get(id)?.data))
  check('C262 its owner is told', await until(() => ada.taken.length === 1 && ada.vehicles.every((v) => v.id !== mine.id), 2000), J(ada.taken))
  check('by whom', ada.taken[0].id === mine.id && ada.taken[0].def === kind && ada.taken[0].by === thief)
  check('and the thief has it on the list', await until(() => bo.vehicles.some((v) => v.id === mine.id && v.entity === id), 2000), J(bo.vehicles.map((v) => v.def)))
  const at = bo.ents.get(id).pos
  bo.mode = air ? 1 : 2
  bo.steer = () => [[1, 0, 0, air ? -0.3 : 0], 0]
  check('C262 it drives off', await until(() => len3(sub(bo.ents.get(id).pos, at)) > 5, 15000), `${len3(sub(bo.ents.get(id).pos, at)).toFixed(1)} m`)
  bo.steer = still
  check('it comes to rest', await resting(bo, id))
  const hold = await bo.cmd(OP.CHEST_TAKE, { structure: id, item: '', qty: 0 })
  check('C262 with the hold', hold?.body?.chest?.[0]?.qty === 30, J(hold?.body?.chest))

  // ---- stolen back from somebody who is not there
  check('the thief gets out', await stepOut(bo))
  const spot = bo.ents.get(id).pos
  await leave(bo)
  await sleep(1500)
  check('C261 it stays where it was left', ada.ents.has(id) && len3(sub(ada.ents.get(id).pos, spot)) < 0.5)
  check('she walks to it', await near(ada, id))
  check('and has it back', await board(ada, id, 1) === SEAT.GRANTED && await until(() => nameOn(ada, id) === me, 2000))
  bo = await join('bo-' + kind)
  check('C262 the thief reads that at the next sign-in', await until(() => bo.taken.some((t) => t.id === mine.id && t.by === me), 8000), J(bo.taken))
  await stepOut(ada)
  await leave(ada); await leave(bo)
}
finish()
