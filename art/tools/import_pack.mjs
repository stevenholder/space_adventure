#!/usr/bin/env node
/**
 * Finish a model our Blender generators exported (tools/bpy/*.py ->
 * art/build/*.raw.glb) into the asset the game ships, and record it in
 * art/manifest.json.
 *
 * Every model here is our own now; this used to adapt downloaded CC0 packs
 * (rescale, re-axis, bake colour to vertices, borrow animation clips), and
 * all of that went with the last Kenney asset. What is left:
 *
 *   - dedup and prune, keeping empty mount nodes,
 *   - record each mesh's surface (material) names, for `covers`,
 *   - add the recipe's mount empties,
 *   - simplify to the triangle budget if over it,
 *   - write the manifest row (tris, surfaces, flags, provenance).
 *
 * Usage:
 *   node tools/import_pack.mjs <recipe.json>       finish one recipe
 *   node tools/import_pack.mjs --selftest          run the checks below
 *
 * A recipe is JSON:
 *
 *   {
 *     "id":     "armor.suit.scout",          // art/manifest.json id
 *     "src":    "build/armor.suit.scout.raw.glb",
 *     "out":    "armor/suit_scout.glb",
 *     "budget": 5000,                        // max triangles
 *     "pbr":    true,                        // real materials, drawn as authored
 *     "mounts": { "probe": [0, 1.7, 0] },    // optional empties
 *     "covers": ["body/suit"],               // optional: surfaces this hides
 *     "arms":   true,                        // optional: first-person arms wear it
 *     "rig":    "animated",                  // optional manifest flag
 *     "bodies": ["npc.grunt"],               // optional: also "<id>@<body>" per wearer build
 *     "worn_surfaces": {"hair": ["hair"]},   // optional (bodies): a worn piece's mesh, coverable
 *     "shared_textures": true,               // optional: images go to art/tex/<name>.png, written once,
 *                                            //   and the glb references them (kit trim sheets)
 *     "painted": true,                       // optional: metallic 0 on every material (kit trim sheets)
 *     "base_color": {"Rocks": [1, 0.72, 0.5]}, // optional: material name -> base colour factor (rgb), which
 *                                            //   multiplies its texture (the Nature kit's ore nodes)
 *     "license": "CC0", "author": "Space Adventure", "source_url": "tools/bpy/armor.py"
 *   }
 */
import { readFileSync, writeFileSync, mkdirSync, existsSync, unlinkSync, readdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { NodeIO } from "@gltf-transform/core";
import { ALL_EXTENSIONS } from "@gltf-transform/extensions";
import { dedup, prune, weld, simplify } from "@gltf-transform/functions";
import { MeshoptSimplifier } from "meshoptimizer";

const artDir = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);

// ---------------------------------------------------------------------------
// transforms
// ---------------------------------------------------------------------------

/**
 * Add the empty mount nodes the client mounts things by, at explicit positions
 * in the FINISHED model's coordinates.
 *
 * A downloaded model never has these — no pack ships a node called `eye` at
 * your eye height — and they are not decoration: `eye` is where the camera
 * goes, `grip` and `muzzle` are where a weapon is held and where its tracer
 * starts, `seat.pilot` is where a pilot's view sits. art/README.md calls the
 * eye "the view point, so eye height lives in the model".
 *
 * Added at the SCENE ROOT, after `fit`, so the coordinates you write in a
 * recipe are the ones you can measure off the finished 1.8 m model rather than
 * whatever scale the pack happened to use. That also puts `eye` outside the
 * subtree holding `head`, which is the contract verify.mjs checks: the local
 * player hides its own head, and an eye parented under it would take the
 * camera along.
 *
 * A mount can instead name a PARENT, and then it is added under that node and
 * MOVES WITH IT. `hand.r` under `arm.r` is the case that needs it: a weapon
 * parented to the scene root would hang in the air while the arm swings past
 * it. Two consequences follow, and both are easy to get wrong:
 *
 *   - Its position is in the PARENT's local frame, not the finished model's.
 *     `fit` scales the whole scene from above, so a parented mount inherits
 *     that scale; write the number you measure off the SOURCE geometry, not
 *     off the 1.8 m result.
 *   - Anything hidden by hiding the parent hides it too. That is why `eye` is
 *     a root mount and not parented under `head` -- the local player draws its
 *     own head shadows-only.
 */
function addMounts(doc, mounts) {
  if (!mounts) return 0;

  const byName = new Map();
  for (const node of doc.getRoot().listNodes()) byName.set(node.getName(), node);

  let n = 0;
  for (const [name, spec] of Object.entries(mounts)) {
    const pos = Array.isArray(spec) ? spec : spec.pos;
    const parentName = Array.isArray(spec) ? null : spec.parent;
    const node = doc.createNode(name).setTranslation(pos);

    if (parentName) {
      const parent = byName.get(parentName);
      if (!parent) throw new Error(`mount ${name}: no node named ${parentName} to parent it to`);
      parent.addChild(node);
    } else {
      for (const scene of doc.getRoot().listScenes()) scene.addChild(node);
    }
    n++;
  }
  return n;
}

/**
 * Triangles as DRAWN, counted by walking the scene graph — so a mesh two nodes
 * share counts twice, once per instance.
 *
 * That definition is not a choice, it is verify.mjs's: it traverses the
 * three.js scene and sums every `isMesh` it meets (tools/verify.mjs:66), then
 * asserts the manifest's `tris` equals what it counted. Counting unique meshes
 * here instead would disagree with it the moment `dedup()` merges two
 * identical boxes — the import would write 168, verify would count 192, and
 * the failure would look like a corrupt asset rather than two tools measuring
 * different things.
 */
/**
 * Shared textures: every MegaKit piece carries the same trim sheets, and an
 * embedded copy per glb was 3.4 MB each (the Phase 25 gate: 16 pieces = 50 MB).
 * Each image goes to art/tex/<name>.<ext> ONCE -- the first recipe to bring a
 * name writes it, the rest reference it -- and the glb keeps a relative uri,
 * which Godot's GltfDocument resolves from the glb's own directory. Returns
 * the files (relative to art/) for the manifest row, so staging copies them.
 */
function shareTextures(doc, out) {
  const texDir = path.join(artDir, "tex");
  mkdirSync(texDir, { recursive: true });
  const files = [];
  doc.getRoot().listTextures().forEach((t, i) => {
    const ext = (t.getMimeType() || "image/png").split("/")[1].replace("jpeg", "jpg");
    const name = (t.getName() || `tex${i}`).replace(/[^A-Za-z0-9_.-]/g, "_");
    const file = path.join(texDir, `${name}.${ext}`);
    if (!existsSync(file)) writeFileSync(file, t.getImage());
    t.setURI(path.relative(path.dirname(out), file).split(path.sep).join("/"));
    files.push(path.relative(artDir, file).split(path.sep).join("/"));
  });
  return [...new Set(files)].sort();
}

/**
 * gltf-transform's own GLB writer embeds every image whatever its uri; this
 * packs the JSON it produces (uris intact) with the one binary buffer.
 */
export async function writeGlbWithUris(doc, out) {
  const { json, resources } = await io.writeJSON(doc, { format: 0 /* Format.GLB */ });
  const binKey = Object.keys(resources).find((k) => !json.images?.some((im) => im.uri === k));
  const bin = Buffer.from(binKey ? resources[binKey] : new Uint8Array(0));
  if (json.buffers?.[0]) delete json.buffers[0].uri;
  const pad = (n) => (n + 3) & ~3;
  const jsonBuf = Buffer.from(JSON.stringify(json));
  const jsonPad = Buffer.alloc(pad(jsonBuf.length), 0x20); jsonBuf.copy(jsonPad);
  const binPad = Buffer.alloc(pad(bin.length)); bin.copy(binPad);
  const header = Buffer.alloc(20);
  header.writeUInt32LE(0x46546c67, 0); header.writeUInt32LE(2, 4);
  header.writeUInt32LE(28 + jsonPad.length + binPad.length, 8);
  header.writeUInt32LE(jsonPad.length, 12); header.writeUInt32LE(0x4e4f534a, 16);
  const binHeader = Buffer.alloc(8);
  binHeader.writeUInt32LE(binPad.length, 0); binHeader.writeUInt32LE(0x004e4942, 4);
  writeFileSync(out, Buffer.concat([header, jsonPad, binHeader, binPad]));
}

/**
 * Skin weights as normalized bytes: a hard plate's are 1 and 0 and a blend is
 * good to 0.4 %, and 12 bytes a vertex come off every file.
 */
function packWeights(doc) {
  const seen = new Set();
  for (const mesh of doc.getRoot().listMeshes()) for (const prim of mesh.listPrimitives()) {
    const acc = prim.getAttribute("WEIGHTS_0");
    if (!acc || seen.has(acc) || acc.getComponentType() !== 5126) continue;
    seen.add(acc);
    const src = acc.getArray(), out = new Uint8Array(src.length);
    for (let i = 0; i < src.length; i += 4) {
      let left = 255, top = i;
      for (let j = i; j < i + 4; j++) {
        out[j] = Math.round(src[j] * 255);
        left -= out[j];
        if (out[j] > out[top]) top = j;
      }
      out[top] += left;                 // four roundings still add up to one
    }
    acc.setArray(out).setNormalized(true);
  }
}

function triangleCount(doc) {
  let tris = 0;
  const visit = (node) => {
    const mesh = node.getMesh();
    if (mesh) {
      for (const prim of mesh.listPrimitives()) {
        const indices = prim.getIndices();
        const count = indices ? indices.getCount() : prim.getAttribute("POSITION")?.getCount() ?? 0;
        tris += count / 3;
      }
    }
    for (const child of node.listChildren()) visit(child);
  };
  for (const scene of doc.getRoot().listScenes()) {
    for (const node of scene.listChildren()) visit(node);
  }
  return Math.round(tris);
}

// ---------------------------------------------------------------------------
// the pipeline
// ---------------------------------------------------------------------------

export async function importPack(recipe) {
  const src = path.resolve(artDir, recipe.src);
  if (!existsSync(src)) throw new Error(`source not found: ${src}`);

  const doc = await io.read(src);

  // Housekeeping first: the Blender exporter can write duplicate accessors
  // and materials.
  //
  // Two tempting cleanups are deliberately NOT here, because both destroy the
  // node-name contract this whole pipeline exists to satisfy:
  //
  //   flatten()  collapses the hierarchy and bakes transforms into meshes. The
  //              limb pivots ARE the hierarchy — art/README.md: "a shoulder
  //              placed at the wrist swings the arm from the wrong end".
  //   keepLeaves:false  (prune's default) deletes childless nodes with no
  //              mesh. Every mount point in this project is exactly that: an
  //              empty. `eye` is where the camera goes, `grip` and `muzzle`
  //              are where the weapon is held and fired from, `seat.pilot` is
  //              where a pilot sits. Pruning them leaves a model that loads
  //              fine and mounts nothing.
  await doc.transform(dedup(), prune({ keepLeaves: true }));

  // Surface names: the client hides a body's covered surfaces (`covers` on a
  // worn piece) by index, and this is the record of which index is which.
  // Godot keeps a glTF mesh's primitive order as its surface order.
  const surfaces = {};
  for (const mesh of doc.getRoot().listMeshes()) {
    const names = mesh.listPrimitives().map((p) => p.getMaterial()?.getName() ?? "");
    if (names.some((n) => n)) surfaces[mesh.getName()] = names;
  }

  if (!recipe.pbr) throw new Error(`${recipe.id}: every model is pbr now (the vertex-colour bake went with the Kenney packs)`);
  const mounted = addMounts(doc, recipe.mounts);

  // ponytail: both MegaKit trim sheets paint metallic = 1.0 into every texel
  // of the ORM's blue channel, and MI_Trim_01 ships KHR_materials_specular 0.
  // Our sky is black: a metal takes no ambient and reflects nothing, so the
  // chest drew as a black box in daylight (p23-chest.png). The kit is painted
  // metal, not chrome: factor 0 (the roughness map stays), dielectric
  // specular back. Raise it only with a reflection source worth reflecting.
  if (recipe.painted) {
    for (const m of doc.getRoot().listMaterials()) {
      m.setMetallicFactor(0);
      m.setExtension("KHR_materials_specular", null);
    }
  }

  // One rock sheet, three readings: an ore node is the plain rock texture
  // multiplied by a colour (rust iron, teal copper), not a repaint.
  for (const [name, rgb] of Object.entries(recipe.base_color ?? {})) {
    const m = doc.getRoot().listMaterials().find((x) => x.getName() === name);
    if (!m) throw new Error(`${recipe.id}: base_color names no material ${name}`);
    m.setBaseColorFactor([rgb[0], rgb[1], rgb[2], 1]);
  }

  // Weld before simplify: meshoptimizer needs shared vertices to collapse
  // edges, and a flat-shaded export has none.
  let tris = triangleCount(doc);
  if (recipe.budget && tris > recipe.budget) {
    await MeshoptSimplifier.ready;
    await doc.transform(
      weld(),
      simplify({ simplifier: MeshoptSimplifier, ratio: recipe.budget / tris, error: 0.01 }),
    );
    tris = triangleCount(doc);
  }

  const out = path.resolve(artDir, recipe.out);
  mkdirSync(path.dirname(out), { recursive: true });
  let textures;
  if (recipe.shared_textures) {
    packWeights(doc);
    textures = shareTextures(doc, out);
    await writeGlbWithUris(doc, out);
  } else await io.write(out, doc);

  return { id: recipe.id, out: recipe.out, tris, mounted, surfaces, textures };
}

/**
 * Write the import's result back into art/manifest.json, which is the contract
 * `verify.mjs` and the Godot client both read. `tris` has to be exact — verify
 * compares it against the file — and the provenance fields are the record of
 * where a model came from and under what licence.
 */
export function updateManifest(result, recipe) {
  const file = path.join(artDir, "manifest.json");
  const manifest = JSON.parse(readFileSync(file, "utf8"));
  let row = manifest.assets.find((a) => a.id === recipe.id);
  if (!row && recipe.variant_of) {
    // A per-body variant ("armor.suit.scout@npc.grunt") is a copy of its
    // base row, placed right after it.
    const base = manifest.assets.findIndex((a) => a.id === recipe.variant_of);
    if (base < 0) throw new Error(`variant ${recipe.id}: no base row ${recipe.variant_of}`);
    row = { ...manifest.assets[base], id: recipe.id };
    let at = base + 1;
    while (at < manifest.assets.length && manifest.assets[at].id.startsWith(recipe.variant_of + "@")) at++;
    manifest.assets.splice(at, 0, row);
  }
  if (!row) throw new Error(`manifest has no id ${recipe.id} (adding one is a deliberate change)`);

  row.file = recipe.out;
  row.tris = result.tris;
  // `worn_surfaces` (bodies): meshes a worn piece brings onto this body,
  // recorded as if the body had them, so a helmet's `covers: hair/hair`
  // finds the hair piece's surface by the wearer's row (EntityViews.Cover
  // looks names up on the wearer).
  const surfaces = { ...(result.surfaces ?? {}), ...(recipe.worn_surfaces ?? {}) };
  if (Object.keys(surfaces).length) row.surfaces = surfaces;
  else delete row.surfaces;
  if (recipe.covers) row.covers = recipe.covers;
  else delete row.covers;
  if (recipe.pbr) row.pbr = true;
  else delete row.pbr;
  // Shared textures the glb references by uri; godot-cli stage_art copies them.
  if (result.textures) row.textures = result.textures;
  else delete row.textures;
  // `arms`: a worn piece with parts on the arms (pauldrons, bracers) that the
  // first-person arms should wear too, whether or not it hides anything.
  if (recipe.arms) row.arms = true;
  else delete row.arms;
  if (recipe.license) row.license = recipe.license;
  if (recipe.source_url) row.source_url = recipe.source_url;
  if (recipe.author) row.author = recipe.author;
  if (recipe.rig) row.rig = recipe.rig;
  // The recipe is what reproduces the shipped file from the Blender export.
  row.source = recipe.recipe_path ?? row.source;

  writeFileSync(file, JSON.stringify(manifest, null, 2) + "\n");
}

// ---------------------------------------------------------------------------
// selftest
// ---------------------------------------------------------------------------

/**
 * The check, run against a model already in the tree so it needs no Blender:
 * re-finish art/chars/player.glb with a probe mount and assert the pipeline
 * keeps what the client depends on -- the real materials and their textures,
 * the surface names, the empty mount nodes, and every triangle.
 */
async function selftest() {
  const os = await import("node:os");
  const tmp = path.join(os.tmpdir(), `art-selftest-${process.pid}.glb`);

  // Counted from the source, not hardcoded: an assertion about the input is
  // measured from the input.
  const SRC = "chars/player.glb";
  const srcDoc = await io.read(path.resolve(artDir, SRC));
  const before = triangleCount(srcDoc);
  const srcMaterials = srcDoc.getRoot().listMaterials().length;
  let failures = 0;
  const check = (name, cond, detail = "") => {
    console.log(`${cond ? "PASS" : "FAIL"} ${name}${detail ? "  " + detail : ""}`);
    if (!cond) failures++;
  };

  const result = await importPack({
    id: "char.player", src: SRC, out: path.relative(artDir, tmp), pbr: true,
    mounts: { probe: [0, 1.7, 0] },
  });
  const root = (await io.read(tmp)).getRoot();

  check("materials kept", root.listMaterials().length === srcMaterials,
        `${root.listMaterials().length} of ${srcMaterials}`);
  check("textures kept", root.listTextures().length > 0, `got ${root.listTextures().length}`);
  check("surface names recorded", Object.values(result.surfaces).some((n) => n.includes("suit")),
        JSON.stringify(result.surfaces));
  const names = root.listNodes().map((n) => n.getName());
  // prune's default deletes childless meshless nodes, and every mount point
  // in this project is one: `eye` going missing costs the camera its mount.
  check("the empty mount node survives", names.includes("eye"));
  const probe = root.listNodes().find((n) => n.getName() === "probe");
  check("added mount is where the recipe put it",
        probe && Math.abs(probe.getTranslation()[1] - 1.7) < 1e-4, `y=${probe?.getTranslation()[1]}`);
  // Counted as drawn: dedup() may merge meshes without dropping a triangle.
  check("no geometry lost", result.tris === before, `${result.tris} tris, source has ${before}`);

  // Shared textures: the glb shrinks to geometry, the images land in art/tex
  // once and the glb names them by relative uri.
  const texDir = path.join(artDir, "tex");
  const texBefore = new Set(existsSync(texDir) ? readdirSync(texDir) : []);
  const shared = await importPack({
    id: "char.player", src: SRC, out: path.relative(artDir, tmp), pbr: true, shared_textures: true,
  });
  const glb = readFileSync(tmp);
  const glbJson = JSON.parse(glb.subarray(20, 20 + glb.readUInt32LE(12)).toString("utf8"));
  check("shared textures leave the glb",
        glbJson.images?.length > 0 && glbJson.images.every((im) => im.uri && im.bufferView === undefined),
        `${glb.length} bytes, images ${JSON.stringify(glbJson.images?.map((im) => im.uri ?? "embedded"))}`);
  check("shared textures exist and are referenced",
        shared.textures?.length > 0 && shared.textures.every((f) => existsSync(path.join(artDir, f))) &&
        (await io.read(tmp)).getRoot().listTextures().every((t) => t.getImage()?.length > 0),
        JSON.stringify(shared.textures));
  for (const f of readdirSync(texDir)) if (!texBefore.has(f)) unlinkSync(path.join(texDir, f)); // the test's own files only

  console.log(failures === 0 ? "\nOVERALL: PASS" : `\nOVERALL: FAIL (${failures})`);
  return failures;
}

// ---------------------------------------------------------------------------

// Run as a command (tools/mobs.mjs imports importPack/updateManifest instead).
async function main() {
  const arg = process.argv[2];
  if (!arg) {
    console.error("usage: import_pack.mjs <recipe.json> | --selftest");
    process.exit(2);
  }
  if (arg === "--selftest") {
    process.exit((await selftest()) === 0 ? 0 : 1);
  }

  const recipePath = path.resolve(process.cwd(), arg);
  const base = JSON.parse(readFileSync(recipePath, "utf8"));
  base.recipe_path = path.relative(artDir, recipePath);
  // `bodies`: the piece is also built for these wearers (armor.py BODIES), as
  // "<id>@<body>" from build/<id>@<body>.raw.glb to <out stem>.<body>.glb.
  const variants = [base, ...(base.bodies ?? []).map((b) => ({
    ...base,
    id: `${base.id}@${b}`,
    variant_of: base.id,
    src: base.src.replace(".raw.glb", `@${b}.raw.glb`),
    out: base.out.replace(/\.glb$/, `.${b.replace("npc.", "")}.glb`),
  }))];
  // ONLY=<id>,<id>: finish just these ids (e.g. one body's variants), so a
  // rebuild for one wearer does not re-finish every other body's piece.
  const only = process.env.ONLY ? process.env.ONLY.split(",") : null;
  for (const recipe of variants) {
    if (only && !only.includes(recipe.id)) continue;
    const result = await importPack(recipe);
    updateManifest(result, recipe);
    console.log(`${result.id}: ${result.out}  ${result.tris} tris  mounts ${result.mounted}`);
  }
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) await main();
