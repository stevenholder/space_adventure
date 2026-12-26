/**
 * Calyx, the Assembly's depot where five roads meet (docs/visual/frontier/posts, layouts.json "A5"): a white flower of
 * seven petals over the loading island, nursery stock on the north circuit, tanks and repairs on the southern loop.
 *
 * node art/tools/sites/A5.mjs [--ground=<file of heights>] [--force]
 */
import { Town, along } from "./town.mjs";
import { edges } from "./edges.mjs";

const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}`))?.split("=")[1] ?? (process.argv.includes(`--${k}`) ? "yes" : null);
const t = new Town("A5", "assembly", { r: 140, floor: ["verge_long", "verge", "verge_half", "verge_slim", "verge_patch", "yard", "yard_half", "pad"], seed: 505 });
t.pad(-82, -64, 86, 62, 0);
t.network(); t.gates = [];
t.read(arg("ground"));

t.road(7, [[-32, 49, 0], [33, 49, 0]], 1);
t.road(7, [[-36, -40, 0], [-23, -48, 0], [64, -48, 0], [70, 0, 0]], 1);
t.road(2.5, [[22, 0, 0], [22, -48, 0]], 1);
t.road(2.5, [[-56, 0, 0], [-62, 0, 0], [-80, 10, 0], [-83, 57, 0], [-50, 59, 0], [-32, 53, 0]], 1);

// The flower, and the yard round it: slabs where the trucks stand, grass where they do not.
t.add("calyx", 1, 25, 0, 0);
for (const [e, n, y] of [[-16, 12, 0], [16, 12, 0], [-18, 38, 0], [18, 38, 0], [-22, 25, 90], [22, 25, 90]]) t.add("yard_half", e, n, y, -0.02);
t.add("nursery", -59.6, 31, 90, 0);
t.add("dispatch", -58, -20, 0, 0);
t.add("freight", 61, 27, 180, 0);
t.add("shed", 45, -28, 180, 0);
t.add("algae", -13, -22, 0, 0);
t.add("algae", 7, -22, 0, 0);
t.add("fuelstand", 34, -14, 90, 0);
t.add("tank_ball", -3, -38, 0, 0);
t.keepDoors();
for (const [e, n, y] of [[61, 8.5, 0], [45, -41, 0], [28.6, -28, 90]]) t.set("yard_half", e, n, y, { gap: 0, road: 0, must: false });

for (const [id, e, n, y] of [
  ["desk", 39.6, 9.4, 90], ["crates", 39.6, 18, 90], ["cart", 41, 26, 10], ["crates", 80, 11, 80], ["trolley", -13.4, 21, 60], ["trolley", -14, 30, 110], ["trolley", 15, 32, 70], ["crates", 13.8, 17.6, 40], ["crates", -8, 41.6, 0], ["cart", 9, 41, 80],
  ["low_wall", -26, 34, 90], ["low_wall", -26, 18, 90], ["low_wall", 27, 34, 90], ["low_wall", 27, 18, 90], ["low_wall", -9, 7.6, 0], ["low_wall", 11, 7.6, 0], ["bed", 1, 8.2, 0], ["bed", -2, 42.8, 0], ["bed", 4, 42.8, 0],
  ["drying", -40, 44, 0], ["glasshouse", -70, -40, 90], ["bed", -54, -40, 0], ["bed", -48, -40, 0], ["bed", -54, -44, 0], ["bench", -46, -8.6, 0], ["low_wall", -72, -9, 0], ["bed", -44, -12, 90],
  ["crates", -23, -14, 90], ["crates", -24, -27, 80], ["cart", -3, -12.4, 90], ["pipe_run", -3, -28.6, 90], ["low_wall", -18, -40, 0], ["low_wall", 14, -40, 0], ["low_wall", 17, -12, 90], ["crates", 17.4, -34, 90], ["awning", 14.8, -8.6, 180],
  ["crates", 58, -22, 20], ["crates", 60, -31, 90], ["tank", 56, -12, 0], ["cart", 32, -40.6, 90], ["low_wall", 27, -9, 0], ["low_wall", 74, -20, 80], ["low_wall", 36, -55, 0], ["low_wall", 0, -55, 0],
  ["low_wall", 40, -5.4 - 2, 0], ["low_wall", -40, 9 + 9, 90], ["low_wall", 84, 24, 90], ["rock_b", 36, 58, 30], ["rock_a", 8, 58, 0], ["bench", 1, 55.6, 180], ["low_wall", -12, 56, 0],
  ["banner", -76, -8.6, 280], ["banner", -40, -8.6, 180], ["banner", -46, -46, 220], ["banner", -21, 56, 330], ["banner", 42, 56, 30], ["banner", 27, 9, 0], ["banner", -26, 9, 0], ["banner", 78, -9, 100], ["banner", 40, 45, 90], ["banner", -26, -36, 200], ["banner", 76, -44, 130], ["banner", 23, 57, 20],
  ["sign", -26, -8.4, 230], ["sign", 27, -7, 20], ["sign", -38, 57, 300],
]) t.set(id, e, n, y);
for (const [pts, off, step, yaw] of [[[[-70, 0], [50, 0]], -8, 17, 0], [[[-24, 49], [26, 49]], 5.4, 16, 180], [[[-12, -48], [60, -48]], -5.4, 17, 0], [[[-32, 12], [-32, 40]], -5.6, 14, 90], [[[33, 12], [33, 40]], 5.6, 14, 270]])
  for (const [e, n, , h] of along(pts, step)) { const a = (h + 90) * Math.PI / 180; t.set("lamp", e + off * Math.sin(a), n + off * Math.cos(a), yaw, { must: false }); }
t.keepDoors();

t.probe = "fir_b";
const wild = (e, n) => n > 60 || n < -58 || e < -80 || e > 86 || (e < -40 && n < -50) || (e > 80 && Math.abs(n) > 14);
t.keepDoors();
t.green([[["firs"], 6, 14], [["fir_a", "fir_a", "fir_b"], 3.4, 40], [["maple"], 4, 14], [["thicket"], 4.6, 36], [["rock_b", "rock_a"], 3, 12]], { reach: 118, edge: 0.16, where: wild });
t.green([[["maple", "maple", "fir_b"], 3, 12], [["thicket"], 4.2, 18], [["lupin", "shrub", "fern"], 1.5, 22]], { reach: 100, where: (e, n) => !wild(e, n) && Math.hypot(e - 1, n - 25) > 20 });

const H = "npc.haven.", at = (id, name, i) => { const p = t.the(id, name, i); return [p.east, p.north, p.yaw, p.height]; };
t.map(t.ground);
t.staff({ calyx: ["stevedore", "sorter"], nursery: ["grower", "botanist"], dispatch: ["controller"], shed: ["fitter"], algae: ["sampler"], desk: ["trader"], fuelstand: ["tech"] }, H, 9);
t.walks([["loader", [[8, 14], [24, 13], [38, 6]]]], H);
t.garrison([
  ["gunner", ...at("calyx", "post.0")], ["guard", ...at("calyx", "post.1")], ["guard", ...at("dispatch", "post.0")], ["guard", ...at("freight", "post.0")], ["gunner", 20, 53.6, 20], ["guard", -20, -54, 200],
]);
t.mark("capture", t.the("calyx", "capture"));
t.mark("counter", t.the("desk", "work.0"), 2.2, 0);
t.nodes.push({ def: "node.resin", east: -88, north: 60, grade: 2 }, { def: "node.carbon", east: 92, north: -34, grade: 2 });

edges(t, { most: 900 });
process.exit(t.finish("art/tools/sites/A5.mjs", [0, 0], arg("force")));
