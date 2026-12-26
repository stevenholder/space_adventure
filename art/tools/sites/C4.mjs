/**
 * Bell Sound, the Compact's storm-watch town (docs/visual/frontier/towns, layouts.json "C4"): the siren tower over the
 * sound, the cable run below the street from its foot to the cellar of the boathouse, a shelter with turf on its back.
 *
 * node art/tools/sites/C4.mjs [--ground=<file of heights>] [--force]
 */
import { Town, along, turn } from "./town.mjs";
import { edges } from "./edges.mjs";

const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}`))?.split("=")[1] ?? (process.argv.includes(`--${k}`) ? "yes" : null);
const t = new Town("C4", "compact", { r: 200, floor: ["yard", "paving", "paving_small", "pad"], seed: 41 });
const W = -6.2, RUN = -3.4, V1 = 1.7, V2 = 3.5;
t.pad(-136, -48, 128, 57, 0);
t.pad(-136, -66, 33, -53.6, 0);
t.pad(83, -66, 128, -48, 0);
t.pad(-34, 59.4, 50, 79.4, V1);
t.pad(-34, 81.6, 50, 101, V2);
t.join.push(["boathouse", "trench"], ["drywall", "slatehouse"], ["surf", "tetrapods"], ["rocks", "tetrapods"], ["rocks", "rocks"], ["trench", "trench_bridge"], ["trench_end", "trench_stairs"]);
t.network();
t.read(arg("ground"));
const ragged = (pts, k = 7) => pts.flatMap((a, i) => { if (i === pts.length - 1) return [a]; const b = pts[i + 1], n = Math.max(1, Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) / 13)); return Array.from({ length: n }, (_, j) => [0, 1].map((q) => Math.round((a[q] + (b[q] - a[q]) * j / n + (j ? k * (t.rnd() - 0.5) : 0)) * 10) / 10)); });
const west = ragged([[-176, -96], [-150, -76], [-120, -72], [-60, -74], [0, -71], [40, -69]]), east = ragged([[80, -69], [124, -72], [160, -78], [196, -104]]);
const sea = [...west, [53.6, -66], [53.6, -44.6], [64.4, -44.6], [64.4, -66], ...east, [204, -150], [140, -200], [20, -210], [-100, -204], [-180, -150]];
t.cut.push({ polygon: sea, depth: -14, water: W });
t.cut.push({ polygon: [[-61, -52.6], [36.5, -52.6], [36.5, -57], [48, -57], [48, -45], [36.5, -45], [36.5, -49.4], [-61, -49.4]], depth: RUN - 1.6 });

// ---- roads ----------------------------------------------------------------------------------------------------------
t.road(7, [[-88, 49, 0], [57, 49, 0]], 0);
t.road(6, [[22, 0, 0], [22, -18, 0], [28, -24, 0]], 1);
t.road(3, [[71, 76, 0], [61, 76, 0.7], [50, 76, V1], [-32, 76, V1]], 1);
t.road(3, [[82, 96, 0], [66, 97.6, 1.8], [50, 97.6, V2], [-32, 97.6, V2]], 1);
t.road(2.5, [[-88, 0, 0], [-88, -40, 0], [-80, -47, 0]], 1);
t.road(2.5, [[-56, -46.6, 0], [32, -46.6, 0]], 0);
t.road(6, [[97, 4, 0], [97, 14, 0]], 0);
t.road(5, [[84, 3, 0], [90, -14, 0], [97, -24, 0]], 1);

// ---- floors ---------------------------------------------------------------------------------------------------------
t.tiles("yard", 16, 36, -22, 84, -6);
t.tiles("paving", 16, -16, 6, 24, 14);
t.tiles("paving_small", 8, -38, 14, -22, 38);
t.tiles("yard", 16, 72, -2, 88, 30);

// ---- the places -----------------------------------------------------------------------------------------------------
t.add("siren", -67, -30, 0, 0);
t.add("boathouse", 59, -43, 0, 0, { with: "run" });
for (let e = -54; e <= 30; e += 12) t.add({ "-54": "trench_stairs", "-18": "trench_covered", 6: "trench_covered", 18: "trench_stairs" }[e] ?? "trench", e, -51, 0, 0, { with: "run" });
t.add("trench_end", -60.4, -51, 180, 0, { with: "run" });
t.add("trench_bridge", -34, -51, 0, 0, { with: "run" });
t.add("weatherlab", -55, 27, 180, 0);
t.add("stormshelter", 4, 24, 0, 0);
t.add("batteries", -21, -24, 0, 0);
t.add("garage", 97, 31, 180, 0);
t.add("tank", -108, 30, 0, 0);
t.add("pad", 104, -36, 0, 0);
t.add("dewars", -108, 10, 0, 0);
t.add("wellhouse", -116, -28, 90, 0);
for (let i = 0; i < 6; i++) {
  t.add([1, 4].includes(i) ? "slatehouse_shut" : "slatehouse", -26 + 14 * i, 68 + 0.6 * (i % 2), 180, V1);
  if (i < 6) t.add([0, 3, 5].includes(i) ? "slatehouse_shut" : "slatehouse", -26 + 14 * i, 90 + (i % 2 ? 0 : 0.7), 180, V2);
}
for (let e = -31; e <= 50; e += 6) { t.add([-19, 23].includes(e) ? "drywall_steps" : "drywall", e, 58.4, 180, 0, { with: "wall" }); t.add([-19, 23].includes(e) ? "drywall_steps" : "drywall", e, 80.6, 180, V1, { with: "wall" }); }
t.add("slatehouse", 84, 63.6, 200, 0.5);
t.add("slatehouse_shut", 98, 76, 170, 1.1);
t.add("slatehouse", -62, 74, 160, 0.2);
t.keepDoors();

// ---- gear, stores, people's things ----------------------------------------------------------------------------------
for (const [id, e, n, y] of [
  ["creels", -30, -58.6, 0], ["creels_low", -12, -59, 0], ["creels", 14, -58.6, 10], ["creels", 29, -37, 90], ["creels_low", 34, -42, 90], ["creels", 86, -56, 60], ["creels_low", -76, -58, 20],
  ["gearrack", 32, -16, 90], ["gearrack", 84, -30, 90], ["gearrack", 10, -44, 180], ["boatcradle", 78, -14, 90], ["boatcradle", 118, 24, 90], ["lifeboat", 32, 24, 90],
  ["truck", 38, 13, 90], ["truck", 74, -8, 270], ["truck", -36, -5, 90], ["truck", 80, 22, 0], ["forklift", 66, -16, 180], ["forklift_empty", 36, -8, 40],
  ["container", 30, 8, 0], ["container_pale", 30, 11.4, 0], ["container", 80, 38, 0], ["container", -8, -40, 0], ["container_pale", 78, 6, 90],
  ["supplies", -44, -10, 0], ["supplies", 28, 40, 0], ["supplies", 42, -9, 0], ["supplies", -80, 14, 0], ["supplies", -40, -40, 0], ["supplies", 112, 8, 0], ["supplies", -24, 44, 0], ["medcases", 38, -20.4, 0], ["medcase", 48, -20, 10],
  ["cable", -48, -44, 0], ["cable", -26, -57, 0], ["cable", 22, -44.6, 0], ["cable", -40, -26, 0], ["cable", -76, -44, 30], ["cart", -30, 12, 30], ["cart", 24, 58, 80], ["cart", 28, -56.4, 60],
  ["lowwall", -66, -9, 0], ["lowwall", -50, 9, 0], ["lowwall", -32, -9, 0], ["lowwall", -4, -9, 0], ["lowwall", 14, -9, 90], ["lowwall", -44, -36, 90], ["lowwall", -66, -46, 0], ["lowwall", 28, -30, 90], ["lowwall", 6, -56.8, 0], ["lowwall", -44, -57, 0], ["lowwall", 40, 9, 0], ["lowwall", -78, 30, 90], ["lowwall", 66, 20, 90], ["lowwall", 88, -42, 90], ["lowwall", 110, 4, 0],
  ["planter_tree", -12, 43, 0], ["planter_tree", 20, 43, 0], ["planter", -36, 9, 0], ["planter", 8, 9.6, 0], ["planter", -8, 9.6, 0], ["planter_tree", 30, 30, 0], ["planter_tree", -34, 42, 0], ["stop", -20, 9, 0], ["bollards", 44, -5, 0], ["windsock", 90, -46, 0], ["stall", -34, 18, 90], ["stall", -34, 26, 90], ["sail", -27, 24, 0], ["glasshouses", -70, 58, 0],
  ["flagpole", -46, -9, 0], ["flagpole", -80, -8, 0], ["flagpole", -96, 10, 0], ["flagpole", 40, -5, 0], ["flagpole", 60, 9, 0], ["flagpole", 112, -6, 0], ["flagpole", 46, 58, 0], ["flagpole", 72, 54, 0], ["flagpole", -80, 56, 0], ["flagpole", -98, 60, 0], ["flagpole", -16, 9, 0], ["flagpole", 24, 9, 0], ["flag_great", 32, -22, 200], ["flag_great", -40, 58, 180],
  ["sign_bell", 41, 8, 0], ["sign_bell", -80, 7, 0], ["sign_bell", 106, 2, 0], ["sign_bell", -80, 44, 90],
]) t.set(id, e, n, y);
for (const [e, n, y] of [[-40, -14, 0], [-4, -36, 0], [34, -27, 90], [84, -20, 90], [-86, -20, 90], [-90, 40, 90], [72, 16, 90], [-30, 54, 0], [90, 50, 0], [118, -30, 90]]) t.set("floodlight", e, n, y);
for (const l of t.lines) if (l.width > 5.5) for (const [i, [e, n, h, yaw]] of along(l.points, 23).entries()) if (Math.hypot(e, n) < 128) { const s = i % 2 ? 1 : -1, [x, z] = turn(yaw, s * (l.width / 2 + 1), 0); t.set("lamp", e + x, n + z, yaw - s * 90, { road: 0.3, must: false }); }
for (const e of [-20, 8, 36]) for (const n of [78.4, 100]) t.set("lantern", e, n, 180, { must: false });
for (let e = -48; e < 34; e += 16) t.set("lantern", e, -44.4, 0, { must: false });

// ---- the shore: cliffs, surf, what breaks the sea; the hill -----------------------------------------------------------
for (const [e, n, y] of [[34, -92, 20], [24, -84, 70], [84, -88, 10], [96, -92, 120], [88, -100, 60], [38, -100, 140]]) t.tryAdd("tetrapods", e, n, y, W - 1.6, -2, 0);
const laid = [], rock = (e, n, yaw, h, gap, road) => { if (laid.every(([a, b]) => Math.hypot(a - e, b - n) > 8.4) && t.tryAdd("rocks", e, n, yaw, h, gap, road)) laid.push([e, n]); };
for (const line of [west, east]) for (const [e, n, , yaw] of along(line, 8.5)) { rock(e, n + 1.5 * (t.rnd() - 0.6), Math.floor(yaw + 90 * t.rnd()), -3.4 - 1.6 * t.rnd(), -0.6, 1); if (t.rnd() < 0.55) rock(e + 3 * t.rnd(), n - 6, Math.floor(360 * t.rnd()), W - 1.4 * t.rnd() - 0.6, -1, 0); if (t.rnd() < 0.45) t.tryAdd("surf", e, n - 7, Math.floor(yaw + 90), W, -9, 0); }
t.tryAdd("buoy", 60, -118, 0, W); t.tryAdd("buoy", 20, -130, 0, W); t.tryAdd("lifeboat", 74, -112, 140, W - 0.5);
const land = (e, n) => t.ground(e, n) > -0.5 && n > -64;
t.green([[["rocks"], 6.5, 24], [["grove", "grove_low", "grove_low"], 5.4, 30]], { reach: 165, edge: 0.4, where: land });
t.green([[["shrubs", "grove_low", "shrubs"], 3.4, 70], [["heath", "sapling", "heath"], 2, 90]], { reach: 150, where: land });

// ---- people ---------------------------------------------------------------------------------------------------------
const H = "npc.haven.";
t.map(t.ground);
t.staff({ boathouse: ["bosun", "fitter", "tech", "rigger"], siren: ["controller", "tech"], weatherlab: ["surveyor", "planner", "controller"], stormshelter: ["steward"], batteries: ["tech", "millwright"], garage: ["fitter", "millwright"], wellhouse: ["custodian"], slatehouse: ["steward", "custodian", "botanist"] }, H, 22);
for (const p of t.put.filter((p) => /[.]stall$/.test(p.id)).slice(0, 2)) { const [x, z] = turn(p.yaw, 0.3, -1.1); if (t.clear([p.east + x, p.north + z], [p.east + x, p.north + z])) t.person(H + "trader", [[p.east + x, p.north + z, p.height + 0.08]], null, p.yaw); }
t.walks([
  ["porter", [[44, -17], [58, -17]]], ["stevedore", [[50, -14], [40, -14]]], ["bosun", [[-50, -46.6], [-14, -46.6], [26, -46.6]]], ["runner", [[-88, -8], [-88, -36]]], ["courier", [[-30, 7.6], [-12, 7.6]]], ["medic", [[-20, 14], [-18, 34]]],
  ["custodian", [[-26, 76], [20, 76], [44, 76]]], ["botanist", [[-20, 97.6], [40, 97.6]]], ["fitter", [[84, 12], [84, 4]]], ["surveyor", [[-68, 12], [-44, 12]]], ["loader", [[70, 10], [74, 26]]], ["steward", [[-6, 9], [14, 14]]],
], H);
t.garrison([
  ["guard", 44, 9, 20], ["guard", -80, -10, 230], ["guard", 108, 5, 100], ["gunner", -67, -26.2, 200, 8], ["guard", -78, 52, 330], ["gunner", 76, -37, 0, 5.4], ["guard", 42, -51, 270, RUN],
  ["gunner", 4, 25, 180, 4.5], ["guard", 53, -60, 180, 0.08], ["guard", 66, 56, 30],
]);
t.mark("capture", t.the("boathouse", "capture"));
t.mark("counter", t.the("boathouse", "work.1"));
for (const [def, e, n] of [["ore.copper", -128, 70], ["silica", -132, -50], ["ore.iron", 120, 66], ["crystal", -60, 104], ["ice", 74, 104], ["silica", 122, -52]]) t.nodes.push({ def: `node.${def}`, east: e, north: n, grade: 3 });

edges(t, { most: 900, rounded: true });
process.exit(t.finish("art/tools/sites/C4.mjs", [0, -8], arg("force")));
