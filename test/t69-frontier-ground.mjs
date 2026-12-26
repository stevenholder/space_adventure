#!/usr/bin/env node
/**
 * The Contested Frontier's ground (docs/FRONTIER.md "The world file"): the game,
 * from the file it downloads, steps a body to where the server has it. Walks in
 * the woods, up a mountain, over a river bank, along a road, across an edge of the
 * terrain's cube and through a town, each through both sims, tick by tick. The bar
 * is t20's.
 *
 * Run: node test/t69-frontier-ground.mjs
 */
import { execFile, execFileSync } from 'node:child_process'
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { promisify } from 'node:util'

const run = promisify(execFile)

const root = path.dirname(path.dirname(fileURLToPath(import.meta.url)))
const tmp = mkdtempSync(path.join(tmpdir(), 'sa-t69-'))
let failed = 0
const check = (name, ok, detail = '') => {
  if (!ok) failed++
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`)
}
const D = Math.PI / 180
const dirOf = (lon, lat) => [Math.cos(lat * D) * Math.sin(lon * D), Math.cos(lat * D) * Math.cos(lon * D), Math.sin(lat * D)]
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2])

try {
  const server = path.join(tmp, 'server'), pack = path.join(tmp, 'frontier.pack')
  execFileSync('go', ['build', '-o', server, './cmd/server'], { cwd: path.join(root, 'server') })
  execFileSync('dotnet', ['build', 'client/simdump', '--nologo', '-v', 'q'], { cwd: root })

  // Where to walk: longitude, latitude, the way to go in degrees from north, ticks.
  const walks = {
    'a wood': [-110, 12, 40, 500],
    'a mountain': [30, 48, 10, 700],
    'a river': [-13.5, 10, 90, 500],
    'the lake at Stillwater': [60.6, 3.2, 270, 400],
    'a road': [10, 0, 90, 300],
    'an edge of the cube': [44.8, 10, 90, 400],
    'a town': [0.6, 0.6, 225, 500],
  }
  const high = execFileSync(server, ['pack', '-out', pack, '-at', Object.values(walks).map((w) => w.slice(0, 2).join()).join(' ')], { stdio: ['ignore', 'pipe', 'inherit'] })
    .toString().trim().split('\n').map(Number)
  const parse = (b) => b.toString().split('\n').filter(Boolean).map((l) => JSON.parse(l))
  await Promise.all(Object.entries(walks).map(async ([name, [lon, lat, course, ticks]], at0) => {
    const up = dirOf(lon, lat), a = lon * D, b = lat * D, c = course * D
    const east = [Math.cos(a), -Math.sin(a), 0], north = [-Math.sin(b) * Math.sin(a), -Math.sin(b) * Math.cos(a), Math.cos(b)]
    const ahead = east.map((e, i) => e * Math.sin(c) + north[i] * Math.cos(c))
    const side = [up[1] * ahead[2] - up[2] * ahead[1], up[2] * ahead[0] - up[0] * ahead[2], up[0] * ahead[1] - up[1] * ahead[0]]
    const lines = [{ state: { pos: up.map((v) => v * high[at0]), vel: [0, 0, 0], grounded: true, facing: ahead } }]
    for (let i = 0; i < ticks; i++) {
      const t = 0.5 * Math.sin(i / 37)
      lines.push({ input: { move_x: i % 160 > 130 ? 0.5 : 0, move_y: 1, look: ahead.map((v, k) => v * Math.cos(t) + side[k] * Math.sin(t)), action_mask: 1 | (i % 90 === 60 ? 2 : 0) } })
    }
    const script = path.join(tmp, `walk${at0}.jsonl`)
    writeFileSync(script, lines.map((l) => JSON.stringify(l)).join('\n') + '\n')
    const [a1, b1] = await Promise.all([
      run(server, ['dump', '-world', 'conflict', '-inputs', script], { maxBuffer: 1 << 28 }),
      run('dotnet', ['run', '--no-build', '--project', 'client/simdump', '--', '--dump', script, '--world', pack], { cwd: root, maxBuffer: 1 << 28 }),
    ])
    const go = parse(a1.stdout), cs = parse(b1.stdout), walked = dist(go[0].pos, go.at(-1).pos)
    let far = 0, at = -1, other = 0
    go.forEach((g, i) => {
      const d = cs[i] ? dist(g.pos, cs[i].pos) : Infinity
      if (d > far) { far = d; at = i }
      if (cs[i] && (g.grounded !== cs[i].grounded || g.move !== cs[i].move)) other++
    })
    check(`${name}: the same ${ticks} ticks`, go.length === ticks && cs.length === ticks && far <= 1e-10 && other === 0 && walked > 15,
      `at most ${far.toExponential(2)} m apart${at >= 0 ? ` at tick ${at}` : ''}, ${other} other states; ${walked.toFixed(0)} m walked`)
  }))
} finally {
  rmSync(tmp, { recursive: true, force: true })
}
console.log(failed ? `${failed} FAILED` : 'OVERALL: PASS')
process.exit(failed ? 1 : 0)
