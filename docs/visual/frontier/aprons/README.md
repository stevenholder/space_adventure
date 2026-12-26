# Capital freight yards

Follow the [interplanetary implementation and playtesting plan](../INTERPLANETARY-SUPPLY-OPUS.md) for home shipments, orbital transfers and receipt at all six depots.

Continue through the [six supply depots](../depots/README.md) to see how arriving trucks unload, crews store batches and smaller loads reach the outposts.

Open the [offline gallery](index.html), choose a capital and follow one load from approach to convoy dispatch. Switch roads to compare the two first destinations. Each capital has an aerial painting, three ground views on one sheet, and three dimensioned planning sheets.

These are proposed additions to the 5 km Frontier. Use the [district references](../capitals/README.md) for local landmarks, the [fleet sheets](../fleet/README.md) for the stern interface and the [station handoff](../interiors/README.md) for custody. The paintings establish scale, work and materials. Use the diagrams for blockout. No terrain, safe zones, roads, inventories or vehicles change in this package.

| Capital and ferry | Art | Build sheets | First dispatch |
| --- | --- | --- | --- |
| Haven Lock · Breakbulk | [Quay](C-yard.webp) · [Ground crew](C-work.webp) | [Siting](C-district.webp) · [Apron](C-plan.webp) · [Store](C-store.webp) | Davit → Breakers or Beacon → Buoy |
| Red Trestle · Anvil | [Bench](L-yard.webp) · [Ground crew](L-work.webp) | [Siting](L-district.webp) · [Apron](L-plan.webp) · [Store](L-store.webp) | Auger → Hearth or Anvil depot → Sinter |
| Rainwell · Skimmer | [Terrace](A-yard.webp) · [Ground crew](A-work.webp) | [Siting](A-district.webp) · [Apron](A-plan.webp) · [Store](A-store.webp) | Calyx → Pollen or Spore → Seed |

## Place the yards

District sheets face north. In [yards.json](yards.json), origin is an east/north offset in metres from district zero. On the apron sheet U runs right and V runs up. Add sign × (U,V) to origin. The store sheet has its own centre at apron (+46,+10) and shares its orientation. The district plans predate the current terrain. Project to the capital tangent plane and survey the full footprint before setting elevation or baking paths.

- **Stormgate Freight Quay** occupies a proposed northwest terrace at (−365,180). Extend the sea wall below the pad, drain the truck lane and keep the southern slips open. A marshal follows paired amber lamps while a clerk checks seals under the canopy. Join the Davit road near (−380,0).
- **Ore Lift Freight Bench** sits northwest at (−370,200). Keep the pad off the viaduct and the crane below the flight corridor. Weigh pallets under red trusses. A driver waits at the scale if the weigh ticket disagrees with the manifest. Join the Auger road near (−380,40).
- **Rainwell Freight Terrace** sits southeast at (380,−200). Rotate the apron 180 degrees to preserve northern passenger access. Keep runoff separate from the filter gardens. Under the dry roof an inspector checks wing locks before a folded ship enters commissioning. Join the Spore road near (380,40).

Cyan spurs are proposed connections. Design curved junctions using the actual longest truck and trailer. Confirm the far-side depot route can bypass passenger boarding and civic foot traffic before allowing through convoys. Keep trails out of truck routing. A line on the district sheet gives direction only. Check the [current road graph](../../../../server/data/frontier/world.json), bridge ratings, terrain grade, ownership, route continuity and available storage at dispatch.

## Walk a shipment through the yard

1. **Approach.** Reserve one 168 × 240 m yard's stand, lift, receiving floor and destination slot before descent. Set the 36 × 44 m shuttle centre at (0,82), nose toward +V, stern at V 60. Keep the outer approach free of gantries, trees and pedestrians. Stop the loop for touchdown. Do not use the passenger pad or assume the existing capital protection radius covers this site.
2. **Unload.** After gear lock and engine shutdown, align a level platform from V 60 to 36. Keep a full 16 m wide by 10 m high clear path. The 24 m platform matches the maximum cradle length exactly. Bridge seams continuously and extend the supported floor into receiving. A rigid load needs level support throughout. For a wheeled pallet batch only, test the alternative 2 m rise over 24 m ramp run. Keep V 36 to 0 free for receipt.
3. **Separate loads.** Stop a maximum 12 × 24 × 8 m cradle at (0,16). Translate sideways to (−46,16) without rotation, keeping the full 24 m side opening plus clearance. Reserve the left bay for one heavy load at a time. Inspect tanks in place or move a folded craft to commissioning. Release heavy vehicles through the gate at U −46 with the truck loop locked. Large cradles require a compatible transporter or local commissioning. Never assume a standard freight truck can carry them.
4. **Receive cases.** Send smaller sealed batches to the right store at V 20. Scan shipment ID, lot, class and faction. Quarantine discrepancies in the exception cage. Separate armor, weapon and ammunition racks. Only a confirmed receipt moves the item from ferry custody to the capital. A full destination blocks unloading. Reconnecting after a timeout must recover the last receipt without issuing twice.
5. **Load trucks.** Call empties through U −70. Follow the one-way loop along V −48. Load positions at U −34, 0 and +34 are illustrative. Use the two right positions for cases under the canopy and the left for vehicle support. Stop traffic during forklift crossings. Close each batch against its assigned truck and destination. Stage up to three illustrative trucks on the outbound leg at U +70, subject to measured lengths. Keep drivers on the protected side of the canopy.
6. **Dispatch.** The gate marshal checks the road and next receiving slot. Release by destination and hold back if the road closes. Record one transfer per shipment at truck loading and depot receipt. Keep the [supply war](../../../FRONTIER-WAR.md) case limits, permissions and outbound raw flow intact. Finished equipment requires its own approved issue rules. A cargo animation never creates inventory.

## Playtest and regeneration

Begin with Haven Lock. Walk from passenger arrival to the public viewing edge. Test a full cradle, a pallet batch, a blocked exit, a missed receipt and simultaneous passenger boarding. Sweep deployed doors, ramps and the longest trailer through both gates. Repeat on the quarry grade and wet terrace. During quiet shifts show a clerk counting stock, a parked lift and a driver collecting paperwork. Offscreen progression must conserve all inventory.

With Node and Sharp available here, run `node draw.cjs`, `node gallery.cjs` and `node check.cjs`. Drawing checks road edges and overlap with district block rectangles. The gallery check exercises all 30 selections, decodes 15 WebPs and checks local document links. Terrain fit, clearance, access control and actual deliveries still require implementation and in-game tests.
