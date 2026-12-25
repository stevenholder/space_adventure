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
| Pad centre | x 17, z 44 of the port's tangent frame (+Z north, +X east) | pad 02 (0, 6) |
| Nose | north (+Z) | the mouth (+Z) |
| Foot of the ramp | z 32.2 | z -5.8, on the walk to ARRIVALS |

The port's **landing field** is x -34 to 34, z 22 to 78, north of the square and inside the port wall.
The row of player ships stays where the server puts it: x 0, z 25, 35, 45, 55, 65.
East of it the shuttle, west of it the cargo yard. At least 5 m stay clear to walk
on both sides of the row, and the road north leaves the field at x 0.

## The model

Asset `ship.shuttle`, `art/ships/shuttle.glb`. Vehicle frame: origin on the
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

## Data and wire

- `vehicles.json` gets the row `ship.shuttle`. New fields, for any vehicle:
  `crew` (the first n seats are an NPC crew's), a seat's `yaw` (degrees from ahead,
  how one sits), and `hull.rooms`: boxes `{center, half, pitch}` that **replace**
  `hull.box` for people and other vehicles, so one can walk in. Floors are drawn
  0.55 m lower than their box: a body meets boxes with a sphere of 0.35 m at 0.9 m.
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
