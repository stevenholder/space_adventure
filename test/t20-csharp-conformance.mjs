#!/usr/bin/env node
/**
 * C40 — the C# sim must match the Go sim, on foot, on Haven's ground.
 *
 * This is the gate for Phase 3.5. Replay reconciliation converges only while
 * client and server step identically, and the C# client is a THIRD
 * implementation of rules that already exist twice. If this cannot close, the
 * phase stops here: every renderer, HUD and input task downstream is wasted
 * work against a client that silently disagrees with the server.
 *
 * Both sims replay the same input scripts (four walks, then the aim bit and a
 * station's deck) and their trajectories are diffed tick-aligned. Two things make the comparison honest:
 *
 *   - Both run on the QUANTISED terrain field. The Go dump round-trips its
 *     f64 field through the u16 wire encoding, and the C# dump loads the
 *     captured wire field directly. Skipping that would measure the
 *     representation gap (~15 um) on top of any real divergence, which is
 *     precisely what this must not do.
 *   - Both dumps are REGENERATED here rather than read from committed
 *     artifacts, so this cannot pass against a stale file.
 *
 * The bar is 1e-10 m, four orders tighter than C5's 0.01125 m, because there
 * is no reason for a transliteration to differ at all -- and a drift you
 * cannot distinguish from noise is a drift you stop noticing.
 *
 * Run: node test/t20-csharp-conformance.mjs
 */
import { execFileSync } from 'node:child_process'
import { readFileSync, writeFileSync, mkdirSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { downhillTangent, faceOf, norm3, sampleRadius, slopeDeg } from './lib/field.mjs'
import { TERRAIN as WORLD, WORLD_DIR, field } from './lib/world.mjs'

const root = path.dirname(path.dirname(fileURLToPath(import.meta.url)))
const DPOS_LIMIT = 1e-10 // m
const DVEL_LIMIT = 1e-8 // m/s — one tick of DPOS_LIMIT is 2e-9; this is slack on top

mkdirSync(path.join(root, 'test/out'), { recursive: true })

console.log('building the Go dump binary...')
execFileSync('go', ['build', '-o', '../test/out/server-dump', './cmd/server'],
  { cwd: path.join(root, 'server') })

const parse = (buf) => buf.toString().split('\n').filter((l) => l.trim()).map((l) => JSON.parse(l))
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2])

const checks = []
const check = (name, ok, detail = '') => {
  checks.push([name, ok])
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`)
}

// Replays one script through both sims and diffs the traces tick-aligned.
// Returns the Go trace so a scenario can also check it exercised its rule.
const compare = (label, script) => {
  console.log(`replaying ${label} through the Go sim...`)
  const goOut = execFileSync(path.join(root, 'test/out/server-dump'),
    ['dump', '-inputs', script, '-world', WORLD_DIR],
    { cwd: root, maxBuffer: 256 << 20 })

  console.log(`replaying ${label} through the C# sim...`)
  const csOut = execFileSync('dotnet',
    ['run', '--project', 'client/simdump', '--nologo', '--',
      '--dump', script, '--world', WORLD],
    { cwd: root, maxBuffer: 256 << 20, stdio: ['ignore', 'pipe', 'inherit'] })

  const go = parse(goOut)
  const cs = parse(csOut)

  console.log('')
  check(`${label}: both sims produced the same number of ticks`, go.length === cs.length && go.length > 0,
    `go ${go.length}, c# ${cs.length}`)

  const n = Math.min(go.length, cs.length)
  let maxPos = 0, maxVel = 0, maxPosTick = -1, maxVelTick = -1, groundedMismatch = 0, firstGm = -1
  for (let i = 0; i < n; i++) {
    const dp = dist(go[i].pos, cs[i].pos)
    const dv = dist(go[i].vel, cs[i].vel)
    if (dp > maxPos) { maxPos = dp; maxPosTick = i }
    if (dv > maxVel) { maxVel = dv; maxVelTick = i }
    if (go[i].grounded !== cs[i].grounded) {
      groundedMismatch++
      if (firstGm < 0) firstGm = i
    }
  }

  check(`${label}: position agreement within 1e-10 m`, maxPos <= DPOS_LIMIT,
    `max ${maxPos.toExponential(3)} m${maxPosTick >= 0 ? ` at tick ${maxPosTick}` : ''}`)
  check(`${label}: velocity agreement within 1e-8 m/s`, maxVel <= DVEL_LIMIT,
    `max ${maxVel.toExponential(3)} m/s${maxVelTick >= 0 ? ` at tick ${maxVelTick}` : ''}`)
  check(`${label}: grounded agrees on every tick`, groundedMismatch === 0,
    groundedMismatch ? `${groundedMismatch} mismatches, first at tick ${firstGm}` : `${n} ticks`)
  return go
}

// Four walks: over the open ground, across an edge and a corner of the terrain's
// cube, and up a slope too steep to stand on. The look swings all the time, the
// ground under it is what the test is about.
const script = (name, lines) => {
  const f = path.join(tmpdir(), `sa-t20-${name}-${process.pid}.jsonl`)
  writeFileSync(f, lines.map((l) => JSON.stringify(l)).join('\n') + '\n')
  return f
}
const stand = (dir, facing) => {
  const up = norm3(dir), k = facing[0] * up[0] + facing[1] * up[1] + facing[2] * up[2]
  const r = sampleRadius(field, up)
  return { state: { pos: up.map((c) => c * r), vel: [0, 0, 0], grounded: true, facing: norm3(facing.map((c, i) => c - k * up[i])) } }
}
const walk = (name, start, ticks, mask) => {
  const { pos, facing } = start.state, up = norm3(pos)
  const right = [up[1] * facing[2] - up[2] * facing[1], up[2] * facing[0] - up[0] * facing[2], up[0] * facing[1] - up[1] * facing[0]]
  const f = script(name, [start, ...Array.from({ length: ticks }, (_, i) => {
    const a = 0.6 * Math.sin(i / 37)
    return { input: { move_x: i % 160 > 130 ? 0.5 : 0, move_y: 1, look: facing.map((c, k) => c * Math.cos(a) + right[k] * Math.sin(a)), action_mask: mask | (i % 90 === 60 ? 2 : 0) } }
  })])
  const go = compare(name, f)
  rmSync(f, { force: true })
  return go
}
const faces = (go) => new Set(go.map((r) => faceOf(norm3(r.pos)))).size
walk('the open ground', stand([0, 1, 0], [1, 0, 0]), 800, 1)
const edge = walk('an edge of the cube', stand([0, 1, 0.99], [0, 0, 1]), 400, 1)
check('it crossed the edge', faces(edge) === 2, `${faces(edge)} faces`)
const corner = walk('a corner of the cube', stand([0.985, 1, 0.99], [1, -1, 1]), 400, 1)
check('it crossed at the corner', faces(corner) >= 2, `${faces(corner)} faces`)
// The first ground of 53 to 65 degrees on a grid; every other rule is about
// ground that holds.
let steep = null
for (let la = 0; la <= 80 && !steep; la += 0.25) {
  for (let lo = -180; lo < 180 && !steep; lo += 0.25) {
    const a = la * Math.PI / 180, b = lo * Math.PI / 180, d = [Math.cos(a) * Math.cos(b), Math.sin(a), Math.cos(a) * Math.sin(b)]
    const deg = slopeDeg(field, d, 2 * Math.PI / 180)
    if (deg > 53 && deg < 65) steep = d
  }
}
check('there is ground too steep to stand on', steep !== null)
if (steep) {
  const from = stand(steep, downhillTangent(field, steep).map((c) => -c))
  from.state.grounded = false
  const slid = walk('a slope that is too steep', from, 400, 1)
  check('it slid', slid.some((r) => !r.grounded) && dist(slid[0].pos, slid.at(-1).pos) > 5, `${dist(slid[0].pos, slid.at(-1).pos).toFixed(0)} m`)
}

// Phase 28: the aim bit (0x0008). Aimed movement is WalkSpeed x 0.5 and the
// sprint bit is ignored while aiming. The scenario starts at the
// landing and walks, aims, aims WITH sprint held, sprints,
// then jumps while aiming and strafing (air control under aim), so both
// sims are proven on every branch the rule touches.
const AIM = 0x0008, SPRINT = 0x0001, JUMP = 0x0002
const startLine = JSON.stringify(stand([0, 1, 0], [1, 0, 0]))
const look = JSON.parse(startLine).state.facing
const segs = [ // [ticks, move_x, move_y, mask, tag]
  [40, 0, 1, 0, 'walk'],
  [40, 0, 1, AIM, 'aim'],
  [40, 0, 1, AIM | SPRINT, 'aim+sprint'],
  [40, 0, 1, SPRINT, 'sprint'],
  [40, 0.7, 0.7, AIM | SPRINT, 'aim+sprint diagonal'],
  [2, 1, 0, AIM | JUMP, 'aim jump'],
  [30, 1, 0, AIM, 'aim strafe'],
  [30, 0, 0, AIM, 'aim idle'],
]
const lines = [startLine]
const tags = []
for (const [ticks, mx, my, mask, tag] of segs) {
  for (let i = 0; i < ticks; i++) {
    lines.push(JSON.stringify({ input: { move_x: mx, move_y: my, look, action_mask: mask } }))
    tags.push(tag)
  }
}
const aimScript = path.join(tmpdir(), `sa-t20-aim-${process.pid}.jsonl`)
writeFileSync(aimScript, lines.join('\n') + '\n')
const aimGo = compare('the aim scenario', aimScript)
rmSync(aimScript, { force: true })

// A station's deck (docs/SERVER-MESH.md "The station"): fall onto it, sprint
// into its edge, jump, and slide along the edge.
const deckLook = [0, 0, 1]
const deckScript = path.join(tmpdir(), `sa-t20-deck-${process.pid}.jsonl`)
writeFileSync(deckScript, [{ state: { pos: [3, 4004, 0], vel: [0, 0, 0], grounded: false, facing: deckLook } },
  ...[[30, 0, 0, 0], [120, 0, 1, SPRINT], [2, 0, 1, JUMP], [40, 1, 0.5, 0], [30, 0, 0, 0]].flatMap(([n, x, y, mask]) =>
    Array(n).fill({ input: { move_x: x, move_y: y, look: deckLook, action_mask: mask } }))].map((l) => JSON.stringify(l)).join('\n') + '\n')
const deckGo = compare('the deck scenario', deckScript)
rmSync(deckScript, { force: true })
check('deck scenario: stands on the floor', deckGo[29].grounded && Math.abs(deckGo[29].pos[1] - 4000) < 1e-6, `y ${deckGo[29].pos[1]}`)
check('deck scenario: grounded all the way across', deckGo.slice(30, 150).every((r) => r.grounded))
check('deck scenario: the edge holds', deckGo.every((r) => r.pos[2] <= 23.65 + 1e-9) && Math.abs(deckGo[149].pos[2] - 23.65) < 1e-9, `z ${deckGo[149].pos[2]}`)
check('deck scenario: and lets a body along it', Math.abs(deckGo.at(-1).pos[0] - 3) > 3 && deckGo.at(-1).grounded, `x ${deckGo.at(-1).pos[0].toFixed(2)}`)

// The same on a deck a third of the way round the planet, whose floor is no
// axis's (docs/WORLDS.md): the walk there is this one, turned with it.
const side = { at: [3464.1016151, -2000, 0], up: [Math.sqrt(3) / 2, -0.5, 0], east: [-0.5, -Math.sqrt(3) / 2, 0] }
const onSide = (x, y, z) => side.at.map((v, i) => v + x * side.east[i] + y * side.up[i] + (i === 2 ? z : 0))
const inSide = (p) => { const d = p.map((v, i) => v - side.at[i]); return [d[0] * side.east[0] + d[1] * side.east[1], d[0] * side.up[0] + d[1] * side.up[1], d[2]] }
const sideScript = path.join(tmpdir(), `sa-t20-side-${process.pid}.jsonl`)
writeFileSync(sideScript, [{ state: { pos: onSide(3, 4, 0), vel: [0, 0, 0], grounded: false, facing: deckLook } },
  ...[[30, 0, 0, 0], [120, 0, 1, SPRINT], [2, 0, 1, JUMP], [40, 1, 0.5, 0], [30, 0, 0, 0]].flatMap(([n, x, y, mask]) =>
    Array(n).fill({ input: { move_x: x, move_y: y, look: deckLook, action_mask: mask } }))].map((l) => JSON.stringify(l)).join('\n') + '\n')
const sideGo = compare('the side deck scenario', sideScript)
rmSync(sideScript, { force: true })
const sideAt = sideGo.map((r) => inSide(r.pos))
check('side deck scenario: stands on the floor', sideGo[29].grounded && Math.abs(sideAt[29][1]) < 1e-6, `${sideAt[29][1]} m over it`)
check('side deck scenario: goes the way of the other deck', sideAt.every((p, i) => dist(p, [deckGo[i].pos[0], deckGo[i].pos[1] - 4000, deckGo[i].pos[2]]) < 0.01))

// The scenario must actually exercise the rule, or agreement proves nothing.
const speed = (r) => Math.hypot(...r.vel)
const segMax = (tag) => Math.max(...aimGo.filter((_, i) => tags[i] === tag).map(speed))
const segEnd = (tag) => speed(aimGo[tags.lastIndexOf(tag)])
check('aim scenario: aimed speed converges to 2.25 m/s', Math.abs(segEnd('aim') - 2.25) < 0.01,
  `${segEnd('aim').toFixed(4)} m/s`)
check('aim scenario: sprint is ignored while aiming', segMax('aim+sprint') < 2.26 && Math.abs(segEnd('aim+sprint') - 2.25) < 0.01,
  `max ${segMax('aim+sprint').toFixed(4)} m/s`)
check('aim scenario: sprint without aim still reaches sprint speed', segEnd('sprint') > 7.0,
  `${segEnd('sprint').toFixed(4)} m/s`)

// Phase 30: the load byte (Input.Load). Over capacity (1) = no sprint and
// speed x 0.75; pinned (2) = no move and no jump. Same start, same proof.
const loadSegs = [ // [ticks, move_x, move_y, mask, load, tag]
  [40, 0, 1, 0, 0, 'free walk'],
  [40, 0, 1, SPRINT, 1, 'over sprint'],
  [40, 0.7, 0.7, 0, 1, 'over diagonal'],
  [2, 1, 0, JUMP, 2, 'pinned jump'],
  [40, 0, 1, SPRINT, 2, 'pinned'],
  [40, 0, 1, SPRINT, 0, 'free sprint'],
  // Phase 31: downed (3) crawls at CrawlSpeed 0.8 m/s, no sprint, no jump.
  [40, 0, 1, SPRINT | JUMP, 3, 'downed crawl'],
  [40, 0, 1, SPRINT, 0, 'revived sprint'],
]
const loadLines = [startLine]
const loadTags = []
for (const [ticks, mx, my, mask, load, tag] of loadSegs) {
  for (let i = 0; i < ticks; i++) {
    loadLines.push(JSON.stringify({ input: { move_x: mx, move_y: my, look, action_mask: mask, load } }))
    loadTags.push(tag)
  }
}
const loadScript = path.join(tmpdir(), `sa-t20-load-${process.pid}.jsonl`)
writeFileSync(loadScript, loadLines.join('\n') + '\n')
const loadGo = compare('the load scenario', loadScript)
rmSync(loadScript, { force: true })
const lEnd = (tag) => speed(loadGo[loadTags.lastIndexOf(tag)])
const lMax = (tag) => Math.max(...loadGo.filter((_, i) => loadTags[i] === tag).map(speed))
check('load scenario: over capacity ignores sprint, walks at 0.75 (3.375 m/s)', Math.abs(lEnd('over sprint') - 3.375) < 0.01 && lMax('over sprint') < 4.51,
  `${lEnd('over sprint').toFixed(4)} m/s`)
check('load scenario: pinned comes to rest', lEnd('pinned') < 0.05, `${lEnd('pinned').toFixed(4)} m/s`)
check('load scenario: free again sprints', lEnd('free sprint') > 7.0, `${lEnd('free sprint').toFixed(4)} m/s`)
check('load scenario: downed crawls at 0.8 m/s with sprint + jump held (both sims, diffed above)', Math.abs(lEnd('downed crawl') - 0.8) < 0.01,
  `${lEnd('downed crawl').toFixed(4)} m/s`)
check('load scenario: revived sprints again', lEnd('revived sprint') > 7.0, `${lEnd('revived sprint').toFixed(4)} m/s`)

// The terrain field both sims ran on. If this drifts, the diff above is
// comparing two different worlds and its agreement means nothing.
const world = JSON.parse(readFileSync(path.join(root, WORLD), 'utf8'))
check('both sims ran on the captured wire field', world.radii.length === 6 * 65 * 65,
  `sha256_16 ${world.meta?.sha256_16}, ${world.radii.length} radii`)

const bad = checks.filter(([, ok]) => !ok).length
console.log(`\nOVERALL: ${bad ? `FAIL (${bad}/${checks.length})` : `PASS (${checks.length} checks)`}`)
process.exit(bad ? 1 : 0)
