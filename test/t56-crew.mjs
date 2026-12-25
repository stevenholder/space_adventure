#!/usr/bin/env node
/**
 * Two friends fly from Haven to open space and back, each in their own ship
 * and in one party, while the party's third member stays at Haven and watches
 * (docs/SERVER-MESH.md "A party"). A player's ship has one seat (docs/SCOUT.md);
 * several people crossing in one hull is t60's shuttle.
 *
 *   make harness-mesh ARGS="--gateway t56"
 *   make mesh-up; make mesh-forward &  SA_PORT=18300 node test/t56-crew.mjs
 */
import { writeFileSync } from 'node:fs'
import { OP, len3 } from './lib/wire.mjs'
import { play, until, flyAlong, flyAt, boardShip, shipsOf, sleep, sub } from './lib/pilot.mjs'

const checks = []
const check = (name, ok, detail = '') => {
  checks.push({ name, ok: !!ok, detail })
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`)
}
const run = Date.now()
const bag = async (c) => JSON.stringify((await c.cmd(OP.INVENTORY))?.body?.inventory)
const phases = (c) => c.phases.map((p) => p.phase + (p.reason ? ':' + p.reason : '')).join()
const party = (c) => c.party.map((m) => `${m.name}${m.id ? '' : '?'}${m.place ? '>' + m.place : ''}${m.away ? '-' : ''}`).join()

const ada = play('ada', `t56-ada-${run}`)
const bo = play('bo', `t56-bo-${run}`)
const cy = play('cy', `t56-cy-${run}`)
bo.accepts = cy.accepts = true
const idOf = (c, name) => [...c.spawns.values()].find((s) => s.entityType === 1 && s.data.split('\0')[0] === name)?.entityId
const pilots = { ada, bo }
const ships = {}
await until(() => ada.me() && bo.me() && cy.me() && idOf(ada, 'bo') && idOf(ada, 'cy'), 30000)
for (const [name, c] of Object.entries(pilots)) ships[name] = await until(() => shipsOf(c, name).pop())
const before = { ada: await bag(ada), bo: await bag(bo) }

// ---- the party ---------------------------------------------------------------
for (const name of ['bo', 'cy']) {
  for (let i = 0; i < 20 && !ada.party.some((m) => m.name === name); i++) { await ada.cmd(OP.PARTY_INVITE, { target: idOf(ada, name) }); await sleep(500) }
}
check('three in a party', await until(() => ada.party.length === 3 && cy.party.length === 3, 5000), party(cy))
const sits = async (c, name) => check(`${name} sits in their ship`, ships[name] && await boardShip(c, ships[name]), `seat result ${c.seats.at(-1)?.result}`)
await sits(ada, 'ada')
if (checks.some((c) => !c.ok)) { console.log('\nOVERALL: FAIL'); process.exit(1) }

// ---- out, one behind the other -----------------------------------------------
const both = (f) => Object.entries(pilots).every(([name, c]) => f(c, name))
const aboard = (c, name) => c.ents.get(idOf(c, name))?.parentId === shipsOf(c, name)[0] && c.ents.get(idOf(c, name))?.seat === 1
const over = (n, ms) => until(() => both((c) => c.phases.filter((p) => p.phase === 'arrive').length >= n), ms)
const pad = ada.ship().pos
ada.steer = flyAlong(ada, () => ada.ship().pos)
await until(() => len3(sub(ada.ship().pos, pad)) > 100, 30000) // hers stands in the way to his
ada.steer = flyAt(ada, () => [0, 0, 0], pad) // and waits up there: far behind her he would cross when cy sees her no more
await sits(bo, 'bo')
if (checks.some((c) => !c.ok)) { console.log('\nOVERALL: FAIL'); process.exit(1) }
bo.steer = flyAlong(bo, () => bo.ship().pos)
await until(() => len3(sub(bo.ship().pos, pad)) > 40, 30000)
ada.steer = flyAlong(ada, () => ada.ship().pos)
await over(1, 90000)
await sleep(700)
check('both ships cross', both((c) => phases(c) === 'approach,hold,arrive' && c.ship()), `${phases(ada)} / ${phases(bo)}`)
check('out there each sees the other in their seat', both((c) => aboard(c, 'ada') && aboard(c, 'bo')))
const told = [...ada.spawns.values()].filter((s) => !s.data.startsWith('ship.shuttle'))
check('nobody else is out there, only the station\'s loaner', told.length === 5 && told.some((s) => s.data === 'ship.v1\0\0loaner'), `${ada.spawns.size} entities told`)
check('the party is still one', party(ada) === 'ada,bo,cy?>haven' && party(bo) === 'ada,bo,cy?>haven', `${party(ada)} / ${party(bo)}`)
check('cy sees them fly on, both in their seats', aboard(cy, 'ada') && aboard(cy, 'bo') && Object.values(ships).every((id) => cy.spawns.has(id) && len3(cy.ents.get(id).pos) > 2850), party(cy))
check('and knows where they are', await until(() => party(cy) === 'ada>space,bo>space,cy', 3000), party(cy))
const held = Object.values(pilots).map((c) => c.phases.find((p) => p.phase === 'arrive').at - c.phases.find((p) => p.phase === 'hold').at)
check('held for less than half a second', held.every((ms) => ms < 500), held.map((ms) => `${ms.toFixed(1)} ms`).join())

// ---- and back ----------------------------------------------------------------
for (const c of Object.values(pilots)) c.steer = flyAlong(c, () => c.ship().pos.map((x) => -x))
await over(2, 90000)
await sleep(700)
check('back at Haven, both in their seats', both((c, name) => len3(c.ship()?.pos ?? [9e9, 0, 0]) < 2850 && aboard(c, name)), `${phases(ada)} / ${phases(bo)}`)
check('all together again', await until(() => party(ada) === 'ada,bo,cy' && party(cy) === 'ada,bo,cy', 3000), party(ada))
check('to cy it was the same two ships all along', Object.entries(ships).every(([name, id]) => cy.spawns.has(id) && shipsOf(cy, name).length === 1))
check('the same bags', (await bag(ada)) === before.ada && (await bag(bo)) === before.bo)
check('one connection each', [ada, bo, cy].every((c) => c.hellos === 1 && c.closed === null))

const fails = checks.filter((c) => !c.ok).length
writeFileSync(new URL('./out/t56-crew.json', import.meta.url), JSON.stringify({ checks, overall: fails ? 'FAIL' : 'PASS' }, null, 1) + '\n')
console.log(`OVERALL: ${fails ? 'FAIL' : 'PASS'} (${checks.length} checks)`)
process.exit(fails ? 1 : 0)
