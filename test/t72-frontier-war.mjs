#!/usr/bin/env node
/**
 * t72: the supply war on the Contested Frontier, over the wire (docs/FRONTIER-WAR.md; C301-C306).
 *
 * Its server runs the frontier without its buildings and with two places of the test's own: a
 * crossing 300 m from the Compact's capital (and from the start), and behind it an outpost of
 * the League with one gunner.
 *
 *  1 `war` comes to who asks for it, whole, with rules and marks; a guest hears of no truck
 *  2 freight: a guest sells and buys cases; the Compact's store shows its stock to its members only
 *  3 a member stands at the crossing until it is the Compact's: `here`, the bar, `taken`, standing and credits
 *  4 what it carried is sold there for more than it cost
 *  5 a truck comes with supply, somebody sees it drive, and it is delivered
 *  6 the League's gunner kills the member, who comes back at the crossing, and not at the League's outpost
 *  7 a restart: places, stock and standing are as they were
 *
 * Self-contained: SA_SERVER_BIN skips the build, SA_PORT (default 18300),
 * T72_DATABASE_URL=postgres://… instead of SQLite.
 */
import { spawn, execFileSync } from 'node:child_process'
import { cpSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { OP, EVENT, len3 } from './lib/wire.mjs'
import { play, until, sleep, sub, walkTo, still } from './lib/pilot.mjs'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const port = Number(process.env.SA_PORT ?? 18300)
if (port === 18080) throw Error('18080 is the kind cluster')
const dir = mkdtempSync(join(tmpdir(), 't72-'))
const bin = process.env.SA_SERVER_BIN ?? join(dir, 'server')
if (!process.env.SA_SERVER_BIN) execFileSync('go', ['build', '-o', bin, './cmd/server'], { cwd: join(root, 'server'), stdio: 'inherit' })
const db = process.env.T72_DATABASE_URL ?? `sqlite://${join(dir, 't72.db')}`
const J = JSON.stringify

const world = join(dir, 'world')
cpSync(join(root, 'server/data/frontier'), world, { recursive: true, filter: (f) => !f.endsWith('/sites') })
mkdirSync(join(world, 'sites'))
writeFileSync(join(world, 'wildlife.json'), '{"herds":[]}')
const plan = JSON.parse(readFileSync(join(world, 'world.json')))
const near = [ // two more places, north of the Compact's capital where no road goes
  { id: 'X9', name: 'Test Ford', type: 'front', owner: '', lon: 1, lat: 3.4, height: 9 },
  { id: 'L11', name: 'Test Post', type: 'outpost', owner: 'league', lon: 1, lat: 6.8, height: 12 }]
writeFileSync(join(world, 'world.json'), J({ ...plan, sites: [], nodes: [...plan.nodes, ...near],
  edges: [...plan.edges, { a: 'C0', b: 'X9', type: 'road' }, { a: 'X9', b: 'L11', type: 'road' }] }))
const zone = JSON.parse(readFileSync(join(world, 'zones/watch.json')))
writeFileSync(join(world, 'zones/watch.json'), J({ ...zone, safe_radius: 30, props: [], colliders: [], entities: [] }))
const mark = (id, east, north) => ({ id, east, north })
const site = (id, s) => writeFileSync(join(world, `sites/${id}.json`), J({ put: [], people: [], nodes: [], marks: [], ...s }))
site('C0', { marks: [mark('capture', 0, 30), mark('counter', 3, 0), mark('recruit', 8, 8), mark('store', 14, 8)] })
site('X9', { marks: [mark('capture', 0, 12), mark('counter', 6, 12)] })
site('L11', { marks: [mark('capture', 0, 0), mark('counter', 6, 0)], people: [{ def: 'npc.league.gunner', east: 0, north: 12, yaw: 180 }] })

let failed = 0
const check = (name, ok, detail = '') => { if (!ok) failed++; console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`); return !!ok }

let server = null, log = ''
async function start () {
  server = spawn(bin, ['-listen', `127.0.0.1:${port}`, '-metrics', ''], {
    cwd: join(root, 'server'), stdio: ['ignore', 'pipe', 'pipe'],
    env: { ...process.env, SA_WORLD: world, SA_GUESTS: '1', SA_START: 'freight.supply=4', DATABASE_URL: db, SA_ORBITAL_TRAINING: '0' }
  })
  for (const s of [server.stdout, server.stderr]) s.on('data', (b) => { log = (log + b).slice(-4000) })
  for (let i = 0; i < 1200 && server.exitCode === null; i++) { await sleep(100); try { if ((await fetch(`http://127.0.0.1:${port}/healthz`)).ok && server.exitCode === null) return } catch {} }
  throw Error('server did not start')
}
const stop = () => new Promise((r) => { if (!server || server.exitCode !== null) return r(); server.once('exit', r); server.kill('SIGTERM') })
const run = Date.now().toString(36)

/** A player who keeps the war as it is told, and its standing. */
async function joins (name, query = '?pack=1&war=1') {
  const c = play(name, `t72-${name}-${run}`, query)
  Object.assign(c, { frames: 0, full: null, places: {}, trucks: new Map(), seen: [], gone: [], news: [], standing: [], armed: new Set(), hits: 0, died: 0 })
  c.onWar = (w) => {
    c.frames++
    if (w.full) { c.full = w; c.places = {}; c.trucks.clear() }
    for (const [id, p] of Object.entries(w.places ?? {})) c.places[id] = { ...c.places[id], ...p }
    for (const t of w.trucks ?? []) { c.trucks.set(t.id, t); c.seen.push(t) }
    for (const id of w.gone ?? []) { c.trucks.delete(id); c.gone.push(id) }
    c.news.push(...(w.news ?? []))
  }
  c.onEvent = (e) => {
    const data = Buffer.from(e.data)
    if (e.eventId === EVENT.STANDING) c.standing.push(JSON.parse(data.toString()))
    if (e.eventId === EVENT.EQUIPPED && data.length) c.armed.add(e.entityId)
    if (e.eventId === EVENT.HIT && e.entityId === c.id) c.hits++
    if (e.eventId === EVENT.DEATH && e.entityId === c.id) c.died++
  }
  if (!await until(() => c.me() && c.standing.length, 60000)) throw Error(`${name} is not in: ${c.closed}`)
  return c
}
const at = (c, p) => len3(sub(p, c.me().pos))
async function go (c, p, near = 1, ms = 90000) {
  const there = () => p.map((x) => x * len3(c.me().pos) / len3(p))
  c.steer = walkTo(c, there, near)
  const ok = await until(() => at(c, there()) <= near + 0.3 || c.died, ms)
  c.steer = still
  return ok
}
const npc = (c, def) => [...c.spawns.values()].find((s) => s.data === def && c.ents.has(s.entityId) && at(c, c.ents.get(s.entityId).pos) < 200)?.entityId
const ask = async (c, op, body) => { const r = await c.cmd(op, body); return { status: r?.status, ...r?.body } }
const freight = (c, place, qty, good = 'supply') => ask(c, OP.FREIGHT, { place, good, qty })
const cases = (r) => (r.inventory ?? []).filter((x) => x.item === 'freight.supply').reduce((n, x) => n + x.qty, 0)

try {
  await start()
  let a = await joins('member')
  const b = await joins('guest'), old = await joins('old', '?pack=1')

  // 1
  await until(() => a.full && b.full)
  const { rules, places } = a.full ?? { places: {} }
  check('C301 the whole war comes on joining', Object.keys(places).length === plan.nodes.length + 2, `${Object.keys(places).length} places`)
  check('with its rules', rules?.capture?.radius === 12 && rules?.kinds?.capital && rules?.truck?.speed > 0 && rules?.draw?.length > 0)
  check('with the marks', ['capture', 'counter', 'recruit', 'store'].every((m) => places.C0?.marks?.[m]?.length === 3), J(places.C0?.marks))
  check('and whose each place is', places.C0.owner === 'compact' && places.L11.owner === 'league' && places.X9.owner === '')
  check('who did not ask for it gets none', old.frames === 0)
  old.ws.close()
  const { counter } = places.C0.marks // beside the start: nobody walks with four cases of 25 kg

  // 2
  let r = await freight(b, 'X9', 1)
  check('nobody trades from afar', r.status !== 0 && r.reason === 'out_of_range', J(r))
  r = await freight(b, 'C0', 0)
  const { buy, credits } = r
  check('the counter names its price', r.status === 0 && r.stock > 0 && buy > r.sell, `stock ${r.stock} of ${r.holds}, ${buy} and ${r.sell} CR, ${credits} CR in the purse`)
  r = await freight(b, 'C0', -2)
  const paid = r.credits - credits
  check('C302 a guest sells two cases', r.status === 0 && cases(r) === 2 && paid > 0, `${credits} to ${r.credits} CR`)
  r = await freight(b, 'C0', 1)
  check('and buys one again, for more', r.status === 0 && cases(r) === 3 && credits + paid - r.credits > paid / 2, `${r.credits} CR`)
  r = await freight(b, 'C0', 5)
  check('but not what it cannot pay', r.status !== 0 && r.reason === 'no_money', J(r))
  await freight(b, 'C0', -3)
  r = await freight(a, 'C0', -3)
  check('and a member three', r.status === 0 && cases(r) === 1, J(r.reason ?? r.credits))
  const purse = r.credits
  const recruiter = npc(a, 'npc.compact.recruiter'), store = npc(a, 'npc.compact.quartermaster')
  check('the marks have their people', recruiter && store)
  await go(a, a.ents.get(recruiter).pos, 2)
  a.full = null
  r = await ask(a, OP.PLEDGE, { npc: recruiter, join: true })
  check('joins the Compact', r.status === 0 && r.faction === 'compact', J(r))
  check('and is told the war anew', await until(() => a.full))
  await Promise.all([go(a, a.ents.get(store).pos, 2), go(b, a.ents.get(store).pos, 2)])
  r = await ask(a, OP.FACTION_STORE, { npc: store })
  const ammo = r.rows?.find((x) => x.item === 'ammo.cell')
  check('the Compact’s store shows what is there', r.status === 0 && ammo && r.rows.some((x) => x.rank > 0), J(r.rows))
  r = await ask(b, OP.FACTION_STORE, { npc: store })
  check('to its members only', r.status !== 0 && r.reason === 'enemy', J(r))
  if (ammo?.qty > 0) {
    r = await ask(a, OP.FACTION_STORE, { npc: store, item: 'ammo.cell', qty: 10 })
    check('and sells', r.status === 0 && r.rows.find((x) => x.item === 'ammo.cell').qty === ammo.qty - 10, J(r).slice(0, 200))
  }

  // 3
  const before = a.standing.at(-1).standing.compact
  const { capture } = places.X9.marks
  const since = Date.now()
  await go(a, capture, 2)
  check('walks to the crossing', at(a, capture) < 14, `${((Date.now() - since) / 1000).toFixed(0)} s`)
  check('the crossing says who is there', await until(() => a.places.X9.here?.compact === 1, 5000), J(a.places.X9))
  const took = Date.now()
  check('C303 the crossing is the Compact’s', await until(() => a.places.X9.owner === 'compact', 100000), `${((Date.now() - took) / 1000).toFixed(0)} s`)
  check('everybody hears of it', await until(() => [a, b].every((c) => c.news.some((n) => n.kind === 'taken' && n.place === 'X9' && n.by === 'compact')), 5000), J(b.news))
  check('standing for who took it', await until(() => a.standing.at(-1).standing.compact === before + 5, 5000), J(a.standing.at(-1)))

  // 4
  await go(a, places.X9.marks.counter)
  r = await freight(a, 'X9', 0)
  check('and 100 CR', r.credits === purse + 100, `${purse} to ${r.credits} CR`)
  const price = r.sell, stock = r.stock
  r = await freight(a, 'X9', -1)
  check('C302 the front pays more than a case costs at home', r.status === 0 && price > 1.5 * buy && r.credits === purse + 100 + price && r.stock === stock + 1, `${price} CR for ${buy}, stock ${stock} to ${r.stock}`)

  // 5: the guest stands in the way of it
  await go(b, places.X9.marks.capture.map((x, i) => x * 0.15 + places.C0.marks.counter[i] * 0.85), 1)
  check('C304 a truck is on its way there', await until(() => a.seen.some((t) => t.to === 'X9' && t.faction === 'compact'), 150000), J(a.seen.at(-1)))
  const truck = await until(() => a.seen.find((t) => t.to === 'X9' && t.entity && t.state === 'driving'), 90000)
  check('and is seen on the road', truck && await until(() => a.ents.get(truck.entity), 5000), J(truck))
  if (truck) {
    const p = a.ents.get(truck.entity)?.pos
    await sleep(3000)
    const q = a.ents.get(truck.entity)?.pos
    check('driving', p && q && len3(sub(p, q)) > 5, // from rest, and round the guest
      p && q ? `${(len3(sub(p, q)) / 3).toFixed(1)} m/s` : '')
    const crew = [...a.ents.values()].filter((e) => e.parentId === truck.entity)
    check('with people in it, who are armed', crew.length > 0 && crew.every((e) => a.armed.has(e.id)), `${crew.length}`)
  }
  const left = Date.now()
  let line = '', kept = ''
  const watch = setInterval(() => { const p = a.ents.get(truck?.entity)?.pos, t = a.seen.findLast((x) => x.id === truck?.id); const now = `${p ? len3(sub(p, places.C0.marks.counter)).toFixed(0) : '-'} m ${t?.state}`; if (now !== kept) line += ` ${((Date.now() - left) / 1000).toFixed(0)}s:${kept = now}` }, 5000)
  check('its cases arrive', await until(() => a.news.some((n) => n.kind === 'delivered' && n.place === 'X9'), 120000), J([a.places.X9.supply, a.seen.at(-1), b.me()?.pos, a.ents.get(truck?.entity)?.pos]))
  clearInterval(watch)
  console.log(`the truck: ${line}; ${((Date.now() - left) / 1000).toFixed(0)} s`)
  check('who stood on the road held it up, but not for good', b.me()?.health > 0, `${b.me()?.health} health`)
  check('and the crossing has them', await until(() => a.places.X9.supply >= stock + 10, 5000), `${a.places.X9.supply}`)
  check('a guest was told only of trucks it saw', b.seen.every((t) => t.entity), `${b.seen.length}`)

  // 6
  a.died = 0
  a.steer = walkTo(a, () => places.L11.marks.capture.map((x) => x * len3(a.me().pos) / len3(places.L11.marks.capture)), 2)
  check('the League’s gunner stops who comes', await until(() => a.died || a.hits > 0, 90000), `${a.hits} hits`)
  await until(() => a.died || a.me()?.health === 0, 90000)
  a.steer = still
  if (!a.died) await a.cmd(OP.GIVE_UP)
  check('and kills', await until(() => a.died, 10000))
  r = await ask(a, OP.RESPAWN_AT, { place: 'L11' })
  check('nobody comes back at an enemy’s', r.status !== 0 && r.reason === 'enemy', J(r))
  r = await ask(a, OP.RESPAWN_AT, { place: 'X9' })
  check('the crossing takes them', r.status === 0, J(r))
  check('C305 and there they stand again', await until(() => a.me()?.health > 0 && at(a, capture) < 60, 30000), `${at(a, capture).toFixed(0)} m from it`)

  // 7
  await sleep(6000) // the war is written every 5 s
  const was = a.places
  for (const c of [a, b]) c.ws.close()
  await sleep(1500)
  await stop()
  await start()
  a = await joins('member')
  await until(() => a.full)
  check('C302 after a restart the crossing is still the Compact’s', a.places.X9.owner === 'compact' && a.places.L11.owner === 'league', J(a.places.X9))
  check('with what it had', Math.abs(a.places.X9.supply - was.X9.supply) < 25 && a.places.X9.supply > 0, `${was.X9.supply} and ${a.places.X9.supply}`)
  check('and the member its standing', a.standing.at(-1).standing.compact >= before + 5, J(a.standing.at(-1)))
  a.ws.close()
} catch (e) {
  failed++
  console.log(`FAIL ${e.stack}\n--- server log:\n${log}`)
} finally {
  await stop()
  rmSync(dir, { recursive: true, force: true })
}
console.log(`\nOVERALL: ${failed ? 'FAIL' : 'PASS'}`)
process.exit(failed ? 1 : 0)
