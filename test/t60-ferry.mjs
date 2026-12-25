#!/usr/bin/env node
/**
 * Somebody rides the scheduled shuttle from Haven Port to the station and back
 * (docs/SHUTTLE.md), while somebody else stays at the port and sees it leave and
 * come. The wire only. It runs by the clock, so the wait for it is up to 3 min.
 *
 *   make harness-mesh ARGS="--gateway t60"
 *   make mesh-up; make mesh-forward &  SA_PORT=18300 node test/t60-ferry.mjs
 */
import { readFileSync, writeFileSync } from 'node:fs'
import { MSG, OP, SEAT, encodeBoard, frame, len3, norm3, quatRotate } from './lib/wire.mjs'
import { play, until, sleep, sub, add, walkTo, still, stepOut } from './lib/pilot.mjs'

const system = JSON.parse(readFileSync(new URL('../server/data/haven/system.json', import.meta.url)))
const station = system.places.find((p) => p.id === 'space').stations[0], F = system.ferries.find((f) => f.id === 'station')
const checks = []
const check = (name, ok, detail = '') => {
  checks.push({ name, ok: !!ok, detail })
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`)
}
const run = Date.now(), T = 1000
const inv = async (c) => JSON.stringify((await c.cmd(OP.INVENTORY))?.body?.inventory)
const left = (c) => (c.ferry.tick - c.tick) / 20
const shuttleId = (c) => [...c.spawns.values()].find((s) => s.data === 'ship.shuttle\0\0ferry')?.entityId
const shuttle = (c) => c.ents.get(shuttleId(c) ?? 0)
const part = (c, at) => { const s = shuttle(c); return add(s.pos, quatRotate(s.quat, at)) } // of its frame, in the world
const inside = (c) => { const s = shuttle(c), q = s.quat; return quatRotate([-q[0], -q[1], -q[2], q[3]], sub(c.me().pos, s.pos)) }
const say = (v) => v.map((x) => x.toFixed(1)).join()
async function board (c, seat) {
  const n = c.seats.length
  c.ws.send(frame(MSG.BOARD, encodeBoard(shuttleId(c), seat)))
  await until(() => c.seats.length > n)
  return c.seats[n]?.result
}
async function walk (c, at, ms) {
  c.steer = walkTo(c, () => at, 0.4)
  const ok = await until(() => { const p = c.me().pos, d = sub(at, p), u = norm3(p), k = d[0] * u[0] + d[1] * u[1] + d[2] * u[2]; return len3(d.map((x, i) => x - k * u[i])) < 0.6 }, ms)
  c.steer = still
  return ok
}

const a = play('ada', `t60-ada-${run}`), w = play('wren', `t60-wren-${run}`)
await until(() => a.me() && w.me() && a.ferry && w.ferry)
check('everybody is told when it comes or goes', a.ferry && a.ferry.state !== 'none' && a.ferry.tick > a.tick, JSON.stringify(a.ferry))
// What the clock says it should be doing: it leaves the port at every full round.
const round = 2 * F.flight + F.stand[0] + F.stand[1], phase = (Date.now() / 1000) % round
const due = phase < round - F.stand[0] ? round - F.stand[0] - phase : round - phase
check('and that by the clock', Math.abs(left(a) - due) < 2, `${left(a).toFixed(1)} s, the clock says ${due.toFixed(1)}`)

// ---- on at the port ----------------------------------------------------------
// With time to walk: from the spawn round the ship row to the foot of the ramp.
if (a.ferry.state === 'boarding' && left(a) < 40) await until(() => a.ferry.state === 'away', 60 * T)
// The walk leads out by the shuttle gate; a ship on berth 1 stands in the middle one.
const flat = (x, z) => norm3([x, Math.sqrt(1500 ** 2 - x * x - z * z), z]).map((v) => v * 1500)
for (const at of [[0, 8], [5, 18], [8, 21], [8, 25]]) await walk(a, flat(...at), 30 * T)
check('at the pad', await walk(a, flat(F.port.at[0], F.port.at[1] - 14), 20 * T), say(a.me().pos))
await until(() => a.ferry.state === 'boarding' && shuttle(a) && shuttle(a).flags & 1, 200 * T)
check('it stands on its pad', shuttle(a) && len3(sub(shuttle(a).pos, flat(...F.port.at))) < 0.5, shuttle(a) && say(shuttle(a).pos))
check('one walks in', await walk(a, part(a, [0, 1.4, -3]), 15 * T) && Math.abs(inside(a)[1] - 1.4) < 0.15, say(inside(a)))
check("the pilot's seat is the pilot's", await board(a, 1) === SEAT.OCCUPIED)
check('a seat on the bench', await board(a, 4) === SEAT.GRANTED && await until(() => a.me().parentId === shuttleId(a) && a.me().seat === 4, 2 * T))
const bag = await inv(a)
await until(() => left(a) < 3, 70 * T)
{
  const n = a.seats.length
  a.ws.send(frame(MSG.DISEMBARK, Buffer.alloc(0)))
  await until(() => a.seats.length > n)
  check('nobody gets out once the ramp is shut', a.seats[n]?.result !== SEAT.GRANTED && a.me().parentId !== 0)
}

// ---- up ------------------------------------------------------------------------
check('it leaves', await until(() => a.ferry.state === 'away' && !(shuttle(a).flags & 1) && len3(a.me().pos) > 1520, 15 * T))
check('it crosses into space', await until(() => a.phases.some((p) => p.phase === 'arrive' && p.place === 'space'), 60 * T), a.phases.map((p) => p.phase + (p.reason ? ':' + p.reason : '')).join())
await sleep(500)
check('still in the seat', a.me()?.parentId === shuttleId(a) && a.me()?.seat === 4)
check('and gone from Haven', await until(() => !shuttleId(w), 5 * T))
check('it lands at the station', await until(() => a.ferry.state === 'boarding' && shuttle(a)?.flags & 1, 60 * T), a.ferry && JSON.stringify(a.ferry))
check('on its own pad, upright', len3(sub(shuttle(a).pos, add(station.pos, [station.pads[F.far.pad][0], 0, station.pads[F.far.pad][1]]))) < 0.1 && quatRotate(shuttle(a).quat, [0, 1, 0])[1] > 0.999)
check('out of the seat', await stepOut(a) && Math.abs(inside(a)[1] - 1.4) < 0.15, say(inside(a)))
check('and down the ramp onto the deck', await walk(a, part(a, [0, 0, -14]), 15 * T) && Math.abs(a.me().pos[1] - station.pos[1]) < 0.05, say(sub(a.me().pos, station.pos)))
check('with the same bag', (await inv(a)) === bag)

// ---- and down again, seated by the crew -----------------------------------------
await walk(a, part(a, [0, 1.4, -4]), 15 * T)
check('whoever stands in it when the ramp shuts gets a seat', await until(() => a.me().parentId === shuttleId(a) && a.me().seat > 2, 70 * T), `seat ${a.me().seat}`)
check('home', await until(() => a.phases.filter((p) => p.phase === 'arrive').at(-1)?.place === 'haven', 70 * T))
check('it lands at the port', await until(() => a.ferry.state === 'boarding' && shuttle(a)?.flags & 1, 60 * T))
check('seen by who stayed', await until(() => shuttle(w) && len3(sub(shuttle(w).pos, shuttle(a).pos)) < 0.5, 3 * T))
check('out again', await stepOut(a) && await walk(a, part(a, [0, 0, -14]), 15 * T))
check('with the same bag, on one connection', (await inv(a)) === bag && a.hellos === 1 && a.closed === null)
const step = a.path.slice(1).reduce((m, p, i) => Math.max(m, len3(sub(p, a.path[i]))), 0)
check('no step of the way longer than a few ticks', step < 40, `${step.toFixed(1)} m`)
check('it leaves with nobody aboard', await until(() => w.ferry.state === 'away' && !shuttleId(w), 100 * T))

const fails = checks.filter((c) => !c.ok).length
writeFileSync(new URL('./out/t60-ferry.json', import.meta.url), JSON.stringify({ checks, overall: fails ? 'FAIL' : 'PASS' }, null, 1) + '\n')
console.log(`OVERALL: ${fails ? 'FAIL' : 'PASS'} (${checks.length} checks)`)
process.exit(fails ? 1 : 0)
