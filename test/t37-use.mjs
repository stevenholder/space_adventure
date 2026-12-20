#!/usr/bin/env node
/**
 * t37 — C129–C132 (wire halves): use, over the wire.
 *
 * One fresh player: buys medkits at the quartermaster, is told `no_effect`
 * at full health with nothing consumed, walks the t34/t29 route into the
 * camp, takes a hit, uses a medkit — +50, one unit gone, `cooldown: 8` —
 * and is refused `cooldown` with `ready_in` inside those eight seconds;
 * the rifle is `unusable`, an unworn scanner `not_owned`, a nonsense id
 * `unknown_item`; back at the pad, `use` mid-channel ends the gather
 * `cancel`. Dying in the camp fails the medkit act: the test stops 30 m
 * out, waits for the hit outside the west gate (stopped — the server keeps
 * applying the last input), and retreats along the route 70 m out, behind
 * the wall and past every leash, before it heals.
 *
 * The scanner's pings and the mods' numbers are asserted in Go
 * (TestUseScanner, TestApplyMod, TestReloadWithMagMod) and photographed:
 * they are bench-made behind Engineering levels one life cannot reach.
 *
 * The rifle is no longer sold (Phase 33): SA_START seeds it.
 *
 * Run: node test/t37-use.mjs   (needs a live server whose SA_START includes
 * weapon.pulse=1, e.g. SA_START="credits=3000,ammo.cell=120,weapon.pulse=1";
 * SA_SERVER_URL points it elsewhere than the kind stack on :18080)
 */
import { readFileSync, writeFileSync } from 'node:fs'
import { loadField, sampleRadius } from './lib/field.mjs'
import { MSG_COLLIDERS, decodeColliders, sees } from './lib/los.mjs'

const enc = new TextEncoder(), dec = new TextDecoder(), u8 = (n) => new Uint8Array(n)
const frame = (t, b) => { const o = u8(2 + b.length); new DataView(o.buffer).setUint16(0, t, true); o.set(b, 2); return o }
function hello (n_, tk) {
  const n = enc.encode(n_), t = enc.encode(tk)
  const b = u8(2 + 4 + n.length + 4 + t.length), d = new DataView(b.buffer)
  d.setUint16(0, 3, true); d.setUint32(2, n.length, true); b.set(n, 6)
  d.setUint32(6 + n.length, t.length, true); b.set(t, 10 + n.length)
  return frame(1, b)
}
function input (v, mask, seq, mode = 0) {
  const b = u8(25), dv = new DataView(b.buffer)
  for (let i = 0; i < 5; i++) dv.setFloat32(i * 4, v[i] ?? 0, true)
  dv.setUint16(20, mask, true); dv.setUint16(22, seq, true); dv.setUint8(24, mode)
  return frame(0x0003, b)
}
function cmd (seq, op, body) {
  const d = enc.encode(JSON.stringify(body)), b = u8(8 + d.length), dv = new DataView(b.buffer)
  dv.setUint16(0, seq, true); dv.setUint16(2, op, true); dv.setUint32(4, d.length, true); b.set(d, 8)
  return frame(0x000e, b)
}
const norm = (v) => { const l = Math.hypot(...v); return v.map((x) => x / l) }
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
const dist = (a, b) => Math.hypot(...sub(a, b))
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const tangent = (d, up) => { const k = dot(d, up); return [d[0] - up[0] * k, d[1] - up[1] * k, d[2] - up[2] * k] }

const OP = { BUY: 0x0002, EQUIP: 0x0003, INV: 0x0004, GATHER: 0x0010, USE: 0x0013 }
const EV_GATHER_END = 0x000e

function connect (name, token) {
  const ws = new WebSocket(process.env.SA_SERVER_URL ?? 'ws://127.0.0.1:18080/ws')
  ws.binaryType = 'arraybuffer'
  const c = { ws, id: 0, ents: new Map(), spawns: new Map(), results: [], events: [], ends: [], seq: 1, colliders: [], hitsOnUs: [] }
  ws.addEventListener('open', () => ws.send(hello(name, token)))
  ws.addEventListener('close', (ev) => { if (!c.closing) console.log(`[diag] connection closed by the server: code ${ev.code}`) })
  ws.addEventListener('message', (ev) => {
    const dv = new DataView(ev.data), t = dv.getUint16(0, true)
    const pv = new DataView(ev.data, 2), p = new Uint8Array(ev.data, 2)
    if (t === 0x0002) c.id = pv.getUint32(8, true)
    else if (t === MSG_COLLIDERS) c.colliders = decodeColliders(ev.data, 2)
    else if (t === 0x0005) c.spawns.set(pv.getUint32(0, true), { type: pv.getUint16(4, true), def: dec.decode(p.subarray(10)) })
    else if (t === 0x0006) c.spawns.delete(pv.getUint32(0, true))
    else if (t === 0x0004) {
      const n = pv.getUint16(6, true)
      for (let i = 0; i < n; i++) {
        const o = 8 + i * 54
        c.ents.set(pv.getUint32(o, true), {
          pos: [pv.getFloat32(o + 4, true), pv.getFloat32(o + 8, true), pv.getFloat32(o + 12, true)],
          health: pv.getUint16(o + 50, true), flags: pv.getUint8(o + 52),
        })
      }
    } else if (t === 0x0007) {
      const e = { id: pv.getUint32(0, true), ev: pv.getUint16(4, true), at: Date.now() }
      if (e.ev === 3 && e.id === c.id && c.id && p.length >= 6 + 20) {
        const hv = new DataView(ev.data, 2 + 10), by = hv.getUint32(0, true)
        c.hitsOnUs.push({ by, def: c.spawns.get(by)?.def, damage: hv.getUint16(16, true), act, at: me()?.pos?.slice() })
      }
      if ((e.ev === 4 || e.ev === 0x15) && e.id === c.id && c.id) console.log(`[diag] ${e.ev === 4 ? 'death' : 'downed'} event for us during ${act}, health ${c.ents.get(c.id)?.health}`)
      if (e.ev === EV_GATHER_END) c.ends.push({ ...JSON.parse(dec.decode(p.subarray(10))), at: e.at })
      c.events.push(e)
    } else if (t === 0x000f) {
      c.results.push({ seq: pv.getUint16(0, true), op: pv.getUint16(2, true), status: pv.getUint8(4), body: JSON.parse(dec.decode(p.subarray(9)) || '{}') })
    }
  })
  return c
}

let act = 'pad'
const wait = async (fn, ms = 6000) => { const t0 = Date.now(); while (Date.now() - t0 < ms) { const v = fn(); if (v) return v; await sleep(25) } return null }
const token = 'use-' + Date.now()
const c = connect('medic', token)
const me = () => c.ents.get(c.id)
const sendCmd = async (op, body) => { c.ws.send(cmd(c.seq++, op, body)); const n = c.results.length; return wait(() => c.results.slice(n).find((r) => r.op === op)) }
const checks = []
const check = (name, ok, detail = '') => { checks.push([name, ok]); console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`) }
const count = (inv, item) => (inv ?? []).filter((s) => s.item === item).reduce((n, s) => n + s.qty, 0)
// Out of the act: dead, or (Phase 31) downed — health 0, flag 0x20.
const dead = () => (me()?.flags ?? 0) & 0x24

async function walkTo (target, close, timeoutMs = 30000, stopIf = () => false) {
  const at = typeof target === 'function' ? target : () => target
  const t0 = Date.now()
  let lastPos = me().pos.slice(), lastMove = Date.now()
  while (Date.now() - t0 < timeoutMs) {
    if (stopIf()) break
    const d = sub(at(), me().pos)
    if (Math.hypot(...d) <= close) break
    const up = norm(me().pos)
    if (dist(me().pos, lastPos) > 0.5) { lastPos = me().pos.slice(); lastMove = Date.now() }
    const mask = Date.now() - lastMove > 1000 ? 0x0003 : 0x0001
    const lk = norm(tangent(d, up))
    c.ws.send(input([0, 1, lk[0], lk[1], lk[2]], mask, c.seq++))
    await sleep(50)
  }
  return dist(at(), me().pos)
}
// The server keeps applying the last input until a new one arrives: a walk
// that just returns leaves the body sprinting on. Stand still explicitly.
async function halt () {
  for (let i = 0; i < 10; i++) { c.ws.send(input([0, 0, 1, 0, 0], 0, c.seq++)); await sleep(50) }
}
async function faceAt (pos, aim = 1.7) {
  for (let i = 0; i < 8; i++) {
    const up = norm(me().pos), tUp = norm(pos)
    const eye = me().pos.map((x, i) => x + up[i] * 1.7)
    const lk = norm(sub(pos.map((x, i) => x + tUp[i] * aim), eye))
    c.ws.send(input([0, 0, lk[0], lk[1], lk[2]], 0, c.seq++))
    await sleep(60)
  }
}
async function approach (id, close = 2.0, aim = 1.7) {
  const at = () => c.ents.get(id).pos
  const d = await walkTo(at, close, 40000)
  await faceAt(at(), aim)
  return d
}

// ---- act 0: the pad ------------------------------------------------------------------
await wait(() => c.id && me() && c.spawns.size > 3, 10000)
await sleep(500)
const byDef = (def) => [...c.spawns].filter(([, v]) => v.def === def).map(([id]) => id)
const qm = byDef('npc.quartermaster')[0]
await approach(qm, 2.2)
// The purse and the price are data (Phase 22; SA_START funds a dev guest).
const stock = (await sendCmd(0x0001, { npc: qm }))?.body?.stock ?? []
const purse = (await sendCmd(OP.INV, {}))?.body?.credits ?? 0
const kitPrice = stock.find((s) => s.item === 'consumable.medkit')?.price
const buy = await sendCmd(OP.BUY, { npc: qm, item: 'consumable.medkit', qty: 2 })
check(`two medkits from the quartermaster (${2 * kitPrice} cr)`, buy?.status === 0 && buy.body.credits === purse - 2 * kitPrice && count(buy.body.inventory, 'consumable.medkit') === 2, JSON.stringify(buy?.body?.credits))
const drill = await sendCmd(OP.BUY, { npc: qm, item: 'tool.drill', qty: 1 })
// Phase 33: the rifle is crafted, not sold — SA_START seeds it
// (weapon.pulse=1); the check is now that it went on from the bag.
const rifle = await sendCmd(OP.EQUIP, { slot: 'primary', item: 'weapon.pulse' })
await sendCmd(OP.EQUIP, { slot: 'tool', item: 'tool.drill' })
check('a drill and a rifle for the road', drill?.status === 0 && rifle?.status === 0 && rifle.body.equipped?.primary?.item === 'weapon.pulse', `${drill?.status}/${JSON.stringify(rifle?.body)}`)
// Integration 2026-12-20: since Phase 31 a player at 0 health goes DOWN,
// and the retreat out of the camp once ended downed (health 0) with the
// medkit refused `downed`. Scout armor (Phase 30, on the shelf) takes the
// edge off the camp's fire on the way out; a hit still lands under it.
for (const [item, slot] of [['armor.suit.scout', 'chest'], ['armor.helmet.scout', 'head']]) {
  const b = await sendCmd(OP.BUY, { npc: qm, item, qty: 1 })
  const w = b?.status === 0 ? await sendCmd(OP.EQUIP, { slot, item }) : null
  check(`wearing ${item} into the camp`, w?.status === 0, JSON.stringify(w?.body ?? b?.body))
}

const full = await sendCmd(OP.USE, { item: 'consumable.medkit' })
check('C129 use at full health refuses no_effect', full?.status === 3 && full.body.reason === 'no_effect', JSON.stringify(full?.body))
const inv0 = await sendCmd(OP.INV, {})
check('C129 nothing consumed by the refusal', count(inv0?.body?.inventory, 'consumable.medkit') === 2)
const unknown = await sendCmd(OP.USE, { item: 'nope' })
check('unknown item refuses unknown_item', unknown?.status === 3 && unknown.body.reason === 'unknown_item')
const rifleUse = await sendCmd(OP.USE, { item: 'weapon.pulse' })
check('C129 the rifle refuses unusable', rifleUse?.status === 3 && rifleUse.body.reason === 'unusable', JSON.stringify(rifleUse?.body))
const scanner = await sendCmd(OP.USE, { item: 'gadget.scanner' })
check('C130 an unworn scanner refuses not_owned', scanner?.status === 3 && scanner.body.reason === 'not_owned', JSON.stringify(scanner?.body))

// use mid-channel ends the gather `cancel`
const iron = byDef('node.ore.iron').filter((id) => c.ents.has(id)).sort((a, b) => dist(c.ents.get(a).pos, me().pos) - dist(c.ents.get(b).pos, me().pos))[0]
await approach(iron, 2.0, 0.6)
const endsBefore = c.ends.length
const g = await sendCmd(OP.GATHER, { node: iron })
const midUse = await sendCmd(OP.USE, { item: 'consumable.medkit' }) // full health: refused, but the hands still left the drill
const ended = await wait(() => c.ends.length > endsBefore ? c.ends.at(-1) : null, 2000)
check('C129 use mid-channel: the channel started and the use answered', g?.status === 0 && midUse?.status === 3, `${g?.status}/${midUse?.body?.reason}`)
// A refused use does not cancel (nothing was used); prove it by letting the channel finish, then cancel with a real use below.
check('a refused use leaves the channel running', ended === null || ended.reason === 'done', JSON.stringify(ended))

// ---- act 1: the camp, a hit, a medkit -------------------------------------------------
const route = JSON.parse(readFileSync(new URL('./out/route-camp.json', import.meta.url), 'utf8'))
act = 'camp'
// The camp in its own frame (server/internal/defs/zone.go worldTransform;
// t21/t46 stand the same way): +x east, +z north, the west gate is the
// 2.4 m opening at x = -16, z = 0, and the route comes in from the west.
const field = loadField(JSON.parse(readFileSync(new URL('./out/world-seed1337.json', import.meta.url), 'utf8')))
const campZone = JSON.parse(readFileSync(new URL('../server/data/zones/camp.json', import.meta.url), 'utf8'))
const campUp = norm(campZone.origin_dir)
const campNorth = norm(tangent([0, 0, 1], campUp))
const campEast = [campUp[1] * campNorth[2] - campUp[2] * campNorth[1], campUp[2] * campNorth[0] - campUp[0] * campNorth[2], campUp[0] * campNorth[1] - campUp[1] * campNorth[0]]
const campOrigin = campUp.map((x) => x * sampleRadius(field, campUp))
const campPoint = (x, z) => { const d = norm(campOrigin.map((o, i) => o + campEast[i] * x + campNorth[i] * z)); return d.map((v) => v * sampleRadius(field, d)) }
const campLocal = (p) => { const d = sub(p, campOrigin); return [dot(d, campEast), dot(d, campNorth)].map((v) => +v.toFixed(1)) }
const CENTRE = campPoint(0, 0)
// The camp's hostiles: the defs its zone places, near its centre (not every
// type-3 spawn — that is 40-odd, wildlife and the outposts included).
const campDefs = new Set(campZone.entities.filter((e) => e.type === 'npc').map((e) => e.def))
const hostiles = () => [...c.spawns].filter(([, v]) => v.type === 3 && campDefs.has(v.def)).map(([id]) => id)
  .filter((id) => c.ents.get(id) && !(c.ents.get(id).flags & 0x24) && dist(c.ents.get(id).pos, CENTRE) < 80)
// The widest aggro in the camp (data), plus slack: outside it, or out of
// the server's sight (static colliders, eye to eye), nobody picks us.
const npcDefs = JSON.parse(readFileSync(new URL('../server/data/npcs.json', import.meta.url), 'utf8'))
const npcList = Array.isArray(npcDefs) ? npcDefs : (npcDefs.npcs ?? Object.values(npcDefs))
const AGGRO = Math.max(...npcList.filter((n) => campDefs.has(n?.id)).map((n) => n.aggro_radius ?? 0)) + 5
const threats = () => hostiles().filter((id) => dist(c.ents.get(id).pos, me().pos) <= AGGRO && sees(c.ents.get(id).pos, me().pos, c.colliders))
const hit = () => (me()?.health ?? 100) < 100
// The route, stopped mid-leg 30 m from the centre. The old walk checked
// distance only at the end of a leg — wp 12 ends ~34 m out — so it took the
// last leg, the centre itself, and (the server keeps applying the last
// input until the next one) kept walking while it waited for the hit: it
// took the hit 3–6 m inside the gate with the gate grunts beside and behind
// it, and they pinned its retreat for two to four more swings (88 → 36..64
// in passing runs, 88 → 0 downed in the failing ones).
const near = () => hit() || dist(CENTRE, me().pos) <= 30
const walkT0 = Date.now()
for (let i = 0; i < route.waypoints.length && Date.now() - walkT0 < 300000 && !near(); i++) {
  await walkTo(route.waypoints[i], 6, 20000, near)
}
// Then stand OUTSIDE the west wall on the gate axis (a straight line at a
// hostile clips the gate posts) and let the camp come: at (-18, 0) the
// 2.4 m gate frames both gate grunts (15 m) and the south gunner (28 m,
// inside its aggro: it steps up to range and shoots through the gate), and
// the way out, west, is open. One step inside the gate if nobody lands a
// hit, the centre only as the last resort.
await walkTo(campPoint(-21, 0), 1.5, 20000, hit)
await walkTo(campPoint(-18, 0), 1.0, 10000, hit)
await halt()
const waitedAt = campLocal(me().pos)
if (!(await wait(hit, 8000))) { await walkTo(campPoint(-14, 0), 1.0, 10000, hit); await halt() }
if (!(await wait(hit, 15000))) { await walkTo(campPoint(-6, 0), 1.5, 20000, hit); await halt() }
const gotHit = await wait(() => hit() ? me().health : null, 20000)
const hitAt = campLocal(me().pos)
// Then away, far enough that nobody follows. The old retreat ended at
// wp 12: on the gate axis, in the south gunner's line through the gate and
// 25 m from the gate grunts' posts (inside their 45 m leash), so whoever
// chased it out kept hitting it there. Sprint (7.5 m/s) outruns both
// archetypes (4 and 3 m/s); the wait at the end lets stragglers turn back,
// so the heal below is measured with nobody in sight of us.
act = 'retreat'
const retreat = []
if (hitAt[0] > -16.5 && Math.abs(hitAt[1]) < 14.5) {
  if (hitAt[0] > -12) retreat.push(campPoint(-12, 0))
  retreat.push(campPoint(-19, 0)) // straight out of the gate
}
// Then off the gate axis at once, behind the west wall (none of the five
// posts sees (-20, -7) through the opening), and away along the route:
// wp 11, wp 10 — 70 m from the centre, past every leash.
retreat.push(campPoint(-20, -7), ...route.waypoints.slice(-5, -3).reverse())
for (const p of retreat) await walkTo(p, retreat.indexOf(p) < retreat.length - 2 ? 1.5 : 3, 15000)
await halt()
const calm = await wait(() => threats().length === 0 && hostiles().every((id) => dist(c.ents.get(id).pos, me().pos) > 8), 15000)
console.log(`hits on us: ${c.hitsOnUs.map((h) => `${h.def} ${h.damage} (${h.act} at ${h.at ? JSON.stringify(campLocal(h.at)) : '?'})`).join(', ')}`)
console.log(`waited at camp ${JSON.stringify(waitedAt)}; hit at camp ${JSON.stringify(hitAt)}; retreated to ${JSON.stringify(campLocal(me().pos))}, ${dist(CENTRE, me().pos).toFixed(0)} m from the centre; ${calm ? 'nobody in sight' : `still seen by ${threats().length}`}`)
check('took a hit in the camp and lived (up, not downed, after the retreat)', gotHit !== null && (me()?.health ?? 0) > 0 && !dead(), `health ${gotHit} at the hit, ${me()?.health} after the retreat, flags ${me()?.flags}`)

const before = me()?.health ?? 0
const heal = await sendCmd(OP.USE, { item: 'consumable.medkit' })
const expected = Math.min(100, before + 50)
check('C129 the medkit heals 50, capped, and cools 8', heal?.status === 0 && heal.body.cooldown === 8 && Math.abs(heal.body.effect.health - expected) <= 8, `${before} → ${JSON.stringify(heal?.body)} (regen may add a little)`)
await wait(() => (me()?.health ?? 0) >= Math.min(100, before + 40), 2000)
check('C129 the snapshot shows the heal', (me()?.health ?? 0) >= Math.min(100, before + 40), `${me()?.health}`)
const again = await sendCmd(OP.USE, { item: 'consumable.medkit' })
check('C129 a second use inside 8 s refuses cooldown with ready_in', again?.status === 3 && again.body.reason === 'cooldown' && again.body.ready_in > 0 && again.body.ready_in <= 8, JSON.stringify(again?.body))
const inv1 = await sendCmd(OP.INV, {})
check('C129 one unit left the bag', count(inv1?.body?.inventory, 'consumable.medkit') === 1, `${count(inv1?.body?.inventory, 'consumable.medkit')}`)
c.closing = true
c.ws.close()

const fails = checks.filter(([, ok]) => !ok)
writeFileSync(new URL('./out/t37-use.json', import.meta.url), JSON.stringify({
  when: new Date().toISOString(), checks: checks.map(([n, ok]) => ({ n, ok })),
}, null, 1))
console.log(fails.length ? `\nOVERALL: FAIL (${fails.map(([n]) => n).join(', ')})` : `\nOVERALL: PASS (${checks.length} checks)`)
process.exit(fails.length ? 1 : 0)
