#!/usr/bin/env node
/**
 * C41 — the C# codec against the Go one, both directions.
 *
 * Each codec implements docs/PROTOCOL.md independently, and a codec's own
 * round-trip test agrees with its own bug. Only a cross-check catches a
 * framing or offset slip. The TypeScript predecessor of this file, t12, exists
 * in history because the first TypeScript encoders returned bare payloads
 * where the Go parsers expected `u16 type | payload` — putting a seq on the
 * wire in place of the message type, and passing both suites.
 *
 * This replaced t12 when the browser client was retired (ROADMAP U18). The
 * vectors are the same ones, still Go's, so the bytes asserted here are the
 * bytes t12 asserted.
 *
 *   S->C   Go `server codec emit`   ->  C# decoders
 *   C->S   C# encoders              ->  Go `server codec parse`
 *
 *
 * Run: node test/t22-csharp-codec.mjs      (needs the dotnet SDK, no Editor)
 */
import { execFileSync } from 'node:child_process'
import { mkdtempSync, readFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { SnapshotTable } from './lib/wire.mjs'

const root = path.dirname(path.dirname(fileURLToPath(import.meta.url)))
const tmp = mkdtempSync(path.join(tmpdir(), 'sa-cs-codec-'))
const goHex = path.join(tmp, 'go.hex')
const csHex = path.join(tmp, 'cs.hex')

const fails = []
const check = (name, got, want) => {
  if (got === want) console.log(`PASS ${name}`)
  else {
    console.log(`FAIL ${name}\n  got  ${got}\n  want ${want}`)
    fails.push(name)
  }
}

const go = (...args) =>
  execFileSync('go', ['run', './cmd/server', 'codec', ...args], {
    cwd: path.join(root, 'server'),
    encoding: 'utf8',
  })

const cs = (...args) =>
  execFileSync('dotnet', ['run', '--project', 'client/simdump', '--nologo', '--', ...args], {
    cwd: root,
    encoding: 'utf8',
  })

// ---- S->C : Go encodes, C# must decode -------------------------------------
go('emit', goHex)
const decoded = cs('--codec-decode', goHex).trim().split(/\r?\n/)

check('S->C cmd_result', decoded[0],
  'cmd_result seq=4097 opcode=2 status=3 data={"reason":"insufficient_credits"}')
check('S->C defs', decoded[1],
  'defs data={"items":[{"id":"weapon.pulse","price":250}]}')
// 0.3 is not representable in f32. The expectation is the f32 value Go wrote,
// printed round-trippably, not the decimal literal — asserting 0.3 here would
// fail on arithmetic that is correct.
check('S->C colliders[0] (box)', decoded[2],
  'collider kind=0 center=12,1.25,6 half=17,1.25,0.3 quat=0,0,0,1')
check('S->C colliders[1] (sphere)', decoded[3],
  'collider kind=1 center=8,1,4 half=1,0,0 quat=0.5,-0.5,0.5,0.5')
// Two props with DIFFERENT-length asset ids: a variable-length row is where a
// decoder that reads the wrong number of bytes still gets row 0 right and then
// walks off the end of row 1.
check('S->C props[0]', decoded[4],
  'prop asset=prop.barrel pos=12,1.25,6 quat=0,0,0,1 scale=1')
check('S->C props[1]', decoded[5],
  'prop asset=prop.dish pos=-8,0.5,4 quat=0.5,-0.5,0.5,0.5 scale=1.5')
check('S->C seat_result', decoded[6],
  'seat_result entity=168496141 seat=2 result=4')
// Phase 28: the hit event's trailing u8 flags (bit 0 headshot), and the
// 20-byte form the other hit sources still send, read as flags 0.
check('S->C hit (flags)', decoded[7],
  'hit victim=168496141 shooter=16909060 point=1.5,-2.25,150.125 damage=50 health_after=258 flags=1 headshot=1')
check('S->C hit (20-byte, no flags)', decoded[8],
  'hit_legacy victim=168496142 shooter=16909060 point=1.5,-2.25,150.125 damage=50 health_after=258 flags=0 headshot=0')
// Phase 30: armored (bit 1), stopped (bit 2), zone in bits 4-6 (3 = arms).
check('S->C hit (armor, stopped, zone)', decoded[9],
  'hit_armor victim=168496143 shooter=16909060 point=1.5,-2.25,150.125 damage=7 health_after=258 flags=54 headshot=0 armored=1 stopped=1 zone=arms')
check('S->C transfer (arrive)', decoded[10],
  'transfer_arrive id=t-1 phase=arrive place=space offset=-1500.5,0,2.25 ids=7>9,1048580>1048577 reason=-')
check('S->C transfer (refused)', decoded[11],
  'transfer_refused id=t-2 phase=refused place=space offset=- ids=- reason=full')
check('S->C queue (a place)', decoded[12], 'queue for=place place=haven position=3 of=12 seconds=260')
check('S->C queue (the game)', decoded[13], 'queue_game for=game place=- position=1 of=2 seconds=0')
check('S->C place_data (props)', decoded[14], 'place_data type=19 asset=prop.dish')
check('S->C pack', decoded[15], 'pack place=frontier sha=0a0a0a bytes=21743394')
check('S->C war', decoded[16],
  'war full=True pays=1.8 base=12,7 draw=vehicle.rover X1=/40.5/league/61/False here=compact:2,:1 capture=1.5,-2,5003.25' +
  ' truck=7/compact/C10>X1/412.5/20/supply/168496141/driving gone=6 news=taken/X1/compact/league')
check('S->C freight', decoded[17],
  'freight full=True demo-C5-ammo/ammo/6//carrier/C5/A2/1800000000000/1800000300000/ demo-C0-tank/tank/1/demo-compact-tank/capital/C0//1800000000000/0/no_room' +
  ' gone=demo-C6-ammo run=carrier/out/1800000000000/1800000300000')
check('S->C standing', decoded[18], 'standing faction=league rank=25 compact=-12 league=31 left=1766600000')
// #486: the same three frames through both readers, C#'s and the harness's.
const OWN = '7:0.1,0.2,0.3/0,0,0,1/0,0,0/300,1,88,0,0'
const SNAPS = [
  `snapshot_full tick=100 ack=258 ${OWN} 9:-8,0.5,4/0,0,0,0/0,0,0/0,0,0,0,0 300:150000.5,2,-3/0.5,-0.5,0.5,0.5/0,2000,0/0,0,5,0,0 1048577:1.5,-1499.25,0.125/0,0,0,1/-4.5,0,0.25/0,0,100,65,-7`,
  `snapshot_delta tick=101 ack=259 ${OWN} 10:0,0,0/0,0,0,0/0,0,0/1048577,2,0,0,5 300:10,2,-3/0.5,-0.5,0.5,0.5/0,-1,0/0,0,5,0,0 1048577:1.5,-1500,0.125/0,0,0,1/-4.5,0,0.25/0,0,60,65,-7`,
  'snapshot_gap tick=103 waits',
]
const table = new SnapshotTable()
const F = (v) => String(+(v + 0).toFixed(3)).replace(/^-0$/, '0')
const frames = Object.fromEntries(readFileSync(goHex, 'utf8').trim().split('\n').map((l) => l.trim().split(' ')))
SNAPS.forEach((want, i) => {
  const name = want.split(' ')[0]
  check(`S->C ${name} (C#)`, decoded[19 + i], want)
  const s = table.apply(Buffer.from(frames[name], 'hex').subarray(2))
  const rows = s.entities && [s.entities[0], ...s.entities.slice(1).sort((a, b) => a.id - b.id)]
  check(`S->C ${name} (harness)`, rows ? `${name} tick=${s.tick} ack=${s.ackSeq} ` + rows.map((e) =>
    `${e.id}:${e.pos.map(F)}/${e.quat.map(F)}/${e.vel.map(F)}/${e.parentId},${e.seat},${e.health},${e.flags},${e.pitchQ}`).join(' ') : `${name} tick=${s.tick} waits`, want)
})

// ---- C->S : C# encodes, Go must parse --------------------------------------
cs('--codec-encode', csHex)
let parsed
try {
  parsed = go('parse', csHex).trim().split('\n')
} catch (e) {
  // A framing mismatch surfaces here, which is the whole point of the file.
  console.log(`FAIL C->S: Go could not parse the C# frames\n${e.stderr ?? e.message}`)
  fails.push('C->S parse')
  parsed = []
}
if (parsed.length) {
  check('C->S cmd', parsed[0], 'cmd seq=4097 opcode=2 data={"npc":7,"item":"weapon.pulse","qty":1}')
  check('C->S fire', parsed[1], 'fire seq=513 dir=0,0,1')
  check('C->S board', parsed[2], 'board vehicle=168496141 seat=2')
  check('C->S disembark', parsed[3], 'disembark')
  check('C->S transfer_ready', parsed[4], 'transfer_ready id=t-1')
  check('C->S pledge', parsed[5], 'cmd seq=9 opcode=48 data={"npc":7,"join":true}')
  check('C->S freight', parsed[6], 'cmd seq=10 opcode=49 data={"place":"X1","good":"raw","qty":-3}')
  check('C->S freight (a hold)', parsed[7], 'cmd seq=11 opcode=49 data={"place":"C10","good":"supply","qty":20,"vehicle":168496141}')
  check('C->S draw', parsed[8], 'cmd seq=12 opcode=50 data={"place":"C6","vehicle":"vehicle.rover"}')
  check('C->S respawn_at', parsed[9], 'cmd seq=13 opcode=51 data={"place":"C10"}')
  check('C->S faction_store', parsed[10], 'cmd seq=14 opcode=52 data={"npc":7,"item":"ammo.cell","qty":100}')
}

console.log(fails.length ? `OVERALL: FAIL (${fails.join(', ')})` : `OVERALL: PASS (${decoded.length + parsed.length} checks)`)
process.exit(fails.length ? 1 : 0)
