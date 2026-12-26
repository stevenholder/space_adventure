# Claude Opus — Interplanetary freight from home to six Frontier depots

Use the [combined Claude handoff](../homes/launch/LAUNCH-OPUS.md) and [launch facility atlas](../homes/launch/README.md) to join the home factories, site 4 loading halls and home station export piers. The shuttle stands on a separate elevated deck.

Follow the [home station handoff](../homes/stations/README.md) and [offline station gallery](../homes/stations/index.html) from the capital lifts through Tidemark, Cinderbank and Ilex to their outbound freighters.

Use the [home-world industrial atlas](../homes/README.md) and [offline map viewer](../homes/index.html) for Tidemark, Cinderbank and Ilex. Start visual blockout at Lantern Reach and keep the 60-cell economy pilot at Hearthfall. Survey proposed routes before enabling deliveries.

Use the [home manufacturing and equipment issue plan](HOME-MANUFACTURING-OPUS.md) for gathering, recipe costs, finished lots and eligibility tests across the three home worlds.

Build one traceable shipment from home inventory to a Frontier depot, then prove the same system works for all three factions under load. Start with **Lantern Reach → Tidemark Station → Sounding → Breakwater Watch → Breakbulk → Haven Lock → Davit**. Follow a single sealed pallet before adding oversized cargo. A player must be able to follow a shipment, explain a delay and see the correct stock after reconnecting.

## 1. Coordinate with the ground implementation

Read [repository rules](../../../AGENTS.md), [module ownership](../../../.omp/AGENTS.md), [roadmap](../../ROADMAP.md), [handoff](../../HANDOFF.md), [worlds](../../WORLDS.md), [mesh](../../SERVER-MESH.md), [Frontier](../../FRONTIER.md), [war](../../FRONTIER-WAR.md) and the [ground master plan](SUPPLY-WAR-MASTER-OPUS.md). Check current owners of #128, #129, #546 and #547. Record the starting SHA. Use separate branches and PRs per independent deliverable. Coordinate schema, protocol and shared client changes before coding.

**Work in parallel.** The ground team can run M0–M3 with imports disabled. The freight team owns the proposed manifest, transfer tests and freight-only presentation. Reuse ground fixtures, jobs, physical routes and instrumentation where appropriate. Agree on the capital-to-depot interface before modifying a shared scheduler. Compare freight off and on using identical saves in separate disposable environments.

- Use home hosts `tidemark`, `cinderbank`, `ilex` and the 5 km `frontier` test world. Keep live `conflict` separate. Resolve host, station, zone and passenger line from runtime definitions. CS, LS and AS are art keys. Shared station names require an explicit world key. Preserve the existing player start on Haven and public [shuttle](../../SHUTTLE.md) routes.
- Preserve [sendHome](../../../server/internal/war/war.go) and [rates](../../../server/data/war.json). Every 900 seconds the capital exports up to 40 whole raw cases above 100 toward faction store production. Test 99, 100, 101, 140 and 156 raw with other work paused. Expected exports are 0, 0, 1, 40 and 40. Preserve leftover raw, purchases, prices, rank checks and the protected return leg.
- Inbound refined equipment has **separate custody**. Begin with finite test-only home lots and read-only player status. A home loading pad, home lift, commercial carrier, cargo shuttle and receiving yard are proposed features. Survey each before assuming it exists. Do not turn outbound raw into a second reward, deduct player store purchases, add generic supply, unlock a loan, commission a usable ship or alter respawns. Real production, issue, loss, insurance and interception require explicit economy contracts. Keep space combat outside this pass.
- First PR should establish the current implementation matrix, baseline results and a proposed durable contract with one replay test. Record any agreed changes in the relevant project contracts before enabling writers. Label missing art, services and hosts individually. Continue with isolated tests where possible.

## 2. Route book

Each capital serves both listed depots. Run every route independently and then together. Select the ship names for plans, the hub for its freight pier and the capital for its apron.

| Home and origin station | Line freighter | Frontier hub and zone | Heavy shuttle | Capital | Depot branches |
| --- | --- | --- | --- | --- | --- |
| Compact · Lantern Reach → Tidemark Station | [Sounding](fleet/C-carrier-plan.webp) | [Breakwater Watch](interiors/CS-freight.webp) · watch | [Breakbulk](fleet/C-ferry-plan.webp) | [Haven Lock C0](aprons/C-plan.webp) | Davit C5 → Breakers C9 · Beacon C6 → Buoy C10 |
| League · Hearthfall → Cinderbank Station | [Iron Span](fleet/L-carrier-plan.webp) | [Kiln Crossing](interiors/LS-freight.webp) · crossing | [Anvil](fleet/L-ferry-plan.webp) | [Red Trestle L0](aprons/L-plan.webp) | Auger L5 → Hearth L9 · Anvil L6 → Sinter L10 |
| Assembly · Ringwood → Ilex Station | [Seedvault](fleet/A-carrier-plan.webp) | [Canopy Vigil](interiors/AS-freight.webp) · vigil | [Skimmer](fleet/A-ferry-plan.webp) | [Rainwell A0](aprons/A-plan.webp) | Calyx A5 → Pollen A9 · Spore A6 → Seed A10 |

The depot receipt ends this test. Outposts identify downstream demand. Keep Anvil the vessel distinct from L6 the depot. Verify zone bindings against the current server before placing anything. See [fleet](fleet/README.md), [station interiors](interiors/README.md), [capital yards](aprons/README.md), [depots](depots/README.md) and [surface graph](../../../server/data/frontier/world.json).

## 3. Implement the chain in slices

### F1 · Durable shipment and recovery

Review [mesh transfers](../../../server/internal/mesh/transfer.go), [server integration](../../../server/internal/server/mesh.go), [persistence](../../../server/internal/store), [war state](../../../server/internal/server/war.go) and [protocol](../../PROTOCOL.md). Reuse established durability patterns. Keep cargo independent of pilot sessions so a freighter can travel unattended.

1. Give each shipment an immutable ID, faction, origin and intended destination. Track child lots by class, count, unit, mass and dimensions including restraints. Give each vehicle a unique serial. Persist parentage, custodian, current world and slot, revision, last transfer, scheduled times, reservation expiry and exception reason. Keep operating state such as queued, moving or held separate from custody.
2. Proposed custodians in order are home warehouse, home lift, origin pier, carrier, receiving pier, heavy shuttle, capital warehouse, assigned truck and depot. For each handoff reserve a compatible destination and validate authority, faction, capacity, physical readiness and expected revision. A reservation consumes space only. Source retains cargo until the transfer commits.
3. Use one durable authority per lot. Commit the source debit, destination credit, new revision, receipt and outgoing notification atomically in the authority's store. For separate hosts use a durable outgoing queue and deduplicated receiver projection. A receiver must confirm the committed record before making goods available. Reject stale host writes after failover. A matching retry returns the original receipt. A reused key with changed contents fails. Test concurrency with two claimants.
4. Cancel expired empty reservations. For occupied thresholds stop equipment, keep the last confirmed custodian and reconcile before releasing space. On uncertain commit query by transfer ID. If unreachable, hold. Prevent catch-up from replaying finished trips. Split pallets transactionally, retire the parent and preserve quantities. Never split a serialized vehicle.
5. Replicate authorized status via full snapshot and deltas. Include origin, destination, class, last confirmation, next step and reason for waiting. Redact hostile manifests and hidden schedules. Reject client-forged transfers. Animate from confirmed state. Reconnecting, unloading a scene or skipping an animation cannot grant stock.

**Exit** when a headless Compact lot reaches Davit once, survives duplicate delivery and restart, and produces the same final ledger with zero observers.

### F2 · Home loading and interplanetary transit

Use the [freight contract](../../INTERPLANETARY.md) for lot limits, reservations, timing and host authority. At origin keep P1 for public passengers. The proposed freight axes are X +124 m for Tidemark and Ilex and X −140 m for Cinderbank. The League offset clears the existing outer structure. The X ±96 m coordinates in F3 apply only at the Frontier receiving stations. Test the rear wall rebuild and the dedicated lift approach before enabling traffic.

At each home warehouse reserve a finished lot backed by available test inventory. Follow the clerk, staging rack and loading crew to a dedicated cargo lift and the home station's freight berth. Build the Compact leg first using a test adapter if a host lacks a physical dock. Mark adapter runs as simulation only. Run a public passenger round trip during loading. A missed slot leaves the lot in its current store.

Use the [ship plans](fleet/README.md) to stage the 176 × 28 m freighter. Fill outer slots before inner ones and alternate banks subject to mass and balance. Eight positions describe volume. Require declared load ratings before a physical release. Reject overweight, unbalanced, oversize or unsecured loads. Lock doors and restraints before undocking. Persist departure, destination host and arrival eligibility. Test destination offline, source restart after departure, early arrival, duplicate arrival and delayed berth. A carrier awaiting clearance retains cargo. Empty return trips must create no goods.

**Exit** when origin and destination hosts agree on one carrier and manifest after a network interruption and an observed run matches unattended progression.

### F3 · Station transfer and descent

Use station-local metres. Pier X is +96 at CS and AS and −96 at LS. Check plan dimensions against actual collision geometry. Approach from negative Z, carrier centre Z −126, side hatch −112. Clamp, verify motion lock, extend the enclosed 8 m collar to −104, seal and equalize. Keep both ends clear for a 24 m load. Test a seal failure with cargo halfway across. Hold movement and protect the occupied threshold.

Translate a restrained 12 × 24 × 8 m maximum cradle through a 16 × 10 m opening without rotation. Check receiving at Z −90, tally at −61 and release at −32. Separate armor, ammo and weapon lots. Preserve intact tank and folded spacecraft serials. A full store leaves the next load aboard. Keep the public concourse and passenger berth open.

Back the 36 × 44 m shuttle into position from +Z. Check the recessed final 6 m, centre Z +4 and stern −18. Load one cradle or a rated pallet batch at Z −1 in the 16 × 34 m hold. Reserve the capital stand, receiving floor, lift and final slot before committing to descent. Clear crew, secure load, close, undock and depart. Test missed slots, blocked pads and reconnection mid-flight. **Exit** when each shell clears the complete sweep and every interruption resumes from confirmed custody.

### F4 · Capital receipt and dispatch

Survey [yard placements](aprons/yards.json) on the actual tangent plane. Proposed offsets in east/north metres are Stormgate Quay (−365, 180), Ore Lift Bench (−370, 200) and Rainwell Terrace (+380, −200) with the last rotated 180°. Validate protection boundaries, approach clearance, road grades, drainage and civilian crossings. Do not expand safe zones by implication.

Land at apron (0, 82), stop engines and lock gear. Bridge V 60 to 36 on a level lift for rigid cradles. Sweep seams and deployed doors. Test a 2 m rise over 24 m only for compatible wheeled batches. Move a heavy load sideways from (0, 16) to (−46, 16). Hold tanks for inspection and folded ships for commissioning. Never put either on a standard truck. Send cases to the right store, compare seals and destination, quarantine mismatches and commit receipt once.

Reserve a depot slot, eligible truck, route and load position before dispatch. Close the manifest against that truck. Reuse [convoy movement](../../../server/internal/server/convoy.go) and [turns](../../../server/internal/server/turns.go) where compatible. Keep equipment cargo typed separately from war cases. In shadow tests model contention without spawning a second economy or exceeding live truck limits. Test a blocked gate, changed destination ownership and loss of route after departure. Hold or return to an authorized receiving point with a documented receipt. Never silently reroute to an enemy store.

### F5 · Depot acceptance

| Pair | Prove at the first depot | Prove at the second depot |
| --- | --- | --- |
| C5 / C6 | Davit receives by the twin davits, preserves the fuel return lane and stages east stacks for west picks. | Beacon separates cold storage from through traffic. Keep the highway and Kelp walk clear. |
| L5 / L6 | Auger compares the north scale ticket to the cage inventory. Keep the south return open. | Anvil stages the west lift and east scale independently. The heavy shuttle stays at Red Trestle. |
| A5 / A6 | Calyx separates northern nursery traffic from the southern tank loop. | Spore reaches the crane from the north and dispatches under the awning without blocking High Weir. |

Test one normal receipt, one capacity refusal and retry, one wrong-faction refusal and a simultaneous outbound ground convoy at each depot. Confirm read-only sealed inventory and a clear truck exit. No downstream spend occurs until the issue contract exists.

## 4. Prove the ledger and exercise failures

### Controlled demonstration

Per faction seed 12 armor crates, 12 ammo crates, 12 weapon crates, one serialized tank and one serialized folded ship at home. These are isolated test counts, independent of case weights or vehicle ratings. Use as many legal sorties as necessary. Send six of each crate class to each depot. Hold both heavy serials at the capital. Freeze unrelated production for this test. At each checkpoint finish the indicated batch before starting the next. Count confirmed crate custody only.

| Per faction | Home | Origin pier | Carrier | Receiving pier | Ferry | Capital | Trucks | Depot 5 | Depot 6 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Start | 36 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Home lift received at station | 18 | 18 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Depart | 18 | 0 | 18 | 0 | 0 | 0 | 0 | 0 | 0 |
| Pier receipt | 18 | 0 | 0 | 18 | 0 | 0 | 0 | 0 | 0 |
| Descent | 18 | 0 | 0 | 0 | 18 | 0 | 0 | 0 | 0 |
| Apron receipt | 18 | 0 | 0 | 0 | 0 | 18 | 0 | 0 | 0 |
| First truck batch | 18 | 0 | 0 | 0 | 0 | 0 | 18 | 0 | 0 |
| First depot | 18 | 0 | 0 | 0 | 0 | 0 | 0 | 18 | 0 |
| Repeat for second depot | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 18 | 18 |

The table assumes an 18-crate batch fits the relevant stage. If a limit binds, use smaller batches and log intermediate locations. Include occupied home lifts and held or quarantined lots in live totals. For a split test accept four of six armor crates on a separately authorized child transfer and hold two at source. Replaying the four must leave the split 4/2. Reject partial receipt without a prior split. Run heavy serials individually through every custody boundary, then exchange cargo order among factions.

**Pass** with 108 crates across six depots, 36 per class, six distinct capital-held heavy serials and zero unaccounted lots. Verify the original lot lineage, unique receipts and released reservations. Compare the ground ledger independently using the master plan. No increase in war supply or faction-store inventory attributable to these imports.

### Fault injection matrix

At every custody boundary inject failure before commit, after commit before acknowledgement and after acknowledgement before client refresh. Restart both hosts separately and together. Recover by querying the authority, retry the same transfer twice and compare with the clean replay.

| Inject | Pass condition |
| --- | --- |
| Two shuttles request the last berth or two trucks request the same lot | One winner. No double booking, negative availability or stranded empty reservation. |
| Destination offline for a full cycle, then a stale host reconnects | No duplicate departure, rewind or issue. Reconciled destination sees one revision. |
| Seal or ramp fails while occupied | Motion stops safely. No door closes through cargo. Resume after clearance without a second debit. |
| Wrong class, missing seal, changed payload, expired permission | Refuse or isolate with a reason and a known custodian. Preserve audit history. |
| Depot fills during descent or route closes with truck en route | Hold safely, revalidate the slot and route, then complete or return once. Other factions continue. |
| Passenger boards, observer leaves and driver reconnects during handoff | Public service continues, cargo remains inaccessible to unauthorized users and one consistent vehicle reappears. |
| Disable new bookings mid-cycle | Drain or safely hold committed jobs, reconcile all IDs and restore the disabled baseline without deleting custody records. |

## 5. Run and playtest

From the repository root in a POSIX shell, record versions, SHA, clocks and skipped tests. Existing checks establish passenger, mesh and ground regressions. Add proposed freight tests beside [world lines](../../../server/internal/server/worlds_test.go) and [mesh failure tests](../../../server/internal/server/mesh_test.go). Use disposable stores only.

```sh
git rev-parse HEAD
node docs/visual/frontier/verify.cjs
(cd server && go test ./internal/war ./internal/mesh -count=1 -v)
(cd server && go test ./internal/server -run '^Test(WorldLines|Convoy|FreightAndRestart)' -count=1 -v)
make harness ARGS="t63-tidemark t63-cinderbank t63-ilex t63-conflict"
node test/t72-frontier-war.mjs
dotnet build client/godot/SpaceAdventure.csproj
```

For mesh integration use the repository's disposable PostgreSQL setup and confirm the target before running. A single-host SQLite pass covers local transactions only. After adding the proposed `TestInterplanetary` cases, verify verbose output includes every route and crash phase.

```sh
(cd server && SA_TEST_MESH=1 TEST_DATABASE_URL="${TEST_DATABASE_URL:?set a disposable test database}" go test ./internal/server -run '^Test(Mesh|Interplanetary)' -count=1 -v)
(cd server && SA_TOUR=C0,C5,C6,L0,L5,L6,A0,A5,A6 go test ./internal/server -run '^TestTour' -count=1 -v -timeout 30m)
(cd server && SA_TICK=1 go test ./internal/server -run '^TestWarTick$' -count=1 -v)
```

Extend the harness with a proposed multi-host scenario. Bring up the three homes and Frontier on isolated endpoints sharing the intended mesh store. Verify routing before placing lots. Use the [playtest runner](../../../test/playtest/run.sh) for synchronized scripts, then repeat with humans. Follow kind and client self-test requirements before merging gameplay. Existing passenger rides, ground tours and tick tests alone do not certify freight.

### Human sessions

1. **Single route.** Four observers cover home loading, the Frontier pier, the capital and the receiving depot. Use permitted spectator or staff test views, with NPCs operating restricted equipment. Follow a visible identifier end to end. Ask each player who currently holds it, what happens next and why a deliberate delay occurred. Repeat for the second branch and rotate positions. Capture public views separately.
2. **Physical stress.** Walk the passenger path during freight handling. Sweep all three hulls, open doors, loaded cradles, apron lifts and truck turns. Inspect helmet and cockpit cameras, seams, wing locks and worker clearance in daylight and low visibility. Test far-side depot access around the capital ring. Require zero collision shortcuts and no passenger displacement.
3. **Three simultaneous routes.** Use 12 players in three groups of four. Rotate each group through every faction. Start equal manifests together. Hold one pier, then one apron, then one depot for a complete planned service interval in separate runs. Rotate the disrupted faction. Verify the other two progress. Time recovery from reopening to first confirmed delivery and complete backlog clearance.
4. **Ground integration.** Replay the ground master's simultaneous pressure and isolation scenarios with imports off, then with shadow freight, then with physical freight after the shared interface is approved. Compare the same seeds and rosters. Monitor civilian queues, public departure delays, stockouts, truck availability, service refusals and both borders. Existing support must recover through legitimate supplies.
5. **Unattended and loaded.** Run 24 simulated hours per faction concurrently with the same finite replenishment schedule in control and candidate. Compare against witnessed runs. Test a restart with three shipments at different stages. Repeat C309 with 18 freight trucks and 40 clients, plus the new busiest orbital and ground scenes. Measure each host separately, including tick median, p95, p99, maximum, counts above the 5 ms ground target, transfer latency and client stalls. Preserve the original benchmark as a control.

### Scorecard and decision

Record time waiting versus moving at every leg, accepted units per class per hour, unresolved units, oldest reservation, missed passenger services, per-depot backlog, first relief and clearance times. Separate deliberate holds from ordinary queueing. Compare like payloads, service windows and distances. Report paired differences across seeds 0–5 first, then 0–29 before tuning. Investigate repeated gaps over 15% in matched throughput or 20% in recovery time using the pair mean as denominator. These are proposed review triggers. Report zero denominators and failed recoveries separately. Test one change at a time and check the opposite depot and both rival factions.

Attach redacted evidence to each PR. Include SHA, manifest fixture, seed, database, host topology, build commands, before/after ledgers, per-stage times, failure point, transfer IDs, synchronized clips and observed outcome. Report each route as passed, failed, blocked or unrun. Keep adapter-only results distinct from physical acceptance.

Stop rollout on duplicate or missing inventory, cross-faction disclosure, unsafe motion, passenger disruption, broken ground rules or unresolved restart errors. Disable new bookings and reconcile outstanding receipts before rollback. Sign off only after all six depot paths, every cargo class, concurrency, persistence, spectator clarity and ground regressions pass. Report readiness for the next economy decision separately from readiness to transport cargo.
