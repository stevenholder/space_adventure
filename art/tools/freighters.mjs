// Measures the cargo ships of the home leg against docs/INTERPLANETARY.md "The two cargo ships of the home leg":
// nothing outside the envelope, the ways in and every position free, with the moving parts at rest and at their `.end`,
// and the solids of server/data/vehicles.json where the walls are. Everything here is in the vehicle's frame:
// +Y up, +Z the nose. `node tools/freighters.mjs [-v]`; run by npm test.
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";
import { NodeIO } from "@gltf-transform/core";
import { ALL_EXTENSIONS } from "@gltf-transform/extensions";

const art = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const STEP = 0.03;   // paint and flush fittings on a floor
const ENVELOPE = 0.005;
const span = (at, half) => [at - half, at + half];
const box = (x, y, z) => [[x[0], y[0], z[0]], [x[1], y[1], z[1]]];

const KINDS = {
  "ship.lift": {
    envelope: box([-18, 18], [-2, 16], [-22, 22]),
    hold: box([-8, 8], [0, 10], [-20, 12]),              // the last 2 m are the door's, at rest
    way: [box([-8, 8], [0, 10], [-22, -20])],
    places: {
      // A pallet with six crates: 6 across, 8 along the hold, as painted on its floor.
      ...Object.fromEntries([5, -5, -15].map((z, i) => [`A${i + 1}`, box(span(0, 3), [0, 5], span(z, 4))])),
      "A (heavy)": box(span(0, 6), [0, 8], span(-5, 12)),
    },
    parts: { "part.door.": 5, "part.gear.": 4 }, engines: 6,
    ends: [1],                                             // which ends of the hold are bulkheads: +1 the nose, -1 the stern
  },
  "ship.carrier": {
    envelope: box([-14, 14], [-8, 20], [-88, 88]),
    hold: box([-12, 12], [0, 10], [-72, 72]),
    way: [box([-14, -12], [0, 10], [-8, 8]), box([12, 14], [0, 10], [-8, 8])],
    // A heavy piece lies across; the three lots of a letter stand side by side in the same place.
    places: Object.fromEntries([64, -64, 48, -48, 32, -32, 16, -16].map((z, i) => ["ABCDEFGH"[i], box(span(0, 12), [0, 8], span(z, 6))])),
    parts: { "part.hatch.l.": 2, "part.hatch.r.": 2 }, engines: 4,
    ends: [1, -1],
  },
};

const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
const manifest = JSON.parse(readFileSync(resolve(art, "manifest.json"), "utf8"));
const vehicles = JSON.parse(readFileSync(resolve(art, "../server/data/vehicles.json"), "utf8")).vehicles;
const verbose = process.argv.includes("-v");
let failed = 0;
const check = (id, what, ok, more = "") => {
  if (!ok) failed++;
  if (!ok || verbose) console.log(`${ok ? "ok  " : "FAIL"} ${id}: ${what}${more ? "  " + more : ""}`);
};

const mul = (m, [x, y, z]) => [0, 1, 2].map((i) => m[i] * x + m[4 + i] * y + m[8 + i] * z + m[12 + i]);
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

/** Every triangle of the file in the vehicle's frame, as [node, a, b, c]; moved: with each part at its `.end`. */
function triangles(root, moved) {
  const out = [], nodes = new Map(root.listNodes().map((n) => [n.getName(), n]));
  for (const node of root.listNodes()) {
    const mesh = node.getMesh();
    if (!mesh) continue;
    const m = ((moved && nodes.get(node.getName() + ".end")) || node).getWorldMatrix();
    for (const prim of mesh.listPrimitives()) {
      const pos = prim.getAttribute("POSITION"), idx = prim.getIndices();
      const at = (i) => { const [x, y, z] = mul(m, pos.getElement(i, [])); return [-x, y, -z]; };   // the client turns it
      const n = idx ? idx.getCount() : pos.getCount();
      const clear = prim.getMaterial()?.getAlphaMode() === "BLEND";
      for (let i = 0; i < n; i += 3) {
        const t = [node.getName(), ...[0, 1, 2].map((k) => at(idx ? idx.getScalar(i + k) : i + k))];
        t.clear = clear;
        out.push(t);
      }
    }
  }
  return out;
}

/** Does the triangle touch the inside of the box? By separating axes. */
function touches([, a, b, c], [lo, hi]) {
  const mid = [0, 1, 2].map((i) => (lo[i] + hi[i]) / 2), half = [0, 1, 2].map((i) => (hi[i] - lo[i]) / 2 - 1e-4);
  const t = [a, b, c].map((p) => sub(p, mid)), e = [sub(b, a), sub(c, b), sub(a, c)];
  const axes = [[1, 0, 0], [0, 1, 0], [0, 0, 1], cross(e[0], e[1])];
  for (const v of e) axes.push([0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]);
  return axes.every((x) => {
    const p = t.map((q) => dot(q, x)), r = half[0] * Math.abs(x[0]) + half[1] * Math.abs(x[1]) + half[2] * Math.abs(x[2]);
    return Math.min(...p) <= r && Math.max(...p) >= -r;
  });
}

/** Of `n` rays, evenly in all directions, those that meet the back of a face and no front within 1 m behind it: there
 *  one sees through the ship.
 *  From a point inside, where a shut hull must be met at all; or, with `far`, towards that point from so many metres off. */
function leaks(tris, from, n, { far = 0, open = false } = {}) {
  const bad = [], m = tris.length, f = new Float64Array(m * 9);
  tris.forEach((t, i) => { for (let k = 0; k < 3; k++) { f[i * 9 + k] = t[1][k]; f[i * 9 + 3 + k] = t[2][k] - t[1][k]; f[i * 9 + 6 + k] = t[3][k] - t[1][k]; } });
  for (let i = 0; i < n; i++) {
    const dy = 1 - (2 * (i + 0.5)) / n, r = Math.sqrt(1 - dy * dy), dx = r * Math.cos(i * 2.399963), dz = r * Math.sin(i * 2.399963);
    const ox = from[0] - dx * far, oy = from[1] - dy * far, oz = from[2] - dz * far;
    let best = Infinity, first = Infinity, at = -1;
    for (let j = 0, o = 0; j < m; j++, o += 9) {
      const ax = f[o + 3], ay = f[o + 4], az = f[o + 5], bx = f[o + 6], by = f[o + 7], bz = f[o + 8];
      const px = dy * bz - dz * by, py = dz * bx - dx * bz, pz = dx * by - dy * bx, det = ax * px + ay * py + az * pz;
      if (det < 1e-9 && det > -1e-9) continue;
      const sx = ox - f[o], sy = oy - f[o + 1], sz = oz - f[o + 2], u = (sx * px + sy * py + sz * pz) / det;
      if (u < 0 || u > 1) continue;
      const qx = sy * az - sz * ay, qy = sz * ax - sx * az, qz = sx * ay - sy * ax, v = (dx * qx + dy * qy + dz * qz) / det;
      if (v < 0 || u + v > 1) continue;
      const k = (bx * qx + by * qy + bz * qz) / det;
      if (k < 1e-6) continue;
      if ((det > 0 || tris[j].clear) && k < first) first = k;
      if (k < best) { best = k; at = j; }
    }
    if (at < 0 ? !far && !open : first > best + 1) bad.push(`${at < 0 ? "nothing" : tris[at][0]} at ${[ox + dx * best, oy + dy * best, oz + dz * best].map((v) => v.toFixed(1))}`);
  }
  return bad;
}

/** How far from `from` along `dir` the first triangle or box is. */
function ray(tris, from, dir) {
  let best = Infinity;
  for (const [, a, b, c] of tris) {
    const e1 = sub(b, a), e2 = sub(c, a), p = cross(dir, e2), det = dot(e1, p);
    if (Math.abs(det) < 1e-9) continue;
    const s = sub(from, a), u = dot(s, p) / det, q = cross(s, e1), v = dot(dir, q) / det, t = dot(e2, q) / det;
    if (u >= 0 && v >= 0 && u + v <= 1 && t > 1e-6 && t < best) best = t;
  }
  return best;
}
function rayBoxes(boxes, from, dir) {
  let best = Infinity;
  for (const [lo, hi] of boxes) {
    let t0 = 0, t1 = Infinity;
    for (let i = 0; i < 3; i++) {
      if (Math.abs(dir[i]) < 1e-9) { if (from[i] < lo[i] || from[i] > hi[i]) t1 = -1; continue; }
      const p = (lo[i] - from[i]) / dir[i], q = (hi[i] - from[i]) / dir[i];
      t0 = Math.max(t0, Math.min(p, q)); t1 = Math.min(t1, Math.max(p, q));
    }
    if (t0 <= t1) best = Math.min(best, t0);
  }
  return best;
}
const meet = ([a, b], [c, d]) => [0, 1, 2].every((i) => a[i] < d[i] - 1e-6 && c[i] < b[i] - 1e-6);
const above = ([lo, hi]) => [[lo[0], lo[1] + STEP, lo[2]], hi];

let ships = 0;
for (const row of manifest.assets) {
  const kind = Object.keys(KINDS).find((k) => row.id.startsWith(k + "."));
  if (!kind) continue;
  ships++;
  const want = KINDS[kind], id = row.id;
  const root = (await io.read(resolve(art, row.file))).getRoot();
  const names = root.listNodes().map((n) => n.getName());
  for (const [part, n] of Object.entries(want.parts))
    for (let i = 1; i <= n; i++) check(id, `${part}${i} and its .end`, names.includes(part + i) && names.includes(`${part}${i}.end`));
  check(id, "every part has its .end", names.filter((n) => n.startsWith("part.") && !n.endsWith(".end")).every((n) => names.includes(n + ".end")));
  for (let i = 0; i < want.engines; i++) check(id, `engine.${i}`, names.includes(`engine.${i}`));
  check(id, "lamps", names.some((n) => n.startsWith("lamp.")));

  for (const moved of [false, true]) {
    const when = moved ? "parts moved" : "at rest", tris = triangles(root, moved);
    const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
    for (const [, ...ps] of tris) for (const p of ps) for (let i = 0; i < 3; i++) { lo[i] = Math.min(lo[i], p[i]); hi[i] = Math.max(hi[i], p[i]); }
    const [a, b] = want.envelope;
    check(id, `${when}: inside the envelope`, lo.every((v, i) => v >= a[i] - ENVELOPE) && hi.every((v, i) => v <= b[i] + ENVELOPE),
      `X ${lo[0].toFixed(2)}..${hi[0].toFixed(2)}, Y ${lo[1].toFixed(2)}..${hi[1].toFixed(2)}, Z ${lo[2].toFixed(2)}..${hi[2].toFixed(2)}`);
    const free = { "the hold": want.hold, ...want.places };
    if (moved) want.way.forEach((w, i) => { free[`way in ${i + 1}`] = w; });
    for (const [name, space] of Object.entries(free)) {
      const hit = tris.filter((t) => touches(t, above(space)));
      check(id, `${when}: ${name} is free`, !hit.length, hit.length ? `${hit.length} triangles of ${[...new Set(hit.map((h) => h[0]))]}, one at ${hit[0][1].map((v) => v.toFixed(2))}` : "");
    }
  }

  const [f0, f1] = want.hold, thirds = [0.12, 0.5, 0.88].map((k) => f0[2] + (f1[2] - f0[2]) * k);
  for (const moved of [false, true]) {
    const tris = triangles(root, moved), when = moved ? "parts moved" : "at rest";
    const seen = [
      ["nobody in the hold sees through the hull", thirds.flatMap((z) => leaks(tris, [f0[0] * 0.55, 1.7, z], 800, { open: moved }))],
      ["nobody outside sees through a face", thirds.flatMap((z) => leaks(tris, [0, 5, z], 800, { far: 300 }))],
    ];
    for (const [what, bad] of seen) check(id, `${when}: ${what}`, !bad.length, `${bad.length} of 2400 rays; ${bad.slice(0, 5).join("; ")}`);
  }

  const car = vehicles.find((v) => v.id === id);
  if (!car) { check(id, "a row in vehicles.json", id.endsWith(".lod1")); continue; }
  const rooms = car.hull.rooms.map((r) => [r.center.map((v, i) => v - r.half[i]), r.center.map((v, i) => v + r.half[i])]);
  check(id, "no solid is turned", car.hull.rooms.every((r) => !r.pitch));
  const [ea, eb] = want.envelope;
  check(id, "solids inside the envelope", rooms.every(([lo, hi]) => lo.every((v, i) => v >= ea[i] - ENVELOPE) && hi.every((v, i) => v <= eb[i] + ENVELOPE)));
  for (const [name, space] of [["the hold", want.hold], ...want.way.map((w, i) => [`way in ${i + 1}`, w])])
    check(id, `no solid in ${name}`, !rooms.some((r) => meet(r, space)));
  // Who walks in stands on the floor, and stops where the wall is: seen from the middle of the hold, 1 m up.
  const open = triangles(root, true), [h0, h1] = want.hold;
  let worst = 0, floor = 0;
  for (let z = h0[2] + 0.5; z < h1[2]; z += 1) {
    for (const s of [-1, 1]) {
      const m = ray(open, [0, 1, z], [s, 0, 0]), r = rayBoxes(rooms, [0, 1, z], [s, 0, 0]);
      if (m !== r) worst = Math.max(worst, Math.abs(m - r));     // both see out where a hatch is open
    }
    for (let x = h0[0] + 0.5; x < h1[0]; x += 1.5) floor = Math.max(floor, Math.abs(rayBoxes(rooms, [x, 1, z], [0, -1, 0]) - 1));
  }
  check(id, "the walls' solids are at the walls", worst < 0.7, `at most ${worst.toFixed(2)} m apart`);
  check(id, "the floor's solid is the floor", floor < 1e-6);
  for (const s of want.ends) {
    const m = ray(open, [0.9, 1, 0], [0, 0, s]), r = rayBoxes(rooms, [0.9, 1, 0], [0, 0, s]);
    check(id, "the bulkhead's solid is at the bulkhead", Math.abs(m - r) < 0.3, `model ${m.toFixed(2)}, solid ${r.toFixed(2)}`);
  }
}
// The lots (docs/INTERPLANETARY.md "What is drawn"): so high that they fit a rack, and any number of crates looks whole.
const LOTS = {
  "struct.freight.lot": { envelope: box([-1.2, 1.2], [0, 1.5], [-0.57, 0.57]), crates: true },
  "struct.freight.heavy": { envelope: box([-2.2, 2.2], [0, 2.8], [-6, 6]), crates: false },
};
let lots = 0;
for (const row of manifest.assets) {
  const kind = Object.keys(LOTS).find((k) => row.id.startsWith(k));
  if (!kind) continue;
  lots++;
  const { envelope: [a, b], crates } = LOTS[kind], id = row.id, tris = triangles((await io.read(resolve(art, row.file))).getRoot(), false);
  const all = (f, i) => f(...tris.flatMap((t) => [t[1][i], t[2][i], t[3][i]]));
  const lo = [0, 1, 2].map((i) => all(Math.min, i)), hi = [0, 1, 2].map((i) => all(Math.max, i));
  check(id, "inside the envelope, on the floor", lo.every((v, i) => v >= a[i] - ENVELOPE) && hi.every((v, i) => v <= b[i] + ENVELOPE) && Math.abs(lo[1]) < 0.01,
    `${lo.map((v) => v.toFixed(2))} to ${hi.map((v) => v.toFixed(2))}`);
  const crate = (n) => tris.filter((t) => t[0] === `part.crate.${n}`), low = (n) => Math.min(...crate(n).flatMap((t) => [t[1][1], t[2][1], t[3][1]]));
  if (!crates) continue;
  const six = [1, 2, 3, 4, 5, 6];
  check(id, "part.crate.1 to 3 stand on the pallet, 4 to 6 on them", six.every((n) => crate(n).length > 0 && (n <= 3) === (low(n) < 0.3)));
  for (const n of six) {
    const bad = leaks(tris.filter((t) => !t[0].startsWith("part.crate.") || +t[0].slice(11) <= n), [0, 0.5, 0], 400, { far: 20 });
    check(id, `nobody sees through it with ${n} crates`, !bad.length, `${bad.length} of 400 rays; ${bad.slice(0, 3).join("; ")}`);
  }
}
console.log(failed ? `freighters: ${failed} FAILED` : `freighters: ${ships} ships and ${lots} lots, all as the contract says`);
process.exit(failed ? 1 : 0);
