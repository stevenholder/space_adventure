/**
 * Fir Saddle, Z0: the logging road between High Weir (A2) and Rime Bay (C1), after docs/visual/frontier/crossings. The
 * road goes over a saddle in the firs and dips to a creek, over a log bridge; the fire lookout on its knoll north of
 * the bend is the capture point: its log store at the ground, by two doors, or by the balcony and the hatch. The saw
 * house over the creek has the bay and the counter; log stacks hide the road from it.
 */
import { Crossing } from "./crossing.mjs";
import { along, turn } from "./town.mjs";

const t = new Crossing("Z0", { seed: 90 });
t.network();
const [west, east, trail] = t.arms();

// ---- ground: the creek from its spring down in three falls, the knoll, a floor for each house ----------------------------------
t.brook([[11, 97], [9, 80], [-1, 58], [-1, 45]], 4.2, 6.7, 7.3, 1.2);
t.brook([[-1, 45], [0, 20], [0, 0], [2, -20], [4, -44]], 4.6, 5.1, 5.8, 1.2);
t.brook([[4, -44], [6, -62], [12, -80], [15, -92]], 4.8, 3, 3.7, 1.1);
t.brook([[15, -92], [13, -112], [10, -136], [16, -150]], 5.4, 0.6, 1.4, 0.8);
t.pad(-54, 36, -32, 56, 14, 0.9); t.pad(-52, 29, -33, 37, 13.4); t.pad(49, -13, 73, 9.5, 13); t.pad(-93, -13, -63, 3, 13); t.pad(45, -44, 69, -27, 10);
t.pad(-51, -85, -25, -61, 6); t.pad(23, 58, 43, 75, 13); t.pad(54, 27, 72, 38, 14.4);
t.pad(-17, 42, -11, 48, 11.5); t.pad(11, 42, 17, 48, 11.5); t.pad(-8, -65, -4, -59, 7.6); t.pad(20, -67, 24, -61, 7.6);

// ---- ways: the high trail behind the lookout, the fern trail south of the road, the yard of the saw house -------------------------------
const high = t.road(2.5, [[-101, 3, 15], [-90, 32, 15], [-79, 56, 15], [-58, 66, 15], [-38, 64, 14], [-22, 50, 12], [-13, 45, 11.5]]);
const high2 = t.road(2.5, [[13, 45, 11.5], [28, 52, 12.4], [50, 63, 13.5], [68, 44, 14.6], [84, 26, 15.4], [93, 8, 16]]);
const fern = t.road(2.5, [[-23, -32, 9], [-19, -48, 8], [-6, -62, 7.6]]);
const fern2 = t.road(2.5, [[22, -64, 7.6], [40, -60, 8.4], [60, -54, 9.4], [79, -50, 11], [88, -22, 13.4], [93, 8, 16]]);
t.road(6.6, [[81, 12.6, 15.3], [75, 9, 14.5], [68, 7.6, 13.3], [63, 8.6, 13], [54, 11, 13], [47, 17, 13.4], [40, 18.4, 12.9]]);
t.lines.at(-1).main = true;
t.road(2.5, [[-54, 26, 13.4], [-56, 33, 13.8], [-56, 40, 14], [-56, 52, 14], [-50, 65, 14.4]]);

t.foot([[-48, 31, 13], [-45.6, 38.5, 14]]); t.foot([[-32, 15, 12], [-36.5, 27, 13], [-35, 36, 14], [-35.4, 43, 14]]); t.foot([[-56, 39.5, 14], [-50, 40.4, 14]]);

// ---- the bridge, the lookout, the saw house --------------------------------------------------------------------------------------------------
t.add("log_bridge", 0, 0, 90, 10);
for (const e of [-6, 6]) t.add("boardwalk_long", e, 45, 90, 11.5);
t.add("boardwalk_long", 1.8, -62.4, 98, 7.6); t.add("boardwalk_long", 13.7, -64, 98, 7.6);
const tower = t.add("log_lookout", -43, 45, 180, 14);
const saw = t.add("saw_house", 62, -5, 0, 13);
for (const p of t.put) p.with = p.id.includes("bridge") || p.id.includes("board") ? "way" : undefined;
t.keepDoors();
t.add("apron", 68.4, 10.2, 0, 13.02);

// ---- the guard of logs along the outer side of the road ----------------------------------------------------------------------------------------
for (const [line, side, from, to] of [[west, 1, -66, -30], [east, -1, 20, 40], [west, -1, -48, -12], [east, 1, 12, 34]]) {
  for (const [e, n, h, yaw] of along(line, 7.6)) if (e > from && e < to) { const [x, z] = turn(yaw, side * 4.6, 0); if (Math.min(...[-3.4, 0, 3.4].map((k) => { const [u, v] = turn(yaw, 0, k); return t.toRoad(e + x + u, n + z + v); })) > 0.55) t.add("log_crib", e + x, n + z, yaw + side * 90, h, { with: "way" }); }
}

// ---- log stacks: west yard, east bend, between ----------------------------------------------------------------------------------------------------------
for (const [id, e, n, y] of [["log_stack", -80, 0, 88], ["log_stack", -72, -6, 92], ["log_stack_low", -88, -8, 10], ["log_stack", -28, 30, 122], ["log_stack_low", -70, 33, 70], ["log_stack", 63, 33, 107], ["log_stack_low", 77, 27, 120], ["log_stack_low", 44, 4, 90], ["log_stack", 98, -22, 154], ["log_stack", -118, -58, 30], ["log_stack_low", -40, 9, 122]]) t.want(id, e, n, y);

// ---- the lookout's knoll ----------------------------------------------------------------------------------------------------------------------------------
for (const [id, e, n, y] of [["generator", -31, 42, 90], ["crates", -56, 47, 0], ["wild:outcrop_moss", -30, 57, 40], ["wild:outcrop_moss", -61, 45, 120], ["wild:stones_moss", -36, 32.6, 100], ["sandbags", -41.6, 36, 180], ["wild:woodpile", -63, 53, 90], ["lightmast", -57, 32.6, 180], ["drums", -33, 56, 30], ["wild:stones_moss", -48, 58, 0], ["mast", 33, 67, 0], ["generator", 40, 71, 90], ["tent_small", 27, 62, 200]]) t.want(...(id.startsWith("wild:") ? [id.replace("wild:", "struct.wild.")] : [id]), e, n, y);

// ---- the saw house's yard, fuel -----------------------------------------------------------------------------------------------------------------------------
for (const [id, e, n, y] of [["log_stack_low", 81, -9, 90], ["pallet", 58, 5.4, 10], ["crates", 48.4, -1, 80], ["drums", 50, 8, 0], ["generator", 47.4, -8, 90], ["lightmast", 79, 6, 230], ["barrier", 43, 24, 60], ["gabion", 76, 25, 110], ["towtruck", 38, 9, 60],
  ["fuelstand", 60, -34, 0], ["ball_tanks", 51, -38, 90], ["struct.wild.stores", 60, -41, 0], ["drums", 66, -32, 20], ["pallet", 48, -31, 90], ["sandbags", 44, -30, 240], ["gabion", 70, -44, 40]]) t.want(id, e, n, y);

// ---- the raiders' camp at the trail hut ------------------------------------------------------------------------------------------------------------------------
const nw = t.want("nest", -160, -65, 237), ne = t.want("nest", 159, -64, 123), nm = t.want("nest", 20, 24, 60), nh = t.want("nest", -30, -60, 20), nl = t.want("nest", -31, 51.6, 40);
const hut = t.want("shelter", -38, -80, 0);
for (const [id, e, n, y] of [["tent", -47, -72, 90], ["tent", -29, -70, 270], ["campfire", -38, -70, 0], ["mess", -31, -78, 0], ["maptable", -45, -80, 0], ["net", -38, -64, 0], ["crates", -48, -79, 20], ["sandbags", -47, -60, 340], ["generator", -26, -82, 90], ["drums", -50, -66, 0], ["struct.wild.woodpile", -34, -66, 40], ["gabion", -20, -60, 60]]) t.want(id, e, n, y);

// ---- the approaches -------------------------------------------------------------------------------------------------------------------------------------------------
t.add("gate", -152, -73.8, 57); t.add("gate", 150, -71, 303);
const bunker = t.want("bunker", -153, -50, 240); t.flat(bunker, -8.6, -12.4, 8.6, 9.6);
const post = t.want("watchtower", 148, -52, 125);
for (const [id, e, n, y] of [["nest", -152, -86, 237], ["barrier", -166, -74, 240], ["barrier", -168, -92, 230], ["gabion", -132, -50, 60], ["wire_coil", -172, -78, 237], ["wire_coil", -174, -98, 237], ["wreck_truck", -180, -84, 40], ["board_z0", -176, -100, 237], ["sign_bend", -144, -74, 237], ["trench", -160, -56, 240], ["trench", -162, -44, 240],
  ["nest", 150, -84, 123], ["barrier", 164, -72, 120], ["barrier", 168, -90, 130], ["gabion", 142, -56, 300], ["wire_coil", 172, -78, 123], ["wire_coil", 172, -98, 123], ["wreck_cab", 178, -80, 200], ["board_z0", 176, -100, 123], ["sign_bend", 144, -76, 123], ["trench", 160, -56, 120], ["trench", 157, -52, 120],
  ["barrier", -112, -14, 200], ["gabion", -104, -20, 110], ["sandbags", -90, 4, 200], ["barrier", 104, -4, 160], ["gabion", 112, -36, 60], ["sandbags", 86, 19, 100], ["gabion", -13, 14, 100], ["barrier", 15, -6, 90], ["wreck_side", -60, -10, 70]]) t.want(id, e, n, y);

// ---- the creek: boulders where it falls --------------------------------------------------------------------------------------------------------------------------------------
for (const [id, e, n, y, dh] of [["outcrop_moss", 13, 101, 20, 0], ["outcrop_moss", 4, 97, 80, -0.4], ["stones_moss", -5, 47, 0, 0], ["outcrop_moss", 5, 38, 120, -0.6], ["stones_moss", -4, 30, 60, 0], ["stones_moss", 4, 17, 90, 0], ["stones_moss", -4, -14, 30, 0], ["outcrop_moss", 9, -28, 60, -0.8], ["stones_moss", 1, -44, 80, 0], ["outcrop_moss", 10, -46, 0, -0.6], ["stones_moss", 9, -74, 10, 0], ["outcrop_moss", 20, -91, 40, -0.6], ["stones_moss", 12, -92, 90, 0], ["stones_moss", 14, -120, 40, 0]]) t.add("struct.wild." + id, e, n, y, Math.min(...[0, 60, 120, 180, 240, 300].map((a) => { const [x, z] = turn(a, 0, 3); return t.height(e + x, n + z); })) - 0.1 + dh * 0.5, { with: "way" });
t.add("struct.wild.log_hollow", -17, -26, 40, t.height(-17, -26)); t.want("struct.wild.log_hollow", -64, 78, 70); t.want("struct.wild.log_hollow", 74, -62, 10);

// ---- whose it is --------------------------------------------------------------------------------------------------------------------------------------------------------------------------
for (const [e, n, y] of [[-36, 33, 0], [-14, 9, 0], [14, 9, 0], [47, 12, 0], [82, 14, 0], [-92, 13, 0], [-140, -52, 0], [140, -50, 0]]) t.want("flag", e, n, y);
for (const [e, n] of [[-18, -58], [-24, 56], [26, -58], [-60, 62], [30, 56]]) t.want("flag_pennant", e, n, 0);

// ---- the wood -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
const A = "struct.assembly.";
const dry = (e, n) => along([[11, 100], [9, 80], [-1, 58], [-1, 45], [0, 0], [4, -44], [6, -62], [12, -80], [15, -92], [13, -112], [10, -136], [16, -150]], 3).every((q) => Math.hypot(q[0] - e, q[1] - n) > 8);
const firs = [A + "fir_a", A + "fir_b", A + "fir_a", A + "fir_c"];
t.scatter(firs, 95, { room: 6.5, reach: 125, road: 1.6, where: (e, n) => { const d = Math.min(...[west, east].flat().map((q) => Math.hypot(q[0] - e, q[1] - n))); return Math.hypot(e, n) > 20 && d < 34 && dry(e, n); } });
t.scatter(firs, 105, { room: 8, reach: 185, road: 1.6, where: (e, n) => Math.hypot(e, n) > 18 && dry(e, n) });
t.scatter(["struct.wild.outcrop_moss", "struct.wild.stones_moss"], 20, { room: 9, reach: 170, road: 2, where: (e, n) => dry(e, n) });
t.scatter([A + "fern", A + "fern", A + "shrub"], 46, { room: 4, reach: 110, road: 0.5, where: (e, n) => dry(e, n) });

// ---- people ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
const c = t.points(tower, "capture")[0], w = t.points(saw, "work").find((q) => q.name === "work.1");
t.mark("capture", c.east, c.north, c.height); t.mark("counter", w.east, w.north, w.height); t.mark("spawn", 52, -30);
t.garrison([[nw.east, nw.north, nw.yaw], t.spot(bunker, "roof", 237, true), [ne.east, ne.north, ne.yaw], t.spot(post, "post.1", 123, true), t.spot(tower, "post.1", undefined, true), t.spot(tower, "roof", 20, true),
  [c.east + 1.6, c.north + 0.4, 180, c.height], [nl.east, nl.north, nl.yaw], [nm.east, nm.north, nm.yaw], [nh.east, nh.north, nh.yaw], [71, 6, 0], [-41, -72, 60]]);
t.worker("rigger", [[t.points(saw, "work")[1].east, t.points(saw, "work")[1].north, 13.08]], { 0: ["operate", [65.4, -8.4, 14]] });
t.worker("stevedore", [[w.east, w.north, w.height]], { 0: ["service", [w.east, w.north + 1, 14]] });
t.worker("loader", [[66, 4, 13.1], [72, 8, 13.1]], { 0: ["load", [64, 0, 14]], 1: ["deliver", [80, -2, 14]] });
t.worker("tech", [t.spot(tower, "work.1").filter((_, i) => i < 2).concat(18.2)], { 0: ["operate", [-43.2, 43.7, 19]] });
t.worker("fitter", [[61.4, -31.4]], { 0: ["repair", [60, -34, 11]] });
t.worker("ranger", [[-20, 46], [-22, 40]], { 0: ["watch", [0, 45, 12]], 1: ["watch", [0, 20, 6]] });
for (const [def, e, n, grade] of [["node.resin", -72, 84, 4], ["node.resin", 104, -62, 4], ["node.carbon", 44, 92, 3]]) t.nodes.push({ def, east: e, north: n, grade });

t.finish([-26, 11]);
