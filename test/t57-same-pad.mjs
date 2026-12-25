#!/usr/bin/env node
/**
 * Four pilots land on one pad of the station at the same moment
 * (docs/SERVER-MESH.md "Load and faults"). Nobody may end up inside another
 * ship, lose the ship, or be unable to get out.
 *
 *   make harness-mesh ARGS="--gateway t57"
 *
 * Needs guests, and SA_START with ship.v1.
 */
import { readFileSync, writeFileSync } from 'node:fs'
import { len3 } from './lib/wire.mjs'
import { play, until, sleep, sub, flyAlong, shipsOf, boardShip, land, stepOut } from './lib/pilot.mjs'

const station = JSON.parse(readFileSync(new URL('../server/data/haven/system.json', import.meta.url))).places.find((p) => p.id === 'space').stations[0]
const checks = []
const check = (name, ok, detail = '') => { checks.push({ name, ok: !!ok, detail }); console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`) }
const run = Date.now(), PAD = 2 // 1 is the shuttle's

const all = await Promise.all(['ann', 'ben', 'cid', 'dot'].map(async (name) => {
  const c = play(name, `t57-${name}-${run}`)
  c.name = name
  await until(() => c.me())
  return c
}))
// One after the other off their berths: a parked ship stands in the way to the next.
const up = []
for (const c of all) {
  if (!await boardShip(c, await until(() => shipsOf(c, c.name).pop()))) { up.push(false); continue }
  const berth = c.ship().pos
  c.steer = flyAlong(c, () => c.ship().pos)
  await until(() => c.ship() && len3(sub(c.ship().pos, berth)) > 100, 30000)
  up.push(until(() => c.phases.some((p) => p.phase === 'arrive'), 90000))
}
const out = await Promise.all(up)
check('four ships are in open space', out.every(Boolean), all.map((c) => c.phases.map((p) => p.phase + (p.reason ? ':' + p.reason : '')).join()).join(' / '))
// The closest any two came, all the way in: centre to centre. Coming down they
// may touch; the hulls have to push them apart again at once.
let closest = Infinity, inside = 0, longest = 0
const watch = setInterval(() => {
  const ships = all.map((c) => c.ship()?.id && all[0].ents.get(c.ship().id)?.pos).filter(Boolean)
  let d = Infinity
  for (let i = 0; i < ships.length; i++) for (let j = 0; j < i; j++) d = Math.min(d, len3(sub(ships[i], ships[j])))
  closest = Math.min(closest, d)
  inside = d < 2.3 ? inside + 1 : 0
  longest = Math.max(longest, inside)
}, 50)
const down = await Promise.all(all.map((c) => land(c, station, PAD)))
await sleep(2000)
clearInterval(watch)
const at = all.map((c) => c.ship()?.pos)
const deck = (p) => p && sub(p, station.pos).map((v) => v.toFixed(1)).join()
check('every pilot still has the ship', at.every(Boolean), at.map(deck).join(' / '))
check('at least one stands on the pad', down.some(Boolean), `${down.filter(Boolean).length} down`)
let apart = Infinity
for (let i = 0; i < 4; i++) for (let j = 0; j < i; j++) if (at[i] && at[j]) apart = Math.min(apart, len3(sub(at[i], at[j])))
// Two fuselages of 1.25 m half-width side by side; one may rest on another.
check('no two ships are in one another', apart > 2.4 && closest > 1.4 && longest <= 6, `${apart.toFixed(1)} m apart, ${closest.toFixed(1)} m at the closest, touching for ${longest * 50} ms`)
check('nobody is hurt or cut off', all.every((c) => c.closed === null && c.me()?.health === 100), all.map((c) => c.me()?.health).join())
// Who came to rest on another ship, or with the way out over the edge, cannot
// get out there; but nobody may be stuck: they fly off, the topmost first.
const how = {}
for (const c of [...all].sort((x, y) => y.ship().pos[1] - x.ship().pos[1])) {
  if (await stepOut(c)) { how[c.name] = 'out'; continue }
  c.mode = 1
  c.steer = flyAlong(c, () => [0, c.ship().pos[1] - station.pos[1] > 7 ? 0 : 0.4, 1], false)
  how[c.name] = await until(() => c.ship()?.pos[2] > 80, 30000) ? 'flew off' : 'STUCK'
}
await sleep(500)
const walkers = all.filter((c) => how[c.name] === 'out')
check('everyone gets out or flies off', !Object.values(how).includes('STUCK'), JSON.stringify(how))
check('somebody stands on the deck', walkers.length && walkers.every((c) => { const y = c.me().pos[1] - station.pos[1]; return y > -0.5 && y < 8 }), walkers.map((c) => deck(c.me().pos)).join(' / '))

const bad = checks.filter((c) => !c.ok).length
writeFileSync(new URL('./out/t57-same-pad.json', import.meta.url), JSON.stringify({ checks, overall: bad ? 'FAIL' : 'PASS' }, null, 1) + '\n')
console.log(`OVERALL: ${bad ? 'FAIL' : 'PASS'} (${checks.length} checks)`)
process.exit(bad ? 1 : 0)
