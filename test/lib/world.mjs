/** The test world (test/world/README.md), for a test that runs on it or replays on its ground. */
import { readFileSync } from 'node:fs'
import { loadField, norm3, sampleRadius } from './field.mjs'

/** Relative to the repo root, for the dump tools' arguments. */
export const WORLD_DIR = 'test/world'
export const TERRAIN = 'test/world/terrain.json'

const read = (f) => JSON.parse(readFileSync(new URL(`../world/${f}`, import.meta.url), 'utf8'))
const captured = read('terrain.json')

export const SEED = captured.meta.world_seed
export const R = 1500 // the planet's radius (m)
/** The ground, as the server sends it. */
export const field = loadField(captured)
export const herds = read('wildlife.json').herds.map((h) => ({ ...h, dir: norm3(h.origin_dir) }))
export const zones = Object.fromEntries(['spawn', 'relay', 'range', 'camp', 'outpost'].map((id) => {
  const z = read(`zones/${id}.json`)
  return [id, { ...z, dir: norm3(z.origin_dir) }]
}))

const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
/** Metres over the ground between two points or directions. */
export const arc = (a, b) => Math.acos(Math.max(-1, Math.min(1, dot(norm3(a), norm3(b))))) * R
/** The straight way over the ground from a to b, a direction every step metres,
 * b's last. Between two sites of this world all of it can be walked. */
export function way (a, b, step = 25) {
  const n = Math.max(1, Math.ceil(arc(a, b) / step)), u = norm3(a), v = norm3(b)
  return Array.from({ length: n }, (_, i) => norm3(u.map((x, k) => x + (v[k] - x) * (i + 1) / n)))
}

const onGround = (d) => { const u = norm3(d), r = sampleRadius(field, u); return u.map((x) => x * r) }
/** A point on the ground in a zone's own frame (zone.go worldTransform: +x
 * east, +z north, metres). */
export const zonePoint = (zone) => {
  const u = zone.dir, n = norm3([0, 1, 2].map((i) => (i === 2 ? 1 : 0) - u[i] * u[2]))
  const e = [u[1] * n[2] - u[2] * n[1], u[2] * n[0] - u[0] * n[2], u[0] * n[1] - u[1] * n[0]]
  const o = onGround(u)
  return (x, z) => onGround(o.map((v, i) => v + e[i] * x + n[i] * z))
}
/** Round the firing range to the open end of its lane, which looks away from
 * spawn: the last is 28 m from the first target with nothing in between. A shot
 * stops at a wall (docs/GDD.md "Weapons"). */
export const rangePoint = zonePoint(zones.range)
export const rangeRoute = [rangePoint(22, -26), rangePoint(-13, -24), rangePoint(-13, -3)]
/** In the camp's: its gate is the gap in the west wall, x -16, z -2..2. */
export const campPoint = zonePoint(zones.camp)
/** The walk from spawn into the camp. 0 is spawn, 1-10 about 27 m apart to the
 * south-west of the camp out of everybody's sight, 11 and 12 round to the front
 * of the gate, the last is the camp's centre: straight in, for whoever comes out
 * after a walker beside the axis is held up by the gatepost. Tests take the legs
 * by number. */
export const campRoute = [onGround(zones.spawn.dir),
  ...way(zones.spawn.dir, campPoint(-67, -28), arc(zones.spawn.dir, campPoint(-67, -28)) / 9.99).map(onGround),
  campPoint(-44, -17), campPoint(-29, 0), campPoint(0, 0)]
