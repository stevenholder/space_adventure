# Player limits and queues

Contract for [#483](https://github.com/stevenholder/space_adventure/issues/483).
All of it is built. "Slices" says where. It builds on
[SERVER-MESH](SERVER-MESH.md) and exists only there: a single host has no limits
and no queues.

Decided by the owner on 2026-12-25: a cap on all players with a login queue in the
gateway; a cap per place with an arrival queue for ships; no second copies of a
planet. **Every number and every rule marked *default* is a default chosen, open to
review.**

## The limits

| Limit | Default | Counts |
|---|---|---|
| Game | 200 | every character in the world or in private training, those who lost their connection and still stand there included |
| Place: a planet | 96, of which 12 in reserve | characters in the place, and those on their way with a reservation. Private training does not count here |
| Place: `space`, its station included | 128, of which 32 in reserve | the same |

- The numbers come from the load test: see "What the nodes take". The line of the
  production site (1 Gbit/s up) is not what limits it: see "What a player costs".
- **A lower limit sends nobody away.** It only keeps others out until enough have
  left.

**The reserve** is room that ordinary logins and ships do not get:

| Who | May use |
|---|---|
| A login, or a ship to a planet | the place's cap without its reserve |
| Somebody who played in the last 5 minutes (*default*) and logs in again | the whole cap |
| The shuttle's passengers, who cannot wait at a border | the whole cap. If even that is taken they are put down where they boarded, as today ([SHUTTLE](SHUTTLE.md)) |
| Any ship that leaves a planet for `space` | the whole cap, so that a full planet can always empty and two full places do not block each other |
| Whoever stands in the world already and only lost the connection | always let in; they were never gone |
| Whoever goes from private training down to the surface | always let in, also over the cap; they are in the game already |
| An account in `SA_ALWAYS_ADMIT` | always let in, over both limits |

## Logging in

The gateway keeps **one line** for the whole game, in its memory.

1. A character that still stands in the world goes straight in, as today.
2. Everybody else joins the line. If there is room, they leave it at once and see
   nothing of it.
3. The line is served from the front. Somebody who waits only for a full *place*
   does not hold up those behind them who are going elsewhere.
4. The host has the last word on its place. It ends the stream with the private
   code `4412` when it has no room, before it takes the character. The gateway then
   leaves the player where they were in the line and asks that place again after
   1 s, for the first in the line who wants it and nobody else.
5. Waiting players hold no seat, belong to no host, and are not in the world.

**Order:** first those who played in the last 5 minutes, then everybody else, each in
the order they came. So a crash or a release does not cost anybody their turn. This
needs a time that only a host writes when it saves a character it is simulating
(`player.played_ms`, a new column). `updated_ms` will not do: changing one's looks on
the site sets it, and would be a way past the line.

**One place in the line per character.** A second connection of the same character
takes over the place, and the first is closed with `4001`. Whoever loses the
connection keeps their place for 60 s (*default*).

**The line holds 1,000** (*default*). Beyond it the gateway closes with `1013`.

**When the gateway restarts** the line is lost. Clients connect again by themselves
and form a new one, with recent players in front as above. A second gateway would
need the line in the database; until then there is one gateway, as in
[SERVER-MESH](SERVER-MESH.md) "In production".

**Idle players make room** (*default*). Only while somebody waits, and only if it
helps the first who waits (when they wait for a full place, that means somebody in
that place): who has sent no change of input (a look that moved by under 0.0001 is no change), no `fire` and no `cmd` for 15 minutes is
warned in the chat, and one minute later closed with `4002`. The one who has been idle longest goes
first, one for each who waits. Pilots and passengers in a moving vehicle are not idle.

## Arriving at a full place

The host of the place keeps a line of **ships**. It is separate from the login line,
and it goes first: whoever is flying there is playing already.

1. A ship asks for room as today, 10 s before the border. If there is none, the
   answer is `full` with its place in the line. It flies on in full control, and the
   border is a wall to it.
2. While it stays within 5 km of the border (*default*) the source asks again every
   5 s, wherever the ship is heading. That keeps its place. A ship that is not heard of for 15 s
   is out of the line, and so is one that flies farther away, lands, or changes its
   pilot.
3. When there is room for everybody aboard the first ship, the answer is a
   reservation. The source keeps it up for 60 s wherever the ship is heading, because
   it may be some way off. One that does not come in that time starts at the end again.
4. **Nobody overtakes.** A crew of four waits until there are four places, and the
   ships behind wait with it. Logins wait too while a ship does, but for those who may
   use the reserve of a planet; ships do not get that. The shuttle does not wait and
   uses the reserve, as "The limits" says. A crew that would not fit into the empty
   place is told `full` and gets no place in the line.

The line is keyed by the ship, not by the transfer, since each attempt is another
transfer. It is lost when the host restarts, and the ships are back in it within 5 s.

## Wire

A client asks for the queues with `queue=1` in the address, beside `mesh=1`:
`/ws?mesh=1&queue=1`. The gateway passes it on to the hosts. **A client that does not
ask** is closed with `1013` when it cannot log in, and is told `refused` / `full` at a
border, as today.

New message, server to client:

| Type | Name | Body |
|---|---|---|
| `0x0018` | `queue` | JSON `{"for","place","position","of","seconds"}` |

| Field | Meaning |
|---|---|
| `for` | `game`: the game is full. `place`: `place` is full, at login. `arrival`: `place` is full, for the ship we are in |
| `place` | ID of the place; absent for `game` |
| `position` | 1 is next. Counted among those who wait for the same thing. `0`, for a ship only: the waiting is over, or it left the line. At login `hello_ack` says so |
| `of` | how many wait for the same thing |
| `seconds` | expected wait, from how fast the line moved in the last 10 minutes. Absent when nothing can be said yet. With position 0, for a ship: its turn has come, and the room is kept for so long; absent, it left the line |

- **At login** it comes instead of `hello_ack`, at once and then at every change, but
  at most once a second and at least every 5 s. Then `hello_ack` follows on the same
  socket and everything goes on as ever. Until then the client sends only `ping`,
  which is answered; anything else is dropped.
- **For a ship** it comes beside the ordinary frames, from the host the ship is in,
  to everybody aboard who asked with `queue=1`, at every answer: about every 5 s.
  `transfer` `refused` with the reason `full` is sent once before it, as today. When the turn comes, `queue` with position 0 is followed by
  `approach`.

New close codes:

| Code | Meaning | Client |
|---|---|---|
| `1013` | no room and no way to wait: the line is full, the client did not ask for it, or no host has the place | says so, and tries again after 10 s |
| `4002` | sent away for being idle while others wait | back to the character select, says why, does not reconnect by itself |

Between gateway and host: close code `4412`, no room in this place. Between hosts, the
answer to `reserve` gains `position`, `of` and `seconds` beside the reason `full`, and
the call says which ship it is and whether it is the shuttle. Both only add, so `mesh_host.contract` stays 3.

## What the player sees

- **Waiting to log in:** a screen of its own with the character, "Haven is full" or
  "The game is full", the place in the line, the expected wait if there is one, and
  a button back to the character select. Leaving gives up the place.
- **Waiting at a border:** one line in the flight display, "Haven is full. You are
  3rd in line, stay near.", with the expected wait if there is one. When the turn
  comes: "Haven is ready. Fly on within 48 s."

## Settings

`SA_LIMITS_FILE` names a JSON file that the gateway and every host read again every
10 s, so a limit changes without a restart. In production it is a ConfigMap.

```json
{"players": 200, "line": 1000, "idle_minutes": 15, "places": {"haven": {"cap": 96, "reserve": 12}, "space": {"cap": 128, "reserve": 32}}}
```

- What the file does not name has its default from above. A place without an entry has
  `SA_MESH_CAPACITY` as its cap if that is set. A cap without a reserve beside it has
  the usual one: an eighth, and in `space` a quarter.
- A file that cannot be read or makes no sense (a reserve not below its cap, a cap or
  a line below 1, a name it does not know) changes nothing: the last good values stay, and it is logged and counted.
- `SA_ALWAYS_ADMIT`: account IDs with commas between them, for the gateway, from a secret.
- `"idle_minutes": 0` sends nobody away for being idle.
- `"players": 0` lets nobody new in: to empty the game before maintenance. A reserve
  may be 0 as well.

## What to watch

| Metric | Of | Says |
|---|---|---|
| `space_adventure_players` | gateway | players in the game, by place |
| `space_adventure_limit` | gateway, host | the limit in force, by place |
| `space_adventure_line{for}` | gateway, host | how many wait, by what for: `game`, or a place at login; `arrival`: ships, at the host of the place |
| `space_adventure_line_wait_seconds` | gateway, host | how long those let in had waited |
| `space_adventure_line_ends_total` | gateway, host | by `how`: `in`, `gave_up`, `lost`, `turned_away`, `error`. Who got in without waiting is not counted |
| `space_adventure_idle_kicks_total` | gateway | sent away for being idle |
| `space_adventure_sent_bytes_total` | gateway | bytes to clients |
| `space_adventure_limits_file_errors_total` | gateway, host | the file was not usable |

Alerts: a place or the game over 90 % of its cap for 10 minutes; a wait over 10 minutes; a
tick over 40 ms at p99; any error with the file.

## Failures

These add to the matrix in [SERVER-MESH](SERVER-MESH.md) and each becomes a test.

| # | What happens | Then |
|---|---|---|
| L1 | Two are let in for the last seat of a place | the host counts under its lock; the second stays first in the line |
| L2 | The gateway restarts with people waiting and playing | whoever stands in the world goes straight in; the others form a new line, recent players first |
| L3 | A host dies while its place is full | its players come back into the place through the reserve and in front of the line; no more than the cap get in |
| L4 | A character is deleted while it waits | closed with `1008` when its turn comes; the next one is let in |
| L5 | A ship's turn comes and it does not enter | after 60 s it is out, and the next has its turn |
| L6 | The destination restarts while ships wait | `unavailable`, then a new line within 5 s of its return |
| L7 | Haven and `space` are both full | ships still leave Haven, by the reserve of `space` |
| L8 | A thousand clients connect at once | the line forms, the players already in notice nothing; the limits per address of the gate still hold |
| L9 | The limits file is broken | the last good limits stay |

## What a player costs

Measured on 2026-12-25 on Haven, one server on a desktop (i9-13900HX, Windows), 14 s
each, by two clients that stand side by side: one with the whole snapshot every tick,
one with only what changed (#486, [PROTOCOL](PROTOCOL.md) "Snapshots that carry only
what changed"), as the game asks for. Bots as in `server/cmd/meshload`.

| | Alone | 40 others, walking about | 40 others, fighting |
|---|---|---|---|
| Whole snapshots | 93 KiB/s | 135 KiB/s | 141 KiB/s |
| **Only what changed** | **8 KiB/s** | **12 KiB/s** | **28 KiB/s** |
| Entities in the world | 88 | 128 | 129 |

So a player costs 0.1 Mbit/s with 40 others walking about and 0.23 Mbit/s in a fight,
where it was 1.1; 150 players cost 15 to 35 Mbit/s, where it was 170. This still
grows with the square of the players in a place, because everybody is told about
everybody.

Two more ways were worked out on recordings and left alone: compressing the stream
(30 KiB/s walking, and processor time for every client, where a snapshot is made once
for all), and telling a client less often about what is over 150 m away (a tenth to a
third less; most of what moves is near). The second one matters once a place holds
several crowds.

## What the nodes take

Measured on 2026-12-25 with `RUN=limits test/mesh-cluster.sh` on the production nodes
(i5-4590T, 4 cores) while nobody played, in a namespace of its own that was deleted
afterwards: Haven's and `space`'s host on one node; gateway, database and players on
another. 25 s each, everybody within a few metres of each other, which is the worst case.
The ships of each crowd stayed for the next one. A tick has 50 ms.

| At Haven | Tick, mean | 99 % | Missed ticks | Processor, host | Round trip, 95 % | To each |
|---|---|---|---|---|---|---|
| 64 fighting | 7.7 ms | 27 ms | 0 | 0.6 cores | 3 ms | 42 KiB/s |
| 96 fighting | 11 ms | 16 ms | 0 | 0.9 | 6 ms | 60 KiB/s |
| **128 fighting** | 16 ms | 32 ms | 0 | 1.4 | 14 ms | 78 KiB/s |
| 160 fighting | 21 ms | 51 ms | 0 | 1.9 | 28 ms | 92 KiB/s |
| 200 fighting | 32 ms | 114 ms | 0.2 % | 2.3 | 109 ms | 113 KiB/s |
| 64 walking about, 290 ships parked | 10 ms | 31 ms | 0 | 0.4 | 1 ms | 35 KiB/s |
| 64 fighting, 1,000 in the login line | 9 ms | 16 ms | 0 | 0.6 | 4 ms | 44 KiB/s |

- **So 96 for a planet:** three quarters of what still ran without strain, for the busier
  places, and for a node that carries two of them.
- **200 for the game:** the most that one gateway has carried. It did so with all of them
  in one place, and the caps keep them apart, which costs it less.
- **`space` stays at 128.** It is cheaper: with up to about 70 pilots on their way between it
  and Haven it took 0.8 ms a tick (99 %: 3.9), Haven 3.3 (8.3). 1,075 ships crossed, none
  was lost, and the player was held for 44 ms (99 %).
- **A thousand at the door** (L8): all of them had their first answer within 1.6 s and
  kept waiting, and those who played noticed nothing.
- **Parked ships were the real limit.** Before #512, 64 players walking about among 290
  parked ships took 75 ms a tick, and a third of the ticks never ran.
- Not measured: how a player's own computer draws 96 others, mining and building at that
  number, more than one full place at once, and longer than 25 s.
- Seen on the way: with some 470 ships at Haven the pilots of the test hardly found their
  way off the port. That many need as many owners within a week (#518).

## Slices

| # | Slice | Where |
|---|---|---|
| 1 | This contract | `docs/` |
| 2 | Logins count against a place's cap; the settings; metrics, dashboard and alerts | `server/internal/server/`, `server/internal/gateway/`, `deploy/observability/` |
| 3 | The game's cap, the login line, the waiting screen, idle players | gateway, `server/internal/store/`, client, harness |
| 4 | The arrival line | `server/internal/server/arrive.go`, `travel.go`, client, harness |
| 5 | The account site is a process of its own ([SERVER-MESH](SERVER-MESH.md) "The account site"). Signing in cost Haven's processor and memory | `server/internal/web/`, `deploy/` |
| 6 | Load test in a namespace of its own on production nodes; then the real numbers | `server/cmd/meshload/`, `deploy/` |

Slice 2 alone would close the door to a full Haven without a way to wait, so 2 and 3
are released together. Slices 2, 5 and 6 change what production runs: the owner
approves the release.
