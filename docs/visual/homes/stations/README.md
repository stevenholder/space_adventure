# Home stations • Departure decks and export piers

Use the [combined Claude handoff](../launch/LAUNCH-OPUS.md) and [launch facility atlas](../launch/README.md) to join the home factories, site 4 loading halls and home station export piers. The shuttle stands on a separate elevated deck.

[Offline gallery](index.html) · [Capital and factory atlas](../README.md) · [Freight contract](../../../INTERPLANETARY.md) · [Implementation plan](../../frontier/INTERPLANETARY-SUPPLY-OPUS.md) · [Frontier receiving stations](../../frontier/interiors/README.md)

These are the **origin stations**. Each serves its own home capital and loads a line freighter for the Frontier. The public hangar and passenger line exist. The annex, crew bridge, freight lift, origin store and carrier berth are proposed additions. The overhead sheets govern layout. Use the paintings for sightlines, atmosphere, costumes and activity. Keep workers in pressurized spaces, even when a painted cutaway exposes the hull.

| Station and surface link | Overhead sheets | Four-view paintings |
| --- | --- | --- |
| Tidemark Station · Lantern Reach | [Dock](tidemark-dock.webp) · [Boarding](tidemark-passenger.webp) · [Interiors](tidemark-annex.webp) · [Storage](tidemark-pier.webp) | [Station life](tidemark-life.webp) · [Freight](tidemark-cargo.webp) |
| Cinderbank Station · Hearthfall | [Dock](cinderbank-dock.webp) · [Boarding](cinderbank-passenger.webp) · [Interiors](cinderbank-annex.webp) · [Storage](cinderbank-pier.webp) | [Station life](cinderbank-life.webp) · [Freight](cinderbank-cargo.webp) |
| Ilex Station · Ringwood | [Dock](ilex-dock.webp) · [Boarding](ilex-passenger.webp) · [Interiors](ilex-annex.webp) · [Storage](ilex-pier.webp) | [Station life](ilex-life.webp) · [Freight](ilex-cargo.webp) |

Read each painting left to right across the top row and then the bottom. The public sequence visits the hangar, market, cabin and café. The freight sequence shows the carrier, transfer passage, warehouse and home lift. Follow the [ship plans](../../frontier/fleet/README.md) for broadside loading, even where the exterior painting suggests an end connection. Decorative machine parts, produce and reels do not define new trade items.

## Three shifts to build

**Tidemark Station** · `tidemark.station` · Breakwater Compact

![Lantern Reach passengers, station market, cabin and café](tidemark-life.webp)

Start with the Sounding route. Lead Rivet passengers from the twin white beacons at P1 to Chandlers’ Row. Let a clerk trace a late consignment at the Soundings desk while mechanics replace a cargo sling in the rescue shop. Keep the pilot bunks quiet during boarding. Use insulated blue cases, paired lights and yellow lifting gear to connect Outer quay with the east pier. Check one sealed lot from the home lift through loading on Sounding, then verify its arrival at Breakwater Watch.

**Cinderbank Station** · `cinderbank.station` · Kiln League

![Iron Span, transfer tunnel, freight storage and lift](cinderbank-cargo.webp)

Follow the Switchback shuttle's diagonal markings to the tool arcade. Place the weigh office between vendors and hoist repair. A disputed Trestle yard ticket keeps its pallet in the west pier's hold bay while other sealed lots move. Use red triangular bracing above the aisle, warm light in the shift kitchen and numbered carrier slots. Iron Span leaves for Kiln Crossing. Check the mirrored approach and preserve the crew entrance on the side facing the annex.

**Ilex Station** · `ilex.station` · Canopy Assembly

![Ilex public deck, supplies, survey cabin and dining room](ilex-life.webp)

Follow jade rings from the Lumen shuttle to the survey desk. Show lens inspection behind the optics lab window and keep plants out of the boarding lane. A field team eats in Orchard café while the pier crew checks the locks on a folded survey ship from East petals. Use the east heavy bay for an intact serial. Test a delayed Seedvault departure to Canopy Vigil and keep the observation area open.

## Claude Opus • build sequence

### 1. Preserve public transport

Load the home entries in [system data](../../../../server/data/haven/system.json), [world rules](../../../WORLDS.md), [deck simulation](../../../../server/internal/terrain/deck.go) and [station client](../../../../client/godot/Game/HavenStation.cs). Each station sits 1,000 m above its 1,500 m radius home, on the same host as the capital. In station-local metres Y is up, +Z faces the open bay and +X is right on the sheets. The five centres use zero-based pad IDs. P1 at (0, 6) is reserved for the passenger boat from (−34, 60) on the capital map.

Keep the 60 × 48 × 14 m hangar, arrival (0, −17), kiosk (3.6, −12.6) and overflow (0, −7.5). Each home line has offset zero. One 240 s round comprises a minute at home, a minute ascending, a minute at P1 and a minute descending. Use the authoritative boarding state. Do not inherit the staggered Frontier offsets. Confirm public ramp clearance with all four other pads occupied. Keep service carts clear of the kiosk and centreline.

### 2. Add the common hall behind the deck

The rear wall at (0, 7, −28) is solid. Split its mesh and collision before opening two 6 m enclosed links centred at X ±12 from Z −24 to −44. Preserve the centre wall and keep both gates closed until support, pressure boundaries, safe-zone behavior, lighting and navigation agree on client and server.

Place the 76 × 70 m annex at (0, −79). Six 20 × 26 m rooms have centres at X −24, 0, 24 and Z −61 or −97. Leave the corridors at X ±12 continuous. Each room has a 4 m threshold toward the central cross hall. Route customers to the exchange, sleeping crew directly to their cabins and waiting passengers to the café. Keep the two four-berth rooms out of through traffic. The board in room 2 reports authorized status without giving public access to cargo. Check accessibility with either link closed.

### 3. Receive from the home capital

Reserve a dedicated 36 × 44 m lift envelope centred at (X, −22) with the nose toward +Z and stern at −44. X is +124 at Tidemark and Ilex, −140 at Cinderbank. This is a proposed origin vehicle envelope. The Frontier descent craft remain at the far end of the journey. Book the home capital's site 4, available receiving space and a sealed transfer path before departure. Verify actual mass and restraint limits before accepting heavy pieces.

The cargo axis runs straight to the carrier. Keep 16 m width and 10 m height clear through doors and joints. Maintain a level floor for a restrained 12 × 24 × 8 m load. Recess any equipment into the sides before clamping. Enclose the 6 m wide staff bridge at Z −79. East bridges span 54 m from X +38 to +92. The League bridge spans 70 m from X −38 to −108 to clear the outboard hull. Staff enter tally control on the inner side, separated from the moving lane. Survey support and evacuation routes before opening the pier.

### 4. Stage, check and load

- The 64 × 86 m origin warehouse runs from Z −44 to −130. Dock drawings use station coordinates. On the storage close-up subtract the signed pier X to obtain local lateral offsets. Keep the three marked banks on the outer side and the hold, tally and heavy bay on the inner side.
- Propose eight marked positions per class for armor, ammunition and weapon pallets. Each lot holds up to six crates of one class. Reserve from the same 24-lot budget for held and heavy loads. The hold bay adds no capacity. Record unused positions when class segregation blocks placement. A blocked lift keeps custody until receipt. Do not split a serial. Check the current freight contract before finalizing mixed-load limits.
- The 60 s home lift carries up to three lots. For the initial heavy sweep carry one heavy alone. Slide it sideways at Z −109 into a 20 × 32 m bay. At loading return it to the axis without rotation. Stop all other transfer traffic during the sweep. Test both a stopped cradle and a failed seal.
- Centre the 176 × 28 m carrier at (X, −152). Extend the sealed collar from Z −138 to −130. Keep both ends clear during passage. Load the outer positions at X offsets ±64 first, then ±48, ±32 and ±16 as balance permits. Each position takes up to three pallet lots or one heavy piece. Keep the hatch clear. Two heavy pieces leave six positions for at most 18 pallet lots. Do not infer load rating from floor area.
- Follow the contract's home → lift → origin → carrier order. At carrier departure commit the Frontier host handoff once. After 300 s and berth clearance, confirm receipt at the corresponding Frontier pier. Preserve the existing return flow, passenger timetable and sealed equipment rules. Never create inventory from an animation.

## Acceptance and verification

1. Run a complete passenger round trip from each home during a cargo lift movement. Walk both rear links, all six rooms and back to P1. Verify no overlap with ship parking, ramp, kiosk or beds. Repeat at shift change and with one passage closed.
2. Observe one load simultaneously from the public board, tally desk and carrier. Reject unauthorized entry. Test an occupied berth, full bank, wrong class and missed reservation. Keep disputed goods with their last confirmed custodian. Restart just after the commit and replay the receipt without creating a duplicate.
3. Repeat with a full-length cradle and a folded ship. Check clearance around doors, gantries, collar, restraints and parked craft. Reconcile serials and lot totals with the [interplanetary tests](../../frontier/INTERPLANETARY-SUPPLY-OPUS.md). Capture arrival, hold and departure views for every faction.
4. Run `node draw.cjs` in this folder with Sharp available to rebuild the 12 maps from [port settings](ports.json) and the home system. Run `node check.cjs` to decode all 18 WebPs, exercise the viewer and compare the proposed footprints with existing hull boxes in projection. These are static checks. Physical docking, walking and live service tests remain in-engine work.
