#!/usr/bin/env node
/**
 * t73: the first evening of somebody new on the Contested Frontier, over the wire, on the whole
 * planet as it is shipped (docs/FRONTIER-WAR.md; #546).
 *
 * They join the Compact at Meridian Gate, draw a freight truck, load it at the counter, drive it
 * 5 km through Verge and Rainward to Marrow Bridge, take the bridge, sell their cases there, are
 * killed, come back at the bridge, and drive the truck home.
 *
 * The planet's files are used as they are, but for two things: the raiders of X1 are not there
 * (one person does not beat twelve), and one stands down the road to the League as somebody to be
 * killed by. Somebody new has no credits; SA_START gives them some.
 *
 * The ways come from the server's own roads (TestEveningWays writes them, 1 to 2 minutes). A
 * driver here steers as the tour does: at a point ahead in the right lane, slower before a
 * bend, and behind a truck that is slower.
 *
 * Self-contained: SA_SERVER_BIN skips the build, SA_PORT (default 18300), SA_EVENING a file
 * TestEveningWays wrote before.
 */
import { spawn, execFileSync } from 'node:child_process'
import { cpSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { OP, EVENT, MSG, TYPE_VEHICLE, SEAT, encodeBoard, frame, quatRotate, norm3, len3, dot3 } from './lib/wire.mjs'
import { play, until, sleep, sub, still, stepOut } from './lib/pilot.mjs'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const port = Number(process.env.SA_PORT ?? 18300)
if (port === 18080) throw Error('18080 is the kind cluster')
const dir = mkdtempSync(join(tmpdir(), 't73-'))
const bin = process.env.SA_SERVER_BIN ?? join(dir, 'server')
if (!process.env.SA_SERVER_BIN) execFileSync('go', ['build', '-o', bin, './cmd/server'], { cwd: join(root, 'server'), stdio: 'inherit' })
const db = `sqlite://${join(dir, 't73.db')}`
const J = JSON.stringify
const CASES = 20

const world = join(dir, 'world')
cpSync(join(root, 'server/data/frontier'), world, { recursive: true })
const bridge = JSON.parse(readFileSync(join(world, 'sites/X1.json')))
writeFileSync(join(world, 'sites/X1.json'), J({ ...bridge, people: bridge.people.filter((p) => !p.def.startsWith('npc.raider.')) }))

const file = process.env.SA_EVENING ?? join(dir, 'ways.json')
if (!process.env.SA_EVENING) {
  execFileSync('go', ['test', '-count=1', './internal/server', '-run', '^TestEveningWays$'], { cwd: join(root, 'server'), stdio: 'inherit', env: { ...process.env, SA_EVENING: file } })
}
const ways = JSON.parse(readFileSync(file))
writeFileSync(join(world, 'zones/lone.json'), J({ id: 'lone', origin_dir: norm3(ways.lone.at.at(-1)), security: 'contested', entities: [{ type: 'npc', pos: [0, 0, 0], yaw: 0, def: 'npc.raider.gunner' }] }))

let failed = 0
const began = Date.now()
const clock = () => `${((Date.now() - began) / 1000).toFixed(0)} s`
const check = (name, ok, detail = '') => { if (!ok) failed++; console.log(`${ok ? 'PASS' : 'FAIL'} ${clock().padStart(6)} ${name}${detail ? '  ' + detail : ''}`); return !!ok }
const must = (name, ok, detail) => { if (!check(name, ok, detail)) throw Error(name) }

let server = null, log = ''
async function start () {
  server = spawn(bin, ['-listen', `127.0.0.1:${port}`, '-metrics', ''], {
    cwd: join(root, 'server'), stdio: ['ignore', 'pipe', 'pipe'],
    env: { ...process.env, SA_WORLD: world, SA_GUESTS: '1', SA_START: 'credits=1000', DATABASE_URL: db, SA_ORBITAL_TRAINING: '0' }
  })
  for (const s of [server.stdout, server.stderr]) s.on('data', (b) => { log = (log + b).slice(-4000) })
  for (let i = 0; i < 1800 && server.exitCode === null; i++) { await sleep(100); try { if ((await fetch(`http://127.0.0.1:${port}/healthz`)).ok && server.exitCode === null) return } catch {} }
  throw Error('server did not start')
}
const stop = () => new Promise((r) => { if (!server || server.exitCode !== null) return r(); server.once('exit', r); server.kill('SIGTERM') })

const flat = (d, up) => { const k = dot3(d, up); return d.map((x, i) => x - k * up[i]) }
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
const away = (a, b) => len3(sub(a, b))
const clamp = (x, m = 1) => Math.max(-m, Math.min(m, x))

/** Walks along way, and says where it got to. */
async function walk (c, way, ms = 180000, there = () => false) {
  let i = 0, stuck = 0, side = 0
  c.steer = () => {
    const p = c.me().pos, up = norm3(p)
    while (i < way.at.length - 1 && len3(flat(sub(way.at[i], p), up)) < 0.7) i++
    const d = flat(sub(way.at[i], p), up), end = i === way.at.length - 1 && len3(d) < 0.5
    stuck = !end && len3(c.me().vel) < 0.3 ? stuck + 1 : 0
    if (stuck > 20) { side = 8; stuck = 0 }
    return [[side-- > 0 ? 1 : 0, end ? 0 : 1, ...norm3(d)], 0]
  }
  const ok = await until(() => c.died || there() || i === way.at.length - 1 && len3(flat(sub(way.at[i], c.me().pos), norm3(c.me().pos))) < 0.8, ms)
  c.steer = still
  return { ok: ok && !c.died, at: `point ${i} of ${way.at.length}, ${away(c.me().pos, way.at.at(-1)).toFixed(1)} m from its end` }
}

const STEER = 3 // rad/s for each radian it is off
/** Drives along way: a road by its pace, a yard at a walk and with its reverses. */
async function drive (c, way, ms) {
  let i = 0, best = 0, since = Date.now(), slowed = 0, stands = 0, longest = 0, far = 0, done = false
  const last = way.at.length - 1, road = !!way.pace, gap = way.at.map((p, k) => k ? away(p, way.at[k - 1]) : 0)
  c.steer = () => {
    const car = c.ship()
    if (!car || done) return [[0, 0, 0, 0], 0]
    const p = car.pos, up = norm3(p), nose = quatRotate(car.quat, [0, 0, 1]), v = dot3(car.vel, nose)
    // The nearest point of what is next, but never over a change of gear.
    let end = last
    if (!road) for (let k = i + 1; k <= last; k++) if (way.back[k] !== way.back[Math.min(i + 1, last)]) { end = k - 1; break }
    let from = i
    for (let k = i; k <= Math.min(end, i + 12); k++) if (away(way.at[k], p) < away(way.at[from], p)) from = k
    i = from
    far = Math.max(far, len3(flat(sub(way.at[i], p), up)))
    const back = !road && way.back[Math.min(i + 1, last)]
    if (i >= end || !road && i >= end - 1 && dot3(sub(way.at[end], p), nose) * (back ? -1 : 1) < 0.2) {
      if (end === last) { done = true; return [[0, 0, 0, 0], 0] }
      if (Math.abs(v) > 0.4) return [[clamp(-v), 0, 0, 0], 0]
      i = end + 1
    }
    let ahead = road ? Math.max(6, Math.min(12, 0.7 * v)) : 2.4, aim = i
    while (aim < end && ahead > 0) ahead -= gap[++aim]
    const d = flat(sub(way.at[aim], p), up)
    const face = back ? nose.map((x) => -x) : nose
    const off = Math.atan2(dot3(cross(up, face), d), dot3(face, d)) // to the left
    let goal = road ? Math.min(way.pace[i], Math.sqrt(1 + 4 * gap.slice(i, i + 80).reduce((a, x) => a + x, 0) * (last - i < 80 ? 1 : 100))) : 2.5
    if (Math.abs(off) > 0.5) goal = Math.min(goal, 3)
    for (const [id, s] of c.spawns) { // behind who is slower, and not into who stands
      const o = c.ents.get(id)
      if (s.entityType !== TYPE_VEHICLE || !o || id === car.id) continue
      const to = sub(o.pos, p), on = dot3(to, nose), beside = Math.abs(dot3(to, norm3(cross(nose, up))))
      if (road && on > 0 && on < 45 && beside < 2.9) { goal = Math.min(goal, Math.max(0, dot3(o.vel, nose) + (on - 16) * 0.4)); slowed++ }
    }
    if (i > best) { best = i; since = Date.now() }
    if (Math.abs(v) < 0.3) stands++; else stands = 0
    longest = Math.max(longest, stands)
    const push = back ? -clamp((goal + v) * 0.8) : clamp((goal - v) * 0.8)
    const out = [!back && v < 0.5 ? Math.max(0, push) : push, clamp(-off * STEER / c.rate), 0, 0] // mode 2: throttle, then steer to the right
    c.wheel = `throttle ${out[0].toFixed(2)}, steer ${out[1].toFixed(2)}, ${v.toFixed(1)} m/s${back ? ' back' : ''} at ${J(car.pos)}`
    return [out, 0]
  }
  const t = Date.now()
  await until(() => done || !c.ship() || c.died || Date.now() - since > 45000, ms)
  await sleep(300)
  c.steer = () => [[c.ship() ? clamp(-dot3(c.ship().vel, quatRotate(c.ship().quat, [0, 0, 1]))) : 0, 0, 0, 0], 0]
  await sleep(1500)
  return { ok: done, s: (Date.now() - t) / 1000 - 1.8, at: `point ${i} of ${last}, at most ${far.toFixed(1)} m beside it, stood ${(longest / 20).toFixed(1)} s, ${(slowed / 20).toFixed(0)} s behind somebody${done ? '' : ', ' + c.wheel}` }
}

async function board (c, id) {
  const n = c.seats.length
  c.ws.send(frame(MSG.BOARD, encodeBoard(id, 1)))
  await until(() => c.seats.length > n)
  c.mode = 2
  c.steer = () => [[0, 0, 0, 0], 0]
  return c.seats[n]?.result === SEAT.GRANTED && !!await until(() => c.ship(), 2000)
}
const ask = async (c, op, body) => { const r = await c.cmd(op, body); return { status: r?.status, ...r?.body } }
const held = (r) => (r.hold ?? []).filter((x) => x.item === 'freight.supply').reduce((n, x) => n + x.qty, 0)

try {
  await start()
  const c = play('newcomer', `t73-${Date.now().toString(36)}`, '?pack=1&war=1')
  Object.assign(c, { places: {}, standing: [], died: 0, hits: 0 })
  c.onWar = (w) => { if (w.full) c.places = {}; for (const [id, p] of Object.entries(w.places ?? {})) c.places[id] = { ...c.places[id], ...p } }
  c.onEvent = (e) => {
    if (e.eventId === EVENT.STANDING) c.standing.push(JSON.parse(Buffer.from(e.data).toString()))
    if (e.eventId === EVENT.HIT && e.entityId === c.id) c.hits++
    if (e.eventId === EVENT.DEATH && e.entityId === c.id) c.died++
  }
  must('joins at Meridian Gate', await until(() => c.me() && c.defs && c.places.X1 && c.standing.length, 90000), c.closed ?? '')
  const first = c.standing.at(-1)
  check('with no faction', first.faction === '', J(first))

  let w = await walk(c, ways.pledge)
  const recruiter = [...c.spawns.values()].find((s) => s.data === 'npc.compact.recruiter' && c.ents.has(s.entityId))?.entityId
  let r = await ask(c, OP.PLEDGE, { npc: recruiter, join: true })
  must('joins the Compact', w.ok && r.status === 0 && r.faction === 'compact', J(r) + ' ' + w.at)

  w = await walk(c, ways.counter)
  must('walks to the counter', w.ok, w.at)
  r = await ask(c, OP.DRAW, { place: 'C0', vehicle: 'vehicle.truck.neutral' })
  const truck = r.entity
  must('draws a truck', r.status === 0 && await until(() => c.ents.get(truck), 5000), J(r))
  const row = c.defs.vehicles?.find((v) => v.id === 'vehicle.truck.neutral')
  c.rate = row?.drive?.steer || 1.2
  check('in the bay the way starts at', away(c.ents.get(truck).pos, ways.bay.at[0]) < 3, `${away(c.ents.get(truck).pos, ways.bay.at[0]).toFixed(1)} m`)
  r = await ask(c, OP.FREIGHT, { place: 'C0', good: 'supply', qty: 0 })
  const purse = r.credits
  r = await ask(c, OP.FREIGHT, { place: 'C0', good: 'supply', qty: CASES, vehicle: truck })
  must(`buys ${CASES} cases into its hold`, r.status === 0 && held(r) === CASES, `${purse} to ${r.credits} CR ${r.reason ?? ''}`)
  const paid = purse - r.credits, left = Date.now()

  // Out
  let truckAt = c.ents.get(truck).pos
  c.steer = () => [[0, away(truckAt, c.me().pos) > 5 ? 1 : 0, ...norm3(flat(sub(truckAt, c.me().pos), norm3(c.me().pos)))], 0]
  await until(() => away(truckAt, c.me().pos) < 7, 30000)
  must('takes the wheel', await board(c, truck), J(c.seats.at(-1)))
  for (const [name, what, ms] of [['bay', 'drives out of the bay', 120000], ['ring', 'round the ring', 180000], ['out', 'and to Marrow Bridge', 900000], ['yard', 'and to its counter', 120000]]) {
    w = await drive(c, ways[name], ms)
    must(what, w.ok, `${w.s.toFixed(0)} s, ${w.at}`)
  }
  must('gets off', await stepOut(c))
  check('Marrow Bridge is not somebody else’s yet', ['', 'compact'].includes(c.places.X1.owner), J([c.places.X1.owner, c.places.X1.bar]))

  // Takes it
  w = await walk(c, ways.capture)
  must('walks to where it is taken', w.ok, w.at)
  const stood = Date.now()
  must('Marrow Bridge is the Compact’s', await until(() => c.places.X1.owner === 'compact', 150000), `${((Date.now() - stood) / 1000).toFixed(0)} s, ${J(c.places.X1.here)}`)
  await until(() => c.standing.at(-1).standing.compact > first.standing.compact, 5000)
  check('and they have standing for it', c.standing.at(-1).standing.compact > (first.standing.compact ?? 0), J(c.standing.at(-1).standing))

  w = await walk(c, ways.sell)
  r = await ask(c, OP.FREIGHT, { place: 'X1', good: 'supply', qty: 0 })
  const before = r.credits
  r = await ask(c, OP.FREIGHT, { place: 'X1', good: 'supply', qty: -CASES, vehicle: truck })
  must('sells the cases there', w.ok && r.status === 0 && held(r) === 0, `${J(r.reason ?? '')} ${w.at}`)
  check('for more than they cost', r.credits - before > paid, `${paid} CR paid, ${r.credits - before} CR got, ${((Date.now() - left) / 60000).toFixed(1)} minutes`)

  // Dies, and comes back
  await walk(c, ways.lone, 90000)
  await until(() => c.died || c.me()?.health === 0, 60000)
  if (!c.died) await c.cmd(OP.GIVE_UP)
  must('a raider down the road kills them', await until(() => c.died, 10000), `${c.hits} hits`)
  r = await ask(c, OP.RESPAWN_AT, { place: 'X1' })
  check('says to come back at the bridge', r.status === 0, J(r))
  must('and does', await until(() => c.me()?.health > 0 && away(c.me().pos, ways.again.at[0]) < 12, 40000), `${away(c.me().pos, ways.again.at[0]).toFixed(0)} m from the place for it`)
  c.died = 0

  // Home
  w = await walk(c, ways.again, 180000, () => c.ents.get(truck) && away(c.ents.get(truck).pos, c.me().pos) < 6)
  must('walks back to the truck', w.ok, w.at)
  must('which is still theirs', await board(c, truck), J(c.seats.at(-1)))
  for (const [name, what, ms] of [['turn', 'turns it round', 120000], ['home', 'and drives home', 900000]]) {
    w = await drive(c, ways[name], ms)
    must(what, w.ok, `${w.s.toFixed(0)} s, ${w.at}`)
  }
  check('nobody died on the way', c.died === 0)
  check('it is one evening', true, `${((Date.now() - began) / 60000).toFixed(1)} minutes in all`)
  c.ws.close()
} catch (e) {
  failed++
  console.log(`FAIL ${e.stack}\n--- server log:\n${log}`)
} finally {
  await stop()
  rmSync(dir, { recursive: true, force: true })
}
console.log(`\nOVERALL: ${failed ? 'FAIL' : 'PASS'}`)
process.exit(failed ? 1 : 0)
