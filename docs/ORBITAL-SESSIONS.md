# Private orbital training sessions

Server and client integration for [#190](https://github.com/stevenholder/space_adventure/issues/190)
on the station layout merged at `1181c5f`. New account characters enroll by
default. Use a persistent `DATABASE_URL` and a matching client. Set
`SA_ORBITAL_TRAINING=0` to create surface-only fixtures. Existing checkpoints
remain authoritative, and characters without a checkpoint keep their world
progress. The `-station` shortcut is still offline.

Creating a character connects it immediately. On a later launch the roster
highlights the last pilot played on this device if it still belongs to the account.
Press Play to resume that pilot's saved objective at the last accepted position,
even if they only walked or turned before disconnecting.

## Running a local pair

From `server/` on a development machine with Go 1.26, start an isolated server
with a new scratch database. Use a fresh file each time. Keep both ports local.

```sh
DATABASE_URL="sqlite://$(mktemp -d)/world.db" \
  go run ./cmd/server -listen 127.0.0.1:29190 -metrics=127.0.0.1:29191
```

From the repository root in another terminal, run:

```sh
dotnet build client/SpaceAdventure.Client.slnx
node test/station-pair.mjs "$GODOT" 29190
```

Use Node 22.13+ and set `GODOT` to the Godot 4.7.2 .NET executable.
The script registers two disposable accounts, creates two characters,
runs both headless clients concurrently and reconnects them. Use a test
database only. The accounts stay in that database until it is discarded.
`-stationSessionCheck` drives the capsule on loopback only.

### First-session timing (#189)

Use two independent players on the same build, each with a new character.
Launch the live client with `-stationLog` after `--` and a separate
`--log-file` path before `--` for each player. Leave guidance enabled
for both runs. Let each player work without coaching. After qualification,
ask them to find the pistol recipe again and record what they tried.
The fabrication bench accepts Interact after crafting, including after
qualification. The read-only view shows the ingredients and time. Look
for `Recipe reviewed, step=qualified` in the log. Record any help given.

| Record | Player A | Player B |
| --- | --- | --- |
| Client revision, server revision and seed from server startup | | |
| Display, input settings and marker setting | | |
| First pistol crafted / equipped (goal within 300 s) | | |
| Bench to firing line (goal under 60 s) | | |
| Qualified / airlock reached / time moving | | |
| First obstacle and recipe rediscovery | | |

Use the first `Pistol crafted`, `Pistol equipped` and `Qualified` entries.
They time the client receiving the corresponding server transitions.
Elapsed time includes inventory and crafting. Moving time counts physics
ticks with a position change. Both clocks restart with a restored snapshot.
Keep resumed, replay and scripted runs separate from fresh player results.
The pair test exercises logging and reconnects automatically.

### Manual controls

For a manual test use normal character creation on that server. Walk with
WASD, hold Shift to sprint and press Space to jump. These defaults, Interact, Backpack and
Reload follow the saved bindings. Use F to strip one scrap each from the hanging motor,
the satellite on rack R 01 and the pressure regulator on R 02. Take the
loose magazine body from R 02. Any order works. A thin teal outline marks
each available object. B shows your materials.

At the bench, choose a receiver, barrel or grip frame. Each takes one scrap.
Click CRAFT, then press F when the tray turns green to collect that part.
You can walk away or disconnect during any order. After making all three
parts, assemble them with the magazine body using the Pocket Pulser recipe.
Collect the pistol, press B and right-click its icon.
Escape closes the current panel or cancels a confirmation first. Otherwise
it opens the same game menu as on Haven. Settings and Controls apply to
both scenes. Escape or Return to Game resumes mouse look.
F collects practice cells at the line.
R reloads. Hold right click to aim and left-click to fire. F5 interrupts gathering or reloading
and recovers the kit. F10 leaves the station.
Use Interact (default F) and Enter at the skip gate to bypass training.
Escape cancels the prompt. Run the pair command with `--skip` to check cancellation,
confirmation, collision, boarding and a public reconnect. Use `-stationReplay`
when connecting with an established character for a disposable replay.

At dock 05 press F to review the kit and Enter to board. Escape cancels.
P only previews the flight. Append `--board` to the pair command above
to walk from the saved firing line through deployment and public reconnect.
Append `--walk` to quit at the salvage motor before interacting and verify
the next Godot process starts there with salvage still pending.
The station limits the backpack to training gear and the workbench to three component recipes and the starter pistol.
Movement checks cover travel speed and deck partitions. Godot handles
furniture collisions. Server aim checks use the stationary target faces.
No hostile entities, player damage or death events are enabled in the room.

## Player experience

Two colonists can reach the same suspended motor at the same moment. Each
collects a separate kit from three modules and the returns shelf. If one disconnects four seconds into fabrication, that
player returns to the same order. Once the deadline passes, the pistol
waits in the tray until collected.
The other colonist's session never changes.

On foot the station uses the surface walk speed (4.5 m/s), standing eye
height (1.7 m), 60° vertical field of view and saved mouse sensitivity.
The three pre-cut modules use the wreck gathering duration with one third
of the work per module and the normal bare-hand multiplier. The server
checks reach and uses the same movement cancellation rule as Haven.
Each pickup persists independently. Each salvage action yields one scrap. The loose magazine can be picked up instantly. The workbench uses the shared crafting simulation. Read the ingredients from `recipe.weapon.sidearm` in
[recipes.json](../server/data/recipes.json). Today that is one receiver,
one barrel, one grip frame and one magazine body. The level-one engineering
recipe takes eight seconds before speed modifiers. The training press substitutes one scrap for each component’s normal
inputs. The public recipes retain their refined material requirements. Keep the public wreck drops, skill curves and
recipe unchanged. The five-minute target in #189 still needs human timing.

## Who joins which world

1. When onboarding is enabled, insert the first checkpoint in the **same
   transaction** as creation of a new account character. If either write
   fails, roll back both. Never infer eligibility from playtime, credits,
   inventory or objective text. Existing characters without a checkpoint
   stay on their planet. Leave development guests on their existing path.
2. In [Server.join](../server/internal/server/server.go), validate version
   and ownership first. Resolve the selected character's route before
   `clearSpawn`, `joinIdentity`, world frames or insertion into `s.clients`.
   A failed read must be retryable. Only a successful lookup can establish
   that the row is absent. Recheck deletion before publishing the session.
3. Give the character one private room within the authoritative server.
   Share immutable station geometry and definitions. Allocate private
   inventory, a target mask and server-timed action channels. Reject a
   second active connection for the character across all modes. A second
   character on the account has a different checkpoint.
4. Close the room on disconnect or after 15 minutes without player input.
   Stop callbacks, release the connection and discard the in-memory world.
   Heartbeats do not extend idle time. Preserve the checkpoint. A process
   crash needs no shutdown save. On reconnect, claim a new revision before
   starting any actions. Limit one host to 128 rooms and refuse admission
   at capacity. Never fall through to the colony.
5. A qualified or explicitly skipped character retains clearance to board until
   #194 commits deployment. The deployment transaction consumes eligibility
   and marks the route deployed together with the one-time grant. Failed
   deployment leaves the dock checkpoint intact. Subsequent joins go to the
   planet. Never use cinematic completion as a deployment signal.

## Shuttle handoff (#194)

The station and public world share a single authoritative host. A pilot
within 3.5 m of (39, 18) with saved clearance can board. Reserve walkable
space on the safe relay pad, checking obstacles, other players and arrivals
already in progress. If the pad is full, retain the dock and allow retry.

One database transaction checks the revision and clearance, preserves
qualified or skipped as the receipt, sets Deployed and terminal revision
-1, discards private supplies and writes live gear and landing coordinates.
No schema change is required. The chosen suit is the basic clothing.
Keep an existing live Pulser, otherwise transfer the crafted instance
or mint a level-one equivalent on skip. Fill an empty primary slot.
Top up live cells to 24 without reducing larger holdings. No training
ammo, other items, skills, currency or mission flags cross the boundary.

If interrupted before commit, rejoin at the dock. After commit, even if
the acknowledgement was lost, the public join reads the receipt and uses
the relay pad with no grant. The receipt stays consumed after spending,
selling or losing gear. Characters with no checkpoint use their existing
public route. Replay is disposable on both public routes and cannot board.
The transaction protects one grant. The in-memory landing reservation
and seat ownership assume a single host.

## Isolation boundary

Keep the station connection out of public snapshots, presence, chat, parties,
trades, PvP, shared drops and resource updates **in both directions**.
Dispatch by the authenticated connection's room. Ignore any client claim to
another room, checkpoint or target result. Resolve entity IDs locally and
reject unsupported operations before invoking any public handler.

Allow movement, station interaction, bag inspection, the designated bench
recipes, equip/draw, firing at the three local targets, reload, recovery and
the explicit skip and departure flows. Reuse the normal range checks,
channels, item definitions, input bindings and combat simulation on private
state. No world pickup, public storage, market, salvage of the issued weapon,
mission payouts or shared XP. The bench takes one unit at a time. Never pass
a station identity to the public [player save](../server/internal/store/player.go),
which can overwrite inventory, equipment, credits, skills and position.

## Durable record and transitions

Migration 011 adds one training row per enrolled character. The account and
character delete transactions explicitly remove dependent rows. Never log
the credential. The record holds a monotonic revision, step, station bag,
reserved input stacks, equipped flag, three-bit target mask and reload flag.
Keep the original UID, quality, maker, grade and durability where applicable.
Equipping references the same weapon. It never copies the item.

Every state change reads a committed revision, validates a candidate and
writes the entire replacement **only if the revision still matches**.
Increment on successful writes and on room acquisition. Bind delayed actions
to the room generation and craft revision. On conflict discard stale work.
On failure do not acknowledge success or publish the candidate. Reload the
durable state before retrying an uncertain commit. Serialize room mutations
outside the public tick lock. Use a single owning host per character for the
first release. Multiple simultaneous hosts require a fenced ownership lease
before enabling this route across replicas.

The server stores the last accepted deck X/Z and view direction in the
optional `Pose` field. Movement saves are coalesced while walking at two-second
intervals. Objective saves and reader shutdown also flush the latest sample
before releasing the seat. The public character's planet position stays
separate. The locations below are fallbacks for saves without a pose.

| Saved step | Committed facts | Fallback location and next action |
| --- | --- | --- |
| Salvage | Depletion mask, scrap and magazine | Resume at saved position with remaining targets outlined. |
| Bench | Scrap, any completed parts and the magazine | Refine missing parts or assemble the pistol. |
| Crafting | Reserved batch and server deadline | Resume production or collect the part or pistol. |
| Equip | Escrow consumed and one unique pistol in the bag | Fabrication. Equip and draw the saved pistol. |
| Range | Equipped pistol, target mask and reload progress | Behind the barrier. Refill and complete outstanding actions. |
| Qualified | Three distinct targets and a completed reload, pistol retained | Dock. Board for the colony. |
| Skipped | Explicit confirmation recorded, private items discarded | Dock. Preview the equivalent kit from #194. |
| Deployed | Live handoff committed by #194 | Colony. Never grant again. |

The shared [bench](../server/internal/server/bench.go) reserves all inputs and saves
the output and deadline together. Collection moves the tray into the bag in one
write. A full bag leaves the tray intact. Disconnect discards incomplete gathering
or reload timers and preserves the bench order.

F5 interrupts gathering or reloading, clears practice rounds and restores missing scrap or a missing
magazine at the bench. Finished parts are preserved. After crafting, the room has no action that can remove
the weapon. Equipping references the sole bag instance. Recovery preserves
its UID and hit progress. If damage is added later, death must use this
same recovery path before respawn.

## Range and replay

For #189, start with an empty training magazine. A refill tops up to two
magazines **including loaded rounds** (currently 24 cells). Only a completed
reload moving at least one round counts. Count each distinct server-confirmed
target once. Save qualification with the last requirement, in either order.
Discard practice ammo, including the loaded count, on leaving the range,
death, disconnect, skip and qualification. Refill is free on return.
No live ammunition is read or consumed.

Offer replay only from a deployed or established character. Release their
public seat first and save their live position through the normal path.
Construct a disposable empty session without a durable training row update.
Replay completion, cancellation, timeouts and crashes return to the original
live state. There is no deployment or reward capability in this mode.

## Verification

Run `go test ./...` in `server/`. For PostgreSQL set `STATION_TEST_DATABASE_URL` to a fresh disposable database and run `go test -race ./internal/server -run TestStation -count=1 -v`. The test migrates and writes the database. Do not point it at an existing game database.

Run `node --test test/station-checkpoint-model.mjs` with Node 22.13 or later.
The [executable model](../test/station-checkpoint-model.mjs) reads the game
recipe and magazine size. It uses a temporary SQLite file, two concurrent
logical rooms, synthetic server outcomes and an injected failed write.
The room revision stands in for a private item ID. This tests transitions
and rollback, not the production server, client, SQL migrations or transport.

Extended acceptance checklist for human review and later integrations

- Seat two new characters and a public observer on one revision. Record
  inventories, credits, XP, public resource counts and visible player lists.
  Gather from the same motor concurrently. Attempt chat, trade, party join,
  storage, a public target ID and a second login. Check both sides for leaks.
- Disconnect A halfway through crafting. Let B finish. After cleanup, A has
  one pending or ready order, B one pistol. Restart immediately after A's output
  commits but before its acknowledgement. Compare UIDs and bag contents.
- Interrupt a reload, repeat one target, die, idle out and resume. Verify
  the remaining prompt, zero exported rounds and the same weapon. Confirm
  that skipping a scene changes none of these facts.
- Test skip, qualification and reconnect at the dock with #194. Replay on
  an established character, disconnect and compare the public snapshot and
  checkpoint against the baseline. Record build, seed and any discrepancies.
