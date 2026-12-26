/**
 * The yards of the supply war (docs/FRONTIER-WAR.md "A yard shows its store"): stillages whose cases the client draws
 * by what the place has in store, and what its people need for their work. It comes after everything else, and only
 * puts down what fits between it.
 *
 * In a layout:   yards(town)   before town.finish()
 * On a file:     node art/tools/sites/yards.mjs C2 --ground=<out of heights.mjs>.h      (as often as you like)
 *
 * A row of YARDS, all in metres east and north of the place's middle:
 *   raw, supply   where the stillages of that good stand: ["loom", 1, 2] in the pieces' own points stock.1 and stock.2
 *                 (a third of 16 cases each), or [e, n, yaw] one for 48 cases, or [e, n, yaw, 1] one for 16. Room for
 *                 as many cases as the place holds (server/data/war.json) shows one for each.
 *   floor         a slab under them where there is only grass: [id, e, n]
 *   drop          other cargo that stood there and would say something else: [id, e, n]
 *   when          [def, e, n, "raw" | "supply" | "work"]: who begins nearest to there does their job only while the
 *                 store has some, or while the place works
 *   haul          [def, when, [[e, n], ...]]: somebody more, who takes cases from the first spot to the last
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { Town, out, piece } from "./town.mjs";

export const YARDS = {
  C2: {
    floor: [["paving_small", -29, 4.2]],
    raw: [["dryer", 1, 3], ["loom", 1, 2, 3, 4], [-29, 3, 0], [-29, 5.4, 0]],
    supply: [["dispatch", 1, 2, 3, 4], [56, -54.4, 0], [56, -56.6, 0], [62, -54.4, 0]],
    drop: [["supplies", 24, -36], ["supplies", 62, -50.8], ["supplies", 16, 12]],
    when: [["rigger", -40.8, 7.5, "work"], ["sampler", -77.8, 18.3, "work"], ["tech", -77.8, 12.7, "work"], ["belttech", -62.1, 26, "work"], ["sorter", -79.5, 31.3, "work"], ["sorter", -26.4, 20.2, "work"], ["belttech", -16, 26.4, "work"],
      ["sorter", 41.5, -40.2, "supply"], ["controller", 61.5, -42, "supply"], ["porter", -72, -5, "work"], ["loader", -39, -17, "raw"], ["stevedore", -16, 6, "raw"], ["courier", 25, -24, "supply"]],
  },
  C6: {
    supply: [["coldstore", 1, 2, 3, 4, 5, 6], ["transfer", 1, 2, 3, 4], [-41, 31, 0], [34, 31, 0], [24, 31, 0], [-34, 31, 0]],
    drop: [["supplies", -41, 31], ["supplies", 34, 31], ["supplies", -4.6, -24.6]],
    when: [["sorter", -30.6, 45.9, "supply"], ["sorter", -30.6, 49.5, "supply"], ["handler", -42.5, 41, "supply"], ["loader", -43.5, 10.1, "supply"], ["loader", 27.5, 8.1, "supply"], ["loader", -12, 24, "supply"], ["stevedore", 9, 14, "supply"], ["porter", -3, 30, "supply"]],
  },
  C8: {
    raw: [[-26, -12.8, 0], [-26, -15.2, 0]],
    supply: [["camphut", 1], [-14.8, -19.6, 90, 1], [-26, -21, 90, 1]],
    drop: [["supplies", -13.6, -13.6], ["supplies", 6, -2.6]],
    when: [["millwright", -16.9, -1.9, "work"], ["tech", -9.1, 0.6, "work"]],
    haul: [["quarryman", "work", [[-29.6, 16], [-31, 2], [-30.4, -10.4], [-26, -11.2]]]],
  },
  // Red Trestle: supply in the freight yard round the counter's store, raw at the foundry, the mill and beside the counter.
  L0: {
    raw: [["foundry", 0, 1, 2, 3], [151, -152.6, 0, 1], [151, -155, 0], [151, -158, 0], [151, -161, 0], [151, -164, 0], [151, -167, 0], [151, -170, 0], [-217, -99, 90], [-217, -105, 90], [-217, -111, 90], [-187.6, 27.4, 0], [-175.4, 27.6, 0]],
    supply: [[-171.5, 56, 0], [-171.5, 53.2, 0], [-169.4, 47.4, 0], [-163.6, 55.6, 0], [-163.6, 58.4, 0],
      [-187.6, 38.8, 0], [-187.6, 36, 0], [-187.6, 33.2, 0], [-187.6, 30.4, 0], [-169, 38.8, 0], [-169, 36, 0], [-169, 33.2, 0], [-169, 30.4, 0]],
    drop: [["beams", 152, -160], ["beams", 152, -168], ["crates", -191.3, 34.8], ["crates", -173.1, 25.9]],
    when: [["smelter", 171, -158, "work"], ["belttech", 164.6, 90, "work"], ["belttech", 164.4, -90, "work"], ["yardmaster", 194, -43.5, "supply"], ["porter", -240, -7.4, "supply"]],
  },
  // Flint Row: raw stone lies by its saws, what is sawn goes out of the store and the shop.
  L1: {
    raw: [["sawshed", 2], [-20, 64.5, 0], [-13, 64.5, 0], [-42, 64.5, 0]],
    supply: [["store", 1, 2], ["shop", 2, 3], [-9, -1, 0], [-9, -4, 0], [-9, -7, 0]],
    when: [...[-71.6, -32.2].flatMap((e) => [48.3, 12.3].flatMap((n) => [["quarryman", e, n, "work"], ["breaker", e + 15.2, n, "work"], ["fitter", e + 16.7, n + 1.3, "work"]])),
      ["rigger", 25.5, 87.2, "work"], ["controller", 5.6, 81.9, "work"], ["tech", -104.6, 23.2, "work"], ["loader", 35, 41, "supply"], ["stevedore", 19, 41, "supply"], ["handler", 108, -6, "supply"]],
  },
  // Cinder Cut: ore before the bays and in the crusher, what is sorted by the scales and the garage.
  L2: {
    raw: [["orebays", 0, 1, 2, 3], ["crusher", 0, 1], [-50, 81, 0], [-50, 78, 0], [-50, 75, 0, 1]],
    supply: [["store", 1, 2], ["weigh", 0, 1], ["shop", 2, 3], ["haulgarage", 0, 1], ["scalehall", 0, 1], [78, -62, 0]],
    when: [["breaker", -74.8, 33.1, "work"], ["millwright", -71.9, 33.4, "work"], ["sorter", -1, 86.6, "work"], ["sorter", 8, 86.6, "work"], ["sorter", 17, 86.6, "work"], ["analyst", 5, 88.4, "work"], ["belttech", -30, 46, "work"],
      ["stevedore", 79, 25.6, "raw"], ["loader", -70, -42, "supply"], ["porter", 80, -80, "supply"], ["planner", 12.5, 27.4, "supply"]],
  },
  // Tongs: metal for the shop in the east, parts ready to go at the store in the west. A truck stands where repairbay has its points.
  L3: {
    raw: [["shop", 0, 1, 2, 3], [76, 48.5, 0], [76, 45.8, 0], [84.5, 46, 0]],
    supply: [["store", 1, 2], [-112, 45.5, 0], [-112, 42, 0], [-112, 38, 0], [-112, 34, 0]],
    drop: [["freight", -112, 42], ["freight", -112, 34]],
    when: [["fitter", -25.8, 32.5, "work"], ["millwright", -36.2, 40.9, "work"], ["fitter", 25.8, 27.5, "work"], ["millwright", 36.2, 19.1, "work"], ["caster", 85.7, 30.5, "work"], ["millwright", 86.1, 30.3, "work"],
      ["sorter", -90.5, 33.6, "supply"], ["stevedore", -74, 24, "supply"], ["planner", 32.3, -20.6, "supply"], ["handler", 62, 34, "raw"], ["loader", -34, 67, "raw"]],
  },
  // Rust Basin: salt by its shed in the west, what goes out by the store in the east.
  L4: {
    raw: [["saltshed", 0], [-104.5, 48, 90], [-104.5, 42.5, 90], [-90, 54.4, 0], [-76, 56, 90]],
    supply: [["store", 1, 2], [98, -18.6, 0], [98, -22, 0], [98, -25.4, 0], [88, -8.6, 0]],
    drop: [["freight", 98, -20], ["crates", 88, -8.8]],
    when: [["millwright", -0.1, 28.4, "work"], ["fitter", 8.6, 36, "work"], ["tech", 81.9, 21.8, "work"], ["rigger", 74, 22, "work"], ["loader", -85.5, 20.8, "raw"], ["loader", -62, 20, "raw"],
      ["planner", -21.7, -18.6, "supply"], ["sorter", 69.5, -17.6, "supply"], ["stevedore", 57, -22, "supply"], ["handler", 110, 30, "supply"]],
  },
  // Auger: what arrives is locked away in the garage, what goes west stands ready by the hoist (docs/visual/frontier/depots).
  L5: {
    supply: [["slanthoist", 1, 2], ["haulgarage", 0, 1, 2], ["shed", 0], [-21, 22.6, 0], [-14.2, 22.6, 0], [-8, 23.4, 0], [30, -27, 0], [38.4, -27.4, 0], [82, -26.6, 0]],
    drop: [["crates", -20.6, 22.4], ["crates", -14, 22.2], ["coils", -8, 24], ["crates", 30.6, -26.8], ["freight", 38.4, -27.4], ["crates", 82.4, -26.8], ["crates", -22, 1], ["crates", 71, -36], ["crates", 70, 28], ["crates", -34, -30]],
    when: [["millwright", -48.1, 34.8, "work"], ["controller", -36.5, 38.8, "work"], ["yardmaster", 0.3, -3.1, "work"], ["fitter", 17.1, -37.4, "work"], ["millwright", 7.9, -46.6, "work"],
      ["stevedore", -29, 25, "supply"], ["loader", 88, -31, "supply"], ["rigger", 72, -30, "supply"]],
  },
  // Anvil: small kits inside the engine shed, the next truck for Sinter in the east; the west stand and the intake stay free.
  L6: {
    supply: [["engineshed", 1, 2], ["forgehall", 0, 1], [32.5, 22.5, 90], [31.4, 34.4, 90], [-20, 24, 0], [30.4, -20, 90], [28, -33, 0], [64, 34.6, 0], [71.4, 34.6, 0]],
    drop: [["freight", 32.5, 22.5], ["crates", 31.2, 34.4], ["crates", -20, 24.4], ["crates", 30.4, -20], ["freight", 28, -33]],
    when: [["millwright", 3.5, 29.6, "work"], ["fitter", -9.9, 34.6, "work"], ["fitter", 19.4, 30.3, "work"], ["smelter", -29.9, -22.4, "work"], ["caster", -36.9, -23.6, "work"], ["handler", 15.5, -8.2, "supply"],
      ["stevedore", 28.6, 24, "supply"], ["loader", 51, 34, "supply"]],
  },
  // The camps: what is dug up by the machine, what they live on by the truck.
  L7: {
    raw: [[-7.6, -14.5, 90], [-14, -5.2, 0]],
    supply: [[13.2, -13, 90]],
    drop: [["crates", -7.91, -14.51]],
    when: [["fitter", 5.7, -11.4, "work"], ["millwright", -10.1, -10.5, "work"], ["tech", -25.7, -16.8, "work"], ["handler", 15.6, -5.4, "supply"]],
  },
  L8: {
    raw: [[-13.5, 3.4, 0], [-19.4, 3.4, 0]],
    supply: [[44.4, 8.6, 90]],
    when: [["quarryman", -21.5, 7.7, "work"], ["breaker", -11, 11.3, "work"], ["fitter", 8.7, -10.8, "work"], ["tech", 40.7, -10.2, "work"], ["handler", 32, 5, "supply"]],
  },
  // The outposts live on what is brought to their store.
  L9: {
    supply: [["store", 1, 2], [-20.4, 34, 0]],
    drop: [["freight", -20.4, 34]],
    when: [["handler", -14.5, 20.5, "work"], ["fitter", 30.5, -22.7, "work"], ["stevedore", -24, 14.6, "supply"]],
  },
  L10: {
    supply: [["store", 1, 2], [-46, 33.8, 0]],
    drop: [["crates", -46, 34]],
    when: [["smelter", -1.1, 21.2, "work"], ["millwright", 0.5, 22.2, "work"], ["stevedore", -46, 7.6, "supply"]],
  },
  C10: {
    supply: [["bunker", 3], [20.6, -7.4, 0], [23, -9.6, 0, 1]],
    // its bay is as deep as the bunker: stock.1 and stock.2 are where a truck's tail comes
    drop: [["supplies", 21, -7], ["supplies", 13, -13.4]],
    when: [["porter", 36, 1, "supply"], ["stevedore", -20, -11, "supply"]],
  },
};

export function yards(t) {
  const y = YARDS[t.id], near = (list, e, n) => list.map((p) => [Math.hypot(p.east - e, p.north - n), p]).sort((a, b) => a[0] - b[0])[0] ?? [1e9];
  const say = (why) => (t.missed ??= []).push(why);
  if (!y) throw new Error(`${t.id} has no yard in YARDS`);
  t.put = t.put.filter((p) => !/[.]stillage_/.test(p.id));
  for (const [id, e, n] of y.drop ?? []) { const [d, p] = near(t.put.filter((p) => p.id === t.full(id)), e, n); if (d < 1) t.put = t.put.filter((q) => q !== p); }
  for (const [id, e, n] of y.floor ?? []) {
    const { center: c, half: h } = piece(t.full(id)).solids[0], over = (p, by) => Math.abs(p.east - e - c[0]) < h[0] + by && Math.abs(p.north - n - c[2]) < h[2] + by;
    t.put = t.put.filter((p) => !(p.id === t.full(id) && Math.hypot(p.east - e, p.north - n) < 0.1) && !(/[.](heath|shrubs|grove_low|sapling)$/.test(p.id) && over(p, 0.8)));
    t.add(id, e, n, 0, t.height(e, n) - 0.03);
  }
  t._boxes = null;
  t.keepDoors();
  const kept = t.keep;                                        // nobody's way is shut
  t.keep = [...kept, ...t.people.flatMap((p) => [[p.east, p.north], ...(p.route ?? [])]).concat(t.marks.map((m) => [m.east, m.north])).map(([e, n]) => ({ e, n, r: 1.3 })), ...t.people.flatMap((p) => { const w = [[p.east, p.north], ...(p.route ?? [])], q = []; for (let i = 0; i + 1 < w.length; i++) for (let k = 0.7, d = Math.hypot(w[i + 1][0] - w[i][0], w[i + 1][1] - w[i][1]); k < d; k += 0.7) q.push({ e: w[i][0] + (w[i + 1][0] - w[i][0]) * k / d, n: w[i][1] + (w[i + 1][1] - w[i][1]) * k / d, r: 0.7 }); return q; })];
  // Some pieces have their points on the ground and not on their floor, a hand higher.
  const sill = (p, q) => Math.max(q.height, ...t.solids(p).filter((s) => [0, 2].every((k) => Math.abs((k ? q.north : q.east) - s.c[k]) < s.ax.reduce((sum, a, i) => sum + Math.abs(a[k]) * s.h[i], 0))).map((s) => s.c[1] + s.h[1]).filter((h) => h < q.height + 0.35));
  const room = {};
  for (const good of ["raw", "supply"]) for (const s of y[good] ?? []) {
    const one = `struct.common.stillage_${good}`;
    if (typeof s[0] === "string") {
      const house = t.put.filter((p) => p.id === t.full(s[0]));
      if (!house.length) say(`${s[0]}, for its stores`);
      for (const p of house) for (const q of t.points(p, "stock")) if (s.includes(+q.name.split(".")[1])) { t.add(one, q.east, q.north, q.yaw, sill(p, q)); room[good] = (room[good] ?? 0) + 16; }
    } else {
      const [e, n, yaw, bays = 3] = s;
      if (t.set(bays === 3 ? `${one}_3` : one, e, n, yaw)) room[good] = (room[good] ?? 0) + 16 * bays;
    }
  }
  t.keep = kept;
  for (const p of t.people) for (const j of p.jobs ?? []) delete j.when;
  for (const [def, e, n, when] of y.when ?? []) {
    const [d, p] = near(t.people.filter((p) => p.def === `npc.haven.${def}`), e, n), j = p?.jobs?.find((j) => j.action !== "deliver");
    if (d < 4 && j) j.when = when; else say(`the work of ${def} at ${e}, ${n}`);
  }
  if (y.haul) {
    t.map(t.ground);
    for (const [who, when, way] of y.haul) {
      t.people = t.people.filter((p) => !(p.def === `npc.haven.${who}` && Math.hypot(p.east - way[0][0], p.north - way[0][1]) < 3));
      const before = t.people.length;
      t.walks([[who, way]], "npc.haven.");
      const p = t.people[before], stops = way.length - 1;
      // walks() has them load at the second stop and only some trades carry: here they take it up where they begin.
      if (p) { p.jobs = [{ stop: 0, action: "load", face: [...p.route[0].slice(0, 2).map((v, i) => 2 * v - [p.east, p.north][i]), p.route[0][2]], when }, { stop: stops - 1, action: "deliver", face: [p.route.at(-1)[0], p.route.at(-1)[1] - 1.4, p.route.at(-1)[2]] }]; }
    }
  }
  console.log(`yard: room for ${Object.entries(room).map(([k, v]) => `${v} cases of ${k}`).join(" and ")}`);
}

// ---- on a file --------------------------------------------------------------------------------------------

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const id = process.argv[2], ground = process.argv.find((a) => a.startsWith("--ground="))?.slice(9);
  if (!YARDS[id] || !ground) { console.error(`usage: yards.mjs <${Object.keys(YARDS)}> --ground=<out of heights.mjs>.h`); process.exit(1); }
  const file = path.join(out, `${id}.json`), text = fs.readFileSync(file, "utf8"), doc = JSON.parse(text);
  const kit = { C: "compact", L: "league", A: "assembly" }[id[0]] ?? "common", FLOOR = /[.](paving|yard|path|apron|flintfloor|shoulder|lane|patch|rim|verge|terrace|pad)[a-z_]*$/;
  const t = new Town(id, kit, { r: /^[A-Z]0$/.test(id) ? 400 : 200, floor: [...new Set(doc.put.filter((p) => FLOOR.test(p.id)).map((p) => p.id.split(".").at(-1)))] });
  Object.assign(t, { level: doc.level.map((p) => ({ yaw: 0, ...p })), put: doc.put.map((p) => ({ yaw: 0, ...p })), people: doc.people, marks: doc.marks, lines: (doc.roads ?? []).map((l) => ({ width: l.width, points: l.points })) });
  t.network();
  t.read(ground);
  yards(t);
  if (t.missed?.length) { t.missed.forEach((m) => console.error("no room for", m)); process.exit(1); }
  const bare = doc.put.some((p) => p.yaw === undefined), row = ({ yaw, ...p }) => JSON.stringify(yaw || !bare ? { ...p, yaw } : p);      // as the file writes them
  const list = (k, rows) => (s) => s.replace(new RegExp(`"${k}": \\[\\n(\\s*)[^]*?(\\n\\s*)\\]`), (_, a, b) => `"${k}": [\n${rows.map((r) => a + r).join(",\n")}${b}]`);
  fs.writeFileSync(file, list("people", t.people.map((p) => JSON.stringify(p)))(list("put", t.put.map(row))(text)));
}
