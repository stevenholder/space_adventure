"""The Compact's places outside Haven Lock (docs/visual/frontier/towns, posts): the landmark and the works of each,
in the finishes and with the helpers of frontier_compact.py. struct.compact.<piece>, one kit with the rest.

Blender 4.5 -b --python art/tools/bpy/compact_places.py -- [piece ...]      (all, or those named)
"""
import contextlib
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import frontier_compact as fc
from frontier_compact import *   # finishes, helpers, and the geometry of frontier_kit
from frontier_compact import (pump, vent, mast, rack, desk, case, lockers, bench, cot, light, genset, pallet_spot, girder, raked, _counter)
fk, city_hoop = fc.fk, fc.city_hoop

fk.SOURCE = 'compact_places.py'
PIECES = {}
teal = paint('Medical teal', '1f8f8c', .6, .15, tex='plate')
panel = paint('Cold store panel', 'dfe0da', tex='ribs')
frost = paint('Cold room lining', 'dbe4e4', tex='plaster')
chill = paint('Cold light', 'c4f0f4', .4, light=2.2)
turf = paint('Turf', 'a3924a', tex='leaves')
curtain = paint('Strip curtain', 'c9dfdc', .3, alpha=.38)


def piece(text):
    def put(f):
        PIECES[f.__name__.rstrip('_')] = (f, text)
        return f
    return put


# ==== C6 Beacon: a cold store under two lamps ================================================================

def cross(x, y, z, s, turn, color=white):
    """A white cross, flat on a side."""
    n = (math.sin(math.radians(turn)), math.cos(math.radians(turn)), 0)
    t = s*.32
    for a, b, c, d in ((-s, s, -t, t), (-t, t, t, s), (-t, t, -s, -t)):
        face([(*off(x, y, turn, p, 0), z+q) for p, q in ((a, c), (b, c), (b, d), (a, d))], color, n)


def med(x, y, z, w=1.2, d=1.2, h=1.1, turn=0, hard=True, mark_=True):
    """A teal case of medicines on its pallet."""
    box(x, y, z+.08, w, d, .16, wood, turn)
    box(x, y, z+.16+(h-.16)/2, w-.06, d-.06, h-.16, teal, turn, bevel=.04)
    with fine():
        box(x, y, z+h-.14, w, d, .06, ivory, turn)
        if mark_:
            for t in (0, 180):
                px, py = off(x, y, turn+t, 0, d/2-.025)
                cross(px, py, z+h*.52, h*.2, turn+t)
    if hard:
        solid(x, y, z+h/2, w, d, h, turn)


def bay_rack(x, y, z, turn=0, w=8.4, h=5.2, seed=0, bays=3, levels=3, cold=True):
    """Pallet racking, three floors high: full cover, and one sees past the gaps in it."""
    def o(a, b):
        return off(x, y, turn, a, b)
    for i in range(bays+1):
        for j in sides:
            px, py = o(-w/2+w*i/bays, j*.55)
            box(px, py, z+h/2, .12, .12, h, blue, turn)
    with fine():
        for i in range(bays+1):
            for k in range(3):
                a, b = o(-w/2+w*i/bays, -.55), o(-w/2+w*i/bays, .55)
                bar((*a, z+.4+k*h/3), (*b, z+h/3+k*h/3-.2), .03, steel, 4)
    for k in range(levels):
        q = z+.14+k*(h-.5)/levels
        for j in sides:
            px, py = o(0, j*.55)
            box(px, py, q, w, .08, .16, ochre, turn)
        for i in range(bays*2):
            m = (i*5+k*3+seed*2) % 8
            if m == 3 and k:
                continue
            px, py = o(-w/2+w*(i+.5)/bays/2, 0)
            hh = .95+.12*(m % 4)
            c = (teal, teal, ivory, teal, blue, ivory, teal, orange)[m] if cold else (ivory, blue, wood, ivory, canvas, violet, ivory, ochre)[m]
            box(px, py, q+.08+hh/2, w/bays/2-.2, 1.06, hh, c, turn)
            with fine():
                box(px, py, q+.1, w/bays/2-.1, 1.1, .1, wood, turn)
    solid(x, y, z+h/2-.2, w, 1.2, h-.4, turn)


def chiller(x, y, z, turn=0, n=3):
    """The cold comes off the wall: a box with n fans, its pipe above."""
    w = n*1.5
    px, py = off(x, y, turn, 0, .5)
    box(px, py, z, w, .9, 1.4, ivory, turn, bevel=.05)
    with fine():
        for i in range(n):
            a = off(x, y, turn, (i-(n-1)/2)*1.45, .95)
            b = off(x, y, turn, (i-(n-1)/2)*1.45, 1.03)
            fk.sk.tube([(*a, z), (*b, z)], .56, steel, 14)
            c = off(x, y, turn, (i-(n-1)/2)*1.45, 1.05)
            fk.sk.tube([(*b, z), (*c, z)], .48, dark, 14)
        px, py = off(x, y, turn, 0, 1)
        box(px, py, z-.78, w*.8, .06, .06, chill, turn)


def fans(x, y, z, w=5.2, d=3.6, nx=3, ny=2):
    """A bank of condensers on a roof: waist high, then the fans."""
    box(x, y, z+.7, w, d, 1.1, ivory, bevel=.08)
    box(x, y, z+.1, w+.2, d+.2, .2, steel)
    solid(x, y, z+.7, w, d, 1.4)
    for i in range(nx):
        for j in range(ny):
            px, py = x+(i-(nx-1)/2)*w/nx, y+(j-(ny-1)/2)*d/ny
            r = min(w/nx, d/ny)*.43
            lathe(px, py, [(r, z+1.2), (r, z+1.5), (r*.86, z+1.5), (r*.86, z+1.36), (0, z+1.36)], steel, 14, False)
            with fine():
                for k in range(4):
                    box(px, py, z+1.42, r*1.6, .18, .03, dark, 45*k)
                lathe(px, py, [(.16, z+1.36), (.16, z+1.52), (0, z+1.52)], ochre, 8, False)


def strip_door(x, y, z, turn, w=3.4, h=3.4):
    """Clear strips in a cold door; one walks through them."""
    with fine():
        for i in range(int(w/.34)):
            if i % 4 == 2:
                continue
            px, py = off(x, y, turn, -w/2+.17+i*.34, .03*(-1)**i)
            box(px, py, z+h*.56, .31, .02, h*.86, curtain, turn)
        px, py = off(x, y, turn, 0, 0)
        box(px, py, z+h-.05, w, .2, .14, steel, turn)


def dock(x, y, w=4.2, h=4.2, n='1'):
    """A loading door on the front, shut: rubber cheeks, a hood, its number."""
    shutter(x, y, 0, w, h, 0)
    for k in sides:
        block(x+k*(w/2+.35), y+.35, 0, h+.1, .4, .7, dark)
        block(x+k*(w/2+.35), y+1.2, 0, 1., .3, .3, ochre)
    solid(x, y+.3, h/2, w+1.1, .6, h)
    fk.shape([(x+a*(w/2+.7), y+b, h+c) for a in sides for b, c in ((0, .15), (0, 1.15), (1.5, .15), (1.5, .45))],
             [(0, 1, 3, 2), (4, 5, 7, 6), (1, 5, 7, 3), (3, 7, 6, 2), (0, 2, 6, 4), (0, 1, 5, 4)], blue)
    with fine():
        box(x, y+1.2, h+.1, w*.6, .2, .08, amber)
        letters(n, x-w/2-1.2, y+.01, h-.5, 1.1, 0, blue)


@piece('Cold store of Beacon, 96 x 23 m: a hall behind a deep gate, a gallery round its back, two cold rooms of racks, a way over the roof')
def coldstore():
    H, Z, W = 9.7, 10., 7.3
    G = 4.6
    plinth(-48, -11.5, 48, 11.5)
    # The hall: stone; the cold rooms: ribbed panel over a stone foot.
    hall(0, 0, 30, 23, 0, H, stone, lining,
         n=[bay(0, shutter=shut), door(-9.4, 1.8, leaf=blue), door(9.4, 1.8, leaf=blue)],
         s=[window(-7, 5, 1.4, 6), window(7, 5, 1.4, 6), window(0, 4, 1.4, 6)],
         e=[door(2.4, 3.4, 3.4), door(-8, 1.6)], w_=[door(2.4, 3.4, 3.4), door(-8, 1.6)])
    for s in sides:
        side = [door(-9, 1.6, leaf=blue)]
        hall(s*31.5, 0, 33, 23, 0, W-.3, panel, frost,
             n=[door(s*-11.1, 3.4, 3.4)], s=[door(s*-1.5, 1.6, leaf=blue)],
             e=side if s > 0 else (), w_=side if s < 0 else (), skip='w' if s > 0 else 'e')
        crown_wall(33, 23, W, 1.1, .5, x=s*31.5, gaps=[('w' if s > 0 else 'e', -11.5, 11.5), ('e' if s > 0 else 'w', -4.6, -2.7)])
        for x in (26.8, 33.4, 40.):
            dock(s*x, 11.5, n=str(int((x-20)/6.5) + (0 if s < 0 else 3)))
        lintel(s*20.4, 11.5, 3.75, 4.8, 0, .8, 1.3)
        strip_door(s*20.4, 11.3, 0, 0)
        strip_door(s*14.8, 2.4, 0, 90)
        for x in (16.2, 23.4, 30.1, 36.7, 43.4, 47.4):
            pier(s*x, 11.5, -1.5, W+.1, 0, 1.1, 1.2)
        for x in (18, 26, 34, 42, 47.4):
            pier(s*x, -11.5, -1.5, W+.1, 180, 1.1, 1.2)
        for y in (-11, -6.4, 10.9):
            pier(s*48, y, -1.5, W+.1, 90*s, 1.1, 1.1)
        box(s*31.5, 11.52, 5.95, 32.6, .1, .5, blue)
        box(s*31.5, -11.52, 5.95, 32.6, .1, .5, blue)
        box(s*48.02, 0, 5.95, .1, 22.6, .5, blue)
        # The cold room: rows of racks, chillers on the back wall, a cross aisle front and back.
        for i, x in enumerate((21.5, 28.2, 34.9, 41.6)):
            if s < 0 and i == 0:
                continue
            bay_rack(s*x, 1.4 if i % 2 else .8, .08, 90, seed=i+(4 if s > 0 else 0))
        chiller(s*24.6, -11.1, 5.4, 0)
        chiller(s*36, -11.1, 5.4, 0)
        strips([(s*x, y) for x in (24.8, 31.6, 38.3, 45) for y in (-4, 5)], W-.35, 90, 3)
        for y in (-9.4, -7.6):
            pipe([(s*15.4, y, 6.6), (s*47.4, y, 6.6)], .12, (white_pipe, teal)[y > -8], 6)
        # Up: outside to its roof, and from there to the hall's.
        hx, hy = stairs(s*48.95, 8.2, 0, W, 180, steel, hand=ochre, rails='l' if s > 0 else 'r', step=grate)
        slab(min(s*47.9, s*49.8), hy-1.9, max(s*47.9, s*49.8), hy, W, grate, .16, steel)
        rail([(s*49.75, hy), (s*49.75, hy-1.85), (s*48.4, hy-1.85)], W, ochre)
        for y in (hy-.2, hy-1.7):
            block(s*49.6, y, -1.5, W-.16, .18, .18, steel)
        stairs(s*19.35, -7.6, W, Z, 270 if s > 0 else 90, steel, hand=ochre, step=grate)
        fans(s*35, 3.4, W)
        fans(s*26.4, 5.6, W, 3, 3, 2, 2)
        vent(s*41, -6.4, W, 3.4, 2.2, 1.3)
        vent(s*29, -5.6, W, 2.4, 1.8, 1.1)
        pipe([(s*32.3, 3, W+.5), (s*17, 3, W+.5), (s*17, 3, W+1.6), (s*14.6, 3, W+1.6)], .22, white_pipe, 8)
        lamps(s*46.6, 10.2, W+1.05, 0, .7)
    # Left: medicines are packed here, on benches before the racks.
    for y in (-2, 1.6, 5.2):
        fc.table(-20.6, y, .08, 3, 1.1, 90, False)
        with fine():
            for k in range(3):
                box(-20.6, y-1+k, .96, .5, .6, .3, (teal, ivory, teal)[k], bevel=.03)
    med(-24.2, 7.4, .08)
    med(-24.2, 6, .08)
    med(-24.2, 6.8, 1.2, hard=False)
    solid(-24.2, 6.8, 1.75, 1.2, 1.2, 1.1)
    # The gate: a deep chamfered mouth, eight metres wide, lit inside.
    for s in sides:
        tier(s*6.3, 13.2, -1.5, 7.2, 4., 3.8, 3.4, 3.2, stone, bevel=.12)
        block(s*4.6, 13., 0, 1.1, .35, 3, ochre)
        fk.shape([(s*x, y, z) for y in (11.4, 14.9) for x, z in ((8., 7.1), (4.5, 5.), (2.4, 7.1), (8., 7.6))],
                 [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], ivory, .05)
        with fine():
            box(s*4.42, 13.2, 3.2, .1, .5, 3, amber)
            box(s*6.3, 14.95, 3.6, 1.6, .16, 4.4, steel, tilt=0)
        px = s*6.3
        banner(px, 14.72, 6.6, 0, 1.4, 4.2)
    tier(0, 13.1, 7.1, 9.6, 16.6, 4, 13.6, 3.2, ivory, bevel=.1)
    solid(0, 13.1, 8.3, 15, 3.6, 2.5)
    box(0, 15.0, 8.1, 9.4, .3, 1.3, blue, bevel=.06)
    letters('BEACON', 0, 15.16, 7.75, .95, 0, white)
    strips([(-2, 13), (2, 13)], 7.15, 90, 3)
    crown_wall(30, 23, Z, 1.2, .6, holes=[(5, -7.2, 7, -2.36)],
               gaps=[('e', -8.6, -6.6), ('w', -8.6, -6.6)])
    for s in sides:
        lintel(s*9.4, 11.5, 3, 3.2, 0, .7, 1.2)
        pane(s*11.4, 11.5, 6.2, 4, 1.2, 0, lit)
        pier(s*14.2, 11.5, -1.5, Z+.1, 0, 1.3, 1.6)
        for x in (4.4, 14.2):
            pier(s*x, -11.5, -1.5, Z+.1, 180, 1.3, 1.3)
    # The gallery, a flight at each side, and the one to the roof.
    slab(-14.6, -11.1, 14.6, -5.6, G, grate, .2, steel)
    rail([(12.6, -5.6), (-12.6, -5.6)], G, ochre)
    for s in sides:
        stairs(s*13.6, 1.1, fk.FLOOR, G, 180, steel, hand=ochre, step=grate)
        for x in (4.6, 11.6):
            block(s*x, -5.9, .08, G-.2, .26, .26, steel)
    stairs(6, -10.4, G, Z, 0, steel, hand=ochre, step=grate)
    parapet(4.6, -7.6, 7.4, -2.1, Z, stone, 1, .2, gaps=[('n', 5.1, 6.9)])
    desk(-3.6, -7, G, 0, 2.6)
    desk(.4, -7, G, 0, 2.6)
    lockers(-9, -10.7, G, 0, 5)
    case(-6.4, -6.6, G, 1.5, 1.1, 1.1, blue)
    case(10.4, -6.8, G, 1.8, 1.2, 1.2, ivory)
    table(-11.6, -8.4, G, 2, 1)
    case(2, -10.4, G, 1.2, 1, 2, steel)
    # The floor of the hall.
    for i, (x, y) in enumerate(((-4.6, -1.4), (-6.8, -1.4), (4.6, -1.4), (6.8, -1.4), (-5.7, 7.4), (5.7, 7.4))):
        pallet_spot(i+1, x, y)
    for x, y in ((-10.6, -2.2), (-10.6, -.9), (10.6, -2.2), (-9.2, 4.6), (9.4, 5)):
        med(x, y, .08)
    med(-10.6, -1.6, 1.2, hard=False)
    solid(-10.6, -1.55, 1.75, 1.2, 1.2, 1.1)
    case(9.4, 3.4, .08, 1.3, 1.4, 1.9, ivory)
    case(-9.2, 6, .08, 1.3, 1.2, 1.9, blue)
    rack(-6.4, -10.4, .08, 0, seed=2)
    rack(6.4, -10.4, .08, 0, seed=5)
    desk(-10.4, -7.2, .08, 0, 2.4)
    desk(10.4, -7.2, .08, 0, 2.4)
    case(3.2, -6.2, .08, 1.4, 1.1, 1.1, orange)
    case(-3.2, -6.2, .08, 1.4, 1.1, 1.1, teal)
    girder((-14, 2.4), (14, 2.4), 8.7)
    strips([(-7, 5), (0, 5), (7, 5), (-7, -2), (0, -2), (7, -2)], H-.05, 0, 3)
    strips([(-7, -8.4), (0, -8.4), (7, -8.4)], G-.22, 0, 2.6)
    with fine():
        for s in sides:
            box(s*3.2, 5.4, .09, .14, 11.6, .012, ochre)
            for i in range(4):
                box(s*2.7, 14.6+i*.9, .09, .8, .16, .012, ochre, 35*s)
    # Its roof: skylights one takes cover behind, the plant, a mast.
    for x in (-9, -3, 3):
        box(x, 3.4, Z+.45, 3.6, 5.4, .9, ivory, bevel=.1)
        box(x, 3.4, Z+.93, 3, 4.8, .1, lit)
        solid(x, 3.4, Z+.5, 3.6, 5.4, 1)
    vent(-8, -6.6, Z, 3.4, 2.4, 1.5)
    vent(0, -8.6, Z, 2.4, 1.6, 1.2)
    vent(11, 5, Z, 2.6, 3, 1.4)
    mast(11.4, -9.4, Z, 7)
    lamps(-13.6, 10.2, Z+1.15, 0, .8)
    lamps(13.6, 10.2, Z+1.15, 0, .8)
    point('bay', 0, 7.2, .08)
    point('door', -9.4, 11.3, .08)
    point('door.2', 9.4, 11.3, .08)
    point('door.3', -20.4, 11.2, .08)
    point('door.4', 20.4, 11.2, .08)
    point('door.5', -30, -11.3, .08, 180)
    point('door.6', 30, -11.3, .08, 180)
    point('door.7', -47.8, -9, .08, 270)
    point('door.8', 47.8, -9, .08, 90)
    for i, (x, y, z, t) in enumerate(((-10.4, -8.2, .08, 0), (10.4, -8.2, .08, 0), (-22, 1.6, .08, 90), (-22, -2, .08, 90),
                                      (25, 4, .08, 90), (38, -6.5, .08, 180), (-38, 7.6, .08, 0), (-3.6, -8, G, 0), (.4, -8, G, 0))):
        point('work.%d' % (i+1), x, y, z, t)
    point('post.1', -4, 16.4)
    point('post.2', -9, -6.2, G)
    point('capture', 0, -8, .08)
    point('roof', 9, -5, Z)


@piece('Beacon pylon, 19 m: a cobalt lattice on a rescue ochre foot, one great amber lamp on its head')
def pylon():
    H = 16.4
    tier(0, 0, -1.5, 1.2, 4.6, 4.6, 3.8, 3.8, stone, bevel=.12)
    tier(0, 0, 1.2, 1.9, 3.2, 3.2, 2.9, 2.9, ochre, bevel=.08)
    def leg(a, b, z):
        t = (z-1.9)/(H-1.9)
        r = 1.35*(1-t)+.62*t
        return Vector((a*r, b*r, z))
    for a in sides:
        for b in sides:
            bar(leg(a, b, 1.6), leg(a, b, H), .2, blue, 6)
    n = 7
    zs = [1.9+(H-1.9)*(1-(1-i/n)**1.25) for i in range(n+1)]
    ring = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for i, z in enumerate(zs):
        for k in range(4):
            a, b = ring[k], ring[(k+1) % 4]
            bar(leg(*a, z), leg(*b, z), .1, blue, 5)
            if i < n:
                p, q = (a, b) if (i+k) % 2 else (b, a)
                bar(leg(*p, z), leg(*q, zs[i+1]), .085, blue, 5)
    solid(0, 0, 9, 2.4, 2.4, 14.5)
    with fine():
        for i in range(28):
            z = 2.2+i*.5
            t = (z-1.9)/(H-1.9)
            r = 1.35*(1-t)+.62*t
            box(0, r+.12, z, .5, .05, .05, ochre)
        for k in sides:
            bar((k*.26, 1.42, 2), (k*.26, .74, H), .03, ochre, 4)
    lathe(0, 0, [(.6, H-.4), (1.5, H+.1), (1.5, H+.3), (.9, H+.3)], steel, 12, False)
    lathe(0, 0, [(.95, H+.3), (1.05, H+1.1), (.95, H+1.9)], amber, 12)
    lathe(0, 0, [(1.35, H+1.9), (1.35, H+2.1), (.5, H+2.5), (.2, H+2.6), (0, H+2.6)], steel, 12, False)
    with fine():
        for i in range(8):
            t = math.tau*i/8
            bar((1.1*math.cos(t), 1.1*math.sin(t), H+.3), (1.1*math.cos(t), 1.1*math.sin(t), H+1.95), .05, steel, 4)
            u = t+math.tau/8
            bar((1.45*math.cos(t), 1.45*math.sin(t), H+.9), (1.45*math.cos(u), 1.45*math.sin(u), H+.9), .035, ochre, 4)
            bar((1.45*math.cos(t), 1.45*math.sin(t), H+.2), (1.45*math.cos(t), 1.45*math.sin(t), H+.9), .035, ochre, 4)
        for s in sides:
            box(0, s*1.92, .5, 1.6, .1, .8, steel)


@piece('Transfer bay, 32 x 12 m: a truck drives through under the roof along +Y, the goods stand behind it, a flight to its roof')
def transfer():
    H = 5.7
    fk.footing(-16, -6, 16, 6, grit, deck, lip=.2)
    slab(-16, -6, 16, 6, H+.3, deck, .35, lining, ivory)
    cope(-16, -6, 16, 6, H+.3, h=1, gaps=[('w', -4.9, -3)])
    box(0, 6.5, H-.1, 32.6, .16, .5, blue)
    for i, x in enumerate((-15.2, -5.1, 5.1, 15.2)):
        for y in (5.5, -.6):
            block(x, y, -1, .9, .9, .9, ochre)
            block(x, y, .9, H, .42, .5, steel)
            with fine():
                for k in sides:
                    if abs(x+k*1.5) < 15.6:
                        bar((x, y, H-1.6), (x+k*1.5, y, H-.1), .09, steel, 5)
                box(x, y+.3, 2.7, .34, .3, .5, amber)
        box(x, 2.4, H-.2, .34, 6.6, .4, steel)
    # Its back: stone, with three ways through.
    fk.wall((-15.8, -5.8), (15.8, -5.8), 0, H, stone, lining, t=.4,
            openings=[door(-8.6, 3, 3.2), door(1, 1.8), door(9.4, 3, 3.2), window(-3.6, 3, 1.4, 1.2), window(5, 2.4, 1.4, 1.2), window(-13, 2, 1.4, 1.2), door(13.6)])
    for x in (-15.4, -5.8, 2.6, 15.4):
        pier(x, -6, -1.5, H+.2, 180, 1.1, 1.1)
    # An office at +X, glazed.
    hall(13.2, -3.2, 5.2, 5.2, .08, 3, ivory, lining, n=[window(-.6, 2.6, 1.1, 1.2, pane=clear, bars=2)], w_=[door(.6)], s=[door(.4)], e=[window(0, 2, 1.1, 1.2, pane=clear)], t=.24)
    slab(10.5, -5.9, 15.9, -.5, 3.3, deck, .22, lining, ivory)
    desk(13.2, -1.4, .08, 0, 2.4)
    lockers(12, -4.3, .08, 270, 3)
    # What waits: pallets of medicines, and cases one stands behind.
    for x, y, n in ((-12.6, -2.2, 2), (-11.2, -2.2, 1), (-7.6, -3.2, 2), (-6.2, -3.2, 2), (-1.2, -2.3, 2), (3.4, -2.6, 1), (4.8, -2.6, 2), (6.2, -2.6, 1)):
        med(x, y, .08)
        if n > 1:
            med(x, y, 1.18, h=1.)
    case(-2.7, -2.4, .08, 1.3, 1.3, 1.3, ivory)
    case(-9.2, -3.2, .08, 1.3, 1.4, 1.1, ochre)
    for i, x in enumerate((-10, -3.4, 2.1, 7.8)):
        pallet_spot(i+1, x, -.9 if i % 2 else -1.)
    with fine():
        for y in (.35, 5.0):
            box(0, y, .09, 31.6, .12, .012, ochre)
        for i in range(5):
            for k in sides:
                face([(-11+i*5.5+a, 2.7+k*b, .092) for a, b in ((-.5, 0), (-.1, 0), (-.7, .7), (-1.1, .7))], white, (0, 0, 1))
    strips([(x, 2.7) for x in (-10, 0, 10)]+[(x, -3) for x in (-10, 0)], H-.1, 90, 2.8)
    # To the roof.
    hx, hy = stairs(-16.95, 5.4, 0, H+.3, 180, steel, hand=ochre, rails='r', step=grate)
    slab(-17.8, hy-1.5, -15.9, hy, H+.3, grate, .16, steel)
    rail([(-17.75, hy), (-17.75, hy-1.45), (-16.4, hy-1.45)], H+.3, ochre)
    block(-17.6, hy-1.3, -1.5, H+.1, .18, .18, steel)
    vent(-7, -2, H+.3, 3, 2, 1.2)
    vent(3, 1.6, H+.3, 2.2, 2.2, 1.1)
    vent(10.6, -2.6, H+.3, 3.4, 1.8, 1.4)
    case(-1.6, 3.6, H+.3, 2.2, 1.1, 1, steel)
    point('bay', 0, 2.5, .08, 90)
    point('door', 1, -5.9, .08, 180)
    point('door.2', -8.6, -5.9, .08, 180)
    point('door.3', 13.6, -5.7, .08, 180)
    point('work.1', 13.2, -2.6, .08)
    point('work.2', -7, -1.7, .08, 180)
    point('work.3', 4.2, -1.1, .08, 180)
    point('post.1', -14, .2, .08)
    point('roof', 6, 2, H+.3)


@piece('Pump house of the depot, 22 x 15 m: three pumps in a pit of pipes, a control room over them, valves outside')
def pumphouse():
    H = 6.0
    plinth(-11, -7.5, 11, 7.5)
    hall(0, 0, 22, 15, 0, H, stone, lining,
         n=[door(6.4, 1.8, leaf=blue), door(-6, 3, 3.2), window(1, 4, 1.4, 3.6, pane=clear, bars=3)],
         s=[door(-8.4, leaf=blue), window(0, 4, 1.4, 1.6, pane=clear, bars=3)], e=[door(5.4, leaf=blue), window(-1, 2.4, 1.2, 3.8)], w_=[window(-2, 3, 1.4, 3.6)])
    crown_wall(22, 15, H+.3, 1.1, .6, holes=[(8.2, -1.6, 10.2, 4.06)])
    lintel(6.4, 7.5, 3, 3.2, 0, .7, 1.2)
    lintel(-6, 7.5, 3.6, 4.4, 0, .8, 1.2)
    for x in (-10.4, -2.6, 3.8, 10.4):
        pier(x, 7.5, -1.5, H+.1, 0, 1.1, 1.3)
        pier(x, -7.5, -1.5, H+.1, 180, 1.1, 1.2)
    for s in sides:
        for y in (-6.8, 1.6, 7.):
            pier(s*11, y, -1.5, H+.1, 90*s, 1.1, 1.1)
    letters('PUMPS', 6.4, 8.72, 3.12, .5, 0, white)
    for i, x in enumerate((-7.4, -3.2, 1)):
        pump(x, -1.6, .08, 90)
        pipe([(x, -3.3, 1.03), (x, -5.6, 1.03), (x, -5.6, .3)], .32, white_pipe)
    pipe([(-10.4, -5.9, .6), (4, -5.9, .6)], .4, rust, 12, True)
    pipe([(-10.7, -5.9, 3.2), (-13, -5.9, 3.2), (-13, -5.9, .7), (-13, 1, .7), (-13, 1, -.5)], .4, white_pipe, 12, True)
    pipe([(-10.7, -3.6, 2.4), (-14.2, -3.6, 2.4), (-14.2, -3.6, -.5)], .32, rust, 10, True)
    with fine():
        for y in (-3.4, -1):
            lathe(-13, y, [(.5, .2), (.5, 1.2)], blue, 10, False)
            bar((-13, y, 1.1), (-13, y, 1.7), .06, steel, 5)
            city_wheel(-13, y, 1.72, .34)
    fk.wall((4.4, -7.1), (4.4, 7.1), .08, H-.1, lining, openings=[door(4.8, 1.6), door(-4.4, 1.6), window(0, 3, 1.3, 1.2, pane=clear, bars=1)], t=.3)
    stairs(9.2, -5.2, .08, H+.3, 0, steel, hand=ochre, step=grate)
    parapet(7.9, -1.9, 10.5, 4.3, H+.3, stone, 1, .2, gaps=[('n', 8.3, 10.1)])
    desk(6, 0, .08, 90, 2.6)
    lockers(4.95, 3, .08, 270, 3)
    case(5.5, -6.4, .08, 1.6, 1, 1.9, steel)
    case(7.6, 5.2, .08, 1.2, 1.2, 1.1, orange)
    rack(-9.6, 4.2, .08, 90, seed=3)
    case(-1.4, 5.2, .08, 1.6, 1.2, 1.2, blue)
    case(2.6, 4.2, .08, 1.2, 1.6, 2, ivory)
    pallet_spot(1, -8, 4.4)
    pallet_spot(2, -4, 4.4)
    strips([(-7, 3.4), (-1, 3.4), (-7, -2), (-1, -2), (6.6, 3), (6.6, -4)], H-.05)
    vent(-6, 2, H+.3, 3.4, 2.4, 1.4)
    vent(-1, -3, H+.3, 2.4, 1.8, 1.1)
    fans(3.4, 3.2, H+.3, 3, 3, 2, 2)
    pipe([(-8, -5, H+.3), (-8, -5, H+.9), (1, -5, H+.9), (1, -5, H+.3)], .2, rust)
    point('door', 6.4, 7.3, .08)
    point('door.2', -6, 7.3, .08)
    point('door.3', -8.4, -7.3, .08, 180)
    point('door.4', 10.8, 5.4, .08, 90)
    point('work.1', 7, 0, .08, 270)
    point('work.2', -5.2, 1.2, .08, 180)
    point('work.3', -.9, 1.2, .08, 180)
    point('post.1', 3.4, 9)
    point('roof', -4, 5, H+.3)


def city_wheel(x, y, z, r, color=ochre):
    fk.city.hoop(x, y, z, r, .05, .05, color, 12)
    for k in range(3):
        t = math.pi*k/3
        bar((x-r*math.cos(t), y-r*math.sin(t), z), (x+r*math.cos(t), y+r*math.sin(t), z), .03, color, 4)


@piece('Fuel stand, 12 x 8 m: two pumps on an island under a raked roof, a lane on each side')
def fuelstand():
    fk.footing(-5, -1, 5, 1, grit, stone, deep=1)
    block(0, 0, 0, .24, 10, 2, stone, bevel=.05)
    for x in (-3.8, 3.8):
        tier(x, 0, .2, 5.2, 1., 1., .6, .6, stone, bevel=.06)
    slab(-6, -4.4, 6, 4.4, 5.55, deck, .4, lining, ivory)
    cope(-6, -4.4, 6, 4.4, 5.55, h=.7)
    for k in sides:
        box(0, k*4.9, 5.45, 12.8, .14, .55, blue)
        letters('FUEL', 0, k*4.98, 5.27, .42, 90-90*k, white)
        with fine():
            box(0, k*2.4, 5.1, 6, .3, .08, warm)
    for x in (-1.6, 1.6):
        box(x, 0, 1.2, 1.1, .7, 1.95, ivory, bevel=.06)
        box(x, 0, 2.3, 1.2, .8, .3, orange, bevel=.04)
        solid(x, 0, 1.2, 1.2, .8, 2.3)
        with fine():
            for k in sides:
                box(x, k*.36, 1.65, .7, .03, .4, screen)
                box(x+.3, k*.4, 1.1, .16, .12, .3, dark)
                bar((x+.3, k*.42, 1.1), (x+.62, k*.5, .5), .04, dark, 5)
                bar((x+.62, k*.5, .5), (x+.56, k*.42, 1.9), .04, dark, 5)
    case(0, 0, .24, .8, .8, 1, ochre)
    for x in (-5.4, 5.4):
        for y in (-1.3, 1.3):
            block(x*.96, y*.6, -.4, 1.1, .3, .3, ochre)
    point('work.1', 0, 1.6, 0)


def _forklift():
    box(0, -.35, .72, 1.2, 1.9, .7, ochre, bevel=.08)
    box(0, -1.2, .95, 1.2, .5, 1.05, steel, bevel=.08)
    box(0, -.55, 1.15, .6, .55, .14, dark)
    box(0, -.85, 1.45, .6, .14, .6, dark)
    for s in sides:
        bar((s*.52, .5, 1), (s*.48, .3, 2.25), .05, steel, 5)
        bar((s*.52, -1.2, 1.4), (s*.48, -.95, 2.25), .05, steel, 5)
        box(s*.35, .85, 1.35, .12, .14, 2.5, steel)
        box(s*.3, 1.5, .16, .13, 1.2, .07, steel)
        for y, r in ((.5, .36), (-.95, .3)):
            fk.sk.tube([(s*.42, y, r), (s*.68, y, r)], r, dark, 12)
            with fine():
                fk.sk.tube([(s*.68, y, r), (s*.7, y, r)], r*.5, ochre, 8)
    box(0, -.32, 2.28, 1.1, 1.4, .07, steel)
    with fine():
        for q in (.4, .9, 2.5):
            box(0, .87, q, .8, .1, .1, steel)
        box(0, -.32, 2.4, .2, .2, .16, amber)
        bar((0, .35, 1.1), (0, .1, 1.5), .03, steel, 4)
        city_wheel(0, .1, 1.52, .17, dark)


@piece('Fork truck at rest with a case of medicines on its forks')
def forklift():
    _forklift()
    med(0, 1.55, .2, 1.1, 1.1, 1.05, hard=False)
    solid(0, .1, 1.15, 1.35, 2.9, 2.3)
    solid(0, 1.55, .7, 1.1, 1.1, 1.2)


@piece('Fork truck at rest, its forks empty')
def forklift_empty():
    _forklift()
    solid(0, -.3, 1.15, 1.35, 2.2, 2.3)


@piece('Cases of medicines on pallets, 4 x 2.6 m, stacked two high at one end')
def medcases():
    for x, y in ((-1.35, -.65), (-1.35, .65), (0, -.65), (0, .65), (1.35, -.65)):
        med(x, y, 0)
    for x, y in ((-1.35, -.65), (-1.35, .65), (0, -.6)):
        med(x, y, 1.1, h=1.)


@piece('One pallet of medicines')
def medcase():
    med(0, 0, 0)


@piece('Yard light, 10 m: four lamps on a frame')
def floodlight():
    tier(0, 0, -.8, .9, 1.2, 1.2, .9, .9, stone, bevel=.05)
    bar((0, 0, .8), (0, 0, 9.6), .14, steel, 8)
    solid(0, 0, 4.8, .3, .3, 9.6)
    for z in (9., 9.7):
        box(0, 0, z, 2.6, .14, .12, steel)
        for x in (-.9, .9):
            for k in sides:
                box(x, k*.28, z+.06, .8, .3, .5, steel, tilt=-22*k)
                box(x, k*.44, z-.0, .66, .06, .38, amber, tilt=-22*k)
    with fine():
        for i in range(16):
            box(0, .2, 1.4+i*.45, .4, .04, .04, ochre)


def _sign(rows):
    """Arrow boards on a post: (name, -1 or 1)."""
    bar((0, 0, -.4), (0, 0, 3.4), .07, steel, 6)
    solid(0, 0, 1.6, .16, .16, 3.4)
    for i, (text, s) in enumerate(rows):
        z = 3.1-.5*i
        pts = [(-1.3, -.2), (1., -.2), (1.3, 0), (1., .2), (-1.3, .2)]
        for k in sides:
            face([(s*x+s*.4, k*.09, z+y) for x, y in pts], blue if i < 2 else ivory, (0, k, 0))
            letters(text, s*.35, k*.09, z-.11, .28, 90-90*k, white if i < 2 else blue)
        box(s*.4, 0, z, 1.9, .16, .36, steel)


@piece('Way sign at Beacon')
def sign_beacon():
    _sign((('STILLWATER', 1), ('HAVEN LOCK', -1), ('SAILBANK', 1)))


@piece('Way sign at Buoy')
def sign_buoy():
    _sign((('STILLWATER', 1), ('BEACON', -1), ('SAILBANK', -1)))


@piece('Way sign at Sailbank')
def sign_sailbank():
    _sign((('BEACON', 1), ('ICEHOOK', -1), ('MORAINE', -1)))


@piece('Two tanks of liquid nitrogen on their cradles, 10 x 6 m, with the frosted pipes')
def dewars():
    fk.footing(-5.2, -3.2, 5.2, 3.2, grit, deck, deep=1, lip=.1)
    for y in (-1.6, 1.6):
        a = [(-4.4, .4), (-4.1, 1), (-3.4, 1.3), (3.4, 1.3), (4.1, 1), (4.4, .4)]
        for (p, r), (q, s) in zip(a, a[1:]):
            fk.sk.tube([(p, y, 1.9), (q, y, 1.9)], (r+s)/2, ivory, 16, smooth=True)
        fk.sk.tube([(-.5, y, 1.9), (.7, y, 1.9)], 1.32, teal, 16)
        for x in (-2.8, 2.8):
            box(x, y, .55, .5, 2.2, .95, steel)
            with fine():
                fk.sk.tube([(x-.12, y, 1.9), (x+.12, y, 1.9)], 1.34, steel, 16)
        solid(0, y, 1.6, 8.6, 2.5, 3.1)
        pipe([(4.3, y, 1.9), (5, y, 1.9), (5, y, .6)], .13, white, 8)
    pipe([(5, -2.6, .6), (5, 2.6, .6)], .16, white, 8, True)
    with fine():
        for y in (-1.6, 1.6):
            lathe(-1.8, y, [(.35, 3.1), (.35, 3.5), (0, 3.5)], steel, 10, False)
        city_wheel(5, 0, .95, .28)


# ==== C10 Buoy: a keep in battered walls on the headland ======================================================

def rim(points, z, h=.9, over=.45, color=ivory, gaps=()):
    """The storm eave round any outline (anticlockwise from above); gaps: the edges it leaves open."""
    n = len(points)
    P = [Vector((*p, 0)) for p in points]
    def out(i):
        v = (P[(i+1) % n]-P[i]).normalized()
        return Vector((v.y, -v.x, 0))
    def at(i, q, zz):                                  # the corner i, q metres out
        a, b = out(i-1), out(i)
        m = (a+b).normalized()
        p = P[i]+m*(q/max(.3, m.dot(b)))
        return p.x, p.y, zz
    rings = [(0, z-.25), (over, z+.25), (over, z+h-.3), (over-.3, z+h), (-.35, z+h), (-.35, z)]
    for i in range(n):
        if i in gaps:
            continue
        j, o = (i+1) % n, out(i)
        for (a, za), (b, zb) in zip(rings, rings[1:]):
            look = o+Vector((0, 0, .2)) if zb > za and b >= a else o+Vector((0, 0, .8)) if a > 0 and b > 0 else Vector((0, 0, 1)) if za == zb else -o
            face([at(i, a, za), at(j, a, za), at(j, b, zb), at(i, b, zb)], color, look)
        m, v = (P[i]+P[j])/2, P[j]-P[i]
        solid(m.x, m.y, z+h/2, v.length+.4, .7, h, math.degrees(math.atan2(o.x, o.y)))


def floor_solids(points, z0, z1, step=1.):
    """Boxes that fill an outline symmetrical about x = 0, in strips along X."""
    ys = [p[1] for p in points]
    y0, y1 = min(ys), max(ys)
    n = max(1, math.ceil((y1-y0)/step))
    strips_ = []
    for k in range(n):
        y = y0+(y1-y0)*(k+.5)/n
        xs = []
        for a, b in zip(points, points[1:]+points[:1]):
            if (a[1]-y)*(b[1]-y) < 0:
                xs.append(a[0]+(b[0]-a[0])*(y-a[1])/(b[1]-a[1]))
        w = round(max(xs)-min(xs), 3)
        if strips_ and abs(strips_[-1][2]-w) < .01:
            strips_[-1][1] = y0+(y1-y0)*(k+1)/n
        else:
            strips_.append([y0+(y1-y0)*k/n, y0+(y1-y0)*(k+1)/n, w])
    for a, b, w in strips_:
        solid(0, (a+b)/2, (z0+z1)/2, w, b-a, z1-z0)


def _bastion(long, over=False):
    """The wall: battered outside (+Y), buttressed, a walk at 3.2 behind the parapet."""
    tier(0, .1, -1.5, 4.5, long, 2.6, long, 1.1, stone, dy=-.35, hard=False)
    solid(0, .1, 1, long, 2.2, 5)
    solid(0, -.15, 4, long, 1.2, 1.)
    tier(0, -.25, 4.5, 4.85, long+.06, 1.5, long+.06, 1.2, ivory, bevel=.06, hard=False)
    slab(-long/2, -2.7, long/2, -.6, 3.3, grate, .16, steel)
    if not over:
        rail([(long/2-.1, -2.65), (-long/2+.1, -2.65)], 3.3, ochre)
    n = max(1, round(long/6))
    for i in range(n):
        x = (i-(n-1)/2)*long/n
        fk.shape([(x+a, y, z) for a in (-.75, .75) for y, z in ((.3, -1.5), (3., -1.5), (1.9, 2.2), (.9, 4.9), (.0, 4.9))],
                 [(0, 1, 2, 3, 4), (5, 6, 7, 8, 9), (0, 1, 6, 5), (1, 2, 7, 6), (2, 3, 8, 7), (3, 4, 9, 8), (4, 0, 5, 9)], stone, .05)
        solid(x, 1.6, .4, 1.5, 1.9, 3.8)
        solid(x, .8, 3.5, 1.5, 1.2, 2.7)
        block(x, -2.5, -1, 3.14, .2, .2, steel)
        with fine():
            box(x, 1.05, 4.98, 1.2, .5, .14, ivory)
            box(x+.0, -.95, 2.5, .5, .2, .3, amber if i % 2 == 0 else steel)
            box(x, 2.45, 1.35, .7, .06, .9, steel, tilt=22)


@piece('Battered wall of a post, 12 m, its front to +Y, with a walk behind the parapet')
def bastion():
    _bastion(12)


@piece('Battered wall, 8 m')
def bastion_8():
    _bastion(8)


@piece('Battered wall, 5 m')
def bastion_5():
    _bastion(5)


@piece('Battered wall, 12 m, with a flight up to the walk inside it')
def bastion_steps():
    _bastion(12, True)
    rail([(5.9, -2.65), (-2.4, -2.65)], 3.3, ochre)
    rail([(-4.2, -2.65), (-5.9, -2.65)], 3.3, ochre)
    slab(-4.2, -4.5, -2.4, -2.6, 3.3, grate, .16, steel)
    rail([(-2.4, -2.7), (-2.4, -4.45), (-4.2, -4.45)], 3.3, ochre)
    stairs(-4.2-3.3/math.tan(math.radians(fk.SLOPE)), -3.6, 0, 3.3, 90, steel, hand=ochre, step=grate)
    for x in (-4, -2.6):
        block(x, -4.3, -1, 3.14, .18, .18, steel)
    point('roof', 1, -1.6, 3.3)


@piece('Battered wall, 12 m, with rungs of stone up its outside: the way over it, for those who know it')
def bastion_over():
    _bastion(12)
    # Rock against its foot, in steps a body climbs, to a notch in the parapet.
    for i, (x, y, w, h) in enumerate(((-5.4, 3.4, 2.6, .55), (-4.1, 3.2, 2.2, 1.1), (-3.6, 2.3, 1.9, 1.65), (-1.9, 2.4, 2.2, 2.2), (-.6, 2.2, 1.9, 2.75), (.4, 1.7, 1.8, 3.3), (1.3, 1.3, 1.6, 3.85), (.1, .9, 1.5, 4.4))):
        tier(x, y, -1.2, h, w*1.25, w*1.1, w, w*.9, rock, turn=(i*37) % 50-25, bevel=.12, hard=False)
        solid(x, y, h/2-.6, w, w*.9, h+1.2, (i*37) % 50-25)
    for i in range(5):
        bush(-5.8+i*1.7, 4.6-.4*(i % 2), -.05, .45, ('heather', 'grass')[i % 2], i)


@piece('Corner of the battered wall, 6 x 6 m, cut across; walls run to -X and -Y from it')
def bastion_corner():
    # The outline of the wall's middle line: from (-6, 0) to (-2.5, 0), across to (0, -2.5), to (0, -6).
    runs = (((-6, 0), (-2.6, 0)), ((-2.6, 0), (0, -2.6)), ((0, -2.6), (0, -6)))
    for a, b in runs:
        v = Vector((*b, 0))-Vector((*a, 0))
        o = Vector((-v.y, v.x, 0)).normalized()
        m = (Vector((*a, 0))+Vector((*b, 0)))/2
        t = math.degrees(math.atan2(o.x, o.y))
        long = v.length+(1.3 if a[0] == -2.6 else .5)
        px, py = m.x, m.y
        qx, qy = off(px, py, t, 0, .1)
        dx = -.35
        tier(qx, qy, -1.5, 4.5, long, 2.6, long, 1.1, stone, dy=dx, turn=t, hard=False)
        solid(*off(px, py, t, 0, .1), 1, long, 2.2, 5, t)
        solid(*off(px, py, t, 0, -.15), 4, long, 1.2, 1, t)
        tier(*off(px, py, t, 0, -.25), 4.5, 4.85, long, 1.5, long, 1.2, ivory, turn=t, hard=False)
    pts = [(-6, -.6), (-6, -2.7), (-3.4, -2.7), (-2.7, -3.4), (-2.7, -6), (-.6, -6), (-.6, -2.6), (-2.6, -.6)]
    prism(pts, 3.14, 3.3, steel, top=grate)
    for x, y, w, d in ((-4.3, -1.65, 3.4, 2.1), (-1.65, -4.3, 2.1, 3.4), (-1.9, -1.9, 2.4, 2.4)):
        solid(x, y, 3.22, w, d, .16)
    solid(-2.35, -2.35, 3.22, 2.6, 1.9, .16, 45)
    rail([(-2.65, -5.9), (-2.65, -3.4), (-3.4, -2.65), (-5.9, -2.65)], 3.3, ochre)
    fk.shape([(*off(-1.3, -1.3, 45, a, y), z) for a in (-1, 1) for y, z in ((.3, -1.5), (3.2, -1.5), (2., 2.2), (.9, 5.4), (.0, 5.4))],
             [(0, 1, 2, 3, 4), (5, 6, 7, 8, 9), (0, 1, 6, 5), (1, 2, 7, 6), (2, 3, 8, 7), (3, 4, 9, 8), (4, 0, 5, 9)], stone, .06)
    solid(*off(-1.3, -1.3, 45, 0, 1.6), .4, 2, 2, 3.8, 45)
    block(-2.8, -2.8, -1, 3.14, .24, .24, steel)


@piece('Gate of a post, 20 m: two leaning towers with paired lamps, 14 m clear between them, the leaves run back behind the wall')
def bastion_gate():
    for s in sides:
        tier(s*8.5, .3, -1.5, 5.8, 3.4, 4.4, 2.6, 2.4, stone, dx=s*.3, dy=-.2, bevel=.12)
        box(s*8.75, .1, 5.95, 3, 2.8, .4, ivory, bevel=.08, hard=True)
        lamps(s*8.75, .1, 6.15, 0, .9, .75)
        box(s*6.85, 0, 2.2, .2, 1.6, 3.6, blue, roll=-3*s, bevel=.03)
        banner(s*8.6, 2.0, 5., 0, 1.3, 3.2)
        block(s*7.1, 2.9, -.5, 1.1, .4, .4, ochre)
        block(s*7.1, -2.4, -.5, 1.1, .4, .4, ochre)
        # The leaf, run back behind the wall.
        box(s*11.2, -3., 1.9, 4.6, .3, 3.6, shut, hard=True)
        with fine():
            for k in range(4):
                box(s*(9.4+k*1.2), -2.82, 1.9, .16, .1, 3.6, steel)
            box(s*11.2, -3, 3.76, 4.8, .4, .14, ochre)
    with fine():
        box(0, -3, .015, 17.6, .24, .05, steel)
        for k in range(8):
            box(-6.1+k*1.75, 1.4, .02, .9, .5, .03, ochre if k % 2 else dark)
    point('post.1', 6.0, -1.2)
    point('post.2', -6.0, -1.2)


@piece('Operations of Buoy: a stone hall, over it the watch room in raking glass, three ways up to it, the radio mast on its roof, 26 m')
def keep():
    G, F, T = 4.4, 4.8, 8.6
    plinth(-15, -8.5, 15, 6)
    # Below: the hall and its two shoulders, one storey, their roofs the terrace of the watch room.
    hall(0, -1.25, 22, 14.5, 0, G, stone, lining,
         n=[door(0, 3, 3.2)], s=[door(8.4, leaf=blue), window(-2, 3, 1.8, .7), window(5.6, 2.4, 1.8, .7)],
         e=[door(-3.4, leaf=blue)], w_=[door(-3.4, leaf=blue)])
    for s in sides:
        n = [door(0, 1.8, leaf=blue)] if s > 0 else [window(0, 1.8, 1.6, .8)]
        hall(s*13.1, -2.75, 4.2, 11.5, 0, F-.3, stone, lining, n=n,
             s=[window(0, 1.6, 1.8, .7)] if s > 0 else [door(0, leaf=blue)], skip='w' if s > 0 else 'e')
        slab(min(s*11.9, s*15.2), -8.5, max(s*11.9, s*15.2), 3, F, deck, .3, lining, stone)
        rim([(11.2, -8.5), (15.2, -8.5), (15.2, 3), (11.2, 3)] if s > 0 else [(-15.2, -8.5), (-11.2, -8.5), (-11.2, 3), (-15.2, 3)], F, .9, .4, stone, gaps=(3, 2) if s > 0 else (1, 2))
        for y in (-8, -2.6, 2.4):
            pier(s*15.2, y, -1.5, F-.5, 90*s, 1.2, 1.4)
        pier(s*10.4, 6, -1.5, F-.4, 0, 1.4, 1.5)
        pier(s*3.6, 6, -1.5, F-.4, 0, 1.2, 1.4)
        for x in (4.4, 14.4):
            pier(s*x, -8.5, -1.5, F-.4, 180, 1.2, 1.3)
        # The flight from the yard to the shoulder's roof; the watch room opens on to it.
        stairs(s*13.6, 3.1+F/math.tan(math.radians(fk.SLOPE)), 0, F, 180, steel, hand=ochre, step=grate)
    lintel(0, 6, 3.4, 5.2, 0, .8, 1.6)
    letters('OPERATIONS', 0, 7.62, 3.6, .55, 0, white)
    # Above: an octagon, three metres past the wall below.
    O = [(-12, -7.6), (12, -7.6), (12, 4.6), (7.4, 9), (-7.4, 9), (-12, 4.6)]
    roof_with_hole(O, (-9.3, -3.44, -7.5, 1.7), F-.4, F, indoor, steel)
    # Behind the watch room the hall below goes on for a metre: its roof, a narrow walk from shoulder to shoulder.
    slab(-11.9, -8.47, 11.9, -7.55, F, deck, .4, lining, stone)
    block(0, -8.3, F, F+.9, 22.4, .4, stone)
    rail([(-7.4, -3.3), (-7.4, 1.75), (-9.4, 1.75)], F, ochre)
    rail([(-9.4, -3.3), (-9.4, 1.75)], F, ochre)
    shape_between([(-9.4, 5.9), (9.4, 5.9), (6.8, 7.8), (-6.8, 7.8)], [(-10.6, 5.9), (10.6, 5.9), (7.4, 9), (-7.4, 9)], F-1.3, F-.4, stone)
    Z0, Z1 = F+1, F+3.1
    for a, b in ((O[2], O[3]), (O[3], O[4]), (O[4], O[5])):
        fk.wall(a, b, F, 1, ivory, lining, t=.35)
        raked(a, b, Z0, Z1, .7, 1.6)
    for s in sides:
        a, b = ((12, -7.6), (12, 4.6)) if s > 0 else ((-12, 4.6), (-12, -7.6))
        fk.wall(a, b, F, 3.4, ivory, lining, openings=[door(-2.4*s, 1.6), window(3.4*s, 2.6, 1.1, 1.3, pane=clear, bars=1)], t=.35)
    fk.wall((-12, -7.6), (12, -7.6), F, 3.4, ivory, lining, openings=[window(-6, 3, 1.3, 1.1, pane=clear, bars=1), window(5, 3, 1.3, 1.1, pane=clear, bars=1)], t=.35)
    R = [(-12.4, -8), (12.4, -8), (12.4, 4.9), (7.8, 9.9), (-7.8, 9.9), (-12.4, 4.9)]
    # The roof with its hatch: strips of slab round it.
    hx0, hx1, hy0, hy1 = 6.2, 8.2, -3.2, .77
    roof_with_hole(R, (hx0, hy0, hx1, hy1), T-.35, T, deck, lining)
    rim(R, T, 1.05, .55, ivory)
    rim([(p[0]*1.0, p[1]*1.0) for p in O], T-.5, .3, .62, blue)
    stairs(7.2, -4.9, F, T, 0, steel, hand=ochre, step=grate)
    parapet(6, -3.4, 8.4, 1., T, stone, 1, .2, gaps=[('n', 6.4, 8)])
    # A cabin on the roof under the mast.
    tier(-1, -2.4, T, T+2.5, 8, 5.6, 6.6, 4.4, ivory, bevel=.12)
    pane(-1, .28, T+1.3, 3.4, .9, 0, lit)
    fans(-8.2, 1, T, 3.2, 3.2, 2, 2)
    vent(3.4, 5, T, 3, 1.8, 1.2)
    vent(-3.4, 6, T, 2.2, 1.8, 1.4)
    M0, M1 = T+2.4, 25
    def leg(a, b, z):
        r = 1.5-.75*(z-M0)/(M1-M0)
        return Vector((-1+a*r, -2.4+b*r, z))
    ring = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for a, b in ring:
        bar(leg(a, b, M0), leg(a, b, M1), .13, steel, 5)
    n = 6
    for i in range(n+1):
        z, zz = M0+(M1-M0)*i/n, M0+(M1-M0)*min(n, i+1)/n
        for k in range(4):
            a, b = ring[k], ring[(k+1) % 4]
            bar(leg(*a, z), leg(*b, z), .07, steel, 4)
            if i < n:
                bar(leg(*(a if (i+k) % 2 else b), z), leg(*(b if (i+k) % 2 else a), zz), .06, steel, 4)
    solid(-1, -2.4, (M0+M1)/2, 2, 2, M1-M0)
    box(-1, -2.4, M1+.1, 2.6, 2.6, .16, grate)
    lamps(-1, -2.4, M1+.18, 0, .8, .7)
    for a, b, h in ((-1.1, -1.1, 4), (1.1, -1.1, 5.4), (1.1, 1.1, 3.4)):
        bar((-1+a, -2.4+b, M1), (-1+a, -2.4+b, M1+h), .05, steel, 5)
    for z, t, r in ((M0+8, 60, 1.7), (M0+4.6, 40, 1.05), (M0+10.4, 300, 1.)):
        dish(*off(-1, -2.4, t, 0, 1.25), z, r, t)
    # Inside, below: maps, arms, the flight.
    fk.wall((3.2, -8.1), (3.2, -1.6), .08, G-.1, lining, openings=[door(1.6, 1.6)], t=.25)
    fk.wall((3.2, -1.7), (10.8, -1.7), .08, G-.1, lining, openings=[door(2.4, 1.6), window(-1, 2.4, 1.2, 1, pane=clear)], t=.25)
    stairs(-8.4, 3.6, fk.FLOOR, F, 180, steel, hand=ochre, step=grate, rails='l')
    fc.table(-1.4, .4, .08, 3.4, 1.6)
    with fine():
        box(-1.4, .4, .88, 3, 1.3, .04, screen)
    rack(-3.6, -7.4, .08, 0, seed=4)
    lockers(-.2, -7.9, .08, 0, 5)
    case(4.6, 3.4, .08, 1.3, 1.6, 1.9, blue)
    case(4.6, 1.7, .08, 1.3, 1.2, 1.1, orange)
    case(-4.4, 3.8, .08, 1.5, 1.2, 1.2, ivory)
    desk(5.2, -7.3, .08, 180, 2.4)
    genset(7.4, -4, .08, 90, 2.6)
    rack(10.1, -6.2, .08, 270, 2.2, seed=1)
    cot(13.9, -6.8, .08, 0)
    cot(12.4, -6.8, .08, 0)
    lockers(14.6, -2.6, .08, 270, 3)
    rack(-14.4, -2.6, .08, 90, seed=6)
    case(-14.2, 1.6, .08, 1.2, 1.4, 1.1, orange)
    # The watch room.
    for x, y, t in ((-4.6, 7.4, 0), (0, 7.4, 0), (4.6, 7.4, 0), (9, 5.6, 47), (-9, 5.6, 313)):
        desk(x, y, F, t, 2.6)
    fc.table(.6, 2.6, F, 3.2, 1.6)
    with fine():
        box(.6, 2.6, F+.8, 2.8, 1.3, .04, screen)
    fk.wall((-5.4, -7.4), (-5.4, -2.6), F, 3.4, lining, openings=[door(.8, 1.6)], t=.25)
    lockers(-1.4, -7.1, F, 0, 6)
    case(3.2, -3.4, F, 1.4, 1.4, 2, steel)
    case(-3.6, -1.2, F, 1.2, 1.8, 1.1, blue)
    for x in (-3, 3):
        strips([(x, 5), (x, 0), (x, -5)], T-.4, 0, 2.6)
    strips([(0, 3), (0, -4), (7, 3), (-6, -5)], G-.02, 0, 2.6)
    point('door', 0, 5.8, .08)
    point('door.2', 8.4, -8.3, .08, 180)
    point('door.3', 13.1, 2.7, .08)
    point('door.4', -13.1, -8.3, .08, 180)
    point('capture', 0, .6, F)
    point('work.1', -4.6, 6.4, F)
    point('work.2', 0, 6.4, F)
    point('work.3', 4.6, 6.4, F)
    point('work.4', 5.2, -6.3, .08, 180)
    point('post.1', 2.8, 8.6)
    point('post.2', -13.6, -4, F, 270)
    point('spawn', 12.6, -4.4, .08)
    point('roof', 3, 7.6, T)


def shape_between(low, high, z0, z1, color):
    n = len(low)
    pts = [(*p, z0) for p in low]+[(*p, z1) for p in high]
    fk.shape(pts, [tuple(range(n)), tuple(range(n, 2*n))]+[(j, (j+1) % n, (j+1) % n+n, j+n) for j in range(n)], color)


def roof_with_hole(points, hole, z0, z1, top, under):
    """An outline symmetrical about x = 0, laid as a slab with a rectangular hole."""
    x0, y0, x1, y1 = hole
    def cut(pts, f):                                    # the part of an outline where f(p) >= 0
        out = []
        for a, b in zip(pts, pts[1:]+pts[:1]):
            fa, fb = f(a), f(b)
            if fa >= 0:
                out.append(a)
            if fa*fb < 0:
                t = fa/(fa-fb)
                out.append((a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t))
        return out
    parts = [cut(points, lambda p: y0-p[1]), cut(points, lambda p: p[1]-y1)]
    mid = cut(cut(points, lambda p: p[1]-y0), lambda p: y1-p[1])
    parts += [cut(mid, lambda p: x0-p[0]), cut(mid, lambda p: p[0]-x1)]
    for k, q in enumerate(parts):
        prism(q, z0, z1, under, top=top)
        face([(x, y, z0) for x, y in q], under, (0, 0, -1))
        ys = [p[1] for p in q]
        a, b = min(ys), max(ys)
        n = 1 if k > 1 else max(1, math.ceil((b-a)/1.))
        last = None
        for i in range(n):
            y = a+(b-a)*(i+.5)/n
            xs = [u[0]+(v[0]-u[0])*(y-u[1])/(v[1]-u[1]) for u, v in zip(q, q[1:]+q[:1]) if (u[1]-y)*(v[1]-y) < 0]
            row = (round(min(xs), 2), round(max(xs), 2))
            if last and last[0] == row:
                last[2] = a+(b-a)*(i+1)/n
            else:
                if last:
                    solid((last[0][0]+last[0][1])/2, (last[1]+last[2])/2, (z0+z1)/2, last[0][1]-last[0][0], last[2]-last[1], z1-z0)
                last = [row, a+(b-a)*i/n, a+(b-a)*(i+1)/n]
        solid((last[0][0]+last[0][1])/2, (last[1]+last[2])/2, (z0+z1)/2, last[0][1]-last[0][0], last[2]-last[1], z1-z0)


def dish(x, y, z, r, turn, color=ivory, lift=25):
    """A dish that looks towards turn, `lift` degrees up."""
    t, e = math.radians(turn), math.radians(lift)
    d = Vector((math.sin(t)*math.cos(e), math.cos(t)*math.cos(e), math.sin(e)))
    u = Vector((math.cos(t), -math.sin(t), 0))
    v = u.cross(d)
    c = Vector((x, y, z))
    n = 14
    rows = []
    for q, k in ((.12, 0), (.55, .12), (1, .36)):
        rows.append([c+d*(k*r)+(u*math.cos(math.tau*i/n)+v*math.sin(math.tau*i/n))*(q*r) for i in range(n)])
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            j = (i+1) % n
            m = (a[i]+a[j]+b[i]+b[j])/4-c
            q = m-d*m.dot(d)
            face([a[i], a[j], b[j], b[i]], color, d-q/r*.5)
            face([p-d*.05 for p in (a[i], a[j], b[j], b[i])], steel, -d+q/r*.5)
    face(rows[0], color, d)
    bar(c-d*.05, c-d*(.4*r)-Vector((0, 0, .2*r)), .1, steel, 5)
    with fine():
        for i in (0, 5, 10):
            bar(rows[2][i], c+d*(r*.95), .03, steel, 4)
        a = c+d*(r*.95)
        box(a.x, a.y, a.z, .18, .18, .18, dark)


@piece('Radome, 10 m high: a white globe of plates on a steel stand, its generators in the shade under it')
def radome():
    fk.footing(-5.4, -5.4, 5.4, 5.4, grit, deck, lip=.15)
    for a in sides:
        for b in sides:
            block(a*3.6, b*3.6, .08, 3.5, .34, .34, steel)
            block(a*3.6, b*3.6, .08, .7, .8, .8, ochre)
    with fine():
        for k in range(4):
            for s in sides:
                p, q = off(0, 0, 90*k, s*3.6, 3.6), off(0, 0, 90*k, -s*3.6, 3.6)
                bar((*p, .7), (*q, 3.3), .06, steel, 4) if k % 2 else None
    slab(-4.6, -4.6, 4.6, 4.6, 3.8, grate, .3, steel)
    rail([(-4.5, 4.5), (4.5, 4.5), (4.5, -4.5), (-1.6, -4.5)], 3.8, ochre)
    rail([(-3.4, -4.5), (-4.5, -4.5), (-4.5, 4.5)], 3.8, ochre)
    slab(-3.4, -5.6, -1.6, -4.5, 3.8, grate, .16, steel)
    stairs(-3.4+1.8+3.8/math.tan(math.radians(fk.SLOPE)), -5.05, 0, 3.8, 270, steel, w=1.4, hand=ochre, step=grate)
    lathe(0, 0, [(2.5, 3.8), (2.7, 4.2), (2.3, 4.6)], steel, 16, False)
    # The globe: a ball of 80 triangles, its seams drawn.
    import bmesh as bm_
    b = bm_.new()
    bm_.ops.create_icosphere(b, subdivisions=2, radius=3.3)
    c = Vector((0, 0, 7.0))
    for f in b.faces:
        if f.calc_center_median().z > -2.4:
            face([v.co+c for v in f.verts], ivory, f.normal)
    with fine():
        for e in b.edges:
            p, q = e.verts[0].co, e.verts[1].co
            if min(p.z, q.z) > -2.2:
                bar(p*1.004+c, q*1.004+c, .035, steel, 3)
    b.free()
    fk.disc_solid(0, 0, 3.1, 4.4, 9.6, 8)
    solid(0, 0, 9.9, 3, 3, .8)
    box(0, 0, 10.4, .3, .3, .4, amber)
    genset(-1.6, 1.2, .08, 0, 3)
    genset(-1.6, -1.4, .08, 0, 3)
    case(2.4, .4, .08, 1.2, 2, 1.1, blue)
    point('work.1', -1.6, -.1, .08, 180)
    point('roof', 3.7, 3.7, 3.8)


@piece('Barracks of a post, 21 x 15 m: bunks on one side, the mess on the other, a flight to the roof')
def barracks():
    H = 5.2
    plinth(-10.5, -7.5, 10.5, 7.5)
    hall(0, 0, 21, 15, 0, H, stone, lining,
         n=[door(4.6, 2.4, 3, leaf=blue), window(-5, 4, 1.7, .9, pane=clear, bars=3)], s=[door(-7.4, leaf=blue), window(-1, 3, 1.9, .7), window(5, 3, 1.9, .7)],
         e=[window(-3, 2.4, 1.8, .8), door(4.4, leaf=blue)], w_=[window(1, 2.4, 1.8, .8), window(-4, 2.4, 1.8, .8)])
    C = [(-10.5, -7.5), (10.5, -7.5), (10.5, 5.6), (8.6, 7.5), (-8.6, 7.5), (-10.5, 5.6)]
    slab(-10.5, -7.5, 10.5, 7.5, H+.3, deck, .3, lining, stone)
    cope(-10.5, -7.5, 10.5, 7.5, H+.3, gaps=[('w', -4.0, -2.1)])
    lintel(4.6, 7.5, 3.4, 4, 0, .8, 1.4)
    for x in (-9.8, -1.8, 1.8, 9.8):
        pier(x, 7.5, -1.5, H+.1, 0, 1.2, 1.5)
    for x in (-9.8, -4, 2, 9.8):
        pier(x, -7.5, -1.5, H+.1, 180, 1.2, 1.3)
    for s in sides:
        for y in (-6.8, 6.8):
            pier(s*10.5, y, -1.5, H+.1, 90*s, 1.2, 1.2)
    fk.wall((0, -7.1), (0, 7.1), .08, H-.1, lining, openings=[door(3.6, 1.8), door(-4.6, 1.6)], t=.25)
    # Bunks, two high, their ends to the walls.
    for i, y in enumerate((-5.9, -3.3, -.7, 1.9)):
        for z in (.08, 1.5):
            cot(-8.9, y+.2, z, 90, (canvas, flag)[i % 2])
        with fine():
            for a in sides:
                for b in sides:
                    box(-8.9+a*1.02, y+.2+b*.48, 1.1, .08, .08, 2, steel)
        solid(-8.9, y+.2, 1.1, 2.1, 1, 2.1)
    for y in (-5, -1.4):
        lockers(-3.4, y, .08, 90, 4)
    bench(-5.4, -3, .08, 90)
    case(-4, 3.6, .08, 1.2, 1.2, 1.1, orange)
    lockers(-6.4, 6.9, .08, 180, 5)
    for y in (-3.2, .2):
        fc.table(5.4, y, .08, 3.6, 1)
    desk(9.4, 1.4, .08, 90, 2.4)
    case(9.6, -5.6, .08, 1.1, 2.4, 2, ivory)
    box(4.8, -6.8, .55, 5, .7, .95, steel, hard=True)
    with fine():
        for k in range(4):
            box(3.2+k, -6.8, 1.2, .3, .3, .35, (orange, ochre, ivory, teal)[k])
    case(1, .6, .08, 1.2, 1.8, 1.9, blue)
    strips([(-6.4, 3), (-6.4, -3), (5, 4), (5, -1.4)], H-.05)
    hx, hy = stairs(-11.4, 4.9, 0, H+.3, 180, steel, hand=ochre, rails='r', step=grate)
    slab(-12.2, hy-1.6, -10.4, hy, H+.3, grate, .16, steel)
    rail([(-12.15, hy), (-12.15, hy-1.55), (-10.9, hy-1.55)], H+.3, ochre)
    block(-12, hy-1.3, -1.5, H+.1, .18, .18, steel)
    vent(-5, 3, H+.3, 3, 2, 1.3)
    vent(4, -3, H+.3, 3, 2, 1.1)
    case(5, 4, H+.3, 2.6, .8, 1.1, steel)
    box(0, 7.95, H-.05, 20, .1, .34, blue)
    point('door', 4.6, 7.3, .08)
    point('door.2', -7.4, -7.3, .08, 180)
    point('door.3', 10.3, 4.4, .08, 90)
    point('work.1', 4.8, -5.7, .08, 180)
    point('spawn', -6, -4.6, .08)
    point('roof', 0, 0, H+.3)


@piece('Stores of a post, 15 x 10 m: a bunker under earth, one truck bay, a flight on to its back')
def bunker():
    H = 5.2
    plinth(-7.5, -5, 7.5, 5)
    hall(0, 0, 15, 10, 0, H, stone, lining, n=[bay(-3.2, 5.2, 4.7, shutter=shut), door(4.6, leaf=blue)], e=[door(-2.6, leaf=blue)])
    slab(-7.5, -5, 7.5, 5, H+.4, soil, .4, lining, stone)
    rim([(-7.5, -5), (7.5, -5), (7.5, 5), (-7.5, 5)], H+.4, .8, .5, stone, gaps=(0,))
    gate_front(-3.2, 5, 0, 5.2, 4.7)
    lintel(4.6, 5, 3, 2.8, 0, .6, 1)
    # Earth against its back and its -X side; the back is a slope one walks up.
    long = (H+.4)/math.tan(math.radians(33))
    ramp(0, -5-long, 0, H+.4, 0, 8, long, turf, side=soil)
    for s in sides:
        fk.shape([(s*4, -5-long, -.3), (s*7.4, -5-long*.75, -.3), (s*8.6, -5, -.3), (s*4, -5, -.3), (s*4, -5, H+.35), (s*6.6, -5, H-.1)],
                 [(0, 1, 5, 4), (1, 2, 5), (0, 1, 2, 3), (3, 2, 5, 4), (0, 3, 4)], turf)
        for i in range(3):
            solid(s*5.4, -6-i*2, (H-1.3-1.5*i)/2, 2.8, 2, H-1.3-1.5*i)
    fk.shape([(-7.5, -5, -.3), (-7.5, 4.2, -.3), (-10.8, 3.4, -.3), (-10.8, -5, -.3), (-7.5, -5, H-.4), (-7.5, 4.2, H-1.4)],
             [(0, 1, 2, 3), (1, 2, 5), (2, 3, 4, 5), (0, 3, 4), (0, 1, 5, 4)], turf)
    solid(-8.3, -.6, 1.2, 1.6, 8.6, 3)
    for i in range(12):
        a = i*2.4
        r = math.sqrt((i+.5)/12)
        bush(6*r*math.cos(a), -.4+3.6*r*math.sin(a), H+.35, .5, ('grass', 'heather', 'small')[i % 3], i)
    for i in range(26):
        a = i*2.4
        r = math.sqrt((i+.5)/26)
        x, y = 7.4*r*math.cos(a), -5-long/2+long*.52*r*math.sin(a)
        if y < -5:
            bush(x, y, (H+.4)*(1+(y+5)/long)*(1 if abs(x) < 4 else .72)-.1, .6, ('grass', 'heather', 'grass')[i % 3], i)
    vent(5, 2, H+.4, 1.8, 1.6, 1.1)
    fk.wall((1.2, -2.2), (1.2, 4.6), .08, H-.1, lining, openings=[window(-1, 2, 1.3, 1, pane=clear)], t=.25)
    rack(5.8, -4.3, .08, 0, seed=1)
    rack(2.6, -4.3, .08, 0, seed=4)
    rack(-6.7, -1, .08, 90, seed=2)
    case(2.2, 1.6, .08, 1.2, 2.2, 2, ivory)
    case(4.6, .6, .08, 1.2, 1.1, 1.1, orange)
    pallet_spot(1, -1.4, -3.4)
    pallet_spot(2, -3.4, -3.4)
    pallet_spot(3, .6, -3.2)
    strips([(-3.2, 1), (4.6, 1)], H-.05)
    point('bay', -3.2, .9, .08)
    point('door', 4.6, 4.8, .08)
    point('door.2', 7.3, -2.6, .08, 90)
    point('work.1', 4.6, -2.4, .08)
    point('roof', 0, 0, H+.4)


@piece('Shelter along the wall, 14 m: canvas on steel posts over benches and stretchers, a stone back')
def shelter():
    fk.footing(-7, -4.4, 7, 4, grit, deck, deep=1, lip=.1)
    fk.wall((-7, -4.2), (7, -4.2), 0, 2.6, stone, lining, openings=[door(-2.4, 1.6, 2.5), door(4.6, 1.6, 2.5)], t=.4)
    for x in (-6.8, 0, 6.8):
        block(x, 3.7, .08, 3.9, .18, .18, steel)
        block(x, -4.1, .08, 3.5, .18, .18, steel)
        bar((x, 3.7, 3.85), (x, -4.1, 3.4), .07, steel, 5)
        with fine():
            bar((x, 3.7, 2.9), (x, 4.9, .1), .025, dark, 4)
    with mark('awning'):
        n, m = 6, 5
        for q in range(2):
            x0 = -6.8+q*6.8
            def at(i, j):
                u, v = i/n, j/m
                sag = 1.1*u*(1-u)*4*.32*(1-.4*v)
                return Vector((x0+6.8*u, 4.3-8.7*v, 3.98-.5*v-sag))
            for i in range(n):
                for j in range(m):
                    p = [at(i, j), at(i+1, j), at(i+1, j+1), at(i, j+1)]
                    for k in sides:
                        face([w+Vector((0, 0, k*.012)) for w in p], canvas, (0, 0, k))
            for i in range(n):
                p, r = at(i, 0), at(i+1, 0)
                for k in sides:
                    face([p+Vector((0, k*.012, 0)), r+Vector((0, k*.012, 0)), r+Vector((0, k*.012, -.4)), p+Vector((0, k*.012, -.4))], (flag, canvas)[q], (0, k, 0))
    solid(0, 0, 3.55, 13.6, 8.4, .12)
    desk(-4.6, 2, .08, 180, 2.6)
    fc.table(-1.4, .6, .08, 2.4, 1)
    cot(2.4, -2.6, .08, 0, med=True)
    cot(5., -2.6, .08, 0, med=True)
    med(3.4, 1.8, .08)
    case(4.9, 1.8, .08, 1.4, 1.2, 1.2, ivory)
    case(-6, -2.8, .08, 1.3, 1.6, 1.3, blue)
    reel(-3.4, -2.6, .08, .75)
    strips([(-3.4, 0), (3.4, 0)], 3.45, 90, 2.4)
    point('work.1', -4.6, 3, .08, 180)
    point('work.2', 3.7, -1.2, .08, 180)


def reel(x, y, z, r=.8, turn=0, color=ochre):
    """A drum of cable on its stand."""
    for s in sides:
        a = Vector((*off(x, y, turn, s*.5, 0), z+r+.1))
        b = Vector((*off(x, y, turn, s*.58, 0), z+r+.1))
        fk.sk.tube([a, b], r, color, 16)
    a, b = Vector((*off(x, y, turn, -.5, 0), z+r+.1)), Vector((*off(x, y, turn, .5, 0), z+r+.1))
    fk.sk.tube([a, b], r*.72, dark, 14, smooth=True)
    box(x, y, z+.08, 1.3, 1.2, .16, steel, turn)
    solid(x, y, z+r, 1.2, 1.7*r, 2*r, turn)


@piece('Covered way, 8 m, one walks along it (X): stone cheeks, a roof of grating and earth')
def coverway():
    for s in sides:
        tier(0, s*1.7, -.6, 2.5, 8, .9, 8, .6, stone)
        with fine():
            box(0, s*1.36, 2.2, 5, .06, .12, warm)
    slab(-4, -2.1, 4, 2.1, 2.85, deck, .3, lining, stone)
    for x in (-2.6, 0, 2.6):
        box(x, 0, 2.45, .24, 2.8, .2, steel)
    box(0, 0, 2.9, 7.6, 3.6, .14, soil)
    for i in range(14):
        bush(-3.5+i*.54, -1.2+1.2*(i % 3), 2.9, .5, ('grass', 'heather')[i % 2], i)
    solid(0, 0, 2.95, 1, 1, .1)


@piece('Great pennant on a mast, 14 m')
def flag_great():
    tier(0, 0, -1, 1, 2, 2, 1.5, 1.5, stone, bevel=.08)
    lathe(0, 0, [(.16, .9), (.1, 14), (0, 14)], steel, 8)
    solid(0, 0, 7, .32, .32, 13)
    box(0, 0, 14.05, .3, .3, .2, amber)
    with mark('banner'):
        n = 8
        def at(u, v):
            return (.12+5.4*u, .34*math.sin(u*7+v)*u, 13.6-3*v*(1-.35*u)-u*u*1.2+.1*math.sin(u*9))
        for i in range(n):
            for k in sides:
                a, b = i/n, (i+1)/n
                face([(x, y+k*.012, z) for x, y, z in (at(a, 0), at(b, 0), at(b, 1 if i < n-2 else .86 if i == n-2 else .7), at(a, 1 if i < n-1 else .86))], flag, (0, k, 0))
        for k in sides:
            x, y, z = at(.25, .5)
            arch(x, y+k*.05, z, .75, 90-90*k)


@piece('Drum of cable on a stand, and a box of tools')
def cable():
    reel(0, 0, 0, .85)
    case(1.4, .2, 0, .8, 1.1, .8, blue)


@piece('Blocks against vehicles: three leaning stones in a row, 6 m')
def teeth():
    for x, t in ((-2.2, 8), (0, -12), (2.2, 20)):
        tier(x, .3*math.sin(t), -.6, 1.15, 1.3, 1.3, .6, .6, stone, turn=t, bevel=.06)


@piece('Supply cases under straps on two pallets, 3 x 1.6 m')
def supplies():
    for x, c in ((-.8, ivory), (.8, ivory)):
        box(x, 0, .08, 1.4, 1.5, .16, wood)
        for y in (-.36, .36):
            case(x, y, .16, 1.3, .7, .85, c, hard=False)
        box(x, 0, 1.36, 1.3, 1.4, .68, c, bevel=.05)
        with fine():
            for k in sides:
                box(x+k*.36, 0, .95, .1, 1.5, 1.56, ochre)
        solid(x, 0, .85, 1.4, 1.5, 1.7)


# ==== C2 Sailbank: violet fibre, from the field to the drying loft ==============================================

warp = paint('Violet warp', '8a4fbe', tex='cloth')
yarn = paint('Undyed yarn', 'd9c9a0', tex='cloth')
coral = paint('Coral canvas', 'd98a63', tex='cloth')
dye = paint('Violet dye', '5a2a8c', .12, .1)
pole = paint('Pole wood', '7d6248', .85, tex='plaster', span=2)
stone_dry = paint('Dry stone', '94897a', tex='rock', span=3)


def sheet(path, x0, x1, color=warp, sides_=True):
    """Cloth that runs through (y, z) points, from x0 to x1."""
    for (y0, z0), (y1, z1) in zip(path, path[1:]):
        v = Vector((0, z0-z1, y1-y0)).normalized()
        for k in sides if sides_ else (1,):
            o = v*.012*k
            face([Vector(p)+o for p in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z1), (x0, y1, z1))], color, v*k)


def bale(x, y, z, w=1.9, d=1.2, h=1.05, turn=0, color=warp, hard=True):
    box(x, y, z+h/2, w, d, h, color, turn, bevel=.12)
    with fine():
        for k in (-.3, .3):
            px, py = off(x, y, turn, k*w, 0)
            box(px, py, z+h/2, .09, d+.05, h+.05, ochre, turn)
    if hard:
        solid(x, y, z+h/2, w, d, h, turn)


def awning(x, y, z, w, d, turn=0, color=yarn, drop=.9, legs=True):
    """A cloth from a wall at height z, out by d towards turn, on two posts."""
    def at(a, b, c):
        return Vector((*off(x, y, turn, a, b), c))
    n = 4
    t = math.radians(turn)
    front = Vector((math.sin(t), math.cos(t), 0))
    with mark('awning'):
        for i in range(n):
            u, v = i/n, (i+1)/n
            p = [at(-w/2, d*u, z-drop*u-.12*math.sin(math.pi*u)), at(w/2, d*u, z-drop*u-.12*math.sin(math.pi*u)),
                 at(w/2, d*v, z-drop*v-.12*math.sin(math.pi*v)), at(-w/2, d*v, z-drop*v-.12*math.sin(math.pi*v))]
            for k in sides:
                face([q+Vector((0, 0, .012*k)) for q in p], color, (0, 0, k))
        for i in range(6):
            a, b = -w/2+w*i/6, -w/2+w*(i+1)/6
            for k in sides:
                face([q+front*.012*k for q in (at(a, d, z-drop), at(b, d, z-drop), at((a+b)/2, d, z-drop-.42))], color, front*k)
    if legs:
        for k in sides:
            px, py = off(x, y, turn, k*(w/2-.08), d-.06)
            bar((px, py, 0), (px, py, z-drop), .06, pole, 5)
            solid(px, py, (z-drop)/2, .14, .14, z-drop)


def hanks(x, y, z, w, turn=0, n=8, seed=0, long=1.6, colors=None):
    """Yarn hung to dry from a rail at z."""
    a, b = off(x, y, turn, -w/2, 0), off(x, y, turn, w/2, 0)
    bar((*a, z), (*b, z), .05, pole, 5)
    colors = colors or (warp, yarn, warp, violet, coral, warp, yarn)
    for i in range(n):
        px, py = off(x, y, turn, -w/2+w*(i+.5)/n, 0)
        k = (i*3+seed) % 7
        q = long*(.8+.06*k)
        box(px, py, z-q/2+.04, w/n*.74, .16, q, colors[k % len(colors)], turn)


@piece('Loom hall of Sailbank, 50 x 40 m, 19 m to the dome: the great loom in its open mouth, a dye works beside it, galleries, a way over the roof')
def loom():
    G, L, T = 5., 9.3, 13.4
    plinth(-25, -20, 25, 20)
    # The high hall: X -5..25, its mouth 21 m wide to the court.
    fk.wall((25, 20), (21.5, 20), 0, T-.3, stone, lining)
    fk.wall((1.5, 20), (-5, 20), 0, T-.3, stone, lining, openings=[door(1.4, 1.8, leaf=blue)])
    fk.wall((21.5, 20), (1.5, 20), 10.2, T-10.5, ivory, lining)
    fk.wall((-5, -20), (25, -20), 0, T-.3, stone, lining, openings=[door(4, 1.8, leaf=blue), window(-7, 4, 6.6, 2, pane=clear, bars=3), window(0, 4, 6.6, 2, pane=clear, bars=3), window(8, 4, 6.6, 2, pane=clear, bars=3)])
    fk.wall((25, -20), (25, 20), 0, T-.3, stone, lining, openings=[door(-9, 1.8, leaf=blue), window(-14, 4, 6.6, 2, pane=clear, bars=3), window(3, 4, 6.6, 2, pane=clear, bars=3)])
    # The dye works: X -25..-5, lower.
    hall(-15, 0, 20, 40, 0, L-.3, stone, lining, n=[bay(-1.6, shutter=shut)], s=[door(-6, leaf=blue), window(3, 3, 1.4, 6)],
         w_=[door(-14, leaf=blue), window(-4, 4, 1.4, 5.6, pane=clear, bars=3), window(4, 4, 1.4, 5.6, pane=clear, bars=3)], skip='e')
    fk.wall((-5, -19.6), (-5, 19.6), 0, G-.3, lining, openings=[door(11.6, 3, 3.2), door(-10.4, 1.8)], t=.4)
    fk.wall((-5, -19.6), (-5, 19.6), G, L-G, lining, openings=[door(-16, 1.6), window(2, 6, 1.2, 1.4, pane=clear, bars=3)], t=.4)
    fk.wall((-5, -20), (-5, 20), L, T-.3-L, ivory, lining, openings=[door(-2, 1.6)], t=.4)
    slab(-25, -20, -5.2, 20, L, deck, .3, lining, stone)
    cope(-25, -20, -5, 20, L, h=1.15, over=.7, gaps=[('e', -20, 20), ('w', -3.4, -1.5)])
    slab(-5, -20, 25, 20, T, deck, .35, lining, stone)
    cope(-5, -20, 25, 20, T, h=1.3, over=.8)
    # The mouth: a deep cobalt frame, cut across at its shoulders.
    for s in sides:
        x = 11.5+s*10
        block(x+s*.7, 20.7, -1.5, 8., 1.8, 2.6, stone, bevel=.1)
        box(x-s*.28, 20.6, 3.9, .3, 2.2, 7.8, blue, bevel=.05)
        fk.shape([(11.5+s*a, y, z) for y in (19.8, 22) for a, z in ((10.4, 7.6), (9.6, 7.6), (7., 10.2), (7., 11.), (10.4, 11.))],
                 [(0, 1, 2, 3, 4), (5, 6, 7, 8, 9), (0, 1, 6, 5), (1, 2, 7, 6), (2, 3, 8, 7), (3, 4, 9, 8), (4, 0, 5, 9)], blue, .05)
        solid(11.5+s*9.4, 20.8, 9.5, 2.2, 2.2, 3)
        banner(x+s*.7, 22., 7.4, 0, 1.4, 4.4)
    box(11.5, 20.9, 10.75, 14.4, 2.2, 1.1, blue, bevel=.08, hard=True)
    letters('SAILBANK', 11.5, 22.02, 10.4, .85, 0, white)
    for x in (6.5, 11.5, 16.5):
        light(x, 20.6, 10.2, 0, 3)
    # The great loom: two frames, five drums, the warp that comes down them to the court.
    X0, X1 = 6.9, 16.1
    drums = ((3.4, 9.2, .55), (6.6, 7.4, .75), (9.4, 5., .75), (12., 6.2, .5), (13.4, 2.9, .8), (16.6, 1.2, .5))
    for s, x in ((-1, X0-.7), (1, X1+.7)):
        for y, z0, z1 in ((3.4, .08, 9.9), (9.4, .08, 7.6), (14., .08, 6.8)):
            block(x, y, z0, z1, .7, .9, ochre if y > 9 else steel, bevel=.05)
        bar((x, 3.4, 9.7), (x, 14., 6.6), .24, steel, 6)
        bar((x, 3.4, 1.2), (x, 9.4, 6.4), .14, steel, 5)
        bar((x, 9.4, 1.2), (x, 14., 5.4), .14, steel, 5)
        box(x, 8.6, .5, 1.1, 12, .84, steel, bevel=.05, hard=True)
        for y, z, r in drums:
            fk.sk.tube([(x-.45, y, z), (x+.45, y, z)], r*.72, dark, 14)
            with fine():
                fk.sk.tube([(x+s*.45, y, z), (x+s*.56, y, z)], r*.4, ochre, 10)
        box(x+s*.7, 12.6, 1.5, .7, 1.1, 2.6, blue, bevel=.05, hard=True)
        with fine():
            box(x+s*.7, 13.18, 2.1, .5, .04, .5, screen)
    for y, z, r in drums:
        with fk.moving('turn', 'x', (X0+X1)/2, y, z, 14/r, work=True):          # it stands still without fibre
            fk.sk.tube([(X0-.4, y, z), (X1+.4, y, z)], r, warp if r > .52 else steel, 16, smooth=True)
            with fine():
                for s, x in ((-1, X0-1.27), (1, X1+1.27)):
                    for a in (0, 60, 120):
                        box(x, y, z, .05, r*1.5, .12, ochre, 0, a)
        solid((X0+X1)/2, y, z, X1-X0, 1.6*r, 1.6*r)
    def tangent(i, j, a, b):
        (y0, z0, r0), (y1, z1, r1) = drums[i], drums[j]
        v = Vector((y1-y0, z1-z0)).normalized()
        n = Vector((-v.y, v.x))
        return [(y0+n.x*r0*a, z0+n.y*r0*a), (y1+n.x*r1*b, z1+n.y*r1*b)]
    for i, j, a, b in ((0, 1, 1, 1), (1, 2, 1, -1), (2, 3, -1, 1), (3, 4, 1, 1), (4, 5, 1, -1)):
        sheet(tangent(i, j, a*1.02, b*1.02), X0+.3, X1-.3)
    with fine():
        for i in range(9):
            x = X0+.9+i*(X1-X0-1.8)/8
            for i_, j_, a, b in ((0, 1, 1, 1), (1, 2, 1, -1), (4, 5, 1, -1)):
                (y0, z0), (y1, z1) = tangent(i_, j_, a*1.06, b*1.06)
                bar((x, y0, z0), (x, y1, z1), .025, violet if i % 2 else yarn, 3)
    box(11.5, 17.6, .5, 8.4, 2.2, .8, wood, hard=True)
    sheet([(17.1, 1.2), (17.7, .94), (18.6, .94), (18.72, .3)], X0+.6, X1-.6)
    # Beside the loom one walks: a deck over the back of it, and the galleries round the hall.
    slab(-4.8, -19.6, 24.6, -14.6, G, grate, .2, steel)
    slab(-4.8, -14.6, -2.4, 14, G, grate, .2, steel)
    slab(-2.4, -2.6, 18, -.4, G, grate, .2, steel)
    rail([(24.5, -14.6), (18.4, -14.6)], G, ochre)
    rail([(16.4, -14.6), (-2.3, -14.6), (-2.3, -2.7), (17.9, -2.7)], G, ochre)
    rail([(17.9, -.3), (-2.3, -.3), (-2.3, 6.8)], G, ochre)
    rail([(-2.3, 8.7), (-2.3, 13.9), (-4.7, 13.9)], G, ochre)
    stairs(17.4, -7.2, fk.FLOOR, G, 180, steel, hand=ochre, step=grate)
    hx, hy = stairs(18.95, 5.7, fk.FLOOR, G, 180, steel, hand=ochre, step=grate)
    slab(17.9, -2.6, 19.8, hy, G, grate, .2, steel)
    rail([(19.75, hy), (19.75, -2.55), (18., -2.55)], G, ochre)
    for x, y in ((-2.5, -14.2), (6, -14.8), (15.6, -14.8), (24, -14.8), (-2.6, -2.4), (6, -2.4), (17.8, -2.4), (-2.6, 5.6), (-2.6, 13.6)):
        block(x, y, .08, G-.2, .26, .26, steel)
    # The high catwalk from the low roof's door, and its flight down to the gallery.
    slab(-4.8, -4.4, -2.6, .6, L, grate, .2, steel)
    rail([(-2.7, -4.3), (-2.7, .5), (-4.7, .5)], L, ochre)
    k = (L-G)/math.tan(math.radians(fk.SLOPE))
    stairs(-3.7, -4.2-k, G, L, 0, steel, hand=ochre, rails='r', step=grate)
    girder((-4.4, 1.6), (24.6, 1.6), 12.3)
    # Small looms and stores behind.
    for i, x in enumerate((1.4, 6.8, 21.6)):
        small_loom(x, -8.4 if i < 2 else -11, .08, i)
    rack(8.6, -19, .08, 0, seed=1)
    rack(18.6, -19, .08, 0, seed=2)
    rack(1.4, -19, .08, 0, seed=5)
    for x, y in ((21.6, -3.), (23.4, -3.), (21.6, -.6)):
        bale(x, y, .08, turn=90)
    bale(22.5, -2.8, 1.13, turn=90)
    bale(11.6, -17.6, .08)
    desk(1.6, 13.4, .08, 180, 2.4)
    case(-1.2, 1.4, .08, 1.3, 1.6, 1.9, blue)
    case(2.6, -3.8, .08, 1.4, 1.2, 1.2, ivory)
    case(12., -11.2, .08, 1.6, 1.2, 1.1, ochre)
    desk(4, -16.6, G, 180, 2.6)
    desk(8, -16.6, G, 180, 2.6)
    lockers(12.6, -19.2, G, 0, 5)
    case(21, -16, G, 1.6, 1.4, 1.2, blue)
    bale(-3.6, 10.6, G, 1.2, 1.7)
    # Dye works: four vats, their pipes, the loft at the back.
    for i, (x, y) in enumerate(((-21.4, -3.4), (-21.4, 2.2), (-21.4, 7.8), (-15.6, -3.4))):
        lathe(x, y, [(2.1, .08), (2.1, 1.9), (2.2, 1.9), (2.2, 2.05), (1.95, 2.05), (1.95, 1.7)], (ivory, steel, ivory, steel)[i], 18, hard=False)
        fk.disc_solid(x, y, 2.1, .08, 2.05, 8)
        face([(x+1.95*math.cos(math.tau*k/18), y+1.95*math.sin(math.tau*k/18), 1.76) for k in range(18)], (dye, dye, dye, sea)[i], (0, 0, 1))
        pipe([(x, y+(.2 if i == 3 else 0), 4.6), (x, y+(.2 if i == 3 else 0), 2.5)], .14, rust, 8)
    pipe([(-21.4, 9.6, 4.7), (-21.4, -7.6, 4.7)], .2, rust, 8)
    pipe([(-21.4, -3.4, 4.7), (-12, -3.4, 4.7), (-12, -3.4, 8.9)], .2, rust, 8)
    slab(-24.6, -19.6, -5.2, -8.4, G, grate, .2, steel)
    rail([(-9.6, -8.4), (-24.5, -8.4)], G, ochre)
    rail([(-5.3, -8.4), (-7.6, -8.4)], G, ochre)
    stairs(-8.6, -8.3+(G-.08)/math.tan(math.radians(fk.SLOPE)), fk.FLOOR, G, 180, steel, hand=ochre, step=grate)
    for x in (-22, -14, -6):
        block(x, -8.7, .08, G-.2, .26, .26, steel)
    for i in range(5):
        hanks(-22+i*3.1, -13.4, G+3.2, 7, 90, 8, i, 2.1)
        solid(-22+i*3.1, -13.4, G+2.3, .24, 6.6, 1.9)
    rack(-16, -19, .08, 0, seed=3)
    rack(-11, -19, .08, 0, seed=6)
    fc.table(-16, -13.4, .08, 4, 1.4)
    case(-19.6, -10, .08, 1.3, 1.2, 1.9, blue)
    for i in range(4):
        pallet_spot(i+1, -9.6+0*i, 1.4+2.1*i)
    bale(-23.4, 14.4, .08, turn=90)
    bale(-23.4, 16.6, .08, turn=90)
    bale(-23.4, 15.4, 1.13, turn=90)
    genset(-23.2, 11.8, .08, 90, 2.4)
    # The dome: soft water for the vats, on the low roof.
    lathe(-17.4, 9., [(4.6, L), (4.6, L+.5), (4.2, L+.5)], stone, 22, False)
    prof = [(3.5, L+.5), (4.4, L+2.2), (4.7, L+4), (4.4, L+5.8), (3.4, L+7.3), (1.9, L+8.2), (0, L+8.5)]
    lathe(-17.4, 9., prof, ivory, 22)
    fk.disc_solid(-17.4, 9., 4.5, L, L+6, 12)
    fk.disc_solid(-17.4, 9., 3, L+6, L+8, 8)
    with fine():
        for i in range(11):
            t = math.tau*i/11
            pts = [(-17.4+(r+.04)*math.cos(t), 9+(r+.04)*math.sin(t), z) for r, z in prof]
            for a, b in zip(pts, pts[1:]):
                bar(a, b, .05, steel, 3)
    lathe(-17.4, 9., [(4.78, L+3.4), (4.78, L+4.1)], blue, 22, False)
    city_hoop(-17.4, 9., L+6.6, 4.4, .06, ochre, 22)
    city_hoop(-17.4, 9., L+7.3, 4.4, .05, ochre, 22)
    mast(-17.4, 9., L+8.4, 4, False)
    for x in (-12, -7.6):                              # two small ones behind the hall
        lathe(x, -23, [(2.1, -.6), (2.1, 3), (1.9, 4.2), (1.2, 5), (0, 5.3)], ivory, 16, hard=True)
        with fine():
            lathe(x, -23, [(2.16, 2), (2.16, 2.5)], blue, 16, False)
        pipe([(x, -21, 1.4), (x, -20, 1.4)], .2, rust)
    # Up the outside of the dye works to its roof.
    k = L/math.tan(math.radians(fk.SLOPE))
    hx, hy = stairs(-26.1, -1.4+k, 0, L, 180, steel, hand=ochre, rails='r', step=grate)
    slab(-26.95, hy-2., -24.9, hy, L, grate, .16, steel)
    rail([(-26.9, hy), (-26.9, hy-1.95), (-25.4, hy-1.95)], L, ochre)
    for y, z in ((hy-.2, L-.2), (hy-1.8, L-.2), (hy+5, L-3.8)):
        block(-26.8, y, -1.5, z, .2, .2, steel)
    gate_front(-16.6, 20, 0)
    lintel(-3.1, 20, 3, 3, 0, .7, 1.2)
    awning(-9.4, 20.9, 4.6, 5.4, 4, 0, yarn)
    for x in (-24.2, -12.6, -5.6):
        pier(x, 20, -1.5, L+.1, 0, 1.3, 1.6)
    pier(24.2, 20, -1.5, T+.1, 0, 1.3, 1.6)
    for x in (-24.2, -15, -5, 5.6, 16.4, 24.2):
        pier(x, -20, -1.5, (L if x < -5 else T)+.1, 180, 1.3, 1.4)
    for y in (-19.2, -7, 7.6, 19.2):
        pier(25, y, -1.5, T+.1, 90, 1.3, 1.4)
    for y in (-19.2, -9, 16.8):
        pier(-25, y, -1.5, L+.1, 270, 1.3, 1.4)
    for x in (1, 9, 17):
        box(x, -6, T+.5, 5, 7, 1, ivory, bevel=.1, hard=True)
        box(x, -6, T+1.03, 4.3, 6.3, .1, lit)
    fans(3, 9, T)
    fans(18, 9, T)
    vent(11, 7, T, 3, 2.4, 1.6)
    vent(-20, -9, L, 3, 2, 1.4)
    vent(-10, -13, L, 2.6, 2, 1.2)
    mast(22.6, -17.6, T, 7)
    lamps(24, 18.8, T+1.25, 0, .9)
    lamps(-4, 18.8, T+1.25, 0, .9)
    pipe([(-12.6, 9, L+1), (-7, 9, L+1), (-7, 9, L+2.4), (-4.8, 9, L+2.4)], .3, white_pipe, 10, True)
    strips([(1, 8), (22, 8), (1, -4), (10, -8), (22, -8)], T-.4, 90, 3)
    strips([(-16.6, 12), (-10, 4), (-20, 4), (-16, -4)], L-.35, 90, 3)
    strips([(-15, -14), (4, -17), (14, -17)], G-.22, 0, 3)
    point('bay', -16.6, 14.4, .08)
    point('door', -3.15, 19.8, .08)
    point('door.2', 14, -19.8, .08, 180)
    point('door.3', 24.8, -9, .08, 90)
    point('door.4', -21, -19.8, .08, 180)
    point('door.5', -24.8, -14, .08, 270)
    point('capture', 7.6, -5.4, .08)
    for i, (x, y, z, t) in enumerate(((4.6, 13., .08, 90), (18.6, 13., .08, 270), (11.5, 19.6, .08, 180), (-18.4, 2.2, .08, 270), (-18.4, 7.8, .08, 270),
                                      (1.4, -6.6, .08, 180), (6.8, -6.6, .08, 180), (4, -15.6, G, 180), (-16, -11.9, .08, 180))):
        point('work.%d' % (i+1), x, y, z, t)
    point('post.1', 3., 23)
    point('post.2', -3.6, 5, G, 90)
    point('roof', -12, -4, L)


def small_loom(x, y, z, seed=0):
    """A loom for one weaver, 3.2 x 2.2 m; they stand at +Y."""
    for k in sides:
        box(x+k*1.5, y, z+.95, .16, 2, 1.9, wood)
        box(x+k*1.5, y, z+.1, .26, 2.2, .2, wood)
    for yy, zz, r, c in ((-.8, 1.1, .3, warp), (.8, .9, .26, (warp, yarn, coral)[seed % 3]), (0, 1.86, .1, steel)):
        with fk.moving('turn', 'x', x, y+yy, z+zz, 9/r, work=True) if r > .2 else contextlib.nullcontext():
            fk.sk.tube([(x-1.45, y+yy, z+zz), (x+1.45, y+yy, z+zz)], r, c, 12, smooth=True)
            if r > .2:
                with fine():
                    for k in sides:
                        for a in (0, 90):
                            box(x+k*1.61, y+yy, z+zz, .05, r*1.7, .07, ochre, 0, a)
    sheet([(y-.8, z+1.4), (y, z+1.3), (y+.8, z+1.16)], x-1.2, x+1.2, (warp, yarn, coral)[seed % 3])
    box(x, y, z+1.62, 2.8, .12, .3, wood)
    solid(x, y, z+.95, 3.3, 2, 1.9)


@piece('Drying loft, 20 x 38 m: stores and a hand press below, hung yarn behind louvres above, a balcony over the court')
def dryer():
    G, E, T = 4.8, 8.4, 12.2
    plinth(-10, -19, 10, 19)
    hall(0, 0, 20, 38, 0, G-.3, stone, lining, n=[door(-4.6, 3, 3.2, leaf=blue), window(4, 3, 1.4, 1.2, pane=clear, bars=1)],
         s=[door(4, leaf=blue)], e=[door(6, leaf=blue), window(-6, 3), window(13, 3)], w_=[door(-14, leaf=blue), window(2, 3), window(10, 3)])
    # The loft: louvres all along both sides.
    slab(-10, -19, 10, 19, G, deck, .3, lining, stone, holes=[(-9.4, -10.6, -7.6, -5.4)])
    hall(0, 0, 19, 37, G, E-G, ivory, lining,
         n=[door(0, 3.2, 3), window(-6, 3, 1, 1.6, pane=clear, bars=1), window(6, 3, 1, 1.6, pane=clear, bars=1)], s=[door(5.6, 1.6)],
         e=[window(-12, 7, 1.1, 1.9, bars=6), window(-2, 7, 1.1, 1.9, bars=6), window(9, 7, 1.1, 1.9, bars=6)], w_=[window(-12, 7, 1.1, 1.9, bars=6), window(-2, 7, 1.1, 1.9, bars=6), window(9, 7, 1.1, 1.9, bars=6)])
    for s in sides:
        for y in (-12, -2, 9):
            with fine():
                for k in range(5):
                    box(s*9.62, y, G+1.3+k*.4, .06, 6.9, .34, wood, 0, 0, s*38)
    # A steep roof cut at the shoulders, louvred too, a lantern along its ridge.
    base, head = [(-10, -19), (10, -19), (10, 19), (-10, 19)], [(-4.2, -15), (4.2, -15), (4.2, 15), (-4.2, 15)]
    skin(base, head, E, T, ivory, lining)
    rim(base, E-.35, .5, .3, blue)
    for i in range(4):
        w = i/4+.125
        for s in sides:
            solid(s*(10-5.8*w-.4), 0, E+(T-E)*w, 1.9, 38-8*w, (T-E)/4+.3)
        for s in sides:
            solid(0, s*(19-4*w-.4), E+(T-E)*w, 20-11.6*w, 1.5, (T-E)/4+.3)
    solid(0, 0, T, 8.6, 30.4, .3)
    t = math.degrees(math.atan2(T-E, 5.8))
    for s in sides:
        for y in (-10, -3.4, 3.4, 10):
            m = Vector((s*7.1, y, (E+T)/2))
            box(m.x+s*.12, y, m.z+.16, 5., 5.2, .18, steel, 0, 0, s*t)
            with fine():
                for k in range(8):
                    q = -2.1+k*.6
                    box(m.x+s*.22+q*math.cos(math.radians(t))*s, y, m.z+.32-q*math.sin(math.radians(t)), .5, 4.8, .06, shut, 0, 0, s*(t-24))
    block(0, 0, T-.1, T+.9, 5.6, 26, stone, bevel=.08)
    box(0, 0, T+1.1, 6.6, 27, .34, ivory, bevel=.1)
    with fine():
        for i in range(12):
            for s in sides:
                box(s*2.84, -11+i*2, T+.45, .08, 1.5, .6, dark)
    rotor(0, 8, T+1.2, 4.6, 1.)
    # The balcony over the court, and the way up to it outside.
    slab(-9.9, 18.6, 9.9, 21.4, G, grate, .2, steel)
    rail([(9.8, 21.3), (-9.8, 21.3)], G, ochre)
    rail([(-9.8, 21.3), (-9.8, 19.2)], G, ochre)
    for x in (-9.4, -2.4, 1.6, 9.4):
        block(x, 21.1, -.8, G-.2, .24, .24, steel)
    k = G/math.tan(math.radians(fk.SLOPE))
    stairs(11., 20.4-k-.0, 0, G, 0, steel, hand=ochre, rails='r', step=grate)
    slab(9.8, 20.3, 11.9, 21.4, G, grate, .16, steel)
    rail([(11.85, 20.4), (11.85, 21.35), (9.8, 21.35)], G, ochre)
    block(11.7, 21.2, -.8, G-.2, .2, .2, steel)
    awning(4, 21.4, 4., 7, 3.2, 0, yarn, .8)
    # Behind: a flight down from the loft.
    slab(3.6, -21.2, 7.6, -18.6, G, grate, .16, steel)
    hx, hy = stairs(3.6-k, -20.3, 0, G, 90, steel, hand=ochre, step=grate)
    rail([(3.65, -21.15), (7.55, -21.15), (7.55, -19)], G, ochre)
    block(7.4, -21, -.8, G-.2, .2, .2, steel)
    for y in (-18.2, -5, 1.6, 9.6, 18.2):
        pier(10, y, -1.5, G-.2, 90, 1.2, 1.2)
        pier(-10, y, -1.5, G-.2, 270, 1.2, 1.2)
    for x in (-9.2, 9.2):
        pier(x, -19, -1.5, G-.2, 180, 1.2, 1.2)
    banner(-8, 21.35, G-.3, 0, 1.4, 3.4)
    letters('DRYING LOFT', 0, 18.52, G+3.05, .42, 0, blue)
    # Below: bales, the press, benches. Above: rows of yarn one hides behind.
    stairs(-8.5, -3.6, fk.FLOOR, G, 180, steel, hand=ochre, rails='l', step=grate)
    rail([(-7.5, -10.4), (-7.5, -5.3), (-9.3, -5.3)], G, ochre)
    for i, (x, y, z) in enumerate(((7.6, -14, .08), (7.6, -12.4, .08), (7.6, -13.2, 1.13), (4.4, -14, .08), (-1.6, -9, .08), (-1.6, -7.4, .08), (-1.6, -8.2, 1.13), (2.4, 2, .08), (8, 11, .08), (8, 12.6, .08))):
        bale(x, y, z)
    for k in sides:
        block(-3.4+k*1.5, 6.4, .08, 3.4, .4, .5, ochre)
    box(-3.4, 6.4, 3.2, 3.4, .7, .5, steel, bevel=.05)
    fk.sk.tube([(-3.4, 6.4, 3.4), (-3.4, 6.4, 2)], .16, steel, 8)
    box(-3.4, 6.4, 1.9, 2.4, 1.6, .2, steel)
    bale(-3.4, 6.4, .3, 2.2, 1.4, 1.3)
    rack(-8.8, 4, .08, 90, seed=2)
    rack(-8.8, 13, .08, 90, seed=4)
    fc.table(4, 8.4, .08, 3, 1.1)
    case(3.4, -4.6, .08, 1.3, 1.6, 1.9, blue)
    case(-4, 15.2, .08, 1.2, 1.2, 1.1, orange)
    for i in range(3):
        pallet_spot(i+1, -6.4+2.*i, 11.4)
    strips([(0, 12), (0, 2), (0, -8), (0, -15)], G-.35, 0, 3)
    for i, (x, y) in enumerate(((-5.6, 10), (-2, 10), (2, 10), (5.6, 10), (-3.4, 0), (.2, 0), (4, 0), (7, 0), (-3.4, -11), (.6, -11), (4.6, -11))):
        w = 7 if y > -11 else 6
        hanks(x, y, E-.45, w, 90, 9, i, 2.2)
        solid(x, y, E-1.7, .3, w-.4, 2.2)
        with fine():
            for k in sides:
                box(x, y+k*w/2, (G+E)/2-.2, .1, .1, E-G-.4, wood)
    for y in (-14, -4, 5, 14):
        light(-7.6, y, E, 90, 2.4)
    point('door', -4.6, 18.8, .08)
    point('door.2', 4, -18.8, .08, 180)
    point('door.3', 9.8, 6, .08, 90)
    point('door.4', -9.8, -14, .08, 270)
    point('work.1', -3.4, 8.2, .08, 180)
    point('work.2', 4, 7.2, .08)
    point('work.3', 3.9, 10, G, 90)
    point('post.1', 6, 20.4, G)
    point('spawn', 3, -1.4, .08)
    point('roof', 0, 17.2, G)


def skin(low, high, z0, z1, out, inn, t=.3):
    """A sloped roof between two outlines, its lid, and what one sees of it from below."""
    n = len(low)
    c = Vector((0, 0, z0))
    for i in range(n):
        j = (i+1) % n
        q = [Vector((*low[i], z0)), Vector((*low[j], z0)), Vector((*high[j], z1)), Vector((*high[i], z1))]
        m = sum(q, Vector())/4-c
        face(q, out, m)
        face([p-Vector((0, 0, t)) for p in q], inn, -m)
    face([(*p, z1) for p in high], out, (0, 0, 1))
    face([(*p, z1-t) for p in high], inn, (0, 0, -1))


def rotor(x, y, z, h, s=1., turn=0, color=yarn):
    """The wind sail of Sailbank: three curved cloths round a mast."""
    lathe(x, y, [(.3*s, z), (.12*s, z+.5), (.12*s, z+h), (0, z+h+.3)], steel, 8)
    n = 5
    with mark('sail'):
        for k in range(3):
            for i in range(n):
                def at(u, v):
                    t = math.radians(turn+120*k)+v*.9+u*1.5
                    r = s*(.18+1.75*u*math.sin(math.pi*(.18+.72*v)))
                    return Vector((x+r*math.cos(t), y+r*math.sin(t), z+.6+(h-.8)*v))
                for j in range(3):
                    q = [at(j/3, i/n), at((j+1)/3, i/n), at((j+1)/3, (i+1)/n), at(j/3, (i+1)/n)]
                    m = (q[2]-q[0]).cross(q[3]-q[1]).normalized()
                    for g in sides:
                        face([p+m*.012*g for p in q], color, m*g)
    with fine():
        for q in (.6, h-.2):
            lathe(x, y, [(.3*s, z+q), (.3*s, z+q+.12)], ochre, 8, False)


@piece('Wind sail on its rock, 11 m: it lifts water and makes power')
def windsail():
    import random
    rng = random.Random(7)
    for i, (x, y, r, h) in enumerate(((0, 0, 2.1, .9), (1.7, .8, 1.1, .7), (-1.6, -.9, 1.2, .8))):
        tier(x, y, -1.2, h, r*2, r*1.9, r*1.5, r*1.4, rock, turn=i*40, bevel=.2)
    tier(0, 0, .8, 2., 1.6, 1.6, 1.1, 1.1, stone, bevel=.06)
    solid(0, 0, 4, .4, .4, 5)
    rotor(0, 0, 1.9, 8.6, 1.35)
    box(1.2, .2, 1.3, .7, .9, 1.1, ivory, bevel=.05)
    box(1.2, .68, 1.5, .4, .04, .3, screen)
    for i in range(6):
        a = i*1.05
        bush(2.6*math.cos(a), 2.4*math.sin(a), -.1, .5, ('heather', 'grass')[i % 2], i)


@piece('Dispatch of Sailbank, 38 x 16 m: two truck bays, a sorting floor, offices with a loft, a flight to the roof')
def dispatch():
    H = 6.6
    plinth(-19, -8, 19, 8)
    hall(0, 0, 38, 16, 0, H, stone, lining,
         n=[bay(-13, shutter=shut), bay(-4.6, shutter=shut), door(5, 1.8, leaf=blue), window(12, 8, 1.1, 1.7, pane=clear, bars=5)],
         s=[door(-15, leaf=blue), window(-6, 3, 1.2, 4), window(1, 3, 1.2, 4), window(12, 3)], e=[door(-3, leaf=blue), window(3, 2.4)], w_=[window(0, 3, 1.4, 3.8)])
    crown_wall(38, 16, H+.3, 1.1, .65, gaps=[('w', -5.4, -3.5)])
    gate_front(-13, 8, 0)
    gate_front(-4.6, 8, 0)
    lintel(5, 8, 3, 3, 0, .7, 1.2)
    letters('DISPATCH', 12, 8.02, 5.3, .8, 0, blue)
    awning(12, 8.1, 4.6, 8.6, 3.4, 0, coral, .9)
    for x in (-18.2, .9, 7.2, 18.2):
        pier(x, 8, -1.5, H+.1, 0, 1.2, 1.4)
    for x in (-18.2, -10, -2.4, 6, 18.2):
        pier(x, -8, -1.5, H+.1, 180, 1.2, 1.2)
    for s in sides:
        for y in ((-7.3, 7.3) if s > 0 else (-7.3,)):
            pier(s*19, y, -1.5, H+.1, 90*s, 1.2, 1.2)
    fk.wall((2.2, -7.6), (2.2, 7.6), .08, H-.1, lining, openings=[door(-1.7, 2.4, 3), door(4.6, 1.6), window(-4.6, 2, 4.4, 1.2, pane=clear)], t=.3)
    slab(2.35, -7.6, 18.6, -1.6, 3.6, indoor, .25, lining, holes=[(2.7, -1.6, 4.5, -1.6)])
    rail([(18.5, -1.6), (9.4, -1.6)], 3.6, ochre)
    rail([(7.4, -1.6), (2.5, -1.6)], 3.6, ochre)
    stairs(8.4, -1.5+3.52/math.tan(math.radians(fk.SLOPE)), fk.FLOOR, 3.6, 180, steel, hand=ochre, step=grate)
    # The sorting belt, bales in and cloth out.
    box(-8.4, -4.6, .5, 15, 1.2, .3, steel, hard=False)
    box(-8.4, -4.6, .72, 15, 1, .14, dark)
    solid(-8.4, -4.6, .4, 15, 1.2, .8)
    with fine():
        for i in range(8):
            box(-15.2+i*1.95, -4.6, .24, .14, 1.1, .4, ochre)
    for x, c in ((-13.6, warp), (-10.6, yarn), (-6.4, warp), (-3.4, coral)):
        bale(x, -4.6, .8, 1.3, .8, .7, color=c, hard=False)
    for i in range(4):
        pallet_spot(i+1, (-17.4, -8.8, -.4, -8.8)[i], (3.6, 4.6, 3.8, 1.4)[i])
    bale(-17.4, -.6, .08, turn=90)
    bale(-8.8, -1.6, .08)
    bale(-8.8, -1.6, 1.13)
    rack(.8, -3.4, .08, 90, 2.6, seed=3)
    case(6.2, -1.4, .08, 1, 3.6, 2.1, blue)
    girder((-18.4, 2), (1.8, 2), 5.8)
    desk(12, 4.6, .08, 0, 4)
    lockers(18.3, 1, .08, 270, 4)
    fc.table(14, -4.6, .08, 2.4, 1)
    rack(5.4, -6.9, .08, 0, seed=2)
    case(4.2, 3, .08, 1.2, 1.4, 1.9, ivory)
    desk(6, -5.6, 3.6, 0, 2.4)
    desk(13, -5.6, 3.6, 0, 2.4)
    cot(17.6, -6.2, 3.6, 0)
    strips([(-13, 3), (-4.6, 3), (-9, -4), (12, 4)], H-.05, 0, 3)
    strips([(8, -4.6), (15, -4.6)], 3.32)
    k = (H+.3)/math.tan(math.radians(fk.SLOPE))
    hx, hy = stairs(-19.95, -3.4+k, 0, H+.3, 180, steel, hand=ochre, rails='r', step=grate)
    slab(-20.8, hy-1.9, -18.9, hy, H+.3, grate, .16, steel)
    rail([(-20.75, hy), (-20.75, hy-1.85), (-19.4, hy-1.85)], H+.3, ochre)
    for y in (hy-.2, hy-1.7):
        block(-20.6, y, -1.5, H+.1, .18, .18, steel)
    vent(-12, -2, H+.3, 3, 2, 1.3)
    vent(-3, 2, H+.3, 3, 2, 1.1)
    fans(8, -2, H+.3, 3.4, 3.4, 2, 2)
    vent(15, 2, H+.3, 2.4, 2, 1.4)
    mast(17.4, -6.4, H+.3, 6)
    lamps(-18, 7.2, H+1.35, 0, .75)
    lamps(18, 7.2, H+1.35, 0, .75)
    point('bay', -13, 2.6, .08)
    point('bay.2', -4.6, 2.6, .08)
    point('door', 5, 7.8, .08)
    point('door.2', -15, -7.8, .08, 180)
    point('door.3', 18.8, -3, .08, 90)
    point('work.1', -12, -3.4, .08, 180)
    point('work.2', -5, -3.4, .08, 180)
    point('work.3', 12, 3.6, .08)
    point('work.4', 13, -6.6, 3.6)
    point('post.1', .9, 10)
    point('roof', 2, -3, H+.3)


def _cottage(shut_):
    H = 3.3
    fk.footing(-5.4, -4, 5.4, 4, grit, indoor, lip=.25)
    if shut_:
        block(0, 0, 0, H, 10.8, 8, stone)
        pane(-2.6, 4, 1.75, 3, 1.1, 0, lit)
        pane(0, -4, 1.9, 2.4, .9, 180, glass)
        pane(5.4, 0, 1.9, 2, .9, 90, lit)
        pane(-5.4, 1, 1.9, 2, .9, 270, glass)
        with fine():
            box(2.8, 4.04, 1.34, 1.6, .1, 2.6, blue)
            box(3.3, 4.1, 1.2, .06, .06, .3, steel)
    else:
        hall(0, 0, 10.8, 8, 0, H, stone, lining, n=[door(2.8, leaf=blue), window(-2.6, 3, 1.2, 1.1, pane=clear, bars=1)], s=[door(-3.4, 1.4, leaf=blue), window(1, 2, 1.4, .9, pane=clear)],
             e=[window(0, 2, 1.4, .9, pane=clear)], w_=[window(1, 2, 1.4, .9)], t=.3)
        fk.wall((-.8, -3.7), (-.8, 1.4), .08, H-.1, lining, openings=[door(1.2, 1.4)], t=.2)
        cot(-4, -2.4, .08, 90)
        cot(-4, .2, .08, 90, coral)
        lockers(-1.4, -2.6, .08, 270, 2)
        fc.table(2.6, -.6, .08, 1.8, 1)
        box(4.7, -2.4, .55, .7, 2.6, .95, wood, hard=True)
        with fine():
            for k in range(3):
                box(4.7, -3.2+k*.7, 1.15, .22, .22, .28, (orange, teal, ochre)[k])
            box(1.6, 1.8, .1, 3, 1.8, .02, warp)
        case(-4.4, 3, .08, 1.2, 1, 1, wood)
        light(2.6, -.6, H)
        light(-3.2, -.8, H)
        point('door', 2.8, 3.9, .08)
        point('door.2', -3.4, -3.9, .08, 180)
        point('work.1', 3.5, -2.4, .08, 90)
        point('spawn', 0, 2.6, .08)
    # The shell of its roof: ivory, cut at the shoulders, a cobalt band along its foot.
    low, high = [(-6, -4.6), (6, -4.6), (6, 4.6), (-6, 4.6)], [(-4.4, -3), (4.4, -3), (4.4, 3), (-4.4, 3)]
    prism(low, H, H+.45, blue)
    shape_between(low, high, H+.45, H+1.5, ivory)
    solid(0, 0, H+.22, 12, 9.2, .45)
    solid(0, 0, H+.7, 10.8, 8, .5)
    solid(0, 0, H+1.2, 9.4, 6.6, .6)
    vent(2.2, -.6, H+1.5, 1.8, 1.4, .7)
    with fine():
        box(-2, .4, H+1.55, 3, 2, .1, dark)
        for i in range(3):
            box(-3+i, .4, H+1.62, .8, 1.8, .03, glass)
    awning(1, 4.1, 3.1, 6.4, 2.8, 0, yarn if shut_ else coral, .7)
    block(-4.4, 5.1, -.5, .5, 2, .9, stone)
    for i in range(3):
        bush(-5+i*.6, 5.1, .4, .45, ('heather', 'grass', 'small')[i], i)
    box(-1.4, 6.2, .5, 1.1, .7, 1., wood, hard=True)
    with fine():
        box(3.9, 4.2, 2.3, .24, .24, .36, amber)
        box(-1.4, 6.2, 1.06, .7, .5, .14, warp)


@piece('Cottage on the terraces, 11 x 8 m: two rooms under an ivory shell, cloth over its porch')
def cottage():
    _cottage(False)


@piece('Cottage on the terraces, shut')
def cottage_shut():
    _cottage(True)


def _drystones(x0, x1, h, seed, deep=.9, y=0.):
    """A wall of field stones laid dry; its face is at y+deep/2."""
    import random
    rng = random.Random(seed)
    z = -.7
    while z < h-.05:
        c = min(rng.uniform(.34, .5), h-z)
        x = x0
        while x < x1-.02:
            w = min(rng.uniform(.6, 1.25), x1-x)
            if x1-x-w < .3:
                w = x1-x
            k = .5*(1-(z+.7)/(h+.7))
            box(x+w/2, y+rng.uniform(-.05, .05)+k*.2, z+c/2, w-.03, deep+k*.6, c-.02, stone_dry if rng.random() < .75 else rock, rng.uniform(-3, 3))
            x += w
        z += c


def _terrace(x0, x1, seed):
    """The planted strip behind a terrace wall: the ground itself is level only 3 m behind it."""
    box((x0+x1)/2, -2.1, 1.2, x1-x0, 3.6, .92, turf)
    solid((x0+x1)/2, -2.1, .5, x1-x0, 3.6, 2.32)
    n = round((x1-x0)*1.8)
    for i in range(n):
        bush(x0+(x1-x0)*(i+.5)/n, -.75-.8*((i*5+seed) % 3), 1.56, .42+.12*(i % 2), ('heather', 'grass', 'small', 'heather', 'grass')[(i+seed) % 5], i)


@piece('Dry stone wall that holds a terrace, 6 m long, 1.7 m high, with a planted strip 4 m deep behind it (-Y)')
def drywall():
    _drystones(-3, 3, 1.7, 3)
    solid(0, .05, .5, 6, 1, 2.4)
    _terrace(-3, 3, 1)


@piece('Steps through a terrace wall, 4 m wide, 1.7 m high')
def drywall_steps():
    _drystones(-3, -1.1, 1.75, 5)
    _drystones(1.1, 3, 1.75, 6)
    for s in sides:
        solid(s*2.05, .05, .5, 1.9, 1, 2.5)
        _terrace(min(s*1.1, s*3), max(s*1.1, s*3), 2+s)
    slab(-1.1, -3.9, 1.1, -.4, 1.68, flags, .5, stone, stone)
    stairs(0, 2.1, 0, 1.7, 180, stone, w=2.1, shut=True)
    for s in sides:
        tier(s*1.35, 1.4, -.6, .8, .5, 2.4, .4, 2.2, stone_dry)


@piece('Plot of violet fibre, 20 x 17 m, ten rows, a pipe with sprays between them')
def fibreplot():
    prism([(-9.8, -8.3), (9.8, -8.3), (9.8, 8.3), (-9.8, 8.3)], -.5, .06, soil)
    solid(0, 0, -.3, 19.6, 16.6, .7)
    for r in range(10):
        y = -7.4+r*1.64
        box(0, y, .1, 19, .8, .16, soil)
        for i in range(17):
            x = -9.1+i*1.14+.2*math.sin(i*3+r)
            if r in (4, 5) and i == 8:
                continue
            for k in range(2):
                fk.card((x, y, .72+.12*math.sin(i*2.7+r)), 1.55+.2*math.sin(i*5+r*3), (math.sin(i+r+k*1.57), math.cos(i+r+k*1.57), .12), 'heather', 0, (0, 0, 1), .95)
    with fine():
        for x in (-9.95, 9.95):
            for y in (-8, 0, 8):
                bar((x, y, -.4), (x, y, 1), .06, wood, 4)
            bar((x, -8, .85), (x, 8, .85), .03, ochre, 4)
        bar((-9.6, .8, .5), (9.6, .8, .5), .05, white_pipe, 5)
        for x in (-6, 0, 6):
            bar((x, .8, 0), (x, .8, 1.5), .04, white_pipe, 4)


@piece('Violet bales, five in two courses, 4 x 2.6 m')
def bales():
    for x, y, z in ((-1, -.65, 0), (1, -.65, 0), (-1, .65, 0), (1, .65, 0), (0, 0, 1.06)):
        bale(x, y, z+.0, turn=0 if z < 1 else 90, d=1.24)


@piece('Three violet bales in a row, 6 x 1.2 m, one breast high')
def bales_low():
    for i, x in enumerate((-2, 0, 2)):
        bale(x, .1*(-1)**i, 0, turn=3*(-1)**i)


def _sail(color, z):
    """A cloth between four poles, two high and two low, 9 x 8 m."""
    P = [Vector((-4.5, -4, z[0])), Vector((4.5, -4, z[1])), Vector((4.5, 4, z[2])), Vector((-4.5, 4, z[3]))]
    n = 6
    with mark('awning'):
        def at(u, v):
            p = (P[0]*(1-u)+P[1]*u)*(1-v)+(P[3]*(1-u)+P[2]*u)*v
            c = 4*u*(1-u)*.5+4*v*(1-v)*.5
            pull = 1-.13*(4*v*(1-v) if abs(u-.5) > abs(v-.5) else 4*u*(1-u))
            return Vector((p.x*pull, p.y*pull, p.z-.18*c))
        for i in range(n):
            for j in range(n):
                q = [at(i/n, j/n), at((i+1)/n, j/n), at((i+1)/n, (j+1)/n), at(i/n, (j+1)/n)]
                for k in sides:
                    face([p+Vector((0, 0, .012*k)) for p in q], color, (0, 0, k))
    for p in P:
        bar((p.x*1.04, p.y*1.04, -.4), (p.x, p.y, p.z+.25), .09, pole, 6)
        solid(p.x, p.y, 1.8, .24, .24, 3.6)
        with fine():
            bar((p.x, p.y, p.z), (p.x*1.32, p.y*1.32, 0), .02, dark, 3)
    with fine():
        for a, b in ((0, 2), (1, 3)):
            m = (P[a]+P[b])/2
        bar((-3, 0, 3.15), (3, 0, 3.15), .015, dark, 3)
        for x in (-2, 0, 2):
            bar((x, 0, 3.15), (x, 0, 2.75), .015, dark, 3)
            box(x, 0, 2.62, .24, .24, .3, amber)


@piece('Market sail, undyed: 9 x 8 m of cloth on four poles, lanterns under it')
def sail():
    _sail(yarn, (4.6, 3.2, 4.4, 3.1))


@piece('Market sail, coral')
def sail_coral():
    _sail(coral, (3.2, 4.8, 3.1, 4.4))


@piece('Rack of dyed yarn and cloth, 5 m')
def dyerack():
    for x in (-2.4, 0, 2.4):
        bar((x, -.5, -.3), (x, 0, 2.7), .07, pole, 5)
        bar((x, .5, -.3), (x, 0, 2.7), .07, pole, 5)
    hanks(-1.2, 0, 2.6, 2.2, 0, 5, 1, 1.9)
    hanks(1.2, 0, 2.6, 2.2, 0, 4, 3, 2.)
    solid(0, 0, 1.5, 4.8, .3, 2.4)
    box(0, .0, .12, 4.6, .9, .1, wood)
    lathe(3.2, .3, [(.45, 0), (.5, .7), (.42, .7), (.42, .55), (0, .55)], ivory, 12)
    solid(3.2, .3, .35, .9, .9, .7)


@piece('Hauler with violet bales')
def truck_fibre():
    fc._truck()
    for y in (.75, -.75, -2.25, -3.6):
        for k in sides:
            bale(k*.62, y, 1.46, 1.36, 1.2, .95, 90, hard=False)
    for y in (0, -1.5, -3):
        bale(0, y, 2.4, 1.36, 1.7, .8, 0, hard=False)
    with fine():
        for s in sides:
            for y in (1.5, 0, -1.4, -2.8, -4.1):
                box(s*1.27, y, 2, .08, .08, 1.2, ochre)
            box(s*1.27, -1.3, 2.5, .08, 5.7, .08, ochre)
    solid(0, -1.4, 2.95, 2, 5.4, .6)


@piece('Bridge over a ditch, 16 x 9 m: one drives along +Y, stone abutments, timber deck')
def ditchbridge():
    slab(-4.6, -8, 4.6, 8, .06, wood, .4, steel, steel)
    for x in (-2.6, 0, 2.6):
        box(x, 0, -.7, .5, 15.4, .7, steel)
    with fine():
        for i in range(20):
            box(0, -7.6+i*.8, .075, 9, .06, .04, dark)
    for s in sides:
        rail([(s*4.45, -7.8), (s*4.45, 7.8)], .06, ochre)
        block(0, s*7.4, -4, -.36, 10.4, 1.2, stone_dry)
        for k in sides:
            tier(k*5.2, s*7.4, -3, 1.2, 1.2, 1.6, .9, 1.2, stone, bevel=.06)
            with fine():
                box(k*5.2, s*7.4, 1.4, .3, .3, .36, amber)


@piece('Well house, 16 x 12 m: a drum of water over the pump room, a tap for whoever passes')
def wellhouse():
    H = 4.6
    plinth(-8, -6, 8, 6)
    hall(0, 0, 16, 12, 0, H, stone, lining, n=[door(3, 1.8, leaf=blue), window(-3.4, 3, 1.4, 1.2, pane=clear, bars=1)], s=[door(-5, leaf=blue)], e=[window(0, 2.4, 1.4, 1.2)], w_=[window(-1, 2.4, 1.4, 1.2)])
    crown_wall(16, 12, H+.3, 1, .55, gaps=[('w', -4.9, -3)])
    lintel(3, 6, 3, 3, 0, .7, 1.2)
    for x in (-7.2, 0, 7.2):
        pier(x, 6, -1.5, H+.1, 0, 1.1, 1.3)
        pier(x, -6, -1.5, H+.1, 180, 1.1, 1.2)
    lathe(3.4, -1.2, [(2.9, H+.3), (2.9, H+.7), (2.6, H+.7), (2.6, H+4.2), (1.6, H+5), (0, H+5.2)], ivory, 20)
    lathe(3.4, -1.2, [(2.66, H+2.2), (2.66, H+2.9)], blue, 20, False)
    fk.disc_solid(3.4, -1.2, 2.7, H, H+4.6, 10)
    rotor(3.4, -1.2, H+5.1, 4, .8)
    pipe([(.4, -1.2, H+1.4), (-3, -1.2, H+1.4), (-3, -1.2, H+.3)], .26, rust, 10, True)
    pump(-3, -1.4, .08, 0)
    pump(2.6, -2.6, .08, 0)
    pipe([(-3, -4.4, .5), (4, -4.4, .5)], .3, rust, 10, True)
    desk(4.6, 3.4, .08, 90, 2)
    rack(-7.1, 2.6, .08, 90, seed=1)
    case(-.4, 2.6, .08, 1.2, 1.3, 1.1, orange)
    strips([(-3, 2), (3, 2), (0, -3)], H-.05)
    k = (H+.3)/math.tan(math.radians(fk.SLOPE))
    hx, hy = stairs(-8.95, -2.9+k, 0, H+.3, 180, steel, hand=ochre, rails='r', step=grate)
    slab(-9.8, hy-1.9, -7.9, hy, H+.3, grate, .16, steel)
    rail([(-9.75, hy), (-9.75, hy-1.85), (-8.4, hy-1.85)], H+.3, ochre)
    block(-9.6, hy-1.7, -1.5, H+.1, .18, .18, steel)
    # The tap and its trough.
    block(-5.4, 7.4, -.4, .7, 3, 1.2, stone, bevel=.05)
    box(-5.4, 7.4, .66, 2.6, .8, .1, sea)
    pipe([(-5.4, 6.2, 1.5), (-5.4, 7.2, 1.5), (-5.4, 7.2, 1.2)], .08, rust, 6)
    point('door', 3, 5.8, .08)
    point('door.2', -5, -5.8, .08, 180)
    point('work.1', 5.6, 3.4, .08, 270)
    point('work.2', -3, .2, .08, 180)
    point('roof', -4, 2, H+.3)


if __name__ == '__main__':
    want = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    for name in want or PIECES:
        make, text = PIECES[name]
        make()
        fk.export(name, text)
    fk.done()
