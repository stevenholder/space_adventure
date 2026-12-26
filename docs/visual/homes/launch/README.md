# Home capital launch facilities

[Offline gallery](index.html) · [Claude Opus build order](LAUNCH-OPUS.md) · [Home worlds](../README.md) · [Home stations](../stations/README.md) · [Freight contract](../../../INTERPLANETARY.md)

Each home uses its fourth industrial plot as a dispatch hall. A hoist raises one secured load at a time to an **outboard extension**. The original 72 × 36 m plot cannot hold the 36 × 44 m shuttle. Only the hall fits within the original level zone. These are proposed game spaces. Use the plans for geometry, the paintings for atmosphere and the server for custody.

| Capital | Overhead maps and section | Concept art |
| --- | --- | --- |
| Lantern Reach · Tidemark | [Route](tidemark-route.webp) · [Intake](tidemark-intake.webp) · [Pad](tidemark-pad.webp) · [Profile](tidemark-section.webp) | [Outer Quay](tidemark-yard.webp) · [Launch sequence](tidemark-shift.webp) |
| Hearthfall · Cinderbank | [Route](cinderbank-route.webp) · [Intake](cinderbank-intake.webp) · [Pad](cinderbank-pad.webp) · [Profile](cinderbank-section.webp) | [Trestle Yard](cinderbank-yard.webp) · [Launch sequence](cinderbank-shift.webp) |
| Ringwood · Ilex | [Route](ilex-route.webp) · [Intake](ilex-intake.webp) · [Pad](ilex-pad.webp) · [Profile](ilex-section.webp) | [East Petals](ilex-yard.webp) · [Launch sequence](ilex-shift.webp) |

Read each sequence across the top, then across the bottom. Follow a scan at the factory cart, pallet alignment, the view from the cargo hold and liftoff after the bridge retracts. A painting may combine two floors or omit a structure for visibility. In particular, follow the elevation sheet for the height of the League tower.

## Outer Quay · Breakwater Compact

![Outer Quay above the basalt shoreline](tidemark-yard.webp)

From Coil house, travel about 245 m along the gold arc to the cobalt arches. Stage dry cases under cover, check seals for salt ingress and leave rejected loads with the clerk. Marine piles carry the outer deck above the tidal edge. Pair the white alignment lamps with the station beacons. Carry a sealed test pallet to Tidemark Station's east berth and meet Sounding. Keep copper reels and coolant cassettes as factory dressing until a supported cargo class exists.

## Trestle Yard · Kiln League

![Trestle Yard with protected loading passage](cinderbank-yard.webp)

From Press hall, follow the 321 m arc to the scale. Compare gross weight and dispatch ticket before releasing the pallet. At the northeast site the ground rises outward, away from the southern pit. Use a tall enclosed freight tower and red bracing. Separate the lower cart doors from the upper launch gallery. Lower the dust shutters before the shuttle departs. Its next stop is Cinderbank Station's west berth for Iron Span. Check a blocked hoist without stopping the adjacent public service.

## East Petals · Canopy Assembly

![East Petals above the wetland](ilex-yard.webp)

From Prism lab, take the 262 m arc past the jade lights. A clerk reads shock indicators under the dry roof. Stage sealed lots apart from the filter garden. Arch over the wet channel, preserve water flow and keep workers off the underside during movement. Verify folded wing locks for a heavy test before requesting Ilex Station's east berth and Seedvault. Use the same receipt rules as the other two yards.

## Placement register

Coordinates use the [capital survey](../sites.json). The route sheets show capital east and north. Intake and pad sheets rotate with the building. U runs clockwise along the tangent and V runs radially outward. At site 4 angle θ measured counterclockwise from east, use E = (268 + V) cos θ + U sin θ and N = (268 + V) sin θ − U cos θ. Keep surface and station coordinate frames independent.

| Yard | θ | Hall centre E, N | Shuttle centre E, N | Proposed transfer height | Sampled peak below pad |
| --- | ---: | --- | --- | ---: | ---: |
| Outer Quay | 343° | 256, −78 | 317, −97 | +6 m | +0.53 m |
| Trestle Yard | 36° | 217, 158 | 269, 195 | +92 m | +77.06 m |
| East Petals | 310° | 172, −205 | 213, −254 | +9 m | +3.37 m |

As built, Trestle Yard stands at 278° (hall centre 37, −265; shuttle centre 46, −329) with a transfer height of +6 m: see "The launch yards" in [WORLDS](../../../WORLDS.md). The League's route and profile plates show the first proposal.

Heights use the home terrain datum. Peaks are continuous source estimates on a one-metre grid over U ±36, V 30 through 100. They exclude runtime interpolation, props, collision and the final platform frame. Profile sheets show U 0 only. Survey the full width in the engine. On a 1,500 m radius planet, transform positions to the actual station or yard frame before measuring clearances. Build a rigid transfer plane across the hoist, sill, bridge and ship threshold. Adjust the pad support for the real landing gear and cargo floor offset. Do not drape the rails over the sphere. If the League tower proves impractical, survey a relocation before cutting terrain.

## Drawing and checking

From this folder with Sharp available, run `node draw.cjs` to rebuild the nine overhead maps and three sections from [yard settings](yards.json), [terrain sampling](../terrain.cjs) and [station settings](../stations/ports.json). Run `node check.cjs` for plate decodes, links, gallery selections, footprints, terrain samples and transfer alignment. The six painted WebPs are independent reference art. Map checks do not replace in-game vehicle and player tests.
