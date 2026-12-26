# Vehicles are things in the world

**Contract for [#309](https://github.com/stevenholder/space_adventure/issues/309).
Built so far: V1, the rows in `vehicles.json`; V2, the table, its writes and the
conversion; V3, the server's rules but for locks, with most of what a crossing
needs; V4, the client's side of them; V5, vehicles on the mesh; V6, locks, breaking
in and the alarm: all of it.** [GDD](GDD.md) "Vehicles are things in the world" says what is in the game. After this is
merged it changes only by a pull request that names the affected slices.

**Decided by Steven (2026-12-24):**

- "A ship can't be in the contents of someones bag, it needs to be part of the
  world that a player is in. The player is in the ship. The ship could be stolen
  and flown away by another player."
- This holds for **all vehicles**: ground vehicles, boats and whatever comes
  later, not only ships.
- Whoever takes a vehicle owns it at once. It can be stolen while its owner is
  offline. Vehicles are protected in safe zones.
- **"It should be hard to steal a locked vehicle":** vehicles have locks on their
  doors, there is a toolset to break into them, and a break-in tells the owner
  that a theft is in progress.

Everything marked *default* was chosen to fill in the rest and is open to review.

## The idea

| Today | From now on |
|---|---|
| Owning is having an item in the bag | A vehicle has a record of its own, and the record names its owner |
| One rover and one ship per character | As many as you can keep |
| It appears when its owner signs in and, on the mesh, leaves with them | It stays where it was left, whoever is online |
| Its hold is found through its owner | The hold is part of the vehicle and goes where it goes |
| A crew crosses a border only with the owner aboard | Whoever is at the controls can take it across |

## One set of rules, vehicles as data

No rule below asks what kind of vehicle it is. What differs is a row in
`server/data/vehicles.json`, sent to clients in `defs`:

| Field | Meaning | Rover | Ship |
|---|---|---|---|
| `id` | names the vehicle everywhere; the ids of today's items stay | `vehicle.rover` | `ship.v1` |
| `name`, `desc`, `asset` | what the player sees | | |
| `moves` | which simulation steps it: `ground`, `air`, later `water` | `ground` | `air` |
| `seats` | position and eye of each; the first has the controls | 2 | 1 |
| `exit` | where one gets out | as today | as today |
| `hull`, `hitbox`, `health` | what it collides with and can take. `hull.box` (`center`, `half`) is what people and other vehicles meet, `hull.spheres` (`at`, `r`) what it is itself pushed out of things by | as today | as today |
| `crew`, a seat's `yaw`, `hull.rooms` | how many of the first seats an NPC crew has; degrees from ahead that one sits; boxes that replace `hull.box`, for one that can be walked into ([SHUTTLE](SHUTTLE.md)) | none | none |
| `cargo` | kg the hold takes, 0 for none | 400 | 400 |
| `lock` | seconds it takes to break into, 0 for no lock | 45 | 90 |
| `clear` | free metres around it where it is put down | 8 | 10 |
| `drive` | how a ground vehicle drives where it is not as the rover does: `vmax`, `accel`, `brake`, `steer` (GDD "Ground drive model") | none | none |

The freight truck, `vehicle.truck.neutral` (#542): two seats, 2,500 kg, health 500, lock 60, clear 12,
8.0 x 2.8 x 3.2 m, and a `drive` of its own. The cases of freight in its hold stand on its open bed, one
for one up to 96, for everybody to see (event `load`, [PROTOCOL](PROTOCOL.md) "Vehicles"). A model shows
them if it has a node `load`: the middle of its bed's front edge, on the floor, with 2.46 m across and
2.44 m back free. The others have none yet.

- A new vehicle that moves like an existing one is **a row and a model**. A new
  way of moving is a step in both simulations with a conformance test, as the
  rover's and the ship's have. The rest of this document applies to it unchanged.
- A ground vehicle's model may have wheels that turn: mesh nodes `wheel.fl`,
  `wheel.fr`, `wheel.rl`, `wheel.rr`, and `wheel.ml`, `wheel.mr` between them on
  one with six (front, middle and rear, left and right as the
  driver sees it), each with its origin at the hub and its axle along X. The
  client rolls them all and steers the front pair from how the vehicle moved
  (`WheelMotion.cs`). It is drawing only: nothing is sent, and a model without
  the nodes is drawn as it is.
- A ground vehicle's model may have a driver's cockpit: an empty node `cockpit`
  at the driver's eye. The client hangs `vehicle.cockpit.v1` on it, one model for
  every seat (`art/tools/bpy/cockpit.py`): a steering wheel that turns 1.8 times
  the front wheels (45 degrees at full lock) with the driver's hands on its rim,
  and a display with speed, gear, heading, the compass's one target, hull and
  grade. The accent colour is the make's. The display is on for whoever sits in
  the vehicle, driver or passenger, and the HUD's own speed line goes; anybody
  else's is dark. It is drawing only (`Cockpit.cs`, `DashRules.cs`), and a model
  without the node is drawn as it is. `art/tools/cockpit_fit.py` cuts the
  modelled wheel out of a body and adds the node.
- The line that says what F does in a seat fades after five seconds. It comes
  back when that changes, as when the driver leaves and the controls are free.
- A ground vehicle drives on decks, ramps and kerbs as on the ground (#542): GDD
  "Wheels on decks, ramps and kerbs". It stands by its middle, so a floor has to be
  under that. A roadway should be clear by the width and height of the hull box, and
  a ramp needs no lip at its foot or its top.
- `water` is reserved. There is no water to float on, and boats are not part of
  #309.
- The driving and flying numbers of the rover and the ship do not change. Their
  conformance tests must give the same results before and after. The rover's
  seats and collision shape follow its second model, `vehicle.rover.v2`.
- *At rest* means: standing on ground, on a deck or on another vehicle, or, for a boat, floating
  without way. An empty vehicle runs its step with no input, as today, until it
  is at rest. At rest with nobody at the controls, players and creatures do not
  push it (#404); another vehicle still does.

## Rules

### Getting one

- A `dock` still makes vehicles, with the same recipes. The recipe's output is
  `{"vehicle": "ship.v1", "qty": 1}`. The vehicle stands in front of **the dock it was made
  at**, whoever owns the dock, and belongs to the maker.
- *Default:* making one is refused with `too_many` for somebody who owns five.
  Vehicles taken from others do not count against anybody at the moment they are
  taken.
- If the space in front of the dock is taken, it stands on the nearest clear
  ground (GDD "Ownership", the full row). Two are never put into one another.
- The vehicle and what was paid for it are saved in one transaction.
- `ship.v1` and `vehicle.rover` stop being items. They cannot be carried, sold,
  dropped, banked or put in a chest.

### Who may do what

"Yours" is a vehicle whose owner you are, or whose owner is in your
party. Safe and contested are the zones of GDD "PvP and zones", at the vehicle's
position; open space is contested, a station's deck is safe.

| | Yours | Somebody else's, safe zone | Somebody else's, contested | Nobody's |
|---|---|---|---|---|
| Take the controls | yes | no, `locked` | **yes, and it is now yours** | yes, and it is now yours, unless it is public |
| Take another seat | yes | yes | yes | yes |
| Open the hold | yes | no, `not_yours` | yes | yes |
| **When it is locked**: any of these, from outside | yes | no, `locked` | no, `locked`: break in first | |

- **Taking the controls is stealing.** From that moment the record names the new
  owner, and the old one is told. A lock has to be broken before that; see below.
- A party member at the controls does not become the owner.
- **Nobody is taken by force.** A seat somebody sits in is taken. To steal an
  occupied vehicle, its pilot has to get out, go down, or sign out.
- **It stays stealable while its owner is offline.** A safe zone is where you
  park what you want to keep, and a lock buys time anywhere else.
- **Nobody is trapped.** A lock never holds anybody in: one can always get out.
  Whoever sits in a vehicle may change to another free seat. If it is not at rest and nobody is at the controls, that includes the
  controls, whoever owns it and wherever it is. Taking them this way in a safe
  zone does not change the owner.
- **Public** vehicles, the rover at the spawn and the loaner below, are nobody's
  and stay so. The rover's hold is shared, as today.
- A machine that is linked to a hold (GDD "The machines") is linked to that vehicle by
  id. It waits while the vehicle is away or belongs to somebody whose hold the
  machine's owner may not open.
- The prompt says "steal" instead of "board" where taking the controls would be
  that, so nobody does it by mistake.

### Locks and breaking in

The numbers here are *defaults*.

- Every vehicle with a `lock` is made **locked**. Its owner and their party come and
  go as if it were not. The owner can lock and unlock it from the seat or from
  within reach (`board`'s 8 m).
- What is nobody's is never locked, whatever its record says: nobody has the key. A new
  owner starts with a vehicle that locks itself.
- **It locks itself** when the last person gets out, signs out or goes down in it,
  unless the owner switched that off for this vehicle. So forgetting is not what
  gets a ship stolen.
- **Breaking in** needs a **breach kit** (`tool.breach`), made at a workbench with
  Engineering 10. It works within 3 m of the vehicle's hull, in contested space only. One
  person at a time, for the seconds of `lock`: 45 for a rover, 90 for a ship.
  Engineering makes it faster, by at most a third.
- It is a channel like the others. Moving 0.5 m, a hit, going down, or the vehicle
  moving 0.5 m ends it, and **the time is lost**. So does its owner opening the lock. An attempt wears the kit by a
  quarter, whether it works or not, so a kit is good for four. A kit cannot be
  repaired.
- **The alarm goes off when it begins**, not when it is over:
  - The vehicle flashes and howls. Everybody within 120 m hears it, and it goes on
    for 20 s after the attempt ends.
  - Its owner and their online party are told, wherever they are: which vehicle,
    where, and that somebody is breaking in. Not who. It is marked on their map and
    compass while it lasts, and for 2 minutes after.
  - An owner who is offline reads it when they next sign in, with what came of it and
    how long ago it was. The party reads it only within 2 minutes.
- **When it works**, the vehicle is unlocked and still the owner's. The thief has
  to take the controls to make it theirs. Until then anybody can, the owner
  included. Afterwards the lock is the thief's to use.
- Breaking in where somebody sits inside is allowed. They can fly off with it, and
  that ends the attempt.
- Public vehicles have no lock. In a safe zone breaking in is refused with
  `safe_zone`.

Kept simple on purpose, and easy to add later because `lock` is a number in the
data: better locks as a part to fit, better kits, a tracker, remote unlocking.

### Signing out

- The vehicle stays, with everybody else in it. The one who left is saved with the
  vehicle's id and their seat.
- **Signing in again**, they sit in that vehicle if it is still in the same place
  and has a free seat: their own, or the next free one that is not the controls. The
  controls only where taking them makes nobody lose the vehicle.
  Otherwise they are on foot at the place's port or the spawn pad, and in open space in
  a loaner near Haven's border.
- **Left empty in open space**, nobody can reach it: there is no walking out
  there. After 10 s it is saved as `away` and no longer simulated or shown. When
  somebody who was saved in it signs in, it is back where it was, with them in it.
- *Default:* after 24 h `away`, it is towed: stored at Haven Station.

### Left lying about

- *Default:* a vehicle that nobody has sat in or opened for **7 days** is towed.
- **Towed** means it has no position for now: it is stored at a port, its hold
  untouched, and its owner brings it out there at a kiosk ([HANGARS](HANGARS.md)). In a
  place without a main port it stands at its owner's dock, or at the port if they have
  none, the next time the owner signs in there, as everywhere before #518.
- A towed vehicle that belongs to nobody is removed with what is in it.
- When a character is deleted, their vehicles become nobody's.

### Without a vehicle

- On a planet there is the public rover, and one can walk.
- *Default:* **the station always has a loaner** on one of its pads: a public ship
  without a hold, so nobody is stranded. If it leaves the pad, another stands
  there a minute later. A loaner that is empty and not on its pad for a minute is
  removed, and so is a second empty one on a pad. It never becomes anybody's and is not saved. This replaces the ship
  that is put there today for whoever has none.

### Destroyed

Vehicles cannot be damaged, as today. The record has `health` for when they can.
One rule is fixed now: destroying a vehicle removes its record and drops its hold
in **one** transaction.

## The record

```sql
CREATE TABLE vehicle (
  id          TEXT PRIMARY KEY,           -- random and public
  def         TEXT NOT NULL,              -- vehicles.json
  owner       TEXT,                       -- character_id, never the token; NULL: nobody's
  owner_name  TEXT NOT NULL DEFAULT '',
  planet      TEXT NOT NULL,              -- the place, as for structure
  instance    INTEGER NOT NULL DEFAULT 0,
  state       TEXT NOT NULL,              -- 'world', 'away' or 'towed'
  x DOUBLE PRECISION, y DOUBLE PRECISION, z DOUBLE PRECISION,      -- NULL when towed
  port        TEXT,                       -- where it is stored when towed; NULL: the main port ([HANGARS](HANGARS.md))
  qx DOUBLE PRECISION, qy DOUBLE PRECISION, qz DOUBLE PRECISION, qw DOUBLE PRECISION,
  health      INTEGER NOT NULL,
  locked      INTEGER NOT NULL DEFAULT 1,
  autolock    INTEGER NOT NULL DEFAULT 1,
  stacks      TEXT NOT NULL DEFAULT '[]', -- the hold
  rev         BIGINT NOT NULL DEFAULT 0,  -- of the last write
  arrival_id  TEXT,                       -- committed transfer not yet saved by its new host
  made_ms     BIGINT NOT NULL,
  used_ms     BIGINT NOT NULL             -- last sat in or opened
);
CREATE INDEX vehicle_place ON vehicle (planet, instance);
CREATE INDEX vehicle_owner ON vehicle (owner);
```

- Every write names the place and raises `rev`:
  `UPDATE vehicle … WHERE id = $id AND planet = $place AND instance = $inst AND rev < $rev`.
  Zero rows is an error. So a write that arrives late, after the vehicle has
  moved on or changed again, does nothing.
- An `UPDATE` never inserts. Only making a vehicle and the conversion below do.
- **Saved** when it is made, when its owner or its lock changes, with every move
  of items into or out of its hold, when somebody gets in or out, every 30 s while somebody is
  in it, and at shutdown. A crash can put it back by at most 30 s of driving, and
  never loses or doubles an item.
- An item moved between bag and hold is one transaction over the player and the
  vehicle (as `SaveMove` today).
- `player.safe_place` gets `"vehicle": id, "seat": n` for who left sitting in one.
- A guest without a token has vehicles for the session, in memory only. When they
  go, those are nobody's, and removed like a loaner.
- `SA_START` keeps its form: `ship.v1=1` gives a new character that vehicle,
  `towed` with the port `-`, so it stands at the port when they join.

### What players have today

The first start of the new version converts, in one transaction with its own
marker, so that it happens once:

- Every `ship.v1` and `vehicle.rover` item becomes a `towed` vehicle, wherever it
  is saved: in a bag, a bank, a chest or another hold, in a **machine** (`in`,
  `out` and `held` of `structure.machine`). It
  belongs to the character whose bag, bank, hold or building that is, and
  is where that character is.
- The contents of `cargo:<owner>:<item>` go into one vehicle of that kind of that
  owner. If there is none, one is made for them, so nothing is lost. The row is
  deleted. A machine's `link_in` or `link_out` that named the row names the vehicle
  afterwards.
- A database with a crossing not yet finished (any `player.arrival_id`) is not
  converted: the start is refused until the version before has finished it.
- Counted over all of these places, before and after: vehicles, and every item
  uid and quantity. A difference stops the start and changes nothing. So does a
  vehicle that is still an item anywhere at the end, as in a grant of `mesh_inbox`,
  which carries only experience today.
- What belonged to a character that is no more becomes nobody's, with what is in
  the hold.

**There is no way back** to a build from before it: that build would find no
ships. A release needs a backup, and a rehearsal on a copy of the production
database. If Haven's launch and its wipe come first, there is nothing to convert.

## Wire

Additions only; the protocol version stays.

| What | Change |
|---|---|
| `defs` | a list `vehicles` with the rows above |
| `spawn` of a ship or ground vehicle | unchanged in form: `id NUL owner name`; the first part is the id in `vehicles`. Sent again (`despawn`, `spawn`, same entity id) when the owner changes |
| `board` | also from a seat of the same vehicle: change to that seat |
| `seat_result` | `4`: a locked door, from outside, for every free seat; or somebody else's controls in a safe zone |
| cmd `0x0024` `vehicle_lock` | `{"vehicle", "locked", "auto"}`, each of the two only if it changes; `{"locked","auto"}`. Refused: `out_of_range`, `not_yours`, `no_lock` |
| cmd `0x0025` `vehicle_breach` | `{"vehicle","uid"}`, the kit; `{"seconds","inventory"}`, the bag with the kit's wear. Refused in order: `out_of_range`, `safe_zone`, `not_locked`, `yours`, `busy`, `in_progress` (somebody else is at it), `not_owned`, `no_tool`, `broken` (a worn-out kit). `gather_cancel` ends it. The end is `channel_end` (`0x0016`), kind `breach`, `reason` `done`, `moved`, `hit`, `downed`, `died`, `cancel`, `gone` (the vehicle moved or left) or `unlocked` (by its owner, or it has a new one) |
| event `0x001A` `vehicle_alarm` | JSON `{"state","def","entity"}`, broadcast in the place: `on` and `off`. To the owner and their party, wherever they are, an event of their own with also `id`, `place`, `pos`, `owner` (the name) and, read later, `ago` in s; its states are `on`, `opened` and `failed`. Whoever arrives during the noise gets `on` |
| `chest_put`, `chest_take` on a vehicle | who may is the table above; a locked hold is refused `locked` |
| `craft` with a vehicle as output | refusal `too_many`; `craft_end` names the vehicle and `qty` 1, and nothing enters the bag |
| event `0x0018` `vehicles` | to its owner only, on joining and on every change: `[{"id","def","entity","place","state","pos","locked","auto"}]`; `entity` only if it is in the world the player is in, `pos` the last saved position |
| event `0x0019` `vehicle_taken` | to the old owner, now or when they next sign in: `{"id","def","by"}` |

- Entity types stay `0x0002` for what moves in the `air` and `0x0005` for the
  `ground`. `water` gets a number of its own when there is one.
- Whether a vehicle is locked is told to those it opens for. Others find out by
  trying.
- The client marks its vehicles from the event, not by comparing names. Names are
  not unique.
- A public vehicle's spawn row says so in a third part, `shared` or `loaner`: else
  one could not tell it from a vehicle without an owner, which becomes yours.
- `refused` with the reason `owner` is no longer sent. Clients keep its text.

## On the mesh

**A vehicle belongs to the host of its place**, like a building, and not to its
owner's. This changes five frozen parts of [SERVER-MESH](SERVER-MESH.md):

| Part | Was | Is |
|---|---|---|
| "Who owns what" | ship, other vehicles and holds: the character's host | the place's host, in the world or `away` |
| "The fence" | locks end with structure rows | vehicle rows by `id` come after them |
| "A crossing" | the members' rows move | the vehicle's row moves in the **same commit** |
| "Retiring" | a transfer may go when no player row names it | when no player **and no vehicle** row names it. `DB.Sweep` checks both |
| "Snapshot, version 1" | owner and holds within the crew's part | version 2: the vehicle's id, def, owner, hold and `rev` stand beside the crew |

- A host loads the vehicles of its places at start, and no `cargo:` rows. Its
  owner may be on another host or offline.
- **Writes** use statements 1, 2 and 4 of the fence. With a bag involved,
  statement 3 as well. Whoever reaches a vehicle is on its host, so both sides
  of such a move always are.
- **Reserving** writes the vehicle's id into the transfer. Everyone seated comes
  along. At least one of them has the controls; who owns it does not matter.
- **Committing** also locks the vehicle's row, and checks that it is still in the
  source's place, in state `world`, with a `rev` below the snapshot's (the source
  takes the next number when it freezes, so a save still under way does no harm).
  Then its row takes the new place, position, hold, that `rev` and `arrival_id`. If any
  member or the vehicle fails its check, nothing moves.
- **The first save** after arriving clears `arrival_id` of the vehicle and of
  everyone aboard together. Recovery rebuilds the vehicle from the snapshot, also
  when all its members were deleted meanwhile.
- A loaner has no row. The snapshot says so, and the commit has nothing to lock.
- `contract` goes up by one, so hosts that do not agree on this exchange nobody.
  (By two in the end: 2 with V3, 3 with V5.)
- An owner change is a write of the place's host. The old owner may be elsewhere:
  `vehicle_taken` goes through `mesh_inbox` (on a single host too, for who is
  offline), and so does `vehicle_alarm` to an owner
  who is in another place or offline. It arrives within 2 s: the inbox is read once
  a second, no longer only with the check every 5 s.
- A break-in under way does not survive its host. The vehicle is found locked.
- A host compares its vehicles with the database every 5 s, when a write of one is
  refused, and when somebody signs in who was saved in one it does not know. One
  that is elsewhere by the database leaves the world, and whoever sat in it is put
  down where one arrives; one that is here comes back. A failover that undoes a
  crossing needs this. So does one that arrived, was never saved, and has nobody
  left who came with it: it stands as its row says.
- **Elsewhere:** with the inbox, once a second, a host reads which vehicles its
  players have in other places. The event `vehicles` lists those too, without
  `entity`, and they count toward the five. The first list after joining or
  arriving waits for that reading, so it never leaves one out.
- **A deleted owner:** the delete runs on whichever host has the site. With the
  same 5 s check a host asks which owners of its vehicles are left, and gives the
  rest to nobody. A save under way can bring a deleted name back for that long.
- **A new character's vehicles** (`SA_START`) may be written by another host than
  the place's, as new rows, `towed`. The place's host reads them when their owner
  signs in.
- The sweep that takes vehicles out of the world 10 s after their owner goes away.

**Must hold after every test**, besides what the audit checks today: every vehicle
has one row in one place; no item uid is both in a hold and anywhere else; every
`arrival_id` of a vehicle has its committed transfer.

New faults, for `test/mesh-faults.mjs`: the source dies after the commit with an
empty-handed thief at the controls and the owner on the other host; the
destination dies before the first save; the same, and everybody aboard is deleted
before it recovers, more than an hour later; a failover undoes the commit.

## Slices

One issue and one pull request each. All six are in. The first release that has them
converts the ships and rovers players own ("What players have today"): rehearse it on a
copy of production first, with a backup.

| # | What | Needs |
|---|---|---|
| V1 | `vehicles.json`, both simulations read it, no change to play | |
| V2 | the table, its writes, the conversion with its counts | |
| V3 | the server's rules on one host, and the harness (`t24` `t26` `t44` `t45` and a new one for stealing) | V1, V2 |
| V4 | the client: seats, the hold, markers, the dock, the two events | V3 |
| V5 | the mesh: crossing, recovery, faults, the audit | V3 |
| V6 | locks: the kit and its recipe, breaking in, the alarm, on server, client and harness | V3, V4 |

## Acceptance

| # | Criterion |
|---|---|
| C261 | A vehicle left in the world is at the same spot with the same hold after its owner signs out, and after a restart |
| C262 | In contested space another player takes the controls, is the owner at once, drives off with the hold, and the old owner is told, online or later |
| C263 | In a safe zone the same is refused with `locked`, for the hold with `not_yours` (`locked` while it is locked); the owner and their party are not refused |
| C264 | A passenger whose pilot is gone takes the controls in mid-flight and lands |
| C265 | A pilot who signs out alone in open space and comes back sits in the same ship at the same spot |
| C266 | A thief crosses a border with a stolen ship while its owner is on the other host; one row, one hold, nothing doubled, also with each of the new faults |
| C267 | Nobody at the station is ever without a way home |
| C268 | A database with today's ships, rovers and full holds converts with every uid and quantity kept, vehicles in machines included, and links still working; a second start changes nothing; on SQLite and Postgres |
| C269 | C261 to C265 pass for the rover and the ship with the same test, by changing only the id |
| C270 | A locked vehicle in contested space lets nobody but its owner and their party in; with a kit it opens after its full time and not before, and in a safe zone not at all |
| C271 | The owner is told within 2 s of the start of a break-in, on foot, in another place, and at their next sign-in if they were offline; whoever stands within 120 m hears it |
| C272 | Moving, being hit or the vehicle driving off ends a break-in with the time lost and the kit worn |

## Not in this

Boats and water, damage and wrecks, keys to hand out, better locks and
kits, bounties on thieves, selling or giving a
vehicle away, vehicles inside vehicles, towing by players, insurance, paint.
