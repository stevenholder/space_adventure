/**
 * What the small places are laid out with: a Town (town.mjs) in a frame of its own, x to the right and
 * y ahead of whoever comes in by the way that leads there, and helpers that put things where they fit.
 * The arrangements are in places.mjs, the twelve expeditions and the first five in special.mjs.
 */
import fs from "node:fs";
import { Town, along, meet, piece, turn } from "./town.mjs";

const RAD = Math.PI / 180, S = 141;
export const LIMIT = { put: 60, people: 5 };

/** A stream of numbers of its own for every place. */
export function stream(text) {
  let h = 1779033703 ^ text.length;
  for (const c of text) { h = Math.imul(h ^ c.charCodeAt(0), 3432918353); h = (h << 13) | (h >>> 19); }
  const f = () => { h = (h + 0x6d2b79f5) | 0; let t = Math.imul(h ^ (h >>> 15), 1 | h); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  f.in = (a, b) => a + (b - a) * f();
  f.of = (list) => list[Math.floor(f() * list.length)];
  return f;
}

/** The dump of places.go.txt. */
export function dump(file) {
  const all = JSON.parse(fs.readFileSync(file + ".json", "utf8")), raw = fs.readFileSync(file + ".bin");
  const g = new Float32Array(raw.buffer, raw.byteOffset, raw.length / 4), res = new Map();
  all.forEach((p, i) => {
    const grid = (k) => { const v = g.subarray((2 * i + k) * S * S, (2 * i + k + 1) * S * S); return (e, n) => { const x = Math.max(0, Math.min(S - 1.001, e + 70)), y = Math.max(0, Math.min(S - 1.001, n + 70)), c = Math.floor(x), r = Math.floor(y), a = x - c, b = y - r, o = r * S + c; return (v[o] * (1 - a) + v[o + 1] * a) * (1 - b) + (v[o + S] * (1 - a) + v[o + S + 1] * a) * b; }; };
    res.set(p.id, { ...p, Lines: p.Lines ?? [], Plants: p.Plants ?? [], h: grid(0), w: grid(1) });
  });
  return res;
}

const wild = (s) => `struct.wild.${s}`;
/** What each faction builds with, and what each kind of land has. */
export const KIT = {
  c: { name: "compact", lamp: "struct.compact.lamp", sign: "struct.compact.sign", box: ["struct.compact.container", "struct.compact.container_pale"], truck: "struct.compact.truck", wall: "struct.compact.lowwall", cart: "struct.compact.cart", seat: "struct.compact.planter", house: "struct.compact.home", gate: "struct.compact.checkpoint", floor: "struct.compact.paving_small", flag: "struct.compact.flagpole" },
  l: { name: "league", lamp: "struct.league.lamppost", sign: "struct.league.sign", box: ["struct.league.freight", "struct.league.skip"], truck: "struct.league.trailer", wall: "struct.league.block3", cart: "struct.league.crates", seat: "struct.league.seat", house: "struct.league.cabin", gate: "struct.league.checkpoint", floor: "struct.league.yardhalf", flag: wild("flags") },
  a: { name: "assembly", lamp: "struct.assembly.lamp", sign: "struct.assembly.sign", box: ["struct.common.crates", "struct.common.pallet"], truck: "struct.assembly.cart", wall: "struct.assembly.low_wall", cart: "struct.assembly.cart", seat: "struct.assembly.bench", house: "struct.assembly.home_c", gate: "struct.assembly.checkpoint", floor: "struct.compact.paving_small", flag: wild("flags") },
};
export const LAND = {
  gold: { s: "", cave: "cave_basalt", crop: "fibre", tree: ["struct.compact.tree", "struct.compact.sapling", "struct.compact.grove_low"], bush: ["struct.compact.shrubs", "struct.compact.heath"], outcrop: ["outcrop", "outcrop_basalt"], seam: "seam_blue" },
  red: { s: "_red", cave: "cave_red", crop: "fibre", tree: ["struct.league.tree"], bush: ["struct.league.brush"], outcrop: ["outcrop_red"], seam: "seam_amber" },
  wet: { s: "_moss", cave: "cave_moss", crop: "sail", tree: ["struct.assembly.maple", "struct.assembly.fir_c", "struct.assembly.fir_b"], bush: ["struct.assembly.shrub", "struct.assembly.fern", "struct.assembly.lupin"], outcrop: ["outcrop_moss"], seam: "seam_blue" },
  ice: { s: "_ice", cave: "cave_ice", crop: "fibre", tree: [wild("spires")], bush: [wild("drift")], outcrop: ["spires"], seam: "seam_blue" },
  sea: { s: "", cave: "cave_moss", crop: "fibre", tree: ["struct.compact.grove_low", "struct.compact.sapling"], bush: ["struct.compact.heath", "struct.compact.shrubs"], outcrop: ["outcrop"], seam: "seam_blue" },
};
const HERD = { gold: ["alpaking", "bunny"], red: ["dino", "alpaking"], wet: ["frog", "alpaking"], fly: ["pigeon"], small: ["armabee"] };
/** Half sizes of what has no solids over the ground but wants room all the same. */
const SOFT = { crop_sail: [4.5, 3.1], crop_fibre: [4.5, 3.1], garden: [2.5, 2], reeds: [2.4, 1.2], shrubs: [2.6, 2.6], heath: [1.8, 1.8], shrub: [0.9, 0.9], fern: [0.8, 0.8], lupin: [0.9, 0.9], brush: [0.8, 0.8], tree: [1.2, 1.2], sapling: [0.9, 0.9], maple: [2, 2], fir_a: [2, 2], fir_b: [1.6, 1.6], fir_c: [1.2, 1.2], grove_low: [4, 3], grove: [4.5, 3.5], mast: [2, 2], drift: [4, 2.5], campfire: [2.4, 2.4] };
const FLOOR = ["paving", "paving_small", "yard", "yardhalf", "path", "pier", "rigdeck"];
const short = (id) => id.split(".").at(-1);
/** Long ones that show it when they do not. */
const HARD = /belt|flags|log_hollow|walker|wing|tail|crawler|lander|hold|container|freight|truck|trailer|fueltank|solar$|bones|mast|gabion/;
/** Large pieces that must stand level. */
const LEVEL = /cottage|bunkhouse|bakehouse|cabin|shed|barn|solarroof|tunnel|cave|drift_mine|bunker|dugout|hangar|glass|headframe|winch|orebin|quonset|radome|icelab|home|watchtower|header|dryer|battery|stilthouse|awning|glasshouse|scanner|pump$/;

export class Place extends Town {
  /** g: its record in the dump. way: which way the plan's y runs, in degrees; flip: x to the left. */
  constructor(g, { f, land, flip = 1, seed = "", face } = {}) {
    super(g.id, KIT[f].name, { r: 60, floor: FLOOR });
    Object.assign(this, { at0: g, f, kit3: KIT[f], land: LAND[land], landName: land, flip, rng: stream(g.id + seed), miss: [], soft: [], pads: [], cutsAt: [], guards: 0, stops: [] });
    const own = g.Lines.filter((l) => l.ID === g.id);
    for (const l of g.Lines) this.lines.push({ width: l.Width + (l.ID === g.id ? 0 : 1.5), points: l.Points, main: l.Kind !== "path" && l.Kind !== "trail", own: l.ID === g.id });
    // it comes in from where the way is 25 m out, or from the nearest road
    let from = null;
    if (own.length) { const a = along(own.at(-1).Points, 1).filter((q) => Math.hypot(q[0], q[1]) > 22); from = a.at(-1) ?? own.at(-1).Points[0]; } else {
      let best = 1e9;
      for (const l of g.Lines) for (const q of along(l.Points, 1)) { const d = Math.hypot(q[0], q[1]); if (d < best) [best, from] = [d, q]; }
    }
    this.own = own.length > 0;
    this.th = face ?? (from ? Math.atan2(-from[0], -from[1]) / RAD : this.rng() * 360);
    // one that lies on its road moves beside it, to the side it is on
    this.o = [0, 0];
    let best = 1e9, road = null;
    for (const l of g.Lines) if (l.ID !== g.id && l.Kind !== "path" && l.Kind !== "spur") for (const q of along(l.Points, 1)) { const d = Math.hypot(q[0], q[1]) - l.Width / 2; if (d < best) [best, road] = [d, { q, l }]; }
    if (best < 15 && face === undefined) {
      const { q, l } = road, d = Math.hypot(q[0], q[1]);
      this.th = d > 1.5 ? Math.atan2(-q[0], -q[1]) / RAD : q[3] + (this.rng() < 0.5 ? 90 : -90);
      const k = 15 + l.Width / 2 - d;
      this.o = turn(this.th, 0, k);
      const pts = [[0, -14, q[2]], [0, -6, q[2] / 2], [0, 1, 0]].map(([x, y, h]) => [...this.w(x, y), h]);
      this.road(5, pts, 0); this.lines.at(-1).main = true;
      this.beside = true;
    }
  }
  get F() { return this.kit3; }
  /** East and north of a spot in the plan, and the compass of a direction in it (0 ahead, 90 to the right). */
  w(x, y) { const [e, n] = turn(this.th, x * this.flip, y); return [e + this.o[0], n + this.o[1]]; }
  yaw(a) { return this.th + a * this.flip; }

  yard(x, y, w, d, h = 0, a = 0) {
    [w, d] = [w, d].map((v) => v + (Math.min(w, d) > 26 ? 5 : Math.min(w, d) > 10 ? 2.5 : 0));
    const [e, n] = this.w(x, y), l = { east: r2(e), north: r2(n), width: r2(w), depth: r2(d), height: r2(h), yaw: r2((((this.yaw(a)) % 360) + 360) % 360) };
    // a yard with its corners off: three boxes over each other
    const c = Math.min(w, d) > 26 ? Math.min(9, Math.min(w, d) / 5) : 0;
    if (c) for (const [u, v] of [[0, 2 * c], [0.8 * c, 0.8 * c], [2 * c, 0]]) this.level.push({ ...l, width: r2(w - u), depth: r2(d - v) }); else this.level.push(l);
    return l;
  }
  lane(width, pts, main = false) {
    const p = this.road(width, pts.map(([x, y, h]) => { const [e, n] = this.w(x, y); return [e, n, h ?? this.height(e, n)]; }), 2);
    this.lines.at(-1).main = main;
    return p;
  }
  /** Water: a pool with an uneven edge, rx and ry its half sizes. */
  pool(x, y, rx, ry, { level = -0.7, deep = 1.5, dry = false } = {}) {
    const k = 14, a0 = this.rng() * 6, polygon = [];
    for (let i = 0; i < k; i++) { const a = Math.PI * 2 * i / k, q = 1 + 0.13 * Math.sin(3 * a + a0) + 0.07 * Math.sin(5 * a + 2 * a0); polygon.push(this.w(x + rx * q * Math.sin(a), y + ry * q * Math.cos(a)).map(r2)); }
    this.cut.push({ polygon, depth: r2(level - deep), ...(dry ? {} : { water: level }) });
    this.cutsAt.push({ polygon, bed: level - deep, water: dry ? -99 : level });
    return { x, y, rx, ry };
  }
  /** The ground as the generator will make it, nearly. */
  land0(e, n) {
    let h = this.at0.h(e, n), sum = 0, all = 0;
    const bed = (x, level, slope) => { const k = 1 / (x + 0.05) ** 3; sum += k * Math.max(level - slope * x, Math.min(level + slope * x, h)); all += k; };
    for (const l of this.level) { const [s, c] = (l.sc ??= [Math.sin(l.yaw * RAD), Math.cos(l.yaw * RAD)]), a = e - l.east, b = n - l.north, u = Math.max(0, Math.abs(a * c - b * s) - l.width / 2), v = Math.max(0, Math.abs(a * s + b * c) - l.depth / 2); if (u < 40 && v < 40) bed(Math.sqrt(u * u + v * v), l.height, 0.65); }
    for (const l of this.lines) for (const q of (l.legs ??= legs(l))) {
      if (e < q[0] || e > q[1] || n < q[2] || n > q[3]) continue;
      const dx = e - q[4], dz = n - q[5], t = Math.max(0, Math.min(1, (dx * q[7] + dz * q[8]) / q[10])), u = dx - q[7] * t, v = dz - q[8] * t;
      bed(Math.max(0, Math.sqrt(u * u + v * v) - l.width / 2 - 0.6), q[6] + q[9] * t, 0.6);
    }
    if (all) { const was = h; h = sum / all; if (was < h - 1 && Math.hypot(this.at0.h(e + 2, n) - this.at0.h(e - 2, n), this.at0.h(e, n + 2) - this.at0.h(e, n - 2)) > 3.2) h = was; }     // nobody fills a gorge
    for (const c of this.cutsAt) { const x = edge(c.polygon, e, n); if (x < 25) h = Math.min(h, c.bed + 2.5 * Math.max(0, x)); }
    return h;
  }
  height(e, n) { let h = null; for (const l of this.level) if (on(l, e, n)) h = l.height; return h ?? this.land0(e, n); }
  /** Is there water, or the bank of it, within r? */
  wetAt(e, n, r = 1) { return this.cutsAt.some((c) => c.water > -90 && edge(c.polygon, e, n) < r) || this.at0.w(e, n) > this.at0.h(e, n) - 0.3; }

  fitsAt(p, gap, road) {
    const id = short(p.id), soft = SOFT[id];
    const box = soft && { c: [p.east, p.height + 1, p.north], h: [soft[0], 1, soft[1]], ax: [turn(p.yaw, 1, 0), turn(p.yaw, 0, 1)].map(([a, b]) => [a, 0, b]).toSpliced(1, 0, [0, 1, 0]) };
    if (this.put.length >= LIMIT.put) return false;
    if (!this.fits(p, gap, road)) return false;
    if (soft) {
      for (const b of this.boxes()) if (Math.hypot(b.p.east - p.east, b.p.north - p.north) < 40 && !this.isFloor(b.p) && b.s.some((t) => t.c[1] + t.h[1] > p.height + 0.3 && meet(box, t, 0.2))) return false;
      for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1], [0, 0]]) { const [e, n] = turn(p.yaw, a * soft[0], b * soft[1]); if (this.toRoad(p.east + e, p.north + n) < Math.min(road, 0.4)) return false; for (const k of this.keep) if (inside(k, p.east + e, p.north + n)) return false; }
    }
    const solid = this.solids(p);
    for (const s of this.soft) if (solid.some((t) => t.c[1] + t.h[1] > p.height + 0.3 && meet(s, t, 0.1)) || (box && meet(s, box, -0.2))) return false;
    // nothing stands before its own doors
    for (const [name, a, b0, b1] of [["door", 0.8, 0.4, 2.6], ["bay", 2.8, 0.4, 12]]) for (const d of this.points(p, name)) {
      const [e, n] = turn(d.yaw, 0, (b0 + b1) / 2), room = { c: [d.east + e, p.height + 1.2, d.north + n], h: [a, 0.8, (b1 - b0) / 2], ax: [turn(d.yaw, 1, 0), turn(d.yaw, 0, 1)].map(([u, v]) => [u, 0, v]).toSpliced(1, 0, [0, 1, 0]) };
      for (const b of this.boxes()) if (Math.hypot(b.p.east - p.east, b.p.north - p.north) < 40 && b.s.some((t) => meet(room, t))) return false;
      if (this.soft.some((t) => meet(room, t, -0.2))) return false;
    }
    // level enough under it
    const set = LEVEL.test(id), slack = set ? 0.28 : HARD.test(id) ? 0.45 : soft ? 0.9 : 0.6;
    let lo = 1e9, hi = -1e9;
    for (const s of [...solid, ...(box ? [box] : [])]) if (s.c[1] - s.h[1] < p.height + 0.8) for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1], [0, 0]]) { const e = s.c[0] + s.ax[0][0] * s.h[0] * a + s.ax[2][0] * s.h[2] * b, n = s.c[2] + s.ax[0][2] * s.h[0] * a + s.ax[2][2] * s.h[2] * b, h = this.height(e, n); lo = Math.min(lo, h); hi = Math.max(hi, h); if (id !== "reeds" && id !== "pier" && this.wetAt(e, n, 2)) return false; if (set && !this.level.some((l) => on(l, e, n, 1))) return false; if (set && this.cutsAt.some((c) => { const x = edge(c.polygon, e, n); return x > -0.5 && x < 2.2; })) return false; }
    return lo > p.height - slack && hi < p.height + slack;
  }
  /** Puts a piece at x, y looking along a, or as near as it fits within slip metres. */
  at(id, x, y, a = 0, { slip = 1.6, gap = 0.5, road = 0.7, must = true, turnBy = 0 } = {}) {
    const full = id.startsWith("struct.") ? id : wild(id);
    for (let r = 0; r <= slip; r += 0.8) for (let k = 0; k < (r ? 8 : 1); k++) {
      const [e, n] = this.w(x + r * Math.sin(k * 0.785), y + r * Math.cos(k * 0.785));
      const p = { id: full, east: r2(e), north: r2(n), yaw: r2((((this.yaw(a) + this.rng.in(-turnBy, turnBy)) % 360) + 360) % 360), height: 0 };
      p.height = this.height(p.east, p.north);
      if (this.fitsAt(p, gap, road)) return this.lay(p);
    }
    if (must) this.miss.push(short(full));
    return null;
  }
  lay(p) {
    const boxes = this.boxes();
    this.put.push(p);
    boxes.push({ p, s: this.solids(p) });
    const s = SOFT[short(p.id)];
    if (s) this.soft.push({ c: [p.east, p.height + 1, p.north], h: [s[0], 1, s[1]], ax: [turn(p.yaw, 1, 0), turn(p.yaw, 0, 1)].map(([a, b]) => [a, 0, b]).toSpliced(1, 0, [0, 1, 0]) });
    for (const d of this.points(p, "door")) this.keep.push({ door: 1, e: d.east, n: d.north, yaw: d.yaw, a: 0.9, b0: 0.6, b1: 3 });
    for (const d of this.points(p, "bay")) this.keep.push({ door: 1, e: d.east, n: d.north, yaw: d.yaw, a: 2.8, b0: 0, b1: 15 });
    return p;
  }
  /** Beside a piece: lx, ly and la in the piece's own frame. */
  by(q, id, lx, ly, la = 0, o = {}) {
    if (!q) return null;
    const [e, n] = turn(q.yaw, lx, ly), [x, y] = turn(-this.th, q.east + e - this.o[0], q.north + n - this.o[1]);
    return this.at(id, x * this.flip, y, (q.yaw + la - this.th) * this.flip, { must: false, slip: 1.6, ...o });
  }
  /** A few of these, wherever they fit between r0 and r1 from x, y. */
  some(ids, count, x, y, r0, r1, o = {}) {
    let done = 0;
    for (let i = 0; i < count * 14 && done < count; i++) { const a = this.rng() * 6.283, r = this.rng.in(r0, r1); if (this.at(this.rng.of([ids].flat()), x + r * Math.sin(a), y + r * Math.cos(a), this.rng() * 360, { slip: 0, must: false, gap: 0.8, road: 1.2, ...o })) done++; }
    return done;
  }
  /** Pieces side by side along a line, their fronts to its left; gaps: which are left out. */
  row(id, x0, y0, x1, y1, len, { skip = [], a = 0, ...o } = {}) {
    const d = Math.hypot(x1 - x0, y1 - y0), k = Math.max(1, Math.round(d / len)), dir = Math.atan2(x1 - x0, y1 - y0) / RAD;
    for (let i = 0; i < k; i++) if (!skip.includes(i)) { const t = (i + 0.5) / k; this.at(id, x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, dir - 90 + a, { must: false, slip: 0, gap: -0.05, ...o }); }
  }
  tree(x, y, o = {}) { return this.at(this.rng.of(this.land.tree), x, y, this.rng() * 360, { must: false, slip: 2.4, ...o }); }
  rocks() { return `stones${this.land.s}`; }

  // ---- people

  /** The paths one can walk: after the last piece. */
  walks(ground) {
    if (!ground) { const f = (this.flat ??= new Map()); ground = (e, n) => { const k = e * 1000 + n; let v = f.get(k); if (v === undefined) f.set(k, (v = this.land0(e, n))); return v; }; }
    const m = this.map(ground), { n } = this, tight = (this.tight = new Uint8Array(n * n));
    for (let j = 2; j < n - 2; j++) for (let i = 2; i < n - 2; i++) { const c = j * n + i; for (const d of [0, 1, -1, n, -n]) if (m.no[c + d] === 1) tight[c] = 1; }
    for (let c = 0; c < n * n; c++) { const e = -60 + ((c % n) + 0.5) / 2, z = -60 + (Math.floor(c / n) + 0.5) / 2; if (this.at0.w(e, z) > m.g[c] + 0.2 || (this.cutsAt.length && this.cutsAt.some((k) => k.water > m.g[c] + 0.15 && edge(k.polygon, e, z) < 0.5))) tight[c] = 1; }
    const [e0, n0] = this.o;
    let start = m.at(e0, n0);
    if (tight[start]) for (let r = 1; r < 14 && tight[start]; r++) for (const [a, b] of [[r, 0], [-r, 0], [0, r], [0, -r]]) if (!tight[m.at(e0 + a / 2, n0 + b / 2)]) start = m.at(e0 + a / 2, n0 + b / 2);
    const seen = (this.seen = new Uint8Array(n * n)), q = [start];
    seen[start] = 1;
    while (q.length) { const c = q.pop(); for (const d of [c - 1, c + 1, c - n, c + n]) if (d >= 0 && d < n * n && !seen[d] && !tight[d] && Math.abs(m.g[d] - m.g[c]) < 0.35) { seen[d] = 1; q.push(d); } }
    return m;
  }
  /** Where somebody stands who works at this piece: [east, north, what they look at]. */
  stand(p) {
    const ok = (e, n) => { const c = this.m.at(e, n); return c >= 0 && this.seen[c] && !this.stops.some((s) => Math.hypot(s[0] - e, s[1] - n) < 1.1); };
    for (const w of this.points(p, "work")) if (w.height - p.height < 0.2 && ok(w.east, w.north)) { const [a, b] = turn(w.yaw, 0, 1.2); return this.took([w.east, w.north, [w.east + a, w.north + b]]); }
    const s = this.solids(p), soft = SOFT[short(p.id)];
    let r = soft ? Math.max(...soft) : 0;
    for (const t of s) for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) r = Math.max(r, Math.hypot(t.c[0] + t.ax[0][0] * t.h[0] * a + t.ax[2][0] * t.h[2] * b - p.east, t.c[2] + t.ax[0][2] * t.h[0] * a + t.ax[2][2] * t.h[2] * b - p.north));
    for (let q = Math.min(1, r); q < r + 2; q += 0.4) for (const a of [0, 45, -45, 90, -90, 135, -135, 180]) { const [e, n] = turn(p.yaw + a, 0, q); if (ok(p.east + e, p.north + n)) return this.took([p.east + e, p.north + n, [p.east, p.north]]); }
    return null;
  }
  took(s) { this.stops.push(s); return s; }
  /** The way on foot from a to b as corners, or null. */
  path(a, b) {
    const { n } = this, from = this.m.at(a[0], a[1]), to = this.m.at(b[0], b[1]);
    if (this.clear([a[0], a[1]], [b[0], b[1]]) && this.dryLine(a, b)) return [];
    const back = new Int32Array(n * n).fill(-1), q = [from];
    back[from] = from;
    for (let i = 0; i < q.length && back[to] < 0; i++) { const c = q[i]; for (const d of [c - 1, c + 1, c - n, c + n]) if (back[d] < 0 && (this.seen[d] || d === to) && Math.abs(this.m.g[d] - this.m.g[c]) < 0.35) { back[d] = c; q.push(d); } }
    if (back[to] < 0) return null;
    const cells = [];
    for (let c = to; c !== from; c = back[c]) cells.push(c);
    const spot = (c) => [-60 + ((c % n) + 0.5) / 2, -60 + (Math.floor(c / n) + 0.5) / 2], way = [...cells.reverse().slice(0, -1).map(spot), [b[0], b[1]]], res = [];
    let at = [a[0], a[1]];
    for (let i = 0; i < way.length;) { let k = way.length - 1; while (k > i && !(this.clear(at, way[k]) && this.dryLine(at, way[k]))) k--; at = way[k]; if (k < way.length - 1) res.push(at); i = k + 1; }
    return res;
  }
  dryLine(a, b) { return along([[a[0], a[1]], [b[0], b[1]]], 0.5).every(([e, n]) => { const c = this.m.at(e, n); return c >= 0 && (this.seen[c] || !this.tight[c]); }); }
  /** Somebody who goes from stop to stop; acts: what they do there. */
  walker(def, stops, acts) {
    const at = stops.filter(Boolean).filter((s) => this.seen[this.m.at(s[0], s[1])] || !this.tight[this.m.at(s[0], s[1])]);
    if (this.people.length >= LIMIT.people || at.length === 0) return null;
    const p = { def, east: r2(at[0][0]), north: r2(at[0][1]), yaw: 0 };
    p.yaw = Math.round(((Math.atan2(at[0][2][0] - at[0][0], at[0][2][1] - at[0][1]) / RAD) + 360) % 360);
    if (at.length > 1) {
      const route = [], jobs = [];
      // The first stop is where they stand to begin with: its work is done at the end of the round.
      for (let i = 1; i <= at.length; i++) {
        const a = at[i - 1], b = at[i % at.length], via = this.path(a, b);
        if (!via) return null;
        route.push(...via.map((v) => v.map(r2)), [r2(b[0]), r2(b[1])]);
        jobs.push({ stop: route.length - 1, action: acts[i % at.length % acts.length], face: b[2].map(r2) });
      }
      if (route.length > 14) return null;
      Object.assign(p, { route, jobs });
    }
    this.people.push(p);
    return p;
  }
  /** One who stands: on a piece's post, or at x, y in the plan. */
  guard(def, p, name = "post", yaw) {
    if (this.people.length >= LIMIT.people || !p) return null;
    if (Array.isArray(p)) { const [e, n] = this.w(p[0], p[1]), c = this.m.at(e, n); if (this.m.no[c] || this.tight[c] || !this.seen[c] || this.toRoad(e, n) < 0.6) return null; this.took([e, n, [0, 0]]); return this.people.push({ def, east: r2(e), north: r2(n), yaw: Math.round((((this.yaw(p[2] ?? 180)) % 360) + 360) % 360) }); }
    const w = this.points(p, name)[0];
    if (!w) return null;
    const up = w.height - p.height;
    return this.people.push({ def, east: r2(w.east), north: r2(w.north), ...(up > 0.15 ? { height: r2(this.height(p.east, p.north) + up) } : {}), yaw: Math.round((((yaw ?? w.yaw) % 360) + 360) % 360) });
  }
  /** People for a list of [def, what they go to, what they do there], until there are `want` of them. */
  crew(list, want) {
    for (const [def, at, acts] of list) {
      if (this.people.length >= want) break;
      const used = new Set(), stops = [], doing = [];
      at.forEach((name, i) => { const q = this.all(name).filter((x) => !used.has(x)); if (!q.length || stops.length > 3) return; const x = this.rng.of(q), s = this.stand(x); if (s) { used.add(x); stops.push(s); doing.push(acts[i % acts.length]); } });
      if (stops.length > 1 && !this.walker(def, stops, doing)) for (let k = 0; k + 1 < stops.length; k++) if (this.walker(def, [stops[k], stops[k + 1]], [doing[k], doing[k + 1]])) break;
      if (stops.length === 1) this.walker(def, stops, doing);
    }
  }
  /** Animals that go about, each around one of the spots in this.herd. */
  graze() {
    if (!this.herd) return;
    const kinds = HERD[this.fly ? "fly" : this.small ? "small" : this.landName], def = `npc.herd.${this.rng.of(kinds)}`;
    for (const [x, y] of this.herd) {
      const spots = [];
      for (let i = 0; i < 30 && spots.length < 3; i++) { const [e, n] = this.w(x + this.rng.in(-9, 9), y + this.rng.in(-8, 6)), c = this.m.at(e, n); if (c >= 0 && this.seen[c] && Math.hypot(e, n) > 17 && spots.every((s) => Math.hypot(s[0] - e, s[1] - n) > 4)) spots.push([e, n, [e + this.rng.in(-3, 3), n + 2]]); }
      this.walker(def, spots, ["watch"]);
    }
  }
  /** A piece that stands where no ground is: h metres over the middle of the place. */
  over(id, x, y, a, h) { const [e, n] = this.w(x, y); return this.lay({ id: wild(id), east: r2(e), north: r2(n), yaw: r2(((this.yaw(a) % 360) + 360) % 360), height: h, fix: h }); }
  /** Something to dig or salvage: free ground around it, near x, y. */
  node(def, x, y, grade, r1 = 26) {
    for (let r = 0; r < r1; r += 1.2) for (let k = 0; k < 8; k++) {
      const [e, n] = this.w(x + r * Math.sin(k * 0.785 + r), y + r * Math.cos(k * 0.785 + r)), c = this.m.at(e, n);
      if (c < 0 || !this.seen[c] || this.toRoad(e, n) < 2.5 || this.wetAt(e, n, 2) || this.nodes.some((q) => Math.hypot(q.east - e, q.north - n) < 6)) continue;
      let ok = true;
      for (let a = -4; a <= 4 && ok; a++) for (let b = -4; b <= 4; b++) if (this.m.no[this.m.at(e + a / 2, n + b / 2)]) { ok = false; break; }
      if (!ok || this.keep.some((q) => inside(q, e, n)) || this.stops.some((s) => Math.hypot(s[0] - e, s[1] - n) < 2) || this.soft.some((s) => Math.hypot(s.c[0] - e, s.c[2] - n) < 2 + Math.max(s.h[0], s.h[2]))) continue;
      return this.nodes.push({ def, east: r2(e), north: r2(n), grade });
    }
    return null;
  }
  /** From now on nothing is put where they walk. */
  keepWalks() { for (const p of this.people) if (p.route) this.lines.push({ width: 1, points: [[p.east, p.north], ...p.route, [p.east, p.north]].map((q) => [q[0], q[1], 0]), legs: [] }); }
  all(name) { const re = new RegExp(`^(${name})(_[a-z]+)?$`); return this.put.filter((p) => re.test(short(p.id))); }

  /** Is that on a road of the map, or its shoulder? */
  onMain(e, n) { return this.at0.Lines.some((l) => l.ID !== this.id && l.Kind !== "path" && l.Kind !== "spur" && (l.near ??= legs(l)).some((q) => { const dx = e - q[4], dz = n - q[5], t = Math.max(0, Math.min(1, (dx * q[7] + dz * q[8]) / q[10])); return Math.hypot(dx - q[7] * t, dz - q[8] * t) < l.Width / 2 + 3.5; })); }
  /** What a place costs in earth, and what did not fit. */
  cost() {
    let earth = 0;
    for (const l of this.level) for (let a = -0.45; a < 0.5; a += 0.15) for (let b = -0.45; b < 0.5; b += 0.15) { const [e, n] = turn(l.yaw, a * l.width, b * l.depth); earth += (Math.abs(this.at0.h(l.east + e, l.north + n) - l.height) + (this.onMain(l.east + e, l.north + n) ? 8 : 0)) * l.width * l.depth / 49; }
    return earth / 400 + this.miss.length * 3;
  }
  /** Where the ground is bare: around what is lived and worked in, where people go, where the animals go. */
  trod() {
    const res = [], cap = (v) => v.map(r2);
    for (const p of this.put) {
      if (!LEVEL.test(short(p.id)) || /bunker|dugout|cave|glass/.test(p.id)) continue;
      let [x0, x1, z0, z1] = [9, -9, 9, -9];
      for (const s of piece(p.id).solids) if (s.center[1] - s.half[1] < 1) { const e = [0, 2].map((k) => s.ax.reduce((t, a, q) => t + Math.abs(a[k]) * s.half[q], 0)); x0 = Math.min(x0, s.center[0] - e[0]); x1 = Math.max(x1, s.center[0] + e[0]); z0 = Math.min(z0, s.center[2] - e[1]); z1 = Math.max(z1, s.center[2] + e[1]); }
      const w = Math.min(x1 - x0, z1 - z0), l = Math.max(x1 - x0, z1 - z0) - w, cx = (x0 + x1) / 2, cz = (z0 + z1) / 2, d = x1 - x0 > z1 - z0 ? [l / 2, 0] : [0, l / 2];
      const at = (a, b) => { const [e, n] = turn(p.yaw, a, b); return cap([p.east + e, p.north + n]); };
      res.push({ width: r2(w + 4.5), points: [at(cx - d[0], cz - d[1] + 1), at(cx + d[0], cz + d[1] + 1)] });
    }
    const hub = this.at0.access === "path" ? 7 : 15, a = this.w(0, 2), b = this.w(0, 9);
    res.push({ width: hub, points: [cap(a), cap(b)] });
    for (const p of this.people) if (p.route) res.push({ width: /herd/.test(p.def) ? 0.8 : 1.5, points: [[p.east, p.north], ...p.route.map((q) => [q[0], q[1]]), [p.east, p.north]].map(cap) });
    for (const p of this.people) if (!p.route && p.height === undefined) res.push({ width: 2.2, points: [[p.east, p.north], [p.east, p.north]] });
    return res;
  }
  /** The file: what stands on the ground is written without a height. */
  file(note) {
    free(this.people, this.boxes(), (e, n) => this.height(e, n));
    const line = (v) => " " + JSON.stringify(v), list = (k, v) => `"${k}": [${v.length ? "\n" + v.map(line).join(",\n") + "\n" : ""}]`;
    const put = this.put.map(({ id, east, north, yaw, fix }) => ({ id, east, north, yaw, ...(fix === undefined ? {} : { height: fix }) }));
    return `{\n"id": "${this.id}",\n"made_by": "${note}",\n${list("level", this.level.map(({ sc: _, ...l }) => l))},\n${list("cut", this.cut)},\n${list("roads", this.roads.map(({ width, points }) => ({ width, points })))},\n${list("trod", this.trod())},\n${list("put", put)},\n${list("people", this.people)},\n${list("nodes", this.nodes)}\n}\n`;
  }
}

/**
 * Nobody stands in what they work at: a stop nearer than half of `air` to a solid over the knees goes to the nearest spot that is
 * free, if one can still walk there from the stop before and on to the next as well as one could. With people and
 * boxes over the same heights; gives back how many spots moved.
 */
export function free(people, boxes, ground, air = 0.3) {
  const over = boxes.flatMap(({ s }) => s), far = (e, n, h) => {
    let least = 9;
    for (const s of over) {
      const d = [e - s.c[0], 0, n - s.c[2]];
      if (Math.abs(d[0]) > 14 + s.h[0] + s.h[2] || Math.abs(d[2]) > 14 + s.h[0] + s.h[2]) continue;
      for (const up of [0.65, 0.9, 1.15, 1.4, 1.65]) { d[1] = h + up - s.c[1]; least = Math.min(least, Math.hypot(...[0, 1, 2].map((k) => Math.max(0, Math.abs(d[0] * s.ax[k][0] + d[1] * s.ax[k][1] + d[2] * s.ax[k][2]) - s.h[k])))); }
    }
    return least;
  };
  let moved = 0;
  for (const p of people) {
    const stops = [[p.east, p.north, p.height], ...(p.route ?? []).map((q) => [q[0], q[1], q[2]])], up = (q) => q[2] ?? ground(q[0], q[1]);
    const leg = (a, b) => Math.min(...along([[a[0], a[1]], [b[0], b[1]]], 0.25).map(([e, n]) => { const t = Math.hypot(e - a[0], n - a[1]) / (Math.hypot(b[0] - a[0], b[1] - a[1]) || 1); return far(e, n, up(a) * (1 - t) + up(b) * t); }), air);
    const from = stops.map((q) => [...q]);
    from.forEach((q, i) => {
      if (far(q[0], q[1], up(q)) >= air / 2) return;
      const same = from.flatMap((o, k) => (o[0] === q[0] && o[1] === q[1] ? [k] : [])), next = same.flatMap((k) => (stops.length > 1 ? [stops[(k + 1) % stops.length], stops[(k + stops.length - 1) % stops.length]] : [])).filter((o) => o[0] !== q[0] || o[1] !== q[1]);
      if (same[0] !== i) return;
      let best = null;
      for (let r = 0.05; r < 2.2 && !best; r += 0.05) for (let a = 0; a < 360; a += 15) {
        const [x, z] = turn(a, 0, r), at = [r2(q[0] + x), r2(q[1] + z), q[2]];
        if (far(at[0], at[1], up(at)) < air || (q[2] === undefined && Math.abs(ground(at[0], at[1]) - ground(q[0], q[1])) > 0.3 + r)) continue;
        if (r < 1.2 && next.some((o) => leg(at, o) < Math.min(leg(q, o), 0.2) - 0.02)) continue;
        best = at; break;
      }
      if (!best) return;
      moved++;
      for (const k of same) { stops[k] = best; if (k) [p.route[k - 1][0], p.route[k - 1][1]] = best; else [p.east, p.north] = best; }
    });
  }
  return moved;
}

/** The legs of a line that can matter here: the box they reach over, where each begins, how it runs. */
function legs(l) {
  const res = [];
  l = { points: l.points ?? l.Points };
  for (let i = 0; i + 1 < l.points.length; i++) {
    const [a, b] = [l.points[i], l.points[i + 1]], q = [Math.min(a[0], b[0]) - 30, Math.max(a[0], b[0]) + 30, Math.min(a[1], b[1]) - 30, Math.max(a[1], b[1]) + 30];
    if (q[0] < 62 && q[1] > -62 && q[2] < 62 && q[3] > -62) res.push([...q, a[0], a[1], a[2], b[0] - a[0], b[1] - a[1], b[2] - a[2], (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 || 1]);
  }
  return res;
}
const r2 = (v) => Math.round(v * 100) / 100 + 0;
function on(l, e, n, by = 0) { const s = Math.sin(l.yaw * RAD), c = Math.cos(l.yaw * RAD), a = e - l.east, b = n - l.north; return Math.abs(a * c - b * s) <= l.width / 2 - by && Math.abs(a * s + b * c) <= l.depth / 2 - by; }
function inside(k, e, n) { if (k.r) return Math.hypot(e - k.e, n - k.n) < k.r; const s = Math.sin(k.yaw * RAD), c = Math.cos(k.yaw * RAD), dx = e - k.e, dz = n - k.n, b = dx * s + dz * c, a = dx * c - dz * s; return Math.abs(a) < k.a && b > k.b0 && b < k.b1; }
/** How far outside a polygon, negative inside. */
function edge(poly, e, n) {
  let inn = false, best = 1e9;
  poly.forEach((a, i) => { const b = poly[(i + 1) % poly.length]; if ((a[1] > n) !== (b[1] > n) && e < (b[0] - a[0]) * (n - a[1]) / (b[1] - a[1]) + a[0]) inn = !inn; const dx = b[0] - a[0], dz = b[1] - a[1], t = Math.max(0, Math.min(1, ((e - a[0]) * dx + (n - a[1]) * dz) / (dx * dx + dz * dz || 1))); best = Math.min(best, Math.hypot(e - a[0] - dx * t, n - a[1] - dz * t)); });
  return inn ? -best : best;
}
