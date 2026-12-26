#!/usr/bin/env node
/**
 * t74: sealed freight from the home worlds to the depots, over the wire (docs/INTERPLANETARY.md; I1, I3, I8).
 *
 * One server without the mesh does the whole way of all three factions, with the demonstration of
 * SA_FREIGHT=demo, fifty times as fast. The plan's places without their buildings.
 *
 *  1 a guest who asks for it hears of no lot, and who did not ask of nothing
 *  2 a member hears of all its own faction's lots, and of no other's
 *  3 each goes on one stop at a time; the server is stopped on the way and nothing is lost or doubled
 *  4 18 crates stand at C5 and at C6, a tank and a ship at C0
 *
 * Self-contained: SA_SERVER_BIN skips the build, SA_PORT (default 18300),
 * T74_DATABASE_URL=postgres://… instead of SQLite.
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
const dir = mkdtempSync(join(tmpdir(), 't74-'))
const bin = process.env.SA_SERVER_BIN ?? join(dir, 'server')
if (!process.env.SA_SERVER_BIN) execFileSync('go', ['build', '-o', bin, './cmd/server'], { cwd: join(root, 'server'), stdio: 'inherit' })
const db = process.env.T74_DATABASE_URL ?? `sqlite://${join(dir, 't74.db')}`
const J = JSON.stringify

const world = join(dir, 'world')
cpSync(join(root, 'server/data/frontier'), world, { recursive: true, filter: (f) => !f.endsWith('/sites') })
mkdirSync(join(world, 'sites'))
writeFileSync(join(world, 'wildlife.json'), '{"herds":[]}')
const world0 = JSON.parse(readFileSync(join(world, 'world.json')))
writeFileSync(join(world, 'world.json'), J({ ...world0, sites: [] }))
const zone = JSON.parse(readFileSync(join(world, 'zones/watch.json')))
writeFileSync(join(world, 'zones/watch.json'), J({ ...zone, safe_radius: 30, props: [], colliders: [], entities: [] }))
const mark = (id, east, north) => ({ id, east, north })
const site = (id, s) => writeFileSync(join(world, `sites/${id}.json`), J({ put: [], people: [], nodes: [], marks: [], ...s }))
site('C0', { marks: [mark('capture', 0, 30), mark('counter', 3, 0), mark('recruit', 8, 8), mark('store', 14, 8)] })

let failed = 0
const check = (name, ok, detail = '') => { if (!ok) failed++; console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`); return !!ok }

let server = null, log = ''
async function start () {
  server = spawn(bin, ['-listen', `127.0.0.1:${port}`, '-metrics', ''], {
    cwd: join(root, 'server'), stdio: ['ignore', 'pipe', 'pipe'],
    env: { ...process.env, SA_WORLD: world, SA_GUESTS: '1', SA_FREIGHT: 'demo', SA_TIME_SCALE: '0.02', DATABASE_URL: db, SA_ORBITAL_TRAINING: '0' }
  })
  for (const s of [server.stdout, server.stderr]) s.on('data', (b) => { log = (log + b).slice(-4000) })
  for (let i = 0; i < 1200 && server.exitCode === null; i++) { await sleep(100); try { if ((await fetch(`http://127.0.0.1:${port}/healthz`)).ok && server.exitCode === null) return } catch {} }
  throw Error('server did not start')
}
const stop = () => new Promise((r) => { if (!server || server.exitCode !== null) return r(); server.once('exit', r); server.kill('SIGTERM') })
const run = Date.now().toString(36)

const STOPS = ['home', 'lift', 'origin', 'carrier', 'pier', 'ferry', 'capital', 'truck', 'depot']

/** A player who keeps its faction's lots as it is told, and every state each was in. */
async function joins (name, query = '?pack=1&freight=1') {
  const c = play(name, `t74-${name}-${run}`, query)
  Object.assign(c, { frames: 0, fulls: 0, lots: new Map(), was: new Map(), runs: [], standing: [] })
  c.onFreight = (f) => {
    c.frames++
    if (f.full) { c.fulls++; c.lots.clear() }
    for (const l of f.lots ?? []) {
      c.lots.set(l.id, l)
      const w = c.was.get(l.id) ?? c.was.set(l.id, []).get(l.id)
      if (w.at(-1) !== l.state) w.push(l.state)
    }
    for (const id of f.gone ?? []) c.lots.delete(id)
    c.runs = f.runs
  }
  c.onEvent = (e) => { if (e.eventId === EVENT.STANDING) c.standing.push(JSON.parse(Buffer.from(e.data).toString())) }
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
const own = (c) => c.lots.size === 8 && [...c.lots.values()].every((l) => l.depot[0] === 'C')
const forward = (c) => [...c.was.values()].every((w) => w.every((s, i) => i === 0 || STOPS.indexOf(s) > STOPS.indexOf(w[i - 1])))

try {
  await start()
  let a = await joins('member')
  const b = await joins('guest'), old = await joins('old', '?pack=1')

  // 1, 2
  await until(() => a.fulls && b.fulls)
  check('a guest is told, and of no lot', a.fulls === 1 && a.lots.size === 0 && b.lots.size === 0)
  await until(() => npc(a, 'npc.compact.recruiter'), 20000)
  await go(a, a.ents.get(npc(a, 'npc.compact.recruiter')).pos, 2)
  const r = await ask(a, OP.PLEDGE, { npc: npc(a, 'npc.compact.recruiter'), join: true })
  check('a member of the Compact', r.status === 0 && r.faction === 'compact', J(r))
  check('is told of all the Compact\u2019s lots and of no other', await until(() => a.fulls === 2 && own(a), 10000), J([...a.lots.keys()]))
  check('and the guest beside it of none', b.lots.size === 0 && b.runs.length === 0)

  // 3
  check('some are aboard a freighter or further', await until(() => [...a.lots.values()].some((l) => STOPS.indexOf(l.state) >= 3), 90000), J([...a.lots.values()].map((l) => l.state)))
  check('the freighter is on its way or back from it', await until(() => a.runs.some((x) => x.id === 'carrier' && x.due > x.since), 30000), J(a.runs))
  check('each went one way', forward(a))
  const before = new Map([...a.lots].map(([id, l]) => [id, STOPS.indexOf(l.state)]))
  a.ws.close()
  await sleep(500)
  await stop()
  await start()
  a = await joins('member')
  check('after a restart it is told of the same lots', await until(() => own(a), 10000) && [...a.lots.keys()].every((id) => before.has(id)))
  check('none of them further back', [...a.lots.values()].every((l) => STOPS.indexOf(l.state) >= before.get(l.id)))

  // 4
  const done = () => [...a.lots.values()].every((l) => l.state === (l.serial ? 'capital' : 'depot'))
  check('I1 all of them arrive', await until(done, 180000), J([...a.lots.values()].map((l) => [l.id, l.state, l.held])))
  const crates = (d) => [...a.lots.values()].filter((l) => l.depot === d && !l.serial).reduce((n, l) => n + l.qty, 0)
  check('I3 18 crates at each depot', crates('C5') === 18 && crates('C6') === 18, `${crates('C5')} and ${crates('C6')}`)
  check('a tank and a ship at the capital', J([...a.lots.values()].filter((l) => l.serial).map((l) => l.class).sort()) === '["ship","tank"]')
  check('each went one way', forward(a))
  check('I8 who did not ask was told nothing', old.frames === 0)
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
