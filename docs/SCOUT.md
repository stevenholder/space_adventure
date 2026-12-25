# The scout: a ship for one

**Contract.** The small ship a player owns and flies, after the approved concept of the *space interceptor*
([pictures](art-direction/flight/README.md): [hull](art-direction/flight/hull-B.webp),
[boarding](art-direction/flight/hull-B-board.webp), [pilot](art-direction/flight/pilot-B.webp),
[size](art-direction/flight/hull-Lineup-V1.webp)). It replaces the open grey ship of M2 (`ships/v1.glb`)
everywhere. The vehicle keeps its id, `ship.v1`, so a ship somebody owns becomes the new one where it stands.
What is marked *default* was chosen to fill in the rest and is open to review.

## Four of them

| Vehicle | Asset, file in `art/ships/` | Maker | Look |
|---|---|---|---|
| `ship.v1` | `ship.scout`, `scout.glb` | none | off-white panels, one orange accent, graphite frame, as the plain shuttle and buggy |
| `ship.scout.switchback` | `ship.scout.switchback`, `scout_switchback.glb` | Switchback Cooperative | the concept: brick red and bone, open truss with holes, mountain mark |
| `ship.scout.rivet` | `ship.scout.rivet`, `scout_rivet.glb` | Rivet Works | graphite frame, ochre plates, large bolts, square lamps, slatted grilles |
| `ship.scout.lumen` | `ship.scout.lumen`, `scout_lumen.glb` | Lumen Instruments | smooth cool-white shell in fitted panels with grey below a teal ribbon, dark joints, lenses, three arcs |

They fly alike and cost the same, as the makes of the buggy do (*default*). They share the frame below
and the colliders, and differ in shape as well as in paint.

## The model

Vehicle frame as in [SHUTTLE](SHUTTLE.md): origin on the ground under the middle, +Y up, **+Z ahead**,
+X to the left of someone looking ahead. In the GLB the nose is -Z.

| Part | Metres, vehicle frame |
|---|---|
| Overall | z -4.5 to 4.5, wings x -3.8 to 3.8, y 0 to 3.0 at the fins |
| Body | x -0.85 to 0.85, belly y 0.75 |
| Engines | two drums over the wing roots, axis x ±1.35, y 1.85, z -4.5 to -2.2 |
| Eye of the pilot | (0, 2.15, 0.85); cushion y 1.31 under the thighs, cockpit floor and the feet of who sits there y 0.90 |
| Canopy | z 0.0 to 2.4, top y 2.5, hinged at its rear edge, opens 65 degrees |
| Ladder | on the left side (+X), foot at (1.75, 0, 0.9) |
| Gear | one leg under the nose, two under the wing roots |

The cockpit is modelled inside. The size leaves a metre between two ships on the port's berths, 10 m apart.

| Node | What | Place, from the eye |
|---|---|---|
| `seat.pilot` | empty, at the eye | |
| `stick` | the centre stick, origin at its foot's joint: turned about X and Z, 12 degrees each way | |
| `grip.0` | child of `stick`: the middle of the right hand's grip, upright, 4 cm thick | 0.42 ahead, 0.52 below, on the middle |
| `throttle` | the lever on the left console, slides along Z, 7 cm each way | |
| `fore.0` | child of `throttle`: the middle of the left hand's grip, upright, 4 cm thick | 0.36 ahead, 0.52 below, 0.34 to the left |
| `screen.0` | the glass of the instruments, one surface, one page of 0.72 x 0.24 m. u from left to right: 0 to 0.30, 0.34 to 0.66 (round), 0.70 to 1 | 0.75 ahead, 0.42 below, leaning back 20 degrees |
| `hud.0` | the head-up pane, one quad of 0.40 x 0.24 m, UV 0 to 1 | 0.80 ahead, on the eye's line |
| `engine.0`, `engine.1` | empties at the exhausts, left and right, +Z of the vehicle ahead | |
| `lift.0` to `lift.2` | empties at the lift vents in the belly, pointing down: ahead, left, right | |
| `canopy`, `ladder`, `ladder.low`, `strut`, `strut.rod` | what the clip `canopy` moves | hinge at (0, 2.46, 0); open, the glass reaches y 4.4 |
| `gear.n`, `gear.l`, `gear.r`, `foot.n`, `foot.l`, `foot.r` | what the clip `gear` moves | shoes on the ground round (0, 2.95), (1.62, -1.45) and (-1.62, -1.45) in x, z |
| `door.n.0`, `door.n.1`, `door.l.0`, `door.l.1`, `door.r.0`, `door.r.1` | the two leaves over each gear bay, also moved by the clip `gear`: under the nose `.0` is the left one, under the wings the outer one | flush with the belly when the gear is up; open, the lowest edge is 0.53 above the ground |

As built: the stick turns about (0, 1.25, 1.27). The lift vents are at (0, 0.73, 1.35) and (±1.2, 0.88, -3.08). An
`engine` empty is not turned: in the file the exhaust leaves along its +Z, as on the shuttles. A `lift` empty is turned so that its
own +Z points down, so one flame fits both. The folded ladder hangs outside the body, to x 1.0.

Clips, which move different nodes: `canopy` (2.4 s), from shut with the ladder folded to open with the ladder on the ground;
`gear` (2 s), from down to up: the legs fold until 1.5 s, the doors shut from 1.35 s to the end. **At rest the model stands on its gear with the canopy shut.** The client draws on the
screen and the pane; in the file they are dark and clear glass.

At most 40 000 triangles each, textures as for the shuttles.

## In the game

- **One seat, and a hold of 400 kg**, a rover's (the owner's decisions of 2026-12-25; the old ship had three seats and 1500 kg).
  Friends fly their own ship or take the shuttle until there is a bigger one. The canopy opens, and the ladder comes down, for whoever may take the seat and stands beside it; it shuts
  when the pilot sits or walks away. It never opens off the ground.
- The gear goes up once the ship has climbed 6 m, and comes down once when it sinks below 28 m. Hovering between the two moves nothing. The lift vents burn while it is out; the engines burn with the thrust.
- The pilot holds stick and throttle, and both move with what is flown. Screen and pane show speed, direction, altitude,
  climb, attitude, thrust, hull and the marked destination, on a planet and in open space.
- Each maker's engines have their own sound, as the shuttles' have.
- **Berths.** The row at a port starts at z 35 (berth 1 at z 25 stood in the middle gate of the port wall), four berths 10 m apart.
  The paint is cut to the ship: corners at x ±4.2 and 4.7 m ahead and behind, a field under each shoe. The tail of the ship on
  berth 1 lies across the edge of the cart lane, and so do its rear corners. No other place marks berths: the pads of the
  bases and the station deck are for any craft.
- In front of a dock a vehicle stands clear of the pad by its own length.
