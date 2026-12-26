/**
 * The Kiln League's ten places outside Red Trestle (docs/FRONTIER.md "What a place may cost"): lays one
 * out, checks it, writes server/data/frontier/sites/<ID>.json. What stands where comes from the plans in
 * docs/visual/frontier; the roads of the network come in where layouts.json says.
 *
 * node art/tools/sites/league.mjs L9 [--ground=<out of heights.mjs>.h] [--force]
 */
import { Town, along, turn } from "./town.mjs";

const FLOOR = { yardbig: 12, yard: 6, yardhalf: 3, paving: 6, path: 2, pad: 13, ruts: 6, flintfloor: 6, terracecut: 6, terracenose: 6, terracesteps: 3 };
const arg = (k) => process.argv.find((a) => a.startsWith(`--${k}`))?.split("=")[1] ?? (process.argv.includes(`--${k}`) ? "yes" : null);
const H = "npc.haven.";

class Place extends Town {
  constructor(id, seed) {
    super(id, "league", { r: 200, floor: Object.keys(FLOOR), seed });
    this.gates_ = this.network();
    this.read(arg("ground"));
  }
  /** town.mjs tries the room for a plant with the Compact's planter. */
  full(id) { return super.full(id === "planter_tree" ? "tree" : id); }
  /** The ground of a yard, in slabs as large as fit, off the roads. */
  floors(...rects) {
    // A slab may run a little way onto a wide road, less onto a narrow one: the edge closes, the lane stays free.
    const near = (l, e, n) => Math.min(...l.points.slice(1).map((b, i) => seg(e, n, l.points[i], b))), T = [-1, -0.5, 0, 0.5, 1];
    const free = (e, n, k) => T.every((a) => T.every((b) => this.lines.every((l) => near(l, e + a * k, n + b * k) > l.width / 2 - (l.width > 9 ? 2.2 : l.width > 6 ? 1.2 : l.width > 5 ? 0.6 : k < 4 ? 1 : -0.1))));
    const done = new Set();
    for (const [e0, n0, e1, n1, h = 0] of rects) for (const [id, s] of [["yardbig", 24], ["yard", 12], ["yardhalf", 6]]) for (let e = e0; e + s <= e1 + 0.01; e += s === 24 ? 6 : 6) for (let n = n0; n + s <= n1 + 0.01; n += 6) {
      const cells = [];
      for (let a = 0; a < s; a += 6) for (let b = 0; b < s; b += 6) cells.push(`${e + a},${n + b}`);
      if (cells.some((c) => done.has(c)) || !free(e + s / 2, n + s / 2, s / 2)) continue;
      cells.forEach((c) => done.add(c));
      this.add(id, e + s / 2, n + s / 2, s === 12 ? 90 * Math.floor(this.rnd() * 2) : 0, h);
    }
  }
  /** How far a point is from the edge of the nearest road a truck uses. */
  toBig(e, n) { return Math.min(...this.lines.filter((l) => l.width > 5).flatMap((l) => l.points.slice(1).map((b, i) => seg(e, n, l.points[i], b) - l.width / 2))); }
  /** Long pieces end to end from a to b, their fronts to `yaw`. ids go round. */
  line(ids, a, b, yaw, step = 8, h = 0) {
    const d = Math.hypot(b[0] - a[0], b[1] - a[1]), k = Math.round(d / step), l = [].concat(ids);
    for (let i = 0; i < k; i++) this.add(l[i % l.length], a[0] + (b[0] - a[0]) * (i + 0.5) / k, a[1] + (b[1] - a[1]) * (i + 0.5) / k, yaw, h);
  }
  /** Lamps along the ways, by turns on both sides. */
  lamps(every = 26, off = 1.5) {
    for (const l of this.lines.filter((l) => l.width > 5)) {
      let side = 1, run = every / 2;
      for (const [e, n, h, yaw] of along(l.points, 1)) {
        if (++run < every || !this.onAnyPad(e, n)) continue;
        const [x, z] = turn(yaw, side * (l.width / 2 + off), 0);
        if (this.tryAdd("yardlamp", e + x, n + z, Math.round(yaw / 15) * 15, h, 0.5, 0.4)) { run = 0; side = -side; }
      }
    }
  }
  /** Loose things, standing on the ground as it is: written without a height. */
  wild(rows, how) { const since = this.put.length; this.green(rows, how); for (const p of this.put.slice(since)) p.loose = true; }
  save(notes) { for (const p of this.put) if (p.loose) { delete p.loose; delete p.height; } return super.save(notes); }
}
function seg(e, n, a, b) { const x = b[0] - a[0], z = b[1] - a[1], t = Math.max(0, Math.min(1, ((e - a[0]) * x + (n - a[1]) * z) / (x * x + z * z || 1))); return Math.hypot(e - a[0] - x * t, n - a[1] - z * t); }

const PLACES = {
  // ---- Hearth: the gate to Stillwater, an outpost that lives off a wreck ------------------------------------
  L9() {
    const t = new Place("L9", 9);
    t.pad(-57, -46, 57, 40.5, 0);
    t.pad(-60, 49, 46, 66, 5);                             // the shelf the trail runs on, above the wall
    t.road(2.5, [[-72, 12, 0], [-69, 36, 0.6], [-56, 53, 5], [-41, 55, 5], [2, 53, 5], [26, 57, 5], [42, 55, 5], [63, 47, 0]], 1);
    t.road(2.5, [[-20, 53.6, 5], [-9, 43.6, 0.2], [-8.4, 36, 0]], 1);                        // down to the postern
    // the walls: gates west and east, a postern north
    t.add("trussgate", -54, 7, 270, 0); t.add("trussgate", 54, -1, 90, 0);
    for (const [e, n] of [[-54, 38], [54, 38], [-54, -42.2], [54, -42.2], [-11.1, 38], [-5.6, 38], [-54, -7.1], [54, -15.1]]) t.add("rampartend", e, n, 0, 0);
    t.line("rampart", [-52.6, 38], [-12.6, 38], 0); t.line("rampart", [-4.2, 38], [52.6, 38], 0);
    t.line(["rampart", "rampartwalk", "rampart"], [-52.6, -42.2], [52.6, -42.2], 180, 8.09);
    t.line("rampartwalk", [-54, 19.8], [-54, 36.6], 270, 8.4); t.line(["rampart", "rampartwalk"], [-54, -8.5], [-54, -40.7], 270);
    t.line(["rampart", "rampartwalk", "rampart"], [54, 11.8], [54, 36.6], 90, 8.2); t.line(["rampart", "rampartwalk", "rampart"], [54, -16.5], [54, -40.7], 90);
    // what the plan numbers
    const keep = t.add("keep", 16, 26, 180, 0), stores = t.add("store", -35, 25, 180, 0);
    t.add("commast", 43, 27, 180, 0); t.add("fuelstand", -13, 27.4, 180, 0);
    t.add("hulk", -29, -19, 180, 0); t.add("crawler", 0, -21, 277, 0); t.add("loft", 28, -21, 0, 0);
    t.add("enginestand", 9.6, -14, 30, 0); t.add("enginestand", -40.6, -30.6, 100, 0);
    t.add("banner_long", 24.8, 18.5, 180, 12.3);
    t.keepDoors();
    for (const [e, n, y] of [[-47.6, 19.4, 0], [-47.6, -5.4, 180], [47.6, 11.4, 180], [47.6, -13.6, 0], [-3.4, 34.6, 90], [-62, 19.6, 0], [62.4, -13.4, 180], [-15, 45.5, 90]]) t.set("banner", e, n, y);
    t.set("shelter", -45.4, -11.6, 0);
    for (const [id, e, n, y] of [["crates", -20.6, 17, 10], ["crates", -23, 21, 80], ["freight", -20.4, 34, 0], ["tank", -48.6, 28, 90], ["skip", 36, 14, 0], ["crates", 33.6, 18, 0], ["freight", 47.4, 18, 90], ["crates", 2, 13.4, 0], ["block3", -4, 14.6, 0],
      ["block3", 6, 12.4, 20], ["crates", 14.6, -30, 0], ["coils", 5, -31.4, 0], ["beams", -8, -30.4, 0], ["scrap", -46, -27, 0], ["scrap", -18.6, -30.6, 0], ["skip", -12, -8.6, 100], ["trailer", 45.6, -27, 0], ["crates", 41.4, -13.6, 0], ["block3", -20, -5.4, 100], ["block3", -36, -4.4, 80],
      ["beams", 40.8, -32, 90], ["lathebed", 11.6, -26, 90], ["seat", 1.8, 16, 180], ["planter", 5.6, 16.4, 0], ["crates", 34, 34.6, 0], ["skip", -30, 35.6, 0], ["orepile", 48, 30.6, 0], ["vergestock", -9, -36, 0]]) t.set(id, e, n, y, { road: 0.2 });
    for (const [id, e, n, y] of [["bluff", -50, 71, 0], ["bluff", -19, 72, 6], ["bluff", 10, 70, -3], ["cragtall", 32.6, 68, 20], ["cragtall", -71, 62, 50], ["crag", 45, 64, 70], ["crag", -33, 62.6, 5], ["crag", -4, 62, 170]]) t.add(id, e, n, y, 5 - 0.6);
    for (const [e, n, y] of [[-34, 50.2, 180], [-26, 50, 180], [10, 50.2, 180], [18, 51.6, 170]]) t.set("guard", e, n, y, { road: 0 });
    t.floors([-54, -41, 54, 37]);
    t.lamps(24);
    for (const [e, n] of [[-16, -10.4], [30, -8.4]]) t.set("flood", e, n, 0);
    for (const [e, n, y] of [[-80, 24, 80], [-84, -6, 95], [83, 17, 60], [84, -10, 100], [-66, -20, 0], [64, 22, 95], [-20, -46, 0], [22, -47, 5], [66, -36, 60]]) t.set("verge", e, n, y, { must: false });
    t.wild([[["cragtall", "crag"], 8, 9], [["boulders", "tree", "boulders"], 4, 26], [["brush", "brush", "tree"], 1.6, 60]], { reach: 118, edge: 0.2, where: (e, n) => !(Math.abs(e) < 58 && n < 42 && n > -46) && !(n > 41 && n < 60 && e > -64 && e < 50) });
    t.map(t.ground);
    t.marks.push({ id: "capture", ...spot(t.the("keep", "capture")) });
    t.mark("counter", t.the("store", "stock.3"));
    t.garrison([["guard", -47, 13.4, 270], ["guard", -46.6, -3, 270], ["guard", 47, 6, 90], ["guard", 46.8, -8.4, 90], ["gunner", ...post(t, "trussgate", "post.0", 0, 270)], ["gunner", ...post(t, "trussgate", "post.1", 1, 90)],
      ["guard", ...post(t, "keep", "post.0", 0, 180)], ["gunner", ...post(t, "keep", "post.1", 0, 180)], ["guard", 21.6, 24.6, 180, 0.08], ["guard", 7, 19.8, 200, 0.08], ["guard", -7.6, 33.4, 0], ["gunner", -30, -18.6, 90, 0.66], ["guard", 27, -14.4, 0, 0.08], ["guard", -32.6, 27, 180, 0.08]]);
    t.staff({ loft: ["fitter"], fuelstand: ["handler"] }, H);
    t.walks([["breaker", [[-27, -31], [-27, -34.4], [-38, -34.4], [-43.6, -32]]], ["stevedore", [[-24, 14.6], [-14, 14], [-8.4, 15.6]]]], H);
    t.nodes.push({ def: "node.wreck", east: -30, north: -32.6, grade: 2 });
    return t;
  },
  // ---- Auger: ore comes up a slant, is weighed and leaves on two highways -----------------------------------
  L5() {
    const t = new Place("L5", 5);
    t.pad(-72, -74, 74, 72, 0);
    t.pad(74, -62, 104, 34, 0);
    t.pad(-98, 8, -72, 44, 0);
    t.road(8, [[-54, -3, 0], [-38, 15, 0], [32, 15, 0], [54, -2, 0]], 1);                    // the weigh loop
    t.road(8, [[-54, -3, 0], [-38, -20, 0], [36, -20, 0], [54, -2, 0]], 1);
    t.road(7, [[54, -2, 0], [62, -25, 0], [62, -52, 0], [46, -63, 0], [8, -62, 0], [-30, -66, 0], [-66.5, -68.5, 0]], 1);   // round the garage and out to Rust Basin
    t.road(5.4, [[43.6, 14, 0], [43.6, 50, 0], [44, 60, 0], [52, 67, 0], [60, 60, 0], [60.4, 50, 0], [60.4, 6, 0], [55, -2, 0]], 1);     // under both bins
    t.road(2.5, [[-36, -22, 0], [-20, -31, 0], [-19, -58, 0]], 1);
    const hoist = t.add("slanthoist", -37, 37, 180, 0);
    t.add("orebins", 52, 39, 180, 0); t.add("beltlong", 12.2, 39, 180, 0);
    t.add("scalehouse", 2, -2.5, 0, 0);
    for (const n of [7, -12]) t.add("scaleplate", 2, n, 0, 0);
    t.add("haulgarage", 17, -42, 180, 0); t.add("shed", -8, -42, 90, 0);
    t.add("drumrack", -44, -36.6, 0, 0); t.add("drumrack", -44, -47.6, 0, 0);
    t.add("gas", -84, 27, 0, 0); t.add("fuelstand", -62.6, -29, 0, 0);
    t.add("mess", 89, 19, 180, 0);
    t.add("jib", 70.6, -27, 90, 0);
    for (const n of [-34, -42, -50]) t.add("trailer", 92, n, 90, 0);
    t.add("banner_long", -47.6, 30.3, 180, 20.4);
    t.keepDoors();
    for (const [e, n, y] of [[-70, 5, 270], [-70, -14, 270], [-56.4, 9.6, 270], [-58, -63, 200], [-73, -44, 250], [72, 3.4, 90], [71, -17, 90], [64, 5.6, 90], [31, 24, 0], [10, 25, 0], [-78, 41, 330]]) t.set("banner", e, n, y);
    for (const [id, e, n, y] of [["pipes", -68.6, 30, 90], ["cooler", -66, 57, 0], ["orepile", 31, 47, 0], ["orepile", 32, 55, 40], ["spoil", 5, 62, 0], ["spoil", -14, 64, 30], ["orepile", -6, 55, 0], ["skip", -4, 47, 80], ["digger", 0, 53, 140], ["cart", 14, 45, 20],
      ["crates", -14.6, 22.4, 0], ["crates", -21, 22.6, 90], ["freight", -47, 21, 0], ["beams", -53, 22, 0], ["coils", -8, 24, 90], ["block3", -26, 22, 0], ["block3", 24, 24, 0], ["guard", -20, 7.6, 0], ["guard", 24, 7.6, 0], ["guard", -20, -12.6, 180], ["guard", 24, -12.6, 180],
      ["block3", -26, -4, 90], ["block3", 30, -3, 90], ["crates", -22, 1, 0], ["seat", -17, -5.6, 0], ["planter", -17, 2.6, 0], ["planter", 21, 1, 0], ["coils", 36, -6, 30], ["shelter", 25, -5, 0],
      ["crates", -34, -30, 0], ["guard", -32, -42, 90], ["skip", -58, -47, 0], ["scrap", -62, -56, 0], ["crates", -30, -56, 20], ["freight", -9.6, -53, 90], ["scrap", 38, -34, 0], ["skip", 40, -45, 90], ["enginestand", 38, -51, 10], ["freight", 38.4, -28, 0], ["crates", 30, -27, 0],
      ["crates", 71, -36, 0], ["freight", 72, -44, 90], ["block3", 78, -56, 0], ["block3", 86, -57, 0], ["crates", 100, -46, 90], ["crates", 100, -38, 90], ["crates", 82, -27, 0], ["freight", 88, -20, 0], ["tank", 70, 36, 90], ["crates", 70, 28, 0], ["skip", 71, 45, 0], ["shed", 68, 56, 270],
      ["tank", -78, 38, 0], ["block3", -78, 14, 0], ["crates", -88, 14, 0], ["vergestock", 60, -70, 0], ["vergestock", 26, -69.6, 180], ["seat", 82, 4, 180], ["planter", 86, 4.4, 0], ["planter", 78, 4.4, 0], ["shelter", 98, 3, 0]]) t.set(id, e, n, y, { road: 0.2 });
    for (const [e, n] of [[-60, 18], [36, 27], [-26, -31], [66, -60], [-40, 60], [40, -22 - 5]]) t.set("flood", e, n, 0);
    for (const [e, n, y, h] of [[-28, 79, 180, 0], [2, 83, 176, -1], [-59, 78, 166, -1]]) t.add("bluff", e, n, y, h - 0.6);
    t.floors([-72, -72, 72, 72], [74, -62, 104, 34], [-98, 8, -74, 44]);
    t.lamps(26);
    for (const [e, n, y] of [[-93, -18, 80], [-100, 4, 95], [-86, 60, 60], [-72, -86, 120], [92, -20, 95], [112, -4, 90], [0, -72.4, 0], [-28, -73, 5]]) t.set("verge", e, n, y, { must: false });
    t.wild([[["cragtall", "crag"], 8, 12], [["boulders", "tree", "boulders"], 4, 18], [["brush", "brush", "tree"], 1.6, 24]], { reach: 122, edge: 0.3, where: (e, n) => !t.onAnyPad(e, n, -2) });
    t.map(t.ground);
    t.marks.push({ id: "capture", ...spot(t.the("slanthoist", "capture")) });
    t.mark("counter", t.the("slanthoist", "stock.0"));
    t.garrison([["guard", -58.6, 12, 270], ["guard", 67, -12, 90], ["gunner", ...post(t, "slanthoist", "post.0", 0, 180)], ["gunner", ...post(t, "orebins", "post.0", 0, 180)], ["guard", -47, 33, 90, 0.08], ["guard", 34.6, -36, 0]]);
    t.staff({ slanthoist: ["millwright", "controller"], orebins: ["orehand"], haulgarage: ["fitter", "millwright"], scalehouse: ["yardmaster"], drumrack: ["handler"] }, H, 6);
    t.walks([["stevedore", [[-29, 25], [-22, 26], [-14, 25.6]]], ["loader", [[88, -31], [78, -31], [74, -40]]], ["rigger", [[72, -30], [76, -34], [75, -46]]], ["surveyor", [[-10, 20.4], [12, 20.4], [28, 21]]]], H);
    t.nodes.push({ def: "node.ore.iron", east: -10, north: 71, grade: 2 }, { def: "node.ore.copper", east: 98, north: 44, grade: 2 });
    return t;
  },
  // ---- Flint Row: a quarry in three benches, two rows of saw sheds, homes over a step in the ground ------------
  L1() {
    const t = new Place("L1", 1);
    t.pad(-138, -63.4, 110, 100, 0); t.pad(110, -63.4, 144, 53, 0);
    t.pad(-74, -92, 82, -65.6, -4);                                                          // the lower row of homes
    t.pad(-62, 101.8, 126, 116, 4); t.pad(111.8, 56, 126, 101.7, 4);
    t.pad(-50, 117.8, 142, 132, 8); t.pad(127.8, 62, 142, 117.7, 8);
    t.pad(-30, 133.8, 104, 150, 12);
    t.road(7, [[7, -24, 0], [7, 56, 0], [13, 63, 0], [72, 63, 0], [79, 56, 0], [84, 16, 0]], 1);                 // round the slabs
    t.road(6, [[7, 30, 0], [-82, 30, 0], [-91, 24, 0], [-91, -10, 0], [-88, -23, 0]], 1);                        // between the sheds and out
    t.road(2.5, [[-126, 46, 0], [-88, 70, 0], [-35, 72, 0], [-14, 82, 0]], 1);                                   // the way up to the quarry
    t.road(2.5, [[-92, -28, 0], [-78, -40, 0], [70, -40, 0], [96, -46, 0]], 1);
    t.road(2.5, [[-66, -72.4, -4], [62, -72.4, -4]], 0);
    // the quarry
    const face = (a, b, yaw, h, skip = []) => { const k = Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) / 12); for (let i = 0; i < k; i++) t.add(skip.includes(i) ? "terracecut" : t.rnd() < 0.42 ? "terracenose" : "terracecut", a[0] + (b[0] - a[0]) * (i + 0.5) / k, a[1] + (b[1] - a[1]) * (i + 0.5) / k, yaw, h); };
    face([-62, 100], [106, 100], 180, 0); face([110, 98], [110, 62], 270, 0);
    face([-50, 116], [118, 116], 180, 4); face([126, 116], [126, 68], 270, 4);
    face([-30, 132], [102, 132], 180, 8);
    for (const [e, n, y, h] of [[-20, 97, 180, 0], [94, 97, 180, 0], [36, 113, 180, 4], [107, 76, 270, 0], [4, 129, 180, 8]]) t.add("terracesteps", e, n - 0.1, y, h);
    for (const p of t.put) if (/terrace/.test(p.id)) p.with = "quarry";
    t.join.push(["terracecut", "terracesteps"], ["terracenose", "terracesteps"]);
    // the works
    const sheds = [[-64, 48], [-24.6, 48], [-64, 12], [-24.6, 12]].map(([e, n]) => t.add("sawshed", e, n, 180, 0));
    t.add("aframe", 18, 82, 0, 0); t.add("coolant", -108, 24, 180, 0);
    t.add("store", 28, -3, 180, 0); t.add("shop", 56, -1.6, 180, 0);
    t.add("pad", 124, -4, 0, 0); t.add("checkpoint", 97, 2, 270, 0); t.add("fuelstand", 104, 18, 270, 0);
    t.add("mess", -84, -52.4, 0, 0); t.add("gas", 100, -66, 0, 0); t.add("cooler", -112, 1, 90, 0);
    for (const [e, n] of [[27, 22], [43, 22], [59, 22], [27, 35], [43, 35], [59, 35], [27, 48], [59, 48]]) t.add("slabstack", e, n, 0, 0);
    // the homes: one row along the road, one a step lower
    [-50, -27, -4, 19, 42, 65].forEach((e, i) => t.add(i % 2 ? "quarryhome2" : "quarryhome", e + [0, 1.5, -1, 0, 2, 0][i], -51 + [0, -3, 0.6, -3.4, -0.4, -2.6][i], [4, -9, 0, 8, -5, 10][i], 0));
    [-58, -36, -14, 8, 30, 52].forEach((e, i) => t.add(i % 2 ? "quarryhome" : "quarryhome2", e + 4, -81 + [0, -3.4, -0.6, -3, 0.4, -2.6][i], [-7, 5, 0, 10, -4, 12][i], -4));
    for (const e of [-24, 24, 72]) t.add("steps", e, -67, 180, -4);
    for (const [a, b] of [[-76, -28], [-20, 20], [28, 68]]) t.line("retain", [a, -66], [b, -66], 180, 8, -4);
    for (let e = -74; e <= 80; e += 4) t.add("path", e, -63.2, 0, 0);                        // a walk along its top
    t.add("banner_long", -5.38, 19.5, 90, 8.6);
    t.keepDoors();
    t.keep.push({ e: -5, n: 84, r: 0 }, ...[[-20, 92], [94, 92], [36, 108], [102, 76], [4, 124.6], [-24, -60], [24, -60], [72, -60], [-24, -73], [24, -73], [72, -73]].map(([e, n]) => ({ e, n, r: 2.4 })));
    for (const [e, n, y] of [[-119, 58, 330], [-133, 40, 270], [-106, -34, 200], [-120, -58, 200], [-90, -36, 180], [92, 32, 60], [118, 46, 90], [108, -36, 120], [98, -50, 150], [-2, -15, 180], [14, -15, 180], [70, -15.4, 180], [-46, -16, 180], [-4, 36, 0], [1, 94, 180], [60, 94, 180]]) t.set("banner", e, n, y);
    for (const [id, e, n, y] of [["forktruck", 35, 29, 90], ["forktruck", 14, 70, 200], ["forktruck", -44, 36, 270], ["slabblocks", 43, 48, 0], ["slabblocks", 43, 56, 90], ["slabblocks", 68, 28, 80], ["slabblocks", -4, 50, 90], ["slabblocks", 0, 8, 80], ["slabblocks", 30, 71, 0], ["slabblocks", 40, 76, 20], ["slabblocks", -40, 80, 0],
      ["trailer", 46, 86, 80], ["trailer", 69, 45, 0], ["trailer", -44, -13, 90], ["trailer", -76, -13, 90], ["crates", -100, 40, 0], ["skip", -112, 44, 80], ["tank", -124, 24, 90], ["pipes", -98, 10, 90], ["crates", 14, 12, 0], ["skip", 17, 0, 90], ["coils", 42, 8, 0], ["beams", 40, -14, 0], ["scrap", 76, 6, 0], ["skip", 73, -14, 0],
      ["block3", -20, -15, 0], ["block3", -64, -15, 0], ["guard", -34, -16, 180], ["guard", 24, -17, 180], ["block3", 94, -14, 90], ["block3", -108, -14, 60], ["block3", -132, 8, 90], ["guard", -100, -44, 250], ["guard", 118, -50, 120], ["block3", 84, -40, 0],
      ["crates", 111, 8, 0], ["freight", 112, -18, 0], ["freight", 138, 10, 90], ["crates", 138, -12, 90], ["shelter", 112, -26, 0], ["flood", 138, -20, 0], ["crates", -56, 66, 0], ["skip", -30, 65, 0], ["scrap", -70, 64, 0], ["orepile", -66, 84, 0], ["digger", 70, 90, 200], ["digger", -36, 90, 160], ["cart", 82, 80, 0], ["cart", -50, 92, 90],
      ["seat", -38, -44, 0], ["seat", 8, -44, 0], ["seat", 54, -44, 0], ["planter", -16, -44, 0], ["planter", 30, -44, 0], ["planter", -62, -44, 0], ["shelter", -20, -33.6, 180], ["stall", 2, -33.4, 180], ["stalltools", 10, -33.4, 180], ["seat", 20, -34, 180], ["planter", -34, -34, 0], ["crates", 78, -52, 0], ["tank", 88, -56, 0], ["silo", 80, -46, 0],
      ["seat", -44, -75, 0], ["seat", -46, -62.4, 0], ["seat", 4, -62.4, 0], ["seat", 46, -62.4, 0], ["crates", 66, -80, 0], ["tank", 74, -84, 90], ["shed", -68, -86, 0], ["seat", -4, -88, 180], ["cooler", 128, -40, 0], ["shed", 134, -26, 0]]) t.set(id, e, n, y, { road: 0.2 });
    for (const [id, e, n, y] of [["slabblocks", 30, 108, 0], ["slabblocks", 74, 109, 10], ["cart", 58, 108, 90], ["digger", -4, 109, 100], ["crates", -46, 109, 0], ["slabblocks", 119, 88, 90], ["block3", 100, 108.4, 0], ["block3", -28, 108.4, 0], ["block3", 119, 70, 0], ["slabblocks", 16, 124, 0], ["forktruck", 52, 124, 100], ["slabblocks", 90, 125, 0], ["block3", 134, 96, 90], ["slabblocks", 134, 78, 80],
      ["block3", -20, 124.4, 0], ["crates", 116, 126, 0], ["slabblocks", 40, 141, 0], ["digger", 70, 141, 270], ["block3", 14, 141, 0], ["flood", -40, 110, 0], ["flood", 104, 125, 0], ["flood", 60, 142, 0], ["flood", 121, 60, 0]]) t.set(id, e, n, y, { road: 0.2 });
    for (const [e, n] of [[-46, 25.6], [16, 27], [70, 52], [-80, 62], [72, 74], [-104, -4], [90, -8]]) t.set("flood", e, n, 0);
    // red rock takes over where the sawn stone ends
    for (const [id, e, n, y, h] of [["bluff", -80, 104, 200, 0], ["cragtall", -68, 118, 240, 2], ["cragtall", -46, 138, 220, 6], ["crag", -58, 128, 200, 3], ["bluff", -16, 157, 180, 8], ["bluff", 16, 158, 176, 8.5], ["bluff", 48, 158, 184, 8.5], ["bluff", 82, 157, 180, 8], ["cragtall", 112, 146, 150, 6], ["cragtall", 132, 140, 130, 5], ["bluff", 150, 116, 100, 3], ["bluff", 150, 86, 95, 3], ["cragtall", 144, 56, 100, 1], ["crag", 122, 50, 60, 1], ["cragtall", -92, 92, 250, -1], ["crag", -104, 84, 230, -1]]) t.add(id, e, n, y, h - 0.6);
    for (const h of [4, 8, 12]) for (const l of t.level.filter((q) => q.height === h)) for (let e = l.east - l.width / 2 + 7; e <= l.east + l.width / 2 - 5; e += 12) for (let n = l.north - l.depth / 2 + 6.6 + (l.depth < 20 ? 1.4 : 0); n <= l.north + l.depth / 2 - 5; n += 12) if (!t.put.some((p) => p.id.endsWith("flintfloor") && Math.abs(p.east - e) < 11.9 && Math.abs(p.north - n) < 11.9)) t.add("flintfloor", e, n, 0, h);
    for (let e = -8; e < 100; e += 12) for (const n of [76, 88]) if (!t.lines.some((l) => l.width > 5 && l.points.slice(1).some((b, i) => seg(e, n, l.points[i], b) < l.width / 2 + 5.9))) t.add("flintfloor", e, n, 0, 0);
    for (const [id, e, n, y] of [["verge", -38, -57, 20], ["verge", 7, -58, -10], ["verge", 54, -58, 12], ["verge", -15, -58, 170], ["vergestock", 31, -58, 0], ["planter", -41, -50, 0], ["planter", 8.6, -51, 0], ["planter", 31, -49, 0], ["verge", -43, -88, 10], ["verge", 1, -87, 0], ["verge", 45, -88, -8], ["planter", -22, -80, 0], ["planter", 23, -79, 0], ["tree", -39, -53, 0], ["tree", 30, -55, 40], ["tree", -23, -87, 90], ["tree", 23, -86, 10]]) t.set(id, e, n, y, { must: false, road: 0.3 });
    t.floors([-138, -42, 142, 70]);
    t.lamps(27);
    for (const [e, n, y] of [[-134, -30, 80], [-124, -50, 70], [-110, -90, 100], [-100, -72, 100], [128, -62, 120], [112, -84, 120], [-40, -91, 0], [44, -91, 5], [-90, 62, 30], [140, 30, 90]]) t.set("verge", e, n, y, { must: false });
    t.wild([[["cragtall", "crag"], 8, 14], [["boulders", "tree", "boulders"], 4, 56], [["tree", "brush"], 1.8, 50], [["brush", "brush", "tree"], 1.6, 80]], { reach: 175, edge: 0.05, where: (e, n) => !t.onAnyPad(e, n, 1) || (n < -43 && n > -63) || n < -66 });
    t.map(t.ground);
    t.marks.push({ id: "capture", ...spot(t.points(sheds[3], "capture")[0]) });
    t.mark("counter", t.the("store", "stock.3"));
    const back = t.points(sheds[3], "post");
    t.garrison([["guard", -104, -30, 215], ["guard", -121, 48, 300], ["guard", 104, -36, 130], ["guard", 95, 24, 60], ["gunner", back[0].east, back[0].north, 180, back[0].height], ["guard", -20, 18.6, 0, 0.08], ["gunner", 60, 105, 180, 4.05], ["gunner", ...post(t, "shop", "post.1", 0, 180)], ["guard", -86, 6, 270], ["guard", 20, 60 - 3, 180]]);
    t.staff({ sawshed: ["sawyer", "breaker", "fitter"].map((w) => (w === "sawyer" ? "quarryman" : w)), aframe: ["rigger", "controller"], coolant: ["tech"], shop: ["millwright"], quarryhome: ["custodian"], quarryhome2: ["medic"], mess: ["steward"], store: ["steward"] }, H, 16);
    t.walks([["quarryman", [[24, 105], [40, 105], [66, 106]]], ["quarryman", [[70, 121], [40, 122], [20, 120]]], ["breaker", [[118, 82], [118, 66]]], ["surveyor", [[20, 138], [54, 138], [80, 138]]], ["loader", [[35, 41], [51, 41], [51, 29]]], ["stevedore", [[19, 41], [20, 28], [35, 27]]], ["porter", [[-60, -40], [-20, -40], [30, -40]]], ["trader", [[60, -40], [14, -40], [4, -38]]],
      ["courier", [[-70, -57.6], [-60, -57], [-38, -57]]], ["runner", [[-40, -72.4], [10, -72.4], [60, -72.4]]], ["botanist", [[-44, -72], [-24, -72]]], ["orehand", [[-52, 78], [-30, 77], [-16, 82]]], ["handler", [[108, -6], [109, -13], [109, -22]]], ["fitter", [[-94, 45], [-88, 54], [-84, 58]]]], H);
    for (const [d, e, n, g] of [["node.silica", 82, 107, 2], ["node.silica", 30, 145, 2], ["node.ore.iron", -56, 95, 2], ["node.crystal", 134, 108, 2], ["node.ore.copper", 118, -92, 1], ["node.sulfur", -126, -82, 1]]) t.nodes.push({ def: d, east: e, north: n, grade: g });
    t.from = [20, -30];
    return t;
  },
  // ---- Anvil: ship engines are lifted, forged and sent on ----------------------------------------------------
  L6() {
    const t = new Place("L6", 6);
    t.pad(-86, -62, 86, 66, 0);
    t.road(7, [[-32, 2, 0], [-32, 50, 0], [40, 53, 0]], 1);                                  // behind the engine shed
    t.road(7, [[-67, 0, 0], [-67, -47, 0], [-13, -47, 0], [-13, 0, 0]], 1);                  // the repair loop
    t.road(2.5, [[-10, -40, 0], [36, -40, 0]], 1);
    t.add("engineshed", 5, 34.6, 180, 0); t.add("forgehall", -40, -25.6, 0, 0);
    t.add("drumrack", 17, -15, 0, 0); t.add("drumrack", 17, -26, 0, 0);
    t.add("mess", -56, 24, 180, 0); t.add("fuelstand", 60, -17, 0, 0); t.add("arcade", 62, 23, 180, 0);
    t.add("commast", -78, 42, 0, 0); t.add("jib", 4, -50, 0, 0); t.add("scaleplate", 58, 9.4, 0, 0); t.add("cabin", 76, -44, 270, 0);
    t.add("banner_long", 5, 26.4, 180, 7.6);
    t.keepDoors();
    for (const [e, n, y] of [[-78, 9.4, 270], [-78, -10, 270], [-60, 8.6, 180], [78, 8.6, 90], [79, -8, 90], [49, 9, 90], [48, 60, 0], [31, 60, 0], [48.6, -34, 180], [58, -42, 150], [-40, 56, 330], [-24, -8.6, 0]]) t.set("banner", e, n, y);
    for (const [id, e, n, y] of [["enginestand", -24, 14, 20], ["enginestand", 32, 12, 70], ["enginestand", -4, -56, 0], ["enginestand", 10, -57, 90], ["enginestand", 26, 45, 0], ["enginestand", 20, -52, 40], ["hulk", 64, 43, 200],
      ["crates", -20, 24, 0], ["crates", 31, 34, 90], ["freight", 34, 24, 90], ["coils", -22, 36, 90], ["block3", -6, 9, 0], ["block3", 16, 9, 0], ["guard", 24, 8.4, 180], ["guard", -18, 8.4, 180], ["crates", -24, -12, 0],
      ["scrap", -4, -29, 0], ["scrap", 2, -34, 0], ["skip", -60, -20, 90], ["crates", -61, -32, 0], ["beams", -75, -26, 90], ["coils", -20, -34, 90], ["orepile", -44, -55, 0], ["orepile", -34, -56, 30], ["cart", -26, -54, 0], ["trailer", -54, -56, 90],
      ["block3", 0, -9, 0], ["block3", 30, -9.4, 0], ["crates", 30, -20, 90], ["freight", 28, -33, 0], ["skip", 14, -34, 0], ["tank", 72, -28, 0], ["crates", 50, -26, 0], ["block3", 50, -9.4, 0], ["guard", 70, -9, 0], ["shelter", 68, -50, 0],
      ["stall", 54, 12.6, 180], ["stalltools", 70, 12.6, 180], ["seat", 62, 13, 180], ["planter", 78, 16, 0], ["planter", 47, 24, 0], ["seat", 47.6, 30, 90], ["crates", 50, 52, 0], ["skip", 78, 34, 90], ["block3", 48, 44, 90],
      ["seat", -46, 10.6, 180], ["seat", -66, 10.6, 180], ["planter", -50, 10.4, 0], ["planter", -40, 12, 0], ["shelter", -76, 20, 90], ["crates", -46, 38, 0], ["tank", -60, 42, 0], ["block3", -74, -12, 90], ["block3", -80, 28, 90], ["crates", -78, -40, 90], ["vergestock", 24, 60, 0]]) t.set(id, e, n, y, { road: 0.2 });
    for (const [e, n] of [[-38, 14], [36, -46], [-72, -54], [44.6, 40], [-6, -14]]) t.set("flood", e, n, 0);
    t.floors([-84, -60, 84, 64]);
    t.lamps(28);
    for (const [e, n, y] of [[-88, 24, 90], [-92, -26, 85], [90, 30, 95], [92, -24, 90], [-10, 68, 0], [-60, -66, 0], [20, -66, 0], [84, -60, 45]]) t.set("verge", e, n, y, { must: false });
    t.wild([[["boulders", "crag", "boulders"], 5, 16], [["tree", "tree", "brush"], 1.8, 24], [["brush"], 1.6, 26]], { reach: 120, edge: 0.4, where: (e, n) => !t.onAnyPad(e, n, -2) });
    t.map(t.ground);
    t.marks.push({ id: "capture", ...spot(t.the("engineshed", "capture")) });
    t.mark("counter", t.the("engineshed", "stock.0"));
    t.garrison([["guard", -72, 8, 270], ["guard", 74, -8, 90], ["gunner", ...post(t, "engineshed", "post.0", 0, 180)], ["gunner", 20, 41, 0, 8.3], ["guard", -8.6, 38, 90, 0.08], ["guard", -20, -36, 90]]);
    t.staff({ engineshed: ["millwright", "fitter", "fitter"], forgehall: ["smelter", "caster"], drumrack: ["handler"], mess: ["steward"] }, H, 6);
    t.walks([["stevedore", [[28.6, 24], [28.6, 33], [28.6, 41]]], ["breaker", [[-6, -33], [4, -38], [12, -38]]], ["loader", [[51, 34], [58, 31], [70, 31]]], ["trader", [[58, 8], [66, 8], [70, 8.4]]]], H);
    t.nodes.push({ def: "node.wreck", east: 40, north: -60, grade: 2 }, { def: "node.carbon", east: -84, north: 60, grade: 2 });
    return t;
  },

  // ---- Sinter: the outpost under the black stack, its south side a trench -------------------------------------
  L10() {
    const t = new Place("L10", 10);
    t.pad(-74, -33.8, 70, 60, 0); t.pad(-74, -62, -28.2, -33.8, 0); t.pad(58.2, -62, 70, -33.8, 0); t.pad(-28.2, -62, 58.2, -52.2, 0);
    t.pad(-26, -50, 56, -36, -4);
    t.road(7, [[-37, 38, 0], [-46, 42, 0], [-66, 42, 0], [-71, 34, 0], [-71, 2, 0]], 1);     // the convoy's turn round the stores
    t.road(2.5, [[-20, -43, -4], [50, -43, -4]], 0);
    t.add("towergate", 49, 0, 90, 0); t.add("trussgate", -27, 0, 270, 0);
    t.line("rampart", [-27, 12.8], [-27, 52.8], 270); t.line(["rampart", "rampartwalk"], [-27, -14.2], [-27, -30.2], 270);
    t.line(["rampart", "rampartwalk", "rampart", "rampart", "rampart"], [49, 14.4], [49, 54.4], 90); t.line("rampart", [49, -14.4], [49, -30.4], 90);
    t.line("screen", [-25, 54], [47, 54], 0); for (const p of t.put) if (/screen/.test(p.id)) p.with = "screen";
    t.join.push(["screen", "screen"]); t.add("rampartend", -27, 54.2, 0, 0); t.add("rampartend", 49, 55.8, 0, 0);
    t.line("rampart", [-25.6, -31.6], [6.4, -31.6], 180); t.line("rampart", [13.6, -31.6], [45.6, -31.6], 180);
    for (const [e, n] of [[-27, -31.6], [49, -31.8], [7.6, -31.6], [12.4, -31.6]]) t.add("rampartend", e, n, 0, 0);
    // the trench: its walls, stairs at both ends and one up to the postern
    t.add("steps", 10, -37.4, 180, -4); t.add("steps", -24.6, -43, 90, -4); t.add("steps", 54.6, -43, 270, -4);
    t.line("retain", [-26, -36.4], [6, -36.4], 180, 8, -4); t.line("retain", [14, -36.4], [54, -36.4], 180, 8, -4); t.line("retain", [-26, -49.6], [54, -49.6], 0, 8, -4);
    for (let e = -26; e <= 54; e += 4) t.add("path", e, -51.8, 0, 0);
    t.add("sinterhall", 1, 24, 180, 0); t.add("relay", 35.6, 33, 180, 0);
    t.add("mess", 0.6, -19.4, 0, 0); t.add("fuelstand", 34, -20, 0, 0);
    t.add("store", -56, 23, 180, 0); t.add("cabin", -60, -20, 90, 0); t.add("checkpoint", 60, 12, 90, 0);
    t.keepDoors();
    t.keep.push(...[[10, -28], [10, -43], [-18, -43], [48, -43]].map(([e, n]) => ({ e, n, r: 2.6 })));
    for (const [e, n, y] of [[-32, 13, 270], [-32, -13.4, 270], [-66, -9, 270], [-46, 9, 180], [55, 17, 90], [55, -17, 90], [62, 17, 90], [-38, 54, 330], [-29, 58, 330], [-46, -48, 200], [-31.6, -34, 200], [31, 20.4, 180], [40.4, 20.4, 180], [58, -50, 120]]) t.set("banner", e, n, y);
    for (const [id, e, n, y] of [["block3", 24, 10, 0], ["crates", 26, 24, 0], ["crates", 24, 36, 90], ["freight", 12, 42, 0], ["tank", -4, 44, 0], ["tank", -14, 44, 0], ["orepile", 22, 46, 0], ["skip", 30, 48, 0], ["cart", 0, 38, 90], ["coils", -22, 30, 90], ["skip", -22, 16, 90], ["block3", 30, 13, 20], ["guard", 40, 14, 180], ["crates", 44, 44, 0],
      ["seat", -5, -8, 0], ["seat", 6, -8, 0], ["planter", 0.6, -8, 0], ["planter", 10, -9, 0], ["crates", 13, -14, 0], ["block3", 18, -9, 0], ["trailer", 20, -21, 0], ["crates", 26, -10, 90], ["block3", 42, -10, 0], ["scrap", 14, -26, 0], ["skip", 44, -26, 90], ["crates", -21, -26, 0],
      ["block3", -20, -47, 0], ["block3", 0, -39.6, 0], ["crates", 22, -46, 0], ["block3", 34, -40, 0], ["pipes", 0, -56, 0], ["pipes", 12.4, -56, 0], ["pipesend", 21.4, -56, 0],
      ["trailer", -64, 7.6 + 3, 90], ["crates", -46, 34, 0], ["freight", -58, 50, 0], ["skip", -48, 12, 0], ["shelter", -50, -11, 0], ["block3", -46, -14, 90], ["crates", -66, -32, 0], ["scrap", -56, -40, 0], ["tank", -48, -36, 90], ["block3", 62, -10, 30], ["guard", 64, -14, 60], ["crates", 64, 22, 0], ["flood", 62, 40, 0]]) t.set(id, e, n, y, { road: 0.2 });
    for (const [e, n] of [[-21.6, 8.6], [44, 10 + 12], [-52, -28], [26, -28]]) t.set("flood", e, n, 0);
    t.floors([-74, -32, 70, 58]);
    t.lamps(30);
    for (const [e, n, y] of [[-78, 20, 90], [-78, -40, 85], [76, 30, 95], [76, -44, 90], [20, 64, 0], [-10, 65, 10]]) t.set("verge", e, n, y, { must: false });
    t.wild([[["cragtall", "crag"], 8, 9], [["boulders", "tree", "boulders"], 4, 18], [["brush", "brush", "tree"], 1.6, 24]], { reach: 118, edge: 0.35, where: (e, n) => !t.onAnyPad(e, n, 0) });
    t.map(t.ground);
    t.marks.push({ id: "capture", ...spot(t.the("relay", "capture")) });
    t.mark("counter", t.the("store", "stock.3"));
    t.garrison([["guard", -34, 8.4, 270], ["guard", -22.6, -8.6, 270], ["guard", 57, 7.6, 90], ["guard", 57, -8, 90], ["gunner", ...post(t, "towergate", "post.0", 0, 90)], ["gunner", ...post(t, "towergate", "post.1", 0, 90)], ["gunner", ...post(t, "trussgate", "post.0", 0, 270)], ["gunner", ...post(t, "sinterhall", "post.0", 0, 180)],
      ["gunner", ...post(t, "relay", "post.0", 0, 180)], ["guard", 35.6, 37.4, 180, 0.08], ["guard", 30.4, 33, 90, 0.08], ["guard", 6, -43, 90], ["guard", 14, 50, 180], ["guard", -9, -17, 0, 0.08]]);
    t.staff({ sinterhall: ["smelter", "millwright"], relay: ["analyst"] }, H, 3);
    t.walks([["stevedore", [[-46, 7.6], [-54, 7.4], [-62, 7.6]]]], H);
    t.nodes.push({ def: "node.sulfur", east: 64, north: -56, grade: 2 });
    return t;
  },
  // ---- Cinder Cut: ore is broken, carried over the town on a belt, weighed and sorted --------------------------
  L2() {
    const t = new Place("L2", 2);
    t.pad(-122, -106, 122, 106, 0);
    t.road(7, [[-54, 0, 0], [-47, 14, 0], [-47, 56, 0], [-43, 61, 0], [45, 61, 0], [49, 56, 0], [49, 0, 0]], 1);   // the ore round, under the belt twice
    t.road(7, [[-54, -36, 0], [40, -36, 0]], 1);                                              // the street of houses
    t.road(7, [[-60, -36, 0], [-84, -36, 0]], 1);
    t.road(2.5, [[-42, -67.6, 0], [32, -67.6, 0]], 0);
    t.road(7, [[49, 58, 0], [96, 62, 0], [118, 48, 0], [119, 6, 0]], 1);
    // the works
    t.add("crusher", -71, 46, 180, 0); t.add("orebays", 88, 37, 180, 0); t.add("scalehall", 18, 29, 180, 0); t.add("sorthall", 14, 84, 180, 0);
    for (const e of [-43.8, -19.8, 4.2, 28.2, 52.2]) t.add("beltspan", e, 46, 0, 0).with = "belt";
    t.join.push(["beltspan", "beltspan"], ["slagbank", "slagbank2"], ["crusher", "beltspan"]);
    t.add("scaleplate", -24, 24, 0, 0); t.add("weigh", -84, -16, 180, 0);
    t.add("haulgarage", 74, -31, 270, 0); t.add("shop", -102, 22, 180, 0); t.add("store", 98, -62, 0, 0); t.add("pad", -100, -72, 0, 0);
    t.add("fuelstand", 64, 20, 180, 0); t.add("commast", -112, 60, 0, 0);
    // the houses: two rows, backs to a garden lane
    [["cinderhouse2", -34], ["cinderhouse", -20], ["cinderhouse2", -6], ["cinderhouse", 8], ["cinderhouse2", 22]].forEach(([id, e]) => t.add(id, e, -53, 0, 0));
    [["cinderhouse", -36], ["cinderhouse2", -22], ["cinderhouse", -8], ["cinderhouse2", 6], ["cinderhouse", 20]].forEach(([id, e]) => t.add(id, e, -84, 180, 0));
    t.add("mess", -12, -17, 180, 0); t.add("arcade", 16, -17, 180, 0);
    for (const e of [92, 101, 110]) t.add("glasshouse", e, -91, 0, 0);
    t.add("beds", 36, -96, 0, 0); t.add("beds", 50, -96, 0, 0);
    [["slagbank", -78, 112, 180, 0], ["slagbank2", -46, 114, 176, 0], ["slagbank", -14, 113, 183, 0], ["slagbank2", 18, 114, 178, 0], ["slagbank", 50, 112, 184, 0], ["slagbank2", 82, 108, 192, 0], ["slagbank", 112, 98, 208, 0], ["slagbank2", -110, 104, 164, 0]].forEach((p) => { t.add(...p).with = "slag"; });
    t.keepDoors();
    for (const [e, n, y] of [[-64, -50, 200], [-46.6, -50, 180], [-64, -28, 180], [-62, 9.4, 270], [-116, 14, 270], [-100, -10, 270], [48, -48, 180], [34, -46, 180], [32, -9, 90], [60, -10, 90], [106, 10, 60], [106, -10, 90], [58, 10, 60], [-8, 12, 180], [36, 14, 180], [4, 14, 180], [-14, 68, 180], [44, 68, 180]]) t.set("banner", e, n, y);
    for (const [id, e, n, y] of [["loader", 72, 17, 200], ["loader", 102, 18, 170], ["loader", 86, 78, 100], ["digger", -92, 82, 160], ["cart", -36, 68, 90], ["cart", 70, 64, 90], ["skip", 60, 32, 0], ["skip", -52, 72, 0], ["orepile", -78, 76, 0], ["orepile", 72, 82, 0], ["orepile", 64, 78, 40], ["spoil", 100, 84, 0],
      ["trailer", -28, 74, 0], ["trailer", 48, 84, 0], ["trailer", -100, -40, 0], ["trailer", -110, -40, 0], ["freight", -90, -44, 0], ["freight", -74, -48, 90], ["freight", -74, -54, 90], ["crates", -76, -62, 0], ["crates", -82, -50, 0], ["shelter", -72, -74, 270], ["flood", -80, -88, 0], ["tank", -120, -50, 0], ["skip", -66, -88, 0],
      ["crates", -20, 86, 0], ["skip", -20, 94, 0], ["pipes", -98, 38, 0], ["tank", -96, 46, 90], ["silo", -106, 42, 0], ["beams", -100, 60, 90], ["scrap", -98, 70, 0], ["block3", -40, 38, 90],
      ["block3", -30, 10, 0], ["block3", 40, 10, 0], ["block3", 31, 10.4, 0], ["guard", -14, 10, 180], ["crates", -2, 20, 0], ["crates", 38, 26, 90], ["freight", 40, 34, 90], ["skip", -38, 24, 90], ["block3", -36, 14, 90], ["crates", -12, 36, 90], ["seat", 10, 50.6, 0], ["seat", -10, 41, 0], ["planter", 0, 41, 0], ["planter", 34, 41, 0], ["crates", -30, 41, 0], ["block3", 18, 41, 0], ["crates", 24, 52, 0], ["coils", -6, 52, 90], ["scrap", -30, 52, 0], ["crates", 40, 51, 0], ["block3", 5, 53, 0],
      ["seat", -18, -30, 180], ["seat", -4, -30, 180], ["planter", -26, -29, 0], ["planter", 2, -30, 0], ["stall", -38, -14, 90], ["stalltools", -38, -24, 90], ["seat", -30, -20, 90], ["tree", 31, -15, 0], ["planter", 31, -20, 0], ["seat", 16, -29.6, 180], ["planter", 26, -29.6, 0], ["shelter", -42, -8.6, 180], ["planter", -27, -42.6, 0], ["planter", 1, -42.6, 0], ["planter", 29, -44, 0], ["seat", -13, -42.6, 0], ["seat", 15, -42.6, 0],
      ["tree", -27, -62, 0], ["tree", 1, -62, 0], ["tree", 15, -73, 0], ["planter", -29, -74, 0], ["seat", -14, -72, 180], ["seat", 28, -62, 0], ["shed", 30, -86, 180], ["tank", -48, -80, 90], ["tree", -46, -92, 0], ["tree", 20, -99, 0], ["shed", 116, -78, 0], ["tree", 82, -84, 0], ["seat", 97, -80, 180],
      ["drumrack", 100, -24, 90], ["crates", 88, -8.8, 0], ["block3", 98, -9, 0], ["trailer", 110, -40, 0], ["skip", 60, -46, 0], ["scrap", 90, -46, 0], ["crates", 60, -52, 90], ["enginestand", 92, -36, 30], ["block3", 54, -56, 30], ["block3", 112, -12, 90], ["freight", 112, -26, 0], ["crates", 84, -56, 0], ["trailer", 82, -72, 90],
      ["crates", 70, 9, 0], ["crates", 86, 12, 0], ["block3", 78, 10, 0], ["guard", 94, 10, 180], ["sign", -62, -98, 0], ["crates", -87, 14, 0], ["block3", -117, 10, 60], ["stall", -78, 20, 180]]) t.set(id, e, n, y, { road: 0.2 });
    for (const [e, n] of [[-60, 24], [-40, 33], [56, 66], [-60, 78], [58, 12], [-60, -20], [46, -30], [-92, -56], [110, -52], [36, -72]]) t.set("flood", e, n, 0);
    t.floors([-120, -104, 118, 100]);
    t.lamps(30);
    for (const [e, n, y] of [[-126, 40, 90], [-126, -22, 90], [-126, -80, 85], [126, -30, 90], [126, -80, 95], [-90, -110, 0], [0, -110, 0], [60, -110, 0], [124, 60, 90]]) t.set("verge", e, n, y, { must: false });
    t.wild([[["cragtall", "crag"], 8, 9], [["boulders", "crag"], 5, 16], [["tree", "tree", "brush"], 1.8, 30], [["brush"], 1.6, 40]], { reach: 158, edge: 0.4, where: (e, n) => !t.onAnyPad(e, n, -2) });
    t.map(t.ground);
    t.marks.push({ id: "capture", ...spot(t.the("scalehall", "capture")) });
    t.mark("counter", t.the("store", "stock.3"));
    t.garrison([["guard", -61, -58, 190], ["guard", -118, 7, 270], ["guard", 110, 8.6, 60], ["guard", 44, -52, 170], ["gunner", ...post(t, "scalehall", "post.0", 0, 0)], ["gunner", ...post(t, "scalehall", "post.1", 0, 0)], ["gunner", ...post(t, "crusher", "post.0", 0, 180)], ["gunner", ...post(t, "sorthall", "post.0", 0, 180)], ["guard", 8, 26, 90, 0.08], ["guard", 66, 48, 270]]);
    t.staff({ crusher: ["breaker", "millwright"], scalehall: ["planner", "trader"], sorthall: ["sorter", "sorter", "sorter", "analyst"], haulgarage: ["fitter", "tech"], shop: ["fitter"], store: ["porter"], mess: ["steward"], glasshouse: ["botanist"], cinderhouse: ["steward", "courier"], cinderhouse2: ["medic", "trader"] }, H, 15);
    t.walks([["orehand", [[-20, 41], [-8, 38], [-2, 38]]], ["stevedore", [[79, 25.6], [88, 25.6], [97, 25.6]]], ["belttech", [[-30, 46], [-20, 46], [-10, 46]]], ["courier", [[-10, -28.6], [4, -28.6], [20, -28.6]]], ["steward", [[-28, -41], [-6, -41], [12, -41]]], ["runner", [[-26, -67.6], [-6, -67.6], [14, -67.6]]],
      ["surveyor", [[-24, 30], [-34, 30], [-24, 15]]], ["loader", [[-70, -42], [-79, -42], [-87, -48]]], ["medic", [[36, -75], [48, -78], [60, -79]]], ["porter", [[80, -80], [88, -80], [104, -80]]], ["breaker", [[60, 74], [76, 72], [86, 72]]], ["custodian", [[-34, -30], [-34, -22], [-34, -14]]], ["tech", [[92, -14], [93, -26], [94, -40]]], ["analyst", [[-16, 74], [-16, 90], [-15, 97]]], ["marshal", [[-66, 8.4], [-74, 8.4], [-83, 8.4]]]], H);
    t.nodes.push({ def: "node.ore.iron", east: -60, north: 88, grade: 3 }, { def: "node.ore.iron", east: 112, north: 78, grade: 2 }, { def: "node.ore.copper", east: 60, north: 92, grade: 3 }, { def: "node.ore.copper", east: -108, north: 82, grade: 2 }, { def: "node.carbon", east: 112, north: -96, grade: 2 }, { def: "node.sulfur", east: -110, north: -98, grade: 2 });
    return t;
  },
};
const spot = (q) => ({ east: r2(q.east), north: r2(q.north), height: r2(q.height) }), r2 = (v) => Math.round(v * 100) / 100 + 0;
/** Where a piece has a post: the i-th of its kind. */
function post(t, id, name, i, yaw) { const q = t.the(id, name, i); return [q.east, q.north, yaw ?? (((q.yaw % 360) + 360) % 360), q.height]; }

const id = process.argv[2];
if (!PLACES[id]) { console.error(`usage: league.mjs ${Object.keys(PLACES).join("|")}`); process.exit(1); }
const place = PLACES[id]();
if (arg('look')) { const [e0, n0, w, h] = arg('look').split(',').map(Number); for (let n = n0 + h; n > n0; n -= 0.5) console.log(String(n).padStart(6), Array.from({ length: w * 2 }, (_, i) => { const c = place.m.at(e0 + i / 2, n); return place.m.no[c] === 1 ? '#' : (Math.floor(place.m.g[c] + 0.2) + 100).toString(36).at(-1); }).join('')); process.exit(0); }
process.exit(place.finish("art/tools/sites/league.mjs", place.from ?? [0, 6], arg("force")));
