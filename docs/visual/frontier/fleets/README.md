# Frontier fleet register

Compare [crew clothing and carrying layers](../kits/README.md) seated, boarding and unloading. Manufacturer, operator and wearer can differ.

[Open the offline register](index.html) · [Service concepts](fleet.json) · [Model measurements](references.json) · [Vehicle contract](../../../VEHICLES.md) · [Frontier contract](../../../FRONTIER.md)

Filter by role to compare the three factions. Each plate pairs an outdoor view with side and rear studies. The adjacent plan and profile come from the existing GLB. Expand the patrol and truck entries for the separate overhead body proposals. Follow the location link to see the working route, crossing or station.

This is a visual proposal for the 5 km Frontier. The names below are dispatch callsigns. They add no vehicle IDs, weapons, recipes, permissions or performance changes. Preserve the current [approved flight direction](../../../art-direction/flight/README.md), [manufacturer language](../../ART_BIBLE.md), [faction identity](../../FACTIONS.md) and live definitions in [vehicles.json](../../../../server/data/vehicles.json). Use these paintings for visual review only. Do not import them as game assets or use them as generation inputs.

## Six roles per faction

| Role | Breakwater Compact | Kiln League | Canopy Assembly |
| --- | --- | --- | --- |
| Civilian courier | [Skiff](fleet-C-buggy.webp) | [Clinker](fleet-L-buggy.webp) | [Pollen run](fleet-A-buggy.webp) |
| Civilian utility | [Slipway](fleet-C-utility.webp) | [Bench vise](fleet-L-utility.webp) | [Field lens](fleet-A-utility.webp) |
| Military escort | [Breakwall](fleet-C-patrol.webp) | [Anvil guard](fleet-L-patrol.webp) | [Reed watch](fleet-A-patrol.webp) |
| Supply truck | [Cold store](fleet-C-truck.webp) | [Long iron](fleet-L-truck.webp) | [Cool bloom](fleet-A-truck.webp) |
| Reconnaissance aircraft | [Petrel](fleet-C-scout.webp) | [Kite](fleet-L-scout.webp) | [Glasswing](fleet-A-scout.webp) |
| Passenger shuttle | [Lifeline](fleet-C-shuttle.webp) | [Shift bell](fleet-L-shuttle.webp) | [Greenhouse](fleet-A-shuttle.webp) |

## Recognize the operator at a distance

Treat manufacturer, operator and current owner as separate facts. The shuttle pairings already exist. The matching choices for other roles illustrate a recognizable service fleet. Players can use different makes. A stolen truck may still carry its previous livery. Read authorization and allegiance from authoritative state. Never infer either from paint.

- **Compact** — A broad brow spans two lamps. Rescue yellow identifies handholds and the winch. The cobalt lintel over an arch sits on a removable panel over Rivet ochre and graphite. Compare the [closed patrol cab](body-C-patrol.webp) and [twin-door medical box](body-C-truck.webp). At night read the horizontal light pair before the paint.
- **League** — A wedge cab leads into visible triangles and replaceable plates. Twin vermilion slashes cross the frame. Leave canvas joints and bare metal at the edge of Switchback panels. Compare the [braced patrol hull](body-L-patrol.webp) with the [open axle cage](body-L-truck.webp). Yard lights should pass through the empty frame after unloading.
- **Assembly** — Overlapping pearl panels and recessed catches protect the load. Wrap a smooth jade ring around a central dot over Lumen teal. Compare [circular observation housing](body-A-patrol.webp) with [three chilled pod lids](body-A-truck.webp). Keep the ring closed even in a simplified distant model.

Check all three at the same distance in silhouette, greyscale, rain and darkness. Keep headlights, brake lamps and direction indicators legible independently of decoration. Protect common sightlines and shared attachment points. Preserve existing engine audio by vehicle definition.

## Reading the drawings

The technical sheets use the checked-in models and vehicle data at `69987b16`. Numbered markers project seats, with seat one highlighted. E shows the configured exit reference. It may lie inside a walkable shuttle. The top view faces up, the profile faces left and both use the same scale within a sheet. Grid spacing is one metre. The separate body proposals use a half-metre grid.

- Model geometry is shown in its rest pose. The renderer samples base colour and approximates glass and shading. It omits emissive effects, animation and in-engine lighting. The paintings can vary in wheel count, wing shape, panel seams and access details. Resolve those differences against the asset, its rig and the source definition.
- The dashed rectangle bounds the collision rooms, including the pitched shuttle ramp, or the single hull box when rooms are absent. Its height can extend below the origin. The truck box spans 3.76 m vertically with its upper face at 3.2 m. The shuttle room bounds include the ramp and omit visible outboard structure. Reserve additional space for the full model, moving parts and passenger path. Keep placement clearance separate from body width.
- The three freight bodies and three military escorts use **one neutral six-wheel truck** as a size reference. Their drawings share the truck's two seats, 2,500 kg hold and 12 m placement clearance for comparison. The escort has no approved payload, armor benefit, new sensors, weapons or special movement. Its observation head is an exterior design cue. Any new functional vehicle requires its own reviewed definition and validation.
- The buggy has one seat and 150 kg of cargo. The utility rover has two seats and 400 kg. The scout uses the existing one-seat, 400 kg air vehicle. The shuttle has two crew positions plus six passenger seats and zero hold. Use the existing flight and boarding systems. The reconnaissance scenarios do not introduce automatic spotting, new flight physics or additional scheduled routes.

## First deployment at Stillwater

1. Check the [truck reference](plans/C-truck.webp) at [Beacon](../routines/maps/C6.webp). Start with the existing neutral truck. Keep all six wheel hubs, driver eye, passenger seat, cockpit and exit aligned. Make the medical load readable at the loading stack, on the road and when returned empty.
2. Send a courier from Sailbank and stage an escort separately. Follow the [Buoy approach](../routes/sheets/C10-X1.webp). Leave room for a stopped driver to dismount. Keep the [patrol body](body-C-patrol.webp) clear of both ends of the bridge during handover. Wait off the carriageway for a receiving bay.
3. Reuse the [operations handoff](../routines/README.md) for delivery, interception, staging and recovery. A vehicle and its hold keep the same persistent identity across disconnects, theft, region transfer and changes of simulation detail. Protect safe zones and honor locks and alarms. Never duplicate freight between a visible container, a shipment receipt and a salvage claim.
4. Repeat with the [League repair run](../routes/sheets/L6-L10.webp) and [Assembly cold chain](../routes/sheets/A6-A10.webp). Match dispatch rules and service capacity across factions. Compare [daylight and weather](../weather/README.md) at equal camera distance. Keep both routes passable with low graphics settings.
5. At the station, compare a [single-seat scout](plans/L-scout.webp) and a [walkable shuttle](plans/A-shuttle.webp). Test boarding, seated views, the ramp, exit on both ends and crew persistence. The three station links in the register provide context for the concepts. Preserve the actual scheduled endpoints.

## Clearance and approval checks

The straight, level truck door minimum is 5.0 × 4.6 m. A centred 2.8 m truck leaves 1.1 m per side and 1.4 m above its 3.2 m upper hull at level origin. The register computes those gaps for each ground reference. They do not guarantee turning room or dismount access.

Use roads and truck-capable tracks for freight. Check spurs individually. Leave trails and footpaths to pedestrians. Test opposing traffic, bridge rails, deck transitions, wheel contact on grades, turning into a bay, reversing with an occupied cab, camera clipping and opening the hold. Deep water stops ground vehicles. A rescue livery grants no amphibious capability. Keep blockers, cargo and seat behavior consistent on server and client. Check performance and silhouette at each detail level before replacing a model.

## Refresh

Run `node draw.cjs`, `node bodies.cjs`, `node gallery.cjs` and `node check.cjs` here with Sharp and @gltf-transform/core available. The [projection helper](project.cjs) uses the repository GLBs. It does not require Blender. Optional emissive-strength warnings are expected. The paintings are separate authored WebPs. Run the parent atlas verifier after changing handoff links.
