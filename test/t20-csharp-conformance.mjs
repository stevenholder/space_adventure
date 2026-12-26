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
 * Both sims replay the same input scripts (four walks, then the aim bit, a
 * station's deck, the load, and crouch, slide and roll) and their trajectories are diffed tick-aligned. Two things make the comparison honest:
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
  const moved = go.findIndex((r, i) => i < n && r.move !== cs[i].move)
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
  check(`${label}: the move agrees on every tick`, moved < 0, moved < 0 ? '' : `go ${go[moved].move}, c# ${cs[moved].move} at tick ${moved}`)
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

// From the deck to its wing (x -24 to -16, z 21 to 61): over the seam, along it, against its
// side and to its end.
const wingScript = path.join(tmpdir(), `sa-t20-wing-${process.pid}.jsonl`)
writeFileSync(wingScript, [{ state: { pos: [-19, 4000, 10], vel: [0, 0, 0], grounded: true, facing: deckLook } },
  ...[[60, 0, 1, SPRINT], [60, 1, 1, 0], [90, -1, 0.3, SPRINT], [160, 0, 1, SPRINT], [30, 0, 0, 0], [220, 0, -1, 0]].flatMap(([n, x, y, mask]) =>
    Array(n).fill({ input: { move_x: x, move_y: y, look: deckLook, action_mask: mask } }))].map((l) => JSON.stringify(l)).join('\n') + '\n')
const wingGo = compare('the wing scenario', wingScript)
rmSync(wingScript, { force: true })
const wingX = wingGo.map((r) => r.pos[0]), wingZ = wingGo.map((r) => r.pos[2])
check('wing scenario: grounded all the way, on one floor', wingGo.every((r) => r.grounded && Math.abs(r.pos[1] - 4000) < 1e-6))
check('wing scenario: it goes over the seam and to the end', Math.abs(Math.max(...wingZ) - 60.65) < 1e-9, `z ${Math.max(...wingZ)}`)
check('wing scenario: both sides hold beyond the deck', wingGo.every((r) => r.pos[2] < 23.65 || r.pos[0] > -23.65 - 1e-9 && r.pos[0] < -16.35 + 1e-9) &&
  wingGo.some((r) => Math.abs(r.pos[0] + 23.65) < 1e-9) && wingGo.some((r) => Math.abs(r.pos[0] + 16.35) < 1e-9), `x ${Math.min(...wingX)} to ${Math.max(...wingX)}`)
check('wing scenario: and back', wingZ.at(-1) < 45, `z ${wingZ.at(-1)}`)

// Far out on a deck the line from the planet's centre leans, here by 2.7 degrees, so who walks outwards
// level with the deck goes up by it. From the head of a flight one steps on to the floor all the same.
const flight = 35 * Math.PI / 180, head = [190, 4003]
const upFlight = (back, over = 0) => [head[0] - back * Math.cos(flight) - over * Math.sin(flight), head[1] - back * Math.sin(flight) + over * Math.cos(flight), 0]
const storey = { colliders: [
  { kind: 0, center: [198, head[1] - 0.15, 0], quat: [0, 0, 0, 1], half: [8, 0.15, 3] },
  { kind: 2, center: upFlight(1.8, -0.12), quat: [0, 0, Math.sin(flight / 2), Math.cos(flight / 2)], half: [1.8, 0.12, 0.8] }] }
const farScript = path.join(tmpdir(), `sa-t20-far-${process.pid}.jsonl`)
writeFileSync(farScript, [{ state: { pos: upFlight(3.2), vel: [0, 0, 0], grounded: true, facing: [1, 0, 0] } }, storey,
  ...[[60, 0, 1, 0], [1, 0, 1, JUMP], [40, 0, 1, 0], [30, 0, 0, 0]].flatMap(([n, x, y, mask]) =>
    Array(n).fill({ input: { move_x: x, move_y: y, look: [1, 0, 0], action_mask: mask } }))].map((l) => JSON.stringify(l)).join('\n') + '\n')
const farGo = compare('the far flight scenario', farScript)
rmSync(farScript, { force: true })
const upstairs = farGo.slice(0, 60).filter((r) => r.pos[0] > head[0] + 0.3)
check('far flight scenario: the floor at its head carries who comes up', upstairs.length > 20 && upstairs.every((r) => r.grounded && Math.abs(r.pos[1] - head[1]) < 1e-4),
  `y ${Math.min(...upstairs.map((r) => r.pos[1]))} to ${Math.max(...upstairs.map((r) => r.pos[1]))} over ${upstairs.length} ticks`)
check('far flight scenario: and a jump leaves it', farGo.slice(60, 75).some((r) => r.pos[1] > head[1] + 0.4))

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
  // docs/MOVES.md: dragging somebody (4) walks at 1.6 m/s.
  [40, 0, -1, SPRINT | JUMP, 4, 'drag'],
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
check('load scenario: dragging somebody walks at 1.6 m/s with sprint + jump held', Math.abs(lEnd('drag') - 1.6) < 0.01,
  `${lEnd('drag').toFixed(4)} m/s`)
check('load scenario: revived sprints again', lEnd('revived sprint') > 7.0, `${lEnd('revived sprint').toFixed(4)} m/s`)

// Crouch, slide and roll (docs/MOVES.md). A scene is a start, what stands in the
// way, and segments of [ticks, move_x, move_y, mask, load]; `at` gives the ticks
// of a segment.
const CROUCH = 0x0040, ROLL = 0x0080, [NONE, CROUCHED, SLIDE, ROLLING, CLIMB] = [0, 1, 2, 3, 4]
const startAt = JSON.parse(startLine)
const up0 = norm3(startAt.state.pos), right0 = [look[1] * up0[2] - look[2] * up0[1], look[2] * up0[0] - look[0] * up0[2], look[0] * up0[1] - look[1] * up0[0]]
const off = (ahead, over, side = 0) => startAt.state.pos.map((c, i) => c + look[i] * ahead + up0[i] * over + right0[i] * side)
const block = (kind, ahead, top, half) => ({ colliders: [{ kind, center: off(ahead, top - half[1]), half, quat: [0, 0, 0, 1] }] }) // the start is at +y, looking along +x
const scene = (name, segs, { start = startAt, things = [] } = {}) => {
  const f = script(name.replace(/ /g, '-'), [start, ...things,
    ...segs.flatMap(([n, x, y, mask, load = 0, face = look]) => Array(n).fill({ input: { move_x: x, move_y: y, look: face, action_mask: mask, load } }))])
  const go = compare(name, f)
  rmSync(f, { force: true })
  const from = segs.map((_, i) => segs.slice(0, i).reduce((s, q) => s + q[0], 0))
  return { go, at: (i) => go.slice(from[i], from[i] + segs[i][0]) }
}
const over = (r) => { const u = norm3(r.pos), k = r.vel[0] * u[0] + r.vel[1] * u[1] + r.vel[2] * u[2]; return Math.hypot(...r.vel.map((c, i) => c - k * u[i])) }
const count = (rows, move) => rows.filter((r) => r.move === move).length
{
  const s = scene('crouching', [[30, 0, 1, CROUCH], [30, 0, 1, CROUCH | AIM], [30, 0, 1, CROUCH | SPRINT], [30, 0.7, 0.7, CROUCH, 1],
    [2, 0, 1, CROUCH | JUMP], [30, 0, 1, CROUCH], [30, 0, 1, 0], [10, 0, 1, CROUCH, 2], [10, 0, 1, CROUCH, 3]])
  const end = (i) => over(s.at(i).at(-1))
  check('crouching: 2.0 m/s, 1.5 aiming, no sprint, 1.5 over weight', [2, 1.5, 2, 1.5].every((v, i) => Math.abs(end(i) - v) < 0.01), [0, 1, 2, 3].map((i) => end(i).toFixed(3)).join(' '))
  check('crouching: a jump stands up, the landing crouches again', s.at(4)[0].move === NONE && !s.at(5)[0].grounded && s.at(5)[0].move === NONE && s.at(5).at(-1).move === CROUCHED)
  check('crouching: let go stands up at once', s.at(6)[0].move === NONE && Math.abs(end(6) - 4.5) < 0.01)
  check('crouching: not while pinned or downed', count(s.at(7), NONE) === 10 && count(s.at(8), NONE) === 10)
}
{
  const s = scene('sliding', [[30, 0, 1, SPRINT], [60, 0, 1, SPRINT | CROUCH], [30, 0, 1, SPRINT], [6, 1, 0, SPRINT | CROUCH], [2, 0, 1, SPRINT | JUMP | CROUCH], [30, 0, 1, SPRINT], [30, 0, 1, 0], [10, 0, 1, CROUCH]])
  const run = s.at(1).filter((r) => r.move === SLIDE)
  check('sliding: 18 ticks from 8 to 3 m/s, then crouched', run.length === 18 && Math.abs(over(run[0]) - 8) < 1e-6 && Math.abs(over(run[17]) - 3) < 1e-6 && count(s.at(1), CROUCHED) === 42, `${run.length} ticks, ${over(run[0]).toFixed(2)} to ${over(run.at(-1)).toFixed(2)} m/s`)
  check('sliding: the keys do not steer it', count(s.at(3), SLIDE) === 6 && Math.abs(over(s.at(3)[5]) - (8 - 5 * 5 / 17)) < 1e-6)
  check('sliding: a jump ends it and jumps', s.at(4)[0].move === NONE && !s.at(4)[1].grounded && over(s.at(4)[0]) > 5)
  check('sliding: a walk does not start one', count(s.at(7), CROUCHED) === 10)
}
{
  const s = scene('sliding into a wall', [[30, 0, 1, SPRINT], [30, 0, 1, SPRINT | CROUCH]], { things: [block(0, 13, 2, [0.5, 2, 4])] })
  const hit = s.at(1).findIndex((r) => r.move !== SLIDE)
  check('sliding into a wall: it stops there', hit > 0 && hit < 18 && s.at(1).every((r) => dist(r.pos, startAt.state.pos) < 12.3), `after ${hit} ticks`)
}
{
  const high = 1.5, start = { state: { ...startAt.state, pos: off(0, high) } }
  const s = scene('sliding off a ledge', [[14, 0, 1, SPRINT], [60, 0, 1, SPRINT | CROUCH]], { start, things: [block(2, 2, high, [6, 0.2, 3])] })
  const air = s.go.findIndex((r) => !r.grounded)
  check('sliding off a ledge: it ends in the air, and the body lands crouched', s.go[13].grounded && s.go[air].move === SLIDE && s.go[air + 1].move === NONE && s.go.at(-1).grounded && s.go.at(-1).move === CROUCHED, `off it at tick ${air}`)
}
{
  const s = scene('rolling', [[1, 0, 0, ROLL], [15, 0, 0, 0], [1, 0, 1, ROLL], [20, 0, 1, SPRINT], [1, 1, 0, ROLL], [4, -1, 0, JUMP], [40, 0, 1, 0],
    [1, 0, 1, ROLL, 1], [5, 0, 1, 0, 1], [1, 0, -1, ROLL], [5, 0, -1, 0], [5, 0, -1, 0, 3], [40, 0, 0, 0], [50, 0, 1, ROLL | CROUCH]])
  const roll = [...s.at(0), ...s.at(1)].filter((r) => r.move === ROLLING)
  check('rolling: from a stand, 14 ticks at 6.5 m/s along the facing', roll.length === 14 && roll.every((r) => Math.abs(over(r) - 6.5) < 1e-6), `${dist(startAt.state.pos, roll.at(-1).pos).toFixed(2)} m`)
  check('rolling: not while waiting', s.at(2)[0].move === NONE && count(s.at(3), ROLLING) === 0)
  const [a, b] = [s.at(4)[0], s.at(5).at(-1)]
  check('rolling: to the side, and neither keys nor a jump change it', a.move === ROLLING && b.move === ROLLING && b.grounded && Math.abs(over(b) - 6.5) < 1e-6)
  check('rolling: not over weight', s.at(7)[0].move === NONE)
  check('rolling: going down ends it', s.at(10).at(-1).move === ROLLING && s.at(11)[0].move === NONE)
  check('rolling: held with crouch, it rolls, waits crouched and rolls again', count(s.at(13), ROLLING) > 14 && count(s.at(13), CROUCHED) >= 19)
}
{
  let hill = null
  for (let la = 0; la <= 80 && !hill; la += 0.25) {
    for (let lo = -180; lo < 180 && !hill; lo += 0.25) {
      const a = la * Math.PI / 180, b = lo * Math.PI / 180, d = [Math.cos(a) * Math.cos(b), Math.sin(a), Math.cos(a) * Math.sin(b)]
      const deg = slopeDeg(field, d, 2 * Math.PI / 180)
      if (deg > 25 && deg < 35) hill = d
    }
  }
  const start = stand(hill, downhillTangent(field, hill).map((c) => -c)), face = start.state.facing
  const s = scene('rolling uphill and sliding down', [[1, 0, 1, ROLL, 0, face], [40, 0, 0, 0, 0, face], [20, 0, 1, SPRINT, 0, face.map((c) => -c)], [30, 0, 1, SPRINT | CROUCH, 0, face.map((c) => -c)]], { start })
  check('rolling uphill and sliding down: both ran', count(s.go, ROLLING) >= 10 && count(s.go, SLIDE) >= 5, `${count(s.go, ROLLING)} and ${count(s.go, SLIDE)} ticks`)
}

// Part 5: climbing, and box tops that carry feet.
{
  const high = (r) => Math.hypot(...r.pos) - Math.hypot(...startAt.state.pos)
  const walkThen = [[30, 0, 1, 0], [1, 0, 1, JUMP], [13, 0, 1, 0], [20, 0, 0, 0]]
  const s = scene('climbing a crate', [...walkThen, [30, 0, 1, 0], [40, 0, 1, 0]], { things: [block(0, 3, 1, [1.5, 0.5, 1])] })
  const up = s.go.filter((r) => r.move === CLIMB)
  const top = s.at(3).at(-1)
  check('climbing a crate: 13 ticks, up and then over', up.length === 13 && high(up[7]) > 0.999 && s.at(1)[0].move === CLIMB && s.at(2).at(-1).move === NONE, `${up.length} ticks, ${high(up[7]).toFixed(3)} m after 8`)
  check('climbing a crate: it stands on the top', top.grounded && Math.abs(high(top) - 1) < 0.01, `${high(top).toFixed(3)} m`)
  check('climbing a crate: it walks over the top and falls off', s.at(4).some((r) => !r.grounded) && s.at(5).at(-1).grounded && Math.abs(high(s.at(5).at(-1))) < 0.05)
  const no = (name, things) => {
    const r = scene(`${name}: no climb`, walkThen, { things })
    check(`${name}: no climb, a jump instead`, count(r.go, CLIMB) === 0 && !r.at(1)[0].grounded)
  }
  no('a high wall', [block(0, 3, 1.5, [1.5, 0.75, 1])])
  no('a low kerb', [block(0, 3, 0.4, [1.5, 0.2, 1])])
  no('something over the crate', [block(0, 3, 1, [1.5, 0.5, 1]), block(0, 3, 2.6, [1.5, 0.5, 1])])
  no('a roof over the body', [block(0, 3, 1, [1.5, 0.5, 1]), block(0, 0, 2.6, [1.5, 0.5, 4])])
  for (const [who, load] of [['downed', 3], ['dragging somebody', 4]]) {
    const r = scene(`${who}: no climb`, [[60, 0, 1, JUMP, load]], { things: [block(0, 2, 0.9, [1.5, 0.45, 1])] })
    check(`${who}: no climb`, count(r.go, CLIMB) === 0 && r.go.every((x) => x.grounded) && Math.abs(high(r.go.at(-1))) < 0.02, `${count(r.go, CLIMB)} ticks of a climb, ${r.go.filter((x) => !x.grounded).length} in the air, ${high(r.go.at(-1)).toFixed(3)} m up`)
  }
  const j = scene('jumping onto a crate', [[1, 0, 1, JUMP], [17, 0, 1, SPRINT], [15, 0, 0, 0]], { things: [block(0, 5.7, 0.7, [4, 0.35, 2])] })
  check('jumping onto a crate: the feet land on its top', j.at(2).slice(5).every((r) => r.grounded && Math.abs(high(r) - 0.7) < 0.02), `${high(j.at(2).at(-1)).toFixed(3)} m`)
  const w = scene('walking over low things', [[60, 0, 1, 0]], { things: [block(0, 2, 0.3, [1.5, 0.15, 0.5]), block(0, 5, 0.1, [1.5, 0.2, 0.8]), block(0, 9, -0.05, [1.5, 0.2, 0.8])] })
  const top2 = Math.max(...w.go.map(high))
  check('walking over low things: through one of 0.3 m, over one of 0.1 m, never under the ground', w.go.every((r) => r.grounded) && top2 > 0.09 && top2 < 0.12, `${top2.toFixed(3)} m at most`)
  // A ramp up to a floor of 1.4 m, as a shuttle has: 1 in 3, its foot 3 m ahead.
  const tilt = Math.atan(1 / 3), mid = [3 + 2.1 + Math.sin(tilt) * 0.5, 0.7 - Math.cos(tilt) * 0.5]
  const ramp = { colliders: [{ kind: 0, center: off(...mid), half: [2.3, 0.5, 1.7], quat: [0, 0, Math.sin(tilt / 2), Math.cos(tilt / 2)] }, block(0, 11.2, 1.4, [4, 0.6, 2.8]).colliders[0]] }
  for (const [how, mask, ticks] of [['walking', 0, 45], ['sprinting', SPRINT, 27], ['crouched', CROUCH, 100]]) {
    const r = scene(`${how} up a ramp`, [[ticks, 0, 1, mask], [10, 0, 0, 0], [ticks + 10, 0, -1, mask], [20, 0, 0, 0]], { things: [ramp] })
    const inside = r.at(1).at(-1)
    check(`${how} up a ramp and down again: on the ground all the way, on the floor at its top`, r.go.every((x) => x.grounded) && Math.abs(high(inside) - 1.4) < 0.05 && Math.abs(high(r.go.at(-1))) < 0.05, `${high(inside).toFixed(3)} m, then ${high(r.go.at(-1)).toFixed(3)} m`)
  }
  const l = scene('climbing ends when pinned', [...walkThen.slice(0, 2), [4, 0, 1, 0], [20, 0, 1, 0, 2]], { things: [block(0, 3, 1, [1.5, 0.5, 1])] })
  check('climbing ends when pinned', count(l.at(2), CLIMB) === 4 && count(l.at(3), CLIMB) === 0 && l.at(3).at(-1).grounded)
}

// The terrain field both sims ran on. If this drifts, the diff above is
// comparing two different worlds and its agreement means nothing.
const world = JSON.parse(readFileSync(path.join(root, WORLD), 'utf8'))
check('both sims ran on the captured wire field', world.radii.length === 6 * 65 * 65,
  `sha256_16 ${world.meta?.sha256_16}, ${world.radii.length} radii`)

const bad = checks.filter(([, ok]) => !ok).length
console.log(`\nOVERALL: ${bad ? `FAIL (${bad}/${checks.length})` : `PASS (${checks.length} checks)`}`)
process.exit(bad ? 1 : 0)
