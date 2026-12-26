/**
 * Dust Bowl, Y2: the ford between Tongs (L3) and Root Bend (A4), after docs/visual/frontier/crossings. A dry wash
 * runs through a red basin with salt on its floor; the road comes down between the cut banks and crosses it on a low
 * deck. The hull of a tanker beside the ford is the capture point: by its open ends, or up out of the wash behind it,
 * through the hole in its side. The ford store has the bay; the flood gauge is what one knows the place by.
 */
import { Crossing } from "./crossing.mjs";

const t = new Crossing("Y2", { seed: 71 });
t.network();
t.rust = 150;
const [west, east] = t.lines.map((l) => l.points);

// ---- ground: the wash, the banks with the blinds on them, a floor for each house -------------------------------------------
const wash = [[4, 64], [-9, 38], [-7, 18], [0, 0], [5, -13], [12, -31], [5, -52]];
t.cut.push({ points: wash, width: 5, depth: -2.9, wall: 1.1 });
const W = [[-88, 60], [-84, 92], [-90, 124]], E = [[84, 60], [81, 92], [86, 126]], SW = [[-98, -34], [-90, -66], [-94, -104]], SE = [[112, -34], [116, -66], [110, -104]];
for (const [line, side, h, deep] of [[W, 1, 9, 26], [E, -1, 9, 26], [SW, -1, 8.4, 44], [SE, 1, 8.4, 40]]) line.slice(1).forEach((b, i) => t.shelf(line[i], b, h, side, { back: 6.6, deep, slope: 2.5 }));
t.pad(-46, 5.6, -9.5, 27, 1); t.pad(42, -1, 77, 28, 2.7); t.pad(17, 50, 31, 64, 2);
t.pad(-72, -92, -40, -64, 0.2); t.pad(-52, -122, -10, -94, 0); t.pad(22, -106, 76, -60, 0.4); t.pad(16, 78, 60, 108, 4.4);

// ---- ways: the foot trails of the plan; into the yard of the store ------------------------------------------------------------------
t.road(2.5, [[-122, 35, 7], [-94, 46, 5.4], [-68, 54, 4], [-42, 40, 2.4], [-30, 30, 1.2]]);
t.road(2.5, [[105, 44, 6], [90, 51, 5], [71, 56, 4], [44, 46, 2.8], [26, 34, 2.2], [22, 16, 2], [21, 2, 1.4]]);
t.road(2.5, [[-65, -12, 2], [-56, -34, 1], [-44, -53, 0.2], [-20, -52, 0]]);
t.road(2.5, [[66, -12, 2], [52, -34, 1.2], [36, -53, 0.3], [18, -53, 0]]);
t.road(6.6, [[92, 25, 4.3], [80, 17, 3.1], [70, 8, 2.7], [66, -2, 2.6], [74, -4, 2.6]]);
t.lines.at(-1).main = true;

// ---- the ford, the hull, the store, the gauge -----------------------------------------------------------------------------------------------
t.add("bridge7", -4, 0, 90, 1.1); t.add("bridge7", 4, 0, 90, 1.1);
t.add("end7", -7.95, 0, 90, 1.12); t.add("end7", 7.95, 0, 270, 1.12);
t.add("pipe_broken", 9.4, -24.4, 159, t.height(9.4, -24.4) - 0.15);
for (const p of t.put) p.with = "wash";
const hull = t.add("tanker_hull", -27, 16, 6, 1);
const store = t.add("ford_store", 53, 17, 125, 2.7);
const gauge = t.add("flood_gauge", 24, 57, 0, 2);
t.keepDoors();
t.add("apron", 64, 9.4, 125, 2.72);
const w_blind = t.add("shelter", -101, 86, 90, 9), e_blind = t.add("shelter", 98, 92, 270, 9);
const shade = t.add("canopy", -56, -78, 0, 0.2);

// ---- red rock, salt ---------------------------------------------------------------------------------------------------------------------------------------
for (const [line, side, h] of [[W, 1, 9], [E, -1, 9], [SW, -1, 8.4], [SE, 1, 8.4]]) line.slice(1).forEach((b, i) => t.faces(["bluff"], 16, line[i], b, h - 9.1, side));
for (const [e, n, y] of [[-42, -108, 10], [-24, -104, 95], [-34, -118, 170], [34, -70, 0], [48, -80, 80], [62, -72, 20], [40, -94, 150], [60, -92, 100], [28, 92, 0], [44, 96, 70]]) t.add("salt_pan", e, n, y, t.height(e, n));
for (const p of t.put) if (/bluff/.test(p.id)) { p.height -= 2.4 * t.rnd(); p.yaw += 14 * (t.rnd() - 0.5); }                                  // no even row
t._boxes = null;
for (const p of t.put) if (/bluff|salt/.test(p.id)) p.with = "wash";

// ---- round the hull --------------------------------------------------------------------------------------------------------------------------------------------
for (const [id, e, n, y] of [["gabion", -51, 12, 100], ["sandbags", -50, 21, 60], ["drums", -34, 30, 0], ["crates", -31, 26, 20], ["pallet", -38, 28, 80], ["barrier", -10, 8, 40], ["wreck_cab", -52, 6, 120], ["generator", -40, 6.4, 0], ["ledge", -52, 26, 30], ["nest", -18, 34, 20], ["gabion", 12, 20, 40], ["riprap", -13, 21, 80], ["riprap", 11, 6, 300], ["lightmast", -44, 29, 120], ["roadlamp", -13, -7.6, 0], ["roadlamp", 13, 5, 180], ["kmpost", 17, -9, 0]]) t.want(id, e, n, y);

// ---- the store and its yard -------------------------------------------------------------------------------------------------------------------------------------
for (const [id, e, n, y] of [["fuelstand", 46, 32, 35], ["generator", 38, 28, 0], ["crates", 71, 20, 30], ["pallet", 74, 26, 10], ["freight", 54, 1, 80], ["drums", 60, 26.6, 0], ["wreck_truck", 82, 34, 40], ["lightmast", 77, 23, 220], ["gabion", 49, 0, 20], ["barrier", 81, -8, 100], ["towtruck", 88, 40, 220], ["sandbags", 41, 5, 250], ["tent_small", 37, 11, 80]]) t.want(id, e, n, y);

// ---- the raiders' camp in the shade, south-west ----------------------------------------------------------------------------------------------------------------------
for (const [id, e, n, y] of [["net", -66, -80, 0], ["tent", -68, -70, 90], ["tent", -46, -90, 0], ["mess", -44, -80, 90], ["campfire", -52, -70, 0], ["maptable", -66, -80, 0], ["generator", -60, -89, 90], ["drums", -70, -88, 0], ["crates", -46, -70, 10], ["nest", -36, -64, 40], ["sandbags", -58, -60, 10], ["gabion", -38, -88, 100], ["lightmast", -72, -64, 40], ["tent_small", -78, -78, 90]]) t.want(id, e, n, y);

// ---- the approaches ----------------------------------------------------------------------------------------------------------------------------------------------------
t.add("gate", -164, 95.8, 302); t.add("gate", 166, 95.9, 68);
t.flat(t.want("mast", 34, 18, 0), -6.4, -8, 6.4, 8);
const bunker = t.want("bunker", -165, 72, 300), tower = t.want("watchtower", 158, 78, 70);
t.flat(bunker, -8.2, -11.6, 8.2, 8.8);
for (const [id, e, n, y] of [["nest", -170, 88, 300], ["nest", -166, 108, 310], ["barrier", -176, 98, 300], ["barrier", -186, 114, 290], ["gabion", -160, 104, 30], ["wire_coil", -180, 88, 300], ["wire_coil", -183, 92, 300], ["trench", -180, 124, 310], ["trench", -177, 127, 310], ["wreck_side", -196, 100, 200], ["board_y2", -188, 126, 302], ["sign_bend", -156, 98, 300], ["sandbags", -90, 12, 300], ["barrier", -76, -9, 90],
  ["nest", 172, 88, 70], ["nest", 170, 108, 60], ["barrier", 178, 95, 60], ["barrier", 188, 109, 80], ["gabion", 162, 104, 340], ["wire_coil", 182, 92, 70], ["wire_coil", 184, 88, 70], ["trench", 184, 118, 60], ["trench", 181, 121, 60], ["wreck_truck", 200, 94, 160], ["board_y2", 192, 114, 68], ["sign_bend", 156, 88, 70], ["barrier", 122, 54, 20], ["gabion", 100, 26, 60], ["sandbags", 90, 4, 60]]) t.want(id, e, n, y);
for (const [id, e, n, y] of [["redstone_a", -116, 4, 20], ["redstone_b", 118, 8, 100], ["redstone_b", -62, 84, 40], ["redstone_a", 60, 76, 130], ["outcrop", -52, 62, 0], ["outcrop", 46, 58, 40], ["outcrop", -36, -34, 60], ["ledge", 30, -34, 20], ["outcrop", 70, -40, 100], ["ledge", -14, -70, 0], ["outcrop", -12, 60, 70], ["ledge", 30, 14, 80], ["gabion", 0, -44, 0], ["wreck_cab", 20, -62, 200]]) t.want(id, e, n, y);

// ---- whose it is ------------------------------------------------------------------------------------------------------------------------------------------------------------
for (const [e, n, y] of [[-14, 27, 0], [-42, 7, 0], [-70, -10, 80], [66, 22, 0], [74, -10, 280], [16, 7, 0], [-150, 82, 0], [146, 84, 0]]) t.want("flag", e, n, y);
for (const [e, n] of [[-20, -56], [-60, 45], [60, 45], [30, -56]]) t.want("flag_pennant", e, n, 0);

// ---- what lies about -----------------------------------------------------------------------------------------------------------------------------------------------------------
t.verge("guardrail", 7, west.filter((q) => q[0] < -100), { step: 4, off: 0.9, sides: [1] });
t.scatter(["outcrop", "ledge", "redstone_b", "outcrop"], 30, { room: 18, reach: 200, road: 2.5, where: (e, n) => Math.hypot(e, n) > 60 });

// ---- people --------------------------------------------------------------------------------------------------------------------------------------------------------------------
const c = t.points(hull, "capture")[0], w = t.points(store, "work")[0];
t.mark("capture", c.east, c.north, c.height); t.mark("counter", w.east, w.north, w.height); t.mark("spawn", 62, 32);
t.garrison([[-174, 82, 300], t.spot(bunker, "roof", 300, true), [172, 88, 70], t.spot(tower, "post.1", 70, true), t.spot(gauge, "post.1", undefined, true), t.spot(hull, "post.1", 180), [-32, 14.4, 270, 1.75],
  t.spot(store, "post.1", 125), [-18, 34, 20], t.spot(w_blind, "post.1", 90, true), [-36, -64, 40], [c.east + 1, c.north - 0.4, 90, 1.75]]);
t.worker("fitter", [t.spot(hull, "work.1").slice(0, 2)], { 0: ["repair", [-27, 19.4, 2]] });
t.worker("tech", [t.spot(gauge, "work.1").filter((_, i) => i < 2).concat(8.4)], { 0: ["operate", [24, 57, 9]] });
t.worker("stevedore", [[w.east, w.north, w.height]], { 0: ["service", [w.east + 1, w.north - 0.8, 3.6]] });
t.worker("loader", [[70, 14], [64, 7]], { 0: ["load", [71, 20, 3]], 1: ["deliver", [58, 13, 3]] });
t.worker("ranger", [[98, 88, 9.1], [98, 95.2, 9.1]], { 0: ["watch", [0, 20, 1]], 1: ["watch", [-60, 80, 3]] });
t.worker("rigger", [t.spot(shade, "work.1").slice(0, 2)], { 0: ["repair", [-59.6, -76, 1]] });
for (const [def, e, n, grade] of [["node.silica", 46, -112, 4], ["node.wreck", -60, 100, 3], ["node.sulfur", 100, -20, 4]]) t.nodes.push({ def, east: e, north: n, grade });

t.allow = [/^salt_pan .* over its floor/, /^bridge7 .* on a road/];                                         // a corner of the road over its rail
for (const p of t.put) { p.height = Math.round(p.height * 100) / 100; p.yaw = Math.round(p.yaw * 100) / 100; }
t.finish([-26, -5]);
