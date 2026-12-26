# Claude Opus — League supply corridor to Spindle

Start with the [master implementation and faction balance plan](SUPPLY-WAR-MASTER-OPUS.md) for shared tests, simultaneous play on all three fronts and world-wide comparisons.

**Cuttings L8 → Cinder Cut L2 → Anvil L6 → Sinter L10 → Spindle Y1**

Build one playable route on the 5 km Frontier. The driver must be able to deliver on the rim while the escort fights for control in the wash. Prove those two elevations stay distinct across the longitude seam. Start with the first unverified milestone. End each slice with a reproducible test and evidence from the actual build.

## 1. Establish the baseline

Read [repository rules](../../../AGENTS.md), [module ownership](../../../.omp/AGENTS.md), [roadmap](../../ROADMAP.md), [handoff](../../HANDOFF.md), [Frontier](../../FRONTIER.md), [war rules and C300–C309](../../FRONTIER-WAR.md) and [visual direction](../ART_BIBLE.md). Check current ownership around #128 and #547. Record the starting main commit and coordinate shared changes before taking an issue. Use one branch and PR per independent task. Keep test fixtures local.

Reuse the [Stillwater plan](STILLWATER-CORRIDOR-OPUS.md) for common client setup and regression coverage. Parameterize existing corridor tests by faction and site IDs if available. Preserve the original Compact case. These tests extend C308 to a second front and leave the required Stillwater run in place. Use [world data](../../../server/data/frontier/world.json), [site exports](../../../server/data/frontier/sites) and [live rates](../../../server/data/war.json) as the authority. Reconcile any changes since this brief before updating expectations.

### Route survey

Local coordinates are east, north, height in metres. Read runtime world positions from the full war snapshot. Height here is relative to the site datum. Click each site for its art reference.

| Site | Counter | Capture | Next connection |
| --- | --- | --- | --- |
| [Cuttings L8](camps/L8-load.webp) | 34.9, 14.6, 0 | 7.8, −11.6, 0 | Track to L2 |
| [Cinder Cut L2](processing/L2-floor.webp) | 97.2, −61, 0 | 18, 30.6, 0 | Road to L6 |
| [Anvil L6](depots/L6-yard.webp) | −12, 39.8, 0 | 5, 37, 0 | Road to L10 |
| [Sinter L10](outposts/L10-bays.webp) | −55.2, 22, 0 | 35.6, 35, 0 | Road to Y1 |
| [Spindle Y1](crossings/Y1-plan.webp) | −160.68, −15.4, 32.08 | −48.4, −45.9, 0.08 | Road to Pollen A9 |

**First PR.** Read the [Spindle generator](../../../art/tools/sites/Y1.mjs). Add a real-map test for the 32 m vertical separation between the west freight house and the canvas capture hall below. Probe both marks, the deck directly above the hall and the wash beneath the counter. Only the correct three-dimensional position should allow each action. Test L10 → Y1 → A9 in both directions on the tour even though enemy ownership prevents normal through dispatch. At longitude ±180°, log world-space segment lengths, map projection and camera heading. Require continuous movement, no line across the entire map and no duplicated icon. Use the planet's existing coordinate helpers.

The Y1–Y2 trail is a foot approach. Check both stair landings and the eastern wall track down to the salvage camp. Keep its defenders from contesting the deck by vertical projection. Keep 12 m clear on the highway. Consult the [approach](crossings/Y1-approach.webp) and [pedestrian view](crossings/Y1-flank.webp). Pass when a loaded truck meets opposing traffic, a pedestrian reaches both services without jumping or teleporting, and a respawn is safe from traffic.

## 2. Implement visible handoffs

1. **Cuttings.** Show silica grading beside the saw and banded cases below the southeast canopy. Preserve the walk behind the slabs. Stop the cart for passing trucks and load from the north side of the east stand. Use the [camp shift](camps/L8-shift.webp). At 19 raw the automatic load waits. At 20 it may leave if the town has room and dispatch permits.
2. **Cinder Cut.** Follow the crusher into the sorting hall. Use W0–W2 for screen checks and W4 for the bag scale. Move aggregate sacks toward the western stand. Keep the two walks beneath the belt clear. Compare the [hall](processing/L2-hall.webp) with the [work sequence](processing/L2-line.webp). Test idle, empty input, busy and full output states. The props represent shared raw and supply cases. Only server work converts them.
3. **Anvil.** Keep the west lift stand free, stage small kits in the engine shed and call the next Sinter truck to the east scale. Route repairs around the southwest loop. Check that Red Trestle traffic can pass the intake. Separate the [receiving shift](depots/L6-shift.webp) from dispatch. Show distinct job IDs in diagnostic logs. A passing truck makes no deposit.
4. **Sinter.** Stop by the cabin on the west approach. Wait for a gap before taking the cart to the outer store. Carry filters into the service hall and preserve both trench exits beneath the stack. Follow the [issue views](outposts/L10-issue.webp). Test a real vehicle draw and leave the exit free for a returning convoy.
5. **Spindle.** Trace the [depot road](routes/sheets/L6-L10.webp) and [final approach](routes/sheets/L10-Y1.webp). Start neutral. Establish friendly ownership before scheduling a delivery. Make downward signs visible from both rims. A player finishing a sale must be able to find the west stair without driving into the wash.

Use [KitTown](../../../client/godot/Game/KitTown.cs), [KitMoves](../../../client/godot/Game/KitMoves.cs), [war UI](../../../client/godot/Game/Boot.War.cs) and [map](../../../client/godot/Game/FrontierMap.cs). Pool moving props, tie stock bands to authoritative counts and stop animation when blocked. Rebuild on the full snapshot, apply deltas and remove stale jobs on loss of visibility. Check guests and opponents for leaked routing information. Preserve [wire semantics](../../PROTOCOL.md). Verify each site in Godot before moving on. A tester should recognize the cargo state and next destination without developer overlays.

## 3. Prove transport and dispatch separately

Add table-driven cases beside [war tests](../../../server/internal/war/war_test.go) using `planet(t, seed)`, [work](../../../server/internal/war/war.go) and [roads](../../../server/internal/war/roads.go). Give the five sites to the League, maintain a connection to Red Trestle L0 and recompute connectivity. Use fresh test state. Freeze unrelated work, dispatch, attacks and random losses. Drive four separate 20-case jobs through `w.send` and `w.drive` until normal arrival. Never force a live route.

| Completed step | L8 raw | L2 raw | L2 supply | L6 supply | L10 supply | Y1 supply | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Opening | 20 | 0 | 90 | 190 | 39 | 30 | 369 |
| L8 → L2 | 0 | 20 | 90 | 190 | 39 | 30 | 369 |
| Town works 30 min | 0 | 6 | 106 | 190 | 39 | 30 | 371 |
| L2 → L6 | 0 | 6 | 86 | 210 | 39 | 30 | 371 |
| L6 → L10 | 0 | 6 | 86 | 190 | 59 | 30 | 371 |
| L10 → Y1 | 0 | 6 | 86 | 190 | 39 | 50 | 371 |

Advance only the town with 60 calls to `w.work(index, 1.0/120)` for the work row. Conversion moves 20 between columns. Production adds six raw and consumption removes four supplies. Compare within 1e−7. At dispatch debit the origin once. During the 45 s loading wait and each driving step count the job and manifested hold once together. At arrival expect one credit and one event, then step again to catch repeats. Fork the final leg with five free slots and expect 15 lost to overflow. In a separate run change ownership in flight and verify all 20 lost on hostile arrival, accounting separately for capture.

**Live choice.** Test `w.dispatch` with one eligible pair per fixture, then release all restrictions. Include incoming reservations, a receiver already half full, a sender exactly half full, protected quarter reserves and a competing frontline shortage. Expect a connected friendly shortest route and priority for low outposts and crossings. Cap freight at six active trucks per faction and one new dispatch per minute. Record actual paths and reasons for idle jobs. The L2–L10 track bypasses L6. Scoria L7 → Tongs L3 also feeds Anvil, and L3 has a track to L10. L8–L6 is a freight track, while L8–L5 is pedestrian only. Verify that the depot cannot process a raw load as a town. The Y1 trail to Dust Bowl Y2 can support capture adjacency but carries no freight. A bypass is valid. Check one unattended hour of mass balance and a 24-hour `TestDays` run for all factions under C301 and C307.

## 4. Build and run locally

Run from the repository root in a POSIX shell. Use the repository Go, .NET, Godot .NET and Node versions. Save verbose output and check that tests actually ran. Add proposed cases in the packages below. The building tour and wire harness cover different failures.

```sh
git rev-parse HEAD
(cd server && go test ./internal/war -count=1 -v)
(cd server && go test ./internal/server -run 'Test(Convoy|TakeAndUse|FreightAndRestart|WarTick|Spindle)' -count=1 -v)
(cd server && SA_TOUR=L8,L2,L6,L10,Y1,A9,Y2 go test ./internal/server -run '^TestTour' -count=1 -v -timeout 20m)
node test/t69-frontier-ground.mjs
node test/t70-factions.mjs
node test/t72-frontier-war.mjs
dotnet build client/godot/SpaceAdventure.csproj
```

Use [tour](../../../server/internal/server/tour_test.go) and [integration tests](../../../server/internal/server/warplay_test.go) as patterns. Never mutate the tour's shared world. T72 alone cannot prove building access. Run the full tour with `SA_TOUR=1` for shared routing changes, the client self-test for client edits and `npm --prefix art test` for generated art. Follow kind and harness requirements before a server PR.

```sh
dbdir=$(mktemp -d)
(cd server && SA_WORLD=frontier SA_GUESTS=1 SA_ORBITAL_TRAINING=0 \
  DATABASE_URL="sqlite://$dbdir/Y1.db" go run ./cmd/server -listen 127.0.0.1:18501 -metrics '')
```

Connect four independent profiles using `-serverUrl ws://127.0.0.1:18501/ws`. Check distinct identities. Reuse the directory for restarts and a fresh one for resets. See [runner](../../../test/playtest/run.sh) and [playtest client](../../../client/godot/Game/Boot.Playtest.cs) for scripting. Synchronize departure, raid and capture with signal/await. Retain a separate unaided human run.

## 5. Four-player playtest

1. **Set roles.** Driver and escort join the League at Red Trestle L0. Raider and capturer join the Assembly at Rainwell A0. Reconnect and verify membership. Keep L10 and Pollen A9 friendly to their respective teams and above zero supply. Confirm neutral Y1. Review [capture rules](../../../server/internal/server/capture.go) and [convoy behavior](../../../server/internal/server/convoy.go).
2. **Haul.** At L8 within 5 m ask for a quote with quantity 0, buy one 25 kg raw case with +1 and sell at L2 with −1. Record credits, stock and actual bag or truck custody. Buy finished supplies separately and repeat each friendly transfer through L10. Test full hold, insufficient credits, wrong vehicle and outside range. Each refusal leaves balances unchanged.
3. **Take the crossing.** Clear neutral defenders. Time one eligible escort within 12 m of capture for about 60 s at normal speed. Check flag, garrison and server owner. Complete the final friendly sale and respawn. Have the driver stay at the west counter while the escort stands in the canvas hall. Confirm only the escort counts. Approach again from Pollen and check the east descent.
4. **Escort and raid.** Follow a real NPC job. Move everyone outside 700 m, return and compare with an unwatched clean run. Allow at most 2 m discontinuity, one visible truck, unchanged cargo and the rover approximately 22 m ahead on a clear straight. Check 10 m/s on open sections separately from turns and waiting. Block both lanes, clear one and observe recovery. Test enemy proximity within 80 m and gunfire separately. Surviving crews should resume after 20 calm seconds with a clear lane. Repeat after defeating the crew. Race two looters for one case and reconnect. Require one successful transfer and no random loss during witnessed combat.
5. **Reverse control.** Hold both factions in the circle, then empty it including guards. Check frozen progress then half-speed return. With defenders gone, time two attackers at normal stock through neutralization and claim, about 40 seconds each phase. Verify half-stock retention, eligibility for rewards, no new garrison while enemies remain within 60 m and refusal of former-owner services. Deliver from Pollen A9, respawn for the Assembly, then swap roles. Repeat during an inbound League job. Check loss against the ledger. Test denial without adjacency and capital immunity separately.
6. **Find the route unaided.** Give a fresh player only the goal “Get supplies from Cuttings to Spindle.” Record wrong turns, search and moving time, first exposure to enemy fire and visibility of the service and flag from both approaches. Repeat at dusk with a loaded truck. Compare stair and east trail exposure and check that one position cannot cover every exit. Pass when they can identify the next stop, explain a bypass and finish without debug guidance. Compare both teams' approaches with Stillwater before proposing balance changes.

## 6. Cut, recover and verify durability

- Start Sinter at 21/80 without inbound jobs. Remove L6 from friendly control. Prove a surviving path through L3 → L7 → L4 → L5 → L0. Then deny friendly transit through L2, L3, L6 and Y1 while retaining L10. Assert the cut flag. Use test-only ownership edits. A physical roadblock alone changes traffic, not ownership.
- At 10 supply per hour with no spending expect 19 after 12 minutes and zero after 126 minutes total. Check full, half and quarter garrison targets, doubled capture speed at zero and respawn denied throughout the cut. A stocked cut alone does not prevent a loan.
- Restore L6 via Red Trestle L0. Verify the connection returns while stock stays empty. Pause consumption for a precise boundary test. Dispatch a real 20-case delivery and verify service returns on receipt. An eligible nearby member with a free bay and no existing loan spends 10 on a vehicle. At 10 remaining a fresh draw fails and a connected member can respawn for one, leaving nine. On separate supplied copies test occupied bays and duplicate loans without charge.
- Restart disposable SQLite after purchase, during loading, in transit, halfway through capture and after receipt. Compare with uninterrupted controls including downtime below and above the one-hour catch-up cap. Repeat reconnects independently and use disposable PostgreSQL for persistence changes. Verify job identity, stock, ownership, bar, credits, standing and no replayed effects.
- Measure C309 with 18 trucks and 40 players concentrated at Spindle and spread along the roads. Report hardware, build, duration, tick p50/p95/p99 and maximum against the under-5-ms requirement. Record client frame times separately with decorative movement on and off.

## 7. Evidence and exit

For each run attach commit, seed, database, roles, exact command, expected and actual result, elapsed time, pass/fail/pending and issue owner. Trace simulation time, job ID, cargo, route, world position, hold, owner, stock, cut and event reason at each transition. Include redacted synchronized clips and coordinates for failures. Never include tokens.

Hold expansion for inventory drift, inaccessible services, incorrect ownership, duplicate trucks, visibility jumps over 2 m, restart errors or missed tick budget. Keep unscheduled human tests pending. Sign off only after the automated ledger, natural dispatch, four-player reversal, recovery and unaided navigation pass. Report the next smallest unresolved task.
