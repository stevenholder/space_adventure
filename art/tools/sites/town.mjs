/**
 * A town on paper: puts kit pieces down in metres east and north of a node, knows what their solids
 * cover, and says what stands in what's way. sites/<ID>.mjs lay a place out with it (docs/FRONTIER.md).
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const art = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
export const out = path.resolve(art, "../server/data/frontier/sites");
const RAD = Math.PI / 180, CELL = 0.5;
const TRUCK = { long: 8, wide: 2.8, turn: 10 };
const OVER = /[.](slips|quay_steps|ditchbridge|bargeshed|quaywall|quaywall_6|quaywall_steps|freightramp|kelpshed|boathouse|trench|trench_covered|trench_stairs|trench_end|trench_bridge)$/;                   // buildings whose own floor stands over a pit
const cache = new Map();
/** A piece's solids and points, each solid as its middle, axes and half sizes in the piece's own frame. */
export function piece(id) {
  if (!cache.has(id)) {
    const file = path.join(art, "structs", id.replace(/^struct\./, "").replace(".", "_") + ".solids.json");
    const doc = JSON.parse(fs.readFileSync(file, "utf8"));
    for (const s of doc.solids) {
      const [x, y, z, w] = s.quat;
      s.ax = [[1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w)], [2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w)], [2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y)]];
    }
    cache.set(id, doc);
  }
  return cache.get(id);
}
export const turn = (yaw, x, z) => { const s = Math.sin(yaw * RAD), c = Math.cos(yaw * RAD); return [c * x + s * z, c * z - s * x]; };
const r2 = (v) => Math.round(v * 100) / 100 + 0;

/** Points along [[e, n, h]...], about every `step` metres: [e, n, h, heading in degrees]. */
export function along(pts, step = 1) {
  const res = [];
  for (let i = 0; i + 1 < pts.length; i++) {
    const [a, b] = [pts[i], pts[i + 1]], d = Math.hypot(b[0] - a[0], b[1] - a[1]), n = Math.max(1, Math.round(d / step));
    for (let k = 0; k < n + (i + 2 === pts.length); k++) res.push([a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n, (a[2] ?? 0) + ((b[2] ?? 0) - (a[2] ?? 0)) * k / n, Math.atan2(b[0] - a[0], b[1] - a[1]) / RAD]);
  }
  return res;
}
/** A line with its corners rounded. */
export function bend(pts, times = 2) {
  for (let t = 0; t < times; t++) pts = [pts[0], ...pts.slice(0, -1).flatMap((a, i) => { const b = pts[i + 1], q = (k) => [0, 1, 2].map((j) => (a[j] ?? 0) + ((b[j] ?? 0) - (a[j] ?? 0)) * k); return [i ? q(0.25) : null, i + 2 < pts.length ? q(0.75) : null].filter(Boolean); }), pts.at(-1)];
  return pts.map((p) => p.map(r2));
}

export class Town {
  /** floor: ids (without the faction) that are ground to walk and drive on. r: half the size of the map. */
  constructor(id, kit, { r = 400, floor = [], seed = 7 } = {}) {
    Object.assign(this, { id, kit, r, n: Math.round(2 * r / CELL), floor: new Set(floor), level: [], cut: [], roads: [], put: [], people: [], nodes: [], marks: [], join: [], gates: [], keep: [], lines: [], seed, planted: [] });
  }
  rnd() { return (this.seed = (this.seed * 16807) % 2147483647) / 2147483647; }
  pick(l) { return l[Math.floor(this.rnd() * l.length)]; }
  full(id) { return id.startsWith("struct.") ? id : `struct.${this.kit}.${id}`; }
  pad(e0, n0, e1, n1, h, slope) { this.level.push({ east: r2((e0 + e1) / 2), north: r2((n0 + n1) / 2), width: r2(e1 - e0), depth: r2(n1 - n0), height: h, yaw: 0, ...(slope && { slope }) }); }
  road(width, pts, soft = 2) { const points = bend(pts, soft); this.roads.push({ width, points }); this.lines.push({ width, points }); return points; }
  /** A road the world makes itself: known here, not written. */
  known(width, pts) { this.lines.push({ width, points: pts }); }
  add(id, east, north, yaw = 0, height = this.height(east, north), more = {}) {
    const p = { id: this.full(id), east: r2(east), north: r2(north), yaw: r2(((yaw % 360) + 360) % 360), height: r2(height), ...more };
    this.put.push(p);
    this._boxes = null;
    return p;
  }
  person(def, route, jobs, yaw = 0) {
    const [a, ...rest] = route, p = { def, east: r2(a[0]), north: r2(a[1]), height: r2(a[2] ?? this.height(a[0], a[1])), yaw };
    if (rest.length) p.route = rest.map((q) => [r2(q[0]), r2(q[1]), r2(q[2] ?? this.height(q[0], q[1]))]);
    if (jobs) p.jobs = jobs;
    this.people.push(p);
  }
  /** What is levelled there, by the pads; the last one laid wins. */
  height(e, n) {
    let h = 0;
    for (const l of this.level) if (on(l, e, n)) h = l.height;
    return h;
  }
  onPad(e, n, by = 0) { return Math.hypot(e, n) < 148 - by || this.level.some((l) => on(l, e, n, by)); }

  solids(p) {
    return piece(p.id).solids.map((s) => {
      const [x, z] = turn(p.yaw, s.center[0], s.center[2]);
      return { c: [p.east + x, p.height + s.center[1], p.north + z], h: s.half, ax: s.ax.map((a) => { const [u, w] = turn(p.yaw, a[0], a[2]); return [u, a[1], w]; }), kind: s.kind, p };
    });
  }
  boxes() { return (this._boxes ??= this.put.map((p) => ({ p, s: this.solids(p) }))); }
  points(p, name) {
    return (piece(p.id).points ?? []).filter((q) => q.name.split(".")[0] === name).map((q) => { const [x, z] = turn(p.yaw, q.pos[0], q.pos[2]); return { name: q.name, east: p.east + x, north: p.north + z, height: p.height + q.pos[1], yaw: p.yaw + q.yaw, p }; });
  }
  isFloor(p) { return this.floor.has(p.id.split(".").at(-1)); }

  /** The map: g is the height of what one stands on, no is where something is in the way over it. */
  map(ground) {
    const { n, r } = this, g = new Float32Array(n * n), no = new Uint8Array(n * n), who = new Int32Array(n * n).fill(-1);
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) g[j * n + i] = ground(-r + (i + 0.5) * CELL, -r + (j + 0.5) * CELL);
    const each = (b, f, least = 0) => {                 // the cells under a solid: top and bottom of it there; a thin rail still takes a cell
      const s = { ...b, h: b.h.map((v, q) => (Math.abs(b.ax[q][1]) < 0.3 ? Math.max(v, least) : v)) };
      const e = [0, 2].map((k) => s.ax.reduce((t, a, q) => t + Math.abs(a[k]) * s.h[q], 0));
      const i0 = Math.max(0, Math.floor((s.c[0] - e[0] + r) / CELL)), i1 = Math.min(n - 1, Math.floor((s.c[0] + e[0] + r) / CELL));
      const j0 = Math.max(0, Math.floor((s.c[2] - e[1] + r) / CELL)), j1 = Math.min(n - 1, Math.floor((s.c[2] + e[1] + r) / CELL));
      for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
        const d = [-r + (i + 0.5) * CELL - s.c[0], 0, -r + (j + 0.5) * CELL - s.c[2]];
        let a = -1e9, b = 1e9;
        for (let q = 0; q < 3 && a <= b; q++) {
          const o = d[0] * s.ax[q][0] + d[2] * s.ax[q][2], v = s.ax[q][1];
          if (Math.abs(v) < 1e-6) { if (Math.abs(o) > s.h[q]) b = -2e9; continue; }
          const t = [(-s.h[q] - o) / v, (s.h[q] - o) / v].sort((x, y) => x - y);
          a = Math.max(a, t[0]); b = Math.min(b, t[1]);
        }
        if (a <= b) f(j * n + i, s.c[1] + a, s.c[1] + b);
      }
    };
    const all = this.boxes();
    for (const { p, s } of all) { const top = p.height + (/terrace/.test(p.id) ? 4.2 : 0.3); if (this.isFloor(p) || OVER.test(p.id)) for (const q of s) each(q, (c, lo, hi) => { if (hi > g[c] && hi < top) g[c] = hi; }); }
    all.forEach(({ s }, k) => { for (const q of s) each(q, (c, lo, hi) => { if (lo < g[c] + 1.9 && hi > g[c] + 0.35) { no[c] = 1; who[c] = k; } else if (lo < g[c] + 3.6 && hi > g[c] + 0.35 && !no[c]) { no[c] = 2; who[c] = k; } }, CELL / 2); });
    this.m = { g, no, who, at: (e, z) => { const i = Math.floor((e + r) / CELL), j = Math.floor((z + r) / CELL); return i < 0 || j < 0 || i >= n || j >= n ? -1 : j * n + i; } };
    return this.m;
  }

  /** Can one walk straight from a to b (after map)? */
  clear(a, b) {
    const { g, no, at } = this.m;
    let last = null;
    for (const [e, n] of along([a, b], 0.25)) for (const [x, z] of [[0, 0], [0.4, 0], [-0.4, 0], [0, 0.4], [0, -0.4]]) {
      const c = at(e + x, n + z);
      if (c < 0 || no[c] === 1) return false;
      if (!x && !z) { if (last !== null && Math.abs(g[c] - last) > 0.4) return false; last = g[c]; }
    }
    return true;
  }
  /** Does this piece fit there: no solid in another's, off the roads, out of what is kept clear? */
  fits(p, gap = 0.4, road = 1) {
    const mine = this.solids(p).filter((s) => s.c[1] + s.h[1] > p.height + 0.35);
    const near = this.boxes().filter((b) => Math.hypot(b.p.east - p.east, b.p.north - p.north) < 62).map((b) => {
      const up = this.isFloor(b.p) ? p.height + 0.35 : -99;     // the edge of a terrace; a building with its floor
      return b.s.filter((t) => t.c[1] + t.h[1] > up);
    });
    for (const s of mine) {
      for (const b of near) for (const t of b) if (meet(s, t, gap)) return false;
      const corners = [[-1, -1], [1, -1], [1, 1], [-1, 1], [0, 0]].map(([i, k]) => [s.c[0] + s.ax[0][0] * s.h[0] * i + s.ax[2][0] * s.h[2] * k, s.c[2] + s.ax[0][2] * s.h[0] * i + s.ax[2][2] * s.h[2] * k]);
      for (const [e, n] of corners) {
        if (this.toRoad(e, n) < road) return false;
        for (const k of this.keep) if (k.r ? Math.hypot(e - k.e, n - k.n) < k.r : inside(k, e, n)) return false;
      }
    }
    return true;
  }
  toRoad(e, n) {
    let best = 1e9;
    for (const l of [...this.lines, ...(this.ways ?? [])]) for (let i = 0; i + 1 < l.points.length; i++) {
      const [a, b] = [l.points[i], l.points[i + 1]], dx = b[0] - a[0], dz = b[1] - a[1], t = Math.max(0, Math.min(1, ((e - a[0]) * dx + (n - a[1]) * dz) / (dx * dx + dz * dz || 1)));
      best = Math.min(best, Math.hypot(e - a[0] - dx * t, n - a[1] - dz * t) - l.width / 2);
    }
    return best;
  }
  /** The ways in and the bays of all there is stay free from now on. */
  keepDoors() {
    this.keep = this.keep.filter((k) => !k.door);
    for (const { p } of this.boxes()) {
      for (const d of this.points(p, "door")) this.keep.push({ door: 1, e: d.east, n: d.north, yaw: d.yaw, a: 0.9, b0: 0.6, b1: 3 });
      for (const d of this.points(p, "bay")) this.keep.push({ door: 1, e: d.east, n: d.north, yaw: d.yaw, a: 2.8, b0: 0, b1: 15 });
    }
  }
  tryAdd(id, e, n, yaw = 0, h = this.height(e, n), gap = 0.4, road = 1) {
    const p = { id: this.full(id), east: e, north: n, yaw, height: h };
    return this.fits(p, gap, road) ? this.add(id, e, n, yaw, h) : null;
  }

  /** Everything that is wrong with it. */
  check(ground, start = [0, 0]) {
    const bad = [], m = this.map(ground), { n } = this, name = (p) => `${p.id.split(".").at(-1)} at ${p.east} ${p.north}`;
    const hard = this.boxes().filter((b) => !this.isFloor(b.p)).map((b) => ({ p: b.p, s: b.s.filter((s) => s.c[1] + s.h[1] > b.p.height + 0.35) }));
    for (let i = 0; i < hard.length; i++) for (let j = i + 1; j < hard.length; j++) {
      const [a, b] = [hard[i], hard[j]];
      if (Math.hypot(a.p.east - b.p.east, a.p.north - b.p.north) > 70 || (a.p.with && a.p.with === b.p.with)) continue;
      if (a.s.some((s) => b.s.some((t) => meet(s, t, -0.12)))) bad.push(`${name(a.p)} stands in ${name(b.p)}`);
    }
    // No ground comes up through a floor (a pad of a neighbour, a slope). Works with the true ground of heights.mjs.
    if (ground) for (const { p, s } of this.boxes()) if (!this.isFloor(p) && !OVER.test(p.id)) {
      let up = 0;
      for (const q of s) if (Math.abs(q.c[1] + q.h[1] - p.height - 0.08) < 0.06 && q.h[0] > 1.5 && q.h[2] > 1.5)
        for (let a = -5; a <= 5; a++) for (let b = -5; b <= 5; b++) up = Math.max(up, ground(q.c[0] + (q.ax[0][0] * q.h[0] * a + q.ax[2][0] * q.h[2] * b) / 5, q.c[2] + (q.ax[0][2] * q.h[0] * a + q.ax[2][2] * q.h[2] * b) / 5) - q.c[1] - q.h[1]);
      if (up > 0.05) bad.push(`${name(p)}: the ground comes ${r2(up)} m over its floor`);
    }
    for (const l of this.lines) {
      const hit = new Set();
      for (const [e, z, , yaw] of along(l.points)) for (let k = -l.width / 2 + 0.3; k <= l.width / 2 - 0.3; k += 0.5) {
        const [x, y] = turn(yaw, k, 0), c = m.at(e + x, z + y);
        if (c >= 0 && (m.no[c] === 1 || (l.width > 3 && m.no[c])) && !hit.has(m.who[c])) { hit.add(m.who[c]); bad.push(`${name(this.put[m.who[c]])} stands on a road at ${r2(e + x)} ${r2(z + y)}`); }
      }
    }
    // On foot: 0.35 m to each side, steps of 0.45 m at most from cell to cell.
    const tight = new Uint8Array(n * n);
    for (let j = 1; j < n - 1; j++) for (let i = 1; i < n - 1; i++) { const c = j * n + i; tight[c] = m.no[c] === 1 || (m.no[c - 1] === 1 && m.no[c + 1] === 1) || (m.no[c - n] === 1 && m.no[c + n] === 1) ? 1 : 0; }
    const seen = new Uint8Array(n * n), q = [m.at(...start)];
    for (const { p } of this.boxes()) if (OVER.test(p.id)) for (const w of this.points(p, "work")) q.push(m.at(w.east, w.north));   // solids.mjs saw that one gets there, below this map's one floor
    for (const c of q) seen[c] = 1;
    while (q.length) { const c = q.pop(); for (const d of [c - 1, c + 1, c - n, c + n]) if (d >= 0 && d < n * n && !seen[d] && !tight[d] && Math.abs(m.g[d] - m.g[c]) < 0.45) { seen[d] = 1; q.push(d); } }
    const walked = (e, z, r = 2) => { for (let a = -r; a <= r; a++) for (let b = -r; b <= r; b++) { const c = m.at(e + a * CELL, z + b * CELL); if (c >= 0 && seen[c]) return true; } return false; };
    for (const { p } of this.boxes()) for (const d of this.points(p, "door")) {
      const [x, z] = turn(d.yaw, 0, 1.9);
      if (!walked(d.east + x, d.north + z)) bad.push(`${name(p)}: nobody gets to ${d.name}`);
    }
    for (const p of this.people) for (const [i, a] of [[p.east, p.north, p.height], ...(p.route ?? [])].entries()) {
      if (a[2] - m.g[m.at(a[0], a[1])] > 0.6) continue;   // up a floor: the piece's own check saw to it
      if (!walked(a[0], a[1], 2)) bad.push(`${p.def}: nobody can stand at ${a}`);
      const b = i ? p.route[i - 2] ?? [p.east, p.north] : null;
      if (b) for (const [e, z] of along([b, a], 0.5)) { const c = m.at(e, z); if (m.no[c] === 1) { bad.push(`${p.def} walks into ${name(this.put[m.who[c]])} at ${r2(e)} ${r2(z)}`); break; } }
    }
    this.trucks(m, bad, name);
    return bad;
  }

  /** A truck, 8 x 2.8 m with a turning circle of 10 m, drives from a road to every bay and back out. */
  trucks(m, bad, name) {
    const { r } = this, D = 24, step = 1.9, cell = 1.25, N = Math.ceil(2 * r / cell), dyaw = step / TRUCK.turn / RAD, spots = [];
    for (const l of [-3.6, -1.8, 0, 1.8, 3.6]) for (const w of [-1.3, 0, 1.3]) spots.push([w, l]);
    const stop = (e, z, yaw) => {                       // the first thing in its way
      let lo = 1e9, hi = -1e9;
      const s = Math.sin(yaw * RAD), c = Math.cos(yaw * RAD);
      for (const [a, b] of spots) { const q = m.at(e + c * a + s * b, z + c * b - s * a); if (q < 0 || m.no[q]) return q < 0 ? "the edge" : name(this.put[m.who[q]]); lo = Math.min(lo, m.g[q]); hi = Math.max(hi, m.g[q]); }
      return hi - lo < 2.6 ? null : "a slope";          // 18 degrees along it
    };
    // Every place and heading it gets to from the main roads, forwards and back.
    const seen = new Uint8Array(N * N * D), q = [];
    const key = (e, z, yaw) => (Math.floor((z + r) / cell) * N + Math.floor((e + r) / cell)) * D + (Math.round((((yaw % 360) + 360) % 360) / (360 / D)) % D);
    for (const l of this.lines) if (l.main) for (const a of along(l.points, 4)) for (const y of [a[3], a[3] + 180]) if (Math.hypot(a[0], a[1]) < r - 6 && !stop(a[0], a[1], y)) { seen[key(a[0], a[1], y)] = 1; q.push([a[0], a[1], y]); }
    while (q.length) {
      const [e, z, y] = q.pop();
      for (const d of [1, -1]) for (const k of [0, 1, -1]) {
        const yaw = y + d * k * dyaw, h = (y + yaw) / 2 * RAD, a = e + d * step * Math.sin(h), b = z + d * step * Math.cos(h);
        if (Math.max(Math.abs(a), Math.abs(b)) > r - 6 || seen[key(a, b, yaw)] || stop(a, b, yaw)) continue;
        seen[key(a, b, yaw)] = 1; q.push([a, b, yaw]);
      }
    }
    for (const { p } of this.boxes()) for (const b of this.points(p, "bay")) {
      const [x, z] = turn(b.yaw, 0, 10.5), by = stop(b.east + x, b.north + z, b.yaw);
      if (by) bad.push(`${name(p)}: ${b.name} is shut by ${by}`);
      else if (![0, 1, -1].some((i) => [0, 1, -1].some((k) => seen[key(b.east + x + i * cell, b.north + z + k * cell, b.yaw)] || seen[key(b.east + x + i * cell, b.north + z + k * cell, b.yaw + 180)]))) bad.push(`${name(p)}: no truck gets from ${b.name} to a main road`);
    }
  }

  // ---- what a place outside the capitals needs (docs/FRONTIER.md "Who does what") ----------------------------

  /** The roads of the network through this place, as the generator runs them: known here, the wide ones lead trucks in. */
  network() {
    const data = path.resolve(art, "../server/data/frontier"), at = JSON.parse(fs.readFileSync(path.join(data, "layouts.json")))[this.id], ways = JSON.parse(fs.readFileSync(path.join(data, "world.json"))).edges;
    const all = [];
    for (const [to, pts] of Object.entries(at.links)) {
      const type = ways.find((w) => (w.a === this.id && w.b === to) || (w.b === this.id && w.a === to))?.type, width = { road: 12, track: 7 }[type] ?? 2.5;
      this.lines.push({ width, points: pts.map((p) => [...p, 0]), main: width > 5, to });
      const edge = [pts[0], pts.at(-1)].sort((a, b) => Math.hypot(...b) - Math.hypot(...a))[0];
      all.push({ to, type, east: edge[0], north: edge[1] });
      if (width > 5) {                                                        // for layout.py: where trucks come in, or, where the pads end before, where the way leaves them
        const out = [edge.map((v) => v * 0.97), ...along(edge === pts[0] ? pts : [...pts].reverse(), 2)].map((q) => q.slice(0, 2)), q = out.find(([e, n]) => this.onAnyPad(e, n, 4.5)) ?? out[0];
        this.gates.push([...q.map(r2), r2(Math.atan2(q[0], q[1]) / RAD)]);
      }
    }
    return all;
  }
  /** The true ground and the ways on it, from heights.mjs; without the file what the pads say. */
  read(file) {
    if (!file) return (this.ground = (e, n) => this.height(e, n));
    const round = file.replace(/[.]h$/, ".json");                            // the ways as they run beyond the plan's edge
    if (round !== file && fs.existsSync(round)) this.ways = JSON.parse(fs.readFileSync(round)).Ways.map((w) => ({ ...w, points: w.points.filter(([e, n]) => Math.hypot(e, n) < 240) })).filter((w) => w.points.length > 1);
    const raw = fs.readFileSync(file), g = new Float32Array(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.length)), n = Math.sqrt(g.length), step = 800 / (n - 1);
    return (this.ground = (e, z) => { const x = Math.min(n - 1.001, Math.max(0, (e + 400) / step)), y = Math.min(n - 1.001, Math.max(0, (z + 400) / step)), i = Math.floor(x), j = Math.floor(y), a = x - i, b = y - j; return (g[j * n + i] * (1 - a) + g[j * n + i + 1] * a) * (1 - b) + (g[(j + 1) * n + i] * (1 - a) + g[(j + 1) * n + i + 1] * a) * b; });
  }
  onAnyPad(e, n, by = 0) { return this.level.some((l) => on(l, e, n, by)); }
  /** Where the ground is: a pad's height on one, else what heights.mjs measured. */
  top(e, n) { return this.onAnyPad(e, n) ? this.height(e, n) : r2(this.ground(e, n)); }
  /** Stands it on the ground, where nothing is in its way; says so when it finds no room. */
  set(id, e, n, yaw = 0, { gap = 0.3, road = 0.4, sink = 0, must = true } = {}) {
    let p = null;                                        // it moves aside a little where something stands
    for (const [a, b] of [[0, 0], ...[0.7, 1.4, 2.1, 3, 4, 5, 6].flatMap((d) => [0, 45, 90, 135, 180, 225, 270, 315].map((q) => turn(q, 0, d)))]) if ((p = this.tryAdd(id, e + a, n + b, yaw, this.top(e + a, n + b) - sink, gap, road))) break;
    if (!p && must) (this.missed ??= []).push(`${id} at ${r2(e)} ${r2(n)}`);
    return p;
  }
  /** Tiles of floor over a rectangle, a hand lower than the buildings' own floors. */
  tiles(id, size, e0, n0, e1, n1, h = 0) { for (let e = e0 + size / 2; e < e1; e += size) for (let n = n0 + size / 2; n < n1; n += size) this.add(id, e, n, 0, h - 0.03); }
  /**
   * What is left over grows, thickest away from the middle: rows of [ids, room, how many]; where(e, n) says where not.
   * It stays off floors, roads, doors and what is too steep.
   */
  green(rows, { reach = 120, where = () => true, edge = 0 } = {}) {
    const floors = this.put.filter((p) => this.isFloor(p)).map((p) => [p, { yard: 8, yard_half: 8, paving: 8, paving_small: 4, pad: 13, quay: 6, boardwalk: 4, boardwalk_bend: 3, boardwalk_tee: 3 }[p.id.split(".").at(-1)] ?? 6]);
    const flat = (e, n, by) => { const h = [[0, 0], [by, 0], [-by, 0], [0, by], [0, -by]].map(([a, b]) => this.ground(e + a, n + b)); return Math.max(...h) - Math.min(...h) < by * 0.9; };
    for (const [ids, room, most] of rows) for (let i = 0, k = 0; i < most * 60 && k < most; i++) {
      const r = reach * Math.sqrt(edge + (1 - edge) * this.rnd()), a = 2 * Math.PI * this.rnd(), e = r * Math.sin(a), n = r * Math.cos(a);
      if (!where(e, n) || this.toRoad(e, n) < room || !flat(e, n, room + 1) || floors.some(([p, q]) => Math.abs(p.east - e) < q + room && Math.abs(p.north - n) < q + room)) continue;
      if (this.planted.some((q) => Math.hypot(q[0] - e, q[1] - n) < q[2] + room) || this.keep.some((q) => q.r && Math.hypot(e - q.e, n - q.n) < room + q.r)) continue;
      const h = r2(this.ground(e, n) - 0.05), near = { id: this.full(this.probe ?? "planter_tree"), yaw: 0, height: h };
      if (!(room > 3 ? [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1], [0.7, 0.7], [-0.7, 0.7], [0.7, -0.7], [-0.7, -0.7], [0.5, 0], [-0.5, 0], [0, 0.5], [0, -0.5]] : [[0, 0]]).every(([a, b]) => this.fits({ ...near, east: e + a * room * 0.75, north: n + b * room * 0.75 }, 0.3, 0.6))) continue;
      this.add(this.pick(ids), e, n, Math.floor(this.rnd() * 360), h);
      this.planted.push([e, n, room]);
      k++;
    }
  }
  /** Whoever works stands where the pieces say so: to and fro at a machine, still up a floor. trade: { piece: [names] }. */
  staff(trade, prefix, most = 99) {
    let k = 0;
    for (const p of [...this.put]) for (const [i, q] of this.points(p, "work").entries()) {
      const who = trade[p.id.split(".").at(-1)];
      if (!who || !who[i] || k >= most) continue;
      k++;
      const [x, z] = turn(q.yaw, 0, 1.4), back = [30, -30, 60, -60, 90, -90, 150, 180].flatMap((a) => [3, 2].map((d) => turn(q.yaw + 180 + a, 0, d))).map(([a, b]) => [q.east + a, q.north + b]).find((b) => this.clear([q.east, q.north], b));
      if (Math.abs(q.height - p.height) > 0.3 || !back) this.person(prefix + who[i], [[q.east, q.north, q.height]], null, r2(((q.yaw % 360) + 360) % 360));
      else this.person(prefix + who[i], [[...back, q.height], [q.east, q.north, q.height]], [{ stop: 0, action: "service", face: [q.east + x, q.north + z, q.height] }]);
    }
    return k;
  }
  /** People on their way, there and back, with something to do at the ends: [name, [[e, n]...]]. */
  walks(list, prefix) {
    const act = { porter: "deliver", loader: "deliver", stevedore: "deliver", courier: "deliver", handler: "deliver", trader: "shop", ranger: "watch" };
    for (const [who, way] of list) {
      const ok = [];                                     // each stop moves aside a little where something stands
      for (const [e, n] of way) {
        const q = [[0, 0], ...[0.6, 1.2, 1.8].flatMap((d) => [0, 45, 90, 135, 180, 225, 270, 315].map((a) => turn(a, 0, d)))].map(([a, b]) => [e + a, n + b]).find((q) => this.clear(ok.at(-1) ?? q, q));
        if (q) ok.push(q);
      }
      if (ok.length < way.length) { (this.missed ??= []).push(`the walk of ${who} at ${way[0]}`); continue; }
      const top = ([e, n]) => [e, n, this.m.g[this.m.at(e, n)]], last = ok.length - 2, a = act[who] ?? "service";
      this.person(prefix + who, ok.map(top), [...(a === "deliver" && last ? [{ stop: 0, action: "load", face: top(ok[0]) }] : []), { stop: last, action: a, face: top([ok.at(-1)[0] + 0.7, ok.at(-1)[1] + 1.2]) }]);
    }
  }
  /** The garrison (docs/FRONTIER-WAR.md): no rounds, no jobs. [guard|gunner, east, north, yaw, height over the node]. */
  garrison(list) { for (const [who, e, n, yaw, h] of list) this.person(`npc.${this.kit}.${who}`, [[e, n, h ?? this.m.g[this.m.at(e, n)]]], null, yaw); }
  /** A named spot of a place: `capture`, `counter`, in a capital `recruit` and `store`; from a piece's point, moved by dx dz. */
  mark(id, at, dx = 0, dz = 0) { this.marks.push({ id, east: r2(at.east + dx), north: r2(at.north + dz), height: r2(at.height) }); }
  the(id, name, i = 0) { const p = this.put.filter((q) => q.id === this.full(id))[i], [head] = name.split("."); return this.points(p, head).find((q) => q.name === name); }

  /** Checks, says what there is, and writes it when all is well. */
  finish(notes, start, force) {
    const bad = [...(this.missed ?? []).map((q) => `no room for ${q}`), ...this.check(this.ground, start).filter((b) => !(this.allow ?? []).some((q) => q.test(b)))], kinds = {};   // allow: a booth in the middle of a road and the like
    for (const e of ["capture", "counter"]) if (!this.marks.some((q) => q.id === e)) bad.push(`no mark ${e}`);
    bad.slice(0, 80).forEach((b) => console.error("FAIL", b));
    for (const p of this.put) kinds[p.id.split(".").at(-1)] = (kinds[p.id.split(".").at(-1)] ?? 0) + 1;
    console.log(Object.entries(kinds).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${k} ${v}`).join(", "));
    const armed = this.people.filter((p) => /[.](guard|gunner)$/.test(p.def) && !/haven/.test(p.def)).length;
    console.log(`${this.id}: ${this.put.length} pieces, ${this.people.length - armed} people, ${armed} guards, ${this.nodes.length} nodes, ${bad.length} problems`);
    if (!bad.length || force) this.save(notes);
    return bad.length ? 1 : 0;
  }

  save(notes) {
    const line = (v) => " " + JSON.stringify(v), list = (k) => `"${k}": [\n${this[k].map(line).join(",\n")}\n]`;
    const put = this.put.map(({ with: _, ...p }) => p);
    fs.mkdirSync(out, { recursive: true });
    fs.writeFileSync(path.join(out, `${this.id}.json`), `{\n"id": "${this.id}",\n"made_by": "${notes}",\n${this.frost ? `"frost": ${this.frost},\n` : ""}${this.rust ? `"rust": ${this.rust},\n` : ""}${this.open ? `"open": ${this.open},\n` : ""}${["level", "cut", "roads"].map(list).join(",\n")},\n"put": [\n${put.map(line).join(",\n")}\n],\n${[...["join", "gates", "marks"].filter((k) => this[k].length), "people", "nodes"].map(list).join(",\n")}\n}\n`);
    return put.length;
  }
}

function on(l, e, n, by = 0) { const s = Math.sin(l.yaw * RAD), c = Math.cos(l.yaw * RAD), a = e - l.east, b = n - l.north; return Math.abs(a * c - b * s) <= l.width / 2 - by && Math.abs(a * s + b * c) <= l.depth / 2 - by; }
function inside(k, e, n) { const s = Math.sin(k.yaw * RAD), c = Math.cos(k.yaw * RAD), dx = e - k.e, dz = n - k.n, b = dx * s + dz * c, a = dx * c - dz * s; return Math.abs(a) < k.a && b > k.b0 && b < k.b1; }

/** Two boxes in space, one of them grown by gap: do they meet? */
export function meet(a, b, gap = 0) {
  const d = [0, 1, 2].map((i) => b.c[i] - a.c[i]), R = (s, L) => s.h.reduce((t, h, q) => t + Math.abs(L[0] * s.ax[q][0] + L[1] * s.ax[q][1] + L[2] * s.ax[q][2]) * h, 0);
  if (Math.hypot(...d) > Math.hypot(...a.h) + Math.hypot(...b.h) + Math.max(gap, 0)) return false;
  const axes = [...a.ax, ...b.ax];
  for (const u of a.ax) for (const v of b.ax) { const x = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]], l = Math.hypot(...x); if (l > 0.02) axes.push(x.map((t) => t / l)); }
  return axes.every((L) => Math.abs(d[0] * L[0] + d[1] * L[1] + d[2] * L[2]) < R(a, L) + R(b, L) + gap);
}
