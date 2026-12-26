/**
 * Low Wharf, the Compact's barge town on the south shore (docs/visual/frontier/towns, layouts.json "C3"): a street
 * above, a quay four metres below it, and the freight ramp that runs out over the heads of the people down there.
 *
 * node art/tools/sites/C3.mjs [--ground=<file of heights>] [--force]
 */
import { Town, along, turn } from "./town.mjs";
import { edges } from "./edges.mjs";

const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}`))?.split("=")[1] ?? (process.argv.includes(`--${k}`) ? "yes" : null);
const t = new Town("C3", "compact", { r: 200, floor: ["yard", "paving", "paving_small", "pad", "wharf"], seed: 31 });
const L = -4, W = -5.6, WALL = -46, EDGE = -66;            // the lower quay, the water, the quay wall, the edge
t.pad(-140, -24.6, 130, 54.6, 0);
t.pad(-140, -41.4, -68.6, -24.6, 0);
t.pad(-27, -41.4, 130, -24.6, 0);
t.pad(-146, EDGE + 1, 130, -44.6, L);
t.pad(-67, -46.4, -29.4, -27.2, L);
t.pad(54, 55, 140, 96, 1.6);
t.join.push(...["creels", "creels_low", "ropeposts", "gangway", "flagpole", "lantern", "sail", "supplies", "lowwall", "cranecab", "freightramp", "medcases", "stall", "gearrack"].map((k) => [k, "wharf"].sort()), ["bargeshed", "quaywall_6"], ["bargeshed", "quaywall_steps"], ["barge", "gangway"], ["barge_flat", "gangway"]);
t.network();
t.read(arg("ground"));
const ragged = (pts, k = 7) => pts.flatMap((a, i) => { if (i === pts.length - 1) return [a]; const b = pts[i + 1], n = Math.max(1, Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) / 13)); return Array.from({ length: n }, (_, j) => [0, 1].map((q) => Math.round((a[q] + (b[q] - a[q]) * j / n + (j ? k * (t.rnd() - 0.5) : 0)) * 10) / 10)); });
const shore = ragged([[122, EDGE], [140, -62], [168, -70], [196, -96], [204, -140], [150, -190], [30, -206], [-90, -200], [-176, -170], [-200, -120], [-178, -84], [-150, -66], [-134, EDGE]]);
t.cut.push({ polygon: [...shore, [-134, EDGE]].filter((p, i, a) => !i || Math.hypot(p[0] - a[i - 1][0], p[1] - a[i - 1][1]) > 0.5), depth: -13, water: W });

// ---- roads ----------------------------------------------------------------------------------------------------------
t.road(7, [[19, 0, 0], [38, -22, 0], [52, -38, 0], [52, -47, 0]], 1);
t.road(7, [[19, 44, 0], [80, 44, 0], [118, 44, 0], [124, 30, 0], [124, 0, 0]], 1);
t.road(6, [[-54, 0, 0], [-54, -13, 0]], 0);
t.road(6, [[-66, 4, 0], [-66, 50, 0], [-40, 52, 0]], 1);
t.road(5, [[126, -4, 0], [129.5, -22, -0.4], [129.5, -42, -2.8], [124, -55, L], [116, -57, L]], 1);
t.road(4, [[-122, -6, 0], [-138, -20, -0.4], [-141, -40, -2.4], [-138, -52, L], [-128, -57, L]], 1);
t.road(2.5, [[-100, 6, 0], [-114, 30, 0], [-116, 52, 0]], 1);
t.road(6, [[62, 76.4, 1.6], [133, 76.4, 1.6]], 0);
t.road(6, [[118, 44, 0], [130, 50, 0.4], [134, 60, 1.6], [133, 77, 1.6]], 1);

// ---- floors ---------------------------------------------------------------------------------------------------------
t.tiles("yard", 16, -138, 10, -72, 50);
t.tiles("yard", 16, -28, -37.8, 20, -6);
t.tiles("yard", 16, 82, -8, 116, -4);
t.tiles("paving", 16, -112, -42, -80, -10);
t.tiles("paving_small", 8, -26, 8, 10, 28);
for (const [a, b] of [[-141, -78], [-29, 48], [56, 126]]) t.tiles("paving_small", 8, a, -45.8, b, -37.8);   // behind the wall
t.tiles("yard", 16, -132, -62, -84, -46, L);                                                                 // and below it
t.tiles("yard", 16, -28, -62, 124, -46, L);
t.tiles("paving", 16, -84, -62, -36, -46, L);
t.tiles("paving_small", 8, -36, -62, -28, -46, L);

// ---- the wall, the quay, the ramp -----------------------------------------------------------------------------------
const steps = [-120, -84, -18, 30, 98];
for (const e of [-120, -108, -96, -84, -18, -6, 6, 18, 30, 42, 62, 74, 86, 98, 110]) t.add(steps.includes(e) ? "quaywall_steps" : "quaywall", e, WALL, 180, 0, { with: "wall" });
for (const e of [-129, -27, 119]) t.add("quaywall_6", e, WALL, 180, 0, { with: "wall" });
t.add("bargeshed", -54, -30, 0, 0, { with: "wall" });
t.add("freightramp", 52, -46, 0, 0, { with: "wall" });
for (let e = -128; e < 120; e += 12) if (Math.abs(e - 52) > 4) t.add("wharf", e, EDGE, 180, L, { with: "quay" });
t.add("cranecab", 84, -56, 180, L);

// ---- the town -------------------------------------------------------------------------------------------------------
t.add("fishmarket", -97, -29, 0, 0);
t.add("lodging", -9, 43, 180, 0);
t.add("dispatch", 47, 23, 180, 0);
t.add("garage", 98, 23, 180, 0);
t.add("freightyard", -96, 32, 90, 0);
t.add("pad", -118, 72, 0, 0);
t.add("store", 6, -26, 0, 0);
t.add("tank", 100, -28, 0, 0);
t.add("powerblock", 74, -20, 0, 0);
t.add("wellhouse", -70, 74, 90, 0);
for (const e of [69, 92, 115]) t.add("row", e, 64, 180, 1.6);
for (const e of [80, 104]) t.add("row", e, 88.4, 180, 1.6);
for (const [e, n, y, h] of [[-10, 82, 180, 0], [14, 86, 180, 0.1], [-88, 74, 160, 0.3], [-86, 98, 170, 0.75], [40, 60, 180, 0.1]]) t.add("cottage", e, n, y, h);
t.add("villa", -24, 104, 180, null);
t.keepDoors();
t.keep.push({ e: -54, n: -52, r: 8 }, { e: 52, n: -56, r: 6 });

// ---- on the water ---------------------------------------------------------------------------------------------------
t.add("barge", -96, EDGE - 5.2, 90, W + 1, { with: "barge" });
t.add("barge_flat", -20, EDGE - 5.2, 270, W + 1, { with: "barge2" });
t.add("barge", 35, -86, 0, W + 1);
t.add("lifeboat", 76, EDGE - 5, 100, W - 0.4);
t.add("gangway", -104, EDGE - 0.3, 180, L, { with: "barge" });
t.add("gangway", -26, EDGE - 0.3, 180, L, { with: "barge2" });
for (const [e, n] of [[-140, -96], [-60, -112], [10, -116], [70, -118], [130, -104]]) t.add("buoy", e, n, Math.floor(e + 200), W, { must: false });

// ---- goods, nets, people's things -----------------------------------------------------------------------------------
for (const [id, e, n, y, h] of [
  // below
  ["creels", -120, -62.6, 0, L], ["creels", -112, -50, 180, L], ["creels_low", -84, -61, 10, L], ["creels", -70, -62, 0, L], ["creels_low", -36, -62.4, 0, L], ["creels", 12, -61, 90, L], ["creels_low", 66, -51, 0, L], ["creels", 98, -61, 30, L],
  ["ropeposts", -112, -65, 0, L], ["ropeposts", -84, -65, 0, L], ["ropeposts", -64, -65, 0, L], ["ropeposts", -40, -65, 0, L], ["ropeposts", 6, -65, 0, L], ["ropeposts", 24, -65, 0, L], ["ropeposts", 70, -65, 0, L], ["ropeposts", 100, -65, 0, L],
  ["supplies", -100, -52, 20, L], ["supplies", -22, -61, 0, L], ["supplies", 40, -52, 90, L], ["supplies", 66, -61, 70, L], ["medcases", 22, -52, 0, L], ["cable", 0, -52, 0, L], ["cable", 92, -50.4, 0, L],
  ["lowwall", -76, -54, 90, L], ["lowwall", -30, -54, 90, L], ["lowwall", 14, -54.6, 90, L], ["lowwall", 42, -61.6, 0, L], ["lowwall", 64, -56, 90, L], ["lowwall", 108, -56, 90, L],
  ["sail_coral", -14, -56.6, 0, L], ["sail", 24, -58.6, 0, L], ["stall", -17, -56, 180, L], ["stall", 20, -51, 0, L], ["stall", 32, -51, 0, L], ["cart", -46, -58, 60, L], ["cart", 34, -61, 110, L], ["gearrack", 0, -61, 0, L], ["gearrack", -94, -50, 180, L], ["boatcradle", 110, -52, 90, L],
  ["lantern", -106, -49, 0, L], ["lantern", -80, -49, 0, L], ["lantern", -26, -49, 0, L], ["lantern", 8, -49, 0, L], ["lantern", 44, -63, 0, L], ["lantern", 60, -49, 0, L], ["lantern", 114, -62, 0, L], ["lantern", -52, -63, 0, L],
  ["flagpole", -60, -63.4, 0, L], ["flagpole", 60, -63.6, 0, L], ["flagpole", -122, -51, 0, L],
  // above
  ["container", -128, 16, 90, 0], ["container_pale", -125, 16, 90, 0], ["container", -128, 28, 90, 0], ["container", -118, 16, 90, 0], ["container_pale", -118, 28, 90, 0], ["container", -76, 18, 0, 0], ["container_pale", -76, 21.4, 0, 0], ["container", -76, 44, 0, 0], ["container", -128, 44, 90, 0], ["container_pale", -118, 44, 90, 0], ["container", -26, -34, 0, 0],
  ["truck", -108, 14, 90, 0], ["truck", -86, 48, 270, 0], ["truck", -22, -15, 90, 0], ["truck", 22, -20, 0, 0], ["truck", 78, 12, 0, 0], ["truck", 34, 40, 90, 0], ["forklift", -110, 48, 200, 0], ["forklift_empty", -12, -14, 100, 0], ["forklift_empty", -70, -10, 40, 0],
  ["supplies", -44, -12, 0, 0], ["supplies", -82, -12, 0, 0], ["supplies", 24, -34, 0, 0], ["supplies", 70, 8, 0, 0], ["supplies", -112, -12, 90, 0], ["supplies", 88, 40, 0, 0], ["supplies", -50, 60, 0, 0], ["medcases", -18, -34, 90, 0],
  ["cable", -132, 36, 0, 0], ["cable", 62, -14, 0, 0], ["creels_low", -112, -20, 90, 0], ["creels", -82, -38, 0, 0],
  ["lowwall", -46, 9, 0, 0], ["lowwall", -24, 12, 90, 0], ["lowwall", 10, 9, 90, 0], ["lowwall", 28, 9, 90, 0], ["lowwall", 66, 9, 90, 0], ["lowwall", 32, -9, 0, 0], ["lowwall", 66, -9, 0, 0], ["lowwall", -26, -9, 0, 0], ["lowwall", -84, -9, 0, 0], ["lowwall", -92, 9, 0, 0], ["lowwall", 110, 9, 0, 0], ["lowwall", -28, 62, 90, 0],
  ["stall", -22, 20, 90, 0], ["stall", -22, 13, 90, 0], ["stall", 5, 20, 270, 0], ["stall", 5, 13, 270, 0], ["sail", -9, 16, 0, 0], ["sail_coral", -112, -32, 0, 0],
  ["planter_tree", -20, 26.4, 0, 0], ["planter_tree", 2, 26.4, 0, 0], ["planter", -16, 9, 0, 0], ["planter", -2, 9, 0, 0], ["planter_tree", 64, 34, 0, 0], ["planter", 47, 9, 0, 0], ["planter_tree", 60, 58, 0, 0], ["planter_tree", 80, 56, 0, 0], ["planter_tree", 104, 56, 0, 0], ["planter_tree", -82, 60, 0, 0], ["planter_tree", -30, 74, 0, 0],
  ["stop", -8, 7.6, 0, 0], ["bollards", 26, -30, 40, 0], ["bollards", -63, -10.6, 0, 0], ["windsock", -102, 72, 0, 0], ["dewars", 88, -10, 0, 0], ["cart", -12, 9.6, 30, 0], ["cart", -92, -14, 80, 0], ["cart", 70, 57, 0, 0],
  ["flagpole", -44, 9, 0, 0], ["flagpole", -23, 9, 0, 0], ["flagpole", 25, 6, 0, 0], ["flagpole", 46, -34, 0, 0], ["flagpole", 58, -34, 0, 0], ["flagpole", 14, 52, 0, 0], ["flagpole", 116, 6, 0, 0], ["flagpole", 118, -8, 0, 0], ["flagpole", -128, 4, 0, 0], ["flagpole", -114, -7, 0, 0], ["flagpole", -36, 84, 0, 0], ["flagpole", 28, 60, 0, 0], ["flag_great", 14, -12, 200, 0], ["flag_great", -66, 58, 180, 0],
  ["sign_wharf", -45, -8, 0, 0], ["sign_wharf", 9, 9, 0, 0], ["sign_wharf", 118, 4.6, 0, 0], ["sign_wharf", -112, 6, 0, 0],
]) t.set(id, e, n, y, h ? { h } : {});
for (const [e, n, y] of [[-72, 10, 0], [-110, 52, 0], [-134, 30, 90], [-26, -20, 90], [36, -36, 0], [70, -34, 0], [82, -10, 0], [80, 40, 0], [-80, -20, 90], [-104, 88, 0]]) t.set("floodlight", e, n, y);
for (const l of t.lines) if (l.width > 5.5) for (const [i, [e, n, h, yaw]] of along(l.points, 23).entries()) if (Math.hypot(e, n) < 132 && !(e > -46 && e < -27)) { const s = i % 2 ? 1 : -1, [x, z] = turn(yaw, s * (l.width / 2 + 1), 0); t.set("lamp", e + x, n + z, yaw - s * 90, { road: 0.3, must: false }); }

// ---- the shore and the hill -----------------------------------------------------------------------------------------
for (const [e, n, , yaw] of along(shore, 12)) if (e < -138 || e > 126) t.tryAdd("rocks", e, n, Math.floor(yaw + 90 * t.rnd()), Math.min(-0.3, t.ground(e, n)) - 0.8, 0.2, 1.4);
const land = (e, n) => t.ground(e, n) > -0.5 && n > -44;
t.green([[["grove", "grove", "grove_low", "tree"], 5.4, 46], [["rocks"], 6.5, 16]], { reach: 165, edge: 0.4, where: land });
t.green([[["shrubs", "grove_low", "shrubs"], 3.4, 70], [["heath", "sapling", "heath"], 2, 80]], { reach: 150, where: land });

// ---- people ---------------------------------------------------------------------------------------------------------
const H = "npc.haven.";
t.map(t.ground);
t.staff({ bargeshed: ["millwright", "fitter", "controller", "handler", "rigger"], fishmarket: ["trader", "trader", "sorter"], lodging: ["steward", "custodian"], dispatch: ["planner", "controller"], garage: ["fitter", "millwright"], freightyard: ["loader", "stevedore"], cranecab: ["rigger"], store: ["handler", "sorter"], powerblock: ["tech"], row: ["trader"] }, H, 24);
for (const p of t.put.filter((p) => /[.]stall$/.test(p.id)).slice(0, 5)) { const [x, z] = turn(p.yaw, 0.3, -1.1); if (t.clear([p.east + x, p.north + z], [p.east + x, p.north + z])) t.person(H + "trader", [[p.east + x, p.north + z, p.height + 0.08]], null, p.yaw); }
t.walks([
  ["porter", [[-62, -56], [-88, -56], [-104, -57]]], ["stevedore", [[-40, -56], [-18, -61.8]]], ["bosun", [[-6, -57.4], [6, -57.4]]], ["loader", [[70, -58], [74, -51]]], ["rigger", [[-60, -50], [-48, -50]]],
  ["courier", [[13, 32], [13, 46]]], ["steward", [[-14, 24], [-4, 24]]], ["runner", [[-44, -7.6], [-31, -7.6]]], ["medic", [[30, 12], [62, 12]]], ["custodian", [[66, 53], [104, 53]]], ["surveyor", [[-122, 60], [-110, 60]]], ["fitter", [[84, 8], [106, 8]]], ["porter", [[-112, 22], [-84, 14]]], ["botanist", [[-26, 68], [-26, 78]]],
], H);
t.garrison([
  ["guard", -46, 10, 0], ["guard", 26, 10, 20], ["gunner", 46, -42, 180], ["guard", 118, -6, 90], ["guard", -118, -6, 270], ["gunner", -72, -22, 0, 7.4], ["guard", -50, -60, 180, L],
  ["gunner", 52, -84, 180, 2.4], ["guard", -38, -34, 180, 0.08], ["guard", 110, -58, 90, L],
]);
t.mark("capture", t.the("bargeshed", "capture"));
t.mark("counter", t.the("bargeshed", "work.3"));
for (const [def, e, n] of [["silica", -132, 100], ["silica", 146, 40], ["ore.iron", 34, 118], ["ore.copper", -146, 20], ["crystal", -100, 120], ["ice", 140, 104]]) t.nodes.push({ def: `node.${def}`, east: e, north: n, grade: 3 });

edges(t, { most: 900, rounded: true });
process.exit(t.finish("art/tools/sites/C3.mjs", [0, -20], arg("force")));
