# Sunward Divide • Between the settlements

Use the [fleet register](../fleets/index.html) to compare vehicle width with a straight opening. Follow the [deployment checks](../fleets/README.md) for bridges, turnouts and dismount space.

Use the [operations atlas](../routines/index.html) for the crews and work areas at each end of a route. The [simulation notes](../routines/README.md) cover cargo, escort handoffs and recovery when the region is empty.

[Open the searchable atlas](index.html) · [Activity and distances](guide.json) · [Build contract](../../../FRONTIER.md) · [Local plans](../minor/README.md)

Open the HTML locally in the checkout. Search for a place or ID, choose **bridge** for all spans, or select a shared painting. Each numbered link opens the matching approach. From there, **Destination plan** opens the local blockout. For a first pass, compare [Buoy to Stillwater](sheets/C10-X1.webp), [the lake outlet](scene-lake.webp) and [the path to the habitat](sheets/habitat-12.webp).

## Read the survey

The source is the Go frontier generator at `5d7dcd4f`. The live server plan and [world contract](../../../FRONTIER.md) take priority if geometry changes. Keep the current build order. These are design references only.

| Sheets | What they show |
| --- | --- |
| 78 main links | 30 roads at 12 m, 39 tracks at 7 m and 9 trails at 2.5 m |
| 366 local ways | 195 vehicle spurs at 5 m and 171 footpaths at 2 m |
| 10 roadside stops | A dashed offset to a site within 12 m of a way sample, with no separate generated spur |
| 12 expeditions | Straight air bearings to six polar and six island sites. Ice and sea access need their own safety and landing checks. No ground links are implied. |

- A is on the left. North rotates. The scale bar measures the local orthographic projection. Relief comes from the analytic ground sampled at 0.06° intervals, about 5.2 m at the equator. Blue indicates sampled water. Small channels and narrow shoulders can vanish at this resolution. Check actual collision, water depth, deck edges and sightlines in play.
- Metres run from the first generated way point, often a gate. Distances follow spherical arcs between samples, rounded to metres, excluding vertical rise. Use the profile for height above sea level. The two reference categories plot ground under the bearing. Symbols and line widths are exaggerated. Nearby grey lines provide context without promising a junction.
- The 30 orange spans are generator records, 19 on main links and 11 on local ways. A crossing can touch several spans. Use the crossing layout for structure and the server for traversal. Keep deck clearance, approaches, player exits and water beneath open. Never place a stalled vehicle on the only usable lane.
- [Guide data](guide.json) uses way or site ID. Each turn pairs a site with metres along its parent. Each span gives start and end along the way, horizontal length, width and water height in metres. Resolve a cue by walking the current way samples to its distance. Recheck the nearest valid shoulder after edits. Avoid baking sheet pixels into the world.

## First supply run

1. Leave [Sailbank](sheets/C2-C10.webp). At 242 m, use the service pump sound to draw the player toward service-14. Habitat-23 turns off just 16 m later. Let the engine mask birds on arrival and let them return when it stops. Keep the two entrances visually distinct.
2. Leave [Buoy](sheets/C10-X1.webp) for Stillwater. At 223 m show a wet tire trace. At 345 m a draft through cave-11 offers shelter. At 553 and 568 m give the habitat and wreck a shared landmark with separate foot trails. A radio chirp from the wreck competes with the herd. Reserve the mine turn at 1,126 m for loading off the road. The surveyed span runs from 1,252 to 1,337 m.
3. Repeat from [Beacon](sheets/C6-C10.webp). At 476 m, checkpoint-08 should report a late shipment only when the server agrees. Approach the same bridge from [the other bank](sheets/X1-L9.webp) in reverse and check that neither direction gets a hidden firing position over the whole deck.

## Give travel a history

The 18 shared paintings each show an aerial and an on-foot perspective. Choose materials and activity to suit actual local conditions. A delta study on a dry hillside might contribute a raised shoulder and markers. Leave tides, boats and reeds at water. Keep repeated structures sparse. Preserve longer quiet stretches on foot trails, ice and open water.

Gold dots are **candidate distances**. A small dot suggests a sound, print or light. A large dot suggests something reachable off the lane. Candidates divide inhabited stretches into intervals up to 255 m before suppressing points near turns and bridges. Use the actual junction or span as the event there. Walk both directions at 4.5 m/s, log silence over 60 seconds and gaps between discoveries over two minutes, then tune by hand. Skip repeats within sight of each other. Test at sprint and convoy speed as well.

| Supply state | Distant cue | Up close | Consequence |
| --- | --- | --- | --- |
| Moving | Dust, lamps or engine through foliage | Driver signals at a passing bay | Unload once on confirmed arrival |
| Delayed | Radio request, stationary lights | Fitters beside the shoulder or tracks leading to shelter | Offer escort or repair if supported by the server |
| Intercepted | Lights go out, animals return | Empty rack, torn manifest, abandoned tools | No delivery credit. Show shortages only when stock falls |
| Restored | First engine after a quiet spell | Crew packs tools and reopens the bay | Fade old evidence after the next confirmed run |

Use the four story fields in order as title, trace, active scene and disrupted scene. The arrival line belongs at the destination. Bind visible changes to existing authoritative events. Keep distant traffic cheap, reuse one nearby encounter per stretch and retire it when players leave. Never grant cargo, loot, ownership, spawn rights or capture progress from scenery. Compare escorted, intercepted and offscreen runs against the same server ledger. Preserve the three existing orbital links separately.

## Refresh after terrain changes

Use Go from the server module and Node with Sharp available. Map an absolute virtual path ending in `server/internal/frontier/survey_test.go` to the absolute [survey source](survey.go.txt) in a Go overlay JSON Replace object. Set `SA_TILES` to an existing scratch directory outside the checkout. Run `go test -overlay=ABSOLUTE_OVERLAY_PATH -vet=off -count=1 -run TestRouteSurvey ./internal/frontier` from server. Keep ways.json and land.bin in scratch.

From this directory run `node draw.cjs SCRATCH_DIRECTORY`, `node gallery.cjs` and `node check.cjs`. Inspect the busiest junctions and compare counts with the current plan before publishing. The paintings are authored separately. The scripts regenerate the measured maps and gallery only.
