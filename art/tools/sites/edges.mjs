/**
 * Where a place's slabs end. The generator rounds the network's roads by up to eight metres from the straight
 * `links` of layouts.json, and slabs lie on a grid: strips of bare ground are left between the two. This lays
 * gravel shoulders with a kerb along the roads, lanes on the footways, patches in the corners, and a rim towards
 * open ground. All of it is flat. It comes last of all, so that nothing else moves.
 *
 * In a layout:   edges(town, { most: 900 })   before town.finish(); town.read(<ground>) comes first
 * On a file:     node art/tools/sites/edges.mjs L0 --ground=<out of heights.mjs>.h --most=3400
 *                (for a place another tool writes; it must not have edges yet)
 *                --look says how much bare edge there is, and where, and changes nothing
 *
 * A kit needs an entry in KITS and the pieces it names. A piece's x runs along the road, z away from it, and its
 * origin lies on the edge of the road or slab; it is flat enough to drive over (a solid whose top is at 2 cm).
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { Town, along, out, turn } from "./town.mjs";

export const KITS = {
  league: {
    houses: true,                                                            // mind their floors
    slabs: { yardbig: [12, 12], yard: [6, 6], yardhalf: [3, 3], yardlong: [6, 3], yardstrip: [12, 3], yardwide: [12, 6], paving: [6, 6], flintfloor: [6, 6], path: [2, 2] },   // half their width and depth
    round: { pad: 12.6 },                                                    // radius
    footways: ["path"],                                                      // slabs that get no rim
    merge: [["yard", "yardwide", 12, 2], ["yardhalf", "yardstrip", 6, 4], ["yardhalf", "yardlong", 6, 2]],   // so many of one, so far apart, are one of the other
    shoulders: [["shoulderlong", 24, 7.5], ["shoulder", 12, 7.5], ["shoulderhalf", 6, 7.5], ["shoulderslim", 6, 2.5]],   // width, depth: the longest first
    lanes: [["lanelong", 24], ["lane", 12], ["lanehalf", 6]],                // 7 m across
    patches: [["patch", 2.6, 0.45], ["patchsmall", 1.5, 0.5]],               // radius, how much of it must be bare
    rims: [["rimlong", 4], ["rim", 2], ["rimhalf", 1]],                      // times six metres
    kerb: "kerb",                                                            // goes where a shoulder brings its own
  },
  assembly: {
    slabs: { yard: [8, 8], yard_half: [8, 4] },
    round: { pad: 11 },
    shoulders: [["verge_long", 24, 6], ["verge", 12, 6], ["verge_half", 6, 6], ["verge_slim", 6, 2.5]],
    patches: [["verge_patch", 2.6, 0.45]],
  },
  compact: {
    houses: true,                                                            // mind their floors
    slabs: { yard: [8, 8], paving: [8, 8], paving_small: [4, 4], freightyard: [11.5, 11.5] },
    round: { pad: 12.6 },
    shoulders: [["shoulderlong", 24, 7.5], ["shoulder", 12, 7.5], ["shoulderhalf", 6, 7.5], ["shoulderslim", 6, 2.5]],
    lanes: [["lanelong", 24], ["lane", 12], ["lanehalf", 6]],
    patches: [["patch", 2.6, 0.45], ["patchsmall", 1.5, 0.5]],
    rims: [["rimlong", 4], ["rim", 2], ["rimhalf", 1]],
  },
  common: {                                                                  // the field kit's aprons (tools/bpy/frontier_field_edges.py): on: "snow", "red" or neither
    houses: true,
    drop: 0.5,                                                               // the ground may lie this much lower than the slab: the rims fall away to it
    slabs: { apron: [8, 8] },
    shoulders: [],
    rims: [["deck_edgelong", 4], ["deck_edge", 2], ["deck_edgehalf", 1]],
  },
};
const laidOn = (kit, on) => on ? { ...kit, ...Object.fromEntries(["shoulders", "lanes", "patches", "rims"].map((k) => [k, (kit[k] ?? []).map(([id, ...q]) => [`${id}_${on}`, ...q])])) } : kit;
const last = (id) => id.split(".").at(-1), S = 0.5, OPEN = 0, SLAB = 1, ROAD = 2, DONE = 3;

/** Metres from a point to the line a-b. */
export function seg(e, n, a, b) { const x = b[0] - a[0], z = b[1] - a[1], t = Math.max(0, Math.min(1, ((e - a[0]) * x + (n - a[1]) * z) / (x * x + z * z || 1))); return Math.hypot(e - a[0] - x * t, n - a[1] - z * t); }

/** Lay a place out by the roads as they run (after network() and read()); the plan's own line stays a way, by which layout.py drives. */
export function byTrueRoads(t) {
  for (const l of t.lines) {
    const w = l.to && (t.ways ?? []).find((w) => w.id === `${t.id}-${l.to}` || w.id === `${l.to}-${t.id}`);
    if (w) { t.ways.push({ width: l.width, points: l.points }); l.points = w.points.filter(([e, n]) => Math.hypot(e, n) < 215); }
  }
}

/** Small slabs in a row are one long one. */
function pairs(t, kit) {
  const gone = new Set(), key = (e, n, h) => `${e.toFixed(1)}|${n.toFixed(1)}|${h}`;
  for (const [from, id, step, k] of kit.merge ?? []) {
    const small = t.put.filter((p) => p.id === t.full(from)), by = new Map(small.map((p) => [key(p.east, p.north, p.height), p]));
    for (const p of small) for (const [e, n, yaw] of [[step, 0, 0], [0, step, 90]]) {
      const row = Array.from({ length: k }, (_, i) => by.get(key(p.east + e * i, p.north + n * i, p.height)));
      if (row.some((q) => !q || gone.has(q))) continue;
      row.forEach((q) => gone.add(q));
      t.add(id, p.east + e * (k - 1) / 2, p.north + n * (k - 1) / 2, yaw, p.height);
    }
  }
  t.put = t.put.filter((p) => !gone.has(p));
  t._boxes = null;
}

/** The ground in cells of half a metre: open, a slab, a road. */
function field(t, kit) {
  const R = t.r - 10, N = 2 * R / S, g = new Uint8Array(N * N), floors = [];
  const at = (e, n) => { const i = Math.floor((e + R) / S), j = Math.floor((n + R) / S); return i < 0 || j < 0 || i >= N || j >= N ? -1 : j * N + i; };
  const box = (e, n, yaw, x0, x1, z0, z1, f) => { for (let x = x0 + S / 4; x < x1; x += S / 2) for (let z = z0 + S / 4; z < z1; z += S / 2) { const [a, b] = turn(yaw, x, z), c = at(e + a, n + b); if (c >= 0) f(c); } };
  const disc = (e, n, r, f) => { for (let a = -r; a <= r; a += S) for (let b = -r; b <= r; b += S) if (Math.hypot(a, b) <= r) f(at(e + a, n + b)); };
  for (const l of t.lines) if (l.width > 5) for (let c = 0, j = 0; j < N; j++) for (let i = 0; i < N; i++, c++) if (!g[c] && l.points.slice(1).some((b, k) => seg(-R + (i + 0.5) * S, -R + (j + 0.5) * S, l.points[k], b) < l.width / 2)) g[c] = ROAD;
  for (const p of t.put) {
    const h = p.id.startsWith(`struct.${t.kit}.`) && kit.slabs[last(p.id)], r = kit.round?.[last(p.id)];
    if (h) { floors.push([p, h]); box(p.east, p.north, p.yaw, -h[0], h[0], -h[1], h[1], (c) => { g[c] = SLAB; }); }
    else if (r) for (let a = -13; a < 13; a += S) for (let b = -13; b < 13; b += S) if (Math.hypot(a, b) < r) { const c = at(p.east + a, p.north + b); if (c >= 0) g[c] = SLAB; }
  }
  // under a roof nothing grows and nothing is rolled: what stands on a floor of its own keeps its ground
  if (kit.houses) for (const { p, s } of t.boxes()) if (!t.isFloor(p) && !kit.slabs[last(p.id)] && Math.max(...s.map((q) => q.c[1] + q.h[1])) > p.height + 2) for (const q of s) if (Math.min(q.h[0], q.h[2]) > 1.2 && q.c[1] - q.h[1] < p.height + 0.3 && q.c[1] + q.h[1] > p.height - 0.1) {
    const yaw = Math.atan2(q.ax[2][0], q.ax[2][2]) * 180 / Math.PI;
    box(q.c[0], q.c[2], yaw, -q.h[0], q.h[0], -q.h[2], q.h[2], (c) => { if (g[c] === OPEN) g[c] = DONE; });
  }
  for (const q of t.hold ?? []) box(q.east, q.north, 0, -3, 3, -3, 3, (c) => { if (g[c] === OPEN) g[c] = DONE; });
  return { R, N, g, at, box, disc, floors };
}

/** Along one edge of a road, a point a metre: is there bare ground and then a slab? */
function along_(t, { R, g, at }, l, side, deep) {
  const way = along(l.points, 1).filter(([e, n]) => Math.max(Math.abs(e), Math.abs(n)) < R - 12);
  const edge = way.map(([e, n, , yaw]) => { const [a, b] = turn(yaw, side * l.width / 2, 0); return [e + a, n + b, yaw + side * 90]; });
  const need = edge.map(([e, n, yaw]) => { let bare = 0, slab = false; for (let z = 0.25; z < deep; z += S) { const [a, b] = turn(yaw, 0, z), c = at(e + a, n + b); if (c < 0 || g[c] === ROAD) break; if (g[c] === SLAB) { slab = true; break; } if (g[c] === OPEN) bare++; } return slab && bare > 0 ? bare * S : 0; });
  return [edge, need];
}

/** The bare strips there are: metres of road edge, the widest first, as [width, east, north]. */
export function bare(t, { deep = 9 } = {}) {
  const f = field(t, KITS[t.kit]);
  return t.lines.filter((l) => l.width > 5).flatMap((l) => [1, -1].flatMap((side) => { const [edge, need] = along_(t, f, l, side, deep); return edge.map((q, i) => [need[i], q[0], q[1]]).filter((q) => q[0] > 0.5); })).sort((a, b) => b[0] - a[0]);
}

/**
 * Lays them. most: pieces the place may have; the longest rims come first. rims: also towards open ground.
 * deep: how far from a road's edge a slab may begin and still be reached. rounded: the place was laid out by the
 * straight links; the edges go by the roads as they run, the rest of the layout keeps its lines. on: what they lie
 * on, for a kit that has them apart: "snow" lays <id>_snow. patches: false where lawns and beds lie between the slabs.
 */
export function edges(t, { most, rims = true, deep = 9, rounded = false, on = "", patches = true } = {}) {
  if (rounded) {
    const { lines, ways } = t;
    t.lines = lines.map((l) => ({ ...l })); t.ways = [...(ways ?? [])];
    byTrueRoads(t);
    edges(t, { most, rims, deep, on, patches });
    return Object.assign(t, { lines, ways });
  }
  const kit = laidOn(KITS[t.kit], on), before = new Set(t.put);
  for (const [id] of [...kit.shoulders, ...(kit.lanes ?? []), ...(kit.patches ?? []), ...(kit.rims ?? [])]) t.floor?.add(id);
  pairs(t, kit);
  const f = field(t, kit), { R, N, g, at, box, floors } = f;
  const level = (e, n, yaw, x0, x1, z0, z1, h, drop = 0.12) => [[x0, z0], [x1, z0], [x0, z1], [x1, z1], [(x0 + x1) / 2, (z0 + z1) / 2]].every(([x, z]) => { const [a, b] = turn(yaw, x, z); const d = t.ground(e + a, n + b) - h; return d < 0.12 && d > -drop; });
  const laid = [];
  const lay = (id, e, n, yaw, h) => laid.push(t.add(id, e, n, yaw, h));
  let k = 0;
  const put = (id, e, n, yaw, h) => lay(id, e, n, yaw, h + 0.004 * (k++ % 3));       // where two lie over each other they do not fight
  // along the roads
  for (const l of t.lines) {
    if (l.width <= 5) {
      const way = along(l.points, 1).filter(([e, n]) => Math.max(Math.abs(e), Math.abs(n)) < R - 12);
      const open = way.map(([e, n, , yaw]) => { let bare = 0, slab = [0, 0]; for (let x = -8; x <= 8; x += S) { const [a, b] = turn(yaw, x, 0), c = at(e + a, n + b); if (g[c] === OPEN && Math.abs(x) < 3.5) bare++; if (g[c] === SLAB) slab[+(x > 0)]++; } return bare >= 4 && slab[0] && slab[1]; });
      for (let i = 0; i < way.length; i++) if (open[i]) for (const [id, w] of kit.lanes ?? []) {
        const part = open.slice(i, i + w + 1), b = way[Math.min(way.length - 1, i + w)], a = way[i], d = Math.hypot(b[0] - a[0], b[1] - a[1]);
        if (part.filter(Boolean).length < w * 0.7 || d < w * 0.8) continue;
        const yaw = Math.atan2(b[0] - a[0], b[1] - a[1]) * 180 / Math.PI + 90, e = (a[0] + b[0]) / 2, n = (a[1] + b[1]) / 2, mid = way[Math.min(way.length - 1, i + w / 2)], h = t.top(e, n);
        if (Math.hypot(mid[0] - e, mid[1] - n) > 0.7 || !level(e, n, yaw, -w / 2, w / 2, -3, 3, h)) continue;
        let road = 0; box(e, n, yaw, -w / 2, w / 2, -3.2, 3.2, (c) => { if (g[c] === ROAD) road++; });
        if (road > w * 6.4 * 16 * 0.02) continue;
        put(id, e, n, yaw, h); box(e, n, yaw, -w / 2, w / 2, -3.5, 3.5, (c) => { if (g[c] === OPEN) g[c] = DONE; });
        i += w - 1; break;
      }
      continue;
    }
    for (const side of [1, -1]) {
      const [edge, need] = along_(t, f, l, side, deep);
      for (let i = 0; i < edge.length; i++) if (need[i]) {
        for (const [id, w, d] of kit.shoulders) {
          const a = edge[i], j = edge.findIndex((q, m) => m > i && Math.hypot(q[0] - a[0], q[1] - a[1]) >= w - 0.5);
          if (j < 0) continue;
          const b = edge[j]; if (need.slice(i, j + 1).filter(Boolean).length < (j - i + 1) * (w > 12 ? 0.8 : 0.5)) continue;
          const L = Math.hypot(b[0] - a[0], b[1] - a[1]), u = [(b[0] - a[0]) / L, (b[1] - a[1]) / L], e = a[0] + u[0] * w / 2, n = a[1] + u[1] * w / 2, yaw = Math.atan2(u[0], u[1]) * 180 / Math.PI + side * 90;
          const bow = Math.max(...edge.slice(i, j + 1).map((q) => Math.abs((q[0] - a[0]) * u[1] - (q[1] - a[1]) * u[0]))), h = t.top(...[e, n].map((v, m) => v + turn(yaw, 0, 1.5)[m]));
          if (bow > 0.45 || !level(e, n, yaw, -w / 2, w / 2, 0.3, d - 0.4, h)) continue;
          let road = 0, open = 0; box(e, n, yaw, -w / 2, w / 2, 0.5, d - 0.3, (c) => { if (g[c] === ROAD) road++; if (g[c] === OPEN) open++; });
          const all = w * (d - 0.8) * 16;
          if (road > all * 0.03 || open < all * 0.06) continue;
          put(id, e, n, yaw, h); box(e, n, yaw, -w / 2, w / 2, 0, d, (c) => { if (g[c] === OPEN) g[c] = DONE; });
          i = Math.max(i, j - 1); break;
        }
      }
    }
  }
  // corners that are left between them
  const near = (e, n, r, want) => { let m = 0, all = 0; f.disc(e, n, r, (c) => { all++; if (c >= 0 && want(g[c])) m++; }); return m / all; };
  if (patches) for (const [id, r, gain] of kit.patches ?? []) {
    const spots = [];
    for (let j = 24; j < N - 24; j += 2) for (let i = 24; i < N - 24; i += 2) {
      if (g[j * N + i] !== OPEN) continue;
      const e = -R + (i + 0.5) * S, n = -R + (j + 0.5) * S;
      if (!t.onAnyPad(e, n) || near(e, n, 6, (v) => v !== OPEN) < 0.6 || !level(e, n, 0, -r, r, -r, r, t.top(e, n))) continue;
      const open = near(e, n, r, (v) => v === OPEN);
      if (open >= gain && near(e, n, r, (v) => v === ROAD) < 0.04) spots.push([open, e, n]);
    }
    for (const [, e, n] of spots.sort((a, b) => b[0] - a[0])) {
      if (near(e, n, r, (v) => v === OPEN) < gain || t.put.length >= most) continue;
      lay(id, e, n, Math.floor(t.rnd() * 360), t.top(e, n));
      f.disc(e, n, r, (c) => { if (g[c] === OPEN) g[c] = DONE; });
    }
  }
  // towards open ground
  let short = 0;
  if (rims && kit.rims) {
    const runs = new Map();
    for (const [p, [w, d]] of floors) if (Math.round(p.yaw) % 90 === 0 && !kit.footways?.includes(last(p.id))) {
      const [x, z] = Math.round(p.yaw) % 180 ? [d, w] : [w, d];
      for (const [yaw, half, off] of [[0, x, z], [180, x, z], [90, z, x], [270, z, x]]) for (let a = -half + 3; a < half; a += 6) {
        const [oe, on] = turn(yaw, 0, off), [ae, an] = yaw % 180 ? [0, a] : [a, 0], e = p.east + oe + ae, n = p.north + on + an;
        let bad = 0; box(e, n, yaw, -3, 3, 0.2, 2, (c) => { if (g[c] !== OPEN) bad++; });
        if (bad > 12 || !level(e, n, yaw, -2.8, 2.8, 0.2, 1.8, p.height, kit.drop)) continue;
        const line = yaw % 180 ? e : n, key = `${yaw}|${line.toFixed(1)}|${p.height}`;
        (runs.get(key) ?? runs.set(key, []).get(key)).push(yaw % 180 ? n : e);
      }
    }
    const list = [];
    for (const [key, v] of runs) {
      const [yaw, line, h] = key.split("|").map(Number), s = [...new Set(v.map((q) => q.toFixed(1)))].map(Number).sort((a, b) => a - b);
      for (let i = 0; i < s.length;) {
        let j = i; while (j + 1 < s.length && s[j + 1] - s[j] < 6.1) j++;
        let m = j - i + 1;
        for (const [id, w] of kit.rims) while (m >= w) { const c = (s[i] + s[i + w - 1]) / 2; list.push([w, id, yaw % 180 ? line : c, yaw % 180 ? c : line, yaw, h]); i += w; m -= w; }
      }
    }
    for (const [, id, e, n, yaw, h] of list.sort((a, b) => b[0] - a[0])) if (t.put.length < most) lay(id, e, n, yaw, h); else short++;
  }
  // the kerb stones that were there go where a shoulder brings its own
  if (kit.kerb) {
    const half = Object.fromEntries(kit.shoulders.map(([id, w]) => [t.full(id), w / 2])), by = laid.filter((p) => half[p.id]);
    t.put = t.put.filter((p) => !before.has(p) || p.id !== t.full(kit.kerb) || !by.some((q) => { const [x, z] = turn(-q.yaw, p.east - q.east, p.north - q.north); return Math.abs(x) < half[q.id] && Math.abs(z) < 0.9 && Math.abs(p.height - q.height) < 0.1; }));
    t._boxes = null;
  }
  console.log(`edges: ${laid.length} pieces${short ? `, ${short} rims left out` : ""}`);
}

// ---- on a file --------------------------------------------------------------------------------------------

/** A place as its file has it, to look at or to lay edges on: only `put` is written back. */
class Standing extends Town {
  constructor(id, ground) {
    const file = path.join(out, `${id}.json`), text = fs.readFileSync(file, "utf8"), doc = JSON.parse(text), flat = (h) => ({ yaw: 0, ...h });
    const kit = doc.put.map((p) => p.id.split(".")[1]).find((k) => KITS[k]);
    if (!kit) throw new Error(`${id}: none of its pieces is of a kit with edges: ${Object.keys(KITS)}`);
    super(id, kit, { r: /0$/.test(id) && !/10$/.test(id) ? 400 : 200, seed: 40 });
    Object.assign(this, { file, text, level: doc.level.map(flat), put: doc.put.map(flat), hold: doc.nodes ?? [], lines: (doc.roads ?? []).map((l) => ({ width: l.width, points: l.points })) });
    const own = this.lines.length;
    this.network();
    this.read(ground);
    byTrueRoads(this);
    if (own && this.r === 400) this.lines.length = own;      // a capital brings the network's roads itself
  }
  save() {
    const row = ({ yaw, ...p }) => JSON.stringify(yaw ? { ...p, yaw } : p);
    fs.writeFileSync(this.file, this.text.replace(/"put": \[\n(\s*)[^]*?(\n\s*)\]/, (_, a, b) => `"put": [\n${this.put.map((p) => a + row(p)).join(",\n")}${b}]`));
  }
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}=`))?.split("=")[1], id = process.argv[2], look = process.argv.includes("--look"), most = Number(arg("most"));
  if (!id || id.startsWith("-") || !arg("ground") || (!look && !most)) { console.error("usage: edges.mjs <site> --ground=<out of heights.mjs>.h (--most=<pieces> | --look)"); process.exit(1); }
  const t = new Standing(id, arg("ground")), kit = KITS[t.kit], strips = bare(t);
  console.log(`${id}: ${t.put.length} pieces, ${strips.length} m of road edge with bare ground before a slab${strips.length ? `, the widest ${strips.slice(0, 5).map(([w, e, n]) => `${w} m at ${e.toFixed(0)},${n.toFixed(0)}`).join("; ")}` : ""}`);
  if (look) process.exit(0);
  if (t.put.some((p) => kit.shoulders.some(([s]) => t.full(s) === p.id))) { console.error(`${id} has its edges: let its own tool write it afresh first`); process.exit(1); }
  edges(t, { most: most + (kit.kerb ? 300 : 0) });          // the kerbs that go are counted before they do
  console.log(`${id}: ${t.put.length} pieces`);
  if (t.put.length > most) { console.error(`more than ${most}`); process.exit(1); }
  t.save();
}
