/**
 * Lichen, the Assembly's survey camp in the granite (docs/visual/frontier/posts, layouts.json "A8"): a ring aerial on three
 * legs, a workshop under a slab that lies across two boulders, a white hut, tents out of the wind.
 *
 * node art/tools/sites/A8.mjs [--ground=<file of heights>] [--force]
 */
import { Town, along } from "./town.mjs";

const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}`))?.split("=")[1] ?? (process.argv.includes(`--${k}`) ? "yes" : null);
const C = "struct.common.";
const t = new Town("A8", "assembly", { r: 110, floor: ["yard", "yard_half"], seed: 808 });
t.probe = "fir_b";
t.pad(-36, -27, 37, 34, -0.4);
t.network(); t.gates = [];
t.read(arg("ground"));
const Z = -0.4;
t.road(2.5, [[-30, -23, Z], [0, -21, Z], [32, -23, Z], [32, 0, Z]], 1);
t.road(2.5, [[0, 0, Z], [0, 24, Z], [32, 24, Z], [32, 0, Z]], 1);

t.add("overhang", -15, 13.4, 180, Z + 0.06);
t.add("ringaerial", 13, 13.6, 270, Z);
t.add("hut", -13, -12.4, 0, Z);
t.add(C + "tent", 14, -11, 90, Z); t.add(C + "tent", 22, -14, 0, Z); t.add(C + "tent_small", 27, -9, 40, Z);
t.add(C + "campfire", 15, -17.4, 0, Z); t.add(C + "mess", 7.6, -14, 90, Z);
t.add("granite", 23, 12.4, 90, Z);
t.add("granite", -42.4, -16, 40, Z);
t.add("granite", -24, 35, 10, Z);
t.add("granite", 12, 36, 195, Z);
t.add("granite", 44, 8, 260, Z);
t.keepDoors();
const set = (id, e, n, y, o) => t.set(id, e, n, y, o);
for (const [id, e, n, y] of [
  ["desk", 4.4, 7, 270], ["crates", -23, -7, 90], [C + "generator", 6.6, 19, 90], [C + "drums", 19.4, 6.6, 0], ["cart", -4, -7, 80], [C + "maptable", -21, -13, 90], ["potting", -13, -19, 0], ["crates", 7, -6, 0], ["bench", 19, -19, 0], ["bench", 11.6, -19, 20], [C + "cairn", -34, 3.6, 0], [C + "cairn", 37, 5, 0], [C + "lightmast", -4, -15, 0],
  ["low_wall", 14, 5, 0], ["low_wall", 28, 5, 0], ["low_wall", 12, -5.4, 0], ["granite_s", -34, 9, 0], ["granite_s", 36, 14, 90], ["granite_s", 6, -26.6, 40], ["granite_s", -8, -26, 200], ["granite_s", 5, 29, 10], ["granite_s", -22, -20, 120], ["granite_s", 38, 24, 200], ["granite_s", -5, 28.4, 300],
  ["banner", -34, -5.6, 270], ["banner", -26, 4.6, 270], ["banner", -5, -5, 200], ["banner", 36, -8, 90], ["banner", 36, 9, 90], ["banner", 20, 4.6, 90], ["banner", 4, -24.6, 180], ["banner", -4, -24.8, 180], ["banner", 3.6, -8, 180], ["banner", -27, -27, 220], ["banner", -26, -17, 230],
  ["sign", -38, 5, 270], ["sign", 38, 4.4, 90], ["sign", -4, -18, 180],
]) set(id, e, n, y);
for (const [e, n, y] of [[-20, -5, 0], [3, 4.6, 180], [23, 4.4, 180], [-4, -9.6, 90], [28, -20, 180], [4, 14, 270]]) set("lamp", e, n, y, { must: false });
t.keepDoors();

const wild = (e, n) => Math.abs(e) > 38 || n > 35 || n < -28;
t.green([[["granite"], 6.4, 9], [["granite_s"], 3, 26], [["fir_c", "fir_b", "fir_c"], 2.6, 40], [["shrub", "shrub", "lupin"], 1.6, 40]], { reach: 100, edge: 0.1, where: wild });
t.green([[["fir_c"], 2.4, 5], [["shrub", "lupin", "shrub", "fern"], 1.4, 26]], { reach: 46, where: (e, n) => !wild(e, n) });

const H = "npc.haven.", at = (id, name, i) => { const p = t.the(id, name, i); return [p.east, p.north, p.yaw, p.height]; };
t.map(t.ground);
t.staff({ overhang: ["fitter", "tech"], hut: ["surveyor"], ringaerial: ["analyst"], desk: ["trader"], mess: ["steward"], maptable: ["surveyor"], potting: ["botanist"] }, H, 8);
t.walks([["surveyor", [[-26, -21], [-4, -19.6], [20, -21.6]]], ["sampler", [[3, 24.6], [20, 24.6]]], ["runner", [[4, -2], [24, -3]]]], H);
t.garrison([["gunner", ...at("ringaerial", "post.0")], ["guard", ...at("overhang", "post.0")], ["guard", -32, 5, 270], ["guard", 35.4, -4, 90], ["guard", 3, -23.6, 180], ["guard", -25.4, -22.6, 220]]);
t.mark("capture", t.the("overhang", "capture"));
t.mark("counter", t.the("desk", "work.0"), -2.2, 0);
t.nodes.push({ def: "node.crystal", east: -56, north: 30, grade: 2 }, { def: "node.crystal", east: 56, north: 34, grade: 2 }, { def: "node.ice", east: 20, north: 62, grade: 2 }, { def: "node.ore.iron", east: 50, north: -46, grade: 2 });

process.exit(t.finish("art/tools/sites/A8.mjs", [0, 0], arg("force")));
