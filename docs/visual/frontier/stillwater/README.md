# Stillwater • X1

[Crossing plan](plan.webp) · [Relay plan and elevation](relay.webp) · [Local coordinates](site.json) · [Planet atlas](../START-HERE.md)

Use the two measured sheets for a first blockout. Use the seven paintings for materials, lighting, approach views and the scale of people and vehicles. The local dimensions are proposals for #128 and #151. Keep the strategic coordinates, ownership rules and route connections from [the frontier handoff](../START-HERE.md). These are generated concept studies, outside the runtime imports and CC0 manifest.

![Vertical study looking down at the highway, east terrace and outlet](overhead.webp)

## 01 • Basin and approaches

![640 by 440 metre plan of the glacial outlet, road approaches, blade positions and moraine trail](plan.webp)

X1 is the **bridge midpoint** at 2° N, 60° E on the planned 5,000 m sphere. North is up. Read pairs as east and north in metres. The plan runs from −320 to +320 east and −180 to +260 north. Grid spacing is 50 m. The shore narrows into an outlet flowing south. Preserve a long view up the lake ahead of the outflow. Treat the contour strokes as forms to sculpt, without assigning them surveyed elevations.

| Approach | Continue to | Staging cue |
|---|---|---|
| West road | Buoy C10, 1,311 m arc from X1 | The granite shoulder breaks the long sightline. Reveal the dome and then the full bridge on the last bend. |
| East road | Hearth L9, 1,335 m arc | Start in ochre cuts above the rapids. The radio mast identifies the yard before the two freight entrances come into view. |
| Northeast footpath | Icehook X0, 2,884 m arc | Turn up the eastern moraine before hooking northwest toward Icehook beyond this sheet. Keep the last switchbacks too tight for freight. |
| South stairs | Both bridge abutments | The lower walk gives infantry a covered alternative. Mark each landing with an amber work lamp. |

The figures are distances between strategic anchors, not remaining distances from the sheet edges. Keep mine-10 near the northwest rim. The three blade marks are plan projections of suspended stone. In west-to-east order, keep their tips 9, 7 and 11 m above the lake and their tops at 78, 109 and 65 m. Preserve the open water beneath them. No gameplay effect or explanation.

## 02 • East relay

![Overhead building footprints, freight loop, stairs and south elevation of the bridge](relay.webp)

**Bridge.** Start with a 150 × 12 m deck at +6 m above lake level. Abutments sit at E −75 and +75. Four piers divide the deck into five 30 m spans. Carry the 2.5 m inspection walkway at +2.6 m along the south edge, on brackets clear of the piers. Check overhead clearance under the girders with the tallest equipped character. Keep both stairs accessible when a truck blocks the deck. Test collision at every joint and check that the water rules support the intended crossing.

**Yard.** Start the apron at road elevation. The 8 m loop separates loading traffic from the highway. Keep an unobstructed turning area south of control. Use the crane for pallets moving between stores and the loading pad. Bring the trail behind the mast, around the dome and past stores to the western gate. Leave the shore path open when the yard is busy. Control faces the yard and the mast stays visible above the roofs. Try the capture interaction in the control room during playtesting, outside the straight vehicle sightline. Keep faction markings replaceable.

### Placement data

[site.json](site.json) uses the bridge origin for every horizontal measure. Rows in banks are local north, west shoreline east and east shoreline east. Interpolate between rows. Structures use footprint centers and full widths, with heights measured from the apron. Crate pairs are suggested cover centers. Route arrays give centerline guides. Fit smooth curves, turning radii, grades and stair landings in the engine. Check both directions with loaded vehicles.

For placement over this much ground, follow the sphere. Use the [atlas basis](../START-HERE.md) at X1. Let **U** be the unit normal, **E** the normalized derivative toward increasing longitude and **N** the normalized derivative toward increasing latitude. For local pair (e,n), let d = hypot(e,n). Use U at zero distance. Otherwise use direction U cos(d/R) + (e E + n N) sin(d/R) / d, then apply the sampled radius. Use a shared radial water datum for the lake. Confirm the road surface meets both ends of the deck. Avoid translating the full 640 m sheet onto a single flat plane.

Run `node draw.cjs` in this folder with Sharp available to regenerate the two diagrams. It samples route centerlines against the schematic shoreline, checks route widths against building rectangles and checks blade locations over water. These checks do not validate a terrain mesh, collision or vehicle handling.

## View studies

The letters match suggested viewpoints on the sheets. Paintings vary in lens, shoreline shape, pier count and building spacing. Use the plans for alignment. The upper panel of [the original study](../Crossings.webp) sets the visual direction.

### A • Basin from the south

Keep the bridge low against the water so the three suspended silhouettes remain distinct. The relay occupies one bank and the western approach bends into grassland.

![Looking north over the rapids toward the bridge, three blades and glacial headwall](basin.webp)

### B • Buoy verge

At eye level the amber rails should lead the player toward the working yard. Violet seed heads, pale granite and tire dust identify the west shore.

![A six-wheel truck entering the bridge from the Compact approach](buoyroad.webp)

### C • Hearth descent

The descending road frames the relay on the right. Test the fork with the HUD off. A driver should recognize the through road before reaching the first yard entrance.

![League freight truck rounding the sunlit eastern bend](hearth.webp)

### D • Loading yard

The hoist, loading shutters and flight cases show how stock arrives. Remove pallets as the depot empties while keeping the walkable route clear.

![Relay workers unloading freight after rain](yard.webp)

### E • Inspection walk

Compare the shadow under the deck with the warm stair lights at dusk. Leave views of the outlet between the piers.

![Grated maintenance walkway and stairs under the crossing](underpass.webp)

### F • Icehook trail

Use the foreground rock and pines to frame the reveal. Descending on foot should expose the dome, the loading court and then the bridge. Follow sheet 01 for the actual lake direction and trail position.

![Scouts descending through the rocky treeline toward the relay](icehook.webp)
