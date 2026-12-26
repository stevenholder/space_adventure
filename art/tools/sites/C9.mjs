/**
 * Breakers, the Compact's outpost on the western shore (docs/visual/frontier/posts, layouts.json "C9"): twin pylons
 * over the Reed Gate road, a relay under its globe, a sea wall that covers the walk into the relay's back.
 *
 * node art/tools/sites/C9.mjs [--ground=<file of heights>] [--force]
 */
import { Town, along } from "./town.mjs";
import { edges } from "./edges.mjs";

const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}`))?.split("=")[1] ?? (process.argv.includes(`--${k}`) ? "yes" : null);
const t = new Town("C9", "compact", { r: 150, floor: ["yard", "paving", "paving_small"], seed: 91 });
t.pad(-58, -45.2, 78, 58, 0);
t.network();
t.read(arg("ground"));
const ragged = (pts, k = 7, open = false) => pts.flatMap((a, i) => { if (open && i === pts.length - 1) return [a]; const b = pts[(i + 1) % pts.length], n = Math.max(1, Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) / 13)); return Array.from({ length: n }, (_, j) => [0, 1].map((q) => Math.round((a[q] + (b[q] - a[q]) * j / n + (j ? k * (t.rnd() - 0.5) : 0)) * 10) / 10)); });
// The sea before the wall, and the creek that joins it on both sides of the causeway to Reed Gate.
const sea = [[-60, -47.4], [30, -47.4], ...ragged([[34, -52], [44, -78], [58, -108], [40, -138], [-20, -146], [-90, -136], [-122, -100], [-112, -62], [-84, -46], [-78, -30], [-66, -24]], 7, true), [-60, -30]];
const creek = ragged([[-64, 14], [-74, 10], [-86, 6], [-96, 24], [-104, 58], [-92, 96], [-66, 104], [-62, 74], [-68, 44]], 6);
t.cut.push({ polygon: sea, depth: -8, water: -3 }, { polygon: creek, depth: -5.4, water: -3 });

// ---- roads: the yard loop behind the relay, the walk along the sea ---------------------------------------------------
t.road(7, [[-30, 0, 0], [-30, 39, 0], [-29, 45, 0], [-23, 47.6, 0], [24, 47.6, 0], [32, 45, 0], [36, 39, 0]], 0);
t.road(2.5, [[-32.6, -6, 0], [-34, -26, 0], [-37, -39.4, 0], [28, -39.4, 0], [36, -34, 0]], 1);
t.road(2.5, [[0.5, 0, 0], [0.5, -39.4, 0]], 1);

t.join = [["seawall", "seawall_steps"], ["bulwark", "bulwark_corner"], ["bulwark_6", "bulwark_corner"], ["bulwark", "bulwark_end"], ["bulwark_6", "bulwark_end"], ["bulwark", "bulwark_6"], ["pylongate", "bulwark"], ["pylongate", "bulwark_6"], ["seawall", "bulwark_corner"], ["container", "container_pale"], ["rocks", "tetrapods"], ["tetrapods", "tetrapods"], ["bulwark", "bulwark"], ["seawall", "bulwark"], ["seawall_steps", "tetrapods"]];
// ---- the walls ------------------------------------------------------------------------------------------------------
const wall = (id, e, n, yaw) => t.add(id, e, n, yaw, 0, { with: "wall" });
for (const [i, id] of ["seawall", "seawall_steps", "seawall", "seawall", "seawall", "seawall_steps", "seawall"].entries()) wall(id, -48 + 12 * i, -44, 180);
wall("pylongate", -48, 0, 270);
const run = (ids, e, n, de, dn, yaw) => { for (const id of ids) { const w = /_6/.test(id) ? 6 : 12; e += de * w / 2; n += dn * w / 2; wall(id, e, n, yaw); e += de * w / 2; n += dn * w / 2; } };
run(["bulwark", "bulwark"], -51, -19, 0, -1, 270);        // from the south pylon to the sea
run(["bulwark", "bulwark_6", "bulwark"], -51, 19, 0, 1, 270);
wall("bulwark_corner", -51, 50.4, 0);
run(["bulwark", "bulwark", "bulwark", "bulwark", "bulwark", "bulwark", "bulwark_6"], -49.4, 54, 1, 0, 0);
wall("bulwark_end", 30, 54, 0); wall("bulwark_end", 58.6, 47.6, 30);
run(["bulwark", "bulwark", "bulwark"], 74, 45, 0, -1, 90);
wall("bulwark_corner", 73, 46.8, 0); wall("bulwark", 65.6, 47.2, 0);
wall("bulwark_end", 74, 7.2, 90); wall("bulwark_end", 74, -13.4, 90);
run(["bulwark", "bulwark"], 74, -15.4, 0, -1, 90);
wall("bulwark_corner", 73.4, -41, 0);
run(["bulwark", "bulwark_6"], 71.6, -41.6, -1, 0, 180);
wall("bulwark_end", 52.4, -42, 200); wall("bulwark_end", 33, -47, 200);

// ---- floors ---------------------------------------------------------------------------------------------------------
t.tiles("yard", 16, -25, 7, 7, 23);
t.tiles("yard", 16, -36, -22, 28, -6);
t.tiles("yard", 16, 41, -27, 73, -11);
t.tiles("paving_small", 8, 2, 7, 34, 15);
t.tiles("paving", 16, -36, -38, 28, -22);

// ---- what it is there for -------------------------------------------------------------------------------------------
t.add("relay", -12, 29, 180, 0);
t.add("barracks", 18, 24, 180, 0);
t.add("boatshed", -18, -20, 0, 0);
t.add("powerblock", 14, -20, 0, 0);
t.add("bunker", 58, -20, 0, 0);
t.keepDoors();
for (const [id, e, n, y] of [
  ["boatcradle", 5, -29.6, 90], ["boatcradle", 48, 14, 200], ["boatcradle", 54, 15, 200], ["gearrack", -2.4, -33, 270], ["gearrack", 45, 24, 180], ["gearrack", -30, -33, 0], ["gearrack", 19, -36.6, 0],
  ["container", 60, 30, 90], ["container_pale", 63, 30, 90], ["container", 46, 34, 40], ["container", -42, 40, 90], ["container_pale", -40, 33, 70],
  ["truck", 24, -9.6, 90], ["truck", -22, 16.4, 90], ["truck", 68, -14.4, 270], ["supplies", 49, -12, 0], ["supplies", 45, -28, 90], ["supplies", 8, 11, 0], ["supplies", -36, 12, 90], ["supplies", 30, 16, 90], ["supplies", -33, -20, 90], ["supplies", 2, 41, 0],
  ["medcase", -4, -10, 0], ["medcase", 52, 24, 20], ["cable", -34, -31, 0], ["cable", 26, -31, 0], ["cable", 33, 31, 0], ["cart", -8, -9.6, 60], ["cart", 28, 11, 20], ["forklift_empty", 47, -18, 100], ["reelbox", 0, 0, 0],
  ["lowwall", -10, 13, 0], ["lowwall", 10, -9.4, 0], ["lowwall", -30, -9.4, 0], ["lowwall", 45, 10, 0], ["lowwall", 60, 10, 0], ["lowwall", 28, 33, 0], ["lowwall", -40, 24, 90], ["lowwall", 46, -30, 0], ["lowwall", -22, -33.4, 0], ["lowwall", 10, -37, 0], ["lowwall", 67, 20, 90],
  ["planter", -2, 12.4, 0], ["planter", 26, 13, 0], ["planter", 32, -12, 90], ["bollards", 41.6, 28, 90],
  ["sign_breakers", -41.6, 8, 90], ["sign_breakers", 44, 8.4, 0], ["sign_breakers", 31, -8.6, 0], ["windsock", 30, -33, 0], ["windsock", 68, 42, 0],
  ["flagpole", -58, 9.6, 270], ["flagpole", -58, -9.8, 270], ["flagpole", 79, 7, 90], ["flagpole", 79, -14.6, 90], ["flagpole", 63, 53, 45], ["flagpole", 30, 58.6, 45], ["flagpole", 30, -50.4, 160], ["flagpole", -26, 9.4, 0], ["flagpole", 31, 9.4, 0], ["flag_great", -36, 24, 200], ["flag_great", 40.6, -34, 200],
  ["floodlight", -24.4, 24, 90], ["floodlight", 4, 42.6, 0], ["floodlight", -5, -24, 90], ["floodlight", 42, -20, 90], ["floodlight", 45, 28, 0], ["floodlight", -36, -36, 0], ["floodlight", 25, -28, 0],
  ["teeth", -60, 11, 280], ["teeth", 82, 9, 100],
].filter(([id]) => id !== "reelbox")) t.set(id, e, n, y);
for (const e of [-22, 8, 58]) t.set("lamp", e, 6.9, 0, { road: 0.2, must: false });
for (const e of [-34, 6, 28, 50]) t.set("lamp", e, -6.9, 180, { road: 0.2, must: false });
for (const e of [-30, -14, 12, 24]) t.set("lantern", e, -39, 180, { must: false });
// The causeway, and rock and concrete where the water works at it.
for (const s of [1, -1]) for (const [e, n, , yaw] of along([[-58, 0], [-66, -3.6], [-78, -9.4], [-91, -18], [-104, -24]], 8)) { const a = yaw * Math.PI / 180; t.set("guardrail", e + s * 7.4 * Math.cos(a), n - s * 7.4 * Math.sin(a), yaw + (s > 0 ? 270 : 90), { gap: 0.01, road: 0.1, must: false }); }
for (let e = -52; e <= 32; e += 8.8) if (![-36, 12].some((q) => Math.abs(e - q - 3) < 6)) t.tryAdd("tetrapods", e, -52.8 - 1.2 * t.rnd(), Math.floor(360 * t.rnd()), -3.3, -1, 1);
for (let e = -48; e <= 30; e += 12) t.tryAdd("surf", e, -58.5, 180, -3, -3, 1);
for (const line of [sea, creek]) for (const [e, n, , yaw] of along([...line, line[0]], 13)) if (!(n > -50 && e > -62 && e < 34 && n < -20)) t.tryAdd(t.rnd() < 0.3 ? "tetrapods" : "rocks", e + 3 * (t.rnd() - 0.5), n + 3 * (t.rnd() - 0.5), Math.floor(yaw + 90 * t.rnd()), Math.min(-0.4, t.ground(e, n)) - 0.8 - 0.5 * t.rnd(), 0.2, 1.4);
t.green([[["rocks"], 4.4, 7]], { reach: 122, edge: 0.4, where: (e, n) => e > 82 || n > 64 });
t.green([[["shrubs", "shrubs", "grove_low"], 3.4, 16], [["heath", "heath", "shrubs"], 2, 52]], { reach: 116 });

// ---- people ---------------------------------------------------------------------------------------------------------
const H = "npc.haven.";
t.map(t.ground);
t.staff({ relay: ["analyst", "tech", "controller", "planner"], barracks: ["steward"], boatshed: ["fitter", "rigger"], powerblock: ["tech", "millwright"], bunker: ["loader"] }, H, 11);
t.walks([
  ["courier", [[-20, -39.4], [-2, -39.4]]], ["bosun", [[26, -39.4], [8, -39.4]]], ["runner", [[1, 10], [1, 15], [-4, 15]]],
  ["porter", [[42, -9], [44, -14], [50, -15]]], ["stevedore", [[41, 20], [41, 30]]], ["custodian", [[-34, 30], [-34, 42]]], ["surveyor", [[60, 40], [66, 36]]],
], H);
t.garrison([
  ["gunner", -48, 6, 270, 7.4], ["guard", -46.6, 7.6, 270], ["guard", -56, -9.2, 270, 0], ["guard", 71, 5.6, 90], ["guard", 71, -9.4, 90],
  ["guard", 43, 45, 40], ["guard", 42, -33, 150], ["gunner", -3, 24, 135, 4.8], ["gunner", -20.3, 23.8, 225, 4.8], ["guard", -8, 24, 180, 0.08],
  ["guard", -17, 36, 0, 0.08], ["guard", 58, -22, 0, 0.08], ["gunner", -26, -15, 0, 6.6], ["guard", 3, -33, 180],
]);
t.mark("capture", t.the("relay", "capture"));
t.mark("counter", t.the("bunker", "work.1"));
t.nodes.push({ def: "node.crystal", east: 92, north: 44, grade: 3 });

edges(t, { most: 300, rounded: true });
process.exit(t.finish("art/tools/sites/C9.mjs", [-20, 0], arg("force")));
