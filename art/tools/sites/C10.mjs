/**
 * Buoy, the Compact's outpost before Stillwater (docs/visual/frontier/posts, layouts.json "C10"): a keep behind
 * battered walls on a headland, the road through it by two gates that do not face each other, a causeway beyond.
 *
 * node art/tools/sites/C10.mjs [--ground=<file of heights>] [--force]
 */
import { Town, along } from "./town.mjs";
import { edges } from "./edges.mjs";
import { yards } from "./yards.mjs";

const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}`))?.split("=")[1] ?? (process.argv.includes(`--${k}`) ? "yes" : null);
const t = new Town("C10", "compact", { r: 140, floor: ["yard", "paving", "paving_small"], seed: 101 });
t.pad(-56, -46, 56, 46, 0);
t.network();
t.read(arg("ground"));
// The lake comes up to the headland on both sides of the causeway.
const ragged = (pts, k = 7) => pts.flatMap((a, i) => { const b = pts[(i + 1) % pts.length], n = Math.max(1, Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) / 13)); return Array.from({ length: n }, (_, j) => [0, 1].map((q) => Math.round((a[q] + (b[q] - a[q]) * j / n + (j ? k * (t.rnd() - 0.5) : 0)) * 10) / 10)); });
const north = ragged([[70, 27], [98, 30], [132, 32], [150, 48], [146, 84], [112, 104], [80, 92], [64, 66], [66, 44]]);
const south = ragged([[74, -9], [102, -5], [136, -4], [156, -22], [150, -62], [118, -92], [80, -84], [62, -62], [66, -32]]);
t.cut.push({ polygon: north, depth: -6, water: -2.2 }, { polygon: south, depth: -6, water: -2.2 });

// ---- roads: on foot along the backs of everything -------------------------------------------------------------------
t.road(2.5, [[-38, -8, 0], [-38, 15, 0], [-17, 15, 0]], 1);
t.road(2.5, [[-44, -12, 0], [-40, -30, 0], [-31, -33.8, 0]], 1);
t.road(2.5, [[23, -33.8, 0], [40, -31, 0], [44.6, -22, 0], [44.6, 0, 0]], 1);

t.join = [["bastion_corner", "bastion"], ["bastion_corner", "bastion_8"], ["bastion_corner", "bastion_steps"], ["bastion_gate", "bastion_8"], ["container", "container_pale"]];
// ---- the walls ------------------------------------------------------------------------------------------------------
const wall = (id, e, n, yaw) => t.add(id, e, n, yaw, 0, { with: "wall" });
[[-50, 40], [50, 40], [50, -40], [-50, -40]].forEach(([e, n], i) => wall("bastion_corner", e, n, i * 90));
const run = (ids, e, n, de, dn, yaw) => { for (const id of ids) { const w = /_8/.test(id) ? 8 : /_5/.test(id) ? 5 : 12; e += de * w / 2; n += dn * w / 2; wall(id, e, n, yaw); e += de * w / 2; n += dn * w / 2; } };
run(["bastion", "bastion", "bastion", "bastion", "bastion", "bastion_steps", "bastion_8", "bastion_8"], -44, 40, 1, 0, 0);
run(["bastion_steps", "bastion", "bastion_8", "bastion_over", "bastion", "bastion", "bastion_8", "bastion_steps"], -44, -40, 1, 0, 180);
run(["bastion", "bastion_steps", "bastion_8"], -50, 34, 0, -1, 270);
run(["bastion_8", "bastion_8"], -50, -34, 0, 1, 270);
run(["bastion_8", "bastion_8"], 50, 34, 0, -1, 90);
run(["bastion", "bastion", "bastion_8"], 50, -34, 0, 1, 90);
wall("bastion_gate", -50, -8, 270);
wall("bastion_gate", 50, 7.6, 90);
t.tiles("yard", 16, -48, -40, 48, 40);

// ---- inside ---------------------------------------------------------------------------------------------------------
t.add("keep", 0, 25.6, 180, 0);
t.add("barracks", -31, 27.4, 180, 0);
t.add("radome", 33, 29, 180, 0);
t.add("bunker", 32.4, -12, 0, 0);
for (const e of [-14, 0.4, 14.8]) t.add("shelter", e, -25.6, 0, 0);
for (const e of [-26, -18, -8, 0, 10, 18]) t.add("coverway", e, -33.8, 0, 0);
for (const [id, e, n, h] of [["container", -25, 7.4, 0], ["container_pale", -18.7, 7.4, 0], ["container", -12.4, 7.4, 0], ["container_pale", -25, 4.2, 0], ["container", -12.4, 4.2, 0], ["container", -18.7, 7.4, 2.68], ["container_pale", -24.8, 5.8, 2.68]]) t.add(id, e, n, h ? 8 : 0, h, h ? { with: "stack" } : { with: "stack" });
t.keepDoors();
for (const [id, e, n, y] of [
  ["flag_great", -43, 6, 200], ["flag_great", 43, 21, 200], ["flagpole", -56, 5, 270], ["flagpole", -56, -21, 270], ["flagpole", 57, 20, 90], ["flagpole", 57, -6, 90], ["flagpole", -19, 14, 0], ["flagpole", 19, 17, 0], ["flagpole", 6, -14, 0],
  ["truck", -2, -13.4, 82], ["truck", 24, 19, 90], ["supplies", -18.6, 3.6, 0], ["supplies", 9, -15, 30], ["supplies", 13, -13.4, 0], ["supplies", 17, 12, 90], ["supplies", 21, -7, 0], ["supplies", -31, -20, 0],
  ["medcase", -27, -23, 0], ["medcase", -4, -17.6, 0], ["cable", -33, -27, 0], ["cable", 24.4, 24, 90], ["cable", 41, 34, 0], ["forklift_empty", 22, -12, 120], ["cart", -9, -15.4, 60], ["cart", -22, 17.6, 90],
  ["container_pale", -35, -23.6, 90], ["lowwall", -30, -16, 90], ["lowwall", -14, -16, 0], ["lowwall", 6, 11, 90], ["lowwall", 30, -2, 0], ["lowwall", 24, -2, 0], ["lowwall", -8, 12, 0], ["lowwall", -40, 14, 90], ["lowwall", 38, 17, 0], ["lowwall", 30, 18.6, 0], ["lowwall", 16, -9.6, 0],
  ["floodlight", -44, 14, 90], ["floodlight", -8, 1.8, 0], ["floodlight", 24, -16.4, 0], ["floodlight", 21, -17, 90], ["floodlight", -38, -22, 0], ["floodlight", 22, 34, 0],
  ["teeth", -64, 4.6, 60], ["teeth", -63, -21.6, 300], ["teeth", 64, 20, 80], ["teeth", 63, -5, 100], ["sign_buoy", -58, -0.4, 90], ["sign_buoy", 58, 16, 270],
]) t.set(id, e, n, y);
// The causeway: lamps on it, rock on its flanks and round the headland.
for (const [e, n] of [[70, 0], [86, 17], [102, 4], [118, 20], [134, 6]]) t.set("lantern", e, n, 90, { must: false });
for (const line of [north, south]) for (const [e, n, , yaw] of along([...line, line[0]], 9)) if (e < 156) t.tryAdd("rocks", e + 3 * (t.rnd() - 0.5), n + 3 * (t.rnd() - 0.5), Math.floor(yaw + 90 * t.rnd()), Math.min(-0.3, t.ground(e, n)) - 0.7 - 0.5 * t.rnd(), 0.2, 1.4);
for (const [e, n] of [[-62, 34], [-68, 24], [-62, -34], [-40, 52], [-12, 50], [22, 52], [48, 52], [-24, -52], [8, -53], [40, -50], [60, 34], [60, -22]]) t.set("rocks", e, n, e * 7, { sink: 0.4, must: false });
t.green([[["grove_low", "grove_low", "grove"], 4.8, 12], [["heath", "heath", "shrubs"], 2.4, 70]], { reach: 108, where: (e, n) => Math.abs(e) > 55 || Math.abs(n) > 46 });

// ---- people ---------------------------------------------------------------------------------------------------------
const H = "npc.haven.";
t.map(t.ground);
t.staff({ keep: ["controller", "analyst", "planner", "tech"], barracks: ["steward"], shelter: ["fitter", "medic"], bunker: ["loader"], radome: ["tech"] }, H, 12);
t.walks([
  ["porter", [[36, 1], [36, -4], [26, -5]]], ["stevedore", [[-20, -11], [-10, -9], [2, -9.6]]], ["courier", [[-14, 10.4], [-3, 12.6], [2, 14]]],
  ["runner", [[-26, -34], [-10, -34], [10, -34]]], ["custodian", [[24, 14], [34, 15], [43, 14]]], ["handler", [[-34, 2], [-34, 12], [-30, 16]]],
], H);
const W = 3.3;
t.garrison([
  ["guard", -47, 0.6, 270], ["guard", -46, -17, 270], ["guard", 46.4, 16.8, 90], ["guard", 46, -2, 90],
  ["gunner", -48.4, 22, 270, W], ["gunner", 48.4, 26, 90, W], ["guard", 10, -38.4, 180, W], ["guard", 4, 38.4, 0, W],
  ["gunner", -4, 18.2, 190, 8.6], ["guard", 6, 29.6, 180, 4.8], ["guard", -3.2, 26.7, 180, 0.08], ["guard", 28, -13.4, 0, 0.08], ["guard", -25.6, 25.2, 180, 0.08], ["gunner", -16, -34, 90],
]);
t.mark("capture", t.the("keep", "capture"));
t.mark("counter", t.the("bunker", "work.1"));
t.nodes.push({ def: "node.crystal", east: -86, north: 42, grade: 3 });

edges(t, { most: 300, rounded: true });
yards(t);
process.exit(t.finish("art/tools/sites/C10.mjs", [0, 0], arg("force")));
