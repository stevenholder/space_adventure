# Frontier freight fleet

Follow the [interplanetary implementation and playtesting plan](../INTERPLANETARY-SUPPLY-OPUS.md) for home shipments, orbital transfers and receipt at all six depots.

Continue the delivery at the [capital cargo aprons](../aprons/README.md). The [yard gallery](../aprons/index.html) follows receipt, storage and onward dispatch.

Open the [eight-stage gallery](index.html) locally. Pick a faction, move the slider and open either ship sheet full size. Each painting shows three views. Each companion plan shows the deck and transfer sections. The [station handoff](../interiors/README.md) governs cargo custody and pier placement. Names, ships, dimensions and procedures here are proposed for blockout. No runtime assets or economy changes are included.

| Route | Line freighter | Heavy shuttle | First art test |
| --- | --- | --- | --- |
| Compact · [Breakwater Watch](../interiors/CS-freight.webp) to Haven Lock | [Sounding](C-carrier.webp) · [plan](C-carrier-plan.webp) | [Breakbulk](C-ferry.webp) · [plan](C-ferry-plan.webp) | Follow the yellow skid beneath a tracked recovery vehicle. Pair the wheelhouse lamps with the ferry's blue nacelles. |
| League · [Kiln Crossing](../interiors/LS-freight.webp) to Red Trestle | [Iron Span](L-carrier.webp) · [plan](L-carrier-plan.webp) | [Anvil](L-ferry.webp) · [plan](L-ferry-plan.webp) | Follow the sealed pallet batch under the red trusses. Repeat the ochre corners on the landing blocks. |
| Assembly · [Canopy Vigil](../interiors/AS-freight.webp) to Rainwell | [Seedvault](A-carrier.webp) · [plan](A-carrier-plan.webp) | [Skimmer](A-ferry.webp) · [plan](A-ferry-plan.webp) | Read the folded survey ship against the green ribs. Keep the wing locks visible from the marshal's post. |

All factions can take any compatible load. Use the paintings for shapes, materials, crew and staging. Use the plans for hatch sizes, orientation and clearances. Keep painted weather effects on the planet. In orbit keep the transfer route enclosed, even where an illustration shows sky through a door.

## Build one working route first

Start with Sounding, the CS pier and Breakbulk. Use station-local metres with Y up, deck Y = 0 and +Z toward the ferry nose. X is +96 for CS and AS and −96 for LS. Use the same functional modules under the three shells. Measure the finished collision hull including fins, outboard engines and deployed doors.

1. **Load at home.** Use a compatible broadside dock. The freighter is 176 m along X by 28 m across Z. A1–A4 and B1–B4 sit at local X ±16, ±32, ±48 and ±64. Fill the outer positions first, alternating banks as mass permits. Leave midships empty. Eight footprints describe space only. Check mass, balance and available inventory before assignment. The bridge and drive occupy the ends. Route staff along a raised gallery outside the moving envelope.
2. **Mate at orbit.** Approach from negative Z with the keel parallel to X. Hold centre (X, −126), hatch (X, −112). Clamp, lock relative motion, extend the 8 m enclosed collar to Z −104, verify the seal and equalize. Open gates only on a clear route. The 8 m bridge cannot enclose a 24 m load alone. Keep both ends open during transfer.
3. **Unload.** Reserve the next bay through receiving. Slide the innermost occupied cradle parallel to X until centred at the hatch. Translate along +Z to −90. Keep a maximum 12 × 24 × 8 m load including restraints facing the hatch throughout. Its turning diameter is 26.83 m before margin. The painted turntable may rotate small pallets only. Keep a continuous 16 m wide × 10 m high opening with no permanent centre post. Stow gantries above it.
4. **Sort.** At −61 the tally clerk checks shipment ID and destination. Split sealed armor, ammunition and weapon crates into their designated stores. Keep tanks and folded ships on their cradles. A full warehouse leaves the next load on board. At −32 reserve the ferry lane and wait for release.
5. **Back in.** Bring the 36 × 44 m shuttle stern first from +Z to centre (X, 4), stern Z −18. Recess the pier's final 6 m from −24 to −18 for the full stern sweep plus clearance. End the fixed centre floor at the seal. Use retractable hardware at the joint. Keep the ground ramp folded. Clamp and seal before the loadmaster opens the stern and levels the threshold.
6. **Load the ferry.** Move one cradle or a rated pallet batch to Z −1 in the 16 × 34 m hold. This leaves 5 m at each end and 2 m each side for the maximum load. Lock restraints, clear workers, retract the plate, close and verify doors, release the collar and leave along +Z. Keep public shuttle P1 independent.
7. **Deliver.** At the reserved capital apron, settle on landing gear and unload toward the stern. For wheeled pallets try a 2 m deck rise over a 24 m horizontal ramp run. Test the hinge, breakover and approach with the actual wheels. Provide a level loading dock or platform lift for rigid cradles. Keep a further 24 m clear beyond the ramp. Hand vehicles to the yard, folded ships to commissioning and cases to controlled storage.
8. **Reconcile.** Confirm ground receipt once. Persist one custodian per item and one transfer ID across disconnects. On seal loss stop movement, keep gates clear of occupied thresholds and reconnect before recovery. Never spawn replacement cargo from a visual event. Preserve outbound raw freight and quartermaster permissions.

## Review gates

Animate clamps, seals, doors, gantries, sliding beds, restraints, gear and ramp separately. Give the pilot, loadmaster and pier marshal distinct positions outside the swept volume. Show a latched icon and audible confirmation alongside the lamp change. Test early release, a stopped load straddling the collar, an overweight vehicle, folded-wing clearance, simultaneous passenger traffic, an occupied apron and a repeated receipt. Validate each route in both directions before enabling it.

With Node and Sharp available in this folder run `node draw.cjs`, `node gallery.cjs` and `node check.cjs`. The checks exercise the gallery and decode the artwork. Ship physics, mass limits and collision still need playable tests.
