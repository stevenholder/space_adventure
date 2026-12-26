# Supply depots • From convoy to outpost

Use the [interplanetary implementation and playtesting plan](../INTERPLANETARY-SUPPLY-OPUS.md) to verify imported cargo at all six depots.

For finished supplies arriving from town, see the [twelve processing facilities](../processing/README.md) and [production preview](../processing/index.html).

For the earlier stage of production see [raw freight from camps to towns](../camps/README.md). Towns process raw cases before distributing supplies.

Continue with the [frontline outpost handoff](../outposts/README.md) for receiving, storage, troop issue and vehicle bays at all six destinations.

Open the [offline gallery](index.html). Select a depot and step through receiving, storage and dispatch. The final step places the depot beside its destination. Try 200 and 201 cases in the depot with 12 at the outpost, then cut the road. The stock preview is illustrative and runs locally.

| Example route | Art | Operations | Destination |
| --- | --- | --- | --- |
| Haven Lock → **Davit** → Breakers | [Three views](C5-shift.webp) | [Yard](C5-yard.webp) · [Storage](C5-store.webp) | [Breakers](../posts/C9-plan.webp) |
| Haven Lock → **Beacon** → Buoy | [Three views](C6-shift.webp) | [Yard](C6-yard.webp) · [Storage](C6-store.webp) | [Buoy](../approaches/C10-plan.webp) |
| Red Trestle → **Auger** → Hearth | [Three views](L5-shift.webp) | [Yard](L5-yard.webp) · [Storage](L5-store.webp) | [Hearth](../approaches/L9-plan.webp) |
| Red Trestle → **Anvil** → Sinter | [Three views](L6-shift.webp) | [Yard](L6-yard.webp) · [Storage](L6-store.webp) | [Sinter](../posts/L10-plan.webp) |
| Rainwell → **Calyx** → Pollen | [Three views](A5-shift.webp) | [Yard](A5-yard.webp) · [Storage](A5-store.webp) | [Pollen](../posts/A9-plan.webp) |
| Rainwell → **Spore** → Seed | [Three views](A6-shift.webp) | [Yard](A6-yard.webp) · [Storage](A6-store.webp) | [Seed](../posts/A10-plan.webp) |

The six paintings show an approaching convoy, a store interior and an outbound load. Use the north-up maps for orientation and the workflow sheets for handling sequence. Shelf counts, cargo types, staging positions and crew routines are visual proposals. Existing dimensions and collision take priority over the art.

## Build the first shift

Start with **Beacon → Buoy** beside Stillwater. Follow a case from the [capital yard](../aprons/README.md). Preserve the original [approach plans](../approaches/README.md) and [depot atlas](../posts/README.md). Keep the route usable in both directions.

1. Bring the lead truck off the highway at the west bay. Keep following vehicles clear of the turn. With the truck stopped, the receiver checks the batch and signals a covered transfer. Reserve a separate spot for damaged cases. Do not count the same shipment again when a pallet crosses the warehouse threshold.
2. Follow the insulated cases into the cold store. Leave the pedestrian connection to Kelp, both amber lights, the player counter and capture access visible. A clerk checks the seals while the driver returns empty bins. With no shipment, play local maintenance and inventory checks.
3. Pick a smaller batch for Buoy at the east bay. Show a loader working during the server job's loading wait. Remove the outgoing batch from the visible racks when the job reserves it. Keep the highway clear of waiting trucks. Once released, follow the east road to the covered dismount behind Buoy's offset gates.
4. At the outpost, move cases to the receiving point and update visuals from the server receipt. Keep the Stillwater route open. If the road changes hands, follow the authoritative reroute, return or loss. Never credit the intended recipient just because an animation ended.

## Differences at the other yards

| Depot | Receiving and storage | Distribution and return |
| --- | --- | --- |
| Davit | Use the twin davits north of the highway, dry rescue stock at the east freight stacks and take the pick list to the west gear racks. | Release toward Breakers. Keep the southern fuel canopy for returns. |
| Auger | The north scale takes arrivals. Compare the weigh ticket with the sealed cases in the garage cage. | Assemble westbound loads near the slant hoist. Reserve the south scale lane for returns. Keep the overhead conveyor clear of the Cuttings trail. |
| Anvil | Lift spare motors at the west stand and separate the small service kits inside the engine shed. | Call the next truck to the east scale for Sinter. Route repairs around the southwest loop. The Anvil heavy shuttle stops at Red Trestle. |
| Calyx | Receive under the petals. Keep nursery trays on the northern circuit to the seed hall. | Stage the Pollen load at west dispatch. Tank crews keep the southern loop. |
| Spore | Reach the rear of the crane from the north loop. Show the stock level by hiding loads while keeping the rack frames and collision. | Take picks to the awning. Send the next load east to Seed without closing the High Weir approach. |

## Placement and inventory

- The [structure list](depots.json) selects reference objects from the [site files](../../../../server/data/frontier/sites). Numbered circles locate those objects in local east/north metres. Use an adjacent clear surface for truck stops. Never spawn inside the reference mesh. Validate handcart crossings, roof clearance, trailer swing and pedestrian paths in the playable site.
- The [layout file](../../../../server/data/frontier/layouts.json) supplies approximate pad rectangles and route links. Local lane widths and marks come from the site files. Gold and teal trace the example inbound and outbound links. The [world graph](../../../../server/data/frontier/world.json) also permits other suppliers and destinations. Do not force a fixed capital-to-depot chain.
- Follow the [supply contract](../../../FRONTIER-WAR.md), [war settings](../../../../server/data/war.json) and [road scheduler](../../../../server/internal/war/roads.go). A depot holds 400 supply cases and uses four per hour. An outpost holds 80 and uses ten per hour. Neither has a raw store. One case weighs 25 kg. Finished vehicles and equipment on the artwork do not create inventory or imply an import conversion.
- At 100 cases the depot is supplied. At 1–99 show gaps, at zero show empty shelves. For an automatic supply job the source must exceed half capacity and retain the protected reserve after loading. The receiving outpost must be below 40 cases including incoming stock. The preview assumes both sites are owned and connected unless cut, with no other deliveries pending. Eligibility does not guarantee selection.
- A faction job takes up to 20 cases with a 45-second loading wait. The server deducts cases at job creation. Bind pallets to job IDs and use the server's final receipt. The illustrated convoy can include empty vehicles and support crews. Do not duplicate jobs or apply the player truck's 100-case capacity to faction jobs.

## Review

Test a busy arrival and a quiet shift at each site. Walk to the counter and capture mark with a truck stopped, then simulate an interrupted load, disconnect, ownership change and full destination. Confirm there is no duplicate stock or stranded blocking vehicle.

With Node and Sharp available, run `node draw.cjs`, `node gallery.cjs` and `node check.cjs` here. Drawing checks the two road edges per depot. The preview tests exercise stock and connectivity boundaries and decode the artwork. None of these replace a driving test.
