/**
 * What the nine crossings share (docs/FRONTIER.md): the bare start of a town of the field kit, what lines a
 * road, the people who hold it for nobody, and the end of the run. sites/<ID>.mjs is the plan of each.
 *
 * node art/tools/sites/heights.mjs X1 <out> && node art/tools/sites/X1.mjs --ground=<out>.h
 * A site changes the ground it stands on: write the file (--force), take the ground, run it again.
 */
import fs from "node:fs";
import { Town, along, turn } from "./town.mjs";

const args = Object.fromEntries(process.argv.slice(2).map((a) => a.replace(/^--/, "").split("=")).map(([k, v]) => [k, v ?? true]));
const r2 = (v) => Math.round(v * 100) / 100;
const FLOOR = /[.](apron|loadmarks|landing|bridge_still|bridge_still_west|bridge_still_east|deck_\w+|gallery_\w+|bridge\d+|truss\d+|end\d+|walk|walk_end|boardwalk_\w+|log_bridge|viaduct_low|viaduct_open|ice_cave|ropewalk|ropewalk_end|chalk_(face|step|end|rough)|bluff|gorge_\w+)$/;

export class Crossing extends Town {
  constructor(id, opts = {}) {
    super(id, "common", { r: 340, ...opts });
    this.above = opts.above;
    const file = args.ground && fs.readFileSync(args.ground);
    const h = file && new Float32Array(file.buffer.slice(file.byteOffset, file.byteOffset + file.byteLength));
    this.ground = h ? (e, n) => {
      const x = Math.max(0, Math.min(399.99, (e + 400) / 2)), z = Math.max(0, Math.min(399.99, (n + 400) / 2)), i = Math.floor(x), j = Math.floor(z), u = x - i, v = z - j, q = (a, b) => h[b * 401 + a];
      return (q(i, j) * (1 - u) + q(i + 1, j) * u) * (1 - v) + (q(i, j + 1) * (1 - u) + q(i + 1, j + 1) * u) * v;
    } : (e, n) => super.height(e, n);
    this.missed = [];
    const round = file && args.ground.replace(/[.]h$/, ".json");      // the roads as the generator runs them, up to eight metres off the plan's
    if (round && round !== args.ground && fs.existsSync(round)) this.ways = JSON.parse(fs.readFileSync(round)).Ways.map((w) => ({ ...w, points: w.points.filter(([e, n]) => Math.hypot(e, n) < 260) })).filter((w) => w.width > 5 && w.points.length > 1);
  }
  /** The network's roads, as they run where that is known. */
  network() {
    const all = super.network();
    for (const l of this.lines) {
      const w = l.to && (this.ways ?? []).find((w) => w.id === `${this.id}-${l.to}` || w.id === `${l.to}-${this.id}`);
      if (w) l.points = w.points.filter(([e, n]) => Math.hypot(e, n) < 170);
    }
    return all;
  }
  /** The roads of network(), each from the edge of the sheet to the middle: as they run, the ones to the east come the other way. */
  arms() { return this.lines.map(({ points: p }) => (Math.hypot(p[0][0], p[0][1]) < Math.hypot(p.at(-1)[0], p.at(-1)[1]) ? [...p].reverse() : p)); }
  /** A point of the plan's road, on the road as it runs: [east, north, yaw]. */
  onRoad(e, n, yaw) {
    let best = 9, at = [e, n, yaw];
    for (const w of this.ways ?? []) for (let i = 0; i + 1 < w.points.length; i++) {
      const [a, b] = [w.points[i], w.points[i + 1]], x = b[0] - a[0], z = b[1] - a[1], t = Math.max(0, Math.min(1, ((e - a[0]) * x + (n - a[1]) * z) / (x * x + z * z || 1))), d = Math.hypot(e - a[0] - x * t, n - a[1] - z * t);
      let to = Math.atan2(x, z) * 180 / Math.PI;
      if (Math.cos((to - yaw) * Math.PI / 180) < 0) to += 180;
      if (d < best) { best = d; at = [a[0] + x * t, a[1] + z * t, to]; }
    }
    return at;
  }
  /** above: what stands over the ground one walks on, like a high bridge. */
  isFloor(p) { return FLOOR.test(p.id) && !this.above?.test(p.id); }
  height(e, n) { return this.ground ? this.ground(e, n) : super.height(e, n); }
  /** A road of the network: the generator lays it, trucks come in by it. */
  net(width, points) { this.known(width, points); this.lines.at(-1).main = true; return points; }
  /** Puts it there, or up to 3 m beside it where it fits; what does not is told at the end. */
  want(id, e, n, yaw = 0, h, gap = 0.15, road = 0.3) {
    let p = null;
    for (const d of gap < 0 ? [0] : [0, 0.8, 1.6, 2.4, 3.2]) for (const a of d ? [0, 45, 90, 135, 180, 225, 270, 315] : [0]) { const [x, z] = turn(a, 0, d); p ??= this.tryAdd(id, e + x, n + z, yaw, h ?? this.height(e + x, n + z), gap, road); }
    if (!p) this.missed.push(`${id} at ${e} ${n}`);
    return p;
  }
  /** A row of pieces, `long` metres each, along points; `face` turns their fronts from the line's left. */
  row(id, long, points, face = -90, h) {
    for (let i = 0; i + 1 < points.length; i++) {
      const [a, b] = [points[i], points[i + 1]], d = Math.hypot(b[0] - a[0], b[1] - a[1]), n = Math.max(1, Math.round(d / long)), yaw = Math.atan2(b[0] - a[0], b[1] - a[1]) * 180 / Math.PI;
      for (let k = 0; k < n; k++) { const q = (k + 0.5) / n; this.want(id, a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q, yaw + face, h, -0.12); }
    }
  }
  /** Rock faces side by side from a to b, `long` metres each, that look to the `side` of it (1 right, -1 left); they may run into one another. */
  faces(ids, long, a, b, h, side) {
    const d = Math.hypot(b[0] - a[0], b[1] - a[1]), n = Math.ceil(d / long - 0.12), yaw = Math.atan2(b[0] - a[0], b[1] - a[1]) * 180 / Math.PI + 90 * side;
    for (let i = 0; i < n; i++) { const q = n < 2 ? 0.5 : (long / 2 + (d - long) * i / (n - 1)) / d; this.add(ids[i % ids.length], a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q, yaw, h); }
  }
  /** The shelf behind such faces: a pad `deep` metres deep, its steep edge `back` metres behind their foot. */
  shelf(a, b, h, side, { deep = 32, back = 8.4, slope = 4 } = {}) {
    const d = Math.hypot(b[0] - a[0], b[1] - a[1]), yaw = Math.atan2(b[0] - a[0], b[1] - a[1]) * 180 / Math.PI, [x, z] = turn(yaw, -side * (back + deep / 2), 0);
    this.level.push({ east: r2((a[0] + b[0]) / 2 + x), north: r2((a[1] + b[1]) / 2 + z), width: deep, depth: r2(d), height: h, yaw: r2(yaw), slope });
  }
  /** A reach of a brook with one level of water. One polygon: the lengths of a cut by points would raise each other's bed as the lip of their own water, as do two brooks within 40 m. Give the higher reaches first. width: one, or one for each point; arms: [index, points, width], to the left of it. */
  brook(points, width, depth, water, wall, arms = []) {
    const side = (l, wide, s) => l.map((p, i) => { const a = l[Math.max(0, i - 1)], b = l[Math.min(l.length - 1, i + 1)], d = Math.hypot(b[0] - a[0], b[1] - a[1]), w = (wide[i] ?? wide) / 2; return [r2(p[0] + s * (b[1] - a[1]) / d * w), r2(p[1] - s * (b[0] - a[0]) / d * w)]; });
    const left = side(points, width, -1).map((p, i) => { const arm = arms.find((q) => q[0] === i); return arm ? [...side(arm[1], arm[2], -1), ...side(arm[1], arm[2], 1).reverse()] : [p]; }).flat();
    this.cut.push({ polygon: [...side(points, width, 1), ...left.reverse()], depth, wall, water });
  }
  /** A way on foot that nothing may stand in, without a trace on the ground. */
  foot(points, width = 1.6) { this.known(width, points); }
  /** Level ground under a piece, from (x0, y0) to (x1, y1) as the piece has them, so that no slope comes up through its floor. */
  flat(p, x0, y0, x1, y1, slope = 1.2) {
    if (!p) return;
    const [x, z] = turn(p.yaw, (x0 + x1) / 2, (y0 + y1) / 2);
    this.level.push({ east: r2(p.east + x), north: r2(p.north + z), width: r2(x1 - x0), depth: r2(y1 - y0), height: r2(p.height), yaw: r2(p.yaw), slope });
  }
  /** Trodden, bare ground: laid like a road, in nobody's way. */
  bare(width, points) { this.roads.push({ width, points: points.map(([e, n]) => [e, n, r2(this.height(e, n))]) }); }
  /** Rocks, drifts and the like over the open ground: `most` of the ids, `room` metres apart, off what else is there. where(e, n) says where. */
  scatter(ids, most, { room = 9, reach = 180, road = 1.2, where = () => true } = {}) {
    for (let i = 0, k = 0; i < most * 80 && k < most; i++) {
      const r = reach * Math.sqrt(this.rnd()), a = 2 * Math.PI * this.rnd(), e = r * Math.sin(a), n = r * Math.cos(a);
      if (!where(e, n) || this.planted.some((q) => Math.hypot(q[0] - e, q[1] - n) < room) || this.put.some((q) => this.isFloor(q) && Math.hypot(q.east - e, q.north - n) < 13)) continue;
      const h = this.height(e, n), tilt = Math.max(...[[3, 0], [-3, 0], [0, 3], [0, -3]].map(([x, y]) => Math.abs(this.height(e + x, n + y) - h)));
      if (tilt < 1.6 && this.tryAdd(this.pick(ids), e, n, Math.floor(this.rnd() * 360), h - tilt * 0.4, 1.2, road)) { this.planted.push([e, n]); k++; }
    }
  }
  /** Things at the edge of a road: every `step` metres, `off` beyond its edge, on the sides given. gap < 0: they join. */
  verge(id, width, points, { step = 24, off = 1.2, sides = [1, -1], turned = 90, from = 0, by = 0, road = 0.2, gap = 0.1 } = {}) {
    along(points, step).slice(from).forEach(([e0, n0, , yaw0], i) => { const [e, n, yaw] = this.onRoad(e0, n0, yaw0), s = sides[i % sides.length], [x, z] = turn(yaw, s * (width / 2 + off), by); const p = this.tryAdd(id, e + x, n + z, yaw - s * turned, this.height(e + x, n + z), gap, road); if (p && gap < 0) p.with = id; });
  }
  /** Where it is captured, where freight is bought and sold (docs/FRONTIER-WAR.md). */
  mark(id, east, north, height) { super.mark(id, { east, north, height: height ?? this.height(east, north) }); }
  /** Who holds it, for nobody: [east, north, yaw, height?, marksman?]. */
  garrison(list) { for (const [e, n, yaw, h, far] of list) this.person(far ? "npc.raider.gunner" : "npc.raider.guard", [[e, n, h ?? this.height(e, n)]], null, yaw); }
  /** The spot a piece brings, for the garrison: spot(tower, "post.1", 300, true). */
  spot(p, name, yaw, far = false) { const q = this.points(p, name.split(".")[0]).find((q) => q.name === name); return [q.east, q.north, yaw ?? q.yaw, q.height, far]; }
  /** Someone at work: stops [e, n, h?], and what is done there {stop: [action, face]}. */
  worker(who, stops, jobs) { this.person("npc.haven." + who, stops, Object.entries(jobs).map(([stop, [action, face]]) => ({ stop: +stop, action, face: [face[0], face[1], face[2] ?? this.height(face[0], face[1])] }))); }

  /** What stands where a truck drives: 1.9 m right of the middle, 1.4 m to each side of that. */
  lanes() {
    const found = new Set(), all = this.boxes();
    for (const w of this.ways ?? []) for (const [e, n, h, yaw] of along(w.points, 0.8)) for (const { p, s } of all) {
      if (Math.hypot(p.east - e, p.north - n) > 30 || /[.](bridge\w*|truss\d+|end\d+|viaduct\w*|log_bridge|loadmarks)$/.test(p.id)) continue;            // what carries the road
      for (let k = -3.4; k <= 3.4; k += 0.4) {
        const [x, z] = turn(yaw, k, 0);
        for (const q of s) {
          if (q.c[1] - q.h[1] > h + 3.6 || q.c[1] + q.h[1] < h + 0.36) continue;
          const y = Math.max(q.c[1] - q.h[1], Math.min(h + 1, q.c[1] + q.h[1])), d = [e + x - q.c[0], y - q.c[1], n + z - q.c[2]];
          if (q.ax.every((a, i) => Math.abs(d[0] * a[0] + d[1] * a[1] + d[2] * a[2]) <= q.h[i] + 1e-6)) found.add(`${p.id.split(".").at(-1)} at ${p.east} ${p.north} stands in the lane of ${w.id}`);
        }
      }
    }
    return [...found];
  }

  finish(start) {
    const bad = [...this.lanes(), ...this.check(this.ground, start)].filter((b) => !(this.allow ?? []).some((q) => q.test(b))), kinds = {};
    for (const p of this.put) kinds[p.id.split(".").slice(-1)[0]] = (kinds[p.id.split(".").slice(-1)[0]] ?? 0) + 1;
    this.missed.forEach((m) => console.log("no room:", m));
    bad.slice(0, 80).forEach((b) => console.error("FAIL", b));
    const guards = this.people.filter((p) => /raider/.test(p.def)).length;
    console.log(Object.entries(kinds).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${k} ${v}`).join(", "));
    console.log(`${this.id}: ${this.put.length} pieces, ${this.people.length} people, ${guards} of them guards, ${this.nodes.length} nodes, ${bad.length} problems`);
    if (this.put.length > 450 || this.people.length > 18 || guards > 12 || this.nodes.length > 3) bad.push("more than a crossing may cost");
    if (!bad.length || args.force) this.save(`art/tools/sites/${this.id}.mjs`);
    process.exit(bad.length ? 1 : 0);
  }
}
