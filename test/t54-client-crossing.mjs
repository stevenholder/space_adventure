#!/usr/bin/env node
/**
 * The real game client flies from Haven to open space and back, headless,
 * through a gateway and two sector hosts (docs/SERVER-MESH.md). Then it signs
 * in out there, sees a planet whose terrain it was never sent, and flies in.
 * Then it docks at the station, walks, quits, comes back there and flies home.
 * t53 is the same over the bare wire.
 *
 *   GODOT=<the editor> make harness-mesh ARGS="--gateway t54"
 *   make mesh-up; make mesh-forward &  GODOT=… SA_PORT=18300 node test/t54-client-crossing.mjs
 *
 * SHOTS=<dir>: with a display, and a picture at each stage. The client must be
 * built (`make godot-build`). PART=a, b or c: only the flight, the
 * sign-in out there, or the station.
 */
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const godot = process.env.GODOT
if (!godot) { console.log('FAIL set GODOT to the editor (client/godot-cli where)\nOVERALL: FAIL'); process.exit(1) }
const url = `ws://127.0.0.1:${process.env.SA_PORT ?? 18300}/ws`
const run = Date.now()
const project = fileURLToPath(new URL('../client/godot', import.meta.url))
let fails = 0
const check = (name, ok, detail = '') => { if (!ok) fails++; console.log(`${ok ? 'PASS' : 'FAIL'} ${name}  ${detail}`) }

const play = (token, ...flags) => new Promise((done) => {
  const shots = process.env.SHOTS
  const p = spawn(godot, [...(shots ? ['--resolution', '1280x720'] : ['--headless']), '--path', project, '--', '-serverUrl', url, '-token', token,
    '-rigName', token, '-mesh', '-quitAfter', '280', ...flags, ...(shots ? ['-rigTravelShots', shots] : [])], { stdio: ['ignore', 'pipe', 'pipe'] })
  let out = ''
  p.stdout.on('data', (d) => { out += d }); p.stderr.on('data', (d) => { out += d })
  p.on('exit', (code, signal) => {
    if (signal) console.log(`  ended by ${signal}\n${out.slice(-2500)}`)
    const travel = out.split('\n').filter((l) => /travel:|unhandled|malformed|SCRIPT ERROR/.test(l))
    console.log(travel.map((l) => '  ' + l).join('\n'))
    done({ code, out, num: (re) => Number(out.match(re)?.[1] ?? NaN) })
  })
})

// A ship at full speed flies 4 m in a tick, and is drawn a tick late after a
// long frame: two of them is no jump, a freeze or a wrong place is far more.
const smooth = (r, way) => {
  const [, jump, frame] = r.out.match(new RegExp(`${way}: jump ([\\d.-]+) m, worst frame (\\d+)`)) ?? []
  check(`${way}: the drawn ship does not jump`, jump < 8, `${jump} m beyond its speed`)
  check(`${way}: no frame stands still`, frame < 200, `the longest ${frame} ms`)
}

const part = process.env.PART ?? 'abc'

if (part.includes('a')) {
  const r = await play(`t54-a-${run}`, '-rigTravel', '3')
  check('out and back', r.code === 0 && r.out.includes('travel: PASS'), `exit ${r.code}`)
  check('nothing went wrong on the way', !/unhandled|malformed|not supported/.test(r.out))
  check('one connection', (r.out.match(/world ready/g) ?? []).length === 1)
  smooth(r, 'out')
  smooth(r, 'back')
  const sight = r.out.match(/travel: in sight: (.*?)\r?\n/)?.[1]
  check('space is empty but for the station\'s loaner', sight?.replace('ship.shuttle ferry, ', '') === 'self, ship.v1 loaner, ship.v1 ours', sight) // the shuttle comes and goes by its timetable
  check('Haven has its people again', r.num(/(\d+) views, terrain/) > 10, `${r.num(/(\d+) views, terrain/)} views`)
}

// Another pilot: the first one's ship hangs in the air over Haven.
async function signIn () {
  const token = `t54-b-${run}`
  let r = await play(token, '-rigTravel', '2', '-rigTravelStay')
  check('out, and quit there', r.code === 0 && r.out.includes('PASS out'), `exit ${r.code}`)
  r = await play(token, '-rigTravel', '1')
  check('a sign-in in space, and home', r.code === 0 && r.out.includes('travel: PASS'), `exit ${r.code}`)
  check('the planet got its terrain on the way', r.out.includes('terrain there'))
  smooth(r, 'back')
}

// Dock, step out, quit there; come back on foot, and fly home.
async function station () {
  const token = `t54-c-${run}`
  let r = await play(token, '-rigTravel', '1', '-rigStation')
  check('docked at the station, and walked there', r.code === 0 && r.out.includes('PASS docked'), `exit ${r.code}`)
  const [, x, z] = r.out.match(/stands at ([\d.-]+) ([\d.-]+)/) ?? []
  r = await play(token, '-rigTravel', '1')
  const [, x2, z2, ships] = r.out.match(/on foot at ([\d.-]+) ([\d.-]+), (\d+) ship/) ?? []
  check('back on the deck where it stood', Math.hypot(x - x2, z - z2) < 2, `${x} ${z}, now ${x2} ${z2}`)
  check('with a ship to leave in', ships >= 1, `${ships}`)
  check('and home from there', r.code === 0 && r.out.includes('travel: PASS'), `exit ${r.code}`)
}

// Side by side, the second once the first has taken off.
await Promise.all([part.includes('b') && signIn(),
  part.includes('c') && new Promise((r) => setTimeout(r, part.includes('b') ? 25000 : 0)).then(station)])
console.log(`OVERALL: ${fails ? 'FAIL' : 'PASS'}`)
process.exit(fails ? 1 : 0)
