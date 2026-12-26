# Server mesh: contracts for the first crossing

Status: **agreed; M1, M2 and, of M3, the gateway and the crossing of one pilot built** ([#253](https://github.com/stevenholder/space_adventure/issues/253)).
The parts marked **frozen on merge** are shared
interfaces: once this document is on `main`, changing one takes a pull request
that names every slice it affects. The rest may change as slices land.

Production runs it since the release that carries
[#455](https://github.com/stevenholder/space_adventure/issues/455) ("In production"
below). A server without `SA_MESH=1` is a single host for one world, as on `make up`
and in the harness.

## What the first crossing proves

Two Godot clients leave the same Haven landing area, fly out through a space
sector and dock at a station, with no loading screen and no stop on the way.
One returns while the other stays in space. Each
character, ship, cargo hold, party and equipment is the original one
throughout, a reconnect finds it where it is, and at every moment exactly one
process may change it.

## Decisions

| # | Decision | Why | Not taken |
|---|---|---|---|
| D1 | A character has one durable owner, recorded **on its own `player` row** as a host and an epoch. Every write names the epoch and fails if it moved | One row to lock, so the check and the write cannot come apart. An owner table beside the row would need both locked in every save | A separate owner table; Kubernetes leases (they cannot fence a database write) |
| D2 | A place is leased by one host, by the database's clock. Every durable write checks that lease and locks it | Placed buildings, machines and nodes belong to the place, not to a character | Leader election per pod |
| D3 | Postgres is the coordinator. No Redis, no event bus | A crossing is rare and already needs a database transaction | Added only when a measurement asks for it |
| D4 | A player's connection stays on one public `/ws`. A gateway relays frames to the host that owns the character | The client never learns host addresses, and a crossing needs no reconnect | Sending clients a new address |
| D5 | Travel is seamless: the pilot flies across a border in empty space and nothing on screen stops. Underneath, ownership still moves at one instant | Owner's decision (Q1). The slow work is done ahead, while the ship approaches. The switch itself lasts a few ticks and the client flies on through it | A loading screen or a prompt; one ship simulated by two hosts |
| D6 | Movement, hits, projectiles and nearby players stay inside one 20 Hz process. No database call in a tick | As today | Distributed physics |
| D7 | The gateway is stateless. It asks the database who owns a character and never decides it | A lost gateway loses connections, never ownership | Sticky state in the gateway |

D4 depends on the relay's cost; see "Baseline".

## Places (frozen on merge)

| Place ID | Kind | Rules |
|---|---|---|
| `haven` | surface | Safe from PvP and contested death drops. Open to everyone, no allegiance needed |
| `tidemark`, `cinderbank`, `ilex` | surface | Homes of the Compact, the League and the Assembly. Protected |
| `conflict` | surface | Open PvP. Entering shows the place's name, as everywhere. No warning, no confirmation |
| `space` | space | The shared region between planets. Later split into lanes (`space.<name>`) when a measurement justifies it |
| `space.haven-station` | station | Orbital station over Haven Port. No place of its own: it is in `haven` and that host simulates it. The id is from when it was in `space` |

- IDs are lower case, stable and stored. Display names are separate and may
  change.
- **Closed places** (#341). A place with `"closed": "closed"` in `system.json` has a
  position and a border and nothing else. The sun is in it too, as `sun` with
  `"closed": "hot"`: a body to fly up to, never a place anyone is in. No host
  has a closed place (one told to refuses to start), nobody is told about ships
  near it, and a ship that reaches its border stops at the wall with `refused`.
  To open a planet, remove `closed`, give it `leave`, and start its host. The four
  planets beside Haven are open since 2026-12-25: [WORLDS](WORLDS.md). While one has no
  host, a ship at its border is refused with `unavailable`.
- Private orbital training is not a place in the mesh. It stays a room of the
  host that accepted the connection ([ORBITAL-SESSIONS](ORBITAL-SESSIONS.md)).
- `home`, the 150 m planet from before Haven, is gone (#357). No server can load
  it. A database may still hold rows that name it: see
  [A database from the old planet](HAVEN.md#a-database-from-the-old-planet).
- The place ID is the value of today's `planet` column on `player` and
  `structure`. No second name for the same thing is added.
- A **sector** is the set of places one process simulates: first `haven`, and
  `space`. It is configuration, not stored: the lease is per
  place, so moving a place to another host later changes no data. An
  **instance** is one copy of a place. Shared places have instance `0` only: a
  second pod with the same key must fail to get the lease, never open a second
  copy of the planet.

### Distance and borders

One coordinate system covers the whole system. Each place has a fixed **origin**
in it (metres, 64-bit) and simulates in its own local coordinates, so the
position on the wire stays small and exact. A place's coordinates are fixed to its
ground. A planet with a `day` turns, and changing place is then a rotation and a
shift ([SOLAR-SYSTEM](SOLAR-SYSTEM.md) "A border that turns"); without one it is a
shift by the difference of two origins.

`server/data/system.json` holds the origins, radii and borders,
and reaches the client in `defs`. The client draws every planet at its true
position from it, so the destination is visible from the start and grows as the
ship nears. The distances are **defaults, open to review**:

| | Default | At 40 m/s, 80 m/s with boost |
|---|---|---|
| Haven surface to its station | 1 km | 25 s, 13 s |
| Haven to a home world | 150 km | 63 min, 31 min |
| Haven to `conflict` | 250 km | 104 min, 52 min |
| Haven to the sun | 300 km | 2 h, 1 h |
| Border, leaving Haven | 2,850 m from its centre | |
| Border, approaching Haven | 2,750 m from its centre | |

- These are ten times the first defaults (owner, 2026-12-24): at 15 km a planet
  looked like a moon. A trip shall take 2 to 5 minutes, by the cruise drive
  ([#342](https://github.com/stevenholder/space_adventure/issues/342), contract
  below).
- The three home worlds stand on a ring around the line from Haven to
  `conflict`, so each is 150 km from Haven and 158 km from the fight. The sun is
  where Haven's daylight comes from. `TestSystemLayout` holds all of it.
- The two borders differ, so a ship on the line does not cross back and forth.
  It also cannot cross again within 5 s.
- Only ships cross. Nobody can reach a border on foot.
- **Neighbours stay visible across a border.** Each host sends the other the
  ships within 600 m of the border, and shows the ones it receives as ordinary
  entities that only move: they cannot be hit, boarded or saved. When such a
  ship crosses, the new host keeps the entity ID it already had there, so
  people watching see one ship fly on. Shots do not cross a border.

### Cruise and the borders (#342)

The rule is in [GDD](GDD.md) "Cruise drive", its bits in
[PROTOCOL](PROTOCOL.md). What it means here:

- **Cruise exists only in `space`, and never at a border.** A zone ends 1,250 m
  outside `enter`, so a ship has at least 14 s of normal flight before any
  border it can cross. The 10 s reservation, the 600 m of the neighbour feed and
  the 100 m to a wall all lie inside zones. A crossing, its snapshot and
  `transfer` do not change, and none of them carries a charge.
- **A new place gets its zone from `system.json`.** Moving a border moves it too.
  `TestCruiseZones` and `TestCruiseTrips` check that a zone covers all of the
  above, that zones do not overlap, and that every trip takes 2 to 5 minutes.
- **A reservation counts normal flight only.** The 10 s ahead are reckoned with at
  most 80 m/s, so a ship that cruises at a world does not ask for it, or hear that
  it is closed, 20 km out.
- **One tick is 100 m.** When a tick finds no new input, the server repeats the
  last one, and the pilot's client is then 100 m behind. That correction is
  applied whole, in one frame, to the ship, everyone aboard and the camera
  together. Nothing in view is near enough to show it. The ship must not be
  seen to jump against its own cockpit.
- **Positions stay `f32` on the wire.** 150 km out they step by 1.6 cm, 300 km
  out by 3.1 cm. That is fine for where a ship is and too coarse to draw a cockpit
  with. So the client draws around a **moving origin** (built, `Frame.Origin`): it keeps
  positions in 64 bit, as its simulation does, and subtracts the origin before
  anything reaches Godot. Those aboard are placed from the seat in the ship,
  not from the difference of two far positions. Within 8 km of the middle of a
  place the origin is zero, so nothing changes on a planet or at Haven's station;
  farther out it follows whenever we are 2 km from it, all that is drawn at once.
- A home world that gets its own host gets its own origin at its centre, and
  `transfer` then carries a real `offset`. That belongs to opening a planet, not
  to cruise; the moving origin is the part of it that is needed first.

## Who owns what (frozen on merge)

> Changed by [VEHICLES](VEHICLES.md) "On the mesh" (#309), which also amends "The
> fence", "A crossing" and "Retiring": a vehicle and its hold belong to the host
> of their place. What is still missing of it is #337.

```mermaid
flowchart TB
  C1[Godot client A] & C2[Godot client B] -- "/ws, public" --> G[Gateway<br/>relays frames, owns nothing]
  G -- private stream --> H[Host: sector haven/0]
  G -- private stream --> S[Host: sector space/0<br/>and its station]
  H & S -- "lease, fenced saves,<br/>transfer commit" --> P[(Postgres)]
  G -- "who owns this character?" --> P
  P --- R1["player row: owner_host, owner_epoch<br/>bag, equipment, skills, bank"]
  P --- R2["mesh_place: host, epoch (lease: mesh_host)<br/>placed buildings, chests, machines,<br/>vehicles and their holds"]
```

| State | Owner | Moves in a crossing |
|---|---|---|
| Bag, equipment, credits, skills, missions, looks | the character's host | yes |
| Bank (`bank:` rows) | the character's host | yes |
| Ship flown, whoever owns it | the place's host | yes, its row in the same commit: position, velocity, health, hold |
| Every other vehicle and its hold | the place's host, whether its owner is there or not | no: it stays where it is |
| Placed buildings, chests, machines, dock sites | the place's host | no |
| Loot on the ground, NPCs, nodes, public vehicles and their holds | the place's host, in memory | no |
| Party | its own durable record; any member's host may change it | membership stays |
| Training checkpoint | its own revision, as today | never crosses, nor does training ammunition |
| Health, magazine and reserve, cooldowns, wear and XP not yet saved | the character's host, in memory | yes, in the snapshot |
| Buyback list, invites, live channels | the connection | no; a channel is cancelled and refunded first |

Consequences for the code as it stands (each one is M1 work):

- **Every host loads every bank, hold and building at boot** and later writes
  whole rows from memory. Two processes on one database already lose items this
  way (#257). A host must load only its places' buildings, and a character's
  bank and holds when it takes the character.
- **The bag and the container are saved separately**, up to 30 s apart, so a
  crash can duplicate or lose what moved between them (#258). A fenced save
  writes the character's row, bank and holds in one transaction. A move
  between a bag and a placed chest is one transaction under both fences.
- **A save that timed out can still land later** (#235). The save revision
  below refuses it.
- **A machine pays XP into other characters' rows.** The machine's host may
  not own them. Such payments go to `mesh_inbox`, and the character's owner
  collects them inside its own fenced save.
- **Deleting and editing a character call the game in the same process**
  (`Kick`, `Retag`). They must instead raise the epoch in the database, which
  stops every later save wherever the character is.
- **The character token is a credential**, yet it is also the owner key of
  rows and appears in logs (#259). The mesh uses a new public `character_id`
  in tables, streams, metrics and logs. The token is read once, by the
  gateway, and goes no further than the host's own database access.
- **A join always places the player at the pad.** There is no saved safe
  location to return to yet. `safe_place` below adds one.
- **A lost connection removes the character at once**, and drops them from the
  party. The mesh keeps both for a while ("Connections" below).

## Durable records (frozen on merge)

One migration, number `012` or the next free one. Column types follow the
portable rules of [ARCHITECTURE](ARCHITECTURE.md) "Persistence": times are Unix
milliseconds in `BIGINT`, JSON is `TEXT`. SQLite gets the same tables, so the
single host and its tests keep working there.

**Mesh hosts need Postgres.** The locks below have no equivalent in SQLite, which
one process owns anyway. The queries that use them live in
`server/internal/mesh/` and nowhere else, and `SA_MESH=1` with a SQLite database
is refused at start. `server/internal/store/` stays portable.

```sql
ALTER TABLE player ADD COLUMN character_id TEXT       -- random, not secret
  NOT NULL DEFAULT gen_random_uuid()::text;           -- fills every existing row
CREATE UNIQUE INDEX player_character_id ON player (character_id);
ALTER TABLE player ADD COLUMN instance     INTEGER NOT NULL DEFAULT 0; -- with planet: where it is
ALTER TABLE player ADD COLUMN owner_host   TEXT;      -- NULL: nobody is playing it
ALTER TABLE player ADD COLUMN owner_epoch  BIGINT NOT NULL DEFAULT 0;
ALTER TABLE player ADD COLUMN save_rev     BIGINT NOT NULL DEFAULT 0;
ALTER TABLE player ADD COLUMN safe_place   TEXT;      -- JSON {place, pos, quat}
ALTER TABLE player ADD COLUMN arrival_id   TEXT;      -- committed transfer not yet saved by its new owner

ALTER TABLE structure ADD COLUMN instance  INTEGER NOT NULL DEFAULT 0; -- with planet: where it stands
CREATE INDEX structure_place ON structure (planet, instance);

CREATE TABLE mesh_host (                              -- one row per process start
  host_uid TEXT PRIMARY KEY, addr TEXT NOT NULL,
  build TEXT NOT NULL, contract INTEGER NOT NULL, data_hash TEXT NOT NULL,
  state TEXT NOT NULL,                                -- starting, ready, draining
  capacity INTEGER NOT NULL, lease_until_ms BIGINT NOT NULL);

CREATE TABLE mesh_place (                             -- who simulates a place
  place TEXT, instance INTEGER, host_uid TEXT, epoch BIGINT NOT NULL,
  PRIMARY KEY (place, instance));

CREATE TABLE mesh_transfer (
  id TEXT PRIMARY KEY, state TEXT NOT NULL,           -- reserved, committed, aborted
  src_host TEXT NOT NULL, src_place TEXT NOT NULL, src_instance INTEGER NOT NULL, src_epoch BIGINT NOT NULL,
  dst_host TEXT NOT NULL, dst_place TEXT NOT NULL, dst_instance INTEGER NOT NULL, dst_epoch BIGINT NOT NULL,
  members TEXT NOT NULL,                              -- [{character_id, epoch}]
  vehicle_id TEXT,                                    -- what they sit in; NULL: a loaner (migration 015)
  snapshot TEXT, snapshot_version INTEGER, src_tick BIGINT,  -- written by the commit
  expires_ms BIGINT NOT NULL, committed_ms BIGINT);

CREATE TABLE mesh_party (party_id TEXT, character_id TEXT UNIQUE, joined_ms BIGINT NOT NULL,
  PRIMARY KEY (party_id, character_id));
CREATE TABLE mesh_inbox (id TEXT PRIMARY KEY, character_id TEXT NOT NULL, grant_json TEXT NOT NULL,
  collected_ms BIGINT);                               -- kept an hour, so a grant sent twice is paid once
```

SQLite cannot add a NOT NULL column with a random default, so its version of
the migration rebuilds `player` with `DEFAULT (lower(hex(randomblob(16))))`.
On both engines a build from before the migration can still insert a player. The
default is for that and for the existing rows; new code makes the ID in Go.

### Leases

Database time only. Below, `db_now` stands for
`(extract(epoch FROM clock_timestamp()) * 1000)::bigint`. (`now()` is the start of
the transaction, which is wrong after waiting for a lock.)

**Lock first, then check the time in a statement of its own.** Postgres tests a
`WHERE` before it waits for a row lock, and again afterwards only if the row
changed. A single `… WHERE lease_until_ms > db_now FOR SHARE`, or the same in an
`UPDATE`, can therefore pass on a lease that ended while it waited (reproduced
on Postgres 17 for both). This holds for every time in these tables, a
transfer's `expires_ms` included.

- A host lease lasts 15 s and is renewed every 5 s. **An expired lease cannot be
  renewed**: the renewal locks its row (`FOR NO KEY UPDATE`), then updates it
  `WHERE lease_until_ms > db_now`, in one transaction. With zero rows the process
  must register again under a new `host_uid`. So once expired means expired for
  good, and nothing depends on whether somebody has taken over yet.
- A host that has not completed a renewal for 10 s, counted on its own monotonic
  clock from *before* it sent the last good one, stops accepting commands and
  stepping characters. This only saves players from playing on for nothing. The
  protection is in the writes.

A database outage longer than 10 s therefore pauses a mesh host. Today's single
host plays on through an outage; with the switch off it still does.

### The fence

Every durable write by a mesh host, for a character or a building, is one
transaction in this order. It rolls back unless every statement finds its row:

```sql
SELECT 1 FROM mesh_host WHERE host_uid = $host FOR SHARE;    -- 1. nobody takes over while I write
SELECT 1 FROM mesh_place                                     -- 2. the place is still mine, same generation
 WHERE place = $place AND instance = $inst AND host_uid = $host AND epoch = $place_epoch FOR SHARE;
UPDATE player SET save_rev = $rev                            -- 3. the character is still mine
 WHERE character_id = $id AND owner_host = $host AND owner_epoch = $epoch
   AND planet = $place AND instance = $inst AND save_rev < $rev;
-- the write itself: the rest of the row, bank, holds, buildings
SELECT 1 FROM mesh_host                                      -- 4. last, with every lock held: my lease is live
 WHERE host_uid = $host AND lease_until_ms > db_now;
```

A write that touches only buildings leaves out statement 3.

- A write that arrives after the lease ended is refused by statement 4,
  **whether or not anyone has taken the character since**, and however long it
  waited for a lock.
- A write holds the host's row from statement 1 to its end. A takeover needs that
  row `FOR UPDATE`, so it waits, and then reads what was saved.
- The host numbers its saves, so a late duplicate of an old save is refused too.
  Every try takes a new number: one whose answer was lost may have been written.
- A save **never inserts** the player row, so it cannot bring back a deleted
  character.
- Locks are always taken in this order: host rows by `host_uid`, place rows by
  key, the transfer, player rows by `character_id`, structure rows by `id`.
- Mesh connections set `idle_in_transaction_session_timeout` and
  `statement_timeout` to 3 s, so a host that stops inside a transaction cannot
  hold up its own takeover.

### Taking over

- **A place:** lock the old host's row `FOR UPDATE`, then check
  `lease_until_ms <= db_now`, then set `host_uid` and `epoch + 1`. A
  place released by a clean shutdown has `host_uid` NULL and needs no wait.
- **A character** (a join, or a recovery): only the host that holds the
  character's place may take it, with statements 1, 2 and 4 for itself. It sets
  `owner_host` and `owner_epoch + 1` where `owner_host` is NULL, or where that
  host's lease has ended, checked as for a place. If the owner is live, nothing
  is taken: see "Connections".
- The final save on leaving clears `owner_host`.

A character's epoch only rises: on taking it, committing a transfer, deleting or
editing it from the site, and recovering it from a dead host. An edit also clears
`owner_host` and `arrival_id`, so the player can log in again at once.

The answer to any of these can be lost after the database did the work. A host
that finds itself as the owner of a place or character it does not know it has
takes it again, with the next epoch.

### Where a building belongs

`structure.planet` and `structure.instance` are the durable key. Existing rows
already have `planet = 'home'` (migration 009) and get `instance = 0`, which is
the whole backfill.

- A host reads buildings only with
  `WHERE planet = $place AND instance = $inst`, for the places it holds, leaving
  out `bank:` rows. Those belong to a character, whatever their `planet` says, and
  are read by owner when the host takes the character. It reads the vehicles of
  its places the same way.
- `id` stays the primary key of the whole table, so the build before the
  migration still works. An upsert that meets an existing ID changes it only
  `WHERE structure.planet = $place AND structure.instance = $inst`; zero rows is
  an error, and the host tries a new ID. A delete carries the same condition.
  A host of `haven` can therefore neither load, overwrite nor delete a `home`
  building, even with the same ID in hand.
- New IDs come from the system's random source. Today's use the world's seeded
  generator, which two hosts can share.

## A crossing (frozen on merge)

```mermaid
stateDiagram-v2
  [*] --> reserved: while the ship approaches the border
  reserved --> committed: at the border, one transaction moves ownership
  reserved --> aborted: turned away, refused, failed or expired
  committed --> [*]: the new owner's first save
  aborted --> [*]
```

**While flying toward the border**, nothing the player can notice:

1. **Reserve**, when the ship is within 10 s of the border at its present speed.
   The source checks the route and that nobody aboard is downed. It asks the
   destination for a slot for everyone aboard, and writes the `reserved` row
   with both places' epochs. The reservation lasts 10 s and is renewed while the
   ship keeps coming. Turning away cancels it.
2. **Load ahead.** The destination sends its ground, colliders and props through
   the gateway, and the client builds them in the background.

**At the border**, a freeze of a few ticks. Target: 150 ms at p95, 500 ms at p99.

3. **Freeze** at tick T. Live channels are cancelled under today's rules (inputs
   refunded), projectiles already fired finish without the traveller, pending
   XP, wear and refunds are applied. The source stops stepping the group, and
   sends its snapshot to the destination. From here the source writes nothing
   for these characters except an abort.
4. **Prepare.** The destination checks the snapshot's version, the data hash,
   every item uid and that it still has room. The copy is inert: not stepped,
   not visible, paid nothing, saved nowhere.
5. **Commit**, by the destination, in one transaction that locks all
   the rows first, in the order above, and then checks:
   - **both** hosts' leases are live;
   - `src_place` and `dst_place` are still held by those hosts **at the epochs
     in the transfer row**;
   - the transfer is `reserved` and has not expired;
   - every member still has the source as owner, at the expected epoch.

   Then the transfer becomes `committed` with the snapshot, and every member's
   row takes its saved part, the new place, the destination as owner,
   `epoch + 1`, and `arrival_id` = this transfer. Any check failing rolls back
   all of it.
6. **Activate.** The destination steps the group from the snapshot and applies
   the inputs that waited, one per tick, up to 20 of them at once, so the ship is
   where the pilot has already flown it. The source drops its copy without
   saving.

**If the destination is full or absent**, the source sends `refused` with the
reason as soon as it knows, normally before the border. The ship stays in the
source's world with full control. It cannot go more than 100 m past the border:
there it slides along instead. The source asks again every 5 s while the ship is
there.

**Aborting** sets `aborted` where the state is `reserved`. Abort and commit
compete for the same row, so exactly one wins. The source steps the group again
only after its abort has succeeded; if it cannot tell, it reads the row. If the
freeze has lasted 2 s, the source aborts. An ID is never reused: another attempt
is another transfer.

If the source loses its own lease while frozen, it cannot abort and does not
need to: neither its writes nor a commit naming it can succeed any more. The
characters wait for the next host of that place.

**After commit there is no way back.** A lost reply, a closed socket or a dead
source changes nothing: whoever asks reads `committed` and goes to the
destination. A repeated `reserve` or `prepare` returns the first answer, a
repeated `commit` finds `committed` and succeeds.

**Snapshot, version 2:** the character's full row without the token, with its
bank; beside the crew the vehicle's id, kind, owner, hold and `rev`; body position, velocity and facing; health; magazine, reserve and
cooldowns left; the ship's position, velocity, rotation, health and seats; the
party ID; the last applied input number; the source's tick. Positions are
already in the destination's coordinates. An unknown version is refused, never
guessed. Faction and standing are columns of the row and travel with it, without a new
version; what is earned after the freeze follows as a grant (`standing` beside `xp`).

### If the new owner dies before its first save

`mesh_transfer.snapshot` is the durable record of everything the player row
cannot hold: the ship, seats, health, cooldowns, velocity and arrival position.

- It applies to a character exactly while `player.arrival_id` names it. The
  commit sets `arrival_id` in the statement that raises the epoch, so the two
  cannot disagree. A later epoch from a recovery keeps `arrival_id`.
- **Recovery:** the next host to hold the place finds every character whose
  owner is dead and whose `arrival_id` is that transfer. It takes them in one
  transaction, and rebuilds the ship, seats and state from the snapshot, without
  the inputs that waited. A member deleted meanwhile is left out.
- **Retiring:** right after activating, the new owner makes one fenced save of
  the whole group, which sets `safe_place` and clears `arrival_id`. From then on
  a crash restores the last saved state at `safe_place`, as for anybody else. A
  transfer row may be deleted once no player row names it, and not before.

## Wire (frozen on merge)

**Client.** No change unless the client asks for it with `/ws?mesh=1`. A client
that did not ask cannot cross: its ship slides along the border. Three message
types are reserved:

| Type | Name | Dir | Body |
|---|---|---|---|
| `0x0015` | `transfer` | S→C | JSON `{"id","phase","place","offset":[x,y,z],"turn":[x,y,z,w],"spin":[x,y,z],"ids":{old:new},"reason"}`, each field only where named below |
| `0x0016` | `transfer_ready` | C→S | JSON `{"id"}` |
| `0x0017` | `place_data` | S→C | `u16 type` \| the payload of that message (`terrain`, `colliders` or `props`), for the place in the latest `approach` |

There is no departure command. Flying is the command.

| `phase` | Meaning | The client |
|---|---|---|
| `approach` | `place` is reserved; its `place_data` follows | builds it in the background, out of sight or in the distance |
| `cancel` | the ship turned away | drops what it built |
| `hold` | the source has frozen the ship | shows nothing. It keeps predicting and sending `input`, keeps the inputs not yet acknowledged, and sends no `fire` or `cmd` |
| `arrive` | the destination owns it | turns its world by `turn` and shifts it by `offset` (`turn` and `spin` only where a planet turns: [SOLAR-SYSTEM](SOLAR-SYSTEM.md)), renames the entities in `ids` (everyone and everything that travelled, and mirrored neighbours), drops every other old entity, puts up the built place, shows the place's name, sends `transfer_ready` |
| `refused` | nothing moved | goes on; shows `reason`: `full`, `unavailable`, `downed`, `owner` (the ship's owner is not aboard), `closed` (a planet nobody has built yet), `hot` (the sun) |

- `arrive` is followed on the **same socket** by the normal join frames without
  `hello_ack`, `terrain`, `colliders`, `props` and `defs`. In `space` no `terrain`
  is ever sent.
- **Input numbers run on.** They never restart in a crossing. The snapshot
  carries the last applied number, so `ack_seq` means the same on both sides, and
  the client corrects its prediction as in any other tick.

### The gate

The gateway holds the gate for each connection. No answer from the client is
needed for the player to move, in any outcome.

| | `input` | `fire`, `cmd`, `board`, `disembark` |
|---|---|---|
| Closes | when the gateway passes on `hold` | the same moment |
| Meanwhile | kept in order, newest 40 (2 s) | dropped |
| Opens after `arrive` | at once; the kept ones go to the destination | when `transfer_ready` for that ID comes back, because until then the client may name entities of the old world |
| Opens after `refused` | at once; the kept ones go to the source | at once. The old world's entities are still right |

- **Who opens it:** the host that owns the character after the crossing, by
  sending `arrive` or `refused` on its own stream. The source sends `refused`
  only after its abort has succeeded, then applies the kept inputs as in step 6.
  Its snapshots of everything else never stopped.
- **Nobody answers for 3 s, or the host's stream closes:** the gateway reads the
  owner from the database and attaches there, as after a lost connection. That
  host sends a full join and the gate opens.
- **A `transfer_ready` counts only if its ID is the one the gate is waiting
  for.** Any other (an earlier attempt, a refused one, a repeat) is dropped.
- Pings are answered throughout.

### Connections

**Gateway to host.** One private WebSocket per player, carrying client frames
unchanged. It opens with a header signed with a shared secret:
`{character_id, epoch, host_uid, stream_id, client_ip, expires}`. It never holds
the token. A host refuses an expired or foreign header. Host to host: `reserve`,
`prepare`, `cancel` and the border's neighbours, over the same private listener.
Neither is reachable through an ingress.

**Joining and coming back are one procedure.** The gateway reads the token,
finds the character, and asks the owner; if there is none, or its lease has
ended, the host of the character's place, which takes the character first. The
owning host decides alone, since it alone knows its streams:

| The host finds | It does |
|---|---|
| It owns the character, and no stream is attached | attaches: `hello_ack` and a full join, the character as it stands |
| A stream is attached, and a client frame came through it in the last 3 s | waits up to 3 s for it to fall silent or close. Still alive: closes the **new** one with `4001`, as today |
| A stream is attached but has been silent for 3 s | closes the old one and attaches the new one |
| The character is frozen in a crossing | waits for the outcome, then as above or below |
| It does not own the character | says so. The gateway reads the owner again, at most 5 times, then closes `1013` (try later) |

A playing client sends `input` every tick, so three silent seconds mean a dead
connection. Attaching changes the stream, not the owner or the epoch.

**A lost connection.** With the switch on, the character stays in the world for
10 s without input, and can be hit. Attaching within that time carries on. After
it, the host saves, clears `owner_host` and removes the character. A player who
quits is removed at once, except out of a fight (GDD "Death and the bag"): the
gateway tells a WebSocket close from a loss. A
host that receives a character by a commit and has no stream for it starts the
same 10 s. The party keeps a disconnected member for two minutes.

**Contract number.** `mesh_host.contract` started at 1, went to 2 when vehicles got
rows of their own (#309), and is 3 since a reservation names its vehicle (#337).
Hosts with a different contract number or data hash never exchange a character.

## Failure matrix

"Owner" is who may change the character afterwards. Every row becomes a test in
M1 (store and two processes), M3 (over the wire) or M4 (under load).

| # | What fails | Owner | What the player sees | Slice |
|---|---|---|---|---|
| F1 | Destination full, draining or absent at reserve | source | the reason; flies on, held at the border | M3 |
| F2 | Different build data or snapshot version | source | "Unavailable", keeps flying | M1 |
| F3 | Destination dies between `hold` and commit | source, after abort | `refused` on the same socket within 2 s; the ship moves at the source again, and a late `transfer_ready` changes nothing | M1, M3 |
| F4 | Source dies before commit | nobody until its lease ends; then the next host for that place | reconnects at the source, last saved state | M1 |
| F5 | Source dies after commit | destination | arrives | M1 |
| F6 | Destination dies after commit, before its first save | the next host of that place, `epoch + 1` | arrives late, with ship, seats, health and cooldowns as committed | M1 |
| F7 | Reply to commit lost | destination | arrives | M1 |
| F8 | Commit and abort race | whichever changed the row | one of the two | M1 |
| F9 | Reserve, prepare or commit repeated | unchanged | nothing | M1 |
| F10 | Old source saves after commit | destination; the save is refused and counted | nothing | M1 |
| F11 | A save that timed out lands late | unchanged; refused by `save_rev` | nothing | M1 |
| F12 | Host is paused past its lease, then wakes, **after** a takeover | the new owner; the old host's writes are refused | reconnects | M1 |
| F13 | Database down under 10 s | unchanged | nothing | M4 |
| F14 | Database down longer | unchanged; hosts pause | hold, then resumes | M4 |
| F15 | Client disconnects during a freeze | source or destination, by the row | reconnects to the owner | M3 |
| F16 | Second login during a crossing | unchanged | second client is closed `4001` | M3 |
| F17 | Character or account deleted mid-crossing | none; the epoch rose, so the commit fails | sent to the character select | M1 |
| F18 | Gateway dies | unchanged | reconnects through another within 10 s and carries on where the character stands, not `4001` | M3 |
| F19 | Host drains with crossings under way | each finishes or aborts first | nothing, or "Unavailable" | M2 |
| F20 | The slot is gone between reserve and commit | source | the reason; flies on | M3 |
| F21 | Two hosts start for one place | the first to get the lease; the other stays not ready | nothing | M2 |
| F22 | Some of a crew cannot cross | source, everyone together | the reason; flies on | M3 |
| F23 | Lease expired, a save is pending, **nobody has taken the character** | nobody; the save is refused | reconnects, last saved state | M1 |
| F24 | Source's or destination's lease expired, or its place changed hands, with a commit pending | source's place; the commit is refused | as F3 or F4 | M1 |
| F25 | A save holds the host's row while a takeover starts | the new owner, after waiting; it reads that save | reconnects | M1 |
| F26 | Gateway dies right after commit | destination | attaches to the destination, no `4001` | M3 |
| F27 | Gateway **and** destination die right after commit | the next host of that place | as F6 | M3 |
| F28 | A host of `haven` meets a building of another place with the same ID | unchanged; load, write and delete all miss it | nothing | M1 |
| F29 | A client is slow to build the destination | destination | flies on; the ground appears when built | M3 |
| F30 | A renewal, a save or a commit waits for a lock while the lease runs out | nobody; it is refused once it has the lock | reconnects | M1 |
| F31 | The database's primary is lost and a standby takes over without the last commits | whoever the standby's rows name; saves built on lost ones are refused by epoch or `save_rev` | back to the last state the standby had, perhaps on the other side of a border | M4 |

**Must hold after every test**, checked by a query over the database: one owner
per character; every item uid exists once across bags, equipment, fitted
attachments, banks, holds, chests, machines and unfinished snapshots; credits
and stack totals unchanged by a crossing; one starter grant per character;
no `arrival_id` without its committed transfer.

## Running a mesh host (M1)

| Variable | Meaning |
|---|---|
| `SA_MESH=1` | this server is a mesh host. Needs `DATABASE_URL` on Postgres |
| `SA_MESH_PLACE` | the place it holds, one per process so far. Default: `haven`. `space` is open space; any other place loads Haven's world |
| `SA_MESH_ADDR` | where gateways and other hosts reach it |
| `SA_MESH_CAPACITY` | the cap of a place that `SA_LIMITS_FILE` does not name, logins and crossings alike ([PLAYER-LIMITS](PLAYER-LIMITS.md) "Settings"). Default 96, `space` 128 |
| `SA_MESH_TRAVEL=0` | no ship leaves this host; its border is a wall. Ships from others still arrive |

What differs from a single host, all in `server/internal/server/mesh.go`:

- It starts serving when it holds its place. Behind a live host it waits; after
  a crash that is until the old lease runs out, after a clean stop no time.
- It seats only characters whose place it holds (`1008` otherwise) and that no
  other live host has (`4001`).
- Every write is one fenced transaction. One the database did not take is kept
  whole and written with the next, within 5 s
  ([#274](https://github.com/stevenholder/space_adventure/issues/274), which
  stays open for the single host).
- **A refused write means memory is wrong.** Every character in it is
  disconnected without a save, its buildings are read again, and the players
  reconnect to what the database has.
- Editing a character on the site saves and disconnects it first. An edit made
  through another host is noticed at the next write, or within 5 s.
- Once a second it reads the inbox of its players and which vehicles they have in
  other places. Every 5 s it asks which owners of its vehicles still exist.
- Vehicles stay where they are when their owner leaves, as on a single host.
- Without a renewal for 10 s the world stands still and commands wait. Once the
  lease is lost the process ends, and its restart takes the place again.
- A server **without** `SA_MESH=1` refuses to start on a Postgres database while
  a mesh host's lease is live.

**An edit on the site waits for the game.** The site runs beside the hosts, and an
edit ends the ownership of whoever plays the character. So the site first asks
the host that has it (`POST /mesh/end`, signed, by `character_id`) to save it
and end its session, and the database takes the edit only once no live host has
the character. If that host does not answer, the edit is refused ("character is
in the game") until its lease has ended. Without this, what the player had just
dropped would lie on the ground and be in the bag again
([#284](https://github.com/stevenholder/space_adventure/issues/284)). A
deletion does not wait: there is no bag left to come back to.

`make harness-mesh` runs the harness on mesh hosts, and `make test-pg` the
server's tests as well.

## Two hosts on kind (M2)

```sh
make mesh-up        # beside the ordinary stack (`make up`), same cluster
make mesh-status    # pods, and who holds which place until when
make mesh-check     # restarts and kills hosts, about 45 s
make mesh-forward   # ws://127.0.0.1:18300/ws and the site, through a gateway
make mesh-down      # deletes the namespace with its database
```

`make mesh-up` is for development only (production takes the hosts of
`deploy/mesh/` through `deploy/prod/game`). It has its own namespace
(`space-adventure-mesh`), database and image tag, and no port outside the
cluster. `make up` neither changes nor prunes it.

- **One host for `haven`, one for `space`,** with the same data files: hosts with
  different data exchange nobody.
- **Private listener** (`:9100`, beside `/metrics`): `/healthz` says the process
  is alive, also while it waits for its place. `/readyz` says it holds the
  place, serves, and neither drains nor stands still without its lease.
- **Draining** (SIGTERM): it is no longer ready and no longer a destination
  (`ErrNotReady`), warns its players for `SA_SHUTDOWN_NOTICE`, saves everyone,
  aborts the crossings still open on either side and gives up the place. The
  next host has it at once.
- **Two hosts for one place:** the second registers and waits, alive but not
  ready. It takes over when the first leaves or its lease runs out.
- Hosts that start together migrate one after the other.

## The gateway (M3, first part)

`server/cmd/gateway`, code in `server/internal/gateway/`. The host's side is
`server/internal/server/stream.go`, what they say to each other
`server/internal/mesh/stream.go`.

| Variable | Where | Meaning |
|---|---|---|
| `SA_MESH_SECRET` | both | signs streams, 16 characters or more |
| `SA_MESH_LISTEN` | host | its private listener for gateways, e.g. `:8090`. Unset: none. `SA_MESH_ADDR` must lead there |
| `SA_GATEWAY_HOME` | gateway | the place whose host makes guests (default `haven`) |
| `SA_GATEWAY_SITE` | gateway | the address of the account site. Unset: the site of the home place's host |

- The gateway reads the `hello` and sends it on **without the token**. The host
  looks the token up by `character_id`.
- It looks for the character's host at most 5 times, half a second apart, then
  closes `1013`. A host that does not have the character closes the private
  stream with `4409`, which only the gateway sees.
- It passes WebSocket pings and pongs through, because the host judges shots by
  its own measure of the way to the player.
- Everything that is not `/ws` goes to the account site.
- **The attach rules and the 10 seconds hold for players behind a gateway.** One
  that connects to a mesh host directly (`/ws` on the host, for development) is
  treated as on a single host. Orbital training ends with its connection.
- A lost connection cancels a running channel and refunds it. The party, the
  body, its health and its magazine stay as they are.
- When the host's stream breaks, the gateway closes the client with `1001` and
  the game reconnects. For a client that asked with `?mesh=1` it looks for the
  character again on the same socket instead (`gateway/stream.go`), and the
  client gets a full join, with a second `hello_ack`.
- Guests (`SA_GUESTS=1`) get their row from the home host first. A guest without
  a token gets a random one.

`make harness-mesh ARGS=--gateway` runs the harness through a gateway.

### The account site

`server site` is the account site, its API and `/download/` in a process of its
own (#506). A password costs 19 MiB and about 20 ms of a core, two at once at
most: 300 sign-ins together take 5 s of processor and 130 MiB (measured on the
development PC). Haven's tick does not pay for that any more, and somebody can
sign in while Haven restarts.

- It holds no place and no lease, and reads what it needs from the database. It
  needs `DATABASE_URL` and `SA_MESH_SECRET`; `SA_WORLD` is the planet where new
  characters start (default `haven`).
- **An edit** asks the host that has the character first, as above. So does **a
  deletion**, but it goes on without an answer: that host notices within 5 s and
  sends the player away.
- It runs the migrations when it starts, like every host.
- Every host can still serve the site, as the single host does. A gateway without
  `SA_GATEWAY_SITE` uses Haven's.
- If it is away, the page is `503` with `Retry-After`. The game goes on, and who is
  signed in can still join.
- Its deployment is `sector-site`, with a host's name and labels, so that a release
  applies, checks, undoes and stops it together with the hosts.

## One pilot crosses (M3, second part)

The source's side is `server/internal/server/travel.go`, the destination's
`arrive.go`, the gate `server/internal/gateway/stream.go`. Where places lie is
`server/data/haven/system.json`; clients get it as `defs.system`.

- **Everyone aboard, or nobody** (below).
- A client that did not ask with `?mesh=1` slides along the wall 100 m past the
  border.
- **Open space** has no ground, people or wildlife, and nobody can stand in it
  or sign in on foot. Getting up, dropping an item and placing a building are refused (the last two
  with `no_ground`). A full join there sends no `terrain`. A login there sits
  in the ship the character was saved in, or in a loaner near Haven's border.
- A host takes the arrivals of a dead one before it is ready.
- Metrics: `space_adventure_mesh_crossings_total{outcome}`,
  `space_adventure_mesh_freeze_seconds` (hosts) and
  `space_adventure_gateway_switches_total{how}`.

`make harness-mesh ARGS="--gateway t53"` flies it with two hosts and a gateway:
held 19 to 24 ms, 9 to 11 ms on kind. That is one pilot on idle hosts, not the
p95 of the target.

**The game** (`client/godot/Game/Travel.cs`) always asks for
crossings. A server that runs alone ignores that.

- The planet stays drawn where it is, from both sides. Its fog and its blue sky
  fade out between 40 and 250 m above its datum, so the stars show.
- Signed in out there, it draws a smooth ball until the terrain comes ahead.
- Buildings, people and models of the place are put up one after the other
  while the ship flies on. All at once they stopped the picture for 1.6 s.
- The ship, its inputs on the way and the camera go through `turn`, `offset` and
  `spin` together, so nothing in the picture moves (`Crossing`, `Frame`).

`make harness-mesh ARGS="--gateway t54"` with `GODOT` set flies the real client,
headless.

## The station (M3, third part)

`space.haven-station` hangs 1,000 m over Haven's port (2,500 m from the centre): a hangar with one flat deck,
open on one side. Haven's host simulates it, so flying there from the port is
no crossing, it has no lease of its own, and who stands there is in the place
`haven`. Until #742 it was in open space, at 3,850 m; migration 024 moved down who and what was
saved there. It is in `stations` of `haven` in `server/data/haven/system.json`: the
floor, the pads, and the boxes that stop ships, people and shots. Client and
server build the same from it.

- **The deck is ground.** Over it, up to the roof, the rules of a planet hold:
  weight, air, landing, walking. `terrain.Deck` replaces the terrain for
  whatever is over it, in both simulations (`At`), so no rule was added for
  walking or landing. It lies across the line from the place's middle, wherever over
  the planet that is. The stations of the other planets ([WORLDS](WORLDS.md)) are the same.
- **Landing.** Slower than the bounce speed, engine off. The station turns a
  ship upright while its engine is off; with thrust the pilot has it back.
- **Out of the seat** onto the deck. A ship that lies with its way out over the edge lets
  nobody out: it would be the ground 1,000 m below. In open space it is refused.
- **The open side** holds people in and lets ships through.
- **Safe**, without PvP or death drops.
- **Open space has no station** and nobody is on foot there. Whoever has no ship, on signing in
  or after dying, sits in a loaner of their own near Haven's border. A vehicle of theirs that is towed
  there is stored at Haven Station.
- **Signing in.** Who left on foot comes back on foot, at the same spot, on
  another host too: `safe_place` then holds the body's position and
  `"foot": true` (an addition to the JSON in "Durable records"). 
- **The loaner.** An empty public ship without a hold stands on one of the pads,
  so nobody is stranded. When it leaves, another stands there a minute later. One
  that is empty and off its pad for a minute is removed, and so is a second empty
  one on a pad. It is never anybody's and never saved.
- Dropping and placing are refused with `no_ground`, as in open space: it would end up on
  the planet below.

`t55` flies two pilots there over the wire, cuts one line and sends the other
home; `t54` docks the real client, walks, quits, comes back and flies home.

**Defaults chosen, open to review:** the size (60 × 48 m, 14 m high), five pads,
the height of 1,000 m, as the other worlds' stations, the righting, and that it is a plain dock. Shops, a
bank, missions and people there are not decided. Its look is
[HAVEN_STATION](visual/HAVEN_STATION.md) (#298); what stops a ship is `solids`,
fitted to what is drawn.

## Ships across the border (M3, fourth part)

Code: `server/internal/server/neighbours.go`. Every tick a host sends the ships
it has within 600 m of a border, with who is aboard and what they wear, to the
host beyond (`POST /mesh/neighbours` on the private listener, signed; nothing
while there are none). That host shows them as **ghosts**.

- A ghost is an ordinary ship to every client, and clients needed no change. On
  the host it is in no list that can be shot at, boarded, stored in or saved.
  It is solid to other ships, because the pilots' own games already stop there.
- **One ship, one id, on each side.** The host a ship enters takes over the
  ghost's id. The host it leaves puts a ghost with the old id in its place, and
  each feed says what the other host used to call a ship. The snapshot of a
  crossing carries two more fields for this, `host` and `names`; a host that
  does not know them ignores them. `ids` of `arrive` names the ghosts too.
- **It flies evenly.** The two hosts' ticks are not in step. A ghost is drawn
  where it was at the sender's tick, moved on by its speed.
- No news for one second, and a ghost goes. That is a dead or draining host.
- Not across a border: shots, hits, chat, the crew's seats and the hold.

`TestNeighbours` has a watcher on each side while a third player crosses twice:
each saw one ship without a missing tick, at most 2 m off its course, which is
one tick of the freeze.

## A crew (M3, fifth part)

A player's own ship has one seat since #456, so a crew of players is now what sits in
a shuttle; the rule holds for any ship with more seats.

Everyone in a seat crosses in one transfer: one reservation for all of them,
one freeze, one snapshot, one commit, and one first save at the destination, so
a crash at any moment leaves them all on one side. If one of them is saved before
that, everybody is, in the same write. Each has their own gateway
stream and gets every phase.

- **Together or not at all.** Refused, with the reason shown to everyone:
  `full` when there is not room for all, `downed`, `unavailable` when
  somebody's game did not ask to travel.
- **Whose ship it is does not matter** (#309). Its row goes along in the same
  commit, and the owner may be on another host or offline. The reason `owner` is
  no longer sent.
- Who gets in, gets out or goes down before the border cancels the reservation,
  and it is asked again for the new crew.
- A passenger whose line just broke goes along, and their next connection is
  taken to where the ship is.

## A party (M3, sixth part)

A party is rows in `mesh_party`, with nothing about it in one host's hands: it
lasts across a border, a lost connection and a restarted host.

- **Any host with a member may change it**, one change at a time across the mesh
  (an advisory lock; parties are few). A host reads the parties of its players
  again every second and after each change, and what it reads is what holds.
- **Two minutes** (Q6): a member nobody plays is marked `away` and dropped after
  that. The time runs from the character's last save, or from its release.
  Whoever is alone is in no party.
- **`party_update`** (`docs/PROTOCOL.md`) names everybody. `id` is 0 for one this
  host does not show, `place` says where one in another place is, and `away`
  that nobody plays them. A member seen across the border keeps an id.
- An invitation is still for somebody the host shows, and in the same place.
  Mission credit and shared missions reach only members in the same place (M5).
- A single host is unchanged: its parties end with the connection.


## Load and faults (M4)

```sh
node test/mesh-faults.mjs                        # every fault, about 11 min; name some to run only those
node test/mesh-faults.mjs --base 19800 failover   # another base runs beside the first
node test/mesh-faults.mjs --pilots 40 --crossings 1000 none
make harness-mesh ARGS="--gateway t57"           # four ships on one pad
KUBECONFIG=… HOSTS_ON=node2 REST_ON=node4 test/mesh-cluster.sh   # 30 min on a real cluster
```

- **`meshload cross`** (`server/cmd/meshload/cross.go`): pilots fly from Haven to
  open space and back, over and over. On the way they move ammunition and a rifle
  between bag and hold, also during a freeze, change parties, and lose
  their connection: 5 % of the crossings, half of them in the middle. With
  `-crew`, one in four starts as another's passenger (of use again once a player's ship
  has a second seat; until then they give up after 20 s and fly alone).
- **The audit** (`books.go`) reads the whole database in one statement every 5 s
  and once at the end. Every pilot must have the same credits and the same items
  as at first, bag and hold together, every item uid must exist once, and
  every `arrival_id` needs its committed transfer. Its own test feeds it copies
  and losses (`TestBooks`).
- **`test/mesh-faults.mjs`** starts two hosts, two gateways and a Postgres with an
  asynchronous standby, and breaks them under the pilots. After each fault
  **every** pilot that had crossed before it must cross twice more within 150 s;
  the ones that do not are named.
  The theft faults add a thief who flies a stolen ship while its owner stands on
  the station. A trigger in the test database holds the ship's first save, so the
  kill comes surely after the commit and before that save.
- **`test/mesh-cluster.sh`** does the long run in a namespace that it makes and
  deletes, with a database of its own.

**1,000 crossings without a fault** (40 pilots, i9-13900HX, 2026-12-24, before
the faster simulation below): 1,005
arrivals in 325 s, 7,411 cargo moves, 1,206 party changes, 59 connections cut on
purpose, none lost otherwise. The player is held for 12 ms (95 %), 14 ms (99 %).
From the last snapshot before to the first after are 54 ms (95 %), which is one
tick: the crossing cannot be seen. The audit found nothing.

**Faults** (12 to 16 pilots; "back" is from the end of the fault until another
host has the place):

| Fault | Back | What the players saw |
|---|---|---|
| A host killed (`-9`) | 13 to 15 s: its lease has to end | everyone there reconnects |
| Both hosts killed | 13 s | the same |
| Both gateways and a host killed | 15 s | the same |
| A host frozen for 22 s | 1.5 s | the same; the frozen host's late writes are refused |
| A host drained (SIGTERM) | 3.4 s, 2 s of it the notice in this test | reconnect |
| A gateway killed | nothing to wait for | its players reconnect through the other |
| Database away for 5 s (F13) | nothing to wait for | nothing |
| Database away for 25 s (F14) | 2 s | the world stands still, then the hosts restart and the players go on |
| Primary lost, the standby 3 crossings behind (F31) | at once | some are back where they were a few seconds before |
| The host a stolen ship leaves killed after the commit (#337) | its lease has to end | the thief flies on in the other place |
| The host it enters killed before its first save (#337) | the same | the thief is in the ship again, with the hold |
| The same, and the thief's character deleted meanwhile (#337) | the same | the ship stands there and is nobody's |

The audit found nothing after any of them, with three committed crossings lost
in F31. So a lagging standby undoes, and does not copy. A stolen ship whose last
crossing was lost is back in the place before, once, with the thief in it (#337).

**What the check on every pilot found**, each fixed with a test of its own:

- A host kept a note of characters it had let go. When a failover undid the
  letting go, the host was the owner again and refused the player for good
  (`Host.Forget`, `TestTravelCrossingUndone`).
- When a failover undid the first save after an arrival, and the host lived on,
  nothing finished the crossing until that host's next start. Now the login that
  meets it does (`Host.RecoverLate`, `TestTravelFirstSaveUndone`).
- A player on foot whose own empty ship was adrift in space had no ship. It is
  taken away and a new one parked (`TestShipAdriftComesBack`).
- After a restart everybody logs in at once. From the eighth ship on they were
  parked inside one another, and some were later found adrift in space. Each now
  gets ground of its own (`TestManyShipsPark`). The ordinary server had this
  fault too.

**One gap is left in F31.** The sequence that numbers items can go back as well.
If a host reserved a block of numbers in the very moments that were lost, two
hosts could hold the same block, and two new items could get one number. The
window is one reservation (one per 1,000 new items and one per start) inside the
standby's lag, during a failover. A standby that commits wait for closes it, see
"Before production".

**Four ships on one pad** (`t57`): hulls push each other away or come to rest on
one another; coming down they may touch for a moment. Whoever stands on the deck gets out; a pilot on top of another ship
cannot, and flies off.

**The gateway** adds 0.3 ms to the round trip with 64 players and 1.6 ms with 128
(95 %, loopback), against a budget of 5 ms.

**The simulation was too slow for the production nodes.** Every body and ship was
tested against all 500 solid things in the world, each tick. On a production node
(i5-4590T) that took 18 ms of the 50 with 30 players. Movers now see only what is
within 25 m of them (`collidersNear`), with the same results to the last bit
(`TestCollidersNear`). The same load on one desktop core: 6.9 ms before, 1.6 ms
after.

**The 30-minute run** (2026-12-24, when Haven was still 300 m across, on the production cluster in a namespace of
its own, deleted afterwards; both hosts on one node, everything else on another,
neither the game server's; the time is 36 minutes, the last 30 with the crowd):

| | Haven | Open space | Target |
|---|---|---|---|
| Tick, 99 % | 13.6 ms | 7.5 ms | 40 ms |
| Missed ticks, of 43,200 | 0 | 0 | 0.1 % |
| CPU | 0.26 cores | 0.16 cores | |
| Memory | 37 MiB | 34 MiB | |

- 41 pilots, one in four a passenger to begin with, and 24 players walking about
  and firing at Haven. It was started for 48 pilots; seven never got to log in,
  because four bots walked against obstacles on their way to their ships and kept
  the landing area taken. The bots now walk round.
- **7,741 arrivals**, 1,862 of them as passengers, with 40,556 cargo moves, 8,144
  party changes and 374 connections cut on purpose. **No connection was lost
  otherwise, and 433 audits found nothing missing or doubled.**
- The player is held for 29 ms (95 %), 36 ms (99 %), 68 ms at most; the targets
  are 150 and 500 ms. Round trip through the gateway: 1.0 ms (95 %).
- Haven had about 45 at a time here, with room to spare. How many it takes was
  measured on 2026-12-25: [PLAYER-LIMITS](PLAYER-LIMITS.md) "What the nodes take".

## In production

Approved by the owner on 2026-12-25 (#455). `deploy/prod/game` has one host for each
of the six places, `sector-<place>`, one gateway, and the account site, `sector-site`. Everybody starts on Haven and
flies or takes a shuttle from there.

- **The gateway is the deployment `server`**, the name the single host had. The
  Service and the Ingress stayed as they were, and undoing `server` brings the
  single host back. One gateway, not two: an undo restores the pod template only,
  and two single hosts at once lose what players have (#257).
- **One image** holds the server and the gateway (`/gateway`), so a release has one build.
- **A single host never runs beside a mesh host.** `tools/release/hosts.sh prepare`
  stops the one, with its warning and last saves, before the other is applied, in
  both directions. A failed release undoes the hosts first and `server` last.
- **`mesh-secret`** is made by the first release that needs it, at random. It is not in git.
- **Database connections:** a host opens at most 12, the gateway 8, the account site 6,
  together 86 of Postgres' 100.
- **A release restarts every place at once**: 30 s of warning, then under a minute.
- Tried with the production build of 2026-12-24 on Postgres 18: its characters go on
  in the mesh; that build refuses to start while a host's lease runs; and after
  going back to it, a pilot who was in open space is on Haven with everything they had.

What was measured before it, read from the
production cluster on 2026-12-24, without changing it: four equal nodes of 4
cores and 8 GB, nearly idle, disks local to a node, one game server and two
database instances.

- **Room is no problem.** The server uses under 0.1 core and the mesh stack asks
  for little more. Measured with a throwaway Postgres on each node: a commit
  takes 1.4 to 3 ms (99 % under 4 ms on three nodes, 92 ms on the control-plane
  node), a round trip between nodes 1 ms. A crossing commits a handful of times,
  against a target of 500 ms.
- **The standby follows without being waited for**, so losing the primary can
  lose the last commits: F31. It undoes a crossing and copies nothing, but for
  one small gap ("Load and faults"). `postgresql.synchronous` with
  `dataDurability: preferred` closes it (in the manifest since #316). Tried 2026-12-24 with the production
  manifest in a throwaway namespace: it takes effect without a restart, a commit
  takes 6 ms instead of 3, writes went on when the standby was deleted (the
  slowest took 0.8 s), and the last write before the primary was killed was there
  after the switch.
- **There are no network policies.** Host-to-host and gateway traffic relies on
  `SA_MESH_SECRET` alone; it needs a real one, and port 8090 no ingress.
- **Hosts, gateways and the two database instances should not share a node**, or
  one node takes several of them at once. The server and a database instance
  share one now.
  The hosts ask for that (`podAntiAffinity`, preferred).
- A trial there gets its own namespace and its own database, never `space-db`.

## Rollback and kill switch

- `SA_MESH_TRAVEL=0` refuses new crossings; those under way finish or abort.
- Turning the mesh off keeps ownership: stop the hosts, wait for their leases
  to end, then start one host for every sector. It takes characters by the same
  epoch rule. A host **without** the mesh code must not run on this database
  while a lease is live, because its saves name no epoch.
- The migration only adds (on SQLite it rebuilds `player` with the same
  columns). The build before it can still read and write the tables, which M1 has
  to prove along with the migration from `main`.

## Baseline

Measured 2026-12-23 with `test/mesh-baseline.sh`
([#254](https://github.com/stevenholder/space_adventure/issues/254)): one server
on two CPUs of an i9-13900HX (WSL2), its own Postgres 17, guests on loopback,
20 s a row, seed 1. These are 20-second runs on a fast desktop, not a promise
about the production nodes; the 30-minute run is M4. They were taken on the old
150 m planet; the script now runs on the test world (`test/world`, #357).

| Clients | Tick p99, by mix (ms): crowd / spread / fight / reconnect storm | Missed ticks | CPU, fight | Sent per client, crowd |
|---|---|---|---|---|
| 2 | 2.0 / 3.8 / 2.0 / 2.0 | 0 | 0.03 cores | 86 KiB/s |
| 16 | 2.0 / 3.8 / 6.4 / 2.0 | 0 | 0.06 | 100 KiB/s |
| 32 | 3.7 / 4.0 / 7.2 / 3.9 | 0 | 0.09 | 117 KiB/s |
| 64 | 4.0 / 7.8 / 14.3 / 7.2 | 0 | 0.17 | 151 KiB/s |
| 128 | 8.0 / 15.3 / 29.4 / 8.0 | 0 | 0.39 | 219 KiB/s |

- **128 clients stay inside the targets** (p99 under 40 ms, under 0.1 % missed).
  The mesh is needed for separate places, not yet for capacity.
- **Bandwidth runs out first.** Everyone receives every entity, so 128 clients
  take about 27 MiB/s from one host. Sending only what is near comes before
  splitting a sector.
- **A relay adds 0.1 to 0.4 ms** to p95 round trips on loopback, against a 5 ms
  budget. D4 stands. A real gateway also signs, looks up owners and crosses a
  pod network, so M3 measures it again.
- 128 clients only work with the fix for #260. Before it, joins began to fail at
  26 characters online.
- **Limits:** [PLAYER-LIMITS](PLAYER-LIMITS.md).
- Not measured: mining, cargo, ships in flight, account characters, packet loss,
  database time.

## Slices and who owns which files

| Slice | Delivers | Main files |
|---|---|---|
| M1 durable authority | migration, fence, leases, transfer records, two-process tests F2–F12, F17, F23–F25, F28 and F30 | `server/internal/store/`, new `server/internal/mesh/`, `server/internal/server/{identity,cargo,softdeath,structures,machines}.go` |
| M2 sector hosts | development-only kind overlay in its own namespace, registration, readiness, drain | `deploy/mesh/` (new), `server/cmd/server/` |
| M3 gateway and travel | one solo crossing, then the station, neighbours across the border, then a crew | `server/cmd/gateway/` (new), `client/shared/Net/`, a new `client/godot/Game/Travel.cs`, `test/` |
| M4 load and faults | failure injection, 1,000 repeated crossings, the 30-minute run | `server/cmd/meshload/` |
| M5 expansion | the three homes, then `conflict`; chat and party credit across places | later |

M1 comes first. M2 can start beside it with a separate database per host. M3
needs both.

**Haven (#193, Codex) owns** Haven's map, settlement, local tutorial and Godot
environment. Shared points, agreed here before either side builds on them:

1. The place IDs above.
2. The relay's `station.landing` prop marks the landing area, as today. The
   server picks a clear spot around it, and the map keeps at least eight
   **player** spots clear (tested on the #193 build). They are not ship-sized:
   a returning ship arrives in flight at the border and lands by itself, so no
   ship clearance is asked of the map.
3. Haven's zones carry `"security": "safe"` over the whole planet.
4. **For mesh work only:** travel code stays in `Travel.cs`, and its hook in
   `client/godot/Game/Boot.cs` is a small pull request of its own, made on top
   of #193's pending `Boot.cs` changes. #193's own edits are not limited.
5. Haven's terrain must look right from 1,500 m, because the ship flies in
   without a cut.

## Two-client demonstration (end of M3)

`test/mesh-demo.mjs` does all of it on kind and checks each step, on the bare
wire; there is no video. t54 and t56 fly steps 3 to 5 with the real client.

1. Start the development stack with two hosts, one gateway and an empty
   database. Record builds, host IDs and the item list of each character.
2. Clients A and B join at Haven and form a party. A puts a rifle with fitted
   attachments and 40 kg of ore in the ship's hold.
3. A flies up and out, and B follows. Both are recorded on video: no loading
   screen, no stop, no jump, and each sees the other's ship throughout. The
   freeze and the size of any correction are logged (under 0.5 m at p95).
4. Both dock at the station. B's client is killed and restarted: it returns at
   the station, in the party, with the same items.
5. A flies back to Haven and lands while B stays. The party still lists both.
6. The space host is killed while B is there. B returns after the lease ends
   with everything last saved.
7. Fill Haven to its limit. B flies toward it, is told it is full, and still
   flies its ship.
8. Stop the Haven host between B's `hold` and the commit. B is refused and flies
   on, on the same socket.
9. Run the ownership and uid check. Compare the item lists with step 1.

## Owner decisions

Answered by Steven on 2026-12-23, on #263.

| # | Question | Decision |
|---|---|---|
| Q1 | Seamless flight, or a visible transition? | Seamless, with no loading screens. The world has real distance, and travel is felt |
| Q2 | May a crew split up? | Everyone aboard goes together or nobody does. To stay behind, leave the ship first |
| Q3 | Destination full: refuse, or queue? | Refuse with the reason and keep flying. A queue later, if full places turn out to be common. **2026-12-25:** queue; contract in [PLAYER-LIMITS](PLAYER-LIMITS.md), built |
| Q4 | Entering the conflict world | No warning. A notice that the world changed, and nothing else |
| Q5 | Characters and buildings on today's world | A character wipe. Nothing is carried over to Haven. It happens at Haven's launch. Accounts stay |
| Q6 | How long does a party keep a disconnected member? | Two minutes |

Defaults chosen here, open to review: the distances above; 10 s in the world
after a lost connection; no shots across a border.
