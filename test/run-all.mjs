#!/usr/bin/env node
/**
 * run-all — the whole harness sweep on fresh servers, never on :18080.
 *
 *   node test/run-all.mjs                 every test in TESTS below
 *   node test/run-all.mjs t14 t43         just those (a prefix: t4 is t4 only)
 *   node test/run-all.mjs --list          the table, nothing run
 *   options: -j N (parallel lanes, default 4), --base PORT (default 18240),
 *            --skip t50,t7 (leave those out)
 *            --mesh: every server is a mesh host (SA_MESH=1) on its own
 *            Postgres database, made with createdb in the container
 *            SA_HARNESS_PG_CONTAINER at SA_HARNESS_PG; without the tests that
 *            need no server or read the SQLite file
 *            --gateway: --mesh, and the players come through a gateway
 *            (server/cmd/gateway) in front of each server; only the tests
 *            whose server this script starts
 *            --world haven|test: every server on that world, whatever the
 *            table says (test: test/world, its README.md)
 *   make harness                          the same, all of it
 *   make harness-mesh                     the same with --mesh and a Postgres
 *
 * Every test gets its own block of 5 ports (base + 5 x lane): the server,
 * the latency proxy, and spares (t45 scans n..n+4, t50 pins n..n+3). A "bare" test gets a
 * server this script starts from a binary it builds out of server/ in this
 * tree — SA_GUESTS=1, the test's SA_START seed, a throwaway SQLite store —
 * and kills by its PID when the test ends. A "self" test starts its own
 * servers from the same binary (SA_SERVER_BIN) on the block's ports. An
 * "offline" test needs no server. Every port-shaped variable a test reads is
 * set explicitly (SA_PORT, SA_SERVER_URL, SA_SITE_URL, SA_PROXY_PORT,
 * SA_TARGET_PORT, T4x_PORT, T50_PORT) because unset, several default to
 * 18080, which is the kind cluster's. The script REFUSES any block that
 * touches 18080, and any port something already answers on.
 *
 * Tests that run `dotnet run --project client/simdump` share one build
 * output, so they run one at a time in their own lane (simdump is built
 * once up front). Logs go to a temp dir printed at the start; one
 * PASS/FAIL line per test (its OVERALL line, check count and wall time);
 * the exit code is non-zero if any test failed.
 *
 * The tests write evidence into test/out/; a sweep leaves those modified.
 * `git checkout test/out` puts the committed evidence back.
 */
import { spawn, spawnSync } from 'node:child_process'
import { createWriteStream, mkdtempSync, writeFileSync } from 'node:fs'
import net from 'node:net'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const KIND_PORT = 18080

// The standard seed (deploy/manifests/10-server.yaml carries the same).
const STD = 'credits=3000,ammo.cell=120,ship.v1=1,weapon.pulse=1,weapon.dmr=1,melee.sword=1,throw.frag=2'

/**
 * name, file, mode (bare | self | offline), start (bare: the SA_START seed;
 * null = none), env (extra), dotnet (uses client/simdump), min (timeout,
 * minutes), args (argv after the file), world (TEST for a test that needs what
 * Haven does not have: raiders, contested ground, wildlife; else Haven).
 */
const TEST = path.join(root, 'test/world')
const TESTS = [
  { name: 't2', file: 't2-two-client.mjs', mode: 'bare', start: STD, min: 3, world: TEST },
  { name: 't3', file: 't3-authority.mjs', mode: 'bare', start: STD, dotnet: true, min: 5 },
  { name: 't4', file: 't4-despawn.mjs', mode: 'bare', start: STD, min: 3 },
  { name: 't6', file: 't6-prediction.mjs', mode: 'bare', start: STD, dotnet: true, min: 5, world: TEST },
  { name: 't7', file: 't7-sustain.mjs', mode: 'bare', start: STD, min: 4, args: ['run'] },
  { name: 't13', file: 't13-collide-parity.mjs', mode: 'offline', dotnet: true, min: 5 },
  { name: 't14', file: 't14-buy-and-shoot.mjs', mode: 'bare', start: STD, min: 3, world: TEST },
  { name: 't15', file: 't15-persistence.mjs', mode: 'bare', start: 'credits=1000', min: 3 },
  { name: 't16', file: 't16-camp-fight.mjs', mode: 'bare', start: STD, min: 5, world: TEST },
  { name: 't17', file: 't17-phase3-qa.mjs', mode: 'bare', start: STD, min: 8, world: TEST },
  { name: 't18', file: 't18-authority-and-lagcomp.mjs', mode: 'bare', start: STD, min: 5, world: TEST },
  { name: 't19', file: 't19-remote-fidelity.mjs', mode: 'bare', start: STD, min: 5 },
  { name: 't20', file: 't20-csharp-conformance.mjs', mode: 'offline', dotnet: true, min: 5 },
  { name: 't21', file: 't21-lagcomp-moving.mjs', mode: 'bare', start: STD, min: 5, world: TEST },
  { name: 't22', file: 't22-csharp-codec.mjs', mode: 'offline', dotnet: true, min: 5 },
  { name: 't23', file: 't23-drive-conformance.mjs', mode: 'offline', dotnet: true, min: 5 },
  { name: 't24', file: 't24-rover.mjs', mode: 'bare', start: STD, min: 6, world: TEST },
  { name: 't25', file: 't25-flight-conformance.mjs', mode: 'offline', dotnet: true, min: 5 },
  { name: 't69', file: 't69-frontier-ground.mjs', mode: 'offline', dotnet: true, min: 7 },
  { name: 't26', file: 't26-flight.mjs', mode: 'bare', start: STD, min: 6, world: TEST },
  { name: 't27', file: 't27-pilot-latency.mjs', mode: 'bare', start: STD, dotnet: true, min: 6 },
  { name: 't28', file: 't28-accounts.mjs', mode: 'bare', start: STD, min: 4 },
  { name: 't28-strict', file: 't28-accounts.mjs', mode: 'bare', start: STD, guests: false, env: { SA_STRICT: '1' }, min: 4 },
  { name: 't29', file: 't29-journey.mjs', mode: 'bare', start: STD, min: 10, world: TEST },
  { name: 't34', file: 't34-skills-loop.mjs', mode: 'bare', start: STD, min: 8, world: TEST },
  { name: 't35', file: 't35-skill-conformance.mjs', mode: 'offline', dotnet: true, min: 5 },
  { name: 't36', file: 't36-artisan.mjs', mode: 'bare', start: STD, min: 6, world: TEST },
  { name: 't37', file: 't37-use.mjs', mode: 'bare', start: STD, min: 5, world: TEST },
  { name: 't38', file: 't38-rock-parity.mjs', mode: 'offline', dotnet: true, min: 5 },
  { name: 't40', file: 't40-melee.mjs', mode: 'bare', start: STD, min: 6 },
  { name: 't41', file: 't41-wildlife.mjs', mode: 'bare', start: STD, min: 6, world: TEST },
  { name: 't42', file: 't42-chat.mjs', mode: 'bare', start: STD, min: 3 },
  { name: 't43', file: 't43-refinery.mjs', mode: 'bare', start: null, min: 15, world: TEST },
  { name: 't44', file: 't44-structures.mjs', mode: 'self', min: 8, world: TEST },
  { name: 't45', file: 't45-dock.mjs', mode: 'self', min: 8, world: TEST },
  { name: 't46', file: 't46-gunplay.mjs', mode: 'bare', start: STD, min: 6, world: TEST },
  { name: 't47', file: 't47-item-instances.mjs', mode: 'self', min: 6, world: TEST },
  { name: 't48', file: 't48-armor.mjs', mode: 'self', min: 6 },
  { name: 't49', file: 't49-pvp-soft-death.mjs', mode: 'self', min: 8, world: TEST },
  { name: 't50', file: 't50-production.mjs', mode: 'self', min: 25, world: TEST },
  { name: 't51', file: 't51-attachments.mjs', mode: 'self', min: 12, world: TEST },
  { name: 't52', file: 't52-one-entity.mjs', mode: 'self', min: 3 },
  { name: 't58-ship', file: 't58-theft.mjs', mode: 'bare', start: 'ammo.cell=120,tool.breach=1,ship.v1=1', args: ['ship.v1'], scale: '0.1', min: 5, world: TEST },
  { name: 't58-rover', file: 't58-theft.mjs', mode: 'bare', start: 'ammo.cell=120,tool.breach=1,vehicle.rover=1', args: ['vehicle.rover'], scale: '0.1', min: 5, world: TEST },
  { name: 't58-haven', file: 't58-theft.mjs', mode: 'bare', start: 'ammo.cell=120,tool.breach=1,ship.v1=1,vehicle.rover=1', min: 6, space: true },
  { name: 't62', file: 't62-lines.mjs', mode: 'bare', start: STD, min: 11 },
  { name: 't64', file: 't64-snapshot-delta.mjs', mode: 'bare', start: STD, min: 3 },
  { name: 't65', file: 't65-shown-actions.mjs', mode: 'bare', start: STD + ',mat.scrap=30', min: 4 },
  { name: 't70', file: 't70-factions.mjs', mode: 'self', min: 6 },
  { name: 't72', file: 't72-frontier-war.mjs', mode: 'self', min: 10 },
  { name: 't73', file: 't73-first-evening.mjs', mode: 'self', min: 30 },
  { name: 't74', file: 't74-freight.mjs', mode: 'self', min: 8 },
  { name: 't75', file: 't75-first-cells.mjs', mode: 'self', min: 6 },
  { name: 't68', file: 't68-moves.mjs', mode: 'bare', start: 'ammo.cell=120,weapon.pulse=1', min: 15, world: TEST },
  { name: 't71', file: 't71-hangar.mjs', mode: 'bare', start: STD + ',vehicle.rover=1', min: 5 },
  // The other planets, each alone (docs/WORLDS.md).
  ...['tidemark', 'cinderbank', 'ilex', 'conflict'].map((w) => ({ name: `t63-${w}`, file: 't63-worlds.mjs', mode: 'bare', start: STD, min: 9, world: w })),
  // Two hosts, Haven and space: only with --gateway.
  { name: 't53', file: 't53-crossing.mjs', mode: 'bare', start: STD, min: 4, space: true },
  { name: 't55', file: 't55-station.mjs', mode: 'bare', start: STD, min: 8, space: true },
  { name: 't56', file: 't56-crew.mjs', mode: 'bare', start: STD, min: 5, space: true },
  { name: 't57', file: 't57-same-pad.mjs', mode: 'bare', start: STD, space: true, min: 4 },
  { name: 't60', file: 't60-ferry.mjs', mode: 'bare', start: STD, space: true, min: 11 },
  { name: 't59', file: 't59-cruise.mjs', mode: 'bare', start: STD, space: true, min: 8 },
  { name: 't66', file: 't66-login-line.mjs', mode: 'bare', start: STD, space: true, limits: { players: 3, idle_minutes: 0.1 }, min: 4 },
  { name: 't67', file: 't67-arrival-line.mjs', mode: 'bare', start: STD, space: true, limits: { places: { space: { cap: 1, reserve: 0 } } }, min: 9 },
  { name: 't61', file: 't61-body-build.mjs', mode: 'self', min: 3 },
  // The same with the real client; needs the editor.
  ...(process.env.GODOT ? [...['a', 'b', 'c'].map((PART) => ({ name: `t54-${PART}`, file: 't54-client-crossing.mjs', mode: 'bare', start: STD, env: { PART }, min: 6, space: true })),
    { name: 't54-conflict', file: 't54-client-crossing.mjs', mode: 'bare', start: STD, min: 10, space: true, world: 'conflict', env: { PART: 'ab' } }] : []),
]

// ---- arguments ---------------------------------------------------------
const argv = process.argv.slice(2)
let lanes = 4, base = 18240, list = false
let mesh = false, gateway = false, world = null
const only = [], skip = []
for (let i = 0; i < argv.length; i++) {
  const a = argv[i]
  if (a === '-j') lanes = Number(argv[++i])
  else if (a === '--base') base = Number(argv[++i])
  else if (a === '--list') list = true
  else if (a === '--mesh') mesh = true
  else if (a === '--gateway') mesh = gateway = true
  else if (a === '--world') { world = argv[++i]; if (world === 'test') world = TEST }
  else if (a === '--skip') skip.push(...argv[++i].split(','))
  else if (a.startsWith('-')) { console.error(`run-all: unknown option ${a}`); process.exit(2) }
  else only.push(a)
}
const NO_MESH = ['t47'] // it rewrites a row in the SQLite file
const picked = TESTS.filter((t) => (only.length === 0 || only.includes(t.name)) && !skip.includes(t.name) && !(mesh && (t.mode === 'offline' || NO_MESH.includes(t.name))) && !(gateway && t.mode !== 'bare') && !(t.space && !gateway))
if (only.some((n) => !TESTS.some((t) => t.name === n))) {
  console.error(`run-all: unknown test(s) ${only.filter((n) => !TESTS.some((t) => t.name === n)).join(' ')}; --list shows them`)
  process.exit(2)
}
if (list) {
  for (const t of TESTS) console.log(`${t.name.padEnd(11)} ${t.mode.padEnd(8)} ${t.mode === 'bare' ? `SA_START=${t.start ?? '(none)'}${t.guests === false ? ' no guests' : ''}` : ''}${t.env ? ' ' + Object.entries(t.env).map(([k, v]) => `${k}=${v}`).join(' ') : ''}${t.world ? ' world=test' : ''}${t.dotnet ? ' [dotnet lane]' : ''} <=${t.min} min`)
  process.exit(0)
}
if (!(lanes >= 1) || !(base > 1024)) { console.error('run-all: bad -j or --base'); process.exit(2) }

// ---- the port rule: never the kind cluster -----------------------------
const BLOCK = 6 // server, proxy, spare: t45 scans n..n+4, t50 pins n..n+3, a gateway's site is n+5
const blockOf = (lane) => base + BLOCK * lane
const dotLane = picked.some((t) => t.dotnet) ? lanes : null // the dotnet lane, when one is needed, is lane `lanes`
const lastPort = blockOf(dotLane ?? lanes - 1)
if (base <= KIND_PORT + 1 && lastPort + BLOCK > KIND_PORT - 1) {
  console.error(`run-all: REFUSED — ports ${base}..${lastPort + BLOCK - 1} include ${KIND_PORT} (the kind cluster) or its proxy neighbour. Pick another --base.`)
  process.exit(2)
}
const portFree = (port) => new Promise((resolve) => {
  const s = net.createServer().once('error', () => resolve(false)).once('listening', () => s.close(() => resolve(true)))
  s.listen(port, '127.0.0.1')
})
for (let p = base; p < lastPort + BLOCK; p++) {
  if (!(await portFree(p))) { console.error(`run-all: REFUSED — port ${p} is in use; something is already listening in ${base}..${lastPort + BLOCK - 1}`); process.exit(2) }
}

// ---- builds --------------------------------------------------------------
const tmp = mkdtempSync(path.join(os.tmpdir(), 'sa-run-all-'))
console.log(`run-all: logs and stores in ${tmp}; ports ${base}..${lastPort + BLOCK - 1}; ${lanes} lane(s)${dotLane === null ? '' : ' + 1 dotnet lane'}`)
const bin = path.join(tmp, process.platform === 'win32' ? 'sa-server.exe' : 'sa-server')
let b = spawnSync('go', ['build', '-o', bin, './cmd/server'], { cwd: path.join(root, 'server'), stdio: 'inherit' })
if (b.status !== 0) { console.error('run-all: go build failed'); process.exit(1) }
const gwbin = path.join(tmp, process.platform === 'win32' ? 'sa-gateway.exe' : 'sa-gateway')
if (gateway && spawnSync('go', ['build', '-o', gwbin, './cmd/gateway'], { cwd: path.join(root, 'server'), stdio: 'inherit' }).status !== 0) { console.error('run-all: go build failed'); process.exit(1) }
if (picked.some((t) => t.dotnet)) {
  b = spawnSync('dotnet', ['build', 'client/simdump', '-v', 'q', '--nologo'], { cwd: root, stdio: 'inherit' })
  if (b.status !== 0) { console.error('run-all: dotnet build client/simdump failed'); process.exit(1) }
}

// ---- one test ------------------------------------------------------------
// Every server and test process alive, so an interrupt leaves nothing behind.
const live = new Set()
for (const sig of ['SIGINT', 'SIGTERM']) {
  process.on(sig, () => {
    for (const ch of live) { try { process.kill(ch.group ? -ch.pid : ch.pid, 'SIGKILL') } catch {} }
    console.error(`run-all: ${sig}, killed ${live.size} child process(es)`)
    process.exit(130)
  })
}
const track = (ch) => { live.add(ch); ch.once('exit', () => live.delete(ch)); return ch }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
async function healthy (port, ms) {
  const until = Date.now() + ms
  while (Date.now() < until) {
    try { const r = await fetch(`http://127.0.0.1:${port}/healthz`); if (r.ok) return true } catch {}
    await sleep(200)
  }
  return false
}
function stop (child) {
  return new Promise((resolve) => {
    if (!child || child.exitCode !== null || child.signalCode !== null) return resolve()
    const t = setTimeout(() => { try { process.kill(child.pid, 'SIGKILL') } catch {} }, 5000)
    child.once('exit', () => { clearTimeout(t); resolve() })
    try { process.kill(child.pid, 'SIGTERM') } catch { clearTimeout(t); resolve() }
  })
}

// A new Postgres database for t's servers (--mesh).
const pgBase = process.env.SA_HARNESS_PG ?? 'postgres://test:test@localhost:55432'
function meshDatabase (t) {
  const name = `h_${t.name.replaceAll('-', '_')}_${process.pid}`
  const r = spawnSync('docker', ['exec', process.env.SA_HARNESS_PG_CONTAINER ?? 'sa-test-pg', 'createdb', '-U', 'test', name], { encoding: 'utf8' })
  if (r.status !== 0) throw new Error(`createdb ${name}: ${r.stderr}`)
  return `${pgBase}/${name}?sslmode=disable`
}

const worldOf = (t) => world ?? t.world ?? 'haven'

async function runOne (t, lane) {
  const P = blockOf(lane)
  const log = path.join(tmp, `${t.name}.log`)
  const out = createWriteStream(log)
  const t0 = Date.now()
  let server = null, gw = null, space = null, site = null
  const env = {
    ...process.env,
    ...(gateway ? { SA_STAY_MS: '10000' } : {}),
    SA_PORT: String(P), SA_SERVER_URL: `ws://127.0.0.1:${P}/ws`, SA_SITE_URL: `http://127.0.0.1:${P}`,
    SA_PROXY_PORT: String(P + 1), SA_TARGET_HOST: '127.0.0.1', SA_TARGET_PORT: String(P),
    T44_PORT: String(P), T45_PORT: String(P), T47_PORT: String(P), T48_PORT: String(P), T49_PORT: String(P), T50_PORT: String(P), T51_PORT: String(P), T52_PORT: String(P), T61_PORT: String(P),
    SA_SERVER_BIN: bin, SA_WORLD: worldOf(t),
    SA_ORBITAL_TRAINING: '0', // a self test's servers too: its new characters start on the planet
    ...(t.env ?? {}),
  }
  // A test that reads its own *_DATABASE_URL runs on SQLite unless the caller set one.
  for (const k of ['T48_DATABASE_URL', 'T49_DATABASE_URL', 'T50_DATABASE_URL', 'T51_DATABASE_URL']) if (!process.env[k]) delete env[k]
  try {
    const db = mesh ? meshDatabase(t) : `sqlite://${path.join(tmp, t.name + '.db')}`
    if (mesh) { env.SA_MESH = '1'; env[`${t.name.toUpperCase()}_DATABASE_URL`] = db }
    if (t.mode === 'bare') {
      const senv = { ...process.env, DATABASE_URL: db, SA_WORLD: worldOf(t) }
      if (mesh) senv.SA_MESH = '1'
      for (const k of ['SA_START', 'SA_GUESTS', 'SA_CARRY_KG', 'SA_TIME_SCALE']) delete senv[k]
      // Surface fixtures expect the first connection to receive world snapshots.
      senv.SA_ORBITAL_TRAINING = '0'
      if (t.guests !== false) senv.SA_GUESTS = '1'
      if (t.start) senv.SA_START = t.start
      if (t.limits) { // the gateway and the test get it too
        env.SA_LIMITS_FILE = senv.SA_LIMITS_FILE = path.join(tmp, `${t.name}.limits.json`)
        writeFileSync(senv.SA_LIMITS_FILE, JSON.stringify(t.limits))
      }
      if (t.scale) senv.SA_TIME_SCALE = t.scale
      // Behind a gateway the server itself is P+3 and its private side P+2.
      const own = gateway ? P + 3 : P
      if (gateway) Object.assign(senv, { SA_MESH_ADDR: `127.0.0.1:${P + 2}`, SA_MESH_LISTEN: `127.0.0.1:${P + 2}`, SA_MESH_SECRET: 'only-for-the-harness' })
      if (t.space) senv.SA_MESH_PLACE = path.isAbsolute(worldOf(t)) ? 'haven' : worldOf(t)
      server = track(spawn(bin, ['-listen', `127.0.0.1:${own}`, '-metrics', ''], { cwd: path.join(root, 'server'), env: senv, stdio: ['ignore', 'pipe', 'pipe'] }))
      const slog = createWriteStream(path.join(tmp, `${t.name}.server.log`))
      server.stdout.pipe(slog, { end: false }); server.stderr.pipe(slog, { end: false })
      if (!(await healthy(own, 30000))) throw new Error(`server on :${own} never answered /healthz`)
      if (t.space) { // the second host, private side on P+4
        const addr = `127.0.0.1:${P + 4}`
        space = track(spawn(bin, ['-listen', '127.0.0.1:0', '-metrics', ''], { cwd: path.join(root, 'server'), stdio: ['ignore', 'pipe', 'pipe'],
          env: { ...senv, SA_MESH_PLACE: 'space', SA_MESH_ADDR: addr, SA_MESH_LISTEN: addr } }))
        space.stdout.pipe(slog, { end: false }); space.stderr.pipe(slog, { end: false })
        if (!(await healthy(P + 4, 30000))) throw new Error('the space host never answered /healthz')
      }
      if (gateway) { // and the account site, on P+5
        site = track(spawn(bin, ['site', '-listen', `127.0.0.1:${P + 5}`, '-metrics', ''], { cwd: path.join(root, 'server'), env: senv, stdio: ['ignore', 'pipe', 'pipe'] }))
        site.stdout.pipe(slog, { end: false }); site.stderr.pipe(slog, { end: false })
        if (!(await healthy(P + 5, 30000))) throw new Error('the account site never answered /healthz')
        gw = track(spawn(gwbin, ['-listen', `127.0.0.1:${P}`, '-metrics', ''], { env: { ...process.env, DATABASE_URL: db, SA_MESH_SECRET: 'only-for-the-harness', SA_GATEWAY_HOME: path.isAbsolute(worldOf(t)) ? 'haven' : worldOf(t), SA_GATEWAY_SITE: `127.0.0.1:${P + 5}`, SA_LIMITS_FILE: env.SA_LIMITS_FILE ?? '' }, stdio: ['ignore', 'pipe', 'pipe'] }))
        gw.stdout.pipe(slog, { end: false }); gw.stderr.pipe(slog, { end: false })
        if (!(await healthy(P, 30000))) throw new Error(`gateway on :${P} never answered /healthz`)
      }
      out.write(`[run-all] server pid ${server.pid} on :${P} SA_START=${t.start ?? '(none)'}\n`)
    }
    const [cmd, args] = t.python ? ['python3', [path.join('test', t.file)]] : ['node', [path.join('test', t.file), ...(t.args ?? [])]]
    // Its own process group: a self test's servers are its children, and a
    // timeout or an interrupt kills the whole group (-pid), not just node.
    const child = track(spawn(cmd, args, { cwd: root, env, stdio: ['ignore', 'pipe', 'pipe'], detached: true }))
    child.group = true
    let tail = '', pass = 0, fail = 0, partial = ''
    const keep = (d) => {
      if (!out.writableEnded) out.write(d) // a child of the test may still be talking
      tail = (tail + d).slice(-20000)
      const lines = (partial + d).split('\n'); partial = lines.pop()
      for (const l of lines) { if (/^\s*PASS\b/.test(l)) pass++; else if (/^\s*FAIL\b/.test(l)) fail++ }
    }
    child.stdout.on('data', keep); child.stderr.on('data', keep)
    const timer = setTimeout(() => { keep(`\n[run-all] TIMEOUT after ${t.min} min\n`); try { process.kill(-child.pid, 'SIGKILL') } catch {} }, t.min * 60000)
    const code = await new Promise((resolve) => child.once('exit', (c, sig) => resolve(c ?? (sig ? 128 : 1))))
    clearTimeout(timer)
    const overall = tail.split('\n').reverse().find((l) => /OVERALL|^(OK|FAILED): \d+ checks|^(PASS|FAIL) t50: \d+ checks|^GATE:/.test(l)) ?? ''
    return { t, ok: code === 0, code, overall: `${overall.trim()} [${pass} PASS / ${fail} FAIL lines]`, secs: (Date.now() - t0) / 1000, log }
  } catch (e) {
    out.write(`[run-all] ${e.message}\n`)
    return { t, ok: false, code: -1, overall: e.message, secs: (Date.now() - t0) / 1000, log }
  } finally {
    await stop(gw)
    await Promise.all([stop(server), stop(space), stop(site)])
    out.end()
  }
}

// ---- lanes ---------------------------------------------------------------
const results = []
const report = (r) => {
  results.push(r)
  console.log(`${r.ok ? 'PASS' : 'FAIL'} ${r.t.name.padEnd(11)} ${r.secs.toFixed(0).padStart(5)} s  ${r.overall}${r.ok ? '' : `  (exit ${r.code}; log ${r.log})`}`)
}
const dotq = picked.filter((t) => t.dotnet)
const q = picked.filter((t) => !t.dotnet).sort((a, b) => b.min - a.min) // longest first
const workers = []
for (let lane = 0; lane < lanes; lane++) {
  workers.push((async () => { for (let t; (t = q.shift());) report(await runOne(t, lane)) })())
}
workers.push((async () => { for (let t; (t = dotq.shift());) report(await runOne(t, dotLane)) })())
await Promise.all(workers)

const failed = results.filter((r) => !r.ok)
console.log(`\nrun-all: ${results.length - failed.length}/${results.length} PASS${failed.length ? ' — FAILED: ' + failed.map((r) => r.t.name).join(' ') : ''} (logs ${tmp}; server logs <test>.server.log)`)
process.exit(failed.length ? 1 : 0)
