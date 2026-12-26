"""The Compact's western places (docs/visual/frontier/towns, posts): Davit, Breakers, Rime Bay and the bays south of
them, in the finishes and with the helpers of frontier_compact.py and compact_places.py. struct.compact.<piece>.

Blender 4.5 -b --python art/tools/bpy/compact_west.py -- [piece ...]      (all, or those named)
"""
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import compact_places as cp
import station_kit as sk
from compact_places import *   # finishes, helpers, and the geometry of frontier_kit
from compact_places import (_sign, pump, vent, mast, rack, desk, case, lockers, bench, cot, light, genset, pallet_spot, girder, raked, _counter)
from frontier_compact import lifeboat, _container, _truck
fk, fc, city_hoop = cp.fk, cp.fc, cp.fc.city_hoop

fk.SOURCE = 'compact_west.py'
PIECES = {}
rope = paint('Rope', 'c9a35f', .9, tex='cloth')
SL = math.tan(math.radians(fk.SLOPE))


def piece(text):
    def put(f):
        PIECES[f.__name__.rstrip('_')] = (f, text)
        return f
    return put


def boom(a, b, s0, s1, color, bevel=.06):
    """A box beam that tapers from a to b; s0 and s1: (across, high) at its ends. It lies in a plane upright to Y or X."""
    a, b = Vector(a), Vector(b)
    v = (b-a).normalized()
    w = Vector((0, 0, 1)).cross(v)
    w = w.normalized() if w.length > .01 else Vector((0, 1, 0))
    n = v.cross(w).normalized()
    pts = [p+w*i*s[0]/2+n*k*s[1]/2 for p, s in ((a, s0), (b, s1)) for i, k in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    fk.shape([tuple(p) for p in pts], [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], color, bevel)


def high(at, w, floor, h=2.4):
    """A way through a wall on an upper floor."""
    return {**door(at, w, h), 'lo': floor, 'hi': floor+h}


def coil(x, y, z, r=.34, turn=0, color=rope):
    """A coil of rope on its hook, flat on a wall."""
    with fine():
        for k, q in ((0, r), (.05, r*.82)):
            pts = []
            for i in range(9):
                t = math.tau*i/8
                pts.append((*off(x, y, turn, q*.62*math.sin(t), .06+k), z-r+q*math.cos(t)))
            for a, b in zip(pts, pts[1:]):
                bar(a, b, .045, color, 3)


# ==== C5 Davit: a lifeboat between two arms, over the road into the rescue hall ==============================

@piece('The davits, 34 x 8 m: two winch houses, on each a cobalt arm 17 m high, a lifeboat hung between them over the way in; a flight up each and a bridge to the hall behind')
def davits():
    G = 5.3
    for s in sides:
        X = s*11
        plinth(X-5, -4, X+5, 4)
        inner = [door(1.6, leaf=blue)]
        hall(X, 0, 10, 8, 0, G-.3, stone, lining, n=[window(-2.6, 2, 1.6, 1.2), window(2.6, 2, 1.6, 1.2)], s=[door(s*2.3, leaf=blue)],
             e=inner if s < 0 else (), w_=inner if s > 0 else ())
        crown_wall(10, 8, G, 1.05, .5, x=X, gaps=[('s', X-1, X+1), ('e' if s > 0 else 'w', -3.9, -2.3)])
        for x in (X-4.4, X+4.4):
            pier(x, 4, -1.5, G+.2, 0, 1.3, 1.5)
            pier(x, -4, -1.5, G+.1, 180, 1.2, 1.1)
        lintel(s*6, 1.6, 2.9, 2.8, 270 if s > 0 else 90, .6, .9)
        # Up, on the outer flank; behind, the bridge.
        hx, hy = stairs(s*16.95, 5.7, 0, G, 180, steel, hand=ochre, rails='l' if s > 0 else 'r', step=grate)
        slab(min(s*15.9, s*17.8), hy-1.8, max(s*15.9, s*17.8), hy, G, grate, .16, steel)
        rail([(s*17.75, hy), (s*17.75, hy-1.75), (s*16.4, hy-1.75)], G, ochre)
        block(s*17.6, hy-1.6, -1.5, G-.16, .18, .18, steel)
        slab(X-1.1, -11.5, X+1.1, -3.6, G, grate, .2, steel)
        for k in sides:
            rail([(X+k*1.05, -11.4), (X+k*1.05, -4.4)], G, ochre)
            block(X+k*.9, -7.8, -1.2, G-.2, .24, .24, steel)
        # The arm: a stone foot, a turntable, the beam to its knee and out over the way.
        A, K, E = (s*11.8, .5, 8.1), (s*8.2, .5, 15.6), (s*2.9, .5, 17.3)
        tier(X+s*.8, .5, G, G+1.9, 4.4, 4, 3.5, 3.1, stone, bevel=.1)
        lathe(X+s*.8, .5, [(1.5, G+1.9), (1.5, G+2.3), (1.25, G+2.3), (1.25, G+2.7)], ochre, 16, False)
        for k in sides:
            box(A[0], .5+k*.85, A[2]+.1, 1.5, .34, 1.7, blue, bevel=.08)
        fk.sk.tube([(A[0], -.7, A[2]+.3), (A[0], 1.7, A[2]+.3)], .3, steel, 10)
        boom(A, K, (1.25, 1.5), (1., 1.2), blue)
        boom(K, E, (1., 1.15), (.7, .7), blue)
        fk.sk.tube([(K[0], -.15, K[2]), (K[0], 1.15, K[2])], .62, steel, 14)
        fk.sk.tube([(E[0], .12, E[2]-.1), (E[0], .88, E[2]-.1)], .55, ochre, 14)
        solid((A[0]+K[0])/2, .5, (A[2]+K[2])/2, 1.3, 1.3, 8.2, 0, 0, -math.degrees(math.atan2(K[0]-A[0], K[2]-A[2]))*-1)
        for k in sides:
            bar((s*9.6, .5+k*.95, G+2), (s*9.0, .5+k*.72, 12.6), .2, steel, 8)
            bar((s*9.45, .5+k*.92, 7.6), (s*9.2, .5+k*.8, 10.2), .3, ochre, 8)
            bar((s*15.2, .5+k*1.5, G+.1), (K[0]+s*.3, .5+k*.5, K[2]+.5), .05, dark, 4)
            bar((E[0], .5+k*.22, E[2]-.2), (s*2.9, .5+k*.22, 11.6), .035, dark, 4)
            bar((s*2.9, .5, 11.6), (s*2.9+k*.9, .5, 10.15), .035, dark, 4)
            block(s*15.2, .5+k*1.5, G, G+.4, .5, .5, steel)
        with fine():
            for i in range(9):
                t = (i+.5)/9
                p = Vector(A)*(1-t)+Vector(K)*t
                bar((p.x+s*.78, p.y-.25, p.z), (p.x+s*.78, p.y+.25, p.z), .025, white, 4)
            box(s*2.9, .5, 11.55, .5, .3, .4, ochre)
            arch(X+s*.8, 2.36, G+1.05, .55, 0)
        reel(X-s*3.4, -2.9, G, .7, 90)
        case(X-s*4.1, .1, G, .9, 1.5, 1.05, ivory)
        # The two lamps of the way in.
        tier(X+s*4, 3, G, G+1.7, 1.5, 1.5, 1.2, 1.2, stone, bevel=.06)
        lamps(X+s*4, 3, G+1.7, 0, .75, .8)
        banner(X-s*1, 4.02, G-.3, 0, 1.4, 3.9)
        # Below: the winch, its brake, a bench with rope.
        reel(X-s*.4, -.4, .08, 1.05, 0)
        box(X-s*2, -.4, .7, 1., 1.3, 1.2, orange, bevel=.08)
        solid(X-s*2, -.4, .7, 1., 1.3, 1.3)
        fc.table(X+s*3.6, 2.4, .08, 1.8, .8, 90, False)
        for i in range(4):
            coil(X-2.4+i*.9, -3.55, 1.9, .34, 0, (rope, orange, rope, ivory)[i])
        strips([(X-2, 1), (X+2, 1)], G-.35)
        point('door' if s > 0 else 'door.2', X+s*2.3, -3.8, .08, 180)
        point('door.3' if s > 0 else 'door.4', s*6.2, 1.6, .08, 270 if s > 0 else 90)
        point('work.1' if s > 0 else 'work.2', X-s*2, 1.6, .08, 180)
        point('post.1' if s > 0 else 'post.2', X-s*3.4, 2.4, G, 0)
        for y in (3.6, -3.6):
            block(s*5.4, y, -.6, 1.05, .34, .34, ochre)
    # What hangs there: the boat of the watch, its keel over eight metres up.
    lifeboat(0, .5, 8.3, 90)
    point('roof', 11, -3, G)


@piece('Rescue hall of Davit, 35 x 15 m: a boat on its cradle beside the truck bay, a workshop and the medical store in the wings, watch rooms over them, a gallery between, a way over the roof')
def rescuehall():
    G, W, Z = 5.3, 8.6, 11.
    plinth(-17.5, -7.5, 17.5, 7.5)
    hall(0, 0, 19, 15, 0, Z-.3, stone, lining,
         n=[door(0, 12.4, 5.7)], s=[door(5, 3.2, 3.2), window(-4, 3, 1.4, 6.6), window(0, 3, 1.4, 6.6)],
         e=[door(2.6, 3, 3.2), high(-6, 1.6, G)], w_=[door(2.6, 3, 3.2), high(-6, 1.6, G)])
    crown_wall(19, 15, Z, 1.1, .6, gaps=[('e', -5.9, -4.1), ('w', -5.9, -4.1)])
    for s in sides:
        hall(s*13.3, 0, 8.4, 15, 0, W-.3, stone, lining,
             n=[door(s*1.6, 1.8, leaf=blue), high(-s*2.3, 1.8, G), window(s*2, 2.6, 1.3, G+1.1, pane=clear, bars=1)],
             s=[door(s*1.4, leaf=blue), window(-s*1.6, 3, 1.3, G+1.1)],
             e=[window(3, 3, 1.3, 1.5), window(-3, 3, 1.3, G+1.1)] if s > 0 else (), w_=[window(3, 3, 1.3, 1.5), window(-3, 3, 1.3, G+1.1)] if s < 0 else (),
             skip='w' if s > 0 else 'e')
        x0, x1 = sorted((s*9.4, s*17.3))
        slab(x0, -7.3, x1, 7.46, G, indoor, .3, lining)
        hole = [(15.5, -.44, 17.1, 4.1)] if s > 0 else []
        crown_wall(8.4, 15, W, 1.05, .5, x=s*13.3, holes=hole)
        for y in (-6.8, 0, 6.8):
            pier(s*17.5, y, -1.5, W+.1, 90*s, 1.2, 1.4)
        for x in (10.6, 16.8):
            pier(s*x, -7.5, -1.5, W+.1, 180, 1.2, 1.3)
        pier(s*16.9, 7.5, -1.5, W+.1, 0, 1.2, 1.4)
        lintel(s*14.9, 7.5, 3, 3.2, 0, .7, 1.1)
        box(s*13.3, 7.56, G-.1, 8.2, .14, .5, blue)
        box(s*17.56, 0, G-.1, .14, 14.8, .5, blue)
        stairs(s*13.1, -5, W, Z, 270 if s > 0 else 90, steel, hand=ochre, step=grate)
        # The shoulders of the mouth.
        tier(s*8.1, 8.3, -1.5, Z+1.4, 2.8, 3.2, 2.1, 1.7, stone, bevel=.12)
        lamps(s*8.1, 8.2, Z+1.4, 0, .85, .8)
        banner(s*8.1, 9.35, 8.2, 0, 1.4, 4.4)
        block(s*6.5, 8.8, -.6, 1.05, .34, .34, ochre)
    box(0, 8.2, 6.5, 13.6, 1.5, 1.4, blue, bevel=.1)
    solid(0, 8.2, 6.5, 13.6, 1.5, 1.4)
    letters('DAVIT RESCUE', 0, 8.96, 6.1, .85, 0, white)
    with fine():
        for k in (-1, 0, 1):
            box(k*3.6, 8.3, 5.76, 2, .3, .08, amber)
    # The hall: the boat on its cradle to the left, the truck to the right, the gallery behind.
    for y in (-2.6, 2.6):
        box(-4.4, y+.2, .5, 3, .4, .8, steel)
        for k in sides:
            box(-4.4+k*1.5, y+.2, 1.1, .3, .5, 1.3, ochre)
    lifeboat(-4.4, .2, .75, 0, s=.86)
    slab(-9.1, -7.1, 9.1, -4.9, G, grate, .2, steel)
    rail([(9., -4.9), (-7.3, -4.9)], G, ochre)
    stairs(-8.2, -4.9+(G-.08)/SL, fk.FLOOR, G, 180, steel, hand=ochre, rails='l', step=grate)
    for x in (-2, 4.4):
        block(x, -5.1, .08, G-.2, .26, .26, steel)
    girder((-8.6, 3.6), (8.6, 3.6), 9.7)
    desk(7.6, -2.4, .08, 90, 2.4)
    case(6.9, -.2, .08, 1.5, 1.2, 1.1, orange)
    case(.2, -4.2, .08, 1.3, 1.4, 1.9, ivory)
    med(-.6, 5.9, .08)
    med(8.3, 5.6, .08)
    rack(2.4, -6.7, .08, 0, seed=3)
    rack(-5, -6.7, .08, 0, seed=5)
    for i in range(6):
        coil(9.05, -4.+i*.62, 2.3, .36, 270, (rope, orange, ivory)[i % 3])
    pallet_spot(1, 7.9, 1.2)
    strips([(x, y) for x in (-5, 0, 5) for y in (4.6, -1.6)], Z-.35, 0, 3)
    strips([(-4, -6), (4, -6)], G-.22)
    with fine():
        for y in (-.6, 6.6):
            box(3.2, y, .09, 5, .12, .012, ochre)
    # Left, the medical store; over it bunks for the watch.
    bay_rack(-13.6, -1.2, .08, 0, 5.4, 4.4, seed=2, bays=2, levels=3)
    bay_rack(-13.6, -5, .08, 0, 5.4, 4.4, seed=5, bays=2, levels=3)
    med(-16.4, 3, .08)
    med(-16.4, 1.6, .08)
    fc.table(-12.6, 1.7, .08, 2, .9, 0, False)
    pallet_spot(2, -12.2, 5.2)
    pallet_spot(3, -14.4, 5.2)
    for y in (-5.8, -3.6, -1.4, .8):
        cot(-16.4, y, G, 90, (canvas, orange)[y > 0])
    lockers(-9.8, 2, G, 90, 5)
    fc.table(-13, 4.4, G, 2.2, 1.1)
    case(-12.4, -1.4, G, 1.2, 1.4, 1.1, blue)
    # Right, the workshop; over it the watch, and the way to the roof.
    for y in (-6.4, -3.6):
        bench(11.6, y, .08, 0, 2.8)
    rack(16.8, -4.6, .08, 270, seed=7)
    rack(16.8, 5.6, .08, 270, 2, seed=1)
    case(11, .2, .08, 1.3, 1.6, 1.2, ochre)
    genset(14.8, .2, .08, 0, 2.6)
    pallet_spot(4, 12.4, 4.6)
    for i in range(5):
        coil(10.6+i*.7, -7.05, 2.4, .36, 0, (orange, rope, ivory)[i % 3])
    desk(12.6, 6.2, G, 0, 2.8)
    desk(14.2, -6.6, G, 180, 2.4)
    fc.table(12.4, -1.2, G, 2.4, 1.3)
    with fine():
        box(12.4, -1.2, G+.8, 2, 1, .04, screen)
    lockers(10, 1.6, G, 90, 4)
    stairs(16.3, 4.5, G, W, 180, steel, hand=ochre, step=grate)
    parapet(15.3, -.6, 17.2, 4.3, W, stone, 1, .2, gaps=[('s', 15.5, 17.1)])
    for s in sides:
        strips([(s*13.4, y) for y in (-4.4, 1, 5.4)], G-.32, 0, 2.6)
        strips([(s*13.4, y) for y in (-4.4, 3)], W-.32, 0, 2.6)
    # Its roof: a lantern of glass, the plant, the mast.
    box(0, .6, Z+.75, 9, 5, 1.5, ivory, bevel=.12)
    solid(0, .6, Z+.75, 9, 5, 1.5)
    for k in sides:
        pane(0, .6+k*2.5, Z+.85, 8, .8, 90-90*k, lit)
    vent(-6.6, 5, Z, 2.4, 2, 1.2)
    fans(5.6, -4.6, Z, 4, 2.8, 2, 1)
    vent(-13.6, 3, W, 3, 2.4, 1.3)
    vent(-14, -2.6, W, 2, 2.6, 1.1)
    vent(12, 4.6, W, 2.4, 2, 1.2)
    mast(-6.6, -5.6, Z, 7)
    point('bay', 2.2, 3, .08)
    point('door', 14.9, 7.2, .08)
    point('door.2', -14.9, 7.2, .08)
    point('door.3', 5, -7.2, .08, 180)
    point('door.4', 14.7, -7.2, .08, 180)
    point('door.5', -14.7, -7.2, .08, 180)
    point('work.1', 6.6, -2.4, .08, 90)
    point('work.2', 11.6, -2.6, .08, 180)
    point('work.3', -12.6, .7, .08, 0)
    point('work.4', 12.6, 5.2, G, 0)
    point('post.1', 5.4, 10.4)
    point('post.2', -13, 6, G, 0)
    point('capture', 3.4, -3, .08)
    point('spawn', -13, 2.4, G)
    point('roof', 0, 5, Z)


@piece('Lifeboat on its road cradle, 12 m long, bow to +Y')
def boatcradle():
    lifeboat(0, 0, .95)
    for x in (-.8, .8):
        box(x, 0, .62, .24, 11, .3, steel)
    for y in (-3.4, 0, 3.2):
        box(0, y, .8, 3.2, .34, .3, ochre)
        for k in sides:
            boom((k*1.5, y, .8), (k*1.75, y, 1.95), (.3, .24), (.3, .2), ochre, .02)
    for y in (-2.8, -1.6):
        for k in sides:
            fk.sk.tube([(k*1.15, y, .5), (k*1.5, y, .5)], .5, dark, 12)
    bar((0, 5.4, .6), (0, 6.7, .5), .09, steel, 6)
    block(0, 6.2, 0, .5, .3, .3, steel, hard=False)
    solid(0, 0, .55, 2.6, 10.8, 1.)


@piece('Rack of rescue gear, 4 m: coils, rings and orange floats under a small roof')
def gearrack():
    for x in (-1.9, 0, 1.9):
        block(x, 0, -.4, 2.5, .14, .14, blue)
    for z in (1.1, 2.1):
        box(0, 0, z, 3.9, .08, .1, blue)
    boom((-2.2, -.1, 2.6), (2.2, -.1, 2.6), (1.3, .1), (1.3, .1), ivory, .02)
    solid(0, 0, 1.1, 3.9, .4, 2.2)
    for i in range(5):
        coil(-1.6+i*.8, .02, 2.05, .4, 0, (rope, orange, ivory, rope, orange)[i])
        coil(-1.6+i*.8, -.02, 2.05, .4, 180, (orange, rope, rope, ivory, rope)[i])
    for i, x in enumerate((-1.5, -.5, .6, 1.5)):
        lathe(x, .42, [(0, .0), (.3, .1), (.38, .38), (.3, .66), (.08, .76), (.08, .86)], (orange, orange, ivory, orange)[i], 10)
    with fine():
        for x in (-.95, .95):
            pts = [(x+.36*math.sin(math.tau*i/12), .14, .75+.36*math.cos(math.tau*i/12)+.2) for i in range(13)]
            for i, (a, b) in enumerate(zip(pts, pts[1:])):
                bar(a, b, .08, (orange, orange, white)[i % 3], 5)


@piece('Fuel store, 31 x 14 m: two domed tanks in their bund, a platform with the valves between them, a flight up to it')
def fueltanks():
    fk.footing(-15.6, -7, 15.6, 7, grit, deck, deep=1.2, lip=.1)
    for x0, y0, x1, y1 in ((-15.6, 6.7, -1.3, 7), (1.3, 6.7, 15.6, 7), (-15.6, -7, -1.3, -6.7), (1.3, -7, 15.6, -6.7), (-15.6, -6.7, -15.3, 6.7), (15.3, -6.7, 15.6, 6.7)):
        block((x0+x1)/2, (y0+y1)/2, .0, 1.05, x1-x0, y1-y0, stone)
    R = 5.3
    for s in sides:
        X = s*8.4
        lathe(X, 0, [(R+.3, .05), (R+.3, .6), (R, .6), (R, 7)], ivory, 24)
        lathe(X, 0, [(R, 7), (R*.8, 7.9), (R*.45, 8.5), (0, 8.7)], ivory, 24)
        lathe(X, 0, [(R+.03, 4.9), (R+.03, 5.8)], blue, 24)
        fk.disc_solid(X, 0, R+.1, 0, 7.2, 12)
        with fine():
            for z in (2.2, 3.8, 6.6):
                lathe(X, 0, [(R+.05, z), (R+.05, z+.12)], steel, 24, False)
            lathe(X, 0, [(.5, 8.6), (.5, 9.1), (.7, 9.1), (0, 9.3)], ochre, 10, False)
            for i in range(22):
                box(X-s*.0+R*math.sin(s*.9)*1.03, R*math.cos(.9)*1.03, .8+i*.3, .5, .05, .05, ochre, math.degrees(s*.9))
        arch(*off(X, 0, 0, 0, R+.06), 3.2, 1.1, 0, blue)
        pipe([(s*3.1, -2.4, .9), (s*.9, -2.4, .9), (s*.9, -2.4, 4.6)], .2, rust, 8)
        pipe([(s*3.1, 1.2, .7), (s*1.7, 1.2, .7), (s*1.7, 7.6, .7), (s*1.7, 7.6, -.4)], .17, white_pipe, 8)
    P = 3.9
    slab(-2.6, -5.4, 2.6, 6.2-(P-.05)/SL, P, grate, .18, steel)
    e = 6.2-(P-.05)/SL
    stairs(0, 6.2, .05, P, 180, steel, hand=ochre, step=grate)
    rail([(-.95, e), (-2.5, e), (-2.5, -5.3), (2.5, -5.3), (2.5, e), (.95, e)], P, ochre)
    for x in (-2.3, 2.3):
        for y in (-5, e-.3):
            block(x, y, 0, P-.18, .22, .22, steel)
    with fine():
        for s in sides:
            city_wheel(s*.9, -2.4, P+1.1, .36, orange)
    case(1.6, -4.4, P, 1.2, 1, 1.1, blue)
    lamps(0, -5.05, P+1.2, 0, .5, .6)
    point('work.1', 0, -1.4, P, 180)
    point('work.2', 0, 7.9, 0, 180)


@piece('Freight yard, 23 x 23 m: two truck lanes along +Y between stacks of containers, a cobalt gantry over them with a box on its hook')
def freightyard():
    fk.footing(-11.5, -11.5, 11.5, 11.5, grit, tar, deep=1, lip=.06)
    def box_(x, y, z, c, turn=90):
        px, py = x, y
        box(px, py, z+1.36, 2.4, 5.9, 2.4, c, bevel=.04)
        with fine():
            for i in sides:
                for k in sides:
                    box(px+i*1.18, py+k*2.95, z+1.35, .16, .16, 2.6, steel)
            for q in (.12, 2.6):
                for i in sides:
                    box(px+i*1.18, py, z+q, .16, 6, .16, steel)
            for i in range(8):
                for k in sides:
                    box(px+k*1.21, py-2.5+i*.71, z+1.36, .06, .28, 2.2, c)
        solid(px, py, z+1.33, 2.5, 6, 2.66)
    for x, y, z, c in ((-9, 7.2, 0, blue), (-9, 7.2, 2.68, ivory), (-9, -7.4, 0, ivory), (-9, -.9, 0, orange), (0, 7.6, 0, ivory), (0, -7.6, 0, blue), (0, -7.6, 2.68, blue),
                       (9, 7.6, 0, blue), (9, 1.2, 0, ivory), (9, 1.2, 2.68, blue), (9, -7.4, 0, blue), (9, -7.4, 2.68, orange)):
        box_(x, y, z+.06, c)
    # The gantry on its rails.
    for s in sides:
        box(s*11, 0, .12, .3, 22.8, .14, steel)
        for k in sides:
            boom((s*11, k*2.6, .5), (s*11, k*.9, 8.2), (.5, .6), (.5, .5), blue)
            solid(s*11, k*1.8, 4.2, .5, .6, 7.6, 0, k*12)
            box(s*11, k*2.6, .35, .7, 1.3, .5, ochre)
        box(s*11, 0, 3.4, .3, 3.6, .3, blue)
        lamps(s*10, 0, 9.35, 90, .45, .6)
    for k in sides:
        box(0, k*.9, 8.7, 23, .5, 1.1, blue, bevel=.05)
        letters('DAVIT', -5, k*1.16, 8.4, .7, 90-90*k, white)
    box(4.5, 0, 9.5, 2.2, 2.4, .7, ochre, bevel=.05)
    with fine():
        for a in sides:
            for b in sides:
                bar((4.5+a*.9, b*.5, 9.2), (4.5+a*1.1, b*2.2, 7.9), .035, dark, 4)
    box_(4.5, 0, 5.1, ivory)
    box(-8.6, 0, 7.3, 1.5, 1.8, 1.8, ivory, bevel=.06)
    for k in sides:
        pane(-8.6, k*.9, 7.4, 1.2, 1, 90-90*k, clear)
    case(0, -2.6, .06, 1.5, 1.2, 1.1, orange)
    med(0, 3.4, .06)
    for i, (x, y) in enumerate(((-.8, .8), (.8, .8), (-.8, -1), (9, -2.6))):
        pallet_spot(i+1, x, y, .06)
    with fine():
        for x in (-7.4, -1.6, 1.6, 7.4):
            box(x, 0, .07, .12, 22, .012, ochre)
    point('door', -4.5, 11, .06)
    point('door.2', 4.5, -11, .06, 180)
    point('bay', -4.5, 0, .06)
    point('bay.2', 4.5, -1, .06)
    point('work.1', -1.8, -.2, .06, 90)
    point('post.1', 1.9, 10, .06)


@piece('Crew house, 20 x 17 m: the mess under an awning, a kitchen, bunks in the wing, the radio room, a flight to the roof')
def crewhouse():
    H, Z = 4.5, 4.8
    fk.footing(-10, -8.5, 10, 1.5, grit, indoor, lip=.35)
    fk.footing(-10, 1.5, -.4, 8.5, grit, indoor, lip=.35)
    hall(0, -3.5, 20, 10, 0, H, stone, lining,
         n=[door(-5.2, 2, leaf=None), door(4, 1.8, leaf=blue), window(7.6, 2.6, 1.4, 1, pane=clear, bars=1), window(1.2, 1.8, 1.2, 1.1)],
         s=[door(-1.6, leaf=blue), window(-6.6, 3, 1.2, 1.4), window(5, 3, 1.2, 1.4)], e=[window(-1.2, 3, 1.3, 1.2)], w_=[window(0, 3, 1.2, 1.3)])
    hall(-5.2, 5., 9.6, 7, 0, H, stone, lining, n=[window(0, 4, 1.4, 1, pane=clear, bars=2)], e=[door(-.6, leaf=blue)], w_=[door(1, leaf=blue)], skip='s')
    crown_wall(20, 10, Z, 1.05, .5, y=-3.5, gaps=[('n', -9.9, -.7), ('e', -7.9, -6.1)])
    slab(-10, 1.5, -.4, 8.5, Z, deck, .3, lining, stone)
    cope(-10, 1.5, -.4, 8.5, Z, h=1.05, over=.5, gaps=[('s', -10, -.4)])
    for x in (-9.4, -5.2, -1):
        pier(x, 8.5, -1.5, Z-.1, 0, 1.1, 1.3)
    for x in (-9.4, 1.4, 9.4):
        pier(x, -8.5, -1.5, Z-.1, 180, 1.1, 1.2)
    for y in (-8,):
        pier(10, y, -1.5, Z-.1, 90, 1.1, 1.2)
    for y in (-8, 3, 7.9):
        pier(-10, y, -1.5, Z-.1, 270, 1.1, 1.2)
    lintel(4, 1.5, 2.9, 3, 0, .6, 1)
    awning(4.6, 1.5, 3.4, 9, 4.2, 0, canvas, .8)
    letters('MESS', 7.8, 1.53, 3.4, .6, 0, blue)
    # The mess and the kitchen behind its counter.
    for x, y in ((6.6, -1.4), (6.6, -4)):
        fc.table(x, y, .08, 2.4, 1)
    fc.table(2.6, 4.4, 0, 2.2, 1)
    fc.table(6.8, 4.4, 0, 2.2, 1)
    fk.wall((1.2, -8.1), (1.2, 1.1), .08, H-.1, lining, openings=[door(-2.4, 1.6), window(1.6, 2.4, 1.3, 1.1)], t=.25)
    block(4.6, -6.2, .08, 1.1, 5, .7, steel, bevel=.03)
    with fine():
        for i in range(5):
            lathe(2.8+i*.8, -6.2, [(.16, 1.1), (.2, 1.4), (0, 1.42)], (ivory, orange, blue)[i % 3], 8)
    box(5.4, -7.8, 1, 5.6, .7, 1.8, ivory, bevel=.04)
    solid(5.4, -7.8, 1, 5.6, .7, 1.8)
    rack(9.4, -5.4, .08, 270, 2, seed=4)
    # Radio, and a store between.
    fk.wall((-3.6, -8.1), (-3.6, 1.1), .08, H-.1, lining, openings=[door(2.6, 1.6)], t=.25)
    desk(-7.4, -7.6, .08, 180, 3)
    desk(-9.2, -4.2, .08, 270, 2.4)
    lockers(-.8, .8, .08, 180, 4)
    case(-1.2, -2.8, .08, 1.2, 1.4, 1.9, blue)
    case(-6.2, -2.4, .08, 1.4, 1.2, 1.1, ochre)
    for x in (-7.2, -5.6, -4, -2.4):
        cot(x, 7., .08, 0, (canvas, orange)[x == -5.6])
    lockers(-9.6, 3.6, .08, 90, 3)
    case(-5, 3, .08, 1.6, 1, 1.1, ivory)
    strips([(6.5, -1), (6.5, -5), (-7, -5), (-1, -4), (-5, 5)], H-.05)
    # Up on the outside of the east wall.
    hx, hy = stairs(10.95, -6.1+Z/SL, 0, Z, 180, steel, hand=ochre, rails='l', step=grate)
    slab(9.9, hy-1.8, 11.8, hy, Z, grate, .16, steel)
    rail([(11.75, hy), (11.75, hy-1.75), (10.4, hy-1.75)], Z, ochre)
    block(11.6, hy-1.6, -1.5, Z-.16, .18, .18, steel)
    vent(-6, -4, Z, 2.4, 2, 1.2)
    vent(5.6, -7, Z, 1.6, 1.4, 1.8)
    with fine():
        lathe(8, -7.4, [(.3, Z), (.3, Z+2.4), (.42, Z+2.4), (.42, Z+2.7), (0, Z+2.8)], steel, 10, False)
    mast(-8.6, -7, Z, 7.5)
    box(1.6, -4.6, Z+.4, 5, 3, .12, glass, tilt=14)
    solid(1.6, -4.6, Z+.4, 5, 3, .8)
    # Behind: a line of washing; in front: beds with greens.
    bed(8.4, 6.4, 9.9, 8.4, 0, seed=3)
    bed(1., 6.8, 5., 8.2, 0, seed=8)
    point('door', 4, 1.2, .08)
    point('door.2', -1.6, -8.2, .08, 180)
    point('door.3', -.7, 4.4, .08, 90)
    point('door.4', -9.7, 6, .08, 270)
    point('work.1', 4.6, -7.1, .08, 0)
    point('work.2', -7.4, -6.6, .08, 180)
    point('spawn', -5, 4.6, .08)
    point('roof', 3, -1, Z)


@piece('Guard rail of a road, 8 m, with reflectors; the road is to +Y')
def guardrail():
    for x in (-3, -1, 1, 3):
        block(x, -.06, -.6, .82, .14, .2, steel, hard=False)
    for z, d in ((.5, .1), (.62, .04), (.74, .1)):
        box(0, .06+d/2, z, 8, .06+d, .12, ivory)
    solid(0, 0, .5, 8, .3, .9)
    with fine():
        for x in (-3.8, 0, 3.8):
            box(x, .04, .98, .16, .12, .5, white)
            box(x, .11, 1.08, .1, .03, .16, orange)


@piece('Way sign at Davit')
def sign_davit():
    _sign((('HAVEN LOCK', 1), ('BREAKERS', -1), ('RIME BAY', -1), ('BELL SOUND', -1)))


# ==== C9 Breakers: twin pylons on the Reed Gate road, a relay under its globe, a sea wall ====================

@piece('Twin pylons of Breakers, 38 m over all, 17 m high: the road passes between them under a covered beam one walks on; a double flight up behind each, a guard room in the foot')
def pylongate():
    F, H = 7.4, 13.4
    for s in sides:
        X = s*14
        fk.footing(X-4.6, -4.6, X+4.6, 4.6, grit, indoor, lip=.3)
        out = [door(-2.6, 1.6, leaf=blue)]
        hall(X, 0, 9.2, 9.2, 0, 3.6, stone, lining, n=[window(0, 2.4, .8, 1.5)], s=[door(-s*2.2, leaf=blue)],
             e=out if s < 0 else [window(1.4, 2, .8, 1.5)], w_=out if s > 0 else [window(1.4, 2, .8, 1.5)])
        slab(X-4.6, -4.6, X+4.6, 4.6, 3.9, deck, .3, lining, stone)
        cope(X-4.6, -4.6, X+4.6, 4.6, 3.9, h=.5, over=.35)
        for a in sides:
            for b in sides:
                pier(X+a*3.9, b*4.6, -1.5, 3.8, 90-90*b, 1.3, 1.2)
        # The shaft: cobalt, lit head on a steel neck.
        tier(X, 0, 3.9, H, 6, 6, 4.4, 4.4, blue, bevel=.14)
        for k in sides:
            box(X, k*2.62, 7.6, 1.5, .3, 5.2, steel, tilt=4.8*k)
            arch(X, k*2.42, 11.6, .8, 90-90*k)
        tier(X, 0, H, H+.4, 3.9, 3.9, 3.9, 3.9, steel)
        tier(X, 0, H+.4, H+2.7, 4.7, 4.7, 4.3, 4.3, blue, bevel=.12)
        for k in range(4):
            for q in sides:
                px, py = off(X, 0, 90*k, q*1.02, 2.28)
                box(px, py, H+1.5, 1.35, .24, 1.3, amber, 90*k)
        box(X, 0, H+2.8, 4.7, 4.7, .24, steel, bevel=.05)
        with fine():
            bar((X+1, 1, H+2.8), (X+1, 1, H+6.4), .05, steel, 5)
            bar((X-1.2, -.8, H+2.8), (X-1.2, -.8, H+5), .04, steel, 5)
        # Round it at the height of the beam, on its land side, and the flight down.
        x0, x1 = sorted((s*9.6, s*11.4))
        slab(x0, -5.4, x1, 1.6, F, grate, .24, steel)
        x0, x1 = sorted((s*11.4, s*16.4))
        slab(x0, -5.4, x1, -2.2, F, grate, .24, steel)
        rail([(s*16.35, -5.35), (s*16.35, -2.6)], F, ochre)
        rail([(s*9.65, -1.6), (s*9.65, -5.35), (s*14.4, -5.35)], F, ochre)
        for x in (s*10, s*16):
            bar((x, -5., F-.3), (x, -4.4, 3.9), .12, steel, 5)
        ax, ay = stairs(s*13.5, -5.7, 0, F/2, 180, steel, w=1.5, hand=ochre, step=grate)
        x0, x1 = sorted((s*12.6, s*16.3))
        slab(x0, ay-1.7, x1, ay, F/2, grate, .16, steel)
        rail([(s*12.65, ay), (s*12.65, ay-1.65), (s*16.25, ay-1.65), (s*16.25, ay)], F/2, ochre)
        stairs(s*15.4, ay, F/2, F, 0, steel, w=1.5, hand=ochre, step=grate)
        for x in (s*12.8, s*16.1):
            block(x, ay-1.4, -1.5, F/2-.16, .2, .2, steel)
        banner(X-s*3.0, 4.62, 3.5, 0, 1.2, 2.9)
        block(s*8.6, 3.4, -.5, 1.1, .4, .4, ochre)
        block(s*8.6, -3.4, -.5, 1.1, .4, .4, ochre)
        desk(X+s*1.6, 2.9, .08, 0, 2.2)
        lockers(X+s*3.9, -1.6, .08, 270 if s > 0 else 90, 3)
        strips([(X, 0)], 3.55)
        point('door' if s > 0 else 'door.2', X-s*2.2, -4.3, .08, 180)
        point('door.3' if s > 0 else 'door.4', s*9.7, -2.6, .08, 270 if s > 0 else 90)
        point('post.1' if s > 0 else 'post.2', s*7.9, 5, 0)
    # The beam: a box of ivory concrete, its floor F, breast walls, a roof of plate over the middle.
    for k in sides:
        boom((-11.6, k*1.5, F-.65), (11.6, k*1.5, F-.65), (.4, 2.), (.4, 2.), ivory)
        box(0, k*1.5, F+.55, 19.2, .3, 1.1, ivory, bevel=.05)
        solid(0, k*1.5, F-.1, 19.2, .36, 2.4)
        box(0, k*1.72, F-.7, 17, .1, .5, blue)
    slab(-9.7, -1.5, 9.7, 1.5, F, grate, .24, steel)
    letters('BREAKERS', 0, 1.78, F-.92, .44, 0, white)
    for x in (-5, -1.7, 1.7, 5):
        for k in sides:
            block(x, k*1.5, F+1, F+2.5, .16, .16, steel)
    slab(-5.6, -1.9, 5.6, 1.9, F+2.7, ivory, .2, steel)
    with fine():
        for x in (-3.4, 0, 3.4):
            box(x, 0, F-1.7, 1.5, .5, .1, warm)
            box(x, 0, F+2.46, 1.4, .2, .08, warm)
    case(-3, -.9, F, 1.6, .7, 1.1, blue)
    case(4.4, .9, F, 1.6, .7, 1.1, orange)
    point('roof', 0, 0, F)
    point('post.3', -7.4, .6, F)


@piece('Relay of Breakers, 22 m across, 17 m high: eight battered sides, the relay racks in the hall below, a ring of raked glass above them, over all the white globe; a terrace round it with a flight on each side')
def relay():
    F, T = 4.8, 8.9
    c = 4.56
    O = [(c, -11), (11, -c), (11, c), (c, 11), (-c, 11), (-11, c), (-11, -c), (-c, -11)]   # anticlockwise from above
    prism([(p[0]*1.03, p[1]*1.03) for p in O], -1.5, .08, grit, top=indoor)
    floor_solids(O, -1.5, .08, 1.6)
    gapof = {7: [door(0, 1.8, leaf=blue)], 3: [door(0, 3, 3.2)], 0: [window(0, 3, 1.1, 1.6)], 2: [window(0, 3, 1.1, 1.6)], 4: [window(0, 3, 1.1, 1.6)], 6: [window(0, 3, 1.1, 1.6)],
             1: [door(-2.4, 1.6, leaf=blue)], 5: [door(2.4, 1.6, leaf=blue)]}
    for i in range(8):
        a, b = O[i], O[(i+1) % 8]
        fk.wall(a, b, .0, F-.35, stone, lining, openings=gapof.get(i, ()), t=.45)
        m = Vector(((a[0]+b[0])/2, (a[1]+b[1])/2, 0))
        t = math.degrees(math.atan2(a[0], a[1]))
        pier(a[0]*.985, a[1]*.985, -1.5, F-.2, t, 1.3, 1.6)
    hole = (-2.7, -6.5, 2.04, -4.7)
    roof_with_hole([(4.56, -11), (11, -4.56), (11, 4.56), (4.56, 11), (-4.56, 11), (-11, 4.56), (-11, -4.56), (-4.56, -11)], hole, F-.35, F, deck, lining)
    rim(O, F, 1.05, .5, ivory, gaps=(1, 5))
    rim([(p[0]*1.005, p[1]*1.005) for p in O], F-.62, .3, .55, blue)
    for s in sides:                                      # the two sides with the flights: a parapet with a gap
        block(s*10.8, 1.1, F-.3, F+1.05, .5, 6.9, ivory)
        block(s*10.8, -4.5, F-.3, F+1.05, .5, .5, ivory)
        hx, hy = stairs(s*12.1, -2.5+F/SL, 0, F, 180, steel, hand=ochre, rails='l' if s > 0 else 'r', step=grate)
        x0, x1 = sorted((s*10.9, s*13))
        slab(x0, hy-1.7, x1, hy, F, grate, .16, steel)
        rail([(s*12.95, hy), (s*12.95, hy-1.65), (s*11.3, hy-1.65)], F, ochre)
        block(s*12.8, hy-1.5, -1.5, F-.16, .18, .18, steel)
    # Above: the ring of glass, doors to the terrace before and behind.
    r, d = 7.4, 3.07
    P = [(d, -r), (r, -d), (r, d), (d, r), (-d, r), (-r, d), (-r, -d), (-d, -r)]
    for i in range(8):
        a, b = P[i], P[(i+1) % 8]
        if i in (3, 7):
            fk.wall(a, b, F, T-F-.35, ivory, lining, openings=[door(-1.4 if i == 3 else 1.4, 1.6)], t=.35)
        else:
            fk.wall(a, b, F, 1.05, ivory, lining, t=.35)
            raked(a, b, F+1.05, T-.4, .55, 1.5)
    Q = [(p[0]*1.1, p[1]*1.1) for p in P]
    prism(Q, T-.4, T, lining, top=deck)
    floor_solids(sorted_ring(Q), T-.4, T, 1.2)
    rim(Q, T, .8, .5, ivory)
    rim([(p[0]*1.003, p[1]*1.003) for p in Q], T-.42, .3, .5, blue)
    parapet(-2.9, -6.7, 2.2, -4.5, F, stone, 1, .2, gaps=[('e', -6.5, -4.7)])
    # The globe on its collar.
    lathe(0, 0, [(5.2, T), (5.2, T+.7), (4.6, T+1.1), (3.9, T+1.1)], steel, 24, False)
    lathe(0, 0, [(4.9, T+.02), (4.9, T+.72)], blue, 24, False)
    import bmesh as bm_
    b = bm_.new()
    bm_.ops.create_icosphere(b, subdivisions=3, radius=4.7)
    m = Vector((0, 0, T+3.8))
    for f in b.faces:
        if f.calc_center_median().z > -3.1:
            face([v.co+m for v in f.verts], white_pipe, f.normal)
    b.free()
    b = bm_.new()
    bm_.ops.create_icosphere(b, subdivisions=2, radius=4.7)
    with fine():
        for e in b.edges:
            p, q = e.verts[0].co, e.verts[1].co
            if min(p.z, q.z) > -2.9:
                k = ((p+q)/2).normalized()*4.7
                bar(p*1.002+m, k*1.002+m, .04, steel, 3)
                bar(k*1.002+m, q*1.002+m, .04, steel, 3)
    b.free()
    fk.disc_solid(0, 0, 4.4, T, T+7.2, 10)
    solid(0, 0, T+7.8, 4, 4, 1.2)
    box(0, 0, T+8.6, .4, .4, .5, amber)
    for x, y, h in ((6, -4.4, 6.5), (-6.2, -4, 5.2)):
        mast(x, y, T, h, dish=x > 0)
    # Below: a ring of racks round the core, benches, the flight.
    def cabinet(x, y, turn, n=4):
        w = n*.9
        box(x, y, 1.18, w, .9, 2.2, steel, turn, bevel=.03)
        solid(x, y, 1.18, w, .9, 2.2, turn)
        with fine():
            for i in range(n):
                for k in sides:
                    px, py = off(x, y, turn, (i-(n-1)/2)*.9, k*.46)
                    box(px, py, 1.6, .7, .03, 1., dark, turn)
                    for j in range(3):
                        box(px, py, 1.3+j*.3, .5, .05, .05, (screen, amber, chill)[(i+j) % 3], turn)
    lathe(0, 0, [(.9, .08), (.9, F-.35)], blue, 12, False)
    fk.disc_solid(0, 0, .9, 0, F-.35, 6)
    for x, y, t, n in ((-5.2, 2.6, 90, 4), (5.2, 2.6, 90, 4), (3.6, -3.2, 0, 3), (-7.6, -2.4, 90, 3), (7.8, -3.6, 90, 3), (0, 7.4, 0, 3), (-3.2, 5.4, 45, 2), (3.4, 5.8, 315, 2)):
        cabinet(x, y, t, n)
    stairs(-5.1, -5.6, fk.FLOOR, F, 90, steel, hand=ochre, step=grate)
    desk(-8.8, 3, .08, 270, 2.4)
    desk(8.9, 2.6, .08, 90, 2.4)
    case(-1.8, 2.8, .08, 1.3, 1.1, 1.1, ivory)
    case(2.2, 2.2, .08, 1.1, 1.3, 1.1, orange)
    pallet_spot(1, -7.2, 6)
    pallet_spot(2, 7.2, 6)
    strips([(-7, 5), (7, 5), (0, 4.6), (-2.6, -1), (2.8, -.6), (-7, -6), (7, -6)], F-.4)
    # The watch.
    for a in (45, 135, 225, 315):
        px, py = off(0, 0, a, 0, 6.2)
        desk(px, py, F, a, 2.4)
    for s in sides:
        desk(s*6.5, 0, F, 90*s, 2.6)
    fc.table(0, 2, F, 2.4, 1.4)
    with fine():
        box(0, 2, F+.8, 2, 1.1, .04, screen)
    case(-3.8, -1.4, F, 1.2, 1.4, 2, steel)
    case(3.6, -2.2, F, 1.4, 1.1, 1.1, blue)
    strips([(0, 4), (-4, 1), (4, 1), (0, -2.4)], T-.42)
    # Before it: lamps and banners at the way in.
    lintel(0, 11, 3.3, 4.6, 0, .8, 1.4)
    letters('RELAY', 0, 12.44, 3.5, .55, 0, white)
    for s in sides:
        tier(s*3.4, 11.6, -1.5, F+1.6, 1.7, 2.2, 1.3, 1.2, stone, bevel=.08)
        lamps(s*3.4, 11.5, F+1.6, 0, .65, .7)
        px, py = off(0, 0, s*45, 0, 11.12)
        banner(px, py, F-.5, s*45, 1.4, 3.6)
    point('door', 0, 10.7, .08)
    point('door.2', 0, -10.7, .08, 180)
    point('door.3', 10.7, -2.4, .08, 90)
    point('door.4', -10.7, -2.4, .08, 270)
    point('capture', 0, -2.6, .08)
    point('work.1', -7.8, 3, .08, 270)
    point('work.2', 7.9, 2.6, .08, 90)
    point('work.3', 5.4, 0, F, 90)
    point('work.4', -5.4, 0, F, 270)
    point('post.1', 5.4, 13)
    point('post.2', -6, 8, F, 330)
    point('spawn', -8.6, -5.6, .08)
    point('roof', 0, 9.4, F)


def sorted_ring(points):
    """The same outline, for floor_solids."""
    return list(points)


def _seawall(w, gap=None):
    """The wall to the sea: a walk 3 m wide behind a breast wall; the face curls out at its head. gap: (from, to) along X without the breast wall."""
    face_ = [(3.4, -8), (1.6, -3.4), (.9, -1.4), (.62, -.2), (.75, .55), (1.05, 1.05), (.95, 1.3), (.1, 1.3), (.0, .2)]
    parts = [(-w/2, w/2)] if not gap else [(-w/2, gap[0]), (gap[1], w/2)]
    low = [(3.4, -8), (1.6, -3.4), (.9, -1.4), (.62, -.2), (.62, .05), (0, .05)]
    for lo, hi, prof in [(a, b, face_) for a, b in parts]+([(gap[0], gap[1], low)] if gap else []):
        n = len(prof)
        pts = [(x, y, z) for x in (lo, hi) for y, z in prof]
        fk.shape(pts, [tuple(range(n)), tuple(range(n, 2*n))]+[(i, i+1, i+1+n, i+n) for i in range(n-1)], stone)
        if prof is face_:
            solid((lo+hi)/2, .5, .6, hi-lo, .95, 1.5)
            with fine():
                rail([(lo+.1, .5), (hi-.1, .5)], 1.3, blue, h=.5, every=2, hard=False)
    solid(0, 1.2, -4.1, w, 2.4, 8)
    slab(-w/2, -3, w/2, .05, .06, flags, .5, stone, stone)
    solid(0, -1.5, -2, w, 3, 4)
    for x in [w*(i+.5)/round(w/4)-w/2 for i in range(round(w/4))]:
        if gap and gap[0]-.6 < x < gap[1]+.6:
            continue
        fk.shape([(x+a, y, z) for a in (-.45, .45) for y, z in ((4, -8), (2.1, -3.4), (1.35, -1.2), (.7, -.4), (.7, -8))],
                 [(0, 1, 2, 3, 4), (5, 6, 7, 8, 9), (0, 1, 6, 5), (1, 2, 7, 6), (2, 3, 8, 7), (3, 4, 9, 8), (4, 0, 5, 9)], stone)
        with fine():
            box(x, .02, .62, .5, .1, .2, amber if round(x) % 3 == 0 else steel)


@piece('Sea wall, 12 m: its face to +Y curls out over the water 3 m below; behind the breast wall a walk')
def seawall():
    _seawall(12)


@piece('Sea wall, 12 m, with a gap and steps down to a landing just over the water')
def seawall_steps():
    _seawall(12, (-1.1, 1.1))
    slab(-1.6, .0, 1.6, 2.6, .06, flags, .4, stone, stone)
    rail([(1.55, .9), (1.55, 2.55), (-1.5, 2.55)], .06, blue)
    hx, hy = 1.6-3.2-2.5/SL, 1.75
    stairs(hx, 1.75, -2.44, .06, 90, stone, w=1.5, hand=blue, rails='r', shut=True)
    slab(hx-3, .9, hx+.05, 4.4, -2.44, flags, .5, stone, stone)
    solid(hx-1.5, 2.6, -5, 3, 3.4, 4.6)
    tier(hx-1.5, 2.7, -8, -2.9, 4.2, 4.6, 3, 3.4, stone, hard=False)
    for y in (1.4, 4.1):
        block(hx-2.7, y, -2.5, -1.7, .3, .3, ochre)


@piece('Bulwark, 12 m: a breast wall 2.4 m high with a cobalt cap, a step to fire from behind it, rock against its face (+Y)')
def bulwark():
    _bulwark(12)


@piece('Bulwark, 6 m')
def bulwark_6():
    _bulwark(6)


def _bulwark(w, seed=0):
    tier(0, 0, -1.5, 2.2, w, 1.7, w, .8, stone, dy=-.2, hard=False)
    solid(0, 0, .5, w, 1.2, 4)
    box(0, -.2, 2.32, w, 1.05, .26, blue, bevel=.05)
    solid(0, -.2, 2.3, w, 1., .3)
    block(0, -1.35, -1, .95, w, 1.4, stone)
    with fine():
        for i in range(round(w/3)):
            box(-w/2+1.5+i*3, -.66, 1.6, .5, .12, .18, amber if i % 2 else steel)
    n = round(w/3)
    for i in range(n):
        x = -w/2+w*(i+.5)/n
        r = 1.+.35*((i*7+3) % 4)/3
        tier(x, 1.5+.2*(i % 2), -1.2, .5+.45*((i*5) % 3), r*2, r*1.8, r*1.1, r*.9, rock, turn=(i*41) % 60, bevel=.16)
        bush(x+1.3, 2.1, -.05, .5, ('heather', 'grass', 'small')[i % 3], i)


@piece('End of a bulwark beside a way in: a pillar with a lamp and a banner')
def bulwark_end():
    tier(0, -.3, -1.5, 3.4, 2.6, 2.8, 1.9, 1.9, stone, bevel=.1)
    box(0, -.3, 3.5, 2.2, 2.2, .24, blue, bevel=.05)
    solid(0, -.3, 3.4, 2, 2, .5)
    box(0, -.3, 4.1, .9, .9, 1., amber)
    box(0, -.3, 4.7, 1.2, 1.2, .2, steel, bevel=.04)
    banner(0, 1.0, 3.2, 0, 1.1, 2.6)


@piece('Corner of a bulwark, 3 x 3 m')
def bulwark_corner():
    tier(0, 0, -1.5, 2.7, 3.6, 3.6, 2.6, 2.6, stone, bevel=.12)
    box(0, 0, 2.8, 2.9, 2.9, .26, blue, bevel=.05)
    solid(0, 0, 2.8, 2.7, 2.7, .3)


@piece('Breakwater blocks, a heap 9 m across: concrete with four feet, half in the water')
def tetrapods():
    import random
    rng = random.Random(9)
    for x, y, z, s in ((0, 0, .5, 1.25), (2.6, .7, .1, 1.15), (-2.7, .4, .2, 1.2), (1.2, 2.4, -.1, 1.1), (-1.5, 2.5, -.2, 1.1), (1.3, -2.1, .6, 1.1), (-1.3, -2.2, .5, 1.15), (.2, .4, 1.9, 1.05), (3.6, -1.7, .2, 1), (-3.8, -1.6, .3, 1), (3.7, 2.7, -.5, 1), (-3.9, 2.4, -.5, 1)):
        a = rng.uniform(0, 360)
        R = fk._turned(a, rng.uniform(-25, 25), rng.uniform(-25, 25))
        o = Vector((x, y, z))
        for v in ((0, 0, 1), (.943, 0, -.333), (-.471, .816, -.333), (-.471, -.816, -.333)):
            d = R @ Vector(v)
            q = d.orthogonal().normalized()
            w = d.cross(q)
            rows = [[o+d*k*s+(q*math.cos(math.tau*i/7)+w*math.sin(math.tau*i/7))*r*s for i in range(7)] for k, r in ((0, .52), (1.2, .36))]
            for i in range(7):
                j = (i+1) % 7
                face([rows[0][i], rows[0][j], rows[1][j], rows[1][i]], stone, rows[1][i]+rows[1][j]-o*2-d*2)
            face(rows[1], stone, d)
        solid(*o, 1.5*s, 1.5*s, 1.7*s, a)


foam_soft = paint('Foam', 'cfe3e4', .7, alpha=.26)
foam_thin = paint('Thin foam', 'bcd9dc', .7, alpha=.13)


@piece('Foam on the water before a shore, 12 m: patches, thick at the shore and thin outside')
def surf():
    import random
    rng = random.Random(5)
    for i in range(34):
        q = rng.random()**1.7                              # how far out, most of it lies close by
        x, y = rng.uniform(-6, 6), -.8+3.6*q
        r, n, ph = rng.uniform(.35, .95)*(1-.55*q), 18, rng.random()*6
        z = .03+.0012*i
        p = [(x+1.5*r*(1+.28*math.sin(2*t+ph)+.16*math.sin(5*t+3*ph))*math.cos(t), y+.8*r*(1+.28*math.sin(3*t+ph)+.16*math.sin(4*t+ph))*math.sin(t), z) for t in (math.tau*k/n for k in range(n))]
        face(p, foam_soft if q < .3 and i % 3 else foam_thin, (0, 0, 1))
    solid(0, 2, -1.6, .4, .4, .4)                         # every piece has one; this lies under the water


@piece('Boat shed of Breakers, 22 x 15 m: a truck bay and a boat bay behind a colonnade in cobalt, gear along the walls, a flight to its roof')
def boatshed():
    H, Z = 6.3, 6.6
    plinth(-11, -7.5, 11, 7.5)
    hall(0, -1.5, 22, 12, 0, H, stone, lining, n=[bay(-6, shutter=shut), bay(1.6, shutter=shut), door(7.6, 1.8, leaf=blue)],
         s=[door(7.6, 1.8, leaf=blue), door(-8, 1.6, leaf=blue), window(0, 4, 1.4, 3.4)], e=[window(-2, 3, 1.3, 1.4)], w_=[window(-2, 3, 1.3, 1.4)])
    crown_wall(22, 12, Z, 1.05, .5, y=-1.5, gaps=[('n', -10.8, 10.8), ('w', -6.9, -5.1)])
    # The colonnade: one walks along it, trucks drive under.
    slab(-11, 4.5, 11, 7.8, Z, deck, .34, lining, ivory)
    cope(-11, 4.5, 11, 7.8, Z, h=1.05, over=.5, gaps=[('s', -11, 11)])
    box(0, 8.34, Z-.1, 22.8, .2, .8, blue, bevel=.05)
    letters('SEA RESCUE', 0, 8.46, Z-.36, .6, 0, white)
    for x in (-10.4, -2.2, 5.4, 10.4):
        tier(x, 7.2, -1.5, .8, 1.1, 1.1, .9, .9, stone)
        block(x, 7.2, .8, Z-.3, .55, .55, blue)
        with fine():
            for k in sides:
                if abs(x+k*1.6) < 10.6:
                    bar((x, 7.2, Z-1.8), (x+k*1.5, 7.2, Z-.35), .1, blue, 5)
            box(x, 6.9, 3, .3, .1, .5, amber)
    for x in (-10.6, -2.2, 10.6):
        pier(x, -7.5, -1.5, Z-.1, 180, 1.2, 1.3)
    for s in sides:
        for y in (-7, 1.4):
            if s > 0 or y < 0:
                pier(s*11, y, -1.5, Z-.1, 90*s, 1.2, 1.3)
    fk.wall((5., -7.1), (5., 4.1), .08, H-.1, lining, openings=[door(-2.6, 1.8), window(2, 2.4, 1.3, 1.1)], t=.25)
    lifeboat(1.4, -2.4, .5, 0, s=.72)
    for y in (-4.2, -.8):
        box(1.4, y, .4, 2.4, .3, .7, ochre)
    fk.wall((5.1, -3.4), (10.6, -3.4), .08, H-.1, lining, openings=[door(1.6, 1.4)], t=.2)
    girder((-10.6, -1), (4.8, -1), 5.6)
    bench(-10, -1.9, .08, 90, 1.8)
    rack(-4.4, -7, .08, 0, seed=2)
    case(-2.2, -3.6, .08, 1.2, 1.6, 1.9, ivory)
    case(-9.6, .6, .08, 1.3, 1.3, 1.1, orange)
    for i in range(6):
        coil(-10.55, -5+i*.6, 2.3, .36, 90, (rope, orange, ivory)[i % 3])
        coil(4.8, -6+i*.6, 2.4, .32, 270, (orange, rope)[i % 2])
    pallet_spot(1, -8.6, -3.8)
    pallet_spot(2, -6.4, -5)
    for y in (-6.4, -4.9):
        cot(9.6, y, .08, 90)
    lockers(10.6, .4, .08, 270, 4)
    fc.table(8, 1.2, .08, 2, 1)
    rack(5.5, -1.7, .08, 90, 2., seed=6)
    strips([(-7, -1), (-2, -1), (3, -1), (8, -2)], H-.05, 0, 2.8)
    hx, hy = stairs(-11.95, -5.1+Z/SL, 0, Z, 180, steel, hand=ochre, rails='r', step=grate)
    slab(-12.8, hy-1.8, -10.9, hy, Z, grate, .16, steel)
    rail([(-12.75, hy), (-12.75, hy-1.75), (-11.4, hy-1.75)], Z, ochre)
    block(-12.6, hy-1.6, -1.5, Z-.16, .18, .18, steel)
    vent(-4, -3, Z, 3, 2, 1.2)
    vent(5, -4.6, Z, 2.2, 2.2, 1.4)
    box(2, 2.6, Z+.5, 5, 2.4, 1, ivory, bevel=.1)
    box(2, 2.6, Z+1.02, 4.4, 1.8, .1, lit)
    solid(2, 2.6, Z+.5, 5, 2.4, 1)
    mast(9.4, -6.4, Z, 5)
    point('bay', -6, .4, .08)
    point('door', 7.6, 4.2, .08)
    point('door.2', 7.6, -7.2, .08, 180)
    point('door.3', -8, -7.2, .08, 180)
    point('work.1', -9, -1.9, .08, 270)
    point('work.2', -1, -.6, .08, 90)
    point('spawn', 7.4, -5.4, .08)
    point('roof', -8, 5.8, Z)


@piece('Power yard, 14 x 15 m: two generators and two tanks in a walled court, pipes and a switch house')
def powerblock():
    fk.footing(-7, -7.5, 7, 7.5, grit, deck, lip=.15)
    parts = (((-7, 7.3), (-1.4, 7.3)), ((1.4, 7.3), (7, 7.3)), ((6.8, 7.5), (6.8, -7.5)), ((7, -7.3), (-2.2, -7.3)), ((-4.6, -7.3), (-7, -7.3)), ((-6.8, -7.5), (-6.8, -2)), ((-6.8, .4), (-6.8, 7.5)))
    for (ax, ay), (bx, by) in parts:
        w, d = max(.4, abs(ax-bx)), max(.4, abs(ay-by))
        block((ax+bx)/2, (ay+by)/2, -.4, 2.5, w, d, stone, bevel=.05)
        box((ax+bx)/2, (ay+by)/2, 2.6, w+.16, d+.16, .2, blue)
    for s in sides:
        tier(s*1.95, 7.3, -1, 3.3, 1.3, 1.5, 1., 1., stone, bevel=.06)
        box(s*1.95, 7.3, 3.7, .7, .7, .8, amber)
        box(s*1.95, 7.3, 4.15, .9, .9, .16, steel)
    for x in (-3.9, .2):
        lathe(x, -3.8, [(1.75, .08), (1.75, 5.4), (1.2, 5.9), (0, 6.1)], ivory, 18)
        lathe(x, -3.8, [(1.79, 3.6), (1.79, 4.3)], blue, 18)
        fk.disc_solid(x, -3.8, 1.8, 0, 5.7, 8)
        pipe([(x, -2, .7), (x, 0, .7), (x+1.2, 0, .7), (x+1.2, 1.2, .7)], .16, rust, 8)
    genset(-3, 3, .08, 0, 3.4)
    genset(2.4, 2.6, .08, 0, 3.4)
    hall(4.6, -4.7, 4, 4.8, .08, 2.9, ivory, lining, n=[door(0, 1.6)], w_=[window(0, 1.8, 1, 1.2, pane=clear)], t=.24)
    slab(2.4, -7.2, 6.8, -2.1, 3.2, deck, .24, lining, ivory)
    desk(4.6, -6.4, .08, 180, 2.4)
    with fine():
        for i in range(3):
            for k in sides:
                lathe(3.4+i*1.2, -5.6+k*.9, [(.12, 3.2), (.2, 3.5), (.12, 3.8), (.2, 4.1), (0, 4.3)], ivory, 8, False)
    lamps(-6, 6.5, 2.7, 0, .5, .6)
    case(5.6, 5.6, .08, 1.2, 1.4, 1.1, orange)
    point('door', 0, 7, .08)
    point('door.2', -3.4, -6.9, .08, 180)
    point('door.3', -6.6, -.8, .08, 270)
    point('work.1', 4.6, -5.5, .08, 180)
    point('work.2', 2.4, 4.4, .08, 180)


@piece('Wind sock on its mast, 8 m')
def windsock():
    block(0, 0, -.4, .5, .9, .9, stone)
    lathe(0, 0, [(.08, .4), (.05, 8), (0, 8.1)], steel, 6)
    solid(0, 0, 4, .2, .2, 7.6)
    n = 6
    for i in range(n):
        r0, r1 = .42-.04*i, .42-.04*(i+1)
        a = (.2+.5*i, 0, 7.6-.05*i*i*.6)
        b = (.2+.5*(i+1), 0, 7.6-.05*(i+1)**2*.6)
        for k in range(8):
            t, u = math.tau*k/8, math.tau*(k+1)/8
            p = [(a[0], r0*math.cos(t), a[2]+r0*math.sin(t)), (a[0], r0*math.cos(u), a[2]+r0*math.sin(u)), (b[0], r1*math.cos(u), b[2]+r1*math.sin(u)), (b[0], r1*math.cos(t), b[2]+r1*math.sin(t))]
            for q in sides:
                face(p, (orange, white)[i % 2], (0, q*math.cos((t+u)/2), q*math.sin((t+u)/2)))


@piece('Way sign at Breakers')
def sign_breakers():
    _sign((('REED GATE', 1), ('DAVIT', -1), ('RIME BAY', -1), ('BELL SOUND', -1)))


# ==== C1 Rime Bay: a cold hall under a vault, the ice stair behind it, a town in the snow ====================

snow = paint('Snow', 'e6edf3', .85)
needles = paint('Spruce', '6b8f6c', .9, tex='leaves', span=1.6)
ice = paint('Glacier ice', '7fc3dc', .18, .05, tex='rock', span=5)
ice_white = paint('Cut ice', 'cfe9f2', .25, tex='plaster')
vault_ = paint('Vault plate', 'd9d8d1', .55, .2, tex='ribs')
night = paint('Cold glow', '9fdcf0', .4, light=1.3)


def vault(x0, x1, w, z0, z1, y=0., n=10, out=vault_, inn=lining, over=.5, t=.3, ribs=0., cap=None, axis='x'):
    """A barrel roof along X from x0 to x1, w wide, from eaves at z0 to a crown at z1. cap: snow on its crown."""
    h = z1-z0
    R = (w*w/4+h*h)/(2*h)
    a = math.asin(w/2/R)
    zc = z1-R
    def at(q, r):
        return y+r*math.sin(q), zc+r*math.cos(q)
    q = [-a-over/R+(2*a+2*over/R)*i/n for i in range(n+1)]
    for i in range(n):
        (ya, za), (yb, zb) = at(q[i], R), at(q[i+1], R)
        (yc, z_c), (yd, zd) = at(q[i], R-t), at(q[i+1], R-t)
        m = (q[i]+q[i+1])/2
        o = Vector((0, math.sin(m), math.cos(m)))
        face([(x0-over, ya, za), (x1+over, ya, za), (x1+over, yb, zb), (x0-over, yb, zb)], out, o)
        face([(x0-over, yc, z_c), (x1+over, yc, z_c), (x1+over, yd, zd), (x0-over, yd, zd)], inn, -o)
        for x, k in ((x0-over, -1), (x1+over, 1)):
            face([(x, ya, za), (x, yb, zb), (x, yd, zd), (x, yc, z_c)], blue, (k, 0, 0))
        solid((x0+x1)/2, (ya+yb+yc+yd)/4, (za+zb+z_c+zd)/4, x1-x0+2*over, math.hypot(yb-ya, zb-za)+.1, t, 0, math.degrees(math.atan2(zb-za, yb-ya)))
    for k, p in ((-1, q[0]), (1, q[-1])):
        (ya, za), (yc, z_c) = at(p, R), at(p, R-t)
        face([(x0-over, ya, za), (x1+over, ya, za), (x1+over, yc, z_c), (x0-over, yc, z_c)], blue, (0, k, -.4))
    if ribs:
        with fine():
            for i in range(round((x1-x0)/ribs)+1):
                x = x0+(x1-x0)*i/round((x1-x0)/ribs)
                for j in range(n):
                    (ya, za), (yb, zb) = at(q[j], R+.05), at(q[j+1], R+.05)
                    bar((x, ya, za), (x, yb, zb), .1, ivory, 4)
    if cap:
        import random
        rng = random.Random(round(x0*7+w))
        m = max(3, round((x1-x0)/3))
        lo = [a*(-.5+.14*rng.random()) for _ in range(m+1)]
        hi = [a*(.36+.2*rng.random()) for _ in range(m+1)]
        for i in range(m):
            u0, u1 = x0-over*.6+(x1-x0+1.2*over)*i/m, x0-over*.6+(x1-x0+1.2*over)*(i+1)/m
            for j in range(4):
                f0, f1 = j/4, (j+1)/4
                def p(u, l, h_, f):
                    g = l+(h_-l)*f
                    lift = .06+.16*math.sin(math.pi*f)
                    yy, zz = at(g, R+lift)
                    return (u, yy, zz)
                face([p(u0, lo[i], hi[i], f0), p(u1, lo[i+1], hi[i+1], f0), p(u1, lo[i+1], hi[i+1], f1), p(u0, lo[i], hi[i], f1)], cap, (0, 0, 1))
    return lambda yy: zc+math.sqrt(max(0, R*R-(yy-y)**2))-t       # the height of its underside over y


def gable(x, w, z0, under, out, inn, k, y=0., t=.4, n=10):
    """What closes the end of a vault over its wall."""
    ys = [y-w/2+w*i/n for i in range(n+1)]
    for a, b in zip(ys, ys[1:]):
        for q, c in ((k*t/2, out), (-k*t/2, inn)):
            face([(x+q, a, z0), (x+q, b, z0), (x+q, b, max(z0, under(b))+.12), (x+q, a, max(z0, under(a))+.12)], c, (1 if q > 0 else -1, 0, 0))
        solid(x, (a+b)/2, (z0+under((a+b)/2))/2, t, b-a, under((a+b)/2)-z0)


def drift(x, y, z, w, d, h, turn=0, seed=0):
    """A mound of snow, long towards X: round, its rim below the ground it lies on."""
    import random
    rng = random.Random(seed)
    nx, ny = 9, 6
    ph = [rng.uniform(0, 6.28) for _ in range(4)]
    verts = []
    for i in range(nx+1):
        for j in range(ny+1):
            a, b = -1+2*i/nx, -1+2*j/ny                  # a square laid over an ellipse
            u, v = a*math.sqrt(1-b*b/2), b*math.sqrt(1-a*a/2)
            r2 = min(1, u*u+v*v)
            edge = 1+.10*math.sin(3*math.atan2(v, u)+ph[0])+.06*math.sin(7*math.atan2(v, u)+ph[1])
            q = (1-r2)**.8*(1+.22*math.sin(3.1*u+ph[2])+.16*math.sin(4.3*v+2*u+ph[3]))
            px, py = off(x, y, turn, u*edge*w/2+.12*w*(1-r2)*math.sin(ph[2]), v*edge*d/2)
            verts.append(sk.bm.verts.new((px, py, z+h*q-.3*r2**4)))
    m = list(sk.materials).index(snow)
    for i in range(nx):
        for j in range(ny):
            k = i*(ny+1)+j
            f = sk.bm.faces.new([verts[k], verts[k+ny+1], verts[k+ny+2], verts[k+1]])
            f.normal_update()
            if f.normal.z < 0:
                f.normal_flip()
            f.material_index, f.smooth = m, True


def icicles(x0, x1, y, z, seed=0, long=.7):
    import random
    rng = random.Random(seed)
    with fine():
        n = max(2, round((x1-x0)/.42))
        for i in range(n):
            if rng.random() < .3:
                continue
            x, l = x0+(x1-x0)*(i+rng.random())/n, long*rng.uniform(.3, 1)
            tier(x, y, z-l, z+.05, .01, .01, .1, .1, ice_white, hard=False)


def iceblock(x, y, z, w=1.2, d=1.2, h=1.05, turn=0, hard=False):
    box(x, y, z+h/2, w, d, h, ice_white, turn, bevel=.05)
    if hard:
        solid(x, y, z+h/2, w, d, h, turn)


@piece('Cold hall of Rime Bay, 58 x 38 m, 13 m to the crown of its vault: three truck bays, the cold room behind them full of racks and ice, on its roof a deck with the office, a door out of it to the ice stair, a walk along the crown')
def coldhall():
    E, C, F = 8.4, 13.8, 5.6
    X, Y = 29, 19
    plinth(-X, -Y, X, Y)
    fk.wall((-X, Y-.2), (X, Y-.2), 0, E, stone, lining, openings=[bay(-x, 5.8, 5.2, shutter=blue) for x in (-15, 0, 15)]+[door(-x, 1.8, leaf=blue) for x in (-23.6, 23.6)])
    fk.wall((X, -Y+.2), (-X, -Y+.2), 0, E, stone, lining, openings=[high(0, 2.4, F), door(17, 1.8, leaf=blue), door(-17, 1.8, leaf=blue)]+[window(-x, 4, 1.2, 6.2) for x in (-9, 9)])
    for s in sides:
        a, b = ((X-.2, -Y), (X-.2, Y)) if s > 0 else ((-X+.2, Y), (-X+.2, -Y))
        fk.wall(a, b, 0, E, stone, lining, openings=[door(s*15.4, 3, 3.2)])
    under = vault(-X, X, 2*Y, E, C, n=12, ribs=5.8, cap=snow, inn=frost)
    for s in sides:
        gable(s*(X-.2), 2*Y-.8, E, under, panel, lining, s)
        for z, y0 in ((9.4, 11), (11.6, 5.6)):
            for k in sides:
                box(s*(X+.02), k*y0*.45, z, .1, y0*.7, 1.1, lit) if z > 10 else box(s*(X+.02), k*y0*.5, z, .1, y0*.8, 1., glass)
        for y in (-18, -9, 0, 11):
            pier(s*X, y, -1.5, E+.3, 90*s, 1.5, 1.6)
    # The front: buttresses between the bays, the long lintel, numbers, lamps.
    box(0, Y+.7, 6.15, 41, 1.5, 1.1, blue, bevel=.08)
    solid(0, Y+.7, 6.15, 41, 1.5, 1.1)
    letters('RIME BAY COLD STORE', 0, Y+1.47, 5.85, .7, 0, white)
    icicles(-20, 20, Y+1.3, 5.62, 3)
    for x in (-19.4, -10.6, -4.4, 4.4, 10.6, 19.4):
        pier(x, Y, -1.5, 7, 0, 1.3, 1.7)
    for x in (-28, 28):
        tier(x, Y+.2, -1.5, E+3.4, 2.6, 3.2, 1.9, 1.9, stone, bevel=.12)
        lamps(x, Y+.1, E+3.4, 0, .9, .8)
        banner(x, Y+1.4, 7.6, 0, 1.4, 4.2)
    for i, x in enumerate((-15, 0, 15)):
        for k in sides:
            block(x+k*3.3, Y+.9, -.6, 1.1, .34, .34, ochre)
        with fine():
            letters(str(i+1), x-3.9, Y+.03, 4.1, 1.1, 0, blue)
            box(x, Y+.3, 5.35, 3, .3, .1, amber)
    for s in sides:
        lintel(s*23.6, Y, 3, 3.2, 0, .7, 1.2)
        drift(s*25.6, Y+2.2, 0, 6, 3, 1., 0, 4+s)
    for x in (-24, -13, -4, 4, 13, 24):
        pier(x, -Y, -1.5, E, 180, 1.4, 1.6)
    # The cold room: a box in the box, y -18.6 to 5, its lid the deck.
    fk.wall((-28.5, 5), (28.5, 5), .08, F-.4, frost, frost, t=.3, openings=[door(-x, 3.6, 3.6) for x in (-15, 0, 15)])
    for x in (-15, 0, 15):
        strip_door(x, 5., 0, 0, 3.6, 3.6)
        box(x, 5.2, 4.1, 4.4, .3, .4, blue)
    deck_ = [(5.6, -7.94, 7.4, -.6), (-7.4, -7.94, -5.6, -.6)]
    slab(-28.5, -18.6, 28.5, 5.3, F, indoor, .3, frost, holes=deck_)          # plate would be black in here: nothing to mirror
    for s in sides:
        stairs(s*6.5, .2, fk.FLOOR, F, 180, steel, hand=ochre, step=grate)
        parapet(s*6.5-1.05, -7.9, s*6.5+1.05, -.5, F, ivory, 1.05, .1, gaps=[('s', s*6.5-.8, s*6.5+.8)])
    rail([(26.5, 5.2), (-26.5, 5.2)], F, ochre)
    for i, x in enumerate((-24.6, -19.2, -10.4, 10.4, 19.2, 24.6)):
        for y in (-13.6, -4.6):
            bay_rack(x, y, .08, 90, 7.4, 4.9, seed=i*3+round(y), bays=2, levels=3)
    for x, y, n in ((-2.4, -13, 3), (2.6, -13, 3), (0, -15.6, 2), (-2.6, -3.6, 2), (2.6, -2.2, 2), (-15, -16.8, 2), (15, -16.8, 2)):
        for i in range(n):
            iceblock(x, y, .08+1.05*i, 1.5, 1.5, turn=6*i-5)
        solid(x, y, .08+1.05*n/2, 1.5, 1.5, 1.05*n)
    for x in (-22, -8, 8, 22):
        chiller(x, -18.5, 4.4, 0)
    strips([(x, y) for x in (-22, -14.6, -3, 3, 14.6, 22) for y in (-14, -3)], F-.32, 90, 3)
    # The loading floor.
    for i, (x, y) in enumerate(((-9.6, 8.2), (-7.8, 8.2), (7.8, 8.2), (9.6, 8.2), (22, 9), (-22, 9))):
        pallet_spot(i+1, x, y)
    for x, y in ((-20.4, 14.6), (-22, 14.6), (20.6, 13.6), (-7.6, 15.6), (8.4, 12.4)):
        med(x, y, .08)
    med(-21.2, 14.6, 1.2, hard=False)
    solid(-21.2, 14.6, 1.75, 1.2, 1.2, 1.1)
    case(-9.4, 13, .08, 1.4, 1.6, 1.9, ivory)
    case(7.4, 16, .08, 1.6, 1.2, 1.1, orange)
    for x, y in ((25.6, 12), (-25.6, 11.4)):
        for i in range(2):
            iceblock(x, y, .08+1.05*i, 1.5, 1.5)
        solid(x, y, 1.1, 1.5, 1.5, 2.1)
    desk(-26.6, 7.6, .08, 270, 2.4)
    desk(26.6, 7.6, .08, 90, 2.4)
    rack(18.6, 6.1, .08, 0, seed=4)
    rack(-18.6, 6.1, .08, 0, seed=6)
    girder((-27, 12), (27, 12), 8.4)
    strips([(x, y) for x in (-22, -7.5, 7.5, 22) for y in (9, 15)], 9.2, 0, 3)
    with fine():
        for x in (-15, 0, 15):
            for k in sides:
                box(x+k*2.6, 13, .09, .14, 11, .012, ochre)
    # Two flights from the loading floor to the deck, along the ends.
    for s in sides:
        stairs(s*27.4, 5.3+(F-.08)/SL, fk.FLOOR, F, 180, steel, hand=ochre, step=grate, rails='r' if s > 0 else 'l')
    # On the deck: the office of glass, stores one takes cover behind, and at the back the way to the ice stair.
    fk.room(-14, -13.4, 11, 7, F, 2.9, ivory, lining, [door(2, 1.6)], [], [door(1.6, 1.6)], [], t=.24)
    slab(-19.6, -17, -8.4, -9.8, F+3.1, deck, .2, lining, ivory)
    desk(-16.6, -15.6, F, 180, 2.8)
    fc.table(-12, -13.6, F, 2.4, 1.3)
    lockers(-18.9, -12.6, F, 90, 4)
    for x, y, c in ((12, -12, blue), (15.6, -8.6, ivory), (20, -13, ivory), (-22.6, -8, blue), (0, -9.6, orange), (1.6, -2.6, ivory), (-13, -3.4, orange), (13.4, -1.6, blue)):
        case(x, y, F, 2.2, 1.4, 1.15 if x > -20 else 1.9, c)
    cot(24.4, -12, F, 90)
    cot(24.4, -10.2, F, 90)
    for x in (-24, 9, 17):
        fans(x, -14.6 if x > 0 else -14, F, 3, 2.4, 2, 1)
    deep = [(x, y) for x in (-22, -7.5, 7.5, 22) for y in (9, 15)]
    over = [(x, y) for x in (-24, -14, -5, 5, 14, 24) for y in (-2, -8, -14)]
    strips(over, 9.6, 0, 3)
    with fine():                                              # they hang from the vault
        R = (Y*Y+(C-E)**2)/(2*(C-E))
        for z, spots in ((9.2, deep), (9.6, over)):
            for x, y in spots:
                for k in sides:
                    bar((x+k*1.2, y, z), (x+k*1.2, y, C-R+math.sqrt((R-.3)**2-y*y)), .03, ochre, 4)
    # The back door on the deck, to the ice stair.
    box(0, -19.6, F+2.75, 3.6, 1.6, .24, blue, bevel=.05)
    icicles(-1.7, 1.7, -20.3, F+2.65, 31, .8)
    lamps(0, -19.9, F+2.9, 0, .5, .8)
    # The walk along the crown, with a hatch hut at its end and a flight down to the deck.
    slab(-24, -.9, 24, .9, C+.35, grate, .14, steel)
    for k in sides:
        rail([(-23.9, k*.85), (23.9, k*.85)], C+.35, ochre)
    for x in (-16, 0, 16):
        for k in sides:
            box(x, k*3.2, C+.3, 3, 2.2, 1.6, ivory, bevel=.1)
            solid(x, k*3.2, C+.3, 3, 2.2, 1.6)
    point('bay', 0, 12, .08)
    point('bay.2', -15, 12, .08)
    point('bay.3', 15, 12, .08)
    point('door', -23.6, 18.4, .08)
    point('door.2', 23.6, 18.4, .08)
    point('door.3', -17, -18.4, .08, 180)
    point('door.4', 17, -18.4, .08, 180)
    point('door.5', 28.4, 15.4, .08, 90)
    point('door.6', -28.4, 15.4, .08, 270)
    point('capture', 0, -7.6, .08)
    point('work.1', -25.6, 7.6, .08, 270)
    point('work.2', 25.6, 7.6, .08, 90)
    point('work.3', -8.7, 9.6, .08, 180)
    point('work.4', 8.7, 9.6, .08, 180)
    point('work.5', -14.8, -4.6, .08, 270)
    point('work.6', 14.8, -4.6, .08, 90)
    point('work.7', -16.6, -14.6, F, 180)
    point('spawn', 22.4, -11, F)
    point('roof', 0, -14, F)


@piece('Ice stair, 30 m: two flights along the back of the cold hall to a landing 5.6 m up, a bridge from it into the hall (-Y) and one up the bank (+Y), rime on everything')
def icestair():
    F = 5.6
    run = F/SL
    for s in sides:
        stairs(s*(3.2+run), 0, 0, F, 270 if s > 0 else 90, steel, w=2.4, hand=blue, step=grate)
        for i in range(3):
            x = s*(3.2+run*(.25+.3*i))
            h = F*(1-(.25+.3*i))
            for k in sides:
                block(x, k*1.35, -1.5, h-.5, .24, .24, steel)
        # Blown snow and ice under the flight.
        fk.shape([(s*(3.2+run*.86), k*.9, z) for k in sides for z in (-.6, .05)]+[(s*3.4, k*1.2, z) for k in sides for z in (-.6, F-1.4)],
                 [(0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (1, 3, 7, 5), (0, 2, 6, 4)], ice, .1)
        drift(s*11, 2.2, 0, 7, 3, 1.1, 0, 7+s)
        icicles(min(s*3.4, s*8), max(s*3.4, s*8), 1.3, F-1.6 if s else 0, 5+s, .9)
        block(s*(3.6+run), 1.7, -.5, 1.6, .4, .4, stone)
        lamps(s*(3.6+run), 1.7, 1.6, 0, .4, .01)
    slab(-3.3, -1.5, 3.3, 1.5, F, grate, .2, steel)
    slab(-1.3, -8.4, 1.3, -1.5, F, grate, .2, steel)
    slab(-1.3, 1.5, 1.3, 12, F, grate, .2, steel)
    for s in sides:
        rail([(s*3.25, 1.45), (s*1.25, 1.45), (s*1.25, 11.8)], F, blue)
        rail([(s*3.25, -1.45), (s*1.25, -1.45), (s*1.25, -8.2)], F, blue)
        for y in (-7, -3.4, 5, 9):
            block(s*1.1, y, -1.5, F-.2, .24, .24, steel)
        for x in (2.9,):
            for k in sides:
                block(s*x, k*1.3, -1.5, F-.2, .26, .26, steel)
    icicles(-3, 3, 1.5, F-.2, 9, 1.1)
    icicles(-3, 3, -1.5, F-.2, 12, 1.)
    with fine():
        for y in (4, 8, -5):
            box(1.25, y, F+1.1, .16, .5, .1, snow)
            box(-1.25, y+1, F+1.1, .16, .8, .1, snow)
        box(2.2, .9, F+.05, 1.6, .9, .1, snow)
        box(-2.4, -.9, F+.05, 1.2, .8, .1, snow)
    point('post.1', -2.4, .4, F)


@piece('Condenser house of Rime Bay, 24 x 32 m, stacks 17 m high: compressors under a bank of fans, two tanks on a stand, frosted pipes over the path to the cold hall (+X)')
def condenser():
    H, Z = 6.6, 6.9
    plinth(-3, -13, 12, 13)
    hall(4.5, 0, 15, 26, 0, H, stone, lining, n=[door(4, 3, 3.2), window(-3.4, 3.6, 1.6, 3)], s=[door(0, 1.8, leaf=blue)],
         e=[door(-6, 1.8, leaf=blue), window(4, 5, 1.5, 3.4)], w_=[door(6, 1.8, leaf=blue), window(-4, 5, 1.5, 3.4)])
    crown_wall(15, 26, Z, 1.05, .5, x=4.5, gaps=[('n', 10, 11.8)])
    lintel(8.5, 13, 3.4, 4.6, 0, .8, 1.3)
    for x in (-2.4, 4., 11.4):
        pier(x, 13, -1.5, Z-.1, 0, 1.2, 1.4)
        pier(x if x != 4. else 8, -13, -1.5, Z-.1, 180, 1.2, 1.3)
    for y in (-12.4, -2, 12.4):
        pier(12, y, -1.5, Z-.1, 90, 1.2, 1.3)
        pier(-3, y, -1.5, Z-.1, 270, 1.2, 1.3)
    # Three stacks with their cobalt collars, and the frame that holds them.
    for i, y in enumerate((-8.6, -4.6, -.6)):
        lathe(2.4, y, [(1.5, Z), (1.5, Z+1), (1.05, Z+1.6), (.95, 17), (1.15, 17), (1.15, 17.5), (.8, 17.5), (.8, 16.6)], vault_, 16)
        lathe(2.4, y, [(1.06, 13.6), (1.06, 15)], blue, 16, False)
        fk.disc_solid(2.4, y, 1.1, Z, 17.5, 6)
    for z in (Z+4.2, Z+7.4):
        slab(.6, -10.4, 4.2, 1.2, z, grate, .14, steel) if z < Z+5 else None
        for k in sides:
            bar((2.4+k*1.8, -10.4, z), (2.4+k*1.8, 1.2, z), .09, steel, 5)
    for x in (.6, 4.2):
        for y in (-10.4, -2.6, 1.2):
            bar((x, y, Z), (x, y, Z+7.4), .1, steel, 5)
    with fine():
        for x in (.6, 4.2):
            bar((x, -10.4, Z), (x, -2.6, Z+4.2), .06, steel, 4)
            bar((x, -2.6, Z+4.2), (x, -10.4, Z+7.4), .06, steel, 4)
    fans(8.2, -6, Z, 5.6, 8, 2, 3)
    fans(8.2, 4, Z, 5.6, 5, 2, 2)
    # Tanks beside it on their stand, and what runs to the hall.
    fk.footing(-12, -12, -3, 10, grit, deck, lip=.1)
    for y in (-7.6, 1.4):
        for a in sides:
            for b in sides:
                block(-7.6+a*2.2, y+b*2.2, -.5, 2.2, .4, .4, steel)
        lathe(-7.6, y, [(.6, 1.6), (2.4, 2.3), (3.1, 3.4), (3.1, 7.6), (2.4, 8.8), (0, 9.3)], ivory, 20)
        lathe(-7.6, y, [(3.14, 5.4), (3.14, 6.3)], blue, 20)
        fk.disc_solid(-7.6, y, 3., 2., 8.6, 8)
        pipe([(-7.6, y, 1.6), (-7.6, y, .7), (-3.4, y, .7)], .22, white_pipe, 10)
        with fine():
            for k in range(6):
                t = math.tau*k/6
                tier(-7.6+2.9*math.cos(t), y+2.9*math.sin(t), 2.6, 3.4, .02, .02, .16, .16, ice_white, hard=False)
    for i, (y, z, r) in enumerate(((3, 5.6, .42), (4.2, 5.6, .3), (5.2, 6.2, .2))):
        pipe([(11.6, y, z), (22.2, y, z)], r, (white_pipe, snow, blue)[i], 10, True)
    for x in (13.2, 18.8):
        for k in (2.2, 6):
            block(x, k, -1.5, 5.1, .3, .3, steel)
        box(x, 4.1, 5.06, .3, 4.4, .26, steel)
    icicles(12.6, 21.8, 3, 5.2, 4, .8)
    # Inside: four compressors, the board.
    for y in (-9.2, -4.4, .4, 5.2):
        pump(2, y, .08, 90, 1.1)
        genset(7.6, y+.2, .08, 90, 3)
    desk(9.4, 10.6, .08, 90, 2.4)
    lockers(-2.2, 11.6, .08, 90, 3)
    case(2.6, 9.4, .08, 1.4, 1.4, 1.9, blue)
    strips([(x, y) for x in (1, 8) for y in (-9, -2, 5, 11)], H-.05, 90, 3)
    hx, hy = 10.9, 13.
    stairs(10.9, 14.+Z/SL, 0, Z, 180, steel, hand=ochre, step=grate)
    slab(10., 12.4, 11.8, 14.05, Z, grate, .16, steel)
    case(-1.2, 6, Z, 1.8, 1.2, 1.1, ivory)
    vent(0, 10, Z, 2.4, 2, 1.3)
    point('door', 8.5, 12.7, .08)
    point('door.2', 4.5, -12.7, .08, 180)
    point('door.3', 11.7, -6, .08, 90)
    point('door.4', -2.7, 6, .08, 270)
    point('work.1', 8.3, 10.6, .08, 90)
    point('work.2', 4.6, -2.2, .08, 0)
    point('roof', 5, 11, Z)


@piece('Ice vault, 46 x 21 m: three arched mouths in a stone front, blocks of cut ice in rows behind, turf and snow over it, a way on to its back')
def icevault():
    H, Z = 5.6, 6.2
    plinth(-23, -10.5, 23, 10.5, floor=flags)
    hall(0, 0, 46, 21, 0, H, stone, frost, n=[door(-15, 4.2, 4.2), door(0, 4.2, 4.2), door(15, 4.2, 4.2)], s=[door(-19, 1.6, leaf=blue), door(19, 1.6, leaf=blue)], t=.6)
    slab(-23, -10.5, 23, 10.5, Z, soil, .6, frost, stone)
    cope(-23, -10.5, 23, 10.5, Z, h=1., over=.4, color=stone, gaps=[('w', -2, 2.2)])
    for x in (-15, 0, 15):
        # An arch of stone about each mouth, its keystone cobalt.
        for k in sides:
            tier(x+k*3., 10.9, -1.5, 5.6, 1.7, 2.2, 1.2, 1.4, stone, bevel=.08)
        fk.shape([(x+a, y, z) for y in (10.4, 11.9) for a, z in ((-3.4, 5.), (3.4, 5.), (2.4, 6.9), (-2.4, 6.9))], [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], stone, .06)
        box(x, 11.95, 5.9, 1.2, .5, 1.7, blue, bevel=.06)
        icicles(x-2.1, x+2.1, 11.4, 5., round(x)+20, 1.1)
        strip_door(x, 9.9, 0, 0, 4.2, 4.2)
        with fine():
            box(x, 11.2, 4.96, 2.4, .3, .1, amber)
    for x in (-22, -7.5, 7.5, 22):
        pier(x, 10.5, -1.5, Z-.2, 0, 1.4, 1.8)
    # Ice, in rows with lanes between; blue light on it.
    rows = ((-19.4, 2, 3), (-10.8, 3, 2), (-5., 2, 3), (5., 3, 2), (10.8, 2, 3), (19.4, 3, 2))
    for i, (x, n, m) in enumerate(rows):
        for j in range(5):
            y = -7.4+j*2.7
            if (i*3+j*2) % 7 == 3 or (abs(x) > 19 and j == 0):
                continue
            k = 1+(i+j*2) % 3
            for q in range(k):
                for u in sides:
                    iceblock(x+u*.78, y, .08+1.05*q, 1.46, 1.5)
            solid(x, y, .08+1.05*k/2, 3.1, 1.5, 1.05*k)
    for x in (-15, 0, 15):
        for y in (-6, 1, 7):
            box(x, y, H-.62, 2.6, .3, .1, night)
    for x in (-8, 8):
        for y in (-4, 4):
            block(x, y, .08, H, .8, .8, stone)
    desk(21.4, 7.6, .08, 90, 2)
    case(-21.4, 8.6, .08, 1.6, 1.4, 1.1, blue)
    pallet_spot(1, -13, 7.6)
    pallet_spot(2, 13, 7.6)
    # Its back: turf, snow, the flues.
    for i in range(34):
        bush(-21+1.27*i, -8+16*((i*7) % 11)/11, Z+.02, .5, ('grass', 'heather', 'small')[i % 3], i)
    drift(-9, -3, Z, 18, 10, 1., 8, 2)
    drift(12, 2, Z, 16, 10, .9, -12, 3)
    for x in (-15, 0, 15):
        vent(x, -7.4, Z, 1.8, 1.8, 1.7)
    drift(-24.6, 5, 0, 8, 4, 1.8, 90, 5)
    point('door', -15, 10., .08)
    point('door.2', 0, 10., .08)
    point('door.3', 15, 10., .08)
    point('door.4', 19, -10.2, .08, 180)
    point('door.5', -19, -10.2, .08, 180)
    point('work.1', 20.2, 7.6, .08, 90)
    point('work.2', -13.2, 2.6, .08, 270)
    hx, hy = stairs(-24.2, -1.9-Z/SL, 0, Z, 0, steel, hand=ochre, step=grate, rails='l')
    slab(-25.1, hy, -22.9, hy+1.9, Z, grate, .16, steel)
    rail([(-25.05, hy), (-25.05, hy+1.85), (-23.5, hy+1.85)], Z, ochre)
    block(-24.9, hy+1.6, -1.5, Z-.16, .18, .18, steel)
    point('roof', -19, 0, Z)


@piece('Town house of Rime Bay, 35 x 20 m: a lit portal between two lamp towers, the warm hall behind it, the clinic and the mess in the wings, the council over them')
def rimehall():
    W, Z, F = 5.1, 10.2, 5.1
    plinth(-17.5, -10, 17.5, 10)
    hall(0, 0, 14.6, 20, 0, Z-.3, stone, lining, n=[door(0, 5, 4.2)], s=[door(3, 1.8, leaf=blue), window(-3, 3, 1.4, 1.4), window(-3.4, 3, 1.5, 6.4), window(3.4, 3, 1.5, 6.4)],
         e=[door(4, 2.4, 3), high(-4, 1.6, F)], w_=[door(4, 2.4, 3), high(-4, 1.6, F)])
    crown_wall(14.6, 20, Z, 1.05, .55)
    # The portal: glass between the towers, over the door.
    for s in sides:
        tier(s*6.4, 11.2, -1.5, Z+2.6, 3.4, 3.6, 2.5, 2.3, stone, bevel=.14)
        lamps(s*6.4, 11.1, Z+2.6, 0, 1.05, .8)
        box(s*4.4, 11.2, 4.6, .5, 1.2, 9.4, blue, bevel=.05)
        solid(s*4.4, 11.2, 4.6, .5, 1.2, 9.4)
        banner(s*6.4, 12.5, 7.8, 0, 1.5, 4.6)
        with fine():
            box(s*6.4, 12.62, 9., 1.4, .14, .5, amber)
    box(0, 11.2, 9.5, 9.4, 1.5, 1.2, blue, bevel=.08)
    solid(0, 11.2, 9.5, 9.4, 1.5, 1.2)
    letters('RIME BAY', 0, 11.96, 9.2, .8, 0, white)
    box(0, 11., 4.7, 8.4, .9, .5, blue, bevel=.05)
    pane(0, 10.05, 6.9, 8.2, 3.9, 0, lit, False)
    with fine():
        for x in (-2.7, 0, 2.7):
            box(x, 10.2, 6.9, .16, .2, 4., blue)
        box(0, 10.2, 7., 8.2, .2, .16, blue)
    icicles(-4, 4, 11.4, 4.45, 8, .6)
    for s in sides:
        hall(s*12.4, -1.5, 10.2, 17, 0, W-.3, stone, lining, n=[door(s*2.4, 1.8, leaf=blue), window(-s*1.6, 3, 1.4, 1.1, pane=clear, bars=1)], s=[door(s*2.6, 1.6, leaf=blue), window(-s*1.4, 3, 1.4, 1.1)],
             e=[window(-3, 4, 1.4, 1.2), window(3.4, 3, 1.4, 1.2, pane=clear)] if s > 0 else (), w_=[window(-3, 4, 1.4, 1.2), window(3.4, 3, 1.4, 1.2, pane=clear)] if s < 0 else (), skip='w' if s > 0 else 'e')
        crown_wall(10.2, 17, W, 1.05, .5, x=s*12.4, y=-1.5, gaps=[('e' if s > 0 else 'w', -8.6, -6.8)])
        for y in (-9.4, 6.4):
            pier(s*17.5, y, -1.5, W-.1, 90*s, 1.1, 1.3)
        for x in (9, 16.8):
            pier(s*x, 7, -1.5, W-.1, 0, 1.1, 1.3)
            pier(s*x, -10, -1.5, W-.1, 180, 1.1, 1.2)
        lintel(s*14.8, 7, 3, 3, 0, .6, 1.1)
        hx, hy = stairs(s*18.45, -6.9+W/SL, 0, W, 180, steel, hand=ochre, rails='l' if s > 0 else 'r', step=grate)
        x0, x1 = sorted((s*17.4, s*19.3))
        slab(x0, hy-1.8, x1, hy, W, grate, .16, steel)
        rail([(s*19.25, hy), (s*19.25, hy-1.75), (s*17.9, hy-1.75)], W, ochre)
        block(s*19.1, hy-1.6, -1.5, W-.16, .18, .18, steel)
        drift(s*12, 1, W, 7, 5, .6, 20*s, 11+s)
        vent(s*13.6, -4.6, W, 2.4, 1.8, 1.2)
    # The hall: a stove with benches round it, the desk, the flight to the council.
    lathe(0, 1, [(1.1, .08), (1.1, 1.1), (.7, 1.5), (.4, 1.7), (.34, F)], steel, 12, False)
    fk.disc_solid(0, 1, 1.1, 0, 1.6, 6)
    lathe(0, 1, [(1.12, .5), (1.12, .9)], amber, 12, False)
    for a in (45, 135, 225, 315):
        px, py = off(0, 1, a, 0, 2.7)
        block(px, py, .08, .55, 2., .6, wood, a, bevel=.04)
    desk(-4.6, 6.6, .08, 0, 2.6)
    case(4.8, 6.4, .08, 1.6, 1.2, 1.1, ivory)
    case(-5.8, 2.6, .08, 1.2, 2, 1.9, blue)
    slab(-6.9, -9.6, 6.9, 9.6, F, indoor, .3, lining, holes=[(-6.7, -6.4, -4.9, .1)])
    stairs(-5.8, -7.4, fk.FLOOR, F, 0, steel, hand=ochre, step=grate)
    parapet(-6.75, -6.5, -4.75, .1, F, steel, 1.05, .1, gaps=[('n', -6.6, -4.9)])
    fc.table(1.6, 3.4, F, 4.4, 1.8)
    with fine():
        box(1.6, 3.4, F+.8, 3.8, 1.4, .04, screen)
    desk(4.6, -5.2, F, 90, 2.4)
    lockers(-1.4, -9.2, F, 0, 5)
    case(-2.6, 7.6, F, 1.6, 1.2, 1.1, orange)
    case(4.8, 8, F, 1.2, 1.4, 1.9, ivory)
    strips([(x, y) for x in (-3.4, 3.4) for y in (-6, 0, 6)], F-.32, 0, 2.8)
    strips([(x, y) for x in (-3.4, 3.4) for y in (-6, 0, 6)], Z-.32, 0, 2.8)
    # Left the clinic, right the mess.
    for y in (-8, -5.6, -3.2):
        cot(-15.6, y, .08, 90, med=True)
    med(-9, -8.6, .08)
    med(-10.4, -8.6, .08)
    desk(-12, 5, .08, 0, 2.2)
    rack(-8, -1, .08, 90, seed=3)
    case(-11.4, -2.4, .08, 1.2, 1.6, 1.9, ivory)
    for y in (-6.4, -3.4, -.4):
        fc.table(13.6, y, .08, 3, 1)
    block(9.6, -6, .08, 1.1, .8, 4.4, steel, bevel=.03)
    rack(12.4, 6., .08, 0, 2, seed=8)
    case(9.8, .6, .08, 1.3, 1.6, 1.9, blue)
    strips([(s*12.4, y) for s in sides for y in (-7, -1, 4)], W-.35, 0, 2.8)
    lathe(0, 1, [(.5, Z), (.5, Z+2), (.7, Z+2), (.7, Z+2.3), (0, Z+2.5)], steel, 10, False)
    drift(2, -4, Z, 9, 7, .7, 30, 14)
    fans(-3.6, -6, Z, 3.4, 3, 2, 2)
    mast(4.8, -8, Z, 7)
    point('door', 0, 9.6, .08)
    point('door.2', 3, -9.6, .08, 180)
    point('door.3', 14.8, 6.6, .08)
    point('door.4', -14.8, 6.6, .08)
    point('door.5', 15, -9.6, .08, 180)
    point('door.6', -15, -9.6, .08, 180)
    point('work.1', -4.6, 5.6, .08, 0)
    point('work.2', -12, 4, .08, 0)
    point('work.3', 8.5, -6, .08, 90)
    point('work.4', 3.6, -5.2, F, 90)
    point('spawn', 2, -7, F)
    point('roof', 11, -7, W)


def _rimehouse(shut_, seed=0):
    H, Z = 2.9, 6.1
    fk.footing(-5, -4.2, 5, 4.2, grit, indoor, deep=2.4, lip=.3)
    n = [door(-2.4, 1.6, leaf=blue), window(1.8, 2.6, 1.3, 1., pane=None if not shut_ else lit, bars=1)]
    if shut_:
        block(0, 0, .0, Z-.3, 10, 8.4, stone)
        with fine():
            box(-2.4, 4.22, 1.25, 1.5, .1, 2.4, blue)
            pane(1.8, 4.22, 1.6, 2.6, 1.1, 0, lit)
            for x in (-2.8, 1.8):
                pane(x, 4.22, 4.4, 2, 1.1, 0, (glass, lit)[(seed+(x > 0)) % 2])
            for s in sides:
                pane(s*5.02, -.8, 4.4, 2.2, 1.1, 90*s, (lit, glass)[(seed+s) % 2])
                pane(s*5.02, 1.4, 1.7, 1.6, 1, 90*s, glass)
            pane(1, -4.22, 4.4, 2.4, 1.1, 180, lit)
        box(0, 4.24, Z/2+.2, 10.1, .1, .4, blue)
    else:
        hall(0, 0, 10, 8.4, 0, H, stone, lining, n=n, s=[door(3, 1.4, leaf=blue)], e=[window(1.4, 1.8, 1.2, 1.1)], t=.3)
        slab(-4.85, -4.05, 4.85, 4.05, H+.25, indoor, .25, lining, holes=[(-4.7, -2.86, -3.1, 1.6)])
        hall(0, 0, 10, 8.4, H+.25, Z-H-.55, ivory, lining, n=[door(2.6, 1.6), window(-1.6, 2.2, 1.2, 1., pane=lit)], s=[window(1, 2.4, 1.2, 1.)], e=[window(-.8, 2, 1.2, 1.)], w_=[window(-1, 2, 1.2, 1., pane=lit)], t=.3)
        slab(-5, -4.2, 5, 4.2, Z, deck, .3, lining, ivory)
        stairs(-3.9, 1.8, fk.FLOOR, H+.25, 180, wood, w=1.4, hand=ochre, step=wood)
        rail([(-3.05, 1.6), (-3.05, -2.8)], H+.25, ochre)
        fc.table(1.6, 1.2, .08, 1.8, .9)
        block(-.2, -3.4, .08, 1.1, 2.4, .7, wood)
        cot(3.6, -2.6, H+.25, 0, orange)
        cot(1.6, -2.6, H+.25, 0)
        case(-.4, 2.4, H+.25, 1.2, .7, 1.1, blue)
        light(1.6, 1.2, H-.05)
        light(1.6, 0, Z-.35)
        slab(.9, 4.1, 4.9, 6.2, H+.25, grate, .16, steel)
        rail([(4.85, 4.3), (4.85, 6.15), (.95, 6.15), (.95, 4.3)], H+.25, blue)
        for x in (1.1, 4.7):
            block(x, 6., -1, H+.1, .16, .16, steel)
        point('door', -2.4, 3.9, .08)
        point('door.2', 3, -3.9, .08, 180)
        point('work.1', -.2, -2.4, .08, 180)
    cope(-5, -4.2, 5, 4.2, Z, h=.5, over=.55)
    # Snow lies on the roof and against the lee wall; a stove pipe smokes over it.
    drift(.2, -.2, Z, 9.4, 7.8, .75, 0, 30+seed)
    drift(3.4, -5.2, 0, 7, 3, 1.3, 0, 40+seed)
    lathe(-3.2, -2.4, [(.2, Z), (.2, Z+1.6), (.34, Z+1.6), (0, Z+1.9)], steel, 8, False)
    icicles(-4.8, 4.8, 4.7, Z-.05, seed+50, .6)
    lintel(-2.4, 4.2, 2.8, 2.6, 0, .4, 1.1)
    with fine():
        box(-1., 4.3, 2.2, .3, .24, .4, amber)


@piece('House of Rime Bay, 10 x 8.4 m: living room and a bedroom over it with a balcony, snow on its roof')
def rimehouse():
    _rimehouse(False, 1)


@piece('House of Rime Bay, shut')
def rimehouse_shut():
    _rimehouse(True, 2)


@piece('Truck shed of Rime Bay, 38 x 22 m: three vaults side by side, open to the front, a lane under each, stores and heaters along the back')
def truckshed():
    E, C = 5.4, 8.8
    fk.footing(-19, -11, 19, 11, grit, tar, lip=.1)
    for i, x in enumerate((-12.6, 0, 12.6)):
        # A vault along Y: laid along X, then the piece's own axes are swapped by hand.
        w, h, n = 12.4, C-E, 8
        R = (w*w/4+h*h)/(2*h)
        a = math.asin(w/2/R)
        zc = C-R
        q = [-a+2*a*j/n for j in range(n+1)]
        for j in range(n):
            (ua, za), (ub, zb) = [(x+R*math.sin(p), zc+R*math.cos(p)) for p in (q[j], q[j+1])]
            m = (q[j]+q[j+1])/2
            o = Vector((math.sin(m), 0, math.cos(m)))
            face([(ua, -11.4, za), (ub, -11.4, zb), (ub, 11.8, zb), (ua, 11.8, za)], vault_, o)
            face([(ua, -11.4, za-.3), (ub, -11.4, zb-.3), (ub, 11.8, zb-.3), (ua, 11.8, za-.3)], lining, -o)
            for y, k in ((11.8, 1), (-11.4, -1)):
                face([(ua, y, za+.1), (ub, y, zb+.1), (ub, y, zb-.5), (ua, y, za-.5)], blue, (0, k, 0))
            solid((ua+ub)/2, .2, (za+zb)/2-.15, math.hypot(ub-ua, zb-za)+.1, 23.2, .3, 0, 0, math.degrees(math.atan2(za-zb, ub-ua)))
            if 1 < j < n-2:
                face([(ua, -10.8, za+.12), (ub, -10.8, zb+.12), (ub, 9.6-.7*((j*3) % 4), zb+.12), (ua, 9.6-.7*((j*3+2) % 4), za+.12)], snow, o)
            # The back wall over the eaves.
            face([(ua, -10.8, E-.2), (ub, -10.8, E-.2), (ub, -10.8, zb-.2), (ua, -10.8, za-.2)], stone, (0, -1, 0))
            face([(ua, -10.5, E-.2), (ub, -10.5, E-.2), (ub, -10.5, zb-.2), (ua, -10.5, za-.2)], lining, (0, 1, 0))
        with fine():
            box(x, 11.84, C-.55, 1.2, .1, .5, amber)
        girder((x-5, -3), (x+5, -3), 6.6) if i == 1 else None
    fk.wall((18.8, -10.7), (-18.8, -10.7), 0, E, stone, lining, openings=[door(14, 1.8, leaf=blue), door(-14, 1.8, leaf=blue), window(0, 4, 1.4, 2.2)], t=.5)
    for x in (-18.9, -6.3, 6.3, 18.9):
        for y in (10.6, 3.6, -3.4):
            block(x, y, -1, 1., .9, .9, ochre)
            block(x, y, 1., E+.1, .5, .5, blue)
        box(x, .2, E, .7, 23, .5, blue)
        solid(x, .2, E, .7, 23, .5)
        with fine():
            box(x, 11, 3.2, .34, .3, .5, amber)
    for s in sides:
        x = s*18.9
        fk.wall((x, -10.6), (x, -3.6), 0, E, stone, lining, t=.4) if s > 0 else fk.wall((x, -3.6), (x, -10.6), 0, E, stone, lining, t=.4)
    # What stands in it: a truck under repair, tyres, benches, stores.
    for y in (-7.4,):
        rack(-17.1, y-2.6, .08, 0, seed=2)
        rack(-10.8, y-2.6, .08, 0, seed=4)
    bench(-1.8, -9.6, .08, 0, 2.8)
    bench(3, -9.6, .08, 0, 2.8)
    for i in range(3):
        for k in range(3-i):
            lathe(9.4+k*.0+i*1.4, -9.2, [(.3, .1+k*.42), (.62, .1+k*.42), (.62, .48+k*.42), (.3, .48+k*.42)], dark, 12, False)
        solid(9.4+i*1.4, -9.2, .7, 1.2, 1.2, 1.3-.3*i)
    genset(15.6, -8.4, .08, 0, 3)
    case(-15, -8.6, .08, 1.2, 1, 1.1, ivory)
    case(6.3, -7.6, .08, 1.4, 2, 1.1, blue)
    case(-9, 1, .08, 1.3, 1.3, 1.1, orange)
    fk.wall((-18.6, -6.4), (-6.3, -6.4), 0, 3.6, ivory, lining, openings=[door(-4.6, 1.6, leaf=blue)], t=.24)
    slab(-18.6, -10.5, -6.2, -6.3, 3.8, deck, .22, lining, ivory)
    pallet_spot(1, -16.6, -4.6)
    pallet_spot(2, -14.6, -4.6)
    pallet_spot(3, 15, -5)
    strips([(x, y) for x in (-12.6, 0, 12.6) for y in (-5, 4)], C-.6, 90, 2.8)
    with fine():
        for x in (-12.6, 0, 12.6):
            for k in sides:
                box(x+k*3, 2, .09, .14, 17, .012, ochre)
    drift(20.4, -4, 0, 12, 3, 1.5, 90, 6)
    point('bay', 12.6, 1, .08)
    point('bay.2', 0, 1, .08)
    point('door', 14, -10.4, .08, 180)
    point('door.2', -14, -10.4, .08, 180)
    point('work.1', -1.8, -8.4, .08, 180)
    point('work.2', 14, -6.8, .08, 180)


@piece('Glass houses, 13 x 12 m: three warm vaults of greens in a walled yard')
def glasshouses():
    fk.footing(-6.5, -6, 6.5, 6, grit, deck, lip=.1)
    leaf = clear
    for y in (-4, 0, 4):
        n, w, h = 7, 3.2, 1.7
        for i in range(n):
            a, b = math.pi*i/n, math.pi*(i+1)/n
            p = [(y-w/2*math.cos(t), .7+h*math.sin(t)) for t in (a, b)]
            m = (a+b)/2
            face([(-5.6, *p[0]), (5.6, *p[0]), (5.6, *p[1]), (-5.6, *p[1])], leaf, (0, -math.cos(m), math.sin(m)))
            with fine():
                for x in (-5.6, -2.8, 0, 2.8, 5.6):
                    bar((x, *p[0]), (x, *p[1]), .05, ivory, 4)
        for k in sides:
            block(0, y+k*(w/2), 0, .7, 11.4, .16, stone)
        for x in (-5.6, 5.6):
            box(x, y, .35, .16, w, .7, stone)
        block(0, y, .05, .75, 10.8, 1.6, soil)
        for i in range(12):
            bush(-4.9+i*.88, y+.35*(-1)**i, .8, .5, ('small', 'grass', 'heather', 'small')[(i+round(y)) % 4], i+round(y)*7)
        with fine():
            box(0, y, 2.1, 9, .12, .08, warm)
        solid(0, y, 1.3, 11.2, 3, 2.4)
    case(5.2, 2, .1, .8, .8, .8, blue)


@piece('Cut ice on a pallet, 1.5 m, two blocks high')
def iceblocks():
    box(0, 0, .08, 1.6, 1.6, .16, wood)
    for i in range(2):
        for u in sides:
            iceblock(u*.39, 0, .16+.8*i, .76, 1.5, .78, 3*i)
    solid(0, 0, .9, 1.55, 1.55, 1.75)
    with fine():
        for k in sides:
            box(0, k*.4, 1.77, 1.62, .1, .03, ochre)


@piece('Snow drift, 9 x 4 m')
def snowdrift():
    drift(0, 0, 0, 9, 4.4, 1.3, 0, 1)
    solid(0, 0, .2, 5.6, 1.8, 1.4)


def _spruce(x, y, z, h, seed=0):
    """A spruce with snow on its boughs: skirts with a ragged hem, the snow lies on the inner part of each."""
    import random
    rng = random.Random(seed)
    lathe(x, y, [(.05*h, z-.3), (.03*h, z+.2*h), (.01, z+.6*h)], dark, 6, False)
    n, tiers = 10, 6
    for t in range(tiers):
        k = t/tiers
        top, low, r = z+h*(.36+.64*(t+1)/tiers), z+h*(.10+.74*k), h*(.25*(1-k)**.85+.03)
        ph = rng.random()*6.28
        rim, mid = [], []
        for i in range(n):
            a = ph+math.tau*i/n
            q = r*(1.08 if i % 2 else .7)*rng.uniform(.88, 1.1)
            rim.append((x+q*math.cos(a), y+q*math.sin(a), low+(-.05 if i % 2 else .06)*r+rng.uniform(-.05, .05)*r))
            mid.append((x+.52*q*math.cos(a), y+.52*q*math.sin(a), low+(top-low)*.42))
        tip = (x, y, top)
        for i in range(n):
            j, a = (i+1) % n, ph+math.tau*(i+.5)/n
            o = (math.cos(a), math.sin(a), .6)
            face([tip, mid[i], mid[j]], snow, o)
            face([mid[i], rim[i], rim[j], mid[j]], snow if rng.random() < .34 else needles, o)
            face([rim[i], rim[j], (x, y, low+.25*r)], needles, (0, 0, -1))


@piece('Three snowed-up spruces, a stand 9 m across')
def spruces():
    for i, (x, y, h) in enumerate(((-2.2, -.9, 8.6), (2.3, -1.3, 6.6), (.5, 2.4, 5.2))):
        _spruce(x, y, 0, h, i+3)
        solid(x, y, h*.22, .5, .5, h*.5)
        drift(x+.3, y, 0, 3.4, 2.8, .5, 40*i, i)


@piece('A young spruce in the snow, 3.6 m')
def spruce():
    _spruce(0, 0, 0, 3.7, 9)
    solid(0, 0, .8, .3, .3, 2)
    drift(.2, 0, 0, 2.2, 1.8, .35, 20, 5)


@piece('Gold grass and heather out of the snow, a patch 4 m across')
def frostheath():
    for i in range(13):
        a, r = i*2.4, 1.9*math.sqrt((i+.5)/13)
        bush(r*math.cos(a), r*math.sin(a), -.1, .4+.2*math.sin(i*5)**2, ('grass', 'heather', 'grass')[i % 3], i)
    drift(.5, .3, 0, 3, 2, .42, 30, 8)
    drift(-1.2, -.8, 0, 2, 1.4, .36, 100, 12)
    solid(0, 0, -.6, 1, 1, 1)


@piece('Snow thrown up beside a road, 12 m')
def snowbank():
    for i in range(4):
        drift(-4.6+i*3.1, .2*(-1)**i, 0, 4.8, 2.4, .75+.25*(i % 2), 5*(-1)**i, 60+i)
    solid(0, 0, .1, 10.5, 1., 1.)


def _berg(seed, w, h, below, chunks):
    import random
    rng = random.Random(seed)
    for i in range(chunks):
        x, y = rng.uniform(-.34, .34)*w, rng.uniform(-.3, .3)*w*.6
        r = w*rng.uniform(.2, .34)
        n = 7
        top = h*rng.uniform(.5, 1)
        ph = rng.random()*6
        lean = (rng.uniform(-.2, .2)*top, rng.uniform(-.2, .2)*top)
        ring = lambda z, q, l: [(x+lean[0]*l+r*q*rng.uniform(.82, 1.12)*math.cos(ph+math.tau*k/n), y+lean[1]*l+r*q*rng.uniform(.82, 1.12)*math.sin(ph+math.tau*k/n), z+(rng.uniform(-.1, .1)*top if l else 0)) for k in range(n)]
        a, b, c = ring(-below, 1.1, 0), ring(top*.45, 1., .5), ring(top, .72, 1)
        for u, v in ((a, b), (b, c)):
            for k in range(n):
                j = (k+1) % n
                m = Vector((math.cos(ph+math.tau*(k+.5)/n), math.sin(ph+math.tau*(k+.5)/n), .1))
                face([u[k], u[j], v[j], v[k]], ice, m)
        face(c, snow, (0, 0, 1))
        solid(x, y, (top-below)/2, r*1.5, r*1.5, top+below)


@piece('Ice floe, 9 m, awash')
def floe():
    import random
    rng = random.Random(3)
    n = 9
    p = [((4.4*rng.uniform(.75, 1.1))*math.cos(math.tau*i/n), 3.*rng.uniform(.75, 1.1)*math.sin(math.tau*i/n)) for i in range(n)]
    prism([(a*1.04, b*1.04) for a, b in p], -.9, .12, ice)
    prism(p, .1, .5, ice_white, top=snow)
    solid(0, 0, -.2, 6, 4, 1.3)


@piece('Seracs: a wall of glacier ice, 14 m wide, 6 m high')
def seracs():
    _berg(11, 14, 6.5, 2.5, 9)


@piece('Jetty on piles, 16 x 4 m, it runs out along +Y; its deck is at 0')
def jetty():
    slab(-2, -2, 2, 14, .05, wood, .3, steel, steel)
    for y in (0, 4.5, 9, 13.4):
        for s in sides:
            block(s*1.9, y, -7, .9, .34, .34, pole)
        box(0, y, -.4, 4.2, .24, .3, steel)
    rail([(-1.95, 1), (-1.95, 13.8)], .05, blue)
    with fine():
        for i in range(26):
            box(0, -1.6+i*.6, .06, 4, .05, .02, dark)
    lathe(1.4, 13, [(.2, .05), (.16, .5), (.26, .6), (0, .7)], steel, 8, False)
    coil(-1.88, 6, .95, .34, 90)
    block(1.4, 9.6, .05, .85, .8, 1.1, orange, bevel=.04)


@piece('Yard crane of Rime Bay, 9 m: an ochre jib on a post, a block of ice on its hook')
def jib():
    tier(0, 0, -1, .9, 2.4, 2.4, 1.9, 1.9, stone, bevel=.08)
    lathe(0, 0, [(.5, .9), (.42, 7.4), (.6, 7.4), (.6, 7.9), (0, 7.9)], ochre, 12)
    solid(0, 0, 4, 1, 1, 7.6)
    boom((-1.6, 0, 7.5), (8.6, 0, 8.6), (.5, .8), (.34, .4), ochre)
    bar((0, 0, 9.4), (6.4, 0, 8.6), .07, steel, 5)
    bar((0, 0, 7.8), (0, 0, 9.4), .16, ochre, 6)
    box(-1.6, 0, 7.3, 1.1, 1.1, 1.1, steel)
    bar((7.8, 0, 8.4), (7.8, 0, 3.6), .035, dark, 4)
    iceblock(7.8, 0, 2.2, 1.3, 1.3, 1.2, 20, True)
    with fine():
        for a, b in ((-.6, 0), (.6, 0)):
            bar((7.8, 0, 3.9), (7.8+a, b, 3.4), .03, dark, 4)
    box(.9, 0, 1.7, .5, .7, 1.4, blue)


@piece('Way sign at Rime Bay')
def sign_rime():
    _sign((('DAVIT', 1), ('MORAINE', 1), ('FIR SADDLE', -1), ('BREAKERS', -1)))


if __name__ == '__main__':
    want = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    for name in want or PIECES:
        make, text = PIECES[name]
        make()
        fk.export(name, text)
    fk.done()
