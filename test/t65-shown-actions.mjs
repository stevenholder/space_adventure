#!/usr/bin/env node
/**
 * `act` (#496, docs/MOVES.md "Shown actions") on a live server: somebody who
 * stands by is told of a reload, a thrown charge, a drop, and work
 * that starts and stops, a gesture, and of nothing that was refused.
 *
 *   make harness ARGS="t65"
 */
import { MSG, EVENT, OP, ACT, decodeAct, decodeEvent, frame } from './lib/wire.mjs'
import { play, until, sleep } from './lib/pilot.mjs'

const checks = []
const check = (name, ok, detail = '') => {
  checks.push(!!ok)
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? '  ' + detail : ''}`)
}
const run = Date.now()
const doer = play('Doer', `t65-a-${run}`), other = play('Other', `t65-b-${run}`)
const acts = []
other.ws.addEventListener('message', (ev) => {
  const b = Buffer.from(ev.data)
  if (b.readUInt16LE(0) !== MSG.EVENT) return
  const e = decodeEvent(b.subarray(2))
  if (e.eventId === EVENT.ACT && e.entityId === doer.id) acts.push(decodeAct(e.data))
})
await until(() => doer.me() && other.me() && doer.defs)
const next = async (ms = 1500) => { await until(() => acts.length, ms); return acts.shift() }
const show = (a) => a ? JSON.stringify(a) : 'nothing'

await doer.cmd(OP.EQUIP, { slot: 'primary', item: 'weapon.pulse' })
const secs = doer.defs.items['weapon.pulse'].weapon.reload_time
await doer.cmd(OP.RELOAD)
const reload = await next()
check('a reload, and how long it takes', reload?.kind === ACT.RELOAD && Math.abs(reload.ticks - secs * 20) <= 1, show(reload))
await sleep(secs * 1000 + 200)
const full = await doer.cmd(OP.RELOAD)
check('a full magazine shows nothing', full?.status === 0 && !await next(400))

const none = await doer.cmd(OP.USE, { item: 'consumable.medkit' })
check('a refused use shows nothing', none?.status !== 0 && !await next(400))
const thrown = await doer.cmd(OP.USE, { item: 'throw.frag' })
const toss = await next()
check('a thrown charge', thrown?.status === 0 && toss?.kind === ACT.THROW && toss.detail === 'throw.frag', show(toss))

const dropped = await doer.cmd(OP.DROP, { item: 'ammo.cell', qty: 1 })
const reach = await next()
check('a hand to the ground', dropped?.status === 0 && reach?.kind === ACT.REACH, show(reach))

for (const id of ['dance', 'yes', 'no', 'fold_arms', 'talk', 'phone']) {
  const sent = await doer.cmd(OP.EMOTE, { id })
  const seen = await next()
  check(`the gesture ${id}`, sent?.status === 0 && seen?.kind === ACT.EMOTE && seen.detail === id, show(seen))
}
const unknown = await doer.cmd(OP.EMOTE, { id: 'moonwalk' })
check('and none that does not exist', unknown?.status !== 0 && !await next(400), unknown?.raw)

// Work: five parts by hand, one channel, which ends when they walk off.
const began = await doer.cmd(OP.CRAFT, { npc: 0, recipe: 'recipe.mat.parts', qty: 5 })
const work = await next()
check('work begins', began?.status === 0 && work?.kind === ACT.WORK && work.detail === 'craft' && work.ticks > 80, `${began?.raw} ${show(work)}`)
await sleep(1300)
const busy = await doer.cmd(OP.EMOTE, { id: 'dance' })
check('no gesture with the hands full', busy?.status !== 0 && !acts.length, busy?.raw)
check('it is one job, not one for each part', !acts.length, show(acts[0]))
doer.steer = () => [[0, 1, doer.me().pos[2], 0, -doer.me().pos[0]], 0]
const over = await next(3000)
check('and is over when they walk off', over?.kind === ACT.STOP, show(over))

doer.ws.close(); other.ws.close()
const failed = checks.filter((ok) => !ok).length
console.log(failed ? `t65: ${failed} of ${checks.length} FAILED` : `t65: all ${checks.length} PASS`)
process.exit(failed ? 1 : 0)
