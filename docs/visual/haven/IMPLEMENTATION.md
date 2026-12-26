# Haven field survey • H0 and H1

![Road fit](implementation.svg)

Rebuild with `node docs/visual/haven/fit.cjs` and check offsets with `node docs/visual/haven/placement.cjs`. At 75da9608 the 1,500 m sphere gives these great-circle distances in metres. The plan is azimuthal equidistant from the mast. Off-axis widths on this diagram are indicative.

| Pin | Live east, north | Atlas error |
|---|---:|---:|
| Port | 0, 0 | 0 |
| Breakwater | 0, 1200 | 0.4 |
| Old Scrapyard | 364, 210 | 108.0 |
| Silent Relay | −441, 276 | 115.2 |
| Assembly | 1212, −700 | 315.2 |
| Kiln | −1299, −750 | 330.3 |

## Baseline

* Live — training equipment or skip → Port, four personal berths, pad 02 (8,68) and orbital shuttle (17,32) in zone X,Z. Keep the scrap yard (−27,0), mine (26,0), herd 80 m west and both salvage/scout spurs intact. Shops, bank, crafting, resident jobs, lift yards and scheduled shuttles already operate. Saved structures and vehicles have world positions. A height change beneath them or a player building in a lane needs a populated-save check.
* Live — radial seed 19308, 65 samples per cube edge with bilinear interpolation, 257 steps/m, sea −1.24 m. TerrainMesh subdivides cells four ways for display. Flattening runs before zone composition. Port shader lanes and flattened ground already connect the three bases. Canopy has a staffed lagoon deck, ramp and lift, dispatcher (11.33,2.29), bench (16.51,7.35) and resin. Preserve its field, falls and existing approach.
* Partial — distant foliage is instanced. Allow for a roughly 71 m geometric horizon at 1.7 m eye height on level ground. Truck hull 2.8 × 8 m, side exit 2.4 m, 18 m/s at 0.7 rad/s gives a nominal 26 m turning radius at speed. Check both directions at reduced speed on tight bends.
* Missing at baseline — neutral town, forward posts, crossing, eastern freight roads, permanent supply state. Frontier uses a separate fine world pack, indexed ways, roadside exclusions and composed bridge floors. Reuse zone treads, resident simulation and proximity queries here. Keep the existing terrain payload, no Frontier capture, economy or contested security.

## H1 shared contract

Author sites with fit.cjs. Project district arc offsets through the Sluice midpoint, then convert to unit game directions. Local site X increases **west**, Z north. Use centre-to-centre spherical segments, widths in metres. The shared generated JSON under server/internal/terrain is embedded by both builds. Sites carry unit direction and local components with centre, full size, and collision kind. Use ComposeZone with a fixed datum offset for multi-level work and split walkable surfaces into small treads. Render the same local tangent transforms. Use existing NPC definitions and job routes. An optional district NPC yaw uses ZoneEntity degrees from local north. For example, 180 faces south across the shop counter. No new message, persistent row or authority.

## Build and edit

1. Run Blender 4.5 LTS in background with `--factory-startup -b --python-exit-code 1 -P art/tools/bpy/haven_district.py` for the nine halls and their solids. Run `reed_hull.py` and `reed_pump.py` the same way. The field pump and lily are reduced from private source meshes. See their scripts and [attribution](../../../art/ATTRIBUTION.md).
2. Edit the arc points in `fit.cjs` and the placements in `region.cjs`. Use east and north in metres. Kit placement takes integer quarter turns and uniform scale. It rejects tilted and non-cardinal solids. Supply full dimensions to the civil plan, never half extents. Keep the first five district indices stable. Geometry batches use the district frame and each component's own tangent. Hall walls use the exported kit solids. Civil works share the authoring dimensions directly with the server.
3. Run Blender on `haven_works.py`. It reads `node docs/visual/haven/region.cjs --art` for the part lists. This produces the GLBs, including the four road tiles with six longitudinal bays each. A change in the number of batches needs a check for unused files and manifest rows.
4. Run `node docs/visual/haven/region.cjs`, then `node docs/visual/haven/fit.cjs`. Commit the shared survey JSON, GLBs, manifest and revised map together. The Godot build embeds the survey. Both binaries must be rebuilt. The host composes authoritative colliders, NPCs and model transforms. Godot fits the road tile vertices to the wire field. The deck uses its own curved treads.
5. Run `npm --prefix art test`, the client self-test and, from server, `go test ./internal/server -run 'Haven|Southeast|Reedmarket'`. Check the entrance from each road, the opposing flight of stairs, and both ends of a stopped truck. Debug arguments `-sluiceHeld` and `-sluiceDry` independently preview changed signage and interrupted flow. Neither changes a server rule.

## Field pictures

### Reedmarket trade counter

These first-person views show the connected client with a test character placed in the market. The rebuilt stall leaves a clear sightline between the two produce trays. Its 90 cm counter and the posts use the solids exported by Blender.

| Original stall | Current customer view |
| --- | --- |
| ![Nera facing away](field/reedmarket-live.webp) | ![Nera behind the scales](field/reedmarket-after.webp) |

### Canopy approach and Lantern shore

The nine field plots follow the long leg of the Port road. In `HavenRegion.PlanFields`, measure from its first bend toward Canopy. The field centres are 30 m either side of that arc. Keep the headlands free of trees. The Blender grass, flower, reed and fern assets use the existing Frontier flora library. These plants are decorative and grant no harvesting rewards.

`InLane` tests the short arc between each pair of road points and includes a margin for the size of the plant. The coast pass removes obstructing stands with their crowns. The inlet pass searches outward from the water until the sampled terrain reaches the shallows. Leave the flatboat landing clear.

These Godot views isolate terrain and vegetation using the client height grid, without settlement props, actors or HUD. The cab view uses a 2.7 m camera.

| Meadow at eye level | From the road |
| --- | --- |
| ![Field edge](field/cropeye.webp) | ![Canopy road](field/cropcab.webp) |
| ![Port road fields](field/cropair.webp) | ![Lantern inlet](field/fenbank.webp) |

### Regional survey at H1

Static scenery in the Godot client, without HUD or actors. Camera elevations are representative. The cab views use the driver eye height without a vehicle interior.

| Original river site | Sluice Nine |
|---|---|
| ![Baseline](field/baseline.webp) | ![Aerial view](field/sluiceair.webp) |
| ![Freight lane](field/sluicecab.webp) | ![Inspection walk](field/sluiceeye.webp) |
| ![Three gates](field/sluicequay.webp) | ![Spore pumps](field/sporeeye.webp) |
| ![Canopy dispatch](field/surveyeye.webp) | ![High Leaf](field/leafeye.webp) |
| ![Market aisle](field/reedeye.webp) | ![Boardwalk](field/reedquay.webp) |
| ![Market district](field/reedair.webp) | ![Yellow door](field/reedcab.webp) |

Compare [the ferry aisle](neutral/reed-inside.webp), [the shop](neutral/reed-shop.webp),
[Mistwood](wilderness/mist.webp) and [the dam](warfare/sluice-open.webp).
The curved roof, yellow door, three hoists and two crossing levels establish
the silhouettes. Bank depth, falling water, market clutter, interior dressing
and the tower crown still need work before the final art pass.

## Acceptance checklist

- [x] Reconcile six live pins, orientation, district approaches and reserved starter corridors.
- [x] Compare wire heights and grades along the road network.
- [x] Walk both ways on every route and drive both ways on the freight and settlement lanes.
- [x] Dismount beside a stopped truck, walk below the road and enter both buildings.
- [x] Reach the market, bench, homes, survey hall, both posts and high observation platform.
- [x] Check six worker routes and suspend distant shifts. Keep service NPCs available.
- [x] Inspect the five district sites in the engine and record driver, eye and aerial examples.
- [x] Connect two players at the port and compare terrain, definitions, props and collision.
- [x] Verify the shop listing from the customer side of the Reedmarket counter.
- [ ] Record unassisted training and skip timings.
- [ ] Check a populated save for structures under changed slopes, new buildings or lanes.
- [ ] Check passing traffic, high-speed turns and emergency access with human drivers.
- [ ] Compare tick, bandwidth, memory and GPU frame budgets at zero, one and two observers.
- [x] Plant the Port road farm belt, sample wetland reeds from the shore and test clearance on both road shoulders.
- [ ] Finish the eight-region biome palette, drains, animated water, interactive doors and civilian dressing. Existing Haven weather and light remain in use.
- [ ] H2–H4 trials, dispatch, persistent deliveries, damage and cooperative recovery are separate.
