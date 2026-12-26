/**
 * Spindle, Y1: the high bridge between Sinter (L10) and Pollen (A9), after docs/visual/frontier/crossings. The
 * highway crosses a dry gorge 32 m up, on three great V trestles; the freight house and the counter are on the west
 * rim beside it. Below, on the floor of the wash, salvagers take a ship's turbine apart, and their canvas hall is the
 * capture point: down the stair tower under the west abutment, down the trail in the east wall, or up the wash.
 */
import { Crossing } from "./crossing.mjs";

const t = new Crossing("Y1", { seed: 57, above: /[.](truss12|end12|viaduct|gallery)$/ }), T = 32;
t.network();
t.rust = 190;
const [west, east] = t.lines.map((l) => l.points);
for (const l of t.lines.slice(0, 2)) l.points = [l.points[0], l.points[1], [Math.sign(l.points[0][0]) * 134, 1.5, T]];   // the deck is over this map
t.lines[2].points = t.lines[2].points.slice(0, 5);                        // from there it is the stair tower

// ---- ground: the gorge, the rims, a notch in the west wall for the stair -------------------------------------------------------------
t.pad(-184, -32, -150, 6, T, 1); t.pad(-146, -24, -119.6, 7, T, 2);
t.pad(119.6, -7, 146, 7, T, 2); t.pad(142, -28, 176, -6, T, 1);
t.pad(-187, 48, -161, 76, 34, 1);
const shores = [[-206, -76, 88], [-180, -84, 80], [-152, -78, 84], [-122, -85, 85], [-90, -84, 84], [-60, -85, 84], [-24, -84, 85], [10, -85, 84], [40, -84, 86], [70, -86, 84], [100, -80, 88], [128, -87, 80], [156, -80, 84], [180, -88, 78], [206, -82, 86]];      // north, west foot, east foot
t.cut.push({ polygon: [...shores.map(([n, w]) => [w, n]), ...shores.map(([n, , e]) => [e, n]).reverse()], depth: 0, wall: 0.95 });
t.cut.push({ polygon: [[-109.4, -23], [-84, -23], [-84, -5.6], [-109.4, -5.6]], depth: 0, wall: 4 });

// ---- ways: the trail in the east wall, the floor of the wash, the loops on the rims --------------------------------------------
const trail = t.road(3, [[82, -104, 0.2], [91, -84, 5.4], [99, -62, 11.6], [106, -40, 19.4], [115, -23, 26], [126, -12, 31.6], [136, -9, T]]);
t.road(2.5, [[21, -78, 0], [52, -78, 0], [70, -92, 0], [82, -104, 0.2]]);
t.road(6.6, [[-176, 6, T], [-168, -3, T], [-157, -4, T], [-150, -1, T]]);
t.lines.at(-1).main = true;

// ---- the bridge: 31 lengths of truss on three trestles; the stair tower and the gallery that leads to it ----------------------------
const step = 8 * 5000 / (5000 + T);                                          // 8 m up there are a little less down here
for (let i = 0; i < 31; i++) t.add("truss12", (i - 15) * step, 0, 90, T);
t.add("end12", -15.5 * step, 0, 90, T); t.add("end12", 15.5 * step, 0, 270, T);
for (const e of [-75, 0, 75]) t.add("viaduct", e, 0, 90, 0.2);
const stair = t.add("stair_tower", -97.9, -14, 90, 0); t.flat(stair, -4.4, -8.4, 4.4, 8.4, 4);
t.add("gallery", -122.25, -14, 90, T);
for (const p of t.put) p.with = "bridge";

// ---- the houses ------------------------------------------------------------------------------------------------------------------------
const freight = t.add("freight_house", -165, -17, 14, T);
const hall = t.add("salvage_hall", -54, -48, 0, 0);
const turbine = t.add("turbine", 32, -45, 180, 0);
t.keepDoors();
for (const [e, n] of [[-171.6, -4.4], [-160, -7.2]]) t.add("apron", e, n, 14, T);
const east_booth = t.add("shelter", 159, -19, 347, T);
t.add("gate", -194, 25.3, 299); t.add("gate", 192, 20.2, 60);
const mast = t.add("mast", -174, 62, 0, 34);
const hoist = t.add("hoist", 58, -52, 90, 0);
for (let i = 0; i < 7; i++) t.add("walk", -12 + 4 * i, -62, 90, 0.4);
t.add("walk_end", -14, -62, 90, 0.4); t.add("walk_end", 14, -62, 270, 0.4);

// ---- the walls of the gorge -----------------------------------------------------------------------------------------------------------------
// Buttresses that stand out of the slope, each somewhere else on it; none on the trail, the stair or under the bridge.
const foot = (n, side) => { const i = Math.max(1, shores.findIndex((q) => q[0] >= n)), [a, b] = [shores[i - 1], shores[i]], q = (n - a[0]) / (b[0] - a[0]), k = side < 0 ? 1 : 2; return [a[k] + (b[k] - a[k]) * q, (b[k] - a[k]) / (b[0] - a[0])]; };
const half = { gorge_a: 13, gorge_b: 9, gorge_c: 6, gorge_rim: 11 }, high = { gorge_a: 15, gorge_b: 11, gorge_c: 6, gorge_rim: 6 }, walls = [];
for (let i = 0; i < 900 && walls.length < 64; i++) {
  const side = t.rnd() < 0.5 ? -1 : 1, id = t.pick(["gorge_a", "gorge_a", "gorge_b", "gorge_c", "gorge_rim"]), n = -176 + 356 * t.rnd(), z = id === "gorge_rim" ? 27.5 : [0, 0, 2, 9, 14, 19][Math.floor(6 * t.rnd())], w = half[id], [e, lean] = foot(n, side);
  if (z + high[id] > 34 || Math.abs(n) < w + 9 || (side < 0 && n < 4 && n > -30 - w)) continue;
  let at = e;                                                                // where the slope passes its height, all along it
  while (Math.abs(at) < Math.abs(e) + 50 && Math.min(...[-0.6, 0, 0.6].map((q) => t.height(at, n + q * w))) < z) at += side * 0.5;
  if (Math.abs(at) > Math.abs(e) + 45) continue;
  if (trail.some((q) => side > 0 && Math.hypot(q[0] - at - 4, q[1] - n) < w + 6)) continue;
  if (walls.some((q) => q.side === side && Math.abs(q.n - n) < (q.w + w) * 0.62 && z < q.z + q.h * 0.8 && q.z < z + high[id] * 0.8)) continue;
  walls.push({ side, n, z, w, h: high[id] });
  t.add(id, at, n, -side * 90 - Math.atan(lean) * 180 / Math.PI + 10 * (t.rnd() - 0.5), z, { with: "bridge" });
}

// ---- the west rim: freight, the booth, the relay ------------------------------------------------------------------------------------------------
for (const [id, e, n, y, h] of [["freight", -182, -18, 100, T], ["freight", -178, -24, 14, T], ["crates", -151, -14, 20, T], ["pallet", -152.6, -18, 80, T], ["drums", -153, -22.6, 0, T], ["towtruck", -180, -6, 40, T], ["lightmast", -148, -18, 60, T], ["generator", -166, 58, 90, 34], ["fuelstand", -182, 54, 90, 34], ["sandbags", -166, 70, 40, 34], ["tent_small", -181, 70, 20, 34], ["crates", -167, 64, 80, 34], ["sandbags", -118.6, -19.4, 100, T], ["barrier", -146, -9, 80, T], ["gabion", -133, 9, 0, T], ["nest", -140, 11, 330, T], ["nest", -143, -13, 200, T]]) t.want(id, e, n, y, h);
t.flat(t.want("bunker", -206, 6, 285), -8.2, -11.6, 8.2, 8.8);
for (const [id, e, n, y] of [["nest", -207, 40, 290], ["barrier", -204, 26, 300], ["barrier", -214, 26, 280], ["wreck_truck", -226, 32, 110], ["trench", -214, 52, 300], ["trench", -212, 55.6, 300], ["wire_coil", -218, 24, 290], ["wire_coil", -219, 19, 285], ["board_y1", -232, 58, 292], ["sign_bridge", -188, 28, 292], ["gabion", -190, 33, 290]]) t.want(id, e, n, y);

// ---- the east rim ----------------------------------------------------------------------------------------------------------------------------------
for (const [id, e, n, y, h] of [["generator", 171, -20, 90, T], ["drums", 148.6, -15, 0, T], ["crates", 170, -14, 10, T], ["lightmast", 148, -12, 300, T], ["nest", 141, -11, 150, T], ["nest", 140, 11, 30, T], ["gabion", 133, 9, 0, T], ["barrier", 134, -9, 100, T], ["sandbags", 119, -14.6, 260, T]]) t.want(id, e, n, y, h);
for (const [id, e, n, y] of [["watchtower", 192, 0, 70], ["nest", 201, 34, 70], ["barrier", 202, 20, 60], ["barrier", 214, 26, 80], ["wreck_side", 222, 26, 250], ["trench", 208, 46, 60], ["trench", 206, 49.6, 60], ["wire_coil", 214, 18, 70], ["wire_coil", 215, 13, 75], ["board_y1", 232, 54, 68], ["sign_bridge", 180, 21, 68], ["gabion", 184, 25, 70]]) t.want(id, e, n, y);

// ---- the salvage floor ------------------------------------------------------------------------------------------------------------------------------
for (const [id, e, n, y] of [["bins", 21, -99, 0], ["bins", 21, -94.4, 180], ["casing", 34, -104, 60], ["casing", 44, -98, 20], ["casing", 8, -92, 100], ["casing", 66, -40, 330], ["crates", 47, -36, 0], ["pallet", 47, -40, 90], ["drums", 35, -71, 0], ["fuelstand", 40, -66, 180], ["canopy", 24, -70, 180], ["generator", 8, -76, 90], ["lightmast", 16, -34, 200], ["lightmast", 52, -68, 320], ["freight", 70, -58, 90], ["freight", 66, -66, 60], ["towtruck", 4, -108, 250],
  ["canopy", -60, -104, 0], ["tent", -72, -102, 90], ["tent", -48, -104, 0], ["mess", -56, -92, 0], ["campfire", -48, -92, 0], ["maptable", -63, -93, 0], ["net", -63, -93, 0], ["crates", -71, -92, 80], ["drums", -40, -100, 0], ["generator", -78, -110, 0], ["lightmast", -40, -88, 40],
  ["crates", -30, -44, 20], ["pallet", -30, -40, 60], ["freight", -28, -54, 100], ["drums", -68, -33, 0], ["lightmast", -69, -24, 60], ["gabion", -30, -66, 160], ["wreck_cab", -30, -92, 30], ["crates", -74, -44, 100], ["tent_small", -84, -62, 90]]) t.want(id, e, n, y, 0);
// What hides whoever comes: at the foot of the stair, along the wash from north and south, at the trail.
for (const [id, e, n, y] of [["sandbags", -78, -16, 270], ["gabion", -72, -26, 20], ["barrier", -64, -30, 80], ["redstone_b", -48, 44, 20], ["outcrop", -44, 8, 60], ["outcrop", -30, -20, 100], ["ledge", 30, -14, 40], ["redstone_a", 52, 34, 100], ["outcrop", 38, 14, 0], ["nest", -20, -30, 10], ["nest", 28, -24, 0], ["gabion", -38, -30, 0], ["outcrop", -8, -118, 60], ["nest", -40, -122, 190], ["nest", 36, -122, 170], ["barrier", 74, -84, 60], ["gabion", 60, -93, 100], ["outcrop", 84, -120, 30], ["redstone_a", -52, -150, 60], ["redstone_b", 48, -156, 160], ["ledge", -4, -140, 80], ["wreck_side", 20, -128, 40], ["board_y1", 2, -158, 190], ["wreck_truck", -26, 26, 70], ["ledge", -60, 14, 0], ["outcrop", 62, -10, 20]]) t.want(id, e, n, y);

// ---- whose it is ----------------------------------------------------------------------------------------------------------------------------------------
for (const [e, n, y, h] of [[-128, -9, 90, T], [-150, -9, 90, T], [128, 9, 90, T], [150, -9, 90, T], [-34, -34, 0, 0], [-76, -40, 0, 0], [-36, -62, 0, 0], [46, -31, 0, 0]]) t.want("flag", e, n, y, h);
for (const [e, n, h] of [[-88, -7.4, 0], [-26, -80, 0], [-44, -35, 0], [79, -98, 0.2]]) t.want("flag_pennant", e, n, 0, h);

// ---- lamps, rails, rocks -----------------------------------------------------------------------------------------------------------------------------------
t.verge("roadlamp", 12, [[-132, 1, 0], [-181, 18, 0]], { step: 24, off: 1.6 }); t.verge("roadlamp", 12, [[132, 1, 0], [176, 11, 0]], { step: 24, off: 1.6 });
t.verge("guardrail", 12, west.filter((q) => Math.hypot(q[0], q[1]) > 134), { step: 4, off: 0.9, sides: [1] });
t.scatter(["outcrop", "ledge", "redstone_b"], 16, { room: 22, reach: 190, road: 3, where: (e, n) => Math.abs(e) < 74 && (n > 14 || n < -112) });
t.scatter(["ledge", "outcrop"], 22, { room: 16, reach: 225, road: 3, where: (e) => Math.abs(e) > 134 });

// ---- people --------------------------------------------------------------------------------------------------------------------------------------------------
const c = t.points(hall, "capture")[0], w = t.points(freight, "work")[0];
t.mark("capture", c.east, c.north, c.height); t.mark("counter", w.east, w.north, w.height); t.mark("spawn", -170, -34);
t.garrison([[-140, 11, 330, T], [-143, -13, 250, T], t.spot(freight, "post.1", undefined, true), [141, -11, 120, T], [140, 11, 60, T],
  t.spot(hall, "post.1", 270), t.spot(turbine, "post.1", undefined, true), [-51.4, -44, 0, 0.1], [-78, -18.1, 300, 0], [-20, -30, 10, 0], [-40, -122, 190], [36, -122, 170]]);
t.worker("fitter", [t.spot(turbine, "work.1").slice(0, 2)], { 0: ["repair", [32 + 6.4, -45, 2]] });
t.worker("rigger", [t.spot(hoist, "work.1").slice(0, 2)], { 0: ["operate", [58, -52, 3]] });
t.worker("stevedore", [[w.east, w.north, w.height]], { 0: ["service", [w.east + 0.4, w.north - 1.6, T + 1]] });
t.worker("loader", [[-176, -9, T], [-166, -2.4, T]], { 0: ["load", [-181, -18, T + 1]], 1: ["deliver", [-168, -14, T + 1]] });
t.worker("tech", [t.spot(hall, "work.1").slice(0, 2).concat(0.1)], { 0: ["repair", [-66.6, -54, 1]] });
t.worker("ranger", [[-125, -14, T], [-112, -14, T]], { 0: ["watch", [-54, -48, 5]], 1: ["watch", [0, -60, 0]] });
for (const [def, e, n, grade] of [["node.wreck", 30, -112, 4], ["node.ore.iron", -56, 60, 4], ["node.silica", 60, 66, 3]]) t.nodes.push({ def, east: e, north: n, grade });

t.allow = [/^viaduct .* on a road/];                                              // it carries the highway
t.finish([-21, -76]);
