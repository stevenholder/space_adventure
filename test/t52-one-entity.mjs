#!/usr/bin/env node
/**
 * t52 — one entity per character (#210; docs/ORBITAL-SESSIONS.md "Reject a
 * second active connection for the character across all modes").
 *
 * Two connections presenting one character token. The rule on main since
 * #190, kept by the owner on 2026-12-23: the FIRST connection keeps the
 * seat and a second hello for a seated character is refused — closed 4001
 * (already playing, #216; 1008 before it) before any frame, no hello_ack,
 * no entity. The rule covers every token, a guest's too (#217). Before #190
 * the server seated both (two entities; the last save wins, so a dropped
 * stack came back: duplication). The cost of the rule, measured here, not
 * hidden: a dead socket holds the seat until the server's 10 s silence
 * rule (server.go silentTimeout) drops it.
 *
 * Self-contained like t47: builds (or takes SA_SERVER_BIN) and runs the
 * server on a throwaway SQLite db, accounts only (no SA_GUESTS) for steps
 * 1–6, then once more with SA_GUESTS=1 for step 7;
 * T52_DATABASE_URL runs it on Postgres instead (an empty database).
 * Every character starts with ammo.cell=60 (SA_START), and X (the
 * character under test) and O (an observer, another account) are the only
 * two, so the ammo in the world is always 120: X's bag + O's bag + live
 * loot. Every client has its own CF-Connecting-IP (the join-rate gate is
 * per IP).
 *
 * Steps (one PASS/FAIL line each, exit 1 at the FIRST fail):
 *  1 build, start, register X and O; O joins and watches.
 *  2 refusal: A (X) drops 5 cells; B (X) hellos → B closed 4001, never
 *    seated; O sees ONE X (A's id); A keeps its snapshots and can act;
 *    A's bag 55; the dropped stack on the ground once; 120 cells.
 *  3 races ×5: A drops 1 cell as a newcomer hellos in the same instant →
 *    the newcomer refused, one X, 120 cells.
 *  4 a dead socket: A goes silent (no ping, no close frame); a join is
 *    refused while the server holds A's seat and is seated once the
 *    silence rule drops A — within 10 s + margin (the seconds printed).
 *  5 clean hand-over: the holder closes normally; a join is seated at
 *    once, one X, bag as left.
 *  6 persistence: the holder drops 2 and leaves; restart on the same
 *    database; X's bag comes back as left. Ground loot is in memory only,
 *    so after the restart the world is the two bags: 120 minus what lay
 *    on the ground.
 *  7 a guest token (#217): restart with SA_GUESTS=1; guest token T joins;
 *    a second hello with T is closed 4001 before any frame, O sees ONE
 *    T; two hellos with NO token are both seated (anonymous, nobody to
 *    collide with); T's holder closes and T is seated again at once.
 *
 * Run (from the repo root):  node test/t52-one-entity.mjs
 *   SA_SERVER_BIN=<path> skips the build; T52_PORT (default 18152) the port.
 * Budget: about 45 s.
 */
import { spawn, execFileSync } from 'node:child_process'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..')
const PORT = Number(process.env.T52_PORT ?? 18152)
if (PORT === 18080) { console.log('FAIL T52_PORT=18080 is the kind cluster\'s'); process.exit(2) }
const CLOSE_SEATED = 4001 // already playing: protocol.CloseAlreadyPlaying, client.go refuseSeated()
const SILENT_S = 10 // server.go silentTimeout
const TYPE_PLAYER = 1, TYPE_LOOT = 6
const AMMO = 'ammo.cell', START_AMMO = 60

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
function cmd (seq, op, body) {
  const d = enc.encode(JSON.stringify(body)), b = u8(8 + d.length), dv = new DataView(b.buffer)
  dv.setUint16(0, seq & 0xffff, true); dv.setUint16(2, op, true); dv.setUint32(4, d.length, true); b.set(d, 8)
  return frame(0x000e, b)
}
const OP_INVENTORY = 0x0004, OP_DROP = 0x001c
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const wait = async (fn, ms = 6000) => { const t0 = Date.now(); while (Date.now() - t0 < ms) { const v = await fn(); if (v) return v; await sleep(20) } return null }
const ammoOf = (inv) => (inv ?? []).filter((s) => s.item === AMMO).reduce((n, s) => n + s.qty, 0)
const J = (x) => JSON.stringify(x)

// ------------------------------------------------------------------ checks
class Fail extends Error {}
let passed = 0
const check = (name, ok, detail = '') => {
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`)
  if (!ok) throw new Fail(name)
  passed++
}

// ------------------------------------------------------------------ server
const tmp = mkdtempSync(join(tmpdir(), 't52-'))
const procs = new Set()
function build () {
  if (process.env.SA_SERVER_BIN) return process.env.SA_SERVER_BIN
  const bin = join(tmp, 'sa-server')
  execFileSync('go', ['build', '-o', bin, './cmd/server'], { cwd: join(ROOT, 'server'), stdio: 'inherit' })
  return bin
}
async function startServer (bin, env, tag) {
  const p = spawn(bin, ['-listen', `127.0.0.1:${PORT}`, '-metrics', ''], {
    env: { ...process.env, SA_GUESTS: '', SA_CARRY_KG: '', SA_TIME_SCALE: '', ...env },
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
    try { const r = await fetch(`http://127.0.0.1:${PORT}/healthz`); if (r.ok) return p } catch {}
    await sleep(150)
  }
  console.log(`--- ${tag} log tail:\n${log.slice(-30).join('\n')}`)
  throw new Fail(`${tag} did not come up on :${PORT}`)
}
async function stopServer (p) {
  if (!p || p.exitCode !== null) { procs.delete(p); return }
  p.kill('SIGTERM') // by the PID we spawned
  const r = await Promise.race([p.exited, sleep(10000).then(() => null)])
  if (!r) { p.kill('SIGKILL'); await p.exited }
  procs.delete(p)
}

// ------------------------------------------------------------------ http
const nonce = Date.now().toString(36).slice(-5)
const SITE = `http://127.0.0.1:${PORT}`, WS = `ws://127.0.0.1:${PORT}/ws`
async function api (path, { body, bearer, ip }) {
  const headers = { 'Content-Type': 'application/json', 'CF-Connecting-IP': ip, 'X-Requested-With': 't52' }
  if (bearer) headers.Authorization = `Bearer ${bearer}`
  const r = await fetch(SITE + path, { method: 'POST', headers, body: J(body) })
  const text = await r.text()
  let json = null; try { json = JSON.parse(text) } catch {}
  return { status: r.status, json, text }
}
async function makeCharacter (tag, ip) {
  const email = `t52-${tag}-${nonce}@example.com`, password = 'one-entity'
  let r = await api('/api/register', { body: { email, password }, ip })
  check(`register account ${tag}`, r.status === 200, r.status === 200 ? '' : `status ${r.status} ${r.text.slice(0, 120)}`)
  r = await api('/api/game-login', { body: { email, password }, ip })
  check(`game-login ${tag}`, r.status === 200 && !!r.json?.session, r.status === 200 ? '' : `status ${r.status}`)
  r = await api('/api/characters', { body: { name: `t52${tag}-${nonce}`, body: 'char.player' }, bearer: r.json.session, ip })
  check(`create character ${tag}`, r.status === 200 && !!r.json?.token, r.status === 200 ? '' : `status ${r.status} ${r.text.slice(0, 120)}`)
  return { name: r.json.name, token: r.json.token }
}

// ------------------------------------------------------------------ ws client
let ipSeq = 10
const clients = new Set()
function client (who, tag) {
  const c = { who, tag, ip: `198.18.52.${ipSeq++}`, ws: null, id: 0, closes: [], frames: [], snaps: 0,
    players: new Map(), loot: new Map(), results: [], seq: 1, silent: false, ackAt: 0, sentAt: 0, closedAt: 0 }
  clients.add(c)
  const ws = new WebSocket(WS, { headers: { 'CF-Connecting-IP': c.ip } })
  ws.binaryType = 'arraybuffer'
  c.ws = ws; c.helloAt = 0
  const put = (b) => { ws.send(b); c.sentAt = Date.now() }
  ws.addEventListener('open', () => { put(hello(who.name, who.token)); c.helloAt = c.sentAt })
  const keep = setInterval(() => { if (ws.readyState === 1 && !c.silent) put(frame(0x0008, u8(4))) }, 1000)
  ws.addEventListener('error', () => {})
  ws.addEventListener('close', (e) => { clearInterval(keep); c.closes.push(e.code || 1006); c.closedAt = Date.now(); c.id = 0 })
  ws.addEventListener('message', (ev) => {
    const dv = new DataView(ev.data), t = dv.getUint16(0, true), pv = new DataView(ev.data, 2), p = new Uint8Array(ev.data, 2)
    if (c.frames.length < 50) c.frames.push(t)
    if (t === 0x0002) { c.id = pv.getUint32(8, true); c.ackAt = Date.now() } else if (t === 0x0004) c.snaps++
    else if (t === 0x0005) {
      const id = pv.getUint32(0, true), ty = pv.getUint16(4, true), data = dec.decode(p.subarray(10, 10 + pv.getUint32(6, true)))
      if (ty === TYPE_PLAYER) c.players.set(id, data.split('\0')[0])
      if (ty === TYPE_LOOT) c.loot.set(id, data)
    } else if (t === 0x0006) { const id = pv.getUint32(0, true); c.players.delete(id); c.loot.delete(id) } else if (t === 0x000f) {
      const raw = dec.decode(p.subarray(9, 9 + pv.getUint32(5, true)))
      let body = {}; try { body = raw ? JSON.parse(raw) : {} } catch { body = { raw } }
      c.results.push({ seq: pv.getUint16(0, true), op: pv.getUint16(2, true), status: pv.getUint8(4), body })
    }
  })
  c.send = (op, body) => { const seq = c.seq++ & 0xffff; if (ws.readyState === 1) put(cmd(seq, op, body)); return seq }
  c.call = async (op, body, ms = 4000) => { const seq = c.send(op, body); return wait(() => c.results.find((r) => r.seq === seq && r.op === op), ms) }
  c.bag = async () => ammoOf((await c.call(OP_INVENTORY, {}))?.body?.inventory)
  // true = seated (hello_ack and its own spawn); 'closed' = closed unseated
  c.joined = async (ms = 8000) => wait(() => (c.id && c.players.has(c.id)) || (c.closes.length && !c.ackAt ? 'closed' : null), ms)
  c.stop = () => { try { ws.close() } catch {} }
  return c
}
const xs = (o, name) => [...o.players].filter(([, n]) => n === name).map(([id]) => id)
// a refused newcomer: closed 4001 and never acked (no 0x0002, no entity)
const refused = (n) => n.closes[0] === CLOSE_SEATED && !n.ackAt && !n.frames.includes(0x0002)
const seen = (n) => `closes ${J(n.closes)} frames ${J(n.frames.slice(0, 6))}`

// ================================================================== run
let exitCode = 0
const T0 = Date.now()
try {
  // ---- 1
  const bin = build()
  const pg = process.env.T52_DATABASE_URL
  const env = { DATABASE_URL: pg || `sqlite://${join(tmp, 't52.db')}`, SA_START: `credits=100,${AMMO}=${START_AMMO}` }
  let server = await startServer(bin, env, 'server 1')
  check('server up, accounts only', true, `${pg ? 'Postgres' : 'SQLite'} on :${PORT}`)
  const X = await makeCharacter('x', '198.18.52.1')
  const Ochar = await makeCharacter('o', '198.18.52.2')
  const O = client(Ochar, 'O')
  check('the observer joins', (await O.joined()) === true, `entity ${O.id}`)
  // The world's cells: X's bag + O's bag + loot on the ground. Loot carries
  // no qty on the wire; the drops here are known by id (qty) or are 1.
  const lootQty = new Map()
  const conserved = async (holder, tag) => {
    await sleep(600)
    const xb = await holder.bag(), ob = await O.bag()
    const ground = [...O.loot].filter(([, d]) => d === AMMO).reduce((n, [id]) => n + (lootQty.get(id) ?? 1), 0)
    check(`${tag}: 120 cells in the world (X bag + O bag + ground)`, xb + ob + ground === 2 * START_AMMO, `X ${xb} + O ${ob} + ground ${ground}`)
    return xb
  }

  // ---- 2 the refusal
  const A = client(X, 'A')
  check('A (X) joins', (await A.joined()) === true, `entity ${A.id}`)
  const dr = await A.call(OP_DROP, { item: AMMO, qty: 5 })
  check('A drops 5 cells', dr?.status === 0 && ammoOf(dr.body.inventory) === START_AMMO - 5 && dr.body.drops?.length === 1, J(dr?.body?.drops))
  lootQty.set(dr.body.drops[0], 5)
  await wait(() => O.loot.has(dr.body.drops[0]), 3000)
  const aId = A.id
  const B = client(X, 'B')
  const bJoined = await B.joined()
  check('B (X, second connection) is closed 4001 before any frame, never seated', bJoined === 'closed' && refused(B) && B.frames.length === 0, seen(B))
  await sleep(1000)
  check('O sees ONE X, still A\'s entity', J(xs(O, X.name)) === J([aId]) && A.id === aId, `X entities ${J(xs(O, X.name))}, A is ${aId}`)
  const aSnaps = A.snaps
  await sleep(1000)
  check('A keeps receiving snapshots', A.closes.length === 0 && A.snaps - aSnaps >= 15, `A +${A.snaps - aSnaps} in 1 s`)
  const aBag = await A.bag()
  check('A can still act; its bag is 55', aBag === START_AMMO - 5, `A ${aBag}`)
  check('the dropped stack is on the ground once', [...O.loot.keys()].filter((id) => id === dr.body.drops[0]).length === 1 && [...O.loot.values()].filter((d) => d === AMMO).length === 1, `ammo loot ${J([...O.loot].filter(([, d]) => d === AMMO).map(([id]) => id))}`)
  await conserved(A, 'refusal')

  // ---- 3 races: a drop in flight while a newcomer hellos in the same instant
  for (let i = 1; i <= 5; i++) {
    const n = client(X, `R${i}`)
    let seq = -1
    n.ws.addEventListener('open', () => { seq = A.send(OP_DROP, { item: AMMO, qty: 1 }) }) // right after n's hello
    const nJoined = await n.joined()
    const r = await wait(() => A.results.find((x) => x.seq === seq && x.op === OP_DROP), 3000)
    for (const id of r?.body?.drops ?? []) lootQty.set(id, 1)
    check(`race ${i}: the newcomer refused 4001, A's drop answered, ONE X (A)`,
      nJoined === 'closed' && refused(n) && r?.status === 0 && A.closes.length === 0 && J(xs(O, X.name)) === J([aId]),
      `${seen(n)}; drop ${r ? 'status ' + r.status : 'unanswered'}; X ${J(xs(O, X.name))}`)
    await conserved(A, `race ${i}`)
  }
  const beforeDead = await A.bag()

  // ---- 4 a dead socket holds the seat until the silence rule drops it
  A.silent = true // no ping, no close frame: a socket the server cannot tell is dead
  const lastHeard = A.sentAt // the server's read deadline runs from A's last frame
  await sleep(300)
  const D0 = client(X, 'D0')
  check('while the silent A holds the seat, a join is refused 4001', (await D0.joined()) === 'closed' && refused(D0), seen(D0))
  let D = null, tries = 1
  while (Date.now() - lastHeard < (SILENT_S + 8) * 1000) {
    const d = client(X, `D${tries++}`)
    if ((await d.joined()) === true) { D = d; break }
    await sleep(400)
  }
  const deadS = D ? (D.ackAt - lastHeard) / 1000 : NaN
  check(`a join is seated once the server drops the silent A (within ${SILENT_S} s + 5 s)`, D !== null && deadS <= SILENT_S + 5,
    `seated ${deadS.toFixed(1)} s after A's last frame, attempt ${tries}; A ${J(A.closes)}`)
  await sleep(500)
  check('O sees ONE X (the new seat), A\'s entity gone', J(xs(O, X.name)) === J([D.id]) && !O.players.has(aId), J(xs(O, X.name)))
  const dBag = await D.bag()
  check('the bag is intact after the dead socket', dBag === beforeDead, `${dBag} vs ${beforeDead}`)
  await conserved(D, 'after the dead socket')

  // ---- 5 a clean hand-over
  D.stop()
  await wait(() => D.closes.length, 3000)
  const H = client(X, 'H')
  const hJoined = await H.joined(3000)
  check('after a normal close a join is seated at once', hJoined === true && H.closes.length === 0, `${H.ackAt - H.helloAt} ms after hello, ${H.helloAt - D.closedAt} ms after the close; ${seen(H)}`)
  await sleep(500)
  check('O sees ONE X (H)', J(xs(O, X.name)) === J([H.id]), J(xs(O, X.name)))
  const hBag = await H.bag()
  check('H\'s bag is as D left it', hBag === dBag, `${hBag} vs ${dBag}`)

  // ---- 6 persistence across a disconnect and a restart
  const h2 = await H.call(OP_DROP, { item: AMMO, qty: 2 })
  check('H drops 2', h2?.status === 0, J(h2?.body?.drops))
  for (const id of h2.body.drops ?? []) lootQty.set(id, 2)
  const left = ammoOf(h2.body.inventory)
  const xb = await conserved(H, 'before the restart')
  const oLeft = await O.bag(), ground = 2 * START_AMMO - xb - oLeft
  H.stop(); O.stop()
  await sleep(800)
  await stopServer(server)
  server = await startServer(bin, env, 'server 2')
  const G = client(X, 'G'), O2 = client(Ochar, 'O2')
  check('X and O join the restarted server', (await G.joined()) === true && (await O2.joined()) === true)
  const gBag = await G.bag(), o2Bag = await O2.bag()
  check('X\'s bag is as it was left (saved once, nothing lost)', gBag === left, `${gBag} vs ${left}`)
  const groundNow = [...O2.loot.values()].filter((d) => d === AMMO).length
  check('after the restart: no ground loot (in memory only); X + O = 120 - what lay on the ground', groundNow === 0 && gBag + o2Bag === 2 * START_AMMO - ground,
    `X ${gBag} + O ${o2Bag} = ${gBag + o2Bag}; ${ground} were on the ground; loot now ${groundNow}`)

  // ---- 7 a guest token is seated once too (#217)
  G.stop(); O2.stop()
  await sleep(800)
  await stopServer(server)
  server = await startServer(bin, { ...env, SA_GUESTS: '1' }, 'server 3 (SA_GUESTS=1)')
  const T = { name: `t52g-${nonce}`, token: `t52-guest-${nonce}` }
  // One after the other: two hellos in the same instant can miss each
  // other's spawn (join collects the others and publishes itself in two
  // separate locks) -- a separate bug, not this test's.
  const O3 = client(Ochar, 'O3')
  const o3Joined = await O3.joined()
  const TA = client(T, 'TA')
  check('guests on: O and the guest token T join', o3Joined === true && (await TA.joined()) === true, `T entity ${TA.id}`)
  const TB = client(T, 'TB')
  check('TB (T, second connection) is closed 4001 before any frame, never seated', (await TB.joined()) === 'closed' && refused(TB) && TB.frames.length === 0, seen(TB))
  await sleep(1000)
  check('O sees ONE T, still TA\'s entity; TA still live', J(xs(O3, T.name)) === J([TA.id]) && TA.closes.length === 0, `T entities ${J(xs(O3, T.name))}, TA is ${TA.id}`)
  const N1 = client({ name: `t52n-${nonce}`, token: '' }, 'N1'), N2 = client({ name: `t52n-${nonce}`, token: '' }, 'N2')
  check('two hellos with no token are both seated (anonymous, never seated by token)', (await N1.joined()) === true && (await N2.joined()) === true && N1.id !== N2.id, `${N1.id} ${N2.id}`)
  TA.stop()
  await wait(() => TA.closes.length, 3000)
  const TC = client(T, 'TC')
  check('after TA closes normally, T is seated again at once', (await TC.joined(3000)) === true, `${TC.ackAt - TC.helloAt} ms after hello; ${seen(TC)}`)
} catch (e) {
  exitCode = 1
  if (!(e instanceof Fail)) console.log(`FAIL harness error: ${e?.stack ?? e}`)
  for (const p of procs) if (p.log?.length) console.log(`--- ${p.tag} log tail:\n${p.log.slice(-25).join('\n')}`)
} finally {
  for (const c of clients) c.stop()
  for (const p of [...procs]) await stopServer(p)
  rmSync(tmp, { recursive: true, force: true })
  console.log(`${exitCode ? 'FAILED' : 'OK'}: ${passed} checks passed in ${((Date.now() - T0) / 1000).toFixed(0)} s`)
  process.exit(exitCode)
}
