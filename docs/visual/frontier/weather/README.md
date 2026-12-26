# Changing skies • Contested Frontier

[Open the offline atlas](index.html) · [Weather and lighting records](conditions.json) · [Habitat guide](../ecology/README.md) · [Build contract](../../../FRONTIER.md)

Open the HTML from a checkout. Drag the Haven Lock clock, choose a destination and compare local time and solar altitude across 42 ground nodes and 388 sites. The four planet maps are fixed snapshots. Choose a map time to move the clock. Each region has a painted comparison, a terrain light study and a weather sequence.

**Status** — Art direction and proposed implementation. At `c57839e0`, [WorldLook.Sunlight](../../../../client/godot/Game/WorldLook.cs) maintains a minimum solar height of about 25° in full atmosphere. [SolarSystem](../../../../client/godot/Game/SolarSystem.cs) supplies the light vector. The current surface renderer therefore cannot reproduce these nights. Keep other planets and the current build order intact. Treat images as visual references only.

## First pass at Stillwater

1. Lock the camera on the [lake approach](../routes/sheets/C10-X1.webp). Hold weather clear and capture local 06:00, 12:00, 18:00 and 00:00. Those correspond to 02:00, 08:00, 14:00 and 20:00 at Haven Lock. Maintain the three suspended monolith silhouettes and both ends of the bridge. Use the crossing layout for all dimensions.
2. Hold the hour near sunrise. Run [lake fog](front-lake.webp) from warning through clearing. Fog starts in sheltered water, lifts into ribbons and disperses in the wind. Keep the deck and rail lights distinct from their reflections. Check from a driver seat, under the span and on the opposing bank.
3. Repeat through [habitat-12](../ecology/maps/habitat-12.webp). Let damp air hug the eastern shore, wind show in central sailgrass and isolated snow blow off the high western rock. Tie water sounds, active wildlife and grass direction to the same local state. Let passing traffic interrupt the soundscape independently.
4. Compare a dry midday convoy with the same run after dark. A road edge, a vehicle silhouette, a player and an objective must stay distinguishable on both banks. Check low graphics, reduced flashes, reconnect, late join and a trip through the atmosphere. Log shortest landmark recognition distance, frame time and disagreements between clients. Verify no local effect changes authoritative visibility, collision, ford depth or traction.

## One clock around a sphere

Use **100 real minutes per solar day** as a tuning proposal. This gives a full local hour every 250 seconds and shifts the light for players returning at the same real time tomorrow. Keep the period configurable. Use a shared server epoch and monotonically advancing synchronized time, including across travel, reconnects and restarts. Smooth small clock corrections. A client starting late should join the current phase.

For the initial equinox study, let H be hours at longitude zero and λ be east longitude in degrees. Local solar time is `wrap24(H + λ / 15)`. The subsolar longitude is `15 × (12 − H)` degrees. Use the frontier direction convention in [plan.go](../../../../server/internal/frontier/plan.go) with that longitude and zero latitude. At a site with outward unit normal U and sun direction S, altitude is `asin(clamp(dot(U,S), −1, 1))`. Longitude wraps at ±180°. At the exact poles use the vector calculation and avoid constructing directions from an undefined longitude.

| Haven Lock | Red Trestle | Rainwell | Stillwater | Global light |
| --- | --- | --- | --- | --- |
| 00:00 | 08:00 | 16:00 | 04:00 | [Midnight](clock-0.webp) |
| 06:00 | 14:00 | 22:00 | 10:00 | [Dawn](clock-6.webp) |
| 12:00 | 20:00 | 04:00 | 16:00 | [Noon](clock-12.webp) |
| 18:00 | 02:00 | 10:00 | 22:00 | [Dusk](clock-18.webp) |

Treat ±6° as the initial twilight band. Use rising or falling altitude to distinguish dawn and dusk. Blend continuously, with longer twilight near the poles. No seasonal tilt is assumed. Keep sky, water highlights, shadow direction, cloud lighting and night emission on one vector. Suppress direct sunlight below the horizon and keep a cool diffuse floor. Avoid a second sun by coordinating the existing star billboard with the atmosphere. Test a Frontier-only visual rotation in the ground and orbital presentation together. Resolve the apparent star direction during ascent before enabling the cycle. Leave simulation coordinates, orbital travel and other worlds unchanged.

## Twelve regional studies

Read paintings from top left to bottom right as dawn, noon, dusk and night. They are approximate visual comparisons. Landmarks, sky bodies and camera details can vary. Weather is illustrated at selected hours and can occur independently. The lighting maps show 07:00, 12:00, 17:00 and midnight at the ecology sample centre to expose slope differences. Regional samples can lie outside the named combat site.

| Painted comparison | Weather sequence | Terrain exposure |
| --- | --- | --- |
| [Wind over the grass](sky-steppe.webp) | [Gust line](front-steppe.webp) | [Light map](light-steppe.webp) |
| [Mist on the outlet](sky-lake.webp) | [Lake fog](front-lake.webp) | [Light map](light-lake.webp) |
| [Snow caught in spruce](sky-timber.webp) | [Snow release](front-timber.webp) | [Light map](light-timber.webp) |
| [Cloud at the saddle](sky-alpine.webp) | [Ridge squall](front-alpine.webp) | [Light map](light-alpine.webp) |
| [Light across Crown Ice](sky-polar.webp) | [Blowing ice](front-polar.webp) | [Light map](light-polar.webp) |
| [Heat on basalt](sky-dry.webp) | [Dust front](front-dry.webp) | [Light map](light-dry.webp) |
| [Rain on salt](sky-wash.webp) | [Runoff shower](front-wash.webp) | [Light map](light-wash.webp) |
| [Rain under the canopy](sky-forest.webp) | [Canopy downpour](front-forest.webp) | [Light map](light-forest.webp) |
| [Haze through the reeds](sky-marsh.webp) | [Channel squall](front-marsh.webp) | [Light map](light-marsh.webp) |
| [Spray on the shelf](sky-coast.webp) | [Sea fret](front-coast.webp) | [Light map](light-coast.webp) |
| [Cloud over the colony](sky-island.webp) | [Passing drizzle](front-island.webp) | [Light map](light-island.webp) |
| [A squall beyond the buoy](sky-sea.webp) | [Offshore storm](front-sea.webp) | [Light map](light-sea.webp) |

## Weather implementation

Use the regional ID to join [conditions](conditions.json) with [communities](../ecology/communities.json). Time fields describe light and materials. Event, warning, peak and recovery describe a possible weather pass. The sound and readability fields specify a cue and a landmark to preserve.

- Start with a reproducible regional front. Share seed, start time, motion, extent and intensity across clients. Blend in planet coordinates across tile seams, the date line and faction borders. Sample the same field for clouds, wind, particles, ripples and ambient sound. Use local terrain and vegetation to shape the response.
- As an initial test, allow 60 seconds of warning, 120 seconds of peak conditions and 90 seconds of clearing. Vary spacing independently from daylight. Preserve long clear windows. Use a humid onshore flow for canopy rain, falling moisture across the high ridge, then dry lee gusts over basalt. Sample the player's local shelter for throughfall and sound. Do not synchronize storms across unrelated regions.
- Separate long-range cloud and haze from short-range spray, seeds, snow and rain. Mask overhead weather inside buildings, caves and covered stations. Use stable particle budgets, a shared low-cost distance haze and optional detail close to the camera. Scale particle counts and reflection quality without removing cover or changing competitive sightlines. Avoid rapid lightning flashes, camera shake and full-screen refractive distortion. Offer a steady light cue and directional sound with captions.
- Keep the first pass cosmetic. No flood, damage, ice crossing, stealth bonus, resource change or hazard is authorized by these sheets. Any later gameplay consequence needs authoritative state and explicit design review.

## Map limits and refresh

These are schematic previews using the [ecology survey](../ecology/survey.go.txt) from `e06f2a65`, with 3 m local samples and a 0.1° world grid. North is up. Night colours lift dark terrain for print. The local light maps estimate slope lighting and short terrain shadows within the tile. They omit buildings, tree shadows, lamps, cloud occlusion, atmospheric scattering and off-map blockers. The ocean and ice can appear nearly uniform. The global maps show direct-light potential without terrain shadows.

The three weather frames move an example band **from west to east**. Cyan shows relative effect emphasis. Sand masks sampled road and pad beds to highlight route clearance. Actual effects should feather across them. The mask uses approximate plant density, local shelter, elevation or water depending on the effect. It is a design overlay, with no measured wind, hydrology or visibility prediction. Verify bridges and sheltered spaces separately in engine.

To refresh, reproduce the ecology scratch grids using the [survey instructions](../ecology/README.md). From this directory with Node and Sharp available run `node draw.cjs SCRATCH_DIRECTORY`, `node gallery.cjs` and `node check.cjs`. Preserve the ecology index order. Paintings are authored separately. Run `node verify.cjs` from the parent directory after editing handoff links.
