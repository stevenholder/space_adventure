# The Haven shuttle

A scheduled shuttle between Haven Port and Haven Station, flown by an NPC pilot
and copilot. It takes whoever is aboard and leaves on time, full or empty.

**Requested by Steven, 2026-12-24 ([#375](https://github.com/stevenholder/space_adventure/issues/375)).** Numbers and rules marked *default* are
chosen, open to review. The craft is the approved
[utility shuttle](art-direction/flight/README.md) of the Switchback Cooperative
([hull](art-direction/flight/hull-C.webp), [ramp](art-direction/flight/hull-C-board.webp),
cabin 1 to 5 in the same folder).

## Rules

- One shuttle, free, for everybody. It is nobody's: it cannot be flown, stolen,
  opened or towed by a player, and it has no database row.
- *Default:* **the round trip takes 240 s**: 60 s up, 60 s at the station, 60 s
  down, 60 s at the port. The timetable is a function of the clock, so it leaves
  Haven Port at every full four minutes of the hour, and a restart changes nothing.
- The ramp is down while it stands. **It closes 4 s before departure.** Whoever
  is on foot in the cabin then gets a free seat, or is put out at the foot of the
  ramp if there is none.
- *Default:* six passenger seats. A seat is also taken with the ordinary `board`.
  The two front seats are the crew's and refused.
- The gear is out and the engines point down from 10 s before it lands until 5 s
  after it lifts off. The ramp opens only once it stands.
- On board one sits. One gets up while the ramp is down, and stands in the aisle.
  Who stays seated flies back with it.
- **It leaves regardless.** With nobody aboard it simply flies.
- If the other side cannot take the passengers, they are put down at the port
  (or on the station's deck) and told so. The shuttle flies on without them.
- Where the station cannot be reached (a single host without the mesh), it stands
  at the port with the ramp down and the board says NO SERVICE.
- Its pads are kept free: a parked vehicle on one is moved to the next free place
  when the shuttle comes in, and nobody stands under it.
- *Default:* **cargo is scenery for now.** Each run carries 0 to 6 freight cases,
  strapped to the rack, by the number of the run. What a player carries in the bag
  comes along as always. The staging yard at the port is where players will leave
  freight later; that needs a design of its own (whose it is, what it costs).

## Where

| | Haven Port | Haven Station |
|---|---|---|
| Pad centre | x 17, z 44 of the port's tangent frame (+Z north, +X the `east` of the data) | pad 02 (0, 6) |
| Nose | north (+Z) | the mouth (+Z) |
| Foot of the ramp | z 32.2 | z -5.8, on the walk to ARRIVALS |

The port's **landing field** is x -34 to 34, z 22 to 78, north of the square and inside the port wall.
The row of player ships stays where the server puts it: x 0, z 35, 45, 55, 65.
On its +X side the shuttle, on the other the cargo yard. At least 5 m stay clear to walk
on both sides of the row, and the road north leaves the field at x 0.

## Instruments

What the crew hold and read (#413), after `docs/art-direction/flight/pilot-C.webp`.
Drawing only: nothing here goes to the server.

| Node | What |
|---|---|
| `yoke.0`, `yoke.1` | the pilot's and the copilot's yoke: turns with the turn, comes back in a climb, up to 28 degrees and 4.5 cm. Both hands stay on it, at the empties `grip.n` (right) and `fore.n` (left) |
| `screen.0` | the pilot's row: compass with the way to the pad, speed, artificial horizon, height with climb, what comes next and when, gear and ramp |
| `screen.1` | the copilot's row: the route, engine power, artificial horizon, how far the engines are turned, seats and cargo, height over the ground, gear and ramp |
| `hud.0`, `hud.1` | a head-up display on clear glass: horizon and pitch lines where they are outside, a mark on the pad, heading, speed, height, climb, time left |

- Speed is in m/s, as in a player's ship. `ALT` is the height over the port's field, `GND`
  over what is below: ground, sea, or a pad's deck.
- They are on for whoever is within 14 m of the cockpit and dark for all others.
- The numbers come from where the shuttle is drawn and from the event `ferry`
  (`client/shared/Core/FlightDeckRules.cs`; the drawing is `client/godot/Game/FlightDeck.cs`).
- A model without these nodes is drawn as it is.

Each maker's engines have their own loop and launch sound, `shuttle.engine.<maker>` and
`shuttle.launch.<maker>` (`art/tools/sfx.py`): Rivet Works low and throbbing, Switchback an
uneven open burner, Lumen a clean whine over soft air. The default shuttle has the plain
ones. Hatch and landing are the same for all (#414).

## Lines to the bases

**Requested by Steven, 2026-12-24 ([#406](https://github.com/stevenholder/space_adventure/issues/406)).** Three more shuttles fly between Haven Port
and the bases of the factions on Haven. The default one, without a maker, keeps the line to the
station. Everything under "Rules" holds for all four. *Defaults chosen, open to review*, all of this section.

| Line | Shuttle | Operator | Base pad, in its zone's frame | Nose at the base, from +Z towards +X | Leaves the port |
|---|---|---|---|---|---|
| `station` | `ship.shuttle` | none | Haven Station, pad 02 | the mouth | at every full 4 min |
| `compact` | `ship.shuttle.rivet` | Breakwater Compact | (34, -38) of `compact`, on a platform 2.4 m over the water | 180° | 0:40 after that |
| `league` | `ship.shuttle.switchback` | Kiln League | (-8.69, -41.29) of `league`, in the yard | 197.325° | 2:00 after that |
| `assembly` | `ship.shuttle.lumen` | Canopy Assembly | (28.55, -9.22) of `assembly`, on a deck 2 m up | 71.037° | 3:20 after that |

- A maker builds the shuttle, a faction flies it: maker's shape and colours, the operator's mark on
  the node `mark.faction`. Anybody may ride, whatever their faction.
- The three share **pad 02 of Haven Port, (20, 68), nose to +X**: the foot of the ramp is at x 8.2, on the walk along the ship row.
- A round trip is 240 s: 50 s at the port, 60 s out, 70 s at the base, 60 s back. The next one lands 30 s after one has left.
- These lines stay on one host. They cross no border and also fly on a single host without the mesh.
- They climb over the port first, cross at a height that clears everything solid and the hills, and come down over the pad.

**Ground.** The owner, 2026-12-24: the base pads are part of the bases, inside their walls, and in
their character: Breakwater's stands in the water at the end of a walkway from the quay, Kiln's in the yard, Canopy's
on a deck among the trees. Round each a circle of 13.5 m is level, solid, clear above the paint, and
free to stand behind the ramp (where passengers are put down). At pad 02 of the
port the clear box is x 5.5 to 30, z 61.5 to 74.5. Each base's landing field has: the pad, a
lit path from the pad to the middle of the base, a departures board, a shelter, lamps and an empty
staging area for freight, all in the base's own style ([FACTIONS](visual/FACTIONS.md)), and somebody who works there.

**The other planets.** Six more lines fly between a faction's station and its capital or outpost
under it ([WORLDS](WORLDS.md)): `tidemark`, `cinderbank`, `ilex` and `conflict.compact`, `conflict.league`,
`conflict.assembly`. 60 s each way, 60 s at each end, from pad (-34, 60) of the zone to pad 02 of the station.
They stay on their planet's host: `place` names it (none: Haven's), and the far end's `station` is the station's id.

**Data.** `system.json`: `ferries`, a list, instead of `ferry`. A row: `id`, `name` (of the far
end), `vehicle`, `flight`, `stand` (seconds at the port, at the far end), `offset` (seconds its
leaving the port is after the full round), `port` and `far`. An end is `at` [x, z], `yaw`
(degrees the nose is turned from +Z towards +X), `height` (of a deck over the datum) and `zone` (none: the port's own frame); the station's is `pad`.
`vehicles.json`: a row with `like` takes what it does not name from that row.

**Wire.** Event `0x001B` `ferry` is sent once for each line and gets `line` (its id) and
`vehicle`, which is how the client knows the shuttle it belongs to.

**Client.** A board is a Label3D in the group `ferry_status`; its metadata `line` says which line it shows, none for `station`.

## The model

Four assets, one frame ([#403](https://github.com/stevenholder/space_adventure/issues/403)). Everything below the table holds for all
of them, and they share the colliders in `vehicles.json`.

| Asset, file in `art/ships/` | Maker | Outside | Cabin | Operator's mark |
|---|---|---|---|---|
| `ship.shuttle`, `shuttle.glb` | none | off-white panels, orange stripe, graphite frame; pointed nose, closed bracing, two tail fins, number SD-41 | off-white, grey seats with orange seams, amber lamps | none |
| `ship.shuttle.switchback`, `shuttle_switchback.glb` | Switchback Cooperative | red-orange and bone, open truss with holes, canvas roof load, mountain mark | bone, tan seats | Kiln League, vermilion |
| `ship.shuttle.rivet`, `shuttle_rivet.glb` | Rivet Works | graphite frame, ochre panels, round bolts, square lamps, slatted grille and shutters, roof cases | graphite, orange seats | Breakwater Compact, cobalt |
| `ship.shuttle.lumen`, `shuttle_lumen.glb` | Lumen Instruments | a smooth cool-white shell in fitted panels, grey below a teal ribbon, dark joints and glass frame, lenses and louvres, sensor dome, three arcs | cool white, grey and teal | Canopy Assembly, jade |

The operator's mark is a node of its own, `mark.faction`, a child of the root with
no pivot: a plate on each side of the roof ahead of the nacelles and a board over the stern, with
the mark on both faces. Hiding or replacing it takes nothing from the maker's own mark.

Vehicle frame: origin on the
ground under the middle, +Y up, **+Z ahead**, +X to the left of someone looking
ahead. In the GLB the nose is -Z, as in `ship.v1`; the client turns it.

| Part | Metres, vehicle frame |
|---|---|
| Overall | z -8 to 8, x -4.7 to 4.7 with nacelles (body -2.8 to 2.8), y 0 to 6.6 |
| Nacelles | x ±2.9 to ±4.7. Level: y 3.5 to 4.9, z -7.8 to -2.5. Upright: y 2.3 to 7.6, z -6.6 to -5.2 |
| Cabin floor | y 1.4 |
| Cabin inside | x -2.0 to 2.0, y 1.4 to 4.2, z -7.6 to 3.0 |
| Aft opening | x -1.7 to 1.7, y 1.4 to 4.1 at z -7.6 |
| Ramp, down | from (y 1.4, z -7.6) to (y 0, z -11.8), 3.4 wide |
| Bench | x 1.1 to 2.0, z -5.7 to -0.2, six seats 0.9 apart, facing -X |
| Cargo rack | x -2.0 to -0.95, z -6.0 to 1.5, two tiers of three cases |
| Cockpit | z 3.0 to 6.0, two seats, open to the cabin over a low crew gate at z 2.9 |
| Eyes | crew (±0.85, 2.65, 4.3) with the pilot at +X; bench (1.45, 2.6, z) for z -5.2, -4.3, -3.4, -2.5, -1.6, -0.7 |

Nodes: `case.0` to `case.5`, one mesh each, which the client shows or hides;
`engine.0` to `engine.3` at the exhausts (left outer, left inner, right outer,
right inner); `nacelle.l` and `nacelle.r`, which hold them. A nacelle's origin is
on its shaft at (±2.94, 4.2, -5.9). It is level at rest, and the client turns it
about its own X axis: **+90 degrees points the exhausts straight down** for a
landing. No clip moves it, and it touches nothing on the way. Clips: `ramp`, from down to shut, and `gear`, from
down to up. The model at rest has both down. The inside is modelled: passengers
ride in it.

The cockpit has these for the pilot (n = 0, at +X) and the copilot (n = 1). They are the same in all four.

| Node | What | Place, from that eye |
|---|---|---|
| `yoke.n` | the yoke, origin in the hub, its own +Z at the chest (10 degrees up). Turned about Z it rolls, slid along Z it pitches: room for 35 degrees and 6 cm each way | 0.44 ahead, 0.43 below |
| `grip.n`, `fore.n` | its children: the middle of the right and the left hand's grip, 4 cm thick, upright | 0.46 ahead, 0.335 below, 0.185 to the side |
| `screen.n` | the glass of five instruments, one surface, one page over the row of 1.136 x 0.246 m. u from left to right: 0 to 0.190, 0.220 to 0.401, 0.414 to 0.586, 0.599 to 0.780, 0.810 to 1; v 0 to 1, the middle three 0.081 to 0.919 | 0.94 ahead, 0.45 below, leaning back 20 degrees |
| `hud.n` | the head-up pane, one quad of 0.40 x 0.24 m, UV 0 to 1 | 0.90 ahead, on the eye's line |

The client draws on the screens and the pane; in the file they are dark and clear glass. The yoke's column and the pane's posts belong to the node `cabin`.

## Data and wire

- `vehicles.json` gets the row `ship.shuttle`. New fields, for any vehicle:
  `crew` (the first n seats are an NPC crew's), a seat's `yaw` (degrees from ahead,
  how one sits), and `hull.rooms`: boxes `{center, half, pitch}` that **replace**
  `hull.box` for people and other vehicles, so one can walk in. A floor's
  box ends at the drawn floor: box tops carry feet (MOVES.md, part 5), and the ramp's box
  reaches into the floor's, so that no step falls between them.
- `system.json` gets `ferry`: the vehicle, both pads, `flight` and `stand` seconds.
- `ship` spawn row: public kind `ferry` (`ship.shuttle\0\0ferry`).
- Event `0x001B` `ferry`, JSON, to everybody in the place on joining and at every
  change: `{"state","tick","cases","leg"}`. `boarding`: it stands here and leaves at
  `tick`; `away`: it lands here at `tick`; `none`: no service, `tick` 0. Ticks are
  the snapshot's; `leg` is the seconds from a landing to the next at the other end.

## On the mesh

Both hosts work out the same timetable from the clock, so nothing is agreed on
when it is empty: the host it leaves drops it at the border and the other one
puts it there. With passengers it is an ordinary crossing
([SERVER-MESH](SERVER-MESH.md) "A crossing"): asked for when the ramp closes,
kept until the border, and committed for everybody aboard or nobody. In the
snapshot the shuttle is a `loaner`, a ship without a row. It is not sent to the
neighbour as a ghost: no one is close enough to the border to see it change hands.
