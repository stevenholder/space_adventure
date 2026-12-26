/**
 * The Kiln League's ten places outside Red Trestle (docs/FRONTIER.md "What a place may cost"): lays one
 * out, checks it, writes server/data/frontier/sites/<ID>.json. What stands where comes from the plans in
 * docs/visual/frontier; the roads of the network come in where layouts.json says.
 *
 * node art/tools/sites/league.mjs L9 [--ground=<out of heights.mjs>.h] [--force]
 */
import { Town, along, turn } from "./town.mjs";

const FLOOR = { yardbig: 12, yard: 6, yardhalf: 3, paving: 6, path: 2, pad: 13, ruts: 6 };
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
    for (const [e, n] of [[-22.6, 9.4], [30, -8.4]]) t.set("flood", e, n, 0);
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
};
const spot = (q) => ({ east: r2(q.east), north: r2(q.north), height: r2(q.height) }), r2 = (v) => Math.round(v * 100) / 100 + 0;
/** Where a piece has a post: the i-th of its kind. */
function post(t, id, name, i, yaw) { const q = t.the(id, name, i); return [q.east, q.north, yaw ?? (((q.yaw % 360) + 360) % 360), q.height]; }

const id = process.argv[2];
if (!PLACES[id]) { console.error(`usage: league.mjs ${Object.keys(PLACES).join("|")}`); process.exit(1); }
process.exit(PLACES[id]().finish("art/tools/sites/league.mjs", [0, 6], arg("force")));
