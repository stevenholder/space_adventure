#!/usr/bin/env node
/**
 * t75: the first 60 Energy Cells at Hearthfall, the League's home on Cinderbank, over the wire
 * (docs/visual/frontier/HOME-MANUFACTURING-OPUS.md H1, H2; #760).
 *
 * Nothing is given: no SA_START, no time scale. A new account's character leaves the orbital
 * station the short way, with what the game gives everybody there, one Pocket Pulser and 24
 * cells. It digs one sulfur and one carbon with its hands, shoots three animals of the herd to
 * the east for six scrap, makes powder at the public forge and the rest in its hands. The test
 * counts what that took: metres, seconds, shots, health.
 *
 * Beside it a guest, who has not been on the station and has nothing at all, asks in the city
 * for a weapon and gets none: without the station's pistol the six scrap are out of reach.
 *
 * The station is over Haven. The test takes its character from there to Cinderbank by starting
 * the other planet's server on the same database; in the game one flies, and that way is not in
 * the times here.
 *
 * Self-contained: SA_SERVER_BIN skips the build, SA_PORT (default 18300) is its port.
 *   node test/t75-first-cells.mjs          about 3 minutes, most of it on foot
 */
import { spawn, execFileSync } from 'node:child_process'
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { EVENT, MSG, OP, decodeCraftEnd, frame, len3, norm3, dot3 } from './lib/wire.mjs'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const port = Number(process.env.SA_PORT ??= '18300') // pilot.mjs reads it too
if (port === 18080) throw Error('18080 is the kind cluster')
const { play, until, sleep, sub, add, walkAround } = await import('./lib/pilot.mjs')

const dir = mkdtempSync(join(tmpdir(), 't75-'))
const J = JSON.stringify, began = Date.now()
const checks = []
const check = (name, ok, detail = '') => {
  checks.push({ name, ok: !!ok, detail })
  console.log(`${ok ? 'PASS' : 'FAIL'} ${((Date.now() - began) / 1000).toFixed(0).padStart(4)} s  ${name}${detail ? '  ' + detail : ''}`)
  return !!ok
}
const must = (name, ok, detail) => { if (!check(name, ok, detail)) throw Error(name) }

// ---- the server --------------------------------------------------------------
const bin = process.env.SA_SERVER_BIN ?? join(dir, 'server')
if (!process.env.SA_SERVER_BIN) execFileSync('go', ['build', '-o', bin, './cmd/server'], { cwd: join(root, 'server'), stdio: 'inherit' })
let server = null, log = ''
/** The server of one planet, on the database of the run. */
async function serve (world) {
  await stop()
  const env = { ...process.env, SA_WORLD: world, SA_GUESTS: '1', DATABASE_URL: `sqlite://${join(dir, 't75.db')}` }
  for (const k of ['SA_START', 'SA_TIME_SCALE', 'SA_CARRY_KG', 'SA_ORBITAL_TRAINING']) delete env[k]
  server = spawn(bin, ['-listen', `127.0.0.1:${port}`, '-metrics', ''], { cwd: join(root, 'server'), env, stdio: ['ignore', 'pipe', 'pipe'] })
  for (const s of [server.stdout, server.stderr]) s.on('data', (b) => { log = (log + b).slice(-4000) })
  for (let i = 0; i < 300 && server.exitCode === null; i++) {
    try { if ((await fetch(base + '/healthz')).ok) return } catch {}
    await sleep(100)
  }
  throw Error(`the server of ${world} did not start`)
}
async function stop () {
  if (!server || server.exitCode !== null) return
  server.kill('SIGTERM')
  await new Promise((resolve) => server.once('exit', resolve))
}
const base = `http://127.0.0.1:${port}`

async function post (path, body, bearer) {
  const r = await fetch(base + path, { method: 'POST', body: J(body), headers: { 'Content-Type': 'application/json', 'X-Requested-With': 't75', ...(bearer ? { Authorization: `Bearer ${bearer}` } : {}) } })
  if (!r.ok) throw Error(`${path}: ${r.status} ${await r.text()}`)
  return r.headers.get('content-type')?.includes('json') ? r.json() : null
}

// ---- a player ------------------------------------------------------------------
const R = 1500
/** Metres east and north of the square, as docs/WORLDS.md has them. */
const local = (p) => [p[0] / p[1] * R, p[2] / p[1] * R].map((v) => v.toFixed(0)).join()
const flat = (a, b) => { const up = norm3(b), d = sub(a, b), k = dot3(d, up); return len3(d.map((x, i) => x - k * up[i])) }

function player (name, token) {
  const c = play(name, token)
  Object.assign(c, { walked: 0, gathers: [], crafts: [], hits: [], dead: new Set(), shots: 0, held: null, least: 100, kinds: new Map() })
  c.onEvent = (e) => {
    const b = Buffer.from(e.data)
    if (e.eventId === EVENT.GATHER_END) c.gathers.push(JSON.parse(b.toString()))
    if (e.eventId === EVENT.CRAFT_END) c.crafts.push(decodeCraftEnd(b))
    if (e.eventId === EVENT.HIT && b.readUInt32LE(0) === c.id) c.hits.push(e.entityId)
    if (e.eventId === EVENT.DEATH) c.dead.add(e.entityId)
    if (e.eventId === EVENT.SHOT_FIRED && e.entityId === c.id) c.shots++
  }
  let last = null
  c.watch = setInterval(() => {
    const me = c.me()
    if (!me) return
    if (last && len3(sub(me.pos, last)) < 5) c.walked += len3(sub(me.pos, last))
    last = me.pos
    c.least = Math.min(c.least, me.health)
  }, 50)
  c.bag = async () => (await c.cmd(OP.INVENTORY)).body
  c.has = async (item) => ((await c.bag()).inventory ?? []).filter((s) => s.item === item).reduce((n, s) => n + s.qty, 0)
  c.of = (def) => [...c.spawns.values()].filter((s) => s.data === def && c.ents.has(s.entityId)).map((s) => s.entityId)
  /** The one of def nearest to a point. */
  c.near = (def, at) => c.of(def).sort((a, b) => len3(sub(c.ents.get(a).pos, at)) - len3(sub(c.ents.get(b).pos, at)))[0]
  const eye = () => { const p = c.me().pos; return add(p, norm3(p).map((x) => x * 1.7)) }
  c.at = (id, high) => { const p = c.ents.get(id).pos; return norm3(sub(add(p, norm3(p).map((x) => x * high)), eye())) }
  c.look = async (id, high) => { c.steer = () => [[0, 0, ...(c.ents.has(id) ? c.at(id, high) : [0, 0, 1])], 0]; await sleep(300) }
  /** Along points east and north of the square, to within 2 m of each. */
  c.via = async (points) => {
    for (const [e, n] of points) {
      const to = norm3([e, R, n]).map((x) => x * R)
      c.steer = walkAround(c, () => to, 1.5)
      if (!await until(() => flat(to, c.me().pos) <= 2, 90000)) return false
    }
    return true
  }
  c.goTo = async (id, near, high = 0.6, ms = 120000) => {
    const at = () => c.ents.get(id)?.pos ?? c.me().pos
    c.steer = walkAround(c, at, near)
    const ok = await until(() => flat(at(), c.me().pos) <= near, ms)
    await c.look(id, high)
    return !!ok
  }
  return c
}

/** Through the orbital station without its lessons: the gate, "skip", the dock, aboard. */
async function leaveStation (c) {
  let room = null
  c.ws.addEventListener('message', (ev) => { const b = Buffer.from(ev.data); if (b.readUInt16LE(0) === 0x0014) room = JSON.parse(b.subarray(2).toString()) })
  const say = (o) => c.ws.send(frame(0x0014, Buffer.from(J(o))))
  await until(() => room)
  let x = room.X
  const go = async (to) => { while (x < to) { x = Math.min(to, x + 0.8); say({ Action: 'move', X: x, Z: 18 }); await sleep(130) } }
  await go(18.5)
  say({ Action: 'skip' })
  await until(() => room.Step === 'skipped')
  await go(38.5)
  say({ Action: 'board' })
  return !!await until(() => c.hellos === 2 && c.me() && c.defs, 15000)
}

const legs = []
/** Does what, and writes down how far and how long it was. */
async function leg (name, what) {
  const t = Date.now(), m = c.walked
  const out = await what()
  legs.push({ name, metres: Math.round(c.walked - m), seconds: Math.round((Date.now() - t) / 100) / 10 })
  return out
}

// Round the blocks of the east side, as TestHomeNodesWalked finds them; a straight line ends in a yard.
const OUT = [[50, 50], [58, 60], [95, 100], [103, 112], [103, 150], [118, 153], [138, 142]], BACK = [[212, 13], [201, -3], [192, -23], [103, -21], [63, -18], [14, -13]]

async function dig (def, item, from, by = []) {
  const node = c.near(def, from)
  const there = await leg(`to ${def} at (${local(c.ents.get(node).pos)})`, async () => await c.via(by) && c.goTo(node, 2))
  must(`at the ${def}`, there, `(${local(c.me().pos)})`)
  const n = c.gathers.length
  const r = await c.cmd(OP.GATHER, { node })
  must(`it is dug with bare hands`, r?.status === 0 && r.body.hand, J(r?.body))
  await leg(`dig one ${item}`, () => until(() => c.gathers.length > n, 15000))
  must(`one ${item}`, c.gathers[n]?.item === item && await c.has(item) === 1, J(c.gathers[n]))
  return node
}

/** Shoots animals of the herd until there are as many scrap, and takes what they drop. */
async function hunt (def, scrap) {
  let seq = 0, kills = 0
  await c.cmd(OP.RELOAD)
  await sleep(1600)
  while (await c.has('mat.scrap') < scrap && c.me().health > 0) {
    const alive = c.of(def).filter((id) => !c.dead.has(id) && c.ents.get(id).health > 0)
    const id = alive.sort((a, b) => flat(c.ents.get(a).pos, c.me().pos) - flat(c.ents.get(b).pos, c.me().pos))[0]
    if (!id) return { kills, why: 'no animal left' }
    if (flat(c.ents.get(id).pos, c.me().pos) > 12) c.steer = walkAround(c, () => c.ents.get(id)?.pos ?? c.me().pos, 11)
    await until(() => flat(c.ents.get(id).pos, c.me().pos) <= 12, 20000)
    c.steer = () => [[0, 0, ...(c.ents.has(id) ? c.at(id, 0.7) : [0, 0, 1])], 0]
    for (const end = Date.now() + 20000; !c.dead.has(id) && c.ents.get(id)?.health > 0 && Date.now() < end;) {
      const b = Buffer.alloc(14), d = c.at(id, 0.7), n = c.shots
      b.writeUInt16LE(++seq & 0xffff, 0); d.forEach((v, i) => b.writeFloatLE(v, 2 + 4 * i))
      c.ws.send(frame(MSG.FIRE, b))
      await sleep(260)
      if (c.shots === n) { // empty, or nothing to load
        const r = await c.cmd(OP.RELOAD)
        if (r?.status !== 0 && r?.body?.reason === 'no_ammo') return { kills, why: 'no cells left' }
        await sleep(1600)
      }
    }
    kills++
    const body = await until(() => [...c.spawns.values()].filter((s) => s.entityType === 6 && c.ents.has(s.entityId)).sort((a, b) => flat(c.ents.get(a.entityId).pos, c.me().pos) - flat(c.ents.get(b.entityId).pos, c.me().pos))[0], 3000)
    if (!body) return { kills, why: 'it left nothing' }
    // Whoever still comes is shot first: a body does not run away.
    if (c.of(def).some((o) => !c.dead.has(o) && c.ents.get(o).health > 0 && flat(c.ents.get(o).pos, c.me().pos) < 8)) { c.later = [...(c.later ?? []), body.entityId]; if (kills < scrap / 2) continue }
    for (const it of new Set([...(c.later ?? []), body.entityId])) {
      if (!c.spawns.has(it)) continue
      await c.goTo(it, 1.5, 0.3, 20000)
      const r = await c.cmd(OP.LOOT, { target: it })
      if (r?.status !== 0) return { kills, why: `loot: ${J(r?.body)}` }
    }
    c.later = []
  }
  return { kills, why: c.me().health > 0 ? '' : 'killed' }
}

async function make (recipe, qty) {
  const n = c.crafts.length
  const r = await c.cmd(OP.CRAFT, { npc: 0, recipe, qty })
  must(`${recipe} in the hands`, r?.status === 0, J(r?.body))
  await until(() => c.crafts.length >= n + qty, 30000)
  return c.crafts.slice(n)
}

let c, g
async function run () {
  // ---- with what everybody gets on the station, which is over Haven
  await serve('haven')
  const who = { email: `t75-${began}@example.com`, password: 'first-sixty-cells' }
  await post('/api/register', who)
  const { session } = await post('/api/game-login', who)
  const hero = await post('/api/characters', { name: `Cell${began % 1e6}`, body: 'char.player' }, session)
  c = player(hero.name, hero.token)
  must('a new character leaves the station and lands on Haven', await leaveStation(c))
  c.ws.close(); clearInterval(c.watch)
  await until(() => c.closed)
  await serve('cinderbank') // the flight, which is not what this is about

  // ---- with nothing at all
  g = player('guest', `t75-guest-${began}`)
  must('a guest on the square', await until(() => g.me() && g.defs, 20000))
  const bare = await g.bag()
  check('has no credits and only the undersuit', bare.credits === 0 && bare.inventory.map((s) => s.item).join() === 'undersuit.standard', J(bare.inventory.map((s) => s.item)))
  const shop = g.of('npc.quartermaster')[0]
  await g.goTo(shop, 2, 1.6, 30000)
  const asked = [await g.cmd(OP.SHOP_LIST, { npc: shop }), await g.cmd(OP.SHOP_BUY, { npc: shop, item: 'weapon.sidearm', qty: 1 }), await g.cmd(OP.SHOP_SELL, { npc: shop, item: 'undersuit.standard', qty: 1 })]
  check('the quartermaster of Hearthfall sells nothing and buys nothing', asked.every((r) => r?.body?.reason === 'no_stock'), J(asked.map((r) => r?.body)))
  check('nobody else there keeps a shop', ![...g.spawns.values()].some((s) => ['shop', 'store'].includes(g.defs.npcs[s.data]?.kind)), [...new Set([...g.spawns.values()].map((s) => g.defs.npcs[s.data]?.kind).filter(Boolean))].join())
  g.ws.close(); clearInterval(g.watch)

  // ---- with a pistol
  c = player(hero.name, hero.token)
  must('the new character is at Hearthfall', await until(() => c.me() && c.defs && c.of('npc.forge').length, 20000), c.me() && `(${local(c.me().pos)})`)
  const start = await c.bag(), had = await c.has('ammo.cell')
  must('with a Pocket Pulser in hand and 24 cells, and no credits', start.credits === 0 && start.equipped.primary?.item === 'weapon.sidearm' && had === 24,
    J(start.inventory.map((s) => `${s.qty} ${s.item}`)))
  const others = start.inventory.map((s) => s.item).filter((i) => !['undersuit.standard', 'weapon.sidearm', 'ammo.cell'].includes(i))
  check('and nothing else', others.length === 0, others.join())

  const t0 = Date.now(), m0 = c.walked
  const east = norm3([170, R, 140]).map((x) => x * R) // on the herd's side of the city
  await dig('node.sulfur', 'mat.sulfur', east, OUT)
  await dig('node.carbon', 'mat.carbon', c.me().pos)
  const herd = c.near('mob.blob.cactoro', c.me().pos)
  must('at the herd', await leg(`to the herd at (${local(c.ents.get(herd).pos)})`, async () => {
    c.steer = walkAround(c, () => c.ents.get(herd).pos, 16)
    return until(() => flat(c.ents.get(herd).pos, c.me().pos) <= 17, 60000)
  }))
  const got = await leg('shoot and search', () => hunt('mob.blob.cactoro', 6))
  const scrap = await c.has('mat.scrap'), left = await c.has('ammo.cell')
  must('six scrap from its animals', scrap >= 6, `${scrap} scrap from ${got.kills} kills, ${c.shots} shots, ${c.hits.length} hit, health down to ${c.least} ${got.why}`)
  const forge = c.of('npc.forge')[0]
  must('back at the forge', await leg('to the forge', async () => await c.via(BACK) && c.goTo(forge, 2, 0.9)), `(${local(c.me().pos)})`)
  const order = await c.cmd(OP.CRAFT, { npc: forge, recipe: 'recipe.mat.powder', qty: 1 })
  must('it takes the sulfur and the carbon', order?.status === 0, J(order?.body))
  await leg('powder at the forge', () => sleep(order.body.forge.Remaining * 1000 + 100))
  const took = await c.cmd(OP.CRAFT, { npc: forge, collect: true })
  must('two powder', took?.status === 0 && await c.has('mat.powder') === 2, J(took?.body))
  await leg('sort the parts', () => make('recipe.mat.parts', 2))
  const cells = await leg('make the cells', () => make('recipe.cells', 2))
  const sum = cells.filter((e) => e.reason === 'done' && e.item === 'ammo.cell').reduce((n, e) => n + e.qty, 0)
  const now = await c.has('ammo.cell')
  check('60 Energy Cells made', sum >= 60 && now === left + sum, `${sum} made, ${now} in the bag, ${left} of the 24 were left`)
  const over = await Promise.all(['mat.sulfur', 'mat.carbon', 'mat.powder', 'mat.parts'].map((i) => c.has(i)))
  check('and nothing but scrap over', over.every((n) => n === 0) && await c.has('mat.scrap') === scrap - 6, `${scrap - 6} scrap`)

  const total = { metres: Math.round(c.walked - m0), minutes: Math.round((Date.now() - t0) / 6000) / 10, kills: got.kills, shots: c.shots, hits: c.hits.length, least_health: c.least, scrap, cells: sum }
  for (const l of legs) console.log(`  ${l.name.padEnd(42)} ${String(l.metres).padStart(4)} m ${l.seconds.toFixed(1).padStart(6)} s`)
  console.log(`  ${'all of it'.padEnd(42)} ${String(total.metres).padStart(4)} m ${total.minutes.toFixed(1).padStart(6)} min`)
  writeFileSync(join(root, 'test/out/t75-first-cells.json'), J({ checks, legs, total }, null, 1) + '\n')
}

await run().catch((e) => { check('ran to the end', false, e.message); console.log(log.split('\n').slice(-8).join('\n')) })
for (const p of [c, g]) if (p) { clearInterval(p.watch); p.ws.close() }
await stop()
rmSync(dir, { recursive: true, force: true })
const fails = checks.filter((k) => !k.ok).length
console.log(`OVERALL: ${fails ? 'FAIL' : 'PASS'} (${checks.length} checks)`)
process.exit(fails ? 1 : 0)
