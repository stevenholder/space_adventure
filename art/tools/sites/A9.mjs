/**
 * Pollen, the Assembly's outpost on the dry meadows at the Spindle highway (docs/visual/frontier/posts, layouts.json
 * "A9"): a lattice arch over the road with guard rooms in its feet, five yellow sails that comb the wind, a relay.
 *
 * node art/tools/sites/A9.mjs [--ground=<file of heights>] [--force]
 */
import { Town, along } from "./town.mjs";
import { edges } from "./edges.mjs";

const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}`))?.split("=")[1] ?? (process.argv.includes(`--${k}`) ? "yes" : null);
const t = new Town("A9", "assembly", { r: 140, floor: ["verge_long", "verge", "verge_half", "verge_slim", "verge_patch", "yard", "yard_half", "pad"], seed: 909 });
t.allow = [/^checkpoint .* stands on a road/];
t.probe = "fir_b";
t.pad(-66, -62, 62, 64, 0);
t.network(); t.gates = [];
t.read(arg("ground"));

t.road(7, [[-36, 0, 0], [-36, -46, 0], [40, -45, 0]], 1);
t.road(2.5, [[-65, 0, 0], [-65, 53, 0], [40, 53, 0], [40, 44, 0]], 1);
t.road(2.5, [[-32, 0, 0], [-32, 53, 0]], 1);

t.join = [["rampart", "rampart"], ["rampart", "rampart_steps"], ["rampart", "rampart_end"], ["rampart_steps", "rampart_end"], ["pollenarch", "rampart"], ["pollenarch", "rampart_end"]];
const wall = (id, e, n, yaw) => t.add(id, e, n, yaw, 0, { with: "wall" });
wall("pollenarch", -48, 0, 270);
// The west wall goes out from the arch's feet; the footpath passes through its gap in the north.
["rampart", "rampart_steps"].forEach((id, i) => wall(id, -50.6, 29.4 + 8 * i, 270));
wall("rampart_end", -50.6, 42.4, 270);
["rampart", "rampart_steps", "rampart"].forEach((id, i) => wall(id, -50.6, -29.4 - 8 * i, 270));
wall("rampart_end", -50, -52, 225);
["rampart", "rampart", "rampart_steps", "rampart", "rampart", "rampart", "rampart_steps", "rampart"].forEach((id, i) => wall(id, -44.6 + 8 * i, -54.6, 180));
wall("rampart_end", 16.6, -54.6, 180);
wall("rampart_end", -25.4, 60, 0);
["rampart", "rampart_steps", "rampart", "rampart", "rampart_steps", "rampart"].forEach((id, i) => wall(id, -20.4 + 8 * i, 60, 0));
wall("rampart_end", 24.8, 60, 0);
wall("checkpoint", 57, 0, 90);
["rampart_steps", "rampart", "rampart"].forEach((id, i) => { wall(id, 57, 13 + 8 * i, 90); wall(id, 57, -13 - 8 * i, 90); });
wall("rampart_end", 57, 34, 90); wall("rampart_end", 57, -34, 90);

t.add("pollenfins", 9, 41, 180, 0);
t.add("relay", -17, 27, 0, 0);
t.add("control", 12, 19.4, 180, 0);
t.add("petals", -20, -25.6, 0, 0);
t.add("store", 1.6, -24.6, 0, 0);
t.add("powerhouse", 23, -23, 0, 0);
t.add("fuelstand", -4, -38.8, 180, 0);
for (const [e, n, y] of [[-20, -11, 0], [1.6, -11.4, 0], [-6, 10, 0]]) t.add("yard_half", e, n, y, -0.02);
t.keepDoors();

for (const [id, e, n, y] of [
  ["desk", -8.6, -17.4, 0], ["crates", 11, -11, 90], ["cart", -28, -13, 80], ["crates", -8.6, -27, 90], ["crates", 11.4, -32, 90], ["cart", 16, -37, 95], ["crates", 26, -37.6, 0],
  ["potting", -3.6, 34, 0], ["drying", -8, 40, 90], ["drying", -11, 44, 90], ["trolley", 0, 31.6, 60], ["awning", 28.6, 32.6, 0], ["crates", 29, 28, 90], ["crates", -26.4, 38, 80], ["cart", 28, 44.6, 0],
  ["low_wall", -40, 9.6, 0], ["low_wall", -40, -9.6, 0], ["low_wall", -26, 14, 90], ["low_wall", 28, 9.6, 0], ["low_wall", 33, 20, 90], ["low_wall", 33, 34, 90], ["low_wall", -4, 14, 0], ["low_wall", 31, -10, 0], ["low_wall", 33, -32, 90], ["low_wall", -28, -51, 90],
  ["low_wall", 48, 9.4, 0], ["low_wall", 48, -9.4, 0], ["low_wall", -12, 53 - 4.6, 0], ["low_wall", 20, 49, 0], ["bed", 2, 9.2, 0], ["bed", 20, 9.4, 0], ["bed", 24, -10, 0], ["bench", -8, 9, 180], ["planter", -26.6, 28, 90],
  ["crates", -43, 22, 90], ["crates", -43.6, -26, 90], ["tank_ball", -40, 32, 0], ["pipe_run", 31, -23, 90], ["tank", 47.6, -24, 0], ["glasshouse", 48, 24, 0], ["bed", 48, 34, 0], ["crates", 46, -34, 10],
  ["rock_b", -72, 14, 20], ["rock_b", -74, -24, 100], ["rock_a", -58, -12, 0], ["rock_b", 66, 14, 200], ["rock_a", 66, -16, 40], ["low_wall", -60, 10, 90], ["low_wall", -60, -11, 90],
  ["banner", -56, 9.4, 270], ["banner", -56, -9.4, 270], ["banner", -28, 8.8, 180], ["banner", 63, 8, 90], ["banner", 63, -13, 100], ["banner", 46, 41, 40], ["banner", 35, 49.6, 20], ["banner", 46, -46, 150], ["banner", 34, -51, 170], ["banner", 27, 9, 0 + 180], ["banner", 32, -8.8, 0],
  ["sign", -62, -8.6, 250], ["sign", 46, 36, 40], ["sign", 47, -40, 160],
]) t.set(id, e, n, y);
for (const [e, n, y] of [[-22, 7.4, 180], [10, 7.4, 180], [-12, -7.4, 0], [16, -7.4, 0], [34.6, 14, 90], [34.6, -14, 90], [-20, -41, 180], [6, -40.4, 180], [-60, 26, 90], [-34, 48, 0], [8, 55.4, 180]]) t.set("lamp", e, n, y, { must: false });
t.keepDoors();

const wild = (e, n) => e < -70 || e > 62 || n > 64 || n < -58;
t.green([[["rock_b", "rock_a", "rock_b"], 3, 26], [["maple"], 4, 14], [["fir_c", "maple"], 3.4, 10], [["thicket"], 4.6, 26], [["shrub"], 2, 30]], { reach: 122, edge: 0.12, where: wild });
t.green([[["maple"], 3, 5], [["thicket"], 4.2, 12], [["lupin", "shrub", "lupin"], 1.5, 34]], { reach: 82, where: (e, n) => !wild(e, n) });

const H = "npc.haven.", at = (id, name, i) => { const p = t.the(id, name, i); return [p.east, p.north, p.yaw, p.height]; };
t.map(t.ground);
t.staff({ pollenfins: ["sampler", "grower"], store: ["stevedore"], desk: ["trader"] }, H, 4);
const T = 3.02;
t.garrison([
  ["guard", ...at("pollenarch", "post.0")], ["gunner", ...at("pollenarch", "post.1")], ["guard", ...at("pollenarch", "post.2")], ["guard", ...at("pollenarch", "post.3")],
  ["gunner", ...at("relay", "post.0")], ["guard", ...at("control", "post.0")], ["guard", ...at("checkpoint", "post.0")], ["guard", ...at("store", "post.0")], ["guard", ...at("pollenfins", "post.0")],
  ["guard", ...at("rampart_steps", "post.0", 2)], ["gunner", ...at("rampart_steps", "post.0", 6)], ["guard", ...at("rampart_steps", "post.0", 4)], ["guard", 36, 41 + 8, 30], ["guard", ...at("powerhouse", "post.0")],
]);
t.mark("capture", t.the("control", "capture"));
t.mark("counter", t.the("desk", "work.0"), 0, 2.2);
t.nodes.push({ def: "node.silica", east: -86, north: 40, grade: 2 });

edges(t, { most: 900 });
process.exit(t.finish("art/tools/sites/A9.mjs", [0, 0], arg("force")));
