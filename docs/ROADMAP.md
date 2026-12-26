# Roadmap

**Combat accessibility (defaults chosen, open to review).** Playtest the
two alternate team palettes and shape recognition against bright terrain
and dark interiors. Compare the sight preview with the practice range.
Test reduced motion and muted alerts with identical PvP loadouts.

**Haven H1 (defaults chosen, open to review).** [Placement and checklist](visual/haven/IMPLEMENTATION.md).
Follow existing live origins. The two approaches share a west turnout and a
12 m deck. Keep the inspection walk 7 m below the deck. Give Reedmarket
six roaming workers and use the Port shop stock for Nera. Begin H2 with
the sample desk and an explicit choice about joining.

**Accessibility and HUD (defaults chosen, open to review).** Expanded
preserves the familiar readouts. Compare Compact in combat, test the
left-hand objective with chat open and check text at maximum size in
the paired workbench and inventory. Review at 720p, 16:10 and ultrawide.

**Shared game UI (defaults chosen, open to review).** Playtest reading
health against bright skies, finding rebound vehicle keys, comparing shop
prices, finishing a tracked job and planning an unlock from Skills.
Check long labels and large counters at smaller window sizes.

**Personal tabs (defaults chosen, open to review).** B opens Backpack.
Eight labeled icon tabs on the right switch the main view. Inventory search, sorting
and comparison pins last until the panel closes. Playtest finding worn
gear and comparing two copies of the same weapon at different qualities.

**Workshop interface (defaults chosen, open to review).** Craft ranks
available recipes first. Handbook tracks a total output goal, and Queues
shows personal workbench and forge orders. Playtest the first workbench,
finding raw inputs for a two-batch order, and collecting finished items
while another order runs.

**Demand and trade history.** Funded whole-lot requests, seller delivery,
refunds and buyer pickup join the local market. The Demand view shows
seven days of real sales and compares production costs against bids.
Playtest time to first fulfillment, grade availability and the usefulness
of the margin estimate. See [Player marketplace](GDD.md#player-marketplace).

**Player market.** Local shopkeepers support persistent whole-lot offers,
offline sales, cancellations and proceeds collection. Compare asking
prices by quality and unit cost. Playtest listing volume, price dispersion
and shipping between markets before considering fees or order matching.
See [Player marketplace](GDD.md#player-marketplace).

**Specialist manufacturing.** Gunsmiths, vehicle builders and shipbuilders
unlock recipes at levels 3 and 10. Anyone can use transferred gear or
assemble the four freight models from purchased modules. Playtest the
scrap repair costs and freight capacities against shipping demand.
See [Specialist manufacturing](GDD.md#specialist-manufacturing).

**Specializations — playtest defaults.** Four weapon branches improve
repairs and five trades reduce production time. Test repair savings over
a weapon's lifetime and compare apprentice and master production costs
per hour. Review rank pacing before adding more benefits. See
[Skills and unlocks](GDD.md#skills-and-unlocks).

**Skills and unlocks — defaults chosen, open to review.** Keep the 13
classless skills and existing XP. Marksmanship now cuts reload duration
by 0.1% per level after level one, with no shot damage multiplier.
Construction raises bench and forge capacity at 15, 30, 50, 75 and 99.
Compare equal-loadout PvP and workshop throughput in playtests. Existing
recipe requirements remain in place. See [Skills and unlocks](GDD.md#skills-and-unlocks).

**Starter workshop and crafting handbook — defaults chosen, open to review.**
The Field Workbench costs six Scrap and the Kiln eight. Both use existing
station art and personal trays. The first project leads to 30 Energy Cells.
One session pin tracks a bag target and the local map highlights a source.
See the production chain in [GDD](GDD.md). Balance the first session with
First Scrap active as well as without the mission.

**#128 • Contested Frontier expansion.** Steven selected a 5,000 m radius
for the next layout of `conflict`. The current implementation still uses
2,500 m. Keep Haven, faction homes and system distances unchanged.
See the [atlas, scale migration and first playable route](visual/frontier/START-HERE.md).
Defaults chosen, open to review include the three district names, twelve towns,
local site placements, convoy estimates and regional simulation. This is a
planning handoff, with no change to live rules or data.

**#357 One starter world: done.** Haven is the only starter world, in production
since 2026-12-24. The old 150 m planet (`home`) is deleted: its data, generator,
switch and the client's branches for it. The tests run on Haven, or on a small
[test world](../test/world/README.md) on the same ground where they need raiders,
contested ground or wildlife. Defaults chosen, open to review: on a database that
still has `home` rows, a character lands at Haven with its belongings and what
stood on `home` stays in the database, unread
([Haven](HAVEN.md#a-database-from-the-old-planet)); the old FIRST STEPS card, which
named places on the old planet, went with it (how new players manage on Haven is
[#166](https://github.com/stevenholder/space_adventure/issues/166)). Phases below that
speak of a 150 m planet, craters or the Spire are history.

**#193 [Haven](HAVEN.md) — defaults chosen, open to review.** Build the
first shared world with a neutral port, optional jobs,
planet-wide PvP protection and three settlement sites. Follow with multiplayer
contract tests and voluntary recruitment. The proposed system adds three
faction worlds, one conflict planet and playable space around one star.
The [Haven implementation roadmap](visual/haven/MASTER.md#implementation-roadmap)
proposes fitting the Canopy road and testing one persistent Sluice Nine
delivery before extending the other fronts. These are local planning steps.

**#276 Colonist detail — defaults chosen, open to review.** The two playable
Body A meshes can use up to 15,000 triangles each to preserve the sculpt
around the eyes, mouth and jaw. Hair remains capped at 9,000 per style.

**#268 Character portraits — defaults chosen, open to review.** The character
stage uses at least 4× MSAA to smooth strand edges and restores the previous
viewport setting when it closes.

**#266 Hair detail — defaults chosen, open to review.** Sweep uses the cool
silver from the owner’s side-swept reference. Waves and Sweep use layered,
tapered locks. Both styles, Curly Crop and High Bun use blended hairlines.

**#261 Wearable hair — defaults chosen, open to review.** Allow up to 9,000
triangles per equipped hairstyle for smooth portrait silhouettes. Waves and
Sweep use rounded locks. Lower-density styles retain their existing meshes.

**#227 Playable Colonists — defaults chosen, open to review.** Body A uses
the [Blender pair](../art/README.md#colonist-base-studies-225) with sleeveless
undershirts and fitted briefs. The suit swatch colors the slate panels.
Body B keeps the Vanguard models. Both body types can wear Buzz Fade,
Waves, Curly Crop, High Bun and Sweep. Creation still opens on Buzzed.
Use the wheel over the model for a closer look and drag to turn.

**FIRST STEPS #189 — defaults chosen, open to review.** Enter training immediately on character creation by default. Remember the last pilot on the roster and resume each character at its last accepted deck position with its saved objectives. Teach the workbench and V8 locker with a single station recipe. B shows the backpack and C inspects equipment. Equip by button, right-click or dragging to Primary. Nested pouches and larger packs remain future work. Show the saved controls and keep the current objective inside both panels. Use the Compact HUD concept on station, with J for checklist details and distance to the next doorway. The five-minute goal needs two fresh uncoached attempts.

**#145 front end — defaults chosen, open to review.** The launcher opens on a frontier sunrise and the roster uses the orbital observation deck. Body types remain cosmetic. Keep faction recruitment out of creation and training. Decide how classes interact with skill progression before adding a class picker.

Next look at the opening · [two new players, unaided, from orbital training to Haven](https://github.com/stevenholder/space_adventure/issues/166). The [playable starter slice](visual/PLAYABLE_SLICE.md) planned the opening on the old 150 m planet and is history: Haven (#193) replaced it.

**Shuttle deployment #194 — defaults chosen, open to review.**
[Colony 01 boarding](ORBITAL-SESSIONS.md#shuttle-handoff-194) uses the relay pad,
the chosen suit, one Pocket Pulser and a top-up to 24 live cells.
Existing characters without station records keep their original route.

**Orbital scenes #191 — defaults chosen, open to review.**
[Caption timing and camera shots](ORBITAL-SCENES.md) keep control available on arrival.
The dock preview uses the existing relay mast and the #194 landing pad.

**Orbital training #190 — defaults chosen, open to review.**
The [opt-in private session implementation](ORBITAL-SESSIONS.md) gives each new character
an isolated room, one motor supplying the existing sidearm recipe, a
15-minute idle timeout and a two-magazine practice limit. This implementation builds
on the merged #192 walkthrough. Keep the original #166 baseline separate.

Status: **Phases 1–3 complete**, and both open Phase 2 criteria closed
2026-08-27. C16's weapon clause landed as the `equipped` event. C14, re-pointed
at a moving NPC, first went red — lag compensation rewound by RTT/2, which
lands on the target's present position rather than the frame the client fired
at, so a player shooting what their screen showed missed a moving body — and is
now fixed by adopting the reference design the PROTOCOL already described:
`rewind = staleness + RTT/2 + interp_delay`, with `fire.seq` finally used.
Three defects surfaced on the way, all fixed: camp NPCs were invulnerable to
gunfire, a `hit` event shipped with no body, and the TS client rendered remotes
against local receive time. **One half of the C14 fix is not landed and cannot
be here: `interp_delay` is now a client-binding contract, and the Unity client
owes it at U13** (see that row). Verdicts and evidence: `docs/QA-STATUS.md`.

**Phase 3.5 — rebuild the client in Unity as a native desktop build** was
inserted 2026-08-26 before Phase 4, because Phase 4/5 is where client work
explodes and the Phase 1–3 client is the cheapest version of that port that
will ever exist. Browser delivery is dropped.

### Where Phase 3.5 stands (2026-09-02)

The Unity client renders real art, and `client/` is gone.

**Landed.** A runtime glTF asset pipeline: models live in `art/`, are named by
the `asset` id the SERVER already sends for every entity and item, and are
loaded by `Assets/Game/AssetRegistry.cs` from StreamingAssets — no prefabs, no
Editor import, so C47 holds. `art/tools/import_pack.mjs` conforms downloaded
CC0 models to this project (bakes colour to vertices, fits to game units, adds
mount nodes, retargets animation clips). 18 assets, all Kenney CC0, recorded in
`art/ATTRIBUTION.md`. Characters walk. The camp and range are visible and
dressed from zone data over a new `props` message (0x0013). U18 retired the
TypeScript client, with its harnesses ported to C# first.

**Verified.** All eight acceptance criteria, C40–C47, are PASS as of the C43
gate run on 2026-09-02 — `docs/QA-STATUS.md` has the per-criterion numbers and
what the run surfaced (harness rot on the retired nginx path, a vsync-pinned
frame rate misread as a frame budget problem, and U13's missing C#-path
verification, all fixed). CI (`.github/workflows/ci.yml`) runs the
editor-free gates on every commit.

**Open for Phase 4, not blocking 3.5.**

1. Ship and vehicle entities render as a loot crate: `EntityType.Ship` and
   `Vehicle` have no entity def, which is correct until Phase 4/5 creates one.
2. `vehicle.rover.v1` does not exist. Kenney's `rover` is already vendored.
3. `t18` failed 1 of 7 once between harness runs sharing a live server, then
   passed 5 straight; unreproduced. Watch it on the next sweep.

**Two things to know before touching this.** The Unity Editor takes the
project lock, so `unity compile` and `unity build` fail while it is open —
`unity typecheck` works either way. And the kind cluster owns `:18080`: a
`go run ./cmd/server` beside it fails to bind and exits unread, which is what
`make check-server` now exists to catch.

Phases 2–5 replaced the old M2/M3 ordering (ship first, combat later). Ships
land last, after the game has NPCs, combat and a vehicle. Nothing spec'd for
the old M2 is wasted — the seat and attachment contract moves to Phase 4
unchanged.

## The game we are building

A low-poly first-person online RPG on a persistent world: walk a planet, find
and buy gear, fight NPCs, drive a rover, buy a ship, fly it. "MMO" is the
shape, not the near-term target — **one server process, one world, tens of
concurrent players.** Sharding, delta snapshots and 100+ load are a
scaling problem to solve when player count makes them hurt, not before
(`Deferred` at the bottom).

## Where we are

**Phase 1 — on-foot multiplayer on a round world — DONE.** All 10 acceptance
criteria verified on the deployed kind stack (`docs/QA-STATUS.md`).
They stay as the regression gate for every phase
below: nothing lands that breaks C1–C10.

What exists and is load-bearing:

| Thing | State |
|---|---|
| Go authoritative sim, fixed 20 Hz, deterministic | done |
| Cube-sphere terrain, radial gravity, on-foot rule table | done |
| Shared Go/TS sim + JSONL trajectory diff (conformance test) | done |
| Prediction + replay reconciliation from `ack_seq` | done |
| Binary wire protocol v1 (10 messages, 44 B entity row) | done |
| First-person body, procedural animation, nametags, HUD | done |
| kind deploy, `make up` / `make down`, nginx `/ws` | done |
| e2e harness t2–t10 | done |
| Agent ownership + dispatch sizing for a local ~8B model | done |

## Verdict: on track, with five things to fix before Phase 2

The foundation is right, and it is the part most projects of this shape get
wrong. Server authority, a fixed tick, one rule table implemented twice with a
conformance diff, and replay reconciliation are exactly what an FPS-with-other-
players needs, and they are already verified. The round world — the part that
looks like a gimmick and is actually the hard geometry — works and has been
walked in a full lap.

What does **not** yet exist is everything that makes it an RPG rather than a
walking simulator, and five of those gaps are structural: they get more
expensive the later they land, so they go in Phase 2's contract freeze rather
than being discovered mid-phase.

1. **No identity, no persistence.** A reconnect yields a new `entity_id` and an
   empty world. "Buy a weapon" is meaningless until a player is a row that
   survives a disconnect. Land the minimum in Phase 2: one `player` table
   (token, name, credits, inventory JSON, last position), written on disconnect
   and every 30 s. Not accounts, not sessions.

   **Portable from the first line, without an abstraction layer.** The store
   speaks `database/sql` and picks its driver from the scheme of
   `DATABASE_URL` — pure-Go SQLite for a bare `go run` and for tests, Postgres
   everywhere it is deployed. No repository interface, no two implementations:
   `database/sql` already is the seam, and the portability is kept honest by a
   test suite that runs on both engines plus a kind stack that runs Postgres
   for real. The rule that actually makes the swap free is that **the tick loop
   never touches the database** — load on join, save on leave and on a timer,
   from a background goroutine. Details, portable-SQL rules and the Redis
   trigger: `docs/ARCHITECTURE.md`, "Persistence".
2. **The entity row grows twice if we are not careful.** Phase 2 needs health
   and aim pitch on the wire; Phase 4 needs `parent_id`/`seat`. That is two
   codec changes across two languages plus two test-harness updates. **Land the
   final 54-byte row once, in Phase 2**, with `parent_id`/`seat` sent as zero
   until Phase 4 fills them in. One churn, not two.
3. **There is no reliable request/response channel.** Shops, dialog, equipping,
   inventory moves and purchases are all "ask the server, get an answer" — and
   adding a bespoke binary message per feature is how a protocol becomes
   unmaintainable. Add **one** generic pair, `cmd` / `cmd_result`, carrying a
   u16 opcode plus a JSON body. Keep binary for the hot path only (`input`,
   `snapshot`, `fire`); everything cold goes through `cmd`.
4. **Props have no collision.** Rocks are scattered client-side from
   `world_seed` and the server does not know they exist (ARCHITECTURE, "Client")
   — deliberate in Phase 1, fatal for a target range and an enemy encampment,
   which are structures you must not walk through. Phase 2 adds a **static
   collider list** (boxes and spheres, server-owned, sent once) that both sims
   resolve against. This is the one Phase-1 simplification that has to be paid
   back rather than extended.
5. **The sim knows only player bodies.** NPCs, targets, dropped loot and
   projectiles need a general entity store with per-type step functions.
   ARCHITECTURE already describes one; the code has players. Generalise it in
   Phase 2 while there is one NPC to generalise for, not in Phase 3 with thirty.

Three smaller course corrections:

- **Remote aim is not transmitted.** Head pitch is deliberately absent in Phase
  1 (PROTOCOL, "quat"). In an FPS you must see where another player is
  pointing. Add a quantised `i8` pitch to the entity row — visual only; hit
  detection uses the server's record of the shooter's fire direction.
- **Snapshots go to everyone, always.** Fine for 10 bodies, not for an
  encampment full of NPCs. 54 B × 150 entities × 20 Hz = 162 KB/s per client.
  Add distance-based interest culling in Phase 3, when entity count first
  justifies it, and not before.
- **`art/ships/v1.glb` is built and idle** until Phase 5. That is fine — it
  cost nothing and it froze the seat contract early. Leave it.

## System ledger — what gets built, and where

| System | Phase | Notes |
|---|---|---|
| On-foot movement, terrain, prediction | 1 | done |
| Identity + persistence (player row) | 2 | `database/sql` + `DATABASE_URL`; SQLite local, Postgres deployed |
| `cmd`/`cmd_result` reliable channel | 2 | one channel, all cold gameplay traffic |
| Generic entity store + per-type step | 2 | NPCs, targets, loot, projectiles depend on it |
| Static colliders (box/sphere) | 2 | both sims; unblocks buildings |
| Interaction (look-at + E + prompt) | 2 | reused by NPCs (2), loot (3), vehicles (4, 5) |
| Static NPC + dialog/shop UI | 2 | shopkeeper only; no AI |
| Currency + inventory + item defs | 2 | server-authoritative; defs shipped over the wire |
| Equipment + weapon in hands | 2 | real body holding a real model, per pillar 2 |
| Health + damage | 2 | targets only in 2; players in 3 |
| Hitscan combat + server rewind | 2 | ~500 ms position history, rewind by client RTT |
| Remote aim pitch on the wire | 2 | i8 quantised |
| Target range zone | 2 | the Phase 2 playable proof |
| NPC AI (idle/patrol/aggro/attack/flee) | 3 | steering, no navmesh |
| Melee attack + NPC projectiles | 3 | |
| Player death, respawn, damage feedback | 3 | |
| Loot drops + pickup | 3 | reuses interaction |
| Spawners + encampment zone | 3 | |
| Interest management (distance cull) | 3 | when entity count earns it |
| Seats, attachment, control handoff (PROTOCOL v2) | 4 | already spec'd for the ship; built for the rover |
| Ground vehicle drive model | 4 | terrain-following arcade model |
| Vehicle ownership + spawn/despawn | 4 | persists via the Phase 2 player row |
| Ship purchase + persistent ownership | 5 | |
| Flight model | 5 | already spec'd in GDD "Flight model — M2 context" |
| Surface ↔ space transition | 5 | the hard part of Phase 5; nothing else new lands with it |
| Space skybox + planet seen from outside | 5 | |

## Wire id allocation (reserved now, so phases never collide)

| id | name | dir | phase |
|----|------|-----|-------|
| `0x0001`–`0x000A` | v1 set (hello … terrain) | — | 1 (done) |
| `0x000B` | `board` | C→S | 4 |
| `0x000C` | `disembark` | C→S | 4 |
| `0x000D` | `seat_result` | S→C | 4 |
| `0x000E` | `cmd` | C→S | 2 |
| `0x000F` | `cmd_result` | S→C | 2 |
| `0x0010` | `defs` | S→C | 2 |
| `0x0011` | `fire` | C→S | 2 |
| `0x0012` | `colliders` | S→C | 2 |
| cmd `0x0016` | `chat` | C→S | 20 |
| event `0x0011` | `chat` | S→C | 20 |

Final entity row (**land once, in Phase 2**, 54 B):

```
u32 entity_id | f32 pos[3] | f32 quat[4] | f32 vel[3]
| u32 parent_id | u16 seat | u16 health | u8 flags | i8 pitch_q
```

`parent_id`/`seat` are zero until Phase 4. `flags`: `0x01` grounded, `0x02`
sprinting, `0x04` dead, `0x08` firing; rest reserved. `pitch_q` is pitch in
units of π/254 rad (visual only).

`event_id` allocation: `0x0001` explosion (reserved), `0x0002` shot fired,
`0x0003` hit, `0x0004` death, `0x0005` loot dropped, `0x0006` `equipped`
(Phase 3.5 — how a client learns what another player is holding; see C16).

`input` gains a trailing `u8 mode` in Phase 3.5. Appended, not prepended, so
every existing field keeps its offset; a 24-byte payload still reads as mode
`0`, so the change needs no version flip and no lockstep client update.

---

# Phase 2 — buy a weapon from an NPC and shoot the range

**Playable proof.** Spawn on foot. A shopkeeper NPC stands near spawn; look at
them, press E, a shop panel opens. Buy a pulse rifle with starting credits. It
appears in your inventory, equips to your hands, and the HUD shows ammo and
credits. Walk 60 m to a target range with walls you cannot walk through. Shoot
five targets; each registers a hit, shows damage, and resets after 3 s. Another
player watching sees your weapon, sees where you are aiming, and sees the
shots. Disconnect, reconnect: you still have the rifle and the credits.

### Wave 0 — contracts, main thread, before any dispatch

Nothing dispatches until these are frozen; a small model cannot infer a
contract, and Phase 1 proved that freezing them first is what makes the waves
actually parallel.

- `docs/PROTOCOL.md` → **v2**: the 54-byte entity row; `cmd`/`cmd_result`
  (opcode table + JSON body shape); `defs`; `fire`; `colliders`; the new
  `event_id`s. Both ends implement it in this phase.
- `docs/GDD.md` (`game` agent) → new sections: **Items and currency**,
  **Weapons** (rule table: damage, rpm, spread, falloff, max range, magazine,
  reload), **Health and damage**, **Interaction** (look cone, `interact_dist`,
  prompt rules), **Shop NPCs**, **Static colliders** (resolve order against the
  terrain step).
- `server/data/` schemas (`game` owns): `items.json`, `npcs.json`,
  `zones/range.json`. Server-owned and shipped to the client in `defs` — one
  source of truth, no duplicated data files in the client.
- `art/manifest.json`: `weapon.pulse` (with `grip` and `muzzle` nodes),
  `npc.shopkeeper`, `prop.target`, `struct.range.*`.
- **Storage contract** (`docs/ARCHITECTURE.md`, "Persistence"): `DATABASE_URL`
  and its scheme→driver mapping, the `player` table schema, the portable-SQL
  rules (`$1` placeholders, no `SERIAL`/`BOOLEAN`/`JSONB`/`TIMESTAMP`), and the
  migration file convention. Frozen before task 8 dispatches — a dialect
  decision made mid-implementation by a small model is a rewrite.

`.omp/AGENTS.md` ownership gains one row: `game` owns `server/data/**`.

### Task list

Each row is one dispatch: 1 file, ~150 changed lines, one verify command.
**The written briefs — contracts pasted, ready to hand to an agent — are in
`docs/tasks/phase2-wave1.md`, `phase2-wave2.md` and `phase2-wave3.md`;** the
table below is the index.

| # | Agent | Task | File | Verify |
|---|---|---|---|---|
| 1 | `netcode` | New message-id and event-id constants | `server/internal/protocol/protocol.go` | `go test ./internal/protocol` |
| 2 | `netcode` | 54-byte entity row encode/decode | `server/internal/protocol/entity.go` | `go test ./internal/protocol` |
| 3 | `frontend` | Mirror ids + 54-byte row in the TS codec | `client/src/net/protocol.ts` | `npm run codec-smoke` |
| 4 | `art` | `weapon.pulse` GLB (`grip`, `muzzle` nodes) | `art/tools/gen_weapon.py` | `python art/tools/render_check.py` |
| 5 | `art` | `npc.shopkeeper` + `prop.target` GLBs | `art/tools/gen_npc.py` | `python art/tools/render_check.py` |
| 6 | `game` | Item defs (pulse rifle, ammo, start credits) | `server/data/items.json` | `jq . server/data/items.json` |
| 7 | `game` | Range zone: collider boxes, target and NPC placements | `server/data/zones/range.json` | `jq . server/data/zones/range.json` |
| 8 | `netcode` | `open(dsn)`: scheme→driver, per-dialect pool/WAL settings | `server/internal/store/open.go` | `go test ./internal/store` |
| 8b | `netcode` | Embedded numbered migrations + `schema_version` runner | `server/internal/store/migrate.go` | `go test ./internal/store` |
| 8c | `netcode` | `player` table schema (portable SQL, `$1`, no engine types) | `server/internal/store/migrations/001_player.sql` | `go test ./internal/store` |
| 9 | `netcode` | `GetPlayer` / `PutPlayer` on `database/sql`, no dialect branches | `server/internal/store/player.go` | `go test ./internal/store` |
| 9b | `netcode` | Identity: `hello` token → player row, load on join, save on leave + 30 s timer | `server/internal/server/identity.go` | `go test ./internal/server` |
| 9c | `infra` | Postgres pod + PVC + Secret; server Deployment reads `DATABASE_URL` | `deploy/manifests/30-postgres.yaml` | `make up` → pod 1/1 |
| 9d | `infra` | `make test-pg`: Postgres container + `TEST_DATABASE_URL` | `Makefile` | `make test-pg` |
| 10 | `netcode` | `go:embed` the data dir, encode the `defs` message | `server/internal/defs/defs.go` | `go test ./internal/defs` |
| 11 | `frontend` | Parse `defs`, expose the item/zone tables | `client/src/net/defs.ts` | `npm run codec-smoke` |
| 12 | `netcode` | Generic entity store: type tag + per-type step dispatch | `server/internal/sim/entities.go` | `go test ./internal/sim` |
| 13 | `netcode` | Static collider resolve (box/sphere) in the on-foot step | `server/internal/sim/collide.go` | `go test ./internal/sim` |
| 14 | `frontend` | The same collider resolve, mirrored | `client/src/sim/collide.ts` | `npm run sim:dump` diff |
| 15 | `netcode` | `cmd` dispatch: `shop_list`, `shop_buy`, `equip` | `server/internal/server/cmd.go` | `go test ./internal/server` |
| 16 | `netcode` | Inventory + credits apply/validate on the player row | `server/internal/sim/inventory.go` | `go test ./internal/sim` |
| 17 | `frontend` | Look-at interaction raycast + prompt | `client/src/input/interact.ts` | `npm run build` |
| 18 | `frontend` | Shop panel (DOM), buy via `cmd` | `client/src/hud/shop.ts` | `npm run build` |
| 19 | `netcode` | 500 ms entity position history ring | `server/internal/sim/history.go` | `go test ./internal/sim` |
| 20 | `netcode` | Hitscan resolve with RTT rewind + damage apply | `server/internal/sim/combat.go` | `go test ./internal/sim` |
| 21 | `netcode` | Targets: health, hit response, 3 s respawn | `server/internal/sim/target.go` | `go test ./internal/sim` |
| 22 | `frontend` | Weapon in hands: attach to `grip`, muzzle flash, recoil | `client/src/scene/weapon.ts` | `npm run build` |
| 23 | `frontend` | Send `fire`, render tracers/hit markers from `event` | `client/src/net/fire.ts` | `npm run build` |
| 24 | `frontend` | HUD: ammo, credits, hit feedback | `client/src/hud/hud.ts` | `npm run build` |
| 25 | `frontend` | Remote aim: apply `pitch_q` to the remote head/weapon | `client/src/scene/character.ts` | `npm run build` |
| 26 | `qa` | e2e harness against C11–C18 | `test/t11-range.mjs` | `node test/t11-range.mjs` |

### Acceptance criteria (C1–C10 keep holding as regression)

- **C11 Persistence.** A client buys the rifle, disconnects, reconnects with the
  same token: inventory, credits and equipped weapon are restored; a fresh
  token starts with the default loadout and starting credits.
- **C11b Engine portability.** The store's test suite passes identically
  against SQLite and against Postgres (`make test-pg`), and `make up` brings the
  kind stack up on Postgres with `DATABASE_URL` supplied only by a Secret — no
  DSN in an image or a committed manifest. A migration applied twice is a no-op.
- **C12 Server authority over currency.** A client sends `shop_buy` for an item
  it cannot afford, and a forged `cmd` claiming a free purchase: both are
  refused by `cmd_result`, and the snapshot/inventory is unchanged.
- **C13 Colliders.** A scripted walk into every range wall stops at the surface
  — no penetration > 1e-2 m, no tunnelling at sprint speed — and the Go and TS
  sims agree on the whole run to the Phase-1 conformance tolerance.
- **C14 Hit registration.** With 100 ms injected latency, 20 scripted shots at a
  static target from 30 m all register; 20 shots deliberately aimed 1 m wide
  register zero. Rewind is what makes the first number 20 and not 12.
- **C15 Damage and death.** A target's health decreases by the GDD table value
  per hit, reaches 0, emits a death `event`, and respawns at full health within
  3 s ±100 ms.
- **C16 Remote fidelity.** A second client sees the shooter's equipped weapon,
  aim pitch within 1°, and one `shot fired` event per shot, ordered.
- **C17 Interaction.** The prompt appears only within `interact_dist` and inside
  the look cone; E opens the shop; the shop refuses to open from out of range.
- **C18 Budget.** `go build/vet/test ./...` and `tsc` strict + `npm run build`
  clean; snapshot stays ≤ 54 B/entity; 60 fps with 10 players, 1 NPC and 8
  targets. **No database call on the tick path** — with the store pointed at a
  Postgres given 200 ms of injected latency, tick duration is unchanged.

---

# Phase 3 — fight NPCs at an encampment

**Playable proof.** A hostile encampment sits on the far side of the test
planet, walled, with a mix of melee enemies that charge you and ranged enemies
that shoot back. They notice you, close or take cover, and hurt you. You can
die and respawn. Killed enemies drop loot you walk over and pick up. Two
players can clear it together and both see the same fight.

### Wave 0 — contracts

- `docs/GDD.md`: **NPC archetypes** (health, damage, speed, aggro radius,
  leash range, attack cadence, projectile speed), **AI state machine** (the
  exact states and transitions — a small model implements a table, not a
  concept), **Player death and respawn**, **Loot tables**.
- `server/data/npcs.json` archetypes, `server/data/zones/camp.json` layout.
- `docs/PROTOCOL.md`: no new message types — reuse `event` and the entity row.
  If Phase 3 needs a new message, that is a signal the Phase 2 `cmd` channel
  was drawn too narrow; fix it there rather than adding a message here.

### Task list

| # | Agent | Task | File | Verify |
|---|---|---|---|---|
| 1 | `game` | NPC archetype table | `server/data/npcs.json` | `jq .` |
| 2 | `game` | Encampment layout: colliders, spawn points, patrol routes | `server/data/zones/camp.json` | `jq .` |
| 3 | `game` | Loot tables | `server/data/loot.json` | `jq .` |
| 4 | `art` | `npc.grunt` (melee) + `npc.gunner` (ranged) GLBs | `art/tools/gen_npc.py` | `render_check.py` |
| 5 | `art` | Encampment structure kit | `art/tools/gen_struct.py` | `render_check.py` |
| 6 | `netcode` | Steering on the sphere: seek/flee a target, slope-aware | `server/internal/ai/steer.go` | `go test ./internal/ai` |
| 7 | `netcode` | AI state machine: idle → patrol → aggro → attack → leash | `server/internal/ai/brain.go` | `go test ./internal/ai` |
| 8 | `netcode` | Melee attack: range, cadence, damage apply | `server/internal/ai/melee.go` | `go test ./internal/ai` |
| 9 | `netcode` | Projectile entity + step + hit resolve | `server/internal/sim/projectile.go` | `go test ./internal/sim` |
| 10 | `netcode` | NPC ranged attack: lead the target, fire cadence | `server/internal/ai/ranged.go` | `go test ./internal/ai` |
| 11 | `netcode` | Player damage, death, respawn timer | `server/internal/sim/player_death.go` | `go test ./internal/sim` |
| 12 | `netcode` | Spawners: zone-driven, respawn on a timer, cap per zone | `server/internal/sim/spawner.go` | `go test ./internal/sim` |
| 13 | `netcode` | Loot drop entity + pickup via `cmd` | `server/internal/sim/loot.go` | `go test ./internal/sim` |
| 14 | `netcode` | Interest culling: per-client entity set by distance | `server/internal/server/interest.go` | `go test ./internal/server` |
| 15 | `frontend` | NPC rendering + procedural animation reuse | `client/src/scene/npc.ts` | `npm run build` |
| 16 | `frontend` | Projectile rendering + impact effects | `client/src/scene/projectile.ts` | `npm run build` |
| 17 | `frontend` | Damage feedback: hit direction, health bar, death/respawn screen | `client/src/hud/vitals.ts` | `npm run build` |
| 18 | `frontend` | Loot prompt + pickup, reusing the Phase 2 interaction | `client/src/input/interact.ts` | `npm run build` |
| 19 | `qa` | e2e harness against C19–C25 | `test/t12-camp.mjs` | `node test/t12-camp.mjs` |

### Acceptance criteria

- **C19 Aggro and leash.** An NPC notices a player inside its aggro radius
  within 1 s, pursues, and returns to its post when the player leaves leash
  range — it never follows across the planet, and never stops in mid-air or
  under the terrain.
- **C20 Melee.** A grunt closes to melee range and lands hits at the GDD
  cadence ±10%; the player's health decreases by the table value; a player who
  outruns it takes no further damage.
- **C21 Ranged.** A gunner's projectile is server-simulated, deterministic
  against the same input, and hits a stationary player from 30 m; both clients
  see the same projectile path.
- **C22 Death and respawn.** A player at 0 health dies, respawns at the spawn
  point with full health within the GDD timer, and keeps their inventory. Other
  clients see the death and the respawn.
- **C23 Loot.** A killed NPC drops per its loot table; a player picks the drop
  up once — a second pickup, and a simultaneous pickup by two clients, yields
  exactly one item total.
- **C24 Two-player fight.** Two clients clear the camp together; both see the
  same NPC positions within the interpolation tolerance, and the same deaths in
  the same order.
- **C25 Budget.** 30 NPCs live in the camp: server tick stays inside its 50 ms
  budget with ≥ 50% headroom, clients hold 60 fps, and interest culling keeps
  per-client snapshot bandwidth under 100 KB/s.

---

# Phase 3.5 — rebuild the client in Unity (native desktop)

**Decision, 2026-08-26: browser delivery is dropped.** The target is a packaged
native desktop build. This phase changes the renderer, input and asset
pipeline. It changes no gameplay.

**Playable proof.** Exactly Phase 3's proof, in Unity, from a packaged build:
launch the desktop client, join the deployed server, walk the planet, buy the
rifle, shoot the range, fight the camp, die, respawn. C1–C25 re-verified
against the new client. If it plays differently from the TS client, that is a
bug, not a feature.

**Why here and not later.** Phase 4 and 5 are where client work explodes —
rover cockpit, seats, ship interior, space transition. The Phase 1–3 client is
the cheapest version of this port that will ever exist. Building rover and ship
UI in Three.js and then porting it means paying twice.

**What does not change.** 8.5k lines of Go, 160 Go tests, the wire protocol,
the sim rule tables, all 12 `.mjs` harnesses, and the kind deploy. Roughly 60%
of the repo is untouched. Of the 6k-line TS client, ~2.5k (`net/`, `sim/`) is
ported and ~3.5k (`scene/`, `hud/`, `input/`, most of `util/`) is deleted
because engine features replace it.

**Engine.** Unity, C#. Godot 4 was the better pick only while browser delivery
was a requirement (far smaller web export, same C# port work); dropping browser
removes its advantage and leaves Unity's animation tooling and asset ecosystem
deciding — and humanoid locomotion blending for the Phase 3 melee/ranged NPCs
is the single largest thing Three.js was never going to give us.

### Wave 0 — contracts, main thread, before any dispatch

0. **Settle two Phase 2 criteria that the 2026-08-26 verdict run found open**
   (`docs/QA-STATUS.md` "Phase 2"), because both are wire or spec decisions and
   this is the phase that opens the wire:
   - **C16 — decided 2026-08-26: a new `equipped` event, `event_id 0x0006`.**
     Nothing carried a player's equipped weapon, so no client could render
     another player's gun. The fix reuses the existing event channel rather
     than widening the entity row: a value that changes a few times a session
     has no business costing bytes on every entity on every tick. Broadcast on
     change, and replayed once per armed player at join so late joiners are
     correct. **Landed 2026-08-27; `t19` is green on all three clauses.**
   - **C14 — decided 2026-08-26: re-point it at a moving NPC.** It fires at a
     *static* target, so the rewound position equals the live one and lag
     compensation is a no-op; the criterion cannot tell a server with rewind
     from one without. Phase 3's camp NPCs move. The harnesses are being
     touched for the mode byte anyway, so this rides along with that work.

     **Done and fixed 2026-08-27 (`test/t21-lagcomp-moving.mjs`).** The
     re-pointed criterion went red — rewind was RTT/2, which reconstructs the
     present rather than what the client saw — and is now
     `staleness + RTT/2 + interp_delay`, the reference design, using the
     `fire.seq` the PROTOCOL always specified and the code never read. The
     stale-aim volley went 0/8 to 8/8, and the live-aim volley — the position
     no real client can know — went 8/8 to 2/8. The `hit` event's own point
     puts the resolved capsule 0.33 m from the axis the client aimed at,
     inside the 0.35 m hitbox.
     **`interp_delay` (0.1 s) is now a contract that binds the client**, and
     the second half of the fix belongs to U13: remotes must be rendered at
     `serverClock − interp_delay` against a synchronised clock, never at a
     fixed offset behind local packet arrival. Nothing server-side can catch
     a breach of that.
1. **Land the Phase 4 input mode byte first, and do not update the TS client.**
   `input` gains its mode byte in `docs/PROTOCOL.md`, the Go server, and the
   harness. The TS client is being retired, so it is not a third end. The
   harness becomes the reference implementation and the Unity client is the
   first client to implement the new layout — built against a frozen protocol
   that a running headless client already validates.
2. **`docs/ARCHITECTURE.md` — client delivery.** Packaged desktop build; nginx
   no longer serves a client bundle; `/ws` stays. Server URL becomes client
   config, not same-origin, so the CORS-free assumption dies with it.
3. **`client-unity/CONVENTIONS.md` — the rule that protects the workflow:**
   - **Code-first. One near-empty scene.** All hierarchy built in C# at runtime.
   - **No agent touches a `.unity`, `.prefab`, or `.meta`.** Unity's native unit
     is GUID-keyed YAML: unreviewable diffs, unmergeable conflicts, and "verify"
     means opening the Editor. That is a direct collision with one-file,
     ~150-line dispatch. Anything needing scene authoring is a main-thread task.
   - Assembly definitions split `Sim`, `Net`, `Game`. **`Sim` references
     `UnityEngine` nowhere** and must compile and test headless.
   - `.gitignore`: `Library/`, `Temp/`, `Logs/`, `Build/`, `*.csproj`, `*.sln`.
3b. **The client's render clock is server-synced.** Remote entities are drawn
   at `serverClock − interp_delay` (0.1 s, GDD "Lag compensation"), against a
   clock estimated from the server's own, **never** at a fixed offset behind
   whenever a packet arrived locally. The server rewinds shots by that exact
   offset, so the two conventions differ by a whole one-way trip and a client
   on the wrong one misses every moving target. The TS client had it wrong and
   C14 caught it only at the wire level; no server-side test can catch it, so
   U13 carries the obligation and `t21` is its check.

4. **`Sim` carries its own math types**, originally mirroring the TypeScript
   client's `sim/types.ts` (retired in U18; in git history) —
   not `UnityEngine.Vector3`. Normalize and lerp implementations differ between
   libraries and C5's bar is 1e-10 m.
5. **C5 runs three-way during the transition** — Go / TS / C#. TS leaves the
   diff only once C# matches Go.

### Task list

| # | Agent | Task | File | Verify |
|---|---|---|---|---|
| U1 | main | Unity project skeleton, three asmdefs, gitignore | `client-unity/` | `Sim` builds headless, references no UnityEngine |
| U2 | sonnet | Port math types (vec3, quat, basis) | `Sim/Types.cs` | golden values in `unity-test` |
| U3 | sonnet | Port cube-sphere terrain sampling | `Sim/Terrain.cs` | face/dir addressing golden values |
| U4 | sonnet | Port deterministic RNG | `Sim/Rng.cs` | same sequence as the TS generator (golden values in `unity-test`) |
| U5 | sonnet | Port on-foot step rule table | `Sim/Step.cs` | trajectory diff vs Go (C40, `t20`) |
| U6 | sonnet | Port collider resolution | `Sim/Collide.cs` | `t13` diffs Go against C# over the shared scenarios |
| U7 | main | Conformance runner (Go vs C#) | `test/t20-csharp-conformance.mjs` | max dPos < 1e-10 m; TS leg dropped with U18 |
| U8 | sonnet | Little-endian binary reader/writer | `Net/Wire.cs` | round-trip fuzz |
| U9 | sonnet | v2 message codecs, all opcodes | `Net/Messages.cs` | byte-identical vs the Go vectors (`t22`) |
| U10 | sonnet | WebSocket transport, hello/join, reconnect | `Net/Client.cs` | joins deployed server, decodes snapshot |
| U11 | main | Prediction + replay reconciliation from `ack_seq` | `Game/Core/Prediction.cs` | `t6` p95 clears to wire precision (~7e-06 m) with 0 snap-backs — see C42 |
| U12 | sonnet | Terrain mesh from u16 radius grids | `Game/TerrainMesh.cs` | mesh matches sampled radii |
| U13 | sonnet | Entity views, interpolation, nametags | `Game/Entities.cs` | two clients agree (C24, strengthened); `t21` stale volley stays green |
| U14 | sonnet | FPS controller + Input System, emits mode byte | `Game/Fps.cs` | walks, strafes correct handedness |
| U15 | sonnet | HUD: vitals, hotbar, shop, interact prompt | `Game/UI/` | buy flow completes |
| U16 | sonnet | Weapon, projectiles, hit feedback | `Game/Combat.cs` | shot_fired renders |
| U17 | **main** | **Wire it into the frame loop** | `Game/Boot.cs` | end-to-end join → walk → shoot |
| U18 | main | Retire `client/`, drop TS from C5, update Makefile + deploy | — | **done** — harnesses ported to C# first (t3, t6, t13), t12 superseded by t22 |

U17 is a task because Phase 2 and Phase 3 both shipped fully-built subsystems
that nothing referenced. That failure mode is not going to be fixed by hoping.

### Acceptance criteria (C40–C47, numbered clear of Phases 4–5)

- **C40 Sim conformance.** The C# sim matches Go on the C5 trajectory route
  within 1e-10 m, running headless with no UnityEngine reference.
- **C41 Codec parity.** C# encodes and decodes every v2 message byte-identically
  to the Go implementation, against Go's own vectors (`t22`). The Node half
  went with the TypeScript client in U18; `t22` asserts the same bytes t12 did.
- **C42 Prediction.** Replay reconciliation from `ack_seq`, never blending.
  Was defined as "the same corrections as the TS client on an identical input
  trace", which stopped being a definition when U18 retired that client —
  a criterion whose reference implementation does not exist cannot be run.

  Stated as the observable property instead, which is stronger than deferring
  to another implementation: after reconciling ack M the client has snapped to
  the server's state and replayed what is still unacked, so its belief is
  about tick `M + pending` and must agree with the server's own state at that
  tick to wire precision. Blending cannot reach that — it leaves a persistent
  residual toward the stale anchor, which is the whole difference the
  criterion exists to catch. Evidence: `t6` measures exactly this pairing and
  clears to ~7e-06 m, plus the replay/reconcile checks in `make unity-test`.
- **C43 Regression.** C1–C25 re-run against the Unity client on the deployed
  kind stack. All pass. This is the phase gate.
- **C44 Headless CI.** `Sim` and `Net` build and test with no Unity Editor, in
  CI, on every commit.
- **C45 Cold start.** A packaged desktop build joins the deployed server from a
  cold start with the server URL from config, not compiled in.
- **C46 Frame budget.** 60 fps with the camp live (30 NPCs) on target hardware.
- **C47 No scene debt.** The repo contains no agent-authored `.prefab` or
  `.unity` beyond the single boot scene. Enforced by a grep gate in CI, because
  a convention nobody checks is a convention that lasts two weeks.

### The risk that actually matters

C40. The 1.1e-10 m Go↔TS agreement is the spine of the prediction model, and
this phase asks a third language to hit the same bar. It is mechanical work —
916 lines, hand-written float math, no engine physics involved — but it is
mechanical work with a numerical gate, and it should be finished and green
before a single line of rendering code is written. U2–U7 land first for that
reason. If C40 will not close, stop the phase there: everything downstream is
wasted otherwise.

---

# Phase 4 — get in a rover and drive

### Where Phase 4 stands (2026-09-02)

Built and green end to end in one pass: tasks 1–14 and 16 landed, C26–C32
all PASS against the deployed stack (`docs/QA-STATUS.md` "Phase 4" has the
measured values; `node test/t24-rover.mjs` is the harness — the t13 name
this table originally assigned was already taken by collide-parity). C30
conformance runs in CI via `make unity-conformance` (t23). Task 15 (rover
ownership/purchase) is **deferred to Phase 5 deliberately**: no Phase 4
criterion touches ownership, the playable proof uses the parked world
rover, and C33 builds purchase-persistence properly for ships — rover
ownership should ride that machinery, not grow a parallel one. The e2e
run added one rule the spec missed: `hold_speed` (GDD), because a parked
rover with only exponential damping creeps downhill forever.

**Playable proof.** A rover is parked near spawn. Walk up to it, press E, your
body sits in the driver seat and the camera moves to the driver's eye point.
Drive it over the terrain — up slopes, over crests, around the camp. A second
player takes the passenger seat and rides along, free to look around. Either
can get out anywhere; both bodies land on the ground, not inside the rover.

This is where the seat and attachment machinery lands. It was spec'd for the
ship (GDD "Vehicles and crew (M2 spec)", PROTOCOL v2 `board`/`disembark`/
`seat_result`); it is **built here, unchanged**, for a vehicle that does not
also have to solve flight. Phase 5 then reuses it.

### Wave 0 — contracts

- `docs/PROTOCOL.md`: activate `board` / `disembark` / `seat_result` and start
  filling `parent_id`/`seat` in the entity row already shipped in Phase 2. The
  input mode byte — shipped in Phase 3.5 as a trailing, optional byte — gains
  mode `2`, ground vehicle (`v = [throttle, steer, 0, 0, 0]`).
- `docs/GDD.md`: the existing "Seats and occupancy" applies as written; add a
  **ground drive model** rule table (accel, top speed, steer rate, grip, slope
  limit, terrain-following suspension) and the rover's seat table.
- `art/manifest.json`: `vehicle.rover.v1` with `seat.driver` and
  `seat.passenger.0` eye-point nodes.

### Task list

| # | Agent | Task | File | Verify |
|---|---|---|---|---|
| 1 | `netcode` | `board`/`disembark`/`seat_result` codec | `server/internal/protocol/seats.go` | `go test ./internal/protocol` |
| 2 | `frontend` | Same, C# side (opcodes `0x000B`–`0x000D` are already declared in `Messages.cs`) | `client-unity/Assets/Net/Messages.cs` | `make unity-codec` (extend `t22` vectors) |
| 3 | `art` | `vehicle.rover.v1` GLB with seat nodes | `art/tools/gen_rover.py` | `render_check.py` |
| 4 | `game` | Ground drive rule table + rover seat table | `docs/GDD.md` | review |
| 5 | `netcode` | Rover entity: state, deterministic spawn, snapshot row | `server/internal/sim/vehicle.go` | `go test ./internal/sim` |
| 6 | `netcode` | `stepRover`: drive model + terrain following | `server/internal/sim/drive.go` | `go test ./internal/sim` |
| 7 | `frontend` | `stepRover`, mirrored | `client-unity/Assets/Sim/` (new `Drive.cs`, engine-free) | `make unity-conformance` (trajectory diff) |
| 8 | `netcode` | Board/disembark validation, occupancy, control repoint | `server/internal/server/seats.go` | `go test ./internal/server` |
| 9 | `netcode` | Seated body composition (ship transform × seat offset) | `server/internal/sim/compose.go` | `go test ./internal/sim` |
| 10 | `netcode` | Driver disconnect: coast, stop, seat freed | `server/internal/server/handoff.go` | `go test ./internal/server` |
| 11 | `frontend` | Rover rendering + camera mount at the seat node | `client-unity/Assets/Game/Vehicle.cs` | `make unity-typecheck` |
| 12 | `frontend` | Input mode switch driven by snapshot occupancy | `client-unity/Assets/Game/Boot.cs` | `make unity-typecheck` |
| 13 | `frontend` | Rover prediction + replay | `client-unity/Assets/Game/Core/Prediction.cs` | `make unity-test` |
| 14 | `frontend` | Board prompt, seat UI, passenger free-look | `client-unity/Assets/Game/Interact.cs`, `Boot.cs` | `make unity-typecheck` |
| 15 | `netcode` | Rover ownership — **deferred to Phase 5** (see the status block: rides C33's purchase machinery) | — | — |
| 16 | `qa` | e2e harness against C26–C32 | `test/t24-rover.mjs` | `node test/t24-rover.mjs` |

### Acceptance criteria

Structurally the old M2 criteria, retargeted at a ground vehicle:

- **C26 Boarding and occupancy.** A boards the driver seat; B sees the
  occupancy within 1 s; A's body is at the composed seat position, deviation
  < 1e-2 m.
- **C27 Server authority.** A dev override forces the rover 4 m under the
  surface: the next snapshot has it on the surface, no penetration.
- **C28 Seat race.** Two clients request the same seat: exactly one gets result
  0, the other result 1, and the snapshot shows one occupant.
- **C29 Refusals.** Boarding from beyond `board_dist` → result 2; disembarking
  while not seated → result 3.
- **C30 Drive conformance.** One input script through the Go and C# sims:
  per-tick pos/quat/vel deviation ≤ 1e-6 over ≥ 1000 ticks, and conformance to
  the GDD drive table within 5%.
- **C31 Passengers produce no vehicle input.** A passenger's movement input
  leaves rover pos/quat/vel invariant; their body stays at the seat position.
- **C32 No one is trapped.** Disembarking at any speed puts the body on the
  terrain within 1 s and within 10 m of the rover, never inside geometry.

---

# Phase 5 — buy a ship, fly it in space

### Where Phase 5 stands (2026-09-02)

Built and green: tasks 1–12 and 14 landed, C33–C39 all PASS
(`docs/QA-STATUS.md` "Phase 5" has the measured values; `t26`/`t27` are
the live harnesses, `t25` the cross-sim gate in CI). The seat machinery
generalised as designed — the ship reuses Phase 4's board/disembark/
composition through a shared SeatBank, and ownership reuses Phase 2's
shop and inventory persistence outright (ship.v1 is an item; possession
IS ownership). Task 13 (cockpit polish) is deferred as the spec itself
suggested ("polish the cockpit last"): ship.v1 already carries the
walk-in cockpit and seat nodes, and polish has no criterion. Task 15 of
Phase 4 (rover ownership) can now ride this machinery whenever a rover
shop entry is wanted — one items.json row plus one spawn branch.

**Playable proof.** Buy a ship from an NPC. It spawns on a pad. Walk up to it,
walk in, take the pilot seat. Fly off the surface, out of the atmosphere, and
around the planet in space — with the planet below reading as a planet. Come
back down and land. A passenger rides along, seated.

Phase 5 is deliberately the last one because it contains the genuinely hard
problem — the surface↔space transition — and it should meet that problem with
seats, control handoff, purchasing and persistence already working and
verified. **Passengers stay seated in flight**: walking around inside a moving
ship is a moving-reference-frame problem, and it is not part of this phase.

### Wave 0 — contracts

- `docs/GDD.md`: "The flight model — M2 context" already specifies the flight
  step; retarget the prose to Phase 5. Add **space regime** rules (where
  gravity and drag stop, how the transition is triggered and what changes at
  the boundary) and **landing** rules.
- `docs/PROTOCOL.md`: input mode `1` (pilot) already specified. Add a regime
  flag bit in the entity `flags` byte reserved in Phase 2 — no new message.
- `art/manifest.json`: `ship.v1` exists and carries `seat.pilot` and
  `seat.passenger.0/1`. Verify the nodes against the GDD seat table; polish the
  cockpit last.

### Task list

| # | Agent | Task | File | Verify |
|---|---|---|---|---|
| 1 | `game` | Space regime + landing rules | `docs/GDD.md` | review |
| 2 | `netcode` | Ship entity + deterministic spawn on the pad | `server/internal/sim/ship.go` | `go test ./internal/sim` |
| 3 | `netcode` | `stepShip` flight model (Go) | `server/internal/sim/flight.go` | `go test ./internal/sim` |
| 4 | `frontend` | `stepShip`, mirrored | `client-unity/Assets/Sim/` (new `Flight.cs`, engine-free) | `make unity-conformance` (trajectory diff) |
| 5 | `netcode` | Regime switch: gravity/drag off above the boundary, hysteresis | `server/internal/sim/regime.go` | `go test ./internal/sim` |
| 6 | `frontend` | Regime switch, mirrored | `client-unity/Assets/Sim/` | `make unity-conformance` (trajectory diff) |
| 7 | `netcode` | Ship purchase + persistent ownership + spawn on request | `server/internal/sim/ownership.go` | `go test ./internal/sim` |
| 8 | `netcode` | Landing: contact detection, settle, grounded state | `server/internal/sim/landing.go` | `go test ./internal/sim` |
| 9 | `frontend` | Ship rendering + walk-in interior + pilot camera mount | `client-unity/Assets/Game/Ship.cs` | `make unity-typecheck` |
| 10 | `frontend` | Pilot input mapping + ship prediction/replay | `client-unity/Assets/Game/Boot.cs`, `Core/Prediction.cs` | `make unity-test` |
| 11 | `frontend` | Space visuals: starfield, planet from outside, horizon fade | `client-unity/Assets/Game/Sky.cs` | `make unity-typecheck` |
| 12 | `frontend` | Flight HUD: speed, altitude, attitude, regime | `client-unity/Assets/Game/Hud.cs` | `make unity-typecheck` |
| 13 | `art` | Cockpit polish pass on `ship.v1` | `art/tools/gen_ship.py` | `render_check.py` |
| 14 | `qa` | e2e harness against C33–C39 | `test/t14-flight.mjs` | `node test/t14-flight.mjs` |

### Acceptance criteria

- **C33 Purchase to pilot seat.** Buy → spawn on the pad → walk in → take the
  pilot seat, all in one uninterrupted first-person session, with the ship
  persisting across a reconnect.
- **C34 Flight conformance.** One input script (hover, banked turn, boost to
  `vmax`, dive, landing) through both sims: per-tick deviation ≤ 1e-6 over
  ≥ 1000 ticks, GDD table within 5%.
- **C35 Transition.** Ascending through the boundary and descending back
  produces no discontinuity in position or velocity, no camera flip, and no
  oscillation at the boundary (hysteresis holds under a scripted hover exactly
  at the threshold).
- **C36 Orbit.** A scripted flight circles the planet in space and returns to
  the pad: no drift off the world, no numerical blow-up, terrain and the planet
  render correctly from every altitude flown.
- **C37 Landing.** The ship touches down at ≤ the GDD landing speed and settles
  grounded with no penetration; a hard landing is refused or penalised per the
  GDD rather than tunnelling.
- **C38 Passenger.** A seated passenger sees the flight from their seat, free
  to look, produces no ship input, and disembarks safely once landed.
- **C39 Latency.** At 100 ms injected latency a scripted pilot run keeps p95
  |predicted − authoritative| position error under 0.5 m with no snap-back.

---

# Phase 6 — host it for real

### Where Phase 6 stands (2026-09-02, night: CLOSED)

C48 went green on run 33693371037 after six instructive failures
(`docs/QA-STATUS.md` "Phase 6" lists all six — each was a future outage
pre-paid). Push to main now reaches the pandas with no human step, smoke
compares `/version` to main's own server hash, and the rollback path is
proven because a smoke bug once fired it against a correct deploy. All
criteria C48–C53 PASS (C52's NetworkPolicy clause waived with probe
evidence). The phase is closed; the game runs, for real, on real metal,
continuously deployed.

Live. The pandas cluster serves the game through Traefik on every node IP
(`ws://192.168.1.163/ws`), build-identity verified; CNPG runs Postgres 18
with two instances; the packaged client joins and plays; t3/t7/t15/t24/t26
all pass against it (20 Hz exact, one-way p95 6.3 ms). C50 is DRILLED:
primary killed → failover in ~60 s, zero row loss; backup restored and
counted. C49, C51, C53 hold. C48 fires on the first merge to main.

Two things the drills caught, both on the record in the RUNBOOK: the
backup CronJob's pg_dump was silently producing empty files (image major
below the server's Postgres 18, the refusal eaten by a pipe — now bash
with pipefail, a size assertion, and the matching major), and this
cluster's k3s NetworkPolicy enforcement is broken for cross-node traffic
(even allow-all blocked; the policy was a landmine that would have severed
the server from Postgres on its next pod restart). C52's NetworkPolicy
clause is therefore WAIVED with that probe as evidence — the fence wants a
CNI repair, not a manifest — while its other clauses (origin allowlist,
per-IP cap, join rate limit, generated credentials) are implemented and
tested. The operator's API proxy is enabled; the workflows are written and
take their first live run at the merge.

**Playable proof.** Push to `main`. CI goes green, and with no further human
step the pandas cluster (k3s, 4 nodes, on the tailnet) is running that exact
build — `/version` says so. A packaged client on the LAN connects through
Traefik and plays the whole game: walk, fight, buy, drive, fly. A node dies
mid-week and no player data is lost.

This is the Deferred table's "deploying somewhere real" trigger firing, so
the deferrals it gated come due: hosted Postgres with replication and
backups, and the origin-check hardening the code has carried as a "before
public exposure" note since Phase 2. What does NOT come due: real accounts
(players are still us — the LAN is the household) and sharding (one process
is nowhere near saturated). The kind stack stays exactly as it is — the
local development path does not change.

**Decisions taken at wave 0 (2026-09-02).** Client exposure through Traefik
on the LAN (the cluster's existing LoadBalancer); GitHub Actions reaches the
cluster by joining the tailnet as an ephemeral node (Tailscale GitHub
Action + the operator's API-server proxy, currently disabled and to be
enabled); Postgres via the CloudNativePG operator (replicated across nodes —
local-path storage is node-local, so replication is what makes "a node dies"
a non-event); images on GHCR pushed by the same workflow with the built-in
token.

### Wave 0 — contracts

- `docs/ARCHITECTURE.md`: a "Production deployment" section — the pandas
  topology, the request path (client → Traefik host rule → Service → pod),
  the CD path (Actions → tailnet → operator API proxy → kubectl), and the
  explicit statement that kind remains the dev path.
- `deploy/` splits: the kind manifests stay put; `deploy/prod/` holds the
  real-cluster kustomization. One server image serves both.
- The server hostname (Traefik host rule) and the `SA_ALLOWED_ORIGINS`
  contract for the origin check (below) are pinned before any manifest.

### Task list

| # | Task | Where | Verify |
|---|---|---|---|
| 1 | GHCR publish workflow: build server image on `main`, tag `latest` + git SHA, BUILD_ID stamped | `.github/workflows/publish.yml` | image pullable, `/version` = SHA |
| 2 | Enable the Tailscale operator's API-server proxy + tailnet ACL grants for a `tag:ci` principal | operator helm values (user's install) | `kubectl --server https://tailscale-operator.<tailnet>` works from a tailnet node |
| 3 | Namespace, scoped ServiceAccount + Role for CD, imagePullSecret for GHCR | `deploy/prod/00-namespace.yaml` etc. | `kubectl auth can-i` matrix |
| 4 | CNPG operator (pinned version) + `Cluster`: 2 instances on different nodes, scheduled backups + a RESTORE DRILL | `deploy/prod/postgres/` | kill the primary; C50 |
| 5 | Server Deployment/Service/Ingress (Traefik, websocket), resources, probes, NetworkPolicies (server→pg only; pg accepts only server) | `deploy/prod/` | C49, C52 |
| 6 | CD workflow: on CI-green `main` — tailscale join → kubectl apply -k → rollout status → smoke `/version == SHA` | `.github/workflows/deploy.yml` | C48 |
| 7 | Origin check: `SA_ALLOWED_ORIGINS` allowlist — empty/absent Origin allowed (native clients send none), browser origins must match; the "must change together" note retired | `server/internal/server/server.go` | unit + C52 |
| 8 | Join hardening for LAN exposure: per-IP connection cap and a hello rate limit | `server/internal/server/` | unit + C52 |
| 9 | Non-default DB credentials via Secret, generated not committed; kind keeps its own | `deploy/prod/` | C52 |
| 10 | e2e against prod: the existing harnesses honour `SA_SERVER_URL` — run t3/t14/t15/t24/t26 against the LAN URL | harness sweep | C49 |
| 11 | Runbook: deploy, roll back (previous SHA tag), restore from backup, read logs | `docs/RUNBOOK.md` | review + the C50 drill follows it |

### Acceptance criteria

- **C48 Continuous deployment.** A push to `main` that passes CI reaches the
  pandas cluster with no human step; `/version` equals the pushed SHA;
  a failed smoke check leaves the previous build serving (rollout undo).
  *Superseded by #152 (2026-12-20): merging to `main` no longer deploys.
  A production release is a manual `workflow_dispatch` of `deploy.yml`
  naming a tested CI run and its exact sha; the rollout, the `/version`
  smoke and its rollback are unchanged. `docs/RUNBOOK.md` "Deploy and
  release".*
- **C49 Real play.** A packaged client pointed at the LAN URL plays the full
  loop — join, fight, buy, drive, fly, land — against the real cluster, with
  the sustain harness holding 20 Hz and one-way p95 under 50 ms on the LAN.
- **C50 A node dies.** Kill the Postgres primary's pod, then drain its node:
  the cluster fails over with zero committed-write loss, and a restore from
  the latest backup is DRILLED, not assumed, following the runbook.
- **C51 Server churn.** Deleting the server pod mid-session: clients
  reconnect on the same token and persistence holds (t15 against prod).
- **C52 Hardening holds.** A browser-origin WS from an unlisted origin is
  refused; Postgres is unreachable from anything but the server pods
  (NetworkPolicy probed, not assumed); DB credentials are not the defaults
  and not in git; the connection cap and hello rate limit refuse a
  flood without disturbing seated players.
- **C53 Dev path intact.** `make up` + the full local sweep still pass
  untouched on kind — production hosting changed nothing local.

### Explicitly still deferred

Real accounts and token signing (players are the household; the trigger
stays "players other than us"), wss/TLS on the LAN (an internal CA every
client must trust buys little on a private LAN — revisit if the LAN stops
being trusted), sharding, and everything else in the table below.

# Phase 7 — accounts, and the site that manages them

### Where Phase 7 stands (2026-09-03)

Built and green on kind: all seven tasks landed, C54–C59 PASS (25 checks,
`docs/QA-STATUS.md` "Phase 7"), the packaged client carries the F1 link
panel, and the site ships inside the server binary. Prod re-verification
rides the merge (CD deploys it; run `t28` against the public URL after).
The run's one catch — argon2's 64 MiB first-choice parameters OOM-killing
a 128Mi pod on the first registration — is fixed and recorded. Still
deliberately absent: password reset email (no SMTP exists; a locked-out
account is admin-fixable via the store) and strict accounts-only join
(coexistence rule stands).
**2026-10-05:** Phase 16 ends the coexistence rule — accounts-only join,
link codes, import and the one-player rule removed; C55/C59 are history there.

**Playable proof.** Visit `https://game.stevenholder.info/`: a landing page
with live stats and how to get the client. Register with email + password.
Your account page mints a link code; type it into the game and you are
playing as your account's player. Change your password, see your credits
and ships on the web, delete the account and everything yours is gone.

**Trigger.** The Deferred table's "real accounts (players other than us)"
armed the moment the public door opened. This lands the minimum: accounts
that ISSUE game identity, not decorate it — the account mints the token.

**Coexistence rule, load-bearing.** Anonymous tokens keep working exactly
as today (join with any fresh token = a guest). Every e2e harness and all
current progress rides them; an account can IMPORT a legacy token to adopt
that progress. Strict accounts-only join is deferred until abuse appears.

### Wave 0 — contracts

- Schema (`002_accounts.sql`): `account` (id, email UNIQUE, argon2id
  `pw_hash`, created), `web_session` (id, account_id, expires),
  `link_code` (code, account_id, expires), `player.account_id` nullable.
  One player per account per world: redeeming a code returns the
  account's existing player token when there is one.
- HTTP API under `/api/` in the game server binary (embedded site via
  go:embed, no build toolchain — the site is plain HTML/CSS/JS, C47's
  spirit applied to the web): register, login, logout, me, link-code,
  redeem (the game client's exchange), import-token, password, delete,
  stats (public). Sessions: HttpOnly SameSite=Strict cookie backed by
  `web_session`; mutating routes require the `X-Requested-With` header
  (CSRF); login/register ride the gatekeeper's per-IP buckets.
- Ingress: the public host rule widens to PathPrefix `/`; the hostless
  LAN rule keeps its three exact paths.
- Unity: an account panel (IMGUI, like everything) that takes a link
  code, redeems it over HTTPS derived from the server URL, stores the
  token in PlayerPrefs and reconnects.

### Task list

| # | Task | Where | Verify |
|---|---|---|---|
| 1 | Migration 002 + store methods (accounts, sessions, codes, import, delete cascade) | `server/internal/store/` | store suite, both engines |
| 2 | Auth: argon2id hashing, session mint/check, login rate limit | `server/internal/web/` | unit |
| 3 | API handlers + embedded site (landing/login/account pages) | `server/internal/web/`, `site/` | `t28` |
| 4 | Token redeem: code → account player token; hello path unchanged | `server/internal/web/`, `server.go` | `t28` |
| 5 | Ingress PathPrefix + landing stats | `deploy/prod/25-ingress.yaml` | live |
| 6 | Unity account panel: enter code, redeem, store, reconnect | `client-unity/Assets/Game/` | typecheck + live |
| 7 | e2e harness against C54–C59 | `test/t28-accounts.mjs` | `node test/t28-accounts.mjs` |

### Acceptance criteria

- **C54 Register/login.** Email+password registers (argon2id at rest, never
  logged), logs in, sessions survive server restarts (DB-backed), a wrong
  password is refused, login is rate-limited per IP.
- **C55 Account-issued identity.** A link code minted on the site, redeemed
  by the client, joins the game as the account's player; redeeming twice
  yields the same player; codes expire and are single-use.
- **C56 The account page tells the truth.** Credits, inventory and
  ownership shown match a live t15-style probe of the same player.
- **C57 Lifecycle.** Password change invalidates other sessions; account
  delete removes account, sessions, codes and owned players — and the
  issued game token is refused afterward.
- **C58 The front door.** The landing page serves publicly with live
  player counts and client instructions; no authenticated data leaks to
  anonymous visitors.
- **C59 Coexistence.** The full existing harness fleet still passes
  unchanged (anonymous tokens live); an imported legacy token's progress
  appears under the account.

# Phase 8 — the interface earns its looter stripes

### Where Phase 8 stands (2026-09-03)

Built and green on kind: all eleven tasks landed, C60/C62–C65 PASS and
C61 PARTIAL (`docs/QA-STATUS.md` "Phase 8"). The entire interface is
code-built UI Toolkit — IMGUI is retired, `grep OnGUI Assets/Game` finds
nothing — with the gallery in `test/out/ui/` as the C60 artifact and
framestats at 120 fps / worst 8.6 ms for C65. Two things only a human
can do remain: eyeball the damage numbers in a live camp fight (C61),
and click a UI Toolkit button (buy / equip / account link) in the
packaged player once — the cmd bytes those clicks send are already
proven byte-identical by t14.

**Playable proof.** The game LOOKS like a looter shooter: shots land with
damage numbers and crits that pop, a hit from behind points behind you, a
compass strip names where the shop and your ship are, the bags are a slot
grid of item cards with rarity color bands, and every panel — HUD, shop,
bags, sheet, map, flight, account — speaks one visual language: Scrapyard
Comic. Nothing about the wire or the sim changes; t2–t28 pass untouched.

**Style: Scrapyard Comic** (GDD "UI style guide" pins the tokens). The
Borderlands school — the HUD as a device the character also sees, angled
panels, thick ink outlines, chunky display type, damage feedback as
spectacle — sized to this game's chunky low-poly world; the extraction
school contributes the grid inventory's utilitarian bones. Research trail
in the phase PR.

### Wave 0 — contracts

- `docs/GDD.md` "UI style guide": the palette (ink/slate/cream/amber +
  the five-tier rarity ramp), typography, the panel construction rules
  (skew, outline, notch), damage-number behavior. The style guide is the
  contract every screen is reviewed against.
- `server/data/items.json`: every item gains `rarity` (common → legendary);
  the defs payload carries it through (additive JSON — old clients ignore
  it, no wire change).
- Tech: Unity UI Toolkit constructed ENTIRELY from C# — no UXML, no USS
  assets, PanelSettings created at runtime; C47's gate stays green. One
  vendored OFL display font (a font file is not a scene asset; license
  text ships beside it). **Spike first**: task 1 proves runtime-only UI
  Toolkit in the packaged player before anything is ported; if Unity's
  asset expectations block it, the recorded fallback is styled IMGUI with
  GUI.matrix skews, and the phase proceeds unchanged above the seam.

### Task list

| # | Task | Where | Verify |
|---|---|---|---|
| 1 | SPIKE: runtime-only UI Toolkit (PanelSettings from code) in the packaged player | `client-unity/Assets/Game/UI/UiRoot.cs` | build + run log line |
| 2 | Style guide in GDD + `Ui.Styles` (tokens as code: colors, spacing, panel factory) | GDD, `UI/Styles.cs` | review + typecheck |
| 3 | Vendored OFL display font + runtime FontAsset | `client-unity/Assets/Game/Resources/Fonts/` | renders in player |
| 4 | HUD port: health/shield bar, ammo mag/reserve split, credits | `UI/Hud*.cs` | screenshots + t-fleet |
| 5 | Damage numbers + crit styling + directional hit indicator | `UI/Combat*.cs` | live camp fight |
| 6 | Compass strip with entity markers (shop, rover, own ship, camp) | `UI/Compass.cs` | bearing unit test + live |
| 7 | Rarity in defs → item cards (color band, icon, hover stats) | data + `UI/Items.cs` | t28/t14 pass + visual |
| 8 | Grid inventory + shop port (buy/equip flows byte-identical on the wire) | `UI/Bags.cs`, `UI/Shop.cs` | t14 unchanged |
| 9 | Map, flight HUD, account panel, interact prompt ports | `UI/` | visual + live |
| 10 | Screenshot gallery per screen (the C60 review artifact) | `test/out/ui/` | files exist |
| 11 | Frame budget re-measured with the new UI | framestats | C65 |

### Acceptance criteria

- **C60 One language.** Every screen conforms to the style guide; the
  gallery in `test/out/ui/` is the review artifact.
- **C61 Combat feedback.** Damage numbers appear on hits with crit
  styling; a directional indicator shows incoming damage; verified in a
  live camp fight.
- **C62 Nothing broke.** The full harness fleet (t2–t28) passes
  unchanged — the refresh is client-side presentation only.
- **C63 The compass tells the truth.** Marker bearings match entity
  positions (unit-tested math, live-checked markers).
- **C64 Rarity end-to-end.** defs carry rarity; shop, bags and loot
  prompts show the band; unknown rarity degrades to common, never breaks.
- **C65 Budget holds.** 120 fps capped, worst frame under 16.7 ms with
  the new UI live (framestats).

# Phase 9 — a world worth walking to

### Where Phase 9 stands (2026-09-03)

Built and green on kind: C66–C71 PASS (docs/QA-STATUS.md "Phase 9").
The kit tiles, the camp and range are rebuilt on layouts, the solver
placed the outpost and the relay, and the audit test holds every site
to the clearance rules. Gallery: poi-range-colony.png,
poi-camp-scrap.png. Owed to a human: eyeballing the two new POIs in a
live walk (no solved routes reach them yet — routes are a natural next
task alongside more POI templates).

**Playable proof.** Stand anywhere and the horizon tells you where to go:
one glowing mast per point of interest, each a different silhouette. Walk
to one and it was BUILT, not stretched — walls tile from a modular kit,
corners belong to posts, nothing clips, and who built it reads at a
glance (Scrapyard lean vs Colony symmetry). Enter it and there is a
reason you came: cover to fight through and a core to loot. The camp is
the first rebuild; two new POIs follow from templates a solver placed.

**Contracts** (wave 0, landed with this section): GDD "World art style
guide" — the two builders, the 4 m module grid, the mast/horizon math,
POI anatomy, the solver's clearance rules.

### Task list

| # | Task | Where | Verify |
|---|---|---|---|
| 1 | Kit generator: wall4/corner/gate4/tower/mast/hab/shack × two faction skins, recipes + manifest ids | `art/tools/gen_kit.py`, `art/recipes/` | `npm --prefix art test` |
| 2 | verify.mjs learns cell bounds: a kit GLB must fit its declared 4 m cells + skirt | `art/tools/verify.mjs` | red on a violating piece |
| 3 | Zone schema v2: `layout` (kit placements on the grid) with colliders DERIVED from it, camp/range migrated | `server/internal/defs`, `server/data/zones/` | go test + t-fleet unchanged |
| 4 | Client renders layouts: tile modules per placement, posts own corners, skirts down — stretched-box path retired | `client-unity/Assets/Game/Structures.cs` | screenshots, no clipping |
| 5 | Camp rebuilt on the Scrapyard kit; spawn + range get Colony dressing | `server/data/zones/`, art | gallery + live look |
| 6 | Masts: emissive tips, per-POI silhouettes; compass discovery gated by the visibility formula | art + `UI/HudView.cs` | bearing + visibility unit test |
| 7 | Placement solver: clearance/slope/spacing rules from the seed, emits zone JSON for review | `server/cmd/server` (new subcommand) | t30 clearance audit |
| 8 | Two new POIs from templates (one Scrapyard loot pocket, one Colony relay), loot cores wired | zones + `server/data/loot.json` | t-fleet + live loot run |
| 9 | QA: gallery per POI, C65 re-run, criteria table | `test/out/ui/`, docs | C66–C71 |

### Acceptance criteria

- **C66 The kit is honest.** Every kit piece passes verify (cell bounds,
  skirt, tri budget); no visual in the world is a unit box scaled past
  its banded axis.
- **C67 Nothing clips.** The rebuilt camp has no interpenetrating
  pieces (pairwise bounds check in the layout validator) and the fleet
  passes unchanged against its colliders.
- **C68 Landmarks work.** Each POI mast's height clears the visibility
  formula for its intended discovery range; compass markers appear at
  discovery range, not before.
- **C69 The solver is a contract.** Same seed, same sites; every
  clearance rule holds, proven by an audit test (t30) not a promise.
- **C70 POIs pay off.** Two new POIs live with guarded loot cores;
  killing the guards and looting the core works end to end (t29-style
  run extended or a sibling).
- **C71 Budget holds.** 120 fps capped, worst frame < 16.7 ms with the
  new world live.

# Phase 10 — missions, parties, and the bounty

### Where Phase 10 stands (2026-09-08)

Built and green on kind: C72–C77 recorded (docs/QA-STATUS.md "Phase
10"). Server: parties, the mission engine (kill/scout/fetch,
party-wide credit, the dispatcher board at the relay), and the bounty
machine (post → race → claim → expire/steal/abandon → re-post), all
wire- or white-box-tested. Client: journal (J), party panel (P),
look+E invites, priority banner, WARLORD compass marker. Owed to
humans: a two-player live session — party up, share a camp fight,
claim one warlord together.

**Playable proof.** Walk to the relay and the dispatcher has work: kill
missions, scout missions, fetch missions — take them alone or invite a
friend (look + E, or the party panel) and every kill counts for both of
you, full pay each. Then the HUD toast fires: a warlord has been sighted
at a POI. First party to accept claims it; kill it together inside 15
minutes or it re-posts for someone else. Everything — offers, claims,
progress, pay — is the server's word; the journal just shows it.

**Contracts** (wave 0, landed with this section): GDD "Missions and
parties", PROTOCOL cmd ops `0x0006`–`0x000C` and events
`0x0007`–`0x000B`, `server/data/missions.json`.

### Task list

| # | Task | Where | Verify |
|---|---|---|---|
| 1 | Party core: membership, invite/respond/leave cmds, roster events, disconnect handling | `server/internal/server/party.go` | unit tests + t31 |
| 2 | Party client: P panel (roster, invite, accept toast), look+E invite path | `client-unity/Assets/Game/UI/` | typecheck + live |
| 3 | Mission registry + per-player persisted state + list/accept/abandon cmds | `server/internal/missions/`, store | unit tests |
| 4 | Progress engine: kill/scout/fetch hooks on existing event paths, party-wide credit, completion pays | server | unit tests + t32 |
| 5 | Dispatcher NPC at the relay + board flow + fetch turn-in | zones, `server/data/missions.json` | t32 |
| 6 | Journal UI (J): offers, active missions, progress bars; HUD objective line + compass marker to the objective POI | `client-unity/Assets/Game/UI/` | screenshots |
| 7 | Bounty lifecycle: warlord archetype, spawn at solver-eligible POI, claim/expiry/release state machine, priority_offer broadcast | server | unit tests |
| 8 | t33: two-client claim RACE (exactly one wins), party-shared completion, expiry re-post | `test/t33-bounty.mjs` | the test |
| 9 | QA: C72–C77 recorded, gallery, fleet unchanged | docs, `test/out/ui/` | criteria |

### Acceptance criteria

- **C72 Parties work.** Invite (both paths), accept, leave, dissolve;
  roster events reach every member; a member's disconnect updates the
  rest within a tick's breath. (t31)
- **C73 Personal missions pay.** Kill, scout and fetch each complete
  end to end and pay their credits exactly once; fetch consumes the
  items at turn-in; abandon works. (t32)
- **C74 Party credit is party-wide.** Two clients in a party: one acts,
  both progress, both get full pay. (t32)
- **C75 The bounty is exactly-one.** Two clients race `mission_accept`:
  one claim, one `"claimed"` refusal — the seat-race proof, replayed
  for missions. (t33)
- **C76 The bounty never wedges.** Expiry releases and re-posts; a
  stolen kill (non-claimant) releases without pay; all-claimants-offline
  releases. (t33 + unit)
- **C77 Nothing else moved.** The full harness fleet t2–t29 passes
  unchanged; frame budget holds with the journal open.

# Phase 11 — skills: what you did is what you are

### Where Phase 11 stands (2026-09-15)

Built and green on kind: C78–C83 recorded (docs/QA-STATUS.md "Phase
11"). Server: the roster and curve, the award engine (metres, damage,
kills, pickups, credits, discovery — batched once a second), movement
efficacy inside both sims, damage/price/loot efficacy and the declared
synergies on the server side, the data-driven unlock gate. Client: the
K panel (ten rows, bars, arrows, reserved greyed), the XP drip and the
LEVEL UP banner. `t34` plays the whole loop over the wire and watches
seven skills move and persist. Owed to humans: the drip and the banner
seen live. Phase 12's artisan loop is next; `shop_sell` is the first
verb it should add, so the Scavenging→Commerce synergy has something to
touch.

**Playable proof.** Open the sheet (K) and ten skills stare back, seven
of them moving: sprint to the camp and Athletics ticks, win the fight
and Marksmanship climbs, drag the loot home and Scavenging pays
Commerce a visible synergy bonus at the shop counter. A level-up
banners mid-fight and your next magazine hits harder. A fresh player's
numbers are exactly 1.0 — nothing changes until trained — and the
conformance suites hold at 1e-6 WITH multipliers live in both sims.

**Contracts** (wave 0, landed with this section): GDD "Skills" — the
ten-skill roster, the frozen RS curve, the efficacy/two-sims
constraint, declared synergies, the K panel.

### Task list

| # | Task | Where | Verify |
|---|---|---|---|
| 1 | skills.json (roster, awards, efficacy, synergies, unlock reqs) + registry parse | `server/data/`, `internal/defs` | go test |
| 2 | Store: skills column (XP map + discovered POIs), migration 004 | `internal/store` | store tests both engines |
| 3 | Curve math, pinned: points(L) landmarks, level-from-XP, both directions | `internal/skills` | unit vs 83 / 101,333 / 13,034,431 |
| 4 | Award engine: hooks on damage/kill, distance (sprint/drive/fly), pickups, commerce, discovery; per-skill ≤1/s batch → skill_xp events | server | unit + wire |
| 5 | Sim multipliers: sprint/drive/fly efficacy in BOTH sims, shipped on the sheet + level-ups, predictor applies; conformance cases at non-unit mults | `internal/sim`, C# mirror | t20/t23/t25 extended |
| 6 | Server efficacy: damage mult, shop prices, loot extra-roll; synergy resolution; unlock gate on purchases | server | unit + t-fleet |
| 7 | Client: sheet state, K panel (rows, bars, synergy arrows, greyed reserved), XP drip + LEVEL UP banner | `client-unity` | screenshots |
| 8 | t34: live loop — sprint/fight/loot/trade/discover, watch seven skills move and persist across reconnect | `test/` | the test |
| 9 | QA: C78–C83, gallery, docs | docs | criteria |

### Acceptance criteria

- **C78 Doing trains.** Every hooked verb awards its skill; events
  batch (≤1/s/skill); XP survives reconnect. (t34)
- **C79 The curve is RuneScape's.** Landmarks pinned by unit test;
  level 92 is half of 99.
- **C80 Efficacy is real and conformant.** Measured deltas at trained
  levels vs 1; C30/C34-class conformance holds at 1e-6 with non-unit
  multipliers in both sims; fresh players are bit-identical to today.
- **C81 Synergies apply and show.** Bonus math unit-tested; the panel
  draws the links.
- **C82 Unlocks gate.** A data-gated purchase refuses below its level
  and passes at it.
- **C83 Nothing else moved.** Fleet t2–t29 unchanged; frame budget
  holds with the panel open.

# Phase 11.5 — the engine swap: Unity out, Godot in

**Why.** Unity's toolchain fought the agent-first, code-first workflow: the
project had to live on `/mnt/c` (Unity fatals on WSL paths), the Editor held a
project lock so `unity compile`/`build` failed while it was open, batchmode
exited 0 on compiler errors, no agent could drive the Editor, and CI never
built the player. On top of that, Unity-the-company and its licensing.

**What made it cheap.** Phase 3.5's split paid off: `Sim`, `Net` and
`Game/Core` referenced no engine, so they moved to `client/shared/` unchanged
(5.1k lines, `git mv`), and the harnesses that drive them through `SimDump`
proved the move before a single engine API was touched. Only the engine-bound
half of `Game/` was rewritten (~6.4k Godot lines for ~7.6k Unity lines), and
there was no scene or prefab to migrate because there never was one (C47).

**Two findings that shaped the port.** The Sim was already in Godot's frame —
right-handed, Y-up, +Z forward — so the Unity build's Z-mirror and every
"rebuild the rotation from two converted axes" workaround simply disappeared;
`Frame.cs` is the identity plus one 180° model flip for −Z-facing glTF. And
`Godot.NET.Sdk` pulls the engine bindings from NuGet, so `dotnet build`
typechecks the whole client with no editor: CI went from compiling 0% of the
client to 100%.

**Engine.** Godot 4.7.2 (.NET), pinned in `client/.godot-version`;
`net8.0` game assembly over `netstandard2.1` shared ones; `gl_compatibility`
renderer so WSLg runs it (since #359 Forward+, with `gl_compatibility` as the
fallback). Export is `godot --headless --export-release`,
Linux and Windows presets from the same Linux box.

### Task list

| # | Task | Where | Verify |
|---|---|---|---|
| M0 | Move Sim/Net/Core/SimDump into `client/`, Godot project skeleton, `godot-cli`, Makefile and CI renames | `client/` | `make godot-gate godot-test godot-codec godot-conformance` |
| M1 | Connect, terrain, local walk with prediction; `Frame`, `InputState`, `Fps`, `TerrainMesh` | `client/godot/Game/` | `make godot-build godot-run` → `world ready`, `colliders:` |
| M2 | Entities, characters, glTF at runtime, animation, structures, props | `AssetRegistry`, `Entities`, `CharacterAnim`, `Structures` | `-dumpNodes char.player`; screenshot |
| M3 | Seats, rover and ship prediction, sky, rocks | `Boot`, `Sky`, `Rocks` | `node test/t24 t26 t27`; screenshot |
| M4 | The interface: HUD, panels, map, journal, party, skills | `UI/`, `Map`, `Missions`, `Skills` | `-uiPanel` gallery |
| M5 | Combat FX, the first-person rig through a SubViewport | `Combat`, `ViewModel` | `-rigArmed` screenshot |
| M6 | Screenshot rig, Windows export, CI export job, docs, `client-unity/` deleted | `Rig.cs`, `.github/`, `docs/` | full `make godot-*` sweep |

### Acceptance criteria

| # | Criterion | Verify |
|---|---|---|
| C84 | Every engine-free assembly moved byte-identical and every SimDump harness stayed green | `make godot-test godot-codec godot-conformance`; `node test/t13 t35` |
| C85 | The client compiles with no editor installed, in CI, including the engine-bound assembly | `dotnet build client/SpaceAdventure.Client.slnx` in `ci.yml` |
| C86 | A player exports headlessly from the command line and joins the deployed server from a cold start | `make godot-build godot-run` |
| C87 | Sign rules pinned headless: mouse-right turns toward facing × up, mouse-up looks up, winding measure, model flip | `godot --headless --path client/godot -- -selftest` |
| C88 | glTF node contract survives the importer (`hand.r` → `hand_r`, clips `idle walk sprint die`) | `-dumpNodes char.player` |
| C89 | The C60 gallery reproduces: HUD, skills, map, bags, armed rig | `-uiShot` with `-uiPanel` / `-rigArmed` |
| C90 | Windows export from Linux | `./client/godot-cli build Windows` |
| C91 | No agent-authored scene or resource; one `Boot.tscn`; no `using Godot` in `shared/` | `make godot-gate` |

# Phase 11.7 — the interface, drawn (2026-09-29)

The HUD earned its stripes in Phase 8; the panels were still lists. This
phase makes the character panel and the backpack graphical — WoW's paper
doll, Borderlands' item cards — on a framework the other panels are
restyled onto next: `ItemSlot` (icon, rarity frame, count, drag source and
target, right-click, tooltip), `Icons` (build-rendered PNGs), `Doll` (the
character's own model in its own viewport). Contract: GDD "Character panel
and backpack", GDD "Equipment", PROTOCOL `equip`/`defs`.

**Playable proof.** Buy the Scout set and the rifle, press C: the
astronaut turns in the middle of the panel wearing what you bought, each
slot framed in its rarity, ARMOR reads 23, DAMAGE reads 25 and climbs with
Marksmanship. Press B: cells and the ship in a 5×4 grid, the worn things
gone from it. Drag the helmet from the bag onto HEAD; right-click it to
take it off.

| # | Task | Where | Verify |
|---|---|---|---|
| 1 | `equip_slots` in items.json, `Equip` validates the set, accessories, unequip, one-slot-per-item | server | `TestEquipSlots` |
| 2 | Scout set + Rabbit's Foot with `armor`/`desc`, at the quartermaster | `server/data` | defs audit |
| 3 | `gen_icons.py` → `art/icons`, staged beside art | `art/tools`, `godot-cli` | icons exist for every item with a model |
| 4 | `ItemSlot`, `Icons`, tooltips, drag/drop | `client/godot/Game/UI/Inventory.cs` | C107 |
| 5 | `CharacterView` (doll, slots, stats, skills), `BackpackView` (grid) | same | C107, C108 |
| 6 | Boot: one modal at a time, equip result redraws, rig `-uiPanel character|backpack`, `-uiBuy a,b,c` | `Boot.cs`, `Rig.cs` | shots |
| 7 | Restyle shop, journal, party onto the framework (cards: `Styles.Card`/`Tile`/`Progress`), map gets the drag grip; skills already had bars | `Panels.cs`, `MissionPanels.cs`, `Map.cs` | C115–C117 |

# Phase 12 — the artisan loop (2026-09-29)

### Where Phase 12 stands (2026-09-29)

Built and green on a bare server: C120–C128 recorded (docs/QA-STATUS.md
"Phase 12"). Server: nodes with health = yields and in-place respawn,
the server-timed channel with every cancel reason, `shop_sell` with the
synergy that waited since Phase 11, the bench and three recipes,
materials spilling on death (and loot finally expiring), `gather_speed`
/ `craft_extra` efficacy with the Engineering→Mining synergy. Art: two
ore clusters, a wreck, a bench, a drill and a cutter. Client: node
models with a depleted state, drill/cut/use prompts that name the
missing tool, the channel bar, the bench panel, the shop's SELL column,
the tool on the doll, the K panel's three new rows. `t36` plays the pad
loop and the walk to the bench over the wire. Owed to humans: a real
death with ore in the bag, a wreck cut under fire, cells crafted with
scrap in hand. Medkits and weapon mods still wait for a `use` verb.

The three reserved skills get their verbs. Ore in the rocks around the
pad, wrecks inside the guarded scrapyard, a workbench at the relay, a
buyer at the pad — and the loop is the walk between them. Raw materials
spill where you die; nothing else does. Contract: GDD "Phase 12 — the
artisan loop" (nodes, the channel, `shop_sell`, recipes, the spill,
efficacy), PROTOCOL `shop_sell` / `gather` / `gather_cancel` / `craft`,
entity type `node`, event `gather_end`, `defs.nodes` / `defs.recipes`.

**Playable proof.** Buy a drill (120 cr), equip it in TOOL, walk to the
rock pile east of the pad and press E on an ore node: a bar fills for
three seconds and two iron ore land in the bag, the node's glow dims
one step. Do it five times and it goes dark; come back in ninety
seconds. Walk to the scrapyard with a cutter, clear the guards, cut the
wrecks for scrap. Die on the way out and the ore and scrap lie where
you fell for two minutes — run back, or lose them to whoever is
closer; the rifle and the credits never left you. At the relay bench,
two ore and a scrap become thirty cells; at Engineering 5 an iron
chest plate out-armors the Scout Suit. Sell the rest to the
quartermaster and watch Commerce pay Scavenging's synergy for the
first time. On K, Mining, Salvaging and Engineering are no longer grey.

**Contracts** (wave 0, this section): GDD "Phase 12 — the artisan
loop" and the roster/synergy edits; PROTOCOL opcodes `0x000F`–`0x0012`,
event `0x000E`, entity type `0x0008`, the new refusal codes, the `defs`
additions. The task table below IS the brief set — every row is one
dispatch with its contract in the GDD/PROTOCOL paragraph it names, as
Phases 3–11.7 did (no `docs/tasks/` files since Phase 2).

### Task list

Wave 1 lands the wire and the data with no substance (every new verb
answers, every node spawns, nothing yields); wave 2 fills it in
parallel; wave 3 is `qa`.

| # | Wave | Task | Where | Verify |
|---|---|---|---|---|
| 1 | 1 | Data: `nodes.json`, `recipes.json`; tools, materials, `armor.plate.iron`, per-item `value`/`supersedes` in items.json; `npc.workbench` + tool prices in npcs.json; node loot tables; skills.json un-reserves the three, adds their efficacy and Engineering→Mining; zone placements (spawn ×3 iron + ×1 copper, outpost ×2 wreck, relay bench) | `server/data` | defs audit test |
| 2 | 1 | Registry + payload: parse nodes/recipes/value/supersedes, ship `nodes`, `recipes`, `constants.sell_rate`; still under 64 KiB | `internal/defs` | `go test ./internal/defs` |
| 3 | 1 | Constants both ends: opcodes `0x000F`–`0x0012`, event `0x000E`, `EntityTypeNode` 8 | `protocol.go`, `Messages.cs` | `go build` + `dotnet build` |
| 4 | 1 | Node entity: `sim.Ent` kind Node, `NodeState{Yields, RespawnTicks}`, zone spawn branch (`type:"node"`), registered step that respawns, `health` = yields | `internal/sim`, `server.go` | `TestNodeDepletesAndRespawns` |
| 5 | 1 | Skeleton handlers: `gather` walks every pre-channel refusal and ends at `not_implemented`; `gather_cancel` answers `not_gathering` | `server/cmd.go` | `TestHandleCmdPhase12Skeleton` |
| 6 | 1 | `sim.SellAt` (value, `sell_rate`, bonus, worn refusal, atomic) + handler + Commerce XP — landed with wave 1: it was smaller than its skeleton | `internal/sim`, `server/cmd.go` | `TestSellAt` |
| 7 | 2 | The channel: `gatherNode`/`gatherTicks`/`gatherFrom` on the client struct, stepped in `tick()`; cancel on move/hit/death/disconnect/verb; yield roll + grant + node `−1` + XP + `gather_end` outside `s.mu` like pickups | `server/gather.go` | `TestGatherChannel` |
| 8 | 1 | `sim.Craft` (inputs out, output in, atomic per call, bonus units) + handler + Engineering XP — landed with wave 1; the `craft_extra` roll waits for task 10 | `internal/sim`, `server/cmd.go` | `TestCraft` |
| 9 | 2 | Death spill: materials → loot drops at the body (queued under `s.mu`, granted via Mutate, added after); register `StepLoot` so drops finally expire | `server/npcs.go`, `internal/sim/loot.go` | `TestDeathSpillsMaterials`, `TestLootExpires` |
| 10 | 2 | Efficacy: `gather_speed` (floored), `craft_extra`, `sell_bonus` read, tool `supersedes`, `unlock_requirements` on `tool.drill.mk2` | `server/skillsengine.go` | unit |
| 11 | 2 | Art: `gen_nodes.py` → `prop.node.ore.iron`, `prop.node.ore.copper`, `prop.wreck`, `prop.bench`, `tool.drill`, `tool.cutter` (manifest + icons) | `art/` | `verify.mjs` + icons exist |
| 12 | 2 | Client: node entity type → model from `defs.nodes`, depleted state (0.6 scale, dark), prompts `drill`/`cut`/`use` | `Entities.cs`, `Interact.cs` | shot |
| 13 | 2 | Client: E sends `gather` / opens the bench, channel bar under the crosshair for `duration`, `gather_end` clears it and drips the yield | `Boot.cs`, `HudView.cs` | shot |
| 14 | 2 | Client: bench panel — recipe cards (have/need, locked, CRAFT), material counts | `UI/BenchPanel.cs` | shot |
| 15 | 2 | Client: shop SELL column (unit price with synergy, click one, shift-click stack) | `UI/Panels.cs` | shot |
| 16 | 2 | Client: skills rows un-grey + the new arrow; tool slot on the doll | `SkillsPanel.cs`, `Inventory.cs` | shot |
| 17 | 2 | Rig: `-uiPanel bench`, `-uiGatherDemo`, `-uiSellDemo`, `-uiSpillDemo` | `Rig.cs`, `Boot.cs` | shots |
| 18 | 3 | `t36-artisan.mjs`: buy + equip drill, gather (timing, move-cancel, no-tool, locked), sell (price, XP), craft (atomic, locked), die with ore → spill → recover, three skills persist across reconnect | `test/` | the test |
| 19 | 3 | QA: C120–C128, gallery, docs | docs | criteria |

### Acceptance criteria

- **C120 Nodes exist and deplete.** Three iron and one copper node spawn
  at the pad, two wrecks inside the outpost walls, all as type `0x0008`
  with `health` = yields; five yields dark an iron node and ninety
  seconds relight it. (t36)
- **C121 The channel is server-timed.** `gather` returns `duration`; the
  yield lands `duration` later (±1 tick), never before; moving 0.5 m
  ends it `moved`, damage ends it `hit`, an empty tool slot refuses
  `no_tool`, copper below Mining 10 refuses `locked`, a full bag refuses
  `no_space` before the bar ever starts. (unit + t36)
- **C122 Selling pays.** Four iron ore at the quartermaster → 12 cr at
  `sell_rate` 0.5; Commerce XP moves; at Scavenging > 1 the unit price
  is visibly higher — the synergy declared in Phase 11 finally applies.
  Ammo has no value and refuses `unsellable`; a worn plate refuses
  `equipped`. (unit + t36)
- **C123 Crafting is atomic and gated.** `recipe.cells` consumes 2 ore +
  1 scrap and yields 30 cells; short one scrap → `missing_materials`
  with nothing consumed; the plate below Engineering 5 → `locked`;
  `qty: 3` is three crafts or none. (unit + t36)
- **C124 Death spills the raw.** Die holding ore and scrap: one loot
  drop per stack at the body, bag empty of materials, rifle, tools,
  credits and cells intact; walking back recovers them (Scavenging XP);
  an untouched drop is gone at 120 s. (unit + t36)
- **C125 Three skills move and stay.** Mining, Salvaging and
  Engineering each raise `skill_xp`; levels survive reconnect. (t36)
- **C126 Efficacy is real.** Channel time shortens per Mining level and
  floors at 1.0 s; `craft_extra` rolls; Engineering→Mining shows on the
  panel and shortens the bar; the mk2 drill satisfies an iron node.
  (unit + shot)
- **C127 Seen.** Node models with a depleted state, the channel bar, the
  bench panel, the SELL column, three un-greyed rows and a fourth arrow
  — via the rig. (shots)
- **C128 Nothing else moved.** t14, t34, t35 and the whole `godot-*`
  sweep green; a player who never touches a node plays exactly the
  game they had. (sweep)

# Phase 13 — use, modify, and the hotbar (2026-09-30)

### Where Phase 13 stands (2026-09-30)

Built and green on a bare server: C129–C136 recorded (docs/QA-STATUS.md
"Phase 13"). Server: `use` with the GDD's order and per-connection
cooldowns, the medkit and the scanner, mods applied wherever a weapon
table is read, the mag clamp that hands rounds back. Client: the
twenty-slot hotbar (references, defaults on E and R, `user://sa.cfg`),
drag from the bag or the doll, right-click USE, cooldown sweeps, the
shift row, the prompt reading whichever key holds interact, scan pings
on the compass, MOD under WEAPON with live DAMAGE / MAGAZINE / RANGE.
`t37` plays the medkit over the wire. Owed to humans: dragging on a
real mouse, a barrel mod's 140 m hit, a scan in the scrapyard.

Phase 12 put ore in the bag and a bench at the relay; this phase gives
the bench things worth making and the player a bar to put them on. A
`use` verb for consumables and gear abilities, weapon mods that spend
the copper tier, and a twenty-slot hotbar the player fills by dragging.
Contract: GDD "Phase 13 — use, modify, and the hotbar", PROTOCOL `use`
(`0x0013`), `defs` `consumable` / `ability` / `mod` blocks, `mod` in
`equip_slots`. The hotbar is client state and never on the wire.

**Playable proof.** Craft two medkits and a scanner at the bench. Open
the backpack and drag a medkit onto the hotbar's 1; drag the scanner,
worn in GADGET, onto Q. Walk into the scrapyard, take a hit, press 1:
health jumps 50, the cell darkens and sweeps back over eight seconds,
its count reads 1. Press Q: three ore markers and a drop light the
compass for twenty seconds. Hold Shift and the bar shows the other
row. E still drills and R still reloads, because they are on the bar
too, and moving interact to F makes the world prompt say `F · drill`.
At Engineering 12, a barrel mod on the rifle reads RANGE 160 on the
sheet and lands hits at 140 m that used to miss.

**Contracts** (wave 0, this section): GDD "Phase 13 — use, modify, and
the hotbar" and the `mod` slot line under Equipment; PROTOCOL opcode
`0x0013`, the four refusal codes, the `defs` additions. Task table is
the brief set, as before.

### Task list

Wave 1 lands the verb, the data and the mod slot (a medkit heals, a mod
changes a number); wave 2 builds the bar and the panels; wave 3 is `qa`.

| # | Wave | Task | Where | Verify |
|---|---|---|---|---|
| 1 | 1 | Data: `consumable.medkit`, `gadget.scanner`, `mod.barrel` / `mod.mag` / `mod.coil` with their blocks and values; `mod` in `equip_slots`; five recipes in recipes.json | `server/data` | defs audit test |
| 2 | 1 | Registry + payload: `Consumable`, `Ability`, `Mod` on `Item`; audit that a consumable's cooldown and a mod's deltas are sane; `equip_slots` carries `mod` | `internal/defs` | `go test ./internal/defs` |
| 3 | 1 | Constants both ends: `OpUse` `0x0013` | `protocol.go`, `Messages.cs` | build |
| 4 | 1 | `sim.ApplyMod(weapon, mod) defs.Weapon` (deltas add) and every weapon-table read goes through the worn mod: `ResolveShot`, `reload` (clamp, never empty), fire-interval check | `internal/sim`, `server/` | `TestApplyMod`, `TestReloadWithMagMod` |
| 5 | 1 | `use` handler: the GDD's validation order, per-connection cooldown map, gather channel cancelled, `consumable.medkit` heals through `sim.Heal` (capped, `no_effect` at full), `gadget.scanner` pings nodes and drops within range | `server/use.go`, `internal/sim` | `TestUseMedkit`, `TestUseScanner`, `TestUseRefusals` |
| 6 | 2 | Client defs: `ConsumableDef`, `AbilityDef`, `ModDef` on `ItemDef`; `Character` stats apply the worn mod (DAMAGE / FIRE RATE / MAGAZINE / RANGE) and the magazine display clamps | `Defs.cs`, `Character.cs` | `dotnet build` + sheet shot |
| 7 | 2 | `Hotbar` model: twenty `HotbarRef {kind, id}`, defaults (E interact, R reload), `user://sa.cfg [hotbar]` load/save, key table `1 2 3 4 5 Q E R T F` × Shift | `UI/Hotbar.cs` | `TestHotbarDefaults` in the headless self-test |
| 8 | 2 | `HotbarView`: ten cells bottom centre, key labels, icons via `Icons`, counts from the bag, greyed when empty/unworn, cooldown sweep from the `use` result, shift row swap while Shift is held | `UI/Hotbar.cs` | shot |
| 9 | 2 | Firing: keys route through the bar — `item`/`ability` send `use`, `interact`/`reload` call the old paths; the world prompt reads the key that holds `interact`; `use` results and refusals to the HUD | `Boot.cs`, `Interact.cs` | shot + t37 |
| 10 | 2 | Drag: `ItemSlot` drags from the backpack (consumables) and the character panel (gear with `ability`) drop onto a cell; cell → cell moves; right-click clears; right-click USE on a bag consumable | `UI/Inventory.cs`, `UI/Hotbar.cs` | shot |
| 11 | 2 | Character panel: MOD slot under WEAPON; bench cards for the five recipes (no new code expected — verify) | `UI/Inventory.cs` | shot |
| 12 | 2 | Compass: scan pings as markers for `scan_show`, one toast | `Hud.cs`, `UI/HudView.cs` | shot |
| 13 | 2 | Art: `gen_icons` covers the new items (medkit, scanner and mods get small models or initials tiles — decide by what reads at 96 px) | `art/` | icons exist or initials fall back |
| 14 | 2 | Rig: `-uiHotbarDemo` (fills the bar locally: a medkit on 1, scanner on Q, a cooldown sweep on 1), `-uiShift` (hold Shift for the shot) | `Rig.cs` | shots |
| 15 | 3 | `t37-use.mjs`: buy medkits at the quartermaster (stocked, GDD); `use` at full → `no_effect`; walk t34's route into the camp, take a hit, `use` → +50 and `cooldown: 8`, a second inside 8 s → `cooldown` with `ready_in`, the bag count drops by one; the rifle → `unusable`, the unworn scanner → `not_owned`; `use` mid-channel at the pad ends the gather `cancel`. The scanner's pings and the mods' numbers are unit-tested and photographed (they are bench-made behind Engineering levels the harness cannot reach in one life) | `test/` | the test |
| 16 | 3 | QA: C129–C136, gallery, docs | docs | criteria |
| 17 | 2 | Selling as a bag gesture (WoW): right-click sells one, Shift the stack, while a shop is open; the SELL column goes | `UI/Inventory.cs`, `UI/Panels.cs` | shot |
| 19 | 2 | Display and settings: 1080p canvas scaling in project.godot, SETTINGS off the Esc menu (display mode, UI scale, mouse sensitivity), `[settings]` in sa.cfg, applied at boot; Shift row gated off | `project.godot`, `UI/SettingsPanel.cs`, `Boot.cs` | shots at 1080 and 720 |
| 18 | 2 | Buyback: per-connection sale log (12, newest last), `shop_list` carries it, `shop_buyback` returns the newest sale whole at the shop's price; BUYBACK tab on the shop | `server/shop.go`, `cmd.go`, `UI/Panels.cs` | `TestShopBuyback`, t36 |

### Acceptance criteria

- **C129 `use` heals and cools.** A carried medkit heals 50 capped at
  max, one unit leaves the bag, the result carries `cooldown: 8`; a
  second `use` inside 8 s refuses `cooldown` with `ready_in`; at full
  health `no_effect` and nothing consumed; dead → `dead`; a medkit not
  carried → `not_owned`; the rifle → `unusable`. (unit + t37)
- **C130 The scanner pings.** Worn in GADGET, `use` returns every node
  and drop within 120 m with positions and node health; unworn →
  `not_owned`; 30 s cooldown; the compass draws them for 20 s. (unit +
  t37 + shot)
- **C131 Mods change the numbers everywhere.** `mod.barrel` lands a hit
  at 140 m that misses bare; `mod.mag` reloads to 40 and a mag of 40
  clamps to 30 on the next reload after the mod comes off, rounds never
  vanish; `mod.coil` deals 30; the sheet's DAMAGE / MAGAZINE / RANGE
  read the same numbers the server uses. (unit + t37 + shot)
- **C132 The bar fires.** 1–5 Q E T Z X fire their slots; Shift + key
  fires the second row; F interacts, R reloads only with a gun worn,
  neither is on the bar; a shop or bench panel closes when the player
  walks more than `ui_close_dist` from its NPC. (t37 for the wire half,
  shots and the self-test for the rest)
- **C133 The bar is filled by dragging.** Backpack → cell for a
  consumable, character panel → cell for a worn gadget, cell → cell
  moves, right-click clears, drop on occupied replaces; the layout
  survives a restart through `user://sa.cfg`. (rig drag demo + shot)
- **C134 The bar draws its state.** Key labels, icons, bag counts,
  greyed at 0 or unworn, a cooldown sweep for exactly the result's
  seconds, the shift row while Shift is held. (shots)
- **C135 Recipes exist.** Five new bench cards, medkit at Engineering
  3, scanner at 6, barrel and mag at 12, coil at 15; copper is spent
  for the first time. (defs audit + shot)
- **C137 Selling is a bag gesture.** With a shop open, right-click on a
  bag stack sells one and Shift-right-click the stack; the bag's hint
  says so; with no shop open right-click equips or uses as before. (shot
  + t36's `shop_sell`)
- **C138 Buyback.** A sale lands on the list at what the shop paid,
  `shop_list` carries it, `shop_buyback` returns the newest sale whole
  for that price and removes the entry, refusals leave it, twelve kept,
  gone at logout; the shop's BUYBACK tab lists them with BUY BACK.
  (unit + t36 + shot)
- **C139 Display and settings.** The UI is laid out for 1920×1080 and a
  smaller window scales it down as one piece (no overlap), a larger one
  up; SETTINGS off the Esc menu switches windowed / windowed fullscreen
  / fullscreen, UI scale and mouse sensitivity, and they survive a
  restart. (shots at 1920×1080 and 1280×720)
- **C140 The Shift row is off.** Shift + key does nothing on the bar;
  the twenty slots and their saves stay for later. (self-test)
- **C136 Nothing else moved.** t14, t34, t36 and the whole sweep green;
  a fresh profile plays the game it had. (sweep)

# Phase 14 — wildlife (2026-10-05)

### Where Phase 14 stands (2026-10-05)

Built and green on a bare server: C142–C147 recorded (docs/QA-STATUS.md
"Phase 14"). Nine herds, 25 members, wandering; `t41` plays the proof
herd end to end. Owed to humans: the walk east with a real client, and
whether a herd reads as alive or as scenery that twitches.

PR #57 shipped 69 creatures as hostile archetypes and not one of them is
in the world: the zones place five grunts, three gunners and the vendors.
This phase puts the library on the ground as **herds** in the open country
between the POIs, gives them a wander leg so the planet moves when nobody
is shooting at it, and gives a creature kill a creature's loot instead of a
raider's helmet. Contract: GDD "Wildlife — herds and wandering (Phase 14)",
`server/data/wildlife.json`. No wire change: a herd member is an NPC
entity like a grunt, announced by the same `spawn` frame with its `mob.*`
def, drawn by the client's existing mob renderer.

**Playable proof.** Walk a hundred metres east of spawn. Four green blobs
are grazing on the slope, each drifting a few metres and stopping. One
notices you and the others follow a moment later; kill one and it drops
scrap, not ammo; twenty seconds later it is back where it stood. The camp
grunts, meanwhile, have not moved a step.

**Herds** (the `poi` solver's sites at `-flatten 6 -falloff 4 -spacing 45
-slope-max 20`, nearest first; 25 members):

| herd | def | n | site | spread | wander |
|---|---|---|---|---|---|
| `herd.blobs.east` | `mob.blob.green_blob` | 4 | 11 (99 m from spawn — the proof herd) | 5 | 10 |
| `herd.birbs.north` | `mob.blob.birb` | 3 | 3 | 4 | 12 |
| `herd.dinos` | `mob.big.dino` | 2 | 5 | 5 | 8 |
| `herd.mushnubs` | `mob.blob.mushnub` | 4 | 10 | 5 | 6 |
| `herd.drones` | `mob.mech.eye_drone` | 3 | 23 of a 24-site run at `-spacing 40` (site 4 sat 26 m off the camp route and shot t16's walker) | 6 | 10 |
| `herd.scolitex` | `mob.alien.scolitex` | 3 | 8 | 6 | 8 |
| `herd.imps` | `mob.dungeon.imp` | 3 | 12 | 5 | 10 |
| `herd.yeti` | `mob.big.yeti` | 1 | 1 | 0 | 15 |
| `herd.frogs` | `mob.big.frog` | 2 | 9 | 4 | 8 |

Site directions are the solver's output for seed 1337, recorded in
`wildlife.json` and reviewed there, as zones are. One more rule than the
solver knows: a herd centre stays `aggro_radius + wander + 5 m` clear of
the committed harness route (`test/out/route-camp.json`), because t16 and
t17 walk it unarmed; t41 asserts it.

### Task list

Wave 1 lands the data and the herds standing still; wave 2 makes them
walk; wave 3 is `qa`.

| # | Wave | Task | Where | Verify |
|---|---|---|---|---|
| 1 | 1 | Data: `wildlife.json` with the nine herds; `loot.wild.small` / `loot.wild.big` / `loot.wild.mech` in loot.json (scrap, ore, potions, a charm — no armor, no ammo except the mechs); `ROLES` in `art/tools/mobs.mjs` point swarm+flyer, brute+lurker, drone+walker at them (raiders keep `loot.grunt`) and `mobs.json` + `CATALOG.md` regenerated | `server/data`, `art/tools` | defs audit test, `npm --prefix art test` |
| 2 | 1 | Registry: `Herd` type, `Herds` on `Registry`, `wildlife.json` loaded and audited per the GDD table, `ComposeHerd(h, radiusFn) []Placement` (golden-angle disc, outward yaw) | `internal/defs` | `TestWildlifeAudit`, `TestComposeHerd` |
| 3 | 1 | Placement: herds after the rover, in file order, ids continuing; `npcAI.wander` set from the herd | `server/server.go` | `TestWildlifePlaced` (count, ids after the rover, posts within spread) |
| 4 | 2 | The leg: `PATROL` with `wander > 0` picks, walks at half speed, pauses, repeats per the GDD param table; any other state drops the leg | `server/npcs.go` | `TestWanderStaysInRadius`, `TestWanderZeroIsInert`, `TestWanderDropsOnAggro` |
| 5 | 3 | `t41-wildlife.mjs`: C142–C146 over the wire (herd counts from `spawn` frames, a watched far member's track, the walk east to the proof herd, a kill, the drop, the respawn) | `test/` | `node test/t41-wildlife.mjs` |
| 6 | 3 | Record: QA-STATUS "Phase 14", this section's status line | `docs/` | — |

### Acceptance criteria (C142–C147)

- **C142 Herds exist.** A joiner's `spawn` frames carry exactly the
  members `wildlife.json` declares, by def and count, with ids above the
  rover's. (t41)
- **C143 Placed clear and apart.** Every member stands within
  `spread + 1 m` of its herd centre on the surface; no two members of a
  herd are closer than their archetype's diameter; every herd centre is
  `>= 30 m` from spawn and from every zone origin. (audit test + t41)
- **C144 They wander.** A member with no player inside its `aggro_radius`,
  watched for 30 s from spawn, moves at least 2 m in total and is never
  more than `wander + 2 m` from its post. (t41, a far herd)
- **C145 They fight, drop and return.** Walking into the proof herd draws
  aggro (a member closes and `hit` events land); killing a member emits
  its `death`, spawns a drop whose contents come from a `loot.wild.*`
  table, and `npc_respawn` later it stands at its post again at full
  health. (t41)
- **C146 The camp has not moved.** A camp grunt's position over 30 s of
  idling is unchanged to 0.01 m; t16 and t17 stay green. (t41 + sweep)
- **C147 Nothing else moved.** The whole sweep green; conformance
  untouched (NPC motion is not in it). (sweep)

# Phase 15 — the launcher (2026-10-05)

### Where Phase 15 stands (2026-10-05)

Shipped: #66 (+ #67, a flaky audit test), release `v2026.10.05-949963b`
= 1.0.51. C148–C152 recorded (docs/QA-STATUS.md "Phase 15"); the user's
Windows install opened the launcher at its own size and PLAY went
straight into the game. Owed: the first update *through* the launcher
(`UPDATING … %` → restart → `UP TO DATE`) is the next release — watch it.

The 2026-10-05 playtest: an update opened the game full screen with a
black world and `UPDATING…` at the top, and nothing else worked until the
restart. Phase 7's accounts also need a place to log in that is not the
HUD. This phase puts a small launcher window in front of the game: it
owns the update, shows whether the server is up, and hands over on PLAY.
Same executable, same Velopack package. Login is NOT in this phase; its
column is reserved. Contract: GDD "Launcher (Phase 15)".

**Playable proof.** Launch the installed client. A 560×360 window, not
the game: `CHECKING FOR UPDATES…`, then either `UP TO DATE · v1.0.42` or a
progress bar that fills, a restart, and the same window again now up to
date. `SERVER · ONLINE · 1 PLAYING`. Press PLAY: the window becomes the
game at your saved display mode and connects as before. Pull the network
cable first and the launcher says the check failed and lets you play the
installed build anyway.

### Task list

| # | Wave | Task | Where | Verify |
|---|---|---|---|---|
| 1 | 1 | `Launcher` model: the pure state machine of the GDD table (`Checking`, `Updating`, `Restarting`, `UpToDate`, `DevBuild`, `Offline`), events in, line text + PLAY-enabled out | `client/godot/Game/UI/Launcher.cs` | `-selftest` transition checks |
| 2 | 1 | `LauncherView`: the 560×360 window (content scale `Disabled`, centred, fixed), header + build label, reserved account column, status column with progress bar, server line, PLAY / QUIT; Scrapyard Comic styles from `Styles.cs` / `Panels.cs` | `UI/Launcher.cs` | shots |
| 3 | 1 | Boot: launcher mode unless `Rigged` or `-play`; `UpdateThenConnect` split into the update step feeding the model (5 s check budget, failures → `Offline`) and `Play()` (apply settings, restore stretch, hide, connect); server line poll from the derived site URL every 10 s; in-session banner untouched | `Boot.cs` | `make godot-run` unchanged, shots |
| 4 | 1 | Rig: `-uiLauncher <state>` forces a state with fake version/server text; shots of all six states at the launcher's own size into `test/out/ui/p15-launcher-*.png` | `Boot.cs` rig block | shots |
| 5 | 2 | End to end: `SA_UPDATE_SOURCE` local feed (`vpk pack` two versions as #44 did) — launcher updates, restarts, shows `UpToDate`, PLAY connects | manual on a Windows install | the record below |
| 6 | 2 | Record: QA-STATUS "Phase 15" | `docs/` | — |

### Acceptance criteria (C148–C152)

- **C148 Launcher first.** An installed/packaged client and `make
  godot-play` open the 560×360 centred window, never the game; the world
  is not built or shown before PLAY. `-uiShot`, `-quitAfter`, `-selftest`,
  `godot-cli run`/`dev` and `-play` skip it; `make godot-run` still prints
  `world ready`.
- **C149 The six states.** Each renders per the GDD table (shots); the
  transitions hold in `-selftest`; a check that takes longer than 5 s or
  throws lands in `Offline` with PLAY enabled; `DevBuild` when not
  installed.
- **C150 PLAY.** Applies the saved display mode and canvas stretch, hides
  the launcher, connects; the HUD, the F1 account panel and the in-session
  update banner behave exactly as before.
- **C151 Server line.** `ONLINE · N PLAYING` from `/api/stats` against the
  derived site URL; `UNREACHABLE` on failure; PLAY unaffected either way.
- **C152 Nothing else moved.** Sweep green; the account column is empty
  and the layout leaves it room.

# Phase 16 — accounts only, launcher login, characters (2026-10-05)

### Where Phase 16 stands (2026-10-06)

**A, the door — MERGED (#70).** Sign in / create account in the launcher,
`game-login` → bearer session, strict join (1008 + the refused counter),
link codes and the F1 panel gone, migration 005. Three bugs found on kind
and fixed on the way: the migration's clash rename collided with itself
(now the whole token as suffix), the unknown-email dummy argon2 hash was
a 64 MiB literal that OOM-killed the 128Mi pod (now built from the real
19 MiB parameters), and an account delete with a character still
connected resurrected the row from the disconnect save (now `Server.Kick`
discards the live identity and closes 1008). t28: 36 strict / 34 guests.

**B, the characters — built, this PR.** Four bodies (`char.player.f` from
human.py's gender macro, `char.ubc.f` from the Superhero_Female gltf; 40
new armor glbs, plus the 10 the male UBC body never had), the spawn row
carries `name\0body`, `game-login` mints nothing, PLAY opens the character
select (list, create with name + M/F + COLONIST/VANGUARD, the body on a
turntable in the main viewport), the chosen body is the local body and
its first-person arms. C153–C160 recorded (docs/QA-STATUS.md "Phase 16").
t28: 41 strict / 39 guests. Owed to the Windows install against prod:
the proof below end to end, and a second client seeing both bodies.

Phase 7 built accounts that issue game identity and kept every other
door open: anonymous tokens join as guests, the site mints link codes,
the game's F1 panel redeems them, one player per account. Right for a
harness-driven build; wrong for a game people sign up for. This phase
puts sign-up and sign-in in the launcher, **closes the other doors**, and
gives an account **characters**: PLAY opens a character select, a new
character picks a name, a gender and a model, and the world is joined as
that character. Contract: GDD "Accounts, launcher login and characters
(Phase 16)". Two PRs: **A, the door** (tasks 1–9) and **B, the
characters** (10–20); B is not playable without A, A is playable alone
with the account's existing player auto-selected.

**Playable proof.** Launch the installed client. Left column: `EMAIL`,
`PASSWORD`, `SIGN IN`, `CREATE ACCOUNT`, `Sign in to play`; PLAY is dark.
Create an account: `SIGNED IN · steve@…`, PLAY lights. PLAY: the game
window opens on a dark stage and an empty character list with the create
form up. Type `Kade`, toggle `F`, toggle `VANGUARD` — the body on the
stage swaps each time — CREATE. The list shows Kade; PLAY — you are Kade,
the nametag says so, your hands are hers, and the account page on the
site lists her with her credits. Quit, relaunch: still signed in; PLAY
shows Kade pre-selected. Make a second character; `Kade` again is `NAME
TAKEN`. `SIGN OUT`: PLAY goes dark. Change the password on the site,
relaunch, PLAY: `SIGNED OUT · sign in again`.

**Shape.** Two new HTTP routes, one new column, one spawn-row extension:

- `POST /api/game-login {email,password} → {session,name}` — the site
  login's check, the site's 30-day session returned in the body;
  `withAccount` accepts it as a bearer token. `GET`/`POST
  /api/characters` on it. No player token on disk, ever.
- `player.body` (default `char.player`), a partial unique index on
  character names, five per account. Removed: `/api/link-code`,
  `/api/redeem`, `/api/import-token`, the `link_code` table, the site's
  mint/import section, the client's `AccountView`, `RedeemLinkCode`, the
  F1 binding and the menu row, `ResolveToken`'s guest mint,
  `AccountPlayerToken`'s one-player rule.
- Player spawn `data` = name, plus `\0` + body id when the body is not
  `char.player` — byte-identical for every player the harness makes.
- Two new bodies, `char.player.f` and `char.ubc.f`, each with the full
  armor set (`armor.py` `BODIES` grows by two: 61 → ~91 pieces). This is
  the phase's one real art cost; the UBC spike's notes (smoothed wrap
  needs 4 passes, not 12) apply to both UBC bodies.
- Kept for the machines: a storeless server seats anyone, `SA_GUESTS=1`
  does on kind. Production sets neither; a Go test and a strict-mode
  `t28` check prove the refusal.

**Supersedes** Phase 7's coexistence rule (C59), C55's link codes and its
one-player rule. Those rows stay in QA-STATUS as history.

### Wave 0 — contracts

- Routes: `POST /api/game-login` (login bucket; 200 `{session, name}`,
  401 one body, 429); `GET /api/characters` → `[{token, name, body,
  credits, last_seen_ms}]`; `POST /api/characters {name, body}` → one row
  (400 bad name/body, 409 taken or full); `POST /api/logout` ends a
  bearer session too. `withAccount`: cookie or `Authorization: Bearer`.
- Join: with a store and `SA_GUESTS` unset, `srv.join` loads the token's
  row; none or `account_id` NULL → `closeCode(1008)`, no entity, a
  `space_adventure_join_refused_total` on `/metrics`. A character token's entity takes
  the row's name and body; `hello.name` is ignored for it. Storeless or
  `SA_GUESTS=1` → today's path.
- Wire: player spawn `data` = `name` | `name\0body`. `test/lib/wire.mjs`
  `decodeSpawn` exposes `name` (up to the NUL) and `body` (default
  `char.player`); `data` stays the raw string for the tests that read it.
- Schema, migration `005_characters.sql`, both engines: `DROP TABLE IF
  EXISTS link_code`; `ALTER TABLE player ADD COLUMN body TEXT NOT NULL
  DEFAULT 'char.player'`; `CREATE UNIQUE INDEX player_character_name ON
  player (lower(name)) WHERE account_id IS NOT NULL`.
- Bodies: ids and sources per the GDD table; manifest entries; armor
  variants `<piece>@char.player.f`, `@char.ubc.f`; the client's wearer
  lookup (`Entities.cs` `"@" + wearer`) already picks them.
- Client config: `[identity] session`, `[identity] email`. `-token`
  still overrides for rigs and skips the character select.
- Models (pure, `-selftest`): `Login` (`SignedOut`, `Busy`, `SignedIn`,
  `Failed`; `PlayAllowed`); `Characters` (`Loading`, `List(rows,
  selected)`, `Create(name, gender, model)`, `Failed(reason)`; `BodyId
  (gender, model)`, `NameOk(name)` = the length-and-charset rule,
  `CanCreate`, `CanPlay`).

### Task list

| # | Wave | Task | Where | Verify |
|---|---|---|---|---|
| 1 | A1 | `game-login` (login's verify, `startSession` returning the id in the body); `withAccount` reads bearer; `logout` on bearer; link-code / redeem / import-token routes and handlers gone | `server/internal/web/web.go` | `web_test.go`: right password → session that `me` accepts as bearer; wrong / unknown → 401 same body; tenth rapid → 429; logout → 401 after; old routes 404 |
| 2 | A1 | Migration 005 (drop `link_code`, `player.body`, the name index); store: `AccountPlayers` carries body, `PutLinkCode`/`RedeemLinkCode`/`AdoptPlayer` gone, `CountAccountPlayers`, `CharacterNameTaken` | `server/internal/store/` | store suite both engines; the index refuses a case-variant duplicate and allows two guests with one name |
| 3 | A1 | Strict join: refuse unowned tokens unless storeless or `SA_GUESTS=1`; entity name from the row for a character; `space_adventure_join_refused_total` metric | `server/internal/server/server.go`, `client.go`, `cmd/server/main.go` | Go test: strict closes a guest hello 1008, seats a character under the row's name whatever `hello.name` says; `SA_GUESTS=1` seats both |
| 4 | A1 | Site: account page loses mint + import, lists characters with body; landing/login copy says the client signs you in | `server/internal/web/site/` | `t28` |
| 5 | A1 | Deploy: `SA_GUESTS=1` in the kind server env; prod untouched; RUNBOOK notes it | `deploy/manifests/10-server.yaml`, `docs/RUNBOOK.md` | `make up` + fleet |
| 6 | A1 | `Login` model + `-selftest` transitions (Remembered → SignedIn; Submit → Busy; Ok → SignedIn; Fail 401/409/400/429/other → the reasons; SignOut → SignedOut, Refused → Failed `SIGNED OUT · sign in again`; PlayAllowed only in SignedIn) | `client/godot/Game/UI/Launcher.cs` | `-selftest` |
| 7 | A1 | Account column in `LauncherView`: fields, SIGN IN / CREATE ACCOUNT / SIGN OUT, reason line; Enter submits; PLAY wired to both gates | `UI/Launcher.cs` | shots |
| 8 | A1 | Boot: load `[identity] email` at launcher open; `SignIn` / `CreateAccount` with the 5 s budget → save session + email → `Ok`; `SignOut` = logout + clear; PLAY → `GET /api/characters` → (A alone) connect with the single row's token, 401 → launcher `SIGNED OUT`; `AccountView`, `RedeemLinkCode`, F1 and the menu row removed; `ResolveToken` never mints; rig `-uiLogin <state>`, shots `test/out/ui/p16-login-*.png` | `Boot.cs`, `UI/Panels.cs` | shots; `-uiPlayAfter 4 -quitAfter 11` → `world ready` |
| 9 | A2 | `t28` rewritten: register → `game-login` → `characters` (the Phase 7 player is there) → JOIN with its token under the row's name → account page shows it → wrong password 401 → password change kills the session (bearer 401; the token still joins) → logout → delete → token refused (`SA_STRICT=1`) or joins fresh (kind); old routes 404; a guest hello still joins on kind | `test/t28-accounts.mjs` | kind; `SA_STRICT=1` against a strict bare server with a store |
| 10 | B1 | Bodies: `char.player.f` (human.py variant, gender 0.0), `char.ubc.f` (the Female gltf through the `char.ubc` recipe); manifest, icons, `verify.mjs` budgets | `art/tools/bpy/human.py`, `art/recipes/`, `art/manifest.json` | `npm run gen:bpy`, `verify.mjs`; `-uiShot` of each body beside Recruit Tam |
| 11 | B1 | Armor for both: `BODIES` += `char.player.f`, `char.ubc.f`; the UBC wrap settings carried to the female body | `art/tools/bpy/armor.py` | all 15 pieces × 2 build; `-uiShot` in the full Bulwark set on each |
| 12 | B1 | Characters API: `GET`/`POST /api/characters`, name rule, five max, mint at a guest's start with the body | `server/internal/web/web.go` | `web_test.go`: create → list → same token twice; bad name 400, bad body 400, taken (case-variant) 409, sixth 409; a guest's name never collides |
| 13 | B1 | Spawn row body: `name\0body` for a non-default body on self and others' spawns; PROTOCOL "spawn" | `server/internal/server/server.go`, `docs/PROTOCOL.md` | Go test: default body = bytes as before; `char.ubc.f` appends |
| 14 | B1 | Harness wire: `decodeSpawn` exposes `name`/`body`; nothing else moves | `test/lib/wire.mjs` | the three lib tests unchanged |
| 15 | B1 | `Characters` model + `-selftest` (BodyId table, NameOk edges, Loading → List pre-selects one, none → Create, CanCreate/CanPlay) | `client/godot/Game/UI/Characters.cs` | `-selftest` |
| 16 | B1 | Character select view: list, create form, stage with the body under one light turning, toggles swap the stage; `-uiChars <state>` shots at 1920×1080 `test/out/ui/p16-chars-*.png` | `UI/Characters.cs`, `Boot.cs` | shots |
| 17 | B1 | Boot: PLAY → character select → PLAY frees the stage, builds, connects with the row's token; SIGN OUT from the screen; 401 → launcher; 1008 → reload the list; rigs skip it | `Boot.cs` | `-uiPlayAfter` still `world ready`; `make godot-play` by hand |
| 18 | B1 | Bodies on the wire: `Entities.cs` attaches the spawn's body; `ViewModel` attaches the self body and its fp arms from the ack'd self spawn; armor wearer lookup unchanged | `Entities.cs`, `ViewModel.cs` | two clients, one `char.ubc.f`: each sees the other's body; own arms match |
| 19 | B2 | `t28` grows: create `Kade`/`char.ubc.f` → list → JOIN → own spawn `name` = `Kade`, `body` = `char.ubc.f` → a second client sees the same → name taken 409 → sixth 409 | `test/t28-accounts.mjs` | kind |
| 20 | B2 | Live on the Windows install against prod: the proof above end to end, two characters, both bodies seen by a second client; QA-STATUS "Phase 16"; ROADMAP Phase 7 status; README | manual, `docs/`, `README.md` | the record |

### Acceptance criteria (C153–C160)

- **C153 One door.** `POST /api/game-login` with a registered email and
  password returns a session the account routes accept as a bearer; a
  wrong password or unknown email is 401 with one body; the login bucket
  applies; logout ends it. `/api/link-code`, `/api/redeem` and
  `/api/import-token` are 404 and `link_code` is gone from both engines.
- **C154 Strict join.** On a server with a store and `SA_GUESTS` unset, a
  hello whose token owns no character is closed `1008` before any spawn
  and counted; a character token joins under the row's name and body
  whatever `hello.name` says. Storeless or `SA_GUESTS=1`: today's
  behaviour, and the full harness fleet passes unchanged on kind.
- **C155 The column.** The four launcher states render per the GDD table
  (shots); transitions hold in `-selftest`; Enter submits; a request over
  5 s or thrown is `Failed(SITE UNREACHABLE)`; PLAY is enabled only when
  signed in and the update state allows it.
- **C156 Remembered, and revocable.** Sign in, quit, relaunch: `SIGNED
  IN · email` with no request; PLAY lists the characters. Sign out: PLAY
  dark. Change the password on the site, PLAY: back to the launcher as
  `SIGNED OUT · sign in again`, both keys cleared. No password and no
  player token on disk.
- **C157 Characters.** `POST /api/characters` makes a row owned by the
  account at a guest's start with the given name and body; `GET` lists
  it with its token; a case-variant of a taken name is 409, a bad name or
  body 400, a sixth character 409; the account page shows the same rows.
- **C158 The select.** PLAY opens the character select, not the world;
  the five states render (shots); one character is pre-selected, none
  opens the create form; the toggles swap the stage body through all
  four ids; CREATE with a bad name shows the server's reason; PLAY joins
  as the chosen character and the nametag is its name.
- **C159 Bodies.** Two clients, one `char.ubc.f` and one `char.player`:
  each sees the other's body and armor built for it, and each sees its
  own arms as its own body; the spawn row is byte-identical to Phase 15's
  for `char.player` and appends `\0` + id otherwise (`t28`).
- **C160 Nothing else moved.** Sweep green; C148–C152 still hold; the
  launcher is still 560×360; F1 does nothing; the game menu has no
  ACCOUNT row; the site's account page has no code or import; `verify.mjs`
  budgets hold with the two new bodies and their armor.

# Phase 17 — faces and hair (2026-10-06)

### Where Phase 17 stands (2026-10-06, built)

Built on `art/human-v2`: Colonist v2 (8915 / 8887 tris, eye 1.65,
Quaternius brows), armor rebuilt for both, six hair styles × four heads
worn as slot `hair`, migration 006, the HAIR row. C161–C165 recorded
(docs/QA-STATUS.md "Phase 17"); t28 51 strict / 50 guests. Owed: eyes on
the Windows install, a helmet over hair on a second client. Known: the
Colonist's skin is a flat colour beside the UBC's painted face (a texture
pass is the next art loop), the brows read stern. The user's call
(2026-10-06): the Colonist bodies look a class below the Vanguard ones;
make them higher quality but still different — less muscular, a little
shorter, more face (brow, bone structure, eyebrows) — and make the
Quaternius hair and eyebrows work on both models, with hair a player
choice at character creation. Contract: GDD "Faces and hair (Phase 17)".

**Playable proof.** Create a Colonist: the stage shows a slimmer, shorter
figure with a face that has a brow and cheekbones, not a smooth egg; the
HAIR row cycles buzzed → buns → long and the stage follows; PLAY, and a
Vanguard standing next to you wears the same long hair you picked,
fitted to its own head. Put a helmet on: the hair is gone.

### Task list

| # | Wave | Task | Where | Verify |
|---|---|---|---|---|
| 1 | art | Colonist v2: MPFB macros (muscle/weight/shoulders), EYE 1.65, head-weighted decimation ≤ 9000, eyebrow meshes refitted into `head`; both genders; renders beside the Vanguard | `art/tools/bpy/human.py`, `art/recipes/char.player*.json` | `npm --prefix art test`; render sheets (naked, Bulwark, Scout) |
| 2 | art | Armor rebuilt for the new shapes (`@char.player`, `@char.player.f`), fit rules in `FITS` | `art/tools/bpy/armor.py` | sheets: no poke-through worse than the Vanguard's |
| 3 | art | `hair.py`: every pack style × four heads → `hair.<style>@<body>` glbs + `hair.none`; manifest; verify contracts (one mesh, head-bone weights, named `hair`) | `art/tools/bpy/hair.py`, `art/manifest.json`, `art/tools/verify.mjs` | sheets: each style on each head, and under a helmet |
| 4 | 1 | Migration 006 `player.hair` default `hair.none`; store read/write; `hair` in the characters API (400 `bad hair`); the worn frame at spawn (slot `hair`) | `server/internal/store/`, `web/web.go`, `server/server.go` | Go tests; `t28` |
| 5 | 1 | Harness: `t28` creates with hair, sees the `worn` frame (slot `hair`) on own and other socket; bad hair 400 | `test/t28-accounts.mjs` | kind |
| 6 | 1 | Client: HAIR row on the create form (cycle), `Characters.Hair`, stage shows it, `CreateCharacter` sends it; `Entities` attaches slot `hair` like armor; `ViewModel` ignores it (first person) | `UI/Characters.cs`, `Boot.cs`, `Entities.cs` | shots `p17-chars-create-hair-*.png`; two clients |
| 7 | 2 | Record: QA-STATUS "Phase 17"; GDD numbers (final tris, eye) | `docs/` | — |

### Acceptance criteria (C161–C165)

- **C161 The Colonist reads as a Colonist.** Side by side with the
  Vanguard (sheets + an in-game shot): shorter (eye 1.65), slimmer, a
  face with brow, cheekbones, eyebrows; ≤ 9000 tris; every contract
  verify.mjs checks still holds; armor fits.
- **C162 Hair fits every head.** Each style builds for all four bodies;
  worn, it sits on the scalp with no gap or poke-through worse than the
  Vanguard's today; a helmet hides it.
- **C163 Hair is the character's.** `POST /api/characters` stores it,
  `GET` returns it, a bad id is 400; at spawn every client receives the
  `worn` frame for slot `hair` (`t28`, both sockets).
- **C164 The form.** HAIR row cycles the styles; the stage follows; PLAY
  joins wearing it; the list row unchanged.
- **C165 Nothing else moved.** Sweep green; C153–C160 hold; the
  first-person view is unchanged (hair never draws for the local player).

# Phase 18 — edit a character (2026-10-06)

### Where Phase 18 stands (2026-10-06, built)

Built: C166–C169 recorded (docs/QA-STATUS.md "Phase 18"); t28 77 strict
/ 76 guests. A PATCH is also applied to a live session (`Server.Retag`),
else the next save undid it. Owed: SAVE/DELETE pressed on the install. Phase 16 shipped characters with no way to change one: the
user's two prod characters are bald (`hair.none`) for good, and the
Deferred table carried "character delete and rename" until a playtester
asked. The playtester asked. Contract: GDD "Edit a character (Phase 18)".

**Playable proof.** Select a character, EDIT: rename her, cycle the hair
to buns, SAVE — the row reads the new name and the stage wears the buns.
PLAY — the nametag is the new name, the hair is on. Back out, EDIT,
DELETE, CONFIRM — the row is gone; with none left the create form opens.

### Task list

| # | Wave | Task | Where | Verify |
|---|---|---|---|---|
| 1 | 1 | `PATCH`/`DELETE /api/characters/<token>`: ownership check (404), create's validation, `ErrNameTaken` → 409, rename to own name ok; delete removes the row and calls `Kick([token])`; store `DeletePlayer(token)` if absent | `server/internal/web/web.go`, `store/` | `web_test.go`: own token rename + hair; other account's token 404; unknown 404; taken 409; own name 200; bad hair 400; delete → list shrinks, token gone; Go server test: a connected character deleted this way is closed 1008 and its row is not re-saved |
| 2 | 1 | `Characters` model: `Edit(i)` → `Create` state with `Editing = row`, `Dirty`, `CanSave`; `Deleting` flag + `AskDelete`/`KeepIt`; `Saved(row)`, `Deleted(token)` (select next or → Create when empty); `CreateFailed` reasons reused. View: EDIT button, edit-mode form (no GENDER/MODEL), SAVE, DELETE + inline confirm; rigs `-uiChars edit|delete` | `client/godot/Game/UI/Characters.cs`, `Boot.cs` | `-selftest` (+ edit/delete transitions); shots `p18-chars-{edit,delete}.png` |
| 3 | 1 | Boot: `SaveCharacter` (PATCH) and `DeleteCharacter` (DELETE) with the 5 s budget, 401 → launcher as today; stage follows the edited hair | `Boot.cs` | live on kind: rename + hair → PLAY shows both |
| 4 | 2 | `t28`: rename Kade + hair → list reflects; other account's token 404; delete pilot 3 → list −1, token refused 1008 (strict) / fresh guest (kind); delete while connected → 1008 on that socket, row gone | `test/t28-accounts.mjs` | both modes |
| 5 | 2 | Record: QA-STATUS "Phase 18"; the Deferred row removed | `docs/` | — |

### Acceptance criteria (C166–C169)

- **C166 Rename and re-hair.** `PATCH` on an owned token changes name and
  hair with create's rules; the list and the account page show it; PLAY
  joins under the new name wearing the new hair.
- **C167 Delete.** `DELETE` on an owned token removes the row; a
  connected session of it is closed 1008 and not re-saved; its token is
  refused afterwards (strict); the other characters are untouched.
- **C168 Not yours.** `PATCH`/`DELETE` on another account's token or an
  unknown one is 404 and changes nothing.
- **C169 The form.** EDIT opens the form prefilled without the body
  rows; SAVE is dark until a valid change; DELETE asks once inline; the
  shots and `-selftest` transitions hold; C153–C165 still hold.

# Phase 19 — the first-person body, in the world (2026-10-06)

### Where Phase 19 stands (2026-10-06, built)

Built: C170–C173 recorded (docs/QA-STATUS.md "Phase 19"). Five meshes,
the torso capped at eye − 0.40, the near-cut material (0.30 m, 5 cm
band), shadows-only twins for the ground shadow, the cap's shadow floor,
the camera 0.30 m forward / 0.16 m up at straight down. Owed: eyes on the
install, a crate-occlusion shot. #74 (pull-back), #82 (collar caps + camera lean) and #83 (legs
only through an open hip ring) each hid the look-down symptom; the user's
screenshot after #83 shows the inside of their own thigh plates through
the ring. The user asked for research; the answer is the shooter pattern
— a 3PM for shadows and others, a 1PM for the camera — with the twist
that the 1PM is drawn in the world (real depth, sun, occlusion) and cut
per pixel by distance from the eye instead of by the near plane.
Contract: GDD "First-person body, in the world (Phase 19)".

**Playable proof.** Stand in a Bulwark set. Look down at a slant: chest
plate, thighs, boots on the ground, the whole-figure shadow ahead. Look
straight down: the capped chest, the thighs, the feet. Walk up to a crate
and look down: the crate hides your shins. Turn a pauldron toward the
eye: it dissolves softly instead of slicing. A second client sees you
whole.

### Task list

| # | Wave | Task | Where | Verify |
|---|---|---|---|---|
| 1 | art | Five-way split: `chest` / `torso` / `legs` (mid-chest cut ~0.40 m below the eye; cap the torso's top; hips open; teeth tidied); all four bodies; boots cover `legs/boot`; verify.mjs nodes + a cut-height check | `art/tools/bpy/human.py`, `verify.mjs`, manifest | `npm --prefix art test`; a Blender sheet with head/arms/chest hidden at −70/−89 from 18 cm forward |
| 2 | 1 | Near-cut material: the fp PBR shader minus the squeeze, plus `discard` within `NearCut` with a 5 cm dithered band; vertex-colour variant too; receives shadows | `client/godot/Game/ViewModel.cs` (beside `FpMaterial`) | `-selftest` compiles the shader; shot |
| 3 | 1 | Local visibility: `torso`+`legs` + chest/back/legs/feet pieces draw with the near-cut material; `head`/`arms`/`chest`/hair/hands pieces shadows-only; drop `NoSelfShadow`; fp arms hide chest/torso/legs/head | `ViewModel.cs`, `Entities.cs` | shots bare and `-rigWorn` Bulwark at −45/−70/−89; remote unchanged (`-rigArmed` NPC) |
| 4 | 1 | `-rigWorn slot=asset,…` rig that actually dresses (apply after the body attaches; take asset ids) | `Boot.cs` | the armored shots |
| 5 | 1 | Camera lean tuned to the new cap (forward/up constants) | `Fps.cs` | the shots; `-uiPitch -45` unchanged |
| 6 | 2 | Record: QA-STATUS "Phase 19"; GDD "First-person body" numbers; Deferred row for "lighting the 1PM from the sun vs rig light" closed | `docs/` | — |

### Acceptance criteria (C170–C173)

- **C170 In the world.** The local body is drawn with real depth: a crate
  between the eye and your shins hides them (shot); the sun lights it and
  a world shadow falls on it; it casts no shadow itself while the 3PM's
  whole-figure shadow is on the ground.
- **C171 No clipping, ever.** At −45/−70/−89, bare and in the Bulwark set
  with the camera leaned: no near-plane slice, no sawtooth, no hole, no
  interior; what comes within 0.30 m of the eye dissolves over ~5 cm.
- **C172 Accurate.** Chest cap, thighs and feet appear where the body is
  (the 3PM's shadow and the 1PM's feet agree on the ground); the
  animation is the shared one (walk/sprint move the drawn legs).
- **C173 Nothing else moved.** Remote players whole (five meshes drawn,
  armor and hair on); first-person arms unchanged; sweep green; C153–C169
  hold.

# Phase 20 — chat (2026-10-06)

### Where Phase 20 stands (2026-10-06, built)

Built: C174–C177 recorded (docs/QA-STATUS.md "Phase 20"); `t42` 21/21.
Owed: two real clients typing, the kind round-trip. The Deferred table held "chat, guilds" for "after Phase 5";
accounts made it sensible and the user asked. One world channel, text
only, nothing stored. Contract: GDD "Chat (Phase 20)". Wire: `cmd`
`0x0016` in, `event` `0x0011` out — three ends.

**Playable proof.** Two clients. Press Enter, type "over here", Enter:
both see `KADE: over here` bottom-left, fading after ten seconds. Mash
Enter with text five times in a second: the fourth and fifth are refused
and nothing crashes.

### Task list

| # | Wave | Task | Where | Verify |
|---|---|---|---|---|
| 1 | 1 | Server: `chat` cmd (trim, strip controls, empty → status 3 `empty`, > 200 bytes → status 2, bucket 3 burst / 1 per s → status 4), broadcast `event 0x0011` `name\0text`; PROTOCOL rows for both ids | `server/internal/server/`, `docs/PROTOCOL.md` | Go test: two clients, one sends, both receive with the speaker's row name; refusals; the bucket |
| 2 | 1 | Harness: `wire.mjs` `EVENT.CHAT`, `decodeChat`; `t42-chat.mjs`: two sockets, send/receive both, empty 3, 201 bytes 2, burst → 4, control chars stripped | `test/lib/wire.mjs`, `test/t42-chat.mjs` | bare server + kind |
| 3 | 1 | Client: `ChatView` (input + fading log), Enter/Escape, input swallow while open, send cmd, decode the event; `-uiChat` rig; self-test on the log model (push/expire/cap 8) | `client/godot/Game/UI/Chat.cs`, `Boot.cs`, codec | shot `p20-chat.png`; `godot-codec` for the new event |
| 4 | 2 | Record: QA-STATUS "Phase 20"; Deferred row "chat, guilds" → "guilds" | `docs/` | — |

### Acceptance criteria (C174–C177)

- **C174 It arrives.** A chat cmd from one client reaches every client
  (speaker included) as `event 0x0011` with the speaker's row name and
  the text; nothing is stored.
- **C175 It is bounded.** Empty → status 3 `empty`; over 200 bytes →
  status 2; the fourth line within a second → status 4; control
  characters never reach anyone.
- **C176 The line.** Enter opens, swallows game keys, sends on Enter,
  closes on Escape; the log fades after 10 s and holds 8 lines (shot +
  self-test).
- **C177 Nothing else moved.** Sweep green incl. `godot-codec`; the fleet
  unchanged; C153–C173 hold.

# Phase 21 — skin and suit colours (2026-10-08)

### Where Phase 21 stands (2026-10-08, built)

Built in one wave on `feat/phase21-colours`: C178–C182 recorded
(docs/QA-STATUS.md "Phase 21"); both models bake at `skin.01` (the
Vanguard's UBC albedo normalised onto it and its materials renamed
`skin`/`eye`); the suit tint divides by the fabric texture's mean. Owed:
t28 on kind after deploy, eyes on the Windows install.


The Deferred row "more bodies, hair, skin and suit colours" has met its
trigger: the playtests say the four bodies read samey. Colours first —
they are the cheapest distinctness there is (a material factor and two
row fields), they ride Phase 17's hair machinery end to end, and new
bodies stay deferred. Contract: GDD "Skin and suit colours (Phase 21)".
No new message: two more `worn` frames at spawn, slots `skin` and
`suit`, the hair precedent.

**Playable proof.** Create two characters on the same body with
different SKIN and SUIT; stand them together: unmistakably two people.
Open the sheet: the doll is you. Put a chest plate on: the suit shows
only where the plate does not (your first-person hands are the suit's
gloves, so your tone shows on the stage, the doll and to others). EDIT one of them to a new suit colour,
PLAY: it joined in it.

### Task list

| # | Wave | Task | Where | Verify |
|---|---|---|---|---|
| 1 | art | `palettes` in the manifest (done in wave 0); the Colonist skin albedo baked at `skin.01`'s tone; `verify.mjs` checks the palette shape; a sheet of every tone × both models | `art/manifest.json`, `art/tools/bpy/skin.py`, `human.py` | `npm --prefix art test` (palette ids + hex shape); sheets |
| 2 | 1 | Migration 007 `player.skin`/`player.suit` with defaults; store read/write; both in POST/PATCH/GET (400 `bad skin`/`bad suit` against the manifest); two `worn` frames at spawn (`hairFrame`'s sibling) | `server/internal/store/`, `web/web.go`, `server/server.go` | Go tests; `t28` |
| 3 | 1 | Harness: `t28` creates with both, sees both frames on own and other socket; bad ids 400; PATCH changes the next join's frames | `test/t28-accounts.mjs` | kind |
| 4 | 1 | Client: `Tint(model, surface, color)` over the manifest's `surfaces`; `worn` slot `skin`/`suit` → tint on remote bodies, the stage, the sheet doll, the local fp arms (skin) and body (suit); SKIN/SUIT rows (cycle + swatch) on create and edit | `Entities.cs`, `ViewModel.cs`, `UI/Characters.cs`, `UI/Inventory.cs` | shots `p21-*.png`; `-selftest` (Tint finds every surface; a tone id maps to its hex) |
| 5 | 2 | Record: QA-STATUS "Phase 21"; Deferred row → "more bodies" | `docs/` | — |

### Acceptance criteria (C178–C182)

- **C178 The palette is the contract.** Eight skin tones and eight suit
  colours by id in the manifest with the GDD's hex (a Go test keeps the
  server's table equal to it); the server refuses any other id (400);
  the defaults (`skin.01` white factor, `suit.slate`) are the bodies as
  baked, so every existing row keeps its look.
- **C179 It is the character's.** POST stores both, GET returns them,
  PATCH changes them; at spawn every client receives `worn` frames for
  slots `skin` and `suit` (`t28`, both sockets); a guest gets neither.
- **C180 It draws.** Shot pairs on both models: remote body, stage, sheet
  doll, own first-person sleeves and drawn body (suit); every tone
  distinguishable from its neighbours side by side; helmet, hair, armor
  and eyes unchanged. (The first-person arms carry the suit's gloves and
  no skin surface, so the tone shows everywhere but there.)
- **C181 The form.** SKIN and SUIT rows cycle with a swatch, the stage
  follows; EDIT + PLAY joins in the new colours.
- **C182 Nothing else moved.** Sweep green incl. `godot-codec` (the frame
  is hair's shape); C153–C177 hold.

# Phase 22 — the refinery: make everything, from nothing (2026-10-08)

### Where Phase 22 stands (2026-10-08, built)

Built on `feat/phase22-refinery`: C183–C189 recorded (docs/QA-STATUS.md
"Phase 22"). Two calls made in the wave: the forge and a wreck stand at
the spawn pad (the scrapyard's guard kills an unarmed hand-gatherer),
crystal is Mining 1; `SA_START` seats dev fleets rich (kind) while prod
starts from nothing. Owed: t43/t36 on kind after deploy, a new
character on the install.


The user's call (2026-10-07/08): step back from buying — a Palworld-shaped
refinement arc, raw → refined → refined again or an item, timed work at
stations where the work needs one and in the hands where it does not,
several skills not one, **everything craftable** (drops stay), and a
character that **starts with nothing**. Phase 12's loop (travel as the
time cost, the gather channel, instant craft) is the seed; the channel
is reused for the craft, the recipes are generated, the roster grows by
three. Contract: GDD "The refinery — make everything, from nothing
(Phase 22)". Wire: `recipe.station/skill/seconds` ride `defs`
additively; `craft` gains a `duration` result and a `0x0012 craft_end`
event (the gather_end shape); `gather_cancel` cancels any channel;
`wrong_station`, `no_tool` by hand only for copper. Three ends.

**Playable proof.** A fresh character: 0 cr, empty bag. Pull iron and
crystal from the spawn rocks by hand, scrap from a wreck by hand, sort
the scrap in your hands (1 s a part), make a crude drill (Smithing 1),
drill faster; smelt ingots and beat plates at the pad's forge (the bar
reads `MAKING STEEL PLATE 2/4`); hand in 10 scrap at the board for the
cutter money; at the relay bench assemble a sidearm and a Scout
suit; load cells by hand; shoot. Open the shop: everything it sells, you
could have made, and it costs more. Level Smithing to 15: the core
recipe lights.

### Task list

| # | Wave | Task | Where | Verify |
|---|---|---|---|---|
| 1 | 0 | `craft.json` rule table (base shapes per kind, rarity multipliers, seconds, skills, exceptions) and `tools/gen_recipes.py` → `recipes.json`; a Go test that regenerates and diffs | `server/data/craft.json`, `tools/gen_recipes.py`, `server/internal/defs/recipes_test.go` | `go test ./internal/defs` fails on a stale recipes.json |
| 2 | 1 | Data: the eight refined mats + `mat.hide`, `mat.crystal`, `tool.drill.crude`; `node.crystal`; hide and refined drops in loot tables; `npc.forge` at the spawn pad, a wreck at the pad; crystal nodes placed; `start_credits` 0, `start_items` []; `mission.first_scrap`; three skills rows + the synergy; shop prices ≥ 1.5× | `server/data/*.json`, `zones/*.json` | `go test ./...` (defs audit, wildlife audit, a new price-vs-recipe test) |
| 3 | 1 | Server: the craft channel on the gather machinery (per-unit inputs out/back, output + XP per unit, cancel paths, `craft_end`); `station`/`skill`/`seconds` in defs; `npc` 0 = hands; `wrong_station`; hand-gathering (×3, one unit, half XP; copper refused `no_tool`); PROTOCOL rows | `server/internal/server/gather.go`, `cmd.go`, `sim/artisan.go`, `skillsengine.go`, `docs/PROTOCOL.md` | Go tests: a 3-unit craft lands three outputs at the right ticks, a cancel mid-unit refunds, the wrong station, hands on iron, hands refused on copper, XP to the recipe's skill |
| 4 | 1 | Harness: `wire.mjs` `EVENT.CRAFT_END`; `t43-refinery.mjs`: the whole proof on a bare server from 0 cr; every item id has a recipe; refusals | `test/lib/wire.mjs`, `test/t43-refinery.mjs` | bare server + kind |
| 5 | 1 | Client: `Recipe.station/skill/seconds` in Defs; station panel filters by the NPC's kind, rows show skill/level/seconds, CRAFT starts the channel, the gather bar reads `MAKING <item> n/m`, `craft_end` decode; CRAFT tab in the backpack for `hand`; `-uiCraft <recipe>` | `client/shared/Net/Defs.cs`, `UI/Craft*.cs`, `UI/Inventory.cs`, `Hud.cs`, `Interact.cs` | shots `p22-hand-craft.png`, `p22-forge-channel.png`; `-selftest` (filter, greying, bar text) |
| 6 | art | `prop.forge` (anvil + crucible), `prop.node.crystal`, the crude drill (the drill with a scrap palette); icons | `art/tools/gen_props.py`, `gen_nodes.py`, `gen_weapon.py`/`gen_kit.py`, `gen_icons.py` | `npm --prefix art test` |
| 7 | 2 | Record: QA-STATUS "Phase 22" with the craft-cost-vs-shop-price table; GDD numbers | `docs/` | — |

### Acceptance criteria (C183–C189)

- **C183 Everything has a recipe.** A Go test walks `items.json`: every
  item past the five raws (vehicles excepted until Phase 24) is the
  output of exactly one recipe.
- **C184 Generated, not written.** `recipes.json` equals a fresh
  `gen_recipes.py` run (Go test).
- **C185 A craft is a channel.** `craft` ×3 returns `duration`; three
  `craft_end`s land three outputs and three XP grants to the recipe's
  skill at the recipe's seconds × the skill's speed; moving 0.5 m ends
  it with the unit's inputs back in the bag; `gather_cancel` ends it.
- **C186 The tree holds.** Hands (no NPC), forge, bench each accept
  their own recipes and refuse the others (`wrong_station`); `t43`
  walks the road from 0 cr — hand scrap and crystal, parts, the crude
  drill, ingots and a plate at the pad forge, the relay bench — with
  the shop untouched (the sidearm and the suit themselves are hours of
  play: a gun for hide, Engineering 5; the harness proves to the bench).
- **C187 From nothing.** A new character has 0 cr and an empty bag; iron,
  scrap and crystal yield by hand (×3, one unit); copper by hand is
  `no_tool`; the crude drill crafts by hand and gathers faster;
  `mission.first_scrap` pays 180.
- **C188 The panels.** The station panel shows only its station's
  recipes with skill, level, seconds and counts against the bag; the
  backpack's CRAFT tab runs a hand recipe with nothing in range; the bar
  reads `MAKING <item> n/m` (shots + self-test).
- **C189 Nothing else moved.** Sweep green incl. `godot-codec` (one new
  event); C153–C182 hold; Phase 12/13 tests pass with the regenerated
  recipes (the eight old ones keep their outputs; inputs and times may
  change — recorded).

# Phase 23 — placeable stations (started 2026-10-11)

### Where Phase 23 stands (2026-10-11, in progress)

The first persistent thing a player leaves in the world: a bench, a
forge or a chest, crafted (Construction), carried, placed, picked up
again by its owner, there after a restart. The world's stations stay.
Contract: GDD "Placeable stations (Phase 23)". Wire: `entity_type`
`0x0009` structure; cmds `0x0017 place`, `0x0018 chest_put`, `0x0019
chest_take`, `0x001B pick_up` (event `0x0013 pick_up_end`); refusals
`no_room`, `too_many`, `not_yours`, `no_account`, `not_empty`.
Store: table `structure`. Three ends.

**Playable proof.** Make a bench by hand, walk to the crystal rocks,
put it down, craft cells on it there. A friend walks up and crafts on
it too. Put a chest beside it, drop your plates in; your party member
takes them out. Restart the server: both are still there. Pick the
bench up: it is in your bag; the friend cannot pick up the chest.

### Task list

| # | Wave | Task | Where | Verify |
|---|---|---|---|---|
| 0 | 0 | Docs: GDD style guide → the Quaternius kits (own-art rule), Phase 25 drafted, this row | `docs/` | — |
| 1 | 0 | Structure defs (`structure.bench/forge/chest`, interact verbs, colliders), the three Construction recipes in `craft.json` | `server/data/items.json`, `craft.json` | regen test |
| 2 | 1 | Store: migration 008 `structure`; load at boot, write on place/pick-up/chest change; cascade on character delete | `server/internal/store/` | store tests on Postgres (`make test-pg`) |
| 3 | 1 | Server: `place` (flat + clearance checks, cap 5, guests refused), structure entities (spawn data, collider), interact pick-up channel (owner), `craft` on a structure, chest cmds with party access; PROTOCOL | `server/internal/server/`, `sim/`, `docs/PROTOCOL.md` | Go tests: placement refusals, cap, pick-up by owner only, craft on a placed forge, chest put/take, party access |
| 4 | 1 | Harness: `t44-structures.mjs`: place, craft on it, chest, restart survival (store), refusals; `wire.mjs` entity type | `test/` | bare server with DATABASE_URL + kind |
| 5 | 1 | Client: structure views (asset by id, owner nametag), place from the backpack (right-click → PLACE), interact prompts `F · use` / `F · open` / hold `F · pick up`, chest panel (two grids), `-uiPlace`, `-uiChest` | `Entities.cs`, `Interact.cs`, `UI/Inventory.cs`, `UI/Chest.cs` | shots; `-selftest` |
| 6 | art | `prop.chest` = the MegaKit `Prop_Chest` (324 tris, trim sheets, `pbr: true`) through the vendored-glTF path; the bench and forge props reused as structure assets | `art/tools/`, `art/manifest.json` | `npm --prefix art test` |
| 7 | 2 | Record QA-STATUS "Phase 23"; Deferred row "bases" → "plots, territory" | `docs/` | — |

### Acceptance criteria (C190–C195)

- **C190 It stands.** `place` puts the structure 2 m ahead on flat
  ground, every client sees `spawn` type `0x0009` with the id and owner,
  it has a collider; `no_room` on a slope or beside another, `too_many`
  at six, `no_account` for a guest.
- **C191 It works.** A placed bench and forge accept their station's
  recipes from anyone (`craft` with the structure id); the hands and
  world stations unchanged.
- **C192 It is yours.** Pick-up returns the item to the owner; anyone
  else gets `not_yours`; the chest opens for the owner and their party
  only.
- **C193 It stays.** Structures and chest contents survive a server
  restart (`t44` against Postgres); deleting the character removes
  them.
- **C194 The panels.** PLACE from the backpack, the prompts, the chest's
  two grids moving stacks both ways (shots + self-test).
- **C195 Nothing else moved.** Sweep green incl. codec; C153–C189 hold.

# Phase 24 — buildings and the dock (drafted 2026-10-08)

### Where Phase 24 stands (2026-10-20, shipped — PR #103; kind + prod proven the same day)

Buildings are built in place from a site and deliveries; the dock is the
first, and vehicles move from the shop to it. Contract: GDD "Buildings
and the dock (Phase 24)". Wire: `0x001A deliver`; site/dock as
structure entities (type `0x0009`; a site's snapshot `health` is its
percent); `recipe.station` `dock`; the craft's output is the vehicle
item (Phase 5 ownership), spawned at the dock; demolish is `pick_up`
on a `demolish` item (3 s, nothing back). Store: the `structure` row's
`stacks` hold the deliveries (no migration). Three ends plus art
(`prop.dock`: `pad`/`gantry`/`beacon`).

**Playable proof.** Place a dock site on the flat by the relay: a
translucent dock with `DOCK 0 %` over it. Three trips with plates and
wiring (a party member brings the cores): `DOCK 100 %`, the real dock.
Stand at it, craft a rover (30 s): it appears on the pad, yours. The
shop no longer lists the ship.

### Task list

| # | Wave | Task | Where | Verify |
|---|---|---|---|---|
| 1 | 0 | `site.dock` + `structure.dock` defs, the bill, the two vehicle recipes (`station: dock`), the ship out of Vex's stock | `server/data/*.json`, `craft.json` | regen test |
| 2 | 1 | Server: site placement (6 m footprint, one per character), `deliver` (owner + party, bill accounting, completion swap, Construction XP), `craft` at a dock → the vehicle item + spawn-and-own at the dock, demolish via `pick_up`; the row's `stacks` carry the deliveries | `server/internal/server/`, `store/` | Go tests: footprint refusals, one per character, deliveries to zero → dock, a rover from the dock owned by the crafter, demolish |
| 3 | 1 | Harness: `t45-dock.mjs`: site → deliveries → dock → rover; the shop lacks the ship | `test/` | bare + kind |
| 4 | 1 | Client: ghost material (translucent + ink) with the progress nametag and thirds fill, the deliver panel (bag → bill), the dock's station panel, vehicle appears via the existing spawn path; `-uiSite`, `-uiDeliver` | `Entities.cs`, `UI/Deliver.cs`, `ViewModel.cs` | shots `p24-ghost-43.png`, `p24-dock-rover.png` |
| 5 | art | `prop.dock` (pad + gantry, Scrapyard Comic) and its ghost variant | `art/tools/gen_props.py` | `npm --prefix art test` |
| 6 | 2 | Record QA-STATUS "Phase 24" | `docs/` | — |

### Acceptance criteria (C196–C200)

- **C196 A site stands.** Placed on a 6 m flat footprint, one per
  character; the ghost spawns with `DOCK 0 %`.
- **C197 Deliveries build it.** `deliver` by the owner or a party member
  moves stacks into the bill; the nametag and model follow; at zero the
  entity becomes the dock, XP to the last deliverer.
- **C198 Vehicles come from the dock.** The rover and ship recipes run as
  channels at the dock and end with the vehicle spawned on the pad,
  owned by the crafter (Phase 5's ownership); the shop no longer sells
  the ship.
- **C199 Demolish.** Owner only, materials lost, the slot frees.
- **C200 Nothing else moved.** Sweep green; C153–C195 hold.

# Phase 25 — the kit swap: the world in the Quaternius kits (drafted 2026-10-11)

### Where Phase 25 stands (2026-11-04, task 6 — criteria recorded)

Wave 2 (2026-10-23) closes tasks 1, 4 and 5: every camp prop, rock and
ore node is a kit model under the same manifest id, inside the same
solid box, with no server, wire or collider change (QA-STATUS "Phase 25
— the kit swap, wave 2"). Decisions: the drum is the MegaKit's
`Prop_Barrel_Large` (502 tris on the trim sheets the camp already loads)
instead of the 2352-tri Essentials drum; the loot crate is the MegaKit's
`Prop_Crate3`, because the Essentials crate stops simplifying at ~2.8 k
tris (UV seams), three times its budget; the generator has no kit model
and is composed from MegaKit parts (crate housing, small fan, a drum as
the tank); the dish is the Essentials dish on a plate pad. Per-id
budgets raised in `verify.mjs`: `prop.dish` 3500 (the dish alone is
3.3 k, as `struct.mast.*`), `prop.barrels` and `prop.generator` 1600.
Rocks are the Nature MegaKit's `Rock_Medium_1/2/3`, the ore nodes are
Nature rocks coloured by a base-colour factor; **the crystal node stays
own art** (the free Nature tier ships no crystals). Client: `Rocks.cs`
no longer overrides the rock material (that threw the kit texture away);
each surface takes the instance tint into its albedo instead.

Task 6 (2026-11-04) records C201–C204 (QA-STATUS "Phase 25 — the kit
swap: criteria C201–C204"): C201 PASS (`server/` has no diff from
`54ecf83` to `8c0cfb2`, art verify 282/282); C202 PASS on the staged
camp/colony shots, with no 40 m shot yet taken; C203 PASS (every piece
inside verify and the GDD classes; per POI the camp is 16,415 tris
against the GDD line raised to 20,000, after its duplicate standalone
dish was dropped from `camp.json`; relay, outpost and range are
10.0–10.3 k); C204 PASS on `go vet`, `go test ./...`, art
verify and `t13` 13/13, the Godot sweep not re-run. Open: the
ambient look decision (the user's), and the shack's
`TopCables_*_Hanging` (4 k tris each, over budget, deferred).

#### Wave 1 (2026-10-21) — every struct role in the kit

The two gates the GDD named are closed, on the chest and the dock
(`test/out/ui/p25-chest-before.png` → `p25-chest.png`, `p25-dock.png`):

- **Lighting was never a night problem.** Both MegaKit trim sheets
  paint metallic 1.0 into every texel of the ORM, and MI_Trim_01
  ships specular 0; a metal takes no ambient and reflects a black sky,
  so the chest was a black box in full sun. `import_pack` recipe flag
  `painted` sets metallic 0 on every material (roughness maps stay)
  and drops the specular extension. No client change, no bake.
- **Textures are shared.** Recipe flag `shared_textures`: each image
  goes to `art/tex/<name>.png` once, the glb names it by relative uri
  (Godot's GltfDocument resolves from the glb's directory), the
  manifest row lists them and `godot-cli stage_art` copies them.
  Chest 3.4 MB → 24 KB, dock 6.0 MB → 75 KB, trim sheets 5.7 MB once.

Task 3 is done (wave 1, 2026-10-21): all fourteen struct GLBs are
composed in `tools/bpy/props_vendor.py` (the dock's `pieces` composer
IS the kit assembler; `gen_kit.py` is deleted and gone from `npm run
gen`), through the verify gate at the old cells and heights, so the
server, the zone JSON and the colliders did not move. Decisions worth
knowing: the corner is a POST (`Column_Simple` + cap), not a kit
`*_Corner_Outer`, because `layout.go` places corners without a yaw;
the gates are open `Door_Frame`s whose openings (2.27 / 2.62 m) match
the collider's 2.4 m gap; the mast carries the Essentials dish, so
`verify.mjs` allows `struct.mast.*` 3500 tris (GDD); the shack has no
`TopCables_*_Hanging` (4 k tris each — over budget, deferred). Shots:
`p25-{scrap,colony}-small.png`, `p25-towers.png`, `p25-masts.png`,
`p25-huts.png` (`-uiKitDemo`, new `-uiKitDist`/`-uiKitGap`), and the
camp's layout staged into the spawn zone for both hands:
`p25-camp-{gate,north}.png`, `p25-colony-{gate,north}.png`. Open:
task 1 (the Nature kit, waits on the pack landing in
`art/vendor/stylized-nature`), task 4 (Essentials props), task 6.

The three Quaternius kits (Modular SciFi MegaKit, Sci-Fi Essentials,
Stylized Nature MegaKit — CC0, `art/vendor/`) become the world's look;
Phase 9's own box kit is replaced piece for piece at the same 4 m
cells, so the server, the zone JSON and the colliders do not move.
Contract: GDD "World art style guide" (rewritten 2026-10-11) and "The
kit swap (Phase 25)". No wire change.

**Playable proof.** Walk from spawn to the camp: the Colony hab and
walls are white MegaKit panels with window strips; the camp is broken
dark-metal walls with cables hanging off the top and tarp crates
inside; the relay's mast is a stacked column with the Essentials dish
on top. Every rock and ore node is a Nature kit rock. The map, the
compass, the POI names, the fights: unchanged.

### Task list

| # | Wave | Task | Where | Verify |
|---|---|---|---|---|
| 1 | 0 | ~~Vendor the Nature MegaKit (`art/vendor/stylized-nature`, by hand); ATTRIBUTION rows for all three kits as world art~~ DONE 2026-10-23: the free 68-model tier from itch.io; ATTRIBUTION has all three kits as world art | `art/` | `npm --prefix art test` |
| 2 | 1 | ~~`tools/gen_kit.py` + `art/kit/*.json`~~ → the dock's `pieces` composer in `tools/bpy/props_vendor.py` assembles each role (cell offsets, yaw, skirt); same footprints as today | `art/tools/bpy/props_vendor.py`, `art/tools/props_vendor.mjs` | verify gate cell bounds; `-uiKitDemo` shots |
| 3 | 1 | ~~The 16 struct GLBs rebuilt~~ DONE 2026-10-21: the 14 role GLBs (wall4/corner/gate4/cover4/tower/mast × faction, hab, shack); `post`/`wall` are pre-Phase-9 legacy rows, untouched | `art/structs/` | `p25-camp-gate.png`, `p25-colony-gate.png` (the camp layout staged at spawn, both hands) |
| 4 | 1 | ~~Props: barrel(s), loot_crate, dish, generator from Essentials at the old mounts~~ DONE 2026-10-23: MegaKit drum ×1/×3, MegaKit Crate3 loot crate, Essentials dish on a pad, generator composed from MegaKit parts; each fills its `PropBoxes` box | `art/props/` | `p25-props.png`, `p25-props-lit.png` |
| 5 | 1 | ~~Nature: rock_a/b/c + the three nodes from the Nature kit; tint + pebbles kept~~ DONE 2026-10-23: rocks and both ore nodes from the Nature kit; the crystal node stays own art (no crystals in the free tier) | `art/props/`, `gen_nodes.py` | `p25-nodes-20m.png` (three nodes and a rock, distinct at 20 m) |
| 6 | 2 | ~~Record QA-STATUS "Phase 25"; style guide budgets confirmed against the real tri counts~~ DONE 2026-11-04: QA-STATUS "Phase 25 — criteria C201–C204"; every piece within budget, largest per-POI total 16,415 tris (camp, after dropping its duplicate dish) against the GDD line raised to 20,000, the other three POIs 10.0–10.3 k | `docs/` | — |

### Acceptance criteria (C201–C204)

- **C201 Same world.** Zone JSON, colliders and the server untouched;
  every struct GLB fits its declared cell bounds (verify gate).
- **C202 Two hands still read.** Scrapyard and Colony tell at
  silhouette range from the kit picks alone (shots from 40 m).
- **C203 Budgets.** Per-piece and per-POI tri counts within the
  rewritten style guide.
- **C204 Nothing else moved.** Sweep green; C153–C200 hold.

# Phase 26 — the devcontainer: the same bench on any machine (drafted 2026-11-17)

Not a game phase. Today the toolchain lives in one WSL home directory
(`~/opt/godot`, `~/opt/blender`, Go, .NET, Node, kind) and nowhere says
how to rebuild it. Phase 26 writes it down as an image: clone, "Reopen
in Container", and the sweep, the rig, the art build and the kind
cluster all run. No server, wire, client or art change.

**Decisions (user, 2026-11-17).** In scope: CI parity, windowed Godot
and rig shots, the Blender art pipeline, the kind cluster. Hosts:
Windows + WSL2, a Linux desktop, GitHub Codespaces (macOS is not a
target: no official linux-arm64 Blender, no GL passthrough). The vendor
packs arrive by a fetch script, not by copying.

**Proof.** On a machine that has only Docker and VS Code: clone, reopen
in the container, then `make godot-test`, a `-uiShot` PNG, one
`human.py` body build and `make up` + `t3-authority` all pass with
nothing installed by hand. The same four in a Codespace.

### Design

- **One image, two configs.** `.devcontainer/Dockerfile` holds every
  tool; the configs differ only in whether the host's display is
  mounted, because a bind mount of a path the host lacks fails the
  start:
  - `.devcontainer/devcontainer.json`: no host display. The default,
    and what Codespaces picks up.
  - `.devcontainer/x11/devcontainer.json`: the same plus
    the host's X socket and `DISPLAY=:0`, for real windows on WSL2 (WSLg)
    and a Linux desktop (`xhost +local:` there).
  No GPU is passed in either: this box draws on Mesa llvmpipe already
  (task 1), so software GL is the baseline, not the fallback. A `wslg/`
  config (Wayland, PulseAudio, `/dev/dxg`) is added when sound or a GPU
  inside the container is wanted.
- **The xvfb fallback is in the image, not in the scripts.**
  `/usr/local/bin/godot` (`.devcontainer/godot.sh`, what `GODOT` names)
  runs Godot as-is under a display or `--headless`, and under
  `xvfb-run` otherwise; `godot-cli` and `fp_sheet.sh` do not change.
- **Versions are read, never retyped.** Go from `server/go.mod`, Godot
  from `client/.godot-version`, .NET 10 and Node 22 as `ci.yml` has
  them, Blender 4.5.14 as one build arg. Godot (mono) with its export
  templates and Blender install under `/opt`; `GODOT` and `BLENDER` are
  set in `containerEnv`. `godot-cli`, `tools/fp_sheet.sh` and the `art`
  npm scripts already honour both, so no script changes. Also in the
  image: ffmpeg, python3, postgresql-client, gh, kind, kubectl, xvfb,
  Mesa.
- **kind runs inside the container** (docker-in-docker feature), not on
  the host's daemon. With the host's socket, kind's `:18080` mapping
  and its kubeconfig (`127.0.0.1:<port>`) land on the host, where the
  container's `localhost` cannot reach them; fixing that is host
  networking, which differs per host and does not exist in Codespaces.
  Inside, `make up` and every `t*.mjs` work unchanged. Cost: the
  container is privileged, and a rebuild loses the cluster (`make up`
  again; the kind `SA_START` hand-edit must move into the manifest or
  be re-applied). `:18080` is forwarded for a client on the host.
- **Caches are volumes**: Go module and build cache, NuGet, npm, the
  docker-in-docker data. `client/godot/.godot` stays in the workspace;
  `postCreateCommand` runs `npm --prefix art ci` and `godot-cli import`.
- **Vendor packs: `art/tools/fetch_vendor.sh`** over a checked-in
  `art/vendor.lock.json` (dir, source page, upload id or URL, sha256,
  licence). Each pack is downloaded from its own source into the
  gitignored `art/vendor/<dir>`, checksum-verified, skipped if present.
  The itch.io route is the one proven 2026-10-23 (csrf token, `POST
  .../file/<upload_id>`, signed link). Nothing is rehosted: the
  Bestiary's licence forbids redistribution and the script does not
  need it. Eleven dirs, 1.0 GB; run on demand, not at container create.
- **On Windows the repo lives in WSL's ext4 or a container volume**,
  never under `/mnt/c` (the Godot import and Go build are several times
  slower across the 9p mount). README says so.

### Task list

| # | Wave | Task | Where | Verify |
|---|---|---|---|---|
| 1 | 0 | Gate: Godot 4.7.2 gl_compat under `xvfb-run` + llvmpipe draws a correct `-uiShot` (not black, not unlit) and one Blender EEVEE tile renders, in a throwaway `docker run`. If either fails, Codespaces is headless-only and C207/C208 say so. **Half closed 2026-11-17, on the host:** this WSL box has been drawing Godot on `Mesa llvmpipe` all along (the `OpenGL API ... Using Device` line of any rig log), so every shot on record is already software GL; and Blender 4.5.14 renders an EEVEE tile with `DISPLAY`, `WAYLAND_DISPLAY` and `XDG_RUNTIME_DIR` unset (it needs no display at all, 2.6 s). **Closed 2026-11-17:** the same inside the image under xvfb, both PNGs looked at (QA-STATUS "Phase 26") | scratch | the two PNGs, looked at |
| 2 | 1 | DONE on this host 2026-11-17 (C205, C206; the image also pins the MPFB 2.0.17 Blender extension `human.py` needs). `Dockerfile` + default `devcontainer.json`: toolchain, `GODOT`/`BLENDER`, docker-in-docker, cache volumes, `postCreateCommand`, `:18080` forward | `.devcontainer/` | `devcontainer up`; then `(cd server && go test ./...)`, `make godot-gate godot-test godot-codec godot-conformance`, `npm --prefix art test` inside |
| 3 | 1 | `x11/` config (the X socket and `DISPLAY`; same Dockerfile). DONE on this host 2026-11-17: the socket is bound at `/mnt/x11` and linked back, because docker-in-docker remounts `/tmp` | `.devcontainer/x11/` | windowed `godot-cli play` on this WSL box; a `-uiShot` PNG matching one taken on the host |
| 4 | 1 | The image's `godot` wrapper: real display when there is one, `xvfb-run` when not. DONE 2026-11-17 (C207) | `.devcontainer/godot.sh` | `BODIES=char.ubc HOLDS=unarmed make fp-sheet` in the default config |
| 5 | 1 | WRITTEN 2026-11-17: 8 of 11 packs (the itch.io ones, 825 MB) fetch, pass sha256 and unpack `diff -rq`-identical to this box. The three Google Drive packs (`modular-characters`, `ultimate-monsters`, `ultimate-rpg`) are NOT verified: Drive answered "Quota exceeded" to every anonymous download, and their sha256 rows come from this box's copies, two of which were first taken from GitHub mirrors, so a mismatch on the first good run is possible. `ultimate-rpg/list.tsv` is a local file the script does not recreate. `ual2` and `ubc-outfits` (313 MB) are referenced by no tool. The `import_pack` half of the verify is not run. `vendor.lock.json` (11 packs: source, id, sha256 of what is on this box, licence) + `fetch_vendor.sh` | `art/` | empty `art/vendor`, fetch, `diff -r` against this box's copy; one `import_pack` recipe reproduces its committed GLB |
| 6 | 1 | DONE 2026-11-17, no change needed: `make up` works as is and the manifest already carries `SA_START`; `t3-authority` PASS. `make godot-run` is red for a reason that is not the container's (`ControlsPanel` under `--headless`, since `92acd5f`). kind inside the container: `make up`, `SA_START` carried by the manifest instead of a hand edit | `deploy/`, `Makefile` | `make up`, then `t3-authority` and `make godot-run` |
| 7 | 2 | WRITTEN 2026-11-17, first run is the PR's: its own workflow (a path filter is per workflow), on `.devcontainer/**`, `server/go.mod`, `client/.godot-version`: build the image, run `make godot-gate godot-test` in it | `.github/workflows/devcontainer.yml` | the job, green |
| 8 | 2 | README "Develop in a container" (two configs, which to pick, the `/mnt/c` rule, fetch script, what Codespaces cannot do); RUNBOOK pointer; QA-STATUS "Phase 26" | `docs/`, `README.md` | — |

### Acceptance criteria (C205–C210)

- **C205 Nothing by hand.** From a clone on a machine with only Docker
  and an editor, the container builds and `postCreateCommand` finishes;
  no step in the README installs a tool on the host.
- **C206 The sweep.** Inside the default config: Go build/vet/test,
  `godot-gate`, `godot-test`, `godot-codec`, `godot-conformance`, art
  verify and `t13` pass, as CI's do.
- **C207 Eyes.** A `-uiShot` PNG is produced in both configs; the
  host-display shot matches a host shot, the xvfb shot is correct in
  content (speed and exact pixels not required).
- **C208 Art.** One `human.py` body build and `import_pack` reproduce
  the committed GLB's tri count and clips; after `fetch_vendor.sh`, one
  vendor recipe does the same.
- **C209 Cluster.** `make up` inside the container, then `t3-authority`
  against `:18080` and `make godot-run`.
- **C210 Three hosts.** C205–C209 recorded per host: this WSL box, a
  Linux desktop, a Codespace; each gap named, not skipped silently.

### Not in this phase

Prebuilt images on GHCR and Codespaces prebuilds (add when the first
build's wait is the complaint; expect 4–5 GB and several minutes),
macOS, a GPU for Cycles inside the container (EEVEE and the CPU are
what the pipeline uses), the Windows client export's native launch
(`play-win` stays a WSL-host job), and Claude's per-machine memory
(keyed by the host path, not carried by the container).

# Phase 27 — hands on the weapon (drafted 2026-11-18)

Playtest 2026-11-18: animations jumpy when walking, shooting, aiming and
reloading; hands do not grip the weapons naturally. The jump at every clip
change was the animation mixer and is fixed on its own (QA-STATUS "Jumpy
arms: the mixer, measured"). What is left is structural: a hold is a pose
SOLVED in Python at build time (`human.py`, 4-10 keys a clip), the weapon
hangs off the right hand and is re-aimed every frame (`AlignToForearm`),
and a third controller trims the arms toward the sight (`ViewModel._ads`).
Three systems correct each other; none of them knows where the grip is.

**Decisions (user, 2026-11-18).** CC0 sources only. The Colonist goes on
the shared skeleton (it already carries the same 53 UE bone names as the
Vanguard and the Universal Animation Library; `mobs.py` `retarget` works by
name). Motion is judged by `-uiMotion` numbers and by eye, never by stills
alone.

### Design

- **First person is weapon-first.** The weapon is a child of the camera,
  posed by code: a hip, aimed, lowered and sprint pose per weapon class,
  eased between, plus sway, bob and recoil as springs. No clip moves it,
  so nothing can pop.
- **Hands follow by IK.** Every weapon GLB already has `grip` and `fore`
  nodes. A `HandIk` skeleton modifier (two-bone, analytic; runs after the
  AnimationPlayer) puts each hand mount on its socket every frame, on any
  body. Fingers take one static grip pose per weapon class. Reload and
  melee swings move the IK targets and the weapon along authored curves.
  `AlignToForearm` and the `_ads` trim are deleted.
- **Third person uses authored clips.** UAL1 + UAL2 (CC0, in
  `art/vendor`, 86 clips) retargeted onto all four player bodies:
  locomotion, pistol, sword, unarmed. The free tier has no rifle or
  two-hander clips: those keep one static upper-body aim pose over UAL
  legs, with the left hand on `fore` by the same `HandIk`.
- **`human.py` stops authoring motion.** It keeps the bodies, the rig and
  the static poses (grip fingers, the rifle aim); the solver-made gaits,
  swings and every `fp_*` clip go.

### Task list

| # | Wave | Task | Where | Verify |
|---|---|---|---|---|
| 1 | 0 | DONE 2026-11-18: `-uiMotion` + `tools/fp_motion.py`; baseline recorded | `client/godot/Game/Rig.cs`, `tools/` | QA-STATUS table |
| 2 | 1 | `HandIk` modifier + weapon-first first-person holds for rifle and pistol (hip, aim, lowered, sprint, sway, bob, recoil); delete `AlignToForearm`'s fp path and the `_ads` trim | `client/godot/Game/` | `fp_motion.py --max-gap 0.02 --max-pop 8` in every phase incl. aim and unaim; `make fp-sheet` |
| 3 | 1 | Static grip poses per class (`grip_rifle`, `grip_pistol`, `grip_melee`, `grip_melee2h`), fingers closed on the real weapon mesh, looked at in Blender | `art/tools/bpy/human.py` | close-up sheet per body x class |
| 4 | 2 | Reload and melee swings as authored target curves; unarmed fists | `client/godot/Game/` | `fp_motion.py`; frame strips |
| 5 | 2 | UAL clips retargeted onto the four player bodies; the solver-made third-person clips removed | `art/tools/bpy/`, `art/recipes/` | art verify; third-person strips against the UAL mannequin |
| 6 | 2 | Third person: left hand on `fore` by `HandIk`; rifle and two-hander static aim over UAL legs | `client/godot/Game/Entities.cs`, `CharacterAnim.cs` | `-uiMotion` for a remote body; strips |
| 7 | 3 | QA-STATUS "Phase 27"; GDD "First-person arms" rewritten; `human.py` motion code deleted | `docs/`, `art/` | sweep green |

### Acceptance criteria (C211–C215)

- **C211 On the gun.** First person, every body x {rifle, pistol, sword,
  greatsword}: each hand within 2 cm of its socket in every frame of the
  `-uiMotion` routine, reload's travelling hand excepted.
- **C212 No pops.** No phase of the routine has a frame whose sight, bore
  or hand speed is over 8x that phase's median.
- **C213 Reads as a grip.** Fingers wrap the grip and fore-end with no
  finger through the mesh, in a close-up per body x class; the user's eyes
  in a playtest are the final word.
- **C214 Third person.** Other players walk, run, aim, fire and swing on
  UAL clips with the support hand on the weapon.
- **C215 Nothing else moved.** Sweep green; no server or wire change.

# Phase 28 — gunplay (drafted 2026-12-19)

User, 2026-12-19: "keep working until the fps combat is smooth and
comparable with PlanetSide 2's combat". Phase 27 makes the hands and the
weapon move right; this phase makes shooting itself play right. Measured
against that reference, four things were missing: the cone never bloomed
(`fireLocked` always passed `spread_base`), aiming changed nothing but the
picture (no tighter cone, no slower walk, the server never knew), there
were no headshots, and recoil moved the arms and never the aim.

**Decisions (main thread, defaults taken; the user's eyes overrule any
number).** Hitscan stays. Recoil is the client's: it turns the view, and
the view is what `fire` sends, so the server needs no recoil rule. The
cone, the aimed walk and headshots are the server's. GDD "the camera
never kicks" is superseded.

### Rules

- **Aim bit** `ActionAim 0x0008` in `action_mask`. Aimed: walk at
  `0.5 x walk_speed`, sprint ignored (both sims, conformance-proven).
- **Cone of fire.** `spread_*` are hip values. Cone for a shot =
  `clamp(base + bloom, base, max) x stance`; then `bloom += per_shot`;
  bloom decays at `spread_decay` only after `1.25 x fire_interval`
  without a shot. Stance: aiming x `spread_ads`, moving x 1.5, airborne
  x 2.0.
- **Headshots.** Entity def `headshots`; top 0.30 m of the hitbox pays
  `headshot_mult` (2.0). `hit` carries a headshot flag.
- **Recoil (client).** Per weapon `recoil_v`, `recoil_h`, `recoil_first`,
  `recoil_recover`, `recoil_ads`: each shot turns the view up and a
  little sideways over ~50 ms; when firing stops the view settles back by
  what the player did not already pull down.
- **Sprint and guns.** Firing or aiming ends the sprint; sprinting lowers
  the gun (Phase 27 sprint pose).
- **Feedback.** The hip crosshair opens with the predicted cone and hides
  aimed; headshot marker and sound.

### Task list

| # | Wave | Task | Where | Verify |
|---|---|---|---|---|
| 1 | 1 | Aim bit, aimed walk in both sims, bloom + stance, headshots, hit flag, weapon def fields, data; PROTOCOL + GDD | `server/`, `client/shared/`, codec, `test/` | sweep; `t45-gunplay`; harness A/B vs main |
| 2 | 2 | Client: send the aim bit, view recoil + recovery, sprint/aim/fire rules, crosshair bloom, headshot marker + sound; `-uiMotion` gains a recoil burst phase | `client/godot/Game/` | `fp_motion.py`; rig log of view pitch over a burst; `make godot-test` |
| 3 | 3 | QA-STATUS "Phase 28"; numbers tuned from a playtest | `docs/`, `server/data/items.json` | sweep green |

### Acceptance criteria (C216-C220)

- **C216 Aiming matters.** Aimed cone under a third of the hip cone;
  aimed walk 2.25 m/s; sprint cannot be held while aiming.
- **C217 Bloom.** Ten held shots open the cone; a pause of a second
  closes it.
- **C218 Headshots.** A head hit on a humanoid does twice the body
  damage and is marked; a creature has no head zone.
- **C219 Recoil is real.** A held burst climbs the view by the weapon's
  numbers and the shots follow it; releasing settles it back; no frame of
  the burst is a pop (C212's measure).
- **C220 Nothing else moved.** Sweep green; existing conformance
  scenarios bit-identical.

# Phases 29–36 — gear, production, economy, worlds (drafted 2026-12-19)

Decisions (user, 2026-12-19):

| Topic | Decision |
|---|---|
| PvP | On. Friendly fire is on and unpenalised; party / guild / team membership is social, not a damage filter. Security gradient: faction core planets are safe zones defended by NPC and player defences (ground and orbital intercept); risk grows with distance from faction influence |
| Death | Soft death first: downed, then revived or executed. On death you keep what is equipped (it takes a durability hit) and drop your bags, lootable by anyone. No bag drop in a safe zone |
| Storage | Safe-zone / NPC storage is never lost. Player-base storage is lootable when the base falls |
| Bases | Can be assaulted, conquered, destroyed — only under a declared war / active hostilities |
| Ships | Not equipment: a place you are inside, some are moving bases. Destroyed = lost with cargo; the wreck is lootable / salvageable for a while, then cleaned up |
| Vendors | Low-rank starter gear and basic materials only. Everything else is crafted |
| Production | Raw → refined → part → component → item / ship component / building component. Unattended machines; guild-scale bases |
| Quality | Deterministic from crafter skill + material grade. 1–100, shown as Crude / Standard / Fine / Superior / Masterwork; about ±15 % on stats and max durability |
| Attachments | Per-weapon slots; visible on the model and change stats |
| Carry | Weight-based. Haul by ground vehicle or ship |
| Factions | 3 main joinable factions, not sworn: switching costs reputation and a cooldown. Many minor NPC factions with standing, each with pros and cons |
| Worlds | Many planets: local variants of the basic materials everywhere, exotics per planet. One shard per planet and per space lane (ship combat, stations, space mining) |

| Phase | Name | Scope |
|---|---|---|
| 29 | Item instances | Unique items get identity and state. Planet id on everything placed. No new gameplay |
| 30 | Armor that matters | Damage types, armor per body zone, penetration, durability + repair, NPC armor applies, weight + encumbrance |
| 31 | PvP and soft death | Player damage, security levels per zone, guard response, downed / revive / execute, bag drop, safe storage |
| 32 | Weapon customization | Sockets on meshes, attachment items, ammo types, gunsmith screen |
| 33 | Production chain | Parts and components tier, machines with offline queues, quality, ship and building components, damageable structures |
| 34 | Economy and factions | Trade with escrow, local markets, finite-stock faction stores, contracts, standing, the 3 main factions, minor factions, outpost capture, guilds (roster only). Wars and base assault wait (see "Further decisions") |
| 35 | Planets | Planet as data, biome resource tables, procedural nodes, shard per planet, travel |
| 36 | Space lanes | Lane shards, ship interiors as moving bases, ship combat, wrecks, stations, space mining |

How the shards of Phases 35 and 36 own characters and hand them over:
[SERVER-MESH.md](SERVER-MESH.md) (built in parts behind `SA_MESH=1`; production runs it since #455).
Its first station stands since 2026-12-23: a plain dock over Haven ("The station" there;
defaults chosen, open to review). Vehicles are things in the world with an owner of their own and can be stolen
([VEHICLES.md](VEHICLES.md), #309; the parts marked *default* there are open to review). A party lasts two minutes without
one of its players (user, 2026-12-23).
The sun and the four other planets came as placeholders on 2026-12-24 (#341): on the map,
in the sky, and closed to ships until 2026-12-25 ("The other worlds"). Homes 150 km from Haven, the contested planet 250 km, the
sun 300 km (user, 2026-12-24). Next: a cruise drive, so that a trip takes 2 to 5 minutes
(#342). Radii (1,500 m, contested 2,500 m, sun 7,500 m), violet, the marks on the map and
where a ship is stopped are defaults chosen, open to review.

### Cruise drive (#342)

Contract: GDD "Cruise drive", PROTOCOL (`input` and `flags`), SERVER-MESH "Cruise and the
borders". Decided by the owner: a trip takes 2 to 5 minutes. Defaults chosen, open to review:

| Topic | Default | Alternative not taken |
|---|---|---|
| Start | `R`, 4 s charge, flying on meanwhile | hold the key; stand still to charge |
| Steering | by hand, a half turn in 13 s | no steering; an autopilot to the marked world |
| Speed | set by the distance to the nearest world, at most 2 km/s | the pilot's throttle |
| Arrival | drops out by itself 2.5 km above the surface, 3.8 km at the sun | the pilot has to brake, and can overshoot |
| Other ships | a cruising ship passes through them | ramming at 2 km/s |
| Cost | none | fuel, or a part to craft |
| Fights | a hit resets the charge, once ships can be damaged | leaving at any time |
| A passenger's look (#352; owner decision 2026-12-24) | goes along with the cabin when the ship turns | stays level, and the cabin turns round them |

| Slice | What | Needs |
|---|---|---|
| D1 | the client's moving origin; no change to play (built) | |
| D2 | the rule in both simulations with conformance cases, the bits, the server, prediction and harness (built: t25, t59) | after or with Vehicles V3 (#335): both change the ship's state |
| D3 | key (`R` also reloads on foot: it must not do both in the seat), screen, light and sound (built) | D1, D2 |

| # | Criterion |
|---|---|
| C273 | Every trip between two worlds, or a world and the sun, takes 2 to 5 minutes, flown by the harness for one home, the contested world and the sun |
| C274 | A ship under cruise input aimed at any world, the sun or the station never enters a zone above 81 m/s and never passes through anything solid |
| C275 | Go and C# give the same path through charge, cruise, turn, drop-out by key, by `S` and at a zone |
| C276 | With 100 ms delay and jitter the pilot's ship never moves against its cockpit, and once out of cruise the usual limits for corrections hold |
| C277 | Seated 300 km out, at rest and at 40 m/s, the cockpit, hands and crew are as steady as at the station |
| C278 | A crew of three arrives together; a passenger's client shows the same ship and the same drop-out (until #456: a player's ship has one seat) |
| C279 | A pilot who loses the connection in cruise leaves a ship that is down to 80 m/s within 2 s of the server noticing |
| C280 | Leaving Haven, cruising and coming back crosses the border both ways as before, with the mesh demonstration still passing |
| C281 | In a zone, on a deck, outside `space` and on a single host the drive does not start, and the pilot is told why |

**Flight controls (#467, owner's request 2026-12-25).** The ship has its own keys and mouse axes, and running engines
hold it up (`docs/GDD.md` "Input mapping"). Up is the ship's own top and not the planet's, boost is on
`Ctrl` and engines on `I` (accepted by the owner 2026-12-25). Defaults chosen, open to review: how fast a drift stops, and
that coming down on `Shift` alone always lands softly.

## Starting worlds (user, 2026-12-19)

Five planets at launch of Phase 35:

| Planet | Role | Security |
|---|---|---|
| The proof-of-concept world we have now | Testing / starter world, kept as is | Safe |
| One home planet per main faction (3) | Faction capital, safe storage, starter vendors, basic materials in that planet's variants | Safe; hostiles are engaged by NPC and player defences |
| One contested planet between the three | A small PlanetSide: one main base per faction, many outposts and camps that players and NPCs capture and hold | Open PvP |

The contested planet is where the faction war is played: capture points on outposts, NPC garrisons and patrols per faction, spawn at held outposts, front lines that move. It is also where the best non-exotic resources are, so production pulls players into the fight. The current planet radius is 150 m; the contested planet needs to be far larger — size is set in Phase 35.

## Further decisions (user, 2026-12-19)

- Downed players can crawl and bleed out over time; bleed rate follows the severity of the killing hit. Anyone can revive; some items revive faster or with more health.
- No guild war declarations for now. The three-faction fight on the contested planet is the PvP loop; player-base assault waits.
- On the contested planet a player or guild fights for a faction; with no allegiance, all three factions are hostile. Factions own outposts, not guilds. Holding an outpost gives its faction a spawn point, resource income and local market access.
- Vehicles fight: armed ground vehicles first, air later.
- Minor factions (miners' union, traders' league, mercenary company, salvagers, scientists, pirates) get their own small planets, bases or space stations.

## Phase 29 — item instances

An item def says whether it is `unique`. Unique = weapons, armor, tools, gadgets, accessories, vehicles. Everything else stays a stack.

A unique item is an instance: `uid` (server-issued, never reused), `item` (def id), `quality` 1–100, `dur` / `dur_max`, `maker` (character name, empty for vendor and loot), `skin`, `mods` (list, empty until Phase 32). Stats = def × quality curve; the def stays the single source for base numbers.

- Inventory: a bag slot holds a stack or one instance. Any number of the same unique def. Stackables keep one stack per id.
- Equip, drop, pick up, loot, sell, buyback, chest in/out, craft output, shop purchase, death spill all carry the instance whole.
- `equipped` maps slot → instance. The global `mod` slot stays until Phase 32.
- Skins: `weapon.pulse.dune` and `weapon.smg.frost` become `skin` on the base item; saves migrate.
- Quality in this phase: vendor and loot = 50; crafted = deterministic from the recipe's skill level (materials have no grade until Phase 33). Durability exists and is shown; nothing consumes it until Phase 30.
- Store: inventory / equipped / chest JSON gain the instance fields; `uid` from a Postgres sequence. `ponytail:` JSON columns kept — move to rows when the market (Phase 34) needs to query items.
- Planet id: zones, nodes, structures, the player's saved position and the world carry `planet` (one value today). Terrain radius and seed are read from the planet, not from constants.
- Wire: inventory, equipped, worn, loot and chest messages carry instances. Three ends: server, client, harness.
- Client: tooltips show quality tier, durability, maker; bag shows several of the same gun.

Criteria: C221 two rifles in one bag, each with its own uid, survive reconnect and a server restart; C222 an instance keeps uid / quality / maker through drop → pick up → chest → sell → buyback; C223 an old save (stacks, skin items) loads and migrates; C224 crafted item carries the maker and a quality that rises with skill; C225 every existing harness test still passes.

## Phase 30 — armor that matters (defaults chosen 2026-12-19, open to review)

- Damage types: kinetic, energy, explosive, thermal, corrosive. Every weapon, ammo, throwable and NPC attack has one. `ammo.cell` = energy; frag = explosive, fire = thermal, acid = corrosive; melee = kinetic.
- Zones: head (top 0.30 m, as headshots today), torso, arms, legs — by hit height and lateral offset on the capsule; melee and blasts hit the torso zone, blasts spread over all zones.
- Armor piece: `zones` it covers, `class` 1–6, `resist` per damage type (0–0.8), all scaled by quality. Slots as today: head → head; chest → torso + arms; hands → arms; legs, feet → legs.
- A hit: weapon/ammo `pen` vs the zone's best armor `class`. pen ≥ class: damage × (1 − resist × 0.25) (penetrated). pen < class: damage × (1 − resist) × 0.6^(class − pen) (stopped). Minimum 1. Headshot multiplier applies before armor, so a helmet matters.
- Durability: armor loses `damage absorbed × 0.1`, at least 1 per hit; below 50 % durability its class and resist scale down linearly to half at 0; at 0 it still occupies the slot. Weapons lose 1 per 50 shots / 10 swings; below 25 % spread and recoil grow. Death: equipped items lose 10 % of max.
- Repair: at a bench, costs the item's refined material, restores to full, lowers `dur_max` by 3 % each time (items wear out; the sink the economy needs).
- NPC worn armor applies with the same code. Wildlife gets natural `resist` on its def.
- Weight: every item def has `weight` kg. Carry capacity 40 kg + 0.3 per Athletics level; a pack adds its `carry`. Over capacity: no sprint and speed × 0.75; over 1.5 ×: cannot move. Vehicles and ships get `cargo` kg and a cargo hold (chest UI).
- Armor weight classes: light (Scout), medium (Raider), heavy (Bulwark): heavier = more class, more weight, sprint speed − 0 / 5 / 12 %.
- UI: paper doll shows per-zone protection and durability; hit feed shows "stopped" vs "penetrated".

Criteria: C226 a helmet reduces head damage and nothing else; C227 the same shot does more through class-below-pen armor than class-above; C228 a thermal-resistant suit takes less from fire than from kinetic; C229 armor durability falls with absorbed damage, repair restores it and lowers the max; C230 an armoured NPC takes less than an unarmoured one; C231 over capacity blocks sprint, a vehicle hold takes the load.

## Phase 31 — PvP and soft death (defaults chosen 2026-12-19, open to review)

- Zones carry `security`: safe (players cannot damage players; no bag drop), contested (open). The proof-of-concept world: spawn + relay safe, outpost / camp / range contested. Friendly fire is on everywhere PvP is on.
- Party members show as friendly (marker colour, no hit-marker sound change) — nothing blocks the damage.
- Health reaching 0 = downed, not dead: crawl at 0.8 m/s, cannot use items or weapons, bleed bar. Bleed time 60 s, less by overkill: 60 s × clamp(1 − overkill / max_health, 0.25, 1). Further damage shortens it. A headshot kill or blast overkill above 100 % max health = dead at once.
- Revive: anyone, 4 s channel at 2 m, up at 25 % health. Medkit: 2 s, 60 %. A new stim item: 1 s, 40 %, usable while moving.
- Execute: anyone hostile, 2 s channel at 2 m, or damage through the bleed bar. Give up: hold a key 2 s.
- Dead: bag contents (not equipped, not ammo loaded in the equipped gun) drop as one lootable bag for 5 min, visible to all; equipped gear takes the Phase 30 durability hit; respawn at the bound safe zone.
- Safe storage: a bank terminal in safe zones, 60 slots, unlimited weight, never lost.
- NPCs: humanoid NPCs go down the same way (short bleed, 8 s) so executions and revives exist in PvE; guards in safe zones engage a player who damages another near the border.

Criteria: C232 no PvP damage in a safe zone, damage in a contested one; C233 a downed player crawls, bleeds out, and a revive stops it; C234 execute drops the bag, equipped stays, anyone can loot; C235 no bag drop in a safe zone; C236 bank contents survive death and restart.

## Phase 33 — production chain (defaults chosen 2026-12-20, open to review)

Built before Phase 32 because it has no art dependency; Phase 32 (attachments) follows when the first-person art pass lands.

- Tiers: raw → refined material → part → component → final item. Every weapon, armor piece, tool, vehicle, station and structure is built from components; nothing final is made straight from materials.
  - Raws (nodes or drops): iron ore, copper ore, crystal, scrap, hide + new: carbon (coal seam), silica (sand), sulfur (vent), resin (plant), ice (water). Each raw has a `grade` 1–5 by node.
  - Refined: iron ingot, copper ingot, steel, glass, polymer, wiring, leather, powder cell chem, coolant, focus crystal.
  - Parts: plate, rod, gear, spring, tube, lens, circuit, power cell, casing, strap, blade blank, fabric weave.
  - Components: weapon — receiver, barrel, stock, grip frame, emitter, magazine body; armor — plating, padding, harness, visor; tool — drill head, motor; vehicle/ship — chassis, hull section, engine, reactor, avionics, wheel set; building — frame, panel, machine core.
  - Recipes stay generated (`tools/gen_recipes.py` + `craft.json`): a final item's shape lists components; rarity scales counts and tier of machine needed.
- Grade and quality: stackable materials, parts and components carry `grade` 1–5 (stacks split by grade). Output grade = floor of the input-weighted mean. Final item quality = clamp(skill term (Phase 29 formula, rescaled to 10–70) + 6 × mean component grade, 1, 100). Vendor materials are grade 1.
- Machines (placeable, powered by nothing for now — `ponytail:` power grid later): smelter (raw → refined), fabricator (refined → parts), assembler (parts → components → finals), chem plant (chems, cells). Each has an input buffer, an output buffer and a job queue (up to 20 jobs). Jobs run unattended and while the owner is offline: completion is computed from timestamps on load and on a 1 s tick. Hand crafting remains for basics (crude tools, bandage-level items) and is slow; bench and forge stay as tier-0 stations for parts so a new player can bootstrap.
- Hauling: machines take from and give to an adjacent chest or vehicle hold (one linked container in, one out; manual load otherwise). No conveyors yet.
- Structure cap per character rises 5 → 20; machines count.
- Vendor: sells only crude tools, Scout-tier (light) armor, sidearm, ammo cells, medkit, and grade-1 basic raws/refined in limited daily amounts per character; buys anything at the existing sell formula. Everything else leaves the stock list.
- Nodes: the five new raws placed in the existing zones; grades rise with distance from spawn (grade 1–2 safe, 3–4 contested, 5 rare in contested). Respawn as today.
- UI: craft panel shows the tree for a recipe (what is missing, at which tier), machine panel (queue, buffers, progress, linked containers), grade on stacks.

Criteria: C237 a rifle is built only through receiver + barrel + stock + grip frame + emitter, each from parts, each from refined, from raws mined; C238 higher-grade inputs and higher skill give a higher-quality rifle, deterministically; C239 a machine queue finishes while the owner is logged out and across a server restart; C240 a machine pulls from its linked chest and fills its output chest; C241 the vendor no longer sells mid- or high-tier gear, and a new character can still bootstrap to a crafted rifle from nothing; C242 stacks of different grade never merge.

## Stage 3 playthrough fixes (defaults chosen 2026-12-20, open to review)

- Craft weight warning: a craft card warns only when the output is 5 kg or more. It says PINNED when the bag after crafting would pass 1.5 × carry, and OVERLOADED when it would pass carry. It warns and never blocks.
- Bulk buy: a stackable shop row gets one ×10 button, shown only when the wallet and today's cap both cover 10. There is no quantity field.
- FIRST STEPS "crafted armor": a piece counts while it is in the bag or worn, but only if this character is its maker. Bought pieces and pieces made by others do not count.

## Phase 32 — weapon customization

Defaults chosen, open to review.

- Slots by class: rifle/SMG/DMR = optic, muzzle, underbarrel, magazine; pistol = optic, muzzle, magazine. Melee none.
- An attachment is an item instance (quality, maker, weight). Fitted, it lives in the weapon's `mods`; the weapon carries it through trade, drop, bank and death.
- Fit or strip anywhere, not while downed or mid-channel. No vendor sells attachments or special ammo: crafted (recipe tree) or looted.
- First set: reflex sight, 4x scope, suppressor, compensator, vertical grip, laser, extended magazine, quick magazine. Every one is a trade (a gain and a cost), scaled by quality.
- Ammo types: standard, armor-piercing (pen up, damage down), hollow (damage up, pen down). Penetration comes from the loaded ammo plus the weapon.
- Every fitted part shows on the gun in first person, third person and the sheet doll.

| # | Criterion |
|---|---|
| C243 | A fitted attachment changes the server-side numbers it claims (spread, recoil, magazine, reload, sound radius, zoom) and nothing else |
| C244 | A weapon keeps its attachments through drop, pick-up, bank, death and a server restart |
| C245 | Each ammo type changes damage and penetration against each armor class as the table says |
| C246 | Every attachment is visible on every gun in first person, third person and on the doll; a sight puts the aim point on the optic |
| C247 | The gunsmith screen shows each slot, what fits, and the stat change before committing |
| C248 | Attachments and special ammo come from the recipe tree and loot only |

## Loop defaults (defaults chosen 2026-12-20, open to review)

Five rules the loop playtests found undecided ("Loop polish 2", QA-STATUS).

| # | Topic | Default | Alternative not taken |
|---|---|---|---|
| 1 | Gathering past PINNED | A gather (hand or tool) never lands a unit that would take the carrier past 1.5 × capacity. The cmd refuses `pinned` when one unit of the node's lightest yield would; a yield lands only the units that fit (`done` with fewer, or `pinned` when none, no XP). Landed units stay. OVERLOADED (no sprint) is still reachable by gathering. Client words: "you can carry no more — unload into a chest or a rover hold" | an early pad chest for new players |
| 2 | Herd respawn on top of loot | A wildlife herd member (wildlife.json) does not respawn while a living, not-downed player is within its `aggro_radius` of its own post; it respawns the first tick the area is clear. Zone NPCs (camp, outpost) unchanged | a longer herd respawn |
| 3 | Hide | Hide was already on every beast herd (`loot.wild.small`, `loot.wild.big`); the drones (mech) drop none. Tuned by size: small 2 at 60 % → 75 %, big 2 → 4 (always). Recipe unchanged (scout gloves/boots take 6 hide). Two clears of the starter herd (8 kills) give ≥ 6 hide with p 0.996 (was 0.950); one clear expects 6.0 (was 4.8) | a 4-hide recipe |
| 4 | Gun wear across sessions | The shot / swing count toward the next durability point lives on the weapon instance (`uses`, saved with the item, sent on the wire when non-zero). It survives reconnect, restart, trade and drop; owed wear and uses are also flushed into the final save on disconnect. Old saves load with 0 | a per-character counter |
| 5 | Starter cull ammo vs payout | `mission.cull.wild` pays 200 CR (was 120). A Crude Pocket Pulser (q16) does 18 a hit to a 23 hp green blob, 2 hits a kill, 8 for the four; at 2 CR a cell that is 16 cells / 32 CR at a 60 % hit rate (16 %) and 24 cells / 48 CR at the playtest's one in three (24 %). Weapon balance untouched | 30 reward cells (missions carry no item reward yet) |

## Phase 34 — economy and factions (defaults chosen 2026-12-20, open to review)

Built on the proof-of-concept world (the starter relay world of `docs/visual/WORLD_BIBLE.md`), which has two contested points already (`outpost`, `camp`). Phase 35's contested planet reuses every rule here with more points. No war declarations and no player-base assault (owner, 2026-12-19): the faction fight over outposts is the loop.

**Factions and standing**

- Three main factions, joinable. Identities are approved (VIS-01, `docs/visual/FACTIONS.md`, which owns names, colours, marks and voice):

  | Id | Name | Short label | Home (Phase 35) | Swatch |
  |---|---|---|---|---|
  | `compact` | The Breakwater Compact | Compact | Tidemark | Cobalt #2458B8 |
  | `league` | The Kiln League | League | Cinderbank | Vermilion #BC442B |
  | `assembly` | The Canopy Assembly | Assembly | Ilex | Jade #17664F |

  Each has a recruiter in the relay safe zone. The relay itself stays neutral.
- Identifiers. The ids above and `pirates` (the raiders) are new and are the storage keys from the first Phase 34 save on; they never change after that. Two older identifiers stay as they are: the zone layout field `faction` with values `scrap` and `colony` is a building-kit skin (`server/internal/defs/layout.go`, `art/structs/<role>.<skin>.glb`), not an allegiance. Phase 34 data uses `owner` for who holds a point and `faction` only on characters; the layout field is not renamed in this phase. Faction kit skins for held outposts are VIS-09 and change no collision.
- A character has `faction` (one of the three, or none) and `standing` −100…+100 per faction, main and minor. Starts at 0.
- Join: free at a recruiter with standing ≥ 0. Leave or switch: standing with the faction left drops by 30, and no new pledge for 24 h. Standing below −25 with a faction: its recruiter refuses and its NPCs are hostile.
- Standing moves: +1 per enemy-faction NPC killed near a capture point (cap 20 a day), +5 per capture taken part in, + contract rewards; −5 per own-faction NPC or member downed, −10 per execution of a member. Friendly fire stays on and does damage; standing is the only brake.
- Rank from standing with your own faction: 0 Recruit, 25 Trooper, 50 Veteran, 75 Officer. Rank gates the faction store rows and the market fee (5 / 4 / 3 / 2 %).
- Minor factions in this phase are standing + contracts only, two of them, at the relay: Miners' Union (supply contracts for raws and refined) and Traders' League (hauling contracts between markets; its standing lowers the listing fee by up to 2 points). Raiders become the minor faction `pirates`: hostile at any standing below +50, which nothing grants yet. Their own planets, bases and stations are Phase 35/36.
- Faction mates show in the faction colour on markers, compass and map. Unaligned players: neutral to faction NPCs on this world; hostile to all three on the contested planet (Phase 35).

**Outpost capture**

- A zone may carry `capture`: a point (position, radius 12 m), an `owner` faction and a garrison list. `outpost` and `camp` get one each; both start owned by `pirates`.
- Presence = living, not downed, characters and NPCs of a faction inside the radius. One faction present alone moves the bar: 60 s to neutralise an owned point, then 60 s to take it. 2 capturers ×1.5, 3 or more ×2. Two or more factions present: the bar holds. Nobody present: it drifts back to the owner at half speed. Unaligned players can neutralise but not take.
- On capture: the old garrison stops respawning; the new owner's garrison (grunt/gunner archetypes in the faction's colours, same numbers as today's raiders) spawns over 60 s; map, compass and a server-wide line announce it. Everyone present on the winning side gets the standing and 100 CR.
- A held point gives its faction: a respawn choice for members (nearest held point or safe zone), a market terminal and faction store there (members only), and income: every 10 min the faction store gains grade-2/3 raws from that zone's node table, and each member online gets 15 CR (cap 180 a day).
- Counter-attack keeps the fight alive at low population: every 15–25 min the pirates send a raid party (4–6 NPCs, by the number of defenders online, never more than 8) from off-zone at a point they do not hold. NPC garrisons can lose a point to it.
- Owner, bar and next raid time persist; a restart keeps them.
- Vehicles fight is not in this phase (armed rover: Phase 35 with the larger world).

**Trade**

- Direct trade: two characters within 5 m, not downed, not mid-channel. Each side puts items (instances whole, stacks by quantity) and credits into an offer and confirms; any change clears both confirmations; on both confirmed the swap is one atomic server step that checks ownership, credits and that neither side ends past the pinned weight. Walking past 8 m or taking damage cancels.
- Market terminal: in the relay safe zone (open to all) and at each held capture point (holder's members). A market is local: a listing is bought and collected at the terminal it was posted on, so hauling between markets is play.
- Sell orders only (buy orders are `ponytail:` — add when sell orders show thin markets). Post: item or stack, a price per unit, the item moves to escrow, a non-refundable listing fee (5 % of the ask by rank, minimum 1 CR) is the sink. Up to 20 listings per character. Unsold after 72 h: back to the seller's collect box at that terminal. A sale pays the seller's collect box; credits and returned items wait there with no expiry.
- A point that changes hands: listings stay, but only the new holder's members (and each seller, for their own collect box and cancellations) can use the terminal.
- Store: listings and collect boxes are rows (`market_listings`, `market_box`), item as JSON with its instance fields. Inventories stay JSON columns.
- The panel: browse by category, sort by unit price, filter by quality tier and grade; a listing shows what the tooltip shows (quality, durability, maker, mods).

**Faction stores and contracts**

- Vendors stay as decided: starter gear and basic materials only. A faction store sells only what its faction was given or earned: outpost income and contract deliveries. Stock is finite, shared by all members, persisted. Price = item value × 1.2, paid in credits; rows are gated by rank.
- Contracts come from a faction board (main and minor factions), built on the mission system:
  - supply: deliver N of an item at grade or quality ≥ a floor; pays credits (value × 1.3) and standing; the goods enter that faction's store. Generated daily from what the store is short of against a target list per faction;
  - combat: take part in a capture, defend a held point through a raid, down N enemies near a point;
  - haul (Traders' League): move a sealed crate from one market to another within a time.
- A character holds up to 3 contracts. Supply contracts are open to non-members with standing ≥ 0 (that is how an unaligned crafter earns standing).

**Guilds (roster only)**

- Persistent named group: create for 1000 CR at the relay, tag of 2–4 letters shown by the name, leader / officer / member, invite and kick, guild chat channel, guild colour on markers. Up to 50 members. No shared bank, no pledge to a faction, no wars in this phase.

**Wire and UI.** New messages for faction state, standing, capture state per zone, trade offer, market list / post / buy / collect, contracts, guild roster. Each has three ends: server, client, `.mjs` harness. HUD: a capture bar when inside a radius, owner colours on map and compass, faction and rank on the sheet. Placement, states and the recruiter and market screens follow `docs/visual/UI_DESIGN_SYSTEM.md`; the three 16 px marks and the capture states are coordinated with the VIS track before the panels are built.

Task list:

1. Factions and standing: data (`factions.json`), character fields, recruiters, join / leave rules, hostility by standing, markers. Store migration.
2. Capture points: zone data, the bar, garrison swap, persistence, announcements, respawn choice.
3. Pirate raids and outpost income.
4. Direct trade.
5. Market: rows, terminal, listing / buying / collect box / expiry, fees.
6. Faction stores and contracts (supply, combat, haul); minor factions.
7. Guild roster and chat.
8. Client panels and HUD for all of the above; playtest of the loop with two clients in different factions; QA-STATUS evidence.

| # | Criterion |
|---|---|
| C249 | A character joins a faction at a recruiter; switching costs 30 standing and blocks a new pledge for 24 h; faction and standing survive reconnect and restart |
| C250 | Standing below −25 makes that faction's NPCs hostile and its recruiter refuse; above it they are not |
| C251 | One faction alone on a point neutralises then takes it in the stated time; two factions present hold the bar; an empty point drifts back to its owner |
| C252 | A capture swaps the garrison, the map colour, the respawn choice and the terminal's users; owner and bar survive a restart |
| C253 | A pirate raid arrives on schedule, scales with defenders, and can retake a point from an NPC garrison |
| C254 | A direct trade moves both offers atomically or not at all: a changed offer clears confirmations, a disconnect or a walk-away leaves both bags as they were, and no item or credit is duplicated or lost under concurrent confirms |
| C255 | A listed instance keeps uid, quality, maker and mods from seller to buyer; the fee is charged once; the seller is paid through the collect box; an expired listing returns whole |
| C256 | A listing posted at one market cannot be bought or collected at another |
| C257 | A faction store never sells what was not delivered or earned: its stock falls with each sale, rises with outpost income and supply contracts, and survives a restart |
| C258 | A supply contract takes goods at or above its floor only, pays credits and standing once, and the goods appear in the store |
| C259 | A guild's roster, ranks and tag survive restart; guild chat reaches members only |
| C260 | Every earlier harness test passes; listings, boxes, capture state and standing pass on SQLite and Postgres |

## Vehicles as things in the world (#309, decided 2026-12-24; defaults open to review)

Vehicles stop being items: each has a record of its own, stays where it was left
and can be stolen. Locks, breaking in and the alarm are part of it. Rules, storage,
wire, mesh, slices V1 to V6 and criteria C261 to C272 are in `docs/VEHICLES.md`.

Defaults chosen with the locks (#338): the breach kit's recipe (a drill head, a motor and
avionics, 8 s, value 160, 2.5 kg) and its picture, the cutter's; the key L; an alarm that
shares the banner with "taken"; a synthesized siren and an amber flash; and that a
stranger's vehicle does not show it is locked before one tries it.

## Hangars: storing vehicles at a port (#518, decided 2026-12-25; defaults open to review)

Owners put their vehicles away and bring them out at a port's kiosk, by a lift, and see
all of them in a tab of the backpack. A vehicle is stored at one port and stays there.
Rules, record, wire, slices H0 to H6 and criteria C282 to C291 are in `docs/HANGARS.md`.

## Buggy and utility rover (defaults chosen 2026-12-24, open to review)

- Buggy: one seat, 150 kg, Construction 3, 20 s, Chassis, Wheel Set and Motor,
  350 XP. Utility rover: two seats, 400 kg, Construction 5, 30 s, the rover's
  parts and two Panels, 640 XP.
- Both have the rover's health (200), lock (45 s) and driving.
- A make costs and does the same as any other make; it is a look.
- One cockpit for all eight, in the make's colour. The steering wheel turns 45
  degrees at full lock, so the hands never let go. The seat hint shows for 5 s.
- The first rover has a model like theirs, `vehicle.rover.v2`: open sides, a
  cargo bed, the same cockpit. It is 2.0 m wide and 3.6 m long, from 1.7 and
  2.2; its seats and collision shape follow. Price, hold, health and driving stay.
- All eight buggies and utility rovers are baked from detailed sources the same
  way (`.v2`): about 36k triangles each, lamps that glow, no glass. Seats and
  collision shapes follow each model; price, hold, health and driving stay.

## The freight truck (defaults chosen 2026-12-25, open to review)

- Two seats, 2,500 kg, health 500, lock 60 s, 18 m/s (the owner's numbers). *Defaults:* 3.5 m/s²
  away, 6 m/s² on the brake, 0.7 rad/s in a turn, clear 12 m.
- A vehicle's driving numbers are its row's (`drive`); every other vehicle keeps the rover's.
- The model is built in Blender (`art/tools/bpy/truck.py`), 19,000 triangles, with a cab one sits in
  and two cases of freight on its bed that are always there, whatever is in the hold.
- No recipe and no price: nobody can make one until the economy says what it costs.

## The neutral item set (decided 2026-12-24; defaults open to review)

- Every item gets a neutral model and icon first; makers' versions are extras
  (`docs/visual/ITEM_SET.md`). The Pocket Pulser is the test piece.
- *Default:* triangle budgets are 22,000 for a long gun, 14,000 for the sidearm and
  7,500 for an attachment (`art/tools/verify.mjs`).
- *Default:* a gun's lamps are cyan at every rarity; the bags' frame shows the tier.
  (The box guns' accents took the rarity colour.)

## Sound — foundation and first session (#326, defaults chosen 2026-12-24, open to review)

The owner's decisions: recorded CC0 files are used, and guns are a punchy
mechanical shot with a light energy layer. Defaults chosen by the agent:

- Loudness targets, LUFS over the loudest 200 ms: own pistol -21, range
  target -22 at 4 m, shuttle drive -32, interface -31 to -39, deck steps
  -47, station hum -49. Steps are quiet because two playtests called the
  first ones too loud.
- Three sliders under the master (effects, ambience, interface); a music
  slider comes with the music.
- `-` and `=` step the volume in the station, which has no menu.
- Ground vehicles (owner: electric whines for the buggies, mild engines for the
  two-seaters, each its own): run loops at -35 to -41, idles at -40 to -42,
  tyres at -42; heard to 45-75 m. Which vehicle has which motor is the agent's.

Next, each its own issue: combat (the other guns, impacts by surface, being
hit, near misses), ships and machines, places and creatures, music.

## The Haven shuttle (#375, defaults chosen 2026-12-24, open to review)

The owner asked for a shuttle that ferries people from Haven Port to Haven
Station on an interval, with an NPC pilot and copilot, that takes players and
cargo if there are any and leaves regardless; and for a landing field with room
for it and for freight to be staged later. Rules and contract:
[SHUTTLE](SHUTTLE.md). Defaults chosen by the agent: one shuttle, free, a round
trip of 240 s by the clock, six passenger seats, passengers sit during the
flight, and the freight on board is scenery until player freight is designed.
It needs the mesh: a single host has no station to fly to.

Three more lines (#406, the owner, 2026-12-24) fly between the port and the bases
on Haven, each with the shuttle of the maker that fits the faction: Rivet Works
for Breakwater, Switchback for Kiln, Lumen for Canopy. The pairing, the timetable
(240 s, one after the other on a second pad at the port) and that anybody may
ride whatever their faction are defaults chosen, open to review.

## The other worlds: capitals, stations, outposts (defaults chosen 2026-12-25, open to review)

The owner asked for a capital and a space station on each faction's planet, and on the contested
planet a station for each faction, equally far from each other, with an outpost straight under it;
and for shuttles between every station and its city or outpost. Contract: [WORLDS](WORLDS.md).
Built behind the mesh, which production runs since #455.

| Topic | Default | Alternative not taken |
|---|---|---|
| Names | Lantern Reach, Hearthfall, Ringwood; Breakwater, Kiln and Canopy Landing; Breakwater Watch, Kiln Crossing, Canopy Vigil | the planet's name for all |
| Where a station hangs | 1,000 m over its city; Haven's too since #742 | higher, as Haven's was (3,850 m), which takes the shuttle longer |
| Who may enter | everybody, whatever their faction | capitals closed to the other two |
| Safety | homes safe everywhere; an outpost 110 m around, the rest of the contested planet open PvP | no safe ground there |
| Inside a station | Haven Station's hangar in each faction's own hull | an inside for each |
| Shuttles | the pairing of Haven's lines, every 4 minutes, free | one maker for all |
| Sunlight | the sun never stands lower than 25 degrees under a sky, until a world turns ([SOLAR-SYSTEM](SOLAR-SYSTEM.md)) | dark sides |

## Planets that turn (#742, decided 2026-12-25)

The owner decided: the planets turn, with day and night; a full day is 90 minutes;
nights are moonlit; Haven first; night changes no rule. The planets go round the sun
together for now. Orbits of their own come later (#743), for worlds that are closer or
further and freight that takes less or more time. Contract, defaults and slices:
[SOLAR-SYSTEM](SOLAR-SYSTEM.md). The largest default to review: Haven Station comes down
from 3,850 m to 1,000 m over the port, as the other worlds' stations, so that it turns
with Haven.

### Launch yards of the homes (#758, defaults chosen 2026-12-26, open to review)

- Outer Quay's landing deck lies 2 m under the transfer plane (4 and 6 m), because the lift stands on 2 m of gear; the atlas has one height.
- Of the 24 m bridge the inner half is fixed and the outer 12 m slide out: a leaf of 24 m has nowhere to go but into the hoist's shaft.
- The haul road is built from Coil House to the yard and on to the city's street at z -30, not all the way round.
- Anybody may walk into the hall, the galleries and the deck. The home is safe everywhere, and nothing in it can be taken.

## Factions on the frontier (#547 slice W1, 2026-12-25; defaults chosen, open to review)

Rules in `docs/GDD.md` "Factions and standing", contract in [FRONTIER-WAR](FRONTIER-WAR.md). Chosen while building:

| What | Chosen | Instead of |
|---|---|---|
| +1 for a kill | any rival or raider outside the safe zones | only near a capture point: there are none yet |
| Kills in the capitals | no gain; the penalty for one's own stays | – |
| Finishing a downed member with a shot | −10, as an execution | nothing beyond the −5 for bringing them down |
| Leaving at standing 0 | −30: that faction's guards are hostile and its recruiter refuses until it is won back | a floor at −25 |
| Caps | per reason and faction, by UTC day | one for all |
| Who hurt a guard or a member | hunted 60 s by that faction, into the safe zone too | safe there, as from the rest |
| A member's hurt | is a guard's business within 60 m | on the whole planet |
| NPC against NPC | the nearest rival it sees, looked for twice a second | every one of them, every tick |
| Faction of others | told to everybody as the `worn` slot `faction` | only to members |
| Dress | recruiter and quartermaster wear their guards' clothes without the helmet | models of their own |

## The supply war on the frontier (#547 slices W2 to W5, 2026-12-25; defaults chosen, open to review)

The owner accepted the plan's defaults (convoys as a slow baseline, supply without bonuses, the way home automatic,
everything but the capitals can be lost). Rules in `docs/GDD.md` "The supply war". Chosen while building:

| What | Chosen | Instead of |
|---|---|---|
| Freight | one item for supply, one for raw, cases of 25 kg | the ores and ingots themselves: a counter with forty prices |
| Where the war is kept | one row of the place in `structure`, written with whatever it traded with | tables of its own |
| A truck's people | two in the truck and two in the rover ahead, on foot when they fight | shooting from the seats |
| Somebody in the way | a truck goes round people and vehicles; who keeps jumping in front holds it up for 20 s; vehicles across both lanes stop it | anybody stops any convoy by standing there |
| Vehicles take no damage yet | a truck is lost when its crew is dead | destroying it (waits for vehicle damage) |
| Garrison after a capture | comes over 60 s, and not while an enemy is within 60 m | at once |
| Coming back | a member may choose for 10 s more; without a choice, the capital of their faction, and so when they join again | always the nearest place of the faction |
| Who attacks first on a border (owner, 2026-12-26) | the two factions by turns | the one with more supply: the League lost that race in every run of 30, and ended with 12.7 places of 42 to 14.7 and 14.6; now 14 each |
| A loan | gone 10 minutes after it was left empty and out of sight, an hour with cases in it | one's own for good |
| Ammunition in the store | 2 CR a cell, though it has no value to sell for | free |

## The Contested Frontier, 5 km (#128, decided 2026-12-25; defaults open to review)

The owner approved building the planet of `docs/visual/frontier`, and the decisions, the order of work and
the shared contract are in [FRONTIER](FRONTIER.md). It is built as place `frontier` beside the live
`conflict` and replaces it only with the owner's approval.

Owner, 2026-12-25: the work follows the
[master plan of the supply war](visual/frontier/SUPPLY-WAR-MASTER-OPUS.md) in its order, with measurements before
any balance number changes. The new planet takes the place of `conflict` after the simulated balance runs have
passed, and then with the owner's approval. The three [capital freight yards](visual/frontier/aprons/README.md) are
built after the three supply corridors work.
The [freight from the home worlds](INTERPLANETARY.md) follows the ground baseline, the Compact's route first; Haven
Lock's yard is built with its fourth slice. What it does to the economy was decided on 2026-12-26: lots are made of the
raw freight that comes home, and stock small stores of the faction at the depots (INTERPLANETARY, "What makes it one economy").

## Moves, shown actions and dragging (#496, decided 2026-12-25; defaults open to review)

The owner decided: build every animation other players cannot see yet, reload first; a weapon swap has an
animation and blocks fire; crouch, slide, roll, climb and emotes; a downed player crawls, an incapacitated
one is dragged by others. Contract, with the numbers: [MOVES](MOVES.md).

| Topic | Default | Alternative not taken |
|---|---|---|
| Swap | 0.5 s for every weapon | a time for each weapon |
| Crouch | hold Ctrl; smaller target, steadier gun; the collision shape stays | crawl spaces only a crouched body fits |
| Slide | crouch while sprinting | its own key |
| Roll | no immunity, 1 s between two | invulnerable frames |
| Climb | ledges of 0.5 to 1.3 m, from the ground | from a jump too, which reaches over 2 m walls |
| Incapacitated | the last 20 s of the bleed, so a heavy wound starts there | a second health bar |
| Who may drag | anybody, but only the own party out of a safe zone | the party only |

## Undersuits (defaults chosen 2026-12-25, open to review)

The owner asked for a bodysuit as an item to put on and take off, with a slot of its
own: a grey default with a light pattern, digital camouflage for each faction, a grey
one, and a few more. As built: GDD "Undersuits".

| Topic | Default | Alternative not taken |
|---|---|---|
| Stats | none, it is for the look | a little cold or damage protection |
| Everybody starts in one | the standard suit is issued, worn, to a character without any | a recipe or a shop only |
| The other nine | made at the bench from one padding | sold by the factions' vendors |
| Faction camouflage | anybody may make and wear it | members only |
| More patterns | dune, jungle tiger, carbon, flight, thermal | - |

## Launcher — a separate executable (#196)

Owner decisions (owner, 2026-12-22): **one Velopack package** holding both
executables (same feed, full + delta packages, installer and AppImage
names); **Linux stays** (the launcher is .NET + Avalonia, `win-x64` and
`linux-x64`); **on PLAY the launcher closes** and the game opens at the
character select. Contract as built: GDD "Launcher".

Defaults chosen, open to review:

| # | Topic | Default | Alternative not taken |
|---|---|---|---|
| 1 | Exe names | The launcher keeps the main exe's name (`SpaceAdventure.exe` / `SpaceAdventure.x86_64`); the game is `game/SpaceAdventure.exe`. Shortcuts, existing installs and `pack.sh --mainExe` are unchanged, and an old install's update restarts into the launcher | a new main exe name (Velopack would need a migration) |
| 2 | "Closes" | The window hides; the process stays, hidden, until the game exits (an AppImage unmounts when its main process ends; one path for both OSes). The game hands back with exit code 64 (SIGN OUT, a 401, no session) and the window returns | exit, and the game restarts the launcher |
| 3 | Session handoff | The launcher writes `[identity] session` / `email` into the `sa.cfg` the game already reads; only those lines change; nothing secret on a command line | an argument or a pipe |
| 4 | Updates while playing | The hidden launcher re-checks every 300 s, downloads in the background and writes the version into a marker file (`SA_UPDATE_MARKER`); the HUD banner reads it; applied when the game exits. The game references no Velopack | the game keeps its own Velopack check |
| 5 | Stall guard | A download whose progress has not moved for 120 s (whole-percent progress: a ~20 KB/s floor on a full package) is abandoned: Offline, PLAY lit | no guard (a stall left PLAY dark for good) |
| 6 | A 401 in the select | The game clears session and token but keeps the email; the launcher shows `SIGNED OUT · sign in again` once for "email, no session", then erases the email. SIGN OUT clears all three (`Sign in to play`) | a second hand-back exit code |
| 7 | Headless select rig | `-uiSelectPlay <s>` under a rig reads the session in `sa.cfg` and goes through the select (replaces `-uiPlayReal`); the launcher's `--autoplay` presses PLAY for an e2e | a rig flag carrying a session |

**A second launcher (#201).** Defaults chosen, open to review (the owner
has not decided between refusing quietly and telling the player): **one
launcher per user; a second start exits quietly** (exit 0, nothing
written but a `launcher.show` request), and if the first launcher's
window is showing it comes to the front. While the game runs the second
start does nothing visible. Alternative not taken: a second window or a
message saying "the game is already running". Contract: GDD "Launcher",
"One launcher per user".

Verification: launcher `--selftest` in CI; shots of the six update and
four login states; Linux e2e against kind; a local Velopack feed proving
update → restart → game inside the AppImage (QA-STATUS, #196). Windows
(install the current release, update into this one, watch for stray
windows) needs the owner's machine.

## Deferred — and what would earn each one a place

Named so nobody builds them speculatively, and so the trigger is explicit.

| Thing | Build it when |
|---|---|
| Delta snapshots, more than one process for the same place | one process actually saturates — measured in `docs/SERVER-MESH.md` "Baseline". One process per place is Phase 35/36 work, contracts in the same document |
| OAuth / password reset email | Phase 16 made accounts the only door; reset needs SMTP that does not exist |
| More bodies and hair styles | colours landed in Phase 21; a new body is a third model, a style is one hair.py row — when the two models and six styles feel thin |
| Managed/hosted Postgres, replicas, backups | deploying somewhere real — the DSN is already the only thing that changes |
| Redis (cache, pub/sub, shared sessions) | a second server process needs to see the first one's state; until then the in-memory world is the cache and a function call is the bus |
| Multiple planets / star systems | one planet has enough content to leave |
| Walking around inside a moving ship | Phase 5 ships and the seated version feels limiting |
| PvP, player-vs-player collision | after NPC combat is fun; PvP changes every balance number |
| Guilds | chat landed in Phase 20; a guild needs a reason to exist first (shared bases or territory) |
| A persistent world players mutate (bases, territory) | started: Phase 23 placeables, Phase 24 the dock; plots and territory when two players want the same flat |
| Rig + animation clips | procedural motion stops carrying the fidelity |
| Timed crafting (a smelt that takes seconds) | a playtest says instant forging feels cheap; reuse the gather channel (`gather.go`), one knob |
| Item quality / durability / named crafts | wire + store change (per-instance item data); only after everything is craftable (Phase 22) and the loop is fun |
| Player-to-player trading | two players with different professions want to swap; needs a trade cmd pair and an escrow, after Phase 22 |
| Pack aggro (one herd member waking the rest) | a playtest finds herds too easy to pick off one at a time; until then overlapping `aggro_radius` does it |
| NPC flight (the `mob.flying.*` archetypes off the ground) | a herd that should be unreachable on foot is wanted; it needs an NPC airborne regime in steer.go |
| Gear abilities in the movement sim (hover boots, a dash) | Phase 13's `use`/ability framework and hotbar exist; the first sim ability needs both sims stepped identically plus conformance cases, like Phase 11's multipliers — build it when a second ability wants the sim, not the first |
| UDP / WebTransport | WebSocket latency is measured as the limiter, not assumed to be |

## Dispatch pattern (unchanged from Phase 1, because it worked)

Each phase runs the same three waves: **wave 0** freezes contracts (main
thread, docs only), **wave 1** lands the wire shape and the data with none of
the substance, **wave 2** fills in the substance in parallel, **wave 3** is
`qa` against the criteria. Wave 1 is what keeps wave 2 unblocked — `frontend`
develops against a server that speaks the whole protocol and does nothing
interesting, exactly as the Phase 1 skeleton server did.

Every table row above is sized for one agent dispatch: one file, ~150 changed
lines, one verify command, per `.omp/AGENTS.md` "Task sizing". A row that turns
out bigger than that is a main-thread task or a chain — split it, do not grow
the dispatch.

Phase 2's dispatch-ready briefs live in `docs/tasks/` in the `.omp/AGENTS.md`
TASK/FILES/CONTRACT/STEPS/VERIFY/REPORT/BUDGET format. Every phase since has
used its task table as the brief set, each row naming the contract paragraph
it implements.

## The public hall of a home station (#759, 2026-12-26; defaults chosen, open to review)

- The hall and its six rooms are open to everybody. The bridge to the freight pier is the crew's, as the plan has it: a player sees the pier
  through the gate and from outside, and does not walk there. Opening it means taking the pieces `door.bridge` and `door.crew` out of the hull's row
  in `system.json`; floor, air, safety and walls behind them are done and tested.
- The hall is for looks and company: nobody sells or stores anything there.

## Haven H0/H1 (#752, defaults chosen, open to review)

[Field survey](visual/haven/IMPLEMENTATION.md) keeps the six live origins. Reserve 65 m planning circles, a schematic 120 m front each side of the river and 10 m regional carriageways. These overlays confer no ownership or combat rights.
