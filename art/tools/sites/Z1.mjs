/**
 * Reed Gate, Z1: the freight dock on the highway between Seed (A10) and Breakers (C9), after docs/visual/frontier/crossings.
 * 290 m of causeway cross a reed lake seven metres up; north of it stands a deck of 160 by 80 m on piles, with the
 * freight hall, its yard and a yellow crane. Trucks turn off the highway into a loop round the hall and trade at the
 * counter between its bays. The relay behind the loop is the capture point: by its front or its side door from the loop, or
 * by its back door from the reed walk that comes in from Fir Saddle (Z0). A low walk south of the highway joins both banks.
 */
import { Crossing } from "./crossing.mjs";

const t = new Crossing("Z1", { seed: 113 }), D = 7, W = 2;
t.network();
const [west, east] = t.lines.map((l) => l.points);

// ---- the lake: a deep middle, and the shallows where the reeds stand ---------------------------------------------------------------------------
const wshore = [[-122, -186], [-137, -162], [-141, -138], [-130, -114], [-107, -90], [-101, -66], [-110, -42], [-122, -20], [-130, 6], [-135, 30], [-141, 54], [-142, 78], [-135, 102], [-126, 126], [-140, 150], [-150, 174], [-160, 198], [-178, 222], [-203, 246], [-227, 270], [-245, 294], [-259, 318], [-275, 342], [-294, 366], [-319, 390], [-340, 414], [-358, 438]];
const eshore = [[-128, 460], [-93, 436], [-73, 412], [-60, 388], [-49, 364], [-32, 340], [-13, 316], [6, 292], [23, 268], [31, 244], [41, 220], [58, 196], [116, 182], [134, 162], [138, 144], [134, 124], [138, 100], [135, 76], [136, 52], [130, 28], [126, 4], [122, -20], [128, -44], [125, -68], [129, -92], [135, -116], [143, -140], [136, -164]];
const deep = (l, by) => l.filter((q) => q[1] < 440 && q[1] > -170).map(([e, n], i) => [e + by + 9 * Math.sin(i * 1.7), n]);
t.cut.push({ polygon: [...deep(wshore, 46), ...deep(eshore, -50)].map((q) => q.map(Math.round)), depth: -3, wall: 0.35, water: 0 });
t.cut.push({ polygon: [...wshore, ...eshore], depth: -0.7, wall: 0.35, water: 0 });
t.pad(-193, 3, -167, 18, 6); t.pad(168, -18, 192, -2, 6);

// ---- the causeway: 18 lengths, three of them open to the deck, one before the back door of the hall; the deck --------------------------------------------------------------------------
for (let i = 0; i < 18; i++) t.add(i === 4 || i === 10 || i === 13 ? "viaduct_open" : "viaduct_low", -136 + 16 * i, 0, 90, D, { with: "dock" });
t.add("end12", -144, 0, 90, D, { with: "dock" }); t.add("end12", 144, 0, 270, D, { with: "dock" });
for (let i = 0; i < 10; i++) for (let k = 0; k < 5; k++) t.add("deck_piles", -72 + 16 * i, 14.68 + 16 * k, 0, D, { with: "dock" });
const N = 6.68 + 80;
for (let i = 0; i < 10; i++) t.add(i === 2 ? "deck_rail_gate" : "deck_rail", -72 + 16 * i, N - 0.3, 0, D, { with: "dock" });
for (let k = 0; k < 5; k++) { t.add("deck_rail", -79.7, 14.68 + 16 * k, 270, D, { with: "dock" }); t.add(k === 1 ? "deck_rail_gate" : "deck_rail", 79.7, 14.68 + 16 * k, 90, D, { with: "dock" }); }
t.add("deck_stair", -40, N - 0.1, 0, D, { with: "dock" }); t.add("deck_stair", 79.9, 30.68, 90, D, { with: "dock" });
for (const l of [[[-66, 0, D], [-66, 48, D], [-60, 54, D], [60, 54, D], [66, 48, D], [66, 0, D]]]) { t.known(6.6, l); t.lines.at(-1).main = true; }
t.known(6, [[-1, 50, D], [-1, 34.4, D]]);                                      // for a truck, back to the bays

// ---- the reed walk from Fir Saddle, the low walk south of the causeway, the way under it ----------------------------------------------------------
/** ends: true for a landing there too, "meets" where it ends at the landing of another. */
function walkway(points, ends = [false, false]) {
  points.forEach(([e, n], i) => {
    const b = points[i + 1], a = points[i - 1];
    if ((a && b) || ends[i ? 1 : 0] === true) { const [p, q] = [a ?? [e, n], b ?? [e, n]]; t.add("boardwalk_joint", e, n, e === 92 ? 0 : Math.atan2(q[0] - p[0], q[1] - p[1]) * 180 / Math.PI, W, { with: "dock" }); }
    if (!b) return;
    const d = Math.hypot(b[0] - e, b[1] - n), s0 = a || ends[0] ? 1.5 : 0, s1 = points[i + 2] || ends[1] ? 1.5 : 0, k = Math.ceil((d - s0 - s1 - 0.6) / 12), yaw = Math.atan2(b[0] - e, b[1] - n) * 180 / Math.PI;
    for (let j = 0; j < k; j++) { const c = (s0 + 6 + (k < 2 ? 0 : (d - s0 - s1 - 12) * j / (k - 1))) / d; t.add("boardwalk_long", e + (b[0] - e) * c, n + (b[1] - n) * c, yaw, W - 0.015 * (j % 2), { with: "dock" }); }
  });
  t.known(2, points.map((p) => [...p, W]));
}
walkway([[-40, 98.6], [-12, 118], [38, 126], [92, 130], [143.6, 136.4]], ["meets", false]);
t.add("boardwalk_joint", -40, 98.6, 0, W, { with: "dock" });
walkway([[-128, -27], [-77, -44], [29, -44], [92, -27], [132, -25.4]]);
walkway([[92, 30.7], [92, -27]], [true, "meets"]);
t.road(2.5, [[-127, -27.4, 2], [-138, -20, 4], [-157, -8, 6.9]]); t.road(2.5, [[131.6, -25.4, 2], [143, -15, 4.8], [157, -11, 6.2], [164, 4, 6.9]]);

// ---- the hall, the crane, the pump house, the relay -----------------------------------------------------------------------------------------------
const hall = t.add("reed_hall", 6, 21.6, 0, D), crane = t.add("jib_crane", 51, 27, 312, D);
const pump = t.add("shed", -5, 72, 180, D), relay = t.add("relay_control", 36, 68, 180, D);
t.keepDoors();
const P = (list) => { for (const [id, e, n, y] of list) t.want(id, e, n, y, D); };
P([["mast", 56, 72, 0], ["generator", 49, 79, 90], ["ball_tanks", 14, 74, 0], ["ball_tanks", 20, 74, 0], ["lightmast", -24, 47, 140], ["lightmast", 33, 47, 220], ["lightmast", -76, 62, 120], ["lightmast", 76, 62, 240],
  ["hoist", -28, 28, 0], ["crates", -20, 30, 0], ["crates", -20, 34, 90], ["pallet", -34, 45, 10], ["drums", -20, 12, 0], ["generator", -26, 14, 90],
  ["freight", -54, 14, 0], ["freight", -54, 20, 90], ["freight", -48, 27, 0], ["freight", -56, 33, 90], ["crates", -44, 18, 20], ["pallet", -42, 33, 0], ["crates", -50, 40, 60], ["freight", -40, 42, 90], ["pallet", -36, 22, 40], ["barrier", -60, 44, 90],
  ["freight", 36, 14, 90], ["crates", 40, 40, 10], ["pallet", 34, 38, 50], ["freight", 47, 43, 80], ["drums", 60, 14, 0], ["crates", 58, 38, 30], ["pallet", 44, 13, 0], ["towtruck", -46, 64, 80], ["wreck_cab", 73, 14, 30], ["sandbags", 9, 47.6, 0], ["gabion", 22, 47, 0], ["sandbags", -55, 62, 180], ["nest", -47, 76, 0], ["sandbags", -32, 72, 60], ["crates", -30, 80, 20], ["pallet", -52, 82, 0], ["freight", -68, 72, 0], ["freight", -66, 80, 90], ["gabion", 70, 38, 90], ["nest", 72, 24, 90], ["sandbags", 32, 83, 0], ["gabion", 45, 83.6, 0], ["sandbags", 27, 59.6, 0], ["barrier", 49, 61, 0], ["bins", -20, 60, 180], ["tent", -72, 40, 90], ["tent", -72, 30, 90], ["campfire", -74, 22, 0], ["mess", -74, 14, 0], ["struct.wild.woodpile", 70, 68, 90]]);
t.want("roadlamp", -153, 6.4, 180); t.want("roadlamp", 153, -6.4, 0);

// ---- the approaches ----------------------------------------------------------------------------------------------------------------------------------
t.add("gate", -206, -27.6, 55, t.height(-206, -27.6)); t.add("gate", 208, 36.3, 233, t.height(208, 36.3));
const wn = t.want("nest", -214, -26, 240), en = t.want("nest", 210, 54, 57), bunker = t.want("bunker", -199, -4, 240), tower = t.want("watchtower", 196, 48, 60);
t.flat(bunker, -8.2, -11.6, 8.2, 8.8);
const wsh = t.want("shelter", -180, 9, 140), esh = t.want("shelter", 180, -11, 320);
for (const [id, e, n, y] of [["nest", -210, -46, 240], ["barrier", -220, -52, 240], ["barrier", -232, -52, 230], ["wire_coil", -224, -30, 240], ["wire_coil", -228, -58, 240], ["wreck_truck", -236, -34, 30], ["board_z1", -230, -60, 240], ["sign_bend", -196, -36, 241], ["gabion", -188, -4, 60], ["trench", -214, -12, 240], ["trench", -211, -8, 240], ["fuelstand", -172, 14, 0], ["drums", -188, 16, 0], ["gabion", -166, -20, 60], ["barrier", -160, 4, 80], ["sandbags", -152, -12, 250], ["crates", -170, 6, 20],
  ["nest", 214, 26, 57], ["barrier", 226, 62, 60], ["barrier", 228, 44, 50], ["wire_coil", 226, 44, 57], ["wire_coil", 230, 64, 57], ["wreck_cab", 238, 48, 200], ["board_z1", 230, 70, 57], ["sign_bend", 190, 31, 57], ["trench", 216, 62, 57], ["trench", 213, 66, 57], ["generator", 190, -14, 0], ["drums", 172, -6, 0], ["gabion", 168, 24, 60], ["barrier", 164, 10, 80], ["sandbags", 154, 12, 70], ["crates", 170, -14, 20], ["gabion", 158, 146, 60], ["sandbags", 149, 151, 45], ["nest", 152, 129, 45]]) t.want(id, e, n, y);

// ---- whose it is ---------------------------------------------------------------------------------------------------------------------------------------
P([["flag", -58, 10, 0], ["flag", 60, 10, 0], ["flag", 24, 40, 0], ["flag", -16, 40, 0], ["flag", -34, 82, 0], ["flag", 76, 36, 0]]);
for (const [e, n] of [[-200, -13], [200, 44], [-156, 8], [150, -22], [148, 143], [-134, -30], [132, -32]]) t.want("flag", e, n, 0);

// ---- reeds in the shallows, trees and stones on the banks ----------------------------------------------------------------------------------------------
const wet = (e, n) => { const g = t.height(e, n); return g < 0.15 && g > -1.1; }, off = (e, n) => t.toRoad(e, n) > 2.4;
let reeds = 0;
for (let i = 0; i < 9000 && reeds < 88; i++) {
  const e = -145 + 290 * t.rnd(), n = -110 + 260 * t.rnd();
  if (!wet(e, n) || !off(e, n) || (Math.abs(n) < 9 && Math.abs(e) < 146) || t.planted.some((q) => Math.hypot(q[0] - e, q[1] - n) < 6.2)) continue;
  t.add(t.rnd() < 0.42 ? "reeds_flower" : "reeds", e, n, Math.floor(t.rnd() * 360), 0, { with: "dock" }); t.planted.push([e, n]); reeds++;
}
t.scatter(["struct.wild.outcrop_moss", "struct.wild.stones_moss", "struct.assembly.fir_b", "struct.assembly.shrub"], 40, { room: 12, reach: 235, road: 2, where: (e, n) => t.height(e, n) > 1 && Math.abs(e) > 120 });

// ---- people -----------------------------------------------------------------------------------------------------------------------------------------------
const c = t.points(relay, "capture")[0], w = t.points(hall, "work").find((q) => q.name === "work.1");
t.mark("capture", c.east, c.north, c.height); t.mark("counter", w.east, w.north, w.height); t.mark("spawn", -26, 69, D);
t.garrison([[wn.east, wn.north, 240], t.spot(bunker, "roof", 240, true), [en.east, en.north, 57], t.spot(tower, "post.1", 57, true), t.spot(hall, "post.1", 0, true), t.spot(hall, "post.2", undefined), [c.east + 2.4, c.north - 1.6, 180, c.height],
  [-46.9, 75.4, 0, D], [72, 24, 90, D], [-63, 8, 180, D, true], [33, 80.4, 0, D], [-77, -44, 180, W]]);
t.worker("stevedore", [[w.east, w.north, w.height]], { 0: ["service", [w.east - 1, w.north, 8]] });
t.worker("loader", [[-8, 38, D], [-19, 38, D]], { 0: ["load", [-5, 30, 8]], 1: ["deliver", [-20, 34, 8]] });
t.worker("rigger", [t.spot(crane, "work.1").slice(0, 2).concat(D)], { 0: ["operate", [51, 27, 9]] });
t.worker("tech", [[...t.spot(hall, "work.2").slice(0, 2), D + 0.08]], { 0: ["operate", [t.points(hall, "work").find((q) => q.name === "work.2").east, 32, 8]] });
t.worker("fitter", [[17, 66.6, D]], { 0: ["repair", [20, 72, 8]] });
t.worker("ranger", [[-11, 118.1, W], [30, 124.7, W]], { 0: ["watch", [40, 60, 8]], 1: ["watch", [137, 135, 3]] });
for (const [def, e, n, grade] of [["node.resin", -168, 48, 4], ["node.silica", 170, -48, 4], ["node.wreck", 150, 60, 3]]) t.nodes.push({ def, east: e, north: n, grade });

t.allow = [/ranger: nobody can stand at/, /^(viaduct_\w+|end12|deck_\w+|boardwalk_\w+|crates) at \S+ \S+ stands on a road/];             // the ways are on them
t.finish([-60, 54]);
