# Contested Frontier • Capitals and orbital stations

See the [capital freight yards](../aprons/README.md) for proposed heavy shuttle stands, warehouses and convoy spurs. The [transfer gallery](../aprons/index.html) compares all three capitals.

Pair the exterior sheets with the [interior plans and NPC handoff](../interiors/README.md) and [interactive gallery](../interiors/index.html). The new rear annex needs an exterior hull pass before opening.

For the 5 km Frontier, see the [passenger deck supplement](../stations/README.md) and [interactive timetable](../stations/index.html). The original survey below uses the earlier world files. The supplement reads the Frontier station and ferry definitions directly.

[Open the offline gallery](index.html) after downloading the folder, or select a sheet below. [Back to the world atlas](../START-HERE.md)

Use the **district plans** for the proposed city build, the **landing and deck surveys** for existing coordinates, and the paintings for architecture, light and activity. The paintings take liberties with placement, especially parked craft, the visible rear wall and the spacing of buildings.

## Haven Lock • Compact

Follow the cobalt beacons from the rescue slips to the storm gate. Take the west road to Davit, the east bridge to Beacon or the northern trail to Moraine. Keep the southern slipways below the terrace so returning boats remain visible from the plaza.

![Haven Lock overview](C0-air.webp)

[District plan](C0-plan.webp) · [Landing survey](C0-landing.webp) · [Aerial painting](C0-air.webp) · [Market and bridge](C0-street.webp)

## Breakwater Watch • Compact

Echo the storm gate with twin pylons and amber lamps. Group medical cargo and winches at the sides of the bay.

![Breakwater Watch overview](CS-arrival.webp)

[Deck and hull survey](CS-deck.webp) · [Roof study](CS-dorsal.webp) · [Pilot approach](CS-arrival.webp) · [Looking out and looking aft](CS-inside.webp)

## Red Trestle • League

See the twin ore lifts from the viaduct on the eastern road from Anvil. Route heavy traffic around the landing to Auger. Give the southern trail to Scoria a quieter entrance between the cooling towers and scrap exchange.

![Red Trestle overview](L0-air.webp)

[District plan](L0-plan.webp) · [Landing survey](L0-landing.webp) · [Aerial painting](L0-air.webp) · [Market and bridge](L0-street.webp)

## Kiln Crossing • League

Carry the red diagonal braces over the mouth. Use the projecting ore racks to show the scale of the hull and the furnace glow to identify its underside.

![Kiln Crossing overview](LS-arrival.webp)

[Deck and hull survey](LS-deck.webp) · [Roof study](LS-dorsal.webp) · [Pilot approach](LS-arrival.webp) · [Looking out and looking aft](LS-inside.webp)

## Rainwell • Assembly

Cross the western intake from Calyx and follow the water through the filter gardens. Keep the Spore road clear to the east. Frame the Lichen and Moss trails with greenhouse ribs, leaving the north flight corridor open.

![Rainwell overview](A0-air.webp)

[District plan](A0-plan.webp) · [Landing survey](A0-landing.webp) · [Aerial painting](A0-air.webp) · [Market and bridge](A0-street.webp)

## Canopy Vigil • Assembly

The upright ring frames the greenhouse on approach and becomes a narrow bar from above. Use jade edge panels to lead passengers back to the bay.

![Canopy Vigil overview](AS-arrival.webp)

[Deck and hull survey](AS-deck.webp) · [Roof study](AS-dorsal.webp) · [Pilot approach](AS-arrival.webp) · [Looking out and looking aft](AS-inside.webp)

## Placement notes

- Each equatorial city grows around the existing landing. Keep the longitude spacing of 120°. Use local metres with east along +X and north along +Z. The [world plan](../world.json) targets a 5 km radius. The existing 2.5 km world and its stations are unchanged.
- Hold the 110 m safe boundary. The planned 131 m loop and surrounding production districts remain exposed to conflict. Use the loop for through traffic. Continue on foot from the east and west gates around the buildings to the square. The central section of the road disappears under the landing survey. Do not pave through occupied buildings.
- The dotted walk to the shuttle and queue point are suggestions. Preserve the three northern ship pads and the public shuttle at (−34, 60). Keep tall props clear of final approach. The twelve gold points outside each compound are existing resources. Faint terrain lines are illustrative.
- Resolve the existing 260 m flattening radius and 60 m blend before sculpting the waterfront, gorge or falls. Mask the planned cuts out of the flattening pass or move them outboard and extend the approaches. Check bridge grades, collision and traversal in engine.
- Station decks stay safe. Approach from +Z toward −Z. Pad indices start at zero. Keep P1 at (0, 6) for the public shuttle, with the arrival point at (0, −17). The 240 s loop alternates 60 s flights and 60 s stops. The Compact, League and Assembly phases are 0, 80 and 160 s respectively. Circles mark centres schematically. The inset views project collision boxes and include the rear wall. Roof equipment and catwalks are art proposals.

## Rebuilding the nine maps

Run `node draw.cjs` here with Sharp available on the Node module path. It reads the [ground zones](../../../../server/data/frontier/zones/), [station hulls and ferries](../../../../server/data/haven/system.json) and [district proposals](districts.json). It checks resource clearances against parcels and access paths, the safe radius, pad assignment and deck size. It leaves the paintings alone.

Each block records name, centre X and Z, width, depth, columns, rows and optional roof symbol. Road, trail and bank points use X and Z. The span box uses centre X and Z, width and depth. Block numbers and landing landmark numbers refer to separate keys. The district sheet uses a 50 m grid.
