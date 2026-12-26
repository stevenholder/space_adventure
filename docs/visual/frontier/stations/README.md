# Frontier orbital stations • Passenger operations

For independent cargo operations see the [freighter and heavy shuttle handoff](../fleet/README.md).

Continue from the passenger deck into the [proposed station interiors](../interiors/README.md). The [shift gallery](../interiors/index.html) follows these line offsets. Passenger access takes priority over every ambient activity.

[Offline timetable and deck guide](index.html) · [Line records](lines.json) · [Existing exterior and interior studies](../capitals/README.md) · [Shuttle rules](../../../SHUTTLE.md)

The existing studies cover all three hulls, approaches and hangars. This supplement covers the walk from general arrival to the shuttle, boarding, overflow and shift changes. It uses the 5 km [Frontier system](../../../../server/data/frontier/system.json). Its three hull definitions match the versions used in the earlier deck sheets. The new maps and line records read Frontier directly. Keep the separate Haven training station and the live 2.5 km conflict world unchanged.

| Surface and station | Deck plan | Passenger views | Offset | Service identity |
| --- | --- | --- | --- | --- |
| Haven Lock to Breakwater Watch | [CS](CS-access.webp) | [Both directions](passenger-C.webp) | 0 s | Broad cobalt lintels and paired lamps above the rescue desk |
| Red Trestle to Kiln Crossing | [LS](LS-access.webp) | [Both directions](passenger-L.webp) | 80 s | Vermilion trusses, canvas work bags and a returns clerk |
| Rainwell to Canopy Vigil | [AS](AS-access.webp) | [Both directions](passenger-A.webp) | 160 s | Repeated jade ribs, pearl shell panels and a sealed sample desk |

## Deck walk

The stations sit about 1,000 m above the surface at radii of 6,000 m. Retain their existing conflict-prefixed IDs. Local deck coordinates are metres X, Z. Positive Z points toward the mouth. Each deck is 60 × 48 m with 14 m of clear height in the definition. The map shows low collision footprints clipped to the deck edge. Pad circles mark centres only.

1. Start at the general arrival point (0, −17). Keep the view toward the nose-out shuttle open. P1 at (0, 6) is the reserved public pad. The four other pad centres must remain readable.
2. Keep the kiosk at (3.6, −12.6) visible from the aisle. Show the destination, boarding state and seconds until the next change. Cue closure visually and with a caption. Avoid relying on a sound or colour alone.
3. Preserve the rear ramp approach. The amber footprint sketches the unexpanded under-ferry check on the deck. At the station, the server starts its overflow search at (0, −7.5), 13.5 m behind the pad centre. It can move the character to a clear spot. Do not spawn queue actors there.
4. The marked waiting position at (−12, −17), the painted paths, clerks and side desks are visual proposals. Check parked vehicles, kiosk interaction and walking clearance before adding any prop. Leave the central aisle clear for passengers leaving the shuttle. Keep cargo displays against the sides. The public shuttle has no cargo hold.

## Service clock

Use the [server ferry logic](../../../../server/internal/server/ferry.go). For a shared clock time in seconds, subtract the line offset and wrap into [0, 240). The timetable samples one instant. It assumes connected service and cannot authorize boarding. The proposed surface daylight clock does not drive transit.

| Local cycle seconds | State |
| --- | --- |
| 0 to under 60 | Ascending from the capital |
| 60 to under 116 | Station boarding |
| 116 to under 120 | Station ramp closed |
| 120 to under 180 | Descending |
| 180 to under 236 | Surface boarding |
| 236 to under 240 | Surface ramp closed |

The pilot and copilot occupy the front seats. Six passenger positions remain. On closure, standing occupants inside the cabin receive a free seat if available. Excess passengers return to clear ground. A seated passenger can ride back. The shuttle leaves even empty. Use the authoritative no-service state when the destination is unavailable. A displayed craft at the port does not guarantee transport.

## Review with the crew

- Hold the same [uniform and equipment](../kits/README.md) through boarding and transfer. Check backpack clipping, helmet clearance, aisle access, seat visibility and standing up while the ramp is down.
- Test a full cabin plus one, two simultaneous arrivals, a late arrival at second 116, an empty departure, passengers staying aboard and an unavailable destination. Confirm that an occupied overflow point produces a clear alternative.
- Repeat with all four neighbouring pads occupied. Inspect both directions at eye height. Keep the side desk and cases outside moving craft and spectator paths. Verify the same path in low graphics mode. Preserve safe deck behavior.
- The paintings show intended lighting and occupancy. Pad positions, hull geometry, signs and vehicle proportions remain governed by data and existing models. No service, route or collision changes are introduced here.

Regenerate with Node and Sharp in this directory using `node draw.cjs`, `node gallery.cjs` and `node check.cjs`. The three passenger paintings are separately authored. Recheck the four-second closure and ramp return distance against server code after schedule changes.

The [heavy freight plans](../interiors/README.md) reserve independent berths and cargo ferries for home-world goods. Keep all freight off the public passenger route.
