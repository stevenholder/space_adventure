#!/usr/bin/env node
/**
 * t47 — Phase 29 item instances, over the wire (docs/ROADMAP.md "Phase 29",
 * docs/GDD.md "Item instances", C221–C224).
 *
 * Self-contained like t44: builds the server and runs it on a SQLite db,
 * because C221 and C223 are about a restart.
 *   server 1  DATABASE_URL=sqlite://<tmp>/t47.db, accounts only, SA_START
 *             funds the bag (credits, a chest, a bench, a rifle, two
 *             drills' components).
 *   server 2  the SAME database after a SIGTERM, with one character's row
 *             rewritten in the pre-Phase-29 shape while the server was down.
 *
 * Steps (one PASS/FAIL line each, exit 1 at the FIRST fail):
 *  1 build, start, register A (the player) and L (the legacy row), join.
 *  2 C221 A buys two sidearms and holds the rifle SA_START seeded (Phase 33:
 *    the rifle and its Dune row left the shop): three instances, three
 *    uids, quality 50, no maker; equips the rifle BY UID; the equipped
 *    event names the look.
 *  3 C221 reconnect: the same three instances, the same one worn.
 *  4 C222 drop one by uid → loot ahead; interact with it → the same instance back.
 *  5 C222 chest_put / chest_take by uid → the same instance in and out.
 *  6 C222 shop_sell by uid → the buyback row carries it → shop_buyback by uid
 *    → the same instance back.
 *  7 C224 craft two drills at a placed bench: maker = A's name, quality =
 *    GradedQuality(Engineering level, mean input grade 1) (16 at level 1,
 *    rising with level; Phase 33).
 *  8 SIGTERM; rewrite L's row as a v1 save (skin item ids, slot→id worn);
 *    start server 2 on the same db.
 *  9 C221 A rejoins: every instance identical, the same one worn.
 * 10 C223 L joins: the skin items are base items with a skin, each a fresh
 *    instance; the worn slot points at it; L equips it by uid and the
 *    equipped event carries item NUL skin; a second join reads the same
 *    uids (the migration was written back, not redone).
 *
 * Run (from the repo root):  node test/t47-item-instances.mjs
 *   SA_SERVER_BIN=<path> skips the build; T47_PORT (default 18139) the port.
 * Budget: about a minute (≈20 s of it crafting channels).
 */
import { spawn, execFileSync } from 'node:child_process'
import { mkdtempSync, readFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { DatabaseSync } from 'node:sqlite'
import { EVENT, OP, TYPE_STRUCTURE, decodeCraftEnd, decodeLook, instancesOf, instanceKey } from './lib/wire.mjs'

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..')
const TYPE_LOOT = 6
// Phase 33: the rifle is no longer sold (SA_START seeds one; the shop's
// unique gun is the sidearm), and the drill is comp.drillhead + comp.motor
// — the seed carries two drills' worth, read from the recipe book.
const RB = Object.fromEntries(JSON.parse(readFileSync(join(ROOT, 'server/data/recipes.json'), 'utf8')).recipes.map((r) => [r.id, r]))
const START = ['credits=5000', 'structure.chest=1', 'structure.bench=1', 'weapon.pulse=1',
  ...RB['recipe.tool.drill'].inputs.map(({ item, qty }) => `${item}=${qty * 2}`)].join(',')
const PORT = Number(process.env.T47_PORT ?? 18139)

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
// server/internal/sim/quality.go GradedQuality — the formula under test
// (Phase 33 replaced CraftQuality): SkillTerm(level) + 6 × the mean input
// grade, clamped 1–100. SA_START seeds the drill's components at grade 1.
const skillTerm = (level) => 10 + Math.floor((60 * (Math.max(1, Math.min(level, 99)) - 1) + 49) / 98)
const craftQuality = (level, grade = 1) => Math.max(1, Math.min(100, skillTerm(level) + Math.round(6 * grade)))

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
const tmp = mkdtempSync(join(tmpdir(), 't47-'))
const procs = new Set()
function build () {
  if (process.env.SA_SERVER_BIN) return process.env.SA_SERVER_BIN
  const bin = join(tmp, process.platform === 'win32' ? 'sa-server.exe' : 'sa-server')
  execFileSync('go', ['build', '-o', bin, './cmd/server'], { cwd: join(ROOT, 'server'), stdio: 'inherit' })
  return bin
}
async function startServer (bin, port, env, tag) {
  const p = spawn(bin, ['-listen', `127.0.0.1:${port}`, '-metrics', ''], {
    // Phase 30: SA_START's bill outweighs 40 kg; this test is not about weight.
    env: { ...process.env, SA_GUESTS: '', SA_START: '', SA_CARRY_KG: '1000', ...env },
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
  if (method !== 'GET') headers['X-Requested-With'] = 't47'
  if (bearer) headers.Authorization = `Bearer ${bearer}`
  const r = await fetch(base + path, { method, headers, body: body ? J(body) : undefined })
  const text = await r.text()
  let json = null; try { json = JSON.parse(text) } catch {}
  return { status: r.status, json, text }
}
async function makeCharacter (base, tag, ip) {
  const email = `t47-${tag}-${nonce}@example.com`, password = 'item-instances'
  let r = await api(base, '/api/register', { method: 'POST', body: { email, password }, ip })
  check(`register account ${tag}`, r.status === 200, r.status === 200 ? '' : `status ${r.status} ${r.text.slice(0, 120)}`)
  r = await api(base, '/api/game-login', { method: 'POST', body: { email, password }, ip })
  check(`game-login ${tag}`, r.status === 200 && r.json?.session, r.status === 200 ? '' : `status ${r.status} ${r.text.slice(0, 120)}`)
  const name = `t47${tag}-${nonce}`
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

// ================================================================== run
let exitCode = 0
const T0 = Date.now()
let server = null
try {
  // ---- 1
  const bin = build()
  check('server builds', true, bin)
  const dbFile = join(tmp, 't47.db'), env = { DATABASE_URL: `sqlite://${dbFile}`, SA_START: START }
  server = await startServer(bin, PORT, env, 'server 1')
  const SITE = `http://127.0.0.1:${PORT}`, WS = `ws://127.0.0.1:${PORT}/ws`
  const charA = await makeCharacter(SITE, 'a', '198.18.47.1')
  const charL = await makeCharacter(SITE, 'l', '198.18.47.2')
  let A = await joinGame(WS, charA)
  let L = await joinGame(WS, charL)
  const items = A.defs.items ?? {}
  check('defs: rifle is unique with a dune skin; the skin item is gone',
    items['weapon.pulse']?.unique === true && items['weapon.pulse'].skins?.some((s) => s.id === 'dune' && s.asset === 'weapon.pulse.dune') && !items['weapon.pulse.dune'] && items['ammo.cell']?.unique !== true,
    J(items['weapon.pulse']?.skins))
  check('defs: the planet', A.defs.planet?.id === 'haven' && A.defs.planet.radius === 1500, J(A.defs.planet))

  // ---- 2 C221 buy (Phase 33: two sidearms from the shop + the seeded
  // rifle; no shop row sells a skin any more, so the skinned instance is
  // L's migrated Dune rifle in step 10)
  const qm = A.byDef('npc.mira')[0]
  await approach(A, qm, 2.2, 1.7)
  const list = okResult('shop_list', await A.call(OP.SHOP_LIST, { npc: qm }))
  const sideRow = list.stock?.find((s) => s.item === 'weapon.sidearm' && !s.skin)
  check('a stock row sells the sidearm (a unique item)', !!sideRow && items['weapon.sidearm']?.unique === true, J(sideRow))
  const buy2 = okResult('buy two sidearms', await A.call(OP.SHOP_BUY, { npc: qm, item: 'weapon.sidearm', qty: 2 }))
  const rifles = instancesOf(buy2.inventory).filter((r) => r.item === 'weapon.sidearm' || r.item === 'weapon.pulse')
  const uids = new Set(rifles.map((r) => r.uid))
  check('C221 three guns, three bag slots, three uids', rifles.length === 3 && uids.size === 3 && rifles.every((r) => r.qty === 1 && r.uid > 0) && instancesOf(buy2.inventory, 'weapon.sidearm').length === 2, J(rifles.map((r) => [r.item, r.uid])))
  check('shop + seeded instances: quality 50, no maker, full durability, mods []',
    rifles.every((r) => r.quality === 50 && r.maker === '' && r.dur === r.dur_max && r.dur_max > 0 && Array.isArray(r.mods)), J(rifles[0]))
  const [r1, r2] = rifles.filter((r) => r.item === 'weapon.sidearm'), rd = rifles.find((r) => r.item === 'weapon.pulse')
  check('two sidearms and the seeded rifle', !!rd && !!r1 && !!r2, J(rd))
  const eq = okResult('equip the rifle by uid', await A.call(OP.EQUIP, { slot: 'primary', uid: rd.uid }))
  check('equipped.primary is that instance', instanceKey(eq.equipped?.primary) === instanceKey(rd), J(eq.equipped?.primary))
  const look = await wait(() => [...A.events, ...L.events].filter((e) => e.ent === A.id && e.id === EVENT.EQUIPPED).map((e) => decodeLook(e.data)).find((l) => l.item === 'weapon.pulse'), 3000)
  check('the equipped event carries the look (item, no skin)', look?.item === 'weapon.pulse' && look.skin === '', J(look))

  // ---- 3 C221 reconnect
  const before = keys(buy2.inventory)
  A.close(); await sleep(1500)
  A = await joinGame(WS, charA)
  let inv = await bag(A)
  check('C221 reconnect: the same three instances', J(keys(inv.inventory)) === J(before), J(keys(inv.inventory)))
  check('C221 reconnect: the same one worn', instanceKey(inv.equipped?.primary) === instanceKey(rd), J(inv.equipped?.primary))

  // ---- 4 C222 drop + pick up
  const dr = okResult('drop a sidearm by uid', await A.call(OP.DROP, { uid: r1.uid }))
  check('drop: out of the bag, one loot entity', !has(dr.inventory, r1) && dr.drops?.length === 1, J(dr.drops))
  const lootId = dr.drops[0]
  const loot = await wait(() => A.spawns.get(lootId))
  check('the loot spawns (type 6, data the item id)', loot?.type === TYPE_LOOT && loot.data === r1.item, J(loot))
  const lootPos = (await wait(() => A.ents.get(lootId)))?.pos
  check('the loot lies ~2 m ahead', lootPos && dist(lootPos, A.me().pos) < 3.5, lootPos ? `${dist(lootPos, A.me().pos).toFixed(2)} m` : 'absent')
  await sleep(1100) // the dropper's 1 s hold
  await walkTo(A, lootPos, 0.4, 8000)
  await sleep(1200)
  check("walking over a drop leaves it on the ground", !has((await bag(A)).inventory, r1))
  okResult("pick up the dropped instance", await A.call(OP.LOOT, { target: lootId }))
  inv = await wait(async () => { const b = await bag(A); return has(b.inventory, r1) ? b : null }, 6000)
  check('C222 interact with it: the same instance back (uid/quality/maker/dur)', !!inv, J(instancesOf((await bag(A)).inventory, r1.item)))

  // ---- 5 C222 chest
  const cp = await placeSomewhere(A, 'structure.chest', 'chest')
  const chestId = cp.structure
  await wait(() => A.ents.get(chestId))
  await faceAt(A, A.ents.get(chestId).pos, 0.6)
  const put = okResult('chest_put the sidearm by uid', await A.call(OP.CHEST_PUT, { structure: chestId, uid: r1.uid }))
  check('C222 the chest holds that instance, the bag does not', has(put.chest, r1) && !has(put.inventory, r1), J(put.chest))
  const take = okResult('chest_take it by uid', await A.call(OP.CHEST_TAKE, { structure: chestId, uid: r1.uid }))
  check('C222 back in the bag whole, the chest empty', has(take.inventory, r1) && (take.chest ?? []).length === 0, J(take.chest))

  // ---- 6 C222 sell + buyback
  await approach(A, qm, 2.2, 1.7)
  const c0 = (await bag(A)).credits
  const sold = okResult('shop_sell the sidearm by uid', await A.call(OP.SHOP_SELL, { npc: qm, uid: r1.uid }))
  check('sold: credits up, instance gone', sold.credits > c0 && !has(sold.inventory, r1), `${c0}→${sold.credits}`)
  const l2 = okResult('shop_list after the sale', await A.call(OP.SHOP_LIST, { npc: qm }))
  const row = (l2.buyback ?? []).find((b) => b.uid === r1.uid)
  check('the buyback row is that instance, with a price', !!row && instanceKey(row) === instanceKey(r1) && row.price === sold.credits - c0, J(row))
  const back = okResult('shop_buyback by uid', await A.call(OP.SHOP_BUYBACK, { npc: qm, uid: r1.uid }))
  check('C222 the same instance comes back, the price refunded', has(back.inventory, r1) && back.credits === c0, `${back.credits} vs ${c0}`)

  // ---- 7 C224 craft
  const bp = await placeSomewhere(A, 'structure.bench', 'bench')
  const benchId = bp.structure
  await wait(() => A.ents.get(benchId))
  const R = Object.fromEntries((A.defs.recipes ?? []).map((r) => [r.id, r]))
  const drillR = R['recipe.tool.drill']
  const engLevel = () => A.xp.filter((x) => x.skill === drillR.skill).at(-1)?.level ?? 1
  const made = []
  for (let n = 0; n < 2; n++) {
    await approach(A, benchId)
    const lvl = engLevel()
    const r = okResult(`craft drill ${n + 1} at the bench (Engineering ${lvl})`, await A.call(OP.CRAFT, { npc: benchId, recipe: drillR.id, qty: 1 }))
    await sleep(r.bench.Remaining * 1000 + 100)
    const tray = await A.call(OP.CRAFT, { npc: benchId, collect: true })
    check('drill lands', tray.body?.collected === drillR.id, J(tray))
    await sleep(1200) // skill_xp batches once a second
    const drills = instancesOf((await bag(A)).inventory, 'tool.drill').filter((d) => !made.some((m) => m.uid === d.uid))
    const d = drills[0]
    check(`C224 drill ${n + 1}: maker = ${charA.name}, quality = GradedQuality(${lvl}, grade 1) = ${craftQuality(lvl)}`,
      drills.length === 1 && d.maker === charA.name && d.quality === craftQuality(lvl) && d.uid > 0, J(d))
    made.push({ ...d, lvl })
  }
  const [d1, d2] = made
  check('C224 quality follows the level (equal levels, equal quality; higher level, higher)', d2.lvl > d1.lvl ? d2.quality > d1.quality : d2.quality === d1.quality,
    `L${d1.lvl} q${d1.quality} → L${d2.lvl} q${d2.quality} (the 1→99 curve is the unit test TestQualityCurve)`)

  // ---- 8 stop, rewrite L as a v1 row, restart
  const finalA = await bag(A)
  A.close(); L.close()
  await sleep(1500)
  await stopServer(server)
  check('server 1 stops on SIGTERM', true, '')
  const db = new DatabaseSync(dbFile)
  const res = db.prepare('UPDATE player SET inventory = ?, equipped = ? WHERE token = ?').run(
    J([{ item: 'weapon.pulse.dune', qty: 1 }, { item: 'weapon.smg.frost', qty: 1 }, { item: 'ammo.cell', qty: 30 }]),
    J({ primary: 'weapon.pulse.dune' }), charL.token)
  db.close()
  check('L\'s row rewritten in the v1 shape (bare array, skin item ids, slot → id)', res.changes === 1, J(res))
  server = await startServer(bin, PORT, env, 'server 2')
  check('server 2 up on the same database', true, '')

  // ---- 9 C221 restart
  A = await joinGame(WS, charA)
  inv = await bag(A)
  check('C221 restart: every instance identical', J(keys(inv.inventory)) === J(keys(finalA.inventory)) && has(inv.inventory, r1) && has(inv.inventory, r2) && has(inv.inventory, rd) && has(inv.inventory, d1),
    J(keys(inv.inventory)))
  check('C221 restart: the rifle equipped by uid still worn', instanceKey(inv.equipped?.primary) === instanceKey(rd), J(inv.equipped?.primary))

  // ---- 10 C223 the old row
  L = await joinGame(WS, charL)
  const li = await bag(L)
  const pd = li.inventory?.find((s) => s.item === 'weapon.pulse'), sf = li.inventory?.find((s) => s.item === 'weapon.smg')
  check('C223 weapon.pulse.dune → weapon.pulse skin dune, a fresh instance at 50', pd?.skin === 'dune' && pd.uid > 0 && pd.quality === 50 && pd.maker === '' && pd.dur === pd.dur_max, J(pd))
  check('C223 weapon.smg.frost → weapon.smg skin frost', sf?.skin === 'frost' && sf.uid > 0 && sf.uid !== pd.uid, J(sf))
  check('C223 stackables untouched', count(li.inventory, 'ammo.cell') === 30 && !li.inventory.some((s) => s.item.endsWith('.dune') || s.item.endsWith('.frost')), J(li.inventory))
  check('C223 the worn slot points at the migrated instance', instanceKey(li.equipped?.primary) === instanceKey(pd), J(li.equipped))
  // The skinned look on the wire (step 2's half before Phase 33 emptied the
  // shop of skins): L wears its Dune rifle by uid; the equipped event A
  // sees is `item NUL skin`.
  const eqL = okResult('L equips the migrated Dune rifle by uid', await L.call(OP.EQUIP, { slot: 'primary', uid: pd.uid }))
  check('equipped.primary is the Dune instance', instanceKey(eqL.equipped?.primary) === instanceKey(pd), J(eqL.equipped?.primary))
  const lookD = await wait(() => [...A.events, ...L.events].filter((e) => e.ent === L.id && e.id === EVENT.EQUIPPED).map((e) => decodeLook(e.data)).find((l) => l.skin === 'dune'), 3000)
  check('the equipped event carries item NUL skin', lookD?.item === 'weapon.pulse' && lookD.skin === 'dune', J(lookD))
  L.close(); await sleep(1500)
  L = await joinGame(WS, charL)
  const li2 = await bag(L)
  check('C223 the migration was written back: a rejoin reads the same uids', J(keys(li2.inventory)) === J(keys(li.inventory)), J(keys(li2.inventory)))
} catch (e) {
  exitCode = 1
  if (!(e instanceof Fail)) console.log(`FAIL harness error: ${e?.stack ?? e}`)
  for (const p of procs) if (p.log?.length) console.log(`--- ${p.tag} log tail:\n${p.log.slice(-25).join('\n')}`)
} finally {
  for (const c of socks) { try { c.ws.close() } catch {} }
  for (const p of [...procs]) await stopServer(p)
  rmSync(tmp, { recursive: true, force: true })
  console.log(`${exitCode ? 'FAILED' : 'OK'}: ${passed} checks passed in ${((Date.now() - T0) / 1000).toFixed(0)} s`)
  process.exit(exitCode)
}
