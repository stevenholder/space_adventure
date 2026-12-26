/**
 * High Weir, the Assembly's town under the dam (docs/visual/frontier/towns, layouts.json "A2"): a lake held seven
 * metres over the streets, four jade hoist towers over three falls, a gorge, and three pipes over the road into a
 * turbine hall of white petals.
 *
 * node art/tools/sites/A2.mjs [--ground=<file of heights>] [--force]
 */
import { Town, along } from "./town.mjs";
import { edges } from "./edges.mjs";

const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}`))?.split("=")[1] ?? (process.argv.includes(`--${k}`) ? "yes" : null);
const t = new Town("A2", "assembly", { r: 190, floor: ["verge_long", "verge", "verge_half", "verge_slim", "verge_patch", "yard", "yard_half", "pad", "lake", "boom"], seed: 202 });
const LAKE = 5.9, DEEP = -8.2, DAM = 66;

// ---- the ground: the town flat, a bank round the lake, a shelf behind the weir, a gorge ------------------------------
t.pad(-126, -90, 49, 62, 0);
t.pad(49, -90, 132, 18, 0);
t.pad(112.6, 63, 124, 90, 7.1);                            // the ends of the crest, on the banks
t.pad(-126, 63, -98, 90, 7.1);
t.pad(-97, 69.4, 111.6, 110, 4.6);                         // the shelf behind the weir
t.level.push(
  { east: 142, north: 137, width: 13, depth: 90, height: 7.4, yaw: 30 }, { east: -146, north: 122, width: 15, depth: 72, height: 7.6, yaw: -44 },
  { east: -106, north: 184, width: 76, depth: 26, height: 10.5, yaw: 12 }, { east: -10, north: 200, width: 100, depth: 24, height: 7.8 }, { east: 98, north: 190, width: 100, depth: 28, height: 12, yaw: -8 },
);
// Water has a lattice of 17 m: the lake's own edge lies under a shelf 24 m behind the weir, and still water (struct.assembly.lake) covers that.
t.cut.push({ polygon: [[-100, 88], [111, 88], [128, 116], [148, 150], [120, 172], [40, 186], [-60, 184], [-128, 160], [-150, 134]], depth: 5.3, water: LAKE - 0.1 });
t.cut.push({ polygon: [[-104, 110], [110, 110], [128, 134], [132, 158], [40, 178], [-56, 176], [-122, 152], [-134, 136]], depth: 0.6, water: LAKE - 0.1 });
t.cut.push({ polygon: [[-98, 62], [112, 62], [112, 88], [-98, 88]], depth: 5.3, water: DEEP });
// Outside the banks the water's lattice is told that it is low, or it would stand on their outer side.
t.cut.push({ polygon: [[117, 63], [118, 92], [141, 134], [164, 177], [150, 192], [95, 192], [40, 201], [-60, 201], [-110, 187], [-168, 146], [-120, 95], [-112, 63], [-150, 63], [-230, 140], [-150, 250], [200, 250], [214, 176], [160, 92], [150, 63]], depth: 14, water: DEEP });
const bed = [[72, 65, 15.5], [73, 44, 15], [84, 31, 9], [98, 14, 6.5], [113.4, 5, 5], [130, 1, 6], [165, -5, 8], [215, -12, 10], [270, -14, 12]];
const side = (k) => bed.map(([e, n, w], i) => { const a = bed[Math.max(0, i - 1)], b = bed[Math.min(bed.length - 1, i + 1)], d = Math.hypot(b[0] - a[0], b[1] - a[1]); return [e + k * w * (b[1] - a[1]) / d, n - k * w * (b[0] - a[0]) / d]; });
t.cut.push({ polygon: [...side(1), ...side(-1).reverse()], depth: -12.5, water: DEEP });
t.network(); t.gates = [];
t.allow = [/bridge_track/, /^checkpoint .* stands on a road/];
t.read(arg("ground"));

// ---- lanes ------------------------------------------------------------------------------------------------------------
t.road(7, [[-64, -21, 0], [-64, 37, 0], [21, 37, 0], [21, -21, 0]], 1);
t.road(7, [[21, 12, 0], [47, 12, 0], [47, -21, 0]], 1);
t.road(2.5, [[-64, 37, 0], [-64, 57, 0]], 1);
t.road(2.5, [[118, 31, 0], [112, 46, 0], [106, 57, 0]], 1);
t.road(3, [[21, -65, 0], [44, -65, 0], [128, -65, 0]], 1);

// ---- the weir -----------------------------------------------------------------------------------------------------------
t.join = [["weir", "weir_wall"], ["weir", "weir_steps"], ["weir_wall", "weir_steps"], ["weir_wall", "weir_wall"], ["weir", "lake"], ["penstock", "weir_wall"], ["penstock", "turbines"], ["rowhouse", "rowhouse"]];
for (const e of [-88, -56, -40, -24, -8, 8, 24, 40]) t.add("weir_wall", e, DAM, 180, 0, { with: "dam" });
t.add("weir_steps", -72, DAM, 180, 0, { with: "dam" });
t.add("weir", 72, DAM, 180, 0, { with: "dam" });
t.add("weir_steps", 104, DAM, 180, 0, { with: "dam" });
for (let i = 0; i < 6; i++) t.add("lake", -82 + 36 * i, 90, 0, LAKE + 0.05, { with: "dam" });
for (let i = 0; i < 13; i++) t.add("boom", -92 + 16 * i, 110 + 1.6 * Math.sin(i * 1.3), 4 * Math.sin(i * 1.9), LAKE, { with: "dam" });
t.add("bridge_track", 113.4, 7.5, 102.2, 0);

// ---- what the water drives ------------------------------------------------------------------------------------------------
t.add("turbines", -22, 8, 270, 0, { with: "dam" });
for (const e of [-32.4, -19, -5.6]) t.add("penstock", e, 45.6, 0, 0, { with: "dam" });
t.add("pumphall", -94, 34.6, 180, 0);
t.add("gauge", 40, 46, 180, 0);
t.add("store", -45, 51.4, 270, 0);
t.add("basin", 76, -2, 180, 0);
t.add("tank", 60, 1, 0, 0);
t.add("workshop", -94, -40, 0, 0);
t.add("dispatch", -4, -48, 0, 0);
t.add("pad", -36, -50, 0, 0.02);
for (const e of [59, 87.6, 116.2]) { t.add("rowhouse", e, -54, 180, 0); t.add("rowhouse", e, -77, 0, 0); }
t.add("checkpoint", -88, -82, 54, 0);
t.keepDoors();
for (const [e, n, y] of [[-55, 0, 90], [-55, 16, 90], [-84, -20, 0], [-100, -20, 0]]) t.set("yard_half", e, n, y, { gap: 0, road: 0 });

for (const [id, e, n, y] of [
  ["desk", -56, 41.6, 180], ["crates", -37.6, 45, 90], ["crates", -58.4, 30, 80], ["cart", -57.6, -9, 20], ["crates", -57, -12.6, 100], ["trolley", -56, 45, 90], ["low_wall", -58.6, 8, 90], ["low_wall", -51, 24, 0],
  ["low_wall", 14, 0, 90], ["low_wall", 14, -8, 90], ["crates", 9, 14, 90], ["bed", 13.4, 14, 90], ["bed", 12.6, 8, 90], ["bench", 9.4, 4, 270], ["maple", 10, 21, 0], ["maple", 9.4, -4, 90],
  ["low_wall", -72, -46, 90], ["low_wall", -56.4, -44, 90], ["crates", -71.6, -36, 90], ["crates", -73, -30, 10], ["fuelstand", -106, -17, 180], ["cart", -78, -25, 90], ["crates", -114.6, -34, 90], ["crates", -73.4, -52, 180],
  ["low_wall", -50, -32, 0], ["low_wall", -28, -32, 0], ["crates", -20, -36, 10], ["crates", -20, -62, 100], ["cart", -20.4, -52, 0], ["bench", 4, -36, 0], ["bed", -4, -34.6, 0], ["bed", 9, -34.6, 0], ["island", 12, -58, 90], ["low_wall", 14, -32, 90],
  ["low_wall", 28, -12, 90], ["low_wall", 35, 6, 0], ["planter", 34, -4, 0], ["maple", 38, -5, 40], ["bench", 34, -9.6, 180], ["low_wall", 54, -12, 90], ["awning", 34, 24, 180], ["stall", 34, 19, 180], ["stall", 41, 19, 180], ["crates", 46, 20, 90], ["stall", 48, 25, 270],
  ["low_wall", 27, 30, 90], ["low_wall", 27, 45, 90], ["crates", 30, 55, 0], ["low_wall", 40, 34, 0], ["railing", 53, 46, 270], ["bench", 49.6, 30, 270], ["tank_ball", 88, -13, 0], ["pipe_run", 78, 15, 0], ["pipe_run", 66, 14, 0], ["pipe_run", 92, -4, 90],
  ["low_wall", 97, -13, 7], ["crates", 100, -5, 90], ["low_wall", 122, 22, 97], ["low_wall", 108, 19, 97], ["crates", 104, -30, 10], ["low_wall", 120, -14, 90],
  ["potting", -72, 30, 90], ["bed", -72, 22, 90], ["bed", -72, 14, 90], ["crates", -73, 6, 90], ["low_wall", -72, -6, 90], ["tank", -122, 32, 0], ["crates", -79, 13, 0], ["low_wall", -100, 11, 0], ["cart", -84, 13, 90], ["pipe_run", -118, 47, 90], ["drying", 44, -72, 0], ["bench", 73.3, -66.8, 0], ["bench", 101.8, -63.2, 180],
  ["planter", 73.3, -46, 0], ["planter", 101.9, -46, 0], ["cart", 40, -61, 80], ["low_wall", 38, -48, 90], ["glasshouse", 60, -36, 90], ["glasshouse", 78, -36, 90], ["bed", 92, -34, 0], ["bed", 92, -38, 0], ["bed", 98, -34, 0], ["potting", 70, -29.6, 0],
  ["banner", -74, -62, 60], ["banner", -56, -26.4, 0], ["banner", -56, -58, 30], ["banner", -118, 4, 290], ["banner", -73, -13, 300], ["banner", -57.4, 24, 270], ["banner", 28, -28, 180], ["banner", 14.6, -44, 200], ["banner", 30, -62, 160], ["banner", 125, 24, 60], ["banner", 105, 28, 40], ["banner", 118, -8, 90], ["banner", 53.6, -28, 120],
  ["sign", -73, -24.6, 240], ["sign", 14.6, -27.6, 200], ["sign", 104.6, -27.4, 100], ["sign", -70, 42, 300],
]) t.set(id, e, n, y);
for (const [pts, off, step, yaw] of [[[[-64, -14], [-64, 33]], 5, 15, 270], [[[-52, -21], [100, -21]], -8.4, 19, 0], [[[-56, 37], [18, 37]], 5, 16, 180], [[[21, -16], [21, 33]], 5, 16, 90], [[[21, -34], [21, -62]], -5, 14, 90], [[[36, -65], [126, -65]], 2.6, 18, 180]])
  for (const [e, n, , h] of along(pts, step)) { const a = (h + 90) * Math.PI / 180; t.set("lamp", e + off * Math.sin(a), n + off * Math.cos(a), yaw, { must: false }); }
t.keepDoors();
t.probe = "fir_b";

// ---- green ------------------------------------------------------------------------------------------------------------
const lake = (e, n) => n > 60 && n < 172 && e > -104 && e < 122, bank = (e, n) => n > 60 && !lake(e, n);
const gorge = (e, n) => e > 46 && n > -22 && n < 62 && !(e < 90 && n < 18) && !(e < 57 || (e < 62 && n < 32)) && !(n > 50 && e < 100);
const wild = (e, n) => bank(e, n) || n < -92 || e < -126 || (e > 126 && n < -8) || (e < -60 && n < -68) || (e < 14 && e > -50 && n < -72);
t.green([[["firs"], 6, 46], [["fir_a", "fir_a", "fir_b"], 3.4, 90], [["thicket"], 4.6, 50], [["rock_b", "rock_a"], 3, 22]], { reach: 180, edge: 0.16, where: wild });
t.green([[["fir_a", "fir_b"], 3, 14], [["rock_b", "rock_a", "rock_b"], 3, 16], [["thicket"], 4.4, 16], [["fern", "shrub"], 1.4, 24]], { reach: 150, where: gorge });
t.green([[["maple", "fir_b"], 3, 24], [["thicket"], 4.2, 30], [["lupin", "shrub", "fern"], 1.5, 40]], { reach: 150, where: (e, n) => !wild(e, n) && !lake(e, n) && !gorge(e, n) });

// ---- people -----------------------------------------------------------------------------------------------------------
const H = "npc.haven.", at = (id, name, i) => { const p = t.the(id, name, i); return [p.east, p.north, p.yaw, p.height]; };
t.map(t.ground);
t.staff({
  turbines: ["millwright", null, "controller", "tech", null], pumphall: ["tech", "fitter"], gauge: ["surveyor"], workshop: ["breaker", "fitter", null, "millwright"], dispatch: ["controller"], store: ["stevedore", "trader"],
  desk: ["trader"], fuelstand: ["tech"], stall: ["trader", null, "courier"], potting: ["grower", "botanist"], basin: ["sampler"], glasshouse: ["grower"],
}, H, 22);
t.walks([
  ["loader", [[-48, 38.6], [-57, 26], [-57, 4]]], ["runner", [[-64, 48], [-63, 30], [-60, 5]]], ["porter", [[21, 22], [34, 14.4], [21, -8]]], ["runner", [[44, -65], [90, -65], [124, -65]]],
  ["porter", [[21, -62], [20, -40], [6, -30]]], ["surveyor", [[110, 40], [116, 28]]], ["loader", [[-84, -18], [-70, -26], [-70, 2]]],
], H);
const crest = 7.12;
t.garrison([
  ["gunner", ...at("turbines", "post.0")], ["guard", ...at("turbines", "post.1")], ["guard", ...at("gauge", "post.0")], ["gunner", ...at("workshop", "post.0")], ["guard", ...at("dispatch", "post.0")],
  ["guard", ...at("rowhouse", "post.0", 0)], ["guard", -76, 65.8, 200, crest], ["gunner", 30, 65.8, 180, crest], ["guard", 116.6, 28, 40], ["guard", -79, -74, 230],
]);
t.mark("capture", t.the("turbines", "capture"));
t.mark("counter", t.the("desk", "work.0"), 0, -2.2);
t.nodes.push({ def: "node.ore.copper", east: 142, north: 34, grade: 2 }, { def: "node.crystal", east: 150, north: -38, grade: 2 }, { def: "node.carbon", east: -40, north: -104, grade: 2 }, { def: "node.resin", east: -140, north: -60, grade: 2 }, { def: "node.silica", east: 56, north: -108, grade: 2 });

edges(t, { most: 900 });
process.exit(t.finish("art/tools/sites/A2.mjs", [0, -21], arg("force")));
