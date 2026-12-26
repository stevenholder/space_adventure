# What happens between the towns

Open the [operations atlas](routines/index.html) to replay a shipment for each faction, then use the [shift and persistence notes](routines/README.md) to connect work, watch relief and freight to the same authoritative state.

Compare local light at all surface sites with the [solar clock](weather/index.html). Use the [weather sequences](weather/README.md) to test travel and animal activity in changing conditions. Keep freight and capture timing independent of cosmetic weather.

Use the [natural history guide](ecology/index.html) to choose local signs, feeding behavior and escape routes. The [ecology handoff](ecology/README.md) covers the 60 wildlife clearings and six southern sites. Test quiet travel, passing freight and recovery after a firefight.

[Trace the 466 approaches and bearings](routes/index.html) · [Roadside activity, bridges and playtest distances](routes/README.md)

[Build order and coordinates](START-HERE.md) · [Location studies](FIELD-GUIDE.md)

![Contested Frontier with local sites and southern destinations](Field.webp)

## Scale and density

The 5 km radius gives 314.16 km² and 31.42 km around the equator. Reserve 60–65% for land, roughly 188–204 km². The atlas estimates mainland area with spherical area weighting. Island footprints, ice and river widths need a terrain pass. At 1.7 m eye height the smooth horizon is about 130 m. The ground falls about 1 m below a local tangent at 100 m, 4 m at 200 m and 25 m at 500 m. Break straight streets with terraces and bends. Use high ridges, trees and buildings for long-range navigation. Keep a deliberate horizon reveal on the ascent to orbit.

The 69 truck links cover about 172 km after allowances for bends. The median link is 2.43 km, nine minutes on foot at 4.5 m/s. Test sprint at 7.5 m/s separately. Along inhabited routes aim for something to notice every 30–60 s (135–270 m) and a reachable discovery every 1–2 minutes (270–540 m). Fill quiet gaps with passing traffic, footprints, radios, distant machinery and changing resource states. Keep stretches of silence in remote regions. A route midpoint marker alone does not meet the pacing target.

Time a drive between major stops at 1–3 minutes, deployment to cover at 20–60 seconds, capital to primary front at 5–6 minutes and capital to capital at 10–12. One equatorial lap at 18 m/s takes 29 minutes before detours. Log the longest empty stretch as well as the median.

## What the dots mean

[Browse all 388 candidates](minor/index.html) by activity, access, ID or route. The [placement notes](minor/README.md) distinguish local proposals from the five existing Stillwater layouts.

The 45 strategic nodes include three orbital ports and 42 surface sites. The following 388 local candidates bring the total to **433**. The six polar and six southern destinations are included in these counts. The southern list is a locator, with longitudes in the data. The map crops the south ocean. Open Explore.html to isolate each layer. The three capitals, 12 towns, six depots, six camps, six outposts and nine crossings retain the strategic route graph.

| Layer | Sites | How they contribute |
|---|---|---|
| Civilian · yellow | 30 hamlets, 45 farms, 24 service stops | Workers and harvests feed towns. Repair crews stage along roads. |
| Industry and survey · cyan | 36 extraction sites, 18 research stations, 24 radio towers | Ore, samples, weather and convoy warnings flow toward depots. |
| Defence · coral | 36 checkpoints, 30 observation posts or bunkers | Patrols watch approaches and react to reports. Avoid compulsory tolls on every link. |
| Wilderness · green | 40 wrecks or abandoned sites, 45 caves or geological finds, 60 habitats | Salvage, rare minerals, tracks and seasonal migrations pull players off the road. |

Use `nodes` for strategic sites and `edges` for bidirectional links. `sites` entries carry latitude, longitude, category, access and `via`. A pair such as C6-C10 identifies a parent road. Project the candidate onto the fitted road and trace a grade-safe path or vehicle spur. A single ID gives the staging point for a remote expedition. No candidate creates a strategic shortcut. Check slope, flood level, line of sight, vehicle turning room, wildlife leashes, hostile spawn clearance and distance to the safe boundary before accepting any transform. These points are planning anchors, not collision-tested spawn locations. Move unsuitable candidates locally while retaining IDs, layer counts and access. Reuse a small kit of pads, sheds, canopies, masts and cover.

## Five connected layers

1. **Strategic.** Stations bring passengers and freight to their paired districts. Keep all three equally useful. Direct air supply to forward sites needs its own balance test.
2. **Regional.** Towns turn resources into supplies. Fleets move finished goods to depots. Keep a basic local source of every essential so losing a trade partner never permanently stalls a faction.
3. **Military.** Supply supports garrisons, patrols, repair and forward deployment. Use the existing server rules for hostility. Visual control and PvP protection are separate.
4. **Civilian.** Workers commute, traders restock markets, shuttles arrive and construction crews repair infrastructure. Evacuation and return trips use the same roads.
5. **Wilderness.** A herd leaves tracks around a wreck. A cave yields a survey contract. A depleted seam changes appearance until it recovers. A hidden trail offers reconnaissance without becoming a truck link.

| Region | Civilian and industrial loops | Tactical read |
|---|---|---|
| Compact | Fisheries, water treatment, hydro, shipyards and weather stations supply rescue services. Terrace farms and medical convoys feed the lake front. | Floodgates and fjords funnel trucks. Expose flank paths on the high banks. |
| League | Mines and salvage feed ore rail, foundries, fuel processing and vehicle assembly. Heavy trucks take spare parts to repair crews. | Long canyon approaches and industrial courtyards alternate. Use dry washes below the bridges. |
| Assembly | Forestry, hydroponics, conservation, biological surveys and medicine follow the watershed. Mobile labs trade samples for supplies. | Forest cover, split channels and elevated footpaths favor scouts. |

**Crown Ice.** A weather mast leads to a lost expedition, an ice lab, a crevasse cave, a core drill and a radar bunker. Reserve rare deposits, weather hazards and a high-risk ice traverse. Recon flights can use the pole without controlling it.

**Southern ocean.** At 60° S, an island market, offshore rig, airstrip, sunken tug, coastal watch and tide lab form an optional shipping circuit. Stage by boat or air from the listed coastal towns. Use diving or recovery equipment for the wreck only after those systems exist. Keep the archipelago out of mandatory supply chains.

## A convoy the player can change

Start with the C2 mill supplying C6 Beacon. Dispatch a medical convoy through C10 Buoy to X1 Stillwater. The driver sees the loading stack shrink and the HUD shows a departure. An ambush generates one distress call. Players can escort, flank, salvage, warn Buoy, follow the raiders or continue trading. A successful delivery restocks the relay. A loss leaves a recoverable cargo record, reduces available supplies and creates a recovery job. Never grant both the delivered cargo and its salvage.

When C10 is blocked, try C6 → C2 → X0 instead and stage at Icehook. Do not route trucks down the X0–X1 footpath. An isolated front draws down its reserve. Patrols can scout, reinforce, recover vehicles and attempt limited advances. Let engineers reopen the road. Prevent a low-population night from erasing an entire faction by limiting autonomous advances to adjacent supplied fronts and excluding capital cores. Keep one advertised conflict hot when populations are low, with other regions supplying it. Rotate opportunities among all three borders.

## Regional conditions

Store control, supply, danger and recovery separately. Derive the most important visible condition from the current snapshot. Debounce transitions and announce access changes before players enter a restricted service. Never silently change the PvP boundary.

| Condition | Trigger | Visible result and next action |
|---|---|---|
| Prosperous | Sustained surplus and clear route | Busy stalls, building work and outgoing trade |
| Secure | Normal stock and low danger | Routine shifts and regular patrols |
| Threatened | Scout contact or disrupted approach | Barriers, aircraft and escort requests |
| Contested | Active attack on objective | Evacuations, closed stalls and defensive positions |
| Occupied | Controller changed | Replace marks and garrison, preserve foundations and collision |
| Cut off | No supplied route | Idle machines, limited services and reserve countdown |
| Recovering | Route restored after damage | Repair vehicles, returning residents and staged reopening |

## Persistent simulation for a server with tens of players

Use server-owned jobs with stable IDs, origin, destination, manifest, route revision, leg progress, departure time, expected arrival, escort strength and outcome. Reserve stock once. Resolve each delivery, loss or recovery atomically. Keep player-proximate combat authoritative. Treat this as a proposal for the implementation team to specify before changing the protocol or storage.

| Interest | Work to perform |
|---|---|
| Nearby player | Spawn visible vehicles and crew with movement, combat, collision and local animation. |
| Regional | Follow the route with simplified movement and encounter decisions. |
| Distant | Advance scheduled arrivals, production, inventory and threat reports. |
| Empty region | Batch elapsed work with bounded catch-up and persist the resulting state. |

Promote once when any player approaches, restore the same cargo and crew at the correct leg position and retain detail while combat is active. Demote only after all observers leave a wider radius. Recheck closed roads at junctions. Never resolve a distant loss over a fight a player is watching. On restart deduplicate by job ID. Test two approaching parties, disconnect during unloading, blocked bridge mid-trip, capture during dispatch, repeated restart and prolonged absence. Profile active actors, tick time, memory and bandwidth before setting concurrency caps.

## First playable test

Start the walk at Sailbank (C2), pass service-14 on the C2–C10 track,
then ride with the convoy from Buoy (C10) toward Stillwater (X1).
Look for mine-10, wreck-34 and habitat-12 on that approach. Run a
second trip through Beacon (C6) and compare the view from checkpoint-08.
The 69 truck links each have at least one local destination. Check actual
visibility from the road once slopes and vegetation are in place.

Build the Stillwater loop described in [the handoff](START-HERE.md). Include the mill, a service stop, a habitat, a wreck, a supply yard and a patrol. Run the same delivery once escorted, once intercepted and once offscreen. Return to the market and verify stock, traffic, flags, repairs and NPC behavior tell the same story as the server. A noncombat player should be able to explain what their delivery changed.
