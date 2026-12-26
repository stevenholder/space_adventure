/**
 * Beacon, the Compact's depot on the road to Stillwater (docs/visual/frontier/posts, layouts.json "C6"): a cold
 * store under two amber lamps, two roofs trucks drive through, tanks and pumps that hide the trail from Kelp.
 *
 * node art/tools/sites/C6.mjs [--ground=<file of heights>] [--force]
 */
import { Town } from "./town.mjs";
import { edges } from "./edges.mjs";
import { yards } from "./yards.mjs";

const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}`))?.split("=")[1] ?? (process.argv.includes(`--${k}`) ? "yes" : null);
const t = new Town("C6", "compact", { r: 150, floor: ["yard", "paving", "paving_small"], seed: 61 });
t.pad(-76, -56, 60, 64, 0);
t.network();
t.read(arg("ground"));

// ---- roads: the loop round the west bay, the way out in the east, the spine to the gate, the pull-in for fuel -------
t.road(7, [[-69, -9, 0], [-70, 9, 0], [-59, 25, 0], [-26, 25, 0], [-20, 21.5, 0], [8, 21.5, 0], [14, 25, 0], [64, 25, 0]], 1);
t.road(8, [[-6, -9, 0], [-6, 30, 0]], 0);   // six metres west of the plan, before the gate
t.road(7, [[-66, -9, 0], [-58, -20, 0], [-50, -24.4, 0], [-42, -24.4, 0], [-34, -19, 0], [-26, -9, 0]]);
t.road(2.5, [[-33, -45, 0], [-30, -26, 0], [-9, -16, 0], [0, -9, 0]]);
t.road(2.5, [[0, -9, 0], [32, -21, 0], [34, -28, 0]]);

// ---- floors ---------------------------------------------------------------------------------------------------------
t.tiles("yard", 16, -72, -3, 56, 29);
t.tiles("paving_small", 8, -64, 29, 40, 37);
t.tiles("paving_small", 8, -64, 37, -56, 61);
t.tiles("paving_small", 8, 40, 29, 56, 61);
t.tiles("paving", 16, -28, -53, 52, -21);

// ---- what it is there for -------------------------------------------------------------------------------------------
t.add("coldstore", -6, 46, 180, 0);
t.add("transfer", -35, 11, 180, 0);
t.add("transfer", 36, 9, 180, 0);
t.add("pylon", -18.5, 30, 0, 0);
t.add("pylon", 6.5, 30, 0, 0);
t.add("tank", -17, -38, 180, 0);
t.add("tank", 7, -38, 180, 0);
t.add("pumphouse", 36, -38, 0, 0);
for (let e = -21; e < 26; e += 8) t.add("pipes", e, -50.2, 0, 0);
t.add("fuelstand", -46, -28.4, 0, 0);
t.add("dewars", 47, 47, 90, 0);
t.keepDoors();
t.keep.push({ e: -6, n: 22, r: 9 });

// ---- what waits, and what one takes cover behind --------------------------------------------------------------------
for (const [id, e, n, y] of [
  ["medcases", -21, 32, 0], ["medcases", 11, 32, 0], ["medcases", 49, 40, 90], ["medcases", -64, 38, 90], ["medcases", 57, 14, 90], ["medcases", -14.6, 9, 90],
  ["medcase", 14.6, 14, 20], ["medcase", -53, 31, 10], ["medcase", 27, 31.6, 0], ["medcase", -55, 2.6, 0], ["medcase", 13, 4.4, 0],
  ["forklift", -31, 30.8, 100], ["forklift", 55.6, 8.6, 200], ["forklift_empty", -58, 8.6, 60], ["forklift_empty", 24, 30.6, 260], ["forklift", 16, 9.6, 30],
  ["container", -64, 46, 90], ["container_pale", -64, 53, 90], ["container", -73, 24, 90], ["container_pale", 47, 57, 0], ["container", 48.6, 31.6, 0], ["container", -28, -33, 90], ["container_pale", 52, -26, 0], ["container_pale", -14, -23, 0],
  ["truck", -34, 0.6, 90], ["truck", 40, -0.6, 270], ["truck", 52, -36, 0], ["truck", -57, -31, 30],
  ["supplies", -41, 31, 0], ["supplies", 34, 31, 0], ["supplies", -4.6, -24.6, 0], ["supplies", 19, -26, 90], ["supplies", 25, -48, 0], ["supplies", -72, 33, 90],
  ["cable", 20, -31, 0], ["cable", -5, -34, 90], ["cart", 9, 11, 200], ["cart", 26, -25, 90], ["cart", -48, 31, 80],
  ["lowwall", -5, -31, 90], ["lowwall", -28, -40, 90], ["lowwall", 20, -40, 90], ["lowwall", 8, 1.4, 90], ["lowwall", -8, 0, 90], ["lowwall", -74, 40, 90], ["lowwall", 46, 21, 0], ["lowwall", 20, -19, 0],
  ["bollards", 0, -26, 0], ["bollards", -38, -30, 90], ["sign_beacon", 6, -1.6, 0], ["sign_beacon", -76, 3, 0], ["sign_beacon", 57, -2, 0],
]) t.set(id, e, n, y);
for (const [e, n, y] of [[-74, 14, 90], [-31, 20, 0], [-54, 20, 0], [30, 19.6, 0], [54, 18.4, 0], [-4, -19, 0], [44, -20, 0], [-38, -34, 0], [-76, 32, 90], [50, 52, 0], [21, -54, 0], [-28, -53, 0]]) t.set("floodlight", e, n, y);
for (const [e, n, y] of [[-12, 6, 0], [0, 6, 0], [-80, -8, 0], [-9, -18, 0], [51.6, 33, 0], [58, -22, 0], [52, -48, 0], [-39, -47, 0], [-22.6, 29, 0], [9.6, 28.6, 0]]) t.set("flagpole", e, n, y);
for (const e of [-50, -22, 14, 34]) t.set("lamp", e, -1.9, 180, { road: 0.3 });
for (const e of [-18, 14, 40]) t.set("lamp", e, -16.2, 0, { road: 0.3 });
for (const [e, n] of [[-46, 63], [-20, 63.4], [6, 63], [30, 63.4]]) t.set("dewars", e, n + 4, 0, { must: false });
for (const [e, n, y] of [[-24, 1.8, 0], [24.6, 1.6, 0], [-66, 29, 30]]) t.set("planter", e, n, y, { must: false });

t.green([[["rocks"], 4.4, 12]], { reach: 118, edge: 0.45 });
t.green([[["grove", "grove", "grove_low"], 4.8, 26], [["shrubs"], 3, 44], [["heath", "heath", "tree"], 1.9, 60]], { reach: 114 });

// ---- people ---------------------------------------------------------------------------------------------------------
const H = "npc.haven.";
t.map(t.ground);
t.staff({ coldstore: ["controller", "analyst", "sorter", "sorter", null, null, "handler"], transfer: ["planner", "loader"], pumphouse: ["tech", "millwright"], fuelstand: ["fitter"] }, H);
t.walks([
  ["loader", [[-12, 24], [-12, 12], [-15, 5]]], ["stevedore", [[9, 14], [16, 17], [28, 15.4]]], ["porter", [[-3, 30], [-3, 15], [10, 4]]],
  ["courier", [[30, -29], [22, -23], [8, -19]]], ["medic", [[-13, 27], [-24, 27.4], [-27, 27.4]]], ["runner", [[-28, -23], [-14, -27], [-5, -44]]],
], H);
const g = 4.6;
t.garrison([
  ["guard", -11, 28, 180], ["gunner", -50, 38, 200, 7.3], ["gunner", 4, 36.4, 165, 10], ["guard", 57, -5, 90],
  ["guard", -4, 52.4, 180, g], ["guard", 30, -33.6, 0, 0.08],
]);
t.mark("capture", t.the("coldstore", "capture"));
t.mark("counter", t.the("coldstore", "work.1"), 0, 0);
t.nodes.push({ def: "node.ice", east: -58, north: -48, grade: 3 }, { def: "node.ore.iron", east: 66, north: 56, grade: 3 });

edges(t, { most: 350, rounded: true });
yards(t);
process.exit(t.finish("art/tools/sites/C6.mjs", [0, 10], arg("force")));
