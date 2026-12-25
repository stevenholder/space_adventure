# Haven Station • the double comb

Look straight up from the port for a wide H. Two long banks of blue solar
collectors sit across the ends of a pale transverse spar. Gaps on either
side of the dock keep that silhouette legible when the whole station is
only a few dozen pixels wide. The spar runs through two machinery shoulders
to the rear spine. A stepped control lantern rises over the roof and a
banded heat exchanger hangs below the deck.

On the +Z approach, follow the amber lights along the shoulders to two
inward-pointing brackets. The cool line between them is the threshold.
The rear has vent shutters and tanks, with no matching light frame.

Three forward pads and two staggered aft pads leave a central walk between
04 and 05. Follow the painted lanes to the raised ARRIVALS lettering above
a sealed pressure door. Leave the wall bays on either side free for future
fronts. Hose reels and service cabinets belong at the sides. Roof ribs sit
in the ceiling recesses so even the edges of the opening keep all 14 m.
Use Haven Port's porcelain, marine blue, graphite and hoist ochre, with
warm work lamps and mint route lights.

The six removable panels carry a coast panorama until the fronts are built.
The hull stays visible from the ground. Exterior fittings end at 950 m and
interior fittings at 420 m. The deck simulation owns the first 1.5 m below
zero, with the underside solid starting there.

![From 1,500 m](reference/haven-station/approach.webp)
![The mouth](reference/haven-station/mouth.webp)
![The hangar](reference/haven-station/hangar.webp)

This is the station over the port. The training station new players start
on (`docs/ORBITAL-SCENES.md`) is another place.

## Offline review

From the repository root, regenerate the CC0 kit with
`blender -b --python art/tools/bpy/orbital.py`. After building the client,
run `godot --path client/godot --resolution 1280x720 --windowed -- -orbitalCapture /absolute/folder`
with the .NET editor. The review uses Haven's sky and lighting and the
space-login sphere in place of streamed terrain. It prints the instanced
mesh totals before saving the views. `-systemCapture` does the same for the sun,
the planets and the system chart.
