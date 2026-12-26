/**
 * Moss, the Assembly's camp in the wet woods (docs/visual/frontier/posts, layouts.json "A7"): a blind round the trunk of the
 * oldest tree, a rover on jacks under a green net, a walk on piles over the bog.
 *
 * node art/tools/sites/A7.mjs [--ground=<file of heights>] [--force]
 */
import { Town, along } from "./town.mjs";

const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}`))?.split("=")[1] ?? (process.argv.includes(`--${k}`) ? "yes" : null);
const C = "struct.common.";
const t = new Town("A7", "assembly", { r: 110, floor: ["yard", "yard_half", "boardwalk", "boardwalk_bend", "boardwalk_tee"], seed: 707 });
t.probe = "fir_b";
t.pad(-36, -21, 36, 30, 0);
t.network(); t.gates = [];
t.read(arg("ground"));
const ragged = (pts, k = 4) => pts.flatMap((a, i) => { const b = pts[(i + 1) % pts.length], n = Math.max(1, Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) / 9)); return Array.from({ length: n }, (_, j) => [0, 1].map((q) => Math.round((a[q] + (b[q] - a[q]) * j / n + (j ? k * (t.rnd() - 0.5) : 0)) * 10) / 10)); });
t.cut.push({ polygon: ragged([[-46, -28], [-20, -27], [10, -27], [30, -27.4], [46, -29], [58, -40], [44, -60], [10, -66], [-26, -62], [-52, -46]], 3), depth: -2.4, water: -0.6 });
t.road(2.5, [[-29, 0, 0], [-29, 24, 0], [4, 24, 0]], 1);
t.road(2.5, [[-29, 0, 0], [-29, -14, 0]], 0);
t.road(2.5, [[29, 0, 0], [29, -14, 0]], 0);

t.join = [["boardwalk", "boardwalk"], ["boardwalk", "boardwalk_bend"], ["boardwalk", "boardwalk_tee"]];
const walk = (id, e, n, yaw) => t.add(id, e, n, yaw, 0.02, { with: "walk" });
walk("boardwalk", -29, -18, 90); walk("boardwalk_bend", -29, -25, 270); walk("boardwalk", -22, -25, 0); walk("boardwalk", -14, -25, 0);
walk("boardwalk_tee", -7, -25, 0); walk("boardwalk", 0, -25, 0); walk("boardwalk", 8, -25, 0); walk("boardwalk", 16, -25, 0); walk("boardwalk", 22, -25, 0);
walk("boardwalk_bend", 29, -25, 0); walk("boardwalk", 29, -18, 90);

t.add("fieldbay", -7, -11.4, 0, 0.02);
t.add("treeblind", -18, 13, 250, 0);
t.add("hut", 13, -11, 0, 0);
t.add("bogpump", 22.6, -12.6, 90, 0);
t.add(C + "tent", 14, 12, 0, 0); t.add(C + "tent", 22, 13, 180, 0); t.add(C + "tent_small", 28, 20, 60, 0);
t.add(C + "campfire", 9, 19.6, 0, 0); t.add(C + "mess", 15.6, 22, 0, 0);
t.keepDoors();
for (const [id, e, n, y] of [
  ["desk", 5.8, -7, 270], ["crates", 6, -16, 90], [C + "generator", 19, -5.6, 0], [C + "drums", 22, -6, 0], ["cart", -23, -8, 0], ["crates", -23.6, -14, 80], [C + "maptable", 4.4, 9, 90], ["bench", 8, 23, 180], ["bench", 5.6, 18, 90], ["potting", -1, 18.6, 180], ["drying", 24, 7, 0], ["trolley", 20, -17.4, 10],
  ["low_wall", -20, 5, 0], ["low_wall", 14, 5, 0], ["low_wall", 34, 6, 90], ["low_wall", -34, -6, 90], ["low_wall", 0, 21, 0], ["crates", 27, 6, 0], ["rock_a", -10, 9, 0], ["rock_b", 36, -8, 0], ["rock_b", -36, 12, 100],
  ["banner", -34, 6, 270], ["banner", -22, -5.4, 270], ["banner", 35, -5.4, 90], ["banner", 24, 4.8, 90], ["banner", 9, 30, 0], ["banner", 1.6, 13, 0], ["banner", -2, 31, 0], ["banner", -36, -9, 270], ["banner", 36, 12, 80],
  ["sign", 32, 4.8, 90], ["sign", -44, -5.4, 270], ["sign", 10.6, 26, 0],
]) t.set(id, e, n, y);
for (const [e, n, y] of [[-26, 4.6, 180], [3, 5, 180], [20, 4.4, 180], [8, 14, 90], [-25, 20, 90], [4, -16, 0], [26, -9, 270]]) t.set("lamp", e, n, y, { must: false });
t.keepDoors();

const bog = (e, n) => n < -18 && Math.hypot(e, (n + 40) * 1.4) < 62;
const wild = (e, n) => !bog(e, n) && (Math.abs(e) > 38 || n > 32 || n < -20);
t.green([[["reedbed"], 3.4, 14]], { reach: 90, edge: 0.05, where: (e, n) => n < -18 && !bog(e, n) || (n > -23 && n < -18.6 && Math.abs(e) > 33) });
t.green([[["maple", "fir_b", "maple", "fir_a"], 3.2, 34], [["firs"], 6, 12], [["thicket"], 4.6, 26], [["rock_b", "rock_a"], 3, 10]], { reach: 102, edge: 0.1, where: wild });
t.green([[["maple"], 2.8, 5], [["thicket"], 4.2, 6], [["fern", "shrub", "fern", "lupin"], 1.4, 28]], { reach: 44, where: (e, n) => !bog(e, n) && !wild(e, n) });

const H = "npc.haven.", at = (id, name, i) => { const p = t.the(id, name, i); if (!p) { console.error('NONE', id, name, i); return [0, 0, 0, 0]; } return [p.east, p.north, p.yaw, p.height]; };
t.map(t.ground);
t.staff({ fieldbay: ["fitter", "botanist"], hut: ["analyst"], bogpump: ["tech"], desk: ["trader"], mess: ["steward"], maptable: ["surveyor"], potting: ["grower"] }, H, 8);
t.walks([["ranger", [[-22, -25], [2, -25], [22, -25]]], ["sampler", [[8, 3], [8, 13], [2, 15]]], ["surveyor", [[-26, 20], [-28, 6]]]], H);
t.garrison([["gunner", ...at("treeblind", "post.0")], ["guard", ...at("fieldbay", "post.0")], ["guard", 31, 5.4, 90], ["guard", -32, -5, 270], ["guard", 1, 27, 0], ["guard", -7, -23.6, 180]]);
t.mark("capture", t.the("fieldbay", "capture"));
t.mark("counter", t.the("desk", "work.0"), -2.2, 0);
t.nodes.push({ def: "node.resin", east: -58, north: 42, grade: 2 }, { def: "node.resin", east: 56, north: 46, grade: 2 }, { def: "node.carbon", east: 68, north: -30, grade: 2 });

process.exit(t.finish("art/tools/sites/A7.mjs", [0, 0], arg("force")));
