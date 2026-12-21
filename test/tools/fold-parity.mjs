#!/usr/bin/env node
/**
 * Phase 32 fold parity: the client's mirror of the weapon fold
 * (client/shared/Core/WeaponFold.cs, `SimDump --fold`) must give the SAME
 * numbers as the server's sim.FoldWeapon (`server/cmd/folddump`) for every
 * gun × every attachment that fits it × qualities, every ammo type, worn
 * guns and full kits. The client predicts recoil, the bloom ring, ADS time
 * and zoom from it, and the gunsmith shows its deltas; a drift would be a
 * stat panel that lies. Bar: 1e-12 relative on every number, exact on the
 * rest. Part of `make godot-conformance`.
 *
 * Run (repo root): node test/tools/fold-parity.mjs
 */
import { execFileSync } from 'node:child_process'
import { readFileSync, writeFileSync, mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..')
const items = Object.fromEntries(JSON.parse(readFileSync(path.join(root, 'server/data/items.json'), 'utf8')).items.map((i) => [i.id, i]))
const guns = Object.values(items).filter((i) => i.weapon && i.slots)
const atts = Object.values(items).filter((i) => i.attach)
const ammos = Object.values(items).filter((i) => i.kind === 'ammo')
const cases = []
for (const g of guns) {
  const fam = g.weapon.family
  const fits = atts.filter((a) => a.attach.fits.includes(fam) && g.slots.includes(a.attach.slot))
  cases.push({ item: g.id, quality: 50, uid: 0 })
  for (const q of [1, 23, 50, 77, 100]) {
    for (const a of fits) cases.push({ item: g.id, quality: q, dur: 100, dur_max: 100, uid: 7, mods: [{ item: a.id, quality: q, slot: a.attach.slot }] })
  }
  for (const am of ammos) cases.push({ item: g.id, quality: 64, dur: 100, dur_max: 100, uid: 7, ammo: am.id })
  // A full kit (one per slot, the last fitting), worn to 10 %, special ammo.
  const kit = g.slots.map((s) => fits.filter((a) => a.attach.slot === s).at(-1)).filter(Boolean)
  cases.push({ item: g.id, quality: 91, dur: 10, dur_max: 100, uid: 7, mods: kit.map((a, i) => ({ item: a.id, quality: 30 + 20 * i, slot: a.attach.slot })), ammo: 'ammo.cell.hp' })
  const kit2 = g.slots.map((s) => fits.find((a) => a.attach.slot === s)).filter(Boolean)
  cases.push({ item: g.id, quality: 13, dur: 0, dur_max: 80, uid: 7, mods: kit2.map((a, i) => ({ item: a.id, quality: 99 - 17 * i, slot: a.attach.slot })), ammo: 'ammo.cell.ap' })
}
const tmp = mkdtempSync(path.join(tmpdir(), 'fold-'))
const file = path.join(tmp, 'cases.json')
writeFileSync(file, JSON.stringify(cases))
const lines = (s) => s.toString().split('\n').filter((l) => l.trim()).map((l) => JSON.parse(l))
let go, cs
try {
  go = lines(execFileSync('go', ['run', './cmd/folddump', file], { cwd: path.join(root, 'server') }))
  cs = lines(execFileSync('dotnet', ['run', '--project', 'client/simdump', '--nologo', '--', '--fold', file], { cwd: root }))
} finally { rmSync(tmp, { recursive: true, force: true }) }
let bad = 0
const KEYS = Object.keys(go[0] ?? {})
for (let i = 0; i < cases.length; i++) {
  for (const k of KEYS) {
    const a = go[i]?.[k], b = cs[i]?.[k]
    const same = typeof a === 'number' && typeof b === 'number' ? Math.abs(a - b) <= 1e-12 * Math.max(1, Math.abs(a)) : a === b
    if (!same) { if (bad++ < 20) console.log(`FAIL case ${i} ${JSON.stringify(cases[i])}: ${k} go ${a} c# ${b}`) }
  }
}
const ok = go.length === cases.length && cs.length === cases.length && bad === 0
console.log(`${ok ? 'PASS' : 'FAIL'} fold parity: ${cases.length} cases × ${KEYS.length} numbers, ${bad} mismatches (go ${go.length} lines, c# ${cs.length})`)
console.log(`\nOVERALL: ${ok ? 'PASS' : 'FAIL'}`)
process.exit(ok ? 0 : 1)
