# Living Frontier • Wildlife and vegetation

[Daylight and weather studies](../weather/index.html) share the twelve community IDs. Use the [regional cues](../weather/conditions.json) for shelter, sound and recovery after a weather front.

[Offline field guide](index.html) · [Planet map](planet.webp) · [Community records](communities.json) · [Site survey](survey.json) · [Build contract](../../../FRONTIER.md)

Open the HTML locally. Select a community for a landscape, animal portrait, botanical detail and north-up survey. The site browser includes every mapped wildlife clearing and all six southern expedition sites. Filter by any community present, including minority patches. Site cards link to the original plan and route.

The twelve communities are proposed art and behavior families. The server currently places nine tree or large plant kinds and five rock kinds. Use the live server plan for transforms, solids and water. Preserve existing kind numbers and collision sizes. The studies add no runtime species, spawning rules, resource rewards or gameplay changes. Use the paintings for visual review only, as specified in the build contract.

## First playable walk

1. On the [Sailbank track](../routes/sheets/C2-C10.webp), stop near the two turns at 242 and 258 m. Contrast the service pump with seed birds picking through [habitat-23](maps/habitat-23.webp). Give the birds a short hop to a nearby pine when a truck starts up. Leave a quiet interval before the first call.
2. On [Buoy to Stillwater](../routes/sheets/C10-X1.webp), take the turn at 553 m. Keep the adjacent wreck path clear. At [habitat-12](maps/habitat-12.webp), the survey spans 32% uplands, 31% lake, 19% frostwood and 18% scree. Use [sailgrass and copperharts](life-steppe.webp) on the open central bench. Put [paddleback signs](life-lake.webp) on the eastern shore and a single distant bird call up the western slope. Reserve the steepest rock for silhouettes. Avoid crowding four encounters into one clearing.
3. Compare a quiet walk, a convoy and an intercepted delivery. On approach, show grazers feeding with a lookout. Engine noise turns heads before the herd withdraws toward verified cover. Repeated shots extend the quiet interval. When activity subsides, restore birds before grazers. Follow the actual disturbance near the player. A distant stock change alone should leave the herd undisturbed.
4. Repeat from the opposite bank, at night and with low foliage detail. Check the player can still read the trail, see the bridge deck, hear nearby traffic and distinguish tracks from loot. Record frame time, visible animal count, longest silent stretch and escape failures. Compare two clients during a convoy and after rejoining.

## Field key

| Community | Survey | Animal and plant | Where to look |
| --- | --- | --- | --- |
| Sailgrass uplands | [Map](maps/steppe.webp) | [Copperhart and violet sailgrass](life-steppe.webp) | Sunny breaks between pine stands |
| Lakes and feeder streams | [Map](maps/lake.webp) | [Paddleback and curlleaf](life-lake.webp) | Gravel mouths, still margins and connected water |
| Frostwood | [Map](maps/timber.webp) | [Tuftcat and lantern lichen](life-timber.webp) | Spruce hollows and cold passes |
| High scree | [Map](maps/alpine.webp) | [Crescent ram and sun cushion](life-alpine.webp) | Sheltered ledges above the trees |
| Polar ice | [Map](maps/polar.webp) | [Snow hauler and copper rosette](life-polar.webp) | Sparse thaw seams beside exposed rock |
| Red basin | [Map](maps/dry.webp) | [Banner monitor and star column](life-dry.webp) | Broken terrace toes and acacia shade |
| Seasonal washes | [Map](maps/wash.webp) | [Glass ear and beadwort](life-wash.webp) | Silt benches above dry channels |
| Rain canopy | [Map](maps/forest.webp) | [Ember glider and spiral cup](life-forest.webp) | Branch forks beside crown gaps |
| Delta and salt marsh | [Map](maps/marsh.webp) | [Coral spoon and bronze reed](life-marsh.webp) | Mud benches between mangrove roots |
| Surf shelf | [Map](maps/coast.webp) | [Twinfin and ribbon kelp](life-coast.webp) | Rock ramps and sheltered pools |
| Southern islands | [Map](maps/island.webp) | [Forkwing and silver mat](life-island.webp) | Dry margins beyond operating areas |
| Open ocean | [Map](maps/sea.webp) | [Lantern ray and driftlace](life-sea.webp) | Deep water and current lines |

## Reading the survey

The survey uses the frontier generator at `e06f2a65`. The planet uses a 0.1° longitude and latitude grid. Polar areas appear enlarged. A local sheet covers 768 m square with samples every 3 m. Rings mark survey centres. The local background uses analytic ground and water, plus the generator's road and pad beds. Dots and squares project actual generated plants and rocks onto the local tangent plane. The sidebar lists the five most common solids. The JSON retains every kind and every habitat share. Blue water and cream beds can cover the underlying habitat colour. Narrow channels and bridge decks need an in-engine check.

The [survey source](survey.go.txt) assigns editorial colours from the generator's coast, lake, stream, dry channel, elevation, polar, frost, wet and red fields. Screening order matters where conditions overlap. A shoreline pixel can represent water or dry bank. These are coarse choices for art direction. Keep the continuous fields for blending. The largest patch, the centre and a safe spawn can be three different places.

- Join by site ID. Latitude and longitude are degrees. The study key describes the centre or a selected example. Split gives percentages of the entire frame. Land percentage includes prepared surfaces. Check the actual microhabitat before using any species. A broad forest view does not guarantee a connected glide route.
- Use the existing [flora catalog](../../../../server/data/frontier/flora.json) for shared solids. Kit IDs in the community records suggest compatible visual anchors. Keep detail plants cosmetic by default. Place them in irregular patches following light, slope, moisture and substrate. Thin one family into the next over several clumps. Let climate cross faction borders. Keep violet sails on sunny edges and avoid painting continuous flower carpets.
- At the six southern sites only about 3.4% of a frame is land, including pads. Protect every approach and work area. Prefer offshore feeding flights where nesting space fails. A low flyover, a feather or a distant call is enough. The island painting imagines a larger colony than the current pads can support.
- Hold the current limits in [flora.go](../../../../server/internal/frontier/flora.go). Its bed clearances include 3.5 m for ordinary trees, 9 m for canopy and 2.5 m plus maximum radius for rocks. Preserve the bridge exclusion of half deck width plus 5 m from the span line. Keep decorative cover out of doors, sight corridors, capture pads, ladders, vehicle bays and emergency exits. Respect authored town layouts.

## Proposed behavior and cost

Use the community records for adult scale, group size, plant growth, daily activity, field signs and retreat. Pick one readable interaction per nearby patch. Leave tracks, feeding damage or sound in adjacent patches. Avoid synchronized loops by seeding site, species and time window independently. Without weather or tide simulation, use static high-water marks and a dry or wet visual variant chosen for the site.

| State | Visible behavior | Exit condition |
| --- | --- | --- |
| Feeding | Forage, groom, browse or circle within suitable habitat | Nearby motion or sound raises attention |
| Alert | Pause, orient and signal the group | Resume when quiet or withdraw if danger persists |
| Withdraw | Follow a clear escape route away from the threat | Reach cover or leave view |
| Quiet | Retain signs and occasional distant calls | A calm interval passes with a safe return route |
| Return | Scout first, then followers | Reoccupy the patch only outside direct view |

Validate a refuge before activation. Ground animals need a connected walkable path away from roads and cliffs. Aquatic animals need continuous sufficient depth and hull clearance. Gliders need two real perches and a clear arc. Avoid simulated activity where those checks fail. Keep distant silhouettes cheap, use grouped animation at middle range and reserve individual movement for nearby encounters. Preserve the same solid cover at every detail setting. Keep any consequential behavior server authoritative. Cosmetic animals must never reveal hidden opponents, block shots or vehicles, grant rewards or affect capture.

## Rebuild

Use the server's Go toolchain. Set SA_TILES to an existing scratch directory. In a Go overlay JSON Replace object map the absolute virtual path server/internal/frontier/survey_test.go to the absolute path of survey.go.txt. From server run `go test -overlay=ABSOLUTE_OVERLAY_PATH -vet=off -count=1 -run TestEcologySurvey ./internal/frontier`. Keep intermediate grids and placement lists outside git.

From this directory with Node and Sharp available run `node draw.cjs SCRATCH_DIRECTORY`, `node gallery.cjs` and `node check.cjs`. Preserve community order because it indexes the binary grid. Review mixed sites and rerun the parent atlas verifier after changing links. Paintings are separately authored.
