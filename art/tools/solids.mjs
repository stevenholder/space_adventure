#!/usr/bin/env node
/**
 * The frontier kits' solids and points (docs/FRONTIER.md "The building kit"): art/structs/<file>.solids.json
 * beside every struct.<compact|league|assembly|common>.* model, as tools/bpy/frontier_kit.py writes them.
 *
 * Fails on: a model without solids; a `door` narrower or lower than the contract; a `bay` a truck does not
 * fit or cannot leave; a point inside a solid, without a floor, or that nobody can walk to from outside;
 * stairs steeper than 35 degrees; a tread too long for the server; a work building (one with a bay) with
 * fewer than two doors, or with a spot under its roof that sees every way in; a missing or heavy lod1.
 *
 * The server cannot read art/: --write puts them all into server/data/frontier/solids/<kit>.json, and a
 * run without it fails when those are not the models'. The home stations' pieces (`home`) are in no town:
 * theirs go into server/data/station_solids.json.
 *
 * Usage: node tools/solids.mjs [id ...] [--floor=4.2] [--write] | --selftest        (from art/)
 * --floor draws where a body can walk at that height: . yes, o it fits but cannot get there, # no.
 */
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const art = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const MOVES = /^struct\.home\.(\w+_)?(collar\d|clamp|crane|trolley|hook)$/;
const KIT = /^struct\.(compact|league|assembly|common|wild|home)\./;
const POINT = /^((door|bay|stock|post|work)(\.\d+)?|capture|spawn|roof)$/;
const DOOR = [1.4, 2.4], BAY = [5.0, 4.6], TRUCK = [2.8, 8], STEEP = 35.2;
const CELL = 0.25, STEP = 0.3, R = 0.33, SMALL = 3000;

const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
function turn([x, y, z, w], v) {
  const t = cross([x, y, z], v).map((c) => 2 * c), u = cross([x, y, z], t);
  return v.map((c, i) => c + w * t[i] + u[i]);
}

/** A solid with its axes and its upright box. */
function prepare(s) {
  const axes = [[1, 0, 0], [0, 1, 0], [0, 0, 1]].map((a) => turn(s.quat, a));
  const reach = [0, 1, 2].map((i) => axes.reduce((r, a, k) => r + Math.abs(a[i]) * s.half[k], 0));
  return { ...s, axes, lo: s.center.map((c, i) => c - reach[i]), hi: s.center.map((c, i) => c + reach[i]) };
}

/** How far p is from the solid's surface; 0 inside. */
function away(s, p) {
  const d = [0, 1, 2].map((i) => p[i] - s.center[i]);
  return Math.hypot(...s.axes.map((a, k) => Math.max(0, Math.abs(dot(d, a)) - s.half[k])));
}

/** Where the line from p along d (length 1 = d) enters and leaves the solid, or null. */
function pierce(s, p, d) {
  const o = [0, 1, 2].map((i) => p[i] - s.center[i]);
  let a = -Infinity, b = Infinity;
  for (let k = 0; k < 3; k++) {
    const e = dot(o, s.axes[k]), f = dot(d, s.axes[k]);
    if (Math.abs(f) < 1e-9) { if (Math.abs(e) > s.half[k]) return null; continue; }
    const t = [(-s.half[k] - e) / f, (s.half[k] - e) / f].sort((x, y) => x - y);
    a = Math.max(a, t[0]); b = Math.min(b, t[1]);
  }
  return a < b ? [a, b] : null;
}

/** Two boxes overlap by more than a hair (separating axes). */
function meet(a, b, slack = 0.02) {
  const d = [0, 1, 2].map((i) => b.center[i] - a.center[i]);
  const all = [...a.axes, ...b.axes];
  for (const x of a.axes) for (const y of b.axes) { const c = cross(x, y), l = Math.hypot(...c); if (l > 1e-4) all.push(c.map((v) => v / l)); }
  return all.every((n) => Math.abs(dot(d, n)) + slack < [a, b].reduce((r, s) => r + s.axes.reduce((q, x, k) => q + Math.abs(dot(x, n)) * s.half[k], 0), 0));
}

/** An upright box in front of a point: `from` and `to` metres along where it looks. */
function ahead(p, w, h, from, to, off = 0.2) {
  const a = p.yaw * Math.PI / 180, f = [Math.sin(a), 0, Math.cos(a)], m = (from + to) / 2;
  return prepare({ center: [p.pos[0] + f[0] * m, p.pos[1] + off + (h - off) / 2, p.pos[2] + f[2] * m],
    half: [w / 2, (h - off) / 2, (to - from) / 2], quat: [0, Math.sin(a / 2), 0, Math.cos(a / 2)] });
}

export function problems(doc, floor = null) {
  const out = [], solids = [];
  for (const [i, s] of (doc.solids ?? []).entries()) {
    const nums = [...(s.center ?? []), ...(s.half ?? []), ...(s.quat ?? [])];
    if (!["box", "tread"].includes(s.kind) || nums.length !== 10 || !nums.every(Number.isFinite)) { out.push(`solid ${i} is malformed`); continue; }
    if (Math.min(...s.half) < 0.02) out.push(`solid ${i} is ${(2 * Math.min(...s.half)).toFixed(3)} m thin`);
    if (Math.abs(Math.hypot(...s.quat) - 1) > 1e-3) out.push(`solid ${i}: quat is not of length 1`);
    const p = prepare(s);
    if (s.kind === "tread") {
      const slope = Math.acos(Math.min(1, p.axes[1][1])) * 180 / Math.PI;
      if (slope > STEEP) out.push(`stairs at ${s.center} are ${slope.toFixed(1)} degrees steep, 35 at most`);
      if (Math.hypot(s.half[0], s.half[2]) > 2.85) out.push(`tread at ${s.center} reaches ${Math.hypot(s.half[0], s.half[2]).toFixed(2)} m from its middle: the server looks 3 m around, cut it`);
    }
    solids.push(p);
  }
  // What the client moves on a station has none on purpose: the server's solids stand still (docs/INTERPLANETARY.md).
  if (!solids.length) return MOVES.test(doc.id ?? "") ? out : [...out, "a model without solids"];
  const points = doc.points ?? [], is = (n) => points.filter((p) => p.name.split(".")[0] === n);
  const names = points.map((p) => p.name);
  for (const n of names) if (!POINT.test(n)) out.push(`point "${n}" is not in the contract`);
  if (new Set(names).size !== names.length) out.push("two points have one name");

  // The ways in.
  const clear = (box, what) => { for (const s of solids) if (meet(box, s)) { out.push(`${what} is blocked by the solid at ${s.center} (half ${s.half})`); return; } };
  for (const p of is("door")) clear(ahead(p, DOOR[0], DOOR[1], -0.7, 0.7), `${p.name}: a way ${DOOR.join(" x ")} m`);
  for (const p of is("bay")) {
    clear(ahead(p, TRUCK[0], 3.6, -TRUCK[1] / 2, TRUCK[1] / 2, 0.36), `${p.name}: the truck's place`);
    clear(ahead(p, ...BAY, TRUCK[1] / 2, TRUCK[1] / 2 + 8, 0.36), `${p.name}: a way out ${BAY.join(" x ")} m`);
  }
  if (is("bay").length && is("door").length < 2) out.push("a work building needs two ways in on foot (points door, door.2)");

  // Where a body can stand, and get to. pits: x0 z0 x1 z1 without ground under them (water, a gorge).
  const pits = doc.pits ?? [];
  const lo = [0, 2].map((i) => Math.min(...solids.map((s) => s.lo[i])) - 1.5), hi = [0, 2].map((i) => Math.max(...solids.map((s) => s.hi[i])) + 1.5);
  const nx = Math.ceil((hi[0] - lo[0]) / CELL), nz = Math.ceil((hi[1] - lo[1]) / CELL);
  const near = Array.from({ length: nx * nz }, () => []);
  for (const s of solids) {
    const a = [0, 2].map((i, k) => Math.max(0, Math.floor((s.lo[i] - R - lo[k]) / CELL))), b = [0, 2].map((i, k) => Math.floor((s.hi[i] + R - lo[k]) / CELL));
    for (let j = a[1]; j <= Math.min(nz - 1, b[1]); j++) for (let i = a[0]; i <= Math.min(nx - 1, b[0]); i++) near[j * nx + i].push(s);
  }
  const at = (c) => [lo[0] + (c % nx + 0.5) * CELL, lo[1] + (Math.floor(c / nx) + 0.5) * CELL];
  const cellOf = (x, z) => { const i = Math.floor((x - lo[0]) / CELL), j = Math.floor((z - lo[1]) / CELL); return i < 0 || j < 0 || i >= nx || j >= nz ? -1 : j * nx + i; };
  const free = (list, x, y, z) => list.every((s) => s.lo[1] > y + 1.8 || s.hi[1] < y + 0.2 || [0.55, 0.85, 1.15, 1.45].every((h) => away(s, [x, y + h, z]) >= R));
  const spots = new Map();                              // cell -> [{y, on}]
  const tops = (c) => {
    if (spots.has(c)) return spots.get(c);
    const [x, z] = at(c), ys = pits.some((p) => x > p[0] && z > p[1] && x < p[2] && z < p[3]) ? [] : [0];
    for (const s of near[c]) { const t = pierce(s, [x, 0, z], [0, 1, 0]); if (t) ys.push(t[1]); }
    const list = [];
    for (const y of ys.sort((a, b) => b - a)) if (y > -30 && !(list.length && list.at(-1).y - y < 0.12) && free(near[c], x, y, z)) list.push({ y, on: false });
    spots.set(c, list);
    return list;
  };
  const queue = [];
  const visit = (c, y) => { for (const s of tops(c)) if (!s.on && Math.abs(s.y - y) <= STEP) { s.on = true; queue.push([c, s.y]); } };
  for (let i = 0; i < nx; i++) for (const j of [0, nz - 1]) visit(j * nx + i, 0);
  for (let j = 0; j < nz; j++) for (const i of [0, nx - 1]) visit(j * nx + i, 0);
  while (queue.length) {
    const [c, y] = queue.pop(), i = c % nx, j = Math.floor(c / nx);
    if (i > 0) visit(c - 1, y);
    if (i < nx - 1) visit(c + 1, y);
    if (j > 0) visit(c - nx, y);
    if (j < nz - 1) visit(c + nx, y);
  }
  if (floor !== null) for (let j = nz - 1; j >= 0; j--) console.log(Array.from({ length: nx }, (_, i) => { // the front on top, X to the left as in the game
    const l = tops(j * nx + nx - 1 - i).filter((s) => Math.abs(s.y - floor) < 0.6);
    return l.some((s) => s.on) ? "." : l.length ? "o" : "#";
  }).join(""));
  for (const p of points) {
    const c = cellOf(p.pos[0], p.pos[2]);
    const list = c < 0 ? [] : near[c];
    if (solids.some((s) => away(s, [p.pos[0], p.pos[1] + 0.45, p.pos[2]]) < 0.05 || away(s, [p.pos[0], p.pos[1] + 1.4, p.pos[2]]) < 0.05)) { out.push(`${p.name} at ${p.pos} is inside a solid`); continue; }
    let floor = p.pos[1] <= 0.3 ? 0 : -Infinity;
    for (const s of list) { const t = pierce(s, [p.pos[0], 0, p.pos[2]], [0, 1, 0]); if (t && t[1] <= p.pos[1] + 0.3) floor = Math.max(floor, t[1]); }
    if (p.pos[1] - floor > 0.3) { out.push(`${p.name} at ${p.pos} has no floor under it`); continue; }
    let ok = c < 0;
    for (let dj = -3; dj <= 3 && !ok; dj++) for (let di = -3; di <= 3 && !ok; di++) {
      const e = cellOf(p.pos[0] + di * CELL, p.pos[2] + dj * CELL);
      ok = e < 0 || tops(e).some((s) => s.on && Math.abs(s.y - p.pos[1]) < 0.45);
    }
    if (!ok) out.push(`nobody can walk to ${p.name} at ${p.pos}`);
  }

  // No spot under the roof that sees every way in.
  const ways = [...is("door"), ...is("bay").map((p) => { const a = p.yaw * Math.PI / 180; return { pos: [p.pos[0] + 5 * Math.sin(a), p.pos[1], p.pos[2] + 5 * Math.cos(a)] }; })];
  if (is("bay").length && ways.length > 2) {
    const seen = [];
    for (let j = 0; j < nz; j += 3) for (let i = 0; i < nx; i += 3) {
      const c = j * nx + i, [x, z] = at(c);
      for (const s of tops(c)) {
        if (!s.on) continue;
        const eye = [x, s.y + 1.7, z];
        if (!near[c].some((q) => { const t = pierce(q, eye, [0, 1, 0]); return t && t[0] > 0 && t[0] < 14; })) continue;
        if (ways.every((w) => { const d = [w.pos[0] - x, w.pos[1] + 1.2 - eye[1], w.pos[2] - z]; return !solids.some((q) => { const t = pierce(q, eye, d); return t && t[1] > 0 && t[0] < 0.98; }); }))
          seen.push([x, s.y, z].map((v) => +v.toFixed(1)));
      }
    }
    if (seen.length) out.push(`${seen.length} spots under the roof see every way in, one at ${seen[seen.length >> 1]}`);
  }
  return out;
}

function selftest() {
  const q = [0, 0, 0, 1], box = (center, half, quat = q, kind = "box") => ({ kind, center, half, quat });
  const lean = (d) => [Math.sin(-d * Math.PI / 360), 0, 0, Math.cos(-d * Math.PI / 360)];
  const gate = (w) => [box([-w / 2 - 1, 2, 0], [1, 2, 0.2]), box([w / 2 + 1, 2, 0], [1, 2, 0.2]), box([0, 3.3, 0], [w / 2, 0.7, 0.2])];
  const door = { name: "door", pos: [0, 0, 0], yaw: 0 };
  const cases = [
    ["a good door", { solids: gate(1.6), points: [door] }, null],
    ["a narrow door", { solids: gate(1.2), points: [door] }, /blocked/],
    ["no solids", { solids: [], points: [] }, /without solids/],
    ["a point in a solid", { solids: [box([0, 1, 0], [1, 1, 1])], points: [{ name: "work.1", pos: [0, 0, 0], yaw: 0 }] }, /inside a solid/],
    ["steep stairs", { solids: [box([0, 1, 0], [0.8, 0.1, 1.7], lean(38), "tread")], points: [] }, /steep/],
    ["stairs", { solids: [box([0, 1, 0], [0.8, 0.1, 1.7], lean(34), "tread")], points: [] }, null],
    ["a long tread", { solids: [box([0, 0, 0], [0.8, 0.1, 3], q, "tread")], points: [] }, /3 m around/],
    ["a roof nobody gets to", { solids: [box([0, 3, 0], [3, 0.2, 3])], points: [{ name: "roof", pos: [0, 3.2, 0], yaw: 0 }] }, /nobody can walk/],
    ["a deck nobody gets to over a pit", { solids: [box([0, -0.2, 0], [9, 0.2, 9]), box([0, -5, 0], [2, 0.2, 2])], points: [{ name: "work.1", pos: [0, -4.8, 0], yaw: 0 }], pits: [[-9, -9, 9, 9]] }, /nobody can walk/],
    ["a bay with one door", { solids: [box([0, -0.2, 0], [9, 0.2, 9])], points: [door, { name: "bay", pos: [0, 0, 0], yaw: 0 }] }, /two ways/],
  ];
  for (const [what, doc, want] of cases) {
    const got = problems(doc);
    if (want ? !got.some((p) => want.test(p)) : got.length) { console.error(`solids selftest: ${what}: got ${JSON.stringify(got)}`); process.exit(1); }
  }
  console.log(`solids selftest: ${cases.length} cases ok`);
}

selftest();
if (!process.argv.includes("--selftest")) {
  const rows = JSON.parse(readFileSync(path.join(art, "manifest.json"), "utf8")).assets.filter((a) => KIT.test(a.id));
  const byId = new Map(rows.map((r) => [r.id, r])), want = process.argv.slice(2).filter((a) => !a.startsWith("--"));
  const floor = process.argv.find((a) => a.startsWith("--floor="))?.slice(8) ?? null;
  let bad = 0, n = 0, total = 0;
  const kits = {};
  for (const row of rows) {
    if (row.id.endsWith(".lod1") || (want.length && !want.includes(row.id))) continue;
    const file = path.join(art, row.file.replace(/\.glb$/, ".solids.json")), found = [];
    let doc = {};
    if (!existsSync(file)) found.push("no solids file beside the model");
    else {
      doc = JSON.parse(readFileSync(file, "utf8"));
      if (doc.id !== row.id) found.push(`its solids file says ${doc.id}`);
      found.push(...problems(doc, floor && +floor));
      const r = (v) => +v.toFixed(3);
      // Of length 1 to a ten millionth: the step asks whether feet are over a top to a millionth of a metre, and with
      // 0.70711 for a quarter turn they were not. One then sank 0.55 m into every such floor (#546).
      const unit = (q) => q.map((v) => +(v / Math.hypot(...q)).toFixed(8));
      (kits[row.id.split(".")[1]] ??= []).push(` ${JSON.stringify(row.id)}: ${JSON.stringify({
        solids: doc.solids.map((s) => [+(s.kind === "tread"), ...s.center.map(r), ...s.half.map(r), ...unit(s.quat)]),
        points: doc.points.map((p) => ({ name: p.name, pos: p.pos.map(r), yaw: r(p.yaw) })) })}`);
      total += doc.solids.length;
      const flat = doc.solids.map(prepare), wide = Math.max(...[0, 2].map((i) => Math.max(...flat.map((s) => s.hi[i])) - Math.min(...flat.map((s) => s.lo[i]))));
      if (wide < 4 && row.tris > SMALL) found.push(`${row.tris} triangles for a prop ${wide.toFixed(1)} m wide, ${SMALL} at most`);
    }
    const far = byId.get(row.id + ".lod1");
    if (row.tris > 2000 && !far) found.push(`${row.tris} triangles and no ${row.id}.lod1`);
    if (far && far.tris > row.tris / 4) found.push(`lod1 has ${far.tris} triangles, more than a quarter of ${row.tris}`);
    n++;
    for (const p of found) { bad++; console.error(`FAIL ${row.id}: ${p}`); }
  }
  if (!want.length) {
    const dir = path.join(art, "../server/data/frontier/solids");
    if (process.argv.includes("--write")) mkdirSync(dir, { recursive: true });
    for (const [kit, lines] of Object.entries(kits)) {
      const file = kit === "home" ? path.join(dir, "../../station_solids.json") : path.join(dir, `${kit}.json`), text = `{\n${lines.sort().join(",\n")}\n}\n`;
      if (process.argv.includes("--write")) writeFileSync(file, text);
      else if (!existsSync(file) || readFileSync(file, "utf8") !== text) { bad++; console.error(`FAIL ${kit}: the server has other solids: run node tools/solids.mjs --write`); }
    }
  }
  console.log(`solids: ${n} pieces, ${total} solids, ${bad} problem(s)`);
  if (bad) process.exit(1);
}
