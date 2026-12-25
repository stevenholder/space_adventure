# Sunward Divide • UI design system

[Brand](BRAND_GUIDE.md) · [Faction marks](FACTIONS.md) · [Gameplay view](reference/frontier.webp) · [Menu](reference/main-menu.webp)

The player should know what they can do, what it costs and what changed. Carry the existing Scrapyard Comic contrast and amber emphasis into quieter panels with simpler edges. Retain real Godot controls, input bindings and game state. Values below are proposed visual targets for a first review at 1080p.

## Tokens

| Role | Color | Use |
|---|---|---|
| Ink | #10131A | Outline, text on amber |
| Slate | #1B2029 | Panel surface, start at 92% opacity |
| Steel | #2A3140 | Raised row, field and trough |
| Cream | #E8E2D0 | Main in-game text |
| Dust | #9AA08E | Supporting copy on dark surfaces |
| Amber | #FFAE19 | Primary action, selection, credits |
| Danger | #FF4A3D | Damage, destructive action, hazard |
| Shield | #3FC1FF | Shield and energy |
| Good | #7FD18A | Confirmed gain or completion |

Use the brighter brand ivory for menu lettering. Keep item rarity bands and quality text distinct from faction swatches. Give each category a shape or a word. Use a currency symbol or CR next to every price.

- **Type.** Try 32 px screen headings, 22 px section titles, 18 px body, 16 px secondary and 28 px primary counters. Keep the condensed display face for short headings. Use an existing readable body face with tabular numbers where available. Expand 10–11 px recipe details first.
- **Space.** Start with 8 px steps, 4 px fine spacing, 16 px panel inset, 24 px between groups and 32 px safe margin. Use 40 px action rows. Allow reflow and scroll before shrinking type.
- **Feedback.** Idle uses steel. Hover adds a light edge. Keyboard focus adds an outward double outline. Selected uses an amber tab and a pointer. Pressed adds an inset. Disabled keeps a readable reason. Pending retains the item and suppresses duplicate sends. On refusal restore focus and show the server's reason.
- **Contrast.** Aim for at least 4.5 to 1 for body text against the final composited background. Use a stronger backplate where needed. Pair good and bad deltas with signs and labels. Test grayscale and bright sky behind every overlay.

## HUD placement

Use [HUD V3 and the pilot views](../art-direction/flight/README.md) for visual hierarchy. Compact is the default. Offer Minimal and Expanded independently of inventory density. Let players collapse the objective tracker separately. During exploration, fade secondary information while keeping vitals, the reticle, active interactions and selected equipment readable. Retain adaptive brightness, manual override, independent reticle brightness and reduced motion. Use the production slots, bindings and vitals below even where the paintings simplify them.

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
