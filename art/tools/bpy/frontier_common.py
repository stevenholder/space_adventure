"""What the three kits of the frontier share (docs/FRONTIER.md): struct.common.<piece>. The field kit
of the crossings and the road bridges is below the shed.
Blender 4.5 -b --python art/tools/bpy/frontier_common.py -- [piece ...]      (all, or the first four and those named)
"""
import contextlib
import math
import random
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import frontier_kit as fk
from frontier_kit import Vector, bar, bay, block, box, door, face, fine, lathe, letters, paint, prism, rail, sides, slab, solid, stairs, tier, window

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


# ==== the field kit ==========================================================================================
# What stands at a crossing belongs to nobody: weathered concrete, graphite steel, ochre rails, field canvas.

concrete = paint('Field concrete', 'aaa496', tex='concrete')
old = paint('Weathered concrete', '8b867a', tex='concrete')
deckc = paint('Bridge deck', '8d897f', tex='slabs')
iron = paint('Bridge steel', '474d50', tex='steel', metal=.6)
rusty = paint('Rusted steel', '7a4a31', tex='steel', metal=.4)
burnt = paint('Burnt steel', '3a3431', tex='steel', metal=.3)
plate = paint('Field plate', 'c9c3b3', tex='plate', metal=.3)
drab = paint('Field drab', '77785f', tex='plate', metal=.2)
canvas = paint('Field canvas', '8d8a68', tex='cloth')
sand = paint('Sandbag cloth', 'a99a78', tex='cloth', span=1)
bank = paint('Earth bank', '7d6a48', tex='tarmac', span=4, bump=3.)
plank = paint('Weathered plank', '9a8263', tex='timber')
log = paint('Trestle timber', '7d6549', tex='timber')
rope = paint('Hemp rope', 'b9a27a', .95)
wire = paint('Steel rope', '5b6064', .5, .6)
ochre = paint('Field ochre', 'd59628', tex='steel', metal=.2)
black = paint('Tyre black', '23262a', .9)
line = paint('Road paint', 'dcd5c3', .75)
red = paint('Warning red', 'b8432c', .6)
amber = paint('Amber lamp', 'ffb347', .3, light=5)
shell = paint('Radome shell', 'e4e2d8', .5, .05)
glass = paint('Dusty glass', '3b4a50', .15, .4)
screen = paint('Set screen', '79d3dc', .3, light=1.5)
PIECES = {}


def piece(text, name=None, **more):
    def put(f):
        PIECES[name or f.__name__.rstrip('_')] = (f, text, more)
        return f
    return put


def beam(a, b, w, h, c=iron, turn=0., hard=False):
    """A square bar from a to b, w wide and h deep. turn: which way an upright one looks."""
    a, b = Vector(a), Vector(b)
    v = b-a
    flat = math.hypot(v.x, v.y)
    if flat > 1e-4:
        turn = math.degrees(math.atan2(v.x, v.y))
    box(*((a+b)/2), w, v.length, h, c, turn, math.degrees(math.atan2(v.z, flat)), hard=hard)


def girder(x, y0, y1, z, deep, wide=.45, c=iron):
    """A plate girder along Y under z: web and two flanges."""
    y, l = (y0+y1)/2, y1-y0
    box(x, y, z-deep/2, .06, l, deep, c)
    box(x, y, z-.04, wide, l, .08, c)
    box(x, y, z-deep+.04, wide, l, .08, c)


def post_lamp(x, y, z, turn=0):
    """A caged amber lamp on a short bracket."""
    n = fk._turned(turn) @ Vector((0, 1, 0))
    with fine():
        beam((x, y, z), Vector((x, y, z))+n*.32, .06, .06, iron)
        box(x+n.x*.32, y+n.y*.32, z-.03, .24, .24, .06, iron, turn)
        box(x+n.x*.32, y+n.y*.32, z-.33, .22, .22, .05, iron, turn)
    box(x+n.x*.32, y+n.y*.32, z-.18, .15, .15, .26, amber, turn)


# ---- bridges of the roads ------------------------------------------------------------------------------------
# A bridge runs along Y with its deck at z 0; the server lays spans of 8 m end to end between two ends, and
# stands piers under every third (server/internal/defs/bridges.go). Clear width is in the name.

SPAN, KERB = 8., .4


def parapet(x, y0, y1, w=KERB):
    """What stops a truck: a concrete kerb and a steel rail on it, 1.1 m. x: its middle."""
    y, l, s = (y0+y1)/2, y1-y0, 1 if x > 0 else -1
    fk.tier(x, y, 0, .62, w, l, w-.12, l, concrete, dx=s*.03, hard=False)
    box(x+s*.02, y, 1.02, .16, l, .16, ochre)
    box(x+s*.02, y, .78, .08, l, .08, iron)
    with fine():
        n = max(1, round(l/2))
        for i in range(n):
            q = y0+l*(i+.5)/n
            box(x+s*.02, q, .8, .12, .16, .4, iron)
            box(x-s*(w/2-.02), q, .3, .05, .3, .12, ochre if i % 2 else concrete)
    solid(x, y, .52, w, l, 1.16)


def carriageway(w, y0, y1, under=.4):
    """The deck, its kerbs and its paint."""
    y, l, wide = (y0+y1)/2, y1-y0, w+2*KERB
    box(0, y, -under/2, wide, l, under, deckc)
    solid(0, y, -under/2, wide, l+.06, under)
    for s in sides:
        box(s*(wide/2+.04), y, -under/2-.03, .12, l, under+.12, concrete)
        parapet(s*(w/2+KERB/2), y0, y1)
        with fine():
            if w >= 7:
                fk.face([(s*(w/2-.35)-.06, y0, .012), (s*(w/2-.35)+.06, y0, .012), (s*(w/2-.35)+.06, y1, .012), (s*(w/2-.35)-.06, y1, .012)], line, (0, 0, 1))
    if w >= 7:
        with fine():
            fk.face([(-.07, y0+l*.22, .012), (.07, y0+l*.22, .012), (.07, y1-l*.22, .012), (-.07, y1-l*.22, .012)], ochre, (0, 0, 1))
    with fine():
        for s in sides:                                       # drains and the joint
            box(s*(w/2-.12), y, .008, .18, .5, .02, iron)
        box(0, y0+.05, .006, w, .1, .016, iron)


def spans(w):
    n = {12: 5, 7: 3, 5: 2}[w]
    pitch = (w-1.4)/(n-1)

    def span():
        carriageway(w, -SPAN/2, SPAN/2)
        for i in range(n):
            girder(-(w-1.4)/2+pitch*i, -SPAN/2, SPAN/2, -.4, 1.15)
        with fine():
            for y in (-SPAN/4, SPAN/4):
                for i in range(n-1):
                    x = -(w-1.4)/2+pitch*i
                    beam((x, y, -.65), (x+pitch, y, -1.35), .09, .09, iron)
                    beam((x, y, -1.35), (x+pitch, y, -.65), .09, .09, iron)
            for s in sides:
                fk.pipe([(s*(w/2+.15), -SPAN/2, -.62), (s*(w/2+.15), SPAN/2, -.62)], .09, ochre if s > 0 else iron, 6)

    def truss():
        carriageway(w, -SPAN/2, SPAN/2)
        deep, x = 4.4, w/2-.3
        for s in sides:
            for z in (-.62, -deep):
                box(s*x, 0, z, .42, SPAN, .42, iron)
            for a, b in ((-1, 0), (1, 0)):
                beam((s*x, a*SPAN/2, -.7), (s*x, b, -deep+.1), .26, .26, iron)
            box(s*x, 0, -deep/2-.3, .2, .2, deep-.7, iron)
            box(s*x, SPAN/2-.1, -deep/2-.3, .2, .2, deep-.7, iron)
            with fine():
                for y in (0, SPAN/2-.1):
                    box(s*x, y, -deep+.1, .5, .7, .6, iron)
        for y in (-SPAN/4, SPAN/4):
            beam((-x, y, -.62), (x, y, -.62), .24, .4, iron)
        beam((-x, SPAN/2-.1, -deep), (x, SPAN/2-.1, -deep), .22, .22, iron)
        with fine():
            beam((-x, -SPAN/2, -deep), (x, SPAN/2, -deep), .14, .14, iron)
            beam((x, -SPAN/2, -deep), (-x, SPAN/2, -deep), .14, .14, iron)
            beam((-x, 0, -.8), (x, 0, -deep+.2), .12, .12, iron)
            beam((x, 0, -.8), (-x, 0, -deep+.2), .12, .12, iron)

    def pier():
        """The head: a beam under the girders, its shaft down to 8 m. Its origin is the girders' foot."""
        wide = w+.6
        fk.prism([(-wide/2, -.75), (wide/2, -.75), (wide/2, .75), (-wide/2, .75)], -.55, -.1, concrete)
        pts = [(-wide/2, -.55), (wide/2, -.55), (w*.3+.3, -1.5), (-w*.3-.3, -1.5)]
        for s in sides:
            face([(x, s*.75, z) for x, z in pts], concrete, (0, s, 0))
            face([(s*wide/2, -.75, -.55), (s*wide/2, .75, -.55), (s*(w*.3+.3), .75, -1.5), (s*(w*.3+.3), -.75, -1.5)], concrete, (s, 0, -1))
        solid(0, 0, -.8, wide, 1.5, 1.4)
        shaft(-1.5, -8)
        for i in range(n):
            x = -(w-1.4)/2+pitch*i
            box(x, 0, -.05, .5, .6, .12, iron)
        with fine():
            box(0, .78, -2.4, .5, .06, .7, ochre)
            for z in (-3.5, -5.5):
                for s in sides:
                    box(s*(w*.3+.02), 0, z, .1, 1.9, .14, old)

    def shaft(z0=0., z1=-8.):
        x, y = w*.3+.3, .85                                  # a pier with cut-water ends
        out = [(-x, -y+.4), (-x+.4, -y), (x-.4, -y), (x, -y+.4), (x, y-.4), (x-.4, y), (-x+.4, y), (-x, y-.4)]
        fk.prism(out, z1, z0, concrete)
        solid(0, 0, (z0+z1)/2, 2*x, 2*y, z0-z1)

    def post():
        shaft()
        with fine():
            box(0, 0, -.06, w*.6+.8, 1.9, .16, old)

    def end():
        """The abutment: 0 is where the first span begins, the land is towards -Y."""
        wide = w+2*KERB
        box(0, -1.6, -.2, wide, 3.2, .4, deckc)                         # the approach, and its toe into the ground
        solid(0, -1.6, -.2, wide, 3.2, .4)
        toe, t = 4., math.degrees(math.atan2(.8, 4.))
        long = math.hypot(toe, .8)
        c = Vector((0, -3.2-toe/2, -.4))-Vector((0, -math.sin(math.radians(t)), math.cos(math.radians(t))))*.2
        box(*c, w+.2, long, .4, deckc, 0, t)
        solid(*c, w+.2, long, .4, 0, t)
        fk.block(0, -.35, -9, -.4, wide+.4, 1.1, concrete)              # the wall that the girders sit on
        box(0, .32, -1.75, wide+.2, .9, .3, concrete, hard=True)
        for s in sides:                                                # wing walls, falling back into the bank
            x = s*(wide/2+.02)
            for a, b in ((x-.2, x+.2),):
                pts = [(-.8, 0.), (-3.4, 0.), (-7.2, -1.9), (-7.2, -6), (-.8, -9)]
                for q, o in ((a, -1), (b, 1)):
                    face([(q, y, z) for y, z in pts], concrete, (o, 0, 0))
                face([(a, -.8, 0), (b, -.8, 0), (b, -3.4, 0), (a, -3.4, 0)], concrete, (0, 0, 1))
                face([(a, -3.4, 0), (b, -3.4, 0), (b, -7.2, -1.9), (a, -7.2, -1.9)], concrete, (0, -.4, 1))
                face([(a, -7.2, -1.9), (b, -7.2, -1.9), (b, -7.2, -6), (a, -7.2, -6)], concrete, (0, -1, 0))
            solid(x, -2.1, -3, .4, 2.6, 6)
            solid(x, -5.3, -4.2, .4, 3.8, 4.4)
            parapet(s*(w/2+KERB/2), -2.2, 0)
            fk.tier(s*(w/2+KERB/2+.02), -2.75, -.2, 1.5, .62, 1.1, .5, .95, concrete, hard=False)      # the end post
            solid(s*(w/2+KERB/2+.02), -2.75, .65, .52, 1.05, 1.7)
            with fine():
                box(s*(w/2+KERB/2+.02), -2.75, 1.53, .6, 1.05, .1, ochre)
                box(s*(w/2+KERB/2+.02), -3.28, 1.05, .3, .06, .4, amber)
                box(s*(w/2+KERB/2+.02), -3.29, .6, .5, .05, .16, red)

    piece(f'Road bridge, {w} m clear: 8 m of deck on plate girders, with rails that stop a truck', f'bridge{w}')(span)
    if w > 5:
        piece(f'Road bridge over a gorge, {w} m clear: 8 m of deck on a steel truss', f'truss{w}')(truss)
    piece(f'Head of a pier under a bridge of {w} m, with 8 m of its shaft', f'pier{w}')(pier)
    piece(f'Shaft of a pier under a bridge of {w} m, 8 m more', f'shaft{w}')(post)
    piece(f'Abutment of a bridge of {w} m, with its approach and wing walls', f'end{w}')(end)


for w_ in (12, 7, 5):
    spans(w_)


@piece('Bridge and road rail that stops a truck, 4 m')
def guardrail():
    for y in (-1, 1):
        box(y, 0, .35, .14, .16, 1.3, iron)
        with fine():
            box(y, .1, .78, .2, .12, .3, iron)
    for z, h in ((.78, .3),):
        box(0, .17, z, 4, .05, h, plate)
        box(0, .2, z+.08, 4, .07, .05, plate)
        box(0, .2, z-.08, 4, .07, .05, plate)
    with fine():
        for x in (-1.6, 0, 1.6):
            box(x, .24, .78, .12, .03, .12, red if x else ochre)
    solid(0, .08, .5, 4, .3, 1)


# ---- footbridges ------------------------------------------------------------------------------------------------

def boards(w, y0, y1, c=plank, pitch=.4, seed=3):
    rng = random.Random(seed)
    n = round((y1-y0)/pitch)
    for i in range(n):
        y = y0+(i+.5)*(y1-y0)/n
        box(rng.uniform(-.05, .05), y, -.035-rng.random()*.012, w+rng.uniform(-.05, .1), (y1-y0)/n-.03, .07, c, rng.uniform(-1, 1))


@piece('Timber footbridge, 4 m, 2.5 m clear')
def walk():
    boards(2.7, -2, 2)
    for x in (-1.1, 0, 1.1):
        box(x, 0, -.2, .2, 4, .28, log)
    solid(0, 0, -.12, 2.75, 4.04, .24)
    for s in sides:
        for z, h in ((1.05, .12), (.58, .1)):
            box(s*1.33, 0, z, .1, 4, h, log)
        with fine():
            for y in (-1.95, 0, 1.95):
                box(s*1.38, y, .42, .12, .12, 1.4, log)
            beam((s*1.38, -1.9, .02), (s*1.38, 0, 1.), .07, .1, log)
        solid(s*1.34, 0, .55, .14, 4.02, 1.1)


@piece('Trestle under a timber footbridge, 4 m high; one stands on the other')
def trestle():
    for s in sides:
        box(s*1.15, 0, -2, .26, .26, 4, log)
        solid(s*1.15, 0, -2, .3, .3, 4)
    box(0, 0, -.14, 3, .3, .28, log)
    box(0, .16, -2.1, 2.7, .1, .2, log)
    with fine():
        beam((-1.15, .17, -3.9), (1.15, .17, -.3), .1, .18, log)
        beam((1.15, -.17, -3.9), (-1.15, -.17, -.3), .1, .18, log)
        for s in sides:
            box(s*1.15, 0, -2.1, .34, .34, .12, iron)


@piece('End of a timber footbridge: a sill in the bank and its posts')
def walk_end():
    """0 is where the first span begins, the land is towards -Y."""
    t = math.degrees(math.atan2(.95, 3.2))
    box(0, -.6, -.12, 2.7, 1.2, .24, plank, hard=True)
    c = Vector((0, -2.75, -.475))-Vector((0, -math.sin(math.radians(t)), math.cos(math.radians(t))))*.12
    box(*c, 2.7, 3.34, .24, plank, 0, t, hard=True)
    fk.block(0, -.3, -3.6, -.24, 3.4, .5, old)
    for s in sides:
        box(s*1.4, -.15, .3, .24, .24, 1.9, log)
        solid(s*1.4, -.15, .6, .26, .26, 1.3)
        with fine():
            box(s*1.4, -.15, 1.27, .3, .3, .06, iron)
            box(s*1.4, -.28, 1., .12, .03, .2, amber if s > 0 else ochre)
            beam((s*1.4, -.2, .9), (s*1.6, -1.7, -.4), .12, .12, log)


@piece('Rope bridge over a gorge, 4 m of its deck, 2.5 m clear')
def ropewalk():
    boards(2.6, -2, 2, pitch=.5, seed=5)
    for s in sides:
        for x in (.45, 1.2):
            bar((s*x, -2, -.12), (s*x, 2, -.12), .05, wire, 6)
        bar((s*1.36, -2, 1.1), (s*1.36, 2, 1.1), .055, wire, 6)
        with fine():
            for z in (.4, .75):
                bar((s*1.35, -2, z), (s*1.35, 2, z), .02, rope, 4)
            for i in range(4):
                y = -1.75+i
                bar((s*1.36, y, 1.1), (s*1.3, y, -.1), .022, rope, 4)
        solid(s*1.36, 0, .55, .12, 4.02, 1.1)
    with fine():
        for y in (-1.5, .5):
            box(0, y, -.16, 2.9, .14, .1, log)
    solid(0, 0, -.1, 2.75, 4.04, .2)


@piece('Head of a rope bridge: two masts, their anchors in the rock and a sill')
def ropewalk_end():
    """0 is where the deck begins, the land is towards -Y."""
    t = math.degrees(math.atan2(.95, 3.2))
    box(0, -.8, -.15, 2.7, 1.6, .3, plank, hard=True)
    c = Vector((0, -3.15, -.475))-Vector((0, -math.sin(math.radians(t)), math.cos(math.radians(t))))*.12
    box(*c, 2.7, 3.34, .24, plank, 0, t, hard=True)
    fk.block(0, -.7, -5, -.3, 4.6, 1.5, old)
    for s in sides:
        fk.tier(s*1.75, -.7, -.35, 3.6, .5, .5, .34, .34, log, dy=-.12, hard=False)
        solid(s*1.75, -.75, 1.6, .44, .46, 4)
        fk.block(s*3.3, -6.2, -1.2, .4, 1, 1.3, old)
        for z, r in ((3.45, .06),):
            bar((s*1.72, -.8, z), (s*3.3, -6.2, .35), r, wire, 6)
            bar((s*1.72, -.8, z), (s*1.42, 5.8, 1.12), r, wire, 6)
        bar((s*1.4, -.6, 1.1), (s*3.2, -5.9, .3), .05, wire, 6)
        with fine():
            for y, z in ((1.5, 2.62), (3.2, 1.98)):
                bar((s*1.6, y, z), (s*1.37, y, 1.1), .025, rope, 4)
            box(s*1.74, -.78, 3.45, .5, .5, .16, iron)
            box(s*3.3, -6.2, .45, .5, .5, .12, iron)
    beam((-1.8, -.8, 3.25), (1.8, -.8, 3.25), .22, .3, log)
    with fine():
        post_lamp(0, -.95, 3.1, 180)


# ==== Stillwater ===============================================================================================
# docs/visual/frontier/stillwater: a bridge of five spans of 30 m, its walk under the south edge, the relay on
# the east bank and three blades of stone over the lake. With the span turned 90 its left side (-X) is south.

slate = paint('Blade slate', '4d565d', tex='rock', span=34, bump=2.)
slate2 = paint('Blade slate, broken', '3f474d', tex='rock', span=23, bump=2.)
prefab = paint('Prefab panel', 'd8d3c5', tex='plate', metal=.15)
prefab2 = paint('Prefab panel, shaded', 'b5b0a2', tex='plate', metal=.15)
inside = paint('Prefab lining', '9a9a8e', .8, .1, tex='plate', span=6)
yard = paint('Prefab floor', '8b877d', tex='slabs')
tread = paint('Walkway tread', '666b6d', tex='tread')
moss = paint('Tide line', '5a6a3c', tex='concrete')
seam = paint('Radome seam', '9c9c93', .6, .1)
WALK = -3.4                             # the inspection walk under the deck


def grating(x0, y0, x1, y1, z, t=.14):
    slab(x0, y0, x1, y1, z, tread, t, iron)


@piece('Stillwater bridge: a span of 30 m on deep girders, with the inspection walk under its left edge')
def bridge_still():
    w, l, wide = 12, 30, 12.8
    box(0, 0, -.22, wide, l, .44, deckc)
    solid(0, 0, -.22, wide, l+.06, .44)
    for s in sides:
        with fine():
            fk.face([(s*5.6-.07, -15, .012), (s*5.6+.07, -15, .012), (s*5.6+.07, 15, .012), (s*5.6-.07, 15, .012)], line, (0, 0, 1))
        fk.tier(s*6.2, 0, 0, .62, .4, l, .28, l, concrete, dx=s*.03, hard=False)
        box(s*6.46, 0, -.2, .12, l, .62, concrete)
        for z, h in ((1.08, .14), (.82, .07)):
            box(s*6.24, 0, z, h, l, h, ochre)
        solid(s*6.2, 0, .55, .4, l, 1.2)
        with fine():
            for i in range(15):
                y = -14+2*i
                box(s*6.24, y, .85, .1, .14, .46, ochre)
                box(s*6.0, y, .3, .04, .34, .12, ochre if i % 2 else red)
            for y in (-10, 0, 10):
                box(s*5.86, y, .008, .2, .6, .02, iron)
    with fine():
        for i in range(5):                                              # the middle: two amber lines, broken between spans
            for x in (-.14, .14):
                y = -12+6*i
                fk.face([(x-.05, y-2, .012), (x+.05, y-2, .012), (x+.05, y+2, .012), (x-.05, y+2, .012)], ochre, (0, 0, 1))
        for y in (-14.9, 14.9):
            box(0, y, .006, w, .16, .02, iron)
        rng = random.Random(4)                                          # patches where the deck was mended
        for i in range(7):
            x, y, a, b = rng.uniform(-4.5, 4.5), rng.uniform(-12, 12), rng.uniform(.8, 2.2), rng.uniform(.8, 3.)
            fk.face([(x-a/2, y-b/2, .007), (x+a/2, y-b/2, .007), (x+a/2, y+b/2, .007), (x-a/2, y+b/2, .007)], old, (0, 0, 1))
    xs = (-3.7, -.8, 2.1, 5.2)
    n = 10
    for x in xs:                                                        # girders, deeper over the piers
        def deep(y):
            return 1.15+1.0*max(0, (abs(y)-7)/8)**2
        for i in range(n):
            a, b = -15+30*i/n, -15+30*(i+1)/n
            for q, o in ((x-.035, -1), (x+.035, 1)):
                face([(q, a, -.44), (q, b, -.44), (q, b, -.44-deep(b)), (q, a, -.44-deep(a))], iron, (o, 0, 0))
            beam((x, a, -.44-deep(a)), (x, b, -.44-deep(b)), .5, .09, iron)
        box(x, 0, -.49, .5, l, .1, iron)
        solid(x, 0, -1, .3, l, 1.1)
        with fine():
            for i in range(1, n):
                y = -15+30*i/n
                for s in sides:
                    box(x+s*.12, y, -.44-deep(y)/2, .18, .05, deep(y)-.12, iron)
    for i in range(6):                                                  # cross frames
        y = -12.5+5*i
        for a, b in zip(xs, xs[1:]):
            box((a+b)/2, y, -.75, b-a, .12, .3, iron)
            with fine():
                beam((a, y, -.7), (b, y, -1.5), .1, .1, iron)
                beam((b, y, -.7), (a, y, -1.5), .1, .1, iron)
    # The walk: 2.5 m of grating on brackets, half of it outside the deck.
    x0, x1 = -7.05, -4.45
    grating(x0, -15, x1, 15, WALK)
    for y in range(-14, 15, 4):
        for x in (x0+.12, x1-.12):
            beam((x, y, WALK-.1), (x, y, -.45 if x > -6.4 else -.4), .1, .1, iron)
        box((x0+x1)/2, y, WALK-.24, x1-x0, .14, .2, iron)
        beam((x0+.1, y, -.36), (-6.4, y, -.36), .12, .16, iron)
        with fine():
            beam((x1-.1, y, WALK+.1), (-3.75, y, -1.45), .08, .08, iron)
    fk.rail([(x0+.05, -15), (x0+.05, 15)], WALK, ochre)
    fk.rail([(x1-.05, -15), (x1-.05, 15)], WALK, ochre, hard=False)
    solid(x1-.05, 0, WALK+.55, .1, l, 1.1)
    with fine():
        for k, (z, r) in enumerate(((-1.0, .09), (-1.24, .07), (-1.42, .05))):
            fk.pipe([(-4.0, -15, z), (-4.0, 15, z)], r, (iron, ochre, wire)[k], 6)
        for y in (-13.5, -10.5, -7.5, 7.5, 10.5, 13.5):
            box(-4.0, y, -1.2, .1, .1, .7, iron)
    for y in (-10, 0, 10):
        post_lamp(-4.0, y, -.9, 270)


@piece('Pier of the Stillwater bridge, from the girders to the bed')
def bridge_still_pier():
    """0 is the deck above it; the bed is 12 to 13 m down."""
    top, x, y = -2.62, 4.0, 1.25
    c = 1.4                                                             # which way the head stands off the walk
    def out(k, n):
        return [(c-x-k+n, -y-k), (c+x+k-n, -y-k), (c+x+k, -y-k+n), (c+x+k, y+k-n), (c+x+k-n, y+k), (c-x-k+n, y+k), (c-x-k, y+k-n), (c-x-k, -y-k+n)]
    lo, hi = out(.7, .8), out(0, .5)
    for z0, z1, a, b, col in ((-14, -5.2, out(1.3, 1.), lo, concrete), (-5.2, top, lo, hi, concrete)):
        for i in range(8):
            j = (i+1) % 8
            face([(*a[i], z0), (*a[j], z0), (*b[j], z1), (*b[i], z1)], col, (a[i][0]+a[j][0]-2*c, a[i][1]+a[j][1], 0))
    fk.prism(out(.12, .5), top, top+.3, old)
    solid(c, 0, -3.8, 2*x+.6, 2*y+.6, 2.9)
    solid(c, 0, -9.6, 2*x+1.8, 2*y+1.8, 8.8)
    with fine():
        for i in range(8):                                              # what the water leaves
            j = (i+1) % 8
            a, b = out(.92, .86), out(.8, .82)
            face([(*a[i], -6.5), (*a[j], -6.5), (*b[j], -5.5), (*b[i], -5.5)], moss, (a[i][0]+a[j][0]-2*c, a[i][1]+a[j][1], 0))
    for q in (-3.7, -.8, 2.1, 5.2):
        box(q, 0, -2.3+.02, .8, 1.1, .5, iron)                          # bearings
    solid(.75, 0, -2.4, 9.6, 1.1, .5)
    for s in sides:
        post_lamp(c, s*(y+.02), top-.3, 0 if s > 0 else 180)
    with fine():
        box(c+x+.05, 0, -4, .08, .5, 1.1, ochre)
        letters('X1', c, -y-.36, -3.9, .9, 180, line)


def still_end(m):
    """The abutment: 0 is where the last span begins, the land is towards -Y. Under its deck, on the side m
    (1: +X), the walk comes ashore, WALK down, and leaves to that side."""
    deep = 10.
    box(0, -deep/2, -.22, 12.8, deep, .44, deckc)
    solid(0, -deep/2, -.22, 12.8, deep, .44)
    t = math.degrees(math.atan2(.5, 3))
    box(0, -deep-3.2, -.2, 12.6, 6.4, .4, deckc)                        # the road goes on over the dug landing
    solid(0, -deep-3.2, -.2, 12.6, 6.4, .4)
    for s in sides:
        fk.block(s*6.1, -deep-3.2, -8, 0, .44, 6.4, concrete)
        box(s*6.1, -deep-4.2, .1, .3, 4.4, .2, concrete, hard=True)
    c = Vector((0, -deep-7.9, -.25))-Vector((0, -math.sin(math.radians(t)), math.cos(math.radians(t))))*.2
    box(*c, 12.6, 3.05, .4, deckc, 0, t, hard=True)
    fk.block(-m*1.35, -.7, -13, -2.6, 9.9, 1.6, concrete)               # the seat of the girders
    fk.block(-m*1.35, -1.2, -2.6, -.44, 9.9, .6, concrete)
    fk.block(m*3.35, -deep/2-.3, -8, -.44, .5, deep-.6, concrete)       # the walls round the landing
    fk.block(m*4.9, -deep+.25, -8, -.44, 3.0, .5, concrete)
    fk.block(-m*6.15, -deep/2-.3, -8, -.44, .5, deep-.6, concrete)
    for q in (-3.7, -.8, 2.1, 5.2):
        box(-m*q, -.35, -2.42, .8, .7, .3, iron)
    x0, x1 = sorted((m*7.05, m*4.45))
    grating(x0, -4.4, x1, 0, WALK)
    x0, x1 = sorted((m*7.6, m*3.6))
    slab(x0, -deep+.5, x1, -4.4, WALK, old, 1.8)                        # where the path comes in
    x0, x1 = sorted((m*7.6, m*13.6))
    slab(x0, -12.4, x1, -4.4, WALK, old, 1.8)
    x0, x1 = sorted((m*6.4, m*7.6))
    slab(x0, -12.4, x1, -deep+.5, WALK, old, 1.8)
    fk.rail([(m*7.7, -4.45), (m*13.5, -4.45), (m*13.5, -7.6)], WALK, ochre)
    for y in (-3.9, -.3):
        fk.block(m*6.95, y, -13, WALK-.14, .24, .24, iron)
        fk.block(m*4.55, y, -13, WALK-.14, .24, .24, iron)
    for y in (-7.2, -deep+.7):                                          # posts that carry the deck's edge
        fk.block(m*6.2, y, WALK, -.44, .4, .4, concrete)
    fk.rail([(m*7., 0), (m*7., -4.4)], WALK, ochre)
    fk.rail([(m*4.5, 0), (m*4.5, -4.2)], WALK, ochre)
    for s in sides:
        fk.tier(s*6.2, -deep/2, 0, .62, .4, deep, .28, deep, concrete, dx=s*.03, hard=False)
        for z, h in ((1.08, .14), (.82, .07)):
            box(s*6.24, -deep/2, z, h, deep, h, ochre)
        solid(s*6.2, -deep/2, .55, .4, deep, 1.2)
        box(s*6.46, -deep/2, -.2, .12, deep, .62, concrete)
        with fine():
            for i in range(5):
                box(s*6.24, -1-2*i, .85, .1, .14, .46, ochre)
                box(s*6.0, -1-2*i, .3, .04, .34, .12, ochre if i % 2 else red)
        # The gate post of the bridge: a pylon with its lamp, seen from the road.
        fk.block(s*6.95, -deep-.8, -8, -1.4, 1.1, 1.5, concrete)
        fk.tier(s*6.95, -deep-.8, -1.4, 3.6, 1.0, 1.4, .7, 1.0, concrete, hard=True)
        box(s*6.95, -deep-.8, 3.7, .84, 1.14, .2, iron)
        box(s*6.95, -deep-.8, 4.0, .4, .5, .42, amber)
        box(s*6.95, -deep-.8, 4.27, .6, .7, .1, iron)
        with fine():
            for i in range(3):
                box(s*6.95, -deep-1.5+.03*i, .9+.45*i, .6, .1, .2, (ochre, line, ochre)[i])
    for y in (-2.6, -7.2):
        post_lamp(m*3.62, y, -.8, 90*m)
    with fine():
        fk.pipe([(m*3.75, 0, -1.0), (m*3.75, -8.6, -1.0), (m*3.75, -8.6, -3.2)], .09, iron, 6)
        box(m*3.7, -5.6, -2.0, .2, .8, 1.1, ochre)
        for x in (-.14, .14):
            fk.face([(x-.05, -deep, .012), (x+.05, -deep, .012), (x+.05, 0, .012), (x-.05, 0, .012)], ochre, (0, 0, 1))


for name_, m_ in (('west', -1), ('east', 1)):
    piece(f'The {name_} end of the Stillwater bridge: the abutment, its lamps and the landing of the inspection walk', f'bridge_still_{name_}')(lambda m=m_: still_end(m))


def blade(h, w, t, seed):
    """A leaf of stone, point down: 0 is its tip. It hangs there; nobody knows why."""
    rng = random.Random(seed)
    flip = 1 if seed % 2 else -1
    # Eight long facets: how far out each corner is, across and through, and where its edge bends.
    corner = [(1, .0), (.62, .42), (.05, .5), (-.6, .36), (-1, .0), (-.55, -.44), (.1, -.5), (.66, -.34)]
    levels = [0, .05, .14, .27, .42, .58, .72, .86, .94, 1]
    ease = [(rng.uniform(.93, 1.07), rng.uniform(.9, 1.1), rng.uniform(0, 6)) for _ in corner]
    lean = lambda q: w*.12*(q-.5)*flip
    half = lambda q: w/2*(.04+.96*min(1., q/.84)**.82)*(1. if q < .84 else 1-.16*(q-.84)/.16)
    deep = lambda q: t*(.1+.9*min(1., q/.6)**.75)*(1. if q < .84 else 1-.25*(q-.84)/.16)
    rows = []
    for q in levels:
        ring = []
        for (cx, cy), (ex, ey, ph) in zip(corner, ease):
            j = 1+.035*math.sin(ph+q*7)
            top = max(0., q-.8)/.2*.085*h*cx*flip
            ring.append(Vector((lean(q)+half(q)*cx*ex*j, deep(q)*cy*ey*j, h*q+top)))
        rows.append(ring)
    n = len(corner)
    for low, high in zip(rows, rows[1:]):
        for k in range(n):
            j = (k+1) % n
            a, b, c, d = low[k], low[j], high[j], high[k]
            o = (a+b+c+d)/4-(sum(low, Vector())+sum(high, Vector()))/(2*n)
            face([a, b, c, d], slate, o)
    face(rows[-1], slate2, (0, 0, 1))
    face(rows[0], slate, (0, 0, -1))
    for i in range(9):                                                  # plates that split off, long as the stone
        s = rng.choice(sides)
        q0 = rng.uniform(.18, .6)
        q1 = min(.97, q0+rng.uniform(.18, .4))
        cx = rng.uniform(-.42, .42)
        wide = rng.uniform(.05, .13)*w
        y0, y1 = (s*deep(q)*(.47-.12*abs(cx)) for q in (q0, q1))
        a, b = Vector((lean(q0)+half(q0)*cx, y0, h*q0)), Vector((lean(q1)+half(q1)*cx, y1, h*q1))
        pts = [a+Vector((-wide*.3, 0, 0)), a+Vector((wide*.4, 0, h*.02)), b+Vector((wide, 0, h*.015)), b+Vector((-wide, 0, -h*.02))]
        out = Vector((0, s*t*.07, 0))
        fk.shape([p-out for p in pts]+[p+out for p in pts], [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], slate2 if i % 3 == 0 else slate)
    bm = fk.sk.bm                                                       # its grain runs up and down
    own, laid = bm.loops.layers.uv.new('metres'), bm.faces.layers.int.new('laid')
    for f in bm.faces:
        f.normal_update()
        u = Vector((-f.normal.y, f.normal.x, 0))
        u = u.normalized() if u.length > .01 else Vector((1, 0, 0))
        f[laid] = 1
        for l in f.loops:
            l[own].uv = (l.vert.co.z, l.vert.co.dot(u)+f.normal.y*9)
    for i in range(9):
        q = (i+.5)/9
        solid(lean(q), 0, h*q, 2*half(q)*.94, deep(q)*.8, h/9)


for name_, h_, w_, t_, s_ in (('west', 69, 19, 6.5, 3), ('great', 102, 28, 9, 4), ('east', 54, 16, 6, 5)):
    piece(f'One of the three Sail Blades over the lake at Stillwater, {h_} m of stone', f'blade_{name_}')(lambda h=h_, w=w_, t=t_, s=s_: blade(h, w, t, s))


# ---- the relay -----------------------------------------------------------------------------------------------------

def hall(w, d, eave=5.2, top=7., inset=2.2, front=(), back=(), left=(), right=(), name=None, sill=True):
    """A prefab hall with chamfered shoulders; the front is +Y, left is +X."""
    a, b = w/2, d/2
    fk.footing(-a, -b, a, b, old, yard, lip=.25)
    fk.room(0, 0, w, d, 0, eave, prefab, inside, north=front, south=back, east=left, west=right, t=.34)
    for s in sides:                                                     # gables
        y = s*(b-.17)
        pts = [(-a, eave), (a, eave), (a-inset, top), (-a+inset, top)]
        for q, c in ((.17, prefab), (-.17, inside)):
            face([(x, y+s*q, z) for x, z in pts], c, (0, s*(1 if q > 0 else -1), 0))
        solid(0, y, (eave+top)/2, w-inset, .34, top-eave)
        # shoulders
        x0, x1 = s*(a+.02), s*(a-inset)
        long, ang = math.hypot(inset, top-eave), math.degrees(math.atan2(top-eave, inset))
        n = Vector((s*math.sin(math.radians(ang)), 0, math.cos(math.radians(ang))))
        m = Vector(((x0+x1)/2, 0, (eave+top)/2))
        box(*(m-n*.1), long+.12, d+.3, .22, prefab2, roll=s*ang, hard=True)
        with fine():
            for i in range(round(d/4)+1):                               # frames over the shoulder and down the wall
                y = -b+.25+(d-.5)*i/round(d/4)
                box(*(m+n*.05+Vector((0, y, 0))), long+.2, .34, .16, iron, roll=s*ang)
                box(s*(a+.07), y, eave/2, .16, .34, eave, iron)
    slab(-a+inset-.1, -b-.12, a-inset+.1, b+.12, top+.12, prefab2, .24, inside)
    with fine():
        for i in range(round(d/4)+1):
            y = -b+.25+(d-.5)*i/round(d/4)
            box(0, y, top+.16, w-2*inset+.2, .34, .12, iron)
        for s in sides:                                                 # skirting, dirt and the long lamp under the eaves
            box(s*(a+.03), 0, .35, .08, d, .6, prefab2)
            box(s*(a+.05), 0, eave-.12, .14, d+.1, .16, ochre)
        if name:
            letters(name, 0, b+.02, (eave+top)/2+.05, .95, 0, dark)


def rack(x, y, turn=0, long=2.6, seed=1, z0=.08):
    """Two shelves of stores."""
    r, rng = fk._turned(turn), random.Random(seed)
    for k in sides:
        for j in sides:
            p = r @ Vector((k*(long/2-.05), j*.5, 0))
            box(x+p.x, y+p.y, z0+1.12, .1, .1, 2.24, metal, turn)
    for z in (.12, 1.07, 2.02):
        box(x, y, z0+z, long, 1.1, .08, ochre, turn)
    with fine():
        for z in (.16, 1.11):
            q = -long/2+.6
            while q < long/2-.4:
                if rng.random() < .8:
                    p = r @ Vector((q, 0, 0))
                    case(x+p.x, y+p.y, z0+z, .95, .85, rng.choice((.5, .65, .75)), rng.choice((olive, pale, drab)), turn+rng.uniform(-4, 4))
                q += 1.1
    solid(x, y, z0+1.05, long+.1, 1.1, 2.1, turn)


def desk(x, y, turn=0, long=2.4, z0=.08, screens=2):
    """A table with sets on it; one works at its front."""
    r = fk._turned(turn)
    box(x, y, z0+.88, long, .8, .06, dark, turn)
    for k in sides:
        p = r @ Vector((k*(long/2-.1), 0, 0))
        box(x+p.x, y+p.y, z0+.43, .1, .7, .86, metal, turn)
    with fine():
        for i in range(screens):
            q = (i-(screens-1)/2)*long/max(1, screens)
            p = r @ Vector((q, -.18, 0))
            f = r @ Vector((q, -.13, 0))
            box(x+p.x, y+p.y, z0+1.24, .8, .08, .5, dark, turn)
            box(x+f.x, y+f.y, z0+1.24, .7, .02, .4, screen, turn)
            p = r @ Vector((q, .16, 0))
            box(x+p.x, y+p.y, z0+.93, .5, .2, .04, plate, turn)
    solid(x, y, z0+.6, long, .8, 1.2, turn)


def cabinet(x, y, turn=0, w=.9, h=2., z0=.08, c=None):
    r = fk._turned(turn)
    box(x, y, z0+h/2, w, .7, h, c or drab, turn, hard=True)
    with fine():
        for i in range(4):
            p = r @ Vector((-.2 if i % 2 else .2, .36, 0))
            box(x+p.x, y+p.y, z0+h*(.3+.16*i), .22, .02, .08, amber if i == 1 else dark, turn)
        p = r @ Vector((w*.3, .37, 0))
        box(x+p.x, y+p.y, z0+h*.5, .05, .05, .3, iron, turn)


@piece('Stores of the relay: a prefab hall with a truck bay, racks and a counter')
def relay_store():
    hall(14, 26, front=[bay(1.6, shutter=shut), door(-4.6, leaf=metal)], back=[door(3, leaf=metal), window(-3, 2.4)],
         left=[door(-6, leaf=metal), window(2, 2.4, sill=2.6, h=1), window(8, 2.4, sill=2.6, h=1)],
         right=[window(-8, 2.4, sill=2.6, h=1), window(-2, 2.4, sill=2.6, h=1), door(8, leaf=metal)], name='STORES  X1')
    # `at` runs right as seen from outside: the bay is at x -1.6 of the front.
    for i, y in enumerate((-9.6, -6.6, -3.6)):
        rack(-4.6, y, 0, 3.2, i+1)
        rack(1.2, y, 0, 3.2, i+7)
    block(5.45, -2.5, 0, 3., 2.8, .2, inside)
    block(2.9, 5.2, 0, 3., .2, 8., inside)                                   # the counter's room beside the bay
    for z in (.5,):
        fk.block(4.8, 4.4, .08, 1.12, 3.4, .7, drab)
        box(4.8, 4.4, 1.15, 3.5, .9, .07, dark)
    with fine():
        box(5.6, 4.35, 1.4, .5, .08, .4, screen)
        box(4.2, 4.4, 1.24, .4, .3, .1, amber)
    cabinet(6.4, 1.6, 270)
    cabinet(6.4, 2.7, 270, c=pale)
    case(-5.8, 4, .08, 1.2, 1.2, 1.1, olive, 4)
    case(-5.7, 5.7, .08, 1.1, 1.3, .9, pale, -5)
    solid(-5.75, 4.8, .6, 1.4, 3., 1.1)
    for x in (-3.5, 3.5):
        for y in (-9, -1, 7):
            box(x, y, 6.7, 1.8, .3, .1, lamp)
    with fine():
        for y in (-8, 0):
            block(0, y, 7.1, 8., 2.2, 2.2, metal, bevel=.05, hard=False)
    solid(0, -8, 7.6, 2.2, 2.2, .9)
    solid(0, 0, 7.6, 2.2, 2.2, .9)
    fk.point('bay', -1.6, 9, .08)
    fk.point('door', 4.6, 12.85, .08)
    fk.point('door.2', 3, -12.85, .08, 180)
    fk.point('door.3', 6.85, -6, .08, 90)
    fk.point('door.4', -6.85, -8, .08, 270)
    fk.point('stock.1', -4.6, -8.2, .08)
    fk.point('stock.2', 1.2, -8.2, .08)
    fk.point('stock.3', -4.6, -5.2, .08)
    fk.point('stock.4', 1.2, -5.2, .08)
    fk.point('work.1', 4.8, 5.6, .08, 180)
    fk.point('work.2', 5.2, 6.6, .08, 180)


@piece('Workshop of the relay: a prefab hall for one truck, with a lift, a bench and a crane rail')
def relay_shop():
    hall(16, 14, front=[bay(0, shutter=shut), door(-5.6, leaf=metal)], back=[door(4.6, leaf=metal), window(-2, 3)],
         left=[window(0, 3, sill=1.1)], right=[door(-3, leaf=metal), window(3, 2)], name='WORKSHOP')
    for s in sides:                                                           # the lift: two posts and arms
        fk.block(s*2.1, 0, .08, 3.4, .4, .5, ochre)
        box(s*1.5, 0, .3, 1.1, .3, .16, iron)
    for y in (-4.4, 4.4):
        box(0, y, 5.5, 15, .3, .4, ochre)
    box(4.6, 0, 5.78, .5, 9.4, .4, iron)
    with fine():
        box(4.6, 1.4, 5.3, .7, .7, .6, ochre)
        bar((4.6, 1.4, 5), (4.6, 1.4, 3.3), .03, wire)
        box(4.6, 1.4, 3.2, .16, .3, .3, iron)
    block(-3.3, 2.3, 0, 3.2, .2, 8.4, inside)                                # beside the truck
    block(-4.4, -1.8, 0, 3.2, 2.2, .2, inside)
    block(3.7, -3.4, 0, 3.2, 5.8, .2, inside)
    desk(-5.4, -5.6, 0, 3.6, screens=1)
    with fine():
        box(-5.4, -6.55, 1.9, 3.6, .06, 1.3, drab)
        for i in range(7):
            box(-6.9+.5*i, -6.48, 1.9+.15*(i % 3), .08, .05, .5, (iron, ochre, red)[i % 3])
    cabinet(6.9, -5.6, 270)
    cabinet(6.9, -4.6, 270, c=red)
    lathe(5.6, 4.9, [(.3, .08), (.3, 1.), (0, 1.)], ochre, 10)
    lathe(6.4, 5.4, [(.3, .08), (.3, 1.), (0, 1.)], drab, 10)
    solid(6., 5.1, .55, 1.5, 1.1, 1.)
    for i in range(3):                                                        # tyres
        lathe(5.9, -1+.02*i, [(.25, .08+.36*i), (.55, .1+.36*i), (.58, .26+.36*i), (.55, .42+.36*i), (.25, .43+.36*i)], black, 12)
    solid(5.9, -1, .62, 1.1, 1.1, 1.1)
    for x in (-4, 4):
        box(x, 1, 6.7, 1.8, .3, .1, lamp)
    with fine():
        block(3, -3, 7.1, 7.9, 1.8, 1.8, metal, bevel=.05, hard=False)
        lathe(-3, -3.6, [(.4, 7.1), (.4, 8.4), (.55, 8.4), (.55, 8.6), (0, 8.7)], iron, 10)
    solid(3, -3, 7.55, 1.8, 1.8, .9)
    fk.point('bay', 0, 3, .08)
    fk.point('door', 5.6, 6.85, .08)
    fk.point('door.2', 4.6, -6.85, .08, 180)
    fk.point('door.3', -7.85, 3, .08, 270)
    fk.point('work.1', -5.4, -4.4, .08, 180)
    fk.point('work.2', 3.4, 0, .08, 270)
    fk.point('stock.1', 5.9, .6, .08, 180)


@piece('Control of the relay: the map room, a loft over it with its own stair outside')
def relay_control():
    hall(20, 12, eave=6.4, top=8.2, inset=1.8,
         front=[door(3, w=2.6, leaf=None), window(-3, 3), window(-7.4, 2.4), window(7.2, 3), window(0, 6, sill=4.7, h=1.1), window(-7, 2.4, sill=4.7, h=1.1), window(7, 2.4, sill=4.7, h=1.1)],
         back=[door(-6, leaf=metal), window(1, 2.4), window(5, 2.4, sill=4.7, h=1.1)],
         left=[window(-2.5, 2.), door(3, leaf=metal)],
         right=[dict(at=2.4, w=1.6, lo=3.6, hi=6.2, frame=True, pane=None), window(-2.6, 2)], name='CONTROL')
    # The loft over the back half; its stair comes down along the left wall, a door leads out on the right.
    slab(-9.7, -5.7, 9.7, -1, 3.6, tread, .2, metal, holes=[(2.6, -5.7, 8., -3.8)])
    fk.rail([(-9.6, -1.05), (9.6, -1.05)], 3.6, yellow)
    fk.rail([(8.05, -5.6), (8.05, -3.75), (2.6, -3.75)], 3.6, yellow)
    stairs(7.85, -4.7, fk.FLOOR, 3.6, 270, metal, hand=yellow, rails='r', step=tread)
    for x in (-5, 0, 5):
        block(x, -1.2, 0, 3.4, .24, .24, metal)
    # Outside: a stair up to a landing before the loft's door.
    slab(-12., -4.4, -10, -.4+.0, 3.6, tread, .16, metal)
    hx, hy = stairs(-11.1, -.4+5.22, 0, 3.6, 180, metal, hand=yellow, rails='lr', step=tread)
    fk.rail([(-11.95, -.4), (-11.95, -4.35), (-10.1, -4.35)], 3.6, yellow)
    for y in (-4.2, -.7):
        block(-11.8, y, -1, 3.44, .16, .16, metal)
    # The map table, the desks along the wall, the sets, a stove and a bunk for the night.
    fk.block(-1.4, 1.9, .08, 1., 3., 1.7, dark)
    box(-1.4, 1.9, 1.05, 3.2, 1.9, .08, metal)
    box(-1.4, 1.9, 1.1, 2.7, 1.4, .02, screen)
    desk(-7.8, 4.9, 180, 3, screens=2)
    desk(-8.9, 1.4, 90, 2.4, screens=1)
    for i in range(4):
        cabinet((-9., -7.95, -4.1, -3.05)[i], -5.2, 0, 1., 2.1, c=(drab, drab, pale, drab)[i])
    block(1.6, -3.4, 0, 3.4, .22, 4.2, inside)                                # a wall that breaks the view through
    cabinet(8.9, 4.6, 270, 1.2, 1.)
    fk.block(8.4, -.2, .08, .5, 2., .9, canvas)
    with fine():
        box(9.1, -.2, .62, .4, .7, .14, plate)
        for x, y in ((-6, 3), (-1, 3), (5, 3)):
            box(x, y, 6.3, 2., .3, .1, lamp)
        for x in (-7, 0):
            box(x, -3.4, 3.34, 1.6, .3, .08, lamp)
        desk(-6, -5, 0, 2.6, 3.6, 2)
    solid(-6, -5, 4.2, 2.6, .8, 1.2)
    case(-1, -5, 3.6, 1.2, .9, .7, olive)
    solid(-1, -5, 3.95, 1.2, .9, .7)
    with fine():                                                              # on the roof: vents and a small dish
        block(-5, 0, 8.3, 9.2, 2.2, 2.2, metal, bevel=.05, hard=False)
        block(4, 1, 8.3, 8.9, 1.6, 2.6, metal, bevel=.05, hard=False)
        for x, h in ((7.4, 3.6), (7.9, 2.6)):
            bar((x, -3, 8.3), (x, -3, 8.3+h), .05, iron)
    solid(-5, 0, 8.75, 2.2, 2.2, .9)
    solid(4, 1, 8.6, 1.6, 2.6, .6)
    fk.point('door', -3, 5.85, .08)
    fk.point('door.2', -6, -5.85, .08, 180)
    fk.point('door.3', 9.85, 3, .08, 90)
    fk.point('capture', 1.6, 1.8, .08)
    fk.point('post.1', -6, -2.2, 3.6)
    fk.point('work.1', -7.8, 3.7, .08)
    fk.point('work.2', -1.4, 3.6, .08, 180)


def panels(x, y, z, r, low, c=None, cut=2):
    """A geodesic dome: triangles with seams between them. low: how far under its middle it goes, of r."""
    bm = fk.bmesh.new()
    fk.bmesh.ops.create_icosphere(bm, subdivisions=cut+1, radius=1.)
    m = Vector((x, y, z))
    for f in bm.faces:
        if f.calc_center_median().z < -low:
            continue
        pts = [Vector((v.co.x, v.co.y, max(v.co.z, -low))) for v in f.verts]
        mid = sum(pts, Vector())/3
        face([m+p*r*.985 for p in pts], seam, mid)
        face([m+(p+(mid-p)*.055)*r for p in pts], c or shell, mid)
    bm.free()


@piece('The relay\'s radome: a white dome on an eight-sided house, with a walk round it')
def radome():
    n, ap, top = 8, 8.6, 5.6
    R = ap/math.cos(math.pi/n)
    at = lambda i, q=R: (q*math.sin(math.tau*(i-.5)/n), q*math.cos(math.tau*(i-.5)/n))
    holes = {0: [door(0, w=2.2, leaf=metal)], 3: [door(0, leaf=metal)], 5: [door(0, leaf=metal)], 1: [window(0, 2.4)], 7: [window(0, 2.4)], 4: [window(0, 2.4, sill=2.6, h=1)]}
    for i in range(n):
        a, b = at(i+1, R-.22), at(i, R-.22)
        fk.wall(a, b, 0, top, concrete, inside, holes.get(i, ()), .4, iron)
        th = 360*i/n
        d = fk._turned(th)
        with fine():
            for k in (-2.4, 2.4):                                             # buttresses that carry the walk
                p = d @ Vector((k, ap+.3, 0))
                fk.tier(p.x, p.y, 0, top-.2, .5, .7, .5, 1.2, old, turn=th, hard=False)
            p = d @ Vector((0, ap+.02, 0))
            box(p.x, p.y, top-.9, 5.4, .06, .3, ochre, th)
    # Floor, roof and the walk, eight-sided.
    fk.prism([at(i, R+.3) for i in range(n)], -1.5, fk.FLOOR, old, top=yard)
    fk.disc_solid(0, 0, R+.3, -1.5, fk.FLOOR, 8)
    ring = [at(i, 11.9) for i in range(n)]
    fk.prism(ring, top, top+.3, deckc)
    fk.disc_solid(0, 0, 11.9, top, top+.3, 8)
    T = top+.3
    for i in range(n):
        a, b = Vector((*at(i+1, 11.75), 0)), Vector((*at(i, 11.75), 0))
        if i == 2:                                                            # where the stair comes up, on the left (+X)
            m0, m1 = a+(b-a)*.0, a+(b-a)*.79
            fk.rail([m0[:2], m1[:2]], T, ochre)
        else:
            fk.rail([a[:2], b[:2]], T, ochre)
    # The stair: along +X, up towards -Y ... its head meets the walk at y .8 to 2.4.
    x = 11.9*math.cos(math.pi/n)+.0
    slab(x-.1, 2.3, x+1.8, 4.2, T, tread, .16, metal)
    hx, hy = stairs(x+.95, 4.2+T/math.tan(math.radians(34)), 0, T, 180, metal, hand=ochre, step=tread)
    fk.rail([(x+1.75, 4.2), (x+1.75, 2.35), (x+.05, 2.35)], T, ochre)
    for y in (2.5, 4.0):
        block(x+1.6, y, -1, T-.16, .16, .16, metal)
    # The dome on its collar.
    lathe(0, 0, [(8.4, T), (8.4, T+.7), (8.05, T+.9)], ochre, 32)
    panels(0, 0, T+3.9, 8.6, .36)
    for z0, z1, r in ((T, T+2, 8.4), (T+2, T+5.5, 8.4), (T+5.5, T+8.6, 7.4), (T+8.6, T+11., 5.2), (T+11., T+12.4, 2.4)):
        fk.disc_solid(0, 0, r, z0, z1, 12)
    lathe(0, 0, [(.35, T+12.4), (.3, T+13.), (0, T+13.)], iron, 8)
    bar((0, 0, T+12.9), (0, 0, T+15.), .05, iron)
    box(0, 0, T+15.1, .24, .24, .24, red)
    # Inside: the dish's drive in the middle, sets round it.
    lathe(0, 0, [(1.9, .08), (1.9, .5), (1.2, .7), (1.0, 3.4), (1.6, 3.8), (1.6, top)], drab, 16)
    fk.disc_solid(0, 0, 1.6, .08, top, 8)
    for i, t in enumerate((45, 90, 180, 270, 315)):
        p = fk._turned(t) @ Vector((0, 7.4, 0))
        cabinet(p.x, p.y, t+180, 1.8, 2.1, c=(drab, pale)[i % 2])
    desk(-4.6, 2.4, 60, 2.4, screens=2)
    with fine():
        for i in range(4):
            t = 45+90*i
            p, q = fk._turned(t) @ Vector((0, 1.6, 0)), fk._turned(t) @ Vector((0, 8, 0))
            box(p.x*2.6, p.y*2.6, top-.1, 1.6, .3, .1, lamp, t)
            fk.pipe([(p.x, p.y, 4.6), (q.x, q.y, 4.6)], .12, iron, 6)
    for i in range(4):
        p = fk._turned(90*i+22.5) @ Vector((0, 11.2, 0))
        box(p.x, p.y, T+1.25, .16, .16, .2, amber)
    fk.point('door', 0, ap+.05, .08)
    for k, i in ((2, 3), (3, 5)):
        p = fk._turned(45*i) @ Vector((0, ap+.05, 0))
        fk.point(f'door.{k}', p.x, p.y, .08, 45*i)
    p = fk._turned(200) @ Vector((0, 10.6, 0))
    fk.point('post.1', p.x, p.y, T, 200)
    p = fk._turned(60) @ Vector((0, 4.6, 0))
    fk.point('work.1', -2.8, 1.4, .08, 300)
    fk.point('roof', p.x*2.3, p.y*2.3, T)


def lattice(x, y, z0, z1, w0, w1, bays, c=iron, r=.12):
    """A lattice tower: four legs, rings and crosses."""
    lev = [z0+(z1-z0)*(1-(1-i/bays)**1.25) for i in range(bays+1)]
    q = lambda z: (w0+(w1-w0)*(z-z0)/(z1-z0))/2
    cs = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    for z, zz in zip(lev, lev[1:]):
        a, b = q(z), q(zz)
        for i, (sx, sy) in enumerate(cs):
            tx, ty = cs[(i+1) % 4]
            beam((x+sx*a, y+sy*a, z), (x+sx*b, y+sy*b, zz), r*1.6, r*1.6, c, 45)
            beam((x+sx*b, y+sy*b, zz), (x+tx*b, y+ty*b, zz), r, r, c)
            with fine():
                beam((x+sx*a, y+sy*a, z), (x+tx*b, y+ty*b, zz), r*.7, r*.7, c)
                beam((x+tx*a, y+ty*a, z), (x+sx*b, y+sy*b, zz), r*.7, r*.7, c)


def dish(x, y, z, r, turn, tilt=0., c=None):
    """A drum dish on its arm; it looks towards turn."""
    d = fk._turned(turn, tilt)
    pts = [d @ Vector((r*math.sin(math.tau*i/14), 0, r*math.cos(math.tau*i/14))) for i in range(14)]
    m, go = Vector((x, y, z)), d @ Vector((0, 1, 0))
    for i in range(14):
        a, b = pts[i], pts[(i+1) % 14]
        face([m+a, m+b, m+b+go*r*.42, m+a+go*r*.42], c or plate, a)
        face([m+a, m+b, m-go*r*.3], c or plate, a-go*r*2)
    face([m+p+go*r*.4 for p in pts], shell, go)
    beam(m-go*r*.3, m-go*(r*.3+.5), .16, .16, iron)


@piece('The relay\'s mast: 32 m of lattice with its dishes, and the cabins at its foot')
def mast():
    slab(-5, -5, 5, 5, .1, old, 1.4)
    for sx in sides:
        for sy in sides:
            fk.block(sx*1.9, sy*1.9, .1, .9, .9, .9, concrete)
    lattice(0, 0, .8, 27, 3.8, 1.3, 9)
    for sx in sides:
        for sy in sides:
            solid(sx*1.75, sy*1.75, 2.6, .34, .34, 3.6)
    solid(0, 0, 16, 2.4, 2.4, 22)
    for z, w in ((11.5, 3.6), (19.5, 3.)):                                    # platforms
        box(0, 0, z, w, w, .12, tread)
        with fine():
            fk.rail([(-w/2, -w/2), (w/2, -w/2), (w/2, w/2), (-w/2, w/2), (-w/2, -w/2)], z, ochre, hard=False)
    for x, y, z, r, t in ((1.6, .3, 13.2, 1.15, 75), (-1.5, .5, 14.6, .9, 290), (.4, 1.4, 21.2, 1.0, 10), (-1.2, -.6, 22.6, .7, 240), (1.1, -.6, 23.8, .7, 130)):
        dish(x, y, z, r, t)
    with fine():
        for k in range(3):
            t = 120*k
            p = fk._turned(t) @ Vector((0, .95, 0))
            box(p.x, p.y, 25.6, .3, .14, 2.2, plate, t)
        for x, y, h in ((0, 0, 5), (.4, .3, 3.2), (-.4, -.3, 2.6)):
            bar((x, y, 27), (x, y, 27+h), .05, iron, 5)
        for i in range(24):                                                   # the ladder in its cage
            box(0, -1.25+.0*i, 1.4+i*1.0, .5, .06, .05, ochre)
    box(0, 0, 32.1, .3, .3, .3, red)
    box(0, 0, 27., 1.5, 1.5, .1, tread)
    for x, y, t, c in ((-3.6, 2.6, 90, prefab), (3.5, -2.4, 270, drab)):      # cabins
        fk.block(x, y, .1, 2.5, 2., 3.2, c, 0, bevel=.08)
        with fine():
            box(x, y, 2.6, 2.2, 3.4, .16, iron)
            s = 1 if x < 0 else -1
            box(x+s*1.02, y-.6, 1.15, .06, .9, 2., dark)
            box(x+s*1.03, y+.8, 1.6, .06, .7, .5, iron)
            box(x+s*1.05, y-.6, 2.3, .08, .5, .1, amber)
            fk.pipe([(x+s*.9, y+1.3, .2), (s*-1.6, y+1.3, .2), (s*-1.6, 1.6*(1 if y > 0 else -1), .2)], .08, black, 5)
    fk.point('work.1', -1.9, 3.4, .1, 270)


@piece('The yard\'s gantry crane: 16 m of beam on two legs, a crate on its hook')
def hoist():
    for s in sides:
        x = s*7.2
        box(x, 0, .06, .5, 12, .12, iron)                                      # the rail in the ground
        for k in sides:
            beam((x, k*4.4, .5), (x, k*1.5, 7.9), .55, .7, ochre)
            solid(x, k*4.0, 1.4, .7, 1.1, 2.4)
            solid(x, k*2.6, 4.8, .7, 1.5, 4.6)
            box(x, k*4.5, .45, .7, 1.7, .6, iron)
            solid(x, k*4.5, .45, .7, 1.7, .7)
            with fine():
                for i in range(3):
                    box(x+s*.29, k*(4.3-.3*i), 1.+.75*i, .03, .5, .34, dark, tilt=0)
        box(x, 0, 4.2, .34, 6., .4, ochre)
        box(x, 0, 8.05, .8, 3.8, .5, ochre)
    for y in (-.8, .8):
        box(0, y, 8.6, 16, .5, .9, ochre)
        with fine():
            box(0, y, 9.1, 16, .14, .1, iron)
            box(0, y+(.26 if y > 0 else -.26), 8.6, 15.6, .03, .2, dark)
    solid(0, 0, 8.6, 16, 2.1, 1.)
    box(-2.2, 0, 9.35, 1.8, 2.2, .6, iron)
    box(-2.2, 0, 8.0, .8, .7, .7, iron)
    with fine():
        for x in (-2.5, -1.9):
            bar((x, 0, 8), (x, 0, 6.4), .04, wire, 5)
        for sx in sides:
            for sy in sides:
                bar((-2.2, 0, 6.2), (-2.2+sx*.75, sy*.5, 5.3), .025, wire, 4)
        for i in range(6):                                                     # the slack cable
            a = 7.4-1.5*i
            sk_ = [(a, 1.2, 8.3), (a-.4, 1.2, 7.6), (a-.75, 1.2, 7.4), (a-1.1, 1.2, 7.6), (a-1.5, 1.2, 8.3)]
            for p, q in zip(sk_, sk_[1:]):
                bar(p, q, .035, black, 4)
        letters('12 T', 3.4, 1.06, 8.6, .7, 0, dark)
    box(-2.2, 0, 6.3, .34, .34, .4, ochre)
    case(-2.2, 0, 4.2, 1.8, 1.3, 1.1, olive)
    solid(-2.2, 0, 4.75, 1.8, 1.3, 1.1)
    for s in sides:
        box(s*7.2, 0, 8.5, .3, .3, .3, amber)
    fk.point('work.1', 6., 3.4, 0, 300)



# ==== field works ================================================================================================
# What people who hold a crossing dig, fill and put up.

cloth = paint('Flag cloth', 'e8e4d8', .85, tex='cloth')
gravel = paint('Road spoil', '8d8472', tex='tarmac', span=5, bump=3.)
brick = paint('Old plaster', 'b9a98c', tex='concrete')
core = paint('Broken masonry', '8a7358', tex='rock', span=3)
tile = paint('Burnt roof beam', '4b3d33', tex='timber')
paper = paint('Map paper', 'd9cfae', .9)
blanket = paint('Blanket', '5f6a55', tex='cloth')
mesh = paint('Fence wire', '8f9796', .5, .5)
green = paint('Sign green', '2f5a4a', .6)


def bags(points, rows, z=0., seed=1, wide=.42, high=.21):
    """Courses of sandbags along a line of plan points."""
    rng = random.Random(seed)
    for r_ in range(rows):
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            long, turn = math.hypot(x1-x0, y1-y0), math.degrees(math.atan2(x1-x0, y1-y0))
            n = max(1, round(long/.62))
            off = .5 if r_ % 2 else 0
            for i in range(n+(1 if off else 0)):
                q = min(max((i+.5-off)/n, .22/n), 1-.22/n)
                l = long/n*(.55 if off and i in (0, n) else 1.04)
                w = wide*(1-.05*r_)*rng.uniform(.94, 1.06)
                x, y = x0+(x1-x0)*q, y0+(y1-y0)*q
                fk.tier(x, y, z+high*r_-.01, z+high*(r_+1)+.012, w, l, w*.74, l*.84, sand, turn=turn+rng.uniform(-4, 4), hard=False)


def bag_solid(points, h, z=0., w=.42):
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        solid((x0+x1)/2, (y0+y1)/2, z+h/2, w, math.hypot(x1-x0, y1-y0)+.1, h, math.degrees(math.atan2(x1-x0, y1-y0)))


def rubble(x, y, r, n, seed, c=None, z=0., high=.7):
    """A heap of what fell down."""
    rng = random.Random(seed)
    for i in range(n):
        a, q = rng.uniform(0, math.tau), r*math.sqrt(rng.random())
        k = 1-q/r
        w = rng.uniform(.25, .9)*(.6+.6*k)
        box(x+q*math.cos(a), y+q*math.sin(a), z+high*k*rng.uniform(.3, .9)+.05, w, w*rng.uniform(.5, 1.1), w*rng.uniform(.3, .6), rng.choice((c or core, core, brick)),
            rng.uniform(0, 180), rng.uniform(-28, 28), rng.uniform(-28, 28))


@piece('Sandbag wall, 3 m, low cover')
def sandbags():
    pts = [(-1.5, .12), (0, 0), (1.5, .12)]
    bags(pts, 5)
    bag_solid(pts, 1.08)


@piece('A firing position of sandbags, open behind, with a step and an ammunition case')
def nest():
    pts = [(1.9, -1.3), (1.7, .5), (.7, 1.4), (-.7, 1.4), (-1.7, .5), (-1.9, -1.3)]
    bags(pts, 5, seed=2)
    bag_solid(pts, 1.08)
    pallet(0, .2, 0)
    pallet(.05, -1., 0, 4)
    case(1.1, -.9, .0, .9, .5, .45, olive, 84)
    solid(1.1, -.9, .22, .55, .9, .45)
    with fine():
        for i in range(5):
            lathe(-1.2+.12*i, -.8+.03*(i % 2), [(.03, 0), (.03, .16), (0, .18)], ochre, 6)
    fk.point('post.1', 0, -.2, .16)


@piece('A wall of filled baskets, 4 m, full cover')
def gabion():
    for i in range(3):
        x = -1.34+1.34*i
        fk.tier(x, 0, 0, 1.28, 1.3, 1.3, 1.34, 1.34, bank, hard=False)
        with fine():
            for s in sides:
                for k in (-.62, 0, .62):
                    box(x+k, s*.68, .64, .03, .02, 1.28, mesh)
                for z in (.05, .45, .85, 1.25):
                    box(x, s*.68, z, 1.3, .02, .03, mesh)
    for i in range(2):
        x = -.67+1.34*i
        fk.tier(x, .02, 1.28, 2.15, 1.3, .96, 1.2, .9, bank, hard=False)
        with fine():
            for s in sides:
                for k in (-.6, 0, .6):
                    box(x+k, .02+s*.49, 1.7, .03, .02, .84, mesh)
                for z in (1.32, 1.72, 2.1):
                    box(x, .02+s*.49, z, 1.28, .02, .03, mesh)
    solid(0, 0, .64, 4, 1.32, 1.3)
    solid(0, .02, 1.7, 2.6, .94, .88)


def bank_of(y0, y1, z, l, s):
    """An earth bank along X: its steep planked face at y0, falling away to y1."""
    a, b = -l/2, l/2
    top = y0+(y1-y0)*.38
    face([(a, y0, z), (b, y0, z), (b, top, z), (a, top, z)], bank, (0, 0, 1))
    face([(a, top, z), (b, top, z), (b, y1, -.25), (a, y1, -.25)], bank, (0, s, 1))
    for x, o in ((a, -1), (b, 1)):
        face([(x, y0, -.25), (x, y0, z), (x, top, z), (x, y1, -.25)], bank, (o, 0, 0))
    n = round(z/.24)
    for i in range(n):
        box(0, y0-s*.03, (i+.5)*z/n, l, .06, z/n-.025, plank)
    with fine():
        for x in (a+.25, 0, b-.25):
            box(x, y0-s*.1, z/2-.05, .12, .1, z+.3, log)


@piece('A trench between banks of earth, 4 m: low cover in front, full cover behind')
def trench():
    bank_of(1.05, 2.9, .95, 4, 1)
    bank_of(-1.05, -3.3, 1.62, 4, -1)
    bags([(-2, 1.32), (2, 1.32)], 1, .93, 3, .5)
    bags([(-2, -1.35), (2, -1.35)], 2, 1.6, 4, .5)
    solid(0, 1.5, .55, 4, .9, 1.16)
    solid(0, 2.4, .2, 4, 1, .5)
    solid(0, -1.5, .95, 4, .9, 2.0)
    solid(0, -2.5, .45, 4, 1.1, 1.)
    with fine():
        for i in range(9):
            box(-1.8+.45*i, 0, .03, .36, 1.3, .05, plank, (i*37 % 7)-3)
        box(.9, -.95, .95, .6, .2, .04, plank)


@piece('Corner of a trench, 4 m each way')
def trench_bend():
    """It comes in from the left (+X) and leaves to the front (+Y)."""
    for y0, y1, z, s, c in ((-1.05, -3.3, 1.62, -1, 0),):
        bank_of(y0, y1, z, 4, s)
    solid(0, -1.5, .95, 4, .9, 2.0)
    solid(0, -2.5, .45, 4, 1.1, 1.)
    bags([(-1.3, -1.35), (2, -1.35)], 2, 1.6, 4, .5)
    # the outer bank turns up the right side
    n = 7
    for i in range(n):
        box(-1.08, .45, (i+.5)*1.62/n, .06, 3.1, 1.62/n-.025, plank)
    face([(-1.1, -1.05, 1.62), (-1.1, 2, 1.62), (-1.95, 2, 1.62), (-1.95, -1.05, 1.62)], bank, (0, 0, 1))
    face([(-1.95, -1.9, 1.62), (-1.95, 2, 1.62), (-3.3, 2, -.25), (-3.3, -1.9, -.25)], bank, (-1, 0, 1))
    face([(-1.1, 2, -.25), (-1.1, 2, 1.62), (-1.95, 2, 1.62), (-3.3, 2, -.25)], bank, (0, 1, 0))
    solid(-1.5, .45, .95, .9, 3.1, 2.)
    solid(-2.5, .3, .45, 1.1, 3.4, 1.)
    bags([(-1.35, -1.2), (-1.35, 2)], 2, 1.6, 6, .5)
    # the inner corner is a stub of low bank
    fk.tier(1.55, 1.55, -.2, .95, 1.1, 1.1, .9, .9, bank, hard=False)
    for i in range(4):
        box(1.55, 1.02, (i+.5)*.24, .98, .06, .21, plank)
        box(1.02, 1.55, (i+.5)*.24, .06, .98, .21, plank)
    bags([(1.1, 1.5), (2, 1.5)], 1, .93, 3, .5)
    solid(1.55, 1.55, .55, 1.05, 1.05, 1.16)
    with fine():
        for i in range(8):
            box(1.7-.45*i if i < 5 else 0, 0 if i < 5 else .7+.5*(i-5), .03, .36, 1.3, .05, plank, (i*37 % 7)-3+(90 if i > 4 else 0))


@piece('A bunker for six: slits to the front and sides, a door behind a blast wall, a roof to stand on')
def bunker():
    fk.footing(-5, -3.5, 5, 3.5, old, yard, 1.6)
    slit = lambda at, w=1.9: window(at, w, h=.5, sill=1.15)
    fk.room(0, 0, 10, 7, 0, 2.5, old, concrete, t=.55, north=[slit(-2.7), slit(.2), slit(3.1)], east=[slit(1.)], west=[slit(-1.)], south=[door(2.6, w=1.5, h=2.5), door(-3.2, w=1.5, h=2.5)])
    slab(-5.3, -3.8, 5.3, 3.8, 3.0, concrete, .5, old)
    for _ in (0,):                                                       # the brow over the slits, sloping
        pts = [(-5.3, 3.8, 3.0), (5.3, 3.8, 3.0), (5.3, 4.5, 2.35), (-5.3, 4.5, 2.35)]
        face(pts, concrete, (0, 1, 1))
        face([(-5.3, 3.8, 2.5), (5.3, 3.8, 2.5), (5.3, 4.5, 2.2), (-5.3, 4.5, 2.2)], old, (0, 0, -1))
        face([(-5.3, 4.5, 2.2), (5.3, 4.5, 2.2), (5.3, 4.5, 2.35), (-5.3, 4.5, 2.35)], concrete, (0, 1, 0))
        for x, o in ((-5.3, -1), (5.3, 1)):
            face([(x, 3.8, 2.5), (x, 3.8, 3.), (x, 4.5, 2.35), (x, 4.5, 2.2)], concrete, (o, 0, 0))
        solid(0, 4.1, 2.62, 10.6, .7, .5)
    # Earth banked against the front and the sides, under the slits.
    for x0, x1, y0, y1 in ((-5.2, 5.2, 3.5, 6.2),):
        face([(x0, y0, .95), (x1, y0, .95), (x1+1.3, y1, -.3), (x0-1.3, y1, -.3)], bank, (0, 1, 1))
    for s in sides:
        face([(s*5, 3.5, .95), (s*5, -2.6, .95), (s*6.8, -3.4, -.3), (s*6.5, 6.2, -.3)], bank, (s, 0, 1))
        face([(s*5.2, 3.5, .95), (s*5, 3.5, .95), (s*6.5, 6.2, -.3)], bank, (s, 1, 1))
        solid(s*5.5, .4, .3, 1., 6., .7)
        face([(s*5, -2.6, .95), (s*5, -2.6, -.3), (s*6.8, -3.4, -.3)], bank, (0, -1, 0))
    solid(0, 4.3, .3, 10.4, 1.7, .7)
    fk.block(2.8, -5.1, -.5, 2.3, 2.8, .5, old)                            # blast walls before the doors
    fk.block(-3.2, -5.1, -.5, 2.3, 2.8, .5, old)
    bags([(1.5, -5.1), (4.1, -5.1)], 1, 2.28, 4)
    fk.parapet(-5.3, -3.8, 5.3, 3.8, 3.0, old, h=.5, t=.35, gaps=[('e', -3.4, -1.7), ('s', -1.4, 1.4)])
    bags([(-4.9, 3.5), (4.9, 3.5)], 3, 3.48, 7, .4)
    bags([(-4.95, 3.3), (-4.95, -1)], 3, 3.48, 8, .4)
    solid(0, 3.55, 3.8, 10, .42, .7)
    solid(-5., 1.2, 3.8, .42, 4.4, .7)
    hx, hy = stairs(6.2, -2.55+4.45, 0, 3.0, 180, metal, hand=ochre, rails='l', step=tread)
    slab(5.3, -3.6, 7.05, hy, 3.0, tread, .16, metal)
    block(6.9, -3.4, -1, 2.84, .16, .16, metal)
    fk.rail([(7.0, hy), (7.0, -3.55), (5.4, -3.55)], 3., ochre)
    block(0, -.6, 0, 2.5, .5, 3.6, concrete)                              # the wall in the middle
    for s, y in ((1, 2.3), (-1, 2.3)):
        fk.block(s*4.0, y, .08, .5, 1., .8, olive)
    desk(3.7, -1.6, 270, 1.6, screens=1)
    fk.block(-3.9, .4, .08, .5, 1., 2., blanket)
    with fine():
        for x in (-2.4, 2.4):
            box(x, .8, 2.45, 1., .2, .08, lamp)
        letters('X', 0, -3.51, 1.3, 1.2, 180, red)
        lathe(3.4, -2., [(.14, 3.), (.14, 3.6), (.24, 3.6), (.24, 3.75), (0, 3.8)], iron, 8)
        bar((-3.6, -3., 3.), (-3.6, -3., 6.2), .035, iron)
    fk.point('door', 2.6, -3.35, .08, 180)
    fk.point('door.2', -3.2, -3.35, .08, 180)
    fk.point('post.1', -2.7, 2.6, .08)
    fk.point('post.2', 2.6, 2.6, .08)
    fk.point('capture', 1.6, .9, .08)
    fk.point('roof', 0, 1.5, 3.0)


@piece('Watchtower: three flights up to a platform at 8 m under a tin roof')
def watchtower():
    T, L = 8.1, 2.7
    run = L/math.tan(math.radians(34))
    a, b = run/2, run/2+1.65                                              # flights lie between the landings
    for sx in sides:
        for sy in sides:
            box(sx*2.05, sy*b, T/2+1.2, .24, .24, T+2.6, iron)
            solid(sx*2.05, sy*b, T/2-.2, .26, .26, T+.2)
            fk.block(sx*2.05, sy*b, -1, .25, .8, .8, concrete)
        for z0, z1 in ((.2, L), (L, 2*L), (2*L, T)):
            with fine():
                beam((sx*2.05, -b, z0), (sx*2.05, b, z1), .09, .09, iron)
                beam((sx*2.05, b, z0), (sx*2.05, -b, z1), .09, .09, iron)
        for z in (L, 2*L):
            box(sx*2.05, 0, z-.2, .14, 2*b, .2, iron)
    for s in sides:
        for z in (L, 2*L, T):
            box(0, s*b, z-.2, 4.1, .16, .24, iron)
    x = .9
    stairs(-x, -a, .02, L, 0, metal, w=1.6, hand=ochre, rails='l', step=tread)
    slab(-2, a, 2, b+.1, L, tread, .14, metal)
    stairs(x, a, L, 2*L, 180, metal, w=1.6, hand=ochre, rails='lr', step=tread)
    slab(-2, -b-.1, 2, -a, 2*L, tread, .14, metal)
    stairs(-x, -a, 2*L, T, 0, metal, w=1.6, hand=ochre, rails='l', step=tread)
    fk.rail([(-2, a), (-2, b+.05), (2, b+.05), (2, a)], L, ochre)
    fk.rail([(-2, -a), (-2, -b-.05), (2, -b-.05), (2, -a)], 2*L, ochre)
    slab(-2.6, -b-.6, 2.6, b+.6, T, tread, .16, metal, holes=[(-1.78, -a+.1, -.05, a)])
    fk.rail([(0, a), (0, -a+.05), (-1.8, -a+.05)], T, ochre)
    # Armoured sides with gaps between them, sandbags at the corners.
    for s in sides:
        fk.block(0, s*(b+.52), T, T+1.1, 5.2, .1, drab)
        fk.block(s*2.55, 0, T, T+1.1, .1, 2*b+1.1, drab)
        with fine():
            for k in range(4):
                box(-1.9+1.27*k, s*(b+.6), T+.55, .1, .06, 1.1, iron)
    box(0, 0, T+3.0, 5.8, 2*b+1.8, .1, plate, roll=0, tilt=4)
    solid(0, 0, T+3.0, 5.8, 2*b+1.8, .16, 0, 4)
    with fine():
        for k in range(-2, 3):
            box(k*1.2, 0, T+3.08, .08, 2*b+1.8, .08, iron, 0, 4)
        box(2., b+.3, T+1.5, .5, .4, .5, iron, 30)                        # the searchlight
        box(2.13, b+.52, T+1.5, .4, .06, .4, amber, 30)
        bar((-2.3, -b, T+3), (-2.3, -b, T+6), .035, iron)
    case(1.6, -b-.1, T, .9, .6, .6, olive)
    solid(1.6, -b-.1, T+.3, .9, .6, .6)
    box(0, -b-.7, T+.55, 1.1, .04, .8, ochre)
    fk.point('post.1', 1.2, 1.2, T)
    fk.point('roof', 1.2, -.6, T)


def broken(a, b, tops, t=.42, holes=(), c=None, z=0., seed=1):
    """A wall that has come down: tops are (0 to 1 along it, height); holes (from, to, sill, head) in metres."""
    a, b, rng = Vector((*a, 0)), Vector((*b, 0)), random.Random(seed)
    long = (b-a).length
    u = (b-a)/long
    v = Vector((u.y, -u.x, 0))
    turn = math.degrees(math.atan2(v.x, v.y))
    line = [(q*long, h) for q, h in tops]
    fine_ = []
    for (s0, h0), (s1, h1) in zip(line, line[1:]):
        n = max(1, round((s1-s0)/.75))
        for i in range(n):
            q = i/n
            fine_.append((s0+(s1-s0)*q, h0+(h1-h0)*q+(rng.uniform(-.22, .22) if 0 < s0+(s1-s0)*q < long else 0)))
    fine_.append(line[-1])
    top = lambda s: next(h0+(h1-h0)*(s-s0)/(s1-s0) for (s0, h0), (s1, h1) in zip(fine_, fine_[1:]) if s <= s1+1e-6)
    cuts = sorted({s for s, _ in fine_} | {s for h in holes for s in h[:2]})
    at = lambda s, q, h: tuple(a+u*s+v*q+Vector((0, 0, z+h)))
    solids = []
    for s0, s1 in zip(cuts, cuts[1:]):
        if s1-s0 < 1e-4:
            continue
        m = (s0+s1)/2
        h0, h1 = top(s0+1e-5), top(s1-1e-5)
        spans_ = [(-.6, None)]
        for f, g, sill, head in holes:
            if f < m < g:
                spans_ = ([(-.6, sill)] if sill > 0 else [])+([(head, None)] if min(h0, h1) > head+.1 else [])
        for lo, hi in spans_:
            t0, t1 = (h0, h1) if hi is None else (min(hi, h0), min(hi, h1))
            for q, o in ((t/2, 1), (-t/2, -1)):
                face([at(s0, q, lo), at(s1, q, lo), at(s1, q, t1), at(s0, q, t0)], c or brick, v*o)
            face([at(s0, -t/2, t0), at(s1, -t/2, t1), at(s1, t/2, t1), at(s0, t/2, t0)], core if hi is None else brick, (0, 0, 1))
            if lo > 0:
                face([at(s0, -t/2, lo), at(s1, -t/2, lo), at(s1, t/2, lo), at(s0, t/2, lo)], brick, (0, 0, -1))
            for s, o in ((s0, -1), (s1, 1)):
                e = s+o*.01
                bare = e < 0 or e > long or any(f < e < g for f, g, *_ in holes)
                if bare:
                    hh = t0 if o < 0 else t1
                    face([at(s, -t/2, lo), at(s, t/2, lo), at(s, t/2, hh), at(s, -t/2, hh)], core if e < 0 or e > long else brick, u*o)
            solids.append([s0, s1, lo, (t0+t1)/2])
    joined = []
    for r in solids:
        if joined and abs(joined[-1][1]-r[0]) < 1e-4 and abs(joined[-1][2]-r[2]) < 1e-4 and abs(joined[-1][3]-r[3]) < .3:
            joined[-1][1] = r[1]
        else:
            joined.append(r)
    for s0, s1, lo, hi in joined:
        solid(*at((s0+s1)/2, 0, (lo+hi)/2), s1-s0, t, hi-lo, turn)
    with fine():                                                            # where the plaster fell off
        for i in range(max(1, round(long/3))):
            s = rng.uniform(.5, long-.5)
            if any(f-.5 < s < g+.5 for f, g, *_ in holes) or top(s) < 1.6:
                continue
            q, w, h = rng.uniform(.4, top(s)-.9), rng.uniform(.3, .55), rng.uniform(.25, .5)
            o = rng.choice(sides)
            pts = [at(s+w*math.cos(k)*rng.uniform(.7, 1.2), o*(t/2+.012), q+h*math.sin(k)*rng.uniform(.7, 1.2)) for k in (i_*math.tau/7 for i_ in range(7))]
            face(pts, core, v*o)


@piece('A wall that has come down, 6 m: from full cover to low')
def ruin_wall():
    broken((3, 0), (-3, 0), [(0, 3.1), (.3, 2.9), (.45, 2.0), (.7, 1.3), (1, 1.0)], holes=[(.8, 2., 1.1, 2.2)], seed=3)
    rubble(-1.2, .9, 1.3, 12, 4, high=.45)
    rubble(1., -.9, 1., 7, 5, high=.35)


@piece('Corner of a ruined house, 5 by 5 m')
def ruin_corner():
    broken((2.5, 2.3), (-2.5, 2.3), [(0, .9), (.3, 1.5), (.6, 3.2), (1, 5.2)], holes=[(2.9, 4.1, .95, 2.3)], seed=6)
    broken((-2.3, 2.3), (-2.3, -2.7), [(0, 5.2), (.3, 4.6), (.55, 2.6), (.8, 1.5), (1, .8)], holes=[(1.2, 2.4, 0, 2.5)], seed=7)
    beam((-2.2, 1.6, 3.0), (.6, 1.6, 2.75), .2, .24, tile)
    beam((-2.2, .7, 3.0), (-.3, .8, 1.9), .2, .24, tile)
    box(-1.7, 1.75, 3.2, 1.1, 1.0, .1, plank, 4, 0, 3)
    rubble(-.6, .6, 1.9, 22, 8, high=.8)
    solid(-.7, .7, .25, 1.6, 1.6, .5)


@piece('A ruined house of two floors, 12 by 9 m: three ways in, a piece of the upper floor and its stair')
def ruin_house():
    slab(-6, -4.5, 6, 4.5, .08, core, 1.2, core)
    # going round counterclockwise; the front has a wide breach
    broken((6, 4.3), (-6, 4.3), [(0, 6.4), (.2, 6.1), (.34, 4.2), (.45, 1.), (.62, .5), (.72, 2.2), (.86, 3.6), (1, 4.2)], holes=[(1.2, 2.4, 1.1, 2.3), (2.9, 3.9, 4.3, 5.4)], seed=11)
    broken((-6, -4.3), (6, -4.3), [(0, 3.4), (.25, 3.2), (.4, 4.4), (.7, 6.6), (1, 6.8)], holes=[(1.8, 3.4, 0, 2.6), (7.4, 8.6, 1.1, 2.3), (9.2, 10.4, 4.3, 5.4)], seed=12)
    broken((5.8, -4.1), (5.8, 4.1), [(0, 6.8), (.5, 6.9), (1, 6.4)], holes=[(.5, 2., 0, 2.6), (5.2, 6.4, 4.3, 5.4)], seed=13)
    broken((-5.8, 4.1), (-5.8, -4.1), [(0, 4.2), (.2, 2.6), (.45, 1.1), (.7, 1.8), (1, 3.4)], seed=14)
    broken((.6, -4.1), (.6, -.6), [(0, 5.), (.6, 3.4), (1, 3.3)], t=.3, seed=15)
    # What is left of the upper floor.
    F = 3.3
    slab(.8, -4.1, 5.6, -1.47, F, plank, .22, tile)
    slab(2.6, -1.47, 5.6, 4.1, F, plank, .22, tile, holes=[(3.9, -1.47, 5.6, 2.2)])
    with fine():
        for x in (1.1, 1.9, 2.4):
            beam((x, -1.6, F-.12), (x, -.9+.4*x % .9, F-.14), .16, .2, tile)
    stairs(4.75, 3.3, .08, F, 180, tile, w=1.5, rails='', step=plank)
    for x, y in ((2.7, 4.), (2.7, -1.3)):
        block(x, y, 0, F-.2, .26, .26, tile)
    for a, b in (((-5.6, 1.2, 1.2), (-1.4, -.8, .2)), ((-4.8, 3.6, 2.6), (-2.2, -.2, .15)), ((.2, 3., .1), (1.8, -3.9, 5.9))):
        beam(a, b, .2, .26, tile)
    rubble(-3.4, 1.6, 2.4, 34, 16, high=1.1, z=.08)
    solid(-3.4, 1.6, .45, 2., 2., .9)
    rubble(-1.2, 5.2, 1.9, 18, 17, high=.6)
    rubble(-7., -1., 1.5, 14, 18, high=.5)
    case(1.6, -3.6, F, .9, .7, .6, olive, 10)
    fk.block(2.2, -2.8, .08, .9, 1.8, .8, plank)
    bags([(3.2, 3.9), (4.8, 3.9)], 3, F, 9)
    fk.point('door', -3.4, -4.1, .08, 180)
    fk.point('door.2', 5.7, -2.85, .08, 90)
    fk.point('post.1', 3.4, 2.8, F)
    fk.point('roof', 3., -2., F)


def drape(rows, c, thick=False):
    """A cloth through rows of points."""
    for a, b in zip(rows, rows[1:]):
        for i in range(len(a)-1):
            q = [Vector(a[i]), Vector(a[i+1]), Vector(b[i+1]), Vector(b[i])]
            face(q, c, (0, 0, 1))
            face([p-Vector((0, 0, .03)) for p in q], c, (0, 0, -1))


@piece('A field tent for eight: 6 by 9 m, bunks and a stove, open at both ends')
def tent():
    w, d, e, h = 3., 4.5, 1.9, 3.5
    n = 6
    for i in range(n):                                                    # roof cloth, sagging between its ridges
        y0, y1 = -d+2*d*i/n, -d+2*d*(i+1)/n
        ym = (y0+y1)/2
        for s in sides:
            for (ya, sa), (yb, sb) in (((y0, 0), (ym, .09)), ((ym, .09), (y1, 0))):
                rows = [[(s*w*q, y, h+(e-h)*q-sg*math.sin(q*math.pi) if q < 1 else e) for q in (0, .33, .66, 1)] for y, sg in ((ya, sa), (yb, sb))]
                for a in range(3):
                    f = [rows[0][a], rows[0][a+1], rows[1][a+1], rows[1][a]]
                    face(f, canvas, (s, 0, 2))
                    face([(x-s*.02, y, z-.04) for x, y, z in f], canvas, (-s, 0, -2))
            face([(s*w, y0, e), (s*w, y1, e), (s*(w+.12), y1, 0), (s*(w+.12), y0, 0)], canvas, (s, 0, 0))
            face([(s*(w-.05), y0, e), (s*(w-.05), y1, e), (s*(w+.07), y1, 0), (s*(w+.07), y0, 0)], canvas, (-s, 0, 0))
    for s in sides:
        solid(s*(w+.03), 0, e/2, .16, 2*d, e)
        t = math.degrees(math.atan2(h-e, w))
        solid(s*w/2, 0, (h+e)/2-.05, math.hypot(w, h-e), 2*d, .1, roll=s*t)
        for y in (-d, d):                                                # half shut ends
            o = 1 if y > 0 else -1
            pts = [(s*w, y, 0), (s*w, y, e), (s*1.05, y, e+(h-e)*(1-1.05/w)), (s*1.25, y, 0)]
            face(pts, canvas, (0, o, 0))
            face([(x, y-o*.03, z) for x, _, z in pts], canvas, (0, -o, 0))
            solid(s*2.1, y, .95, 1.8, .12, 1.9)
    for y in (-d, 0, d):
        bar((0, y, 0), (0, y, h+.15), .05, log)
    solid(0, 0, 1.5, .12, .12, 3.)
    with fine():
        for y in range(-4, 5, 2):
            for s in sides:
                bar((s*w, y, e), (s*(w+1.5), y+.1, 0), .015, rope, 4)
                box(s*(w+1.5), y+.1, .1, .06, .06, .3, log)
        for y in (-3, -1, 1.6):                                            # bunks
            for s in sides:
                box(s*2.2, y, .42, .8, 1.8, .08, canvas)
                box(s*2.2, y-.1, .5, .74, 1.3, .08, blanket)
                box(s*2.2, y+.68, .53, .5, .34, .1, plate)
                for k in (-.75, .75):
                    box(s*2.2, y+k, .2, .8, .06, .4, log)
    for y in (-3, -1, 1.6):
        for s in sides:
            solid(s*2.2, y, .27, .8, 1.8, .54)
    lathe(.0, 1.3, [(.28, 0), (.28, .7), (.1, .8), (.07, 3.9), (.14, 3.95), (0, 4.05)], iron, 10)
    solid(0, 1.3, .4, .56, .56, .8)
    case(1.9, 3.6, 0, 1, .7, .6, olive, 90)
    solid(1.9, 3.6, .3, .7, 1., .6)
    fk.point('work.1', .75, 1.3, 0, 270)


@piece('A tent for two')
def tent_small():
    w, d, h = 1.25, 1.7, 1.6
    for s in sides:
        f = [(0, -d, h), (0, d, h), (s*w, d*1.05, 0), (s*w, -d*1.05, 0)]
        face(f, canvas, (s, 0, 1))
        face([(x-s*.03, y, z-.02) for x, y, z in f], canvas, (-s, 0, -1))
    face([(0, -d, h), (w, -d*1.05, 0), (-w, -d*1.05, 0)], canvas, (0, -1, 0))
    face([(0, d, h), (w, d*1.05, 0), (.35, d*1.05, 0)], canvas, (0, 1, 0))
    with fine():
        bar((0, d, 0), (0, d, h+.1), .03, log)
        for s in sides:
            bar((0, s*d, h), (0, s*(d+1.2), 0), .012, rope, 4)
        box(.3, 0, .1, .6, 1.8, .12, blanket)
    solid(0, 0, .5, 1.6, 3.4, 1.)
    solid(0, 0, 1.2, .6, 3.4, .6)


@piece('A camouflage net on six poles, 10 by 8 m: one stands and parks under it')
def net_():
    rng = random.Random(5)
    nx, ny = 10, 8
    def z(i, j):
        x, y = i/nx*2-1, j/ny*2-1
        near = min(math.hypot(x-px, (y-py)*.8) for px in (-1, 0, 1) for py in (-1, 1))
        return 4.9-.75*min(1, near*1.6)**.8-.05*rng.random()
    g = [[Vector((-5+10*i/nx+rng.uniform(-.1, .1), -4+8*j/ny+rng.uniform(-.1, .1), z(i, j))) for i in range(nx+1)] for j in range(ny+1)]
    tones = (canvas, blanket, bank, canvas)
    for j in range(ny):
        for i in range(nx):
            q = [g[j][i], g[j][i+1], g[j+1][i+1], g[j+1][i]]
            if rng.random() < .1:
                q = q[:3]
            m = sum(q, Vector())/len(q)
            q = [p+(m-p)*rng.uniform(0, .12) for p in q]
            c = rng.choice(tones)
            face(q, c, (0, 0, 1))
            face([p-Vector((0, 0, .02)) for p in q], c, (0, 0, -1))
    for x in (-5, 0, 5):
        for y in (-4, 4):
            bar((x, y, -.3), (x, y, 5.), .06, log)
            solid(x, y, 2.4, .16, .16, 5)
            with fine():
                s = 1 if y > 0 else -1
                bar((x, y, 4.9), (x+x*.25, y+s*2., 0), .015, rope, 4)
    with fine():
        for i in range(nx+1):
            for j in (0, ny):
                p = g[j][i]
                box(p.x, p.y, p.z-.25, .3, .02, .5, rng.choice(tones), rng.uniform(-30, 30))


# ---- supplies and machines ---------------------------------------------------------------------------------------

@piece('A fuel stand: a tank on its cradle in a bund, two pumps under a small roof')
def fuelstand():
    slab(-3.4, -2.4, 3.4, 2.6, .1, old, 1.2)
    for a, b in (((-3.4, -2.4), (3.4, -2.4)), ((3.4, -2.4), (3.4, .5)), ((3.4, .5), (-3.4, .5)), ((-3.4, .5), (-3.4, -2.4))):
        fk.wall(a, b, .1, .5, old, t=.24)
    r, z = 1.05, 1.75
    ends = []
    for i in range(16):                                                    # the tank lies along X
        a, b = math.tau*i/16, math.tau*(i+1)/16
        p, q = (r*math.sin(a), r*math.cos(a)), (r*math.sin(b), r*math.cos(b))
        face([(-2.6, -.95+p[0], z+p[1]), (2.6, -.95+p[0], z+p[1]), (2.6, -.95+q[0], z+q[1]), (-2.6, -.95+q[0], z+q[1])], ochre if i in (3, 4, 11, 12) else plate, (0, p[0]+q[0], p[1]+q[1]))
        for s in sides:
            face([(s*2.6, -.95+p[0], z+p[1]), (s*2.6, -.95+q[0], z+q[1]), (s*2.85, -.95+q[0]*.6, z+q[1]*.6), (s*2.85, -.95+p[0]*.6, z+p[1]*.6)], plate, (s, 0, 0))
            ends.append((s*2.85, -.95+p[0]*.6, z+p[1]*.6))
    for s in sides:
        face([p for p in ends if p[0]*s > 0], plate, (s, 0, 0))
        fk.block(s*1.7, -.95, .1, 1.1, .3, 1.5, old)
    solid(0, -.95, z, 5.4, 1.75, 1.75)
    for x in (-1.5, 1.5):                                                  # pumps
        fk.block(x, 1.4, .1, 1.7, .7, .5, ochre, bevel=.04)
        with fine():
            box(x, 1.67, 1.35, .5, .03, .3, dark)
            box(x, 1.69, 1.35, .4, .02, .2, screen)
            box(x+.38, 1.45, 1.1, .1, .16, .34, iron)
            for p, q in (((x+.4, 1.5, 1.), (x+.55, 1.75, .3)), ((x+.55, 1.75, .3), (x+.3, 1.95, .16)), ((x+.3, 1.95, .16), (x-.1, 1.8, .4))):
                bar(p, q, .03, black, 5)
    for x in (-3, 3):
        fk.block(x, 1.4, .1, 3.9, .16, .16, iron)
    box(0, 1.35, 4., 7, 2.8, .14, prefab, tilt=-4)
    solid(0, 1.35, 4., 7, 2.8, .16, 0, -4)
    with fine():
        box(0, 2.78, 3.95, 7, .06, .4, ochre)
        letters('FUEL', 0, 2.8, 3.95, .34, 0, dark)
        fk.pipe([(0, -.95, .7), (0, .9, .3), (1.5, .9, .3), (1.5, 1.4, .3)], .07, iron, 6)
        bar((2., -.95, z+1), (2., -.95, z+1.7), .06, iron)
        box(0, 1.2, 3.8, 1.6, .2, .08, lamp)
        lathe(2.7, 2.1, [(.12, .1), (.12, .6), (.05, .7), (0, .72)], red, 8)
    fk.point('work.1', -1.5, 2.5, .1, 180)


@piece('A generator on its sledge')
def generator():
    for s in sides:
        box(0, s*.62, .12, 3.2, .16, .24, iron)
    box(-.35, 0, .95, 2.2, 1.3, 1.4, drab, bevel=.05)
    box(1.15, 0, .85, .8, 1.2, 1.2, plate, bevel=.04)
    solid(.05, 0, .85, 3.2, 1.36, 1.7)
    with fine():
        for s in sides:
            for i in range(5):
                box(-.9+.28*i, s*.66, 1.1, .2, .03, .7, dark)
        box(1.56, 0, 1.1, .03, .7, .5, dark)
        box(1.58, .1, 1.15, .02, .3, .2, screen)
        box(1.58, -.22, 1.15, .02, .08, .08, amber)
        fk.pipe([(-1.1, .3, 1.6), (-1.1, .3, 2.1), (-1.4, .3, 2.3)], .08, rusty, 6)
        for p, q in (((1.5, .4, .3), (2.2, .6, .04)), ((2.2, .6, .04), (3.2, .3, .04)), ((3.2, .3, .04), (3.9, .7, .04))):
            bar(p, q, .045, black, 5)
        letters('GEN', -.35, .655, 1.5, .24, 0, ochre)
    fk.point('work.1', 2.3, -.5, 0, 270)


@piece('Fuel drums on the ground, low cover')
def drums():
    rng = random.Random(3)
    for x, y, c, h in ((-.75, .1, drab, .9), (-.1, .25, ochre, .9), (.55, .05, drab, .9), (-.45, -.5, rusty, .9), (.22, -.45, drab, .9)):
        lathe(x, y, [(.29, 0), (.29, .28), (.31, .3), (.29, .32), (.29, .58), (.31, .6), (.29, .62), (.29, h), (.25, h), (.25, h-.03), (0, h-.03)], c, 12)
    fk.solid(-.1, -.1, .45, 1.8, 1.1, .9)
    for i in range(12):                                                     # one lies there
        a, b = math.tau*i/12, math.tau*(i+1)/12
        face([(1.2, -.4+.29*math.cos(a), .29+.29*math.sin(a)), (2.1, -.3+.29*math.cos(a), .29+.29*math.sin(a)), (2.1, -.3+.29*math.cos(b), .29+.29*math.sin(b)), (1.2, -.4+.29*math.cos(b), .29+.29*math.sin(b))], rusty, (0, math.cos(a), math.sin(a)))
    for x, y in ((1.2, -.4), (2.1, -.3)):
        face([(x, y+.29*math.cos(math.tau*i/12), .29+.29*math.sin(math.tau*i/12)) for i in range(12)], rusty, (x-1.6, 0, 0))
    solid(1.65, -.35, .28, .95, .58, .56)


@piece('A light mast on its trailer')
def lightmast():
    box(0, 0, .55, 1.3, 2.1, .5, drab, bevel=.05)
    solid(0, 0, .5, 1.4, 2.2, .9)
    for s in sides:
        for i in range(12):
            a, b = math.tau*i/12, math.tau*(i+1)/12
            face([(s*.7, .33*math.cos(a), .33+.33*math.sin(a)), (s*.9, .33*math.cos(a), .33+.33*math.sin(a)), (s*.9, .33*math.cos(b), .33+.33*math.sin(b)), (s*.7, .33*math.cos(b), .33+.33*math.sin(b))], black, (0, math.cos(a), math.sin(a)))
        face([(s*.9, .33*math.cos(math.tau*i/12), .33+.33*math.sin(math.tau*i/12)) for i in range(12)], black, (s, 0, 0))
    box(0, 0, 3.6, .16, .16, 6, iron)
    solid(0, 0, 3.6, .2, .2, 6)
    box(0, 0, 6.6, 1.7, .1, .1, iron)
    for x in (-.65, -.22, .22, .65):
        box(x, .1, 6.6, .36, .14, .3, dark, 0, -20)
        box(x, .18, 6.58, .3, .03, .24, lamp, 0, -20)
    with fine():
        for s in sides:
            beam((s*.6, 0, .4), (s*1.3, .2*s, .05), .08, .08, iron)
        beam((0, -1, .5), (0, -2, .35), .1, .1, iron)


@piece('Camp kitchen: a stove, a table with two benches, water cans, under a tarpaulin')
def mess():
    fk.block(0, 0, .72, .8, 2.4, .9, plank)
    for s in sides:
        box(s*1., 0, .36, .1, .8, .72, log)
        box(0, s*.85, .42, 2.4, .34, .07, plank)
        with fine():
            for k in sides:
                box(k*1., s*.85, .2, .08, .3, .4, log)
        solid(0, s*.85, .22, 2.4, .34, .44)
    solid(0, 0, .4, 2.3, .8, .7)
    with fine():
        for x, y, r, h, c in ((-.7, .1, .1, .1, plate), (-.2, -.2, .05, .14, ochre), (.3, .15, .1, .1, plate), (.8, -.1, .16, .2, iron)):
            lathe(x, y, [(r, .8), (r, .8+h), (0, .8+h)], c, 8)
        box(.45, -.2, .815, .5, .36, .01, paper, 12)
    fk.block(2.2, .1, 0, .85, .8, 1.3, iron)
    lathe(2.2, -.2, [(.22, .85), (.24, 1.2), (.2, 1.22), (0, 1.22)], plate, 10)
    with fine():
        box(2.2, .3, .87, .5, .4, .03, rusty)
        fk.pipe([(2.45, .6, .8), (2.45, .6, 2.9)], .06, iron, 6)
        for i in range(3):
            box(-1.9, -.5+.45*i, .24, .2, .36, .46, drab, 4*i)
            box(-1.9, -.5+.45*i, .5, .05, .2, .06, dark, 4*i)
    solid(-1.9, 0, .25, .3, 1.3, .5)
    for x, y in ((-2.7, -1.7), (2.9, -1.7), (-2.7, 1.7), (2.9, 1.7)):
        h = 3. if y > 0 else 2.5
        bar((x, y, -.2), (x, y, h), .045, log)
        solid(x, y, h/2, .12, .12, h)
    n = 6
    rows = [[(-2.8+5.8*i/n, y, z_-.22*math.sin(math.pi*i/n)*(1 if k in (0, 2) else 1.3)) for i in range(n+1)] for k, (y, z_) in enumerate(((-1.8, 2.5), (0, 2.75), (1.8, 3.)))]
    drape(rows, net)
    fk.point('work.1', 2.2, -.95, 0)


@piece('A table with a map, a radio and a lantern: where a crossing is run from in the field')
def maptable():
    box(0, 0, .8, 1.8, 1., .06, plank)
    for sx in sides:
        for sy in sides:
            box(sx*.8, sy*.4, .4, .08, .08, .8, log)
    solid(0, 0, .42, 1.8, 1., .84)
    with fine():
        box(-.2, .05, .84, 1.1, .7, .01, paper, 5)
        box(-.35, .1, .85, .4, .03, .01, red, 30)
        box(-.1, -.05, .85, .5, .03, .01, green, -20)
        box(.65, .15, 1., .4, .3, .34, drab)
        box(.65, -.01, 1.02, .3, .02, .16, dark)
        bar((.8, .25, 1.1), (.8, .25, 2.), .012, iron, 4)
        lathe(-.75, -.3, [(.07, .83), (.07, .9), (.06, .9), (.06, 1.08), (.08, 1.1), (0, 1.16)], amber, 8)
    fk.point('work.1', 0, -.95, 0)


@piece('A camp fire with three logs to sit on')
def campfire():
    rng = random.Random(2)
    for i in range(9):
        a = math.tau*i/9
        box(.55*math.cos(a), .55*math.sin(a), .08, .26, .2, .22, core, math.degrees(-a)+rng.uniform(-20, 20))
    for i in range(4):
        beam((.35*math.cos(i*1.7), .35*math.sin(i*1.7), .06), (-.1*math.cos(i*1.7), -.1*math.sin(i*1.7), .3), .09, .09, burnt)
    box(0, 0, .08, .4, .4, .1, amber, 30)
    for a in (30, 150, 270):
        p = fk._turned(a) @ Vector((0, 1.7, 0))
        box(p.x, p.y, .2, 1.5, .34, .34, log, a, hard=True, bevel=.06)
    with fine():
        for s in sides:
            bar((s*.7, 0, 0), (s*.06, 0, 1.3), .025, iron, 5)
        bar((0, 0, 1.25), (0, 0, .75), .012, iron, 4)
        lathe(0, 0, [(.1, .5), (.14, .55), (.14, .72), (0, .72)], iron, 8)


# ---- along the roads ----------------------------------------------------------------------------------------------

@piece('A gate over the highway, 13 m clear: two posts and a lifted bar on each side')
def gate():
    for s in sides:
        fk.tier(s*7.1, 0, -.6, 3.4, 1.1, 1.5, .9, 1.2, concrete)
        box(s*7.1, 0, 3.5, 1.05, 1.4, .2, iron)
        box(s*7.1, .5, 3.75, .3, .3, .3, amber)
        with fine():
            for i in range(4):
                box(s*7.1, .66, .6+.6*i, 1., .04, .28, (red, line)[i % 2])
                box(s*7.1, -.66, .6+.6*i, 1., .04, .28, (red, line)[i % 2])
        beam((s*6.4, -.9, 1.1), (s*6.2, -.9, 7.4), .16, .16, line)                    # the bar, up
        with fine():
            for i in range(6):
                beam((s*(6.4-.03*i), -.9, 1.6+.95*i), (s*(6.38-.03*i), -.9, 2.05+.95*i), .18, .18, red)
        fk.block(s*6.55, -1., -.3, 1.2, .5, .5, drab)
        solid(s*6.3, -.9, 4.2, .2, .2, 6.2)
    fk.point('post.1', 8.4, .3, 0)


@piece('Fence of posts and wire, 4 m')
def fence():
    for x in (-2, 2):
        box(x, 0, 1.05, .1, .1, 2.5, iron)
    for z in (.1, 2.1):
        bar((-2, 0, z), (2, 0, z), .025, mesh, 5)
    with fine():
        for i in range(13):
            x = -2+i*4/12
            beam((x, 0, .1), (min(2, x+2.), 0, .1+min(2., 2-x)), .018, .018, mesh)
            beam((x, 0, .1), (max(-2, x-2.), 0, .1+min(2., x+2)), .018, .018, mesh)
        for y in (.12, .24):
            bar((-2, y, 2.2+y), (2, y, 2.2+y), .012, wire, 4)
        for x in (-2, 2):
            beam((x, 0, 2.2), (x, .28, 2.5), .05, .05, iron)
    solid(0, 0, 1.1, 4.1, .1, 2.2)


@piece('Coils of wire on stakes, 4 m')
def wire_coil():
    rng = random.Random(8)
    for k, (y, z) in enumerate(((-.3, .42), (.3, .42), (0, .95))):
        n = 34
        pts = [(-2+4*i/n, y+.38*math.cos(i*1.15+k), z+.38*math.sin(i*1.15+k)) for i in range(n+1)]
        for a, b in zip(pts, pts[1:]):
            bar(a, b, .014, wire, 3)
    for x in (-1.7, 0, 1.7):
        box(x, 0, .6, .07, .07, 1.5, rusty, 45)
    solid(0, 0, .6, 4, 1.1, 1.2)


def signpost(x, h=3.):
    box(x, 0, h/2, .1, .1, h+.6, iron)
    solid(x, 0, h/2, .14, .14, h)


@piece('Road sign: a bend ahead')
def sign_bend():
    signpost(0)
    r = .62
    pts = [(0, .07, 2.75+r), (r, .07, 2.75), (0, .07, 2.75-r), (-r, .07, 2.75)]
    face(pts, ochre, (0, 1, 0))
    face([(x, .05, z) for x, _, z in pts], iron, (0, -1, 0))
    with fine():
        for a, b in (((-.18, 2.42), (-.18, 2.75)), ((-.18, 2.75), (.12, 2.95)), ((.12, 2.95), (.28, 2.78)), ((.12, 2.95), (.0, 3.12))):
            beam((a[0], .085, a[1]), (b[0], .085, b[1]), .02, .09, dark)


@piece('Road sign: a narrow bridge ahead')
def sign_bridge():
    signpost(0)
    box(0, .07, 2.75, 1.1, .04, .9, ochre)
    with fine():
        box(0, .095, 2.75, 1., .01, .8, dark)
        box(0, .1, 2.75, .96, .01, .76, ochre)
        for s in sides:
            for a, b in (((s*.34, 2.45), (s*.16, 2.62)), ((s*.16, 2.62), (s*.16, 2.88)), ((s*.16, 2.88), (s*.34, 3.05))):
                beam((a[0], .11, a[1]), (b[0], .11, b[1]), .02, .07, dark)


@piece('Kilometre stone')
def kmpost():
    fk.tier(0, 0, -.3, .95, .42, .3, .36, .24, stone)
    box(0, 0, 1.0, .36, .24, .14, ochre, bevel=.04)
    with fine():
        letters('KM', 0, .145, .68, .2, 0, dark)
        letters('KM', 0, -.145, .68, .2, 180, dark)


@piece('A cairn with a stake: the way of a trail')
def cairn():
    rng = random.Random(6)
    for i in range(9):
        r = .5*(1-i/10)
        box(rng.uniform(-.08, .08), rng.uniform(-.08, .08), .1+.13*i, 1.3*r+.15, 1.2*r+.12, .17, core, rng.uniform(0, 180), rng.uniform(-6, 6), rng.uniform(-6, 6))
    solid(0, 0, .55, .7, .7, 1.1)
    bar((.1, 0, .9), (.16, 0, 2.3), .03, log)
    box(.18, .0, 2.1, .03, .36, .2, red, 90)


for id_, name_, sub_ in (('x0', 'ICEHOOK', 'RADAR   PLOUGH   CLOSED IN STORM'), ('x1', 'STILLWATER', 'RELAY   BRIDGE 150 M   12 T'), ('x2', 'LONG SCREE', 'WINCH   LOOKOUT   FALLING ROCK'),
                         ('y0', 'GLASS GALLERY', ''), ('y1', 'BROAD CAUSEWAY', ''), ('y2', 'WARDEN FORD', ''), ('z0', 'TIMBER GAP', ''), ('z1', 'GREAT LEVEL', ''), ('z2', 'SHELL LEVEE', '')):
    def board(name=name_, sub=sub_, key=id_):
        for s in sides:
            box(s*1.9, 0, 1.4, .16, .16, 3.4, iron)
            solid(s*1.9, 0, 1.5, .2, .2, 3.)
            fk.block(s*1.9, 0, -.4, .12, .5, .5, old)
        for k in sides:
            box(0, k*.12, 2.45, 4.4, .06, 1.3, green)
            with fine():
                for z in (1.84, 3.06):
                    box(0, k*.155, z, 4.3, .01, .05, line)
                t = 0 if k > 0 else 180
                letters(name, 0, k*.155, 2.62 if sub else 2.5, min(.78, 8.2/len(name)), t, line)
                if sub:
                    letters(sub, 0, k*.155, 2.08, .22, t, ochre)
        solid(0, 0, 2.45, 4.4, .3, 1.3)
        with fine():
            box(-2.32, 0, 2.45, .1, .34, 1.4, ochre)
            box(2.32, 0, 2.45, .1, .34, 1.4, ochre)
    piece(f'The board at the road into {name_.title()}', f'board_{id_}')(board)


@piece('A flag on its pole, 9 m, of whoever holds the place: a plain cloth')
def flag():
    fk.tier(0, 0, -.6, .35, 1., 1., .7, .7, concrete)
    lathe(0, 0, [(.075, .3), (.045, 9.), (.1, 9.02), (.1, 9.14), (0, 9.2)], iron, 8)
    solid(0, 0, 4.5, .16, .16, 9)
    with fk.mark('flag'):
        waving(0, .06, 8.8, 3.2, 1.9)
    with fine():
        bar((.1, 0, 1.2), (.08, 0, 8.8), .01, rope, 4)
        box(.09, 0, 1.2, .05, .14, .05, iron)


def waving(x, y0, top, long, high, turn=0):
    """A cloth that flies towards +Y from the pole."""
    n, m = 10, 3
    r = fk._turned(turn)
    def at(i, j):
        q, p = i/n, j/m
        return Vector((x, 0, 0))+r @ Vector((.26*math.sin(q*7.5+p*.7)*q**.7, y0+long*q*(1-.03*p), top-high*p-.32*q*q*long*.3+.05*math.sin(q*9)))
    for i in range(n):
        for j in range(m):
            q = [at(i, j), at(i+1, j), at(i+1, j+1), at(i, j+1)]
            face(q, cloth, r @ Vector((1, 0, 0)))
            face([p-r @ Vector((.012, 0, 0)) for p in q], cloth, r @ Vector((-1, 0, 0)))


@piece('A long cloth on a mast, 6 m, of whoever holds the place')
def flag_pennant():
    fk.block(0, 0, -.4, .2, .5, .5, concrete)
    box(0, 0, 3.1, .1, .1, 6.2, iron)
    solid(0, 0, 3, .16, .16, 6)
    box(0, .5, 6., .06, 1.1, .06, iron)
    with fk.mark('flag'):
        n = 7
        for i in range(n):
            a, b = i/n, (i+1)/n
            f = lambda q, y: (.10*math.sin(q*5+y)*q, y, 5.95-3.4*q)
            for o in sides:
                face([(p[0]+o*.008, p[1], p[2]) for p in (f(a, .08), f(a, .98), f(b, .98), f(b, .08))], cloth, (o, 0, 0))


@piece('A cloth on a wall, 1.4 by 3 m, of whoever holds the place; its back is at 0')
def flag_wall():
    box(0, .08, 3.05, 1.6, .06, .06, iron)
    with fine():
        for s in sides:
            box(s*.6, .04, 3.05, .05, .1, .05, iron)
    with fk.mark('flag'):
        n = 6
        for i in range(n):
            a, b = 3.*i/n, 3.*(i+1)/n
            y = lambda q: .1+.03*math.sin(q*3)
            face([(-.7, y(a), 3.02-a), (.7, y(a), 3.02-a), (.7, y(b), 3.02-b), (-.7, y(b), 3.02-b)], cloth, (0, 1, 0))
            face([(-.7, y(a)-.01, 3.02-a), (.7, y(a)-.01, 3.02-a), (.7, y(b)-.01, 3.02-b), (-.7, y(b)-.01, 3.02-b)], cloth, (0, -1, 0))
    solid(0, .05, 3.05, 1.6, .1, .1)


# ---- culverts ------------------------------------------------------------------------------------------------------

@piece('A culvert one can walk through, 3 m wide and 2.5 m high: 8 m of it; its road lies at 3.1')
def culvert():
    slab(-1.9, -4, 1.9, 4, .05, old, .5)
    for s in sides:
        fk.block(s*1.7, 0, .0, 2.6, .4, 8, concrete)
        with fine():
            fk.pipe([(s*1.42, -4, 2.3+.2*s), (s*1.42, 4, 2.3+.2*s)], .06, iron, 6)
    slab(-1.95, -4, 1.95, 4, 3.0, old, .45, concrete)
    with fine():
        for y in (-2, 2):
            box(-1.46, y, 2.2, .1, .5, .18, iron)
            box(-1.4, y, 2.2, .05, .4, .1, amber)


@piece('Mouth of a culvert, its wings and a rail over it')
def culvert_end():
    """0 is where the culvert ends; the mouth looks to +Y."""
    for s in sides:
        fk.block(s*2., .25, -.6, 3.5, 1., .5, old)
        for _ in range(1):
            a, b = Vector((s*1.75, .4, 0)), Vector((s*3.6, 4.2, 0))
            u = (b-a).normalized()
            for q, sg in ((0., -1), (.36, 1)):
                w = Vector((s*u.y*q, -abs(u.x)*q, 0))
                face([a+w+Vector((0, 0, -.6)), b+w+Vector((0, 0, -.6)), b+w+Vector((0, 0, .8)), a+w+Vector((0, 0, 3.5))], old, Vector((s*u.y, -abs(u.x), 0))*sg)
            w = Vector((s*u.y*.36, -abs(u.x)*.36, 0))
            face([a+Vector((0, 0, 3.5)), a+w+Vector((0, 0, 3.5)), b+w+Vector((0, 0, .8)), b+Vector((0, 0, .8))], old, (0, 0, 1))
            face([b+Vector((0, 0, -.6)), b+w+Vector((0, 0, -.6)), b+w+Vector((0, 0, .8)), b+Vector((0, 0, .8))], old, u)
            t = math.degrees(math.atan2(u.x, u.y))
            for q0, q1, h in ((0, .33, 3.1), (.33, .66, 2.2), (.66, 1, 1.3)):
                m = a+(b-a)*(q0+q1)/2+w/2
                solid(m.x, m.y, h/2-.3, .36, (b-a).length*(q1-q0), h+.6, t)
    fk.block(0, .25, 2.6, 3.5, 3.1, .5, old)
    fk.rail([(-2.4, .25), (2.4, .25)], 3.5, ochre)
    slab(-1.7, 0, 1.7, 4.2, .05, core, .6)
    with fine():
        box(0, .52, 3.05, 1., .05, .5, ochre)
    fk.point('door', 0, .3, .05)


# ---- wrecks --------------------------------------------------------------------------------------------------------

def wheel(m, axle, r=.55, w=.42, c=None):
    """A wheel: middle, which way its axle looks."""
    m, a = Vector(m), Vector(axle).normalized()
    u = a.orthogonal().normalized()
    v = a.cross(u)
    n = 12
    ring = [u*math.cos(math.tau*i/n)+v*math.sin(math.tau*i/n) for i in range(n)]
    for i in range(n):
        p, q = ring[i], ring[(i+1) % n]
        face([m+p*r-a*w/2, m+q*r-a*w/2, m+q*r+a*w/2, m+p*r+a*w/2], c or black, p+q)
        for s in sides:
            face([m+p*r+a*s*w/2, m+q*r+a*s*w/2, m+q*r*.55+a*s*w/2, m+p*r*.55+a*s*w/2], c or black, a*s)
            face([m+p*r*.55+a*s*w/2, m+q*r*.55+a*s*w/2, m+a*s*w*.3], rusty, a*s)


def hulk(wheels, cab=True, bed=True, load=True, seed=1):
    """A burnt six-wheel truck, 7.6 m, its nose to +Y."""
    rng = random.Random(seed)
    for s in sides:
        box(s*.5, -.2, .95, .16, 7.2, .28, burnt)
    for y in (-3.3, -1.9, -.2, 1.4, 3.):
        box(0, y, .95, 1., .14, .2, burnt)
    for i, (x, y) in enumerate(((1, 2.45), (-1, 2.45), (1, -1.3), (-1, -1.3), (1, -2.7), (-1, -2.7))):
        if wheels[i] == 1:
            wheel((x*1.05, y, .55), (1, 0, 0))
        elif wheels[i] == 2:
            wheel((x*1.05, y, .42), (1, 0, 0), .32, .3, rusty)
        box(x*.75, y, .6, .5, .2, .2, burnt)
    if cab:
        for s in sides:
            pts = [(1.55, 1.05), (3.6, 1.05), (3.75, 1.75), (3.15, 2.75), (1.6, 2.8), (1.55, 1.9)]
            x = s*1.2
            # a side with its window burnt out: strips round the hole
            hole = [(1.85, 1.95), (3.3, 1.95), (3.4, 2.0), (3.0, 2.55), (1.85, 2.6), (1.85, 2.2)]
            for a in range(6):
                b = (a+1) % 6
                for o in (0, -.06):
                    face([(x+s*o, *pts[a]), (x+s*o, *pts[b]), (x+s*o, *hole[b]), (x+s*o, *hole[a])], rusty if o == 0 else burnt, (s if o == 0 else -s, 0, 0))
        box(0, 3.62, 1.35, 2.4, .1, .7, rusty, 0, -8)
        box(0, 2.4, 2.8, 2.4, 1.7, .08, rusty, 0, rng.uniform(-3, 3), 3)
        box(0, 1.58, 1.9, 2.4, .08, 1.7, burnt)
        box(0, 2.6, 1.15, 2.3, 2., .1, burnt)
        with fine():
            box(0, 3.75, .95, 2.5, .2, .3, burnt, 0, 0, 3)
            for s in sides:
                box(s*.85, 3.7, 1.35, .34, .06, .24, black)
                box(s*.55, 2.5, 1.5, .5, .5, .6, burnt)
            bar((-.3, 3.1, 1.9), (.3, 3.1, 1.9), .03, black)
    if bed:
        box(0, -1.4, 1.22, 2.5, 5.0, .12, burnt)
        with fine():
            for i in range(9):
                box(-1.05+.26*i, -1.4, 1.3, .2, rng.uniform(3.6, 5.), .04, rng.choice((burnt, rusty, tile)))
        for s in sides:
            for y in (-3.8, -2.2, -.6, 1.):
                box(s*1.22, y, 1.7, .08, .1, .9, rusty, 0, rng.uniform(-10, 10), s*rng.uniform(-4, 10))
            box(s*1.24, -1.4, 1.5, .05, 4.9, .34, rusty)
        box(0, -3.92, 1.55, 2.4, .06, .5, rusty, 0, 8)
    if load:
        case(.4, -1., 1.3, 1.1, 1.1, .8, burnt, 8)
        case(-.6, -2.6, 1.3, 1., .9, .7, rusty, -12)
        beam((-.8, -.2, 1.35), (.9, -3., 1.6), .12, .12, tile)


def tipped(build, m):
    """Everything build() draws, moved by the matrix m."""
    old = set(fk.sk.bm.verts)
    build()
    for v in fk.sk.bm.verts:
        if v not in old:
            v.co = m @ v.co


@piece('A burnt truck on its rims')
def wreck_truck():
    m = fk.Matrix.Translation((0, 0, -.06)) @ fk._turned(0, -1.5, 3).to_4x4()
    tipped(lambda: hulk((2, 1, 0, 1, 2, 2), seed=3), m)
    solid(0, 2.55, 1.45, 2.5, 2.3, 2.7)
    solid(0, -1.4, .9, 2.55, 5.1, 1.75)
    rubble(1.7, -1, .9, 6, 3, rusty, high=.2)
    wheel((2.3, 1.2, .2), (.1, .1, 1), .55, .4)
    solid(2.3, 1.2, .2, 1, 1, .42)


@piece('A truck on its side, its load spilt: full cover')
def wreck_side():
    m = fk.Matrix.Translation((-.6, 0, 1.18)) @ fk._turned(0, 0, 86).to_4x4() @ fk.Matrix.Translation((0, 0, -.6))
    tipped(lambda: hulk((1, 1, 1, 0, 1, 1), load=False, seed=5), m)
    solid(.55, 2.55, 1.2, 2.5, 2.3, 2.45)
    solid(-.05, -1.4, 1.2, 1.5, 5., 2.4)
    for x, y, z, t, c in ((2.2, -.4, 0, 20, olive), (2.9, -1.9, 0, -14, pale), (2., -2.9, 0, 50, olive), (3.8, -.9, 0, 5, pale)):
        case(x, y, z, 1.1, .9, .8, c, t)
        solid(x, y, .4, 1.1, .9, .8, t)
    with fine():
        for i in range(6):
            box(2.6+.3*i, .9+.17*(i % 3), .03, .5, .3, .05, plank, i*31)


@piece('The cab of a truck, torn off, and one axle: low cover')
def wreck_cab():
    m = fk.Matrix.Translation((0, -2.6, -.75)) @ fk._turned(0, 6, -9).to_4x4()
    hulk((1, 0, 0, 0, 0, 0), bed=False, load=False, seed=7)
    gone = [v for v in fk.sk.bm.verts if v.co.y < 1.2]
    fk.bmesh.ops.delete(fk.sk.bm, geom=gone, context='VERTS')
    for v in fk.sk.bm.verts:
        v.co = m @ v.co
    solid(0, .1, .8, 2.5, 2.3, 1.7)
    beam((-1.6, -2.6, .3), (.9, -3.1, .55), .2, .2, burnt)
    wheel((-1.7, -2.6, .5), (1, .2, .1))
    solid(-1.5, -2.6, .5, .9, 1.1, 1.)
    rubble(.6, -2.2, 1.4, 9, 9, rusty, high=.25)


# ---- steel stairs and galleries, in parts of one storey -----------------------------------------------------------

@piece('A steel stair of one storey, 4 m up, from its foot at 0 towards +Y')
def steps():
    hx, hy = stairs(0, 0, 0, 4, 0, metal, w=2., hand=ochre, step=tread)
    with fine():
        for s in sides:
            box(s*1.05, hy*.62, 1.1, .14, .14, 2.3, metal)


@piece('A steel landing, 4 by 4 m, with its legs; its floor is at 0')
def landing():
    slab(-2, -2, 2, 2, 0, tread, .16, metal)
    for sx in sides:
        box(sx*1.92, 0, -.28, .14, 4, .26, metal)
        for sy in sides:
            fk.block(sx*1.85, sy*1.85, -5, -.16, .18, .18, metal)
        with fine():
            beam((sx*1.85, -1.85, -3.8), (sx*1.85, 1.85, -.5), .08, .08, metal)
            beam((sx*1.85, 1.85, -3.8), (sx*1.85, -1.85, -.5), .08, .08, metal)


@piece('Handrail, 4 m')
def handrail():
    fk.rail([(-2, 0), (2, 0)], 0, ochre)



# ==== ground, rock and shore =======================================================================================

granite = paint('Shore granite', 'a5a49c', tex='rock', span=7, bump=1.8)
granite2 = paint('Shore granite, wet', '6f716d', tex='rock', span=5, bump=1.8)
stain = paint('Oil on concrete', '5f5b54', tex='slabs')


@piece('Concrete apron, 16 by 16 m, its top at 0.06: joints, patches, drains')
def apron():
    slab(-8, -8, 8, 8, .06, yard, .4, old)
    rng = random.Random(12)
    with fine():
        for k in (-4, 0, 4):
            box(k, 0, .062, .06, 16, .008, dark)
            box(0, k, .062, 16, .06, .008, dark)
        for i in range(6):
            x, y, r = rng.uniform(-6.5, 6.5), rng.uniform(-6.5, 6.5), rng.uniform(.4, 1.3)
            pts = [(x+r*math.cos(a)*rng.uniform(.7, 1.1), y+r*.7*math.sin(a)*rng.uniform(.7, 1.1), .067) for a in (math.tau*j/9 for j in range(9))]
            face(pts, stain, (0, 0, 1))
        for x, y, a, b in ((-2, 6, 4, 4), (6, -2, 4, 4)):
            face([(x-a/2+.1, y-b/2+.1, .066), (x+a/2-.1, y-b/2+.1, .066), (x+a/2-.1, y+b/2-.1, .066), (x-a/2+.1, y+b/2-.1, .066)], old, (0, 0, 1))
        for i in range(11):
            box(-7.5+1.5*i, -7.3, .066, 1.3, .34, .012, iron)


@piece('Marked loading place on an apron, 4.6 by 11 m')
def loadmarks():
    z = .072
    def strip(x0, y0, x1, y1, c):
        face([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], c, (0, 0, 1))
    for s in sides:
        strip(s*2.2-.08, -5.5, s*2.2+.08, 5.5, ochre)
    strip(-2.2, -5.58, 2.2, -5.42, ochre)
    for i in range(7):
        x = -2+.62*i
        face([(x, -5.4, z), (x+.3, -5.4, z), (x+.9, -4.6, z), (x+.6, -4.6, z)], ochre if i % 2 else line, (0, 0, 1))
    solid(0, 0, 0, 4.6, 11, .1)


def rock(x, y, z, w, d, h, turn=0., tilt=0., roll=0., seed=1, c=None, hard=True, n=7):
    """One block of granite: a rough prism with a broken top, sunk a little."""
    rng = random.Random(seed)
    r = fk._turned(turn, tilt, roll)
    m = Vector((x, y, z))
    low = [Vector((w/2*math.cos(a)*rng.uniform(.82, 1.08), d/2*math.sin(a)*rng.uniform(.82, 1.08), -h*.35)) for a in (math.tau*(i+rng.uniform(-.22, .22))/n for i in range(n))]
    mid = [Vector((p.x*rng.uniform(.96, 1.1), p.y*rng.uniform(.96, 1.1), h*rng.uniform(.28, .52))) for p in low]
    top = [Vector((p.x*rng.uniform(.62, .84), p.y*rng.uniform(.62, .84), h*rng.uniform(.82, 1.02))) for p in low]
    cap = Vector((w*rng.uniform(-.1, .1), d*rng.uniform(-.1, .1), h*1.04))
    at = lambda p: m+r @ p
    for a, b in ((low, mid), (mid, top)):
        for i in range(n):
            j = (i+1) % n
            o = r @ Vector((a[i].x+a[j].x, a[i].y+a[j].y, .3))
            face([at(a[i]), at(a[j]), at(b[j])], c or granite, o)
            face([at(a[i]), at(b[j]), at(b[i])], c or granite, o)
    for i in range(n):
        face([at(top[i]), at(top[(i+1) % n]), at(cap)], c or granite, r @ Vector((0, 0, 1)))
    if hard:
        p = m+r @ Vector((0, 0, h*.32))
        solid(p.x, p.y, p.z, w*.84, d*.84, h*1.3, turn, tilt, roll)


@piece('Boulders along a shore, 8 m')
def riprap():
    rng = random.Random(21)
    for i in range(9):
        x = -3.7+.93*i
        w = rng.uniform(1.1, 2.)
        rock(x, rng.uniform(-.5, .5), rng.uniform(-.3, .1), w, w*rng.uniform(.7, 1.), w*rng.uniform(.5, .8), rng.uniform(0, 180), rng.uniform(-14, 14), rng.uniform(-14, 14), 30+i, granite if i % 3 else granite2, hard=False, n=6)
    for i in range(7):
        rock(rng.uniform(-3.8, 3.8), rng.choice((-1.5, 1.4))+rng.uniform(-.4, .4), -.25, .8, .7, .55, rng.uniform(0, 180), 0, 0, 60+i, granite2, hard=False, n=5)
    solid(0, 0, .15, 7.8, 1.5, 1.3)


@piece('A granite outcrop, 9 m: slabs that lean, full cover')
def outcrop():
    rock(0, 0, .2, 8.4, 3.4, 3.0, 8, 0, 14, 41)
    rock(-2.6, 2.1, 0, 4.4, 2.2, 1.7, 20, 8, 10, 42)
    rock(3.4, -1.7, 0, 3.6, 2.4, 1.5, -16, -6, 6, 43)
    with fine():
        for i in range(5):
            a = i*1.9
            rock(4.6*math.cos(a), 3.2*math.sin(a), -.1, .9, .8, .6, 40*i, 0, 0, 50+i, granite2, hard=False, n=5)


@piece('A granite ledge, 6 m, low cover')
def ledge():
    rock(-.8, 0, 0, 4.2, 2., 1.15, 4, 0, 4, 71)
    rock(2., .5, 0, 2.4, 1.7, .95, 30, 4, 0, 72)
    with fine():
        rock(-3., .8, -.1, 1., .9, .6, 0, 0, 0, 73, granite2, hard=False, n=5)


@piece('A tall granite tooth, 6 m')
def tooth():
    rock(0, 0, .4, 3.6, 2.8, 5.8, 0, 5, 7, 81, n=6)
    rock(1.8, 1.1, 0, 2.4, 1.8, 2.4, 35, 0, -8, 82)
    rock(-1.8, .6, 0, 1.9, 1.6, 1.4, 70, 0, 0, 83, granite2)


@piece('Freight waiting on a yard: strapped cases on pallets under a net, low and full cover')
def freight():
    rng = random.Random(9)
    for x, y, n in ((-2.4, 0, 2), (-.8, .1, 3), (.9, -.05, 2), (2.5, .1, 1)):
        pallet(x, y, 0, rng.uniform(-3, 3))
        for k in range(n):
            case(x, y, .15+.72*k, 1.3, 1.1, .7, rng.choice((olive, pale, drab)), rng.uniform(-3, 3))
        solid(x, y, .08+.36*n, 1.5, 1.3, .15+.72*n)
    with fine():
        for x in (-2.4, .9):
            for k in sides:
                box(x+k*.4, .02, 1.62, .06, 1.2, .02, strap)


@piece('A low amber lamp beside a road')
def roadlamp():
    box(0, 0, .5, .18, .18, 1.3, iron)
    box(0, 0, 1.22, .2, .2, .18, amber)
    box(0, 0, 1.34, .28, .28, .06, iron)
    solid(0, 0, .6, .2, .2, 1.3)


# ==== what a place has in store ==========================================================================
# Its cases are those of art/tools/bpy/freight.py, 0.60 x 0.40 x 0.36 m, in this kit's finishes: a truck's bed and a yard
# show the same thing. The client draws as many of them as the server says there are, lowest first (KitMoves.cs), so a
# layer is a quarter of what the place holds: under one it is short of it.

case_shell = paint('Freight shell', 'e9e6dc', .62, .05)
case_lid = paint('Freight lid', 'e07b26', .6)
case_slat = paint('Freight timber', '7a5636', .85, tex='timber')
case_ore = paint('Freight ore', '7d4a33', .95, tex='rock')
case_verdigris = paint('Freight verdigris', '5f8a77', .9, tex='rock')
case_frame = paint('Stillage steel', '39434d', .6, .5, tex='steel')


def freight_case(x, y, z, good, seed=0):
    """Its long side along X, z its underside."""
    L, W, H = .6, .4, .36
    if good == 'supply':
        box(x, y, z+.135, L-.03, W-.03, .23, case_shell)
        prism([(x-L/2+.012, y-W/2+.012), (x+L/2-.012, y-W/2+.012), (x+L/2-.012, y+W/2-.012), (x-L/2+.012, y+W/2-.012)], z+.25, z+.335, case_lid)
    else:
        box(x, y, z+.14, L-.04, W-.04, .23, case_slat)
        rng = random.Random(seed)
        for k in sides:
            w, h = rng.uniform(.2, .25), rng.uniform(.28, .335)
            fk.sk.shape([(x+k*.13+a*w/2, y+b*.15, z+.24) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]+[(x+k*.13+a*w/3.4+rng.uniform(-.03, .03), y+b*.08, z+h) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
                        [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], case_verdigris if rng.random() < .25 else case_ore)
    with fine():
        for a in sides:
            for b in sides:
                box(x+a*(L/2-.026), y+b*(W/2-.026), z+H/2, .052, .052, H, dark)
        for b in sides:
            if good == 'supply':
                for k in (-.12, .12):
                    box(x+k, y+b*(W/2-.008), z+.255, .05, .024, .08, metal)
                box(x, y+b*(W/2-.012), z+.125, .17, .012, .11, dark)
            else:
                for q in (.05, .255):
                    box(x, y+b*(W/2-.016), z+q, L-.08, .024, .03, dark)


def stillage(good, bays):
    """bays of 16 cases side by side, 1.4 m each: two by two on four layers. Full cover, 1.75 m."""
    w, d, h = 1.4, 1., 1.75
    x0 = -(bays-1)*w/2
    box(0, 0, .12, bays*w, d, .07, case_frame)
    for i in range(bays+1):
        for b in sides:
            box(x0+(i-.5)*w, b*(d/2-.04), h/2, .07, .07, h, case_frame)
            box(x0+(i-.5)*w, b*(d/2-.04), .04, .16, .16, .08, case_frame)
        box(x0+(i-.5)*w, 0, h-.05, .05, d-.1, .05, case_frame)
        with fine():
            bar((x0+(i-.5)*w, -d/2+.06, .2), (x0+(i-.5)*w, d/2-.06, h-.1), .018, case_frame, 4)
    for b in sides:
        box(0, b*(d/2-.04), h-.035, bays*w, .05, .07, case_frame)
        with fine():
            box(0, b*(d/2+.002), .12, bays*w-.1, .012, .05, case_lid if good == 'supply' else case_ore)     # one reads it empty too
    n = 0
    for layer in range(4):
        for i in range(bays):
            for a in sides:
                for b in sides:
                    n += 1
                    with fk.stocked(good, n):
                        freight_case(x0+i*w+a*.31, b*.21, .155+layer*.36, good, n)
    solid(0, 0, h/2, bays*w, d, h)


for good, what in (('supply', 'supplies'), ('raw', 'raw freight')):
    piece(f'Stillage for 16 cases of {what}: shows how full the store of its place is', f'stillage_{good}')(lambda good=good: stillage(good, 1))
    piece(f'Stillage for 48 cases of {what}, 4.2 m: shows how full the store of its place is', f'stillage_{good}_3')(lambda good=good: stillage(good, 3))


def build(pieces):
    """Export those of the pieces that the command line names, or all; other scripts bring their own (crossings.py)."""
    names = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if wrong := [n for n in names if n not in pieces]:
        raise SystemExit(f'no such piece: {wrong}')
    for key, (make, text, more) in pieces.items():
        if not names or key in names:
            make()
            fk.export(key, text, **more)
    fk.done()


if __name__ == '__main__':
    build(PIECES)
