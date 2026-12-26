# Wire protocol (client ↔ server)

Status: **v2 — frozen for Phase 2. Both ends implement exactly this set.**
A change requires both ends updated in the same phase; the main thread
coordinates the edit.

Haven (#193) uses the existing planet ID `haven` in the definitions payload,
security zone directions for named map sites, and the `haven.*` prop namespace
for decorative signs, trail posts and gates. No new frame types or fields.
The existing terrain header carries 1,470 and 1,725 m as its radius bounds
(1,500 m datum, 257 codes per metre) over 65 × 65 samples per face.

> **Phase 4/5 sections are marked as such.** `board`, `disembark`,
> `seat_result`, input mode `1` (pilot) and the entity row's
> `parent_id`/`seat` fields are specified here in full but are **not built in
> Phase 2** — they land with the ground vehicle in Phase 4 and are reused by
> the ship in Phase 5. Phase 2 encodes `parent_id = 0` and `seat = 0` and
> ignores mode `1`. The row is sized once now so the codec churns once, not
> twice (`docs/ROADMAP.md`).

## Transport

- WebSocket, binary messages only. No text frames.
- All integers little-endian. No padding, no alignment.

## Frame

```
frame = u16 type | payload
```

Exactly one message per WebSocket message — the transport already preserves
message boundaries, so the frame carries no length prefix and the payload runs
to the end of the message.

Messages may be up to 64 KiB client → server and 256 KiB server → client. A
message that exceeds its direction's cap closes the connection (code 1009).

## Player marketplace

`0x0035` market is a command at a shop NPC. All requests supply `npc`
and `action`. The server determines the character and place instance.

- `browse` accepts optional `search`, `product` (exact base ID), `kind`,
  `sort` (unit, total, quality or latest), `mine`, `affordable` and zero-based
  `page`. The response contains up to eight `lots`, `more` and the seller's
  eligible `fleet`. Public fields are `id, seller, price, stack, mine, sold`
  and optional `port`. Vehicle rows use a display stack with hull health.
- `list` takes `item, uid, grade, qty, price` or `vehicle, qty:1, price`.
  The server takes the actual inventory stack or stored vehicle into
  escrow. Price is per unit. The whole listing trades together.
- `buy`, `cancel` and `claim` take the immutable listing `id` and quoted
  unit `price`. A successful mutation returns `credits, inventory`.
  Refresh after mutations. A lost race or stale price returns
  `lot_unavailable`. The buyer receives the goods and the seller collects
  from a sold row. Each transition shares the wallet and vehicle transaction.

- `browse` with `bids:true` reads open buy orders, highest unit price first.
  `mine:true` includes both sides and completed rows. `bid` identifies an
  order. For bids, `sold` indicates a delivery ready for pickup. A pending
  bid uses a stack without a UID with minimum `grade`, `quality` and
  `dur` where applicable.
- `order` takes `item,qty,price` and optional `quality` or `grade`.
  `fill` supplies `id,price,item,qty` and the chosen `uid,grade` or
  `vehicle`. `refund` and `collect` take `id,price`. Wallet, escrow,
  inventory, vehicle ownership and execution log commit together.
- Browse replies include `stats` keyed by product with `wanted, funded,
  bid, ask, volume, value, days`. The first four reflect open orders and
  listings. The last three cover seven UTC dates including today.
  `days` holds seven volume-weighted prices oldest first, zero for a gap.
  `history` with `product` returns up to 12 `sales` with unit `price`,
  `units`, `time` in Unix milliseconds and `rating` (quality, grade × 20
  or hull percent). No character identifiers appear in price history.

## Message types

| id | name | dir | payload |
|----|------|-----|---------|
| `0x0001` | `hello` | C→S | `u16 client_ver` \| `u32 name_len` \| `bytes name` \| `u32 token_len` \| `bytes token` |
| `0x0002` | `hello_ack` | S→C | `u16 server_ver` \| `u16 tick_hz` \| `u32 world_seed` \| `u32 entity_id` |
| `0x0003` | `input` | C→S | `f32 v[5]` \| `u16 action_mask` \| `u16 seq` \| `u8 mode` (25 B; 24 B accepted as mode `0`) |
| `0x0004` | `snapshot` | S→C | `u32 tick` \| `u16 ack_seq` \| `u16 count` \| `entity × count` |
| `0x0005` | `spawn` | S→C | `u32 entity_id` \| `u16 entity_type` \| `u32 data_len` \| `bytes data` (M1: UTF-8 display name) |
| `0x0006` | `despawn` | S→C | `u32 entity_id` |
| `0x0007` | `event` | S→C | `u32 entity_id` \| `u16 event_id` \| `u32 data_len` \| `bytes data` |
| `0x0008` | `ping` | C→S | `u32 ts_ms` |
| `0x0009` | `pong` | S→C | `u32 ts_ms` (echo of ping) |
| `0x000A` | `terrain` | S→C | `u16 face_grid` \| `f32 radius_min` \| `f32 radius_max` \| `u16 radii[6 × face_grid × face_grid]` |
| `0x000B` | `board` | C→S | `u32 vehicle_id` \| `u16 seat` |
| `0x000C` | `disembark` | C→S | (no payload) |
| `0x000D` | `seat_result` | S→C | `u32 entity_id` \| `u16 seat` \| `u8 result` |
| `0x000E` | `cmd` | C→S | `u16 seq` \| `u16 opcode` \| `u32 data_len` \| `bytes data` (UTF-8 JSON) |
| `0x000F` | `cmd_result` | S→C | `u16 seq` \| `u16 opcode` \| `u8 status` \| `u32 data_len` \| `bytes data` (UTF-8 JSON) |
| `0x0010` | `defs` | S→C | `u32 data_len` \| `bytes data` (UTF-8 JSON) |
| `0x0011` | `fire` | C→S | `u16 seq` \| `f32 dir[3]` |
| `0x0012` | `colliders` | S→C | `u16 count` \| `collider × count` |
| `0x0013` | `props` | S→C | `u16 count` \| `prop × count` |
| `0x0014` | `station` | both | UTF-8 JSON through end of frame, private connections only (#190) |
| `0x0015` | `transfer` | S→C | UTF-8 JSON through end of frame. Only to a client that connected with `?mesh=1` ([SERVER-MESH.md](SERVER-MESH.md) "Wire") |
| `0x0016` | `transfer_ready` | C→S | UTF-8 JSON `{"id"}`; ends at the gateway |
| `0x0017` | `place_data` | S→C | `u16 type` \| the payload of that message (`terrain`, `colliders`, `props`) |
| `0x0018` | `queue` | S→C | UTF-8 JSON through end of frame. Where the player stands in a line: the login line, from the gateway, before `hello_ack`; or the one in front of a full place, for everybody aboard a ship that waits there; `place`, `seconds` and the rest are explained there. Only to a client that connected with `?queue=1` ([PLAYER-LIMITS.md](PLAYER-LIMITS.md) "Wire") |
| `0x0019` | `snapshot_delta` | S→C | "Snapshots that carry only what changed" below. Only to a client that connected with `?delta=1`, instead of `snapshot` |
| `0x001A` | `pack` | S→C | UTF-8 JSON through end of frame, before `terrain`: the file with a place's ground, water, colliders and props ([FRONTIER.md](FRONTIER.md) "The world file"). Only to a client that connected with `?pack=1` |
| `0x001B` | `war` | S→C | UTF-8 JSON through end of frame. The supply war of the Contested Frontier: the whole of it on joining, then at most once a second what changed. Only to a client that connected with `?war=1` ([FRONTIER-WAR.md](FRONTIER-WAR.md) "On the wire") |
| `0x001C` | `freight` | S→C | UTF-8 JSON through end of frame. The sealed lots of the player's own faction between the worlds: all of them on joining, then at most once a second what changed. Only to a client that connected with `?freight=1`, from a server that runs with `SA_FREIGHT` ([INTERPLANETARY.md](INTERPLANETARY.md) "On the wire") |

`entity` (inside `snapshot`) — **54 bytes, fixed**:

```
u32 entity_id | f32 pos[3] | f32 quat[4] | f32 vel[3]
| u32 parent_id | u16 seat | u16 health | u8 flags | i8 pitch_q
```

`collider` (inside `colliders`) — **42 bytes, fixed**:

```
u8 kind | u8 _pad | f32 center[3] | f32 half[3] | f32 quat[4]
```

`prop` (inside `props`) — **variable length**:

```
f32 pos[3] | f32 quat[4] | f32 scale | u16 asset_len | bytes asset
```

`asset` is an id from `art/manifest.json` (`prop.barrel`, `prop.dish`), UTF-8.

Props are **visual only**: zone dressing with no collider, which the sim never
sees. A client that ignored this message entirely would still agree with the
server about everything that can be walked into or shot — which is why the row
may be variable-length where `collider` may not. Colliders are bulk data
(thousands of rows in a message) and every byte counts; props are hand-authored and the
two zones that have any carry fourteen between them, so the row simply carries
the name instead of an index into a table the client would have to hold.

Sent once, immediately after `colliders`, and never resent.

Constants:

- `entity_type`: `0x0001` player body (Phase 16 — `spawn.data` is the
  name, or `name NUL body` when the body is not `char.player`; see "Player
  identity"); `0x0002` ship (Phase 5, manifest id
  `ship.v1`); `0x0003` NPC; `0x0004` target dummy; `0x0005` ground vehicle
  (Phase 4); `0x0006` loot drop (Phase 3); `0x0007` projectile (Phase 3);
  `0x0008` node (Phase 12 — `spawn.data` is the node def id, e.g.
  `node.ore.iron`; the snapshot `health` is yields remaining, `0` =
  depleted); `0x0009` structure (Phase 23 — a placed bench, forge or
  chest: `spawn.data` is `item id NUL owner name`, e.g.
  `structure.chest\0Kade`; the client draws the item's `asset` and
  labels it with the owner; `quat` is yaw only, the front toward where the
  placer stood; health and flags 0; solid as the asset's prop box). Phase
  24: a building site (`site.dock\0Kade`) is a structure too, and its
  snapshot `health` is its completion percent `0..100` (see `health`
  below); when it completes it becomes its `site.becomes` IN PLACE — the
  same `entity_id` is sent `despawn` then `spawn` with the new data
  (`structure.dock\0Kade`). A `structure.dock`'s `health` is 0 again.
  Loop polish 2: an OWNED ground vehicle (`0x0005`) or ship (`0x0002`)
  spawns with `def NUL owner name` (`vehicle.rover\0Kade`; the first part is an id of `defs`' `vehicles`), so a client can tell
  its own vehicle (and offer its cargo hold) from someone else's. Nobody's stays
  the bare def; a public one, which stays nobody's whoever drives it,
  says which kind after a second NUL: `vehicle.rover\0\0shared` (the world rover)
  or `ship.v1\0\0loaner` (the station's, without a hold) or
  `ship.shuttle\0\0ferry` (the scheduled shuttle, which nobody flies but its crew) or
  `ship.lift.rivet\0\0freight` (a cargo ship of [INTERPLANETARY](INTERPLANETARY.md), which nobody boards; it stands
  at its berth, open, while the row's engines-off flag is set, and closes for 3 s before it leaves). The public rover has a
  shared cargo hold anyone may `chest_put` / `chest_take` (not persisted).
- `action_mask` bits: `0x0001` sprint, `0x0002` jump (mode 0); `0x0004`
  boost (mode 1, Phase 5); `0x0008` aim (mode 0, Phase 28): aiming down
  sights. On foot an aimed body's target speed is `walk_speed × 0.5`
  (2.25 m/s) and the sprint bit is ignored (both sims, GDD integrator step
  4; the snapshot's sprinting flag stays clear); a shot fired while the
  input in effect carries it draws from the weapon's cone × `spread_ads`
  (GDD "Cone of fire"). Ignored in a seat. `0x0040` crouch (mode 0, #496): a level, held as long as the
  key; at a sprint it slides. `0x0080` roll (mode 0): set in ONE input for each press.
  Both by [MOVES.md](MOVES.md) part 4; a client that sets neither moves as before.
  Other bits ignored.
  Lamp (#742): `0x0100` (every mode), a level: this player's lamp is on. The server takes a
  switch at most every 5 ticks and tells everybody by `worn`, slot `lamp`.
  Engines (#467): `0x0020` engines off (mode 1): the pilot has switched them off. A
  level like cruise; while it is set the server ignores the rest of the input and
  the ship falls. A client that never sets it has engines that run.
  Cruise drive (#342): `0x0010` cruise (mode 1): the
  pilot wants to cruise. A level, not a press: set in every input from the key
  press until the client drops out or sees the ship drop out, clear otherwise.
  The server decides by GDD "Cruise drive"; a client that never sets it is
  unaffected.
- **`input`'s mode byte is trailing and optional** (landed in Phase 3.5;
  earlier drafts described a *leading* byte that was never built — following
  that draft misaligns every field by one). The 25-byte layout is the table
  row above; a 24-byte payload is read as mode `0`, so a client that predates
  the byte keeps working. Modes: `0` on foot
  (`v = [move_x, move_y, look_dir.x, look_dir.y, look_dir.z]`), `1` pilot
  (Phase 5, `v = [thrust, roll, yaw_rate, pitch_rate, lift]`; `lift` since #467, a client that sends 0 has none), `2` ground
  vehicle (Phase 4, `v = [throttle, steer, 0, 0, 0]` — `throttle` ∈ [−1, 1],
  negative reverses; `steer` ∈ [−1, 1], positive turns toward the vehicle's
  local +X (right); the last three floats are sent as zero and ignored).
- `seat` (Phase 4): `0` not aboard; `1` driver/pilot; `2`–`3` passenger. The
  field is u16 — more seats later is a rule-table change, not a wire change.
- `seat_result` `result` (Phase 4): `0` granted; `1` seat occupied; `2` out of
  range; `3` not seated / invalid; `4` locked: a locked door, from outside, or
  somebody else's controls in a safe zone (#309).
- `health`: current hit points, `0` = dead (Phase 31: or downed — read the
  flags). Maximum comes from the entity's
  def in `defs`, not the wire. An entity with no health concept (loot, a
  projectile) sends `0` and sets no `dead` flag. Phase 24: a `site.*`
  structure's `health` is its completion percent, `floor(100 · Σ
  min(delivered, needed) / Σ needed)` over every bill line by unit count
  (`0..100`, no `dead` flag); every other structure sends `0`.
- `flags` bits: `0x01` grounded, `0x02` sprinting, `0x04` dead, `0x08` firing,
  `0x10` space (Phase 5: the entity — a ship — is in the space regime, GDD
  "Space regime"; carried state mirrored onto the wire the same way a
  vehicle's grounded is, so the client renders the regime it will predict)
  (set on the tick a shot is resolved). Phase 31: `0x20` downed — a player
  (or a humanoid NPC) at 0 health that is NOT dead: it crawls and bleeds
  (see "Soft death"); `dead` and `downed` are never set together. The two high bits encode one activity for Haven residents.
  `0x00` is ordinary walking or waiting, `0x40` is a task at a station,
  `0x80` is carrying goods and `0xc0` is an exchange (a delivery for
  the porter, a conversation for the courier and runner). Other entities
  send zero in these bits. The activities have no inventory effects.
  Of a player (type `0x0001`, neither `dead` nor `downed`) the bits `0x10`, `0x40` and `0x80` together are its
  move (#496): `0x40` crouched, `0x80` rolling, `0xc0` sliding, `0x10` climbing; none of them standing. While one is set
  `sprinting` is clear. `0x50` drags somebody. Of a downed player `0x10` is
  incapacitated and `0x40` held by somebody who drags it.
  Cruise drive (#342): on a **ship** (`0x0002`) the
  same two bits mean `0x40` cruising and `0x80` charging, never both. A reader
  looks at the entity type first. How far the charge is, is not sent: the pilot's
  client keeps it with each pending input, as it does ω, and takes *cruising*
  from the flag. Engines (#481): on a ship `0x02` means that they do not run: nobody
  flies it, or its pilot has switched them off. `defs` needs nothing new, the zones follow from its places.
- `pitch_q`: the entity's view pitch quantised as
  `round(pitch / (π/2) · 127)`, clamped to `[−127, 127]` — about 0.7° of
  resolution. **Visual only.** Hit resolution never reads it; the server uses
  its own record of the shooter's aim (see `fire`). An NPC's is the angle to its
  target, 0 without one.
- `collider` `kind`: `0` box (`half` = half-extents along the collider's local
  axes), `1` sphere (`half[0]` = radius, `half[1]`/`half[2]` sent as 0 and
  ignored), `2` tread (same oriented box as `0`, with foot support on its top face).
  `_pad` is sent as 0 so the row stays 4-byte aligned for readers
  that care.
- `cmd` `opcode`: `0x0001` `shop_list`; `0x0002` `shop_buy`; `0x0003` `equip`;
  `0x0004` `inventory`; `0x0005` `reload`. Phase 10 (bodies are UTF-8 JSON,
  like every cmd):
  `0x0006` `party_invite` `{"target": <entity_id>}`;
  `0x0007` `party_respond` `{"accept": true|false}` (answers the pending
  invite — a player holds at most one at a time, newest wins);
  `0x0008` `party_leave` `{}`;
  `0x0009` `mission_list` `{"npc": <entity_id>}` (the board; result carries
  the offered templates plus this player's active/completed state). On Haven,
  an NPC ID of zero reads the personal journal anywhere. The offers array
  then contains only active mission templates. Acceptance and turn-in still require a board.
  `0x000A` `mission_accept` `{"id": "<mission id>"}` (for a bounty this is
  the CLAIM — first party wins, everyone else gets status 3 with reason
  `"claimed"`; a priority offer is accepted from anywhere, board missions
  within interact range of the board; completed less than its
  `cooldown_minutes` ago: status 3 `{"reason":"cooldown","ready_in": s}`, and
  the state row's `ready_ms` is the unix time from which it can be taken);
  `0x000B` `mission_abandon` `{"id": "<mission id>"}`;
  `0x000C` `mission_turnin` `{"npc": <entity_id>, "id": "<mission id>"}`
  (fetch only — consumes the collected items at the board; kill/scout/bounty
  complete on the spot);
  `0x000D` `mission_share` `{"id": "<mission id>"}` — pushes a held, active,
  non-bounty mission to every party member who lacks it and is not on its
  cooldown (works anywhere; the party IS the authorisation). Result carries `{"shared": <n>}`.
  Phase 11: `0x000E` `skills` `{}` — the whole sheet:
  `{"xp":{"<skill>":<n>...},"levels":{"<skill>":<L>...},"discovered":["<zone>"...]}`.
  Levels derive from XP through the curve both ends compute (GDD "Skills").
  Specializations use the same sheet and XP events. A skill in defs may
  include `specialization` with `activity` (`weapon` or `industry`), `items`
  (resolved base item or vehicle IDs) and `ranks` (ascending objects with
  `level`, `name`, `percent`). Percent means maximum durability lost per
  repair for weapons or remaining build time saved for industry.
  Phase 12 (GDD "Phase 12 — the artisan loop"):
  `0x000F` `shop_sell` `{"npc": <entity_id>, "item": "<id>", "qty": <n>}` —
  (Phase 29: `{"npc", "uid"}` for one instance) — the mirror of `shop_buy`; pays `floor(qty × value × sell_rate × (1 +
  sell_bonus))`;
  `0x0010` `gather` `{"node": <entity_id>}` — starts the server-timed
  channel on a node; result `{"node", "duration", "hand"}` (seconds, after
  efficacy); the outcome arrives as a `gather_end` event. Phase 22: with
  no tool worn that the node accepts, the hands work it — `hand: true`,
  the channel ×3, ONE unit per yield instead of the loot table's count,
  half the node's XP — except a node whose tool is `tool.drill.mk2`
  (copper), refused `no_tool`. A worn tool with `gather_mult` (the crude
  drill, 1.5) multiplies its channel. Loop defaults (2026-12-20): refused
  `pinned` when one unit of the node's lightest yield would take the bag
  past 1.5 × carry capacity (OVERLOADED is allowed, PINNED never);
  `0x0011` `gather_cancel` `{}` — ends the channel with nothing granted;
  from Phase 22 it cancels ANY channel, a craft included (the running
  unit's inputs are back in the bag by the reply);
  `0x0012` `craft` `{"npc": <entity_id>, "recipe": "<id>", "qty": <n>}` —
  Basic benches run persistent batches (see below). Other stations run a channel of `qty` (1–100) units, see the cmd table.
  Phase 13 (GDD "Phase 13 — use, modify, and the hotbar"):
  `0x0013` `use` `{"item": "<id>"}` — a carried consumable (one unit
  leaves the bag) or a worn item with an `ability`; result
  `{"item", "effect": {…}, "cooldown": <s>}`, the effect shape is the
  item's (a medkit: `{"health"}`; the scanner: `{"pings": [{"id", "def",
  "pos", "health"}]}`).
  `0x0014` `shop_buyback` `{"npc": <entity_id>, "item": "<id>"}` — the
  newest sale of that item this session comes back whole at what the
  shop paid; result is `shop_buy`'s shape. Phase 29: `{"npc", "uid"}`
  names one sold instance, and the SAME instance comes back (uid,
  quality, maker, skin).
  `0x0015` `wield` `{"slot": "primary"|"melee"}` (melee, 2026-10-03) —
  which weapon is in the hand: the gun in `primary` or the hand weapon in
  `melee` (Tab on the client). Per connection, never persisted: a join holds
  the gun. A missing weapon falls back to the other slot (no gun worn: the
  melee weapon is held regardless). Result `{"slot", "item"}`, `item` being
  what is now held; a change is broadcast as `equipped`.
  Phase 20 (GDD "Chat (Phase 20)"): `0x0016` `chat` `{"text": "<utf-8>"}`
  — one line to the world channel. The server strips control characters
  (the name rule's filter: invalid UTF-8, ASCII and C1 controls, line
  separators, zero-width and other invisible characters), trims,
  and refuses empty (status 3 `{"reason":"empty"}`) and over 200 bytes
  after the strip (status 2). Its own bucket per connection, burst 3,
  refill 1 per second, apart from the cmd bucket below: excess is status
  4 and never parsed. Success is `{}`, and the line goes out as event
  `0x0011` `chat` to every client, the speaker included. Nothing is
  stored or logged; the server counts lines (`space_adventure_chat_total`).
  Phase 23 (GDD "Placeable stations"): `0x0017` `place`, `0x0018`
  `chest_put`, `0x0019` `chest_take`, `0x001B` `pick_up` — bodies in the
  cmd table. Phase 24 (GDD "Buildings and the dock"): `0x001A` `deliver`.
  Phase 29 (GDD "Item instances"): `0x001C` `drop` — body in the cmd table.
  Phase 30 (GDD "Armor and damage"): `0x001D` `repair` — body in the cmd
  table. Phase 31 (GDD "Death and the bag"): `0x001E` `revive`,
  `0x001F` `execute`, `0x0020` `give_up` — bodies in "Soft death".
  Phase 33 (GDD "The production chain"): `0x0021` `machine` — body in
  "Machines". Phase 32 (GDD "Weapon customization"): `0x0022` `mod`,
  `0x0023` `ammo` — bodies in the cmd table. `0x0024` `vehicle_lock` and
  `0x0025` `vehicle_breach`: "Vehicles". `0x0026` is `loot`.
  `0x0027` `grab` and `0x0028` `let_go`: "Soft death". `0x002A` `vehicle_fetch`
  and `0x002B` `vehicle_store`: "Vehicles".
- `cmd_result` `status`: `0` ok; `1` unknown opcode; `2` malformed body;
  `3` refused by a game rule (cannot afford, out of range, unknown item,
  magazine full); `4` rate limited; `5` target not found.
- `event_id`: `0x0001` explosion (thrown charges, 2026-10-03: `entity_id` is
  the thrower, `data` is `f32 pos[3]` | `f32 radius` | item id UTF-8;
  broadcast; damage still arrives as `hit`/`death`); `0x0002` shot fired; `0x0003`
  hit; `0x0004` death; `0x0005` loot dropped (Phase 3); Phase 10 events carry
  UTF-8 JSON in `data` and are UNICAST to the players they concern unless
  noted: `0x0007` `mission_progress` `{"id","count","goal"}`;
  `0x0008` `mission_complete` `{"id","credits"}`;
  `0x0009` `party_update` `{"members":[{"id","name"}...]}` (sent to every
  member on any roster change; an empty list means the party dissolved). On a
  mesh host a member may also have `place` (they are in another one, by its
  id) and `away` (nobody plays them just now), and `id` is 0 for one who is
  not drawn here;
  `0x000A` `priority_offer` `{"id","poi","expires_s"}` — BROADCAST when a
  bounty posts, so every HUD can raise the toast;
  `0x000B` `party_invited` `{"from","name"}` (to the invitee);
  `0x000C` `mission_shared` `{"from", "mission": {<the full template>}}` (to
  each recipient — the template rides along because a recipient may never
  have visited a board, and a journal that shows a bare id is not a journal);
  Phase 11: `0x000D` `skill_xp` `{"skill","xp","level","next_at","leveled"}`
  (to the trained player; awards batch server-side, at most one per skill per
  second; `leveled: true` raises the banner);
  Phase 12: `0x000E` `gather_end` `{"node","reason","item","qty"}` (to the
  channelling player; `reason` is `done` — then `item`/`qty` are the yield —
  or `moved` / `hit` / `died` / `cancel` / `depleted` / `pinned`, with
  `item`/`qty` absent; `entity_id` is the player. Loop defaults: a yield
  lands only the units that keep the bag at or under the pinned weight —
  `done` with the smaller `qty`, or `pinned` when none fit);
  Phase 22: `0x0012` `craft_end` `{"recipe","reason","item","qty"}` (to
  the crafting player, `entity_id` the player) — one per finished unit
  with `reason` `done` and `item`/`qty` what landed (a `craft_extra`
  bonus included), and one when the channel ends early with the reason
  — `moved` / `hit` / `died` / `cancel` / `missing_materials` (the next
  unit's inputs were gone) / `no_space` (the unit's output did not fit;
  its inputs are back) — and `item`/`qty` the unit output that did NOT
  land. The last unit's `done` is the end; no separate event follows. When
  a vehicle was made, `item` is its id in `vehicles`, `qty` 1, and nothing
  enters the bag;
  Phase 23: `0x0013` `pick_up_end` (to the owner, `entity_id` the player)
  — `{"structure": <id>, "ok": true, "inventory": [...]}` when the
  structure is back in the bag (and gone from the world), or
  `{"structure": <id>, "ok": false, "reason": "<code>"}` when the channel
  ended without it: `moved` / `died` / `cancel` / `disconnect` (the
  gather rules), `no_space` (the bag filled during the channel; the
  structure stays), `not_empty` (a party member filled the chest
  mid-channel), `not_found` (it went away), `try_again` (the XP a machine
  still owes could not be stored; the machine stays). Phase 24: a demolish (an item
  with `demolish: true` — a site or a dock) ends `{"structure": <id>,
  "ok": true, "inventory": [...]}` with the structure gone and NOTHING
  added — the bag is as it was, whatever the site held is lost;
  and `0x0006` `equipped`
  (Phase 3.5) — `entity_id` is the body whose item IN HAND changed and
  `data` is the item id as UTF-8, empty for "nothing equipped". Phase 29:
  a skinned instance is `item` | `0x00` | `skin` (`weapon.pulse\0dune`) —
  the LOOK only; uid, quality and maker never go to other players. Since melee
  (2026-10-03) that is the gun or the melee weapon, whichever `wield` picked
  (an NPC that carries both swaps by range and says so the same way). A `fire` in the
  half second after a player's own change is dropped ([MOVES](MOVES.md) "Weapon swap"). Broadcast when
  the slot changes, and sent once per already-armed player when a client
  joins, so a late joiner starts with correct state. This is how another
  client learns what someone is holding: the entity row has no weapon field,
  because a value that changes a few times a session has no business costing
  bytes on every entity on every tick.
  And `0x000F` `worn` (own art, 2026-09-30) — `entity_id` is the player whose
  armor changed and `data` is `slot=item` as UTF-8 (`slot` one of `head`,
  `chest`, `legs`, `hands`, `feet`, `back`, `under`; `item` empty when the slot was
  cleared). Phase 29: a skinned instance is `slot=item` | `0x00` | `skin`,
  the same look rule as `equipped`. Broadcast per changed slot, and replayed per worn slot when a
  client joins, exactly like `equipped`. The client resolves the model from
  the item's `asset` in `defs` and hangs it on the wearer's skeleton.
  Slot `hair` (Phase 17) rides the same event with `item` a `hair.<style>`
  id (not an item in `defs`; the client takes the id as the asset): sent
  once, immediately after a character's `spawn` row — on its own socket,
  to every peer, and after the join-time row a later joiner receives —
  and never as a change; a character with `hair.none` sends none. It is
  not an equip slot: an `equip` cmd naming it is `wrong_slot`.
  The character API also accepts `hair.fade`, `hair.waves`, `hair.crop`,
  `hair.high_bun` and `hair.sweep` with the same slot and replay rules.
  Slots `skin` and `suit` (Phase 21) ride it the same way with `item` a
  palette id (`skin.01`..`skin.08`, `suit.<colour>`; art/manifest.json
  `palettes`, not items in `defs`): sent once each, right after the hair
  frame (or the `spawn` row when there is none), in that order — on its own
  socket, to every peer, and after the join-time row a later joiner
  receives — and never as a change. A character always sends both, the
  defaults (`skin.01`, `suit.slate`) included; a guest sends neither. Not
  equip slots either: `equip` naming them is `wrong_slot`.
  And `0x0010` `attack` (mob library, 2026-10-03) — `entity_id` is an NPC
  that has just begun an attack and `data` is `u32 target_id`; or (melee) a
  player whose swing the server accepted, with `target_id` 0. Sent once per
  attack, broadcast, at the START of the wind-up (or on the tick an attack
  with no wind-up lands), so the swing leads the `hit` by `attack_windup`.
  Cosmetic: the client plays the body's `attack` clip once; damage still
  arrives as `hit`/`death` or a projectile. Not replayed at join.
  And `0x0011` `chat` (Phase 20) — `entity_id` is the speaker and `data`
  is `name` | `0x00` | `text`, both UTF-8: the speaker's entity name (a
  character's row name) and the line as the server accepted it (stripped,
  trimmed, 1–200 bytes). Neither part can hold a NUL. Broadcast to every
  connected client, the speaker included; no history, not replayed at join.
  `entity_id` 0 is the server itself, under the name `SERVER`: the countdown
  to a restart (GDD "Restarts"), which the client also shows as a banner.
  Phase 31: `0x0015` `downed` and `0x0016` `channel_end` — layouts in
  "Soft death".

### Soft death (Phase 31)

GDD "Death and the bag". A player (or a humanoid NPC — one with
`headshots`) at 0 health is DOWNED, not dead: the snapshot row carries flag
`0x20`, `health` 0. A headshot kill, or a blast whose overkill exceeds the
victim's max health, skips downed and kills outright. A downed player:

- moves at `0.8` m/s whatever it sends — the client predicts it by sending
  `load` = `3` (downed) in its own input to its predictor; sprint, jump and
  aim are ignored (both sims, t20). The server sets the same load itself;
  the wire `input` has no load field.
- bleeds: the bleed starts at `round(60 s × clamp(1 − overkill / max, 0.25,
  1) × 20)` ticks (15–60 s), does not regenerate, and runs out to death.
  A further hit while downed takes `0.6 s` of bleed per hit point; a
  headshot, or a blast over 100, kills.
- may only send: `inventory`, `skills`, `chat`, party ops, `mission_list` /
  `mission_abandon`, `gather_cancel`, `wield`, and `give_up`. Every other
  cmd is status 3 `{"reason":"downed"}`; `fire`, melee swings, throws,
  `seat_request`, `place` are refused or ignored.

A downed NPC lies still for 8 s and dies (its kill credited to whoever
downed it); ANY hit on it finishes it (credit to the finisher).

**Cmds** (JSON bodies, status per the cmd table; all rate-limited):

- `0x001E` `revive` `{"target": <entity_id>, "item": "<id>"?}` — start a
  channel on a downed PLAYER within 2 m. `item` names a carried consumable
  with `consumable.revive` (`not_owned` / `unusable` otherwise); omitted, the
  best carried one is used (highest `health`), or none: bare hands, 4 s to
  25 %. A medkit is 2 s to 60 %; a stim 1 s to 40 % and the reviver may
  move (`moving`). Result `{"target","seconds","item","health_pct"}` (`item`
  `""` for hands). The item leaves the bag when the channel completes.
- `0x001F` `execute` `{"target": <entity_id>}` — 2 s channel on a downed
  player (PvP must be allowed for both, see "Zones") or a downed NPC.
  Result `{"target","seconds"}`. Completing it kills the target.
- `0x0020` `give_up` `{}` — the downed player dies now. `not_downed`
  otherwise.
- `0x0027` `grab` `{"target": <entity_id>}` → `{"target"}` — takes hold of a
  downed player, whom the server then pulls along; `0x0028` `let_go` `{}` →
  `{}`, always ok ([MOVES.md](MOVES.md) section 6). Refusals of a grab, in
  check order: `downed`, `dead`, `busy` (seated, in a channel, or dragging),
  `self`, status 5, `not_downed`, `wrong_target` (an NPC), `out_of_range`
  (> 2 m), `taken` (somebody else has it). While it drags, a player's `wield`
  and every other cmd but the ones a downed player may send are refused
  `dragging`; `fire` is dropped and `board` answers `invalid`.

Refusal reasons, in check order: `downed` (the actor is), `dead`, `busy`
(seated), `self`, status 5 (no such entity), `not_downed`, `wrong_target`
(revive on an NPC), `out_of_range` (> 2 m), `safe_zone` (execute on a
player without PvP), `busy` (already channelling).

A channel breaks when the channeller moves > 0.5 m (unless `moving`), the
two drift > 2.5 m apart, the channeller is hurt / downed / dies, the target
dies, or an execute's PvP condition stops holding.

**Events:**

- `0x0015` `downed`, BROADCAST, `entity_id` the downed body, `data` 11
  bytes LE: `u16 left` (bleed ticks remaining) | `u16 max` (the bleed it
  started with) | `u32 actor` (the lowest-id player channelling on it, 0
  none) | `u8 channel` (`0` none, `1` revive, `2` execute) | `u16
  channel_ticks` (that channel's total). Sent when it goes down, when a
  channel starts or ends on it, and with `left = max = 0` when it stands up
  or dies (clear the bar). The client counts `left` down at 20 Hz itself.
- `0x0016` `channel_end`, UNICAST to the channeller, `entity_id` the
  channeller, UTF-8 JSON `{"target","kind","reason"}` — `kind` `revive` /
  `execute` / `breach` ("Vehicles"), `reason` `done` / `moved` / `range` / `hit` /
  `downed` / `died` / `gone` / `safe_zone` / `cancel` / `unlocked` / `no_item`
  (what the revive uses up is no longer in the bag).

**The bag.** A player who dies in contested space drops everything it
CARRIES — every inventory stack not referenced by `equipped` (a worn
stackable keeps its whole stack) — as a structure entity (type 9, spawn
data `bag.body` | `0x00` | `<owner name>`, `prop.bag` art, not
solid). ANYONE opens it with `chest_take` (peek) and takes from it with
`chest_take`; `chest_put` into it is `wrong_station`. Emptied, it
despawns; unlooted, it expires after 300 s. Not persisted across a restart.
A death in a safe zone drops nothing. Credits are never dropped. Quitting
while downed in contested space drops the bag too. Quitting in a fight (GDD
"Death and the bag") leaves the body for 10 s, as a lost connection does.

**The bank.** `npc.bank` (an NPC row, verb `Open`) in each safe zone is a
chest: `chest_put` / `chest_take` / peek with `{"structure": <the bank's
entity id>}`, 60 stacks, per CHARACTER (any bank terminal opens the same
one), kept through death and restart. A guest's bank is session-only.

**Zones.** `defs` gains `security`: `[{"zone","security","dir","radius"}]`
sorted by zone id — `security` `safe` / `contested`, `dir` the zone's unit
origin direction, `radius` a safe zone's arc radius in metres (0 for
contested). The small places of the frontier (`research-01` and the like)
are not listed: they are contested, as all open ground is. A point is SAFE when its great-circle distance to a safe zone's
`dir` is within `radius`; everywhere else is contested. PvP damage — shots,
swings, a player's thrown charge — lands only when the attacker AND the
victim stand in contested space on that tick (positions now, never
rewound). Friendly fire is on there: a party is no filter. A player who
hurts another player, or a guard, is an AGGRESSOR for 60 s; `npc.guard`
targets only aggressors standing in a safe zone (in a capital of the frontier the faction's guards do). PvP pays no XP.

No version bump: flag `0x20`, the two events, the three opcodes and the
`security` key were all reserved or additive; an old client ignores them
(it would show a downed body as alive at 0 health).

### Production chain and machines (Phase 33)

**Grade.** Every stackable material, part and component stack may carry
`"grade"` 1–5; absent (or 0) means grade 1 and grade 1 is always written
absent, so nothing before Phase 33 changes on the wire or in the store. Two
stacks of one item with different grades are separate stacks and never
merge. Bodies that move a stackable take an optional `"grade"` (0/absent =
lowest grades first): `shop_sell`, `chest_put`, `chest_take`, `deliver`,
`drop`. `craft` takes an optional `"pick"`: `"low"` (default, spends the
lowest grades first) or `"high"`. A unit's output grade is the floor of its
inputs' quantity-weighted mean grade (ungraded inputs do not count; 1 when
none is graded). A unique output's quality is `clamp(skill term + round(6 ×
mean grade), 1, 100)`, the skill term `10 + (60 × (level − 1) + 49) / 98`
(10 at level 1, 70 at 99). `gather_end` carries `"grade"` when above 1.

**Vendor caps.** A stock row with `daily` sells at most that many units per
character per UTC day: `shop_buy` past it is refused `daily_limit` (nothing
changes); an accepted buy of such a row adds `"daily_left"` to the result;
`shop_list` adds `"daily_left": {"<item>": n}` for every capped row.

**Machines.** A structure whose item has `machine` (smelter, fabricator,
assembler, chem plant) has an input buffer, an output buffer (20 stacks
each, no weight limit) and a queue of up to 20 jobs. `chest_put` /
`chest_take` on it take `"side"`: `"in"` (put's default) or `"out"` (take's
default); a put to `"out"` is `wrong_station`; `side` on anything else is
malformed. Their result adds `"machine"`, the view below.

- `0x0021` `machine` `{"structure": <entity_id>, "action": "peek" | "queue" |
  "cancel" | "link", ...}` — reach and access as `chest_put` (the owner, or
  the owner online in your party):
  - `queue` `{"recipe", "qty": 1–100, "pick"?}`: refused
    `unknown_recipe`, `wrong_station` (not served: the recipe's station,
    tier and skill must be in the machine's lists), `bad_qty`, `locked`
    (below the recipe's level), `queue_full` (20). The job freezes the
    queuer's name (maker), level (quality, channel length) and token.
  - `cancel` `{"index"}`: removes that job; the running unit's held inputs
    go back to the input buffer. `no_job` for a bad index.
  - `link` `{"side": "in" | "out", "target": <entity_id> | 0}`: one linked
    container per side — a chest placed by the machine's owner, or the hold of
    a vehicle they may open, within 6 m. 0 unlinks. Refused `no_target`,
    `out_of_range`, `wrong_station` (not a container), `not_yours`.
  - Result (every action): `{"structure", "item", "jobs": [{"recipe",
    "qty", "done", "maker", "level", "pick"?}], "in": [stacks], "out":
    [stacks], "elapsed_ms", "unit_ms", "stalled"?: "missing_materials" |
    "output_full", "link_in": <entity_id>|0, "link_out": <entity_id>|0,
    "paid"?: {"<skill>": xp}}` — `elapsed_ms`/`unit_ms` are the running unit
    (0, 0 when idle); a link out of reach reads 0.
- Jobs run on wall-clock timestamps: a 1 s server step (and the first step
  after a boot) lands every unit whose time has come, each next unit
  starting where the last ended, so a queue finishes while the owner is
  offline and across a restart. A unit pulls what it still lacks from the
  linked input container (by the job's pick) and every landed unit is
  pushed to the linked output container as far as it fits.
- XP for landed units is owed to the queuer and paid on that character's
  next touch of the machine (any `machine` action or buffer move): `paid`.
  A completed `pick_up` also pays each queuer, online or not, what is still
  owed. The debt is stored before the machine goes; if the store refuses it,
  the pick-up ends `try_again` and the machine stays.
- A machine with anything in a buffer or queue is `not_empty` to `pick_up`.

No version bump: the opcode was reserved and every field is additive (an
old client renders a graded stack as grade 1 and ignores the rest).

## Semantics

- Server ticks at 20 Hz and sends one `snapshot` (full state) or one
  `snapshot_delta` per tick.
- A client sends `hello` on connect; the server replies `hello_ack` with the
  client's `entity_id`, then `terrain`, then includes the entity in snapshots.
  A client must not simulate before `terrain` arrives — it has no ground to
  stand on until then.
- `input` carries **command state with a mode**. The five floats are one
  vector `v[5]` whose meaning the trailing `mode` byte selects; every mode
  uses the same 20 bytes, so the message never changes shape.
- **The mode byte is the LAST field, and it is optional.** Appending rather
  than prepending leaves every other field at the offset it has had since
  Phase 1, and a 24-byte payload is read as mode `0` — so a client that
  predates the byte keeps working. This is the same backward-compatible shape
  as `hello`, whose payload may end after the name.
- Mode `0` is the on-foot layout: `v = [move_x, move_y, look_dir[0..2]]`.
  `move_x`/`move_y` are the wish direction in the body's
  tangent frame, each in [−1, 1] and jointly clamped to unit length;
  `look_dir` is the absolute world-space unit vector the eyes point along —
  not angles, not rates. Mode `1` is the pilot layout: `thrust` ∈ [−1, 1],
  `lift` ∈ [−1, 1] (up along the ship's top), `roll` ∈ [−1, 1], `yaw_rate`/`pitch_rate` ∈ [−`angvel_max`,
  `angvel_max`] rad/s — sanitised (clamped, non-finite → 0) per the GDD
  "Flight model" (Phase 5). Mode `2` is the ground-vehicle layout:
  `throttle` ∈ [−1, 1] (negative reverses), `steer` ∈ [−1, 1] (positive turns
  toward the vehicle's local +X), sanitised the same way per the GDD "Ground
  drive model" (Phase 4); `v[2..4]` are sent as zero and ignored.
- **The mode byte is a declaration, not authority.** The server interprets
  the payload by its own occupancy (one exception, #467: an input of another mode
  does not fly a ship, or the last look on foot would be its lift): a seated driver's input is read as
  ground-vehicle fields (a seated pilot's as pilot fields, Phase 5); an
  on-foot or seated-passenger input is read as on-foot fields, and a seated
  passenger's movement is ignored (the body is composed from the vehicle).
  The client keeps the mode consistent with the occupancy it reads from the
  snapshot (`parent_id`/`seat`).
- `look_dir` is **client-authoritative**: the server takes it as given (after
  normalizing and clamping it away from local up/down per the GDD) rather than
  simulating it. Aim must be instant, so look is never predicted, never
  replayed, and never corrected.
  - It is a vector rather than a `yaw`/`pitch` pair because the world is round:
    there is no global frame for yaw to be measured against that does not have
    a singularity somewhere on the surface. A world-space direction needs no
    frame and stays idempotent under the "latest input wins" rule.
  - **Facing-hold:** facing is the tangent projection of `look_dir`. When that
    projection's magnitude is < `facing_hold` (0.1, ≈ 5.7° from local vertical),
    facing holds its previous value instead of being recomputed — a 1°-clamped
    near-vertical look has too-short a tangent to define a stable azimuth, so
    recomputing would spin the body on mouse jitter. Both ends run this in the
    integrator (GDD "Integrator" step 2).
- **`board` / `disembark` are events, not command state** (Phase 4): processed once,
  in receive order, on the tick they arrive — not idempotent, not replayed.
  `board` is validated server-side (GDD "Seats and occupancy"): the
  requester's body within `board_dist` of the vehicle origin, `seat` one of
  the vehicle's, seat empty. From a seat of the same vehicle it changes to
  that seat (#309); of another one it is `3`. Who may take the controls is
  GDD "Vehicles are things in the world". `disembark` requires the requester to be seated. Every
  request gets a `seat_result`, **unicast to the requester**, granted or
  refused (codes above); the authoritative occupancy change is visible to
  all clients in the next snapshot.
- **A vehicle in the snapshot** (Phase 4/5). The vehicle appears
  every tick with its full rigid-body state (`pos`/`quat`/`vel`, f32). A
  seated body's `entity` carries `parent_id` = the ship's `entity_id` and
  `seat` = the seat index; its `pos`/`quat`/`vel` are the **server-composed
  world transform** (ship transform × the GDD `seat_pos` offset — the local
  transform is the shared GDD table, not wire data): the client renders it
  like a remote body and never re-composes. Unboarded entities and the ship
  itself carry `parent_id = 0`, `seat = 0`.
- `quat` in a body's `entity` carries the body's **full orientation** — facing
  plus which way is up for it, which on a round world differs per player and
  is needed to draw a remote character standing correctly on the far side of
  the planet. Pitch is **not** in the quat — the body stays upright when you
  look down (GDD "First-person body"). Where a remote entity is *aiming* rides
  in `pitch_q` instead, applied to the head and the held weapon only.
- Positions are world-space Cartesian with the planet centre at the origin.
  There is no world boundary.
- An `input` with a float that is not finite closes the connection (protocol
  error), as every malformed payload does.
- `input` is **current command state**, applied one per tick in arrival
  order: the server queues what it receives and each tick applies the oldest
  queued input, holding the last one when none is queued. At most 2 stay
  queued after a tick (older ones are dropped), so jitter is absorbed without
  a stall's burst adding latency. A client sends one `input` per tick.
- `seq` is a per-connection counter the client increments on every `input`
  it sends. The server stores the `seq` of the input it last applied and
  echoes it as `ack_seq` in that client's next `snapshot`. It orders nothing
  — inputs apply in arrival order whatever their `seq`; `seq` exists only so
  the client can replay. Comparisons must be wraparound-safe (`int16(a - b) > 0`), since
  `seq` wraps every ~18 min at 60 Hz.
- `ack_seq` is the only per-client field in `snapshot`. The server encodes the
  snapshot body once per tick and patches those 2 bytes (offset 4) per
  connection. In `snapshot_delta` only the part before `gone_count` is the
  client's own; the rest is encoded once per tick for everybody.
- The client uses `ack_seq` to reconcile its prediction — see ARCHITECTURE
  "Network model".
- **Player identity.** `hello.name` is the display name the client asks for;
  the server sanitizes it and echoes the accepted value as the `spawn.data`
  payload for that entity, so every client learns each character's name exactly
  once, when it appears. Server-side rules: valid UTF-8, trimmed, ≤ 24 bytes,
  control characters stripped, empty replaced with `Player <entity_id>`. Names
  are **not** unique and carry no identity meaning — M1 has no accounts.
  - Sanitizing server-side matters: the name is rendered on every other
    player's screen, so it is untrusted input crossing a trust boundary. The
    client must also render it as text only, never as markup.
  - **The body rides after the name** (Phase 16). A character's `spawn.data`
    is `name`, or `name` `0x00` `body` when its body is anything but
    `char.player` — e.g. `Kade\0char.ubc.f`. A guest and a `char.player`
    character send the bare name, byte-identical to before bodies existed.
    Every player `spawn` carries it: the self spawn, the rows a joiner gets
    for players already in, and the broadcast of a joiner. Sanitized names
    hold no control characters, so the first NUL is unambiguous; a reader
    that stops there reads the name and draws the default body. The body ids
    are GDD "Bodies" (`char.player`, `char.player.f`, `char.ubc`,
    `char.ubc.f`).
- `spawn`/`despawn` are sent to clients as entities enter/leave the world
  (M1: player join/leave, heartbeat timeout). A joining client receives
  `spawn` for every entity already in the world (M1: existing players; M2:
  the ship, which exists from server start — its `spawn.data` is the display
  name, fixed `Ship` in M2).
- Heartbeat: client sends `ping` every 2 s if no other traffic; server
  answers `pong` and drops connections silent for 10 s.
- `ts_ms` is a **client-local monotonic** millisecond value
  (`performance.now()`), not wall-clock epoch — u32 epoch ms would overflow.
  The server never interprets it, only echoes it, so the client gets RTT by
  subtracting from its own clock. No clock sync in M1.
- `terrain` is sent once, after `hello_ack` and before the first `snapshot`.
  The world is a **cube-sphere**: six square grids of surface radii, indexed
  `radii[face · face_grid² + row · face_grid + col]`, each a `u16` decoded as
  `radius_min + r / 65535 · (radius_max − radius_min)` metres from the planet
  centre. Face order is `+X, −X, +Y, −Y, +Z, −Z`. Both ends sample it exactly
  as GDD "Terrain sampling" specifies.
  - **Shared edges are duplicated between adjacent faces and must carry
    identical values.** The server guarantees it; a mismatch is a visible crack
    in the ground and a spot where players fall through.
  - At the GDD's `face_grid` 65 the message is ~51 KB, inside the 64 KiB limit.
    **`face_grid` above 73 overflows a single message** (6 · 73² · 2 = 63,948 B)
    and forces chunking — treat that as the point where this design has to
    change, not as something to discover at runtime.
  - The server sends the field rather than both ends generating it from
    `world_seed` on purpose: identical terrain then costs one message instead
    of a noise function that has to produce bit-comparable results in Go and
    TypeScript.
- `world_seed` seeds client-side decoration only — prop scatter, sky, and
  colour variation. It does not generate collidable geometry; terrain comes
  over the wire.
- Reconnect (M1): connection loss = entity despawns (after heartbeat
  timeout); reconnecting yields a new `entity_id`.

### Snapshots that carry only what changed

`snapshot_delta` (#486) says the same as `snapshot` in a tenth of the bytes. A
client that connects with `?delta=1` gets it instead of `snapshot`, on every host
it comes to; any other client gets `snapshot` as before. One client never gets both.

```
u32 tick | u16 ack_seq | u8 kind | u8 own_count | entity × own_count
| u16 gone_count | id × gone_count | u16 row_count | row × row_count
```

- **`entity`** is the exact 54-byte row: the client's own body, then the vehicle it
  sits in, if any. Prediction compares against these, so they are never rounded. If
  the same id also comes as a `row`, the exact one counts.
- **`kind` 0** builds on the snapshot of `tick - 1`: `gone` are the entities that are
  not in the world any more, the rows are the new and the changed ones, and
  everything else is as it was. A client without the snapshot of `tick - 1` drops the
  message and waits for the next full one.
- **`kind` 1** is a full one: the client forgets what it had. It comes first on every
  stream (so also on arrival at another host), after one that was dropped because the
  client read too slowly, and every 5 s, at another tick for each client.
- **`id`** is a varint: 7 bits a byte, the lowest first, the top bit set while there
  is more. At most 32 bits.

`row` = `id | u8 mask`, then the fields the mask names, in this order. A field that
is not there is as it was, or zero for an entity the client did not have.

| Bit | Field | On the wire |
|---|---|---|
| `0x01` | `pos` | 3 × i24, in 1/512 m (so up to 16 km from the middle of the place) |
| `0x02` | `quat` | 48 bits, below |
| `0x04` | `vel` | 3 × i16, in 1/64 m/s (up to 512 m/s) |
| `0x08` | `parent_id`, `seat` | u32, u16 |
| `0x10` | `health` | u16 |
| `0x20` | `flags` | u8 |
| `0x40` | `pitch_q` | i8 |
| `0x80` | *wide* | not a field: `pos` and `vel`, where present, are 3 × f32 each. For what is too far away or too fast. When it changes, both are sent |

**`quat`**: the component with the largest size is left out, after turning all signs
so that it is positive. The other three, in the order x, y, z, w, are 15 bits each from
bit 0: `round(c × √2 × 16383) + 16383`. Bits 45–46 say which one is missing (0 = x),
bit 47 is set. All 48 bits zero means the quaternion `0, 0, 0, 0`.

So others are shown within 1.7 mm of where the server has them, 1.4 cm/s of their speed
and a hundredth of a degree of their direction. Hits are decided on the server's own numbers and do not change.

### What a player is told of

On a planet with a world file (`pack`) thousands of people live. A player there is told
only of those near enough to be seen. No message is new or different:

- **People, animals, resource nodes, loot and shots** come with a `spawn` (and their
  `equipped` and `worn` events) when they are within 550 m of the player's body, and go
  with a `despawn` when they are more than 620 m away. The snapshots have rows for
  exactly those the player was told of. In a `snapshot_delta` whoever comes into sight
  is a new row and whoever leaves it is `gone`.
- **Players, vehicles, what players have built and a bounty's target** are told to
  everybody, wherever they are, as on every other place.
- At most 24 appear in one tick, the nearest first. After a join or an arrival everybody
  in sight is there before the first snapshot.
- So a `despawn` does not say that something is destroyed, and the same `entity_id` can
  come back with another `spawn`.

Who has no player within 700 m stands still: it does not walk its round, wander or look
for anybody, and carries on when somebody comes. Bleeding out, death and the way back
from it go on. On all other places everybody is told of everything.

### Identity token (Phase 2)

**An account character's token comes from `GET /api/characters`, and changes
with the account's password** (GDD "The door"): the old one is closed `1008`,
as one that never existed. What follows is about guests, on a development
server.

`hello` carries a `token` alongside the display name: an opaque client-generated
string (≤ 64 bytes, printable ASCII) that the client stores locally and reuses
on every connect. The server looks up the `player` row for that token, creating
it with the starting loadout if absent, and the player's credits, inventory and
equipped item come back with it (`docs/ARCHITECTURE.md`, "Persistence").

> **This is not authentication.** The token is a bearer string with no
> verification: anyone who has it *is* that player. It exists so a reconnect
> restores your stuff on a machine you control, and so the seam that real
> accounts slot into exists before there is anything worth stealing. It must
> not be shipped to untrusted players as-is — real accounts are the named
> prerequisite in `docs/ROADMAP.md`, "Deferred".

An empty or malformed token is treated as absent, and an absent token means an
**ephemeral session whose progress is not saved**. The server never generates or
returns a token — handing out a credential over an unauthenticated channel is
exactly the thing this design is trying not to normalise. Generating and keeping
one is the client's job (`crypto.getRandomValues` → `localStorage`).

### `cmd` / `cmd_result` — the reliable channel (Phase 2)

Everything that is a question rather than a continuous control goes through one
pair of messages instead of growing the protocol a message at a time: shops,
inventory, equipping, reloading, and later looting.

- `data` is UTF-8 JSON, **≤ 4 KiB**. Malformed UTF-8, malformed JSON, or an
  oversized body is `status` 2 — never a connection close, because a buggy
  client should not be indistinguishable from a hostile one.
- Every `cmd` gets exactly one `cmd_result`, **unicast to the requester**,
  echoing `seq` and `opcode`. `seq` is a per-connection counter independent of
  `input.seq`.
- `cmd` is **processed once, in receive order, on the tick it arrives** — not
  idempotent, not replayed, not predicted. A client shows the outcome when the
  result arrives; it never assumes success.
- **Rate limited server-side: 10 `cmd` per connection per second, burst 20.**
  Excess gets `status` 4 and is not executed. This is a trust boundary — a
  purchase loop is otherwise free to hammer the store — so the limit is
  enforced regardless of what the client believes it sent.
  It is one budget for every opcode except `chat` (its own, above), checked
  before anything else about the cmd. `board` and `disembark` take from the
  same budget; past it they answer `seat_result` invalid.
- **Limits on what a client sends:** 300 frames per connection per second,
  burst 1500, of all kinds together (defaults chosen, open to review). A game
  sends about 30, and a stalled line can deliver at most 10 s of them at once.
  Past it the connection is closed (protocol error), by the gateway or the host.
- **Every rule is re-checked server-side**, including ones the client also
  checks: interaction range, affordability, item existence, stock. A client
  range check is a UI affordance, never a gate.
- Authoritative side effects (credits, inventory, equipment) are applied by the
  server and reflected in the result body and, where visible to others, in the
  next snapshot.

Bodies per opcode:

| opcode | request | success body |
|---|---|---|
| `shop_list` | `{"npc": <entity_id>}` | `{"stock":[{"item":"weapon.pulse","price":250},{"item":"weapon.pulse","skin":"dune","price":1300}],"buyback":[{"item":"mat.ore.iron","qty":4,"price":12}]}` — `buyback` (Phase 13) is this connection's sales, newest last. Phase 29: a stock row may carry `skin` (the base item sold in that look); a buyback row is the sold stack or INSTANCE (every instance field) plus `price` |
| `shop_buy` | `{"npc": <entity_id>, "item":"weapon.pulse", "qty":1}` — Phase 29: optional `"skin":"dune"` picks that stock row | `{"credits":750,"inventory":[{"item":"weapon.pulse","qty":1,"uid":17,…}]}` — a unique item lands as `qty` new instances, quality 50, no maker |
| `equip` | `{"slot":"primary","item":"weapon.pulse"}` — slot is one of `defs.equip_slots`; an `accessory` item fits `accessory1`/`accessory2`; an empty `item` (and no `uid`) clears the slot (Phase 11.7). Phase 29: `{"slot","uid"}` wears that instance; an `item` naming a unique def picks one: the one already in that slot, else the first not worn elsewhere | `{"equipped":{"primary":{"item":"weapon.pulse","qty":1,"uid":17,…}, …}}` — the WHOLE worn map, every slot; Phase 29: slot → the worn stack/instance object (was slot → item id) |
| `inventory` | `{}` | `{"credits":750,"inventory":[…],"equipped":{…}}` |
| `reload` | `{}` | `{"magazine":30,"reserve":90}` — Phase 32: plus `"reload_time":2` (effective seconds after attachments and Marksmanship) and `"ammo":"ammo.cell"` (the type loaded). The reload is a CHANNEL: every `fire` before `reload_time` has passed is dropped (a weapon switch cancels it). The reserve is the chosen ammo type only: none of it carried = refused `no_ammo`, never another type. Refused `swimming` in deep water, as is a `use` that throws (docs/FRONTIER.md "Water"). A magazine above the current capacity (a magazine attachment came off) is clamped and the surplus goes back to the bag, with no channel |
| `shop_sell` (Phase 12) | `{"npc": <entity_id>, "item":"mat.ore.iron", "qty":4}` — Phase 29: `{"npc","uid"}` sells one instance (refused `equipped` if worn); an `item` naming a unique def sells unworn instances only | `{"credits":762,"inventory":[…]}` — same shape as `shop_buy`; each sold stack/instance becomes a buyback row |
| `gather` (Phase 12) | `{"node": <entity_id>}` | `{"node":1048577,"duration":2.85,"hand":false}` — `hand` (Phase 22) is the bare-hands channel |
| `gather_cancel` (Phase 12) | `{}` | `{}` (refused `not_gathering` if no channel is running) — Phase 22: ends a craft too |
| `use` (Phase 13) | `{"item":"consumable.medkit"}` | `{"item":"consumable.medkit","effect":{"health":100},"cooldown":8}` |
| `craft` (basic bench) | `{"npc":42,"recipe":"recipe.weapon.sidearm","qty":1}` | `{"bench":{"Recipe":"recipe.weapon.sidearm","Units":1,"Duration":8,"Remaining":8,"Queue":[{"Recipe":…,"Units":…,"Duration":…,"Remaining":…}],"Limit":5}}` in seconds. The first object is the oldest order in the table; `Queue` (absent when empty) holds the ones behind it, in order, and `Limit` is how many may be unfinished (5 to 10 according to Construction level). Orders run one after the other: `Remaining` counts to that order's own end, waiting included, and 0 means it is finished and stored. Inventory includes the same private field or null. Inputs for the whole batch are reserved on acceptance. Movement and disconnect do not interrupt the orders. No craft_end events. Refused `queue_full` (`Limit` orders unfinished) and `table_full` (the table holds 40 stacks, finished and on order). |
| `craft` (forge) | `{"npc":43,"recipe":"recipe.mat.ingot.iron","qty":2}` | Same queue rules as a bench, with a separate `forge` field in craft and inventory replies. Collect at any forge with `{"npc":43,"collect":true}`. The reply carries only `forge`. |
| `craft` (collect) | `{"npc":42,"collect":true}` | `{"bench":null,"collected":"recipe.weapon.sidearm","orders":1}` at any reachable basic table. Takes every finished order that fits the bag, each whole or not at all; `orders` is how many, `collected` the recipe of the first, and `bench` what stays in the table (null when empty). The recipes' `xp` lands here. Refused `not_ready` when nothing is finished, or the bag's own reason when nothing fits. |
| `craft` (other stations and hand) | `{"npc": <entity_id> \| 0, "recipe":"recipe.mat.parts", "qty":3}` | `{"recipe":"recipe.mat.parts","qty":3,"duration":1}` — `duration` is ONE unit's seconds × (1 − the recipe skill's `craft_speed` and its synergies), floored at 0.5. Units run back to back: a unit's inputs leave the bag when it starts (the first with this reply), its output and the recipe's `xp` (in the recipe's `skill`) land when it ends, each as a `craft_end` event; a stackable output may land one extra (`craft_extra`, Engineering). Moving 0.5 m, a hit, death, disconnecting or `gather_cancel` ends it, the running unit's inputs returned. Refusals in order: `out_of_range` (a `bench`/`forge` recipe: the NPC must be in reach; status 5 if `npc` names nothing; a `hand` recipe ignores `npc`), `busy` (any channel running), `unknown_recipe`, `wrong_station` (the recipe's `station` is not the NPC's kind, or `npc` 0 for a station recipe), `bad_qty`, `locked` (below `level` in the recipe's `skill`), `missing_materials` (for the first unit), `no_space` (its output, once its inputs are out) |
| `place` (Phase 23) | `{"item":"structure.bench"}` | `{"structure":<entity_id>,"inventory":[…]}` — the structure lands 2 m ahead along the body's facing, on the ground, facing the placer; one leaves the bag. Refusals in order: `unknown_item` (not a `structure` item, or one a site becomes — `structure.dock` is never placed by hand), `not_owned` (none in the bag), `no_account` (a guest — no owning account or no token), `too_many` (5 benches/forges/chests already placed by this character; Phase 24: for a `site.*`, the character already has a site or a dock — one each, and neither counts toward the 5), `no_room` (slope over 15° at the point or 1.5 m out along ±facing/±right; or a structure, NPC, node, target, vehicle, ship or other body within 1.5 m horizontally, or a wall, rock or solid prop within 1.5 m of its surface; or seated/dead. Phase 24: a site's rule is its `site` def — clearance `footprint/2` (3 m for `site.dock`) and slope ≤ `slope_max` (8°) at the centre and `footprint/2` out along ±facing/±right; the placer's own body is not an obstacle — it stands 2 m from the centre, on the pad's edge). Nothing is taken on a refusal |
| `chest_put` (Phase 23) | `{"structure":<entity_id>,"item":"mat.parts","qty":7}` — Phase 29: `{"structure","uid"}` moves one instance whole (`qty` defaults to 1) | `{"inventory":[…],"chest":[…]}` — Phase 30: `structure` may also name a vehicle, whose cargo hold opens like a chest (reach 8 m, `board_dist`; in a safe zone `not_yours` for one that is neither yours nor your party's; refused `too_heavy` when the put would take the hold past the vehicle's `cargo` kg; `pick_up` on a vehicle is `wrong_station`). The hold is part of the vehicle — bag → chest. Status 5 if `structure` names none. Refusals in order: `out_of_range` (aim height 0.6), `wrong_station` (a bench or forge, not a chest), `not_yours` (neither the owner nor the owner online in your party), `bad_qty` (1–1000), `not_owned` (the bag lacks it), `no_space` (the chest's 20 stacks / the item's `stack_max`). An item that leaves the bag entirely is unworn |
| `chest_take` (Phase 23; Phase 30: a vehicle's hold as `chest_put`) | `{"structure":<entity_id>,"item":"mat.parts","qty":2}` — `"item":"", "qty":0` (and no `uid`) is a PEEK (the panel opening): no transfer. Phase 29: `{"structure","uid"}` takes that instance | `{"inventory":[…],"chest":[…]}` — chest → bag. Refusals as `chest_put`, `not_owned` meaning the chest lacks it and `no_space` the bag is full; a peek is subject to `out_of_range`, `wrong_station` and `not_yours` only |
| `pick_up` (Phase 23) | `{"structure":<entity_id>}` | `{"seconds":1.5}` — starts a 1.5 s channel; it ends with event `pick_up_end`. Moving 0.5 m, death, disconnecting or `gather_cancel` breaks it. Status 5 if `structure` names none. Refusals in order: `out_of_range`, `not_yours` (owner only), `busy` (any channel running), `not_empty` (a chest with anything in it), `no_space` (the bag cannot take the item — checked again at the end). Phase 24 DEMOLISH: on an item with `demolish: true` (`site.dock`, `structure.dock`) the reply is `{"seconds":3}` — a 3.0 s channel, same breaks, owner only — and it ends `pick_up_end ok` with nothing added; `not_empty` and `no_space` do not apply (a half-delivered site is demolished with what it holds) |
| `deliver` (Phase 24) | `{"structure":<entity_id>,"item":"mat.plate.steel","qty":60}` — `"qty":0` is a PEEK (any `item`, `""` is usual): nothing moves | `{"bill":[{"item":"mat.plate.steel","qty":0},{"item":"mat.wiring","qty":24},…],"pct":55,"inventory":[…]}` — bag → a building site's bill. `bill` is every line's REMAINING count in the def's order, zeros included; `pct` the completion percent (the row `health` rule). qty is clamped to min(qty, the line's remaining, carried). Status 5 if `structure` names none or is not a `site.*`. Refusals in order: `out_of_range` (aim height 0.6), `not_yours` (neither the owner nor the owner online in your party), `bad_qty` (outside 0–1000), `not_wanted` (the item is not in the bill, or its line is already full), `not_owned` (none carried). An item that leaves the bag entirely is unworn. On the LAST unit the site becomes its `site.becomes` in place: same `entity_id`, `despawn` then `spawn` (type `0x0009`, data `structure.dock\0<owner>`) broadcast, its stacks cleared, and the deliverer of that unit earns Construction XP `floor(Σ item value × qty over the whole bill / 2)` (1580 for `site.dock`; a `skill_xp` event as usual). The reply to that cmd reads `pct` 100, every line 0 |
| `repair` (Phase 30) | `{"uid":17,"station":<entity_id>}` — one instance, at a workbench (the NPC bench or a placed `structure.bench`) | `{"item":{<the instance>},"cost":{"item":"mat.plate.steel","qty":2},"inventory":[…]}` — `dur` back to full, `dur_max` lowered by `max(1, round(dur_max × 0.03))`, `cost` (the item's `repair` material × `ceil(qty × (dur_max − dur)/dur_max)`, at least 1) gone from the bag. Refusals in order: status 2 no `uid`; status 5 `station` names no NPC or structure (a vehicle is none); `out_of_range` (the craft reach); `wrong_station` (not a bench); `not_owned` (no such uid in the bag, worn included); `not_repairable` (no `repair` in defs); `full` (nothing to repair); `missing_inputs` (short of the material — the body carries `cost` too). A worn instance is repaired in place; the next `gear` event carries the new numbers |
| `loot` (`0x0026`) | `{"target":<loot entity id>,"action":"view"}`, `"take"` with zero-based `slot` and expected `item`, or `"all"` (legacy default) | Within 1.5 m on foot, view previews without transferring. Take requests one stack. Replies include target, remaining contents, inventory, equipped, collected unit count, items (item id to quantity granted) and remaining (bool). Refusals include gone, busy, out_of_range, changed and no_space. Refresh on changed. NPC drops use one type 6 spawn with data `item id NUL NPC archetype NUL victim id (decimal)` and the death orientation. Loose drops keep the plain item id. |
| `drop` (Phase 29) | `{"uid":17}` — one instance — or `{"item":"mat.parts","qty":5}` — a stackable | `{"inventory":[…],"equipped":{…},"drops":[<entity_id>…]}` — what left the bag lies on the ground 2 m ahead along the look (projected level), as loot (`spawn` type `0x0006`, data the item id), carried WHOLE: picking it up gives back the same instance. Pickup is locked for 1 s after dropping. A dropped worn instance is unworn. Refusals: `not_owned` (no such uid / not enough), `bad_qty` |
| `emote` (#496, `0x0029`) | `{"id":"dance"}` — `dance`, `yes`, `no`, `fold_arms`, `talk` or `phone` | `{}`, and an `act` of kind 6 to everybody, the sender too ([MOVES.md](MOVES.md) "Emotes"). The server keeps nothing. Refusals: `unknown`, `downed`, `dead`, `busy` (seated, or in a channel) |
| `pledge` (#547, `0x0030`) | `{"npc":<entity_id>,"join":true}`, or `false` to leave | `{"faction":"league","standing":{"compact":0,"league":0,"assembly":0}}`, a `standing` event, and `worn` to everybody. Both keys must be there (else status 2). Refusals in order: `wrong_npc` (no recruiter), `out_of_range` (3 m, or seated); leaving: `wrong_npc` (another faction's recruiter, or no faction to leave); joining: `already` (a member, of this or another), `standing` (below 0 with it), `too_soon` (24 h since the last one was left) |
| `freight` (#547, `0x0031`), `draw` (`0x0032`), `respawn_at` (`0x0033`), `faction_store` (`0x0034`) | [FRONTIER-WAR](FRONTIER-WAR.md) "On the wire" | the same. Refused `no_war` where there is none |
| `mod` (Phase 32, `0x0022`) | `{"weapon":<uid>,"slot":"optic","attach":<uid>}` fits the bag attachment into that slot of the bag weapon (worn or not); `{"weapon":<uid>,"slot":"optic","strip":true}` takes it back out. Exactly one of `attach` / `strip` (else status 2) | `{"inventory":[…],"equipped":{…},"weapon":{<the weapon instance>},"stats":{<the effective weapon table>}}` — a fitted attachment LEAVES the bag and lives in the weapon's `mods` (whole: uid, quality, dur, maker, plus `"slot"`); stripping puts the same instance back. `stats` is the server's fold (`sim.FoldWeapon`): the weapon table's keys plus `spread_hip`, `sound_radius`, `ads_time`, `zoom` (absent = none), `no_flash`, `laser`. Allowed anywhere; a held gun's change is broadcast as `equipped`. Refusals in order: `downed`, `busy` (any channel), `dead`, `not_yours` (either uid not in the bag, or not a weapon / an attachment), `no_slot` (the weapon has no such slot, or the attachment is for another one), `wrong_class` (the attachment's `fits` lacks the weapon's `family`), `occupied`; strip: `not_yours`, `no_slot`, `empty` (nothing fitted there), `bag_full` (no free bag slot for it) |
| `ammo` (Phase 32, `0x0023`) | `{"weapon":<uid>,"type":"ammo.cell.ap"}` | as `mod`. The weapon loads that type from now on (its `ammo`; the standard round is stored as absent). On the HELD gun the magazine is unloaded into the bag (its rounds of the old type) and left empty: the next `reload` loads the new type. Refusals: `downed`, `busy`, `dead`, `not_yours`, `wrong_ammo` (not the weapon's `ammo_item` nor an ammo whose `ammo.base` it is) |
| `chat` (Phase 20) | `{"text":"over here"}` | `{}` — refusals: status 3 `{"reason":"empty"}` (nothing left after strip + trim), status 2 (over 200 bytes after the strip), status 4 (the chat bucket: burst 3, 1 per s) |

A refusal (`status` 3) carries `{"reason":"<machine-readable code>"}` — e.g.
`insufficient_credits`, `out_of_range`, `unknown_item`, `no_stock`,
`magazine_full`, `no_ammo`, `locked` (a `shop_buy` below the item's
`unlock_requirements` level, GDD "Skills"; Phase 12: also a `gather` below
the node's `level` or a `craft` below the recipe's). Phase 12 adds
`unsellable`, `equipped`, `not_owned`, `bad_qty` (`shop_sell`); `busy`,
`no_tool`, `depleted`, `no_space` (`gather`); `not_gathering`
(`gather_cancel`); `unknown_recipe`, `missing_materials` (`craft`).
Phase 22 adds `wrong_station` and `busy` (`craft`).
Phase 23 adds `no_account`, `too_many`, `no_room` (`place`); `not_yours`,
`wrong_station` (`chest_put`/`chest_take`); `not_yours`, `not_empty`
(`pick_up`). `craft`'s `npc` may name a placed structure: a bench or
forge serves its `station` to anyone, a chest is `wrong_station`.
Phase 24 adds `not_wanted` (`deliver`; with `not_yours`, `not_owned`,
`bad_qty`, `out_of_range`), and `too_many` on a second site. A
`structure.dock` serves station `dock` to anyone (`recipe.vehicle.rover`,
`recipe.ship.v1`); a site serves none (`wrong_station`), and is no chest
(`chest_put`/`chest_take` → `wrong_station`). A recipe whose
`output` is `{"vehicle": "<id in vehicles>", "qty": 1}` makes a vehicle
(#309): it is the maker's and stands in front of the dock it was made at,
5.5 m from its centre along its forward (its local +Z, which points back
toward where the placer stood), walkable-retry at +2 m steps, skipping any
spot within 6 m of another vehicle, facing away from the dock. `craft` is
refused `too_many` for somebody who owns five.
Phase 29 adds `try_again` (a unique item could not be given a uid —
the store's uid block was unavailable; nothing moved).
Phase 13 adds `unusable`, `dead`, `no_effect` and `cooldown` (`use`; a
`cooldown` refusal carries `"ready_in": <s>` beside the reason) and
`no_buyback` (`shop_buyback`). The
client maps codes to text; the server never sends prose for display.

### Item instances (Phase 29)

Every `inventory`, `chest`, `equipped` and buyback entry is one of two JSON
shapes:

- a STACK (a stackable item — materials, ammo, consumables, mods):
  `{"item":"ammo.cell","qty":90}`;
- an INSTANCE (an item with `unique: true` in `defs`): `{"item":"weapon.pulse",
  "qty":1,"uid":17,"quality":63,"dur":100,"dur_max":104,"maker":"Kade",
  "skin":"dune","mods":[]}` — every field always present (`maker` and `skin`
  may be `""`). One bag slot each; several of one def may be carried.
  Phase 32: `mods` holds a weapon's fitted attachments, each a whole
  instance (all of the fields above, its own `mods` `[]`) plus
  `"slot"` (`optic` \| `muzzle` \| `underbarrel` \| `magazine`); a weapon
  that loads a special ammo type carries `"ammo":"ammo.cell.ap"` (absent =
  its `ammo_item`). The weapon carries them through every move, store,
  bank, bag drop and restart; its weight includes theirs.
  Loop defaults (2026-12-20): a weapon instance with shots or swings since
  its last durability point carries `"uses":N` (absent = 0; 50 shots or
  10 swings take a point). It is saved with the instance, so the count
  survives a reconnect, a restart and a trade.

A list of entries (`inventory`, `chest`, a machine's `in`/`out`, a drop's
`drops`) is always a JSON array: an empty bag is `[]`, never `null`
(integration 2026-12-20; before it, a character with nothing carried got
`"inventory": null`). Readers should still treat a missing or null list as
empty.

`uid` is a signed 64-bit integer, unique per item for the life of the world:
positive from the store's sequence, negative on a server with no database
(process-local, never saved). `quality` is 1–100: shop and loot instances
are 50; a crafted one is `min(100, 25 + round(75·(L−1)/98))` (half up) for the recipe
skill's level L (25 at level 1, 100 at 99), its `maker` the crafter's
character name. Weapon damage and armor class / resist are scaled by
`f(q) = 1 + 0.15·(q − 50)/50` (0.85 at 1, 1.0 at 50, 1.15 at 100), rounded,
at least 1; `dur_max` is `round(item dur_max × f(q))`. Phase 30: hits wear armor
and firing / swinging wears weapons (`repair` restores; the `gear` event
reports). Tiers for display: Crude 1–20, Standard
21–40, Fine 41–60, Superior 61–80, Masterwork 81–100.

A command that acts on one instance names its `uid`; the id forms stay for
stackables (and, for a unique def, pick an instance as each row says).

### `defs` — the data the client needs (Phase 2)

Sent once, **after `terrain` and before the first `snapshot`**. UTF-8 JSON: the
item table, weapon rule tables, entity-type hitboxes and max health, the
interactable metadata for the zone, and (Phase 11) the skill roster with its
per-level efficacy rates and the declared synergies, so the K panel's
tooltips run the server's own arithmetic. It is the server's own `server/data/`
content, filtered to what a client needs to render and predict.

The server mesh adds, additively, `system: [{id, name, origin, radius?, leave?, enter?, stations?, closed?}, …]`:
where the places lie (metres, one frame for all of them) and how far from its
centre a ship leaves or enters one. `closed` (`closed`, `hot`) is why no ship
enters it, as in `transfer` `refused`: a planet to come, or the sun. It has no
`leave`. A client draws it and stops its own ship at the border.
`stations: [{id, name, faction?, pos, half, height, arrive, pads, solids}, …]` are orbital
stations (`docs/SERVER-MESH.md` "The station", `docs/WORLDS.md`): the middle of the
floor in the place's coordinates, the floor's half size (x, z), the height of
the hangar, where a body stands (x, z), where ships park (x, z), and its boxes
as `[x, y, z, half x, half y, half z]` from the middle of the floor. The floor lies across the
line from the place's middle through `pos`; x is to its east and z to its north. In open space the client
takes its colliders from here, and the `colliders` frame that lists the
same boxes may be ignored. A station over a planet has its boxes in that planet's
`colliders` alone, and no `solids` here. It may also have `floors: [[x, z, half x, half z], …]` (more floors at the height of the
deck, which both simulations have to know), `pieces: [{name, asset, at, yaw}, …]`, `lights: [[x, y, z, range, strength], …]`,
`model` (an asset id: the hull, when it is not the faction's station) and `boards: [[x, y, z, yaw, width], …]` (the shuttle's times)
(what the client draws; `docs/WORLDS.md` "Stations").

Phase 11.7 adds, additively: `equip_slots` (the ordered slot set the character panel draws and `equip` validates against), `inv_slots`, and per item `desc`, `armor:{value}`, `weapon:{damage,fire_interval,magazine,max_range,…}` for tooltips and the stats block.

Phase 30 REPLACES `armor:{value}` with `armor:{zones?, class, resist:{kinetic,energy,explosive,thermal,corrosive}, weight_class}` (`zones` absent = the slot's own: head→head, chest→torso+arms, hands→arms, legs and feet→legs; `weight_class` light/medium/heavy), and adds per item `weight` (kg, every item), `carry` (kg of capacity a worn pack adds), `cargo` (kg a vehicle item's hold takes), `repair:{item,qty}` (a full repair's material), and `damage_type` + `pen` on every `weapon`, `melee` and `throw` table. A client that read `armor.value` must move to `class`.

Phase 28 adds, additively, per weapon table: `spread_ads` (cone multiplier
while aiming; default 0.25 when the data omits it), `headshot_mult` (damage
multiplier on a headshot; default 2.0) — both always present in `defs`, the
server fills the defaults — and the client-side recoil numbers the server only
passes through: `recoil_v` (deg of muzzle climb per shot), `recoil_h` (deg,
max random left/right per shot), `recoil_first` (multiplier on a burst's first
shot), `recoil_recover` (deg/s the view settles back once firing stops),
`recoil_ads` (multiplier while aiming); absent recoil keys mean 0 (no recoil).
`spread_base`/`spread_max`/`spread_per_shot`/`spread_decay` were always in
the table; they are the HIP cone. `entities.player` and an NPC archetype may
carry `headshots: true` (server-side only for archetypes; not in `npcs[]`).

Phase 12 adds, additively: `nodes` (the `nodes.json` table — `id`, `name`,
`asset`, `skill`, `level`, `tool`, `channel`, `yields`; the client draws
prompts, models and the locked/no-tool hint from it), `recipes` (the
`recipes.json` table verbatim), `constants.sell_rate`, and per item
`value` (absent = unsellable) and `supersedes` (on a tool). `npcs[]`
gains the workbench with `verb: "Use"`.

Phase 22 adds, additively: per recipe `skill` (a `skills` id), `station`
(`hand` \| `bench` \| `forge`) and `seconds` (one unit's channel before
efficacy); per item `gather_mult` (a tool's channel multiplier, absent =
1); per NPC `kind` (absent for none — `bench`, `forge`, `shop`, … — the
station panel filters recipes by it); the skills roster's
`craft_speed` efficacy kind.

Phase 23 adds, additively: items of kind `structure` (`structure.bench`,
`structure.forge`, `structure.chest`) with per item `station` (`bench` \|
`forge`; absent for a chest) and `verb` (the prompt's word, `Use` /
`Open`); `entities.structure` (hitbox for interaction; `asset` empty —
each structure's asset is its item's).

Phase 24 adds, additively: per item `demolish` (true: `pick_up` is a 3 s
demolish that returns nothing) and `site: {becomes, footprint, slope_max,
bill: [{item, qty}…]}` (a building site — `site.dock`, verb `Deliver`);
`structure.dock` (station `dock`, verb `Use`); recipes at station `dock`. Both
`site.dock` and `structure.dock` draw `prop.dock` (solid as its pad box,
x,z ∈ [−3, 3], y ∈ [0, 0.25]).

Phase 13 adds, additively: per item `consumable: {heal, cooldown}`,
`ability: {id, range, cooldown}`, `mod: {damage, magazine, max_range,
falloff_start, falloff_end}` (each key optional, a delta), and `mod`
in `equip_slots`. Nothing about the hotbar is on the wire.

Phase 29 adds, additively: per item `unique` (true for weapons — melee
included — armor, tools, gadgets, accessories and vehicles: each one carried
is an INSTANCE, below), `dur_max` (absent = 100) and `skins: [{id, name,
asset, rarity, value, desc}]` (a look worn by an instance of that item;
`weapon.pulse` → `dune`, `weapon.smg` → `frost` — the old items
`weapon.pulse.dune` / `weapon.smg.frost` are gone); per recipe `output.skin`
(the output instance's skin); top level `planet: {id, name, radius, seed}`
(the world's planet: `haven`, radius 1500).

Playtest 2026-12-20 adds, additively: `constants.time_scale` (the server's
`SA_TIME_SCALE`; absent = 1, as in prod): channels, machine jobs and node
respawns run at that multiple of their length, so a client's depleted-node
countdown multiplies the node's `respawn` by it.

The client **must not fire, predict damage, or draw an inventory before `defs`
arrives** — the same rule as `terrain`, for the same reason: it has no data to
do it with. One source of truth, shipped, rather than a copy of the same JSON
checked into the client.

The manufacturing catalog pushed Frontier past 128 KiB. The single
`defs` frame now has a 256 KiB limit. Deploy matching clients and gateways.
Recipes can additionally carry `specialist` (industry skill ID) and `rank`
(minimum skill level). Both gates apply when starting production only.
Phase 33 adds, all optional: an item's `tier` (`raw` | `refined` | `part` |
`component`; absent = a final item), a machine item's `machine`
`{"serves":[stations],"tiers":[...],"skills":[...]}`, a recipe's `tier`
(`refined` | `part` | `component` | `final`), a stock row's `daily` (a cap
per character per UTC day), and new recipe stations `smelter`, `fabricator`,
`assembler`, `chemplant`.

### `fire` — shooting (Phase 2)

`fire` is an **event**: processed once, in receive order, on the tick it
arrives. Not command state, not idempotent, not replayed.

- `seq` is the `input.seq` in effect when the client pulled the trigger. It
  correlates the shot with the input stream and, with the server's own RTT
  measurement, tells the server how far to rewind.
- `dir` is the world-space unit aim vector. Non-finite or non-unit values are
  rejected (the shot is dropped, no event).
- **The origin is never client-supplied.** The server uses its own recorded eye
  position for that shooter at the rewound tick. A client that could name its
  own muzzle position could shoot from anywhere on the planet.
- **Rewind is bounded by the server's measurement, not the client's claim.**
  The server rewinds candidate targets by `staleness + RTT/2 + interp_delay`,
  clamped to `[0, 500] ms` (GDD "Lag compensation" has the derivation). Every
  term is server-observed: the RTT is its own measurement, and `staleness`
  comes from the tick the server itself chose to run that `seq` on. Naming an
  ancient `seq` buys nothing but the clamp. A client cannot ask for more.
- **The client owes `interp_delay` back.** The rewind above assumes the shooter
  was rendering remote entities at `serverClock − interp_delay`, on a clock
  synchronised to the server's. A client that instead renders a fixed offset
  behind local packet arrival sits a whole one-way trip further into the past
  than the server rewinds to, and will miss every moving target. See GDD "Lag
  compensation".
- Cadence is enforced server-side from the weapon's rule table with one tick of
  tolerance; an early shot is dropped, not queued. Ammunition is likewise
  checked and decremented server-side.
- **With a melee weapon in hand a `fire` is a swing** (GDD "Melee"): cadence
  from the weapon's `interval` (one tick of tolerance), no ammunition, no
  rewind. Every damageable world entity whose capsule comes within `range`
  of the swinger's chest and inside `arc` degrees of `dir` (flattened onto
  the ground; `arc` 360 is all round) takes `damage`. Broadcast: `attack`
  (target 0) always, `hit`/`death` per body touched; never `shot fired`.
  Players are not hit (no PvP). Not from a seat.
- A resolved shot produces broadcast `event`s — `shot fired` always, `hit` and
  `death` when applicable — so every client draws the same tracer and the same
  outcome. There is no `fire_result`: the shooter learns what happened from the
  same events as everyone else.

`event` payloads (binary, little-endian, following the `event` header):

| event | `entity_id` | `data` |
|---|---|---|
| shot fired `0x0002` | shooter | `f32 origin[3]` \| `f32 dir[3]` \| `f32 dist` (to what it hit: a target, a wall, else the weapon's range) |
| hit `0x0003` | victim | `u32 shooter` \| `f32 point[3]` \| `u16 damage` \| `u16 health_after` \| `u8 flags` (Phase 28, optional) |
| death `0x0004` | victim | `u32 killer` (0 = none) |
| equipped `0x0006` | the player | item id, UTF-8 (empty = nothing equipped); Phase 29: `item` \| `u8 0x00` \| `skin` when skinned; Phase 32: then `u8 0x01` \| the fitted attachment ids, comma-joined in slot order (optic, muzzle, underbarrel, magazine) when any are fitted — a change of fitted parts on the held gun is a new `equipped` |
| explosion `0x0001` | thrower | `f32 pos[3]` \| `f32 radius` \| item id, UTF-8 |
| attack `0x0010` | attacker | `u32 target` (0 = a player's melee swing) |
| chat `0x0011` (Phase 20) | speaker | `name` UTF-8 \| `u8 0x00` \| `text` UTF-8 (1–200 bytes) |

**`hit` flags (Phase 28).** A player's hitscan `hit` is 21 bytes: the 20 above
plus a trailing `u8 flags`, bit `0x01` = headshot (GDD "Headshots"; the damage
already includes `headshot_mult`). A decoder MUST read a 20-byte `hit` as
flags 0 (and tolerate bytes past 21 for later flags).

**Phase 30 (GDD "Armor and damage").** EVERY `hit` is now 21 bytes — hitscan,
projectile, melee swing, NPC blow, blast — and the flags carry armor's verdict:
`0x02` armored (the zone hit had a guard of class > 0), `0x04` stopped (the
strike's pen was below the guard's class: resist counted in full and the
class gap cut it further; clear on an armored hit = penetrated), bits 4–6
(`(flags >> 4) & 7`) the zone: `0` unknown, `1` head, `2` torso, `3` arms,
`4` legs, `5` spread (a blast, split over every zone; armored/stopped then
describe the torso share). `0x08` and `0x80` stay reserved, sent 0. `damage`
is after armor. No version bump: the bits were reserved and a Phase 28
decoder ignores them.

### `gear` event (Phase 30)

`0x0014` `gear`, UNICAST to its player (`entity_id` the player), UTF-8 JSON:

```json
{"kg":39,"cap":40.3,"load":0,"sprint":0.88,"heaviest":"heavy",
 "zones":{"head":{"class":4,"resist":{"kinetic":0.45,…},"item":"armor.helmet.bulwark","uid":4,"slot":"head"},
          "torso":{…},"arms":{…},"legs":{"class":0}},
 "inventory":[…],"equipped":{…}}
```

`kg` is everything carried (bag and worn; a vehicle's hold weighs nothing),
`cap` = 40 + 0.3 × Athletics level + any worn `carry` (a pack), `load` `0`
free / `1` over `cap` (no sprint, speed × 0.75) / `2` over 1.5 × `cap`
(cannot move or jump). The client feeds `load` to its movement predictor as
`Input.Load` — the server's step applies the same rule. `sprint` is the
heaviest worn weight class's sprint multiplier (light 1, medium 0.95, heavy
0.88), applied on top of Athletics. Each zone is the best guard covering it,
as worn: `class` and `resist` already scaled by quality and wear (below half
durability they fall linearly to half at 0; resist capped at 0.8). Sent at
join, after any cmd that changes the bag or the worn set, and when wear
lands — wear is batched, at most one event per 0.5 s, and only when the
body differs from the last one sent. `inventory` / `equipped` are the
`inventory` cmd's shapes with the instances' current `dur`.

### `colliders` — static world geometry (Phase 2)

Sent once, after `terrain` and before the first `snapshot`. The list is
**world-space** and absolute: the server composes it at load from zone files
authored in a local tangent frame, so neither the client nor the sim ever does
that composition (GDD "Static colliders").

- Both sims resolve against this exact list, in the exact order the GDD
  integrator specifies. A mismatch is a player standing inside a wall on one
  screen and outside it on the other.
- Rock props remain client-scattered and **non-collidable** — they are not in
  this list and the server does not know about them (ARCHITECTURE, "Client").
  Anything the player must not walk through is authored into a zone file.
- One message, 42 B per collider: **6,000 colliders is the cap**, inside the 256 KiB
  a server may send at once (1,560 up to 2026-12, when a capital with its launch yard and a
  station with a hall and a pier went past it).

## Terrain sampling (pinned — both ends implement this exactly)

The radius field is consumed identically by the server generator, the server
sim, and the client (mesh + sim). A mismatch sinks a player under the ground
at specific cube-face edges, so the exact mapping is pinned here rather than
left to the GDD's prose.

- **Face.** For a normalized direction `d = (dx, dy, dz)`, the face is the
  axis of largest magnitude; exact ties resolve to the earlier face in
  `+X, −X, +Y, −Y, +Z, −Z`.
- **(u, v).** Divide the two non-dominant components by the dominant magnitude,
  keeping world order: `+X/−X → (u, v) = (dy, dz)`; `+Y/−Y → (dx, dz)`;
  `+Z/−Z → (dx, dy)`. Each lies in `[−1, 1]`.
- **Grid index.** `col = (u + 1) / 2 · (face_grid − 1)`;
  `row = (v + 1) / 2 · (face_grid − 1)`; bilinearly interpolate over the four
  surrounding cells of `radii[face · face_grid² + row · face_grid + col]`.
  Equivalently, `radii[face][row][col]` is the radius of the surface point on
  face `face` whose direction sets the non-dominant axes to
  `2·col/(grid−1) − 1` (first) and `2·row/(grid−1) − 1` (second), with the
  dominant axis as the face normal, then normalized.
- **Normal / slope.** Use the GDD "Terrain sampling" finite-difference formula
  verbatim (same `normal_eps` on both ends).

## The supply war (#547)

The message `war` (`0x001B`), the event `0x0020` `standing` and the commands `0x0030` `pledge`,
`0x0031` `freight`, `0x0032` `draw`, `0x0033` `respawn_at` and `0x0034` `faction_store` are in
[FRONTIER-WAR.md](FRONTIER-WAR.md) "On the wire", with what each is refused for.

## Vehicles (#309)

A vehicle is no item. `defs` has the kinds in `vehicles` (the rows of
`server/data/vehicles.json`); the first part of a vehicle's `spawn` is the id of
its row, the second its owner's name, the third `shared` or `loaner` for a public
one. When the owner changes, `despawn` and
`spawn` are sent again with the same `entity_id`.

- Event `0x0018` `vehicles`, to the owner only, on joining and on every change:
  all of theirs, in every place (on the mesh those of another host's place follow
  within a second),
  `[{"id","def","entity","place","state","port","kg","pos","locked","auto"}]`. `state` is
  `world`, `away` or `towed`; `entity` is there only for one in the world; `pos`
  is the last saved position, and absent for a towed one. A towed one is stored at
  `port`; without a port it stands at the place's when its owner comes. `kg` is the
  weight in its hold, absent when empty. `locked` is the
  lock now, `auto` whether it locks itself behind the last one out. A stranger is not told
  that a vehicle is locked: they find out by trying.
- Event `0x0019` `vehicle_taken`, to the old owner, at once or when they next sign
  in: `{"id","def","by"}`, `by` the name of who took it.

- `defs` has the ports of every place in `ports`:
  `[{"id","name","place","main","zone","station","pads","kiosks"}]`, a spot being
  `{"no","at":[x,z],"height","yaw"}` ([HANGARS](HANGARS.md) "Ports and pads").
- Cmd `0x002A` `vehicle_fetch` and `0x002B` `vehicle_store`, events `0x001E` `lift` and
  `0x001F` `port`: [HANGARS](HANGARS.md) "Wire".
- Event `0x0020` `standing` (#547), to one player on joining and whenever it changes:
  `{"faction":"league","rank":25,"standing":{"compact":0,"league":31,"assembly":-4},"left":0}`.
  `faction` is `""` for none, `rank` the standing it begins at (0, 25, 50, 75), `left` when
  the last faction was left, Unix seconds. Sent everywhere, not only on the frontier.
- Event `0x000F` `worn` has a slot `faction` too: `faction=league`, `faction=` for none.
- And a slot `lamp`: `lamp=on`, `lamp=` for off (#742). It is a flashlight on foot and the headlights
  of the vehicle in whose control seat its owner sits. Told like the looks: at a switch, to who
  joins, and across a border. Nothing is stored.
  To everybody when it changes, and after a player's `spawn` with their other looks when
  they have one. It is no piece of clothing, and a client that does not know it hangs nothing.
- Event `0x0021` `load`: `u16 supply | u16 raw`, the cases of freight in the hold of the vehicle
  `entity_id`. To everybody who sees it, right after its `spawn` if there are any, and within 0.3 s of
  every change; `0, 0` is an empty one. For a truck of the supply war that is being loaded it counts up, over the
  45 s before it leaves, though its hold has them all. What else is in the hold is not told. Visual only: a client
  that does not know it draws an empty bed.
- Event `0x0022` `clock` (#742): `{"at":1798272000.25}`, the servers' Unix seconds, to each player
  on joining and on arriving in another place, before the rows, and every 60 s. A planet of
  `defs.system` with `"day":{"length":5400,"pole":[x,y,z]}` stands by it as
  [SOLAR-SYSTEM](SOLAR-SYSTEM.md) "How a place turns" says. A client that does not know it sees
  every planet stand still, and is out of place at a border of one that turns.
- Event `0x001D` `drag`, to everybody in the place and to who joins: `entity_id`
  drags the player in `data`, `u32 target`; 0: it has let go.
- Event `0x001C` `act`, to everybody in the place: `entity_id` does something its row
  does not say. `u8 kind | u16 ticks | bytes detail` (UTF-8 to the end). `kind`: 0 stop,
  1 reload, 2 throw, 3 use, 4 work, 5 reach, 6 emote; when each is sent and its `detail`:
  [MOVES](MOVES.md) "Shown actions". Visual only, not replayed to who joins later; an
  unknown kind is ignored.

- Event `0x001B` `ferry`, once for each line of the shuttles, to everybody in the
  place on joining and at every change ([SHUTTLE](SHUTTLE.md)):
  `{"line","vehicle","state","tick","cases","leg","end","next","name","stops"}`. `line` is its id,
  `vehicle` the row it flies, which no other line does. `boarding`:
  the shuttle stands here and leaves at `tick`, its ramp shuts 4 s earlier;
  `away`: it lands at `tick`. Ticks are the
  snapshot's. `cases` is how much freight it shows (0 to 6), `leg` the seconds
  from one landing to the next one at the other end.
  `end` is where it stands or lands at `tick` (absent: 0, the port; 1: the far end), `next` the
  tick it lands at the other one. Both ends are always on this host (#742).
  `name` is the far end's, `stops` where the shuttle stands at the port and there,
  `[[x,y,z],[x,y,z]]` in this host's coordinates: its instruments point at them.
- `board` on the shuttle: the crew's seats answer `occupied`, any seat `locked`
  once the ramp is shut. `disembark` with the ramp shut answers `invalid`. The
  server may send a `seat_result` nobody asked for: it sat somebody down who stood
  in the cabin, or put a passenger down who cannot cross.
- Cmd `0x0024` `vehicle_lock` `{"vehicle":<entity>,"locked":bool,"auto":bool}`, each of
  the two only if it changes, at least one: the owner's, from a seat or within 8 m.
  Reply `{"locked","auto"}`. Refused `out_of_range`, `not_yours`, `no_lock`.
- Cmd `0x0025` `vehicle_breach` `{"vehicle":<entity>,"uid":<the breach kit's>}`: starts to
  break in. Reply `{"seconds","inventory"}`, the bag with the kit worn. Refused, in this
  order: `out_of_range` (3 m from the hull), `safe_zone`, `not_locked`, `yours` (your
  party's too), `busy` (seated, dead, another channel runs), `in_progress` (somebody else
  is at it), `not_owned`, `no_tool` (not a kit), `broken` (worn out). `gather_cancel`
  ends it. The end is `channel_end` with kind `breach`.
- From outside, `board` of a locked vehicle answers `4` for every free seat, and its hold is
  refused `locked`, to all but its owner and their party.
- Event `0x001A` `vehicle_alarm`, `entity_id` the vehicle, JSON. To everybody in the
  place `{"state":"on"|"off","def","entity"}`, from the start of a break-in to 20 s after
  it, `on` also to whoever arrives meanwhile. To the owner and their party, wherever they
  are, one of its own at the start and the end of an attempt:
  `{"state":"on"|"opened"|"failed","def","id","place","pos","owner"}`, with `entity` if it
  is in the world they are in, and `ago` (s) if it waited for them. An owner who was
  offline gets the last one of each attempt, their party none older than 2 minutes.

## Versioning

`client_ver` / `server_ver` are u16 protocol versions: Phase 1 = `1`,
Phase 2 = `2`, Phase 29 = `3` (item instances: the `equipped` map and every
inventory list carry instance objects, and `equipped`/`worn` events may
carry a skin — an old client would misread all three). The server rejects a `hello` carrying a different version by
closing the connection (code 1002).

## Close codes

The server ends a connection with a WebSocket close frame. The codes a
client acts on:

| code | meaning | client |
|------|---------|--------|
| `1001` | the server is going away (a restart), after the `SERVER` chat lines that count down to it | the pump reconnects |
| `1002` | protocol error: a malformed frame, a wrong `client_ver`, input before `hello` | a bug; the pump reconnects |
| `1008` | policy violation: this token may not play here — it owns no account character on an accounts-only server, the character was deleted (an account delete kicks), a replay or an idle private room ended | before the first snapshot: back to the character select |
| `1009` | a message over its direction's cap | a bug |
| `1013` | try later: there is no room and no way to wait (the line is full, or the client did not ask for it with `queue=1`), or no host has the character's place | says so and tries again after 10 s |
| `4001` | **already playing** (#216): the token is seated on another connection. The first connection keeps the seat; this one is closed before any frame (no `hello_ack`, no entity). Reason text `already playing` (informational) | see GDD "Characters" |
| `4002` | sent away for being idle while others wait, a minute after a `SERVER` chat line said so | back to the character select, says why, does not reconnect by itself |

Of the login line ([PLAYER-LIMITS.md](PLAYER-LIMITS.md) "Wire"). A connection that
waits in it can end with `4001` too: the same character came on another connection,
which has its place in the line now.

One seat per token, every token (#210, #217): an account character's, and
under `SA_GUESTS=1` a guest's alike. An empty token is an anonymous session
and is never seated. A seat is freed when its connection ends: a clean close
at once, a dead socket by the 10 s silence rule. `4001` is an application
code (the 4000–4999 range RFC 6455 leaves to applications): it travels
inside the WebSocket stream, so the proxies in front of the server
(Cloudflare → NPM → Traefik, `docs/RUNBOOK.md`) pass it untouched, and
browsers, `ClientWebSocket` and Node's `WebSocket` all accept 3000–4999
from a server.

## Private station session (#190)

After an authenticated hello, a character with an undeployed training checkpoint
receives hello_ack (room-local entity 1, seed 0), then station instead of
terrain, definitions, public spawns and snapshots. An established character
can explicitly request a disposable replay with `/ws?replay=1`. A public
connection cannot switch to station mode mid-session. One token may
occupy only one seat per host; a second hello is closed `4001` ("Close
codes"). Require a matching client when enabling
enrollment. Existing public frames keep their current encoding.

Within a room only ping/pong and station frames are allowed. Type 0x0014
is a little-endian u16 followed by a single JSON object. Request bodies
are limited to 512 bytes. The server applies its normal command rate limit.

- Send `{"Action":"move","X":8,"Z":6}` for a movement sample, in metres
  in the #192 deck coordinate system. The server bounds distance by elapsed
  time, caps saved movement at 2.5 m and checks bulkhead crossings.
  Horizontal travel allows the surface sprint speed. Optional `Y` is the
  transient foot height above the deck for jumps and low props. It affects
  work cancellation and the origin of range shots. Rejoins start grounded.
  Optional `Aim` on a move carries the unit view vector, including turns in place.
- Other Action values are gather, craft, collect, equip, refill, reload, fire,
  recover, skip, board and poll. Fire takes Aim, a unit vector [x,y,z] in Godot
  coordinates, and the Aiming flag for sighted fire. The room uses public
  stance, bloom and directional spread rules against the practice targets. Only the server resolves hits. Skip represents the explicit
  confirmation at the gate. No request carries a token, grant or milestone.
- A server frame contains Step, Bag and Held (arrays of store stacks or
  null), Equipped, Hits (three-bit mask), Reloaded, Loaded, Reserve,
  Replay, Reset, X, Z, Busy, Duration, StarterCells and Notice.
  Duration is the server-approved channel length in seconds, zero while idle.
  Gather accepts Module 1 (motor), 2 (satellite), 3 (regulator) or
  4 (loose magazine) in any order. Modules 1–3 each award one scrap. Module 4 is instant.
  Omission selects the nearest available module. Salvaged is the saved depletion
  mask with bit Module − 1 per pickup. Module identifies the active gather. Each
  completed module updates Bag even when Step remains salvage. Moving beyond
  the public channel tolerance interrupts gathering. During fabrication, Order
  carries the same progress fields as bench above. Use collect in range once ready. On Reset apply the server position.
  If present, `Pose` contains saved deck X, Z and Aim. Use the top-level X and Z
  for corrections and restore the view from a valid Aim on reset.
  Reset frames also include optional `Workshop` with `recipes` and `items`
  in the defs format. The station sends the Pocket Pulser and three training
  component recipes. Send craft with Recipe set to training.recipe.comp.receiver,
  training.recipe.comp.barrel or training.recipe.comp.grip to consume one scrap.
  Collection returns to bench. Duplicate components are rejected. An omitted
  Recipe or recipe.weapon.sidearm assembles the pistol once all four parts are present.
  Older servers omit this field and retain direct craft and equip actions.
  Training uses station actions exclusively, with no public inventory query.
  Movement can succeed silently. During a channel send poll or movement
  roughly every 100 ms. The first valid sample after the deadline settles
  the action. A disconnected uncommitted craft returns its escrow on join.
- Unsupported station actions return a refusal notice. A public command
  frame on a private connection closes the connection. Rate-limited
  requests can be silently dropped. A stale save ends the session so a
  reconnect can load durable truth. No player token is included in a reply.

See [private session lifecycle](ORBITAL-SESSIONS.md) for admission and replay.

## Shuttle boarding (#194)

A positive StarterCells advertises boarding for qualified or skipped
characters. Missing or zero keeps the dock preview-only. Send
`{"Action":"board"}` after confirmation. The server checks the room,
clearance and last accepted location. A busy pad returns a station
Notice and keeps the room. On commit, the same socket receives a second
hello_ack with the public ID and seed followed by the normal terrain,
definitions, props, spawns and snapshots. Terrain closes the private view.
On each deployed public join the server unicasts event 0x0017 (Deployed)
after self spawn, with the player's entity ID and empty data. The client
clears this flag on terrain. Late station frames on this deployed connection are ignored. No grant
request is needed on reconnect. The visual prop `station.landing` marks
the relay pad without adding a solid collider.
