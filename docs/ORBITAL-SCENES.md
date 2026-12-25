# Orbital training scenes · #191

The relay crew needs a colonist on the surface. The station has no named
operator. Every line is captioned. No voice track is required, and no sound carries information a caption or prompt lacks (#326).

## Shot list

| Time from trigger | Picture and control | Caption |
|---|---|---|
| Arrival 0–4 s | First-person view from the lounge at (8, 18), facing the sunrise through the windows. Movement and mouse look work immediately. | Welcome, colonist. The relay crew needs you down there. |
| Arrival 4–8 s | Stay with the player as they turn toward Salvage. | Build a Pocket Pulser from salvage. Pass the range test for shuttle clearance. |
| Qualification 0–5 s | Hold the player's view of the targets. Remove the reticle when the server confirms qualification. | Range passed. You’re cleared for the Colony 01 shuttle. |
| Dock preview 0–3 s | P at the dock cuts to the planet through the departure windows. | Our approach takes us over the colony relay. |
| Dock preview 3–8 s | Cut to the navigation model and descend toward the dish. The labeled relay and amber 01 ring stay in view. Return to the same first-person view. | Look for the dish on the tall mast beside the landing pad. |

For replay the qualification caption reads “Practice complete. Your colony gear is unchanged.”
The dock model uses the existing colony structures and the layout in
`server/data/haven/zones/relay.json`. The 01 ring matches the relay landing point at local (-6, 12).
Interact followed by Enter at the dock confirms the separate #194 transfer. The preview has no
authority to board, grant equipment or change location.

## Guidance and timing

An upper-right FIRST STEPS tracker remains after the arrival caption ends
or the player skips it. Press the journal key (default J) to toggle details.
The compass uses deck north (negative Z). The diamond shows distance to
the next doorway or interaction point. The lower-left card shows movement,
look, backpack and checklist controls. The weapon display shows practice
rounds in the magazine and reserve. The tracker stays visible in the bag
and workbench. Preview and descent hide it.
At the motor it changes to “F Reclaim pistol parts from the motor” with default controls.
After qualification, “Follow the 05 signs to the shuttle dock” remains
until the dock offers kit review and a descent preview.
An explicit training skip routes through the gate instead. A reconnect
restores the last accepted position and view direction without replaying
the arrival or qualification caption. Players cleared for travel get
directions to the dock, or the boarding action if already there.

Space dismisses a scene. P or Escape also closes the flight preview.
Only Interact followed by Enter at the gate requests a training skip.
Skipping all captions leaves the action prompt in place.

Record total time from launch separately from the #189 five-minute clock.
Start the latter when movement becomes available on the first station frame.
The opening eight seconds overlap play. The optional eight-second preview
comes after clearance and does not count toward qualification.

## Live boarding and loading (#194)

Interact reviews the manifest and Enter requests boarding. A refusal stays at
the dock. After the public terrain frame arrives, a chase camera follows
the dock shuttle over the planet. The player keeps the same connection.
No key or timer can complete the transfer. P remains a separate preview.

The bar reports weighted milestones. It starts at 5% on terrain receipt,
then advances through sky (20%), ground (35%), rock scatter (42%), props
(65%), entities (97%) and camera and equipment preparation (100%).
It eases toward the latest completed work. Percentages represent work
stages, not a download size or time estimate. The shuttle continues to
move while a model parses. A public reconnect skips the flight.

## Review

The [walkthrough overview](visual/reference/orbital-station/walkthrough/overview.webp)
shows both routes without objective markers. Open the [full-size views](visual/reference/orbital-station/walkthrough/)
to inspect signs and doorways.

Run Godot with `--headless -- -station -stationCheck` for the walk,
dismissals, duplicate snapshots, dock resume and camera return.
The route check walks the player capsule from arrivals twice at 3.5 m/s.
It checks the live interaction distances at salvage, fabrication, the firing
line and boarding. On the second walk it approaches the closed bypass,
cancels once, confirms, waits for clearance and walks to the airlock.
Use `--fixed-fps 60` before `--` for repeatable timing. The recorded
walks exclude task time, reading signs and choosing turns.

On the 067d600 station layout the scripted walk took 5.02 s from the
bench to the firing line and 19.75 s from arrivals to boarding via all
stations. The bypass took 9.73 s of walking plus about 0.72 s for the door.

### First-time player walkthrough (#192)

Run Godot from the repository root. Set `GODOT` to the .NET executable for Godot.

```sh
"$GODOT" --path client/godot --log-file "$PWD/../station-walk.log" -- -station -stationLog
```

Ask a new player to find salvage, fabrication, the firing line and the
shuttle in order. Keep the log out of sight. The offline walk has no
objective markers. Press R to restart at arrivals and try the skip gate.

Each `Station walk` entry reports seconds since spawn or reset, including
time spent reading signs while the mouse is captured. Esc pauses timing.
The log records bay entries, revisits and first entry into interaction
range, ending at boarding distance. These times differ from the scripted
walk between fixed points. A revisit can be intentional. Ask where the
player lost their way and record the location, intended destination and
cue they followed alongside the timestamp.

For a live playtest, use the regular server connection with
`-stationLog -stationNoMarkers` after `--`. Omit `-station`, which
selects the offline walk. The tutorial keeps its task panel and interaction
prompts. Time in the workbench and backpack counts toward the walk.

### Visual review

For a muted visual review use `--audio-driver Dummy -- -station -stationCapture <existing-directory>`.
Shots 33–37 cover the opening, qualification, orbital view and approach.
Shot 38 shows boarding confirmation and shots 39–41 sample the descent.
The live pair test with `--board` checks that the sequence finishes on
both boarding clients and stays off for both public reconnects.
Create a character on a persistent server with default enrollment to play the route.
