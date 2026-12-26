#!/usr/bin/env node
/**
 * Verify art/ assets against the manifest and the project budgets.
 *
 * For every asset in art/manifest.json:
 *   1. the file exists and parses as glTF 2.0 binary (Three.js GLTFLoader)
 *   2. the triangle count matches the manifest's `tris` exactly
 *   3. the triangle count is within the id-class budget
 *        char.* <= 1500, ship.* <= 2000, prop.* <= 500
 *        (see BUDGETS below for the current table; tool.* is a hand tool)
 *   3b. every embedded image is <= TEXTURE_MAX px a side, a body glb
 *       (char.* / npc.*) <= BODY_BYTES
 *   4. the node-name contract holds:
 *        char.player -> eye, head, torso, arm.l, arm.r, leg.l, leg.r
 *                       (eye and head must be siblings: the client hides
 *                        head for the local player, so eye must not be
 *                        under it)
 *
 * Exit code 0 = all green, 1 = any failure.
 *
 * Usage: node tools/verify.mjs   (from art/, three.js installed)
 */
import { readFileSync, existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "sharp";
import { Box3, Vector3 } from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { Texture } from "three";

const artDir = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const manifest = JSON.parse(readFileSync(path.join(artDir, "manifest.json"), "utf8"));

// Triangle budgets, per id class.
//
// These were raised when the models stopped being generated box stacks. The
// old numbers (char 1500, ship 2000, prop 500) were set for a browser client
// delivered over the network, and that client is retired -- ROADMAP Phase 3.5
// drops browser delivery for a packaged native desktop build. A real CC0
// character lands around 2-5k triangles and there is no reason left to
// decimate it to 1500.
//
// They are still ENFORCED, and deliberately: the failure mode this guards is a
// 50k-tri pack model landing unnoticed because nothing counted it. Raising a
// budget is a decision; drifting past one is an accident.
// Phase 9 kit pieces carry `cell` ([w, d] in 4 m module-grid cells) and
// `height` in the manifest. The verify gate holds every such GLB inside its
// declared cells (+0.45 m skirt margin) and under its height: a piece that
// leaks past its cell WILL interpenetrate its neighbour when tiled, which is
// the exact clipping this kit exists to end.
const CELL = 4.0;
const CELL_MARGIN = 0.45;

const BUDGETS = [
  [/^freight\..*\.load$/, 700],                            // the same, up to 96 at once on a truck's bed
  [/^freight\./, 9000],                                    // a case of the supply war (docs/visual/ITEM_SET.md)
  [/^char\.player(\.f)?$/, 15000],
  [/^char\./, 9000],
  [/^npc\./, 9000],
  [/^ship\.shuttle(\.|$)/, 40000], // walked through and ridden in first person
  [/^ship\.scout(\.|$)/, 40000],   // flown in first person
  [/^ship\.lift\..*\.lod1$/, 10000],
  [/^ship\.lift\./, 40000],         // 36 by 44 m, its hold walked through; the measures are in freighters.mjs
  [/^ship\.carrier\..*\.lod1$/, 15000],
  [/^ship\.carrier\./, 60000],      // 28 by 176 m, the largest thing that moves; the same tool
  [/^ship\./, 15000],
  [/^vehicle\./, 40000], // baked from an HD source: 26k body, four 2.6k wheels, sat in
  [/^weapon\.sidearm$/, 14000], // baked from an HD source; held 40 cm from the eye
  [/^weapon\./, 22000], // tools/bpy/guns.py: held at the eye; the DMR with its own scope is the heaviest
  [/^att\./, 7500],     // weapon attachments (tools/bpy/attachments.py): held at arm's length, the scope the heaviest
  // The neutral item set, built from tools/bpy/parts.py (docs/visual/ITEM_SET.md).
  [/^tool\./, 12000],   // held at the eye
  [/^gadget\./, 8000],
  [/^(mat|comp|ammo|mod|consumable|charm)\./, 5000], // seen as an icon and on the bench tray
  [/^prop\.component\./, 5000],
  [/^struct\.(tidemark|cinderbank|ilex)\.(station|home)$/, 13000],
  [/^struct\.ilex\.(capitol|tower)$/, 3500], // one capitol, and a skyline of round decks
  [/^struct\.lift\./, 13000], // a shaft one looks into, its hatch and its platform (docs/HANGARS.md)
  [/^struct\.wild\..*\.lod1$/, 7500], // the kit of the frontier's small places
  [/^struct\.wild\./, 14000],
  [/^struct\.field\.kiosk$/, 3000], // stood at and read from 1.5 m
  [/^struct\.orbital\./, 13000], // largest module is the 12,160-triangle hull skin
  // The frontier's kits (docs/FRONTIER.md "The building kit"); tools/solids.mjs holds small props to
  // 3,000 and a lod1 to a quarter. Landmarks are named, one line for each faction.
  [/^struct\.(compact|league|assembly|common)\..*\.lod1$/, 7500],
  [/^struct\.compact\.(gate|market|lock|citadel|hall|desal|coldstore|coldhall|rescuehall|bargeshed|boathouse|loom|quay_hall)$/, 30000],
  [/^struct\.assembly\.(observatory|bridge|bridge_tall|seedvault|calyx|weir|turbines|market)$/, 30000],
  [/^struct\.league\.(foundry|lift|viaduct|mill)$/, 30000],
  [/^struct\.(compact|league|assembly|common)\./, 14000],
  // The frontier's nature (tools/bpy/frontier_flora.py): the sum of the lods; NATURE below holds each to its own.
  [/^flora\.canopy$/, 5508],
  [/^flora\./, 3100],
  [/^veg\./, 160],
  [/^struct\.haven\./, 25000], // Haven Port as shipped (#282, #329): the market 24,756, the apron 14,712
  [/^struct\.mast\./, 3500], // GDD: the dish alone is 3.3k
  [/^struct\.home\..*\.lod1$/, 7500],     // a home station's pier and annex: one of each at a station
  [/^struct\.home\.\w+_pier$/, 95000], [/^struct\.home\.\w+_annex$/, 120000],
  [/^struct\.home\./, 14000],
  [/^struct\./, 1500],
  [/^prop\.dock$/, 3000], // the 6 m dock pad + gantry (Phase 24), composed of MegaKit pieces
  // Phase 25 wave 2, decided per id (the camp props from the kits): the
  // Essentials dish alone is 3.3k (as struct.mast.*); three MegaKit drums are
  // 1506; the generator's housing + fan + drum is 1140 (headroom for a lamp).
  [/^prop\.dish$/, 3500],
  [/^prop\.barrels$/, 1600],
  [/^prop\.generator$/, 1600],
  // tools/bpy/machines.py: placed stations, 1 to 2 m, that a player stands at
  // and works on, and the bag one kneels at; five of a character's at most.
  [/^prop\.(bench|forge|chest|smelter|fabricator|assembler|chemplant|bag)$/, 10000],
  [/^prop\./, 1000],
  [/^undersuit@/, 12000], // the worn garment: a second skin made from the body's own mesh
  [/^undersuit\./, 3000], // folded in a pile
  [/^armor\./, 9000],  // layered plates, straps, fasteners; textures are shared, so a piece is geometry alone (~300 KB)
  [/^pack\./, 5000],
  [/^mob\./, 20000],
  [/^melee\./, 12000], // held at the eye
  [/^throw\./, 5000],  // thrown charges
  [/^potion\./, 5000],
  [/^hair\./, 9000],   // one equipped style per body
];

// Node-name contracts: the client mounts things by these names, so a rename
// in a generator is a silent runtime break. `eyeHeadSiblings` additionally
// asserts eye is not under head — hiding head for a local body must not hide
// the camera.
// Clip contracts. An asset whose manifest row says `rig: "animated"` must
// carry these, and every track in them must land on a node that exists --
// retargeting animation from another model is a rename away from producing
// clips that animate nothing, and a body that slides instead of walking looks
// exactly like a body that was never animated.
const CLIP_CONTRACTS = {
  // Gaits for every body, armed gaits, death, and the first-person set the
  // client plays on a second instance under the camera (ViewModel).
  animated: ["idle", "walk", "sprint", "die",
    "idle_armed", "walk_armed", "sprint_armed",
    "sit", "sit_drive", "sit_armed",
    "fp_idle", "fp_walk", "fp_sprint", "fp_ads", "fp_lower", "fp_unarmed", "fp_fire", "fp_reload",
    // Phase 31 downed (arms pass 4): prone breathing, the army crawl, getting up.
    "downed_idle", "crawl", "revive"],
  // A pack creature on its own skeleton (mobs/mobs.json). Only idle is
  // guaranteed: a few ship nothing else, and the client falls back
  // sprint -> walk -> idle and fells a body with no die clip itself.
  creature: ["idle"],
};

// First-person contact holds (human.py solve_hold / solve_melee, Phase 27):
// the client puts each on its weapon's socket (HandIk). The player bodies
// carry them: guns both hands, one-handers the right, two-handers both.
const HOLDS = ["hold.rifle.r", "hold.rifle.l", "hold.pistol.r", "hold.pistol.l",
  "hold.melee.r", "hold.melee2h.r", "hold.melee2h.l"];

// Arm twist bones (tools/bpy/twist.py; client ArmTwist.cs drives them):
// every humanoid body carries them, and every piece skinned to it (armor,
// hair) carries the body's exact joint list, in order (a worn piece's
// skeleton repeats the body's IK by bone index).
const TWIST = ["lowerarm_twist_01_r", "lowerarm_twist_02_r", "lowerarm_twist_03_r", "upperarm_twist_01_r",
  "lowerarm_twist_01_l", "lowerarm_twist_02_l", "lowerarm_twist_03_l", "upperarm_twist_01_l"];
const bodyJoints = {};   // body id -> its glb's joint names, in order
function jointNames(json) {
  const skin = (json.skins ?? [])[0];
  return skin ? skin.joints.map((i) => json.nodes[i].name) : null;
}

// Weapon attachment sockets (Phase 32, tools/gun_holds.py SOCKETS).
const SOCKETS = ["socket.optic", "socket.muzzle", "socket.mag"];
const LONG_SOCKETS = [...SOCKETS, "socket.under"];

// docs/SHUTTLE.md "The model": what the client hides, lights and moves.
const SHUTTLE = {
  nodes: ["case.0", "case.1", "case.2", "case.3", "case.4", "case.5", "engine.0", "engine.1", "engine.2", "engine.3",
    "nacelle.l", "nacelle.r", "ramp", "lip", "gear.l", "gear.r",
    ...[0, 1].flatMap((n) => ["yoke", "grip", "fore", "screen", "hud"].map((part) => `${part}.${n}`))],
  clips: ["ramp", "gear"],
  // The crew's eyes, in the GLB's frame: 0 the pilot, 1 the copilot.
  eyes: [[-0.85, 2.65, -4.3], [0.85, 2.65, -4.3]],
};
const FACTION_SHUTTLE = { ...SHUTTLE, nodes: [...SHUTTLE.nodes, "mark.faction"] };
// docs/SCOUT.md "The model".
const SCOUT = {
  nodes: ["seat.pilot", "stick", "grip.0", "throttle", "fore.0", "screen.0", "hud.0", "engine.0", "engine.1", "lift.0", "lift.1", "lift.2",
    "canopy", "ladder", "ladder.low", "gear.n", "gear.l", "gear.r",
    "door.n.0", "door.n.1", "door.l.0", "door.l.1", "door.r.0", "door.r.1"],
  clips: ["canopy", "gear"],
  // In the GLB's frame: the eye, and where from it each thing is (right, up, back), within a centimetre.
  eye: [0, 2.15, -0.85],
  places: { "seat.pilot": [0, 0, 0], "grip.0": [0, -0.52, -0.42], "fore.0": [-0.34, -0.52, -0.36], "screen.0": [0, -0.42, -0.75], "hud.0": [0, 0, -0.8] },
  parents: { "grip.0": "stick", "fore.0": "throttle" },
  box: [[-3.81, -0.01, -4.55], [3.81, 3.01, 4.51]],
};
const NODE_CONTRACTS = {
  // The MakeHuman body (tools/bpy/human.py): game-engine bone names, both
  // hand mounts (grip in the right, barrel toward the left).
  "char.player": {
    nodes: ["eye", "head", "arms", "chest", "torso", "legs", "hand.r", "hand.l", "upperarm_r", "lowerarm_r", "hand_r", "spine_03", ...TWIST, ...HOLDS],
    eyeHeadSiblings: true,
    legsCut: true,
    chestCut: true,
  },
  "npc.shopkeeper": {
    nodes: ["eye", "head", "arms", "chest", "torso", "legs", "hand.r", "hand.l", "upperarm_r", "lowerarm_r", "hand_r", "spine_03", ...TWIST],
    eyeHeadSiblings: true,
    legsCut: true,
    chestCut: true,
  },
  "char.player.f": {
    nodes: ["eye", "head", "arms", "chest", "torso", "legs", "hand.r", "hand.l", "upperarm_r", "lowerarm_r", "hand_r", "spine_03", ...TWIST, ...HOLDS],
    eyeHeadSiblings: true,
    legsCut: true,
    chestCut: true,
  },
  // Quaternius UBC bodies (human.py variants char.ubc, char.ubc.f): same rig names after their import.
  "char.ubc.f": {
    nodes: ["eye", "head", "arms", "chest", "torso", "legs", "hand.r", "hand.l", "upperarm_r", "lowerarm_r", "hand_r", "spine_03", ...TWIST, ...HOLDS],
    eyeHeadSiblings: true,
    legsCut: true,
    chestCut: true,
  },
  "char.ubc": {
    nodes: ["eye", "head", "arms", "chest", "torso", "legs", "hand.r", "hand.l", "upperarm_r", "lowerarm_r", "hand_r", "spine_03", ...TWIST, ...HOLDS],
    eyeHeadSiblings: true,
    legsCut: true,
    chestCut: true,
  },
  "npc.dispatcher": {
    nodes: ["eye", "head", "arms", "chest", "torso", "legs", "hand.r", "hand.l", "upperarm_r", "lowerarm_r", "hand_r", "spine_03", ...TWIST],
    eyeHeadSiblings: true,
    legsCut: true,
    chestCut: true,
  },
  // The hostiles carry the same layout on purpose: the client's nametag,
  // health-bar and animation code walks these names and does not care which
  // archetype it is looking at.
  "npc.grunt": {
    nodes: ["eye", "head", "arms", "chest", "torso", "legs", "hand.r", "hand.l", "upperarm_r", "lowerarm_r", "hand_r", "spine_03", ...TWIST],
    eyeHeadSiblings: true,
    legsCut: true,
    chestCut: true,
  },
  "npc.gunner": {
    nodes: ["eye", "head", "arms", "chest", "torso", "legs", "hand.r", "hand.l", "upperarm_r", "lowerarm_r", "hand_r", "spine_03", ...TWIST],
    eyeHeadSiblings: true,
    legsCut: true,
    chestCut: true,
  },
  "ship.shuttle": SHUTTLE,
  "ship.shuttle.switchback": FACTION_SHUTTLE,
  "ship.shuttle.rivet": FACTION_SHUTTLE,
  "ship.shuttle.lumen": FACTION_SHUTTLE,
  "ship.scout": SCOUT,
  "ship.scout.switchback": SCOUT,
  "ship.scout.rivet": SCOUT,
  "ship.scout.lumen": SCOUT,
  "vehicle.rover.v2": { nodes: ["cockpit", "seat.driver", "seat.passenger.0", "wheel.fl", "wheel.fr", "wheel.rl", "wheel.rr"] },
  "vehicle.truck.neutral.v1": { nodes: ["load", "cockpit", "seat.driver", "seat.passenger.0", "wheel.fl", "wheel.fr", "wheel.ml", "wheel.mr", "wheel.rl", "wheel.rr"] },
  // Phase 32: every gun carries its attachment sockets (long guns an under
  // rail too); the client parents att.* on them by name.
  "weapon.pulse": { nodes: ["grip", "muzzle", "fore", "sight", "front", "irons", "magazine", ...LONG_SOCKETS] },
  "weapon.smg": { nodes: ["grip", "muzzle", "fore", "sight", "front", "irons", "magazine", ...LONG_SOCKETS] },
  "weapon.dmr": { nodes: ["grip", "muzzle", "fore", "sight", "front", "irons", "magazine", ...LONG_SOCKETS] },
  "weapon.sidearm": { nodes: ["grip", "muzzle", "fore", "sight", "front", "pulserSlide", "pulserCell", "mag", ...SOCKETS] },
  "weapon.pulse.dune": { nodes: ["grip", "muzzle", "fore", "sight", "front", "irons", "magazine", ...LONG_SOCKETS] },
  "weapon.smg.frost": { nodes: ["grip", "muzzle", "fore", "sight", "front", "irons", "magazine", ...LONG_SOCKETS] },
  // Attachments (Phase 32): optics carry their sight line, muzzle devices
  // their new tip, the laser its emitter.
  "att.optic.reflex": { nodes: ["sight", "front"] },
  "att.optic.scope4": { nodes: ["sight", "front"] },
  "att.muzzle.suppressor": { nodes: ["muzzle"] },
  "att.muzzle.comp": { nodes: ["muzzle"] },
  "att.under.laser": { nodes: ["beam"] },
  // Phase 12 hand tools ride the weapon mount path: the client lines `grip`
  // up with hand.r and the channel effect starts at `muzzle`.
  // Hand weapons: `grip` in the fist, `muzzle` the tip (the client aims the
  // blade along it), `fore` the second hand of a two-hander.
  "melee.dagger": { nodes: ["grip", "muzzle"] },
  "melee.sword": { nodes: ["grip", "muzzle"] },
  "melee.axe": { nodes: ["grip", "muzzle"] },
  "melee.greatsword": { nodes: ["grip", "muzzle", "fore"] },
  "melee.greataxe": { nodes: ["grip", "muzzle", "fore"] },
  "melee.hammer": { nodes: ["grip", "muzzle", "fore"] },
  // A drill's `bit` is what the client spins.
  "tool.drill": { nodes: ["grip", "muzzle", "bit"] },
  "tool.drill.mk2": { nodes: ["grip", "muzzle", "bit"] },
  "tool.drill.crude": { nodes: ["grip", "muzzle", "bit"] },
  "tool.cutter": { nodes: ["grip", "muzzle"] },
  "tool.breach": { nodes: ["grip", "muzzle"] },
  "prop.prybar": { nodes: ["grip", "fore"] },
  "prop.target": { nodes: ["plate"] },
  // The dock's site ghost fills in by thirds, in this order (Entities.cs).
  "prop.dock": { nodes: ["pad", "gantry", "beacon"], topLevel: true },
};

// Bounds contracts (Phase 22): the gatherable nodes and the crafting
// stations. The client and server aim at fixed heights over their base
// (Interact.cs / cmd.go aimHeight: a node at 0.6 m, a bench or forge at
// 0.9 m), so each must stand on y=0 and stay inside its envelope: a node
// a metre of rock (the client draws a depleted one at 0.6 scale), a
// station inside its footprint and under the wrecks' skyline.
const NODE_BOUNDS = { minTop: 0.9, maxTop: 1.05, halfX: 0.8, halfZ: 0.8 };
const STATION_BOUNDS = { minTop: 0.9, maxTop: 1.6, halfX: 1.1, halfZ: 0.7 };
// The dock (Phase 24): the whole prop inside 6 x 6 m and under 2.5 m, and its
// `pad` node filling the collider box (sim/props.go PropBoxes, Boot.cs):
// x/z ±3, y 0..0.25, so what you stand on is what you see.
const DOCK_BOUNDS = { minTop: 2.0, maxTop: 2.5, halfX: 3.0, halfZ: 3.0, pad: { node: "pad", halfX: 3.0, halfZ: 3.0, top: 0.25 } };
const BOUNDS_CONTRACTS = {
  "prop.dock": DOCK_BOUNDS,
  "prop.node.ore.iron": NODE_BOUNDS,
  "prop.node.ore.copper": NODE_BOUNDS,
  "prop.node.crystal": NODE_BOUNDS,
  "prop.wreck": { minTop: 0.9, maxTop: 1, halfX: 1.24, halfZ: 0.62 },
  "prop.bench": STATION_BOUNDS,
  "prop.forge": STATION_BOUNDS,
  "prop.smelter": STATION_BOUNDS,
  "prop.fabricator": STATION_BOUNDS,
  "prop.assembler": STATION_BOUNDS,
  "prop.chemplant": STATION_BOUNDS,
};

// Optional id argument: verify one asset. Lets an asset be verified while its
// siblings do not exist yet, so a generator task is not gated on the rest of
// its wave.
const onlyId = process.argv[2] ?? null;

// The trees and rocks of the frontier (docs/FRONTIER.md): drawn by the hundred thousand, so one mesh a
// level of detail, few triangles and at most two materials. r and h are the solid the server walks
// round (server/data/frontier/flora.json): the trunk at breast height, or the ball a rock fills.
const NATURE = {
  "flora.pine": { r: 0.28, h: 14 }, "flora.spruce.snow": { r: 0.28, h: 12 }, "flora.broadleaf": { r: 0.4, h: 11 },
  "flora.canopy": { r: 1.1, h: 26 }, "flora.palmfern": { r: 0.22, h: 7 }, "flora.mangrove": { r: 0.5, h: 8 },
  "flora.acacia": { r: 0.25, h: 6 }, "flora.deadwood": { r: 0.25, h: 5 }, "flora.column": { r: 0.35, h: 4.5 },
  "flora.fin": { r: 1.3, h: 7 }, "flora.shard": { r: 0.7, h: 4 },
  "flora.boulder": { ball: 0.5 }, "flora.redrock": { ball: 0.5 }, "flora.mossrock": { ball: 0.5 },
};

function natureProblems(asset, gltf) {
  const out = [], json = gltf.parser.json, veg = asset.id.startsWith("veg.");
  const want = veg ? ["lod0"] : ["lod0", "lod1", "lod2"];
  const names = json.scenes[json.scene ?? 0].nodes.map((i) => json.nodes[i].name);
  if (JSON.stringify(names) !== JSON.stringify(want)) return [`nodes ${JSON.stringify(names)}, want ${JSON.stringify(want)}`];
  const most = veg ? [160] : [asset.id === "flora.canopy" ? 5000 : 2500, 500, 100];
  gltf.scene.children.forEach((node, k) => {
    const tris = countTriangles(node);
    if (tris !== asset.lods?.[k]) out.push(`manifest lods[${k}] ${asset.lods?.[k]} != counted ${tris}`);
    if (tris > most[k]) out.push(`lod${k} has ${tris} triangles, more than ${most[k]}`);
    const kinds = json.meshes[json.nodes[json.scenes[json.scene ?? 0].nodes[k]].mesh].primitives.length;
    if (kinds > (veg ? 1 : 2)) out.push(`lod${k} has ${kinds} materials`);
  });
  const box = new Box3().setFromObject(gltf.scene.children[0]);
  if (box.min.y > 0.02) out.push(`floats: its lowest point is ${box.min.y.toFixed(2)}`);
  if (veg) return out;
  const size = NATURE[asset.id];
  if (!size) return [...out, "no measures in NATURE"];
  if (size.h && Math.abs(box.max.y - size.h) > 0.03 * size.h) out.push(`${box.max.y.toFixed(2)} m high, want ${size.h}`);
  if (size.ball) {                         // the rock covers the ball, and does not stand far out of it
    const p = new Vector3();
    gltf.scene.children[0].traverse((o) => {
      const at = o.geometry?.attributes.position;
      for (let i = 0; at && i < at.count; i++) {
        const d = p.fromBufferAttribute(at, i).setY(p.y - size.ball / 2).length();
        if (d < size.ball * 0.96 || d > size.ball * 1.36) { out.push(`a point ${d.toFixed(3)} m from the middle of its ball`); return; }
      }
    });
  }
  return out;
}

function budgetFor(id) {
  for (const [re, n] of BUDGETS) if (re.test(id)) return n;
  return null;
}

function countTriangles(object) {
  let n = 0;
  object.traverse((o) => {
    if (!o.isMesh) return;
    const g = o.geometry;
    n += g.index ? g.index.count / 3 : g.attributes.position.count / 3;
  });
  return n;
}

function findByName(root, name) {
  const out = [];
  root.traverse((o) => { if (o.name === name) out.push(o); });
  return out;
}

// The client's CharacterAnim.OneShot: these play once and hold; every other clip loops.
const oneShot = (name) => name === "die" || name === "revive" || /^(fp_fire|fp_reload|hit|jump|land|roll|climb|act_|emote_yes|emote_no|attack|fp_attack)/.test(name);

function clipMotionProblems(animations) {
  const out = [];
  for (const clip of animations) {
    const loop = !oneShot(clip.name);
    for (const t of clip.tracks) {
      const v = t.values, w = t.getValueSize(), n = v.length / w;
      if (n < 2) continue;
      const quat = t.name.endsWith(".quaternion");
      if (!loop) continue;
      const first = Array.from(v.slice(0, w)), last = Array.from(v.slice((n - 1) * w));
      const off = quat
        ? 1 - Math.abs(first.reduce((s, x, j) => s + x * last[j], 0))
        : Math.max(...first.map((x, j) => Math.abs(x - last[j])));
      if (off > (quat ? 1e-5 : 1e-3)) out.push(`loop "${clip.name}" ends off its start on ${t.name}`);
      if (t.name.startsWith("Root.") && !t.name.endsWith(".scale")) {
        for (let i = 1; i < n; i++) {
          const moved = Array.from(v.slice(i * w, (i + 1) * w)).some((x, j) => Math.abs(x - first[j]) > 1e-4);
          if (moved) { out.push(`loop "${clip.name}" moves Root (${t.name}): the server moves the body`); break; }
        }
      }
    }
  }
  return out;
}

// A byte COLOR_0 must say normalized (glTF 2.0). Without it Godot reads
// 0..255 as floats and the mesh renders pure white -- the kit did, C106.
// three.js normalises on its own, so this reads the raw accessor JSON.
function rawColorProblems(file) {
  const buf = readFileSync(path.join(artDir, file));
  const jsonLen = buf.readUInt32LE(12);
  const g = JSON.parse(buf.toString("utf8", 20, 20 + jsonLen));
  const out = [];
  for (const mesh of g.meshes ?? []) {
    for (const prim of mesh.primitives ?? []) {
      const idx = prim.attributes?.COLOR_0;
      if (idx === undefined) continue;
      const a = g.accessors[idx];
      if ((a.componentType === 5121 || a.componentType === 5123) && !a.normalized)
        out.push(`COLOR_0 is ${a.componentType === 5121 ? "u8" : "u16"} but not normalized (renders white)`);
    }
  }
  return out;
}

function hairProblems(gltf) {
  const out = [];
  const json = gltf.parser.json;
  if ((json.meshes ?? []).length !== 1 || json.meshes[0].name !== "hair")
    out.push(`hair: want one mesh named "hair", got ${JSON.stringify((json.meshes ?? []).map((m) => m.name))}`);
  for (const m of json.meshes ?? [])
    for (const p of m.primitives)
      if (json.materials?.[p.material]?.name !== "hair") out.push(`hair: primitive in material "${json.materials?.[p.material]?.name}", want "hair"`);
  let skinned = 0;
  gltf.scene.traverse((o) => {
    if (!o.isSkinnedMesh) return;
    skinned++;
    const idx = o.geometry.attributes.skinIndex, w = o.geometry.attributes.skinWeight;
    const bones = o.skeleton.bones;
    const off = new Set();
    for (let i = 0; i < idx.count; i++)
      for (let k = 0; k < 4; k++)
        if (w.getComponent(i, k) > 1e-3 && bones[idx.getComponent(i, k)].name !== "head") off.add(bones[idx.getComponent(i, k)].name);
    if (off.size) out.push(`hair: weighted to ${[...off].join(", ")} (head only)`);
  });
  if (!skinned) out.push("hair: not skinned (must ride the head bone)");
  return out;
}

const loader = new GLTFLoader();
// Textures are not checked here, and decoding an image wants a browser
// (`self`, ImageBitmap): every texture loads as a blank one.
loader.register(() => ({ name: "stub-textures", loadTexture: () => Promise.resolve(new Texture()) }));
/** A surface the client draws one page on: one mesh, one surface, UV 0 to 1. */
function pageProblems(name, mesh) {
  if (!mesh?.isMesh) return [`${name}: want one mesh with one surface`];
  const uv = mesh.geometry.attributes.uv, box = [[1e9, -1e9], [1e9, -1e9]];
  for (let i = 0; i < uv.count; i++)
    for (const [k, v] of [uv.getX(i), uv.getY(i)].entries()) box[k] = [Math.min(box[k][0], v), Math.max(box[k][1], v)];
  return box.flat().some((v, i) => Math.abs(v - (i % 2)) > 1e-3) ? [`${name}: UV ${JSON.stringify(box)}, want 0 to 1`] : [];
}
// The scout: everything the pilot holds and reads stands where docs/SCOUT.md puts it, in all four makes.
function scoutProblems(scene, { eye, places, parents, box }) {
  scene.updateMatrixWorld(true);
  const at = (name) => findByName(scene, name.replace(".", ""))[0];
  const out = [...pageProblems("screen.0", at("screen.0")), ...pageProblems("hud.0", at("hud.0"))];
  for (const [name, off] of Object.entries(places)) {
    const p = at(name)?.getWorldPosition(new Vector3()).toArray();
    if (p && p.some((v, i) => Math.abs(v - eye[i] - off[i]) > 0.01)) out.push(`${name} at ${p.map((v) => v.toFixed(2))}, want ${eye.map((v, i) => (v + off[i]).toFixed(2))}`);
  }
  for (const [name, parent] of Object.entries(parents)) if (at(name) && at(name).parent !== at(parent)) out.push(`${name}: not on ${parent}`);
  const b = new Box3().setFromObject(scene);
  if (b.min.toArray().some((v, i) => v < box[0][i]) || b.max.toArray().some((v, i) => v > box[1][i]))
    out.push(`stands out of its box: ${b.min.toArray().map((v) => v.toFixed(2))} to ${b.max.toArray().map((v) => v.toFixed(2))}`);
  return out;
}
// The shuttle's cockpit: the client draws one page on `screen.n` and on
// `hud.n`, and puts the crew's right hand on `grip.n`, the left on `fore.n`.
// The hands must be within an arm's reach that leaves the elbow bent, and
// the pane straight ahead of the eye.
function cockpitProblems(scene, eyes) {
  const out = [];
  scene.updateMatrixWorld(true);
  // three.js drops the dots of a name.
  const at = (name) => findByName(scene, name.replace(".", ""))[0];
  const near = (what, got, lo, hi) => {
    if (!(got >= lo - 1e-4 && got <= hi + 1e-4)) out.push(`${what} ${got.toFixed(3)}, want ${lo} to ${hi}`);
  };
  for (const [n, eye] of eyes.entries()) {
    for (const name of [`screen.${n}`, `hud.${n}`]) out.push(...pageProblems(name, at(name)));
    for (const [name, side] of [[`grip.${n}`, 1], [`fore.${n}`, -1]]) {
      const node = at(name);
      if (!node) continue;
      if (node.parent !== at(`yoke.${n}`)) out.push(`${name}: not on yoke.${n}`);
      const p = node.getWorldPosition(new Vector3());
      near(`${name}: ahead of the eye`, eye[2] - p.z, 0.44, 0.48);
      near(`${name}: below the eye`, eye[1] - p.y, 0.28, 0.34);
      near(`${name}: to its side`, side * (p.x - eye[0]), 0.18, 0.21);
    }
    const pane = at(`hud.${n}`);
    if (pane) {
      const c = new Box3().setFromObject(pane).getCenter(new Vector3());
      near(`hud.${n}: ahead of the eye`, eye[2] - c.z, 0.85, 0.9);
      near(`hud.${n}: off the eye's line`, Math.hypot(c.x - eye[0], c.y - eye[1]), 0, 0.005);
    }
  }
  return out;
}

function loadGlb(file) {
  const buf = readFileSync(path.join(artDir, file));
  const ab = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);
  return new Promise((resolve, reject) => {
    loader.parse(ab, file, resolve, reject);
  });
}

// Texture budgets. Every embedded image is at most TEXTURE_MAX px on a side
// (the Colonist's baked face atlas is 2048; the UBC bodies' maps are scaled to
// 1024 at build), and a body glb (char.* / npc.*) stays under BODY_BYTES --
// the baked face and normal maps added ~0.4 MB to each Colonist (2.1 -> 2.6
// MB). Like the triangle budgets: raising one is a decision.
const TEXTURE_MAX = 2048;
const BODY_BYTES = 8 * 1024 * 1024;

/** [width, height] of a PNG or JPEG in a buffer, or null. */
function imageSize(b) {
  if (b.length > 24 && b.readUInt32BE(0) === 0x89504e47) return [b.readUInt32BE(16), b.readUInt32BE(20)];
  if (b.length > 4 && b[0] === 0xff && b[1] === 0xd8) {
    let i = 2;
    while (i + 9 < b.length) {
      if (b[i] !== 0xff) { i++; continue; }
      const m = b[i + 1];
      if (m >= 0xc0 && m <= 0xcf && m !== 0xc4 && m !== 0xc8 && m !== 0xcc)
        return [b.readUInt16BE(i + 7), b.readUInt16BE(i + 5)];
      i += 2 + b.readUInt16BE(i + 2);
    }
  }
  return null;
}

/** Problems with a glb's embedded images and size. */
function textureProblems(asset) {
  const buf = readFileSync(path.join(artDir, asset.file));
  const out = [];
  if (/^(char|npc)\./.test(asset.id) && buf.length > BODY_BYTES)
    out.push(`${(buf.length / 1048576).toFixed(1)} MB exceeds body budget ${BODY_BYTES / 1048576} MB`);
  if (buf.readUInt32LE(0) !== 0x46546c67) return out;
  const jlen = buf.readUInt32LE(12);
  const json = JSON.parse(buf.subarray(20, 20 + jlen).toString("utf8"));
  const bin = buf.subarray(20 + jlen + 8);
  for (const [i, img] of (json.images ?? []).entries()) {
    let bytes;
    if (img.uri !== undefined) {
      // A shared texture (art/tex, `shared_textures` recipes): must be there.
      const file = path.resolve(artDir, path.dirname(asset.file), img.uri);
      if (!existsSync(file)) { out.push(`image ${img.uri} missing`); continue; }
      // Manifest paths use forward slashes on every host, including Windows.
      if (!(asset.textures ?? []).includes(path.relative(artDir, file).split(path.sep).join("/")))
        out.push(`image ${img.uri} not in the manifest row's textures (staging would skip it)`);
      bytes = readFileSync(file);
    } else {
      if (img.bufferView === undefined) continue;
      const bv = json.bufferViews[img.bufferView];
      bytes = bin.subarray(bv.byteOffset ?? 0, (bv.byteOffset ?? 0) + bv.byteLength);
    }
    const size = imageSize(bytes);
    if (size && Math.max(...size) > TEXTURE_MAX)
      out.push(`image ${img.name ?? i} ${size[0]}x${size[1]} exceeds ${TEXTURE_MAX} px`);
  }
  return out;
}

const failures = [];
if (!onlyId) {
  const catalog = JSON.parse(readFileSync(path.join(artDir, "../server/data/items.json"), "utf8"));
  for (const item of catalog.items.filter(it => it.tier === "component")) {
    if (!(item.asset === item.id || item.asset?.startsWith("prop.component.")) || !manifest.assets.some(a => a.id === item.asset && a.file))
      failures.push(`Missing bench model for ${item.id}`);
  }
}
const rows = [];

// A tiling sheet of the ground (tools/ground_tex.mjs) is a picture, not a model.
async function sheetProblems(asset) {
  if (asset.tris !== 0) return ["a picture has tris 0"];
  const m = await sharp(path.join(artDir, asset.file)).metadata();
  return m.format === "webp" && m.width === 1024 && m.height === 1024 ? [] : [`${m.format} ${m.width}x${m.height}, not webp 1024x1024`];
}

const selected = onlyId
  ? manifest.assets.filter((a) => a.id === onlyId)
  : manifest.assets;
if (onlyId && selected.length === 0) {
  console.error(`no manifest asset with id ${onlyId}`);
  process.exit(1);
}

for (const a of manifest.assets)
  if (/^(char|npc)\./.test(a.id) && a.file && NODE_CONTRACTS[a.id])
    bodyJoints[a.id] = jointNames((await loadGlb(a.file)).parser.json);
for (const asset of selected) {
  if (asset.id.startsWith("tex.")) {
    const found = await sheetProblems(asset).catch((e) => [`cannot read ${asset.file}: ${e.message ?? e}`]);
    failures.push(...found.map((p) => `${asset.id}: ${p}`));
    rows.push({ id: asset.id, file: asset.file, tris: 0, budget: 0, ok: !found.length });
    continue;
  }
  const budget = budgetFor(asset.id);
  if (budget === null) {
    failures.push(`${asset.id}: no budget rule for id class`);
    continue;
  }
  // A row with no file is an id the game uses for "nothing to wear"
  // (hair.none): nothing to load, and it must say so with tris 0.
  if (asset.file === null) {
    if (!asset.id.endsWith(".none") || asset.tris !== 0)
      failures.push(`${asset.id}: no file, but not a ".none" id with tris 0`);
    rows.push({ id: asset.id, file: "(none)", tris: 0, budget, ok: true });
    continue;
  }
  let gltf;
  try {
    gltf = await loadGlb(asset.file);
  } catch (e) {
    failures.push(`${asset.id}: failed to load ${asset.file}: ${e.message ?? e}`);
    continue;
  }

  const tris = countTriangles(gltf.scene);
  const problems = [];

  // Clips, for anything declaring a rig. GLTFLoader hands animations back as
  // THREE.AnimationClip, and a track name is "<node>.<property>" -- so a
  // track whose node is missing from the scene is one that will silently do
  // nothing at runtime.
  const rig = asset.rig ?? null;
  if (rig && !CLIP_CONTRACTS[rig]) problems.push(`unknown rig "${rig}" (no clip contract)`);
  if (rig && CLIP_CONTRACTS[rig]) {
    const clips = new Map((gltf.animations ?? []).map((c) => [c.name, c]));
    for (const want of CLIP_CONTRACTS[rig]) {
      const clip = clips.get(want);
      if (!clip) {
        problems.push(`missing clip "${want}"`);
        continue;
      }
      if (clip.tracks.length === 0) problems.push(`clip "${want}" has no tracks`);
      for (const track of clip.tracks) {
        const node = track.name.split(".")[0];
        if (findByName(gltf.scene, node).length === 0)
          problems.push(`clip "${want}" targets missing node "${node}"`);
      }
    }
  }

  // Every clip of a body keys the same tracks. The client's mixer leaves a
  // bone the incoming clip does not key where the outgoing clip put it
  // (CharacterAnim.Mix), so a clip that skips a bone inherits another's pose.
  // The parts of a craft move apart from one another: there no two clips may
  // key the same track.
  const trackSets = (gltf.animations ?? []).map((c) => [c.name, new Set(c.tracks.map((t) => t.name))]);
  const everyTrack = new Set(trackSets.flatMap(([, set]) => [...set]));
  const parts = NODE_CONTRACTS[asset.id]?.clips;
  if (parts) {
    for (const want of parts)
      if (!trackSets.some(([name]) => name === want)) problems.push(`missing clip "${want}"`);
    if (trackSets.reduce((n, [, set]) => n + set.size, 0) !== everyTrack.size)
      problems.push("two clips key the same track");
  }
  for (const [name, set] of parts ? [] : trackSets)
    if (set.size !== everyTrack.size)
      problems.push(`clip "${name}" keys ${set.size} of the model's ${everyTrack.size} tracks`);

  // A body's clips (Phase 27: third person is retargeted from the Universal
  // Animation Library, tools/bpy/ual.py): the client loops every clip but
  // the one-shots (CharacterAnim.OneShot), so a loop must end where it
  // starts, and the server moves the body, so a loop must not move Root.
  // (A quaternion key may change sign: Godot and three.js both interpolate
  // the short way round, and Blender's exporter writes flipped keys anyway.)
  if (rig === "animated") problems.push(...clipMotionProblems(gltf.animations ?? []));

  problems.push(...textureProblems(asset));
  if (/^(flora|veg)\./.test(asset.id)) problems.push(...natureProblems(asset, gltf));
  if (tris !== asset.tris)
    problems.push(`manifest tris ${asset.tris} != counted ${tris}`);
  if (tris > budget)
    problems.push(`${tris} tris exceeds budget ${budget}`);

  // Cell bounds, for kit pieces (Phase 9). Bounding box computed from the
  // actual geometry; the piece must sit centred on its cells and inside them.
  if (asset.cell) {
    const b = new Box3().setFromObject(gltf.scene);
    const [cw, cd] = asset.cell;
    const hx = (cw * CELL) / 2 + CELL_MARGIN;
    const hz = (cd * CELL) / 2 + CELL_MARGIN;
    if (b.min.x < -hx || b.max.x > hx || b.min.z < -hz || b.max.z > hz)
      problems.push(
        `leaks its ${cw}x${cd} cell: x [${b.min.x.toFixed(2)}, ${b.max.x.toFixed(2)}] ` +
        `z [${b.min.z.toFixed(2)}, ${b.max.z.toFixed(2)}] vs ±${hx.toFixed(2)}/±${hz.toFixed(2)}`);
    if (b.min.y < -0.35) problems.push(`skirt too deep: min y ${b.min.y.toFixed(2)}`);
    problems.push(...rawColorProblems(asset.file));
    if (asset.height && b.max.y > asset.height)
      problems.push(`taller than declared: ${b.max.y.toFixed(2)} > ${asset.height}`);
  }
  const bounds = BOUNDS_CONTRACTS[asset.id];
  if (bounds) {
    const b = new Box3().setFromObject(gltf.scene);
    const e = 0.005;
    if (Math.abs(b.min.y) > e) problems.push(`base not at y=0: min y ${b.min.y.toFixed(3)}`);
    if (b.max.y < bounds.minTop - e || b.max.y > bounds.maxTop + e)
      problems.push(`top ${b.max.y.toFixed(2)} outside ${bounds.minTop}..${bounds.maxTop} m`);
    if (Math.max(-b.min.x, b.max.x) > bounds.halfX + e || Math.max(-b.min.z, b.max.z) > bounds.halfZ + e)
      problems.push(
        `outside its ±${bounds.halfX} x ±${bounds.halfZ} m footprint: x [${b.min.x.toFixed(2)}, ${b.max.x.toFixed(2)}] ` +
        `z [${b.min.z.toFixed(2)}, ${b.max.z.toFixed(2)}]`);
    if (bounds.pad) {
      const node = findByName(gltf.scene, bounds.pad.node)[0];
      if (!node) problems.push(`missing node ${bounds.pad.node}`);
      else {
        const pb = new Box3().setFromObject(node), q = bounds.pad, pe = 0.02;
        if (Math.abs(pb.min.y) > e || pb.max.y > q.top + e || pb.max.y < q.top - pe ||
            Math.abs(pb.min.x + q.halfX) > pe || Math.abs(pb.max.x - q.halfX) > pe ||
            Math.abs(pb.min.z + q.halfZ) > pe || Math.abs(pb.max.z - q.halfZ) > pe)
          problems.push(
            `${q.node} does not fill its collider box ±${q.halfX} x 0..${q.top} x ±${q.halfZ}: ` +
            `x [${pb.min.x.toFixed(3)}, ${pb.max.x.toFixed(3)}] y [${pb.min.y.toFixed(3)}, ${pb.max.y.toFixed(3)}] ` +
            `z [${pb.min.z.toFixed(3)}, ${pb.max.z.toFixed(3)}]`);
      }
    }
    problems.push(...rawColorProblems(asset.file));
  }
  // Node names are checked against the original glTF JSON: three.js's
  // GLTFLoader sanitizes Object3D names on load (strips the dots in
  // arm.l / seat.pilot), but the .glb file is the contract.
  const names = new Set(gltf.parser.json.nodes.map((n) => n.name));
  const contract = NODE_CONTRACTS[asset.id];
  if (contract) {
    for (const need of contract.nodes)
      if (!names.has(need)) problems.push(`missing node ${need}`);
    // `topLevel`: exactly these nodes at the scene root, in this order.
    if (contract.topLevel) {
      const json = gltf.parser.json;
      const top = json.scenes[json.scene ?? 0].nodes.map((i) => json.nodes[i].name);
      if (JSON.stringify(top) !== JSON.stringify(contract.nodes))
        problems.push(`top-level nodes ${JSON.stringify(top)}, want ${JSON.stringify(contract.nodes)}`);
    }
    if (contract.eyes) problems.push(...cockpitProblems(gltf.scene, contract.eyes));
    if (contract.places) problems.push(...scoutProblems(gltf.scene, contract));
    if (contract.eyeHeadSiblings && names.has("eye") && names.has("head")) {
      const eye = findByName(gltf.scene, "eye")[0];
      if (eye.parent && eye.parent.name === "head")
        problems.push("eye is a child of head: hiding head would hide the camera");
    }
    // `legsCut` (every humanoid body): the local player draws `legs` and hides
    // `torso`, so looking down shows legs and feet, no torso. The feet are
    // in `legs` and the waist cut sits at the hips: legs top below 0.62 of
    // the eye height, torso bottom above the knees.
    if (contract.legsCut) {
      const box = (n) => findByName(gltf.scene, n)[0];
      const legs = box("legs"), torso = box("torso");
      const knee = findByName(gltf.scene, "calf_l")[0];
      const eye = findByName(gltf.scene, "eye")[0];
      if (legs && torso && knee && eye) {
        gltf.scene.updateMatrixWorld(true);
        const lb = new Box3().setFromObject(legs), tb = new Box3().setFromObject(torso);
        const kneeY = knee.getWorldPosition(new Vector3()).y, eyeY = eye.getWorldPosition(new Vector3()).y;
        if (lb.min.y > 0.05) problems.push(`legs: no feet (min y ${lb.min.y.toFixed(2)})`);
        if (lb.max.y > eyeY * 0.62) problems.push(`legs: reach ${lb.max.y.toFixed(2)}, above the hips (${(eyeY * 0.62).toFixed(2)})`);
        if (tb.min.y < kneeY) problems.push(`torso: reaches ${tb.min.y.toFixed(2)}, below the knee (${kneeY.toFixed(2)})`);
      } else problems.push("legsCut: needs meshes legs, torso, bone calf_l and node eye");
    }
    // `chestCut` (Phase 19): `chest` and `torso` meet on one level ring
    // (human.py bisects the trunk there) about 0.40 m under the eye. The
    // local player draws the torso, capped at that ring, and hides the
    // chest, so looking down meets a solid suit face, never the near plane.
    if (contract.chestCut) {
      const chest = findByName(gltf.scene, "chest")[0], torso = findByName(gltf.scene, "torso")[0];
      const eye = findByName(gltf.scene, "eye")[0];
      if (chest && torso && eye) {
        gltf.scene.updateMatrixWorld(true);
        const cb = new Box3().setFromObject(chest), tb = new Box3().setFromObject(torso);
        const eyeY = eye.getWorldPosition(new Vector3()).y;
        if (Math.abs(cb.min.y - tb.max.y) > 0.005)
          problems.push(`chestCut: chest bottom ${cb.min.y.toFixed(3)} != torso top ${tb.max.y.toFixed(3)}`);
        if (tb.max.y < eyeY - 0.45 || tb.max.y > eyeY - 0.35)
          problems.push(`chestCut: torso top ${tb.max.y.toFixed(3)} outside eye-0.45..eye-0.35 (eye ${eyeY.toFixed(2)})`);
      } else problems.push("chestCut: needs meshes chest, torso and node eye");
    }
  }

  // Hair (hair.*): the client hangs it like armor and a helmet hides it
  // by surface name, so exactly one mesh `hair`, every primitive in
  // material `hair`, and every skinned vertex on the `head` bone alone
  // (a strand weighted to the neck would tear when the head turns).
  if (asset.id.startsWith("hair.")) problems.push(...hairProblems(gltf));

  // One rig: a worn piece (armor, pack, hair) has its wearer's joints, in
  // order -- `@body`, or the base build's for an unsuffixed piece.
  const joints = jointNames(gltf.parser.json);
  const want = bodyJoints[asset.id.split("@")[1] ?? "npc.gunner"];
  if (joints && want && /^(armor|pack|hair)\.|^undersuit@/.test(asset.id) && JSON.stringify(joints) !== JSON.stringify(want))
    problems.push(`skin joints differ from its wearer's (${joints.length} vs ${want.length}; first difference ` +
      `${joints.findIndex((n, i) => n !== want[i])}): rebuild it on the current rig`);

  rows.push({ id: asset.id, file: asset.file, tris, budget, ok: problems.length === 0 });
  for (const p of problems) failures.push(`${asset.id}: ${p}`);
}

// Palettes (Phase 21, GDD "Skin and suit colours"): skin tones and suit
// colours by id. The client multiplies a body's baked `skin` surfaces by
// `factor` (the Colonist bakes at skin.01's tone, so skin.01 is white) and
// sets `suit` to `color`; the server holds the same ids. Eight of each,
// skin lightest first (factor luminance never rises down the list).
function paletteProblems(pal) {
  const out = [];
  const HEX = /^#[0-9A-F]{6}$/i;
  const lum = (h) => {
    const [r, g, b] = [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255)
      .map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  if (!pal || typeof pal !== "object") return ["palettes: missing"];
  const skin = pal.skin, suit = pal.suit;
  if (!Array.isArray(skin) || skin.length !== 8) out.push(`palettes.skin: want 8 entries, got ${Array.isArray(skin) ? skin.length : typeof skin}`);
  else {
    skin.forEach((e, i) => {
      const want = `skin.${String(i + 1).padStart(2, "0")}`;
      if (e?.id !== want) out.push(`palettes.skin[${i}]: id ${JSON.stringify(e?.id)}, want ${want}`);
      for (const k of ["tone", "factor"])
        if (typeof e?.[k] !== "string" || !HEX.test(e[k])) out.push(`palettes.skin[${i}] ${e?.id}: ${k} ${JSON.stringify(e?.[k])} is not #RRGGBB`);
    });
    if (skin[0]?.factor?.toUpperCase() !== "#FFFFFF") out.push(`palettes.skin: skin.01 factor ${skin[0]?.factor}, want #FFFFFF (the bake's own tone)`);
    for (let i = 1; i < skin.length; i++) {
      const a = skin[i - 1]?.factor, b = skin[i]?.factor;
      if (HEX.test(a ?? "") && HEX.test(b ?? "") && lum(b) > lum(a))
        out.push(`palettes.skin: ${skin[i].id} factor ${b} is lighter than ${skin[i - 1].id} ${a} (lightest first)`);
    }
  }
  if (!Array.isArray(suit) || suit.length !== 8) out.push(`palettes.suit: want 8 entries, got ${Array.isArray(suit) ? suit.length : typeof suit}`);
  else {
    const ids = new Set();
    suit.forEach((e, i) => {
      if (typeof e?.id !== "string" || !e.id.startsWith("suit.")) out.push(`palettes.suit[${i}]: id ${JSON.stringify(e?.id)} is not suit.*`);
      else if (ids.has(e.id)) out.push(`palettes.suit: duplicate id ${e.id}`);
      ids.add(e?.id);
      if (typeof e?.color !== "string" || !HEX.test(e.color)) out.push(`palettes.suit[${i}] ${e?.id}: color ${JSON.stringify(e?.color)} is not #RRGGBB`);
    });
    if (!ids.has("suit.slate")) out.push("palettes.suit: suit.slate (the default) missing");
  }
  return out;
}
const palFails = paletteProblems(manifest.palettes);
for (const p of palFails) failures.push(p);

console.log("asset verification (Three.js GLTFLoader)");
console.log("-".repeat(58));
for (const r of rows) {
  console.log(
    `${r.ok ? "PASS" : "FAIL"}  ${r.id.padEnd(14)} ${String(r.tris).padStart(5)}` +
    ` / ${String(r.budget).padStart(5)} tris  ${r.file}`
  );
}
console.log("-".repeat(58));
if (failures.length) {
  console.error(`FAIL: ${failures.length} problem(s)`);
  for (const f of failures) console.error("  " + f);
  process.exit(1);
}
console.log(`PASS: ${rows.length}/${rows.length} assets load, match manifest, within budget; palettes ok`);
