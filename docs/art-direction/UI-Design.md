# Sunward Divide | UI design principles

## Inventory and equipment

[Inventory V8](Frontier-Inventory-v8/Approved.md) is the approved design target.

Use **B — Compact** as the default. Keep A — Comfortable and C — Expanded Storage as player preferences. Remember the density and character panel visibility independently. Changing either setting preserves inventory contents and positions.

Use a consistent cell size across containers within each view. Show occupied cells and capacity per container. Use amber for the selected item and mint for a valid destination. Indicate blocked placements with a cross as well as color. Support direct transfers, quick transfers, rotation and stack splitting.

Each backpack, belt and pouch owns its contents. Keep quantities, item positions and rotations with that specific container when players move it, unequip it or swap it. Show the weight of the loaded container. When swapping gear, return the old item to the incoming item's location. Block incompatible placements and circular storage without changing the inventory.

The character preview reflects equipped items in both the full and collapsed panels. Select the character to inspect the outfit at a larger scale. Changes in this view apply to the same inventory. Use Undo to reverse them.

[Try the interactive equipment locker](Frontier-Inventory-v8/Compare.html), [compare outfit layers](Frontier-Inventory-v8/Layers.webp) or [review the original density studies](Frontier-Inventory-v5/Overview.webp).

## Interaction interfaces

[Station interaction V2](Frontier-Interiors-v6/Comparison.webp) is the approved visual reference for all four stations.

- Use translucent graphite panels with restrained amber accents for selections and primary actions.
- Give selected physical objects a subtle outline.
- Dim the compass and hotbar during interactions. Keep health and energy visible.
- Keep primary actions and secondary controls in consistent positions. Use the player's current key bindings for prompts.
- Preview changes to performance before the player commits a modification.

## Adaptive HUD brightness

Match HUD brightness to the player's lighting conditions. Keep text, symbols, aim point and selection state readable as the world changes. Preserve layout, icon shapes, status values and color meanings across conditions.

Use the [daylight scene](Frontier-Lighting-v1/Daylight.webp) as the bright reference and [approved Blackout V2](Frontier-Lighting-v3/Revised.webp) as the dark reference. Reduce glare from bright bars and the selected slot in darkness. Against fog and snow, maintain contrast with dark backplates and a legible reticle.

### Approved lighting references

All eight [Contested Frontier scenes](Frontier-HUD-v2/Overview.webp) are approved at the F visual target. The [interactive comparison](Frontier-HUD-v2/Compare.html) opens with the approved settings. Percentages are relative to each source image. Match the resulting appearance when tuning the game on different displays.

| Condition | HUD | Reticle |
| --- | ---: | ---: |
| Daylight | 100% | 100% |
| Dusk | 83% | 91% |
| Night | 68% | 80% |
| Thunderstorm | 85% | 95% |
| Morning fog | 94% | 100% |
| Blizzard | 98% | 100% |
| Blackout | V2 as rendered | V2 as rendered |
| Gravity Bloom | 89% | 97% |

### Permanent accessibility options

- **Independent reticle brightness** lets players adjust the aim point without changing the surrounding HUD in either adaptive or manual mode.
- **Manual HUD brightness override** lets players set a fixed brightness across lighting and weather changes. Players can switch back to adaptive brightness at any time.

### Playtesting

In adaptive mode, respond gradually to sustained lighting changes. Check for pulsing during lightning flashes and when a lamp or bright tool enters view. Verify reticle contrast against both snow and dark terrain. In manual mode, verify that scene changes leave the chosen HUD brightness intact.
