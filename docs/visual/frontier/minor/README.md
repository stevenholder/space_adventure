# Local discoveries • Contested Frontier

For wildlife clearings and southern landings, match the location ID in the [habitat surveys](../ecology/index.html). Use the local vegetation and species in the [field notes](../ecology/README.md) to vary the shared habitat painting.

[Browse by ID, road or activity](index.html) · [Generated blockout records](layouts.json) · [Atlas](../world.json) · [World contract](../../../FRONTIER.md)

The atlas has **388 candidate locations**. The five in the [Stillwater approach package](../approaches/README.md) keep their original sheets and layout data. This directory covers the remaining 383, including the twelve named expeditions. These studies introduce no strategic edges, capture nodes or safe areas.

## Reading a sheet

The measured overhead is north up. Two opposing oblique studies use the same proposed footprints. A separate painted diptych shows the desired materials, activity and human scale. The eleven mainland activities share their respective paintings. Each of the six polar and six ocean expeditions has its own painting. Use the local plans for fit and the paintings for visual direction. Preserve the compact footprint when the painting shows a larger complex.

Use the ID to join [world.json](../world.json) to [layouts.json](layouts.json). Keep latitude, longitude, layer, access and via from the atlas. The layout units are metres east and north about that point. A pad contains name, centre east, centre north, width, depth and approximate object height. A pad can be vegetation, a water hollow or a scatter of rock. Lanes start with the clear width followed by east/north pairs. The primary approach enters at the first pair of the first lane. The other lines reserve local movement. Leave natural trails unpaved.

## From concept to playable site

1. Check the generator and [current contract](../../../FRONTIER.md) before implementing. Fit the entrance to the actual parent road on the sphere. The sheet uses a cardinal approximation from the endpoint chord. Reorient locally if the fitted curve, flood level, slope or safe boundary demands it. Retain the original ID. A single via ID is the expedition staging point. Keep sea and ice travel separate from the freight network.
2. Treat each layout as a proposed kit arrangement. Build doors, yards and turning areas to the shared metrics. Convert the accepted design to the server site schema, author real model solids and use the same floor and access links for NPCs and players. Keep concept images out of game imports and generation inputs.
3. Test clearance in engine with the intended vehicle or on foot. Check both entries to the work area, nearby encounters, line of sight, resource access and wildlife escape routes. Keep a recognizable shell after salvage or stock depletion. Vary occupation, wear and crew activity without moving collision during play.

## Reproduction and continuation

Run `node gallery.cjs` after changing layouts or the viewer template. Run `node check.cjs` to verify the IDs, layout data and all WebPs used in the index. Environment colours are illustrative latitude and longitude bands. At the airstrip reserve additional runway length outside the frame once flight handling is known. At the sunken tug the dashed lines are swim routes.

From this directory with Sharp on the Node module path, run `node layout.cjs` to write the proposed coordinates, then `node draw.cjs` to rebuild the local sheets. The paintings are separate WebP assets. Check every atlas ID against the two packages before adding a site. Preserve the Stillwater implementation scope in [the Claude handoff](../STILLWATER-OPUS.md).

## Painting index

| Painting | Layout | Subject |
|---|---|---|
| [hamlet](study-hamlet.webp) | [Example](sheets/hamlet-02.webp) | Tiny golden upland workers hamlet, modest clustered modular family homes, tin gabled roofs, shared bakehouse and laundry yard, drying lines, civilian travellers resting on porch, white ceramic and ochre trim |
| [farm](study-farm.webp) | [Example](sheets/farm-02.webp) | Working alpine farm, terraced bands of violet blade-like sail crop, irrigation header tank, seed dryer and covered loading bay, farmers tending harvest beside ridge tractor |
| [service](study-service.webp) | [Example](sheets/service-02.webp) | Small roadside service yard, broad solar canopy over parked six-wheel hauler, fuel drums and small repair shed, tire racks, mechanic fitting a drive unit |
| [mine](study-mine.webp) | [Example](sheets/mine-03.webp) | Compact mineral prospect, diagonal red hoist over shaft, orange ore bins, sawtooth crusher shed, terraced copper outcrops, drill crew with sample cores |
| [research](study-research.webp) | [Example](sheets/research-03.webp) | Field research clearing in upland misty forest, ivory prefab sample lab and round glazed greenhouse, shallow test pool and geology team taking samples |
| [radio](study-radio.webp) | [Example](sheets/radio-03.webp) | Small weathered communications site atop an alpine lookout, thin tall lattice mast, side satellite dish, solar banks, battery shelter, maintenance crew under chattering wind pennants |
| [checkpoint](study-checkpoint.webp) | [Example](sheets/checkpoint-02.webp) | Movable inspection post on a compact road spur, paired scanner pylons and amber retractable bollards, inspection canopy, two sentries with cargo scanner, waiting freight truck in layby |
| [bunker](study-bunker.webp) | [Example](sheets/bunker-02.webp) | Low embedded reinforced observation bunker with lookout slit, camouflage rock berms, concrete dogleg entrance under hillside and small periscope, two patrol scouts on a hidden footpath at sunset |
| [wreck](study-wreck.webp) | [Example](sheets/wreck-03.webp) | Crashed cargo lander broken lengthwise in scrubland, torn metal rib arches, detached engines and cargo cases, small scavenger crew salvaging route behind a rocky shoulder |
| [cave](study-cave.webp) | [Example](sheets/cave-02.webp) | Great fractured basalt outcrop with a cave portal, windbent pine, stream, glowing pale blue quartz seam inside |
| [habitat](study-habitat.webp) | [Example](sheets/habitat-02.webp) | Wildlife clearing with small alpine watering hole, mossy rocks, reeds and distinctive herd of long-necked copper antlered alien grazers |
| [research-01](study-research-01.webp) | [Expedition](sheets/research-01.webp) | Polar Ice Lab |
| [cave-01](study-cave-01.webp) | [Expedition](sheets/cave-01.webp) | Blue Vault, huge naturally vaulted blue glacier cave |
| [wreck-01](study-wreck-01.webp) | [Expedition](sheets/wreck-01.webp) | Lost expedition, abandoned tracked snow convoy in snowdrift on ice cap, broken crawler sled, shredded rescue tent, orange field cases and tracks ending abruptly |
| [radio-01](study-radio-01.webp) | [Expedition](sheets/radio-01.webp) | Polar weather mast on exposed ice, huge spinning mechanical wind cups at tower top, braced guy wires, heated orange maintenance hut and whiteout beacon |
| [mine-01](study-mine-01.webp) | [Expedition](sheets/mine-01.webp) | Ice core polar drill rig, steel red A frame, enclosed core archive tent, cylindrical transparent blue ice samples arranged in rows, tracked snowcat |
| [bunker-01](study-bunker-01.webp) | [Expedition](sheets/bunker-01.webp) | Polar radar buried in snow berm with large white geodesic sphere and orange steel door, low slits and short flag-marked trench |
| [hamlet-01](study-hamlet-01.webp) | [Expedition](sheets/hamlet-01.webp) | Small island market on southern ocean |
| [mine-02](study-mine-02.webp) | [Expedition](sheets/mine-02.webp) | Offshore mineral rig on sea piles in southern ocean, red diagonal gantry, dark deck and amber safety railings, freight winch and tiny supply launch in rough seas |
| [service-01](study-service-01.webp) | [Expedition](sheets/service-01.webp) | Remote island airstrip with gravel runway, low prefab hangar, windsock, parked winged shuttle being refuelled, turquoise ocean cliffs and grass |
| [wreck-02](study-wreck-02.webp) | [Expedition](sheets/wreck-02.webp) | Sunken tug on southern reef, rusted half submerged futuristic tugboat, tilted wheelhouse, exposed propeller and divers salvaging in shallow clear green water at low tide |
| [radio-02](study-radio-02.webp) | [Expedition](sheets/radio-02.webp) | Coast Watch relay on windswept grassy island headland, tall lattice antenna with radar dishes, white and ochre equipment cabin and observation walk above surf, ship on horizon |
| [research-02](study-research-02.webp) | [Expedition](sheets/research-02.webp) | Tide laboratory on small southern rocky island, round glass dry labs with jade ribs over tidal pools, sample intake pipes, boardwalk, small boat and marine biologists at low tide |
