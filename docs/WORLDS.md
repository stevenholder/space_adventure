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

- Every station hangs 1,000 m over its city or outpost, on the line through the planet's centre.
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
- `pieces`: what stands there, `{name, asset, at: [x, y, z], yaw}`, from the kit `home` (`art/tools/bpy/home_stations.py`).
  Their solids are in `server/data/station_solids.json`, written by `node art/tools/solids.mjs --write`; the server adds them to
  the planet's colliders. Only for stations over a planet.
- `lights`: lamps indoors, `[x, y, z, range, strength]`.

A station over a planet belongs to that planet's place and host: no crossing on the way up. Haven's
stays in `space`. Everything else under "The station" in SERVER-MESH holds.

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
make harness ARGS="t63-tidemark t63-cinderbank t63-ilex t63-conflict"
```

On kind each is a host of its own: `kubectl apply -k deploy/mesh/tidemark` (not part of `make mesh-up`).

## Not decided

What a member of another faction may do in a capital, taking an outpost, trade and
missions of their own, and whether the three outposts are the "main bases" of the contested planet
(ROADMAP, "One contested planet between the three").
