# Claude Opus — Implement and playtest the three-front supply war

Use the [home manufacturing and equipment issue plan](HOME-MANUFACTURING-OPUS.md) for gathering, recipe costs, finished lots and eligibility tests across the three home worlds.

Follow the [interplanetary implementation and playtesting plan](INTERPLANETARY-SUPPLY-OPUS.md) for home shipments, orbital transfers and receipt at all six depots.

Start here on current main. Build one persistent Frontier in which each faction supplies two borders at once. A player at a depot should be able to tell where the next load is going, what the other border is losing and how to help. Preserve different routes, landscapes and tactics. The balance question is whether similarly staffed factions have comparable opportunities to supply, contest and recover territory.

**First deliverable** is a reproducible baseline PR. Inventory existing work, add the missing cross-faction test fixtures and publish the first paired results before changing a route or economy setting. Work through the milestones below in order. Label each result passed, failed, blocked or unrun. This document describes planned work. The measurements and review thresholds proposed below are experimental and confer no new gameplay rules.

Read [AGENTS](../../../AGENTS.md), [ownership](../../../.omp/AGENTS.md), [roadmap](../../ROADMAP.md), [handoff](../../HANDOFF.md), [Frontier](../../FRONTIER.md), [C300–C309](../../FRONTIER-WAR.md) and [art bible](../ART_BIBLE.md). Coordinate #128, #546 and #547 work before editing. Take one independently reviewable task per branch and PR. Use local disposable worlds. Follow repository harness, kind and review requirements. Keep production untouched.

## 1. Join the three implementation plans

Use these guides for exact marks, freight counters, inventory checkpoints, role scripts, artwork and recovery tests. Reuse completed work. The last column is the **other** supply obligation for that same faction.

| Guide | Controlled four-job relay | Defend and resupply from the other side |
| --- | --- | --- |
| [Compact](STILLWATER-CORRIDOR-OPUS.md) | Moraine C8 → Sailbank C2 → Beacon C6 → Buoy C10 → Stillwater X1 | Haven Lock C0 → Davit C5 → Breakers C9 → Reed Gate Z1 |
| [League](SPINDLE-CORRIDOR-OPUS.md) | Cuttings L8 → Cinder Cut L2 → Anvil L6 → Sinter L10 → Spindle Y1 | Red Trestle L0 → Auger L5 → Hearth L9 → Stillwater X1 |
| [Assembly](REED-GATE-CORRIDOR-OPUS.md) | Lichen A8 → High Weir A2 → Spore A6 → Seed A10 → Reed Gate Z1 | Rainwell A0 → Calyx A5 → Pollen A9 → Spindle Y1 |

Each border has three crossings. These are the last freight links and the paired capital-to-crossing times in seconds from the [design map](world.json). Times follow the order of the two capital IDs. Use them to catch map drift. Measure actual journey times separately.

| Crossing | Capitals | Last links | Surface | Design seconds |
| --- | --- | --- | --- | --- |
| X0 Icehook | C0 / L0 | C2 / L1 | track | 438 / 441 |
| X1 Stillwater | C0 / L0 | C10 / L9 | road | 321 / 324 |
| X2 Long Scree | C0 / L0 | C3 / L4 | track | 447 / 445 |
| Y0 Chalk Pass | L0 / A0 | L2 / A1 | track | 452 / 455 |
| Y1 Spindle | L0 / A0 | L10 / A9 | road | 324 / 324 |
| Y2 Dust Bowl | L0 / A0 | L3 / A4 | track | 433 / 433 |
| Z0 Fir Saddle | A0 / C0 | A2 / C1 | track | 437 / 437 |
| Z1 Reed Gate | A0 / C0 | A10 / C9 | road | 324 / 325 |
| Z2 Salt Marsh | A0 / C0 | A3 / C4 | track | 436 / 438 |

The [playable graph](../../../server/data/frontier/world.json) at 11635b72 has 42 surface nodes and 78 edges. The art map includes orbital links. Build tests from the playable graph. X1–X0, Y1–Y2 and Z1–Z0 allow foot movement and capture adjacency only. Taking a flank can open an attack without creating a freight road to the central crossing. Verify this distinction on the map and server.

## 2. Build and instrument in dependency order

### M0 · Freeze a comparable baseline

Record SHA, dependency versions, hardware, database, seed, simulation step, player count, latency, starting inventories, ownership and elapsed simulation time. Run from the root in a POSIX shell. Capture verbose output and skipped tests. The commands below exist on the baseline.

```sh
git rev-parse HEAD
node docs/visual/frontier/verify.cjs
(cd server && go test ./internal/war -count=1 -v)
(cd server && SA_TOUR=1 go test ./internal/server -run '^TestTour' -count=1 -v -timeout 30m)
(cd server && SA_TICK=1 go test ./internal/server -run '^TestWarTick$' -count=1 -v)
node test/t69-frontier-ground.mjs
node test/t70-factions.mjs
node test/t72-frontier-war.mjs
dotnet build client/godot/SpaceAdventure.csproj
```

Use a disposable SQLite database. Follow [Stillwater](STILLWATER-CORRIDOR-OPUS.md) section 5 for local launch. Point **all** profiles at that one server. Use separate character data directories. Check the actual IDs and world before starting. Keep diagnostic runs separate from unaided sessions. T72 has reduced geometry. Inspect generated sites in Godot even if the wire tests pass.

### M1 · Implement a shared test harness

- Extend [war tests](../../../server/internal/war/war_test.go) with proposed `TestSupplyCorridors` and `TestFrontierBalance`. Use data rows for IDs and opposing approaches. Load [rates](../../../server/data/war.json) and the shipped graph. Add server integration cases alongside [warplay](../../../server/internal/server/warplay_test.go) for actual turns, bridges, visibility, capture, restarts and cross-client state. Keep fixtures test-only and separate from the shared [tour](../../../server/internal/server/tour_test.go).
- Log a row on each transition and a snapshot per simulated minute. Include run, seed, seconds, faction, site, owner, cut, raw, supply, capacity, job ID, goods, cases, path, leg, event, reason, visibility and position. Track dispatch eligibility, loading, connector time, driving, interruption, delivery, loss, capture, trade, draw and respawn. Count each job once across visibility changes. Split intervals at ownership changes. Use a stable run-local sequence to order simultaneous events.
- Reconcile the whole world using `whole` and its 0.001-case tolerance. Expected war inventory equals opening inventory plus Made and Sold less Used, Lost, Home and Bought. Track player cases outside this total. Record capture transfers separately per faction. Never credit a passing truck or count a visible hold twice. Save a minimal seed and the last successful event for every mismatch.
- Add repeatable scripts using [client automation](../../../client/godot/Game/Boot.Playtest.cs) and [runner](../../../test/playtest/run.sh). Synchronize at recruitment, departure, first contact, capture and relief. Keep clocks and diagnostic labels out of ordinary gameplay. Use the existing [protocol](../../PROTOCOL.md). Document shared contract changes before implementing them.

**Exit** when one command per new test reproduces the same controlled results twice and the PR includes the exact commands, trace schema and a sample report.

### M2 · Integrate sites and vehicles

1. Run each guide's controlled ledger alone, then all three in one world with X1 Compact, Y1 League and Z1 Assembly. Scope the six stock columns per relay. With unrelated changes frozen, each goes from 369 to 371 cases, combined 1,107 to 1,113. Require 12 distinct completed jobs and 240 case movements. Conversion and repeated transport do not create additional inventory.
2. Repeat with the normal scheduler and untouched starting ownership. Neutral crossings need capture first. Verify the one-minute dispatch cadence, six freight trucks per faction, 45-second load, incoming reservations and legal friendly paths in [routing](../../../server/internal/war/roads.go). Keep town-to-outpost shortcuts and capital imports. Explain each unsent load by capacity, ownership, shortage priority, stock reserve, reachability or available truck slots.
3. Measure all 18 approaches with equal payloads and vehicles. In separate fixtures grant the destination to each sender and maintain a legal connection. Time capital departure to freight receipt, last friendly node to counter, and dismount to capture independently. Use the current [turns](../../../server/internal/server/turns.go) and [convoys](../../../server/internal/server/convoy.go). The unit fixture approximates distances with a great-circle multiplier. Record actual metres, loading, moving and waiting time in engine.
4. Check both Stillwater banks and bridge ends, Spindle's 32 m vertical separation and longitude wrap, and Reed Gate's freight platform and low walks. At the baseline Z1 lacks its own exported site. Recheck current main. A fallback road-centre mark is insufficient evidence of finished access. Continue strategic tests and mark affected geometry comparisons blocked until explicit services work.
5. In the [war UI](../../../client/godot/Game/Boot.War.cs) and [map](../../../client/godot/Game/FrontierMap.cs), verify owners, cut status, actual destinations, availability and loss updates across both borders. Reconnect in transit. Remove stale markers and keep enemy routes hidden. Ask an unfamiliar player to identify which front needs help and complete a useful delivery without coaching.

**Exit** when all controlled ledgers pass, live choices are explained, and both sides of every crossing can reach the appropriate services. Flag any incomplete site by ID. Never infer faction advantage from a missing building.

## 3. Run the campaign experiments

### M3 · Automated world matrix

Use seeds 0–5 for the first pass, matching `TestDays` at five-second simulation steps. Before a tuning decision repeat the baseline and candidate with seeds 0–29, pairing the same seed, starting snapshot and scenario. Save the first hour separately from hours 2–24. Start each scenario fresh. Keep random attacks and losses on in natural runs. Record any deliberately suppressed system in controlled runs.

| Run | Procedure | Required observation |
| --- | --- | --- |
| Empty world | Simulate 24 h without players on normal settings. Repeat with server geometry for representative best, median and worst outcomes. | Reconcile every five minutes and at end. Apply C301 and C307. Retain each capital, town, camp and depot. Report transient outages separately from end state. |
| Split demand | Own both adjacent main crossings in a fixture for one faction at a time. Set both to 19/80, both supporting depots to 240/400 and remaining friendly receivers at least half full. Compare against each single-shortage control. Exchange the two shortages with 18 vs 19 and reverse. | Record first choice, second wait, replenishment and missed demand. Check reservation effects and stable tie ordering. Mirror across factions. No hard-coded route or faction bonus. |
| Simultaneous pressure | Begin with one main crossing per faction as in M2. At minute 15 apply the same legal service demand to both outposts of each faction. Repeat at minutes 30 and 45. Use fresh eligible members, one draw per outpost per wave, and clear bays. Run to 90 min. | Record requests, refusals, actual spending, inbound cases and changes at the quieter front. Keep failed requests in the denominator. Run a matched no-demand control. |
| Isolation and relief | Run each guide's depot-loss and full-cut fixture sequentially. Repeat all three simultaneously at 21/80 with no other spending. Restore the depot links after 126 simulated minutes. | Losing the depot alone leaves bypasses. True cuts reach 19 at 12 min and zero at 126. Time reconnection, first actual receipt, first legal respawn and first legal draw separately. Inspect the still-connected border for starvation. |
| Flank displacement | Contest X1, Y1 and Z1 in turn. Run a vehicle blockade, then a separate ownership reversal. Redirect players to the two neighboring tracks. Repeat with one flank also hostile. | Traffic delay and a graph cut must produce different evidence. Verify legitimate foot attacks, alternative objectives and no truck on a trail. Record detour time and concentrations of defenders. |
| Expansion and comeback | Give one faction both adjacent primary crossings, match initial stock fractions, leave side crossings neutral and let normal play resume. Rotate the leader across factions. Run 24 h with NPCs, then replay a 60 min human version. | Measure time until a challenger regains a primary, leader share over time, cost of defending two fronts and any sustained lockout. Preserve runs without a reversal. |

For every scenario compare quiet and contested periods. Review by crossing, direction, faction and time window before pooling results. Save queue traces for the busiest depot and the longest unserved outpost. Do not use accelerated simulation to certify collision, frame time, human navigation or witnessed combat.

### M4 · Human playtests on one shared server

First complete the guides' four-player tests, including the original Stillwater C308. Then schedule **12 simultaneous players** in three stable squads of four. Every faction fields a driver and escort on its primary route plus a raider and capturer on its other border. This puts two players from each opposing side at each main crossing. In the reverse round the two pairs exchange borders and attack from the other direction using the alternate supply routes in section 1. Keep roster, equipment value, vehicle access, supplies, latency bands, weather and start time comparable. Confirm the same number of active players before timing.

| Pair of rounds | Compact | League | Assembly | First assignment |
| --- | --- | --- | --- | --- |
| 1–2 | Squad A | Squad B | Squad C | Primary then reverse |
| 3–4 | Squad C | Squad A | Squad B | Reverse then primary |
| 5–6 | Squad B | Squad C | Squad A | Primary then reverse |

Reset to the same neutral snapshot between rounds with fresh eligible identities. Rotate individual jobs across rounds and repeat the block with the opening order inverted for fatigue and learning. Allow a practice lap first. Run the following 60-minute schedule from synchronized release at the capitals.

- **0–10 min.** Recruit, pick a route and leave. Record first departure, counter discovery and travel. Log late arrivals without teleporting.
- **10–25 min.** Contest all three primaries. Time first contact, capture, first legitimate receipt and respawn. Verify garrison suppression, contested progress and counter access during combat.
- **25–40 min.** Interdict a convoy on each front where available. Record missing opportunities. Escort survivors, loot a defeated crew once, then send one pair toward a flank. Assign X0/Y0/Z0 in the first run and X2/Y2/Z2 in its paired run. Record the effect on the abandoned approach.
- **40–55 min.** Let each squad choose where to send relief. Require a stated reason before viewing diagnostics. Record attempts to recover a lost crossing, travel burden, shortages and service restoration. Observe whether a defender can lock down every approach from one position.
- **55–60 min.** Record holdings and outstanding jobs. Ask players separately which front needed help, what they could do and where the UI or terrain misled them. Collect clips before reset.

Repeat selected rounds in low visibility and with one squad reduced to two players, rotating the disadvantage. Keep these cohorts separate from equal-population results. If fewer than 12 humans are available, use scripted clients for integration and mark simultaneous human balance pending.

## 4. Decide whether an imbalance is real

### M5 · Scorecard

Publish raw counts and denominators. Compare opposite approaches to the same objective first. Group main roads and side tracks separately. For each border give both factions equal weight across its three crossings, then average a faction's two borders equally. Also show the world totals so a local problem stays visible.

| Measure | Calculation | Proposed investigation trigger |
| --- | --- | --- |
| Access | Median clean travel and on-foot time per side over at least five repeats. Divide absolute difference by the two-side mean. | Over 10% on either component |
| Logistics | Accepted cases divided by dispatched cases for closed jobs, plus delivered cases per active faction-hour. Show open cases separately. | Over 10 percentage points in acceptance or 15% relative throughput gap under matched demand |
| Readiness | Owned outpost seconds short or out divided by owned outpost seconds. Show cut and lost time separately by starting owner. | Over 10 percentage points between factions |
| Relief | Median and p90 from restored connection to usable supply. Report fraction still waiting at the time limit. | Over 20% relative median gap or repeated failure to recover |
| Control | Per side, held seconds divided by both sides' combined held seconds. Also show neutral and third-party seconds and each side's capture attempts and successes. | Outside 40–60% after matched rotations |
| Combat and clarity | Deaths before reaching cover per approach, time from spawn to objective, correct unaided route choices per attempt | Repeated one-sided spawn denial, unreachable service or systematic wrong turns |

Apply the same two-side mean denominator for relative gaps. For three factions compare highest and lowest. Mark zero denominators unavailable. Show unsuccessful recoveries alongside time-to-recovery statistics. Treat individual seeds or complete squad rotations as independent units, never minute samples or individual kills. Report paired differences, sample size and 95% bootstrap intervals by resampling whole paired runs. With only a few human blocks publish ranges and mark conclusions provisional. A single six-round session identifies follow-up questions.

When a trigger fires, rerun the same seed and exchange crews. Check geometry, invalid marks, route length, visibility, scheduler ties, initial inventory and skill in that order. If the effect follows a squad, investigate onboarding. If it follows an approach, inspect cover, turns and access. If it follows dispatch order, isolate eligibility and tie selection. Change one variable per candidate, document gameplay defaults in the roadmap, rerun paired controls plus fresh holdout seeds 30–39 and check both other borders for regressions. Retain the original build if the change moves the disadvantage elsewhere.

## 5. Reliability, evidence and sign-off

### M6 · Stress and persistence

- Restart a disposable server while one faction loads, another crosses a visibility boundary and the third contests a relay. Repeat just after receipt and during capture. Compare against uninterrupted controls with the same elapsed time, including both sides of the one-hour catch-up cap. Check player membership, job identity, ownership, bar, credits, custody and reconnect deltas. Repeat on disposable PostgreSQL for storage changes.
- For C304 and C305 observe every faction through the 700 m transition. Require at most 2 m discontinuity and one cargo owner. Test witnessed and unwatched travel, interrupted combat, simultaneous looting and reconnect. Enforce C300–C308 independently of balance scores.
- For C309 run 18 freight trucks and 40 clients spread across the world, then concentrated at each primary in turn. Document effective truck count, hardware, duration, p50/p95/p99 and worst tick. The existing `SA_TICK=1` test gates the median. Explicitly report ticks at or above 5 ms against the written requirement. Investigate overruns before sign-off. Capture client frame times separately at busy yards and bridge approaches.

### PR evidence and final decision

Attach redacted results to each PR. Include commands, exact commit and seed list, fixture differences, replay steps, event traces, before/after scorecards and synchronized clips from both sides. Keep credentials and personal data out of logs. For each failure include the first divergent event, site, direction, coordinates, smallest repro and owner.

| Milestone | Build / seed / roster | Front and direction | Expected / observed | Evidence | Status / next action |
| --- | --- | --- | --- | --- | --- |
| M0–M6, one row per material result | | | | | |

Stop rollout for unexplained inventory drift, invalid ownership or service access, persistence loss, broken routes or unresolved contract failures. Keep balance sign-off pending for missing comparisons or repeatable unexplained disadvantages. Retest the smallest failing scenario first, then all three fronts together. Finish with one recommendation for the owner, the evidence behind it, remaining uncertainty and the next smallest change. Do not declare the world balanced from aggregate wins alone.
