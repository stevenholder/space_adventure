#!/usr/bin/env node
/**
 * The login line (docs/PLAYER-LIMITS.md "Logging in") through a gateway: a game
 * for three, with more who want in. Who waits hears where it stands and gets in
 * by itself, in the order they came; a lost connection and a second one keep the
 * place; who idles is sent away; a higher limit lets everybody in.
 * With GODOT set the real client is one of them.
 *
 *   make harness-mesh ARGS="--gateway t66"
 *
 * SA_LIMITS_FILE: the file the gateway and the hosts read, {"players": 3, "idle_minutes": 0.1}.
 */
import { spawn } from 'node:child_process'
import { writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { play, until, sleep } from './lib/pilot.mjs'

let fails = 0
const check = (name, ok, detail = '') => {
  if (!ok) fails++
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`)
}
const run = Date.now(), url = `ws://127.0.0.1:${process.env.SA_PORT}/ws`
const Q = '?mesh=1&delta=1&queue=1'
const come = (name, query = Q) => play(name, `t66-${name}-${run}`, query)
const busy = (c) => { c.steer = () => [[0, 0, Math.cos(Date.now() / 500), 0, Math.sin(Date.now() / 500)], 0]; return c }
const at = (c) => c.queues.at(-1)?.position ?? -1

const [ann, bo, cy] = ['Ann', 'Bo', 'Cy'].map((n) => busy(come(n)))
check('three are in, and hear of no line', await until(() => ann.me() && bo.me() && cy.me()) && ann.queues.length + bo.queues.length + cy.queues.length === 0)
await sleep(5500) // the gateway counts the world every 5 s

// ---- the line --------------------------------------------------------------
const old = come('Old', '?mesh=1&delta=1')
await until(() => old.closed)
check('a client that cannot wait is closed with 1013', old.closed === 1013, `${old.closed}`)

let client = null, said = ''
if (process.env.GODOT) {
  client = spawn(process.env.GODOT, ['--headless', '--path', fileURLToPath(new URL('../client/godot', import.meta.url)), '--', '-serverUrl', url,
    '-token', `t66-Dee-${run}`, '-rigName', 'Dee', '-quitAfter', '200'], { stdio: ['ignore', 'pipe', 'pipe'] })
  for (const s of [client.stdout, client.stderr]) s.on('data', (d) => { said += d })
  client.on('exit', () => { client.gone = true })
  check('the real client waits', await until(() => said.includes('line: 1 of 1 for game'), 40000))
}
const dee = client ? null : come('Dee')
if (dee) check('the fourth waits, first in line', await until(() => at(dee) === 1) && dee.queues[0].for === 'game', JSON.stringify(dee.queues[0]))
let eve = come('Eve')
await until(() => at(eve) === 2)
let fay = come('Fay')
check('those after it stand behind it', await until(() => at(eve) === 2 && at(fay) === 3) && fay.queues.at(-1).of === 3, JSON.stringify(fay.queues.at(-1)))
await sleep(1500)
check('who waits is not in the world, and its pings are answered', !eve.hellos && !eve.ents.size && eve.pongs > 0, `${eve.pongs} pongs`)

const lost = eve
eve = come('Eve') // the same character on another connection
check('a second connection takes the place over', await until(() => at(eve) === 2) && await until(() => lost.closed) && lost.closed === 4001, `closed ${lost.closed}`)

// ---- a turn ----------------------------------------------------------------
ann.ws.close()
const deeIn = () => client ? said.includes('line: our turn') : dee.me()
check('one leaves, and the first gets in on the connection it has', await until(deeIn, 45000) && !(dee?.closed))
check('the others move up', await until(() => at(eve) === 1 && at(fay) === 2, 8000), `${at(eve)}, ${at(fay)}`)
check('and are not let in', !eve.hellos && !fay.hellos)

// ---- idle ------------------------------------------------------------------
// Dee does nothing: warned after 6 s of that, sent away a minute later. Bo and
// Cy look around.
const from = Date.now()
if (dee) check('the idle one is warned', await until(() => dee.chat.some(([id, , text]) => id === 0 && text.includes('idle')), 40000))
const away = () => client ? client.gone : dee.closed
check('and sent away', await until(away, 110000), `${((Date.now() - from) / 1000).toFixed(0)} s`)
if (client) check('the client says why, and does not come back', said.includes('line: sent away for being idle'))
else check('with 4002', dee.closed === 4002, `${dee.closed}`)
check('the next gets in', await until(() => eve.me(), 45000) && busy(eve))
check('who does something stays', !bo.closed && !cy.closed)

// ---- the limit goes up -----------------------------------------------------
check('one still waits', await until(() => at(fay) === 1) && !fay.hellos, `position ${at(fay)}, ${fay.hellos} hellos`)
writeFileSync(process.env.SA_LIMITS_FILE, JSON.stringify({ players: 10 }))
check('a higher limit lets it in', await until(() => fay.me(), 20000))

for (const c of [bo, cy, eve, fay]) c.ws.close()
if (client && !client.gone) client.kill()
console.log(`OVERALL: ${fails ? 'FAIL' : 'PASS'}`)
process.exit(fails ? 1 : 0)
