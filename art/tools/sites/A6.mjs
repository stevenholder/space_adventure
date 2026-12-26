/**
 * Spore, the Assembly's depot on the road out of Rainwell (docs/visual/frontier/posts, layouts.json "A6"): racks of
 * glass cylinders under a jade arch crane, a freight hall, a round culture lab, and a path behind it all in the wood.
 *
 * node art/tools/sites/A6.mjs [--ground=<file of heights>] [--force]
 */
import { Town, along } from "./town.mjs";
import { edges } from "./edges.mjs";

const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}`))?.split("=")[1] ?? (process.argv.includes(`--${k}`) ? "yes" : null);
const t = new Town("A6", "assembly", { r: 140, floor: ["verge_long", "verge", "verge_half", "verge_slim", "verge_patch", "yard", "yard_half", "pad"], seed: 606 });
t.probe = "fir_b";
t.pad(-70, -58, 86, 46, 0);
t.pad(-22, 51, 34, 60, 2.4);                               // the shoulder that the footpath runs along, over the crane yard
t.network(); t.gates = [];
t.read(arg("ground"));

// ---- roads ------------------------------------------------------------------------------------------------------------
t.road(7, [[-43, 0, 0], [-43, -49, 0], [0, -49, 0], [0, 0, 0]], 1);
t.road(7, [[-28, 0, 0], [-28, 41, 0], [40, 42, 0]], 1);
t.road(2.5, [[-28, 41, 0], [-28, 49, 0.6], [-21, 54, 2.4], [33, 54, 2.4], [40, 50, 0.7], [41, 42, 0]], 1);
t.road(2.5, [[-62, 6, 0], [-66, 22, 0], [-60, 40, 0], [-42, 46, 0], [-28, 45, 0]], 1);

// ---- the yard under the crane ----------------------------------------------------------------------------------------------
t.join = [["spore_rack", "spore_load"]];
for (const [e, n] of [[-16, 30], [0, 30], [16, 30], [29, 30], [-16, 14], [0, 14], [16, 14]]) t.add("yard", e, n, 90 * Math.floor(4 * t.rnd()), -0.02);
for (const [e, n, y] of [[54, -18, 90], [54, -34, 90], [16, -10, 0], [-18, -11, 0], [-50, 12, 0]]) t.add("yard_half", e, n, y, -0.02);
t.add("archcrane", 6, 31, 180, 0);
const rack = (e, n, yaw, full) => { t.add("spore_rack", e, n, yaw, 0, { with: `r${e}${n}` }); if (full) t.add("spore_load", e, n, yaw, 0, { with: `r${e}${n}` }); };
// Rows under the hook: the nearer the road, the emptier. What has left with the last convoy leaves its rack.
[-8, -4.2, -0.4, 3.4, 10, 13.8, 17.6].forEach((e, i) => { rack(e, 33.9, 0, i !== 4); if (i > 1) rack(e, 27.4, 0, [2, 5].includes(i)); });
[-15, -11.2, -7.4].forEach((e, i) => { rack(e, 17.6, 0, i !== 1); rack(e, 12.4, 0, i === 0); });

// ---- what it is for ---------------------------------------------------------------------------------------------------
t.add("freight", 67, -27, 270, 0);
t.add("culturelab", -20, -27.6, 0, 0);
t.add("dispatch", -52, 24.6, 180, 0);
t.add("petals", 17, -25, 0, 0);
t.add("fuelstand", 9, -44, 270, 0);
t.add("tank", 20, -48, 0, 0);
t.keepDoors();

for (const [id, e, n, y] of [
  ["desk", 52, -2.6 - 6.6, 0], ["crates", 50, -50, 80], ["crates", 56, -44, 170], ["cart", 50, -22.6, 0], ["cart", 12.4, 19.6, 60], ["crates", 6, 17, 10], ["crates", 11, 12.4, 100],
  ["awning", 21, 17, 0], ["potting", 21, 17.6, 0], ["trolley", 17.4, 15.4, 30], ["trolley", -33, -19, 95], ["trolley", -34, -36, 70], ["cart", 22, -17, 20], ["crates", 11.6, -29, 200],
  ["crates", -20, 24, 90], ["low_wall", -20, 9.4, 0], ["low_wall", 1, 9.2, 0], ["low_wall", 24, 24, 90], ["low_wall", 25, 10, 0], ["bed", -11, -9.2, 0], ["bed", -27, -9.2, 0], ["bed", 26, -9.6, 0],
  ["low_wall", -36, 9, 90], ["bed", -60, 14, 90], ["crates", -43, 12.8, 340], ["low_wall", 34, -16, 90], ["low_wall", 33, -32, 90], ["crates", 33, 16, 90], ["low_wall", 48.6, 8.6, 0], ["bench", -47, 9.6, 180],
  ["glasshouse", -30, -56, 90], ["bed", -17, -54.6, 0], ["bed", -11, -54.6, 0], ["crates", 57, 12, 40], ["low_wall", 62, 9.4, 10], ["tank_ball", -38, 31, 0], ["low_wall", -36, 22, 90],
  ["low_wall", -8, 49, 0], ["low_wall", 14, 49, 0], ["bench", 4, 57.6, 180], ["awning", 24, 58, 180], ["rock_b", -16, 59.6, 40], ["rock_b", 32, 60, 200], ["rock_a", 9, 60, 0],
  ["banner", -66, -8.4, 250], ["banner", -48, 8.8, 180], ["banner", 48, 36, 60], ["banner", 32, 8.6, 180], ["banner", 48, -8.6, 100], ["banner", 78, 8, 90], ["banner", 32.6, -44, 150], ["banner", 6, -8.8, 0], ["sign", -72, 4, 260], ["sign", 31, 47.6, 40], ["sign", 32, -52, 170],
]) t.set(id, e, n, y);
for (const [e, n, y] of [[-58, -8, 0], [-34, -7.4, 0], [12, 7.4, 180], [28, -7.4, 0], [60, 7.6, 180], [47.4, -52, 270], [47.4, 24, 270], [-10, 45.4, 180], [22, 46, 180], [-47.6, -26, 90], [-4.6, -34, 270], [-23.6, 20, 270], [32.4, -28, 90]]) t.set("lamp", e, n, y, { must: false });
for (let e = -12; e <= 30; e += 14) t.set("bollard", e, 56, 0, { must: false });

// ---- the wood -----------------------------------------------------------------------------------------------------------
const wild = (e, n) => n > 61 || n < -58 || e < -66 || e > 80 || (e > 48 && n > 12) || (e < -34 && n > 44);
t.green([[["fir_a", "fir_a", "fir_b"], 3.4, 62], [["thicket"], 4.6, 40], [["rock_b", "rock_b", "rock_a", "crag"].slice(0, 3), 2.8, 12]], { reach: 116, edge: 0.16, where: wild });
t.green([[["maple", "fir_b"], 3, 14], [["thicket"], 4.2, 18], [["fir_c", "shrub", "fern"], 1.6, 16]], { reach: 92, where: (e, n) => !wild(e, n) });

// ---- people -----------------------------------------------------------------------------------------------------------
const H = "npc.haven.", at = (id, name, i) => { const p = t.the(id, name, i); return [p.east, p.north, p.yaw, p.height]; };
t.map(t.ground);
t.staff({ archcrane: ["rigger"], culturelab: ["botanist", null, "analyst"], dispatch: ["controller"], fuelstand: ["tech"], desk: ["trader"], potting: ["sampler"] }, H);
t.walks([
  ["loader", [[-4, 30.6], [16, 30.6], [26, 25]]], ["porter", [[55, -30], [50, -14], [36, 9], [20, 22]]], ["handler", [[-22, 15], [-4, 15], [4, 21]]],
], H);
t.garrison([
  ["gunner", ...at("culturelab", "post.0")], ["guard", ...at("dispatch", "post.0")], ["guard", ...at("freight", "post.0")], ["guard", -58, 8.6, 270],
  ["gunner", ...at("freight", "post.1")], ["guard", 62.4, -13, 200, 0.08],
]);
t.mark("capture", t.the("freight", "capture"));
t.mark("counter", t.the("desk", "work.0"), 0, 2.4);
t.nodes.push({ def: "node.resin", east: -84, north: 52, grade: 2 }, { def: "node.carbon", east: 92, north: 34, grade: 2 });

edges(t, { most: 900 });
process.exit(t.finish("art/tools/sites/A6.mjs", [0, 0], arg("force")));
