# art — low-poly assets

glTF 2.0 binary (`.glb`) assets, shaders, and the asset manifest.

- Owner: `art`
- Manifest: `art/manifest.json` — asset id → file, tri count, license, source
  script
- Generation scripts: `art/tools/` (committed; assets rebuild from a clean
  clone)
- Budgets: player character ≤ 1,500 tris; props
  (rocks, debris) ≤ 500 tris; flat-shaded, vertex colors, bold silhouettes
- Terrain is **not** an art asset — the server generates the cube-sphere radius
  field and the client builds the mesh from it. `art` owns its material and
  palette, not its geometry.
- The world is Haven, a planet of 1,500 m radius: horizon ~71 m away over smooth
  ground, hills and masts seen from much further.

## Manifest contract (frozen at M0)

`manifest.json` is a **contract, not an inventory** — it is committed with the
asset ids wave 2 uses before any `.glb` exists, so `frontend` and `art` work in
parallel without a handoff.

- Ids are stable and namespaced: `ship.*`, `prop.*`.
- `file` is a path relative to `art/`, and **may not exist yet**. `frontend`
  resolves geometry by id and falls back to a flat-shaded `BoxGeometry`
  placeholder when the file is missing — a missing asset is never an error.
- `tris: 0` means "not generated yet". `art` fills it in with the real count.
- Adding an id is an `art` change; renaming or removing one breaks `frontend`
  and goes through the main thread.

Node-name contract:

- **`char.player`** (and the humanoid NPCs) are **skinned since 2026-09-30**: one
  mesh on an armature whose bones carry the names below, plus a separate `head`
  mesh (see "Humanoid skeleton"). The text that follows describes the segmented
  layout the contract names came from; the names and the eye/hand.r rules still
  hold, the per-limb nodes are now bones. It DOES carry animation clips: they are
  transform tracks on those nodes, retargeted from another CC0 pack by
  `tools/import_pack.mjs` (see `ATTRIBUTION.md`). An asset that carries them
  says so with `rig: "animated"` in the manifest, and `verify.mjs` then
  requires the clips `idle`, `walk`, `sprint`, `die` and checks every track
  lands on a node that exists.

  Segmented rather than skinned is not a limitation here, it is what lets the
  local player draw its own head shadows-only while the rest of the body still
  renders — one `SkinnedMeshRenderer` is all or nothing.

  | node | what |
  |---|---|
  | `eye` | empty at the view point, `-Z` forward — the camera mounts here, so eye height lives in the model. A ROOT mount, deliberately not parented under `head`: the local player draws its head shadows-only and would take the camera with it |
  | `hand.r` | empty in the right hand, parented under `arm.r` so it swings with the arm. A weapon's `grip` node is aligned to this |
  | `head` | hidden for the local player (the camera is inside it); visible on everyone else |
  | `torso` | body |
  | `arm.l` / `arm.r` | pivot at the shoulder, so a rotation swings the arm |
  | `leg.l` / `leg.r` | pivot at the hip, same |

  Pivots matter more than geometry here: each limb rotates about its own node
  origin, so a shoulder placed at the wrist swings the arm from the wrong end.

- The player sees this model **from the inside and from above** — looking down
  at their own torso and legs from ~0.3 m. It must read from that angle, not
  only in silhouette from 20 m: no hollow shell, no missing top faces, no
  geometry that only works when viewed from outside.
- From M2, vehicles carry **`seat.pilot`** and `seat.passenger.N` under the
  same convention — the camera mount moves to those nodes when a player takes
  a seat (GDD "Vehicles and crew"). Not needed for M1.
- Placeholder fallback: when the `.glb` or the node is missing, `frontend`
  mounts the camera at the GDD `eye_height` above the entity origin.

## The player body and its armor (MakeHuman, from 2026-10-01)

`char.player` and the Scout set target a Star Citizen read at modest cost:
real anatomy, hard-surface plates over a fitted undersuit, smooth shading,
real materials, about 18k triangles dressed.

- **Body** (`tools/bpy/human.py`): a MakeHuman human from MPFB2's sliders
  (`MACRO`), MPFB's 53-bone `game_engine` rig with its weights, turned to +Y
  front and scaled so the eyes are at 1.70 m, helpers removed, decimated to
  6k triangles, split into `head`/`arms`/`chest`/`torso`/`legs`. Undersuit, gloves and boots
  are materials on the body. Third-person clips (Phase 27) are the
  Universal Animation Library's (`vendor/ual1`, `vendor/ual2`, CC0),
  retargeted by bone name in armature space by `tools/bpy/ual.py` (see its
  docstring): gaits re-timed so the planted foot keeps pace with walk
  4.5 m/s and sprint 7.5 m/s, feet held on the ground, Root never moved.
  Long guns and two-handers have no UAL clips: they hold one static upper
  body (the class's `aim3p` hold) over UAL legs. The seated clips and the
  `fp_*` set are still posed by world-space swings and an analytic two-bone
  IK toward WRIST targets, and both hands carry mounts (`hand.r`,
  `hand.l`): the client runs a two-handed weapon's barrel from the right
  hand toward the left, every frame.
- **Five meshes: why the chest cut and the torso cap** (Phase 19,
  2026-10-06; GDD "First-person body, in the world"). `split()` cuts by
  dominant bone (`head`/`neck_01` -> head, arm and finger bones -> arms),
  then makes two LEVEL cuts through the trunk. The waist cut sits at the
  hip joints (the `thigh_l`/`thigh_r` heads, z 0.93-0.97; the pelvis/thigh
  weight border runs down the groin crease and left the buttocks on the
  torso): below it is `legs`, hips to feet. The **chest line** sits
  `CHEST_DROP` (0.40 m) under the eye -- z 1.25 on the Colonists (eye
  1.65), 1.30 on the UBC bodies (eye 1.70), below the armpit (lowest
  1.31-1.39; split() stops the build if an armpit reaches it) and above
  the lowest rib: above it is `chest` (shoulders, upper chest and back,
  the neck ring), below it `torso`. The chest line is a true plane cut:
  the trunk faces crossing it are bisected first (weights and UVs
  interpolated, pentagons triangulated; ~100-140 tris), so `chest`
  bottom and `torso` top are one ring at one height (verify.mjs
  `chestCut`, within 5 mm and between eye-0.45 and eye-0.35) and there
  are no teeth to tidy there; the hip cut and the head/arms borders still
  hand their teeth (faces that mostly border another part, or own a
  corner alone) to the head and arms and from the legs to the torso.
  `cap()` then closes rings with undersuit (`suit`) triangles made of the
  ring's own vertices (so they carry its weights), wound outward, sharp
  at the rim (smooth across it, a cap shaded black): `chest` gets its
  neck and shoulder caps and stays OPEN at the chest line; `torso` gets a
  flat cap on TOP (normal up) and stays OPEN at the hips; `legs` is open
  at the waist. Remote players draw all five, so each open ring is
  covered by the mesh above it and the shared boundaries show nothing.
  The local player hides `head`, `arms` and `chest` (shadows-only; the
  first-person arms are a separate copy) and draws `torso` and `legs`
  through the client's near-cut material: looking down meets the
  torso's cap -- a solid suit face, not the hollow inside of a collar or
  a hip ring -- with the thighs and boots below it on the ground, and the
  0.40 m drop keeps that cap outside the 0.30 m near cut even leaning.
  `lod` decimation reserves `CAP_TRIS` (230: the bisect ~110 plus the
  caps ~100) for all of this; UBC bodies are simplified to budget by the
  import anyway. The npc.* bodies carry the same five meshes (rebuilt
  2026-10-06; each cuts at its own eye - 0.40, the grunt's at 1.42), so
  boots cover `legs/boot` alone. `keep_normals()` shades `chest`, `torso`
  and `legs` with the uncut body's vertex normals (caps keep their own):
  without it a decimation sliver left on a rim shades flat, and where it
  is folded (the grunt's shoulders) black. hair.py reads `head`, `chest` and `torso` of the shipped
  body for the scalp and shoulders it fits to.
- **Armor** (`tools/bpy/armor.py`): layered plates, straps and fittings laid on
  measured fields of the undecimated body; see "Armor (wearables)" below.
- **Holding a weapon**: the rifle has contact points, `grip` (mid pistol
  grip), `fore` (under the fore-end), `sight`/`front` (line of sight) and
  `muzzle`. human.py's `grip()` puts each hand MOUNT on its contact point by
  iterating the arm IK and orienting the hand (palm/knuckle frame from the
  hand bone; palm normal is the bone's −Z), right fist round the grip with the
  trigger finger straighter, left palm up under the fore-end. A bladed stance
  (chest turned 25°, head turned back) lets the left arm reach. The client
  places the gun grip→hand.r and fore→hand.l every frame; while aiming it
  aligns sight→front with the view instead (grip→muzzle climbs ~12° against
  the sights).
- **Boots** are built (a lofted upper, a lugged sole, a gaiter), not cut from the
  bare foot; the toes bend at the ball and the gaiter at the ankle.
- **Materials** (`pbr` in the recipe): the import keeps the glTF materials
  (base colour, roughness, metallic) and the client draws them as they are;
  first person gets a depth-squeezed copy of each. Palettes are written as
  display colours and converted to linear on the way out.
- **MPFB2** is a build tool (GPL, not shipped); the MakeHuman mesh and
  targets it uses are CC0. Install once into the local Blender:
  `blender --command extension install-file -r user_default -e add-on-mpfb-v2.0.17.zip`
  (extensions.blender.org). The shipped `.glb` files are committed, so only
  regenerating needs it.

Every humanoid now comes from human.py's VARIANTS: the player, the
quartermaster (older, heavier, khaki), the dispatcher (android: slim, pale
synthetic skin, no hair, lit eyes, scalp seam), the grunt (orc: bigger and
heavier, eyes at 1.82, green skin, brow, tusks, ears, topknot) and the
gunner (robot: the player's build in flat-shaded gunmetal with a visor band
and antenna, so the Scout/iron armor fits it). A variant sets MakeHuman
sliders, eye height, colours/metalness, hair, flat shading and rigid head
parts; rig, clips, mounts and grips are shared. `blender -b --python
tools/bpy/human.py -- npc.grunt` rebuilds one.

The four player bodies (GDD "Bodies"): `char.player` and `char.player.f`
(the Colonist v2 MakeHuman build, `gender` 1.0 / 0.0, below), `char.ubc`
and `char.ubc.f` (Quaternius UBC Superhero male / female; since Phase 17
their hair is a separate worn piece, `tools/bpy/hair.py`, and they ship
bald with their own eyebrows). armor.py builds every piece for all of them (`BODIES`); `CHEST` widens
the torso's field for the UBC female, so a chest plate rides over the bust
instead of being cut by it. `blender -b --python tools/bpy/armor.py --
char.ubc.f armor.suit.scout` rebuilds one piece for one body; name only bodies
or only pieces for all of the other (`base` = the unsuffixed pieces, the
original MakeHuman build the gunner wears). body.py now only builds the
retired 11-bone skeleton and is kept for its older docs.

## Colonist v2, faces and hair (Phase 17, 2026-10-06)

GDD "Faces and hair". The Colonist (`char.player`, `char.player.f`) is a
deliberately different body from the Vanguard (UBC): slimmer and shorter,
eyes at **1.65 m** (`eye` per VARIANT in human.py; UBC stays 1.70), the
9,000-triangle ceiling for the original import. The playable Colonist pass
below has a 15,000-triangle ceiling (#276).

- **Build**: MakeHuman macros muscle 0.40 / 0.38, weight 0.45 / 0.42,
  proportions 0.75 / 0.8, plus detail targets (`targets` in the variant,
  loaded before the rig is fitted): `torso/measure-shoulder-dist-decr`,
  `eyebrows-trans-forward` (brow ridge), `cheek/*-cheek-bones-incr`,
  `chin-bones-incr`, `chin-prominent-incr`, small `nose-hump-incr`.
  The mouth is closed at rest (MakeHuman's default is a little parted):
  `expression/mouth-compression` 0.55 on both, lip volume decr 0.1 / 0.1
  (M) and 0.15 / 0.25 (F: a little less full). (M at 0.4-0.5 left the
  inner lower lip glinting through the seam under the select stage's
  light.) The lips' inner faces (deep AO, or normal turned away from the
  front: a baked `nrm` layer) are painted dark. It moves the lips ~2 mm,
  so the Colonist hair pieces were refit (hair.py) after it.
- **Head-weighted decimation** (`lod`): the eyeballs come off first (they
  return as clean spheres), then one collapse pass with a vertex group:
  eyelids and lips 0.05, head 0.2, hands 0.6, everything else 1.0. Blender's
  collapse decimator collapses LOWER weights later and never collapses a
  weight of exactly 0; the group factor grades it, so human.py bisects the
  factor until the head lands on `HEAD_TRIS` (4050). Result: head ~4100 of
  ~8900, the suited torso and legs coarse.
- **Collar**: the neck is cut along a plane (`collar()`, bmesh bisect) so the
  undersuit's edge is a clean line.
- **Eyebrows** are painted into the skin albedo (`skin.paint_brows`), not
  meshes. (Until 2026-10-06 both Colonists wore the Quaternius
  `Eyebrows_Female` mesh refitted to the brow, the male's 1.4x: at the
  character select the male's read as thick dark clumps and the female's
  were heavy at the inner end.) The bake writes each texel's surface
  POSITION (a third EMIT layer) so the painter works in metres above the
  eye: per side a stroke from `inner` to `outer` (offsets from the eye
  centre's distance to the midline), its centre line `lift` above the eye
  centre plus a parabolic `arch` peaking at `peak`, a `tilt` slope;
  half-thickness `th_in` -> `th_out`, thinned to `tip` over the last `taper`
  of its length, a rounded, feathered inner head (`head`), a ragged soft
  edge (`soft`), streaky strand noise along the hairs' growth (`strand`
  angle, steep at the inner end; at least 2 texels across -- finer aliased
  into a comb at ~3 texels/mm) and a faint `shadow` under it. `BROW_M`:
  straight (arch 1.2 mm), 8 / 6 mm thick, dark brown. `BROW_F`: 5 mm even,
  arch 3.5 mm peaking at 65 %, tapering only in the last fifth, the same
  brown a shade lighter. The freed ~650 tris went to the face (`HEAD_TRIS`
  4050). Mesh brows remain on the UBC bodies only (their own, in the
  tinted `hair` material).
- **Eyes**: MPFB `eyes/*-eye-height2-incr` (0.45 M / 0.4 F) and
  `*-eye-scale-incr` 0.15 open the lids; the eyeball sphere's radius is the
  helper's mean radius x `EYEBALL_FIT` (0.926: the helper includes a cornea
  bulge). The spheres get an azimuthal UV (front pole at the centre) and one
  512 px texture (`skin.eye_image`): pupil, striated iris in the variant's
  `eye` colour (brown M, hazel-green F) with a lighter collarette and a dark
  limbal ring, white sclera, on both `eye` and `sclera` (roughness 0.08 /
  0.18 -- distinct, or import_pack's dedup() merges them and the head's
  surface list changes).
- **Ears**: decimation weight 0.04 (`LOD_WEIGHT["ear"]`, MakeHuman's `ears`
  group), then `smooth_ears()` relaxes the ear's inner vertices
  `EAR_SMOOTH` (12) times, the outline seen from the side (vertices within
  `EAR_RIM`, 2 mm, of the side-view hull) held still. The decimated concha
  was a few big triangles steep to their smoothed normals: under a key
  light each self-shadowed whole (the shadow terminator) and shaded as a
  dark speckled triangle -- geometry, not texture (it showed with either
  map unlinked: `SHEET_STRIP`). Two passes left them; twelve clear them and
  make the bowl shallower. The painted AO carries the folds.
- **Painted skin** (`tools/bpy/skin.py`, `lod` variants only): on the
  FULL-resolution mesh, before decimation, the skin faces' MakeHuman UV
  islands are packed alone into the unit square (decimation carries the
  UVs). Per-vertex masks -- the `lips` group feathered over the mesh, warm
  nose / cheeks / ears / chin (soft blobs round landmarks found from the
  eyes), eye sockets, the lid margin (skin resting on the eyeball inside the
  front cone, feathered over the lid: the lash line), a cooler forehead and
  chin, darker cheek hollows and temples, a faint beard shadow on the male,
  and painted modelling (`MODEL`, fraction darker, warmer as skin shades:
  surfaces turned down under the jaw and the throat below them, the face
  turning toward the ears, the upper eye socket deeper at the inner
  corner, the nose's side walls, a lit centre panel with the planes darker
  toward the sides, the face below the cheekbones a shade darker than the
  brow) -- are mixed into colour attributes and
  baked with Cycles (EMIT) into a 2048 px atlas, an ambient-occlusion bake
  (10 cm reach: nostrils, sockets, ear folds) multiplied in (not across the
  lips: their seam read as an open mouth; `AO_WEIGHT` 0.95). Crisp accents
  are painted per texel from the baked position (`skin.accents()`,
  `ACCENT`): the nasolabial fold, the nose wings and nostril shadow, the
  crease under the lower lip, the mouth corners, a lit nose bridge --
  vertex masks are too coarse for them (a fold lands on 2-3 vertices).
  Loop four matched the Vanguard's face value range on the sheet (front
  close-up luminance p5/p50/p95: Colonist M 51/102/138 vs Vanguard 50/103/133).
  Then `skin.mottle()`: value
  noise over each texel's baked 3D POSITION (no seams at island cuts) --
  30 / 10 mm tonal blotches, a red/yellow hue drift, pores (0.7 mm cell,
  ~4 texels at 0.18 mm/texel: never a comb), sparse freckles on the warm
  areas (`MOTTLE`). One warm-tan default per body (skin M (0.73, 0.54,
  0.37), F (0.75, 0.56, 0.39), roughness 0.58); no tone picker. Then the
  painted hairline (`skin.paint_hairline`, `HAIR_M` / `HAIR_F`): a darker
  stubble band where hair grows, so `hair.none` reads shaved, not egg. The
  line is a height above the eyes per azimuth round a vertical axis behind
  them, where a hairline grows: M front ~61-63 mm above the eyes with a
  temple recess, a sideburn to -14 mm, an arc over the ear (no stubble on
  the ear itself), the nape at -56 mm; F a touch lower and rounder (57 mm,
  no recess, shorter sideburn, nape -51). The hair pieces are made to
  cover it, not the other way round (hair.py `reach_down`, below); until
  loop four the line sat 3 mm above the pieces' edges, ~80 mm, an undercut.
  Then the painted eyebrows (above). A tangent-space normal map is baked from the dense skin
  onto the decimated head (selected-to-active, 2 mm cage), flattened on the
  lip seam and the ears (rays there hit the wrong fold). Both maps are JPEG
  (q90) in `build/tex/` and packed into the glb; the export writes tangents
  for `lod` variants. Costs: +~0.43 MB per Colonist glb (2.13 -> 2.56 MB).
  No MPFB skin textures are used (its masks ship under the GPL with the
  add-on); everything is derived from the CC0 base mesh.
- **Gloves** (`skin.paint_glove`): the suit's gloves are what first person
  sees most. Their faces' MakeHuman UVs are packed into a 1024 px map of
  their own (the tiling fabric maps, on box UVs, are dropped for them):
  the glove colour with a worn, lighter sheen over each finger joint on the
  back of the hand (soft blobs at the finger bones' heads, facing away from
  the palm), an AO bake (finger creases, the gaps between fingers), fold
  lines across each finger joint (`skin.creases`: three ~1 mm bands square
  to the bone on the back of the hand, per texel from the baked position,
  `GLOVE_CREASE` 45 % darker) and a fine weave. No nails: the hands are gloved.
- **Texture budget** (verify.mjs): every embedded image <= 2048 px a side,
  every body glb (`char.*`, `npc.*`) <= 8 MB.
- **Hair material**: the pack's strand textures are greyscale (the pack
  tints them in its own shader; raw they draw white). `hair_material()`
  multiplies the texture (256 px) by `HAIR_TINT`, exported as
  baseColorTexture x baseColorFactor.

### Hair (`tools/bpy/hair.py`)

Hair is a worn piece, never part of a body (`hair.none` = bald). Every
glTF in the vendored "Rigged to Head Bone" folder except the eyebrows is a
style: `hair.buzzed`, `hair.buzzed_female`, `hair.simple_parted`,
`hair.long`, `hair.buns`, `hair.beard`. For each body (`BODIES`: the base
MakeHuman build -> the unsuffixed `hair.<style>`, then `@char.player`,
`@char.player.f`, `@char.ubc`, `@char.ubc.f`) hair.py:

1. builds the body's rig (human.py) and takes the head + shoulders of the
   SHIPPED body glb as the target surface (the decimated / simplified head
   the hair will sit on);
2. picks the UBC head the style was authored on (the one fewest of its
   vertices sink into: `long`, `buns`, `buzzed_female` are female);
3. decimates under 1500 tris, maps the source skull's box onto the
   target's per axis, then `refit()` (reach 4 cm: buns and ponytails keep
   their shape, the inner surface follows the scalp), nothing closer than
   2 mm to the skin;
4. on a body with a painted hairline (the Colonists), the cap-like
   pieces (`CAPS`: buzzed, buzzed_female, simple_parted) reach down over
   it (`reach_down`): horizontal rays from the hairline's axis find the
   piece's lower edge per azimuth (only hair within `LIE`, 12 mm, of the
   scalp counts -- a quiff's overhang does not hide the line under it;
   volume further out is passed over), the drop is taken from the edge's
   running maximum over +-8 deg (the ragged edge moves down whole, its
   highest points onto the target) to `HAIR_MARGIN` (5 mm) under the
   line, and the lower band is stretched down by it, fading out over
   `BAND` (30 mm, at least twice the drop); each vertex keeps its height
   off the scalp, and none is stretched below the line - `FLOOR` (8 mm)
   unless it already was (a neighbouring azimuth's drop threw buzzed's
   sideburn tips to the jaw: flaps beside the ears in game). `lift_faces` then lifts any face whose centre or edge
   midpoints dip under the skin (the buzzed crown showed scalp slivers
   through big triangles). Up to ~45 mm at the front; tris unchanged.
   `long` and `buns` hang past the line (their partings and bangs show the
   stubble as a hair root shadow); the beard is a face piece. Change the
   line or a piece: refit;
5. one mesh `hair`, material `hair`, 100 % on `head`, exported with the
   body's rig to `build/hair.<style>[@<body>].raw.glb`.

Recipes `recipes/hair.<style>.json` (`bodies`) finish them to
`hair/<style>[.<body>].glb`. The client wears hair exactly like armor:
the server's `worn` event for slot `hair` names `hair.<style>`, and
`Entities.Dress` takes `hair.<style>@<wearer>` when the manifest has it
(the unsuffixed piece otherwise). `hair.none` is a manifest row with
`file: null` and `tris: 0`; the client's registry skips rows without a
file, so wearing it hangs nothing. verify.mjs holds every `hair.*` glb to
one mesh named `hair`, every primitive in material `hair`, weights on the
`head` bone only, at most 9,000 tris.

    blender -b --python tools/bpy/hair.py [-- char.player ...|base]
    for r in recipes/hair.*.json; do node tools/import_pack.mjs $r; done

Contact sheets for any of this: `blender -b --python tools/render_sheet.py
-- out.png body.glb,piece.glb[,…] [another group …]` (EEVEE, key/fill/rim,
every group a row at the same scale with four head close-ups). Rebuilding
one body's armor without re-finishing the others:
`ONLY=<id>@<body>,… node tools/import_pack.mjs recipes/<id>.json`.

## Arm twist bones (2026-12)

Every body carries 8 more bones after the 53: `lowerarm_twist_01/02/03_<s>`
(children of `lowerarm_<s>`, at 1/3, 2/3 and the wrist) and
`upperarm_twist_01_<s>` (child of `upperarm_<s>`, by the shoulder). Without
them a hand turned about the forearm pinched the wrist to a point (linear
blend skinning: a ring between two frames twisted T apart shrinks to
cos(T/2)). `tools/bpy/twist.py` adds them (`add_bones`), moves the
lowerarm/upperarm weights onto them by position (`reweight`, at most 4
influences), cuts one extra ring mid-forearm on the decimated Colonist
(`add_rings`) and a straight suit/glove cuff ring at each wrist
(`clean_cuff`). No clip keys them (the exporter writes constant rest tracks);
the client's `ArmTwist` modifier (after HandIk) turns them each frame to 1/3,
2/3 and all of the hand's twist about the forearm, and the shoulder bone back
by half the upper arm's twist; `-uiArmTwist 0` turns it off, `log` prints the
angles. Blender renders show no twist unless the script calls `twist.pose(rig)`
after setting the frame. armor.py and hair.py add the same bones so a worn
piece has its wearer's joint list, in order; verify.mjs checks that.

## Surface textures (2026-10-01)

`tools/bpy/textures.py` paints the bodies' suit, glove and boot materials with numpy
inside Blender. Each material gets a TILING 256 px albedo and a normal map
built from one height field:

- **fabric** (gloves, boots): a weave.
- **suit**: a weave with quilted seams and stitching.

`uv_box` projects UVs in world METRES (one repeat = 0.4 m), so texel size
matches across parts. Normal strength is set per kind (`STRENGTH`). A
strong cloth weave read as zebra stripes on the first-person gloves.

Armor has its own sheets ("Armor (wearables)" below). verify.mjs stubs texture
decoding, since three.js wants a browser for images. The first-person shader samples the albedo and normal
maps too.

Self-check: `blender -b --python tools/bpy/textures.py`.

## Humanoid skeleton (own bodies, from 2026-09-30)

`char.player` is no longer a downloaded pack and no longer a stack of parts:
`tools/bpy/body.py` builds it headless in Blender (`npm run gen:bpy`, needs
`BLENDER` or `~/opt/blender/4.5.14/blender`) as ONE continuous skinned mesh
-- a stick figure of joints with a radius each, wrapped by the Skin modifier,
subdivided once, flat-shaded -- on an armature whose bones carry the contract
names, plus a separate head mesh on the same armature so the local player can
still draw its own head shadows-only. Weights are deterministic (nearest bone
segment, blended across the joint), so elbows and knees bend. The clips
(`idle`, `walk`, `sprint`, `die`) are authored in the same script as bone
rotations; nothing comes off a pack. The raw export lands in the gitignored
`build/` and the recipe feeds it through `import_pack.mjs` like any other
source; only `eye` is added there.

The joint table below is the contract every humanoid and every armor piece is
authored against -- same bone names, same joints, same metres -- so an armor
piece is another skin-modifier mesh over the same joints with larger radii,
weighted the same way, and follows the same bones. Change it in `body.py`
JOINTS and here together.

| bone | from → to (x, y, z in metres; model faces −Z, +X is its right) | parent |
|---|---|---|
| `root` | ground 0,0,0 → pelvis 0,0.92,0 | — |
| `torso` | pelvis → neck 0,1.52,0 | `root` |
| `head` | neck → crown 0,1.78,0 (own mesh; hair to 1.81) | `torso` |
| `arm.r` / `arm.l` | shoulder ±0.22,1.45,0 → elbow ±0.27,1.19,0 | `torso` |
| `forearm.r` / `.l` | elbow → wrist ±0.28,0.97,0 (hand mesh to 0.85) | `arm.*` |
| `leg.r` / `leg.l` | hip ±0.11,0.90,0 → knee ±0.12,0.50,0 | `root` |
| `shin.r` / `.l` | knee → ankle ±0.12,0.10,0 (boot to the ground) | `leg.*` |
| `eye` | 0, 1.70, 0 root mount (recipe) | — |
| `hand.r` | empty on `forearm.r`, just past the wrist; Godot makes it a BoneAttachment3D | — |

Every humanoid comes out of this one script. `body.py` RACES defines a race
as a head build plus a palette (and a default bulk): `human`, `orc` (green,
brow, tusks, ears, topknot, heavy), `robot` (box head, one visor, antenna,
chassis grey with hazard accents, no skin), `android` (pale synthetic skin,
scalp seam, lit cyan eyes, no hair). VARIANTS then picks a race per asset and
overrides palette, `bulk` (body thickness) and `shoulders` (width):

| asset | race | who |
|---|---|---|
| `char.player` | human | players |
| `npc.shopkeeper` | human, khaki, stocky | Quartermaster Vex |
| `npc.dispatcher` | android | Dispatcher Oru |
| `npc.grunt` | orc, rust jacket | camp melee raiders |
| `npc.gunner` | robot | camp ranged raiders |

All of them share the joints, bones, weights and clips, so one armor piece
fits every race.

### Armor (wearables)

Fifteen pieces, each built for eight bodies: the Scout set (light: off-white
enamel over graphite, one orange mark, a small cyan lamp), the Bulwark set
(heavy: blued steel lames, rivets), the Raider set (rust, hide, bone; lopsided on
purpose), the forged iron breastplate and the Scout pack. `docs/visual/ITEM_SET.md`
has the look.

    blender -b --python tools/bpy/armor.py -- [body...] [piece...]     # build/<id>[@<body>].raw.glb
    node tools/import_pack.mjs recipes/<id>.json                       # armor/*.glb and the manifest
    blender --factory-startup -b -P tools/bpy/armor_icon.py -- [id...] # icons/<id>.png

How it is made:

- **A field** (`armor_kit.py`: `Tube`, `Dome`; `armor_fit.py`: `Shoe`) measures
  the undecimated body round an axis or a point, takes the greatest radius near
  each spot and smooths it. A plate is laid out in (angle, share of the length)
  and stands a given height over the field, so the same numbers fit eight bodies
  and a plate is a moulded sheet, not a copy of the muscles.
- **A plate** has a worked edge (`PLAIN`, `LIP`, `STEP`, `RIDGE`, `ROLL`), cut
  corners and an open back that nobody sees. Buckles, bolts and straps come from
  the same `Part`.
- **Bones.** A hard plate rides one bone and never deforms. Lames that hang
  between two joints share them: the belly's (`BELLY`), the shoulder caps' with
  the clavicle. Gloves are the body's own hand as the game draws it, 2.5 mm larger, with its weights; a
  boot bends at the ball and the ankle.
- **Close to the body.** The arms pass a hand's width from the chest and a
  raised thigh meets the belly, so what stands far out is cut by them. A chest
  is 4 mm of carrier and 5 to 10 mm of plate over the field, the front of the
  belt is clear, and pouches hang from the hip back. A strap runs in under the
  plate that holds it (`over_shoulder`, `tuck`).
- **Cloth in the gaps** (`Fit.lining`): the neck between helmet and collar
  (`gaiter`, worn with the suit) and the shoulder under its lames (`armscye`)
  are cut from the skin the game draws, 2.5 mm larger, with its weights.
- **Names are a contract.** A part is exported as `<bone>__<part>`. First person
  keeps the parts that start with `lowerarm` or `hand`; a body build
  (`BodyBuild.Rule`) finds what it must refit by `__belt`, `__pouch`, `__abs`,
  `__chest`, `__back`, `__tasset`, `thigh_`, `__knee`. The client recolours the
  materials `armor_plate`, `armor_heavy` and `armor_trim`.
- **Textures are shared.** `armor_kit.py` paints one tiling sheet a material
  (1600 px/m; its lowest 20 mm are the worn edge, where every plate's V starts)
  and the recipes set `shared_textures`, so 120 files point at the same 26
  pictures in `tex/armor_*.png`. The import never overwrites a sheet: delete
  it first when its painter changed.
- **Budget** 9000 triangles a piece, the pack 5000: it is seen at arm's length.
  Dressing a body build costs time per vertex (`ArmorSkin.cs`).

Check the fit in motion, not in the bind pose: `test/body-review` (`poses scout`,
`poses bulwark`, `poses raider`) measures the skin that shows outside its plate
over the clips, what a player can see of it, and where one piece cuts into
another; the armed clips are posed with a real gun or sword in hand, as the
game does. The recipe's `covers` names the wearer's surfaces a piece
replaces (`legs/boot`, `head/hair`); the client collapses them.

### Undersuits

    BLENDER=blender tools/undersuits.sh [key...]     # the garments, then each pattern's item, icon and manifest row

`tools/bpy/undersuit_body.py` makes one garment for each player body
(`undersuit@char.player`, `undersuit@char.player.f`): a clean skin round the whole
body, the underclothes smoothed out, cut at wrists, neck and ankles, with the body's
weights. **Run it again when a player body changes**, as for armor.
`tools/bpy/undersuits.py` paints a pattern (`SUITS`, a 0.5 m tile) on three materials,
`undersuit`, `undersuit_trim` and `undersuit_sock`, and puts them on the item's
model, a folded pile. The client hangs the garment and gives it the item's
materials by name (`AssetRegistry.Clothe`), so a new pattern is a row in `SUITS`
and an item in `items.json`. The garment's meshes are `<body part>__under`; first person
draws `arms__under` only.

### First person

Every humanoid has `chest`, `torso` and `legs`, `arms` (both arms and hands, split along the sleeve
seam) and `head`. The client hangs a
second `char.player` under the camera and draws only its `arms`, so worn
sleeves and gloves cover them like on any body (`armor.suit.scout` and
`armor.gloves.scout` cover `arms/*`). The `fp_*` clips (`fp_idle`,
`fp_walk`, `fp_sprint`, `fp_ads`, `fp_lower`, `fp_unarmed`, and the one-shots
`fp_fire` 0.12 s, `fp_reload` 2.0 s) pose only the arms, from the `FP` table.
Tune poses with `blender -b --python tools/bpy/probe_fp.py -- ads|aim|lower|unarmed`
(run from art/): it sweeps the arm angles against a wrist target and prints
the best. The shoulders sit 0.25 m under the eye, beyond what an arm can
reach, so the client frames the result (ViewModel): the rifle by its rear
sight, empty hands by the right hand.

The long guns are built by `tools/bpy/guns.py` from the parts kit (`parts.py`):
−Z forward, `grip` in the pistol grip, `muzzle` at the barrel tip, `irons` =
their own sights, `magazine` = what the support hand pulls out on reload. A
skin is the same gun in other paint (`SKINS`). Their contact points, mounts and
the plain boxes the hands are solved on are `tools/gun_holds.py`: a grip or a
fore-end stays inside its box, or the bodies must be rebuilt. The long guns share the rifle's
`grip`→`fore` geometry, so one set of hold clips fits all of them. The
pistol's `fore` is where the support palm cups the fist (under the grip).
That is too short to steer the barrel, so the client rides the barrel
along the forearm for it. human.py builds a `*_pistol` copy of every armed
clip (`CLASSES`), and `weapon.class` picks it. Aimed, a pistol's rear
sight sits 0.42 m out (arm's length), a long gun's 0.20 m.

### Detailed items (from 2026-12-24)

`weapon.sidearm` is the first item made from a detailed source, and the way the
others follow (`docs/visual/ITEM_SET.md` has the look):

1. A reference picture in the neutral colours, one object on plain grey.
2. Tripo Studio, image to model, about 400k triangles with PBR. The source stays
   out of git (`art/vendor/tripo/`); the manifest names it.
3. `gltf-transform dequantize` (Blender cannot read the compressed export).
4. A script per item like `tools/bpy/pulser.py`: fit it to the hands' `grip`,
   cut the parts that move, name the mounts. `tools/bpy/bake_item.py` reduces it
   and bakes colour, normal, ORM and glow onto one atlas.
   What the source gets wrong (a leaning ring, no sights, nothing inside) is
   built from `tools/bpy/parts.py` and baked onto a second small atlas.
5. `tools/bpy/icon.py` for the picture in the bags. `gen_icons.py` skips textured
   weapons and attachments: it knows vertex colours only.
6. `tools/fp_sheet.sh` and look at it in the hands.

Small hard-surface things need no source. The eight attachments are built outright
by `tools/bpy/attachments.py` (all, or the ids named) from the same `parts.py`:
bevelled boxes, turned parts, cut slots and screws, in five paints whose worn
edges and dirt are computed and baked to a 1024 atlas. Exact, hollow and on the
bore line, which a generated mesh is not. Their lenses are one-sided: they shine
from the front, and the eye looks through their back.

A gun's own sights go in a node named `irons`: the client hides it while an optic
is fitted, and the scope or reflex takes its place.

A moving part keeps its origin at the gun's origin: the client sets its position
outright. The first-person material reads the metal, roughness and glow maps,
and shows a baked item at 60 % (`ViewModel.BakedTone`), because the light at the
eye is 40 cm away.

### The frontier's building kits (from 2026-12-25)

`struct.compact.*`, `struct.league.*`, `struct.assembly.*` and the shared `struct.common.*`
(measures and rules: `docs/FRONTIER.md` "The building kit").

- `tools/bpy/frontier_kit.py`: walls with doors, bays and windows, rooms, floors with stairwells,
  parapets, stairs, ramps, railings. Each helper makes the mesh and its solids together.
  `frontier_common.py` is the example (`struct.common.shed` is a work building that passes every check).
- `export()` writes `structs/<kit>_<key>.glb`, `.solids.json` beside it (solids and points, in the game's
  frame) and, over 2,000 triangles, `struct.<kit>.<key>.lod1`, a model and a manifest row of its own.
  What is drawn inside `with fine():` is left out of it. `with mark('flag'):` makes the node `mark.flag`.
- `tools/bpy/frontier_wild.py [-- piece ...]` is the kit of the small places (`struct.wild.*`, because
  `struct.field.*` is taken by the old landing field): 130 pieces. Caves are a line of cross-sections
  (`cave([(x, y, half width, height), ...])`); a cave and a bunker carry their own hill, so they stand on
  level ground. `@piece(text, (suffix, colours...), ...)` makes one piece in several colours.
- `tools/sites/places.mjs` writes the small places of the frontier (`server/data/frontier/sites/<kind>-NN.json`,
  383 files; not to be edited by hand). Each kind has four to six arrangements (`KINDS`); a place takes the one
  that fits its slope and ways best and that its neighbours do not have. `special.mjs` holds the
  ones made one by one, `small.mjs` the helpers on top of `town.mjs`, `places.draw.json` which
  arrangement and draw to take where the first stood badly. Order: `--ground` measures the bare ground (again after any
  change of the generator, the map or a neighbour's site), then without arguments all are written (or name
  ids or kinds; `-m` lists what found no room), then `--check` looks at all on the finished ground: nothing buried,
  floating or in the water, a way in from the road and to every door, people on floors, budgets.
  The checker is not part of `npm test`, as it needs Go and two minutes.
- `tools/bpy/frontier_tex.py` draws the fourteen tiling sheets (`art/tex/frontier_*.jpg`) that all of them
  share by uri; a finish tints one (`paint('Harbour concrete', 'cfc6b4', tex='concrete')`). UVs are in
  metres, and a wall sheet is one storey high. The client draws these models as imported (`pbr`).
- `tools/bpy/frontier_curve.py` is for round buildings: an outline of short straight sides (`arc`,
  `round_rect`, `crescent`, `along`), and on it `wall` with openings, `skirt` for bands, `floor` with holes
  and its boxes (`lay`), `vault`. What is drawn and what stops a body are the same planes. `card` places a
  cut-out sprig of `tex/frontier_sprigs.png` (`tools/bpy/frontier_sprigs.py`; a finish with `card=True`).
- `tools/bpy/frontier_common.py [-- piece ...]` is the field kit too: the bridges of the roads (`bridge12`,
  `truss12`, `pier12`, `shaft12`, `end12` and the same for 7 and 5 m, `walk` and `ropewalk` for people),
  Stillwater's own bridge, relay and Sail Blades, field works, ruins, tents, machines, signs and wrecks.
  A road bridge lies along Y with its deck at 0. `struct.common.flag`, `flag_pennant` and `flag_wall` are plain
  cloths in the node `mark.flag`: the client gives them the colour of whoever holds the place.
- Town greenery: `tree`, `shrub` and `crown` in `frontier_kit.py`, tufts of `tex/frontier_foliage.png`.
- A tread is at most 3.8 m long: the server looks for treads 3 m around a body. `stairs()` cuts them.
- `node tools/solids.mjs [id ...]` (part of `npm test`) walks every model on a 25 cm grid.
  `--floor=H` draws what it saw at that height. `pit(x0, y0, x1, y1)` says where a piece has no ground
  under it (a dock, a pier over water), so nobody is taken to walk there. **After any change to a kit run
  it with `--write`:** the server reads `server/data/frontier/solids/<kit>.json`, not `art/`.
- The client draws a kit in one shader (`client/godot/Game/KitTown.cs`): of a material it knows the sheet,
  colour, metal, roughness, glow and MASK or BLEND, nothing else, and no turned or scaled nodes.
- To judge by eye: `$BLENDER -b --python tools/bpy/frontier_look.py -- out.jpg [--cut 5] [--solids]
  [--eye x,y,z --at x,y,z --ev 3] struct.common.shed`. `--ground=Z` lowers the ground; under -3 it is water.

- `tools/sites/A0.py` writes the Assembly's capital (`server/data/frontier/sites/A0.json`) and
  `python3 tools/sites/layout.py A0` checks a layout: nothing overlaps, no door, bay, road or route is
  shut off, and a truck (8 x 2.8 m, turning in 10 m) gets from every bay to a gate.
  `tools/bpy/frontier_view.py -- site A0 <heights> ...` draws it from any eye.
- `tools/sites/C0.mjs` writes the Compact's capital (`server/data/frontier/sites/C0.json`; not to be edited
  by hand) on `tools/sites/town.mjs`: `pad`, `road`, `add`, `tryAdd` (puts a piece only where it fits), and
  `save()`, which refuses the same faults as `layout.py` and people who walk through walls.
  A site changes the ground it stands on: write the file, take the ground with
  `node tools/sites/heights.mjs C0 <out>` (any site), then `node tools/sites/C0.mjs --ground=<out>.h`.
  `tools/bpy/frontier_site.py` draws it on that ground (usage in the file).
- The Compact's other places are `tools/sites/C<n>.mjs`, on more of `town.mjs`: `network()` (the roads the generator
  draws there), `set` (moves a piece aside up to 3 m or reports it), `tiles`, `green`, `staff`, `walks`, `garrison`
  and `mark` (docs/FRONTIER-WAR.md "In a site's file"), `finish`. Their own buildings are in
  `tools/bpy/compact_places.py [-- piece ...]` (Beacon, Buoy, Sailbank), `tools/bpy/compact_west.py`
  (Davit, Breakers, Rime Bay) and `tools/bpy/compact_coast.py` (Low Wharf, Bell Sound, Kelp, Moraine), on top of
  the kit in `frontier_compact.py`.
- `tools/bpy/frontier_league.py [-- piece ...]` is the Kiln League's kit: 84 pieces from a foundry hall to a
  bench. A decorated `def` is a piece, its text the description; `place(lathebed, x, y, z, turn)` puts a
  small piece into a building as furniture. The basin, steps and retaining walls are made for terraces of
  4 m, the ore lift for a pit of 26 m, and the viaduct's deck follows the curve of a 5 km planet.
- `python3 tools/sites/L0.py` writes the League's capital (`server/data/frontier/sites/L0.json`; not to be
  edited by hand) and checks it, `python3 tools/sites/layout.py L0` checks it once more. The streets, the
  landing and the works are placed by hand; `plots`, `cliffs`, `yards`, `verges`, `kerbs` and `green` then fill what is
  left over, always the same way. A piece without a height stands on the ground as it is there.
- `tools/bpy/frontier_league_places.py [-- piece ...]` has what the League's ten other places need besides
  that kit: each one's landmark and works (slant hoist, stone crane, keep, saw sheds, pump hall and ponds, repair bays, a camp's tents and truck stand). `terracecut`,
  `terracenose` and `terracesteps` face a bench of 4 m; the walls of a place are `rampart*`.
- `node tools/sites/league.mjs L5 --ground=<out of heights.mjs>.h` lays such a place out, checks it and
  writes it when nothing is wrong (`--force`: also when something is). `--look=e,n,width,depth` prints the
  heights one can walk on, `#` where something stands.

### The frontier's ground (from 2026-12-25)

`tex.ground.<name>` and `tex.ground.<name>.d` are pictures with a manifest row, so that the client finds
them: `tex/ground_<name>.webp` is the colour, `_d` has the normal's x and y in red and green and the
height in blue. 1024 x 1024, tiling, from CC0 photo textures: `node tools/ground_tex.mjs [name ...]`.
The client tints them by place (`client/godot/Game/LandPaint.cs`).

### The frontier's nature (from 2026-12-25)

`flora.*` (trees, rocks: solid, measures in `NATURE` of `tools/verify.mjs` and in the world's
`flora.json`) and `veg.*` (ground cover, not solid), all in `art/nature/`, made by
`tools/bpy/frontier_flora.py` from nothing outside. They are drawn by the hundred thousand.

- **One glb an id, one mesh node a level: `lod0`, `lod1`, `lod2`** (`veg.*` has `lod0` alone). Never
  show the whole scene: take the meshes by name. `tris` in the manifest is the sum, `lods` each.
  The most: 2,500 / 500 / 100 (`flora.canopy` 5,000), `veg.*` 160. A tree's `lod2` is two crossed
  pictures from `tex/flora_far.png`; a rock's is a plain mesh.
- **Sheets** are shared by uri from `art/tex/flora_*`. `flora_leaves.png` and `flora_ground.png` are
  leaves modelled one by one and rendered from above; cut out at alpha 0.5.
- **`COLOR_0`** holds the shade inside a crown, moss and tint, as a display value. Godot 4.7.2 forgets
  to switch it on for the first surface of a mesh: set `VertexColorUseAsAlbedo` and
  `VertexColorIsSrgb` yourself, or read `pow(COLOR.rgb, vec3(2.2))` in a shader.
- **Leaf normals point out of the crown.** Godot turns a normal over on the back of a two-sided
  face, which makes black leaves. A leaf shader (`cull_disabled`) undoes it with
  `if (!FRONT_FACING) NORMAL = -NORMAL;`, and `BACKLIGHT = ALBEDO * .35` lets the sun through.
- Mipmaps of the cut-out sheets have to be made after loading (`Image.GenerateMipmaps`).
- `flora.boulder`, `flora.redrock` and `flora.mossrock` cover a ball of radius 0.5 whose middle is
  0.25 up, and stand out of it by 0.18 at most; their lower part is in the ground.
- To judge by eye: `$BLENDER -b --python tools/bpy/frontier_flora.py -- look out.jpg flora.pine
  flora.boulder*3 [--lod 0,1,2]`. `-- tex far make` rebuilds everything, `-- make flora.pine` one.
  After a change to a tree run `far` too, or its `lod2` shows the old one.

### Holding a weapon

`body.py` also exports `idle_armed`, `walk_armed` and `sprint_armed`: the same
gaits with the arms in the AIM pose: right elbow tucked with the forearm
angled across (the grip near the chest), left arm extended and swept in
(rotation about the arm's own Y is what swings it inward). Reach caps the
pose: a straight arm reaches 0.48 m ahead of the shoulder, so the fore-end
comes to the left hand, not the reverse. The pulse rifle is fitted to 0.55 m
(`weapon.pulse.json`; its muzzle is the +Z end, re-measured after the stock
led when held); after the barrel is turned onto the forearm the client
rolls it about the barrel so its top faces the wearer's up. The client plays the `_armed` variant whenever the body has
something in hand (`CharacterAnim.Armed`), and turns the weapon so its
barrel runs along the forearm: as exported, the `hand.r` mount's local −Z is
the elbow→wrist axis (measured in Godot; the bone-parented empty carries a
rotation of its own), so the weapon holder gets a 180° turn about X before
its `grip` is lined up with the hand. The turn is computed, not fixed: the
weapon's own `grip`→`muzzle` line is rotated onto the wearer's elbow→wrist
line two frames after attach (the bone attachment is not posed before the
skeleton's first update; a guessed fixed turn put the barrel vertical). Bone
x swings a down-pointing bone FORWARD for positive values. NPC archetypes
hold a weapon via `npcs.json` `primary`, replayed as `equipped` at join.
The LOCAL body holds it too (`ViewModel.Hold`): the real weapon mounted on
its hand shadows-only, in the armed gaits, so your shadow holds the gun the
way everyone else's does; the first-person rig (rifle and hands) casts no
shadow at all, since a picture for the eye that cast one put a floating gun
a metre ahead of the body. Ids match the item ids
in `server/data/items.json` (`asset` field): `armor.helmet.scout`,
`armor.suit.scout`, `armor.legs.scout`, `armor.gloves.scout`,
`armor.boots.scout`, `pack.scout`, `armor.plate.iron`, the Bulwark and Raider sets. A new race is a `build_head` branch and a RACES row; a new
humanoid is a VARIANTS row plus a recipe pointing at `build/<id>.raw.glb`.

M1 needs no ship. Vehicles are M2 — see `docs/ROADMAP.md`.

M1 adds the real player character + surface props behind these ids.

## The mob library (from 2026-10-03)

Creatures and characters from Quaternius packs, each on **its own skeleton
with its own clips** (not the humanoid rig above). The catalog is
`mobs/mobs.json` (source file, clip map, role, family scale, provenance per
pack); `mobs/CATALOG.md` is the generated, browsable list with thumbnails.

    npm --prefix art run mobs                  # everything
    blender -b --python tools/bpy/mobs.py -- mob.big.orc && node tools/mobs.mjs mob.big.orc

- **Blender pass** (`tools/bpy/mobs.py`): imports the pack file from
  `vendor/` (gitignored; mobs.json `packs` says where each came from), renames
  the clips we play to `idle`/`walk`/`sprint`/`die`/`hit`/`attack` and the rest
  to snake_case, turns the model to face -Z (every pack faces glTF +Z), puts
  its lowest rest-pose point at 0, applies the family scale (Ultimate Monsters
  is authored at toy scale), caps textures at 1024 px, measures it and renders
  `mobs/thumbs/<family>_<name>.png`. A model shipped without clips (Bestiary)
  gets them retargeted from the Universal Animation Library: same UE5 bone
  names, each bone takes the source bone's rotation relative to its rest, the
  pelvis moves scaled by pelvis height.
- **Finish** (`tools/mobs.mjs`): manifest row (rig `creature`), import_pack's
  dedup/prune into `mobs/*.glb`, and one hostile archetype per mob in
  `../server/data/mobs.json` (generated; do not edit) with the measured
  radius/height/eye height and stats from the role table, scaled by height.
- **verify**: `mob.*` budget 20k; rig `creature` requires only `idle`. The
  client falls back sprint -> walk -> idle and fells a body that has no `die`.
- **Licences**: all CC0 except the Bestiary (Quaternius Asset License v1.0:
  use in games, no redistribution of the assets themselves), committed at the
  owner's decision.

## Blender on the GPU (WSL2)

Cycles bakes (skin.py) run on the GPU when Blender can see one:
`tools/bpy/cycles_gpu.py` picks OptiX → CUDA → HIP → Metal and falls back to
the CPU with a line saying so. Under WSL2 the NVIDIA user-space libraries
live in `/usr/lib/wsl/lib`, and Blender only finds them with that directory
on `LD_LIBRARY_PATH` — the `package.json` scripts set it; a hand-run build
wants the same:

```sh
LD_LIBRARY_PATH=/usr/lib/wsl/lib $BLENDER -b --python tools/bpy/human.py -- char.player
```

OptiX is not exposed through WSL (discovery returns nothing); CUDA is.
EEVEE (the render sheets) draws through WSLg's GL and needs nothing extra.

## Colonist base studies (#225)

With Blender 4.5 and MPFB installed, run the following from `art/`.

```sh
blender -b --python-exit-code 1 -P tools/bpy/colonist_study.py
```

Open `build/colonists.blend` for the editable pair. Select a body in the
viewport and open **Object Properties → Custom Properties → Hair**.
Choose **0** for a bare scalp, **1** for Waves, **2** for Crop,
**3** for High bun or **4** for Sweep.
Each body has its own control. The change applies to viewport and render.
Unhide the armatures in the Outliner for posing.

The script renders the [front](docs/colonists/pair.webp),
[back](docs/colonists/pair-back.webp), [portraits](docs/colonists/portraits.webp),
[Crop and Waves](docs/colonists/swapped.webp),
[High bun and Sweep](docs/colonists/styles.webp),
[Sweep and High bun](docs/colonists/styles-swapped.webp), [bare heads](docs/colonists/bare.webp)
and [profiles](docs/colonists/profile.webp) as PNGs in `build/`. The first two
faces in [lineup V2](../docs/art-direction/Colonist-Lineup-v2/Revised-A-D.webp)
are the design references.

The head, neck and body share one continuous MakeHuman surface. Each hairstyle
has a fitted scalp mesh and editable Blender hair curves. The mesh is
weighted to the head bone and the strands follow that bone directly.
The Hair control switches both together. Eyes and facial details stay
with the wearer. Both irises face forward in head space. A small area
light creates the catchlights in the Cycles portraits. Use Cycles rendered view to judge strand color and
highlights. The runtime builder samples these curves for the in-game styles.
The base includes only underclothes. Reserve outer clothing, footwear,
gloves and equipment for worn items.

Keep the dense studies in `build/`. To check all 25 hairstyle combinations in the saved file, run

```sh
blender -b --disable-autoexec build/colonists.blend --python-exit-code 1 -P tools/bpy/check_colonists.py
```

### Face and hand detail for the body triangle

After rebuilding either playable Colonist, rebake the close-up geometry
from the repository root. Use Python with NumPy for the bake and Blender
4.5 for the optional comparison renders.

```sh
python art/tools/bpy/colonist_sculpt.py
dotnet build client/godot/SpaceAdventure.csproj
blender -b --factory-startup --python-exit-code 1 -P art/tools/bpy/sculpt_review.py
```

The bake reads the bind pose of each player GLB and writes two compressed
resources under `client/godot/Game`. Keep both with the game. The patches
depend on the original vertex order, skin joints and UVs. The client applies
the patches after body fitting. Athletic and Husky share one male rig and
one set of arms. The male resource stores the Athletic head, arms, eyes and
brows followed by the Husky head, eyes and brows. Curvy uses the female
resource. The preset selects the face, then the Heavy slider blends its two
soft tissue shapes. The distance LOD uses the original index buffer.
The source GLBs, embedded textures, rig and motion clips stay unchanged.

Open `art/build/anatomy/Review.html` to compare the three presets. For a
quick render of just Curvy's profile and fingers, append
`-- C Profile,Fingers draft` to the Blender command. The gallery needs a
full render for all its views.

To compare two face revisions, save both previous `*.sculpt.gz` files in
`art/build/face-review/before/` before rebaking. Run this from the repo root
after the new bake and open `art/build/face-review/Review.html`.

```sh
blender -b --factory-startup --python-exit-code 1 -P art/tools/bpy/sculpt_review.py -- BCD Front,Portrait,Profile,Features,Eyes,Mouth --before art/build/face-review/before
```

The left side shows the saved sculpt and the right side shows the new one.
Use **Drag to compare** to line up the silhouettes or **Show refined** in
that mode to see all three revised faces together. The plain clay view
removes the iris shading so you can inspect the eyelids in isolation.
Append `--out art/build/portrait-review` to keep an earlier gallery intact.
Add `--lineup` for a matching front view of all three faces in `Lineup.png`.

For the extended nose and ear review, save the previous two resources in
`art/build/nose-ear-review/before/` and use this command after rebaking.
The gallery includes both ears and separate views of the tip and bridge.
For a closer look at the nostril edges from below, add `Rim` after `Nose`
in the view list. Include `Rim` and add `Lips,Corner` for the full set
with two additional mouth close-ups and the lip comparisons shown first.
Add `Jaw,Lower,Chin` to that set to open on the lower face from the front,
slightly below and in profile.
Use a separate output folder for each comparison so
the previous renders stay available.

```sh
blender -b --factory-startup --python-exit-code 1 -P art/tools/bpy/sculpt_review.py -- BCD Nose,Bridge,Ear,FarEar,Portrait,Front,Profile,Features,Eyes,Mouth --lineup --before art/build/nose-ear-review/before --out art/build/nose-ear-review
```

#### Revival and neck seam regression

The lower neck is part of the head mesh. Its shared rim must receive the
same body fit and collar weights as the chest. The player animation library
shares the forward bend between the neck and head during the kneel.
To check this, use a disposable copy of the current client with the two
`test/body-review/PoseReview` files beside `project.godot` (remove the
`.txt` suffix from the C# file). Build that copy and point `PROJECT` at it.
From the repository root, use a separate output directory for this capture.

```sh
mkdir -p art/build/revive-test
godot --headless --path "$PROJECT" res://PoseReview.tscn -- -artDir "$PWD/art" -out "$PWD/art/build/revive-test" -builds char.player~B082008,char.player.f~C021049,char.player~D032060 -revive
blender -b --factory-startup --python-exit-code 1 -P test/body-review/poses.py -- art/build/revive-test --revive
```

This samples the one-second clip at 120 Hz including both endpoints and
checks the close-up jaw and neck for intersections and the chest seam for
separation. The regular pose and armor sweep uses its original sample list.

### Paint UVs for the body triangle

After changing a player GLB or baking the portrait sculpt, run
`python art/tools/bpy/colonist_uv.py` from the repository root and rebuild
the client. The authoring environment uses CPython 3.11, NumPy 1.26.4,
SciPy 1.13.1, Shapely 2.0.7 and xatlas 0.0.11. For a faster bake with
OpenBLAS, set `OPENBLAS_NUM_THREADS=1`.

The script writes `client/godot/Game/player.uv.gz` for Athletic and Husky
and `player_f.uv.gz` for Curvy. The client embeds these resources. Each
maps the head, ears, neck, torso, limbs, hands, fitted clothing and footwear
to one 0–1 tile. The separate eye and brow meshes keep their vertex colours.
The unwrap reserves more resolution for the head and arms. It checks both
detail levels for inverted triangles, overlapping faces and enough room
for at least eight pixels between islands at 2048 resolution.

Use Godot **UV2** for painting. The GLBs and the original UV channel
still drive clothing and the original NPC materials. `PortraitSculpt` installs the paint
coordinates after body fitting, preserving the original indices through a
table of exact vertex copies at cuts. Both detail levels share the same
island outlines. Check the Godot log for a topology mismatch after a rebake.
When introducing tangent-space normal maps for UV2, generate the matching
tangent frame first. The current tangents belong to the original materials.

The playable skull silhouette is fitted in bind space by `CrownFit` in
the Godot client. `PortraitSculpt` applies it to both head detail levels
before splitting paint seams. Hair uses the same fit when equipped. To
review the final silhouette, capture the fitted player in the client.
The source GLB and the baked sculpt alone show the original crown.

The client fits worn player meshes in `HeadgearFit`. Parted, Long and
Buns use the distant head indices to line the gaps between locks with
the same hair material. The beard follows each preset's jaw and lip
height. Long blends the tips toward `neck_01` and `spine_03`. Each
helmet covers the whole `hair/hair` slot, including secondary surfaces.

Scout and Bulwark use the underside grid of `armor_trim` and the sloping
upper row of the `armor_boot` gasket to fit the opening around the neck.
If the helmet loft changes in `armor_fit.py`, check those two boundaries
in the client. View the neck from behind during the crawl, then examine
the profile during sprint and revival. The Raider nape uses the neck
joint without the pressure seal. The client self-test checks that all
hair surfaces hide and their materials return after unequipping.

### Playable skin base colour

After the UV bake, run `python art/tools/bpy/colonist_base_colour.py` from
the repository root with the same Python environment. Rebuild the client
to embed the three 2048 × 2048 sRGB maps in `client/CharacterSkin/`.
Athletic and Husky share UVs but have distinct face sculpts and paint.
The generator samples broad colours in bind space, fills the island
gutters, and balances bilinear samples across cut edges at full size and
the first smaller mip level. It leaves the skin geometry and UVs alone.

`ColonistSkin` multiplies the UV2 map by the selected skin swatch using
the secondary colour layer on the standard material. The first-person
and near-camera shaders sample that map directly. Bare feet retain their
`boot` coverage name. Check the neck, shoulders, fingers, ankles and lip
corners with light and dark swatches after changing a map. Keep the eyes,
brows, clothes, palette factors and separate NPC materials independent.

### Playable Colonists and fitted hair (#227)

After the standard body and hair imports, run this final pass from `art/`
using the saved pair above. The checked-in player and buzzed GLBs supply
the rigs and animation tracks. Regenerate those first if starting from raw assets.

```sh
blender -b build/colonists.blend --python-exit-code 1 -P tools/bpy/colonist_runtime.py
node tools/colonists.mjs
blender -b --python-exit-code 1 --python tools/bpy/moves.py
node tools/fists.mjs
npm test
```

`tools/bpy/moves.py` adds 43 clips to the four finished player bodies, from the
Universal Animation Library: jump, fall, land, crouch, slide, roll, climb, what
the hands do, lying incapacitated, dragging and the emotes (names and lengths:
`docs/MOVES.md` "3. Clips"). It stops if the library no longer lands on the
body's own `idle` within 2 degrees, and prints each clip's height over the
ground and the pace of its planted foot.

`tools/fists.mjs` closes the empty hands (`fp_unarmed`) of all four player
bodies: thumb across the outside of the curled fingers, backs of the hands to
the eye. The builders lay the thumb through the index finger, so run it after
any rebuild of a player body; `npm test` runs its `--check` and fails when a
thumb is more than 1.5 mm inside a finger.

Blender reduces the bodies, cuts and caps the first-person parts and adds
forearm twist weights. The playable Colonists retain up to 15,000 triangles
each. Head normals are sampled from the sculpt before reduction. The exporter
embeds a 512 × 512 face texture for each head, with neutral margins so the
skin palette applies continuously across the neck. The eyes sample the same
rings as the study. Rebuild all fitted styles whenever the head changes.
The four curve grooms supply the silhouette of the wearable meshes.
Buzz Fade is generated directly against each rest head. Its hair density
texture lets the selected skin show through the temples and nape.
The Node step replaces the mesh primitives and refreshes the manifest.
Each hair asset uses its own body-specific skeleton and a single head weight.

For a Godot portrait, pass `-uiChars create -uiBody char.player -uiHair hair.fade
-uiPortrait -uiStageDrag 100 -uiShot /tmp/fade.png -quitAfter 6` to the
game. Drop `-uiPortrait` to see the full body. Set `-uiStageDrag` to zero
for a front view.

For a hair revision, run the same Blender pass and use
`node tools/colonists.mjs --hair-only` to keep the shipped body meshes intact.
Each style shares its color and normal maps across all fits in `art/tex/hair-*`.
The upper half of the atlas shades the fitted shell. The lower half supplies
strand masks for Curly Crop and High Bun and opaque shading for Waves and
Sweep. Each style uses a second surface for the blended hairline. Both surfaces
share textures and normals along their boundary. The main locks write depth.
Waves and Sweep taper to geometric tips so the character stage can apply
multisample anti-aliasing along the whole silhouette.
Waves and Sweep use the millimetre guides in `parted_locks` for the fringe,
part and curls around the ears. Each guide fans out into two curved strips
with different widths and tip lengths. Narrower strips add loose hairs.
The style seed varies the taper, twist and curl of each strip across the same
set of guides for every fit. Four texture strips vary the grain and highlights.
Keep the combined mesh within 9,000 triangles per hair piece.
Buzz Fade uses continuous transparency on the fitted shell. In Godot, inspect
the forehead, temples and crown with the portrait flags above and check that
the helmet still hides the entire piece.

## Working fabrication stations

Run `blender -b --python art/tools/bpy/workshop.py` from the repository root with Blender 4.5.
It regenerates the six machine modules, shared control pod, packed enamel texture and manifest entries.
Each cabinet ends at 0.90 m. Godot mounts the bridge at deck height, moves the tool
relative to the bed and draws live values on the fixed console. The training cabinet
takes the same fabrication hardware. Keep the original generic bench and forge props
for scenery and other production structures that use them.

## The utility shuttle

`tools/bpy/switchback.py` builds one of the four shuttles (contract: `docs/SHUTTLE.md`), bakes its
paint and cabin light on the GPU and writes its manifest row. `--maker` is `default`
(`ship.shuttle`, nobody's), `switchback`, `rivet` or `lumen` (`ship.shuttle.<maker>`). Run it from
the repository root, one after the other; `--draft` skips the bake and `--fast` bakes with few
samples:

```sh
LD_LIBRARY_PATH=/usr/lib/wsl/lib blender -b --factory-startup --python-exit-code 1 --python art/tools/bpy/switchback.py -- --maker rivet
```

The frame, cabin plan, ramp, gear and nodes are shared. What a maker changes is a function with its
name at the end (`nose_rivet`); where there is none, Switchback's `nose` is built. `COATS` gives the
paints by their role, `OPERATOR` the faction whose mark goes on the node `mark.faction`.

Judge it in the client: `-shuttleCapture /absolute/folder -shuttle ship.shuttle.rivet` writes 29
pictures of the outside, the cabin, the cockpit, seated colonists, the craft shut, the engine
nacelles tilted, the craft 60 m off, and the cockpit with its crew. Without `-shuttle` it takes `ship.shuttle`. Nacelles and
hull are baked apart, so neither carries the other's shade; the script stops if anything but the
shaft stands where a nacelle turns.

## The scout

`tools/bpy/scout.py` builds the ship for one in the same four makes (contract: `docs/SCOUT.md`) and is run
the same way: `--maker default|switchback|rivet|lumen`, `--draft`, `--fast`. It writes `ships/scout.glb` or
`ships/scout_<maker>.glb` and the manifest row. It stops if anything leaves the box of the contract.

## The freight truck

`tools/bpy/truck.py` (`--draft`, `--fast`) builds `vehicle.truck.neutral.v1`: six wheels, a cab modelled inside and
out, two cases of freight. It writes `vehicles/truck.neutral.v1.glb` and the manifest row. The seats, the eye and
the measures are the same numbers as in the truck's row of `server/data/vehicles.json`. The driver's wheel
and display are `vehicle.cockpit.v1`, hung on its `cockpit` node as in the other ground vehicles.

What these craft are made of is in `tools/bpy/craft.py`: paints by role, lamps, the drawing tools, emblems,
the bake and the export. A bake is drawn at twice the size of the atlas and halved, so slanted edges come
out smooth.

The client draws no back faces, and a Cycles picture does: a panel that is wound the wrong way shows only in
the client. Look at every make there before it is done.

The icons are made with `tools/bpy/icon.py -- MODEL.glb icons/<vehicle id>.png 42 24`.

## Sounds

`art/sfx/` holds the recorded sounds and `sfx.json`, their catalog. The
client plays them by name (`client/godot/Game/SfxBank.cs`). Both are written
by `tools/sfx.py`: change the recipe there, never the files.

```sh
art/tools/fetch_vendor.sh sfx        # the CC0 sources, once (45 MB, needs 7z)
npm --prefix art run sfx             # rebuild all; "-- shot" for some
node art/tools/verify_sfx.mjs        # part of npm --prefix art test
```

A catalog row:

| key | what |
|---|---|
| `name` | `group.sound`; renaming one is a client change too |
| `files` | the variants; the client never plays one twice in a row |
| `bus` | `Effects`, `Ambience` or `Interface`: which slider it obeys |
| `db` | gain the client applies |
| `level` | the loudness that gives, in LUFS over the loudest 200 ms; for a placed sound, at 4 m |
| `pitch` | random pitch change per play, ± this fraction |
| `range` | metres after which a placed sound is silent (40 when absent) |
| `loop` | the one file repeats, end into start |
| `sources` | the CC0 packs it was cut from, each listed in `ATTRIBUTION.md` |

Files are 16-bit mono PCM: a loop in a compressed format gains padding, and
padding is a gap. To add a sound, add its recipe and a `Play`, `PlayAt` or
`Loop` with its name; the verifier fails if either is missing. Only CC0
sources: the repository is public, so a file here is a file republished.

The `motor.*` loops are synthesized and need no sources: `-- motor` builds
them alone. Each is made on a circle at one speed; the client pitches it
(`client/godot/Game/VehicleSound.cs` says which vehicle has which).

To hear a run without speakers, `-recordAudio <file.wav>` after `--` saves
what the mixer put out, headless included.
