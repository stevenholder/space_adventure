#!/usr/bin/env node
/**
 * The line in front of a full place (docs/PLAYER-LIMITS.md "Arriving at a full
 * place"), through a gateway and two hosts: open space takes one, Ann is there,
 * and two more ships want in. They hover near the border and keep their places;
 * Ann leaves, the first has a minute to come and crosses, the second moves up.
 * With GODOT set the first of them is the real client; SHOTS=<dir>, with a
 * display: pictures of its flight.
 *
 *   make harness-mesh ARGS="--gateway t67"
 *
 * Needs guests, SA_START with ship.v1, and SA_LIMITS_FILE with
 * {"places": {"space": {"cap": 1, "reserve": 0}}}.
 */
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { MSG, ACTION, TYPE_SHIP, encodeBoard, frame, norm3, len3, dot3 } from './lib/wire.mjs'
import { play, until, flyAlong, flyAt, sleep, sub } from './lib/pilot.mjs'

let fails = 0
const check = (name, ok, detail = '') => {
  if (!ok) fails++
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`)
}
const run = Date.now()

/** Logs in, walks to its own ship and flies straight up. */
async function takeOff (name) {
  const c = play(name, `t67-${name}-${run}`, '?mesh=1&delta=1&queue=1')
  await until(() => c.me())
  const ship = await until(() => [...c.spawns.values()].filter((s) => s.entityType === TYPE_SHIP && s.data.endsWith(name)).map((s) => s.entityId).pop())
  const near = () => len3(sub(c.ents.get(ship).pos, c.me().pos))
  c.steer = () => {
    const p = c.me().pos, up = norm3(p), d = sub(c.ents.get(ship).pos, p), k = dot3(d, up)
    return [[0, near() > 5 ? 1 : 0, ...norm3(d.map((x, i) => x - k * up[i]))], ACTION.SPRINT]
  }
  await until(() => near() <= 5, 20000)
  c.ws.send(frame(MSG.BOARD, encodeBoard(ship, 1)))
  await until(() => c.seats.length)
  c.mode = 1
  c.steer = flyAlong(c, () => c.ship().pos)
  return c
}
const hover = async (c) => { const at = (await until(() => c.ship())).pos; c.steer = flyAt(c, () => [0, 0, 0], at) }
const line = (c) => c.queues.at(-1)
const arrived = (c) => c.phases.some((p) => p.phase === 'arrive')

const ann = await takeOff('Ann')
check('the first ship is let into space', await until(() => arrived(ann), 60000))
await hover(ann)

let bo = null, client = null, said = ''
if (process.env.GODOT) {
  const shots = process.env.SHOTS
  client = spawn(process.env.GODOT, [...(shots ? ['--resolution', '1600x900'] : ['--headless']), '--path', fileURLToPath(new URL('../client/godot', import.meta.url)), '--', '-serverUrl',
    `ws://127.0.0.1:${process.env.SA_PORT}/ws`, '-token', `t67-Bo-${run}`, '-rigName', 'Bo', '-rigTravel', '1', '-quitAfter', '400', ...(shots ? ['-rigTravelShots', shots] : [])], { stdio: ['ignore', 'pipe', 'pipe'] })
  for (const s of [client.stdout, client.stderr]) s.on('data', (d) => { said += d })
  check('the real client waits at the border', await until(() => said.includes('line: 1 of 1 into space'), 260000)) // it loads slowly on a busy machine
} else {
  bo = await takeOff('Bo')
  check('the next waits, first in line', await until(() => line(bo)?.position === 1, 60000) && line(bo).for === 'arrival' && line(bo).place === 'space', JSON.stringify(line(bo)))
  check('and was told once that space is full', bo.phases.map((p) => p.phase + ':' + p.reason).join() === 'refused:full')
  await hover(bo)
}
const cy = await takeOff('Cy')
check('the third stands behind it', await until(() => line(cy)?.position === 2, 60000) && line(cy).of === 2, JSON.stringify(line(cy)))
await hover(cy)
await sleep(17000) // longer than a ship is remembered that does not ask again
check('both keep their places while they hover', line(cy).position === 2 && (client ? !said.includes('0 of') : line(bo).position === 1), JSON.stringify(line(cy)))

ann.ws.close()
if (client) check('its turn comes', await until(() => said.includes('line: 0 of 0 into space, 60 s'), 30000))
else {
  check('its turn comes, with a minute to go', await until(() => line(bo).position === 0, 30000) && line(bo).seconds === 60, JSON.stringify(line(bo)))
  await sleep(6000)
  check('the room is kept while it hovers', bo.phases.at(-1).phase === 'approach', bo.phases.map((p) => p.phase).join())
  bo.steer = flyAlong(bo, () => bo.ship().pos)
}
check('it crosses on the connection it has', client ? await until(() => /travel: arrive space/.test(said), 60000) : await until(() => arrived(bo), 60000) && bo.hellos === 1 && bo.closed === null)
check('the third moves up, and is not let in', await until(() => line(cy).position === 1, 20000) && !arrived(cy), JSON.stringify(line(cy)))

for (const c of [bo, cy]) c?.ws.close()
if (client) { client.kill(); if (fails) console.log(said.split('\n').filter((l) => /line:|travel:|boot:/.test(l)).join('\n')) }
console.log(`OVERALL: ${fails ? 'FAIL' : 'PASS'}`)
process.exit(fails ? 1 : 0)
