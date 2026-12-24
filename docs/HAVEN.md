# Haven • the first shared world

[Issue #193](https://github.com/stevenholder/space_adventure/issues/193) · Local prototype · Defaults chosen, open to review

A pilot lands with the equipment earned in private training or issued on skip. The first thing to see is another player doing something useful. Use the port as a common meeting place, let players try a profession, and make returning from a short trip feel familiar. Nobody has to join a faction to progress.

## Port and surroundings

Distances are approximate surface distances from the mast. Directions use port-local north (+Z) and east (+X). The map rotates with the player.

| Walk from the mast | What is there | First thing to try |
|---|---|---|
| Within 10 m | Vex, Oru, bank, workbench, forge | Open the journal beside a board. Choose a job or simply trade. |
| West 24–30 m | Three wrecks | First Scrap pays 180 for ten scrap. Turn in before crafting with it. |
| East 23–31 m | Iron, copper, carbon, crystal | Gather with a friend and bring material back to the foundry. |
| South 22 m | South Common | Try placing a starter structure on open ground. |
| East 80 m | Green Blob herd | Accept Pest Control first. Equip a pistol and bring cells. The fourth qualifying kill pays 200 automatically. |
| North 96 m | Breakwater Compact rescue depot | Follow the blue N posts to the broad lintel. Find ice and banking. |
| Southeast 96 m | Kiln League metalworks | Follow red SE posts to paired braces. Find iron and a forge. |
| Southwest 96 m | Canopy Assembly survey lab | Follow green SW posts to the arch. Find resin and a workbench. |
| Northwest and northeast beyond the settlements | Old scrapyard and abandoned camp | Scout for Lost Freight or Silent Relay. |

The whole surface protects players from PvP and contested drops. Wildlife encounters are optional. The settlements are accessible blockouts. Future local contracts should let players sample rescue, production and survey work before an explicit recruiter conversation. Visiting a settlement must never enroll a character.

### Port layout

From pad 01 the market is on the left, the workbench and forge on the right. The beacon sits on the arch so the middle lane stays clear. The two watchtowers overlook the shuttle and freight yard. The side gates lead to the wrecks and quarry. Walk through the arch between the two service blocks to reach South Common.

Six civilians circulate between the pad, market, fabrication shed and housing. Their outfits live in `server/data/haven/residents.json`. A resident starts at its relay placement, visits the stops in `route` and returns to its start. The server handles collisions, waiting and retracing a blocked leg. The `jobs` entries in `relay.json` attach activities to zero-based route stops. The shopper inspects produce, the porter delivers crates, the technician and rigger use tools, and the courier and runner wait for each other before talking. The server broadcasts activity and carrying state. Tools, purchases and freight are visual props with no effect on inventory or stock. Residents have no shop or mission prompts. The arch faces arrivals with the port name and points returning pilots toward the pad, foundry and market.

The grid in `server/data/haven/zones/relay.json` uses the planet's tangent frame. +Z points north through the shuttle pad toward Breakwater, and +X points east toward the mine. Outside each side gate, the path branches south toward Canopy in the west and Kiln in the east. The branches meet the radial trails 40 m from the mast. The south gate leads to South Common.

`fitHavenPort` adds compound collision boxes for the models in `art/tools/bpy/haven.py`. Keep model origins at the server anchors. Run `go test ./internal/server -run Haven` from `server/` to check the landing lane, gates, settlement paths and solid props.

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

The server generates two southern peaks visible from the approach, a raised northern causeway through the inlet and western tide pools. The Godot client dresses the shared ground with meadow grass, wildflowers, umbrella trees, exposed rock and footpaths. Vegetation is decorative and has no collision. The tide is a visual layer at radius 148.8 m, with a maximum simulated depth of 45 cm. Players walk through it. Swimming, ocean travel and a day/night cycle are outside this pass.

## Reproduce locally

From the server directory with Go installed and DATABASE_URL unset, use a fresh SQLite path.

```sh
go run ./cmd/server -listen 127.0.0.1:29244 -metrics 127.0.0.1:29245 -haven-db /tmp/first.haven.db
```

Point a development client at ws://127.0.0.1:29244/ws. Create two characters on separate accounts. Complete or skip training, check separate arrival slots, then disconnect and rejoin. Confirm neither pilot repeats descent. Try finding Vex and a wreck without objective markers using the client flag `-uiNoMarkers`. Check the map for all three faction sites. Try walking the full routes in both directions, checking sight lines through the trees.

The prototype uses seed 19308 and a 150 m radius. The default server still loads Home. Keep Haven saves separate. Geography, missions and wildlife live under `server/data/haven`. The automated `TestHavenWorld` checks arrival clearance, safety, the building location, data links and approach slopes. It does not test every collision or completed job.
