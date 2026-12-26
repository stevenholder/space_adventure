# Mining and materials

[Atlas](README.md) · [Offline gallery](Compare.html) · [Resin Scrub](../World-Flora-v1/Resources.md)

## Current mineral nodes

Each completed tool yield rolls **2 units at 100%** in the base loot table. Full totals assume one player collects every yield from a fresh node. A placement sets the material grade. The table gives base seconds before tool, skill, synergy and world timing modifiers.

| Node | Mining | Tool | Base seconds | Yields | Full units | XP per tool yield | Respawn seconds |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| Iron Node | 1 | Crude Drill | 3 | 5 | 10 | 25 | 90 |
| Crystal Node | 1 | Crude Drill | 3.5 | 4 | 8 | 40 | 150 |
| Copper Node | 10 | Drill Mk II | 4 | 4 | 8 | 60 | 120 |
| Carbon Seam | 1 | Crude Drill | 3 | 5 | 10 | 25 | 90 |
| Silica Bed | 1 | Crude Drill | 3 | 5 | 10 | 20 | 90 |
| Sulfur Vent | 1 | Crude Drill | 3 | 4 | 8 | 30 | 100 |
| Ice Pocket | 1 | Crude Drill | 3 | 4 | 8 | 20 | 90 |

**Bare hands** — Where allowed, gathering takes a 3× base time multiplier and gives one unit and half XP rounded down. Copper requires the Drill Mk II. The other six listed nodes allow hand gathering. See [gathering](../../../server/internal/server/gather.go), [node definitions](../../../server/data/nodes.json), [loot](../../../server/data/loot.json) and [items](../../../server/data/items.json).

## Placement snapshot

Counts are explicit node records at revision fcf56e4c. The last two columns cover the same world on separate layouts. Never add them together. A zero describes local records only. Trade and inventory are outside this count. Resin is covered in the flora atlas and wrecks use salvaging.

| Material | [Haven](haven/README.md) | [Tidemark](tidemark/README.md) | [Cinderbank](cinderbank/README.md) | [Ilex](ilex/README.md) | [Conflict](conflict/README.md) | [Frontier development](../../../server/data/frontier/sites) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Iron Ore | 4 | 4 | 4 | 0 | 4 | 112 |
| Crystal | 3 | 0 | 0 | 4 | 8 | 81 |
| Copper Ore | 3 | 4 | 4 | 0 | 4 | 47 |
| Carbon | 1 | 0 | 4 | 4 | 4 | 30 |
| Silica Sand | 1 | 4 | 0 | 4 | 4 | 114 |
| Sulfur | 1 | 0 | 4 | 0 | 2 | 38 |
| Ice | 3 | 4 | 0 | 0 | 2 | 20 |

## From stone to stock

These examples follow the [recipe tree](../../RECIPE-TREE.md). Use the forge unless a hand step is specified. Each plate interprets a local look for the same underlying item.

| Product of mining | Sample plates | Refining and use |
| --- | --- | --- |
| Iron Ore | [Relay iron](haven/relay-iron.webp) · [Anchor Steps iron](tidemark/anchor-steps-iron.webp) · [South Bowl iron](cinderbank/south-bowl-iron.webp) | 2 Iron Ore → 1 Iron Ingot. Combine 1 Iron Ingot with 1 Carbon for 1 Steel. |
| Crystal | [Crown geode](haven/crown-geode.webp) · [Prism Point](ilex/prism-point.webp) · [Vigil needles](conflict/vigil-needles.webp) | 2 Crystal → 1 Focus Crystal. |
| Copper Ore | [Verdigris run](haven/verdigris-run.webp) · [South Bell copper](tidemark/south-bell-copper.webp) · [Cable Shelf copper](cinderbank/cable-shelf-copper.webp) · [Crossing breccia](conflict/crossing-breccia.webp) | 2 Copper Ore → 1 Copper Ingot. Draw 1 Copper Ingot into 2 Wiring. |
| Carbon | [Black Bench](cinderbank/black-bench.webp) · [Sunken ledger](ilex/sunken-ledger.webp) | 1 Carbon + 1 Iron Ingot → 1 Steel. Alternatively, 1 Carbon + 1 Sulfur → 2 Cell Powder. |
| Silica Sand | [Foam Glass strand](tidemark/foam-glass-strand.webp) · [Filter court bars](ilex/filter-court-bars.webp) | 2 Silica Sand → 1 Glass. |
| Sulfur | [Saffron chimneys](cinderbank/saffron-chimneys.webp) | 1 Sulfur + 1 Carbon → 2 Cell Powder. For 2 Polymer, combine 1 Sulfur with 2 Resin. |
| Ice | [Coldchain ice](tidemark/coldchain-ice.webp) · [Watch blue vault](conflict/watch-blue-vault.webp) | 2 Ice → 1 Coolant. At the hand crafting step, 1 Coolant + 1 Resin → 2 Healing Draughts. |

## Proposed finds

- **Terrace salt** · [Glass Run terraces](haven/glass-run-terraces.webp) — Gather loose cubes from abandoned pools for a salt reference sample. Survey crews could compare the crust left by different pools.
- **Orchard jade** · [Orchard thunderstone](ilex/orchard-thunderstone.webp) — Polish loose river stones into green inlays for transit signs. The dark rind could frame a route emblem.
- **Column stone** · [Scree bells](conflict/scree-bells.webp) — Recover fallen lengths for trail edging. A short upright block could hold a survey mark at a scree crossing.

These three proposals have no node, yield, grade or recipe. A yellow sulfur crystal still yields Sulfur. Only the violet prism studies in this guide represent the inventory item Crystal.
