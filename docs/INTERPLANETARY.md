# Freight from the home worlds to the Contested Frontier — contract (#547)

F1 is built (`server/internal/freight`, `store/freight.go`, `server/freight.go`) and off: a server runs it with `SA_FREIGHT=1`, or `demo` for the demonstration of I3, and never in production before the owner has decided what it carries. This is what the parallel tasks of the
[interplanetary plan](visual/frontier/INTERPLANETARY-SUPPLY-OPUS.md) build to. Everything here is a default
chosen by the agent, open to review. It starts after the ground baseline
([master plan](visual/frontier/SUPPLY-WAR-MASTER-OPUS.md) M0, M1), with the Compact's route, and one slice at a time.

In one paragraph: a **lot** of sealed equipment is made ready at a home world, goes up to its station, over to the
faction's station at the Frontier with a freighter, down to the capital with a heavy shuttle, and by truck to a
depot. The server knows at every moment who has it. What one sees is drawn from that, never the other way round.

## What it does not touch

- The raw freight that leaves a capital for home every 15 minutes, and what the faction's store is stocked with
  ([FRONTIER-WAR](FRONTIER-WAR.md) "Home"). Exports at 99, 100, 101, 140 and 156 raw stay 0, 0, 1, 40 and 40.
- Supply, raw, prices, ranks, loans, respawns, the 6 trucks of a faction, the public shuttles and their pads.
- A lot gives nobody anything. At a depot it is sealed: one can read what it is, not take it. What it becomes is
  under "What makes it one economy".

## The route

| | Compact (first) | League | Assembly |
|---|---|---|---|
| Home place, capital | `tidemark`, Lantern Reach | `cinderbank`, Hearthfall | `ilex`, Ringwood |
| Home station | `tidemark.station` | `cinderbank.station` | `ilex.station` |
| Freighter | Sounding | Iron Span | Seedvault |
| Frontier station, zone | `conflict.compact`, `watch` | `conflict.league`, `crossing` | `conflict.assembly`, `vigil` |
| Heavy shuttle | Breakbulk | Anvil | Skimmer |
| Capital | C0 | L0 | A0 |
| Depots | C5, C6 | L5, L6 | A5, A6 |

`server/data/freight.json` holds this, the times and the capacities. The Frontier's place is one field in it
(`frontier` today, `conflict` after the switch, [FRONTIER](FRONTIER.md)).

## Who has a lot

One lot is in exactly one of these at a time, in this order:

| `state` | Place whose host writes it | Holds (lots) | Next, after |
|---|---|---|---|
| `home` | home | as many as there are | the lift is free |
| `lift` | home | 3 | 60 s |
| `origin` the pier | home | 24 | the freighter stands there with room |
| `carrier` | home until it leaves, then the Frontier | 24, eight positions of 3 | 300 s, and a free berth |
| `pier` | Frontier | 24 | the shuttle stands there, and the capital has room |
| `ferry` | Frontier | 3, or one heavy | 60 s |
| `capital` | Frontier | 48 | a truck, and room at the depot |
| `truck` | Frontier | 3 | it has driven there |
| `depot` | Frontier | 48 | it stays |

A **lot** is one pallet of up to 6 crates of one class (`armor`, `ammo`, `weapon`), or one heavy piece with a serial
number (`tank`, `ship`). A heavy piece takes a whole position, a whole shuttle, is never split, and stays at the capital.

`held` is beside it: a reason why it does not go on (`no_room`, `no_berth`, `route`, `enemy`, `offline`, `seal`). It
stays with whoever has it. Nothing is ever dropped, sold off or sent to another place by itself.

## How it moves

- **All hosts share one database, so a move is one transaction.** Table `freight_lot`, one row a lot:
  `id`, `faction`, `class`, `qty`, `serial`, `parent`, `depot` (where it shall go), `place`, `state`, `slot` (its
  position aboard), `since_ms`, `due_ms`, `held`, `rev`. Table `freight_move`, only added to: `id`, `lot`, `faction`, `rev`,
  `from_state`, `to_state`, `place`, `body` (a hash of what was asked, without the times), `at_ms`.
- **A move** is `(id, lot, rev, to)`. In one transaction, fenced by the epoch of the place that has the lot
  ([SERVER-MESH](SERVER-MESH.md) "The fence"): the row must be at `rev`; the row changes and `rev` rises by one; the
  receipt is added. The same `id` with the same body gives the first receipt again. The same `id` with another body
  is refused. A host that lost its place writes nothing.
- **Between two places** there is one move, `carrier`: when the freighter leaves, the home host writes the Frontier into
  `place` and `due_ms` into the row. From then on it is the Frontier's to read, when it is up and `due_ms` has passed.
  Nobody has to be running while it flies, and nothing waits in a queue that could be lost.
- **Being aboard is the reservation.** Each faction has one lift, one freighter, one shuttle and one truck, and only that
  one fills the stop after it. It leaves when there is room for all it carries, so nothing on its way can find it full, and
  no reservation can run out. The capital also keeps the room of the lots on its truck, which may have to come back.
- **When one leaves:** it is back from the last trip, and it is full or its oldest lot has waited long enough (lift and
  shuttle 30 s, truck 60 s, freighter 5 min). A freighter that still has lots aboard has not come back: no second one leaves.
- **Split:** the parent ends (`state` `split`), its children carry on with `parent` and the same sum, in one transaction.
- **After a doubt** (a commit without an answer) the host reads the row and the receipt by `id` before it does anything.
- **A host remembers nothing between two looks.** What is to do follows from the rows and the time, so a restart is the same as going on. It reads the rows of its place. A step is due when its time has passed; no step is done twice, as its move has
  its receipt. There is no catching up beyond that: each lot goes on from where it is.
- One host without the mesh (SQLite) does all places itself, with the same code and without the fence.

The war's `whole` does not count lots, and lots do not count in it. Their own sum: for each faction and class, crates made
ready = crates in all rows that are not `split`.

## The truck

Until F4 it is only a time: the length of the shortest way through the faction's places, at a truck's speed. Then:

A truck with lots is a job of the war with `good` `lots`: the same roads, crew, escort, raid and 700 m rule, but **not** one
of the 6, at most 1 a faction, and never lost by chance. While these are shadow runs nobody can loot its lots: when its crew is dead
they are back at the capital, with their receipt. If the depot is not the faction's any more, or the way is cut, it goes
back the same way.

## On the wire

To a member, about the own faction only: message `0x001C` `freight`, S→C, JSON, with `?freight=1`, on joining any place
of the route and then at most once a second what changed:

```
{"full":true,
 "lots":[{"id":"C-0007","class":"ammo","qty":6,"state":"carrier","depot":"C5","slot":"A2","since":…,"due":…,"held":""}],
 "gone":[],
 "runs":[{"id":"carrier","state":"out","since":…,"due":…}]}
```

`runs` are the movers that are not at their stop, always all of them: `out` with lots until `due`, or `back`, empty. Who
joins a faction or leaves it gets a full message again; without a faction it has no lot in it.
Times are Unix milliseconds. Guests and other factions get neither lots nor times: they see the ships and trucks
that are in their sight, without a number. There is no command: a client cannot move a lot.
The three ends change together, as always; `make godot-codec`.

## What is drawn

From the last message only: a cradle in a slot, a crate on a rack, a shuttle on its way between `left` and `due`. An animation that is
cut short, a scene that is unloaded or a client that joins in the middle changes nothing. Sizes are those of the
[ships](visual/frontier/fleet/README.md), the [piers](visual/frontier/interiors/README.md) and the
[yards](visual/frontier/aprons/README.md); a cradle is at most 12 × 24 × 8 m, and its way 16 × 10 m clear.

A lot is `struct.freight.lot.<class>`: a pallet of 2.4 × 1.1 m, its long side along X, with six crates two high, at most 1.5 m; it shows as
many crates as `qty` says. Its class can be told by the crates' shape and mark as well as by the seal's colour. A heavy piece is
`struct.freight.heavy`, 4.4 × 12 × 2.8 m along Z, on `struct.home.cradle`: along the lift, across the freighter. From afar
both and the two ships are drawn as their `.lod1` (`Game/Cargo.cs`).

**The piers of the home stations** (#759) are `pieces` of the stations' rows ([WORLDS](WORLDS.md) "Stations"). A part that moves is a
piece of its own, drawn in its pose at rest; `HavenStation.Part(station, name)` gives its node. X is +124 at Tidemark and
Ilex, −140 at Cinderbank; "out" is the side that looks away from the station.

| Part | Pivot, in the station's frame | Travel |
|---|---|---|
| `gate.lift.1` `.2` (Z −45.9), `gate.carrier.1` `.2` (Z −128.1) | on the floor, in the middle of the way | shut at rest; open 8.1 m along the leaf's own +X, into the wall |
| `collar.1`, `collar.2` | (X, 0, −133), on the floor of the way | in at rest; `.1` 2.5 m and `.2` 5 m along −Z: then `.2` ends at the ship, Z −138 |
| `clamp.1`, `clamp.2` | (X ± 24, 2.4, −134.1) | in at rest; 3.2 m along −Z, to the ship's side |
| `crane` | (X + 19.1 out, 0, −86) | ± 29 m along Z, over the three banks |
| `crane.trolley`, `crane.hook` | the same; they go with the bridge | ± 6.5 m along X; the hook also 6.5 m down |
| `door.bridge` (hall), `door.crew` (pier) | X +37.65 and +92.4 (Cinderbank −37.65 and −108.4), Z −79 | shut; the crew's bridge is between them. They are not part of the freight and nothing opens them |

`struct.home.cradle` stands nowhere: whoever draws a heavy piece puts it under it (origin on the floor in its middle, 11.6 × 23.6 m along
Z, what it carries stands at Y 0.75), in the lane and at rest in the heavy bay, (X − 20 in, 0, −109). A lot's place in a bank is at 14, 18,
22 and 26 m out, Z of the bank (−58 `armor`, −86 `ammo`, −114 `weapon`) + 5 for 1 to 4 and − 5 for 5 to 8, 2.8 × 5.7 m, on the floor. No place holds
anything until the server says so.

A gate that is drawn open is still shut for bodies: its solids stay on the server, so nobody walks out through it.

**What moves, and when** (`client/godot/Game/CargoStops.cs`; the client works it out from the ships it sees, engines off and standing, and
is sent nothing for it). In the yard, with the lift on the pad: the hall's door opens in 3 s, then the bridge goes out in 3 s, the hoist
goes up in 5 s; when the lift leaves, all go back, and the bed gates open once the platform is down. On the pier: the lift's gate opens
with the lift; for the freighter the collar and the clamps go to the ship first (4 s), then its gate opens. The crane goes over the banks
while a ship is open and a lot waits.

**The lots that wait** (`CargoStop` in `client/shared/Core/Cargo.cs`) keep their place for as long as they are there. In a yard: three on the
ready beds beside the hoist, then twenty in the racks A1 to A5 and B1 to B5, lower deck first; one heavy piece on the hoist's platform. On
a pier: eight a class in its bank, one heavy piece in the bay. More than that is in the store's count and not drawn. They are shown at
the own faction's yard, pier and ships only.

### The two cargo ships of the home leg

Vehicles of the server like the scheduled shuttles, flown by `runs` alone: everybody in sight sees them, and
nobody learns more from them than that they fly. Each has an NPC crew and no seat for anybody else, no owner, no lock and
no hold one can open. They are there from the first second, with or without lots; without `SA_FREIGHT` there are none.
The passengers' round of 240 s knows nothing of them, and they nothing of it.

| | `ship.lift.<maker>` | `ship.carrier.<maker>` |
|---|---|---|
| What | the home lift, yard ↔ home station | the line freighter: Sounding, Iron Span, Seedvault |
| Makers | `rivet` Compact, `switchback` League, `lumen` Assembly | the same |
| Origin | middle of the ship, on the floor of its hold | the same |
| Axes | +Y up, +Z the nose, metres | the same |
| Envelope, nothing sticks out | 36 (X) × 44 (Z), landing gear down to Y −2, top at most Y +16 | 28 (X) × 176 (Z), Y −8 to +20 |
| Hold | 16 × 34, Z −22 to +12, 10 high, open at the stern | 24 × 144, Z ±72, 10 high; bridge and drive at the ends |
| Way in | the stern, Z −22, 16 × 10 clear | a hatch on each side, X ±14 at Z 0, 16 × 10 clear; the middle, Z ±8, stays empty |
| Positions | `A1` `A2` `A3` at Z +5, −5, −15; a heavy piece `A` at Z −5 | `A` to `H` at Z +64 −64 +48 −48 +32 −32 +16 −16; in each `1` `2` `3` at X −8, 0, +8 |

- Moving parts are nodes of the model named `part.<name>`, modelled in their pose at rest (shut, folded, gear down), each
  with an empty beside it, `part.<name>.end`, where the node is when it has moved all the way. Lift: `part.door.<n>` (the
  stern), `part.gear.<n>`. Freighter: `part.hatch.l.<n>` (−X), `part.hatch.r.<n>` (+X). Engines are `engine.<n>`, lamps `lamp.<name>`.
- **Where the lift stands:** at the yard with its origin on the transfer plane, over the pad's centre (U 0, V 64), the nose
  outward, so that the landing deck is 2 m under that plane. At the station at (X, 0, −22), the nose to +Z.
- **Where the freighter lies:** at a home station at (X, 0, −152), at the Frontier's (X, 0, −126), its keel along the station's X and
  the nose away from the station. So the hatch is on its left where X is positive and on its right where it is negative.
  It comes along its keel behind the station, slides to the pier, and leaves along its keel: it never turns.
- **Whoever is in or under one** when it leaves or lands is put aside: at the yard on the ring road before the hall, at a
  station where passengers arrive. What is parked there is moved to the nearest free place.
- A ship is flown once its vehicle is in `vehicles.json`; until then the lots go on without being seen.
- **When:** it stands at the stop before it until `runs` says `out`; the last lots are aboard then. It is at the next stop at
  `due`, and `back` begins there: it stands there for the first fifth of that time, to be
  unloaded, and at its own end for the last quarter, to be loaded. The freighter is seen for the first and the
  last 40 s of a trip; between them it is nowhere.

### The launch yards of the homes

A yard is one rigid group of pieces (`yards` in the capital's zone file, [WORLDS.md](WORLDS.md)). Its frame is the atlas's:
U to the right of who looks from the hall to the pad, V outward, metres; the origin is on the ground under the hall's middle. Outer Quay: 268 m from the middle of Lantern Reach at 343 degrees. Transfer plane
6.0 m, landing deck 4.0 m, hall floor 0.08 m, top of every roller bed 0.33 m.

Everything in the zone file stands in its pose at rest. These move, all of them pieces of their own, each along one straight line. The file
of each has the node `part.<name>` and the empty `part.<name>.end`, the end of its way. In the client `Structures.Parts` finds them by yard
and name, and `Part.Go(t)` puts one between rest (0) and end (1). Without a state they rest. Their solids do not move, so what moves is
solid only where it is at rest.

| Piece, `struct.compact.` | Node | Origin at rest (U, height, V) | End, from there | When |
|---|---|---|---|---|
| `quay_platform`, 16 × 28 m | `part.hoist` | (0, 0, 2), its rollers at 0.33 | 5.67 up: rollers on the transfer plane | the hoist |
| `quay_gate`, 3.4 m, four of them | `part.gate` | (8.75, 0.08, V 8, 1, -6) for ready 1, 2, 3, then (-8.75, 0.08, 0.8) for the inspection | 2.4 up | open only while the platform is down |
| `quay_door`, two leaves of 8 × 10 m | `part.door` | (-4, 6, 18.35) and, turned by 180, (4, 6, 18.35) | 8.2 aside, away from the middle | open before the bridge goes out |
| `quay_leaf`, 16 × 12 m, the outer half of the bridge | `part.bridge` | (0, 4, 24), under its fixed root (V 18 to 30) | 12 along +V: V 30 to 42 | only with the lift down and its stern door open |

Fixed, for the lots: ready beds 1, 2, 3 at (13.3, 0.33, V 8, 1, -6), the inspection's bed at (-14, 0.33, 0.8), the red cage round
(-14.5, 0.08, 7.4). The racks at the walls are empty in the file: lots in them are the game's to draw. A1 to A5 are at U -34.7, B1 to B5 at U 34.7, both at V -15.05, -11.95, -8.85,
-5.75, -2.65. Each has two decks, at 0.30 and 2.46; free on each are 2.98 along V, 1.2 along U and 2.0 (upper: 1.8) up. A pallet lies with its
long side along V and is taken from the lane, towards U 0. The lift stands at (0, 6, 64). Its envelope, the way straight up from it and the way in from the sea are free
(`TestOuterQuayFree`); lamps and rails keep 16 m from its sides.

Ten people work there or look on. The operator in Control, the pad's marshal and the cart's driver at the inspection's bed do their work
only while the lift stands at the yard, and wait at their posts while it is away or there is no freight. What they do moves no lot.

## Checks

| | |
|---|---|
| I1 | one Compact lot reaches Davit once, with nobody there, across a restart in every state |
| I2 | every move asked twice, and by two at once: one receipt, one change |
| I3 | the demonstration: 36 crates and 2 heavy pieces a faction; 18 crates at each of 6 depots, 6 pieces at the capitals, nothing over or missing, 108 in all |
| I4 | either host killed before the commit, after it, and after the answer: the same end as without |
| I5 | the Frontier is down while a freighter arrives: it waits, and is let in once |
| I6 | a stale host that comes back changes nothing |
| I7 | a full depot, a cut road, a lost depot: held or back at the capital, with a reason, and the other factions go on |
| I8 | nobody of another faction, and no guest, is told of a lot |
| I9 | the war with and without freight from the same seed: the same stocks, exports, stores and trucks |
| I10 | the public shuttles keep their times while freight is handled |
| I11 | with 18 trucks and 40 players a tick stays under 5 ms on every host |

## Slices

| | | Needs |
|---|---|---|
| F1 | rows, moves, reservations, the whole route by time without a picture, the wire. I1 to I6, I8, I9 | the ground baseline |
| F2 | home: warehouse, cargo lift, freight berth, the freighter; Compact first | F1 |
| F3 | the Frontier station's pier, the heavy shuttle | F2 |
| F4 | the capital's freight yard, the truck. Haven Lock's yard is the first of the three | F3, the three supply corridors |
| F5 | receiving at C5 and C6; then all of it for the League and the Assembly | F4 |
| F6 | all three together, people, load | F5 |

## What the home worlds could make today

Counted by `TestHome*` (`server/internal/defs/homecost_test.go`) from the recipes and the capitals as they are, for
[the manufacturing plan](visual/frontier/HOME-MANUFACTURING-OPUS.md). Factories have no place yet: that waits for the
maps of the home worlds.

| Home | Dug by its capital | Hunted | For 60 cells it lacks |
|---|---|---|---|
| Cinderbank | carbon, copper, iron, sulfur | hide, scrap | nothing |
| Ilex | carbon, crystal, resin, silica | hide, scrap | 1 sulfur |
| Tidemark | copper, ice, iron, silica | hide, scrap | 1 sulfur, 1 carbon |

- **Only cells on Cinderbank can be made from what one home has.** Everything else the store sells needs something from
  another world, on each of the three, and no home sells materials: the shop that does is on Haven.
- **Every source is reached on foot, and one gets back** (`TestHomeNodesWalked`, `server/internal/server/homewalk_test.go`): the 16 nodes of
  each capital, 218 m from its square, are a way of 222 to 310 m, 30 to 41 s at a sprint; both herds 273 to 296 m. (Searched
  once on a grid of 1 m. The test looks faster and coarser, and logs ways up to 60 m longer.) An animal of the homes always
  drops 2 scrap, so 60 cells take three of a herd of five.
- **No home has a weapon for who comes with none** (`TestHomeWeapons`): nobody sells one, and each that can be made lacks something
  there. The pistol and the 24 cells everybody gets on the station over Haven are enough; without them the scrap is out of reach.
- Raw value of one piece, beside what the faction's store takes for it:

| | Cell | Medkit | Grenade | Pulse Rifle | SMG | DMR | Bulwark suit |
|---|---|---|---|---|---|---|---|
| Raw | 1.2 | 16 | 10.2 | 256 | 256 | 601 | 405 |
| Store | 2 | 14 | 18 | 96 | 72 | 192 | 192 |

  **The store sells weapons and armour for 28 to 47 % of what is in them.** That is right while they come from raw
  freight by number, and a loss for whoever would make them.
- The Heavy Rover takes two parts that only a vehicle specialist of rank 10 can make.

## What makes it one economy (the owner's decisions)

The owner accepted the proposals on 2026-12-26, and wants the economy in balance, where a small deviation is fine: 1 and 2 as they stand below, and a store price is about what the piece costs to make, changed only once the factories make
them. Still open: 3. Until they are built the only lots are those a test puts there.

1. **Where lots come from.** Proposed: from the raw freight that arrives home. It would stock the home world's works, which
   make lots of it, so that what the Frontier digs comes back as equipment. It would also close the gaps in the table above.
2. **What a lot becomes at a depot.** Proposed: stock of a small store of the faction there, armour, weapons and ammunition by rank,
   and heavy pieces as vehicles to draw at the capital. No bonus for anybody, as decided.
3. **Whether a truck with lots can be raided**, and whether the ships can be attacked (not before ship combat, #129).
