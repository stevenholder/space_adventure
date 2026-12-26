# Sunward Divide • UI design system

[Brand](BRAND_GUIDE.md) · [Faction marks](FACTIONS.md) · [Gameplay view](reference/frontier.webp) · [Menu](reference/main-menu.webp)

The player should know what they can do, what it costs and what changed. Carry the existing Scrapyard Comic contrast and amber emphasis into quieter panels with simpler edges. Retain real Godot controls, input bindings and game state. GameUI.cs defines the shared palette and reusable controls. Review at 1080p and at smaller window sizes.

## Tokens

| Role | Color | Use |
|---|---|---|
| Ink | #091422 | Panel base, text on amber |
| Slate | #122537 | Raised row and field |
| Steel | #30465D | Trough and keycap |
| Edge | #3D5871 | Dividers and outlines |
| Cream | #F4F8FF | Main in-game text |
| Dust | #C1CEDE | Supporting copy |
| Amber | #FFCA78 | Primary action, selection, credits |
| Danger | #FF4A3D | Damage and hazards |
| Short | #FFAC94 | Low health and missing materials |
| Shield | #80DCFF | Information and progress |
| Good | #94EDC4 | Confirmed gain or completion |

Use the brighter brand ivory for menu lettering. Keep item rarity bands and quality text distinct from faction swatches. Give each category a shape or a word. Use a currency symbol or CR next to every price.

- **Type.** Try 32 px screen headings, 22 px section titles, 18 px body, 16 px secondary and 28 px primary counters. Keep the condensed display face for short headings. Use an existing readable body face with tabular numbers where available.
- **Space.** Start with 8 px steps, 4 px fine spacing, 16 px panel inset, 24 px between groups and 32 px safe margin. Use 40 px action rows. Allow reflow and scroll before shrinking type.
- **Feedback.** Idle uses steel. Hover adds a light edge. Keyboard focus adds an outward double outline. Selected uses an amber tab and a pointer. Pressed adds an inset. Disabled keeps a readable reason. Pending retains the item and suppresses duplicate sends. On refusal restore focus and show the server's reason.
- **Contrast.** Aim for at least 4.5 to 1 for body text against the final composited background. Use a stronger backplate where needed. Pair good and bad deltas with signs and labels. Test grayscale and bright sky behind every overlay.

## HUD placement

Keep ally circles, enemy triangles and neutral squares consistent across
the map, compass, health bars and settings legend. Alternate team colors
pair blue with gold or mint with violet. Faction emblems keep their own
colors. Preview each crosshair on light and dark fields with the same
outlined strokes used in play. Preserve the weapon's spread and fade.

Use [HUD V3 and the pilot views](../art-direction/flight/README.md) for visual hierarchy. Expanded preserves the original readouts. Compact removes secondary guidance while retaining vitals, reload prompts and the next step. Both layouts use the player's objective side, side inset and bottom margin. Keep the aiming point fixed and avoid covering the quick slots. Review at 75–150% interface scale and 90–125% text size. Check long names with their status on a separate line. Use the production slots, bindings and vitals below even where the paintings simplify them.

| Region | Normal use | Conflict rule |
|---|---|---|
| Top center | Compass and bearing | Collapse crowded labels around the active bearing |
| Upper right | Security status, current First Steps action | Keep danger and safe-zone changes visible, move details to journal |
| Center | Thin reticle and interaction prompt below it | Preserve sight picture, use current spread and aimed state |
| Below compass | Capture progress with owner mark and contest text | Move routine announcements below active capture |
| Lower left | Health and shield with distinct glyphs and values | Keep visible during inventory actions |
| Lower center | Ten slots, bound keys, selected border and count | Use actual mappings, hide zero counts for empty slots |
| Lower right | Magazine, reserve, weapon and carry warning | Show cargo guidance before the player becomes pinned |

Show one primary objective with stage count, current verb and location. Allow expansion to the existing checklist. Preserve completion logic. The illustrated hotbar numbers are placeholders.

## Screen decisions

| Screen | First decision | Required states |
|---|---|---|
| Inventory | What can I carry or equip? | Empty, selected, worn, broken, heavy, pinned, shared cargo warning |
| Crafting | What am I missing? | Need/have, station, skill, grade, quantity and time together. Open dependency tree without losing selection |
| Machine | Where does the output go? | Input chest → active job → output chest. Distinguish idle, unlinked, missing input, running and blocked output. Preserve links and queue position on refresh |
| Gunsmith | Is the swap worth it? | Fitted and preview labels, changed stats first, signed deltas, ammo and explicit Swap or Strip. Show costs beside the selected part |
| Downed | Who is helping and how much time remains? | Bleed, crawl, revive progress and local loss rule. Keep hands visible. Separate revive and execute by label, binding and hold feedback |
| Recruiter | What changes when I join? | Current standing, switching penalty, cooldown, confirm and cancel. Source all numbers from gameplay |
| Market | Who controls this stock? | Owner glyph, local stock, price, total, refresh, out-of-stock reason and confirmation |

For material icons use the silhouette first, then one material cue. Ore is irregular, ingot beveled, plate stacked, circuit traced. Keep count in the lower corner and grade separate. Review icons at 24 and 48 px. A missing icon must retain an accessible full item name.

## In-engine review

Capture 1280×720 and 1920×1080 plus one ultrawide view. Check a remapped key, longest item label, empty bag, full queue, selected optic, hostile outpost, revive and server rejection. Tab through the active panel and return focus to the opener on close. Test that clicking through a panel cannot fire a weapon. Compare under direct sun and in deep shade. Attach the build SHA and label mocked states.
