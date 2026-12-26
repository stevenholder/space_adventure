/**
 * Looks at every small place as it is written, on the ground that the generator makes of it
 * (places.mjs --check): what is buried or floats, whether one gets in from the road and to every door,
 * whether people and pieces stand on something, what grows into what, and what it may cost.
 */
import fs from "node:fs";
import path from "node:path";
import { Town, along, out, piece, turn } from "./town.mjs";

const RAD = Math.PI / 180, SET = /cottage|bunkhouse|bakehouse|cabin|shed|barn|solarroof|tunnel|cave|drift_mine|bunker|dugout|hangar|glass|headframe|winch|orebin|quonset|radome|icelab|home|watchtower|header|dryer|battery|awning|scanner|pump$/, SEA = /pier|rigdeck|gantry|tug|reeds|intake|stilthouse/;
const TRUCK = /\.(barn|orebin|solarroof|shed|pump|hangar)$/;

export function check(ground, args = [], bare = ground) {
  const only = args.filter((a) => !a.startsWith("-")), all = [], per = {};
  let places = 0;
  for (const g of ground.values()) {
    if (only.length && !only.some((n) => g.id === n || g.type === n)) continue;
    const bad = [], file = path.join(out, `${g.id}.json`);
    if (!fs.existsSync(file)) { all.push([g.id, ["has no file"]]); continue; }
    const s = JSON.parse(fs.readFileSync(file, "utf8")), t = new Town(g.id, "wild", { r: 60, floor: ["paving", "paving_small", "yard", "yardhalf", "path", "pier", "rigdeck"] });
    places++;
    const c = (per[g.type] ??= { places: 0, pieces: 0, people: 0, nodes: 0 });
    c.places++; c.pieces += s.put.length; c.people += s.people.length; c.nodes += s.nodes.length;
    if (s.put.length > 60) bad.push(`${s.put.length} pieces`);
    if (s.people.length > 5) bad.push(`${s.people.length} people`);
    if (s.nodes.length < 1 || s.nodes.length > 2) bad.push(`${s.nodes.length} nodes`);
    const was = bare.get(g.id) ?? g, onRoad = g.Lines.some((l) => l.ID !== g.id && along(l.Points, 2).some((q) => Math.hypot(q[0], q[1]) < l.Width / 2 + 7));
    if (Math.abs(g.h(0, 0)) > 0.3 && !onRoad) bad.push(`its middle is at ${g.h(0, 0).toFixed(2)}`);
    t.put = s.put.map((p) => ({ ...p, height: p.height ?? g.h(p.east, p.north), free: p.height === undefined }));
    for (const l of g.Lines) t.lines.push({ width: l.Width, points: l.Points, main: l.Kind !== "path" && l.Kind !== "trail", id: l.ID, kind: l.Kind });
    for (const l of s.roads) if (g.type !== "wreck") t.lines.push({ width: l.width, points: l.points });
    // The roads of the map run as they did.
    for (const l of g.Lines) if (l.ID !== g.id && l.Kind !== "path" && l.Kind !== "spur") for (const q of along(l.Points, 4)) if (Math.hypot(q[0], q[1]) < 66 && Math.abs(g.h(q[0], q[1]) - q[2]) > 0.6 && Math.abs(g.h(q[0], q[1]) - q[2]) < 5 && Math.abs(g.h(q[0], q[1]) - was.h(q[0], q[1])) > 0.6) { bad.push(`the road ${l.ID} is ${(g.h(q[0], q[1]) - q[2]).toFixed(1)} m off at ${q[0].toFixed(0)} ${q[1].toFixed(0)}`); break; }
    for (const { p, s: solids } of t.boxes()) {
      const name = p.id.split(".").at(-1), sea = SEA.test(name);
      if (sea || !p.free) continue;
      let lo = 1e9, hi = -1e9, wet = 0;
      for (const q of solids) if (q.c[1] - q.h[1] < p.height + 0.8) for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) { const e = q.c[0] + q.ax[0][0] * q.h[0] * a + q.ax[2][0] * q.h[2] * b, n = q.c[2] + q.ax[0][2] * q.h[0] * a + q.ax[2][2] * q.h[2] * b, h = g.h(e, n) - p.height; lo = Math.min(lo, h); hi = Math.max(hi, h); if (g.w(e, n) > g.h(e, n) + 0.15) wet = 1; }
      const rock = /cave|bunker|dugout|drift_mine|outcrop|stones|tailings|boulders|rock/.test(name), slack = SET.test(name) ? 0.45 : 1.1;
      if (lo < -slack) bad.push(`${name} at ${p.east} ${p.north} floats, ${(-lo).toFixed(1)} m`);
      if (hi > (rock ? 2.8 : slack)) bad.push(`${name} at ${p.east} ${p.north} is buried, ${hi.toFixed(1)} m`);
      for (const kind of rock ? ["door", "work"] : []) for (const d of t.points(p, kind)) { const h = g.h(d.east, d.north) - p.height; if (Math.abs(h - (d.height - p.height)) > 0.45) bad.push(`the ground at ${d.name} of ${name} at ${p.east} ${p.north} is ${h.toFixed(1)} m off`); }
      if (wet) bad.push(`${name} at ${p.east} ${p.north} stands in water`);
      for (const [e, n, r] of g.Plants) if (Math.hypot(e - p.east, n - p.north) < 14 && solids.some((q) => { const d = [e - q.c[0], n - q.c[2]]; return Math.abs(d[0] * q.ax[0][0] + d[1] * q.ax[0][2]) < q.h[0] + r && Math.abs(d[0] * q.ax[2][0] + d[1] * q.ax[2][2]) < q.h[2] + r; })) { bad.push(`a plant grows into ${name} at ${p.east} ${p.north}`); break; }
    }
    t.people = s.people.map((p) => ({ ...p, height: p.height ?? g.h(p.east, p.north), route: p.route?.map((q) => [q[0], q[1], q[2] ?? g.h(q[0], q[1])]) }));
    for (const p of t.people) if (g.w(p.east, p.north) > g.h(p.east, p.north) + 0.3) bad.push(`${p.def} stands in water`);
    // In from the road: from the way as far out as the map goes.
    const wayIn = t.lines.filter((l) => l.id).flatMap((l) => along(l.points, 1)).filter((q) => { const r = Math.max(Math.abs(q[0]), Math.abs(q[1])); return r > 40 && r < 58 && Math.abs(g.h(q[0], q[1]) - q[2]) < 0.6; }), start = wayIn[0] ?? [0, 0];
    if (!wayIn.length) { // by a city it begins at the edge of that, nearer than others do
      const l = t.lines.find((l) => l.id === g.id && l.points.length > 1), q = l?.points[0];
      if (q && Math.hypot(q[0], q[1]) > 15 && Math.abs(g.h(q[0], q[1]) - q[2]) < 0.6) { wayIn.push(q); start.splice(0, 2, q[0], q[1]); }
    }
    if (!wayIn.length && !/air/.test(g.access)) bad.push("no way comes in");
    bad.push(...t.check(g.h, [start[0], start[1]]));
    if (g.access === "spur") trucks(t, bad);
    if (bad.length) all.push([g.id, bad, s.made_by.match(/\((.*)\)/)?.[1]]);
  }
  for (const [id, bad, how] of all) { console.log(`${id} (${how})`); for (const b of bad.slice(0, 8)) console.log("   " + b); if (bad.length > 8) console.log(`   and ${bad.length - 8} more`); }
  console.table(per);
  console.log(`${places} places looked at, ${all.length} of them with something wrong`);
  return all.length;
}

/** A truck drives in from the road, to within reach of what it is there for, and turns around. */
function trucks(t, bad) {
  const { m, r } = t, D = 24, cell = 1.25, N = Math.ceil(2 * r / cell), step = 1.9, dyaw = step / 10 / RAD, spots = [];
  for (const l of [-3.6, -1.8, 0, 1.8, 3.6]) for (const w of [-1.3, 0, 1.3]) spots.push([w, l]);
  const shut = (e, z, yaw) => { const s = Math.sin(yaw * RAD), c = Math.cos(yaw * RAD); let lo = 1e9, hi = -1e9; for (const [a, b] of spots) { const q = m.at(e + c * a + s * b, z + c * b - s * a); if (q < 0 || m.no[q]) return true; lo = Math.min(lo, m.g[q]); hi = Math.max(hi, m.g[q]); } return hi - lo > 2.6; };
  const seen = new Uint8Array(N * N * D), q = [], reach = [], key = (e, z, y) => (Math.floor((z + r) / cell) * N + Math.floor((e + r) / cell)) * D + (Math.round((((y % 360) + 360) % 360) / (360 / D)) % D);
  for (const l of t.lines) if (l.main) for (const a of along(l.points, 3)) { const h = Math.max(Math.abs(a[0]), Math.abs(a[1])); if (h > 34 && h < 52) for (const y of [a[3]]) if (!shut(a[0], a[1], y)) { seen[key(a[0], a[1], y)] = 1; q.push([a[0], a[1], y]); } }
  const from = q.map((a) => [...a]);
  while (q.length) {
    const [e, z, y] = q.pop();
    reach.push([e, z]);
    for (const d of [1, -1]) for (const k of [0, 1, -1]) { const yaw = y + d * k * dyaw, h = (y + yaw) / 2 * RAD, a = e + d * step * Math.sin(h), b = z + d * step * Math.cos(h); if (Math.max(Math.abs(a), Math.abs(b)) > r - 6 || seen[key(a, b, yaw)] || shut(a, b, yaw)) continue; seen[key(a, b, yaw)] = 1; q.push([a, b, yaw]); }
  }
  if (!from.length) { bad.push("no truck finds the way in"); return; }
  if (!from.some(([e, z, y]) => [0, 1, -1].some((i) => [0, 1, -1].some((k) => seen[key(e + i * cell, z + k * cell, y + 180)])))) bad.push("a truck cannot turn around");
  for (const p of t.put) if (TRUCK.test(p.id) && !reach.some(([e, z]) => Math.hypot(e - p.east, z - p.north) < (/shed/.test(p.id) ? 16 : 12))) bad.push(`no truck gets to ${p.id.split(".").at(-1)} at ${p.east} ${p.north}`);
}
