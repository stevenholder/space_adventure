/**
 * Root Bend, the Assembly's orchard town on the flood plain (docs/visual/frontier/towns, layouts.json "A4"): rows of citrus
 * on both sides of a market that stands a storey over the trucks, old roots led over the roads, a juice mill, reed ponds.
 *
 * node art/tools/sites/A4.mjs [--ground=<file of heights>] [--force]
 */
import { Town, along } from "./town.mjs";
import { edges } from "./edges.mjs";

const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}`))?.split("=")[1] ?? (process.argv.includes(`--${k}`) ? "yes" : null);
const t = new Town("A4", "assembly", { r: 190, floor: ["verge_long", "verge", "verge_half", "verge_slim", "verge_patch", "yard", "yard_half", "pad", "boardwalk", "boardwalk_bend", "boardwalk_tee"], seed: 404 });
t.allow = [/^checkpoint .* stands on a road/];
t.probe = "fir_b";
t.pad(-132, -74, 130, 106, 0);
t.network(); t.gates = [];
t.read(arg("ground"));
const ragged = (pts, k = 5) => pts.flatMap((a, i) => { const b = pts[(i + 1) % pts.length], n = Math.max(1, Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) / 12)); return Array.from({ length: n }, (_, j) => [0, 1].map((q) => Math.round((a[q] + (b[q] - a[q]) * j / n + (j ? k * (t.rnd() - 0.5) : 0)) * 10) / 10)); });
t.cut.push({ polygon: ragged([[-52, -84], [-20, -78], [20, -79], [52, -84], [66, -104], [40, -130], [-10, -138], [-50, -126], [-66, -104]], 4), depth: -3, water: -0.9 });

// ---- roads ------------------------------------------------------------------------------------------------------------
t.road(7, [[-53, 52, 0], [46, 52, 0]], 1);
t.road(7, [[-109, -9, 0], [-109, -65, 0], [95, -65, 0], [95, -9, 0]], 1);
t.road(2.5, [[-109, -9, 0], [-124, 0, 0], [-124, 64, 0], [-53, 64, 0]], 1);
t.road(2.5, [[117, -9, 0], [123, 0, 0], [123, 64, 0], [46, 64, 0]], 1);
t.road(2.5, [[-124, 24, 0], [-46.6, 24, 0]], 0);
t.road(2.5, [[42.6, 24, 0], [123, 24, 0]], 0);

// ---- the houses -------------------------------------------------------------------------------------------------------
t.join = [["boardwalk", "boardwalk_tee"], ["boardwalk", "boardwalk"]];
t.add("market", -3.5, 24, 180, 0);
t.add("rootarch", -97, -9, 90, 0);
t.add("rootarch", 74, -9, 270, 0);
t.add("freight", -78, -41, 0, 0);
t.add("juicemill", 57, -35, 0, 0);
t.add("dispatch", -10, -36, 0, 0);
t.add("rowhouse", -30, 82, 180, 0); t.add("home_d", 0, 82, 180, 0); t.add("rowhouse", 26, 83, 180, 0);
t.add("home_c", -84, 82, 180, 0); t.add("home_c", 84, 82, 180, 0);
t.add("pad", 76, -46 + 2, 0, 0.02);
t.add("fuelstand", 24, -54, 0, 0);
t.add("tank", -36, -36, 0, 0);
for (const n of [-76, -84]) t.add("boardwalk", 3, n, 90, 0, { with: "jetty" });
t.add("boardwalk_tee", 3, -91, 0, 0, { with: "jetty" });
t.keepDoors();
for (const [e, n, y] of [[-15.5, 10, 0], [11.5, 10, 0], [-76, -22, 0], [57, -20, 0], [-10, -22, 0]]) t.set("yard_half", e, n, y, { gap: 0, road: 0, must: false });

// ---- the orchards: rows along the aisle, a tree missing here and there --------------------------------------------------
for (const [e0, e1] of [[-117, -61], [54, 116]]) for (const [j, n] of [4, 11, 18, 30, 37, 44, 57].entries()) for (let e = e0; e <= e1; e += 6.4) {
  if ((Math.round(e * 3 + j * 11) % 13 + 13) % 13 === 4) continue;
  const p = t.tryAdd("citrustree", e + (t.rnd() - 0.5) * 0.9, n + (t.rnd() - 0.5) * 0.9, Math.floor(t.rnd() * 360), 0, 0.3, 1.4);
  if (p) t.planted.push([p.east, p.north, 2]);
}
for (const [id, e, n, y] of [
  ["harvest", -70, 21.4, 0], ["harvest", -95, 26.6, 180], ["harvest", 63, 26.4, 180], ["harvest", 90, 21.6, 0], ["cart", -82, 26.4, 90], ["cart", 76, 21.6, 90], ["harvest", -58, 34, 90], ["harvest", 51.6, 14, 90],
  ["desk", 2, 12.6 - 1, 180], ["harvest", -26, 13, 180], ["harvest", 25, 13, 180], ["stall", -34, 12, 0], ["stall", 34, 12, 0], ["cart", -36, 34, 90], ["harvest", 30, 36, 0], ["stall", -20, 38, 180], ["stall", -10, 38, 180], ["stall", 10, 38, 180], ["bench", 0, 37, 180], ["bench", 20, 38, 180],
  ["low_wall", -44, 10, 90], ["low_wall", -44, 38, 90], ["low_wall", 40, 12, 90], ["low_wall", 40, 36, 90], ["low_wall", -26, 45.6, 0], ["low_wall", 20, 45.6, 0], ["bed", -8, 45.8, 0], ["bed", 4, 45.8, 0], ["low_wall", -30, 1, 0], ["low_wall", 26, 1, 0], ["bed", -4, .4, 0], ["planter", -2, 5, 0],
  ["harvest", 40, -20, 90], ["crates", 41, -46, 90], ["harvest", 56, -19, 0], ["crates", 72, -24, 0], ["low_wall", 40, -17, 0], ["low_wall", 72, -17, 0], ["low_wall", 90, -30, 90], ["tank_ball", 38, -36, 0], ["pipe_run", 40, -56, 0], ["low_wall", 56, -58, 0],
  ["crates", -46, -26, 90], ["cart", -50, -42, 0], ["harvest", -46, -50, 90], ["low_wall", -58, -17, 0], ["low_wall", -100, -30, 90], ["crates", -102, -46, 90], ["low_wall", -30, -58, 0], ["crates", -28, -26, 0],
  ["awning", 12, -26, 0], ["crates", 13, -26, 90], ["bench", 8, -18, 0], ["low_wall", 22, -17, 0], ["low_wall", -28, -17, 0], ["potting", 20, -38, 90], ["glasshouse", 18, -36 - 10, 90], ["drying", -14, -72, 0], ["drying", 14, -72, 0], ["bench", -4, -71, 0], ["trolley", 8, -71, 40],
  ["potting", -62, 72, 180], ["bed", -14, 74, 0], ["bench", 10, 72, 180], ["drying", -14, 92, 0], ["low_wall", 6, 62, 0], ["low_wall", -30, 62, 0], ["crates", 12, 92, 0], ["harvest", 40, 62, 0], ["trolley", -42, 70, 10], ["bed", 70, 72, 0], ["bed", -72, 72, 0], ["cart", 98, 74, 90], ["crates", -100, 74, 0],
  ["banner", -88, 0, 270], ["banner", -88, -18, 270], ["banner", -62, 0, 270], ["banner", 86, 0, 90], ["banner", 84, -18, 90], ["banner", 54, 0, 90], ["banner", -45, 74, 340], ["banner", -61, 60, 340], ["banner", -44, 45, 0], ["banner", 54, 68, 40], ["banner", 38, 70, 20], ["banner", 38, 45, 0], ["banner", -6, 3, 180],
  ["sign", -84, -16.4, 270], ["sign", -45.6, -2, 200], ["sign", 38.6, -2, 160], ["sign", 57, 58, 40], ["sign", 104, -18, 110],
]) t.set(id, e, n, y);
for (const [pts, off, step, yaw] of [[[[-70, -9], [66, -9]], -6.2, 19, 0], [[[-46, 52], [40, 52]], 6, 20, 180], [[[-100, -65], [90, -65]], 6.2, 24, 180], [[[-120, 24], [-48, 24]], 2.4, 22, 180], [[[44, 24], [120, 24]], 2.4, 22, 180]])
  for (const [e, n, , a0] of along(pts, step)) { const a = (a0 + 90) * Math.PI / 180; t.set("lamp", e + off * Math.sin(a), n + off * Math.cos(a), yaw, { road: 0.4, must: false }); }
t.keepDoors();

// ---- green ------------------------------------------------------------------------------------------------------------
const pond = (e, n) => n < -75 && e > -74 && e < 74 && n > -146;
const wild = (e, n) => !pond(e, n) && (n > 107 || n < -76 || e < -134 || e > 132);
t.green([[["reedbed"], 3.4, 26]], { reach: 130, edge: 0.3, where: (e, n) => !pond(e, n) && n < -72 && Math.abs(e) < 90 });
t.green([[["maple", "maple", "fir_b"], 3.4, 46], [["firs"], 6, 14], [["thicket"], 4.6, 44], [["rock_b", "rock_a"], 3, 12]], { reach: 178, edge: 0.16, where: wild });
t.green([[["maple"], 3, 14], [["thicket"], 4.2, 14], [["shrub", "fern", "lupin", "lupin"], 1.5, 70]], { reach: 145, where: (e, n) => !pond(e, n) && !wild(e, n) });

// ---- people -----------------------------------------------------------------------------------------------------------
const H = "npc.haven.", at = (id, name, i) => { const p = t.the(id, name, i); return [p.east, p.north, p.yaw, p.height]; };
t.map(t.ground);
t.staff({ market: ["stevedore", "trader", "trader", "grower", "trader", "sorter"], juicemill: ["millwright", "sorter", "tech"], dispatch: ["controller"], freight: ["stevedore", "sorter"], desk: ["trader"], stall: ["trader", null], potting: ["grower"], glasshouse: ["botanist"], fuelstand: ["tech"] }, H, 21);
t.walks([
  ["grower", [[-112, 24], [-88, 24], [-60, 24]]], ["sorter", [[-112, 14.5], [-80, 14.5]]], ["grower", [[60, 24], [84, 24], [112, 24]]], ["porter", [[100, 33.5], [72, 33.5]]], ["loader", [[-26, 3], [4, 2.6], [22, 3]]], ["runner", [[-36, 72], [-2, 70], [40, 73]]],
  ["courier", [[-44, -15], [-20, -15], [30, -15]]], ["porter", [[-60, -20], [-40, -20], [-22, -16]]],
], H);
t.garrison([
  ["guard", ...at("market", "post.0")], ["gunner", ...at("market", "post.1")], ["guard", ...at("dispatch", "post.0")], ["guard", ...at("rowhouse", "post.0")], ["guard", ...at("rowhouse", "post.0", 1)], ["guard", ...at("juicemill", "post.0")],
  ["gunner", -84, -2.6, 270], ["guard", 90, -2.6, 90], ["guard", -46, 88, 350], ["guard", 58, 60, 40],
]);
t.mark("capture", t.the("market", "capture"));
t.mark("counter", t.the("desk", "work.0"), 0, -2.2);
t.nodes.push({ def: "node.resin", east: -146, north: 40, grade: 2 }, { def: "node.resin", east: 144, north: 40, grade: 2 }, { def: "node.carbon", east: -90, north: -100, grade: 2 }, { def: "node.silica", east: 90, north: -100, grade: 2 }, { def: "node.crystal", east: 0, north: 134, grade: 2 });

edges(t, { most: 900 });
process.exit(t.finish("art/tools/sites/A4.mjs", [0, 0], arg("force")));
