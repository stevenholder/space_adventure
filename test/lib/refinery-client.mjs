import { EVENT, OP, decodeCraftEnd } from './wire.mjs'
const enc = new TextEncoder(), dec = new TextDecoder(), u8 = (n) => new Uint8Array(n)
const frame = (t, b) => { const o = u8(2 + b.length); new DataView(o.buffer).setUint16(0, t, true); o.set(b, 2); return o }
function hello (n_, tk) {
  const n = enc.encode(n_), t = enc.encode(tk)
  const b = u8(2 + 4 + n.length + 4 + t.length), d = new DataView(b.buffer)
  d.setUint16(0, 3, true); d.setUint32(2, n.length, true); b.set(n, 6)
  d.setUint32(6 + n.length, t.length, true); b.set(t, 10 + n.length)
  return frame(1, b)
}
function input (v, mask, seq) {
  const b = u8(25), dv = new DataView(b.buffer)
  for (let i = 0; i < 5; i++) dv.setFloat32(i * 4, v[i] ?? 0, true)
  dv.setUint16(20, mask, true); dv.setUint16(22, seq, true)
  return frame(0x0003, b)
}
function cmd (seq, op, body) {
  const d = enc.encode(JSON.stringify(body)), b = u8(8 + d.length), dv = new DataView(b.buffer)
  dv.setUint16(0, seq, true); dv.setUint16(2, op, true); dv.setUint32(4, d.length, true); b.set(d, 8)
  return frame(0x000e, b)
}
const norm = (v) => { const l = Math.hypot(...v); return v.map((x) => x / l) }
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
const dist = (a, b) => Math.hypot(...sub(a, b))
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const tangent = (d, up) => { const k = dot(d, up); return [d[0] - up[0] * k, d[1] - up[1] * k, d[2] - up[2] * k] }
const wait = async (fn, ms = 6000) => { const t0 = Date.now(); while (Date.now() - t0 < ms) { const v = fn(); if (v) return v; await sleep(25) } return null }
const count = (inv, item) => (inv ?? []).filter((s) => s.item === item).reduce((n, s) => n + s.qty, 0)

function connect (url, name) {
  const ws = new WebSocket(url)
  ws.binaryType = 'arraybuffer'
  const c = { ws, id: 0, ents: new Map(), spawns: new Map(), results: [], xp: [], gathers: [], crafts: [], defs: null, seq: 1 }
  ws.addEventListener('open', () => ws.send(hello(name, '')))
  // A ping every 2 s, as the client does: the server drops a connection
  // silent for 10 s, and a hand channel (crystal ×3 = 10.5 s) is longer.
  const keep = setInterval(() => { if (ws.readyState === 1) { const b = u8(4); new DataView(b.buffer).setUint32(0, Date.now() >>> 0, true); ws.send(frame(0x0008, b)) } }, 2000)
  ws.addEventListener('close', () => clearInterval(keep))
  ws.addEventListener('error', () => {})
  ws.addEventListener('message', (ev) => {
    const dv = new DataView(ev.data), t = dv.getUint16(0, true)
    const pv = new DataView(ev.data, 2), p = new Uint8Array(ev.data, 2)
    if (t === 0x0002) c.id = pv.getUint32(8, true)
    else if (t === 0x0010) c.defs = JSON.parse(dec.decode(p.subarray(4, 4 + pv.getUint32(0, true))))
    else if (t === 0x0005) c.spawns.set(pv.getUint32(0, true), { type: pv.getUint16(4, true), def: dec.decode(p.subarray(10)) })
    else if (t === 0x0006) c.spawns.delete(pv.getUint32(0, true))
    else if (t === 0x0004) {
      const n = pv.getUint16(6, true)
      for (let i = 0; i < n; i++) {
        const o = 8 + i * 54
        c.ents.set(pv.getUint32(o, true), {
          pos: [pv.getFloat32(o + 4, true), pv.getFloat32(o + 8, true), pv.getFloat32(o + 12, true)],
          health: pv.getUint16(o + 50, true),
        })
      }
    } else if (t === 0x0007) {
      const id = pv.getUint16(4, true), data = Buffer.from(p.subarray(10, 10 + pv.getUint32(6, true))), at = Date.now()
      if (id === EVENT.SKILL_XP) c.xp.push({ ...JSON.parse(data.toString('utf8')), at })
      if (id === EVENT.GATHER_END) c.gathers.push({ ...JSON.parse(data.toString('utf8')), at })
      if (id === EVENT.CRAFT_END) c.crafts.push({ ...decodeCraftEnd(data), at })
    } else if (t === 0x000f) {
      c.results.push({ seq: pv.getUint16(0, true), op: pv.getUint16(2, true), status: pv.getUint8(4), body: JSON.parse(dec.decode(p.subarray(9)) || '{}') })
    }
  })
  c.me = () => c.ents.get(c.id)
  c.call = async (op, body) => { const seq = c.seq++; c.ws.send(cmd(seq, op, body)); return wait(() => c.results.find((r) => r.seq === seq)) }
  c.lastXP = (skill) => c.xp.filter((x) => x.skill === skill).at(-1)?.xp ?? 0
  c.byDef = (def) => [...c.spawns].filter(([, v]) => v.def === def).map(([id]) => id)
  c.nearest = (def) => c.byDef(def).filter((id) => c.ents.has(id)).sort((a, b) => dist(c.ents.get(a).pos, c.me().pos) - dist(c.ents.get(b).pos, c.me().pos))
  return c
}

/** Sprint along the surface toward a point, jumping when wedged (t36's walker). */
async function walkTo (c, target, close, timeoutMs = 40000) {
  const at = typeof target === 'function' ? target : () => target
  const t0 = Date.now()
  let lastPos = c.me().pos.slice(), lastMove = Date.now()
  while (Date.now() - t0 < timeoutMs) {
    const d = sub(at(), c.me().pos)
    if (Math.hypot(...d) <= close) break
    const up = norm(c.me().pos)
    if (dist(c.me().pos, lastPos) > 0.5) { lastPos = c.me().pos.slice(); lastMove = Date.now() }
    const mask = Date.now() - lastMove > 1000 ? 0x0003 : 0x0001
    const lk = norm(tangent(d, up))
    c.ws.send(input([0, 1, lk[0], lk[1], lk[2]], mask, c.seq++))
    await sleep(50)
  }
  return dist(at(), c.me().pos)
}
/** Stand still looking at the target's aim point (cmd.go aimHeight). */
async function faceAt (c, pos, aim) {
  for (let i = 0; i < 10; i++) {
    const up = norm(c.me().pos), tUp = norm(pos)
    const eye = c.me().pos.map((x, i) => x + up[i] * 1.7)
    const lk = norm(sub(pos.map((x, i) => x + tUp[i] * aim), eye))
    c.ws.send(input([0, 0, lk[0], lk[1], lk[2]], 0, c.seq++))
    await sleep(60)
  }
}
async function approach (c, id, close, aim) {
  const at = () => c.ents.get(id).pos
  const d = await walkTo(c, at, close)
  await faceAt(c, at(), aim)
  return d
}
const NODE_AIM = 0.6, BENCH_AIM = 0.9
/** gather once and wait for its end; returns { r, end, ms }. */
async function gatherOnce (c, node) {
  await faceAt(c, c.ents.get(node).pos, NODE_AIM)
  const n = c.gathers.length, t0 = Date.now()
  const r = await c.call(OP.GATHER, { node })
  if (r?.status !== 0) return { r }
  const end = await wait(() => c.gathers.length > n ? c.gathers.at(-1) : null, (r.body.duration + 3) * 1000)
  return { r, end, ms: end ? end.at - t0 : -1 }
}
export { connect, wait, sleep, count, approach, gatherOnce, NODE_AIM, BENCH_AIM, norm, sub, dist, input, tangent }
