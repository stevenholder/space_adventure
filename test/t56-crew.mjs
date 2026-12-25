#!/usr/bin/env node
/**
 * A crew flies from Haven to open space and back, together and in one party,
 * while the party's third member stays at Haven and watches
 * (docs/SERVER-MESH.md "A crew", "A party"). The pilot and the watcher are on
 * the bare wire; with GODOT set the passenger is the game's own client.
 *
 *   make harness-mesh ARGS="--gateway t56"
 *   make mesh-up; make mesh-forward &  SA_PORT=18300 node test/t56-crew.mjs
 */
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { writeFileSync } from 'node:fs'
import { OP, len3 } from './lib/wire.mjs'
import { play, until, flyAlong, boardShip, shipsOf, sleep } from './lib/pilot.mjs'

const checks = []
const check = (name, ok, detail = '') => {
  checks.push({ name, ok: !!ok, detail })
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`)
}
const run = Date.now()
const url = `ws://127.0.0.1:${process.env.SA_PORT ?? 18300}/ws`
const bag = async (c) => JSON.stringify((await c.cmd(OP.INVENTORY))?.body?.inventory)
const phases = (c) => c.phases.map((p) => p.phase + (p.reason ? ':' + p.reason : '')).join()
const party = (c) => c.party.map((m) => `${m.name}${m.id ? '' : '?'}${m.place ? '>' + m.place : ''}${m.away ? '-' : ''}`).join()

const ada = play('ada', `t56-ada-${run}`)
await until(() => ada.me() && shipsOf(ada, 'ada').length)
const ship = shipsOf(ada, 'ada').pop()
const before = await bag(ada)
check('ada sits in her ship', await boardShip(ada, ship))

// ---- the others, and the party ---------------------------------------------
let bo, client
if (process.env.GODOT) {
  const p = spawn(process.env.GODOT, ['--headless', '--path', fileURLToPath(new URL('../client/godot', import.meta.url)), '--', '-serverUrl', url,
    '-token', `t56-bo-${run}`, '-rigName', 'bo', '-mesh', '-rigTravel', '1', '-rigPassenger', 'ada', '-quitAfter', '200'], { stdio: ['ignore', 'pipe', 'pipe'] })
  client = { out: '', code: undefined }
  p.stdout.on('data', (d) => { client.out += d }); p.stderr.on('data', (d) => { client.out += d })
  p.on('exit', (code) => { client.code = code })
} else {
  bo = play('bo', `t56-bo-${run}`)
  bo.accepts = true
}
const cy = play('cy', `t56-cy-${run}`)
cy.accepts = true
const idOf = (c, name) => [...c.spawns.values()].find((s) => s.entityType === 1 && s.data.split('\0')[0] === name)?.entityId
for (const name of ['bo', 'cy']) {
  await until(() => idOf(ada, name), 60000)
  // The game answers only once it is drawn: ask again until then.
  for (let i = 0; i < 60 && !ada.party.some((m) => m.name === name); i++) { await ada.cmd(OP.PARTY_INVITE, { target: idOf(ada, name) }); await sleep(1000) }
}
check('three in a party', await until(() => ada.party.length === 3 && cy.party.length === 3, 5000), party(cy))
if (bo) check('bo takes the seat beside her', await boardShip(bo, ship, 2), `seat result ${bo.seats.at(-1)?.result}`)
const boId = idOf(ada, 'bo')
check('bo is aboard', await until(() => ada.ents.get(boId)?.parentId === ship && ada.ents.get(boId)?.seat === 2, 40000))
if (checks.some((c) => !c.ok)) { console.log(client?.out.slice(-1500) ?? '', '\nOVERALL: FAIL'); process.exit(1) }

// ---- out, together ---------------------------------------------------------
const crew = () => { const b = ada.ents.get(idOf(ada, 'bo')); return b && b.parentId === ada.me()?.parentId && b.seat === 2 }
ada.steer = flyAlong(ada, () => ada.ship().pos)
await until(() => ada.phases.some((p) => p.phase === 'arrive'), 60000)
await sleep(700)
check('the ship crosses with both', phases(ada) === 'approach,hold,arrive' && ada.ship() && crew(), phases(ada))
check('nobody else is out there, only the station\'s loaner', [...ada.spawns.values()].filter((s) => !s.data.startsWith('ship.shuttle')).length === 4 && [...ada.spawns.values()].some((s) => s.data === 'ship.v1\0\0loaner'), `${ada.spawns.size} entities told`)
check('the party is still one', party(ada) === 'ada,bo,cy?>haven', party(ada))
check('cy sees it fly on, with both aboard', cy.spawns.has(ship) && cy.ents.get(boId)?.parentId === ship && len3(cy.ents.get(ship).pos) > 2850, party(cy))
check('and knows where they are', await until(() => party(cy) === 'ada>space,bo>space,cy', 3000), party(cy))
const held = ada.phases.find((p) => p.phase === 'arrive').at - ada.phases.find((p) => p.phase === 'hold').at
check('held for less than half a second', held < 500, `${held.toFixed(1)} ms`)

// ---- and back --------------------------------------------------------------
ada.steer = flyAlong(ada, () => ada.ship().pos.map((x) => -x))
await until(() => ada.phases.filter((p) => p.phase === 'arrive').length === 2, 90000)
await sleep(700)
check('back at Haven, both in their seats', len3(ada.ship()?.pos ?? [9e9, 0, 0]) < 2850 && crew(), phases(ada))
check('all together again', await until(() => party(ada) === 'ada,bo,cy' && party(cy) === 'ada,bo,cy', 3000), party(ada))
check('to cy it was one ship all along', cy.spawns.has(ship) && shipsOf(cy, 'ada').length === 1)
check('the same bag', (await bag(ada)) === before)
check('one connection each', ada.hellos === 1 && cy.hellos === 1 && ada.closed === null && cy.closed === null && (!bo || (bo.hellos === 1 && bo.closed === null)))
if (bo) check('bo was told the same', phases(bo).startsWith('approach,hold,arrive') && phases(bo).endsWith('hold,arrive'), phases(bo))
if (client) {
  await until(() => client.code !== undefined, 20000)
  console.log(client.out.split('\n').filter((l) => /travel:|unhandled|malformed|SCRIPT ERROR/.test(l)).map((l) => '  ' + l).join('\n'))
  const [, jump, frame] = client.out.match(/ride: jump ([\d.-]+) m, worst frame (\d+)/) ?? []
  check('the game rode along and kept seat and party', client.code === 0, `exit ${client.code}`)
  check('nothing went wrong in it', !/unhandled|malformed|not supported|SCRIPT ERROR/.test(client.out))
  check('its ship did not jump, no frame stood still', jump < 8 && frame < 200, `${jump} m beyond its speed, longest frame ${frame} ms`)
}

const fails = checks.filter((c) => !c.ok).length
writeFileSync(new URL('./out/t56-crew.json', import.meta.url), JSON.stringify({ checks, overall: fails ? 'FAIL' : 'PASS' }, null, 1) + '\n')
console.log(`OVERALL: ${fails ? 'FAIL' : 'PASS'} (${checks.length} checks)`)
process.exit(fails ? 1 : 0)
