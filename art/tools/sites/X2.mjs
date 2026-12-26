/**
 * Long Scree, X2: the switchback between Low Wharf (C3) and Rust Basin (L4), after docs/visual/frontier/approaches.
 * The road comes down 22 m in two bends over a slope of scree; the slope itself is "fall" in layouts.json. The white
 * lookout over the first bend is the capture point, the winch bay beside it hauls up what broke down below. The way
 * round on foot is the cut under the split boulder.
 */
import { Crossing } from "./crossing.mjs";
import { edges } from "./edges.mjs";

const t = new Crossing("X2", { seed: 23 });
t.network();
const [west, east] = t.lines.map((l) => l.points);

// ---- ground: a terrace for each house, the outer bend, the lay-by, the shelter ---------------------------------------
for (const [e, n, w, d, h] of [[-88, 63, 44, 50, 10.2], [-125, 79, 24, 25, 13], [122, 27, 17, 13, 2.9], [50, 18.4, 30, 9, 1.2], [-56, -86, 36, 28, -8.4], [-92, -84, 24, 24, -7.6], [132, -3, 13, 13, -3.4], [-152, 26, 13, 13, 9], [17, -76, 18, 16, -9.6]]) t.pad(e - w / 2, n - d / 2, e + w / 2, n + d / 2, h);

// ---- ways: into the bay, up to the lookout, down to the shelter, two cuts between the rocks ----------------------------
t.road(6.8, [[-84.6, 36, 10.3], [-84.6, 52, 10.2]]);
t.lines.at(-1).main = true;
t.road(6.8, [[-76, -56, -6.6], [-66, -66, -7.6], [-58, -75, -8.4]]);
t.lines.at(-1).main = true;
t.road(2.5, [[-126, 38, 11], [-136, 50, 11.6], [-134, 62, 12.8], [-124, 67.4, 13]]);
t.road(2.5, [[-104, 74, 10.2], [-110, 88, 12.4], [-120, 89, 13]]);
t.road(2.5, [[0, 5, 0], [9, -14, -2.6], [12, -34, -6], [10, -54, -9.6]]);
t.road(2.5, [[34, 9, 0.6], [41, -10, -2.6], [41.2, -19, -4.2], [41.2, -36, -7], [40, -43, -8], [36, -55, -9.8]]);

// ---- the lookout, the winch bay and its yard ----------------------------------------------------------------------------
const look = t.add("scree_lookout", -124, 78, 180, 13);
const winch = t.add("winch_bay", -88, 63, 180, 10.2);
const boulder = t.add("boulder_a", 4, 45, 176, 6); t.add("boulder_b", 42, -27, 180, -5.6);
t.keepDoors();
t.add("stone_lookout", 125, 27, 270, 2.9);
t.add("canopy", -58, -86, 180, -8.4);
for (const e of [-90.6, -78.6]) t.add("apron", e, 46.9, 90, 10.2);
for (const [id, e, n, y] of [["silos", -72, 81.4, 0], ["generator", -82, 80, 90], ["fuelstand", -100, 82, 90], ["towtruck", -71, 53, 200], ["freight", -97, 50, 180], ["freight", -97, 46.4, 180], ["crates", -104, 52, 20], ["pallet", -92.6, 49.6, 10], ["drums", -72, 71, 90], ["lightmast", -105, 43, 40], ["lightmast", -69, 42, 320], ["gabion", -102, 41, 10], ["sandbags", -94, 40.4, 180], ["sandbags", -75, 40.4, 180], ["crates", -74, 61, 80], ["pallet", -76, 77, 40]]) t.want(id, e, n, y, 10.2);
for (const [id, e, n, y] of [["nest", -116, 69.6, 160], ["sandbags", -129, 67.8, 200], ["drums", -115.4, 80, 90], ["generator", -116, 86, 90], ["gabion", -134.6, 86, 300], ["crates", -132, 82.4, 10]]) t.want(id, e, n, y, 13);

// ---- the road: what stops the scree over the north leg, the rail over the drop, the lay-by with its tow ---------------------
t.row("debris_fence", 8, [[-29, 66], [3, 90]], -90);
t.row("debris_fence", 8, [[5, 90], [69, 80]], -90); t.row("debris_fence", 8, [[70.5, 79], [103, 55.5]], -90);
for (const [e, n, y] of [[42, 18.6, 270], [57.6, 18.8, 268]]) t.want(e < 50 ? "towtruck" : "wreck_truck", e, n, y, 1.2);
t.want("roadlamp", 63, 22, 180, 1.2); t.want("drums", 50, 21.6, 0, 1.2);
t.verge("guardrail", 7, [[63, 71], [112, 37], [109, 17], [74, 9]], { step: 4, gap: -0.2, off: 1.6, road: 1.2, sides: [1] });
t.verge("guardrail", 7, [[-60, 0], [-87, -13], [-116, -33], [-81, -53]], { step: 4, gap: -0.2, off: 0.8, sides: [1] });
t.verge("guardrail", 7, [[20, -56], [54, -58], [107, -42], [130, -18]], { step: 4, gap: -0.2, off: 0.8, sides: [-1] });
for (const [id, e, n, y] of [["kmpost", -52, 40.4, 180], ["kmpost", 78, 3.6, 0], ["sign_bend", 44, 81.6, 100], ["sign_bend", -58, -14, 80], ["sign_bend", -56, -60, 270]]) t.want(id, e, n, y);

// ---- the approach from Low Wharf ------------------------------------------------------------------------------------------------
t.add("gate", -145, 44.4, 297, 11.9);
const bunker = t.want("bunker", -152, 26, 290, 9);
for (const [id, e, n, y] of [["nest", -140, 53, 290], ["nest", -140, 33, 290], ["gabion", -152, 60, 300], ["gabion", -136, 56, 20], ["barrier", -158, 49, 300], ["barrier", -167, 52, 280], ["wreck_cab", -172, 66, 100], ["trench", -160, 68, 300], ["trench", -158, 71.6, 300], ["wire_coil", -166, 72, 300], ["wire_coil", -163, 36, 290], ["wire_coil", -164, 30, 280], ["board_x2", -180, 71, 300], ["kmpost", -134, 45, 0], ["gabion", -126, 29, 180], ["barrier", -112, 32, 180]]) t.want(id, e, n, y);

// ---- the approach from Rust Basin -------------------------------------------------------------------------------------------------
t.add("gate", 150, 14, 23, -5.3);
const tower = t.want("watchtower", 132, -3, 40, -3.4);
for (const [id, e, n, y] of [["nest", 144, 20, 40], ["nest", 158, 8, 30], ["gabion", 160, 18, 60], ["gabion", 143, 6, 20], ["barrier", 160, 32, 20], ["barrier", 154, 34, 50], ["wreck_side", 178, 42, 60], ["trench", 146, 30, 30], ["trench", 142, 32, 30], ["wire_coil", 150, 38, 40], ["wire_coil", 168, 24, 60], ["board_x2", 176, 62, 40], ["sign_bend", 140, -20, 30], ["gabion", 118, -28, 60], ["barrier", 100, -36, 100]]) t.want(id, e, n, y);

// ---- the raiders' camp by the shelter ---------------------------------------------------------------------------------------------------
for (const [id, e, n, y] of [["wreck_truck", -57, -87.2, 90], ["freight", -44, -80, 90], ["generator", -46, -93, 0], ["lightmast", -71, -77, 130], ["lightmast", -43, -75, 230], ["crates", -66.4, -93, 10], ["drums", -51, -94.6, 0], ["fuelstand", -43.5, -87, 270]]) t.want(id, e, n, y, -8.4);
for (const [id, e, n, y] of [["tent", -98, -79, 0], ["tent", -88, -79, 0], ["mess", -96, -91, 90], ["campfire", -88, -90, 0], ["tent_small", -101, -93, 30], ["maptable", -83, -92, 0], ["drums", -82, -76, 0], ["net", -83, -92, 0]]) t.want(id, e, n, y, -7.6);
for (const [id, e, n, y] of [["sandbags", -90, -65, 340], ["nest", -100, -66, 330], ["gabion", -106, -72, 300], ["sandbags", -106, -84, 280], ["nest", -76, -101, 190], ["sandbags", -62, -103, 180]]) t.want(id, e, n, y);

// ---- the foot cuts, the ruin over the south leg ---------------------------------------------------------------------------------------------
const post = t.want("ruin_house", 17, -76, 340, -9.6);
for (const [id, e, n, y] of [["nest", 27, -72, 30], ["ruin_wall", 6, -72, 10], ["cairn", 16, 1, 0], ["cairn", 6, -24, 0], ["cairn", 14, -50, 0], ["cairn", 33, -2, 0], ["cairn", 44, -44, 0], ["ledge", 22, -14, 30], ["outcrop", -12, -28, 80], ["tooth", -40, -34, 20], ["ledge", -26, -14, 100], ["outcrop", -64, -36, 200], ["tooth", -84, -34, 80], ["ledge", 4, 24, 0], ["outcrop", -34, 22, 40], ["tooth", 34, 62, 0], ["outcrop", 80, 52, 120], ["ledge", 86, 30, 20], ["ledge", 58, 38, 300], ["outcrop", 84, -20, 0], ["ledge", 70, -36, 70], ["riprap", -46, 52, 120], ["riprap", 90, 66, 140], ["riprap", 34, 88.6, 80]]) t.want(id, e, n, y);

// ---- whose it is --------------------------------------------------------------------------------------------------------------------------------
for (const [e, n, y] of [[-148, 50.6, 30], [-139, 38, 30], [-91, 40.6, 0], [-78, 40.6, 0], [145, 11, 110], [156, 16, 110], [-7, 13.4, 0], [-68, -72, 60], [44, -52, 0]]) t.want("flag", e, n, y);
for (const [e, n, h] of [[-117, 74, 13], [-131.6, 87, 13], [120, 33, 2.9], [-54, -76.4, -8.4], [127, 3, -3.4], [22, -68, undefined], [36, 14, 1.2]]) t.want("flag_pennant", e, n, 0, h);

// ---- the scree ------------------------------------------------------------------------------------------------------------------------------------
t.scatter(["outcrop", "tooth", "ledge", "riprap"], 34, { room: 12, reach: 135, where: (e, n) => n > 92 || (n > 20 && e < -30) });
t.scatter(["ledge", "outcrop", "tooth", "riprap", "ledge", "ledge"], 62, { room: 13, reach: 190, road: 2 });

// ---- people ------------------------------------------------------------------------------------------------------------------------------------------
t.mark("capture", -124.7, 73.6, 13.1);
t.mark("counter", -92.6, 59.6, 10.3); t.mark("spawn", -88, 74);
t.garrison([t.spot(bunker, "roof", 290, true), [-140, 53, 290], [-140, 33.2, 290], t.spot(tower, "post.1", 40, true), [144, 20, 40], [158, 8.4, 30],
  t.spot(look, "post.2", 170, true), [-121.6, 74, 200, 13.1], [-116, 69.6, 160, 13], t.spot(winch, "post.1", 180, true), t.spot(post, "post.1", 340, true), [-87, -87, 20, -7.6]]);
t.worker("tech", [t.spot(look, "work.1").filter((_, i) => i < 2).concat(13.1)], { 0: ["operate", [-128, 73.2, 14]] });
t.worker("fitter", [t.spot(winch, "work.2").filter((_, i) => i < 2).concat(10.3)], { 0: ["repair", [-99, 62.4, 11.2]] });
t.worker("loader", [[-85, 56.6, 10.3], [-85, 50, 10.2], [-91, 47.6, 10.2]], { 0: ["load", [-86, 58, 10.3]], 2: ["deliver", [-95, 48, 10.2]] });
t.worker("rigger", [[-68, 50, 10.2], [-68, 56, 10.2]], { 0: ["repair", [-71, 50, 11.4]], 1: ["service", [-71, 55, 11.4]] });
t.worker("fitter", [[-58, -83.5, -8.4]], { 0: ["repair", [-58, -86, -7.4]] });
t.worker("ranger", [[125, 30.6, 4.6]], { 0: ["watch", [180, 20, 0]] });
for (const [def, e, n, grade] of [["node.ore.iron", 20, 104, 4], ["node.ore.iron", -30, -100, 4], ["node.ore.copper", 96, -70, 3]]) t.nodes.push({ def, east: e, north: n, grade });

edges(t, { most: 450, on: "red" });                 // the aprons end in spoil
t.finish([-60, 32]);
