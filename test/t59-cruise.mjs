#!/usr/bin/env node
/**
 * The cruise drive between worlds (docs/GDD.md "Cruise drive", C273, C274,
 * C278 to C281): four ships leave Haven side by side. Ada takes a crew of three
 * to a home world, Ben flies to the contested world, Cid to the sun; Dot tries
 * the drive where it must not start, cruises a little, comes home over the
 * border, goes out again and loses the line in cruise. The rule itself is
 * diffed in t25.
 *
 *   make harness-mesh ARGS="--gateway t59"
 *
 * With GODOT set one of Ada's passengers is the game's own client, and another
 * client flies by itself through a proxy with 100 ms of delay and jitter (C276),
 * with the pilot's own key, and reads its screen (C281).
 * PART=<names>: only some of ada,ben,cid,dot,eve. Needs guests, and SA_START
 * with ship.v1.
 */
import { readFileSync, writeFileSync } from 'node:fs'
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { FLAG, OP, len3 } from './lib/wire.mjs'
import { play, until, sleep, sub, flyAlong, cruiseAlong, shipsOf, boardShip, unlock, still } from './lib/pilot.mjs'

const places = JSON.parse(readFileSync(new URL('../server/data/haven/system.json', import.meta.url))).places
const space = places.find((p) => p.id === 'space')
const CLEAR = 1250, SLOW = 81 // GDD
const zones = [...places.filter((p) => p !== space).map((p) => ({ id: p.id, at: sub(p.origin, space.origin), enter: p.enter, r: p.enter + CLEAR })),
  { id: 'the station', at: space.stations[0].pos, r: 1000 }]
const zone = (id) => zones.find((z) => z.id === id)
const checks = []
const children = []
process.on('exit', () => children.forEach((p) => p.kill()))
const check = (name, ok, detail = '') => { checks.push({ name, ok: !!ok, detail }); console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`) }
const run = Date.now()
const url = `ws://127.0.0.1:${process.env.SA_PORT ?? 18300}/ws`
const phases = (c) => c.phases.map((p) => p.phase + (p.reason ? ':' + p.reason : '')).join()
const arrived = (c, n = 1) => until(() => c.phases.filter((p) => p.phase === 'arrive').length >= n, 90000)
const cruising = (c) => !!((c.ship()?.flags ?? 0) & FLAG.CRUISING)
const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`

function godot (name, ...flags) {
  const p = spawn(process.env.GODOT, ['--headless', '--path', fileURLToPath(new URL('../client/godot', import.meta.url)), '--',
    '-token', `t59-${name}-${run}`, '-rigName', name, '-mesh', '-rigTravel', '1', '-quitAfter', '400', ...flags], { stdio: ['ignore', 'pipe', 'pipe'] })
  children.push(p)
  const g = { out: '', code: undefined }
  p.stdout.on('data', (d) => { g.out += d }); p.stderr.on('data', (d) => { g.out += d })
  p.on('exit', (code) => { g.code = code })
  g.done = async (ms) => {
    await until(() => g.code !== undefined, ms)
    if (g.code === undefined) p.kill()
    console.log(g.out.split('\n').filter((l) => /travel:|unhandled|malformed|SCRIPT ERROR/.test(l)).map((l) => `  ${name}: ${l}`).join('\n'))
    return g.code === 0 && !/unhandled|malformed|SCRIPT ERROR/.test(g.out)
  }
  return g
}

/** The pads, for one pilot at a time: parked ships stand in each other's way. Returns what frees them. */
let turn = Promise.resolve()
async function pads () {
  const before = turn
  let free
  turn = new Promise((resolve) => { free = resolve })
  await before
  return free
}

/** Sits in the own ship. Watches it from then on: fast in a zone, or a jump. */
async function pilot (name) {
  const free = await pads()
  const c = play(name, `t59-${name}-${run}`)
  c.name = name
  c.accepts = true
  await until(() => c.me())
  if (!await boardShip(c, await until(() => shipsOf(c, name).pop()))) { check(`${name} sits in the ship`, false, `${c.seats.at(-1)?.result}`); free(); return null }
  let was = c.ship().pos
  const pad = was
  c.pos = () => (was = c.ship()?.pos ?? was) // at a border the ship is unknown for a moment
  c.fast = []
  c.top = 0
  let last = 0
  c.watch = setInterval(() => {
    const s = c.ship()
    if (s && len3(sub(s.pos, pad)) > 100) free()
    if (!s || c.tick === last || c.phases.filter((p) => p.phase === 'arrive').length % 2 === 0) return
    last = c.tick
    const v = len3(s.vel)
    c.top = Math.max(c.top, v)
    for (const z of zones) if (v > SLOW && len3(sub(s.pos, z.at)) < z.r) c.fast.push(`${v.toFixed(0)} m/s near ${z.id}`)
  }, 20)
  return c
}
async function leave (c, n = 1) {
  c.steer = flyAlong(c, c.pos)
  return arrived(c, n)
}

/** From Haven's border to the border of a world: closed, or open and without a host here. */
async function trip (c, id, reason) {
  const from = performance.now(), n = c.phases.length
  c.steer = cruiseAlong(c, () => sub(zone(id).at, c.pos()))
  const at = await until(() => c.phases.slice(n).find((p) => p.phase === 'refused'), 400000)
  const s = ((at?.at ?? performance.now()) - from) / 1000
  check(`${c.name} cruises to ${id} in 2 to 5 minutes`, at?.reason === reason && s >= 120 && s <= 300, `${clock(s)}, at most ${c.top.toFixed(0)} m/s, ${phases(c)}`)
  check(`${c.name} is never fast in a zone`, !c.fast.length && c.top > 1500, c.fast.slice(0, 3).join())
  // Refused on the approach; then it flies on to the border, and is held there.
  await until(() => len3(sub(c.pos(), zone(id).at)) < zone(id).enter, 30000)
  await sleep(3000)
  check(`${c.name} is stopped at its border`, Math.abs(len3(sub(c.ship().pos, zone(id).at)) - zone(id).enter) < 150 && !cruising(c), `${len3(sub(c.ship().pos, zone(id).at)).toFixed(0)} m of ${zone(id).enter}`)
}

const flights = {
  async ada () {
    const ada = await pilot('ada')
    if (!ada) return
    const ship = ada.ship().id
    const cy = play('cy', `t59-cy-${run}`)
    let bo, game
    if (process.env.GODOT) game = godot('bo', '-serverUrl', url, '-rigPassenger', 'ada', '-rigCruise')
    else bo = play('bo', `t59-bo-${run}`)
    const idOf = (name) => [...ada.spawns.values()].find((s) => s.entityType === 1 && s.data.split('\0')[0] === name)?.entityId
    await until(() => cy.me() && cy.spawns.has(ship))
    await unlock(ada, ship) // they ride along without being in her party
    const seated = [await boardShip(cy, ship, 3), bo ? await until(() => bo.me() && bo.spawns.has(ship)) && await boardShip(bo, ship, 2) : true]
    if (game) {
      await until(() => idOf('bo'), 60000)
      for (let i = 0; i < 60 && !ada.party.some((m) => m.name === 'bo'); i++) { await ada.cmd(OP.PARTY_INVITE, { target: idOf('bo') }); await sleep(1000) }
      seated[1] = await until(() => ada.ents.get(idOf('bo'))?.parentId === ship, 40000)
    }
    check('ada has a crew of three', seated.every(Boolean), seated.map(Boolean).join())
    await leave(ada)
    await sleep(500)
    // Both wires in the same tick: the same ship, drive and all.
    const mine = new Map(), theirs = new Map()
    const note = setInterval(() => { for (const [c, m] of [[ada, mine], [cy, theirs]]) if (c.ship()) m.set(c.tick, JSON.stringify([c.ship().pos, c.ship().flags])) }, 10)
    await trip(ada, 'tidemark', 'unavailable')
    clearInterval(note)
    const both = [...mine.keys()].filter((t) => theirs.has(t)), other = both.filter((t) => mine.get(t) !== theirs.get(t))
    check('a passenger is told the same ship in every tick', both.length > 1500 && !other.length, `${both.length} ticks, ${other.length} differ`)
    const aboard = [cy, ...(bo ? [bo] : [])]
    check('the crew arrives together', aboard.every((c) => c.ship()?.id === ada.ship().id && c.closed === null && len3(sub(c.ship().pos, ada.ship().pos)) < 10))
    if (game) check('the game rode along: it saw the drive run and stop, in its seat', await game.done(30000) && +game.out.match(/cockpit moves ([\d.]+) mm/)?.[1] < 5)
  },
  async ben () { const c = await pilot('ben'); if (c && await leave(c)) await trip(c, 'conflict', 'unavailable') },
  async cid () { const c = await pilot('cid'); if (c && await leave(c)) await trip(c, 'sun', 'hot') },
  async dot () {
    let dot = await pilot('dot')
    if (!dot) return
    // C281: over Haven, in Haven's place and then in the zone around it.
    let bits = 0
    const seen = setInterval(() => { bits |= (dot.ship()?.flags ?? 0) & (FLAG.CRUISING | FLAG.CHARGING) }, 20)
    const out = () => dot.pos()
    dot.steer = cruiseAlong(dot, out)
    await arrived(dot)
    await until(() => len3(out()) > zone('haven').r - 100, 40000)
    clearInterval(seen)
    check('the drive starts neither over Haven nor in the zone around it', bits === 0 && len3(out()) < zone('haven').r, `${len3(out()).toFixed(0)} m, bits ${bits}`)
    const side = () => sub(zone('tidemark').at, dot.pos())
    dot.steer = cruiseAlong(dot, side)
    check('beyond it does', await until(() => cruising(dot), 30000))
    await until(() => len3(dot.ship().vel) > 1000, 60000)
    const fast = len3(dot.ship().vel)
    dot.steer = still // the key off, and the nose around
    await sleep(2200)
    check('out by key, slow in 2 s', fast > 1000 && len3(dot.ship().vel) < SLOW && !cruising(dot), `${fast.toFixed(0)} to ${len3(dot.ship().vel).toFixed(1)} m/s`)
    const gone = len3(dot.ship().pos), n = dot.phases.length
    dot.steer = cruiseAlong(dot, () => dot.pos().map((x) => -x))
    await arrived(dot, 2)
    await sleep(700)
    check('home over the border as before', phases({ phases: dot.phases.slice(n) }) === 'approach,hold,arrive' && dot.ship() && len3(dot.ship().pos) < 2850 && !dot.fast.length, `from ${gone.toFixed(0)} m, ${phases(dot)} ${dot.fast.slice(0, 3)}`)
    await sleep(3000)
    // C279: out again, and the line breaks.
    check('and out again', await leave(dot, 3))
    dot.steer = cruiseAlong(dot, side)
    await until(() => cruising(dot) && len3(dot.ship().vel) > 1000, 60000)
    const speed = len3(dot.ship().vel), left = dot.ship().pos
    clearInterval(dot.watch)
    dot.ws.close(1000)
    await sleep(2500)
    dot = play('dot', `t59-dot-${run}`)
    await until(() => dot.ship(), 5000)
    const now = dot.ship() && len3(dot.ship().vel)
    check('a broken line in cruise leaves a slow ship', speed > 1000 && dot.ship() && now < SLOW && !cruising(dot), dot.ship() && `${speed.toFixed(0)} to ${now.toFixed(1)} m/s, ${len3(sub(dot.ship().pos, left)).toFixed(0)} m on`)
  },
  // The game flies itself, with the line of somebody far away.
  async eve () {
    if (!process.env.GODOT) return
    const port = Number(process.env.SA_PROXY_PORT ?? 18301)
    const line = spawn('node', [fileURLToPath(new URL('./lib/proxy.mjs', import.meta.url)), String(port), '127.0.0.1', String(process.env.SA_PORT ?? 18300), '50', '30'], { stdio: 'ignore' })
    children.push(line)
    await sleep(500)
    const free = await pads()
    const game = godot('eve', '-serverUrl', `ws://127.0.0.1:${port}/ws`, '-rigCruise', 'tidemark')
    until(() => /approach space/.test(game.out) || game.code !== undefined, 90000).then(free)
    const ok = await game.done(390000), num = (re) => Number(game.out.match(re)?.[1] ?? NaN)
    line.kill()
    check('the game cruises to tidemark through delay and jitter', ok && num(/top (\d+) m\/s/) > 1500)
    check('its ship does not move against the cockpit', num(/cockpit moves ([\d.]+) mm/) < 5, `${num(/cockpit moves ([\d.]+) mm/)} mm`)
    check('slow in 2 s, and in the zone', num(/ to ([\d.]+) m\/s in 2 s/) < SLOW && /slow in the zone/.test(game.out))
    check('it says why the drive will not start near Haven', /before that it says: .*Too close to Haven/.test(game.out))
    const [, said, was] = game.out.match(/said (\d+) s were left, it was (\d+); the key is off/) ?? []
    check('the time left on its screen is right, and the key goes off by itself', Math.abs(said - was) <= 6, `said ${said} s, was ${was}`)
    check('slow again, it flies as before', num(/slow, jump (-?[\d.]+) m/) < 8, `${num(/slow, jump (-?[\d.]+) m/)} m beyond its speed`)
  },
}
// Off the pads one after another, then side by side.
const part = (process.env.PART ?? 'eve,ben,cid,dot,ada').split(',')
await Promise.all(part.map((k) => flights[k]()))

const bad = checks.filter((c) => !c.ok).length
writeFileSync(new URL('./out/t59-cruise.json', import.meta.url), JSON.stringify({ checks, overall: bad ? 'FAIL' : 'PASS' }, null, 1) + '\n')
console.log(`OVERALL: ${bad ? 'FAIL' : 'PASS'} (${checks.length} checks)`)
process.exit(bad ? 1 : 0)
