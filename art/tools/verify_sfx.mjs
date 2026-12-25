#!/usr/bin/env node
// Checks art/sfx against its catalog (art/README.md "Sounds"): every file is
// there and plain 16-bit mono PCM, one-shots start and end in silence, loops
// meet without a step, nothing clips; and the client and the catalog name
// the same sounds, both ways.
import { readFileSync, readdirSync, existsSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const art = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const dir = path.join(art, 'sfx')
const { sounds } = JSON.parse(readFileSync(path.join(dir, 'sfx.json'), 'utf8'))
const attribution = readFileSync(path.join(art, 'ATTRIBUTION.md'), 'utf8')
const bad = []
const BUSES = new Set(['Effects', 'Ambience', 'Interface'])
const names = new Set(), listed = new Set(['sfx.json'])

for (const s of sounds) {
  const say = m => bad.push(`${s.name}: ${m}`)
  if (names.has(s.name)) say('twice in the catalog')
  names.add(s.name)
  if (!BUSES.has(s.bus)) say(`bus ${s.bus}`)
  if (!(s.db <= 6)) say(`db ${s.db}`)
  if (s.loop && s.files.length !== 1) say('a loop has one file')
  for (const src of s.sources) if (!attribution.includes('`' + src + '`')) say(`source ${src} is not in ATTRIBUTION.md`)
  for (const f of s.files) {
    listed.add(f)
    if (!existsSync(path.join(dir, f))) { say(`${f} missing`); continue }
    const b = readFileSync(path.join(dir, f))
    if (b.toString('latin1', 0, 4) !== 'RIFF' || b.toString('latin1', 36, 40) !== 'data' || b.readUInt32LE(40) !== b.length - 44 ||
        b.readUInt16LE(20) !== 1 || b.readUInt16LE(22) !== 1 || b.readUInt16LE(34) !== 16) { say(`${f} is not plain 16-bit mono PCM`); continue }
    const x = new Int16Array(b.buffer.slice(b.byteOffset + 44, b.byteOffset + b.length))
    let peak = 0, step = 0
    for (let i = 0; i < x.length; i++) {
      peak = Math.max(peak, Math.abs(x[i]))
      if (i) step = Math.max(step, Math.abs(x[i] - x[i - 1]))
    }
    if (peak > 32000) say(`${f} clips (${peak})`)
    if (peak < 1000) say(`${f} is all but silent (${peak})`)
    if (s.loop) { if (Math.abs(x[0] - x[x.length - 1]) > step) say(`${f}: a step of ${Math.abs(x[0] - x[x.length - 1])} where the loop meets`) }
    else if (Math.abs(x[0]) > 700 || Math.abs(x[x.length - 1]) > 200) say(`${f} starts at ${x[0]}, ends at ${x[x.length - 1]}: it will click`)
  }
}
for (const f of readdirSync(dir)) if (!listed.has(f)) bad.push(`${f} is in no catalog row`)

const game = path.resolve(art, '..', 'client', 'godot', 'Game')
const code = readdirSync(game, { recursive: true }).filter(f => f.endsWith('.cs')).map(f => readFileSync(path.join(game, f), 'utf8')).join('\n')
for (const [, name] of code.matchAll(/\b(?:Play|PlayAt|Loop|Motor|Own|Sound\?\.Invoke)\((?:on \? )?"([a-z]+\.[a-z_]+)"/g))
  if (!names.has(name)) bad.push(`the client plays "${name}", which the catalog does not have`)
// A maker's own version of a sound is asked for by the plain name: Own("shuttle.engine") plays shuttle.engine.rivet.
for (const name of names)
  if (!code.includes(`"${name}"`) && !name.startsWith('shot.') && !code.includes(`Own("${name.replace(/\.[a-z]+$/, '')}")`)) bad.push(`${name}: nothing in the client plays it`)

if (bad.length) { console.error('FAIL sfx\n  ' + bad.join('\n  ')); process.exit(1) }
console.log(`PASS: ${sounds.length} sounds, ${listed.size - 1} files`)
