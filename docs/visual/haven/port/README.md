# Haven Port • City study

[Interactive city directory](../Explore.html#port) · [City](city.webp) · [Landing field](field.webp) · [Square](square.webp) · [Placement data](plan.json)

![Haven Port city plan](city.webp)

The airfield and square preserve the core positions documented in [Haven](../../../HAVEN.md). Exterior roads, housing, civic buildings and the waterfront are proposals. Preserve starter resource access, the landing clearances and the buildable common when fitting the new blocks to terrain. The maps govern placement where a painting differs.

## Walk the port

| Stop | View | East, north in metres | Design intent |
|---|---|---|---|
| 01 | [Beacon Square](arrival.webp) | 0, 14 | From the shuttle gate, keep the amber arch between the glazed towers. A porter wheels a crate toward Mira while a courier waits at the arch. Vex offers the first job just inside the market side of the lane. |
| 02 | [Orbital landing](pads.webp) | -17, 44 | The orbital ferry lowers its ramp toward the square. Ground power connects from the west edge. Beyond the boarding walk, four personal lifts face the north gate. The painting includes an extra platform. Follow the four lift positions on the field plan. |
| 03 | [Three Lines](lines.webp) | -20, 68 | Take the green lane to Pad 02. A medic bound for Breakwater, a Kiln fitter and a Canopy surveyor shelter from the same shower. Use the board beside the north gate to check their lines before boarding. |
| 04 | [Freight yard](cargo.webp) | 19, 46 | Watch the carrier lower a pod between two banks of bays. A marshal pauses the tugs at the cart lane, then releases a cold box toward the east gate. Keep passengers on the other side of the lift row. |
| 05 | [East Market](market.webp) | 7, 4 | At the first bell, the fish stall opens under saffron cloth. Mira trades at the north edge. A produce stand and a salvage counter give two reasons to return after the ferry leaves. Keep the centre lane free of queues. |
| 06 | [Foundry Row](forge.webp) | -7, 4 | Bring ore in through the west gate. The furnace sits behind glass at the back of the bay. Finish a drill head at the public bench and take it straight back to the quarry without crossing the market queue. |
| 07 | [Tide Quay](quay.webp) | -92, 21 | The proposed quay gives the port a second market. Net End launches unload at dawn. Crews sort the catch beside the ice plant and sell the morning haul from teal stalls. By evening the same steps fill with ferry passengers. |
| 08 | [Sunstep Terraces](homes.webp) | 91, 58 | Three rows of flats climb the eastern slope. Between shifts, neighbors share a kitchen and tend roof gardens. Keep the lanes between courtyards open so a worker can see the lookout lights on the walk home. |
| 09 | [Assembly Court](hall.webp) | 56, -30 | The copper roof marks a public meeting place beside the clinic and transit stop. Compare the three crews at staffed desks, then ride to a base for the actual recruitment conversation. The hall belongs to the colonists. |
| 10 | [South Common](common.webp) | 0, -42 | Frame the meadow through the beacon arch. Keep permanent structures at the edges so the first new roof a player sees here can belong to another player. The habitat in the painting illustrates one possible build. |

## A working day

- Dawn. A Net End launch brings fish to Tide Quay. Trace one insulated box through the cold store to a runner at the west gate, then across the square to the morning stall. Use handcarts through the core.
- Midday. An orbital arrival overlaps a base departure. Give the marshal a clear view of the crossing at north 30. Test the route from both ramps with a stopped cart. Keep the 13.5 m turning circle free of solid equipment.
- Evening. Watch the last shift leave the foundry, eat in the mess and walk to the terraces through the east gate. The amber mast and two glazed lookout rooms should remain visible from the main stair.
- During a shortage. Let an empty rack or delayed launch show the state of the front. Keep starter jobs, banking, travel and neutral recruitment available.

## Placement and verification

All pairs use metres east and north from the mast. Convert a game position (x, y, z) to (−x, z). The plan stores wall segments, anchor names and points, two pads, four lifts and six bays. Pins indicate views. They are not spawn locations. The two terminal rows of the core are separated by the inner wall at north 22. The ramp ends are (−17, 32.2) and (−8.2, 68). The watch rooms sit 15.36 m above the plaza.

Block rows give name, centre east, centre north, width, depth and use. Each road contains a type followed by centreline points. Allow a 4 m vehicle lane or a 1.1 m walking path before adding shoulders. The quay walkway reaches the pier. Sample the coast and retain clearance around the existing salvage and quarry roads before implementing this proposal.

Run node draw.cjs from this port directory with Sharp installed. The three SVGs are editable companions to the WebPs. Run node verify.cjs at the atlas root to check image formats, proposed lane clearance and the source wall and anchor positions when the game data is present. The drawings do not verify traffic, sightlines or terrain collisions in game.
