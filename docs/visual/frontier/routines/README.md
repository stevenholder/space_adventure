# Between shifts • A Frontier that keeps moving

Choose civilian, watch and specialist silhouettes from the [faction field kit](../kits/index.html). Preserve the same visible layers across vehicle and shift handoffs.

Match each job to the [fleet register](../fleets/index.html). The [vehicle handoff](../fleets/README.md) distinguishes service concepts from the current vehicles and their holds.

[Open the offline atlas](index.html) · [Faction routes and activity anchors](routines.json) · [Owner decisions](../../../FRONTIER.md) · [Living world](../LIVING-WORLD.md)

Open the HTML locally. Choose a faction and replay an unattended supply run. Scroll to the network diagrams for both borders, open a painted scene at full size or search 42 ground locations by ID, job or work area. The three station plans link to the existing capital studies.

These are proposed routines and a tabletop model for the 5 km Frontier. The pictures guide visual review only. The game server remains authoritative. No new actors, economy rules or simulation services are installed by this package.

## Three communities

| Faction | Service graph | Daily life | Field team | Night shift |
| --- | --- | --- | --- | --- |
| Breakwater Compact | [Haven Lock](network-C.webp) | [Dock market](life-C-market.webp) · [Mill and clinic](life-C-crew.webp) | [Buoy relief](life-C-patrol.webp) · [Medical freight](life-C-convoy.webp) | [Tow bay](life-C-night.webp) |
| Kiln League | [Red Trestle](network-L.webp) | [Workers’ street](life-L-market.webp) · [Machine crew](life-L-crew.webp) | [Sinter relief](life-L-patrol.webp) · [Axle delivery](life-L-convoy.webp) | [Repair yard](life-L-night.webp) |
| Canopy Assembly | [Rainwell](network-A.webp) | [Garden market](life-A-market.webp) · [Field crew](life-A-crew.webp) | [Seed relief](life-A-patrol.webp) · [Cold chain](life-A-convoy.webp) | [Mobile clinic](life-A-night.webp) |

Each scene pairs an elevated view and a human-scale interaction. Repeat a few familiar faces. Let the person who signed for a crate be the one unloading it later, if their shift and location permit. Anchor identity in a work order, clothing, tools and voice. Preserve the same body, job ID and carried item across changes in simulation detail. Give the relief worker a separate identity.

- **Compact** — Sailbank fibre becomes clinic wrapping. A dispatcher at Beacon checks the cold packs. The paired lamps above the loading bay go dark one at a time after the last truck leaves. Rescue crews at Davit cover the other border. At Breakwater Watch a clerk counts returned medical racks.
- **League** — Cinder Cut grades ore for Anvil. A foreman matches a machined axle to an outstanding repair. A rigging crew lowers it into a cradle while the next shift eats on the street below. Auger receives scrap and empty frames. Kiln Crossing weighs outbound cages.
- **Assembly** — High Weir sends filter cartridges to Spore. A biologist releases chilled cultures after the carrier passes inspection. The relief crew moves late samples into backup refrigeration. Calyx receives empty trays. Canopy Vigil separates sealed samples and used carriers.

Inputs support production. They never transform directly into finished loads through a route change. Adopt existing item and recipe IDs during implementation. The example cargo names are descriptive. Keep the automatic capital-to-home leg protected until ship combat is supported.

## A day without players

Use the proposed [solar clock](../weather/README.md) for local presentation. Run job deadlines on shared server time. A truck arriving after sunset still needs a receiver. Keep essential work staffed through shift change. The following hours are a first tuning pass.

| Local hour | Civilian activity | Watch and freight |
| --- | --- | --- |
| 04–07 | Bakers, cleaners and market crews arrive before the crowd. Lights turn on by stall. | A dispatcher checks actual stock. Outgoing and incoming sentries overlap for a handover. |
| 07–12 | Workers walk from housing to workshops. Carts return with empty bins. | Release a reserved load only when the destination has room and a supplied route. Inspect the next gate. |
| 12–16 | Food queues peak in shade. One crew eats while the other keeps the service desk open. | Fitters service a vehicle. A foot patrol returns with a road report. |
| 16–20 | Traders count unsold goods. Shuttle arrivals create a short burst of foot traffic. | A relief driver signs the return manifest. Engineers inspect a reported blockage. |
| 20–04 | Homes light up unevenly. Keep a clinic, a late meal stall and a quiet maintenance crew active. | Reduce routine departures. Retain a receiving clerk, a recovery team and a watch. |

Choose offsets from stable worker and day IDs. Never start every shift at the same minute. Give a worker a home or bunk, work area, relief point, current task, carried object and fallback shelter. A trip has a purpose, a pause and a return. Wait for a free service position. If it stays occupied, defer the errand instead of stacking bodies at the door. Keep ambient crowds cosmetic. No duplicate quest giver, free items or loot from a change in detail level.

## Reading the plans

Local sheets project [server layout](../../../../server/data/frontier/layouts.json) pads, approach lines and internal lanes from `5e34315a` in east/north metres. Cyan identifies civilian activity, amber identifies work and coral identifies watch duty. The numbers are independent anchors. Resolve a reachable door, waiting area or outdoor position near the named pad. Never spawn at the footprint centre by default. Cross-check the actual site model, elevation, water, traffic and collision. A crossing like [Spindle](maps/Y1.webp) has different levels that overlap in plan view. Grey lanes can be pedestrian. The [route atlas](../routes/index.html) determines vehicle access.

The three network diagrams show graph connections, with a primary chain, one northern diversion, a second border, a local relief route and a trail patrol per faction. They are schematic and omit minor stops. Follow road and track samples in the current server plan. Dashed foot links never carry trucks. The same link can serve both outbound and returning crews.

## Stillwater implementation order

1. At [Sailbank](maps/C2.webp) bind the first worker to the loom hall and the first outbound batch to dispatch. Deliver the input to [Beacon](maps/C6.webp). Start the freight test with finished medical stock already available. Keep the input job separate from the delivery job.
2. Check [Buoy](maps/C10.webp) and [Stillwater](maps/X1.webp) access. Reserve one load. Show the stack shrink, driver board and watch wave the truck out. Hold a clear lane at the first service stop. Keep waiting vehicles away from the bridge. The [Buoy approach](../routes/sheets/C10-X1.webp) has five local turns.
3. At Buoy the watch confirms the last leg. Patrols leave an occupied post only when relieved. Inspect, report, escort if assigned, then return. A threatened gate requests support. Civilian crews shelter behind the last safe junction and pause nonessential trade. Do not put new guards on a neutral crossing simply because a painted scene shows them.
4. On receipt, increase the destination stock once. Show the receiver move a sealed case off the truck and release the empty carrier. A loss instead raises one distress report and a recoverable claim. A closed Buoy before dispatch sends a legal diversion through Sailbank to Icehook. Stage there. The footpath from Icehook does not deliver anything to Stillwater.
5. Exercise the same service against Sinter–Spindle and Seed–Reed Gate. Swap dispatch direction where the controller changes. Local architecture survives occupation. Replace uniforms and access checks only after authoritative ownership changes. Restore workers gradually after repairs.

## Persistent simulation contract

Use the existing [interest tiers and regional conditions](../LIVING-WORLD.md). The following details extend that proposal.

- Keep a persistent job ledger separate from the immutable terrain pack. Identify each shift, shipment and recovery claim by stable ID. Store faction, crew, vehicle, origin, receiver, item quantities, route revision, leg index, along-leg distance, last simulation time, due time and outcome. Keep a single writer for each job across handoffs.
- **No observers.** Process due events in time and ID order. Advance the previous scheduled time to the next deadline. Keep production bounded by inputs, stock capacity, available crews and outstanding demand. Apply a bounded batch per tick and persist the cursor. Leave excess work queued. Do not replay a night's worth of visible crowds when someone joins.
- **Approaching observers.** Restore the recorded vehicle, cargo and crew once at the current route position. Two players arriving together see one job. Defer materialization if the point is occupied. Never transfer a truck through a gated road. Keep the detailed simulation while combat or unloading is active. On departure, save the resolved state before returning to the distant queue.
- **Settlement.** Reserve and decrement available origin inventory together. In a single transaction consume the reservation and record exactly one receipt, alternate-stage balance or loss claim. A recovery consumes the claim once. Recheck access and receiving capacity at each junction and before unloading. If ownership changes, hold at a safe approach or return with the same manifest. Deduplicate retries and notifications by job ID and transition.
- **Autonomy limits.** Prefer maintenance, relief and limited patrols when empty. NPCs alone may take only crossings and outposts adjacent to supplied ground. Preserve capital protection. Rotate the active border and compare all three factions under identical elapsed times. NPC freight provides a slow baseline. Player loads carry more and pay more. Supply affects available services, repairs, garrisons and vehicles. It grants no health or damage bonus.

## What the replay verifies

The gallery starts with three finished loads and follows one from seconds 0–1000. It uses rounded surveyed leg distances at illustrative 12 m/s on roads and 8 m/s on tracks, 30 seconds to load, 20 seconds at the gate and 30 seconds to unload. A loss is scripted halfway through the final leg. A closed gate is known before departure. Scrubbing recomputes the ledger from the start. There is no live server connection, simulated combat or saved state.

For runtime acceptance, run an empty region through multiple shifts and restart it mid-leg. Compare against an uninterrupted run. Rejoin during unloading, then disconnect both observers. Close a gate mid-trip, change the receiver's faction, fill the store, contest a crossing and recover the same claim twice. Assert one manifest, conserved stock, no trail trucks, no duplicate crew and no unattended capture outside the permitted sites. Profile queue depth, actor count and time per tick before choosing budgets.

## Refresh

From this directory with Node and Sharp available, run `node draw.cjs`, `node gallery.cjs` and `node check.cjs`. Rerun the parent atlas verifier after changing links. Review each pad index in [routines.json](routines.json) against its name if the layout order changes. The scripts regenerate the diagrams and gallery. The painted scenes are separate WebPs.
