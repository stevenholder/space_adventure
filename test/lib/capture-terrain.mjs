/**
 * Connect to the live server, handshake, capture the terrain wire message.
 * Emits:
 *   test/world/terrain.json — { face_grid, radius_min, radius_max, radii }
 * Prints hello_ack values and payload size. The offline tests replay on that
 * file and t2 holds the live world against it, so capture it again after a
 * change to the generator or to a zone of test/world:
 *   SA_WORLD=../test/world go run ./cmd/server -listen 127.0.0.1:18990    # in server/
 *   node test/lib/capture-terrain.mjs 127.0.0.1 18990
 */
import { writeFileSync } from 'node:fs'
import crypto from 'node:crypto'
import { WSClient } from './ws.mjs'
import { MSG, PROTOCOL_VERSION, encodeHello, frame, decodeHelloAck, decodeTerrain } from './wire.mjs'

const [host = '127.0.0.1', port = '18080'] = process.argv.slice(2)
const name = process.argv.length > 4 ? process.argv[4] : 'qa-capture'

const ws = new WSClient(host, Number(port))
const got = {}

ws.onMessage = (_op, payload) => {
  const type = payload.readUInt16LE(0)
  const p = payload.slice(2)
  if (type === MSG.HELLO_ACK) got.helloAck = decodeHelloAck(p)
  else if (type === MSG.TERRAIN) got.terrain = p
}

ws.onClose = (info) => {
  console.error('closed early:', info.reason)
  process.exit(2)
}

const deadline = setTimeout(() => {
  console.error('timeout waiting for terrain')
  process.exit(2)
}, 10_000)

await ws.connect()
ws.sendBinary(frame(MSG.HELLO, encodeHello(PROTOCOL_VERSION, name)))

while (!got.terrain) await new Promise((r) => setTimeout(r, 5))
clearTimeout(deadline)

const t = decodeTerrain(got.terrain)
const sha = crypto.createHash('sha256').update(got.terrain).digest('hex').slice(0, 16)

const world = {
  face_grid: t.faceGrid,
  radius_min: t.radiusMin,
  radius_max: t.radiusMax,
  radii: Array.from(t.radii),
  meta: {
    world_seed: got.helloAck.worldSeed,
    tick_hz: got.helloAck.tickHz,
    server_ver: got.helloAck.serverVer,
    bytes: t.bytes,
    sha256_16: sha,
  },
}
const worldPath = new URL('../world/terrain.json', import.meta.url)
writeFileSync(worldPath, JSON.stringify(world))
console.log(JSON.stringify({
  hello_ack: got.helloAck,
  terrain: { face_grid: t.faceGrid, radius_min: t.radiusMin, radius_max: t.radiusMax, bytes: t.bytes, sha256_16: sha },
  world_file: worldPath.pathname,
}))
ws.kill()
