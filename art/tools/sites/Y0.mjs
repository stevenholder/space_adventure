/**
 * Chalk Pass, Y0: the quarry between Cinder Cut (L2) and Fern Step (A1), after docs/visual/frontier/crossings.
 * The road runs on the floor of a cut between two shelves of chalk 14 m over it; two galleries cross above it. The
 * scale cabin on the north shelf is the capture point: by the path at either end, by the covered stair below it. The
 * block lift in the foot of the south face has the bay and the stores, and a stair of its own to the south shelf.
 */
import { Crossing } from "./crossing.mjs";

const t = new Crossing("Y0", { seed: 34 }), H = 14;
t.network();
const [west, east] = t.lines.map((l) => l.points);

// ---- ground: two shelves, in strips behind the edge of the cut, a third lift above, notches for stair and lift --------
const steep = 4;
const north = [[-104, 4.6], [-56, 19.4], [-26.6, 14.4]], stair = [[-20.6, 13.2], [0, 9.6], [49, -2.2], [100, 4.4]];              // the feet of the faces
const south = [[-92, -14.6], [-55, -0.8], [0, -9.8], [58.8, -22.6]], lee = [[77, -18.6], [93, -16.6]];
const inward = ([e, n]) => (Math.abs(e) > 90 ? [e * 0.925, n] : [e, n]);                                                     // room for the faces round the corners
for (const [line, side] of [[north, 1], [stair, 1], [south, -1], [lee, -1]]) line.slice(1).forEach((b, i) => t.shelf(inward(line[i]), inward(b), H, side));
t.pad(-34, 24, -5, 52, H, steep); t.pad(-92, 36, 89, 69.6, H, 0.6); t.pad(-82, -84, 84, -44, H, 0.6);
t.pad(-72, 71.4, 22, 88, 28, steep); t.pad(-66, 88, 16, 108, 28, 0.6);
t.pad(58.4, -66, 77.8, -38.6, H + 1, steep); t.pad(59.6, -36, 76.4, -16, 2.6, steep);
t.pad(-26.2, 12, -21, 24.6, 0.6, steep);
for (const [e0, n0, e1, n1, depth] of [[-28.6, 13, -18.4, 23.6, 0.5], [-27, 13, -20.2, 25.6, 0.5], [58.8, -37.4, 77.2, -17, 2.4]]) t.cut.push({ polygon: [[e0, n0], [e1, n0], [e1, n1], [e0, n1]], depth, wall: 12 });   // sharp, for the walls of stair and lift
t.pad(-153, -6, -127, 14, 7); t.pad(126, -20, 150, 2, 7);

// ---- ways: a path up at either end, along both shelves, over the galleries -----------------------------------------------
t.road(2.5, [[-107, -5, 4.2], [-113, 8, 6], [-114, 24, 9.6], [-107, 37, 13], [-97, 40, H]]);
t.road(2.5, [[-97, 40, H], [-55, 42, H], [-55, 30, H]]);
t.road(2.5, [[103.5, -2, 4.2], [110, 9, 6], [111, 24, 9.6], [104, 36, 13], [94, 38, H]]);
t.road(2.5, [[94, 38, H], [49, 38, H], [49, 9, H]]);
t.road(2.5, [[-55, -12, H], [-55, -37, H], [-20, -39, H], [49, -44, H], [49, -33, H]]);
t.road(2.5, [[70, -42, H + 1], [62, -44, H + 1], [49, -44, H]]);

// ---- the houses, the galleries, the faces of the cut -------------------------------------------------------------------------
const cabin = t.add("scale_cabin", -17, 33, 180, H);
const lift = t.add("quarry_lift", 68, -28, 0, 2.6);
t.keepDoors();
for (const [e, a, b] of [[-55, 29, -11], [49, 8, -32]]) { t.add("gallery", e, a - 0.12, 180, H); t.add("gallery", e, b + 0.12, 0, H); }
for (const p of t.put) if (/gallery/.test(p.id)) p.with = "rock";
const chalk = ["chalk_face", "chalk_step", "chalk_rough"];
for (const [line, side] of [[north, 1], [stair, 1], [south, -1]]) line.slice(1).forEach((b, i) => t.faces(chalk, 16, line[i], b, 0, side));
t.faces(["chalk_end"], 8, ...lee, 0, -1);
t.faces(["chalk_face"], 16, [-103.4, 4], [-100, 34], 1, -1); t.faces(["chalk_step"], 16, [-91.6, -15], [-91, -46], 0.4, 1);     // and round the corners
t.faces(["chalk_face"], 16, [99.4, 4], [97, 32], 1, 1); t.faces(["chalk_step"], 16, [92.6, -17], [91, -48], 0.4, -1);
t.faces(chalk, 16, [-74, 62], [24, 62], H, 1);
for (const p of t.put) if (/chalk_/.test(p.id)) p.with = "rock";
t.add("mast", 4, -57, 0, H);
t.add("canopy", -78, -46, 180, H);
for (const e of [62.6, 70.6]) t.add("apron", e, -23.4, 90, 2.62);                             // it ends before the lane

// ---- bare, trodden ground: pull-outs beside the road, the yards on the shelves -------------------------------------------------
for (const [w, l] of [[6.6, [[-94, 0], [-74, 5.6], [-56, 11.6]]], [6.6, [[-36, 9.6], [-14, 5.4], [4, 2.4]]], [6.6, [[52, -8.6], [66, -8], [82, -9]]], [6.6, [[-46, 29.6], [-32, 29.4]]], [6.6, [[-3, 25.4], [16, 24], [38, 20]]], [6.6, [[4, 31], [20, 30], [38, 27]]],
  [6.6, [[62, 28], [82, 27]]], [6.6, [[-44, -24], [-16, -26], [10, -32], [34, -38]]], [6.6, [[-40, -30], [-16, -32], [10, -38]]]]) t.bare(w, l);

// ---- the north shelf --------------------------------------------------------------------------------------------------------------
for (const [id, e, n, y] of [["chalk_blocks", 22, 26, 0], ["chalk_blocks", 30, 27, 8], ["chalk_blocks", 24, 33, 90], ["chalk_block", 14, 30, 20], ["chalk_block", 36, 21, 60], ["generator", -34, 40, 90], ["drums", -30, 44, 0], ["lightmast", -37, 35.6, 60], ["lightmast", 6, 27, 200], ["crates", 4, 44, 10], ["freight", -2, 50, 0], ["sandbags", -34, 27.4, 200], ["nest", -48, 33, 180], ["gabion", -61, 34, 180], ["nest", 42, 17, 180], ["gabion", 56, 15, 180], ["sandbags", 2, 23, 190], ["tent", -76, 50, 90], ["tent", -62, 52, 0], ["mess", -48, 52, 0], ["campfire", -69, 47, 0], ["maptable", -44, 45, 0], ["net", -44, 45, 0], ["chalk_block", 70, 24, 10], ["chalk_blocks", 78, 30, 80], ["hoist", 66, 45, 0], ["chalk_blocks", 63, 45, 90], ["crates", -86, 34, 30], ["tent_small", -88, 48, 60]]) t.want(id, e, n, y, H);

// ---- the south shelf ------------------------------------------------------------------------------------------------------------------
for (const [id, e, n, y] of [["nest", -62, -18, 0], ["gabion", -48, -19, 0], ["nest", 42, -37, 0], ["gabion", 55, -39, 0], ["chalk_blocks", -30, -28, 0], ["chalk_blocks", -20, -29, 5], ["chalk_block", -8, -30, 30], ["chalk_blocks", 24, -36, 80], ["chalk_block", 30, -48, 0], ["freight", -84, -34, 90], ["crates", -66, -52, 20], ["generator", -86, -56, 0], ["drums", -70, -40, 0], ["lightmast", -64, -34, 30], ["lightmast", 56, -52, 330], ["crates", 84, -40, 0], ["pallet", 55, -47, 20], ["fuelstand", 14, -66, 180], ["fence", -6, -47, 0], ["sandbags", 82, -33, 20]]) t.want(id, e, n, y, H);

// ---- the floor of the cut ----------------------------------------------------------------------------------------------------------------
for (const [id, e, n, y] of [["chalk_blocks", -84, 8, 75], ["chalk_block", -70, 12, 20], ["chalk_block", -40, 14, 80], ["chalk_block", -32, -1, 10], ["chalk_block", 22, 2.6, 105], ["chalk_block", 44, -18.6, 60], ["barrier", -12, -3.4, 80], ["barrier", 12, 3.4, 100], ["gabion", -14, 11, 170], ["gabion", -31, 11.4, 190], ["sandbags", 60, -17, 90], ["pallet", 80, -14, 0], ["roadlamp", -60, 3, 0], ["roadlamp", 32, -13, 0], ["drums", 82, -14.6, 0], ["kmpost", 88, -3, 80], ["wreck_cab", -76, -6.4, 30], ["crates", 57, -5.4, 100]]) t.want(id, e, n, y);

// ---- the approaches ------------------------------------------------------------------------------------------------------------------------
t.add("gate", -124, -21.4, 235, 5.3); t.add("gate", 121, -22, 137, 5.4);
const w1 = t.want("shelter", -140, 4, 200, 7), e1 = t.want("shelter", 137, -9, 170, 7);
const bunker = t.want("bunker", -150, -76, 235); t.flat(bunker, -8.2, -11.6, 8.2, 8.8);
const tower = t.want("watchtower", 160, -34, 120);
for (const [id, e, n, y] of [["nest", -128, -13, 235], ["nest", -116, -34, 235], ["barrier", -138, -29, 240], ["barrier", -143, -40, 220], ["gabion", -130, -36, 230], ["wire_coil", -148, -26, 235], ["wire_coil", -151, -22, 230], ["wreck_truck", -160, -54, 230], ["trench", -134, -52, 235], ["trench", -132, -55.4, 235], ["board_y0", -176, -52, 235], ["sign_bend", -92, -14, 100], ["snowbank", -110, 46, 60],
  ["nest", 128, -14, 130], ["nest", 114, -36, 130], ["barrier", 133, -32, 130], ["barrier", 143, -47, 150], ["gabion", 128, -40, 130], ["wire_coil", 150, -30, 130], ["wire_coil", 152, -34, 130], ["wreck_side", 160, -68, 150], ["trench", 132, -56, 130], ["trench", 134.6, -53, 130], ["board_y0", 180, -58, 125], ["sign_bend", 98, -14, 280]]) t.want(id, e, n, y);

// ---- whose it is --------------------------------------------------------------------------------------------------------------------------------
for (const [e, n, y, h] of [[-120, -14, 60], [-113, -29, 60], [116, -15, 120], [108, -27, 120], [-28.6, 27, 0, H], [-2, 25, 0, H], [57, -15, 90], [79, -13, 90]]) t.want("flag", e, n, y, h);
for (const [e, n] of [[-51.6, 28, 0], [52.6, 7, 0], [-51.6, -14, 0], [52.6, -36, 0], [-36, 46, 0]]) t.want("flag_pennant", e, n, 0, H);

// ---- what fell, and what the wind left ----------------------------------------------------------------------------------------------------------------
t.verge("guardrail", 7, west.slice(-26, -10), { step: 4, off: 0.8, sides: [-1] });
t.scatter(["chalk_block", "ledge", "drift", "outcrop"], 26, { room: 14, reach: 195, road: 2, where: (e, n) => Math.abs(e) > 112 || n > 86 || n < -84 });
t.scatter(["snowbank", "drift", "chalk_blocks"], 14, { room: 12, reach: 100, road: 2, where: (e, n) => n > 28 || n < -40 });

// ---- people ----------------------------------------------------------------------------------------------------------------------------------------------
t.mark("capture", -20, 31.6, H + 0.1);
t.mark("counter", 72.4, -21.8, 2.7); t.mark("spawn", 24, 47);                                  // on the shelf, not on the road
t.garrison([t.spot(bunker, "roof", 235, true), [-128, -13, 235], [-116, -34, 235], t.spot(tower, "post.1", 120, true), [128, -14, 130], [114, -36, 130],
  t.spot(lift, "post.1", 0, true), [-55, 26, 190, H], [49, -29, 0, H], [-15.6, 24.8, 180, H], [-21, 36, 180, H + 0.1], [-48, 33, 180, H]]);
t.worker("tech", [[-23.4, 30.4, H + 0.1], [-23.4, 33.4, H + 0.1]], { 0: ["operate", [-21.6, 38.8, H + 1]] });
t.worker("loader", [[76, -12.2], [66.4, -10.6]], { 0: ["deliver", [80, -14, 1]], 1: ["load", [65.4, -13.4, 3]] });
t.worker("stevedore", [[72.2, -21.8, 2.7]], { 0: ["service", [72.2, -23.2, 2.8]] });
t.worker("rigger", [[62.6, -23.6, H + 1.1], [62.8, -27, H + 1.1]], { 0: ["operate", [65.4, -24.6, H + 2]] });
t.worker("fitter", [t.spot(t.put.find((p) => /canopy/.test(p.id)), "work.1").slice(0, 2).concat(H)], { 0: ["repair", [-74.4, -42.8, H + 1]] });
t.worker("ranger", [[-55, 0, H], [-55, 12, H]], { 0: ["watch", [-150, -60, 8]], 1: ["watch", [0, 0, 1]] });
for (const [def, e, n, grade] of [["node.silica", 60, 62, 4], ["node.silica", -40, -70, 4], ["node.ore.iron", 120, 40, 3]]) t.nodes.push({ def, east: e, north: n, grade });

t.allow = [/quarry_lift.*(door[.]2|over its floor)/];           // over its own bridge, which this map does not know; the rock stands behind its back wall
t.finish([0, 0]);
