/**
 * The places made one by one (docs/visual/frontier/minor and approaches): six on the ice, six on islands
 * in the southern sea, and the five on the ways around Stillwater. In the plan's own frame, as places.mjs;
 * `face` is where its y runs when no way leads there.
 */
import { Place } from "./small.mjs";

const W = (def, at, ...acts) => [`npc.haven.${def}`, at, acts];
/** Poles and cairns along the way one comes on foot over the ice: nobody finds back without. */
function trail(p, pts) { for (const [x, y] of pts) p.at("cairn", x, y, 0, { slip: 2.4, must: false }); }
function drifts(p, k = 5, r0 = 14, r1 = 40) { p.some("struct.wild.drift", k, 0, 8, r0, r1, { gap: 1 }); p.some("struct.wild.stones_ice", 3, 0, 8, r0 + 6, r1); p.some("struct.wild.spires", 3, 0, 8, r1 - 10, r1 + 4); }
function shore(p, rocks = 5, green = 9) { p.some("struct.wild.stones", rocks, 0, 0, 24, 44); p.some("struct.wild.outcrop", 2, 0, 0, 34, 42); p.some(p.land.bush, green, 0, 0, 10, 42, { gap: 0.6 }); p.some(p.land.tree, 3, 0, 0, 24, 40); }
/** The sea, let in where there was shore: a bay with its floor `deep` under the water. */
function bay(p, x, y, rx, ry, deep = 1.6) { return p.pool(x, y, rx, ry, { level: -5, deep }); }
const SEA = -5;
function finish(p, crew, want, nodes) { p.walks(); p.crew(crew, want); for (const [def, x, y] of nodes) p.node(def, x, y, 5); p.keepWalks(); return p; }
const ice = (g, f, face) => new Place(g, { f, land: "ice", face }), isle = (g, f, face) => new Place(g, { f, land: "sea", face });

export const SPECIAL = {
  // ==== on the ice ==========================================================================================
  "research-01": (g, f) => {                              // Ice Lab: orange halls on legs, cores in rows under their lights
    const p = ice(g, f, 20);
    p.yard(0, 8, 58, 48);
    p.at("icelab", -4, 22, 180); p.at("quonset", 20, 16, -100, { slip: 2 }); p.at("cores_ice", -14, 7, 160); p.at("cores_ice", -8, 6, 180); p.at("tripod", 3, 6, 0);
    p.at("solar", 14, -3, 180); p.at("solar", 14, -7.6, 180); p.at("crawler_ice", -20, -4, 60); p.at("gauge", 7, 13, 0); p.at("battery", -22, 14, 90); p.at("snowcat", 7, -9, 40);
    p.at("flags", -6, -10, 0); trail(p, [[3, -18], [-2, -27], [4, -36]]); p.at("scatter", 12, 5, 30, { slip: 2.4 }); p.at("struct.compact.lamp", -3, 11, 0); p.at("struct.compact.lamp", 11, 9, 0);
    finish(p, [W("analyst", ["cores_ice", "tripod", "quonset"], "service"), W("surveyor", ["gauge", "solar", "battery"], "service"), W("sampler", ["tripod", "cores_ice", "snowcat"], "load", "deliver"), W("rigger", ["crawler_ice", "snowcat"], "service")], 4, [["node.ice", 20, -14]]);
    drifts(p); return p;
  },
  "cave-01": (g, f) => {                                  // The Blue Vault
    const p = ice(g, f, 200);
    p.yard(0, 14, 50, 52); p.yard(0, 45, 40, 9, 5);
    p.at("cave_ice", 0, 21, 180); p.at("awning", -15, -3, 60); p.at("tripod", -7, 1, 0); p.at("gauge", 9, 1, 0);
    p.at("spires", -19, 15, 20, { slip: 3 }); p.at("spires", 19, 10, 200, { slip: 3 }); p.at("spires", -17, 32, 80, { slip: 3 }); p.at("spires", 21, 30, 140, { slip: 3 }); p.at("seam_blue", 13, 1, 200, { slip: 3 });
    p.at("snowcat", 14, -8, 60); p.at("cores_ice", -13, -9, 90, { slip: 2.4 }); p.at("shrine", 5, -4, 180, { slip: 2.4 }); trail(p, [[2, -14], [-3, -23], [3, -32], [-2, -41]]);
    finish(p, [W("sampler", ["cave_ice", "seam", "cores_ice"], "service"), W("ranger", ["cairn", "shrine", "tripod"], "watch"), W("analyst", ["cores_ice", "awning"], "service")], 3, [["node.crystal", -6, 9], ["node.ice", 20, 0]]);
    drifts(p, 4, 20, 42); return p;
  },
  "wreck-01": (g, f) => {                                 // The lost expedition: its machines in a line, the last tracks end
    const p = ice(g, f, 330);
    p.yard(0, 12, 44, 56);
    p.lane(3, [[0, 0], [3, 10], [2, 20], [5, 30], [4, 34]]);
    p.at("crawler_ice", -6, 6, 15); p.at("crawler_ice", -3, 18, 8, { slip: 2 }); p.at("crawler", -2.5, 31, 340, { slip: 2.4 }); p.at("snowcat", 9, 37, 60, { slip: 3 });
    p.at("awning_l", 12, 14, -70, { slip: 2 }); p.at("scatter", 10, 5, 20); p.at("scatter", 8, 25, 80, { slip: 2.4 }); p.at("campfire", 15, 23, 0, { slip: 2.4 }); p.at("graves", -15, 26, 100, { slip: 2.4 }); p.at("tripod", -13, 13, 0, { slip: 2.4 });
    p.at("engine", -15, 1, 70, { slip: 2.4 }); trail(p, [[2, -10], [-4, -20], [3, -31]]); p.at("menhir", 16, 34, 200, { slip: 3 });
    p.some("struct.wild.drift", 5, 0, 16, 5, 20, { gap: 0.2 });
    finish(p, [W("sorter", ["scatter", "crawler_ice", "tripod"], "load", "deliver"), W("ranger", ["graves", "campfire", "menhir"], "watch")], 2, [["node.wreck", -16, 34], ["node.wreck", 17, 6]]);
    drifts(p, 4, 22, 42); return p;
  },
  "radio-01": (g, f) => {                                 // Polar weather mast: cups as large as boats, one lit window
    const p = ice(g, f, 90);
    p.yard(0, 14, 58, 52);
    p.at("cupmast", 9, 22, 0); p.at("cabin_p", -14, 8, 80); p.at("battery", -17, 20, 100); p.at("solar", -8, 29, 180); p.at("solar", -8, 33.4, 180);
    p.at("gauge", -4, 14, 0); p.at("gauge", 14, 3, 0); p.at("fueltank", -23, 9, 0); p.at("snowcat", -9, -4, 100); p.at("dish", -18, 29, 150, { slip: 2.4 }); p.at("stores", -10, 3, 60, { slip: 2.4 });
    p.at("flags", 5, 6, 90, { slip: 2.4 }); trail(p, [[3, -10], [-3, -20], [3, -30], [-2, -40]]); p.at("struct.compact.lamp", -8, 12, 0);
    finish(p, [W("surveyor", ["gauge", "solar", "cupmast"], "service"), W("tech", ["battery", "dish", "fueltank"], "service"), W("ranger", ["flags", "cairn"], "watch")], 3, [["node.ice", 22, 0]]);
    drifts(p); return p;
  },
  "mine-01": (g, f) => {                                  // The deep core: what was air a hundred thousand years ago
    const p = ice(g, f, 150);
    p.yard(0, 12, 58, 50);
    p.at("coredrill", 0, 20, 180); p.at("quonset", 17, 21, -100); for (const [x, y] of [[8, 6], [14, 5], [20, 4]]) p.at("cores_ice", x, y, 180); p.at("cabin_p", -17, 13, 90); p.at("cabin_p", -17, 23, 90);
    p.at("battery", -8, 31, 160, { slip: 2.4 }); p.at("fueltank", -12, 3, 90); p.at("snowcat", -8, -4, 60); p.at("crawler_ice", 11, -6, 100); p.at("winch", 7, 31, 180, { slip: 2.4 }); p.at("gauge", 24, 13, 0, { slip: 2.4 });
    p.at("struct.compact.container_pale", -22, 2, 0, { slip: 2.4 }); p.at("struct.compact.lamp", -6, 12, 0); p.at("struct.compact.lamp", 10, 12, 0); trail(p, [[3, -16], [-3, -26], [3, -36]]);
    finish(p, [W("quarryman", ["coredrill", "winch"], "service"), W("orehand", ["cores_ice", "coredrill", "snowcat"], "load", "deliver"), W("analyst", ["cores_ice", "quonset", "cabin_p"], "service"), W("belttech", ["fueltank", "battery", "winch"], "service")], 4, [["node.ice", -20, -9], ["node.ice", 24, -9]]);
    drifts(p); return p;
  },
  "bunker-01": (g, f) => {                                // The radar under the snow: nobody has told it that the war is over
    const p = ice(g, f, 270);
    p.yard(0, 14, 56, 50); p.yard(0, 42, 34, 9, 3);
    p.at("radome", 0, 24, 180); p.row("gabion", -14, 7, -4, 7, 4.1); p.row("gabion", 4, 7, 14, 7, 4.1); p.at("mast", 19, 26, 0, { slip: 2 }); p.at("battery", -18, 22, 90);
    p.at("dish", -19, 31, 150, { slip: 2.4 }); p.at("watchtower", 18, 7, 200, { slip: 2.4 }); p.at("fueltank", -20, 9, 0); p.at("struct.common.crates", -12, 1, 20); p.at("struct.common.pallet", -9, -1, 0); p.at("tripod", -14, -4, 0, { slip: 2.4 });
    p.at("snowcat", 8, -6, 70); p.at("walker", -21, -4, 60, { slip: 3 }); trail(p, [[3, -14], [-3, -24], [3, -34]]); p.at("struct.compact.lamp", 5, 11, 0);
    p.walks();
    p.guard("npc.raider.gunner", p.all("radome")[0]); p.guard("npc.raider.gunner", p.all("watchtower")[0]); p.guard("npc.raider.guard", [-6, 4, 180]); p.guard("npc.raider.guard", [6, 4, 180]); p.guard("npc.raider.guard", [-15, 14, 230]);
    p.node("node.crystal", 22, -8, 5); drifts(p); return p;
  },
  // ==== in the southern sea =================================================================================
  "hamlet-01": (g, f) => {                                // Island market: boats come from three coasts and nobody asks whose
    const p = isle(g, f, 180);
    p.yard(0, -4, 66, 34); bay(p, 4, 44, 26, 24);
    for (const [k, x] of [["rose", -26], ["teal", -15], ["straw", -4]]) p.at(`stilthouse_${k}`, x, -14, 0, { slip: 2 }); p.at("bakehouse", 9, -15, 0, { slip: 2 }); p.at("stilthouse_teal", 21, -13, -20, { slip: 2.4 });
    for (const [k, x, y, a] of [["c", -13, 1, 180], ["l", -7.5, 1, 180], ["a", -2, 1, 180], ["l", -10, 8.5, 0], ["c", -4.5, 8.5, 0]]) p.at(`stall_${k}`, x, y, a, { slip: 1.6 });
    for (let i = -1; i < 3; i++) p.over("pier", 6, 22.6 + 3.8 * i, 90, 0); p.over("pier", 6 + 3.6, 34.6, 0, 0); p.at("fishrack", 13, 9, 180, { slip: 2.4 }); p.at("fishrack", 19, 7, 160, { slip: 2.4 }); p.over("tug", 17, 36, 60, SEA - 1.4);
    p.at("washing", 25, -3, -60, { slip: 3 }); p.at("well", 5, -5, 0, { slip: 2.4 }); p.at("flags", -18, 8, 90, { slip: 2.4 }); p.at("campfire", 7, 3, 0, { slip: 2.4 }); p.at("woodpile", 3, -9, 0, { slip: 2.4 }); p.at("mast", -30, -1, 0, { slip: 3 });
    for (const [x, y] of [[-18, -6], [0, -6], [16, -5], [9, 13]]) p.at("struct.assembly.lamp", x, y, 0, { slip: 2.4, must: false });
    finish(p, [W("trader", ["stall", "fishrack", "stall"], "shop", "deliver"), W("steward", ["bakehouse", "campfire", "well"], "service"), W("custodian", ["washing", "well"], "service"), W("porter", ["fishrack", "stall", "woodpile"], "load", "deliver"), W("courier", ["flags", "stall", "campfire"], "watch")], 5, [["node.resin", 28, -20]]);
    shore(p, 4, 7); return p;
  },
  "mine-02": (g, f) => {                                  // Offshore rig: a deck on piles, the grab goes down where it is deep
    const p = isle(g, f, 0);
    p.yard(0, -10, 56, 32); bay(p, 2, 45, 34, 34, 3.4);
    for (const x of [-6, 6]) for (const y of [7.4, 19.4]) p.over("rigdeck", x, y, 0, 0); p.over("gantry", 6, 23.4, 0, 0.1);   // from where the shore is still level
    p.over("cabin_l", -7.4, 21.4, 180, 0.1); p.over("fueltank_rust", -10, 12.4, 0, 0.1);
    p.at("orebin", -18, -3, 0, { slip: 2 }); p.at("belt", -10.5, -1, 90, { slip: 3, must: false }); p.at("bunkhouse_l", 15, -14, 0, { slip: 2 }); p.at("struct.league.freight", 14, 0, 90, { slip: 2 }); p.at("struct.league.freight", 20, 1, 80, { slip: 2.4 }); p.at("struct.league.crates", 7, -2, 0, { slip: 2.4 });
    p.at("cores", 1, -13, 0, { slip: 2.4 }); p.at("fueltank", -22, -14, 0, { slip: 2.4 }); p.at("mast", -11, -16, 0, { slip: 2.4 }); p.at("winch", -3, -4, 180, { slip: 2.4 }); p.at("workbench", 4, -20, 0, { slip: 2.4 });
    for (const [x, y] of [[-13, 3], [9, 0], [3, -8]]) p.at("struct.league.lamppost", x, y, 0, { slip: 2.4, must: false });
    finish(p, [W("orehand", ["orebin", "freight", "crates"], "load", "deliver"), W("belttech", ["winch", "belt", "fueltank"], "service"), W("surveyor", ["cores", "mast"], "service"), W("quarryman", ["winch", "workbench"], "service")], 4, [["node.ore.copper", 24, -22], ["node.sulfur", -24, -22]]);
    shore(p, 6, 4); return p;
  },
  "service-01": (g, f) => {                               // Airstrip: gravel, a windsock, one small shuttle on its hose
    const p = isle(g, f, 90);
    p.yard(4, 0, 44, 84); p.lane(12, [[14, -44, 0], [14, 0, 0], [14, 44, 0]]);
    p.at("hangar", -12, 13, 90, { slip: 2 }); p.at("plane", 0, -12, 60, { slip: 2.4 }); p.at("fueltank", -11, 0, 0, { slip: 2.4 }); p.at("pump", -14, -7, 90, { slip: 2.4 }); p.at(`bunkhouse_${f}`, -15, -20, 90, { slip: 2.4 });
    p.at("flags", 3, 31, 90, { slip: 2.4 }); p.at("mast", -11, 32, 0, { slip: 2.4 }); p.at("gauge", 4, 20, 0, { slip: 2.4 }); p.at("workbench", -2, 13, 90, { slip: 2.4 }); p.at("tyres", -3, 24, 90, { slip: 2.4 }); p.at("struct.common.crates", 0, 7, 0, { slip: 2.4 }); p.at("struct.common.pallet", -2, -23, 0, { slip: 2.4 });
    for (const y of [-36, -18, 0, 18, 36]) p.at("struct.assembly.bollard", 21.5, y, 0, { must: false, road: 0.5 }); p.at("campfire", -5, -29, 0, { slip: 2.4 });
    finish(p, [W("fitter", ["plane", "workbench", "hangar"], "service"), W("marshal", ["flags", "plane", "gauge"], "signal"), W("rigger", ["pump", "tyres", "fueltank"], "service"), W("steward", ["campfire", "bunkhouse"], "service")], 4, [["node.silica", -26, 0]]);
    shore(p, 5, 9); return p;
  },
  "wreck-02": (g, f) => {                                 // The sunken tug, at low tide
    const p = isle(g, f, 250);
    p.yard(0, -6, 46, 34); bay(p, 0, 40, 30, 28, 1.3);
    p.over("tug", 0, 34, 70, SEA - 1.6);
    p.at("awning", -9, 3, 180, { slip: 2.4 }); p.at("tripod", 3, 4, 0, { slip: 2.4 }); p.at("scatter", 9, 5, 0, { slip: 2.4 }); p.at("engine_rust", 15, 1, 60, { slip: 2.4 }); p.at("winch", -15, -6, 60, { slip: 2.4 }); p.at("rover", 8, -10, 70, { slip: 2.4 });
    p.at("campfire", -4, -7, 0, { slip: 2.4 }); p.at("fishrack", -17, 1, 100, { slip: 3.2 }); p.at("cabin_a", 1, -17, 0, { slip: 2.4 }); p.at("fueltank_rust", 17, -10, 0, { slip: 2.4 }); p.at("struct.common.crates", 7, -3, 0, { slip: 2.4 }); p.at("graves", -18, -17, 45, { slip: 2.4 });
    finish(p, [W("breaker", ["engine_rust", "tripod", "winch"], "service"), W("sorter", ["scatter", "crates", "rover"], "load", "deliver"), W("ranger", ["campfire", "graves"], "watch")], 3, [["node.wreck", 18, -18], ["node.wreck", -22, -4]]);
    shore(p, 6, 8); return p;
  },
  "radio-02": (g, f) => {                                 // Coast Watch: a lamp, a dish, a log of every ship
    const p = isle(g, f, 300);
    p.yard(0, 4, 54, 46);
    p.at("mast", -11, 17, 0); p.at("dish", 1, 21, 20); p.at("dish", 11, 19, -30); p.at("cabin_a", -14, 3, 90); p.at("cabin_a", -5, -6, 0, { slip: 2.4 }); p.at("battery", 15, 6, -90); p.at("solar", 10, -7, 180); p.at("solar", 10, -11.4, 180);
    p.at("watchtower", 19, 22, 200, { slip: 2.4 }); p.at("fueltank", -21, 6, 0, { slip: 2.4 }); p.at("flags", 2, 29, 0, { slip: 2.4, must: false }); p.at("gauge", 5, 9, 0); p.at("bones", -20, -14, 120, { slip: 3 }); p.at("struct.assembly.bench", -2, 13, 0, { slip: 2.4 }); p.at("struct.assembly.lamp", -8, 9, 0);
    finish(p, [W("surveyor", ["gauge", "solar", "dish"], "service"), W("tech", ["battery", "mast", "dish"], "service"), W("ranger", ["bench", "flags", "bones"], "watch")], 3, [["node.silica", 20, -20]]);
    shore(p, 6, 10); return p;
  },
  "research-02": (g, f) => {                              // Tide Lab: glass over the pools, pipes down into them
    const p = isle(g, f, 60);
    p.yard(0, -8, 60, 36); bay(p, 0, 42, 32, 27, 1.1);
    p.at("glassdome", -13, 0, 0, { slip: 2 }); p.at("glassdome", 3, -13, 0, { slip: 2 }); p.at("cabin_a", 17, -6, -60, { slip: 2.4 }); p.at("cores", 6, 1, 180, { slip: 2.4 }); p.over("intake", -5, 13.6, 0, -0.3); p.over("intake", -10, 13.6, 0, -0.3);
    for (let i = -1; i < 3; i++) p.over("pier", 9, 19 + 3.8 * i, 90, 0); p.over("pier", 12.6, 31, 0, 0);
    p.at("battery", -22, -13, 90, { slip: 2.4 }); p.at("gauge", 13, 3, 0, { slip: 2.4 }); p.at("mast", 16, -19, 0, { slip: 4 }); p.at("solar", -10, -20, 0, { slip: 2.4 }); p.at("awning_a", 16, 6, 180, { slip: 3, must: false }); p.at("tripod", 1, 5, 0, { slip: 2.4 }); 
    p.at("struct.assembly.lamp", -4, -5, 0); p.at("struct.assembly.lamp", 10, -9, 0, { slip: 2.4 }); p.at("struct.assembly.bench", 0, 0, 0, { slip: 2.4 });
    finish(p, [W("botanist", ["glassdome", "bench"], "service"), W("sampler", ["tripod", "cores", "gauge"], "load", "deliver"), W("analyst", ["cores", "cabin_a"], "service"), W("surveyor", ["gauge", "battery", "solar"], "service")], 4, [["node.crystal", -24, 6]]);
    shore(p, 6, 8); return p;
  },
  // ==== around Stillwater ===================================================================================
  "service-14": (g, f) => {                               // Verge Repair: a canopy frames the wheel change
    const p = new Place(g, { f, land: "gold", flip: -1 });
    p.yard(4, 10, 66, 42);
    p.lane(6, [[0, 0], [8, 6], [20, 6], [27, -4], [20, -11], [6, -10]], true);
    p.at("solarroof", 4, 17, 180); p.at("rover_jacked", 4, 16.4, 80, { gap: -0.06, slip: 2.4 }); p.at("tyres", -8, 15.5, 90); p.at("workbench", -2.5, 25.6, 180, { slip: 2 }); p.at("pump", 16, 13.5, 180); p.at("fueltank", 22, 16, 0); p.at(`cabin_${f}`, 28, 15, -120, { slip: 2.4 });
    for (const [x, y] of [[-21, 2], [-21, 9], [-21, 16], [-11.5, 2.5]]) p.at("crop_fibre", x, y, 0, { slip: 0.8 }); p.at("harvest_fibre", -13, 8.5, 0, { slip: 2 });
    p.at("rover", 9, -4, 60, { slip: 2 }); p.at("struct.compact.container", 31, 4, 0, { slip: 2.4 }); p.at("struct.common.pallet", 27, 9, 0, { slip: 2.4 }); p.at("campfire", 14, 25, 0, { slip: 2.4 }); p.at("engine_rust", -12, 26, 40, { slip: 3 }); p.at("sign_service", 4.6, -17, 180, { slip: 3 });
    for (const [x, y] of [[11, 10], [-6, 10], [23, 10]]) p.at("struct.compact.lamp", x, y, 0, { slip: 2.4, must: false }); p.tree(32, 24); p.tree(-28, 24);
    finish(p, [W("fitter", ["rover_jacked", "tyres", "workbench"], "service"), W("rigger", ["pump", "fueltank", "solarroof"], "service"), W("grower", ["crop_fibre", "harvest", "crop_fibre"], "service"), W("courier", ["rover", "campfire", "pump"], "watch")], 4, [["node.silica", 28, 28]]);
    p.nodes.forEach((n) => (n.grade = 2)); p.some(p.land.bush, 6, 0, 8, 20, 36); p.some("struct.wild.stones", 2, 0, 8, 26, 36); return p;
  },
  "checkpoint-08": (g, f) => {                            // Inspection Lane: a clear lane through while others are looked at
    const p = new Place(g, { f, land: "gold" });
    p.yard(0, 8, 64, 46);
    p.lane(5, [[0, 0], [0, 12], [8, 19], [18, 14], [18, 2], [8, -3], [0, -3]], true);
    p.at("scanner", 0, 3.5, 0, { road: -99, gap: 0.1, slip: 0 });
    p.at("cabin_c", -13, -4, 90, { slip: 2 }); p.at("awning_c", 27, -1, 0, { slip: 2.4 }); p.at("struct.compact.truck", 26, 8, 0, { slip: 2 }); p.at("watchtower", -14, 14, 160, { slip: 2.4 }); p.at("battery", -22, 5, 90, { slip: 2.4 });
    p.at("struct.compact.container", -9, 24, 90, { slip: 2.4 }); p.at("struct.compact.container_pale", -2, 27, 80, { slip: 2.4 }); p.at("struct.common.pallet", 4, 26, 0, { slip: 2.4 }); p.row("gabion", 6, -12, 18, -12, 4.1); p.row("gabion", -20, -12, -8, -12, 4.1); p.at("gabion_high", 9, 13.4, 90, { slip: 1.6 });
    p.at("struct.compact.flagpole", -5.5, 9, 0, { slip: 2 }); p.at("dugout", 25, 24, 215, { slip: 2.4 }); p.at("rover", -25, -4, 40, { slip: 2.4 }); for (const [x, y] of [[-5, -5], [13, -1], [-5, 18]]) p.at("struct.compact.lamp", x, y, 0, { slip: 2.4, must: false });
    p.walks(); p.guard("npc.compact.gunner", p.all("watchtower")[0]); p.guard("npc.compact.guard", [-5, 6, 200]);
    p.crew([W("planner", ["awning_c", "truck", "pallet"], "signal"), W("marshal", ["scanner", "cabin_c", "container"], "signal", "watch")], 5); p.node("node.silica", -26, 24, 2); p.keepWalks();
    p.tree(-26, -6); p.some(p.land.bush, 7, 0, 8, 18, 34); p.some("struct.wild.stones", 3, 0, 8, 24, 34); return p;
  },
  "mine-10": (g, f) => {                                  // Lake Drift: the belt goes over the trucks' heads
    const p = new Place(g, { f, land: "gold" });
    p.yard(0, 10, 58, 44); p.yard(-12, 37, 24, 9, 4.5);
    p.lane(5, [[0, 0], [2, 8], [12, 12], [20, 6], [16, -5], [4, -6]], true);
    p.at("drift_mine", -12, 23, 180, { slip: 1.6 }); p.at("orebin", 12, 25, 180, { slip: 2 }); p.at("belt", 1.5, 27, 90, { slip: 4 }); p.at("tailings", 24, 20, 90, { slip: 3 }); p.at("tailings", 24, 29, 0, { slip: 3, must: false });
    p.at("workbench", -15, 6, 70, { slip: 2.4 }); p.at(`cabin_${f}`, -23, 0, 90, { slip: 2.4 }); p.at("battery", -10, -6, 0, { slip: 2.4 }); p.at("cores", -4, 9, 200, { slip: 2.4 }); p.at("struct.compact.truck", 9, 4, 80, { slip: 2.4 }); p.at("struct.compact.container", 25, -4, 0, { slip: 2.4 }); p.at("struct.common.crates", 22, 11, 0, { slip: 2.4 });
    p.at("outcrop", -26, 24, 60, { slip: 3, must: false }); p.at("outcrop_basalt", 0, 33, 10, { slip: 3, must: false }); p.at("sign_mine", 4.6, -18, 180, { slip: 3 }); p.at("tripod", -20, 13, 0, { slip: 2.4 });
    for (const [x, y] of [[-3, 14], [8, 17], [-7, 0]]) p.at("struct.compact.lamp", x, y, 0, { slip: 2.4, must: false });
    finish(p, [W("quarryman", ["drift_mine", "tailings"], "service"), W("orehand", ["tailings", "orebin", "crates"], "load", "deliver"), W("belttech", ["belt", "workbench", "battery"], "service"), W("surveyor", ["cores", "tripod"], "service"), W("loader", ["container", "truck"], "load", "deliver")], 5, [["node.ore.copper", -22, 14], ["node.ore.iron", 26, 12]]);
    p.nodes.forEach((n) => (n.grade = 2)); p.some(p.land.bush, 6, 0, 8, 16, 34); p.some("struct.wild.stones", 4, 0, 10, 22, 34); p.tree(-28, 8); return p;
  },
  "wreck-34": (g, f) => {                                 // The Lost Transport: a sheared tail catches the last light
    const p = new Place(g, { f, land: "gold" });
    p.yard(0, 13, 46, 44);
    p.lane(2.5, [[0, 0], [9, 5], [13, 14], [10, 25], [2, 30]]);
    p.at("lander", -2, 15, 70, { slip: 2.4 }); p.at("tail", 16, 29, 200, { slip: 2.4 }); p.at("wing", -5, 27, 20, { slip: 3 }); p.at("engine", 17, 8, 120, { slip: 2.4 }); p.at("scatter", 13, 1, 0, { slip: 2.4 }); p.at("scatter", 4, 6, 60, { slip: 2.4 });
    p.at("tripod", -6, 6, 0, { slip: 2 }); p.at("graves", -19, 8, 90, { slip: 2.4 }); p.at("campfire", -14, 0, 0, { slip: 2.4 }); p.at("struct.common.crates", 17, 20, 20, { slip: 2.4 }); p.at("outcrop", 0, 34, 0, { slip: 2.4 }); p.at("cairn", 4, -7, 0, { slip: 2 });
    finish(p, [W("breaker", ["lander", "engine", "tripod"], "service"), W("sorter", ["scatter", "crates", "scatter"], "load", "deliver"), W("ranger", ["campfire", "graves"], "watch")], 3, [["node.wreck", -19, 16], ["node.wreck", 19, 14]]);
    p.nodes.forEach((n) => (n.grade = 3)); for (const [x, y] of [[-20, 32], [20, -2], [-8, 33]]) p.tree(x, y); p.some(p.land.bush, 6, 0, 13, 8, 24, { gap: 0.3 }); p.some("struct.wild.stones", 4, 0, 13, 18, 26); return p;
  },
  "habitat-12": (g, f) => {                               // Herd Basin: hoofprints lead to the sheltered pool
    const p = new Place(g, { f, land: "gold", flip: -1 });
    p.yard(0, 0, 20, 18); p.pool(-3, 30, 17, 11);
    p.at("hide", 6, 6, -10, { slip: 2.4 }); for (const [x, y, a] of [[14, 38, 60], [16, 32, 90], [13, 21, 130], [-17, 20, 220], [-20, 36, 300]]) p.at("reeds", x, y, a, { slip: 3.2 });
    p.at("salt", 20, 26, 0, { slip: 4 }); p.at("log_hollow", -24, 16, 40, { slip: 4 }); p.at("menhir", -9, -8, 30, { slip: 3 }); for (const [x, y] of [[26, 38], [31, 32], [28, 44], [-30, 28], [-33, 22], [34, 26]]) p.tree(x, y, { slip: 3.2 });
    p.herd = [[-8, 46], [6, 47], [22, 33], [-26, 40]];
    p.walks(); p.crew([W("ranger", ["hide", "menhir"], "watch")], 1); p.graze(); p.node("node.resin", 24, 12, 2); p.keepWalks();
    p.some("struct.wild.stones", 5, 0, 24, 18, 40); p.some(p.land.bush, 12, 0, 22, 14, 38, { gap: 0.4 }); return p;
  },
  // ==== where no arrangement fits ===========================================================================
  "checkpoint-10": (g, f) => {                            // a narrow shelf between the road and a gorge: a post that only looks
    const p = new Place(g, { f, land: "gold", flip: -1 });
    p.yard(5, 8, 30, 24); p.yard(-7.1, 20.7, 5, 5);     // and level ground where the tower's stairs begin
    p.at("boom", 0, 5.5, 0, { road: -99, gap: 0.1, slip: 0 }); p.at(`cabin_${f}`, 11, 13, 180, { slip: 3 }); p.at("watchtower", -4, 14, 180, { slip: 3 }); p.at("battery", 16, 5, -90, { slip: 3 });
    p.at("gabion", 8, 3, 0, { slip: 2.4 }); p.at("campfire", 5, 11, 0, { slip: 2.4 }); p.at("struct.common.crates", 7, 16, 0, { slip: 2.4 }); p.at("hide", 0, 17, 0, { slip: 3, must: false }); p.at("struct.compact.lamp", 3, 5, 0, { slip: 2.4 });
    p.walks(); p.guard(`npc.${{ c: "compact", l: "league", a: "assembly" }[f]}.gunner`, p.all("watchtower")[0]); p.guard(`npc.${{ c: "compact", l: "league", a: "assembly" }[f]}.guard`, [-3, 2, 180]);
    p.crew([W("marshal", ["cabin", "campfire", "crates"], "signal", "watch")], 3); p.node("node.silica", -8, 9, 4); p.keepWalks();
    p.some(p.land.bush, 6, 5, 8, 14, 30); p.some("struct.wild.stones", 2, 5, 8, 12, 22); return p;
  },
  "bunker-24": (g, f) => {                                // on the brink of a gorge: raiders watch the far side from here
    const p = new Place(g, { f, land: "gold" });
    p.yard(-3, 1, 27, 21);
    p.at("dugout", -9, 5, 160, { slip: 3 }); p.at("watchtower", 4, 6, 180, { slip: 3 }); p.at("gabion", -1, 8, 0, { slip: 2.4 }); p.at("gabion", 5, -1, 60, { slip: 2.4 }); p.at("campfire", -2, 3, 0, { slip: 2.4 });
    p.at("struct.common.crates", -11, -3, 0, { slip: 2.4 }); p.at("stores", -6, -5, 40, { slip: 2.4 }); p.at("cairn", 2, -6, 0, { slip: 2.4, must: false });
    p.walks(); p.guard("npc.raider.gunner", p.all("watchtower")[0]); p.guard("npc.raider.gunner", p.all("dugout")[0]); p.guard("npc.raider.guard", [1, -4, 180]);
    p.node("node.crystal", -10, -7, 4); p.keepWalks(); p.some(p.land.bush, 6, -8, -2, 10, 24); p.some("struct.wild.stones", 2, -9, -3, 10, 20); return p;
  },
};
