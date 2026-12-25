#!/usr/bin/env node
/**
 * t46 — Phase 28 gunplay, live, with real shots (docs/GDD.md "Weapons" ->
 * "Cone of fire", "Headshots"; PROTOCOL.md `input` aim bit, `hit` flags).
 *
 *   (a) aimed movement: with the aim bit (0x0008) the body walks at
 *       walk_speed x 0.5 = 2.25 m/s, and holding sprint as well changes
 *       nothing (aim wins); sprint alone still reaches 7.5 m/s. Also: the
 *       server does not flag a body sprinting while it aims.
 *   (b) the cone: standing still, spaced shots (past the bloom's grace, so
 *       every shot draws from the resting cone) are measured as the angle
 *       between the `shot fired` direction the SERVER resolved and the
 *       direction this client commanded. Hip shots stay inside
 *       spread_base 1.2 deg, aimed shots inside 1.2 x spread_ads 0.2 = 0.24
 *       deg, and the hip mean is several times the aimed mean (uniform polar
 *       angle: mean = half the cone; 30 shots each).
 *   (c) bloom: a held trigger (shots at cadence) grows the cone past the
 *       resting 1.2 deg — the late shots of a burst land wider than any
 *       resting shot can — and after a 1 s pause the cone is back inside 1.2.
 *   (d) headshots: from outside aggro at the camp, aimed Longshot DMR shots
 *       at two standing camp grunts (humanoid, `headshots`): one at head
 *       height does round(2 x 60) = 120 and carries the headshot flag, one at
 *       mid-body does 60 and does not.
 *
 * (a)-(c) run at the spawn plain and fire 45 deg up into the empty sky, so
 * nothing is hit. (d) walks the solved camp route (campRoute, test/lib/world.mjs,
 * as t21 does) to a stand >22 m (grunt aggro) from the two gate grunts, in front
 * of the gate: a shot stops at a wall. It sees one of them; the other comes to
 * the noise of the first shot.
 *
 * Run: SA_PORT=18095 node test/t46-gunplay.mjs   (needs a live server started
 * with SA_START="credits=3000,ammo.cell=120,weapon.pulse=1,weapon.dmr=1" —
 * Phase 33 took both guns out of the shop; SA_PORT defaults to 18080)
 */
import { ACTION, EVENT, decodeHit, decodeShotFired } from './lib/wire.mjs'
import { sampleRadius } from './lib/field.mjs'
import { campRoute, field, zones } from './lib/world.mjs'
import { MSG_COLLIDERS, clearLine, decodeColliders } from './lib/los.mjs'

const enc = new TextEncoder(), dec = new TextDecoder()
const u8 = (n) => new Uint8Array(n)
const sleep = (ms) => new Promise(r => setTimeout(r, ms))
const norm = (v) => { const l = Math.hypot(...v); return v.map(x => x / l) }
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
const mul = (a, k) => [a[0] * k, a[1] * k, a[2] * k]
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
const dist = (a, b) => Math.hypot(...sub(a, b))
const tangent = (d, up) => norm(sub(d, mul(up, dot(d, up))))
const f32 = (v) => v.map(x => Math.fround(x))
const angleDeg = (a, b) => Math.atan2(Math.hypot(...cross(a, b)), dot(a, b)) * 180 / Math.PI
const mean = (xs) => xs.reduce((s, x) => s + x, 0) / Math.max(1, xs.length)

// --- the numbers under test (server/data/items.json, sim) -------------------
const WALK = 4.5, AIM_MULT = 0.5, SPRINT = 7.5
const PULSE = { base: 1.2, max: 3.5, perShot: 0.2, ads: 0.2 }
const DMR_DAMAGE = 60, HEAD_MULT = 2
// Phase 30: camp grunts wear Raider armor (class 3); the DMR (energy, pen 5)
// penetrates it, so a hit is x (1 - energy resist x 0.25), rounded once more.
const PEN_FACTOR = (resist) => 1 - resist * 0.25
const EPS_DEG = 1e-3 // f32 wire rounding on both directions, with room
const FLAG_SPRINTING = 0x02
const NPC_HEIGHT = 1.8 // default humanoid hitbox; head zone is the top 0.30 m
const CEILING_MS = 240000
const T0 = Date.now()
const stamp = () => `[${((Date.now() - T0) / 1000).toFixed(0).padStart(3)} s]`
const ceiling = setTimeout(() => { console.log(`${stamp()} FAIL hard ceiling: ${CEILING_MS / 1000} s`); process.exit(1) }, CEILING_MS)

function frame(type, body) { const o = u8(2 + body.length); new DataView(o.buffer).setUint16(0, type, true); o.set(body, 2); return o }
function hello(name, token) {
  const n = enc.encode(name), t = enc.encode(token)
  const b = u8(2 + 4 + n.length + 4 + t.length), dv = new DataView(b.buffer)
  dv.setUint16(0, 3, true); dv.setUint32(2, n.length, true); b.set(n, 6)
  dv.setUint32(6 + n.length, t.length, true); b.set(t, 10 + n.length)
  return frame(0x0001, b)
}
function input(mx, my, look, mask, seq) {
  const b = u8(25), dv = new DataView(b.buffer)
  dv.setFloat32(0, mx, true); dv.setFloat32(4, my, true)
  dv.setFloat32(8, look[0], true); dv.setFloat32(12, look[1], true); dv.setFloat32(16, look[2], true)
  dv.setUint16(20, mask, true); dv.setUint16(22, seq, true)
  return frame(0x0003, b)
}
function cmd(seq, op, body) {
  const d = enc.encode(JSON.stringify(body)), b = u8(8 + d.length), dv = new DataView(b.buffer)
  dv.setUint16(0, seq, true); dv.setUint16(2, op, true); dv.setUint32(4, d.length, true); b.set(d, 8)
  return frame(0x000e, b)
}
function fire(seq, dir) {
  const b = u8(14), dv = new DataView(b.buffer)
  dv.setUint16(0, seq, true)
  dv.setFloat32(2, dir[0], true); dv.setFloat32(6, dir[1], true); dv.setFloat32(10, dir[2], true)
  return frame(0x0011, b)
}
const OP = { BUY: 0x0002, EQUIP: 0x0003, RELOAD: 0x0005 }

// --- one session --------------------------------------------------------------
const PORT = Number(process.env.SA_PORT ?? 18080)
const ws = new WebSocket(`ws://127.0.0.1:${PORT}/ws`); ws.binaryType = 'arraybuffer'
let myId = 0, defs = null, newest = null, walls = []
const ents = new Map(), spawns = new Map(), results = [], events = []
ws.addEventListener('open', () => ws.send(hello('gunner28', 'gunplay-' + Date.now())))
ws.addEventListener('message', (ev) => {
  const dv = new DataView(ev.data), t = dv.getUint16(0, true)
  const p = new Uint8Array(ev.data, 2), pv = new DataView(ev.data, 2)
  if (t === 0x0002) myId = pv.getUint32(8, true)
  else if (t === MSG_COLLIDERS) walls = decodeColliders(ev.data, 2)
  else if (t === 0x0010) defs = JSON.parse(dec.decode(p.subarray(4)))
  else if (t === 0x0005) spawns.set(pv.getUint32(0, true), { type: pv.getUint16(4, true), def: dec.decode(p.subarray(10)) })
  else if (t === 0x0006) ents.delete(pv.getUint32(0, true))
  else if (t === 0x0004) {
    newest = { tick: pv.getUint32(0, true), at: Date.now() }
    const n = pv.getUint16(6, true)
    for (let i = 0; i < n; i++) {
      const o = 8 + i * 54
      ents.set(pv.getUint32(o, true), {
        pos: [pv.getFloat32(o + 4, true), pv.getFloat32(o + 8, true), pv.getFloat32(o + 12, true)],
        vel: [pv.getFloat32(o + 32, true), pv.getFloat32(o + 36, true), pv.getFloat32(o + 40, true)],
        health: pv.getUint16(o + 50, true), flags: pv.getUint8(o + 52),
      })
    }
  } else if (t === 0x000f) results.push({ seq: pv.getUint16(0, true), op: pv.getUint16(2, true), status: pv.getUint8(4), body: JSON.parse(dec.decode(p.subarray(9)) || '{}') })
  else if (t === 0x0007) {
    const len = pv.getUint32(6, true)
    events.push({ id: pv.getUint32(0, true), ev: pv.getUint16(4, true), data: Buffer.from(p.slice(10, 10 + len)), at: Date.now() })
  }
})
const wait = async (fn, ms = 5000) => { const t0 = Date.now(); while (Date.now() - t0 < ms) { const v = fn(); if (v) return v; await sleep(25) } return null }
await wait(() => myId && defs && ents.get(myId))
const me = () => ents.get(myId).pos
const myUp = () => norm(me())
let seq = 1
let mask = 0, look = tangent([1, 0, 0], myUp()), walking = false
const send = (mx, my) => ws.send(input(mx, my, look, mask, seq++))
// The server drops a connection silent for 10 s; hold the stance meanwhile.
const heartbeat = setInterval(() => { if (!walking) { try { send(0, 0) } catch {} } }, 500)
async function call(op, body) {
  const s = seq++
  ws.send(cmd(s, op, body))
  return wait(() => results.find(r => r.seq === s))
}
async function walkTo(dst, within, steps = 300) {
  walking = true
  try {
    for (let i = 0; i < steps; i++) {
      const d = sub(dst, me()); if (Math.hypot(...d) <= within) break
      look = tangent(d, myUp()); mask = ACTION.SPRINT; send(0, 1); await sleep(50)
    }
  } finally { mask = 0; send(0, 0); walking = false }
  await sleep(400)
}
const checks = []
const check = (name, ok, detail = '') => { checks.push([name, ok]); console.log(`${stamp()} ${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`) }

// --- wear the pulse -----------------------------------------------------------
// Phase 33: neither gun is sold any more; SA_START seeds both
// (weapon.pulse=1, weapon.dmr=1). The walk to the quartermaster stays so
// (a)-(c) run from the same spot on the plain.
const qm = [...spawns].find(([, v]) => v.type === 3 && v.def === 'npc.quartermaster')?.[0]
if (!qm) throw new Error('no quartermaster in the spawn set')
await walkTo(ents.get(qm).pos, 2.2)
look = tangent(sub(ents.get(qm).pos, me()), myUp()); send(0, 0); await sleep(200)
const eq = await call(OP.EQUIP, { slot: 'primary', item: 'weapon.pulse' })
console.log(`${stamp()} equip pulse ${eq?.status}`)
if (eq?.status !== 0) throw new Error(`equip refused (does SA_START seed weapon.pulse=1,weapon.dmr=1?): ${JSON.stringify(eq)}`)
const pulseDef = defs.items?.find?.(i => i.id === 'weapon.pulse')?.weapon ?? defs.items?.['weapon.pulse']?.weapon
check('defs carry the Phase 28 weapon fields', pulseDef && pulseDef.spread_ads === PULSE.ads && pulseDef.headshot_mult === 2 &&
      pulseDef.recoil_v > 0 && pulseDef.recoil_recover > 0 && pulseDef.spread_base === PULSE.base,
      JSON.stringify(pulseDef && { spread_ads: pulseDef.spread_ads, headshot_mult: pulseDef.headshot_mult, recoil_v: pulseDef.recoil_v }))

// --- (a) aimed movement ---------------------------------------------------------
// Out and back so the body stays on the plain: each leg reports the peak
// tangential speed over its second half (the accel ramp is 0.09 s).
async function leg(dir, legMask, ms) {
  const up0 = myUp()
  look = tangent(dir, up0); mask = legMask
  walking = true
  const speeds = [], sprintFlags = []
  const t0 = Date.now()
  while (Date.now() - t0 < ms) {
    send(0, 1); await sleep(50)
    if (Date.now() - t0 > ms / 2) {
      const e = ents.get(myId), up = myUp()
      speeds.push(Math.hypot(...sub(e.vel, mul(up, dot(e.vel, up)))))
      sprintFlags.push((e.flags & FLAG_SPRINTING) !== 0)
    }
  }
  mask = 0; send(0, 0); walking = false
  await sleep(400)
  return { peak: Math.max(...speeds), mean: mean(speeds), sprinting: sprintFlags.some(Boolean) }
}
const away = tangent(sub(me(), ents.get(qm).pos), myUp())
const back = mul(away, -1)
const aimLeg = await leg(away, ACTION.AIM, 1600)
const aimSprintLeg = await leg(back, ACTION.AIM | ACTION.SPRINT, 1600)
const sprintLeg = await leg(away, ACTION.SPRINT, 1200)
await leg(back, 0, 2000)
console.log(`${stamp()} legs: aim ${aimLeg.peak.toFixed(3)} m/s, aim+sprint ${aimSprintLeg.peak.toFixed(3)} m/s, sprint ${sprintLeg.peak.toFixed(3)} m/s`)
check('(a) aimed walk is 2.25 m/s', Math.abs(aimLeg.peak - WALK * AIM_MULT) < 0.05 && aimLeg.mean > 2.1,
      `peak ${aimLeg.peak.toFixed(3)}, mean ${aimLeg.mean.toFixed(3)}`)
check('(a) sprint is ignored while aiming', Math.abs(aimSprintLeg.peak - WALK * AIM_MULT) < 0.05 && aimSprintLeg.mean > 2.1,
      `peak ${aimSprintLeg.peak.toFixed(3)}, mean ${aimSprintLeg.mean.toFixed(3)}`)
check('(a) aim+sprint is not flagged sprinting', !aimSprintLeg.sprinting)
check('(a) control: sprint alone reaches sprint speed', sprintLeg.peak > SPRINT - 0.3 && sprintLeg.sprinting,
      `peak ${sprintLeg.peak.toFixed(3)}`)

// --- shots into the sky ----------------------------------------------------------
// One shot: fire `dir` and read back the server's resolved direction from
// `shot fired`. Returns the deviation in degrees (null if no event came).
async function shot(dir) {
  const sent = f32(dir)
  const mark = events.length
  // A fresh input first, and the fire names ITS seq: naming the heartbeat's
  // (up to 500 ms old) asks for a rewind past rewind_max, whose history slot
  // is gone, and the server drops the shot.
  send(0, 0)
  ws.send(fire(seq - 1, sent))
  const e = await wait(() => events.slice(mark).find(x => x.ev === EVENT.SHOT_FIRED && x.id === myId), 1500)
  if (!e) return null
  return angleDeg(decodeShotFired(e.data).dir, sent)
}
const sky = () => norm(add(tangent(away, myUp()), myUp())) // 45 deg up, away from the shop
async function stance(m) { mask = m; send(0, 0); await sleep(300) } // stand still, input in effect
// Phase 32: a reload is a channel; shots inside reload_time are dropped.
async function reload() { const r = await call(OP.RELOAD, {}); await sleep((r?.body?.reload_time ?? 0) * 1000 + 100); return r?.body?.magazine }

// (b) the resting cone, hip vs aimed: spaced 300 ms (6 ticks > the 4-tick
// grace + the 0.2 deg of bloom one shot adds, at 6 deg/s).
const N = 30 // a full magazine each
async function spaced(n, m) {
  await stance(m)
  const out = []
  for (let i = 0; i < n; i++) { const d = await shot(sky()); if (d != null) out.push(d); await sleep(300) }
  return out
}
// No reload first: the first shot after an equip fills the magazine itself.
const hip = await spaced(N, 0)
await reload()
const aimed = await spaced(N, ACTION.AIM)
const fmt = (xs) => `n ${xs.length}, mean ${mean(xs).toFixed(3)}, max ${Math.max(...xs).toFixed(3)} deg`
console.log(`${stamp()} hip: ${fmt(hip)}; aimed: ${fmt(aimed)}`)
check('(b) every spaced shot fired', hip.length === N && aimed.length === N, `${hip.length}+${aimed.length}/${2 * N}`)
check('(b) hip shots stay inside spread_base', Math.max(...hip) <= PULSE.base + EPS_DEG, fmt(hip))
check('(b) aimed shots stay inside spread_base x spread_ads', Math.max(...aimed) <= PULSE.base * PULSE.ads + EPS_DEG, fmt(aimed))
check('(b) the hip cone is wider than the aimed cone (mean ratio > 2.5, expected 5)',
      mean(hip) > 2.5 * mean(aimed), `ratio ${(mean(hip) / mean(aimed)).toFixed(2)}`)

// (c) bloom: two held-trigger bursts (160 ms: 3-4 ticks, inside the 4-tick
// grace, so the bloom never decays), then a 1 s pause and spaced shots.
const BURST = 12
const late = [], burstAll = []
await stance(0)
for (let b = 0; b < 2; b++) {
  await reload()
  await sleep(1200) // recover from whatever came before
  for (let i = 0; i < BURST; i++) {
    const sent = f32(sky()), mark = events.length
    send(0, 0)
    ws.send(fire(seq - 1, sent))
    await sleep(160)
    const e = events.slice(mark).find(x => x.ev === EVENT.SHOT_FIRED && x.id === myId)
    if (!e) continue
    const d = angleDeg(decodeShotFired(e.data).dir, sent)
    burstAll.push(d)
    if (i >= 6) late.push(d) // the cone here is 2.4..3.4 deg
  }
}
await sleep(1000)
await reload()
const recovered = []
for (let i = 0; i < 6; i++) { const d = await shot(sky()); if (d != null) recovered.push(d); await sleep(300) }
console.log(`${stamp()} burst late shots: ${fmt(late)}; after the pause: ${fmt(recovered)}`)
check('(c) every burst shot fired at cadence', burstAll.length === 2 * BURST, `${burstAll.length}/${2 * BURST}`)
check('(c) held fire blooms: a late burst shot lands outside the resting cone',
      late.some(d => d > PULSE.base + EPS_DEG), `widest ${Math.max(...late).toFixed(3)} deg vs resting ${PULSE.base}`)
check('(c) held fire blooms: late-burst mean > 1.5 x the resting hip mean',
      mean(late) > 1.5 * mean(hip), `${mean(late).toFixed(3)} vs ${mean(hip).toFixed(3)} deg`)
check('(c) the bloom never passes spread_max', Math.max(...burstAll) <= PULSE.max + EPS_DEG, `max ${Math.max(...burstAll).toFixed(3)}`)
check('(c) after a 1 s pause the cone is back inside spread_base',
      recovered.length === 6 && Math.max(...recovered) <= PULSE.base + EPS_DEG, fmt(recovered))

// --- (d) headshots at the camp ------------------------------------------------------
const campZone = zones.camp
const campUp = norm(campZone.origin_dir)
const campNorth = norm(sub([0, 0, 1], mul(campUp, campUp[2])))
const campEast = cross(campUp, campNorth)
const campOrigin = mul(campUp, sampleRadius(field, campUp))
const campPoint = (x, z) => { const d = norm(add(campOrigin, add(mul(campEast, x), mul(campNorth, z)))); return mul(d, sampleRadius(field, d)) }
// Before the gate (x -16, z -2..2), beside its axis: the line to the grunt at
// (-4,4) passes through it. >22 m (grunt aggro) from every post.
const STAND = campPoint(-28, -2)

const eqDmr = await call(OP.EQUIP, { slot: 'primary', item: 'weapon.dmr' })
const route = { waypoints: campRoute }
const camp = route.waypoints[route.waypoints.length - 1]
walking = true
try {
  const t0 = Date.now()
  for (const wp of route.waypoints) {
    const legT0 = Date.now()
    let lastPos = me().slice(), lastMove = Date.now()
    while (Date.now() - legT0 < 20000 && Date.now() - t0 < 150000) {
      if (dist(camp, me()) <= 34) break
      if (dist(wp, me()) <= 6) break
      look = tangent(sub(wp, me()), myUp())
      if (dist(me(), lastPos) > 0.5) { lastPos = me().slice(); lastMove = Date.now() }
      mask = Date.now() - lastMove > 1000 ? ACTION.SPRINT | ACTION.JUMP : ACTION.SPRINT
      send(0, 1); await sleep(50)
    }
    if (dist(camp, me()) <= 34) break
  }
} finally { mask = 0; send(0, 0); walking = false }
await sleep(400)
await walkTo(campPoint(-44, -17), 2, 300)
await walkTo(STAND, 1.0, 300)
console.log(`${stamp()} at the stand, ${dist(me(), STAND).toFixed(1)} m off; dmr equip ${eqDmr?.status}`)

const gruntAt = (x, z) => {
  const post = campPoint(x, z)
  return [...spawns].filter(([id, v]) => v.type === 3 && v.def === 'npc.grunt' && ents.get(id))
    .map(([id]) => id).sort((a, b) => dist(ents.get(a).pos, post) - dist(ents.get(b).pos, post))
    .find(id => dist(ents.get(id).pos, post) < 3)
}
// Where a conforming client draws a body: interp_delay (100 ms) behind the
// server clock, which runs (now - newest.at) past the newest snapshot.
const displayed = (id) => {
  const e = ents.get(id)
  const dt = (Date.now() - newest.at) / 1000 - 0.1
  return add(e.pos, mul(e.vel, dt))
}
async function shootAt(id, height) {
  const tp = displayed(id)
  const eye = add(me(), mul(myUp(), 1.7))
  const dir = norm(sub(add(tp, mul(norm(tp), height)), eye))
  look = tangent(dir, myUp()); mask = ACTION.AIM; send(0, 0); await sleep(300)
  const sent = f32(norm(sub(add(displayed(id), mul(norm(displayed(id)), height)), add(me(), mul(myUp(), 1.7)))))
  const mark = events.length
  const m = marksMult()
  send(0, 0)
  ws.send(fire(seq - 1, sent))
  const e = await wait(() => events.slice(mark).find(x => x.ev === EVENT.HIT && x.id === id && decodeHit(x.data).shooter === myId), 1500)
  return { hit: e ? decodeHit(e.data) : null, len: e?.data.length, mult: m, range: dist(me(), ents.get(id)?.pos ?? me()) }
}
// Marksmanship scales every shot (1 + 0.004 per level above 1, skills.json),
// and the first kill levels it, so each expectation uses the level this
// client was told about (skill_xp, unicast with entity id 0) when it fired.
const MARKS_PER_LEVEL = defs.skills?.find?.(k => k.id === 'marksmanship')?.efficacy?.per_level ?? 0.004
const marksMult = () => {
  const xp = events.filter(x => x.ev === EVENT.SKILL_XP).map(x => { try { return JSON.parse(x.data.toString('utf8')) } catch { return {} } })
    .filter(o => o.skill === 'marksmanship').at(-1)
  return 1 + MARKS_PER_LEVEL * ((xp?.level ?? 1) - 1)
}
const raiderDef = defs.items?.find?.(i => i.id === 'armor.suit.raider') ?? defs.items?.['armor.suit.raider']
const raiderEnergy = raiderDef?.armor?.resist?.energy ?? 0
const armored = (raw) => Math.max(1, Math.round(Math.round(raw) * PEN_FACTOR(raiderEnergy)))
const headId = gruntAt(-4, 4), bodyId = gruntAt(-4, -4)
const inSight = (id) => { const p = ents.get(id)?.pos; return p && clearLine(add(me(), mul(myUp(), 1.7)), add(p, mul(norm(p), 0.9)), walls) }
let head = null, body = null
if (headId && bodyId) {
  await wait(() => Math.hypot(...ents.get(headId).vel) < 0.2 && Math.hypot(...ents.get(bodyId).vel) < 0.2, 3000)
  head = await shootAt(headId, 1.65) // head zone: the top 0.30 m of 1.8
  await sleep(1600) // XP is flushed by the 1 s skills sweep; the level it buys lands before the next shot
  // It heard that and comes, or stands where it did: then it is seen from the other side of the axis.
  if (!await wait(() => inSight(bodyId), 3000)) await walkTo(campPoint(-28, 3), 1.0, 60)
  body = await shootAt(bodyId, 0.9)
}
console.log(`${stamp()} head shot on grunt ${headId}: ${JSON.stringify(head)}`)
console.log(`${stamp()} body shot on grunt ${bodyId}: ${JSON.stringify(body)}`)
check('(d) two standing gate grunts found', !!headId && !!bodyId, `${headId}, ${bodyId}`)
check('(d) a head-height shot is a headshot for round(2 x body damage)',
      head?.hit?.headshot === true && head.hit.damage === armored(HEAD_MULT * DMR_DAMAGE * head.mult) && head.len === 21 &&
      head.hit.zone === 'head' && head.hit.armored && !head.hit.stopped, // Phase 30: zone bits; the Raider helmet, penetrated
      head?.hit ? `damage ${head.hit.damage} (want ${armored(HEAD_MULT * DMR_DAMAGE * head.mult)}: round(2 x ${DMR_DAMAGE} x ${head.mult}) through Raider energy ${raiderEnergy}), flags ${head.hit.flags}, ${head.len} B, ${head.range.toFixed(1)} m` : 'no hit')
check('(d) a body shot does body damage and no headshot flag',
      body?.hit?.headshot === false && body.hit.damage === armored(DMR_DAMAGE * body.mult) && body.len === 21 &&
      body.hit.zone === 'torso' && body.hit.armored && !body.hit.stopped,
      body?.hit ? `damage ${body.hit.damage} (want ${armored(DMR_DAMAGE * body.mult)}), flags ${body.hit.flags}, ${body.len} B, ${body.range.toFixed(1)} m` : 'no hit')

clearInterval(heartbeat)
clearTimeout(ceiling)
ws.close()
const bad = checks.filter(([, ok]) => !ok).length
console.log(`\n${stamp()} OVERALL: ${bad ? `FAIL (${bad}/${checks.length})` : `PASS (${checks.length} checks)`}`)
process.exit(bad ? 1 : 0)
