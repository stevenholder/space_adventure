# First-person HUD and Switchback flight

**Art direction approved.** This closes the concept pass for four craft, their pilot stations, the modular shuttle and all five transport spaces. Start with a player-scale blockout. Reopen a view when playtesting exposes a specific problem.

These generated WebP references belong in documentation only. Keep them outside game imports and the runtime asset manifest. Follow the [art bible](../../visual/ART_BIBLE.md), [UI design system](../../visual/UI_DESIGN_SYSTEM.md) and [production roadmap](../../visual/ART_ROADMAP.md). Dimensions, telemetry and illustrated objectives are examples. These images establish visual intent and leave game rules and implementation order unchanged.

## On foot

[Minimal](hud-A.webp) · [Compact, default](hud-B.webp) · [Expanded](hud-C.webp) · [Compact during exploration](hud-B-explore.webp)

![Compact HUD with equipped multitool](hud-B.webp)

HUD V3 keeps detailed thumbnails and raises the selected item with an amber edge. Let players change density and collapse the tracker independently. Fade secondary information during exploration. Keep interactions, selected equipment, reticle and vitals clear. Preserve manual brightness override, separate reticle brightness and reduced motion as lighting changes. The illustrated five slots and stamina readout are examples. Preserve ten mapped slots, health and shield in the production layout.

| Action | Framing and contact |
| --- | --- |
| Traversal | Lower the tool toward [A1](pose-A1.webp) while retaining [B1 hand presence](pose-B1.webp). |
| Ready | Favor [balanced B2](pose-B2.webp) for ordinary handling. Keep the center clear. |
| Active | Start at [B3](pose-B3.webp). Bring in [C3 support](pose-C3.webp) when the task needs the second hand. |
| Looking down | Start testing with B in the [body coverage study](down-Overview.webp). The exact pitch remains open. Check [glove contact](down-Grips.webp) and pouch clearance. |

Align the wrist with the forearm and wrap fingers around the actual grip with the thumb opposing. Test planted feet, grip contact and HUD overlap through movement, field of view changes and different body builds. Review pose sheets and motion together.

## Switchback Cooperative fleet

Use the [side profiles](hull-Lineup-V1.webp) for relative scale only. The paired exterior and boarding views below take precedence for shape and access. Use direct entry for the two single-seaters. Let players board the larger craft on foot and walk to a seat before taking control.

| Craft | Entry | Approved pilot view |
| --- | --- | --- |
| [Atmospheric quadrotor](hull-A.webp) | [Wider boarding gap](hull-A-board.webp) | [Low glazing and physical controls](pilot-A.webp) keep the ground visible during low-altitude flight. |
| [Space interceptor](hull-B.webp) | [Raised canopy and ladder](hull-B-board.webp) | [Relative motion and braking](pilot-B.webp) show projected drift correction against the target. |
| [Utility shuttle](hull-C.webp) | [Rear ramp and reinforced gear](hull-C-board.webp) support a deeper walkable cabin. | [Overhead switch banks](pilot-C.webp) flank the rear camera. Preserve left-side clearance guidance and hangar cues. |
| [Interplanetary transport](hull-D.webp) | [Separate crew and cargo routes](hull-D-board.webp), enlarged crew house and stacked drives. | [Physical proximity display](pilot-D.webp) distinguishes berth alignment from approach motion. Separate navigation, cargo and engineering readouts. |

Keep Compact vitals and heading legible. When seated, use flight status in the equipment strip area and avoid covering physical instruments. Adapt to terrain glare, orbital darkness and lit hangars. Check both hands at full control travel and the transition back to on-foot controls.

## Walkable utility shuttle

Follow the standard mixed cabin V2 from [approach](cabin-1.webp) through [boarding](cabin-2.webp), [cargo bay](cabin-3.webp) and [pilot station](cabin-4.webp) to the [aft view](cabin-5.webp). Keep an amber-edged aisle, flush tie-downs, positive restraints on both cargo tiers, individual harnesses, overhead storage, first aid and room behind the seats.

**Independent module placement is approved.** Players can combine compatible modules on either side of the cabin. Share floor rails, wall mounts and utility connections. Show deployed and stowed states. Preserve the ramp, emergency equipment, door travel and pilot route even with occupants and packs. Apply the principle to larger ships. Validate fit, weight and power in the playable model.

| Approved starting layout | Distinguishing features |
| --- | --- |
| [Passenger](module-A.webp) | Harnessed seating and personal storage |
| [Freight](module-B.webp) | Restrained loads with clear access |
| [Medical evacuation](module-C.webp) | Two stretchers, treatment equipment and folding attendant seat |
| [Expedition](module-D.webp) | Folding technician seat, latched worktop, covered tools and retained instruments |
| [Military](module-E.webp) | Reinforced seating with room for armor |

All three hybrid combinations are approved. [Passenger and workshop](hybrid-A.webp) folds the worktop against the wall for boarding. [Medical and freight](hybrid-B.webp) retains a patient berth opposite restrained cargo. [Military and field lab](hybrid-C.webp) protects the lab with a shutter, shown partway down. Check that the microscope and displays clear its travel.

## Interplanetary cargo transport

![Double-height hold with overhead hoist and marked walking route](transport-B.webp)

All five landed views use the medium-armored colonist and Compact HUD. The sample inspection order does not require a pilot to visit every compartment.

| Approved space | What to preserve |
| --- | --- |
| [Boarding ramp and airlock](transport-A.webp) | Yellow rails lead to a pressure threshold, cycle control and recessed suit storage. |
| [Main cargo hold](transport-B.webp) | A double-height bay with restrained pods, gantry, rollers and space for a loader. |
| [Engineering and maintenance](transport-C.webp) | Guarded catwalks, stacked drive housings and reachable diagnostics and service panels. |
| [Crew quarters and mess](transport-D.webp) | Curtained bunks, personal lockers, compact galley and a warm communal booth. |
| [Flight deck and bridge](transport-E.webp) | A clear approach behind the center chair, flanking stations and a wide forward view. |

**Next check in 3D.** Try a stair or lift near the inner airlock with direct access to the crew deck and bridge. Keep engineering accessible aft of the hold. Walk from both the landing ramp and orbital collar to the helm while another player moves freight. Check pallet clearance, passing room, seat entry and continuity with the seated docking view. Deck connections and exact clearances remain open.
