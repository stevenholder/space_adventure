# Larch Ridge | Forest V4 handoff

This closes standalone visual exploration. Both densities are accepted for this footprint. Use 250 as the open woodland reference and 500 for thicker stands, with the same clearings and existing first 250 trees. These are totals across the test area, not a per-cell budget. No game branch is modified.

## Move to the playable client

Track work under https://github.com/stevenholder/space_adventure/issues/366. PR 380 merged the offline copper comparison, not a default world replacement. Verify current main before starting. PR #380 shows the Godot 4.7.2 .NET client using Game/Boot.cs, Game/CopperReview.cs and Game/AssetRegistry.cs. Use its normal asset manifest and opt-in overlay workflow for the first comparison. Do not replace Boot with this test scene.

1. Close the outstanding checks on #367 and #368. Load a real deposit and test the three LODs, resource identity, mining and depletion at the same location with and without the overlay. Record frame times with the actual player, HUD and tool.
2. Under #369, bring one seeded patch into playable terrain. Load Tree0/1/2, shared maps, shader inputs and shadow proxy together. Use the terrain height and resource IDs from the game. Keep harvestable state separate from render batches. The test scene uses one Plant.glb, so still validate all plant LODs, independent fruit/tint, placement, harvesting and regrowth in the client. Test both counts on a matched area.
3. Under #372, use the five GLBs for look and animation reference. Each contains a named V4 rig track and a separate shape track. Use the rig for the staged reaction. Separate root motion, normalize bind offsets and validate six-foot contact, calf scale, all five behaviors and blends before driving them from authoritative wildlife state. Verify staggered response, recovery and multiplayer agreement. Avoid double-applying movement.
4. Run the combined route in #373 with the other component tasks complete. Keep results attached to the production epic. No more standalone forest renders are needed for this handoff.

## What is in the capture

The camera descends the ridge, slows, then narrows from 66 to 52 degrees to watch four adults and one juvenile. All five rig clips were exported from Inlet-Motion-V3.blend with simplified coat materials. Their starting poses hold until 10.8 s, then the authored reaction plays at 0.87 speed. The ground under the group is locally leveled. There is no AI, network simulation, foot IK or interactive harvesting. The nearby tree shader adds vein detail to blade geometry, tiled bark detail and darkened roots. A per-vertex canopy mask blends mottled moss and darker soil. Fallen leaves, branches, grass, medicinal plants and copper are scenery.

## Reproduce

Use Godot 4.7.2 .NET with Vulkan. Keep the authorized Forest V4 input pack outside the repository. From this directory, run the following with the private game folder and a new destination outside the checkout. The script verifies all 16 files against inputs.json before staging. No asset download is performed.

    node stage.mjs PRIVATE_GAME_DIR NEW_RUN_DIR
    cd NEW_RUN_DIR

The approved GLBs are the pinned playback inputs. To inspect the original export process, open the private Inlet-Motion-V3.blend with Blender 4.5 in background mode and pass --disable-autoexec --python-exit-code 1 -P export.py -- NEW_EXPORT_DIR. A new export may differ from the pinned files. Check changes before updating hashes.
 Use the hardware renderer. Use the following commands for pass 1, reverse their order for pass 2 and use the original order for pass 3. Change the trailing run number each time.

    godot --path game --resolution 3840x2160 --disable-vsync --audio-driver Dummy -- multi-250-2160-1
    godot --path game --resolution 3840x2160 --disable-vsync --audio-driver Dummy -- multi-500-2160-1
    node metrics.cjs

For recording create frames250-2160 and frames500-2160 folders alongside game. Pass movie-250-2160 and movie-500-2160 in place of the multi arguments. Each produces 480 JPEGs for 20 seconds at 24 fps. For comparison create framesCompare, install sharp locally and run node compare.cjs. With all frames present, run Blender 4.5 in background mode with -P encode.py -- 250-2160 500-2160 Compare.

The 3840 by 2160 viewport was verified in Godot. Measurements used Forward+, TAA, SSAO and a GeForce RTX 5090. Each test warms up for 90 frames and samples 480 frames uncapped, advancing camera time by 1/24 s per frame. Each row pools 1,440 frames. GPU time is measured viewport time. Frame p95 uses wall time between rendered frames. The comparison labels are aggregate measurements from runs separate from recording. The camera and layout changed from V3, so differences from V3 cannot be attributed solely to wildlife or shading.
