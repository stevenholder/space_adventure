# Haven • the first shared world

[Issue #193](https://github.com/stevenholder/space_adventure/issues/193) · The starter world of every server · Defaults chosen, open to review

Press **B** to open the backpack. Hover over a slot for details. Using **F** at a shop, workbench or body opens it beside the backpack. Drag a loot stack onto a backpack slot or right-click it to take it. **Take all** collects everything that fits. Select a mission on the left to review its objective, payout and actions on the right. In the journal (**J**), **Track** selects one active job for the HUD and **Untrack** clears it. **Pin** controls the compass separately.

A pilot lands with the equipment earned in private training or issued on skip. The first thing to see is another player doing something useful. Use the port as a common meeting place, let players try a profession, and make returning from a short trip feel familiar. Nobody has to join a faction to progress.

## Southeastern route

Open the regional atlas and pin Survey dispatch on the west side of Canopy
Assembly. Follow Shuttle road to Reedmarket for the covered market and
repair bench. Market road passes High Leaf, where the Crown Trail begins.
Filter run goes by the packing bench at Spore. Both branches reach the west
turnout at Sluice Nine. Park off the road and follow INSPECTION down the
southern stairs. The east stairs lead to the ochre control building on the
south side. Cross the road to the separate pump house on the north apron.

[Field pictures, placement map and limitations](visual/haven/IMPLEMENTATION.md)

## Settlement region

The [master world design](visual/haven/MASTER.md) separates the playable baseline from proposed districts, NPC encounters and the [implementation roadmap](visual/haven/MASTER.md#implementation-roadmap). The [Haven concept atlas](visual/haven/README.md) contains the plans, paintings and placement data.

![Proposed Haven regional map](visual/haven-region-plan.svg)

Haven has a 1,500 m radius. These distances are surface arcs from the port mast. The design sheet shows the intended geography. The in-game atlas samples the current height field. The first jobs still sit within 100 m of the landing. The far side is undeveloped.

| Destination | Original | Current | Route and purpose |
|---|---:|---:|---|
| Old scrapyard | 155 m | 420 m | Northeast from the east yard into a sheltered valley for Lost Freight (collect 10 scrap) and salvage |
| Abandoned camp | 162 m | 520 m | Northwest beyond the mine on a spur of the northern route for Silent Relay |
| Breakwater Compact | 96 m | 1,200 m | North over the inlet to a rescue harbour |
| Canopy Assembly | 96 m | 1,400 m | Southeast across a river into the survey forest |
| Kiln League | 96 m | 1,500 m | Southwest around the basalt ridge to the metalworks |

At 4.5 m/s the shortest faction walks would take 4:27–5:33 before detours. The northern causeway and eastern ford keep the three settlement roads traversable. What a database from the old 150 m planet does is in [A database from the old planet](#a-database-from-the-old-planet).

## Port and surroundings

Distances are approximate surface distances from the mast. Directions are the compass's and the map's: north is +Z and up, east is on the right of who faces north, which is -X. In the data files `east` is +X, the other way ([Which way is east](FRONTIER.md#which-way-is-east)); the older design sheets are drawn that way too, as mirror images.

| Walk from the mast | What is there | First thing to try |
|---|---|---|
| Within 10 m | Vex, Oru, Mira, bank, workbench, forge | Face Vex or Oru and press F for missions. Face Mira and press F to trade. |
| East 24–30 m | Three wrecks | First Scrap pays 180 for ten scrap. Turn in before crafting with it. |
| West 23–31 m | Iron, copper, carbon, crystal | Gather with a friend and bring material back to the foundry. |
| North 22–78 m | Landing field: berths for player ships, the shuttle pad, the cargo yard | Leave the square by the shuttle gate and follow the lit path to the shuttle's ramp. |
| South 22 m | South Common | Try placing a starter structure on open ground. |
| West 80 m | Green Blob herd | Accept Pest Control first. Equip a pistol and bring cells. The fourth qualifying kill pays 200 automatically. |
| North 1,200 m | Breakwater Compact rescue depot | Follow the blue N posts to the broad lintel. Find ice and banking. |
| Southwest 1,500 m | Kiln League metalworks | Follow red SW posts to paired braces. Find iron and a forge. |
| Southeast 1,400 m | Canopy Assembly survey lab | Follow green SE posts to the arch. Find resin and a workbench. |
| Northeast 420 m and northwest 520 m | Old scrapyard and abandoned camp | Collect 10 scrap for Lost Freight at the scrapyard; scout the camp for Silent Relay. |

First Scrap and the Crude Drill are independent uses for scrap. Turning in the job consumes ten scrap. To make a drill from scratch, gather a separate ten scrap, open Backpack → Craft, make two Sorted Parts and spend the remaining four scrap with those parts on the drill. Equip it in TOOL before heading west. The yard and Craft screen prioritize an active delivery, then adjust the drill suggestion for parts and tools already owned.

The whole surface protects players from PvP and contested drops. Wildlife encounters are optional. Breakwater Compact has a walled rescue quay, carrier, watchtower and service depots. The gate road leads straight to Harbour Ops. The three service buildings have open shutters and walkable interiors. The medic moves between the cots and triage counter, the duty officer checks the chart and dispatch screens, and the cold-chain handler transfers cases between racks. The walk-through test in `server/internal/server/breakwater_test.go` checks the aisles and entrances. The porter ferries cases to Marine Rescue while the rigger and mechanic share the side berth. The offshore crane has a 6.49 m reach and swings through the seaward half-circle. Keep this area free of equipment. The server schedules the two work posts in `residents.go`. Godot samples the same 600-second shift on the remote entity clock in `BreakwaterHoist.cs`. Transfers begin 300 seconds apart. The hull rises to 5.12 m, seats at 25 s and stays on its blocks while the disconnected bridle parks offshore. The mechanic makes four visits before reattachment at 302 s. The launch settles in the water at 325 s. The hull and lines are animated scenery. Only the fixed foundation, pedestal, console and cradle have collision. The expanded lookout opens toward the quay. Its watch officer monitors a pair of instrument desks with simulated radar contacts and a live lift countdown. Its three flights have 32 treads each and rise 5.12 m per turn. Keep the Blender flight, gallery cutout and `fitWatchtower` collision dimensions in sync. The port's two watchtowers are the same props and the same colliders; `fitWatchtower` turns them with the yaw of `haven.breakwater.watch`, whose door is on its own +X side. All three have a solid roof, so nobody jumps out over the windows. The port's consoles are one solid block, too high to jump on from the floor. `TestHavenLookoutWalk` climbs all three towers and jumps at the windows from the floor, the stairs and the consoles. At the port it also goes round the room and follows the guard. Its modular Blender source is `art/tools/bpy/breakwater.py`. Kiln League has three walk-in furnace halls, a freight yard and a terraced ironstone quarry. The ramparts have a main gate and a quarry gate. The quarry crew breaks rock, carries ore to the elevator and services the trestles. `KilnConveyor.cs` drives the 22 m conveyor from snapshot time at 1.6 horizontal metres per second. The ore clears the perimeter and falls into the yard hopper. The continuous loads are visual and independent of the mineable iron nodes. Vehicles are static. Canopy Assembly is a shallow lagoon field station. A teak walk passes a specimen counter and two jade arches. Ten steps rise to the three glass growing rooms and the survey bridge. The workbench and dispatcher are on the low walk. Five workers circulate on constant-height routes. The Blender source is `art/tools/bpy/canopy.py`. Keep the deck and stair meshes aligned with the tread colliders in `assembly.json`. The far bank uses ten cliff segments with three spillways. Their static collision covers the main rock masses. `CanopyFalls.cs` animates the curtains, mist and plunge pools from a 16.23 m lip. The lagoon shader in `HavenCoast.cs` places ripples at the three landing points. Update those locations if moving the spillways. Future local contracts should let players sample rescue, production and survey work before an explicit recruiter conversation. Visiting a settlement must never enroll a character.

Open the map (M by default) and use the tabs or mouse wheel to switch between the region and the port. Select a label or destination row to pin it. The cyan arrow shows the player. The lines indicate roads, with exits branching beyond the walls. Select the same activity or the pinned destination card to clear the pin. Pinning never accepts a job. Press F at Vex for starter missions or at Oru for the full list. J opens your personal journal anywhere. Return to either contact with F to deliver scrap.

The [three base studies](visual/haven/bases/README.md) link the existing shuttle landings and building positions to proposed room layouts and first visits.

### Port layout

[Haven Port city study](visual/haven/port/README.md) pairs the field and square plans with ten district views. The outer neighborhoods are design proposals.

From pad 01 the market is on the left, the workbench and forge on the right. The beacon sits on the arch so the middle lane stays clear. The two watchtowers at (±13.9, 17) overlook the square, the shuttle and the freight yard. Each has an open door toward the square under a LOOKOUT sign, and 96 steps up to a glazed watch room at 15.36 m. Two traffic consoles stand at its northern windows, one for the ship row and one for the shuttle pad (west) or the cargo yard (east); the pad console shows the same shuttle status as the departures boards (`ferry_status`). A guard works at both and looks out over the field between them (action `watch`: stand and look for 7 s). The side gates lead to the wrecks and quarry. Walk through the arch between the two service blocks to reach South Common.

Six civilians circulate between the pad, market, fabrication shed and housing. Two more staff the bunkhouse and mess hall, two work on the landing field, and the pad guard and the yard guard keep watch in the towers. The residences and Kiln League share the Blender source `art/tools/bpy/kiln.py`. Their outfits live in `server/data/haven/residents.json`. A resident starts at its relay placement, visits the stops in `route` and returns to its start. The server handles collisions, waiting and retracing a blocked leg. The `jobs` entries in `relay.json` attach activities to zero-based route stops. The shopper inspects produce, the porter delivers crates, the technician and rigger use tools, and the courier and runner wait for each other before talking. The server broadcasts activity and carrying state. Tools, purchases and freight are visual props with no effect on inventory or stock. Residents have no shop or mission prompts. The arch faces arrivals with the port name and points returning pilots toward the pad, foundry and market.

### Port wall

One closed wall goes round the port and the landing field. Its corners are (±18, -14), (±18, 22), (±34, 22) and (±34, 78). It opens only where a road crosses it, and each gate stands on the middle of its road:

| Gate | Where (x, z) | Road |
|---|---|---|
| North, `haven.causeway` | (0, 78) | Causeway to Breakwater, at the end of the ship row |
| East, `haven.quarry` | (18, 0) | Mine and the eastern fork |
| South, `haven.build` | (0, -14) | South Common |
| West, `haven.salvage` | (-18, 0) | Salvage Yard and the western fork |

The wall between the square and the field (z 22) is an inner wall with three gates: `haven.gate.shuttle` (8, 22), `haven.gate.field` (0, 22) and `haven.gate.cargo` (-8, 22). The row of ships begins 13 m behind the middle gate (z 35) and stands in the lane from it, so the shuttle and the yard have gates of their own.

A wall run in `relay.json` is a multiple of 4 m long and at most 20 m, because its collider is one straight box on a round planet. A run ends 2 m from the middle of a gate. `HavenCoast.cs` (`Wall`, `LaneDistance` and the same lines in the ground shader) keeps trees off the wall and draws the roads; `HavenAtlas.cs` draws the wall on the map. A change of outline changes all three. `TestHavenLandingField` walks every road through its gate in both directions, and runs and jumps at the wall from inside all the way round. A player can still climb out over high freight that stands near the wall.

### Landing field

The field lies north of the square inside the port wall, x -34 to 34, z 22 to 78 ([SHUTTLE.md](SHUTTLE.md) "Where" holds the binding places). *Defaults chosen, open to review.*

| What | Where (x, z) |
|---|---|
| Berths 1 to 4 for player ships | x 0, z 35, 45, 55, 65, each a vehicle lift ([HANGARS](HANGARS.md)); nothing solid within 6.4 m of the line but the kiosk south of berth 1 |
| Kiosks of the lifts | (-3.6, 26.4) facing the middle gate, (-7.1, 50) facing the yard |
| Shuttle pad, ring of 11 m, foot of the ramp | (17, 44), (17, 32.2) |
| Pad 02 for the lines to the bases, foot of the ramp | (20, 68), (8.2, 68); clear box x 5.5 to 30, z 61.5 to 74.5 |
| Board of the three lines | Built into the north wall beside the causeway gate, x 3.9 to 12.6; the shuttle gate itself names the two pads; a painted way along x 7 leads from the shuttle gate to pad 02 |
| Departures board, shelter | (4, 22), a pier of the port wall between the field gate and the shuttle gate, to read from the square and the field; (25.4, 28.2) |
| Cart lane, across the lane before berth 1 | z 30, x -26 to 17 |
| Cargo yard: portal, bays 01 to 03 and 04 to 06 | (-9.7, 30), x -13.5 and x -23.7 at z 36, 42, 48 |
| Freight racks, straddle carrier | x -28.7, z 36 to 48; (-18.6, 55.4) |

Keep the circle of 13.5 m round the pad clear above the paint: the shuttle turns in it. The ground power unit is outside it at (32.2, 43.6). Looking north, east is on the left.

The bays are paint: empty, without collision or gameplay. The yard loader carries cases from the rack to bay 02; the pad marshal walks between the ramp and the ground power unit, outside the circle. A departures board (`haven.departures`) has one `Label3D` per side in the Godot group `ferry_status`, one line of up to 14 characters. The board of the lines (`haven.field.lines`) has one such label for each line, with the line's id in its metadata `line`.

The models are in `art/tools/bpy/field.py`. The seven ground pieces (`deck`, `row`, `ways`, `way2`, `pad`, `pad2`, `bays`) are drawn in port coordinates around (0, 47) and laid on the planet by the floor shader, so a long line is made of pieces of at most 3 m. `HavenCoast.cs` keeps plants off the field (`Field`) and paints the gravel around it; a change of outline changes both files. `TestHavenLandingField` walks the ways with the row empty and full, and checks that the pad, the row and the bays are clear.

### Landing fields of the bases

Each base has its own landing inside its defences, and the way to it never leaves them. *Defaults chosen, open to review.* Places are in the zone's own frame.

| Base | Pad (x, z), deck | Nose | The way there |
|---|---|---|---|
| Breakwater, "Harbour Landing" | (34, -38), 2.4 m | south, 180 | From the arch along the lit cobalt line over the quay, up the causeway at (24, 7) east of the lookout, through the storm gate onto the forecourt |
| Kiln, "Landing Yard" | (-8.69, -41.29), ground | south, 197.325 | From the middle of the works down the plate way between the two sheds and under the gantry in the south wall |
| Canopy, "Survey Landing" | (28.55, -9.22), 2.0 m | outwards, 71.037 | Up the ten steps, through the growing rooms to the deck by the survey lab, through the ring portal and over the boardwalk |

Beside each landing is one pad with a [vehicle lift](HANGARS.md#ports-and-pads) and its kiosk, port `haven.breakwater`, `haven.kiln` and `haven.canopy`.

**Breakwater.** An octagon on caissons stands in the harbour basin, with a storm parapet all round and wave blocks on the sea side. The forecourt has the shelter and the rescue gear. The departures board is the shelter's raised front, over the way from the ramp; the second board, for whoever comes from the base, is an oriel on the lookout tower, over its door, and four empty freight bays are painted on the quay at (34.5, 26). The rescue bosun works on the forecourt. The basin is the water sheet `BreakwaterShallows` over level ground: a body in it is ankle deep, and the deck is too high to climb from there. The lift has a deck of its own out at sea, joined to the octagon by a short link where one parapet stood; one wave block lies off its far end. Under the deck a caisson closes the shaft in, down into the water.

**Kiln.** The rampart is pushed out by 39 m to the south, so the yard lies inside it: a hexagon of scorched triangular plates on the ground, with a sawtooth shelter and its stove, a portal crane over four empty freight bays, ore bins, plate stacks, a slag pot and a remelt furnace in the corner behind the nose. The departures board is part of the gantry gate, on both sides. The yard master works between the crane and the ramp. The iron that stood in the lane between the sheds is now behind the west shed. Nothing grows and no rocks lie in the yard (`Landing` in `HavenCoast.cs`). West of it the rampart goes out round a second yard of 12 by 16 m for the lift, open to the first over its whole width; the ore bins stand south of the opening.

**Canopy.** A round deck of pale boards stands on forked trunks in the lagoon, at the height of the base's own decks. Its parapet is a ring of planters. Two round side decks flank the boardwalk: one has the ribbed shelter, the other the four empty freight bays and three sample pods. The departures board is part of the ring portal, on both sides. Five bluffs with trees close the ring of cliffs behind the pad; the trail from Haven stays open. The landing ranger works between the freight deck and the ramp. The lagoon has a second pool under the deck, and trees, rocks and brush keep clear of it (`Landing` in `HavenCoast.cs`). A player who climbs the rail of the entrance walk can jump over the planters; from outside the base nobody gets up. The lift's round deck stands on the north-west side, over a boardwalk through a gap in the planters, with planters of its own. Two of the bluffs stand farther out for it, and nothing of it is in front of a waterfall.

A departures board is part of a wall, a gate, a shelter or a tower of its place, not a sign on posts of its own. At Haven Port the board of pad 02 is two raised bays of the north wall beside the causeway gate, large enough to read from the shuttle gate. The longest status, "BOARDING  0:54", fits every board; keep it so when a board or the text changes.

The models are in the bases' own Blender files. `fitBaseField` (`server/internal/defs/base_fields.go`) makes the colliders from the props; decks and ramps are `tread` pieces of at most 4 m, because the walk looks for a floor within 3 m. A wide deck model is bent onto the planet (`settle` in `station_kit.py`), so that it meets them everywhere. `TestHavenBaseFields` walks from the base to the ramp and back and in from the Haven trail, looks for solid deck under the pad and nothing over it, runs at every edge, and tries to climb in from outside, at the landing and at the lift. `TestHangarBases` stores a ship at each base and brings it out again.

The grid in `server/data/haven/zones/relay.json` uses the planet's tangent frame. +Z points north through the shuttle pad toward Breakwater, and +X points west toward the mine. Outside each side gate, the path branches south toward Canopy in the east and Kiln in the west. The branches meet the radial trails 40 m from the mast. The south gate leads to South Common.

`fitHavenPort` adds compound collision boxes for the models in `art/tools/bpy/haven.py`. Keep model origins at the server anchors. Run `go test ./internal/server -run Haven` from `server/` to check the landing lane, gates, settlement paths and solid props.

## A database from the old planet

`home` was the 150 m planet from before Haven. It is deleted (#357) and no server can load it. A server still starts on a database that has rows of it:

- **A character** lands at Haven Port with its credits, bag, skills and bank. Its row becomes a Haven row at the first save. A job that Haven does not have stays in the row and is not shown.
- **Buildings, and ships and rovers with what is in their holds,** stay in the database under `planet = 'home'`. They are not in the world and nothing changes them, except that deleting their owner deletes the buildings and leaves the vehicles to nobody, as anywhere. No migration deletes or moves them, and no server shows them any more.
- **A mesh host** seats only characters of the places it has, so a `home` character cannot sign in there.

Production did not go this way: characters and buildings were wiped at Haven's launch on 2026-12-24 and accounts stayed ([SERVER-MESH](SERVER-MESH.md) Q5).

## One star and five planets

The first two stops are playable locally. Everything after Haven Port is a design proposal. The star is a navigation landmark. Space is a place to fly, work and meet players. A service station can be a destination in its own right.

```mermaid
flowchart TD
    T[Private orbital training] -->|Qualify or skip| H[Haven · shared safe port]
    H <-->|Launch and land| O[Haven orbit]
    O <--> S[Playable space around one star]
    S <--> D[Dockable service stations]
    S <--> B[Tidemark · Breakwater Compact]
    S <--> K[Cinderbank · Kiln League]
    S <--> A[Ilex · Canopy Assembly]
    S --> W{Confirm open PvP}
    W -->|Proceed| C[Conflict planet]
    W -->|Cancel| S
    C --> S
```

First travel test for the mesh team — take two pilots from Haven to orbit, dock one, and reconnect both on opposite sides of the boundary. Check ship, equipment, cargo and character identity. Keep the public landing at Haven independent of the availability of other worlds.

## Coastal terrain pass

[Surface atlas and five visual references](visual/reference/haven/) · [Issue gallery](https://github.com/stevenholder/space_adventure/issues/193#issuecomment-8009726272)

The server generates the southern peaks, a northern causeway through the inlet, the eastern river and the basalt ridge at Kiln. The Godot client dresses the shared ground with meadow grass, wildflowers, umbrella trees, exposed rock and footpaths. Vegetation is decorative and has no collision. The tide is a visual layer at radius 148.8 m, with a maximum simulated depth of 45 cm. Players walk through it. Swimming, ocean travel and a day/night cycle are outside this pass.

## Reproduce locally

From the server directory with Go installed, use a fresh SQLite path. `make up` serves Haven on kind, on Postgres.

```sh
DATABASE_URL=sqlite:///tmp/haven.db go run ./cmd/server -listen 127.0.0.1:29244 -metrics 127.0.0.1:29245
```

Point a development client at ws://127.0.0.1:29244/ws. Create two characters on separate accounts. Complete or skip training, check separate arrival slots, then disconnect and rejoin. Confirm neither pilot repeats descent. Try finding Vex and a wreck without objective markers using the client flag `-uiNoMarkers`. Check the map for all three faction sites. Try walking the full routes in both directions, checking sight lines through the trees.

For a recorded walk, add `-havenLog -uiNoMarkers` after the Godot `--` separator. Use a pilot who has deployed by shuttle. Check the log for the pad at (0, 13.4). The client samples movement every two metres, changes in scrap count and proximity within three metres of Vex and the yard wrecks. Proximity alone does not establish that the player interacted.

The east gate leads to the Salvage Yard. Follow the yellow gantry to the three marked recovery points. The separate Old scrapyard is a regional site beyond the northeast fork. The crane cycles a decorative plate bundle through two hoppers every 40 seconds on the shared timeline. Gathering and depletion belong to the wreck nodes. Rebuild the yard models with Blender 4.5 using `blender -b --python art/tools/bpy/reclaim.py -- WestYard.blend` from the repository root.

Haven uses seed 19308 and a 1,500 m radius. Every server loads it, except one whose `SA_WORLD` names a folder (`test/world`). Geography, missions and wildlife live under `server/data/haven`. The automated `TestHavenWorld` checks arrival clearance, safety, the building location, data links and approach slopes. It does not test every collision or completed job.

Run `go test ./internal/server -run 'TestHaven(StationBoard|ArrivalWalk|MissionReturn)$'` from `server/` to repeat the arrival checks. Two WebSocket clients board after qualifying or skipping training. The test checks separate landing positions, restarts the world against the same store and checks that returning pilots keep their equipment without another grant. In the mission test, one pilot stays on the pad while the other follows live snapshots to Vex. The board must offer First Scrap and Pest Control without enrolling either character. The walking pilot accepts First Scrap. After a restart that pilot walks back from the pad and checks the board for the active job. The idle character's save must remain free of that job.

A separate movement simulation walks both landing slots to Vex, between the market and the central arch, then through the east gate to a wreck. It uses fixed waypoints and static collision. A player still needs to verify that the route is easy to find without markers.
