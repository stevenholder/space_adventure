# Claude Opus • Home worlds, launch facilities and home stations

Read this file on current main and take the first unfinished slice. Continue the existing work on #547. The goal is one sealed shipment that a player can follow from a factory to a departing line freighter, across a restart, with no effect on passenger service or the existing ground economy.

## Read the three design packages together

1. **[Home-world industrial atlas](../README.md)** and [surface gallery](../index.html). Use the generated capital, 16 original gathering nodes, manufacturing chain and proposed site 3 → site 4 arc. Keep Cinderbank as the 60-cell economic proof.
2. **[Launch yard plans](README.md)** and [loading gallery](index.html). Treat site 4 as ground receipt. Add the separate elevated deck. Build Outer Quay first for the physical handoff.
3. **[Home station atlas](../stations/README.md)** and [station gallery](../stations/index.html). Preserve the five public pads. Use the dedicated berth, warehouse, staff bridge and outbound carrier. The proposed origin pier is distinct from the [Frontier receiving pier](../../frontier/interiors/README.md).

Follow [repository rules](../../../../AGENTS.md), [module ownership](../../../../.omp/AGENTS.md), [roadmap](../../../ROADMAP.md), [current handoff](../../../HANDOFF.md) and [freight contract](../../../INTERPLANETARY.md). Coordinate schema, ownership and tests before changing shared systems. Where a previous brief or painting differs, follow the current contract and server data. Check current PRs before adding tests. Keep one task per branch. Record the SHA and use disposable worlds.

**First deliverable.** Run the [ground baseline](../../frontier/SUPPLY-WAR-MASTER-OPUS.md) prerequisites and inspect existing F1 work. Reuse [home cost tests](../../../../server/internal/defs/homecost_test.go) and the [manufacturing guide](../../frontier/HOME-MANUFACTURING-OPUS.md). The 60-cell example uses one sulfur, one carbon and six scrap. That proves recipe readiness only. No approved item-to-crate conversion follows from it. Use a finite test shipment, with no sale or deployable equipment, for the contract's I1–I6, I8 and I9 checks before integrating visible loading.

## Route and responsibilities

| Factory → yard | Home lift destination | Outbound carrier and receiving station | Frontier delivery |
| --- | --- | --- | --- |
| Coil house → Outer Quay | tidemark.station · X +124 | Sounding → Breakwater Watch | Breakbulk → Haven Lock C0 → C5 / C6 |
| Press hall → Trestle Yard | cinderbank.station · X −140 | Iron Span → Kiln Crossing | Anvil → Red Trestle L0 → L5 / L6 |
| Prism lab → East Petals | ilex.station · X +124 | Seedvault → Canopy Vigil | Skimmer → Rainwell A0 → A5 / A6 |

The home lift is a dedicated shuttle. The yard hoist is a piece of ground equipment. Breakbulk, Anvil and Skimmer operate at the far end. The public capital pad (−34, 60) and station P1 (0, 6) stay in passenger service. Keep the existing return of raw material and the six-truck faction limit intact. Use the [interplanetary handoff](../../frontier/INTERPLANETARY-SUPPLY-OPUS.md) for F3–F5 after the home proof.

## F2 • playable loading sequence

1. **Survey and block out.** Recheck current generation and the entire route from the factory exit, including the opposite direction and a stopped cart. Match the route, intake, pad and profile views. Sample all four corners and edges of the outer platform against live terrain and water. Verify collision, headroom, turning circles, approach and abort path before detailing. Do not change global terrain, public timings or safety radii to fit a concept.
2. **Receive.** Author an intake clerk, cart driver, hoist operator and pad marshal with idle and blocked tasks. Approach from the 242 m haul ring, enter at U −28, release at the inspection desk and exit on the one-way empty route at U +28. Model curved entrances at the real ring edges. Check lot ID, faction, destination, seal, contents and available staging. Hold discrepancies at the red cage. Protect gallery viewers from moving carts. Preserve one authoritative home lot during all local movements.
3. **Stage.** One pallet lot holds up to six crates of one class from armor, ammo or weapon. Reserve three ready positions at most. Route cleared pallets across the locked, lowered hoist to the ready side, then feed the hoist for transfer. Stop cart crossings during movement. Reserve compatible origin space and an available cargo shuttle. If the warehouse fills, display the hold and retain custody. For a heavy test place a single secured serial on the platform in a separate fixture. Do not assume these small carts or the 10 m road can transport a 12 m wide cradle. An actual oversized inbound route needs its own clearance and transporter proof.
4. **Raise and align.** Centre a proposed 16 × 28 m platform at (U 0, V 2), spanning V −12 to +16. Shut the shaft gates and keep the travel volume clear. Raise to the yard-specific transfer plane. Check gear lock, engines stopped and cradle restraint. Mate the 2 m sill at V 16–18 to a retractable level 24 m bridge at V 18–42. Lock support before traversing. Preserve 16 m clear width and 10 m headroom. Show a distinct held state if either end cannot align.
5. **Load.** Land nose outward, centre (0, 64), stern V 42, nose V 86. Inside the proposed 16 × 34 m hold, load the far restraint position V 69 first, then 59, then 49. Check mass, balance and dimensions before each acceptance. Alternatively load one intact heavy piece at V 59, maximum 12 × 24 × 8 m including restraints. Keep its path straight. Pause a straddling load without retracting the floor. Clear staff, verify locks, close barriers, stow the bridge and verify door closure before movement.
6. **Depart and receive.** Follow the authoritative move from `home` to `lift`. After 60 seconds and confirmed clearance, align at the home pier's signed X, centre Z −22 and stern Z −44. Secure and unload to `origin` only on receipt. Test up to 24 origin lots including holds. The eight-position carrier takes three pallet lots or one heavy per position. Preserve its clear centre hatch. Commit host authority at carrier departure and test the 300 s crossing. A delayed vessel waits for the next valid berth.
7. **Make status legible.** Use the contract's own-faction snapshots and deltas. Show a useful reason for a missed departure. Guests and rivals see nearby activity without IDs, cargo destinations or departure times. A reconnect, spectator join, animation event or unloaded scene never creates a receipt. Keep freight bookings independent of the public 240 s round trip.

## Acceptance script

- **Baseline.** Run the atlas checks below, then named Go tests from the repository root. Record any skip. Use repository harness and kind requirements for implementation PRs.
- **One route.** Follow three lots of six crates each, one per class. Record home, shuttle, pier and carrier counts before and after each move. Expect 18 crates throughout and exactly one custodian per lot. Replay a committed transfer and require the same receipt. Change the payload with the same ID and require rejection.
- **Interruptions.** Test a fourth pallet, a seventh crate in one lot, a blocked door, power loss during hoist travel, an occupied bridge, a failed seal and simultaneous reservations for the last slot. Kill the host immediately before and after the commit and after acknowledgement. Reconcile revisions before retrying. Stop new bookings on rollback and retain all durable receipts.
- **Player run.** Put one observer at factory dispatch, one at yard control, one on the passenger line and one at the home station. Follow the same load, then rotate positions. Compare live and unattended transfers, including a mid-flight reconnect. Test a passenger cycle while the dedicated lift is held. Require no schedule change or leaked manifest. Let a new player explain a delay without debug UI.
- **All three.** After the Compact proof, repeat each route. Run the contract's demonstration with two 18-crate outbound batches and two separately flown heavy serials per faction. Across the world expect 108 crates in six depots, 18 per depot, and six heavy pieces at the Frontier capitals. Run I1–I11, including the 18-truck, 40-player load test. Retain matched war controls. Do not claim end-to-end acceptance from map verification alone.

```sh
git rev-parse HEAD
(cd docs/visual/homes && node check.cjs)
(cd docs/visual/homes/stations && node check.cjs)
(cd docs/visual/homes/launch && node check.cjs)
node docs/visual/frontier/verify.cjs
(cd server && go test ./internal/defs -run '^TestHome' -count=1 -v)
(cd server && go test ./internal/server -run '^Test(WorldLines|FreightAndRestart|FactionStore)' -count=1 -v)
make harness ARGS="t63-tidemark t63-cinderbank t63-ilex"
```

Attach the exact commands, build, seed, roster, before/after ledger, screenshots at each boundary, redacted receipts and remaining failures to the PR. Separate map checks, headless results and physical acceptance. Identify the first blocked step and the next smallest task for each route.
