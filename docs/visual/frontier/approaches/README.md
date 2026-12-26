# Stillwater approaches • Field atlas

Follow the [town works handoff](../processing/README.md) for Sailbank's loom hall and Flint Row's saw sheds, including loading for Beacon and Auger.

Follow deliveries into Buoy and Hearth with the [outpost supply plans](../outposts/README.md).

Pair Beacon and Auger with the [depot operations plans](../depots/README.md) for the handoffs to Buoy and Hearth.

[Browse locally](index.html) · [Placement data](layouts.json) · [Stillwater crossing](../stillwater/README.md) · [World plan](../START-HERE.md)

Begin with **Sailbank → Beacon → Buoy**. Take a fibre load out of the mill court, exchange it for medical cases and deliver them through the offset gates. Run the direct Sailbank–Buoy track separately with a stop at service-14. Both trips converge on the same eastern exit toward Stillwater. Each row below opens a dimensioned plan, an aerial painting and two perspectives on one plate. The [offline viewer](index.html) preserves the selected view when changing sites.

| Site | Plan | Overhead | Approach and close view |
|---|---|---|---|
| C2 · Sailbank | [Plan](C2-plan.webp) | [Aerial](C2-air.webp) | [Views](C2-views.webp) |
| C6 · Beacon | [Plan](C6-plan.webp) | [Aerial](C6-air.webp) | [Views](C6-views.webp) |
| C10 · Buoy | [Plan](C10-plan.webp) | [Aerial](C10-air.webp) | [Views](C10-views.webp) |
| X0 · Icehook | [Plan](X0-plan.webp) | [Aerial](X0-air.webp) | [Views](X0-views.webp) |
| L1 · Flint Row | [Plan](L1-plan.webp) | [Aerial](L1-air.webp) | [Views](L1-views.webp) |
| L5 · Auger | [Plan](L5-plan.webp) | [Aerial](L5-air.webp) | [Views](L5-views.webp) |
| L9 · Hearth | [Plan](L9-plan.webp) | [Aerial](L9-air.webp) | [Views](L9-views.webp) |
| X2 · Long Scree | [Plan](X2-plan.webp) | [Aerial](X2-air.webp) | [Views](X2-views.webp) |
| service-14 · Verge repair | [Plan](service-14-plan.webp) | [Aerial](service-14-air.webp) | [Views](service-14-views.webp) |
| checkpoint-08 · Inspection lane | [Plan](checkpoint-08-plan.webp) | [Aerial](checkpoint-08-air.webp) | [Views](checkpoint-08-views.webp) |
| mine-10 · Lake drift | [Plan](mine-10-plan.webp) | [Aerial](mine-10-air.webp) | [Views](mine-10-views.webp) |
| wreck-34 · Lost transport | [Plan](wreck-34-plan.webp) | [Aerial](wreck-34-air.webp) | [Views](wreck-34-views.webp) |
| habitat-12 · Herd basin | [Plan](habitat-12-plan.webp) | [Aerial](habitat-12-air.webp) | [Views](habitat-12-views.webp) |

## Read the route before building

- **Northern diversion.** Leave Sailbank for Icehook and continue by truck to Flint Row. Only infantry can follow the cairns from Icehook down to Stillwater. From Flint Row, compare the track to Hearth with the highway via Auger.
- **Eastern convoy.** Load at Auger and descend through Hearth toward Stillwater. Verify the salvage crane and tow operations leave both gates open.
- **Five first-test stops.** Service-14 belongs on the C2–C10 track and checkpoint-08 on the C6–C10 highway. Mine-10, wreck-34 and habitat-12 are associated with C10–X1. The last two are off-road excursions. Check their actual distance from the fitted road in [world.json](../world.json) before promising a view from a cab. Preserve their anchors unless a terrain survey calls for a local adjustment.
- **Long Scree.** X2 is a future route reservation between Low Wharf and Rust Basin. It adds no dependency to the first playable loop.

## Placement contract for these studies

These are visual proposals for #128 and #151. Use [world.json](../world.json) for spherical anchors, ownership and strategic links. Use [layouts.json](layouts.json) for local blockout dimensions. The diagrams set the intended footprints. The paintings explore light, scale and materials. Expect small differences in roof counts, road bends, lens and placement. All art is generated reference material and stays outside game imports and the CC0 manifest.

- Each site ID resolves to a node or local site. Use north up and the sheet center as local (0, 0). All distances are metres. Width is span, height is 0.7 × span. Apply the [Stillwater spherical placement method](../stillwater/README.md) at each site's own anchor.
- Each pads row gives name, east, north, full east width, full north depth and proposed height above terrain. Resource patches, rock fins, groups of homes and pools use a bounding envelope. Numbering follows array order. Do not turn an entire grouped envelope into one collider.
- Links are undirected local centerlines keyed by neighboring node. For local sites, spur and path connect to the parent route. Sample each approach only to the sheet edge, then fit the continuation to terrain. The highway is 12 m wide, tracks and spurs 7 m, footpaths 2.5 m. Each lanes row starts with its own width followed by centerline pairs. Walls break at null. Keep gate openings and overhead clearances free. The two looks pairs give proposed A and B viewpoints in east/north order.
- Recheck grades, loaded turning circles, runoff, mast sightlines, pedestrian clearance, defense and network behavior in the engine. The background relief is illustrative. Preserve the existing capture and safe-zone rules.

From this folder run `node check.cjs` for atlas links, plan bounds, connected route strips and sampled clearance against rectangular pads. Run `node draw.cjs` with Sharp available to rebuild the WebP plans. Run `node guide.cjs` to refresh this index and the viewer text. Keep the viewer beside its files.

## Site notes

### C2 • Sailbank

Keep the west mill court open for the bale truck. A foot lane behind the stacks rejoins the south highway without going through the market. Step twelve homes up the NE slope. The dryer loft looks down on loading. Cross the irrigation ditch on the Buoy track.

![Plan of Sailbank](C2-plan.webp)

![Overhead study of Sailbank](C2-air.webp)

![Two perspectives of Sailbank](C2-views.webp)

### C6 • Beacon

Receive Sailbank loads from the northeast. Stage cold cases in the two covered bays before sending a convoy east. Leave the west highway open to through traffic. Use the tanks to screen the Kelp trail. The paired lights over dispatch must read from both forks in rain.

![Plan of Beacon](C6-plan.webp)

![Overhead study of Beacon](C6-air.webp)

![Two perspectives of Beacon](C6-views.webp)

### C10 • Buoy

Shift the east gate north of the west entrance. Freight screens the direct view. Both feeder tracks join outside the western gate. Run a covered trench behind the south shelter. Mount the radio on operations and keep the flag swappable. The east road leaves on a raised causeway.

![Plan of Buoy](C10-plan.webp)

![Overhead study of Buoy](C10-air.webp)

![Two perspectives of Buoy](C10-views.webp)

### X0 • Icehook

Cut the shelf between fins. Keep the snowplough apron clear as a passing bay. The orange radar hut overlooks the saddle. Stone cairns mark the foot descent to X1. Step it down in short traverses and leave the truck route open to Flint Row.

![Plan of Icehook](X0-plan.webp)

![Overhead study of Icehook](X0-air.webp)

![Two perspectives of Icehook](X0-views.webp)

### L1 • Flint Row

Feed the saws from the quarry bench and stack slabs east of the service drive. Keep wet access between the sheds. The upper bench gives infantry a long bypass. Screen the lower housing terrace from the saw line with retaining walls.

![Plan of Flint Row](L1-plan.webp)

![Overhead study of Flint Row](L1-air.webp)

![Two perspectives of Flint Row](L1-views.webp)

### L5 • Auger

Suspend the conveyor from hoist to hoppers. Maintain headroom on the Cuttings path. Route inbound trucks along the north scale lane and returns along the south. Keep repair queues in the southeast pocket. The southern fuel rack gives cover without blocking the through loop.

![Plan of Auger](L5-plan.webp)

![Overhead study of Auger](L5-air.webp)

![Two perspectives of Auger](L5-views.webp)

### L9 • Hearth

Suspend a stripped fuselage in the southwest recovery cradle. A patrol follows the high shoulder outside the north wall and rejoins the Flint Row track. Keep both gates passable during recovery. Mount replaceable flags high on the east and west frames.

![Plan of Hearth](L9-plan.webp)

![Overhead study of Hearth](L9-air.webp)

![Two perspectives of Hearth](L9-views.webp)

### X2 • Long Scree

Future reservation only. Keep recovery vehicles off the outside bend. Test the tow line and turning radii on loose ground. The short foot cut passes between boulders to the southern apron. Service-15 belongs on the C3 approach, outside this local sheet.

![Plan of Long Scree](X2-plan.webp)

![Overhead study of Long Scree](X2-air.webp)

![Two perspectives of Long Scree](X2-views.webp)

### service-14 • Verge repair

Reserve the lay-by beside the direct Sailbank to Buoy track. Keep a disabled rover out of the running lane. Carry a spare from the rack to the canopy. Let the arriving truck see the pump over the hood.

![Plan of Verge repair](service-14-plan.webp)

![Overhead study of Verge repair](service-14-air.webp)

![Two perspectives of Verge repair](service-14-views.webp)

### checkpoint-08 • Inspection lane

Span the road above the two scanner piers. Clear tall loads and keep a barrier arm on each side. Direct flagged cargo to the southern inspection bay. Compare stocked and empty trucks as Beacon supply changes.

![Plan of Inspection lane](checkpoint-08-plan.webp)

![Overhead study of Inspection lane](checkpoint-08-air.webp)

![Two perspectives of Inspection lane](checkpoint-08-views.webp)

### mine-10 • Lake drift

Match the mine-10 marker on the X1 basin plan. Leave room for the belt above the loading apron. Fit the adit to the rock face. Take freight south toward the Buoy road. Hold the tailings above the shore and out of the glacial lake.

![Plan of Lake drift](mine-10-plan.webp)

![Overhead study of Lake drift](mine-10-air.webp)

![Two perspectives of Lake drift](mine-10-views.webp)

### wreck-34 • Lost transport

Shut out vehicle access with boulders. Leave a narrow circuit between the ridge and the breached cabin. Recover cases on the east side. Keep an empty frame after salvage so returning scouts recognize the site.

![Plan of Lost transport](wreck-34-plan.webp)

![Overhead study of Lost transport](wreck-34-air.webp)

![Two perspectives of Lost transport](wreck-34-views.webp)

### habitat-12 • Herd basin

Keep the north rim open for the herd. End the observation path short of the pool. Avoid spawning animals on the trail. Use reeds, tracks and bent grass to show where animals were before the player arrived. Keep the meadow free of hard structures.

![Plan of Herd basin](habitat-12-plan.webp)

![Overhead study of Herd basin](habitat-12-air.webp)

![Two perspectives of Herd basin](habitat-12-views.webp)
