/**
 * Rime Bay, the Compact's cold-store town under the high pass (docs/visual/frontier/towns, layouts.json "C1"): a
 * vaulted cold hall with three loading doors, the ice stair behind it up to the ice vault, a town under snow.
 *
 * node art/tools/sites/C1.mjs [--ground=<file of heights>] [--force]
 */
import { Town, along, turn } from "./town.mjs";
import { edges } from "./edges.mjs";

const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}`))?.split("=")[1] ?? (process.argv.includes(`--${k}`) ? "yes" : null);
const t = new Town("C1", "compact", { r: 200, floor: ["yard", "paving", "paving_small", "pad"], seed: 11 });
const V = 5.6;                                            // the bank with the ice vault
t.pad(-140, -64, 24, 58, 0);
t.pad(24, -58, 108, 67.4, 0);
t.pad(-86, 71.2, -26, 101, V);
t.pad(32, 67.6, 108, 92, 1.7);
t.network();
t.frost = 230;                                          // metres of snow round it, for the ground's generator
t.join.push(["coldhall", "condenser"], ["seracs", "rocks"]);
t.read(arg("ground"));
const ragged = (pts, k = 7, open = false) => pts.flatMap((a, i) => { if (open && i === pts.length - 1) return [a]; const b = pts[(i + 1) % pts.length], n = Math.max(1, Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) / 13)); return Array.from({ length: n }, (_, j) => [0, 1].map((q) => Math.round((a[q] + (b[q] - a[q]) * j / n + (j ? k * (t.rnd() - 0.5) : 0)) * 10) / 10)); });
const bay = ragged([[92, -74], [116, -68], [146, -62], [186, -70], [192, -120], [160, -164], [112, -160], [88, -126], [82, -96]]);
t.cut.push({ polygon: bay, depth: -7, water: -2.6 });

// ---- roads ----------------------------------------------------------------------------------------------------------
t.road(7, [[0, 0, 0], [0, 56, 0], [6, 70, 0.6], [18, 86, 1.7], [30, 96, 1.7]], 1);
t.road(7, [[-87, -60, 0], [12, -60, 0]], 1);
t.road(6, [[4, 64, 0.2], [-4, 73, 1.8], [-12, 75, 4], [-18, 73.6, 5.4], [-23, 73.6, V]], 1);
t.road(6, [[14, 77, 1.2], [30, 76.4, 1.7], [104, 76.4, 1.7]], 0);
t.road(6, [[4, 47, 0], [30, 45.8, 0], [106, 45.8, 0], [110, 30, 0], [106, 10, 0]], 1);
t.road(2.5, [[-86, 0, 0], [-86, 54, 0], [-80, 59.4, 0], [-64, 59.4, 0]], 1);
t.road(2.5, [[-38, 59.4, 0], [-4, 59.4, 0]], 1);
t.road(6, [[86, -22, 0], [86, -58, 0], [96, -65, 0], [104, -66.6, 0]], 1);
t.road(5, [[-87, -34, 0], [-108, -36, 0]], 0);

// ---- floors ---------------------------------------------------------------------------------------------------------
t.tiles("yard", 16, -82, 4, -18, 20);
t.tiles("yard", 16, -76, -20, -12, -4);
t.tiles("yard", 16, 38, -24, 86, -8);
t.tiles("paving", 16, 14, 5, 62, 21);
t.tiles("paving_small", 8, 62, 13, 102, 42);
t.tiles("paving_small", 8, -84, 72, -28, 80);

// ---- what it is there for -------------------------------------------------------------------------------------------
t.add("coldhall", -51, 32, 180, 0, { with: "cold" });
t.add("condenser", -102, 35, 180, 0, { with: "cold" });
t.add("icestair", -51, 59.4, 0, 0, { with: "cold" });
t.add("icevault", -54, 88, 180, V);
t.add("rimehall", 33, 31, 180, 0);
t.add("garage", -49, -33, 0, 0);
t.add("truckshed", 62, -38, 0, 0);
t.add("tank", 106, -38, 0, 0);
t.add("pad", -122, -36, 0, 0);
t.add("glasshouses", 74, 22, 90, 0);
t.add("glasshouses", 90, 22, 90, 0);
t.add("jib", -52, -16, 0, 0);
for (let i = 0; i < 6; i++) t.add(i % 2 ? "rimehouse_shut" : "rimehouse", 38 + 12.4 * i, 58.4, 180, 0);
for (let i = 0; i < 6; i++) t.add(i % 2 ? "rimehouse" : "rimehouse_shut", 38 + 12.4 * i, 88.4, 180, 1.7);
for (let e = 35; e <= 104; e += 6) t.add([47, 95].includes(e) ? "drywall_steps" : "drywall", e, 67.4, 180, 0, { with: "wall" });
t.add("jetty", 112, -66, 150, 0.1);
t.keepDoors();
for (const e of [-66, -51, -36]) t.keep.push({ e, n: 8, r: 5 });

// ---- ice, stores, people's things -----------------------------------------------------------------------------------
for (const [id, e, n, y] of [
  ["iceblocks", -78, 9, 10], ["iceblocks", -76, 9, 4], ["iceblocks", -80, 14, 30], ["iceblocks", -58.6, 9.8, 0], ["iceblocks", -43.6, 9.6, 12], ["iceblocks", -26, 9, 0], ["iceblocks", -24, 9.2, 8], ["iceblocks", -84, 16, 0], ["iceblocks", -20, 80, 0], ["iceblocks", -20.4, 82, 9], ["iceblocks", -62, 74, 0], ["iceblocks", -64, 74.4, 14], ["iceblocks", -80, 77, 0], ["iceblocks", 58, -20, 20], ["iceblocks", 100, -58, 0],
  ["medcases", -59, 7, 0], ["medcases", -30, 5, 0], ["medcases", -70, -8, 0], ["medcase", -44, 6.8, 10], ["medcase", 20, 14.6, 0], ["medcase", 46, -11, 30],
  ["truck", -73, -13, 90], ["truck", 72, -13, 90], ["truck", 20, -12, 0], ["truck", -30, -13, 270], ["truck", 92, -30, 180], ["forklift", -70, 6.8, 120], ["forklift_empty", -32, 9.6, 200], ["forklift_empty", -46, 74, 90], ["forklift_empty", 38, -14, 0],
  ["container", -82, -14, 90], ["container_pale", -78, -18, 90], ["container", -14, -30, 90], ["container_pale", -14, -40, 90], ["container", 33, -30, 90], ["container_pale", 36.4, -30, 90], ["container", -110, 8, 0], ["container_pale", 88, -14, 20],
  ["supplies", -16, 24, 90], ["supplies", 8, 34, 90], ["supplies", -78, -34, 0], ["supplies", 42, -10, 0], ["supplies", -20, 56, 0], ["supplies", 66, 42, 0], ["supplies", 84, -52, 0], ["supplies", -118, 22, 90],
  ["cable", -80, -26, 0], ["cable", 92, -52, 0], ["cart", -14, 14, 30], ["cart", 58, 16, 80], ["cart", 98, 42, 0], ["cart", -20, 62.4, 80],
  ["lowwall", -14, 30, 90], ["lowwall", -14, 38, 90], ["lowwall", -9, -14, 90], ["lowwall", 12, 10, 90], ["lowwall", 56, 10, 90], ["lowwall", -6, 30, 90], ["lowwall", 6, 22, 90], ["lowwall", 28, -8, 0], ["lowwall", -80, -44, 0], ["lowwall", -60, -7, 0], ["lowwall", 10, -28, 80], ["lowwall", 24, -46, 0],
  ["stall", 66, 15, 180], ["stall", 72, 38, 0], ["stall", 78, 38, 0], ["stall", 97, 34, 270], ["gearrack", 105, -61, 60], ["gearrack", 30, -20, 90], ["gearrack", -15, -50, 90], ["boatcradle", 82, -66, 30],
  ["planter", 22, 8.6, 0], ["planter", 45, 8.6, 0], ["spruce", 28, 8.4, 0], ["spruce", 38, 8.4, 0], ["spruce", 60, 30, 0], ["spruce", 84, 42, 0], ["stop", 14, -8.4, 0], ["bollards", 33, 6.4, 0], ["windsock", -106, -22, 0], ["dewars", -122, 40, 90], ["dewars", -122, 26, 90],
  ["flagpole", -80, 6, 0], ["flagpole", -22, 6, 0], ["flagpole", -9, -8, 0], ["flagpole", 3, -56, 0], ["flagpole", 24, -70, 0], ["flagpole", -80, -52, 0], ["flagpole", -96, -56, 0], ["flagpole", 58, 7, 0], ["flagpole", 112, 4, 0], ["flagpole", -108, 6, 0], ["flagpole", -94, 8, 0], ["flagpole", 104, 16, 0], ["flag_great", 12, 16, 200], ["flag_great", -90, 76, 180],
  ["sign_rime", 11, -24, 90], ["sign_rime", -92, -7, 0], ["sign_rime", 8, 6, 0], ["sign_rime", 98, 0, 0],
]) t.set(id, e, n, y);
for (const [e, n, y] of [[-72, 10, 0], [-20, 13, 0], [-78, -7, 0], [-16, -20, 90], [36, -9, 0], [84, -7, 0], [-34, 73.4, 0], [-83, 90, 90], [-104, 12, 0], [80, -58, 0], [-104, -50, 0]]) t.set("floodlight", e, n, y);
for (const l of t.lines) if (l.width > 5.5) for (const [i, [e, n, h, yaw]] of along(l.points, 23).entries()) if (Math.hypot(e, n) < 128) { const s = i % 2 ? 1 : -1, [x, z] = turn(yaw, s * (l.width / 2 + 1), 0); t.set("lamp", e + x, n + z, yaw - s * 90, { road: 0.3, must: false }); }
for (const e of [44, 69, 94]) { t.set("lantern", e, 71, 180, { must: false }); }

// ---- the bay: floes, a boat, the glacier's foot; snow along the roads, rock on the bank -------------------------------
t.add("lifeboat", 122, -84, 200, -2.6);
for (const [e, n, y] of [[132, -80, 0], [146, -92, 70], [122, -106, 20], [140, -110, 130], [158, -84, 40], [112, -120, 90], [130, -130, 10], [156, -124, 60], [168, -100, 100]]) t.tryAdd("floe", e, n, y, -2.75, 0.4, 0);
for (const [e, n, y] of [[166, -72, 160], [150, -66, 200], [182, -88, 250]]) t.tryAdd("seracs", e, n, y, -2.4, -4, 0);
for (const [e, n, , yaw] of along([...bay, bay[0]], 12)) if (!(e > 98 && e < 118 && n > -80)) t.tryAdd("rocks", e, n, Math.floor(yaw + 90 * t.rnd()), Math.min(-0.3, t.ground(e, n)) - 0.8, 0.2, 1.4);
for (let e = -84; e < -26; e += 11) if (Math.abs(e + 51) > 17) t.tryAdd(t.rnd() < 0.62 ? "rocks" : "seracs", e, 67, Math.floor(360 * t.rnd()), 1.2 - t.rnd(), -1.5, 0.6);
for (const l of t.lines) if (l.width > 5.5) for (const [i, [e, n, h, yaw]] of along(l.points, 13.5).entries()) for (const s of [1, -1]) if (Math.hypot(e, n) < 170 && t.rnd() < 0.5) { const [x, z] = turn(yaw, s * (l.width / 2 + 2.2), 0); if (Math.abs(e + x + 14) > 14 || Math.abs(n + z + 6) > 4) /* a convoy turns there */ t.tryAdd("snowbank", e + x, n + z, yaw + 90, t.top(e + x, n + z) - 0.05, 0.3, 0.4); }
const dry = (e, n) => t.ground(e, n) > -0.6;
t.green([[["spruces"], 5.4, 46], [["rocks", "rocks", "seracs"], 6.5, 16]], { reach: 165, edge: 0.4, where: dry });
t.green([[["snowdrift"], 4.4, 34], [["spruce", "frostheath"], 2.2, 110]], { reach: 158, where: dry });

// ---- people ---------------------------------------------------------------------------------------------------------
const H = "npc.haven.";
t.map(t.ground);
t.staff({ coldhall: ["stevedore", "loader", "sorter", "sorter", "handler", "handler", "controller"], condenser: ["tech", "millwright"], icevault: ["yardmaster", "breaker"], rimehall: ["steward", "medic", "steward", "planner"], garage: ["fitter", "millwright", "tech"], truckshed: ["fitter", "rigger"], rimehouse: ["custodian"] }, H, 20);
for (const p of t.put.filter((p) => /[.]stall$/.test(p.id)).slice(0, 4)) { const [x, z] = turn(p.yaw, 0.3, -1.1); if (t.clear([p.east + x, p.north + z], [p.east + x, p.north + z])) t.person(H + "trader", [[p.east + x, p.north + z, p.height + 0.08]], null, p.yaw); }
t.walks([
  ["porter", [[-56, 5], [-66, 5]]], ["loader", [[-28, 14], [-22, 14], [-18, 18]]], ["breaker", [[-52, 73.6], [-44, 73.6]]], ["courier", [[-86, 8], [-86, 24], [-86, 46]]],
  ["runner", [[-34, 59.4], [-12, 59.4]]], ["steward", [[22, 11], [42, 11]]], ["trader", [[68, 34], [82, 34]]], ["botanist", [[82, 15], [82, 30]]], ["custodian", [[44, 71], [66, 71]]],
  ["bosun", [[100, -61], [94, -56]]], ["stevedore", [[52, -14], [62, -18]]], ["surveyor", [[-100, -8], [-100, -20]]], ["porter", [[-66, -8], [-50, -8]]], ["fitter", [[82, -20], [82, -12]]], ["medic", [[52, 14], [58, 24]]],
], H);
t.garrison([
  ["guard", 9.6, -50, 160], ["guard", -11.4, -7.4, 200], ["gunner", 21, 26, 180, 5.1], ["guard", -45, 24, 180, 0.08], ["gunner", -42, 44.8, 180, V],
  ["guard", -93, -8.4, 220], ["guard", -112, 3, 270], ["gunner", -60, 84, 180, V + 6.2], ["guard", 100, 13, 90], ["guard", -58, 48, 0, 0.08],
]);
t.mark("capture", t.the("coldhall", "capture"));
t.mark("counter", t.the("coldhall", "work.1"));
for (const [def, e, n] of [["ice", -132, 60], ["ice", 132, -48], ["ice", -10, 108], ["ore.iron", 128, 66], ["silica", -132, -72], ["crystal", 58, 112]]) t.nodes.push({ def: `node.${def}`, east: e, north: n, grade: 3 });

edges(t, { most: 900, rounded: true, on: "snow" });
process.exit(t.finish("art/tools/sites/C1.mjs", [0, -20], arg("force")));
