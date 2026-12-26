# Haven • Beyond the gates

[Offline tour](../Explore.html#starter) · [Regional routes](roads-plan.webp) · [First 80 metres](gates-plan.webp) · [Wilderness](wild-plan.webp) · [Interior plans](rooms-plan.webp)

## East Salvage Yard

[Resource map](yard-plan.webp) · [Editable drawing](yard-plan.svg)

Leave Haven Port through the east gate. The yellow crane frames three red-striped engines. Recover ten scrap and return to a board for 180 credits. Set aside another ten if you want to make a drill from scratch.

- [The three engines](yard.webp) — Start beside the north lockups and work south past the plate stacks. The red bands distinguish usable wrecks from the loose metal piled under the bridge.
- [Above the hoppers](cab.webp) — Look north from the proposed cab. The plate bundle moves between the bins every 40 seconds. Only the wrecks on the ground yield scrap.

## West mine

[Resource map](mine-plan.webp) · [Editable drawing](mine-plan.svg)

Take the west gate to the open cut. Two iron deposits sit north of the path. Copper, carbon and crystal form a sweep to the south. The proposed assay shelter gives miners a landmark for the return walk.

- [The first cut](mine.webp) — Look back toward the port wall from the rock shelf. A short loop lets two players split the north and south seams and meet again at the gate.
- [Under the assay awning](assay.webp) — A portable drill cradle faces a drawer of mineral samples. The open sides keep the meadow and the way home visible from the bench.

## Old Scrapyard

[Resource map](scrap-plan.webp) · [Editable drawing](scrap-plan.svg)

The old yard lies 420 m northeast of the port mast. Take the east fork beyond the working gantry and look for a torn orange pennant. Bring ten scrap to Vex or Oru for 200 credits.

- [The salvage tower](scrap.webp) — The valley narrows just before the yard. A tall rust-red frame breaks the skyline above the freight spill. Look for a low shack west of the central mast.
- [The broken consignment](freight.webp) — A blue tie-down runs from a split yellow case to the first wreck. Follow the mast around to the second engine. Copper and crystal lie beyond the cover on the north side.
- [A load left on the scale](weigh.webp) — A dented case still occupies the platform. In this proposed interior, a torn waybill and the empty dispatcher’s seat are the only signs of the last delivery.

## Silent Relay

[Resource map](camp-plan.webp) · [Editable drawing](camp-plan.svg)

From the western cut, turn northwest before the herd. The camp is 520 m from the port mast. Scout with Silent Relay active for 75 credits. The base discovery radius is 84 m and recon skill can extend it.

- [The dead aerial](camp.webp) — A tilted dish above the trees tells this camp apart from the freight yard. Enter from the southeast and follow the unlit mast to the central clearing.
- [The loose cable](signal.webp) — Trace the cable back to the generator north of the mast. The unplugged end suggests why the camp fell silent. No repair is required for scouting credit.
- [A room left ready](bunk.webp) — The proposed sleeping quarters keep the desk against the north wall facing the mast. The radio is dark and the bunks are still made.

## Wilderness

- [Western meadow](meadow.webp) — Take Pest Control before hunting. The Green Blob herd wanders around a point 80 m west of the port mast. Four qualifying kills pay 200 credits. The ridge trail turns north before the meadow.
- [Freight valley](valley.webp) — Cross the shallow stream, then look for a yellow freight strap caught in the roots. The tower comes into view at the next bend.
- [Insulator ridge](ridge.webp) — A line of broken poles skirts the falls. Follow the last intact insulator toward the dish. The scouting job can complete well before the clearing.

## What the survey preserves

The close maps use [Haven Port](../../../../server/data/haven/zones/relay.json), the [outpost](../../../../server/data/haven/zones/outpost.json), the [camp](../../../../server/data/haven/zones/camp.json) and the [western herd](../../../../server/data/haven/wildlife.json). Position pairs are metres east and north. East is negative game X and north is positive Z. The two near-site maps use the port mast as zero. Each remote map uses its own mast.

The wider atlas globe gives the proposed geography. This chapter uses live zone directions and a 1,500 m radius for the [regional survey](roads-plan.webp). Distances from the mast follow the shortest arc across the sphere. Actual walks are longer. The stream, ridges and bends are proposed terrain. Use the detailed sheets for placements and the paintings for lighting, weathering and sightlines.

| From the port mast | East | North | Surface distance |
| --- | ---: | ---: | ---: |
| Western herd | −80 m | 0 m | 80 m |
| Old Scrapyard | 364 m | 210 m | 420 m |
| Silent Relay | −441 m | 276 m | 520 m |

The remote zones share the same layout. Use dry rust, a freight pennant and a spill of bright straps to identify the old yard. Use a broken line of poles, wet cabling and a crooked dish for the camp. Preserve the mast, tower, cover, two wrecks and mineral positions in both. The shacks currently have [solid collision](../../../../server/internal/defs/layout.go). Access to their interiors would need a gameplay change. The assay shelter, crane cab interior and abandoned rooms are design studies.

## First excursion review

1. Stand at Vex and look for the gantry through the east gate. Test the three ground wrecks separately from the moving load. Completing First Scrap spends ten scrap. A fresh Crude Drill needs another ten to make two Sorted Parts and pay the remaining four scrap.
2. Cross the square to the foundry and equip the drill. Run the iron loop and return through the west gate. Leave enough room to pass another miner. Hunting is optional.
3. Approach the freight tower from the stream. The [Lost Freight job](../../../../server/data/haven/missions.json) checks a delivery of ten scrap. The case and waybill are visual clues, with no extra pickup requirement.
4. Take the northwest spur and watch the mast appear above the trees. The [scout sweep](../../../../server/internal/server/missions.go) uses a base radius of 84 m, adjusted by [recon range](../../../../server/internal/server/skillsengine.go). Check the discovery cue before exploring the ruins. The ten-minute cooldown applies to the job.

## Rebuild and checks

From the atlas folder with Sharp available, run `node starter/draw.cjs` to regenerate eight SVG and WebP sheets. Run `node verify.cjs` to check the atlas. [Survey code](survey.cjs) derives site centres, [walking lines](walks.json) use the local map coordinates and [rooms](rooms.json) use metres from each southwest corner. Fixture records store a name, centre, width and depth.

The checks sample the lines against the main remote structures, selected yard obstacles and room fixtures. A waypoint within 2.5 m of a resource is a drawing check. Playtest slopes, other props and interaction reach in the game before implementing the trails.
