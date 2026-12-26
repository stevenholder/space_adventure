#!/usr/bin/env node
/**
 * The Contested Frontier's ground (docs/FRONTIER.md "The world file"): the game,
 * from the file it downloads, steps a body to where the server has it. Walks in
 * the woods, up a mountain, over a river bank, along a road, across an edge of the
 * terrain's cube and through a town, each through both sims, tick by tick. The bar
 * is t20's. Then its water ("Water"): a body wades, swims, falls in and gets out
 * over the bank; wheels stop at the shore and reverse out, float after a fall and
 * get to the nearer side only; a ship floats and has not landed.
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
// The turn whose columns are right, up and ahead (x, y, z, w); of the four forms the one that is not near 0.
const quatOf = (x, y, z) => {
  const t = x[0] + y[1] + z[2]
  let q
  if (t > 0) q = [y[2] - z[1], z[0] - x[2], x[1] - y[0], 1 + t]
  else if (x[0] > y[1] && x[0] > z[2]) q = [1 + x[0] - y[1] - z[2], y[0] + x[1], z[0] + x[2], y[2] - z[1]]
  else if (y[1] > z[2]) q = [y[0] + x[1], 1 + y[1] - x[0] - z[2], z[1] + y[2], z[0] - x[2]]
  else q = [z[0] + x[2], z[1] + y[2], 1 + z[2] - x[0] - y[1], x[1] - y[0]]
  const l = Math.hypot(...q)
  return q.map((v) => v / l)
}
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

  // Its water. from: longitude, latitude, the way to go; a leg is ticks and what is
  // held in them; want looks at what the server's sim made of it.
  const legs = (...l) => l.flatMap(([n, input]) => Array(n).fill(input))
  const wet = (rows) => rows.map((r) => r.water ?? 0)
  const speed = (r) => Math.hypot(...r.vel)
  const deepest = (rows) => rows.reduce((m, r) => Math.max(m, r.water ?? 0), 0)
  const dryAfter = (rows, i) => rows[i].water > 0.5 && rows.slice(i).some((r) => !r.water && r.grounded)
  const walk = (x) => ({ move_x: 0, move_y: 1, action_mask: 0, ...x })
  const drive = (throttle, steer = 0) => ({ throttle, steer })
  const fly = (lift, x) => ({ thrust: 0, roll: 0, yaw_rate: 0, pitch_rate: 0, boost: false, lift, ...x })
  const SHORE = [52.3, 19.3, 90], BAY = [-162.2, -14.7, 180], STEEP = [69.2, -14.7, 180]
  // How a swim is right: at 2 m/s, with the feet no deeper than 1.5 m.
  const swims = (rows) => {
    const s = rows.filter((r, i) => i > 20 && [0, 5, 10, 15, 20].every((k) => (rows[i - k].water ?? 0) > 1.0001 && rows[i - k].move === 0))
    return s.length > 60 && deepest(rows) < 1.5001 && s.every((r) => speed(r) < 2.05)
  }
  const water = {
    'a shore at a run, a swim and back over the bank': { kind: 'dump', from: SHORE, legs: legs([250, walk({ action_mask: 1 })], [450, walk({ back: true })]),
      want: (r) => swims(r) && wet(r).at(-1) === 0 && r.at(-1).grounded },
    'wading slows': { kind: 'dump', from: SHORE, legs: legs([200, walk()]),
      want: (r) => { const w = r.filter((x, i) => i > 9 && r[i - 1].water > 0.05 && r[i - 1].water < 0.98 && x.water > 0.05 && x.grounded)
        return w.length > 10 && w.every((x) => speed(x) <= 4.5 * (1 - 0.5 * (x.water - 0.1)) + 0.05) } },
    'a bay from side to side': { kind: 'dump', from: BAY, legs: legs([1300, walk({ action_mask: 1 })]),
      want: (r) => swims(r) && wet(r).at(-1) === 0 },
    'jump, roll, crouch and aim in deep water': { kind: 'dump', from: SHORE, legs: legs([260, walk()], [40, walk({ action_mask: 2 })], [40, walk({ action_mask: 0x80 })], [40, walk({ action_mask: 0x40 })], [40, walk({ action_mask: 0x49 })], [40, walk({ load: 3 })]),
      want: (r) => swims(r) && r.slice(260).every((x) => x.move === 0 && x.water > 1.4) && Math.abs(speed(r.at(-1)) - 0.8) < 0.01 },
    'a fall into deep water': { kind: 'dump', from: [...BAY.slice(0, 2), 0], ahead: 45, height: 25, legs: legs([200, walk()]), course: 180,
      want: (r) => deepest(r) < 1.5001 && Math.abs(r[120].water - 1.5) < 0.01 },
    'a rover at the shore, and out again': { kind: 'drive', from: SHORE, legs: legs([200, drive(1)], [300, drive(-1)]),
      want: (r) => deepest(r) <= 1.0001 && deepest(r) > 0.8 && speed(r[199]) < 0.6 && dryAfter(r, 200) },
    'a truck at the shore, and out again': { kind: 'drive', vehicle: 'vehicle.truck.neutral', from: SHORE, legs: legs([250, drive(1)], [400, drive(-1)]),
      want: (r) => deepest(r) <= 1.0001 && deepest(r) > 0.8 && speed(r[249]) < 0.6 && dryAfter(r, 250) },
    'a rover over a steep bank, and out again': { kind: 'drive', from: STEEP, legs: legs([120, drive(1)], [500, drive(-1)]),
      want: (r) => deepest(r) <= 1.0001 && deepest(r) > 0.9 && dryAfter(r, 120) },
    'a rover that fell in gets to the nearer side': { kind: 'drive', from: BAY, ahead: 30, height: 12, legs: legs([200, drive(1)], [500, drive(-1)]),
      want: (r) => deepest(r) <= 1.0001 && wet(r)[199] > 0.99 && speed(r[199]) < 0.3 && dryAfter(r, 200) },
    'a ship on deep water': { kind: 'flight', from: BAY, ahead: 45, height: 12, legs: legs([200, fly(-0.3)], [60, fly(0, { off: true })], [60, fly(1)]),
      want: (r) => deepest(r) <= 1.0001 && deepest(r) > 0.99 && r.every((x) => !x.grounded) && !r.at(-1).water },
  }
  const start = (w) => { // the point, the way ahead and to the right of it
    const [lon, lat, course] = w.from
    const up = dirOf(lon, lat), a = lon * D, b = lat * D, c = (w.course ?? course) * D
    const east = [Math.cos(a), -Math.sin(a), 0], north = [-Math.sin(b) * Math.sin(a), -Math.sin(b) * Math.cos(a), Math.cos(b)]
    const ahead = east.map((e, i) => e * Math.sin(c) + north[i] * Math.cos(c))
    const to = up.map((v, i) => v + ahead[i] * (w.ahead ?? 0) / 5000), l = Math.hypot(...to)
    return { up: to.map((v) => v / l), ahead }
  }
  const at = Object.values(water).map((w) => start(w).up).map((u) => `${Math.atan2(u[0], u[1]) / D},${Math.asin(u[2]) / D}`)
  const ground = execFileSync(server, ['pack', '-out', pack, '-at', at.join(' ')], { stdio: ['ignore', 'pipe', 'inherit'] }).toString().trim().split('\n').map(Number)
  const jobs = Object.entries(water).map(([name, w], n) => async () => {
    const { up, ahead } = start(w), pos = up.map((v) => v * (ground[n] + (w.height ?? 0)))
    const right = [ahead[1] * up[2] - ahead[2] * up[1], ahead[2] * up[0] - ahead[0] * up[2], ahead[0] * up[1] - ahead[1] * up[0]]
    let head
    if (w.kind === 'dump') head = [{ state: { pos, vel: [0, 0, 0], grounded: !w.height, facing: ahead } }]
    else if (w.kind === 'drive') head = [{ course: { vehicle: w.vehicle ?? 'vehicle.rover', colliders: [] } }, { start: { dir: up, facing: ahead, height: w.height ?? 0 } }]
    else head = [{ state: { pos, vel: [0, 0, 0], quat: quatOf(right.map((v) => -v), up, ahead) } }]
    const lines = [...head, ...w.legs.map(({ back, ...input }) => ({ input: w.kind === 'dump' ? { ...input, look: ahead.map((v) => (back ? -v : v)) } : input }))]
    const script = path.join(tmp, `water${n}.jsonl`)
    writeFileSync(script, lines.map((l) => JSON.stringify(l)).join('\n') + '\n')
    const [a1, b1] = await Promise.all([
      run(server, [w.kind, '-world', 'frontier', '-inputs', script], { maxBuffer: 1 << 28 }),
      run('dotnet', ['run', '--no-build', '--project', 'client/simdump', '--', `--${w.kind}`, script, '--world', pack, '--system', 'server/data/frontier/system.json'], { cwd: root, maxBuffer: 1 << 28 }),
    ])
    const go = parse(a1.stdout), cs = parse(b1.stdout)
    let far = 0, other = 0
    go.forEach((g, i) => {
      far = Math.max(far, cs[i] ? dist(g.pos, cs[i].pos) : Infinity)
      if (cs[i] && (g.grounded !== cs[i].grounded || g.move !== cs[i].move || Math.abs((g.water ?? 0) - (cs[i].water ?? 0)) > 1e-9)) other++
    })
    check(`water, ${name}: the same ${w.legs.length} ticks`, go.length === w.legs.length && cs.length === go.length && far <= 1e-9 && other === 0,
      `at most ${far.toExponential(2)} m apart, ${other} other states`)
    check(`water, ${name}: as the rules say`, w.want(go), `${deepest(go).toFixed(2)} m under at most, ${wet(go).at(-1).toFixed(2)} at the end, ${speed(go.at(-1)).toFixed(2)} m/s`)
  })
  await Promise.all([0, 1, 2].map(async () => { while (jobs.length) await jobs.shift()() })) // three at a time
} finally {
  rmSync(tmp, { recursive: true, force: true })
}
console.log(failed ? `${failed} FAILED` : 'OVERALL: PASS')
process.exit(failed ? 1 : 0)
