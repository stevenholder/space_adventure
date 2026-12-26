# Haven • Master world design

**Sunward Divide · First shared world · Design baseline 1**

[Interactive atlas](Explore.html) · [Implementation roadmap](#implementation-roadmap) · [First playable test](#first-playable-test) · [Source register](#source-register)

![A pilot arriving at the Haven Port bus stop](people/bus.webp)

Haven is where a pilot first sees another player doing useful work. A new arrival should be able to earn a living, build a home and choose companions before deciding whether to pledge to a faction. Further out, the same skills that pay for a drill can keep a village supplied. A returning player should recognise what changed while they were away.

**Build next.** Fit one road and one delivery to the existing world. Start at the Haven Port landing, try a shift at Canopy, meet a driver at Reedmarket and help reopen Sluice Nine. Bring the empty truck back. Only expand to the other crossings once two people can finish that loop, leave during a repair and return to the same job.

**How to read this document.** *Built* means present in the game source at `a878e53d`. *Shared* means a system exists elsewhere in the game and still needs Haven integration. *Proposed* covers the atlas additions and the delivery order below. This is a design baseline for [#193](https://github.com/stevenholder/space_adventure/issues/193). The game design document governs shipped rules. Deployment status is outside this audit.

## Playable baseline

| Area | Built or shared | Proposed work |
| --- | --- | --- |
| Arrival | Private training, qualification or skip, boarding and distinct shared landing positions. The old 150 m starter world has retired. | Improve the sightline from training to the port. Preserve earned equipment, skip grants and existing character migration. |
| Haven Port | Neutral services, market, boards, fabrication, residents, watchtowers, landing field, cargo area and a buildable common. | Extend the waterfront and housing around the working core. Connect shift changes to deliveries. |
| Starter country | Four board jobs, salvage, mining and one herd of six Green Blobs. The scrapyard and camp are existing sites. | Fit the surveyed trails and interiors. Add cues to existing objectives before adding new mission types. |
| Bases | Three staffed settlements with transport, services, paths and animated machinery. | Give each a trial, a local recruiter and two forward posts. Make selected handoffs affect stock. |
| Travel | Four configured surface ports. Shuttles serve the bases and orbit. Ships, vehicles, hangars and market transactions have existing game systems. | Survey surface routes, stops, turning bays and queues for the proposed bus, freight and boat services. |
| Haven Station | Public landing deck, five landing targets, shuttle service and return flight. The walk ends at Arrivals. | Open the interior in stages. The training station remains a separate private session. |
| Conflict | Planet-wide protection against PvP and contested drops. The Frontier has faction standing, supply jobs, convoys, capture and persistence. | Build a Haven-specific alliance against Freehold NPCs. All three crossing districts, Freehold economy and changing front lines are proposals. |
| Environment | Seeded spherical terrain, coast, local water effects, shared star field and galactic band. | Fit eight habitats, seven additional wildlife studies, a local solar cycle and weather that changes visibility. |

The six Haven zone files are `relay`, `outpost`, `camp`, `compact`, `league` and `assembly`. In this data, **outpost means the old scrapyard**. The atlas has 33 named route destinations. Do not create a second copy of the six existing sites or treat every destination as a settlement.

## A pilot’s first day

### From the station to a first sale

1. **Private introduction.** At the [training habitat](Explore.html#training), look through the south windows, salvage a motor, use the bench and qualify on the range. Keep a separate boarding confirmation after a skip. The proposed maintenance deck adds background activity without another tutorial gate.
2. **Arrival.** Step off the shuttle, face the amber arch and let a moving porter show the path to [Beacon Square](Explore.html#hp-arrival). Vex handles starter work, Oru opens the full board and Mira trades. F opens the local interaction. J opens the journal. Map pins and mission acceptance remain separate.
3. **Make a choice.** East, recover scrap from three wrecks 24–30 m away. West, mine iron, copper, carbon and crystal 23–31 m away. South, leave room for a first structure on the common. North, read departures beyond the shuttle gate. Keep both gate paths clear of freight queues.
4. **Try a trade.** Sell a surplus stack or work toward a tool. First Scrap consumes ten scrap. Starting with nothing, a Crude Drill takes another ten through two Sorted Parts and four remaining scrap. Make both budgets visible before the first turn-in.
5. **Choose a crew.** Visit by shuttle or by road. Preview the shift and its consequences, then let the player leave, work independently or speak to a recruiter. A faction is useful but optional. The Contested Frontier is the later, explicit step into player conflict.

| Current job | Completion and pay | What the environment must teach |
| --- | --- | --- |
| First Scrap | Deliver 10 scrap for 180 credits | Red-striped engines yield scrap. The suspended bundle is scenery. |
| Pest Control | Accept before killing four marked blobs for 200 credits | The herd is about 80 m west. A player can avoid the hunt. |
| Lost Freight | Deliver 10 scrap for 200 credits | The northeast tower leads to salvage. A visit, waybill or special case is not required by the fetch check. |
| Silent relay | Scout the northwest camp for 75 credits, with a ten-minute cooldown | Show the discovery cue on approach. Keep exploration of the wrecks optional. |

Use the [starter survey](Explore.html#starter) for resource approaches. The proposed yard cab, bunk, weigh station and relay ruins can deepen exploration without shifting a resource or changing what satisfies a job.

### A port that stays useful

![The port under afternoon rain](atmosphere/shower.webp)

The [city plan](port/city.webp) keeps passengers and freight on different sides of the lifts. Preserve the four personal landing positions, the shuttle approaches, the foundry and the open common. Test the walk between the ramps with a stopped cart and the 13.5 m turning circle unobstructed.

Build **Tide Quay** when Net End can supply a fish stall. Use handcarts inside the core. Let **Sunstep Terraces** overlook the walk home and keep the common free for players. **Assembly Court** belongs to the colonists. Its desks explain all three careers. Recruitment belongs at the bases. Housing art establishes residential life without implying a new apartment ownership system.

At [Haven Station](Explore.html#station), keep pad 02 for the public shuttle and the other four targets available to existing storage and flight operations. Beyond Arrivals, open the public market and return route first, then the clinic, homes, operations and service spaces. Test a full deck before opening another room. Preserve the deck altitude of 1,000 m and the separate sector handoffs at 1,350 m outbound and 1,250 m inbound.

## Planet and placement

![Haven’s two equal-area survey views and habitat index](wilderness/biomes.webp)

**Built.** Haven has a 1,500 m radius and seed 19308. The relay’s 4,713 m safety radius covers even the antipode. Keep this protection on the entire surface, including rebel country. Open space follows its own rules.

**Proposed.** The basin accounts for 24% of surface area, the shifting fronts 12% and Freehold reach 64%, including water. These shares describe influence. Patrols concentrate along roads and depots. A lost bridge changes services and traffic without transferring an entire hemisphere. Civilian homes and independent camps remain distinct from military objectives.

### Fit the map to the game

The [globe](Explore.html#world) and [road finder](wilderness/Routes.html) explain relationships. The district drawings refine local roads. For existing sites, start with the **game zone origin**, then fit the local approach. The strategic illustration preserves approximate range much better than bearing.

| Site | Game zone | Surface arc from port | Atlas pin separation |
| --- | --- | --- | --- |
| Haven Port | relay | 0 m | 0.0 m |
| Old scrapyard | outpost | 420 m NE | 108.0 m |
| Silent Relay | camp | 520 m NW | 115.2 m |
| Breakwater | compact | 1,200 m N | 0.4 m |
| Canopy | assembly | 1,400 m SE | 315.2 m |
| Kiln | league | 1,500 m SW | 330.3 m |

Each offset measures the surface arc between the strategic pin and its game origin. Run `node placement.cjs` in this directory from a checkout to reproduce the comparison. The overlay in the offline reader shows why matching a trip length is insufficient.

1. At the mast, east is −X, north is +Z and up is +Y. Convert a normalised direction to atlas longitude with `atan2(−x, y)` and latitude with `asin(z)`. Rotate each remote compound into its own local tangent plane.
2. Pin the six built origins. Preserve gate, ramp, lift, interaction and collision positions. Refit the last bends to the gates. Keep the original survey as a reference layer and record the fitted route separately.
3. Sample the same quantised terrain the client receives. Check tide edges, scatter rocks, gradients, loaded turns and stopping room in both directions. Preserve the northern causeway and eastern ford. The original centreline lengths omit grade, waiting and movement inside compounds.
4. Check walking and driving separately. With all three decks closed, the survey still connects pedestrians by the Iron Pass cable stairs. A truck cannot use that path or the Skerry ferry. Recheck these claims once the routes are fitted.

## People and territory

### Three factions in a loose alliance

The colonists run the port. The Compact, League and Assembly share the defence of the roads while pursuing different interests. Every faction has fighters, traders, builders and pilots. Its first shift teaches a value and a trade without locking the player into a profession.

| Base and existing work | Proposed trial and forward footprint | Why a player might hesitate |
| --- | --- | --- |
| [Breakwater Compact](Explore.html#compact) · cobalt, square collars, paired beacons. Rescue quay, triage, chart room and timed launch hoist. | Carry a cold case to **Lifeline**. **Fog Bell** reports the channel. Choose between an ambulance and a launch. | A rescue checkpoint can become a permanent inspection post. |
| [Kiln League](Explore.html#league) · vermilion, diagonal braces. Three furnace halls, quarry, conveyor and freight yard. | Fit a bearing for the **Axle** recovery rig. **Red Cut** supplies the new section. Trace metal from quarry to repair. | The yard that fixes the road can set the toll. |
| [Canopy Assembly](Explore.html#assembly) · jade, curved shells, ring sensors. Lagoon, glasshouses, survey bridge and spillways. | Trace a cloudy sample to a blocked channel. **High Leaf** receives the report and **Spore** prepares filters. | Control of the survey data gives the council influence over access to water. |

**Shared recruitment.** The existing pledge handler expects a recruiter, range check and explicit join or leave choice. The six Haven zone files currently place no recruiters. Add an accessible desk at each base and retain the existing standing rules. Leaving costs 30 standing with the former faction and starts a 24-hour wait before the next pledge. Explain consequences before confirmation. Visiting, taking a sample, helping a rival crew or boarding a shuttle never changes membership. A returning faction member keeps their identity while helping the other crews here.

### Civilian life and the economy

![Workers handling a filter beside the Reedmarket truck](people/pump.webp)

Use the [people studies](Explore.html#people) to give each activity a beginning, middle and return. The current porter, rigger and courier routines are useful staging. Their visible props, the crane transfer and conveyor loads are scenery. A real shipment needs an authoritative owner before it can affect stock.

| Neutral site | Repeatable work | How the place changes |
| --- | --- | --- |
| [Reedmarket](Explore.html#nc-reed) | Take a used filter from the morning flatboat to the pump shop. Load a clean one through the yellow door. | A dry cartridge returns if the road closes. A wet return reaches the lower tray after service. |
| [Net End](Explore.html#nc-net) | Ice the catch and lend a clean insulated case to the clinic. | Empty cases ride the coast bus home. A clinic shortage leaves a visible gap in the rack. |
| [Clay Camp](Explore.html#nc-clay) | Test a fired liner and release a batch to the League. | Unsent rings stack beside the market. The Kiln bypass keeps local trade moving. |
| [Herd Rest](Explore.html#nc-herd) | Count the herd at the ford and help the nursery with the last calf. | Pack the water trailer last. Folded grass and wheel marks lead to the next pitch. |

Keep ordinary goods in the existing crafting, bank and player-market systems. Treat issued mission freight as tracked cargo. Prevent a decorative case or a carried contract load from becoming a second saleable item. Pay a driver, scout or repairer once for a recorded contribution. Set reward sizes after comparing completion time and income against the starter jobs. Keep the first four jobs available even during a shortage.

### Freehold country

[The Keel](Explore.html#fh-keel) decides which front gets the next shipment. [Switchyard](Explore.html#fh-yard) assigns a carrier. Breaker fuels skiffs, Ash Camp supports quarry patrols and Spillway sends tankers. Follow the truck back through the scales to understand a raid. A successful interruption delays a departure. It leaves the settlement, its population and the wider Freehold intact.

**Civilian network.** Saltwake packs mineral cakes, Bristlefold sends wool and Driftbank receives fish and salvage. Dustgate weighs loads, Cairn Relay confirms arrivals and Skerry Light guides the ferry. Glass Run, Ember Downs and Hollow Mile give walkers routes and landmarks away from the road. Check the [Freehold plans](freehold/territory.webp) before placing patrols. A charcoal mantle and mustard band suggest duty. Use explicit combat state to determine hostility. Keep traders, families and bystanders distinct from combatants.

## Persistent warfare

![The filter convoy approaching Sluice Nine](warfare/column.webp)

**What a player learns.** Control, working equipment and freight access are separate. A player who recovers the tower can leave a repair for someone else. A driver can have as much effect as a fighter. The result is legible from a pump, an empty rack or a returning bus even with the map closed.

| Front | Raid or loss | Conditions for reopening | Civilian proof |
| --- | --- | --- | --- |
| [Sluice Nine](Explore.html#war-sluice) · 108 m | Spillway tanker arrives. Stage the truck 110 m west. Leave the inspection walk above the spray. | Secure the tower, deliver the coupling to the separate pump house and complete the test. | Three jets return. Filters arrive, the clinic restocks and the yellow door truck comes home. |
| [Iron Pass](Explore.html#war-iron) · 144 m | A wreck blocks a lane. If Axle falls, call a rig from Kiln. | Secure the switch house, tow east, seat the Red Cut section and check the joints. Keep the lower walk clear. | Clay liners leave the market. One section rack stays empty until fabrication finishes. |
| [The Narrows](Explore.html#war-narrows) · 168 m | Breaker skiffs cut the buoy line. Hold both gates and move patients ashore. | Clear the road before raising the 48 m centre span. Let the launch pass, lower the deck and verify both locks. | Ambulance first, then the bus. The clinic returns empty cases to Net End. |

### What the server remembers

1. **Dispatch.** Reserve stock once. Associate one shipment with its origin, destination, carrier, crew, load and route progress. A vehicle already on the road cannot answer a second call.
2. **Delay.** Keep the same load when a convoy is blocked, raided or handed from NPC to player. Deduct one reserve per missed dispatch window. Record which window was processed. At zero, withdraw the exposed crew to the last supplied post.
3. **Recovery.** Track control, service condition, queue order, work stage and material custody separately for each crossing. A supplied neighbour can send an NPC crew while the server runs with no players. Reuse a claimed job if a player disconnects. Recheck occupancy before resuming machinery.
4. **Receipt.** Acknowledge delivery once. Apply the stock change, reward and visible consequence together. Repeated confirmation or reconnect cannot create extra cargo or pay. Return the vehicle and refill the origin rack on its own schedule.

Keep the [alliance routes](warfare/alliance-lines.webp) and [Freehold network](warfare/freehold-lines.webp) independent of personal inventory and faction choice. The Frontier already separates strategic jobs from nearby vehicles and crews. Reuse that split. Its world-file loading, terrain radius assumptions and hostility rules need explicit Haven handling.

**Safety boundary.** The existing server checks safe ground in both player targeting and NPC rivalry. A Freehold raid needs a narrowly scoped NPC encounter rule for Haven. Test both targeting and damage. Preserve protections against PvP, contested drops and theft throughout Haven. Never shrink the relay safety radius to make a battle start. Crossing closures affect freight while the three base routes and recruitment desks stay reachable.

## Landscape and atmosphere

![Weather across the eight habitat studies](atmosphere/weather-sheet.webp)

A player should recognise a route in bad weather by two independent cues. Pair colour with shape, spacing or movement. Start with the Canopy road and the reed trestle. Reuse the vegetation, wind and wet-surface treatments wherever their silhouettes still read.

| Region | Route cue and changing conditions | Wildlife study |
| --- | --- | --- |
| Estuary meadows | Blue posts in pairs above tidal fog. Keep a sightline to the next bend. | Green Blob, already present west of the port |
| North Sound | Cliff arch and pennants between waves of spray | Shellback grazer |
| Lantern wetlands | Raised boards above low mist, amber reeds and luminous ripples | Lantern grazer |
| Cinder Rim | Twin buttresses behind ash, truck lamps in the cut | Shale browser |
| Mistwood | Jade arches and reflective rails through waterfall spray | Copper-wing glider |
| Southern highlands | Windsock and grass moving ahead of a rain band | Browshield grazer |
| Brine Sea | Wreck rib against a white salt wall, paired wind pumps | Salt skater |
| Basalt uplands | Relay light above frosted hollows and geothermal steam | Skylight moth |

Use the [six port views](Explore.html#atmosphere) to test the same route from predawn to midnight. Keep the arch, forge and pad edge distinct. Derive local light from the shared star direction and local up. A shower can arrive independently of the clock. Preserve the seeded galactic band through [ascent and orbital night](Explore.html#sky-orbit). The ringed world is an art reference. Validate angular scale against the existing system before rendering it.

Use lighting and audio to warn of changing visibility. Offer subdued lightning. In the first release, weather has no supply penalty. A change of sky should never imply a lost crossing. Test the three jets, the lift gates and the red braces in poor light at player height.
## Implementation roadmap

**Recommended sequence.** Finish H0–H4 as one playable route. H1 and H2 can proceed independently after the survey. H3 joins them. H4 is the first release candidate for playtesting. Start the two further fronts only when Sluice Nine survives an interrupted delivery. These are local planning labels under #193. They leave the project’s numbered phases and release decisions intact.

| Step | Depends on | Smallest deliverable | Exit condition |
| --- | --- | --- | --- |
| H0 · Measure | Current build | Preserve the opening and survey six anchors | Two fresh arrivals and a returning pilot can find services. Record actual door, lift and road endpoints. |
| H1 · Fit the road | H0 | Canopy, Reedmarket, both forward posts and one static Sluice Nine crossing | A driver and walker reach the turnout in both directions. A stopped truck leaves room to dismount. |
| H2 · Offer work | H0 | Canopy sample trial and explicit pledge conversations at all three bases | A guest can decline, assist and leave. A member can return without changing standing by visiting. |
| H3 · Deliver | H1 + H2 | One filter order, two collection routes, one accountable receipt and empty return | Solo, two-player and unattended runs each conserve stock across a restart. |
| H4 · Interrupt | H3 | One Spillway tanker, one raid, one repair and three visible crossing states | Pass the first playable test below. A lost post never enables PvP or cuts starter access. |
| H5 · Repeat with steel | H4 | Kiln trial, Clay Camp, Axle, Red Cut, Ash Camp and Iron Pass | Recover a wreck during a restart. Fit a replacement once. Keep the cable stairs open. |
| H6 · Repeat at sea | H4 | Compact trial, Net End, Fog Bell, Lifeline, Breaker and the Narrows | Stop a lift for occupancy, rejoin while elevated, evacuate by shore and release the ambulance first. |
| H7 · Connect the far side | H5 + H6 | Keel decisions, Switchyard freight and the three depot feeds | A delayed load changes one front. No duplicate local dispatch survives the handover to the regional system. |
| H8 · Complete the world | H4 onward by district | Civilian circuits, port growth, off-road habitats and station interiors | Each addition has a working round trip, a visual state change and a return path to the existing game. |

### First work packages

**H0 • Establish the baseline.** Record an unassisted run from training and a skipped run. Log time to the first useful interaction, first sale, first base visit and first return. Capture missed turns, blocked doorways, drill confusion and waiting time separately. Survey positions on the seeded terrain and export the road endpoints for review. Keep the old database migration test in the suite.

**H1 • Build the route in rough geometry.** Begin at the existing Canopy landing. Fit the shuttle road to Reedmarket, the market road via High Leaf and the filter run via Spore to the same west turnout. Give the crown trail a distinct entrance. Include the east apron and a short Spillway approach so the tanker can be seen from the bend. Model the deck, stairs, inspection walk, tower and pump house at survey scale. Test the longest intended truck before dressing the road. Keep the first gate operable with a simple obstruction.

**H2 • Separate service from allegiance.** Add a sample handoff to the low counter, glasshouse comparison and survey desk. Issue a filter order for Spore. Give the other two bases a reachable recruiter while their full trials wait for H5 and H6. Reuse the journal, board and pledge interface. Show the price of leaving and time until the next pledge. Confirm by explicit action and test a second command after reconnect.

**H3 • Model one load.** First write the shared contract for shipment identity, work order, receipt, route revision and persistence. Add a deterministic model test before rendering a truck. Use one driver from Reedmarket and one filter source at Spore. Materialise vehicles near observers and retain strategic progress elsewhere. Attach the visible filter, update the clinic rack on receipt and send the empty truck back. Count every unit in store, reserved, carried, consumed or lost. Require the totals to balance.

**H4 • Add pressure.** Test the NPC targeting matrix in isolation. Then connect Spillway, the west hold, the two control locations and the coupling delivery. Build only the state-dependent props first, including the tower flag, queue barriers, crane, three jets and empty rack. Check the first player’s view before commissioning the full village kit.

### Second production pass

- **H5 and H6.** Reuse the dispatch model. Keep each physical task distinct. At Iron Pass persist the wreck, tow connection, bay and section identity. At the Narrows persist the lift, stops, launch and ordered queue. Model deck riders and stop sensors before exposing the lift to players.
- **H7.** Replace temporary local depot schedules one at a time. Begin with Switchyard to Spillway, then connect the other depots and the Keel. Add the scales and radio relay before filling out Saltwake, Bristlefold and Driftbank. Simulate distant freight without spawning a full crew at every site.
- **H8.** Start the civilian pass with a cold case going from Net End to Tide Quay and a worker returning to Sunstep. Add Herd Rest and its move between pitches. Pair Skerry Light with the passenger ferry, then finish the three off-road destinations. Expand public Arrivals only after another working interior has demonstrated safe passenger flow. Leave the training maintenance deck optional.
- **Art throughout.** Prototype one sign, one resident shift and one weather change with each route. Produce reusable road edges, handrails, doors, trade fixtures, cargo sockets and workwear before unique facades. Reserve the larger vehicle fleet, full wildlife behaviours and planet-wide weather simulation for measured demand. Keep the concept WebPs out of runtime imports.

### Engineering boundaries

| Owner of the change | Start from | Protect or resolve before expansion |
| --- | --- | --- |
| Terrain and placement | `server/data/haven/zones`, `server/internal/terrain/haven.go`, starter and base surveys | Keep existing zone IDs, flattening, spawn clearance, harvest access and player structures. Review the actual transmitted height field. |
| Missions and standing | `missions.json`, `missions.go`, `factions.go`, current interaction UI | Define trial completion and recruiter placement separately. Keep guest and pledged saves compatible. |
| Freight and encounters | `server/internal/war` and `war.go`, `convoy.go`, `factions.go`, `softdeath.go` in `server/internal/server` | Remove assumptions about Frontier radius, sided world data and mutual hostility at the integration boundary. Keep Frontier regression tests green. |
| Storage and networking | Existing host save path, store migrations and protocol | Define wire and schema changes first. Test an old database, retrying commands, interrupted saves and one authority per shipment. Keep Haven and Frontier state isolated. |
| Client and art | Godot terrain, `Sky.cs`, `HavenCoast.cs`, `CanopyFalls.cs`, `KilnConveyor.cs`, `BreakwaterHoist.cs` | Share clock and state with the host. Check animated scenery against collision. Test each cue with markers off, on foot and from a vehicle. |

## First playable test

![The coupling arrives while the pump remains shut](warfare/sluice-repair.webp)

Start with two pilots. Repeat solo with NPCs filling the other roles. For the unattended test, disconnect both pilots at the interruption and observe recovery on the running server. Use **two filter reserves** for this test fixture. The final tuning value remains open.

1. In the two-pilot run, one qualifies and one skips. Land separately. Turn in First Scrap and make a drill from separate stock. Verify the board, bank, market and common remain available.
2. Take the existing shuttle to Canopy. Finish the sample trial. One pilot declines membership. Both can see the order. Send one to Reedmarket and one through Spore. Meet at the turnout.
3. Trigger a Freehold interruption. Hold the vehicles. Verify a player cannot damage another player or cause a contested drop. A rebel can threaten the convoy without targeting neutral residents. Leave the route to the base open.
4. Miss two dispatches. Observe reserves move from two to one to zero exactly once per window. Withdraw to High Leaf. Retake the tower, leave the pump offline and save with the coupling in transit.
5. Restart and reconnect in reverse order. Check the same carrier, missing stock, held queue and dry gates. Deliver and install the coupling. Test the pump. Three jets return before freight is released. Repeat the receipt and verify a single stock credit and payout.
6. Return to Reedmarket. Find the empty truck and the used filter. Revisit the clinic. Repeat with no players nearby and verify a supplied neighbour dispatches recovery without an orphaned job. Check that unrelated fronts retain their own progress.

**Stop and fix** any duplicated cargo, unsafe player interaction, inaccessible core service, stranded passenger or job that cannot finish after reconnect. Before expanding, compare median and slowest journey times, queue delay, missed turns and time to recovery with H0. Measure host tick time, active entities and bytes per client with zero, one and two observers. Use the existing project performance budget and record machine and build details with the results.

### Decisions to make from playtests

| Question | Starting position | Evidence that should change it |
| --- | --- | --- |
| How long should a supply failure last? | Make recovery visible on a return trip and allow NPC relief. | Repeated visits find either no change or no usable work. Compare player and unattended recovery. |
| When should recruiting appear? | Keep the recruiter reachable before and after a trial. Explain the choice after useful work. | New pilots believe joining is required or miss the option entirely. |
| What should happen during downtime? | Keep empty running servers active. For the first prototype, pause missed-window consumption while the host is offline. | A time-skip design becomes necessary when the wider economy requires elapsed-time parity. Define a bounded catch-up policy before changing saves. |
| When is another art pass justified? | Finish one route at player height in daylight, rain and darkness. | A field test identifies a specific unreadable landmark, missing interaction or inaccessible route. |

## Source register

The [atlas index](README.md) links the paintings, editable plans and placement data. For the most useful implementation references, start here.

- **Opening** · [Private training](training/README.md), [public station](station/README.md), [port](port/README.md), [starter areas](starter/README.md) and [three bases](bases/README.md).
- **Surface** · [Neutral communities](neutral/README.md), [Freehold](freehold/README.md), [wilderness](wilderness/README.md), [people](people/README.md) and [atmosphere](atmosphere/README.md).
- **Logistics** · [Dispatch rules](warfare/README.md), [Sluice Nine](sluice-works.webp), [Iron Pass](iron-works.webp) and [the Narrows](narrows-works.webp).
- **Project contracts** · [Game design](../../GDD.md), [Haven as built](../../HAVEN.md), [phase plan](../../ROADMAP.md), [shuttle](../../SHUTTLE.md), [Frontier supply war](../../FRONTIER-WAR.md), [protocol](../../PROTOCOL.md) and [art bible](../ART_BIBLE.md).
- **Game sources** · [Haven data](../../../server/data/haven/planets.json), [transport](../../../server/data/haven/system.json), [jobs](../../../server/data/haven/missions.json), [wildlife](../../../server/data/haven/wildlife.json), [recruitment and hostility](../../../server/internal/server/factions.go), [war adapter](../../../server/internal/server/war.go) and [convoys](../../../server/internal/server/convoy.go).
- **Regression starting points** · [World and protection](../../../server/internal/server/haven_test.go), [arrival and return](../../../server/internal/server/haven_return_test.go), [port](../../../server/internal/server/haven_port_test.go), [ferries](../../../server/internal/server/ferry_test.go), [station](../../../server/internal/server/station_test.go) and [Frontier jobs](../../../server/internal/server/warplay_test.go).

Run `node verify.cjs` in the atlas with Sharp available to check the art and surveys. Run `go test ./internal/terrain ./internal/server ./internal/war` from the server directory for the broader simulation suites. Check traffic and collisions separately in a playable build.
