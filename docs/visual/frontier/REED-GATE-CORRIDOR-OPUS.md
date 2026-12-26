# Claude Opus — Assembly supply corridor to Reed Gate

Start with the [master implementation and faction balance plan](SUPPLY-WAR-MASTER-OPUS.md) for shared tests, simultaneous play on all three fronts and world-wide comparisons.

**Lichen A8 → High Weir A2 → Spore A6 → Seed A10 → Reed Gate Z1**

Build one playable route on the 5 km Frontier. A driver should find the freight platform from the raised road while a defender can reach the relay from the reed walk. Prove that the two routes work even when the other is blocked. Start with the first unverified milestone. End each slice with a reproducible test and evidence from the actual build.

## 1. Establish the baseline

Read [repository rules](../../../AGENTS.md), [module ownership](../../../.omp/AGENTS.md), [roadmap](../../ROADMAP.md), [handoff](../../HANDOFF.md), [Frontier](../../FRONTIER.md), [war rules and C300–C309](../../FRONTIER-WAR.md) and [visual direction](../ART_BIBLE.md). Check current ownership around #128 and #547. Record the starting main commit and coordinate shared changes before taking an issue. Use one branch and PR per independent task. Keep test fixtures local.

Reuse the [Stillwater plan](STILLWATER-CORRIDOR-OPUS.md) for common client setup and regression coverage. Parameterize existing corridor tests by faction and site IDs if available. Preserve the original Compact case. These tests extend C308 to a second front and leave the required Stillwater run in place. Use [world data](../../../server/data/frontier/world.json), [site exports](../../../server/data/frontier/sites) and [live rates](../../../server/data/war.json) as the authority. Reconcile any changes since this brief before updating expectations.

### Route survey

Local coordinates are east, north, height in metres. Read runtime world positions from the full war snapshot. Height here is relative to the site datum. Click each site for its art reference.

| Site | Counter | Capture | Next connection |
| --- | --- | --- | --- |
| [Lichen A8](camps/A8-load.webp) | 3.3, 7, −0.4 | −15, 15.6, −0.32 | Track to A2 |
| [High Weir A2](processing/A2-floor.webp) | −56, 40.5, 0 | −17.2, 13.6, 0.08 | Road to A6 |
| [Spore A6](depots/A6-yard.webp) | 52, −7.9, 0 | 70.6, −27, 0.08 | Road to A10 |
| [Seed A10](outposts/A10-bays.webp) | 13.6, −12.1, 0 | −6.9, −25.2, 0.08 | Road to Z1 |
| [Reed Gate Z1](crossings/Z1-plan.webp) | Resolve at runtime | Resolve at runtime | Road to Breakers C9 |

**First PR.** Check for a Z1 export and generator on current main. At revision 3e4591b1 the strategic node exists without a dedicated Z1 site JSON. [Counter resolution](../../../server/internal/server/war.go) and [capture resolution](../../../server/internal/server/capture.go) can both fall back to the road meeting point. Log the actual mark source and walk both interactions. A tour passing at that fallback establishes connectivity only. If still missing, coordinate site ownership, add the smallest traversable blockout through the existing [crossing tools](../../../art/tools/sites/crossing.mjs), regenerate the site and test explicit counter and capture marks. If already built, test the shipped layout and report differences. Keep the ledger tests moving independently.

Use the [layout](crossings/layouts.json) as a design reference. In waterline coordinates the causeway runs from E −145 to +145 at +7 m. Put freight access off the north side near the hall at (6, 30) and test the relay near (37, 68). These are pad centres, not authorized interaction coordinates. Place marks on walkable floors after converting the datum. Keep the north service loop clear from E −66 to +66. The +2 m southern walk rejoins both banks. The northern boardwalk leads to Z0 on foot. Keep 12 m clear on the highway. Consult the [approach](crossings/Z1-approach.webp) and [pedestrian view](crossings/Z1-flank.webp). Pass when a loaded truck meets opposing traffic, a pedestrian reaches both services without jumping or teleporting, and a respawn is safe from traffic.

## 2. Implement visible handoffs

1. **Lichen.** Show survey crews sorting crystal by the ring aerial and packing divided cases inside the hut. Move sealed cases to the southern cart. Preserve the sightline from Fern Step, the Rainwell trail and the Calyx junction below the granite. Use the [camp shift](camps/A8-shift.webp). At 19 raw the automatic load waits. At 20 it may leave if the town has room and dispatch permits.
2. **High Weir.** Bring instrument blanks from intake, fit and calibrate at W1 and W2, then sign off at W3. Carry water gauge kits to dispatch south of the court. Walk the spillway and bridge during loading. Compare the [hall](processing/A2-hall.webp) with the [work sequence](processing/A2-line.webp). Test idle, empty input, busy and full output states. The props represent shared raw and supply cases. Only server work converts them.
3. **Spore.** Use the north loop behind the crane. Hide picked loads while preserving rack frames and collision. Stage outgoing picks under the awning. Keep the High Weir approach open when a second truck queues. Separate the [receiving shift](depots/A6-shift.webp) from dispatch. Show distinct job IDs in diagnostic logs. A passing truck makes no deposit.
4. **Seed.** Receive under the west petals. Use the dry store near the vault and issue waterproof kits by the desk. Move modules by cart, leaving both vault entrances and the reed walk clear. Follow the [issue views](outposts/A10-issue.webp). Test a real vehicle draw and leave the exit free for a returning convoy.
5. **Reed Gate.** Trace the [depot road](routes/sheets/A6-A10.webp) and [final approach](routes/sheets/A10-Z1.webp). Start neutral. Establish friendly ownership before scheduling a delivery. Guide trucks past the crane and pedestrians behind the shed. Light the steps down to the reeds without silhouetting every defender against the water.

Use [KitTown](../../../client/godot/Game/KitTown.cs), [KitMoves](../../../client/godot/Game/KitMoves.cs), [war UI](../../../client/godot/Game/Boot.War.cs) and [map](../../../client/godot/Game/FrontierMap.cs). Pool moving props, tie stock bands to authoritative counts and stop animation when blocked. Rebuild on the full snapshot, apply deltas and remove stale jobs on loss of visibility. Check guests and opponents for leaked routing information. Preserve [wire semantics](../../PROTOCOL.md). Verify each site in Godot before moving on. A tester should recognize the cargo state and next destination without developer overlays.

## 3. Prove transport and dispatch separately

Add table-driven cases beside [war tests](../../../server/internal/war/war_test.go) using `planet(t, seed)`, [work](../../../server/internal/war/war.go) and [roads](../../../server/internal/war/roads.go). Give the five sites to the Assembly, maintain a connection to Rainwell A0 and recompute connectivity. Use fresh test state. Freeze unrelated work, dispatch, attacks and random losses. Drive four separate 20-case jobs through `w.send` and `w.drive` until normal arrival. Never force a live route.

| Completed step | A8 raw | A2 raw | A2 supply | A6 supply | A10 supply | Z1 supply | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Opening | 20 | 0 | 90 | 190 | 39 | 30 | 369 |
| A8 → A2 | 0 | 20 | 90 | 190 | 39 | 30 | 369 |
| Town works 30 min | 0 | 6 | 106 | 190 | 39 | 30 | 371 |
| A2 → A6 | 0 | 6 | 86 | 210 | 39 | 30 | 371 |
| A6 → A10 | 0 | 6 | 86 | 190 | 59 | 30 | 371 |
| A10 → Z1 | 0 | 6 | 86 | 190 | 39 | 50 | 371 |

Advance only the town with 60 calls to `w.work(index, 1.0/120)` for the work row. Conversion moves 20 between columns. Production adds six raw and consumption removes four supplies. Compare within 1e−7. At dispatch debit the origin once. During the 45 s loading wait and each driving step count the job and manifested hold once together. At arrival expect one credit and one event, then step again to catch repeats. Fork the final leg with five free slots and expect 15 lost to overflow. In a separate run change ownership in flight and verify all 20 lost on hostile arrival, accounting separately for capture.

**Live choice.** Test `w.dispatch` with one eligible pair per fixture, then release all restrictions. Include incoming reservations, a receiver already half full, a sender exactly half full, protected quarter reserves and a competing frontline shortage. Expect a connected friendly shortest route and priority for low outposts and crossings. Cap freight at six active trucks per faction and one new dispatch per minute. Record actual paths and reasons for idle jobs. The A2–A10 track bypasses A6. Moss A7 → Silt Yard A3 also feeds Spore, and A3 has a track to A10. A8–A5 is a freight track, while A8–A0 is pedestrian only. Check competing demand from Fern Step A1 before interpreting an empty High Weir queue. The Z1 trail to Fir Saddle Z0 can support capture adjacency but carries no freight. A bypass is valid. Check one unattended hour of mass balance and a 24-hour `TestDays` run for all factions under C301 and C307.

## 4. Build and run locally

Run from the repository root in a POSIX shell. Use the repository Go, .NET, Godot .NET and Node versions. Save verbose output and check that tests actually ran. Add proposed cases in the packages below. The building tour and wire harness cover different failures.

```sh
git rev-parse HEAD
(cd server && go test ./internal/war -count=1 -v)
(cd server && go test ./internal/server -run 'Test(Convoy|TakeAndUse|FreightAndRestart|WarTick|ReedGate)' -count=1 -v)
(cd server && SA_TOUR=A8,A2,A6,A10,Z1,C9,Z0 go test ./internal/server -run '^TestTour' -count=1 -v -timeout 20m)
node test/t69-frontier-ground.mjs
node test/t70-factions.mjs
node test/t72-frontier-war.mjs
dotnet build client/godot/SpaceAdventure.csproj
```

Use [tour](../../../server/internal/server/tour_test.go) and [integration tests](../../../server/internal/server/warplay_test.go) as patterns. Never mutate the tour's shared world. T72 alone cannot prove building access. Run the full tour with `SA_TOUR=1` for shared routing changes, the client self-test for client edits and `npm --prefix art test` for generated art. Follow kind and harness requirements before a server PR.

```sh
dbdir=$(mktemp -d)
(cd server && SA_WORLD=frontier SA_GUESTS=1 SA_ORBITAL_TRAINING=0 \
  DATABASE_URL="sqlite://$dbdir/Z1.db" go run ./cmd/server -listen 127.0.0.1:18502 -metrics '')
```

Connect four independent profiles using `-serverUrl ws://127.0.0.1:18502/ws`. Check distinct identities. Reuse the directory for restarts and a fresh one for resets. See [runner](../../../test/playtest/run.sh) and [playtest client](../../../client/godot/Game/Boot.Playtest.cs) for scripting. Synchronize departure, raid and capture with signal/await. Retain a separate unaided human run.

## 5. Four-player playtest

1. **Set roles.** Driver and escort join the Assembly at Rainwell A0. Raider and capturer join the Compact at Haven Lock C0. Reconnect and verify membership. Keep A10 and Breakers C9 friendly to their respective teams and above zero supply. Confirm neutral Z1. Review [capture rules](../../../server/internal/server/capture.go) and [convoy behavior](../../../server/internal/server/convoy.go).
2. **Haul.** At A8 within 5 m ask for a quote with quantity 0, buy one 25 kg raw case with +1 and sell at A2 with −1. Record credits, stock and actual bag or truck custody. Buy finished supplies separately and repeat each friendly transfer through A10. Test full hold, insufficient credits, wrong vehicle and outside range. Each refusal leaves balances unchanged.
3. **Take the crossing.** Clear neutral defenders. Time one eligible escort within 12 m of capture for about 60 s at normal speed. Check flag, garrison and server owner. Complete the final friendly sale and respawn. Have the escort walk the north connection from Fir Saddle and the driver use the southern return walk on foot. Check water collision, exit steps and the freight loop with a truck stopped beside the crane.
4. **Escort and raid.** Follow a real NPC job. Move everyone outside 700 m, return and compare with an unwatched clean run. Allow at most 2 m discontinuity, one visible truck, unchanged cargo and the rover approximately 22 m ahead on a clear straight. Check 10 m/s on open sections separately from turns and waiting. Block both lanes, clear one and observe recovery. Test enemy proximity within 80 m and gunfire separately. Surviving crews should resume after 20 calm seconds with a clear lane. Repeat after defeating the crew. Race two looters for one case and reconnect. Require one successful transfer and no random loss during witnessed combat.
5. **Reverse control.** Hold both factions in the circle, then empty it including guards. Check frozen progress then half-speed return. With defenders gone, time two attackers at normal stock through neutralization and claim, about 40 seconds each phase. Verify half-stock retention, eligibility for rewards, no new garrison while enemies remain within 60 m and refusal of former-owner services. Deliver from Breakers C9, respawn for the Compact, then swap roles. Repeat during an inbound Assembly job. Check loss against the ledger. Test denial without adjacency and capital immunity separately.
6. **Find the route unaided.** Give a fresh player only the goal “Get supplies from Lichen to Reed Gate.” Record wrong turns, search and moving time, first exposure to enemy fire and visibility of the service and flag from both approaches. Repeat at dusk with a loaded truck. Compare the two boardwalk approaches and check that fog and reflections leave the wet edge readable. Pass when they can identify the next stop, explain a bypass and finish without debug guidance. Compare both teams' approaches with Stillwater before proposing balance changes.

## 6. Cut, recover and verify durability

- Start Seed at 21/80 without inbound jobs. Remove A6 from friendly control. Prove a surviving path through A2 → A8 → A5 → A0. Then deny friendly transit through A2, A3, A6 and Z1 while retaining A10. Assert the cut flag. Use test-only ownership edits. A physical roadblock alone changes traffic, not ownership.
- At 10 supply per hour with no spending expect 19 after 12 minutes and zero after 126 minutes total. Check full, half and quarter garrison targets, doubled capture speed at zero and respawn denied throughout the cut. A stocked cut alone does not prevent a loan.
- Restore A6 via Rainwell A0. Verify the connection returns while stock stays empty. Pause consumption for a precise boundary test. Dispatch a real 20-case delivery and verify service returns on receipt. An eligible nearby member with a free bay and no existing loan spends 10 on a vehicle. At 10 remaining a fresh draw fails and a connected member can respawn for one, leaving nine. On separate supplied copies test occupied bays and duplicate loans without charge.
- Restart disposable SQLite after purchase, during loading, in transit, halfway through capture and after receipt. Compare with uninterrupted controls including downtime below and above the one-hour catch-up cap. Repeat reconnects independently and use disposable PostgreSQL for persistence changes. Verify job identity, stock, ownership, bar, credits, standing and no replayed effects.
- Measure C309 with 18 trucks and 40 players concentrated at Reed Gate and spread along the roads. Report hardware, build, duration, tick p50/p95/p99 and maximum against the under-5-ms requirement. Record client frame times separately with decorative movement on and off.

## 7. Evidence and exit

For each run attach commit, seed, database, roles, exact command, expected and actual result, elapsed time, pass/fail/pending and issue owner. Trace simulation time, job ID, cargo, route, world position, hold, owner, stock, cut and event reason at each transition. Include redacted synchronized clips and coordinates for failures. Never include tokens.

Hold expansion for inventory drift, inaccessible services, incorrect ownership, duplicate trucks, visibility jumps over 2 m, restart errors or missed tick budget. Keep unscheduled human tests pending. Sign off only after the automated ledger, natural dispatch, four-player reversal, recovery and unaided navigation pass. Report the next smallest unresolved task.
