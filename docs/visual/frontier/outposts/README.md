# Frontline outposts • The last delivery

Open the [offline gallery](index.html). Follow a truck from the [supply depots](../depots/README.md) to its receiving point. Select **Troop issue** to compare the store interior with the counter map, then **Vehicle service** to see the bay beside the wider road network. Set stock to zero and receive one full truck. Try occupying the first bay at Buoy and then at Hearth.

| Example delivery | Nearby crossing | Arrival, store and service | Plans |
| --- | --- | --- | --- |
| Davit → **Breakers** | Reed Gate | [Three views](C9-issue.webp) | [Access](C9-yard.webp) · [Counter and bays](C9-bays.webp) |
| Beacon → **Buoy** | Stillwater | [Three views](C10-issue.webp) | [Access](C10-yard.webp) · [Counter and bays](C10-bays.webp) |
| Auger → **Hearth** | Stillwater | [Three views](L9-issue.webp) | [Access](L9-yard.webp) · [Counter and bays](L9-bays.webp) |
| Anvil → **Sinter** | Spindle | [Three views](L10-issue.webp) | [Access](L10-yard.webp) · [Counter and bays](L10-bays.webp) |
| Calyx → **Pollen** | Spindle | [Three views](A9-issue.webp) | [Access](A9-yard.webp) · [Counter and bays](A9-bays.webp) |
| Spore → **Seed** | Reed Gate | [Three views](A10-issue.webp) | [Access](A10-yard.webp) · [Counter and bays](A10-bays.webp) |

These are visual and implementation references. The paintings propose crew routines, clothing, props and storage interiors. The maps use existing site data. Preserve gameplay access and current geometry where the art differs. The crossing names orient the player. A delivery to an outpost does not automatically deliver goods to a crossing.

## Start with Beacon to Buoy

1. **Arrival.** Follow the offset gates from the west. Reserve an off-road stop near the covered dismount. The painted truck and any parked scenery represent scale. Find a vacant position with a clear tail lift before placing a live truck. Keep the highway east to Stillwater open.
2. **Receipt.** A receiver compares the shipment ID and seal, then directs insulated cases to the southeast bunker by handcart. Close the receiving lane during the transfer. Let the server finish the delivery once. Show accepted cases on racks only after that receipt. A lost or redirected job leaves no cases behind.
3. **Storage.** Use a short intake shelf, a separate review shelf and a front pick shelf. Move stock between these as a visual effect. Give the clerk a roster check and empty-bin return when no truck is due. Let empty shelves reveal shortages without removing collisions. Keep the path to the counter and the raised keep stair clear.
4. **Troops.** A clerk hands over a cold case or pack at the counter. A returning crew member leaves by the covered walk. Keep the queue to one side and release idle positions when players approach. The pack is a visual cue. Do not add a free item grant or charge the supply store for an idle animation.
5. **Vehicles.** Carry a service module to a parked vehicle outside the bunker bay. Show a mechanic checking a latch and returning an empty carrier. Leave the actual loan point and its exit clear. Buoy has a single bay, so a blocked bay must not create a second vehicle or consume stock.
6. **Interruption.** On capture, stop old-owner handoffs, release reservations and re-read stock, owner and current jobs. Restore crew tasks from stable IDs after re-entry. Never replay a receipt on reconnect.

## Local routines

| Site | Receiving and storage | Distribution |
| --- | --- | --- |
| Breakers | Bring Davit loads to the eastern truck stand. Separate wet returns from dry bunker lockers. | Send rescue packs to the counter. Service crews use the boatshed side. Preserve the southern sea wall steps and both loan points. |
| Hearth | Check the Auger load east of the keep and move sealed parts to the western store during a clear crossing. | Issue packs from the store and bring service bins to the loft. Keep returning carts away from the ridge walk and both gates. |
| Sinter | Stop on the cabin side of the west approach. Escort a cart across to the outer store only when the lane is held. | Carry replacement filters into the service hall. Use the stack as a landmark and keep both trench exits clear. |
| Pollen | Receive cases on the south lane and sort them in the field store. Keep botanical trays separate from issued packs. | The desk serves troops under the petals. Carry rover supplies south toward the fuel stand. Protect the northern walk and the single store bay. |
| Seed | Receive under the west petals. Use the road for heavy loads and the dry store beside the vault for sealed cases. | Issue waterproof kits near the desk and move vehicle modules by cart. Leave the reed walk for pedestrians and both vault entrances accessible. |

## Reading the plans

- **01** shows the depot link in gold, the crossing link in teal and other connections in grey. Numbers follow receipt, storage and service. They locate reference objects, including scenic trucks and crates. Survey adjacent clear space before choosing stops. Broad lanes follow local site roads. Dark blocks are approximate atlas pads.
- **02** shows Q for the trade counter, C for capture and V for the building's vehicle bay markers. The 5 m grid faces north. See [locations.json](locations.json) for local east/north coordinates, authored mark heights and the originating structure for each bay. V numbers follow the order of the site data. The server chooses among eligible markers.
- Both sheets project upright collision boxes intersecting 1.25 m above each piece origin. The projection omits sloped pieces, steps, overhead structures and terrain relief. It cannot certify vehicle clearance. Buoy's capture mark is 4.8 m high. Keep its vertical route intact.
- The generator reads the [site placements](../../../../server/data/frontier/sites), [building geometry](../../../../server/data/frontier/solids), [layout links](../../../../server/data/frontier/layouts.json) and [world graph](../../../../server/data/frontier/world.json). The [activity file](outposts.json) selects reference objects. Check [the original atlas](../posts/README.md) and [Stillwater approaches](../approaches/README.md) for the broader environment.

## Supply behavior

Follow the [supply contract](../../../FRONTIER-WAR.md), [war settings](../../../../server/data/war.json) and [server checks](../../../../server/internal/server/capture.go). An owned outpost holds 80 supply cases, uses ten per hour and has no raw store. A faction truck carries up to 20. Cases already dispatched are deducted at source. Show loss, redirection or partial receipt according to the server.

| Cases | Visual state | Eligible member |
| --- | --- | --- |
| 0 | Empty racks, idle crew | No local respawn or vehicle loan |
| 1–19 | Short, sparse shelves | A connected respawn costs one. No vehicle loan. |
| 20–80 | Supplied, visible pick stock | A connected respawn costs one. A successful loan costs ten. |

A cut route blocks respawn. The current draw check separately requires ownership, counter range, an allowed vehicle, adequate stock, no existing loan and a clear bay. The preview assumes these personal conditions and compares two independent actions. Its receive button represents a normal connected transfer. It does not predict the scheduler. Painted vehicles, repairs and crew activity are art direction. Preserve the allowed vehicle list and current gameplay rules.

## Review

Drive the longest truck through each approach. Walk the counter, capture path and each bay with a delivery active. Test an empty store, one full delivery, a second loan request, an occupied bay, road loss, ownership change and reconnect. At 20 cases a successful loan should leave ten, switching the outpost to short.

With Node and Sharp available, run `node draw.cjs`, `node gallery.cjs` and `node check.cjs` in this folder. These check route edges, gallery state changes, image decoding and local links. Driving, animation and collision still need a playable test.
