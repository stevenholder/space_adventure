// Line of sight as the server judges it, for tests that must pick a target
// an NPC can (or cannot) see.
//
// The server's NPC sight (server/internal/server/npcs.go losBetween) is the
// static colliders only — never the terrain — tested by
// sim.SegmentColliderHit: points every 0.4 m along the segment, each one
// inside a box (in the box's own frame) or a sphere blocks. Those colliders
// are exactly the `colliders` frame (0x0012) the server sends once at join
// (PROTOCOL.md: u16 count | 42-byte rows: u8 kind, u8 pad, f32 center[3],
// f32 half[3], f32 quat[4] x,y,z,w; kind 1 = sphere, radius half[0]).

export const MSG_COLLIDERS = 0x0012
export const EYE_HEIGHT = 1.7 // terrain.EyeHeightMeters; also defs.DefaultNPCEyeHeight

/** Decode a colliders payload (the bytes after the u16 frame type). */
export function decodeColliders (buf, offset = 0) {
  const dv = new DataView(buf instanceof ArrayBuffer ? buf : buf.buffer, buf instanceof ArrayBuffer ? offset : buf.byteOffset + offset)
  const n = dv.getUint16(0, true), out = []
  for (let i = 0; i < n; i++) {
    const o = 2 + i * 42, f = (k) => dv.getFloat32(o + 2 + k * 4, true)
    out.push({ kind: dv.getUint8(o), c: [f(0), f(1), f(2)], h: [f(3), f(4), f(5)], q: [f(6), f(7), f(8), f(9)] })
  }
  return out
}

function rotate (q, v) { // sim.Rotate
  const [x, y, z, w] = q
  const tx = 2 * (y * v[2] - z * v[1]), ty = 2 * (z * v[0] - x * v[2]), tz = 2 * (x * v[1] - y * v[0])
  return [v[0] + w * tx + (y * tz - z * ty), v[1] + w * ty + (z * tx - x * tz), v[2] + w * tz + (x * ty - y * tx)]
}

function inside (p, col) {
  const d = [p[0] - col.c[0], p[1] - col.c[1], p[2] - col.c[2]]
  if (col.kind === 1) return Math.hypot(...d) < col.h[0]
  const l = rotate([-col.q[0], -col.q[1], -col.q[2], col.q[3]], d)
  return Math.abs(l[0]) <= col.h[0] && Math.abs(l[1]) <= col.h[1] && Math.abs(l[2]) <= col.h[2]
}

/** True when the segment a→b enters no collider (sim.SegmentHitsColliders, step 0.4 m). */
export function clearLine (a, b, cols) {
  const d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], len = Math.hypot(...d)
  if (len < 1e-9 || !cols?.length) return true
  const steps = Math.floor(len / 0.4) + 1
  for (let i = 0; i <= steps; i++) {
    const t = Math.min(i * 0.4, len) / len
    const p = [a[0] + d[0] * t, a[1] + d[1] * t, a[2] + d[2] * t]
    for (const col of cols) if (inside(p, col)) return false
  }
  return true
}

/** A body's eye: h metres up the planet radial (server eyeOf). */
export function eyeOf (pos, h = EYE_HEIGHT) {
  const l = Math.hypot(...pos)
  return [pos[0] + pos[0] / l * h, pos[1] + pos[1] / l * h, pos[2] + pos[2] / l * h]
}

/** Eye-to-eye sight between two standing bodies, as an NPC's brain tests it. */
export const sees = (a, b, cols) => clearLine(eyeOf(a), eyeOf(b), cols)
