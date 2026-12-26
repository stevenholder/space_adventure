/**
 * Davit, the Compact's rescue depot west of Haven Lock (docs/visual/frontier/posts, layouts.json "C5"): a lifeboat
 * between two arms over the way into the rescue hall, a gantry over the freight, fuel south of the road.
 *
 * node art/tools/sites/C5.mjs [--ground=<file of heights>] [--force]
 */
import { Town } from "./town.mjs";
import { edges } from "./edges.mjs";

const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}`))?.split("=")[1] ?? (process.argv.includes(`--${k}`) ? "yes" : null);
const t = new Town("C5", "compact", { r: 150, floor: ["yard", "paving", "paving_small"], seed: 51 });
t.pad(-76, -56, 78, 56, 0);
t.network();
t.read(arg("ground"));

// ---- roads: round the back of the hall, through the freight yard by two lanes, past the fuel ------------------------
t.road(7, [[-36, 49, 0], [16, 49, 0], [25, 43, 0], [25, 0, 0]], 1);
t.road(7, [[-35, -31, 0], [25, -31, 0]], 1);
t.road(5, [[25, 29.5, 0], [58, 29.5, 0], [68, 28.6, 0]], 1);
t.road(5, [[25, 38.5, 0], [60, 38.5, 0], [70, 30, 0]], 1);
t.road(6, [[-24, -31, 0], [-24, -19, 0], [-20, -6, 0]], 1);
t.road(6, [[13, -31, 0], [13, -19, 0], [10, -6, 0]], 1);
t.road(2.5, [[25, 46, 0], [58, 49, 0], [73, 42, 0], [74, 8, 0]], 1);

// ---- floors ---------------------------------------------------------------------------------------------------------
t.tiles("yard", 16, -29, 7, 19, 39);
t.tiles("yard", 16, -26, -28, 22, -12);
t.tiles("yard", 16, -70, 10, -54, 42);
t.tiles("paving_small", 8, -54, 10, -46, 42);
t.tiles("paving_small", 8, -52, -34, -44, -10);

// ---- what it is there for -------------------------------------------------------------------------------------------
t.add("rescuehall", -6, 35, 180, 0);
t.add("davits", -6, 16, 180, 0, { with: "hall" });
t.add("freightyard", 43, 34, 90, 0);
t.add("fuelstand", -12.4, -19.4, 0, 0);
t.add("fuelstand", 1.4, -19.4, 0, 0);
t.add("fueltanks", -5, -45, 0, 0);
t.add("crewhouse", -60, -26, 0, 0);
t.keepDoors();
t.keep.push({ e: -6, n: 14, r: 7 }, { e: 25, n: 34, r: 7 });

// ---- boats on their cradles, gear, freight, what one takes cover behind ---------------------------------------------
for (const [id, e, n, y] of [
  ["boatcradle", 16.6, 36, 180], ["boatcradle", -62, 34, 200], ["boatcradle", -67.4, 33, 200], ["boatcradle", -62, 17, 340],
  ["gearrack", -48.6, 24, 270], ["gearrack", -48.6, 30, 270], ["gearrack", -56, 40, 180], ["gearrack", 15.6, 27, 180], ["gearrack", -27.4, 36, 270],
  ["medcases", -25.6, 26, 90], ["medcases", 15, 23, 0], ["medcases", 33, 47.4, 0], ["medcase", -27, 32, 10], ["medcase", -53, 15, 30],
  ["container", 60.6, 45, 20], ["container_pale", -69, 23, 90], ["container", -51, 37, 90], ["container_pale", 32, 18, 0], ["container", 17.6, -38, 90], ["container_pale", -24, -39, 90],
  ["truck", 18, 9.6, 90], ["truck", -43.4, 12.6, 0], ["truck", -12, -25.6, 90], ["truck", 64, 13, 60],
  ["supplies", -26, 39, 90], ["supplies", 16, 43.6, 0], ["supplies", 20, -13, 0], ["supplies", 32, 24, 0], ["supplies", -45, -26, 90],
  ["cable", -56, 11.6, 0], ["cable", 21, -24, 0], ["cable", -45, -33, 90], ["cart", -14, 9, 40], ["cart", 9, 9, 100], ["cart", -48, -14, 20], ["cart", 30, 25.6, 200],
  ["forklift", 14.6, 19.6, 200], ["forklift_empty", 34, 22.6, 90], ["forklift_empty", -53, 27, 10],
  ["lowwall", -27, 12, 90], ["lowwall", -27, 18, 90], ["lowwall", 16.4, 15, 90], ["lowwall", -46, -10, 0], ["lowwall", 6, -9, 0], ["lowwall", -4, -9, 0], ["lowwall", 33, 10, 90], ["lowwall", 42, 12, 0], ["lowwall", -46, 45, 90], ["lowwall", 20, -44, 90], ["lowwall", -30, -47, 90], ["lowwall", -72, -10, 90],
  ["planter", -46, -36, 90], ["planter_tree", -44, -20, 0], ["planter_tree", -45.6, 7.8, 0], ["planter", 34, -10, 0], ["bollards", -10, -37, 0], ["bollards", 47, 15.6, 0], ["stop", -50, -44, 60],
  ["sign_davit", -26.6, 9, 0], ["sign_davit", 31, -9.6, 0], ["sign_davit", -44, 9.2, 0],
  ["flagpole", -19, 8.4, 0], ["flagpole", 7, 8.4, 0], ["flagpole", -44, -8.4, 0], ["flagpole", -45, 48, 0], ["flagpole", -26, -48, 0], ["flagpole", 26, -42, 0], ["flagpole", 56, 9, 0], ["flagpole", 30, 48, 0], ["flag_great", -27.6, 23, 200], ["flag_great", 34, 8.8, 200],
]) t.set(id, e, n, y);
for (const [e, n, y] of [[-27.6, 45.6, 0], [20, 24, 90], [30, 15, 0], [60.4, 22, 0], [-46.6, 18, 90], [-72, 27, 90], [-28, -14.6, 0], [18.6, -16, 0], [12, -39.6, 0], [-46, -31, 90]]) t.set("floodlight", e, n, y);
for (const e of [-66, 40, 62, 84]) t.set("lamp", e, 7, 0, { road: 0.3, must: false });
for (const e of [-54, -8, 44, 70]) t.set("lamp", e, -7, 0, { road: 0.3, must: false });
// Rails where the road runs over open ground.
for (let e = 44; e <= 100; e += 8) t.set("guardrail", e, -7.2 + Math.max(0, e - 88) * 0.12, 0, { gap: 0.02, road: 0.2, must: false });
for (let e = -72; e <= -48; e += 8) t.set("guardrail", e, 7.6, 180, { gap: 0.02, road: 0.2, must: false });
for (let n = -48; n <= -40; n += 8) t.set("guardrail", -44.6 + (n + 40) * 0.5, n, 58, { gap: 0.02, road: 0.2, must: false });

t.green([[["rocks"], 4.4, 22]], { reach: 122, edge: 0.35 });
t.green([[["grove_low", "grove_low", "grove"], 4.8, 20], [["shrubs"], 3, 46], [["heath", "heath", "sapling"], 1.9, 84]], { reach: 118 });

// ---- people ---------------------------------------------------------------------------------------------------------
const H = "npc.haven.";
t.map(t.ground);
t.staff({ rescuehall: ["yardmaster", "fitter", "medic", "controller"], davits: ["rigger"], freightyard: ["loader"], crewhouse: ["steward", "analyst"], fuelstand: ["tech"], fueltanks: [null, "tech"] }, H);
t.walks([
  ["porter", [[-22, 24.6], [-10, 24], [-4, 23]]], ["stevedore", [[33, 29.6], [45, 29.6], [56, 32]]], ["bosun", [[-58, 27], [-58, 13]]],
  ["courier", [[-48, -15], [-45, -12]]], ["runner", [[34, 47.4], [58, 48.8], [73, 41]]], ["mechanic", [[-1, 24], [6, 24.4]]],
].map(([w, p]) => [w === "mechanic" ? "fitter" : w, p]), H);
const g = 5.3;
t.garrison([
  ["gunner", -9.4 - 4, 13.6, 180, g], ["guard", 7, -10.6, 180], ["guard", -28, 8.6, 270], ["guard", 57.6, 24, 90],
  ["guard", -18, 41, 180, g], ["gunner", -2, 29.8, 180, 11],
]);
t.mark("capture", t.the("rescuehall", "capture"));
t.mark("counter", t.the("rescuehall", "work.1"));
t.nodes.push({ def: "node.ore.iron", east: 74, north: 52, grade: 3 }, { def: "node.silica", east: -72, north: -50, grade: 3 });

edges(t, { most: 350, rounded: true });
process.exit(t.finish("art/tools/sites/C5.mjs", [0, 10], arg("force")));
