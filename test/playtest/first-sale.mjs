// #172. Reprice the two playtest scripts from game data. This is an accounting
// model, not movement simulation. Seconds exclude movement, UI and skill bonuses.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'

const read = file => readFileSync(new URL(file, import.meta.url), 'utf8')
const data = name => JSON.parse(read('../../server/data/' + name + '.json'))
const byId = name => Object.fromEntries(data(name)[name].map(row => [row.id, row]))
const nodes = byId('nodes'), recipes = byId('recipes'), items = byId('items')
const mission = byId('missions')['mission.first_scrap']
const shop = byId('npcs')['npc.quartermaster'].stock
const spawn = data('zones/spawn').entities
const loot = data('loot').tables
const wreck = nodes['node.wreck']
const gloves = 'armor.gloves.scout'
const price = shop.find(row => row.item === gloves).price
// Starter defaults. Fail if the server assumptions drift.
assert.match(read('../../server/internal/defs/defs.go'), /const SellRate = 0\.5\b/)
assert.match(read('../../server/internal/server/gather.go'), /handGatherMult\s*= 3\.0\b/)
assert.match(read('../../server/internal/sim/armor.go'), /CarryBase\s*= 40\.0\b/)
const unit = id => Math.floor(items[id].value * 0.5)
assert.deepEqual([data('planets').planets[0].seed, data('items').start_credits,
  price, mission.reward, mission.count], [1337, 0, 120, 180, 10])
assert.deepEqual([unit('mat.ore.iron'), unit('mat.carbon'), unit('mat.steel')], [3, 2, 12])

function route(name, initialWait) {
  let time = 0, idle = 0, ready = initialWait, credits = 0, peak = 0
  let pulls = 0, paidMission = false, equipped = false, purchase
  const bag = {}
  const change = (item, delta) => {
    bag[item] = (bag[item] ?? 0) + delta
    assert.ok(bag[item] >= 0, item + ' shortage')
    const kg = Object.entries(bag).reduce((n, [id, qty]) => n + qty * items[id].weight, 0)
    peak = Math.max(peak, kg)
    assert.ok(kg <= 40.3, 'over starter capacity')
  }
  for (const line of read(name + '.pt').split(/\r?\n/)) {
    const [op, id, arg] = line.trim().split(/\s+/)
    if (op === 'gather') {
      const node = nodes['node.' + arg], count = Number(id)
      assert.ok(count <= spawn.filter(x => x.def === node.id).length * node.yields)
      if (node === wreck) {
        assert.equal(count, wreck.yields)
        const wait = Math.max(0, ready - time)
        idle += wait
        time += wait + count * wreck.channel * 3
        ready = time + wreck.respawn
        pulls += count
        change('mat.scrap', count) // one per hand pull
      } else {
        assert.ok(equipped)
        const [drop] = loot[node.loot]
        assert.equal(drop.chance, 1)
        change(drop.item, drop.qty * count)
        time += count * node.channel * items['tool.drill.crude'].gather_mult
      }
    } else if (op === 'craft') {
      const recipe = recipes[id], n = Number(arg)
      for (const input of recipe.inputs) change(input.item, -input.qty * n)
      change(recipe.output.item, recipe.output.qty * n)
      time += recipe.seconds * n
    } else if (op === 'equip' && id === 'tool.drill.crude') {
      equipped = bag[id] === 1
    } else if (op === 'mturnin') {
      assert.equal(id, mission.id)
      change(mission.item, -mission.count)
      credits += mission.reward
      paidMission = true
    } else if (op === 'sell') {
      change(id, -Number(arg))
      credits += unit(id) * Number(arg)
    } else if (op === 'buy') {
      assert.equal(id, gloves)
      assert.ok(credits >= price)
      purchase = time
      change(id, 1)
      credits -= price
    }
  }
  const iron = bag['mat.ore.iron'], carbon = bag['mat.carbon']
  const ingot = recipes['recipe.mat.ingot.iron'], steel = recipes['recipe.mat.steel']
  const units = (recipe, item) => recipe.inputs.find(row => row.item === item).qty
  const potential = Math.min(
    Math.floor(iron / units(ingot, 'mat.ore.iron') / units(steel, 'mat.ingot.iron')),
    Math.floor(carbon / units(steel, 'mat.carbon')))
  return {pulls, idle, purchase, peak, credits, iron, carbon, potential, paidMission}
}

assert.equal(price - 20 * unit('mat.ore.iron') - 10 * unit('mat.carbon'), 40)
for (const wait of [0, wreck.respawn]) {
  const standard = route('stage1', wait), alternative = route('stage1_sale', wait)
  assert.deepEqual(standard, {pulls: 20, idle: 44.5 + wait, purchase: 300 + wait, peak: 40,
    credits: 72, iron: 16, carbon: 10, potential: 8, paidMission: true})
  assert.deepEqual(alternative, {pulls: 10, idle: wait, purchase: 235 + wait, peak: 36,
    credits: 0, iron: 2, carbon: 2, potential: 1, paidMission: false})
  console.log({wait, standard, alternative})
}
