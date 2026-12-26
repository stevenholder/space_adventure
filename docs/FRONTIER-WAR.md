# The supply war on the Contested Frontier — contract (#547)

Being built. Everything here is a default chosen by the agent, open to review, except what
[FRONTIER.md](FRONTIER.md) "Decided by the owner" says. Joining a faction and standing follow
`docs/ROADMAP.md` "Phase 34" (#120); capture follows its "Outpost capture" (#121) with the changes
below. All numbers are in `server/data/war.json`.

In one paragraph: mines and camps dig raw freight; towns turn it into supplies; supplies go out
along the roads to depots, outposts and the crossings, and raw freight goes back to the capital, up
to the station and home, where it stocks the faction's store. A place with supplies has its whole
garrison, lets its people respawn and draw a truck, and repairs them. A place without cannot hold.

## Factions and players

- `compact`, `league`, `assembly`. A character has one or none, and `standing` −100…+100 with each.
- A faction is joined and left with a recruiter, `npc.<faction>.recruiter`; each capital has one, in its
  safe zone (110 m round the landing), and near them `npc.<faction>.quartermaster` with the faction's store. The
  main hall with the `capture` point lies outside it.
- **Members of another faction** are enemies of a faction's guards, on sight, everywhere but in the
  safe zones. **Who has no faction is a guest**: guards leave them alone until they shoot, they may
  trade and haul for anybody, and they can bring a bar down but not take a place.
- Standing: as Phase 34, and +1 for each 10 cases hauled to a place of the faction, at most 10 a day.

## Places

The 42 places of `server/data/frontier/world.json` and their 78 ways. A place has

| Field | |
|---|---|
| `owner` | a faction, or none. At the start the letter of its id says it; the crossings have none |
| `bar`, `by` | how far it is taken (0 to 100), and by which faction |
| `supply`, `raw` | what is in its stores, in **cases** |

A case is an item, `freight.supply` or `freight.raw`, of 25 kg: a person carries one, the
freight truck 100. It is never made from nothing: it comes out of a place's store and goes into one.

| Kind | Makes, per hour | Uses supply, per hour | Holds supply | Holds raw |
|---|---|---|---|---|
| Capital | 30 supply | 0 | 600 | 600 |
| Town | 12 raw, and turns up to 40 raw into supply | 8 | 200 | 200 |
| Depot | – | 4 | 400 | – |
| Camp | 30 raw | 4 | 40 | 90 |
| Outpost | – | 10 | 80 | – |
| Crossing | – | 12 while held | 80 | – |

What a town makes itself is enough for itself and one neighbour: nobody can be starved out for good.

**How a place is** follows from that, and from whether it is **connected**: a chain of roads and
tracks (not trails or paths) through the faction's own places to its capital.

| `state` | When | What it does |
|---|---|---|
| `supplied` | supply at least a quarter of what it holds | whole garrison; members respawn here and draw vehicles; repairs |
| `short` | less | half the garrison; respawning, but no vehicles and no repairs |
| `out` | none | a quarter of the garrison, no respawning, and its bar moves twice as fast |

`cut` beside it: not connected. Nothing comes; what is in store runs down.

What a member takes from it: a respawn 1 supply, a drawn vehicle 10. (Repairs wait until vehicles take damage.)
A drawn vehicle is a loan: one at a time, lockable and with a hold as one's own, gone 10 minutes after it was left
empty and out of sight, or an hour if something is in its hold; it stays a loan for who steals it.
**Nobody is ever stronger or healthier because of supply.**

## Freight

**By players.** At the counter of a place (its `counter` point, within 5 m) cases are bought and
sold for credits. The price of the next case is `base × (2 − 1.5 × stock ÷ holds)`; `base` is 12 for
supply and 7 for raw, times what the kind of place pays (`pays` in war.json: an outpost 1.6, a crossing 1.8; for raw a camp 0.7, a capital 1.5). Buying costs a tenth more. So a load pays by how short the place is, and buying
and selling in one place always loses. A place buys only what it can hold, and never sells its last
quarter of supply. A counter serves its own members and guests; a crossing without an owner, nobody.

**By the faction's own trucks**, slowly. Once a minute each faction looks at its connected places and
sends at most one truck, and has at most 6 on the road:

1. supply from the nearest place with more than half of what it holds to the one that is shortest for
   its size and under half, outposts and crossings first;
2. raw from a camp with 20 or more to the nearest town with room;
3. raw above 100 from a town to the capital.

A truck carries up to 20 cases and drives at 10 m/s, the quickest way over places of its own. If that
way is lost while it drives, it looks for another from the next place it reaches, or goes back.

**Home.** Every 15 minutes a capital sends up to 40 raw above its first 100 by shuttle. Nobody can
attack that yet (#129). At home each lot becomes the goods the **faction store** is furthest short of.
The store sells to members, by rank, at 1.2 × an item's value, and only what was sent.

## A truck on its way

The server keeps a **job**: `id`, faction, cargo, from, to, the way, when it left and how far it is.
The cases leave the store when it is made and are in exactly one place all the time: the store, the
job, the truck's hold, a wreck, somebody's bag.

- **Nobody near** (700 m): it is a point that moves along its road. Where two roads of a place end apart
  (a capital's at its ring), it goes from one to the other along the place's own streets that are 6 m wide or
  more. `at` on the wire counts the roads only: there it stands at the end of the first.
- **Somebody near**: it is a truck (`vehicle.truck.neutral`) and a rover 22 m ahead of it, two people
  in each, on the right side of the same road, at the same point. It stops for people and vehicles on the
  road and drives round them; where people shut the road it creeps on after 20 s, on a side with no vehicle in it; vehicles across both lanes stop it. Shot at, or with an
  enemy of its faction within 80 m, it stops; everybody gets off and fights; 20 s after the
  last enemy they get on again. How many cases it carries, and of what, is seen on its bed;
  while it is loaded they come onto it one after another, over the 45 s before it leaves.
- **Lost** when its crew is dead (vehicles take no damage yet): then the truck stands there, unlocked,
  with the cases in its hold, for whoever takes it. After 30 minutes with nobody near it is gone, and
  the cases with it. The rover can be driven too, until it has stood empty for a minute.
- Far from everybody, a leg next to an enemy's place or a crossing that is not held is lost with a
  chance of 1 in 12. A truck with half its cases stands beside the road for 30 minutes. A
  truck somebody could see is never lost by chance.

## Taking a place

- Each site has a `capture` point, 12 m around. Rules as in Phase 34: 60 s to bring the bar down, 60 s to
  take the place, 2 people ×1.5, 3 or more ×2, held while two factions are there, back at half speed
  when nobody is. The garrison counts as people of its owner.
- A faction can only take a place next to one it holds and that is not `out`, over any way, a path too. **The
  capitals cannot be taken.**
- When it changes hands: the old garrison is gone, the new one comes over 60 s (nobody of it comes, or comes back, while an enemy is within 60 m), half of what is in store
  stays, trucks on the way there turn round, flags and marks change. Buildings stay as they are.
- Everybody of the winners within 60 m: +5 standing, 100 CR.
- **NPCs alone** take only outposts and crossings. Every 30 minutes, on one border after another, one
  of its two factions sends six people along the road to a crossing nobody holds, or to one of the
  other's outposts or crossings, from the place with the most supply next to it. The two have the first choice
  by turns, one round of the three borders each; the other goes if the first has nothing it can take.
  Far from everybody they win if the garrison is under half and lose otherwise; if somebody is near they
  fight it out.
  A place taken in the last hour is left alone.
- An empty server changes no towns, depots or camps, and never the last way into a capital.

## A yard shows its store

At a yard one sees, with no panel, how much raw freight there is, how much supply, whether work goes on and what
is leaving. All of it follows from the `war` message; nothing in a yard gives or takes goods.

- **Stillages**, steel frames with cases on four layers: `struct.common.stillage_raw`, `stillage_supply` (16 cases,
  1.4 x 1.0 m, 1.75 m high) and `stillage_raw_3`, `stillage_supply_3` (three beside each other, 48 cases). The cases
  of the store are shared among the stillages of a place evenly, to the last case. So every stillage is as full as
  the store is, and a layer is a quarter: with less than one layer the place is `short`, with none it is `out`. If a
  place has less room than it holds, they show the share; with room for all it holds, one for one. An empty frame
  stays, and is always solid.
- **Work goes on** (`war.War.Works`, and `WarState.Works` in the client, one rule) at a town with raw freight and room
  for supply, at a camp with room for raw, in a capital with room for supply, and elsewhere while there is any supply.
  Machines built for it turn only then, and people with a job `when` do it only then ("In a site's file").
  Metal that is hot, a plate in the mill or a billet under a hammer, is there only then too (`fk.stocked('work', 1)`).
- **What leaves**: cases of a job are out of the store from its first moment, so out of the stillages too, and come
  onto the bed of the truck.
- A place shows it if its file has stillages. `art/tools/sites/yards.mjs` puts them down from a row of its table
  `YARDS`: where they stand (free spots, or the pieces' own `stock.N` points), what people wait for, what other cargo
  goes away. It keeps the ways, marks and doors free. So far C2, C6, C8, C10 and
  all places of the League have a row.

## What is stored

All of the war is one row of the place, `war:<place>` in the table `structure` (its JSON is in `machine`), so
that it is written by the host that holds the place, and in one transaction with whatever it traded with: a
bag, a vehicle's hold. It is written every 5 s and at every trade. On a character are `faction`,
`faction_left` and `standing`. SQLite and Postgres. After a restart at most one hour of
making and using is caught up, and trucks go on from where they were.

## On the wire

- `?war=1`: the client understands it. `0x001B` `war`, S→C, JSON, on joining a place that has
  a war and then at most once a second with what changed:

```
{"full":true,
 "rules":{"kinds":{…},"price":{…},"supplied":0.25,"truck":{"speed":10},"capture":{"radius":12,"seconds":60},"draw":["vehicle.rover","vehicle.truck.neutral"]},
 "places":{"C10":{"owner":"compact","bar":100,"by":"compact","supply":61,"raw":0,"state":"supplied","cut":false,
   "marks":{"capture":[x,y,z],"counter":[x,y,z]},"here":{"compact":2,"":1}}},
 "trucks":[{"id":7,"faction":"compact","from":"C10","to":"X1","way":["C10","X1"],"at":412.5,"good":"supply","cases":20,"entity":0,"state":"driving"}],
 "gone":[6],
 "news":[{"kind":"taken","place":"X1","by":"compact","from":""}]}
```

  A held place has `bar` 100 and `by` its owner; an enemy at the point brings it down first.
  `rules` and `marks` (`capture`, `counter`, `recruit`, `store`; in the world) are only in the full message. `here` is who
  stands at the capture point, people of each faction, `""` guests; it comes when it changes, `{}` once when they are gone.
  A `rank` in the store's rows is the standing one needs. `at` is metres along the way from its first place. A client is told of the trucks of its own
  faction, and of any whose entity it sees. `state`: `driving`, `stopped`, `fighting`.
  Guests are told of places, and of trucks they see. Between two messages the client moves a truck
  that is `driving` along its way at `rules.truck.speed`.
  Without `rules` a client shows no prices. What it shows is an estimate: the answer to `freight` is what counts.
- The recruiter is `npc.<faction>.recruiter`, who sells from the store `npc.<faction>.quartermaster`.
- `news.kind`: `taken`, `attacked` (a bar moves, once in 60 s for each place), `delivered`, `lost`, `short`, `cut`.
- Event `0x0020` `standing`, to one player, on joining and at every change:
  `{"faction","rank","standing":{"compact":12,…},"left":<unix seconds, 0>}`. `rank` is the standing it begins
  at, as in the store's rows: 0 Recruit, 25 Trooper, 50 Veteran, 75 Officer; 0 without a faction.
- Whose a player is hears everybody as event `0x000F` `worn`, `faction=compact`, with their other looks;
  `faction=` when they left.
- Commands, each refused with `reason`:

| Cmd | Body | Answer |
|---|---|---|
| `0x0030` `pledge` | `{"npc","join":true}` or `{"npc","join":false}` | `{"faction","standing"}`. `out_of_range`, `wrong_npc`, `standing`, `too_soon`, `already` |
| `0x0031` `freight` | `{"place","good","qty"}`: above 0 buys, below 0 sells, 0 asks. `"vehicle"` in place of the bag: its hold | `{"stock","holds","buy","sell","cases","inventory","credits"}`, the prices of the next case, how many it was, and `hold` of the vehicle if one was named. `out_of_range`, `not_yours`, `enemy`, `no_stock`, `no_room`, `no_money`, `not_owned` |
| `0x0032` `draw` | `{"place","vehicle":<def>}` | `{"entity"}`: a loaner on the free `bay` nearest to the counter. `out_of_range`, `enemy`, `short`, `no_bay`, `one_only` |
| `0x0033` `respawn_at` | `{"place"}`, while dead; `""` for the capital of one's faction, for a guest the nearest safe place. A member who has said nothing after the usual 5 s gets 10 s more | `{}`. `enemy`, `out`, `cut`, `not_dead` |
| `0x0034` `faction_store` | `{"npc"}` or `{"npc","item","qty"}` | `{"rows":[{"item","qty","price","rank"}],"inventory","credits"}`, `rank` the standing it takes |

## In a site's file

- `marks`: `[{"id":"capture","east":0,"north":4,"height":3.2}, …]`, height over the node, or left
  out for the ground. `capture` says which of the kit's `capture` points it is; `counter` where freight is bought and
  sold (at the stores, in reach of a `bay`); a capital has `recruit` and `store` in its safe zone, where the server
  puts the recruiter and the quartermaster of its faction, looking along `yaw` (0 is north). A place without
  marks takes the first `capture` point in it for both.
- `bay`, `stock.N` and `spawn` are the points the pieces bring.
- **The garrison** is who `people` puts there as `npc.<faction>.guard` or `npc.<faction>.gunner`. After a capture the
  same number of the new owner's stand in the same places. At a crossing they are `npc.raider.guard` and
  `npc.raider.gunner`.
- A job of somebody in `people` may have `when`: `"raw"` or `"supply"` is only while the store has a case of it,
  `"work"` only while the place works. Until then they stand at that stop. Without it they always do it.
- What changes with the owner: pieces whose id has `.banner` or `.flag` in it, and in every other piece the
  nodes `mark.*` ([FRONTIER.md](FRONTIER.md) "The building kit"). The client does it alone, from `owner` of the `war`
  message; all else stays.

## Slices

| | | Needs |
|---|---|---|
| W1 | factions on characters, recruiter, `standing`, guards by faction | – |
| W2 | places, stock, making and using, home and store, the `war` message, saving | W1 |
| W3 | freight at the counter; the player's own truck | W2, #542 |
| W4 | trucks of the factions: jobs, far and near | W2, #542 |
| W5 | capture, garrisons, flags, NPC attacks | W2, sites with `capture` |
| W6 | respawning, drawing and repairing | W5 |
| C | the client: map with places, ways and trucks; the bar; counter, recruiter, store and respawn screens | the wire above |

## The tour

`SA_TOUR=1 go test ./internal/server -run TestTour -v` uses the whole planet as a player does, with the
server's own simulation and the shipped files: a truck and a rover on every road in both directions; every
way a convoy takes through every place, metre by metre; a walk from every road's end to the capture point,
the counter, the bays and a capital's services, and back; every respawn; a drive out of every bay. It names
what is wrong with the piece, the place and the metres east and north of its middle. `SA_TOUR=A4,X2` asks for
some places or roads (`C5-C1`). Without `SA_TOUR`, as in CI, it is one town and one road. Run it for a place
after every change to its site.

`-run TestTourApproaches` measures the nine crossings from both sides: what a truck of the war takes from the
capital, and what a player's truck takes to the counter and to the capture point, and says where one side is
over a tenth behind. A crossing without a site is measured by the war's truck only.

What the factions make of it, measured: [FRONTIER-BALANCE.md](FRONTIER-BALANCE.md).

A truck has to get away again from every point of a way out of a bay, also after it stopped there. The trails
Y1–Y2 and Z1–Z0 have stairs and boards in them and are for feet only: `TestTourTrails` walks them.

`test/t73-first-evening.mjs` is a new player's whole evening over the wire, 20 minutes: joining, a truck, 20
cases, 5 km to Marrow Bridge, taking it, selling, a death, and the drive home.

## Criteria

| # | |
|---|---|
| C300 | A faction is joined at its capital, left at a price of 30 standing, and kept over reconnect, restart and a trip to another planet |
| C301 | In an hour without players every place makes and uses what the table says; the sum of all cases is what it was, plus made, minus used, turned into goods and lost |
| C302 | A case bought and carried to another place is in exactly one store or bag at every moment, also when the server is killed in between |
| C303 | A place whose roads are lost is `cut`, runs down and becomes `out`; its garrison shrinks; with the road back it recovers |
| C304 | A truck drives the same way at the same speed whether somebody watches or not, and turns into a real one and back without a jump of more than 2 m or a change in its load |
| C305 | A truck that is stopped fights; when its crew is dead its cases can be taken, once |
| C306 | A place changes hands as described, only next to supplied ground, never a capital; owner, bar and stock survive a restart |
| C307 | After 24 simulated hours without players every faction has its capital, towns, depots and camps, and none has run out of supply |
| C308 | Two factions with two clients each play the loop at Stillwater: haul, escort, raid, take the bridge, respawn there |
| C309 | A tick stays under 5 ms with the war running, 18 trucks and 40 players |
