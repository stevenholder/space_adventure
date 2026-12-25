#!/usr/bin/env node
/**
 * The shuttles between Haven Port and the bases (docs/SHUTTLE.md "Lines to the
 * bases"), on one server without the mesh: somebody rides each of the three, and
 * Breakwater's rider comes back. The wire only. It runs by the clock, up to 8 min.
 *
 *   make harness ARGS="t62"
 */
import { readFileSync, writeFileSync } from 'node:fs'
import { MSG, SEAT, encodeBoard, frame, len3, norm3, quatRotate } from './lib/wire.mjs'
import { play, until, sub, add, walkTo, still, stepOut } from './lib/pilot.mjs'

const read = (f) => JSON.parse(readFileSync(new URL(`../server/data/haven/${f}`, import.meta.url)))
const lines = read('system.json').ferries.filter((f) => f.id !== 'station' && !f.place) // Haven's own; t63 has the other planets'
const checks = []
const check = (name, ok, detail = '') => {
  checks.push({ name, ok: !!ok, detail })
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`)
}
const run = Date.now(), T = 1000
const flat = (x, z) => norm3([x, Math.sqrt(1500 ** 2 - x * x - z * z), z]).map((v) => v * 1500)
const say = (v) => v.map((x) => x.toFixed(1)).join()

async function ride (F) {
  const c = play(F.id, `t62-${F.id}-${run}`)
  const note = () => c.ferries[F.id]
  const left = () => (note().tick - c.tick) / 20
  const id = () => [...c.spawns.values()].find((s) => s.data === `${F.vehicle}\0\0ferry`)?.entityId
  const ship = () => c.ents.get(id() ?? 0)
  const part = (at) => add(ship().pos, quatRotate(ship().quat, at))
  const inside = () => { const q = ship().quat; return quatRotate([-q[0], -q[1], -q[2], q[3]], sub(c.me().pos, ship().pos)) }
  const stands = (end) => note().state === 'boarding' && note().end === (end || undefined) && ship()?.flags & 1
  const say_ = (name, ok, detail) => check(`${F.id}: ${name}`, ok, detail)
  async function walk (at, ms) {
    c.steer = walkTo(c, () => at, 0.4)
    const ok = await until(() => { const p = c.me().pos, d = sub(at, p), u = norm3(p), k = d[0] * u[0] + d[1] * u[1] + d[2] * u[2]; return len3(d.map((x, i) => x - k * u[i])) < 0.6 }, ms)
    c.steer = still
    return ok
  }
  await until(() => c.me() && note() && ship())
  // Its timetable by the clock: it leaves the port `offset` after every full round.
  const wait = flat(6, F.port.at[1] + 4 * (lines.indexOf(F) - 1)) // side by side: bodies are solid
  const round = 2 * F.flight + F.stand[0] + F.stand[1]
  const at = (((Date.now() / 1000 - F.offset) % round) + round) % round
  const [end, due] = at < F.flight ? [1, F.flight - at] : at < F.flight + F.stand[1] ? [1, F.flight + F.stand[1] - at]
    : at < round - F.stand[0] ? [0, round - F.stand[0] - at] : [0, round - at]
  say_('told by the clock', (note().end ?? 0) === end && Math.abs(left() - due) < 2, `${JSON.stringify(note())}, ${left().toFixed(1)} s, the clock says ${due.toFixed(1)}`)

  for (const p of [[0, 8], [5, 18], [8, 21], [8, 25], [6, 28], [6, 60]]) await walk(flat(...p), 30 * T)
  say_('at pad 02', await walk(wait, 20 * T), say(c.me().pos))
  await until(() => stands(0) && left() > 20, 260 * T)
  say_('it stands on the pad they share', stands(0) && len3(sub(ship().pos, flat(...F.port.at))) < 0.1, ship() && say(ship().pos))
  await walk(part([0, 0, -13]), 15 * T)
  say_('one walks in', await walk(part([0, 1.4, -3]), 15 * T) && Math.abs(inside()[1] - 1.4) < 0.15, say(inside()))
  const n = c.seats.length
  c.ws.send(frame(MSG.BOARD, encodeBoard(id(), 4)))
  await until(() => c.seats.length > n)
  say_('a seat', c.seats[n]?.result === SEAT.GRANTED)
  const up = c.path.length
  say_('it leaves', await until(() => note().state === 'away' && !(ship().flags & 1) && len3(c.me().pos) > 1520, 70 * T))
  say_('it lands at the base', await until(() => stands(1), 70 * T), JSON.stringify(note()))
  const zone = read(`zones/${F.far.zone}.json`)
  const off = len3(sub(ship().pos, norm3(zone.origin_dir).map((v) => v * 1500)))
  say_('on its pad there', Math.abs(off - Math.hypot(...F.far.at)) < 0.5 && c.me().parentId === id() && c.me().seat === 4, `${off.toFixed(1)} m from the middle of ${F.name}`)
  say_('out, and down the ramp', await stepOut(c) && await walk(part([0, 0, -14]), 15 * T) && Math.abs(len3(c.me().pos) - 1500 - (F.far.height ?? 0)) < 0.5, `${(len3(c.me().pos) - 1500).toFixed(2)} m over the datum, the pad ${F.far.height ?? 0}`)
  const step = c.path.slice(up + 1).reduce((m, p, i) => Math.max(m, len3(sub(p, c.path[up + i]))), 0)
  say_('no jump on the way', step < 12, `${step.toFixed(1)} m`)
  if (F.id === 'compact') {
    await walk(part([0, 1.4, -4]), 15 * T)
    say_('whoever stands in it when the ramp shuts gets a seat', await until(() => c.me().parentId === id() && c.me().seat > 2, 90 * T), `seat ${c.me().seat}`)
    say_('home', await until(() => stands(0), 80 * T) && await stepOut(c) && await walk(part([0, 0, -14]), 15 * T) && len3(sub(c.me().pos, flat(6, 68))) < 2, say(c.me().pos))
  }
  say_('on one connection', c.hellos === 1 && c.closed === null)
}
await Promise.all(lines.map((F) => ride(F).catch((e) => check(`${F.id}: ran to the end`, false, e.stack))))
check('three lines', lines.length === 3)

const fails = checks.filter((c) => !c.ok).length
writeFileSync(new URL('./out/t62-lines.json', import.meta.url), JSON.stringify({ checks, overall: fails ? 'FAIL' : 'PASS' }, null, 1) + '\n')
console.log(`OVERALL: ${fails ? 'FAIL' : 'PASS'} (${checks.length} checks)`)
process.exit(fails ? 1 : 0)
