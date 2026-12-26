"""The post with a screen where one stores and takes out vehicles (docs/HANGARS.md). Blender 4.5, metres, Z up.
blender -b --python kiosk.py [-- Kiosk.blend]

It stands on its origin and faces +Y. The client writes on the glass, whose middle, size and
lean are in client/godot/Game/PortKiosk.cs; the box one walks against is 2.0 by 0.8 m
(server/internal/defs/haven_port.go, and `solids` of the stations in system.json).
"""
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import station_kit as kit
from station_kit import (box, tube, finish, export, finish_kit, ivory, steel, rim, ink, navy, brass, warm, mint, shape)

glass = finish('Board glass', '0c1a22', .22, .3)
amber = finish('Signal yellow', 'ffac26', .31, light=2.1)
LEAN, W, H, MID = -9, 1.72, 1.02, (0, .13, 1.6)


def on(x, y, z):
    """A point of the leaning head: x across, y out of the glass, z up it, from its middle."""
    a = math.radians(-LEAN)
    return MID[0]+x, MID[1]+y*math.cos(a)-z*math.sin(a), MID[2]+y*math.sin(a)+z*math.cos(a)


def part(x, y, z, w, d, h, color, bevel=0, cuts=1):
    box(*on(x, y, z), w, d, h, color, bevel, cuts, tilt=-LEAN)


# ---- foot --------------------------------------------------------------------
box(0, -.02, .05, 1.7, .74, .1, steel, .03, 2)
box(0, -.02, .115, 1.5, .56, .04, ink, .01)
for s in (-1, 1):
    for e in (-1, 1):
        box(.76*s, -.02+.28*e, .105, .08, .08, .03, rim, .008)
    # Two legs with a service duct between them.
    box(.55*s, -.1, .62, .2, .3, 1.02, navy, .035, 2)
    box(.55*s, .06, .62, .11, .03, .84, brass, .008)
    box(.55*s, .078, .3, .07, .012, .14, ink)
box(0, -.13, .62, .92, .16, .98, ivory, .03, 2)
box(0, -.043, .74, .62, .02, .5, steel, .01)
for k in range(5):
    box(0, -.03, .58+.075*k, .5, .02, .034, ink)
box(0, -.22, .6, .62, .03, .72, steel, .012)
for s in (-1, 1):
    tube([(.33*s, -.25, .16), (.33*s, -.25, .96)], .028, rim, 8)

# ---- head --------------------------------------------------------------------
part(0, -.13, 0, W+.24, .22, H+.24, navy, .05, 3)
part(0, -.03, 0, W+.14, .06, H+.14, ink, .02)
part(0, -.005, 0, W, .03, H, glass, .006)
for s in (-1, 1):
    part((W/2+.085)*s, -.01, 0, .07, .1, H+.2, ivory, .02, 2)
    part((W/2+.085)*s, .045, .3, .022, .014, .34, warm)
part(0, -.01, -H/2-.075, W+.24, .1, .07, ivory, .02, 2)
# The shelf with the keys, where a hand goes.
part(0, .11, -H/2-.14, 1.06, .28, .07, steel, .018, 2)
part(0, .115, -H/2-.1, .92, .2, .012, ink)
for k in range(8):
    part(-.38+.076*k, .115, -H/2-.092, .056, .1, .014, rim if k % 3 else brass, .004)
part(.36, .115, -H/2-.09, .12, .12, .02, mint, .006)
# A hood against the sun, with a lamp under its lip.
part(0, .06, H/2+.14, W+.34, .52, .07, ivory, .022, 2)
part(0, .305, H/2+.115, W+.3, .05, .08, brass, .012)
part(0, .15, H/2+.098, W-.2, .07, .018, warm)

# ---- sign --------------------------------------------------------------------
top = on(0, -.13, H/2+.17)
box(0, top[1], top[2]+.21, 1.62, .15, .4, navy, .04, 3)
for e in (-1, 1):
    box(0, top[1]+.078*e, top[2]+.21, 1.5, .012, .29, ink, .004)
for s in (-1, 1):
    box(.55*s, top[1], top[2]+.02, .1, .1, .12, steel)
    box(.88*s, top[1], top[2]+.21, .1, .19, .3, brass, .02)
    box(.88*s, top[1], top[2]+.4, .07, .1, .08, amber, .02, 2)

export('field', 'kiosk', 'Kiosk of a port: a screen for its pads and the vehicles stored there', (0, 0, 0))
kit.rows[-1]['source'] = 'tools/bpy/kiosk.py'
print('sign middle', top[1], top[2]+.21, 'glass', on(0, .012, 0))
finish_kit()
