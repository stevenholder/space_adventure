"""What the three kits of the frontier share (docs/FRONTIER.md): struct.common.<piece>.
Blender 4.5 -b --python art/tools/bpy/frontier_common.py
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import frontier_kit as fk
from frontier_kit import box, block, face, fine, paint, prism, sides

fk.kit('common')
stone = paint('Barrier concrete', 'c4bdae', tex='concrete', span=3)
wood = paint('Pallet timber', 'b98f5c', tex='timber')
dark = paint('Case graphite', '4a4f55', tex='steel')
olive = paint('Case shell', '8a8a74', .75, .1, tex='plate', span=6)
pale = paint('Crate shell', 'cfc8b6', .8, .1, tex='plate', span=6)
strap = paint('Load strap', 'd98324', .8)
net = paint('Tarpaulin', '6f7567', tex='cloth')
white = paint('Stencil white', 'ece7da', .7)


def pallet(x, y, z, turn=0):
    """1.2 x 1.2 x 0.15: boards on three runners."""
    r = fk._turned(turn)
    for i in range(5):
        p = r @ fk.Vector((0, (i-2)*.26, 0))
        box(x+p.x, y+p.y, z+.13, 1.2, .2, .04, wood, turn)
    for k in (-1, 0, 1):
        p = r @ fk.Vector((k*.52, 0, 0))
        box(x+p.x, y+p.y, z+.055, .12, 1.2, .11, wood, turn)


def case(x, y, z, w, d, h, color, turn=0):
    """A transport case: shell, graphite corners, two latches on its front."""
    r = fk._turned(turn)
    box(x, y, z+h/2, w-.04, d-.04, h-.04, color, turn, bevel=.03)
    for a in sides:
        for b in sides:
            p = r @ fk.Vector((a*(w/2-.05), b*(d/2-.05), 0))
            box(x+p.x, y+p.y, z+h/2, .1, .1, h, dark, turn)
    for q in (.03, h-.03):
        box(x, y, z+q, w, d, .06, dark, turn)
    with fine():
        for a in sides:
            p = r @ fk.Vector((a*w*.24, d/2, 0))
            box(x+p.x, y+p.y, z+h*.62, .1, .05, .16, strap, turn)


# A road barrier, 2 m: low cover.
prism([(-1, -.32), (1, -.32), (1, .32), (-1, .32)], 0, .16, stone)
fk.tier(0, 0, .16, .4, 2, .64, 2, .34, stone, hard=False)
fk.tier(0, 0, .4, 1.1, 2, .34, 2, .2, stone, hard=False)
fk.solid(0, 0, .2, 2, .64, .4)
fk.solid(0, 0, .75, 2, .3, .7)
with fine():
    for k in sides:
        for i in (-.6, 0, .6):
            box(i, k*.165, .72, .3, .02, .14, strap, turn=0 if k > 0 else 180, tilt=-k*0)
        box(k*.55, 0, .06, .3, .66, .1, dark)
fk.export('barrier', 'Concrete road barrier, 2 m, low cover')

# A pallet of supplies: what a convoy carries and a depot stores. 1.2 x 1.2 x 1.25.
pallet(0, 0, 0)
case(-.29, .29, .15, .56, .56, .55, olive)
case(.29, .29, .15, .56, .56, .55, pale)
case(0, -.29, .15, 1.14, .56, .55, olive, 180)
case(0, .02, .7, 1.14, 1.1, .5, pale)
with fine():
    for x in (-.36, .36):
        box(x, .02, 1.215, .05, 1.16, .02, strap)
        for k in sides:
            box(x, .02+k*.565, .68, .05, .02, 1.07, strap)
fk.solid(0, 0, .61, 1.2, 1.2, 1.22)
fk.export('pallet', 'A pallet of supplies: four strapped cases')

# Stacked crates: full cover, 2.4 x 1.3 x 2.0.
for x, y, z, w, d, h, c, t in [(-.62, 0, 0, 1.1, 1.1, 1, pale, 3), (.6, .02, 0, 1.1, 1.15, 1, olive, -4), (-.5, 0, 1, 1.2, 1.05, .95, olive, -2), (.68, 0, 1, .95, .95, .95, pale, 7)]:
    case(x, y, z, w, d, h, c, t)
fk.solid(0, 0, .98, 2.4, 1.2, 1.96)
fk.export('crates', 'Stacked transport crates, full cover')

# A supply shed, 20 x 14, and the example of how a work building is made: a truck bay and a door on
# the front, one at the back; a loft over the racks, a flight outside to the roof. The bay's screen
# and the racks keep any one spot from seeing every way in.
wall = paint('Shed panel', 'b9b3a4', tex='plate')
lining = paint('Shed lining', '8f938c', .8, .1, tex='plate', span=6)
ground = paint('Shed floor', '8d8a83', tex='slabs')
roof = paint('Shed roof', '9a978f', tex='concrete')
metal = paint('Shed steel', '555b60', tex='steel')
yellow = paint('Handrail ochre', 'd99a2b', .5, .1)
shut = paint('Roller shutter', 'a9a99f', tex='ribs')
grate = paint('Loft plate', '6c6f70', tex='tread')
lamp = paint('Work light', 'ffd79a', .4, light=4)
fk.FRAME.update(color=metal, glow=lamp)
fk.footing(-10, -7, 10, 7, roof, ground)
fk.room(0, 0, 20, 14, 0, 5.4, wall, lining, t=.3,
        north=[fk.bay(4, shutter=shut), fk.door(-7, leaf=metal), fk.window(-2.6, 2.4)],     # `at` runs right as seen from outside
        south=[fk.door(-6, leaf=metal), fk.window(2, 2.4), fk.window(6, 2.4, sill=3.3, h=1)],
        east=[fk.window(-3, 2, sill=3.3, h=1), fk.window(3, 2, sill=3.3, h=1)], west=[fk.window(3, 2)])
fk.slab(-10, -7, 10, 7, 5.7, roof, .3, lining)
fk.parapet(-10, -7, 10, 7, 5.7, wall, cap=metal, gaps=[('e', -6.7, -5)])
fk.slab(0, -6.7, 9.7, -1, 2.8, grate, .16, metal)                     # the loft
fk.rail([(1.7, -1), (9.7, -1)], 2.8, yellow)
fk.rail([(0, -1), (0, -6.7)], 2.8, yellow)
fk.stairs(.85, 3.1, fk.FLOOR, 2.8, 180, metal, hand=yellow, step=grate)
for i in (3.3, 6.5):
    block(i, -1.2, 0, 2.7, .2, .2, metal)
hx, hy = fk.stairs(10.9, 3, 0, 5.7, 180, metal, hand=yellow, rails='l', step=grate)      # to the roof
fk.slab(10, hy-1.8, 11.7, hy, 5.7, grate, .16, metal)
fk.rail([(11.65, hy), (11.65, hy-1.75), (10, hy-1.75)], 5.7, yellow)
for y in (hy-.2, hy-1.6):
    block(11.5, y, -1, 5.6, .16, .16, metal)
block(-.5, 3.55, 0, 5.4, .25, 6.6, lining)                            # beside the truck
block(-.5, -3.2, 0, 2.6, .25, 3.2, lining)
for x, y, t in [(-8.3, 1.5, 90), (3, -4.4, 0), (6.2, -4.4, 0)]:      # racks
    r = fk._turned(t)
    for k in sides:
        for j in sides:
            p = r @ fk.Vector((k*1.25, j*.5, 0))
            box(x+p.x, y+p.y, 1.2, .1, .1, 2.24, metal, t)
    for z in (.2, 1.15, 2.1):
        box(x, y, z, 2.6, 1.1, .08, yellow, t)
    with fine():
        for i, z in ((-.6, .24), (.55, .24), (0, 1.19)):
            p = r @ fk.Vector((i, 0, 0))
            case(x+p.x, y+p.y, z, 1, .9, .7, olive if i < 0 else pale, t)
    fk.solid(x, y, 1.15, 2.7, 1.1, 2.1, t)
for x, y in [(-3.2, -4), (-3.2, -2)]:
    case(x, y, .08, 1.2, 1.2, 1.9, olive)
    fk.solid(x, y, 1.03, 1.2, 1.2, 1.9)
case(.6, -2.7, 2.8, 1, 1.3, 1.2, pale)
fk.solid(.6, -2.7, 3.4, 1, 1.3, 1.2)
with fine():
    for x in (-5, 5):
        for y in (-3, 3):
            box(x, y, 5.32, 1.8, .3, .1, lamp)
    block(-2, -3, 5.7, 6.7, 2.2, 1.6, metal, bevel=.05)
fk.solid(-2, -3, 6.2, 2.2, 1.6, 1)
fk.point('bay', -4, 3, .08)
fk.point('door', 7, 6.85, .08)
fk.point('door.2', -6, -6.85, .08, 180)
fk.point('stock.1', -5.6, -2.4, .08)
fk.point('stock.2', -5.6, -4.2, .08)
fk.point('work.1', 7.6, 2, .08, 90)
fk.point('post.1', 6, 7.8, 0)
fk.point('capture', -1.2, -5.4, .08)
fk.point('roof', 4, 2, 5.7)
fk.export('shed', 'Supply shed with a truck bay, a loft and a way to the roof')

fk.done()
