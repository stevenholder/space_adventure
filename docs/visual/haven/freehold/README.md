# The Freehold • Outer country

[Explore Haven](../Explore.html#freehold) · [Regional map](territory.webp) · [Planet](../Planet.webp)

The Freehold holds 64% of the surface including water. Its patrols concentrate on the roads. From Haven Port, the first sign of this country is usually a truck coming through a crossing. Follow that truck home and the rebellion becomes a place where people live. These are proposals for #193.

## The Keel

[Open the city plan for the Keel](keel-plan.webp)

[The Keel](keel.webp) — Cross the salt creek on the south bridge. Look left for the exposed ribs of the wreck and right for the engine ring. The street between them takes you from the working yard through the market to the people who decide which front gets the next truck.

[The Arcade](arcade.webp) — Salvaged ribs carry canvas above the stalls. Follow the queue at the freight scales to find a courier.

[Crew decks](hab.webp) — Shared balconies overlook the market. Laundry, water lines and food gardens distinguish occupied decks from the stripped hull.

[The Exchange](exchange.webp) — At the engine ring, dispatchers move tokens on a relief map as reports arrive from the three fronts.

## Switchyard

[Open the Switchyard plan](yard-plan.webp)

[Switchyard](yard.webp) — Stand under the glass dispatch tower and listen for the crane bell. Flatbeds circle the yard while crews take the underpass from shelter to work. A loaded truck peels away toward Dustgate or Spillway.

[Pod crane](load.webp) — Amber gantries lift sealed pods onto flatbeds. Stay on the striped apron until the hook rises.

[Dispatch tower](tower.webp) — Colored tokens on the board match the loads outside. Look through the angled windows to check which truck is next.

[Four room plans](interiors.webp) show the walking routes inside both hubs.

## Settlements

[Open the Settlements plan](villages.webp)

[Saltwake](brine.webp) — Twin wind pumps lift brine through a staircase of colored ponds. Take the dry path past the racks to find families packing mineral cakes under a communal shade roof.

[Bristlefold](fold.webp) — Herders pitch their homes around the corral mouth. Follow the wool carts toward Dustgate or help a drover bring strays back from the hot springs.

[Driftbank](drift.webp) — An old cargo lighter doubles as a breakwater. Crews haul nets up the slip at dawn and strip salvage for the Keel on the return tide.

## Outposts

[Open the Outposts plan](posts.webp)

[Cairn Relay](cairn.webp) — Three dishes crown a basalt needle. The narrow footbridge gives a clear view of quarry traffic. A failed battery leaves dispatch waiting for a rider to confirm the road.

[Dustgate](weigh.webp) — Every eastbound truck crosses the scale in the rock cut. A cracked axle sends one into the lay-by, leaving the lane open for the next load.

[Skerry Light](beacon.webp) — A tripod light marks the last safe landing before the lava tube. When the lamp goes dark, pilots tie up at Driftbank until daylight.

## Wilderness

[Open the Wilderness plan](wilds.webp)

[Glass Run](salt.webp) — Use the ivory hull rib to sight across the shallow stream. The dry crust carries walkers between the salt works and the grazing country. Trucks sink through it.

[Ember Downs](graze.webp) — Steam rises between the basalt fins. Wait at the blind for the plated herd to cross the orange grass, then follow its tracks toward the quarry.

[Hollow Mile](cleft.webp) — A broken rail curves through pools under a chain of skylights. Start from the skiff landing and climb toward the radio mast. The gaps in the track keep vehicles out.

## Forward depots

[Breaker](../breaker.webp) — Fuel skiffs vanish into the cave under the cliff. Watch for a tanker leaving the upper road toward the Narrows.

[Ash Camp](../ash.webp) — The bucket wheel tips ore into waiting trucks. When the quarry stops, the Iron Pass repair crews run short of metal.

[Spillway](../spillway.webp) — Rows of tankers mark the approach to Sluice Nine. A full rack under the pipes means the next run is close.


## A shift on the far side

A driver leaves the Exchange with a repair order from Ash Camp. The crane crew fits a pod at Switchyard, the driver weighs in at Dustgate and Cairn Relay confirms delivery. A fresh transmission sends a repair truck toward Iron Pass. Empty pod slots at the crane, the moving marker in the Exchange and the truck at the crossing all tell the same story.

| What changes | What players see | How service returns |
| --- | --- | --- |
| Dustgate scale fails | A loaded truck waits in the lay-by. A mechanic brings a spare from the garage. | The mechanic tests the scale and releases the queue in order. |
| Cairn Relay loses power | The board shows the last confirmed position. Dispatch holds the next military load. | A battery run restores updates. A rider can confirm arrival while the mast is down. |
| Skerry Light goes dark | Salvage boats wait at the nets. Foot traffic still reaches Hollow Mile from Cairn. | A keeper replaces the cell or the next daylight tide lets the boats sail. |

Track each shipment once, with a destination, cargo class, vehicle, last confirmed stop and next departure. Reserve stock at loading and credit it on arrival. Persist delays across sessions. NPC crews take outstanding repairs when players leave. A delayed military load buys the alliance time at a crossing. The settlement remains under Freehold control.

Keep food, medicine and civilian salvage on separate manifests. Identify them by canvas covers and a painted open hand. Military pods have hard seals and a matching dispatch token. Give scouts credit for identifying the correct truck. Civilian losses award no progress toward a crossing. Village work includes replacing a pump seal, finding missing animals and towing a damaged skiff.

## Rebuilding the survey

- [Geography](geography.cjs) projects the five original sites and nine additions onto an equal-area disc centred opposite Haven Port. The 700 px rim represents 64% of the full disc area. Use the globe for bearings near the rim.
- [Regional data](region.json) records longitude and latitude in degrees and image coordinates from the upper left. Route integers index the points array from zero. Coordinate pairs are bends in pixels. The numbered pins in Explore.html start at one.
- [Local plans](plans.json) list the painting key, name, grid spacing in metres, footprints and paths. Each footprint gives the name, east and north offsets from centre, width and depth. [Interiors](interiors.json) use the lower left of each room as zero. Fixture locations are centres.
- With Node and Sharp available, run `node draw.cjs` here to export the seven SVG and WebP sheets. In the parent folder run `node draw.cjs` for the planet and `node verify.cjs` for the atlas checks. If moving a site, update its percentage pin in Explore.html using the new pixel coordinates divided by 24 and 18.2 respectively.
