"""Overturned ferry above Reedmarket. Blender 4.5 -b -P art/tools/bpy/reed_hull.py.
The trestles are gameplay geometry from region.cjs. Their heads are at 5.2 m.
"""
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import frontier_kit as fk

fk.kit('reed')
fk.SOURCE = 'reed_hull.py'
shell = fk.paint('Chalk enamel', 'ab987c', tex='plate')
stripe = fk.paint('Ferry red', 'bd4925', tex='plate')
rib = fk.paint('Salvaged iron', '514439', tex='steel')
wood = fk.paint('Keel timber', 'ae793c', tex='timber')
lamp = fk.paint('Dock light', 'ffbc42')
# Keel and strakes follow a shallow elliptical section. The outermost rib
# pairs carry the fabric overhang beyond the last market stalls.
def arc(i):
    a = i*math.pi/12
    return 8*math.sin(a), 5.15+3.25*math.cos(a)

for i in range(-6, 6):
    y, z = arc(i)
    v, h = arc(i+1)
    tilt = math.degrees(math.atan2(h-z, v-y))
    for j in range(-1, 1):
        fk.box(13.5*j+6.75, (y+v)/2, (z+h)/2, 13.49, math.hypot(v-y, h-z)+.03,
               .14, stripe if i in (-5, 4) else shell, tilt=tilt)
    for x in range(-12, 13, 6):
        fk.bar((x, y*.985, z-.15), (x, v*.985, h-.15), .13, rib, 4)
fk.box(0, 0, 8.51, 27.4, .54, .36, wood)
for side in [-1, 1]:
    fk.box(0, 7.88*side, 5.13, 27.6, .36, .32, wood)
    fk.box(0, 4.6*side, 7.44, 27, .16, .24, wood)
    for x in range(-9, 10, 6):
        fk.bar((x, 4.6*side, 7.35), (x, 4.6*side, 4.5), .035, rib, 4)
        fk.box(x, 4.6*side, 4.44, 1.1, .45, .18, rib)
        fk.box(x, 4.6*side, 4.29, .98, .32, .14, lamp)
fk.export('hull', 'Reedmarket inverted ferry, segmented strakes, steel ribs and pendant lamps')
fk.done()
