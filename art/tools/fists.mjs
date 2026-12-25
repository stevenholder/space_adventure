// The empty hands of the first-person view: closes `fp_unarmed` into a fist
// with the thumb across the OUTSIDE of the curled fingers, on the shipped
// bodies. human.py's own fist points the thumb at the index finger's last
// joint, straight through the finger. Run from art/ after a player body is
// built or its geometry is swapped (tools/colonists.mjs):
//
//   node tools/fists.mjs [--check] [chars/player.glb ...]
//
// The hands are also rolled the same way on every body, backs up and out. Only
// the hand and finger rotations of that one clip are rewritten; meshes and
// every other clip stay as they were. --check writes nothing and fails
// when a thumb presses more than 1.5 mm into a finger.
import fs from 'node:fs'

const BODIES = ['chars/player.glb', 'chars/player_f.glb', 'chars/ubc.glb', 'chars/ubc_f.glb']
const CLIP = 'fp_unarmed', FINGERS = ['index', 'middle', 'ring', 'pinky']
const CURL = [86, 104, 66]      // degrees at the knuckle, middle and last joint of a full fist
const FAN = .6                  // how much of the open hand's fan a closing finger loses
const BACK = [.46, .76, .47]    // where the back of the right hand faces (x is mirrored for the left): up and out, so the
                                // eye above it sees knuckles, not down the tunnel of a thumb-up fist
const PALM_GIVE = .002          // m a fingertip may press into the palm
const GAP = .0008               // m kept between the thumb's flesh and a finger's
const rad = Math.PI / 180

// ---- vectors, 3x3 rotations (row major), rigid transforms {R, t}
const add = (a, b) => a.map((x, i) => x + b[i]), sub = (a, b) => a.map((x, i) => x - b[i]), mul = (a, s) => a.map(x => x * s)
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], len = a => Math.hypot(...a), unit = a => mul(a, 1 / (len(a) || 1))
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
const lerp = (a, b, t) => a.map((x, i) => x + (b[i] - x) * t)
const rot = (R, v) => [0, 3, 6].map(i => R[i] * v[0] + R[i + 1] * v[1] + R[i + 2] * v[2])
const matmul = (A, B) => [0, 1, 2].flatMap(r => [0, 1, 2].map(c => A[r * 3] * B[c] + A[r * 3 + 1] * B[3 + c] + A[r * 3 + 2] * B[6 + c]))
const transpose = R => [R[0], R[3], R[6], R[1], R[4], R[7], R[2], R[5], R[8]]
const apply = (T, v) => add(rot(T.R, v), T.t)
const compose = (A, B) => ({ R: matmul(A.R, B.R), t: apply(A, B.t) })
const invert = T => { const R = transpose(T.R); return { R, t: mul(rot(R, T.t), -1) } }
function turn(axis, degrees) {
  const [x, y, z] = unit(axis), c = Math.cos(degrees * rad), s = Math.sin(degrees * rad), k = 1 - c
  return [c + x * x * k, x * y * k - z * s, x * z * k + y * s, y * x * k + z * s, c + y * y * k, y * z * k - x * s, z * x * k - y * s, z * y * k + x * s, c + z * z * k]
}
const about = (p, R) => ({ R, t: sub(p, rot(R, p)) })
function quat(R) {
  const t = R[0] + R[4] + R[8]
  let q
  if (t > 0) { const s = Math.sqrt(t + 1) * 2; q = [(R[7] - R[5]) / s, (R[2] - R[6]) / s, (R[3] - R[1]) / s, s / 4] }
  else {
    const i = R[0] > R[4] && R[0] > R[8] ? 0 : R[4] > R[8] ? 1 : 2, j = (i + 1) % 3, k = (i + 2) % 3
    const s = Math.sqrt(1 + R[i * 4] - R[j * 4] - R[k * 4]) * 2
    q = []; q[i] = s / 4; q[j] = (R[j * 3 + i] + R[i * 3 + j]) / s; q[k] = (R[k * 3 + i] + R[i * 3 + k]) / s; q[3] = (R[k * 3 + j] - R[j * 3 + k]) / s
  }
  return mul(q, 1 / Math.hypot(...q))
}
const fromQuat = ([x, y, z, w]) => [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]
/** Shortest distance between segments ab and cd (sampled on ab: enough at a finger's size). */
function segments(a, b, c, d) {
  let best = Infinity
  const u = sub(d, c), uu = dot(u, u)
  for (let i = 0; i <= 8; i++) {
    const p = lerp(a, b, i / 8), t = Math.max(0, Math.min(1, dot(sub(p, c), u) / uu))
    best = Math.min(best, len(sub(p, add(c, mul(u, t)))))
  }
  return best
}

// ---- the file: json, and typed views on its binary chunk
class Glb {
  constructor(file) {
    this.file = file; this.buf = fs.readFileSync(file)
    const n = this.buf.readUInt32LE(12)
    this.json = JSON.parse(this.buf.subarray(20, 20 + n)); this.bin = 20 + n + 8
  }
  /** Accessor `i`: its rows, and (floats only) a way to write one back in place. */
  rows(i) {
    const a = this.json.accessors[i], v = this.json.bufferViews[a.bufferView], n = { SCALAR: 1, VEC3: 3, VEC4: 4, MAT4: 16 }[a.type]
    const [size, get] = { 5126: [4, 'readFloatLE'], 5123: [2, 'readUInt16LE'], 5121: [1, 'readUInt8'] }[a.componentType]
    const scale = a.normalized ? 1 / (size === 1 ? 255 : 65535) : 1, stride = v.byteStride || size * n
    const at = (r, c) => this.bin + (v.byteOffset || 0) + (a.byteOffset || 0) + r * stride + c * size
    const out = Array.from({ length: a.count }, (_, r) => Array.from({ length: n }, (_, c) => this.buf[get](at(r, c)) * scale))
    out.write = (r, values) => { if (a.componentType !== 5126) throw Error('not floats'); values.forEach((x, c) => this.buf.writeFloatLE(x, at(r, c))) }
    return out
  }
  /** Gives sampler `s` its own copy of its keys, at the end of the file (another clip still uses the old ones). */
  own(s) {
    const { json } = this, rows = this.rows(s.output), data = Buffer.alloc(rows.length * 16)
    rows.forEach((q, r) => q.forEach((x, c) => data.writeFloatLE(x, r * 16 + c * 4)))
    const at = json.buffers[0].byteLength + 3 & ~3
    this.buf = Buffer.concat([this.buf.subarray(0, this.bin + json.buffers[0].byteLength), Buffer.alloc(at - json.buffers[0].byteLength), data])
    json.buffers[0].byteLength = at + data.length
    json.bufferViews.push({ buffer: 0, byteOffset: at, byteLength: data.length })
    json.accessors.push({ ...json.accessors[s.output], bufferView: json.bufferViews.length - 1, byteOffset: 0 })
    s.output = json.accessors.length - 1
    this.grown = true
  }
  save() {
    if (this.grown) {
      const text = Buffer.from(JSON.stringify(this.json)), json = Buffer.concat([text, Buffer.alloc(-text.length & 3, ' ')]), bin = this.buf.subarray(this.bin)
      const head = Buffer.alloc(20), mid = Buffer.alloc(8)
      head.write('glTF'); head.writeUInt32LE(2, 4); head.writeUInt32LE(28 + json.length + bin.length, 8); head.writeUInt32LE(json.length, 12); head.write('JSON', 16)
      mid.writeUInt32LE(bin.length, 0); mid.write('BIN\0', 4)
      this.buf = Buffer.concat([head, json, mid, bin])
    }
    fs.writeFileSync(this.file, this.buf)
  }
}

/** One hand at the bind pose, in its hand bone's frame. */
function hand(glb, side) {
  const { json } = glb, skin = json.skins[0], joints = skin.joints.map(j => json.nodes[j].name)
  const inv = glb.rows(skin.inverseBindMatrices).map(m => ({ R: [m[0], m[4], m[8], m[1], m[5], m[9], m[2], m[6], m[10]], t: [m[12], m[13], m[14]] }))
  const at = name => { const i = joints.indexOf(name + '_' + side); if (i < 0) throw Error('no bone ' + name + '_' + side); return i }
  const H = inv[at('hand')], bind = name => compose(H, invert(inv[at(name)]))
  const flesh = new Map(), arms = json.nodes.find(n => n.name === 'arms' && n.mesh !== undefined)
  for (const p of json.meshes[arms.mesh].primitives) {
    const P = glb.rows(p.attributes.POSITION), J = glb.rows(p.attributes.JOINTS_0), W = glb.rows(p.attributes.WEIGHTS_0)
    P.forEach((v, i) => W[i].forEach((w, k) => { if (w > .5) { const b = J[i][k]; if (!flesh.has(b)) flesh.set(b, []); flesh.get(b).push(apply(H, v)) } }))
  }
  const skinOf = name => flesh.get(at(name)) || []
  const digits = {}
  for (const f of [...FINGERS, 'thumb']) {
    const bones = ['01', '02', '03'].map(s => bind(`${f}_${s}`)), pts = bones.map(b => b.t), ax = unit(sub(pts[2], pts[1]))
    const reach = Math.max(...skinOf(f + '_03').map(v => dot(sub(v, pts[2]), ax)), .012)
    pts.push(add(pts[2], mul(ax, reach)))
    digits[f] = { bones, pts, skin: ['01', '02', '03'].map(s => skinOf(`${f}_${s}`)) }
  }
  const k = unit(digits.middle.pts[0]), row = sub(digits.index.pts[0], digits.pinky.pts[0])
  const n = mul(unit(cross(k, row)), side === 'r' ? -1 : 1)       // out of the palm
  const palm = skinOf('hand')
  // Which way is the palm? The side the thumb's flesh hangs to (a mirrored rig flips the cross product).
  if (dot(sub(digits.thumb.pts[2], digits.index.pts[0]), n) < 0) n.forEach((x, i) => { n[i] = -x })
  for (const f of [...FINGERS, 'thumb']) {
    const d = digits[f], along = unit(sub(d.pts[f === 'thumb' ? 2 : 1], d.pts[f === 'thumb' ? 1 : 0]))
    // A finger loses its fan: turned about the palm's normal until it runs with the middle finger.
    let pre = [1, 0, 0, 0, 1, 0, 0, 0, 1]
    if (f !== 'thumb') {
      const flat = v => unit(sub(v, mul(n, dot(v, n)))), a = flat(along), m = flat(sub(digits.middle.pts[1], digits.middle.pts[0]))
      pre = turn(n, FAN * Math.atan2(dot(cross(a, m), n), dot(a, m)) / rad)
    }
    d.pre = pre; d.hinge = unit(cross(rot(pre, along), n))
    // Each segment's flesh as a capsule: its middle off the bone, its radius.
    d.flesh = d.skin.map((vs, s) => {
      const a = d.pts[s], ax = unit(sub(d.pts[s + 1], a)), u = unit(cross(ax, rot(transpose(pre), d.hinge))), w = cross(ax, u)
      const span = e => { const q = vs.map(v => dot(sub(v, a), e)).sort((x, y) => x - y); return q.length ? [q[Math.floor(q.length * .05)], q[Math.ceil(q.length * .95) - 1]] : [-.007, .007] }
      const [u0, u1] = span(u), [w0, w1] = span(w)
      return { off: add(mul(u, (u0 + u1) / 2), mul(w, (w0 + w1) / 2)), r: (u1 - u0 + w1 - w0) / 4 }
    })
  }
  return { side, digits, k, n, palm, joints, at }
}

/** Node `i` in the model's frame at the first key of `clip`. */
function world(json, glb, clip, i) {
  const key = p => { const c = clip.channels.find(c => c.target.node === i && c.target.path === p); return c && glb.rows(clip.samplers[c.sampler].output)[0] }
  const node = json.nodes[i], up = json.nodes.findIndex(n => n.children?.includes(i))
  const local = { R: fromQuat(key('rotation') || node.rotation || [0, 0, 0, 1]), t: key('translation') || node.translation || [0, 0, 0] }
  return up < 0 ? local : compose(world(json, glb, clip, up), local)
}
/** Degrees to turn the hand about its knuckles' direction so that its back faces BACK. */
function roll(json, glb, clip, h) {
  const W = world(json, glb, clip, json.nodes.findIndex(n => n.name === 'hand_' + h.side))
  const want = rot(transpose(W.R), h.side === 'r' ? BACK : [-BACK[0], BACK[1], BACK[2]]), back = mul(h.n, -1), flat = v => unit(sub(v, mul(h.k, dot(v, h.k))))
  const a = flat(back), b = flat(want)
  return Math.atan2(dot(cross(a, b), h.k), dot(a, b)) / rad
}

/** Digit `d` after its base turn and its three bends: per segment, how the hand's frame moves it. */
function pose(d, base, bends, hinge) {
  const out = []
  let T = about(d.pts[0], base), h = hinge
  for (let s = 0; s < 3; s++) {
    T = compose(about(apply(T, d.pts[s]), turn(h, bends[s])), T)
    out.push(T)
  }
  return out
}
const capsules = (d, T) => d.flesh.map(({ off, r }, s) => ({ a: apply(T[s], add(d.pts[s], off)), b: apply(T[s], add(d.pts[s + 1], off)), r }))
const clear = (c, others) => Math.min(...others.map(o => segments(c.a, c.b, o.a, o.b) - c.r - o.r))

function solve(hand) {
  const { digits, k, n, palm } = hand, out = {}, caps = {}
  // Fingers: as closed as the palm lets each fingertip come.
  for (const f of FINGERS) {
    const d = digits[f]
    let best = null
    for (let t = .7; t <= 1.12; t += .01) {
      const T = pose(d, d.pre, CURL.map(c => c * t), d.hinge), tip = capsules(d, T)[2], end = tip.b
      const under = palm.filter(v => len(sub(sub(v, end), mul(n, dot(sub(v, end), n)))) < .012).map(v => dot(v, n))
      if (best && under.length && dot(end, n) - tip.r < Math.max(...under) - PALM_GIVE) break
      best = T
    }
    out[f] = best; caps[f] = capsules(d, best)
  }
  // Thumb: its last joint's pad on the outside of the index and middle fingers' middle segments.
  const all = FINGERS.flatMap(f => caps[f]), d = digits.thumb
  const mid = f => lerp(caps[f][1].a, caps[f][1].b, .5), outward = n
  const spot = add(lerp(mid('index'), mid('middle'), .45), mul(outward, (caps.index[1].r + caps.middle[1].r) / 2 + d.flesh[2].r + GAP))
  const cost = ([al, be, tw, g2, g3]) => {
    if (g2 < 0 || g2 > 60 || g3 < 0 || g3 > 70) return Infinity
    const R0 = matmul(turn(n, be), turn(k, al)), meta = rot(R0, sub(d.pts[1], d.pts[0])), R = matmul(turn(meta, tw), R0)
    const T = pose(d, R, [0, g2, g3], rot(R, d.hinge)), c = capsules(d, T)
    const deep = Math.min(clear(c[1], all), clear(c[2], all))
    if (deep < GAP) return 1 + (GAP - deep) * 50
    const pad = lerp(c[2].a, c[2].b, .7)
    // It rests ON the fingers first (the pad, then the whole last segment); how far across is a wish.
    const rests = Math.max(0, clear({ a: pad, b: c[2].b, r: c[2].r }, all) - GAP), lies = Math.max(0, clear({ a: c[2].a, b: c[2].a, r: c[2].r }, all) - GAP)
    return 3 * rests + .5 * lies + .5 * len(sub(pad, spot)) + (Math.abs(al) + Math.abs(be) + 1.5 * Math.abs(tw)) * 2.5e-5 + Math.max(0, g2 - 35) * 5e-5
  }
  // A grid, then the best few refined: one start alone ends in a different fold on the left and the right hand.
  const starts = []
  for (let al = -120; al <= 120; al += 20) for (let be = -100; be <= 100; be += 20) for (let tw = -60; tw <= 60; tw += 20)
    for (let g2 = 0; g2 <= 60; g2 += 20) for (let g3 = 0; g3 <= 60; g3 += 20) { const q = [al, be, tw, g2, g3], c = cost(q); if (c < 1) starts.push([c, q]) }
  starts.sort((a, b) => a[0] - b[0])
  let best = [Infinity]
  for (let own of starts.filter((_, i) => i < 400 && i % 10 === 0)) {
    for (const step of [10, 5, 2, 1, .5]) for (let again = true; again;) {
      again = false
      for (let i = 0; i < 5; i++) for (const s of [-step, step]) { const q = own[1].slice(); q[i] += s; const c = cost(q); if (c < own[0] - 1e-7) { own = [c, q]; again = true } }
    }
    if (own[0] < best[0]) best = own
  }
  const [al, be, tw, g2, g3] = best[1], R0 = matmul(turn(n, be), turn(k, al)), R = matmul(turn(rot(R0, sub(d.pts[1], d.pts[0])), tw), R0)
  out.thumb = pose(d, R, [0, g2, g3], rot(R, d.hinge)); caps.thumb = capsules(d, out.thumb)
  return { turns: out, note: `cost ${(best[0] * 1000).toFixed(1)}, thumb ${best[1].map(x => x.toFixed(0)).join('/')}, pad ${(len(sub(lerp(caps.thumb[2].a, caps.thumb[2].b, .7), spot)) * 1000).toFixed(1)} mm off its spot, ${(Math.min(clear(caps.thumb[1], all), clear(caps.thumb[2], all)) * 1000).toFixed(1)} mm clear` }
}

const args = process.argv.slice(2), check = args.includes('--check'), files = args.filter(a => !a.startsWith('--'))
let bad = 0
for (const file of files.length ? files : BODIES) {
  const glb = new Glb(file), { json } = glb, clip = json.animations.find(a => a.name === CLIP)
  const channel = name => clip.channels.find(c => c.target.path === 'rotation' && json.nodes[c.target.node].name === name)
  const uses = new Map()
  for (const a of json.animations) for (const s of a.samplers) uses.set(s.output, (uses.get(s.output) || 0) + 1)
  for (const side of 'rl') {
    const h = hand(glb, side)
    if (check) {
      // The clip as shipped: each digit's flesh from its own rotations.
      const caps = {}
      for (const f of [...FINGERS, 'thumb']) {
        const d = h.digits[f]; let G = { R: [1, 0, 0, 0, 1, 0, 0, 0, 1], t: [0, 0, 0] }
        const T = d.bones.map((b, s) => {
          const parent = s ? d.bones[s - 1] : { R: [1, 0, 0, 0, 1, 0, 0, 0, 1], t: [0, 0, 0] }
          G = compose(G, { R: fromQuat(glb.rows(clip.samplers[channel(`${f}_0${s + 1}_${side}`).sampler].output)[0]), t: compose(invert(parent), b).t })
          return compose(G, invert(b))
        })
        caps[f] = capsules(d, T)
      }
      const deep = -Math.min(...[1, 2].map(s => clear(caps.thumb[s], FINGERS.flatMap(f => caps[f])))) * 1000, ok = deep < 1.5
      if (!ok) bad++
      console.log(`${ok ? 'ok  ' : 'FAIL'} ${file} ${side}: thumb ${deep > 0 ? deep.toFixed(1) + ' mm into a finger' : 'clear by ' + (-deep).toFixed(1) + ' mm'}`)
      continue
    }
    const { turns, note } = solve(h), angle = roll(json, glb, clip, h)
    if (Math.abs(angle) > 1) {
      const keys = clip.samplers[channel('hand_' + side).sampler]
      if (uses.get(keys.output) > 1) { uses.set(keys.output, uses.get(keys.output) - 1); glb.own(keys) }
      const rows = glb.rows(keys.output), turned = turn(h.k, angle)
      let last = null
      rows.forEach((q, r) => { let v = quat(matmul(fromQuat(q), turned)); if (last && v.reduce((s, x, i) => s + x * last[i], 0) < 0) v = mul(v, -1); rows.write(r, last = v) })
    }
    for (const f of [...FINGERS, 'thumb']) h.digits[f].bones.forEach((bone, s) => {
      const posed = compose(turns[f][s], bone), parent = s ? compose(turns[f][s - 1], h.digits[f].bones[s - 1]) : { R: [1, 0, 0, 0, 1, 0, 0, 0, 1] }
      const q = quat(matmul(transpose(parent.R), posed.R)), keys = clip.samplers[channel(`${f}_0${s + 1}_${side}`).sampler]
      if (uses.get(keys.output) > 1) { uses.set(keys.output, uses.get(keys.output) - 1); glb.own(keys) }
      const rows = glb.rows(keys.output)
      rows.forEach((_, r) => rows.write(r, q))
    })
    console.log(`${file} ${side}: hand rolled ${angle.toFixed(0)} degrees, ${note}`)
  }
  if (!check) glb.save()
}
if (bad) process.exit(1)
