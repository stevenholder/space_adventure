/**
 * Stillwater, X1: the bridge between Buoy (C10) and Hearth (L9), after docs/visual/frontier/stillwater.
 * The relay on the east bank, the three Sail Blades over the lake, a post in a ruined toll house on the
 * west bank, the raiders' camp south of the road, and the inspection walk under the bridge as the way round.
 */
import { Crossing } from "./crossing.mjs";
import { edges } from "./edges.mjs";
import { along, turn } from "./town.mjs";

const t = new Crossing("X1");

// ---- ground: the lake and its outlet, the landings of the walk, the yard, four rises ---------------------------
const banks = [[-180, 10, 42], [-148, 4, 29], [-121, -19, 13], [-95, -26, 8], [-70, -23, 23], [-48, -37, 38], [-23, -60, 57], [-6, -69, 69], [6, -69, 69], [16, -65, 53], [31, -87, 43], [58, -99, 43], [85, -114, 43], [96, -138, 72], [113, -141, 96], [129, -148, 113], [157, -174, 124], [187, -164, 168], [219, -193, 186], [260, -204, 198]];
t.cut.push({ polygon: [...banks.map(([n, w]) => [w + 6, n]), [-264, 680], [238, 680], ...banks.toReversed().map(([n, , e]) => [e - 6, n])], depth: -12, water: -6, wall: 1 });
for (const s of [-1, 1]) t.cut.push({ polygon: [[s * 72, -3.6], [s * 84.6, -3.6], [s * 84.6, -10], [s * 92, -13.4], [s * 92, -18], [s * 77, -18], [s * 72, -13]], depth: -3.75, wall: 4 });
t.pad(43, 7.5, 159, 87.5, -0.08);
for (const [e, n, w, d, h] of [[-131, -42, 26, 18, 2.6], [-150, 82, 40, 26, 3.4], [-156, 86, 18, 12, 6], [180, 44, 26, 30, 3.2], [186, 48, 12, 16, 6], [176, -62, 30, 20, 3]]) t.pad(e - w / 2, n - d / 2, e + w / 2, n + d / 2, h);

// ---- ways: the highway and the trail are the network's; the loop, the steps and the paths are its own ----------
const west = t.net(12, [[-320, -27], [-273, -12], [-232, 17], [-209, 42], [-185, 50], [-157, 45], [-137, 20], [-119, 6], [-101, 0], [-86, 0]]);
t.known(8.6, [[-86, 0], [86, 0]]); t.lines.at(-1).main = true;                     // what a gabion at the rail leaves free
const east = t.net(12, [[86, 0], [160, 0], [182, -6], [203, -23], [216, -42], [238, -55], [263, -56], [296, -42], [320, -39]]);
t.known(2.5, [[151, 62], [166, 80], [157, 102], [193, 122], [164, 133], [203, 149], [210, 174], [197, 188], [228, 212], [213, 238], [228, 260]]);
const flat = (pts, h = 0) => pts.map(([e, n, q]) => [e, n, q ?? h]);
t.road(8, flat([[91, 3], [91, 15], [96, 25], [107, 29], [130, 29], [140, 24], [146, 12], [146, 3]]));
t.lines.at(-1).main = true;
t.road(2.5, [[-84, -15.4, -3.75], [-92, -15.6, -3.6], [-105, -15.6, -1.4], [-114, -11, -0.2], [-118, -3, 0]]);
t.road(2.5, [[84, -15.4, -3.75], [92, -15.6, -3.6], [105, -15.6, -1.4], [114, -12, -0.2], [118, -5, 0]]);
t.road(2.5, flat([[89, 8.6], [84, 11], [70, 18], [49.6, 33], [49.6, 76], [66, 84], [92, 84], [126, 84], [146, 77], [151, 62]]));

// ---- the bridge, with something to hide behind at the rails ---------------------------------------------------
for (const e of [-60, -30, 0, 30, 60]) t.add("bridge_still", e, 0, 90, 0);
for (const e of [-45, -15, 15, 45]) t.add("bridge_still_pier", e, 0, 90, 0);
t.add("bridge_still_west", -75, 0, 90, 0);
t.add("bridge_still_east", 75, 0, 270, 0);
for (const [e, s, id] of [[-66, 1, "gabion"], [-49, -1, "sandbags"], [-36, 1, "gabion"], [-20, -1, "gabion"], [-3, 1, "sandbags"], [13, -1, "gabion"], [31, 1, "gabion"], [48, -1, "sandbags"], [64, 1, "gabion"]]) t.add(id, e, s * (id === "gabion" ? 5.2 : 5.5), s > 0 ? 180 : 0, 0, { with: "deck" });
for (const p of t.put) if (/bridge_still/.test(p.id)) p.with = "deck";
for (const [id, e, n, low] of [["blade_west", -80, 201, 9], ["blade_great", 0, 179, 7], ["blade_east", 76, 215, 11]]) t.add(id, e, n, { blade_west: 8, blade_great: 352, blade_east: 12 }[id], low - 6);

// ---- the relay -------------------------------------------------------------------------------------------------
for (const n of [41.5, 57.5, 73.5]) for (let e = 55; e < 156; e += 16) t.add("apron", e, n, (Math.floor(e + n * 3) % 4) * 90, 0);
t.add("relay_store", 61, 59, 180, 0.02);
t.add("hoist", 79, 42, 0, 0);
const dome = t.add("radome", 102, 66, 0, 0.02);
t.add("mast", 135, 68, 270, 0);
t.add("relay_control", 116, 46, 180, 0.02);
t.add("relay_shop", 142, 45, 180, 0.02);
t.add("loadmarks", 79, 42, 0, 0);
t.keepDoors();
t.want("fuelstand", 158, 20, 270, 0);
t.want("lightmast", 85, 24, 140, 0); t.want("lightmast", 128, 38.6, 200, 0);
t.want("generator", 126, 58, 90, 0); t.want("generator", 86, 62, 0, 0);
for (const [id, e, n, y] of [["freight", 72.5, 28, 40], ["freight", 98, 41, 90], ["freight", 74, 56, 90], ["freight", 121, 71, 0], ["freight", 129.5, 46, 90], ["freight", 152, 53.4, 0], ["pallet", 88.5, 47, 20], ["pallet", 90.4, 48.4, 70], ["pallet", 69.4, 48.6, 0], ["drums", 151, 30, 200], ["drums", 109.4, 37.6, 20], ["crates", 84, 72, 10], ["crates", 90, 80.4, 0], ["crates", 132, 53, 90], ["crates", 152.5, 40, 90],
  ["gabion", 100, 17, 60], ["gabion", 118, 20, 0], ["gabion", 133, 17, 330], ["barrier", 108, 13, 20], ["barrier", 126, 13, 340], ["nest", 119, 11, 180], ["sandbags", 64, 33, 220], ["sandbags", 93, 58, 270], ["sandbags", 106.4, 55, 0], ["nest", 143, 70, 60], ["sandbags", 126, 79, 0], ["sandbags", 100, 80, 0], ["gabion", 156, 53, 90], ["sandbags", 74, 77, 0], ["wreck_cab", 77, 66, 110]]) t.want(id, e, n, y, 0);
for (const pts of [[[158.6, 28], [158.6, 48]], [[54, 88.6], [82, 88.6]], [[100, 88.6], [140, 88.6]]]) t.row("fence", 4, pts, 90);
for (const [e, n] of [[45.5, 36], [45.5, 44.2], [45.5, 52.4], [45.4, 60.6], [45.4, 68.8], [46, 77]]) t.want("riprap", e, n, 90, -2.6);

// ---- the west bank: a toll house that came down, a line of trenches, the tower on the rise ----------------------
t.add("gate", -98, 0, 90, 0);
const toll = t.want("ruin_house", -106, 25, 180, t.height(-106, 25) + 0.3); t.want("ruin_wall", -121, 27, 100); t.want("ruin_corner", -92, 34, 200);
const tower = t.want("watchtower", -133, -42, 300);
t.want("nest", -110, 12, 285); t.want("nest", -125, -10, 260);
for (const [e, n, y] of [[-140, -20, 270], [-140, -24, 270], [-140, -28, 270]]) t.want("trench", e, n, y, undefined, -0.1);
t.want("trench_bend", -140, -32, 0, undefined, -0.1);
for (const [id, e, n, y] of [["gabion", -92, 10.5, 90], ["gabion", -95, -21, 80], ["wreck_truck", -154, 18, 130], ["wreck_side", -172, 33, 285], ["tent_small", -114, -30, 40], ["tent_small", -118, -34, 90], ["campfire", -113, -36, 0], ["drums", -100, 33, 60], ["crates", -116, 18, 10], ["wire_coil", -146, -16, 275], ["wire_coil", -146, -21, 270], ["wire_coil", -146, -26, 265], ["barrier", -112, -7.6, 80], ["barrier", -124, 20.6, 40], ["board_x1", -170, 58, 285], ["sign_bridge", -143, 42, 310], ["sign_bend", -216, 48, 240],
  ["outcrop", -176, 22, 30], ["outcrop", -186, 72, 70], ["tooth", -164, 86, 10], ["tooth", -148, 90, 100], ["outcrop", -152, 76, 350], ["ledge", -128, 44, 80], ["outcrop", -118, -56, 15], ["ledge", -96, -28, 40], ["ledge", -160, 6, 100], ["outcrop", -198, 14, 330], ["tooth", -226, 40, 200], ["ledge", -108, 52, 10], ["ledge", -84, -30, 60], ["kmpost", -122, 17.4, 300], ["kmpost", -240, 3, 230]]) t.want(id, e, n, y);

// ---- the east approach and the camp ------------------------------------------------------------------------------
t.add("gate", 170, -2.8, 105, 0);
const keep = t.want("bunker", 184, 44, 115, 6);
t.want("nest", 187, 6, 110); t.want("nest", 172, -16, 120);
for (const [id, e, n, y] of [["gabion", 160, 9.4, 95], ["gabion", 158, -9.6, 100], ["trench", 198, 0, 118], ["ledge", 192, 12, 28], ["wire_coil", 205, 3, 118], ["wire_coil", 203, 7, 118], ["wreck_truck", 216, -20, 140], ["barrier", 180, 3.2, 100], ["board_x1", 226, -36, 125], ["sign_bridge", 197, -7, 120], ["sign_bend", 251, -46, 110],
  ["outcrop", 176, -64, 10], ["ledge", 186, -56, 60], ["tooth", 168, -68, 40], ["outcrop", 206, 20, 20], ["tooth", 194, 58, 0], ["outcrop", 178, 62, 80], ["ledge", 172, 34, 100], ["outcrop", 224, -72, 0], ["ledge", 200, -52, 30], ["outcrop", 158, 112, 60], ["tooth", 180, 150, 90], ["ledge", 168, 96, 40], ["outcrop", 186, 100, 120], ["cairn", 154.6, 63, 0], ["cairn", 154, 98, 0], ["cairn", 190, 118, 0], ["cairn", 168, 137, 0], ["cairn", 206.4, 150, 0], ["kmpost", 166, 8, 90]]) t.want(id, e, n, y);
t.want("net", 142, -30, 0); t.want("maptable", 144, -30, 0); t.want("tent", 122, -32, 0); t.want("tent", 122, -48, 90);
for (const [id, e, n, y] of [["mess", 134, -42, 0], ["campfire", 144, -44, 20], ["generator", 154, -26, 90], ["drums", 152, -34, 0], ["lightmast", 132, -20, 30], ["crates", 138, -28, 90], ["sandbags", 112, -40, 270], ["sandbags", 112, -36, 270], ["sandbags", 154, -46, 120], ["sandbags", 130, -58, 180], ["gabion", 140, -17.5, 0], ["wreck_cab", 156, -56, 200], ["freight", 146, -24, 0], ["tent_small", 150, -52, 300], ["ledge", 104, -36, 90], ["ledge", 88, -28, 30], ["outcrop", 74, -52, 340]]) t.want(id, e, n, y);

// ---- whose it is: on each way in, on the control room, over the yard ----------------------------------------------
for (const [e, n, y] of [[-89, 9.6, 90], [-100, -10.4, 90], [72, 24, 90], [163, 9.6, 90], [165, -12, 90], [112, 24, 90], [146, 82, 90]]) t.want("flag", e, n, y);
t.want("flag_pennant", -133, -36.5, 0); t.want("flag_pennant", 190, 40, 25, 6); t.want("flag_pennant", 157, 75, 0); t.want("flag_pennant", 122, -23, 0);

// ---- along the road ---------------------------------------------------------------------------------------------------
t.verge("roadlamp", 12, west, { step: 22, off: 0.7 }); t.verge("roadlamp", 12, east, { step: 22, off: 0.7 });
for (const pts of [[[-137, 20], [-157, 45], [-185, 50], [-209, 42]], [[182, -6], [203, -23], [216, -42], [238, -55]]]) t.verge("guardrail", 12, along(pts, 4).map((p) => p.slice(0, 2)), { step: 4, off: 0.6, sides: [1], turned: 90 });
// Boulders where the bank was cut, half in the water.
for (const [side, sign] of [[1, 1], [2, -1]]) for (const [e, n, , yaw] of along(banks.map((b) => [b[side], b[0]]), 10)) { const k = Math.sin(e * 3 + n) * 1.2, a = e - sign * (2 + k); if (Math.abs(n) > 16 && !(side === 2 && n > 28 && n < 84)) t.tryAdd("riprap", a, n, yaw + 12 * k, Math.round((t.height(a, n) - 0.3) * 10) / 10, 0, 1); }

// ---- people -------------------------------------------------------------------------------------------------------------
t.mark("capture", 117.6, 44.2, 0.1);
t.mark("counter", 55.8, 52.5, 0.1); t.mark("spawn", 64, 71);
t.garrison([[-110, 11.4, 285], [-125, -10.4, 260], t.spot(tower, "post.1", 300, true), t.spot(toll, "post.1", 250),
  [119, 11, 180], t.spot(dome, "post.1", 200, true), [122, 48.2, 180, 3.62], [111, 42.4, 180, 0.1],
  [187, 6, 110], t.spot(keep, "roof", 115, true), [143, 70, 60], [148, -38, 200]]);
t.worker("loader", [[74.6, 37, 0.06], [67, 32, 0], [66.4, 43.4, 0.06]], { 0: ["load", [79, 42]], 1: ["deliver", [72, 28]] });
t.worker("stevedore", [[56.4, 52, 0.1]], { 0: ["service", [56.2, 53.8, 0.1]] });
t.worker("tech", [[128, 64, 0.06], [128, 60.5, 0.06], [123.5, 63, 0.06]], { 0: ["repair", [131, 66]], 1: ["service", [126, 58]] });
t.worker("fitter", [[145, 42, 0.1], [147, 47.2, 0.1]], { 0: ["repair", [142, 45]], 1: ["service", [147.4, 49]] });
t.worker("controller", [[123.8, 42.4, 0.1]], { 0: ["operate", [123.8, 41]] });
t.worker("rigger", [[86, 31, 0], [90, 36, 0.06]], { 0: ["signal", [79, 42]], 1: ["watch", [79, 42]] });
for (const [def, e, n, grade] of [["node.ice", 60, 108, 3], ["node.silica", -78, -44, 3], ["node.ore.iron", 188, 70, 3]]) t.nodes.push({ def, east: e, north: n, grade });

edges(t, { most: 450 });                 // the aprons end in spoil
t.finish([100, 0]);
