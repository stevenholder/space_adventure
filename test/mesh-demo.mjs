#!/usr/bin/env node
/**
 * The two-client demonstration at the end of M3 (docs/SERVER-MESH.md), on kind:
 * two players and their party out to the station, a lost client, a killed host,
 * a full Haven, a host that stops in the middle of a crossing, and at the end
 * every item once. It restarts and kills sector hosts, and removes the ships of
 * guests that earlier runs left.
 *
 *   make mesh-up; make mesh-forward &  SA_PORT=18300 node test/mesh-demo.mjs
 */
import { execFile } from 'node:child_process'
import { promisify } from 'node:util'
import { readFileSync } from 'node:fs'
import { OP, len3 } from './lib/wire.mjs'
import { play, until, sleep, sub, add, flyAlong, shipsOf, boardShip, land, stepOut, still } from './lib/pilot.mjs'

const station = JSON.parse(readFileSync(new URL('../server/data/haven/system.json', import.meta.url))).places.find((p) => p.id === 'space').stations[0]
// Never the synchronous kind: the players go on sending meanwhile, or the
// gateway takes them for gone after ten seconds (#330).
const sh = async (cmd, ...args) => (await promisify(execFile)(cmd, args, { maxBuffer: 1 << 26 })).stdout.trim()
const mesh = ['--context', process.env.KUBE_CONTEXT ?? 'kind-space-adventure', '-n', 'space-adventure-mesh']
const k = (...args) => sh('kubectl', ...mesh, ...args)
const sql = (q) => k('exec', 'deploy/postgres', '--', 'psql', '-U', 'space', '-d', 'space', '-Atc', q)
const node = (...args) => sh('docker', 'exec', process.env.KIND_NODE ?? 'space-adventure-control-plane', ...args)
const holder = (place) => sql(`SELECT host_uid FROM mesh_place JOIN mesh_host USING (host_uid) WHERE place = '${place}' AND state = 'ready' AND lease_until_ms > extract(epoch FROM clock_timestamp()) * 1000`)
async function pidOf (place) {
  const id = (await k('get', 'pods', '-l', `space-adventure/place=${place}`, '-o', 'jsonpath={.items[0].status.containerStatuses[0].containerID}')).replace('containerd://', '')
  const pid = await node('crictl', 'inspect', '-o', 'go-template', '--template', '{{.info.pid}}', id)
  if (!(Number(pid) > 1)) throw new Error(`no process for ${place}`)
  return pid
}
const checks = []
const check = (name, ok, detail = '') => { checks.push(!!ok); console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`); return ok }
const phases = (c, from = 0) => c.phases.slice(from).map((p) => p.phase + (p.reason ? ':' + p.reason : '')).join()
const party = (c) => c.party.map((m) => `${m.name}${m.place ? '>' + m.place : ''}${m.away ? '-' : ''}`).join()
const run = Date.now()
const join = async (name) => { const c = play(name, `demo-${name}-${run}`); c.accepts = true; await until(() => c.me(), 30000); return c }
const inv = async (c) => JSON.stringify((await c.cmd(OP.INVENTORY))?.body?.inventory)
const idOf = (c, name) => [...c.spawns.values()].find((s) => s.entityType === 1 && s.data.split('\0')[0] === name)?.entityId
const out = (c) => { c.steer = flyAlong(c, () => c.ship().pos) }
const home = (c) => { c.steer = flyAlong(c, () => c.ship().pos.map((x) => -x)) }
const arrived = (c, place, from = 0) => until(() => c.phases.slice(from).some((p) => p.phase === 'arrive' && p.place === place), 90000)
const leaveDeck = async (c) => {
  c.steer = flyAlong(c, () => [0, c.ship().pos[1] - station.pos[1] > 5 ? 0 : 0.55, 1])
  await until(() => c.ship()?.pos[2] > 80, 30000)
  c.steer = flyAlong(c, () => [0.2, -0.4, 1])
  return until(() => c.ship()?.pos[2] > 400, 20000)
}

// Ships stay in the world (#309): those of earlier runs would fill the pads and
// stand between a new player and theirs. Only guests' ships go, with their
// hosts down, which have them in memory.
const hosts = ['deploy/sector-haven', 'deploy/sector-space']
await k('scale', ...hosts, '--replicas=0')
for (const place of ['haven', 'space']) await k('wait', '--for=delete', 'pod', '-l', `space-adventure/place=${place}`, '--timeout=60s')
await sql('DELETE FROM vehicle WHERE owner IN (SELECT character_id FROM player WHERE account_id IS NULL)')
await k('scale', ...hosts, '--replicas=1')
for (const h of hosts) await k('rollout', 'status', h, '--timeout=90s')

console.log(`1. hosts haven ${(await holder('haven')).slice(0, 8)}, space ${(await holder('space')).slice(0, 8)}, build ${await sql('SELECT DISTINCT build FROM mesh_place JOIN mesh_host USING (host_uid)')}`)
let a = await join('ada')
let b = await join('bo')
await until(() => shipsOf(a, 'ada').length && shipsOf(b, 'bo').length && idOf(a, 'bo'))
for (let i = 0; i < 20 && a.party.length < 2; i++) { await a.cmd(OP.PARTY_INVITE, { target: idOf(a, 'bo') }); await sleep(500) }
check('2. a party of two', party(a) === 'ada,bo', party(a))
const ship = shipsOf(a, 'ada').pop()
check('   ada sits in her ship', await boardShip(a, ship))
const rifle = JSON.parse(await inv(a)).find((s) => s.uid && s.item === 'weapon.pulse')
const put = [await a.cmd(OP.CHEST_PUT, { structure: ship, uid: rifle?.uid }), await a.cmd(OP.CHEST_PUT, { structure: ship, item: 'ammo.cell', qty: 60 })]
check('   a rifle and 60 cells go into its hold', put.every((r) => r?.status === 0), JSON.stringify(put.map((r) => r?.body?.reason ?? r?.status)))
const bags = { ada: await inv(a), bo: await inv(b) }

// ---- 3. out, one after the other -------------------------------------------
const seen = [] // bo's view of ada's ship: how far off its own speed, each tick
let last = null, gaps = 0
const watch = setInterval(() => {
  const s = b.ents.get(watched)
  if (!s) { if (last) gaps++; last = null; return }
  if (last && b.tick > last.tick) seen.push(len3(sub(s.pos, add(last.pos, s.vel.map((v) => v * (b.tick - last.tick) / 20)))))
  if (!last || b.tick > last.tick) last = { pos: s.pos, tick: b.tick }
}, 5)
let watched = shipsOf(b, 'ada').pop()
out(a)
await until(() => len3(a.ship().pos) > 260, 20000)
check('3. bo sits in his ship', await boardShip(b, shipsOf(b, 'bo').pop()))
await arrived(a, 'space')
await sleep(1000)
check('   he saw hers cross without a gap', gaps === 0 && b.spawns.has(watched) && len3(b.ents.get(watched).pos) > 2850, `${seen.length} ticks, ${gaps} without it`)
clearInterval(watch)
const p95 = seen.sort((x, y) => x - y)[Math.floor(seen.length * 0.95)]
check('   its corrections stay under 0.5 m (95 %)', p95 < 0.5, `p95 ${p95?.toFixed(3)} m, most ${seen.at(-1)?.toFixed(2)} m`)
const landing = land(a, station, 0).then(async (ok) => ok && stepOut(a))
out(b)
await arrived(b, 'space')
const freeze = [a, b].map((c) => c.phases.find((p) => p.phase === 'arrive').at - c.phases.find((p) => p.phase === 'hold').at)
check('   both held for less than half a second', freeze.every((f) => f < 500), freeze.map((f) => f.toFixed(0) + ' ms').join())

// ---- 4. the station, and a client that dies --------------------------------
const bo = land(b, station, 2).then(async (ok) => { b.docked = b.me().parentId; return ok && stepOut(b) })
check('4. ada stands on the deck', await landing)
check('   bo too', await bo)
b.ws.close()
await until(() => b.closed !== null, 3000)
b = await join('bo')
check('   his client restarts: at the station, on foot', b.me()?.parentId === 0 && len3(sub(b.me().pos, station.pos)) < 60)
check('   in the party, with his things', await until(() => party(b) === 'ada,bo', 5000) && (await inv(b)) === bags.bo, party(b))

// ---- 5. she goes home, he stays --------------------------------------------
let from = a.phases.length
check('5. ada boards again', await boardShip(a, shipsOf(a, 'ada').pop()))
await leaveDeck(a)
home(a)
check('   and is back at Haven', await arrived(a, 'haven', from), phases(a, from))
a.steer = still
check('   the party has both, in two places', await until(() => party(a) === 'ada,bo>space' && party(b) === 'ada>haven,bo', 5000), `${party(a)} / ${party(b)}`)
check('   one connection all the way', a.hellos === 1 && a.closed === null)

// ---- 6. the space host dies -------------------------------------------------
const host = await holder('space')
let t = Date.now()
await node('kill', '-9', await pidOf('space'))
check('6. another host has space', await until(async () => { const h = await holder('space'); return h && h !== host }, 60000), `after ${((Date.now() - t) / 1000).toFixed(1)} s`)
const back = () => b.closed === null && b.hellos > 1 && b.me()
if (!await until(() => back() || b.closed !== null, 20000) || b.closed !== null) b = await join('bo') // after 3 s the gateway leaves it to the game
check('   bo is there again with everything', b.me() && len3(sub(b.me().pos, station.pos)) < 60 && (await inv(b)) === bags.bo, `${((Date.now() - t) / 1000).toFixed(1)} s, ${b.hellos > 1 ? 'on the same connection' : 'after a new login'}`)
check('   and in the party', await until(() => party(b) === 'ada>haven,bo', 5000), party(b))

// ---- 7. Haven is full --------------------------------------------------------
await k('set', 'env', 'deploy/sector-haven', 'SA_MESH_CAPACITY=1')
const undo = () => k('set', 'env', 'deploy/sector-haven', 'SA_MESH_CAPACITY-')
try {
  await k('rollout', 'status', 'deploy/sector-haven', '--timeout=90s')
  if (!await until(() => (a.hellos > 1 && a.me()) || a.closed !== null, 15000) || a.closed !== null) a = await join('ada')
  check('7. his ship is there', await until(() => shipsOf(b, 'bo').length, 5000) && await boardShip(b, shipsOf(b, 'bo').pop()), `seat result ${b.seats.at(-1)?.result}, closed ${b.closed}`)
  await leaveDeck(b)
  from = b.phases.length
  home(b)
  check('   Haven, with ada in it, is full', await until(() => b.phases.slice(from).some((p) => p.reason === 'full'), 60000), phases(b, from))
  const here = b.ship().pos
  out(b)
  check('   he still flies his ship', await until(() => len3(b.ship().pos) > len3(here) + 200, 30000))
} finally { await undo(); await k('rollout', 'status', 'deploy/sector-haven', '--timeout=90s') }

// ---- 8. the host ahead stops in the middle of it ------------------------------
from = b.phases.length
const hellos = b.hellos
const pid = await pidOf('haven')
home(b)
await until(() => b.phases.slice(from).some((p) => p.phase === 'approach'), 60000)
await until(() => len3(b.ship().pos) < 2880, 30000) // moments from the border
await node('kill', '-STOP', pid)
check('8. Haven stops: refused, on the same connection', await until(() => b.phases.slice(from).some((p) => p.phase === 'refused'), 10000) && b.hellos === hellos && b.closed === null, phases(b, from))
const at = b.ship().pos
out(b)
check('   and he flies on', await until(() => len3(sub(b.ship().pos, at)) > 200, 30000))
await node('kill', '-CONT', pid)
check('   Haven is back', await until(() => holder('haven'), 60000))
await sleep(3000)
from = b.phases.length
home(b)
check('   and lets him in', await arrived(b, 'haven', from), phases(b, from))

// ---- 9. the books --------------------------------------------------------------
check('9. bo has what he had', (await inv(b)) === bags.bo)
if (a.closed !== null) a = await join('ada') // her host stopped in 8
check('   ada too', (await inv(a)) === bags.ada)
await sleep(6000) // the periodic save
// What is worn is in the bag as well, and its slot only names it.
const docs = `(SELECT inventory::text AS doc FROM player UNION ALL SELECT stacks::text || machine FROM structure UNION ALL SELECT stacks FROM vehicle)`
check('   every item exists once', await sql(`SELECT count(*) FROM (SELECT m[1] FROM ${docs} d, regexp_matches(doc, '"uid": ?([1-9][0-9]*)', 'g') m GROUP BY 1 HAVING count(*) > 1) x`) === '0')
check('   the rifle is in the hold', await sql(`SELECT count(*) FROM vehicle WHERE stacks ~ '"uid": ?${rifle.uid}[,}]' AND owner = (SELECT character_id FROM player WHERE token = 'demo-ada-${run}')`) === '1')
check('   no character without its transfer, none on a dead host', await sql(`SELECT (SELECT count(*) FROM player p WHERE arrival_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM mesh_transfer t WHERE t.id = p.arrival_id AND t.state = 'committed'))
  + (SELECT count(*) FROM player p WHERE token LIKE 'demo-%-${run}' AND NOT EXISTS (SELECT 1 FROM mesh_host h JOIN mesh_place USING (host_uid) WHERE h.host_uid = p.owner_host AND place = p.planet))`) === '0')
const bad = checks.filter((x) => !x).length
console.log(`OVERALL: ${bad ? `FAIL (${bad})` : 'PASS'} (${checks.length} checks)`)
process.exit(bad ? 1 : 0)
