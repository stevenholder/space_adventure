# The Contested Frontier: contract for the build

The design is in [visual/frontier](visual/frontier/START-HERE.md). This page is what the parallel
tasks build to: decisions, the world file, the building kit, vehicles on decks, and water. Numbers
marked *default* are open to review. A task that finds one wrong changes it here and in every end.

## Decided by the owner (2026-12-25)

- Order: the planet's ground, then the three capitals in parallel, then outward along the roads,
  the crossings (Stillwater first), the towns, the rest. The first supply run and capture come as
  soon as Stillwater stands.
- NPC convoys are a slow baseline. Players drive, escort or raid them; player loads move more and pay more.
- What reaches a home capital stocks its faction's store: weapons, vehicles, parts. On the frontier
  supply controls spawns, garrisons, repairs and vehicles. Nobody gets a damage or health bonus.
- The leg from a capital to the home planet is automatic and cannot be attacked before ship combat (#129).
- Everything but the capitals can be lost. NPCs alone take only crossings and outposts next to
  supplied ground.
- Deep water is swum slowly, without shooting, and stops ground vehicles.
- Tripo Studio credits and the TRELLIS server may be used for art.

## In place of the small planet

The place is `conflict`, radius 5,000 m; its data is in `server/data/frontier/`. The planet of
2,500 m that stood there before is gone from the code. The stations hang 1,000 m over the three
capitals, 6,000 m from the centre; the border is 6,250 m out and 6,350 m back. Zone ids (`watch`,
`crossing`, `vigil`), pads, shuttle lines and station ids are the ones it had.

**What stood on the small planet.** Everything saved there is now deep in the ground, and none of
it is lost (`server/internal/server/moved.go`). Whatever is more than 100 m under the ground when it is read:

| What | Where it goes |
|---|---|
| A player | starts at a landing, as everybody who joins on a planet does |
| A ship, with its hold | into the hangar, to be had back at any port |
| A chest, bench or other building | onto the ground above, the nearest dry and free spot, with what is in it |

The server's image carries the planet ready made: making it takes a minute and more. A host of this
place needs 1 GiB of memory (360 MB at rest, 433 MB with 8 players; it starts in 5 s on half a core).

## The world file ("pack")

65 x 65 heights a face are 123 m apart at this radius, and one message holds 1,560 colliders. So a
place may have a pack: one file with its ground, water, colliders and props. Haven and the homes have none.

- **Made** by the server from `server/data/frontier/` at start, by one deterministic generator, and
  kept in a cache folder under a hash of its inputs. It is not in git.
- **Fetched** by the client over HTTP: `GET /pack/<place>/<sha256>`, same host as `/ws`, answered by
  a host and, on the mesh, passed on by the gateway. It never changes, so it is cached for good, on
  the client's disk too. The client checks the hash.
- **Named** in message `0x001A` `pack`, S to C, UTF-8 JSON `{"place","sha256","bytes"}`, sent before
  `terrain`; inside `place_data` for a place across a border. Only a client that connected with
  `?pack=1` gets it. One without is refused by a place that has a pack.
- `terrain` still follows, with the coarse grid, for the map and the view from space. `colliders` and
  `props` are not sent for a place with a pack. A client does not simulate before it has the pack.

The file is gzip, in two members, over: `SAP1`, then sections `u8 name length | name | u32 bytes | bytes`,
little-endian. An unknown section is skipped.

| Section | Content |
|---|---|
| `ground` | `f64 datum`, `f64 low`, `f64 high`, `u16 n`, `u16 block`, `u16 sub`, `u32 count`; then 6 squares of (n+1)^2; then `count` x (`u32 block's number`, a square of (block x sub + 1)^2) |
| `water` | 6 squares of (n+1)^2, coded as the ground: how high the water stands, 0 for none |
| `cover` | 6 x (n+1)^2 `u8`: how wet the land is, then as many: how red (League), then as many: how cold |
| `flora` | `u32 count`, then for all of them `u16 u`, `u16 v`, `u8 face`, `u8 kind`, `u8 yaw`, `u8 size`, one list after the other: trees and rocks |
| `colliders` | `u32 count`, then the rows of `colliders` |
| `props` | `u32 count`, then the rows of `props` |
| `plan` | JSON: `nodes`, `sites`, `ways` (`line`: longitude, latitude, metres over the sea, one point after the other), `bridges`, `flora` (the kinds) |

A square holds `u16` codes, `radius = low + code / 65535 x (high - low)`. Each is written as what it differs
from `left + up - upper left` (what is outside counts 0, all modulo 65536): first the low bytes of all, then the high.
A block's number is `(face x 32 + row) x 32 + column`.

What is solid, in the order both sims step against it: `colliders`, then `flora`, then the props that
are solid. A tree is an upright box, `r` x size wide each way and `h` x size high, sunk 0.4 m; a rock
(`ball`) is a sphere of `r` x size, its middle half of that over the ground. Size is `min + (max - min) x size / 255`.
Trees and rocks stop shots here, and NPCs do not see through hills.

*Defaults:* n 512 (15 m), block 16, sub 4 (3.8 m), low -60 m, high +760 m from the datum. Every block that is
not deep sea has fine heights. About 330,000 plants, 20 MB.

**Sampling**, the same in Go and C#: face, u and v as PROTOCOL "Terrain sampling". `x = (u+1)/2 x n`.
The cell's block is `floor(x/block)`, clamped. A block that has fine heights is sampled bilinearly in
those, any other in the coarse ones. On an edge where the neighbour is not fine, the fine heights lie on
the coarse line, so there is no step. The finite difference of the normal is 3 m, not 2 degrees.
Water is bilinear where all four corners have some, otherwise none.

Colliders are looked up by place, in list order, so a body steps against the few around it.

## Floors, decks and ramps

- The rule for feet (`MOVES.md` 5) holds for wheels: a ground vehicle stands on the highest box or
  tread top under its middle that its wheels reach, or on the terrain if that is higher, and tilts
  to it. It accelerates, steers and brakes there as on the ground (built: GDD "Wheels on decks,
  ramps and kerbs"). Another vehicle's hull carries feet and not wheels.
- A step of up to 0.35 m is driven onto, and off. A deck's sides and railings push the hull out as
  walls do. Adjoining floors may have a gap of up to 0.1 m.
- NPCs keep to the floor they stand on, and walk between floors along the links of their site.

## Water

*Defaults.* Depth is water minus ground. To 1.0 m: wading, at `1 - 0.5 x depth` of the speed. Deeper: a
body swims at 2.0 m/s with its eyes 0.2 m over the surface and cannot fire, throw, sprint, roll or climb
anything over 0.5 m. A ground vehicle does not drive into more than 1.0 m: the drive is refused as on a
slope that is too steep. Water does not hurt.

Built with #541, the same in both sims (`server/internal/sim/water.go`, `client/shared/Sim/Water.cs`; the
numbers are in `docs/GDD.md` "Water"). Nothing is on the wire: both ends have the world file, so both know how
deep a body is. A place without a world file has no water and none of this.

*Defaults chosen where the above is silent, open to review:*

- **Depth is measured at the feet**, so on a bridge, a dam or a deck over the water there is none.
- **Nothing sinks.** A body floats with its feet 1.5 m under, in all deeper water; a fall ends there, so the eye
  never goes under and there is no underwater picture. The downed (0.8 m/s) and the dead float too, one who drags
  another swims, and bags and drops float at the surface.
- **Out again** over any bank one can walk, or with jump onto an edge, a deck or a bank up to 0.5 m over the water.
- **Swimming takes the hands:** aim is ignored, shots and swings are dropped, `reload` and throwing are refused
  `swimming`. Medicine and abilities work. Overweight swims at 1.5 m/s. No slide and no roll from 0.5 m of water on.
- **Ground vehicles** stop where the water reaches 1.0 m over the ground and can always go back; in the water no
  slope refuses them the way out. One that fell in floats with its wheels 1.0 m under and makes 2 m/s, only
  towards the nearer of the two shores ahead and behind.
- **Ships** stand on the ground only to 1.0 m. Over deeper water they float at 1.0 m, not landed, and can leave.
- **Getting out of a seat** is on a side with at most 1.0 m of water where there is one; else one swims.
- **NPCs** wade as slowly, and do not follow into deep water: they stop at its edge and shoot. One that is already
  on its way home swims. Posts of wildlife and wander points are on dry ground.
- **Nobody comes back, spawns or parks** in more than 0.3 m, and nothing is placed over more than 1.0 m.

## The building kit

One faction one kit, over one set of measures, so that people, trucks and NPCs fit all of them.

| What | Metres |
|---|---|
| Grid | 4, half steps allowed |
| Storey, floor to floor | 4.0 |
| Door for people, clear | at least 1.4 x 2.4 |
| Door for trucks, clear | at least 5.0 x 4.6 |
| Corridor, clear | at least 2.0 |
| Stairs | 1.6 wide, one sloped tread at 35 degrees at most, landing at least 1.6 deep |
| Wall | at least 0.3 thick |
| Railing, low cover | 1.1 |
| Full cover | 1.9 or more |
| Window that can be shot through | sill 1.1, at least 0.9 high |

- **Ids:** `struct.<compact|league|assembly>.<piece>`; what all share is `struct.common.<piece>`,
  and what the small places need `struct.wild.<piece>`.
- **Frame:** 1 unit is 1 m; origin on the ground in the middle of the footprint; the front is +Z in the game.
  A piece is flat and the ground is round: 120 m from its origin it hangs 1.5 m over it.
- **Solids come from the model.** The Blender script marks them as it builds, and the export writes
  `art/structs/<file>.solids.json` beside the model: `solids` (`kind` box or tread, `center`, `half`,
  `quat`) and `points` (`name`, `pos`, `yaw` in degrees, as in a zone file). Nobody types a collider. A doorway is a gap, never a box.
- **Points** (a second one of a kind is `door.2`)**:** `door`, `bay` (a truck's middle, facing out), `stock.N` (where a pallet of supplies
  stands), `post.N` (a guard), `work.N` (a worker), `capture`, `spawn`, `roof`.
- **Marks:** what changes with the owner is mesh nodes named `mark.*`; everything else stays, painted walls and
  roofs too. `mark.emblem` is only a square: the client draws the owner's emblem in it, in the square's own
  colour. On `mark.banner`, `mark.flag`, `mark.plaque` and `mark.sign`, cloth or plate in a faction's colour
  takes the owner's colour and emblem. In `mark.awning`, cloth in a faction's colour takes the owner's. Where
  nobody holds the place all of them are grey with a hollow diamond. A sign that says what a house is (a clinic's
  cross, a name) goes outside a mark, or in one without a plate in a faction's colour.
- **Stores and work:** nodes `stock_raw_N`, `stock_supply_N` and `stock_work_N` are the N-th case of what the
  place has, and drawn when it has that many; `work_*` moves only while the place works
  ([FRONTIER-WAR.md](FRONTIER-WAR.md) "A yard shows its store"). None of them has a solid. A piece with raw or
  supply cases has no `mark.*`.
- **Work buildings are enterable:** two ways in on foot at least, an upper level or a way to the roof,
  a truck bay, and no spot that sees every door. About a third of the homes are enterable.
- **Budgets:** building 14,000 triangles, landmark 30,000, small prop 3,000, with a `lod1` (a
  model of its own, id `<id>.lod1`) at a quarter or less for whatever is over 2,000. Repeated small things are pieces of their own, drawn many
  at a time. Baked detail uses at most one 2048 atlas for each model.
- A generated model (Tripo, TRELLIS) is a source: reduced and baked in Blender, scaled to these
  measures, with solids of its own. The heavy source stays out of git. The concept paintings are looked
  at, never used as a texture or a picture to generate from.

## Who does what

| Task | Owns |
|---|---|
| Ground | the generator, the pack, both samplers, the client's terrain and water |
| Decks | driving on boxes, the truck |
| Kit tool | `art/tools/bpy/frontier_kit.py`, `frontier_tex.py`, `frontier_look.py`, `art/tools/solids.mjs` ([art/README.md](../art/README.md)) |
| Nature | `flora.*`, `veg.*`: `art/tools/bpy/frontier_flora.py`, `art/nature/` ([art/README.md](../art/README.md) "The frontier's nature") |
| Compact, League, Assembly | one kit and one capital each: `art/tools/bpy/frontier_<faction>.py`, `server/data/frontier/sites/<ID>.json` |
| Regions (#546) | one faction's ten places each beside its capital: 4 towns, 2 depots, 2 camps, 2 outposts, as `sites/<ID>.json` |
| Crossings (#546) | the nine places between two factions, the field kit `struct.common.*` and the bridges of the roads |
| Discoveries (#546) | the 388 small places, written by one tool, and what stands along the roads |
| War | factions (#120), supply, capture (#121), raids (#122), stores (#125) |

A site file is the layout of one place, in metres east and north of its node in
[world.json](visual/frontier/world.json): `level` (the pads that are levelled: east, north, width,
depth, height, yaw; `slope` is how steep the ground runs from its edge, .65 if left out), `cut` (channels and gorges: `points` and `width`, or a `polygon`; `depth` is its floor and `water` its
surface, metres over the node, no `water` leaves it dry; `wall` is how steep its sides rise, 2.5 if left out), `frost` (optional: metres round the node
where the ground is snow all year and the trees are spruce, with 150 m to thin out), `rust` (the same for the red ground, red cliffs and dry trees of the League), `roads`, `put` (`id`,
east, north, yaw, height), `people` and `nodes`. Heights are metres over the node; what has none stands on the ground there.
East and north are measured at the node's height, not at the sea's, for the ground as for the pieces: 400 m over a node 58 m high are 4.6 m less at the sea.
No tree or rock of the land grows within 7 m of a piece.

In `layouts.json`, `fall` (optional: `[rise per metre east, rise per metre north]`) lets a place lie on a slope
instead of level ground; the third number of a point in `links` is then the height of the road over the node.

### Which way is east

- Longitudes of the plan and the concept maps grow towards the player's LEFT when facing north.
- The maps in `docs/visual` are therefore mirror images of the planet. Site files keep their `east` as it is: it is the
  +X of the simulation, which the game's maps draw on the left and its compass calls west.

A small place (`research-01` and the like, `sites` in world.json) has a file of the same form. It has no
height of its own: its middle must lie on a `level` pad of height 0, and heights are over that. Without `trod`
it gets a round yard by its kind.

`trod` (`width`, `points`) is where feet and wheels keep the ground bare, for the eye only: strips with
round ends, a yard over 3 m wide, a footpath or a game trail under that.

The small places are written by `art/tools/sites/places.mjs` ([art/README.md](../art/README.md)); do not edit
their files by hand. All 388 stand. Five of the map lay inside a capital's town: `hamlet-09`
and `farm-18` stand at the foot of Haven Lock's west side where the map has them; `service-08` moved to the road
to Beacon outside its storm gate, `farm-22` below Rainwell's north gardens, `bunker-03` beside Red Trestle's
west gate. Within 420 m of a capital the ground is the city's: a small place there stands on its pads, or as high
as `height` in world.json says, and shapes the land only round itself. A place belongs to the holder of the
strategic node nearest to it: its buildings, colours and guards are that faction's. *Defaults:* raiders hold 9 bunkers, 13
caves and 11 wrecks, all of them off the roads.

A player can walk to every spot a piece marks for work, guard, stores and doors, and out again:
`TestSmallPlacesAreWalked` walks one place of each kind with the game's own step, `SA_ALL=1` all of them. The
foot of a stair or the edge of a deck must lie less than 0.15 m over the ground, or the body climbs it with
its feet in the wood.

The bridges of the roads (`bridges` of the plan) are pieces of the field kit too, but in no file: the server
stands them when it opens the world, spans end to end with an end on each bank and piers to the bed
(`server/internal/defs/bridges.go`), and writes them into the world file with everything else. A
site with a file of its own brings its own bridges, as pieces with `bridge`, `viaduct` or `boardwalk_long` in the id.
There a way keeps the course that `links` in `layouts.json` draws, also over water, so lay the pieces along it: a
corner takes up to 12 m of each leg, twice.

### Along the roads

`server/internal/defs/roadside.go` stands things beside the ways by rule, from the map alone, so every start
makes the same: no file and nothing on the wire. *Defaults:*

| What | Where |
|---|---|
| Signpost with two fingers (`struct.wild.to_<node>`) | on the right of who sets out, where a way leaves the places at its ends |
| Board with the kind of place, and a lamp in the colours of the nearest holder | where the spur of a small place turns off |
| Rail | the land falls more than 3.4 m within 9 m of the edge, or 1.8 m outside a bend |
| Marker posts, a warning before it | the outside of a sharp bend; a warning also before each bridge |
| Kilometre stone, drain | every 1,000 m; at the low points |
| Cairn | every 110 m of a trail, 160 m of a path |
| Scene (`scenes`: burnt truck, rest, shrine, stacked freight, flat tyre, road works, bones, walker …) | about every 620 m of a road, 480 m of a trail; none twice within five; others on the ice |

Nothing stands nearer than 0.5 m to the edge of a way, within 8 m of what a place has built, in a tree, in
water or on a bridge. `TestRoadsideLeavesTheRoadsClear` looks at every half metre of every way, over its whole
width and up to 4.5 m. A new node needs its finger: `frontier_wild.py -- to`.

### What a place may cost

*Defaults.* Everything but a capital is open ground: no safe zone. The design sheets
([visual/frontier](visual/frontier/START-HERE.md)) give the footprints; a road enters where the sheet's
`links` say, and must stay open for a truck.

| Place | Pieces | People | Guards among them | Resource nodes | It must have |
|---|---|---|---|---|---|
| Capital | 3,400 | 110 | 16 | 12 | what the live zones have |
| Town | 900 | 40 | 10 | 6 | a hall with `capture`, 2 trucks' `bay`, stores (`stock.N`), a refinery or works, a landing pad, homes |
| Depot | 350 | 16 | 6 | 2 | a store hall with `capture`, 3 `bay`, a fuel stand, a yard a convoy turns in |
| Outpost | 300 | 18 | 14 | 1 | a bunker or keep with `capture`, walls with two gates and a way over, 1 `bay` |
| Camp | 220 | 16 | 6 | 4 | a work site with `capture`, 1 `bay` |
| Crossing | 450 | 18 | 12, of nobody | 3 | `capture`, 1 `bay`, cover on each way in, a way round for people on foot |
| Small place | 60 | 5 | 2; 2 to 5 raiders where they hold it | 1 or 2 | one thing worth stopping for |

- **To fight in:** every `capture` can be reached by three ways, one of them over a roof or an upper floor
  or under the ground; no gate or roof sees all three; from the last cover to the building is at
  most 15 m. A place is attacked along its roads, so what defends it looks out along them.
- **To work in:** a truck gets from the road to every `bay` and out again without turning on the spot. From
  `bay` to `stock` to the machine is at most 40 m on foot. Civilians have a round with jobs (`people`), indoors too.
- **To find:** each place has one shape that is known from 500 m off, and it differs from its neighbours'.
