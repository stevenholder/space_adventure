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

function run({name, token}, resume) {
  return new Promise((resolve, reject) => {
    const child = spawn(godot, ['--headless','--path',project,'--max-fps','60','--',
      '-serverUrl','ws://' + host + '/ws','-token',token,'-stationSessionCheck','-quitAfter','52'],
    { windowsHide: true, timeout: 65000 })
    let log = ''
    child.on('error', reject)
    for (const stream of [child.stdout, child.stderr]) stream.on('data', chunk => { log += chunk })
    child.on('close', code => {
      const steps = Array.from(log.matchAll(/Private station checkpoint: (\w+)/g), m => m[1])
      console.log(name, steps.join(' → '))
      try {
        assert.equal(code, 0)
        assert(log.includes('PRIVATE STATION PASS'), 'missing qualification result')
        assert.deepEqual(steps, resume ? ['qualified'] : ['salvage','bench','crafting','equip','range','qualified'])
        resolve()
      } catch (err) { reject(err) }
    })
  })
}

const pair = await Promise.all(['Alba','Bex'].map(create))
await Promise.all(pair.map(player => run(player, false)))
await Promise.all(pair.map(player => run(player, true)))
console.log('PASS: two independent qualifications and two dock reconnects')
