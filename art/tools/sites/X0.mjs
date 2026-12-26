/**
 * Icehook, X0: the pass between Sailbank (C2) and Flint Row (L1), after docs/visual/frontier/approaches.
 * Three fins of shale over a saddle under snow; the amber radar on its knoll is the capture point, the plough shed
 * lies in the loop of the track. The way round on foot is the cut through the ice, and the foot descent to Stillwater.
 */
import { Crossing } from "./crossing.mjs";
import { edges } from "./edges.mjs";
import { along } from "./town.mjs";

const t = new Crossing("X0", { seed: 11 });
t.frost = 420;
t.network();
const [west, east, trail] = t.lines.map((l) => l.points);

// ---- ground: the knoll, the yard, the shoulders, the cut through the ice ------------------------------------------
for (const [e, n, w, d, h] of [[0, 48, 38, 42, 7], [-22, -26, 46, 40, 0], [-52, 50, 34, 40, 0.6], [116, -38, 20, 14, 5], [30, -98, 34, 24, 2], [-134, 4, 34, 30, 3], [40, 98, 60, 34, 3.5], [-30, 104, 40, 26, 2.4]]) t.pad(e - w / 2, n - d / 2, e + w / 2, n + d / 2, h);
t.cut.push({ polygon: [[-126, -84], [-106, -80], [-78, -79], [-60, -84], [-60, -72], [-78, -67], [-106, -68], [-126, -72]], depth: -5.5, wall: 5 });

// ---- ways: the loop past the shed, the paths up the knoll, through the ice ----------------------------------------
t.road(6.8, [[-73, -20], [-54, -42], [-21, -48], [9, -39], [30, -9]].map((p) => [...p, 0]));
t.lines.at(-1).main = true;
t.road(2.5, [[-19, 15, 0], [-13, 20, 0.8], [-6, 32.4, 7], [0, 32.4, 7]]);
t.road(2.5, [[34, -4, 0], [34, 20, 0.4], [31, 44, 2.2], [23, 62, 5], [10, 66, 7], [-3, 66, 7]]);
t.road(2.5, [[-36, 48, 0.8], [-27, 50, 2.6], [-17, 49, 7], [-11.6, 49.5, 7]]);
t.road(2.5, [[-148, -72, -1.8], [-138, -76, -3], [-122, -78, -5.5], [-92, -73.6, -5.5], [-64, -78, -5.5], [-50, -80, -3.6], [-36, -76, -1.6], [-14, -71, -0.8], [1, -72, -0.8]]);

// ---- the radar, the shed, the fins ---------------------------------------------------------------------------------
const radar = t.add("radar_post", 0, 48, 180, 7);
const shed = t.add("plough_shed", -22, -22, 180, 0.02);
t.add("plough", -19.6, -21, 180, 0.1); for (const p of t.put.slice(-2)) p.with = "shed";
for (const e of [-38, -22, -6]) t.add("apron", e, -42.3, 90 * (e & 3), 0);
t.add("fin_west", -88, 35, 4, -1); t.add("fin_east", 72, 46, 12, -0.5); t.add("fin_south", 71, -62, 6, -1);
t.keepDoors();
t.add("ball_tanks", -47, -20, 0, 0);
for (const [id, e, n, y] of [["windsock", 15.5, 38, 20], ["windsock", -15, 62, 60], ["generator", 14.6, 57, 0], ["freight", -14, 38.5, 90], ["sandbags", -6, 30.6, 180], ["sandbags", 6, 30.6, 180], ["nest", 16, 32, 150], ["nest", -15.6, 55.4, 290], ["gabion", 5, 66.6, 0], ["crates", 11, 34, 20], ["drums", -12, 64, 0]]) t.want(id, e, n, y, 7);
for (const [id, e, n, y] of [["freight", -44.4, -34, 90], ["freight", 1, -24, 90], ["freight", 1, -16, 90], ["pallet", -40.6, -36.6, 20], ["pallet", -4, -32, 60], ["crates", 0.4, -31, 90], ["fuelstand", 9.4, -22, 270], ["drums", -34.4, -6.6, 90], ["generator", -29, -6.6, 0], ["lightmast", -45, -39, 220], ["lightmast", 4, -36.6, 150], ["gabion", -52, -33, 40], ["sandbags", -28, -35.8, 180], ["barrier", -12, -36.4, 10], ["gabion", 4, 2, 80], ["gabion", -34, 3, 30], ["sandbags", -14, 7, 0]]) t.want(id, e, n, y, 0);

// ---- the cut: blue walls, a passage, blocks that fell in ------------------------------------------------------------
for (const [e, n, y] of [[-116, -72.4, 176], [-108, -71.4, 178], [-76, -70.2, 188], [-68, -71.6, 190]]) t.want("ice_wall", e, n, y, -5.5, -0.5, 0);
for (const [e, n, y] of [[-117, -82, 356], [-109, -80.4, 352], [-76.5, -78.6, 5], [-67.6, -80, 12]]) t.want("ice_wall", e, n, y, -5.5, -0.5, 0);
t.add("ice_cave", -92, -73.8, 88, -5.55); t.put.at(-1).with = "cut";
for (const [e, n, y] of [[-126, -66, 20], [-104, -62, 80], [-84, -61, 10], [-62, -65, 120], [-132, -88, 40], [-100, -90, 0], [-76, -89, 60], [-54, -90, 100], [-46, -68, 30], [-28, -86, 200], [-150, -84, 300], [104, -88, 40], [118, -80, 200], [130, 60, 20], [140, 74, 120], [120, 84, 320]]) t.want("seracs", e, n, y);

// ---- the approach from Sailbank --------------------------------------------------------------------------------------
t.add("gate", -101, -41.4, 54, 0);
const bunker = t.want("bunker", -134, 6, 245, 3);
for (const [id, e, n, y] of [["nest", -104, -30, 240], ["nest", -90, -46, 235], ["gabion", -112, -41, 240], ["gabion", -95, -50, 60], ["barrier", -124, -48, 70], ["barrier", -118, -58, 50], ["wreck_truck", -134, -50, 80], ["wreck_cab", -72, -34, 30], ["wire_coil", -120, -36, 240], ["wire_coil", -117, -32, 230], ["trench", -122, -20, 250], ["trench", -120.6, -16.2, 250], ["board_x0", -141, -50, 245], ["sign_bend", -166, -64, 245], ["kmpost", -96, -28, 240], ["snowbank", -84, -34, 125], ["snowbank", -64, -4, 50], ["snowbank", -52, 12, 50], ["snowbank", -40, 18, 100], ["snowbank", -65, -38, 125]]) t.want(id, e, n, y);

// ---- the approach from Flint Row ---------------------------------------------------------------------------------------
t.add("gate", 116, 0, 118, 0);
const tower = t.want("watchtower", 116, -38, 80, 5);
for (const [id, e, n, y] of [["nest", 122, 10, 80], ["nest", 108, -12, 110], ["gabion", 128, -20, 120], ["gabion", 106, 14, 70], ["barrier", 126, 2, 110], ["barrier", 131, -1, 130], ["wreck_side", 146, -26, 150], ["wire_coil", 134, 6, 110], ["wire_coil", 132, 10, 100], ["trench", 126, 20, 90], ["trench", 126, 24, 90], ["board_x0", 156, -44, 120], ["sign_bend", 168, -74, 140], ["kmpost", 92, 14, 90], ["snowbank", 84, 12, 70], ["snowbank", 40, -16, 80], ["snowbank", 62, -14.6, 70], ["snowbank", 100, 1, 110], ["gabion", 46, -20.4, 85], ["crates", 60, -1.4, 10]]) t.want(id, e, n, y);

// ---- the raiders' camp in the lee of the west fin ------------------------------------------------------------------------
for (const [id, e, n, y] of [["tent", -56, 62, 90], ["tent", -64, 48, 0], ["mess", -50, 50, 0], ["campfire", -52, 40, 30], ["maptable", -43, 57, 0], ["net", -42, 57, 0], ["tent_small", -66, 32, 60], ["tent_small", -60, 27, 30], ["generator", -70, 60, 0], ["drums", -40, 66, 20], ["crates", -45, 35, 80], ["sandbags", -38, 44, 90], ["sandbags", -38, 40, 90], ["sandbags", -46, 72, 0], ["gabion", -58, 71, 0], ["lightmast", -36, 34, 230], ["snowbank", -70, 24, 30], ["nest", -30, 72, 20]]) t.want(id, e, n, y);

// ---- down to Stillwater, and the shoulder above ------------------------------------------------------------------------------
for (const [e, n] of [[34, -60], [-3, -72.6], [20.6, -83], [1.4, -104], [11, -112], [6, -126]]) t.want("cairn", e, n, 0);
const post = t.want("ruin_house", 32, -98, 200, 2);
for (const [id, e, n, y] of [["nest", 26, -86.4, 190], ["ledge", 14, -62, 40], ["outcrop", -14, -86, 70], ["ledge", -8, -60, 120], ["tooth", 42, -76, 20], ["outcrop", 18, -118, 10], ["outcrop", 36, 98, 70], ["tooth", 52, 102, 10], ["nest", 40, 90, 160], ["ruin_wall", 24, 104, 30], ["outcrop", -30, 104, 0], ["tooth", -42, 100, 60]]) t.want(id, e, n, y);

// ---- whose it is ------------------------------------------------------------------------------------------------------------
for (const [e, n, y] of [[-106, -36.4, 60], [-96, -47, 60], [-46, 3, 90], [112, 7.6, 90], [118, -9.6, 90], [44, -2.4, 90], [-8, -34.8, 90]]) t.want("flag", e, n, y);
t.want("flag_pennant", 11.4, 33, 0, 7); t.want("flag_pennant", -12.4, 60, 0, 7); t.want("flag_pennant", 121.6, -40, 0, 5); t.want("flag_pennant", 24, -91, 0); t.want("flag_pennant", -62, 40, 0); t.want("flag_pennant", -4, -56, 0);

// ---- along the track, and what the wind left ----------------------------------------------------------------------------------
t.verge("guardrail", 7, along(east, 4).slice(-22).map((p) => p.slice(0, 2)), { step: 4, gap: -0.2, off: 0.7, sides: [-1] });
t.verge("snowpole", 7, west, { step: 9, off: 0.7 }); t.verge("snowpole", 7, east, { step: 9, off: 0.7 }); t.verge("snowpole", 7, [[-73, -20], [-54, -42], [-21, -48], [9, -39], [30, -9]], { step: 12, off: 0.7, sides: [1] });
t.scatter(["drift", "drift", "drift", "snowbank"], 34, { room: 13, reach: 150 });
t.scatter(["outcrop", "ledge", "tooth", "ledge"], 30, { room: 17, reach: 200, road: 2.5 });

// ---- people --------------------------------------------------------------------------------------------------------------------
t.mark("capture", 0.6, 46.6, 10.2);
t.mark("counter", -12.4, -25, 0.1); t.mark("spawn", -20, -37);
t.garrison([t.spot(bunker, "roof", 245, true), [-104, -30.6, 240], [-90, -46.4, 235], t.spot(tower, "post.1", 80, true), [122, 10, 80], [108, -12.4, 110],
  t.spot(radar, "post.1", 160, true), [-1.6, 44.8, 200, 10.2], [16, 32, 150, 7], t.spot(shed, "post.1", 180), t.spot(post, "post.1", 190, true), [-46, 44, 200]]);
t.worker("tech", [t.spot(radar, "work.1").filter((_, i) => i < 2).concat(10.2)], { 0: ["operate", [4.4, 47.8, 10.2]] });
t.worker("loader", [[-30.4, -31, 0.1], [-30.4, -37, 0.06], [-41, -38.6, 0]], { 0: ["load", [-32, -30, 0.1]], 2: ["deliver", [-43, -36]] });
t.worker("fitter", [[-29.2, -28.8, 0.1]], { 0: ["repair", [-30.4, -28.8, 0.1]] });
t.worker("stevedore", [[-12.6, -25, 0.1]], { 0: ["service", [-13.6, -25, 0.1]] });
t.worker("rigger", [[-43, -27, 0], [-43, -14, 0]], { 0: ["service", [-45, -26]], 1: ["repair", [-45, -13]] });
t.worker("ranger", [[-6, 13, 0], [-24, 20, 1]], { 0: ["watch", [0, 48, 14]] });
for (const [def, e, n, grade] of [["node.ice", -90, -98, 4], ["node.ice", 128, 70, 4], ["node.ore.iron", 96, -70, 3]]) t.nodes.push({ def, east: e, north: n, grade });

edges(t, { most: 450, on: "snow" });                 // the aprons end in spoil
t.finish([-60, -11]);
