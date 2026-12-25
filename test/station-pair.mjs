// Two real Godot processes. Use a disposable local DB, never a shared service.
// node test/station-pair.mjs /path/to/Godot_console 29190
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { randomUUID } from 'node:crypto'
import { fileURLToPath } from 'node:url'

const [, , godot, port] = process.argv
assert(godot && /^\d{1,5}$/.test(port), 'pass a Godot .NET executable and a local test port')
const host = '127.0.0.1:' + port
const project = fileURLToPath(new URL('../client/godot/', import.meta.url))

async function post(path, body, cookie) {
  const response = await fetch('http://' + host + '/api/' + path, {
    method: 'POST', redirect: 'error',
    headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'station-pair',
      ...(cookie ? { Cookie: cookie } : {}) },
    body: JSON.stringify(body)
  })
  assert(response.ok, path + ' failed with HTTP ' + response.status)
  return response
}

async function create(name) {
  const id = randomUUID()
  const account = await post('register', { email: id + '@example.invalid', password: randomUUID() })
  const cookie = account.headers.get('set-cookie').split(';')[0]
  const row = await post('characters', { name: name + id.slice(0,6), body: 'char.player' }, cookie)
  const { token } = await row.json()
  assert(token)
  return { name, token }
}

function run({name, token}, resume, board = false, walk = false, skip = false) {
  return new Promise((resolve, reject) => {
    const child = spawn(godot, ['--headless','--path',project,'--max-fps','60','--',
      '-stationLog','-serverUrl','ws://' + host + '/ws','-token',token,...(skip ? ['-stationSkipCheck'] : []),...(walk ? ['-stationWalkCheck'] : []),...(!resume && !walk && !board && name === 'Bex' ? ['-stationControlsCheck'] : []),...(board ? ['-stationBoardCheck', '-quitAfter','72'] : ['-stationSessionCheck','-quitAfter','72'])],
    { windowsHide: true, timeout: 85000 })
    let log = ''
    child.on('error', reject)
    for (const stream of [child.stdout, child.stderr]) stream.on('data', chunk => { log += chunk })
    child.on('close', code => {
      const steps = Array.from(log.matchAll(/Private station checkpoint: (\w+)/g), m => m[1])
      console.log(name, steps.join(' → '))
      try {
        assert.equal(code, 0)
        const events = Array.from(log.matchAll(/Station walk (\d+\.\d+)s  (Parts recovered|Pistol crafted|Pistol equipped|Qualified)/g))
        if (resume || board || walk) {
          assert.equal(events.length, 0, 'saved steps must not generate new milestones')
        } else {
          assert.deepEqual(events.map(m => m[2]), ['Parts recovered','Pistol crafted','Pistol equipped','Qualified'])
          const seconds = events.map(m => Number(m[1]))
          assert(seconds[0] > 0 && seconds.every((s,i) => !i || s >= seconds[i-1]), 'invalid milestone timing')
          console.log(name, events.map(m => m[2] + ' ' + m[1] + 's').join(', '))
        }
        if (walk) {
          assert.deepEqual(steps, ['salvage'])
          assert(log.includes('STATION WALK: quit at motor before gathering'))
          if (resume) assert(log.includes('Station start: (8, 0, 6) restored=True'), 'walk to motor was lost')
          return resolve()
        }
        if (board) {
          assert(log.includes('world ready: entity='), 'missing surface handshake')
          assert(log.includes('COLONY PASS'), 'missing player snapshot')
          assert.equal(log.includes('Descent complete:'), resume, 'flight only on boarding')
          if (resume) {
            assert.match(log, /Airlock reached, [1-9]\d*\.\d+s moving/)
            console.log(log.match(/Descent complete:.*/)[0])
          }
          if (skip) assert(log.includes('SKIP PASS'), 'missing gate traversal')
          assert.deepEqual(steps, skip ? ['salvage','skipped'] : resume ? ['qualified'] : [])
          return resolve()
        }
        if (!resume) {
          if (name === 'Bex') assert(log.includes('STATION CONTROLS PASS'), 'missing menu, sprint and jump check')
          assert.equal((log.match(/  SALVAGING   /g) || []).length, 3, 'three distinct salvage channels')
          assert.equal((log.match(/  Recovered  /g) || []).length, 4, 'three salvage pickups and one magazine')
          assert(log.includes('SIGHTS PASS'), 'missing ADS fade and hip reticle recovery')
          assert(log.includes('Pistol collected'), 'missing explicit tray pickup')
          assert(log.includes('Station control: bench Left'), 'missing workbench click')
          assert(log.includes('Station control: equip Right'), 'missing backpack right-click')
          assert(log.includes('Recipe reviewed, step=range'), 'missing recipe review after equip')
        }
        assert(log.includes('PRIVATE STATION PASS'), 'missing qualification result')
        assert.deepEqual(steps, resume ? ['qualified'] : ['salvage', ...Array(4).fill(['bench', 'crafting']).flat(), 'equip', 'range', 'qualified'])
        resolve()
      } catch (err) {
        console.error(log.split('\n').filter(line => /Station review failed|STATION CONTROLS|ERROR:|^Station walk/.test(line)).slice(-15).join('\n'))
        reject(err)
      }
    })
  })
}

if (process.argv.includes('--skip')) {
  const pilot = await create('Gate')
  await run(pilot, true, true, false, true)
  await run(pilot, false, true)
  console.log('PASS: skip gate, shuttle arrival and public reconnect')
  process.exit(0)
}

const pair = await Promise.all(['Alba','Bex'].map(create))
if (process.argv.includes('--walk')) {
  await run(pair[0], false, false, true)
  await run(pair[0], true, false, true)
  console.log('PASS: resumed at the salvage motor before gathering')
}
await Promise.all(pair.map(player => run(player, false)))
await Promise.all(pair.map(player => run(player, true)))
console.log('PASS: two independent qualifications and two qualification reconnects')
if (process.argv.includes('--board')) {
  await Promise.all(pair.map(player => run(player, true, true)))
  await Promise.all(pair.map(player => run(player, false, true)))
  console.log('PASS: two shuttle arrivals and two public reconnects')
}
