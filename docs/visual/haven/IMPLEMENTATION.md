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

Author sites with fit.cjs. Project district arc offsets through the Sluice midpoint, then convert to unit game directions. Local site X increases **west**, Z north. Use centre-to-centre spherical segments, widths in metres. The shared generated JSON under server/internal/terrain is embedded by both builds. Sites carry unit direction and local components with centre, full size, finish and collision kind. Use ComposeZone with a fixed datum offset for multi-level work and split walkable surfaces into small treads. Render the same local tangent transforms. Use existing NPC definitions and job routes. No new message, persistent row or authority.

## Acceptance checklist

- [x] Reconcile live pins, orientation and district approaches
- [ ] Unassisted training and skip timings, returning pilot and two simultaneous arrivals
- [ ] Compare wire heights and grades along fitted roads
- [ ] Check populated saves and existing player construction
- [ ] Walk and drive both ways, including stopped truck and lower walk
- [ ] Review all sites at eye, cab and aerial heights
- [ ] Compare tick, bandwidth and frame costs at zero, one and two observers
- [ ] H2–H4 trials, shipments and cooperative recovery remain separate

