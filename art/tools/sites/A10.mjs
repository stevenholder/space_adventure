/**
 * Seed, the Assembly's outpost before Reed Gate (docs/visual/frontier/posts, layouts.json "A10"): a lit glasshouse of
 * seeds on a shore of reeds, a jade ring over the road, living walls on the land side and a walk on piles behind it all.
 *
 * node art/tools/sites/A10.mjs [--ground=<file of heights>] [--force]
 */
import { Town, along } from "./town.mjs";
import { edges } from "./edges.mjs";

const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}`))?.split("=")[1] ?? (process.argv.includes(`--${k}`) ? "yes" : null);
const t = new Town("A10", "assembly", { r: 140, floor: ["verge_long", "verge", "verge_half", "verge_slim", "verge_patch", "yard", "yard_half", "boardwalk", "boardwalk_bend", "boardwalk_tee", "pad"], seed: 1010 });
t.allow = [/^checkpoint .* stands on a road/];
t.probe = "fir_b";
t.pad(-62, -40, 62, 60, 0);
t.network(); t.gates = [];                                // town.mjs drives the trucks itself, over the open ground too
t.read(arg("ground"));
// The lake comes in from the south; a pool lies outside the wall in the north-east.
const ragged = (pts, k = 5) => pts.flatMap((a, i) => { const b = pts[(i + 1) % pts.length], n = Math.max(1, Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) / 12)); return Array.from({ length: n }, (_, j) => [0, 1].map((q) => Math.round((a[q] + (b[q] - a[q]) * j / n + (j ? k * (t.rnd() - 0.5) : 0)) * 10) / 10)); });
const lake = [...ragged([[-31, -43.5], [-19, -43], [-12, -42], [0, -42.4], [12, -46], [26, -46.6], [38, -45], [47, -40], [50.5, -26], [53, -15]], 1.5).slice(0, -1), [53, -15], ...ragged([[72, -15], [92, -20], [110, -40], [118, -70], [96, -96], [50, -106], [10, -98], [-26, -106], [-44, -86], [-40, -62]]).slice(0, -1), [-38, -50]];
const pool = ragged([[66, 34], [84, 32], [98, 46], [92, 66], [72, 68], [60, 52]], 4);
t.cut.push({ polygon: lake, depth: -4, water: -0.9 }, { polygon: pool, depth: -2.6, water: -0.8 });

// ---- roads ------------------------------------------------------------------------------------------------------------
t.road(7, [[-39, 44, 0], [36, 44, 0], [36, 0, 0]], 1);
t.road(2.5, [[2, -35.6, 0], [8.6, -29, 0], [8.6, 0, 0]], 1);
t.road(2.5, [[-34, -44.6, 0], [-35, -39, 0], [-41, -38, 0]], 0);
t.road(2.5, [[56, -12.6, 0], [60, -8, 0], [68, 0, 0]], 1);

// ---- walls and gates --------------------------------------------------------------------------------------------------
t.join = [["rampart", "rampart"], ["rampart", "rampart_steps"], ["rampart", "rampart_end"], ["rampart_steps", "rampart_end"], ["rampart", "ringgate"], ["rampart_steps", "ringgate"], ["spore_rack", "spore_load"], ["boardwalk", "boardwalk_tee"], ["boardwalk", "boardwalk_bend"], ["boardwalk", "seedvault"], ["checkpoint", "rampart_steps"]];
const wall = (id, e, n, yaw) => t.add(id, e, n, yaw, 0, { with: "wall" });
wall("ringgate", 50, 0, 90);
wall("checkpoint", -50, 0, 270);
["rampart_steps", "rampart", "rampart"].forEach((id, i) => { wall(id, -50, 13 + 8 * i, 270); wall(id, -50, -13 - 8 * i, 270); });
wall("rampart_end", -50, 34.2, 270); wall("rampart_end", -50, -34.2, 270);
["rampart_end", "rampart", "rampart_steps", "rampart", "rampart", "rampart", "rampart", "rampart_steps", "rampart", "rampart"].forEach((id, i) => wall(id, i ? -30.8 + 8 * i : -28, 53, 0));
["rampart", "rampart_steps", "rampart"].forEach((id, i) => wall(id, 50, 26.2 + 8 * i, 90));
wall("rampart_end", 49.2, 50.4, 45);
["rampart", "rampart"].forEach((id, i) => wall(id, 50, -26.2 - 8 * i, 90));
for (const [e, n] of [[-30, 14], [-14, 14], [2, 14], [18, 14], [27, -14], [11, -14], ]) t.add("yard", e, n, 90 * Math.floor(4 * t.rnd()), -0.02);
for (const e of [-5, -21]) t.add("yard_half", e, -10, 0, -0.02);

// ---- what it is for ---------------------------------------------------------------------------------------------------
t.add("seedvault", -10.5, -25.4, 0, 0);
t.add("store", 24, -25, 0, 0);
t.add("control", -13, 23.4, 180, 0);
t.add("relay", 18, 25.6, 0, 0);
t.add("petals", -63, 20, 180, 0);
// The reed walk: along the shore, behind the vault, and up to the road beyond the ring.
const D = 0.08, deck = (id, e, n, yaw) => t.add(id, e, n, yaw, D, { with: "walk" });
deck("boardwalk_bend", -34, -48, 90);
for (const e of [-27, -19]) deck("boardwalk", e, -48, 0);
deck("boardwalk_tee", -12, -48, 0);
deck("boardwalk", -5, -48, 0);
deck("boardwalk_tee", 2, -48, 0);
for (const e of [9, 17, 25, 33, 41, 49]) deck("boardwalk", e, -48, 0);
deck("boardwalk_bend", 56, -48, 0);
for (const n of [-41, -33, -25]) deck("boardwalk", 56, n, 90);
deck("boardwalk_tee", 56, -18, 270);                      // the south guard house has its door here
deck("boardwalk", 2, -41, 90);
deck("boardwalk", -10.5, -41.4, 90);
t.keepDoors();

for (const [id, e, n, y] of [
  ["desk", 13.6, -13.4, 0], ["crates", 34, -13, 20], ["crates", 17.6, -9.4, 200], ["cart", 30, -10.6, 100], ["crates", 38.6, -19, 90],
  ["potting", -26.6, -20, 60], ["trolley", -24, -14, 20], ["trolley", 9.6, -22, 95], ["drying", -27, -29, 80], ["drying", -30.6, -34, 100], ["awning", -30, -24, 80],
  ["crates", -33, 12, 15], ["awning", -33, 20, 180], ["potting", -33, 20.6, 180], ["cart", -3, 12, 80], ["crates", 7, 10, 340], ["low_wall", 24, 9.6, 0], ["low_wall", -26, 9.4, 0],
  ["low_wall", 18, 12, 90], ["bed", -20, -9, 0], ["bed", 3, 9.4, 0], ["low_wall", 41, -9.4, 0], ["low_wall", 40, 12, 90], ["bed", -30, -10, 0],
  ["crates", 6, 36, 90], ["crates", -28, 38, 30], ["tank_ball", 3.4, 30, 0], ["low_wall", 14, 37, 0], ["low_wall", -8, 36.6, 0], ["crates", 42, 34, 180], ["bench", -2, -8.6, 0],
  ["banner", -55, 11, 250], ["banner", -55, -11, 290], ["banner", 56, 24, 60], ["banner", 60, -8.6, 100], ["banner", 0, 11, 180], ["banner", -44, 40, 300], ["banner", -44, -36, 230], ["banner", 9.4, -8.6, 0],
  ["sign", -58, -8.8, 270], ["sign", 60, 9, 90], ["crates", -68, 12.4, 80], ["cart", -56, 13, 190], ["fern", -46, -28, 0],
]) t.set(id, e, n, y);
for (const [e, n, y] of [[-22, 7.4, 180], [12, 7.4, 180], [-34, -7.4, 0], [38, -7.4, 0], [66, 8, 180], [-66, 7.6, 180], [30, 40, 180], [-20, 40, 0]]) t.set("lamp", e, n, y, { must: false });

// ---- green: reeds at the water, thickets under the walls -----------------------------------------------------------------
const indoors = (e, n) => (Math.abs(e - 24) < 12.4 && Math.abs(n + 25) < 13.4) || Math.hypot(e - 50, n + 13) < 15;   // the store and the south guard house stand over the pool: no reeds through their floors
for (const [line, up] of [[lake, 11], [pool, 10]]) for (const [e, n, , yaw] of along([...line, line[0]], up)) if (Math.abs(e) < 112 && n > -100 && t.toRoad(e, n) > 4.5 && !indoors(e, n)) t.tryAdd("reedbed", e + 2 * (t.rnd() - 0.5), n + 2 * (t.rnd() - 0.5), yaw + 90, Math.max(-1.3, Math.min(-0.1, t.ground(e, n))), 0.2, 1);
for (const [e, n, y] of [[-20, -52.6, 0], [22, -53, 5], [44, -52.6, 0], [30, -43.8, 0], [46, -43.6, 0], [-22, -43.8, 0], [61.4, -36, 90], [51, -33, 90], [61.4, -22, 90]]) t.tryAdd("reedbed", e, n, y, -1.25, 0.1, 0.5);
const outside = (e, n) => (e < -54 || e > 54 || n > 59.5) && n > -40 && t.ground(e, n) > -0.4;
t.green([[["fir_a", "fir_b", "fir_b", "maple"], 3.2, 26], [["thicket"], 4.6, 34], [["rock_a", "rock_b", "fir_c"], 2.2, 12]], { reach: 112, edge: 0.2, where: outside });
t.green([[["thicket"], 4.2, 9], [["maple", "shrub", "fern"], 1.8, 12]], { reach: 60, where: (e, n) => e > -46 && e < 46 && n < 44 && n > -39 && t.ground(e, n) > -0.3 });

// ---- people -----------------------------------------------------------------------------------------------------------
const H = "npc.haven.", at = (id, name, i) => { const p = t.the(id, name, i); return [p.east, p.north, p.yaw, p.height]; };
t.map(t.ground);
t.staff({ seedvault: ["botanist"], desk: ["trader"] }, H);
t.walks([["porter", [[22, -13], [16, -9.6], [2, -9]]], ["sampler", [[8, -47], [-6, -47], [-30, -48]]]], H);
t.garrison([
  ["gunner", ...at("ringgate", "post.0")], ["gunner", ...at("ringgate", "post.1")], ["guard", 47.6, -8.6, 90], ["guard", 47.6, 8.6, 90],
  ["guard", ...at("checkpoint", "post.0")], ["guard", ...at("rampart_steps", "post.0", 1)], ["guard", ...at("rampart_steps", "post.0", 2)],
  ["gunner", ...at("relay", "post.0")], ["guard", ...at("control", "post.1")], ["guard", ...at("seedvault", "post.0")],
  // out of sight
  ["guard", -7.5, -29, 180, 0.08], ["gunner", -14.4, -17.4, 330, 4], ["guard", -8, 21, 200, 0.08], ["guard", 24.6, -26, 340, 0.08],
]);
t.mark("capture", t.the("seedvault", "capture"));
t.mark("counter", t.the("desk", "work.0"), 0, 2.4);
t.nodes.push({ def: "node.resin", east: -86, north: -34, grade: 2 });

edges(t, { most: 900 });
process.exit(t.finish("art/tools/sites/A10.mjs", [0, 0], arg("force")));
