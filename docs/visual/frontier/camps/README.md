# Frontier camps • Raw freight to town

Continue each delivery at the [town processing facilities](../processing/README.md) for receiving, production and loading supplies onto depot trucks.

Open the [offline gallery](index.html). Choose a camp and a track. Step from gathering to storage and loading, then compare the route with the receiving town plan. Try 19 cases and 20 cases at camp, reduce free space in town, or cut the route to see when a faction truck can be considered.

| Camp and featured material | Art | Plans | West · East |
| --- | --- | --- | --- |
| **Kelp** · Silica | [Gather, store, load](C7-shift.webp) | [Field](C7-yard.webp) · [Loading](C7-load.webp) | Bell Sound · Low Wharf |
| **Moraine** · Ice | [Gather, store, load](C8-shift.webp) | [Field](C8-yard.webp) · [Loading](C8-load.webp) | Rime Bay · Sailbank |
| **Scoria** · Sulfur | [Gather, store, load](L7-shift.webp) | [Field](L7-yard.webp) · [Loading](L7-load.webp) | Rust Basin · Tongs |
| **Cuttings** · Silica | [Gather, store, load](L8-shift.webp) | [Field](L8-yard.webp) · [Loading](L8-load.webp) | Flint Row · Cinder Cut |
| **Moss** · Resin | [Gather, store, load](A7-shift.webp) | [Field](A7-yard.webp) · [Loading](A7-load.webp) | Root Bend · Silt Yard |
| **Lichen** · Crystal | [Gather, store, load](A8-shift.webp) | [Field](A8-yard.webp) · [Loading](A8-load.webp) | Fern Step · High Weir |

The paintings propose how the shift looks. The local resource types come from actual site nodes. The crew, handling equipment and store interiors are design proposals. The current economy counts generic raw freight cases. Keep resource gathering by players separate from automatic camp production. Neither a painted mineral nor a handling animation creates a new recipe or credits extra inventory.

## Follow a shift

Start with Moraine to Sailbank for the Stillwater area. Use the [existing camp atlas](../posts/README.md) for the wider setting and the [town plans](../towns/README.md) for receiving.

1. **Gather.** A pair of workers brings a sled from the northern ice to the work tent. Give the clerk a sample tray and a place to set a rejected batch aside. Keep the path past the granite notch open. The dish should remain visible from the Haven Lock trail.
2. **Store.** Stage the cold batch in the insulated container near the hut. Show incoming, sealed and reserved cases separately. Move a cart across the track only when clear. Allow players to reach the counter without walking through a lift sweep. When full, show inspection and empty sled returns while production is capped.
3. **Load.** Take the sealed cases to the eastern shoulder near the truck reference. Find a clear stopping place alongside the scenic vehicle. Give the marshal a view of the exit. Keep the through track clear, close the truck bed before departure and send empty carriers back to storage.
4. **Deliver.** Take the east track to Sailbank. At the town, survey a pull-off near receiving and keep the drying loft approach passable. Pass accepted cases to town storage once. Show a clerk closing the manifest after server confirmation. If ownership changes, follow the server's route, return or loss result. Do not ghost a delivery into the original town.

## Local differences

| Camp | From resource to rack | Truck handoff |
| --- | --- | --- |
| Kelp | Bring silica from the shore to the sorting table. Drain wet bins beside the creels and stack dry cases in the shed. Keep the ore baskets separate. | Load near the western truck on the north bank. Leave room for a motor cart between the boat slip and repair tent. |
| Scoria | Bring sealed sulfur bins to the mineral check beside the jacks. Store batches under the western canopy with iron cases in a separate row. | Use the eastern stand. Keep the repair queue and northern periscope trail open. |
| Cuttings | Grade silica stone by the saw, then stage banded cases under the southeast canopy. Preserve the walk behind the slabs. | Pause cart movement for passing trucks. Load on the north side of the track at the east stand. |
| Moss | Inspect resin jars near the potting bench. Carry padded trays to the raised hut. Keep the alternative path by the tree blind open. | Stage near the west cart on firm ground. Keep trucks and lifts off the wetland boardwalk and leave the covered rover accessible. |
| Lichen | Grade crystals near the ring aerial and nest them in divided cases inside the survey hut. Keep the antenna sightline from Fern Step. | Take cases to the southern cart. Keep the Rainwell trail open and preserve the Calyx junction below the granite. |

## Placement

**01** plots all 23 resource nodes with grades and local east/north metres. Gold and teal mark west and east town tracks. Other solid links are tracks to additional sites. Dashed links are trails. Track lines end at the local layout boundary. The game world continues beyond the drawing.

**02** enlarges the work area. Numbers locate inspection, storage and loading references. Teal squares show counters and pink squares show capture marks. Keep road traffic, idle crew and staged cases clear of both. Use [locations.json](locations.json) for coordinates and [camps.json](camps.json) for the proposed role of each object. A cart or standing truck is a landmark. Choose an adjacent free space for a live vehicle after checking the terrain and turn.

The generator reads [site data](../../../../server/data/frontier/sites), [layout links](../../../../server/data/frontier/layouts.json), [structure geometry](../../../../server/data/frontier/solids) and [world connections](../../../../server/data/frontier/world.json). Blue outlines approximate upright collision boxes crossing 1.25 m above each piece origin. Slopes, steps and overhang clearance need an in-game survey. Grey local paths are narrow crew access. Keep trucks on vehicle tracks.

## Rules for implementers

- Use [war settings](../../../../server/data/war.json), [dispatch logic](../../../../server/internal/war/roads.go) and the [supply contract](../../../FRONTIER-WAR.md). A camp produces up to 30 raw cases per hour and holds 90. Its separate supply store holds 40 and uses four per hour.
- A faction raw job needs a full 20 cases at source and room for 20 at a connected friendly town after accounting for incoming jobs. The two direct destinations are examples. The scheduler compares available sources and routes, prioritizes supply jobs and may select another town. The gallery tests a single candidate under friendly ownership.
- At job creation the server deducts the load. Represent those cases on the truck during the 45-second loading wait. Do not subtract again at departure. Keep one visual pallet group per job ID across reconnects. A player freight truck has separate carrying limits.
- A town can hold 200 raw cases and process up to 40 per hour into supply when space permits. Preserve outbound raw shipments to the capital as well as [depot distribution](../depots/README.md). Never count a camp delivery as finished equipment.

## Review

Drive both tracks at each camp. Check the counter, capture approach, longest vehicle, cart crossing, and a shift with no players present. Test a nearly full destination, road loss, reroute and reconnect. Compare the camp, truck and town totals before and after a delivery.

With Node and Sharp available, run `node draw.cjs`, `node gallery.cjs` and `node check.cjs` here. Drawing checks the direct town links. The gallery checks exercise the dispatch preview and decode the sheets. Driving and collision checks remain gameplay work.
