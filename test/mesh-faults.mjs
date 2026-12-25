#!/usr/bin/env node
/**
 * Load and faults on the mesh (docs/SERVER-MESH.md "Load and faults"): pilots
 * of `meshload cross` fly between Haven and open space while this script kills,
 * freezes and drains hosts, kills gateways, cuts the database off, and loses
 * its primary to a standby that is behind. meshload audits the database all
 * the way through.
 *
 *   node test/mesh-faults.mjs [--pilots 24] [--crossings N] [--base 19600] [fault ...]
 *   faults: kill-space kill-haven freeze-space drain-haven kill-gateway
 *           db-5s db-25s kill-both kill-gateway-space theft-source theft-destination
 *           failover theft-deleted                     (default: all; "none" only flies)
 *   The theft ones and failover have a thief fly a ship that was somebody else's (docs/VEHICLES.md "On the mesh", C266).
 *
 * Starts everything itself, on loopback: two Postgres containers, two hosts and
 * two gateways that are started again when they die, as Kubernetes would.
 */
import { spawn, execFile } from 'node:child_process'
import { promisify } from 'node:util'
import net from 'node:net'
import { createWriteStream, mkdtempSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const run = promisify(execFile)
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const root = path.dirname(path.dirname(fileURLToPath(import.meta.url)))
const opt = { pilots: 24, crossings: 0, base: 19600, seed: 1 }
const names = []
for (let i = 2; i < process.argv.length; i++) {
  const a = process.argv[i]
  if (a.startsWith('--')) opt[a.slice(2)] = Number(process.argv[++i]); else names.push(a)
}
const B = opt.base, dir = mkdtempSync(path.join(tmpdir(), 'mesh-faults-')), t0 = Date.now()
const say = (s) => console.log(`${((Date.now() - t0) / 1000).toFixed(0).padStart(4)}s ${s}`)
const docker = async (...a) => (await run('docker', a)).stdout.trim()
say(`logs in ${dir}`)

// ---- the database: a primary, an asynchronous standby, and a way to them ----
const pg = { primary: `mesh-faults-a-${B}`, standby: `mesh-faults-b-${B}`, net: `mesh-faults-${B}` }
let dbPort = B + 1, dbUp = true
const conns = new Set()
const proxy = net.createServer((c) => { // what the hosts and gateways call the database
  if (!dbUp) return void c.destroy()
  const s = net.connect(dbPort, '127.0.0.1')
  for (const [x, y] of [[c, s], [s, c]]) {
    x.setNoDelay(true); conns.add(x); x.pipe(y)
    x.on('error', () => {}); x.on('close', () => { conns.delete(x); y.destroy() })
  }
})
const cutDb = () => { dbUp = false; for (const c of conns) c.destroy() }
const sql = async (q, where = pg.current) => docker('exec', where, 'psql', '-U', 'test', '-d', 'test', '-Atc', q)
async function startDb () {
  await docker('network', 'create', pg.net)
  await docker('run', '-d', '--name', pg.primary, '--network', pg.net, '-e', 'POSTGRES_USER=test', '-e', 'POSTGRES_PASSWORD=test',
    '-e', 'POSTGRES_HOST_AUTH_METHOD=trust', '-p', `127.0.0.1:${B + 1}:5432`, 'postgres:17-alpine', '-c', 'max_connections=200')
  pg.current = pg.primary
  for (let i = 0; ; i++) { try { await docker('exec', pg.primary, 'pg_isready', '-h', '127.0.0.1', '-U', 'test'); break } catch (e) { if (i > 60) throw e; await sleep(500) } }
  await docker('exec', pg.primary, 'sh', '-c', 'echo "host replication all all trust" >> "$PGDATA/pg_hba.conf"')
  await sql('SELECT pg_reload_conf()')
  // Its port is published on the ordinary bridge, so that losing pg.net only
  // cuts it off from the primary.
  await docker('run', '-d', '--name', pg.standby, '--user', 'postgres', '-p', `127.0.0.1:${B + 2}:5432`, 'postgres:17-alpine', 'sh', '-c',
    `until getent hosts ${pg.primary}; do sleep 0.2; done; pg_basebackup -h ${pg.primary} -U test -D /tmp/data -R -X stream && chmod 700 /tmp/data && exec postgres -D /tmp/data -c max_connections=200`)
  await docker('network', 'connect', pg.net, pg.standby)
  for (let i = 0; await sql("SELECT count(*) FROM pg_stat_replication WHERE state = 'streaming'") !== '1'; i++) { if (i > 60) throw new Error('the standby does not stream'); await sleep(500) }
  await new Promise((r) => proxy.listen(B, '127.0.0.1', r))
}

// ---- hosts and gateways, started again when they end -----------------------
const DSN = `postgres://test:test@127.0.0.1:${B}/test?sslmode=disable`
const procs = {}
let ending = false
function keep (name, cmd, args, env) {
  const log = createWriteStream(path.join(dir, name + '.log'), { flags: 'a' })
  const p = procs[name] = { restarts: -1 }
  const up = () => {
    if (ending) return
    p.restarts++
    p.child = spawn(cmd, args, { cwd: path.join(root, 'server'), env: { ...process.env, DATABASE_URL: DSN, SA_MESH_SECRET: 'only-for-the-harness', ...env }, stdio: ['ignore', 'pipe', 'pipe'] })
    p.child.stdout.pipe(log, { end: false }); p.child.stderr.pipe(log, { end: false })
    p.child.on('exit', (code, sig) => { if (!ending) { say(`  ${name} ended (${sig ?? code})`); setTimeout(up, 1000) } })
  }
  up()
}
const host = (place, port) => keep(place, path.join(dir, 'server'), ['-listen', '127.0.0.1:0', '-metrics', `127.0.0.1:${port + 1}`], {
  SA_MESH: '1', SA_MESH_PLACE: place, SA_MESH_ADDR: `127.0.0.1:${port}`, SA_MESH_LISTEN: `127.0.0.1:${port}`, SA_GUESTS: '1', SA_ORBITAL_TRAINING: '0',
  SA_SHUTDOWN_NOTICE: '2s', SA_START: 'credits=3000,ammo.cell=120,ship.v1=1,weapon.pulse=1,weapon.dmr=1', SA_MESH_CAPACITY: '128' })
const holder = async (place) => sql(`SELECT host_uid FROM mesh_place JOIN mesh_host USING (host_uid) WHERE place = '${place}' AND state = 'ready' AND lease_until_ms > extract(epoch FROM clock_timestamp()) * 1000`).catch(() => '')
const PLACES = ['haven', 'space']
const holders = async () => Object.fromEntries(await Promise.all(PLACES.map(async (p) => [p, await holder(p)])))
// Until both places have a host, and those in gone another one than before.
const held = async (ms, gone = [], was = {}) => {
  for (const end = Date.now() + ms; Date.now() < end; await sleep(250)) {
    const h = await holders()
    if (PLACES.every((p) => h[p] && !(gone.includes(p) && h[p] === was[p]))) return true
  }
  return false
}
const GONE = { 'theft-source': ['haven'], 'theft-destination': ['haven'], 'theft-deleted': ['haven'], 'kill-space': ['space'], 'kill-haven': ['haven'], 'freeze-space': ['space'], 'drain-haven': ['haven'], 'kill-both': PLACES, 'kill-gateway-space': ['space'] }

// ---- a thief: bo has what was ada's ship, and flies it back and forth ---------
// Nobody can take it from her where these two places are: all of Haven is safe,
// and out of a one-seat ship one gets only on a deck. So she loses it in the
// database while Haven's host is down, and bo takes it as nobody's: from there on
// it is what a theft is, an owner who is not who built it (t58 has the theft).
let T = null
const J = JSON.stringify
// The ship in the database: where, whose, whether its crossing is saved, and
// how often the rifle in its hold exists anywhere.
async function row () {
  const [planet, owner, arrival, held, all] = (await sql(`SELECT planet, coalesce(owner, ''), coalesce(arrival_id, ''), regexp_count(stacks, '"uid": ?${T.rifle}[,}]'),
    (SELECT sum(regexp_count(d, '"uid": ?${T.rifle}[,}]')) FROM (SELECT inventory::text d FROM player UNION ALL SELECT equipped::text FROM player
      UNION ALL SELECT stacks::text FROM structure UNION ALL SELECT stacks FROM vehicle) x) FROM vehicle WHERE id = '${T.id}'`)).split('|')
  return { planet, owner, arrival, held: +held, all: +all }
}
async function thief () {
  if (T) return T
  process.env.SA_PORT = String(B + 30)
  const P = await import('./lib/pilot.mjs'), W = await import('./lib/wire.mjs')
  const { play, until, boardShip, flyAlong, still } = P, run = Date.now()
  const need = (ok, what) => { if (!ok) throw new Error(`the theft: ${what}`) }
  const t = { P, tokens: ['ada', 'bo'].map((n) => `theft-${n}-${run}`) }
  const join = async (i) => { const c = play(['ada', 'bo'][i], t.tokens[i]); need(await until(() => c.me() && c.vehicles, 60000), `no login, closed ${c.closed}`); return c }
  t.ada = await join(0); t.bo = await join(1)
  const mine = await until(() => t.ada.vehicles.find((v) => v.entity))
  need(mine, 'ada has no ship')
  t.id = mine.id
  const enter = async (c) => {
    const it = t.free ? await until(() => [...c.spawns.values()].find((s) => s.data === 'ship.v1')?.entityId) : mine.entity
    if (it && await boardShip(c, it)) return true
    say(`  not in the seat: answers ${J(c.seats)}, at ${J(c.me().pos.map(Math.round))}, the ship at ${J(c.ents.get(it)?.pos.map(Math.round))}`)
    return false
  }
  need(await enter(t.ada), 'ada does not get in')
  t.rifle = (await t.ada.cmd(W.OP.INVENTORY)).body.inventory.find((x) => x.item === 'weapon.dmr').uid
  const put = await t.ada.cmd(W.OP.CHEST_PUT, { structure: mine.entity, uid: t.rifle })
  need(put?.status === 0, `the rifle: ${J(put)}`)
  need(await P.unlock(t.ada, mine.entity), 'it does not unlock')
  need(await P.stepOut(t.ada), 'ada does not get out')
  t.ada.ws.close(); t.bo.ws.close()
  await sleep(6000) // its lock and her place are saved
  const was = await holders()
  kill('haven')
  // Past the trigger, which is there for the hosts.
  await sql(`SET session_replication_role = replica; UPDATE vehicle SET owner = NULL, owner_name = '', rev = rev + 1 WHERE id = '${t.id}'`)
  need(await held(60000, ['haven'], was), 'Haven does not come back')
  t.free = true
  t.bo = await join(1)
  need(await enter(t.bo), 'bo does not get in')
  need(await until(() => t.bo.vehicles.some((v) => v.id === t.id), 5000), `it is not bo's: ${J(t.bo.vehicles)}`)
  t.owner = await sql(`SELECT character_id FROM player WHERE token = '${t.tokens[1]}'`)
  t.ada = await join(0)
  need(await until(() => !t.ada.ship() && t.ada.vehicles.length === 0, 5000), `ada has ${J(t.ada.vehicles)}`)
  // bo, connected and at the controls, whatever became of the last connection.
  t.pilot = async (ms = 60000) => {
    const end = Date.now() + ms
    do {
      if (t.bo.closed !== null) { t.bo = play('bo', t.tokens[1]); await sleep(1000) }
      if (await until(() => t.bo.closed !== null || (t.bo.ship() && t.bo.me().seat === 1), 5000) && t.bo.closed === null) return true
    } while (Date.now() < end)
    return false
  }
  // Heads for the other place; the row says when the commit is in.
  t.leave = (c, to) => { c.mode = 1; c.steer = flyAlong(c, () => c.ship().pos.map((x) => to === 'space' ? x : -x)) }
  t.over = async (to, saved = true, ms = 120000) => {
    for (const end = Date.now() + ms; Date.now() < end; await sleep(50)) { const r = await row(); if (r.planet === to && (r.arrival === '') === saved) return true }
    return false
  }
  t.go = async (to) => {
    if ((await row()).planet === to) return
    need(await t.pilot(), 'bo is not at the controls')
    t.leave(t.bo, to)
    need(await t.over(to), `bo does not get to ${to}`)
    t.bo.steer = still
  }
  T = t
  say('  the ship is bo\'s, and who had it is on Haven')
  return t
}
// The ship is in place, bo's (or nobody's), once, with what was in it.
async function stolenIs (what, place, owner) {
  if (!await T.over(place, true, 60000)) { fail(`${what}: the ship is not saved in ${place}: ${J(await row())}`); return }
  const r = await row()
  if (r.owner !== owner || r.held !== 1 || r.all !== 1) fail(`${what}: ${J(r)}`)
  if (owner && !await T.pilot()) fail(`${what}: the thief is not in the ship again`)
  if (owner) T.bo.steer = T.P.still
  if (T.ada.closed !== null) { T.ada = T.P.play('ada', T.tokens[0]); await T.P.until(() => T.ada.me() && T.ada.vehicles, 30000) }
  if (T.ada.closed !== null || T.ada.ship() || T.ada.vehicles.length) fail(`${what}: its old owner: closed ${T.ada.closed}, has ${J(T.ada.vehicles)}`)
  else say(`  ${what}: one ship in ${place}, one hold, ${owner ? 'the thief in it' : 'nobody\'s'}`)
}
// Until lifted no host can save the ship's arrival: a kill comes surely after
// the commit and before the first save.
const holdFirstSave = () => sql(`CREATE OR REPLACE FUNCTION hold_first_save() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'held by mesh-faults'; END $$;
  CREATE TRIGGER hold_first_save BEFORE UPDATE ON vehicle FOR EACH ROW WHEN (OLD.id = '${T.id}' AND OLD.arrival_id IS NOT NULL) EXECUTE FUNCTION hold_first_save()`)
const liftFirstSave = () => sql('DROP TRIGGER hold_first_save ON vehicle')
async function theft (from, to, then) {
  await thief()
  await T.go(from)
  if (!await T.pilot()) throw new Error('bo is not at the controls')
  await holdFirstSave()
  try {
    T.leave(T.bo, to)
    if (!await T.over(to, false)) throw new Error('the stolen ship does not cross')
    kill('haven')
    T.bo.steer = T.P.still
    await then?.()
  } finally { await liftFirstSave() }
}

// ---- the faults --------------------------------------------------------------
const kill = (name, sig = 'SIGKILL') => procs[name].child.kill(sig)
const failures = [], report = []
const fail = (s) => { failures.push(s); say('FAIL ' + s) }
const FAULTS = {
  'kill-space': async () => kill('space'),
  'kill-haven': async () => kill('haven'),
  'freeze-space': async () => { const c = procs.space.child; c.kill('SIGSTOP'); await sleep(22000); c.kill('SIGCONT') },
  'drain-haven': async () => kill('haven', 'SIGTERM'),
  'kill-gateway': async () => kill('gw1'),
  'db-5s': async () => { cutDb(); await sleep(5000); dbUp = true },
  'db-25s': async () => { cutDb(); await sleep(25000); dbUp = true },
  'kill-both': async () => { kill('haven'); kill('space') },
  'kill-gateway-space': async () => { kill('gw1'); kill('gw2'); kill('space') },
  // The host the stolen ship leaves dies after the commit; the one it enters
  // does, before its first save.
  'theft-source': async () => { await theft('haven', 'space'); await stolenIs('theft-source', 'space', T.owner) },
  'theft-destination': async () => { await theft('space', 'haven'); await stolenIs('theft-destination', 'haven', T.owner) },
  // F31: the standby falls a few crossings behind, then becomes the database.
  failover: async () => {
    await thief()
    await T.pilot()
    const from = (await row()).planet, to = PLACES.find((p) => p !== from)
    await docker('network', 'disconnect', pg.net, pg.standby)
    const count = "SELECT count(*) FROM mesh_transfer WHERE state = 'committed'"
    const kept = await sql(count)
    let had = kept
    T.leave(T.bo, to)
    if (!await T.over(to)) fail('failover: the stolen ship did not cross')
    for (const end = Date.now() + 15000; +had < +kept + 3 && Date.now() < end; await sleep(200)) had = await sql(count)
    cutDb()
    await docker('kill', pg.primary)
    await docker('exec', pg.standby, 'pg_ctl', 'promote', '-D', '/tmp/data')
    pg.current = pg.standby; dbPort = B + 2
    const has = await sql(count)
    say(`  the standby has ${has} of ${had} committed crossings`)
    if (+has >= +had) fail('failover: nothing was lost, so nothing was tested')
    T.bo.steer = T.P.still
    dbUp = true
    await sleep(3000)
    await stolenIs('failover', from, T.owner)
  },
  // As theft-destination, and the thief's character is deleted before the next
  // host comes, more than an hour later as far as the database can tell.
  'theft-deleted': async () => {
    await theft('space', 'haven', async () => {
      T.bo.ws.close()
      // Past the trigger, which is there for the hosts.
      await sql(`SET session_replication_role = replica;
        UPDATE vehicle SET owner = NULL, owner_name = '', rev = rev + 1 WHERE owner = '${T.owner}';
        DELETE FROM structure WHERE owner = '${T.tokens[1]}'; DELETE FROM player WHERE token = '${T.tokens[1]}';
        UPDATE mesh_transfer SET expires_ms = expires_ms - 7200000, committed_ms = committed_ms - 7200000 WHERE id = (SELECT arrival_id FROM vehicle WHERE id = '${T.id}')`)
    })
    await stolenIs('theft-deleted', 'haven', '')
    T = null
  },
}
const pick = names.length ? names.filter((n) => n !== 'none') : Object.keys(FAULTS)
for (const n of pick) if (!FAULTS[n]) { console.error(`unknown fault ${n}`); process.exit(2) }

async function main () {
  await Promise.all(['server', 'gateway', 'meshload'].map((c) => run('go', ['build', '-o', path.join(dir, c), `./cmd/${c}`], { cwd: path.join(root, 'server') })).concat(startDb()))
  host('haven', B + 10); host('space', B + 20)
  if (!await held(60000)) throw new Error('the hosts did not come up')
  for (const [n, port] of [['gw1', B + 30], ['gw2', B + 40]]) keep(n, path.join(dir, 'gateway'), ['-listen', `127.0.0.1:${port}`, '-metrics', ''], { SA_GATEWAY_HOME: 'haven' })
  await sleep(1000)
  // meshload reads the database past the proxy, except after a failover.
  const args = ['cross', '-url', `ws://127.0.0.1:${B + 30}/ws,ws://127.0.0.1:${B + 40}/ws`, '-db', DSN, '-n', String(opt.pilots), '-seed', String(opt.seed), '-dur', '60m',
    '-crossings', String(opt.crossings), '-label', pick.join() || 'no faults']
  if (!pick.length) args.push('-metrics', `http://127.0.0.1:${B + 11}/metrics,http://127.0.0.1:${B + 21}/metrics`)
  if (process.env.TRACE) args.push('-trace')
  const load = spawn(path.join(dir, 'meshload'), args, { stdio: ['ignore', 'pipe', 'pipe'] })
  procs.load = { child: load }
  let out = '', now = { arrivals: 0, lost: 0 }, each = [], left = ''
  load.stdout.on('data', (d) => { out += d })
  const log = createWriteStream(path.join(dir, 'meshload.log')); load.stderr.pipe(log)
  load.stderr.on('data', (d) => {
    for (const l of String(d).split('\n')) {
      const m = l.match(/s (\d+) arrivals, \d+ logins, (\d+) lost/)
      if (m) now = { arrivals: +m[1], lost: +m[2] }; else if (l.startsWith('each ')) each = l.slice(5).split(' ').map(Number); else if (l.includes('AUDIT')) say(l)
    }
  })
  const ended = new Promise((r) => load.on('exit', r))
  let done = null
  ended.then((c) => { done = c ?? 1 })
  const flying = async (n, ms) => { const from = now.arrivals; for (const end = Date.now() + ms; Date.now() < end && done === null; await sleep(500)) if (now.arrivals >= from + n) return true; return false }

  // Every pilot that had crossed before, not only the busy ones, twice: the
  // first arrival may be a crossing the fault only delayed.
  const again = async (was, ms) => {
    for (const end = Date.now() + ms; Date.now() < end && done === null; await sleep(500)) {
      left = was.map((n, i) => n && each[i] < n + 2 ? i : -1).filter((i) => i >= 0).join()
      if (!left) return true
    }
    return false
  }
  if (pick.length) {
    if (!await flying(opt.pilots * 2, 240000)) throw new Error('the pilots do not cross')
    for (const n of pick) {
      const from = { ...now }, before = [...each], t = Date.now(), was = await holders()
      say(`${n}: after ${now.arrivals} arrivals`)
      await FAULTS[n]()
      const lifted = Date.now()
      if (!await held(60000, GONE[n], was)) fail(`${n}: a place has no host a minute later`)
      const places = (Date.now() - lifted) / 1000
      if (!await again(before, 150000)) fail(`${n}: pilots ${left} do not cross again`)
      await sleep(6000) // one more audit
      const r = { fault: n, places_back_s: places, crossing_again_s: (Date.now() - lifted) / 1000 - 6, connections_lost: now.lost - from.lost, restarts: Object.entries(procs).filter(([, p]) => p.restarts).map(([k, p]) => `${k} ${p.restarts}`).join() }
      report.push(r)
      say(`  places back ${places.toFixed(1)} s after it, crossing again; ${r.connections_lost} connections lost, ${((Date.now() - t) / 1000).toFixed(0)} s in all`)
      if (n === 'db-5s' && r.connections_lost) fail('F13: five seconds without a database must cost nobody the connection')
    }
    load.kill('SIGINT')
  }
  const code = await ended
  log.end()
  const res = out ? JSON.parse(out) : null
  if (code !== 0) fail(`meshload ended with ${code}`)
  console.log(JSON.stringify({ load: res, faults: report, failures }, null, 1))
  if (pick.length || res) writeFileSync(path.join(dir, 'report.json'), JSON.stringify({ load: res, faults: report, failures }, null, 1))
}
let bad = 0
const stopped = new Promise((_, no) => { for (const s of ['SIGINT', 'SIGTERM']) process.on(s, () => no(new Error(s))) })
try { await Promise.race([main(), stopped]) } catch (e) { fail(String(e.stack ?? e)) } finally {
  ending = true
  bad = failures.length
  for (const p of Object.values(procs)) { p.child?.kill('SIGCONT'); p.child?.kill('SIGKILL') }
  cutDb(); proxy.close()
  await docker('rm', '-f', pg.primary, pg.standby).catch(() => {})
  await docker('network', 'rm', pg.net).catch(() => {})
}
console.log(`OVERALL: ${bad ? `FAIL (${bad})` : 'PASS'}`)
process.exit(bad ? 1 : 0)
