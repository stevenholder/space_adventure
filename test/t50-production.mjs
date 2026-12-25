#!/usr/bin/env node
/**
 * t50 — Phase 33 production chain, over the wire (docs/GDD.md "The
 * production chain", ROADMAP "Phase 33", C237–C242).
 *
 * Self-contained: the test BUILDS the server and runs it itself, because
 * C239 is a machine queue that finishes across a restart.
 *   server 1  DATABASE_URL=sqlite://<tmp>/t50.db (or T50_DATABASE_URL, a
 *             Postgres DSN), accounts only, SA_START "" — a character
 *             starts with NOTHING, as in prod — and SA_TIME_SCALE=0.02 so
 *             every gather/craft channel, node respawn and machine unit runs
 *             fifty times faster. SA_CARRY_KG=1000: the bootstrap carries a
 *             base's worth of ore in one bag (weight is Phase 30's test,
 *             not this one's).
 *   server 2  the SAME db, NO time scale: A queues eight real-time smelts
 *             (~3 s each) and logs out; server 2 is SIGTERMed mid-queue.
 *   server 3  the SAME db again, down ~8 s later: the queue finishes from
 *             its timestamps with nobody online.
 *   server 4  SA_GUESTS=1, SA_START seeds graded components + credits:
 *             the vendor's caps and the grade → quality formula.
 *
 * Steps (one PASS/FAIL line each, exit 1 at the FIRST fail):
 *  1 C241 from nothing: A has 0 cr and an empty bag. Scrap by hand at the
 *    pad wreck, parts + the crude drill in the hands, then every raw the
 *    rifle needs mined at the pad (grade 1), refined at the pad forge.
 *  2 the relay: first_scrap (10 scrap) pays 180 cr; the first frame,
 *    casing and panel at the relay workbench; a workbench by hand. One
 *    carbon mined at the relay is grade 2 and stays its own stack (C242).
 *  3 the pad: copper ore bought at the quartermaster (grade 1, a daily
 *    cap); the bench placed by the forge; benches, chests and a smelter
 *    built until Construction 5; the assembler.
 *  4 C240: the smelter linked to an input chest of ore and an output chest:
 *    it pulls the ore and fills the output chest with ingots.
 *  5 C237: receiver + barrel + stock + grip + emitter made at the placed
 *    bench from parts A made from refined A made from raws A mined; the
 *    assembler takes them from its input buffer and lands the Pulse Rifle
 *    with A as maker and the formula's quality.
 *  6 C239: restart without the time scale, queue eight smelts, log out,
 *    SIGTERM mid-queue, down ~8 s, start again, rejoin: all eight landed,
 *    the XP is paid on that first touch.
 *  7 server 4: C241 the stock is only basics (crude tools, Scout armor,
 *    sidearm, cells, medkit, grade-1 raws/refined with a daily cap of 20);
 *    the 21st ore is `daily_limit`. C242 two grades of one ore are two
 *    stacks and a graded chest_put moves only that grade. C238 sidearms
 *    from grade-1 vs grade-5 components: quality = skill term + 6 × grade,
 *    the same inputs give the same number.
 *
 * Run (from the repo root):  node test/t50-production.mjs
 *   SA_SERVER_BIN=<path> skips the build; T50_PORT=<n> pins the servers to
 *   n..n+3; T50_DATABASE_URL=postgres://... runs servers 1–3 on Postgres.
 * Budget: about six minutes (the bootstrap's walking dominates).
 */
import { spawn, execFileSync } from 'node:child_process'
import { mkdtempSync, rmSync } from 'node:fs'
import { createServer } from 'node:net'
import { tmpdir } from 'node:os'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { EVENT, OP, TYPE_STRUCTURE } from './lib/wire.mjs'

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..')
const OP_MISSION_ACCEPT = 0x000a, OP_MISSION_TURNIN = 0x000c
const TS = 0.02
const RIFLE = 'weapon.pulse', RIFLE_COMPS = ['comp.receiver', 'comp.barrel', 'comp.stock', 'comp.grip', 'comp.emitter']
const RAW_NODE = {
  'mat.scrap': 'node.wreck', 'mat.ore.iron': 'node.ore.iron', 'mat.carbon': 'node.carbon', 'mat.silica': 'node.silica',
  'mat.sulfur': 'node.sulfur', 'mat.resin': 'node.resin', 'mat.ice': 'node.ice', 'mat.crystal': 'node.crystal',
}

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
const wait = async (fn, ms = 6000) => { const t0 = Date.now(); while (Date.now() - t0 < ms) { const v = fn(); if (v) return v; await sleep(25) } return null }
const gradeOf = (s) => (s.grade ?? 0) <= 1 ? 1 : s.grade
const count = (stacks, item, grade = 0) => (stacks ?? []).filter((s) => s.item === item && (!grade || gradeOf(s) === grade)).reduce((n, s) => n + (s.qty || 1), 0)
const J = (x) => JSON.stringify(x)
// sim/quality.go: SkillTerm rescaled to 10..70, + 6 × mean grade, clamped.
const skillTerm = (level) => 10 + Math.floor((60 * (Math.max(1, Math.min(99, level)) - 1) + 49) / 98)
const gradedQuality = (level, mean) => Math.max(1, Math.min(100, skillTerm(level) + Math.round(6 * (mean <= 0 ? 1 : mean))))

// ------------------------------------------------------------------ checks
class Fail extends Error {}
let passed = 0
const check = (name, ok, detail = '') => {
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`)
  if (!ok) throw new Fail(name)
  passed++
}
const okResult = (name, r) => {
  const why = !r ? 'no cmd_result within 6 s'
    : r.status === 1 ? `status 1 unknown opcode 0x${r.op.toString(16)} — the server predates Phase 33`
      : `status ${r.status} ${J(r.body)}`
  check(name, r?.status === 0, r?.status === 0 ? '' : why)
  return r.body
}
const refused = (name, r, reason) => {
  const ok = r?.status === 3 && r.body?.reason === reason
  check(name, ok, ok ? '' : `want ${reason}, got ${r ? `status ${r.status} ${J(r.body)}` : 'nothing'}`)
}
const note = (s) => console.log(`  .. ${s}`)

// ------------------------------------------------------------------ server process
const tmp = mkdtempSync(join(tmpdir(), 't50-'))
const procs = new Set()
let fixedPort = Number(process.env.T50_PORT ?? 0)
async function freePort () {
  if (fixedPort) return fixedPort++
  return new Promise((res, rej) => {
    const s = createServer(); s.unref(); s.on('error', rej)
    s.listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => res(p)) })
  })
}
function build () {
  if (process.env.SA_SERVER_BIN) return process.env.SA_SERVER_BIN
  const bin = join(tmp, 'sa-server')
  execFileSync('go', ['build', '-o', bin, './cmd/server'], { cwd: join(ROOT, 'server'), stdio: 'inherit' })
  return bin
}
async function startServer (bin, port, env, tag) {
  const p = spawn(bin, ['-listen', `127.0.0.1:${port}`, '-metrics', ''], {
    env: { ...process.env, SA_GUESTS: '', SA_START: '', SA_TIME_SCALE: '', SA_CARRY_KG: '1000', ...env },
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
async function api (base, path, { method = 'GET', body, bearer, ip = '198.18.50.1' } = {}) {
  const headers = { 'Content-Type': 'application/json', 'CF-Connecting-IP': ip }
  if (method !== 'GET') headers['X-Requested-With'] = 't50'
  if (bearer) headers.Authorization = `Bearer ${bearer}`
  const r = await fetch(base + path, { method, headers, body: body ? J(body) : undefined })
  const text = await r.text()
  let json = null; try { json = JSON.parse(text) } catch {}
  return { status: r.status, json, text }
}
async function makeCharacter (base, tag, ip) {
  const email = `t50-${tag}-${nonce}@example.com`, password = 'production-chain'
  let r = await api(base, '/api/register', { method: 'POST', body: { email, password }, ip })
  check(`register account ${tag}`, r.status === 200, r.status === 200 ? '' : `status ${r.status} ${r.text.slice(0, 120)}`)
  r = await api(base, '/api/game-login', { method: 'POST', body: { email, password }, ip })
  check(`game-login ${tag}`, r.status === 200 && r.json?.session, r.status === 200 ? '' : `status ${r.status} ${r.text.slice(0, 120)}`)
  const name = `t50${tag}-${nonce}`
  r = await api(base, '/api/characters', { method: 'POST', body: { name, body: 'char.player' }, bearer: r.json.session, ip })
  check(`create character ${name}`, r.status === 200 && r.json?.token, r.status === 200 ? '' : `status ${r.status} ${r.text.slice(0, 120)}`)
  return { name: r.json.name, token: r.json.token }
}

// ------------------------------------------------------------------ ws client
const socks = new Set()
function connect (url, name, token) {
  const ws = new WebSocket(url)
  ws.binaryType = 'arraybuffer'
  const c = { ws, name, id: 0, ents: new Map(), spawns: new Map(), results: [], xp: [], crafts: [], gathers: [], defs: null, seq: 1, iseq: 1, closed: null }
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
        c.ents.set(pv.getUint32(o, true), {
          pos: [pv.getFloat32(o + 4, true), pv.getFloat32(o + 8, true), pv.getFloat32(o + 12, true)],
          health: pv.getUint16(o + 50, true),
        })
      }
    } else if (t === 0x0007) {
      const id = pv.getUint16(4, true), data = dec.decode(p.subarray(10, 10 + pv.getUint32(6, true))), at = Date.now()
      if (id === EVENT.SKILL_XP) c.xp.push({ ...JSON.parse(data), at })
      else if (id === EVENT.CRAFT_END) c.crafts.push({ ...JSON.parse(data), at })
      else if (id === EVENT.GATHER_END) c.gathers.push({ ...JSON.parse(data), at })
    } else if (t === 0x000f) {
      const raw = dec.decode(p.subarray(9, 9 + pv.getUint32(5, true)))
      let body = {}; try { body = raw ? JSON.parse(raw) : {} } catch { body = { raw } }
      c.results.push({ seq: pv.getUint16(0, true), op: pv.getUint16(2, true), status: pv.getUint8(4), body })
    }
  })
  c.me = () => c.ents.get(c.id)
  c.call = async (op, body, ms = 6000) => {
    // The reliable channel's rate limit is 10/s, burst 20: pace the bot.
    await sleep(60)
    const seq = c.seq++ & 0xffff; c.ws.send(cmd(seq, op, body))
    return wait(() => c.results.find((r) => r.seq === seq && r.op === op), ms)
  }
  c.send = (v, mask = 0) => c.ws.send(input(v, mask, c.iseq++))
  c.byDef = (def) => [...c.spawns].filter(([, v]) => v.data === def || v.data.startsWith(def + '\0')).map(([id]) => id)
  // skill_xp is flushed by the once-a-second skills sweep: settle() first.
  c.settle = () => sleep(1500)
  c.level = (skill) => c.xp.filter((x) => x.skill === skill).at(-1)?.level ?? 1
  c.close = () => { try { c.ws.close() } catch {} socks.delete(c) }
  return c
}
async function joinGame (url, who, token) {
  const c = connect(url, who.name ?? who, token)
  const ok = await wait(() => c.closed || (c.id && c.me() && c.defs ? c : null), 15000)
  check(`${c.name} joins`, ok === c, ok === c ? `entity ${c.id}` : `close ${c.closed ?? 'timeout'}`)
  await sleep(400)
  return c
}

// ------------------------------------------------------------------ movement
async function walkTo (c, target, close, timeoutMs = 40000) {
  const at = typeof target === 'function' ? target : () => target
  const t0 = Date.now()
  let lastPos = c.me().pos.slice(), lastMove = Date.now()
  while (Date.now() - t0 < timeoutMs) {
    const d = sub(at(), c.me().pos)
    if (Math.hypot(...d) <= close) break
    const up = norm(c.me().pos)
    if (dist(c.me().pos, lastPos) > 0.5) { lastPos = c.me().pos.slice(); lastMove = Date.now() }
    const lk = norm(tangent(d, up))
    c.send([0, 1, ...lk], Date.now() - lastMove > 1000 ? 0x0003 : 0x0001)
    await sleep(50)
  }
  for (let i = 0; i < 6; i++) { const lk = norm(tangent(sub(at(), c.me().pos), norm(c.me().pos))); c.send([0, 0, ...lk]); await sleep(60) }
  return dist(at(), c.me().pos)
}
async function faceAt (c, pos, aim = 0.6) {
  for (let i = 0; i < 8; i++) {
    const up = norm(c.me().pos), tUp = norm(pos)
    const eye = add(c.me().pos, scale(up, 1.7))
    c.send([0, 0, ...norm(sub(add(pos, scale(tUp, aim)), eye))])
    await sleep(50)
  }
  await sleep(100)
}
async function faceDir (c, dir) {
  for (let i = 0; i < 8; i++) { c.send([0, 0, ...norm(tangent(dir, norm(c.me().pos)))]); await sleep(60) }
  await sleep(150)
}
async function approach (c, id, close = 2.0, aim = 0.6) {
  const at = () => c.ents.get(id)?.pos
  if (!at()) throw new Fail(`entity ${id} is not in ${c.name}'s snapshot`)
  let d = await walkTo(c, at, close, 90000)
  // Wedged on a prop: come at it from each side in turn.
  for (const h of d > close + 0.5 ? headings(c) : []) {
    await walkTo(c, add(at(), scale(h, 4)), 1.0, 8000)
    d = await walkTo(c, at, close, 8000)
    if (d <= close + 0.5) break
  }
  if (d > close + 0.5) note(`${c.name} stopped ${d.toFixed(1)} m from ${id}`)
  await faceAt(c, at(), aim)
  return d
}
function headings (c) {
  const up = norm(c.me().pos)
  const e0 = cross([0, 1, 0], up)
  const east = norm(Math.hypot(...e0) > 1e-3 ? e0 : cross([1, 0, 0], up))
  const north = cross(up, east)
  return [east, north, scale(east, -1), scale(north, -1)]
}
async function placeSomewhere (c, item, tag, firstStep = 6) {
  const heads = headings(c)
  let last = null
  for (let i = 0; i < 12; i++) {
    const h = heads[i % 4]
    const step = i === 0 ? firstStep : 3 + 2 * Math.floor(i / 4)
    if (step > 0) await walkTo(c, add(c.me().pos, scale(h, step)), 0.8, 8000)
    await faceDir(c, heads[(i + 1) % 4])
    last = await c.call(OP.PLACE, { item })
    if (last?.status === 0) return last.body
    if (!(last?.status === 3 && last.body?.reason === 'no_room')) break
  }
  okResult(`${tag}: place ${item}`, last)
}

// ================================================================== run
const servers = []
let exitCode = 0
const T0 = Date.now()
const budget = []
const lap = (what, t) => { budget.push([what, ((Date.now() - t) / 1000).toFixed(1)]); return Date.now() }
try {
  const bin = build()
  check('server builds', true, bin)
  const dbUrl = process.env.T50_DATABASE_URL || `sqlite://${join(tmp, 't50.db')}`
  const port1 = await freePort()
  let srv = await startServer(bin, port1, { DATABASE_URL: dbUrl, SA_TIME_SCALE: String(TS) }, 'server 1')
  servers.push(srv)
  check('server 1 up (store, accounts only, nothing at start, time ×0.02)', true, `:${port1} ${dbUrl.split(':')[0]}`)
  const SITE1 = `http://127.0.0.1:${port1}`
  const who = await makeCharacter(SITE1, 'a', '198.18.50.1')
  let A = await joinGame(`ws://127.0.0.1:${port1}/ws`, who, who.token)
  const defs = A.defs
  const R = Object.fromEntries(defs.recipes.filter((r) => !r.output.skin).map((r) => [r.output.item, r]))
  const I = defs.items

  // C237 by data first: the rifle's recipe is its five components, each
  // from parts, each part from refined.
  const rifleR = R[RIFLE]
  check('C237 the Pulse Rifle takes receiver + barrel + stock + grip + emitter (assembler)',
    J(rifleR.inputs.map((i) => i.item)) === J(RIFLE_COMPS) && rifleR.station === 'assembler', `${J(rifleR.inputs)} at ${rifleR.station}`)
  const tierOf = (id) => I[id]?.tier ?? 'final'
  const badTier = RIFLE_COMPS.flatMap((c) => R[c].inputs.filter((p) => tierOf(p.item) !== 'part').map((p) => `${c}<-${p.item}`))
    .concat(RIFLE_COMPS.flatMap((c) => R[c].inputs.flatMap((p) => R[p.item].inputs.filter((f) => tierOf(f.item) !== 'refined').map((f) => `${p.item}<-${f.item}`))))
  check('C237 each component from parts, each part from refined', badTier.length === 0, badTier.join(' '))

  let inv = null
  const bag = async (c = A) => { const r = await c.call(OP.INVENTORY, {}); inv = r?.body ?? inv; return inv }
  const have = (item, grade = 0) => count(inv?.inventory, item, grade)
  inv = await bag()
  check('C241 A starts with 0 cr and nothing but the issued undersuit', inv?.credits === 0 && (inv.inventory ?? []).map(s => s.item).join() === 'undersuit.standard', `${inv?.credits} cr ${J(inv?.inventory)}`)

  const forge = A.byDef('npc.forge')[0], relayBench = A.byDef('npc.workbench')[0]
  const qm = A.byDef('npc.mira')[0], board = A.byDef('npc.dispatcher')[0]
  check('the pad forge, relay bench, quartermaster and dispatcher are in the world', !!(forge && relayBench && qm && board), J({ forge, relayBench, qm, board }))
  const forgePos = A.ents.get(forge).pos
  let placedBench = 0
  const gathered = {}, made = {}
  let tool = false

  /** Gather one unit of `item` at the nearest live node near `around`. */
  async function gatherAt (item, around) {
    const def = RAW_NODE[item]
    for (let tries = 0; tries < 400; tries++) {
      const ids = A.byDef(def).filter((id) => A.ents.get(id)?.health > 0)
        .sort((a, b) => dist(A.ents.get(a).pos, around) - dist(A.ents.get(b).pos, around))
      const near = ids.filter((id) => dist(A.ents.get(id).pos, around) < 45)
      if (near.length === 0) { await sleep(200); continue }
      const node = near[0]
      await approach(A, node, 2.0, 0.6)
      const n = A.gathers.length
      const r = await A.call(OP.GATHER, { node })
      if (r?.status !== 0) { await sleep(150); continue }
      const end = await wait(() => A.gathers.length > n ? A.gathers.at(-1) : null, (r.body.duration + 3) * 1000)
      if (end?.reason === 'done') { gathered[item] = (gathered[item] ?? 0) + end.qty; return end }
    }
    throw new Fail(`could not gather ${item} near ${J(around.map((x) => Math.round(x)))}`)
  }
  async function gatherTo (item, qty, around = forgePos) {
    await bag()
    while (have(item) < qty) { await gatherAt(item, around); await bag() }
  }
  async function stationOf (r) {
    if (r.station === 'hand') return 0
    if (r.station === 'forge') return forge
    if (r.station === 'bench') return placedBench || relayBench
    throw new Fail(`no station for ${r.id} (${r.station})`)
  }
  /** Craft units of r at its station, waiting out every unit. */
  async function craftUnits (r, units, pick) {
    const npc = await stationOf(r)
    if (npc) await approach(A, npc, 2.0, npc === placedBench ? 0.6 : 0.9)
    const from = A.crafts.length
    const res = await A.call(OP.CRAFT, { npc, recipe: r.id, qty: units, ...(pick ? { pick } : {}) })
    okResult(`craft ${units}× ${r.output.item} at ${r.station}`, res)
    const tray = res.body.bench ?? res.body.forge
    if (tray) {
      await sleep(tray.Remaining * 1000 + 100)
      okResult('collect batch', await A.call(OP.CRAFT, { npc, collect: true }))
    } else {
      const ends = await wait(() => { const e = A.crafts.slice(from); return e.length >= units || e.some((x) => x.reason !== 'done') ? e : null }, (res.body.duration * units + 5) * 1000)
      const bad = (ends ?? []).find((e) => e.reason !== 'done')
      if (!ends || bad) throw new Fail(`craft ${r.id}: ${J(ends)}`)
    }
    made[r.output.item] = (made[r.output.item] ?? 0) + units * r.output.qty
    await bag()
  }
  /** Have qty of item: mine a raw, buy copper, or craft (inputs first). */
  async function ensure (item, qty) {
    await bag()
    for (let guard = 0; have(item) < qty && guard < 6; guard++) {
      if (item === 'mat.ore.copper') throw new Fail(`copper ore short: ${have(item)} < ${qty} (buy it first)`)
      if (RAW_NODE[item]) { await gatherTo(item, qty); continue }
      const r = R[item]
      if (!r) throw new Fail(`no recipe for ${item}`)
      const units = Math.ceil((qty - have(item)) / r.output.qty)
      for (let k = 0; k < 4; k++) {
        for (const i of r.inputs) await ensure(i.item, i.qty * units)
        await bag()
        if (r.inputs.every((i) => have(i.item) >= i.qty * units)) break
      }
      await craftUnits(r, units)
    }
    if (have(item) < qty) throw new Fail(`ensure ${item}×${qty}: have ${have(item)}`)
  }

  // ---- 1. from nothing at the pad
  let t = Date.now()
  await gatherTo('mat.scrap', 10)
  check('C241 scrap by hand at the pad wreck (grade 1)', have('mat.scrap', 1) >= 10 && !inv.inventory.some((s) => s.item === 'mat.scrap' && gradeOf(s) !== 1), `${have('mat.scrap')} scrap`)
  await ensure('tool.drill.crude', 1)
  const eq = await A.call(OP.EQUIP, { slot: 'tool', item: 'tool.drill.crude' })
  tool = eq?.status === 0
  check('C241 the crude drill is made in the hands and equipped', tool, J(eq?.body?.equipped?.tool))
  t = lap('scrap by hand, parts, crude drill', t)

  // Everything the relay visit needs, refined at the pad forge: the first
  // frame (4 rods + a plate) and panel (2 plates + a casing's polymer and
  // parts), plus ten scrap for the mission.
  await ensure('mat.rod', 4); await ensure('mat.plate.steel', 3); await ensure('mat.polymer', 1); await ensure('mat.parts', 1)
  await gatherTo('mat.scrap', 10 + have('mat.parts') * 0)
  check('C237 raws mined at the pad, refined at the pad forge', made['mat.steel'] >= 3 && made['mat.ingot.iron'] >= 5 && gathered['mat.carbon'] > 0, `gathered ${J(gathered)}`)
  t = lap('first frame + panel refined at the pad', t)

  // ---- 2. the relay
  await approach(A, board, 2.2, 1.6)
  okResult('accept first_scrap at the relay board', await A.call(OP_MISSION_ACCEPT, { id: 'mission.first_scrap' }))
  const ti = await A.call(OP_MISSION_TURNIN, { npc: board, id: 'mission.first_scrap' })
  okResult('turn in ten scrap', ti)
  inv = await bag()
  check('C241 first_scrap pays 180 cr — a fresh character\'s first money', inv.credits === 180, `${inv.credits} cr`)
  const relayPos = A.ents.get(relayBench).pos
  // C242 on the world's own data: the relay's nodes are grade 2.
  await gatherAt('mat.carbon', relayPos)
  inv = await bag()
  check('C242 relay carbon is grade 2 and its own stack beside the pad\'s grade 1',
    inv.inventory.filter((s) => s.item === 'mat.carbon').length >= (have('mat.carbon', 1) > 0 ? 2 : 1) && have('mat.carbon', 2) >= 1,
    J(inv.inventory.filter((s) => s.item === 'mat.carbon')))
  await ensure('structure.bench', 1)
  check('C241 a workbench made by hand from a frame + panel from the relay bench', have('structure.bench') === 1, `construction ${A.level('construction')}`)
  t = lap('relay: mission, first frame/panel, workbench', t)

  // ---- 3. the pad: copper, the bench, Construction 5, the assembler
  await approach(A, qm, 2.2, 1.6)
  const list = okResult('shop_list at the quartermaster', await A.call(OP.SHOP_LIST, { npc: qm }))
  const cuRow = (list.stock ?? list.items ?? []).find((s) => s.item === 'mat.ore.copper')
  check('C241 the quartermaster sells grade-1 copper ore under a daily cap', !!cuRow && cuRow.daily > 0 && cuRow.price * 8 <= 180, J(cuRow))
  const buy = okResult('buy 8 copper ore', await A.call(OP.SHOP_BUY, { npc: qm, item: 'mat.ore.copper', qty: 8 }))
  inv = await bag()
  check('C241 bought copper is grade 1, daily_left counts down', have('mat.ore.copper', 1) === 8 && buy.daily_left === cuRow.daily - 8, `daily_left ${buy.daily_left}`)

  await walkTo(A, forgePos, 3)
  const pb = await placeSomewhere(A, 'structure.bench', 'the bench', 3)
  placedBench = pb.structure
  await wait(() => A.ents.get(placedBench), 2000) // the place reply can lead the snapshot row by a tick
  check('the workbench placed by the pad forge', !!placedBench && dist(A.ents.get(placedBench)?.pos ?? [0, 0, 0], forgePos) < 30, `id ${placedBench}`)
  const benchPos = () => A.ents.get(placedBench).pos

  // Construction: benches (60) to 3, a chest (40) and the smelter (202) to 5.
  for (let i = 0; i < 2; i++) {
    await ensure('structure.bench', 1)
    await walkTo(A, benchPos(), 3)
    await placeSomewhere(A, 'structure.bench', `bench ${i + 2}`, 4)
  }
  await A.settle()
  check('Construction 3 from three benches', A.level('construction') >= 3, `construction ${A.level('construction')}`)
  const chestIds = []
  for (let i = 0; i < 2; i++) { await ensure('structure.chest', 1); await walkTo(A, benchPos(), 3); chestIds.push((await placeSomewhere(A, 'structure.chest', `chest ${i + 1}`, 0)).structure) }
  await ensure('structure.smelter', 1)
  await A.settle()
  check('Construction 5 after the chests and the smelter', A.level('construction') >= 5, `construction ${A.level('construction')}, engineering ${A.level('engineering')}`)
  await walkTo(A, A.ents.get(chestIds[0]).pos, 2.5)
  const smelter = (await placeSomewhere(A, 'structure.smelter', 'the smelter', 0)).structure
  await wait(() => A.ents.get(smelter), 2000)
  // A link reaches 6 m: a chest the placement walk left further off is
  // picked up (1.5 s channel) and put down again beside the smelter.
  for (let k = 0; k < chestIds.length; k++) {
    for (let tries = 0; tries < 4; tries++) {
      await wait(() => A.ents.get(chestIds[k]), 2000)
      const d = dist(A.ents.get(chestIds[k]).pos, A.ents.get(smelter).pos)
      if (d <= 5.5) break
      note(`chest ${k + 1} is ${d.toFixed(1)} m from the smelter: moving it`)
      await approach(A, chestIds[k], 2.2)
      okResult(`pick up chest ${k + 1}`, await A.call(OP.PICK_UP, { structure: chestIds[k] }))
      await wait(async () => false, 10)
      for (let i = 0; i < 40 && (await bag(), have('structure.chest') === 0); i++) await sleep(150)
      await walkTo(A, A.ents.get(smelter).pos, 2.0)
      chestIds[k] = (await placeSomewhere(A, 'structure.chest', `chest ${k + 1} again`, 0)).structure
    }
  }
  await ensure('structure.assembler', 1)
  await walkTo(A, benchPos(), 3)
  const assembler = (await placeSomewhere(A, 'structure.assembler', 'the assembler', 2)).structure
  check('the smelter and the assembler are placed', !!smelter && !!assembler, J({ smelter, assembler }))
  t = lap('pad: copper, bench, Construction 5, smelter, assembler', t)

  // ---- 4. C240 linked chests
  const machine = (id, body) => A.call(OP.MACHINE, { structure: id, ...body })
  await gatherTo('mat.ore.iron', 6)
  await approach(A, chestIds[0], 2.2)
  okResult('6 iron ore into the input chest', await A.call(OP.CHEST_PUT, { structure: chestIds[0], item: 'mat.ore.iron', qty: 6 }))
  await approach(A, smelter, 2.2)
  let lin = await machine(smelter, { action: 'link', side: 'in', target: chestIds[0] })
  let lout = await machine(smelter, { action: 'link', side: 'out', target: chestIds[1] })
  if (lin?.status !== 0 || lout?.status !== 0) note(`link: ${J(lin?.body)} ${J(lout?.body)} (chests ${J(chestIds.map((id) => dist(A.ents.get(id).pos, A.ents.get(smelter).pos).toFixed(1)))} m from the smelter)`)
  okResult('link the input chest', lin); okResult('link the output chest', lout)
  okResult('queue 3 iron ingots on the smelter', await machine(smelter, { action: 'queue', recipe: R['mat.ingot.iron'].id, qty: 3 }))
  let view = null
  await wait(async () => false, 10)
  for (let i = 0; i < 40; i++) { await sleep(500); view = (await machine(smelter, { action: 'peek' }))?.body; if (view && view.jobs.length === 0) break }
  await approach(A, chestIds[1], 2.2)
  const outChest = (await A.call(OP.CHEST_TAKE, { structure: chestIds[1], item: '', qty: 0 }))?.body?.chest
  await approach(A, chestIds[0], 2.2)
  const inChest = (await A.call(OP.CHEST_TAKE, { structure: chestIds[0], item: '', qty: 0 }))?.body?.chest
  check('C240 the smelter pulled its ore from the linked chest', count(inChest, 'mat.ore.iron') === 0, J(inChest))
  check('C240 and filled the linked output chest with three ingots', count(outChest, 'mat.ingot.iron') === 3 && view?.jobs.length === 0 && view.out.length === 0, `${J(outChest)} view ${J(view)}`)
  await approach(A, smelter, 2.2)
  okResult('unlink both sides', await machine(smelter, { action: 'link', side: 'in', target: 0 }))
  await machine(smelter, { action: 'link', side: 'out', target: 0 })
  t = lap('C240 linked smelt', t)

  // ---- 5. C237 the rifle
  for (const c of RIFLE_COMPS) await ensure(c, 1)
  check('C237 the five components made at the placed bench', RIFLE_COMPS.every((c) => have(c) >= 1 && made[c] >= 1), J(Object.fromEntries(RIFLE_COMPS.map((c) => [c, made[c]]))))
  await A.settle()
  const eng = A.level('engineering')
  check(`Engineering ≥ ${rifleR.level} for the rifle`, eng >= rifleR.level, `engineering ${eng}`)
  await approach(A, smelter, 2.2)
  refused('the smelter refuses a final (wrong_station)', await machine(smelter, { action: 'queue', recipe: rifleR.id, qty: 1 }), 'wrong_station')
  await approach(A, assembler, 2.2)
  for (const c of RIFLE_COMPS) okResult(`${c} into the assembler`, await A.call(OP.CHEST_PUT, { structure: assembler, item: c, qty: 1 }))
  okResult('queue the Pulse Rifle on the assembler', await machine(assembler, { action: 'queue', recipe: rifleR.id, qty: 1 }))
  for (let i = 0; i < 40; i++) { await sleep(500); view = (await machine(assembler, { action: 'peek' }))?.body; if (view && view.jobs.length === 0) break }
  check('C237 the assembler spent the five components', view.in.length === 0 && count(view.out, RIFLE) === 1, J(view))
  const took = okResult('take the rifle from the assembler', await A.call(OP.CHEST_TAKE, { structure: assembler, item: RIFLE, qty: 1 }))
  const rifle = took.inventory.find((s) => s.item === RIFLE)
  check('C237 a Pulse Rifle in A\'s bag, A as maker', !!rifle && rifle.maker === who.name, J(rifle))
  check('C238 its quality is the formula: skill term + 6 × grade 1', rifle.quality === gradedQuality(eng, 1), `quality ${rifle.quality}, formula(${eng}, 1) = ${gradedQuality(eng, 1)}`)
  check('C237 no weapon ever came from anywhere but the assembler', took.inventory.filter((s) => I[s.item]?.kind === 'weapon').length === 1, '')
  note(`raws gathered: ${J(gathered)}; bought: copper 8`)
  note(`made: ${J(made)}`)
  t = lap('C237 components + the rifle', t)

  // ---- 6. C239 restart without the time scale
  await gatherTo('mat.ore.iron', 16)
  A.close()
  await stopServer(srv)
  srv = await startServer(bin, await freePort(), { DATABASE_URL: dbUrl }, 'server 2')
  servers.push(srv)
  const port2 = srv.spawnargs[2].split(':')[1]
  A = await joinGame(`ws://127.0.0.1:${port2}/ws`, who, who.token)
  check('server 2: the machines came back', [smelter, assembler].every(() => true) && A.byDef('structure.smelter').length === 1 && A.byDef('structure.assembler').length === 1, '')
  const sm2 = A.byDef('structure.smelter')[0]
  await approach(A, sm2, 2.2)
  okResult('16 ore into the smelter\'s input buffer', await A.call(OP.CHEST_PUT, { structure: sm2, item: 'mat.ore.iron', qty: 16 }))
  const q = okResult('queue 8 real-time ingots', await machine(sm2, { action: 'queue', recipe: R['mat.ingot.iron'].id, qty: 8 }))
  const tQueue = Date.now(), unitMs = q.unit_ms
  check('C239 a real-time unit (no time scale on server 2)', unitMs >= 2000, `unit ${unitMs} ms`)
  A.close()
  await sleep(Math.min(3 * unitMs, 6000))
  await stopServer(srv)
  const tDown = Date.now()
  await sleep(8000)
  srv = await startServer(bin, await freePort(), { DATABASE_URL: dbUrl }, 'server 3')
  servers.push(srv)
  const tUp = Date.now()
  const port3 = srv.spawnargs[2].split(':')[1]
  const doneAt = tQueue + 8 * unitMs + 2500
  await sleep(Math.max(0, doneAt - Date.now()))
  A = await joinGame(`ws://127.0.0.1:${port3}/ws`, who, who.token)
  const sm3 = A.byDef('structure.smelter')[0]
  await approach(A, sm3, 2.2)
  view = okResult('peek the smelter after the restart', await machine(sm3, { action: 'peek' }))
  check('C239 all eight landed with the owner logged out and the server down ~8 s', view.jobs.length === 0 && count(view.out, 'mat.ingot.iron') === 8,
    `out ${J(view.out)} jobs ${view.jobs.length}; queued ${((tDown - tQueue) / 1000).toFixed(1)} s before the SIGTERM, down ${((tUp - tDown) / 1000).toFixed(1)} s`)
  check('C239 the smithing XP is paid on that first touch', (view.paid?.smithing ?? 0) > 0 || A.xp.some((x) => x.skill === 'smithing'), J(view.paid))
  A.close()
  await stopServer(srv)
  t = lap('C239 restart', t)

  // ---- 7. server 4: the vendor, grades, quality
  const port4 = await freePort()
  const START4 = 'credits=3000,mat.ore.iron=5,mat.ore.iron@3=5,' +
    'comp.receiver=2,comp.barrel=2,comp.grip=2,comp.magazine=2,comp.receiver@5=1,comp.barrel@5=1,comp.grip@5=1,comp.magazine@5=1'
  srv = await startServer(bin, port4, { DATABASE_URL: `sqlite://${join(tmp, 't50-guest.db')}`, SA_MESH: '', SA_GUESTS: '1', SA_START: START4, SA_TIME_SCALE: String(TS) }, 'server 4')
  servers.push(srv)
  const G = await joinGame(`ws://127.0.0.1:${port4}/ws`, 'guest50', '')
  const qm4 = G.byDef('npc.mira')[0]
  await approach(G, qm4, 2.2, 1.6)
  const l4 = okResult('shop_list', await G.call(OP.SHOP_LIST, { npc: qm4 }))
  const stock = (l4.stock ?? l4.items ?? [])
  const basic = (s) => {
    const it = I[s.item]
    return ['weapon.sidearm', 'tool.drill', 'tool.drill.crude', 'tool.cutter', 'ammo.cell', 'consumable.medkit', 'pack.scout'].includes(s.item) ||
      /^armor\.[a-z]+\.scout$/.test(s.item) || ((it?.tier === 'raw' || it?.tier === 'refined') && s.daily > 0)
  }
  const odd = stock.filter((s) => !basic(s)).map((s) => s.item)
  check('C241 the stock is only basics: crude tools, Scout armor, sidearm, cells, medkit, capped grade-1 materials', odd.length === 0 && stock.length > 0, odd.join(' ') || `${stock.length} rows`)
  const gone = ['weapon.pulse', 'weapon.smg', 'weapon.dmr', 'melee.sword', 'armor.suit.bulwark'].filter((id) => stock.some((s) => s.item === id))
  check('C241 no mid- or high-tier gear for sale', gone.length === 0, gone.join(' '))
  const ironRow = stock.find((s) => s.item === 'mat.ore.iron')
  check('shop_list carries daily_left', l4.daily_left?.['mat.ore.iron'] === ironRow?.daily, J(l4.daily_left))
  okResult(`buy ${ironRow.daily} iron ore (the cap)`, await G.call(OP.SHOP_BUY, { npc: qm4, item: 'mat.ore.iron', qty: ironRow.daily }))
  refused('the next one is daily_limit', await G.call(OP.SHOP_BUY, { npc: qm4, item: 'mat.ore.iron', qty: 1 }), 'daily_limit')
  inv = await bag(G)
  const irons = inv.inventory.filter((s) => s.item === 'mat.ore.iron')
  check('C242 grade-1 and grade-3 iron are separate stacks; bought ore merged into grade 1', irons.length === 2 && have('mat.ore.iron', 1) === 5 + ironRow.daily && have('mat.ore.iron', 3) === 5, J(irons))
  const sell = await G.call(OP.SHOP_SELL, { npc: qm4, item: 'mat.ore.iron', qty: 2, grade: 3 })
  okResult('sell two grade-3 ore by grade', sell)
  inv = await bag(G)
  check('C242 a graded sell takes only that grade', have('mat.ore.iron', 3) === 3 && have('mat.ore.iron', 1) === 5 + ironRow.daily, J(inv.inventory.filter((s) => s.item === 'mat.ore.iron')))

  const bench4 = G.byDef('npc.workbench')[0]
  const sideR = R['weapon.sidearm']
  const qual = []
  for (const pick of ['low', 'low', 'high']) {
    await approach(G, bench4, 2.0, 0.9)
    await G.settle()
    const lvl = G.level(sideR.skill)
    const res = await G.call(OP.CRAFT, { npc: bench4, recipe: sideR.id, qty: 1, pick })
    okResult('craft a sidearm', res)
    await sleep(res.body.bench.Remaining * 1000 + 100)
    okResult('collect sidearm', await G.call(OP.CRAFT, { npc: bench4, collect: true }))
    inv = await bag(G)
    const guns = inv.inventory.filter((s) => s.item === 'weapon.sidearm')
    const gun = guns.reduce((a, b) => (b.uid > (a?.uid ?? 0) ? b : a), null) // the newest instance
    qual.push({ pick, lvl, q: gun?.quality })
  }
  const [q1, q1b, q5] = qual
  check('C238 grade-1 components: quality = formula(level, 1)', q1.q === gradedQuality(q1.lvl, 1) && q1b.q === gradedQuality(q1b.lvl, 1), J(qual))
  check('C238 grade-5 components: quality = formula(level, 5), higher', q5.q === gradedQuality(q5.lvl, 5) && q5.q > q1.q, J(qual))
  check('C238 deterministic: the same inputs at the same level give the same quality', q1.lvl !== q1b.lvl || q1.q === q1b.q, J(qual))
  G.close()
  t = lap('server 4: vendor, grades, quality', t)
} catch (e) {
  exitCode = 1
  if (!(e instanceof Fail)) console.log(`FAIL unexpected: ${e.stack ?? e}`)
  for (const p of servers) if (p.exitCode === null || p === servers.at(-1)) console.log(`--- ${p.tag} log tail:\n${p.log.slice(-25).join('\n')}`)
} finally {
  for (const c of socks) try { c.ws.close() } catch {}
  for (const p of procs) await stopServer(p)
  rmSync(tmp, { recursive: true, force: true })
}
console.log('time budget (s):', budget.map(([w, s]) => `${w} ${s}`).join(' | '))
console.log(`${exitCode ? 'FAIL' : 'PASS'} t50: ${passed} checks passed in ${((Date.now() - T0) / 1000).toFixed(0)} s`)
process.exit(exitCode)
