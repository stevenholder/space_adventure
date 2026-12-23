# Orbital training scenes · #191

The relay crew needs a colonist on the surface. The station has no named
operator. Every line is captioned. No voice track or sound cue is required.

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
`server/data/zones/relay.json`. The 01 ring is a proposed pad location for
#193 and #194. Confirm the approach against the final surface pad and #128
scale before connecting this shot to actual travel. The preview has no
authority to board, grant equipment or change location.

## Guidance and timing

The arrival prompt reads “WASD Move / Mouse Look / Find 02 Salvage”.
At the motor it changes to “E Reclaim four parts from the motor”.
After qualification, “Follow the 05 signs to the shuttle dock” remains
until the dock offers “P Preview descent / F10 Leave station”.
An explicit training skip routes through the gate instead. A reconnect
uses the saved step. A player already cleared for travel sees the dock
action immediately, without another range announcement.

Space dismisses a scene. P or Escape also closes the flight preview.
Only E followed by Enter at the gate requests a training skip.
Skipping all captions leaves the action prompt in place.

Record total time from launch separately from the #189 five-minute clock.
Start the latter when movement becomes available on the first station frame.
The opening eight seconds overlap play. The optional eight-second preview
comes after clearance and does not count toward qualification.

## Review

Run Godot with `--headless -- -station -stationCheck` for the walk,
dismissals, duplicate snapshots, dock resume and camera return.
For a muted visual review use `--audio-driver Dummy -- -station -stationCapture <existing-directory>`.
Shots 33–37 cover the opening, qualification, orbital view and approach.
Use a new character on a server with `SA_ORBITAL_TRAINING=1` to play the route.
