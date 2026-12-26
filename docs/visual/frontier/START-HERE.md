# Sunward Divide / Contested Frontier
## World design • 5 km radius

Use the [combined Claude handoff](../homes/launch/LAUNCH-OPUS.md) and [launch facility atlas](../homes/launch/README.md) to join the home factories, site 4 loading halls and home station export piers. The shuttle stands on a separate elevated deck.

Follow the [home station handoff](../homes/stations/README.md) and [offline station gallery](../homes/stations/index.html) from the capital lifts through Tidemark, Cinderbank and Ilex to their outbound freighters.

Use the [home-world industrial atlas](../homes/README.md) and [offline map viewer](../homes/index.html) for Tidemark, Cinderbank and Ilex. Start visual blockout at Lantern Reach and keep the 60-cell economy pilot at Hearthfall. Survey proposed routes before enabling deliveries.

Use the [home manufacturing and equipment issue plan](HOME-MANUFACTURING-OPUS.md) for gathering, recipe costs, finished lots and eligibility tests across the three home worlds.

Follow the [interplanetary implementation and playtesting plan](INTERPLANETARY-SUPPLY-OPUS.md) for home shipments, orbital transfers and receipt at all six depots.

Start with the [master implementation and faction balance plan](SUPPLY-WAR-MASTER-OPUS.md) for shared tests, simultaneous play on all three fronts and world-wide comparisons.

Use the [Stillwater corridor implementation and playtest plan](STILLWATER-CORRIDOR-OPUS.md) to follow supplies from Moraine through Sailbank, Beacon and Buoy to the bridge.

Follow the [League corridor from Cuttings to Spindle](SPINDLE-CORRIDOR-OPUS.md) and the [Assembly corridor from Lichen to Reed Gate](REED-GATE-CORRIDOR-OPUS.md) for the other two fronts.

Follow each camp load through the [twelve town processing facilities](processing/README.md). The [town works gallery](processing/index.html) shows the buildings, conversion and onward depot routes.

Start the raw freight loop at the [six gathering camps](camps/README.md). The [offline gallery](camps/index.html) pairs the camps with all twelve town destinations.

At the six frontline outposts, use the [last delivery handoff](outposts/README.md) and [supply preview](outposts/index.html) for receiving, troop issue and vehicle service.

Follow trucks from the capitals through the [six depot operations plans](depots/README.md). The [interactive depot gallery](depots/index.html) pairs each loading yard with its frontline outpost and previews stock thresholds.

Continue surface deliveries with the [capital freight yards](aprons/README.md) and [five-stage unloading gallery](aprons/index.html). These proposals connect heavy shuttles to depot roads.

For home-world shipments, see the [freighters and heavy shuttles](fleet/README.md) and [step-through cargo transfer](fleet/index.html). Build and test the Compact route first.

For orbital hubs, open the [station interiors handoff](interiors/README.md) and [shift gallery](interiors/index.html). Three existing hangars lead to proposed shops, exchanges, canteens and crew quarters. Keep the rear wall closed until the annex has collision and walk support.

[Orbital passenger maps and timetable](stations/index.html) · [Station operations handoff](stations/README.md)

[Faction clothing, armor and equipment](kits/index.html) · [Field kit handoff](kits/README.md)

[Fleet register](fleets/index.html) · [Vehicle identity, dimensions and deployment notes](fleets/README.md)

[Civilian shifts, patrols and supply runs](routines/index.html) · [Empty-region simulation handoff](routines/README.md)

[Weather and solar clock](weather/index.html) · [Atmosphere implementation handoff](weather/README.md)

[Wildlife and vegetation guide](ecology/index.html) · [Planet habitat map](ecology/planet.webp) · [Ecology handoff](ecology/README.md)

[Travel atlas and field studies](routes/index.html) · [Route measurements and implementation notes](routes/README.md)

[Current build contract](../../FRONTIER.md) · [388 local discoveries](minor/README.md) · [Search the local gallery](minor/index.html)

[Claude Opus implementation prompt — start with Stillwater](STILLWATER-OPUS.md)

[Three faction capitals and orbital stations • maps and concept art](capitals/README.md) · [Offline gallery](capitals/index.html)

[Stillwater site plans, bridge elevation and seven concept views](stillwater/README.md)

[Sailbank, Beacon, Buoy and the rest of the Stillwater approaches](approaches/README.md) · [Offline site viewer](approaches/index.html)

[Strategic map](Map.webp) · [Field map](Field.webp) · [Living world](LIVING-WORLD.md) · [Concept gallery](FIELD-GUIDE.md) · [Placement data](world.json)

Open [Explore.html](Explore.html) from a local checkout with its WebP files beside it. Choose endpoints, close a front or filter local sites. Hover over a field marker to see its access route.

**Decision for #128.** Build toward a 5,000 m radius for `conflict`. The [current world contract](../../WORLDS.md) ships 2,500 m. This documentation changes no running world, saved position, simulation rule or shuttle. Tidemark, Cinderbank and Ilex retain their home capitals. Everyone starts on Haven. The three frontier capitals expand the existing landing sites. The district names below are local proposals.

**Build Stillwater first.** A convoy leaves a rescue port with machine parts, passes a supply yard, and finds the enemy dug in on the lake bridge. The driver can send a squad along the moraine, divert the cargo through a mining town, or hold the bridge for the next truck. The bridge should matter even to a player who never stands on its capture point.

Use the existing faction IDs and authoritative hostility rules. Keep generated studies outside the game imports and CC0 manifest.

## Shape of the campaign

[All eighteen supply depots, camps and outposts](posts/README.md) · [Offline gallery](posts/index.html)

The three capitals lie on the equator at 0°, +120° and −120°. Each pair is 120° apart along the shortest surface arc. At the chosen 5 km radius that gives 10.472 km between cities and a 31.416 km equatorial circuit. A smaller radius shortens every surface trip proportionally. Preserve angles during scale tests.

Three separate borders keep the fighting distributed. Each has a main highway, a northern upland truck route and a southern lowland truck route. The central white area on the polar map is frozen sea. The south ocean continues around the map edge to the opposite pole. Neither pole houses a mandatory victory point. Aircraft can still cross them. Test direct air insertions separately before allowing supply delivery by air.

Each faction starts with a capital, four towns, two depots, two camps and two outposts. Nine additional crossings start neutral. One station serves each capital exclusively by shuttle. The 81 undirected edges include 3 shuttle links. No surface objective requires flight.

| Local government | Capital and orbital port | Visual read and function |
|---|---|---|
| Breakwater Compact | [Haven Lock](Compact.webp) / Breakwater Watch | Broad cobalt lintels, paired lamps, floodgate highway. Dock rescue craft below the residential terraces. |
| Kiln League | [Red Trestle](League.webp) / Kiln Crossing | Vermilion twin braces, open ore lifts and sawtooth roofs. Keep freight above the workers’ street. |
| Canopy Assembly | [Rainwell](Assembly.webp) / Canopy Vigil | Jade ribs, stepped filter gardens and an aqueduct avenue. Put the labs above the flood line. |

[Station silhouettes](Orbit.webp) run in the same order. Give each the same shuttle service, refit access and freight capacity. Vary the approach silhouette and interior landmarks. The Compact flies under a lintel, the League docks alongside a cargo truss, and the Assembly approaches along the greenhouse spine. Use the existing shuttle and dock language. Allow arrival at the capital only in the first prototype.

## Twelve towns to build

[All twelve town plans, aerial paintings and street perspectives](towns/README.md) · [Offline town gallery](towns/index.html)

Town numbers run north-west, north-east, south-east, south-west in local geographic coordinates. Each town has an economic reason to exist and a second way through its combat space.

| ID | Town | Production and playable layout |
|---|---|---|
| C1 | Rime Bay | Cold stores supply the high pass. The insulated loading hall screens a rear ice stair. |
| C2 | Sailbank | Violet seed-fibre mills. Bale walls break the vehicle lane and a drying loft overlooks the mill court. |
| C3 | Low Wharf | Shallow-draft cargo terminal. A lower quay slips beneath the freight ramp. |
| C4 | Bell Sound | Storm warning yard. A cable trench connects the siren tower and boathouse. |
| L1 | Flint Row | Stone cutters supply bridge panels. Traverse a quarry bench above the saw sheds. |
| L2 | Cinder Cut | Ore sorting town. Cross under a paused conveyor to flank the scale house. |
| L3 | Tongs | Vehicle repair. Drive through paired service bays or cross the sunken inspection pit on foot. |
| L4 | Rust Basin | Brine recovery. Berms protect the pump yard and divide long firing lanes. |
| A1 | Fern Step | Nursery terraces. Disabled irrigation channels give infantry a covered uphill approach. |
| A2 | High Weir | Intake control. A spillway walk bypasses the fenced turbine court. |
| A3 | Silt Yard | Dredging and barge repair. A timber slipway rises behind the crane cab. |
| A4 | Root Bend | Floodplain farming. Orchard rows lead to both sides of a raised produce market. |

Start with a 450–600 m capital district, 180–260 m towns, 90–130 m depots and outposts, and 40–70 m camps. Measure along the tangent plane. Reserve two entrances and at least one covered dismount per forward site. Depots replenish trucks, outposts relay control, camps offer field repairs and scouting. Keep forward collision fixed. Change flag, gate plaque, market sign, beacon face and map mark together on capture. Show neutral, contested and unknown states independently of faction tint.

## Terrain and crossings

Use the polar relief as a regional guide. The pale inner ridge catches snow and feeds the valleys. Humid air from the western ocean supports Assembly evergreen forest, with marsh where the channels flatten. The Compact occupies a drowned glacial valley with windy golden uplands. Across the high divide, the League’s leeward basin gets seasonal runoff, dry washes and salt pans. Carry grass, scrub and exposed strata across borders. Snow follows height and latitude. Keep the violet sail-shaped seed heads on sunny steppe edges. Reserve pale ringed sky views for long approach shots.

Carve drainage before roads. Trace a descending profile from each source to an outlet or closed basin. The river strokes and relief are illustrative and have no surveyed height data. End the southern seasonal wash in an evaporating pan. Give Haven Lock a water connection through the flood barrier. Keep Kelp camp on the north bank in map view and route its west track along the shore. Add culverts at minor intersections and bridge decks at permanent channels. Check every road against the finished water mask.

[Crossing studies](Crossings.webp) show the three highway fights from top to bottom.

[Chalk Pass, Spindle, Dust Bowl, Fir Saddle, Reed Gate and Salt Marsh](crossings/README.md) · [Offline viewer](crossings/index.html) · [Local elevations and routes](crossings/layouts.json)

| Border | Northern truck flank | Highway objective | Southern truck flank |
|---|---|---|---|
| Compact / League | X0 Icehook, exposed glacier shelf with rock fins | X1 Stillwater, short bridge to a relay on glacial water. Footpath to Icehook. | X2 Long Scree, broad talus ramp, staggered boulder cover |
| League / Assembly | Y0 Chalk Pass, quarry cut with overhead galleries | Y1 Spindle, elevated truss above a salvage camp. Stairs into the wash toward Dust Bowl. | Y2 Dust Bowl, wide seasonal wash with cut banks |
| Assembly / Compact | Z0 Fir Saddle, timber road with short sightlines | Z1 Reed Gate, raised freight platform and causeway. Boardwalk toward Fir Saddle. | Z2 Salt Marsh, winding raised levee with open reeds |

Keep Stillwater’s three suspended blades above the lake, offset from the crossing. Preserve the mystery. Give them no mechanical role. Put capture cover on the banks so neither bridge mouth sees both spawns. Prototype 12 m clear highway decks, 7 m truck tracks with passing bays and 2.5 m footpaths. A bridge closure in the planner removes the entire crossing node. In play, use reversible barriers first.

## Balance baseline

Estimated seconds from adjacent capitals to each neutral site, in northern / highway / southern order. Each row lists the first faction then the second.

| Border | North | Highway | South | Capital trip | Highway site closed |
|---|---|---|---|---|---|
| Compact / League | 438 / 441 | 321 / 324 | 447 / 445 | 10m45 | 14m39 |
| League / Assembly | 452 / 455 | 324 / 324 | 433 / 433 | 10m48 | 14m26 |
| Assembly / Compact | 437 / 437 | 324 / 325 | 436 / 438 | 10m49 | 14m34 |

A route is worth fighting over if losing it costs time while still leaving a choice. Closing a highway site adds roughly four minutes to through freight. In the first playtest, let a supplied town dispatch a truck so players can rejoin closer to combat. Require a friendly road or truck-track chain back to the capital for new deliveries. Let isolated stock run down instead of flipping a whole region instantly. Footpaths support raids only. Exclude the three capital cores and stations from capture. Preserve PvP protection only on station decks and within 110 m of each original landing center. Warn at the boundary, including inside the larger district. The six new outposts grant no automatic protection. Test holding two crossings on a border for a freight bonus without granting permanent combat power.

Timings use great-circle metres multiplied by 1.10 for roads, 1.16 for tracks and 1.22 for trails, divided by 18, 14 and 5 m/s respectively. Round per edge. Each shuttle flight takes 60 s, excluding its 60 s stand at each end and any queue. Station arc_m is zero because coordinates indicate the subpoint. The planner ignores combat, traffic, ownership, slopes, loading and spawn delays. No measured gameplay balance is claimed.

## Implementation handoff

1. Read the current project world bible, faction guide, zone ownership code and sphere coordinate conventions. Import into a separate test scene. Preserve starter and homeworld behavior. Node owner is initial ownership only. Use null for neutral fronts. Local sites in sites[] inherit regional context without becoming capture nodes. Use stable ID for saves. Station coordinates are equatorial subpoints at 1,000 m altitude.
2. Convert degrees to radians. For the existing landing axes use unit normal (cos(lat) sin(lon), cos(lat) cos(lon), sin(lat)). This places map north on +Z and C0 on +Y. Multiply by radius plus terrain elevation. Use the normal for local up. Check all three subpoints against the generator before import. Interpolate on the shortest spherical arc, especially at ±180°. The map uses x = 1000 + 7(90 − latitude) sin(longitude), y = 1000 − 7(90 − latitude) cos(longitude), with trig inputs converted to radians. Avoid measuring distances in pixels.
3. Graybox C2–X0–L1 and C10–X1–L9 plus the X0–X1 infantry link. Add C6 and L5 to close both approach loops. Block in the lake, relay yard and alternate path. Then add C3–X2–L4. Run opposing trucks, swap drivers and log times before art passes.
4. Fit road splines to valleys with separate bridge heights. Replace estimated times with measured median trips. Aim for under 5% arrival disparity per paired front after ten runs each way. Check defender sightlines, rollover risk, infantry time to first cover, actual respawn time and air bypass. Adjust curves, cover and grades before changing factions.
5. Expand to the other two borders, then capitals and orbital transfers. Test loss of each highway site and each single road. Test capture persistence and late joiners. Budget distant skyline proxies separately from walkable districts.

### Migration checklist for the implementation PR

| District | Preserve ground zone | Station / line | New station position relative to planet, m |
|---|---|---|---|
| C0 Haven Lock | Breakwater Landing / `watch` | `conflict.compact` | (0, 6000, 0) |
| L0 Red Trestle | Kiln Landing / `crossing` | `conflict.league` | (5196.1524, −3000, 0) |
| A0 Rainwell | Canopy Landing / `vigil` | `conflict.assembly` | (−5196.1524, −3000, 0) |

- Keep place origin, seed 50543, station hulls, free public access, pad IDs, 240 s shuttle cadence and offsets. Station chord becomes 10,392.3 m. Ground arc and station chord are different measures.
- Update `tools/gen_worlds.py`, regenerate the conflict files and run its check. Trace radius consumers through terrain, client, host, system map and tests. Update the system definition in `server/data/haven/system.json`. Current enter/leave radii 3750/3850 m would be inside the enlarged surface. Evaluate 6250/6350 m to preserve margins. Verify approach, departure, docking, handover, cruise drop and returning characters on both sides. Keep Haven and homeworld radii unchanged.
- Reproject persisted surface positions by direction and height above newly sampled terrain. Keep deck-local and building-local offsets in their own frames. Test a restored database, terrain precision, collisions, resource placement, flight clearances and rollback before migration. Recheck water traversal explicitly. Rendered water alone cannot enforce bridge gameplay.
- Demonstrate a walk through town, a ridge overlook, a long water crossing and orbit at 5 km. Compare fixed-camera readability and frame times for #151. These references do not establish performance.

### Rebuild the atlas

Run in this directory with Node 25 and Sharp available to Node (tested with libwebp 1.6). `node atlas.cjs` loads the strategic graph from build.cjs and seeded proposals from sites.cjs. It writes world.json, Map.webp, Field.webp, relief.webp and Explore.html. Run `node verify.cjs` afterward. Font rasterization varies by host. Review label placement before committing a rebuild. Keep the generated study WebPs beside the HTML.

The build checks connectivity after any single vehicle edge removal. The verifier exercises all nine closures across the three capital pairs. Preserve site IDs after importing. Freeze or migrate them before changing the seed or generator.
