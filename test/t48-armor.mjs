#!/usr/bin/env node
/**
 * t48 — Phase 30 armor that matters, over the wire (docs/ROADMAP.md
 * "Phase 30", docs/GDD.md "Armor and damage", "Weight and carrying",
 * C226–C231). The arithmetic itself (pen vs class, resists, blast spread,
 * NPC worn + natural armor, death wear) is unit-tested in
 * server/internal/sim/armor_test.go and server/internal/server/gear_test.go;
 * this proves the live server sends, enforces and persists it.
 *
 * Self-contained like t47: builds the server, SQLite, accounts (a guest
 * cannot place the bench). SA_START seeds credits, cells, steel plate, a
 * bench and the ship. Phase 33 took the rifle and the Bulwark set off the
 * shelf: a first server run seeds them (KIT) into a carrier K, who drops
 * them at the pad for A to collect (a seed lands at creation, and 54 kg
 * in A's new bag would pin it before step 2).
 *
 * Steps (one PASS/FAIL line each, exit 1 at the FIRST fail):
 *  1 defs: damage type + pen on weapons/melee/throws, armor zones/class/
 *    resist/weight class, every item a weight, the ship's cargo kg.
 *  2 C231 the join's `gear` event: kg = the bag's weight, cap = 40 + 0.3 x
 *    Athletics level, load free, every zone class 0.
 *  3 C226 pick up K's Bulwark pieces; wear only the helmet: head class 4 from the
 *    helmet, torso/arms/legs 0. Wear the suit: torso AND arms class 5.
 *    C231 the heaviest worn class is heavy: sprint x 0.88.
 *  4 C231 three spare suits in the bag: past 1.5 x capacity, pinned (load
 *    2), the body does not move; drop one: over capacity (load 1), a sprint
 *    is refused and the walk is x 0.75.
 *  5 C231 cargo: walk to the owned ship, put a spare suit in its hold (chest_put with the ship's id): load free again,
 *    the sprint comes back at 7.5 x 0.88; the hold's contents read back.
 *  6 C229 weapon wear: 50 shots into the sky cost the rifle 1 durability
 *    (the gear event's inventory).
 *  7 C229 repair at the placed bench: costs ceil(3 x wear) steel plate,
 *    restores to full, dur_max falls by 3 % (rounded, at least 1); a second
 *    repair is refused `full`.
 *  8 restart on the same db: the repaired rifle's dur / dur_max survive
 *    (C229), and the hold still holds the suit (C231).
 *
 * Run (from the repo root):  node test/t48-armor.mjs
 *   SA_SERVER_BIN=<path> skips the build; T48_PORT (default 18148) the port;
 *   T48_DATABASE_URL=postgres://… runs it on Postgres instead of a fresh SQLite file.
 * Budget: about a minute.
 */
import { spawn, execFileSync } from 'node:child_process'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { ACTION, EVENT, OP, instancesOf } from './lib/wire.mjs'

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..')
const START = 'credits=9000,ammo.cell=120,mat.plate.steel=6,structure.bench=1,ship.v1=1'
// Phase 33 took the rifle and the Bulwark set out of the shop. A seed lands
// at character CREATION, and 54 kg of kit in a new bag would pin A before
// step 2's "load free" join; so a kit carrier K is created on a first
// server run with this seed, and drops it at the pad for A to collect.
const KIT = 'weapon.pulse=1,armor.helmet.bulwark=1,armor.suit.bulwark=4'
const PORT = Number(process.env.T48_PORT ?? 18148)
const TYPE_SHIP = 2
const OP_RELOAD = 0x0005
const WALK = 4.5, SPRINT = 7.5, OVER = 0.75, HEAVY = 0.88

// ------------------------------------------------------------------ codec
const enc = new TextEncoder(), dec = new TextDecoder(), u8 = (n) => new Uint8Array(n)
const frame = (t, b) => { const o = u8(2 + b.length); new DataView(o.buffer).setUint16(0, t, true); o.set(b, 2); return o }
function hello (n_, tk) {
  const n = enc.encode(n_), t = enc.encode(tk)
  const b = u8(2 + 4 + n.length + 4 + t.length), d = new DataView(b.buffer)
  d.setUint16(0, 3, true); d.setUint32(2, n.length, true); b.set(n, 6)
  d.setUint32(6 + n.length, t.length, true); b.set(t, 10 + n.length)
  return frame(1, b)
}
function input (v, mask, seq) {
  const b = u8(25), dv = new DataView(b.buffer)
  for (let i = 0; i < 5; i++) dv.setFloat32(i * 4, v[i] ?? 0, true)
  dv.setUint16(20, mask, true); dv.setUint16(22, seq & 0xffff, true)
  return frame(0x0003, b)
}
function cmd (seq, op, body) {
  const d = enc.encode(JSON.stringify(body)), b = u8(8 + d.length), dv = new DataView(b.buffer)
  dv.setUint16(0, seq & 0xffff, true); dv.setUint16(2, op, true); dv.setUint32(4, d.length, true); b.set(d, 8)
  return frame(0x000e, b)
}
const norm = (v) => { const l = Math.hypot(...v); return v.map((x) => x / l) }
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
const scale = (a, k) => a.map((x) => x * k)
const mul2 = scale
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
const dist = (a, b) => Math.hypot(...sub(a, b))
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const tangent = (d, up) => { const k = dot(d, up); return [d[0] - up[0] * k, d[1] - up[1] * k, d[2] - up[2] * k] }
const wait = async (fn, ms = 6000) => { const t0 = Date.now(); while (Date.now() - t0 < ms) { const v = await fn(); if (v) return v; await sleep(25) } return null }
const count = (stacks, item) => (stacks ?? []).filter((s) => s.item === item).reduce((n, s) => n + s.qty, 0)
const J = (x) => JSON.stringify(x)
const keys = (inv) => instancesOf(inv).map(instanceKey).sort()
const has = (inv, inst) => (inv ?? []).some((s) => instanceKey(s) === instanceKey(inst))

// ------------------------------------------------------------------ checks
class Fail extends Error {}
let passed = 0
const check = (name, ok, detail = '') => {
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`)
  if (!ok) throw new Fail(name)
  passed++
}
const okResult = (name, r) => {
  check(name, r?.status === 0, r?.status === 0 ? '' : (r ? `status ${r.status} ${J(r.body)}` : 'no cmd_result within 6 s'))
  return r.body
}

// ------------------------------------------------------------------ server process (t44's)
const tmp = mkdtempSync(join(tmpdir(), 't48-'))
const procs = new Set()
function build () {
  if (process.env.SA_SERVER_BIN) return process.env.SA_SERVER_BIN
  const bin = join(tmp, 'sa-server')
  execFileSync('go', ['build', '-o', bin, './cmd/server'], { cwd: join(ROOT, 'server'), stdio: 'inherit' })
  return bin
}
async function startServer (bin, port, env, tag) {
  const p = spawn(bin, ['-listen', `127.0.0.1:${port}`, '-metrics', ''], {
    env: { ...process.env, SA_GUESTS: '', SA_START: '', ...env },
    stdio: ['ignore', 'pipe', 'pipe'],
  })
  const log = []
  const keep = (b) => { for (const l of b.toString().split('\n')) if (l) log.push(l); if (log.length > 400) log.splice(0, log.length - 400) }
  p.stdout.on('data', keep); p.stderr.on('data', keep)
  p.exited = new Promise((r) => p.on('exit', (code, sig) => r({ code, sig })))
  p.log = log; p.tag = tag
  procs.add(p)
  const t0 = Date.now()
  while (Date.now() - t0 < 20000) {
    if (p.exitCode !== null) break
    try { const r = await fetch(`http://127.0.0.1:${port}/healthz`); if (r.ok) return p } catch {}
    await sleep(150)
  }
  console.log(`--- ${tag} log tail:\n${log.slice(-30).join('\n')}`)
  throw new Fail(`${tag} did not come up on :${port}`)
}
async function stopServer (p) {
  if (!p || p.exitCode !== null) { procs.delete(p); return }
  p.kill('SIGTERM')
  const r = await Promise.race([p.exited, sleep(10000).then(() => null)])
  if (!r) { p.kill('SIGKILL'); await p.exited }
  procs.delete(p)
}

// ------------------------------------------------------------------ http
const nonce = Date.now().toString(36).slice(-5)
async function api (base, path, { method = 'GET', body, bearer, ip } = {}) {
  const headers = { 'Content-Type': 'application/json', 'CF-Connecting-IP': ip }
  if (method !== 'GET') headers['X-Requested-With'] = 't48'
  if (bearer) headers.Authorization = `Bearer ${bearer}`
  const r = await fetch(base + path, { method, headers, body: body ? J(body) : undefined })
  const text = await r.text()
  let json = null; try { json = JSON.parse(text) } catch {}
  return { status: r.status, json, text }
}
async function makeCharacter (base, tag, ip) {
  const email = `t48-${tag}-${nonce}@example.com`, password = 'armor-matters'
  let r = await api(base, '/api/register', { method: 'POST', body: { email, password }, ip })
  check(`register account ${tag}`, r.status === 200, r.status === 200 ? '' : `status ${r.status} ${r.text.slice(0, 120)}`)
  r = await api(base, '/api/game-login', { method: 'POST', body: { email, password }, ip })
  check(`game-login ${tag}`, r.status === 200 && r.json?.session, r.status === 200 ? '' : `status ${r.status} ${r.text.slice(0, 120)}`)
  const name = `t48${tag}-${nonce}`
  r = await api(base, '/api/characters', { method: 'POST', body: { name, body: 'char.player' }, bearer: r.json.session, ip })
  check(`create character ${name}`, r.status === 200 && r.json?.token, r.status === 200 ? '' : `status ${r.status} ${r.text.slice(0, 120)}`)
  return { name: r.json.name, token: r.json.token }
}

// ------------------------------------------------------------------ ws client (t44's, plus every event)
const socks = new Set()
function connect (url, name, token) {
  const ws = new WebSocket(url)
  ws.binaryType = 'arraybuffer'
  const c = { ws, name, id: 0, ents: new Map(), spawns: new Map(), results: [], xp: [], crafts: [], events: [], defs: null, seq: 1, iseq: 1, closed: null }
  socks.add(c)
  ws.addEventListener('open', () => ws.send(hello(name, token)))
  const keep = setInterval(() => { if (ws.readyState === 1) { const b = u8(4); new DataView(b.buffer).setUint32(0, Date.now() >>> 0, true); ws.send(frame(0x0008, b)) } }, 2000)
  ws.addEventListener('close', (e) => { clearInterval(keep); c.closed = e.code || 1 })
  ws.addEventListener('error', () => {})
  ws.addEventListener('message', (ev) => {
    const dv = new DataView(ev.data), t = dv.getUint16(0, true)
    const pv = new DataView(ev.data, 2), p = new Uint8Array(ev.data, 2)
    if (t === 0x0002) c.id = pv.getUint32(8, true)
    else if (t === 0x0010) c.defs = JSON.parse(dec.decode(p.subarray(4, 4 + pv.getUint32(0, true))))
    else if (t === 0x0005) c.spawns.set(pv.getUint32(0, true), { type: pv.getUint16(4, true), data: dec.decode(p.subarray(10, 10 + pv.getUint32(6, true))) })
    else if (t === 0x0006) c.spawns.delete(pv.getUint32(0, true))
    else if (t === 0x0004) {
      const n = pv.getUint16(6, true)
      for (let i = 0; i < n; i++) {
        const o = 8 + i * 54
        c.ents.set(pv.getUint32(o, true), { pos: [pv.getFloat32(o + 4, true), pv.getFloat32(o + 8, true), pv.getFloat32(o + 12, true)] })
      }
    } else if (t === 0x0007) {
      const id = pv.getUint16(4, true), data = Buffer.from(p.subarray(10, 10 + pv.getUint32(6, true)))
      c.events.push({ ent: pv.getUint32(0, true), id, data })
      if (id === EVENT.SKILL_XP) c.xp.push(JSON.parse(data.toString('utf8')))
      else if (id === EVENT.CRAFT_END) c.crafts.push(decodeCraftEnd(data))
    } else if (t === 0x000f) {
      const raw = dec.decode(p.subarray(9, 9 + pv.getUint32(5, true)))
      let body = {}; try { body = raw ? JSON.parse(raw) : {} } catch { body = { raw } }
      c.results.push({ seq: pv.getUint16(0, true), op: pv.getUint16(2, true), status: pv.getUint8(4), body })
    }
  })
  c.me = () => c.ents.get(c.id)
  c.call = async (op, body, ms = 6000) => { const seq = c.seq++ & 0xffff; c.ws.send(cmd(seq, op, body)); return wait(() => c.results.find((r) => r.seq === seq && r.op === op), ms) }
  c.send = (v, mask = 0) => c.ws.send(input(v, mask, c.iseq++))
  c.byDef = (def) => [...c.spawns].filter(([, v]) => v.data === def).map(([id]) => id)
  c.close = () => { try { c.ws.close() } catch {} socks.delete(c) }
  return c
}
async function joinGame (url, who) {
  const c = connect(url, who.name, who.token)
  const ok = await wait(() => c.closed || (c.id && c.me() && c.defs ? c : null), 15000)
  check(`${c.name} joins`, ok === c, ok === c ? `entity ${c.id}` : `close ${c.closed ?? 'timeout'}`)
  await sleep(400)
  return c
}
async function walkTo (c, target, close, timeoutMs = 30000) {
  const at = typeof target === 'function' ? target : () => target
  const t0 = Date.now()
  let lastPos = c.me().pos.slice(), lastMove = Date.now()
  while (Date.now() - t0 < timeoutMs) {
    const d = sub(at(), c.me().pos)
    if (Math.hypot(...d) <= close) break
    const up = norm(c.me().pos)
    if (dist(c.me().pos, lastPos) > 0.5) { lastPos = c.me().pos.slice(); lastMove = Date.now() }
    c.send([0, 1, ...norm(tangent(d, up))], Date.now() - lastMove > 1000 ? 0x0003 : 0x0001)
    await sleep(50)
  }
  for (let i = 0; i < 6; i++) { c.send([0, 0, ...norm(tangent(sub(at(), c.me().pos), norm(c.me().pos)))]); await sleep(60) }
  return dist(at(), c.me().pos)
}
async function faceAt (c, pos, aim) {
  for (let i = 0; i < 10; i++) {
    const up = norm(c.me().pos), tUp = norm(pos)
    c.send([0, 0, ...norm(sub(add(pos, scale(tUp, aim)), add(c.me().pos, scale(up, 1.7))))])
    await sleep(60)
  }
  await sleep(150)
}
async function approach (c, id, close = 2.2, aim = 0.6) {
  const at = () => c.ents.get(id)?.pos
  check(`${c.name} sees entity ${id}`, !!at(), '')
  await walkTo(c, at, close)
  await faceAt(c, at(), aim)
}
async function faceDir (c, dir) {
  for (let i = 0; i < 8; i++) { c.send([0, 0, ...norm(tangent(dir, norm(c.me().pos)))]); await sleep(60) }
  await sleep(150)
}
function headings (c) {
  const up = norm(c.me().pos)
  const e0 = cross([0, 1, 0], up)
  const east = norm(Math.hypot(...e0) > 1e-3 ? e0 : cross([1, 0, 0], up))
  const north = cross(up, east)
  return [east, north, scale(east, -1), scale(north, -1)]
}
async function placeSomewhere (c, item, tag) {
  const heads = headings(c)
  let last = null
  for (let i = 0; i < 10; i++) {
    const h = heads[i % 4]
    await walkTo(c, add(c.me().pos, scale(h, i === 0 ? 6 : 4 + 2 * Math.floor(i / 4))), 0.8, 8000)
    await faceDir(c, heads[(i + 1) % 4])
    last = await c.call(OP.PLACE, { item })
    if (last?.status === 0) return last.body
    if (!(last?.status === 3 && last.body?.reason === 'no_room')) break
  }
  return okResult(`${tag}: place ${item}`, last)
}
const bag = async (c) => (await c.call(OP.INVENTORY, {}))?.body ?? {}

function fire (seq, dir) {
  const b = u8(14), dv = new DataView(b.buffer)
  dv.setUint16(0, seq & 0xffff, true)
  dv.setFloat32(2, dir[0], true); dv.setFloat32(6, dir[1], true); dv.setFloat32(10, dir[2], true)
  return frame(0x0011, b)
}
const gears = (c) => c.events.filter((e) => e.id === EVENT.GEAR).map((e) => JSON.parse(e.data.toString('utf8')))
const lastGear = (c) => gears(c).at(-1)
// The next gear event after mark that satisfies f (the server sends one on change, within 0.5 s).
const gearAfter = (c, mark, f, ms = 4000) => wait(() => c.events.slice(mark).filter((e) => e.id === EVENT.GEAR)
  .map((e) => JSON.parse(e.data.toString('utf8'))).find(f), ms)
const kgOf = (defs, stacks) => (stacks ?? []).reduce((kg, s) => kg + (defs.items[s.item]?.weight ?? 0) * Math.max(1, s.qty), 0)
const near = (a, b, eps = 0.011) => Math.abs(a - b) <= eps
// Peak tangential speed over the second half of a leg held for ms.
async function leg (c, dir, mask, ms) {
  const speeds = []
  const t0 = Date.now()
  let lastVel = null
  while (Date.now() - t0 < ms) {
    c.send([0, 1, ...norm(tangent(dir, norm(c.me().pos)))], mask)
    await sleep(50)
    const e = c.me(), up = norm(e.pos)
    if (lastVel && Date.now() - t0 > ms / 2) speeds.push(Math.hypot(...tangent(sub(e.pos, lastVel), up)) / 0.05)
    lastVel = e.pos.slice()
  }
  for (let i = 0; i < 6; i++) { c.send([0, 0, ...norm(tangent(dir, norm(c.me().pos)))]); await sleep(60) }
  await sleep(300)
  speeds.sort((x, y) => x - y)
  return { median: speeds[Math.floor(speeds.length / 2)] ?? 0, n: speeds.length }
}

// ================================================================== run
let exitCode = 0
const T0 = Date.now()
let server = null
try {
  // ---- 1 defs
  const bin = build()
  check('server builds', true, bin)
  const dbFile = join(tmp, 't48.db'), env = { DATABASE_URL: process.env.T48_DATABASE_URL || `sqlite://${dbFile}`, SA_START: START }
  const SITE = `http://127.0.0.1:${PORT}`, WS = `ws://127.0.0.1:${PORT}/ws`
  server = await startServer(bin, PORT, { ...env, SA_START: KIT }, 'server 0 (the kit seed)')
  const charK = await makeCharacter(SITE, 'k', '198.18.48.2')
  await stopServer(server)
  server = await startServer(bin, PORT, env, 'server 1')
  const charA = await makeCharacter(SITE, 'a', '198.18.48.1')
  let A = await joinGame(WS, charA)
  const items = A.defs.items ?? {}
  const pulse = items['weapon.pulse'], helm = items['armor.helmet.bulwark'], suit = items['armor.suit.bulwark']
  check('defs: weapons, melee and throws carry a damage type and pen',
    pulse?.weapon?.damage_type === 'energy' && pulse.weapon.pen === 3 && items['melee.hammer']?.melee?.damage_type === 'kinetic' &&
    items['melee.hammer'].melee.pen === 5 && items['throw.frag']?.consumable?.throw?.damage_type === 'explosive',
    J({ pulse: pulse?.weapon?.pen, hammer: items['melee.hammer']?.melee?.pen, frag: items['throw.frag']?.consumable?.throw }))
  check('defs: armor carries class, per-type resist and a weight class',
    helm?.armor?.class === 4 && helm.armor.resist?.kinetic === 0.45 && helm.armor.weight_class === 'heavy' && suit?.armor?.class === 5 &&
    items['armor.suit.scout']?.armor?.weight_class === 'light', J({ helm: helm?.armor, suit: suit?.armor }))
  const ship = A.defs.vehicles?.find((v) => v.id === 'ship.v1')
  const weightless = Object.entries(items).filter(([, it]) => !(it.weight > 0)).map(([id]) => id)
  check('defs: every item has a weight; the ship a cargo hold', weightless.length === 0 && ship?.cargo === 400,
    weightless.length ? `weightless: ${weightless.join(',')}` : `ship cargo ${ship?.cargo} kg`)

  // ---- 2 the join's gear event
  let g = await wait(() => lastGear(A), 4000)
  let inv = await bag(A)
  const want0 = kgOf(A.defs, inv.inventory)
  check('C231 the join sends a gear event: kg = the bag, cap = 40 + 0.3 x Athletics 1, free',
    !!g && near(g.kg, want0, 0.02) && near(g.cap, 40.3) && g.load === 0 && g.sprint === 1, J(g && { kg: g.kg, want: want0, cap: g.cap, load: g.load, sprint: g.sprint }))
  check('C226 nothing worn: every zone class 0', !!g && ['head', 'torso', 'arms', 'legs'].every((z) => !(g.zones?.[z]?.class > 0)), J(g?.zones))

  // Place the bench now: 25 kg out of the bag, and the repair station for step 7.
  let mark = A.events.length
  const placed = await placeSomewhere(A, 'structure.bench', 'bench')
  const benchId = placed.structure
  g = await gearAfter(A, mark, (x) => x.kg < want0 - 24)
  check('placing the bench takes its 25 kg off you', !!g, J(g && { kg: g.kg }))

  // ---- 3 C226 zones
  const qm = A.byDef('npc.quartermaster')[0]
  await approach(A, qm, 2.2, 1.7)
  // K joins at the pad and drops its whole kit (Phase 33: none of it is
  // sold); A interacts with the drops individually.
  const K = await joinGame(WS, charK)
  const kitBag = (await bag(K)).inventory ?? []
  const lootIds = []
  for (const st of instancesOf(kitBag).filter((s) => s.item !== 'undersuit.standard')) lootIds.push(...(okResult(`K drops ${st.item}`, await K.call(OP.DROP, { uid: st.uid })).drops ?? []))
  check('K dropped the six kit instances', lootIds.length === 6, J(lootIds))
  const pile = (await wait(() => A.ents.get(lootIds[0])))?.pos
  K.close()
  await sleep(1100) // the drop's 1 s hold
  await walkTo(A, pile, 0.3, 15000)
  for (const target of lootIds) okResult("pick up kit", await A.call(OP.LOOT, { target }))
  const bought = await wait(async () => { const b = await bag(A); return instancesOf(b.inventory, 'armor.suit.bulwark').length === 4 && instancesOf(b.inventory, 'weapon.pulse').length === 1 && instancesOf(b.inventory, 'armor.helmet.bulwark').length === 1 ? b : null }, 6000) ?? await bag(A)
  const suits = instancesOf(bought.inventory, 'armor.suit.bulwark')
  const helmet = instancesOf(bought.inventory, 'armor.helmet.bulwark')[0]
  const rifle = instancesOf(bought.inventory, 'weapon.pulse')[0]
  check('four suit instances, a helmet, a rifle', suits.length === 4 && !!helmet && !!rifle, J(suits.map((s) => s.uid)))
  okResult('equip the rifle', await A.call(OP.EQUIP, { slot: 'primary', uid: rifle.uid }))
  mark = A.events.length
  okResult('wear the helmet', await A.call(OP.EQUIP, { slot: 'head', uid: helmet.uid }))
  g = await gearAfter(A, mark, (x) => x.zones?.head?.class > 0)
  check('C226 the helmet guards the head only: head class 4 (quality 50), torso/arms/legs 0',
    !!g && near(g.zones.head.class, 4) && g.zones.head.uid === helmet.uid && near(g.zones.head.resist?.kinetic, 0.45) &&
    ['torso', 'arms', 'legs'].every((z) => !(g.zones?.[z]?.class > 0)), J(g?.zones))
  check('C231 a heavy piece worn: sprint x 0.88', !!g && near(g.sprint, HEAVY) && g.heaviest === 'heavy', J(g && { sprint: g.sprint, heaviest: g.heaviest }))
  mark = A.events.length
  okResult('wear a suit', await A.call(OP.EQUIP, { slot: 'chest', uid: suits[0].uid }))
  g = await gearAfter(A, mark, (x) => x.zones?.torso?.class > 0)
  check('C226 the suit guards torso AND arms: class 5; legs still 0',
    !!g && near(g.zones.torso.class, 5) && near(g.zones.arms.class, 5) && g.zones.arms.uid === suits[0].uid && !(g.zones.legs?.class > 0), J(g?.zones))

  // ---- 4 C231 pinned, then over (three spare suits in the bag, then two)
  g = lastGear(A)
  check('C231 three spare suits: past 1.5 x capacity, pinned (load 2)', g.load === 2 && g.kg > 1.5 * g.cap, J({ kg: g.kg, cap: g.cap, load: g.load }))
  const away = tangent(sub(A.me().pos, A.ents.get(qm).pos), norm(A.me().pos))
  const pinned = await leg(A, away, ACTION.SPRINT | ACTION.JUMP, 1200)
  check('C231 pinned: the body does not move (no walk, no jump)', pinned.median < 0.1, `median ${pinned.median.toFixed(3)} m/s`)
  inv = await bag(A)
  const spare = instancesOf(inv.inventory, 'armor.suit.bulwark').filter((s) => s.uid !== suits[0].uid)
  await faceAt(A, A.ents.get(qm).pos, 1.0) // the loot lands 2 m ahead: toward the shop, not on the legs that follow
  mark = A.events.length
  okResult('drop one spare suit', await A.call(OP.DROP, { uid: spare[0].uid }))
  g = await gearAfter(A, mark, (x) => x.load === 1)
  const overKg = g?.kg ?? 0
  check('C231 two spare suits: over capacity (load 1), under 1.5 x', !!g && g.kg > g.cap && g.kg <= 1.5 * g.cap, J(g && { kg: g.kg, cap: g.cap, load: g.load }))
  await sleep(1100) // the dropper's 1 s hold, or the walk picks it straight back up
  const over = await leg(A, away, ACTION.SPRINT, 1600)
  check('C231 over capacity: sprint refused, walk x 0.75 (3.375 m/s)', over.median <= WALK * OVER + 0.15 && over.median > WALK * OVER - 0.4,
    `median ${over.median.toFixed(3)} m/s over ${over.n} samples`)

  // ---- 5 C231 cargo hold
  // ship.v1: the scheduled shuttle on the landing field is a ship too.
  const shipIds = () => [...A.spawns].filter(([, v]) => v.type === TYPE_SHIP && v.data.startsWith('ship.v1\0')).map(([id]) => id)
  const shipId = await wait(() => shipIds().length ? Math.max(...shipIds()) : 0, 3000)
  check('the owned ship (SA_START ship.v1=1) is in the world', !!shipId, `id ${shipId}`)
  const shipDist = await walkTo(A, () => A.ents.get(shipId).pos, 5, 60000)
  check('walked (at 0.75) to within 8 m of the ship', shipDist < 8, `${shipDist.toFixed(1)} m`)
  mark = A.events.length
  const put = okResult('chest_put a spare suit into the ship\'s hold', await A.call(OP.CHEST_PUT, { structure: shipId, uid: spare[1].uid }))
  check('the hold holds it', (put.chest ?? []).some((s) => s.uid === spare[1].uid), J(put.chest))
  g = await gearAfter(A, mark, (x) => x.load === 0)
  check('C231 with the suit in the hold: load free again', !!g && g.kg < overKg - 11, J(g && { kg: g.kg, cap: g.cap, load: g.load }))
  const free = await leg(A, tangent(sub(A.me().pos, A.ents.get(shipId).pos), norm(A.me().pos)), ACTION.SPRINT, 1600)
  check('C231 the sprint is back, at 7.5 x 0.88 (heavy armor) = 6.6 m/s', near(free.median, SPRINT * HEAVY, 0.25), `median ${free.median.toFixed(3)} m/s`)

  // ---- 6 C229 weapon wear: 50 shots into the sky
  const sky = () => norm(add(away, scale(norm(A.me().pos), 1.5)))
  let fired = 0
  for (let tries = 0; fired < 50 && tries < 200; tries++) {
    if (tries % 30 === 29) await A.call(OP_RELOAD, {})
    const m = A.events.length
    A.send([0, 0, ...sky()])
    A.ws.send(fire(A.iseq - 1, sky()))
    await sleep(140)
    if (A.events.slice(m).some((e) => e.id === EVENT.SHOT_FIRED && e.ent === A.id)) fired++
    else await A.call(OP_RELOAD, {})
  }
  check('fired 50 shots', fired >= 50, `${fired}`)
  g = await wait(() => { const x = lastGear(A); const r = (x?.inventory ?? []).find((s) => s.uid === rifle.uid); return r && r.dur < r.dur_max ? x : null }, 3000)
  const worn = (g?.inventory ?? []).find((s) => s.uid === rifle.uid)
  check('C229 50 shots cost the rifle 1 durability (sent in the gear event)', !!worn && worn.dur === worn.dur_max - 1, J(worn))

  // ---- 7 C229 repair at the bench
  await approach(A, benchId, 2.2, 0.6)
  const plates0 = count((await bag(A)).inventory, 'mat.plate.steel')
  const rep = okResult('repair the rifle at the bench', await A.call(OP.REPAIR, { uid: rifle.uid, station: benchId }))
  const after = (rep.inventory ?? []).find((s) => s.uid === rifle.uid)
  const wantMax = Math.max(1, worn.dur_max - Math.max(1, Math.round(worn.dur_max * 0.03)))
  check('C229 repaired to full; dur_max down 3 %', after?.dur === after?.dur_max && after?.dur_max === wantMax, J({ after, wantMax }))
  check('C229 it cost ceil(3 x 1/max) = 1 steel plate', rep.cost?.item === 'mat.plate.steel' && rep.cost.qty === 1 &&
    count(rep.inventory, 'mat.plate.steel') === plates0 - 1, J({ cost: rep.cost, plates0, plates: count(rep.inventory, 'mat.plate.steel') }))
  const again = await A.call(OP.REPAIR, { uid: rifle.uid, station: benchId })
  check('C229 a second repair is refused: full', again?.status === 3 && again.body?.reason === 'full', J(again))

  // ---- 8 the hold persists
  A.close()
  await stopServer(server)
  if (process.env.T48_LOGS) console.log(`--- server 1 log:\n${server.log.filter((l) => !l.includes('"msg":"tick ')).slice(-30).join('\n')}`)
  server = await startServer(bin, PORT, env, 'server 2')
  A = await joinGame(WS, charA)
  const back = (await bag(A)).inventory ?? []
  const rifle2 = back.find((s) => s.uid === rifle.uid)
  check('C229 after a restart: the repaired rifle kept dur = dur_max = 97 %', rifle2?.dur === wantMax && rifle2?.dur_max === wantMax, J(rifle2))
  const ship2 = await wait(() => shipIds().length ? Math.max(...shipIds()) : 0, 4000)
  await walkTo(A, () => A.ents.get(ship2).pos, 5, 60000)
  const take = okResult('after a restart: chest_take the suit back out of the hold', await A.call(OP.CHEST_TAKE, { structure: ship2, uid: spare[1].uid }))
  check('C231 the hold survived the restart: the same instance back', (take.inventory ?? []).some((s) => s.uid === spare[1].uid) && !(take.chest ?? []).some((s) => s.uid === spare[1].uid), J(take.chest))
  A.close()
  if (process.env.T48_LOGS) for (const p of procs) console.log(`--- ${p.tag} log:\n${p.log.filter((l) => !l.includes('tick ')).slice(-40).join('\n')}`)
} catch (e) {
  exitCode = 1
  if (!(e instanceof Fail)) console.log(`FAIL unexpected: ${e?.stack ?? e}`)
  if (server) console.log(`--- server log tail:\n${server.log.slice(-25).join('\n')}`)
} finally {
  for (const c of socks) try { c.ws.close() } catch {}
  for (const p of procs) await stopServer(p)
  rmSync(tmp, { recursive: true, force: true })
}
console.log(`\nOVERALL: ${exitCode ? 'FAIL' : `PASS (${passed} checks)`}  ${((Date.now() - T0) / 1000).toFixed(0)} s`)
process.exit(exitCode)
