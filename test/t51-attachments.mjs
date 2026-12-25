#!/usr/bin/env node
/**
 * t51 — Phase 32 weapon customization, over the wire (docs/ROADMAP.md
 * "Phase 32", docs/GDD.md "Weapon customization", C243–C245, C248).
 * The fold, the refusals and the tables are unit-tested in
 * server/internal/sim/attach_test.go (and defs/, store/, server/); this
 * proves the live server enforces them with three real clients.
 *
 * Self-contained like t49 (its scaffolding): builds the server, SQLite (or
 * T51_DATABASE_URL=postgres://…), three accounts. SA_START seeds each a
 * rifle, a pistol, one of every attachment, cells of all three types and a
 * raider suit.
 *
 * Steps (one PASS/FAIL line each, exit 1 at the FIRST fail):
 *  1 defs; C248 the vendor sells none of them; one recipe each.
 *  2 refusals: no_slot, wrong_class, not_yours, empty, wrong_ammo, malformed.
 *  3 C243 each attachment's `stats` (the server's fold) changes exactly the
 *    stats it claims; the attachment leaves the bag and comes back whole.
 *  4 C243 magazine 45 / 30 / 27 and reload 2.5 / 2.0 / 1.4 s, measured as
 *    the first shot the server accepts after the reload.
 *  5 C243 the cone: 28 server rays each, hip bare vs laser, ADS bare vs 4x.
 *  6 another client sees the fitted ids on the `equipped` look.
 *  7 C244 drop -> pick up, bank in/out keep the kit.
 *  8 C245 standard / AP / hollow cells: one torso shot each on the class-3
 *    suit (B) and on no armor (C): the hit damage is the GDD formula's; no
 *    AP left = the reload is refused, never another type.
 *  9 C244 death: B's worn kitted rifle stays kitted, its kitted pistol drops
 *    in the bag with the suppressor and C loots it whole.
 * 10 C244 restart: the worn rifle's kit and AP choice, the bag pistol's kit;
 *    a later joiner sees the parts.
 * 11 C243 sound radius: west of the raider camp's gate, a suppressed shot
 *    turns nobody, the same shot bare turns the camp.
 *
 * Run (from the repo root):  node test/t51-attachments.mjs
 *   SA_SERVER_BIN=<path> skips the build; T51_PORT (default 18151) the port.
 * Budget: about five minutes.
 */
import { readFileSync } from 'node:fs'
import { spawn, execFileSync } from 'node:child_process'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { ACTION, EVENT, OP, FLAG, decodeDowned, decodeHit, decodeLook, decodeShotFired, decodeCraftEnd, instancesOf, instanceKey, kitKey } from './lib/wire.mjs'

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..')
const ATTS = ['att.optic.reflex', 'att.optic.scope4', 'att.muzzle.suppressor', 'att.muzzle.comp', 'att.under.grip', 'att.under.laser', 'att.mag.ext', 'att.mag.quick']
const START = 'credits=3000,ammo.cell=300,ammo.cell.ap=40,ammo.cell.hp=40,weapon.pulse=1,weapon.sidearm=1,armor.suit.raider=1,consumable.medkit=2,' + ATTS.map((a) => a + '=1').join(',')
const PORT = Number(process.env.T51_PORT ?? 18151)
const OP_RELOAD = 0x0005
const R = 150 // planet radius (m)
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
const tmp = mkdtempSync(join(tmpdir(), 't51-'))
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
  if (method !== 'GET') headers['X-Requested-With'] = 't51'
  if (bearer) headers.Authorization = `Bearer ${bearer}`
  const r = await fetch(base + path, { method, headers, body: body ? J(body) : undefined })
  const text = await r.text()
  let json = null; try { json = JSON.parse(text) } catch {}
  return { status: r.status, json, text }
}
async function makeCharacter (base, tag, ip) {
  const email = `t51-${tag}-${nonce}@example.com`, password = 'soft-death'
  let r = await api(base, '/api/register', { method: 'POST', body: { email, password }, ip })
  check(`register account ${tag}`, r.status === 200, r.status === 200 ? '' : `status ${r.status} ${r.text.slice(0, 120)}`)
  r = await api(base, '/api/game-login', { method: 'POST', body: { email, password }, ip })
  check(`game-login ${tag}`, r.status === 200 && r.json?.session, r.status === 200 ? '' : `status ${r.status} ${r.text.slice(0, 120)}`)
  const name = `t51${tag}-${nonce}`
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
// ------------------------------------------------------------------ t49's helpers
const UP0 = [0, 1, 0] // the spawn pad's up (spawn sits at the north pole)
const arcOf = (p) => Math.acos(Math.max(-1, Math.min(1, dot(norm(p), UP0)))) * R
// A direction on the camp route (route-camp.json's first leg) at arc metres
// from spawn: open, walkable ground every other harness already walks.
const LEG = [[0, 150, 0], [50.5, 134.6, -46.3]]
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
// ------------------------------------------------------------------ t51's own
const R2D = 180 / Math.PI
const angDeg = (a, b) => Math.acos(Math.max(-1, Math.min(1, dot(norm(a), norm(b))))) * R2D
const uidOf = (inv, item) => instancesOf(inv, item)[0]?.uid
const shotsBy = (c, from) => c.events.slice(from).filter((e) => e.id === EVENT.SHOT_FIRED && e.ent === c.id).map((e) => decodeShotFired(e.data))
const looksOf = (c, id) => c.events.filter((e) => e.id === EVENT.EQUIPPED && e.ent === id).map((e) => decodeLook(e.data))
const modsKey = (st) => J((st?.mods ?? []).map((m) => [m.slot, instanceKey(m)]))
// The stats keys each effect claims (GDD "Weapon customization").
const CLAIMS = {
  spread_ads: ['spread_ads'], ads_time: ['ads_time'], spread_hip: ['spread_hip'], bloom: ['spread_per_shot'],
  recoil_v: ['recoil_v'], recoil_h: ['recoil_h'], sound: ['sound_radius'], reload: ['reload_time'],
  magazine: ['magazine'], falloff: ['falloff_start', 'falloff_end'], zoom: ['zoom'], no_flash: ['no_flash'], laser: ['laser'],
}
// The sky ahead of c: a direction nothing stands in.
const skyDir = (c) => { const up = norm(c.me().pos); return norm(add(scale(up, 0.7), headings(c)[0])) }
// n shots at dir, standing still, one every gap ms (the bloom decays fully
// between them); mask carries the aim bit. Returns the server's rays.
async function volley (c, dir, n, mask = 0, gap = 320) {
  if (n > 3) { const r = await c.call(OP.RELOAD, {}); await sleep((r?.body?.reload_time ?? 0) * 1000 + 150) } // a full magazine
  for (let i = 0; i < 6; i++) { c.send([0, 0, ...dir], mask); await sleep(50) }
  const m = c.events.length
  for (let i = 0; i < n; i++) {
    c.send([0, 0, ...dir], mask)
    c.ws.send(fire(c.iseq - 1, dir))
    await sleep(gap)
  }
  await sleep(200)
  return shotsBy(c, m)
}
// The server draws the polar angle uniformly in [0, cone): every ray is
// inside the cone and the mean is cone/2 (28 shots: [0.3, 0.7] × cone is > 3.5 sd).
const meanOK = (c, coneDeg) => c.mean >= 0.3 * coneDeg && c.mean <= 0.7 * coneDeg
const cone = (rays, dir) => { const a = rays.map((r) => angDeg(r.dir, dir)); return { n: a.length, max: Math.max(...a), mean: a.reduce((x, y) => x + y, 0) / Math.max(1, a.length) } }
// Fire every 50 ms after a reload: the seconds to the first shot the server took.
async function reloadDelay (c) {
  const dir = skyDir(c)
  const r = await c.call(OP.RELOAD, {})
  const t0 = Date.now(), m = c.events.length
  while (Date.now() - t0 < 5000 && shotsBy(c, m).length === 0) {
    c.send([0, 0, ...dir]); c.ws.send(fire(c.iseq - 1, dir)); await sleep(50)
  }
  const first = c.events.slice(m).find((e) => e.id === EVENT.SHOT_FIRED && e.ent === c.id)
  return { r, secs: first ? (Date.now() - t0) / 1000 : null }
}
const mod = (c, body) => c.call(OP.MOD, body)
const penMult = (pen, cls, resist) => pen >= cls ? 1 - resist * 0.25 : (1 - resist) * Math.pow(0.6, cls - pen)
// One aimed torso shot from A at T; the hit event's damage (retries a miss).
async function torsoShot (A, T) {
  for (let i = 0; i < 4; i++) {
    const tgt = A.ents.get(T.id).pos, up = norm(A.me().pos)
    const dir = norm(sub(add(tgt, scale(norm(tgt), 1.15)), add(A.me().pos, scale(up, 1.6))))
    for (let k = 0; k < 5; k++) { A.send([0, 0, ...dir], ACTION.AIM); await sleep(50) }
    const m = T.events.length
    A.ws.send(fire(A.iseq - 1, dir))
    const h = await wait(() => T.events.slice(m).find((e) => e.id === EVENT.HIT && e.ent === T.id), 1200)
    if (h) return decodeHit(h.data)
    await sleep(300)
  }
  return null
}

// ================================================================== run
let exitCode = 0
const T0 = Date.now()
let server = null
try {
  const bin = build()
  check('server builds', true, bin)
  const env = { DATABASE_URL: process.env.T51_DATABASE_URL || `sqlite://${join(tmp, 't51.db')}`, SA_START: START }
  check('store', true, env.DATABASE_URL.split(':')[0])
  server = await startServer(bin, PORT, env, 'server 1')
  const SITE = `http://127.0.0.1:${PORT}`, WS = `ws://127.0.0.1:${PORT}/ws`
  const who = { a: await makeCharacter(SITE, 'a', '198.18.51.1'), b: await makeCharacter(SITE, 'b', '198.18.51.2'), c: await makeCharacter(SITE, 'c', '198.18.51.3') }
  let A = await joinGame(WS, who.a)
  let B = await joinGame(WS, who.b)
  const C = await joinGame(WS, who.c)

  // ---- 1 defs, and C248: nobody sells them
  const items = A.defs.items ?? {}
  check('defs: eight attachments with attach {slot, fits, effects}; rifle slots 4, pistol 3; AP/HP cells',
    ATTS.every((a) => items[a]?.attach?.slot && items[a].attach.fits?.length && Object.keys(items[a].attach.effects ?? {}).length) &&
    items['weapon.pulse']?.slots?.length === 4 && items['weapon.sidearm']?.slots?.length === 3 &&
    items['ammo.cell.ap']?.ammo?.pen === 2 && items['ammo.cell.hp']?.ammo?.damage === 1.25,
    J({ pistol: items['weapon.sidearm']?.slots, ap: items['ammo.cell.ap']?.ammo }))
  const qm = A.byDef('npc.quartermaster')[0]
  await approach(A, qm, 2.2, 1.7)
  const stock = okResult('shop_list at the quartermaster', await A.call(OP.SHOP_LIST, { npc: qm })).stock ?? []
  check('C248 the vendor stocks no attachment and no special ammo', stock.length > 0 && !stock.some((s) => ATTS.includes(s.item) || s.item.startsWith('ammo.cell.')),
    stock.map((s) => s.item).join(' '))
  const recipes = A.defs.recipes ?? []
  check('C248 each comes from exactly one recipe; loot only otherwise', [...ATTS, 'ammo.cell.ap', 'ammo.cell.hp'].every((id) => recipes.filter((r) => r.output?.item === id).length === 1),
    `${recipes.length} recipes`)

  // Everyone wields its rifle.
  const inv0 = {}
  for (const c of [A, B, C]) {
    inv0[c.name] = (await bag(c)).inventory
    okResult(`${c.name} equips its rifle`, await c.call(OP.EQUIP, { slot: 'primary', uid: uidOf(inv0[c.name], 'weapon.pulse') }))
  }
  const inv = inv0[A.name]
  const rifle = uidOf(inv, 'weapon.pulse'), pistol = uidOf(inv, 'weapon.sidearm')
  const att = Object.fromEntries(ATTS.map((a) => [a, uidOf(inv, a)]))

  // ---- 2 refusals
  const refused = async (name, body, reason, c = A, op = OP.MOD) => {
    const r = await c.call(op, body)
    check(`refused ${reason}: ${name}`, r?.status === 3 && r.body?.reason === reason, J(r))
  }
  await refused('a pistol has no underbarrel', { weapon: pistol, slot: 'underbarrel', attach: att['att.under.grip'] }, 'no_slot')
  await refused('a grip is not an optic', { weapon: rifle, slot: 'optic', attach: att['att.under.grip'] }, 'no_slot')
  await refused('the 4x scope does not fit a pistol', { weapon: pistol, slot: 'optic', attach: att['att.optic.scope4'] }, 'wrong_class')
  await refused("B's suppressor is not A's", { weapon: rifle, slot: 'muzzle', attach: uidOf(inv0[B.name], 'att.muzzle.suppressor') }, 'not_yours')
  await refused('strip an empty slot', { weapon: rifle, slot: 'muzzle', strip: true }, 'empty')
  await refused('a type the rifle cannot load', { weapon: rifle, type: 'mat.ore.iron' }, 'wrong_ammo', A, OP.AMMO)
  const mal = await A.call(OP.MOD, { weapon: rifle, slot: 'muzzle' })
  check('malformed: neither attach nor strip', mal?.status === 2, J(mal))

  // ---- 3 C243 the server's numbers: each attachment changes what it claims, nothing else
  let bare = null
  for (const a of ATTS) {
    const fit = okResult(`fit ${a}`, await mod(A, { weapon: rifle, slot: items[a].attach.slot, attach: att[a] }))
    const strip = okResult(`strip ${a}`, await mod(A, { weapon: rifle, slot: items[a].attach.slot, strip: true }))
    bare = strip.stats
    const want = new Set(Object.keys(items[a].attach.effects).flatMap((k) => CLAIMS[k]))
    const keys = new Set([...Object.keys(fit.stats), ...Object.keys(strip.stats)])
    const changed = [...keys].filter((k) => J(fit.stats[k] ?? null) !== J(strip.stats[k] ?? null))
    check(`C243 ${a}: stats change exactly ${[...want].join(', ')}`, changed.length === want.size && changed.every((k) => want.has(k)),
      changed.map((k) => `${k} ${strip.stats[k]} -> ${fit.stats[k]}`).join('; '))
    check(`${a} went into the gun and came back whole`, !fit.inventory.some((s) => s.uid === att[a]) && fit.weapon.mods.some((m) => m.uid === att[a] && m.slot === items[a].attach.slot) &&
      strip.inventory.some((s) => s.uid === att[a] && !s.slot), '')
  }
  const rifleDef = items['weapon.pulse'].weapon

  // ---- 4 magazine and reload over the wire
  okResult('fit the extended magazine', await mod(A, { weapon: rifle, slot: 'magazine', attach: att['att.mag.ext'] }))
  await volley(A, skyDir(A), 2)
  let d = await reloadDelay(A)
  check('C243 ext mag: reload fills to 45 and takes 2.5 s (shots wait for it)', d.r?.body?.magazine === 45 && d.r.body.reload_time === 2.5 && d.secs >= 2.35 && d.secs <= 2.9,
    J({ reply: d.r?.body, first_shot_s: d.secs }))
  okResult('strip it', await mod(A, { weapon: rifle, slot: 'magazine', strip: true }))
  const rl = okResult('reload clamps to the bare 30', await A.call(OP.RELOAD, {}))
  check('C243 bare magazine 30 again (surplus back to the bag)', rl.magazine === 30, J(rl))
  await volley(A, skyDir(A), 1)
  d = await reloadDelay(A)
  check('bare reload takes 2.0 s', d.r?.body?.reload_time === rifleDef.reload_time && d.secs >= 1.85 && d.secs <= 2.4, J({ reply: d.r?.body, first_shot_s: d.secs }))
  okResult('fit the quick magazine', await mod(A, { weapon: rifle, slot: 'magazine', attach: att['att.mag.quick'] }))
  okResult('reload to the quick magazine size', await A.call(OP.RELOAD, {}))
  await volley(A, skyDir(A), 1)
  d = await reloadDelay(A)
  check('C243 quick mag: 27 rounds, reload 1.4 s', d.r?.body?.magazine === 27 && Math.abs(d.r.body.reload_time - 1.4) < 1e-9 && d.secs >= 1.25 && d.secs <= 1.8,
    J({ reply: d.r?.body, first_shot_s: d.secs }))
  okResult('strip the quick magazine', await mod(A, { weapon: rifle, slot: 'magazine', strip: true }))
  await A.call(OP.RELOAD, {}); await sleep(2200)

  // ---- 5 spread: the server's rays against the aim
  const sky = skyDir(A)
  const hipBare = cone(await volley(A, sky, 28), sky)
  okResult('fit the laser', await mod(A, { weapon: rifle, slot: 'underbarrel', attach: att['att.under.laser'] }))
  const hipLaser = cone(await volley(A, sky, 28), sky)
  const hip = rifleDef.spread_base
  check('C243 hip cone bare: every ray inside 1.2°, some past the laser\'s 0.84°', hipBare.n === 28 && hipBare.max <= hip + 0.01 && hipBare.max > hip * 0.7 && meanOK(hipBare, hip),
    `n ${hipBare.n} max ${hipBare.max.toFixed(3)}° mean ${hipBare.mean.toFixed(3)}°`)
  check('C243 laser: hip cone × 0.7 (every ray inside 0.84°, mean ≈ 0.42°)', hipLaser.n === 28 && hipLaser.max <= hip * 0.7 + 0.01 && meanOK(hipLaser, hip * 0.7),
    `n ${hipLaser.n} max ${hipLaser.max.toFixed(3)}° mean ${hipLaser.mean.toFixed(3)}°`)
  okResult('strip the laser', await mod(A, { weapon: rifle, slot: 'underbarrel', strip: true }))
  const adsBare = cone(await volley(A, sky, 28, ACTION.AIM), sky)
  okResult('fit the 4x scope', await mod(A, { weapon: rifle, slot: 'optic', attach: att['att.optic.scope4'] }))
  const adsScope = cone(await volley(A, sky, 28, ACTION.AIM), sky)
  const ads = hip * rifleDef.spread_ads
  check('C243 ADS bare: inside 0.24°, some past the scope\'s 0.144°', adsBare.max <= ads + 0.005 && adsBare.max > ads * 0.6 && meanOK(adsBare, ads),
    `max ${adsBare.max.toFixed(4)}° mean ${adsBare.mean.toFixed(4)}°`)
  check('C243 scope: ADS cone × 0.6', adsScope.max <= ads * 0.6 + 0.005 && meanOK(adsScope, ads * 0.6),
    `max ${adsScope.max.toFixed(4)}° mean ${adsScope.mean.toFixed(4)}°`)
  const hipScope = cone(await volley(A, sky, 28), sky)
  check('C243 scope cost: the hip cone opens past the bare 1.2° (× 1.2)', hipScope.max > hip + 0.01 && hipScope.max <= hip * 1.2 + 0.01, `max ${hipScope.max.toFixed(3)}°`)
  okResult('strip the scope', await mod(A, { weapon: rifle, slot: 'optic', strip: true }))

  // ---- 6 others see it: the equipped look carries the fitted ids
  okResult('fit the reflex sight', await mod(A, { weapon: rifle, slot: 'optic', attach: att['att.optic.reflex'] }))
  okResult('fit the suppressor', await mod(A, { weapon: rifle, slot: 'muzzle', attach: att['att.muzzle.suppressor'] }))
  const seen = await wait(() => looksOf(B, A.id).find((l) => l.mods.length === 2), 3000)
  check('B sees A\'s rifle with reflex + suppressor (equipped tail)', seen?.item === 'weapon.pulse' && J(seen.mods) === J(['att.optic.reflex', 'att.muzzle.suppressor']), J(looksOf(B, A.id).slice(-3)))

  // ---- 7 C244 drop -> pick up, bank (before any PvP: the guards shoot an aggressor in the safe zone)
  okResult('A kits its pistol: compensator + quick magazine', await mod(A, { weapon: pistol, slot: 'muzzle', attach: att['att.muzzle.comp'] }))
  const ap = okResult('A fits the quick magazine on it', await mod(A, { weapon: pistol, slot: 'magazine', attach: att['att.mag.quick'] }))
  const pistolKit = kitKey(ap.weapon)
  const dr = okResult('A drops the kitted pistol', await A.call(OP.DROP, { uid: pistol }))
  const lootPos = (await wait(() => A.ents.get(dr.drops?.[0])))?.pos
  await sleep(1100)
  await walkTo(A, lootPos, 0.4, 8000)
  okResult("pick up the kitted pistol", await A.call(OP.LOOT, { target: dr.drops[0] }))
  const picked = await wait(async () => (await bag(A)).inventory.find((s) => s.uid === pistol), 6000)
  check('C244 drop -> pick up: the same pistol, comp + quick mag fitted', kitKey(picked) === pistolKit, J(picked?.mods?.map((m) => m.item)))
  const bank = A.byDef('npc.bank')[0]
  await approach(A, bank, 2.0, 1.0)
  const put = okResult('A banks the kitted pistol', await A.call(OP.CHEST_PUT, { structure: bank, uid: pistol }))
  check('C244 the bank holds it kitted', kitKey(put.chest.find((s) => s.uid === pistol)) === pistolKit, '')
  const back = okResult('A takes it back', await A.call(OP.CHEST_TAKE, { structure: bank, uid: pistol }))
  check('C244 out of the bank: still kitted', kitKey(back.inventory.find((s) => s.uid === pistol)) === pistolKit, '')

  // ---- 8 C245 ammo types against an armored (B, raider suit) and an unarmored (C) target
  const suitDef = items['armor.suit.raider'].armor
  okResult('B wears the raider suit', await B.call(OP.EQUIP, { slot: 'chest', uid: uidOf(inv0[B.name], 'armor.suit.raider') }))
  // B on the camp leg, C 4 m to its side (A's line to C passes clear of B).
  const side = norm(cross(norm(dirAt(56)), sub(dirAt(60), dirAt(52))))
  const cSpot = scale(norm(add(scale(dirAt(56), R), scale(side, 4))), R)
  await Promise.all([walkDir(B, dirAt(56), 1.0), walkTo(C, () => scale(norm(cSpot), Math.hypot(...C.me().pos)), 1.0, 40000), walkDir(A, dirAt(51), 1.0)])
  check('A, B and C stand in contested space', [A, B, C].every((c) => arcOf(c.me().pos) > SAFE_R + 2), [A, B, C].map((c) => arcOf(c.me().pos).toFixed(1)).join(' '))
  okResult('A strips the suppressor (no falloff change at 5–9 m anyway)', await mod(A, { weapon: rifle, slot: 'muzzle', strip: true }))
  const rows = []
  for (const type of ['ammo.cell', 'ammo.cell.ap', 'ammo.cell.hp']) {
    const r = okResult(`A loads ${type}`, await A.call(OP.AMMO, { weapon: rifle, type }))
    const rr = await A.call(OP.RELOAD, {})
    check(`reload ${type}`, rr?.status === 0 && rr.body.ammo === type, J(rr?.body))
    await sleep(rr.body.reload_time * 1000 + 150)
    for (const [T, armored] of [[B, true], [C, false]]) {
      const h = await torsoShot(A, T)
      const want = Math.max(1, Math.round(r.stats.damage * (armored ? penMult(r.stats.pen, suitDef.class, suitDef.resist.energy) : 1)))
      rows.push({ type, target: armored ? 'class 3' : 'none', dmg: h?.damage, want, zone: h?.zone, stopped: h?.stopped })
      check(`C245 ${type} (damage ${r.stats.damage}, pen ${r.stats.pen}) on ${armored ? 'the class-3 suit' : 'no armor'}: ${want}`,
        h?.zone === 'torso' && h.damage === want && h.armored === armored && h.stopped === (armored && r.stats.pen < suitDef.class), J(h))
    }
  }
  console.log(`      C245 table: ${rows.map((x) => `${x.type}/${x.target}=${x.dmg}${x.stopped ? ' stopped' : ''}`).join('  ')}`)
  okResult('back to standard cells', await A.call(OP.AMMO, { weapon: rifle, type: 'ammo.cell' }))
  // No AP left = refuse, never another type.
  okResult('C sets AP cells, which it has', await C.call(OP.AMMO, { weapon: uidOf(inv0[C.name], 'weapon.pulse'), type: 'ammo.cell.ap' }))
  const cAp = (await bag(C)).inventory.find((s) => s.item === 'ammo.cell.ap')
  okResult('C drops all its AP cells', await C.call(OP.DROP, { item: 'ammo.cell.ap', qty: cAp.qty }))
  const dry = await C.call(OP.RELOAD, {})
  check('no AP left: the reload is refused no_ammo (standard cells untouched)', dry?.status === 3 && dry.body?.reason === 'no_ammo', J(dry))

  // ---- 9 C244 death: worn kitted rifle stays, the kitted pistol in the bag drops whole
  const invB = (await bag(B)).inventory
  const bRifle = uidOf(invB, 'weapon.pulse'), bPistol = uidOf(invB, 'weapon.sidearm')
  okResult('B fits a reflex on its rifle', await mod(B, { weapon: bRifle, slot: 'optic', attach: uidOf(invB, 'att.optic.reflex') }))
  okResult('B fits a grip on its rifle', await mod(B, { weapon: bRifle, slot: 'underbarrel', attach: uidOf(invB, 'att.under.grip') }))
  const bp = okResult('B fits a suppressor on its pistol (in the bag)', await mod(B, { weapon: bPistol, slot: 'muzzle', attach: uidOf(invB, 'att.muzzle.suppressor') }))
  const bInv = (await bag(B))
  const bRifleKit = modsKey(bInv.equipped.primary), bPistolKit = kitKey(bp.weapon)
  await lineUp(A, B, 56, 5)
  await shootAt(A, B, () => isDowned(B, B.id) || isDead(B, B.id), 30)
  check('A downs B', isDowned(B, B.id), J({ flags: flagsOf(B, B.id) }))
  await refused('downed: B cannot strip', { weapon: bRifle, slot: 'optic', strip: true }, 'downed', B)
  okResult('B gives up (contested space: the bag drops)', await B.call(OP.GIVE_UP, {}))
  const bagId = await wait(() => bagIds(C)[0], 5000)
  check('a bag.body dropped', !!bagId, '')
  await wait(() => C.ents.get(bagId), 3000)
  await approach(C, bagId, 1.5, 0.3)
  const look = okResult('C opens the bag', await C.call(OP.CHEST_TAKE, { structure: bagId }))
  const inBag = (look.chest ?? []).find((s) => s.uid === bPistol)
  check('C244 death: the kitted pistol is in the bag with its suppressor', inBag && kitKey(inBag) === bPistolKit, J(inBag))
  const took = okResult('C loots the pistol', await C.call(OP.CHEST_TAKE, { structure: bagId, uid: bPistol }))
  check('C244 looted whole: same uid, same suppressor instance', kitKey(took.inventory.find((s) => s.uid === bPistol)) === bPistolKit, '')
  await wait(() => !isDead(B, B.id) && !isDowned(B, B.id) && B.me().health >= 100, 15000)
  const bAfter = await bag(B)
  check('C244 death: B respawns with the worn rifle, reflex + grip still fitted', bAfter.equipped?.primary?.uid === bRifle && modsKey(bAfter.equipped.primary) === bRifleKit,
    J(bAfter.equipped?.primary?.mods?.map((m) => m.item)))

  // ---- 10 C244 restart
  okResult('A loads AP cells in the rifle', await A.call(OP.AMMO, { weapon: rifle, type: 'ammo.cell.ap' }))
  okResult('A refits the suppressor', await mod(A, { weapon: rifle, slot: 'muzzle', attach: att['att.muzzle.suppressor'] }))
  const before = await bag(A)
  const rifleKit = kitKey(before.equipped.primary)
  for (const c of [A, B, C]) c.close()
  await stopServer(server)
  server = await startServer(bin, PORT, env, 'server 2')
  A = await joinGame(WS, who.a)
  B = await joinGame(WS, who.b)
  const after = await bag(A)
  check('C244 restart: the worn rifle keeps reflex + suppressor and its AP choice', kitKey(after.equipped?.primary) === rifleKit && after.equipped.primary.ammo === 'ammo.cell.ap',
    J({ mods: after.equipped?.primary?.mods?.map((m) => m.item), ammo: after.equipped?.primary?.ammo }))
  check('C244 restart: the bag pistol keeps comp + quick mag', kitKey(after.inventory.find((s) => s.uid === pistol)) === pistolKit, '')
  const seen2 = await wait(() => looksOf(B, A.id).find((l) => l.mods.length > 0), 4000)
  check('after the restart B (joining later) sees A\'s fitted parts', J(seen2?.mods) === J(['att.optic.reflex', 'att.muzzle.suppressor']), J(looksOf(B, A.id)))
  B.close()

  // ---- 11 C243 sound radius: a suppressed shot is not heard where a bare one is
  okResult('A back to standard cells', await A.call(OP.AMMO, { weapon: rifle, type: 'ammo.cell' }))
  const route = JSON.parse(readFileSync(join(ROOT, 'test/out/route-camp.json'), 'utf8')).waypoints
  // The camp's own NPCs (other zones field grunts too): within 40 m of its origin.
  const campAt = scale(norm(JSON.parse(readFileSync(join(ROOT, 'server/data/zones/camp.json'), 'utf8')).origin_dir), R)
  const inCamp = (id) => A.ents.get(id) && dist(A.ents.get(id).pos, campAt) < 40
  for (const wp of route) { if (dist(wp, campAt) < 70) break; await walkTo(A, wp, 2.0, 30000) }
  await sleep(500)
  const grunts = () => A.byDef('npc.grunt').filter(inCamp), gunners = () => A.byDef('npc.gunner').filter(inCamp)
  check('the camp: three grunts, two gunners', grunts().length === 3 && gunners().length === 2, `${A.byDef('npc.grunt').length} grunts, ${A.byDef('npc.gunner').length} gunners in the world`)
  const gPos = (id) => A.ents.get(id).pos
  // The camp frame from its spawns: grunts at local (-4, ±4) and (2, -9), gunners at (10, ±6).
  const gs = grunts().map(gPos)
  const pair = (() => { let best = null; for (let i = 0; i < 3; i++) for (let j = i + 1; j < 3; j++) { const dd = dist(gs[i], gs[j]); if (Math.abs(dd - 8) < 0.5) best = [gs[i], gs[j]] } return best })()
  check('found the two west grunts 8 m apart', !!pair, gs.map((p) => p.map((x) => x.toFixed(1)).join(',')).join(' | '))
  const mid = scale(add(pair[0], pair[1]), 0.5), gmid = scale(add(gPos(gunners()[0]), gPos(gunners()[1])), 0.5)
  const up = norm(mid)
  const east = norm(tangent(sub(gmid, mid), up)), north = cross(east, up)
  const camp = (x, z) => { const p = add(mid, add(scale(east, x + 4), scale(north, z))); return scale(norm(p), Math.hypot(...mid)) }
  // The spot: 26 m west of the line through the gate, so the north-west
  // grunt sees it through the gate gap: 22 < d < 45 and > 11.25 to all.
  const nw = dot(sub(pair[0], mid), north) > 0 ? pair[0] : pair[1]
  const spot = camp(-30, -4.67)
  // Round the camp outside every aggro radius (north or south side, 40 m
  // out) to its west, then in to the spot.
  const localOf = (p) => [dot(sub(p, mid), east) - 4, dot(sub(p, mid), north)]
  const [ax, az] = localOf(A.me().pos)
  const legs = ax > -25 ? [camp(12, az >= 0 ? 40 : -40), camp(-42, az >= 0 ? 40 : -40)] : []
  for (const p of [...legs, camp(-42, -4.67), spot]) await walkTo(A, p, p === spot ? 0.8 : 2.0, 40000)
  check('A walked round to the spot', dist(A.me().pos, spot) < 1.5, `from local (${ax.toFixed(0)}, ${az.toFixed(0)}), ${dist(A.me().pos, spot).toFixed(1)} m off`)
  const dAll = [...grunts(), ...gunners()].map((id) => dist(gPos(id), A.me().pos))
  check('A stands west of the gate: nearest grunt 22–45 m, every NPC beyond 11.25 m (suppressed reach) and outside its own aggro radius',
    dist(gPos(grunts().find((id) => dist(gPos(id), nw) < 0.5)), A.me().pos) > 23 && Math.min(...dAll) > 12,
    `to NPCs ${dAll.map((x) => x.toFixed(1)).join(' ')} m`)
  const posts = new Map([...grunts(), ...gunners()].map((id) => [id, gPos(id).slice()]))
  await sleep(2500)
  const drift = () => Math.max(...[...posts].map(([id, p]) => dist(gPos(id), p)))
  check('unprovoked, the camp stands still', drift() < 0.3, `max drift ${drift().toFixed(2)} m`)
  const away = norm(add(scale(norm(A.me().pos), 0.6), scale(east, -1)))
  const sup = await volley(A, away, 3)
  await sleep(4000)
  check('C243 suppressed (sound 11.25 m): three shots, nobody comes', sup.length === 3 && drift() < 0.3, `shots ${sup.length}, max drift ${drift().toFixed(2)} m`)
  okResult('strip the suppressor', await mod(A, { weapon: rifle, slot: 'muzzle', strip: true }))
  const loud = await volley(A, away, 1)
  const moved = await wait(() => drift() > 3 ? true : null, 5000)
  check('C243 unsuppressed (sound 45 m): the same shot turns the camp — an NPC closes > 3 m', loud.length === 1 && !!moved,
    [...posts].map(([id, p]) => `${A.spawns.get(id)?.data} ${dist(gPos(id), p).toFixed(1)}m`).join(', '))
  A.close()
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
