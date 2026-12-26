# Hangars: storing vehicles at a port

**Contract for [#518](https://github.com/stevenholder/space_adventure/issues/518).
Built so far: H1 to H4, at Haven Port and the seven stations, and of H5 Haven's three bases. The
capitals and outposts (H5) and the load test (H6) are open.** It builds on
[VEHICLES](VEHICLES.md), whose rules hold wherever this says nothing.

**Decided by the owner (2026-12-25):**

- Vehicles are put away and brought out again at a place, so a ship is somewhere and
  has to be moved from there. It is done at a **kiosk**, not with an item one carries.
- A vehicle is stored **at the exact port**. One left at Breakwater is not at Haven Port.
- Storing is **free**. Nothing is delivered from port to port, for now.
- Vehicles come and go by an animated **lift**.
- One works with a screen of the game's own, laid out like the missions, not with the
  kiosk's surface. It is a **tab of the backpack**, to look at anywhere; taking out
  and storing work at a kiosk only.

Everything marked *default* was chosen to fill in the rest and is open to review.

## What the player sees

### The VEHICLES tab

The backpack's buttons Craft by hand, Stats and **Vehicles** work as tabs: each opens its
section to the right of the bag, and the open one is lit. This is the third, laid out like
the missions. Two of a kind are told apart by a number, "Buggy 2".

```
Your vehicles                                             HAVEN PORT • kiosk
┌ AT THIS PORT / 2 ─────┐  ┌──────────────────────────────────────────────┐
│ ▸ Lumen Scout         │  │  (picture)      Lumen Scout                  │
│   Utility Rover       │  │                 One seat and a hold …        │
├ ELSEWHERE / 2 ────────┤  │  Where    stored, Haven Port                 │
│   Scout Ship          │  │  Hold     120 / 400 kg                       │
│     Haven Station     │  │  Lock     locks itself                       │
│   Buggy               │  │                                              │
│     outside, 340 m    │  │  [ TAKE OUT ]                                │
└───────────────────────┘  └──────────────────────────────────────────────┘
```

- **Anywhere:** the list, and for each vehicle its picture, name, description, where it
  is, how full its hold is and its lock. One that stands in the world here can be pinned
  on the map. The button is grey and says "At a kiosk".
- **At a kiosk** F opens the same tab. *At this port* is what is stored here or stands
  within the port. The button says TAKE OUT for a stored one and STORE for one that
  stands there. For the rest it is grey and says where the vehicle is.
- While one waits the button is LEAVE THE LINE, with the place in it.
- When a lift starts the tab closes, for the lift is the thing to see. A refusal stays in
  the tab, in plain words.
- **From the driver's seat**, on a pad with a lift, the line over the controls says
  "hold O to store it here, pad 02". The key is under Controls as *store your vehicle*.
- The tab says "You own no vehicle. A dock makes them." to who has none.

### The kiosk

A post with a screen by the pads. The screen is there to read: the name of the port, each
pad with what is happening on it ("02 • Kade's Lumen Scout coming up", "free"), and how
many wait. Its only prompt is F, within 3 m; from farther off it has an icon with the
name of the port.

### The lift

The same for ships and ground vehicles, 8 s each way:

| Second | Out | In, the other way round |
|---|---|---|
| 0 to 1.5 | horn, amber lamps, the rails come up, the two leaves sink and slide aside (until 2.4, always clear of the ship) | |
| 1.5 to 6.5 | the plate rises with the vehicle on it | |
| 6.5 to 8 | it locks, the lamps turn green-blue, the rails go down | |

The leaves are shut over an empty pad. Under a parked vehicle the plate is up and is the
floor. When it has driven or flown off, the plate goes down empty and the leaves shut
over it (*default*: after a second with nobody and nothing on the pad, in 1.8 s). That is
only seen: nobody is stopped by it, and each client does it by its own clock. A ship on the lift has its gear down, canopy shut and engines off.

## Rules

### Where it is stored

- "Stored" is what `towed` is today, out of the world with its hold untouched, and a
  **port** besides.
- A port has an id, a name, pads with a lift, and one or more kiosks. *Default:* its
  ground is what lies within 60 m of a kiosk.
- **Nothing stands at the port by itself any more** when its owner signs in. It is
  brought out at a kiosk. This replaces "Towed" in VEHICLES "Left lying about". What
  `SA_START` gives, on a test server, still stands there at the first sign-in. In a place
  without a main port, what has no port stands there as before.
- A dock still puts a new vehicle in front of itself. *Default:* it is not a hangar for
  now. A private one, a kiosk to build, can come later.

### Taking out

- The owner only, on foot within 3 m of a kiosk of the port it is stored at.
- It comes up on the nearest free pad. Free is: nothing on it, not a shuttle's. One with
  nobody on it goes first; from another whoever stands there is put beside it.
- **If none is free one waits in the port's line**, first come first served. One order
  for each player at a time. Walking more than 60 m from the kiosk, crossing or signing
  out loses the place.
- *Default:* if nobody has sat in it **2 minutes** after it came up, it goes down again.

### Storing

- The owner, at a kiosk, with the vehicle anywhere on the port's ground; or **from the
  driver's seat**, standing on a pad, by holding a key of its own that can be bound.
  The driver is put beside the pad first.
- Refused with somebody else in it, off its wheels or gear, or within 2 minutes of a
  break-in.
- On a pad it goes down by the lift. **Beside the pads** a port tug takes it, without an
  animation for now: it fades out.
- **By itself** (*default*): a vehicle with an owner that stands empty on a port's ground
  and that nobody sat in or opened for **10 minutes** is stored there, whoever is
  online. The owner is told. This is what empties a crowded port.
- Outside a port nothing changes: it stays, can be stolen, and after 7 days is stored at
  the main port of its place.
- Loaners, the public rover and the shuttles are nobody's and are never stored.

### While a lift moves

- Whoever stands in the opening when it starts is put beside it, at once. (Waiting for
  them, as planned first, would let one player hold up a port by standing still.)
- A vehicle that is put away is turned to the pad's middle and direction while the rails
  come up, so that it fits, however it was parked.
- For its 8 s the pad is a solid box as large as the opening and 2.5 m high, in both
  simulations. Nobody falls in, and nobody walks on air. **The ground itself stays solid
  and whole for the server**; the shaft is drawn only.
- The vehicle has its place on the pad from the first tick and cannot be boarded, opened
  or pushed until the lift has locked.
- Taking out is saved when the lift starts, storing when it is down. A crash in between
  leaves the vehicle standing on the pad or stored, never both and never neither.

## Ports and pads

| Port | Pads with a lift | |
|---|---|---|
| Haven Port | the 4 berths; no more for now (owner, 2026-12-25) | first |
| Stations (Haven Station, the three planets', the three over the contested planet) | the pads but the shuttle's (02): 4 | first |
| Capitals of Tidemark, Cinderbank and Ilex, outposts of the contested planet | the pads but the shuttle's: 3 | second |
| Breakwater, Kiln, Canopy on Haven | **1 new pad each**, with a kiosk (owner, 2026-12-25); not the shuttle's | second |

The pad of a base lies inside its walls or defences, as its shuttle's does, and looks like
the base: Breakwater's over the water. *Default:* clear of the shuttle's circle, with a way
to it on foot that never leaves the base, and a clear way up for a ship. The sides are the
owner's (2026-12-25), the exact places *defaults*, in the frame of the zone:

| Port | Pad 01 (x, z), height, yaw | Kiosk | Where |
|---|---|---|---|
| `haven.breakwater` | (63.94, -35.08), 2.4 m, 90 | (57.94, -31.68) | a deck of its own on the open-sea side of the shuttle's platform, so the waterway by the causeway stays free |
| `haven.kiln` | (11.061, -48.494), ground, 197.325 | (7.716, -40.746) | a yard beside the shuttle's, with the west rampart pushed out round it |
| `haven.canopy` | (49.78, 5.077), 2 m, 56.037 | (46.604, -0.68) | a round deck north-west of the landing, away from the waterfalls and beside the trail from Haven |

A station's loaner keeps one pad, so it has 3 for players at most times. Until a port has
its lifts, a vehicle left there follows the 7 days, as everywhere.

**How many are enough.** An estimate, to be measured: 8 s up, some 15 s to walk there and
climb in, 3 s to leave, 3 s for the empty plate to go back: about 30 s for each ship, 2 a
minute from each lift. Haven takes at most 64 players ([PLAYER-LIMITS](PLAYER-LIMITS.md)).
If all of them want a ship at once, as after a release, Haven Port's 4 lifts need about 8
minutes. That is accepted for now. More berths would need the port wall moved out, as the
field inside it is full; H6 says whether the line is a trouble in play.

## The record

Migration 019: `ALTER TABLE vehicle ADD COLUMN port TEXT`.

- The state stays `towed` and the position stays NULL. `port` says where; NULL is the main
  port of the place. **So a build from before it still reads the row**, and a release can
  be undone: the vehicle then stands at the port at the next sign-in, as it did.
- `port` is set with `towed` and cleared when it is brought out, in the same write.
  It means nothing in another state: a build from before it leaves it set.
- A port that is no longer in the data counts as the main port.
- `-` is what no port has: it is put down when its owner comes. Only `SA_START` writes it.

Ports are data, in `system.json`, because every host and client needs the names of all:
`ports` has those on the ground, `{"id","name","place","main","zone","pads","kiosks"}`, in the frame of
`zone` (the middle one without it), as the shuttles' lines are. A station is a port when it has
`kiosks`; its id and name are the port's, and its pads are all but the shuttle's. A spot is
`{"no","at":[x,z],"height","yaw"}`; `no` is the number painted on a pad, and names it on the wire.
`main` is where the vehicles of the place go that have no port of their own: Haven Port. Open space
has no port: what is towed there is stored at Haven Station. Clients get all of it in `defs`.

## Wire

Additions only; the protocol version stays.

| What | Change |
|---|---|
| `defs` | a list `ports` with the rows above |
| event `0x0018` `vehicles` | a row gains `port` when stored and `kg`, the weight in its hold |
| cmd `0x002A` `vehicle_fetch` | `{"vehicle"}`, the `id` of its row, or `{"vehicle":""}` to leave the line. Answer `{"pad"}`, or `{"position","of"}` in the line. Refused: `out_of_range`, `not_yours`, `not_here` (stored elsewhere), `in_world`, `busy` (another order of ours) |
| cmd `0x002B` `vehicle_store` | `{"vehicle"}`. Answer `{"pad"}`, or `{}` for the tug. Refused: `out_of_range`, `not_yours`, `not_here`, `occupied`, `moving`, `alarm`, `busy` (its pad's lift moves) |
| event `0x001E` `lift` | broadcast in the place, `entity_id` the vehicle, JSON `{"port","pad","dir":"out"\|"in","tick"}`; `pad` is its number, `tick` the server's when it began. It takes 160 ticks. Whoever arrives meanwhile gets it too |
| event `0x001F` `port` | JSON `{"port","line","position","vehicle","reason"}`. `line`, how many wait, to everybody in the place when it changes and to who joins; to who waits also `position`, from 1. To the owner of `vehicle`, `reason`: `idle` or `unused`, it was stored by itself; `left`, its order is over because they went away |

- The client draws the lift from `tick` on the clock it draws other bodies on. So everybody
  sees the same, and a lost event costs the picture and nothing else.
- An old client sees the vehicle appear on the pad and vanish from it, and gets its own
  back through a kiosk only: the prompt needs the new client.

## On the mesh

A stored vehicle belongs to the host of its place, as before, and only that host brings it
out or puts it away. The list shows the others with `place` and `port` and no more. The
line and the lifts are in the host's memory: a restart loses the line, and a vehicle
whose lift was moving is as "While a lift moves" says. `mesh_host.contract` does not change.

## Slices

One issue and one pull request each.

| # | What | Needs |
|---|---|---|
| H0 | **Why pilots got stuck** at a full port (#518): run its test again and look. If ships were in the ships' way, the numbers here hold; if the bots walked into them, it says so and the test changes | |
| H1 | the lift: model, movement, the opening in the ground, as a prototype to look at | |
| H2 | ports as data in `defs`, the kiosk's model, the column; no change to play | |
| H3 | the server's rules, the line, the lift's box in both simulations, harness `t71` | H2 |
| H4 | the client: the tab, the kiosk's screen, the lift where players see it, sounds, pictures of the ground vehicles | H1, H2 |
| H5 | the other ports: lifts at the capitals and outposts (open), a pad at each of Haven's three bases (built), with a picture of each place first | H3, H4 |
| H6 | the load test of #509 again with stored ships | H3 |

**H3 and H4 go live together.** With H3 alone a player finds no ship at the port and has no
way to ask for it.

## Acceptance

| # | Criterion |
|---|---|
| C282 | A vehicle stored with a full hold at a port is there after a restart, with every uid and quantity, and comes out only at that port's kiosk |
| C283 | Away from a kiosk, at another port, or for somebody else, party included, both are refused, and the tab shows where it is |
| C284 | A vehicle left empty on a port's ground is stored after 10 minutes, its owner told; one outside is not |
| C285 | With every pad taken, orders are served in turn; leaving loses the place and nobody else's |
| C286 | Nobody stands in or over the opening while the lift moves, and the prediction of who walks against it agrees with the server |
| C287 | Killed at any second of a lift, the server starts again with the vehicle in one place |
| C288 | One that nobody takes within 2 minutes goes down again, and the pad is free |
| C289 | Two clients see the same lift at the same moment, one that arrives in the middle of it too |
| C290 | A build from before reads a database with stored vehicles, and they stand at the port |
| C291 | With 470 owners' ships stored, 64 pilots who order at once at Haven Port are all off within 10 minutes, in the order they asked |

## Not in this

Delivery for a fee, a hangar at one's own base, paint and repair in the hangar, ships
larger than the opening (8.4 by 9.4 m), others looking at what is stored, walking into the
shaft.
