/**
 * Silt Yard, where the Assembly mends its barges (docs/visual/frontier/towns, layouts.json "A3"): a hall whose roof is a
 * hull laid keel up, a timber slip out of the dredged basin, a grab crane over it, beds where the river's silt dries.
 *
 * node art/tools/sites/A3.mjs [--ground=<file of heights>] [--force]
 */
import { Town, along } from "./town.mjs";
import { edges } from "./edges.mjs";

const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}`))?.split("=")[1] ?? (process.argv.includes(`--${k}`) ? "yes" : null);
const t = new Town("A3", "assembly", { r: 190, floor: ["verge_long", "verge", "verge_half", "verge_slim", "verge_patch", "yard", "yard_half", "pad", "boardwalk", "boardwalk_bend", "boardwalk_tee", "slipway"], seed: 303 });
t.allow = [/^checkpoint .* stands on a road/];
t.probe = "fir_b";
t.pad(-134, -74, 118, 100, 0);
t.network(); t.gates = [];
t.read(arg("ground"));
const ragged = (pts, k = 5) => pts.flatMap((a, i) => { const b = pts[(i + 1) % pts.length], n = Math.max(1, Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) / 12)); return Array.from({ length: n }, (_, j) => [0, 1].map((q) => Math.round((a[q] + (b[q] - a[q]) * j / n + (j ? k * (t.rnd() - 0.5) : 0)) * 10) / 10)); });
t.cut.push({ polygon: ragged([[-66, -84], [-40, -78], [0, -76], [36, -75.6], [50, -72.6], [60, -74], [84, -82], [112, -92], [126, -112], [108, -142], [50, -152], [-30, -146], [-74, -124], [-84, -100]], 3), depth: -5, water: -1.5 });

// ---- roads ------------------------------------------------------------------------------------------------------------
t.road(7, [[-49, 55, 0], [32, 55, 0]], 1);
t.road(7, [[32, 0, 0], [32, -69.6, 0]], 1);
t.road(2.5, [[-102, 0, 0], [-102, -59, 0], [32, -59, 0], [47, -59, 0], [51, -66, 0]], 1);
t.road(2.5, [[103, -28, 0], [112, -10, 0], [117, 0, 0]], 1);

// ---- the water front --------------------------------------------------------------------------------------------------
t.join = [["boardwalk", "boardwalk_tee"], ["boardwalk", "boardwalk"], ["boardwalk", "dredger"], ["boardwalk_tee", "dredger"]];
t.add("slipway", 67, -61.5, 48.7, 0);
t.add("siltcrane", 66, -27, 154, 0);
for (const n of [-75.4, -83.4]) t.add("boardwalk", 32, n, 90, 0, { with: "jetty" });
t.add("boardwalk_tee", 32, -90.4, 0, 0, { with: "jetty" });
t.add("dredger", 23.8, -96.4, 180, -1.5, { with: "jetty" });
for (const e of [-52, -36, -20, -4]) t.add("siltbed", e, -67.4, 0, 0);
// ---- the yard ---------------------------------------------------------------------------------------------------------
t.add("bargehall", -66, -30, 0, 0);
t.add("dispatch", -2, -28, 0, 0);
t.add("workshop", -88, 31, 180, 0);
t.add("shed", -8, 27, 180, 0);
t.add("rowhouse", -30, 82, 180, 0); t.add("home_a", 4, 82, 180, 0); t.add("home_c", 29, 84, 180, 0); t.add("home_d", -74, 80, 180, 0);
t.add("tank", -118, -44, 0, 0); t.add("tank_ball", -118, -24, 0, 0);
t.add("fuelstand", 48, 9.6, 180, 0);
t.add("pad", 97, 62, 0, 0.02);
for (const [e, n, y] of [[58, 24, 90], [58, 35, 90], [72, 22, 90], [72, 40, 0], [92, 22, 90]]) t.add("logs", e, n, y, 0);
for (const [e, n, y] of [[60, 48, 0], [86, 36, 90], [100, 36, 90]]) t.add("planks", e, n, y, 0);
for (const [e, n, y] of [[-79, -10, 0], [-53, -10, 0], [-8, 11, 0], [-88, 12, 0], [-2, -14, 0]]) t.set("yard_half", e, n, y, { gap: 0, road: 0, must: false });
t.keepDoors();

for (const [id, e, n, y] of [
  ["desk", -36, -15, 270], ["crates", -36, -22, 90], ["crates", -96, -12, 80], ["cart", -40, -40, 90], ["crates", -36, -46, 0], ["low_wall", -60, -8.4, 0], ["low_wall", -36, -8.4, 0], ["low_wall", -40, -52, 0], ["crates", -88, -50, 0], ["cart", -76, -51, 80], ["bench", -108, -30, 270], ["pipe_run", -112, -56, 0], ["low_wall", -97, -26, 90],
  ["crates", 20, -20, 90], ["cart", 22, -36, 5], ["low_wall", 25.6, -14, 90], ["crates", 22, -48, 90], ["stall", 16, -10, 0], ["bench", 10, -10, 0], ["low_wall", 40, -34, 90], ["low_wall", 40, -14, 90], ["crates", 44, -44, 30], ["awning", 46, -30, 90], ["crates", 47, -30, 90], ["low_wall", 25.6, -68, 90], ["low_wall", 39, -68, 90], ["crates", 41, -54, 0], ["awning", 14, -66, 0], ["cart", 15, -66, 90], ["pipe_run", 12, -72.4, 0], ["pipe_run", -28, -58 + 3.6, 0],
  ["low_wall", 88, -14, 60], ["low_wall", 104, -44, 30], ["crates", 86, -10, 10], ["bed", 58, -7.4, 0], ["bed", 70, -7.4, 0],
  ["desk", 24, 30, 90], ["crates", 24, 38, 90], ["cart", 70, 31, 90], ["trolley", 48, 40, 20], ["awning", 80, 26, 0], ["low_wall", 48, 28, 90], ["low_wall", 66, 14, 0], ["low_wall", 86, 14, 0], ["low_wall", 104, 20, 90], ["bench", 80, 50, 0],
  ["crates", -26, 16, 90], ["crates", 10, 40, 0], ["cart", -30, 34, 5], ["bed", -20, 44, 0], ["bed", 0, 46, 0], ["potting", 14, 47, 180], ["low_wall", -32, 12, 90], ["low_wall", 12, 9, 0], ["low_wall", 24, 18, 90], ["glasshouse", -30, 24, 90], ["drying", 14, 32, 90],
  ["crates", -114, 26, 90], ["cart", -62, 12, 80], ["crates", -60, 24, 90], ["crates", -72, 47, 0], ["low_wall", -112, 9, 0], ["low_wall", -64, 9, 0], ["glasshouse", -96, 60, 0], ["bed", -78, 60, 0], ["bed", -78, 66, 0], ["potting", -108, 48, 90],
  ["bench", -14, 72, 180], ["bed", 18, 74, 90], ["drying", 18, 92, 0], ["bench", 30, 74, 180], ["low_wall", -30, 63, 0], ["low_wall", 8, 63, 0], ["crates", -46, 92, 0],
  ["banner", -108, 8.6, 270], ["banner", -108, -8.6, 270], ["banner", -92, 8, 270], ["banner", -56, 64, 320], ["banner", -42.6, 62, 0], ["banner", -56, 48, 0], ["banner", 40, 60, 30], ["banner", 47, 66, 40], ["banner", 25.4, 62, 20], ["banner", 122, 9, 100], ["banner", 108, 8, 90], ["banner", 100, -8.6, 90], ["banner", 25, -8, 0], ["banner", 39, -56, 180],
  ["sign", -112, -8.4, 270], ["sign", -42.6, 9, 200], ["sign", 25.6, 9, 200], ["sign", 124, -20, 120], ["sign", 40, -8.6, 60],
]) t.set(id, e, n, y);
t.set("boom", 78, -104, 20, { must: false, h: -1.5 });
for (const [pts, off, step, yaw] of [[[[-36, 0], [26, 0]], 6.6, 20, 180], [[[-46, 55], [28, 55]], 6, 19, 180], [[[32, -8], [32, -70]], -6.4, 18, 270], [[[40, 0], [112, 0]], -6.6, 20, 0], [[[-94, -59], [26, -59]], 2.6, 21, 180]])
  for (const [e, n, , a0] of along(pts, step)) { const a = (a0 + 90) * Math.PI / 180; t.set("lamp", e + off * Math.sin(a), n + off * Math.cos(a), yaw, { road: 0.4, must: false }); }
t.keepDoors();

// ---- green ------------------------------------------------------------------------------------------------------------
const pond = (e, n) => n < -70 && e > -92 && e < 134 && n > -160;
const wild = (e, n) => !pond(e, n) && (n > 101 || n < -76 || e < -136 || e > 120);
t.green([[["reedbed"], 3.4, 18]], { reach: 120, edge: 0.3, where: (e, n) => !pond(e, n) && n < -73 });
t.green([[["maple", "maple", "fir_b"], 3.4, 50], [["firs"], 6, 18], [["thicket"], 4.6, 46], [["rock_b", "rock_a"], 3, 18]], { reach: 178, edge: 0.16, where: wild });
t.green([[["maple"], 3, 20], [["thicket"], 4.2, 26], [["shrub", "fern", "lupin"], 1.5, 56]], { reach: 145, where: (e, n) => !pond(e, n) && !wild(e, n) });

// ---- people -----------------------------------------------------------------------------------------------------------
const H = "npc.haven.", at = (id, name, i) => { const p = t.the(id, name, i); return [p.east, p.north, p.yaw, p.height]; };
t.map(t.ground);
t.staff({ bargehall: ["fitter", "caster", "loader", "rigger"], workshop: ["millwright", "fitter", null, "loader"], shed: ["rigger", "fitter"], dispatch: ["controller"], desk: ["trader"], stall: ["trader"], fuelstand: ["tech"], potting: ["grower"], siltcrane: ["rigger"], glasshouse: ["grower"], slipway: ["bosun"] }, H, 18);
t.walks([
  ["stevedore", [[-42, -12], [-30, -7], [2, -8]]], ["porter", [[-44, -56], [-10, -56], [22, -58]]], ["loader", [[65, 26], [66, 18], [84, 17]]], ["runner", [[-40, 66], [0, 66], [24, 66]]], ["courier", [[-20, 5], [-60, 5], [-96, 5]]],
  ["bosun", [[32, -75], [32, -89]]], ["belttech", [[-44, -61.6], [-12, -61.6], [6, -62]]], ["surveyor", [[40, -40], [44, -52]]], ["rigger", [[44, 20], [46, 46]]],
], H);
t.garrison([
  ["guard", ...at("bargehall", "post.0")], ["gunner", ...at("bargehall", "post.1")], ["gunner", ...at("siltcrane", "post.0")], ["guard", ...at("slipway", "post.0")], ["guard", ...at("dispatch", "post.0")], ["guard", ...at("workshop", "post.0")], ["guard", ...at("rowhouse", "post.0")],
  ["guard", -110, 5, 270], ["guard", 118, -7, 110], ["guard", -46, 72, 0],
]);
t.mark("capture", t.the("bargehall", "capture"));
t.mark("counter", t.the("desk", "work.0"), -2.2, 0);
t.nodes.push({ def: "node.silica", east: -112, north: -92, grade: 2 }, { def: "node.silica", east: 140, north: -120, grade: 2 }, { def: "node.wreck", east: 146, north: 60, grade: 2 }, { def: "node.carbon", east: -140, north: 74, grade: 2 }, { def: "node.resin", east: 0, north: 128, grade: 2 });

edges(t, { most: 900 });
process.exit(t.finish("art/tools/sites/A3.mjs", [0, 0], arg("force")));
