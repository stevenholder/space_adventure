/**
 * Moraine, the Compact's camp under the glacier (docs/visual/frontier/posts, layouts.json "C8"): boulders as big as
 * houses, a work tent between them with an orange snowcat, and a dish that looks down the trail to Haven Lock.
 *
 * node art/tools/sites/C8.mjs [--ground=<file of heights>] [--force]
 */
import { Town, along, turn } from "./town.mjs";
import { yards } from "./yards.mjs";

const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}`))?.split("=")[1] ?? (process.argv.includes(`--${k}`) ? "yes" : null);
const t = new Town("C8", "compact", { r: 110, floor: ["paving_small"], seed: 81 });
const C = "struct.common.";
t.frost = 210;
t.pad(-58, -34, 58, 42, 0);
t.join.push(["granite", "granite_low"], ["granite_long", "granite_low"], ["seracs", "seracs"]);
t.network();
t.read(arg("ground"));

// ---- roads ----------------------------------------------------------------------------------------------------------
t.road(2.5, [[-31, -8, 0], [-31, 14, 0], [-3, 14, 0], [-3, -8, 0]], 0);
t.road(2.5, [[-3, 14, 0], [3, 6, 0], [16, 6, 0], [16, -8, 0]], 0);

// ---- the places -----------------------------------------------------------------------------------------------------
t.add("granite", -21, 22, 0, 0);
t.add("granite_long", 9, 25, 0, 0);
t.add("granite_steps", -5.6, 24.6, 0, 0);
t.add("worktent", -14, 5, 180, 0);
t.add("scoutdish", 15, 15, 0, 0);
t.add("camphut", -20, -25.6, 0, 0);
t.add("dometent", 21.4, .6, 180, 0);
t.add("dometent_blue", 28, 2.4, 200, 0);
t.keepDoors();
for (const [id, e, n, y] of [
  ["granite", -41, 17, 130], ["granite_long", -38, 2.4, 95], ["granite", 36, 18, 60], ["granite_long", 24, 27, 20], ["granite", 13, -24, 200], ["granite_long", 30, -23, 330], ["granite_long", -38, -24, 30], ["granite", -50, -28, 280], ["granite", 47, 4, 330], ["granite_long", 1.6, -26, 100], ["granite", -40, 37, 20], ["granite", 6, 38, 100], ["granite_long", -14, 37, 10],
  ["granite_low", -24, 10.2, 30], ["granite_low", 5, 1, 0], ["granite_low", 8.6, 12.6, 60], ["granite_low", -9, -15.4, 10], ["granite_low", 22, -15.6, 200], ["granite_low", 13, -16, 90], ["granite_low", -34, -15, 0], ["granite_low", 33, -4, 120], ["granite_low", 25, 11, 80], ["granite_low", -28, 5, 90], ["granite_low", 2, 17, 0],
  ["snowcat", 6, -15, 100], ["truck", 28, -13.6, 295], [C + "campfire", 24.6, 7.4, 0], [C + "mess", 20, 10.4, 90], [C + "maptable", 8, 9.6, 200], [C + "generator", -5.4, 1.2, 90], [C + "drums", -28, 1.6, 0], [C + "drums", 10.4, 1.4, 90], [C + "crates", -27, -18, 0], [C + "crates", 21, -18.6, 0], ["supplies", -10.6, -13.6, 0], ["supplies", 20.8, 14, 0], ["supplies", 12.4, 2.6, 0], ["container", -14, -26, 90], ["medcase", 25, -2.8, 0], ["supplies", 6, -2.6, 0],
  [C + "sandbags", 1.2, -3.4, 0], [C + "sandbags", -24, -3, 0], [C + "nest", 38, -8.6, 110], [C + "nest", -45, -4.6, 280], [C + "sandbags", -8, -29, 0], [C + "sandbags", 19, -3, 0], [C + "sandbags", -6.6, 17.4, 0],
  ["sign_moraine", 4.6, -13.6, 0], ["sign_moraine", -35.6, -14, 0], [C + "cairn", -8.4, -19, 0], [C + "cairn", -9.4, -33, 0], [C + "cairn", 5.4, 17.6, 0], [C + "cairn", -44, -16.6, 0], [C + "cairn", 43, -10.4, 0],
  ["flagpole", -36, -13, 0], ["flagpole", -46, -5.6, 0], ["flagpole", -24, -3.6, 0], ["flagpole", 30, -3.2, 0], ["flagpole", 41, -19, 0], ["flagpole", 12, -3.2, 0], ["flagpole", -8, -23, 0], ["flagpole", 0, -14, 0], ["flagpole", -10, -31, 0], ["flag_great", 21, 19.6, 180],
]) t.set(id, e, n, y);
for (const [e, n, y] of [[-6, -3.6, 0], [-22, 10.6, 0], [18.6, 3, 0], [-29, 12, 0], [10, 7.6, 0], [31, 6, 0]]) t.set("lantern", e, n, y, { must: false });
for (const [e, n, y] of [[-25, -2.4, 0], [10, -12.8, 180], [-14, -13, 0]]) t.set("floodlight", e, n, y, { must: false });
// Poles along the ways, so that one finds them in the snow; the plough's banks beside the track.
for (const l of t.lines) if (l.width < 7.5) for (const [i, [e, n, h, yaw]] of along(l.points, l.width > 5 ? 17 : 11).entries()) { const s = i % 2 ? 1 : -1, [x, z] = turn(yaw, s * (l.width / 2 + 0.7), 0); if (Math.hypot(e, n) < 104) t.tryAdd("markerpole", e + x, n + z, 0, t.top(e + x, n + z), 0.2, 0.3); }
for (const l of t.lines) if (l.width > 5.5) for (const [e, n, h, yaw] of along(l.points, 14)) for (const s of [1, -1]) if (Math.hypot(e, n) < 100 && t.rnd() < 0.5) { const [x, z] = turn(yaw, s * (l.width / 2 + 2.2), 0); t.tryAdd("snowbank", e + x, n + z, yaw + 90, t.top(e + x, n + z) - 0.1, 0.4, 0.5); }

// ---- the glacier's foot in the north, boulders down the slope --------------------------------------------------------
for (let e = -70; e <= 72; e += 9.5) for (const row of [0, 1, 2]) t.add("seracs", e + 4.7 * (row % 2) + 3 * (t.rnd() - 0.5), 55 + 8 * row + 0.0016 * e * e + 4 * (t.rnd() - 0.5), 180 * (t.rnd() < 0.5) + 24 * (t.rnd() - 0.5), t.ground(e, 55 + 8 * row) - 1.4 + 0.9 * row, { with: "ice" });
t.green([[["granite", "granite_long"], 8, 9], [["granite_low", "granite_low", "snowdrift"], 4.4, 34], [["spruce", "spruce", "frostheath"], 2.2, 24]], { reach: 98 });

// ---- people ---------------------------------------------------------------------------------------------------------
const H = "npc.haven.";
t.map(t.ground);
t.staff({ worktent: ["millwright", "fitter", "tech"], camphut: ["steward"] }, H, 5);
t.walks([
  ["surveyor", [[1.4, 10.4], [-1, 12.6]]], ["runner", [[-31, 2], [-31, 14], [-24, 14]]], ["loader", [[-16, -14.6], [-15.4, -19]]], ["courier", [[14, 6], [16, -2]]], ["steward", [[22.6, 6.6], [21, 4.6]]], ["medic", [[26, -2.8], [31, -1]]],
], H);
t.garrison([["gunner", 13, 12, 180, 2.7], ["guard", -41, -4, 270], ["guard", 39.4, -9.6, 110], ["guard", -7, 25.6, 180, 4], ["gunner", -20, -25.6, 0, 3.5], ["guard", -6.6, -27, 180]]);
t.mark("capture", t.the("worktent", "capture"));
t.mark("counter", t.the("camphut", "work.1"));
for (const [def, e, n] of [["ice", -30, 46], ["crystal", 24, 46], ["ore.iron", 54, -26], ["ice", -56, 10]]) t.nodes.push({ def: `node.${def}`, east: e, north: n, grade: 3 });

yards(t);
process.exit(t.finish("art/tools/sites/C8.mjs", [0, -8], arg("force")));
