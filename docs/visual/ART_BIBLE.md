# Sunward Divide • Art bible

**Visual baseline 1 • 20 December 2026**  
Working title • Stylized Frontier Realism • [Production roadmap](ART_ROADMAP.md)

![The view from the pad, looking past a field workshop and forge toward the relay](reference/frontier.webp)

## The view from the pad

A new arrival should find the workshop by its raised wrench sign, the forge by its warm aperture, and the relay by its mast. Turn off the objective marker and check the view again. If the route disappears, fix the landmarks before adding more HUD.

Keep the sunrise warmth, believable equipment and clear color blocks of Aerospace Frontier. Borrow the strata, wind-shaped grasses and distant ridges of Alpine Frontier. The broad forms should read at a run. Reserve small details for things the player can approach or hold.

## How to use this set

| Decision | Source |
|---|---|
| Name, logo, key art, menu | [Brand guide](BRAND_GUIDE.md) |
| Setting, timeline and story limits | [World bible](WORLD_BIBLE.md) |
| Faction identifiers and silhouettes | [Factions](FACTIONS.md) |
| HUD, interactions and screen states | [UI design system](UI_DESIGN_SYSTEM.md) |
| Work order, ownership and review evidence | [Art roadmap](ART_ROADMAP.md) |

The five WebP images in reference/ are AI-generated concept art approved for visual direction. They are outside the runtime asset pipeline. Keep them out of game imports and the CC0 manifest. Build original geometry, lettering and icons or use documented CC0 sources under the existing project rules. Approval covers the look. The depicted geography, equipment specifications, controls and numbers are illustrative.

[Game design](../GDD.md), [architecture](../ARCHITECTURE.md), [protocol](../PROTOCOL.md) and [asset pipeline](../../art/README.md) govern implementation. Where older style rules conflict, submit a scoped design amendment with the first affected change. The working title does not change paths, save identifiers or network names.

## Approved visual decisions

Use the [art archive index](../art-direction/README.md) to find approved frames and comparison studies. The guides here govern production. Earlier iterations remain available for comparison. Generated references stay outside runtime imports and the CC0 manifest.

- **Manufacturers.** Rivet Works uses graphite frames and ochre industrial shells. Lumen Instruments uses smooth pearl panels and teal accents. Switchback Cooperative uses exposed bracing, red panels and canvas. Maintain compatible attachment locations across manufacturers. Keep [faction identity](FACTIONS.md) independent of equipment styling.
- **Characters and equipment.** Use V2 colonist proportions and faces. Preserve the separate undersuit, clothing, armor and carrying layers. Keep attachment silhouettes legible on each build.
- **Interaction.** Use [Inventory V8](../art-direction/Frontier-Inventory-v8/Approved.md) for compact default density, independent character panel visibility and containers that retain their contents. Preserve independent reticle brightness and a manual HUD brightness override. Follow the [UI design system](UI_DESIGN_SYSTEM.md) for control placement and contrast.
- **First person and flight.** Follow [the approved framing and Switchback references](../art-direction/flight/README.md). Keep hands in contact with real grips. Give single-seat craft a direct boarding action and larger ships a continuous walking route to the pilot seat. Allow compatible cabin modules to be placed independently while preserving crew and cargo access.
- **World readability.** Show resource depletion, animal intent and hazard activity through physical changes. Preserve visible consequences such as a collapsed ledge. Use [the five approved approaches](../art-direction/Frontier-POI-v2/Approved.md) to judge landmark silhouettes and paths without markers. Validate actual distances, movement and visibility in Godot.

## Environment pass

1. **Light.** Stage a warm key and cool skylight. Retain a readable face under the awning, tread in rover shadows, and a dark outline around active forge metal. Lock exposure for comparisons. Check silhouettes looking both toward and away from the key.
2. **Sky.** Give the ringed world a sunlit edge consistent with ground shadows. Use a sparse star field above the atmosphere. Keep the brightest horizon away from objective text. Tune atmospheric depth per world.
3. **Ground.** Use slope and elevation to transition from grass to soil to exposed strata. Run wheel tracks between destinations and taper them at traffic edges. Group blue curled ferns near shelter. Expose copper seams through local rock. Reserve strong glow for active equipment.
4. **Scale.** On Haven (1,500 m radius), test at player eye height and around the far side. Derive up from radial position. The ground falls out of sight about 71 m away. Mountains in the painting are a larger-world reference. Preserve terrain sampling, collision, harvest nodes and the sky/ground boundary.
5. **Settlement.** Anchor machinery to footings, route service lines along edges, and leave interaction and rover approaches clear. A chest should be identifiable closed, open or in shadow. Keep the starter relay neutral.

## Material and modeling rules

| Surface | Build the impression with | Avoid |
|---|---|---|
| Painted shells | Warm ivory planes, graphite seams, restrained edge bevels, fasteners at access panels | A noisy scratch layer across every face |
| Load-bearing metal | Dark steel, wear on handles and steps, broad highlights | Uniform chrome or pure black cavities |
| Suits | Woven joints, flexible seals, hard plates over limbs, gloves shaped around tools | Identical gloss on fabric and armor |
| Power and heat | Small cyan cell windows and amber furnace cores, shape changes when idle | Emission that erases nearby controls |
| Terrain | Large landforms, medium rock clusters, sparse fine breakup along paths | Repeated noise or grass covering pickups |

## Assets at arm's length

Start the Pulse Rifle with stock, receiver, handguard and magazine in silhouette. Preserve the current camera, bore, sights, grip, fore and attachment transforms in the first comparison. Fit a gloved hand around a physical handle before detailing it. Review the support fingers and optic clearance on all four bodies. Test reload, sprint, aim, firing and recovery in motion. Keep a clear center screen.

For the rover, protect seat positions, sightlines and cargo access. For the dock, preserve pad, gantry and beacon roles. For modular buildings, hold the footprint and connector edges constant across faction variants. Decorative shape cannot create invisible cover.

## Performance evidence

Use existing per-ID checks in art/tools/verify.mjs and the manifest. Budget increases need a measured reason and a named asset. Check the actual verifier before export. Compare identical routes on the same build configuration, hardware, resolution, time and camera. Record median and 95th percentile frame time, draws, visible triangles and memory, plus a dense outpost view. Establish the first baseline before proposing numerical targets. Reduce distant detail and foliage density first. Keep navigation and danger cues readable on low settings.
