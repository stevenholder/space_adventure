# The solar system in motion

Contract for the planets that turn (#742), and what orbits of their own would
need (#743). Being built; each part below says whether it is there.

**Decided by the owner, 2026-12-25:** the planets turn; a full day is 90
minutes; nights are moonlit, dark enough to be night and light enough to find
the way; Haven is first; night changes what is seen and no rule; the planets go
round the sun together for now, and each on its own later. Everything else here
is a default chosen by the agent, open to review.

## The clock

One time counts: Unix time in seconds, by the servers' clocks. Nobody has a time
of day of their own, and nothing is stored: every host and every client works out
the same sky from the same second.

- A host takes it from the clock its shuttles already keep (`ferries.at`): it
  runs with the ticks and is led back to the real time.
- A client is told by the event `clock` (`0x0022`, JSON `{"at": seconds}`) when it
  joins, when it arrives in another place, and every 60 s. In between it counts
  on by itself. It never asks its own computer what time it is.

## How a place turns

`system.json` gives a planet `"day": {"length": 5400, "pole": [x, y, z]}`: seconds
for a full turn, and the axis, which it turns about by the right hand. A place
without `day` stands still, as the other four worlds do until their slice switches it on.
Open space never turns.

A place's coordinates are fixed to its ground. **Nothing on a planet moves
because it turns:** walking, building, driving, aiming, NPCs, saved positions and
both simulations stay as they are. What moves is the sky.

With `a = 2π · frac(t / length)` and `R` the rotation by `a` about `pole`:

    in the system = origin + R · here          (a position)
    in the system = R · (v + w × here)         (a velocity; w = pole · 2π / length)

At Unix second 0, and after every whole number of `length` since,
a planet's axes lie along the system's.

**Haven's pole** is `[-0.0022, 0.6428, -0.7660]`: at a right angle to the sun, so
that every day is half light and half dark, and 40 degrees from the port, so that
the sun comes up in the port's east and stands 50 degrees high at noon. The
sun is within 6 degrees of the horizon for 8 minutes a day.

### Haven Station comes along

Haven Station was in open space, 3,850 m over the port. Haven would turn away
beneath it, and half the day the way of the shuttle would go through the planet. It
has moved into the place `haven`, 1,000 m over the port, as the stations of the other
four worlds are over theirs. Then it turns with its planet and hangs over the
port for good, and the way there is no crossing any more. At 40 degrees from the
plane of the sun it is never in Haven's shadow.

- Its id stays `space.haven-station`: ids are stored and never change.
- Whoever and whatever is saved on its deck in `space` is moved down with it, by
  a migration: the place becomes `haven` and `y` is 2,850 m less.
- Open space has no station then. Whoever signs in there without a ship of
  their own sits in a loaner near Haven's border.

*Not taken:* a station that stands still while Haven turns (the shuttle would have
to fly round the planet), and Haven's border raised above the station where it is
(every trip from Haven would take half a minute longer).

## A border that turns

A crossing was a shift by the difference of two origins. Between a place that
turns and one that does not it is also a rotation:

- **The host that hands over** works out position, velocity and attitude for the
  other place, by its clock in the moment it writes them down for the other host,
  which goes on from exactly there.
- **`transfer` phase `arrive`** has beside `offset` the fields `turn`, a quaternion
  `[x, y, z, w]`, and `spin`, a vector in rad/s, each only if it is not nothing:

      position = turn · old + offset
      velocity = turn · old + spin × (position - middle)

  `middle` is the planet's in the new place. The client puts its ship, the inputs it
  has not heard about and its camera through the same, so the ship does not move
  in its own cockpit.
- **Ships seen across the border** go through it every tick.
- The borders are spheres and so are the zones where nobody cruises. Neither
  changes.

At Haven's border the ground moves by 3.3 m/s. Nobody has to match that by hand:
a ship that crosses keeps the velocity it has in space, and that is what the
rule above says.

## The sky

In a place that turns the sun, the stars and the other worlds are drawn turned
back by `R`. In space it is the same picture: the client always draws along the axes of
the planet whose ground it shows, and turns the ships and the sky into them
(`Frame.Turn`). So a planet's ground, houses and shaders never notice that it
turns, and on the crossing nothing drawn is moved.

| | Rule |
|---|---|
| Height of the sun | over the horizon where the viewer stands, so the far side is dark while the port is light |
| Day | above 10 degrees: as Haven looks today |
| Dawn and dusk | from 10 degrees above to 12 below: warm at the sun, then violet, and the stars come out |
| Night | below that: dark blue, stars, and a full moon |
| The moon | is drawn, no place: nobody flies there. It stands opposite the sun, 20 degrees aside, so it comes up as the sun goes down and every night has one |
| Moonlight | the one light that casts shadows takes the moon's side when the sun is down. At night a person is seen at 40 m on open ground without a lamp |
| Fog, water, clouds | take their colour from the same height of the sun |
| Lamps and windows | are lit day and night, as before; at night one sees by them |
| Inside | halls, stations and hangars with their own light do not change |

The paintings to match are in [Haven's atmosphere](visual/haven/atmosphere/README.md).
Weather is not part of this.

`-uiHour <0..24>` holds a client's sky at an hour of the port while it is on Haven, for pictures and
tests. It changes nothing for anybody else.

## Lights to carry

`Y` switches a flashlight on foot and the headlights in a seat that drives or flies.
It is one switch: who gets in with the flashlight on drives with the lights on. The
others see it: the input carries it (`action_mask` `0x0100`) and a `worn` event with the
slot `lamp` tells them ([PROTOCOL](PROTOCOL.md)). It is no bit on the entity's row: there
is none left for a person. No battery, no item, off at every sign-in. A passenger has no
light, and nobody sees better or worse to the wildlife for it.

## Round the sun

**Together, for now.** All planets take the same year, so the distances between
them, the trips and the freight stay as they are. The system's coordinates go round
with them, and what is seen of it is that the stars drift: `"year": {"length":
2592000, "pole": [0, 1, 0]}` on the row `space` of `system.json`, 30 days. A day is counted by the sun,
so noon does not wander through the year.

### Later: orbits of their own

The owner wants this (#743): some faction planets are then closer and others
further, and logistics take less or more time. Not designed. What it has to solve,
with today's distances:

| | |
|---|---|
| Distances | The worlds are 290 to 447 km from the sun. On free orbits two of them would be anything from close enough to touch to 848 km apart. A trip shall take 2 to 5 minutes, and 5 minutes is about 450 km. Tighter orbits, or arcs in place of full circles |
| Borders and zones | Origins become functions of the clock, by the same rule in Go, C# and the harness. The conversion above takes a moving origin as it is |
| What is parked in space | A planet comes along. A ship in its way has to be moved or carried |
| The sun | can stand between two worlds |
| Freight | [INTERPLANETARY](INTERPLANETARY.md) is to plan by the distance when a run leaves |

So that this stays possible: **no code, data or rule may count on a fixed
distance between two worlds.** Ask for where a place is, with the time.

## Slices

| # | What | State |
|---|---|---|
| S1 | This contract | here |
| S2 | Haven Station in Haven's place, with the migration | here |
| S3 | `clock`, `day`, the border that turns, in the server, the client and the harness; no place turns yet | here |
| S4 | Haven's sky, moon, light and lamps; Haven gets its `day` and the system its `year` | here |
| S5 | Flashlight and headlights | here |
| S6 | The other four worlds get their skies and their `day` | |

| # | Criterion |
|---|---|
| DN1 | Two clients on two hosts see the sun at the same place in the system, to 0.1 degree |
| DN2 | A ship that crosses either way at any hour keeps its place and velocity in the system to 0.5 m and 0.1 m/s |
| DN3 | On the crossing nothing in the pilot's view jumps: the planet, the sun and the stars stand where they stood, to 0.1 degree |
| DN4 | Port, bases, road and a fight can be read at midnight without a lamp, by eye on screenshots |
| DN5 | Frame time at the port at midnight is no more than 10% over noon |
| DN6 | A character and a ship saved on the station's deck before S2 are on it after, proven on Postgres |
