// Executable design check for #190. Uses an isolated scratch DB, never a game save.
// Run with Node 22.13+ from any directory. No server or credentials required.
import assert from 'node:assert/strict'
import { DatabaseSync } from 'node:sqlite'
import { mkdtempSync, readFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { test } from 'node:test'

const data = name => JSON.parse(readFileSync(new URL('../server/data/' + name + '.json', import.meta.url)))
const recipe = data('recipes').recipes.find(r => r.id === 'recipe.weapon.sidearm')
const weapon = data('items').items.find(i => i.id === recipe.output.item)
assert.equal(recipe.station, 'bench')
assert.equal(recipe.output.qty, 1)
assert.equal(weapon.unique, true)
const kit = Object.fromEntries(recipe.inputs.map(({item, qty}) => [item, qty]))
const fresh = () => ({ step: 'salvage', bag: {}, held: {}, pistol: null,
  equipped: false, hits: 0, reloaded: false, loaded: 0, reserve: 0 })

// One process owns each active room. The revision also fences delayed writes
// from an earlier room after reconnect. Only committed state may be published.
class Host {
  rooms = new Map()
  constructor(path) {
    this.db = new DatabaseSync(path)
    this.db.exec(`
      CREATE TABLE IF NOT EXISTS player (id TEXT PRIMARY KEY, live TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS checkpoint (
        id TEXT PRIMARY KEY REFERENCES player(id) ON DELETE CASCADE,
        rev INTEGER NOT NULL, state TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS world (spot TEXT PRIMARY KEY, remaining INTEGER);
    `)
  }
  create(id, training) {
    this.db.exec('BEGIN')
    try {
      this.db.prepare('INSERT INTO player VALUES (?,?)').run(id, '{"credits":72,"ammo":9,"xp":43}')
      if (training) this.db.prepare('INSERT INTO checkpoint VALUES (?,0,?)').run(id, JSON.stringify(fresh()))
      this.db.exec('COMMIT')
    } catch (e) {
      this.db.exec('ROLLBACK')
      throw e
    }
  }
  snapshot(id) {
    return this.db.prepare('SELECT rev,state FROM checkpoint WHERE id=?').get(id)
  }
  enter(id, replay = false) {
    assert(this.db.prepare('SELECT 1 FROM player WHERE id=?').get(id), 'unknown character')
    assert(!this.rooms.has(id), 'already seated')
    const row = this.snapshot(id)
    if (!row && !replay) return 'planet'
    assert(!replay || !row, 'finish first run before replay')
    const state = row ? JSON.parse(row.state) : fresh()
    if (state.step === 'crafting') {
      state.bag = state.held
      state.held = {}
      state.step = 'bench'
    }
    state.loaded = state.reserve = 0
    const room = { id, replay, state, lastActivity: 0, rev: row?.rev ?? 0 }
    this.save(room, state)
    this.rooms.set(id, room)
    return room
  }
  save(room, state) {
    if (!room.replay) {
      const result = this.db.prepare('UPDATE checkpoint SET rev=rev+1,state=? WHERE id=? AND rev=?')
        .run(JSON.stringify({ ...state, loaded: 0, reserve: 0 }), room.id, room.rev)
      assert.equal(result.changes, 1, 'stale checkpoint')
    }
    room.rev++
    room.state = state
  }
  // Events represent validated server outcomes, never client-supplied facts.
  apply(room, event, value) {
    assert.equal(this.rooms.get(room.id), room, 'expired room')
    const s = structuredClone(room.state)
    switch (event) {
      case 'salvaged':
        assert.equal(s.step, 'salvage')
        s.bag = { ...kit }
        s.step = 'bench'
        break
      case 'start':
        assert.equal(s.step, 'bench')
        assert.deepEqual(s.bag, kit)
        s.held = s.bag
        s.bag = {}
        s.step = 'crafting'
        break
      case 'finished':
        assert.equal(s.step, 'crafting')
        assert.equal(room.rev, value, 'stale timer')
        assert.deepEqual(s.held, kit)
        s.held = {}
        s.pistol = { item: weapon.id, uid: room.rev + 1 }
        s.step = 'equip'
        break
      case 'equipped':
        assert.equal(s.step, 'equip')
        s.equipped = true
        s.step = 'range'
        break
      case 'refill':
        assert.equal(s.step, 'range')
        s.reserve = 2 * weapon.weapon.magazine - s.loaded
        break
      case 'reload':
        assert.equal(s.step, 'range')
        assert(s.reserve > 0 && s.loaded < weapon.weapon.magazine)
        {
          const moved = Math.min(s.reserve, weapon.weapon.magazine - s.loaded)
          s.reserve -= moved
          s.loaded += moved
        }
        s.reloaded = true
        break
      case 'hit':
        assert.equal(s.step, 'range')
        assert(s.loaded > 0 && [0,1,2].includes(value))
        s.loaded--
        s.hits |= 1 << value
        break
      case 'death':
      case 'recover':
        // Reconstitute the recorded entitlement in place, never append a grant.
        if (s.step === 'crafting') {
          s.held = {}
          s.step = 'bench'
        }
        if (s.step === 'bench') s.bag = { ...kit }
        s.loaded = s.reserve = 0
        break
      case 'skipConfirmed':
        assert(!['qualified','skipped'].includes(s.step))
        Object.assign(s, fresh(), { step: 'skipped' })
        break
      default: throw Error('unsupported station event')
    }
    if (s.hits === 7 && s.reloaded) {
      s.step = 'qualified'
      s.loaded = s.reserve = 0
    }
    // The live room can retain practice rounds. The checkpoint never does.
    this.save(room, s)
  }
  expire(now) {
    for (const room of this.rooms.values()) {
      if (now - room.lastActivity >= 900) this.leave(room)
    }
  }
  leave(room) {
    if (this.rooms.get(room.id) === room) this.rooms.delete(room.id)
  }
}

function fixture(t) {
  const dir = mkdtempSync(join(tmpdir(), 'station-190-'))
  const path = join(dir, 'model.sqlite')
  let host = new Host(path)
  t.after(() => {
    host.db.close()
    rmSync(dir, { recursive: true, force: true })
  })
  host.create('a', true)
  host.create('b', true)
  host.create('veteran', false)
  host.db.exec("INSERT INTO world VALUES ('motor',10)")
  return { host, restart() { host.db.close(); return (host = new Host(path)) } }
}

function publicState(h) {
  return [h.db.prepare('SELECT * FROM player ORDER BY id').all(),
    h.db.prepare('SELECT * FROM world ORDER BY spot').all()]
}

test('two simultaneous rooms, same motor, disconnect during craft, restart after output', t => {
  const f = fixture(t)
  const h = f.host
  const before = publicState(h)
  const a = h.enter('a'), b = h.enter('b')
  assert.throws(() => h.enter('a'), /already seated/)
  h.apply(a, 'salvaged')
  assert.deepEqual(b.state.bag, {})
  h.apply(b, 'salvaged')
  assert.deepEqual(a.state.bag, b.state.bag)
  assert.throws(() => h.apply(b, 'salvaged'))
  const other = h.snapshot('b')
  h.apply(a, 'start')
  const old = a.rev
  h.leave(a)
  assert.equal(h.rooms.size, 1)
  const resumed = h.enter('a')
  assert.deepEqual(resumed.state.bag, kit)
  assert.deepEqual(resumed.state.held, {})
  assert.throws(() => h.save(a, a.state), /stale checkpoint/)
  assert.throws(() => h.apply(a, 'finished', old), /expired room/)
  h.apply(resumed, 'start')
  assert.throws(() => h.apply(resumed, 'finished', old), /stale timer/)
  h.apply(resumed, 'finished', resumed.rev)
  const pistol = resumed.state.pistol
  const restarted = f.restart()
  const r = restarted.enter('a')
  assert.deepEqual(r.state, { ...fresh(), step: 'equip', pistol })
  assert.throws(() => restarted.apply(r, 'finished', resumed.rev))
  assert.deepEqual(restarted.snapshot('b'), other)
  assert.deepEqual(publicState(restarted), before)
})

test('aborted save leaves inputs reserved, restart refunds once, recovery replaces missing parts', t => {
  const f = fixture(t)
  const h = f.host, a = h.enter('a')
  h.apply(a, 'salvaged')
  delete a.state.bag[recipe.inputs[0].item]
  h.apply(a, 'recover')
  h.apply(a, 'recover')
  assert.deepEqual(a.state.bag, kit)
  h.apply(a, 'start')
  const held = h.snapshot('a')
  h.db.exec("CREATE TRIGGER fail BEFORE UPDATE ON checkpoint BEGIN SELECT RAISE(ABORT,'disk error'); END")
  assert.throws(() => h.apply(a, 'finished', a.rev), /disk error/)
  assert.equal(a.state.pistol, null)
  assert.deepEqual(h.snapshot('a'), held)
  h.db.exec('DROP TRIGGER fail')
  const next = f.restart()
  const r = next.enter('a')
  assert.deepEqual(r.state, { ...fresh(), step: 'bench', bag: kit })
  next.leave(r)
  assert.deepEqual(next.enter('a').state, r.state)
})

test('range progress survives reconnect, practice rounds do not, skip is distinct', t => {
  const { host: h } = fixture(t)
  let a = h.enter('a')
  h.apply(a, 'salvaged')
  h.apply(a, 'start')
  h.apply(a, 'finished', a.rev)
  h.apply(a, 'equipped')
  const uid = a.state.pistol.uid
  h.apply(a, 'refill')
  h.apply(a, 'reload')
  h.apply(a, 'hit', 0)
  h.apply(a, 'hit', 0)
  h.apply(a, 'refill')
  h.apply(a, 'refill')
  assert.equal(a.state.reserve + a.state.loaded, 2 * weapon.weapon.magazine)
  assert.equal(a.state.hits, 1)
  const stored = JSON.parse(h.snapshot('a').state)
  assert.equal(stored.loaded + stored.reserve, 0)
  h.leave(a)
  a = h.enter('a')
  assert.equal(a.state.loaded + a.state.reserve, 0)
  assert.equal(a.state.pistol.uid, uid)
  assert(a.state.reloaded && a.state.equipped)
  h.apply(a, 'refill')
  h.apply(a, 'reload')
  h.apply(a, 'hit', 1)
  h.apply(a, 'hit', 2)
  h.leave(a)
  a = h.enter('a')
  assert.equal(a.state.step, 'qualified')
  assert.equal(a.state.reserve + a.state.loaded, 0)
  assert.equal(a.state.pistol.uid, uid)
  assert.throws(() => h.apply(a, 'skipConfirmed'))
  const b = h.enter('b')
  assert.throws(() => h.apply(b, 'sceneSkipped'), /unsupported/)
  h.apply(b, 'skipConfirmed')
  h.leave(b)
  assert.equal(h.enter('b').state.step, 'skipped')
})

test('replay is disposable and leaves live possessions, other checkpoints and world unchanged', t => {
  const { host: h } = fixture(t)
  assert.equal(h.enter('veteran'), 'planet')
  assert.throws(() => h.enter('a', true))
  const before = publicState(h), checkpoint = h.snapshot('a')
  const r = h.enter('veteran', true)
  for (const op of ['chat','trade','drop','party','storage','sell','deploy']) {
    assert.throws(() => h.apply(r, op), /unsupported/)
  }
  for (const op of ['salvaged','start','finished','equipped','refill','reload']) h.apply(r, op, r.rev)
  for (const target of [0,1,2]) h.apply(r, 'hit', target)
  assert.equal(r.state.step, 'qualified')
  h.leave(r)
  assert.equal(h.snapshot('veteran'), undefined)
  assert.equal(h.enter('veteran'), 'planet')
  assert.deepEqual(publicState(h), before)
  assert.deepEqual(h.snapshot('a'), checkpoint)
  const again = h.enter('veteran', true)
  assert.deepEqual(again.state, fresh())
  h.apply(again, 'skipConfirmed')
  h.leave(again)
  assert.deepEqual(publicState(h), before)
  assert.equal(h.snapshot('veteran'), undefined)
})

test('idle eviction releases only the idle room, death restores the same equipment', t => {
  const { host: h } = fixture(t)
  const a = h.enter('a'), b = h.enter('b')
  h.apply(a, 'salvaged')
  h.apply(a, 'start')
  h.apply(a, 'death')
  assert.deepEqual(a.state, { ...fresh(), step: 'bench', bag: kit })
  h.apply(a, 'start')
  h.apply(a, 'finished', a.rev)
  h.apply(a, 'equipped')
  const pistol = a.state.pistol
  h.apply(a, 'refill')
  h.apply(a, 'reload')
  h.apply(a, 'hit', 2)
  h.apply(a, 'death')
  assert.equal(a.state.loaded + a.state.reserve, 0)
  b.lastActivity = 850
  h.expire(899)
  assert.equal(h.rooms.size, 2)
  h.expire(900)
  assert.equal(h.rooms.size, 1)
  assert.equal(h.rooms.get('b'), b)
  const recovered = h.enter('a')
  assert.deepEqual(recovered.state.pistol, pistol)
  assert(recovered.state.equipped && recovered.state.reloaded)
  assert.equal(recovered.state.hits, 4)
  assert.throws(() => h.apply(a, 'refill'), /expired room/)
})
