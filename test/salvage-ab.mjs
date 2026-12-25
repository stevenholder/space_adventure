// Normal-speed control/trial driver for issue 171. Run via salvage-ab.sh only.
import assert from 'node:assert/strict'
import { OP } from './lib/wire.mjs'
import { connect, wait, sleep, count, approach, gatherOnce, NODE_AIM } from './lib/refinery-client.mjs'

const [port, arm] = process.argv.slice(2)
const url = 'ws://127.0.0.1:' + port + '/ws'
const A = connect(url, 'Miner')
const B = connect(url, 'Observer')
const bag = async c => (await c.call(OP.INVENTORY, {})).body
try {
  for (const c of [A, B]) {
    assert(await wait(() => c.me() && c.defs && c.nearest('node.wreck').length, 15000))
    assert.equal(((await bag(c)).inventory ?? []).filter(s => s.item !== 'undersuit.standard').length, 0)
  }
  const node = A.nearest('node.wreck')[0]
  const atWreck = c => approach(c, node, 2, NODE_AIM)
  await atWreck(B)
  assert.equal((await B.call(OP.GATHER, { node })).status, 0)
  await sleep(400)
  assert.equal((await B.call(OP.GATHER_CANCEL, {})).status, 0)
  await sleep(500)
  assert.equal(count((await bag(B)).inventory, 'mat.scrap'), 0)
  assert.equal(B.lastXP('salvaging'), 0)
  assert.equal(A.ents.get(node).health, 10)
  const start = Date.now(), elapsed = () => Date.now() - start
  await atWreck(A)
  const setup = elapsed()
  let first, held = 0
  for (let i = 1; i <= 10; i++) {
    const { r, end, ms } = await gatherOnce(A, node)
    assert.equal(r?.status, 0, JSON.stringify(r))
    assert.equal(end?.item, 'mat.scrap')
    assert.equal(end.qty, 1)
    if (i === 1) {
      first = elapsed()
      assert.equal(r.body.duration, arm === 'control' ? 9 : 3)
    }
    held += ms
  }
  const ten = elapsed(), inventory = await bag(A)
  assert.equal(count(inventory.inventory, 'mat.scrap'), 10)
  // XP is flushed once per second.
  assert(await wait(() => A.lastXP('salvaging') === 150, 3000))
  assert.equal(B.lastXP('salvaging') ?? 0, 0, 'cancelled pull awarded delayed XP')
  const depleted = Date.now()
  assert(await wait(() => B.ents.get(node).health === 0))
  assert.equal((await B.call(OP.GATHER, { node })).body.reason, 'depleted')
  for (const [recipe, qty] of [['recipe.mat.parts', 2], ['recipe.tool.drill.crude', 1]]) {
    const from = A.crafts.length
    const r = await A.call(OP.CRAFT, { npc: 0, recipe, qty })
    assert.equal(r?.status, 0, JSON.stringify(r))
    assert(await wait(() => A.crafts.length >= from + qty, 12000))
    assert(A.crafts.slice(from).every(e => e.reason === 'done'))
  }
  assert.equal((await A.call(OP.EQUIP, { slot: 'tool', item: 'tool.drill.crude' })).status, 0)
  console.log(JSON.stringify({arm, setup, first, ten, held, equip: elapsed(), xp: A.lastXP('salvaging')}))
  const iron = A.nearest('node.ore.iron')[0]
  await approach(A, iron, 2, NODE_AIM)
  const g = await gatherOnce(A, iron)
  assert.equal(g.r.body.hand, false)
  assert.equal(g.r.body.duration, 4.5)
  assert.equal(g.end.item, 'mat.ore.iron')
  assert.equal(g.end.qty, 2)
  console.log(arm, 'tool ok, awaiting shared respawn')
  assert(await wait(() => B.ents.get(node)?.health === 10, 125000))
  const respawn = Date.now() - depleted
  assert(Math.abs(respawn - 120000) < 2500)
  console.log(JSON.stringify({arm, respawn, ironSeconds:g.r.body.duration, iron:g.end.qty}))
} finally {
  A.ws.close()
  B.ws.close()
}
