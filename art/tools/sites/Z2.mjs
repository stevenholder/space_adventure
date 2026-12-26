/**
 * Salt Marsh, Z2: the levee road between Silt Yard (A3) and Bell Sound (C4), after docs/visual/frontier/crossings. The
 * road runs on a bank of stones four metres over a tidal marsh, with the sluice under its bend. The tide hut stands on
 * piles beside it and is the capture point: over its gangway, up the stair out of the marsh, or through the hatch from
 * below. Two plank walks go round, north and south, down among the reeds; the shed with the bay is west of the marsh.
 */
import { Crossing } from "./crossing.mjs";
import { along, turn } from "./town.mjs";

const t = new Crossing("Z2", { seed: 131 }), H = 4, W = 2;
t.open = 175;
t.network();
const [west, east] = t.arms();

// ---- the marsh on both sides of the bank, its channels, the pool below the sluice ---------------------------------------------------------------------
t.cut.push({ polygon: [[-137, 54], [-134, 49], [-89, -8], [-53, -17], [-5, 11.5], [2, 9.6], [62, -6.4], [70, -2], [74, 28], [98, 40], [106, 14], [139, 73], [150, 92], [126, 124], [90, 140], [48, 132], [6, 140], [-34, 128], [-72, 138], [-108, 122], [-120, 96], [-134, 78]], depth: 0.6, wall: 0.6 });
t.cut.push({ polygon: [[-112, -23], [-105, -28.6], [-53, -46], [-45, -44], [3, -11.4], [69, -28.8], [77, -27], [123, 0], [134, -24], [152, -58], [138, -92], [104, -118], [66, -112], [24, -130], [-20, -118], [-62, -132], [-104, -116], [-122, -92], [-136, -66], [-128, -40]], depth: 0.6, wall: 0.6 });
t.brook([[58, 128], [26, 100], [48, 68], [26, 42], [-14, 30], [-34, 0]], [20, 15, 15, 14, 12, 9], -1, 0, 0.6);
t.brook([[-124, 80], [-98, 82], [-72, 94], [-44, 88]], [14, 13, 12, 8], -1, 0, 0.6);
t.brook([[-112, -106], [-84, -104], [-56, -90], [-20, -100], [16, -68], [54, -84], [104, -62], [146, -76]], [15, 14, 16, 14, 14, 16, 15, 20], -1, 0, 0.6, [[2, [[-60, -84], [-68, -70], [-52, -58], [-50, -47]], [10, 10, 13, 19]]]);   // its arm comes from the sluice
t.pad(-168, -14, -130, 22, H); t.pad(80, 1, 100, 26, H); t.pad(150, 24, 174, 48, H);

// ---- ways: into the yard of the shed, down to the plank walks ---------------------------------------------------------------------------------------------
t.road(6.6, [[-137, 35.6, H], [-139, 24, H], [-134, 14, H], [-124, 6, H], [-116, 3, H]]);
t.lines.at(-1).main = true;
/** ends: true for a landing there too. */
function walkway(points, ends = [false, false]) {
  points.forEach(([e, n], i) => {
    const b = points[i + 1], a = points[i - 1];
    if ((a && b) || ends[i ? 1 : 0]) { const [p, q] = [a ?? [e, n], b ?? [e, n]]; t.add("boardwalk_joint", e, n, e === -91 ? 0 : Math.atan2(q[0] - p[0], q[1] - p[1]) * 180 / Math.PI, W, { with: "walk" }); }
    if (!b) return;
    const d = Math.hypot(b[0] - e, b[1] - n), s0 = a || ends[0] ? 1.5 : 0, s1 = points[i + 2] || ends[1] ? 1.5 : 0, k = Math.ceil((d - s0 - s1 - 0.6) / 12), yaw = Math.atan2(b[0] - e, b[1] - n) * 180 / Math.PI;
    for (let j = 0; j < k; j++) { const c = (s0 + 6 + (k < 2 ? 0 : (d - s0 - s1 - 12) * j / (k - 1))) / d; t.add("boardwalk_long", e + (b[0] - e) * c, n + (b[1] - n) * c, yaw, W - 0.015 * (j % 2), { with: "walk" }); }
  });
  t.known(2, points.map((p) => [...p, W]));
}
walkway([[-99.8, -28.4], [-91, -62], [-26, -82], [16, -44], [70.6, -53], [71.4, -26.6]]);
walkway([[-135.4, 48.2], [-94, 52], [-44, 18], [-5.4, 8.2]]);
t.road(2.5, [[-102, -20, H], [-99.8, -28.2, W]]); t.road(2.5, [[71.2, -20, H], [71.4, -26.8, W]]);
t.road(2.5, [[-142, 45, H], [-135.6, 48.2, W]]); t.road(2.5, [[-1, 1, H], [-5.2, 8, W]]); t.road(2.5, [[52, -14, H], [55.5, -4.8, W], [58, 1, 0.7]]);

// ---- the hut, the sluice, the shed -------------------------------------------------------------------------------------------------------------------------------
const hut = t.add("tide_hut", 20.6, 8.6, 195, H, { with: "walk" }), sluice = t.add("sluice", -50, -42, 180, H, { with: "walk" });
const shed = t.add("shed", -148, 3, 57, H);
t.keepDoors();
{ const b = t.points(shed, "bay")[0], [x, z] = turn(57, 0, 10); t.add("apron", b.east + x, b.north + z, 57, H + 0.02); }

// ---- stones along both sides of the bank ------------------------------------------------------------------------------------------------------------------------------
const line = [...west, ...[...east].reverse().slice(1)];
for (const side of [1, -1]) for (const [e, n, , yaw] of along(line, 7.8)) {
  if (e < -132 || e > 122) continue;
  const [x, z] = turn(yaw, side * 6.9, 0), a = e + x, b = n + z, g = t.height(a, b);
  if (t.lines.every((l, i) => i < 2 || along(l.points, 1).every((q) => Math.hypot(q[0] - a, q[1] - b) > 4.6)) && Math.hypot(a - 17, b + 2) > 9 && !(side === 1 && Math.abs(a + 50) < 17) && g < 3.7) t.add("riprap", a, b, yaw + 90 * side + 90, Math.min(g, 2.9) - 0.1, { with: "bank" });
}

// ---- the hut's surroundings, the crab pots, the hide -----------------------------------------------------------------------------------------------------------------------
const M = 0.62;
for (const [id, e, n, y, h] of [["skiff", 6, 24, 60, 0.1], ["skiff", -70, 22, 200], ["skiff", -62, 14, 170], ["crab_pots", -78, 28, 40], ["crab_pots", -70, 14, 100], ["crab_pots", -84, 34, 10], ["crab_pots", 2, 21, 60], ["struct.wild.fishrack", -80, 18, 30], ["struct.wild.hide", 41, -34, 200], ["struct.wild.fishrack", 34, 24, 80], ["skiff", 58, -62, 120, 0.1]]) t.want(id, e, n, y, h ?? Math.max(M, t.height(e, n)));
for (const [id, e, n, y] of [["sandbags", 5, 5.4, 195], ["barrier", 34, -4.6, 195], ["crates", 30, -15.2, 105], ["gabion", 8, -7.6, 105], ["gabion", -60, -28.4, 110], ["generator", -40, -35, 55], ["barrier", -66, -36.2, 108], ["drums", -34, -28.4, 60], ["roadlamp", 12, -8.6, 15], ["roadlamp", -56, -29, 200], ["roadlamp", -28, -14.6, 325]]) t.want(id, e, n, y, H, 0.1, 0.1);

// ---- the yard of the shed; the relay; the shelter in the east --------------------------------------------------------------------------------------------------------------------
for (const [id, e, n, y] of [["fuelstand", -158, 18, 57], ["ball_tanks", -164, 10, 60], ["crates", -141, 17, 20], ["pallet", -146, 16, 57], ["drums", -148, 19, 0], ["generator", -161, -6, 57], ["towtruck", -118, -12, 330], ["lightmast", -152, 24, 150], ["freight", -138, -9, 57], ["crates", -134, -12, 10], ["wreck_cab", -166, 0, 20], ["sandbags", -128, 26, 60], ["gabion", -122, -8, 150],
  ["mast", 90, 12, 0], ["generator", 83, 6, 90], ["tent", 86, 21, 90], ["tent", 94, 22, 270], ["campfire", 90, 24, 0], ["crates", 97, 6, 20], ["nest", 82, 14, 270], ["sandbags", 101, 14, 60], ["maptable", 97, 13, 90], ["drums", 82, 23, 0], ["gabion", 78, -4, 60],
  ["canopy", 163, 42, 57], ["tent", 168, 30, 240], ["mess", 160, 30, 60], ["crates", 154, 33, 10], ["generator", 171, 38, 60], ["sandbags", 150, 38, 300], ["wreck_truck", 146, 24, 30], ["tent_small", 156, 25, 200]]) t.want(id, e, n, y);
const shelter = t.want("shelter", 134, 16, 300);

// ---- the approaches ---------------------------------------------------------------------------------------------------------------------------------------------------------------------
t.add("gate", -176, 69.3, 126); t.add("gate", 176, 88, 233);
t.flat(shelter, -8.4, -10, 8.4, 10);
const wn = t.want("nest", -184, 66, 306), en = t.want("nest", 183, 84, 53), bunker = t.want("bunker", -166, 78, 306), tower = t.want("watchtower", 160, 88, 53); t.flat(bunker, -8.2, -11.6, 8.2, 8.8);
for (const [id, e, n, y] of [["nest", -180, 80, 306], ["barrier", -190, 72, 300], ["barrier", -190, 86, 310], ["wire_coil", -194, 68, 306], ["wire_coil", -192, 92, 306], ["wreck_side", -204, 78, 100], ["board_z2", -196, 94, 306], ["sign_bend", -166, 66, 306], ["gabion", -160, 48, 120], ["gabion", -150, 60, 130], ["trench", -178, 92, 306], ["trench", -175, 96, 306], ["barrier", -152, 42, 306], ["sandbags", -118, 16, 330],
  ["nest", 180, 100, 53], ["barrier", 188, 90, 60], ["barrier", 190, 106, 50], ["wire_coil", 194, 92, 53], ["wire_coil", 192, 110, 53], ["wreck_cab", 204, 100, 200], ["board_z2", 194, 114, 53], ["sign_bend", 166, 74, 53], ["gabion", 158, 66, 60], ["gabion", 148, 78, 50], ["trench", 178, 108, 53], ["trench", 175, 112, 53], ["barrier", 142, 46, 30], ["sandbags", 124, 34, 30], ["sandbags", 108, -4, 60], ["barrier", 56, -20, 105]]) t.want(id, e, n, y);

// ---- whose it is ------------------------------------------------------------------------------------------------------------------------------------------------------------------------
for (const [e, n, y] of [[28.6, -3.4, 0], [6, 3.4, 0], [-60, -40, 0], [-36, -32, 0], [-128, 32, 0], [104, 8, 0], [-160, 66, 0], [160, 80, 0]]) t.want("flag", e, n, y);
for (const [e, n] of [[-96, 56], [-88, -58], [74, -56], [14, -40]]) t.want("flag_pennant", e, n, 0);

// ---- reeds and stones in the marsh ----------------------------------------------------------------------------------------------------------------------------------------------------------
let reeds = 0;
for (let i = 0; i < 12000 && reeds < 105; i++) {
  const r = 150 * Math.sqrt(t.rnd()), q = 2 * Math.PI * t.rnd(), e = r * Math.sin(q), n = r * Math.cos(q), g = t.height(e, n);
  if (g > 1.1 || g < -0.5 || t.toRoad(e, n) < 2.6 || Math.hypot(e - 20, n - 8) < 13 || t.put.some((p) => /skiff|crab|fish|hide|flag/.test(p.id) && Math.hypot(p.east - e, p.north - n) < 5) || t.planted.some((p) => Math.hypot(p[0] - e, p[1] - n) < 6.6)) continue;
  t.add(t.rnd() < 0.25 ? "reeds_flower" : "reeds", e, n, Math.floor(t.rnd() * 360), g, { with: "walk" }); t.planted.push([e, n]); reeds++;
}
t.scatter(["struct.wild.stones", "struct.assembly.shrub", "struct.wild.outcrop"], 26, { room: 14, reach: 215, road: 2, where: (e, n) => t.height(e, n) > 2.6 });

// ---- people -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
const c = t.points(hut, "capture")[0], w = t.points(shed, "work")[0];
t.mark("capture", c.east, c.north, c.height); t.mark("counter", w.east, w.north, w.height); t.mark("spawn", -138, -17);
t.garrison([[wn.east, wn.north, 306], t.spot(bunker, "roof", 306, true), [en.east, en.north, 53], t.spot(tower, "post.1", 53, true), t.spot(hut, "post.1", 195), t.spot(hut, "roof", 15, true), [21.6, 6, 195, c.height],
  t.spot(sluice, "work.1", 180), t.spot(shed, "post.1", 57, true), [82, 14, 270], [-91, -62, 180, W], t.spot(shelter, "post.1", 300)]);
const s = (p, name, h) => { const q = t.points(p, name.split(".")[0]).find((v) => v.name === name); return [q.east, q.north, h ?? q.height]; };
t.worker("tech", [s(hut, "work.1")], { 0: ["operate", [s(hut, "work.1")[0] - 1, s(hut, "work.1")[1], 6]] });
t.worker("stevedore", [[w.east, w.north, w.height]], { 0: ["service", [w.east + Math.sin(w.yaw * Math.PI / 180), w.north + Math.cos(w.yaw * Math.PI / 180), 5]] });
t.worker("loader", [[-141, 13.6, H], [-131, 14, H]], { 0: ["load", [-141, 17, 5]], 1: ["deliver", [-120, 6, 5]] });
t.worker("fitter", [[-157, 15, H]], { 0: ["repair", [-158, 18, 5]] });
t.worker("sampler", [[-74, 24, M]], { 0: ["repair", [-78, 28, 1]] });
t.worker("ranger", [[-44, 18, W], [-60, 29, W]], { 0: ["watch", [20, 8, 6]], 1: ["watch", [-70, 60, 2]] });
for (const [def, e, n, grade] of [["node.silica", -122, 106, 4], ["node.silica", 122, -112, 4], ["node.carbon", -146, -60, 3]]) t.nodes.push({ def, east: e, north: n, grade });

t.allow = [/^boardwalk_joint .* on a road/];                                      // the walks are on them
t.finish([-26, -18]);
