# Haven Station • The double comb

[Explore the station](../Explore.html#station) · [Approach](approach.webp) · [Deck guide](guide-plan.webp) · [Original elevation](../orbit.webp) · [Built hull](../../HAVEN_STATION.md)

Haven Station sits 1,000 m above the port. The amber brackets face +Z. The original five landing targets occupy one hangar. Pad 02 serves the [public shuttle](../../../SHUTTLE.md). The other four connect to ship storage. The private training station is a separate location.

The current walk ends at the sealed Arrivals door. All connections through the pressure hull, room layouts, staff routines and jobs below are proposals for #193. Use the plans for placement. The paintings explore light, materials and daily life, with some variation in scale and ship type.

## 00 / Flight deck

[Deck plan](flight-plan.webp) · [Vector source](flight-plan.svg)

From the mouth, three pads sit across the near row. Beyond them, pads 04 and 05 leave a clear walk to Arrivals.

- [Five berths](bay.webp) — Look back from Arrivals. The blue threshold is visible from the centre aisle, even when both rear lifts are occupied.
- [The Port shuttle](ramp.webp) — A minute to board. The ramp faces the central walk, so passengers never need to cross a lift. Listen for the closing chime.
- [Under the wing](service.webp) — The hose reels stay against the wall. Mechanics roll tools to the ship and return them before the lift moves.

## 01 W / Estuary Market

[Deck plan](west-plan.webp) · [Vector source](west-plan.svg)

The west lift opens beside triage. Follow the smell of fried noodles past the tool vendors to the departure board and the view home.

- [Breakfast aisle](market.webp) — The produce stall opens with the first crates from Haven Port. The noodle counter has separate order and pickup windows to keep the queue out of the aisle.
- [Estuary lounge](lounge.webp) — A family watches the river through the glass. Across the aisle, the next departure flips into view just as the inbound shuttle passes the windows.
- [Dockside clinic](clinic.webp) — A medic can reach the lift without crossing the market. Curtains shield the recovery beds from the bright stall lights.

## 01 E / Window Row

[Deck plan](east-plan.webp) · [Vector source](east-plan.svg)

Take the east lift for twelve homes, shared laundry and the long table at the end of the spar. A visitor can wait by the windows without entering a cabin.

- [After shift](homes.webp) — A toy shuttle follows the mint stripe from the mail lockers to the family room. At shift change, the neighbours set an extra place for the returning crew.
- [Five metres by four](cabin.webp) — A window desk doubles as the family table. Stacked bunks leave room for a wash pod and lockers by the entry.

## B1 / Freight and cooling

[Deck plan](lower-plan.webp) · [Vector source](lower-plan.svg)

The aft freight lift feeds a clockwise tug loop. A sealed consignment can wait for inspection while chilled produce travels to the market.

- [Seal desk](cargo.webp) — Match the pod to its manifest before the tug leaves inbound. Cold trays take the short path back to the lift.
- [Coolant watch](plant.webp) — A change in the pump rhythm is the first clue to a stuck valve. Follow the braided lines to the exchanger beneath the landing deck.

## 02 / Control lantern

[Deck plan](tower-plan.webp) · [Vector source](tower-plan.svg)

The aft staff stair leads to a passage above the hangar roof. A short lift in the lantern neck brings the crew up behind the watch floor.

- [On approach](control.webp) — Three seats face the mouth. Inbound calls the ship, the centre operator checks its pad and the third watches outbound traffic against the bright limb of Haven.


## One shuttle cycle

| Elapsed time | Activity | What a passenger sees |
| --- | --- | --- |
| 0–60 s | Climb from Haven Port | The double comb grows out of the star field. |
| 60–120 s | Station stop | The stern ramp meets the central walk. The next boarding group waits behind the line. |
| 120–180 s | Return flight | Crossing the threshold gives a last view of the lantern. |
| 180–240 s | Port stop | The next passengers board for orbit. |

Keep the clock independent of player jobs. A late delivery can miss a flight and travel on the next one. A shuttle passenger who misses boarding can check the board, visit the market or take a short job without joining a faction.

## First walk to prototype

Open the aft seal into a transverse passage. Turn toward negative X for W or positive X for E. Test the route from the shuttle ramp to the clinic with a stretcher, then bring a returning passenger through the same lift. Keep the waiting line clear of the central walk and ship lifts. The proposed F freight lift uses the rear spine. Confirm its clearance against the ship storage mechanism before blocking out B1. The lantern stair and residential escape stairs also need a hull clearance pass.

## Source and checks

The local deck axes use +X east and +Z toward the mouth. Heights start at the hangar floor. The guide is schematic. Rebuild the six plans from the atlas folder with Node, Sharp and `node station/draw.cjs`. Run `node verify.cjs` there to check the WebPs and [station definition](../../../../server/data/haven/system.json). Keep generated illustrations outside game assets and the CC0 manifest.
