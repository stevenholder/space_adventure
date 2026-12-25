# Copper comparison · #367

Use a separate local output folder outside the repository. Keep the cleaned Tripo study private pending provenance and redistribution review. The commands below assume Blender 4.5, Godot 4.7.2 .NET and the repository root. Replace SOURCE and OUTPUT with absolute paths. OUTPUT must be dedicated to this review.

```sh
blender --factory-startup -b SOURCE/Copper-Review.blend --disable-autoexec --python-exit-code 1 -P art/tools/bpy/copper_preview.py -- OUTPUT
node art/tools/copper-preview.mjs OUTPUT
dotnet build client/godot -m:1
godot --headless --path client/godot --import
godot --headless --path client/godot -- -artDir OUTPUT/lod0 -selftest
godot --path client/godot --resolution 1280x720 -- -copperReview -artDir OUTPUT/lod0
```

Repeat the last command with original, lod1 and lod2. Inspect near, rear, approach and depleted PNGs in each folder. Use the same renderer for all runs. For normal gameplay use the usual client arguments with `-artDir OUTPUT/lod0` after the Godot argument separator. Omit the override to return to the shipped assets. Regenerate after a checkout move or art update because the manifests reference local files.

The input is the repaired scene with three Copper LOD objects. The exporter fits each axis to the original envelope, preserves the ore node and Rocks material names and packs the linear roughness and metalness channels. The procedural bump needs a separate bake. Each standalone GLB carries its own textures for independent testing. Do not load all three as a production LOD chain without sharing textures and profiling.

The offline scene uses the game registry and sun adjustment with a neutral floor and fixed ambient light. It mirrors the depleted visual rule. Test actual node placement, resource state, interaction and respawn separately in #368. No server or default manifest changes are required for the comparison.

## Playable terrain

Put the local top-handle Rivet.glb alongside the three exports and append `--field` to the Node command. Run the playtest driver with `-artDir OUTPUT/original` and `test/playtest/copper-review.pt`. Use an isolated server on the test world (`SA_WORLD=../test/world`), normal timing, a post-training character with 1154 Mining XP, a Mk II drill and scout gloves. The local preview replaces the drill appearance only. Keep this override separate from normal play.

The readytool command keeps the housing below the hand between channels. The copperviews command cycles the visible models under the same entity and saves four frames per stop. A is the baseline, B through D are the 5000, 2500 and 1000 triangle meshes. The player and server continue running between frames. Check approach, ready, drilling, yield messages, final channel and countdown. Expect four grants of two copper ore each and a total gain of 240 Mining XP. A countdown alone cannot establish that the node actually respawns. This comparison does not choose distance thresholds or measure frame cost.

## Compare the grip on the player skeleton

Add RivetSolo.glb (approved glove), RivetRig.glb (tool only) and spent-0.glb through spent-2.glb to the field inputs. Run the overlay command with `--rig`, which includes the field setup. Both tools need matching transforms, a muzzle, MiningButton and Charge0 through Charge6. The glove also needs ThumbPress. Keep the source art and recordings outside the checkout.

Run `test/playtest/copper-rig.pt` on the isolated fixture with `-artDir OUTPUT/lod0` at 1920×1080. Match beforeN and afterN PNGs using the copper-frame timestamps. The approved glove and player skeleton alternate live, so flashes and HUD ticks can differ slightly. Capture stops at seven seconds or 300 half-resolution frames. Check thumb contact, curled fingers, the beam endpoint, progress strips and release after depletion. Expect eight ore over the full run.

The pose targets char.player. Check wrist armor fit, other body proportions and finger intersections before promotion. The preview does not ship the models or change mining authority.

## Offline copper budget comparison (#368)

Use a dedicated local output directory outside the repository. Start with the Blender export above. The budget overlay needs only the three copper exports. Use the **original** folder for all four runs so the baseline keeps the shipped mesh. Run each command in a fresh process on the same hardware. Repeating a case replaces its CSV.

```sh
node art/tools/copper-preview.mjs OUTPUT --budget
dotnet build client/godot -m:1
godot --headless --path client/godot --import
godot --headless --path client/godot -- -artDir OUTPUT/original -selftest
godot --path client/godot --resolution 1920x1080 --disable-vsync -- -artDir OUTPUT/original -copperReview -copperBudget
godot --path client/godot --resolution 1920x1080 --disable-vsync -- -artDir OUTPUT/original -copperReview -copperBudget -candidate
godot --path client/godot --resolution 1920x1080 --disable-vsync -- -artDir OUTPUT/original -copperReview -copperBudget -dense
godot --path client/godot --resolution 1920x1080 --disable-vsync -- -artDir OUTPUT/original -copperReview -copperBudget -dense -candidate
node art/tools/copper-budget.mjs OUTPUT/original
```

Boot loads the normal client registry in the offline review scene. Each run disables the frame cap, warms up for 90 frames and records 480 samples moving toward and away from a single deposit or a 7 by 7 grid. Near, mid and far columns count placements in distance bands, including offscreen deposits. The candidate shows the 5000, 2500 and 1000 triangle meshes at camera distances below 6 m, from 6 to below 12 m, and from 12 m onward. These hard switches are experiments. All three meshes stay resident in candidate runs. The overlay builder checks the embedded base color and packed material maps byte for byte. The two lower review tiers skip texture import and use the first material. The benchmark checks material identity across all tiers and instances. Individual standalone lod folders remain self-contained. A missing candidate aborts the comparison.

Frame intervals include logging and process scheduling. GPU time is the viewport measurement and may lag a frame. Draw calls and primitives cover the whole scene. Memory is peak renderer texture and buffer usage, not process RSS. Repeat before drawing conclusions. The results do not establish rights, gameplay fallback, live mining, depletion, respawn or visual transition quality. Keep the shipped default while those checks remain open under #368.

### Live mining cycle

Use the budget overlay with the normal client playtest driver and an isolated server on the test world (`SA_WORLD=../test/world`). Use a post-training character with 1154 Mining XP, a Mk II drill and scout gloves. Keep the default time scale and use an unused port. Include these client arguments after the Godot argument separator alongside your local server and test character options.

```sh
-artDir OUTPUT/original -playtest test/playtest/copper-cycle.pt -playtestDir CAPTURES -traceRoute
```

Allow at least four minutes and use a fresh character for each run. Check for no failed steps, the same copper entity with 4, 3, 1, 0, 4 and 3 yields, the depleted countdown, renewed drill prompt and a successful post-respawn reward. Inspect A through D at ready, mining, depleted and respawn. A is the existing model and B through D exercise all shared-material candidates on the same entity. This is a visual override during captures only. The server continues to own the resource, rewards and respawn.
