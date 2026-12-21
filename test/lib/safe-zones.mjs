// The safe zones from server/data/zones/*.json (security "safe"), and the
// one nearest a point by arc: where the server respawns a dead player
// (softdeath.go nearestSafeOrigin). Read from the data, never hard-coded.
import { readdirSync, readFileSync } from 'node:fs'

const dir = new URL('../../server/data/zones/', import.meta.url)
const unit = (v) => { const l = Math.hypot(...v); return v.map((x) => x / l) }
const dotp = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2]

export const SAFE_ZONES = readdirSync(dir).filter((f) => f.endsWith('.json'))
  .map((f) => JSON.parse(readFileSync(new URL(f, dir), 'utf8')))
  .filter((z) => z.security === 'safe')
  .map((z) => ({ id: z.id, dir: unit(z.origin_dir), radius: z.safe_radius }))

/** Arc metres between two points' directions on a planet of radius R. */
export const arcBetween = (a, b, R = 150) => Math.acos(Math.max(-1, Math.min(1, dotp(unit(a), unit(b))))) * R

/** The safe zone nearest pos (ties by id, as the server breaks them). */
export function nearestSafe (pos) {
  const u = unit(pos)
  let best = null
  for (const z of SAFE_ZONES) {
    const d = dotp(u, z.dir)
    if (!best || d > best.d || (d === best.d && z.id < best.z.id)) best = { z, d }
  }
  return best.z
}
