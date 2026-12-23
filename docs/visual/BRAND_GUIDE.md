# Sunward Divide • Brand guide

[Art bible](ART_BIBLE.md) · [UI](UI_DESIGN_SYSTEM.md)

![Hybrid D emblem and lettering in the approved sunrise menu concept](reference/main-menu.webp)

## Identity

Use **Sunward Divide** in prose and **SUNWARD DIVIDE** in display art. The name is a working title. Commercial clearance and any technical rename are separate decisions.

The first image of the game should promise a journey with other people. Two explorers share a ridge, a crew transport climbs above a settlement, and three distant objects hang motionless against the sky. Show enough activity to suggest a living frontier. Leave the origin of the objects open.

## Hybrid D

Combine the broken ivory ring and amber four-point star of The Rift with the squared, upright Dawnlight lettering. Two opposed cuts along the rising diagonal interrupt the circle. Keep the center open around the star. The ring can mean known space or a boundary that people cross together. No faction owns this symbol.

| Use | Layout |
|---|---|
| Main menu and key art | Ring centered above broad ivory SUNWARD and smaller widely spaced amber DIVIDE |
| Launcher header | Symbol on the left, two-line title on the right, optically aligned |
| App tile and loading indicator | Symbol alone on midnight, star upright |
| One-color stencil | One solid ink, open gaps at both breaks, separate center star |

Proposed reconstruction rules for the first vector proof: use a square emblem box, ring diameter roughly one third of the full title width, and clear space of at least one quarter ring diameter around the lockup. Match the menu silhouette first. Test at 16, 32, 64 and 256 px. Thicken the breaks for tiny sizes if necessary. Never stretch the circle, add bevels or place a bright cloud behind the lettering.

## Master colors

| Token | sRGB | Use |
|---|---|---|
| Midnight | #0B1522 | Background and sky scrim |
| Solar Amber | #FFAE19 | Star, DIVIDE, primary action |
| Starlight | #F4EFDD | Ring, SUNWARD, display text |
| Reactor Cyan | #3FC1FF | Powered equipment and energy feedback |

Use the lettering as drawn artwork. The concept does not supply a font license or a vector master. Keep the existing UI typefaces for the first implementation and test spacing against the actual strings. Restrict decorative capitals to headings and short commands.

## Menu production brief

Keep title and actionable controls in the left third. Feather a dark scrim behind them. Preserve the sunrise and crew silhouettes on the right at 16:9, then test 16:10 and ultrawide crops. On narrow views, crop the landscape independently of controls. Play gets initial focus. Route Play, Characters, Settings and Quit through supported client actions and preserve launcher authentication.

Rebuild title, controls and scenery as separate layers. Start with a still background. Later, try one distant departure and subtle vegetation motion, with a static option. Never animate text under the cursor. For storefront crops keep the ring, both words and one focal subject visible. Do not bake the menu into promotional art.

**Website (#228).** `server/internal/web/site/` follows the Dawn direction: the sunrise key art behind a midnight scrim, amber actions, Staatliches for headings, Barlow for body text. The first vector lockup is `site/img/logo.svg` (the launcher's SUNWARD lettering, a drawn DIVIDE and the emblem); `site/favicon.svg` is the thicker small-size emblem. Label concept art as concept art, and describe worlds that are not built as planned. Embedded art and fonts are cached for a day: a changed image needs a new file name. Raise `?v=` on the stylesheet and script links when either file changes.

**Future masters** — editable vector lockup and emblem, monochrome versions, transparent exports, icon previews, independent background and documented source permissions. The reference above is a composite concept.
