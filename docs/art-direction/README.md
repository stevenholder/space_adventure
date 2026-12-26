# Sunward Divide | Art direction

Start with the [Contested Frontier F reference](Frontier-HUD-v1/F.webp) for the playable level of detail. The [planet studies](Planet-Concepts-v1/Prompts.md) establish the broader setting. Treat these as visual targets. The game’s runtime budgets and asset manifest remain separate.

## Archive and usage

These are generated visual references for Sunward Divide. No separate open image licence or CC0 dedication is granted here. Public access does not establish permission for reuse. Check applicable project permissions and source terms before redistribution. Recreate production assets under the project’s asset rules.

The original archive preserves each iteration at its original pixel dimensions in WebP. [Original file hashes](Originals.sha256) identify the full-quality source files held separately by the project owner. The approved-set checksums beside the galleries verify the WebP copies. The [flight supplement](flight/README.md) selects key views and includes its own [source hashes](flight/Originals.sha256) and [WebP checksums](flight/Archive.sha256) in matching order.

Open the galleries with the neighboring folders intact. For HUD image export and canvas pixel tests, serve this directory over local HTTP. For example, run ```python -m http.server 8000 --bind 127.0.0.1``` and open [the HUD comparison](Frontier-HUD-v2/Compare.html) from that server. Browsers restrict canvas access from local files.

## Using these studies with docs/visual

Explore the [faction-neutral collection](Faction-Neutral-v1/README.md) for shared equipment, armor, weapons, ships, vehicles, civilian buildings and the story of a spare crate handle.

Explore [ancient alien civilizations](Ancient-Civilizations-v1/README.md) for relic equipment, armor, weapons, ships, vehicles, ruins and the disputed history of a trade route.

Visit [three ancient worlds](Ancient-Worlds-v1/README.md) for reconstructions of the Nacre Courts, Cinder Archive and Choir of Glass, including their inhabitants, cities, wildlife, technology and guardians.

Explore the [wildlife atlas](World-Wildlife-v1/README.md) for twenty illustrated species across the five existing worlds, field signs, resource ideas and verified herd drops.

Visit the [flora atlas](World-Flora-v1/README.md) for 21 botanical plates, habitat notes, proposed gathering uses and the current Resin Scrub harvest.

Explore the [mineral atlas](World-Minerals-v1/README.md) for 20 studies of ore, crystals and rock formations, with mining yields, placement counts and refining uses.

Explore the [Scientists](Scientists-v1/README.md) for field instruments, expedition armor, weapons, ships, vehicles, observatories and a mystery in the convoy logs.

Explore the [Salvagers](Salvagers-v1/README.md) for recovery tools, wreck suits, weapons, ships, vehicles, reclaimed buildings and a liner that became a neighborhood.

Explore the [Mercenary Company](Mercenary-Company-v1/README.md) for field equipment, guard armor, weapons, ships, vehicles, duty stations and a dispute over who pays for a late relief crew.

Explore the [Traders’ League](Traders-League-v1/README.md) for merchant equipment, escort armor, weapons, ships, vehicles, markets and a dispute over the last space on a delivery cart.

Explore the [Miners’ Union](Miners-Union-v1/README.md) for field equipment, rescue armor, weapons, mining ships, vehicles, work sites and a dispute over the weight of an empty truck.

Explore [pirates, raiders and the black market](Pirates-Raiders-v1/README.md) for salvaged gear, armor, weapons, ships, vehicles, hideouts and a dispute over twelve passengers recorded as freight.

Explore [Vesper Grid](Vesper-Grid-v1/README.md) for portable power equipment, service armor, heritage weapons, ships, vehicles and exchanges, plus the story of the first emergency loan.

Explore [Rimehouse Transit](Rimehouse-Transit-v1/README.md) for refrigerated freight equipment, crew armor, weapons, ships, vehicles and facilities, plus a proposed company history.

Explore [Spanline Industries](Spanline-Industries-v1/README.md) for rigging equipment, salvage crews, weapons, recovery ships, vehicles, yards and a dispute over a night bus.

Explore [Rivet Works](Rivet-Works-v1/README.md) for fabrication tools, crew armor, yard defenses, mobile workshops, foundries and the fate of a discontinued hinge.

Explore [Lumen Instruments](Lumen-Instruments-v1/README.md) for survey equipment, crew armor, optical weapons, ships, vehicles, chart libraries and the mystery of a missing ferry route.

Explore [Switchback Cooperative](Switchback-Cooperative-v1/README.md) for trail equipment, traveling crews, convoy defenses, modular ships, vehicles, mobile settlements and an empty chair at the route meeting.

Explore the [Breakwater Compact](Breakwater-Compact-v1/README.md) for rescue equipment from six suppliers, service armor, patrol weapons, ships, vehicles, public shelters and a disputed checkpoint.

Explore the [Kiln League](Kiln-League-v1/README.md) for freight equipment, convoy armor, weapons, orbital construction ships, vehicles, public works and a dispute over bridge tolls.

Explore the [Canopy Assembly](Canopy-Assembly-v1/README.md) for survey equipment, watershed guards, weapons, ships, vehicles, civic spaces and the cost of keeping a settlement off the map.

Follow the production guides in `docs/visual` on main. These studies extend the art bible’s Stylized Frontier Realism. Use the silhouettes, materials and physical cues for visual review. Keep generated references and HTML prototypes outside game imports and the CC0 manifest.

- **World and scale.** “Contested Frontier” is a working label for the unnamed contested world in WORLD_BIBLE.md. The mountain vistas illustrate a larger planet. Preserve the short horizon on the starter sphere. Leave the origin of the three suspended objects open.
- **Equipment and ownership.** Rivet Works, Lumen Instruments and Switchback Cooperative describe products. Follow FACTIONS.md for Breakwater Compact, Kiln League and Canopy Assembly identity. Keep ownership marks replaceable on contested structures.
- **Interface.** Use UI_DESIGN_SYSTEM.md for HUD placement, control bindings, contrast and focus. Inventory V8 illustrates interactions and density. Keep health and shield visible when integrating the locker. Use the brand guide for final lettering and menu artwork.
- **Production.** Follow ART_ROADMAP.md for implementation order and review evidence. Check routes at player height with markers off. Preserve clearance and collision, then validate performance in the game.

## Decisions and references

See [First-person HUD and Switchback flight](flight/README.md) for the approved on-foot poses, flight instruments, boarding routes, configurable shuttle modules and interplanetary transport interiors.

[Points of interest V2](Frontier-POI-v2/Approved.md) closes the current concept pass. [Compare the five approved approaches](Frontier-POI-v2/Compare.html) with the HUD off.

[Dynamic hazards V4](Frontier-Hazards-v4/Approved.md) is approved for all five hazards. [Compare all 20 frames](Frontier-Hazards-v4/Compare.html) across dormant, warning, active and subsiding states.

[Physical hazard cues](Environment-Design.md) are an approved principle across environments.

[Environmental hazards V2](Frontier-Hazards-v2/Approved.md) establishes five hazards and a [trail study](Frontier-Hazards-v2/Compare.html) with a clear route between two hazards.

[Geology V2](Frontier-Geology-v2/Approved.md) establishes the five material designs and the [scale study](Frontier-Geology-v2/Scale.webp) for iron and copper. [Geology V4](Frontier-Geology-v4/Approved.md) defines their four depletion states.

All five [ground vegetation designs](Frontier-Flora-v9/Approved.md) are approved. The [field view](Frontier-Flora-v9/Comparison.webp) shows them together.

Within each series, use the approval notes and the selections below. Some later versions explore only one part of an earlier board. Open the HTML galleries locally with the neighboring folders intact.

| Area | Direction and references |
| --- | --- |
| Colonists | Use [V2 faces and body types](Colonist-Lineup-v2/Compare.html) with [customizable layers](Colonist-Layers-v1/Compare.html). Keep the undersuit, clothing, armor and external equipment visually separable. |
| Protection | Follow the [armor weights](Combat-Armor-v1/Approved.md), [heavier variants](Combat-Armor-v2/Approved.md), [helmet components](Combat-Helmets-v2/Approved.md) and [role combinations](Combat-Helmets-v3/Compare.html). |
| Loadouts | Preserve [three backpack sizes](Frontier-Backpacks-v4/Approved.md), [clothing and pack combinations](Frontier-Backpacks-v5/Compare.html) and [full loadouts in the field](Frontier-Loadouts-v2/Compare.html). |
| Manufacturers | Use the [V3 multitools](Multitool-v3/Compare.html) as a starting point. Rivet Works favors graphite and ochre industrial parts. Lumen Instruments uses smooth pearl shells and teal details. Switchback Cooperative favors exposed bracing, red panels and canvas. |
| Tools | Keep the [six extraction heads](Rivet-Extraction-v2/APPROVED.md), [scanner design](Survey-Scanners-v2/Design.md), [five sensor studies](Rivet-Sensors-v2/Compare.html), [treatment devices](Field-Treatment-v2/APPROVED.md) and [medical cartridges](Medical-Cartridges-v2/APPROVED.md). |
| Equipment | See [sidearms](Frontier-Sidearms-AGY-02/Approved.md), [rifles](Frontier-Rifles-v1/Compare.html), [attachment compatibility](Frontier-Rifle-Attachments-v3/Approved.md) and [shotgun studies](Frontier-Shotguns-v3/Compare.html). Keep Lumen and Switchback V2. The preferred Rivet Works direction is the midpoint between V1 and V2 with more graphite exposed. |
| Buildings | Follow [construction principles](Construction-Design.md), [outposts](Frontier-Outposts-v1/Approved.md), [interior styles](Frontier-Interiors-v1/Approved.md) and [personalized interiors](Frontier-Interiors-v2/Approved.md). |
| Interface | [UI principles](UI-Design.md) cover the eight adaptive lighting conditions, brightness controls, station interactions and inventory. Use the [V8 equipment prototype](Frontier-Inventory-v8/Compare.html) with compact density by default. |
| Vehicles | [Fleet V2](Frontier-Fleet-v2/Approved.md) covers nine classes across three manufacturers. Preserve [condition variations](Frontier-Vehicles-v10/Approved.md). Check tank visibility in motion. |
| Wildlife | Follow [body language and animation principles](Wildlife-Design.md). Keep the [six-legged grazer](Frontier-Wildlife-v4/Approved.md) and [herd variants](Frontier-Wildlife-v5/Herd.webp). Of the [four predators](Frontier-Predators-v2/Approved.md), only the apex has six legs. See [pack coats](Frontier-Predators-v3/Approved.md) and [pack behavior](Frontier-Predators-v5/Approved.md). Revisit wildlife after implementation. |
| Plants and resources | Follow [resource readability](Environment-Design.md). Retain [four botanical directions](Frontier-Flora-v1/Approved.md), [three growth variations](Frontier-Flora-v2/Approved.md), the [V3 mature tree](Frontier-Flora-v3/Approved.md), [six lifecycle stages](Frontier-Flora-v5/Approved.md) and [five interaction states](Frontier-Flora-v7/Approved.md). |
