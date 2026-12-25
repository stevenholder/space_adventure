# Claude Code handoff — Space Adventure

Continue in C:\Users\steve\OneDrive\Documents\ChatGPT\SpaceGame\colonist-review on local branch codex/body-triangle-armor. Read AGENTS.md and check git status first. Inspect git show af23c15 for the client and server changes. Preserve existing untracked art experiments, references and ignored captures. Do not clean the working tree. Leave hands, finger weights, grips and hand animations alone.

## Goal

Finish Scout armor fit during movement across the editable lean/muscular/heavy triangle. Keep two base bodies and three editable starting builds. B Athletic is male 10/82/8, C Curvy is female 30/21/49 and D Husky is male 8/32/60 in lean/muscular/heavy order. Keep Colonist and Vanguard out of player selection and preserve NPC availability. Preserve legacy player compatibility and independent remote appearances.

## Start here

Reproduce Husky's abdomen contacts at zero-based frames 69 and 100 of the last replay. Inspect the contacting triangles from the side and underneath and distinguish visible penetration from hidden overlap. Check for floating or excessively compressed plates. Fix the local plate shape, weights or motion without limiting animation or changing the body to accommodate armor. Global offsets in either direction increased contacts in experiments. Then inspect chest and other gear contacts, especially Curvy's chest. Check visible skin against the actual coverage shader before calling a contact a visible defect.

Under client/godot/Game inspect BodyBuild.cs (build IDs, morph and Clearance), ArmorSkin.cs (weight transfer), ArmorFlex.cs (private bind transforms driven by thigh closure on male armor), AssetRegistry.cs, Entities.cs, Boot.cs, UI/Characters.cs and UI/BodyTriangle.cs. IDs encode base asset plus ~, frame letter, three muscle digits and three heavy digits. Lean is the remainder. Check server/internal/web/web.go and tests, server identity and store code for persistence and validation.

## Evidence and retest

The previous .NET build and Godot headless self-test passed. Run dotnet build client/godot/SpaceAdventure.csproj --no-restore and repeat the game self-test and Go tests after changes. Local tools are under ../station-tools. See ../self135.log and ../tests135.log.

Local evidence is in art/build/game-135/Review including Intersections.csv, Network.log, Clay.mp4, Purple.mp4 and creator screenshots. Back up the baseline before rerunning because scripts overwrite outputs. The 240 frames per preset use movement speeds recorded from three real local WebSocket clients and rendered afterward with game animation. The 210 extra poses were offline samples at seven triangle points per preset and ten poses each. No hip or thigh intersections were detected in these tests. The only targeted contacts were those two Husky abdomen frames. Chest and other armor contacts remain. This covered Scout gear only.

The review harness is local and outside the compiled project. See art/build/game-135/FinalReview.cs and FinalReview.tscn, speed.csv, numbered binary dumps, capture/ and the isolated server/ fixture. Compare fixture changes with the real server before reuse. It seeds BuildB, BuildC and BuildD with Scout gear. The test server is stopped. The scene expects client/godot/BuildReview.cs and BuildReview.tscn and a local fixture on port 29125. Keep fixture changes out of production. Local Blender scripts art/tools/bpy/measure135.py and video135.py measure and encode. These local review files are not in Git. Make the harness reproducible if continuing this work.

Retest the three clients and triangle samples, add intermediate blends and high knee poses, and verify editing, saving, reconnecting and remote appearance. Return synchronized side-by-side clay videos with and without purple bones, counts by region and preset, and any remaining limitations. Report replay and live gameplay separately. Do not deploy.
