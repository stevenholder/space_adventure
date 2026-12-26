# Claude Opus — Home-world manufacturing and equipment issue

Use the [combined Claude handoff](../homes/launch/LAUNCH-OPUS.md) and [launch facility atlas](../homes/launch/README.md) to join the home factories, site 4 loading halls and home station export piers. The shuttle stands on a separate elevated deck.

Follow the [home station handoff](../homes/stations/README.md) and [offline station gallery](../homes/stations/index.html) from the capital lifts through Tidemark, Cinderbank and Ilex to their outbound freighters.

Use the [home-world industrial atlas](../homes/README.md) and [offline map viewer](../homes/index.html) for Tidemark, Cinderbank and Ilex. Start visual blockout at Lantern Reach and keep the 60-cell economy pilot at Hearthfall. Survey proposed routes before enabling deliveries.

Build a reproducible path from a gathered resource to one legitimately issued item. Start on **Cinderbank** with one local sulfur, one local carbon and six traceable scrap. Make 60 Energy Cells, ship them to Red Trestle and simulate a single authorized issue. Repeat on Tidemark and Ilex. Prove conservation before adding a factory district or modifying the economy.

## 1. Start here and coordinate the work

Read [repository rules](../../../AGENTS.md), [ownership](../../../.omp/AGENTS.md), [roadmap](../../ROADMAP.md), [handoff](../../HANDOFF.md), [worlds](../../WORLDS.md), [production rules](../../GDD.md), [generated recipe tree](../../RECIPE-TREE.md), [war contract](../../FRONTIER-WAR.md), [interplanetary freight](INTERPLANETARY-SUPPLY-OPUS.md) and [ground master](SUPPLY-WAR-MASTER-OPUS.md). Record the starting main SHA, check issue owners and split independent tasks into separate branches and PRs. Document shared contracts before parallel implementation.

**Baseline delivered in #726.** Reuse the [home cost tests](../../../server/internal/defs/homecost_test.go) and [freight contract](../../INTERPLANETARY.md). Next walk the sources, time the handoffs and identify the first inaccessible service. Work locally with finite fixtures and no changes to live stock. The production budgets, sourcing options and issue model below are proposals for simulation. Record adopted defaults in the roadmap and corresponding contracts before enabling them.

| Can begin now | Needs a playable location or integration |
| --- | --- |
| Recipe expansion, source coverage, queue and inventory tests, simulated freight receipts and issue decisions | Walking harvest routes, measuring throughput and validating machine access on each actual home |
| Generated home terrain, current capital nodes and NPC interaction checks | Factory layouts, safe freight lanes, public access, dedicated cargo lifts and complete inter-host transfers |
| Test inventories and sealed manifests with stable IDs | Real payouts, saleable imports, heavy commissioning and final balance approval |

At baseline 99501df0, [terrain generation](../../../server/internal/terrain/worlds.go) supplies three 1,500 m radius planets. Each capital zone has a workbench, forge, bank, quartermaster, dispatcher and 16 listed resource nodes. The shared quartermaster is distinct from the Frontier faction store. Validate spawns at runtime. A terrain generator or zone entry alone cannot prove a working factory. Keep the player start on Haven and test `frontier` independently of live `conflict`.

## 2. Source map and faction identity

The middle column counts the checked-in capital node definitions, four of each type. Audit wildlife, drops, vendors, imports and reachable services separately. Treat the last column as proposed work for the art and gameplay teams.

| Faction and capital | Local node types | First industrial route and field test |
| --- | --- | --- |
| Breakwater Compact · [Lantern Reach, Tidemark](../../../server/data/tidemark/zones/capital.json) | Ice, silica, iron ore, copper ore | Follow basalt island ice to coolant, silica to glass and copper to wiring. Test a coastal receiving shed, dry racks and a cart detour when the waterfront is busy. Ship through Tidemark Station to Haven Lock C0. |
| Kiln League · [Hearthfall, Cinderbank](../../../server/data/cinderbank/zones/capital.json) | Iron ore, copper ore, sulfur, carbon | Run quarry loads to the smelter. Make ingots and steel, then use the forge for cell components. Test the grade, switchback, pedestrian crossing and weigh station. Ship through Cinderbank Station to Red Trestle L0. |
| Canopy Assembly · [Ringwood, Ilex](../../../server/data/ilex/zones/capital.json) | Resin, crystal, carbon, silica | Move resin and crystal from forest hills to a covered workshop. Make focus crystals and glass, then polymer with sourced sulfur. Test wet crossings, foot access and separated loading. Ship through Ilex Station to Rainwell A0. |

**Prevent supply deadlocks.** All three worlds have scrap and hide in wildlife drops. None of the capital mining nodes supplies them. For 60 cells gather six scrap locally. Cinderbank has all required inputs, Ilex lacks one sulfur and Tidemark lacks one sulfur and one carbon. Check actual drop frequency and safe access before estimating throughput. Report grade, tool, yield, respawn, travel time, stock limit and acquisition price.

Run three sourcing modes against identical orders.

1. **Local only.** Disable fixtures. Resolve accessible sources, manufacture what is possible and show exact missing inputs. A blocked order consumes nothing and explains where to look.
2. **Finite test inventory.** Seed only missing inputs in isolated warehouses. Log their origin and exhaust them. No automatic refill. This unblocks economics and integration while maps evolve.
3. **Proposed live sourcing.** Start with salvage recovery for scrap and verified wildlife or purchased hide. Evaluate limited civilian supplier deliveries for unresolved materials, backed by inventory, delivery schedules and a faction budget. Compare with player deliveries and optional trade. Require a viable starter path for all three factions without enemy cooperation. Reject unpriced infinite stock. Frontier raw cases keep their existing meaning until a documented conversion exists.

## 3. Implementation sequence

### H1 · Gathering and custody

Inspect [gathering](../../../server/internal/server/gather.go), [items](../../../server/data/items.json) and [inventory persistence](../../../server/internal/store). Keep personal harvests in the player's inventory. Require an explicit hand-in or sale for a faction warehouse to receive them. For the first build use a test transfer with no real payout. Validate world, range, permissions, tool, node state, grade, available quantity, receiving space and expected revision. Commit removal, receipt and any authorized payment together. Record actor, resource, grade, quantity, origin, destination and unique operation ID.

For NPC gathering propose finite extraction orders using the same availability model. Compare a player and worker competing for the last yield. Offscreen work must use the same elapsed-time limits, depletion and storage constraints. No player XP or items from an NPC animation. Test interrupted harvest, movement out of range, full bag, warehouse overflow, duplicate hand-in, disconnect before acknowledgement and simultaneous claims. **Pass** with one yield per successful harvest and no loss on refusal.

### H2 · Refining, production and cost

Use [craft rules](../../../server/data/craft.json), [generated recipes](../../../server/data/recipes.json), [craft](../../../server/internal/server/craft.go), [bench](../../../server/internal/server/bench.go) and [machine queues](../../../server/internal/server/machines.go). Change source data and regenerate with [the generator](../../../tools/gen_recipes.py) if needed. Never hand-edit generated outputs.

- Resolve a specific recipe ID, variant, station, skill and level. Several recipes can output the same item with different skins. Distinguish vehicle outputs from item stacks. Reject cycles and missing definitions. Expand raw → refined → part → component → final, respecting recipes that skip tiers.
- Use on-hand unreserved stock and reusable surplus first. For each remaining need run the ceiling of missing units divided by batch yield. Reserve only the required inputs and output capacity. Recheck station type and prerequisites. A public forge does not prove assembler or dock access. Use a headless station fixture until a survey confirms access.
- For each job persist recipe version, inputs by grade, expected output, machine, order ID, operator, start, elapsed work and completion receipt. Separate reserved, consumed, complete and collected quantities. Preserve current grade selection, quality, bonus and collection behavior for personal crafts. Test base recipes at grade 1 with bonuses disabled, then mixed grades, low/high selection and actual bonuses. Never upgrade quality by packing or issuing an item.
- Simulate one eligible operator and one station per required type before adding capacity. Track hands-on time, parallel machine occupancy, wait, travel and collection separately. Test power or machine interruption only where supported. Cancel before consumption by releasing reservations. After consumption preserve completed output and apply the existing interruption contract. Never refund consumed inputs while also delivering the final.

### Reproducible cost sheet

Use one base recipe batch from empty inventory with no bonus. The raw value column sums raw quantities times catalog values, including inputs that leave reusable surplus. Seconds sum unmodified serial recipe durations across all tiers. They exclude gathering, travel and queues. Prices are current Frontier credits per individual unit from [store settings](../../../server/data/war.json) and [server pricing](../../../server/internal/server/war.go). These are different measurements.

| Base output ID | Yield | Raw value | Work seconds | Reusable intermediate surplus | Current price / standing |
| --- | ---: | ---: | ---: | --- | --- |
| `ammo.cell` | 30 | 35 | 6 | 1 powder | 2 / 0 |
| `consumable.medkit` | 2 | 32 | 15 | 1 polymer | 15 / 0 |
| `throw.frag` | 5 | 51 | 15 | 1 polymer, 1 powder | 18 / 25 |
| `weapon.pulse` | 1 | 256 | 147 | 1 gear, 1 tube, 1 polymer | 96 / 0 |
| `weapon.smg` | 1 | 256 | 137 | 1 gear, 1 tube, 1 polymer | 72 / 25 |
| `weapon.dmr` | 1 | 601 | 307 | 1 tube, 1 polymer | 192 / 50 |
| `armor.suit.bulwark` | 1 | 405 | 261 | 1 polymer, 1 tube | 192 / 50 |
| `vehicle.rover` | 1 | 213 | 133 | None | No store row |
| `vehicle.heavy` | 1 | 324 | 218 | 1 rod | No store row |
| `ship.v1` | 1 | 931 | 488 | 1 polymer, 1 tube | No store row |

**Worked batch.** One sulfur (6) and one carbon (5) produce two powder in 3 s. Six scrap (48) make two sorted parts in 2 s. Two cell batches consume both outputs in 4 s. Expect 60 cells, 59 raw value, nine serial seconds, no surplus. Two independent cold estimates would overstate cost by 11 and time by 3 s. Test 29, 30, 31, 60 and 61 requested units and carry all excess units into the next order.

**Proposed costing experiment.** Record actual external purchase cost or a documented internal transfer value once per input. Track retained surplus at allocated batch cost. Add labor, machine occupancy, packaging, freight and verified loss costs once. Divide by accepted units and report rejected, held and undelivered quantities separately. Keep total committed costs visible for open jobs. Avoid double charging inputs rolled into intermediates. Measure credits separately from physical inventory.

For a synthetic sensitivity run charge 1 credit per serial work second and 12 per complete shipment, with other fees zero. The 60 cells cost 80 delivered, or 4/3 per cell. At the current 2-credit price gross proceeds would be 120. Test double freight and half loads. Item values are a proxy for this experiment. A Pulse Rifle already requires 256 raw value against 96 store credits before surplus allocation. Report the implied funding gap, resale loops and impact on personal crafting. Compare explicit faction subsidy, revised procurement and constrained output. Keep live prices unchanged during analysis.

### H3 · Freight handoff

Finish a lot into one warehouse with a production receipt, faction, quantity, grade or instance metadata, total cost and destination. Map it to the [freight plan](INTERPLANETARY-SUPPLY-OPUS.md) at F1. Packing transfers custody. A sealed crate has an explicit contents list. No universal crate-to-item ratio exists. Maintain one serial per unique item, tank or ship and one authoritative holder through the entire trip.

At first use an in-memory test receiver and simulated delays. Replace it with the durable freight contract when available. In a physical run trace one home-to-capital delivery and separate depot receipts at C5/C6, L5/L6 and A5/A6. Test shipment splits, interrupted loading, lost acknowledgements, wrong world and partial rejection. Returned goods retain identity and cost. Equipment in transit, quarantine or depot storage remains unavailable to the capital store.

### H4 · Equipment issue and safeguards

Run the following policy in an isolated simulation first. Use the same eligibility rules across factions. Different sourcing and visuals must not confer combat bonuses.

1. **Keep legacy and manufactured sources distinct.** The automatic war export already turns excess raw into faction-store items through [sendHome](../../../server/internal/war/war.go). Leave it intact during baseline runs. The store's `cases`, `each` and `target` fields describe that mechanism. They are not factory recipes or crate sizes. Never book one return shipment as both a store credit and factory input.
2. **Proposed first issue point.** Admit an inspected lot only at the matching Frontier capital, after confirmed receipt. Keep imported stock in a separate ledger with source attribution. A simulated issue consumes exactly one source. If a future rollout replaces a legacy product, switch replenishment for that product once, reconcile opening stock and in-flight lots, and preserve existing balances. Do not silently stack both production rates. Depot equipment stays sealed until an authorized distribution rule covers its destination.
3. **Authorize at transaction time.** Use the existing faction-store NPC, interact distance, on-foot requirement, matching faction, standing, positive whole quantity, available stock, bag capacity and credits. Apply the table's thresholds and current server quote. Ammo has an explicit 2-credit price. Other listed rows use the ceiling of 1.2 times item value. Reject a stale or changed quote before charging. Standing and production skill are separate checks.
4. **Commit once.** Lock the selected lot and player inventory, debit credits and stock and issue the exact quantity or serialized instance with a durable receipt. Preserve grade, quality, durability and attachments where applicable. Validate unique-instance behavior against the current inventory implementation. A count-only store cannot represent distinct quality safely. Keep such lots sealed until the issue path can retain their metadata. A failed action changes nothing. Replaying a receipt cannot grant a second item or repeat the charge.
5. **Heavy equipment.** Keep existing ground vehicle loans and their supply costs separate. A Heavy Rover is not a tank recipe. Use a compatible rover and Scout Ship for dock tests. A serialized tank fixture may exercise shipping only. Require an approved definition, operator eligibility, compatible bay, ownership, cost and recovery policy before vehicle or ship release. Never create both a docked vehicle and a tradable crate from one serial.

**Exit** when every proposed issue is traceable to one receipt and a matching debit, all denied attempts are side-effect free and the disabled build reproduces legacy behavior.

## 4. Test plan

### Baseline and automation

Run in a POSIX shell from the repository root with the project toolchain and disposable databases. Capture the starting SHA, logs and skipped tests. Existing entry points follow.

```sh
git rev-parse HEAD
python3 tools/gen_recipes.py --check
node docs/visual/frontier/verify.cjs
(cd server && go test ./internal/defs ./internal/war -count=1 -v)
(cd server && go test ./internal/server -run '^Test(Gather|Craft|Bench|Machine|WorldLines|FactionStore|FreightAndRestart)' -count=1 -v)
make harness ARGS="t63-tidemark t63-cinderbank t63-ilex"
node test/t72-frontier-war.mjs
dotnet build client/godot/SpaceAdventure.csproj
```

Reuse `TestHomeSources`, `TestHomeBatchCost`, `TestHomeSixtyCells` and `TestHomeStorePrices`. Check actual server quotes for rounding. The audit displays 14.4 as 14 for a medkit while the store rounds up to 15. Add proposed `TestHomeCustody` and `TestHomeIssue` cases beside existing tests. Include run commands in the PR. The world harness tests passenger service. Add new home-world scenarios for gathering and manufacturing. Use SQLite for isolated durability and the freight plan's disposable PostgreSQL mesh tests for inter-host recovery. Follow repository client self-test and kind requirements.

| Test | Setup and pass condition |
| --- | --- |
| Shortage | Supply one fewer scrap than needed for the complete 60-cell order. A request for an atomic full order remains blocked with one scrap missing. Explicit partial mode may produce 30 and must retain surplus and unused inputs. |
| Source parity | Give all three homes the same grade-1 basket. Expect equal BOM, yield and base work. Then enable local sources only. Explain each difference by actual source, travel or queue time. |
| Purchase | Begin with 60 delivered cells and 100 player credits in a test ledger. Issue 30 for 60 credits. Expect 30 remaining, 30 in the bag and 40 credits. Replay the same ID. All three values stay fixed. Race two eligible buyers for the final 30. Only one succeeds. |
| Eligibility | Test standing −1/0 where membership permits, 24/25 and 49/50. Test a guest, rival, seated player, full bag, wrong clerk, faction change, zero or excessive quantity, out of range and one credit short. Confirm exact rejection and zero balance change. |
| Persistence | Crash before and after gathering, consumption, completion, packing, receipt and issue commits. Restore offline queues. Compare with uninterrupted controls. A retry after lost acknowledgement returns the same receipt. No repeated XP, free output or duplicate entity. |
| Backpressure | Fill output storage, block a pier and remove a machine in separate runs. Explain the pause, prevent negative stock and recover in order without manufacturing a replacement for a held lot. |
| Economy | Run identical orders with legacy supply alone, shadow manufacture and simulated replacement. Compare total receipts, credits, standing, warehouse balances, resale proceeds, jobs and personal progression. Check buy–sell–salvage loops for repeatable unearned gains. |

For each item, grade and location reconcile opening plus gathered, accepted transfers and completed output less consumed, dispatched, issued and documented losses against closing. Reservations remain a subset of stock. Count in-process and in-transit custody once. Recipe transformations change unit counts. Reconcile against actual batch inputs and outputs instead of adding unlike items. Log every balance adjustment with run, time, world, order, recipe, actor, receipt, quantity and reason.

### Human playtests and balance

1. **Today on each generated home.** Travel from Haven using a fresh profile. Find four local node types, harvest where permitted and reach the workbench, forge and bank. Record missing tools, skill gates, unreachable terrain, harvest cycles, depletion and public-station support. Verify an ordinary player sees a useful shortage message. Label tests requiring unsupported facilities blocked.
2. **Factory blockout.** Start with Hearthfall. Walk a load from the extraction point to intake, through refining, packing and the protected cargo handoff. Test the longest vehicle and opposing pedestrian traffic. Repeat on coastal Tidemark and river-cut Ilex. Test lighting, signage, pickup reach and full queues. Avoid fixed building coordinates until these surveys pass.
3. **Integrated run.** Form three teams of four with a gatherer, production operator, freight observer and eligible recipient. Rotate teams through every faction and swap jobs. Run identical demand first, then native sourcing. Delay one missing input and ask players to explain the bottleneck. Follow a receipt to each capital, then test the separate sealed depot branches. Repeat with no players present where automated work is supported.
4. **Sustained demand.** Simulate 24 hours with seeds 0–5 and repeat candidate changes on 0–29. Use matched grade, staffing, orders, inventory and delivery windows. Measure time to first 60 cells, stockout minutes, completed orders, rejected issues, cost per accepted unit, queue p95, credits spent and faction funding gap. Separate travel, machine time and freight delay. Investigate repeatable gaps above 15% of the pair mean for comparable throughput or cost. Report zero denominators and unfilled orders separately. This is a review trigger, not a gameplay rule.
5. **Ground regression.** Repeat the [three-front pressure and recovery runs](SUPPLY-WAR-MASTER-OPUS.md). Verify equipment cannot bypass a cut, unlock an unauthorized draw or create generic supplies. Compare tick time and warehouse queue growth with manufacturing disabled and enabled.

## 5. Decision and handoff

For each PR provide redacted traces, before/after cost sheets, fixture sources, exact commands, roster, seed, database, screenshots and observed results. Separate headless, adapter, generated-world and full physical passes. Name the first blocker and next smallest task for each faction. Keep missing playtests pending.

Block rollout for unexplained stock or credit changes, duplicate custody, inaccessible starter inputs, privilege bypass, unbounded production or an unresolved funding gap. On rollback stop new orders, preserve completed lots and reconcile open receipts before changing writers. Obtain a recorded decision on live sourcing, faction budgets, imported stock replacement, equipment pricing and heavy commissioning. Until then keep the existing economy authoritative and new issue decisions in simulation.
