# Home worlds • Industrial atlas

Use the [combined Claude handoff](launch/LAUNCH-OPUS.md) and [launch facility atlas](launch/README.md) to join the home factories, site 4 loading halls and home station export piers. The shuttle stands on a separate elevated deck.

Follow the [home station handoff](stations/README.md) and [offline station gallery](stations/index.html) from the capital lifts through Tidemark, Cinderbank and Ilex to their outbound freighters.

[Open the offline atlas](index.html) · [Manufacturing](../frontier/HOME-MANUFACTURING-OPUS.md) · [Interplanetary freight](../frontier/INTERPLANETARY-SUPPLY-OPUS.md) · [Ground war](../frontier/SUPPLY-WAR-MASTER-OPUS.md)

Start with **Tidemark** for visual development. Keep the Cinderbank 60-cell test as the first economic proof. Both can proceed independently. The three homes retain their current 1,500 m radius, safe status and passenger connections. This is a design proposal. No generated zones, prices, yield, cargo permissions or production rules change here.

| Home | Overhead maps | Concept paintings |
| --- | --- | --- |
| Breakwater Compact · Lantern Reach | [Tidemark](tidemark-planet.webp) · [Capital](tidemark-capital.webp) · [Floors](tidemark-floors.webp) · [Approaches](tidemark-region.webp) | [Aerial](tidemark-air.webp) · [Working shift](tidemark-works.webp) |
| Kiln League · Hearthfall | [Cinderbank](cinderbank-planet.webp) · [Capital](cinderbank-capital.webp) · [Floors](cinderbank-floors.webp) · [Approaches](cinderbank-region.webp) | [Aerial](cinderbank-air.webp) · [Working shift](cinderbank-works.webp) |
| Canopy Assembly · Ringwood | [Ilex](ilex-planet.webp) · [Capital](ilex-capital.webp) · [Floors](ilex-floors.webp) · [Approaches](ilex-region.webp) | [Aerial](ilex-air.webp) · [Working shift](ilex-works.webp) |

The paintings set materials, skyline, weather and working scale. Read each four-view shift left to right across the top and then the bottom for gathering, refining, assembly and dispatch. Use the district maps and actual collision data for placement. The illustrated ships, workers and products establish visual intent only.

## How to place the plans

1. **Planet.** Each global plate wraps east to west and shows four distant survey targets. The grid centres the capital at 0°, 0°. For longitude λ and latitude φ use direction (sin λ cos φ, cos λ cos φ, sin φ). The gold dashed lines indicate survey intentions only. Several cross deep water and ridges. Do not convert them directly into roads.
2. **Capital.** Read current [world conventions](../../WORLDS.md) and [zone generator](../../../tools/gen_worlds.py). Local metres run east +X, north +Z. Preserve the service line at Z −12.5, council at (0, −114), passenger pad at (−34, 60), parking and all 16 existing resource locations per home. Pale boxes approximate existing colliders. Colored A–D circles denote existing resource types. Use the paths and collision geometry in the game to survey outward foot access.
3. **Works.** The proposed two-way haul loop is centred on the square at radius 242 m with a 10 m reservation. Add cart pull-offs at the node bearings, with priority for through traffic. Sites 1–4 are centred at radius 268 m. Angles in [sites.json](sites.json) run counterclockwise from east. Local plan right follows the clockwise tangent and top faces outward. For local right and outward offsets u,v use E = (268 + v) cos θ + u sin θ and N = (268 + v) sin θ − u cos θ. Each 72 × 36 m plot stays inside the 290 m level disc. Survey the three-metre verge from road edge to door. Keep space for crosswalks, returning carts and emergency access. Use site 4 as a transfer to an origin lift. Its schematic does not reserve a heavy shuttle landing envelope.
4. **Approaches.** These four closer field sites per planet are new proposals. Letters correspond to the capital's resource key. The coordinates in [sites.json](sites.json) are east/north azimuthal distances from the square. For radius r = hypot(E,N), map to the sphere with (E sin(r/1500)/r, cos(r/1500), N sin(r/1500)/r). At zero use (0,1,0). Plan lengths omit slope, waits and transfer time. Check each bend against the loaded vehicle. Where a crossing is blocked keep the shipment at the last confirmed store.

The regional and planetary relief samples the continuous [terrain functions](../../../server/internal/terrain/worlds.go) and [noise](../../../server/internal/terrain/noise.go) at the configured seeds. Runtime lattice interpolation, zone leveling, collision and water can move boundaries. Treat the 290 m district rim as a construction limit, not the coastline. Validate every proposed change on the current seed before baking assets.

## Tidemark • Lantern Reach

![Lantern Reach, west processing works and east flight apron](tidemark-air.webp)

The lighthouse gives a player on the water a bearing home. Use paired flood towers, cream walls, cobalt gates and yellow winches. Keep civic roofs below the light. Make the gathering edge feel exposed, the refinery sheltered and the dispatch floor dry.

- **Gather.** Start at Coldchain Pier to the north. Treat its ice as delivered or preserved stock unless a cold source is established. Ferry wet silica from Foam Glass, lift ore down the Anchor Steps cliff and time the South Bell copper transfer to safe water. End roads at a surveyed slip. Use tenders across the open channel and separate carts at each end.
- **Make.** Drift landing checks baskets and transfers them to the west Brine works for coolant. Use a separate washed silica stream for glass. Route copper ingots to Coil house on the southern loop for wiring. Keep wet and energized work zones distinct. The paintings show several simultaneous orders.
- **Move.** Seal cold cassettes at Outer quay. Book Tidemark Station before the lift takes custody. Follow Sounding to Breakwater Watch and Breakbulk to Haven Lock. Test a disabled north landing, a full cold store and a passenger boarding during a storm. Preserve the stock if the tender turns back.

## Cinderbank • Hearthfall

![Hearthfall above the south pit](cinderbank-air.webp)

The three stacks and red open trusses identify the city above the quarry dust. Separate returning empties from loaded downhill traffic. Keep the furnace glow visible from the scale and reserve the trestle clearance below.

- **Gather.** South Bowl targets the generated pit near (+30, −510). Walk the rim and measure the proposed switchbacks. Cable Shelf needs a western viaduct, Saffron Cut an eastern grade survey and Black Bench a northern conveyor with service access. Convert an unsafe slope to a transfer lift before dispatching trucks.
- **Make.** Use Rim scale for intake, Three stacks for metal refining and Press hall for plate. Keep the sulfur and carbon work order separate from the steel line. For the manufacturing pilot, supply six traceable scrap through a verified source or finite fixture. Use the public forge and hand recipes for the first 60 cells.
- **Move.** Weigh sealed lots again at Trestle yard and stage for Cinderbank Station. Follow Iron Span to Kiln Crossing and Anvil to Red Trestle. Test a mismatched ticket, a stopped conveyor and two loaded trucks meeting on the switchback. Leave the passenger road clear.

## Ilex • Ringwood

![Ringwood under the umbrella canopy](ilex-air.webp)

Use ivory arches and a jade ring above the canopy to guide returning crews. Keep shaded paths below the transit structure. Expose water and root systems beneath bridge decks. Give pedestrians a dry approach even when freight waits.

- **Gather.** Carry tapped resin from Sap Landing on the west bank. Survey a suspended crossing and uphill lift at Prism Point. Span the southern channel to Reed Span and follow a raised northeast walk to Glass Crossing. Never run a wheeled vehicle through deep water.
- **Make.** Sort resin at Orchard gate. Confirm sulfur availability before scheduling polymer. Feed silica to the glass line at Filter court, then polish and inspect optical components in Prism lab. Keep the crystal line separate. Capture rinse water before it reaches the wetlands.
- **Move.** Use East petals for covered transfer to Ilex Station. Follow Seedvault to Canopy Vigil and Skimmer to Rainwell. Test an inaccessible boardwalk, a delayed resin shipment and a returning empty pod while a cart unloads.

## Claude Opus • acceptance and regeneration

- Audit the three existing zones before changing [generation](../../../tools/gen_worlds.py). Record the seed and exact collision or shoreline differences. Coordinate with the manufacturing and freight owners. Work in the visual order above. Keep unverified locations marked proposed.
- Block out one field approach, the short node links, the four ring stops and the public walking route on each home. Test both directions with the longest intended load. Check door sweeps, shelter, camera clearance, emergency stopping and a stalled lift. Test each remaining approach before enabling it.
- Play a four-role shift with a gatherer, machine operator, cart driver and shipping observer. Rotate players. Capture synchronized views at intake, completion, packing and receipt. Repeat after dark, without observers and across restart. Compare time to first shipment and delay causes across all three homes. Use the linked economy plans for actual item counts, permissions and recovery.
- In this directory run `node draw.cjs` with Sharp available to regenerate the twelve map plates from [placement data](sites.json) and [relief sampler](terrain.cjs). Run `node check.cjs` to verify the package. The six painted WebPs are standalone art. The [viewer](index.html) runs offline.
