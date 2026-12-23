# Server mesh: contracts for the first crossing

Status: **proposed** (M0, [#253](https://github.com/stevenholder/space_adventure/issues/253)).
Nothing here is built. The parts marked **frozen on merge** are shared
interfaces: once this document is on `main`, changing one takes a pull request
that names every slice it affects. The rest may change as slices land.

Production, its pipeline and its database are out of scope. Everything runs
behind a development switch (`SA_MESH=1`, never in a production manifest).
With the switch off, the game is today's single host.

## What the first crossing proves

Two Godot clients leave the same Haven landing area, fly through a space
sector and dock at a station. One returns while the other stays in space. Each
character, ship, cargo hold, party and equipment is the original one
throughout, a reconnect finds it where it is, and at every moment exactly one
process may change it.

## Decisions

| # | Decision | Why | Not taken |
|---|---|---|---|
| D1 | A character has one durable owner, recorded **on its own `player` row** as a host and an epoch. Every write names the epoch and fails if it moved | One row to lock, so the check and the write cannot come apart. An owner table beside the row would need both locked in every save | A separate owner table; Kubernetes leases (they cannot fence a database write) |
| D2 | A sector (one simulation) is leased by one host, by the database's clock | Placed buildings, machines and nodes belong to the place, not to a character | Leader election per pod |
| D3 | Postgres is the coordinator. No Redis, no event bus | A crossing is rare and already needs a database transaction | Added only when a measurement asks for it |
| D4 | A player's connection stays on one public `/ws`. A gateway relays frames to the host that owns the character | The client never learns host addresses, and a crossing needs no reconnect | Sending clients a new address |
| D5 | A crossing is an explicit transition, not a seamless border | One owner at a time, and nothing is simulated twice | Overlapping borders with ghost entities |
| D6 | Movement, hits, projectiles and nearby players stay inside one 20 Hz process. No database call in a tick | As today | Distributed physics |
| D7 | The gateway is stateless. It asks the database who owns a character and never decides it | A lost gateway loses connections, never ownership | Sticky state in the gateway |

D4 depends on the relay's cost; see "Baseline".

## Places (frozen on merge)

| Place ID | Kind | Rules |
|---|---|---|
| `haven` | surface | Safe from PvP and contested death drops. Open to everyone, no allegiance needed |
| `tidemark`, `cinderbank`, `ilex` | surface | Homes of the Compact, the League and the Assembly. Protected |
| `conflict` | surface | Open PvP. A warning must be confirmed before entry |
| `space` | space | The shared region between planets. Later split into lanes (`space.<name>`) when a measurement justifies it |
| `space.haven-station` | station | Orbital station. Simulated by the `space` sector at first |

- IDs are lower case, stable and stored. Display names are separate and may
  change. The star is a mark on the chart, not a place.
- Private orbital training is not a place in the mesh. It stays a room of the
  host that accepted the connection ([ORBITAL-SESSIONS](ORBITAL-SESSIONS.md)).
- `home`, the planet all saves are on today, is a legacy place outside this
  map. Until Haven's map exists (#193), a development host may load `home`'s
  terrain under the place `haven`.
- A **sector** is the set of places one process simulates: first `haven`, and
  `space` with its station. An **instance** is one copy of a sector. Shared
  sectors have instance `0` only: a second pod with the same key must fail to
  get the lease, never open a second copy of the planet.

## Who owns what (frozen on merge)

```mermaid
flowchart TB
  C1[Godot client A] & C2[Godot client B] -- "/ws, public" --> G[Gateway<br/>relays frames, owns nothing]
  G -- private stream --> H[Host: sector haven/0]
  G -- private stream --> S[Host: sector space/0<br/>and its station]
  H & S -- "lease, fenced saves,<br/>transfer commit" --> P[(Postgres)]
  G -- "who owns this character?" --> P
  P --- R1["player row: owner_host, owner_epoch<br/>bag, equipment, skills, bank, ship hold"]
  P --- R2["mesh_sector: host, epoch (lease: mesh_host)<br/>placed buildings, chests, machines"]
```

| State | Owner | Moves in a crossing |
|---|---|---|
| Bag, equipment, credits, skills, missions, looks | the character's host | yes |
| Bank (`bank:` rows) and vehicle holds (`cargo:` rows) | the character's host | yes, all of them, wherever the vehicle is |
| Ship flown | the character's host (having the item is owning the ship) | yes: position, velocity, health |
| Other owned vehicles | the character's host | no: they leave the source world and reappear on return, as after a disconnect today |
| Placed buildings, chests, machines, dock sites | the sector's host | no |
| Loot on the ground, NPCs, nodes, public vehicles and their holds | the sector's host, in memory | no |
| Party | its own durable record; any member's host may change it | membership stays |
| Training checkpoint | its own revision, as today | never crosses, nor does training ammunition |
| Health, magazine and reserve, cooldowns, wear and XP not yet saved | the character's host, in memory | yes, in the snapshot |
| Buyback list, invites, live channels | the connection | no; a channel is cancelled and refunded first |

Consequences for the code as it stands (each one is M1 work):

- **Every host loads every bank, hold and building at boot** and later writes
  whole rows from memory. Two processes on one database already lose items this
  way (#257). A host must load only its sector's buildings, and a character's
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

## Durable records (frozen on merge)

One migration, number `012` or the next free one. Types are Postgres; SQLite
gets the same columns so the single host and the tests keep working.

```sql
ALTER TABLE player ADD COLUMN character_id TEXT;      -- random, unique, not secret
ALTER TABLE player ADD COLUMN owner_host   TEXT;      -- NULL: nobody is playing it
ALTER TABLE player ADD COLUMN owner_epoch  BIGINT NOT NULL DEFAULT 0;
ALTER TABLE player ADD COLUMN save_rev     BIGINT NOT NULL DEFAULT 0;
ALTER TABLE player ADD COLUMN safe_place   TEXT;      -- JSON {place, pos, quat}

CREATE TABLE mesh_host (                              -- one row per process
  host_uid TEXT PRIMARY KEY, addr TEXT NOT NULL,
  build TEXT NOT NULL, contract INTEGER NOT NULL, data_hash TEXT NOT NULL,
  state TEXT NOT NULL,                                -- starting, ready, draining
  capacity INTEGER NOT NULL, lease_until TIMESTAMPTZ NOT NULL);

CREATE TABLE mesh_sector (                            -- who simulates a place
  sector TEXT, instance INTEGER, host_uid TEXT, epoch BIGINT NOT NULL,
  PRIMARY KEY (sector, instance));

CREATE TABLE mesh_transfer (
  id TEXT PRIMARY KEY, state TEXT NOT NULL,           -- see "A crossing"
  src_host TEXT NOT NULL, dst_host TEXT NOT NULL,
  dst_place TEXT NOT NULL, arrival TEXT NOT NULL,     -- the reserved safe spot
  members TEXT NOT NULL,                              -- [{character_id, epoch}]
  snapshot TEXT, snapshot_version INTEGER, src_tick BIGINT,
  expires_at TIMESTAMPTZ NOT NULL, committed_at TIMESTAMPTZ);

CREATE TABLE mesh_party (party_id TEXT, character_id TEXT UNIQUE, joined_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (party_id, character_id));
CREATE TABLE mesh_inbox (id TEXT PRIMARY KEY, character_id TEXT NOT NULL, grant_json TEXT NOT NULL);
```

**The fence.** Every durable change to a character starts its transaction with

```sql
UPDATE player SET save_rev = $rev
 WHERE character_id = $id AND owner_host = $host AND owner_epoch = $epoch AND save_rev < $rev;
```

and rolls back unless exactly one row changed. The host numbers its saves, so
a late duplicate of an old save is refused as well. The row lock this takes
orders the save against a commit, a delete and a takeover. A save **never
inserts** the row, so it cannot bring back a deleted character. Building
changes do the same against `mesh_sector.epoch`.

**Taking a character** (a join, or a recovery) sets `owner_host` and
`owner_epoch + 1` in one statement, and only where `owner_host` is NULL or that
host's lease has ended. A live owner means the character is already playing:
close code `4001`, as today. The final save on leaving clears `owner_host`.

The epoch only rises: on taking a character, committing a transfer, deleting
or editing it from the site, and recovering it from a dead host.

**Leases.** Database time only. A host lease lasts 15 s and is renewed every
5 s. A host that has not completed a renewal for 10 s, counted on its own
monotonic clock from *before* it sent the last good one, must stop accepting
commands and stepping characters. That is 5 s before anyone may take over.
A takeover requires `lease_until < now()` in the same transaction that raises
the epoch.

A database outage longer than 10 s therefore pauses a mesh host. Today's single
host plays on through an outage; with the switch off it still does.

## A crossing (frozen on merge)

```mermaid
stateDiagram-v2
  [*] --> reserved: destination holds a slot and a clear spot
  reserved --> frozen: source freezes, saves the snapshot
  frozen --> prepared: destination built and checked an inert copy
  prepared --> committed: one transaction moves ownership
  committed --> active: destination simulates it
  active --> [*]
  reserved --> aborted
  frozen --> aborted
  prepared --> aborted
```

1. **Reserve.** The source checks the route, landing permission, seats,
   proximity and that nobody aboard is downed. It asks the destination for a
   slot and a clear arrival spot. The reservation lasts 10 s. Full, draining,
   unreachable or incompatible: the player is told why and **keeps flying at
   the source**.
2. **Freeze** at tick T. Live channels are cancelled under today's rules
   (inputs refunded), projectiles already fired finish without the traveller,
   pending XP, wear and refunds are applied. The source stops stepping the
   group, writes the snapshot, and accepts no more of its commands.
3. **Prepare.** The destination loads the snapshot, checks its version, the
   data hash, every item uid and that the spot is still clear. The copy is
   inert: not stepped, not visible, paid nothing, saved nowhere.
4. **Commit.** One transaction: the transfer goes `prepared` → `committed`
   while unexpired; every member still has the expected source host and epoch;
   the destination's lease is live; then every member's row takes the snapshot,
   the destination as owner and `epoch + 1`. Any check failing rolls back all
   of it.
5. **Activate.** The destination steps the group from the committed snapshot.
   The source drops its copy without saving. The gateway re-reads the owner,
   switches streams and sends a full baseline.

**Aborting** sets `aborted` where the state is still `reserved`, `frozen` or
`prepared`. Abort and commit compete for the same row, so exactly one wins. The
source unfreezes only after its abort has succeeded; if it cannot tell, it
reads the row. If the freeze has lasted 5 s, the source aborts.

**After commit there is no way back.** A lost reply, a closed socket or a dead
source changes nothing: whoever asks reads `committed` and goes to the
destination. If the destination died, the next host to lease that sector
recovers the character from its row.

All requests carry the transfer ID and may be repeated: a second `prepare`
returns the first answer, a second `commit` finds `committed` and succeeds.

**Snapshot, version 1:** the character's full row without the token, with bank
and holds; body
position, velocity and facing; health; magazine, reserve and cooldowns left;
the ship's position, velocity, rotation, health and seats; the party ID; the
last applied input number; the source's tick. An unknown version is refused,
never guessed.

## Wire (frozen on merge)

**Client.** No change unless the client asks for it with `/ws?mesh=1`. A client
that did not ask is never offered a crossing. Two message types are reserved,
JSON after the type, like `station`:

| Type | Name | Dir | Body |
|---|---|---|---|
| `0x0015` | `transfer` | S→C | `{"id","phase":"hold"\|"arrive"\|"refused","place","reason"}` |
| `0x0016` | `transfer_ready` | C→S | `{"id"}` |

- `cmd` opcode `0x0024` `depart` `{"to":"<place id>","confirm":bool}` starts a
  crossing. Refusals: `no_route`, `not_pilot`, `downed`, `crew_aboard`, `full`,
  `unavailable`, `confirm_needed`.
- `hold`: stop predicting and show the transition. `refused`: go on as before,
  nothing moved.
- `arrive` is followed on the **same socket** by a new `hello_ack` and the
  normal join frames, as shuttle boarding already does. Entity IDs belong to
  one host: drop them all.
- From `hold` until `transfer_ready` the gateway discards the client's input,
  fire and commands, so nothing aimed at the old world reaches the new one.
  Input numbers restart at 1. Pings are still answered.
- In a `space` place no `terrain` frame is sent. Its colliders and props are.

**Gateway to host.** One private WebSocket per player, carrying client frames
unchanged. It opens with a header signed with a shared secret:
`{character_id, epoch, host_uid, transfer_id?, client_ip, expires}`. It never
holds the token. A host refuses an expired or foreign header, or an epoch it
does not hold. Host to host: `reserve`, `prepare`, `activate`, `cancel` over
the same private listener. Neither is reachable through an ingress.

**Contract number.** `mesh_host.contract` starts at 1. Hosts with a different
contract number or data hash never exchange a character.

## Failure matrix

"Owner" is who may change the character afterwards. Every row becomes a test in
M1 (store and two processes), M3 (over the wire) or M4 (under load).

| # | What fails | Owner | What the player sees | Slice |
|---|---|---|---|---|
| F1 | Destination full, draining or absent at reserve | source | "Full", keeps flying | M3 |
| F2 | Different build data or snapshot version | source | "Unavailable", keeps flying | M1 |
| F3 | Destination dies before commit | source, after abort | at most 5 s hold, keeps flying | M1 |
| F4 | Source dies before commit | nobody until its lease ends; then the next host for that sector | reconnects at the source, last saved state | M1 |
| F5 | Source dies after commit | destination | arrives | M1 |
| F6 | Destination dies after commit, before activating | the next host of that sector, `epoch + 1` | arrives late, state as committed | M1 |
| F7 | Reply to commit lost | destination | arrives | M1 |
| F8 | Commit and abort race | whichever changed the row | one of the two | M1 |
| F9 | Reserve, prepare or commit repeated | unchanged | nothing | M1 |
| F10 | Old source saves after commit | destination; the save is refused and counted | nothing | M1 |
| F11 | A save that timed out lands late | unchanged; refused by `save_rev` | nothing | M1 |
| F12 | Host is paused past its lease, then wakes | the new owner; the old host's writes are refused | reconnects | M1 |
| F13 | Database down under 10 s | unchanged | nothing | M4 |
| F14 | Database down longer | unchanged; hosts pause | hold, then resumes | M4 |
| F15 | Client disconnects during a freeze | source or destination, by the row | reconnects to the owner | M3 |
| F16 | Second login during a crossing | unchanged | second client is closed `4001` | M3 |
| F17 | Character or account deleted mid-crossing | none; the epoch rose, so the commit fails | sent to the character select | M1 |
| F18 | Gateway dies | unchanged | reconnects through another | M3 |
| F19 | Host drains with crossings under way | each finishes or aborts first | nothing, or "Unavailable" | M2 |
| F20 | Arrival spot taken between reserve and commit | source | "Full", keeps flying | M3 |
| F21 | Two hosts start for one sector | the first to get the lease; the other stays not ready | nothing | M2 |
| F22 | Some of a crew cannot cross | source, everyone together | the reason, keeps flying | M5 |

**Must hold after every test**, checked by a query over the database: one owner
per character; every item uid exists once across bags, equipment, fitted
attachments, banks, holds, chests, machines and unfinished snapshots; credits
and stack totals unchanged by a crossing; one starter grant per character.

## Rollback and kill switch

- `SA_MESH_TRAVEL=0` refuses new crossings; those under way finish or abort.
- Turning the mesh off keeps ownership: stop the hosts, wait for their leases
  to end, then start one host for every sector. It takes characters by the same
  epoch rule. A host **without** the mesh code must not run on this database
  while a lease is live, because its saves name no epoch.
- The migration only adds. The build before it can still read and write the
  tables, which M1 has to prove along with the migration from `main`.

## Baseline

Measured 2026-12-23 with `test/mesh-baseline.sh`
([#254](https://github.com/stevenholder/space_adventure/issues/254)): one server
on two CPUs of an i9-13900HX (WSL2), its own Postgres 17, guests on loopback,
20 s a row, seed 1. These are 20-second runs on a fast desktop, not a promise
about the production nodes; the 30-minute run is M4.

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
- **Starting limits:** 64 per sector until the 30-minute run on production-like
  hardware says otherwise.
- Not measured: mining, cargo, ships in flight, account characters, packet loss,
  database time.

## Slices and who owns which files

| Slice | Delivers | Main files |
|---|---|---|
| M1 durable authority | migration, fence, leases, transfer records, two-process tests F2–F12 and F17 | `server/internal/store/`, new `server/internal/mesh/`, `server/internal/server/{identity,cargo,softdeath,structures,machines}.go` |
| M2 sector hosts | development-only kind overlay in its own namespace, registration, readiness, drain | `deploy/mesh/` (new), `server/cmd/server/` |
| M3 gateway and travel | one solo crossing, then the station, then groups | `server/cmd/gateway/` (new), `client/shared/Net/`, a new `client/godot/Game/Travel.cs`, `test/` |
| M4 load and faults | failure injection, 1,000 repeated crossings, the 30-minute run | `server/cmd/meshload/` |
| M5 expansion | the three homes, then `conflict` | later |

M1 comes first. M2 can start beside it with a separate database per host. M3
needs both.

**Haven (#193, Codex) owns** Haven's map, settlement, local tutorial and Godot
environment. Shared points, agreed here before either side builds on them:

1. The place IDs above.
2. A zone prop `station.landing` marks the landing area, as today. The server
   picks a clear spot around it; the map keeps at least eight spots clear.
3. Haven's zones carry `"security": "safe"` everywhere.
4. `client/godot/Game/Boot.cs` changes only through a small pull request of its
   own. Travel code stays in `Travel.cs`.

## Two-client demonstration (end of M3)

1. Start the development stack with two sectors, one gateway and an empty
   database. Record builds, host IDs and the item list of each character.
2. Clients A and B join at Haven and form a party. A puts a rifle with fitted
   attachments and 40 kg of ore in the ship's hold.
3. A departs, then B. Both see each other in space.
4. Both dock at the station. B's client is killed and restarted: it returns at
   the station, in the party, with the same items.
5. A returns to Haven while B stays. The party still lists both. (Chat and
   party credit across sectors are M5.)
6. The space host is killed while B is there. B returns after the lease ends
   with everything last saved.
7. Fill Haven to its limit. B tries to land, is told it is full, and is still
   flying its ship.
8. Run the ownership and uid check. Compare the item lists with step 1.

## Decisions needed from Steven

| # | Question | Recommended | Until answered |
|---|---|---|---|
| Q1 | Seamless flight, or a visible transition between places? | A short transition the pilot starts, shown as the ship leaving | built as recommended |
| Q2 | May a crew split up? | Everyone aboard goes together or nobody does. To stay behind, leave the ship first | a ship with passengers cannot depart |
| Q3 | Destination full: refuse, or queue? | Refuse with the reason and keep flying. A queue later, if full sectors turn out to be common | refused |
| Q4 | Entering the conflict world | A warning on every entry that lists the cargo at risk. Each person aboard confirms; one "no" cancels | `conflict` stays closed |
| Q5 | What becomes of characters and buildings on today's world when Haven replaces it as the arrival point? | Characters arrive at Haven with everything they carry. The old world stays reachable until its owners have moved their buildings | nothing is moved or deleted |
| Q6 | How long does a party keep a disconnected member? Today it drops them at once, which breaks "party survives a reconnect" | Two minutes | two minutes, with the switch on only |
