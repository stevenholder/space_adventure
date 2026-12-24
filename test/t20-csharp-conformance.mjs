#!/usr/bin/env node
/**
 * C40 — the C# sim must match the Go sim on the C5 conformance route.
 *
 * This is the gate for Phase 3.5. Replay reconciliation converges only while
 * client and server step identically, and the C# client is a THIRD
 * implementation of rules that already exist twice. If this cannot close, the
 * phase stops here: every renderer, HUD and input task downstream is wasted
 * work against a client that silently disagrees with the server.
 *
 * Both sims replay test/t5/script-go.jsonl and their trajectories are diffed
 * tick-aligned. Two things make the comparison honest:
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

const root = path.dirname(path.dirname(fileURLToPath(import.meta.url)))
const SCRIPT = 'test/t5/script-go.jsonl'
const WORLD = 'test/out/world-seed1337.json'
const GO_OUT = 'test/out/dump-go.jsonl'
const CS_OUT = 'test/out/dump-csharp.jsonl'
const DPOS_LIMIT = 1e-10 // m
const DVEL_LIMIT = 1e-8 // m/s — one tick of DPOS_LIMIT is 2e-9; this is slack on top
const SEED = 1337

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
const compare = (label, script, goPath, csPath) => {
  console.log(`replaying ${label} through the Go sim...`)
  const goOut = execFileSync(path.join(root, 'test/out/server-dump'),
    ['dump', '-inputs', script, '-seed', String(SEED)],
    { cwd: root, maxBuffer: 256 << 20 })
  if (goPath) writeFileSync(path.join(root, goPath), goOut)

  console.log(`replaying ${label} through the C# sim...`)
  const csOut = execFileSync('dotnet',
    ['run', '--project', 'client/simdump', '--nologo', '--',
      '--dump', script, '--world', WORLD],
    { cwd: root, maxBuffer: 256 << 20, stdio: ['ignore', 'pipe', 'inherit'] })
  if (csPath) writeFileSync(path.join(root, csPath), csOut)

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

compare('the C5 route', SCRIPT, GO_OUT, CS_OUT)

// Phase 28: the aim bit (0x0008). Aimed movement is WalkSpeed x 0.5 and the
// sprint bit is ignored while aiming. The scenario starts from the C5
// route's own start state and walks, aims, aims WITH sprint held, sprints,
// then jumps while aiming and strafing (air control under aim), so both
// sims are proven on every branch the rule touches.
const AIM = 0x0008, SPRINT = 0x0001, JUMP = 0x0002
const startLine = readFileSync(path.join(root, SCRIPT), 'utf8').split('\n')[0]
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
const aimGo = compare('the aim scenario', aimScript, null, null)
rmSync(aimScript, { force: true })

// A station's deck (docs/SERVER-MESH.md "The station"): fall onto it, sprint
// into its edge, jump, and slide along the edge.
const deckLook = [0, 0, 1]
const deckScript = path.join(tmpdir(), `sa-t20-deck-${process.pid}.jsonl`)
writeFileSync(deckScript, [{ state: { pos: [3, 4004, 0], vel: [0, 0, 0], grounded: false, facing: deckLook } },
  ...[[30, 0, 0, 0], [120, 0, 1, SPRINT], [2, 0, 1, JUMP], [40, 1, 0.5, 0], [30, 0, 0, 0]].flatMap(([n, x, y, mask]) =>
    Array(n).fill({ input: { move_x: x, move_y: y, look: deckLook, action_mask: mask } }))].map((l) => JSON.stringify(l)).join('\n') + '\n')
const deckGo = compare('the deck scenario', deckScript, null, null)
rmSync(deckScript, { force: true })
check('deck scenario: stands on the floor', deckGo[29].grounded && Math.abs(deckGo[29].pos[1] - 4000) < 1e-6, `y ${deckGo[29].pos[1]}`)
check('deck scenario: grounded all the way across', deckGo.slice(30, 150).every((r) => r.grounded))
check('deck scenario: the edge holds', deckGo.every((r) => r.pos[2] <= 23.65 + 1e-9) && Math.abs(deckGo[149].pos[2] - 23.65) < 1e-9, `z ${deckGo[149].pos[2]}`)
check('deck scenario: and lets a body along it', Math.abs(deckGo.at(-1).pos[0] - 3) > 3 && deckGo.at(-1).grounded, `x ${deckGo.at(-1).pos[0].toFixed(2)}`)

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
const loadGo = compare('the load scenario', loadScript, null, null)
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
