# Playable visual slice | From salvage to a working base

> **History (2026-12-24).** This plan was made for the old 150 m starter planet,
> which Haven replaced (#193, #357). Its tracker #165 and most of the issues
> named below are closed. The opening on Haven is observed in
> [#166](https://github.com/stevenholder/space_adventure/issues/166); do not start work from this page.

[Game tracker #165](https://github.com/stevenholder/space_adventure/issues/165) · [First observation #166](https://github.com/stevenholder/space_adventure/issues/166) · [Coordination intake #40](https://github.com/stevenholder/sunward-coordinator/issues/40) · [Game roadmap](../ROADMAP.md) · [Visual roadmap](ART_ROADMAP.md)

**Starting state — unverified.** The current build feels rough. First find out where a new player stops making progress. The goal is one satisfying journey on the existing starter sphere. A player salvages scrap and builds a tool, earns an upgrade, survives a fight and turns a rover load of ore into armor. They can explain what changed and what they want to do next.

## First playtest

QA gives a fresh player one goal, “Get equipped for your first trip.” Leave normal onboarding on. Keep this route sheet with the observer. Use an isolated test server, a fresh character and fresh local tutorial state. Record build, seed, input, viewport and settings. No debug grants or prior inventory on the acceptance run.

Log time to first useful action and first worn upgrade, wrong turns, retries and help requests. At the first hard stop, save a short clip and actual inventory, mission and equipment state. Mark downstream steps untested. Assisted diagnosis goes in a separate run. A failed observation can close #166 with useful evidence. It leaves the route open.

Triage in this order. First address lost or duplicated progress and hard stops, then misleading prompts, missing feedback and needless repetition, then finish surfaces. If the player cannot find the wreck, test its sightline and interaction cue before improving its textures. Change one cause and replay the failed step and the route leading to it. Record costs and timings before setting targets.

## Playable checkpoints

The observer follows the [game rules](../GDD.md). (The FIRST STEPS card these steps came from went with the old planet, #357.) These checks sample phases 29–33. They do not change recipes, rewards or tutorial progression.

| Checkpoint and lead | Player action | Required evidence before advancing |
| --- | --- | --- |
| 1 · First upgrade — QA and gameplay | Salvage 10 scrap at the wreck, craft and equip the Crude Drill, extract iron and carbon, get paid at Vex and wear Scout gear. | Show material, tool, credit and equipped-slot changes. Rejoin and check retained gear. Repeat with a second fresh player without coaching. Compare actual progress with #157 and triage #137. |
| 2 · First fight — gameplay and animation | Make steel at the forge, obtain the Pocket Pulser, complete Pest control and repair gear. | Show target, hit, damage, payout and repair feedback. Check that early repair cannot hide a skipped fight. Inspect aim, reload and recovery in motion. |
| 3 · Working base — gameplay, frontend and QA | Place the workbench and storage. Load the rover, drive home and unload. Link input and output chests to a smelter, queue ingots, leave and craft armor from the output. | Reconcile quantities, XP and ownership. Check a second client's view of shared cargo. Try missing input, full output and recovery. Exercise restart and pickup cases from #162 and #163 on an isolated fixture. Viewing a populated hold alone proves no haul. |
| 4 · Integrated review — QA and art | Repeat the connected journey on one candidate build. Fit a compatible attachment and inspect the Pulse Rifle. Drive and walk the route at night. | Capture the same loadout in first and third person, demonstrate attachment fit, readable interactions, rejoin and a clear route. Attach measured comparisons and independent review to #165. |

Use a clearly marked equipped fixture for asset and pose inspections if prerequisites are lengthy. Keep it separate from new-player evidence. Full party progression, markets, planetary travel and new wildlife stay on their existing tracks. Phase 34 work can continue independently.

## Visual production on the route

Start with existing models and functional placeholders. For each replacement, compare a simple shape in Godot first. Keep editable Blender sources or reproducible generators, document provenance and export GLBs against existing IDs, bones, grips and sockets. Reuse compatible animation clips and use authored poses or runtime IK for contact. Review in motion before making variants. Follow the [art bible](ART_BIBLE.md) and [asset contract](../../art/README.md).

| Existing work | Minimum representative set | Review question |
| --- | --- | --- |
| VIS-02 · #140–143 | Pad to relay in daylight and night, one vegetation cluster, wreck, ore and carbon | Can a player see the next usable object and reach it on foot and by rover? |
| VIS-03 · #144 with #132–135 | One finished colonist, civilian suit and Scout layers, drill, Pulser, Pulse Rifle and one attachment | Do hands meet grips, limbs clear gear and the sight stay usable? Repeat fit checks across all four supported bodies. |
| VIS-04/05 · #145–146 with #136 | Actual HUD, inventory, tool and recipe icons, remapped prompts and damage feedback | Can the player see costs, blocked actions, focus and results at 720p, 1080p and ultrawide? Check HUD brightness controls and icon readability at 24 and 48 px. |
| VIS-06/07 · #147–148 | One habitation bay, bench, forge, linked storage and smelter | Are idle, active, unlinked and blocked states distinct? Repeat navigation with objective markers off. Keep interaction space clear. |
| VIS-08 · #149 | One utility rover using the existing vehicle.rover.v1 seat and cargo contract | Are driver and passenger views usable, wheels grounded and cargo accessible loaded and empty? |

**Scope decisions to resolve at planning.** The current tool is tool.drill. Give the separate multitool a specific use and existing action to demonstrate before modeling it. If it requires new gameplay, open a scoped design decision and record an explicit deferral or approval on #165. Do the same for any missing habitation or equipment functionality. Keep these gaps visible in the final review. A drill alone does not demonstrate a multitool.

## Evidence and coordination

- **Preserve the existing lighting handoff.** Check [the #141 refresh assignment](https://github.com/stevenholder/space_adventure/issues/141#issuecomment-7892636515) and [#142 lighting comparison](https://github.com/stevenholder/space_adventure/issues/142#issuecomment-7892586384) before scheduling captures. The closed issue and merged recorder alone cannot establish trial results. Use the assigned revision for that study. Capture a fresh control for the integrated candidate if the build changes. Start #143 after the lighting decision.
- **Measure separately from play.** Use the [recorder](../../tools/vis_baseline.gd) and VIS-02 brief. Match seed, poses, FOV, renderer, hardware, resolution and settings. Compare low and normal separately. Repeat two warmed 60-second runs per condition without taking screenshots during timing. Report median and p95 frame times, draws, triangles and memory where available. Label software rendering and missing metrics. Compare day/night and HUD on/off captures separately. Investigate repeatable regressions before expanding production.
- **At each existing planning review**, update #165 with the first failing step, linked issue and owner, evidence, next permitted action and dependency. Start with #166. Reuse existing issues and assignments. For uncovered work, split by owner and define one observable result per issue and PR. Keep the tracker out of worker dispatch. Check the actual repository, issue number and revision before acting.
- **Coordinator boundary.** Use [the existing sequence](https://github.com/stevenholder/sunward-coordinator/blob/main/docs/ROADMAP.md). Preserve OPS-23, OPS-24, OPS-25 and the reserved #161 crafting pilot. Manual game QA can proceed independently. Hermes consumes reports. Game workers own builds and verification. No automatic claim, live dispatch, merge, schedule change or deployment follows from this plan.
- **Review each change.** Follow [repository checks](../../AGENTS.md) and the [handoff](../HANDOFF.md). Run asset verification for assets, applicable Godot gates for client work and pose sheets plus motion review for first-person changes. Include the issue, exact tested commit, checks, capture links, remaining defects and rollback in each PR. Retest affected steps on the integrated revision.

### Planning update template

| Build and run | Furthest verified action | First blocker or unknown | Issue and owner | Evidence and next action |
| --- | --- | --- | --- | --- |
| Pending baseline | None observed yet | First unassisted route unknown | #166 · QA, unassigned at planning | Record an attempt and link the first failure or completion on #165 |

**Exit decision.** Review the integrated run and performance evidence with an independent reviewer. Hold for lost progress, an unexplained progression skip, required coaching or an unresolved route blocker. Record accepted visual compromises and deferred work with owners. The owner decides whether to expand production. Merging this plan does not complete the slice.
