# First purchase without a second salvage trip

> **History (2026-12-24).** A study of the old starter planet's FIRST STEPS card
> and prices. Haven has its own first job, First Scrap. The planet, the card and
> the two scripts named here were deleted in
> [#357](https://github.com/stevenholder/space_adventure/issues/357); the distances
> and times do not hold on Haven. The issues #157 and #171 named below are closed.

Decision study for [#172](https://github.com/stevenholder/space_adventure/issues/172) under
[the starter slice](PLAYABLE_SLICE.md). Changes to the economy, objectives and rewards
are outside this study. Leave the [#171 timing experiment](https://github.com/stevenholder/space_adventure/issues/171)
off for both routes.

## Recommendation for review

Offer the forge sale as the guided route for players who want the first armor piece
without repeating hand salvage. Keep First Scrap available as optional paid work.
For a fresh character who has equipped the drill, try this sequence one line at a time.

1. “Drill 26 iron ore east of the pad and 10 carbon northwest.”
2. “At the forge, make 8 iron ingots. Turn them into 8 steel.”
3. “At Vex, sell 8 steel and 8 iron ore. Keep 2 ore and 2 carbon.”
4. “Buy Scout Gloves for 120 CR and equip them.”

The bag sells one item per right-click or a full stack with Shift + right-click.
The driver selects quantities directly. Manually verify the cost of selling eight
from a stack of ten. A more convenient variant would forge a ninth ingot before
selling the entire remaining ore stack. Test that separately before changing the text.

## Accounting

Both routes start at zero credits. Ten hand pulls supply ten scrap. Six become two
Sorted Parts and the other four complete the Crude Drill. The starter area has three
five-yield iron nodes and one five-yield carbon seam, each yielding two per drill use.
Raw sales alone pay 3 CR per iron and 2 per carbon. Even selling all 20 iron and
10 carbon from the standard route pays only 80 CR. The shortfall is 40 CR.

| At starter rates | Standard mission route | Forge sale |
| --- | --- | --- |
| Hand pulls and drill uses | 20 + 15 | 10 + 18 |
| Peak kg against observed 40.3 kg | 40 | 36 |
| Income | 180 CR for another ten scrap, 12 CR for four ore | 96 CR for eight steel, 24 CR for eight ore |
| After 120 CR gloves | 72 CR, 16 iron, 10 carbon | 0 CR, 2 iron, 2 carbon |
| Additional steel possible | 8 | 1 |
| Pocket Pulser shortfall at list price | 128 CR | 200 CR |
| Nominal work before purchase | 255.5 s | 235 s |
| Additional idle at pad, live start | 44.5 s | 0 s |
| Total with idle, live start | 300 s | 235 s |
| Total if a neighbor just depleted the wreck | 420 s | 355 s |

`test/playtest/first-sale.mjs` checked both scripts against seed 1337 data with normal channel
times and a single shared pad wreck. The model excludes movement, interface use,
skill modifiers and latency. After an immediate full depletion, the second trip can
overlap the 120 s respawn with 8 s of crafting and 67.5 s of mining. Travel can
absorb the remaining wait. If a neighbor depletes the wreck before spawn, both
routes wait up to another 120 s assuming nobody else harvests it again. Neither
route solves first access contention. Show the actual depletion countdown and
avoid sending beginners into the guarded scrapyard automatically.

## What to verify before a prompt change

- In `FirstSteps.cs`, payment checks
  mission completion or at least 150 CR. A successful 120 CR sale misses this check.
  Equipping armor then implies all earlier steps via Chain. Smithing XP may also
  imply the forge step. Check these against [#157](https://github.com/stevenholder/space_adventure/issues/157).
- Smallest follow-up: use affordability of the displayed upgrade from actual stock
  for purchase guidance. Track an equipped upgrade separately from mission credit.
  Test 119, 120 and 150 CR, unaffordable stock, pre-owned gloves, rejected trades,
  a spent wallet, reconnect and a prior First Scrap completion. Preserve prior
  progress. Only an accepted mission turn-in consuming ten scrap grants 180 CR.
  Repeat turn-ins still require another ten. No new reward for sales or equipping.
- Compare manual, uncoached time to purchase and the time to the next weapon before
  choosing a default. A faster first purchase can delay the first fight.

## Measured normal-speed runs

The runs used `stage1_sale.pt` with the
[playtest driver](../../test/playtest/README.txt), omitting SA_TIME_SCALE and
SA_START. Use a new local character and isolated database for **each** route.
Timers begin at script start after loading. The script targets nodes and sends
inventory commands directly. These are diagnostic times, not human benchmarks.

- On f3ac120, Godot 4.7.2 Mono at 1920×1080 on llvmpipe, seed 1337 and an
  isolated SQLite server, the drill was equipped by 112.9 s. Inventory showed
  26 ore at 191.2 s and 10 carbon at 223.0 s (36/40.3 kg). Eight ingots and
  eight steel finished by 286.8 s. No second wreck or respawn wait was needed.
  Sales paid 96 then 24 CR. The driver requested gloves at 293.2 s and confirmed
  both tool and gloves worn at 295.3 s. Stage 2 immediately asked for a 200 CR
  Pulser with zero credits and just two ore and two carbon left.
- In the [#173 comparison](https://github.com/stevenholder/space_adventure/issues/173)
  at normal speed on the same seed, the live-only driver selected a wreck
  237.2 m away and timed out. Waiting for the nearby wreck instead led to
  payment around 330 s and a glove purchase request at 332.8 s. Compare the
  two successful requests: the forge sale was 39.6 s earlier in these trials.
  The shared-depletion cases above remain model results only.
