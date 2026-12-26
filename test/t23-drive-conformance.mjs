#!/usr/bin/env node
/**
 * C30 — drive conformance: one input script through the Go and C# rover
 * sims, per-tick pos/quat/vel deviation ≤ 1e-6 over ≥ 1000 ticks, plus
 * conformance to the GDD drive table within 5%.
 *
 * Same shape as t20 (C40): both dumps regenerated every run, both sims on
 * the quantised wire field, trajectories diffed tick-aligned. Quat is in
 * the diff because a drive model that agrees on position but disagrees on
 * heading diverges one tick later.
 *
 * The script is generated here, deterministically: accelerate, arc at full
 * lock, coast, reverse, then S-curves — every branch of stepRover gets
 * driven (throttle sign, steer sign, grounded and airborne ticks).
 *
 * Second scenario, "a rover never wedges" (2026-10-07): park on a scarp
 * past drive_slope_max (40°) facing uphill, hold throttle (refused — no
 * acceleration), reverse (downhill — allowed, it drives off), then drive on
 * the flatter ground below (normal). Diffed at STEEP_LIMIT (1e-10).
 *
 * Third, floors (#542): a course of boxes and treads on the same ground, driven
 * by every kind of vehicle: a ramp up to a deck with railings and a ramp down,
 * the way under that deck, a kerb, and off an edge. And a heap of boxes thrown
 * down at random (seeded), driven into at random. Both within LIMIT.
 *
 * Run: node test/t23-drive-conformance.mjs   (needs go + dotnet, no Editor)
 */
import { execFileSync } from 'node:child_process'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { TERRAIN as WORLD, WORLD_DIR } from './lib/world.mjs'
import { loadField, norm3, sampleRadius, slopeDeg, surfaceNormal } from './lib/field.mjs'

const root = path.dirname(path.dirname(fileURLToPath(import.meta.url)))
const SCRIPT = 'test/out/t23-drive-script.jsonl'
const TICKS = 1200
const LIMIT = 1e-6
const VMAX = 16 // GDD vmax_drive

// ---- deterministic script ---------------------------------------------------
const lines = []
for (let i = 0; i < TICKS; i++) {
  let throttle = 0
  let steer = 0
  if (i < 200) throttle = 1
  else if (i < 400) { throttle = 1; steer = 1 }
  else if (i < 500) { /* coast */ }
  else if (i < 650) throttle = -1
  else { throttle = 1; steer = Math.sin(i / 25) }
  lines.push(JSON.stringify({ input: { throttle, steer } }))
}
mkdirSync(path.join(root, 'test/out'), { recursive: true })
writeFileSync(path.join(root, SCRIPT), lines.join('\n') + '\n')

// ---- both sims --------------------------------------------------------------
console.log('building the Go dump binary...')
execFileSync('go', ['build', '-o', '../test/out/server-dump', './cmd/server'],
  { cwd: path.join(root, 'server') })

console.log('replaying the script through the Go rover sim...')
const goOut = execFileSync(path.join(root, 'test/out/server-dump'),
  ['drive', '-inputs', SCRIPT, '-world', WORLD_DIR],
  { cwd: root, maxBuffer: 256 << 20 })

console.log('replaying the same script through the C# rover sim...')
const csOut = execFileSync('dotnet',
  ['run', '--project', 'client/simdump', '--nologo', '--',
    '--drive', SCRIPT, '--world', WORLD],
  { cwd: root, maxBuffer: 256 << 20, stdio: ['ignore', 'pipe', 'inherit'] })

const parse = (buf) => buf.toString().split('\n').filter((l) => l.trim()).map((l) => JSON.parse(l))
const go = parse(goOut)
const cs = parse(csOut)

const dist3 = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2])
const dist4 = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2], a[3] - b[3])

const checks = []
const check = (name, ok, detail = '') => {
  checks.push([name, ok])
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`)
}

check('both sims ran the full script', go.length === TICKS && cs.length === TICKS,
  `go ${go.length}, cs ${cs.length}, want ${TICKS}`)

let maxPos = 0, maxVel = 0, maxQuat = 0, groundedMismatch = 0
const n = Math.min(go.length, cs.length)
for (let i = 0; i < n; i++) {
  maxPos = Math.max(maxPos, dist3(go[i].pos, cs[i].pos))
  maxVel = Math.max(maxVel, dist3(go[i].vel, cs[i].vel))
  maxQuat = Math.max(maxQuat, dist4(go[i].quat, cs[i].quat))
  if (go[i].grounded !== cs[i].grounded) groundedMismatch++
}
check(`position agreement within ${LIMIT}`, maxPos <= LIMIT, `max ${maxPos.toExponential(3)} m`)
check(`velocity agreement within ${LIMIT}`, maxVel <= LIMIT, `max ${maxVel.toExponential(3)} m/s`)
check(`quat agreement within ${LIMIT}`, maxQuat <= LIMIT, `max ${maxQuat.toExponential(3)}`)
check('grounded agrees on every tick', groundedMismatch === 0, `${groundedMismatch} mismatches`)

// ---- GDD drive-table conformance (on the Go dump; the diff above makes the
// two sims interchangeable for this) -----------------------------------------
const tangSpeed = (row) => {
  const p = row.pos, v = row.vel
  const pl = Math.hypot(...p)
  const up = p.map((c) => c / pl)
  const r = v[0] * up[0] + v[1] * up[1] + v[2] * up[2]
  return Math.hypot(v[0] - r * up[0], v[1] - r * up[1], v[2] - r * up[2])
}
let peak = 0
for (const row of go) peak = Math.max(peak, tangSpeed(row))
check('top speed conforms to vmax_drive within 5%',
  peak <= VMAX * 1.05 && peak >= VMAX * 0.95, `peak ${peak.toFixed(3)} m/s of ${VMAX}`)

// accel_drive: ~2 s to vmax on the straight. Terrain steals some, so the bar
// is "past 90% of vmax within 3 s".
const at3s = tangSpeed(go[59])
check('accelerates to vmax on the GDD curve', tangSpeed(go[Math.min(59, n - 1)]) > 0 && peakWithin(go, 60, VMAX),
  `3 s speed ${at3s.toFixed(2)} m/s`)

function peakWithin (rows, ticks, vmax) {
  let m = 0
  for (let i = 0; i < Math.min(ticks, rows.length); i++) m = Math.max(m, tangSpeed(rows[i]))
  return m >= vmax * 0.9
}

// ---- scenario 2: a rover never wedges ---------------------------------------
// A deterministic steep site: scan a lat/long grid of the captured wire field
// for the first direction measuring 44–50° (GDD normal_eps, 2°) — past
// drive_slope_max with margin, under max_slope so it is a scarp not a wall.
const STEEP_SCRIPT = 'test/out/t23-drive-steep.jsonl'
const STEEP_LIMIT = 1e-10
const field = loadField(JSON.parse(readFileSync(path.join(root, WORLD), 'utf8')))
const NEPS = (2 * Math.PI) / 180
let site = null
for (let la = -80; la <= 80 && !site; la += 0.5) {
  for (let lo = -180; lo < 180 && !site; lo += 0.5) {
    const a = la * Math.PI / 180, b = lo * Math.PI / 180
    const d = [Math.cos(a) * Math.cos(b), Math.sin(a), Math.cos(a) * Math.sin(b)]
    const sd = slopeDeg(field, d, NEPS)
    if (sd >= 44 && sd <= 50) site = { d, slope: sd }
  }
}
check('found a > drive_slope_max site to park on', site !== null,
  site ? `slope ${site.slope.toFixed(2)}° at dir [${site.d.map((c) => c.toFixed(4))}]` : 'none in the scan')
if (site) {
  // uphill = −downhill, downhill = normalize(g − n·dot(g, n)), g = −up
  const up = site.d, n = surfaceNormal(field, up, NEPS)
  const gn = -(up[0] * n[0] + up[1] * n[1] + up[2] * n[2])
  const uphill = norm3([up[0] + n[0] * gn, up[1] + n[1] * gn, up[2] + n[2] * gn])
  const PH = { up: 40, down: 400, coast: 40, flat: 200 }
  const sl = [JSON.stringify({ start: { dir: up, facing: uphill } })]
  for (let i = 0; i < PH.up; i++) sl.push(JSON.stringify({ input: { throttle: 1, steer: 0 } }))
  for (let i = 0; i < PH.down; i++) sl.push(JSON.stringify({ input: { throttle: -1, steer: 0 } }))
  for (let i = 0; i < PH.coast; i++) sl.push(JSON.stringify({ input: { throttle: 0, steer: 0 } }))
  for (let i = 0; i < PH.flat; i++) sl.push(JSON.stringify({ input: { throttle: 1, steer: 1 } }))
  writeFileSync(path.join(root, STEEP_SCRIPT), sl.join('\n') + '\n')
  const total = PH.up + PH.down + PH.coast + PH.flat
  const sgo = parse(execFileSync(path.join(root, 'test/out/server-dump'),
    ['drive', '-inputs', STEEP_SCRIPT, '-world', WORLD_DIR], { cwd: root, maxBuffer: 256 << 20 }))
  const scs = parse(execFileSync('dotnet',
    ['run', '--project', 'client/simdump', '--nologo', '--', '--drive', STEEP_SCRIPT, '--world', WORLD],
    { cwd: root, maxBuffer: 256 << 20, stdio: ['ignore', 'pipe', 'inherit'] }))
  check('steep: both sims ran the full script', sgo.length === total && scs.length === total,
    `go ${sgo.length}, cs ${scs.length}, want ${total}`)
  let mp = 0, mv = 0, mq = 0, gm = 0
  for (let i = 0; i < Math.min(sgo.length, scs.length); i++) {
    mp = Math.max(mp, dist3(sgo[i].pos, scs[i].pos))
    mv = Math.max(mv, dist3(sgo[i].vel, scs[i].vel))
    mq = Math.max(mq, dist4(sgo[i].quat, scs[i].quat))
    if (sgo[i].grounded !== scs[i].grounded) gm++
  }
  check(`steep: pos/vel/quat agreement within ${STEEP_LIMIT}`, mp <= STEEP_LIMIT && mv <= STEEP_LIMIT && mq <= STEEP_LIMIT,
    `max pos ${mp.toExponential(3)} m, vel ${mv.toExponential(3)} m/s, quat ${mq.toExponential(3)}`)
  check('steep: grounded agrees on every tick', gm === 0, `${gm} mismatches`)
  const start = sgo[0].pos
  const moved = (i) => dist3(sgo[i].pos, start)
  let upPeak = 0
  for (let i = 0; i < PH.up; i++) upPeak = Math.max(upPeak, tangSpeed(sgo[i]))
  check('steep: uphill throttle past drive_slope_max is refused', upPeak < 1e-3 && moved(PH.up - 1) < 1e-2,
    `peak ${upPeak.toExponential(2)} m/s, moved ${moved(PH.up - 1).toFixed(4)} m in ${PH.up} ticks`)
  const dEnd = PH.up + PH.down - 1
  const slopeAt = (i) => slopeDeg(field, norm3(sgo[i].pos), NEPS)
  check('steep: downhill throttle drives it off the scarp', moved(dEnd) > 5 && slopeAt(dEnd) <= 40,
    `moved ${moved(dEnd).toFixed(2)} m, now on ${slopeAt(dEnd).toFixed(1)}° (from ${site.slope.toFixed(1)}°)`)
  const fStart = PH.up + PH.down + PH.coast
  let fPeak = 0
  for (let i = fStart; i < total && i < sgo.length; i++) fPeak = Math.max(fPeak, tangSpeed(sgo[i]))
  check('steep: off the scarp it drives normally', fPeak >= VMAX * 0.5,
    `peak ${fPeak.toFixed(2)} m/s over the last ${PH.flat} ticks`)
}

// ---- scenario 3: decks, ramps, kerbs -----------------------------------------
// A flat square metre frame at the spawn: x to the side, y up, z ahead of a
// vehicle that stands at the start.
{
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
  const up = norm3(go[0].pos)
  const ahead = norm3([0, 1, 2].map((i) => (i === 2 ? 1 : 0) - up[i] * up[2]))
  const side = cross(up, ahead)
  const o = up.map((c) => c * sampleRadius(field, up))
  const at = (x, y, z) => o.map((v, i) => v + side[i] * x + up[i] * y + ahead[i] * z)
  const local = (p) => { const d = p.map((v, i) => v - o[i]); return [dot(d, side), dot(d, up), dot(d, ahead)] }
  const ground = (x, z) => local(norm3(at(x, 0, z)).map((c) => c * sampleRadius(field, at(x, 0, z))))[1]
  // The middle of the top at x, y, z; pitch lifts its far end, roll its side, yaw turns it.
  const D = Math.PI / 180
  const mul = (a, b) => [a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1], a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
    a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3], a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]]
  const about = (k, deg) => [...k.map((c) => c * Math.sin(deg * D / 2)), Math.cos(deg * D / 2)]
  const turn = (q, v) => { const u = q.slice(0, 3), t = cross(u, v).map((c) => 2 * c), w = cross(u, t); return v.map((c, i) => c + q[3] * t[i] + w[i]) }
  const frame = (() => { // the quat that takes +X, +Y, +Z to side, up, ahead
    const m = [side, up, ahead], tr = side[0] + up[1] + ahead[2]
    if (tr > 0) { const s = Math.sqrt(tr + 1) * 2; return [(up[2] - ahead[1]) / s, (ahead[0] - side[2]) / s, (side[1] - up[0]) / s, s / 4] }
    const i = [0, 1, 2].reduce((a, b) => (m[b][b] > m[a][a] ? b : a)), j = (i + 1) % 3, k = (i + 2) % 3
    const s = Math.sqrt(1 + m[i][i] - m[j][j] - m[k][k]) * 2, q = [0, 0, 0, 0]
    q[i] = s / 4; q[j] = (m[i][j] + m[j][i]) / s; q[k] = (m[i][k] + m[k][i]) / s; q[3] = (m[j][k] - m[k][j]) / s
    return q
  })()
  const box = (kind, x, y, z, wide, thick, long, { pitch = 0, roll = 0, yaw = 0 } = {}) => {
    const quat = mul(frame, mul(about([0, 1, 0], yaw), mul(about([1, 0, 0], -pitch), about([0, 0, 1], roll))))
    const n = turn(quat, [0, 1, 0])
    return { kind, center: at(x, y, z).map((v, i) => v - n[i] * thick / 2), half: [wide / 2, thick / 2, long / 2], quat }
  }
  const start = (x, z, yaw = 0, height = 0) => ({ start: { dir: at(x, 0, z), facing: side.map((c, i) => c * Math.sin(yaw * D) + ahead[i] * Math.cos(yaw * D)), height } })
  const drive = (n, throttle, steer = 0) => Array.from({ length: n }, (_, i) => ({ input: { throttle, steer: typeof steer === 'function' ? steer(i) : steer } }))

  const DECK = 5, PITCH = 12, FROM = 40, LONG = 60 // the deck's height, from where, how long
  const rampLong = (DECK + 4) / Math.sin(PITCH * D), c = Math.cos(PITCH * D), s = Math.sin(PITCH * D)
  const course = (kind) => [
    box(kind, 0, DECK - rampLong / 2 * s, FROM - rampLong / 2 * c, 10, 0.4, rampLong, { pitch: PITCH }),
    box(kind, 0, DECK, FROM + LONG / 2, 10, 0.4, LONG),
    box(kind, 0, DECK - rampLong / 2 * s, FROM + LONG + rampLong / 2 * c, 10, 0.4, rampLong, { pitch: -PITCH }),
    box(0, 4.9, DECK + 1.1, FROM + LONG / 2, 0.2, 1.1, LONG), box(0, -4.9, DECK + 1.1, FROM + LONG / 2, 0.2, 1.1, LONG),
    box(kind, 25, ground(25, 20) + 0.3, 20, 10, 2, 10), // a kerb
    box(kind, 45, ground(45, 20) + 3, 20, 10, 0.4, 14) // an edge to go over
  ]
  // One that gathers way slowly gets a longer run-up, and more throttle at a crawl.
  const scripts = ({ drive: { accel = 8 } = {} }) => [
    ['bridge', start(0, accel < 8 ? -60 : 0), drive(accel < 8 ? 360 : 260, 1)],
    ['bridge at a crawl, stopping on the ramp and going on', start(0, 5), [...drive(50, Math.min(1, 4 / accel)), ...drive(140, 0), ...drive(70, Math.min(1, 3.2 / accel))]],
    ['back down the ramp', start(0, FROM + 5, 0, null), [...drive(20, 0), ...drive(160, -1)]],
    ['against the railings', start(0, FROM + 5, 0, null), drive(160, 0.7, (i) => Math.sin(i / 9))],
    ['under the deck', start(-30, FROM + 30, 90), drive(120, 1)],
    ['against the side of the ramp', start(-20, FROM - 17, 90), drive(100, 1)],
    ['kerb', start(25, 0), drive(80, 1)],
    ['kerb at a crawl', start(25, 11), drive(260, 0.15)],
    ['over an edge', start(45, 20, 0, null), drive(140, 0.6)],
    ['creeping over an edge', start(45, 24, 0, null), drive(260, 0.05)]
  ]
  const rows = JSON.parse(readFileSync(path.join(root, 'server/data/vehicles.json'), 'utf8')).vehicles.filter((v) => v.moves === 'ground')
  const kinds = rows.filter((v, i) => i === 0 || /neutral$/.test(v.id)).map((v) => v.id)
  // Seeded, for the heap.
  let seed = 542
  const rnd = (lo, hi) => { seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0; return lo + (hi - lo) * seed / 2 ** 32 }
  const lines = [], runs = []
  const put = (name, vehicle, colliders, first, inputs) => {
    lines.push({ course: { vehicle, colliders } }, first, ...inputs)
    runs.push({ name: `${name} (${vehicle})`, n: inputs.length })
  }
  for (const id of kinds) {
    const cs = course(kinds.indexOf(id) % 2 ? 2 : 0)
    for (const [name, first, inputs] of scripts(rows.find((v) => v.id === id))) {
      const st = structuredClone(first)
      if (st.start.height === null) { // onto the deck, or the slab
        const [x, z] = [local(st.start.dir)[0], local(st.start.dir)[2]]
        st.start.height = (x > 40 ? ground(45, 20) + 3 : DECK) - ground(x, z)
      }
      put(name, id, cs, st, inputs)
    }
    for (let k = 0; k < 20; k++) {
      const heap = Array.from({ length: 30 }, () => {
        const x = rnd(-25, 25), z = rnd(-25, 25)
        return box(rnd(0, 1) < 0.3 ? 2 : 0, x, ground(x, z) + rnd(-0.3, 4), z, rnd(0.2, 12), rnd(0.1, 3), rnd(0.2, 12),
          { pitch: rnd(-30, 30), roll: rnd(-20, 20), yaw: rnd(0, 360) })
      })
      let t = 0, w = 0
      put('heap', id, heap, start(rnd(-20, 20), rnd(-20, 20), rnd(0, 360), rnd(0, 1) < 0.5 ? 0 : rnd(0, 6)),
        Array.from({ length: 100 }, (_, i) => { if (i % 15 === 0) { t = rnd(-1, 1.5); w = rnd(-1, 1) } return { input: { throttle: t, steer: w } } }))
    }
  }
  const FLOORS = 'test/out/t23-drive-floors.jsonl'
  writeFileSync(path.join(root, FLOORS), lines.map((l) => JSON.stringify(l)).join('\n') + '\n')
  const a = parse(execFileSync(path.join(root, 'test/out/server-dump'), ['drive', '-inputs', FLOORS, '-world', WORLD_DIR], { cwd: root, maxBuffer: 256 << 20 }))
  const b = parse(execFileSync('dotnet', ['run', '--project', 'client/simdump', '--nologo', '--no-build', '--', '--drive', FLOORS, '--world', WORLD],
    { cwd: root, maxBuffer: 256 << 20, stdio: ['ignore', 'pipe', 'inherit'] }))
  const total = runs.reduce((m, r) => m + r.n, 0)
  check('floors: both sims ran the full script', a.length === total && b.length === total, `go ${a.length}, cs ${b.length}, want ${total}`)
  let i0 = 0, worst = [0, ''], mismatch = 0
  const by = {}
  for (const r of runs) {
    r.go = a.slice(i0, i0 + r.n)
    const cs = b.slice(i0, i0 + r.n)
    i0 += r.n
    by[r.name] = r.go
    r.go.forEach((g, i) => {
      const d = Math.max(dist3(g.pos, cs[i].pos), dist3(g.vel, cs[i].vel), dist4(g.quat, cs[i].quat))
      if (!(d <= worst[0])) worst = [d, `${r.name} tick ${i}`]
      if (g.grounded !== cs[i].grounded) mismatch++
    })
  }
  check(`floors: pos/vel/quat agreement within ${LIMIT}`, worst[0] <= LIMIT, `max ${worst[0].toExponential(3)}, ${worst[1]}, ${runs.length} runs`)
  check('floors: grounded agrees on every tick', mismatch === 0, `${mismatch} mismatches of ${total}`)
  for (const id of kinds) {
    const of = (name) => by[`${name} (${id})`]
    const y = (g) => local(g.pos)[1], z = (g) => local(g.pos)[2], x = (g) => local(g.pos)[0]
    const over = of('bridge').filter((g) => z(g) > FROM - 20)
    const vmax = rows.find((v) => v.id === id).drive?.vmax ?? VMAX
    check(`${id}: over the bridge at full speed, never off the floor`,
      over.some((g) => Math.abs(y(g) - DECK) < 0.05) && over.filter((g) => z(g) < FROM + LONG + 20).every((g) => g.grounded && tangSpeed(g) > vmax * 0.95) && z(over.at(-1)) > FROM + LONG + 20,
      `to z ${z(over.at(-1)).toFixed(0)}, slowest ${Math.min(...over.map(tangSpeed)).toFixed(2)} m/s`)
    const halt = of('bridge at a crawl, stopping on the ramp and going on');
    check(`${id}: it stops on the ramp and goes on`, halt.some((g) => g.grounded && tangSpeed(g) < 1e-9 && y(g) > 0.5) && Math.abs(y(halt.at(-1)) - DECK) < 0.05)
    check(`${id}: the railings hold it on the deck`, of('against the railings').every((g) => g.grounded && Math.abs(y(g) - DECK) < 0.05 && Math.abs(x(g)) < 4.8))
    const under = of('under the deck')
    check(`${id}: under the deck on the ground`, under.every((g) => Math.abs(y(g) - ground(x(g), z(g))) < 1) && x(under.at(-1)) > 10, `to x ${x(under.at(-1)).toFixed(0)}`)
    check(`${id}: the side of a ramp stops it`, x(of('against the side of the ramp').at(-1)) < -5)
    for (const k of ['kerb', 'kerb at a crawl']) check(`${id}: over the ${k}`, z(of(k).at(-1)) > 25, `to z ${z(of(k).at(-1)).toFixed(1)}`)
    for (const k of ['over an edge', 'creeping over an edge']) {
      const g = of(k).at(-1)
      check(`${id}: ${k}, down and on`, g.grounded && z(g) > 27 && Math.abs(y(g) - ground(x(g), z(g))) < 0.3, `z ${z(g).toFixed(1)}`)
    }
  }
}

const fails = checks.filter(([, ok]) => !ok)
console.log(fails.length ? `\nOVERALL: FAIL (${fails.map(([nm]) => nm).join(', ')})` : `\nOVERALL: PASS (${checks.length} checks)`)
process.exit(fails.length ? 1 : 0)
