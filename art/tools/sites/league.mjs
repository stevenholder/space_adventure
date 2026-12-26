/**
 * The Kiln League's ten places outside Red Trestle (docs/FRONTIER.md "What a place may cost"): lays one
 * out, checks it, writes server/data/frontier/sites/<ID>.json. What stands where comes from the plans in
 * docs/visual/frontier; the roads of the network come in where layouts.json says.
 *
 * node art/tools/sites/league.mjs L9 [--ground=<out of heights.mjs>.h] [--force]
 */
import fs from "node:fs";
import path from "node:path";
import { Town, along, out, turn } from "./town.mjs";

const FLOOR = { yardbig: 12, yard: 6, yardhalf: 3, yardlong: 6, yardstrip: 12, yardwide: 12, shoulderlong: 12, shoulder: 6, shoulderhalf: 3, shoulderslim: 3, lanelong: 12, lane: 6, lanehalf: 3, rimlong: 12, rim: 6, rimhalf: 3, patch: 2, patchsmall: 1, paving: 6, path: 2, pad: 13, ruts: 6, flintfloor: 6, terracecut: 6, terracenose: 6, terracesteps: 3 };
const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}`))?.split("=")[1] ?? (process.argv.includes(`--${k}`) ? "yes" : null);
const H = "npc.haven.";

class Place extends Town {
  constructor(id, seed) {
    super(id, "league", { r: 200, floor: Object.keys(FLOOR), seed });
    this.gates_ = this.network();
    this.read(arg("ground"));
    // The generator rounds the network's roads, by up to eight metres at a bend: what stands here stands by them as they run.
    for (const l of this.lines) { const w = l.to && (this.ways ?? []).find((w) => w.id === `${id}-${l.to}` || w.id === `${l.to}-${id}`); if (w) { this.ways.push({ width: l.width, points: l.points }); l.points = w.points.filter(([e, n]) => Math.hypot(e, n) < 215); } }     // and off the plan's line, by which layout.py drives
  }
  /** town.mjs tries the room for a plant with the Compact's planter. */
  full(id) { return super.full(id === "planter_tree" ? "tree" : id); }
  /** The ground of a yard, in slabs as large as fit, off the roads. */
  floors(...rects) {
    // Behind the kerb of a road; a little way onto a footway, whose lane covers the seam.
    const near = (l, e, n) => Math.min(...l.points.slice(1).map((b, i) => seg(e, n, l.points[i], b))), T = [-1, -0.5, 0, 0.5, 1];
    const free = (e, n, k) => T.every((a) => T.every((b) => this.lines.every((l) => near(l, e + a * k, n + b * k) > l.width / 2 + (l.width > 5 ? 0.35 : k < 4 ? -1 : 0.1))));
    const done = new Set();
    for (const [e0, n0, e1, n1, h = 0] of rects) for (const [id, s] of [["yardbig", 24], ["yard", 12], ["yardhalf", 6]]) for (let e = e0; e + s <= e1 + 0.01; e += s === 24 ? 6 : 6) for (let n = n0; n + s <= n1 + 0.01; n += 6) {
      const cells = [];
      for (let a = 0; a < s; a += 6) for (let b = 0; b < s; b += 6) cells.push(`${e + a},${n + b}`);
      if (cells.some((c) => done.has(c)) || !free(e + s / 2, n + s / 2, s / 2)) continue;
      cells.forEach((c) => done.add(c));
      this.add(id, e + s / 2, n + s / 2, s === 12 ? 90 * Math.floor(this.rnd() * 2) : 0, h);
    }
  }
  /** How far a point is from the edge of the nearest road a truck uses. */
  toBig(e, n) { return Math.min(...this.lines.filter((l) => l.width > 5).flatMap((l) => l.points.slice(1).map((b, i) => seg(e, n, l.points[i], b) - l.width / 2))); }
  /** Long pieces end to end from a to b, their fronts to `yaw`. ids go round. */
  line(ids, a, b, yaw, step = 8, h = 0) {
    const d = Math.hypot(b[0] - a[0], b[1] - a[1]), k = Math.round(d / step), l = [].concat(ids);
    for (let i = 0; i < k; i++) this.add(l[i % l.length], a[0] + (b[0] - a[0]) * (i + 0.5) / k, a[1] + (b[1] - a[1]) * (i + 0.5) / k, yaw, h);
  }
  /** Lamps along the ways, by turns on both sides. */
  lamps(every = 26, off = 1.5) {
    for (const l of this.lines.filter((l) => l.width > 5)) {
      let side = 1, run = every / 2;
      for (const [e, n, h, yaw] of along(l.points, 1)) {
        if (++run < every || !this.onAnyPad(e, n)) continue;
        const [x, z] = turn(yaw, side * (l.width / 2 + off), 0);
        if (this.tryAdd("yardlamp", e + x, n + z, Math.round(yaw / 15) * 15, h, 0.5, 0.4)) { run = 0; side = -side; }
      }
    }
  }
  /** Small slabs in a row are one long one. */
  pairs() {
    const gone = new Set(), key = (e, n, h) => `${e.toFixed(1)}|${n.toFixed(1)}|${h}`;
    for (const [from, id, step, k] of [["yard", "yardwide", 12, 2], ["yardhalf", "yardstrip", 6, 4], ["yardhalf", "yardlong", 6, 2]]) {
      const small = this.put.filter((p) => p.id === this.full(from)), by = new Map(small.map((p) => [key(p.east, p.north, p.height), p]));
      for (const p of small) for (const [e, n, yaw] of [[step, 0, 0], [0, step, 90]]) {
        const row = Array.from({ length: k }, (_, i) => by.get(key(p.east + e * i, p.north + n * i, p.height)));
        if (row.some((q) => !q || gone.has(q))) continue;
        row.forEach((q) => gone.add(q));
        this.add(id, p.east + e * (k - 1) / 2, p.north + n * (k - 1) / 2, yaw, p.height);
      }
    }
    this.put = this.put.filter((p) => !gone.has(p));
    this._boxes = null;
  }
  /**
   * Where a yard ends: gravel shoulders with a kerb between its slabs and the roads, lanes where a footway runs
   * through it, and a rim of kerb stones and spoil towards open ground. Last of all, so that nothing else moves.
   * most: pieces the place may have (docs/FRONTIER.md); the longest rims come first.
   */
  edges(most, { rims = true, deep = 9 } = {}) {
    this.pairs();
    const S = 0.5, R = this.r - 10, N = 2 * R / S, OPEN = 0, SLAB = 1, ROAD = 2, DONE = 3, g = new Uint8Array(N * N), lift = new Float32Array(N * N);
    const at = (e, n) => { const i = Math.floor((e + R) / S), j = Math.floor((n + R) / S); return i < 0 || j < 0 || i >= N || j >= N ? -1 : j * N + i; };
    const box = (e, n, yaw, x0, x1, z0, z1, f) => { for (let x = x0 + S / 4; x < x1; x += S / 2) for (let z = z0 + S / 4; z < z1; z += S / 2) { const [a, b] = turn(yaw, x, z), c = at(e + a, n + b); if (c >= 0) f(c); } };
    const HALF = { yardbig: [12, 12], yard: [6, 6], yardhalf: [3, 3], yardlong: [6, 3], yardstrip: [12, 3], yardwide: [12, 6], paving: [6, 6], flintfloor: [6, 6], path: [2, 2] };
    for (const l of this.lines) if (l.width > 5) for (let c = 0, j = 0; j < N; j++) for (let i = 0; i < N; i++, c++) if (!g[c] && l.points.slice(1).some((b, k) => seg(-R + (i + 0.5) * S, -R + (j + 0.5) * S, l.points[k], b) < l.width / 2)) g[c] = ROAD;
    const floors = [];
    for (const p of this.put) { const id = p.id.split(".").at(-1), h = HALF[id]; if (h) { floors.push([p, h]); box(p.east, p.north, p.yaw, -h[0], h[0], -h[1], h[1], (c) => { g[c] = SLAB; lift[c] = p.height; }); } else if (id === "pad") for (let a = -13; a < 13; a += S) for (let b = -13; b < 13; b += S) if (Math.hypot(a, b) < 12.6) { const c = at(p.east + a, p.north + b); if (c >= 0) g[c] = SLAB; } }
    for (const q of this.hold ?? []) box(q.east, q.north, 0, -3, 3, -3, 3, (c) => { if (g[c] === OPEN) g[c] = DONE; });
    const level = (e, n, yaw, x0, x1, z0, z1, h) => [[x0, z0], [x1, z0], [x0, z1], [x1, z1], [(x0 + x1) / 2, (z0 + z1) / 2]].every(([x, z]) => { const [a, b] = turn(yaw, x, z); return Math.abs(this.ground(e + a, n + b) - h) < 0.12; });
    let k = 0;
    const put = (id, e, n, yaw, h) => this.add(id, e, n, yaw, h + 0.004 * (k++ % 3));       // where two lie over each other they do not fight
    // along the roads
    for (const l of this.lines) {
      const way = along(l.points, 1).filter(([e, n]) => Math.max(Math.abs(e), Math.abs(n)) < R - 12);
      if (l.width <= 5) {
        const open = way.map(([e, n, , yaw]) => { let bare = 0, slab = [0, 0]; for (let x = -8; x <= 8; x += S) { const [a, b] = turn(yaw, x, 0), c = at(e + a, n + b); if (g[c] === OPEN && Math.abs(x) < 3.5) bare++; if (g[c] === SLAB) slab[+(x > 0)]++; } return bare >= 4 && slab[0] && slab[1]; });
        for (let i = 0; i < way.length; i++) if (open[i]) for (const [id, w] of [["lanelong", 24], ["lane", 12], ["lanehalf", 6]]) {
          const part = open.slice(i, i + w + 1), b = way[Math.min(way.length - 1, i + w)], a = way[i], d = Math.hypot(b[0] - a[0], b[1] - a[1]);
          if (part.filter(Boolean).length < w * 0.7 || d < w * 0.8) continue;
          const yaw = Math.atan2(b[0] - a[0], b[1] - a[1]) * 180 / Math.PI + 90, e = (a[0] + b[0]) / 2, n = (a[1] + b[1]) / 2, mid = way[Math.min(way.length - 1, i + w / 2)], h = this.top(e, n);
          if (Math.hypot(mid[0] - e, mid[1] - n) > 0.7 || !level(e, n, yaw, -w / 2, w / 2, -3, 3, h)) continue;
          let road = 0; box(e, n, yaw, -w / 2, w / 2, -3.2, 3.2, (c) => { if (g[c] === ROAD) road++; });
          if (road > w * 6.4 * 16 * 0.02) continue;
          put(id, e, n, yaw, h); box(e, n, yaw, -w / 2, w / 2, -3.5, 3.5, (c) => { if (g[c] === OPEN) g[c] = DONE; });
          i += w - 1; break;
        }
        continue;
      }
      for (const side of [1, -1]) {
        const edge = way.map(([e, n, , yaw]) => { const [a, b] = turn(yaw, side * l.width / 2, 0); return [e + a, n + b, yaw + side * 90]; });
        const need = edge.map(([e, n, yaw]) => { let bare = 0, slab = false; for (let z = 0.25; z < deep; z += S) { const [a, b] = turn(yaw, 0, z), c = at(e + a, n + b); if (c < 0 || g[c] === ROAD) break; if (g[c] === SLAB) { slab = true; break; } if (g[c] === OPEN) bare++; } return slab && bare > 0; });
        for (let i = 0; i < edge.length; i++) if (need[i]) {
          for (const [id, w, d] of [["shoulderlong", 24, 7.5], ["shoulder", 12, 7.5], ["shoulderhalf", 6, 7.5], ["shoulderslim", 6, 2.5]]) {
            const a = edge[i], j = edge.findIndex((q, m) => m > i && Math.hypot(q[0] - a[0], q[1] - a[1]) >= w - 0.5);
            if (j < 0) continue;
            const b = edge[j]; if (need.slice(i, j + 1).filter(Boolean).length < (j - i + 1) * (w > 12 ? 0.8 : 0.5)) continue;
            const L = Math.hypot(b[0] - a[0], b[1] - a[1]), u = [(b[0] - a[0]) / L, (b[1] - a[1]) / L], e = a[0] + u[0] * w / 2, n = a[1] + u[1] * w / 2, yaw = Math.atan2(u[0], u[1]) * 180 / Math.PI + side * 90;
            const bow = Math.max(...edge.slice(i, j + 1).map((q) => Math.abs((q[0] - a[0]) * u[1] - (q[1] - a[1]) * u[0]))), h = this.top(...[e, n].map((v, m) => v + turn(yaw, 0, 1.5)[m]));
            if (bow > 0.45 || !level(e, n, yaw, -w / 2, w / 2, 0.3, d - 0.4, h)) continue;
            let road = 0, bare = 0; box(e, n, yaw, -w / 2, w / 2, 0.5, d - 0.3, (c) => { if (g[c] === ROAD) road++; if (g[c] === OPEN) bare++; });
            const all = w * (d - 0.8) * 16;
            if (road > all * 0.03 || bare < all * 0.06) continue;
            put(id, e, n, yaw, h); box(e, n, yaw, -w / 2, w / 2, 0, d, (c) => { if (g[c] === OPEN) g[c] = DONE; });
            i = Math.max(i, j - 1); break;
          }
        }
      }
    }
    // corners that are left between them
    const near = (e, n, r, f) => { let m = 0, all = 0; for (let a = -r; a <= r; a += S) for (let b = -r; b <= r; b += S) if (Math.hypot(a, b) <= r) { const c = at(e + a, n + b); all++; if (c >= 0 && f(g[c])) m++; } return m / all; };
    for (const [id, r, gain] of [["patch", 2.6, 0.45], ["patchsmall", 1.5, 0.5]]) {
      const spots = [];
      for (let j = 24; j < N - 24; j += 2) for (let i = 24; i < N - 24; i += 2) {
        if (g[j * N + i] !== OPEN) continue;
        const e = -R + (i + 0.5) * S, n = -R + (j + 0.5) * S;
        if (!this.onAnyPad(e, n) || near(e, n, 6, (v) => v !== OPEN) < 0.6 || !level(e, n, 0, -r, r, -r, r, this.top(e, n))) continue;
        const open = near(e, n, r, (v) => v === OPEN);
        if (open >= gain && near(e, n, r, (v) => v === ROAD) < 0.04) spots.push([open, e, n]);
      }
      for (const [, e, n] of spots.sort((a, b) => b[0] - a[0])) {
        if (near(e, n, r, (v) => v === OPEN) < gain || this.put.length >= most) continue;
        this.add(id, e, n, Math.floor(this.rnd() * 360), this.top(e, n));
        for (let a = -r; a <= r; a += S) for (let b = -r; b <= r; b += S) if (Math.hypot(a, b) <= r) { const c = at(e + a, n + b); if (g[c] === OPEN) g[c] = DONE; }
      }
    }
    // towards open ground
    if (rims) {
      const runs = new Map();
      for (const [p, [w, d]] of floors) if (Math.round(p.yaw) % 90 === 0 && !/path/.test(p.id)) {
        const [x, z] = Math.round(p.yaw) % 180 ? [d, w] : [w, d];
        for (const [yaw, half, off] of [[0, x, z], [180, x, z], [90, z, x], [270, z, x]]) for (let a = -half + 3; a < half; a += 6) {
          const [oe, on] = turn(yaw, 0, off), [ae, an] = yaw % 180 ? [0, a] : [a, 0], e = p.east + oe + ae, n = p.north + on + an;
          let bad = 0, out = 0; box(e, n, yaw, -3, 3, 0.2, 2, (c) => { if (g[c] !== OPEN) bad++; }); box(e, n, yaw, -3, 3, 2, 7, (c) => { if (g[c] === SLAB || g[c] === ROAD) out++; });
          if (bad > 12 || !level(e, n, yaw, -2.8, 2.8, 0.2, 1.8, p.height)) continue;
          const line = yaw % 180 ? e : n, key = `${yaw}|${line.toFixed(1)}|${p.height}`;
          (runs.get(key) ?? runs.set(key, []).get(key)).push(yaw % 180 ? n : e);
        }
      }
      const list = [];
      for (const [key, v] of runs) { const [yaw, line, h] = key.split("|").map(Number), s = [...new Set(v.map((q) => q.toFixed(1)))].map(Number).sort((a, b) => a - b); for (let i = 0; i < s.length;) { let j = i; while (j + 1 < s.length && s[j + 1] - s[j] < 6.1) j++; let m = j - i + 1; for (const [id, w] of [["rimlong", 4], ["rim", 2], ["rimhalf", 1]]) while (m >= w) { const c = (s[i] + s[i + w - 1]) / 2; list.push([w, id, yaw % 180 ? line : c, yaw % 180 ? c : line, yaw, h]); i += w; m -= w; } } }
      for (const [, id, e, n, yaw, h] of list.sort((a, b) => b[0] - a[0])) if (this.put.length < most) this.add(id, e, n, yaw, h);
        else this.short = (this.short ?? 0) + 1;
    }
    console.log(`edges: ${this.put.filter((p) => /[.](shoulder|lane|rim|patch)/.test(p.id)).length} pieces${this.short ? `, ${this.short} rims left out` : ""}`);
  }
  /** Loose things, standing on the ground as it is: written without a height. */
  wild(rows, how) { const since = this.put.length; this.green(rows, how); for (const p of this.put.slice(since)) p.loose = true; }
  save(notes) { for (const p of this.put) if (p.loose) { delete p.loose; delete p.height; } return super.save(notes); }
}
/** Red Trestle, as L0.py laid it out: here it gets its edges, and nothing else of it moves. */
class Capital extends Town {
  constructor() {
    super("L0", "league", { r: 400, floor: Object.keys(FLOOR), seed: 40 });
    this.file = path.join(out, "L0.json");
    this.text = fs.readFileSync(this.file, "utf8");
    const doc = JSON.parse(this.text), flat = (h) => ({ yaw: 0, ...h });
    this.read(arg("ground"));
    this.level = doc.level.map(flat);
    this.put = doc.put.map(flat);
    this.hold = doc.nodes;
    this.lines = doc.roads.map((l) => ({ width: l.width, points: l.points }));
  }
  /** The kerb stones of L0.py go where a shoulder brings its own. */
  kerbs() {
    const w = { shoulderlong: 12, shoulder: 6, shoulderhalf: 3, shoulderslim: 3 }, by = this.put.map((p) => [p, w[p.id.split(".").at(-1)]]).filter((q) => q[1]);
    this.put = this.put.filter((p) => p.id !== this.full("kerb") || !by.some(([q, half]) => { const [x, z] = turn(-q.yaw, p.east - q.east, p.north - q.north); return Math.abs(x) < half && Math.abs(z) < 0.9 && Math.abs(p.height - q.height) < 0.1; }));
  }
  save() {
    const row = ({ yaw, ...p }) => "    " + JSON.stringify(yaw ? { ...p, yaw } : p);
    fs.writeFileSync(this.file, this.text.replace(/"put": \[\n[^]*?\n  \]/, () => `"put": [\n${this.put.map(row).join(",\n")}\n  ]`));
  }
}
for (const k of ["pairs", "edges"]) Capital.prototype[k] = Place.prototype[k];
function seg(e, n, a, b) { const x = b[0] - a[0], z = b[1] - a[1], t = Math.max(0, Math.min(1, ((e - a[0]) * x + (n - a[1]) * z) / (x * x + z * z || 1))); return Math.hypot(e - a[0] - x * t, n - a[1] - z * t); }

const PLACES = {
  // ---- Hearth: the gate to Stillwater, an outpost that lives off a wreck ------------------------------------
  L9() {
    const t = new Place("L9", 9);
    t.pad(-57, -46, 57, 40.5, 0);
    t.pad(-60, 49, 46, 66, 5);                             // the shelf the trail runs on, above the wall
    t.road(2.5, [[-72, 12, 0], [-69, 36, 0.6], [-56, 53, 5], [-41, 55, 5], [2, 53, 5], [26, 57, 5], [42, 55, 5], [63, 47, 0]], 1);
    t.road(2.5, [[-20, 53.6, 5], [-9, 43.6, 0.2], [-8.4, 36, 0]], 1);                        // down to the postern
    // the walls: gates west and east, a postern north
    t.add("trussgate", -54, 7, 270, 0); t.add("trussgate", 54, -1, 90, 0);
    for (const [e, n] of [[-54, 38], [54, 38], [-54, -42.2], [54, -42.2], [-11.1, 38], [-5.6, 38], [-54, -7.1], [54, -15.1]]) t.add("rampartend", e, n, 0, 0);
    t.line("rampart", [-52.6, 38], [-12.6, 38], 0); t.line("rampart", [-4.2, 38], [52.6, 38], 0);
    t.line(["rampart", "rampartwalk", "rampart"], [-52.6, -42.2], [52.6, -42.2], 180, 8.09);
    t.line("rampartwalk", [-54, 19.8], [-54, 36.6], 270, 8.4); t.line(["rampart", "rampartwalk"], [-54, -8.5], [-54, -40.7], 270);
    t.line(["rampart", "rampartwalk", "rampart"], [54, 11.8], [54, 36.6], 90, 8.2); t.line(["rampart", "rampartwalk", "rampart"], [54, -16.5], [54, -40.7], 90);
    // what the plan numbers
    const keep = t.add("keep", 16, 26, 180, 0), stores = t.add("store", -35, 25, 180, 0);
    t.add("commast", 43, 27, 180, 0); t.add("fuelstand", -13, 27.4, 180, 0);
    t.add("hulk", -29, -19, 180, 0); t.add("crawler", 0, -21, 277, 0); t.add("loft", 28, -21, 0, 0);
    t.add("enginestand", 9.6, -14, 30, 0); t.add("enginestand", -40.6, -30.6, 100, 0);
    t.add("banner_long", 24.8, 18.5, 180, 12.3);
    t.keepDoors();
    for (const [e, n, y] of [[-47.6, 19.4, 0], [-47.6, -5.4, 180], [47.6, 11.4, 180], [47.6, -13.6, 0], [-3.4, 34.6, 90], [-62, 19.6, 0], [62.4, -13.4, 180], [-15, 45.5, 90]]) t.set("banner", e, n, y);
    t.set("shelter", -45.4, -11.6, 0);
    for (const [id, e, n, y] of [["crates", -20.6, 17, 10], ["crates", -23, 21, 80], ["freight", -20.4, 34, 0], ["tank", -48.6, 28, 90], ["skip", 36, 14, 0], ["crates", 33.6, 18, 0], ["freight", 47.4, 18, 90], ["crates", 2, 13.4, 0], ["block3", -4, 14.6, 0],
      ["block3", 6, 12.4, 20], ["crates", 14.6, -30, 0], ["coils", 5, -31.4, 0], ["beams", -8, -30.4, 0], ["scrap", -46, -27, 0], ["scrap", -18.6, -30.6, 0], ["skip", -12, -8.6, 100], ["trailer", 45.6, -27, 0], ["crates", 41.4, -13.6, 0], ["block3", -20, -5.4, 100], ["block3", -36, -4.4, 80],
      ["beams", 40.8, -32, 90], ["lathebed", 11.6, -26, 90], ["seat", 1.8, 16, 180], ["planter", 5.6, 16.4, 0], ["crates", 34, 34.6, 0], ["skip", -30, 35.6, 0], ["orepile", 48, 30.6, 0], ["vergestock", -9, -36, 0]]) t.set(id, e, n, y, { road: 0.2 });
    for (const [id, e, n, y] of [["bluff", -50, 71, 0], ["bluff", -19, 72, 6], ["bluff", 10, 70, -3], ["cragtall", 32.6, 68, 20], ["cragtall", -71, 62, 50], ["crag", 45, 64, 70], ["crag", -33, 62.6, 5], ["crag", -4, 62, 170]]) t.add(id, e, n, y, 5 - 0.6);
    for (const [e, n, y] of [[-34, 50.2, 180], [-26, 50, 180], [10, 50.2, 180], [18, 51.6, 170]]) t.set("guard", e, n, y, { road: 0 });
    t.floors([-54, -41, 54, 37]);
    t.lamps(24);
    for (const [e, n] of [[-16, -10.4], [30, -8.4]]) t.set("flood", e, n, 0);
    for (const [e, n, y] of [[-80, 24, 80], [-84, -6, 95], [83, 17, 60], [84, -10, 100], [-66, -20, 0], [64, 22, 95], [-20, -46, 0], [22, -47, 5], [66, -36, 60]]) t.set("verge", e, n, y, { must: false });
    t.wild([[["cragtall", "crag"], 8, 9], [["boulders", "tree", "boulders"], 4, 26], [["brush", "brush", "tree"], 1.6, 60]], { reach: 118, edge: 0.2, where: (e, n) => !(Math.abs(e) < 58 && n < 42 && n > -46) && !(n > 41 && n < 60 && e > -64 && e < 50) });
    t.map(t.ground);
    t.marks.push({ id: "capture", ...spot(t.the("keep", "capture")) });
    t.mark("counter", t.the("store", "stock.3"));
    t.garrison([["guard", -47, 13.4, 270], ["guard", -46.6, -3, 270], ["guard", 47, 6, 90], ["guard", 46.8, -8.4, 90], ["gunner", ...post(t, "trussgate", "post.0", 0, 270)], ["gunner", ...post(t, "trussgate", "post.1", 1, 90)],
      ["guard", ...post(t, "keep", "post.0", 0, 180)], ["gunner", ...post(t, "keep", "post.1", 0, 180)], ["guard", 21.6, 24.6, 180, 0.08], ["guard", 7, 19.8, 200, 0.08], ["guard", -7.6, 33.4, 0], ["gunner", -30, -18.6, 90, 0.66], ["guard", 27, -14.4, 0, 0.08], ["guard", -32.6, 27, 180, 0.08]]);
    t.staff({ loft: ["fitter"], fuelstand: ["handler"] }, H);
    t.walks([["breaker", [[-27, -31], [-27, -34.4], [-38, -34.4], [-43.6, -32]]], ["stevedore", [[-24, 14.6], [-14, 14], [-8.4, 15.6]]]], H);
    t.nodes.push({ def: "node.wreck", east: -30, north: -32.6, grade: 2 });
    return t;
  },
  // ---- Auger: ore comes up a slant, is weighed and leaves on two highways -----------------------------------
  L5() {
    const t = new Place("L5", 5);
    t.pad(-72, -74, 74, 72, 0);
    t.pad(74, -62, 104, 34, 0);
    t.pad(-98, 8, -72, 44, 0);
    t.road(8, [[-54, -3, 0], [-38, 15, 0], [32, 15, 0], [54, -2, 0]], 1);                    // the weigh loop
    t.road(8, [[-54, -3, 0], [-38, -20, 0], [36, -20, 0], [54, -2, 0]], 1);
    t.road(7, [[54, -2, 0], [62, -25, 0], [62, -52, 0], [46, -63, 0], [8, -62, 0], [-30, -66, 0], [-66.5, -68.5, 0]], 1);   // round the garage and out to Rust Basin
    t.road(5.4, [[43.6, 14, 0], [43.6, 50, 0], [44, 60, 0], [52, 67, 0], [60, 60, 0], [60.4, 50, 0], [60.4, 6, 0], [55, -2, 0]], 1);     // under both bins
    t.road(2.5, [[-36, -22, 0], [-20, -31, 0], [-19, -58, 0]], 1);
    const hoist = t.add("slanthoist", -37, 37, 180, 0);
    t.add("orebins", 52, 39, 180, 0); t.add("beltlong", 12.2, 39, 180, 0);
    t.add("scalehouse", 2, -2.5, 0, 0);
    for (const n of [7, -12]) t.add("scaleplate", 2, n, 0, 0);
    t.add("haulgarage", 17, -42, 180, 0); t.add("shed", -8, -42, 90, 0);
    t.add("drumrack", -44, -36.6, 0, 0); t.add("drumrack", -44, -47.6, 0, 0);
    t.add("gas", -84, 27, 0, 0); t.add("fuelstand", -62.6, -29, 0, 0);
    t.add("mess", 89, 19, 180, 0);
    t.add("jib", 70.6, -27, 90, 0);
    for (const n of [-34, -42, -50]) t.add("trailer", 92, n, 90, 0);
    t.add("banner_long", -47.6, 30.3, 180, 20.4);
    t.keepDoors();
    for (const [e, n, y] of [[-70, 5, 270], [-70, -14, 270], [-56.4, 9.6, 270], [-58, -63, 200], [-71.6, -34, 250], [72, 3.4, 90], [71, -17, 90], [64, 5.6, 90], [31, 24, 0], [10, 25, 0], [-78, 41, 330]]) t.set("banner", e, n, y);
    for (const [id, e, n, y] of [["pipes", -68.6, 30, 90], ["cooler", -66, 57, 0], ["orepile", 31, 47, 0], ["orepile", 32, 55, 40], ["spoil", 5, 62, 0], ["spoil", -14, 64, 30], ["orepile", -6, 55, 0], ["skip", -4, 47, 80], ["digger", 0, 53, 140], ["cart", 14, 45, 20],
      ["crates", -14.6, 22.4, 0], ["crates", -21, 22.6, 90], ["freight", -47, 21, 0], ["beams", -53, 22, 0], ["coils", -8, 24, 90], ["block3", -26, 22, 0], ["block3", 24, 24, 0], ["guard", -20, 7.6, 0], ["guard", 24, 7.6, 0], ["guard", -20, -12.6, 180], ["guard", 24, -12.6, 180],
      ["block3", -26, -4, 90], ["block3", 30, -3, 90], ["crates", -22, 1, 0], ["seat", -17, -5.6, 0], ["planter", -17, 2.6, 0], ["planter", 21, 1, 0], ["coils", 36, -6, 30], ["shelter", 25, -5, 0],
      ["crates", -34, -30, 0], ["guard", -32, -42, 90], ["skip", -58, -47, 0], ["scrap", -62, -56, 0], ["crates", -30, -56, 20], ["freight", -9.6, -53, 90], ["scrap", 38, -34, 0], ["skip", 40, -45, 90], ["enginestand", 38, -51, 10], ["freight", 38.4, -28, 0], ["crates", 30, -27, 0],
      ["crates", 71, -36, 0], ["freight", 72, -44, 90], ["block3", 78, -56, 0], ["block3", 86, -57, 0], ["crates", 100, -46, 90], ["crates", 100, -38, 90], ["crates", 82, -27, 0], ["freight", 88, -20, 0], ["tank", 70, 36, 90], ["crates", 70, 28, 0], ["skip", 71, 45, 0], ["shed", 68, 56, 270],
      ["tank", -78, 38, 0], ["block3", -78, 14, 0], ["crates", -88, 14, 0], ["vergestock", 60, -70, 0], ["vergestock", 26, -69.6, 180], ["seat", 82, 4, 180], ["planter", 86, 4.4, 0], ["planter", 78, 4.4, 0], ["shelter", 98, 3, 0]]) t.set(id, e, n, y, { road: 0.2 });
    for (const [e, n] of [[-60, 18], [36, 27], [-26, -31], [66, -60], [-40, 60], [40, -22 - 5]]) t.set("flood", e, n, 0);
    for (const [e, n, y, h] of [[-28, 79, 180, 0], [2, 83, 176, -1], [-59, 78, 166, -1]]) t.add("bluff", e, n, y, h - 0.6);
    t.floors([-72, -72, 72, 72], [74, -62, 104, 34], [-98, 8, -74, 44]);
    t.lamps(26);
    for (const [e, n, y] of [[-93, -18, 80], [-100, 4, 95], [-86, 60, 60], [-72, -86, 120], [92, -20, 95], [112, -4, 90], [0, -72.4, 0], [-28, -73, 5]]) t.set("verge", e, n, y, { must: false });
    t.wild([[["cragtall", "crag"], 8, 10], [["boulders", "tree", "boulders"], 4, 12], [["brush", "brush", "tree"], 1.6, 8]], { reach: 122, edge: 0.3, where: (e, n) => !t.onAnyPad(e, n, -2) });
    t.map(t.ground);
    t.marks.push({ id: "capture", ...spot(t.the("slanthoist", "capture")) });
    t.mark("counter", t.the("slanthoist", "stock.0"));
    t.garrison([["guard", -58.6, 12, 270], ["guard", 67, -12, 90], ["gunner", ...post(t, "slanthoist", "post.0", 0, 180)], ["gunner", ...post(t, "orebins", "post.0", 0, 180)], ["guard", -47, 33, 90, 0.08], ["guard", 34.6, -36, 0]]);
    t.staff({ slanthoist: ["millwright", "controller"], orebins: ["orehand"], haulgarage: ["fitter", "millwright"], scalehouse: ["yardmaster"], drumrack: ["handler"] }, H, 6);
    t.walks([["stevedore", [[-29, 25], [-22, 26], [-14, 25.6]]], ["loader", [[88, -31], [78, -31], [74, -40]]], ["rigger", [[72, -30], [76, -34], [75, -46]]], ["surveyor", [[-10, 20.4], [12, 20.4], [28, 21]]]], H);
    t.nodes.push({ def: "node.ore.iron", east: -10, north: 71, grade: 2 }, { def: "node.ore.copper", east: 98, north: 44, grade: 2 });
    return t;
  },
  // ---- Flint Row: a quarry in three benches, two rows of saw sheds, homes over a step in the ground ------------
  L1() {
    const t = new Place("L1", 1);
    t.pad(-138, -63.4, 110, 100, 0); t.pad(110, -63.4, 144, 53, 0);
    t.pad(-74, -92, 82, -65.6, -4);                                                          // the lower row of homes
    t.pad(-62, 101.8, 126, 116, 4); t.pad(111.8, 56, 126, 101.7, 4);
    t.pad(-50, 117.8, 142, 132, 8); t.pad(127.8, 62, 142, 117.7, 8);
    t.pad(-30, 133.8, 104, 150, 12);
    t.road(7, [[7, -24, 0], [7, 56, 0], [13, 63, 0], [72, 63, 0], [79, 56, 0], [84, 16, 0]], 1);                 // round the slabs
    t.road(6, [[7, 30, 0], [-82, 30, 0], [-91, 24, 0], [-91, -10, 0], [-88, -23, 0]], 1);                        // between the sheds and out
    t.road(2.5, [[-126, 46, 0], [-88, 70, 0], [-35, 72, 0], [-14, 82, 0]], 1);                                   // the way up to the quarry
    t.road(2.5, [[-92, -28, 0], [-78, -40, 0], [70, -40, 0], [96, -46, 0]], 1);
    t.road(2.5, [[-66, -72.4, -4], [62, -72.4, -4]], 0);
    // the quarry
    const face = (a, b, yaw, h, skip = []) => { const k = Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) / 12); for (let i = 0; i < k; i++) t.add(skip.includes(i) ? "terracecut" : t.rnd() < 0.42 ? "terracenose" : "terracecut", a[0] + (b[0] - a[0]) * (i + 0.5) / k, a[1] + (b[1] - a[1]) * (i + 0.5) / k, yaw, h); };
    face([-62, 100], [106, 100], 180, 0); face([110, 98], [110, 62], 270, 0);
    face([-50, 116], [118, 116], 180, 4); face([126, 116], [126, 68], 270, 4);
    face([-30, 132], [102, 132], 180, 8);
    for (const [e, n, y, h] of [[-20, 97, 180, 0], [94, 97, 180, 0], [36, 113, 180, 4], [107, 76, 270, 0], [4, 129, 180, 8]]) t.add("terracesteps", e, n - 0.1, y, h);
    for (const p of t.put) if (/terrace/.test(p.id)) p.with = "quarry";
    t.join.push(["terracecut", "terracesteps"], ["terracenose", "terracesteps"]);
    // the works
    const sheds = [[-64, 48], [-24.6, 48], [-64, 12], [-24.6, 12]].map(([e, n]) => t.add("sawshed", e, n, 180, 0));
    t.add("aframe", 18, 82, 0, 0); t.add("coolant", -108, 24, 180, 0);
    t.add("store", 28, -3, 180, 0); t.add("shop", 56, -1.6, 180, 0);
    t.add("pad", 124, -4, 0, 0); t.add("checkpoint", 97, 2, 270, 0); t.add("fuelstand", 104, 18, 270, 0);
    t.add("mess", -84, -52.4, 0, 0); t.add("gas", 100, -66, 0, 0); t.add("cooler", -112, 1, 90, 0);
    for (const [e, n] of [[27, 22], [43, 22], [59, 22], [27, 35], [43, 35], [59, 35], [27, 48], [59, 48]]) t.add("slabstack", e, n, 0, 0);
    // the homes: one row along the road, one a step lower
    [-50, -27, -4, 19, 42, 65].forEach((e, i) => t.add(i % 2 ? "quarryhome2" : "quarryhome", e + [0, 1.5, -1, 0, 2, 0][i], -51 + [0, -3, 0.6, -3.4, -0.4, -2.6][i], [4, -9, 0, 8, -5, 10][i], 0));
    [-58, -36, -14, 8, 30, 52].forEach((e, i) => t.add(i % 2 ? "quarryhome" : "quarryhome2", e + 4, -81 + [0, -3.4, -0.6, -3, 0.4, -2.6][i], [-7, 5, 0, 10, -4, 12][i], -4));
    for (const e of [-24, 24, 72]) t.add("steps", e, -67, 180, -4);
    for (const [a, b] of [[-76, -28], [-20, 20], [28, 68]]) t.line("retain", [a, -66], [b, -66], 180, 8, -4);
    for (let e = -74; e <= 80; e += 4) t.add("path", e, -63.2, 0, 0);                        // a walk along its top
    t.add("banner_long", -5.38, 19.5, 90, 8.6);
    t.keepDoors();
    t.keep.push({ e: -5, n: 84, r: 0 }, ...[[-20, 92], [94, 92], [36, 108], [102, 76], [4, 124.6], [-24, -60], [24, -60], [72, -60], [-24, -73], [24, -73], [72, -73]].map(([e, n]) => ({ e, n, r: 2.4 })));
    for (const [e, n, y] of [[-119, 58, 330], [-133, 40, 270], [-106, -34, 200], [-120, -58, 200], [-90, -36, 180], [92, 32, 60], [118, 46, 90], [108, -36, 120], [98, -50, 150], [-2, -15, 180], [14, -15, 180], [70, -15.4, 180], [-46, -16, 180], [-4, 36, 0], [1, 94, 180], [60, 94, 180]]) t.set("banner", e, n, y);
    for (const [id, e, n, y] of [["forktruck", 35, 29, 90], ["forktruck", 14, 70, 200], ["forktruck", -44, 36, 270], ["slabblocks", 43, 48, 0], ["slabblocks", 43, 56, 90], ["slabblocks", 68, 28, 80], ["slabblocks", -4, 50, 90], ["slabblocks", 0, 8, 80], ["slabblocks", 30, 71, 0], ["slabblocks", 40, 76, 20], ["slabblocks", -40, 80, 0],
      ["trailer", 46, 86, 80], ["trailer", 69, 45, 0], ["trailer", -44, -13, 90], ["trailer", -76, -13, 90], ["crates", -100, 40, 0], ["skip", -112, 44, 80], ["tank", -124, 24, 90], ["pipes", -98, 10, 90], ["crates", 14, 12, 0], ["skip", 17, 0, 90], ["coils", 42, 8, 0], ["beams", 40, -14, 0], ["scrap", 76, 6, 0], ["skip", 73, -14, 0],
      ["block3", -20, -15, 0], ["block3", -64, -15, 0], ["guard", -34, -16, 180], ["guard", 24, -17, 180], ["block3", 94, -14, 90], ["block3", -108, -14, 60], ["block3", -132, 8, 90], ["guard", -100, -44, 250], ["guard", 118, -50, 120], ["block3", 84, -40, 0],
      ["crates", 111, 8, 0], ["freight", 112, -18, 0], ["freight", 138, 10, 90], ["crates", 138, -12, 90], ["shelter", 112, -26, 0], ["flood", 138, -20, 0], ["crates", -56, 66, 0], ["skip", -30, 65, 0], ["scrap", -70, 64, 0], ["orepile", -66, 84, 0], ["digger", 70, 90, 200], ["digger", -36, 90, 160], ["cart", 82, 80, 0], ["cart", -50, 92, 90],
      ["seat", -38, -44, 0], ["seat", 8, -44, 0], ["seat", 54, -44, 0], ["planter", -16, -44, 0], ["planter", 30, -44, 0], ["planter", -62, -44, 0], ["shelter", -20, -33.6, 180], ["stall", 2, -33.4, 180], ["stalltools", 10, -33.4, 180], ["seat", 20, -34, 180], ["planter", -34, -34, 0], ["crates", 78, -52, 0], ["tank", 88, -56, 0], ["silo", 80, -46, 0],
      ["seat", -44, -75, 0], ["seat", -46, -62.4, 0], ["seat", 4, -62.4, 0], ["seat", 46, -62.4, 0], ["crates", 66, -80, 0], ["tank", 74, -84, 90], ["shed", -68, -86, 0], ["seat", -4, -88, 180], ["cooler", 128, -40, 0], ["shed", 134, -26, 0]]) t.set(id, e, n, y, { road: 0.2 });
    for (const [id, e, n, y] of [["slabblocks", 30, 108, 0], ["slabblocks", 74, 109, 10], ["cart", 58, 108, 90], ["digger", -4, 109, 100], ["crates", -46, 109, 0], ["slabblocks", 119, 88, 90], ["block3", 100, 108.4, 0], ["block3", -28, 108.4, 0], ["block3", 119, 70, 0], ["slabblocks", 16, 124, 0], ["forktruck", 52, 124, 100], ["slabblocks", 90, 125, 0], ["block3", 134, 96, 90], ["slabblocks", 134, 78, 80],
      ["block3", -20, 124.4, 0], ["crates", 116, 126, 0], ["slabblocks", 40, 141, 0], ["digger", 70, 141, 270], ["block3", 14, 141, 0], ["flood", -40, 110, 0], ["flood", 104, 125, 0], ["flood", 60, 142, 0], ["flood", 121, 60, 0]]) t.set(id, e, n, y, { road: 0.2 });
    for (const [e, n] of [[-46, 25.6], [16, 27], [70, 52], [-80, 62], [72, 74], [-104, -4], [90, -8]]) t.set("flood", e, n, 0);
    // red rock takes over where the sawn stone ends
    for (const [id, e, n, y, h] of [["bluff", -80, 104, 200, 0], ["cragtall", -68, 118, 240, 2], ["cragtall", -46, 138, 220, 6], ["crag", -58, 128, 200, 3], ["bluff", -16, 157, 180, 8], ["bluff", 16, 158, 176, 8.5], ["bluff", 48, 158, 184, 8.5], ["bluff", 82, 157, 180, 8], ["cragtall", 112, 146, 150, 6], ["cragtall", 132, 140, 130, 5], ["bluff", 150, 116, 100, 3], ["bluff", 150, 86, 95, 3], ["cragtall", 144, 56, 100, 1], ["crag", 122, 50, 60, 1], ["cragtall", -92, 92, 250, -1], ["crag", -104, 84, 230, -1]]) t.add(id, e, n, y, h - 0.6);
    for (const h of [4, 8, 12]) for (const l of t.level.filter((q) => q.height === h)) for (let e = l.east - l.width / 2 + 7; e <= l.east + l.width / 2 - 5; e += 12) for (let n = l.north - l.depth / 2 + 6.6 + (l.depth < 20 ? 1.4 : 0); n <= l.north + l.depth / 2 - 5; n += 12) if (!t.put.some((p) => p.id.endsWith("flintfloor") && Math.abs(p.east - e) < 11.9 && Math.abs(p.north - n) < 11.9)) t.add("flintfloor", e, n, 0, h);
    for (let e = -8; e < 100; e += 12) for (const n of [76, 88]) if (!t.lines.some((l) => l.width > 5 && l.points.slice(1).some((b, i) => seg(e, n, l.points[i], b) < l.width / 2 + 5.9))) t.add("flintfloor", e, n, 0, 0);
    for (const [id, e, n, y] of [["verge", -38, -57, 20], ["verge", 7, -58, -10], ["verge", 54, -58, 12], ["verge", -15, -58, 170], ["vergestock", 31, -58, 0], ["planter", -41, -50, 0], ["planter", 8.6, -51, 0], ["planter", 31, -49, 0], ["verge", -43, -88, 10], ["verge", 1, -87, 0], ["verge", 45, -88, -8], ["planter", -22, -80, 0], ["planter", 23, -79, 0], ["tree", -39, -53, 0], ["tree", 30, -55, 40], ["tree", -23, -87, 90], ["tree", 23, -86, 10]]) t.set(id, e, n, y, { must: false, road: 0.3 });
    t.floors([-138, -42, 142, 70]);
    t.lamps(27);
    for (const [e, n, y] of [[-134, -30, 80], [-124, -50, 70], [-110, -90, 100], [-100, -72, 100], [128, -62, 120], [112, -84, 120], [-40, -91, 0], [44, -91, 5], [-90, 62, 30], [140, 30, 90]]) t.set("verge", e, n, y, { must: false });
    t.wild([[["cragtall", "crag"], 8, 14], [["boulders", "tree", "boulders"], 4, 56], [["tree", "brush"], 1.8, 50], [["brush", "brush", "tree"], 1.6, 80]], { reach: 175, edge: 0.05, where: (e, n) => !t.onAnyPad(e, n, 1) || (n < -43 && n > -63) || n < -66 });
    t.map(t.ground);
    t.marks.push({ id: "capture", ...spot(t.points(sheds[3], "capture")[0]) });
    t.mark("counter", t.the("store", "stock.3"));
    const back = t.points(sheds[3], "post");
    t.garrison([["guard", -104, -30, 215], ["guard", -121, 48, 300], ["guard", 104, -36, 130], ["guard", 95, 24, 60], ["gunner", back[0].east, back[0].north, 180, back[0].height], ["guard", -20, 18.6, 0, 0.08], ["gunner", 60, 105, 180, 4.05], ["gunner", ...post(t, "shop", "post.1", 0, 180)], ["guard", -86, 6, 270], ["guard", 20, 60 - 3, 180]]);
    t.staff({ sawshed: ["sawyer", "breaker", "fitter"].map((w) => (w === "sawyer" ? "quarryman" : w)), aframe: ["rigger", "controller"], coolant: ["tech"], shop: ["millwright"], quarryhome: ["custodian"], quarryhome2: ["medic"], mess: ["steward"], store: ["steward"] }, H, 16);
    t.walks([["quarryman", [[24, 105], [40, 105], [66, 106]]], ["quarryman", [[70, 121], [40, 122], [20, 120]]], ["breaker", [[118, 82], [118, 66]]], ["surveyor", [[20, 138], [54, 138], [80, 138]]], ["loader", [[35, 41], [51, 41], [51, 29]]], ["stevedore", [[19, 41], [20, 28], [35, 27]]], ["porter", [[-60, -40], [-20, -40], [30, -40]]], ["trader", [[60, -40], [14, -40], [4, -38]]],
      ["courier", [[-70, -57.6], [-60, -57], [-38, -57]]], ["runner", [[-40, -72.4], [10, -72.4], [60, -72.4]]], ["botanist", [[-44, -72], [-24, -72]]], ["orehand", [[-52, 78], [-30, 77], [-16, 82]]], ["handler", [[108, -6], [109, -13], [109, -22]]], ["fitter", [[-94, 45], [-88, 54], [-84, 58]]]], H);
    for (const [d, e, n, g] of [["node.silica", 82, 107, 2], ["node.silica", 30, 145, 2], ["node.ore.iron", -56, 95, 2], ["node.crystal", 134, 108, 2], ["node.ore.copper", 118, -92, 1], ["node.sulfur", -126, -82, 1]]) t.nodes.push({ def: d, east: e, north: n, grade: g });
    t.from = [20, -30];
    return t;
  },
  // ---- Anvil: ship engines are lifted, forged and sent on ----------------------------------------------------
  L6() {
    const t = new Place("L6", 6);
    t.pad(-86, -62, 86, 66, 0);
    t.road(7, [[-32, 2, 0], [-32, 50, 0], [40, 53, 0]], 1);                                  // behind the engine shed
    t.road(7, [[-67, 0, 0], [-67, -47, 0], [-13, -47, 0], [-13, 0, 0]], 1);                  // the repair loop
    t.road(2.5, [[-10, -40, 0], [36, -40, 0]], 1);
    t.add("engineshed", 5, 34.6, 180, 0); t.add("forgehall", -40, -25.6, 0, 0);
    t.add("drumrack", 17, -15, 0, 0); t.add("drumrack", 17, -26, 0, 0);
    t.add("mess", -56, 24, 180, 0); t.add("fuelstand", 60, -17, 0, 0); t.add("arcade", 62, 23, 180, 0);
    t.add("commast", -78, 42, 0, 0); t.add("jib", 4, -50, 0, 0); t.add("scaleplate", 58, 9.4, 0, 0); t.add("cabin", 76, -44, 270, 0);
    t.add("banner_long", 5, 26.4, 180, 7.6);
    t.keepDoors();
    for (const [e, n, y] of [[-78, 9.4, 270], [-78, -10, 270], [-60, 8.6, 180], [78, 8.6, 90], [79, -8, 90], [49, 9, 90], [48, 60, 0], [31, 60, 0], [48.6, -34, 180], [58, -42, 150], [-40, 56, 330], [-24, -8.6, 0]]) t.set("banner", e, n, y);
    for (const [id, e, n, y] of [["enginestand", -24, 14, 20], ["enginestand", 32, 12, 70], ["enginestand", -4, -56, 0], ["enginestand", 10, -57, 90], ["enginestand", 26, 45, 0], ["enginestand", 20, -52, 40], ["hulk", 64, 43, 200],
      ["crates", -20, 24, 0], ["crates", 31, 34, 90], ["freight", 34, 24, 90], ["coils", -22, 36, 90], ["block3", -6, 9, 0], ["block3", 16, 9, 0], ["guard", 24, 8.4, 180], ["guard", -18, 8.4, 180], ["crates", -24, -12, 0],
      ["scrap", -4, -29, 0], ["scrap", 2, -34, 0], ["skip", -60, -20, 90], ["crates", -61, -32, 0], ["beams", -75, -26, 90], ["coils", -20, -34, 90], ["orepile", -44, -55, 0], ["orepile", -34, -56, 30], ["cart", -26, -54, 0], ["trailer", -54, -56, 90],
      ["block3", 0, -9, 0], ["block3", 30, -9.4, 0], ["crates", 30, -20, 90], ["freight", 28, -33, 0], ["skip", 14, -34, 0], ["tank", 72, -28, 0], ["crates", 50, -26, 0], ["block3", 50, -9.4, 0], ["guard", 70, -9, 0], ["shelter", 68, -50, 0],
      ["stall", 54, 12.6, 180], ["stalltools", 70, 12.6, 180], ["seat", 62, 13, 180], ["planter", 78, 16, 0], ["planter", 47, 24, 0], ["seat", 47.6, 30, 90], ["crates", 50, 52, 0], ["skip", 78, 34, 90], ["block3", 48, 44, 90],
      ["seat", -46, 10.6, 180], ["seat", -66, 10.6, 180], ["planter", -50, 10.4, 0], ["planter", -40, 12, 0], ["shelter", -76, 20, 90], ["crates", -46, 38, 0], ["tank", -60, 42, 0], ["block3", -74, -12, 90], ["block3", -80, 28, 90], ["crates", -78, -40, 90], ["vergestock", 24, 60, 0]]) t.set(id, e, n, y, { road: 0.2 });
    for (const [e, n] of [[-38, 14], [36, -46], [-72, -54], [44.6, 40], [-6, -14]]) t.set("flood", e, n, 0);
    t.floors([-84, -60, 84, 64]);
    t.lamps(28);
    for (const [e, n, y] of [[-88, 24, 90], [-92, -26, 85], [90, 30, 95], [92, -24, 90], [-10, 68, 0], [-60, -66, 0], [20, -66, 0], [84, -60, 45]]) t.set("verge", e, n, y, { must: false });
    t.wild([[["boulders", "crag", "boulders"], 5, 16], [["tree", "tree", "brush"], 1.8, 20], [["brush"], 1.6, 16]], { reach: 120, edge: 0.4, where: (e, n) => !t.onAnyPad(e, n, -2) });
    t.map(t.ground);
    t.marks.push({ id: "capture", ...spot(t.the("engineshed", "capture")) });
    t.mark("counter", t.the("engineshed", "stock.0"));
    t.garrison([["guard", -72, 8, 270], ["guard", 74, -8, 90], ["gunner", ...post(t, "engineshed", "post.0", 0, 180)], ["gunner", 20, 41, 0, 8.3], ["guard", -8.6, 38, 90, 0.08], ["guard", -20, -36, 90]]);
    t.staff({ engineshed: ["millwright", "fitter", "fitter"], forgehall: ["smelter", "caster"], drumrack: ["handler"], mess: ["steward"] }, H, 6);
    t.walks([["stevedore", [[28.6, 24], [28.6, 33], [28.6, 41]]], ["breaker", [[-6, -33], [4, -38], [12, -38]]], ["loader", [[51, 34], [58, 31], [70, 31]]], ["trader", [[58, 8], [66, 8], [70, 8.4]]]], H);
    t.nodes.push({ def: "node.wreck", east: 40, north: -60, grade: 2 }, { def: "node.carbon", east: -84, north: 60, grade: 2 });
    return t;
  },

  // ---- Sinter: the outpost under the black stack, its south side a trench -------------------------------------
  L10() {
    const t = new Place("L10", 10);
    t.pad(-74, -33.8, 70, 60, 0); t.pad(-74, -62, -28.2, -33.8, 0); t.pad(58.2, -62, 70, -33.8, 0); t.pad(-28.2, -62, 58.2, -52.2, 0);
    t.pad(-26, -50, 56, -36, -4);
    t.road(7, [[-37, 38, 0], [-46, 42, 0], [-66, 42, 0], [-71, 34, 0], [-71, 2, 0]], 1);     // the convoy's turn round the stores
    t.road(2.5, [[-20, -43, -4], [50, -43, -4]], 0);
    t.add("towergate", 49, 0, 90, 0); t.add("trussgate", -27, 0, 270, 0);
    t.line("rampart", [-27, 12.8], [-27, 52.8], 270); t.line(["rampart", "rampartwalk"], [-27, -14.2], [-27, -30.2], 270);
    t.line(["rampart", "rampartwalk", "rampart", "rampart", "rampart"], [49, 14.4], [49, 54.4], 90); t.line("rampart", [49, -14.4], [49, -30.4], 90);
    t.line("screen", [-25, 54], [47, 54], 0); for (const p of t.put) if (/screen/.test(p.id)) p.with = "screen";
    t.join.push(["screen", "screen"]); t.add("rampartend", -27, 54.2, 0, 0); t.add("rampartend", 49, 55.8, 0, 0);
    t.line("rampart", [-25.6, -31.6], [6.4, -31.6], 180); t.line("rampart", [13.6, -31.6], [45.6, -31.6], 180);
    for (const [e, n] of [[-27, -31.6], [49, -31.8], [7.6, -31.6], [12.4, -31.6]]) t.add("rampartend", e, n, 0, 0);
    // the trench: its walls, stairs at both ends and one up to the postern
    t.add("steps", 10, -37.4, 180, -4); t.add("steps", -24.6, -43, 90, -4); t.add("steps", 54.6, -43, 270, -4);
    t.line("retain", [-26, -36.4], [6, -36.4], 180, 8, -4); t.line("retain", [14, -36.4], [54, -36.4], 180, 8, -4); t.line("retain", [-26, -49.6], [54, -49.6], 0, 8, -4);
    for (let e = -26; e <= 54; e += 4) t.add("path", e, -51.8, 0, 0);
    t.add("sinterhall", 1, 24, 180, 0); t.add("relay", 35.6, 33, 180, 0);
    t.add("mess", 0.6, -19.4, 0, 0); t.add("fuelstand", 34, -20, 0, 0);
    t.add("store", -56, 23, 180, 0); t.add("cabin", -60, -20, 90, 0); t.add("checkpoint", 60, 12, 90, 0);
    t.keepDoors();
    t.keep.push(...[[10, -28], [10, -43], [-18, -43], [48, -43]].map(([e, n]) => ({ e, n, r: 2.6 })));
    for (const [e, n, y] of [[-32, 13, 270], [-32, -13.4, 270], [-66, -9, 270], [-46, 9, 180], [55, 17, 90], [55, -17, 90], [62, 17, 90], [-38, 54, 330], [-29, 58, 330], [-46, -48, 200], [-31.6, -34, 200], [31, 20.4, 180], [40.4, 20.4, 180], [58, -50, 120]]) t.set("banner", e, n, y);
    for (const [id, e, n, y] of [["block3", 24, 10, 0], ["crates", 26, 24, 0], ["crates", 24, 36, 90], ["freight", 12, 42, 0], ["tank", -4, 44, 0], ["tank", -14, 44, 0], ["orepile", 22, 46, 0], ["skip", 30, 48, 0], ["cart", 0, 38, 90], ["coils", -22, 30, 90], ["skip", -22, 16, 90], ["block3", 30, 13, 20], ["guard", 40, 14, 180], ["crates", 44, 44, 0],
      ["seat", -5, -8, 0], ["seat", 6, -8, 0], ["planter", 0.6, -8, 0], ["planter", 10, -9, 0], ["crates", 13, -14, 0], ["block3", 18, -9, 0], ["trailer", 20, -21, 0], ["crates", 26, -10, 90], ["block3", 42, -10, 0], ["scrap", 14, -26, 0], ["skip", 44, -26, 90], ["crates", -21, -26, 0],
      ["block3", -20, -47, 0], ["block3", 0, -39.6, 0], ["crates", 22, -46, 0], ["block3", 34, -40, 0], ["pipes", 0, -56, 0], ["pipes", 12.4, -56, 0], ["pipesend", 21.4, -56, 0],
      ["trailer", -64, 7.6 + 3, 90], ["crates", -46, 34, 0], ["freight", -58, 50, 0], ["skip", -48, 12, 0], ["shelter", -50, -11, 0], ["block3", -46, -14, 90], ["crates", -66, -32, 0], ["scrap", -56, -40, 0], ["tank", -48, -36, 90], ["block3", 62, -10, 30], ["guard", 64, -14, 60], ["crates", 64, 22, 0], ["flood", 62, 40, 0]]) t.set(id, e, n, y, { road: 0.2 });
    for (const [e, n] of [[-21.6, 8.6], [44, 10 + 12], [-52, -28], [26, -28]]) t.set("flood", e, n, 0);
    t.floors([-74, -32, 70, 58]);
    t.lamps(30);
    for (const [e, n, y] of [[-78, 20, 90], [-78, -40, 85], [76, 30, 95], [76, -44, 90], [20, 64, 0], [-10, 65, 10]]) t.set("verge", e, n, y, { must: false });
    t.wild([[["cragtall", "crag"], 8, 9], [["boulders", "tree", "boulders"], 4, 18], [["brush", "brush", "tree"], 1.6, 18]], { reach: 118, edge: 0.35, where: (e, n) => !t.onAnyPad(e, n, 0) });
    t.map(t.ground);
    t.marks.push({ id: "capture", ...spot(t.the("relay", "capture")) });
    t.mark("counter", t.the("store", "stock.3"));
    t.garrison([["guard", -34, 8.4, 270], ["guard", -22.6, -8.6, 270], ["guard", 57, 7.6, 90], ["guard", 57, -8, 90], ["gunner", ...post(t, "towergate", "post.0", 0, 90)], ["gunner", ...post(t, "towergate", "post.1", 0, 90)], ["gunner", ...post(t, "trussgate", "post.0", 0, 270)], ["gunner", ...post(t, "sinterhall", "post.0", 0, 180)],
      ["gunner", ...post(t, "relay", "post.0", 0, 180)], ["guard", 35.6, 37.4, 180, 0.08], ["guard", 30.4, 33, 90, 0.08], ["guard", 6, -43, 90], ["guard", 14, 50, 180], ["guard", -9, -17, 0, 0.08]]);
    t.staff({ sinterhall: ["smelter", "millwright"], relay: ["analyst"] }, H, 3);
    t.walks([["stevedore", [[-46, 7.6], [-54, 7.4], [-62, 7.6]]]], H);
    t.nodes.push({ def: "node.sulfur", east: 64, north: -56, grade: 2 });
    return t;
  },
  // ---- Cinder Cut: ore is broken, carried over the town on a belt, weighed and sorted --------------------------
  L2() {
    const t = new Place("L2", 2);
    t.pad(-122, -106, 122, 106, 0);
    t.road(7, [[-54, 0, 0], [-47, 14, 0], [-47, 56, 0], [-43, 61, 0], [45, 61, 0], [49, 56, 0], [49, 0, 0]], 1);   // the ore round, under the belt twice
    t.road(7, [[-54, -36, 0], [40, -36, 0]], 1);                                              // the street of houses
    t.road(7, [[-60, -36, 0], [-84, -36, 0]], 1);
    t.road(2.5, [[-42, -67.6, 0], [32, -67.6, 0]], 0);
    t.road(7, [[49, 58, 0], [96, 62, 0], [118, 48, 0], [119, 6, 0]], 1);
    // the works
    t.add("crusher", -71, 46, 180, 0); t.add("orebays", 88, 37, 180, 0); t.add("scalehall", 18, 29, 180, 0); t.add("sorthall", 14, 84, 180, 0);
    for (const e of [-43.8, -19.8, 4.2, 28.2, 52.2]) t.add("beltspan", e, 46, 0, 0).with = "belt";
    t.join.push(["beltspan", "beltspan"], ...["", "2", "3", "4"].flatMap((a, i, l) => l.slice(i).map((b) => [`slagbank${a}`, `slagbank${b}`])), ["crusher", "beltspan"]);
    t.add("scaleplate", -24, 24, 0, 0); t.add("weigh", -84, -16, 180, 0);
    t.add("haulgarage", 74, -31, 270, 0); t.add("shop", -102, 22, 180, 0); t.add("store", 98, -62, 0, 0); t.add("pad", -100, -72, 0, 0);
    t.add("fuelstand", 64, 20, 180, 0); t.add("commast", -112, 60, 0, 0);
    // the houses: two rows, backs to a garden lane
    [["cinderhouse2", -34], ["cinderhouse", -20], ["cinderhouse2", -6], ["cinderhouse", 8], ["cinderhouse2", 22]].forEach(([id, e]) => t.add(id, e, -53, 0, 0));
    [["cinderhouse", -36], ["cinderhouse2", -22], ["cinderhouse", -8], ["cinderhouse2", 6], ["cinderhouse", 20]].forEach(([id, e]) => t.add(id, e, -84, 180, 0));
    t.add("mess", -12, -17, 180, 0); t.add("arcade", 16, -17, 180, 0);
    for (const e of [92, 101, 110]) t.add("glasshouse", e, -91, 0, 0);
    t.add("beds", 36, -96, 0, 0); t.add("beds", 50, -96, 0, 0);
    // the tips behind the works: no two of one height, size or lie; two gaps one can slip through
    [["slagbank4", -115, 99, 146], ["slagbank3", -88, 113, 163], ["slagbank", -61, 113, 184], ["slagbank2", -31, 117, 171], ["slagbank3", 8, 112, 197], ["slagbank4", 25, 118, 176], ["slagbank2", 53, 114, 191], ["slagbank3", 79, 114, 172], ["slagbank", 102, 102, 214], ["slagbank4", -8, 128, 160]].forEach(([id, e, n, y]) => { t.add(id, e, n, y, 0).with = "slag"; });
    t.keepDoors();
    for (const [e, n, y] of [[-64, -50, 200], [-46.6, -50, 180], [-64, -28, 180], [-62, 9.4, 270], [-116, 14, 270], [-100, -10, 270], [48, -48, 180], [34, -46, 180], [32, -9, 90], [60, -10, 90], [106, 10, 60], [106, -10, 90], [58, 10, 60], [-8, 12, 180], [36, 14, 180], [4, 14, 180], [-14, 68, 180], [44, 68, 180]]) t.set("banner", e, n, y);
    for (const [id, e, n, y] of [["loader", 72, 17, 200], ["loader", 102, 18, 170], ["loader", 86, 78, 100], ["digger", -92, 82, 160], ["cart", -36, 68, 90], ["cart", 70, 64, 90], ["skip", 60, 32, 0], ["skip", -52, 72, 0], ["orepile", -78, 76, 0], ["orepile", 72, 82, 0], ["orepile", 64, 78, 40], ["spoil", 100, 84, 0],
      ["trailer", -28, 74, 0], ["trailer", 48, 84, 0], ["trailer", -100, -40, 0], ["trailer", -110, -40, 0], ["freight", -90, -44, 0], ["freight", -74, -48, 90], ["freight", -74, -54, 90], ["crates", -76, -62, 0], ["crates", -82, -50, 0], ["shelter", -72, -74, 270], ["flood", -80, -88, 0], ["tank", -120, -50, 0], ["skip", -66, -88, 0],
      ["crates", -20, 86, 0], ["skip", -20, 94, 0], ["pipes", -98, 38, 0], ["tank", -96, 46, 90], ["silo", -106, 42, 0], ["beams", -100, 60, 90], ["scrap", -98, 70, 0], ["block3", -40, 38, 90],
      ["block3", -30, 10, 0], ["block3", 40, 10, 0], ["block3", 31, 10.4, 0], ["guard", -14, 10, 180], ["crates", -2, 20, 0], ["crates", 38, 26, 90], ["freight", 40, 34, 90], ["skip", -38, 24, 90], ["block3", -36, 14, 90], ["crates", -12, 36, 90], ["seat", 10, 50.6, 0], ["seat", -10, 41, 0], ["planter", 0, 41, 0], ["planter", 34, 41, 0], ["crates", -30, 41, 0], ["block3", 18, 41, 0], ["crates", 24, 52, 0], ["coils", -6, 52, 90], ["scrap", -30, 52, 0], ["crates", 40, 51, 0], ["block3", 5, 53, 0],
      ["seat", -18, -30, 180], ["seat", -4, -30, 180], ["planter", -26, -29, 0], ["planter", 2, -30, 0], ["stall", -38, -14, 90], ["stalltools", -38, -24, 90], ["seat", -30, -20, 90], ["tree", 31, -15, 0], ["planter", 31, -20, 0], ["seat", 16, -29.6, 180], ["planter", 26, -29.6, 0], ["shelter", -31, -9.4, 180], ["planter", -27, -42.6, 0], ["planter", 1, -42.6, 0], ["planter", 29, -44, 0], ["seat", -13, -42.6, 0], ["seat", 15, -42.6, 0],
      ["tree", -27, -62, 0], ["tree", 1, -62, 0], ["tree", 15, -73, 0], ["planter", -29, -74, 0], ["seat", -14, -72, 180], ["seat", 28, -62, 0], ["shed", 30, -86, 180], ["tank", -48, -80, 90], ["tree", -46, -92, 0], ["tree", 20, -99, 0], ["shed", 116, -78, 0], ["tree", 82, -84, 0], ["seat", 97, -80, 180],
      ["drumrack", 100, -24, 90], ["crates", 88, -8.8, 0], ["block3", 98, -9, 0], ["trailer", 110, -40, 0], ["skip", 60, -46, 0], ["scrap", 90, -46, 0], ["crates", 60, -52, 90], ["enginestand", 92, -36, 30], ["block3", 54, -56, 30], ["block3", 112, -12, 90], ["freight", 112, -26, 0], ["crates", 84, -56, 0], ["trailer", 82, -72, 90],
      ["crates", 70, 9, 0], ["crates", 86, 12, 0], ["block3", 78, 10, 0], ["guard", 94, 10, 180], ["sign", -62, -98, 0], ["crates", -87, 14, 0], ["block3", -117, 10, 60], ["stall", -78, 20, 180]]) t.set(id, e, n, y, { road: 0.2 });
    for (const [e, n] of [[-60, 24], [-40, 33], [56, 66], [-60, 78], [58, 12], [-60, -20], [46, -30], [-92, -56], [110, -52], [36, -72]]) t.set("flood", e, n, 0);
    t.floors([-120, -104, 118, 100]);
    t.lamps(30);
    for (const [e, n, y] of [[-126, 40, 90], [-126, -22, 90], [-126, -80, 85], [126, -30, 90], [126, -80, 95], [-90, -110, 0], [0, -110, 0], [60, -110, 0], [124, 60, 90]]) t.set("verge", e, n, y, { must: false });
    t.wild([[["cragtall", "crag"], 8, 9], [["boulders", "crag"], 5, 16], [["tree", "tree", "brush"], 1.8, 30], [["brush"], 1.6, 40]], { reach: 158, edge: 0.4, where: (e, n) => !t.onAnyPad(e, n, -2) && !(n > 94 && Math.abs(e) < 128) });
    t.map(t.ground);
    t.marks.push({ id: "capture", ...spot(t.the("scalehall", "capture")) });
    t.mark("counter", t.the("store", "stock.3"));
    t.garrison([["guard", -61, -58, 190], ["guard", -118, 7, 270], ["guard", 110, 8.6, 60], ["guard", 44, -52, 170], ["gunner", ...post(t, "scalehall", "post.0", 0, 0)], ["gunner", ...post(t, "scalehall", "post.1", 0, 0)], ["gunner", ...post(t, "crusher", "post.0", 0, 180)], ["gunner", ...post(t, "sorthall", "post.0", 0, 180)], ["guard", 8, 26, 90, 0.08], ["guard", 66, 48, 270]]);
    t.staff({ crusher: ["breaker", "millwright"], scalehall: ["planner", "trader"], sorthall: ["sorter", "sorter", "sorter", "analyst"], haulgarage: ["fitter", "tech"], shop: ["fitter"], store: ["porter"], mess: ["steward"], glasshouse: ["botanist"], cinderhouse: ["steward", "courier"], cinderhouse2: ["medic", "trader"] }, H, 15);
    t.walks([["orehand", [[-20, 41], [-8, 38], [-2, 38]]], ["stevedore", [[79, 25.6], [88, 25.6], [97, 25.6]]], ["belttech", [[-30, 46], [-20, 46], [-10, 46]]], ["courier", [[-10, -28.6], [4, -28.6], [20, -28.6]]], ["steward", [[-28, -41], [-6, -41], [12, -41]]], ["runner", [[-26, -67.6], [-6, -67.6], [14, -67.6]]],
      ["surveyor", [[-24, 30], [-34, 30], [-24, 15]]], ["loader", [[-70, -42], [-79, -42], [-87, -48]]], ["medic", [[36, -75], [48, -78], [60, -79]]], ["porter", [[80, -80], [88, -80], [104, -80]]], ["breaker", [[60, 74], [76, 72], [86, 72]]], ["custodian", [[-34, -30], [-34, -22], [-34, -14]]], ["tech", [[92, -14], [93, -26], [94, -40]]], ["analyst", [[-16, 74], [-16, 90], [-15, 97]]], ["marshal", [[-66, 8.4], [-74, 8.4], [-83, 8.4]]]], H);
    t.nodes.push({ def: "node.ore.iron", east: -60, north: 88, grade: 3 }, { def: "node.ore.iron", east: 112, north: 78, grade: 2 }, { def: "node.ore.copper", east: 60, north: 92, grade: 3 }, { def: "node.ore.copper", east: -108, north: 82, grade: 2 }, { def: "node.carbon", east: 112, north: -96, grade: 2 }, { def: "node.sulfur", east: -110, north: -98, grade: 2 });
    return t;
  },

  // ---- Tongs: two halls trucks drive through, a wheel hung over the road between them -----------------------
  L3() {
    const t = new Place("L3", 3);
    t.pad(-124, -98, 142, 88, 0);
    t.road(7, [[-63, 62, 0], [58, 62, 0]], 1);                                               // behind the halls: in at the front, out at the back
    t.road(7, [[0, 0, 0], [0, 62, 0]], 1);
    t.road(7, [[-88, 0, 0], [-80, -41, 0], [58, -41, 0], [58, 0, 0]], 1);                    // the street of the row houses
    t.road(2.5, [[-60, -69, 0], [42, -69, 0]], 0);
    t.road(2.5, [[-56, 54, 0], [-14, 54, 0]], 0);
    t.add("repairbay", -31, 30, 0, 0); t.add("repairbay", 31, 30, 180, 0);
    t.add("overwalk", 0, 35, 0, 0); t.add("wheelgate", -15, 0, 0, 0);
    t.add("store", -93, 34, 180, 0); t.add("shop", 82, 32, 180, 0);
    t.add("scalehouse", 34, -20, 0, 0); t.add("mess", -36, -21, 0, 0); t.add("arcade", -4, -17, 0, 0); t.add("fuelstand", 86, -17, 0, 0);
    t.add("pad", 126, 32, 0, 0); t.add("commast", -114, 56, 0, 0); t.add("silo", 108, 62, 0, 0);
    for (const [e, y] of [[-58, 2], [-34, -2], [-10, 3], [14, -1]]) t.add("rowhouse", e, -56, y, 0);
    for (const [e, y] of [[-46, 2], [-22, -2], [2, 1], [26, -1]]) t.add("rowhouse", e, -82, y, 0);
    t.keepDoors();
    // the yard where wheels end: a crawler with its engine out, heaps, stacks
    t.add("crawler", 84, -62, 40, 0); t.add("jib", 98, -46, 200, 0);
    for (const [e, n, y] of [[-60, 82, 330], [-52, 78, 330], [-90, 76, 330], [-110, -8, 250], [-108, -34, 250], [-92, 8.6, 270], [78, 78, 20], [48, 74, 20], [72, 52, 20], [122, -22, 110], [104, -34, 110], [100, 8, 90], [-6, 9, 90], [10, 9, 90], [-46, 10, 180], [46, 10, 180], [-64, -34, 0], [47, -48, 0]]) t.set("banner", e, n, y);
    for (const [id, e, n, y] of [["tyres", -46.6, 40, 90], ["tyres", -46.6, 24, 80], ["tyres", -46.6, 34, 100], ["tyres", 46.6, 22, 90], ["tyres", 46.6, 38, 90], ["enginestand", 46.6, 30, 90], ["crates", -47, 18, 0], ["lathebed", -14.6, 24, 90], ["enginestand", -13, 16, 30], ["tyres", 13.4, 14.6, 0], ["crates", 13, 22, 0], ["skip", 12.4, 50, 90], ["seat", -9, 10, 90], ["planter", 10, 14, 0],
      ["tyres", 66, -52, 10], ["tyres", 72, -48, 60], ["tyres", 68, -60, 90], ["tyres", 66, -70, 0], ["tyres", 74, -76, 30], ["scrap", 78, -82, 0], ["scrap", 96, -76, 30], ["scrap", 102, -62, 0], ["skip", 90, -84, 0], ["skip", 110, -70, 90], ["enginestand", 72, -66, 0], ["enginestand", 90, -52, 60], ["hulk", 108, -86, 170], ["guard", 62, -46, 0], ["guard", 60, -60, 90], ["guard", 60, -72, 90], ["cart", 80, -48, 90], ["orepile", 84, -100, 0], ["crates", 84, -76, 0],
      ["trailer", -106, 14, 90], ["trailer", -106, 20, 90], ["freight", -112, 34, 0], ["freight", -112, 42, 0], ["crates", -78, 40, 90], ["crates", -76, 48, 0], ["skip", -96, 50, 0], ["drumrack", -86, 58, 0], ["block3", -76, 14, 0], ["block3", -100, 10, 0], ["guard", -84, 9, 180], ["tank", -112, 26, 90], ["tank", -120, 20, 0],
      ["block3", -52, 9.6, 0], ["block3", -20, 8.6, 0], ["guard", -40, 9, 180], ["block3", 44, 9, 0], ["guard", 20, 8.6, 180], ["crates", 60, 12, 90], ["block3", 68, 9.4, 0], ["guard", 92, 9.4, 180], ["crates", 97, 24, 90], ["skip", 97, 36, 90], ["coils", 66, 40, 90], ["beams", 88, 52, 0], ["scrap", 100, 50, 0], ["enginestand", 66, 28, 90], ["stalltools", 64, 20, 90],
      ["seat", -46, -10, 180], ["planter", -52, -11, 0], ["seat", -26, -10, 180], ["planter", -21, -12, 0], ["stall", -16, -12, 180], ["stalltools", 8, -12, 180], ["seat", 2, -12, 180], ["planter", 14, -11, 0], ["tree", -20, -26, 0], ["tree", 12, -28, 0], ["seat", -12, -29, 0], ["seat", 4, -30, 0], ["planter", -4, -30, 0], ["shelter", -58, -14, 180], ["block3", -64, -10, 0], ["crates", -60, -28, 0],
      ["crates", 50, -28, 0], ["freight", 68, -32, 0], ["tank", 98, -20, 0], ["block3", 74, -10, 0], ["guard", 98, -9.6, 0], ["shelter", 70, -14, 180], ["skip", 76, -30, 0], ["trailer", 92, -33, 90], ["battery", 112, 50, 90], ["crates", 110, 20, 90], ["freight", 110, 34, 0], ["shelter", 126, 54, 180], ["block3", 112, 12, 90], ["tank", 118, 64, 90],
      ["trailer", -40, 72, 90], ["trailer", -28, 73, 90], ["freight", -10, 71, 90], ["freight", 6, 73, 90], ["crates", 18, 70, 0], ["skip", 28, 72, 0], ["orepile", 40, 78, 0], ["scrap", -52, 70, 40], ["cart", -20, 79, 90], ["tyres", -12, 78, 0], ["tyres", 20, 79, 60], ["block3", -48, 54, 0], ["block3", 44, 54, 0], ["crates", -46, 50, 0], ["crates", 46, 50, 0],
      ["planter", -48, -66, 0], ["planter", -24, -67, 0], ["planter", 0, -66, 0], ["seat", -36, -66, 0], ["seat", -12, -72, 180], ["seat", 12, -66, 0], ["tree", 26, -66, 0], ["planter", 26, -70.6, 0], ["shed", 40, -56, 180], ["shed", -68, -84, 0], ["tree", -66, -66, 0], ["tank", 42, -84, 90], ["tree", 14, -94, 0], ["tree", -34, -94, 0], ["battery", 44, -74, 0], ["planter", -70, -52, 0], ["tree", -74, -56, 0], ["stall", 38, -46.6, 0], ["seat", 28, -47, 0], ["seat", -72, -36, 180]]) t.set(id, e, n, y, { road: 0.2 });
    for (const [e, n] of [[-58, 48], [-14, 60], [14, 8], [50, 12], [104, 14], [-70, 10], [-100, 60], [62, -34], [76, -56], [104, -78], [-12, -34], [-70, -46], [38, -66], [112, 44], [-26, 66]]) t.set("flood", e, n, 0);
    t.floors([-122, 6, -66, 66], [-56, 6, 52, 84], [64, 6, 104, 58], [104, 10, 140, 70], [-88, -38, 56, -6], [62, -94, 118, -6], [-74, -52, 50, -46]);
    t.lamps(28);
    for (const [e, n, y] of [[-126, -30, 60], [-128, 70, 90], [146, 0, 90], [146, 60, 95], [122, -70, 90], [-90, -90, 90], [-20, -102, 0], [30, -103, 0], [10, 92, 0], [96, 88, 0]]) t.set("verge", e, n, y, { must: false });
    t.wild([[["boulders", "crag", "boulders"], 5, 22], [["cragtall"], 8, 6], [["tree", "tree", "brush"], 1.8, 36], [["brush"], 1.6, 44]], { reach: 175, edge: 0.4, where: (e, n) => !t.onAnyPad(e, n, -2) });
    t.map(t.ground);
    t.marks.push({ id: "capture", ...spot(t.the("repairbay", "capture")) });
    t.mark("counter", t.the("store", "stock.0"));
    t.garrison([["guard", -64, 74, 330], ["guard", -98, -16, 250], ["guard", 66, 72, 20], ["guard", 106, -24, 110], ["gunner", ...post(t, "repairbay", "post.0", 0, 0)], ["gunner", ...post(t, "repairbay", "post.1", 1, 0)], ["guard", -33, 27, 90, 0.08], ["guard", 33, 32, 270, 0.08], ["guard", -6, 48, 180], ["gunner", ...post(t, "store", "post.1", 0, 180)]]);
    t.staff({ repairbay: ["fitter", "millwright", "fitter", "tech"], shop: ["caster", "millwright"], store: ["porter", "sorter"], scalehouse: ["planner"], mess: ["steward", "medic"], rowhouse: ["botanist", "steward", "trader"], arcade: ["trader"] }, H, 15);
    t.walks([["fitter", [[-14, 40], [-14, 30], [-14.6, 28]]], ["stevedore", [[-74, 24], [-74, 34], [-76, 44]]], ["breaker", [[74, -58], [78, -70], [88, -72]]], ["courier", [[-54, -68], [-20, -69], [20, -69]]], ["runner", [[-40, 54], [-28, 54], [-16, 54]]], ["trader", [[-46, -10], [-30, -9], [-16, -9]]], ["medic", [[-26, -34], [0, -35], [30, -34]]],
      ["rigger", [[104, 24], [106, 34], [106, 44]]], ["handler", [[62, 34], [64, 44], [74, 52]]], ["loader", [[-34, 67], [-22, 67.5], [0, 67]]], ["custodian", [[-8, -46.6], [4, -46.6], [22, -46.6]]], ["bosun", [[70, 14], [84, 14], [94, 14]]], ["courier", [[-6, 14], [-6, 24], [-6, 46]]], ["sampler", [[-92, 16], [-84, 14], [-72, 16]]], ["steward", [[-52, -30], [-40, -34], [-24, -32]]]], H);
    t.nodes.push({ def: "node.wreck", east: 96, north: -100, grade: 2 }, { def: "node.wreck", east: 124, north: -84, grade: 3 }, { def: "node.ore.iron", east: -100, north: -70, grade: 2 }, { def: "node.ore.iron", east: -122, north: 84, grade: 2 }, { def: "node.carbon", east: 20, north: 104, grade: 2 }, { def: "node.ore.copper", east: 140, north: 84, grade: 3 });
    return t;
  },

  // ---- Rust Basin: the pump hall over its ponds, green in the west, red in the east -------------------------
  L4() {
    const t = new Place("L4", 4);
    t.pad(-122, -102, 142, 102, 0);
    t.road(7, [[-46, 55, 0], [55, 55, 0]], 1);
    t.road(2.5, [[8, -4, 0], [8, -98, 0], [-24, -98, 0], [-24, -36, 0], [-114, -36, 0], [-114, -6, 0]], 0);     // round the west ponds
    t.road(2.5, [[8, -36, 0], [106, -36, 0], [106, -6, 0]], 0);
    t.road(2.5, [[-34, 81.5, 0], [30, 81.5, 0]], 0);
    t.add("pumphall", 5, 30, 180, 0); t.add("headertank", 86, 32, 180, 0); t.add("saltshed", -80, 26, 180, 0);
    // fresh brine is green, in the west; it dries to rust and clay in the east. No two neighbours of one tone.
    const ponds = [["pond", "pond4", "pond3", "pond2", "pond5", "pond2"], ["pond4", "pond3", "pond", "pond5", "pond2", "pond5"], ["pond3", "pond", "pond2", "pond3", "pond5", "pond2"]];
    [-49, -66.2, -83.4].forEach((n, i) => [-101, -75.6, -50.2, 34, 59.4, 84.8].forEach((e, k) => { t.add(ponds[i][k], e, n, 0, 0).with = "ponds"; }));
    const all = ["pond", "pond2", "pond3", "pond4", "pond5"];
    t.join.push(...all.flatMap((a, i) => all.slice(i).map((b) => [a, b])), ...["mainpipe", "mainshort", "mainbend", "mainarch", "maintap", "maintapend", "mainbridge", "pumphall"].flatMap((a, i, l) => l.slice(i).map((b) => [a, b])), ...all.flatMap((a) => [[a, "maintap"], [a, "maintapend"]]));
    t.allow = [/^pond.* stands in maintap/, /^pumphall.* stands in mainbridge/, /^mainarch.* stands on a road/];      // its frame is 2.8 m clear over a footway
    // banks between the yard and the ponds, with gaps to run through
    for (const [e, n, y] of [[-96, -28, 2], [-76, -29, -3], [-45, -28.4, 4], [29.4, -28, -2], [48, -28, 3], [86, -32, -2], [-14, -62, 90], [-14, -84, 88], [108, -58, 90]]) t.add("berm", e, n, y, 0);
    // the mains, all the way over the ground: two bridges over the road, one line to each field, a tap at each row
    for (const [id, e, n, y] of [["mainbridge", -6.5, -1.5, 0], ["mainpipe", -4.6, -21.7, 90], ["mainbend", -4.6, -30.1, 0], ["mainpipe", -13, -30.1, 0], ["mainpipe", -25, -30.1, 0], ["mainbend", -33.4, -30.1, 180],
      ["mainbridge", 15.5, -1.5, 0], ["mainpipe", 17.4, -21.7, 90], ["mainshort", 17.4, -30.1, 0]]) t.add(id, e, n, y, 0).with = "mains";
    for (const [e, y] of [[-33.4, 0], [17.4, 180]]) for (const [id, n] of [["mainarch", -37.65], ["maintap", -49], ["mainshort", -57.6], ["maintap", -66.2], ["mainshort", -74.8], [y ? "maintap" : "maintapend", -83.4]]) t.add(id, e, n, /tap/.test(id) ? y : 0, 0).with = "mains";
    t.add("scalehouse", -20, -18, 0, 0); t.add("store", 72, -18, 0, 0); t.add("mess", -62, -17, 0, 0); t.add("fuelstand", -92, -16, 0, 0); t.add("arcade", 32, -14, 0, 0);
    for (const [e, y] of [[-26, 178], [-2, 182], [22, 179]]) t.add("rowhouse", e, 72, y, 0);
    for (const [e, y] of [[-32, 181], [-8, 178], [16, 182]]) t.add("rowhouse", e, 91, y, 0);
    t.add("pad", 122, 40, 0, 0); t.add("commast", -112, 24, 0, 0); t.add("silo", 84, 58, 0, 0); t.add("glasshouse", 45, 78, 0, 0); t.add("beds", 46.5, 93, 0, 0);
    t.keepDoors();
    for (const [e, n, y] of [[-84, 82, 330], [-60, 66, 330], [-62, 90, 330], [70, 88, 20], [48, 66, 20], [76, 74, 20], [-118, 10, 270], [-104, 9, 270], [-116, -14, 270], [118, 10, 100], [106, 12, 90], [118, -18, 100], [-30, 9.6, 180], [38, 9.6, 180], [-9, 9.6, 180], [20, 9.6, 180], [-44, -26, 200]]) t.set("banner", e, n, y);
    for (const [id, e, n, y] of [["skip", -58, 26, 90], ["loader", -60, 40, 200], ["orepile", -98, 44, 0], ["orepile", -86, 46, 30], ["orepile", -74, 45, 0], ["cart", -62, 14, 90], ["crates", -100, 24, 0], ["trailer", -70, 58, 0], ["trailer", -82, 58, 0], ["block3", -90, 9.6, 0], ["guard", -66, 9, 180], ["crates", -56, 50, 0], ["drumrack", -94, 60, 0], ["tank", -110, 44, 90], ["tank", -110, 50, 90], ["spoil", -116, 60, 0],
      ["block3", -36, 14, 0], ["crates", -36, 40, 90], ["enginestand", -34, 24, 90], ["block3", -36, 32, 90], ["crates", -14, 13, 0], ["guard", -20, 9, 180], ["guard", 30, 9, 180], ["block3", 10, 9.4, 0], ["crates", 44, 20, 0], ["freight", 46, 36, 0], ["enginestand", 46, 44, 0], ["coils", 24, 48, 90], ["beams", -20, 48, 90],
      ["tank", 104, 26, 0], ["tank", 104, 40, 0], ["crates", 68, 26, 0], ["enginestand", 70, 42, 30], ["block3", 66, 10, 0], ["guard", 84, 10, 180], ["skip", 98, 14, 0], ["shelter", 122, 60, 180], ["crates", 106, 54, 0], ["freight", 102, 62, 90], ["block3", 104, 20, 90], ["scrap", 70, 70, 0],
      ["planter", -44, -10, 0], ["seat", -52, -8.6, 180], ["seat", -72, -8.6, 180], ["planter", -78, -10, 0], ["stalltools", 46, -11, 180], ["seat", 24, -9, 180], ["planter", 40, -9.4, 0], ["seat", 32, -21, 0], ["planter", 22, -20, 0], ["tree", 44, -20, 0], ["tree", 18, -22, 0], ["crates", 54, -14, 90], ["trailer", 92, -18, 0], ["freight", 98, -20, 0], ["crates", 88, -8.8, 0], ["shelter", 112, -14, 270], ["block3", 58, -9.4, 0], ["skip", 86, -24, 0],
      ["block3", -36, -9, 0], ["block3", -2, -9, 0], ["crates", -4, -20, 0], ["skip", -40, -20, 90], ["crates", -100, -8.6, 0], ["block3", -108, -20, 90], ["tank", -78, -22, 90],
      ["tank", 2.4, -50, 90], ["crates", 13, -68, 0], ["enginestand", -6, -44, 20], ["skip", -4, -56, 90], ["shed", -8, -74, 90], ["crates", -12, -52, 0], ["cart", 0, -88, 90], ["block3", -2, -66, 0], ["block3", 12, -92, 0], ["pipes", 0, -103, 0], ["enginestand", 104, -46, 0], ["crates", 110, -44, 0], ["skip", 112, -76, 90],
      ["planter", -36, 82, 0], ["seat", -4, 79.6, 0], ["seat", 14, 83.4, 180], ["seat", -26, 83.6, 180], ["tree", 34, 80, 0], ["tree", -44, 84, 0], ["shed", 36, 96, 180], ["tank", -48, 92, 90], ["seat", -38, 62, 0], ["planter", -14, 62, 0], ["planter", 10, 62, 0], ["seat", 36, 61, 0], ["stall", 38, 68, 270], ["tree", 8, 101, 0], ["tree", -20, 101, 0], ["battery", 66, 96, 0]]) t.set(id, e, n, y, { road: 0.2 });
    for (const [e, n] of [[-58, 12], [-100, 34], [-30, 50], [34, 50], [44, 12], [72, 46], [100, 48], [-104, -24], [-56, -30], [14, -30], [60, -30], [102, -26], [-20, -66], [22, -74], [-2, 62]]) t.set("flood", e, n, 0);
    t.floors([-120, 6, -52, 68], [-40, 6, 50, 50], [62, 6, 108, 74], [106, 26, 140, 66], [-104, -32, 100, -6], [-20, -100, 20, -40], [-46, 60, 64, 66]);
    t.lamps(28);
    for (const [e, n, y] of [[-126, 40, 90], [-128, -50, 90], [146, 30, 90], [120, -60, 90], [-60, -100, 0], [60, -100, 0], [-80, 106, 0], [90, 100, 0], [116, 88, 40]]) t.set("verge", e, n, y, { must: false });
    t.wild([[["boulders", "crag", "boulders"], 5, 20], [["cragtall"], 8, 5], [["brush", "tree", "brush"], 1.8, 30], [["brush"], 1.6, 44]], { reach: 175, edge: 0.4, where: (e, n) => !t.onAnyPad(e, n, -2) });
    t.map(t.ground);
    t.marks.push({ id: "capture", ...spot(t.the("pumphall", "capture")) });
    t.mark("counter", t.the("store", "stock.0"));
    t.garrison([["guard", -72, 74, 330], ["guard", 64, 80, 20], ["guard", -112, 8, 270], ["guard", 112, 8, 100], ["gunner", ...post(t, "pumphall", "post.0", 0, 180)], ["gunner", ...post(t, "pumphall", "post.1", 0, 180)], ["guard", 14, 27, 90, 0.08], ["guard", -16, 24, 270, 0.08], ["guard", 6, 13, 180, 0.08], ["gunner", ...post(t, "store", "post.1", 0, 0)]]);
    t.staff({ pumphall: ["millwright", "analyst", "fitter"], saltshed: ["loader"], headertank: ["tech"], store: ["porter", "sorter"], scalehouse: ["planner"], mess: ["steward", "medic"], rowhouse: ["steward", "trader", "botanist"], glasshouse: ["botanist"], arcade: ["trader"], fuelstand: ["fitter"] }, H, 15);
    t.walks([["sampler", [[-24, -40], [-24, -58], [-24, -78]]], ["botanist", [[-104, -36], [-84, -36], [-60, -36]]], ["millwright", [[8, -42], [8, -58], [8, -76]]], ["tech", [[24, -36], [52, -36], [84, -36]]], ["courier", [[-30, 81.5], [-10, 81.5], [20, 81.5]]], ["loader", [[-62, 20], [-64, 32], [-62, 46]]], ["stevedore", [[57, -22], [58, -31], [66, -32]]],
      ["fitter", [[-24, 52.5], [-10, 50], [10, 50]]], ["trader", [[-44, -8], [-30, -8], [-6, -8]]], ["medic", [[24, -23.4], [35, -23.6], [43, -24]]], ["rigger", [[74, 22], [86, 20], [97, 20]]], ["runner", [[-34, 59.8], [-20, 60], [-6, 59.8]]], ["handler", [[110, 30], [110, 40], [110, 48]]], ["custodian", [[106, -30], [106, -20], [106, -10]]], ["steward", [[-72, -26], [-64, -26], [-56, -27]]]], H);
    t.nodes.push({ def: "node.sulfur", east: 122, north: -86, grade: 2 }, { def: "node.sulfur", east: -124, north: -78, grade: 3 }, { def: "node.silica", east: -100, north: 88, grade: 2 }, { def: "node.silica", east: 132, north: 84, grade: 2 }, { def: "node.ore.copper", east: -20, north: 116, grade: 3 }, { def: "node.crystal", east: 40, north: -112, grade: 3 });
    return t;
  },

  // ---- Scoria: a camp among black fins, where a crew changes a wheel under a periscope ----------------------
  L7() {
    const t = new Place("L7", 7);
    t.pad(-38, -30, 42, 32, 0);
    t.road(2.5, [[-30, 0, 0], [-30, 21, 0], [-4, 23, 0], [15, 22, 0], [17, 0, 0]], 0);       // the trail to the periscope, clear of the jacks
    t.road(2.5, [[-4, 0, 0], [-4, -23, 0], [32, -23, 0], [33, 0, 0]], 0);                    // round behind the tent
    t.add("repairtent", 6, -13, 90, 0); t.add("tentgantry", 6, -13, 90, 0); t.add("periscope", -19, 14, 180, 0); t.add("jackrig", -15, -15.5, 90, 0); t.add("truckstand", 21, -11, 0, 0);
    t.add("bunktent", 7, 13, 80, 0); t.add("bunktent", -11, 13.6, 10, 0); t.add("workcanopy", -27, -14, 90, 0); t.add("battery", 28, 9, 200, 0); t.add("campfire", 9, 6.8, 0, 0);
    // the fins: one row hides the jacks from the road, the rest stand round the camp
    for (const [id, e, n, y] of [["basalt1", -15, -8.6, 4], ["basalt1", -21, 27.5, 185], ["basalt2", -14, 32, 172], ["basalt1", 6, 29.4, 184], ["basalt2", 24, 22, 220], ["basalt1", 32, 18, 236], ["basalt2", -36, 12, 270], ["basalt1", -37, -14, 275], ["basalt2", -22, -25, 350], ["basalt1", -9, -29, 4], ["basalt2", 14, -29, 8], ["basalt1", 38, -16, 85], ["basalt2", 41, -27, 60], ["basalt1", 20, 32, 178],
      ["basalt1", -52, 28, 230], ["basalt2", -60, -14, 270], ["basalt1", 49, 40, 205], ["basalt2", 62, -6, 90], ["basalt1", 30, -46, 20], ["basalt2", -30, -48, 340], ["basalt1", -26, 49, 200]]) { t.add(id, e, n, y, t.ground(e, n) - 0.15).with = "fins"; }
    t.join.push(["basalt1", "basalt2"], ["repairtent", "tentgantry"]);
    t.keepDoors();
    for (const [e, n, y] of [[-40, 7, 270], [-40, -6, 270], [-27, 5, 270], [38, 12, 60], [44, 4, 60], [36, -4, 90], [-10.6, 36, 0], [-0.6, 35, 0], [-7.4, 20, 0]]) t.set("banner", e, n, y);
    for (const [id, e, n, y] of [["tyres", -22.6, -17.6, 20], ["tyres", -8.6, -20, 90], ["crates", -8.4, -15, 0], ["enginestand", -13, -20, 10], ["crates", 13, -18.6, 0], ["crates", 26, -19.4, 0], ["block3", 12, -5, 0], ["block3", 0.6, -5.4, 0], ["skip", -23, 7.4, 0], ["block3", -13, 5, 0], ["crates", -25, 11, 0], ["crates", -14, 18, 0],
      ["seat", 2, 7.6, 90], ["crates", 13.4, 10, 0], ["crates", -2, 17.6, 0], ["crates", 23, 6.4, 0], ["block3", 24, 14, 60], ["coils", -34, -5.4, 0], ["scrap", -31, -23, 0], ["block3", -26, -5.6, 0], ["lathebed", -32, -9.6, 0]]) t.set(id, e, n, y, { road: 0.2 });
    for (const [e, n] of [[-6, 6], [-20, -20], [14, 16], [27, -4.8]]) t.set("flood", e, n, 0);
    for (const [e, n, y] of [[-48, 14, 90], [50, 24, 60], [50, -22, 90], [-44, -26, 90], [14, 42, 0]]) t.set("verge", e, n, y, { must: false });
    t.wild([[["boulders"], 3.4, 34], [["brush", "brush", "tree"], 1.6, 40], [["brush"], 1.2, 40]], { reach: 85, where: (e, n) => true });
    t.map(t.ground);
    t.marks.push({ id: "capture", ...spot(t.the("repairtent", "capture")) });
    t.mark("counter", t.the("truckstand", "stock.0"));
    t.garrison([["guard", -34, 5, 270], ["guard", 36, 6, 60], ["guard", -2, 26, 0], ["guard", 1.4, -8, 270], ["gunner", -22, -11.4, 270], ["gunner", 26, 18, 30]]);
    t.staff({ repairtent: ["fitter"], jackrig: ["millwright"], periscope: ["surveyor"], workcanopy: ["tech"], campfire: ["medic"], bunktent: ["steward"] }, H, 6);
    t.walks([["handler", [[15.6, -5.4], [15.4, -11], [15.4, -17]]], ["surveyor", [[-30, 6], [-30, 17], [-24, 20]]], ["runner", [[-4, -8], [-4, -22.8], [4, -23]]], ["trader", [[17, 6], [16.4, 14], [10, 21]]]], H);
    t.nodes.push({ def: "node.sulfur", east: -56, north: -30, grade: 2 }, { def: "node.sulfur", east: 50, north: -40, grade: 2 }, { def: "node.crystal", east: 40, north: 48, grade: 3 }, { def: "node.ore.iron", east: -44, north: 44, grade: 2 });
    return t;
  },

  // ---- Cuttings: a stone saw on the mountain, a lookout over it, the cut blocks as walls --------------------
  L8() {
    const t = new Place("L8", 18);
    t.pad(-44, -30, 48, 32, 0);
    t.road(2.5, [[-32, 0, 0], [-34, 26, 0], [29, 26, 0], [28, 0, 0]], 0);                     // behind the saw
    t.road(2.5, [[-32, 0, 0], [-31, -22, 0], [-3, -22, 0], [27, -23, 0]], 0);                  // behind the slabs, from the Auger trail to the Anvil track
    t.add("stonesaw", -12.4, 13, 180, 0); t.add("lookout", 13.4, 16.6, 90, 0); t.add("repairtent", 9, -12.4, 90, 0); t.add("tentbridge", 9, -12.4, 90, 0); t.add("truckstand", 39, 13, 180, 0);
    t.add("bunktent", -27.6, 14, 0, 0); t.add("bunktent", -38, 13, 350, 0); t.add("workcanopy", 38, -12.4, 0, 0); t.add("battery", -26, 29.6, 180, 0); t.add("campfire", -38, 4.6, 20, 0);
    for (const [e, n] of [[-20, 8], [-8, 8]]) t.add("flintfloor", e, n, 0, 0);
    t.keepDoors();
    for (const [e, n, y] of [[-42, -18, 235], [-46, -2, 250], [-28, -5.4, 235], [48, 4, 90], [47, -10, 90], [23, 5, 90], [-14, -31, 180], [-22, -26, 180], [-7.4, -17, 180], [33, -20, 150], [38, -25, 150], [47, -28, 150]]) t.set("banner", e, n, y);
    for (const [id, e, n, y] of [["slabstack", -11.6, -12, 0], ["slabstack", -23.6, -11, 0], ["slabblocks", -17.4, -18.4, 0], ["slabblocks", -17.4, -5.6, 0], ["slabblocks", -2, 6, 90], ["slabblocks", -24, 5.6, 0], ["slabblocks", 3, 6, 0], ["slabblocks", 21, -7, 90], ["slabblocks", 20, -17, 0], ["slabblocks", 2, -25.6, 0], ["slabblocks", 14, -26.4, 4], ["slabblocks", -20, -25.6, 0], ["slabblocks", 22, 9.6, 90], ["slabblocks", 10, 29, 0], ["slabblocks", -6, 29.4, 0], ["slabblocks", -38, -12, 50],
      ["crates", 17, -5.8, 0], ["enginestand", 13.6, -19, 0], ["crates", 4, -19, 0], ["tyres", 33, -16, 0], ["tyres", 44, -12, 90], ["crates", 42.6, -7, 0], ["tank", 48, 18, 0], ["crates", 40, 22, 0], ["skip", 8, 8, 0], ["block3", 16, 5.2, 0], ["block3", 10, -5.4, 0], ["block3", 0.4, -16, 90], ["seat", -42, 1.6, 40], ["crates", -30, 21.6, 0], ["crates", -22.6, 20, 0], ["cart", -4, 19.6, 0], ["skip", -4, 23, 0], ["digger", 38, 28, 250], ["pipes", -8, 32, 0], ["coils", 20, 29, 0], ["block3", -34, -8, 40]]) t.set(id, e, n, y, { road: 0.2 });
    for (const [e, n] of [[-1, 10], [-27.6, -18], [21, 21], [31, -8]]) t.set("flood", e, n, 0);
    for (const [e, n, y] of [[-10, 46, 182], [14, 47, 176], [38, 44, 192], [-36, 42, 168]]) { t.add("bluff", e, n, y, t.ground(e, n) - 0.4).with = "bluff"; }
    for (const [e, n, y] of [[-52, 10, 90], [56, 10, 90], [58, -22, 90], [10, -38, 0]]) t.set("verge", e, n, y, { must: false });
    t.join.push(["bluff", "bluff"], ["repairtent", "tentbridge"], ["lookout", "tentbridge"]);
    t.wild([[["boulders", "crag"], 4.4, 22], [["tree", "brush", "tree"], 1.8, 40], [["brush"], 1.2, 44]], { reach: 85, where: (e, n) => (!t.onAnyPad(e, n, -1) || Math.abs(n) > 26) && Math.hypot(e - 28, n + 35) > 9 });
    t.map(t.ground);
    t.marks.push({ id: "capture", ...spot(t.the("repairtent", "capture")) });
    t.mark("counter", t.the("truckstand", "stock.0"));
    t.garrison([["guard", -38, -8, 235], ["guard", 42, 3, 90], ["guard", -7, -26, 190], ["guard", 1, -10, 270], ["gunner", ...post(t, "lookout", "post.0", 0, 90)], ["gunner", 34, -18, 150]]);
    t.staff({ stonesaw: ["quarryman", "breaker"], repairtent: ["fitter"], lookout: ["surveyor"], workcanopy: ["tech"], campfire: ["medic"] }, H, 6);
    t.walks([["quarryman", [[-10, -6], [-4.8, -8], [-4.8, -18]]], ["handler", [[32, 5], [30.4, 13], [30.4, 21]]], ["breaker", [[-10, 26], [6, 26], [20, 26]]], ["steward", [[-31, -8], [-31, -16], [-26, -22]]]], H);
    t.nodes.push({ def: "node.silica", east: -50, north: 34, grade: 3 }, { def: "node.silica", east: 56, north: 34, grade: 2 }, { def: "node.crystal", east: 30, north: -46, grade: 3 }, { def: "node.ore.copper", east: -44, north: -42, grade: 2 });
    return t;
  },
};
const spot = (q) => ({ east: r2(q.east), north: r2(q.north), height: r2(q.height) }), r2 = (v) => Math.round(v * 100) / 100 + 0;
/** Where a piece has a post: the i-th of its kind. */
function post(t, id, name, i, yaw) { const q = t.the(id, name, i); return [q.east, q.north, yaw ?? (((q.yaw % 360) + 360) % 360), q.height]; }

const id = process.argv[2], CAPITAL = 3400;
if (id === "L0") {                                      // L0.py calls this last of all
  const town = new Capital();
  if (town.put.some((p) => /[.](shoulder|rim)/.test(p.id))) { console.error("L0 has its edges: run L0.py, which lays it out afresh"); process.exit(1); }
  town.edges(CAPITAL + 300);                              // the kerbs it replaces go after it
  town.kerbs();
  console.log(`L0: ${town.put.length} pieces`);
  town.save();
  process.exit(town.put.length > CAPITAL ? 1 : 0);
}
if (!PLACES[id]) { console.error(`usage: league.mjs ${Object.keys(PLACES).join("|")}`); process.exit(1); }
const place = PLACES[id](), MOST = { L1: 900, L2: 900, L3: 900, L4: 900, L5: 350, L6: 350, L7: 220, L8: 220, L9: 300, L10: 300 };
place.edges(MOST[id]);
if (arg('look')) { const [e0, n0, w, h] = arg('look').split(',').map(Number); for (let n = n0 + h; n > n0; n -= 0.5) console.log(String(n).padStart(6), Array.from({ length: w * 2 }, (_, i) => { const c = place.m.at(e0 + i / 2, n); return place.m.no[c] === 1 ? '#' : (Math.floor(place.m.g[c] + 0.2) + 100).toString(36).at(-1); }).join('')); process.exit(0); }
process.exit(place.finish("art/tools/sites/league.mjs", place.from ?? [0, 6], arg("force")));
