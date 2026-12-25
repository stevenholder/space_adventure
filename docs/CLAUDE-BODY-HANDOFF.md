# Claude Code handoff — Space Adventure

Use a full checkout of [stevenholder/space_adventure](https://github.com/stevenholder/space_adventure) on branch `codex/body-triangle-armor`. Read `AGENTS.md` and check Git status first. Inspect `git show af23c15` for the game changes. Leave hands, finger weights, grips and hand animations alone. Preserve existing work. Do not deploy.

## Goal

Finish Scout armor fit during movement across the editable lean/muscular/heavy triangle. Keep two base bodies and three editable starting builds. B Athletic is male 10/82/8, C Curvy is female 30/21/49 and D Husky is male 8/32/60 in lean/muscular/heavy order. Keep Colonist and Vanguard out of player selection and preserve NPC availability. Preserve legacy player compatibility and independent remote appearances.

## State (2026-12-24)

The gear is now fitted to the built body's own skin. `ArmorFlex.cs` and the per-part offsets are gone. The old low contact counts came from crushed abdomen plates, sheared pouches and thigh guards floating 50 mm off the leg. **Raw contact counts are therefore higher now and are not the measure**: a plate that lies on a body touches it on its hidden inner face. `run.mjs poses` measures what a player can see, the skin outside the plate that covered it at rest.

Scout, 45 blends and 3 presets in 56 game-clip poses and 8 made-up ones: belt, pouches, abdomen and back never show more than 0.7 cm2 in a game clip. On the three presets the thigh guards show none.

Open, worst first:

- A raised thigh meets the belt, the front pouches and the lower abdomen plate at the top of a stride. The shipped gear on the stock body does the same.
- Two-handed swings pass the forearms through the chest and abdomen plates.
- Near 100 % heavy the thigh guards show up to 10 cm2 of skin in a sprint.
- Bulwark's back plate and Bulwark's and Raider's thigh guards show skin on every body, stock ones included; `poses bulwark` and `poses raider` give the numbers.
- Bracers, helmet, pauldrons and pack are not fitted; their overlaps are the shipped ones.
- Feet slide at gait changes, on stock bodies and builds alike.

## Reproduce from the repository root

The [test kit](../test/body-review/) includes the Godot review scene, test-only server patch, Blender measurement and encoding scripts, and [reference outputs](../test/body-review/baseline/). The game assets are tracked under art/. No files from the previous workstation are required.

Use Git, Node.js 22+, .NET 8 SDK, **Godot 4.7.2 .NET** and **Blender 4.5 LTS** (tested with 4.5.9). Live mode also needs Docker with Linux containers and free loopback port 29125. Allow network access for initial NuGet and Docker downloads. Use a graphical desktop with OpenGL support and space for an 1800 by 900 viewport. Leave the window at its initial size. Allow about 1 GB of scratch space per run plus tool caches. Executables default to godot and blender on PATH. Set GODOT and BLENDER to absolute executable paths if needed. On Windows use the Godot console executable. On macOS use the binaries inside the app bundles.

Run these individually from the repository root.

```sh
node test/body-review/run.mjs baseline
node test/body-review/run.mjs live
node test/body-review/run.mjs poses          # or: poses bulwark | raider | iron
```

- **Baseline** replays the committed 240-row speed trace with the three original loadouts, without Docker. Start here for frames 69 and 100. Compare the new report with [Intersections.csv](../test/body-review/baseline/Intersections.csv). The reference videos are [clay](../test/body-review/baseline/Clay.mp4) and [purple bones](../test/body-review/baseline/Purple.mp4). The creator screenshots are visual references only.
- **Live** copies tracked server sources into a new ignored directory, applies fixture.patch there, builds Dockerfile.server and starts a disposable guest server bound to 127.0.0.1. Never apply the patch to production. Three WebSocket clients receive BuildB/C/D appearances and four Scout pieces, send movement inputs and sample remote velocities. The clients disconnect before Godot renders the recorded animation. Live timing can change the contact frames. The fixture bypasses real account persistence. Test saving and reconnecting separately on the unmodified server.
- Both commands build a private copy of tracked client files using current working-tree contents. Add new source files to Git before testing them. Results go in a fresh art/build/armor-*/output directory printed at startup. Review/Godot.log should contain COMPLETE. Check both VERIFY lines for 240 frames at 1800 by 900, 24 fps. Review/ contains Clay.mp4, Purple.mp4, contacts.csv, grid.csv and Intersections.csv. The capture directory contains PNGs. The numbered binary files contain baked geometry. Rerun either Blender stage with `blender -b --factory-startup --python-exit-code 1 -P test/body-review/measure.py -- OUTPUT_DIRECTORY` or substitute video.py. Supply the printed output directory.
- The combined CSV contains 720 replay rows and 210 additional offline poses. Both modes label the original movement section Multiplayer replay. Each grid block samples ten poses at one of seven blends (corners, edge midpoints and near-center). Frame 0 through 9 in each block are sample indices. This is a sampling test. It does not cover every blend, outfit or action.
- **Poses** is headless and takes under a minute: 45 blends and the presets in 64 poses each, one CSV per build and a summary table. Poses named POSED (squats, bends, twist, high knee) are made for the test; the game has no such clips.
- Counts are intersecting triangle pairs between the baked body and each equipment group. Shader-overridden surfaces are skipped. Hidden overlaps can remain. Inspect the silhouette and coverage in motion. CONTACT lines flag belt, pouches, abdomen or thigh hits for review. Successful completion means the measurements and videos were generated. It does not require zero contacts.

## Reference findings

The reference in baseline/ is the old fit: 18 and 32 abdominal triangle pairs on Husky at frames 69 and 100 and no other targeted contact across the 930 rows. The same replay with the present fit is in [fitted/Intersections.csv](../test/body-review/fitted/Intersections.csv). Report live networking and recorded playback separately.

For production code checks run `dotnet build client/godot/SpaceAdventure.csproj`, then `godot --path client/godot --headless --quit-after 240 -- -selftest -artDir ABSOLUTE_PATH_TO_ART` with the actual art directory. With Go 1.26 installed run `go test ./internal/web ./internal/store ./internal/server` from server/. These checks are separate from the review runner.
