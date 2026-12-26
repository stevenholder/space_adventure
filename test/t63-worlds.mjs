#!/usr/bin/env node
/**
 * One of the planets beside Haven (docs/WORLDS.md), on a server that simulates
 * it alone (SA_WORLD): what it sends, its stations and its shuttles, and a ride
 * from the city or the first outpost to the station overhead, and back.
 * The wire only. By the clock, up to 8 min (a home with a public hall 12).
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
const zone = (id) => JSON.parse(readFileSync(new URL(`../server/data/${world}/zones/${id}.json`, import.meta.url)))
const lines = system.ferries.filter((f) => f.place === world)
const checks = []
const check = (name, ok, detail = '') => {
  checks.push({ name, ok: !!ok, detail })
  console.log(`${ok ? 'PASS' : 'FAIL'} ${world}: ${name}${detail ? '  ' + detail : ''}`)
}
const T = 1000, R = place.radius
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
  const c = play('rider', `t63-${world}-${Date.now()}`)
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
  check('one starts on its ground', Math.abs(len3(c.me().pos) - R) < 1, say(c.me().pos))
  const n0 = [...c.spawns.values()].length
  check('somebody is there', n0 > 10, `${n0} entities`)
  const wait = flat(F.port.at[0] + 9, F.port.at[1] - 18)
  for (const p of [[0, 8], [-20, 24]]) await walk(flat(...p), 30 * T)
  check('at the pad', await walk(wait, 20 * T), say(c.me().pos))
  check('the shuttle stands on it', await until(() => stands(0) && left() > 20, 260 * T) && len3(sub(ship().pos, flat(...F.port.at))) < 0.1, ship() && say(ship().pos))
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
  if (system.hulls[station.hull].pieces?.some((p) => p.name === 'links')) await tour(c, station, walk, stands)
  const step = c.path.slice(from + 1).reduce((m, p, i) => Math.max(m, len3(sub(p, c.path[from + i]))), 0)
  check('no jump on the way', step < (R > 2000 ? 14 : 12) * 1.5, `${step.toFixed(1)} m in a tick`)
  await walk(part([0, 1.4, -4]), 15 * T)
  check('whoever stands in it when the ramp shuts gets a seat', await until(() => c.me().parentId === id() && c.me().seat > 2, 90 * T), `seat ${c.me().seat}`)
  check('and back on the ground', await until(() => stands(0), 80 * T) && await stepOut(c) && await walk(part([0, 0, -14]), 15 * T) && Math.abs(len3(c.me().pos) - R) < 1, say(c.me().pos))
  check('on one connection', c.hellos === 1 && c.closed === null)
}

/** On foot through the public hall of a home station while the shuttle flies its round: out by one link, into each of the six
 * rooms, back by the other, in time for it. x and z of the station (server/internal/server/pier_test.go walks them too). */
async function tour (c, station, walk, stands) {
  const up = norm3(station.pos), k = up[2], north = norm3([-up[0] * k, -up[1] * k, 1 - up[2] * k])
  const east = [up[1] * north[2] - up[2] * north[1], up[2] * north[0] - up[0] * north[2], up[0] * north[1] - up[1] * north[0]]
  const at = (x, z) => add(station.pos, east.map((e, i) => e * x + north[i] * z))
  const here = () => { const d = sub(c.me().pos, station.pos); return [dot3(d, east), dot3(d, up), dot3(d, north)] }
  const go = async (...way) => {
    for (const [x, z] of way) if (!await walk(at(x, z), 25 * T) || Math.abs(here()[1]) > 0.06) return false
    return true
  }
  const pad = here(), t0 = c.tick
  const rooms = { 1: [[-24, -76], [-24, -52], [-24, -76]], 2: [[0, -76], [1, -65], [0, -76]], 3: [[24, -76], [20.2, -71], [20.2, -52], [20.2, -71], [24, -76]],
    6: [[24, -82], [26.2, -89], [26.2, -106], [26.2, -89], [24, -82]], 5: [[0, -82], [-4.2, -89], [-4.2, -108.6], [-4.2, -89], [0, -82]], 4: [[-24, -82], [-21.8, -89], [-21.8, -106], [-21.8, -89], [-24, -82]] }
  check('through the first link into the hall', await go([-12, -21], [-12, -46], [-12, -76]), say(here()))
  for (const id of [1, 2, 3, 6, 5, 4]) check(`room ${id}, and out again`, await go(...rooms[id]), say(here()))
  const folk = c.defs.system.find((p) => p.id === world).stations[0], busy = [...c.spawns.values()].filter((s) => s.data.startsWith('npc.haven.')).length
  check('people work there, and the defs do not list them', busy >= 15 && !folk.people && folk.boards.length === 1, `${busy}`)
  check('and back by the other link', await go([12, -76], [12, -46], [12, -21], [pad[0] + 6, pad[2] - 13]), say(here()))
  check('within a round of the shuttle', (c.tick - t0) / 20 < 240, `${((c.tick - t0) / 20).toFixed()} s`)
  check('the next one stands there', await until(() => stands(1), 200 * T))
}
await ride().catch((e) => check('ran to the end', false, e.stack))

const fails = checks.filter((c) => !c.ok).length
writeFileSync(new URL(`./out/t63-${world}.json`, import.meta.url), JSON.stringify({ checks, overall: fails ? 'FAIL' : 'PASS' }, null, 1) + '\n')
console.log(`OVERALL: ${fails ? 'FAIL' : 'PASS'} (${checks.length} checks)`)
process.exit(fails ? 1 : 0)
