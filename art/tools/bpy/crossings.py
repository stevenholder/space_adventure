"""The landmarks of the contested crossings (docs/FRONTIER.md), struct.common.<piece> too; Stillwater's are in
frontier_common.py with the rest of the field kit.
Blender 4.5 -b --python art/tools/bpy/crossings.py -- [piece ...]
"""
import bmesh
import math
import random
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from frontier_common import *          # noqa: F403  the field kit's finishes and helpers
import frontier_common as common

fk.SOURCE = 'crossings.py'
PIECES = {}


def piece(text, name=None, **more):
    def put(f):
        PIECES[name or f.__name__.rstrip('_')] = (f, text, more)
        return f
    return put


snow = paint('Packed snow', 'eef2f5', .95)
ice = paint('Glacier ice', '8cc6de', .28)
ice2 = paint('Glacier ice, deep', '4f9dc2', .22)
shale = paint('Fin shale', '6f6a64', tex='rock', span=16, bump=2.2)
shale2 = paint('Fin shale, dark', '4c4a49', tex='rock', span=11, bump=2.2)
hut = paint('Radar amber', 'e08a1e', tex='plate', metal=.15)
lichen = paint('Scree granite', '8f8a7c', tex='rock', span=12, bump=2.)
lichen2 = paint('Scree lichen', 'a37a3a', tex='rock', span=9, bump=2.)
masonry = paint('Field masonry', '9a9284', tex='rock', span=3.2, bump=2.4)


def ring(n, r, a0=.5):
    return [(r*math.sin(math.tau*(i-a0)/n), r*math.cos(math.tau*(i-a0)/n)) for i in range(n)]


def carrier(back='cargo', c=plate, load=0):
    """A working six-wheeler, 8 m, its nose to +Y: what a hulk was before. back: cargo or crane."""
    box(0, -.3, 1.02, 1.1, 7.2, .36, iron)
    for s in sides:
        for y in (2.55, -1.35, -2.95):
            wheel((s*1.08, y, .68), (1, 0, 0), .68, .5)
            box(s*1.1, y, 1.48, .62, 1.55, .1, iron)
    fk.tier(0, 2.75, 1.05, 1.95, 2.5, 2.5, 2.5, 2.4, c, hard=False, bevel=.05)
    fk.tier(0, 2.65, 1.95, 3.05, 2.5, 2.3, 2.2, 1.6, c, dy=-.2, hard=False, bevel=.05)
    t = math.degrees(math.atan2(.55, 1.1))
    box(0, 3.55, 2.48, 2.05, .06, .82, glass, 0, t)                  # the screen
    with fine():
        for s in sides:
            box(s*1.2, 2.6, 2.45, .06, 1.2, .66, glass, 0, 0, s*7)
            box(s*1.42, 3.5, 2.4, .1, .24, .5, iron)
            box(s*.9, 4.0, 1.5, .34, .06, .26, amber)
            box(s*1.27, 2.2, 1.5, .03, .05, 1., iron)
            box(s*.55, 2.4, 3.12, .3, .16, .14, amber)
        box(0, 4.02, 1.5, 1.2, .05, .4, iron)
        box(-1.05, 1.15, 2.9, .16, .16, 1.7, iron)
    box(0, 4.05, 1.08, 2.6, .24, .36, ochre)
    solid(0, 2.75, 1.7, 2.6, 2.7, 2.6)
    box(0, -1.75, 1.36, 2.6, 5.3, .16, drab)
    solid(0, -1.75, .9, 2.6, 5.3, 1.1)
    if back == 'cargo':
        for s in sides:
            box(s*1.27, -1.75, 1.66, .06, 5.3, .44, c)
        box(0, -4.38, 1.66, 2.6, .06, .44, c)
        for i, (x, y, w, d, h, k) in enumerate(((-.55, -.1, 1.1, 1.2, 1., olive), (.62, -.2, 1.1, 1.3, .8, pale), (0, -1.75, 2.2, 1.3, 1.2, drab), (.3, -3.4, 1.4, 1.2, .9, pale))[:4 if load else 0]):
            case(x, y, 1.44, w, d, h, k, i*2-3)
        if load:
            solid(0, -1.7, 1.95, 2.3, 4.6, 1.)
    else:
        lathe(0, -.2, [(.75, 1.44), (.75, 1.9), (.5, 2.1)], ochre, 12)
        beam((0, -.2, 2.3), (0, -4.6, 3.9), .46, .5, ochre)
        beam((0, -.2, 2.0), (0, -2.2, 3.0), .2, .2, iron)
        bar((0, -4.55, 3.75), (0, -4.75, 1.8), .03, wire)
        box(0, -4.75, 1.65, .16, .1, .34, red)
        for s in sides:
            box(s*.95, .5, 1.75, .5, .9, .6, drab)
        m = fk.Vector((0, .55, 1.95))
        for i in range(10):                                          # the drum of the winch
            a, b = (Vector((0, .42*math.sin(math.tau*(i+k)/10), .42*math.cos(math.tau*(i+k)/10))) for k in (0, 1))
            u = Vector((.55, 0, 0))
            face([m+a-u, m+b-u, m+b+u, m+a+u], wire, a+b)
            face([m-u, m+a-u, m+b-u], iron, -u)
            face([m+u, m+a+u, m+b+u], iron, u)
        solid(0, -1.2, 2.1, 1.4, 4.2, 1.4)


# ---- X0, Icehook: the pass under the three fins -------------------------------------------------------------------

@piece('The snow plough of Icehook: a six-wheeler with its blade, full cover')
def plough():
    carrier('cargo', prefab, load=1)
    for s in sides:
        beam((s*.7, 3.6, 1.0), (s*.7, 5.0, .8), .18, .22, iron)
    for i, (y, z, h, t) in enumerate(((5.35, .34, .62, 22), (5.2, .85, .56, 2), (5.28, 1.34, .52, -22))):
        box(0, y, z, 4.2, .1, h, ochre, 0, t)
    with fine():
        for x in (-1.6, -.55, .55, 1.6):
            box(x, 5.08, .85, .12, .24, 1.3, iron)
        box(0, 5.42, .1, 4.2, .1, .16, iron)
        for i in range(5):
            box(-1.7+.85*i, 5.42, 1.52, .3, .05, .1, red)
    solid(0, 5.2, .8, 4.2, .5, 1.6)


@piece('Plough shed of Icehook: a vaulted hall, 36 by 24 m, one great bay, a loft with its own way out, stores and a counter')
def plough_shed():
    a, b, e, t = 18., 12., 3.4, 7.4
    sec = [(18., 3.4), (13., 7.4), (6., 9.), (-6., 9.), (-13., 7.4), (-18., 3.4)]
    F = 3.4                                                                             # the loft
    fk.footing(-a, -b, a, b, old, yard, lip=.3)
    for s in sides:
        ends = ((s*(a-.17), s*(b-.0)), (s*(a-.17), -s*(b-.0)))
        fk.wall(ends[1], ends[0], 0, e, prefab, inside, [window(-6, 2.4), window(4, 2.4), door(-1, leaf=metal)] if s < 0 else [window(-4, 2.4), window(5, 2.4)], .34)
    front = [bay(0, 9.4, 5.6, shutter=shut), door(8.4, leaf=metal), window(-9, 3), window(11.2, 1.8), window(-9, 2.6, sill=4.4), window(9, 2.6, sill=4.4)]
    back = [door(-9, leaf=metal), window(-3, 2.6), window(3, 2.6), window(9, 2.6), window(-3, 2.6, sill=F+1.2), window(3, 2.6, sill=F+1.2), dict(at=9, w=1.6, lo=F, hi=F+2.6, frame=True, pane=None)]
    for s, holes in ((1, front), (-1, back)):
        y = s*(b-.17)
        fk.wall((s*13, y), (-s*13, y), 0, t, prefab, inside, holes, .34)
        for k in sides:
            fk.wall((max(k*13, k*18) if s > 0 else min(k*13, k*18), y), (min(k*13, k*18) if s > 0 else max(k*13, k*18), y), 0, e, prefab, inside, (), .34)
            for q, c in ((.17, prefab), (-.17, inside)):
                face([(k*13, y+s*q, e), (k*18, y+s*q, e), (k*13, y+s*q, t)], c, (0, s*(1 if q > 0 else -1), 0))
            solid(k*14.2, y, e+1.2, 2.4, .34, 2.4)
        for q, c in ((.17, prefab), (-.17, inside)):
            face([(13, y+s*q, t), (6, y+s*q, 9), (-6, y+s*q, 9), (-13, y+s*q, t)], c, (0, s*(1 if q > 0 else -1), 0))
        solid(0, y, 8.1, 16, .34, 1.4)
    for (x0, z0), (x1, z1) in zip(sec, sec[1:]):                                        # the vault and its ribs
        s = 0 if x0*x1 < 0 else (1 if x0 > 0 else -1)
        long, m = math.hypot(x1-x0, z1-z0), Vector(((x0+x1)/2, 0, (z0+z1)/2))
        ang = math.degrees(math.atan2(abs(z1-z0), abs(x1-x0)))
        n = Vector((s*math.sin(math.radians(ang)), 0, math.cos(math.radians(ang))))
        box(*(m+n*.12), long+.1, 2*b+.9, .24, prefab2, roll=s*ang, hard=True)
        for i in range(7):
            y = -b+.1+(2*b-.2)*i/6
            box(*(m+n*.3+Vector((0, y, 0))), long+.24, .5, .2, iron, roll=s*ang)
            with fine():
                box(*(m-n*.12+Vector((0, y, 0))), long, .3, .3, iron, roll=s*ang)
        # snow that lay on it since the storm
        if s >= 0:
            for y0, y1 in ((-11.6, -4.3), (-3.6, 3.7), (4.3, 11.7)):
                box(*(m+n*.33+Vector((0, (y0+y1)/2, 0))), long*(.94 if s == 0 else .8), y1-y0, .3, snow, roll=s*ang, bevel=.12)
    with fine():
        for s in sides:
            box(s*(a+.04), 0, .35, .08, 2*b, .7, prefab2)
            for i in range(7):
                y = -b+.1+(2*b-.2)*i/6
                box(s*(a+.1), y, e/2, .2, .5, e, iron)
        letters('ICEHOOK', 0, b+.02, 6.7, 1.1, 0, dark)
        for k in sides:                                                                 # the bay's stripes and lamps
            for i in range(5):
                box(k*5.05, b+.02, .5+.9*i, .3, .06, .45, ochre if i % 2 else dark)
            box(k*3, b+.3, 6.2, 1.2, .4, .2, iron)
            box(k*3, b+.42, 6.06, 1., .2, .1, amber)
        for x in (-7, 7):
            for y in (-3, 4):
                box(x, y, 8.0, 2.4, .4, .12, lamp)
        for x in (-8, 0, 8):
            box(x, -8.8, F-.3, 2., .3, .08, lamp)
    # vents on the back of the roof
    fk.block(0, -7, 9.1, 10.3, 6, 3, iron)
    for x in (-1.9, 0, 1.9):
        lathe(x, -7, [(.8, 10.3), (.8, 10.45), (.62, 10.5), (0, 10.5)], dark, 14)
    # The loft over the back, open to the hall; up from the hall on the left, out by a stair behind the house.
    slab(-12.6, -b+.35, 12.6, -5.6, F, tread, .2, metal, holes=[(6.6, -7.6, 12.4, -5.9)])
    fk.rail([(-12.55, -5.65), (6.5, -5.65), (6.5, -7.65), (12.55, -7.65)], F, ochre)
    fk.rail([(-12.55, -5.65), (-12.55, -11.6)], F, ochre)
    fk.rail([(12.55, -7.65), (12.55, -11.6)], F, ochre)
    hx, hy = stairs(12.2, -6.75, .08, F, 270, metal, w=1.5, hand=ochre, rails='l', step=tread)
    for x in (-12, -6, 0, 6):
        fk.block(x, -5.9, 0, F-.2, .26, .26, iron)
    slab(7.4, -b-1.9, 10.8, -b, F, tread, .16, metal)
    stairs(7.4-(F/math.tan(math.radians(34))), -b-1.0, 0, F, 90, metal, w=1.6, hand=ochre, step=tread)
    fk.rail([(7.4, -b-1.85), (10.75, -b-1.85), (10.75, -b-.05)], F, ochre)
    for x in (7.7, 10.6):
        fk.block(x, -b-1.7, -1, F-.16, .16, .16, iron)
    fk.block(-12.4, 3.4, 0, 3.1, .22, 16.4, inside)                                      # the store behind the side door
    fk.block(-5.75, 3., 0, 3.6, .24, 12, inside)                                        # and a screen beside the plough
    # Inside: the pit, the shelves, the counter, the bench, two stoves.
    for x, y, q in ((12.4, 8.2, 90), (12.4, 4.2, 90), (15.6, 6.2, 90), (-15.6, -5, 90), (-15.6, 6.4, 90)):
        rack(x, y, q, 3.4, int(x*3+y))
    fk.block(8.4, 3., .08, 1.12, .7, 4.2, drab)
    box(8.4, 3., 1.16, .9, 4.4, .08, plank)
    fk.block(-8.4, 6.8, .08, 1., 1.0, 3.6, metal)
    box(-8.4, 6.8, 1.03, 1.1, 3.8, .08, plank)
    with fine():
        for i in range(5):
            box(-8.4, 5.4+.7*i, 1.14, .3, .22, .16, (ochre, dark, red, dark, plate)[i], i*17)
        for x in (-2.3, 2.3):
            box(x, 4.4, .1, .24, 13, .03, ochre)
        for i in range(6):
            box(-11.8, 9.6, .3+.62*i, .1, 2.6, .5, dark if i % 2 else plate)
    for x, y in ((-6.6, 1.4), (10.6, -3.8)):
        lathe(x, y, [(.45, .08), (.45, 1.2), (.14, 1.35), (.12, 6.6)], iron, 12)
        solid(x, y, .7, .9, .9, 1.3)
    cabinet(-3, -11.2, 0, 1.6, 2.), cabinet(5, -11.2, 0, 1.2, 1.9, c=pale)
    desk(-9, -10.6, 0, 3, F, 2)
    for x, y, k in ((-3.6, -10.4, olive), (.6, -10.6, pale)):
        case(x, y, F, 1.4, 1.1, 1.1, k)
        solid(x, y, F+.55, 1.4, 1.1, 1.1)
    fk.point('bay', 0, b+.05, .08)
    fk.point('door', -8.4, b+.05, .08)
    fk.point('door.2', -9, -b-.05, .08, 180)
    fk.point('door.3', -a-.05, 1, .08, 270)
    fk.point('stock.1', 10.6, 8.2, .08, 90)
    fk.point('stock.2', 10.6, 4.4, .08, 90)
    fk.point('work.1', 9.4, 3, .08, 270)
    fk.point('work.2', -7.2, 6.8, .08, 270)
    fk.point('post.1', -3, -7., F)
    fk.point('post.2', 2, -9, .08)


@piece('Radar of Icehook: an amber eight-sided hut under a great dish, on a platform over its cable room')
def radar_post():
    D, n, ap, q = 3.2, 8, 9.6, 4.6
    # The platform, a square with its corners cut; the stair from the cable room comes up inside the hut.
    slab(-q, -ap, q, ap, D, deckc, .34, concrete, holes=[(-4.3, -2.0, -2.7, 2.7)])
    for s in sides:
        slab(min(s*q, s*ap), -q, max(s*q, s*ap), q, D, deckc, .34, concrete)
        for k in sides:
            fk.prism([(s*q, k*q), (s*ap, k*q), (s*q, k*ap)][::s*k], D-.34, D, deckc)
            solid(s*(q+1.25), k*(q+1.25), D-.17, 2*1.77*math.sqrt(2)*.98, 2.5, .34, 45*s*k)
            fk.block(s*(q-.2), k*(ap-.7), -2.5, D-.34, .5, .5, concrete)
            fk.block(s*(ap-.7), k*(q-.2), -2.5, D-.34, .5, .5, concrete)
    e = ap-.12
    fk.rail([(1.05, e), (q, e), (e, q), (e, -q), (q, -e), (-2.1, -e)], D, ochre)
    fk.rail([(-3.95, -e), (-q, -e), (-e, -q), (-e, q), (-q, e), (-1.05, e)], D, ochre)
    stairs(0, ap+D/math.tan(math.radians(34)), 0, D, 180, metal, w=2, hand=ochre, step=tread)
    stairs(-3, -ap-D/math.tan(math.radians(34)), 0, D, 0, metal, w=1.7, hand=ochre, step=tread)
    # The cable room, on the ground, open to left and right.
    fk.footing(-5.5, -5.5, 5.5, 5.5, old, yard, lip=.3, deep=3.)
    fk.room(0, 0, 11, 11, 0, D-.34, concrete, inside, east=[door(1.5, w=1.8, h=2.5)], west=[door(1.5, w=1.8, h=2.5)], north=[window(-2.5, 1.6, .8, 1.4)], south=[window(2, 1.6, .8, 1.4)], t=.4)
    stairs(-3.5, 2.7, .08, D, 180, metal, w=1.4, hand=ochre, rails='l', step=tread)
    for x, y, w in ((3.9, -4.6, 1.8), (1.6, -4.6, 1.8), (-.8, -4.6, 1.4)):
        cabinet(x, y, 0, w, 2., c=drab if w > 1.5 else pale)
    fk.block(1.2, 1.2, .08, D-.34, 1.3, 1.3, concrete)                                  # what carries the dish
    fk.block(3.7, 3.9, .08, 1.3, 2.2, 1.1, drab)
    with fine():
        for i in range(5):
            fk.pipe([(3.9-.5*i, -4.4, 2.1), (3.9-.5*i, -4.4, 2.6), (1.6-.1*i, 1, 2.6)], .05, black if i % 2 else red, 5)
        box(0, 0, D-.42, 1.6, .3, .08, lamp)
        for s in sides:
            box(s*5.75, s*1.5, 2.75, .1, 2.2, .24, ochre)
    # The hut.
    H, r = 3.3, 5.1
    R = r/math.cos(math.pi/n)
    at = lambda i, k=R: ring(n, k)[i % n]
    holes = {0: [door(0, leaf=metal)], 4: [door(0, leaf=metal)]}
    for i in range(n):
        fk.wall(at(i+1, R-.16), at(i, R-.16), D, H, hut, inside, holes.get(i, [window(0, 2.4, 1.2, 1.2)]), .32, iron)
        th = 360*i/n
        p = fk._turned(th) @ Vector((0, r+.02, 0))
        with fine():
            box(p.x, p.y, D+.35, 4., .08, .5, dark, th)
        c = fk._turned(th-22.5) @ Vector((0, R+.02, 0))
        box(c.x, c.y, D+H/2, .34, .34, H, iron, th-22.5)
        out, inn = [(*at(k, R+.35), D+H) for k in (i, i+1)], [(*at(k, 2.5), D+H+1.8) for k in (i, i+1)]
        face([out[0], out[1], inn[1], inn[0]], hut, (p.x, p.y, 3))                      # the roof, seamed
        beam(Vector(out[0])+Vector((0, 0, .05)), Vector(inn[0])+Vector((0, 0, .05)), .2, .16, iron)
        face([(*at(i, R+.35), D+H-.3), (*at(i+1, R+.35), D+H-.3), (*at(i+1, R+.35), D+H), (*at(i, R+.35), D+H)], iron, (p.x, p.y, 0))
    fk.prism(ring(n, R+.3), D+H-.3, D+H-.28, inside)
    fk.disc_solid(0, 0, R+.35, D+H-.3, D+H+.3, 8)
    fk.disc_solid(0, 0, 4.2, D+H+.3, D+H+1.1, 8)
    lathe(0, 0, [(2.6, D+H+1.7), (2.6, D+H+2.1), (1.5, D+H+2.3), (1.2, D+H+4.2), (1.5, D+H+4.4), (0, D+H+4.4)], iron, 16)
    fk.disc_solid(0, 0, 2.6, D+H+1.1, D+H+2.2, 8)
    # The dish, up on its fork, looking out over the pass.
    z, d = D+H+7.4, fk._turned(20, 24)
    for s in sides:
        p = fk._turned(20) @ Vector((s*1.7, 0, 0))
        beam((p.x*.55, p.y*.55, D+H+4.2), (p.x, p.y, z), .4, .5, iron)
    m, go, rr, rows = Vector((0, 0, z)), d @ Vector((0, 1, 0)), 5.0, []
    for k in range(4):
        w = rr*k/3
        rows.append([m+go*(-1.1+1.5*(k/3)**2)+d @ Vector((w*math.sin(math.tau*(i-.5)/16), 0, w*math.cos(math.tau*(i-.5)/16))) for i in range(16)])
    for k in range(3):
        for i in range(16):
            j = (i+1) % 16
            f = [rows[k][i], rows[k][j], rows[k+1][j], rows[k+1][i]] if k else [rows[0][0], rows[1][j], rows[1][i]]
            face(f, plate, go)
            face([p-go*.12 for p in f], hut if k == 2 else iron, -go)
    for i in range(16):
        j = (i+1) % 16
        o = rows[3][i]+rows[3][j]-m*2
        face([rows[3][i], rows[3][j], rows[3][j]-go*.14, rows[3][i]-go*.14], hut, o)
        with fine():
            if i % 2 == 0:
                beam(rows[1][i]-go*.2, rows[3][i]-go*.2, .1, .16, iron)
    tip = m+go*2.6
    for i in (0, 5, 11):
        bar(rows[3][i], tip, .05, iron)
    box(*tip, .5, .5, .5, hut, 20, 24)
    beam(m-go*1.1, m-go*2.2, .9, .9, iron)
    solid(0, 0, z, 6.4, 1.6, 7.6, 20, 24)
    # On the platform: two cabins, a mast, its lamp.
    for x, y, w in ((7.4, 1.8, 2.), (-7.6, -2.2, 1.8)):
        fk.block(x, y, D, D+1.9, 1.6, w, prefab, bevel=.05)
        with fine():
            box(x-math.copysign(.82, x), y, D+1.1, .05, w*.7, 1.1, iron)
    lattice(-7., 6., D, D+11, .9, .4, 5, iron, .06)
    solid(-7, 6, D+2, .9, .9, 4)
    box(-7, 6, D+11.2, .3, .3, .4, amber)
    dish(-7, 6.5, D+8, .7, 0, 0)
    for s in sides:
        post_lamp(s*1.4, r+.3, D+2.7, 0)
    # Inside the hut: sets under the windows, the plot in the middle.
    fk.rail([(-2.65, -2.05), (-2.65, 2.75), (-4.3, 2.75)], D, ochre)
    desk(3.6, .2, 270, 2.6, D, 3)
    desk(2.6, -2.9, 315, 2.2, D, 2)
    lathe(.2, -1.6, [(.8, D), (.7, D+.9), (.95, D+.95), (.95, D+1.02), (0, D+1.02)], dark, 16)
    lathe(.2, -1.6, [(.82, D+1.03), (0, D+1.03)], screen, 16)
    fk.disc_solid(.2, -1.6, .8, D, D+1, 8)
    with fine():
        box(0, 0, D+H-.36, 2.4, .3, .08, lamp)
        box(0, 3, D+H-.36, 2.4, .3, .08, lamp)
    fk.point('door', 5.75, 1.5, .08, 90)
    fk.point('door.2', -5.75, -1.5, .08, 270)
    fk.point('capture', .6, 1.4, D)
    fk.point('work.1', 2.7, .2, D, 90)
    fk.point('post.1', 3.4, 8.2, D, 20)
    fk.point('post.2', 3, -8., D, 160)
    fk.point('roof', -6.6, -5.2, D)


@piece('Three round tanks of fuel oil on their cradle, with a rail and pipes')
def ball_tanks():
    fk.block(0, 0, -1.2, .5, 4.6, 12.6, old)
    for y in (-4, 0, 4):
        lathe(0, y, [(1.2, .5), (1.2, 1.1), (.9, 1.2)], iron, 14)
        pts = [(1.75*math.cos(math.radians(q)), 2.55+1.75*math.sin(math.radians(q))) for q in range(-80, 91, 17)]
        lathe(0, y, pts, shell, 20)
        lathe(0, y, [(1.79, 2.45), (1.79, 2.65)], ochre, 20)
        lathe(0, y, [(1.2, 3.88), (.9, 4.13), (.45, 4.31), (0, 4.36)], snow, 14)
        fk.disc_solid(0, y, 1.6, .5, 4.1, 8)
        with fine():
            fk.pipe([(1.5, y, 1.2), (2., y, 1.2), (2., y, .7)], .12, iron, 8)
    fk.pipe([(2., -5.6, .7), (2., 5.6, .7), (2., 5.6, .2)], .16, iron, 8)
    fk.rail([(-2.2, -6.2), (2.25, -6.2), (2.25, 6.2), (-2.2, 6.2)], .5, ochre)
    solid(1.9, 0, .7, .5, 11, .5)


def fin(l, w, h, seed, plates=4):
    """A blade of shale that stands out of the ice, l long and h high: thin plates that lean on one another, low at
    -Y, their tips hanging over at +Y."""
    rng = random.Random(seed)
    for p in range(plates):
        k = (p-(plates-1)/2)
        top, far = h*(1-.17*abs(k)-rng.uniform(0, .06)), l/2-2.2*abs(k)-rng.uniform(0, 3)
        near, thick = -l/2+abs(k)*rng.uniform(4, 7), w/plates*1.15
        x0, lean = k*w/plates*.92, .16+.02*p
        N, M, bump, crest = 18, 6, [], []
        for i in range(N+1):
            u = i/N
            step = math.floor(u*7+rng.uniform(-.2, .2))/7                              # the crest climbs in broken steps
            crest.append((near+(far-near)*u, max(.8, top*(.10+.90*(.62*u+.38*max(0, step))**1.12))))
            bump.append([rng.uniform(-.09, .09) for _ in range(M+1)])
        foot = [(near-1+(l*.80)*(i/N)*.98, -4.) for i in range(N+1)]

        def at(i, j, s):
            v = j/M
            y, z = foot[i][0]+(crest[i][0]-foot[i][0])*v, foot[i][1]+(crest[i][1]-foot[i][1])*v
            t = thick/2*(1-.62*v**1.5)*(1-.45*(i/N)**3)*(1 if 0 < i < N else .35)+bump[i][j]*2.2
            return Vector((x0+z*lean+s*t, y+bump[i][j]*4, z))
        for i in range(N):
            for j in range(M):
                for s in sides:
                    f = [at(i, j, s), at(i+1, j, s), at(i+1, j+1, s), at(i, j+1, s)]
                    c = shale2 if (j*3+i//4+p) % 5 == 0 else shale
                    face(f[:3], c, (s, 0, 0))
                    face([f[0], f[2], f[3]], c, (s, 0, 0))
            a, b = at(i, M, -1), at(i, M, 1)
            c, d = at(i+1, M, -1), at(i+1, M, 1)
            face([a, b, d, c], snow if (i+p) % 6 and i < N-2 else shale, (0, 0, 1))     # snow keeps to the crest
        for j in range(M):
            for i, o in ((0, -1), (N, 1)):
                face([at(i, j, -1), at(i, j, 1), at(i, j+1, 1), at(i, j+1, -1)], shale2, (0, o, 0))
        # Solids: upright posts under the crest, each as high as the crest there, in courses that follow the lean.
        P = 9
        for q in range(P):
            i0, i1 = N*q/P, N*(q+1)/P
            y0, y1 = crest[int(i0)][0], crest[int(i1)][0]
            zt = crest[int((i0+i1)/2)][1]-.4
            slope = (crest[N][1]+4)/max(1., crest[N][0]-foot[N][0])
            zl = max(-3., -4+((y0+y1)/2-foot[N][0])*slope)                             # the overhang
            n = max(1, math.ceil((zt-zl)/7))
            for c in range(n):
                za, zb = zl+(zt-zl)*c/n, zl+(zt-zl)*(c+1)/n
                m = (za+zb)/2
                if zb-za > .5:
                    solid(x0+m*lean, (y0+y1)/2, m, thick*(1-.5*max(0, m/zt)**1.5), y1-y0+.05, zb-za)
    for i in range(14):                                                                 # what fell off it
        a = rng.uniform(0, math.tau)
        x, y, s = (w/2+2)*math.sin(a), (l/2-4)*math.cos(a), rng.uniform(1.2, 3.)
        rock(x+rng.uniform(-1, 1), y, -.2, s, s*.8, s*.6, rng.uniform(0, 180), rng.uniform(-14, 14), 0, seed*50+i, shale if i % 2 else shale2, hard=s > 1.8, n=6)
    for i in range(9):                                                                  # and the drift on its lee side
        y = -l*.36+l*.62*i/8
        rock(-w/2-1.2, y, -.5, 6.5, l/8, 1.6+.5*(i % 3), 0, 0, 6, seed*70+i, snow, hard=i % 2 == 0, n=8)


for name_, l_, w_, h_, s_ in (('west', 80, 17, 31, 5), ('east', 66, 18, 37, 8), ('south', 79, 18, 25, 13)):
    piece(f'The {name_} fin of Icehook, {h_} m of shale over the pass', f'fin_{name_}')(lambda l=l_, w=w_, h=h_, s=s_: fin(l, w, h, s))


@piece('A drift of snow, 7 m: low cover')
def drift():
    rock(0, 0, -.3, 7., 3.2, 1.5, 0, 0, 0, 301, snow, hard=False, n=11)
    rock(2.2, .7, -.3, 4.2, 2.6, 1.15, 14, 0, 0, 302, snow, hard=False, n=9)
    solid(0, 0, .4, 5.2, 1.8, 1.5)
    solid(2.4, .7, .25, 3., 1.7, 1.2)


@piece('A bank of snow that the plough threw up, 6 m: full cover')
def snowbank():
    rng = random.Random(310)
    for i in range(5):
        rock(-2.6+1.3*i, rng.uniform(-.2, .2), -.4, 2.6, 2.6, 2.5+rng.uniform(-.2, .3), i*40, 0, 0, 311+i, snow, hard=False, n=9)
    solid(0, 0, .8, 6.2, 1.7, 2.7)


@piece('Blocks of blue ice, 7 m: full cover')
def seracs():
    for i, (x, y, w, d, h, t, k) in enumerate(((-2.2, 0, 3., 2.4, 4.2, 10, 6), (.6, .5, 2.6, 2.2, 3.1, 40, -5), (2.8, -.3, 2.2, 2., 2.2, 75, 8), (-.6, -1.5, 2., 1.5, 1.5, 20, 0))):
        rock(x, y, -.2, w, d, h, t, k, k/2, 320+i, ice if i % 2 == 0 else ice2, n=5)
    rock(-2.2, 0, 4.1, 1.7, 1.4, .3, 0, 0, 0, 328, snow, hard=False, n=7)


@piece('Wall of a cut through blue ice, 8 m long and 6 m high; its face is at 0 towards +Y')
def ice_wall():
    rng = random.Random(330)
    n, m = 8, 5
    pts = [[Vector((-4+i+(0 if i in (0, n) else rng.uniform(-.25, .25)), -.2-.32*j+(0 if i in (0, n) else rng.uniform(-.35, .35)), -.6+1.35*j+(0 if j == 0 else rng.uniform(-.2, .3)*(0 if i in (0, n) else 1)))) for j in range(m+1)] for i in range(n+1)]
    for i in range(n):
        for j in range(m):
            f = [pts[i][j], pts[i+1][j], pts[i+1][j+1], pts[i][j+1]]
            c = (ice2, ice, ice, ice, snow)[j]
            face(f[:3], c, (0, 1, .2))
            face([f[0], f[2], f[3]], c, (0, 1, .2))
        face([pts[i][m], pts[i+1][m], pts[i+1][m]+Vector((0, -2.6, .1)), pts[i][m]+Vector((0, -2.6, .1))], snow, (0, 0, 1))
    for j in range(3):
        solid(0, -1.4-.65*j*.6, -.6+1.1+2.2*j, 8, 1.8, 2.2)


@piece('A passage under the ice, 8 m long, 3.4 m wide and 2.7 m high')
def ice_cave():
    prof = [(1.9, -.5), (2.1, .9), (1.75, 2.2), (.8, 3.), (-.7, 3.1), (-1.7, 2.3), (-2.1, 1.), (-1.9, -.5)]
    rng = random.Random(340)
    rows = [[Vector((x*(1+rng.uniform(-.04, .06)), -4+8*k/5, z+(rng.uniform(-.06, .1) if 0 < i < 7 else 0))) for i, (x, z) in enumerate(prof)] for k in range(6)]
    for k in range(5):
        for i in range(7):
            f = [rows[k][i], rows[k+1][i], rows[k+1][i+1], rows[k][i+1]]
            o = Vector((0, 0, 1.2))-(f[0]+f[2])/2
            o.y = 0
            face(f[:3], ice if (i+k) % 3 else ice2, o)
            face([f[0], f[2], f[3]], ice if (i+k) % 3 else ice2, o)
    for y, s in ((-4, -1), (4, 1)):                                                     # its mouths
        out = [(5.2, -.8), (5., 2.4), (3.6, 4.6), (1.4, 5.5), (-1.2, 5.6), (-3.6, 4.7), (-5., 2.5), (-5.2, -.8)]
        r = rows[0 if s < 0 else 5]
        for i in range(7):
            a, b = Vector((out[i][0], y-s*.7, out[i][1])), Vector((out[i+1][0], y-s*.7, out[i+1][1]))
            face([r[i], r[i+1], b, a], ice, (0, s, 0))
    out = [(5.2, -.8), (5., 2.4), (3.6, 4.6), (1.4, 5.5), (-1.2, 5.6), (-3.6, 4.7), (-5., 2.5), (-5.2, -.8)]
    for i in range(7):
        a, b = out[i], out[i+1]
        for y0, y1 in ((-3.3, 0), (0, 3.3)):
            face([(a[0], y0, a[1]), (a[0], y1, a[1]), (b[0], y1, b[1]), (b[0], y0, b[1])], snow if 1 <= i <= 5 else ice2, (a[0]+b[0], 0, a[1]+b[1]))
    for s in sides:
        solid(s*3.3, 0, 1., 2.7, 7.4, 3.6)
        solid(s*2.7, 0, 3.6, 2.4, 7.0, 1.6)
        with fine():
            box(s*1.8, s*2.2, 1.9, .12, .3, .3, amber)
    solid(0, 0, 4.3, 5.6, 7.0, 2.2)


@piece('A wind sock on its mast, 7 m')
def windsock():
    fk.block(0, 0, -.6, .3, .8, .8, concrete)
    bar((0, 0, .2), (0, 0, 7.), .07, iron, 8)
    solid(0, 0, 3.5, .2, .2, 7)
    p = [(0, 0), (.9, .02), (1.8, -.12), (2.6, -.4)]
    for i, ((x0, z0), (x1, z1)) in enumerate(zip(p, p[1:])):
        r0, r1 = .42-.09*i, .42-.09*(i+1)
        for k in range(8):
            a, b = math.tau*k/8, math.tau*(k+1)/8
            f = [(x0+.1, r0*math.sin(a), 6.7+z0+r0*math.cos(a)), (x0+.1, r0*math.sin(b), 6.7+z0+r0*math.cos(b)), (x1+.1, r1*math.sin(b), 6.7+z1+r1*math.cos(b)), (x1+.1, r1*math.sin(a), 6.7+z1+r1*math.cos(a))]
            o = (0, math.sin((a+b)/2), math.cos((a+b)/2))
            face(f, strap if i != 1 else white, o)
            face(f, dark, tuple(-v for v in o))


@piece('A marker pole along a road in the snow, with its lamp')
def snowpole():
    bar((0, 0, -.5), (0, 0, 2.3), .06, strap, 6)
    with fine():
        box(0, 0, 1.6, .16, .16, .2, line)
        box(0, 0, .9, .16, .16, .2, line)
    box(0, 0, 2.35, .16, .16, .18, amber)
    solid(0, 0, .9, .14, .14, 2.8)

# ---- X2, Long Scree: the switchback under the boulders ------------------------------------------------------------

def crag(x, y, w, d, h, turn, tilt, seed, z=0.):
    """One great block of scree: cut by flat planes, lichen on its shoulders, sunk by a third."""
    rng, r, m = random.Random(seed), fk._turned(turn, tilt), Vector((x, y, z))
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2)
    for v in bm.verts:
        v.co.z = 1. if v.co.z > 0 else -.45
    cuts = [((math.sin(a), math.cos(a), t), o) for a, t, o in (((math.tau*(i+rng.uniform(-.3, .3))/6, rng.uniform(.05, .5), rng.uniform(.84, 1.06)) for i in range(6)))]
    cuts += [((math.sin(a), math.cos(a), t), o) for a, t, o in (((math.tau*(i+rng.uniform(-.4, .4))/5+.5, rng.uniform(1., 2.2), rng.uniform(.88, 1.04)) for i in range(5)))]
    cuts += [((rng.uniform(-.25, .25), rng.uniform(-.25, .25), 1), .9)]
    for n, o in cuts:
        n = Vector(n).normalized()
        g = bmesh.ops.bisect_plane(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:], plane_co=n*o, plane_no=n, clear_outer=True)
        es = [e for e in g['geom_cut'] if isinstance(e, bmesh.types.BMEdge)]
        if len(es) > 2:
            bmesh.ops.contextual_create(bm, geom=es)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=.03)
    flat = {f: rng.random() for f in bm.faces}
    to = lambda p: m+r @ Vector((p.x*w/2, p.y*d/2, p.z*h))
    ps = []
    for f, q in flat.items():
        if f.calc_area() < 1e-4 or f.normal.z < -.9:
            continue
        c = f.calc_center_median()
        o = r @ Vector((f.normal.x/w, f.normal.y/d, f.normal.z/h/2))
        skin = lichen2 if f.normal.z > .5 and q < .35 else shale if q > .8 else lichen
        vs = [v.co.copy() for v in f.verts]
        ps += vs
        mid = to(c+f.normal*rng.uniform(-.015, .03))                                       # each facet broken from its middle
        for i in range(len(vs)):
            u, v = vs[i], vs[(i+1) % len(vs)]
            k = (u+v)/2
            for s0, s1 in ((u, k), (k, v)):
                e0, e1 = to(s0), to(s1)
                face([e0, e1, e1+(mid-e1)*.55, e0+(mid-e0)*.55], skin, o)
                face([e0+(mid-e0)*.55, e1+(mid-e1)*.55, mid], skin, o)
    edges = [(e.verts[0].co.copy(), e.verts[1].co.copy()) for e in bm.edges]
    bm.free()
    n = max(3, round(h/2.))                                                              # solids in courses
    for q in range(n):
        lo, hi = -.45+1.35*q/n, -.45+1.35*(q+1)/n
        cut = []
        for zz in (lo, (lo+hi)/2, hi):
            cut += [a+(b-a)*((zz-a.z)/(b.z-a.z)) for a, b in edges if (a.z-zz)*(b.z-zz) < 0]
        if len(cut) < 3:
            continue
        x0, x1 = min(p.x for p in cut), max(p.x for p in cut)
        y0, y1 = min(p.y for p in cut), max(p.y for p in cut)
        for wide, deep in ((.92, .66), (.64, .92)):
            c = to(Vector(((x0+x1)/2, (y0+y1)/2, (lo+hi)/2)))
            solid(c.x, c.y, c.z, (x1-x0)*w/2*wide, (y1-y0)*d/2*deep, (hi-lo)*h, turn, tilt)


def feet_of(w, d, n, seed):
    """What broke off it, round its foot."""
    rng = random.Random(seed)
    for i in range(n):
        a = math.tau*(i+rng.uniform(-.3, .3))/n
        s = rng.uniform(1., 2.6)
        if abs(math.sin(a)*(w/2+1)) < 3.4:                                               # not before the way through
            continue
        rock((w/2+1)*math.sin(a), (d/2+1)*math.cos(a), -.2, s, s*.8, s*.6, rng.uniform(0, 180), rng.uniform(-12, 12), 0, seed*31+i, lichen if i % 3 else lichen2, hard=s > 1.7, n=6)


@piece('Boulder A of Long Scree, 30 by 17 m and 9 m high: three blocks and a crack one walks through')
def boulder_a():
    crag(-7.8, -.6, 13.5, 13., 7.6, 12, 4, 901)
    crag(6.9, 1.6, 11., 12.6, 8.6, 38, -5, 902)
    crag(10.8, -5.4, 7., 6., 4.2, 70, 6, 903)
    crag(-13.4, 5.2, 5., 4.6, 2.8, 20, 0, 904)
    feet_of(30, 17, 13, 905)


@piece('Boulder B of Long Scree, 34 by 15 m and 11 m high: a split block, a lintel of rock over its passage')
def boulder_b():
    crag(-9.5, 0, 15., 13., 10., 80, 5, 911)
    crag(8.8, -.4, 13., 12.6, 8.2, 25, -4, 912)
    crag(-.4, -.4, 11., 6.4, 3.4, 8, 3, 913, z=4.5)
    crag(15.2, 4.4, 5.4, 5., 3.2, 40, 0, 914)
    feet_of(34, 15, 13, 915)


@piece('Winch bay of Long Scree: a hall for a recovery truck, 26 by 18 m, its winch on the roof, a sheave over the road')
def winch_bay():
    hall(26, 18, eave=5.2, top=6.8, inset=2.4, front=[bay(-3.4, shutter=shut), door(8.4, leaf=metal), window(3.4, 3.)],
         back=[door(6, leaf=metal), window(-1, 2.8), window(-7, 2.8)], left=[window(-4, 2.6), door(3, leaf=metal)],
         right=[window(3, 2.6), window(-3, 2.6)], name='LONG SCREE')
    # `at` runs right as seen from outside: the bay is at x 3.4 of the front.
    T, gx = 6.92, 3.4
    for s in sides:                                                                     # the gantry, astride the bay
        beam((gx+s*4.2, 13.4, -1), (gx+s*1.3, 11.6, 13.2), .56, .62, ochre)
        beam((gx+s*4.2, 1., T), (gx+s*1.3, 10.8, 13.2), .4, .46, ochre)
        beam((gx+s*3.35, 12.85, 3.3+T-3.4), (gx+s*3.35, 3.8, T+1.6), .22, .26, iron)
        fk.block(gx+s*4.2, 13.4, -1.4, .5, 1.5, 1.5, concrete)
        solid(gx+s*3.6, 13., 3., .8, .8, 6.)
        fk.block(gx+s*4.2, 1., T, T+.3, 1.1, 1.1, iron)
        with fine():
            for z in (1.4, 2.6, 3.8):
                q = (z+1)/14.2
                box(gx+s*(4.2-2.9*q), 13.4-1.8*q, z, .7, .76, .5, dark)
    beam((gx-3.0, 12.6, 5.9), (gx+3.0, 12.6, 5.9), .4, .5, ochre)
    beam((gx-1.9, 11.2, 13.1), (gx+1.9, 11.2, 13.1), .7, .9, ochre)
    m = Vector((gx, 12.4, 12.7))                                                          # the sheave and the rope over it
    for i in range(14):
        a, b = (Vector((0, 1.15*math.sin(math.tau*(i+k)/14), 1.15*math.cos(math.tau*(i+k)/14))) for k in (0, 1))
        for s in sides:
            u = Vector((s*.16, 0, 0))
            face([m+u, m+a+u, m+b+u], iron, u)
        u = Vector((.16, 0, 0))
        face([m+a-u, m+b-u, m+b+u, m+a+u], ochre, a+b)
    drum = Vector((gx, -3.4, T+1.75))
    bar(drum+Vector((0, .3, 1.1)), m+Vector((0, -.4, 1.1)), .05, wire)
    bar(m+Vector((0, 1.15, 0)), (gx, 13.55, 7.1), .05, wire)
    box(gx, 13.55, 6.8, .5, .4, .7, red)
    lathe(gx, 13.55, [(0, 6.0), (.2, 6.1), (.24, 6.3), (.1, 6.5)], iron, 8)
    # The winch: a drum of rope between two cheeks, its engine beside it, a roof over the man at the levers.
    for i in range(16):
        a, b = (Vector((0, 1.15*math.sin(math.tau*(i+k)/16), 1.15*math.cos(math.tau*(i+k)/16))) for k in (0, 1))
        u = Vector((1.5, 0, 0))
        face([drum+a-u, drum+b-u, drum+b+u, drum+a+u], wire, a+b)
        for s in sides:
            v = Vector((s*1.56, 0, 0))
            face([drum+v, drum+v+a*1.35, drum+v+b*1.35], ochre, v)
            face([drum+v*.95, drum+v*.95+a*1.35, drum+v*.95+b*1.35], ochre, -v)
    for s in sides:
        fk.block(gx+s*1.9, -3.4, T, T+2., .4, 1.6, iron)
    fk.block(gx, -3.4, T, T+.3, 4.6, 3.6, iron)
    solid(gx, -3.4, T+1.7, 3.4, 2.4, 3.2)
    fk.block(gx+3.6, -3.4, T, T+1.7, 2., 2.6, drab, bevel=.06)
    with fine():
        for i in range(5):
            box(gx+3.6, -2.05, T+.5+.2*i, 1.4, .06, .08, dark)
        lathe(gx+4.2, -4.2, [(.14, T+1.7), (.14, T+2.8), (.2, T+2.8), (.2, T+2.95), (0, T+2.95)], iron, 8)
        for i in range(3):
            bar((gx-2.6+.2*i, -1.8, T+.9), (gx-2.6+.2*i, -1.65, T+1.5), .03, red, 5)
    fk.block(gx-2.5, -1.8, T, T+.95, 1., .5, dark)
    fk.rail([(-9.6, -8.9), (10.4, -8.9)], T, ochre)
    fk.rail([(10.4, -8.9), (10.4, 8.9), (gx+5, 8.9)], T, ochre)
    fk.rail([(gx-5, 8.9), (-10.4, 8.9), (-10.4, -4.8)], T, ochre)
    for x, y, w, d in ((-7.6, 4.6, 2.4, 2.4), (-3.4, -5.4, 1.8, 3.)):
        fk.block(x, y, T, T+1.25, w, d, metal, bevel=.05)
    # The way up: outside the right wall, over the shoulder by a landing.
    k = T/math.tan(math.radians(34))
    stairs(-14.2, 5.4, 0, T, 180, metal, w=1.5, hand=ochre, step=tread)
    slab(-15., -8.2, -10.4, 5.4-k, T, tread, .16, metal)
    fk.rail([(-14.95, 5.4-k), (-14.95, -8.15), (-10.4, -8.15)], T, ochre)
    fk.rail([(-13.4, 5.4-k), (-10.45, 5.4-k)], T, ochre)
    for y in (-8., 5.2-k):
        fk.block(-14.8, y, -1.5, T-.16, .18, .18, iron)
    # Inside: the pit under the truck's place, a stage behind it, shelves, the counter, a stove.
    fk.block(gx-4.1, 2.6, 0, 3.4, .22, 8.6, inside)
    fk.block(gx+4.2, .6, 0, 2.6, .22, 6.4, inside)
    fk.block(1.5, -4.6, 0, 3.4, 9.6, .22, inside)
    with fine():
        for s in sides:
            box(gx+s*1.5, 2., .1, .3, 9., .03, ochre)
        for i in range(8):
            box(8.05, -2.3+.62*i, 1.9, .06, .1, .7, (iron, ochre, dark, red)[i % 4])
        for y in (-6.6, 0, 5):
            for x in (-7.6, 4.6):
                box(x, y, 6.6, 2., .3, .1, lamp)
    for x, y, q, n in ((-11.6, 1.2, 90, 1), (-11.6, 4.8, 90, 2), (-6.6, -7.6, 0, 3), (11.4, 5.8, 90, 4)):
        rack(x, y, q, 3.2, n)
    fk.block(-5.6, 3.4, .08, 1.12, .7, 3.8, drab)
    box(-5.6, 3.4, 1.16, .9, 4., .08, plank)
    with fine():
        box(-5.6, 4.6, 1.45, .08, .5, .4, screen, 0)
        box(-5.6, 2.6, 1.25, .3, .4, .1, amber)
    fk.block(10.8, .6, .08, 1., 1.2, 4., metal)
    box(10.8, .6, 1.03, 1.3, 4.2, .08, plank)
    cabinet(-1.4, -8.2, 0, 1.2, 2.), cabinet(-2.8, -8.2, 0, 1.2, 1.8, c=pale), cabinet(9.4, -8.2, 0, 1.4, 2.1, c=red)
    lathe(-2.4, 1.2, [(.42, .08), (.42, 1.1), (.13, 1.25), (.11, 6.7)], iron, 12)
    solid(-2.4, 1.2, .7, .84, .84, 1.2)
    for i in range(4):
        lathe(10.6, -4.6+.03*i, [(.28, .08+.4*i), (.66, .1+.4*i), (.7, .27+.4*i), (.66, .46+.4*i), (.28, .48+.4*i)], black, 14)
    solid(10.6, -4.6, .9, 1.36, 1.36, 1.66)
    fk.point('bay', gx, 9.05, .08)
    fk.point('door', -8.4, 9.05, .08)
    fk.point('door.2', 6, -9.05, .08, 180)
    fk.point('door.3', 13.05, 3, .08, 90)
    fk.point('stock.1', -10.4, 4.8, .08, 270)
    fk.point('stock.2', -10.4, 1.2, .08, 270)
    fk.point('work.1', -4.6, 3.4, .08, 270)
    fk.point('work.2', 9.6, .6, .08, 90)
    fk.point('post.1', -8.6, 7.6, T, 0)
    fk.point('roof', -7, -3, T)


@piece('Lookout of Long Scree: twelve sides, a white dome with a dark eye, a gallery of windows over the map room')
def scree_lookout():
    n, r, F, H = 12, 7., 3.5, 2.7
    R = r/math.cos(math.pi/n)
    P = lambda i, q: ring(n, q)[i % n]
    foot = ring(n, R+.35)
    prism(foot, -3., fk.FLOOR, old, top=yard)
    fk.disc_solid(0, 0, R+.35, -3., fk.FLOOR, 12)
    low = {0: [door(0, leaf=metal)], 5: [door(0, leaf=metal)], 3: [window(0, 2.2)], 8: [window(0, 2.2)], 10: [window(0, 2.2)], 2: [window(0, 2.2)]}
    high = {9: [door(0, leaf=metal)]}
    for i in range(n):                                                                   # the walls, a sector each
        th = 360*i/n
        fk.wall(P(i+1, R-.17), P(i, R-.17), 0, F-.1, prefab, inside, low.get(i, ()), .34, iron)
        fk.wall(P(i+1, R-.17), P(i, R-.17), F-.1, H+.1, prefab, inside, high.get(i, [window(0, 2.5, sill=1.1, h=1.15)]), .34, iron)
        c = fk._turned(th-15) @ Vector((0, R+.04, 0))
        box(c.x, c.y, (F+H)/2, .36, .3, F+H, iron, th-15)
        q = fk._turned(th) @ Vector((0, r+.03, 0))
        with fine():
            box(q.x, q.y, .38, 3.3, .08, .6, prefab2, th)
            box(q.x, q.y, F-.02, 3.4, .14, .26, ochre, th)
    # The gallery: the back half of the round, its edge open over the map room, the inner flight up to it.
    e = .9
    back = [P(i, R-.3) for i in range(4, 10)]                                            # the corners behind the edge
    k = R-.3
    edge = []
    for a, b in ((P(3, k), P(4, k)), (P(9, k), P(10, k))):
        t = (e-a[1])/(b[1]-a[1])
        edge.append((a[0]+(b[0]-a[0])*t, e))
    poly = [edge[0]]+back+[edge[1]]
    poly = [p for i, p in enumerate(poly) if p[1] <= e+.001]
    face([(x, y, F) for x, y in poly], tread, (0, 0, 1))
    face([(x, y, F-.2) for x, y in poly], metal, (0, 0, -1))
    box(0, e-.04, F-.12, 2*edge[0][0], .1, .26, ochre)
    ys = [e, -1.6, -3.4, -4.9, -6., -6.7]
    for y1, y0 in zip(ys, ys[1:]):
        w = min(math.sqrt(max(0, (R-.3)**2-y**2)) for y in (y0, min(0, y1)))+.15
        solid(0, (y0+y1)/2, F-.1, 2*w, y1-y0, .2)
    slab(-2.4, e, -1., e+1.65, F, tread, .2, metal)
    long = (F-.08)/math.tan(math.radians(34))
    stairs(-1.+long, e+.85, .08, F, 270, metal, w=1.4, hand=ochre, step=tread)
    fk.rail([(-1., e+1.6), (-2.35, e+1.6), (-2.35, e), (edge[1][0] if edge[1][0] < 0 else edge[0][0], e)], F, ochre)
    fk.rail([(-1., e), (max(edge[0][0], edge[1][0]), e)], F, ochre)
    for x in (-2.3, 5.):
        fk.block(x, e-.1, .08, F-.2, .22, .22, iron)
    # A wall under the edge of the gallery, a gap in it by the stair's back; and one across the gallery.
    fk.wall((6.2, .7), (.5, .7), .08, F-.28, inside, inside, (), .2)
    fk.wall((-1.9, .7), (-6.4, .7), .08, F-.28, inside, inside, (), .2)
    fk.wall((1.6, -1.3), (1.6, -6.4), F, 2.2, inside, inside, (), .16)
    # The dome: twelve panels, ribs, a dark eye; it reaches out over the wall.
    z = F+H
    prof = [(R+.45, z-.05), (R+.45, z+.25), (6.3, z+1.15), (4.6, z+1.95), (2.5, z+2.45)]
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        for i in range(n):
            a, b, c, d = (*P(i, r0), z0), (*P(i+1, r0), z0), (*P(i+1, r1), z1), (*P(i, r1), z1)
            o = Vector((a[0]+b[0], a[1]+b[1], 5))
            face([a, b, c, d], shell if z0 > z else ochre, o)
            if z0 > z:
                beam(Vector(a)+Vector((0, 0, .04)), Vector(d)+Vector((0, 0, .04)), .16, .14, iron)
                face([(q[0]*.985, q[1]*.985, q[2]-.12) for q in (a, b, c, d)], inside, -o)
    face([(*P(i, R+.45), z-.05) for i in range(n)], inside, (0, 0, -1))
    lathe(0, 0, [(2.55, z+2.4), (2.55, z+2.62), (2.2, z+2.7)], iron, 12, smooth=False, turn=0)
    lathe(0, 0, [(2.2, z+2.68), (1.2, z+2.95), (0, z+3.05)], glass, 12)
    for r1, z0, z1 in ((R+.4, z-.05, z+.35), (6., z+.35, z+1.2), (4.4, z+1.2, z+2.), (2.5, z+2., z+2.8)):
        fk.disc_solid(0, 0, r1, z0, z1, 12)
    with fine():
        for i in range(0, n, 2):
            q = fk._turned(360*i/n) @ Vector((0, 4.3, 0))
            box(q.x, q.y, z-.12, 1.4, .3, .08, lamp, 360*i/n)
        for x in (-3, 3):
            box(x, -3, F-.26, 1.6, .3, .08, lamp)
    # Outside: the walk before the gallery's door, and the stair down along the wall.
    x0 = -R
    slab(x0-1.9, -2.2, x0+.55, 1.4, F, tread, .16, metal)
    stairs(x0-1.1, 1.4+F/math.tan(math.radians(34)), 0, F, 180, metal, w=1.5, hand=ochre, step=tread)
    fk.rail([(x0-1.85, 1.4), (x0-1.85, -2.15), (x0+.2, -2.15)], F, ochre)
    for y in (-2., 1.2):
        fk.block(x0-1.75, y, -2., F-.16, .16, .16, iron)
    # The map room: the table the pass is run from, sets, a stove; bunks behind; the long glass above.
    lathe(-3., 3.4, [(.9, .08), (.8, .95), (1.15, 1.), (1.15, 1.08), (0, 1.08)], dark, 16)
    lathe(-3., 3.4, [(.98, 1.09), (0, 1.09)], screen, 16)
    fk.disc_solid(-3., 3.4, 1., .08, 1.05, 8)
    desk(3.2, 5.1, 210, 2.6, screens=2)
    cabinet(-5.9, 1.5, 90, .9, 2.)
    cabinet(-3.2, -.1+.0, 180, 1.2, 1.9, c=pale)
    for x, y, t in ((3.9, -3.4, 60), (-4.2, -3.6, 300)):
        q = fk._turned(t)
        box(x, y, .5, 1., 2.1, .1, canvas, t)
        box(x, y, .3, .9, 2., .06, log, t)
        solid(x, y, .33, 1., 2.1, .5, t)
        with fine():
            p = q @ Vector((0, .75, 0))
            box(x+p.x, y+p.y, .6, .7, .4, .12, plate, t)
    lathe(-1.2, -5.2, [(.38, .08), (.38, 1.), (.12, 1.1), (.1, z+1.8)], iron, 12)
    solid(-1.2, -5.2, .6, .76, .76, 1.05)
    desk(4.4, -2.6, 300, 2.4, F, 2)
    case(-3.8, -4., F, 1.2, .9, .8, olive, 30)
    solid(-3.8, -4., F+.4, 1.2, .9, .8, 30)
    lathe(-2.4, -1.4, [(.3, F), (.08, F+.2), (.07, F+1.3)], iron, 8)
    with fine():
        beam((-2.4, -1.7, F+1.35), (-2.4, -.6, F+1.6), .2, .2, ochre)
    solid(-2.4, -1.4, F+.6, .3, .3, 1.2)
    fk.point('door', 0, r+.05, .08)
    q = fk._turned(150) @ Vector((0, r+.05, 0))
    fk.point('door.2', q.x, q.y, .08, 150)
    fk.point('door.3', x0-.05, .0, F, 270)
    fk.point('capture', -.7, 4.4, .08)
    fk.point('post.1', x0-1., -1.2, F, 270)
    fk.point('post.2', -3.8, -2.2, F, 200)
    fk.point('work.1', 2.7, 4.2, .08, 30)


@piece('A fence against the scree, 8 m long and 4 m high: raked posts, bars and a net, what it caught behind it')
def debris_fence():
    t = 12
    q = lambda x, y, z: Vector((x, y+z*math.tan(math.radians(t)), z))                     # it leans uphill, to +Y
    for x in (-3.9, 0, 3.9):
        beam(q(x, 0, -1), q(x, 0, 4.2), .24, .3, iron)
        beam(q(x, -.1, 3.4), (x, -2.6, -.4), .16, .18, iron)
        fk.block(x, -2.6, -.9, .1, .7, .7, old)
        solid(x, -1.2, 1.4, .2, .3, 3.2, 0, 35)
    for i in range(9):
        beam(q(-4.05, .16, .35+.46*i), q(4.05, .16, .35+.46*i), .07 if i % 2 else .13, .2 if i % 2 == 0 else .1, rusty if i % 4 == 2 else iron)
    with fine():
        for i in range(17):
            bar(q(-4+.5*i, .24, .1), q(-4+.5*i, .24, 4.1), .018, wire, 4)
    m = q(0, .1, 2.)
    solid(m.x, m.y, m.z, 8.1, .3, 4.4, 0, -t)
    rng = random.Random(77)
    for i in range(12):
        s = rng.uniform(.6, 1.7)
        rock(-3.6+.65*i, 1.6+rng.uniform(-.3, .7), -.2, s, s*.8, s*.75, rng.uniform(0, 180), rng.uniform(-20, 20), 0, 780+i, lichen if i % 3 else lichen2, hard=False, n=6)
    solid(0, 1.7, .3, 7.8, 1.5, 1.2)


@piece('The overlook at the outer bend: a round of field masonry over the drop, a railing, benches and a glass')
def stone_lookout():
    r, T = 5.6, 1.7
    lathe(0, 0, [(6.5, -7.), (6.2, -2.), (r, T-.25)], masonry, 24, smooth=False)
    lathe(0, 0, [(r, T-.25), (r+.2, T-.25), (r+.2, T), (0, T)], old, 24, smooth=False)
    fk.disc_solid(0, 0, r+.15, -7., T, 12)
    rng = random.Random(61)
    for j in range(5):                                                                    # the courses of its stones
        for i in range(18):
            a, z = 20*(i+.5*(j % 2)), T-.62-.72*j
            if abs((a+180) % 360-180) < 22:
                continue
            p = fk._turned(a) @ Vector((0, r+.02+.07*(j+.4), 0))
            box(p.x, p.y, z, rng.uniform(1.5, 1.92), .26, .62, masonry if rng.random() < .7 else lichen, a, rng.uniform(-2, 2), rng.uniform(-2, 2), bevel=.05)
    for i in range(8):                                                                    # a rose of the winds, set in the floor
        p = fk._turned(45*i) @ Vector((0, 1.5 if i % 2 else 1.9, 0))
        box(p.x, p.y, T+.005, .16, 1.8 if i % 2 else 2.8, .02, iron if i else ochre, 45*i)
    pts = [(p.x, p.y) for p in (fk._turned(a) @ Vector((0, r-.15, 0)) for a in range(20, 341, 20))]
    fk.rail(pts, T, ochre)
    stairs(0, r-.1+T/math.tan(math.radians(30))+.1, 0, T, 180, old, w=2.4, shut=True, slope=30, rails='')
    for a in (110, 180, 250):
        p = fk._turned(a) @ Vector((0, r-1.1, 0))
        fk.block(p.x, p.y, T, T+.42, 2.2, .5, plank, a)
        with fine():
            for k in sides:
                g = p+fk._turned(a) @ Vector((k*.8, 0, 0))
                box(g.x, g.y, T+.18, .3, .44, .36, masonry, a)
    lathe(1.6, -3.4, [(.4, T), (.4, T+.12), (.09, T+.2), (.08, T+1.2)], iron, 10)            # the glass
    beam((1.6, -2.9, T+1.2), (1.6, -4.1, T+1.4), .24, .24, ochre)
    solid(1.6, -3.4, T+.7, .4, .5, 1.4)
    post_lamp(-3.2, -3.4, T, 40)
    solid(-3.2, -3.4, T+1.5, .2, .2, 3)
    fk.point('post.1', 0, -3.6, T, 180)


@piece('A roof of canvas on six poles, 12 by 9 m, for work out of the wind')
def canopy():
    w, d, h, low = 6., 4.5, 4.5, 3.
    nx, ny = 12, 6
    def z(i, j):
        x, y = abs(i/nx*2-1), abs(j/ny*2-1)
        return h-(h-low)*y-.22*math.sin(math.pi*y)-.16*math.sin(math.pi*((2*x) % 1))*(1-.4*y)
    g = [[(-w+2*w*i/nx, -d+2*d*j/ny, z(i, j)) for i in range(nx+1)] for j in range(ny+1)]
    drape(g, canvas)
    for j in (0, ny):
        for i in range(nx):
            a, b = g[j][i], g[j][i+1]
            f = [a, b, (b[0], b[1], b[2]-.35), ((a[0]+b[0])/2, a[1], a[2]-.5), (a[0], a[1], a[2]-.35)]
            face(f, canvas, (0, 1 if j else -1, 0))
            face([(x, y-(.02 if j else -.02), q) for x, y, q in f], canvas, (0, -1 if j else 1, 0))
    for s in sides:
        solid(0, s*d/2, (h+low)/2-.1, 2*w, math.hypot(d, h-low), .14, 0, -s*math.degrees(math.atan2(h-low, d)))
        for x in (-w+.1, 0, w-.1):
            bar((x, s*(d-.1), -.4), (x, s*(d-.1), low+.05), .06, log)
            solid(x, s*(d-.1), 1.4, .16, .16, 3.)
            with fine():
                bar((x, s*(d-.1), low), (x*1.2, s*(d+1.8), 0), .015, rope, 4)
                box(x*1.2, s*(d+1.8), .1, .06, .06, .3, log)
    for x in (-w+.1, w-.1):
        bar((x, 0, -.4), (x, 0, h+.1), .07, log)
        solid(x, 0, 2., .18, .18, 4.4)
    bar((-w, 0, h-.03), (w, 0, h-.03), .06, log)
    with fine():
        for x in (-3, 0, 3):
            bar((x, 0, h), (x, 0, h-.7), .012, black, 4)
            box(x, 0, h-.8, .3, .3, .16, lamp)
    # Under it: a bench with its vice, two tool chests, an engine on a stand.
    fk.block(-3.8, -3.2, 0, .9, 3.2, .9, metal)
    box(-3.8, -3.2, .94, 3.4, 1., .08, plank)
    for x, c in ((4.9, ochre), (3.7, red)):
        fk.block(x, -3.3, .1, 1.15, 1., .7, c, bevel=.03)
        with fine():
            for i in range(4):
                box(x, -2.94, .3+.22*i, .8, .03, .04, dark)
    fk.block(4.2, 2.2, 0, .5, 1.8, 1., iron)
    fk.block(4.2, 2.2, .5, 1.35, 1.5, .8, dark, bevel=.06)
    with fine():
        box(-4.7, -3.2, 1.15, .3, .3, .34, iron)
        for i in range(5):
            box(-3.9+.36*i, -3.1, 1.02, .08, .4, .06, (ochre, iron, red)[i % 3], 24*i)
        for i in range(4):
            lathe(3.7+.34*i, 2.2, [(.11, 1.35), (.11, 1.6), (0, 1.62)], iron, 6)
        fk.pipe([(5., 2.2, 1.), (5.3, 2.2, 1.), (5.3, 2.2, .5)], .07, rusty, 6)
    fk.point('work.1', -3.6, -2.2, 0, 180)
    fk.point('work.2', 3., 2.2, 0, 90)


@piece('The recovery truck of Long Scree: a six-wheeler with its crane and winch, full cover')
def towtruck():
    carrier('crane', prefab)
    with fine():
        for s in sides:
            for i in range(4):
                box(s*1.27, -3.9+1.2*i, 1.3, .04, .5, .12, ochre if i % 2 else dark)


@piece('Two tall tanks of water and fuel oil on one foot, a ladder and their pipes')
def silos():
    fk.block(0, 0, -1.2, .4, 8.2, 4.4, old)
    for x, c in ((-2., shell), (2., plate)):
        lathe(x, 0, [(1.5, .4), (1.5, 1.1), (1.75, 1.3), (1.75, 7.2), (1.4, 8.), (.5, 8.4), (0, 8.4)], c, 20)
        for z in (2.6, 4.6, 6.6):
            lathe(x, 0, [(1.79, z), (1.79, z+.14)], iron, 20)
        fk.disc_solid(x, 0, 1.75, .4, 8., 8)
        with fine():
            lathe(x, 0, [(.3, 8.3), (.3, 8.8), (.4, 8.8), (.4, 8.95), (0, 9.)], iron, 8)
            for i in range(22):
                box(x, 1.92, .7+.34*i, .44, .05, .05, ochre)
            for k in sides:
                bar((x+k*.22, 1.92, .4), (x+k*.22, 1.92, 8.2), .03, ochre, 5)
            fk.pipe([(x, -1.7, 1.), (x, -2.1, 1.), (0, -2.1, 1.), (0, -2.1, .3)], .1, iron, 6)
    box(0, 0, 7.4, 1., .3, .12, iron)


if __name__ == '__main__':
    common.build(PIECES)
