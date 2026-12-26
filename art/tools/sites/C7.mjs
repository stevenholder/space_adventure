/**
 * Kelp, the Compact's camp on the lake (docs/visual/frontier/posts, layouts.json "C7"): kelp from the lake dries on
 * three lines of poles, under a blue tarpaulin the outboards are mended, a stone deck on the rocks has the glass.
 *
 * node art/tools/sites/C7.mjs [--ground=<file of heights>] [--force]
 */
import { Town, along, turn } from "./town.mjs";

const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}`))?.split("=")[1] ?? (process.argv.includes(`--${k}`) ? "yes" : null);
const t = new Town("C7", "compact", { r: 110, floor: ["paving_small"], seed: 71 });
const W = -1.7, C = "struct.common.";
t.pad(-58, -18.4, 50, 40, 0);
t.join.push(["rocks", "rocks"], ["granite_low", "rocks"]);
t.network();
t.read(arg("ground"));
const ragged = (pts, k = 5) => pts.flatMap((a, i) => { if (i === pts.length - 1) return [a]; const b = pts[i + 1], n = Math.max(1, Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) / 10)); return Array.from({ length: n }, (_, j) => [0, 1].map((q) => Math.round((a[q] + (b[q] - a[q]) * j / n + (j ? k * (t.rnd() - 0.5) : 0)) * 10) / 10)); });
const west = ragged([[-128, -52], [-96, -34], [-66, -25], [-30, -22.6], [6, -22]]), east = ragged([[17, -22], [44, -23], [72, -30], [104, -46]]);
t.cut.push({ polygon: [...west, [7.9, -14.6], [14.1, -14.6], ...east, [118, -90], [60, -124], [-20, -132], [-100, -112], [-136, -80]], depth: -6, water: W });

// ---- roads ----------------------------------------------------------------------------------------------------------
t.road(2.5, [[-17, 23, 0], [-9, 29, 0], [22, 29, 0], [22, 23, 0]], 0);
t.road(2.5, [[0, 0, 0], [0, -17, 0], [5.4, -17, 0]], 1);
t.road(2.5, [[21, 0, 0], [21, -17, 0], [16.4, -17, 0]], 1);
t.road(2, [[22, 8, 0], [14.6, 9, 0]], 0);

// ---- the places -----------------------------------------------------------------------------------------------------
t.add("repairtent", -6, 12.6, 180, 0);
t.add("scoutmast", 14, 18.6, 0, 0);
t.add("kelpracks", -17, -10, 0, 0);
t.add("kelpshed", 11, -10.4, 0, 0);
t.add("camphut", -28, 13.4, 180, 0);
t.add("dometent", -1.6, 23.4, 180, 0);
t.add("dometent_blue", 4.8, 24.4, 200, 0);
t.keepDoors();
for (const [id, e, n, y, h, k] of [
  ["kelptable", -7, -9.6, 90], [C + "campfire", 2, 18.4, 0], [C + "mess", -8.6, 21.6, 180], [C + "maptable", 8, 11, 200], [C + "generator", -11, 18.6, 0],
  ["truck", -34, -4.6, 80], ["gearrack", 19, -8.6, 90], ["gearrack", -4, -15, 0], ["creels", 2.6, -20, 0], ["creels_low", -25, -17, 0], ["creels", 24.4, -17, 0], ["creels_low", -10.6, -15.4, 40],
  ["supplies", -22.6, 6.4, 0], ["supplies", 3.4, 8.8, 0], ["supplies", 26.4, -8, 0], ["cart", -9, -5.6, 90], ["cart", -13.4, 8.4, 0], [C + "drums", 4.6, -6.8, 0], [C + "crates", -34, 20, 0], [C + "crates", 27, 6, 0], ["medcase", 9.2, 22.6, 0],
  ["sign_kelp", -11, 4.8, 0], ["sign_kelp", 27, 4.4, 0], ["sign_kelp", -21.6, 21, 90], ["flagpole", -40, -1.4, 0], ["flagpole", -11, 5.6, 0], ["flagpole", 26, -5, 0], ["flagpole", 38, 6.6, 0], ["flagpole", -26, 26, 0], ["flagpole", -34, 28, 0], ["flagpole", 26, 20, 0], ["flagpole", 32, 25, 0], ["flagpole", 3.4, -4.8, 0], ["flag_great", 20.4, 12.6, 200],
  ["lowwall", 1.8, 5.4, 0], ["lowwall", -20.6, -4.8, 0], [C + "sandbags", 28.4, -4.6, 0], [C + "sandbags", 26, 16, 90], [C + "sandbags", -36, 7.6, 30], [C + "sandbags", -12, 25, 30], [C + "sandbags", -2, -8, 90], [C + "nest", 33, 7.6, 60], [C + "nest", -29, 24.6, 330],
  ["windsock", 24, -14, 0], ["container", 32, -8, 90], ["container_pale", -40, 12, 90],
]) t.set(id, e, n, y);
for (const [e, n, y] of [[-4, 6, 0], [-24, 5, 0], [17.6, -4.8, 180], [24.4, 22, 90], [-13.6, 27.4, 0], [-1.7, -13, 90], [-10, -4.8, 180], [9, 27.2, 0], [22.9, -10, 270]]) t.set("lantern", e, n, y, { must: false });

// ---- the shore and the slope ----------------------------------------------------------------------------------------
t.tryAdd("dinghy", 4, -27, 150, W, -2, 0); t.tryAdd("dinghy", 20.6, -30, 200, W, -2, 0); t.tryAdd("buoy", 34, -58, 0, W, -2, 0); t.tryAdd("buoy", -12, -66, 0, W, -2, 0);
const laid = [], rock = (id, e, n, yaw, h, gap, road) => { if (laid.every(([a, b]) => Math.hypot(a - e, b - n) > 6) && t.tryAdd(id, e, n, yaw, h, gap, road)) laid.push([e, n]); };
for (const line of [west, east]) for (const [e, n, , yaw] of along(line, 7)) { if (Math.abs(e - 11) < 9) continue; rock(t.rnd() < 0.35 ? "rocks" : "rocks", e, n + 1.5, Math.floor(yaw + 90 * t.rnd()), -1.9 - 0.8 * t.rnd(), 0.2, 1.4); if (t.rnd() < 0.5) rock("rocks", e + 3 * t.rnd(), n - 5, Math.floor(360 * t.rnd()), W - 1.6 - t.rnd(), 0, 0); if (t.rnd() < 0.4) t.tryAdd("surf", e, n - 5, Math.floor(yaw + 90), W, -9, 0); }
for (const [e, n, y] of [[-6, -32, 0], [-22, -35, 20], [-38, -34, 340], [-14, -44, 10], [-32, -47, 350], [28, -34, 0], [40, -40, 30], [30, -46, 10], [0, -46, 340], [-52, -42, 20], [54, -48, 0]]) t.tryAdd("kelpbed", e, n, y, W, -9, 0);
for (const [e, n] of [[18, 25], [8, 15], [21, 14], [-38, 24], [30, 14], [34, 32], [-20, 36], [-44, 4], [40, -8], [-50, 26], [6, 36]]) t.set("rocks", e, n, e * 7, { sink: 0.5, must: false });
const land = (e, n) => t.ground(e, n) > -0.5 && n > -19;
t.green([[["grove", "grove_low", "grove_low"], 5.2, 16], [["shrubs", "sapling", "shrubs"], 3, 24], [["heath", "heath", "shrubs"], 2, 46]], { reach: 92, where: land });

// ---- people ---------------------------------------------------------------------------------------------------------
const H = "npc.haven.";
t.map(t.ground);
t.staff({ repairtent: ["fitter", "millwright"], kelpshed: ["bosun"], camphut: ["steward"] }, H, 5);
t.person(H + "botanist", [[-5.6, -9.6, 0]], null, 270);
t.walks([
  ["porter", [[-14, -14.6], [-21, -14.6]]], ["loader", [[-14, -5.8], [-23, -5.8]]], ["courier", [[-17.6, 25], [-8, 29], [21, 29]]], ["stevedore", [[24, -4.8], [24, -12]]], ["steward", [[-3, 19.6], [-6.4, 20]]], ["surveyor", [[8, 9.4], [14, 9.4]]],
], H);
t.garrison([["gunner", 14.6, 18, 180, 3.1], ["guard", 34, 5.6, 80], ["guard", -38, 4, 260], ["guard", -24.6, 26.4, 330], ["guard", 24, 24.6, 30], ["gunner", -28, 13, 200, 3.5]]);
t.mark("capture", t.the("repairtent", "capture"));
t.mark("counter", t.the("camphut", "work.1"));
for (const [def, e, n] of [["silica", -48, -15], ["ore.copper", 42, 34], ["silica", 44, -14], ["ore.iron", -46, 36]]) t.nodes.push({ def: `node.${def}`, east: e, north: n, grade: 2 });

process.exit(t.finish("art/tools/sites/C7.mjs", [0, 0], arg("force")));
