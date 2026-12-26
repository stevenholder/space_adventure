#!/usr/bin/env node
/**
 * t70: factions and standing on the Contested Frontier (docs/GDD.md "Factions and
 * standing", docs/FRONTIER-WAR.md; C300).
 *
 * Its server runs the frontier's planet with a zone of the test's own: safe for 30 m
 * around the start, recruiters in it, and outside a guard of the Compact, one of the
 * League, and a raider who meets two guards. Nobody walks a kilometre here.
 *
 *  1 who joins has no faction and no standing, and is told so
 *  2 the recruiter's refusals: too far, no recruiter, leaving without a faction
 *  3 joining the League: the answer, the event, and `worn` for who is there and who comes later
 *  4 the Compact's guard shoots at the member and not at the guest beside them;
 *    the League's guard lets the member stand
 *  5 the guest shoots at the League's guard, and it shoots back
 *  6 the Compact's guards and the raider fight, with no player near
 *  7 reconnect and restart: faction and standing are still there
 *  8 leaving costs 30, and no other faction takes them for a day
 *
 * Self-contained: SA_SERVER_BIN skips the build, SA_PORT (default 18300),
 * T70_DATABASE_URL=postgres://… instead of SQLite.
 */
import { spawn, execFileSync } from 'node:child_process'
import { cpSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { MSG, OP, EVENT, ACTION, frame, len3, norm3 } from './lib/wire.mjs'
import { play, until, sleep, sub, add, walkTo, still } from './lib/pilot.mjs'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const port = Number(process.env.SA_PORT ?? 18300)
if (port === 18080) throw Error('18080 is the kind cluster')
const dir = mkdtempSync(join(tmpdir(), 't70-')), R = 5000
const bin = process.env.SA_SERVER_BIN ?? join(dir, 'server')
if (!process.env.SA_SERVER_BIN) execFileSync('go', ['build', '-o', bin, './cmd/server'], { cwd: join(root, 'server'), stdio: 'inherit' })
const db = process.env.T70_DATABASE_URL ?? `sqlite://${join(dir, 't70.db')}`

const world = join(dir, 'world')
cpSync(join(root, 'server/data/frontier'), world, { recursive: true, filter: (f) => !f.endsWith('/sites') })
writeFileSync(join(world, 'wildlife.json'), '{"herds":[]}')
const zone = JSON.parse(readFileSync(join(world, 'zones/watch.json')))
const npc = (def, x, z) => ({ type: 'npc', pos: [x, 0, z], yaw: 0, def })
writeFileSync(join(world, 'zones/watch.json'), JSON.stringify({ ...zone, safe_radius: 30, props: [], colliders: [], entities: [
  npc('npc.compact.recruiter', -8, -8), npc('npc.league.recruiter', 8, -8), npc('npc.league.quartermaster', 12, -8),
  npc('npc.compact.gunner', 75, 0), npc('npc.league.gunner', -75, 0),
  npc('npc.compact.guard', 0, 110), npc('npc.compact.guard', 4, 110), npc('npc.raider.guard', 0, 135),
] }))
const flat = (x, z) => norm3([x, Math.sqrt(R * R - x * x - z * z), z]) // a direction from the planet's middle

let failed = 0
const check = (name, ok, detail = '') => { if (!ok) failed++; console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`); return ok }
const J = JSON.stringify

let server = null, log = ''
async function start () {
  server = spawn(bin, ['-listen', `127.0.0.1:${port}`, '-metrics', ''], {
    cwd: join(root, 'server'), stdio: ['ignore', 'pipe', 'pipe'],
    env: { ...process.env, SA_WORLD: world, SA_GUESTS: '1', SA_START: 'ammo.cell=120,weapon.pulse=1', DATABASE_URL: db, SA_ORBITAL_TRAINING: '0' }
  })
  for (const s of [server.stdout, server.stderr]) s.on('data', (b) => { log = (log + b).slice(-4000) })
  for (let i = 0; i < 1500 && server.exitCode === null; i++) { await sleep(100); try { if ((await fetch(`http://127.0.0.1:${port}/healthz`)).ok && server.exitCode === null) return } catch {} }
  throw Error('server did not start')
}
const stop = () => new Promise((r) => { if (!server || server.exitCode !== null) return r(); server.once('exit', r); server.kill('SIGTERM') })

/** A player who keeps what it is told of factions and hits. */
async function joins (name) {
  const c = play(name, `t70-${name}-${run}`, '?pack=1')
  c.standing = []; c.worn = new Map(); c.hits = []
  c.onEvent = (e) => {
    const data = Buffer.from(e.data)
    if (e.eventId === EVENT.STANDING) c.standing.push(JSON.parse(data.toString()))
    if (e.eventId === EVENT.WORN && data.toString().startsWith('faction=')) c.worn.set(e.entityId, data.toString().slice(8))
    if (e.eventId === EVENT.HIT) c.hits.push({ on: e.entityId, by: data.readUInt32LE(0) })
  }
  if (!await until(() => c.me() && c.standing.length, 30000)) throw Error(`${name} is not in: ${c.closed}`)
  return c
}
const run = Date.now().toString(36)
const of = (c, def) => [...c.spawns.values()].filter((s) => s.data === def && len3(sub(c.ents.get(s.entityId)?.pos ?? [0, 0, 0], [0, R, 0])) < 200).map((s) => s.entityId) // the test's, not the other capitals'
const at = (c, id) => c.ents.get(id).pos
const away = (c, p) => len3(sub(p, c.me().pos))
async function go (c, p, near = 1) {
  const there = () => p.map((x) => x * len3(c.me().pos) / len3(p))
  c.steer = walkTo(c, there, near)
  const ok = await until(() => away(c, there()) <= near + 0.3, 40000)
  c.steer = still
  return ok
}
const pledge = async (c, npc, join) => { const r = await c.cmd(OP.PLEDGE, { npc, join }); return { status: r?.status, ...r?.body } }
const last = (c) => c.standing.at(-1)
const hitBy = (c, on, by, from) => c.hits.slice(from).filter((h) => h.on === on && by.includes(h.by)).length

try {
  await start()
  let a = await joins('member')
  const b = await joins('guest')
  const [compact] = of(a, 'npc.compact.recruiter'), [league] = of(a, 'npc.league.recruiter'), [store] = of(a, 'npc.league.quartermaster')
  const [foe] = of(a, 'npc.compact.gunner'), [own] = of(a, 'npc.league.gunner')

  // 1
  check('who joins is told of no faction', J(last(a)) === J({ faction: '', left: 0, rank: 0, standing: { assembly: 0, compact: 0, league: 0 } }), J(last(a)))

  // 2
  let r = await pledge(a, league, true)
  check('too far from the recruiter', r.status === 3 && r.reason === 'out_of_range', J(r))
  r = await pledge(a, store, true)
  check('the quartermaster takes nobody', r.status === 3 && r.reason === 'wrong_npc', J(r))
  await go(a, at(a, league), 2)
  r = await pledge(a, league, false)
  check('nobody leaves without a faction', r.status === 3 && r.reason === 'wrong_npc', J(r))

  // 3
  r = await pledge(a, league, true)
  check('C300 joins the League', r.status === 0 && r.faction === 'league' && r.standing.league === 0, J(r))
  check('the event says so', await until(() => last(a).faction === 'league'), J(last(a)))
  check('a bystander sees whose they are', await until(() => b.worn.get(a.id) === 'league'), J([...b.worn]))
  const late = await joins('late')
  check('so does who comes later', await until(() => late.worn.get(a.id) === 'league'), J([...late.worn]))
  late.ws.close()
  r = await pledge(a, league, true)
  check('one faction at a time', r.status === 3 && r.reason === 'already', J(r))

  // 4: both stand at one spot, 32 m from the start and 43 m from the Compact's gunner
  await Promise.all([go(b, flat(31, 6)), go(a, flat(32, 0))])
  let m = b.hits.length
  check('the Compact shoots at a member of the League', await until(() => hitBy(b, a.id, [foe], m) > 0, 15000), `${away(a, at(a, foe)).toFixed(0)} m away`)
  check('and not at the guest beside them', hitBy(b, b.id, [foe], 0) === 0)
  await go(a, flat(0, 0))
  await go(a, flat(-38, 0))
  m = a.hits.length
  await sleep(4000)
  check('the League lets its member stand', hitBy(a, a.id, [own], 0) === 0, `${away(a, at(a, own)).toFixed(0)} m away`)

  // 5
  await go(b, flat(0, 0))
  await go(b, flat(-36, 5))
  await sleep(3000)
  check('and a guest', hitBy(b, b.id, [own], 0) === 0)
  const gun = (await b.cmd(OP.INVENTORY)).body.inventory.find((x) => x.item === 'weapon.pulse')
  await b.cmd(OP.EQUIP, { item: gun.item, uid: gun.uid, slot: 'primary' })
  await b.cmd(OP.RELOAD)
  await sleep(3000)
  for (let i = 0; i < 40 && hitBy(b, own, [b.id], 0) === 0; i++) {
    const p = at(b, own), dir = norm3(sub(add(p, norm3(p).map((x) => x * 1.15)), add(b.me().pos, norm3(b.me().pos).map((x) => x * 1.6))))
    b.steer = () => [[0, 0, ...dir], ACTION.AIM]
    await sleep(150)
    const f = Buffer.alloc(14); f.writeUInt16LE(b.seq, 0); dir.forEach((x, k) => f.writeFloatLE(x, 2 + 4 * k))
    b.ws.send(frame(MSG.FIRE, f))
  }
  b.steer = still
  check('the guest hits the guard', hitBy(b, own, [b.id], 0) > 0)
  check('and is shot at for it', await until(() => hitBy(b, b.id, [own], 0) > 0, 15000))
  check('who only stands there is not', hitBy(a, a.id, [own], 0) === 0)

  // 6
  const guards = of(b, 'npc.compact.guard'), [raider] = of(b, 'npc.raider.guard')
  check('guards and a raider shoot at each other', await until(() => hitBy(a, raider, guards, 0) > 0 && guards.some((g) => hitBy(a, g, [raider], 0) > 0), 40000),
    `${hitBy(a, raider, guards, 0)} hits on the raider, ${guards.reduce((n, g) => n + hitBy(a, g, [raider], 0), 0)} by it`)
  check('and no guard at its own', guards.every((g) => hitBy(a, g, guards, 0) === 0))

  // 7
  a.ws.close()
  await until(() => a.closed)
  await sleep(1500)
  a = await joins('member')
  check('C300 the faction outlives a reconnect', last(a).faction === 'league' && a.worn.get(a.id) === 'league', J(last(a)))
  for (const c of [a, b]) c.ws.close()
  await stop()
  await start()
  a = await joins('member')
  check('C300 and a restart', last(a).faction === 'league', J(last(a)))

  // 8: somebody new, for a member comes back in its own capital, and that has no recruiter in this world
  a.ws.close()
  a = await joins('leaver')
  await go(a, at(a, of(a, 'npc.league.recruiter')[0]), 2)
  await pledge(a, of(a, 'npc.league.recruiter')[0], true)
  const id = (def) => of(a, def)[0]
  await go(a, at(a, id('npc.compact.recruiter')), 2)
  r = await pledge(a, id('npc.compact.recruiter'), false)
  check('only its own recruiter lets a member go', r.reason === 'wrong_npc', J(r))
  await go(a, at(a, id('npc.league.recruiter')), 2)
  r = await pledge(a, id('npc.league.recruiter'), false)
  check('C300 leaving costs 30', r.status === 0 && r.faction === '' && r.standing.league === -30, J(r))
  check('the event has when', await until(() => last(a).faction === '' && last(a).standing.league === -30 && Math.abs(last(a).left - Date.now() / 1000) < 60), J(last(a)))
  check('and everybody is told', await until(() => a.worn.get(a.id) === ''))
  r = await pledge(a, id('npc.league.recruiter'), true)
  check('the League does not take them back', r.reason === 'standing', J(r))
  await go(a, at(a, id('npc.compact.recruiter')), 2)
  r = await pledge(a, id('npc.compact.recruiter'), true)
  check('and nobody else for a day', r.reason === 'too_soon', J(r))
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
