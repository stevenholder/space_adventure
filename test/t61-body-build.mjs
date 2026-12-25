#!/usr/bin/env node
/**
 * t61: a character's body build (docs/GDD.md "Body builds") on the server as
 * it ships, no fixture: made, edited, saved, and seen by others.
 *
 *  1 create the three presets; malformed builds, and Vanguard as itself, are refused or mapped.
 *  2 three join: each sees the other two with their own build.
 *  3 PATCH a build while its owner plays: the disconnect save does not undo it.
 *  4 it reconnects: itself and both others see the new build.
 *  5 an edit across base bodies, over 100 % or to a bare body is 400 and changes nothing;
 *    an edit of the hair alone keeps the build.
 *  6 restart the server on the same database: list and spawn rows still carry it.
 *
 * Self-contained: SA_SERVER_BIN skips the build, T61_PORT (default 18161), T61_DATABASE_URL.
 */
import { spawn, execFileSync } from 'node:child_process'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { decodeSpawn } from './lib/wire.mjs'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const port = Number(process.env.T61_PORT ?? process.env.SA_PORT ?? 18161)
if (port === 18080) throw Error('18080 is the kind cluster')
const site = `http://127.0.0.1:${port}`
const dir = mkdtempSync(join(tmpdir(), 't61-'))
const bin = process.env.SA_SERVER_BIN ?? join(dir, 'server')
if (!process.env.SA_SERVER_BIN) execFileSync('go', ['build', '-o', bin, './cmd/server'], { cwd: join(root, 'server'), stdio: 'inherit' })
const db = process.env.T61_DATABASE_URL ?? `sqlite://${join(dir, 't61.db')}`

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
let failed = 0
const check = (name, ok, detail = '') => { if (!ok) failed++; console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`) }

let server = null
async function start () {
  server = spawn(bin, ['-listen', `127.0.0.1:${port}`, '-metrics', ''], {
    cwd: join(root, 'server'), stdio: 'ignore',
    env: { ...process.env, SA_GUESTS: '', SA_START: '', DATABASE_URL: db, SA_ORBITAL_TRAINING: '0' }
  })
  for (let i = 0; i < 100; i++) { try { if ((await fetch(site + '/healthz')).ok) return } catch {} await sleep(100) }
  throw Error('server did not start')
}
const stop = () => new Promise((r) => { if (!server || server.exitCode !== null) return r(); server.once('exit', r); server.kill('SIGTERM') })

async function api (path, method = 'GET', body, bearer) {
  const headers = { 'Content-Type': 'application/json', 'X-Requested-With': 't61', 'CF-Connecting-IP': '198.18.61.1' }
  if (bearer) headers.Authorization = `Bearer ${bearer}`
  const r = await fetch(site + path, { method, headers, body: body && JSON.stringify(body) })
  const t = await r.text()
  let j = null; try { j = JSON.parse(t) } catch {}
  return { status: r.status, body: j, text: t.trim() }
}
function join_ (token) {
  return new Promise((resolve, reject) => {
    const n = Buffer.from('t61'), t = Buffer.from(token), b = Buffer.alloc(12 + n.length + t.length)
    b.writeUInt16LE(1, 0); b.writeUInt16LE(3, 2); b.writeUInt32LE(n.length, 4); n.copy(b, 8)
    b.writeUInt32LE(t.length, 8 + n.length); t.copy(b, 12 + n.length)
    const ws = new WebSocket(`ws://127.0.0.1:${port}/ws`), c = { id: 0, body: new Map() }
    ws.binaryType = 'arraybuffer'
    c.leave = () => new Promise((r) => { ws.addEventListener('close', r); ws.close() })
    const timer = setTimeout(() => reject(Error('join timeout')), 8000)
    ws.addEventListener('open', () => ws.send(b))
    ws.addEventListener('message', (e) => {
      const p = Buffer.from(e.data), type = p.readUInt16LE(0)
      if (type === 2) c.id = p.readUInt32LE(10)
      else if (type === 5) { const s = decodeSpawn(p.subarray(2)); c.body.set(s.entityId, s.body) }
      if (c.id && c.body.has(c.id)) { clearTimeout(timer); resolve(c) }
    })
    ws.addEventListener('close', () => reject(Error('closed')))
  })
}
const sees = async (c, id, want) => { for (let i = 0; i < 60 && c.body.get(id) !== want; i++) await sleep(50); return c.body.get(id) === want }

const B = 'char.player~B082008', C = 'char.player.f~C021049', D = 'char.player~D032060', MIX = 'char.player~D045040'
try {
  await start()
  const run = Date.now().toString(36).slice(-6), login = { email: `t61-${run}@example.com`, password: 'orbital-insertion' }
  await api('/api/register', 'POST', login)
  const s = (await api('/api/game-login', 'POST', login)).body.session
  const make = (name, body) => api('/api/characters', 'POST', { name: `${name} ${run}`, body }, s)
  const list = async () => new Map((await api('/api/characters', 'GET', null, s)).body.map((x) => [x.token, x]))

  // 1
  const made = []
  for (const [n, body] of [['Ath', B], ['Cur', C], ['Hus', D]]) {
    const r = await make(n, body); made.push(r.body)
    check(`create ${body}`, r.status === 200 && r.body.body === body, `${r.status} ${r.body?.body ?? r.text}`)
  }
  for (const bad of ['char.player~B060050', 'char.player~C021049', 'char.player.f~B082008', 'char.player~B08200', 'char.player~B0820088', 'char.player~B-10050', 'npc.grunt~B082008']) {
    const r = await make('Bad', bad); check(`create refuses ${bad}`, r.status === 400, `${r.status} ${r.text}`)
  }
  const van = await make('Van', 'char.ubc')
  check('Vanguard is not a player body: an old client gets Athletic', van.body?.body === B, van.body?.body)
  const [a, c, d] = made

  // 2
  let ga = await join_(a.token), gc = await join_(c.token), gd = await join_(d.token)
  for (const [who, g] of [['Athletic', ga], ['Curvy', gc], ['Husky', gd]]) {
    const ok = await sees(g, ga.id, B) && await sees(g, gc.id, C) && await sees(g, gd.id, D)
    check(`${who} sees all three builds`, ok, [...g.body.values()].filter((x) => x?.includes('~')).join(' '))
  }

  // 3, 4
  let r = await api(`/api/characters/${d.token}`, 'PATCH', { build: MIX }, s)
  check('edit a build while its owner plays', r.status === 200 && (await list()).get(d.token).body === MIX, `${r.status} ${r.text.slice(0, 60)}`)
  await gd.leave(); await sleep(1500)
  check('the disconnect save does not undo it', (await list()).get(d.token).body === MIX)
  gd = await join_(d.token)
  check('it comes back in the new build', gd.body.get(gd.id) === MIX, gd.body.get(gd.id))
  check('both others see the new build', await sees(ga, gd.id, MIX) && await sees(gc, gd.id, MIX), `${ga.body.get(gd.id)} ${gc.body.get(gd.id)}`)
  check('it still sees theirs', await sees(gd, ga.id, B) && await sees(gd, gc.id, C))

  // 5
  for (const bad of [C, 'char.player~D060050', 'char.player', 'char.ubc', 'char.player~D04504']) {
    r = await api(`/api/characters/${d.token}`, 'PATCH', { build: bad }, s)
    check(`edit refuses ${bad}`, r.status === 400 && (await list()).get(d.token).body === MIX, `${r.status} ${r.text}`)
  }
  r = await api(`/api/characters/${d.token}`, 'PATCH', { hair: 'hair.buzzed' }, s)
  const row = (await list()).get(d.token)
  check('an edit of the hair keeps the build', r.status === 200 && row.body === MIX && row.hair === 'hair.buzzed', `${row.body} ${row.hair}`)

  // 6
  await Promise.all([ga, gc, gd].map((g) => g.leave())); await stop(); await start()
  const after = await list()
  check('builds survive a server restart', after.get(a.token).body === B && after.get(c.token).body === C && after.get(d.token).body === MIX)
  ga = await join_(a.token); gd = await join_(d.token)
  check('and are what the world shows', ga.body.get(ga.id) === B && await sees(ga, gd.id, MIX) && await sees(gd, ga.id, B))
  await Promise.all([ga, gd].map((g) => g.leave()))
} catch (e) { check('ran to the end', false, e.message) } finally { await stop(); rmSync(dir, { recursive: true, force: true }) }
console.log(`OVERALL: ${failed ? 'FAIL' : 'PASS'}`)
process.exit(failed ? 1 : 0)
