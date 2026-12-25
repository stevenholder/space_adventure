#!/usr/bin/env node
/**
 * t49 — Phase 31 PvP and soft death, over the wire (docs/ROADMAP.md
 * "Phase 31", docs/GDD.md "Death and the bag", "PvP and zones", C232–C236).
 * The state machine and the formulas are unit-tested in
 * server/internal/sim/player_death_test.go and
 * server/internal/server/softdeath_test.go; this proves the live server
 * enforces them with three real clients.
 *
 * Self-contained like t48: builds the server, SQLite, three accounts (a
 * guest's bank is session-only, so C236 needs accounts). SA_START seeds a
 * rifle, cells, iron ore and two medkits each.
 *
 * Steps (one PASS/FAIL line each, exit 1 at the FIRST fail):
 *  1 defs: the `security` list (spawn safe r 40, camp contested), the
 *    medkit's revive, the stim, bag.body.
 *  2 C236 B puts 5 ore in the spawn's bank terminal (60 slots).
 *  3 C232 at spawn (safe): A shoots B point blank: no damage, no hit.
 *  4 C232 both walk out past the 40 m border: A's shots hurt B; B goes
 *    DOWNED (flag 0x20, `downed` event 0x0015, health 0, not dead).
 *  5 C233 downed: a sprint + jump crawls at <= 0.8 m/s; the bleed counts
 *    down; use is refused `downed`; C takes hold of B and drags it 5 m at
 *    1.6 m/s (docs/MOVES.md), lets go, and revives with a medkit (2 s): B
 *    stands at 60 %, the medkit is spent.
 *  6 C234 A downs B again and executes (2 s): B dies; a bag.body appears;
 *    C (no party) loots it; B respawns with the worn rifle and nothing
 *    else carried; the empty bag is removed.
 *  7 C235 B is downed just past the border, crawls back inside it and
 *    gives up: no bag drops; it respawns with its carried things.
 *  8 C236 the bank still holds the ore after the death; restart on the
 *    same db: the bank row survived.
 *
 * Run (from the repo root):  node test/t49-pvp-soft-death.mjs
 *   SA_SERVER_BIN=<path> skips the build; T49_PORT (default 18149) the port;
 *   T49_DATABASE_URL=postgres://… runs it on Postgres instead of SQLite.
 * Budget: about two minutes.
 */
import { spawn, execFileSync } from 'node:child_process'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { ACTION, EVENT, OP, FLAG, MOVE_MASK, decodeDowned, instancesOf } from './lib/wire.mjs'
import { nearestSafe, arcBetween } from './lib/safe-zones.mjs'
import { R, campRoute } from './lib/world.mjs'

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..')
const START = 'credits=3000,ammo.cell=120,weapon.pulse=1,mat.ore.iron=10,consumable.medkit=2'
const PORT = Number(process.env.T49_PORT ?? 18149)
const OP_RELOAD = 0x0005
const SAFE_R = 40 // spawn's safe_radius (m arc)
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
const tmp = mkdtempSync(join(tmpdir(), 't49-'))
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
  if (method !== 'GET') headers['X-Requested-With'] = 't49'
  if (bearer) headers.Authorization = `Bearer ${bearer}`
  const r = await fetch(base + path, { method, headers, body: body ? J(body) : undefined })
  const text = await r.text()
  let json = null; try { json = JSON.parse(text) } catch {}
  return { status: r.status, json, text }
}
async function makeCharacter (base, tag, ip) {
  const email = `t49-${tag}-${nonce}@example.com`, password = 'soft-death'
  let r = await api(base, '/api/register', { method: 'POST', body: { email, password }, ip })
  check(`register account ${tag}`, r.status === 200, r.status === 200 ? '' : `status ${r.status} ${r.text.slice(0, 120)}`)
  r = await api(base, '/api/game-login', { method: 'POST', body: { email, password }, ip })
  check(`game-login ${tag}`, r.status === 200 && r.json?.session, r.status === 200 ? '' : `status ${r.status} ${r.text.slice(0, 120)}`)
  const name = `t49${tag}-${nonce}`
  r = await api(base, '/api/characters', { method: 'POST', body: { name, body: 'char.player' }, bearer: r.json.session, ip })
  check(`create character ${name}`, r.status === 200 && r.json?.token, r.status === 200 ? '' : `status ${r.status} ${r.text.slice(0, 120)}`)
  return { name: r.json.name, token: r.json.token }
}

// ------------------------------------------------------------------ ws client (t48's, plus health and flags)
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
        c.ents.set(pv.getUint32(o, true), { pos: [pv.getFloat32(o + 4, true), pv.getFloat32(o + 8, true), pv.getFloat32(o + 12, true)], vel: [pv.getFloat32(o + 32, true), pv.getFloat32(o + 36, true), pv.getFloat32(o + 40, true)], health: pv.getUint16(o + 50, true), flags: pv.getUint8(o + 52) })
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
// ------------------------------------------------------------------ t49's own
const UP0 = [0, 1, 0] // the spawn pad's up (spawn sits at the north pole)
const arcOf = (p) => Math.acos(Math.max(-1, Math.min(1, dot(norm(p), UP0)))) * R
// A direction on the camp route (test/lib/world.mjs) at arc metres
// from spawn: open, walkable ground every other harness already walks.
const LEG = [[0, R, 0], campRoute[10]]
function dirAt (arc) {
  let lo = 0, hi = 2
  for (let i = 0; i < 40; i++) {
    const t = (lo + hi) / 2, d = norm(add(LEG[0], scale(sub(LEG[1], LEG[0]), t)))
    if (Math.acos(dot(d, UP0)) * R < arc) lo = t; else hi = t
  }
  return norm(add(LEG[0], scale(sub(LEG[1], LEG[0]), lo)))
}
// Walk to the ground point in direction d (same radius as the walker, so the
// distance is the tangential one).
const walkDir = (c, d, close = 1.2, ms = 40000) => walkTo(c, () => scale(d, Math.hypot(...c.me().pos)), close, ms)
const flagsOf = (c, id) => c.ents.get(id)?.flags ?? 0
const isDowned = (c, id) => (flagsOf(c, id) & FLAG.DOWNED) !== 0
const isDead = (c, id) => (flagsOf(c, id) & FLAG.DEAD) !== 0
const downedEvents = (c, id) => c.events.filter((e) => e.id === EVENT.DOWNED && e.ent === id).map((e) => decodeDowned(e.data))
const channelEnds = (c) => c.events.filter((e) => e.id === EVENT.CHANNEL_END).map((e) => JSON.parse(e.data.toString('utf8')))
const hitsOn = (c, id, from = 0) => c.events.slice(from).filter((e) => e.id === EVENT.HIT && e.ent === id)
// A shoots at B's chest (ADS) until pred() or max shots; reloads on a dry trigger.
async function shootAt (A, B, pred, max = 40) {
  let shots = 0
  for (let tries = 0; shots < max && tries < max * 4; tries++) {
    if (pred()) break
    const tgt = A.ents.get(B.id).pos, up = norm(A.me().pos)
    const dir = norm(sub(add(tgt, scale(norm(tgt), 1.15)), add(A.me().pos, scale(up, 1.6))))
    const m = A.events.length
    A.send([0, 0, ...dir], ACTION.AIM)
    A.ws.send(fire(A.iseq - 1, dir))
    await sleep(220)
    if (A.events.slice(m).some((e) => e.id === EVENT.SHOT_FIRED && e.ent === A.id)) shots++
    else await A.call(OP_RELOAD, {})
  }
  return shots
}
// Stand A `back` metres behind B along the leg (toward spawn; negative =
// farther out than B), facing it.
async function lineUp (A, B, arcB, back) {
  await Promise.all([walkDir(B, dirAt(arcB), 1.0), walkDir(A, dirAt(arcB - back), 1.0)])
  await faceAt(A, A.ents.get(B.id).pos, 1.15)
}
const bagIds = (c) => [...c.spawns].filter(([, v]) => v.type === 9 && v.data.startsWith('bag.body')).map(([id]) => id)

// ================================================================== run
let exitCode = 0
const T0 = Date.now()
let server = null
try {
  const bin = build()
  check('server builds', true, bin)
  const env = { DATABASE_URL: process.env.T49_DATABASE_URL || `sqlite://${join(tmp, 't49.db')}`, SA_START: START }
  server = await startServer(bin, PORT, env, 'server 1')
  const SITE = `http://127.0.0.1:${PORT}`, WS = `ws://127.0.0.1:${PORT}/ws`
  const who = { a: await makeCharacter(SITE, 'a', '198.18.49.1'), b: await makeCharacter(SITE, 'b', '198.18.49.2'), c: await makeCharacter(SITE, 'c', '198.18.49.3') }
  const A = await joinGame(WS, who.a)
  let B = await joinGame(WS, who.b)
  const C = await joinGame(WS, who.c)

  // ---- 1 defs
  const sec = A.defs.security ?? [], items = A.defs.items ?? {}
  const spawnZ = sec.find((z) => z.zone === 'spawn'), campZ = sec.find((z) => z.zone === 'camp')
  check('defs: security list — spawn safe r 40, camp contested', spawnZ?.security === 'safe' && spawnZ.radius === SAFE_R && campZ?.security === 'contested', J(sec))
  check('defs: medkit revives 2 s / 60 %, the stim 1 s / 40 % on the move; bag.body exists',
    items['consumable.medkit']?.consumable?.revive?.seconds === 2 && items['consumable.medkit'].consumable.revive.health === 60 &&
    items['consumable.stim']?.consumable?.revive?.moving === true && items['bag.body']?.stack_max === 1,
    J({ medkit: items['consumable.medkit']?.consumable?.revive, stim: items['consumable.stim']?.consumable?.revive }))

  // Everyone wields its rifle (worn = equipped, kept through death).
  const rifles = {}
  for (const c of [A, B, C]) {
    const r = instancesOf((await bag(c)).inventory, 'weapon.pulse')[0]
    okResult(`${c.name} equips its rifle`, await c.call(OP.EQUIP, { slot: 'primary', uid: r.uid }))
    rifles[c.name] = r
  }

  // ---- 2 C236 the bank
  const bank = B.byDef('npc.bank')[0]
  await approach(B, bank, 2.0, 1.0)
  const peek0 = okResult('C236 open the bank terminal (a peek)', await B.call(OP.CHEST_TAKE, { structure: bank }))
  const put = okResult('C236 put 5 iron ore in the bank', await B.call(OP.CHEST_PUT, { structure: bank, item: 'mat.ore.iron', qty: 5 }))
  check('C236 the bank holds the ore; the bag keeps the other 5', count(put.chest, 'mat.ore.iron') === 5 && count(put.inventory, 'mat.ore.iron') === 5,
    J({ before: peek0.chest, chest: put.chest }))

  // ---- 3 C232 safe: no damage
  await walkDir(A, dirAt(6), 1.0); await walkDir(B, dirAt(10), 1.0)
  await faceAt(A, B.me().pos, 1.15)
  const hp0 = B.me().health, m3 = B.events.length
  const shots3 = await shootAt(A, B, () => false, 8)
  await sleep(300)
  check('C232 in the safe zone: 8 shots at B point blank, no hit, no damage',
    shots3 >= 8 && B.me().health === hp0 && hitsOn(B, B.id, m3).length === 0,
    `shots ${shots3}, health ${hp0} -> ${B.me().health}, arc A ${arcOf(A.me().pos).toFixed(1)} B ${arcOf(B.me().pos).toFixed(1)} m`)

  // ---- 4 C232 contested: damage, then downed
  await lineUp(A, B, 55, 5)
  check('both stand in contested space (past the 40 m border)', arcOf(A.me().pos) > SAFE_R + 2 && arcOf(B.me().pos) > SAFE_R + 2,
    `arc A ${arcOf(A.me().pos).toFixed(1)} B ${arcOf(B.me().pos).toFixed(1)} m`)
  const m4 = B.events.length
  const shots4 = await shootAt(A, B, () => isDowned(B, B.id) || isDead(B, B.id), 30)
  const down1 = await wait(() => downedEvents(B, B.id).find((d) => d.max > 0), 3000)
  check('C232 in contested space A hurts B (hit events on B)', hitsOn(B, B.id, m4).length > 0, `${hitsOn(B, B.id, m4).length} hits in ${shots4} shots`)
  check('C233 at 0 health B is DOWNED, not dead: flag 0x20, a downed event', isDowned(B, B.id) && !isDead(B, B.id) && B.me().health === 0 && !!down1,
    J({ flags: flagsOf(B, B.id), health: B.me().health, down1 }))

  // ---- 5 C233 crawl, bleed, refusals, revive
  const use = await B.call(OP.USE, { item: 'consumable.medkit' })
  check('C233 downed: use is refused `downed`', use?.status === 3 && use.body?.reason === 'downed', J(use))
  const crawl = await leg(B, tangent(sub(dirAt(80), dirAt(55)), norm(B.me().pos)), ACTION.SPRINT | ACTION.JUMP, 1600)
  check('C233 downed: sprint + jump held crawls at <= 0.8 m/s', crawl.median > 0.5 && crawl.median <= 0.85, `median ${crawl.median.toFixed(3)} m/s`)
  await walkTo(C, () => B.me().pos, 1.2, 40000)
  await faceAt(C, B.me().pos, 0.3)
  const drags = () => C.events.filter((e) => e.id === EVENT.DRAG && e.ent === C.id).map((e) => e.data.readUInt32LE(0))
  okResult('C takes hold of B', await C.call(OP.GRAB, { target: B.id }))
  const from = B.me().pos.slice()
  const pull = await leg(C, tangent(sub(dirAt(80), dirAt(55)), norm(C.me().pos)), ACTION.SPRINT | ACTION.JUMP, 3200)
  const gap = dist(B.me().pos, C.me().pos)
  check('it drags B at 1.6 m/s, sprint + jump held, a metre behind', pull.median > 1.4 && pull.median < 1.75 && dist(from, B.me().pos) > 3 && gap > 0.9 && gap < 1.5,
    `median ${pull.median.toFixed(3)} m/s, B moved ${dist(from, B.me().pos).toFixed(2)} m, ${gap.toFixed(2)} m off`)
  check('everybody is told: the `drag` event and the row flags', drags().join() === String(B.id) && (flagsOf(A, B.id) & FLAG.HELD) !== 0 && (flagsOf(A, C.id) & MOVE_MASK) === FLAG.DRAGGING,
    J({ drags: drags(), b: flagsOf(A, B.id), c: flagsOf(A, C.id) }))
  const full = await C.call(OP.REVIVE, { target: B.id })
  check('with both hands full a revive is refused `dragging`', full?.status === 3 && full.body?.reason === 'dragging', J(full))
  okResult('C lets go', await C.call(OP.LET_GO, {}))
  await wait(() => drags().length === 2 && (flagsOf(A, B.id) & FLAG.HELD) === 0, 2000)
  check('and everybody is told of that', drags()[1] === 0 && (flagsOf(A, B.id) & FLAG.HELD) === 0, J(drags()))
  await walkTo(C, () => B.me().pos, 1.2, 5000)
  await faceAt(C, B.me().pos, 0.3)
  const kits0 = count((await bag(C)).inventory, 'consumable.medkit')
  const rev = okResult('C233 C starts a medkit revive on B', await C.call(OP.REVIVE, { target: B.id, item: 'consumable.medkit' }))
  check('C233 the revive is 2 s at 60 % with the medkit', rev.seconds === 2 && rev.health_pct === 60 && rev.item === 'consumable.medkit', J(rev))
  const down2 = await wait(() => downedEvents(B, B.id).find((d) => d.channel === 1), 2000)
  check('C233 the bleed counts down (left at the revive < left when downed); the channel is on the downed event',
    !!down2 && down2.left < down1.left && down2.actor === C.id, J({ down1, down2 }))
  const end = await wait(() => channelEnds(C).find((e) => e.target === B.id), 5000)
  await wait(() => !isDowned(B, B.id), 2000)
  const kits1 = count((await bag(C)).inventory, 'consumable.medkit')
  check('C233 the revive completes: B stands at 60 health, C spent one medkit', end?.reason === 'done' && !isDowned(B, B.id) && B.me().health === 60 && kits1 === kits0 - 1,
    J({ end, health: B.me().health, kits0, kits1 }))

  // ---- 6 C234 execute drops the bag
  await lineUp(A, B, 55, 4)
  await shootAt(A, B, () => isDowned(B, B.id) || isDead(B, B.id), 30)
  check('A downs B again', isDowned(B, B.id), J({ flags: flagsOf(B, B.id) }))
  const carried = (await bag(B)).inventory
  await walkTo(A, () => B.me().pos, 1.0, 20000)
  const exR = await A.call(OP.EXECUTE, { target: B.id })
  const ex = okResult(`C234 A executes B (2 s) from ${dist(A.me().pos, B.me().pos).toFixed(2)} m`, exR)
  const died = await wait(() => B.events.some((e) => e.id === EVENT.DEATH && e.ent === B.id) || isDead(B, B.id), 5000)
  const deathPos = [...B.me().pos], home = nearestSafe(deathPos) // respawn: the safe zone nearest the body, by arc
  const bagId = await wait(() => bagIds(C)[0], 3000)
  check('C234 the execution kills B and drops a bag.body', ex.seconds === 2 && !!died && !!bagId, J({ ex, bag: bagId && C.spawns.get(bagId) }))
  await wait(() => C.ents.get(bagId), 3000) // the spawn row leads its first snapshot row
  await approach(C, bagId, 1.5, 0.3)
  const look = okResult('C234 C (not B, no party) opens the bag', await C.call(OP.CHEST_TAKE, { structure: bagId }))
  const inBag = look.chest ?? []
  check('C234 the bag holds what B carried, not the worn rifle',
    count(inBag, 'mat.ore.iron') === 5 && count(inBag, 'consumable.medkit') === 2 && count(inBag, 'ammo.cell') > 0 && !inBag.some((s) => s.uid === rifles[B.name].uid),
    J({ inBag, carried: carried.map((s) => `${s.item}x${s.qty}`) }))
  const putIn = await C.call(OP.CHEST_PUT, { structure: bagId, item: 'consumable.medkit', qty: 1 })
  check('C234 nothing goes into a bag: put refused `wrong_station`', putIn?.status === 3 && putIn.body?.reason === 'wrong_station', J(putIn))
  for (const s of inBag) okResult(`C234 C loots ${s.item} x${s.qty}`, await C.call(OP.CHEST_TAKE, s.uid ? { structure: bagId, uid: s.uid } : { structure: bagId, item: s.item, qty: s.qty }))
  const gone = await wait(() => !C.spawns.has(bagId), 3000)
  check('C234 the emptied bag is removed', !!gone, '')
  const back = await wait(() => !isDead(B, B.id) && !isDowned(B, B.id) && B.me().health >= 100, 15000)
  const invB = (await bag(B))
  check(`C234 B respawns at the nearest safe zone (${home.id}, ${arcBetween(deathPos, home.dir).toFixed(1)} m from the death) with the worn rifle, nothing else carried`,
    !!back && arcBetween(B.me().pos, home.dir) < 10 && invB.equipped?.primary?.uid === rifles[B.name].uid && invB.inventory.every((s) => s.uid === rifles[B.name].uid || s.item === 'undersuit.standard'),
    J({ home: home.id, arc: arcBetween(B.me().pos, home.dir).toFixed(1), equipped: invB.equipped?.primary?.uid, inventory: invB.inventory.map((s) => `${s.item}x${s.qty}`) }))

  // ---- 7 C235 no bag in the safe zone
  const qm = B.byDef('npc.mira')[0]
  await approach(B, qm, 2.2, 1.7)
  okResult('B buys 30 cells to carry', await B.call(OP.SHOP_BUY, { npc: qm, item: 'ammo.cell', qty: 30 }))
  await sleep(3200) // the respawn invulnerability (3 s)
  await lineUp(A, B, SAFE_R + 2.5, -5) // A stands OUTSIDE B, shooting inward: both contested
  await shootAt(A, B, () => isDowned(B, B.id) || isDead(B, B.id), 30)
  check('B is downed 2.5 m outside the border', isDowned(B, B.id) && arcOf(B.me().pos) > SAFE_R, `arc ${arcOf(B.me().pos).toFixed(1)} m`)
  const inward = () => tangent(sub(scale(UP0, R), B.me().pos), norm(B.me().pos))
  for (let t0 = Date.now(); Date.now() - t0 < 15000 && arcOf(B.me().pos) > SAFE_R - 1.5;) { B.send([0, 1, ...norm(inward())]); await sleep(50) }
  for (let i = 0; i < 6; i++) { B.send([0, 0, ...norm(inward())]); await sleep(60) }
  check('C235 the downed body crawled back inside the safe zone', isDowned(B, B.id) && arcOf(B.me().pos) < SAFE_R, `arc ${arcOf(B.me().pos).toFixed(1)} m`)
  const bags0 = bagIds(C).length
  okResult('C235 B gives up', await B.call(OP.GIVE_UP, {}))
  await wait(() => isDead(B, B.id), 3000)
  await sleep(1500)
  check('C235 a death in the safe zone drops no bag', bagIds(C).length === bags0 && bagIds(A).length === bags0, `bags ${bagIds(C).length}`)
  await wait(() => !isDead(B, B.id) && B.me().health >= 100, 15000)
  check('C235 B kept what it carried (30 cells)', count((await bag(B)).inventory, 'ammo.cell') === 30, J((await bag(B)).inventory.map((s) => `${s.item}x${s.qty}`)))

  // ---- 8 guards: an aggressor in the safe zone is shot; C is not
  const mA = A.events.length
  await walkDir(A, dirAt(12), 1.5, 30000)
  const guards = A.byDef('npc.guard')
  const guarded = await wait(() => hitsOn(A, A.id, mA).length > 0, 12000)
  check('guards: A (hurt a player < 60 s ago) is shot inside the safe zone', !!guarded && guards.length > 0,
    J({ guards, hits: hitsOn(A, A.id, mA).length, shooter: guarded ? hitsOn(A, A.id, mA).map((e) => e.data.readUInt32LE(0)) : null }))
  const mC = C.events.length
  await walkDir(C, dirAt(14), 1.5, 30000); await sleep(3000)
  check('guards: C (no aggression) walks past unharmed', hitsOn(C, C.id, mC).length === 0, `${hitsOn(C, C.id, mC).length} hits`)

  // ---- 9 C236 the bank survives death and restart
  await approach(B, bank, 2.0, 1.0)
  let peek = okResult('C236 after the death: the bank still holds 5 ore', await B.call(OP.CHEST_TAKE, { structure: bank }))
  check('C236 bank contents survived two deaths', count(peek.chest, 'mat.ore.iron') === 5, J(peek.chest))
  for (const c of [A, B, C]) c.close()
  await stopServer(server)
  server = await startServer(bin, PORT, env, 'server 2')
  B = await joinGame(WS, who.b)
  const bank2 = B.byDef('npc.bank')[0]
  await approach(B, bank2, 2.0, 1.0)
  peek = okResult('C236 after a restart: open the bank', await B.call(OP.CHEST_TAKE, { structure: bank2 }))
  check('C236 the bank survived the restart: 5 iron ore', count(peek.chest, 'mat.ore.iron') === 5, J(peek.chest))
  B.close()
} catch (e) {
  exitCode = 1
  if (!(e instanceof Fail)) console.log(`FAIL unexpected: ${e?.stack ?? e}`)
  if (server) console.log(`--- server log tail:\n${server.log.filter((l) => !l.includes('"msg":"tick ')).slice(-25).join('\n')}`)
} finally {
  for (const c of socks) try { c.ws.close() } catch {}
  for (const p of procs) await stopServer(p)
  rmSync(tmp, { recursive: true, force: true })
}
console.log(`\nOVERALL: ${exitCode ? 'FAIL' : `PASS (${passed} checks)`}  ${((Date.now() - T0) / 1000).toFixed(0)} s`)
process.exit(exitCode)
