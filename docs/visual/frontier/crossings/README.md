# Neutral crossings • League–Assembly and Assembly–Compact

[Offline viewer](index.html) · [Placement data](layouts.json) · [World plan](../START-HERE.md) · [Claude handoff](../STILLWATER-OPUS.md)

Each 2400 × 1840 plan combines the overhead layout with a west-to-east road profile. Use it for the blockout. The aerial paintings establish terrain and materials. A and B suggest views from the approach and a pedestrian route. The paintings take liberties with distance, scale, structures and camera positions.

| Crossing | West → east | Plan | Aerial | A | B |
|---|---|---|---|---|---|
| Y0 · Chalk Pass | Cinder Cut → Fern Step | [Map](Y0-plan.webp) | [Above](Y0-air.webp) | [Approach](Y0-approach.webp) | [On foot](Y0-flank.webp) |
| Y1 · Spindle | Sinter → Pollen | [Map](Y1-plan.webp) | [Above](Y1-air.webp) | [Approach](Y1-approach.webp) | [On foot](Y1-flank.webp) |
| Y2 · Dust Bowl | Tongs → Root Bend | [Map](Y2-plan.webp) | [Above](Y2-air.webp) | [Approach](Y2-approach.webp) | [On foot](Y2-flank.webp) |
| Z0 · Fir Saddle | High Weir → Rime Bay | [Map](Z0-plan.webp) | [Above](Z0-air.webp) | [Approach](Z0-approach.webp) | [On foot](Z0-flank.webp) |
| Z1 · Reed Gate | Seed → Breakers | [Map](Z1-plan.webp) | [Above](Z1-air.webp) | [Approach](Z1-approach.webp) | [On foot](Z1-flank.webp) |
| Z2 · Salt Marsh | Silt Yard → Bell Sound | [Map](Z2-plan.webp) | [Above](Z2-air.webp) | [Approach](Z2-approach.webp) | [On foot](Z2-flank.webp) |

The Compact–League crossings already have plans for [Icehook](../approaches/X0-plan.webp), [Stillwater](../stillwater/README.md) and [Long Scree](../approaches/X2-plan.webp). Keep those IDs in their original packages. Stillwater remains the first playable crossing.

## League–Assembly

- **Y0 · Chalk Pass.** Keep both galleries at +14 m. The truck road passes underneath at +1 m. Test the stair from each side and leave the two passing bays clear of supports.
- **Y1 · Spindle.** Carry the highway between the abutments at eastings −128 and +128 m. Step down from either end to the salvage camp. Only the west stair continues as the strategic trail to Dust Bowl.
- **Y2 · Dust Bowl.** Descend the cut banks to a hard ford at +1 m. Route the north trail to Spindle past the tanker. Drain the wash south into the salt pan and keep the broken culvert off the truck line.

![Spindle from the lower route](Y1-flank.webp)

## Assembly–Compact

- **Z0 · Fir Saddle.** Break sight lines with the log piles. Carry the road over the creek and bridge both foot crossings. Keep the south trail to Reed Gate narrow at the fern switchback.
- **Z1 · Reed Gate.** Set the highway and north freight platform at +7 m. Connect the +2 m northern boardwalk to Fir Saddle. The separate low southern walk rejoins the two banks. Keep through freight clear of the crane.
- **Z2 · Salt Marsh.** Follow the raised levee past the tide hut. Pipe the water under the southwest bend. Keep the lower walks above the channels and leave room to pass at both pullouts.

![Reed Gate from the lower route](Z1-flank.webp)

## Implementation contract

- Start all nine fronts neutral. Keep the ownership, strategic edges and coordinates in [world.json](../world.json). At the League–Assembly border use the shortest wrapped longitude delta across ±180°. On the 5 km target sphere project each sheet into the local tangent frame and align its vertical datum to the surrounding terrain. The six zero heights are independent.
- Each link runs inward from a named neighbour’s sheet exit. Its triples are **east, north, height** in metres. Each local lane begins with clear width followed by the same triples. Respect elevation when paths cross. The galleries at Y0 have no road junction underneath. The Y1–Y2 and Z1–Z0 links carry pedestrians only. Local paths add no strategic connections.
- Pads store **name, centre east, centre north, width, depth, floor elevation**. The final field is the base level, unlike the building heights in the town layouts. Bays store centre east, centre north, length, added width and angle counterclockwise from east. Blend their edges into the road. Features are named plan polylines. Looks give camera positions. Base pairs describe schematic ground by easting and height. The road profile plots easting rather than cumulative travel distance.
- Keep 12 m of clear highway on Y1 and Z1, 7 m on the other truck routes and 2.5 m on footpaths. Use reversible barriers for closure tests. Shield the two approaches from a common firing position. Check both directions with a loaded truck, walk every bypass and test stairs, water, terrain seams and headroom in engine.
- Run `node draw.cjs` here with Sharp available to validate links, route connectivity in plan view, pad clearance, bay distances and proposed grades, then rebuild the six plans. Grade checks use rise over horizontal run, with prototype limits below 12% for vehicles and 40% for paths including stairs. Ground relief, shoreline shapes and bridge supports are illustrative.
