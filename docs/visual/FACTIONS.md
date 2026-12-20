# Sunward Divide • The three factions

[World bible](WORLD_BIBLE.md) · [UI](UI_DESIGN_SYSTEM.md) · [Production roadmap](ART_ROADMAP.md)

These are approved creative identities. Storage IDs follow the Phase 34 proposal in [faction implementation #120](https://github.com/stevenholder/space_adventure/issues/120). Keep existing storage keys stable. Every faction has pilots, surveyors, builders, traders and fighters.

| Short label | Storage ID | Home | Swatch | 16 px mark | Gate silhouette |
|---|---|---|---|---|---|
| Compact | `compact` | Tidemark | Cobalt #2458B8 | Solid lintel over arch | Flat and broad |
| League | `league` | Cinderbank | Vermilion #BC442B | Twin rising slashes | Diagonal truss |
| Assembly | `assembly` | Ilex | Jade #17664F | Ring and central dot | Repeated circular ribs |

The hostile minor raiders use `pirates`. The zone layout values `scrap` and `colony` select building skins only. Never use them as allegiance IDs. See [VIS-09](https://github.com/stevenholder/space_adventure/issues/150#issuecomment-7892521252) for marker geometry and capture states.

## The Breakwater Compact

![Compact rescue officer, armored rover and coastal floodgate](reference/breakwater.webp)

*No one is left adrift.*

Rescue fleets built the first harbors on Tidemark. Coastal districts now elect a confederation that regards reliable shelter and open evacuation routes as public obligations. Its officers will hold a gate through a storm. They can also turn a temporary checkpoint into a permanent one.

- **Read from a distance.** Square shoulders, padded flotation collar, broad amber visor. Storm shutters, heavy lintels and paired beacons. Closed six-wheel rescue cab with a wraparound bumper and winch.
- **At arm's length.** Flotation seams, sealed access panels, safety rope, white registration blocks. Rescue yellow marks things a gloved hand can grab.
- **Dispatch voice.** “Two crews are still outside the wall. Keep the east gate powered.”
- **At the relay.** Hold the landing ground for medical evacuation. Opponents fear that emergency searches will become a blockade.

## The Kiln League

![League convoy scout, cargo buggy and ore conveyor](reference/kiln.webp)

*What we build, we own.*

Cinderbank's independent foundries pooled their transport fleets to break a shipping monopoly. Yard delegates still negotiate every shared route. A repair crew can improvise a bridge overnight, then demand a toll its neighbors cannot pay.

- **Read from a distance.** Wedge visor, sloping shoulder plate and diagonal braces. Sawtooth workshops, ore conveyors and exposed triangular frames. Open cargo cage with strapped loads.
- **At arm's length.** Canvas joints, replaceable plate edges, tool rolls, stamped lots and visible welds. Paint the twin slashes across the load-bearing member.
- **Dispatch voice.** “Three loads of plate are waiting. Clear the crossing and we'll fix it by dawn.”
- **At the relay.** Keep ore moving and sell locally. Opponents worry that a single yard will set every freight price.

## The Canopy Assembly

![Assembly field surveyor, sensor rover and elevated research station](reference/canopy.webp)

*The future must remain habitable.*

Survey teams and farming settlements on Ilex formed regional councils around shared watersheds. They will spend years restoring one basin. They also decide who can see the survey data that justified closing it.

- **Read from a distance.** Dome helmet, overlapping curved shells and a circular sensor. Elevated walkways, ring portals and wide canopy roofs. Enclosed survey cab with wheel fairings.
- **At arm's length.** Plum visor, pale woven seals, ceramic sample pods and calibration marks. Keep the ring smooth and closed around the dot to distinguish it from the game's broken ring.
- **Dispatch voice.** “The lower wells changed color. Bring a sealed sample before the pumps restart.”
- **At the relay.** Protect the survey station and control extraction. Opponents suspect an attempt to monopolize a discovery.

## Contested outpost kit

Home bases carry structural identity. A captured neutral outpost keeps its foundations, cover and collision. Swap the pole flag, gate plaque, market sign, spawn beacon face and map mark together when ownership changes. Provide neutral, contested and unknown variants. Leave the neutral starter and legacy raider skins intact. Check silhouette in grayscale and at dusk.

Three-faction control belongs to the faction. Guilds and parties are social groups. Show the current cost and cooldown before switching allegiance. On contested ground, warn unaffiliated crews that all three can be hostile. Derive hostility from game state. Friendly fire remains possible. Defer declarations of war and player-base assaults per the later roadmap decision.

Minor groups can share base parts and add a trade placard. Start with the miners' union, traders' league, mercenaries, salvagers, scientists and pirates as story leads. Keep their standing and affiliations independent of visual color.
