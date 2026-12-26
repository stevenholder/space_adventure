/**
 * Fern Step, the Assembly's garden town on two terraces (docs/visual/frontier/towns, layouts.json "A1"): a market under a
 * white fern that uncurls, four metres up the great fern house and the plots, four more the homes. Two drained channels
 * run up through the lower terrace.
 *
 * node art/tools/sites/A1.mjs [--ground=<file of heights>] [--force]
 */
import { Town, along } from "./town.mjs";
import { edges } from "./edges.mjs";

const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}`))?.split("=")[1] ?? (process.argv.includes(`--${k}`) ? "yes" : null);
const t = new Town("A1", "assembly", { r: 190, floor: ["verge_long", "verge", "verge_half", "verge_slim", "verge_patch", "yard", "yard_half", "pad", "drain"], seed: 101 });
t.allow = [/^footbridge .* stands on a road/, /^drain .* stands on a road/, /^checkpoint .* stands on a road/];
t.probe = "fir_b";
const A = 4, B = 8, WEST = -31, EAST = 56;
t.pad(-110, -80, 112, 12, 0);
t.pad(-107, 20.4, -35, 70, A); t.pad(-27, 20.4, 52, 70, A); t.pad(60, 20.4, 108, 70, A);
t.pad(-107, 70, -68, 98, A);
t.pad(-61, 76.4, 71, 113, B);
t.network(); t.gates = [];
t.read(arg("ground"));

// ---- lanes: the ramp to the fern house, the market, the channels, the walk behind the homes -------------------------------
t.road(7, [[-42, -66, 0], [30, -66, 0]], 1);
t.road(7, [[-42, 0, 0], [-42, -66, 0]], 1);
t.road(7, [[42, 0, 0], [42, 3, 0], [42, 25, A], [34, 27.4, A], [-16, 27.4, A]], 1);
t.road(2.6, [[WEST, 0, 0], [WEST, 6, 0], [WEST, 30, 0.8], [WEST, 52, 2.6], [WEST, 63, A], [WEST, 67, A]], 1);
t.road(2.6, [[EAST, 0, 0], [EAST, 6, 0], [EAST, 30, 0.8], [EAST, 52, 2.6], [EAST, 63, A], [EAST, 67, A]], 1);
t.road(2.5, [[-57, 80, B], [-57, 109, B], [67, 109, B], [67, 80, B], [-57, 80, B]], 1);

// ---- the terraces --------------------------------------------------------------------------------------------------------
t.join = [["terrace", "terrace"], ["steps", "terrace"], ["cascade", "terrace"], ["steps", "steps"], ["cascade", "steps"], ["drain", "drain"], ["drain", "footbridge"], ["rowhouse", "rowhouse"]];
const row = (n, h, list) => list.forEach(([e, id = "terrace"]) => t.add(id, e, n, 180, h, { with: "terrace" }));
row(14, 0, [[-101], [-89], [-77], [-65, "steps"], [-53], [-41], [-21], [-9, "cascade"], [3, "steps"], [15, "cascade"], [27], [66], [78], [90], [102]]);
row(70, A, [[-55], [-43, "cascade"], [-31, "steps"], [-19], [-7], [5, "steps"], [17], [29], [41], [53, "steps"], [65]]);
for (const e of [WEST, EAST]) {
  for (let i = 0; i < 6; i++) t.add("drain", e, 12 + 8 * i, 0, [0.15, 0.45, 0.75, 1.25, 1.95, 2.6][i], { with: "drain" });
  t.add("footbridge", e, 40, 0, A - 0.1, { with: "drain" });
}

// ---- the houses -----------------------------------------------------------------------------------------------------------
t.add("fernhouse", 11, 48, 180, A);
t.add("home_b", -36, 94, 180, B);
t.add("rowhouse", 0, 94, 180, B);
t.add("home_a", 34, 95, 180, B);
t.add("home_c", 59, 94, 180, B);
t.add("tank", -92, 84, 0, A); t.add("tank", -79, 88, 0, A);
t.add("workshop", -65, -33, 90, 0);
t.add("crozier", -9, -34, 0, 0);
for (const [e, n, y] of [[-24, -24, 20], [6, -24, 110], [-24, -46, 70]]) t.add("canopy", e, n, y, 0);
t.add("pad", 53, -30, 0, 0.02);
t.add("shed", 84, -26, 0, 0);
for (const [e, n, y] of [[74, -52, 0], [85, -52, 0], [96, -52, 0], [102, -36, 270]]) t.add("compost", e, n, y, 0);
t.add("dispatch", 8, -50, 270, 0) ;
t.keepDoors();
for (const [e, n, y] of [[-17, -34, 90], [-1, -34, 90], [-9, -43, 0], [-9, -25, 0], [84, -11.6, 0]]) t.set("yard_half", e, n, y, { gap: 0, road: 0, must: false });

// ---- fern beds in rows --------------------------------------------------------------------------------------------------
const on = (h) => ({ h });
const set = (id, e, n, y, h = 0, o = {}) => { if (!t.tryAdd(id, e, n, y, h, o.gap ?? 0.3, o.road ?? 0.4) && o.must !== false) (t.missed ??= []).push(`${id} at ${e} ${n}`); };
for (let j = 0; j < 7; j++) for (let i = 0; i < 5; i++) if (!((i * 3 + j) % 7 === 2)) set("fernbed", -98 + 12.6 * i, 26 + 6.2 * j, 0, A, { must: false });
for (let j = 0; j < 7; j++) for (let i = 0; i < 4; i++) if (!((i * 5 + j) % 6 === 3)) set("fernbed", 67 + 12 * i, 26 + 6.2 * j, 0, A, { must: false });
for (const [e, n, y] of [[-73, 38.4, 90], [79, 44.6, 90]]) set("potting", e, n, y, A, { must: false });
for (const [id, e, n, y, h = 0] of [
  // the lower streets and the market
  ["stall", -19, -13, 0], ["stall", -11, -13, 0], ["stall", -1, -13, 0], ["stall", 8, -13, 0], ["stall", 15, -30, 270], ["stall", 15, -38, 270], ["stall", -32, -34, 90], ["bench", -15, -28, 45], ["bench", -3, -28, 315], ["bench", -15, -41, 135],
  ["crates", 16, -20, 90], ["cart", 14, -12, 80], ["crates", -33, -46, 90], ["cart", -33, -24, 10], ["trolley", -28, -13, 90], ["low_wall", -33.6, -10, 90], ["low_wall", 20.6, -14, 90], ["bed", 20.6, -26, 90], ["bed", 20.6, -32, 90], ["low_wall", -34.4, -56, 90], ["low_wall", -16, -59.6, 0],
  ["crates", -47.6 - 4, -16, 90], ["crates", -57, -12.6, 0], ["cart", -50, -50, 0], ["tank_ball", -84, -34, 0], ["pipe_run", -90, -24, 90], ["pipe_run", -80, -44, 90], ["low_wall", -50, -56, 90], ["low_wall", -72, -10, 0], ["low_wall", -96, -10, 0], ["bench", -80, -9.6, 0],
  ["low_wall", -20, 9.6, 0], ["low_wall", 14, 9.6, 0], ["low_wall", 27, 9, 0], ["bed", -44, 9.6, 0], ["bed", -50, 9.6, 0], ["low_wall", 68, 9.4, 0], ["low_wall", 90, 9.4, 0], ["crates", 76, 9.8, 0], ["low_wall", 40, -12, 90], ["fuelstand", 66, -14, 0], ["crates", 69.6, -36, 90], ["crates", 90, -42, 0], ["cart", 80, -44, 80], ["low_wall", 60, -52, 90], ["low_wall", 40, -46, 90], ["low_wall", 104, -14, 90], ["glasshouse", 50, -54, 90],
  // the lower terrace
  ["desk", -23.4, 34.6, 180, A], ["crates", -24, 40, 90, A], ["low_wall", 46, 33, 90, A], ["low_wall", 47.4, 40, 90, A], ["crates", 45.6, 50, 90, A], ["low_wall", -22, 48, 90, A], ["awning", -21.4, 56, 90, A], ["trolley", -20, 60, 30, A], ["drying", 42, 60, 90, A], ["bench", 12, 66.4, 180, A], ["low_wall", -4, 66.8, 0, A], ["low_wall", 32, 66.8, 0, A], ["trolley", -41, 32, 20, A], ["crates", -39, 45, 90, A], ["crates", -99, 70, 0, A],
  // the homes
  ["bench", -14, 84, 180, B], ["bed", 17, 86, 90, B], ["low_wall", 22, 82.4, 0, B], ["low_wall", -36, 78, 0, B], ["potting", 47, 99, 180, B], ["bench", 30, 83.4, 180, B], ["drying", 17, 104.6, 0, B], ["crates", -16, 104, 0, B], ["low_wall", 40, 112, 0, B], ["low_wall", -30, 112, 0, B], ["bench", 4, 112, 180, B],
  ["banner", -72, 8.8, 300], ["banner", -104, 8, 290], ["banner", -48, -8.8, 270], ["banner", -50.6, -62, 230], ["banner", -36, -72, 200], ["banner", 20, -8.6, 0], ["banner", 37.6, -58, 160], ["banner", 22, -58, 190], ["banner", 34, 8.6, 180], ["banner", 72, -9, 90], ["banner", 110, 8.8, 80], ["banner", -22, 31, 180, A], ["banner", 45, 29.6, 180, A],
  ["sign", -59, 8, 270], ["sign", 37.4, -10, 20], ["sign", -36, -9.6, 60], ["sign", 22.4, -58 - 1.4 + 3, 150], ["sign", 48, 8.6, 60],
]) set(id, e, n, y, h);
for (const [pts, off, step, yaw, h] of [[[[-100, 0], [104, 0]], -7.6, 17, 0, 0], [[[-42, -14], [-42, -58]], 5.4, 14, 270, 0], [[[30, -14], [30, -58]], 7.6, 15, 270, 0], [[[-20, 27.4], [30, 27.4]], -5.4, 16, 0, A], [[[-50, 80], [60, 80]], 2.4, 16, 180, B], [[[-50, 109], [60, 109]], -2.4, 18, 0, B]])
  for (const [e, n, , a0] of along(pts, step)) { const a = (a0 + 90) * Math.PI / 180; set("lamp", e + off * Math.sin(a), n + off * Math.cos(a), yaw, h, { must: false }); }
t.keepDoors();

// ---- green ------------------------------------------------------------------------------------------------------------
const wild = (e, n) => n > 115 || n < -78 || e < -112 || e > 112 || (n > 72 && (e > 74 || e < -108)) || (n < -58 && (e < -52 || e > 40));
t.green([[["firs"], 6, 40], [["fir_a", "fir_a", "fir_b"], 3.4, 90], [["thicket"], 4.6, 60], [["rock_b", "rock_a"], 3, 26]], { reach: 178, edge: 0.16, where: wild });
t.green([[["maple", "maple", "fir_b"], 3, 26], [["thicket"], 4.2, 34], [["fern", "fern", "lupin", "shrub"], 1.4, 60]], { reach: 140, where: (e, n) => !wild(e, n) });

// ---- people -----------------------------------------------------------------------------------------------------------
const H = "npc.haven.", at = (id, name, i) => { const p = t.the(id, name, i); if (!p) { console.error("NONE", id, name, i); return [0, 0, 0, 0]; } return [p.east, p.north, p.yaw, p.height]; };
t.map(t.ground);
t.staff({
  fernhouse: ["stevedore", "botanist", "grower", "sampler", "sorter"], workshop: ["fitter", null, "millwright"], stall: ["trader", "courier", "trader", null, "trader"], dispatch: ["controller"], desk: ["trader"], potting: ["grower", "botanist"], shed: ["fitter"], fuelstand: ["tech"], glasshouse: ["grower"],
}, H, 19);
t.walks([
  ["porter", [[-24, 30], [6, 26], [30, 29]]], ["runner", [[-40, 80], [5, 80], [50, 80]]], ["grower", [[-74, 23], [-40, 23]]], ["botanist", [[62, 23], [96, 23]]], ["courier", [[-26, -18], [2, -18], [14, -24]]],
  ["loader", [[-52, -8], [-20, -8], [18, -8]]], ["runner", [[-20, 109], [40, 109]]], ["porter", [[70, -42], [92, -42]]],
], H);
t.garrison([
  ["gunner", ...at("fernhouse", "post.1")], ["guard", ...at("fernhouse", "post.0")], ["guard", ...at("rowhouse", "post.0")], ["guard", ...at("dispatch", "post.0")], ["gunner", ...at("workshop", "post.0")],
  ["guard", 24, 19, 180, A + 0.05], ["guard", -50, 19, 200, A + 0.05], ["guard", 70, 19, 150, A + 0.05], ["guard", 22, -70, 170], ["guard", -52, -70, 220],
]);
t.mark("capture", t.the("fernhouse", "capture"));
t.mark("counter", t.the("desk", "work.0"), 0, -2.2);
t.nodes.push({ def: "node.resin", east: -128, north: -40, grade: 2 }, { def: "node.carbon", east: 128, north: 60, grade: 2 }, { def: "node.crystal", east: 124, north: -60, grade: 2 }, { def: "node.ore.copper", east: -70, north: -100, grade: 2 }, { def: "node.silica", east: 70, north: -100, grade: 2 });

edges(t, { most: 900 });
process.exit(t.finish("art/tools/sites/A1.mjs", [0, 0], arg("force")));
