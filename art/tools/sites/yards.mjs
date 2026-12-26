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
  const room = {};
  for (const good of ["raw", "supply"]) for (const s of y[good] ?? []) {
    const one = `struct.common.stillage_${good}`;
    if (typeof s[0] === "string") {
      const house = t.put.filter((p) => p.id === t.full(s[0]));
      if (!house.length) say(`${s[0]}, for its stores`);
      for (const p of house) for (const q of t.points(p, "stock")) if (s.includes(+q.name.split(".")[1])) { t.add(one, q.east, q.north, q.yaw, q.height); room[good] = (room[good] ?? 0) + 16; }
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
  const t = new Town(id, kit, { r: 200, floor: [...new Set(doc.put.filter((p) => FLOOR.test(p.id)).map((p) => p.id.split(".").at(-1)))] });
  Object.assign(t, { level: doc.level, put: doc.put, people: doc.people, marks: doc.marks, lines: (doc.roads ?? []).map((l) => ({ width: l.width, points: l.points })) });
  t.network();
  t.read(ground);
  yards(t);
  if (t.missed?.length) { t.missed.forEach((m) => console.error("no room for", m)); process.exit(1); }
  const list = (k, rows) => (s) => s.replace(new RegExp(`"${k}": \\[\\n[^]*?\\n\\]`), () => `"${k}": [\n${rows.map((r) => " " + JSON.stringify(r)).join(",\n")}\n]`);
  fs.writeFileSync(file, list("people", t.people)(list("put", t.put)(text)));
}
