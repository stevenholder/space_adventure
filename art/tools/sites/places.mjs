/**
 * Writes server/data/frontier/sites/<id>.json for the small places of the frontier (docs/FRONTIER.md,
 * "A small place"). Not to be edited by hand.
 *
 *   node art/tools/sites/places.mjs --ground          the ground as it is without them (once, and after
 *                                                     a change to the generator, the map or a city)
 *   node art/tools/sites/places.mjs [id or kind ...]  lays them out and writes them (all without a name)
 *   node art/tools/sites/places.mjs --people          moves who stands in a wall or a crate out of it, in the
 *                                                     files as they are (server: TestPeopleStandFree)
 *   node art/tools/sites/places.mjs --check           the ground as it is with them, and what is wrong
 *
 * The dumps lie in $SA_PLACES (else art/build/places). An arrangement is a function that builds in
 * the plan's own frame: the way comes in from below and ends at 0, 0. Every place tries all those of its
 * kind, both ways round, and takes the one that fits its ground, that its neighbours do not have.
 */
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { Town, out, piece, turn } from "./town.mjs";
import { KIT, LIMIT, Place, dump, free, stream } from "./small.mjs";
import { SPECIAL } from "./special.mjs";
import { check } from "./places_check.mjs";

const here = path.dirname(fileURLToPath(import.meta.url)), root = path.resolve(here, "../../..");
const store = process.env.SA_PLACES ?? path.join(root, "art/build/places"), args = process.argv.slice(2);

function measure(name, bare) {
  fs.mkdirSync(store, { recursive: true });
  const server = path.join(root, "server"), overlay = path.join(store, "overlay.json");
  fs.writeFileSync(overlay, JSON.stringify({ Replace: { [path.join(server, "internal/frontier/zz_places_test.go")]: path.join(here, "places.go.txt") } }));
  const run = spawnSync("go", ["test", "-count=1", "-overlay", overlay, "-run", "^TestPlaces$", "./internal/frontier"], { cwd: server, stdio: "inherit", env: { ...process.env, SA_BARE: bare ? "1" : "", SA_HEIGHTS: path.join(store, name) } });
  if (run.status) process.exit(run.status);
}

// ==== what several arrangements use =========================================================================

/** A cottage and what a household has around it. */
function home(p, x, y, a, o = {}) {
  const q = p.at(`cottage_${p.f}`, x, y, a, o), s = p.rng() < 0.5 ? 1 : -1;
  p.by(q, "woodpile", s * 5.1, -0.8, 90 * s, { slip: 0.8 });
  p.by(q, "garden", -s * 7.2, 1, 0) || p.by(q, "garden", 0, -5.8, 0);
  if (p.rng() < 0.6) p.by(q, "stores", s * 5.4, 3.4, 20 * s, { slip: 0.8 });
  return q;
}
/** Stock: boxes of the faction in an L, small things before them. */
function stock(p, x, y, a, boxes = 2) {
  const c = Math.cos(a * Math.PI / 180), s = Math.sin(a * Math.PI / 180), at = (u, v) => [x + c * u + s * v, y + c * v - s * u], F = p.F;
  if (p.f === "a") { p.at("struct.common.crates", ...at(-1.5, 0), a); p.at("struct.common.pallet", ...at(1.4, 0.3), a, { must: false }); if (boxes > 1) p.at("struct.common.crates", ...at(4.2, -0.2), a + 12, { must: false }); return; }
  p.at(F.box[0], ...at(0, 0), a);
  if (boxes > 1) p.at(F.box[1], ...at(5.4, 2.6), a + 90, { must: false });
  p.at("struct.common.pallet", ...at(-1.6, 3), a + p.rng.in(-15, 15), { must: false });
  if (boxes > 2) p.at("struct.common.crates", ...at(1.4, 3.1), a + 8, { must: false });
}
function power(p, x, y, a, banks = 2) {
  for (let i = 0; i < banks; i++) p.at("solar", x, y + i * 4.4, a, { must: i === 0, slip: 2.4 });
}
/** A fire and what stands around it. */
function camp(p, x, y, a) { const q = p.at("campfire", x, y, a, { slip: 3 }); p.by(q, "stores", 3.6, -2.2, -60); p.by(q, "woodpile", -4.2, -1.4, 80); return q; }
/** The edge of the place: rocks and green where the yard ends, thicker behind. */
function dress(p, { rocks = 3, trees = 4, bushes = 6, r = 30 } = {}) {
  p.some(p.rocks(), rocks, 0, 6, r * 0.6, r, { road: 2.5 });
  p.some(p.land.tree, trees, 0, 8, r * 0.55, r + 4, { road: 2.5 });
  p.some(p.land.bush, bushes, 0, 6, 9, r + 2, { road: 1, gap: 0.5 });
}
function lamps(p, ...spots) { for (const [x, y, a = 0] of spots) p.at(p.F.lamp, x, y, a, { must: false, slip: 2.4 }); }
/** Where one leaves the way: who lives here, and a light. */
function entry(p, y = -19) { p.at(`sign_${p.at0.type}`, 4.6, y, 180, { must: false, slip: 3, road: 0.9 }); }
/** Rock around the back of something that is said to lie in a hill, and the hill itself. */
function hill(p, x, y, w, h = 4) {
  p.yard(x, y + 9, w, 9, h);
  p.at(p.rng.of(p.land.outcrop), x - w / 2 - 3, y - 1, -20, { slip: 3, must: false, turnBy: 20 });
  p.at(p.rng.of(p.land.outcrop), x + w / 2 + 3, y - 2, 25, { slip: 3, must: false, turnBy: 20 });
}

// ==== the kinds =============================================================================================
// Each arrangement: [its name, what it builds]. A yard goes before what stands on it.

const KINDS = {
  hamlet: [
    ["green", (p) => {                                    // homes around a common with the well in its middle
      p.yard(0, 13, 60, 50);
      p.lane(3, [[0, 0], [9.5, 6], [9.5, 19], [0, 25], [-9.5, 19], [-9.5, 6], [0, 0]]);
      p.at("well", 0, 13, 180);
      p.at("bakehouse", 0, 34, 180, { slip: 3 });
      home(p, -20, 5, 90); home(p, -20, 21, 90, { slip: 2.4 }); home(p, 20, 5, -90); home(p, 20, 21, -90, { slip: 2.4 });
      p.at("washing", 13.5, 32.5, 200, { slip: 3 });
      p.at(p.F.seat, -4.5, 9, 40, { must: false }); p.tree(4.5, 16.5); p.tree(-4.5, 18);
      p.at(`stall_${p.f}`, 6, -3, -90, { slip: 3 });
      lamps(p, [-5, 4], [5, 22], [13, 13]);
    }],
    ["street", (p) => {                                   // two rows along a street, a longhouse across its end
      p.yard(0, 15, 44, 60);
      p.lane(4, [[0, 0], [1.5, 12], [-1.5, 22], [0, 31]]);
      home(p, -10.5, 4, 90); home(p, -11.5, 17.5, 90); p.at("bakehouse", 11.5, 5, -90, { slip: 2 }); home(p, 11.5, 19, -90, { slip: 2 });
      p.at(`bunkhouse_${p.f}`, 0, 39, 180, { slip: 2 });
      p.at("washing", -12, 30, 90, { slip: 3 }); p.at("well", 7.5, 29, -90, { slip: 2 });
      p.at(`stall_${p.f}`, -6.5, -5.5, 90, { slip: 2 });
      stock(p, 8, -7, -90, 1);
      lamps(p, [4, 12], [-4.5, 25], [4, 32]);
    }],
    ["terraces", (p) => {                                 // two floors on a slope, the upper row looks over the roofs of the lower
      const up = Math.max(-2.6, Math.min(2.6, Math.round((mean(p, 0, 30, 24, 8) >= 0 ? 2.2 : -2.2) * 10) / 10));
      p.yard(0, 3, 56, 28); p.yard(0, 32, 56, 21, up);
      p.lane(3, [[0, 0, 0], [0, 10, 0], [0, 26, up], [0, 32, up]]);
      p.at("bakehouse", 14, 5, -90, { slip: 2 }); home(p, -15, 1, 90, { slip: 2 });
      home(p, -19, 35, 180, { slip: 2 }); home(p, -7.5, 36, 180, { slip: 2 }); home(p, 9, 36, 180, { slip: 2 }); 
      p.at("washing", 20, 32, 180, { slip: 3 }); p.at("well", -5, 9, 0, { slip: 2 });
      p.row("drywall", -26, 23, -4, 23, 6.1); p.row("drywall", 4, 23, 26, 23, 6.1);
      p.at(p.F.seat, 7, 27, 0, { must: false });
      lamps(p, [4, 9], [3.5, 30], [-12, 26]);
    }],
    ["court", (p) => {                                    // a walled garden, the houses turned in to it
      p.yard(0, 15, 54, 54);
      p.lane(3, [[0, 0], [0, 12], [0, 24]]);
      p.row("drywall", -18, 1, -4, 1, 6.1); p.row("drywall", 4, 1, 18, 1, 6.1);
      home(p, -13, 14, 90); home(p, 13, 14, -90); p.at("bakehouse", -8, 31, 160, { slip: 3 }); home(p, 8.5, 33, 190, { slip: 3 });
      p.at("shrine", 0, 27.5, 180, { slip: 2 }); p.tree(-4.5, 8); p.tree(4.5, 21);
      p.at("garden", -4.5, 20, 0); p.at("garden", 5, 9, 90, { must: false });
      p.at("washing", 20, 27, -120, { slip: 3 }); p.at("well", 4.8, 4.2, 200, { must: false });
      camp(p, -9, -7, 0);
      lamps(p, [-3.6, 3], [3.6, 15], [0, 31]);
    }],
    ["travellers", (p) => {                               // a longhouse and a market for those who pass
      p.yard(0, 10, 62, 44);
      p.lane(5, [[0, 0], [-6, 6], [-18, 7]]);
      p.at(`bunkhouse_${p.f}`, 4, 25, 180, { slip: 2 }); p.at("bakehouse", 21, 15, -90, { slip: 2 });
      p.at(`stall_${p.f}`, 3, 12, 180); p.at(`stall_${p.f}`, 8.5, 12, 180); p.at(`stall_${["c", "l", "a"][(p.rng() * 3) | 0]}`, -2.5, 12.5, 180, { slip: 2 });
      p.at("rover", -14, 11.5, 90, { slip: 2 }); p.at("rover_red", -19, 2, 70, { slip: 2 });
      camp(p, 10, -4, 0); p.at("washing", -13, 24, 150, { slip: 3 }); p.at("well", -5, 18, 180, { slip: 2 });
      home(p, -24, 20, 110, { slip: 3 }); stock(p, 21, -2, -90, 1);
      lamps(p, [0, 8], [12, 18], [-10, 12]);
    }],
    ["horseshoe", (p) => {                                // homes on a curve, all of them with the same view
      p.yard(0, 14, 66, 52);
      for (const [a, k] of [[-75, 0], [-38, 1], [0, 2], [38, 3], [75, 4]]) { const s = Math.sin(a * Math.PI / 180), c = Math.cos(a * Math.PI / 180); if (k === 2) p.at("bakehouse", 0, 33, 180, { slip: 2 }); else home(p, 24 * s, 9 + 23 * c, a + 180, { slip: 2 }); }
      p.at(`stall_${p.f}`, -6, 9, 150); p.at("well", 6, 11, 200); camp(p, 0, 18, 0);
      p.at("washing", 25, -4, -60, { slip: 3 }); p.at("fishrack", -24, -5, 60, { must: p.coast, slip: 2 });
      stock(p, -11, -6, 90, 1);
      lamps(p, [-8, 17], [8, 17], [4.5, 3]);
    }],
  ],

  farm: [
    ["bands", (p) => {                                    // long bands of crop either side of a farm lane, the barn at its end
      p.yard(0, 14, 58, 54);
      p.lane(4, [[0, 0], [0, 14], [0, 26]]);
      for (const s of [-1, 1]) for (let i = 0; i < 4; i++) p.at(`crop_${i % 3 === 2 ? other(p) : p.land.crop}`, s * (9 + 0.6 * i), 2 + i * 6.9, 0, { slip: 0.8, must: i < 2 });
      for (const s of [-1, 1]) p.at(`crop_${p.land.crop}`, s * 19.5, 9 + (s > 0 ? 0 : 7), 0, { must: false });
      p.at("barn", 0, 34, 0, { slip: 1.6 }); p.at("dryer", 13, 34, 180, { slip: 2 }); p.at("header", -15, 35, 160, { slip: 2 });
      p.at("tractor", 4.8, -4, 160, { slip: 3 }); p.at(`harvest_${p.land.crop}`, 7.5, 29.6, 0, { slip: 2 });
      p.at(`cottage_${p.f}`, 23, 23, -90, { slip: 3 }); p.row("fence", -27, -8, -5, -8, 8.1);
      lamps(p, [3.4, 29], [-4, 0]);
    }],
    ["terraces", (p) => {                                 // the beds climb the slope in steps, water runs down from the top
      const k = mean(p, 0, 32, 20, 6) >= 0 ? 1.6 : -1.6;
      p.yard(0, 0, 50, 22); p.yard(0, 19, 50, 13, k); p.yard(0, 34, 50, 13, 2 * k);
      p.lane(3, [[0, 0, 0], [0, 8, 0], [0, 15, k], [0, 23, k], [0, 30, 2 * k], [0, 35, 2 * k]]);
      for (const s of [-1, 1]) for (const [x, y] of [[8, 19], [18, 19], [8, 34]]) p.at(`crop_${y > 30 ? other(p) : p.land.crop}`, s * x, y, 0, { slip: 0.8, must: x < 10 });
      p.at("header", -19, 34, 180, { slip: 2 }); p.at("barn", 13.5, 0, -90, { slip: 1.6 }); p.at("dryer", -8, 0, 90, { slip: 2 });
      p.at(`cottage_${p.f}`, 18.5, 34, 200, { slip: 2.4 }); p.at("tractor", -4, -7, 60, { slip: 3 });
      p.row("drywall", -24, 12.4, -4, 12.4, 6.1); p.row("drywall", 4, 12.4, 24, 12.4, 6.1);
      p.at(`harvest_${p.land.crop}`, 6, -7, 90, { slip: 2 }); p.at("woodpile", -14, 4, 180, { slip: 2 });
      lamps(p, [4, 7], [3.4, 24]);
    }],
    ["tunnels", (p) => {                                  // growing tunnels side by side, a yard before them
      p.yard(0, 13, 58, 50);
      p.lane(4, [[0, 0], [-7, 4], [-20, 4]]);
      for (const x of [-16, -7, 2, 11]) p.at("tunnel", x, 21, 0, { slip: 0.8 });
      p.at("header", 22, 25, -120, { slip: 2 }); p.at("barn", 19, 5, -90, { slip: 2 });
      p.at("dryer", 8, 6, 180, { slip: 2 }); p.at(`cabin_${p.f}`, -22, 11.5, 90, { slip: 3 });
      p.at("tractor", -11, 8.5, 90, { slip: 2 }); p.at(`harvest_${p.land.crop}`, 2, 9, 0, { slip: 2 }); p.at("garden", 14, 34, 0, { must: false });
      p.at(`crop_${p.land.crop}`, -10, -8, 0, { slip: 2 }); p.at(`crop_${other(p)}`, 10, -8, 0, { slip: 2 }); p.row("fence", -24, 35, 8, 35, 8.1);
      lamps(p, [-2.5, 10], [-14, 1]);
    }],
    ["homestead", (p) => {                                // house, barn and well around a farmyard; the fields behind walls
      p.yard(0, 13, 62, 50);
      p.lane(4, [[0, 0], [0, 10]]);
      home(p, -13, 8, 90); p.at("barn", 14, 8, -90, { slip: 1.6 }); p.at("well", -4, 15, 180); p.at("dryer", 5, 21, 180, { slip: 2 });
      p.row("drywall", -28, 21.5, -2, 21.5, 6.1); 
      for (const [x, y] of [[-22, 27], [-12, 27], [-22, 34], [-12, 34], [23, 28], [13.5, 31]]) p.at(`crop_${y > 30 ? other(p) : p.land.crop}`, x, y, 0, { must: x === -12, slip: 0.8 });
      for (const [x, y] of [[-25, 3], [-25, -4], [-19, -5]]) p.tree(x, y);
      p.at("header", 2, 34, 180, { slip: 3 }); p.at("washing", -14, -4, 60, { slip: 2.4 }); p.at("tractor", 7, -3, -60, { slip: 2.4 });
      p.at(`harvest_${p.land.crop}`, 12.5, 16, -90, { slip: 2.4 }); lamps(p, [4, 12], [-7, 2]);
    }],
    ["wheel", (p) => {                                    // the beds stand around the tank that waters them
      p.yard(0, 17, 60, 60);
      p.at("header", 0, 20, 180);
      for (let i = 0; i < 9; i++) { const a = 40 + i * 35, q = a * Math.PI / 180; p.at(`crop_${i % 3 === 1 ? other(p) : p.land.crop}`, 16 * Math.sin(q) * -1, 20 - 16 * Math.cos(q), a, { slip: 0.8, must: i < 3 }); }
      p.at("barn", -21, 0, 90, { slip: 2 }); p.at("dryer", -10, -2, 0, { slip: 2.4 }); p.at(`cottage_${p.f}`, 19, -2, -80, { slip: 2.4 });
      p.lane(3.5, [[0, 0], [-5, 3], [-12, 4]]);
      p.at("tractor", 8, 1, 40, { slip: 2.4 }); p.at(`harvest_${p.land.crop}`, -14.5, -8, 0, { slip: 2.4 }); 
      p.at("garden", 25, 8, 90, { slip: 2.4, must: false }); p.tree(26, -6); lamps(p, [4, 3], [-6, 7]);
    }],
  ],

  mine: [
    ["hoist", (p) => {                                    // a hoist over a shaft, its winch behind, the bin where trucks load
      p.yard(0, 13, 56, 52);
      p.lane(5, [[0, 0], [8, 6], [17, 8]], true);
      p.at("headframe", -10, 17, 180, { slip: 2 }); p.at("winch", -10, 0, 0, { slip: 2.4 }); p.at("orebin", 17, 18, 180, { slip: 2.4 }); p.at("belt", 9, 23, 90, { slip: 3 });
      p.at("tailings", -23, 30, 40, { slip: 3 }); p.at(`cabin_${p.f}`, -23, 8, 90, { slip: 2.4 }); p.at("cores", 1, 32, 180, { slip: 2.4 });
      p.at(p.F.truck, 22, 4, 0, { slip: 3 }); stock(p, 12, -7, 0, 2); p.at("workbench", -15, -8, 40, { slip: 2.4 });
      p.at("tailings", 22, 32, 160, { slip: 3, must: false }); lamps(p, [4, 10], [-4, 25], [12, 12]);
    }],
    ["drift", (p) => {                                    // a way into the hill, the ore comes out on a belt
      p.yard(0, 10, 56, 44); hill(p, -8, 27, 24);
      p.lane(5, [[0, 0], [8, 3], [18, 2]], true);
      p.at(`drift_mine${p.land.s}`, -8, 21, 180, { slip: 2 }); p.at("orebin", 17, 12, 180, { slip: 2.4 }); p.at("belt", 8, 18, 90, { slip: 3 });
      p.at("tailings", -24, 8, 0, { slip: 3 }); p.at(`cabin_${p.f}`, 21, -8, -60, { slip: 3 }); p.at("workbench", -9, 0, 70, { slip: 2.4 });
      stock(p, -10, -7, 180, 2); p.at("cores", 5, 9, 210, { slip: 3 }); p.at(p.F.truck, 23, 2, 10, { slip: 3 });
      p.at("fueltank", 9, -9, 90, { slip: 2.4 }); lamps(p, [-3, 9], [11, 7]);
    }],
    ["cut", (p) => {                                      // an open cut with a ramp, a machine at its face
      p.yard(0, 0, 52, 24); 
      p.pool(-3, 27, 19, 13, { dry: true, level: -2.6, deep: 0 }); p.yard(-3, 27, 26, 15, -2.6);
      p.lane(5, [[0, 0, 0], [10, 4, 0], [17, 14, -0.9], [12, 26, -2.6], [0, 27, -2.6]], true);
      p.at("drillrig", -9, 27, -90, { slip: 3 }); p.at(p.f === "l" ? "struct.league.digger" : "tripod", -2, 32, 200, { slip: 3, must: false });
      p.at("orebin", -14, 2, 90, { slip: 2.4 }); p.at("belt", -24, 3, 180, { slip: 1.6, must: false }); p.at("cores", -6, -7, 0, { slip: 2.4 });
      p.at(`cabin_${p.f}`, 19, -4, -90, { slip: 2.4 }); p.at("tailings", 24, 26, 80, { slip: 4 }); stock(p, 9, -8, 0, 2); p.at("fueltank", -15, -9, 90, { slip: 2.4 });
      p.row(p.F.wall, -20, 10.8, -2, 10.8, p.f === "c" ? 4.3 : 4.3, { skip: [2] }); lamps(p, [4, 6], [-10, 8]);
    }],
    ["prospect", (p) => {                                 // two rigs, racks of cores and tents: nobody knows yet what is here
      p.yard(0, 8, 54, 42);
      p.lane(5, [[0, 0], [-6, 6], [-6, 16]], true);
      p.at("drillrig", 8, 19, 200, { slip: 2.4 }); p.at("drillrig", -17, 21, 140, { slip: 2.4 }); p.at("cores", 7, 6, 200, { slip: 2.4 }); p.at("cores", 13.5, 7, 180, { slip: 2.4 });
      p.at("quonset", 20, 17, -90, { slip: 3 }); p.at(`cabin_${p.f}`, -18, 4, 90, { slip: 2.4 }); camp(p, -9, -6, 0); p.at("tripod", 1, 25, 0, { slip: 3 });
      p.at(p.land.seam, 20, 28, 0, { slip: 4 }); p.at("rover", 8, -6, 60, { slip: 2.4 }); power(p, 20, -8, 180, 2); p.at("fueltank", -24, 14, 0, { slip: 3 });
      lamps(p, [3, 11], [-12, 10]);
    }],
    ["works", (p) => {                                    // a shed with a bay for trucks beside an old drift
      p.yard(0, 13, 64, 50); hill(p, 17, 31, 20);
      p.lane(6, [[0, 0], [-2, 8], [-3, 14]], true);
      p.at("struct.common.shed", -15, 27, 180, { slip: 3 }); p.at(`drift_mine${p.land.s}`, 17, 25, 180, { slip: 2.4 }); 
      p.at("orebin", 22, 5, -90, { slip: 2.4 }); p.at("belt", 14, 9, -90, { slip: 3 }); p.at("tailings", 27, -6, 0, { slip: 4 });
      p.at(p.F.truck, -22, 8, 0, { slip: 3 }); stock(p, -12, -5, 90, 2); p.at("winch", 7, -7, 0, { slip: 3 });
      lamps(p, [4, 12], [-24, 15], [9, 17]);
    }],
  ],

  service: [
    ["canopy", (p) => {                                   // a roof of cells over the wheel change, the pump in front
      p.yard(0, 9, 58, 40);
      p.lane(6, [[0, 0], [9, 5], [16, 4], [22, -6], [14, -11], [0, -11]], true);
      p.at("solarroof", 0, 15, 180); p.at("tyres", -11.5, 13, 90); p.at("pump", 10, 11.5, 180); p.at("fueltank", 16.5, 15, 0);
      p.at("rover_jacked", 0, 14, 80, { gap: -0.06, slip: 2.4 }); p.at("workbench", -5.5, 23.5, 180, { slip: 2 }); p.at(`cabin_${p.f}`, 21, 16.5, -110, { slip: 3 });
      p.at("rover", -13, 2, 100, { slip: 2.4 }); stock(p, -20, 8, 90, 2); p.at(p.F.seat, 11, 20, 180, { must: false }); power(p, -14, 24, 180, 1);
      lamps(p, [5, 7], [-8, 6], [14, 8]);
    }],
    ["garage", (p) => {                                   // a shed with a bay, tanks beside it
      p.yard(0, 13, 60, 50);
      p.lane(6, [[0, 0], [0, 8], [2, 14]], true);
      p.at("struct.common.shed", 3, 29, 180, { slip: 2 }); p.at("pump", -11, 8, 90); p.at("fueltank", -17, 10, 0); p.at("fueltank_rust", -20.5, 10, 0);
      p.at("tyres", 16, 14, -90, { slip: 2 }); p.at("rover_jacked", 12, 6, 30, { slip: 2.4 }); p.at("workbench", 18, 5, -90, { slip: 2.4 });
      p.at(`cottage_${p.f}`, -19, 25, 120, { slip: 2.4 }); p.at(p.F.truck, 22, -5, 0, { slip: 3 }); stock(p, 12, -7, 0, 1); p.at("rover_red", -10, -5, 80, { slip: 2.4 });
      lamps(p, [-6, 12], [10, 11], [-4.5, -4]);
    }],
    ["caravanserai", (p) => {                             // rooms and a kitchen around a court where the trucks stand
      p.yard(0, 14, 60, 54);
      p.lane(6, [[0, 0], [0, 12], [8, 18], [8, 8], [0, 0]], true);
      p.at(`bunkhouse_${p.f}`, -16, 16, 90, { slip: 2 }); p.at("bakehouse", 0, 34, 180, { slip: 2 }); p.at("solarroof", 20, 16, -90, { slip: 2 });
      p.at("pump", -8, 1, 90, { slip: 2 }); p.at("fueltank", -13.5, 0, 0, { slip: 2 }); p.at("tyres", 20, 27, -100, { slip: 2.4 }); p.at("well", -6, 26, 160, { slip: 2.4 });
      p.at("rover", 18, 1, -90, { slip: 2.4 }); camp(p, -5, 20, 0); p.at(`stall_${p.f}`, 9.5, 27, 200, { slip: 2.4 }); p.at("washing", -17, 31, 130, { slip: 3 });
      lamps(p, [-5, 10], [12, 9], [-9, 29]);
    }],
    ["breaker", (p) => {                                  // a yard that lives on what others left lying
      p.yard(0, 9, 58, 42);
      p.lane(6, [[0, 0], [-4, 8], [-14, 10]], true);
      p.at("struct.league.shed", 10, 19, 180, { slip: 2.4 }); p.at("tripod", -1, 17, 0, { slip: 2.4 }); p.at("engine_rust", -7, 21, 60, { slip: 2.4 }); p.at("rover_jacked", 3, 10.5, 60, { slip: 2.4 });
      p.at("tail_rust", -20, 22, 130, { slip: 3 }); p.at("tyres", 18, 9, -90, { slip: 2.4 }); p.at("workbench", 18.5, 2, -90, { slip: 2.4 }); p.at("struct.league.scrap", -21, 2, 0, { slip: 3 });
      p.at("pump", 8, -5, 0, { slip: 2.4 }); p.at("fueltank_rust", 14, -6, 90, { slip: 2.4 }); p.at("rover_red", -11, -4, 90, { slip: 2.4 }); p.at(`cabin_${p.f}`, 21, 19, -120, { slip: 3 });
      p.row("fence", -27, 28, 4, 28, 8.1); p.at("wing_rust", -12, 25.5, 90, { slip: 1.6, must: false }); lamps(p, [6, 6], [-9, 14]);
    }],
    ["market", (p) => {                                   // pumps, and what grew around those who wait at them
      p.yard(0, 10, 60, 44);
      p.lane(6, [[0, 0], [8, 7], [18, 6], [24, -4]], true);
      p.at("solarroof", 16, 18, 180, { slip: 2 }); p.at("pump", 5, 13, 160, { slip: 2 }); p.at("fueltank", 26, 17, 0, { slip: 2.4 });
      for (const [x, y, a] of [[-6, 9, 150], [-12, 6, 110], [-13, -1, 80]]) p.at(`stall_${p.rng.of(["c", "l", "a"])}`, x, y, a, { slip: 2 });
      p.at("bakehouse", -12, 21, 160, { slip: 2.4 }); p.at("well", -2, 19, 180, { slip: 2.4 }); p.at("tyres", 10, -6, 0, { slip: 2.4 }); p.at("rover_jacked", 17, 17, 80, { gap: -0.06, slip: 2.4 });
      p.at(`cottage_${p.f}`, -24, 12, 90, { slip: 3 }); p.at("rover", -9, -7, 60, { slip: 2.4 }); lamps(p, [4, 5], [-8, 13], [11, 10]);
    }],
  ],

  checkpoint: [
    ["lane", (p) => {                                     // the road through a scanner, a search awning beside it
      p.yard(0, 6, 50, 40);
      loop(p); p.at("scanner", 0, -6.5, 0, { road: -99, gap: 0.2, slip: 0 });
      p.at(`cabin_${p.f}`, -13, 0, 90); p.at(`awning_${p.f}`, -14, 14, 90); p.at("watchtower", 16, 14, 215, { slip: 2.4 }); p.at("boom", 3.4, 2.5, 180, { road: 0.1, slip: 0.8 });
      p.row("gabion", 8, -11, 18, -11, 4.1); p.row("gabion", -18, -11, -8, -11, 4.1); p.at("gabion_high", 11.5, 3, 70, { slip: 3 });
      stock(p, -12, 23, 0, 1); p.at("battery", 19, 3, -90, { slip: 2.4 }); p.at(p.F.flag, 6, 9, 0, { must: false }); lamps(p, [-5, 6], [5, -9], [-7, 19]);
    }],
    ["chicane", (p) => {                                  // baskets of stone one drives around, slowly
      p.yard(0, 8, 46, 44);
      loop(p, true);
      p.row("gabion_high", -3.6, 9, 4.6, 9, 4.1, { slip: 1.6 }); p.at("gabion", 5.4, 1, 90, { road: 0.3 }); p.at("gabion", -5.4, -5, 90, { road: 0.3 });
      p.at("watchtower", -15, 18, 160, { slip: 2.4 }); p.at(`cabin_${p.f}`, 15, 3, -90, { slip: 2 }); p.at("dugout", -15, 1, 120, { slip: 2.4 });
      p.at(`awning_${p.f}`, 14, 15, -90, { slip: 2 }); p.at("boom", -3.6, -9, 0, { road: 0.1, slip: 0.8 }); p.at("fueltank", 21, 22, 90, { slip: 3 });
      p.row("gabion", -20, -12, -8, -12, 4.1); p.row("gabion", 8, -12, 20, -12, 4.1); camp(p, 2, 24, 0); lamps(p, [-6, 5], [7, 8]);
    }],
    ["fort", (p) => {                                     // four walls of baskets with a gate to each side
      p.yard(0, 10, 50, 48);
      loop(p);
      for (const s of [-1, 1]) { p.row("gabion_high", s * 19, -5, s * 19, 27, 4.1, { skip: [3, 4] }); }
      p.row("gabion_high", -18, 28.5, 18, 28.5, 4.1, { skip: [4] }); p.row("gabion_high", -18, -7, -6, -7, 4.1); p.row("gabion_high", 6, -7, 18, -7, 4.1);
      p.at("watchtower", -13, 20, 180, { slip: 1.6 }); p.at(`cabin_${p.f}`, 13, 18, -90, { slip: 1.6 }); p.at(`awning_${p.f}`, -12.5, 5, 90, { slip: 1.6 }); p.at("battery", 13, 6, -90, { slip: 1.6 });
      p.at("boom", 3.4, -7, 180, { road: 0.1, slip: 0.8 }); p.at(p.F.flag, 0, 24, 0, { must: false }); stock(p, 9, 24.5, 180, 1); lamps(p, [-5, 11], [6, 0]);
    }],
    ["layby", (p) => {                                    // a place to stand and be looked at; a truck is waiting
      p.yard(0, 7, 58, 38);
      loop(p, true); 
      p.at(p.F.truck, 13.5, -3, 0, { slip: 2.4 }); p.at(`awning_${p.f}`, -13, 6, 90); p.at(`cabin_${p.f}`, -13, -5, 80, { slip: 2.4 }); p.at("scanner", 0, -6.5, 0, { road: -99, gap: 0.2, slip: 0, must: false });
      p.at("dugout", 20, 19, 200, { slip: 2.4 }); p.at("mast", -20, 20, 0, { slip: 3 }); p.at("washing", 5, 22, 180, { slip: 3 });
      p.at("gabion_high", 6, 13, 0); p.at("gabion", -6, 14, 10); stock(p, 23, 5, -90, 2); lamps(p, [-5, 4], [8, 6]);
    }],
    ["old post", (p) => {                                 // the bunker was here first; the road came to it
      p.yard(0, 10, 52, 46); hill(p, -10, 28, 22, 4);
      loop(p);
      p.at(`bunker${p.land.s}`, -10, 23, 180, { slip: 2.4 }); p.at(`cabin_${p.f}`, 14, 6, -90, { slip: 2 }); p.at(`awning_${p.f}`, 14, 17, -90, { slip: 2 });
      p.at("boom", 3.4, 1, 180, { road: 0.1, slip: 0.8 }); p.row("gabion", -18, 3, -7, 3, 4.1); p.row("gabion", 7, -9, 19, -9, 4.1); p.at("battery", -18, -5, 60, { slip: 3 });
      stock(p, 21, 27, 180, 1); p.at("flags", 3, 30, 0, { must: false }); lamps(p, [-5, 8], [6, 12]);
    }],
  ],

  bunker: [
    ["slit", (p) => {                                     // one room in the hill that sees the road; one gets in from the side
      p.yard(0, 9, 40, 32); hill(p, 0, 24, 26, 4.5);
      p.at(`bunker${p.land.s}`, 0, 18, 180, { slip: 1.6 }); p.row("gabion", -9, 4, 9, 4, 4.1, { skip: [2] }); p.at("dugout", 15, 8, 230, { slip: 2.4 });
      stock(p, -14, 7, 90, 1); camp(p, -12, -2, 0); p.at("gauge", 8, 24, 0, { must: false, slip: 3 });
    }],
    ["pair", (p) => {                                     // two that cover each other's door
      p.yard(0, 10, 54, 36); hill(p, -13, 27, 20, 4);
      p.at(`bunker${p.land.s}`, -13, 20, 160, { slip: 2 }); p.at("dugout", 17, 14, 230, { slip: 2.4 }); p.at("dugout", 13, -4, 300, { slip: 2.4 });
      p.row("gabion", -5, 9, 9, 13, 4.1); p.at("gabion_high", 0, 21, 0); p.at("gabion_high", -14, 4, 20, { slip: 2.4 }); p.at("battery", 20, 24, 200, { slip: 3 });
      stock(p, -20, 4, 90, 1); p.at("tripod", 7, 4, 0, { must: false, slip: 2.4 });
    }],
    ["ring", (p) => {                                     // dugouts around a mast that listens
      p.yard(0, 13, 48, 42);
      p.at("mast", 0, 15, 0); p.at("battery", 9, 24, 200, { slip: 2.4 });
      for (const [x, y, a] of [[-16, 13, 270], [15, 9, 90], [0, 31, 0]]) p.at("dugout", x, y, a, { slip: 2.4 });
      for (const [x, y, a] of [[-10, 25, -40], [12, 17, 60], [-8, 2, 200], [8, 0, 160]]) p.at("gabion", x, y, a, { slip: 1.6 });
      p.at("dish", -7, 22, 20, { slip: 2.4 }); stock(p, -15, 1, 60, 1); camp(p, 8, 8, 0);
    }],
    ["tower", (p) => {                                    // a tower over it, for those who would rather see far
      p.yard(0, 10, 46, 36); hill(p, 9, 25, 20, 4);
      p.at(`bunker${p.land.s}`, 9, 19, 180, { slip: 2 }); p.at("watchtower", -13, 16, 180, { slip: 2.4 }); p.at("battery", -15, 5, 90, { slip: 2.4 });
      p.row("gabion_high", -10, -3, -2.5, -3, 4.1); p.row("gabion", 3, 3, 15, 3, 4.1); stock(p, 17, 4, -90, 1); p.at("flags", 0, 27, 0, { must: false });
      p.at(`cabin_${p.f}`, -3, 25, 180, { slip: 3, must: false });
    }],
    ["left behind", (p) => {                              // from the old war; what killed it stands in front of it
      p.yard(0, 10, 50, 38); hill(p, -9, 27, 22, 4.5);
      p.at(`bunker${p.land.s}`, -9, 20, 180, { slip: 2 }); p.at("walker", 13, 14, 240, { slip: 2.4 }); p.at("graves", -15, 5, 90, { slip: 2.4 });
      p.at("engine_rust", 4, 1, 60, { slip: 2.4 }); p.at("gabion", -7, 6, 10); p.at("gabion", 1, 9, -30); p.at("scatter", 18, 3, 0, { slip: 2.4 }); camp(p, -5, -4, 0);
    }],
  ],

  radio: [
    ["mast", (p) => {                                     // the mast, and a hut that hums
      p.yard(0, 10, 44, 38);
      p.at("mast", 2, 16, 20, { slip: 2 }); p.at(`cabin_${p.f}`, -12, 5, 90); p.at("battery", 13, 6, -90, { slip: 2 }); power(p, 17, 16, 180, 2);
      p.at("dish", -10, 18, 150, { slip: 2.4 }); p.at("flags", -4, 28, 10, { slip: 2.4 }); p.at("gauge", 9, -4, 0, { slip: 2.4 }); p.at("fueltank", -18, 14, 0, { slip: 2.4 }); lamps(p, [-5, 6]);
    }],
    ["array", (p) => {                                    // three dishes that look at the same star
      p.yard(0, 11, 54, 40);
      for (const x of [-14, -4, 6]) p.at("dish", x, 22, 20, { slip: 0.8 }); p.at("battery", 16, 21, 200, { slip: 2 }); p.at(`cabin_${p.f}`, 14, 5, -90, { slip: 2 });
      p.at("mast", -17, 8, 0, { slip: 2.4 }); power(p, 0, 29, 180, 1); p.at("cores", -5, 9, 180, { must: false }); p.at("rover", 8, -5, 60, { slip: 2.4 }); p.at("gauge", 23, 11, 0, { slip: 2.4 });
      p.row("fence", -26, 30, -10, 30, 8.1); lamps(p, [6, 10], [-8, 14]);
    }],
    ["lookout", (p) => {                                  // the mast up on a knoll, steps to it, the huts below in the lee
      p.yard(0, 3, 46, 26); p.yard(0, 27, 26, 18, 2.8); p.lane(2.4, [[0, 0, 0], [0, 12, 0], [0, 22, 2.8], [0, 25, 2.8]]);
      p.at("mast", 4, 28, 0, { slip: 1.6 }); p.at("dish", -7, 28, -40, { slip: 1.6 }); p.at("flags", -1, 34.5, 0, { slip: 0.8, must: false }); p.at("gauge", 10.5, 23, 0, { must: false });
      p.at(`bunkhouse_${p.f}`, -13, 4, 90, { slip: 2 }); p.at("battery", 13, 5, -90, { slip: 2 }); power(p, 14, -5, 180, 1); p.at("woodpile", -14, -7, 0, { slip: 2.4 }); p.at(p.F.seat, 4, 10, 0, { must: false }); lamps(p, [4, 6], [-3, 24]);
    }],
    ["pilgrims", (p) => {                                 // people come to hear it; they leave flags
      p.yard(0, 12, 50, 42);
      p.at("mast", -8, 20, 45, { slip: 2 }); p.at("shrine", 4, 24, 180, { slip: 2 }); p.at("flags", 13, 22, 90, { slip: 2 }); p.at("flags", 2, 30, 0, { slip: 2 });
      p.at(`cabin_${p.f}`, 15, 8, -90, { slip: 2 }); p.at("dish", -18, 9, 100, { slip: 2.4 }); p.at("battery", -10, 2, 90, { slip: 2.4 }); camp(p, 4, 9, 0); power(p, 20, 30, 180, 1);
      p.at("cairn", 5, -10, 0, { slip: 2 }); p.at("cairn", -5, -14, 0, { slip: 2 }); lamps(p, [8, 15]);
    }],
  ],

  research: [
    ["dome", (p) => {                                     // a dome of glass, a cabin to sleep in, a pool to test
      p.yard(0, 13, 56, 48); p.pool(17, 24, 8, 7);
      p.at("glassdome", -10, 21, 160, { slip: 2 }); p.at(`cabin_${p.f}`, 12, 8, -90, { slip: 2 }); p.at("cores", -1, 32, 180, { slip: 2.4 }); p.at(`crop_${p.land.crop}`, -20, 8, 90, { slip: 2.4 });
      p.at("reeds", 9.5, 27, 60, { slip: 3 }); p.at("reeds", 25, 27, -60, { slip: 3, must: false }); p.at("gauge", 6, 17, 0, { slip: 2.4 }); power(p, -8, 6, 180, 1); p.at("quonset", 16, -7, -60, { slip: 3 }); lamps(p, [4, 11], [-4, 13]);
    }],
    ["dig", (p) => {                                      // something large lies here, and they take the earth off it by hand
      p.yard(0, 8, 56, 40); p.pool(-6, 24, 16, 13, { dry: true, level: -1.2, deep: 0 }); p.yard(-6, 24, 24, 16, -1.2); p.lane(2.5, [[0, 0, 0], [3, 9, 0], [2, 19, -1.2], [1, 22, -1.2]]);
      p.at("bones", -8, 24, 90, { slip: 2.4 }); p.at(`awning_${p.f}`, 14, 20, -110, { slip: 2.4 }); p.at("quonset", 17, 5, -90, { slip: 2.4 }); p.at("cores", 8, 6, 200, { slip: 2.4 });
      p.at(`cabin_${p.f}`, -15, 1, 90, { slip: 2.4 }); camp(p, -8, -7, 0); p.at("tripod", 6, 27, 0, { slip: 3 }); p.at("rover", 9, -6, 70, { slip: 2.4 }); lamps(p, [-8, 8], [9, 13]);
    }],
    ["weather garden", (p) => {                           // instruments in rows, a path between them
      p.yard(0, 13, 54, 48); p.lane(2, [[0, 0], [0, 12], [-8, 18], [-8, 26], [6, 27], [6, 16], [0, 12]]);
      for (const [x, y] of [[-13, 17], [-3, 21], [-13, 27], [1, 30], [11, 21]]) p.at("gauge", x, y, p.rng() * 360, { slip: 0.8 });
      p.at("dish", 12, 30, 30, { slip: 2.4 }); p.at(`cabin_${p.f}`, 13, 6, -90, { slip: 2 }); p.at(`cabin_${p.f}`, -13, 5, 90, { slip: 2 }); p.at("glassdome", 20, 16, -100, { slip: 3, must: false });
      p.at("battery", -20, 31, 140, { slip: 2.4 }); p.at("flags", -4, 35, 0, { slip: 2 }); power(p, -20, 13, 90, 1); p.at("cores", 7, -6, 0, { slip: 3, must: false }); lamps(p, [4, 9]);
    }],
    ["trials", (p) => {                                   // beds under numbers, one tunnel, one question
      p.yard(0, 13, 58, 48);
      for (let i = 0; i < 6; i++) p.at(`crop_${i % 2 ? "sail" : "fibre"}`, -20 + (i % 3) * 10.4, 20 + (i > 2 ? 8 : 0), 0, { slip: 0.8, must: i < 4 });
      p.at("tunnel", 14, 24, 0, { slip: 2 }); p.at("header", 23, 23, -90, { slip: 2.4 }); p.at(`cabin_${p.f}`, -13, 7, 100, { slip: 2 }); p.at("glassdome", 13, 6, -90, { slip: 2.4 });
      p.at("cores", -4, 11, 180, { slip: 2.4 }); p.at("hive", -23, 3, 0, { slip: 3 }); p.at("rover", -9, -6, 60, { slip: 2.4 }); p.at("gauge", 5, 15, 0, { slip: 2 }); lamps(p, [4, 10], [-6, 15]);
    }],
  ],

  wreck: [
    ["broken lander", (p) => {                            // it came in flat and broke where it stopped
      const r = rust(p); p.yard(0, 13, 46, 44);
      p.lane(6.5, [[24, 40, land(p, 24, 40) - 0.5], [15, 29, -0.5], [8, 22, -0.4]], false);
      p.at(r ? "lander_old" : "lander", -4, 17, 55, { slip: 2.4, road: -9 }); p.at(`engine${r}`, 13, 16, 100, { slip: 2.4, road: -9 }); p.at(`wing${r}`, -16, 5, 30, { slip: 2.4 }); p.at("scatter", 7, 8, 0, { slip: 2 }); p.at("scatter", 14, 24, 90, { slip: 3, road: -9 });
      p.at("tripod", -7, 4, 0, { slip: 2.4 }); camp(p, 11, -3, 0);
    }],
    ["hold and tail", (p) => {                            // it broke in the air: the pieces lie in a line
      const r = rust(p); p.yard(0, 14, 48, 46);
      p.at(`hold${r}`, -9, 14, 25, { slip: 2.4 }); p.at(`tail${r}`, 10, 28, 200, { slip: 2.4 }); p.at(`engine${r}`, 13, 9, 300, { slip: 2.4 }); p.at(`wing${r}`, -14, 31, 80, { slip: 2.4 });
      p.at("scatter", 0, 24, 40, { slip: 2.4 }); p.at("scatter", -18, 4, 0, { slip: 2.4 }); p.at("graves", 16, -3, -90, { slip: 2.4 }); p.at("woodpile", 3, 8, 30, { slip: 2.4 });
    }],
    ["convoy", (p) => {                                   // they were stopped here, one after the other
      p.yard(0, 14, 40, 52); 
      p.at("crawler", 0, 13, 10, { slip: 2.4 }); p.at(p.F.truck, 7, 26, 35, { slip: 2.4 }); p.at("rover", -8, 4, 200, { slip: 2.4 }); p.at("rover_red", -9, 30, 330, { slip: 2.4 });
      p.at(p.F.box[0], -3, 23, 70, { slip: 2.4 }); p.at("scatter", 8, 14, 0, { slip: 2.4 }); p.at("scatter", -11, 18, 60, { slip: 2.4 }); p.at("gabion", 10, 4, 60, { slip: 2.4 }); p.at("gabion", -14, 11, 100, { slip: 2.4 });
      p.at("tripod", 14, 33, 0, { slip: 2.4 }); p.at("graves", 15, 20, -90, { slip: 2.4 });
    }],
    ["grown over", (p) => {                               // old enough that something nests in it
      p.yard(0, 14, 46, 44);
      p.at("hold_rust", -4, 18, 80, { slip: 2.4 }); p.at("tail_rust", 13, 26, 150, { slip: 2.4 }); p.at("nest", -14, 26, 0, { slip: 2.4 }); p.at("wing_rust", 13, 8, 250, { slip: 2.4 });
      for (const [x, y] of [[-8, 27], [4, 27], [-15, 12], [6, 12], [18, 18], [-6, 9]]) p.tree(x, y);
      p.at("shrine", -9, 3, 60, { slip: 2.4 }); p.at("engine_rust", -18, 19, 20, { slip: 2.4 }); p.some(p.land.bush, 7, 0, 16, 6, 20, { gap: 0.3 });
    }],
    ["walkers", (p) => {                                  // two machines that ended each other
      p.yard(0, 14, 54, 46);
      p.pool(3, 16, 6, 5, { dry: true, level: -0.9, deep: 0 });
      p.at("walker", -13, 20, 100, { slip: 2.4 }); p.at("walker", 16, 14, 280, { slip: 2.4 }); p.at("scatter", 2, 27, 0, { slip: 2.4 }); p.at("engine_rust", -8, 8, 40, { slip: 2.4 });
      p.at("graves", 0, 34, 180, { slip: 2.4 }); p.at("gabion", 9, 25, 30, { slip: 2.4 }); p.at("gabion", -18, 9, 100, { slip: 2.4 }); p.at("crawler", 22, 28, 160, { slip: 3 }); camp(p, 10, -2, 0);
    }],
  ],

  cave: [
    ["spring", (p) => {                                   // water comes out of the hill and stands before the mouth
      p.yard(0, 16, 42, 36); hill(p, 0, 34, 24, 5);
      p.pool(-12, 9, 7.5, 6.5); p.at(p.land.cave, 2, 25, 180, { slip: 2 }); p.at("reeds", -6, 14, 40, { slip: 3 }); p.at("reeds", -18, 14, -40, { slip: 3 }); p.at(p.rocks(), -10, 0.5, 0, { slip: 3 });
      p.tree(12, 10); p.tree(15, 15); p.at("cairn", 6, 2, 0, { slip: 2 });
    }],
    ["hermit", (p) => {                                   // somebody lives here
      p.yard(0, 16, 42, 34); hill(p, 3, 32, 24, 5);
      p.at(p.land.cave, 3, 24, 180, { slip: 2 }); camp(p, -8, 9, 0); p.at("washing", 13, 9, -70, { slip: 2.4 }); p.at("garden", -13, 16, 0, { slip: 2.4 }); p.at("solar", 15, 1, 180, { slip: 2.4 });
      p.at("stores", -3, 14, 160, { slip: 2.4 }); p.at("menhir", -15, 3, 60, { slip: 3 }); p.row("drywall", -18, -3, -5, -3, 6.1);
    }],
    ["way shrine", (p) => {                               // stones lead up to it, a lamp burns
      p.yard(0, 17, 38, 38); hill(p, 0, 34, 24, 5); p.lane(2, [[0, 0], [3, 7], [0, 15]]);
      p.at(p.land.cave, 0, 25, 180, { slip: 1.6 }); p.at("shrine", -6.5, 13, 140, { slip: 2.4 }); for (const [x, y] of [[-4, 0], [6, 4], [-3, 8]]) p.at("cairn", x, y, 0, { slip: 1.6 }); p.at("menhir", 7, 13, 200, { slip: 2.4 }); p.at("menhir", 11, 9, 230, { slip: 2.4 }); p.at("menhir", 13, 4, 260, { slip: 2.4 });
      p.at("flags", -14, 8, 80, { slip: 3 });
    }],
    ["quartz", (p) => {                                   // people cut the seam; the racks fill
      p.yard(0, 14, 46, 36); hill(p, -5, 32, 24, 5);
      p.at(p.land.cave, -5, 24, 180, { slip: 2 }); p.at(p.land.seam, 11, 20, 200, { slip: 3 }); p.at(p.land.seam, 17, 11, 250, { slip: 3 }); p.at("cores", -17, 9, 90, { slip: 2.4 }); p.at("tripod", 4, 12, 0, { slip: 2.4 });
      p.at("workbench", 12, 2, -60, { slip: 2.4 }); stock(p, -11, 2, 60, 1); p.at("rover", 8, -6, 90, { slip: 3 });
    }],
    ["two hills", (p) => {                                // a pass between rocks, the mouth on one side
      p.yard(0, 14, 46, 36); hill(p, -10, 30, 22, 5); p.yard(21, 24, 9, 22, 4.5);
      p.at(p.land.cave, -10, 21, 160, { slip: 2 }); p.at(p.rng.of(p.land.outcrop), 13, 24, 270, { slip: 3 }); p.at(p.rng.of(p.land.outcrop), 15, 10, 260, { slip: 3 }); p.at("log_hollow", 5, 14, 60, { slip: 2.4 });
      p.at("nest", 13, 0, 0, { slip: 3 }); p.at("bones", -14, 2, 70, { slip: 3, must: false }); p.tree(4, 24); p.tree(-3, 5);
    }],
  ],

  habitat: [
    ["pool", (p) => {                                     // the pool, the herd beyond it, a blind on the near side
      p.pool(0, 24, 15, 9); p.yard(0, 0, 18, 16);
      p.at("hide", -5, 5.5, 0, { slip: 2.4 }); reeds(p, 0, 24, 15, 9, 4); p.at("salt", 15, 36, 0, { slip: 4 }); p.at("log_hollow", -19, 14, 70, { slip: 4 }); p.herd = [[-6, 40], [8, 41], [20, 30]];
    }],
    ["nests", (p) => {                                    // nests on three low mounds
      p.yard(0, 0, 18, 16); for (const [x, y, h] of [[-15, 24, 1.2], [2, 31, 1.8], [17, 22, 1]]) { p.yard(x, y, 8, 8, h + land(p, x, y)); p.at("nest", x, y, p.rng() * 360, { slip: 0.8 }); }
      p.at("hide", 5, 6, 0, { slip: 2.4 }); p.at(p.rng.of(p.land.outcrop), 24, 34, 200, { slip: 4 }); p.at("menhir", -6, 18, 0, { slip: 3 }); p.herd = [[-6, 38], [12, 38], [-24, 30]]; p.fly = true;
    }],
    ["towers", (p) => {                                   // a colony has built here for a hundred years
      p.yard(0, 0, 18, 16);
      for (const [x, y] of [[-12, 20], [-4, 27], [6, 21], [14, 29], [-17, 32], [2, 37]]) p.at("hive", x, y, p.rng() * 360, { slip: 3 });
      p.at("hide", -6, 5, 10, { slip: 2.4 }); p.at("log_hollow", 20, 13, 30, { slip: 4 }); p.at("salt", 11, 40, 0, { slip: 4 }); p.herd = [[-10, 40], [22, 36], [-24, 22]]; p.small = true;
    }],
    ["old bones", (p) => {                                // where the large ones go to die, and the small come to lick
      p.yard(0, 0, 18, 16); p.yard(-3, 25, 24, 18, land(p, -3, 25));
      p.at("bones", -4, 24, 60, { slip: 2.4 }); p.at("salt", 10, 27, 0, { slip: 3 }); p.at("hide", 6, 5, -10, { slip: 2.4 }); p.at(p.rng.of(p.land.outcrop), -23, 20, 70, { slip: 4 }); p.at("nest", 18, 36, 0, { slip: 4 }); p.herd = [[14, 38], [-16, 40], [24, 26]];
    }],
    ["two pools", (p) => {                                // one drinks from the upper, bathes in the lower
      p.yard(0, 0, 18, 16); p.pool(-13, 21, 8, 7); p.pool(9, 27, 9.5, 7.5, { level: -1.1 });
      reeds(p, -13, 21, 8, 7, 3); reeds(p, 9, 27, 9.5, 7.5, 3); p.at("hide", 3, 7, -10, { slip: 2.4 }); p.at("log_hollow", -2, 37, 80, { slip: 4 }); p.at("salt", -21, 32, 0, { slip: 4 }); p.herd = [[-8, 38], [16, 41], [-26, 20]];
    }],
    ["grove", (p) => {                                    // a clearing under trees, ferns up to the knee
      p.yard(0, 0, 18, 16);
      for (const [x, y] of [[-14, 16], [-20, 24], [-12, 34], [0, 38], [13, 34], [20, 23], [15, 13], [-4, 41]]) p.tree(x, y);
      p.at("log_hollow", 9, 20, 110, { slip: 3 }); p.at("hide", -7, 6, 10, { slip: 2.4 }); p.at("salt", -5, 26, 0, { slip: 3 }); p.some(p.land.bush, 12, 0, 25, 4, 20, { gap: 0.3 }); p.herd = [[-6, 32], [4, 29], [-14, 26]];
    }],
  ],
};

const other = (p) => (p.land.crop === "sail" ? "fibre" : "sail");
const rust = (p) => (p.rng() < 0.45 ? "_rust" : "");
const land = (p, x, y) => Math.round(p.at0.h(...p.w(x, y)) * 10) / 10;
function mean(p, x, y, w, d) { let s = 0, k = 0; for (let a = -w; a <= w; a += w / 3) for (let b = -d; b <= d; b += d / 2) { s += p.at0.h(...p.w(x + a, y + b)); k++; } return s / k; }
function reeds(p, x, y, rx, ry, k) { const a0 = p.rng() * 6.28; for (let i = 0; i < k; i++) { const a = a0 + i * 6.28 / k + p.rng.in(-0.3, 0.3); p.at("reeds", x + (rx + 1.6) * Math.sin(a), y + (ry + 1.6) * Math.cos(a), a * 57.3, { slip: 1.6, must: i === 0 }); } }
/** The lane through a checkpoint, and back out to the road it watches where that is near. */
function loop(p, wide = false) {
  const turnAt = wide ? 10 : 8;
  p.lane(5, [[0, 0], [0, 5], [turnAt * 0.6, 5 + turnAt * 0.8], [turnAt, 5]], true);
  p.at0.loop = true;
}

// ==== who, what and why ====================================================================================

/** What makes one stop: found once here, not again for a long way. land: where it can be. */
const FINDS = {
  shrine: { x: "shrine" }, cairn: { x: "cairn" }, menhir: { x: "menhir" }, walker: { x: "walker", big: 1 }, graves: { x: "graves" }, bones: { x: "bones", big: 1 }, nest: { x: "nest" }, hive: { x: "hive" }, seam: { x: "seam_blue" }, amber: { x: "seam_amber" },
  log: { x: "log_hollow", big: 1, land: ["wet", "gold"] }, salt: { x: "salt" }, engine: { x: "engine_rust" }, tail: { x: "tail_rust", big: 1 }, wing: { x: "wing_rust" }, crawler: { x: "crawler" }, flags: { x: "flags" }, dish: { x: "dish" }, hide: { x: "hide" },
};
/** Nodes by kind of place, then by land. */
const NODES = {
  mine: { gold: ["node.ore.copper", "node.ore.iron", "node.silica"], red: ["node.ore.iron", "node.ore.copper", "node.sulfur"], wet: ["node.carbon", "node.ore.iron", "node.crystal"] },
  cave: { gold: ["node.crystal"], red: ["node.sulfur", "node.crystal"], wet: ["node.crystal", "node.carbon"] }, wreck: { gold: ["node.wreck"], red: ["node.wreck"], wet: ["node.wreck"] },
  any: { gold: ["node.silica", "node.ore.copper", "node.resin"], red: ["node.ore.iron", "node.silica", "node.sulfur"], wet: ["node.resin", "node.carbon"] },
};
/** Who works there: [def, what they go to, what they do at it]. */
const W = (def, at, ...acts) => [`npc.haven.${def}`, at, acts];
const CREW = {
  hamlet: [W("steward", ["bakehouse", "campfire", "well"], "service"), W("custodian", ["washing", "garden", "woodpile"], "service"), W("trader", ["stall", "stores", "bakehouse"], "shop", "deliver"), W("porter", ["woodpile", "bakehouse", "cottage", "crates|container|freight|pallet"], "load", "deliver"), W("medic", ["well", "bunkhouse", "cottage", "shrine"], "watch")],
  farm: [W("grower", ["crop_\\w+", "garden", "header"], "service"), W("botanist", ["tunnel", "crop_\\w+", "crop_\\w+"], "service"), W("porter", ["harvest", "barn", "dryer"], "load", "deliver", "service"), W("belttech", ["header", "dryer", "tractor"], "service")],
  mine: [W("quarryman", ["drift_mine", "drillrig", "tailings", "orebin"], "service"), W("orehand", ["tailings", "orebin", "winch", "crates|container|freight"], "load", "deliver"), W("belttech", ["belt", "winch", "drillrig"], "service"), W("surveyor", ["cores", "headframe", "seam", "tripod"], "service"), W("loader", ["truck|trailer|cart", "container\\w*|freight|pallet|crates", "cabin"], "deliver", "load")],
  service: [W("fitter", ["rover_jacked", "tyres", "workbench"], "service"), W("rigger", ["tyres", "solarroof", "pump", "tripod"], "service"), W("steward", ["bakehouse", "campfire", "stall", "cabin|cottage"], "service"), W("trader", ["stall", "rover", "pump"], "shop", "deliver"), W("courier", ["rover", "pump", "cabin|cottage|bunkhouse"], "watch")],
  checkpoint: [W("planner", ["awning", "cabin", "boom"], "signal"), W("marshal", ["scanner", "awning", "truck|trailer|cart", "gabion"], "signal", "watch")],
  bunker: [W("ranger", ["campfire", "dugout", "battery", "gabion"], "watch")],
  radio: [W("tech", ["battery", "mast", "dish"], "service"), W("surveyor", ["gauge", "solar", "dish"], "service"), W("ranger", ["flags", "shrine", "campfire", "cabin"], "watch")],
  research: [W("analyst", ["cores", "glassdome", "awning", "cabin"], "service"), W("sampler", ["gauge", "bones", "crop_\\w+", "tripod", "cores"], "load", "deliver"), W("botanist", ["crop_\\w+", "tunnel", "reeds", "hive"], "service"), W("surveyor", ["dish", "battery", "gauge", "rover"], "service")],
  wreck: [W("breaker", ["lander", "hold", "crawler", "walker", "engine"], "service"), W("sorter", ["scatter", "tripod", "wing", "truck|trailer|cart"], "load", "deliver"), W("rigger", ["tail", "tripod", "engine", "campfire"], "service")],
  cave: [W("sampler", ["seam", "cave", "cores"], "service"), W("ranger", ["campfire", "cairn", "shrine", "menhir"], "watch"), W("orehand", ["cores", "seam", "crates|container|freight"], "load", "deliver")],
  habitat: [W("ranger", ["hide", "salt", "menhir"], "watch")],
};

/** Everything beside the arrangement: the find, the crew, the nodes. */
function people(p, g, how) {
  p.walks();
  const kind = g.type, F = p.F.name;
  // the find: far enough from the work to be found
  if (how.find) { const f = FINDS[how.find]; for (const r of [20, 25, 30, 16]) { let q = null; for (let i = 0; i < 16 && !q; i++) { const a = p.rng() * 6.283; q = p.at(f.x, r * Math.sin(a), 8 + r * Math.cos(a), p.rng() * 360, { slip: 2.4, must: false, road: 1.5, gap: 1 }); } if (q) { q.find = 1; break; } } p.walks(); }
  if (how.raiders) {
    const at = [...p.all("bunker|dugout|watchtower")].map((q) => q), k = 3 + (p.rng() < 0.5 ? 1 : 0);
    let n = 0;
    for (const q of at) if (n < k && p.guard(n % 2 ? "npc.raider.guard" : "npc.raider.gunner", q)) n++;
    for (const [x, y, a] of [[3.5, 7, 180], [-9, 11, 150], [10, 15, 200], [-4, -2, 180], [6, 24, 180], [-13, 22, 90]]) if (n < k && p.guard(n % 3 === 1 ? "npc.raider.gunner" : "npc.raider.guard", [x, y, a])) n++;
  } else {
    if (kind === "checkpoint" || kind === "bunker") {
      let n = 0;
      for (const q of p.all("watchtower|bunker|dugout")) if (n < 2 && p.guard(n ? `npc.${F}.guard` : `npc.${F}.gunner`, q)) n++;
      for (const [x, y, a] of [[5, -3, 180], [-5, -3, 180], [6, 6, 90], [-7, 9, 200], [4, 14, 0]]) if (n < 2 && p.guard(`npc.${F}.guard`, [x, y, a])) n++;
    }
    const crew = CREW[kind], want = kind === "habitat" ? 1 : kind === "hamlet" ? 5 : ["wreck", "cave", "radio"].includes(kind) ? 2 + (p.rng() < 0.4 ? 1 : 0) : 4;
    p.crew(crew, Math.min(LIMIT.people, want + (kind === "checkpoint" || kind === "bunker" ? 1 : 0)));
  }
  p.graze();
  const list = (NODES[kind] ?? NODES.any)[p.landName], far = g.Nodes[0].Far, grade = far > 1300 ? 4 : far > 650 ? 3 : 2;
  const k = kind === "mine" || kind === "cave" || kind === "wreck" ? 2 : 1;
  for (let i = 0; i < k; i++) { const a = p.rng() * 6.283; p.node(i ? p.rng.of(list) : list[0], 17 * Math.sin(a), 10 + 15 * Math.cos(a), grade); }
}

// ==== choosing =============================================================================================

const files = () => path.join(store, "bare");
if (args.includes("--ground")) { measure("bare", true); process.exit(0); }
if (args.includes("--people")) {
  measure("final", false);
  for (const g of dump(path.join(store, "final")).values()) {
    const file = path.join(out, `${g.id}.json`), text = fs.readFileSync(file, "utf8"), doc = JSON.parse(text), t = new Town(g.id, "wild", { r: 60 });
    t.put = doc.put.map((p) => ({ ...p, height: p.height ?? g.h(p.east, p.north) }));
    if (free(doc.people, t.boxes(), g.h)) { fs.writeFileSync(file, text.replace(/"people": \[\n[^]*?\n\]/, () => `"people": [\n${doc.people.map((p) => " " + JSON.stringify(p)).join(",\n")}\n]`)); console.log(`${g.id}: people moved`); }
  }
  process.exit(0);
}
if (args.includes("--check")) { measure("final", false); process.exit(check(dump(path.join(store, "final")), args, dump(path.join(store, "bare"))) ? 1 : 0); }
if (!fs.existsSync(files() + ".bin")) { console.error("no ground yet: node art/tools/sites/places.mjs --ground"); process.exit(1); }

const DRAW = JSON.parse(fs.readFileSync(path.join(here, "places.draw.json"), "utf8"));     // where the first draw stood badly: which arrangement, and which draw of it
const all = dump(files()), here3 = (g) => { const f = Math.PI / 180; return [Math.cos(g.lat * f) * Math.sin(g.lon * f), Math.cos(g.lat * f) * Math.cos(g.lon * f), Math.sin(g.lat * f)]; };
const far = (a, b) => 5000 * Math.acos(Math.max(-1, Math.min(1, a.reduce((t, v, i) => t + v * b[i], 0))));
const names = args.filter((a) => !a.startsWith("-")), done = [], used = {}, tally = {};
fs.mkdirSync(out, { recursive: true });
// By the walls of a capital, laid out after all others: what those chose stays as it is.
const LATE = ["service-08", "hamlet-09", "farm-18", "farm-22", "bunker-03"];
/** What a capital has built around such a place: where, and how far it reaches. */
function city(g) {
  const res = [];
  for (const n of g.Nodes) {
    if (!/^[ACL]0$/.test(n.ID) || n.Far > 450) continue;
    const { nodes } = JSON.parse(fs.readFileSync(path.join(root, "server/data/frontier/world.json"), "utf8")), c = nodes.find((k) => k.id === n.ID), R = 5000 * Math.PI / 180;
    const e0 = (g.lon - c.lon) * R * Math.cos(g.lat * Math.PI / 180), n0 = (g.lat - c.lat) * R;
    for (const p of JSON.parse(fs.readFileSync(path.join(out, `${n.ID}.json`), "utf8")).put) {
      const e = p.east - e0, z = p.north - n0;
      if (Math.hypot(e, z) > 90) continue;
      for (const s of piece(p.id).solids) if (s.half && s.center[1] + s.half[1] > 0.5) { const [a, b] = turn(p.yaw ?? 0, s.center[0], s.center[2]); res.push({ id: p.id, e: e + a, n: z + b, r: Math.min(12, Math.hypot(s.half[0], s.half[2])) }); }
    }
  }
  return res;
}
for (const g of [...all.values()].sort((a, b) => LATE.includes(a.id) - LATE.includes(b.id))) {
  const owner = g.Nodes.find((n) => n.Owner)?.Owner ?? "compact", f = { compact: "c", league: "l", assembly: "a" }[owner];
  const ground = g.Red > 0.5 ? "red" : g.Wet > 0.42 ? "wet" : "gold", pos = here3(g), rng = stream(g.id + "how");
  const near = done.filter((d) => d.type === g.type).map((d) => ({ ...d, d: far(d.pos, pos) })).sort((a, b) => a.d - b.d);
  // the find: the one that is farthest from its like
  const finds = Object.keys(FINDS).filter((k) => (!FINDS[k].land || FINDS[k].land.includes(ground)) && !(k === "seam" && ground === "red") && !(k === "amber" && ground !== "red") && !(g.type === "habitat" && /dish|flags|cairn|hide/.test(k)) && !(FINDS[k].big && ["hamlet", "mine"].includes(g.type)));
  const find = finds.map((k) => [k, Math.min(9000, ...done.filter((d) => d.find === k).map((d) => far(d.pos, pos))) + 500 * rng()]).sort((a, b) => b[1] - a[1])[0][0];
  const raiders = ["bunker", "cave", "wreck"].includes(g.type) && g.Road > 230 && rng() < (g.type === "bunker" ? 0.55 : 0.45) && !SPECIAL[g.id];
  let best = null;
  if (SPECIAL[g.id]) best = { p: SPECIAL[g.id](g, f), name: "by hand", score: 0 };
  else for (const [name, build] of KINDS[g.type]) for (const flip of [1, -1]) {
    if (DRAW[g.id] && DRAW[g.id][0] !== name) continue;
    const p = new Place(g, { f, land: ground, flip, seed: name + flip + (DRAW[g.id]?.[1] ?? "") });
    p.coast = g.Coast < 300;
    build(p);
    const again = near.slice(0, 4).reduce((t, d, i) => t + (d.name === name ? 5 - i : 0), 0) + ((used[g.type + name] ?? 0) - (Math.min(...KINDS[g.type].map(([n]) => used[g.type + n] ?? 0)))) * 1.1;
    const score = p.cost() + again + rng() * 1.5;
    if (!best || score < best.score) best = { p, name, score };
  }
  const { p, name } = best;
  if (name !== "by hand") {
    if (!["cave", "habitat", "wreck", "bunker"].includes(g.type)) entry(p);
    people(p, g, { find, raiders });
    p.keepWalks();
    dress(p, g.type === "habitat" ? { rocks: 4, trees: 7, bushes: 9, r: 38 } : g.type === "hamlet" || g.type === "farm" ? { rocks: 2, trees: 6, bushes: 7, r: 34 } : { rocks: 4, trees: 4, bushes: 6, r: 28 });
  }
  if (LATE.includes(g.id)) {
    const near = city(g), in_ = (q) => near.find((c) => Math.hypot(c.e - q.east, c.n - q.north) < c.r + 1.2);
    for (const q of p.put) if (in_(q)) console.log(`${g.id}: ${q.id} at ${q.east} ${q.north} stands in the city's ${in_(q).id}`);
    p.put = p.put.filter((q) => !(/tree|sapling|grove|fir|maple|shrub|fern|lupin|heath|brush|stones/.test(q.id) && in_(q)));
  }
  used[g.type + name] = (used[g.type + name] ?? 0) + 1;
  done.push({ id: g.id, type: g.type, pos, name, find: name === "by hand" ? null : find });
  (tally[g.type] ??= {})[name] = (tally[g.type][name] ?? 0) + 1;
  if (!names.length || names.some((n) => g.id === n || g.type === n)) {
    fs.writeFileSync(path.join(out, `${g.id}.json`), p.file(`art/tools/sites/places.mjs (${name}${raiders ? ", raiders" : ""})`));
    if (args.includes("-v") || names.includes(g.id)) console.log(g.id, name, owner, ground, `${p.put.length} pieces, ${p.people.length} people, ${p.nodes.length} nodes`, raiders ? "raiders" : "", p.miss.length ? "no room: " + p.miss.join(" ") : "");
  }
  if (p.miss.length) (tally.miss ??= []).push(`${g.id}/${name}: ${p.miss.join(" ")}`);
}
const miss = tally.miss ?? []; delete tally.miss;
console.log(tally);
console.log(`${miss.length} places left something out`); if (args.includes("-m")) console.log(miss.join("\n"));
