# Claude Opus — Implement the Contested Frontier, starting with Stillwater

We are continuing development of Sunward Divide.

Start with the [master implementation and faction balance plan](SUPPLY-WAR-MASTER-OPUS.md) for shared tests, simultaneous play on all three fronts and world-wide comparisons.

For the supply loop, start with the [five-site implementation and playtest plan](STILLWATER-CORRIDOR-OPUS.md). It covers the controlled relay, live routing and four-player crossing test.

Follow the [League corridor from Cuttings to Spindle](SPINDLE-CORRIDOR-OPUS.md) and the [Assembly corridor from Lichen to Reed Gate](REED-GATE-CORRIDOR-OPUS.md) for the other two fronts.

For town production, start with the [Sailbank loom hall](processing/README.md). Follow the Moraine receipt through processing to Beacon, then repeat the checks on the Cuttings to Flint Row to Auger route.

For the raw freight pass, follow [Moraine to Sailbank](camps/README.md). Keep the loading area clear of through traffic and preserve town receiving access and the independent supply runs to the front.

At Buoy, use the [outpost handoff](outposts/README.md) to stage the covered dismount, bunker store and single vehicle bay. Test blocked vehicle access before repeating the pass at Hearth.

For the supply pass use the [depot operations handoff](depots/README.md). Start with Beacon to Buoy and preserve the existing counter, capture access and pedestrian routes.

For later orbital work, see the [station interiors](interiors/README.md). The annexes and NPC schedules are design references outside the Stillwater slice. Preserve the existing passenger route.

When working on the orbital transfer, use the [station operations handoff](stations/README.md) and [three-line timetable](stations/index.html). Keep the general arrival and shuttle overflow positions separate. Preserve P1 and the server's boarding checks.

For the first visible crews, follow the [field kit handoff](kits/README.md). Compare civilian, duty and armor layers at Buoy with the [recognition test](kits/index.html). Keep the approved armor, equipment slots and authoritative faction state intact.

Before staging the first vehicles, read the [fleet handoff](fleets/README.md) and compare the [neutral freight reference](fleets/plans/C-truck.webp) with the [Compact medical proposal](fleets/body-C-truck.webp). Preserve the live vehicle row and seat, exit, lock and hold semantics. Use the [fleet register](fleets/index.html) for role comparisons.

For the first supply run, follow the [civilian and patrol handoff](routines/README.md). Open the [operations atlas](routines/index.html) and replay delivery, diversion and loss from Beacon. Check the [Stillwater activity map](routines/maps/X1.webp) against actual doors and lanes. Preserve the NPC capture and supply limits in the build contract.

When working on the sky and lighting, read the [atmosphere handoff](weather/README.md) and [Stillwater comparison](weather/sky-lake.webp). The renderer currently holds the surface sun above the horizon. Prototype the proposed Frontier clock separately and check bridge readability across dawn, noon, dusk and night before layering in lake fog.

For vegetation and wildlife, follow the [ecology handoff](ecology/README.md). Compare [habitat-23 near Sailbank](ecology/maps/habitat-23.webp) with [habitat-12 near Stillwater](ecology/maps/habitat-12.webp). Preserve server flora and collision. Start with sailgrass, feeding signs and a herd response to traffic when the wildlife milestone begins. The [field guide](ecology/index.html) contains proposed species and behavior.

For travel between sites, read the [route handoff](routes/README.md) and open the [searchable atlas](routes/index.html). Check the [Buoy approach](routes/sheets/C10-X1.webp) against the current server plan before dressing Stillwater. Treat gold markers and painted scenes as proposals. Preserve the generated turnoffs and keep the deck clear.

The initial Contested Frontier design landed in PR #520. The site packages below extend that design. Check the current code, open issues and any work already underway before editing. Continue from the first unfinished milestone and preserve existing implementation work.

Follow the [current implementation contract](../../FRONTIER.md) for build order, ownership and runtime formats. Ground and capital work precede the first crossing, Stillwater. Resume the assigned workstream without duplicating parallel work.

This is intended to become the main persistent three-faction conflict world, inspired by the large-scale territorial warfare, interconnected facilities, logistics, and frontline movement of PlanetSide 2, while retaining Sunward Divide's original identity, exploration, crafting, economy, survival and spaceflight mechanics.

## 1. Read the design and inspect the existing implementation

Start from the latest main branch.

Read AGENTS.md and follow the repository's development, testing, branching, issue and merge conventions.

Read these files in their entirety before making architectural decisions.

- docs/visual/frontier/START-HERE.md
- docs/visual/frontier/LIVING-WORLD.md
- docs/visual/frontier/FIELD-GUIDE.md
- docs/visual/frontier/world.json
- docs/visual/frontier/Explore.html
- docs/visual/frontier/build.cjs
- docs/visual/frontier/atlas.cjs
- docs/visual/frontier/sites.cjs
- docs/visual/frontier/verify.cjs
- docs/WORLDS.md
- docs/ROADMAP.md
- docs/GDD.md
- docs/PROTOCOL.md
- docs/SERVER-MESH.md
- docs/visual/ART_BIBLE.md
- docs/visual/WORLD_BIBLE.md
- docs/visual/FACTIONS.md

Review the strategic and field maps, the Stillwater crossing and the approach sheets visually. Use the wider faction galleries for continuity as you work on each site.

### Site packages and placement order

| Work | Open first | Placement data |
|---|---|---|
| X1 bridge, lake and relay | [Stillwater](stillwater/README.md) | [X1 local coordinates](stillwater/site.json) |
| First playable routes and secondary sites | [Stillwater approaches](approaches/README.md) | [Approach layouts](approaches/layouts.json) |
| Other 383 local candidates | [Local discoveries](minor/README.md) · [Search by road or ID](minor/index.html) | [Local proposals](minor/layouts.json) |
| Three capitals and their stations | [Landing and deck surveys](capitals/README.md) | [Proposed districts](capitals/districts.json) |
| Twelve towns | [Town atlas](towns/README.md) | [Ten additional layouts](towns/layouts.json) |
| Six depots, six camps and six outposts | [Field site atlas](posts/README.md) | [Fourteen additional layouts](posts/layouts.json) |
| Y0 Chalk Pass, Y1 Spindle, Y2 Dust Bowl | [League–Assembly crossings](crossings/README.md) | [Y0–Y2 layouts](crossings/layouts.json) |
| Z0 Fir Saddle, Z1 Reed Gate, Z2 Salt Marsh | [Assembly–Compact crossings](crossings/README.md) | [Z0–Z2 layouts](crossings/layouts.json) |

For expansion after Stillwater, keep all nine crossings neutral at initialization. X0 and X2 use the approach layouts, and X1 uses the Stillwater package. For Y and Z, follow the [crossing implementation contract](crossings/README.md). The third route coordinate and the last pad field are local elevations. Preserve grade separation and keep the Spindle–Dust Bowl stairs and Reed Gate–Fir Saddle walk pedestrian-only. Wrap longitude at the date line before projecting the Y routes.

Use [world.json](world.json) for strategic IDs, neighbours and planet coordinates. Use the local plans for proposed footprints in metres east and north of each centre. Keep C2, C6, C10, L1, L5 and L9 in the approach dataset. The other galleries link back to those sheets. Avoid spawning a site twice.

Preserve existing landing and station data when interpreting the capital studies. Paintings guide materials, silhouettes and sight lines. If a painting adds buildings or changes the route, follow the dimensioned plan and verify clearance in engine. The wider galleries are references for later expansion. Keep the initial implementation within section 3.

Pay particular attention to these files.

- Map.webp
- Field.webp
- Crossings.webp
- sailbank.webp
- buoy.webp
- road.webp
- depot.webp
- Compact.webp
- League.webp
- fern.webp

Inspect the existing terrain generator, planetary coordinate system, terrain rendering, procedural vegetation, world generation, roads, buildings, multiplayer simulation, faction system, stations, shuttles, NPCs, vehicles, combat, persistence and planetary transitions.

Review relevant GitHub issues, particularly #128 and #151, and reconcile their older assumptions with the newly approved design.

The merged design establishes our intended direction. Identify any discrepancies between existing functionality and the design before implementing changes.

## 2. Locked world design decisions

The following decisions are approved.

- Contested planet ID remains conflict.
- Planet radius is 5,000 meters.
- Planet diameter is 10 kilometers.
- Surface area is approximately 314 square kilometers.
- Target land coverage is 60–65%.
- Three faction capitals positioned 120 degrees apart on a great circle.
- One orbital station above each capital.
- Four principal towns per faction.
- Two military outposts per faction.
- Two supply depots per faction.
- Two military camps per faction.
- Nine major contested crossings.
- 433 planned locations in total, including secondary discoveries.
- Three independent faction borders.
- A connected network of highways, vehicle tracks and infantry paths.
- Balanced travel times with asymmetric geography.
- Persistent civilian, economic and military activity.
- The entire planet should eventually feel alive and relevant to the conflict.

All three factions must retain their existing identities.

### Breakwater Compact

- Coastal engineering, rescue, medical services and water infrastructure.
- Cobalt markings and broad architectural silhouettes.

### Kiln League

- Mining, manufacturing, heavy freight and industrial engineering.
- Vermilion markings and triangular structural forms.

### Canopy Assembly

- Research, forestry, agriculture and biological engineering.
- Jade markings and circular structural forms.

Preserve the existing faction IDs, landing zone IDs, shuttle lines, station identities and player onboarding.

All players continue starting on Haven.

Do not change the size of Haven or the faction homeworlds.

## 3. First objective — Stillwater

Build Stillwater as the first fully integrated, playable region of the contested world.

Stillwater is the primary crossing between the Breakwater Compact and Kiln League.

Use the exact strategic node IDs, planned coordinates and connections from world.json as the starting point.

The initial region should include these locations.

- C2 — Sailbank
- C6 — Beacon supply depot
- C10 — Buoy military outpost
- X1 — Stillwater
- X0 — Icehook
- L9 — Hearth military outpost
- L5 — Auger supply depot
- L1 — Flint Row

Include the secondary locations referenced in the first playable test section of LIVING-WORLD.md and appropriate surrounding locations from world.json.

Review the [approach plans and concept art](approaches/README.md) beginning with Sailbank, Beacon and Buoy. Use [local dimensions](approaches/layouts.json) as blockout proposals tied to world.json. Long Scree remains a future reservation.

The initial route network should support the following.

- Main highway through Stillwater.
- Northern vehicle diversion through Icehook.
- Infantry route between Icehook and Stillwater.
- Connections to faction supply depots.
- Connections to nearby towns.
- Secondary paths to discoveries, resources and roadside facilities.

Preserve the southern Long Scree route in the overall world layout so that it can be completed subsequently.

The player should be able to travel continuously through this region on foot, in a rover and by aircraft.

## 4. Planetary terrain and scale

The most important environmental requirement is that walking around the contested planet should feel like exploring a large landscape.

Avoid the appearance of walking around a tiny ball.

Implement or improve the terrain architecture necessary to support the 5 km radius.

Evaluate the following systems.

- Terrain chunking and streaming.
- Distance-based level of detail.
- Terrain precision.
- Collision accuracy.
- Spherical coordinate transformations.
- Local tangent frames.
- Terrain mesh seams.
- Vegetation placement and streaming.
- Atmospheric perspective.
- Distant terrain visibility.
- Surface-to-orbit transitions.
- Server and client agreement.
- Memory and frame-time budgets.

Do not generate an unnecessarily dense full-resolution mesh for the entire planet.

Use reusable, deterministic procedures and appropriate levels of detail.

The Stillwater region should feature the following.

- Golden alpine grasslands.
- Violet sail-shaped seed heads.
- Evergreen woodland.
- Rocky slopes and tilted geological formations.
- Snow-covered distant mountains.
- A glacial lake.
- Rivers and streams feeding the lake.
- Natural drainage and believable shorelines.
- A road bridge carrying the main highway.
- Hills and ridgelines that naturally conceal planetary curvature.
- Natural sightline breaks and distant navigational landmarks.

The terrain should transition toward the drier Kiln League landscapes as players travel toward League territory.

Avoid abrupt biome borders, random mountains, excessive noise and uniformly scattered vegetation.

Use climate, latitude, elevation, moisture, drainage and rain shadows where practical to establish regional coherence.

The strategic map is a geographic design reference. Terrain, roads and settlement positions may be locally adjusted when necessary to create physically believable environments while preserving balance, connectivity and identity.

## 5. Stillwater's visual identity

Review the [Stillwater site package](stillwater/README.md) for the measured crossing and relay plans, proposed local coordinates and seven additional viewpoints.

Use the upper panel of Crossings.webp as the primary visual target.

Stillwater should be one of the most memorable locations in the game.

Build a shallow glacial lake surrounded by sweeping grasslands and rocky alpine terrain, with a highway bridge connecting the opposing territories.

Include the three enormous dark, weathered, tapered monoliths suspended vertically above the lake.

These are a deliberate mystery in the world.

- Three distinct silhouettes.
- Different heights.
- Precise unnatural cuts through natural-looking material.
- Visible from surrounding approaches.
- Reflections or appropriate water rendering.
- No explanation of their origin.
- No magical beams or excessive glowing effects.
- No gameplay powers at this stage.

The surrounding relay facility should feel like a working frontier installation that has become strategically important.

Include loading areas, communications equipment, utility buildings, defensive cover, maintenance access, vehicle space and multiple infantry approaches.

Avoid creating a generic symmetrical multiplayer arena.

## 6. Roads and settlement construction

Create reusable systems for laying roads and placing settlements on the spherical terrain.

Roads must follow believable terrain contours and connect actual entrances, yards and destinations.

### Initial road design targets

- Main highways approximately 12 m wide.
- Secondary vehicle tracks approximately 7 m wide.
- Infantry paths approximately 2.5 m wide.
- Appropriate widening at junctions.
- Suitable gradients and turning radii for existing vehicles.
- Bridges with functional collision and approach grades.
- Shoulders, drainage, roadside barriers and natural surface transitions.

Buildings should sit correctly on the terrain.

Avoid floating structures, buried entrances, vegetation inside buildings, roads passing through structures and disconnected paths.

Develop reusable settlement components that can be used later across all 433 locations.

Use the concept artwork to establish architectural proportions, material language and environmental storytelling.

Where production assets do not yet exist, use attractive modular procedural geometry or existing appropriate game assets with a clearly documented replacement path.

Do not use the generated concept artwork itself as runtime geometry, scenery or imported game textures.

## 7. Make the world feel alive

The objective is to establish the beginning of a functioning world simulation.

Implement the foundations necessary for the following.

- Civilian workers.
- Freight traffic.
- Military patrols.
- Supply convoys.
- Resource extraction.
- Wildlife activity.
- Roadside encounters.
- Repair and recovery operations.
- Changes in regional supply and security.

The first complete simulation loop should be a supply delivery from the Compact side toward Stillwater.

1. Sailbank produces supplies.
2. Beacon receives or prepares cargo.
3. A convoy departs through Buoy.
4. The convoy travels along the physical road.
5. It may encounter a threat.
6. Players can escort it, defend it, attack it where permitted or recover its cargo.
7. Successful deliveries replenish Stillwater.
8. Failed deliveries produce visible and persistent consequences.
9. A disrupted route creates an alternative logistics opportunity.

Players who prefer hauling, mining, trading, exploration or engineering should have ways to contribute to the wider conflict.

Build toward a simulation that continues when no players are watching.

Use appropriate abstraction.

- Full physical simulation near players.
- Simplified regional simulation.
- Abstract route progress and production at long distances.
- Efficient persistence and bounded catch-up for inactive areas.

Do not require hundreds of fully simulated NPCs to remain active across the whole planet.

The server must remain authoritative. Prevent cargo duplication, duplicate NPCs, inconsistent ownership and conflicting simulation outcomes.

## 8. Territorial conflict

Build on the existing faction and combat systems.

The long-term design should support the following.

- Capturable outposts.
- Frontline movement.
- Supply-dependent facilities.
- Multiple approaches to objectives.
- Forward deployment.
- Defensible positions.
- Convoy interception.
- Reconnaissance.
- Repairable infrastructure.
- Persistent regional ownership.
- Visible changes when territory changes hands.

The first Stillwater implementation should demonstrate a meaningful reason to control the crossing.

Preserve existing authoritative safety rules, including the protected landing areas and station decks.

Do not accidentally allow combat on Haven or faction homeworlds.

Contested structures should retain their geometry when captured. Replace faction flags, markings, signage and appropriate indicators.

Do not introduce permanent faction elimination or unstoppable offline territorial conquest.

## 9. Implementation approach

Break the work into independently testable phases and appropriately scoped pull requests.

### Phase A — Audit and architecture

- Inspect the current implementation.
- Identify scale-related assumptions.
- Finalize the technical implementation plan.
- Document necessary contracts and migration requirements.

### Phase B — Planet expansion

- Expand conflict to a 5,000 m radius.
- Update terrain generation, station positions, planetary transitions and related assumptions.
- Preserve existing functionality and saved data.
- Verify surface-to-orbit travel.

### Phase C — Stillwater terrain

- Establish the regional terrain, mountains, lake, hydrology, biomes and vegetation.
- Establish scalable rendering and collision.

### Phase D — Infrastructure

- Build the physical road network, bridge, tracks and paths.
- Validate traversal with actual vehicles.

### Phase E — Settlements

- Implement Sailbank, Buoy, Stillwater and the opposing approaches.
- Add the supply depots, surrounding towns and secondary discoveries.

### Phase F — Living world

- Introduce NPC activity, wildlife, traffic, supply deliveries and appropriate persistence.

### Phase G — Conflict

- Implement and validate the first meaningful territorial and logistics gameplay loop.

### Phase H — Visual polish and performance

- Compare actual in-game screenshots against the approved concept art.
- Improve density, materials, lighting, silhouettes and environmental storytelling.
- Validate multiplayer behavior and performance.

You may adjust the technical order based on dependencies discovered in the repository.

Do not spend the entire session planning. Begin implementing as soon as the necessary architecture is understood.

## 10. Verification and acceptance criteria

Test the actual game throughout development.

Do not consider a feature complete simply because it compiles or passes unit tests.

Verify each of the following.

- Planet radius and coordinate correctness.
- Existing station and shuttle access.
- Flight from space to the surface and back.
- Character traversal in all directions.
- Rover traversal along the physical roads.
- Bridge collision.
- Terrain seams and LOD transitions.
- Building placement.
- Water behavior.
- Multiplayer synchronization.
- Faction safety boundaries.
- NPC and convoy behavior.
- Persistence across restart.
- Performance and memory use.
- Existing gameplay regression tests.

Capture actual in-engine screenshots from these viewpoints.

- Ground-level approach to Stillwater.
- Standing on the bridge.
- Inside Sailbank.
- Approaching Buoy by rover.
- The League-side approach.
- The Icehook diversion.
- A mountain overlook.
- Low-altitude flight.
- Orbital approach.

Review these screenshots visually against the concept artwork and correct obvious quality problems.

Clearly distinguish implemented gameplay, placeholder functionality and future work.

## 11. Project management and autonomy

Follow the repository's established issue, branch, pull request and CI workflow.

Create or update appropriately scoped implementation issues and keep the roadmap and technical handoff current.

Commit working increments regularly.

Merge completed and verified changes into main through the established process.

Continue through the implementation phases for as much of the available session and usage as possible. Do not stop after producing a plan, a design document or a basic terrain prototype if meaningful implementation work remains.

Make reasonable technical decisions independently and document them.

Do not overwrite unrelated work, delete player data, weaken required checks or deploy to production without authorization.

If you encounter a genuine blocker, explain it clearly and continue with independent work that remains possible.

At the end of the session, provide the following.

- Completed implementation.
- Commit and pull request links.
- Test results.
- In-game screenshots.
- Performance measurements.
- Remaining work and known limitations.
- Updated handoff for the next implementation session.

Our goal is to establish the first genuinely playable region of a persistent, living, three-faction planet that feels large, believable and worth exploring.

**Keep Stillwater first among the crossings.** For local detail, retain the five original approach sites and draw additional IDs from the local discovery index as each road is built. Preserve the parent route, fit the access to the generated terrain and use the server site schema in the current contract. The design records are proposals. Never load the paintings or the survey sheets as runtime assets.
