# Contested Frontier • Twelve main towns

For each production building, see the [town works handoff](../processing/README.md) and [interactive gallery](../processing/index.html). The surveys locate existing ground-floor doors, stock, work and vehicle markers.

Follow incoming loads from the [six camp plans](../camps/README.md). Use the [gallery](../camps/index.html) to compare the west and east tracks and check free space at the destination.

[Offline gallery](index.html) · [World atlas](../START-HERE.md) · [New layouts](layouts.json) · [Sailbank and Flint Row layouts](../approaches/layouts.json)

Use the north-up plan for placement. Each town has a 320 × 224 m survey window around a smaller built area. The aerial paintings explore roofs, terrain and industry. The paired paintings show an arrival above a closer pedestrian view. A and B suggest camera locations. Building counts, grades and sight lines vary in the paintings.

## Breakwater Compact

| Town | Measured plan | Aerial painting | Street perspectives |
|---|---|---|---|
| C1 · Rime Bay | [Plan](C1-plan.webp) | [Aerial](C1-air.webp) | [Both views](C1-views.webp) |
| C2 · Sailbank | [Plan](../approaches/C2-plan.webp) | [Aerial](../approaches/C2-air.webp) | [Both views](../approaches/C2-views.webp) |
| C3 · Low Wharf | [Plan](C3-plan.webp) | [Aerial](C3-air.webp) | [Both views](C3-views.webp) |
| C4 · Bell Sound | [Plan](C4-plan.webp) | [Aerial](C4-air.webp) | [Both views](C4-views.webp) |

- **Rime Bay.** Keep the upper stair behind the cold hall. From the Davit road, the loading doors should be visible before the stair landing.
- **Sailbank.** Use the fibre bales to locate the drying loft. Preserve the existing Stillwater approach.
- **Low Wharf.** Run the lower quay east–west under the freight ramp at (52, −59). Leave the quay open even with a barge moored.
- **Bell Sound.** Drop the cable run below the street. Give it exits below the siren and at the boathouse so a stranded crew can return inland.

## Kiln League

| Town | Measured plan | Aerial painting | Street perspectives |
|---|---|---|---|
| L1 · Flint Row | [Plan](../approaches/L1-plan.webp) | [Aerial](../approaches/L1-air.webp) | [Both views](../approaches/L1-views.webp) |
| L2 · Cinder Cut | [Plan](L2-plan.webp) | [Aerial](L2-air.webp) | [Both views](L2-views.webp) |
| L3 · Tongs | [Plan](L3-plan.webp) | [Aerial](L3-air.webp) | [Both views](L3-views.webp) |
| L4 · Rust Basin | [Plan](L4-plan.webp) | [Aerial](L4-air.webp) | [Both views](L4-views.webp) |

- **Flint Row.** Follow the quarry bench above the saw sheds. Keep the approach from Stillwater readable below the crane.
- **Cinder Cut.** Carry the belt above both northbound paths at x = −54 and 49. Place supports outside those paths. Keep the foot route usable while the belt is stopped.
- **Tongs.** Open the two bays at both ends. Bridge the pit at x = −31, 0 and 31 so the service lanes stay usable. Exit behind the benches.
- **Rust Basin.** Stagger the berms west and east of the pump hall. Check the west gap on foot and keep salt heaps out of it.

## Canopy Assembly

| Town | Measured plan | Aerial painting | Street perspectives |
|---|---|---|---|
| A1 · Fern Step | [Plan](A1-plan.webp) | [Aerial](A1-air.webp) | [Both views](A1-views.webp) |
| A2 · High Weir | [Plan](A2-plan.webp) | [Aerial](A2-air.webp) | [Both views](A2-views.webp) |
| A3 · Silt Yard | [Plan](A3-plan.webp) | [Aerial](A3-air.webp) | [Both views](A3-views.webp) |
| A4 · Root Bend | [Plan](A4-plan.webp) | [Aerial](A4-air.webp) | [Both views](A4-views.webp) |

- **Fern Step.** Climb north through the two drained channels and cross above the glasshouse. Keep the upper walk clear behind the houses.
- **High Weir.** Reach the spillway from the northwest corner of the turbine court. Keep the walk above water and bridge the discharge below the Fir Saddle track.
- **Silt Yard.** Walk up the timber slip from the river and turn west behind the cab. Leave space for a barge without blocking the quay.
- **Root Bend.** Keep a clear aisle through each orchard at northing 24. The side ramps should let a crew reach the raised market from either grove.

## Blockout handoff

These are design proposals for the 5 km world. Use [world.json](../world.json) for the town centres and route graph. Each town has one 12 m road and three 7 m truck tracks. Follow the named exits to their next nodes, blending out to the atlas bearings beyond the sheet. Keep a covered place to dismount and a walkable alternative when a convoy stops. The towns remain contested.

- All plan coordinates use local metres east and north from the town centre. Each pad stores label, centre east, centre north, width, depth and proposed height. A pad can represent a group of homes, crops or an open yard.
- Links run from the sheet edge toward town. Lanes start with width in metres. The dotted 2.5 m routes are for pedestrians. Looks list A then B. Details give a feature type followed by its centreline points. Dark strips with coloured edges mark these special features. Their crossings need the vertical treatment described above.
- From this folder with Sharp on the Node module path, run `node ../approaches/draw.cjs --towns` to validate and redraw the ten new plans. Run `node ../approaches/check.cjs` for the original approach sites. The [earlier atlas](../approaches/README.md) owns C2 and L1.
- Validation checks atlas links, connected routes, pad separation and road clearance in plan view. Test slopes, bridge headroom, truck turns, cover and traversal in engine before locking the layout.
