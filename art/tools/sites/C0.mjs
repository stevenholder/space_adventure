/**
 * Haven Lock, the Compact's capital (docs/visual/frontier/capitals/C0-plan.webp, districts.json "C"):
 * lays it out, checks it, writes server/data/frontier/sites/C0.json.
 *
 * node art/tools/sites/C0.mjs [--ground=<file of heights>] [--force]
 */
import fs from "node:fs";
import { edges } from "./edges.mjs";
import { Town, along, turn } from "./town.mjs";

const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}`))?.split("=")[1] ?? (process.argv.includes(`--${k}`) ? "yes" : null);
const t = new Town("C0", "compact", { r: 400, floor: ["paving", "paving_small", "yard", "walk", "walk_in", "walk_out", "terrace", "terrace_steps", "terrace_corner", "quay", "stage", "pad", "lock"] });
const at = (deg, r) => [r * Math.sin(deg * Math.PI / 180), r * Math.cos(deg * Math.PI / 180)];
let seed = 7;
const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647, pick = (l) => l[Math.floor(rnd() * l.length)];

function heights(file) {
  const raw = fs.readFileSync(file), g = new Float32Array(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.length)), n = Math.sqrt(g.length), step = 2 * t.r / (n - 1);
  return (e, z) => { const x = Math.min(n - 1.001, Math.max(0, (e + t.r) / step)), y = Math.min(n - 1.001, Math.max(0, (z + t.r) / step)), i = Math.floor(x), j = Math.floor(y), a = x - i, b = y - j; return (g[j * n + i] * (1 - a) + g[j * n + i + 1] * a) * (1 - b) + (g[(j + 1) * n + i] * (1 - a) + g[(j + 1) * n + i + 1] * a) * b; };
}

// ---- the ground -------------------------------------------------------------------------------------------
t.pad(-146, -146, 146, 146, 0);
const rows = [158, 188, 218];                             // the feet of the north terraces' three walls
rows.forEach((z, k) => t.pad(-218, z + 6.2, -94, k < 2 ? rows[k + 1] - 1 : 246, 4 * k + 4));
t.pad(90, 166.2, 202, 189, 4);                            // Beacon court: the plaza, then the Citadel's terrace
t.pad(90, 196.2, 206, 252, 8);
t.pad(-280, 38, -184, 116, 3);                            // Rescue garage
t.pad(172, 40, 270, 122, 4);                              // Port exchange
t.pad(-284, -122, -180, -36, 2);                          // Desalination
t.pad(-300, -30, -146, 30, 0);                            // the west road's houses
t.pad(-182, -231, -86, -146, 0);                          // Clinic
t.pad(-134, -231, 72, -146, 0);                           // the harbour front
t.pad(70, -228, 152, -174, 2);                            // Pilot house
t.pad(184, -144, 250, -76, 2);                            // Gate beacons
t.pad(140, -72, 232, -10, 0);                             // the way to the storm gate
// The tidal basin opens into the lake in the south-west; the storm gate shuts it off from the inlet, which
// stands higher. Under the gate's deck the ground stays: the core of the dam.
const shore = (pts) => pts.flatMap((a, i) => { const b = pts[i + 1]; if (!b) return [a]; const n = Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) / 14); return Array.from({ length: Math.max(1, n) }, (_, k) => [a[0] + (b[0] - a[0]) * k / Math.max(1, n) + (k ? 9 * (rnd() - 0.5) : 0), a[1] + (b[1] - a[1]) * k / Math.max(1, n) + (k ? 9 * (rnd() - 0.5) : 0)].map((v) => Math.round(v * 10) / 10)); });
// (The generator raises a lip round each cut in turn: the basin, lower, comes last. A bank rises 2.5 to 1 from the line.)
t.cut.push({ polygon: [[231.6, -27.6], [232, -16], ...shore([[236, -4], [262, 34], [298, 60], [350, 72], [392, 60], [398, 34], [362, 8], [322, -8], [315, -20]]), [314.4, -27.6]], depth: -12, water: -5.5 });
t.cut.push({ polygon: [...shore([[-330, -330], [-292, -262], [-250, -240]]), [-226, -238], [-150, -235.3], [72, -235.3], [132, -238], ...shore([[191, -222], [252, -164], [250, -96], [233, -66]]), [231.6, -48.3], [314.4, -48.3], ...shore([[314.4, -66], [320, -104], [352, -146], [342, -206], [296, -270], [226, -326], [140, -374], [40, -404], [-70, -432], [-170, -470], [-260, -490]]), [-360, -440]], depth: -13, water: -9 });
t.cut.push({ points: [[225, -39], [322, -39]], width: 15, depth: -1.1 });   // its round ends stay under the deck of the lock (214 to 332)

// Homes along the lanes, each on a pad of its own: found once by --grow, kept beside this file.
const grown = new URL("./C0.homes.json", import.meta.url), more = !arg("grow") && fs.existsSync(grown) ? JSON.parse(fs.readFileSync(grown)) : [];
const sizes = { home: [13, 12.4], villa: [17, 13.4], row: [22, 12.4], flats: [23, 15.6] };
for (const [id, e, n, yaw, h] of more) t.level.push({ east: e, north: n, width: sizes[id][0] + 2, depth: sizes[id][1] + 3, height: h, yaw });

// ---- roads ------------------------------------------------------------------------------------------------
const W = 8;
t.known(13, [[-380, 0], [-131, 0]]);
t.known(13, [[131, 0], [146, 0], [198, -41], [380, -41]]);
t.known(3, [[0, 119], [0, 225], [29, 331]]);
t.road(13, Array.from({ length: 33 }, (_, i) => [...at(11.25 * i, 131), 0]), 0);
t.lines.forEach((l) => { l.main = l.width === 13; });
t.known(13, [[-124, 0], [124, 0]]);                      // the avenue through the landing: paved with pieces
t.known(8, [[0, -10], [0, -10.1]]);
const links = {
  terraces: t.road(W, [[-83, 101, 0], [-86, 130, 1], [-90, 152, 3], [-100, 164.5, 4], [-124, 164.5, 4]]),
  row0: t.road(W, [[-124, 164.5, 4], [-212, 164.5, 4]], 0),
  west: t.road(W, [[-212, 164.5, 4], [-226, 165, 4.4], [-230, 180, 6], [-226, 194, 7.6], [-212, 194.5, 8]]),
  row1: t.road(W, [[-212, 194.5, 8], [-104, 194.5, 8]], 0),
  east: t.road(W, [[-104, 194.5, 8], [-86, 195, 8.6], [-82, 210, 10], [-86, 224, 11.4], [-104, 224.5, 12]]),
  row2: t.road(W, [[-104, 224.5, 12], [-212, 224.5, 12]], 0),
  upper: t.road(W, [[-82, 209, 10], [-62, 220, 8.6], [-30, 231, 4], [0, 234, .4], [26, 235, 1.6], [66, 241, 6.2], [92, 246, 8], [198, 246, 8]]),
  court: t.road(W, [[78, 105, 0], [82, 130, 1.4], [86, 156, 3.6], [98, 170, 4], [196, 170, 4]]),
  hill: t.road(W, [[196, 170, 4], [214, 168, 4], [218, 146, 4], [208, 120, 4], [190, 114, 4]]),
  garage: t.road(W, [[-124, 42, 0], [-150, 56, 1], [-178, 70, 3], [-196, 76, 3], [-262, 76, 3]]),
  back: t.road(W, [[-262, 76, 3], [-275, 82, 3], [-277, 106, 3], [-266, 134, 3.4], [-246, 156, 4.4], [-229, 178, 5.8]]),
  port: t.road(W, [[124, 42, 0], [150, 58, 1.6], [172, 60, 3.6], [190, 54, 4], [262, 54, 4]]),
  store: t.road(W, [[172, 60, 3.6], [177, 74, 4], [176, 104, 4], [190, 114, 4], [262, 114, 4]]),
  desal: t.road(W, [[-126, -43, 0], [-150, -51, .8], [-174, -62, 2], [-187, -70, 2], [-187, -110, 2]]),
  clinic: t.road(W, [[-77, -106, 0], [-100, -140, 0], [-112, -162, 0], [-124, -170, 0], [-172, -170, 0]]),
  slips: t.road(W, [[-23, -129, 0], [-30, -160, 0], [-34, -190, 0], [-34, -207, 0]]),
  harbour: t.road(10, [[-172, -170, 0], [-178, -190, 0], [-170, -210, 0], [-150, -211, 0], [-34, -211, 0], [64, -211, 0]], 1),
  pilot: t.road(W, [[60, -116, 0], [70, -146, 0], [82, -170, .8], [100, -181, 2], [118, -186, 2], [121, -200, 2], [121, -222, 2]]),
  shore: t.road(W, [[64, -211, 0], [76, -204, .3], [80, -190, .6], [82, -170, .8]]),
  gate: t.road(W, [[114, -64, 0], [150, -84, 1], [180, -98, 2], [200, -106, 2], [203, -136, 2]]),
};

// ---- what the landing has already: its nodes, its services' people -----------------------------------------
for (const [def, e, n] of [["ice", 38.823, 144.889], ["silica", 115.966, 115.966], ["ore.iron", 171.935, 46.07], ["ore.copper", 144.889, -38.823], ["wreck", 115.966, -115.966], ["crystal", 46.07, -171.935],
  ["ice", -38.823, -144.889], ["silica", -115.966, -115.966], ["ore.iron", -171.935, -46.07], ["ore.copper", -144.889, 38.823], ["wreck", -115.966, 115.966], ["crystal", -46.07, 171.935]]) {
  t.nodes.push({ def: `node.${def}`, east: e, north: n, grade: 3 });
  t.keep.push({ e, n, r: 6 });
}

// ---- the landing: an arcade ring, the avenue, pads, services, the terminal ---------------------------------
const gates = [0, 90, 180, 270];
for (let i = 0; i < 32; i++) {
  const a = 11.25 * (i + 0.5);
  if (gates.some((g) => Math.abs(((a - g + 540) % 360) - 180) < 12)) continue;
  t.add([3, 12, 19, 28].includes(i) ? "arc_steps" : "arc", ...at(a, 96), a + 180, 0, { with: "ring" });
}
for (const [e, n, y] of [[-98, 0, 270], [98, 0, 90], [0, -98, 180]]) t.add("portal", e, n, y, 0);
for (let e = -96; e <= 96; e += 16) t.add("yard", e, 0, 90, 0);
const tileset = new Map();
for (let e = -100; e <= 100; e += 8) for (let n = -100; n <= 100; n += 8) {
  const far = Math.hypot(Math.abs(e) + 4, Math.abs(n) + 4), gate = Math.min(Math.abs(e), Math.abs(n)) < 20 && Math.max(Math.abs(e), Math.abs(n)) < 104;
  if (Math.abs(n) < 8 || (far > 100 && !gate)) continue;
  tileset.set(`${e},${n}`, [e, n]);
}
pave(tileset);
/** Tiles of 8 m, joined to 16 where four lie together. */
function pave(tiles, h = 0) {
  for (const [k, [e, n]] of tiles) {
    if (!tiles.has(k)) continue;
    const four = [[e, n], [e + 8, n], [e, n + 8], [e + 8, n + 8]].map((q) => q.join());
    if (four.every((q) => tiles.has(q))) { four.forEach((q) => tiles.delete(q)); t.add("paving", e + 4, n + 4, 0, h); } else { tiles.delete(k); t.add("paving_small", e, n, 0, h); }
  }
}
function paveArea(e0, n0, e1, n1, h) { const m = new Map(); for (let e = e0 + 4; e < e1; e += 8) for (let n = n0 + 4; n < n1; n += 8) m.set(`${e},${n}`, [e, n]); pave(m, h); }

for (const n of [31, 61, 91]) t.add("pad", 0, n, 0, 0);
t.add("pad", -34, 60, 0, 0);
for (const [e, n] of [[0, 31], [0, 61], [0, 91], [-34, 60]]) t.keep.push({ e, n, r: 14 });
t.add("services", 0, -13.2, 0, 0);
t.add("memorial", 0, -29, 0, 0);
t.add("tower", 0, -46, 0, 0);
t.add("terminal", -60, 27, 90, 0);
t.add("stop", -55, 60, 90, 0);
t.add("store", 59.5, 43, 270, 0);
t.add("crane", 68, 13.5, 270, 0);
t.add("flats", -45, -34, 90, 0);
t.add("row", 45, -36, 270, 0);
t.add("row", -34, -68, 26, 0);
t.add("flats", 35, -69, 332, 0);
t.add("villa", 66, -22, 270, 0);
t.add("villa", -68, -20, 60, 0);
for (const [e, n, y] of [[79, 14, 0], [79, 17, 0], [86, 14, 0], [79, 20.4, 0], [80, 26, 90], [83, 26, 90]]) t.add((e + n) % 2 ? "container" : "container_pale", e, n, y, 0);
t.add("truck", 48, 17, 200, 0);
t.add("cart", -36, 41, 30, 0); t.add("cart", -40, 38, 120, 0); t.add("cart", 14, -33, 60, 0);

// ---- North terraces: three streets of homes, one over the other ---------------------------------------------
const homes = [["home", "villa", "home", "flats", "home", "villa"], ["villa", "home", "flats", "home", "row", "home"], ["home", "flats", "home", "villa", "home", "home"]];
rows.forEach((z, k) => {
  const h = 4 * k;
  for (let i = 0; i < (k ? 10 : 9); i++) { const e = -210 + 12 * i, steps = i === [2, 7, 3][k] || i === [6, 3, 8][k]; t.add(steps ? "terrace_steps" : "terrace", e, z - (steps ? 3.4 : 0), 180, h); }   // the stairs stand out of the wall: their head stays off the street
  let e = -211;
  for (const id of homes[k]) { const w = { home: 12, villa: 16, flats: 22, row: 21 }[id]; t.add(id, e + w / 2 + 1, z + (id === "flats" ? 18.6 : 17), 180, h + 4); e += w + 4.4; }
});

// ---- Beacon court: the Citadel over its plaza, the council's rotunda -----------------------------------------
for (let i = 0; i < 9; i++) { if (i) t.add(i === 4 ? "terrace_steps" : "terrace", 98 + 12 * i, 160, 180, 0); t.add(i === 4 || i === 1 ? "terrace_steps" : "terrace", 98 + 12 * i, 190, 180, 4); }
t.add("citadel", 146, 220, 180, 8);
t.add("rotunda", 190, 217, 180, 8);
t.add("flats", 104, 214, 180, 8);
paveArea(96, 174.5, 200, 190.5, 4);
paveArea(116, 197, 180, 205, 8);
for (const e of [126, 166]) t.add("pool", e, 181.5, 0, 4);
for (const e of [138, 154]) { t.add("flagpole", e, 178, 180, 4); t.add("lantern", e, 200.5, 180, 8); t.add("lantern", e, 185, 180, 4); }
for (const e of [104, 114, 178, 188]) t.add("planter_tree", e, 181.5, 0, 4);

// ---- Rescue garage: two halls about a yard ------------------------------------------------------------------
t.add("garage", -236, 98, 180, 3);
t.add("store", -242, 55, 0, 3);
t.add("flats", -209, 55, 0, 3);
t.add("home", -207, 97, 180, 3);
for (const e of [-256, -240, -224]) t.add("yard", e, 76, 0, 3);
t.add("truck", -262, 92, 180, 3); t.add("truck", -262, 62, 0, 3);
for (const [e, n] of [[-262, 50], [-262, 46.8], [-262, 53.2]]) t.add("container", e, n, 0, 3);
t.add("checkpoint", -192, 60.6, 90, 3);

// ---- Port exchange: the market under its dome, stalls before it -----------------------------------------------
t.add("market", 236, 86, 180, 4);
t.add("store", 197.2, 94, 0, 4);
paveArea(192, 58.5, 264, 66.5, 4);
for (let i = 0; i < 6; i++) t.add("stall", 206 + 5.2 * i + (i > 2 ? 12 : 0), 61.5, 180, 4);
for (let i = 0; i < 5; i++) t.add("stall", 204 + 11 * i, 47.5, 0, 4);
t.add("truck", 216, 108, 90, 4);

// ---- Desalination: four tanks, their pumps, the pipes between --------------------------------------------------
t.add("desal", -210, -78, 90, 2);
for (const e of [-241, -264]) for (const n of [-58, -83]) t.add("tank", e, n, 0, 2);
for (let i = 0; i < 5; i++) t.add("pipes", -229.4, -54 - 8 * i, 90, 2);
t.add("flats", -246, -110, 0, 2);
t.add("store", -206, -112, 90, 2);
t.add("container_pale", -188, -44, 0, 2);

// ---- the west road: homes over shops ----------------------------------------------------------------------------
[["row", -160], ["villa", -182], ["row", -203], ["flats", -228], ["home", -250], ["home", -268]].forEach(([id, e], i) => { t.add(id, e, 16 + (id === "flats" ? 1 : 0), 180, 0); t.add(["villa", "row", "home", "row", "villa", "home"][i], [-158, -180, -200, -221, -244, -262][i], -16.4, 0, 0); });

// ---- Clinic --------------------------------------------------------------------------------------------------------
t.add("clinic", -134, -190, 0, 0);
t.add("flats", -104, -192, 0, 0);
t.add("pool", -140, -156, 0, 0);
t.add("home", -161, -190, 0, 0);

// ---- the harbour: slips, quays, stages, the cutter at her berth ----------------------------------------------------
t.add("slips", -92.4, -234, 180, 0);
t.add("slips", -54, -234, 180, 0);
t.add("quay", -73.2, -234.5, 180, 0);
for (let i = 0; i < 4; i++) t.add(i === 1 ? "quay_steps" : "quay", -111.6 - 12 * i, -234.5, 180, 0);
for (let i = 0; i < 10; i++) t.add(i === 6 ? "quay_steps" : "quay", -34.8 + 12 * i, -234.5, 180, 0);
for (const [e, n, y] of [[37.2, -246.4, 90], [37.2, -262.4, 90], [37.2, -278.4, 90], [48.2, -262, 0], [64.2, -262, 0], [48.2, -283.4, 0], [26.2, -283.4, 0],
  [-123.6, -246.4, 90], [-123.6, -262.4, 90], [-134.6, -267.4, 0], [-150.6, -267.4, 0], [26.2, -241.9, 0], [10.2, -241.9, 0], [-5.8, -241.9, 0], [-21.8, -241.9, 0]]) t.add("stage", e, n, y, 0);
t.add("cutter", 0, -249.6, 90, -9);
for (const [e, n, y] of [[54, -255.6, 90], [62, -268.4, 270], [50, -289.8, 90], [22, -277.2, 270], [-146, -273.4, 90], [-138, -261.4, 270], [-112, -258, 180]]) t.add("lifeboat", e, n, y, -9);
for (const [e, n] of [[-20, -300], [90, -280], [150, -262], [-90, -290], [206, -250]]) t.add("buoy", e, n, 0, -9);
t.add("crane", 20, -225, 180, 0);
t.add("store", 6, -194, 180, 0);
for (const [e, n, y, c] of [[-18, -222, 0, ""], [-18, -225, 0, "_pale"], [-11, -222, 0, "_pale"], [-11, -225, 0, ""], [-26, -223, 90, ""], [34, -224, 90, "_pale"], [37, -224, 90, ""], [44, -222, 0, ""]]) t.add("container" + c, e, n, y, 0);
t.add("truck", 58, -222, 260, 0);
t.add("row", -66, -191, 180, 0) && 0;
t.add("villa", 38, -193, 180, 0);

// ---- Pilot house ------------------------------------------------------------------------------------------------------
t.add("pilot", 100, -205, 90, 2);
t.add("villa", 139, -186, 270, 2);
t.add("home", 138, -204, 270, 2);

// ---- Gate beacons, the storm gate and its approach ------------------------------------------------------------------------
t.add("beacon", 224, -124, 270, 2);
t.add("store", 226, -94, 270, 2);
t.add("home", 190.4, -124, 90, 2);
t.add("portal", 212, -41, 270, 0);
t.add("lock", 273, -41, 0, 0);

// ---- homes along the loop road, wherever there is room ------------------------------------------------------------------------
t.keepDoors();
for (const [id, e, n, yaw, h] of more) t.add(id, e, n, yaw, h);
t.keepDoors();
const ringed = [];
for (const r of [151, 152]) for (let a = 0; a < 360; a += 2.5) {
  const id = ["home", "villa", "row", "home", "villa"][ringed.length % 5], [e, n] = at(a, r);
  if (!t.onPad(...at(a, r + 6), 1) && r + 6 > 156) continue;
  if (t.tryAdd(id, e, n, a + 180, 0.1, 2.2, 1.2)) ringed.push(a);
}
t.keepDoors();
if (arg("grow")) {
  const g = heights(arg("ground")), found = [], free = (e, n, yaw, id) => {
    const [w, d] = sizes[id], hs = [];
    for (let a = -1; a <= 1; a += 0.5) for (let b = -1; b <= 1.4; b += 0.4) { const [x, z] = turn(yaw, a * (w / 2 + 1), b * (d / 2 + 1)); hs.push(g(e + x, n + z)); if (g(e + x, n + z) < -4) return null; }
    const lo = Math.min(...hs), hi = Math.max(...hs), [x, z] = turn(yaw, 0, d / 2 + 2), h = Math.round(g(e + x, n + z) * 10) / 10;
    return hi - lo < 3.4 && Math.abs(h - (lo + hi) / 2) < 1.6 && !t.level.some((l) => l.width < 140 && Math.abs(l.height - h) > 0.7 && Math.abs(e - l.east) < l.width / 2 + w / 2 + 4 && Math.abs(n - l.north) < l.depth / 2 + w / 2 + 4) ? h : null;
  };
  const lanes = t.lines.filter((l) => l.width < 13 && l.width > 3);
  const spots = [];
  for (const l of lanes) for (const [e, n, , yaw] of along(l.points, 3)) for (const s of [1, -1]) spots.push([e, n, yaw, s, l.width / 2]);
  for (const a of along([[-300, 0], [-131, 0]], 3)) for (const s of [1, -1]) spots.push([a[0], a[1], a[3], s, 7]);
  for (const a of along([[146, 0], [198, -41]], 3)) for (const s of [1, -1]) spots.push([a[0], a[1], a[3], s, 7]);
  for (const deep of [0, 21]) for (const [e, n, yaw, s, half] of spots) {
    const id = ["home", "villa", "home", "row", "home", "flats", "villa"][found.length % 7], off = half + 3.2 + sizes[id][1] / 2 + deep, [x, z] = turn(yaw, s * off, 0), y = Math.round(yaw - s * 90), h = free(e + x, n + z, y, id);
    if (h === null || Math.hypot(e + x, n + z) < 142 || (deep && found.length > 60)) continue;
    if (t.tryAdd(id, e + x, n + z, y, h, deep ? 4 : 2.6, 1.6)) found.push([id, ...[e + x, n + z].map((v) => Math.round(v * 10) / 10), ((y % 360) + 360) % 360, h]);
  }
  fs.writeFileSync(grown, "[\n" + found.map((f) => " " + JSON.stringify(f)).join(",\n") + "\n]\n");
  console.log(`${found.length} homes grown`);
}

// ---- pavements round the loop, not across its side roads --------------------------------------------------------------------------
const side = t.lines.filter((l) => !(l.width === 13 && l.points.length === 33));
const crossed = (e, n, by) => side.some((l) => along(l.points, 2).some((q) => Math.hypot(q[0] - e, q[1] - n) < l.width / 2 + by));
for (let i = 0; i < 48; i++) {
  const a = 7.5 * i;
  if (![-3.5, 0, 3.5].some((d) => crossed(...at(a + d, 122.6), 2.4))) t.add("walk_in", ...at(a, 122.6), a, 0);
  if (![-3.5, 0, 3.5].some((d) => crossed(...at(a + d, 139.4), 2.4))) t.add("walk_out", ...at(a, 139.4), a, 0);
}

// ---- streets dressed: lamps, trees, benches, signs, heather --------------------------------------------------------------------------
for (const p of t.put.filter((p) => /terrace_steps/.test(p.id))) t.keep.push({ r: 7.4, e: p.east, n: p.north });   // no lamp in a stair
for (const s of [-1, 1]) for (let e = -90; e <= 88; e += 16) t.tryAdd((e + 90) % 32 ? "lamp" : "lantern", e + 4, s * 8.6, s > 0 ? 180 : 0, 0, 0.2, 0.5);
for (const l of t.lines.slice(3)) {
  if (l.width === 13 && l.points.length === 2) continue;
  const line = along(l.points, 11);
  line.forEach(([e, n, h, yaw], i) => {
    const s = i % 2 ? 1 : -1, off = l.width / 2 + 1.1, [x, z] = turn(yaw, s * off, 0), [u, w] = turn(yaw, -s * (off + 1.4), 0);
    if (!(i % 2)) { const [x1, z1] = turn(yaw, s * (off - 0.6), 0); t.tryAdd("lamp", e + x, n + z, yaw - s * 90, h, 0.2, 0.6) ?? t.tryAdd("lamp", e + x1, n + z1, yaw - s * 90, h, 0.1, 0.3); }
    else if (i % 4 === 1) t.tryAdd("sapling", e + u, n + w, yaw * 7, h, 0.5, 1);
  });
}
for (const [e, n] of [[-20, 24], [20, 24], [-20, 44], [20, 46], [20, 76], [-16, 77], [-14, -36], [14, -40], [-24, -52], [24, -52], [-62, -46], [64, -44], [-14, -62], [14, -62], [-80, 60], [38, 78], [-38, 80], [84, 40]]) t.tryAdd("planter_tree", e, n, 0, 0, 0.6, 1.5);
for (let e = -78; e <= 78; e += 13) for (let n = -78; n <= 78; n += 13) if (Math.abs(n) > 11 && Math.hypot(e, n) < 86 && !(n > 0 && Math.abs(e) < 30)) t.tryAdd((e + n) % 3 ? "planter_tree" : "planter", e + 4 * rnd() - 2, n + 4 * rnd() - 2, 0, 0, 2.2, 3);
for (const [e, n, y] of [[-26, 14, 0], [26, 14, 0], [-10, -22, 180], [-16, -58, 45], [22, -28, 270], [-24, -26, 90], [-60, -58, 40], [58, -56, 320], [34, 30, 270], [38, 60, 90], [-26, -84, 20], [26, -84, 340], [-80, 14, 0], [40, -14, 0], [-40, -14, 0]]) t.tryAdd("planter", e, n, y, 0, 0.5, 1);
for (const [e, n, y] of [[-26, -40, 60], [-23, -46, 70], [26, -36, 280], [24.5, -44, 280], [26, 40, 270], [27, 46, 270], [-22, -14, 0], [22, -14, 0], [27, -13, 0], [-27.4, -13, 0]]) t.tryAdd("stall", e, n, y, 0, 0.6, 1);
for (const [e, n, y] of [[-88, 10, 0], [88, -10, 0], [10, -86, 90], [-120, 9, 0], [118, 9, 0], [-92, 150, 0], [74, 116, 0], [-40, -140, 0]]) t.tryAdd("sign", e, n, y, undefined, 0.3, 0.4);
for (const [e, n, y] of [[-12, -90, 90], [12, -90, 90], [-24, 88, 0], [24, 88, 0], [24, 20, 0]]) t.tryAdd("bollards", e, n, y, 0, 0.3, 0.3);
for (const [e, n, y] of [[-74, -8.8, 0], [74, 8.9, 180], [-16, 8.9, 180], [16, 8.9, 180]]) t.tryAdd("flagpole", e, n, y, 0, 0.3, 0.5);
// Rails where the ground falls away, rocks at the shore.
for (const [e0, n0, e1, n1] of [[196, 42, 260, 42], [152, -200, 152, -222], [96, -230, 148, -230], [188, -144, 246, -144], [246.4, -140, 246.4, -84]]) for (const [e, n, , yaw] of along([[e0, n0], [e1, n1]], 8).slice(0, -1)) { const [x, z] = turn(yaw, 0, 4); t.tryAdd("railing", e + x, n + z, yaw + 90, undefined, 0, 0.5); }
// What is left over grows: heather, gold grass, trees; never on paving or a road.
const paved = t.put.filter((p) => t.isFloor(p) && !/walk_|lock|stage/.test(p.id)).map((p) => [p, { yard: 8, paving: 8, paving_small: 4, pad: 13, terrace: 7, terrace_steps: 7, quay: 6 }[p.id.split(".").at(-1)] ?? 6]);
const ground = arg("ground") ? heights(arg("ground")) : (e, n) => t.height(e, n);
const flat = (e, n, by) => { const h = [[0, 0], [by, 0], [-by, 0], [0, by], [0, -by]].map(([a, b]) => ground(e + a, n + b)); return Math.max(...h) - Math.min(...h) < by * 0.9 && Math.min(...h) > -3.5; };
const open = (e, n, by) => (Math.hypot(e, n) > 142 + by || (Math.hypot(e, n) > 101.5 + by && Math.hypot(e, n) < 120.4 - by)) && !paved.some(([p, r]) => Math.abs(p.east - e) < r + by && Math.abs(p.north - n) < r + by) && t.toRoad(e, n) > by && !(n < -226) && flat(e, n, by + 1);
// Two places of the map lie at the foot of the city, with the way to one of them (sites/hamlet-09.json, farm-18.json).
for (const [e, n, r] of [[-231, 291, 34], [-222, 322, 30], [-364, -21, 32], [-368, 0, 8], ...along([[-243, 168], [-241, 196], [-237, 232], [-231, 291]], 6).map(([a, b]) => [a, b, 6])]) t.keep.push({ e, n, r });
const planted = [], grow = (id, e, n, room) => {
  if (!open(e, n, room) || t.keep.some((k) => k.r && Math.hypot(e - k.e, n - k.n) < room + 5) || planted.some((q) => Math.hypot(q[0] - e, q[1] - n) < q[2] + room)) return false;
  const h = Math.round((ground(e, n) - 0.05) * 100) / 100, near = { id: t.full("planter_tree"), east: e, north: n, yaw: 0, height: h };
  // A grove needs its whole circle, so ask for a ring of planters.
  for (const [a, b] of room > 3 ? [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1], [0.7, 0.7], [-0.7, 0.7], [0.7, -0.7], [-0.7, -0.7]] : [[0, 0]]) if (!t.fits({ ...near, east: e + a * room * 0.75, north: n + b * room * 0.75 }, 0.3, 0.6)) return false;
  t.add(id, e, n, Math.floor(rnd() * 360), h);
  planted.push([e, n, room]);
  return true;
};
for (const [id, room, most, tries] of [["grove", 4.6, 260, 24000], ["shrubs", 3, 330, 16000], ["heath", 1.9, 420, 16000]]) for (let i = 0, k = 0; i < tries && k < most; i++) {
  const ring = i % 5 === 0, [e, n] = ring ? at(360 * rnd(), 104 + 14 * rnd()) : [-310 + 590 * rnd(), -228 + 500 * rnd()];
  if (Math.hypot(e, n) > 318) continue;
  if (grow(room > 4 ? pick(["grove", "grove", "grove_low"]) : room > 2 ? id : pick(["heath", "heath", "tree", "sapling"]), e, n, room)) k++;
}
// Rock where the shore was cut, half in the water.
for (const [e, n, , yaw] of along([[-226, -236], [-164, -234]], 9).concat(along([[84, -233], [132, -238], [192, -224], [254, -164], [252, -96], [240, -72]], 9), along([[238, -8], [264, 32], [296, 58]], 9), along([[312, -8], [316, -24]], 9), along([[318, -72], [324, -104], [366, -148]], 9))) {
  const e1 = e + 2 * (rnd() - 0.5), n1 = n + 2 * (rnd() - 0.5);
  t.tryAdd("rocks", e1, n1, Math.floor(rnd() * 360), Math.round(Math.max(-9.4, ground(e1, n1) - 0.6) * 10) / 10, 0.2, 2);
}

// ---- people -----------------------------------------------------------------------------------------------------------------------------
for (const [def, e, yaw] of [["npc.quartermaster", -13], ["npc.bank", -6.5], ["npc.workbench", 0], ["npc.forge", 6.5], ["npc.dispatcher", 13]].map((q) => [...q, 0])) t.person(def, [[e, -12.5, 0.08]], null, yaw);
const H = "npc.haven.";
t.person(H + "courier", [[-20, 6, 0], [-20, -20, 0], [20, -20, 0], [20, 6, 0]], [{ stop: 0, action: "deliver", face: [-20, -21.5, 0] }, { stop: 2, action: "load", face: [20, 8, 0] }]);
t.person(H + "breaker", [[29.4, -20, 0], [29.4, -56, 0], [18, -58, 0]], [{ stop: 1, action: "service", face: [18, -60, 0] }]);

// Whoever works stands where the pieces say so: to and fro at a machine, still at a post or up a floor.
t.map(ground);
const trade = { garage: ["millwright", "fitter", "tech"], store: ["stevedore", "sorter", "loader"], market: ["trader"], desal: ["tech", "controller", "belttech"], clinic: ["medic"], slips: ["bosun", "rigger", "fitter"], pilot: ["controller", "planner"], beacon: ["tech", "millwright"], terminal: ["steward", "yardmaster"], citadel: ["planner", "analyst", "steward"], lock: ["rigger", "bosun"] };
for (const p of [...t.put]) {
  const id = p.id.split(".").at(-1), who = trade[id];
  if (!who) continue;
  for (const [i, q] of [...t.points(p, "work")].entries()) {
    const def = H + who[i % who.length], [x, z] = turn(q.yaw, 0, 1.4);
    const back = [30, -30, 60, -60, 90, -90, 150, 180].flatMap((a) => [3, 2]. map((d) => turn(q.yaw + 180 + a, 0, d))).map(([a, b]) => [q.east + a, q.north + b]).find((b) => t.clear([q.east, q.north], b));
    if (Math.abs(q.height - p.height) > 0.3 || !back) t.person(def, [[q.east, q.north, q.height]], null, ((q.yaw % 360) + 360) % 360);
    else t.person(def, [[...back, q.height], [q.east, q.north, q.height]], [{ stop: 0, action: id === "market" ? "shop" : "service", face: [q.east + x, q.north + z, q.height] }]);
  }
}
for (const p of t.put.filter((p) => /[.]stall$/.test(p.id)).filter((_, i) => i % 2 === 0)) { const [x, z] = turn(p.yaw, 0.3, -1.1); if (t.clear([p.east + x, p.north + z], [p.east + x, p.north + z])) t.person(H + "trader", [[p.east + x, p.north + z, p.height + 0.08]], null, p.yaw); }
// And people on their way: there and back along pavements, streets and quays, with something to do at the ends.
const ring = (a, b, r) => Array.from({ length: Math.max(2, Math.round(Math.abs(b - a) / 6) + 1) }, (_, i, l) => at(a + (b - a) * i / Math.max(1, Math.round(Math.abs(b - a) / 6)), r));
const walks = [
  ["courier", ring(8, 28, 122.4)], ["custodian", ring(52, 66, 122.4)], ["runner", ring(100, 114, 122.4)], ["porter", ring(150, 166, 122.4)], ["planner", ring(196, 208, 122.4)], ["courier", ring(228, 240, 122.4)], ["steward", ring(276, 288, 122.4)], ["surveyor", ring(328, 344, 122.4)],
  ["porter", [[-26, 20], [-26, 40], [-38, 42]]], ["porter", [[-44, 34], [-43, 20], [-30, 12]]], ["loader", [[46, 38], [46, 22], [56, 18]]], ["stevedore", [[72, 20], [56, 24]]], ["handler", [[17, 34], [17, 58], [17, 72]]], ["handler", [[-18, 34], [-18, 70]]],
  ["trader", [[-16, 14], [16, 14]]], ["custodian", [[-6, -26], [-6, -38], [-6, -54]]], ["steward", [[9, -24], [9, -54]]], ["analyst", [[-60, -6.9], [-30, -6.9]]], ["planner", [[30, 7.2], [60, 7.2]]], ["runner", [[-84, 6.9], [-52, 6.9]]], ["courier", [[84, -7], [46, -7]]],
  ["botanist", [[118, 176], [134, 176], [134, 187]]], ["steward", [[160, 176], [174, 176]]], ["planner", [[146, 199], [128, 199]]], ["analyst", [[150, 199], [168, 199]]],
  ["grower", [[-176, 160.6], [-150, 160.6]]], ["runner", [[-140, 160.8], [-112, 160.8]]], ["custodian", [[-200, 190.8], [-160, 190.8]]], ["courier", [[-150, 190.8], [-116, 190.8]]], ["botanist", [[-196, 220.8], [-150, 220.8]]], ["runner", [[-140, 220.8], [-112, 220.8]]],
  ["trader", [[204, 58.6], [262, 58.6]]], ["porter", [[258, 49.4], [204, 49.4]]], ["courier", [[210, 66], [222, 66]]], ["loader", [[-222, 80], [-250, 80]]], ["fitter", [[-250, 70], [-220, 70]]],
  ["tech", [[-184, -76], [-184, -102]]], ["controller", [[-252, -70.6], [-234, -70.6]]], ["medic", [[-122, -176], [-140, -176]]], ["steward", [[-150, -175.4], [-166, -175.4]]],
  ["bosun", [[-20, -216.8], [-60, -216.8]]], ["stevedore", [[-4, -217.6], [30, -217.6]]], ["loader", [[-12, -230], [8, -230]]], ["rigger", [[30, -231], [50, -231]]], ["bosun", [[37.2, -244], [37.2, -276]]], ["rigger", [[44, -262], [68, -262]]], ["fitter", [[-18, -241], [18, -241]]], ["sampler", [[-123.6, -246], [-123.6, -266], [-150, -267]]],
  ["surveyor", [[210, -108], [210, -134]]], ["courier", [[324, -33], [282, -33], [224, -33]]],
  ["runner", [[-150, 8.4], [-216, 8.4]]], ["grower", [[-216, -8.6], [-150, -8.6]]], ["trader", [[-256, 8.4], [-222, 8.4]]], ["steward", [[-256, -8.6], [-222, -8.6]]],
];
let lost = 0;
for (const [who, way] of walks) {
  const ok = [];                                        // each stop moves aside a little where something stands
  for (const [e, n] of way) {
    const spots = [[0, 0], ...[0.6, 1.2, 1.8].flatMap((d) => [0, 45, 90, 135, 180, 225, 270, 315].map((a) => turn(a, 0, d)))].map(([a, b]) => [e + a, n + b]);
    const q = spots.find((q) => t.clear(ok.at(-1) ?? q, q));
    if (q) ok.push(q);
  }
  if (ok.length < 2) { lost++; continue; }
  const top = ([e, n]) => [e, n, t.m.g[t.m.at(e, n)]], last = ok.length - 2, act = { porter: "deliver", loader: "deliver", stevedore: "deliver", courier: "deliver", trader: "shop", }[who] ?? "service";
  t.person(H + who, ok.map(top), [...(act === "deliver" && last ? [{ stop: 0, action: "load", face: top(ok[0]) }] : []), { stop: last, action: act, face: top([ok.at(-1)[0] + 0.7, ok.at(-1)[1] + 1.2]) }]);
}
if (lost) console.log(`${lost} walks have no room`);
// The garrison: two at each gate of the ring, one of them on it; the storm gate, the garage, the harbour, the Citadel, the landing.
t.garrison([
  ["gunner", -98, 0, 270, 11], ["guard", -101.4, -8.2, 270, 0], ["gunner", 98, 0, 90, 11], ["guard", 101.4, 8.2, 90, 0], ["gunner", 0, -98, 180, 11], ["guard", 8.2, -101.4, 180, 0],
  ["guard", 142.4, 201.8, 180, 8], ["gunner", 146, 210.4, 180, 17.3], ["guard", 160, 214, 270, 8.08],
  ["gunner", 212, -41, 270, 11], ["guard", 208.6, -49.2, 270, 0], ["guard", 313, -33, 0, 0.14],
  ["guard", -244.6, 64.6, 0, 3], ["gunner", -248, 106.8, 180, 7.2],
  ["gunner", -84.8, -227.8, 180, 5], ["guard", 8.6, -203.6, 180, 0],
  ["guard", -30, -10.4, 0, 0], ["guard", 27.6, -10.4, 0, 0],      // on the landing, within sight of all the services
]);
t.join.push(["arc", "arc"], ["arc", "arc_steps"], ["lock", "portal"]);
t.mark("capture", t.the("citadel", "capture"));
t.mark("recruit", { east: -26, north: -10, height: 0 });      // on the landing, in the safe zone, by the other services
t.mark("store", { east: 23.5, north: -10, height: 0 });
t.mark("counter", t.the("store", "work.1", 2));          // the port exchange, on the road to the storm gate


// ---- checked and written ------------------------------------------------------------------------------------------------------------------
t.read(arg("ground"));
edges(t, { most: 3400, rounded: true, patches: false });     // where the slabs end
const bad = t.check(ground);
bad.slice(0, 80).forEach((b) => console.error("FAIL", b));
const kinds = {};
for (const p of t.put) kinds[p.id.split(".").at(-1)] = (kinds[p.id.split(".").at(-1)] ?? 0) + 1;
console.log(Object.entries(kinds).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${k} ${v}`).join(", "));
console.log(`${t.put.length} pieces, ${ringed.length} homes on the loop, ${t.people.length} people, ${bad.length} problems`);
if (!bad.length || arg("force")) t.save("art/tools/sites/C0.mjs");
process.exit(bad.length ? 1 : 0);
