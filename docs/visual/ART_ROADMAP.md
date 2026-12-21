# Sunward Divide • Visual production roadmap

[Art direction](ART_BIBLE.md) · [Brand](BRAND_GUIDE.md) · [Setting](WORLD_BIBLE.md) · [Factions](FACTIONS.md) · [UI](UI_DESIGN_SYSTEM.md)

**Baseline 1, 20 December 2026.** VIS numbers track milestones within these documents. GitHub ART-01 through ART-05 already refer to [#132](https://github.com/stevenholder/space_adventure/issues/132), [#133](https://github.com/stevenholder/space_adventure/issues/133), [#134](https://github.com/stevenholder/space_adventure/issues/134), [#135](https://github.com/stevenholder/space_adventure/issues/135) and [#136](https://github.com/stevenholder/space_adventure/issues/136). Keep those issue names and owners. VIS-01 covers the creative work previously called ART-01 in discussion.

## Sequence

Use the [playable starter slice](PLAYABLE_SLICE.md) to review VIS-02 through VIS-08 together. The first QA observation is [#166](https://github.com/stevenholder/space_adventure/issues/166). Track progress and evidence on [#165](https://github.com/stevenholder/space_adventure/issues/165). Preserve existing owners and dependencies, including the separate lighting control. The pass covers one representative set. Broader kit work remains in its original issues.

VIS-01 delivers documentation and five concept references for review. The remaining milestones are proposed work. Owner columns indicate module responsibilities, with assignment tracked in GitHub.

| ID | Outcome | Lead and dependency | Evidence to close |
|---|---|---|---|
| VIS-01 | Shared visual baseline | Docs | All six guides resolve, five reference files open, scope reviewed |
| VIS-02 | Light, atmosphere, terrain and vegetation | Frontend and art, after 01 | Matched pad, forge, ridge and night captures, performance comparison, radial terrain checks |
| VIS-03 | Pulse Rifle and Pocket Pulser | Art, coordinate #132–135 | Four-body pose sheets, grip and attachment comparison, motion log, manifest check |
| VIS-04 | HUD, inventory and menu | Frontend with brand masters | Separate controls and scenery, remapped prompts, contrast and focus checks at three aspect/size cases, #136 review |
| VIS-05 | Resource and component icons | Art and frontend, after 04 slot sizing | Map recipe identifiers to icons, review at 24 and 48 px, list fallback coverage |
| VIS-06 | Bench, smelter and storage | Art with frontend state hooks | Distinguish idle, working and blocked, play from linked chests to crafted armor |
| VIS-07 | Starter settlement | Art and frontend, after 02 and 06 | Navigate from pad with markers off, verify clear approaches and uninterrupted rover travel |
| VIS-08 | Rover and vehicle kit | Art with frontend | Driver and passenger sightlines, cargo access, wheel contact and seat checks |
| VIS-09 | Faction identifiers and architecture | Art with Phase 34 owners | Three readable monochrome emblems, marker and flag swaps, unchanged outpost collision |
| VIS-10 | Planetary biomes and contested territory | Art with Phase 35 spec | Distinct skyline per world, readable front line and scaled performance captures |

The sequence sets priorities. Coordinate the three marker glyphs now with [#120](https://github.com/stevenholder/space_adventure/issues/120) and the capture states with [#121](https://github.com/stevenholder/space_adventure/issues/121). The full building kit can follow later. Keep [planet planning](https://github.com/stevenholder/space_adventure/issues/128) and [lane planning](https://github.com/stevenholder/space_adventure/issues/129) under the gameplay roadmap.

## First implementation brief • VIS-02

**Goal.** Make the current relay route legible in daylight and shadow while preserving collision, spawn placement and movement. Reference the [approved frontier](reference/frontier.webp). Review the previous [capture index](https://github.com/stevenholder/space_adventure/tree/bc45d7e00899a88d87a935d2270a30c3b0791eac/docs/visual-review) for framing. Re-record a baseline on the current build.

1. **Capture baseline.** Record seed, position, aim, FOV, resolution, settings, hardware and build. Capture pad toward relay, workshop in shade, forge against sky and terrain on the opposite hemisphere. Repeat at night. Walk the same 60-second route twice after warm-up.
2. **Light and sky.** Frontend owns environment configuration. Art owns palette and material inputs. Compare key, fill and exposure with unchanged geometry. Check that horizon and shadows follow local up at both poles.
3. **Ground and foliage.** Add slope-driven variation and deterministic, decorative clusters. Clear interaction radii and traversable paths. Check distance transitions while driving. Keep ground sampling and the wire format unchanged.
4. **Review.** Repeat the route with identical settings. Record median and p95 frame time, draw calls, triangles and memory. Identify unmeasured values. Show a side-by-side with HUD on and off. Flag any repeatable regression with a proposed adjustment before expanding the scene.

Submit separate issues for changes with different file owners. A lighting-only change can be reviewed before foliage lands. Keep current settings reproducible for rollback.

## Shared delivery rules

Read current root AGENTS.md when present and [module ownership](../../.omp/AGENTS.md). Check current issues, claim one task and branch from the agreed integration head. Use one PR per issue and include documentation, evidence and any unverified assumptions. Coordinate edits to shared contracts before implementation. A review branch does not authorize a merge or deployment.

- Asset changes require source and license records, reproducible generation and `npm --prefix art test`.
- Client changes use the applicable Godot checks, including `make godot-gate godot-test`. Paired simulation work also needs conformance. Use `make fp-sheet` and motion captures for first-person changes.
- Run integration gates according to the current [handoff](../HANDOFF.md) and repository instructions. Use isolated test ports. Never use the owner's 18080 cluster for local harness work.
- A concept still establishes intent. Runtime approval requires actual Godot captures and motion where relevant. Record the reviewer, build and remaining defects.

**PR evidence template** — issue and scope • base and head SHA • source provenance • changed paths • capture settings • before and after • measured cost • checks run • known limitations • rollback.
