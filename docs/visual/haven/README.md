# Haven • Iron Pass and the Narrows

[Explore the offline atlas](Explore.html) · [Planet](Planet.webp) · [Haven as built](../../HAVEN.md)

Design proposal for [#193](https://github.com/stevenholder/space_adventure/issues/193). The owner requested these two studies as companions to Sluice Nine. Use the paintings for materials, sightlines and silhouettes. Use the plans for proposed dimensions. Keep the generated references outside runtime imports and the CC0 manifest.

All three approaches protect the starter roads and leave recruitment optional. The host keeps the crossing owner, work order, stock, queued vehicles and the next dispatch between sessions. A supplied neighbor can send an NPC recovery crew even on an empty server. Players can move more freight or complete a job early. Loss of a post affects services on its route. Keep starter housing, trade and the three recruiters available.

## Iron Pass

[District](iron-district.webp) · [Yards](iron-sites.webp) · [Deck and elevation](iron-works.webp) · [Placement file](iron.json)

![Iron Pass](iron.webp)

The 144 × 12 m deck spans a dry fissure in three 48 m sections. The east end is friendly on arrival. Read the paired red braces above a dust cloud. The switch house faces the traffic lane. Park the recovery truck south of it, clear of the stair at E +84. Run a 2.5 m inspection walk at N −16, ten metres below the roadway. Screen the descent with steel mesh and keep the middle open to the view down the ravine. The west stair climbs behind the barricade.

| Study | Job and visible consequence |
|---|---|
| [Clay Camp](clay.webp) | Potters send heatproof liners up the firing road. If freight stops, stack unsent rings at the market and keep the Kiln bypass open. |
| [Axle](axle.webp) | Collect the tow rig under the gantry. When the truck comes back the crew raises it over the pit. Losing Axle makes the next rig travel from Kiln. |
| [Red Cut](redcut.webp) | The crane takes a replacement section from one of two racks. Leave an empty bay until the welders finish the next section. |
| [Iron Pass from above](ironair.webp) | A stalled load blocks a lane. Secure the switch house, tow the wreck east and deliver a section before heavy freight resumes. |
| [Ash Camp](ash.webp) | The wheel above the quarry identifies the depot. Supply trucks leave at the east gate. A disrupted shipment delays the next patrol without transferring the quarry. |

**First test.** Bring the longest flatbed up the truss run as an empty tow truck reverses into the bay. Let a player cross underneath. A lost yard should delay the operation without stranding anyone on the walk. Save during recovery and resume with the same cargo and one truck.

## The Narrows

[District](narrows-district.webp) · [Yards](narrows-sites.webp) · [Deck and elevation](narrows-works.webp) · [Placement file](narrows.json)

![The Narrows](narrows.webp)

The 168 × 12 m causeway runs north from the Compact shore. Fixed 60 m approaches flank a 48 m vertical lift. Its two cobalt portals rise above the fog. Park the ambulance behind the north stop. Position the southern signal east of the road and triage west. The deck rises from +8 to +26 m above mean sea level. Those heights describe the road surface. Confirm actual hull and overhead clearance after modelling the girders and tide.

| Study | Job and visible consequence |
|---|---|
| [Net End](net.webp) | Fishers lend cold boxes to the clinic. Return them by bus when the fleet comes in. The stalls reopen as the crates arrive. |
| [Fog Bell](bell.webp) | Follow the west buoy line from the horn. When the radio falls silent a lookout at the buoy can still report wakes. |
| [Lifeline](life.webp) | Unload the launch at the pontoon, move patients to the twin wards and stage the ambulance on the south road. |
| [The Narrows from above](narrowsair.webp) | Call a lift from the signal hut. Stop both approaches, let the last bus leave, raise the deck, clear the channel and lock the deck before opening the gates. |
| [Breaker](breaker.webp) | Follow the rear ramp to the cave or watch skiffs leave below the hoist. A missed fuel delivery reduces the next launch group. |

**First test.** Queue an ambulance while a tall launch waits west of the portal. A blocked sensor must hold the lift. An interrupted cycle keeps road gates closed until the deck is confirmed locked. Check rejoining mid-cycle, a player on the moving deck, a skiff under the span and a shore evacuation while the controls are lost. Boat operation and lift controls are proposed mechanics.

## Placement and source

The proposed planet keeps the 1,500 m radius. The 24 points in anchors.json use the original Haven equal-area disc, centred on (600,600) with radius 560. Haven Port defines longitude and latitude zero. Geographic pairs are longitude then latitude in degrees. The flat sheet stretches the poles. Use the globe to see which routes meet. Terrain is illustrative. The 24%, 12% and 64% shares refer to the protected basin, shifting front and Freehold reach respectively, including water.

Each JSON file gives east and north in metres about the bridge midpoint. Nodes 1–5 match the plates. H is the allied base. Road rows contain a type, label and ordered centreline points. Route lengths sum the projected segments. The district grid is 200 m. Fit the roads to terrain before timing trips. Treat the planetary drawing as a route index and the district plans as the more detailed alignment.

Compound entries refer to sites 1, 2, 3 and 5 in that order. Each contains footprints and service lanes in a separate local frame at the site. A footprint gives label, centre east, centre north, full width and depth. Lane arrays hold centreline points. Leave four metres on either side, blend the entrances into district roads and test turning space in engine. Crossing buildings use the bridge frame. Support offsets follow the deck axis. The grid on both detailed sheets is 10 m.

Use local unit east E, north N and outward normal U at the anchor. For offset (e,n) and d = hypot(e,n), the new surface direction is U cos(d/R) + (e E + n N) sin(d/R) / d. Use U at zero. Sample terrain radius separately. Apply the game compass convention from [Haven](../../HAVEN.md) when converting to world axes.

With Node and Sharp 0.34.5 available, run node draw.cjs then node verify.cjs here. The generator writes the district JSON, six editable SVGs, seven WebP maps and the offline globe data. surface.js embeds a WebP texture for local browser loading. The checks sample service lanes against rectangular building bounds and verify image formats. They do not test collisions, traffic rules or vehicle handling.
