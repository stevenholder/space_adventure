# Frontier field kit

[Open the comparison gallery](index.html) · [Palette and wardrobe notes](identity.json) · [Catalog references](references.json) · [Faction bible](../../FACTIONS.md) · [Art bible](../../ART_BIBLE.md)

Use the gallery in a checkout. Filter by role and compare the same silhouette across all three communities. Open the recognition test for twelve unlabelled costume studies in random order. Try greyscale and dim light before colour. The light controls are visual approximations. Confirm actual readability in Godot.

## Field references

| Study | Breakwater Compact | Kiln League | Canopy Assembly |
| --- | --- | --- | --- |
| Recognition card | [Lintel and arch](identity-C.webp) | [Twin slashes](identity-L.webp) | [Ring and dot](identity-A.webp) |
| Civilian clothing | [Harbour workers](kit-C-civil.webp) | [Foundry shift](kit-L-civil.webp) | [Garden market](kit-A-civil.webp) |
| Military uniform | [Harbour watch](kit-C-uniform.webp) | [Shift marshal](kit-L-uniform.webp) | [Field officer](kit-A-uniform.webp) |
| Light armor | [Rescue scout](kit-C-scout.webp) | [Road scout](kit-L-scout.webp) | [Marsh scout](kit-A-scout.webp) |
| Heavy armor | [Floodgate guard](kit-C-heavy.webp) | [Works guard](kit-L-heavy.webp) | [Vault guard](kit-A-heavy.webp) |
| Weapon finishes | [Paired blocks](kit-C-arms.webp) | [Rising slashes](kit-L-arms.webp) | [Ceramic band](kit-A-arms.webp) |
| Equipment | [Dry bag](kit-C-gear.webp) | [Repair roll](kit-L-gear.webp) | [Sample carrier](kit-A-gear.webp) |

## What should read first

- **Compact** — Read the broad horizontal collar at distance, paired white squares on the back at medium range and yellow glove pulls up close. Use the official cobalt #2458B8. A market vendor can share the stitching without looking like a guard.
- **League** — Read a sloping shoulder and wedge brow first. A diagonal canvas closure crosses the jacket. Two parallel slashes rise together on a replaceable tag in vermilion #BC442B. Put wear on cuffs and edges. Avoid a single stripe that could be mistaken for either of the other factions.
- **Assembly** — Carry the rounded rain yoke into overlapping pack covers. A closed ring with an isolated centre dot repeats across shoulder and bag. Jade #17664F and plum glass distinguish it from the pale manufacturer finish. Preserve the closed outline when reducing detail.

The first palette swatch is canonical. Other tones, glyph sketches, clothing cuts and coverings are suggestions. The approved marks and game state take precedence. A civilian's home, the maker of a tool, the owner of a weapon and a character's hostility can all differ. Keep the neutral starter and legacy raiders intact. Do not change access, hostility or combat rules based on a costume.

## Implementation order

1. Start with [V2 bodies](../../../art-direction/Colonist-Lineup-v2/Compare.html) and the [layer guide](../../../art-direction/Colonist-Layers-v1/Compare.html). Compare the same adult on foot, crouching, carrying a case and seated in a rover. Keep the undersuit visible at flexible joints. Civilian outerwear and military jacket shapes are wardrobe proposals. No additional equip slot is assumed.
2. Fit the appropriate existing digital undersuit. Keep approved [light and medium armor](../../../art-direction/Combat-Armor-v1/Approved.md) and [standard heavy V2 B](../../../art-direction/Combat-Armor-v2/Approved.md) intact. The character paintings explore full visual families and can exaggerate panels or coverage. For first implementation use removable identifiers on compatible outer layers and carrying gear. Preserve base colors, materials, protected area, collision, weight and resistance. Never bake a pack into the chest mesh.
3. Resolve [items.json](../../../../server/data/items.json) at build time. The Scout and Bulwark references map to head, chest, legs, hands and feet. Check the back slot after changing chest pieces. Keep the three [pack sizes](../../../art-direction/Frontier-Backpacks-v4/Approved.md) visually distinct. Shown work cases and pouches do not grant storage. The medkit is a consumable.
4. The four weapon finish studies use the existing fictional game meshes at independent scales. Each is an alternative for one primary slot, including the Pocket Pulser. The colour bands illustrate service identity. Preserve the original manufacturer, grip placement, first-person framing and HUD. Keep scanner, drill and pack on their own slots. A visual finish creates no new weapon, attachment or stat.
5. At [Buoy](../routines/maps/C10.webp), have a mill courier meet a uniformed guard and a light scout beside the medical truck. Compare against [Sinter](../routines/maps/L10.webp) and [Seed](../routines/maps/A10.webp) at the same distance. Check the back as the crew boards, then watch the same worker step off. Keep clothing identity through [shift changes](../routines/README.md), travel and vehicle handoffs.

## Acceptance and refresh

Review at 5, 20 and 50 m as test distances. Record mistaken faction, mistaken role and viewing direction separately. Hide the pack, remove the helmet and cover the chest with a parcel in successive passes. A second cue should survive. Repeat in [fog, rain and darkness](../weather/README.md). Check readable differences on both body builds, seated clipping, wrist alignment and tool access. The gallery test does not establish a player recognition rate.

All illustrations are documentation references only. Never import the paintings as game textures or use them as generation inputs. To rebuild the cards, weapon renders and offline gallery run `node cards.cjs`, `node finishes.cjs`, `node gallery.cjs` and `node check.cjs` here with Sharp and @gltf-transform/core available. The finish renderer reuses the [fleet projector](../fleets/project.cjs) and existing models without changing assets. The costume and gear paintings are separate WebPs.
