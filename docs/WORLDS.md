# The worlds beside Haven

This page describes the current implementation. For the next 5 km radius
layout of `conflict`, see the [frontier handoff](visual/frontier/START-HERE.md).
The three landing zones anchor the proposed capital districts.

The capitals, the stations over them, the contested planet's outposts and the
shuttles between them. **Requested by Steven, 2026-12-25:** a capital and a
station for each faction's planet; on the contested planet one station for each
faction, equally far from each other, with an outpost straight under each; and a
shuttle between every station and the ground under it. Names, looks, sizes and
timetables are defaults chosen, open to review.

Each planet is a place of the [server mesh](SERVER-MESH.md), with a host of its own.
Everybody starts on Haven and travels from there: the owner decided on 2026-12-25 that
no faction starts at home or at its own outpost.

## What there is

| Place | Faction | Ground | Station | Shuttle (line, vehicle) |
|---|---|---|---|---|
| `tidemark` | Breakwater Compact | Lantern Reach, the capital (`capital`) | Tidemark Station | `tidemark`, Rivet Works |
| `cinderbank` | Kiln League | Hearthfall, the capital (`capital`) | Cinderbank Station | `cinderbank`, Switchback |
| `ilex` | Canopy Assembly | Ringwood, the capital (`capital`) | Ilex Station | `ilex`, Lumen |
| `conflict` | Compact | Breakwater Landing (`watch`) | Breakwater Watch | `conflict.compact`, Rivet Works |
| | League | Kiln Landing (`crossing`) | Kiln Crossing | `conflict.league`, Switchback |
| | Assembly | Canopy Landing (`vigil`) | Canopy Vigil | `conflict.assembly`, Lumen |

- Every station hangs 1,000 m over its city, outpost or port, on the line through the planet's centre.
- The contested planet's three are 120 degrees apart on one great circle: 6,062 m from each other.
- The homes are safe everywhere. On the contested planet it is safe within 110 m of an
  outpost's middle and on the stations' decks; the rest is contested.
- New characters start on Haven. A host that is told to simulate one of these planets alone starts
  them on its square, for development.

## Cities and outposts

`tools/gen_worlds.py` lays them out and writes `server/data/<planet>/`: zones, missions, wildlife.
Change the script, not its output; `python tools/gen_worlds.py check` says whether they agree.
A box in its table `SOLIDS` is what stops a body, a shot and a ship; it follows the model, and the
models are the same on both sides.

All are laid out alike, in metres of the zone's frame (+Z north, +X east):

| What | Where |
|---|---|
| Square, where one arrives | the middle |
| Quartermaster, bank, workbench, forge, mission board | z -12.5, x -13 to 13 |
| Ships are parked | x 0, z 35 to 65 |
| Shuttle pad, its shelter and its board | (-34, 60), (-53, 60) and (-34, 44.5) |
| Capital: seat of the council | (0, -114), a square before it and an avenue to it |
| Capital: streets | z -30, -72, -156 and x ±48, ±96; blocks out to about 190 m |
| Outpost: tower, works, quarters | within 70 m, a wall at 98 m |

### The launch yards

A cargo yard outside each capital, from [the atlas](visual/homes/launch/README.md). Built so far: **Outer Quay** at Lantern Reach.

- `yards` of a zone file: `id`, `pos`, `yaw` and `put`, a list of kit pieces `asset`, `at` (right, up, ahead of `pos`) and `yaw`.
  A yard is **one rigid body**, level at its `pos`. All other things of a zone follow the ground one by one, and 70 m of deck would bend by
  half a metre on a planet of 1,500 m. What is solid of a piece comes from `server/data/frontier/solids/`, as in the towns of the frontier.
- `people` of a yard are npcs as in `entities`, all their places in the yard's frame, on the plane of the height they stand at. A job
  with `when: "lift"` waits until the lift stands at the yard, its door open. They go about while somebody is within 160 m.
- Outer Quay stands 268 m from the middle at 343 degrees (0 is east, counted to the north): a hall of 72 × 36 m, a deck of
  72 × 70 m on piles over the shore. Its frame and moving parts are in [INTERPLANETARY](INTERPLANETARY.md) "The launch yards of the homes".
- The haul road is a ring of 242 m, 10 m wide, from Coil House's place (285 degrees) past the yard to the street at z -30.
  Carts go in at IN (349.5 degrees), past the inspection desk and round the back of the hoist, and out at OUT (336.5).
  Trucks wait in four bays, T1 to T4, on the apron between the road and the hall, behind a fence with two openings.
- Survey, on the planet as generated: the ground is level to 290 m; from there it falls to the sea, whose edge is 74 to 80 m ahead of the hall.
  In the yard's frame it lies 0.6 m under the hall's plane at most, and 10 m under it below the outer edge of the deck.
- `TestOuterQuay*` (`server/internal/server/yard_test.go`) walk and drive it with the game's own step, both ways and past a cart that stands in the way.

The buildings are made in Blender by `art/tools/bpy/tidemark.py`, `cinderbank.py` and `ilex.py`
from `city_kit.py`, in the shapes and colours of [FACTIONS](visual/FACTIONS.md).

## The ground

`terrain/worlds.go` makes each planet from its seed; the radius of every point goes over the wire as
for Haven. Tidemark and Ilex have a sea, 1.2 m under the datum. It is drawn and does
not stop or drown anybody, as on Haven. The land under a city is level.

## Stations

`system.json`: a place has `stations`, a list. A row: `id`, `name`, `faction` (none for Haven's),
`pos` (from the place's middle) and `hull`, a row of `hulls`: `half`, `height`, `arrive`, `pads`, `solids`.
A station can hang anywhere over its planet. Its floor lies across the line from the planet's centre,
its open side is to the north, and the frame is the one zones are laid out in. `solids` and
`pads` are in that frame. Both simulations take the floor from `Deck` (`terrain/deck.go`, `Sim/Deck.cs`).
The first person looks level with the deck, wherever on it: at the end of a pier the line from the planet's centre leans by 3°.

A hull may be `like` another and has only what differs. The home stations have hulls of their own (`tidemark`, `cinderbank`,
`ilex`), so that they can grow without the Frontier's, which use `compact`, `league` and `assembly`. What a hull can have besides:

- `floors`: more floors at the deck's height, each `[x, z, half x, half z]`. Weight, air, safety and "nobody walks off" hold over all of
  them. A person who gets off every floor is put back on the nearest; ships fly through.
- `pieces`: what stands there, `{name, asset, at: [x, y, z], yaw}`, from the kit `home` (`art/tools/bpy/home_stations.py`, `home_annex.py`).
  Their solids are in `server/data/station_solids.json`, written by `node art/tools/solids.mjs --write`; the server adds them to
  the planet's colliders. Only for stations over a planet.
- `lights`: lamps indoors, `[x, y, z, range, strength]`.
- `model`: the hull that is drawn, where it is not the faction's own station. With a piece named `links` the hangar's rear wall
  comes with that piece.
- `instead`: solids of the hull it is like that others replace, `[[the one that goes, those that come…], …]`.
- `boards`: `[x, y, z, yaw, width]`, where the shuttle's times at both its ends are written.
- `people`: residents who work there, written as a zone's `entities` are (`def`, `pos`, `yaw`, `route`, `jobs`). They walk on
  the deck, stand still while nobody is near, and are not sent with the defs: they are entities like any other.

**Tidemark Station's public hall** (#759) lies behind the hangar, 76 × 70 m at (0, −79). Two ways lead there through the rear wall, at
X ±12, with floor, walls, light, air and safety of their own. A cross hall at Z −79 has six rooms of 20 × 26 m, at X −24, 0 and 24: Chandlers' Row, the
Soundings desk with the public board and the rescue shop towards the hangar; the pilots' bunks, the Lantern café and the night watch beyond. A gallery with windows
runs round them. Nothing there is sold, crafted or stored, and nothing says what the freight does. A bridge for the crew leads from the hall to the pier; its
gate (`door.bridge`) and the pier's door (`door.crew`) are shut.

**Cinderbank Station** has the same plan in the League's hand: chamfered red portals, lattice girders, sawtooth roofs. Its rooms are the tool arcade, the weigh
office with the public board, hoist repair, the riggers' rest, the shift kitchen and the drivers' rest. Its pier, Trestle Yard, lies on the other side, at X −140, so
its bridge is 70 m long and clears the ore boxes on the hull.

A station over a planet belongs to that planet's place and host, Haven's too: no crossing on the way up. Everything else under "The station" in SERVER-MESH holds.

## In the client

`WorldLook.cs` dresses the land, the sea, the sky and what grows; `CityKit.cs` draws the buildings many at
a time and puts up the signs; `HavenStation.cs` puts Haven Station's inside into each faction's hull.
The planets do not turn, and some of the ground would never see the sun, so under a sky the sun
stands at least 25 degrees over the horizon. From space it is where it is.

## To look at one

```sh
SA_WORLD=tidemark DATABASE_URL=sqlite:///tmp/tidemark.db SA_GUESTS=1 SA_ORBITAL_TRAINING=0 server -listen 127.0.0.1:18560
godot --path client/godot -- -serverUrl ws://127.0.0.1:18560/ws -play
godot --path client/godot -- -serverUrl ws://127.0.0.1:18560/ws -play -rigFerry shots -rigLine tidemark   # rides the shuttle
godot --path client/godot -- -serverUrl ws://127.0.0.1:18560/ws -play -cityViews views.txt -cityShots shots   # pictures from anywhere: CityViews.cs
make harness ARGS="t63-tidemark t63-cinderbank t63-ilex t63-conflict"
```

On kind each is a host of its own: `kubectl apply -k deploy/mesh/tidemark` (not part of `make mesh-up`).

## Not decided

What a member of another faction may do in a capital, taking an outpost, trade and
missions of their own, and whether the three outposts are the "main bases" of the contested planet
(ROADMAP, "One contested planet between the three").
