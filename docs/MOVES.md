# Moves, shown actions and dragging

Contract for #496. Decided by the owner on 2026-12-25: other players see everything a player does,
reload first; a weapon swap takes time and blocks fire; crouch, slide, roll, climb and emotes; a
downed player crawls, an incapacitated one cannot and is dragged by others. **The numbers are
defaults, open to review.** A pull request that finds a number wrong changes it here and in both sims.

Order of work: 1 shown actions, 2 swap, 3 clips, 4 crouch, slide and roll, 5 climb, 6 incapacitated
and dragging, 7 emotes. Each is its own pull request. 3 adds clips only, nothing else touches the
body files while it is open.

## 1. Shown actions

Event `0x001C` `act`, broadcast, `entity_id` the one who does it:

`u8 kind | u16 ticks | bytes detail` (UTF-8 to the end). `ticks` is how long it takes at 20 Hz, 0 when
the motion has its own length.

| `kind` | Sent when | `ticks` | `detail` |
|---|---|---|---|
| 0 stop | a kind 4 ends, done or broken | 0 | empty |
| 1 reload | a `reload` is accepted | the weapon's reload | empty |
| 2 throw | a charge leaves the hand | 0 | item id |
| 3 use | a `use` that is not a throw is accepted | 0 | item id |
| 4 work | a channel starts: gather, craft, pick up a structure, breach | the channel | `gather` (by hand), `gather:<item id>` (with that tool), `craft` (by hand), `craft:station`, `pick_up`, `breach` |
| 5 reach | loot, a chest, a delivery or a placement is accepted | 0 | empty |
| 6 emote | an `emote` is accepted | 0 | emote id |

- Nothing is sent for a refused command. The doer gets it too; its own view already shows the action
  and ignores it, except an emote.
- Someone who joins in the middle of one does not see it. It is visual only.
- An unknown kind is ignored, so a later one needs no new client.
- Reviving and executing need no `act`: the `downed` event names the `actor`, who kneels.
- A swap needs none either: `equipped` starts it.
- NPC rows send a real `pitch_q`: toward the target while it has one, else 0.

The reload of others is the first-person one (`ReloadPath`): the gun turns, the left hand goes to the
magazine. The free clip packs have a reload for the pistol only.

## 2. Weapon swap

| Param | Value | Unit |
|---|---|---|
| `swap_down` | 0.2 | s: the old weapon goes down |
| `swap_up` | 0.3 | s: the new one comes up |

- A `wield`, or an `equip` that changes what is in the hand, starts it on the server: a `fire` in the
  next `swap_down + swap_up` (10 ticks, 2 ticks tolerance for a late packet) is dropped, as in a reload.
- It ends aiming down sights. A running reload is not shortened by swapping away and back.
- Everybody draws it, from `equipped`: the old weapon until `swap_down` has passed, then the new one.
- Empty hands need no time down.

## 3. Clips

On the four player bodies (`art/tools/bpy/moves.py`, from the Universal Animation Library but for
dragging). No clip travels; the server moves the body. A one-shot holds its last frame.

| Clip | Plays | Length | What it is |
|---|---|---|---|
| `crouch_idle` | loop | 2.93 s | |
| `crouch_walk` | loop | 0.72 to 0.80 s | its feet keep pace with 2.0 m/s; play it at speed / 2.0 |
| the two with `_armed`, `_armed_pistol`, `_armed_melee`, `_armed_melee2h` | loop | the same | the chest of that body's own `idle_armed…`, so the gun points where it does standing |
| `slide` | loop | 2.0 s | on one hip, a leg ahead |
| `roll` | once | 0.7 s | over the head, back on its feet |
| `climb` | once | 0.7 s | for a 1 m ledge, over a body the server lifts in the first 8 of 14 ticks and moves 0.6 m forward in the last 6 |
| `act_throw` | once | 0.9 s | right hand, lets go at about 0.2 s |
| `act_use` | once | 1.2 s | left hand to the right shoulder, presses at 0.6 s |
| `act_reach` | once | 0.8 s | left hand ahead |
| `work_kneel` | loop | 2.6 s | on one knee, both hands at work: craft, revive, breach |
| `work_swing` | loop | 0.97 s | right hand, a tool: gather |
| `incap` | loop | 3.6 s | on the back, breathing |
| `dragged` | loop | 1.2 s | on the back, shoulders held, legs trailing |
| `drag_idle` | loop | 2.5 s | bent over the one it holds |
| `drag` | loop | 0.83 to 0.86 s | the same, stepping BACKWARD at 1.6 m/s: play it forward, not reversed |
| `emote_dance`, `emote_fold_arms`, `emote_talk`, `emote_phone` | loop | 1.0, 2.5, 2.93, 2.93 s | |
| `emote_yes`, `emote_no` | once | 2.5 s | thumb up, a shake of the head |

- The three `act_` clips stand still from the pelvis down: lay `spine_01` and above over the gait.
- `incap` and `dragged` lie with the head BEHIND the way the body faces. The held shoulders are in the
  hands of `drag` when the held body stands `drag_hold` (1.0 m) in front of the one who drags and faces
  the same way as they do.
- Top of the head: crouched 1.18 to 1.27 m, crouched with a gun 1.26 to 1.37 m.

## 4. Crouch, slide, roll

`input.action_mask`, on foot: `0x0040` crouch, a level; `0x0080` roll, set in ONE input for each press.
Keys: crouch Ctrl (hold), roll C, both rebindable.

| Param | Value | Unit |
|---|---|---|
| `crouch_speed` | 2.0 | m/s; 1.5 while aiming |
| `crouch_spread` | 0.8 | × the cone, while crouched, on the ground and not moving |
| `slide_from` | 6.0 | m/s over the ground, with sprint held, for crouch to start a slide |
| `slide_ticks` | 18 | 0.9 s |
| `slide_speed` | 8.0 → 3.0 | m/s, linear |
| `roll_ticks` | 14 | 0.7 s |
| `roll_speed` | 6.5 | m/s, about 4.5 m in all |
| `move_wait` | 20 | ticks after a slide or roll before the next |

| Body | Hit height | Eye |
|---|---|---|
| standing | 1.8 | 1.7 |
| crouched | 1.3 | 1.1 |
| sliding, rolling | 1.0 | 0.8 |

(Standing is whatever the player's def and `eye_height` say; the table shows it for comparison. The hit
height is the end of the capsule's axis, as for every body: its round top reaches `hitbox_radius`, 0.35 m, higher.)

`State` carries `move` (0 none, 1 crouch, 2 slide, 3 roll, 4 climb), `move_ticks` left, `move_wait`
left and `move_to` (slide and roll: the unit direction; climb: where the feet go). In `Step`, after the
mode is known:

1. `move_wait` counts down when no move runs.
2. Pinned, downed or dragging: no move, `move_ticks` 0; a slide or roll that this ends starts `move_wait` too.
3. A running slide or roll keeps its direction, turned into the tangent plane, and sets the velocity
   over the ground; wish and aim are ignored. It ends at 0 ticks, when it leaves the ground, or when
   something stopped it (less than 1.5 m/s left after the colliders). A jump ends a slide and jumps; a
   roll ignores it.
   Then `move_wait` starts.
4. On the ground, `move_wait` 0 and not over weight: roll bit → roll, along the wish or else the facing.
   Crouch and sprint bits at `slide_from` or more → slide, along the velocity, unless the same input aims
   (aim wins over sprint) or jumps. With the roll bit too, it rolls.
5. Else crouch bit → crouched (no sprint; a jump stands up), or standing. In the air nobody begins to
   crouch; a crouched body that a bump lifts off the ground stays crouched. Over weight, `crouch_speed` is
   × 0.75 like the walk.

- The collision shape does not change: it is the chest sphere, which already fits where a crouched body
  does. So nobody can be stuck under something, unable to stand.
- The server records hit height and eye with each position in the history, so a shot is judged against
  the body as the shooter saw it. A shooter's own shot, what an NPC can see of a player and
  where it aims, and the server's look check of an interaction use the eye.
- Firing and swinging: crouched and sliding yes, rolling and climbing no. No dodge immunity. Sprinting XP
  counts only while no move runs.
- Flags of a player row (type `0x0001`, not downed), bits `0x10`, `0x40` and `0x80` together:
  `0x40` crouched, `0x80` rolling, `0xC0` sliding, `0x10` climbing, `0x50` dragging someone.
  On other entities these bits mean what they did.
- The own client keeps the four values with each input it sent, as it does ω for a ship. On a snapshot
  it takes those of the acknowledged input if the row's flags say the same move, else the row's move
  with 0 ticks left.
  A server tick that found no input repeats the last one, and the row does not say how many ticks a move
  has left: the client's count is then one off until that slide or roll ends, 1.5 cm a tick (`t6` allows for it).
- Seats, orbital training and the station deck's own simulation have none of these moves.
- An open panel starts no crouch and no roll (Ctrl picks rows in the bags); one that was held stays.
- Drawn: a body with the clips crouches, slides and rolls; a slide or roll is turned to where it travels.
  Without them it keeps its gait.
- The own view: the eye goes to its height in about 0.12 s, a roll lowers the gun and does not turn the camera.

## 5. Climb

Jump with a ledge in front climbs it instead.

| Param | Value | Unit |
|---|---|---|
| `climb_min`, `climb_max` | 0.5, 1.3 | m, the ledge over the feet |
| `climb_reach` | 0.6 | m ahead, along the facing |
| `climb_ticks` | 14 | 0.7 s: up in the first 8, forward in the last 6 |

- Only from the ground. The ledge is the highest box or tread top over the point `climb_reach` ahead
  that lies in the range and is no steeper than `max_slope`; a box's top is the face that looks up most.
  The chest sphere must be free above the body on the way up, halfway across and over the ledge.
  A sphere (a rock, a body) has no ledge.
- The bit is a level, as for a jump: held while walking up to a ledge, it climbs on the first tick that
  has one in reach. Whatever else the input asks for, a climb goes before crouching and jumping, a roll
  and a slide before a climb. Over weight one climbs too, at the same pace; pinned, downed, dragging or
  dragged, nobody does, and a climb that has begun ends.
- While it runs the body goes to `move_to`, without velocity, gravity or colliders, and then stands.
  No `move_wait` follows it. Its hit height and eye are the standing ones, over feet that rise.
- What stands is judged at the start: a vehicle that drives off leaves the body to finish in the air and fall.
- No fire and no swing while it runs, and the drawn gun is lowered.
- A box carries feet on its top as a tread does, for a body that lands on it or walks on it within
  `ground_snap`: placed benches and chests, props, vehicles and walls alike, if the top is no steeper
  than `max_slope` and not under the ground. A sloped one adds what it rises in a tick, so a ramp is
  walked up and down. Before this, a body on a crate sank 0.55 m into it.
- So a floor's box ends at the drawn floor. The shuttles' floor and ramp were 0.55 m higher to make up for
  the sinking; their boxes in `vehicles.json` moved down with this change.

## 6. Incapacitated, grab and drag

Downed has two stages, both from the bleed that is left:

| Stage | Bleed left | Can |
|---|---|---|
| downed | more than 20 s (`incap_bleed`) | crawl at 0.8 m/s |
| incapacitated | 20 s or less | look and talk, not move |

A crawler who gets there rolls onto the back with the head where it was (the server turns `facing` round
once); from then on looking about does not turn the body.

So a heavy wound (a bleed of 15 to 20 s) is incapacitated at once, a light one crawls for 40 s, and a
hit on a crawling body (0.6 s of bleed per point) brings it closer. Revive, execute, `give_up` and what
a downed player may send are the same in both. Its load in both sims is `pinned`.

| Param | Value | Unit |
|---|---|---|
| `grab_reach` | 2.0 | m, as a revive |
| `drag_hold` | 1.0 | m: the body follows at this distance |
| `drag_speed` | 1.6 | m/s, the one who drags |
| `drag_break` | 2.5 | m: the hold is lost |

- Cmd `0x0027` `grab` `{"target": <entity_id>}` → `{"target"}`; `0x0028` `let_go` `{}` → `{}`.
  Refused, in this order: `downed`, `dead`, `busy` (seated, or in a channel, or dragging), `self`,
  status 5, `not_downed`, `wrong_target` (an NPC), `out_of_range`, `taken` (somebody has it).
- Anyone may grab a downed player in either stage, friend or not. Held, it does not crawl.
- **Out of a safe zone only by the own party:** a stranger's hold ends when the body would leave the
  safe zone. Into one, anybody may drag. (Death inside drops no bag; dragging somebody out to drop it
  would be a trick.)
- The one who drags walks at `drag_speed` with no sprint, jump, aim or move (`load` 4 in both sims), and
  `fire`, swings, `reload`, `use`, `wield`, `gather`, `craft`, `place`, a seat and a revive are refused
  `dragging` or ignored. Hands full: let go first.
- The server moves the held body after the players: more than `drag_hold` away, it is pulled along the
  ground toward the one who drags, through the same colliders and terrain as any body, and it does not
  collide with them. The bleed runs on.
- It ends by `let_go`, when either dies, the one who drags goes down, the body is revived, the two are
  `drag_break` apart, or either leaves the place.
- Flags of a downed player row: `0x10` incapacitated, `0x40` held. Its own client predicts either as
  `pinned` and takes the rest from its rows.
- Others see the one who drags turned to the body, wherever they look, and stepping the way they walk.
- Event `0x001D` `drag`, broadcast, `entity_id` who drags, `data` `u32 target`, 0 when it ends. A joiner
  gets one for each hold.
- Key: grab / let go V, rebindable, with a prompt on the body beside the revive's.

## 7. Emotes

Cmd `0x0029` `emote` `{"id"}` → `{}` and an `act` of kind 6. Ids: `dance`, `yes`, `no`, `fold_arms`,
`talk`, `phone`. `unknown` for another; refused while downed, dead, seated, dragging or in a channel.
The server keeps no state. A client ends an emote when the body moves, does anything else or is hit;
`yes` and `no` play once. Key: H opens the list. The own body is seen from outside while it plays.

## Not in this

- **A shield**: the clips exist. An item that blocks is its own design.
- **Swimming** is in `docs/FRONTIER.md` "Water". It is no `move` and not in the rows: a client sees from where a
  body is drawn that it swims, and draws it lying at the surface with the arms of `crawl`, or upright with
  `fall` while it treads, its hands empty. `climb` is the one move a swimmer has.
- **Climbing from a jump, ladders, prone, leaning.**
