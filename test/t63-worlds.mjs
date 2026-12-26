#!/usr/bin/env node
/**
 * One of the planets beside Haven (docs/WORLDS.md), on a server that simulates
 * it alone (SA_WORLD): what it sends, its stations and its shuttles, and a ride
 * from the city or the first outpost to the station overhead, and back.
 * The wire only. By the clock, up to 8 min.
 *
 *   make harness ARGS="t63-tidemark t63-cinderbank t63-ilex t63-conflict"
 */
import { readFileSync, writeFileSync } from 'node:fs'
import { MSG, SEAT, encodeBoard, frame, len3, norm3, dot3, quatRotate } from './lib/wire.mjs'
import { play, until, sub, add, walkTo, still, stepOut } from './lib/pilot.mjs'

const world = process.env.SA_WORLD
const system = JSON.parse(readFileSync(new URL('../server/data/haven/system.json', import.meta.url)))
const place = system.places.find((p) => p.id === world && p.id !== 'haven' && !p.closed && !p.space)
if (!place) throw new Error(`SA_WORLD=${world}: one of the planets beside Haven`)
const zone = (id) => JSON.parse(readFileSync(new URL(`../server/data/${world === 'conflict' ? 'frontier' : world}/zones/${id}.json`, import.meta.url)))
const lines = system.ferries.filter((f) => f.place === world)
const checks = []
const check = (name, ok, detail = '') => {
  checks.push({ name, ok: !!ok, detail })
  console.log(`${ok ? 'PASS' : 'FAIL'} ${world}: ${name}${detail ? '  ' + detail : ''}`)
}
const T = 1000
let R = place.radius // of the ground one starts on
const flat = (x, z) => norm3([x, Math.sqrt(R * R - x * x - z * z), z]).map((v) => v * R) // around the pole, where one starts
const say = (v) => v.map((x) => x.toFixed(1)).join()
const deg = (a, b) => Math.acos(Math.max(-1, Math.min(1, dot3(norm3(a), norm3(b))))) * 180 / Math.PI

// ---- the data --------------------------------------------------------------
const faction = place.stations.map((s) => s.faction).sort().join()
check('its stations', world === 'conflict' ? faction === 'assembly,compact,league' : place.stations.length === 1, faction)
check('a line for each', lines.length === place.stations.length && place.stations.every((s) => lines.some((f) => f.far.station === s.id)))
for (const f of lines) {
  const s = place.stations.find((p) => p.id === f.far.station), off = deg(s.pos, zone(f.port.zone).origin_dir)
  check(`${s.name} hangs over ${f.port.zone}`, off < 0.01, `${off.toFixed(4)} degrees off`)
}
if (world === 'conflict') {
  const [a, b, c] = place.stations.map((s) => s.pos), d = [[a, b], [b, c], [c, a]].map(([p, q]) => len3(sub(p, q)))
  check('its three stations are equally far from each other', Math.max(...d) - Math.min(...d) < 0.01, `${d.map((x) => x.toFixed(2)).join()} m`)
}

// ---- the ride --------------------------------------------------------------
async function ride () {
  const F = lines[0], station = place.stations.find((s) => s.id === F.far.station)
  const c = play('rider', `t63-${world}-${Date.now()}`, '?mesh=1&delta=1&pack=1')
  const note = () => c.ferries[F.id]
  const left = () => (note().tick - c.tick) / 20
  const id = () => [...c.spawns.values()].find((s) => s.data === `${F.vehicle}\0\0ferry`)?.entityId
  const ship = () => c.ents.get(id() ?? 0)
  const part = (at) => add(ship().pos, quatRotate(ship().quat, at))
  const stands = (end) => note().state === 'boarding' && note().end === (end || undefined) && ship()?.flags & 1
  async function walk (at, ms) {
    c.steer = walkTo(c, () => at, 0.4)
    const ok = await until(() => { const d = sub(at, c.me().pos), u = norm3(c.me().pos), k = dot3(d, u); return len3(d.map((x, i) => x - k * u[i])) < 0.6 }, ms)
    c.steer = still
    return ok
  }
  check('one gets in, and is told of every line', await until(() => c.me() && lines.every((f) => c.ferries[f.id]), 30 * T), Object.keys(c.ferries).join())
  check('one starts on its ground', Math.abs(len3(c.me().pos) - R) < (world === 'conflict' ? 60 : 1), say(c.me().pos)) // that one has hills
  R = len3(c.me().pos)
  const n0 = [...c.spawns.values()].length
  check('somebody is there', n0 > 10, `${n0} entities`)
  const wait = flat(F.port.at[0] + 9, F.port.at[1] - 18)
  for (const p of [[0, 8], [-20, 24]]) await walk(flat(...p), 30 * T)
  check('at the pad', await walk(wait, 20 * T), say(c.me().pos))
  check('the shuttle stands on it', await until(() => stands(0) && left() > 20, 260 * T) && len3(sub(ship().pos, flat(...F.port.at))) < (world === 'conflict' ? 1 : 0.1), ship() && say(ship().pos))
  await walk(part([0, 0, -13]), 15 * T)
  check('one walks in', await walk(part([0, 1.4, -3]), 15 * T))
  c.ws.send(frame(MSG.BOARD, encodeBoard(id(), 4)))
  check('a seat', await until(() => c.seats.at(-1)?.result === SEAT.GRANTED))
  const from = c.path.length
  check('it leaves', await until(() => note().state === 'away' && len3(c.me().pos) > R + 20, 70 * T))
  check('it lands at the station', await until(() => stands(1), 70 * T), JSON.stringify(note()))
  const at = sub(ship().pos, station.pos), up = norm3(station.pos)
  check(`on the deck of ${station.name}`, Math.abs(dot3(at, up)) < 0.05 && len3(at) < 30 && c.me().parentId === id(), `${say(at)} from its middle`)
  check('out, and on the deck', await stepOut(c) && await walk(part([0, 0, -14]), 15 * T) && Math.abs(dot3(sub(c.me().pos, station.pos), up)) < 0.05, say(sub(c.me().pos, station.pos)))
  const step = c.path.slice(from + 1).reduce((m, p, i) => Math.max(m, len3(sub(p, c.path[from + i]))), 0)
  check('no jump on the way', step < (R > 2000 ? 14 : 12) * 1.5, `${step.toFixed(1)} m in a tick`)
  await walk(part([0, 1.4, -4]), 15 * T)
  check('whoever stands in it when the ramp shuts gets a seat', await until(() => c.me().parentId === id() && c.me().seat > 2, 90 * T), `seat ${c.me().seat}`)
  check('and back on the ground', await until(() => stands(0), 80 * T) && await stepOut(c) && await walk(part([0, 0, -14]), 15 * T) && Math.abs(len3(c.me().pos) - R) < 1, say(c.me().pos))
  check('on one connection', c.hellos === 1 && c.closed === null)
}
await ride().catch((e) => check('ran to the end', false, e.stack))

const fails = checks.filter((c) => !c.ok).length
writeFileSync(new URL(`./out/t63-${world}.json`, import.meta.url), JSON.stringify({ checks, overall: fails ? 'FAIL' : 'PASS' }, null, 1) + '\n')
console.log(`OVERALL: ${fails ? 'FAIL' : 'PASS'} (${checks.length} checks)`)
process.exit(fails ? 1 : 0)
