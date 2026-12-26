#!/usr/bin/env node
/**
 * C34 — flight conformance: one pilot input script through the Go and C#
 * ship sims, per-tick pos/quat/vel (and ω, and both regime flags)
 * deviation ≤ 1e-6 over ≥ 1000 ticks, plus GDD-table conformance within 5%.
 *
 * Same shape as t20 (C40): a COMMITTED script replayed through both sims
 * on the quantised wire field, both dumps regenerated every run. The
 * script (test/t25-flight-script.jsonl) was synthesized once by a chunked
 * autopilot against the Go dump — climb out keeping the nose outward,
 * through the boundary into space, banked turn, a boost leg, a nose-down
 * return burn, then hands-off to a landing — because blind phase scripts
 * either never reach space or drift there forever (no drag is no drag).
 * Every regime and every input axis is exercised; the script ends with
 * the ship grounded and still.
 *
 * Run: node test/t25-flight-conformance.mjs  (needs go + dotnet, no Editor)
 */
import { execFileSync } from 'node:child_process'
import { readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { quatRotate } from './lib/wire.mjs'
import { fileURLToPath } from 'node:url'
import { TERRAIN as WORLD, WORLD_DIR } from './lib/world.mjs'

const root = path.dirname(path.dirname(fileURLToPath(import.meta.url)))
const SCRIPT = 'test/t25-flight-script.jsonl'
const SYSTEM = 'server/data/haven/system.json'
const LIMIT = 1e-6
const VMAX = 40, VMAX_BOOST = 80

const TICKS = readFileSync(path.join(root, SCRIPT), 'utf8').split('\n').filter((l) => l.trim()).length
if (TICKS < 1000) throw new Error(`script is ${TICKS} ticks; C34 wants >= 1000`)

console.log('building the Go dump binary...')
execFileSync('go', ['build', '-o', '../test/out/server-dump', './cmd/server'],
  { cwd: path.join(root, 'server') })

console.log('replaying the script through the Go ship sim...')
const goOut = execFileSync(path.join(root, 'test/out/server-dump'),
  ['flight', '-inputs', SCRIPT, '-world', WORLD_DIR],
  { cwd: root, maxBuffer: 256 << 20 })

console.log('replaying the same script through the C# ship sim...')
const csOut = execFileSync('dotnet',
  ['run', '--project', 'client/simdump', '--nologo', '--',
    '--flight', SCRIPT, '--world', WORLD, '--system', SYSTEM],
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

let maxPos = 0, maxVel = 0, maxQuat = 0, maxOmega = 0, regimeMismatch = 0
const n = Math.min(go.length, cs.length)
for (let i = 0; i < n; i++) {
  maxPos = Math.max(maxPos, dist3(go[i].pos, cs[i].pos))
  maxVel = Math.max(maxVel, dist3(go[i].vel, cs[i].vel))
  maxQuat = Math.max(maxQuat, dist4(go[i].quat, cs[i].quat))
  maxOmega = Math.max(maxOmega, dist3(go[i].omega, cs[i].omega))
  if (go[i].grounded !== cs[i].grounded || go[i].space !== cs[i].space) regimeMismatch++
}
check(`position agreement within ${LIMIT}`, maxPos <= LIMIT, `max ${maxPos.toExponential(3)} m`)
check(`velocity agreement within ${LIMIT}`, maxVel <= LIMIT, `max ${maxVel.toExponential(3)} m/s`)
check(`quat agreement within ${LIMIT}`, maxQuat <= LIMIT, `max ${maxQuat.toExponential(3)}`)
check(`omega agreement within ${LIMIT}`, maxOmega <= LIMIT, `max ${maxOmega.toExponential(3)}`)
check('grounded and space agree on every tick', regimeMismatch === 0, `${regimeMismatch} mismatches`)

// GDD conformance on the Go dump (the diff makes the sims interchangeable).
const speed = (row) => Math.hypot(...row.vel)
let peak = 0, sawSpace = false
for (let i = 0; i < n; i++) {
  peak = Math.max(peak, speed(go[i]))
  if (go[i].space) sawSpace = true
}
check('speed conforms to vmax_boost within 5%', peak <= VMAX_BOOST * 1.05,
  `peak ${peak.toFixed(2)} of ${VMAX_BOOST}`)
check('the boost leg exceeded plain vmax', peak > VMAX * 1.05,
  `peak ${peak.toFixed(2)} vs vmax ${VMAX}`)
check('the flight reached space', sawSpace)
check('the flight came back down and landed', go[n - 1].grounded && speed(go[n - 1]) < 0.01,
  `final radius ${Math.hypot(...go[n - 1].pos).toFixed(1)} m, |v| ${speed(go[n - 1]).toFixed(3)}`)
const lean = (row) => quatRotate(row.quat, [0, 1, 0]).reduce((t, v, i) => t + v * row.pos[i], 0) / Math.hypot(...row.pos)
const touch = go.findLastIndex((row) => !row.grounded) + 1
check('it comes down leaning, and then stands upright', lean(go[touch]) < 0.99 && lean(go[n - 1]) > 0.999, `${lean(go[touch]).toFixed(3)} then ${lean(go[n - 1]).toFixed(3)}, ${n - touch} ticks on the ground`)

// A station's deck (docs/SERVER-MESH.md "The station"): fly in from open space
// at its mouth, come down on the floor, stop, and fly out again.
const deck = path.join(tmpdir(), `sa-t25-deck-${process.pid}.jsonl`)
const fly = (n, thrust, pitch = 0) => Array(n).fill({ input: { thrust, roll: 0, yaw_rate: 0, pitch_rate: pitch, boost: thrust > 0, off: !thrust && !pitch } })
writeFileSync(deck, [{ state: { pos: [2, 4004, 60], vel: [0, 0, -16], quat: [0, Math.cos(0.6), Math.sin(0.6), 0] } },
  ...fly(30, 0), ...fly(120, 0), ...fly(12, 0, -1.5), ...fly(118, 1)].map((l) => JSON.stringify(l)).join('\n') + '\n')
const gd = parse(execFileSync(path.join(root, 'test/out/server-dump'), ['flight', '-inputs', deck, '-world', WORLD_DIR], { cwd: root, maxBuffer: 64 << 20 }))
const cd = parse(execFileSync('dotnet', ['run', '--project', 'client/simdump', '--nologo', '--', '--flight', deck, '--world', WORLD, '--system', SYSTEM],
  { cwd: root, maxBuffer: 64 << 20, stdio: ['ignore', 'pipe', 'inherit'] }))
rmSync(deck, { force: true })
check(`the deck: both sims agree within ${LIMIT}`, gd.length === 280 && cd.length === 280 && gd.every((g, i) =>
  dist3(g.pos, cd[i].pos) <= LIMIT && dist3(g.vel, cd[i].vel) <= LIMIT && dist4(g.quat, cd[i].quat) <= LIMIT && g.grounded === cd[i].grounded && g.space === cd[i].space))
const down = gd[149]
check('the deck: it comes in on its nose, and stands upright', quatRotate(gd[0].quat, [0, 1, 0])[1] < 0.5 && quatRotate(down.quat, [0, 1, 0])[1] > 0.999)
check('the deck: a ship lands and stays', down.grounded && !down.space && speed(down) < 0.001 && Math.abs(down.pos[1] - 4000) < 0.02, JSON.stringify(down.pos))
check('the deck: and is in space again outside', gd[0].space && gd[279].space && !gd[279].grounded && gd[279].pos[1] > 4020, JSON.stringify(gd[279].pos))

// The same flight at a deck a third of the way round the planet (docs/WORLDS.md), turned with it.
const turn = [0, 0, -Math.sqrt(3) / 2, 0.5], sideAt = [3464.1016151, -2000, 0]
const mul = ([a, b, c, d], [x, y, z, w]) => [d * x + a * w + b * z - c * y, d * y - a * z + b * w + c * x, d * z + a * y - b * x + c * w, d * w - a * x - b * y - c * z]
const side = path.join(tmpdir(), `sa-t25-side-${process.pid}.jsonl`)
writeFileSync(side, [{ state: { pos: quatRotate(turn, [2, 4, 60]).map((v, i) => v + sideAt[i]), vel: [0, 0, -16], quat: mul(turn, [0, Math.cos(0.6), Math.sin(0.6), 0]) } },
  ...fly(30, 0), ...fly(120, 0), ...fly(12, 0, -1.5), ...fly(118, 1)].map((l) => JSON.stringify(l)).join('\n') + '\n')
const gs = parse(execFileSync(path.join(root, 'test/out/server-dump'), ['flight', '-inputs', side, '-world', WORLD_DIR], { cwd: root, maxBuffer: 64 << 20 }))
const cs2 = parse(execFileSync('dotnet', ['run', '--project', 'client/simdump', '--nologo', '--', '--flight', side, '--world', WORLD, '--system', SYSTEM],
  { cwd: root, maxBuffer: 64 << 20, stdio: ['ignore', 'pipe', 'inherit'] }))
rmSync(side, { force: true })
check(`the side deck: both sims agree within ${LIMIT}`, gs.length === 280 && cs2.length === 280 && gs.every((g, i) =>
  dist3(g.pos, cs2[i].pos) <= LIMIT && dist3(g.vel, cs2[i].vel) <= LIMIT && dist4(g.quat, cs2[i].quat) <= LIMIT && g.grounded === cs2[i].grounded && g.space === cs2[i].space))
check('the side deck: a ship lands on it, upright, and stays', gs[149].grounded && speed(gs[149]) < 0.001 &&
  dist3(quatRotate(gs[149].quat, [0, 1, 0]), quatRotate(turn, [0, 1, 0])) < 0.03 && dist3(gs[149].pos, quatRotate(turn, [down.pos[0], down.pos[1] - 4000, down.pos[2]]).map((v, i) => v + sideAt[i])) < 0.05, JSON.stringify(gs[149].pos))

// A deck made of boxes, 40 m over the ground (GDD "Landing"): two that meet
// under the ship, one of them leaning. It falls on them crooked and adrift,
// comes to a stop, stands for 40 s, and lifts off; then it flies against the side.
const boxes = path.join(tmpdir(), `sa-t25-boxes-${process.pid}.jsonl`)
const low = Math.sin(0.02), flat = Math.cos(0.02), top0 = 1560
const idle = (n) => Array(n).fill({ input: { thrust: 0, roll: 0, yaw_rate: 0, pitch_rate: 0, boost: false, off: true } })
const go2 = (n, o) => Array(n).fill({ input: { thrust: 0, roll: 0, yaw_rate: 0, pitch_rate: 0, boost: false, off: false, ...o } })
writeFileSync(boxes, [
  { boxes: [{ center: [0, top0 - 1, 6.5], half: [8, 1, 6], quat: [0, 0, 0, 1] }, { center: [0, top0 - 1, -5.5], half: [8, 1, 6], quat: [0, 0, low, flat] }] },
  { state: { pos: [0.5, top0 + 4, 1], vel: [0.5, -2, 0.8], quat: [Math.sin(0.2), 0, 0, Math.cos(0.2)] } },
  ...idle(960), ...go2(60, { lift: 1 }),
  { state: { pos: [0, top0 - 1.5, 30], vel: [0, 0, -10], quat: [0, 1, 0, 0] } }, ...go2(100, { thrust: 1 }),
].map((l) => JSON.stringify(l)).join('\n') + '\n')
const gb = parse(execFileSync(path.join(root, 'test/out/server-dump'), ['flight', '-inputs', boxes, '-world', WORLD_DIR], { cwd: root, maxBuffer: 64 << 20 }))
const cb = parse(execFileSync('dotnet', ['run', '--project', 'client/simdump', '--nologo', '--', '--flight', boxes, '--world', WORLD, '--system', SYSTEM],
  { cwd: root, maxBuffer: 64 << 20, stdio: ['ignore', 'pipe', 'inherit'] }))
rmSync(boxes, { force: true })
const apart = Math.max(...gb.map((g, i) => cb[i] ? Math.max(dist3(g.pos, cb[i].pos), dist3(g.vel, cb[i].vel), dist4(g.quat, cb[i].quat), g.grounded === cb[i].grounded ? 0 : 9) : Infinity))
check(`on boxes: both sims agree within ${LIMIT}`, gb.length === 1120 && cb.length === 1120 && apart <= LIMIT, `max ${apart.toExponential(3)}`)
const stood = gb.findLastIndex((g, i) => i < 960 && !(g.grounded && speed(g) < 1e-9)) + 1
check('on boxes: a ship comes to rest within 8 s, upright', stood < 160 && lean(gb[160]) > 0.999, `tick ${stood}, ${lean(gb[160]).toFixed(4)}`)
check('on boxes: and stays where it is', dist3(gb[959].pos, gb[160].pos) < 1e-9 && Math.abs(gb[959].pos[1] - top0) < 0.3, JSON.stringify(gb[959].pos))
check('on boxes: it lifts off', !gb[1019].grounded && gb[1019].pos[1] > top0 + 10)
check('on boxes: the side of one is a wall, not a step', gb.slice(1020).every((g) => g.pos[2] > 12.5 && g.pos[1] < top0 && !g.grounded), JSON.stringify(gb[1119].pos))

// The cruise drive (GDD "Cruise drive"), in Haven's open space: charge, cruise
// and turn, out by key; a charge broken by reverse; out by reverse; into the
// zone of a world and on through it; and at the edge of the chart.
const script = path.join(tmpdir(), `sa-t25-cruise-${process.pid}.jsonl`)
const sys = JSON.parse(readFileSync(path.join(root, SYSTEM), 'utf8')).places
const tide = sys.find((p) => p.id === 'tidemark')
const go1 = (n, cruise, o = {}) => Array(n).fill({ input: { thrust: 0, roll: 0, yaw_rate: 0, pitch_rate: 0, boost: false, cruise, ...o } })
const from = (pos, vel, quat = [0, 0, 0, 1]) => ({ state: { pos, vel, quat } })
const parts = {
  leg: [from([3000, 3000, 3000], [30, 0, 30]), ...go1(180, true, { thrust: 1 }), ...go1(200, true, { yaw_rate: 1, pitch_rate: -0.5, roll: 0.5 }), ...go1(60, false, { boost: true })],
  broken: [...go1(40, true), ...go1(1, true, { thrust: -1 }), ...go1(79, true), ...go1(41, true)],
  reverse: [...go1(60, true, { thrust: -1 })],
  zone: [from([tide.origin[0], tide.origin[1], tide.origin[2] - tide.enter - 1250 - 6000], [0, 0, 80]), ...go1(80, true), ...go1(900, true)],
  edge: [from([0, 0, 399000], [0, 0, 80]), ...go1(400, true)],
  back: [from([0, 0, 401000], [0, 0, 80], [0, 1, 0, 0]), ...go1(200, true)],
}
writeFileSync(script, Object.values(parts).flat().map((l) => JSON.stringify(l)).join('\n') + '\n')
const gc = parse(execFileSync(path.join(root, 'test/out/server-dump'), ['flight', '-inputs', script, '-world', WORLD_DIR], { cwd: root, maxBuffer: 64 << 20 }))
const cc = parse(execFileSync('dotnet', ['run', '--project', 'client/simdump', '--nologo', '--', '--flight', script, '--world', WORLD, '--system', SYSTEM],
  { cwd: root, maxBuffer: 64 << 20, stdio: ['ignore', 'pipe', 'inherit'] }))
rmSync(script, { force: true })
const seg = {}
let at = 0
for (const [k, v] of Object.entries(parts)) { const len = v.filter((l) => l.input).length; seg[k] = gc.slice(at, at + len); at += len }
const worst = Math.max(...gc.map((g, i) => cc[i] ? Math.max(dist3(g.pos, cc[i].pos), dist3(g.vel, cc[i].vel), dist4(g.quat, cc[i].quat), dist3(g.omega, cc[i].omega)) : Infinity))
check(`cruise: both sims agree within ${LIMIT}`, gc.length === at && cc.length === at && worst <= LIMIT && gc.every((g, i) =>
  g.cruising === cc[i].cruising && g.charge === cc[i].charge && g.space === cc[i].space), `max ${worst.toExponential(3)} over ${at} ticks`)
const turned = (a, b) => Math.acos(Math.min(1, quatRotate(a.quat, [0, 0, 1]).reduce((s, x, i) => s + x * quatRotate(b.quat, [0, 0, 1])[i], 0)))
check('cruise: it starts on tick 80, not before', seg.leg[78].charge === 79 && !seg.leg[78].cruising && speed(seg.leg[78]) < 41 && seg.leg[79].cruising && seg.leg[79].charge === 0)
check('cruise: then it is far faster, along its nose', speed(seg.leg[379]) > 500 && dist3(seg.leg[379].vel.map((x) => x / speed(seg.leg[379])), quatRotate(seg.leg[379].quat, [0, 0, 1])) < 1e-9, `${speed(seg.leg[379]).toFixed(0)} m/s`)
check('cruise: it turns slowly', turned(seg.leg[200], seg.leg[220]) < 0.36 && turned(seg.leg[200], seg.leg[220]) > 0.3, `${turned(seg.leg[200], seg.leg[220]).toFixed(3)} rad in 1 s`)
check('cruise: out by key, slow again in 2 s', !seg.leg[380].cruising && speed(seg.leg[420]) <= 80.001, `${speed(seg.leg[420]).toFixed(1)} m/s`)
check('cruise: reverse breaks a charge, which begins again', seg.broken[39].charge === 40 && seg.broken[40].charge === 0 && !seg.broken[118].cruising && seg.broken[120].cruising)
check('cruise: reverse ends it', !seg.reverse[0].cruising && speed(seg.reverse[45]) <= 40.001, `${speed(seg.reverse[45]).toFixed(1)} m/s`)
const inside = (g) => dist3(g.pos, tide.origin) < tide.enter + 1250
const first = seg.zone.findIndex(inside)
check('cruise: it enters a zone below 81 m/s, and out of cruise', first > 0 && !seg.zone[first + 1].cruising && Math.max(...seg.zone.slice(first - 1).map(speed)) < 81 && Math.max(...seg.zone.map(speed)) > 400,
  `${speed(seg.zone[first]).toFixed(2)} m/s`)
check('cruise: it ends at the edge of the chart', !seg.edge.at(-1).cruising && speed(seg.edge.at(-1)) < 81 && seg.edge.some((g) => g.cruising))
check('cruise: and works on the way back in', seg.back.at(-1).cruising && speed(seg.back.at(-1)) > 1500, `${speed(seg.back.at(-1)).toFixed(0)} m/s`)

const fails = checks.filter(([, ok]) => !ok)
console.log(fails.length ? `\nOVERALL: FAIL (${fails.map(([nm]) => nm).join(', ')})` : `\nOVERALL: PASS (${checks.length} checks)`)
process.exit(fails.length ? 1 : 0)
