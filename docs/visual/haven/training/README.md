# Orbital training station

[Interactive tour](../Explore.html#training) · [Exterior](hull.webp) · [Deck map](route-plan.webp) · [Public Haven Station](../station/README.md)

This is the private introduction from [#191](https://github.com/stevenholder/space_adventure/issues/191). Its east collar serves one Colony 01 shuttle. Keep the five-pad public station visually distinct. The training habitat has a low rectangular body, a north extension over three lanes and a continuous strip of window light across the south face. The exterior silhouette, paired maintenance bays and physical model are proposals.

## 01 + 05 / Arrivals and departures

[Open plan](dock-plan.webp) · [Editable drawing](dock-plan.svg)

The south windows connect the first view of Haven with the last one before boarding. The clear strip between the seats and the baggage cart keeps the two routes easy to follow.

- [Sunrise lounge](arrival.webp) — The colonist starts at the glass. A low bench keeps the horizon visible. Turn toward the orange doorway for the workshop walk.
- [The direct route](gate.webp) — Follow the broken mint line east. The gate asks for confirmation before skipping training. Dismissing a caption leaves the gate shut.
- [Colony 01 airlock](dock.webp) — The shuttle docks broadside on the east wall. Two readers frame the four-metre passage. Review the manifest at the dock and confirm separately to board.
- [Find the relay](model.webp) — The optional preview shows the tall dish and amber landing ring. This painting imagines a physical version of the navigation model. Previewing the route returns you to the dock.

## 02 + 03 / The workshop walk

[Open plan](work-plan.webp) · [Editable drawing](work-plan.svg)

The motor faces the arrival doorway. The bench faces the same way in the next room. Each time the player finishes a task, the next orange doorway is to the east.

- [Salvage bay](motor.webp) — Strip the suspended motor, the satellite on R 01 and the regulator on R 02. Take the loose magazine from R 02. The short turns around the cradle give the player a reason to look behind it.
- [Fabrication bay](bench.webp) — Refine scrap into parts, collect each order from the tray and assemble the Pocket Pulser. The green tray shows when an order is ready. Equip it from the backpack.

## 04 / Practice range

[Open plan](range-plan.webp) · [Editable drawing](range-plan.svg)

The three lanes project north from the habitat. The rail spans the full width, keeping the target carriers separate from the walk.

- [Three targets](range.webp) — Stand at the line. Hit each face once and complete a reload. After clearance, follow the orange turn to the right and the 05 signs south into departures.

## B1 / Below the habitat

[Open plan](hangars-plan.webp) · [Editable drawing](hangars-plan.svg)

Proposed crew deck. The shuttle used for boarding stays outside on the upper east collar. The two lower bays give maintenance and recovery craft somewhere to work without adding a detour to training.

- [Shuttle maintenance](berth.webp) — A spare shuttle sits on the central cradle between crane rails. The east service walk leads to the crew lift and across to the recovery bay.
- [Recovery tug](drone.webp) — A compact tug drops retired equipment on the motor cart. Crews sort usable parts into the north store for the next salvage lesson.


## Reading the deck

The [layout file](layout.json) uses metres, with east along +X and north along −Z. Rooms use the upper left corner, width and depth. Openings use two endpoints. Fixtures use the centre, width and depth. The 40 × 24 m habitat gains an 18 m range extension and a 4 m boarding link. The numbered walk runs 66 m to the manifest point, compared with 31 m through the confirmed gate. Those are line lengths. Retrieving shelf items, approaching the bench and turning around take extra travel.

Match the doorway centres and sightlines to [the habitat](../../../../client/godot/Game/Station.Habitat.cs), [range](../../../../client/godot/Game/Station.Range.cs) and [shuttle](../../../../client/godot/Game/Station.Shuttle.cs). Use the [server rules](../../../../server/internal/server/training.go) for qualification and the [scene notes](../../../ORBITAL-SCENES.md) for the distinction between preview and boarding. The paintings explore finishes and atmosphere. The measured sheets take priority for placement.

## Review walk

1. Stand at (8, 18). Keep the sunrise and the turn toward 02 readable without a floating marker.
2. Check that the motor can be seen from the doorway. Walk around each side to the shelf returns. The orange route continues east to the workbench at (20, 3.8).
3. Stand at (32, 0.5). The rail should leave all three targets visible. Check the right turn to 05 after qualification.
4. Repeat from arrivals and cancel once at the gate. The player should still be able to turn toward salvage. After a confirmed skip, follow the dashed route to (39, 18).
5. In both cases, preview the landing and return to the same viewpoint. Only the separate boarding confirmation should transfer the character.

The lower deck is a crew-only concept. Its spare shuttle and recovery tug suggest how equipment reaches training without adding a second player or a required errand to a private session. Check the lift against the upper deck structure before building it.

Run `node training/draw.cjs` from the atlas folder with Sharp available to regenerate the five SVG and WebP sheets. Run `node verify.cjs` to check the routes, marked fixtures, links and assets. Keep reference paintings outside runtime imports.
