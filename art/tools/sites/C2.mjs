/**
 * Sailbank, the Compact's fibre town (docs/visual/frontier/towns, layouts.json "C2"): violet plots, the great loom
 * in its open mouth, the drying loft over the court, a market under sails, cottages on dry stone terraces.
 *
 * node art/tools/sites/C2.mjs [--ground=<file of heights>] [--force]
 */
import { Town, along, turn } from "./town.mjs";
import { edges } from "./edges.mjs";
import { yards } from "./yards.mjs";

const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}`))?.split("=")[1] ?? (process.argv.includes(`--${k}`) ? "yes" : null);
const t = new Town("C2", "compact", { r: 190, floor: ["yard", "paving", "paving_small", "pad"], seed: 23 });
t.pad(-124, -72, 76, 16, 0);
t.pad(-124, -102, 46, -72, 0);
t.pad(76, -34, 122, 16, 0);
t.pad(-124, 16, 14, 82, 0);
t.pad(14, 16, 24, 82, 0);
// The terraces: three rows of cottages, each a wall higher than the last.
const rows = [[26.4, 1.7], [47.4, 3.4], [68.4, 5.1]];
rows.forEach(([n, h], i) => t.pad(26, n + 3.2, 140, i < 2 ? rows[i + 1][0] - 0.2 : 90, h));
t.network();
t.read(arg("ground"));
// The ditch that feeds the plots, from the hills in the east under the track to Buoy.
t.cut.push({ points: [[196, -12], [160, -26], [122, -40], [104, -66], [84, -86], [70, -104], [58, -130], [30, -170]], width: 5, depth: -2.4, water: -1.5 });

// ---- roads ----------------------------------------------------------------------------------------------------------
t.road(8, [[0, -2, 0], [-19, -8, 0], [-97, -8, 0], [-109, 21, 0], [-104, 70, 0]]);
t.road(6, [[34, -66, 0], [44, -61, 0], [60, -61, 0], [68, -66, 0], [68, -80, 0]]);
t.road(2.5, [[-97, -8, 0], [-86, -29.4, 0], [-20, -29.4, 0], [0, -35, 0]]);
t.road(2.5, [[4, 18, 0], [74, 18, 0], [104, 17, 0], [118, 19, 0]], 1);
t.road(2.5, [[80, 16, 0], [80, -18, 0], [96, -23, 0]], 1);

// ---- floors ---------------------------------------------------------------------------------------------------------
t.tiles("yard", 16, -92, -19, -12, -3);
t.tiles("yard", 16, 28, -65, 76, -49);
t.tiles("paving", 16, 18, -20, 66, 12);
t.tiles("paving_small", 8, -14, 0, -6, 24);

// ---- the works ------------------------------------------------------------------------------------------------------
t.add("loom", -62, 22, 180, 0);
t.add("dryer", -21.5, 31, 180, 0);
t.add("dispatch", 48, -41, 180, 0);
t.add("wellhouse", 105, -24, 90, 0);
t.add("ditchbridge", 79.4, -92.9, 136, 0);
for (const [e, n] of [[-111, -46], [-89, -46], [-67, -46], [-45, -46], [-111, -65], [-89, -65], [-67, -65], [-45, -65], [-111, -84], [-89, -84], [-67, -84]]) t.add("fibreplot", e, n, 0, 0);
t.add("pad", -38, -86, 0, 0);
for (const [e, n, y] of [[-126, 44, 0], [128, -4, 0], [138, -58, 0], [-128, -20, 0], [26, 100, 0], [118, 104, 0], [-60, 98, 0]]) t.set("windsail", e, n, y);

// ---- terraces -------------------------------------------------------------------------------------------------------
const lots = [["cottage", 38], ["cottage_shut", 56], ["cottage", 74], ["cottage_shut", 92], ["cottage", 110], ["cottage_shut", 128]];
rows.forEach(([n, h], i) => {
  for (let e = 29; e <= 137; e += 6) {
    const step = [[47, 101], [65, 119], [47, 83]][i].includes(e);
    t.add(step ? "drywall_steps" : "drywall", e, n, 180, h - 1.7, { with: "wall" });
  }
  lots.forEach(([id, e], k) => { if (i < 2 || k % 2 === 0 || k === 5) t.add((i + k) % 2 ? "cottage_shut" : "cottage", e + 3 * (i % 2) + (i > 1 && !k ? 4.4 : 0), n + 9.4, 180, h); });
});

// ---- the market, under sails ----------------------------------------------------------------------------------------
for (const [id, e, n, y] of [["sail", 28, 4, 8], ["sail_coral", 40, 2, 170], ["sail", 52, 5, 95], ["sail_coral", 29, -9, 88], ["sail", 53, -9, 12]]) t.add(id, e, n, y, 0);
for (const [e, n, y] of [[26.6, 5, 180], [30, 1.6, 0], [38.6, 3.6, 90], [42.2, 0.8, 270], [52, 7, 180], [52.4, 2, 0], [28.4, -10.6, 0], [53.4, -10.6, 0], [51.4, -6.8, 180]]) t.set("stall", e, n, y, { gap: 0.2 });
for (const [e, n, y] of [[36, -13, 0], [44, -13.6, 0], [60, 2, 90], [60.4, -6, 90], [20.6, -4, 90], [-5, 32, 90], [-5, 44, 90], [-34.6, 0, 0]]) t.set("dyerack", e, n, y);
t.keepDoors();

// ---- bales, trucks, and what one hides behind -----------------------------------------------------------------------
for (const [id, e, n, y] of [
  ["bales", -54, -20.6, 0], ["bales", -48, -20.6, 0], ["bales", -42, -20.4, 0], ["bales", -30, -20.6, 0], ["bales", -24, -20.2, 0], ["bales_low", -36, -20.6, 0], ["bales_low", -60, -20.4, 0], ["bales_low", -18, -20.4, 0],
  ["bales", -28, -25, 0], ["bales", -46, -25.2, 0], ["bales_low", -52, -25, 0], ["bales_low", -36, -25, 0],
  ["bales", -44, 1.4, 0], ["bales_low", -62, -14.6, 0], ["bales", -14, -2, 0], ["bales_low", -28, 7.6, 0], ["bales", 8.4, 22, 90], ["bales_low", 9, 2, 90], ["bales_low", 74, -52, 90], ["bales", 60, -29.6, 0], ["bales_low", 40, -28.6, 0], ["bales", -94, 34, 90], ["bales_low", -94, 14, 90],
  ["truck_fibre", -8.6, -22, 30], ["truck_fibre", 22, -44, 0], ["truck_fibre", -78, -15.4, 90], ["truck", 72, -56, 180], ["truck_fibre", 11, 46, 180], ["truck", -96, 48, 0],
  ["container", 70, -34, 90], ["container_pale", 73.4, -34, 90], ["container", -93, 24, 90], ["container_pale", -8, 54, 0], ["supplies", 24, -36, 0], ["supplies", 62, -49.4, 0], ["supplies", -32, 54, 0], ["supplies", 16, 12, 0], ["cart", -40, -4, 60], ["cart", 21, 9, 200], ["cart", 47, 13, 90], ["cart", -10, 6, 10], ["cart", 58, -14, 40], ["forklift_empty", -36, 5, 250], ["forklift_empty", 38, -52.6, 90],
  ["cable", 96, -14, 0], ["cable", 67, -46, 0], ["lowwall", 10, -10, 90], ["lowwall", 10, -20, 90], ["lowwall", -14, -33, 60], ["lowwall", 12, 30, 90], ["lowwall", 20, -30, 0], ["lowwall", -92, -13, 90], ["lowwall", 84, 4, 90], ["lowwall", 84, -8, 90],
  ["planter", 14, -4, 90], ["planter", 66, 14, 0], ["planter_tree", 34.4, -4, 0], ["planter_tree", 46, -4, 0], ["planter_tree", 64, -18, 0], ["planter_tree", 17, 6, 0], ["planter_tree", -8, 16, 0], ["planter_tree", 40, 12.4, 0], ["stop", 13, -58, 250],
  ["flagpole", -9, -41, 0], ["flagpole", 9, -34, 0], ["flagpole", -8, 12, 0], ["flagpole", 9, 62, 0], ["flagpole", -8, 66, 0], ["flagpole", -100, 62, 0], ["flagpole", -100, -13, 0], ["flagpole", 30, -58, 0], ["flagpole", 22, 14.4, 0], ["flagpole", 72, -73, 0], ["flag_great", 11, 13, 200], ["flag_great", -34, 6.8, 180],
  ["sign_sailbank", 9.6, -25, 90], ["sign_sailbank", 8, 52, 90], ["sign_sailbank", 40, -60.8, 0], ["bollards", 15, -15, 90],
]) t.set(id, e, n, y);
const homes = t.put.filter((p) => /cottage/.test(p.id));
homes.forEach((p, i) => { for (const [id, x, z] of [["planter_tree", 8, 1.6], [["dyerack", "bales_low", "cart", "stall"][i % 4], -8, 1 + (i % 3)]]) { const [a, b] = turn(p.yaw, x, z); t.set(id, p.east + a, p.north + b, id === "dyerack" ? 90 : 180, { must: false }); } });
for (const l of t.lines) if (l.width > 6) for (const [i, [e, n, , yaw]] of along(l.points, 21).entries()) if (Math.hypot(e, n) < 122) { const s = i % 2 ? 1 : -1, [x, z] = turn(yaw, s * (l.width / 2 + 1), 0); if (Math.hypot(e + x - 44.5, n + z - 94.5) > 4) t.set("lamp", e + x, n + z, yaw - s * 90, { road: 0.3, must: false }); }
for (const [e, n] of [[36, 45.4], [72, 45.4], [108, 45.4], [54, 66.4], [90, 66.4], [126, 66.4], [54, 24.4], [92, 24.4]]) t.set("lantern", e, n, 180, { must: false });
for (const [e, n, , yaw] of along([[164, -24], [122, -40], [104, -66], [84, -86], [70, -104], [58, -130]], 11)) for (const s of [1, -1]) { const [x, z] = turn(yaw, s * (6.4 + 2 * t.rnd()), 0); t.tryAdd("rocks", e + x, n + z, Math.floor(360 * t.rnd()), t.top(e + x, n + z) - 0.9 - 0.4 * t.rnd(), 0.2, 1); }
t.green([[["rocks"], 4.6, 12]], { reach: 165, edge: 0.4 });
t.green([[["heath"], 1.9, 90]], { reach: 100 });
t.green([[["grove", "grove", "grove_low"], 4.8, 72], [["shrubs"], 3, 110], [["heath", "heath", "tree", "sapling"], 1.9, 190]], { reach: 165 });

// ---- people ---------------------------------------------------------------------------------------------------------
const H = "npc.haven.";
t.map(t.ground);
t.staff({ loom: ["millwright", "rigger", "custodian", "sampler", "tech", "belttech", null, "planner", "sorter"], dryer: ["sorter", "belttech", "grower"], dispatch: ["loader", "sorter", "controller", "analyst"], wellhouse: ["tech"], cottage: ["steward"] }, H, 21);
for (const p of t.put.filter((p) => /[.]stall$/.test(p.id)).slice(0, 6)) { const [x, z] = turn(p.yaw, 0.3, -1.1); if (t.clear([p.east + x, p.north + z], [p.east + x, p.north + z])) t.person(H + "trader", [[p.east + x, p.north + z, p.height + 0.08]], null, p.yaw); }
t.walks([
  ["grower", [[-100, -56], [-100, -75]]], ["grower", [[-78, -56], [-78, -74]]], ["botanist", [[-56, -75.4], [-34, -75.4]]], ["grower", [[-34, -46], [-34, -64]]],
  ["porter", [[-72, -5], [-60, -11], [-50, -17]]], ["loader", [[-39, -17], [-38, -9], [-33, -2]]], ["stevedore", [[-16, 6], [-18, -4], [-22, -16]]], ["courier", [[6.6, -28], [6.6, -8], [14, 1]]],
  ["trader", [[34, 9], [46, 9]]], ["steward", [[35, -8], [47, -8]]], ["runner", [[58, 18], [84, 18], [100, 17]]], ["custodian", [[56, 42], [80, 42]]], ["botanist", [[60, 63.6], [98, 63.6]]], ["courier", [[25, -24], [16, -28], [15, -40]]], ["surveyor", [[100, -50], [100, -38]]],
], H);
t.garrison([
  ["guard", 8, -44, 200], ["guard", 9.4, 8, 180], ["gunner", -21.5, 11.4, 180, 4.88], ["guard", -44, 5, 180], ["gunner", -79, 4.5, 200, 9.3], ["guard", 30, -61, 180],
  ["guard", -56.2, 32.4, 180, 0.08], ["guard", -66, 28, 180, 5.08], ["guard", -8, 57, 0], ["gunner", 58, -39, 200, 6.98],
]);
t.mark("capture", t.the("loom", "capture"));
t.mark("counter", t.the("dispatch", "work.1"));
for (const [def, e, n] of [["resin", -132, -62], ["resin", -128, -92], ["resin", 24, -96], ["ore.copper", 140, 34], ["ice", -90, 92], ["silica", 130, -84]]) t.nodes.push({ def: `node.${def}`, east: e, north: n, grade: 3 });

edges(t, { most: 900, rounded: true });
yards(t);
process.exit(t.finish("art/tools/sites/C2.mjs", [0, 0], arg("force")));
