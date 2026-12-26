# Claude Opus — Build and playtest the Stillwater supply corridor

Start with the [master implementation and faction balance plan](SUPPLY-WAR-MASTER-OPUS.md) for shared tests, simultaneous play on all three fronts and world-wide comparisons.

**Moraine C8 → Sailbank C2 → Beacon C6 → Buoy C10 → Stillwater X1**

Start implementing from this file. Work from current main and take the first unfinished slice below. The goal is a playable supply run on the shipped 5 km Frontier. A player should be able to see why a truck leaves, follow it through a handoff, change the outcome and recognize the consequences at the bridge. Prove that loop before extending it to other regions.

## 1. Start here

1. Read [AGENTS.md](../../../AGENTS.md), [module ownership](../../../.omp/AGENTS.md), [roadmap](../../ROADMAP.md), [handoff](../../HANDOFF.md), [Frontier contract](../../FRONTIER.md), [supply war C300–C309](../../FRONTIER-WAR.md) and the [art bible](../ART_BIBLE.md). Use [the earlier Stillwater brief](STILLWATER-OPUS.md) for visual intent. Where a concept differs from the current build, retain the shipped IDs, geometry, rules and wire format.
2. Check current issues and PRs around #128, #546 and #547, coordinate ownership and use one short branch and PR per independent issue. Treat this as a sequence of deliverables. Reuse completed work and log the exact starting commit. Keep this on the local `frontier` world. No production migration, release, economy rebalance or planet-wide art pass.
3. Run the baseline below. **First deliverable** is a reproducible five-site test using real site data, a trace of the first failing handoff and a small fix or evidence that it already works. Then implement the first visible receipt at Sailbank. Do not spend the first PR rebuilding the map or starting a second war simulation.
4. For each slice, include tests, reproducible commands and evidence in its PR. Keep unfinished items explicit. Follow repository merge and kind requirements. A test-only simulation does not establish that a Godot player can see or use a feature.

### Existing systems to extend

| Concern | Inspect first | Responsibility |
| --- | --- | --- |
| Physical route | [world](../../../server/data/frontier/world.json), [sites](../../../server/data/frontier/sites), [tour](../../../server/internal/server/tour_test.go), [turns](../../../server/internal/server/turns.go) | Reuse generated terrain, streets, marks, colliders and right-hand traffic. |
| Inventory and routing | [settings](../../../server/data/war.json), [work and stock](../../../server/internal/war/war.go), [dispatch](../../../server/internal/war/roads.go) | Server owns production, consumption, reservations, paths and arrival. |
| Visible convoy and capture | [convoy](../../../server/internal/server/convoy.go), [capture](../../../server/internal/server/capture.go), [war integration](../../../server/internal/server/war.go) | Reuse current jobs, holds, escorts, ownership, persistence and player checks. |
| Player view | [war UI](../../../client/godot/Game/Boot.War.cs), [map](../../../client/godot/Game/FrontierMap.cs), [towns](../../../client/godot/Game/KitTown.cs), [motion](../../../client/godot/Game/KitMoves.cs), [flags](../../../client/godot/Game/KitFlags.cs) | Bind presentation to replicated state. Follow [protocol](../../PROTOCOL.md) and [art pipeline](../../../art/README.md). |

## 2. Route and constraints

| Site | Freight counter E, N | Capture E, N | Next leg and player landmark |
| --- | --- | --- | --- |
| [Moraine](camps/C8-load.webp) | −21.2, −23 | −13.1, 4.5 | East **track** to C2. Start by the ice cases below the dish. |
| [Sailbank](processing/C2-yard.webp) | 36, −37.6 | −54.4, 27.4 | South **road** to C6. Violet bales, drying loft, loom hall, dispatch yard. |
| [Beacon](depots/C6-yard.webp) | −16.4, 54.2 | −6, 54 | East **road** to C10. Amber lights, cold store and covered bays. |
| [Buoy](outposts/C10-bays.webp) | 27.8, −14.4 | 0, 25 | East **road** to X1. Offset gates, bunker and raised keep. Capture height is 4.8 m. |
| [Stillwater](stillwater/README.md) | 55.8, 52.5 | 117.6, 44.2 | Bridge and relay. The opposite approach is Hearth L9. |

Coordinates are local metres from the current site files. Resolve runtime marks and terrain height. Use the site frame for direction. Load points must be reachable from the actual road and must leave through traffic, interaction range, doors and respawn points clear. Never place a second truck on a scenic truck prop.

**The corridor is a demonstration of four jobs.** The live scheduler can send Sailbank supplies straight to Buoy on the C2–C10 track. Low Wharf C3 also connects to Buoy. A through truck can pass a depot without trading there. Only a job ending at a site changes its stock. Show the player the actual destination. Stillwater starts neutral in the world data. The Compact must hold it before receiving a normal Compact delivery there.

Roads and tracks carry freight. Foot trails do not. Capture adjacency follows its own rules. A truck blocking the road can delay traffic while the ownership graph remains connected. Losing Beacon alone need not isolate Buoy. Check the computed cut flag and remaining owned paths before calling a test successful.

## 3. Implementation sequence

### A. Establish a baseline and reproduce the complete loop

- Add a focused Go test beside [war tests](../../../server/internal/war/war_test.go) using the shipped graph. Build an isolated fixture with test-only stock setters, fixed time, known ownership and deterministic risk. Keep the original edges. Exercise loading and arrival, then test scheduler choice separately. Use a fresh world per case and never mutate the tour's shared read-only server.
- In a separate server integration test, start from the real Frontier buildings using the patterns in [warplay tests](../../../server/internal/server/warplay_test.go) and the tour. Assert every leg and service mark exists, then follow a job across the visibility boundary. Keep the existing small wire harness as a protocol regression.
- Record simulation time, job ID, cargo and count, source, destination, route and leg, position, visible entity, hold, owner, cut, stock, event and reason at every transition. Use test logs or development-only instrumentation. Keep credentials and private player data out of evidence.
- **Exit** when the controlled ledger below reconciles, the real-map tour runs and any separate map or client failures have exact locations and repro steps. Preserve failing tests with the fix.

### B. Make raw receipt and production readable

- **Moraine.** Stage a worker bringing a sled from the ice, a clerk checking sealed cases and a driver waiting off the track. Refer to the [camp shift](camps/C8-shift.webp). Hide reserved cases from the available rack once. Player gathering must not award automatic war production twice.
- **Sailbank.** Follow the [measured hall](processing/C2-hall.webp) and [proposed work sequence](processing/C2-floor.webp). Accept raw cases near the drying loft, use S1–S4 for visible stock, try W4–W5 for preparation and W6–W7 for weaving. Show folded canvas leaving dispatch. Local fibre and rinse water are visual cues for the shared raw-to-supply conversion. Keep cloth, barrels and forklifts out of the V bay and door paths.
- Derive visual stock bands from current server counts and capacities. Let the line idle with no raw input or a full supply store. Distinguish waiting for material, waiting for space and a confirmed dispatch. Use pooled props and existing motion where possible. Never grant goods from a looped animation.
- **Exit** when an observer can identify inbound raw, processing and finished stock without a debug panel. Rejoining halfway through loading restores the same available stock and one active batch.

### C. Transfer at Beacon and serve Buoy

- **Beacon.** For this run receive the Sailbank load from the northeast. Use a clear covered staging area and maintain the highway and Kelp footpath. Separate the intake, cold storage and east departure queue. Use [depot references](depots/README.md). Show separate incoming and outgoing job IDs and let through traffic continue.
- **Buoy.** Stage handcarts from the covered dismount to the southeast bunker. Keep the single vehicle bay at local E 35.6, N −11.1 free. Show a clerk and a service crew off the exit lane. [Outpost references](outposts/README.md) describe the stock states. Props do not create a second service or spend supplies.
- **Exit** when one delivery can restore a real loan opportunity, an occupied bay refuses without charge, and a later shortage disables the loan while an eligible connected member may still respawn.

### D. Follow the convoy and close the loop at Stillwater

- Track job identity across the far simulation and the visible truck. Reuse the 700 m transition, right-hand lane, rover 22 m ahead and existing crew. Do not spawn an ambient duplicate. On a local connector the wire distance can pause while the vehicle is moving. Use actual entity motion when visible. Do not interpret a paused distance as an unload.
- Retain the full snapshot and delta behavior of `?war=1`. Consume removals and reconnect snapshots idempotently. Show owned jobs and only other trucks the client may see. A guest or opposing player losing sight of a truck must not retain a hidden destination marker. If the current wire cannot distinguish an event, use generic local activity or document the smallest shared change before implementation.
- At X1 keep the bridge deck, road shoulders and relay approach legible from both sides. Test delivery after capture and a reversal while the truck is moving. Refresh flags, service eligibility and ownership from server state. Keep architecture and sightlines intact.
- **Exit** when four real clients can haul, escort, interrupt, take and resupply the crossing, then respawn there. Repeat without scripted routes and retain the observed job choices.


## 4. Prove the numbers before dressing the route

### Controlled relay

In a new test using `planet(t, seed)`, keep all five sites connected to C0 and Compact-owned, including X1. Recompute connectivity after setup. Leave unrelated goods fixed and record initial accounting counters. Advance only the job under test through the normal loading and driving code, with no external attacks, random losses, unrelated production or dispatch. Use `w.send` for each row with a new ID and 20 cases. Let `w.drive` trigger arrival once. This isolates transport from scheduler choice. Never add a forced route to the live world.

| Checkpoint after completion | C8 raw | C2 raw | C2 supply | C6 supply | C10 supply | X1 supply | Sum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Initial | 20 | 0 | 90 | 190 | 39 | 30 | 369 |
| C8 → C2 raw | 0 | 20 | 90 | 190 | 39 | 30 | 369 |
| C2 works 30 minutes | 0 | 6 | 106 | 190 | 39 | 30 | 371 |
| C2 → C6 supply | 0 | 6 | 86 | 210 | 39 | 30 | 371 |
| C6 → C10 supply | 0 | 6 | 86 | 190 | 59 | 30 | 371 |
| C10 → X1 supply | 0 | 6 | 86 | 190 | 39 | 50 | 371 |

- On each dispatch subtract 20 at origin immediately. Count the job and its visible hold as one load, including the 45 s loading wait. Destination stays unchanged until arrival. Check at departure, midway, on arrival and one step later. Expect one delivery event and no remaining cargo for that ID.
- For the work row only, call `w.work(c2, 1.0/120)` 60 times. The town turns 20 raw into 20 supply, produces 6 raw and consumes 4 supply. Compare with tolerance 1e−7. The six columns plus in-flight cases must equal opening stock plus production less consumption and losses. Conversion preserves case count. Do not infer provenance once cases mix.
- Fork before the final arrival. Fill X1 to five below capacity with a separately logged deposit. Expect five accepted and 15 charged to `Sums.Lost`. In another fork give X1 to the League before arrival. Separate capture stock changes from the 20 lost cases. No delivery credit or second payout on the next step.

### Real dispatch and unattended simulation

Exercise `w.dispatch` separately for each leg. Set other sites' inventories so only the intended sender and receiver qualify, preserving the route graph. Check the chosen path against legal shortest travel distance. Test a source exactly at half, a load that would breach the quarter reserve, inbound cases already covering the shortage and a full receiving store. Supply has priority over raw, with outposts and crossings first among shortages. Check a camp with 19 then 20 raw and a town with insufficient space after reservations.

Reset to ordinary starting ownership and stock. Run an hour with a fixed seed and no players, then repeat for 24 hours using the existing `TestDays` pattern. Record all three factions' stock, sinks, losses, queues and successful jobs by edge. Expect at most one dispatch per faction per minute, at most six freight trucks each, and the C301/C307 accounting and survival results. Log bypasses and explain any idle leg from eligibility and demand. Do not require four consecutive jobs on this route in free play.

## 5. Reproduce the build

Run from the repository root in a POSIX shell with the repository Go toolchain, Node, .NET and Godot .NET installed. Save baseline results before edits and rerun after each relevant slice. These are existing entry points. Add the new tests to the package runs and check verbose output for actual executed test names.

```sh
git rev-parse HEAD
(cd server && go test ./internal/war -count=1 -v)
(cd server && go test ./internal/server -run 'Test(Convoy|TakeAndUse|FreightAndRestart|BackInOnesOwnCapital|JoinsInOnesOwnCapital|WarTick)' -count=1 -v)
(cd server && SA_TOUR=C8,C2,C6,C10,X1 go test ./internal/server -run '^TestTour' -count=1 -v -timeout 20m)
node test/t69-frontier-ground.mjs
node test/t70-factions.mjs
node test/t72-frontier-war.mjs
dotnet build client/godot/SpaceAdventure.csproj
```

The tour filter includes neighboring roads. Save results for the four named legs in both directions, the bypass and each counter, capture point and bay. Run the full tour with `SA_TOUR=1` after shared movement changes. The default smoke tour misses this corridor. T72 uses a reduced world without buildings. Check the real buildings separately. Use a disposable database for every destructive test. Run the repository client self-test and `npm --prefix art test` when touching those systems.

For a local session, reserve the port and launch a separate server with fresh SQLite data. Keep the same directory for restart tests. Start another directory for a clean reset.

```sh
dbdir=$(mktemp -d)
(cd server && SA_WORLD=frontier SA_GUESTS=1 SA_ORBITAL_TRAINING=0 \
  DATABASE_URL="sqlite://$dbdir/corridor.db" go run ./cmd/server -listen 127.0.0.1:18500 -metrics '')
```

Use four independent client profiles and identities with `-serverUrl ws://127.0.0.1:18500/ws`. Verify four distinct characters in the same world before recording. Use [the runner](../../../test/playtest/run.sh) and [client automation](../../../client/godot/Game/Boot.Playtest.cs) as references for new corridor scripts. Check their world and authentication defaults before use. Synchronize with signal/await barriers at departure, roadblock and capture. Save each client's view separately. Keep fixture controls in tests, off public servers. Follow the repository's kind and harness checks for server PRs and repeat persistence tests on disposable PostgreSQL before changing storage.

## 6. Playtest script

### Pass 1 — Walk and drive the route

Start at Moraine with a new tester who has only the goal “Get supplies to Stillwater.” Have them point out the counter, identify cargo, find the outbound road and explain the next stop. Repeat at each site. Record first wrong turn, time spent searching, travel time, stops, clipping and accidental capture-zone entry. Drive both directions, once in daylight and once in low light. Meet an oncoming truck at the narrowest approach. Check wheel contact, slope, turn clearance, bridge rails, water and camera occlusion. Time moving sections against route metres at 10 m/s for the NPC truck. Separate loading, turns and combat pauses.

Pass when the tester can finish without teleporting or developer directions, explain why Beacon can be skipped and identify whether Buoy needs help. Fix a misleading landmark or sign before adding another overlay. Retest failed wayfinding with a fresh player.

### Pass 2 — Four clients at the crossing (C300, C302, C304–C306, C308)

1. **Prepare.** A hauls and B escorts for the Compact. C raids and D captures for the League. Join at the C0 and L0 recruiters. Reconnect and confirm membership. Verify C10 and L9 ownership and non-empty supply for each approach. Start with neutral X1. Record the clock and stocks on all clients.
2. **Trade.** At C8 within 5 m, A asks for a quote with quantity 0, buys one 25 kg raw case with +1 and sells at C2 with −1. Compare server receipts, stock, credits and bag or vehicle hold. Repeat for supply on each remaining leg once the destination is friendly and has room. Acquire finished goods separately. Test insufficient funds, full hold, wrong vehicle, enemy counter and out-of-range requests. Rejections must leave balances unchanged.
3. **Secure delivery.** B clears neutral defenders and occupies the relay within 12 m while C and D wait outside. Expect about 60 s for a lone eligible player at normal speed. Verify the new flag, ownership, garrison and Compact service. Complete a friendly delivery and respawn there before the reversal.
4. **Observe an NPC run.** B follows a real job while A approaches and leaves its 700 m visibility boundary. Also move all observers away and return. Compare with an unwatched run using the same seed and clear road. Require at most 2 m discontinuity, unchanged load and one truck. Check a separate unaffiliated observer for stale markers after losing sight.
5. **Interrupt.** Block both lanes with vehicles, then clear one. Test enemy approach within 80 m and incoming fire separately. Confirm crew dismount, combat and resumption after 20 calm seconds with surviving crew and a free lane. Repeat with all crew defeated. Have C and D race for the same case, reconnect and try again. One transfer only. Reconcile partial loot and remaining cargo. No abstract random loss during observed combat.
6. **Reverse.** Contest the relay with both factions inside, then leave it empty of players and guards. Verify hold then half-speed return. Clear the defenders and time C and D together through neutralization and claim. Expect about 40 s per phase at ×1.5 with normal stock. Verify half the store retained at takeover, rewards only for eligible participants, old services refused and new garrison delayed while an enemy remains within 60 m. Repeat with an inbound Compact job. Confirm loss, flag change and League respawn after resupply. Swap roles and repeat. Separately test no eligible adjacent holding and an immune capital.

### Pass 3 — Cut and recovery (C303)

Use a fresh deterministic server fixture. Start Buoy at 21/80 with no jobs in flight. Remove Beacon from Compact control and show the remaining connection via Sailbank. Then isolate C10 by denying friendly transit through C2, C3, C6 and X1 while retaining C10 itself. Verify the computed cut flag. Use fixture ownership changes for this test, without expanding normal NPC capture targets.

- With no other spending, consumption at 10 per hour gives 19 after 12 minutes and zero after 126 minutes total. Check supplied, short and out, full/half/quarter garrison targets and doubled capture speed at zero. A cut blocks respawning even with stock. A cut alone does not bar a loan. Test purchases on separate copies so the clock stays valid.
- Reconnect C6 to C0 and C10. Connectivity returns immediately. Stock stays empty until an actual delivery. Arrange a qualifying Beacon load and verify 20 received at Buoy with background consumption paused for the boundary check.
- At 20, a nearby eligible owner with no loan and a free bay draws once, leaving 10. Check the occupied bay with a second eligible player on a supplied copy and the one-loan limit with a free bay. Neither refusal costs stock. At 10 a new draw fails but a connected dead member can respawn, leaving 9. Check both service screens after reconnect.

### Pass 4 — Restart and load

Kill and restart the disposable server after a purchase, during loading, during visible transit, halfway through capture and immediately after receipt. Use a fresh copy per case. Compare durable owner, bar, job, case custody, standing, credits and stock against uninterrupted controls, allowing only documented catch-up time and consumption. Test downtime below and above the one-hour catch-up limit. Verify no replayed transfer, duplicate vehicle or stale HUD. Repeat reconnects without killing the server to isolate client errors.

For C309 run 18 trucks and 40 players with war enabled. Include a busy bridge and a spread-out control. Record hardware, build, duration, tick samples, p50/p95/p99 and maximum against the under-5-ms tick requirement. Separately record client frame times, stalls and visible object counts at each yard. Repeat with decorative movement disabled to isolate regressions.

## 7. Evidence and decision

Attach a row per run to the PR. Link the ledger, redacted server trace and synchronized clips of each handoff, raid, capture and recovery. Include exact failing coordinates and the smallest repeatable sequence for each defect.

| Commit / build / seed | Test / roles / database | Expected vs observed | Time / job IDs | Evidence | Pass, fail or blocked | Owner / issue |
| --- | --- | --- | --- | --- | --- | --- |
| Fill per run | | | | | | |

Stop expansion on lost or duplicated cargo, incorrect ownership or services, blocked access, a reproducible visibility jump, a failed restart or a missed tick budget. Keep unrun human sessions marked pending. Approve reuse on another corridor only after the automated checks, four-player reversal, recovery and unaided navigation all pass. Report the first remaining blocker and next smallest change to the project owner.
