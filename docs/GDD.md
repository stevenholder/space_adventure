# Game design document — Space Adventure

Status: **v0 seed.** Owner: `game` agent. This file is the design contract:
implementers build from it; when it and code disagree, **this file wins**.

## Haven, the starter world (#193, #357)

On [Haven](HAVEN.md), completing or skipping private training leads to a
shared, PvP-safe world. Players can visit all three settlements and use the
port without choosing a faction. Haven is the only starter world: every server
loads it.

At Haven Port, F opens one interaction per character. Vex offers starter
missions, Oru offers the full board, and Mira trades at the market. J shows
the personal journal anywhere. Accept jobs and deliver scrap through F.

The southeastern roads lead from Canopy Assembly to Reedmarket, High Leaf,
Spore and Sluice Nine. Nera trades from the same stock list as Mira. The
Reedmarket and Spore benches use the regular crafting rules. The crossing
has an upper freight deck and a separate pedestrian walk. All remain
PvP-safe and open without membership. There is no delivery payout or
ownership change at these sites in H1.

Haven has a 1,500 m radius. The ship switches flight regimes at 110 m above
the reference sphere with 10 m of hysteresis. The sector
handoff is separate, at 1,350 m altitude outbound and 1,250 m inbound.
Haven Station's deck sits 1,000 m above the port, in Haven's own place. The north-up atlas offers
a port plan and a regional relief map with voluntary navigation pins. Its
third sheet is the system: the sun, the five worlds, the station, you, and the
true distances. It opens first when you are in space. A world marked there has
a brighter name tag in flight. Sizes on it are not to scale.

**The other worlds (#341).** Tidemark, Cinderbank and Ilex stand 150 km from
Haven, the contested world 250 km, the sun 300 km. Each home has a
capital and a station over it; the contested world has three stations, one for each faction,
with that faction's outpost straight under it; and a shuttle flies between every station and
the ground ([WORLDS](WORLDS.md)). By day they
show faintly in Haven's sky. A ship is stopped 2,400 m
over the sun, and told why. The sun does no harm. Defaults chosen, open to review.

**Day and night (#742).** Haven turns once in 90 minutes. The sun comes up in the
port's east, stands 50 degrees high at noon and goes down in the west, and the far
side of the planet is dark while the port is light. Every night has a full moon: on
open ground one sees a person at 40 m without a lamp. Everybody sees the same hour.
Night changes what is seen and no rule. `Y` switches a flashlight, which is the
headlights in a seat that drives or flies; the others see it. Haven Station turns with the planet and
hangs over the port for good. The other four worlds stand still until their turn
comes ([SOLAR-SYSTEM](SOLAR-SYSTEM.md)).

## Vision

A low-poly MMO played entirely in first person, where you crew vehicles with
other players — fly a ship between star systems, land on fantasy planets,
climb out and explore on foot, drive a rover across the surface, then load
back up and leave. Space is the connective tissue; planets are the
destination; **the vehicle is the party bus that carries your friends between
the two.** Charm comes from style (low-poly, flat-shaded, bold color) and feel
(responsive movement, smooth multiplayer) — not from detail.

## Pillars

1. **Feel first** — movement is responsive and weighty, on foot and in the
   pilot seat alike; latency is hidden, never felt.
2. **One continuous first person** — you are always a body behind one pair of
   eyes. Walking, flying a ship, driving a rover: same camera, different
   controls. There is no third-person mode and no orbit cam to fall back on,
   so cockpits, interiors, and hands are part of the game, not scenery.
3. **Vehicles are shared spaces** — a ship is a place several players occupy
   together, not a single-player mount. One flies, the rest are aboard, alive
   and present in the same moving room.
4. **Legible low-poly** — every shape reads at a glance; silhouette over
   detail.
5. **Shared world** — other players are the content: visible, present,
   persistent.
6. **Small worlds, deep pockets** — one system at a time, fully built, not
   half-finished infinity.

## Core loop (target)

The full loop, all of it first person:

1. **Board** — walk up to a ship on foot, enter it, take the pilot seat or any
   passenger seat. Other players board the same ship and ride along.
2. **Fly** — the pilot flies from the cockpit in first person; passengers are
   aboard the moving ship, free to move around its interior, look out, or
   swap seats.
3. **Land** — approach a planet and set down. The transition from space to
   surface happens with the crew inside; nobody is teleported or
   loading-screened apart from their friends.
4. **Disembark and explore** — leave the ship on foot, on a fantasy planet,
   in first person. Gather, quest, fight, find things.
5. **Drive** — surface vehicles (rover and friends) work exactly like the
   ship: board, one drives from the driver's seat, others ride.
6. **Load back up and leave** — return to the ship, everyone boards, take off,
   back to space. Repeat, somewhere else.

Every stage is multiplayer: other players are visible throughout, and the
crew you brought stays with you across all of it.

**Where the milestones cut this loop.** M1 builds step 4 alone: a body, on
foot, on a planet, with other players. Vehicles (steps 1–2, 5) arrive at M2,
and space with its landing transition (steps 3, 6) at M3. The loop is built
from the inside out, because the body is the thing every other step hands
control back to.

## M1 scope (on foot, first person, on a planet)

**In scope**

- **One small round world** — a walkable planet with low-poly terrain, sky, and
  scattered props. No space, no orbit, no other locations. (M1 built it with a
  150 m radius. Since #357 it is Haven, 1,500 m.)
- **You are a body.** The entity a connection controls is a player character
  with a position on the ground — not a vehicle. This is the permanent shape
  of the game (pillar 2); nothing later has to undo it.
- First-person on-foot movement over a curved surface: walk, sprint, jump,
  look, and terrain that pushes back — slopes you can climb, slopes you slide
  off, steps you walk up. "Down" is toward the planet centre everywhere, so
  walking far enough brings you back where you started with no edge, no wall,
  and no wrap seam.
- **First-person camera at eye height on the body.** No chase cam, no orbit
  cam, no toggle — not even as a debug affordance. Per pillar 2 this is the
  only camera the game ever has, so M1 builds it and never builds the other
  one.
- **You have a body.** Look down and you see your own torso, legs and hands —
  the same `char.player` model everyone else sees, with only the head hidden.
  Not a floating camera, and not a pair of disembodied viewmodel arms. Pillar 2
  says you are always a body behind one pair of eyes; this is where that stops
  being a slogan. See "First-person body" below.
- Multiple players on the same surface simultaneously, seeing each other move;
  server-authoritative at 20 Hz.
- Minimal HUD: speed, distance to nearest player, connection state.
- **Nametags** over remote characters — every player is the same low-poly body,
  so without them the world reads as "a player" rather than "Steve". Plain
  text, fading out past ~40 m (beyond that the character is a dot anyway), never drawn for your own body.

**Parked (explicitly out of M1 scope)**

- Vehicles of every kind: ships, rovers, boarding, seats, passengers,
  piloting, control handoff (M2).
- Space, flight, orbit, landing and takeoff transitions (M3).
- Player-vs-player collision — in M1 players pass through each other. (Done 2026-10-02: "Full collision" under "Static colliders".)
- Combat, weapons, damage, health.
- Inventory, gathering, quests, NPCs.
- Economy, accounts, persistence, chat.

## M1 on-foot movement (spec for `netcode` + `frontend`)

This section is a **drop-in spec**: the server tick step and the client
prediction step are the same function, and an implementer can code either
from this section alone. Every number is in the rule table; every rule is a
formula or a named reference to one. There are no prose-only rules in this
section.

- Controls: WASD — move (local to facing); mouse — look; Shift — sprint;
  Space — jump, or climb a ledge in front; Ctrl (hold) — crouch, or slide out of a sprint; C — roll.
- Units: 1 unit = 1 m. Positions are world-space Cartesian with the planet
  centre at the origin.
- **There is no global "up".** Local up is `normalize(pos)` — the radial
  direction from the planet centre. Gravity, the ground test, slope, jump, the
  camera's up vector and the body's tangent plane are all defined against it,
  and every one of them changes as you walk. This is the single fact that
  makes a round world different from a flat one; anything in the
  implementation that hardcodes `+Y` is a bug that only shows up on the far
  side of the planet.
- **No world edge.** A sphere has no boundary, so M1 has no position clamp, no
  invisible wall, and no wrap seam — walking in a straight line returns you to
  where you began. (This deletes a whole class of edge-case bug that a flat
  patch would have needed rules for.)
- **Terrain is a cube-sphere heightfield, and the server owns it.** The server
  generates six `face_grid × face_grid` arrays of surface radii from
  `world_seed` and sends them once on join (PROTOCOL `terrain`). Both ends
  collide against those same arrays — no mesh collision, no collision library,
  and no cross-language noise function that has to agree to the last bit.
  A cube-sphere is used rather than a latitude/longitude grid because it has
  no pole singularity and no bunching, at the cost of six faces and a seam rule.
- Look is **client-authoritative and never predicted**: the client sends its
  view direction as an absolute unit vector `look_dir` in world space. Both
  ends apply the same `clampLook` — the client to its own camera (it must not
  be able to view the poles the server would reject), the server to derive
  body facing — by projecting the clamped vector onto the tangent plane. Aim
  must be instant, and a corrected view is motion sickness. Only position and
  velocity are predicted and replayed.
  - A world-space vector is used instead of a `yaw`/`pitch` pair because on a
    sphere there is no global reference frame for yaw to be measured against —
    any choice has a singularity somewhere on the surface. A direction vector
    needs no frame, stays absolute and idempotent (latest wins, matching the
    rest of the input design), and costs 4 bytes more.

### State

The complete sim state of a body — both ends keep this and nothing else:

| field | type | meaning |
|---|---|---|
| `pos` | vec3, f64 | foot position, world space; `\|pos\|` is the radius from the planet centre |
| `vel` | vec3, f64 | foot velocity, world space |
| `grounded` | bool | in contact with the surface **and** the slope at the contact point ≤ `max_slope` (set by the terrain resolution). This exact boolean is the `grounded` field of the trajectory dump |
| `facing` | vec3, f64 | body facing, unit vector in the local tangent plane; carried so the near-vertical facing-hold (integrator step 2) has a value to keep. Set at spawn; not part of the trajectory dump |

Derived per step (never stored):

```
up         ← normalize(pos)
in_contact ← |pos| − radius(terrain, up) ≤ ground_snap
mode       ← GROUND  if grounded
             SLIDE   if in_contact
             AIR     otherwise
```

`grounded` ⟹ `in_contact` always (the flag is only set while the body is on
the surface), so the three modes partition the state: **GROUND** = walkable
contact, **SLIDE** = contact on ground steeper than `max_slope`, **AIR** =
not in contact.

### Input

The input for a tick is the latest `input` frame received (server) or the
local command state (client) — current state, latest wins (PROTOCOL).
Sanitize before use:

| field | sanitize | default when missing |
|---|---|---|
| `move_x`, `move_y` | each clamped to [−1, 1]; the pair clamped to unit length (a diagonal must not be 1.41× faster); non-finite → 0 | 0 |
| `look_dir` | normalized, then `clampLook` (below); non-finite or shorter than `eps_degen` → the last applied input's look | the spawn look |
| `action_mask` | `0x0001` sprint, `0x0002` jump, `0x0008` aim, `0x0040` crouch (a level), `0x0080` roll (one input per press); other bits ignored | 0 |

- **Axis mapping:** `move_y` is forward (along the facing), `move_x` is right
  (along `facing × up`) — W = +y, D = +x, S is exactly −forward.
  - **The order of that cross product is load-bearing.** This world is
    right-handed, so `facing × up` is the player's right and `up × facing` is
    their left. Written the wrong way round, A and D are silently swapped:
    every other rule still holds, the two sims still agree, and the
    conformance test still passes — because no scripted route strafes. It is
    only visible to a human with their hands on the keys.
- **Silent/missing input:** the server holds the last input it received on
  every tick (PROTOCOL "latest arrival wins"). If it has never received an
  input frame, the defaults row above applies: the body stands still, with
  facing derived from the spawn look. A dropped client keeps walking until
  the 10 s heartbeat timeout despawns it — acceptable, and simpler than a special case.
- **"Previous look" / "previous facing"** — both mean the last applied
  input's look: the server's last received `input` frame (PROTOCOL: the input
  is constant between inputs), or the client's previous-tick local command
  state. "Previous facing" is the facing step 2 would derive from it. Before
  any input, both are the spawn look (see "Spawn").

### Spawn

```
spawn(terrain):
  up       ← spawn_dir
  pos      ← up · radius(terrain, up)         # feet, on the surface along spawn_dir
  vel      ← 0
  grounded ← slopeOK(terrain, up)             # true by the terrain contract (flat spawn disc)
  look     ← normalize((1,0,0) − up·dot((1,0,0), up))     # tangent projection of world +X
  if |look| < eps_degen:
      look ← normalize((0,0,1) − up·dot((0,0,1), up))
  facing   ← normalize(look − up·dot(look, up))    # tangent of the spawn look; the held value from here on
```

With `spawn_dir` (0, 1, 0) this is `pos = (0, radius, 0)` with the initial
look along world +X. The `look` is the connection's initial `look_dir` — the
"last applied input's look" of "Input" until the client sends its first
input, and body facing is initialized from it as in step 2 (then carried
as state). Deterministic: two servers with the same seed and input stream
spawn identically. All players spawn at the same point; bodies pass through
each other (no player-vs-player collision in M1), so overlap is acceptable
and there is no spawn spread in M1. Since full collision (2026-10-02) two
bodies on one spot push apart on the next tick, which is the spawn spread.

### First-person body

*Superseded in part by "First-person body, in the world (Phase 19)" below:
the local player draws torso and legs through the near-cut material; the
rest of this section's rules (head hidden, eye node, upright body, the
first-person arms) stand.*

The local player renders the same character model as everyone else, seen from
inside. That is cheap to say and has four consequences that are not:

- **Hide the head, not the body.** The camera sits at the `eye` node, which is
  inside the skull — so the model carries a separate `head` node that is hidden
  for the local player only. Relying on the near clip
  plane to slice the head away instead produces a visible cross-section
  whenever you look down or a wall gets close.
- **Near clip plane at 0.05 m** (far plane 10 km, for the system in the
  sky). A default 0.1 m near plane
  slices through your own chest when you look straight down.
- **Looking down shows legs and feet, no torso** (2026-10-06). The local body
  draws only its `legs` mesh and what is worn in the `legs` and `feet` slots,
  so you can tell where you are standing; `torso`, `head`, `arms`, hair and
  every piece worn above the waist cast shadows only, so the ground shadow is
  still the whole figure. The drawn legs receive no shadows (the unseen
  torso's shadow lands right on the hips). A torso seen from half a metre above and inside
  read as a hollow shell, never as a chest. The arms you see are the separate
  first-person instance below.
- **The body stays upright when you look down.** Only the camera pitches;
  pitch is not applied to the body. This is already why remote head pitch is
  not transmitted, and it is what makes looking at your own feet work.

**Animation: skinned, clip-driven (since 2026-09-30).** The character is one
skinned body on an armature built by `art/tools/bpy/body.py`, in four meshes
(`torso`, `legs`, `arms`, `head`) with clips for the gaits, the armed gaits, death and
first person. Armor dresses the same skeleton (art/README.md).

**The legs run where the body goes; the chest looks where it aims.** The
bodies carry one jog and one sprint, both straight ahead. For a body that
moves sideways or at an angle the client turns the gait's legs toward its
motion (half at the pelvis, half at the hips, the spine turned back), and for
one that moves backwards it plays the gait in reverse (`BodyTurn`). Every
human body gets it: other players, NPCs on the shared skeleton, and your own
legs and shadow. Nothing on the wire says so: it is read off the motion as
drawn.

**You see where another player aims.** The view pitch in every snapshot
(`pitch_q`) tilts the drawn body: half of it in the back (at most 35 degrees),
the rest in the neck and in the gun, which tips about the shoulders with both
hands on it. So the head and the barrel stand at the whole angle, and level
when the player looks level. With a blade or empty hands only the head and a
little of the back follow. Visual only: hits never read it. An NPC looks
and aims at its target (defaults, open to review).

**You see another player reload.** The gun turns as in the first person, the
left hand goes for the magazine and comes back, for as long as that weapon's
reload takes ([MOVES](MOVES.md) "Shown actions").

**You see what another player does.** A throw, a medkit or a stim, and a hand
reaching for a bag, a chest or a site play from the waist up while the legs
keep running; with a gun in both hands only the left one leaves it (defaults,
open to review). Somebody who gathers by hand puts the weapon away and
strikes with a pry bar, or holds the drill or cutter to the work; at a
station the hands go to it again and again; crafting by hand, picking up a structure, breaching a vehicle, reviving and executing are done
on one knee with empty hands. A flinch or a one-handed swing on the move no
longer stops the legs.

**Gestures.** H lists six (dance, yes, no, fold arms, talk, on the phone); a
click or its number plays one for everybody, with the weapon put away. While
yours plays you see your own body from 3 m behind and the mouse turns the
camera, not the body. A step, a jump, the trigger, a hit or a seat ends it;
yes and no end by themselves (defaults, open to review).

**A jump is seen.** A player off the ground plays `jump` (as long as a jump
on level ground hangs, 0.92 s), then `fall` until it lands, and `land` when
it comes down standing; armed, the gun stays where it was held. It reads the
snapshot's grounded bit. A step or a kerb does not count: only a body rising
faster than 1 m/s, or off the ground for 0.15 s (defaults, open to review).

**First-person arms.** What the eye sees of its own arms and weapon is a
SECOND instance of the same `char.player`, hung under the camera with its eye
on the camera, drawing only its `arms` mesh (its `torso`, `legs` and `head` are hidden) and the armor that covers it,
playing the `fp_*` clips, holding the real weapon in its own `hand.r` -- the
same model other players see. It draws with a depth-squeezed material so it is
never cut by the world or your own chest, and casts no shadow. The local
body's torso, head, arms, their armor and the held weapon are shadows-only: the ground
shadow holds the gun, the eye never sees two pairs of arms.

- **The first-person rule: an arm leaves the frame, it never ends in it.**
  The `fp_*` clips pose the hands where the VIEW wants them (eye space;
  `human.py` "THE FIRST-PERSON RULE"), so the shoulders stay where a body's
  shoulders are -- 0.25 m under the lens and behind it -- and every arm
  exits through the bottom edge, solid, on any body at any aspect. Nothing
  on the arms dissolves or is cut, and first-person meshes are never
  frustum-culled (a skinned mesh's bounds do not follow its pose, so they
  get a 3 m margin; more would let every lamp in town claim one of the few
  lights an object gets on the OpenGL renderer, and grey the hands). A new
  body or hold is checked with the rig's `fp: ... lift=` line: the client's
  framing shift stays under 5 cm. A bigger shift means the clip is authored
  off the view; fix the clip, never lift the arms to it.
- **Hands are solved, not posed per body.** A hold says where the fist
  goes and where the weapon points, once, for every body; the solver in
  `human.py` does the rest: a target past 95% of an arm's length comes in
  toward the shoulder (`comfortable`), the elbow swings to wherever the
  wrist bends least but never above the hand (`reach(toward=)`), a blade's
  edge rolls round the haft before a wrist folds past 60 degrees, and a
  two-handed hold moves the weapon to where the support hand can reach it.
  Fingers close about one hinge each (`close_finger`); a thumb lies across
  the fingers (`wrap_thumb`) or along the gun (`lay_thumb`), never bent on
  the fingers' hinge. The player bodies' empty hands get a last pass on the
  shipped files (`art/tools/fists.mjs`): the thumb rests on the outside of
  the fingers, never in them, and every body's hands turn their backs to the
  eye.
- **Seen from outside, the firing elbow is out, not tucked** (`HandIk.FlareOut`):
  with a rifle or a pistol it is held about 40 degrees out from straight
  down, round the line from shoulder to wrist, so the forearm passes in
  front of the chest and not through the breastplate. The hands, the grip
  and the gun stay where they are, and the wrist keeps to its limits (a
  default, open to review). First person is not touched.
- **Two checks keep it that way.** The build fails (`FP-POSE`) on any
  `fp_*` key, on any body, whose wrist is past 90 degrees (105 mid-swing)
  or whose support hand sits more than 2 cm off the weapon. `make fp-sheet`
  freezes every first-person clip of every body and hold in the client,
  lays them out one sheet per body, and fails on a framing shift over 5 cm.
  Neither can judge looks: the sheets are for eyes, after any change to a
  pose, a body, a weapon's mounts or the framing.
- Hold: the client TRIMS the rifle onto its rear-sight target (lower right
  of the view); empty hands trim by the right hand; a blade is not trimmed.
- **A gun points where it shoots.** At the hip its barrel runs through the
  crosshair 15 m out, wherever the arms' reach has moved it; aimed, the front
  post (or the optic's line) is on the middle of the view. Only a wall ahead,
  a sprint, a reload or the kick of a shot turns it off that line. Framing
  is done by where the gun sits, never by tipping it (it was tipped 7 degrees
  down until 2026-12-25). The self-test checks every gun; the rig's `fp:` line
  prints `bore=` and `sights=`, degrees off the crosshair.
- Aim (right mouse, pointer captured): `fp_ads`, the rear sight on the eye
  line, FOV 60→45, sway and bob ×0.3.
- Recoil kicks the ARMS (back and muzzle-up) and plays `fp_fire`; the camera
  never kicks.
- Reload (R) plays `fp_reload`, stretched to the weapon's `reload_time`.
- Within 1.0 m of a collider or the ground along the view the rifle lowers
  (`fp_lower`), and comes back past 1.25 m.

**No head bob in M1.** Camera bob coupled to a walk cycle is a known nausea
source and this is a first-person game on a round world with a
constantly rotating up vector — there is enough vestibular novelty already.
Add it later behind a setting if the walk feels weightless.

### Terrain sampling (binding on both ends — the shared function everything else calls)

1. Given a direction `d` (normalized world position), pick the face by the
   largest-magnitude component of `d`; face order is `+X, −X, +Y, −Y, +Z, −Z`.
2. Divide the other two components by that largest magnitude to get face
   coordinates `(u, v)` in [−1, 1]. Per-face axis assignment must match the
   `terrain` message layout exactly — this is where a seam bug comes from.
3. Map `(u, v)` to grid coordinates and **bilinearly** sample the radius.
4. Across a face boundary the shared edge samples are duplicated in both
   faces and must hold identical values, so a body walking over a seam sees a
   continuous surface. Generating from 3D noise over the direction vector
   (below) satisfies this **for free** — the shared edge is the same direction,
   so it evaluates to the same radius. Any generator that works in per-face 2D
   instead has to reconcile twelve edges by hand; don't.
5. The surface normal is not radial on sloped ground. Compute it by finite
   differences of the sampled radius — this exact formula, so both ends get
   the same normal from the same field:

   ```
   surfaceNormal(terrain, up):
     k  ← (1,0,0)  if |dot(up, (1,0,0))| ≤ 0.9  else  (0,1,0)
     e1 ← normalize(k − up·dot(k, up))
     e2 ← up × e1
     P0 ← up · radius(terrain, up)
     d1 ← normalize(up + e1·normal_eps)
     d2 ← normalize(up + e2·normal_eps)
     P1 ← d1 · radius(terrain, d1)
     P2 ← d2 · radius(terrain, d2)
     n  ← cross(P1 − P0, P2 − P0)
     if dot(n, up) < 0: n ← −n
     return normalize(n)
   ```

   The fixed `k` and its fallback make the tangent basis deterministic and
   frame-free (no pole). **Slope** = the angle between `n` and local up:
   `acos(clamp(dot(n, up), −1, 1))`. `normal_eps` ≈ 5 m ≈ 1.5 grid cells, so
   the normal averages over the bilinear kinks instead of snapping at every
   grid line.

### Rule table

Implementers treat this as spec — every value is named, unit'd, and justified:

| name | value | unit | justification |
|------|-------|------|---------------|
| `tick_hz` | 20 | Hz | server **and** client-prediction tick (PROTOCOL); `dt = 1/tick_hz = 0.05 s`, fixed on both ends |
| `walk_speed` | 4.5 | m/s | brisk human walk; the faction settlements are 4:27–5:33 from the port |
| `sprint_speed` | 7.5 | m/s | ~30 km/h; the faction settlements in 2:40–3:20 |
| `aim_move_mult` | 0.5 | × | Phase 28: while the aim bit (`0x0008`) is set, on-foot target speed is `walk_speed · aim_move_mult` = 2.25 m/s and the sprint bit is ignored — aim wins. Aiming down sights is a commitment: it tightens the cone and slows you |
| `crouch_speed` | 2.0 | m/s | #496: crouched, the sprint bit ignored; 1.5 while aiming |
| `slide_from`, `slide_ticks`, `slide_speed` | 6.0, 18, 8.0 → 3.0 | m/s, ticks, m/s | crouch at a sprint slides: 0.9 s, slowing linearly, about 5 m |
| `roll_ticks`, `roll_speed` | 14, 6.5 | ticks, m/s | 0.7 s, 4.55 m |
| `move_wait` | 20 | ticks | after a slide or a roll, before the next |
| `climb_min`, `climb_max`, `climb_reach` | 0.5, 1.3, 0.6 | m | #496: a jump with a box or tread top this high, this far ahead, climbs it: a crate, a bench, a railing, not a wall |
| `climb_ticks` | 14 | ticks | 0.7 s: up in the first 8, forward in the last 6 |
| `accel_ground` | 50 | m/s² | `walk_speed/accel_ground` = 0.09 s from 0 to walk — input registers within a tenth of a second |
| `friction_ground` | 8 | 1/s | `v *= exp(−friction·dt)` with no move input: to 9 % of speed in 0.3 s — ~3× slower than the accel ramp, so stopping has weight |
| `accel_air` | 8 | m/s² | 1/6 of `accel_ground` — air control steers, momentum dominates; no friction while airborne |
| `gravity` | 9.8 | m/s² | 1 g toward the planet centre; jump apex 1.03 m, hang time 0.92 s — readable, not floaty. A real body of this size pulls next to nothing; that is ignored on purpose, because the game is about walking, not floating. Lower it for a floatier feel — it is a one-value knob. |
| `jump_speed` | 4.5 | m/s | apex `v²/2g` = 1.03 m, hang time `2v/g` = 0.92 s — clears a `max_step` 0.3 m ledge with margin |
| `terminal_speed` | 60 | m/s | downward radial-speed clamp; a 38 m fall reaches `sqrt(2·9.8·38)` ≈ 27 m/s, so the clamp is a safety valve, not a feel knob |
| `max_step` | 0.3 | m | step height walked up per step; sprinting up a `max_slope` slope rises `sprint_speed·dt·sin 50°` ≈ 0.29 m per step — just under, so the steepest walkable slope is climbable at full sprint |
| `max_slope` | 50 | deg | walkability limit; steeper ground is slid (no friction, no walk accel), not climbed |
| `ground_snap` | 0.15 | m | glue-band margin on top of the per-step downhill drop `|vel|·dt·sinθ`, which the glue condition adds explicitly (`resolve`): the steepest walkable slope (50°) drops `4.5·0.05·sin 50°` ≈ 0.172 m/step at walk and 0.287 m at sprint — the band `0.15 + drop` covers both; on flat ground θ ≈ 0 so the band is exactly 0.15 m and cliff edges stay non-sticky (curvature drop ~0.5 mm → >300× margin, as before) |
| `look_clamp` | 1 | deg | keeps `look_dir` off the exact poles, where the tangent-plane projection that derives facing degenerates; ±89° pitch remains |
| `facing_hold` | 0.1 | — | below this tangent-projection magnitude the look is too near-vertical to define a stable azimuth, so facing holds its carried value (integrator step 2) — avoids body spin on mouse jitter |
| `normal_eps` | 2 | deg | finite-difference offset for the surface normal — ~5 m at the surface, ~1.5 grid cells, so the slope test is not kink-noisy |
| `wall_tol` | 1e-3 | m | bisection tolerance for wall contact — 1 mm, far below the 5 % conformance tolerance |
| `eps_degen` | 1e-6 | — | numeric-degeneracy threshold for direction normalization (unit-vector dot products) |
| `eye_height` | 1.7 | m | camera offset above the foot position; the server's shots, NPC sight and look checks start there too. Crouched 1.1, sliding or rolling 0.8, swimming 0.2 over the water |
| `near_clip` | 0.05 | m | first-person near plane (client only); a default 0.1 m slices through the player's own chest when looking straight down — see "First-person body" |
| `far_clip` | 10,000 | m | first-person far plane (client only): the horizon is 71 m away, the rest is for the station and the worlds in the sky |
| `capsule_radius` | 0.4 | m | body collision radius, declared now so M1 prop collision and M2 vehicle collision have a number; M1 terrain collision uses the foot point and must not use this |
| `capsule_height` | 1.8 | m | body height (client only — the M1 sim does not use it) |
| `planet_radius` | 1,500 | m | the datum: Haven's reference sphere, from `server/data/haven/planets.json` (seed 19308), in `defs` as `planet`. Zones, nodes, structures and the saved player position carry the planet id. The def's radius must equal the terrain's compiled radius (`terrain.HavenRadius`); a server refuses to start otherwise |
| `radius_min` | 1,470 | m | wire-encoding floor: 30 m under the datum. The deepest water bed is 4 m under it |
| `radius_max` | 1,725 | m | wire-encoding ceiling. The generator stops at 210 m over the datum. The 255 m span gives 257 codes per metre |
| `face_grid` | 65 | samples | per cube face, per axis; 6 faces → 25,350 samples, up to ~47 m apart at the surface |
| `spawn_dir` | (0, 1, 0) | unit | spawn plain sits on the +Y cube face (reserved by the terrain spec); the flat disc is guaranteed by the terrain contract |

The horizon sits `sqrt(2 · planet_radius · eye_height)` ≈ **71 m** away over
smooth ground. Hills, masts and the port stand above it and are seen from much
further.

### Integrator (binding per-tick step — both ends run this exact order)

The server tick step and the client prediction step are this one function.
Replay converges only if the step structure matches (ARCHITECTURE "Network
model"). Fixed `dt = 1/tick_hz` = 0.05 s, never a variable frame delta. `f64`
internally on both ends, `f32` only on the wire. Bit-identical determinism is
explicitly **not** required — the server is authoritative and the per-step
rounding difference is far below the 5 % conformance tolerance (ROADMAP
criterion 5). Chasing cross-language float parity is not an M1 problem.

```
step(state, input, terrain, dt):

  # 1. Sanitize input (see "Input")
  (move_x, move_y) ← clamped pair
  (sprint, jump, aim) ← mask bits
  sprint           ← sprint and not aim         # Phase 28: aim wins
  look             ← input.look_dir, or the previous look if non-finite/degenerate

  # 2. Frame and facing — rotation is a direct rule, not a dynamic: facing is
  #    updated from the clamped look every tick, held when the look is too
  #    near-vertical to define a stable azimuth. No smoothing, no angular
  #    velocity, no lerp, on either end.
  up     ← normalize(pos)
  look   ← clampLook(look, up)
  tang   ← look − up·dot(look, up)                 # tangent projection of the look
  if |tang| ≥ facing_hold:                          # stable azimuth (≥ ~5.7° off vertical)
      facing ← normalize(tang)
  # else: facing holds its carried value — a near-vertical look has too short
  #       a tangent to define a stable azimuth, so recomputing would spin the
  #       body on mouse jitter (facing_hold = 0.1, rule table)
  right  ← facing × up                               # right-handed: up × facing is LEFT

  # 3. Mode (from state carried out of the previous step)
  in_contact ← |pos| − radius(terrain, up) ≤ ground_snap
  mode ← GROUND if grounded, else SLIDE if in_contact, else AIR

  # 3b. The move: crouch, slide, roll, climb (docs/MOVES.md parts 4 and 5 have
  #     the rules). A running climb sets pos itself, vel 0, and ends the step. It
  #     may replace the speed below; a running slide or roll replaces the whole
  #     of step 4 in GROUND: vel ← move_to · its speed. Without the crouch and
  #     roll bits, and with no ledge at a jump, the step is what it was, bit for bit.
  move ← stepMove(state, crouch, roll, sprint, jump, ŵ, mode, colliders)
  if move = climb: climb(state); return

  # 4. Acceleration — per mode
  w      ← (move_x, move_y)
  ŵ      ← facing·w.y + right·w.x
  speed  ← walk_speed·aim_move_mult if aim else (sprint_speed if sprint else walk_speed)
  if move = crouch: speed ← 1.5 if aim else crouch_speed
  target ← (ŵ/|ŵ|)·speed  if |ŵ| > eps_degen  else  0    # binary: stick magnitude does not scale speed
  if mode = GROUND:
      if target ≠ 0: vel ← approach(vel, target, accel_ground·dt)
      else:          vel ← vel·exp(−friction_ground·dt)
  if mode = SLIDE:
      n ← surfaceNormal(terrain, up)
      vel ← vel + (−up·gravity − n·dot(−up·gravity, n))·dt   # gravity along the downslope tangent
  if mode = AIR:
      vr ← dot(vel, up)
      vt ← vel − up·vr
      if target ≠ 0: vt ← approach(vt, target, accel_air·dt)
      vel ← up·vr + vt − up·gravity·dt
      if dot(vel, up) < −terminal_speed:
          vel ← vel − up·(dot(vel, up) + terminal_speed)     # clamp downward radial speed only

  # 5. Jump — level-triggered, once per grounded contact
  if mode = GROUND and jump:
      vel ← vel + up·jump_speed

  # 6. Integrate (semi-implicit Euler: the velocity from 4–5 moves the body)
  pos_old ← pos
  pos     ← pos + vel·dt

  # 7. Terrain resolution — the single writer of grounded
  (pos, vel, grounded) ← resolve(pos_old, pos, vel, mode, terrain)

  # 8. A slide or roll that something stopped (< 1.5 m/s over the ground) ends
```

Helpers (both ends implement these exactly):

```
approach(v, target, maxΔ):         # constant acceleration toward target, no overshoot
  d ← target − v
  if |d| ≤ maxΔ: return target
  return v + (d/|d|)·maxΔ

clampLook(l, up):                  # push l to ≥ look_clamp from ±up, preserving azimuth
  l ← normalize(l)
  c ← dot(l, up)
  if c ≥ cos(look_clamp):
      t ← l − up·c
      if |t| < eps_degen: t ← previous facing        # l ≈ up exactly
      return up·cos(look_clamp) + (t/|t|)·sin(look_clamp)
  if c ≤ −cos(look_clamp):
      t ← l − up·c
      if |t| < eps_degen: t ← previous facing
      return −up·cos(look_clamp) + (t/|t|)·sin(look_clamp)
  return l

slopeOK(terrain, up):              # is ground at up walkable?
  return acos(clamp(dot(surfaceNormal(terrain, up), up), −1, 1)) ≤ max_slope

wallSlide(p_old, p_new, terrain):  # p_old on/above surface, p_new below it by > max_step
  f(t) ← |p_old + t·(p_new − p_old)| − radius(terrain, normalize(p_old + t·(p_new − p_old)))
  lo, hi ← 0, 1                    # f(lo) ≥ 0, f(hi) < 0
  while hi − lo > wall_tol:
      mid ← (lo + hi)/2
      if f(mid) ≥ 0: lo ← mid else: hi ← mid
  return p_old + lo·(p_new − p_old)
```

The bisection runs a fixed number of iterations on both ends, so the two
results differ only by float rounding. The search segment is ≤ ~1 m (max
per-step displacement) and the terrain varies on a ≥ 3.3 m scale, so `f` has
a single crossing in practice.

```
resolve(p_old, p_new, vel, mode, terrain):
  up ← normalize(p_new)
  h  ← |p_new| − radius(terrain, up)
  if h < 0:                                        # feet below the surface
      if −h ≤ max_step:                            # step-up, landing, or the normal curvature fit
          p_new ← up·radius(terrain, up)
      else:                                        # wall: the step is too high to climb
          p_new ← wallSlide(p_old, p_new, terrain)
          up ← normalize(p_new)
      vel ← vel − up·dot(vel, up)                  # zero radial velocity
      grounded ← slopeOK(terrain, up)              # in contact; walkable only if the slope allows
  else if mode = AIR:
      grounded ← false                             # still above the surface
  else:                                            # was GROUND or SLIDE
      θ_contact ← acos(clamp(dot(surfaceNormal(terrain, up), up), −1, 1))  # same slope measure as slopeOK
      slope_drop ← |vel|·dt·max(0, sin θ_contact)  # per-step downhill drop on that slope
      if h ≤ ground_snap + slope_drop:             # glue band; flat ground θ ≈ 0 → exactly ground_snap
          p_new ← up·radius(terrain, up)
          vel ← vel − up·dot(vel, up)
          grounded ← slopeOK(terrain, up)
      else:
          grounded ← false                         # ran off an edge, or jumped — airborne
  return (p_new, vel, grounded)
```

Invariants, checked after every step:

- **Never below the surface:** `|pos| ≥ radius(terrain, normalize(pos))`. The
  terrain resolution is the *only* position correction in M1 — there is no
  world-edge clamp (a sphere has no edge) and no altitude clamp (the maximum
  altitude in M1 is the jump apex, ~1.03 m).
- **Tangent velocity in contact:** whenever the body is in contact after a
  step, `dot(vel, up_new) = 0` at the new position. The radial zeroing above
  *is* the velocity re-projection, done at the new position, never the old
  one, so walking across a curved surface cannot accumulate radial drift. On
  flat ground the per-step correction is the curvature fit (~0.2 mm at walk
  speed); a body correcting by centimetres every step on flat ground is a bug
  (velocity not staying tangent), not the model.
- **Gravity is not applied in GROUND mode** — the ground's normal force
  cancels it. Gravity acts in SLIDE mode (downslope tangent) and AIR mode
  (radial) only. This is what keeps normal walking from relying on the
  below-surface snap as its floor.
- **A jump always leaves the glue band on its first tick.** A jump tick adds
  `jump_speed·dt` = 0.225 m of rise; while descending at speed v on slope θ,
  the post-jump height is `jump_speed·dt + v·dt·sinθ` while the glue band is
  `ground_snap + v·dt·sinθ`, so `h − band = jump_speed·dt − ground_snap` =
  0.075 m > 0 for all v and θ — the speed/slope terms cancel, so a jump is
  never re-glued, on any slope at any speed. Combined with the edge case
  "jump requires `mode = GROUND`", this bounds the re-jump cadence of a held
  jump bit to the hang time (0.92 s): the bit cannot re-fire until the body
  lands and `grounded` returns. The margin is exactly `jump_speed·dt −
  ground_snap`; re-check it if either changes.

**Snapshot encoding (per PROTOCOL `entity`):** `pos` and `vel` as stored,
plus the `quat` of the body's orientation:

```
quat = rotation taking the entity's local frame (+X right, +Y up, +Z forward)
       to (right = up_new × facing, up_new, facing)
```

so a remote body stands on its own local ground facing its own facing. The
character model is authored in that local frame. Head pitch is not
transmitted (PROTOCOL) — remote characters look level along their own
horizon. The owning client ignores the server's `pos`/`vel`/`quat` for its
own body except at the reconciliation snap, where it takes the server
`pos`/`vel`, re-integrates the un-acked inputs, and re-derives facing from
its own (client-authoritative) look.

### Edge cases (all resolved)

- **Diagonal input** is normalized in input sanitization — or diagonal
  movement is 1.41× faster than forward, the oldest bug in first-person
  movement.
- **Sprint applies in every direction** — forward, backward and strafe all
  at the same `speed`. Simpler to implement, simpler to predict, and nobody
  has ever enjoyed the alternative.
- **Backward movement is full speed.** S alone is exactly `−facing·speed`;
  there is no backward penalty (the uniform-speed rule above covers it, and
  a penalty would be an untestable feel knob).
- **Sprint with no move input does nothing.** The sprint bit selects the
  target speed; it adds no acceleration of its own. With no wish direction
  the target is zero and the body decelerates through `friction_ground`.
- **Jump requires `mode = GROUND`** — no double jump, no air jump, no slide
  jump. It is level-triggered: holding the bit re-jumps on every landing
  (bunny hop). The client may debounce the bit before sending if that is not
  wanted; the server rule is level-triggered either way. Coyote time and
  jump buffering are parked (open questions), not M1 rules.
- **Slopes steeper than `max_slope` are slid, not climbed:** `mode = SLIDE` —
  no walk acceleration, no friction, no jump, and gravity along the
  downslope tangent, so the body accelerates down the slope. The body is in
  contact but not `grounded`. When the slope below becomes walkable,
  `grounded` flips back and the slide velocity carries into normal walking
  (friction then decays it).
- **`max_step`:** ground within `max_step` above the feet, per step, is
  walked up without leaving the ground. Above that, it is a wall —
  `wallSlide` stops the body at the first contact and cancels the radial
  velocity, so the body slides along the face instead of passing through it.
- **Landing discards radial kinetic energy** — radial velocity zeroed,
  tangential kept. No bounce, no damage (health is parked). A fall at
  `terminal_speed` stops dead at the surface: safety-valve behaviour, not a
  feel.
- **Falling through terrain** is the resolution's `h < 0` branch — the
  mm-scale curvature fit in normal walking, and the cm–m correction only when
  a step, landing or wall is actually hit. The invariant above is the test:
  a body correcting by centimetres every step on flat ground is a bug, not
  the model.
- **Position clamping: none.** No world-edge clamp (a sphere has no edge), no
  altitude clamp. The terrain resolution is the only position correction, and
  the never-below-surface invariant holds after every step.
- **Crossing a cube-face seam must be invisible.** This is the one bug a
  round world adds that a flat patch does not have, and it will not appear in
  a test that walks in a small circle near the spawn point. Any test of
  movement must cross at least one seam.
- **Poles do not exist and must not be introduced.** No `atan2`-based
  latitude/longitude anywhere in movement, orientation, or camera code. The
  cube-sphere has no singularity; adding a spherical-coordinate helper puts
  one back.
- **Input missing (client silent):** the server holds the last input (see
  "Input"); the no-input default is stand-still; a dropped client keeps
  walking until the 10 s heartbeat timeout despawns it.
- **Non-finite input** (NaN/Inf on the wire) sanitizes to defaults, so one
  broken or malicious client cannot poison world state or snapshots.
- **HUD "distance to nearest player" with nobody else in the world:** show
  `—`, not `0` and not `∞` (client rule).
- **Client prediction** uses the identical rule table and this exact
  integrator — divergence is corrected by **replay from `ack_seq`**, not
  blending (ARCHITECTURE "Network model").

### Tuning targets (advisory — the rule table is the contract; this is what it buys)

**Feel: weighty + responsive.** The body answers input within a tenth of a
second but momentum is visible — the asymmetry *is* the feel:

- 0 → walk in 0.09 s (`accel_ground` 50): a direction change registers
  instantly, not after a ramp.
- A full sprint reversal takes 0.3 s (`2·sprint_speed/accel_ground`):
  readable momentum, not inertia.
- Stop in ~0.3 s (`friction_ground` 8): deceleration is ~3× slower than
  acceleration — stopping has weight.
- Jump apex 1.03 m, hang time 0.92 s: a readable hop, not a float.
- Slides above `max_slope` are frictionless: a slide-off is a commitment, not
  a shuffle.

**The ~100 ms interpolation budget.** Remote players are interpolated two
ticks (100 ms) behind the server (ARCHITECTURE "Network model"); the model
must stay smooth through that buffer:

- Max per-tick displacement is `sprint_speed·dt` = 0.375 m, so two buffered
  snapshots are ≤ 0.75 m apart — linear interpolation is smooth over that.
- Worst-case error of linearly interpolating a quadratic (max acceleration)
  across the full buffer is `accel_ground·T²/8` = 50·0.1²/8 ≈ 0.06 m — a
  quarter of the 0.25 m p95 prediction-error budget (ROADMAP criterion 6).
- Local prediction reconciles by replay, so its steady-state error is ~0
  while the two rule tables agree; the budget binds on remote interpolation
  and on transients after a reconciliation snap.
- Any tuning change that raises `accel_ground`, `sprint_speed`, or
  `jump_speed`, or changes `ground_snap`, must re-check this arithmetic. The
  budget is the constraint, not the table.
- The terrain-resolution glue-band arithmetic (per-step downhill drop
  `|vel|·dt·sinθ` vs the `ground_snap + slope_drop` band, and the jump margin
  `jump_speed·dt − ground_snap`) must be re-checked if `sprint_speed`,
  `walk_speed`, `max_slope`, or `ground_snap` changes.

## Terrain generation (Haven)

`server/internal/terrain/haven.go` builds the ground once at startup from the
planet's seed (19308) and the server sends the field to every client. No client
re-derives it, so the noise is not a contract. What must hold is below.

A sample's height over the datum comes from its position on a flat map centred
on the port (metres along the surface, north up), in this order:

1. **Base:** 12 m plus two layers of 3D noise over the direction, large rolling
   ground (±28 m) and grit (±7 m). Noise over the direction, never per face,
   keeps the cube seams continuous.
2. **Ridges:** eight placed hills, 70 to 170 m high. The southern volcanic spine
   and the shoulders around Kiln are among them.
3. **Water:** the inlet north of the port and the eastern river. Their bed lies
   about 3 m under the datum.
4. **Roads and sites:** the ground is levelled along the roads, around the five
   regional sites and at the port. A causeway crosses the inlet, a ford the river.
5. **Limits:** −4 to +210 m, then rounded to the wire's steps of 1/257 m.

Each zone then levels its own site ("Zones and coordinate spaces").

**Must hold:**

- The port, the roads and the sites are walkable, and the port is dry
  (`TestHavenWorld`, `TestHavenCoast`, `TestHavenArrivalWalk`).
- Corridors and level pads are wider than one grid cell. Two samples are up to
  47 m apart, so terrain cannot express anything smaller than about 90 m. Smaller
  interest comes from props.
- All radii are inside `[radius_min, radius_max]`.
- Overhangs are impossible: the field has one height per direction.

The names on the ground, the roads and the distances are in [Haven](HAVEN.md).

### Rocks and surface props (spec for `frontend`)

Loose rocks are **props, not terrain** — scattered client-side, seated on the
sampled surface, oriented radially, and drawn from `world_seed` so every client
scatters them identically. They cost the server nothing and the wire nothing.

| name | value | unit | note |
|------|-------|------|------|
| `rock_count` | ~400 | | over the whole planet |
| `rock_size` | 0.6–1.5 | m | see the collision constraint; the floor rose from 0.3 on 2026-09-29 — the small end read as pebbles (pebbles proper are the client's cluster pass, 0.15–0.45 m, 0–3 per rock) |
| `rock_variants` | 3 | | `prop.rock.a/b/c` — one silhouette at 400 scales reads as a repeating texture |
| `rock_slope_max` | 35 | deg | do not scatter onto near-cliff faces |

- Props have **no collision in M1**, so nothing may be big enough that walking
  through it is jarring — hence the 1.5 m cap. Boulders you can climb on need
  prop collision, and that means the server owns their placement instead.
  (Superseded 2026-10-02: rocks and solid props collide -- "Full collision".)
  A later milestone, not a tuning value.
- Denser scatter on low ground and along ridgelines reads as debris and gives the
  eye something to judge distance by.

## Vehicles and crew (M2 spec)

M2 adds one ship to the M1 world and the crew relation between a body and a
seat. The design direction this section replaces is kept intact as
principles below; everything after the principles is a rule — numbered,
unit'd, and binding on both ends the same way the on-foot table is. The ship
was modeled ahead of this milestone against a frozen seat contract, so the
spec adopts the asset's conventions (seat nodes at the eye points, origin at
ground level) rather than re-deriving them. **Since #456 `ship.v1` is the scout,
a ship for one** ([SCOUT](SCOUT.md)); what is said here about passengers holds
for a vehicle that has seats for them.

**Principles (the M1 design direction, kept as-is):**

- **A vehicle is a place, not a mount.** It is a world entity with an
  interior and a set of seats. It exists whether or not anyone is in it, and
  it keeps its position and velocity when empty.
- **Seats, and exactly one control seat.** A vehicle has one pilot seat and
  N passenger seats. Only the occupant of the control seat produces input
  that moves the vehicle; passengers produce no vehicle input at all. This
  is server-enforced, never a client-side UI lock.
- **Seat claims are server-authoritative.** Two players reaching for the
  same seat is a race the server resolves; the loser is told no. Boarding is
  proximity + interact, never teleport.
- **Passengers are attached, not co-simulated.** A player aboard a moving
  vehicle has a position *relative to the vehicle interior*; the server
  composes that with the vehicle transform.
- **Control handoff is a normal event.** The pilot standing up,
  disconnecting, or dying leaves the vehicle unpiloted and coasting or
  stopping. Another player can take the seat. Nobody is trapped and nothing
  is destroyed by a disconnect.
- **The camera never changes mode.** First person on foot, first person in
  the pilot seat, first person in a passenger seat. Different control
  mapping, same rig — the mount point moves.

The connection drives "the entity whose movement this connection's input
drives" as a lookup, not a fixed field (ARCHITECTURE "Server") — taking the
pilot seat is what repoints it.

### Scope

- One ship per world: entity type `0x0002`, manifest id `ship.v1`. It exists
  whether or not anyone is in it and never despawns in M2 (empty-vehicle
  persistence is M5).
- Boarding, seats, one control seat, control handoff, and
  the "Flight model" below — flown on the M1 planet and set back down.
  **No space, no orbital transition** (M3). The protocol's `parent_id`/
  `seat` fields already support more ships and seats; M2 ships one.
- The interior is **seat-locked in M2** (walkable interiors parked for
  M3+).

### Ship entity and local frame

- Ship state: `pos` (vec3, f64), `quat` (unit, f64), `vel` (vec3, f64),
  `ω` angular velocity (vec3, f64, carried), `grounded` (bool). Same world
  space as a body; the `quat` carries the full attitude — no `facing` (a
  body's facing is one axis; a ship's is all three). `ω` and `grounded` are
  carried state, **not on the wire** (like a body's `facing`): the client's
  predictor carries its own copies and reconciliation (pos/quat/vel snap +
  replay) reconverges them — `angvel_tau` 0.15 s means an ω skew decays
  within a few ticks.
- **Local frame: origin at ground level** — the hull's flat bottom / gear
  contact point, the ship's "feet" — with **+X right, +Y up, +Z forward**
  (right-handed; the same +Z-forward wire convention as bodies, so the
  art's −Z-forward model uses the existing 180°-Y flip). The hull
  (`ship.v1`) is 9 m long (z ∈ [−4.5, +4.5]), 7.6 m wingspan
  (x ∈ [−3.8, +3.8]), 3 m tall (y ∈ [0, 3]), with a canopy ([SCOUT](SCOUT.md)).
- **Collision is at the origin point, exactly like a body's foot point**
  (M1 rule: terrain collision uses the foot point). The hull's volume is
  visual-only: a diving ship's nose can clip terrain visually before the
  origin registers contact — accepted in M2 (a hull-shape collision is a
  post-M2 candidate if the clipping reads as a problem).

### Ship spawn

Deterministic from the world seed, fixed per world:

```
p0      ← spawn_pos = spawn_dir · radius(terrain, spawn_dir)   # the spawn point (0, 1, 0)
bearing ← the spawn facing (tangent projection of world +X at p0 — GDD "Spawn" look)
dir     ← normalize(p0 + bearing · 15)                          # 15 m from the spawn plain
if slope(terrain, dir) > max_slope:
    dir ← normalize(p0 + bearing · (15 + 10·k)), k = 1..7       # first walkable candidate, else the last tried
pos     ← dir · radius(terrain, dir)                            # origin on the surface
up      ← dir
forward ← normalize(bearing − up · dot(bearing, up))
quat    ← basis with +X = up × forward, +Y = up, +Z = forward
vel     ← 0, ω ← 0, grounded ← slopeOK(terrain, dir)
```

15 m sits inside the 25 m spawn flat disc, so the ship is on
contract-guaranteed flat ground **and** visible from spawn — the horizon is
23.7 m, and a ship at 40 m is over it, which kills the milestone's hook
(walk to the ship, board). The ship faces the spawn (bow-on, along the
bearing). Two servers with the same seed park the same ship.

### Seats and occupancy

The seat table is in the ship's local frame. Both ends use these numbers
(the server composes from the table; the client's camera mounts agree); the
`ship.v1` glb's `seat.*` nodes are the same points in the art frame — the
180°-Y flip of this table, (x, y, z) → (−x, y, −z):

| seat | role | `seat_pos` (body origin / feet, m) | `seat_eye` (camera, m) |
|------|------|------------------------------------|------------------------|
| 1 | pilot — the only seat | (0.0, 0.90, +0.85) | (0.0, 2.15, +0.85) |

- **`crew_size` 1** — the owner's decision of 2026-12-25 (#456; it was 3). Friends
  fly their own ship or take the shuttle until there is a bigger one; the wire
  `seat` field is u16, so that is a row and a model, not a wire change.
- **`board_dist` 8 m** — the requesting body must be this far from the
  ship's origin (server-measured at the tick the request is processed).
- **`disembark_local` (2.4, 0.0, 0.9)** m, ship frame — at the foot of the
  ladder, ahead of the wing: outside the hull and inside `board_dist`,
  so a disembarked player can re-board.
- **Boarding** is proximity + interact (E within `board_dist`), never a
  teleport: the player walks up and requests a specific empty seat (the
  `board` message). Server-authoritative, first request processed wins; the
  loser is told no (`seat_result` 1); out of range → 2.
- **Disembarking** is always available (E) at any time — including
  mid-flight at `vmax` and while the ship is airborne. The body is placed
  with the M1 `spawn` placement rule at `ship_pos + rotate(ship_quat,
  disembark_local)` projected radially onto the surface (`pos =
  normalize(p) · radius(terrain, normalize(p))`): on the ground, `vel = 0`,
  `facing` = the ship's forward projected to the local tangent plane (M1's
  spawn-facing fallback when degenerate). The body's pre-boarding state is
  **not** restored. A non-seated disembark request → result 3.
- **A seated body is attached, not co-simulated.** Per tick the server
  composes the snapshot transform: `pos = ship.pos + rotate(ship.quat,
  seat_pos[seat])`, `quat = ship.quat`, `vel = ship.vel`, `grounded =
  ship.grounded`. The body integrator does not step a seated body.
- **A seated body is not rendered** (client rule, binding): a standing
  character at a seat clips the hull (the head pokes through the canopy),
  and a seated pose is a post-M2 art item. The snapshot transform remains
  authoritative data (HUD, seat occupancy, the conformance criteria) — the
  client simply draws no character mesh and no nametag for an entity with
  `parent_id ≠ 0`.
- **One control seat, server-enforced.** Only the occupant of seat 1
  produces input that moves the ship. A passenger's input is read as an
  on-foot frame and its movement ignored — the body is composed from the
  ship. Never a client UI lock.
- **Control handoff is a normal event.** The pilot's connection dies (or the
  pilot disembarks) → the seat frees and the ship runs the same step with
  zero input: `ω` decays (τ 0.15 s), `damp` decays `vel` (half-life 1.4 s),
  gravity descends it, origin-point collision stops it on the terrain.
  Another player can take the seat. Nobody is trapped; nothing is destroyed
  by a disconnect.
- **No body-vs-ship collision in M2** (M1 has no body-vs-body collision): a
  player walking around the parked ship can visually clip the hull until
  they board. Accepted for M2; a post-M2 candidate. (Done 2026-10-02: "Full
  collision".)
- **Who may take which seat**, and changing seats: "Vehicles are things in the
  world" (#309).

### The flight model — M2 context

The base model is the "Flight model" section below, unchanged (first-order
rotation toward the input's target angular velocity, thrust along ship
forward with the `vmax` clamps, `damp` when unthrottled, the same
fixed-step semi-implicit integrator and replay). M2 adds the context it
flies in:

| name | value | unit | justification |
|------|-------|------|---------------|
| `angvel_max_roll` | 2.0 | rad/s | roll capped below `angvel_max` 4.0 (yaw/pitch): the open question — a welded camera rolling at 229°/s is a known nausea source; 114°/s is still lively (a `vmax` lap ≈ 24 s). The pilot keeps the welded camera (pillar 2, one rig); the free-look head goes to the passengers instead. Resolves the open question as a rule-table change, per its own option |
| `k_rate` | 0.0022 | rad/px | mouse-to-rate scale, the M1 `LOOK_SENS` value: a mouse at ≈1800 px/s reaches the yaw/pitch cap, so the mouse feels like M1's look |

The M1 `gravity` row (9.8 m/s²) applies along local −up while the ship is
airborne — same world, one gravity. No `terminal_speed` row: the `vmax`
clamp (40 m/s) caps the descent too.

| `flight_assist` | 1.5 | 1/s | how fast running engines stop a drift nobody asked for (#467): 0.7 s to a third of it, quick enough that the ship goes where its nose points |
| `sink_land`, `sink_ease` | 5.0, 0.8 | m/s, 1/s | the most it sinks under power without thrust: `sink_land + sink_ease · height`. Below `land_speed_max` at the ground, so `Shift` held all the way down lands and never bounces |
| `key_yaw` | 1.2 | rad/s | the yaw of the keys; 5 s for a full turn |

**Engines hold the ship up (#467, owner 2026-12-25).** Gravity does not pull on a
ship whose engines run: with hands off it hovers. They run while a pilot sits in it, until
the pilot switches them off; the switch goes back on for whoever sits down next. With the engines off, or
nobody at the controls, nothing answers and gravity wins.

**Input mapping (pilot seat; PROTOCOL mode 1).** The ship has keys of its own, apart from
those on foot, on the page "Ship" of the bindings; every one can be changed. One key may do
one thing on foot and another in the ship. What works in both (interact, lock, map,
backpack, journal, party, skills) needs a key that neither uses.

- `W`/`S` → `thrust` ∈ [−1, +1] (forward positive; the 0.5× backward factor
  applies in the step)
- `Space`/`Shift` → `lift` ∈ [−1, +1], up and down along the ship's own top
- `A`/`D` → `yaw_rate` = ±`key_yaw` (left positive: right-hand rule about local +Y)
- `Q`/`E` → `roll` ∈ {−1, 0, +1}, left and right (right positive: right-hand rule about local
  +Z, the nose, lifts the left side, +X); the target is `roll · angvel_max_roll`
- `Ctrl` → `action_mask` bit `0x0004` boost (scales thrust and lift, not speed)
- `R` → cruise drive ("Cruise drive" below); `I` → engines off or on, bit `0x0020`
- Mouse: its speed · `k_rate` · the look sensitivity of the settings is a rate. Right and left
  yaw, up and down pitch, and it adds to the keys. The player picks for each way
  of the mouse what it turns (yaw, pitch, roll or nothing) and may turn it round. Unless
  inverted, right is a turn or roll to the right, and down is nose down (a positive
  `pitch_rate`: +Y rotates toward +Z).

Boost on `Ctrl`, engines on `I`, and up being the ship's and not the planet's: accepted by the
owner 2026-12-25.

The client sends the **target rates as values** — current command state,
latest wins, the M1 input semantics — so replay re-integrates the buffered
rates deterministically. The pilot's camera is hull-fixed (below): the mouse
steers the ship, not the view.

**The step, both ends (Go and TypeScript mirror; `ω` carried):**

```
stepShip(s, input, terrain, dt):     # input = (thrust, lift, roll, yaw_rate, pitch_rate, boost, power), sanitized
  if not power:  thrust, lift, roll, yaw_rate, pitch_rate ← 0
  up   ← normalize(s.pos)
  # 1. Rotation — first-order toward the target, ship frame
  ω_t  ← (pitch_rate, yaw_rate, roll · angvel_max_roll)      # about local +X, +Y, +Z
  ω    ← ω_t + (s.ω − ω_t) · e^(−dt / angvel_tau)
  q    ← normalize(s.quat ⊗ axisAngle(ω · dt))   # post-multiply: rotate about local axes
       # (corrected at Phase 5 implementation: the draft wrapped ω in
       #  rotate(s.quat, ·), a world-axis quat post-multiplied — which
       #  contradicts "rotate about local axes"; ω's components ARE the
       #  local axes' rates, so the local form is the one both sims build)
  # 2. Translation — thrust along ship forward, lift along its top (semi-implicit)
  fwd, top ← rotate(q, (0, 0, 1)), rotate(q, (0, 1, 0))
  a    ← fwd · (boost ? accel_boost : accel) · (thrust > 0 ? thrust : 0.5 · thrust)
       + top · (boost ? accel_boost : accel) · lift
  v    ← s.vel + a · dt
  if power:      # stops what nobody asked for: sideways always, then per axis
    k    ← 1 − e^(−flight_assist · dt);  (ahead, rise, side) ← v along (fwd, top, the rest)
    v    ← v − k · side − (lift = 0 ? k · rise : 0) − (thrust = 0 and not space ? k · ahead : 0)
  else if not space:  v ← v · e^(−damp · dt)
  if ‖v‖ > (boost ? vmax_boost : vmax):  v ← v · ((boost ? vmax_boost : vmax) / ‖v‖)
  # 3. M2 context — gravity (airborne only), integrate
  if not in_contact(s.pos, terrain) and not space:
    if not power:         v ← v − up · gravity · dt
    else if thrust = 0:   sinks no faster than sink_land + sink_ease · height
  pos  ← s.pos + v · dt
  # 4. Origin-point collision (terrain), exactly like a body's foot point
  dir  ← normalize(pos)
  R    ← radius(terrain, dir)
  if ‖pos‖ < R:
      pos ← dir · R
      vr  ← dot(v, dir)
      if vr < 0:  v ← v − dir · vr        # kill inward radial velocity
  in_contact ← ‖pos‖ ≤ R + ground_snap    # the M1 margin row, reused
  return (pos, q, v, ω, in_contact)
```

Zero input (no pilot) runs the same step — the "unpiloted ship coasts and
stops" behaviour falls out of the base model's `damp` + τ + gravity, no
special case.

### Camera and rig (client, binding)

The camera never changes mode: one first-person rig, the mount moves
(pillar 2; ARCHITECTURE). The cockpit is a real modeled space in `ship.v1`
(canopy, floor, instruments, stick and throttle, seat) — no hull
culling, no windshield trick: the local seated player sees the interior and,
through the canopy, the world.

- **On foot:** unchanged from M1 (eye height above the feet, radial up, free
  look clamped 1° off ±up).
- **Pilot (seat 1):** hull-fixed. The camera mounts at the ship's
  `seat.pilot` node (`seat_eye[1]` of the table); orientation = the ship's
  attitude (up = ship up, forward = ship +Z — the node carries no rotation,
  so the mount inherits the ship frame). The pilot's mouse never moves the
  camera. In a ship with instruments of its own (`docs/SCOUT.md`) the camera is
  tilted 8 degrees down, so that all of them are in view, and the crosshair, the
  weapon and the hotbar are not drawn over them. In any ship the pilot has no hotbar, and its keys fly.
- **Passenger (seats 2–3):** the seat's eye, free look. The camera mounts at
  the `seat.passenger.i` node; orientation = the client's `look_dir`,
  clamped 1° off ±(ship up) — the M1 clamp applied to the camera's up, which
  for a seated player is the ship's up, not radial.
  The look belongs to the cabin: when the ship turns, climbs or rolls it goes
  along, and the mouse looks about from there. Getting in or out turns nothing.
- **Prediction:** the pilot predicts the ship with `stepShip` (the client
  has the same rules; conformance criterion 6 keeps Go and TS in step) and
  reconciles by replay exactly like the M1 body (snap to the snapshot's
  pos/quat/vel, re-run the buffered inputs). Every other client interpolates
  the ship from snapshots (~100 ms buffer) like a remote entity, with its
  whole rotation (a rover's too: it leans with the ground); a local
  passenger rides the interpolated ship — no prediction for a seated body.
- **HUD (DOM; the diegetic cockpit HUD stays a later option):** ship speed
  while seated (|ship vel|), "press E to board <name>" on foot within
  `board_dist`, the local role (pilot / passenger).

## Flight model (lands with M2)

Written before the milestone order changed and preserved intact: this is
the ship's movement model, used as-is by "Vehicles and crew (M2 spec)".
The M2 context it flies in (gravity, origin-point terrain collision, the
roll cap, the pilot input mapping) is pinned in that section; open space at
M3 revisits the world/spawn rows, not this model.

- Controls: W/S — thrust forward/back; mouse — yaw/pitch/roll rates;
  Shift — boost.
- Rotation: first-order response toward the input's target angular velocity
  (time constant τ).
- Translation: acceleration along ship forward; speed clamped; exponential
  decay when unthrottled (drift with a game-feel half-life).

| name | value | unit | note |
|------|-------|------|------|
| `accel` | 12 | u/s² | base forward acceleration |
| `accel_boost` | 24 | u/s² | with `action_mask` boost |
| `vmax` | 40 | u/s | speed clamp |
| `vmax_boost` | 80 | u/s | speed clamp while boosting |
| `damp` | 0.5 | 1/s | `v *= exp(-damp·dt)` when unthrottled (half-life ≈ 1.4 s) |
| `angvel_max` | 4 | rad/s | target angular velocity per axis |
| `angvel_tau` | 0.15 | s | first-order response time constant |

Edge cases already settled: backward thrust is `accel · 0.5` under the same
`vmax` clamp; boost with no thrust input does nothing (boost scales thrust, not
speed); the same fixed-step semi-implicit integrator and replay reconciliation
apply, with orientation normalized every step.

## Water (#541)

Only a place with a world file has water (docs/FRONTIER.md "Water": the rules in words and the defaults).
Both sims take it from the file each tick; nothing is on the wire. `under` is metres of water over the feet,
0 on dry land and on anything that stands over the water.

| Name | Value | What |
|---|---|---|
| `swim_depth` | 1.0 m | deeper than this a body swims (mode SWIM), and a ground vehicle does not drive |
| wading | `1 - 0.5 x under` | of every speed on foot, NPCs too |
| `dash_depth` | 0.5 m | no slide or roll in more |
| `swim_speed`, `swim_accel`, `swim_drag` | 2.0 m/s, 8 m/s^2, 3 1/s | overweight x 0.75, dragging 1.6 m/s, downed `crawl_speed` |
| `swim_climb` | 0.5 m | the highest edge over the water that jump gets a swimmer onto |
| `body_draught` | 1.5 m | how far under the feet of a floating body are: the eyes, at 1.7, are 0.2 over it |
| `wheel_draught` | 1.0 m | the same for wheels and a ship's gear |
| `afloat_vmax` | 2.0 m/s | a ground vehicle that fell into deep water |

The ground a body or a vehicle meets is `max(ground, water - draught)`, so every rule for contact, falling and
walls is the one for the ground. SWIM: the tangential velocity goes toward the wish at `swim_accel`, or fades with
`swim_drag`; there is no jump, sprint, crouch, roll or slide. Hits: a swimmer can be hit up to 0.3 m over the water.
A ship is landed only where the water is at most 1.0 m deep.

## Phase 5 — space regime, landing, ownership

The flight model above is used as written ("The flight model — M2 context"
pins the step, the input mapping and the camera; the phase number moved, the
rules did not). This section adds the three things Phase 5's criteria need
that no earlier phase specified: where space begins, what a landing is, and
who owns a ship. Same contract status: every number is in a rule table,
every rule is a formula or a named reference to one.

### Rule table

| name | value | unit | justification |
|------|-------|------|---------------|
| `space_height` | 110 | m | the regime boundary, measured from the DATUM and not from the ground below, so it never flickers over a mountain. Haven's highest ground (up to 210 m) reaches above it: a ship over a peak is in the space regime, and it still collides with the ground. Where the ground is a world file (docs/FRONTIER.md) it is 40 m over the file's highest possible ground instead: 800 m on the Contested Frontier |
| `space_hyst` | 10 | m | hysteresis band: ENTER space at `space_height + space_hyst/2` over the datum (1,615 m from the centre), LEAVE at `space_height − space_hyst/2` (1,605 m). A hover exactly at the threshold changes regime at most once (C35) |
| `land_speed_max` | 8 | m/s | max inward radial speed at contact that settles; ~vmax/5 — a deliberate flare, not a formality |
| `bounce_k` | 0.3 | — | a hard landing reflects the radial velocity at this restitution instead of settling: the penalty is the bounce, tunnelling stays impossible either way (the origin-point clamp runs regardless) |
| `land_grip` | 3 | 1/s | tangential decay while grounded — a landed ship slides to a stop |
| `pad_dist` | 35 | m | the landing pad: `pad_dist` from spawn along the spawn bearing rotated −90° about up (the rover parks along +bearing; perpendicular keeps them apart), walkable-retry k = 1..3 at +10 m, as the rover's spawn scan |
| `ship_price` | 600 | cr | above the rifle (250) + typical camp loot: buying the ship is Phase 5's goal, not its opening move |
| `crew_size_ship` | 1 | — | the ship's row in `server/data/vehicles.json`, the "Seats and occupancy" table as written |

### Space regime

Carried state (`space bool`), like `grounded` — hysteresis needs memory, and
it is mirrored onto the wire as the `0x10` flags bit so the client renders
the regime it predicts. In space:

- **gravity off, drag off**: step 3's gravity term and step 2's
  `damp`-when-unthrottled both skip. An unthrottled ship in space coasts —
  Newton, not a half-life; stopping is reverse thrust.
- **everything else unchanged**: rotation model, thrust, the `vmax`/boost
  clamps (the clamp is what makes C36's "no drift off the world" cheap — a
  bounded speed cannot run away), the origin-point collision.

The transition changes NO state but the flag: position, velocity, attitude
and ω all carry through untouched, which is C35's "no discontinuity" by
construction rather than by tuning.

### Cruise drive (#342)

For the long way between worlds. The trip shall take 2 to 5 minutes (owner,
2026-12-24); everything else here is **defaults chosen, open to review**.

**How it feels.** The pilot presses `R` in open space. The drive charges for 4 s
while the ship still flies as usual, then the ship leaps ahead and gathers speed.
It goes where the nose points and turns slowly, like something heavy. Near a
world it slows down by itself and hands the ship back at 80 m/s, 2.5 km above
the surface (3.8 km at the sun), for the pilot to fly in by hand. `R` again, or `S`, drops out
anywhere; the ship is back to normal speed in under 2 s and 1 km. There is no
autopilot and no fuel.

| name | value | unit | justification |
|------|-------|------|---------------|
| `cruise_vmax` | 2,000 | m/s | the longest trip stays under 5 min; at 1,000 the contested world and the sun took over 5 from Haven |
| `cruise_charge` | 80 | ticks | 4 s: a decision, and a warning to whoever is chasing |
| `cruise_ease` | 8 | s | the speed allowed is `80 + d / cruise_ease`, `d` the metres to the nearest zone |
| `cruise_up` | 2 | s | how quickly the speed rises to what is allowed |
| `cruise_turn` | 0.25 | rad/s | most yaw and pitch rate: a half turn in 13 s. Roll as usual |
| `cruise_drop` | 0.5 | s | decay of any speed above 80 m/s once out of cruise |
| `cruise_clear` | 1,250 | m | a zone reaches this far past `enter`: over 10 s at 80 m/s, so a crossing is reserved in normal flight |
| `cruise_station` | 1,000 | m | radius of the zone around a station of open space. None has been there since #742 |
| `cruise_edge` | 400,000 | m | from the centre of open space; beyond it cruise only works inward |

**Zones.** No ship cruises inside a zone: a ball around every world and the sun
(radius `enter + cruise_clear`) and around each station of open space (`cruise_station`; today every station is over a planet, inside its zone). Both
simulations derive them from `system.json`. With today's file: 4,000 m from the
centre of Haven and of the homes, 5,000 m at the contested world, 11,250 m at the
sun.

**The rule, per tick**, in the ship step after the rotation. `d` is the distance
from the ship to the surface of the nearest zone, negative inside one. While the
nose points away from the centre of open space, `cruise_edge − ‖pos‖` counts as
a distance too.

1. *May cruise:* the ship is in the place `space`, in the space regime, has a
   pilot whose input holds the cruise bit, thrust is not negative, and `d > 0`.
   If not, the charge is 0 and cruise is off.
2. *Charge:* if it may and is not cruising, the charge rises by one. At
   `cruise_charge` cruise is on. Until then thrust, boost and turning are
   unchanged.
3. *Cruising:* yaw and pitch targets are clamped to `±cruise_turn`, from the
   tick after cruise starts. Thrust and
   boost do nothing. With `v = max(0, vel · forward)` and
   `allowed = min(cruise_vmax, 80 + d / cruise_ease)`: above `allowed`, `v`
   becomes `allowed`, but loses no more in a tick than in 4 (near a zone that never
   bites; it does when the nose turns outward at the edge); below it,
   `v += (allowed − v) · (1 − e^(−dt / cruise_up))`. Then `vel = forward · v`.
4. *Out of cruise:* the usual step, except that a ship faster than 81 m/s (a
   little over boost, so that no rounding of it counts) is not clamped at once: its limit this tick is
   `max(usual limit, ‖vel‖ · e^(−dt / cruise_drop))`.
5. A cruising ship, or one still slowing down from it, does not collide with
   other ships. Nothing else solid stands outside a zone.
6. Metres flown in cruise earn no piloting XP.

The allowed speed depends only on where the ship is, so it slows for a world it
only passes, and it never enters a zone faster than 81 m/s. Ships that start one
after the other bunch up again on arrival.

Trips by this rule, nose straight at the target, from the surface (or from where a
closed world stops a ship) to the same at the other end, charging on the way:

| | |
|---|---|
| Haven to Tidemark, Cinderbank, Ilex | 2:41 |
| Haven to the contested world | 3:30 |
| Haven to the sun | 3:52 |
| Between homes, or a home and the contested world | 2:29 to 2:30 |
| The longest: the contested world to the sun | 4:56 |

**Who and when.** Only the pilot's seat has it. The crew rides along and cannot
stop it. A pilot who leaves the seat or signs out drops the ship out. Nothing can
damage a ship yet; when something can, a hit shall set the charge back to 0, so
that a fight is not left by pressing a key. Pulling a cruising ship out on
purpose is not part of this.

**The key** is one of the ship's own (`R` unless rebound). It needs running engines. It goes off by itself when the ship drops out.

**On the screen.** While charging: a ring that fills, and a rising sound.
Cruising: the speed, the name of the marked world, its distance and the time
left (the rule above run forward, shown while the nose is within 6° of it), and
streaks of light past the canopy. When it cannot start, or stops by itself, it says
why: `Too close to Haven` (any world, the sun, the station), `Fly out to open space
first`, `Nothing lies out there: turn around` past the edge, `Not in reverse`,
and on a world that is alone `There is nowhere to cruise to here`. In open space a line
says that the drive is ready, and its key.
The world marked on the system map gets a mark on the screen that also shows
which way to turn when it is out of view; at 250 km a planet is less than a
degree wide. Passengers see and hear the same, without the key. Others see a charging
ship's engines glow, and hear it charge within 160 m and leap within 320 m.

### Landing

At origin-point contact (step 4) with inward radial speed `vr`:

- `|vr| ≤ land_speed_max`: settle — kill the inward radial component
  (already the base rule), `grounded ← true`.
- `|vr| > land_speed_max`: bounce — `v ← v − dir·vr·(1 + bounce_k)`
  (the reflected radial at `bounce_k` restitution), `grounded` stays false.
- While grounded: tangential velocity decays `exp(−land_grip · dt)` and
  zeroes under `hold_speed` (the Phase 4 row, reused) — parked is parked,
  ships included. Thrust while grounded works (that is the takeoff).
- **Between places** (server mesh, `docs/SERVER-MESH.md` "A crew") everyone in a
  seat crosses together or nobody does, whoever owns the ship. It is turned away at the border
  when somebody aboard is down, or there is no room for all.
- **On a station's deck** (`docs/SERVER-MESH.md` "The station") the same holds,
  with its flat floor for the terrain and `space` false from the floor to the
  roof. In addition, while thrust and lift are 0 the ship turns upright: each tick by the
  part `1 − exp(−right_rate · dt)` of the angle between its up and the local up,
  `right_rate` 2.0 /s. A ship on its nose would rest on the hull under the floor
  and never have landed.
- **A landed ship stands on its gear** (#458; default chosen, open to review).
  On a planet it turns upright by the same rule once it is grounded, thrust and
  lift are 0 and nobody turns it. Before, it stayed as it came down, on its nose or its side.
- **Solid decks carry a ship as the ground does** (#678): the pads of a base, a roof, a
  bridge. The highest top (no steeper than `max_slope`) under the ship's middle counts as the
  terrain there. One that was more than `ground_snap` over the middle when the tick began does
  not: it is a wall or a roof. A ship whose hull lies on something, with thrust and lift 0,
  slides to a stop by `land_grip` and turns upright until it stands. Both sims have it
  (`shipFloor` in `floors.go`, `Floors.cs`). Before, such a ship was never `grounded` and crept.

### Vehicles are things in the world

The contract is [VEHICLES](VEHICLES.md) (#309). What is in the game: everything
in its "Rules". It holds for every row of
`server/data/vehicles.json` alike.

- **No item.** A vehicle has a record of its own that names its owner. It is not
  carried, sold, dropped or put in a chest. A dock makes one ("Buildings and the dock"),
  and `SA_START` gives one to a new character.
- **It stays where it was left**, with what is in its hold, whoever is online,
  and after a restart.
- **It is locked** (#338), from the day it is made. Its owner and their party do not
  notice. To everybody else no seat and no hold opens from outside, in a safe zone
  neither. The owner locks and unlocks it from a seat or within 8 m. It locks itself
  behind the last one out, unless they switch that off for this vehicle. Nobody is
  locked in. What is nobody's, or public, has no lock.
- **Breaking in** takes a **breach kit** (`tool.breach`: a drill head, a motor and
  avionics at a bench, Engineering 10, 8 s), in contested space, within 3 m of the hull,
  standing still: 45 s for the rover, 90 s for the ship (`lock` in the row), up to a third
  less with Engineering. Moving 0.5 m, a hit, going down, or the vehicle moving loses all
  of that time. Each attempt wears the kit by a quarter, and it cannot be repaired.
  Then the vehicle is open, and still its owner's until somebody takes the controls.
- **The alarm** goes off as it begins. The vehicle howls and flashes, to be heard for
  120 m, until 20 s after the attempt. Its owner and their party read which vehicle it is
  and where, in any place, and what came of it. An owner who was offline reads it at the
  next sign-in.
- **Taking the controls is owning it.** In contested space anybody may take the
  controls of an open vehicle nobody is steering. From then on it is theirs, and the
  old owner is told, now or at their next sign-in. In a safe zone that is refused
  (`seat_result` 4). A member of the owner's party may always, and does not
  become the owner. Passenger seats of an open one are free to all.
- **The hold** opens for the owner and their party, and in contested space for
  anybody, if the vehicle is open.
- **From seat to seat.** `board` from inside changes to another free seat of the
  same vehicle. While it is not at rest and nobody steers, that includes the
  controls, for anybody aboard: nobody is trapped.
- **Signing out** in a seat: back in the same vehicle at the next sign-in, in the
  same seat, or the next free one that is not the controls. The controls only if
  that takes them from nobody. If the vehicle is gone or full, at the port.
- **Left empty in open space** it is put `away` after 10 s, and is back where it
  was when somebody who was saved in it signs in. After 24 h away, or 7 days
  unused, it is **stored** at the place's main port. One that belongs to nobody is
  removed.
- **Stored at a port** (#518, [HANGARS](HANGARS.md)): out of the world, its hold
  untouched, at Haven Port or a station, and brought out at a kiosk of that same port
  only. Free, and nothing is delivered from port to port. A new character's vehicles
  stand at the port the first time, on a server that gives any (`SA_START`).
  - **Taking out:** its owner, on foot, within 3 m of a kiosk. It comes up by the lift of
    the nearest free pad, in 8 s. With none free they wait in the port's line, served in
    turn, one order each. More than 60 m from the kiosk, or gone, they lose their place.
    If nobody sits in it for 2 minutes it goes down again.
  - **Storing:** its owner, at a kiosk with the vehicle within 60 m of one, or from the
    controls while it stands on a pad. Not with somebody else in it, not moving, not
    within 2 minutes of an alarm. Off the pads it is gone at once, without a lift.
  - **By itself:** an owned vehicle on a port's ground that nobody sat in or opened for
    10 minutes is stored there, and its owner told.
  - **While a lift moves** its pad is a solid box, 8.4 by 9.4 m and 2.5 m high. Who stood
    there is put beside it. The vehicle cannot be boarded, opened or pushed.
- **Public**: the rover at the spawn, and the station's loaner (SERVER-MESH "The
  station"). They are nobody's and stay so.
- **The shuttle** between Haven Port and Haven Station flies by the clock with a
  crew of its own, and takes whoever is aboard: [SHUTTLE](SHUTTLE.md). Everything
  else here about owners, holds, towing and stealing does not apply to it.
- **Where it is put down**: 5.5 m in front of the dock, or the pad scan above. A
  place within 6 m of another vehicle is skipped. With the row full (seven
  places) it stands on the nearest clear ground around its end: walkable, 8 m from
  any vehicle, player or building and 4 m from anything solid. Two are never put
  into one another.
- **What the player sees** (*defaults, open to review*). The prompt at a vehicle
  says what a press does: "drive" or "fly" your own, a friend's or a public one,
  "ride along" where the controls are taken or not yours to have, "STEAL", in red,
  where taking them makes somebody's vehicle yours, "take it" for one without an
  owner. Where the controls are free but not yours to have, and no other seat is
  free, it says who may take them, not "no free seat". Holding the key opens the hold where it may be opened. In a seat a tap
  gets out; holding changes to the controls if they are free and may be had, else
  to the next free seat. Your vehicles are on the compass, the nearest of each kind,
  with the distance, seen or not. The map shows all of them, and lists where the
  others are: stored and at which port, left in open space, or at another place. The backpack's button
  **Vehicles** opens the same list beside the bag, with each one's picture, description,
  place, lock, hold and seats, and a button that pins it on the map. When one is taken,
  a line under the compass says which and by whom, at once or at the next sign-in.
  A stranger's vehicle does not show that it is locked: the first press finds it out, and
  then the prompt says "LOCKED" and, with a kit in the bag, "hold to BREAK IN". The key
  L turns the lock of your own; held, it switches whether it locks itself. An alarm at
  yours or your party's is a line too, and marks the vehicle on the compass, before any
  other, and on the map while it lasts and for 2 minutes after.
- It coasts with nobody at the controls (zero-input step) and is never destroyed.

A guest without a token has nothing saved, and so their vehicles last as long as
the session: afterwards those are nobody's.

All of Haven's ground is a safe zone today, so on Haven's world vehicles can
change hands only in open space, and there is nowhere yet to break into one: nobody
walks in open space. It needs contested ground.

Spec for `netcode` + `frontend`, same contract status as the on-foot rules:
every number is in the rule table; every rule is a formula or a named
reference to one. There are no prose-only rules in this section. "Seats and
occupancy" applies to the rover **as written** (board/disembark semantics,
result codes, `board_dist`, composition, one control seat, handoff) — only
the seat table and `disembark_local` below are rover-specific.

The drive model is deliberately simpler than flight: no angular velocity
state, no boost, no first-order steering response. Yaw is applied directly
from the steer input, the wheels' job is done by a lateral-grip decay, and
the terrain does the suspension — the rover's origin follows the surface the
same way a body's foot point does. State is `pos/quat/vel` (f64) plus
carried `grounded`; nothing beyond the wire triplet plus one bool.

### Rule table

| name | value | unit | justification |
|------|-------|------|---------------|
| `accel_drive` | 8 | m/s² | 0 → `vmax_drive` in 2 s; brisk without out-accelerating the 20 Hz correction loop |
| `vmax_drive` | 16 | m/s | ~3× a sprint — walking should feel slow beside it, steering should still be possible at full speed (`steer_rate` gives a 13 m turn radius) |
| `steer_rate` | 1.2 | rad/s | full-lock U-turn in ~2.6 s; skid-steer — a stationary rover can turn in place |
| `grip` | 6 | 1/s | lateral velocity half-life ~0.12 s: a hard turn drifts for a beat, then bites |
| `damp_drive` | 0.8 | 1/s | coast half-life ~0.87 s — lifting throttle is a brake, there is no brake input |
| `hold_speed` | 0.1 | m/s | static friction: with no throttle, a tangential speed under this zeroes outright — parked is parked, an exponential decay alone never reaches zero and a parked rover would creep downhill forever |
| `drive_slope_max` | 40 | deg | throttle authority cutoff; less capable than feet (`max_slope` 50), so the last stretch of a climb is on foot. Uphill only (2026-10-07): past it, throttle that drives the rover downhill still works — a rover never wedges |
| `rover_spawn_dist` | 20 | m | deterministic parked spawn along the spawn bearing (pseudocode below) |
| `crew_size_rover` | 2 | — | the rover's row in `server/data/vehicles.json`, with the seats, hull and hold (`docs/VEHICLES.md`): 1 driver + 1 passenger; the wire `seat` field is u16, more later is a table change |

Reused M1/M2 rows, by reference: `tick_hz`/`dt`, `gravity` (9.8, along local
−up, always), `ground_snap` (0.15 m), `eps_degen`, `board_dist` (8 m), and
the reverse rule from the flight model: negative throttle accelerates at
`accel_drive · 0.5` under the same clamp.

A row of `vehicles.json` may have its own numbers in `drive` (#542): `vmax`, `accel` and
`steer` stand for `vmax_drive`, `accel_drive` and `steer_rate` everywhere below. `brake`
is the `a` of step 4 while the throttle is against the way it goes
(`throttle · dot(vel, h) < 0`); without it that is as below. Only the freight truck has a
`drive`: 18 m/s, 3.5 m/s², 0.7 rad/s, brake 6 m/s². So it takes 5 s to its top speed,
turns in 26 m there, and stops in 22 m when the throttle is let go or in 27 m on the brake.

### `stepRover` (both sims, bit-for-bit intent — C30 diffs at ≤ 1e-6)

Input is sanitised first: `throttle`/`steer` clamped to [−1, 1], non-finite
→ 0. `up`, `h` (heading), `n` (ground normal) are unit vectors. Projection
fallback: wherever a projection is degenerate (`‖·‖ < eps_degen`), fall back
to `rotate(quat, +Y)` projected the same way, exactly as M1's spawn-facing
fallback.

```
1  up ← normalize(pos)
2  h  ← project rotate(quat, +Z) onto plane ⊥ up, normalized  (fallback above)
3  if grounded and steer ≠ 0:
       h ← rotate_about_axis(h, up, −steer · steer_rate · dt)
       (positive steer turns toward local +X, i.e. right; the sign is the
        right-hand rule about up)
4  if grounded and throttle ≠ 0 and
     (slope(terrain, up) ≤ drive_slope_max or dot(h·sign(throttle), downhill) > 0):
       (downhill ← normalize(g − n·dot(g, n)), g = −up, n = surface_normal(terrain, up))
       a ← throttle > 0 ? accel_drive : accel_drive · 0.5
       vel ← vel + h · (throttle · a · dt)
5  vel ← vel − up · (gravity · dt)
6  if grounded:                       # grip and coast, tangent-frame split
       vr ← dot(vel, up);  vt ← vel − up·vr
       vf ← dot(vt, h);    vlat ← vt − h·vf
       vlat ← vlat · exp(−grip · dt)
       if throttle = 0:
           vf ← vf · exp(−damp_drive · dt)
           if vf² + ‖vlat‖² < hold_speed²: vf ← 0; vlat ← 0   # parked is parked
       vel ← up·vr + h·vf + vlat
7  vt ← vel − up·dot(vel, up)
   if ‖vt‖ > vmax_drive: vel ← vt · (vmax_drive/‖vt‖) + up·dot(vel, up)
8  pos ← pos + vel · dt
9  u' ← normalize(pos); R ← radius(terrain, u')
   if ‖pos‖ ≤ R + ground_snap:
       pos ← u' · R
       vr ← dot(vel, u'); if vr < 0: vel ← vel − u'·vr
       grounded ← true
   else: grounded ← false
10 n ← grounded ? surface_normal(terrain, u') : u'
   h' ← project h onto plane ⊥ n, normalized (fallback above)
   quat ← quat_from_basis(+X = n × h', +Y = n, +Z = h'), normalized
```

Steps 3, 4 and 6 are grounded-only: airborne, the rover is a ballistic
brick — no steering, no throttle, no grip, which is what makes crests feel
like crests. The one collision the rover has is step 9's origin point,
exactly like a body's foot point ("Vehicles and crew": hull volume is
visual-only, and there is no body-vs-vehicle collision). Superseded
2026-10-02: step 8b pushes the hull out of everything solid ("Full
collision").

### Wheels on decks, ramps and kerbs (#542)

The tops of boxes and treads carry wheels as the terrain does, in both sims
(`server/internal/sim/floors.go`, `client/shared/Sim/Floors.cs`). A vehicle with no
box near it steps exactly as above.

| Param | Value | Unit | |
|---|---|---|---|
| `drive_step` | 0.35 | m | a kerb this high is driven onto, and off, without leaving the ground |
| `max_slope` | 50 | deg | a steeper top is a wall; past `drive_slope_max` (40) a floor refuses throttle uphill, as the terrain does |

- **Which floor (step 9).** The highest top under the vehicle's **middle**, or the terrain if
  that is higher. The top's plane is compared with the wheels twice: where the tick began,
  and where it ends, against the plane the vehicle stood on. It is a floor if it was not more
  than `drive_step` over them both times, nor more than `drive_step` (in the air
  `ground_snap`) under them both times. So a deck overhead is never one, and a ramp, its top
  and its foot are followed at any speed. Two floors with a gap of up to 0.1 m are one.
- **Which box is a wall (step 8b).** A box the hull touches is left to step 9, and pushes
  nothing, if its top is no more than `drive_step` over the wheels at the touch or under the
  middle, for a ramp only within its width, or if a ramp ahead leads up to it. Everything else
  pushes the hull out: walls, railings, the side of a ramp, the side of a deck.
- **Heading (step 10)** on a box is lifted straight up onto it, not turned onto it, or a
  slope would pull the nose round.
- **Over an edge** it goes by its middle. While the tail still lies on the edge it stays up,
  and throttle at half `accel_drive` still pushes it on; then it falls.
- **No floor for wheels:** other vehicles, a ship's ramp among them.
- **Getting out** on a deck, one stands on the deck. If there is no floor or no room on the
  usual side, it is the other side, behind or ahead of the vehicle.
- **Drawn**, the axles stand on what is under each of them (`VehicleStance.cs`), so the nose
  of a long one goes up a ramp before its middle does. Nothing is sent, and on the terrain
  alone nothing changes.

### Rover seats

Rover local frame, +X right / +Y up / +Z forward, same conventions as the
ship's seat table. The glb's `seat.driver` / `seat.passenger.0` nodes are
these points in the art frame — the 180°-Y flip, (x, y, z) → (−x, y, −z).

| seat | role | `seat_pos` (body origin / feet, m) | `seat_eye` (camera, m) |
|------|------|------------------------------------|------------------------|
| 1 | driver — the only control seat | (+0.32, 1.08, +0.20) | (+0.32, 1.68, +0.20) |
| 2 | passenger | (−0.32, 1.08, +0.20) | (−0.32, 1.68, +0.20) |

`disembark_local` **(+2.2, 0.0, 0.0)** m, rover frame — +X side, 2.2 m from
the origin: outside the hull, well inside `board_dist`, so a disembarked
driver can re-board. Placement follows the "Seats and occupancy" disembark
rule verbatim (radial projection onto the surface, `vel = 0`, facing = rover
forward projected to the tangent plane), on a deck onto the deck ("Wheels on
decks, ramps and kerbs").

### Deterministic spawn

The ship's deterministic-spawn pseudocode ("Vehicles and crew", M2 spec)
applies with `rover_spawn_dist` in place of the ship's 15 m: a candidate
point `rover_spawn_dist` from spawn along the spawn bearing, walkable-retry
`k = 1..7` at +10 m steps, quat basis `+X = up × forward, +Y = up,
+Z = forward`. One rover, spawned at world build, entity type `0x0005`,
def `vehicle`, asset `vehicle.rover.v2`.

### Tuning targets (advisory — the rule table is the contract)

- Flat ground, full throttle: ~2 s to `vmax_drive`, top speed pins at 16 m/s.
- Full-speed full-lock: settles into a ~13 m-radius circle, drifting visibly
  for the first ~0.3 s of the turn.
- A 45° slope stalls the climb (throttle authority cut at 40°); gravity plus
  grip walks it back down without spinning.
- Lifting throttle at `vmax_drive` coasts to under 2 m/s in ~3 s.

## UI style guide — Scrapyard Comic (Phase 8)

The interface is a device the character also sees (the Borderlands rule),
drawn with comic-ink conviction over a scavenger world. Every screen is
reviewed against THIS section; a screen that needs a color or rule not
listed here adds it here first.

### Palette

| token | hex | used for |
|---|---|---|
| `ink` | `#091422` | base panel and text on light backgrounds |
| `slate` | `#122537` | raised cards and fields |
| `steel` | `#30465D` | bar troughs and keycaps |
| `edge` | `#3D5871` | dividers and outlines |
| `cream` | `#F4F8FF` | primary text |
| `dust` | `#C1CEDE` | supporting text |
| `amber` | `#FFCA78` | credits, selections, primary actions and crits |
| `danger` | `#FF4A3D` | damage and hazards |
| `short` | `#FFAC94` | low health and missing resources |
| `shield` | `#80DCFF` | information and progress |
| `good` | `#94EDC4` | confirmations and gains |

Rarity ramp (border band on item cards, name tint in lists):
`common #B8B8A8` → `uncommon #4FD15C` → `rare #3FA9FF` →
`epic #B45CFF` → `legendary #FF9B1A`. Unknown rarity renders as common.

### Panel construction

- Place raised cards on dark ink panels. Use a thin edge and an amber
  rail on selected rows. Pair the color with a label or a pointer.
- One corner (top-right by default) carries a **12 px notch cut** — the
  silhouette that says "this game" at a glance.
- Keep text level and align related values in columns. Use short cyan
  section headings with a divider above dense groups of controls.

### Typography

Display face: one vendored OFL font (condensed, chunky — headers, big
numbers, damage popups). Use the engine sans for reading. Target 18 px
body copy, 16 px captions, 22–28 px headings and HUD numerals, and
18 px damage numbers (26 px for critical hits).

### Combat feedback

**Esc → Settings → Combat & motion** saves local preferences separately
from interface scale. Reset combat & motion restores the standard palette,
white cross and dot at 100%, normal motion and all six notifications.

- Team markers use circles for allies, triangles for enemies and squares
  for neutral contacts. Blue & gold and Mint & violet are alternatives to
  Standard. They preserve faction crests and use a diamond for a confirmed
  kill. A headshot still has a larger marker.
- Choose cross and dot, cross alone or ring and dot. Preview white, yellow,
  cyan or pink on light and dark backgrounds. Size adjusts stroke length,
  thickness and dot size from 75% to 150%. The same sight preferences
  apply on the training range.
- Reduced motion cuts cosmetic walking bob by 85% outside aim transitions
  and removes the upward drift of damage numbers.
- Independently toggle hit markers, armor result text, damage numbers,
  incoming direction, the headshot sound and war updates. Turning off
  war updates leaves the capture objective visible.

All options use the existing visibility checks, hit events, marker
durations and incoming sectors. No extra contacts, bearings or hit
information are available. Weapon spread, sight fade, camera, recoil,
aim transitions and damage rules stay unchanged.

- **Damage numbers**: spawn at the hit's world point, drift up 0.8 m
  over 0.6 s while fading; `cream` normal, `amber` + size 26 crits;
  stacking hits offset horizontally so volleys read as counts.
- **Incoming damage**: a 500 ms `danger` arc at the screen edge in the
  attacker's direction (eight sectors is enough).
- **Hit marker**: a 120 ms four-tick cross at the reticle on a landed
  shot; `amber` when the target dies.

### HUD layout (the permanent cluster)

Bottom-left: health bar (trough `steel`, fill `danger`, numeral inside)
with the shield bar (`shield`) above it. Bottom-right: ammo as
mag/reserve split — mag in display type at 22, reserve smaller in
`dust` — with credits (`amber`) above. Top-center: the compass strip —
a bearing tape with `ink`-outlined markers (shop, rover, own ship, camp,
spawn). Prompts ("E · talk", notices) stay bottom-center. The flight
readout replaces the ammo cluster while seated in a ship.

### Display and settings (Phase 13)

The UI is laid out for **1920×1080** and the window scales it as one
piece (Godot `canvas_items` stretch, `expand` aspect): a 1280×720
window draws everything at two thirds, a 1440p window at 1.33×, a wider
aspect gains margin rather than distortion. Nothing overlaps because
the window shrank. Three display modes — **windowed**, **windowed
fullscreen** (borderless at the desktop size, the default) and
**fullscreen** (exclusive) — on a SETTINGS page off the Esc menu, with
a **UI scale** slider (0.75–1.5×, on top of the window scaling) and
**mouse sensitivity** (0.25–3×), and four volume sliders (below). All
persist in `user://sa.cfg` `[settings]` and apply at boot. The rig controls
its own window mode and uses an isolated profile for menu checks.

**Esc → Settings → Accessibility & HUD** opens the reading controls.
Interface scale ranges from 75% to 150%. Text size ranges from 90% to
125% independently, with a sample objective for comparison. Large panels
fit the viewport, paired inventory and counter panels share one scale,
and narrow rows move status below the name. Fixed spaces such as item
slots may limit the type size to keep the full label visible.

Expanded keeps the familiar credits, weight, keys and objective guidance.
Compact keeps health, ammunition, the next step and urgent prompts.
Move the tracker left or right, bring the side panels inward or raise the
bottom readouts and quick slots together. The aiming point stays centered.
Reset interface & HUD restores 100% sizes, Expanded, a right-hand tracker
and the original margins. It preserves audio, display mode and controls.

**Sound (#326).** Every sound plays through one of three buses, Effects,
Ambience and Interface, under a master with a limiter. Each has a slider on
the SETTINGS page. The training station has no menu, so `-` and `=` step
the master volume there. Recorded sounds come from `art/sfx/` by name
(`art/README.md` "Sounds"); a synthesized one plays where a gun has no
recording yet. At most 32 one-shots play at once: past that the oldest
placed one stops, never the player's own. A sound behind cover is muffled.

The station is heard as well as seen: air and hum, boots on the deck, the
bay and the bench at work, the gate, the pistol and its steel targets, the
shuttle from hatch to touchdown. A sound for a step of the training plays
when the server's frame says it happened, so a refused action is silent. A
reconnect replays none of them. Guns are mechanical first, with a short
electric tail well below the crack (owner, 2026-12-24).

A ground vehicle is heard while somebody drives it, by the driver and by
everyone near. Every buggy has an electric drive that whines, each its own:
the plain one clean, the Rivet's low and geared, the Lumen's high and smooth,
the Switchback's two motors beating against each other. The two-seaters are
mild, not muscle (owner, 2026-12-24): a V4 in the first rover, a V6 in the
utility, a slow V8 in the Rivet, a flat four in the Switchback, and a heavy
electric drive in the Lumen. The freight truck has the V8 turned lower, with six gears. An engine idles, pulls and changes gear; an
electric drive that stands is silent. All of it follows how the vehicle is
drawn moving (`MotorRules.cs`), with the tyres on dirt under it.

**Controls.** A CONTROLS page off the same menu lists every game key
(move, sprint, jump, crouch, roll, interact, reload, swap, the five panels, the ten
hotbar slots) and rebinds one on a click and a key press; Esc cancels,
a key already in use swaps with the one vacated, RESET DEFAULTS puts
WASD back. Binds are physical keys (WASD is WASD on any layout) and
show as the user's own keycap; the hotbar cells relabel with them. Enter
(chat), Esc (menu), F3 (debug) and the mouse buttons are fixed. Saved in
`user://sa.cfg` `[keys]`.

### Launcher (Phase 15, a separate executable since #196)

The game does not open into an update. A small **launcher** owns the
update, the sign-in and the server line, and starts the game on PLAY.
Since #196 it is its own executable (`client/launcher`, .NET 10 +
Avalonia, self-contained for `win-x64` and `linux-x64`), not a scene in
the Godot client: a player signs in and updates without loading the
engine, and Velopack's hook runs never show a window. One Velopack
package holds both executables.

**Layout of a build** (`client/build/<linux|windows>/`, the CI artifacts
`client-linux` / `client-windows`, and Velopack's `--packDir`):

```
SpaceAdventure.exe | SpaceAdventure.x86_64    the launcher: the package's main exe, under
<the launcher's runtime files>                 the name the single game exe had, so shortcuts,
                                               installs and pack.sh's --mainExe are unchanged
game/SpaceAdventure.exe | game/SpaceAdventure.x86_64   the Godot export
game/art/…                                             the staged art, beside the game exe
```

**Hook runs show nothing.** `VelopackApp.Build().Run()` is the first line
of the launcher's `Main`; an install/update/uninstall hook run
(`--veloapp-*`) exits there, before any window. The Godot client no
longer references Velopack, and its window opens as a normal game window
(no transparent boot window, no launcher/game curtain).

**A window that cannot open says why** (#202). If Avalonia cannot start
(no display, a missing system library, any exception before the window is
shown), the launcher writes two lines to stderr and to `launcher.log` and
exits 1: `launcher: cannot open its window: <why>` (no `DISPLAY` /
`WAYLAND_DISPLAY`, an X display that does not answer, or the missing
library by name, e.g. `libfontconfig.so.1`), then the exception's own type
and message on one line. A crash after the window is up is not caught and
behaves as before. The Linux host requirements are in docs/RUNBOOK.md
"Linux client host requirements".

**A missing libssl says why too** (#207). On Linux, once it holds the
launcher lock (below) and before Avalonia starts (not for `--selftest` / `--shot`, which make no HTTPS call), the
launcher `dlopen`s the libssl names .NET 10's OpenSSL shim tries, in its
order (`opensslshim.c`: `libssl.so.$DOTNET_OPENSSL_VERSION_OVERRIDE` when
set, then `.3`, `.1.1`, `.1.0.2`, `.1.0.0`, `.10`, `.4`). If none loads it
writes `launcher: cannot start: missing system library libssl …` (with
the package to install) and the names tried, to stderr and
`launcher.log`, and exits 1. Without the check the window opened and the
process aborted natively on the first HTTPS call a second later, logging
nothing. The check fails open: if it throws, the launcher starts.

**Window.** Sunward Divide opens in a centred 1024 × 576 window. The sunrise artwork sits behind a separate vector wordmark and the live controls.

| Region | Content |
|---|---|
| Left | Sign in or create an account. Once signed in, show the email, PLAY and SIGN OUT. |
| Below account | When the last PLAY did not lead to a running game, why (#208, below); then update status and download progress |
| Footer | Server status, build label and QUIT |

**Name and icon.** Players see **Sunward Divide** and the emblem tile
(`client/icon.ico`, `client/godot/icon.png`, both made by
`art/tools/gen_app_icon.mjs`) on the shortcuts, both exes, both windows, the
taskbar and Setup. On an update Velopack renames the shortcuts it made and
refreshes their icon. The technical names stay `SpaceAdventure` (package id,
exe names) and `Space Adventure` (Godot's `config/name`, so the settings
folder): changing them would orphan installs and settings.

**Update line, binding states** (the `Launcher` model is a pure state
machine, checked by the launcher's `--selftest`):

| State | Line | PLAY |
|---|---|---|
| `Checking` | `CHECKING FOR UPDATES…` | disabled |
| `Updating(p)` | `UPDATING TO v1.0.42 … 37 %` + bar | disabled |
| `Restarting` | `RESTARTING…` (Velopack swaps and relaunches into the launcher) | disabled |
| `UpToDate` | `UP TO DATE · v1.0.42` | enabled |
| `DevBuild` | `DEV BUILD · not installed, no update check` | enabled |
| `Offline(reason)` | `UPDATE CHECK FAILED · playing the installed build` (reason in the log) | enabled |

Rules: the feed is `https://downloads.sunwarddivide.com` (docs/RUNBOOK.md
"Where the downloads live"; `SA_UPDATE_SOURCE`, a local dir
or URL, overrides it for a test); not installed is `DevBuild`; the check
is given 5 s before it is declared `Offline` (an unreachable feed must
never keep anyone out of the game — Phase 6's rule, kept); a download
that fails mid-way is `Offline` too, not a half-applied client, and so is
a download whose progress has not moved for **120 s** (the stall guard;
before #196 a stalled download left PLAY dark for good). So is an update that
we did not sign (docs/RUNBOOK.md "Signing the updates"): nothing of it is
downloaded. If only a delta is not signed, the full package is taken. A found update
downloads with the bar, shows `RESTARTING…`, hands the swap to Velopack
(`WaitExitThenApplyUpdates`, restart, the launcher's own arguments) and
exits; the restarted launcher shows `UpToDate` and waits for PLAY.

**Public names.** The site lives at `https://sunwarddivide.com`; the game
and launcher use `api.sunwarddivide.com` (`/ws`, `/api/*`, `/version`).
Pages asked for on `www.` or `api.` redirect to the site. The site calls
`/api/*` on its own host, so its cookie stays same-origin. The earlier
public name is retired (#237).

**Server line.** `SERVER · ONLINE · 3 PLAYING` from `GET <site>/api/stats`
(`online`, `players`) where `<site>` is the game URL's host over http(s)
(`wss://api.sunwarddivide.com/ws` → `https://api.sunwarddivide.com`,
`ws://127.0.0.1:18080/ws` → `http://127.0.0.1:18080`), polled every 10 s
while the window shows; `SERVER · UNREACHABLE` on any failure. PLAY is
never gated on it. The game URL is the game's own rule: `-serverUrl`
(anywhere in the launcher's arguments), else `SA_SERVER_URL`, else the
public `wss://api.sunwarddivide.com/ws`.

**PLAY** (enabled when the update state allows it AND signed in) starts
`game/<exe>` beside the launcher with:

- the launcher's own command-line arguments, forwarded in order (its own
  flag, `--autoplay`, removed), so `SpaceAdventure.exe -- -serverUrl
  ws://host:port/ws` reaches the game as before;
- the session already written to the game's `user://sa.cfg` (below) —
  nothing secret on a command line;
- `SA_BUILD_VERSION=<the installed version>` in its environment (unset
  when not installed): the game's build label is `v<it> · <sha>`, else
  `dev · <sha>`;
- `SA_UPDATE_MARKER=<path>` in its environment (below).

The window then **hides**; the launcher process stays alive, hidden,
until the game exits (a Linux AppImage unmounts when its main process
ends, and one code path serves both platforms). On Linux it sets the
game's exec bit first if a copy lost it. **QUIT** quits.

**PLAY that cannot start the game says why** (#208). On Linux, PLAY
first loads the X11 libraries the game cannot start without
(`libXcursor.so.1`, `libXext.so.6`, `libXrandr.so.2`, `libXi.so.6`;
without libXrandr the game segfaults with no output). One missing (or a
dependency of one, e.g. `libXrender.so.1` under libXcursor): the game is
not started, the window stays and shows, above the update line, `THE GAME
CANNOT START · MISSING · <library>, install it with your package
manager`, and the launcher log has the same. GL is not checked (Godot
says that itself). A missing game exe or a failed process start shows
the same line with its reason. The head is in the display font, the
library or path in the body font (Staatliches sets everything in
capitals; a library name is case-sensitive). A successful PLAY clears
the line.

**The session handoff.** The launcher reads and writes only the
`[identity]` keys `session` and `email` (SIGN OUT also erases `token`) of
Godot's `user://sa.cfg` — `%APPDATA%\Godot\app_userdata\Space
Adventure\sa.cfg` on Windows, `${XDG_DATA_HOME:-~/.local/share}/godot/
app_userdata/Space Adventure/sa.cfg` on Linux — in Godot's ConfigFile text
format (quoted strings, `\` and `"` escaped). Every other line of the
file (the game's settings, binds…) keeps its bytes. The launcher writes
it only while the game is not running.

**Background update and the marker.** While the game runs the launcher
re-checks the feed every 300 s (`SA_UPDATE_EVERY` seconds overrides) and
downloads a newer release in the background (same stall guard). When it
is ready it writes the version (`1.0.43`) into the marker file
(`update-ready` beside `sa.cfg`; a stale one is deleted at launcher
start). The game polls `SA_UPDATE_MARKER` every 5 s and then shows the
HUD banner `UPDATE 1.0.43 READY — restart the game to play it` and the
build label suffix `» v1.0.43` (Phase 8/#48's banner, now fed by the
marker; the game references no Velopack). Nobody is pulled out of a
fight.

**The game's exit code** is the hand-back:

| Game exits | Launcher |
|---|---|
| `64` (SIGN OUT, a dead session, no session at start) | re-reads `sa.cfg` and shows its window again; if an update is downloaded, `RESTARTING…` into it instead |
| `0` (a normal quit) | applies a downloaded update (no restart: the player chose to quit) and exits 0 |
| anything else (`1` the game's own failure, a crash: `128+signal` on Linux, e.g. `139` a segfault, `137` killed) | shows its window again with `THE GAME STOPPED UNEXPECTEDLY · EXIT <code> · its log: <path>` above the update line (#208); if an update is downloaded, `RESTARTING…` into it instead, as for 64 |
| anything else, under `--autoplay` | as `0` (nobody is at the window), but exits with the game's code |

64 is the game's only use of that code; `0`/`1` are its normal and rig
exits. The log path is Godot's `user://logs/godot.log` (file logging is
on by default in desktop exports): `~/.local/share/godot/app_userdata/
Space Adventure/logs/godot.log` (`$XDG_DATA_HOME` honoured), `%APPDATA%\
Godot\app_userdata\Space Adventure\logs\godot.log`; Godot writes it even
for a run that segfaults, and moves it aside at the next start. Under
`--autoplay` PLAY that cannot start the game also ends the launcher
(exit 1).

**One launcher per user (#201).** The launcher takes `launcher.lock`
beside `sa.cfg` (an exclusive handle, held until the process exits; the
OS drops it with its holder, so a file left by a crash does not block)
before it writes anything. A second start that finds it held writes
`launcher.show` there, prints one line and exits 0: no `launcher.log`,
no marker, no window, no game, no update check. A launcher whose window
is showing deletes `launcher.show` and brings its window to the front;
while hidden (the game running) it ignores it and deletes it when the
window comes back. Velopack hook runs, `--selftest` and `--shot` take no
lock. A lock that cannot be made for another reason (an unwritable
directory) is logged and the launcher runs unguarded.

**The game without the launcher.** A non-rigged start reads `sa.cfg`:
a session opens the character select; no session prints `boot: no
session: sign in with the launcher, or pass -token` and exits 64. Every
rig and harness flow skips the select and connects as before: `-token`,
`-play`, and the `Rigged` set (`-uiShot`, `-quitAfter`, `-selftest`,
`-dumpNodes`, `-dumpSfx`) — except a rig carrying `-uiSelectPlay <s>`,
which goes through the select with the session in `sa.cfg` (the headless
sign-in → select → world path; it replaces `-uiPlayReal`). `make
godot-run` / `godot-dev` still print `world ready`.

**Rigs.** The launcher's `--selftest` (headless, exit 0/1, one line per
check, `OVERALL: PASS`): both models, the `sa.cfg` identity edit (other
sections byte for byte, odd characters, a missing file), the exit-code
table and its lines, argument forwarding, the stall guard, the start
failure lines, the libssl names and the game's libraries (a fake
loader), the single-launcher lock and its show signal, a button from the
keyboard; CI runs it (`make launcher-test`, and the published Linux launcher in `client-export`).
`--shot <abs png> --state
<checking|updating|restarting|uptodate|devbuild|offline> [--login
<signedout|busy|signedin|failed>] [--focus play] [--game
stopped|missing]` renders the window offscreen (Skia, no
display) with fake text, for `test/out/ui/`. Every button is a tab stop
while enabled, pressed by Enter or Space, and shows keyboard focus as a
cream edge with an outer amber ring. `--autoplay` presses PLAY
the first time both gates open (an e2e with nobody at the window). The
game's `-uiLauncher`, `-uiLogin`, `-uiPlayAfter`, `-uiPlayReal` and
`-uiDot` are gone with the in-game launcher.

### Accounts, launcher login and characters (Phase 16)

Phase 15 reserved the launcher's left column. This fills it, closes the
side doors, and puts characters between PLAY and the world. **The only
way into the world is an account, and an account plays one of its
characters.** Sign up and sign in happen in the launcher; PLAY appears
after sign-in; PLAY opens the game window on a character select, and
the world is joined as the chosen character. Phase 7's coexistence rule
(anonymous tokens join as guests), its link codes, the site's mint/import
page and the game's F1 link panel are removed — one identity, one door.

#### The door

`POST /api/game-login` `{email, password}` → `{session, name}`: verify
the password (the site login's argon2id path and dummy-hash timing, and the
same bucket per address: five tries, then one per 5 s; an IPv6 address
counts as its /64), then mint a session in `web_session` — the site's
30-day session, returned in the body instead of a cookie. Every account
route (`withAccount`) accepts it as `Authorization: Bearer <session>`
beside the cookie. `POST /api/register` is unchanged; the launcher's
CREATE ACCOUNT calls it, then `game-login` with the same fields. `POST
/api/logout` ends it. The client remembers `[identity] session` and
`[identity] email` and never the password; a player token is never
stored on disk — it is fetched per PLAY from the character list. A
password change on the site kills the session as it kills every other
(C57): the next PLAY on a remembered launcher is a 401, which is
`SIGNED OUT · sign in again`. It also gives every character of the account
a new token for its credential, in the character list from then on, and ends
the session of whoever plays one, after a save: a token copied before opens
nothing. `X-Requested-With` required on every mutating route, as before.

#### Characters

A character is a `player` row owned by an account (`account_id` set),
with a **body** beside the name. Up to five per account. The row's token
is the character's credential on the wire until the account's password is
changed, and `login_key` is from then on; the row keeps its token, which
structures and trainings name their owner by — `hello` carries it unchanged
— and the server seats a token only when it owns such a row; any other
hello is closed `1008` (policy violation) before a spawn. A character
is in the world at most once: a hello for a character that is already
seated is closed `4001` (already playing, #216; it was `1008` until then)
before any frame, and the first connection keeps the seat (#190; kept
2026-12-23, #210; `test/t52-one-entity.mjs`). The rule covers every token,
a guest's under `SA_GUESTS=1` too (#217); only a hello with no token is
never seated. A dead socket holds the seat until the 10 s silence rule
drops it. A character
token's `hello.name` is ignored: the character's name and body are the
row's, not the client's. Phase 7's "one player per account" rule is gone
with its link codes; the player each account already has is its first
character (body `char.player`, name as it was).

- `GET /api/characters` → `[{token, name, body, credits, last_seen_ms}]`
  (newest last).
- `POST /api/characters` `{name, body}` → the same row shape. `name`:
  `SanitizeName`, then 3–16 characters of letters, digits, space, `-`,
  `'`; unique among characters, case-insensitive (a partial unique index
  on `lower(name)` where `account_id` is set). `body`: one of the four
  ids below. The new row is minted at a guest's start, as today. 400 bad
  name/body, 409 name taken or five characters already.
- Delete and rename: Deferred table.

**Bodies** — two models, each in two genders; a body id is a model plus
a gender, and armor is built for every one of them (`armor.py`
`BODIES`), so a suit fits whichever you wear:

| Model (picker) | Gender | id | source |
|---|---|---|---|
| `BODY A` | M | `char.player` | human.py, as today |
| `BODY A` | F | `char.player.f` | human.py variant, `gender` macro 0.0 |
| `BODY B` | M | `char.ubc` | Quaternius UBC Superhero_Male, as today |
| `BODY B` | F | `char.ubc.f` | Quaternius UBC Superhero_Female, the same recipe |

The player **spawn row** carries the body: `data` is the name, and a
player whose body is not `char.player` appends `\0` + the body id. A
reader that stops at the first NUL (or that never sees a non-default
body — every harness player) reads the name exactly as before; the Godot
client and `test/lib/wire.mjs` split it. The local body, its
first-person arms and every remote player attach the body the row names
instead of `char.player`.

#### Character select

PLAY opens the game window (saved display mode, canvas stretch) on the
**character select**, not the world: the world is neither built nor
joined until a character is chosen. It is the game's canvas (1920×1080
UI base, Scrapyard Comic), not the launcher's.

| Region | Content |
|---|---|
| Stage (right 62.5%) | A live character in the main viewport against an orbital observation deck. Drag to rotate. |
| List (left) | Slot count, numbered names, credits and last played. NEW CHARACTER is available below five slots. EDIT and PLAY use the highlighted character. SIGN OUT and EXIT GAME are always available on the list. |
| Create | Name, gender, body type, hair, skin and suit colour. The preview updates immediately. CREATE requires a valid name. CANCEL returns to the list. |

Body A and Body B are cosmetic model choices. Neither commits the player to a class or faction. Character creation and orbital training have no faction selection step.

Rules:

- Entering the screen is `GET /api/characters` with the session; 401 →
  back to the launcher window in `Failed(SIGNED OUT · sign in again)`:
  the game clears `session` and `token`, keeps `email` and exits 64; the
  launcher reads "an email without a session" as this state, shows it
  once and erases the email. Any other failure → `COULD NOT LOAD
  CHARACTERS · retry` with a RETRY button. Select the last played token if it belongs
  to this roster, otherwise select the first row. An empty roster opens creation.
  Successful creation plays the returned character immediately.
- PLAY frees the stage, builds the world and connects with the row's
  token, exactly today's `Connect` from there on. SIGN OUT is the
  launcher's: `POST /api/logout`, keys cleared, the game exits 64 and
  the launcher window comes back (`SignedOut`).
- `SignedIn` in the launcher shows `name@host` (there is no
  character yet to name); the character's name is the nametag.
- Rig runs (`-token`, `-play`, the `Rigged` set) skip the screen and
  connect as today (`-uiSelectPlay` goes through it) — the server they talk to seats them (storeless or `SA_GUESTS=1`).
  `-uiChars <select|create|edit|delete|empty|loading|failed|playing|waiting>`
  photographs it with fake rows (`playing`: Tam selected, the 4001 line;
  `waiting`: the login line's screen, `-uiQueue <json>` says what it was told).
- When the game or the place is full, PLAY leads to a screen of its own: the
  character on the stage, `HAVEN IS FULL` or `THE GAME IS FULL`, the place in
  the line, the expected wait, and `BACK TO CHARACTERS` (Escape too), which
  gives the place up. It goes in by itself when the turn comes, and the
  window asks for attention. Rules and numbers: `docs/PLAYER-LIMITS.md`.
- A `4002` close (idle while others waited, after a warning in the chat)
  returns to the select, which says so. Nothing retries by itself.
- A `1008` close before the first snapshot (the character was deleted
  under you by the site's account delete) returns to the character select,
  reloaded.
- A `4001` close at join (the character is already playing on another
  connection — after a crash, for up to 10 s) returns to the select too,
  reloaded with that character selected and one line above PLAY:
  `THIS CHARACTER IS ALREADY PLAYING · try again in a few seconds`. The
  player presses PLAY again; nothing retries by itself. A `4001` once the
  session was in (a snapshot arrived, or the private station is up) is our
  own dropped socket still holding the seat: the connection's normal
  reconnect loop keeps going (a refused attempt retries after 0.5 s,
  inside the join-rate gate; `RECONNECTING … (server closed: 4001 already
  playing)` on the banner) and lands when the server
  drops the old socket. That loop has no give-up, as before.

#### Account column in the launcher

(Left, ~30 %), a pure `Login` model beside the update model (both in
`client/launcher/Models.cs` since #196), checked by the launcher's
`--selftest`:

| State | Column | PLAY |
|---|---|---|
| `SignedOut` | `Email address`, `Password` (masked); `SIGN IN` (primary), `CREATE ACCOUNT` (small); `Sign in to play` | **disabled** |
| `Busy(what)` | fields disabled, `SIGNING IN…` / `CREATING ACCOUNT…` | disabled |
| `SignedIn(email)` | `name@host` (shortened with `…` past the column); `SIGN OUT` | per the update state |
| `Failed(reason)` | the `SignedOut` column with the reason above the fields: `WRONG EMAIL OR PASSWORD` (401), `EMAIL ALREADY REGISTERED` (409), `PASSWORD TOO SHORT` (400), `TOO MANY TRIES · wait a moment` (429), `SIGNED OUT · sign in again` (a 401 on PLAY), `SITE UNREACHABLE` (anything else, detail in the log) | disabled |

- **PLAY = signed in AND the update state allows it.** Both gates.
- **Remembered.** A successful sign-in or sign-up writes the session and
  the email; the next launch opens in `SignedIn` with no request. The
  session is checked by the character list on PLAY, not at launch.
- **Enter** in either field submits SIGN IN. Each request has the update
  check's 5 s; longer is `Failed(SITE UNREACHABLE)`.
- **Site URL** is the derived one (`Launcher.SiteUrl`; the game's select
  uses the same rule, `Boot.SiteUrl`).
- **In the game** F1 no longer opens anything; the game menu loses its
  ACCOUNT row; the HUD, reconnect and in-session banner are untouched.

For photographs: the launcher's `--shot … --login
<signedout|busy|signedin|failed>` forces the column into a state with a
fake email.

#### The machines

A server **without a store** (`DATABASE_URL` unset — the bare dev server,
every session ephemeral) has no accounts to check and seats anyone, and a
server started with `SA_GUESTS=1` (the kind overlay) does too, so the
harness fleet (26 of 29 tests join with a made-up token) and the rigs
keep joining as before and the login bucket never meets a fleet.
Production sets neither.

### Faces and hair (Phase 17)

Phase 16's COLONIST bodies (MakeHuman via MPFB2, 5600 tris, a painted
hair cap) read a class below the VANGUARD bodies (Quaternius UBC, 9000
tris, real hair). This phase closes the gap without making the two the
same body, and gives every character a **hair** choice.

**The Colonist, v2** (`char.player`, `char.player.f`):

- Same ceiling as the Vanguard: ≤ 9000 tris for body + arms + head, the
  face taking most of the new budget — a modelled brow ridge, cheekbones,
  jaw and nose, eyelids, lips; MPFB's higher-resolution head where the
  decimator is told to spend there and save on the torso.
- A different build, deliberately: eyes at **1.65 m** (the Vanguard's at
  1.70), slimmer and less muscular (MakeHuman `muscle` ~0.35–0.45,
  `weight` ~0.45), narrower shoulders. The camera rides the model's `eye`
  node, so the player sees from 1.65; the server's shot origin stays the
  shared 1.70 — a 5 cm offset, accepted and noted here, not a per-body
  server table.
- Both Colonists start in sleeveless jersey undershirts and fitted briefs.
  The suit palette colors the slate panels. Bare hands and feet take the
  skin tone. The feet retain the `legs/boot` coverage key for worn boots.
  Armor attaches over the underclothes.
- Eyes and tapered brows belong to `head`. Both eyes face forward in
  head space. The five body parts, clips, bones, `eye` and `hand.*`
  mounts, and fitted armor variants retain their gameplay contracts.

**Hair** is its own asset family, worn like armor.

- Each style has a separate `hair.<style>@<body>` asset on the head joint
  of each of the four bodies. Helmets hide it. The original Quaternius
  styles are `buzzed`, `buzzed_female`, `buns`, `long`, `simple_parted`
  and `beard`. The Blender styles are `fade` (Buzz Fade), `waves`,
  `crop` (Curly Crop), `high_bun` and `sweep`. Pick `hair.none` to go bald.
  Drag the character to rotate and scroll over it to zoom toward the face.
- A character row carries `hair` (`hair.none` when omitted; migration 006;
  the create form itself starts on `hair.buzzed` so a player who ignores
  the row is not bald).
  `POST /api/characters {name, body, hair}`; `GET` returns it; 400 `bad
  hair` for an id not in the table. The create form gets a HAIR row that
  cycles the styles valid for the body (the stage swaps live); the list
  row's line stays `COLONIST · F`.
- On the wire hair is a **worn slot**: at spawn the server sends the same
  `worn` event armor uses, slot `hair`, item `hair.<style>` — no spawn-row
  change. The client attaches it like a worn piece (`@wearer` variant
  lookup already exists) and helmets hide it through the existing
  `covers: hair` rule. Harness: `t28` creates a character with hair and
  sees the worn frame on both sockets.

### Edit a character (Phase 18)

A character's name and hair can change after creation; its body cannot
(make a new one). A character can be deleted.

- `PATCH /api/characters/<token>` `{name?, hair?}` — the bearer's own
  row only (a token owned by another account, or none, is 404); the same
  rules as create: 400 `bad name` / `bad hair`, 409 `name taken`
  (case-insensitive, other characters; a character may be renamed to its
  own name). Returns the row. The nametag follows on the next join (the
  entity is named from the row at `hello`); a connected session keeps its
  old name until then — accepted.
- `DELETE /api/characters/<token>` — the bearer's own row only (else
  404). The row goes; a connected session of that character is kicked as
  an account delete kicks (`Server.Kick`, 1008, no final save). Deleting
  the last character leaves an empty list: the select opens on the create
  form. Nothing else is touched — the account's other characters stay.

**The select** gains EDIT on the selected row (beside PLAY's row, small,
steel): the create form opens in **edit mode** — NAME prefilled, the
GENDER and MODEL rows hidden (the body is fixed), the HAIR row live on
the stage, SAVE (primary, dark until something changed and the name
passes) instead of CREATE, CANCEL, and a small Danger DELETE at the
bottom. DELETE asks once, inline: `DELETE <NAME>? THIS CANNOT BE UNDONE`
with CONFIRM (Danger) / KEEP. After SAVE the list shows the new name and
the stage the new hair, that row selected; after CONFIRM the row is gone
and the next row (or the create form) is selected.

Rig: `-uiChars edit` (the form in edit mode on fake row 0),
`-uiChars delete` (the confirm shown).

### First-person body, in the world (Phase 19)

Three attempts at the look-down view (#74, #82, #83) each hid a symptom:
pull the body back, cap the collar, draw legs only through an open hip
ring. The last one let the player look through their own hip ring at the
inside of their thigh plates. This phase settles it the way shooters do:
a **third-person model (3PM)** for everyone else and for shadows, and a
**first-person body (1PM)** drawn for the local camera — but, unlike a
viewmodel, drawn **in the world**: real depth, real sun, occluded by a
crate, standing on the ground at your real feet. What the 1PM changes is
only how it is *cut*: per pixel, by distance from the eye, never by the
near plane.

**Meshes.** The body glb splits into five: `head`, `arms`, `chest`
(shoulders, upper chest, neck ring — from the mid-chest line up),
`torso` (mid-chest down to the hips, **capped at the top** with a suit
face), `legs` (hips to feet). Remote players draw all five; cut edges are
shared boundaries, so nothing shows. The mid-chest line sits about 0.40 m
below the eye (roughly the sternum's lower third), so that even leaning
down the cap stays outside the near cut below.

**The local player draws** `torso`, `legs`, and the worn pieces on the
`chest`, `back`, `legs` and `feet` slots; `head`, `arms`, `chest`, hair
and `hands`/arm-covering pieces are shadows-only (the ground shadow is the
whole figure; the first-person arms are the separate instance as today).
Everything the local player draws uses the **near-cut material**: the
first-person PBR shader without the depth squeeze, plus a per-fragment
discard of anything within `NearCut` (0.30 m) of the eye, dithered over
0.05 m so the edge dissolves rather than slicing. It receives shadows
(the hidden head's shadow on your chest is yours) and casts none.

**Why both the cap and the cut.** The cut alone would open a window into
the hollow torso; the cap alone would clip at the near plane when you
lean. Together: the cap is the solid thing you see when you look down,
and the cut dissolves a chest plate's collar or a pauldron before it
reaches the near plane.

**Camera.** The pitch lean stays (`Fps.PlaceCamera`): from 20° down to
straight down the eye moves up to 0.30 m forward and 0.16 m up (inside
the body's 0.35 m radius). From behind the cap the cap hides the legs;
from in front of it you see the plate's top edge and the boots at −70,
and the cap or plate with a knee and both feet at −89. Thighs show only
near straight down — the belly is wider than the eye is forward.

**Two things the build taught.** The torso and legs cast no shadow (their
dither would punch holes in it), so each drawn mesh gets a shadows-only
twin on the same skeleton: the ground shadow is still the whole figure.
And the shadows-only `chest` sits right over the cap, so the cap's
up-facing fragments floor their shadow term at `CapShadowFloor` 0.65 —
a world shadow darkens the cap less than the legs beside it; accepted.

**What you see.** At −45: nothing of you, as before. At −70: your chest
plate and thighs below it, feet on the ground, the ground shadow of the
whole figure, a rock's shadow across your shins if you stand in one.
Straight down: the cap, the thighs, the feet. Never a ring, a hole, a
shard or a body drawn over the world.

Rig: `-uiPitch <deg>` as today; `-rigWorn slot=asset,…` dresses the guest
body for the armored case (asset ids).

### Chat (Phase 20)

One world channel, text only. Enough to say "over here" to the other
person on the planet; nothing a Phase 7 guest could abuse, because there
are no guests.

- **Send.** `cmd` opcode `0x0016` `chat` `{"text": "<utf-8>"}`. The
  server trims, runs `SanitizeName`'s control-character strip, refuses
  empty (`status 3`, reason `empty`) and over 200 bytes (`status 2`
  malformed), and rate-limits to one line per second per connection with
  a burst of 3 (`status 4` as every excess cmd). The result carries `{}`.
- **Receive.** `event` `0x0011` `chat`: `entity_id` is the speaker, `data`
  is `name\0text` (the speaker's row name, then the text). Broadcast to
  every connected client including the speaker; no history, nothing
  stored, nothing on the account page.
- **Client.** Enter opens the chat line (bottom-left, above the hotbar,
  Scrapyard panel); while it is open movement and hotbar keys are
  swallowed; Enter sends and closes, Escape closes. The log shows the
  last 8 lines, speaker in Amber, text in Cream, each fading out 10 s
  after arrival; the panel is hidden when empty. A line from yourself
  shows the same as anyone's. Rigs: `-uiChat` shows the log with three
  fake lines and the input open for a shot.

### Restarts (#257)

A server that is told to stop warns the players first. With
`SA_SHUTDOWN_NOTICE` set (30 s in production) everyone sees "Restarting in 30
seconds. Your progress will be saved and you will reconnect." in the chat and
as a banner, again at 20 and at 10. The world runs on meanwhile and people can
still join. Then every session is saved and closed with `1001`, and the client
shows "THE SERVER IS RESTARTING" until it is back in. With nobody online the
server stops at once.

### Skin and suit colours (Phase 21)

Four bodies, two per model, read samey across a camp: same skin, same
grey undersuit. This phase gives every character a **skin tone** and an
**undersuit colour**, chosen like hair — from a short palette, by id,
never free RGB (a palette is reviewable, a colour picker is a griefing
surface and a UI we do not want to draw).

- **Palettes.** `art/manifest.json` gains `palettes`: `skin` (eight
  tones, lightest first, warm and cool mixed so neighbours differ in
  hue as well as value) and `suit` (eight). The manifest is the hair
  table's twin: the server holds the same ids in Go and a test keeps the
  two equal. Scrapyard Comic rules apply (no neon, nothing the rarity
  ramp uses).

  | skin | tone | factor | | suit | colour |
  |---|---|---|---|---|---|
  | `skin.01` fair, warm — **default**, the bake's own tone | `#F3D9C4` | `#FFFFFF` | | `suit.slate` — **default**, as built | `#333B45` |
  | `skin.02` fair, cool | `#E7C3A6` | `#F2E5D8` | | `suit.rust` | `#8C4A2F` |
  | `skin.03` light tan | `#D4A882` | `#DEC5A9` | | `suit.olive` | `#5A6B3A` |
  | `skin.04` tan | `#BD8A5E` | `#C6A27A` | | `suit.navy` | `#2B3A5C` |
  | `skin.05` olive brown | `#A2693F` | `#AA7B52` | | `suit.bone` | `#C9C2B0` |
  | `skin.06` brown | `#8A5433` | `#916342` | | `suit.charcoal` | `#2A2C30` |
  | `skin.07` deep brown | `#6B3F27` | `#704A33` | | `suit.teal` | `#2F6E8C` |
  | `skin.08` deepest | `#4A2C1C` | `#4E3424` | | `suit.maroon` | `#6B2434` |

  A `factor` is the tone divided by `skin.01`'s, per channel: what the
  client multiplies the baked albedo by. `skin.01` is therefore white —
  the body as baked — and the **default**, so every existing row keeps
  its look (the Colonist's bake moves to `skin.01`'s tone, a shade
  lighter than today's; the Vanguard's painted albedo is its own
  `skin.01`).
- **Art.** A tone is a material *factor*, not a texture: the body's
  `skin` surfaces (Colonist: the painted albedo from `skin.py`; Vanguard:
  the UBC albedo) are baked at the LIGHTEST tone, neutral enough that
  multiplying by `skin.NN` lands on each tone without a second texture.
  The `suit` surface is a flat material; its factor is the colour. Eyes,
  lips, brows, hair and every armor piece are untouched by either.
- **The character's.** Two row fields, `skin` and `suit` (migration 007,
  defaults `skin.01` / `suit.slate`, the bodies as baked); `POST` and
  `PATCH /api/characters` take them, `GET` returns them, an unknown id is
  400 `bad skin` / `bad suit`. Guests keep the defaults.
- **Wire.** At spawn the server sends two more `worn` frames, slots
  `skin` and `suit`, value the palette id — hair's precedent: not an
  item, not an equipment slot, nothing new on the wire. A guest gets no
  frame. The harness decodes them as it decodes hair.
- **Client.** A `worn` frame for slot `skin`/`suit` tints every surface
  of that name on the body (the manifest's `surfaces` says which meshes
  carry it): the remote body, the stage, the sheet doll, the local
  first-person sleeves and the drawn torso and legs (suit; the arms wear
  the suit's own gloves, so no skin shows in first person). Tinting
  sets the material's albedo factor; the near-cut and first-person
  shader variants read the same factor. Helmet over hair, armor over
  suit: unchanged.
- **The form.** SKIN and SUIT rows under HAIR on create and edit, each a
  cycle with a swatch; the stage follows every change. A saved edit
  changes the next join (Phase 18's rules).

### Undersuits

A bodysuit from wrists to neck to soles, worn under everything else in its own
equip slot, `under`. It is an item like armor (kind `armor`, one instance a slot,
0.6 kg) but has no `armor` block: it protects nothing and changes no number.

- **Ten patterns:** `undersuit.standard` (grey, a faint honeycomb),
  `undersuit.camo.grey` and `undersuit.camo.dune`, the factions' digital camouflage
  `undersuit.camo.compact`, `.league` and `.assembly` (anybody may wear them), and
  `undersuit.tiger`, `.carbon`, `.flight`, `.thermal`.
- **The standard one is issued.** A character that carries no undersuit gets one,
  worn, when it is created and at every join (`sim.IssueUndersuit`), so nobody
  stands in underclothes unless they choose to. It is worth 0, nobody buys it
  and no recipe makes or takes it, so a second one gains nothing. A full bag gets
  none until a later join. Taken off, it stays in the bag and is not put on again.
- **The rest are made:** the bench, Engineering, one padding, 5 s (`craft.json`
  `armor.under`).
- **On the body** the suit replaces the arms above the wrist, the chest, the
  torso, the legs and the feet as drawn; head and hands keep the skin colour.
  Worn boots hide its socks. It fits both player bodies and every build, and shows
  in first person, to others and on the character panel. A body without a garment
  of its own (the NPC bodies) shows nothing.

### Body builds

A player's body is one of two base bodies and a point in a triangle of lean,
muscular and heavy, in whole percent that add up to 100. A new character
starts balanced (34/33/33), the point in the triangle is the only control,
and a change of gender keeps it. There are no preset body types in the
creator. Beside it stands a second triangle for the face (soft, sharp,
broad), drawn but greyed and marked COMING SOON: it changes nothing yet and
nothing of it is stored. Defaults chosen, open to review.

- The body id carries it: `char.player~B082008` is base body, `~`, frame (`B`
  on `char.player`, `C` on `char.player.f`; `D`, a wider `B`, only on
  characters made when the creator offered Husky), three
  digits muscular, three digits heavy; lean is the rest. It rides wherever a
  body id does: the row, the spawn data, the character list.
- `POST /api/characters` takes it as `body`; `PATCH` takes `build`. The base
  body is fixed at creation. A build across base bodies, over 100 % or
  malformed is 400 `bad build`. `char.ubc` and `char.ubc.f` from an old client
  become the points 10/82/8 and 30/21/49; they and the plain Colonist stay NPC bodies. A
  character made before builds keeps its plain body until it is given a
  build, and cannot go back to it.
- A build changes girth only. The skeleton, every clip, the collider, the
  hitboxes, the eye height, the hands and the grips are the base body's.
- Worn gear goes through the same morph as the body, then is fitted to it
  once, when put on (`BodyBuild.Fit`, `ArmorSkin`): plates are lifted off the
  skin only where they are nearer than their gap and take the skin's
  weights; belly plates carry no leg, leg gear not the other leg; the belt
  lies on the hips and turns with them, and a pouch hangs on it, all of one
  piece. A guard with its back authored inside the limb (Bulwark,
  Raider) is not lifted. Helmet, gloves, boots, bracers and pack ride their
  bone as on the stock body.

Test: `test/t61-body-build.mjs` (server), the client's `-selftest`, and
`test/body-review/` (fit, by numbers and by eye).

### The refinery — make everything, from nothing (Phase 22)

Phase 12 made three raw materials, one bench and eight instant recipes,
and the shop sells the rest. This phase turns that into a **profession
arc** in the Palworld shape: raw → refined → refined again or an item,
each step a timed piece of work at the station it needs (or in the
hands when it needs none), skilled by the kind of work, until **every
item in items.json has a recipe** — and a new character starts with
**nothing** and gets there anyway. Drops and the shop stay: a drop is
luck, the shop is convenience at a markup, crafting is the sure road.

**Principles (binding).**

- **Everything is a recipe; recipes are generated.** `recipes.json` is
  written by `tools/gen_recipes.py` from `items.json` and a rule table
  (`server/data/craft.json`), checked in, and a Go test refuses a server
  whose committed recipes differ from a fresh run. Hand-tuned exceptions
  live in the rule table, never in the output.
- **A craft is a channel.** Exactly the gather channel (Phase 12): the
  server times it, the player stands at the work holding it, moving
  0.5 m, taking a hit, dying, disconnecting or `gather_cancel` (which
  cancels *any* channel from this phase on) ends it. `qty` units run
  back to back; a unit's inputs leave the bag when that unit starts and
  come back if it is cancelled; each finished unit lands its output and
  its XP. Duration per unit is the recipe's `seconds` × (1 − the
  skill's `craft_speed` efficacy), floored at 0.5 s. Nothing runs while
  you are away — background jobs belong to owned stations (Phase 23+).
- **Stations are data.** A recipe names its `station`: `hand` (anywhere,
  nothing in range), `bench` (assembly), `forge` (heat). World stations:
  the relay's workbench (Phase 12) and a **forge at the spawn pad** beside
  the ore field (smelt at home, assemble at the relay; the scrapyard keeps
  the guarded wrecks). `craft` with `npc` 0 is the hands;
  a station recipe at the wrong kind is `wrong_station`. Rule of thumb:
  no heat, no heavy tooling → hands; heat → forge; fitting parts → bench.
- **Work has a skill.** A recipe names its `skill`; its XP (`ceil(value
  / 2)` per unit) goes there; its `level` gates it there. Three new
  roster rows (below). No tech points, no learning: a level unlocks.
- **From nothing.** `start_credits` 0, `start_items` none (the issued
  undersuit aside: "Undersuits"). Every node
  can be worked **by hand**: channel ×3, one unit per yield instead of
  the node's loot quantity, except copper (the drill mk2 stays its gate).
  The first tool is made, not bought: `tool.drill.crude` (hand, Smithing
  1: scrap 4, parts 2; channel ×1.5 against the real drill, superseded
  by it). The board's first mission, `mission.first_scrap` (deliver
  By hand is with a crowbar. On a wreck its claw levers the plate: the right
  hand over the bar, the left under it. On a rock its straight end strikes:
  both hands over it, stone chips at each blow. The tool in the bag changes
  nothing here; the bar is only shown. (*Default chosen, open to review.*)
  10 scrap → 180 cr), pays a cutter. Ammo starts at zero; cells are a
  hand recipe.
- ~~No per-instance items.~~ Superseded by Phase 29 ("Items and
  currency" → item instances): a crafted sidearm is an instance with its
  maker's name and a quality from the recipe skill's level; durability is
  stored and shown, not yet spent.

**Skills.** Three new rows in `skills.json`, the RuneScape curve, each
with `craft_speed` −0.5 % channel per level (cap at 99 like the rest):

| skill | the work | XP from |
|---|---|---|
| **Smithing** | forge: ingots, plates, wiring, cores, blades; the crude drill | every forge unit, the crude drill |
| **Chemistry** | cells, throwables, potions, medkits, the charm | every hand unit of those |
| **Construction** | stations, chests, sites, buildings, vehicles (Phases 23–24) | nothing in 22 (the row exists, level 1) |
| Engineering (existing) | assembly at the bench: guns, melee, armor, tools, gadgets, mods; keeps `craft_extra` | every bench unit |
| Mining / Salvaging (existing) | gathering; hand-gathering grants half XP | — |
| Scavenging (existing) | pick-ups, **and** hide → leather | hand leather units |

Synergy: Smithing → Engineering `craft_speed` +0.1 %/lvl (a smith knows
the parts). `unlock_requirements` keeps `tool.drill.mk2` (Engineering 10).

**Materials (the tree).** Five raws, eight refined. Stack 50, `value` on
all of them, every one dropped in the bag on a contested death (Phase 31,
"Death and the bag") like everything carried.

| tier | id | from | station / skill | s |
|---|---|---|---|---|
| raw | `mat.ore.iron` | iron node (mining 1; drill, crude or hands) | — | — |
| raw | `mat.ore.copper` | copper node (mining 10, drill mk2 only) | — | — |
| raw | `mat.scrap` | wrecks (salvaging 1; cutter or hands) — one at the pad, two in the guarded scrapyard — and mobs | — | — |
| raw | `mat.hide` | **new**: wildlife (`loot.wild.small` 75 % ×2, `loot.wild.big` 100 % ×4; loop defaults 2026-12-20, was 60 % ×2 and ×2) | — | — |
| raw | `mat.crystal` | **new**: `node.crystal` (mining 1; drill, crude or hands; 4 yields, 150 s) ×2 at the spawn rocks, ×2 at the relay | — | — |
| refined | `mat.parts` | scrap ×3 → ×1 | hand / Smithing 1 | 1 |
| refined | `mat.leather` | hide ×2 → ×1 | hand / Scavenging 1 | 2 |
| refined | `mat.ingot.iron` | ore.iron ×2 → ×1 | forge / Smithing 1 | 4 |
| refined | `mat.ingot.copper` | ore.copper ×2 → ×1 | forge / Smithing 10 | 5 |
| refined² | `mat.plate.steel` | ingot.iron ×2 + parts ×1 → ×1 | forge / Smithing 3 | 6 |
| refined² | `mat.wiring` | ingot.copper ×1 + parts ×1 → ×2 | forge / Smithing 10 | 4 |
| refined² | `mat.blade` | ingot.iron ×3 → ×1 | forge / Smithing 5 | 8 |
| refined² | `mat.core` | crystal ×3 + wiring ×2 → ×1 (the epic key) | forge / Smithing 15 | 12 |

Refined drops (killing is a shortcut, never the road): mechs drop wiring
30 % ×2 and a core 3 %; human NPCs drop parts 25 % ×2.

**Item recipes (the rule table).** Each kind has a base shape; the rarity
scales it; epic adds a core. Level gates by rarity: common 1, uncommon 5,
rare 10, epic 15. XP `ceil(value / 2)` per unit to the recipe's skill.

| kind (slot/class) | base recipe (common) | station / skill | s |
|---|---|---|---|
| weapon, pistol | plate 1, parts 3, crystal 1 (no wiring: the first gun must be reachable from the pad) | bench / Engineering | 12 |
| weapon, rifle (smg, pulse, dmr) | plate 2, parts 2, wiring 2 | bench / Engineering | 15 |
| melee, 1h | blade 1, leather 1 | bench / Engineering | 8 |
| melee, 2h | blade 2, leather 1, plate 1 | bench / Engineering | 12 |
| armor head / hands / feet | plate 1, leather 1 | bench / Engineering | 8 |
| armor chest / legs | plate 2, leather 2 | bench / Engineering | 10 |
| armor back (pack) | leather 3, parts 1 | bench / Engineering | 8 |
| tool | plate 1, parts 2 (`supersedes` input kept: mk2 eats the mk1) | bench / Engineering | 10 |
| gadget / mod | wiring 2, parts 1, crystal 1 | bench / Engineering | 12 |
| throwable (×5) | parts 1, crystal 1 (frag, fire); + scrap 2 (acid) | hand / Chemistry | 2 |
| ammo.cell (×30) | crystal 1, parts 1 | hand / Chemistry | 3 |
| medkit (×2) | leather 1, parts 1 | hand / Chemistry | 3 |
| potion.heal (×2) | hide 1, crystal 1 | hand / Chemistry | 3 |
| accessory (charm) | leather 1, crystal 1 | hand / Chemistry | 4 |
| vehicle | — not in 22: the shop keeps the ship until the dock (Phase 24) | | |

Rarity multiplies every input count and the seconds: uncommon ×2, rare
×3, epic ×4 plus `mat.core` ×1. A styled variant (`.dune`, `.frost`) is
the base gun's recipe at its own rarity. Raider armor (drop-only today)
gets the armor recipe at uncommon.

**Shop.** Vex sells tools, cells, bandages and gear at **≥ 1.5× the
recipe's material value** (the markup is the convenience); buys
everything with a `value`, materials included.

**Client.** The station panel (Phase 12's bench panel) lists the
station's recipes, greyed by level or inputs with counts against the
bag, the skill and seconds on each row; CRAFT starts the channel and the
gather bar shows `MAKING <item> 3/5`. The hands have the same panel as a
**CRAFT tab in the backpack (B)**. `-uiCraft <recipe>` rigs it.

**What this phase does not do.** Placeable stations, chests, docks,
vehicles, timed background jobs, item quality, trading. Phases 23–24
and the Deferred table.

### Placeable stations — the first things you leave in the world (Phase 23)

Craft a bench, carry it, put it down: the first **persistent structure**
players mutate the world with (the Deferred "bases" row starting here).
World stations stay as the free starter set; a placed one works the same.

- **Structure items.** Kind `structure`, stack 5 (the cap), Construction recipes:
  `structure.bench` (hand, Construction 1: plate 4, parts 4, 20 s — so
  the first bench needs no bench), `structure.forge` (bench, Construction
  5: plate 8, ingot.iron 4, parts 4, 40 s), `structure.chest` (bench,
  Construction 3: plate 2, parts 4, 15 s).
- **Placing.** `cmd` `0x0017` `place` `{"item": "<structure id>"}`: the
  server puts it 2 m ahead of the body on the terrain, facing the body,
  if the ground within 1.5 m is flat enough (slope ≤ 15°) and nothing —
  structure, NPC, node, prop collider — is within 1.5 m; else
  `no_room`. **Cap 5 per character** (`too_many`). Guests cannot place
  (`no_account`). The item leaves the bag.
- **The entity.** `entity_type` `0x0009` structure, `spawn.data` =
  `<structure id>\0<owner name>`; a static collider; interact verb from
  the def (`Use` for stations, `Open` for a chest). Everyone sees it and
  **anyone can use** a station. `craft`'s `npc` takes a structure id and
  the server reads the station kind off it.
- **Picking up.** Interact-hold (F, 1.5 s channel; `cmd` `0x001B`
  `pick_up` `{"structure"}`, ends with event `pick_up_end`) by the
  **owner only** returns the item to the bag (`not_yours`, `no_space`;
  a chest with anything in it refuses `not_empty`). No decay, no
  durability, no damage.
- **Persistence.** Table `structure` (id, owner token, item, pos,
  facing, placed_ms; a chest's stacks as JSON) loaded at boot, written
  on place, pick-up and every chest change. A deleted character's
  structures go with it; those on another host of a mesh within seconds.
- **Chest.** 20 stacks. `0x0018` `chest_put` / `0x0019` `chest_take`
  `{"structure", "item", "qty"}`, result = both inventories; the owner
  and their **party** may open it (`not_yours`); the chest panel is the
  backpack grid beside the bag grid, drag or right-click moves a stack.
- **Rig.** `-uiPlace <item>`, `-uiChest`.

### Buildings and the dock — vehicles made, not bought (Phase 24)

A dock is too big to carry. It is **built in place** the Palworld way:
place a site, deliver materials over visits, it becomes the building.
Vehicles are then **crafted at the dock** and leave the shop.

- **Sites.** `site.dock` (bench, Construction 15: plate 10, parts 10,
  60 s), placed like a structure 2 m ahead but with a 6 m footprint
  (slope ≤ 8° at the centre and 3 m out, nothing within 3 m of the
  centre); **one site or dock per character** (`too_many`), outside the
  five-structure cap. It spawns as the dock's ghost (the model
  translucent, the Scrapyard ink outline) with a bill of materials:
  plate.steel 60, wiring 24, ingot.iron 20, core 4. The bill lives in
  the item def (`site.bill`), what has arrived in the structure row's
  `stacks`.
- **Deliveries.** `0x001A` `deliver` `{"structure", "item", "qty"}` moves
  from the bag into the site (owner or online party; qty 0 peeks); the
  result is the bill's remaining counts and the percent. The client has
  no nametags (Phase 23), so the percent travels as the site's snapshot
  row `health` (0..100): a projected `DOCK 43 %` label over the ghost
  (the health-bar layer, 45 m) and the note under its icon (`43 %`); the model fills in by thirds (`pad`, `gantry`, `beacon`).
  When the bill is zero the site becomes `structure.dock` in place
  (same entity id; despawn then spawn); Construction XP = the bill's
  value / 2 on completion, to whoever delivered the last unit.
- **Vehicles at the dock.** `recipe.station` `dock`: `vehicle.rover`
  (Construction 10: plate 20, wiring 8, ingot 10; 30 s) and `ship.v1`
  (Construction 20: plate 40, wiring 16, core 2; 60 s). The output is the
  vehicle itself (#309): it stands 5.5 m in front of the dock it was made at,
  whoever owns that dock, and is the maker's. Somebody who owns five is refused
  `too_many` (default chosen, open to review). The shop does not stock ships. The dock **is** the landing pad.
  The dock also makes two more ground vehicles, each in four makes (unbranded,
  Rivet, Lumen, Switchback): `vehicle.buggy.*`, one seat and a 150 kg hold
  (Construction 3), and `vehicle.utility.*`, two seats and a 400 kg hold
  (Construction 5). The makes differ in looks and size only, and all drive as
  the rover does. Costs: `docs/RECIPE-TREE.md`. The freight truck
  (`vehicle.truck.neutral`, #542: six wheels, two seats, a 2,500 kg hold) has no
  recipe yet.
- **Demolish.** Owner only, hold F 3 s — the `pick_up` channel on a
  `demolish: true` item, nothing returned; materials are lost; the
  slot frees. The world's one Phase 4 rover stays, unowned.
- **Not in 24.** Walls, plots, territory, more buildings; a second dock;
  anyone else's vehicles on your pad.

### Field interface

While browsing panels, keep a compact health readout and clear the
objective and weapon plates. In play, show the tracked goal and the next
step. Drivers and pilots see their mapped controls. The Vehicles tab
groups location, access, cargo and seats above the control reference.
Shop stock supports search by name, type or slot and sorting by price.
The journal pairs remaining work with rewards. Skills show current
proficiency separately from the selected unlock and its training options.

### Backpack and equipment

B opens the backpack with the character, equipped slots and quick slots.
The right-hand tabs switch between Backpack, Outfit, Vehicles, Skills,
Stats, Craft, Handbook and Queues. Escape closes the recipe tree first,
returns from a tab to the backpack and then closes
it. Shops, containers, loot and training keep their contextual layouts.

Search by name, slot or maker. Filters and sorting affect only the view.
Select a piece to compare with the equipped item for its slot. Pin a
carried piece to compare it with another for that slot. The lower line
shows the reference value and signed change. Gun values include fitted
mods and ammunition. Armor class reflects quality and wear. Use Equip,
right-click or drag to a compatible slot. Right-click worn gear to remove
it. Changes still go through the server and identify individual items.

### The production chain — tiers, grades, machines (Phase 33)

**Craft and Handbook.** Search by recipe or ingredient. Ready in Craft
checks skills and carried inputs for the chosen batch count. All stations
also shows recipes that need a visit to the named station. Max selects
as many batches as the bag can supply, up to ten. The handbook list checks
one batch. The detail page compares the full recipe bill with your bag,
then calculates what remains to gather for your total goal after existing
stock, intermediate outputs and queued orders. Guide opens an ingredient
page, and Back returns to the previous batch count.

**Queues.** The backpack shows personal workbench and forge orders,
remaining time to pickup for each job, and completed orders. Use Take all
at the corresponding station. Automated machines keep their own queues.
Manage jobs and transfers there. Input counts compare a machine's local
buffer with the selected job cost before linked storage supplies it.

**Starter workshop.** An account can gather Scrap from wrecks by hand.
Six Scrap make a Field Workbench by hand in five seconds. Place it, then
queue a Kiln there for eight Scrap and eight seconds. Both recipes require
Construction 1. Each station uses the existing bench or forge queue and
collection rules. The Field Workbench takes level 1 bench orders. The Kiln
takes level 1 forge orders except Copper Ingot, Wiring and Focus Crystal.
Public stations remain available. The full Workbench opens higher-level
orders, including the Forge at Construction 3.

**Backpack → Handbook.** The Start list leads from salvage to a personal
workshop. Pinning one Field Workbench advances the tracked goal to a Kiln
on successful placement and then to 30 Energy Cells when the Kiln is placed.
The session pin takes priority over mission hints until removed. The planner
counts bag stock across grades, tray orders and reusable batch surplus. It
does not assume bonus rolls, remote storage or unattended machine output.
A tracked raw highlights the nearest available matching node in view on
the local chart. Location tips describe Haven. The ten Scrap needed for
First Scrap should be delivered before spending them on the workshop.

Most finished goods are built from **components**. The full generated tree
(every recipe by tier, and the raw bill of every final) is
`docs/RECIPE-TREE.md`, written by `tools/gen_recipes.py` beside
`recipes.json` and checked by `--check`. Defaults chosen 2026-12-20, open
to review.

**Tiers (items.json `tier`).** raw → refined → part → component → final
(untiered). A refined recipe takes raws or refined; a part takes refined;
a component takes parts; a final takes components — except consumables,
ammo, the crude drill, the Field Workbench, the Kiln and a unique extra
(the mk2 drill eats a drill).
Built today: 10 raws (iron ore, copper ore, crystal, scrap, hide + carbon,
silica, sulfur, resin, ice), 11 refined (iron ingot, copper ingot, steel,
glass, polymer, wiring, leather, salvaged parts, powder, coolant, focus
crystal), 12 parts (plate, rod, gear, spring, tube, lens, circuit, power
cell, casing, strap, blade blank, weave), 22 components (receiver, barrel,
stock, grip frame, emitter, magazine body, edge, plating, padding,
harness, visor, drill head, motor, chassis, hull section, engine, reactor
= the Power Core, avionics, wheel set, frame, panel, machine core), and 131 recipes. A rifle is receiver + barrel + stock + grip + emitter; a pistol
receiver + barrel + grip + magazine. Rarity scales component counts
(epic ×2), channel seconds (×1/2/3/4) and the level gate (common 1,
uncommon 3, rare 5, epic 10 — was 1/5/10/15, which put the first rifle
hours away once a rifle took 30 crafts). Rare and epic finals are made at
the **assembler**, not the bench.

**Grade and quality.** Stackable materials, parts and components carry a
`grade` 1–5 (absent = 1). Stacks of different grades never merge. A raw's
grade is its node's: safe zones 1 (the pad) and 2 (the relay), contested
3–4 (the outpost and camp outskirts), 5 for the camp's crystal and copper.
Vendor materials are grade 1; drops carry their table's grade. A craft's
output grade is the floor of its inputs' quantity-weighted mean grade, so
grade carries up the chain; `pick` "low" (default) spends the lowest
grades, "high" the highest. A final item's quality is `clamp(skill term +
round(6 × mean component grade), 1, 100)` with the Phase 29 skill term
rescaled to 10–70 (`10 + (60 × (level − 1) + 49) / 98`): a level-1 crafter
with grade-1 parts makes quality 16, a level-99 crafter with grade-5 parts
100.

**Machines.** Four placeable structures, powered by nothing for now
(`ponytail:` a power grid later): the **smelter** (smithing's refined
metal: ingots, steel, wiring), the **fabricator** (every part, forge or
bench), the **assembler** (bench components and finals, including the
rare/epic finals only it makes) and the **chem plant** (every chemistry
recipe: polymer, powder, coolant, glass, focus, casings, cells, ammo,
medkits). A machine serves a recipe when its station, tier and skill are
all in the machine's lists (items.json `machine`). Each has an input buffer and an output
buffer (20 stacks each) and a **queue of 20 jobs**. A job freezes its
queuer's name, level and token; units run back to back on **wall-clock
timestamps**, so a queue keeps running unattended, while the owner is
offline and across a restart (the state rides the structure row,
migration 010). A unit takes its inputs from the input buffer when it
starts (what is missing is pulled from the **linked input container**:
one chest the owner placed, or the hold of one vehicle they may open, within 6 m) and
lands its output in the output buffer, pushed on to the **linked output
container** as far as it fits. A queue with nothing to take stalls
`missing_materials`; a full output buffer stalls `output_full`. XP is
owed to the queuer and paid on their next touch of the machine; picking
the machine up also pays each queuer, online or not, what it still owes. No
conveyors, one link per side, no `craft_extra` bonus unit on a machine.
Bench and forge stay tier-0 stations, so a new player can bootstrap
without a machine.

**Structures.** The cap per character rises 5 → 20; machines count. A
bench is hand-made from a frame + panel; chest 2 panels; forge frame + 2
panels (Construction 3); smelter frame + panel + machine core
(Construction 2 since loop polish 2: a bench (60 XP) and one chest (40 XP)
reach it, so the first machine lands in hour 2 instead of after a third and
fourth chest); fabricator/chem plant the same bill (Construction 3);
assembler 2 frames + 2 panels + core (Construction 5); the dock site 4
frames + 4 panels (Construction 10).

**The vendor.** The quartermaster sells only bootstrap gear: the Pocket
Pulser (sidearm), the Scout set and pack, the mining drill and cutter,
cells and medkits, and grade-1 basics — iron/copper ore, scrap, carbon,
resin, sulfur, iron/copper ingots, steel, polymer — each **20 per
character per UTC day** (`ponytail:` counts live in memory, a restart
forgets them). It buys anything at the existing sell formula. The rifles,
SMG, DMR, melee weapons, throwables, Bulwark set, charm and potion left
the stock list: they are made.

**From nothing (C241).** A fresh character: scrap by hand at the pad
wreck → salvaged parts and the crude drill in the hands → iron, carbon,
resin, sulfur at the pad nodes → ingots, steel, plates, rods, polymer at
the pad forge → the relay: First Scrap pays 180 cr, frame + casing + panel
at the relay workbench, a workbench by hand → copper ore from the
quartermaster → the bench by the forge → benches, chests and a smelter to
Construction 5 → the assembler → receiver, barrel, stock, grip, emitter →
the Pulse Rifle. `test/t50-production.mjs` walks it with
`SA_TIME_SCALE=0.02` (QA-STATUS "Phase 33" has the real-time budget).

### The kit swap — the world in the Quaternius kits (Phase 25)

Phase 9's box kit did its job (no more stretched boxes); Phase 25
replaces it piece for piece with the three kits the style guide now
names, cell for cell, so **no zone JSON and no collider changes**.

- **Structures.** Each `art/structs/<role>.<faction>.glb` is rebuilt by
  an assembly recipe (`art/kit/<role>.<faction>.json`: a list of kit
  glTFs with cell offsets and yaw) that `tools/gen_kit.py` composes
  into one GLB at the same footprint, ink outline and skirt included.
  The verify gate's cell-bounds check is the contract that the swap is
  invisible to the server.
- **Props (settled 2026-10-23, wave 2).** `barrel(s)`, `loot_crate`,
  `dish`, `generator` are kit props filling their old solid boxes
  (`PropBoxes`, unchanged). The drum is the MegaKit's `Prop_Barrel_Large`
  (502 tris, the trim sheets the camp already loads), not the Essentials
  drum (2352); the loot crate is the MegaKit's `Prop_Crate3`, because the
  Essentials crate stops simplifying at ~2.8 k tris; the dish is the
  Essentials `Prop_SatelliteDish` on a plate pad; the generator has no
  kit model, so it is composed of MegaKit parts (a crate housing, the
  small fan on top, a drum on its side as the tank). Per-id budgets:
  `prop.dish` 3500, `prop.barrels` and `prop.generator` 1600. `bones`,
  `wreck`, `target` stay own art (nothing in the kits).
- **Nature (settled 2026-10-23, wave 2).** `rock_a/b/c` are the Nature
  MegaKit's `Rock_Medium_1/2/3` (rock c on the desert sheet), exactly
  1 m tall; the per-placement tint and pebble rules carry over (the
  instance colour now multiplies the kit texture). The two ore nodes are
  Nature rocks composed per node and coloured by a base-colour factor
  (iron: a tall split pair, desert sheet, rust; copper: three low chunks,
  teal). **The crystal node stays own art** until a crystal model is
  vendored: the free Nature tier (68 of 116 models) ships none, and a
  rock with a crystal tint would not read as one. Node silhouettes differ
  at 20 m (the Phase 11 discovery read; `p25-nodes-20m.png`).
- **Lighting (settled 2026-10-20).** Phase 23's chest read near-black
  in daylight, not just at night: the kit's trim sheets are metallic
  1.0 everywhere and MI_Trim_01 has specular 0, and under a black sky
  a metal takes no ambient and reflects nothing. Rule: **kit materials
  are painted metal, not chrome** — every kit recipe carries
  `painted: true` (`import_pack`: metallic factor 0, roughness maps
  kept, no specular extension). Nothing changes in the client; the
  scene light stays as it is.
- **Textures (settled 2026-10-20).** Kit recipes carry
  `shared_textures: true`: images live once in `art/tex/<name>.png`,
  a glb names them by relative uri, the manifest row lists them under
  `textures` and staging copies them. A kit piece is geometry only
  (the chest: 24 KB).
- **Not in 25.** New POIs, interiors, the dock (24), trees as
  obstacles (the planet stays open; trees are dressing with no
  collider until a playtest wants cover from them).

### Character panel and backpack (Phase 11.7)

WoW's paper doll in this book's ink. **C** opens the character: the
equipment slots in two columns of six around a live model of the
character (its own viewport, turning slowly, lit for the panel, never by
the planet's sun), then STATS, then SKILLS. **B** opens the backpack: a
5×4 grid of `inv_slots` cells holding everything carried and not worn.

- **Slot cell**: 60 px square, `steel` fill, 2 px `ink` frame when empty
  with the slot's name in `dust` (ACC, WEAPON, SIDEARM); when filled a
  **3 px frame in the item's rarity colour**, the icon, and a stack
  count bottom-right. Icons are `art/icons/<item id>.png`, rendered from
  the item's model at build (`gen_icons.py`); an item with no model
  shows its initials in display type on the tile.
- **Moving things**: drag a cell onto a slot it fits (the slot refuses
  the drop otherwise), drag a worn slot onto the bag to take it off;
  right-click equips (accessories to the first free accessory slot) or
  unequips. Every move is one `equip`; the result's map redraws both
  panels. Nothing is optimistic.
- **Tooltip** on hover: name in rarity colour; tier · kind · slot;
  weapon numbers (damage, rpm, rounds, range) or armor value; stack;
  the item's `desc` line; the move hint.
- **STATS** are the numbers the game computes, never invented ones:
  health, armor (sum of worn `armor.value`), damage (weapon, ammo and fitted gear),
  fire rate, sprint (× Athletics), rover/ship bonus, loot rolls, buy
  prices, discovery range, credits, bag. **SKILLS**: the ten, with level.
- Panels stack. C and B are meant to be open together (that is what
  dragging between them is for): the character sits left of centre by
  default, the backpack right. No key closes another panel.
- **Escape** closes everything that is open (panels, map, shop). With
  nothing open it opens the game menu: RETURN TO GAME, ACCOUNT, QUIT
  GAME. Escape again returns. There is no separate "free the cursor"
  key: an open panel frees it, closing captures it.
- **Lists are cards**: a `steel` card with a 2 px `ink` frame and a
  colour band on the left (rarity for items, the mission type's colour,
  `amber` for anything that wants an answer), a leading tile or item
  slot, a title over a `dust` subline, and prices/progress/buttons on the
  right. The shop, journal and party use nothing else.
- **Every panel drags by its header** and stays where it was put, per
  panel, across sessions (`user://sa.cfg` `[panels]`); at least the
  header always stays on screen.
- Placeholder gear: the Scout set (helmet, suit, leggings, gloves,
  boots, pack) and the Rabbit's Foot at the quartermaster, so slots have
  something to hold before armor matters.

### Motion

Panels: 120 ms slide+fade in, none out (closing is instant — snappy
beats smooth). Damage numbers as above. Nothing else animates; restraint
IS the budget (C65).

## World art style guide — structures and points of interest (Phase 9)

Buildings tell you who built them before you read a single label. Every
structure kit piece and every POI layout is reviewed against THIS
section; a piece that needs a color, module or rule not listed here adds
it here first — the UI style guide's contract, extended to the world.

### The two builders

Everything standing on the planet was built by one of two hands, and the
difference must read at silhouette range. Since 2026-10-11 the hands
reach into the same three Quaternius kits (all CC0, vendored under
`art/vendor/`, never committed): the **Modular SciFi MegaKit**
(`scifi-megakit`: walls, platforms, columns, doors, decals — module
4 m, walls 3 m, columns 5 m), the **Sci-Fi Essentials Kit**
(`scifi-essentials`: crates, barrels, desks, lockers, shelves, chest,
dish) and the **Stylized Nature MegaKit** (`stylized-nature`: rocks,
trees, crystals). The three share the `T_Trim_01/02/03` trim sheets, so
anything from any of them sits beside anything else. A faction is read
off WHICH pieces its builder reaches for:

| | **Scrapyard** (hostile) | **Colony** (civilised) |
|---|---|---|
| who | raiders, squatters, the camp | the quartermaster, spawn, future vendors |
| pieces | MegaKit `*_Broken`, `DarkMetal*`, `DarkPlastic*`, `MetalPlates*`, `TopCables_*_Hanging`, `Column_Pipes`; Essentials `Prop_Crate_Tarp*`, open barrels, `Prop_Mine` | MegaKit `Simple*`, `WhitePlate*`, `Astra*`, `AccentStrip*`, `WallWindow*`, `Column_Astra`; Essentials closed crates, lockers, shelves, `Prop_SatelliteDish` |
| shapes | leaning, asymmetric, welded-on; broken toplines, hanging cables | level, modular, repeated; clean copings, closed corners |
| colour | the `_Red` trim sheets; own art in rust `#8C4A2F`, scorch `#3A2E28`, hazard `#D9A013` | the default trim sheets; own art in hull `#B8BDC4`, panel `#5E6A75`, trim `#2F6E8C` |
| light | flame-amber `#FFAE19` glows, `Prop_Light_Floor` | cool white `#CFE8F2` strips, `Prop_Light_Wide` / `_Corner` |
| tell | one thing is always CROOKED | one thing is always SYMMETRIC |

**Own art rule.** A thing the kits do not have (the bench, the forge,
the dock, a ship) is modelled to stand beside them without a seam:
low-poly and flat-shaded like the kits, at kit scale (a 4 m cell, a
0.9 m desk top, a 3 m wall), textured from the trim sheets where a
sheet fits so the palette matches by construction, otherwise vertex
colours sampled from the sheets' swatches (the hexes above are those
samples). No piece gets a look the kits could not have shipped. The
`ink #10131A` outline goes on both.

The ground lies beneath both: one shader (`HavenCoast.cs`) paints meadow, layered
stone on slopes, dirt trails and gravel yards from position, slope and noise. The
map draws the same height field. `ink #10131A` outlines on everything built (the comic line
weight the UI already committed to). Built things carry the kits' PBR trim
sheets (2048², `pbr: true`, drawn as authored)
and own art follows the own-art rule above. Rocks: the 400 contract
placements each get a warm-to-cool tint and 0–3 seated pebbles from a
second seeded stream, so the same few models do not read as the same
few rocks (Nature MegaKit rocks from Phase 25; own `rock_a/b/c` until).

### Silhouette and the horizon

At eye height the ground falls out of sight about 71 m away. A POI that cannot
be seen over the curve does not exist as gameplay. So:

- **Every POI carries exactly one mast** — its tallest element, a
  distinct silhouette per POI kind (dish, chimney, antenna cluster,
  watchtower). Its height sets from how far it can be seen over smooth
  ground: `71 m + √(3000·h)`, so 12 m of mast shows from about 260 m. Standard
  POI mast: **10–14 m**. Nothing else at the POI exceeds half the mast — one
  skyline spike per site, so two POIs are never confused on the horizon.
- Masts glow: a 1-triangle emissive-colored tip in the faction light
  color. At night (most of the planet, most of the time) the tip IS the
  landmark.
- A POI is discovered within 84 m of its centre (`scoutDiscoveryMeters`; the
  Recon skill widens it).

### The kit of parts (no more stretched boxes)

The camp's walls once were ONE unit box scaled to 32 m — bands smeared,
corners interpenetrated. The kit replaces stretching with **tiling**,
and since Phase 25 the kit IS the MegaKit:

- **Module grid: 4 m** — the MegaKit's own (`Platform_Simple` is
  4 × 4 m, every `*_Straight` wall 4 m long and 3 m tall, corners are
  `*_Corner_Inner/Outer`). Every piece occupies a whole number of 4 m
  cells in plan. A 32 m wall is 8 wall modules.
- Roles, each with a Scrapyard and a Colony pick from the table above:
  `wall4` (a `Wall*_Straight`), `corner` (a POST: a `Column_*` with a
  cap, 1.1 m square — the layout places corners without a yaw, so the
  piece must read the same from every side; walls BUTT INTO corners and
  never meet each other), `gate4` (an open `Door_Frame_*` in a wall
  run, its opening matched to the 2.4 m collider gap; Scrapyard hangs a
  `Door_*` leaf ajar), `tower` (2×2 cell: a `Platform_*` on four
  `Column_*` with `ShortWall_*` rails, 8 m), `mast` (1 cell, 12 m:
  `Column_Large_Straight` / stacked `Column_Simple`, the Essentials
  `Prop_SatelliteDish` on top for the relay), `hab` (2×2 closed,
  Colony: walls + `TopSimple` copings + a `Platform_*` roof), `shack`
  (2×2 leaning, Scrapyard: `*_Broken` walls; `TopCables_*_Hanging` is
  4 k tris a piece and waits on a budget decision), plus the props.
  Since 2026-10-21 every role is composed from the kit in
  `tools/bpy/props_vendor.py` (`pieces` tables; `gen_kit.py` is gone);
  the role names and footprints did not change, so the zone JSON did
  not either.
- **Ground skirt rule**: every placed piece sits on a `Platform_*` or
  `BottomSimple/BottomMetal_*` skirt that extends 0.3 m below y=0 and
  wider than the piece — the flatten disc is never perfectly flat at
  the falloff band, and the skirt hides the seam. No piece may show
  its underside from any standing viewpoint.
- **Clipping rules**: pieces may only touch at grid faces; nothing
  interpenetrates. Decorative lean (Scrapyard) happens INSIDE a piece's
  own cell, never across a boundary. The verify gate checks kit GLBs
  fit their declared cell bounds.
- Budgets (kit pieces are 2–400 tris each, the dish 3.3 k): wall/
  corner/gate ≤ 400 tris, tower/hab/shack ≤ 1,500, mast ≤ 3,500. A
  whole POI including props stays under 20,000 (raised from 12,000 on
  2026-11-04: in the kit a mast alone is 3.5 k and the camp is the dense
  POI by design).
  Measured 2026-11-04 (QA-STATUS "Phase 25 — criteria C201–C204"): the
  four POIs total 10,282 (relay), 10,033 (outpost), 10,232 (range) and
  16,415 (camp), and every piece is inside its class with the per-id prop
  exceptions (`prop.dish` 3,500, `prop.barrels` and `prop.generator`
  1,600).

Colliders remain the server's, authored per zone as today — the kit is
VISUAL. The mapping rule inverts though: the zone names kit placements
and the colliders are derived from the same layout data, so the wall
you see and the wall you hit cannot drift apart.

### POI anatomy

Every POI declares, in its local frame:

1. **The mast** (landmark, see above) — at the site's visual center.
2. **An approach** — one obvious opening facing the likeliest arrival
   bearing: the nearest travel corridor (spawn, road, or neighbouring POI).
3. **A cover ring** — waist-high (1.2 m) pieces between the opening and
   the core, spaced 3–6 m, so the fight has geometry: no naked charge,
   no safe snipe.
4. **The core** — what you came for: loot crates, a vendor, an
   objective marker. Never visible from outside the walls; the POI
   must be ENTERED.
5. **Dressing density**: 1 prop cluster per 8×8 m cell, minimum 3
   clusters — an empty compound reads as unfinished, not abandoned.

### Placement

Sites are placed by hand in the zone files (`server/data/haven/zones/`):

- Clearance: the levelled discs (`flatten_radius + flatten_falloff`) of two
  sites stay 10 m apart or more (`TestSitesApart`), and no herd stands within
  30 m of the spawn or of a site (the defs audit).
- Slope: pick ground whose mean slope over the disc is under 12° before
  levelling.

## Missions and parties (Phase 10)

The world got places worth walking to (Phase 9); missions are the reasons
to walk. Two shapes: PERSONAL missions everyone can hold at once, and
LIMITED missions — bounties — that exactly one party claims at a time.
Both are server-authoritative end to end: the client renders offers,
progress and rewards; it asserts none of them.

### Parties

- **Max 4, session-scoped, leaderless.** Any member may invite; anyone
  may leave; the party dissolves when one member remains. Nothing about
  a party persists — reconnecting means re-inviting, which at this scale
  is a feature, not a gap. **On the server mesh** (`docs/SERVER-MESH.md`) a
  party lasts: across a border, and two minutes for a member who lost the
  connection.
- **Forming**: two paths to the same cmd. Look at a player within
  interact range and press E ("invite to party"), or open the party
  panel (P) and invite from the nearby-player roster. The invitee gets
  a HUD toast and accepts or declines from the panel. One pending
  invite per player; a newer one replaces it.
- **Credit**: a qualifying action by ANY member progresses the mission
  for EVERY member who holds it, wherever they stand — that is what the
  formal party buys over proximity. Completion pays each holder the
  full reward; the economy eats the inflation in exchange for "playing
  together always feels good".

### Mission types

| type | objective | progress source | completes |
|---|---|---|---|
| `kill` | kill N hostiles (optionally of one archetype) | death events the server already emits | on the Nth kill |
| `scout` | visit a named POI | entering the POI's mast-discovery radius (the compass math, server-side) | on entry |
| `fetch` | hold N of an item collected from drops | loot pickups | at the board — turn-in CONSUMES the items |
| `bounty` | kill THE named NPC | that entity's death | on the kill |

Templates live in `server/data/haven/missions.json` (id, type, params, credit
reward) — data, like items and npcs. Personal missions are repeatable
after completion (the board re-offers them); a cooldown is a template
field (`cooldown_minutes`), default none. It runs per player from the
completion: until it is over the player can neither accept the mission nor
be handed it by a party member. `mission.scout.camp` has 10 minutes (default
chosen, open to review): its board and its place can be worked by two
players at once.

**Sharing**: a member may push any held, active, non-bounty mission to
party members who lack it — from anywhere, no board needed; being in
the party is the authorisation. Recipients start at zero progress and
get the full template with the notification (their journal may never
have seen a board). Bounties are excluded: their membership follows
the party through the claim machine.

### The board

`npc.dispatcher` stands at the relay — the Colony POI's purpose. E to
talk, the same interaction cone and range as the quartermaster; the
journal-style board lists offered templates and the player's active
missions. Fetch missions turn in here. The quartermaster also offers
the starter kill mission, so the loop is teachable without leaving
spawn.

**The starter fight (loop polish 2).** The starter kill mission is **Pest
control** (`mission.cull.wild`): four green blobs from the west herd, about
100 m from the pad (23 hp, 5 dmg/s each; a Scout-armored player survives
~19 s of one, a Crude Pocket Pulser kills one in under a second). It pays
200 CR (loop defaults 2026-12-20, was 120): the cells a new player burns on
it, 16 at a 60 % hit rate and 24 at the playtest's one in three (2 CR
each, 32–48 CR), stay under a quarter of the reward
(`TestStarterCullPaysForItsAmmo`). Two clears of the herd give the 6 hide
the first crafted armor piece needs with 99.6 % odds (`TestHideIsAWildlifeDrop`). **Thin
the herd** (`mission.cull`, any 5 kills, 250 CR) is no longer a starter
mission: it names the outpost and camp as contested ground for a crafted
rifle, Raider armor and a friend, and only the dispatcher offers it.
`server/internal/server/fight_table_test.go` prints every archetype's
damage through each armor set and asserts the balance rules (a starter
target survives ≥ 10 s and dies in ≤ 8 s to a Crude pulser; no single
camp or outpost raider downs a Scout-armored player in < 6 s).

**Danger banners.** A zone may carry `danger` text and a `danger_radius`
(m of arc; served in the defs `security` rows): within it the HUD shows the
text in red under the compass. Haven has no such zone; the raider camp and the
outpost of the test world (`test/world/zones/`) do.

### Bounties — the limited missions

- **One live at a time.** The mission system spawns a named bounty NPC
  (`npc.warlord`: tougher, meaner, generous loot) at an eligible
  POI, and BROADCASTS a `priority_offer` — every HUD raises the toast,
  the journal shows it, anyone may accept from anywhere. First
  `mission_accept` wins; everyone else is refused with `"claimed"`.
- **The claim belongs to the accepting player's party, and FOLLOWS
  it**: anyone who shares a party with an original claimant at the
  moment of the kill counts as a claimant — a member who joins after
  the accept completes the contract rather than stealing it, and the
  pay goes to the claimant party's current members, full reward each.
- **Release**: completion, explicit abandon by all claimants, every
  claimant disconnecting, or a **15-minute expiry** — then the warlord
  despawns and, after a ~2-minute cooldown, the system posts a fresh
  bounty (fresh NPC, possibly another POI). Nobody squats a bounty;
  content never wedges.
- The bounty NPC is a real entity in the world: non-claimants can see
  it, get shot by it, even kill it — but only claimants get the mission
  credit (the kill still releases the claim; the world is not obligated
  to be fair to snipers, and a stolen kill re-posts the bounty).

### State and authority

Per-player mission state (active missions + counts + completion
history) persists on the player row beside credits and inventory.
Parties and bounty claims are in-memory — they die with the server,
which at worst re-posts a bounty. Every transition is a cmd the server
validates or an event the server emits; the client's journal is a view.

## Skills (Phase 11 core, Phase 12 artisan)

RuneScape's shape: many individual skills, each trained BY DOING its
thing, each with its own exponential ladder to 99. No classes, no
points to allocate — what you did is what you are. Levels both scale
numbers (efficacy) and open doors (unlocks), some skills feed each
other (declared synergies), and the whole sheet is the character.

### Player marketplace

Open a shopkeeper's counter and choose **Player market**. Persistent
characters trade within their current place and instance. Each listing
stays available while the seller is offline. There is no expiry or fee.
All prices use whole credits, from 1 to 1,000,000,000 per unit. The whole
lot and the wallet after collection must each fit 2,147,483,647 credits.

- **Demand** ranks the local catalog by credits reserved in open orders,
  units wanted, seven-day sales volume, highest bid or estimated margin.
  Skill ready checks the core and specialist gates for the base recipe.
  Select a product to see its recipe, batch count, available inputs,
  highest bid and lowest ask. The price chart covers seven UTC dates
  including today. Each point is credits traded divided by units sold.
  Gaps mean no sales. Recent trades lists up to twelve actual executions.
  History starts when migration 022 goes live. Aggregates combine all
  grades, skins and conditions for one base item.
- **Estimated margin** is per output unit. Take the average funded bid
  weighted by units and subtract the direct inputs at their lowest asking
  prices divided by the recipe yield. Missing bids or input quotes leave
  it blank. Check available quantities, whole lots and required quality
  before making a batch. This estimate excludes labor and freight.
- **Buy orders** hold the buyer's credits upfront. From Demand choose a
  product, quantity, unit price and minimum grade or quality if relevant.
  A request is for one stack, one instance or one stored vehicle, any
  skin. Gear must have at least 90% of new durability at the requested
  quality. Vehicles must have at least 90% hull. A seller selects the
  exact goods and confirms the whole delivery for immediate payment.
  Fitted parts go with the item. Matching is manual. The buyer can cancel
  an open order for a full refund or collect a filled delivery later.
- **Browse** searches for the item, seller, maker or fitted attachment.
  Filter by category or affordability and sort by unit price, total,
  quality or recency. Compare this item shows the same base item across
  grades and skins. Select an offer to inspect wear, maker, attachments
  and total cost. Confirm to buy the whole lot.
- **Sell** lists unequipped inventory and empty owned vehicles stored
  at a port. Choose the quantity from a single stack and set a price per
  unit. Up to three current low asks help price the listing. Confirming
  moves the goods into escrow. Issued undersuits, body bags, faction
  freight, loans and deployed assets cannot be listed.
- **My trades** shows completed trades first. Collect each sale once or cancel an
  open offer to reclaim the goods. Inventory and fleet limits apply.
  A purchased vehicle stays at its storage port and is locked to the new
  owner. Equipment retains its identity, attachments, grade, quality and
  wear. Manufacturer skills never gate purchase or use.

### Skills and unlocks

The Skills key (K by default) opens a tree for each skill. Recipe and
gathering nodes come from the current definitions. A skill gate governs
making an item or gathering a resource. A player can use equipment made
by somebody else. Proficiency previews show cumulative bonuses at selected
levels. They do not add gates. Click a recipe to open its Handbook page,
or track one level target on the HUD. A skill pin and a crafting pin
replace each other. Neither changes XP or mission progress.

**Specializations.** Open K → Specializations. The four weapon families and
five trades each start at level 1 with zero XP. Core XP is preserved. Train
as many branches as desired and select a rank to see its benefit, remaining
XP and training recipes. Ranks activate automatically. Only the highest
earned rank in the matching branch applies.

- Rifles, Submachine guns, Precision rifles and Sidearms gain 1 XP per
  point of NPC health removed by a shot, excluding overkill. Player hits
  grant none. Skins share the base weapon's branch. Repairs by that player
  lower maximum durability by 3%, 2% and 1% at levels 1, 3 and 10. Further
  levels record experience. These branches leave combat stats unchanged.
- Gunsmithing, Armor crafting, Munitions, Vehicle building and Shipbuilding
  earn the recipe's core XP again in one matching trade per completed
  batch. Multiple outputs or bonus items give no extra XP. Queues and
  offline machines credit the same player as core XP. Matching recipes
  take 0%, 4%, 8%, 12%, 16%, 20% and 25% less time at levels 1, 3, 10,
  25, 50, 75 and 99. Apply to the remaining time after core bonuses,
  before the existing 0.5 second minimum and world time scaling.

Marksmanship changes reload duration after magazine attachments. Multiply
by `1 − min(0.10, 0.001 × (level − 1))`. A level 99 rifle reload takes
1.804 seconds instead of 2.0 before rounding up to the next server tick.
Shot damage is independent of skill in PvP and PvE. Range, hit location,
weapon, ammo, equipment and armor still matter.

Construction levels 15, 30, 50, 75 and 99 each add one unfinished order
to each personal workshop queue, starting from five. A Field Workbench
shares the workbench queue and a Kiln shares the forge queue. The 40-stack
tray limit, machines and isolated training orders are unchanged.

#### Specialist manufacturing

The maker needs Engineering 3 and the listed industry level at job start.
The assembler checks its queuer. The workbench checks the player starting
the order. Transferring the output carries no skill requirement. Buyers
can equip and repair field weapons and use purchased modules immediately.

| Trade | Level 3 | Level 10 | Station |
|---|---|---|---|
| Gunsmithing | Field SMG | Field Pulse Rifle | Assembler |
| Vehicle building | Cargo Rack | Load Suspension | Workbench or Assembler |
| Shipbuilding | Freight Bay | Cargo Controller | Workbench or Assembler |

Field weapons take scrap for repairs at every quality. They share the
base model, attachment slots, weight, wear rules and combat profile of
the Scrap SMG and Pulse Rifle respectively. Quality, condition, ammo and
attachments still have their usual effects. The maker's specialist level
provides no combat bonus.

At a dock, Construction 1 can assemble freight models using the normal
Rover or Scout Ship bill plus the modules below. Modules are consumed
during construction. Existing vehicles cannot be retrofitted. Each model
uses its base vehicle's handling, seats, protection and appearance.

| Dock build | Additional modules | Hold |
|---|---|---|
| Freight Rover | Cargo Rack | 550 kg |
| Heavy Rover | Cargo Rack and Load Suspension | 700 kg |
| Freight Scout | Freight Bay | 600 kg |
| Heavy Freighter | Freight Bay and Cargo Controller | 800 kg |

### The roster

Thirteen skills. Seven train in Phase 11 against verbs the game already
has; three were RESERVED (greyed at 1 on the panel) until Phase 12's
artisan loop, contracted below, gave them verbs; three more arrive with
Phase 22's refinery (Construction greyed until Phase 23).

| skill | trains by | efficacy (per level, linear to 99) | unlocks (data-driven) |
|---|---|---|---|
| **Marksmanship** | damage dealt (2 XP/point), kills (+40, warlord +400) | −0.1% reload duration | all weapons usable at level 1 |
| **Athletics** | metres sprinted (1 XP/10 m), jumps landed (1 XP) | +0.15% sprint speed | — |
| **Driving** | metres driven as the driver (1 XP/10 m) | +0.3% rover accel | future vehicle tiers |
| **Piloting** | metres flown as pilot (1 XP/10 m), clean landings (+50) | +0.3% ship handling | future ship tiers |
| **Scavenging** | loot pickups (10 XP × qty; not what a player dropped) | +0.3% extra-roll chance on loot tables | rare-drop table at 30 |
| **Commerce** | credits moved at shops (1 XP / 5 cr, buy or sell; not a buyback) | −0.2% buy prices (cap −19.6%) | future vendor stock tiers |
| **Recon** | first discovery of each POI (+250, permanent per player), scout missions (+100) | +0.5% discovery range (84 m × (1 + bonus): first-visit XP and scout missions; "inside a discovered POI" stays 84 m) | — |
| **Mining** | Phase 12: node yields (node `xp`) | −0.5% channel time | nodes by `level` |
| **Salvaging** | Phase 12: wreck yields (node `xp`) | −0.5% channel time | nodes by `level` |
| **Engineering** | Phase 12: bench crafts (recipe `xp`) | +0.3% extra-output chance | recipes by `level` |
| **Smithing** | Phase 22: forge units and the crude drill (recipe `xp`) | −0.5% craft channel time | recipes by `level` |
| **Chemistry** | Phase 22: hand units — cells, throwables, potions, medkits, charms (recipe `xp`) | −0.5% craft channel time | recipes by `level` |
| **Construction** | Phase 23–24: stations, chests, sites, buildings, vehicles (recipe `xp`) | −0.5% craft channel time | recipes by `level` |

### The curve — RuneScape's, exactly

`points(L) = floor( Σ_{l=1}^{L−1} (l + 300·2^(l/7)) / 4 )` — level 2 at
83 XP, 50 at 101,333, 99 at 13,034,431, and level 92 is the halfway
point of 99, as tradition demands. Award rates above are tuned so a
regular player's ceiling is around 50; 99 in anything is a monument.
The table is FROZEN — both ends compute it from the formula, and a
unit test pins the landmark values forever.

### Efficacy and the two sims (the load-bearing constraint)

Combat, prices and loot roll server-side only — free. **Movement
multipliers enter the simulation**, and the sim is mirrored (C30/C34
conformance at 1e-6), so they must be deterministic on BOTH ends: the
server computes the player's multipliers from their levels, ships them
in the skills sheet (and on every level-up event), and the client's
predictor applies the SAME numbers. Conformance suites gain cases at
non-unit multipliers. A fresh player's multipliers are exactly 1.0, so
every existing test and every existing player behaves identically —
skills change nothing until trained.

### Synergies — declared, visible

Data, not lore (`skills.json`): each synergy names source, target,
per-level bonus, and where it applies. Launch set:

- **Recon → Scavenging**: +0.2%/Recon-level extra loot yield inside a
  discovered POI's radius — knowing the ground pays.
- ~~Athletics → Driving rover grip~~: removed 2026-12-20 (gap fix). Grip
  is a shared-sim constant the client predicts with; a per-driver grip
  needs the wire and both sims, and a sheet line that does nothing may not
  ship.
- **Scavenging → Commerce**: +0.1%/Scavenging-level better sell
  prices — knowing what junk is worth.
- **Engineering → Mining** (Phase 12): +0.1%/Engineering-level faster
  drill channels — a better hand with the drill.

The skills panel draws the arrows; training one visibly moves its
partner's tooltip.

### On the wire, on the sheet

XP awards BATCH server-side (flush ≤1/s per skill) into a `skill_xp`
event: `{skill, xp, level, next_at, leveled}`. `leveled: true` raises
the banner. The full sheet (XP per skill + derived multipliers +
discovered POIs) answers a `skills` cmd and persists beside inventory
(migration 004). The panel is **K**: ten rows, level, progress bar to
next, synergy arrows, multiplier tooltips. Reserved skills render
greyed.

### Phase 12 — the artisan loop (contract, wave 0, 2026-09-29)

The three reserved skills come alive. Mining drills ore out of nodes,
Salvaging cuts scrap out of wrecks, Engineering turns both into things
at a workbench, and `shop_sell` turns anything with a value into
credits. **Travel is the loop**: ore lies in the rocks around the pad,
wrecks lie inside the guarded scrapyard, the bench stands at the relay,
the buyer stands at the pad. What you carry drops in your bag where you
die in contested space (Phase 31, "Death and the bag"; this phase first
spilled raw materials only). Everything below is data; the verbs are
`shop_sell`, `gather`, `gather_cancel`, `craft` (PROTOCOL).

#### Nodes

A **node** is a static world entity (`entity_type` node, PROTOCOL) placed
by a zone file like an NPC (`{type:"node", def, pos, yaw}`), defined in
`server/data/nodes.json`. Its snapshot `health` IS its remaining yields:
`0` reads as depleted and the client draws it dark and shrunk. A node is
interactable with the verb its skill names (`Drill` / `Cut`), under the
ordinary interaction rules (`interact_dist`, `interact_cone`).

| field | meaning |
|---|---|
| `id` | `node.ore.iron`, `node.ore.copper`, `node.wreck` |
| `skill` | `mining` or `salvaging` — trained by, gated by |
| `level` | minimum level in `skill`; below it `gather` refuses `locked` |
| `tool` | item id that must sit in the `tool` equip slot; `tool.drill`, `tool.cutter`, `tool.drill.mk2` (mk2 satisfies any node asking for `tool.drill`) |
| `channel` | seconds the drill channel takes at level 1 |
| `yields` | yields before depletion (= spawn health) |
| `respawn` | seconds depleted → full |
| `loot` | loot table (`loot.json`) rolled once per yield |
| `xp` | XP in `skill` per yield |

| node | skill | level | tool | channel | yields | respawn | loot (guaranteed) | xp | where |
|---|---|---|---|---|---|---|---|---|---|
| `node.ore.iron` | mining | 1 | `tool.drill` | 3.0 s | 5 | 90 s | `mat.ore.iron` ×2 | 25 | spawn (×3) |
| `node.ore.copper` | mining | 10 | `tool.drill.mk2` | 4.0 s | 4 | 120 s | `mat.ore.copper` ×2 | 60 | spawn (×1) |
| `node.wreck` | salvaging | 1 | `tool.cutter` | 3.0 s | 4 | 120 s | `mat.scrap` ×3 | 30 | outpost (×2, inside the walls) |

#### The channel

`gather {node}` starts a **server-timed channel**; nothing is
predicted. Validation, in order: node exists (status 5) → in range and
cone (`out_of_range`) → not already channelling (`busy`) → alive → the
node's `tool` (or a tool that supersedes it) is in the `tool` slot
(`no_tool`) → `skill` level ≥ `level` (`locked`) → node `health > 0`
(`depleted`) → the yield would fit the bag (`no_space`, checked again at
the end) → one unit of the lightest yield keeps the carrier at or under
the pinned weight, 1.5 × capacity (`pinned`; loop defaults 2026-12-20). The result carries `{"node", "duration"}` — the channel
length in seconds AFTER efficacy — and the client draws a bar for
exactly that long. The channel ends when:

- **`duration` elapses** → the yield: the node's `loot` table rolls once,
  the items go straight into the bag (never on the ground — a mined ore
  is yours), node `health −= 1`, `xp` is awarded in `skill`, and a
  `gather_end` event (`reason: "done"`, with `item`/`qty`) is unicast.
  At `health 0` the node starts its `respawn` timer; at zero it is full
  again. Everyone sees the depletion through the snapshot.
- **The player moves** more than `gather_move_tol` from where the channel
  started, **takes damage**, **dies**, **disconnects**, or sends
  `gather_cancel {}` → `gather_end` with `reason` `moved` / `hit` / `died`
  / `cancel`; nothing is granted, the node is untouched. (Disconnect
  sends nothing.)
- Someone else depletes the node first → `reason: "depleted"`.
- **The pinned line** (loop defaults 2026-12-20): a yield lands only the
  units that keep the carrier at or under 1.5 × capacity; the rest stay in
  the ground (the node's `−1` is still spent). Some landed → `done` with
  that `qty`; none → `reason: "pinned"`, no XP. Gathering may make a body
  OVERLOADED (no sprint), never PINNED. The client says "you can carry no
  more — unload into a chest or a rover hold".

Two players may channel the same node; each yield is a separate `−1`.
Nothing in the sim reads gathering: no conformance case changes.

| param | value | note |
|---|---|---|
| `gather_move_tol` | 0.5 m | measured from the channel's start position |
| `gather_min_channel` | 1.0 s | floor after efficacy |

#### Efficacy, unlocks, synergy

| skill | trains by | efficacy (per level, linear) | unlocks (data) |
|---|---|---|---|
| **Mining** | yields (node `xp`) | −0.5% channel time (`gather_speed`) | nodes by `level` |
| **Salvaging** | yields (node `xp`) | −0.5% channel time (`gather_speed`) | nodes by `level` |
| **Engineering** | crafts (recipe `xp`) | +0.3% chance of one extra output unit (`craft_extra`) | recipes by `level`; `tool.drill.mk2` through `unlock_requirements` |

The roster rows above lose their italics; `skills.json` drops the
`reserved` flag on all three and gains their `efficacy` rows. Channel
time = `channel × (1 − bonus)`, floored at `gather_min_channel`.

One new synergy: **Engineering → Mining**, `gather_speed`
+0.1%/Engineering-level — a better hand with the drill. It appears on
the panel like the other three.

#### Materials, tools, and the bag

New item `kind` **`material`** (`mat.ore.iron`, `mat.ore.copper`,
`mat.scrap`): stackable, sellable, carried (so in the death bag), crafts into things.
New item `kind` **`tool`** with `slot: "tool"` — the first residents of
that slot. Every item may carry a **`value`** (integer credits):
`shop_sell` pays `value × sell_rate`, and an item without `value`
cannot be sold (`unsellable`) — ships, mission rewards, and anything
the design does not want liquid simply have none.

| item | kind | slot | stack | value | price (quartermaster) | note |
|---|---|---|---|---|---|---|
| `tool.drill` | tool | tool | 1 | 40 | 120 | common; drills `node.ore.iron` |
| `tool.cutter` | tool | tool | 1 | 60 | 180 | common; cuts `node.wreck` |
| `tool.drill.mk2` | tool | tool | 1 | 150 | — (crafted) | uncommon; `supersedes: "tool.drill"` |
| `tool.breach` | tool | — | 1 | 160 | — (crafted) | uncommon; breaks vehicle locks ("Vehicles are things in the world"), good for four attempts, never repaired |
| `mat.ore.iron` | material | — | 50 | 6 | — | common |
| `mat.ore.copper` | material | — | 50 | 14 | — | uncommon |
| `mat.scrap` | material | — | 50 | 8 | — | common |
| `armor.plate.iron` | armor | chest | 1 | 90 | — (crafted) | rare, `armor 14` — beats the Scout Suit's 8 |

Existing items gain a `value` too: `weapon.pulse` 80, the Scout pieces
one third of their price rounded down, `charm.rabbit` 50. `ammo.cell`
and `ship.v1` get none — cells are made, not sold, and a ship is not
pocket change.

#### `shop_sell`

`shop_sell {npc, item, qty}` at any `shop` NPC (the quartermaster and
the dispatcher both buy; the bench does not). Validation: NPC is a shop
and in range → `qty` in 1..1000 (`bad_qty`) → item known → item has a
`value` (`unsellable`) → `qty` owned in the bag (`not_owned`) → the item
is not worn (`equipped`). Then, atomically: the stacks shrink, credits
grow by `floor(qty × value × sell_rate × (1 + sell_bonus))`, where
`sell_bonus` is the resolved Scavenging→Commerce synergy — the synergy
that has waited since Phase 11. Commerce trains on the credits moved
(1 XP / 5 cr, as buying). Result: `{"credits", "inventory"}`, the same
shape as `shop_buy`.

**Selling is a bag gesture, not a panel** (Phase 13, WoW's rule): with
a shop open, right-click on a bag stack sells one, Shift-right-click
the stack; the backpack's hint line says so while a shop is open. The
shop panel has two tabs, STOCK and BUYBACK. **Buyback**: every sale of
this connection goes on a list (newest last, twelve kept, gone at
logout — the shop has moved it on) as `{item, qty, price}` with the
credits the shop paid; `shop_list` carries the list, `shop_buyback
{npc, item}` returns the newest sale of that item whole for exactly
that price at any shop (`no_buyback` when none, else the buy
refusals), and the entry leaves the list only on success.

| param | value |
|---|---|
| `sell_rate` | 0.5 |

#### The workbench and recipes

The basic workbench is shared by orbital training, Haven NPC workbenches
and player-built benches. Training teaches scrap conversion into a receiver,
barrel and grip frame, then Pocket Pulser assembly with a salvaged magazine. Haven
uses recipes marked `bench` and their skill requirements.

A workbench and a forge each work through a **queue** (#475). A pilot orders
up to `bench_queue` batches; they run one after the other, also while the
pilot is away or offline. A finished batch stays **stored in the table**, does
not count against the queue, and stays private to its pilot. "Take all" moves
every finished batch the backpack has room for and leaves the running ones
alone; a batch moves whole or not at all. The pilot can take them at any table
of that kind in that world. Bench and forge have separate queues and run side
by side. Materials leave the backpack when the batch is ordered, and skill XP
arrives when it is taken. Both stations show the running batch, its remaining
time, and how many are next and stored, on a fixed instrument panel.

| parameter | value | note |
|---|---|---|
| `bench_queue` | 5–10 | unfinished batches per pilot and station kind, based on Construction |
| `bench_store` | 40 | item stacks a table holds, finished and on order together; an empty table takes a batch of any size |

`bench_store` is a default chosen, open to review. Both are the basic table's:
advanced workshops and buildings are to raise the queue and allow larger items.

Recipes live in `server/data/recipes.json` and ship in `defs.recipes`:

| field | meaning |
|---|---|
| `id` | `recipe.cells`, `recipe.plate.iron`, `recipe.drill.mk2` |
| `level` | minimum Engineering level, else `locked` |
| `inputs` | `[{item, qty}]`, all consumed |
| `output` | `{item, qty}` |
| `xp` | Engineering XP per craft |

| recipe | level | inputs | output | xp |
|---|---|---|---|---|
| `recipe.cells` | 1 | `mat.ore.iron` ×2, `mat.scrap` ×1 | `ammo.cell` ×30 | 20 |
| `recipe.plate.iron` | 5 | `mat.ore.iron` ×6, `mat.scrap` ×3 | `armor.plate.iron` ×1 | 120 |
| `recipe.drill.mk2` | 10 | `mat.ore.iron` ×8, `mat.scrap` ×6, `tool.drill` ×1 | `tool.drill.mk2` ×1 | 300 |

(`recipe.drill.mk2` consumes the old drill; copper is what the mk2
mines, not what it costs.) `craft {npc, recipe, qty}` validates: bench
in range (`out_of_range`) → recipe known (`unknown_recipe`) → level
(`locked`) → every input × qty owned (`missing_materials`) → the output
fits after the inputs leave (`no_space`). Crafting is **instant** — the
travel to the bench is the time cost — and atomic per call; `qty` crafts
happen as one transaction or none. Each craft rolls `craft_extra` once
for one bonus output unit (stackable outputs only — a second chest
plate has nowhere to go). Result: `{"inventory", "crafted": {item,
qty}}`. Medkits, the scanner and weapon mods arrive with Phase 13's
`use` verb and `mod` slot.

#### Death spills the raw (retired by Phase 31)

Phase 12 spilled every `material` stack as loot where the body fell.
Phase 31 replaced it: see "Death and the bag" under "Player death and
respawn". `loot_lifetime` (120 s) stays real for NPC drops.

#### Client

- Nodes render from `defs.nodes[].asset` (`prop.node.ore.iron`,
  `prop.node.ore.copper`, `prop.wreck`); `health 0` draws the same model
  at 0.6 scale in the depleted tint. Prompt: `E · drill` / `E · cut`;
  bench: `E · use`.
- A **channel bar** under the crosshair (`Styles.Progress`) fills over
  `duration`; `gather_end` clears it and, on `done`, drips the yield
  into the HUD like a pickup.
- **Bench panel** (modal, same framework as the shop): one card per
  recipe — icon, name, inputs with have/need in red when short, level
  requirement greyed when locked, CRAFT button; the bag's material
  counts along the top.
- **Shop panel** gains a SELL column: sellable stacks with unit price
  (synergy applied), click sells one, shift-click the stack.
- Skills panel: the three rows un-grey, Engineering→Mining arrow.
- Tool slot on the character doll shows the tool's icon like any slot.

### Phase 13 — use, modify, and the hotbar (contract, wave 0, 2026-09-30)

Three things Phase 12 left on the bench: a **`use` verb** for
consumables and gear abilities, **weapon mods** that make Engineering's
copper tiers worth reaching, and a **hotbar** across the bottom of the
screen that the player fills by dragging. The first ability is a
gadget, server-side and instant; abilities that enter the movement sim
(a hover on a pair of boots) ride the same framework later, when both
sims and the conformance suite are extended for them.

#### `use`

`use {item}` (PROTOCOL `0x0013`) does one of two things, decided by the
item's def:

- A **consumable** (`kind: "consumable"`, def carries `consumable`): one
  unit leaves the bag and its effect applies. Refused `not_owned` when
  none is carried.
- **Worn gear with an ability** (def carries `ability`): the ability
  fires. Refused `not_owned` unless the item sits in an equip slot.

Common rules, in order: item known (`unknown_item`) → item has a
`consumable` or `ability` block (`unusable`) → owned/worn as above →
alive (`dead`) → not on cooldown (`cooldown`, with `"ready_in"` seconds
in the refusal body) → effect-specific checks. Using anything ends a
running gather channel (`gather_end` `cancel`). Cooldowns are
per-connection, per item id, server-side; the result carries
`"cooldown"` seconds so the bar can draw the sweep without a clock of
its own. Result: `{"item", "effect": {…}, "cooldown": s}`; the `effect`
shape is the item's.

| item | kind | block | effect | cooldown | value | recipe (Eng level, inputs, xp) |
|---|---|---|---|---|---|---|
| `consumable.medkit` | consumable, stack 10, common | `consumable: {heal: 50, cooldown: 8}` | +50 health, capped at max; refused `no_effect` at full health; `effect: {"health": <after>}` | 8 s | 12 | 3: `mat.ore.iron` ×1, `mat.scrap` ×2 → ×2, xp 40; also stocked by the quartermaster at 30 cr — a shop sells bandages |
| `gadget.scanner` | gadget, slot `gadget`, stack 1, rare | `ability: {id: "scan", range: 120, cooldown: 30}` | every node and loot drop within `range` of the player: `effect: {"pings": [{"id", "def", "pos": [x,y,z], "health"}]}` — the compass shows them for `scan_show` seconds | 30 s | 120 | 6: `mat.ore.iron` ×4, `mat.scrap` ×4 → ×1, xp 150 |

| param | value |
|---|---|
| `scan_show` | 20 s (client) |

#### Weapon mods

A **mod** is an item of `kind: "mod"` with `slot: "mod"` — a new entry
in `equip_slots`, drawn on the character panel under WEAPON — whose def
carries `mod: {…}` deltas applied to whatever `primary` is worn. One
mod at a time; the mod stays worn when the rifle comes off and applies
to the next one. The server applies the deltas everywhere the weapon
table is read (`ResolveShot`, `reload`, the fire-interval check), the
client applies the same deltas to the DAMAGE / FIRE RATE / MAGAZINE /
RANGE stats and its magazine display. Deltas add; nothing multiplies.

| item | rarity | `mod` deltas | value | recipe (Eng level, inputs, xp) |
|---|---|---|---|---|
| `mod.barrel` | rare | `max_range +40`, `falloff_start +20`, `falloff_end +40` | 90 | bench, Engineering 10, 36 s: `mat.wiring` ×6, `mat.parts` ×3, `mat.crystal` ×3, xp 45 |
| `mod.mag` | rare | `magazine +10` | 90 | bench, Engineering 10, 36 s: `mat.wiring` ×6, `mat.parts` ×3, `mat.crystal` ×3, xp 45 |
| `mod.coil` | epic | `damage +5` | 160 | bench, Engineering 15, 48 s: `mat.wiring` ×8, `mat.parts` ×4, `mat.crystal` ×4, `mat.core` ×1, xp 80 |

(Recipe column corrected 2026-12-20 against `recipes.json`: Phase 22's
generated recipes replaced the Phase 13 ore/scrap ones.)

A worn rifle keeps its loaded rounds when a mag mod comes off: the
magazine is clamped to the new size on the next reload, never emptied.

#### The hotbar

Ten cells across the bottom centre of the HUD, one row, keys **1 2 3 4
5 Q E T Z X**. A second row on the same keys under **Shift** (`⇧1` …
`⇧X`, twenty slots) is built and saved but **switched off for now**
(`Hotbar.ShiftRow`): Shift is sprint, and a hotkey mid-sprint firing
the second row read as a misfire in play. **F interacts** and **R
reloads** (when a gun is worn); neither is on the bar. Shift is also sprint; a hotkey
pressed while sprinting fires the shift row, which is what a modifier
means. A slot holds a **reference**, not a thing:

| kind | what it points at | fires | drawn |
|---|---|---|---|
| `item` | a consumable item id | `use {item}` | icon, bag count bottom-right; greyed at 0 |
| `ability` | a worn item id whose def has `ability` | `use {item}` | icon; greyed when not worn |

Defaults on first run: every slot empty. Filling the bar: drag from the backpack (a consumable) or the
character panel (worn gear with an ability) onto a cell; drag cell to
cell moves; right-click clears; dropping onto an occupied cell replaces
(the old reference is dropped, never swapped — a bar is not a bag).
Layout persists in `user://sa.cfg` `[hotbar]` as twenty `kind:id`
strings — client state, never on the wire; a second machine starts
with the defaults.

A cell on cooldown draws a dark sweep draining over the `cooldown`
seconds the result carried, and a key press during it does nothing
locally (the server would refuse anyway). Keys fire with panels open
except while a text field has focus.

#### Client

- HUD: the bar, key labels, counts, cooldown sweeps, the shift row
  swap while Shift is held.
- Backpack: consumables draggable to the bar (the existing `ItemSlot`
  drag source with a new drop target); right-click USE on a consumable
  as a keyboard-free path.
- Character panel: MOD slot under WEAPON; DAMAGE / FIRE RATE /
  MAGAZINE / RANGE stats reflect the worn mod; a worn gadget draggable
  to the bar.
- Compass: scan pings as node/drop markers for `scan_show` seconds,
  one toast `scan: 3 nodes, 1 drop`.
- Bench: five new recipes on the same cards.

## Phase 2 — items, weapons, combat, interaction

Spec for `netcode` + `frontend`, same contract status as the on-foot rules
above: every number lives in a table, every rule is implementable from this
section alone. Phase 2's playable proof is buying a rifle from an NPC and
shooting a target range (`docs/ROADMAP.md`).

### Items and currency

- **Credits** are a single integer on the player row. Starting balance
  `start_credits`. There is no banking or trading; credits move through
  `shop_buy` and, from Phase 12, `shop_sell`.
- An **item id** is a string defined in `server/data/items.json` (`weapon.pulse`,
  `ammo.cell`). The client never invents one; it learns the table from `defs`.
- **Inventory** is a list of `{item, qty}` stacks on the player row, at most
  `inv_slots` stacks, each capped at that item's `stack_max`. A purchase that
  would exceed either is refused (`no_space`).
- **Item instances (Phase 29).** An item with `unique: true` — weapons
  (melee included), armor, tools, gadgets, accessories, vehicles — is never a
  stack: each one carried is an instance `{uid, item, quality, dur, dur_max,
  maker, skin, mods}` taking one bag slot (`stack_max` 1), so a bag can hold
  two rifles that differ. The instance moves WHOLE through every path:
  equip/unequip, `drop` (to the ground 2 m ahead) and pick-up, chest in/out,
  sell and the session's buyback (the same instance comes back), craft
  output, deliveries, vehicles. New instances: shop and NPC loot at quality
  50 with no maker; a craft at `min(100, 25 + round(75·(L−1)/98))` for the
  recipe skill's level L, maker = the crafter's character name (material
  grade joins the formula in Phase 33). Quality scales weapon damage and
  armor class and resists by `1 + 0.15·(q−50)/50` (±15 % at the ends) and
  `dur_max` likewise; Phase 30 spends durability ("Armor and damage"). Display tiers: Crude 1–20,
  Standard 21–40, Fine 41–60, Superior 61–80, Masterwork 81–100. A **skin**
  is a look on the base item (`weapon.pulse` skin `dune`, `weapon.smg` skin
  `frost`; `items.json` `skins`), not a separate item; other players see the
  look only (item + skin), never uid/quality/maker. uids come from the
  store's sequence in blocks of 1000 (Postgres `item_uid_seq`, SQLite one
  `item_uid` row); a server with no database counts down from −1. (The
  death spill was materials only; Phase 31 drops the whole carried bag.) Old saves migrate on load: a skin
  item id (`weapon.pulse.dune`) becomes base + skin, every unique stack
  becomes instances at quality 50, an `{slot: item}` worn map points at
  the matching instances; the JSON columns are versioned (`{"v":2,…}`) and
  rewritten on the next save.
- **Equipment** is one map, `{slot: instance}` (Phase 29; was `{slot: item}`). The slot set is data
  (`items.json` `equip_slots`, Phase 11.7): `head`, `chest`, `legs`,
  `hands`, `feet`, `back`, `under`, `accessory1`, `accessory2`, `primary`,
  `secondary`, `tool`, `gadget`, and from Phase 13 `mod` (a weapon mod,
  applied to whatever `primary` is worn). An item declares the slot it fits; an
  `accessory` item fits either accessory slot; one instance sits in one
  slot at a time, and stays in the bag while worn. `equip` with an empty item clears a slot. `primary`
  and the worn slots (`head`, `chest`, `legs`, `hands`, `feet`, `back`, `under`) are
  visible on the body and on the wire to others (`equipped` and `worn`
  events, PROTOCOL.md); Phase 30 replaced the summed armor value with
  per-zone protection ("Armor and damage" below). Equipping an item you do not own is refused.
- Ammunition is an item like any other. The weapon's `magazine` is *not* in the
  inventory — it is loaded rounds, held per equipped weapon; `reload` moves
  rounds from the `ammo.cell` stack into the magazine.

| Param | Value | Note |
|---|---|---|
| `start_credits` | 0 | new player row (Phase 22 "from nothing"; was 1000; dev fleets fund it with `SA_START`) |
| `start_items` | none | new player row (Phase 22; was `ammo.cell × 120`); the standard undersuit is issued apart from it ("Undersuits") |
| `inv_slots` | 20 | stacks and instances, not items |
| `stack_max` (weapon) | 1 | weapons do not stack |
| `stack_max` (ammo) | 300 | |

### Weapons (rule table)

Phase 2 ships one weapon. It is **hitscan** — no projectile, no travel time, no
drop. NPC projectiles arrive in Phase 3 and are a separate entity type.
A shot ends at the first static collider in its way, as an NPC's sight and
projectiles do, and on a planet with a world file at a hill: nobody is hit
through a wall. Vehicles, bodies and what players build do not stop it
(defaults chosen, open to review).

| Param | `weapon.pulse` | Unit | Note |
|---|---|---|---|
| `price` | 250 | credits | |
| `damage` | 25 | hp | before falloff |
| `fire_interval` | 0.15 | s | 400 rpm; server-enforced with 1 tick tolerance |
| `magazine` | 30 | rounds | |
| `reload_time` | 2.0 | s | cannot fire while reloading |
| `ammo_item` | `ammo.cell` | — | |
| `max_range` | 120 | m | beyond this the ray misses, full stop |
| `falloff_start` | 40 | m | full damage at or below |
| `falloff_end` | 120 | m | |
| `falloff_min` | 0.35 | × | damage multiplier at `falloff_end` |
| `spread_base` | 1.2 | deg | HIP cone half-angle at rest (Phase 28; was 0.6) |
| `spread_max` | 3.5 | deg | hip ceiling (was 2.5) |
| `spread_per_shot` | 0.20 | deg | bloom added per shot fired (was 0.35) |
| `spread_decay` | 6.0 | deg/s | bloom recovery toward `spread_base`, after the grace (was 3.0) |
| `spread_ads` | 0.20 | × | Phase 28: cone multiplier while aiming down sights (default 0.25) |
| `headshot_mult` | 2.0 | × | Phase 28: damage multiplier on a headshot (default 2.0) |
| `recoil_v` / `recoil_h` | 0.32 / 0.18 | deg | Phase 28, client-only: muzzle climb per shot / max random left-right per shot |
| `recoil_first` / `recoil_recover` / `recoil_ads` | 2.0 / 14 / 0.75 | × / deg/s / × | Phase 28, client-only: first-shot kick, settle-back rate after firing stops, multiplier while aiming |

**The armoury (2026-10-01).** Three more guns on the same schema, all
sold by the quartermaster and all firing `ammo.cell`:

| Param | `weapon.sidearm` | `weapon.smg` | `weapon.dmr` |
|---|---|---|---|
| name | Pocket Pulser | Scrap SMG | Longshot DMR |
| `price` | 120 | 220 | 480 |
| `damage` | 20 | 19 | 60 |
| `fire_interval` | 0.2 | 0.1 | 0.45 |
| `magazine` | 12 | 40 | 10 |
| `reload_time` | 1.4 | 1.8 | 2.6 |
| `max_range` | 60 | 70 | 250 |
| `falloff_start` / `end` / `min` | 20 / 60 / 0.3 | 15 / 60 / 0.3 | 120 / 250 / 0.6 |
| `spread_base` / `max` / `per_shot` / `decay` (hip, Phase 28) | 0.9 / 3.0 / 0.5 / 6 | 1.0 / 3.5 / 0.12 / 7 | 2.0 / 4.0 / 1.0 / 4 |
| `spread_ads` | 0.25 | 0.30 | 0.03 |
| `headshot_mult` | 2.0 | 2.0 | 2.0 |
| `recoil_v` / `h` / `first` / `recover` / `ads` | 0.55 / 0.15 / 1.0 / 14 / 0.8 | 0.22 / 0.20 / 1.75 / 16 / 0.8 | 0.85 / 0.10 / 1.0 / 10 / 0.7 |
| `class` | `pistol` | — | — |

`weapon.class` (optional) is the hold family. It is empty for a long gun and
`pistol` for the sidearm, and it picks the body's `*_pistol` clips. The
client paces its own trigger by the held weapon's `fire_interval`.
Every `fire_interval` (and melee `interval`) is a whole number of 20 Hz
ticks: the server rounds to ticks, so 0.075 s once fired at 10/s, not
13.3 (gap fix 2026-12-20: SMG 0.1 s at damage 19 keeps its intended ≈ 187
DPS before falloff; sidearm 0.22 → 0.2, the 4 ticks it always fired at).
`defs` TestFireIntervalWholeTicks guards it.

Damage is `round(damage · falloff)`, with `falloff` linearly interpolated from
`1.0` at `falloff_start` to `falloff_min` at `falloff_end`, clamped at both ends.

**Cone of fire (Phase 28).** The four `spread_*` numbers are the HIP cone.
Each shooter carries a bloom (degrees above `spread_base`, server-side,
per entity). At each accepted shot:

```
cone  = clamp(spread_base + bloom, spread_base, spread_max) · stance
bloom = min(bloom + spread_per_shot, spread_max − spread_base)
```

Bloom decays at `spread_decay` deg/s toward 0, but only for the time beyond
`1.25 · fire_interval` since the shooter's last shot (rounded up to whole
ticks), so holding the trigger at cadence only grows it and a pause gives it
back. Decay is computed lazily from tick numbers at the next shot — no
per-tick work, nothing persisted. `stance` multiplies: aiming (the aim bit set
in the input in effect for the shot) × `spread_ads`; moving (horizontal speed
> 1.0 m/s) × 1.5; airborne (not grounded) × 2.0 — airborne replaces moving,
never both; crouched, on the ground and not moving × 0.8 (`crouch_spread`, #496). A seated gunner's stance is 1 (the aim bit is ignored in a seat).
Changing the primary weapon resets the bloom. Recoil (`recoil_*`) is the
client's to apply and the player's to control; the server only passes the
numbers through `defs` and never moves the aim for it.

**Spread is resolved server-side and is not predicted.** The client draws its
crosshair from the same numbers so the cone is honest, but the actual deviation
applied to `dir` is drawn from the server's per-connection RNG. A client-chosen
deviation is a client-chosen hit.

**No headshots in Phase 2.** *(Superseded by Phase 28 — see "Headshots"
below.)* One hitbox per entity (below). Split hitboxes and a
head multiplier land in Phase 3 with enemies worth aiming at — they change every
damage number, and doing that once, against real enemies, beats doing it twice.

**Headshots (Phase 28).** Still one capsule per entity; the head is a zone of
it. A body whose def says `headshots` — the player body and the humanoid NPC
archetypes (grunt, gunner, warlord, the shopkeeper-type humanoids), never
creatures, wildlife, target dummies or vehicles — takes `headshot_mult` from a
hit whose point lies within the top `head_zone` = **0.30 m** of its hitbox
height, measured along the VICTIM's own rewound up from its rewound feet (the
crown cap above the height counts as head). Damage is
`round(damage · falloff · headshot_mult)` — the multiplier
after falloff, before rounding. Player hitscan shots only: melee, bursts and
NPC fire never headshot. The `hit` event carries a headshot flag (PROTOCOL
`hit` flags).

### Melee (2026-10-03)

A body carries a gun in `primary` and a **hand weapon in `melee`** (the
equip slot `secondary` became `melee`; nothing had used it). **Tab** swaps
which is in the hand (`wield`, PROTOCOL `0x0015`); with no gun worn the
blade is in hand anyway. **A swap takes 0.5 s**: the old weapon goes down
in 0.2 s, the new one comes up in 0.3 s, and until then nothing fires, swings
or aims (`swap_down`, `swap_up`, [MOVES](MOVES.md) "Weapon swap"; the same for
an equip from the bag or the bar that changes what is in the hand). Other
players see it: the arms drop with the old weapon and come up with the new
one. The left mouse button does whatever the hand holds:
shoot, or swing. No physics: a swing is an **area check** — every
damageable world entity whose capsule comes within `range` of the swinger's
chest (1.1 m up) and lies inside `arc` degrees of the facing, flattened onto
the ground, takes `damage` (`sim.InArc`). `arc` 360 hits everything around
you. Cadence is `interval`, server-enforced like `fire_interval`; no
ammunition, no rewind (targets at their current positions — at 2–3 m reach
the lag reads fine). Players are hit only where PvP is allowed (Phase 31,
"PvP and zones"). Damage trains Athletics.

| item | name | hands | `damage` | `interval` s | `range` m | `arc` ° | price |
|---|---|---|---|---|---|---|---|
| `melee.dagger` | Shiv | 1 | 16 | 0.4 | 1.8 | 70 | 40 |
| `melee.sword` | Cutlass | 1 | 28 | 0.6 | 2.2 | 100 | 110 |
| `melee.axe` | Hatchet | 1 | 32 | 0.7 | 2.0 | 90 | 110 |
| `melee.greatsword` | Greatsword | 2 | 48 | 1.0 | 2.8 | 150 | 280 |
| `melee.greataxe` | Cleaver | 2 | 56 | 1.1 | 2.6 | 130 | 300 |
| `melee.hammer` | Maul | 2 | 42 | 1.3 | 2.6 | 360 | 420 |

The hold family is `_melee` (one hand) or `_melee2h`; the swing clip is
`attack` (`attack_spin` for a 360° weapon) with that suffix, `fp_attack…`
in first person. The weapon rides the fist: blade out of the thumb side
along the knuckle row, edge toward the knuckles (`human.py blade_frame`,
the client's `EntityViews.BladeFrame` — one rule, so the clip is the hold).

**NPCs.** An archetype names a `melee` item. A pure brawler (no
`projectile_speed`) keeps its own `attack_*` numbers and lands them on
everyone in the weapon's arc; a shooter with a blade (`npc.gunner`: dagger)
swaps to it when its target comes within the blade's reach + 1.5 m and back
when the target leaves, taking 0.5 s to swap, and swings for `melee_damage`
(else the weapon's). The swap is an `equipped` event. `npc.grunt` carries a
Hatchet, `npc.warlord` a Maul.

### Throwables (2026-10-03)

A consumable with `consumable.throw {damage, radius, speed}` is thrown by
`use` (the hotbar): it leaves the hand (1.5 m up, 0.5 m ahead) at `speed`
along the look, falls under gravity, and bursts on the first thing it
touches — a body, a wall, the ground — or after 8 s. The burst (`explosion`
event, PROTOCOL `0x0001`) deals `damage` at the centre falling linearly to
half at `radius` to every damageable world entity in reach (a player's
charge never hurts players). Kills pay missions and bounties like a shot.

| item | name | `damage` | `radius` m | `speed` m/s | price |
|---|---|---|---|---|---|
| `throw.fire` | Firebomb Flask | 40 | 4.0 | 16 | 20 |
| `throw.frag` | Frag Grenade | 60 | 5.0 | 18 | 30 |
| `throw.acid` | Acid Vial | 30 | 6.5 | 16 | 36 |

All cool 1.5 s and stack to 10. `consumable.potion.heal` (Healing Draught,
+30, 16 cr) uses the same flask art. Grunts drop flasks (15 %), gunners
grenades (12 %).

### Health and damage

- `health` is an integer, `0` = dead, maximum from the entity's def.
- **Hitbox: one vertical capsule per entity**, `hitbox_radius` around the
  segment from `pos` (feet) to `pos + up · hitbox_height`. Target dummies use
  the same capsule shape with their own numbers. `up` is the entity's own
  radial up, not the shooter's. A crouched player's height is 1.3 m, a sliding
  or rolling one's 1.0 m; it is recorded with the position, so a shot meets the
  body as the shooter saw it.
- Damage applies server-side only, on the tick the shot resolves, and emits a
  `hit` event; reaching 0 emits `death` and sets the `dead` flag.
- **Players cannot be damaged in Phase 2.** Only target dummies take damage.
  Player damage, death and respawn are Phase 3 — with them come the rules that
  make dying mean something, and shipping the mechanic before those rules exist
  just means building it twice.

| Param | Value | Unit | Note |
|---|---|---|---|
| `hitbox_radius` (player) | 0.35 | m | |
| `hitbox_height` (player) | 1.8 | m | feet to crown |
| `max_health` (player) | 100 | hp | |
| `max_health` (target) | 100 | hp | |
| `target_respawn` | 3.0 | s | full health, same position |
| `rewind_max` | 0.5 | s | hard clamp on lag-compensation rewind |
| `interp_delay` | 0.1 | s | how far behind the simulation clock a client renders remote entities |

**Lag compensation.** The server keeps `rewind_max` of position history per
entity at tick granularity, and resolves a shot against the world **as the
shooter's screen was showing it**:

```
rewind_ticks = staleness + L + interp_delay      clamped to [0, rewind_max]

  L         = the server's own smoothed RTT/2 for that connection
  staleness = how far back the tick that ran fire.seq is from now
              (zero for the ordinary shot; positive when the client
              pulled the trigger against an older input)
```

Walk one shot along a single timeline and the three terms are forced. The
client fires at `t` while displaying remotes at `t − interp_delay`. The shot
arrives at `t + L`. The instant to reconstruct is therefore `interp_delay + L`
behind arrival, plus whatever extra the client's own input lag added.

The shooter's eye position comes from that same history — never from the
client. Without rewind, a hit at 100 ms and 7.5 m/s misses by 0.4 m, which is
most of a body.

**`interp_delay` is a contract, and it binds the client.** A client MUST render
remote entities at `serverClock − interp_delay`, against a clock synchronised
to the server's — **not** at a fixed offset behind whenever a packet happened to
arrive locally. The two differ by a whole one-way trip, and the server rewinds
by the first, so a client that renders by the second misses everything that
moves. This is a rule about what a client draws, so no amount of server testing
catches a breach of it; the client owes it explicitly (ROADMAP U13).

Both halves were measured wrong at once, 2026-08-27: the server rewound `L`
alone, and the retired TS client rendered on local receive time. A player
shooting what their screen showed hit 0 of 8 moving targets, while aiming at
the target's live position — which no real client can know — hit 8 of 8
(`docs/QA-STATUS.md`, C14).

### Armor and damage (Phase 30)

Armor matters per hit, not as one number. Every strike has a **damage
type** (`kinetic`, `energy`, `explosive`, `thermal`, `corrosive`) and a
**pen** (penetration, a float); every armor piece has the **zones** it
guards, a **class** 1–6 and a **resist** per type (0–0.8). The server
resolves a hit in this order (`sim.Resolve`):

1. **Zone.** A ray hit's point on the capsule: `head` if it is in the top
   0.30 m, `legs` below 0.45 × height, else `arms` when the ray's closest
   approach to the body axis is past 0.6 × radius (a shot that grazes the
   side), else `torso`. A melee swing (no ray) is `torso`. A blast is
   `spread`: its damage is split head 10 % / torso 45 % / arms 20 % /
   legs 25 %, each share meeting its own zone's guard.
2. **Headshot multiplier** first (it is the shot's damage), then armor.
3. **The zone's guard**: the best worn piece covering it (highest class;
   ties by total resist). Slot coverage when the item names no `zones`:
   head → head; chest → torso + arms; hands → arms; legs and feet → legs.
   Class and resist are scaled by quality and by **wear**: full value down
   to half durability, then linearly to half at 0. Resist caps at 0.8.
4. **Pen vs class.** `pen ≥ class`: penetrated, `damage × (1 − resist ×
   0.25)`. `pen < class`: **stopped**, `damage × (1 − resist) ×
   0.6^(class − pen)`. Class 0 = no guard, damage untouched. At least 1.
5. **Wear.** The piece that guarded the hit loses `max(1, round(absorbed
   × 0.1))` durability (absorbed = damage before − after).

The `hit` event's flags say armored / stopped and the zone (PROTOCOL.md);
the client draws a stopped hit's marker smaller and steel-blue, with
STOPPED or PEN under the reticle.

| Weapon | Type | Pen | | Armor (quality 50) | Weight | Class | kin / en / exp / th / cor |
|---|---|---|---|---|---|---|---|
| Pulse rifle | energy | 3 | | Scout (all 5) | light | 2 | .15 / .25 / .10 / .15 / .10 |
| SMG | energy | 2 | | Raider (helm, suit, legs) | medium | 3 | .25 / .20 / .20 / .40 / .15 |
| Longshot DMR | energy | 5 | | Bulwark helm/legs/gloves/boots | heavy | 4 | .45 / .35 / .35 / .25 / .25 |
| Sidearm | energy | 2 | | Bulwark suit | heavy | 5 | as above |
| Dagger | kinetic | 2 | | Iron plate | heavy | 4 | .50 / .15 / .30 / .10 / .05 |
| Sword, axe | kinetic | 3 | | | | | |
| Greatsword, greataxe | kinetic | 4 | | | | | |
| Hammer | kinetic | 5 | | | | | |
| Frag / fire / acid | explosive 4 / thermal 2 / corrosive 3 | | | | | | |

A worked hit: the DMR (60, pen 5) on a Bulwark suit's torso (class 5,
energy .35) penetrates for `60 × (1 − .35 × .25)` = 55; the pulse rifle
(pen 3) on the same suit is stopped: `damage × .65 × .6²` = 23 % of it.

**NPCs** run the same code. An archetype's `worn` items guard it as a
player's would (base quality, never worn down — ponytail: NPC gear does
not wear until it drops as loot); its attack is the type and pen of the
weapon it uses (melee for a swing, primary for a round), or its own
`damage_type`/`pen`. `worn` can name a `hair` too, which is sent and shown
like a player's and guards nothing. **Wildlife** has natural armor by family
(`server/data/natural.json`, keyed by mob id prefix — `mobs.json` is
generated): blobs class 1 kinetic .4 / corrosive .3, big beasts 2, mechs 3
(kinetic .4, energy .2, thermal .3), aliens 2 (corrosive .6), dungeon
undead 1 (thermal .5), flyers 0 (explosive .2), humans 1.

**Weapon durability.** A gun loses 1 per 50 shots fired, a melee weapon 1
per 10 swings. The count lives on the weapon instance (`uses`, loop
defaults 2026-12-20): it is saved with the item, so shots fired across
reconnects and restarts add up, and a traded gun keeps its count. Below 25 % durability its spread and recoil grow linearly to
× 1.5 at 0. **Death** costs every worn item 10 % of its `dur_max` (the
carried bag drops on a contested death, the worn gear stays and pays this
instead).

**Repair** at a workbench (the NPC bench or a placed `structure.bench`,
REPAIR tab): costs the item's `repair` material — derived at load from its
recipe's biggest input (not the core) at half the quantity, × the fraction
worn, rounded up, at least 1 — restores `dur` to full and lowers `dur_max`
by 3 % by default (rounded, at least 1). Weapon proficiency can reduce this to 2 % or 1 %. An item is repaired until it is not worth it.

**Starter repair (loop polish 2, 2026-12-20).** Vendor starter gear (an
item some shop stocks: the sidearm, the Scout set, the pack, the tools —
defs `vendor`) and any instance of Crude or Standard quality (≤ 40) repair
with **scrap** instead: `repair_basic` = Scrap × 2 per unit of the item's
derived material (a steel plate is about three raw units, scrap one), × the
fraction worn, rounded up, at least 1. Fine and better crafted gear keeps
the derived rule above (steel plate for most metal). The durability loss calculation
is the same for both. The REPAIR tab says what it needs and what you have
("needs 2 Scrap · you have 0 · pull scrap off any wreck").

### Weight and carrying (Phase 30)

Every item has a `weight` (kg). Everything in the bag counts, worn items
included; a vehicle's hold does not. **Capacity** = 40 kg + 0.3 per
Athletics level + a worn pack's `carry` (the Scout pack, +15).

| Load | Rule (server AND the client's shared sim — `Input.Load`) |
|---|---|
| ≤ capacity | free |
| over capacity | no sprint, move speed × 0.75 |
| over 1.5 × capacity | pinned: no movement, no jump. A gather never takes you here (it refuses `pinned`, "Nodes — The channel"); a pick-up, chest take or bank take still can |

A dev fleet's harness may lift the 40 kg base with `SA_CARRY_KG` (t44, t45
and t47 seed structure bills heavier than a body; they set 1000). Never in prod.

**Armor weight class** costs sprint on top of Athletics: the heaviest worn
piece's class — light 0 %, medium 5 %, heavy 12 %.

**Cargo holds.** A rover or a ship (400 kg each) has a hold:
hold F at it (a tap still boards) and the chest panel opens on it, titled
CARGO and counted in kg; `chest_put` / `chest_take` with the vehicle's id,
reach 8 m. A put past the hold's kg is refused `too_heavy`. The hold is part
of the vehicle and goes where it goes, with a thief too; who may open it is
under "Vehicles are things in the world". Haul ore to the ship, fly it home.

**The public rover's shared hold (loop polish 2).** The spawn rover (no
owner) has a 400 kg hold too, so a new player's first haul needs no dock:
anyone may put and anyone may take — it is **not** safe storage, and the
prompt says so ("hold for the SHARED hold (anyone can take from it)"). It
lives as long as the server process (never persisted). An owned vehicle's
`spawn` row names its owner (`vehicle.rover\0Kade`, PROTOCOL), so the client offers
"hold for your cargo hold" only on your own vehicle and "drive (Kade's)" on
someone else's. Over capacity, the HUD line points at it: "OVERLOADED … ·
load a rover's hold or a chest".

The character sheet (C) shows HEAD / TORSO / ARMS / LEGS (class and worn
piece's durability, resists in the tooltip) and CARRY (kg / capacity); the
HUD shows `kg / cap KG` under the credits, and OVERLOADED / PINNED in red.
Tooltips show type and pen on weapons, class / zones / weight class /
resists on armor, and every item's weight.

### Weapon customization (Phase 32)

A gun has attachment **slots** (`items.json` `slots`): rifle, SMG and DMR
`optic`, `muzzle`, `underbarrel`, `magazine`; the pistol `optic`, `muzzle`,
`magazine`; melee none. An **attachment** is a unique item instance
(quality, durability, maker, weight) with `attach {slot, fits, effects}`;
`fits` names weapon families (`weapon.family`: rifle, smg, dmr, pistol).
Fitted (`mod` op), it leaves the bag and lives inside the weapon's `mods`,
whole, with its `slot`; stripped, the same instance comes back (no free bag
slot: `bag_full`). The weapon carries its mods through trade, drop, chest,
bank, the death bag and restarts, and weighs what they weigh. Fit or strip
anywhere, not while downed, dead or mid-channel. The Phase 13 global `mod`
slot stays as it was (`ponytail:` retire it when nothing sells or drops
those three items).

**One fold.** `sim.FoldWeapon` is the only place a weapon's numbers are
made: def → damage × quality (Phase 29) → spread/recoil × wear (Phase 30)
→ attachments (slot order optic, muzzle, underbarrel, magazine; each
attachment's effects in key order) → ammo type → (WeaponWith) the Phase 13
worn mod. Cone of fire, the reload channel, magazine size, falloff,
penetration and NPC hearing all read it; `TestNoWeaponReaderBypassesFold`
fails a new reader that goes round it. The client mirrors it in
`client/shared/Core/WeaponFold.cs` (recoil kick, bloom ring, ADS time,
zoom, the gunsmith's deltas); `test/tools/fold-parity.mjs` holds the two
equal.

**Effects** are multipliers (zoom is absolute; `no_flash` and `laser` are
flags). Quality scales them: a gain (the stat moving the good way) is
`1 + (m − 1)·f(q)`, a cost `1 + (m − 1)/f(q)`, with the Phase 29 curve
`f(q) = 1 + 0.15·(q − 50)/50`. Lower is good for `spread_ads`, `ads_time`,
`spread_hip` (the hip cone, × after the stance), `bloom` (spread per shot),
`recoil_v`, `recoil_h`, `sound` (the shot's sound radius), `reload`; higher
for `magazine` (× then rounded) and `falloff` (start and end).

| Attachment | Slot | Fits | At quality 50 | At quality 100 |
|---|---|---|---|---|
| Reflex Sight `att.optic.reflex` | optic | rifle, smg, pistol | ADS spread ×0.80, ADS time ×0.80; 1×, a lit dot | ×0.77, ×0.77 |
| 4x Scope `att.optic.scope4` | optic | rifle, smg, dmr | zoom 4×, ADS spread ×0.60, ADS time ×1.40, hip spread ×1.20 | 4×, ×0.54, ×1.35, ×1.17 |
| Suppressor `att.muzzle.suppressor` | muzzle | all | sound ×0.25, no muzzle flash, falloff ×0.80 | ×0.14, —, ×0.83 |
| Compensator `att.muzzle.comp` | muzzle | all | recoil v ×0.65, recoil h ×1.30, bloom ×1.15, sound ×1.30 | ×0.60, ×1.26, ×1.13, ×1.26 |
| Vertical Grip `att.under.grip` | underbarrel | rifle, smg, dmr | recoil v and h ×0.80, ADS time ×1.15 | ×0.77, ×1.13 |
| Laser Module `att.under.laser` | underbarrel | rifle, smg, dmr | hip spread ×0.70; a beam and dot everyone sees | ×0.655 |
| Extended Magazine `att.mag.ext` | magazine | all | magazine ×1.5 (rifle 45), reload ×1.25 (2.5 s) | ×1.575 (47), ×1.22 |
| Quick Magazine `att.mag.quick` | magazine | all | reload ×0.70 (1.4 s), magazine ×0.90 (27) | ×0.655, ×0.91 (27) |

The reflex does not fit the DMR: its sight line sits inside the DMR's
built-in scope. The 4x replaces that scope's view (it sheathes the tube).

**Ammo types.** A weapon loads its `ammo_item` or any ammo whose
`ammo.base` it is; the `ammo` op picks one, and that is all it fires: the
reload takes only that type, none carried is `no_ammo`. Switching unloads
the held gun's magazine into the bag: the rounds a reload took from it, not
those a gun comes with when it is taken in hand, which are fired first. Penetration for the Phase 30 class
formula is the weapon's `pen` + the ammo's.

| Ammo | Damage | Pen | Pulse rifle (25 dmg, pen 3) vs class 0 / 3 / 4 / 5 / 6 (torso, raider suit resist 0.2 at class 3) |
|---|---|---|---|
| Energy Cell `ammo.cell` | ×1 | +0 | 25 / 24 / 15 / 9 / 5 (bare resist 0 rows: 25 25 25 25 15 9 5 for class 0–6) |
| AP Cell `ammo.cell.ap` | ×0.8 | +2 | 20 / 19 / 20 / 20 / 12 |
| Hollow Cell `ammo.cell.hp` | ×1.25 | −2 (floor 0) | 31 / 9 (stopped) / 7 / 4 / 2 |

**Reload is a channel** (Phase 32 made it honest): the `reload` reply gives
the effective `reload_time`, and the server drops every shot until it has
passed. **Sound**: every accepted shot is heard by each NPC with an aggro
radius within the weapon's `sound_radius` (rifle 45 m, SMG 40, DMR 60,
pistol 30) of the shooter: for 5 s its aggro radius reaches the shooter
(+2 m), so one in line of sight turns on them; a passive animal (radius 0)
never does. Other players' clients play a shot at a volume and reach from
the shooter's folded `sound_radius`, and draw no flash or tracer reveal for
a suppressed one.

**Sources.** No vendor sells an attachment or a special ammo type. Each has
one recipe (`tools/gen_recipes.py`, `craft.json` shapes `att.*`, `ammo.ap`,
`ammo.hp`): attachments are finals from components (reflex = visor +
emitter, 4x = 2 visors + barrel, suppressor = barrel + padding, compensator =
barrel + plating, grip = grip frame + padding, laser = emitter + grip frame,
extended magazine = 2 magazine bodies, quick magazine = magazine body + grip
frame; the bench, the assembler at rare), AP cells = power cell + steel, hollow
cells = power cell + polymer (20 by hand, Chemistry). Raider grunts drop
each attachment at 1.5 %, AP and hollow cells at 5 %; the warlord 6 % and
25 %.

**Visible.** Every gun model carries `socket.optic`, `socket.muzzle`,
`socket.under` (long guns) and `socket.mag`; each attachment model's origin
sits on its socket. Fitted parts are drawn on the first-person gun, the
third-person / remote gun (the `equipped` event's tail names them) and the
sheet doll. Aiming with an optic lines the eye up with the optic's
`sight`→`front`, not the iron sights; the 4x narrows the FOV fourfold and
scales mouse sensitivity with it.

**Gunsmith** (from a weapon in the bags, or its key): the gun drawn large,
its slots, what in the bag fits each (quality tier), the stat change
current → would-be in green / red before committing, and the ammo type
with counts. Weapon tooltips list fitted parts and the loaded ammo.

### Interaction

One mechanism, reused by shop NPCs now, loot in Phase 3, and vehicles in
Phase 4/5.

- An entity is **interactable** if its def carries a `verb` (`"Talk"`,
  `"Pick up"`, `"Board"`).
- A candidate must be within `interact_dist` of the player's eye **and** inside
  the look cone: `dot(look_dir, normalize(target_eye − eye)) ≥ cos(interact_cone)`.
- Among candidates, the one with the **largest** dot product wins — the thing
  you are most directly looking at, not the nearest. Nearest picks the wrong
  target when two NPCs stand together.
- **Low things are easier to aim at.** Loot, a body to loot, a dropped bag, a
  downed player and the bank are aimed at over their whole size, not at one
  point: the look need only come within the cone of any part of them. The
  server asks for reach alone there (feet to feet): `loot_pickup_radius` for
  loot, `interact_dist` for the bank and a dropped bag. (*Default chosen, open
  to review.*)
- **An icon stands over everything that can be used**, from a little way off,
  and says what kind it is: talk, shop, bank, station, ore, wreck, loot, chest,
  vehicle, ship. The one a press would use is larger, white and carries its
  name, with a second line only for what the icon cannot say: what it needs,
  how long it is empty, whose it is, what holding the key does, STEAL. There
  is no "F · drill iron node" line on the screen any more. The icons go while
  a channel runs, a panel is open or the sights are up. (*Default chosen, open
  to review.*)
- The interact key sends the opcode that verb maps
  to. **The server re-validates distance and cone on the `cmd`** — the client
  check is a UI affordance and nothing more.

| Param | Value | Unit |
|---|---|---|
| `interact_dist` | 3.0 | m |
| `ui_close_dist` | 5.0 | m — an NPC's panel (shop, bench) closes when the player is further than this from the NPC (Phase 13) |
| `interact_cone` | 20 | deg (half-angle) |

### Shop NPCs

- Entity type `0x0003`, no AI, no movement, no health. Placed by a zone file,
  facing a fixed direction, standing on the terrain.
- Defined in `server/data/npcs.json`: display name, model asset id, `verb`, and
  a `stock` list of `{item, price}`. Prices live on the NPC, not the item, so
  the same item can cost different amounts in different places later.
- `shop_list` returns the stock. `shop_buy` validates, in this order: the NPC
  exists and is a shop; the player is in range and in cone; `qty` is 1..1000
  (`bad_qty`, and a daily cap does not count the try); the item is in
  stock; the player can afford `price × qty`; there is inventory space. Then it
  debits and grants **atomically** — a purchase never half-applies.
- Stock is unlimited in Phase 2. Finite stock is a field in the same JSON when
  it is wanted; nothing else changes.

### Static colliders

Rocks stay client-scattered and non-collidable. **Anything the player must not
walk through is authored into a zone file** and shipped in the `colliders`
message (`docs/PROTOCOL.md`). (Rocks: superseded below.)

#### Full collision (2026-10-02)

Playtest: "the game should have full collision". Everything solid, on both
sides, through the existing sphere-vs-collider rule (`ResolveColliders` /
`nearest`) -- no new solver:

| Mover | Shape | Pushed out of |
|---|---|---|
| body (player, NPC) | its chest sphere (`body_radius`, `body_sphere_h`) | everything below |
| rover | 3 hull spheres r 1.00 at (0, 1.05, 0 and ±0.80) local, step 8b | everything below |
| ship | 3 hull spheres r 1.40 at (0, 1.30, 0/±2.40) local, step 4a | everything below |

Solid: the shipped colliders; **rocks** (each a sphere: centre 0.4 of its
height up, radius 0.45 of its narrower footprint) from the same seeded
scatter the client draws, run server-side on the wire-quantized field
(`sim/rocks.go`, held to the client's by `t38-rock-parity`); **solid props**
(barrel, barrels, generator, dish, loot crate -- model bounds as a box;
bones walk-through); and every **moving thing but yourself** at its
start-of-tick pose: on-foot players and live NPCs as body spheres, rovers
(half 0.85 × 0.55 × 1.12, centre 0.75 up) and ships (half 1.40 × 1.30 ×
3.60, centre 1.30 up) as boxes. Seated bodies are not obstacles. Order:
static, rocks, props, then moving bodies. The client predicts against the
same list built from what it draws. One-sided: nothing transfers momentum,
so a rover stops against a player rather than shoving them, and the player
is pushed out of the rover's box on their own step. A vehicle at rest with
nobody at the controls is not pushed out of bodies at all: only the player or
creature gives way, so nobody walks a parked vehicle off its spot (#404).

A vehicle that has not moved for a second, with nobody at its controls, rests: the
server steps it once a second, and every tick again while another vehicle moves
within 2 m of its hull or somebody takes the controls. If what it stands on goes, it
falls within that second (#512).

**Authoring frame.** Authoring boxes in world space on a sphere is not humanly
possible, so a zone file is written in a **local tangent frame** at the zone's
`origin_dir` and composed to world space by the server at load:

```
# zone frame, once per zone
up     ← normalize(origin_dir)
ref    ← (0,0,1)  unless |dot(ref, up)| > 0.999, then (1,0,0)
north  ← normalize(ref − up·dot(ref, up))
east   ← cross(up, north)
origin ← up · radius(terrain, up)

# per object, from its local p = (x, y, z)
dir      ← normalize(origin + east·p.x + north·p.z)      # walk out along the surface
world_pos ← dir · (radius(terrain, dir) + p.y)           # y is height ABOVE the ground

# re-derive the frame at the object's own position, so it stands on its own up
north_p  ← normalize(north − dir·dot(north, dir))
east_p   ← cross(dir, north_p)
world_quat ← quatFromBasis(east_p, dir, north_p) · local_quat
```

Local `+y` is up, `+x` is the `east` of the data, `+z` is north, and the frame is right-handed —
so a zone file reads like a flat level, which is the whole point. This `east` is on the
left of who faces north: the compass and the maps call it west (docs/FRONTIER.md "Which way is east").

Two details that are easy to get wrong and expensive to find later:

- **`y` is height above the ground, not height above the zone origin.** A zone
  200 m across on a 1,500 m planet drops ~3 m at its edge; authoring against the
  origin plane would bury the far wall.
- **Each object is oriented by its own local up**, re-derived at its own
  position, not by the zone origin's. Using the origin frame throughout leans
  the far wall by `200/1500` ≈ 8°, which reads as broken from ten metres away.

**The site is flattened, not assumed flat.** A zone declares `flatten_radius`
and `flatten_falloff`; the terrain generator levels the radius field to the
zone origin's radius inside `flatten_radius` and blends out over
`flatten_falloff`, **before** the field is encoded for the wire. Both ends
therefore see the flattened terrain with no special case, and a retune of the
noise cannot put a wall halfway underground. Flattening only ever makes terrain
more walkable, so ROADMAP criterion 9 still holds.

**Player collision shape: one sphere at chest height**, radius `body_radius`
centred at `pos + up · body_sphere_h`. Not a capsule.

> `ponytail:` a chest sphere blocks walls and cannot be stepped over or crawled
> under, which is right for Phase 2's walls and posts. A waist-high
> crate is climbed (`climb_min`, #496); a low gap you crouch through it cannot
> express. Upgrade to a swept capsule when a zone wants one — the resolve step is the only caller.

**Integrator addition.** The on-foot `step` gains one stage between the existing
terrain resolution and the end of the tick:

```
  # 7.  Terrain resolution (unchanged) — the single writer of grounded
  (pos, vel, grounded) ← resolve(pos_old, pos, vel, mode, terrain)

  # 8.  Static collider resolution
  c ← pos + up·body_sphere_h
  for each collider in colliders:                 # world order, as received
      (hit, n, depth) ← nearest(c, body_radius, collider)
      if hit:
          pos ← pos + n·depth                     # push out along the exit normal
          c   ← pos + up·body_sphere_h
          if dot(vel, n) < 0:
              vel ← vel − n·dot(vel, n)           # cancel velocity into the surface
          if dot(n, up) ≥ cos(max_slope):         # standing on top of it
              grounded ← true

  # 9.  Re-seat on the terrain if step 8 pushed the feet under it
  r ← radius(terrain, normalize(pos))
  if |pos| < r:
      pos ← normalize(pos)·r
      vel ← vel − up·min(dot(vel, up), 0)

  # 10. Feet on a top (#496; treads before it). The highest top face, no steeper
  #     than max_slope and not under the terrain, whose footprint holds the feet (to 1 mm:
  #     that much a collider's float32 loses on a planet),
  #     within ground_snap (a tread: a step) of them if the body walked, or one the
  #     feet crossed in a fall: pos onto it, no radial velocity, grounded. For a
  #     box the height counts from before step 7 drew the feet to the terrain, and
  #     a slope adds what it rises in a tick, |vel|·dt·sinθ: a ramp is walked both ways.
  #     It carries nobody who rises faster than 0.1 m/s from the ground and from the box:
  #     far out on a station's deck the two are not the same way.
  (pos, vel, grounded) ← seatTops(pos_old, pos, vel, mode, colliders)
```

Order is binding on both ends. `nearest` is sphere-vs-OBB (transform the sphere
centre into the collider's local frame, clamp to `±half`, transform back) and
sphere-vs-sphere; both are total and neither allocates.

> `ponytail:` one push-out pass, not an iterative solver. A player wedged into
> an interior corner of two colliders can resolve to a slightly wrong spot.
> Iterate the loop 2–3 times if a zone's geometry makes that visible — same
> code, one outer loop.

| Param | Value | Unit | Note |
|---|---|---|---|
| `body_radius` | 0.35 | m | collision sphere |
| `body_sphere_h` | 0.9 | m | chest height above the feet |
| `collider_max` | 6000 | — | one `colliders` message of up to 256 KiB |

## Phase 3 — NPC combat at an encampment

Spec for `netcode` + `game`. Phase 3's playable proof is clearing a hostile
camp: enemies notice you, close or shoot, hurt you, and drop loot
(`docs/ROADMAP.md`).

### NPC archetypes (rule table)

Two archetypes. One closes, one keeps its distance — that contrast is the
whole fight, and a third variant adds nothing until these two feel right.

| Param | `npc.grunt` (melee) | `npc.gunner` (ranged) | Unit |
|---|---|---|---|
| `max_health` | 60 | 40 | hp |
| `move_speed` | 4.0 | 3.0 | m/s |
| `aggro_radius` | 22 | 30 | m |
| `leash_radius` | 45 | 45 | m — from its POST, not from the player |
| `attack_range` | 2.0 | 26 | m |
| `attack_damage` | 12 | 8 | hp |
| `attack_interval` | 1.2 | 1.6 | s |
| `attack_windup` | 0.35 | 0.25 | s — telegraph before damage lands |
| `projectile_speed` | — | 45 | m/s |
| `turn_rate` | 360 | 270 | deg/s |
| `xp` / loot roll | `loot.grunt` | `loot.gunner` | — |

A shooter that also carries a blade (`melee`) swaps to it inside the
blade's reach + 1.5 m: `melee_damage` per swing at `melee_interval` s (loop
polish 2: the gunner's Shiv swung at the Shiv's own 0.4 s, 20 dmg/s — twice
a grunt's axe; it is now 8 per 1.0 s). The warlord had `kind: ranged` with
no `projectile_speed`, so it fell to the brawler branch, which stretches a
held weapon's reach to `attack_range`: a 360° Maul at 26 m. It now shoots
(pulse, 14 per 1.0 s, 45 m/s) and swings the Maul (20 per 1.3 s) only up
close.

**Leash is measured from the NPC's post, not from the player.** Chasing "until
the player is far away" means a kited enemy follows forever, because the player
controls the distance. Anchoring to the post bounds the fight to its camp.

**Every attack has a windup.** Damage that lands the instant an enemy decides
to attack is unreadable and unfair — the player needs a frame to react in. The
windup is also when the animation would play, so the number is not decoration.

### AI state machine (binding — implement this table, not the concept)

States: `IDLE`, `PATROL`, `AGGRO`, `ATTACK`, `LEASH`, `DEAD`.

| From | To | When |
|---|---|---|
| `IDLE` | `PATROL` | it has a patrol route and `idle_dwell` (3 s) has elapsed |
| `IDLE`/`PATROL` | `AGGRO` | a living player is within `aggro_radius` and in line of sight |
| `AGGRO` | `ATTACK` | target within `attack_range` and in line of sight |
| `ATTACK` | `AGGRO` | target outside `attack_range · 1.15` (hysteresis) or LOS lost |
| `AGGRO`/`ATTACK` | `LEASH` | distance from its POST exceeds `leash_radius` |
| `AGGRO`/`ATTACK` | `LEASH` | the target is LOST — no living candidate within `aggro_radius` with line of sight — for `lose_target` (2 s) |
| `LEASH` | `IDLE` | back within `post_arrive` (1.5 m) of its post |
| any | `DEAD` | health reaches 0 |
| `DEAD` | `IDLE` | `npc_respawn` (20 s) elapsed, at full health, at its post. A wildlife herd member waits past it while a living, not-downed player is within its `aggro_radius` of its post, and respawns the first tick the area is clear (loop defaults 2026-12-20). Zone NPCs (camp, outpost) do not wait |

**Losing the target must send an NPC home.** Leash keyed only to
distance-from-post leaves an enemy that chased you a short way and then lost
you standing in the open forever: it is inside its leash radius, so it never
disengages, and it has no target, so it never moves. Measured before this rule
existed — an NPC sat 17.9 m from its post for 60 s. The `lose_target` grace
period stops it snapping home the instant a target ducks behind cover.

**The `ATTACK`→`AGGRO` threshold is `attack_range · 1.15`, not `attack_range`.**
Equal thresholds make an enemy at exactly that distance flip state every tick,
which shows up as a stuttering, twitching model and a machine-gun attack
cadence. Hysteresis is not polish here.

**Target selection:** the closest living player inside `aggro_radius` with line
of sight. Re-evaluated every `retarget_interval` (0.5 s), NOT every tick —
per-tick re-evaluation makes an NPC oscillate between two equidistant players
and never reach either.

**Line of sight** is a ray from the NPC's eye to the target's eye against the
static collider list only (GDD "Static colliders"). Terrain is not tested: at
these ranges the horizon does not occlude, and sampling the field along a ray
is far more expensive than the two box tests it replaces.

| Param | Value | Unit |
|---|---|---|
| `idle_dwell` | 3.0 | s |
| `retarget_interval` | 0.5 | s |
| `lose_target` | 2.0 | s |
| `post_arrive` | 1.5 | m |
| `npc_respawn` | 20 | s |
| `attack_range_hysteresis` | 1.15 | × |

### Wildlife — herds and wandering (Phase 14)

The mob library (`art/mobs/CATALOG.md`, 69 archetypes in `server/data/mobs.json`)
is placed in the open country between the POIs as **herds**: small groups of
one archetype that stand on unflattened ground, wander a few metres around
where they spawned, and fight with the same brain, steering, loot and
respawn rules as a camp grunt. Nothing about an individual mob is new; the
herd is the unit of authoring and the wander leg is the one new behaviour.

**Data — `server/data/haven/wildlife.json`** (loaded into `defs.Registry.Herds`,
file order kept; the defs audit refuses the file rather than the server
limping on a bad herd):

```json
{
 "version": 1,
 "herds": [
  {"id": "herd.blobs.east", "def": "mob.blob.green_blob", "count": 4,
   "origin_dir": [0.2462021, 0.7891895, 0.5626407], "spread": 5.0, "wander": 10.0}
 ]
}
```

| Field | Meaning | Audit |
|---|---|---|
| `id` | herd id, `herd.*` | unique |
| `def` | an NPC archetype id | exists in `reg.NPCs`; `max_health > 0` and `move_speed > 0` (a combatant) |
| `count` | members | 1–12 |
| `origin_dir` | unit direction of the herd centre, placed by hand like a zone | finite, non-zero; normalised at load |
| `spread` | metres: members are scattered inside this disc around the centre | `>= 0`; for `count > 1`, `>= 1.5 × def radius × sqrt(count)` so members never spawn stacked |
| `wander` | metres: how far a member strays from its own post while idle; `0` = stands still like a camp NPC | `0 <= wander <= def.leash_radius − 2` |

The audit also rejects a herd centre within `30 m` surface distance of
spawn or of any zone `origin_dir`, and a file whose members total more than
`64` — snapshots carry every world entity to every client (no interest
management yet), so the herd budget is a bandwidth budget.

**Placement (`defs.ComposeHerd`, deterministic, no RNG).** Member `i` of
`count` sits at polar offset `r = spread · sqrt((i + 0.5) / count)`,
`θ = i · 2.399963 rad` (the golden angle) in the herd's tangent frame — the
same east/north frame `ComposeZone` builds from `origin_dir` — glued to the
surface with the terrain's radius function, facing outward along its offset
(a lone member faces east). Herds are placed **after the rover**, in file
order, continuing the world-entity id range, so no existing entity id moves.
Each member is an ordinary NPC entity: `CombatStateFor` post at its own
spot, `npc_respawn` returns it there, the loot table is the archetype's.
**A herd member does not respawn on top of a player** (loop defaults
2026-12-20): its respawn holds while any living, not-downed player stands
within its `aggro_radius` of its post, so a bag dropped among the blobs can
be recovered; it respawns the first tick the area is clear.

**Wandering** is the `PATROL` state given a leg to walk. The brain's table
above is unchanged (`IDLE → PATROL` after `idle_dwell`; `PATROL → AGGRO` on a
target); what `PATROL` does is decided by the member's `wander` radius:

| `wander` | `PATROL` means |
|---|---|
| `0` (every zone NPC) | inert, exactly as today |
| `> 0` | pick a point, walk to it, pause, repeat |

The leg, binding:

| Param | Value | Unit | Rule |
|---|---|---|---|
| `wander_pick` | uniform in the disc | — | a point inside `wander` of the member's **post** (not its current position, so legs never drift away), in the post's tangent plane, glued to the surface; re-rolled (up to 8 tries) while the ground there is not `Walkable`; after 8 misses the leg is skipped and the pause restarts |
| `wander_speed` | 0.5 | × `move_speed` | the walk; `AGGRO`/`LEASH` steer at full `move_speed` as before |
| `wander_arrive` | 1.0 | m | the leg ends when the member is within this of its point |
| `wander_leg` | 8.0 | s | or when the leg has run this long (a point behind a rock is abandoned, not pushed at forever) |
| `wander_pause` | uniform 1.0–4.0 | s | standing still between legs; the first leg starts after a pause too |

The server's RNG rolls the point and the pause (it is server-owned and
already under `s.mu`; NPC motion is not in the conformance diff). Leaving
`PATROL` for any reason drops the current leg; dying drops it; a respawned
member starts from `IDLE` at its post with no leg. A wandering member is
still subject to the leash rule — it never needs it, because
`wander <= leash_radius − 2` is audited.

**What a herd is not.** No pack aggro (a member that notices you does not
wake its neighbours — their own `aggro_radius` does that soon enough), no
herd-level respawn, no migration, no flyers in the air (the `mob.flying.*`
archetypes walk; a flight regime for NPCs waits for a reason). Each of those
is a one-line trigger in the ROADMAP's Deferred table when it is wanted.

### Steering (binding)

NPCs move on the sphere with the same radial-up frame the player uses. They do
NOT run the player's on-foot integrator: no jump, no slide, no air control.

```
step(npc, dt):
  up      ← normalize(pos)
  toward  ← tangent(target − pos, up)          # projected into the tangent plane
  desired ← normalize(toward) · move_speed
  facing  ← rotateToward(facing, normalize(toward), turn_rate · dt)
  vel     ← desired  if slopeOK(terrain, pos)  else  slide(vel, up, terrain)
  pos     ← pos + vel · dt
  pos     ← normalize(pos) · radius(terrain, normalize(pos))   # glued to the surface
```

**NPCs are glued to the surface** rather than simulating gravity: a walking
enemy has no reason to leave the ground, and the moment it does, every
airborne edge case in the player integrator becomes an NPC bug too.

They resolve against static colliders with the same `ResolveColliders` the
player uses — one wall rule, not two.

**No pathfinding, no navmesh.** Direct steering with slope rejection is enough
for an open camp on smooth terrain. The trigger to revisit is the first
encampment whose geometry can trap an NPC in a concave corner.

### Player death and respawn

| Param | Value | Unit |
|---|---|---|
| `player_max_health` | 100 | hp |
| `respawn_delay` | 5.0 | s |
| `respawn_invuln` | 3.0 | s — after respawn |
| `health_regen_delay` | 8.0 | s — out of combat |
| `health_regen_rate` | 8 | hp/s |

- Phase 31: 0 health is DOWNED first, not death — see "Soft death" below.
- Death: velocity zeroed, `dead` flag set, input ignored except look. A dead
  player's cmds are refused `dead` until the respawn, but for those a downed one
  may send ("Soft death"). The body
  stays where it fell for the delay — an instant vanish reads as a disconnect.
- Respawn at the safe zone nearest the body (by arc: the spawn pad or the
  relay, any zone with `security: safe`), on a clear spot near its origin
  (1 m rings out to 8 m, off players, solids and entities), full health,
  with `respawn_invuln` of immunity. Without it a camp that killed you once
  kills you again before you can move.
- **Worn gear and credits are kept on death.** What you carry drops in your
  bag on a contested death ("Death and the bag").
- Regeneration starts `health_regen_delay` after the last damage TAKEN, and
  stops the moment damage lands again.

#### Soft death (Phase 31)

Dying is not instant, so it is not crushing. At 0 health a player goes
DOWNED: on the ground, crawling, bleeding, its teammates (or anyone) able
to pick it up.

| Param | Value | Unit |
|---|---|---|
| `crawl_speed` | 0.8 | m/s — no sprint, jump, aim, fire, use |
| `bleed` | 60 × clamp(1 − overkill / max, 0.25, 1) | s — 15–60 s, worse wounds bleed faster |
| `bleed_hit` | 0.6 | s of bleed per hp of damage taken while downed |
| `revive_reach` | 2.0 | m — start a revive or execute |
| `channel_keep` | 2.5 | m — the pair may drift this far |
| `channel_still` | 0.5 | m — the channeller may shift this far (unless the item says `moving`) |
| revive, bare hands | 4 s → 25 % | — anyone can revive |
| revive, medkit | 2 s → 60 % | — consumed on success; no longer in the bag at the end, no revive |
| revive, stim (`consumable.stim`) | 1 s → 40 %, on the move | — chemistry 5, 2 leather + 2 parts → 2 |
| `execute` | 2.0 | s — PvP rules apply |
| NPC bleed | 8 | s — humanoid NPCs only; any hit finishes |

- **Instant death** skips downed: a headshot kill, or a blast whose overkill
  is more than the victim's max health.
- **While downed** a headshot, or a blast over 100, kills; any other hit
  shortens the bleed by `bleed_hit` per hp. Regeneration stops.
- **The bleed runs out**: death. **Give up** (`give_up`): death now.
- **Revive**: anyone, friend or stranger, standing within reach, still. The
  best carried revive item is used unless one is named. Getting hurt,
  moving, drifting apart, or the target dying breaks the channel.
- **Execute**: the finishing move on a downed body you are allowed to hurt
  (PvP rules). A downed NPC needs no execute — any hit finishes it, and the
  kill goes to the finisher; left alone it dies after 8 s and the kill goes
  to whoever downed it. NPCs never revive.
- Downed you can still open the inventory and skills, chat, manage the party.
- **The last 20 s of a bleed are incapacitated**: no more crawling, on the back.
  A heavy wound starts there.
- **Grab and drag** (V): anyone may take hold of a downed player within 2 m and
  pull them along at 1.6 m/s, both hands full: no weapon, sprint, jump, item,
  seat or revive until they let go (V again). It ends when the two are 2.5 m
  apart, the body is revived or dies, or the one who drags goes down. The
  bleed runs on. Into a safe zone anybody may drag; out of one only the
  body's own party. Rules and numbers (defaults, open to review):
  `docs/MOVES.md` section 6.

#### Death and the bag (Phase 31)

- **Contested death**: everything you CARRY — every bag stack that is not
  worn/equipped — drops as a **bag** (`bag.body`, the crate) where you died.
  **Anyone** can open it and take from it; nobody can put into it. Emptied,
  it is gone; unlooted, it rots after 300 s. Worn gear stays on you and pays
  its 10 % death wear. Credits stay.
- **Safe-zone death**: nothing drops. The line is where you DIE: crawl back
  over the border and give up, and you keep your bag.
- Quitting while downed in contested space drops the bag (no logging out
  of a loss).
- **Quitting in a fight** leaves your body where it is for 10 s, as a lost
  connection does: it can be hit, downed and looted, and you may come back to
  it. In a fight is anybody a creature or a player hurt in the last 10 s, and
  anybody who hurt a player. A fall is no fight. (10 s and 10 s: defaults
  chosen, open to review.)
- **The game says so first.** In a fight, "Quit game", "Return to character
  select" and closing the window open a page that says what stays behind and
  counts down until leaving is free; the player stays or leaves anyway. Who
  is down in contested space is told that leaving is dying there. Closing the
  window a second time closes it. (Default chosen, open to review.)
- **The bank**: a Bank Terminal (`npc.bank`) stands in every safe zone. 60
  stacks, one bank per character (every terminal opens it), never dropped,
  kept through death and restart. Guests' banks last the session.

#### PvP and zones (Phase 31)

- Each zone is `safe` or `contested` (`zones/*.json` `security`). Safe zones
  (the spawn pad, the relay) are a disc of `safe_radius` 40 m arc around the
  zone's origin; everywhere else on the planet — the camp, the outpost, the
  range, the wilderness — is contested.
- **Open space is contested**, whatever planet lies below; a station's deck is
  safe. Nobody is on foot in open space: whoever has no ship there, on signing in or after
  dying, sits in a loaner near Haven's border (#742; default chosen, open to review). Zones are the ground's and do not reach up into it.
- **The border rule**: a player's shot, swing or thrown charge hurts another
  player only when BOTH stand in contested space when it lands. Shooting out
  of, or into, a safe zone does nothing.
- **Friendly fire is on, not penalised**: a party is no protection in
  contested space.
- **Aggressor**: hurting another player — or a guard — flags you for 60 s.
  **Guards** (`npc.guard`, Colony Guard: 400 hp, Bulwark armor, a DMR at
  22 per 0.8 s out to 45 m) stand in each safe zone and shoot aggressors
  who are INSIDE it; they ignore everyone else. Flee the zone and they let
  you go. Guards are humanoids: they go down and die like anyone.
- PvP earns no XP.

#### Factions and standing (#547)

On the Contested Frontier (a planet with a world file), and nowhere else:

- `compact`, `league` and `assembly`. A character has one of them or none, and a
  **standing** of −100 to +100 with each. A guest account's character too.
- **Joining** is free at a recruiter of the faction (`npc.<faction>.recruiter`,
  within 3 m), with a standing of 0 or more there, for who has no faction.
  **Leaving** is at one's own recruiter, costs 30 standing with it, and nobody
  takes one for 24 h. Who leaves at a standing below 5 is therefore hunted by
  its guards and has to win the standing back before joining it again.
- **Rank** follows the standing with one's own faction: Recruit, Trooper from
  25, Veteran from 50, Officer from 75.
- **Standing changes**: +1 with one's own faction for each guard or gunner of
  another, or raider, killed outside the safe zones, at most 20 a UTC day; −5 for
  bringing down one of one's own, a member or an NPC; −10 for executing a member,
  or finishing them where they lie. Hauling (at most 10 a day) and capture add to
  it (docs/FRONTIER-WAR.md).
- **Whose an NPC is** says its archetype: `npc.<faction>.…`, or `npc.raider.…`.
  All others belong to nobody and are as everywhere.
- **Guards attack** members of the other two factions, and who has a standing
  below −25 with theirs, on sight. Everybody else they leave alone until that
  one hurts one of theirs, or a member with a guard within 60 m: then for 60 s.
  **Raiders attack everybody.**
- **In a safe zone**, which are the three capitals, they leave even their
  faction's foes alone. They act there as Colony Guards do: against an
  **aggressor**, and against who hurt a guard or a member, for those 60 s. One of
  their own who only hurt members of another faction is no aggressor to them: that
  is the war. (Default chosen, open to review.) At each service of a capital a
  guard has whoever stands there in sight.
- **Guards of different factions, and raiders, fight each other.** Each looks
  twice a second for the nearest rival it sees within its aggro radius. An NPC
  killed by an NPC is dead at once and pays nobody.
- A guard's round or blade does nothing to a player who is no foe of it, and flies past
  other NPCs who are none. A player's hurts whom it hits.

#### The supply war (#547)

On the Contested Frontier, whose 42 places belong to the factions. The rules in full, with every
number: [FRONTIER-WAR](FRONTIER-WAR.md); the numbers live in `server/data/war.json`.

- **What it is about**: camps and towns make raw freight, towns and capitals turn it into supply,
  and every depot, outpost and crossing uses supply up. A place without supply loses its garrison,
  its loaned vehicles and its use as a place to come back to. Nobody is ever stronger or
  healthier because of supply.
- **Freight** is an item, a case of 25 kg. Whoever is no enemy buys and sells it at a place's
  counter; the price follows how short the place is, so a load to the front pays about three times
  what it costs at home. 10 cases hauled to one's own faction are +1 standing.
- **Convoys**: each faction sends its own trucks, slowly. Near a player such a truck is real: a
  truck with a rover ahead, driven by people who stop and fight. When they are dead the cases are whose
  hands they fall into.
- **Taking a place**: stand within 12 m of its capture point, 60 s to bring the bar down and 60 s
  to take it, faster with two or three. Only next to a place one's faction holds and supplies;
  never a capital. +5 standing and 100 CR for everybody of the winners within 60 m. NPCs alone take only
  crossings and outposts.
- **Dead on the frontier**, a member of a faction may choose any supplied place of it to come back
  at, for up to 10 s longer than usual; without a choice, in the capital of their
  faction. Everybody else comes back at the nearest safe place.
- **Loans**: a supplied place with bays lends a member one vehicle at a time.
- **The faction's store**, at the quartermaster in the capital, sells members what the shipments
  home became, by rank.
- The war goes on while nobody is there, and an empty server never takes a faction's towns,
  depots, camps, or the last way into its capital.

### Loot

- A killed NPC with loot leaves one body at its death position. All successful
  rolls, including bonus rolls, are collected together. Loose items retain their crate.
- Look at the body or loose item within 1.5 m and press Interact (default F).
  The container opens beside your backpack. Choose a stack or Take All.
  Walking past or inspecting the contents grants nothing. The server grants each stack at most once.
- A drop nobody takes despawns after `loot_lifetime` (120 s).
- Loot that will not fit in the inventory is left on the ground rather than
  destroyed.

| Param | Value | Unit |
|---|---|---|
| `loot_pickup_radius` | 2.5 | m, feet to feet (*default, open to review*; 1.5 until 2026-12-25) |
| `loot_lifetime` | 120 | s |

Loot tables live in `server/data/loot.json`: each entry is a list of
`{item, qty, chance}` rolled independently against the server's RNG.

## Open questions (main thread decides)

M1:

- **Coyote time and jump buffering** — omitted from the M1 rules on purpose.
  Both are cheap and both are the difference between "responsive" and "this
  feels bad"; decide after the first feel pass, as a rule-table addendum.
- **Bunny hop (level-triggered jump).** The server rule is
  level-triggered: holding the jump bit re-jumps on every landing. The
  client may debounce the bit before sending, so the *player-facing*
  behaviour depends on a client choice, not the server rule. M1 decision:
  allow the auto-rejump (free vertical mobility, simpler client), or require
  client-side edge-triggering (a hop is one press)? Either is implementable
  from the spec as written.
- Concurrent player target for local dev: assume 10–50.

Phase 2:

- **Weapon numbers are first guesses.** 25 damage / 400 rpm / 30 rounds kills a
  100 hp dummy in four hits and empties a magazine in 4.5 s. Whether that
  *feels* like a rifle is a look-at-it question; the rule table is where it
  moves, and nothing else has to change.
- **Is server-resolved spread the right call?** It is the honest one, but at
  100 ms the client's tracer is drawn along its own `dir` while the server's
  ray went somewhere marginally else. If the mismatch reads as bad hit
  registration, the fix is drawing the tracer from the `shot fired` event
  instead of locally — one client change, no rule change.
- **Chest-sphere collision vs a swept capsule.** Decided lazy (above). The
  trigger to revisit is the first zone that wants a vaultable railing.
- **Does the target range need scoring?** A hit counter and a timer are ~30
  lines of client HUD and make the range a thing you *use* rather than a thing
  you shoot at once. Deferred until the shooting feels right; scoring a bad
  gun is polish on the wrong layer.

M2 → now Phase 4/5 (decided at the old M2 wave 0, 2026-08-22 — see "Vehicles
and crew (M2 spec)"; the decisions stand, the phase number moved):

- **Motion sickness in a hull-fixed cockpit.** Decided: the pilot keeps the
  welded camera (no camera damping, no free-look head — pillar 2, one rig)
  and roll is capped at `angvel_max_roll` 2.0 rad/s against `angvel_max`
  4.0 for yaw/pitch; the free-look head goes to the passengers instead
  (their camera is decoupled from the hull).
- **Crew size per vehicle** — decided: 1 for the ship since #456 (it was 3),
  2 for the rover; the wire
  `seat` field is u16, so a bigger crew later is a rule-table change, not a
  protocol change.
- **Walkable interiors during flight** — decided: seat-locked in M2
  (enormously cheaper; the vision stays parked for M3+).
- **Landing: seamless or a transition?** Pillar 1 wants seamless; a short
  scripted descent is far cheaper and still keeps the crew together. M3
  decision, and it drives whether space and surface are one world or two.
- **Does an empty vehicle persist when its last occupant logs off?** Ties into
  persistence — parking a ship on a planet and finding it later is the
  motivating case.
- Ship customization: parked until the loop is closed.

## Orbital training (#190)

New account characters start alone aboard the
[orbital station](ORBITAL-SESSIONS.md). The motor supplies the four
components for one Pocket Pulser. Use Interact at the fabrication bench,
click CRAFT on the regular recipe card and open the backpack. Choose Equip,
right-click the pistol or drag it to Primary. The compact FIRST STEPS tracker
shows the current objective from arrival through boarding. The locker shows
the objective inside the panel. The journal binding expands the four
certification steps. A diamond points to the next doorway or destination.
Movement,
interaction, backpack and reload follow the saved physical bindings.
The bench uses the existing recipe and
keeps its inputs reserved until completion or cancellation. Death and item
drops are disabled here. Recovery keeps completed objectives. The range
tops up to two practice magazines including the loaded rounds. Hit all
three different targets and complete a reload to qualify. Rejoining restores the last server-accepted deck position and view direction,
even before the first interaction. Qualification or a confirmed skip points
the player toward the dock. Replay is disposable
and leaves live possessions and rewards untouched. At dock 05, Interact shows the destination and starter kit. Enter confirms
boarding and Escape cancels. Deployment lands the character near the safe
relay mast in Colony 01. Keep the chosen suit and one Pocket Pulser, using
the crafted instance or an equivalent for skips when no live Pulser exists.
Equip it if the primary slot is empty. Top up to 24 live cells once. No
training ammo crosses to the planet. Returning characters with a completed
deployment rejoin at the relay without a new grant.

## Inventory V8 and outfit inspection (#189)

The [V8 reference](art-direction/Frontier-Inventory-v8/Approved.md) guides
the locker. B opens carried items and C opens the rotating outfit view.
Both follow the saved bindings. Compact is the default. Density and character
visibility are local preferences. The station shows the four recipe inputs
and the server-confirmed pistol in isolation. In the world, the locker reads
the existing 20-slot inventory and 14 equipment positions. Open a chest and
press the backpack key to see its contents alongside carried items. Crafting
and character stats retain their existing detail panels. The concept's
nested pouches and larger packs need storage rules before they can hold items.

## Station presentation (#191)

[Arrival and certification captions](ORBITAL-SCENES.md) play over normal
movement. Space dismisses a caption or returns from the optional P flight
preview at the dock. The preview pauses local walking and preserves the
camera and character position. Only the confirmed gate action skips
training. Previewing the approach never boards the shuttle.
