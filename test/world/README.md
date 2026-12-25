# The test world

Haven's planet, terrain, rules and prices with other things standing on it: what
the tests need and Haven does not have (a raider camp and an armed outpost on
contested ground, a shooting range, nine kinds of wildlife, a bounty, one node of
every kind next to the landing). It is not in the server and no player sees it.

    SA_WORLD=../test/world go run ./cmd/server        # from server/
    node test/run-all.mjs t16                         # the runner does it by itself

In Go tests it is `testWorld(t)` (package server) or `defs.LoadWorld(os.DirFS(...))`.

`SA_WORLD` with a `/` in it names a folder. What the folder has (`zones/`,
`missions.json`, `wildlife.json`) replaces Haven's; the rest is Haven's own, so
the planet is still `haven`. Its data hash differs from a real host's, so the two
never meet in a mesh.

The ground is flat within 100 m of spawn and along Haven's roads, 46 m to each
side, so a straight line between any two sites here can be walked. Bearings are
from north (+z) towards east (+x), as the crow flies over the ground:

| Site | From spawn | Bearing |
|---|---:|---:|
| spawn (safe, 40 m): shop, starter board, bank, forge, a node of each kind | 0 m | |
| relay (safe, 40 m): dispatcher, workbench, bank | 107 m | 180° |
| range (contested): five targets | 110 m | -78° |
| camp (contested): three grunts, two gunners | 313 m | 120° |
| outpost (contested): two grunts, a gunner | 257 m | -120° |

`npc.mira` keeps the shop and `npc.quartermaster` the starter board, as on Haven.
