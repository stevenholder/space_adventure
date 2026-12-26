# Life aboard the Frontier stations

Follow the [home station handoff](../../homes/stations/README.md) and [offline station gallery](../../homes/stations/index.html) from the capital lifts through Tidemark, Cinderbank and Ilex to their outbound freighters.

Use the [interplanetary implementation and playtesting plan](../INTERPLANETARY-SUPPLY-OPUS.md) to test pier transfers alongside passenger service.

Open the [offline gallery](index.html). Select a room to compare the factions, then try 70, 150 and 230 seconds to see successive boarding waves. The night and suspended service controls preview alternative shifts. Select any plate to enlarge it.

The 40 WebPs cover three public deck plans, eighteen room plans, fifteen paired views, three freight plans and a [shared freight study](freight-triptych.webp). Use the plans for placement and the paintings for light, materials, faces and gestures. A painted atrium, window or extra ship does not define playable geometry.

| Hub | Walk from arrivals | Heavy freight connection |
| --- | --- | --- |
| Compact · [Breakwater Watch](CS-overview.webp) | Follow twin white lamps to [the Chandlery](hub-C-market.webp). A clerk checks the seal on a cold case at the [exchange](hub-C-exchange.webp). Find the crew eating together in the [galley](hub-C-commons.webp). | [Starboard pier](CS-freight.webp) to Haven Lock · blue cases and paired inspection lamps |
| League · [Kiln Crossing](LS-overview.webp) | A rigger leaves the [hangar](hub-L-hangar.webp) for the [Apron Rail](hub-L-market.webp), has a strap repaired, then meets a lot broker in the [assay hall](hub-L-exchange.webp). | [Port pier](LS-freight.webp) to Red Trestle · red trusses and numbered trestles |
| Assembly · [Canopy Vigil](AS-overview.webp) | Follow a sealed sample from [field provisions](hub-A-market.webp) to the [culture exchange](hub-A-exchange.webp). The off-duty shift shares tea before returning to the [alcoves](hub-A-home.webp). | [Starboard pier](AS-freight.webp) to Rainwell · green ribs and white inspection booths |

## Build boundary

Design only for the 5 km Frontier. Start with [passenger operations](../stations/README.md) and the [existing hulls](../capitals/README.md). The hangar deck, pads and public shuttle are the baseline. Furnishings, NPCs, annex, freight pier, interplanetary carriers, heavy ferries and ground cargo aprons are proposed. Keep the deployment closed until geometry, authority and navigation agree.

1. Preserve the 60 × 48 m deck, all five pads, P1 passenger reservation, arrival (0, −17), kiosk (3.6, −12.6) and overflow (0, −7.5). Keep passenger circulation clear. The trolley is movable and only appears beside a parked craft. Validate against the actual ship sweep.
2. Build the rear annex at deck height. Local metres use +X right and +Z toward the hangar mouth. Two 4 m wide, 4 m clear links at X ±20 run from Z −24 to −44. The existing rear wall is solid. Split its mesh and collider, including the block centred at (0, 7, −28), and author enclosed floors, support, boundaries, lighting and safe-zone behavior before opening either door.
3. The annex spans X ±30, Z −44 to −84. From the 4 m entrance hall take either 2 m aisle at X ±10 to the 6 m cross hall centred at Z −64. Fit 2.4 m doors to this hall. The shop and service desk flank the exchange. Across the hall put the canteen between two four-berth rooms. Fit the restricted pier entry to the service side of the cross hall. Keep bedrooms outside through traffic.
4. Read [plans.json](plans.json) as station ID → room templates. Add each centre [x,z] to local door, post, fixture and path coordinates. Fixture tuples give label, x, z, width, depth and kind. Instantiate both home centres with separate occupants. Dashed room paths are visitor examples. Bake staff paths around fixtures and validate the full trip in both directions.

## Crews without players

[life.json](life.json) supplies staff, activity and sound for each room. Use the authoritative shuttle phase when available. For the preview subtract the line offset (0/80/160 s), wrap at 240 s and use busy actions from 60 inclusive to 116 exclusive. Clear the ramp at closure. Keep a clerk on duty at night and move conversation into the canteen. During a shutdown keep staff working locally and stop new passenger queues. Freight activity follows manifests independently.

Give each resident a stable ID, berth and job. Advance assignments offscreen. On approach restore the current task out of sight, reserve a free post, walk there and release it on interruption. Stagger breaks. A full queue sends a customer to the canteen. Never occupy player seats, kiosk access or vehicle approaches. Limit sound to the nearby room. Let arrivals see the freight status through glass or on the exchange board without walking through the warehouse.

## Home-world freight to the surface

At touchdown follow the [capital freight yard handoff](../aprons/README.md) for the lifting platform, controlled storage and outbound truck gates.

Use the [six ship plans](../fleet/README.md) and [transfer gallery](../fleet/index.html) for broadside loading and stern delivery. Recess the last 6 m of the pier around the ferry stern. Leave the transfer path straight for full-length cradles.

Use the freight plan alongside the public plan. Both share local axes. The freight sheet isolates the side extension. All sizes below are proposed blockout allowances, subject to measured ship bounds and mass ratings.

- **Dock.** Reserve a 180 × 28 m broadside carrier envelope centred at (X, −126), X = +96 for CS and AS, −96 for LS. Approach from negative Z. Match its side hatch to the station collar at (X, −112). Lock relative motion, confirm the seal and equalize before opening. A 36 × 6 m restricted crew bridge joins the annex to the pier. Keep public traffic out.
- **Unload.** A dockmaster checks origin, faction, destination and shipment ID. Align the cargo deck at Y = 0. Keep 16 m width and 10 m height clear through the collar, warehouse, stern opening and ground ramp. Move one loaded cradle at a time along constant X. Use a 12 m wide × 24 m long × 8 m high maximum including restraints. Test a tank and a folded spacecraft separately. Hold oversized or overweight loads aboard the carrier for a compatible ferry or packaged shipment. No scaling assets to fit.
- **Sort.** A tally clerk scans sealed armor, weapon and ammunition crates into separate secured stores. A gantry moves pallets sideways off the transfer line. Reserve the hold for disputed pallets. Leave an unaccepted vehicle aboard until its full route is available. Keep crew behind rails while moving loads. Show the next destination, queue and delays on the exchange board.
- **Dispatch.** Reserve a dedicated heavy ferry and the matching capital cargo apron before moving stock. Fit a 36 × 44 m ferry with its stern at Z −18 and nose toward +Z. Load one vehicle cradle or a manifested pallet batch within verified limits. A marshal clears the bay, closes the hatch and releases the ferry on its own flight path. Never use P1 or the passenger shuttle hold.
- **Receive.** Build a separate level apron at each named capital with a straight unloading lane, secure crate store, vehicle yard and truck access to the existing road network. Survey terrain, landing clearance and passenger separation before fixing coordinates. Unload tanks into the yard, cradled ships into a commissioning bay and crates into controlled storage. Only ground receipt makes them available for authorized issue.

Record one authoritative location per shipment or serialized vehicle. Transfer ownership of custody atomically from home inventory through carrier, pier, ferry and capital receipt. Persist a unique transfer ID and reject replay. A missed slot leaves cargo with its last confirmed custodian. A diversion or lost connection needs reconciliation before reissue. Never grant items from an ambient animation.

Keep the [supply war](../../../FRONTIER-WAR.md) outbound raw flow intact. Finished goods are a separate inbound manifest. Do not silently convert them to supply cases, bypass quartermaster or vehicle eligibility, or create free stock at a shop. Start with read-only status until production costs and issue rules are approved.

## Acceptance

Walk from each spawn to all six room types and back with both links open, then one link closed. Watch an entire cycle with no players, join during boarding, stop service and resume. Check that sleeping residents have a quiet route and no clerk blocks a door. Run concurrent passenger and freight arrivals. Sweep the largest loaded cradle through every hatch, test all three crate classes, a full warehouse, a blocked apron and a disconnect during receipt. Reconcile counts and unique IDs after retry.

From this folder with Node and Sharp available, run `node draw.cjs` and `node gallery.cjs` to regenerate diagrams, data and gallery in the repository. Run `node check.cjs` for image decoding, links, sampled room clearances and shift text. These checks leave collision, flight and economy tests to the playable build.
