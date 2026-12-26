"""The Compact's south shore and its last camp (docs/visual/frontier/towns, posts): Low Wharf (C3), Bell Sound (C4),
Kelp (C7) and Moraine (C8), with the helpers of compact_places.py and compact_west.py. struct.compact.<piece>.

Blender 4.5 -b --python art/tools/bpy/compact_coast.py -- [piece ...]      (all, or those named)
"""
import math
import random
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import compact_west as cw
import station_kit as sk
from compact_west import *   # finishes, helpers, and the geometry of frontier_kit
from compact_west import _counter
fk, fc = cw.fk, cw.fc

fk.SOURCE = 'compact_coast.py'
PIECES = {}
slate = paint('Blue slate', '456a9c', tex='ribs', span=5)
tile = paint('Red tile', 'b9603f', tex='ribs', span=5)
brass = paint('Siren brass', 'c9953f', .34, .75)
kelp = paint('Kelp', '8a8a34', .7)
kelp_dark = paint('Kelp in shade', '5d6426', .7)
tarp = paint('Blue tarpaulin', '2f66bd', tex='cloth')
hull_ = paint('Barge black', '3a4046', .7, .2, tex='plate')
rustred = paint('Red lead', '9a4a34', .8, .1, tex='plate')
granite_ = paint('Granite', 'b4aea6', .9, tex='tarmac', span=7)
granite_dark = paint('Granite, broken face', '938d88', .9, tex='tarmac', span=5)
tent_ = paint('Tent canvas', 'd9cfb4', tex='cloth')
tent_blue = paint('Tent blue', '3c62a0', tex='cloth')
net = paint('Net', '59705f', .95, tex='cloth')


def piece(text):
    def put(f):
        PIECES[f.__name__.rstrip('_')] = (f, text)
        return f
    return put


def pitched(x0, y0, x1, y1, eave, ridge, axis='y', over=.6, out=slate, inn=lining, t=.28, trim=blue):
    """A gabled roof over a rectangle, its ridge along `axis`. Returns the height of its underside over X (or Y)."""
    if axis == 'y':
        m, half, lo, hi = (x0+x1)/2, (x1-x0)/2, y0-over, y1+over
        P = lambda u, v, z: (m+u, v, z)
        turn = 0
    else:
        m, half, lo, hi = (y0+y1)/2, (y1-y0)/2, x0-over, x1+over
        P = lambda u, v, z: (v, m+u, z)
        turn = 90
    s = (ridge-eave)/half
    U, E = half+over, eave-over*s
    n = Vector((s, 0, 1)).normalized()
    for k in sides:
        o = Vector(P(k*n.x, 0, n.z))-Vector(P(0, 0, 0))
        face([P(0, lo, ridge), P(0, hi, ridge), P(k*U, hi, E), P(k*U, lo, E)], out, o)
        face([P(0, lo, ridge-t), P(0, hi, ridge-t), P(k*U, hi, E-t), P(k*U, lo, E-t)], inn, -o)
        face([P(k*U, lo, E), P(k*U, hi, E), P(k*U, hi, E-t), P(k*U, lo, E-t)], trim, Vector(P(k, 0, 0))-Vector(P(0, 0, 0)))
        for v, q in ((lo, -1), (hi, 1)):
            face([P(0, v, ridge+.08), P(k*U, v, E+.08), P(k*U, v, E-t-.12), P(0, v, ridge-t-.12)], trim, Vector(P(0, q, 0))-Vector(P(0, 0, 0)))
        c = P(k*U/2, (lo+hi)/2, (ridge+E-t)/2)
        a = math.degrees(math.atan2(ridge-E, U))
        if axis == 'y':
            solid(*c, math.hypot(U, ridge-E), hi-lo, t, 0, 0, k*a)
        else:
            solid(*c, hi-lo, math.hypot(U, ridge-E), t, 0, -k*a)
    c = P(0, (lo+hi)/2, ridge+.06)
    box(*c, .5 if axis == 'y' else hi-lo, hi-lo if axis == 'y' else .5, .2, trim)
    return lambda u: ridge-t-abs(u-m)*s


def gablewall(at, a, b, z0, under, k, axis='y', out=stone, inn=lining, t=.4, hard=True):
    """The triangle that closes a pitched roof at v = at; k: which way it looks."""
    m = (a+b)/2
    P = (lambda u, v, z: (u, v, z)) if axis == 'y' else (lambda u, v, z: (v, u, z))
    o = Vector(P(0, k, 0))
    ring = [(a, z0), (b, z0), (b, max(z0+.01, under(b))), (m, under(m)), (a, max(z0+.01, under(a)))]
    face([P(u, at+k*t/2, z) for u, z in ring], out, o)
    face([P(u, at-k*t/2, z) for u, z in ring], inn, -o)
    if hard:
        for i in range(4):
            u0, u1 = a+(b-a)*i/4, a+(b-a)*(i+1)/4
            h = under((u0+u1)/2)
            if h > z0+.2:
                c = P((u0+u1)/2, at, (z0+h)/2)
                solid(*c, (u1-u0) if axis == 'y' else t, t if axis == 'y' else (u1-u0), h-z0)


def boat_hull(x, y, z, long, wide, deep, color=hull_, low=rustred, turn=0, floor=wood, hard=True):
    """A barge's hull along Y: square, its ends raked; z is its deck."""
    def p(a, b, c):
        return (*off(x, y, turn, a, b), z+c)
    L, B = long/2, wide/2
    d = deep
    ring0 = [(-B, -L), (B, -L), (B, L), (-B, L)]
    mid = [(-B, -L+.2), (B, -L+.2), (B, L-.2), (-B, L-.2)]
    ring1 = [(-B*.92, -L+1.9), (B*.92, -L+1.9), (B*.92, L-1.9), (-B*.92, L-1.9)]
    c = Vector(p(0, 0, 0))
    for i in range(4):
        j = (i+1) % 4
        o = Vector(p(*[(ring0[i][q]+ring0[j][q])/2 for q in (0, 1)], 0))-c
        face([p(*ring0[i], 0), p(*ring0[j], 0), p(*mid[j], -d*.4), p(*mid[i], -d*.4)], color, o)
        face([p(*mid[i], -d*.4), p(*mid[j], -d*.4), p(*ring1[j], -d), p(*ring1[i], -d)], low, o+Vector((0, 0, -1)))
    face([p(*q, -d) for q in ring1], low, (0, 0, -1))
    face([p(*q, 0) for q in ring0], floor, (0, 0, 1))
    for k in sides:
        box(*p(k*(B-.08), 0, .12), .2, long, .34, color, turn)
        with fine():
            box(*p(k*(B+.04), 0, -.18), .12, long, .16, ochre, turn)
            for i in range(3):
                q = -L*.6+L*.6*i
                a = p(k*(B+.12), q, -.55)
                lathe(a[0], a[1], [(.3, a[2]-.4), (.36, a[2]-.1), (.3, a[2]+.35)], dark, 8, True)
    for k in sides:
        box(*p(0, k*(L-.08), .12), wide, .2, .34, color, turn)
    if hard:
        solid(*p(0, 0, -d/2), wide, long, d, turn)


# ==== C3 Low Wharf: freight over the heads of the people on the quay ==========================================

LOW = -4.   # the lower quay

@piece('Barge shed of Low Wharf, 48 x 30 m: from the street one comes in over the stores, on the water side its floor lies four metres lower and a barge stands there on its cradle; galleries, an undercroft, a crane walk under the roof')
def bargeshed():
    F = LOW+.08
    H, E, R = 7.4, 11.4, 15.2
    fk.pit(-24.6, -18, 12, 1)
    plinth(-24, 1.2, 12, 15)
    plinth(12, -15, 24, 15)
    fk.slab(-24, -16.4, 12, 1.2, F, tar, .5, stone, grit)
    # Between low and high: the old quay wall runs through the house.
    fk.wall((-23.8, 1.2), (12, 1.2), F, 3.8, stone, stone, t=.5)
    block(12.2, -7, -8, -.1, .5, 16.6, stone)
    block(18, -15, -8, -.1, 12, .5, stone)
    # The nave.
    fk.wall((12, 14.8), (-12, 14.8), 0, E, stone, lining, openings=[dict(bay(0, 6, 5.2), shutter=blue), door(6.6, 1.8, leaf=blue), window(-7, 3, 1.4, 6.8), window(7, 3, 1.4, 6.8), window(0, 4, 1.4, 6.8)])
    under = pitched(-12.2, -15, 12.2, 15, E, R)
    gablewall(14.8, -12, 12, E, under, 1)
    gablewall(-14.8, -12, 12, E, under, -1)
    for k, y in ((1, 15.06), (-1, -15.06)):
        for i in (-1, 0, 1):
            pane(i*3.2, y-.04*k, 12.3+(0 if i else .5), 2.4, 1.3, 90-90*k, lit)
    # Its mouth on the water: two piers, a beam, the gate rolled up under it.
    fk.wall((-12, -14.8), (-7.6, -14.8), F, E-F, stone, lining, openings=[window(0, 1.8, 1.5, 9)])
    fk.wall((7.6, -14.8), (12, -14.8), F, E-F, stone, lining, openings=[door(0, 1.6, leaf=blue), window(0, 1.8, 1.5, 9)])
    fk.wall((-7.6, -14.8), (7.6, -14.8), 4.9, E-4.9, stone, lining, openings=[window(-4, 4, 1.4, 2.2, pane=clear, bars=2), window(4, 4, 1.4, 2.2, pane=clear, bars=2)])
    box(0, -15.5, 5.6, 17, 1.4, 1.5, blue, bevel=.1)
    solid(0, -15.5, 5.6, 17, 1.4, 1.5)
    letters('LOW WHARF', 0, -16.22, 5.6, 1.1, 180, white)
    box(0, -14.4, 5.1, 14.8, .6, .8, shut)
    for s in sides:
        tier(s*9.6, -15.6, -9, E+2.2, 3.4, 3.6, 2.4, 2., stone, bevel=.14)
        lamps(s*9.6, -15.6, E+2.2, 180, 1.15, .8)
        banner(s*9.6, -17, 9.6, 180, 1.5, 4.6)
        tier(s*10.4, 15.6, -1.5, E+1.6, 2.8, 3, 2., 1.8, stone, bevel=.12)
        lamps(s*10.4, 15.5, E+1.6, 0, .95, .8)
        banner(s*10.4, 16.8, 8.4, 0, 1.4, 4.4)
        for y in (-9.4, -3, 5.6, 11):
            pier(s*12.2, y, H, E, 90*s, .9, .9)
    lintel(0, 15, 5.5, 8, 0, 1.1, 1.3)
    with fine():
        for k in (-1, 0, 1):
            box(k*4.4, -16., 4.8, 2, .3, .1, amber)
            box(k*2, 15.8, 5.46, 1.4, .3, .08, amber)
    # The wings: stores to the west over the undercroft, the workshop to the east on solid ground.
    fk.wall((-12, 14.6), (-12, -14.6), .08, E-.08, stone, lining, openings=[door(-9.6, 2.4, 2.8), door(4, 1.8), dict(at=-3, w=1.6, lo=H-.08, hi=H+2.4, leaf=None, frame=True, pane=None)], t=.35)
    fk.wall((12, -14.6), (12, 14.6), .08, E-.08, stone, lining, openings=[door(9.6, 2.4, 2.8), door(-4, 1.8), door(-11.4, 1.6)], t=.35)
    fk.wall((-12, 1), (-12, -14.6), F, -F-.3, stone, lining, openings=[door(-1.4, 2.4, 2.6), window(4.4, 2, 1.1, 1.2)], t=.35)
    hall(-18, 0, 12, 30, 0, H-.3, stone, lining, skip='e',
         n=[bay(-18+18, 5.6, 5, shutter=blue)], s=[window(-3, 2.6, 1.4, 1.1), window(3, 2.6, 1.4, 1.1)],
         w_=[door(8, 1.8, leaf=blue), window(1, 3, 1.4, 1.2), window(-6, 3, 1.4, 1.2), window(-11.4, 2.4, 1.4, 1.2)])
    hall(18, 0, 12, 30, 0, H-.3, stone, lining, skip='w',
         n=[door(3, 1.8, leaf=blue), window(-2, 3, 1.4, 1.2)], s=[window(-3, 2.6, 1.4, 1.1), window(3, 2.6, 1.4, 1.1)],
         e=[door(-5, 1.8, leaf=blue), window(2, 3, 1.4, 1.2), window(9.6, 3, 1.4, 1.2)])
    fk.wall((-23.8, 1), (-23.8, -14.8), F, -F-.3, stone, lining, openings=[window(0, 2.4, 1, 1.5)])
    fk.wall((-23.8, -14.8), (-12, -14.8), F, -F-.3, stone, lining, openings=[door(-2.6, 2, 2.5, leaf=blue), window(2.8, 2.4, 1, 1.5)])
    slab(-24, -15, -12, 1.4, .08, indoor, .36, lining, stone)
    for s in sides:
        crown_wall(12, 30, H, 1.05, .5, x=s*18, gaps=[('w' if s > 0 else 'e', -15, 15)]+([('w', 12.5, 14.5)] if s < 0 else []))
        for y in (-14, -8, -1.6, 5.6, 13) if s > 0 else (-14, -8.6, -3.2):
            pier(s*24, y, -9 if y < 0 else -1.5, H, 90*s, 1.3, 1.4)
        for x in (13.4, 18.4, 22.8):
            pier(s*x, -15, -9, H, 180, 1.2, 1.3)
        box(s*18, 15.1, 5.55, 11.6, .24, .6, blue)
    # Up on the outside, to the roof of the stores, and from there in under the ridge.
    hx, hy = stairs(-25.1, 1.6, 0, H, 0, steel, hand=ochre, rails='l', step=grate)
    slab(-26., hy, -24, hy+1.8, H, grate, .16, steel)
    rail([(-24.3, hy+1.75), (-25.95, hy+1.75), (-25.95, hy)], H, ochre)
    block(-25.8, hy+1.6, -1.5, H-.16, .18, .18, steel)
    # Inside, high: the crane walk, from that door along the west side, and a flight down to the street floor.
    slab(-11.8, -13.6, -10.3, 4.4, H, grate, .16, steel)
    rail([(-10.35, -13.5), (-10.35, 4.3)], H, ochre)
    rail([(-11.7, -13.55), (-10.4, -13.55)], H, ochre)
    stairs(-11.05, 4.4+(H-.08)/SL, .08, H, 180, steel, w=1.4, hand=ochre, rails='l', step=grate)
    for s in sides:
        box(s*10.1, 0, 9.4, .4, 29, .6, ochre)
    girder((-10, -6), (10, -6), 9.9)
    with fine():
        bar((-2.8, -6, 7.9), (-2.8, -6, .2), .03, dark, 5)
    # The galleries on both sides of the barge, and the ways down.
    for s in sides:
        slab(min(s*9.9, s*11.8), -7 if s < 0 else -13.8, max(s*9.9, s*11.8), 1.2, .08, grate, .16, steel)
    rail([(-9.95, 1.), (-9.95, -6.9)], .08, ochre)
    rail([(9.95, -4.9), (9.95, -13.7), (11.7, -13.7)], .08, ochre)
    stairs(-10.8, -7-(.08-F)/SL, F, .08, 0, steel, hand=ochre, rails='r', step=grate)
    stairs(8.9, 1.2-(.08-F)/SL, F, .08, 0, steel, hand=ochre, rails='l', step=grate)
    rail([(-9.95, 1.35), (-5, 1.35)], .08, ochre)
    rail([(-1, 1.35), (8, 1.35)], .08, ochre)
    with fine():
        box(-3, 1.4, .1, 4, .3, .02, ochre)
    # The barge on its cradle, her side open for the welders.
    boat_hull(-2.2, -7.2, F+3.1, 13.6, 5, 2.2, blue, rustred)
    for y in (-11.4, -7.2, -3):
        block(-2.2, y, F, F+.92, 4.4, .6, wood)
        for k in sides:
            box(-2.2+k*2.4, y, F+1.2, .3, .5, 1.5, ochre)
    box(-2.2, -11.6, F+4.2, 3, 2.4, 2.2, ivory, bevel=.1, hard=True)
    pane(-2.2, -10.4, F+4.7, 2.4, .8, 0, glass)
    with fine():
        for k in sides:
            box(-2.2+k*1.5, -7, F+.05, .16, 15.6, .1, steel)
        for i, (a, b) in enumerate(((-9.4, 1.4), (-6, 1.2), (-4.4, 1.5))):
            box(.34, a, F+2.2-.4*(i % 2), .02, b, 1., rustred)
    for x, y in ((1.6, -9), (1.6, -3.6)):              # stagings along her side
        for k in sides:
            for q in sides:
                bar((x+q*.5, y+k*1.2, F), (x+q*.5, y+k*1.2, F+1.7), .05, steel, 5)
        box(x, y, F+1.1, 1.2, 2.8, .08, wood)
        solid(x, y, F+.6, 1.2, 2.8, 1.1)
    # Below: what she needs. The point stands between two rows of cases beside her.
    for y in (-12.6, -9.9):
        bench(11.1, y, F, 270, 2.2)
    case(5.4, -9.8, F, 1.4, 2.2, 1.1, ivory)
    case(5.2, -3.8, F, 1.6, 1.4, 1.9, blue)
    case(8, -7.4, F, 1.3, 1.3, 1.1, orange)
    genset(7.8, .1, F, 180, 2.8)
    for i in range(5):
        coil(3+i*.75, .86, F+2, .34, 180, (rope, orange, ivory)[i % 3])
    # The undercroft: ropes, chains, barrels, dry and half dark.
    for y in (-11.6, -7.6):
        bay_rack(-18.4, y, F, 0, 6.4, 2.9, seed=int(-y), bays=2, levels=2, cold=False)
    for x in (-21, -15):
        block(x, -3.6, F, -.3, .7, .7, stone)
    for i in range(5):
        lathe(-22.8, -2.6+i*.72, [(.3, F), (.36, F+.45), (.3, F+.9), (0, F+.9)], (rust, blue, wood)[i % 3], 10, False)
    solid(-22.8, -1.2, F+.45, .7, 3.6, .9)
    reel(-15.4, -.6, F, .8, 90)
    strips([(-18, -13), (-18, -9.6), (-18, -4), (-14, -1)], -.34, 0, 2)
    # The stores, on the street's floor: the truck stands between them.
    for y in (-12.6, -9.2, -5.8):
        bay_rack(-18, y, .08, 0, 8.4, 5, seed=int(-y), cold=False)
    bay_rack(-22.6, 3, .08, 90, 6, 5, seed=3, bays=2, cold=False)
    pallet_spot(1, -14.2, -2.4)
    pallet_spot(2, -16.4, -2.4)
    pallet_spot(3, -14.2, 2)
    pallet_spot(4, 4, 4.6)
    desk(-13.4, 5.6, .08, 270, 2.2)
    # The street hall: scales, a counter, what goes down to the barge.
    fc.table(6, 8, .08, 2.4, 1.1)
    case(-6, 4, .08, 2, 1.4, 1.2, ivory)
    case(-7.4, 9.4, .08, 1.4, 1.4, 2, blue)
    case(4.8, 11.6, .08, 1.6, 1.3, 1.1, orange)
    supplies_(-3, 4.4)
    # The workshop: propellers, a lathe, bunks for the crew behind.
    fk.wall((12.2, -1.6), (23.7, -1.6), .08, H-.4, lining, openings=[door(3.6, 1.6)], t=.24)
    for y in (2.2, 6.4):
        bench(23.1, y, .08, 270, 2.6)
    for i, x in enumerate((14.4, 16.4)):
        propeller(x, 13.9, 1.6, .85, 0)
    case(17.6, 5, .08, 1.4, 2.6, 1.2, ochre)
    rack(13, 4.4, .08, 90, 2.6, seed=6)
    for y in (-13.6, -11.2, -8.8):
        cot(22.4, y, .08, 90, (canvas, tarp)[y > -11])
    lockers(17, -14.4, .08, 0, 6)
    fc.table(16.6, -8, .08, 2.4, 1.2)
    desk(16.2, -2.2, .08, 180, 2.4)
    strips([(s*18, y) for s in sides for y in (-11, -6, 1.6, 8, 12)], H-.35, 0, 2.6)
    strips([(x, y) for x in (-6, 6) for y in (-11, -4, 4, 11)], 9., 90, 3)
    for k in sides:
        vent(k*18, 6, H, 3, 2.2, 1.3)
        vent(k*19.4, -9, H, 2.4, 3, 1.1)
    mast(20.6, 12.4, H, 7)
    point('bay', -18, 9.2, .08)
    point('door', 0, 14, .08)
    point('door.2', -6.6, 14.4, .08)
    point('door.3', 21, 14.4, .08)
    point('door.4', -23.4, 8, .08, 270)
    point('door.5', 23.4, -5, .08, 90)
    point('door.6', 4, -14.4, F, 180)
    point('door.7', -20.5, -14.4, F, 180)
    point('door.8', -12.6, 3, H, 270)
    point('work.1', 9.8, -12.6, F, 90)
    point('work.2', 21.8, 6.4, .08, 90)
    point('work.3', 6, 9.4, .08, 180)
    point('work.4', -14.4, 5.6, .08, 90)
    point('work.5', 2.8, -6.3, F, 270)
    point('post.1', -2.4, 17.6)
    point('post.2', 10.8, -9, .08, 270)
    point('post.3', -11, -2, H, 90)
    point('capture', 6.6, -7.9, F)
    point('spawn', 19, -10.4, .08)
    point('roof', -18, 0, H)


def supplies_(x, y, z=.08):
    for i, (a, b, c) in enumerate(((0, 0, ivory), (1.1, .1, blue), (.5, 1.1, wood))):
        case(x+a, y+b, z, .95, .95, .9, c)
    case(x+.4, y+.2, z+.9, .9, .9, .7, orange)


def propeller(x, y, z, r, turn=0):
    """A brass screw against a wall."""
    with fine():
        for i in range(4):
            a = math.pi/2*i+.3
            for k in sides:
                pts = [(0, 0), (r*.5*math.cos(a-.5), r*.5*math.sin(a-.5)), (r*math.cos(a-.1), r*math.sin(a-.1)), (r*.95*math.cos(a+.35), r*.95*math.sin(a+.35)), (r*.4*math.cos(a+.6), r*.4*math.sin(a+.6))]
                n = off(0, 0, turn, 0, k)
                face([(*off(x, y, turn, p, .1+k*.03), z+q) for p, q in pts], brass, (*n, 0))
        fk.sk.tube([(*off(x, y, turn, 0, 0), z), (*off(x, y, turn, 0, .26), z)], .16, brass, 10)


@piece('Freight ramp of Low Wharf, 46 m along -Y: from the street over the heads of the people on the lower quay, rising to a loading head over the water; its two gate towers carry the lamps one steers by')
def freightramp():
    W, T, B = 8., 2.4, -12.
    fk.pit(-9, -48, 9, -.2)
    fk.ramp(0, 0, .06, T, 180, W, 24, tar, stone, deep=.9)
    fk.slab(-W/2, -36, W/2, -23.9, T, tar, .9, stone, stone)
    fk.slab(-8, -46, 8, -36, T, deck, .8, stone, ivory)
    # What carries it: a wall at the street, then arms on piers; between them one walks through on the quay.
    block(0, -.9, -5, -.9, W, 1.8, stone)
    for y, z in ((-9, .02), (-18, .92), (-27.4, T-.9), (-36.5, T-.8), (-44.4, T-.8)):
        for s in sides:
            tier(s*2.9, y, B, z-.9, 1.7, 1.9, 1.3, 1.5, stone, bevel=.08)
        box(0, y, z-.75 if y > -20 else z-.4, W+.3, 1.5, 1.1 if y > -20 else .8, stone, bevel=.08)
    # Kerbs one can duck behind, with a cobalt rail.
    for s in sides:
        n = 6
        for i in range(n):
            y = -24*(i+.5)/n
            z = .06+(T-.06)*(i+.5)/n
            box(s*3.8, y, z+.3, .36, 24/n+.05, .8, ivory, 0, -math.degrees(math.atan2(T, 24))*1)
            solid(s*3.8, y, z+.3, .36, 24/n+.05, .8, 0, -math.degrees(math.atan2(T, 24)))
        rail([(s*3.8, -.2, .75), (s*3.8, -23.8, T+.7)], 0, blue, .5, 3, hard=False)
        block(s*3.8, -30, T, T+.72, .36, 12, ivory)
        rail([(s*3.8, -24.2), (s*3.8, -35.8)], T+.7, blue, .5, 3, hard=False)
    # The gate.
    for s in sides:
        tier(s*6.4, -28, B, 13.4, 4.4, 5, 2.9, 3.2, stone, bevel=.18)
        tier(s*6.4, -28, 9.7, 10.9, 3.7, 4.1, 3.6, 4, blue, bevel=.06, hard=False)
        lamps(s*6.4, -28, 13.4, 0, 1.35, .82)
        banner(s*6.4, -25.9, 9., 0, 1.7, 5)
        banner(s*6.4, -30.2, 9., 180, 1.7, 5)
        with fine():
            for z in (3.6, 6):
                box(s*4.5, -28, z, .2, .5, .5, amber)
    box(0, -28, 9.2, 9.6, 2.2, 1.9, stone, bevel=.15, hard=True)
    box(0, -28, 10.4, 9.8, 2.6, .5, blue, bevel=.08)
    letters('FREIGHT', 0, -26.9, 9.2, 1.1, 0, blue)
    letters('LOW WHARF', 0, -29.1, 9.2, 1.1, 180, blue)
    with fine():
        for k in (-1, 0, 1):
            box(k*2.4, -28, 8.2, 1.5, .5, .1, amber)
        for y in range(-22, 0, 4):
            box(0, y, .06+(T-.06)*(-y)/24+.02, .16, 1.8, .02, ochre, 0, -math.degrees(math.atan2(T, 24)))
    # The head: a slewing crane, cases that wait, a way down to the quay.
    rail([(-7.9, -36.2), (-7.9, -39)], T, ochre)
    rail([(-7.9, -43.4), (-7.9, -45.9), (-3, -45.9)], T, ochre)
    rail([(3, -45.9), (7.9, -45.9), (7.9, -36.2), (4.2, -36.2)], T, ochre)
    with fine():
        for x in (-2.9, 2.9):
            box(x, -45.9, T+.05, .2, .3, .1, ochre)
    lathe(5.4, -43, [(1.1, T), (1.1, T+.5), (.6, T+.5), (.5, T+4.4), (.8, T+4.6), (.8, T+5)], ochre, 14, False)
    solid(5.4, -43, T+2.4, 1.3, 1.3, 4.8)
    boom((5.4, -43, T+4.8), (-1.4, -50, T+8.4), (.8, .8), (.4, .4), ochre)
    boom((5.4, -43, T+4.8), (7.4, -41, T+5.4), (.9, .9), (1.1, 1.1), steel)
    with fine():
        bar((-1.4, -50, T+8.2), (-1.4, -50, T+2.6), .03, dark, 5)
        box(-1.4, -50, T+2.4, .4, .3, .6, ochre)
    case(-5.6, -37.6, T, 1.4, 1.4, 1.1, ivory)
    case(-6.4, -44.4, T, 1.6, 1.3, 1.1, blue)
    case(1.6, -44.8, T, 1.4, 1.2, 1.1, wood)
    hx, hy = stairs(-9., -40.6+(T-LOW-.08)/SL, LOW+.08, T, 180, steel, hand=ochre, rails='r', step=grate)
    slab(-9.9, -43.4, -7.9, hy, T, grate, .16, steel)
    rail([(-9.85, hy), (-9.85, -43.35), (-8, -43.35)], T, ochre)
    slab(-10.2, -33, -7.9, -28.6, LOW+.08, grate, .3, steel)
    # Under it, on the quay, light.
    with fine():
        for y in (-5, -13.5, -22.5):
            box(0, y, -1.5 if y > -10 else -.6, 1.2, .5, .1, steel)
            box(0, y, -1.58 if y > -10 else -.68, .9, .34, .08, amber)
    point('roof', 0, -40, T)


@piece('Barge of Low Wharf, 26 x 7 m, bow to +Y, its deck at 0: containers and white tanks in nets, a wheelhouse aft')
def barge():
    boat_hull(0, 0, 0, 26, 7, 2.4)
    box(0, -10.4, 1.5, 4.6, 3.6, 3, ivory, bevel=.12, hard=True)
    raked((2.1, -8.55), (-2.1, -8.55), 1.6, 2.7, .18, 1.4)
    box(0, -10.4, 3.1, 5, 4, .2, blue, bevel=.05)
    lathe(1.2, -11, [(.22, 3.1), (.22, 4.5), (.3, 4.5), (.3, 4.7), (0, 4.7)], ochre, 10, False)
    mast(-1.2, -10.8, 3.2, 3)
    for i, (y, c, e) in enumerate(((-5.4, orange, ivory), (-.2, blue, blue), (5., ivory, blue))):
        box(-1.75, y, 1.3, 2.5, 4.9, 2.6, c, bevel=.05)
        solid(-1.75, y, 1.3, 2.5, 4.9, 2.6)
        if i == 1:
            box(-1.75, y, 3.6, 2.5, 4.9, 1.9, ivory, bevel=.05)
            solid(-1.75, y, 3.6, 2.5, 4.9, 1.9)
        with fine():
            for k in range(8):
                for q in sides:
                    box(-1.75+q*1.27, y-2.1+k*.6, 1.3, .05, .12, 2.3, steel)
    for i, y in enumerate((-5.6, -3.2, 3, 5.6)):
        fk.sk.tube([(1.1, y, .85), (3, y, .85)], .8, ivory, 14)
        solid(2.05, y, .8, 2, 1.6, 1.6)
        with fine():
            for x in (1.4, 2.05, 2.7):
                lathe_ring(x, y, .85, .83, ochre)
    for x, y in ((1.4, -.2), (2.5, .6), (1.7, 1.2)):
        case(x, y, 0, 1., .9, .9, (wood, canvas, blue)[int(x*2) % 3])
    for k in sides:
        for y in (-12.4, 12.2):
            lathe(k*2.6, y, [(.16, 0), (.14, .4), (.24, .5), (.24, .6)], steel, 8, False)
        coil(k*1.6, 11.6, .45, .4, 0)
    box(0, 10, .5, 1.6, 1.2, 1, ochre, bevel=.06, hard=True)
    rail([(-3.3, 9), (-3.3, 12.8)], 0, ochre, 1, 2)
    rail([(3.3, 9), (3.3, 12.8)], 0, ochre, 1, 2)


def lathe_ring(x, y, z, r, color):
    """A band round a tank that lies along X."""
    n = 14
    for i in range(n):
        a, b = math.tau*i/n, math.tau*(i+1)/n
        bar((x, y+r*math.sin(a), z+r*math.cos(a)), (x, y+r*math.sin(b), z+r*math.cos(b)), .04, color, 4)


@piece('Flat barge, 22 x 7 m, half empty: timber, nets and a small crane; its deck is at 0')
def barge_flat():
    boat_hull(0, 0, 0, 22, 7, 2.2, blue, rustred)
    for i in range(3):
        for k in range(3-i):
            box(-1.6+k*.02, -4.6, .3+i*.5, 2.6-.5*i, 5.6, .46, wood)
    solid(-1.6, -4.6, .75, 2.6, 5.6, 1.5)
    lathe(1.8, 6.6, [(.7, 0), (.7, .8), (.4, .8), (.35, 3), (.5, 3), (.5, 3.4)], ochre, 12, False)
    solid(1.8, 6.6, 1.6, .9, .9, 3.2)
    boom((1.8, 6.6, 3.2), (-1.6, 1.4, 6), (.5, .5), (.3, .3), ochre)
    with fine():
        bar((-1.6, 1.4, 5.9), (-1.6, 1.4, 1.5), .025, dark, 4)
    case(-1.6, 1.4, 0, 1.5, 1.5, 1.2, ivory)
    creelstack(1.6, -1, 0, 3, 2, 2, 5)
    creelstack(-1.8, 7.6, 0, 2, 2, 1, 9)
    box(1.7, -8.4, .9, 2.6, 2.6, 1.8, orange, bevel=.08, hard=True)
    pane(1.7, -7.12, 1.1, 1.8, .7, 0, glass)
    for k in sides:
        for y in (-10.4, 10.2):
            lathe(k*2.6, y, [(.16, 0), (.14, .4), (.24, .5), (.24, .6)], steel, 8, False)


def creel(x, y, z, turn=0, color=net):
    """A crab pot: a half round of net on a wooden floor."""
    w, d, h = 1.1, .72, .52
    def p(a, b, c):
        return (*off(x, y, turn, a, b), z+c)
    n = 4
    box(*p(0, 0, .03), w, d, .06, wood, turn)
    arc_ = [(d/2*math.cos(math.pi*i/n), .06+h*math.sin(math.pi*i/n)) for i in range(n+1)]
    for (a, b), (c, e) in zip(arc_, arc_[1:]):
        o = Vector(p(0, a+c, b+e))-Vector(p(0, 0, 0))
        face([p(-w/2, a, b), p(w/2, a, b), p(w/2, c, e), p(-w/2, c, e)], color, o)
    for k in sides:
        face([p(k*w/2, a, b) for a, b in arc_], color, Vector(p(k, 0, 0))-Vector(p(0, 0, 0)))
    with fine():
        for q in (-w/2, w/2):
            for (a, b), (c, e) in zip(arc_, arc_[1:]):
                bar(p(q, a*1.02, b*1.02), p(q, c*1.02, e*1.02), .03, wood, 3)


def creelstack(x, y, z, nx=3, ny=2, nz=2, seed=0):
    rng = random.Random(seed)
    for k in range(nz):
        for i in range(nx):
            for j in range(ny):
                if k == nz-1 and rng.random() < .3:
                    continue
                creel(x+(i-(nx-1)/2)*1.14, y+(j-(ny-1)/2)*.76, z+k*.56, rng.choice((0, 180, 3)), (net, net, orange, tarp)[rng.randrange(4)])
    solid(x, y, z+nz*.28, nx*1.14, ny*.76, nz*.56)


@piece('Crab pots, stacked chest high, 3.6 m, with a buoy and a rope')
def creels():
    creelstack(0, 0, 0, 3, 2, 3, 3)
    for i, (x, y) in enumerate(((2.1, .2), (-2., -.3))):
        lathe(x, y, [(0, 0), (.24, .1), (.3, .3), (.2, .52), (0, .6)], (orange, ivory)[i], 10)
    coil(2.1, -.5, .12, .3, 0)


@piece('Crab pots, a low row, 4 m: cover for one who kneels')
def creels_low():
    creelstack(0, 0, 0, 4, 1, 2, 8)


@piece('Mooring posts with rope between them, 9 m, at the edge of a quay')
def ropeposts():
    xs = (-4.5, -1.5, 1.5, 4.5)
    for x in xs:
        lathe(x, 0, [(.24, -.3), (.22, .8), (.3, .84), (.3, .98), (.12, 1.06), (0, 1.06)], pole, 8, False)
        solid(x, 0, .5, .46, .46, 1.1)
    with fine():
        for a, b in zip(xs, xs[1:]):
            pts = [(a+(b-a)*i/6, 0, .82-.34*math.sin(math.pi*i/6)) for i in range(7)]
            for p, q in zip(pts, pts[1:]):
                bar(p, q, .045, rope, 5)


@piece('Quay wall between the street and the lower quay, 12 m, four metres high: battered stone, ladders of light, a kerb with a rail above; its top at 0, its face to +Y')
def quaywall():
    _quaywall()
    rail([(-6, 0), (6, 0)], .5, blue, .7, 2)


@piece('Quay wall, 6 m')
def quaywall_6():
    tier(0, -1.2, LOW-1, -.02, 6, 2.6, 6, 2.2, stone)
    box(0, .02, -.3, 6, .34, .5, blue, bevel=.05)
    block(0, -.1, -.4, .5, 6, .5, ivory, bevel=.05)
    slab(-3, -2.3, 3, -.3, .06, deck, .2)
    rail([(-3, 0), (3, 0)], .5, blue, .7, 2)
    with fine():
        box(0, .24, -1.3, .8, .14, .22, steel)
        box(0, .3, -1.36, .6, .1, .12, amber)


def _quaywall(gap=None):
    tier(0, -1.2, LOW-1, -.02, 12, 2.6, 12, 2.2, stone)
    for x in (-4, 4):
        pier(x, .02, LOW-1, -.2, 0, 1.3, .7)
    box(0, .02, -.3, 12, .34, .5, blue, bevel=.05)
    for a, b in ((-6, 6),) if gap is None else ((-6, gap[0]), (gap[1], 6)):
        block((a+b)/2, -.1, -.4, .5, b-a, .5, ivory, bevel=.05)
    slab(-6, -2.3, 6, -.3, .06, deck, .2)
    with fine():
        for x in (-1.6, 1.6):
            box(x, .24, -1.3, .8, .14, .22, steel)
            box(x, .3, -1.36, .6, .1, .12, amber)
        for i in range(4):
            box(-5.2+i*.12, .2, -2.6, .05, .06, 2.6, (rust, steel, white_pipe, blue)[i])


@piece('Quay wall, 12 m, with a flight of 1.8 m from the street to the lower quay')
def quaywall_steps():
    _quaywall(gap=(-5.4, -3.4))
    rail([(-3.3, 0), (6, 0)], .5, blue, .7, 2)
    x0 = -3.4+(.06-LOW)/SL
    slab(-5.4, -.4, -3.4, 1.9, .06, deck, .5, stone, stone)
    block(-4.4, .9, LOW-1, -.4, 2, 2, stone)
    rail([(-5.35, .2), (-5.35, 1.85), (-3.5, 1.85)], .06, ochre)
    stairs(x0, .95, LOW+.08, .06, 270, stone, 1.8, hand=ochre, rails='r', step=stone, shut=True)


@piece('Edge of the lower quay, 12 m: a kerb, bollards, tyres; its floor at 0, eight metres of stone below; the water is at +Y')
def wharf():
    tier(0, -1.8, -8, -.5, 12, 4.6, 12, 4.2, stone)
    fk.slab(-6, -4, 6, .5, .08, tar, .6, stone, stone)
    block(0, .36, -.1, .34, 12, .4, ivory, bevel=.05)
    for x in (-4.6, 1.4):
        lathe(x, -.5, [(.34, .08), (.24, .3), (.2, .6), (.36, .72), (.36, .86), (0, .9)], steel, 10, False)
        solid(x, -.5, .46, .6, .6, .8)
    with fine():
        for x in (-3, 0, 3):
            box(x, .62, -1.6, .3, .24, 2.6, wood)
            lathe_ring(x, .85, -1.3, .42, dark)
        for i in range(6):
            box(5, .62, -.4-i*.4, .6, .1, .06, ochre)
        coil(-3.6, -.9, .2, .36, 0)


@piece('Gangway, 6 m along +Y, from a quay down to a deck half a metre lower')
def gangway():
    fk.ramp(0, 0, .1, -.5, 0, 1.6, 6, grate, steel, deep=.12)
    for k in sides:
        rail([(k*.75, 0, .1), (k*.75, 6, -.5)], 0, ochre)


@piece('Fish market of Low Wharf, 24 x 22 m: an eight-sided red roof on timber posts, open all round, counters on ice under it and the auction ring in the middle')
def fishmarket():
    n, R0, R1 = 8, 11.6, 4.4
    ring_ = lambda r, z: [(r*math.cos(math.pi/8+math.tau*i/n), r*.94*math.sin(math.pi/8+math.tau*i/n), z) for i in range(n)]
    for i, r in ((0, 12.2),):
        face([(x, y, .1) for x, y, _ in ring_(r, 0)], deck, (0, 0, 1))
        for a, b in zip(ring_(r, 0), ring_(r, 0)[1:]+ring_(r, 0)[:1]):
            face([(a[0], a[1], -1.2), (b[0], b[1], -1.2), (b[0], b[1], .1), (a[0], a[1], .1)], grit, (a[0]+b[0], a[1]+b[1], 0))
    for w, d in ((22, 9.4), (9.4, 21.4), (17, 16)):
        solid(0, 0, -.4, w, d, 1)
    lo, hi, cap0, cap1 = ring_(R0+1, 3.7), ring_(R1, 7.2), ring_(R1, 8.3), ring_(R1+.7, 8.1)
    top = (0, 0, 10.2)
    for i in range(n):
        j = (i+1) % n
        m = math.pi/8+math.tau*(i+.5)/n
        o = Vector((math.cos(m), math.sin(m), 1.4))
        q = lambda p, dz: (p[0], p[1], p[2]+dz)
        face([lo[i], lo[j], hi[j], hi[i]], tile, o)
        face([q(lo[i], -.22), q(lo[j], -.22), q(hi[j], -.22), q(hi[i], -.22)], wood, -o)
        face([lo[i], lo[j], q(lo[j], -.45), q(lo[i], -.45)], blue, (o.x, o.y, 0))
        face([hi[i], hi[j], q(hi[j], .75), q(hi[i], .75)], lit, (o.x, o.y, 0))
        face([cap1[i], cap1[j], top], tile, o)
        face([q(cap1[i], -.12), q(cap1[j], -.12), (0, 0, 8.2)], wood, -o)
        face([cap1[i], cap1[j], q(cap1[j], -.3), q(cap1[i], -.3)], blue, (o.x, o.y, 0))
        a, b = Vector(lo[i]), Vector(hi[i])
        bar(a+Vector((0, 0, .05)), b+Vector((0, 0, .05)), .14, blue, 5)
        r = R0-.3
        x, y = r*math.cos(m-math.pi/8), r*.94*math.sin(m-math.pi/8)
        block(x, y, -.6, .7, .8, .8, stone, bevel=.05)
        block(x, y, .7, 3.6, .3, .3, wood)
        with fine():
            bar((x, y, 2.4), (x*.8, y*.8, 4.4), .09, wood, 5)
        x, y = R1*math.cos(m-math.pi/8), R1*.94*math.sin(m-math.pi/8)
        block(x, y, .1, 7.1, .34, .34, wood)
        c = (Vector(lo[i])+Vector(lo[j])+Vector(hi[i])+Vector(hi[j]))/4
        solid(c.x, c.y, c.z-.1, 7.2, 8.9, .3, 90-math.degrees(m), -math.degrees(math.atan2(3.5, 8.2)))
    bar((0, 0, 10.1), (0, 0, 12.2), .06, steel, 6)
    with mark('banner'):
        for k in sides:
            face([(0, .02*k, 12.1), (1.7, .02*k, 11.8), (0, .02*k, 11.3)], flag, (0, k, 0))
    # Eight counters in a ring, their backs to the middle; ways in between them.
    for i in range(8):
        m = math.tau*i/8+math.pi/8+math.pi/8
        if i in (1, 5):
            continue
        x, y = 7.7*math.cos(m), 7.3*math.sin(m)
        t = 90-math.degrees(m)
        box(x, y, .58, 3.6, 1.2, .96, wood, t)
        solid(x, y, .58, 3.6, 1.2, .96, t)
        box(x, y, 1.08, 3.5, 1.1, .08, ice_white, t)
        with fine():
            for k in range(7):
                a, b = off(x, y, t, -1.4+k*.47, .15*(-1)**k)
                c = ((.62, .66, .7), )
                box(a, b, 1.16, .2, .62, .1, (steel, white_pipe, coral)[(i+k) % 3], t+12*(-1)**k)
            a, b = off(x, y, t, 0, -.2)
            bar((a, b, 3.9), (a, b, 2.9), .02, dark, 4)
            box(a, b, 2.8, .3, .3, .26, amber, t)
    # The ring: a drum to shout from, steps, scales.
    lathe(0, 0, [(1.8, .1), (1.8, .38), (1.3, .38), (1.3, .66), (0, .66)], stone, 8, False)
    solid(0, 0, .18, 3.3, 3.3, .4)
    solid(0, 0, .46, 2.3, 2.3, .4)
    for x, y, t in ((-2.6, 2, 20), (2.8, -1.7, 200)):
        case(x, y, .1, 1.1, .8, .8, wood, t)
        case(x+.3, y+1.1, .1, .8, .8, .5, ice_white, t)
    creelstack(2.6, 2.8, .1, 2, 1, 2, 2)
    point('work.1', 0, 0, .66, 0)
    for i, a in enumerate((0, 90, 180, 270)):
        m = math.radians(a)
        if a % 180 == 0:
            point(f'work.{2+i//2}', 6*math.cos(m)*(1), 6*math.sin(m), .1, 90-a)


@piece('Crane master, 14 x 14 m: a drum of stone with the winches in it, over it the glass cab that turns, and the long blue jib over the water at +Y')
def cranecab():
    plinth(-5.5, -5.5, 5.5, 5.5)
    hall(0, 0, 11, 11, 0, 5.2, stone, lining, n=[door(-2.6, 1.8, leaf=blue), window(2, 2.6, 1.3, 1.3)], s=[door(2.6, 1.8, leaf=blue), window(-2, 2.6, 1.3, 1.3)],
         e=[window(0, 3, 1.3, 1.4)], w_=[window(-1.6, 3, 1.3, 1.4)])
    crown_wall(11, 11, 5.5, 1.05, .5, gaps=[('w', 1.1, 2.9)])
    for a in sides:
        for b in sides:
            pier(a*5.5, b*4.4, -1.5, 5.4, 90*a, 1.2, 1.3)
    hx, hy = stairs(-6.5, 1.1-5.5/SL, 0, 5.5, 0, steel, hand=ochre, rails='l', step=grate)
    slab(-7.4, hy, -5.4, hy+1.8, 5.5, grate, .16, steel)
    rail([(-7.35, hy), (-7.35, hy+1.75), (-5.6, hy+1.75)], 5.5, ochre)
    reel(-1.4, -1.4, .08, 1.2, 0)
    reel(2.4, -1.4, .08, 1.2, 0)
    genset(0, 2.8, .08, 0, 2.8)
    rack(-4.8, -3, .08, 90, 2.4, seed=4)
    desk(4.4, 3.4, .08, 90, 1.8)
    strips([(-2.4, 0), (2.4, 0)], 5.2, 0, 2.6)
    lathe(0, 0, [(2.6, 5.5), (2.4, 6.6), (2.7, 6.6), (2.7, 7)], steel, 18, False)
    solid(0, 0, 6.2, 4.6, 4.6, 1.5)
    box(0, -2, 8.7, 4, 5.6, 3.4, blue, bevel=.12)
    solid(0, -2, 8.7, 4, 5.6, 3.4)
    box(0, -5, 8.6, 4.4, 1.8, 2.6, steel, bevel=.12, hard=True)
    raked((1.9, 2.4), (-1.9, 2.4), 7.8, 10.2, .5, 1.3)
    for k in sides:
        face([(k*1.95, .8, 7.8), (k*1.95, 2.4, 7.8), (k*1.95, 2.9, 10.2), (k*1.95, .8, 10.2)], glass, (k, 0, 0))
    box(0, 1.7, 7.4, 4, 2, .8, ochre, bevel=.08)
    box(0, 1.2, 10.4, 4.3, 3.8, .3, ivory, bevel=.06)
    solid(0, 1.6, 9, 4, 2, 3.2)
    foot, tip = Vector((0, 1.6, 10.6)), Vector((0, 21, 17.6))
    for a in sides:
        for z in (0, 1.4):
            bar(foot+Vector((a*.9, 0, z)), tip+Vector((a*.3, 0, z*.2)), .13, blue, 5)
    with fine():
        for i in range(12):
            f0, f1 = i/12, (i+1)/12
            p, q = foot+(tip-foot)*f0, foot+(tip-foot)*f1
            for a in sides:
                w0, w1 = .9-.6*f0, .9-.6*f1
                z0, z1 = 1.4-1.12*f0, 1.4-1.12*f1
                bar(p+Vector((a*w0, 0, 0 if i % 2 else z0)), q+Vector((a*w1, 0, z1 if i % 2 else 0)), .06, blue, 4)
            bar(p+Vector((-(.9-.6*f0), 0, 0)), p+Vector((.9-.6*f0, 0, 0)), .06, ochre, 4)
        apex = Vector((0, -2.4, 15.8))
        for a in sides:
            bar((a*1.6, -.6, 10.4), apex, .13, blue, 5)
            bar((a*1.6, -4.4, 10.2), apex, .13, blue, 5)
            bar(apex, tip+Vector((a*.2, -.6, .3)), .045, dark, 4)
        bar(tip, tip-Vector((0, 0, 11)), .04, dark, 4)
        box(tip.x, tip.y, tip.z-11.4, .6, .4, 1, ochre)
        for k in sides:
            box(k*1.6, -5.95, 9.2, .5, .08, .3, amber)
    solid(0, 11, 14.6, 1.6, 20.6, 1.4, 0, math.degrees(math.atan2(7, 19.4)))
    point('door', -2.6, 5.2, .08)
    point('door.2', 2.6, -5.2, .08, 180)
    point('work.1', 3.2, 3.4, .08, 90)
    point('roof', -4, 3, 5.5)


@piece('Lodging house of Low Wharf, 30 x 26 m: three wings round a court under a red roof, a galley and a common room below, sixteen bunks above, a terrace for the evening')
def lodging():
    G = 4.4
    plinth(-15, -13, 15, 0)
    plinth(-15, 0, -5.4, 13)
    plinth(5.4, 0, 15, 13)
    fk.footing(-5.4, 0, 5.4, 13, grit, flags, lip=.1)
    hall(0, -7, 30, 12, 0, G-.3, stone, lining,
         n=[door(0, 2.4, 2.8, leaf=blue), window(-3.4, 2, 1.4, 1.1), window(3.4, 2, 1.4, 1.1), door(-9, 1.8), door(9, 1.8)],
         s=[door(-1.4, 1.8, leaf=blue), window(-10, 3.4, 1.4, 1.1), window(3, 3.4, 1.4, 1.1), window(10, 3.4, 1.4, 1.1)],
         e=[window(0, 3, 1.4, 1.1)], w_=[window(0, 3, 1.4, 1.1)])
    for s in sides:
        hall(s*10.2, 6, 9.6, 14, 0, G-.3, stone, lining, skip='s',
             n=[window(0, 4, 1.4, 1.1)], e=[door(-4.8, 1.8, leaf=blue), window(3, 3, 1.4, 1.1)] if s > 0 else [door(1, 1.8, leaf=blue), window(-3.6, 2.2, 1.4, 1.1)],
             w_=[door(-3, 1.8, leaf=blue), window(3, 3, 1.4, 1.1)] if s < 0 else [door(1, 1.8, leaf=blue), window(-3.6, 2.2, 1.4, 1.1)])
    # Over the long wing the bunks, under the red roof; the two short ones carry terraces.
    slab(-15, -13, 15, -1, G, deck, .3, lining, stone, holes=[(10.6, -10.6, 12.4, -4.3)])
    hall(0, -7, 29.2, 11.2, G, 3, ivory, lining,
         n=[door(-10, 1.6), door(10, 1.6), window(-4, 2.4, 1.3, 1), window(4, 2.4, 1.3, 1), window(0, 2, 1.3, 1)],
         s=[window(x, 2.2, 1.3, 1) for x in (-11, -5.5, 0, 5.5)], e=[window(-1, 2, 1.3, 1)], w_=[window(0, 2, 1.3, 1)])
    under = pitched(-14.6, -12.6, 14.6, -1.4, G+3.1, G+6.4, 'x', .7, tile, wood)
    for s in sides:
        gablewall(s*14.4, -12.6, -1.4, G+3, under, s, 'x', ivory, lining)
        pane(s*14.64, -7, G+4.4, 1.5, 1.2, 90*s, lit)
        gaps = [('s', s*10.2-4.8, s*10.2+4.8)]
        if s > 0:
            gaps.append(('e', 9.5, 11.4))
        crown_wall(9.6, 14, G, 1.05, .45, x=s*10.2, y=6, gaps=gaps)
        for y in (-11, -2.6, 5, 12):
            if not (s > 0 and y == 5):
                pier(s*15, y, -1.5, G, 90*s, 1., 1.1)
        awning(s*10.2, 1.2, G+2.9, 7, 3, 0, (coral, yarn)[s > 0], .6, False)
        with fine():
            for k in sides:
                bar((s*10.2+k*3.3, 4.1, G), (s*10.2+k*3.3, 4.1, G+2.3), .05, pole, 5)
        bed(s*10.2-3.6, 11.4, s*10.2+3.6, 12.4, G, .5, seed=4+s)
        fc.table(s*10.2, 8, G, 2, 1.1)
        banner(s*5.4+s*.02, 9, G-.2, -90*s, 1.1, 2.9)
    box(0, -.9, 3.3, 3.6, 1.2, .5, blue, bevel=.06, hard=True)
    letters('LODGING', 0, -.28, 3.3, .42, 0, white)
    for i, x in enumerate((-7, 1, 6)):
        vent(x, -7, G+6.2, .9, .9, 1.5)
    # From outside to the terrace; inside a flight to the bunks.
    hx, hy = stairs(16.1, 9.6-G/SL, 0, G, 0, steel, hand=ochre, rails='r', step=grate)
    slab(15.1, hy, 17, hy+1.8, G, grate, .16, steel)
    rail([(16.95, hy), (16.95, hy+1.75), (15.2, hy+1.75)], G, ochre)
    stairs(11.5, -4.3-.02, .08, G, 180, steel, hand=ochre, step=wood)
    rail([(10.5, -10.5), (10.5, -4.3), (12.4, -4.3)], G, ochre)
    # The court: a well of light, benches, a tree, washing on a line.
    bed(-2.4, 5, 2.4, 9, .08, .6, seed=11)
    fk.tree(0, 7, .5, 5, bark, 'leaf', 7, n=80)
    for s in sides:
        box(s*3.4, 7, .5, .5, 3.4, .1, wood)
        solid(s*3.4, 7, .3, .5, 3.4, .5)
    with fine():
        bar((-5.4, 11, 3.6), (5.4, 11, 3.6), .02, dark, 4)
        for i in range(8):
            x = -4.4+i*1.2
            for k in sides:
                face([(x, 11+.01*k, 3.55), (x+.8, 11+.01*k, 3.55), (x+.8, 11+.01*k, 2.6+.2*(i % 3)), (x, 11+.01*k, 2.6+.2*(i % 3))], (canvas, coral, tarp, ivory)[i % 4], (0, k, 0))
    # The galley and the common room.
    fk.wall((-3.8, -12.8), (-3.8, -1.2), .08, G-.4, lining, openings=[door(3, 2, 2.6), window(-2, 3, 1.2, 1.1)], t=.24)
    box(-7.4, -6, .55, 5, .9, .95, wood)
    solid(-7.4, -6, .55, 5, .9, .95)
    for x in (-12, -9, -6):
        box(x, -12.2, .6, 1.6, .9, 1, steel)
        solid(x, -12.2, .6, 1.6, .9, 1)
    rack(-14, -8, .08, 90, 2.6, seed=2)
    for x, y in ((0, -9.6), (4.4, -9.6), (0, -4.6), (5, -4.8)):
        fc.table(x, y, .08, 2.4, 1.1)
    for x, y in ((-10.4, 4), (-10.4, 8.6), (10.2, 3.4)):
        fc.table(x, y, .08, 2.2, 1.1, 90)
    lockers(12, 12.4, .08, 180, 5)
    bench(8, 9.4, .08, 0, 2.4)
    for i in range(6):
        for y in (-11.6, -2.6):
            if y < -5 or i not in (0, 1, 4, 5):
                cot(-12.6+i*3.6, y, G, 0, (canvas, tarp, coral)[i % 3])
    fk.wall((-3.6, -9.4), (-3.6, -4.2), G, 2.6, lining, t=.2)
    fk.wall((4.4, -9.4), (4.4, -4.2), G, 2.6, lining, t=.2)
    strips([(x, -7) for x in (-10, 0, 8)]+[(s*10.2, 6) for s in sides], G-.35)
    strips([(x, -7) for x in (-10, 0, 8)], G+3.1)
    point('door', 0, -1.2, .08)
    point('door.2', -1.4, -12.8, .08, 180)
    point('door.3', -14.8, 3, .08, 270)
    point('door.4', 14.8, 1.2, .08, 90)
    point('door.5', 10, -1.2, G)
    point('work.1', -7.4, -7.4, .08, 0)
    point('work.2', 8, 8, .08, 180)
    point('spawn', 0, -7, G)
    point('roof', 10.2, 9.6, G)


@piece('Way sign at Low Wharf')
def sign_wharf():
    cp._sign((('BEACON', -1), ('LONG SCREE', 1), ('BUOY', 1), ('KELP', -1)))


# ==== C4 Bell Sound: horns over the sound, a cable run below the street ======================================

RUN = -3.4   # the floor of the cable run


def horn(p, d, long, r, color=brass):
    """A horn from p towards d: a throat, then a flare; one looks into it."""
    p, d = Vector(p), Vector(d).normalized()
    u = d.cross(Vector((0, 0, 1))).normalized()
    v = u.cross(d)
    prof = [(0, .16), (.3, .17), (.55, .26), (.78, .48), (.93, .8), (1, 1)]
    n = 12
    def at(f, q, k):
        a = math.tau*k/n
        return p+d*(long*f)+(u*math.cos(a)+v*math.sin(a))*(r*q)
    for (f0, q0), (f1, q1) in zip(prof, prof[1:]):
        for k in range(n):
            o = at((f0+f1)/2, 1, k+.5)-p-d*(long*(f0+f1)/2)
            pts = [at(f0, q0, k), at(f0, q0, k+1), at(f1, q1, k+1), at(f1, q1, k)]
            for f in (face(pts, color, o), face([q-(o.normalized()*.02) for q in pts], color, -o) if f0 > .3 else None):
                if f:
                    f.smooth = True
    face([at(.5, .24, k) for k in range(n)], dark, d)


@piece('Siren tower of Bell Sound, 20 x 20 m, 32 m high: twelve brass horns on a cobalt lattice; a stand of stone with the compressors, two flights to a watch deck at 8 m')
def siren():
    R = 10
    eight = [(R*math.cos(math.pi/8+math.tau*i/8), R*math.sin(math.pi/8+math.tau*i/8)) for i in range(8)]
    face([(x, y, .08) for x, y in eight], deck, (0, 0, 1))
    for a, b in zip(eight, eight[1:]+eight[:1]):
        face([(*a, -1.6), (*b, -1.6), (*b, .08), (*a, .08)], grit, (a[0]+b[0], a[1]+b[1], 0))
    for w, d in ((18.4, 7.6), (7.6, 18.4), (13.6, 13.6)):
        solid(0, 0, -.6, w, d, 1.36)
    for i, (a, b) in enumerate(zip(eight, eight[1:]+eight[:1])):
        if i in (1, 3, 7):
            continue
        m = ((a[0]+b[0])/2*.97, (a[1]+b[1])/2*.97)
        t = math.degrees(math.atan2(m[0], m[1]))
        block(*m, -.3, 1.05, 6.6, .4, ivory, t, bevel=.06)
    H = 24.
    leg = lambda z: 4.6-3.1*z/H
    for a in sides:
        for b in sides:
            tier(a*4.6, b*4.6, -1.5, .9, 2, 2, 1.5, 1.5, stone, bevel=.08)
            fk.sk.tube([(a*4.6, b*4.6, .6), (a*leg(H), b*leg(H), H)], .2, blue, 8)
            for k in range(3):
                z = 1.6+k*2.4
                solid(a*leg(z), b*leg(z), z, .5, .5, 2.4)
    zs = [.9, 5, 8, 12, 15.6, 18.8, 21.6, H]
    for z0, z1 in zip(zs, zs[1:]):
        l0, l1 = leg(z0), leg(z1)
        for k in sides:
            for ax in (0, 1):
                P = (lambda u, w: (u, w)) if ax == 0 else (lambda u, w: (w, u))
                if z0 > 7:
                    bar((*P(-l0, k*l0), z0), (*P(l1, k*l1), z1), .08, blue, 5)
                    bar((*P(l0, k*l0), z0), (*P(-l1, k*l1), z1), .08, blue, 5)
                bar((*P(-l1, k*l1), z1), (*P(l1, k*l1), z1), .1, blue, 5)
    # The watch deck: two flights zigzag up to it.
    G = 8.
    f1x, f2x = 7.3, 5.7
    hy = -3+4/SL
    stairs(f1x, -3, .08, 4, 0, steel, w=1.4, hand=ochre, rails='l', step=grate)
    slab(4.9, hy-.05, 8.1, hy+1.7, 4, grate, .16, steel)
    rail([(8.05, hy), (8.05, hy+1.65), (4.95, hy+1.65), (4.95, hy)], 4, ochre)
    stairs(f2x, hy, 4, G, 180, steel, w=1.4, hand=ochre, rails='r', step=grate)
    slab(-5.2, -5.2, 6.6, -2.96, G, grate, .18, steel)
    slab(-5.2, -2.96, 4.8, 5.2, G, grate, .18, steel)
    rail([(6.5, -3), (6.5, -5.15), (-5.15, -5.15), (-5.15, 5.15), (4.75, 5.15), (4.75, -2.9)], G, ochre)
    for x, y in ((7.9, hy+1.5), (5.1, hy+1.5)):
        block(x, y, -.2, 3.84, .16, .16, steel)
    for x in (-4.9, 4.4):
        box(x, 0, G-.3, .3, 9.6, .34, steel)
    block(-3.6, 4.75, G, G+1.15, 2.6, .3, ivory)
    block(2.4, -4.8, G, G+1.15, 2.2, .3, ivory)
    # Horns.
    lathe(0, 0, [(2.6, H-.3), (2.6, H), (1.1, H+.1), (1., H+5.6), (2.1, H+5.8), (2.1, H+6.1), (.4, H+7), (0, H+7)], steel, 12, False)
    solid(0, 0, H+3, 2.2, 2.2, 6.4)
    for i in range(6):
        a = math.tau*i/6
        horn((.7*math.cos(a), .7*math.sin(a), H+1.7), (math.cos(a), math.sin(a), .06), 3.2, 1.35)
        a += math.pi/6
        horn((.7*math.cos(a), .7*math.sin(a), H+4.1), (math.cos(a), math.sin(a), .12), 2.8, 1.15)
    lamps(0, 0, H+7, 0, .8, .01)
    with fine():
        rail([(2.4*math.cos(math.tau*i/8), 2.4*math.sin(math.tau*i/8)) for i in range(9)], H, ochre, .9, 3, hard=False)
        for z in range(9, 24):
            box(leg(z)-.05, 0, z, .04, .5, .05, ochre)
        fk.sk.tube([(-1.6, -1.6, 1.4), (-1.2, -1.2, H)], .14, white_pipe, 6)
    # What blows them.
    for k in sides:
        fk.sk.tube([(k*1.8-1.4, 1.6, 1.3), (k*1.8+1.4, 1.6, 1.3)], .8, ivory, 14)
        solid(k*1.8, 1.6, 1, 3, 1.6, 2)
        with fine():
            for q in (-.8, .8):
                box(k*1.8+q, 1.6, .4, .24, 1.2, .7, steel)
    genset(0, -1.8, .08, 0, 3)
    case(-3.6, -1.4, .08, 1.2, 1.2, 1.3, blue)
    desk(-3.4, 7.4, .08, 0, 2)
    for i, x in enumerate((-1.2, .4)):
        reel(x*2, -7.2, .08, .8, 0)
    banner(0, -5.25, G-.2, 180, 1.6, 4.6)
    banner(-5.25, 0, G-.2, 270, 1.6, 4.6)
    banner(-1, 5.25, G-.2, 0, 1.6, 4.6)
    point('work.1', 0, -3.4, .08, 0)
    point('work.2', -3.4, 6.4, .08, 0)
    point('post.1', 0, -3.8, G, 180)
    point('post.2', -4, 0, G, 270)
    point('roof', 0, 2.4, G)


def _cables(x0, x1, y, k, z=-1.1):
    """Cables on a wall of the run; k: which way the wall looks."""
    with fine():
        for i, c in enumerate((rust, steel, blue, white_pipe, orange)):
            q = z-i*.3
            pts = [(x0+(x1-x0)*j/6, y+k*.14, q-.05*math.sin(math.pi*((j*1.5+i) % 2))) for j in range(7)]
            fk.sk.tube(pts, .06, c, 5)
        for j in range(round((x1-x0)/2)):
            box(x0+1+2*j, y+k*.08, z-.6, .12, .16, 1.6, steel)


def _run(parapet_gap=None, cover=()):
    """12 m of the cable run along X: 3.4 m wide inside, its floor at RUN."""
    fk.pit(-6, -2.1, 6, 2.1)
    fk.slab(-6, -2.1, 6, 2.1, RUN, grate, .3, stone, stone)
    for k in sides:
        block(0, k*1.95, RUN-.6, 0, 12, .5, stone)
        for x in (-5.7, 0, 5.7):
            block(x, k*1.62, RUN, 0, .5, .18, stone, hard=False)
    block(0, -1.95, 0, .95, 12, .5, ivory, bevel=.06)
    for a, b in ((-6, 6),) if not parapet_gap else [q for q in ((-6, parapet_gap[0]), (parapet_gap[1], 6)) if q[1]-q[0] > .3]:
        block((a+b)/2, 1.95, 0, .28, b-a, .5, ivory, bevel=.05)
        rail([(a, 1.95), (b, 1.95)], .28, blue, .85, 2)
    for k in sides:                         # flags along it: the ground's own edge is not that sharp
        slab(-6, min(k*2.15, k*4.4), 6, max(k*2.15, k*4.4), .05, stone, .6, stone)
    _cables(-6, 6, -1.7, 1)
    with fine():
        for x in (-3, 3):
            box(x, -1.62, -.5, 1.4, .16, .2, steel)
            box(x, -1.58, -.6, 1.2, .14, .1, amber)
        box(0, 1.2, RUN+.02, 12, .3, .03, dark)
    for a, b in cover:
        slab(a, -2.2, b, 2.2, .04, grate, .16, steel)


@piece('Cable run of Bell Sound, 12 m along X: a trench 3.4 m deep with its cables on the wall, a parapet towards the sea (-Y), a rail towards the town')
def trench():
    _run()
    case(4.8, 1.25, RUN, 1.1, .7, 1.1, ochre)


@piece('Cable run, 12 m, with plates over half of it')
def trench_covered():
    _run(cover=((-5.5, .5),))
    box(3, 1.4, RUN+.8, 1.2, .5, 1.6, orange, bevel=.04, hard=True)
    with fine():
        for i in range(3):
            box(2.65+i*.35, 1.13, RUN+1.1, .24, .03, .5, screen if i == 1 else dark)


@piece('Cable run, 12 m, with a flight up to the town (+Y)')
def trench_stairs():
    _run(parapet_gap=(3.2, 5.4))
    x0 = 3.2+RUN/SL
    stairs(x0, 1., RUN, .04, 270+180, steel, w=1.3, hand=ochre, rails='l', step=grate)
    slab(3.2, .3, 5.4, 2.3, .04, grate, .16, steel)
    rail([(5.35, 1.7), (5.35, .35), (3.3, .35)], .04, ochre)


@piece('End of the cable run: a wall with a steel hatch, 1 m along X, the run is at -X')
def trench_end():
    fk.pit(-.6, -2.2, .6, 2.2)
    block(0, 0, RUN-.6, .95, .5, 4.4, stone)
    box(-.3, 0, RUN+1.1, .12, 1.4, 2.1, blue, bevel=.03)
    slab(.2, -4.4, 2.6, 4.4, .05, stone, .6, stone)
    with fine():
        lathe_ring(-.4, 0, RUN+1.1, .3, ochre)
        box(-.36, 0, -.7, .1, 1, .12, amber)


@piece('Bridge over the cable run, 3 m wide, along Y')
def trench_bridge():
    fk.pit(-1.6, -2.2, 1.6, 2.2)
    slab(-1.5, -3, 1.5, 3, .1, grate, .22, steel)
    for k in sides:
        rail([(k*1.45, -2.9), (k*1.45, 2.9)], .1, blue)


@piece('Boathouse of Bell Sound, 46 x 40 m: a gabled hall astride its slip, the lifeboat looks out over the sea at -Y; from the street trucks come in beside her; crew rooms and gear in the wings, below the cellar where the cable run ends')
def boathouse():
    E, R, H = 9., 13.6, 5.4
    W = -10.
    fk.pit(-5, -36, 5, -1)
    fk.pit(10.6, -15, 23, -1.6)
    plinth(-23, -2, 23, 20)
    plinth(-23, -20, -11, -2)
    # The slip, and the fingers beside it.
    fk.ramp(0, -1.2, .08, W, 180, 9, 31, tar, stone, deep=1.4)
    for s in sides:
        block(s*7.75, -11, -12, -.3, 6.5, 18, stone) if s < 0 else block(5.6, -11, -12, -.3, 2.2, 18, stone)
        fk.slab(min(s*4.5, s*11), -20, max(s*4.5, s*11), -2, .08, indoor, .4, stone, stone)
        block(s*6, -28, -12, -3.6, 3, 16, stone)
        fk.slab(min(s*4.5, s*7.5), -36, max(s*4.5, s*7.5), -20, -3.5, deck, .3, stone, ivory)
        stairs(s*6.4, -20-3.58/SL, -3.5, .08, 0, stone, 1.8, hand=ochre, rails='', step=stone, shut=True)
        rail([(s*4.6, -3), (s*4.6, -19.8)], .08, ochre)
        with fine():
            for y in (-24, -30, -35):
                lathe(s*7, y, [(.18, -3.5), (.15, -3.1), (.26, -3), (.26, -2.9)], steel, 8, False)
        box(s*1.5, -16.7, -4.96+.12, .18, 32.6, .12, steel, 0, math.degrees(math.atan2(10.08, 31)))
    # The nave.
    fk.wall((11, 19.8), (-11, 19.8), 0, E, stone, lining, openings=[bay(-6, 5.8, 5, shutter=blue), door(.6, 1.8, leaf=blue), window(6, 3.4, 1.4, 1.1), window(6, 3, 1.4, 5.6), window(-6, 3, 1.4, 6.1), window(0, 3, 1.4, 6.1)])
    under = pitched(-11.2, -20, 11.2, 20, E, R)
    for y, k in ((19.8, 1), (-19.8, -1)):
        gablewall(y, -11, 11, E, under, k)
        for i in (-1, 0, 1):
            pane(i*3, y+k*.24, 10+(0 if i else .5), 2.2, 1.4, 90-90*k, lit)
    for s in sides:
        fk.wall((s*11, -s*19.8), (s*11, s*19.8), 0, E, stone, lining, t=.36,
                openings=[door(s*12, 2, 2.6), door(-s*6, 1.8), door(-s*16.4, 1.6)]+[window(s*y, 3, 1.3, 6.4) for y in (-14, -4, 5, 14)])
        for y in (-17.4, -9, 1, 9.6):
            pier(s*11, y, H, E, 90*s, .9, .9)
    # The mouth: two great piers with the lamps, a beam between them.
    for s in sides:
        tier(s*9.6, -20.6, -12, E+3.4, 3.8, 4, 2.6, 2.3, stone, bevel=.16)
        lamps(s*9.6, -20.5, E+3.4, 180, 1.25, .8)
        banner(s*9.6, -22.2, 9.2, 180, 1.5, 4.6)
        block(s*7, -19.8, 3.2, E, 1.8, .5, stone)
        tier(s*10.2, 20.4, -1.5, E+1.4, 2.6, 2.8, 1.9, 1.7, stone, bevel=.12)
        lamps(s*10.2, 20.3, E+1.4, 0, .9, .8)
        banner(s*10.2, 21.5, 8, 0, 1.4, 4.4)
    box(0, -20.2, 8, 16.4, 1.5, 1.9, blue, bevel=.12, hard=True)
    letters('BELL SOUND', 0, -20.98, 8, 1.35, 180, white)
    box(0, -19.6, 7.2, 12.4, .5, .8, shut)
    lintel(6, 20, 5.2, 7, 0, .9, 1.2)
    with fine():
        for x in (-3, 0, 3):
            box(x, -20.3, 6.98, 1.8, .3, .1, amber)
    # The boat on her cradle at the top of the slip.
    g = math.degrees(math.atan2(10.08, 31))
    for q in (-3, 2.4):
        z = .08-10.08*(-(-9+q)-1.2)/31
        box(0, -9+q, z+.35, 3.6, .5, .6, ochre, 0, g)
    lifeboat(0, -9, .08-10.08*7.8/31+.62, 180, -g, 1.12)
    # Along the walls: oilskins, ropes, cases; behind the boat the winch and the truck.
    reel(-1.6, 1.2, .08, 1.2, 0)
    box(1.4, 1.2, .8, 1.6, 1.4, 1.5, orange, bevel=.08, hard=True)
    genset(-8.4, 2.6, .08, 90, 3)
    case(-9.6, -8, .08, 1.2, 2.2, 1.9, ivory)
    case(-6, -12.4, .08, 1.3, 1.5, 1.1, blue)
    case(9.4, -12.6, .08, 1.4, 1.6, 1.1, orange)
    case(6.2, -6.4, .08, 1.2, 1.3, 1.1, wood)
    med(-9.4, 13.4, .08)
    med(-9.4, 15, .08)
    rack(-6.8, 19, .08, 180, 2.7, seed=4)
    rack(-3.6, 19, .08, 180, 2.7, seed=6)
    for i in range(7):
        coil(-10.75, 4.4+i*.62, 2.2, .36, 90, (rope, orange, ivory)[i % 3])
    pallet_spot(1, 2.4, 6.6)
    pallet_spot(2, 9.4, 8)
    pallet_spot(3, -2, 14.4)
    desk(-5, 7.4, .08, 0, 2.4)
    girder((-10.6, -4), (10.6, -4), 8.4)
    for y in (-14, -4, 6, 15):
        for s in sides:
            bar((s*11, y, 8.4), (s*4, y, 11.6), .14, wood, 5)
        box(0, y, 8.7, 21.6, .24, .34, wood)
    # A gallery at 5.4 over the truck's side, from it a door to the roofs of the wings.
    slab(-10.8, 9.8, 10.8, 11.6, H, grate, .16, steel)
    slab(9., -14.6, 10.8, 9.8, H, grate, .16, steel)
    slab(-10.8, -14.6, -9., 9.8, H, grate, .16, steel)
    rail([(-8.95, -14.5), (-8.95, 9.75), (3.4, 9.75)], H, ochre)
    rail([(5, 9.75), (8.95, 9.75), (8.95, -14.5)], H, ochre)
    rail([(-10.7, 11.55), (10.7, 11.55)], H, ochre)
    for s in sides:
        rail([(s*10.7, -14.55), (s*9, -14.55)], H, ochre)
    stairs(4.2, 9.8-(H-.08)/SL, .08, H, 0, steel, hand=ochre, step=grate)
    for x in (-8.4, 0, 8.4):
        block(x, 11.4, .08, H-.16, .2, .2, steel)
    # The wings.
    for s in sides:
        hall(s*17, 0, 12, 40, 0, H-.3, stone, lining, skip='w' if s > 0 else 'e',
             n=[door(s*18.6-s*17, 1.8, leaf=blue), window(-s*2.6, 2.6, 1.3, 1.2)], s=[window(-3, 2.6, 1.3, 1.2), window(3, 2.6, 1.3, 1.2)],
             e=[door(-15 if s < 0 else 8, 1.8, leaf=blue), window(0, 3, 1.3, 1.2), window(14, 3, 1.3, 1.2), window(-8, 3, 1.3, 1.2)] if s > 0 else (),
             w_=[door(8, 1.8, leaf=blue), window(0, 3, 1.3, 1.2), window(14, 3, 1.3, 1.2), window(-8, 3, 1.3, 1.2)] if s < 0 else ())
        crown_wall(12, 40, H, 1.05, .5, x=s*17, gaps=[('w' if s > 0 else 'e', -20, 20)]+([('w', 10.4, 12.3)] if s < 0 else []))
        for y in (-18, -11.4, -4, 18):
            pier(s*23, y, -6 if y < 0 else -1.5, H, 90*s, 1.3, 1.4)
        for x in (12.6, 17, 21.6):
            pier(s*x, -20, -8, H, 180, 1.2, 1.3)
        box(s*17, 20.1, H-1.2, 11.6, .24, .6, blue)
        strips([(s*17, y) for y in (-16, -8, 0, 8, 16)], H-.35, 0, 2.6)
    hx, hy = stairs(-24.1, 10.4-H/SL, 0, H, 0, steel, hand=ochre, rails='l', step=grate)
    slab(-25., hy, -23, hy+1.8, H, grate, .16, steel)
    rail([(-24.95, hy), (-24.95, hy+1.75), (-23.3, hy+1.75)], H, ochre)
    block(-24.8, hy+1.6, -1.5, H-.16, .18, .18, steel)
    # Left (-X) the gear; right (+X) the crew, and under them the cellar of the cables.
    for y in (-16, -11):
        bay_rack(-17.4, y, .08, 0, 7, 4.2, seed=int(-y), bays=2, levels=2, cold=False)
    fk.wall((-11.2, -5.6), (-22.8, -5.6), .08, H-.4, lining, openings=[door(-3, 1.8)], t=.24)
    for y in (2.4, 6.4):
        bench(-12, y, .08, 90, 2.6)
    case(-17.6, 1, .08, 1.3, 2.4, 1.2, ochre)
    rack(-22, 13.6, .08, 270, 2.6, seed=3)
    slab(11, -20, 23, -1.9, .08, indoor, .36, lining, stone, holes=[(12, -8.94, 13.8, -3.9)])
    F = RUN
    fk.slab(11, -15, 23, -1.9, F, grate, .4, stone, stone)
    block(17, -15.2, -8, -.3, 12.2, .5, stone)
    block(17, -1.7, -8, -.3, 12.2, .5, stone)
    block(11, -8.4, -8, -.3, .5, 13.4, stone)
    fk.wall((22.8, -14.9), (22.8, -1.9), F, -F-.3, stone, stone, openings=[door(.4, 2, 2.5)], t=.4)
    fk.slab(11, -20, 23, -15.2, -.3, stone, .5)
    stairs(12.9, -8.94, F, .08, 0, steel, hand=ochre, rails='r', step=grate)
    rail([(12.05, -3.95), (12.05, -8.9), (13.8, -8.9), (13.8, -4)], .08, ochre)
    _cables(14.2, 22.6, -14.9, 1, -.9)
    for x in (16, 18.4, 20.8):
        box(x, -2.5, F+1, 1.8, .8, 2, (orange, ivory, blue)[int(x) % 3], bevel=.05, hard=True)
        with fine():
            box(x, -2.94, F+1.3, 1.2, .05, .6, screen)
    strips([(17, -8.4), (20.6, -8.4)], -.34, 0, 2)
    fk.wall((11.2, 4), (22.8, 4), .08, H-.4, lining, openings=[door(2, 1.8)], t=.24)
    for y in (10.8, 13, 15.2):
        cot(21.8, y, .08, 90, (canvas, tarp, coral)[int(y) % 3])
    lockers(14, 19.2, .08, 180, 6)
    for x, y in ((15.6, .4), (19.6, .6)):
        fc.table(x, y, .08, 2.4, 1.1)
    box(22, -6, .6, 1, 3, 1, steel)
    solid(22, -6, .6, 1, 3, 1)
    rack(20.4, -19, .08, 0, 2.6, seed=8)
    desk(16.4, -18.6, .08, 0, 2.4)
    for s in sides:
        vent(s*17, 13.6, H, 3, 2.2, 1.3)
        vent(s*18.4, -10, H, 2.4, 3, 1.1)
        box(s*16.4, 2, H+.5, 4, 2.2, 1, ivory, bevel=.1, hard=True)
    mast(20.4, 16.6, H, 7)
    strips([(x, y) for x in (-6, 6) for y in (-13, -6, 3, 14)], 8.5, 90, 3)
    point('bay', 6, 14.4, .08)
    point('door', -.6, 19.4, .08)
    point('door.2', 18.6, 19.6, .08)
    point('door.3', -18.6, 19.6, .08)
    point('door.4', 22.6, 8, .08, 90)
    point('door.5', -22.6, 8, .08, 270)
    point('door.6', 22.4, -8, F, 90)
    point('door.7', 5.6, -19.6, .08, 180)
    point('door.8', -5.6, -19.6, .08, 180)
    point('work.1', -5, 6.4, .08, 0)
    point('work.2', -13.4, 6.4, .08, 90)
    point('work.3', 18.4, -4.2, F, 0)
    point('work.4', 1.4, 2.9, .08, 180)
    point('post.1', 9.9, -12, H, 180)
    point('post.2', 6, -34, -3.5, 180)
    point('capture', 7.8, -9.4, .08)
    point('spawn', 16.8, 11, .08)
    point('roof', -17, 6, H)


@piece('Weather lab, 25 x 24 m: an eight-sided house with raked glass all round, a dome on its roof among wind gauges, screens and a map of the sound inside')
def weatherlab():
    H, R = 5.2, 11.
    c = lambda r, k: (r*math.cos(math.pi/8+math.tau*k/8), r*math.sin(math.pi/8+math.tau*k/8))
    out_ = [c(R, k) for k in range(8)]
    fk.shape([(x, y, z) for z in (-1.4, .08) for x, y in [c(R+.4, k) for k in range(8)]], [tuple(range(8)), tuple(range(8, 16))]+[(i, (i+1) % 8, 8+(i+1) % 8, 8+i) for i in range(8)], grit)
    face([(x, y, .09) for x, y in out_], indoor, (0, 0, 1))
    for w, d in ((20.6, 8.4), (8.4, 20.6), (15.2, 15.2)):
        solid(0, 0, -.5, w, d, 1.16)
    # Sides 1 (+Y), 3 (-X), 5 (-Y) and 7 (+X) have the doors; the others are glass that leans out.
    for k in range(8):
        a, b = out_[k], out_[(k+1) % 8]
        b, a = a, b                                     # outside on the right
        m = Vector(((a[0]+b[0])/2, (a[1]+b[1])/2, 0))
        if k % 2:
            fk.wall(a, b, 0, H, stone, lining, openings=[door(0, 1.8, leaf=blue), window(-2.8, 1.8, 1.3, 1.2), window(2.8, 1.8, 1.3, 1.2)], t=.4)
        else:
            fk.wall(a, b, 0, 1.05, stone, lining, t=.4)
            raked(a, b, 1.05, H-.5, .5, 1.6)
            fk.wall(a, b, H-.5, .5, stone, lining, t=.4)
            t = 90-math.degrees(math.atan2(m.y, m.x))
            solid(m.x, m.y, 2.8, 8.2, .3, 3.6, t)
        t = math.degrees(math.atan2(m.x, m.y))
        box(m.x*1.03, m.y*1.03, H+.2, 9.2, .8, .9, ivory, t, bevel=.1)
        solid(m.x*.99, m.y*.99, H+.7, 8.6, .4, 1.3, t) if k != 3 else [solid(m.x*.99+0, q*2.9, H+.7, .4, 2.6, 1.3) for q in sides]
        if k != 3:
            box(m.x*.99, m.y*.99, H+.85, 8.8, .4, .7, ivory, t, bevel=.05)
        else:
            for q in sides:
                box(m.x*.99, q*2.95, H+.85, .4, 2.9, .7, ivory, 0, bevel=.05)
        box(m.x*1.045, m.y*1.045, H-.35, 8.9, .3, .4, blue, t)
        x, y = out_[k]
        tier(x*1.02, y*1.02, -1.4, H+1.5, 1.5, 1.5, 1.1, 1.1, stone, -x*.02, -y*.02, bevel=.08)
    fk.shape([(x, y, z) for z in (H, H+.3) for x, y in [c(R-.2, k) for k in range(8)]], [tuple(range(8)), tuple(range(8, 16))]+[(i, (i+1) % 8, 8+(i+1) % 8, 8+i) for i in range(8)], lining)
    face([(x, y, H+.31) for x, y in [c(R-.2, k) for k in range(8)]], deck, (0, 0, 1))
    for w, d in ((20., 8.), (8., 20.), (14.8, 14.8)):
        solid(0, 0, H+.14, w, d, .32)
    T = H+.3
    # The dome, its slit open, the glass eye looks out.
    lathe(1.6, 0, [(3.7, T), (3.7, T+1.5), (3.9, T+1.5), (3.9, T+1.8)], stone, 16, False)
    n = 16
    for i in range(n):
        for j in range(4):
            if i in (3, 4) and j < 3:
                continue
            f = lambda i, j: (1.6+3.6*math.cos(math.tau*i/n)*math.cos(math.pi/8*j), 3.6*math.sin(math.tau*i/n)*math.cos(math.pi/8*j), T+1.8+3.6*math.sin(math.pi/8*j))
            pts = [f(i, j), f(i+1, j), f(i+1, j+1), f(i, j+1)] if j < 3 else [f(i, j), f(i+1, j), f(i, 4)]
            m = sum((Vector(p) for p in pts), Vector())/len(pts)-Vector((1.6, 0, T+1.8))
            fc_ = face(pts, ivory if (i//2) % 2 else white_pipe, m)
            fc_.smooth = False
    fk.sk.tube([(1.6, 0, T+2), (1.6+1.5, 2.9, T+3.7)], .55, blue, 12)
    solid(1.6, 0, T+2.4, 6.4, 6.4, 4.8)
    for x, y, h in ((-4.6, 5, 4.6), (-5.4, -4.6, 5.4), (6.6, 5.4, 3.6)):
        bar((x, y, T), (x, y, T+h), .07, steel, 6)
        solid(x, y, T+h/2, .2, .2, h)
        with fine():
            bar((x-.7, y, T+h-.4), (x+.7, y, T+h-.4), .035, steel, 4)
            for k in sides:
                lathe(x+k*.7, y, [(0, T+h-.5), (.18, T+h-.4), (.16, T+h-.2)], ochre, 8)
            box(x, y, T+h*.5, .4, .4, .5, ivory)
    vent(-2.6, -7.4, T, 2.2, 1.8, 1)
    hx, hy = stairs(-11.6, -1.1-T/SL+1.8, 0, T, 0, steel, hand=ochre, rails='l', step=grate)
    slab(-12.5, hy, -9.9, hy+1.8, T, grate, .16, steel)
    rail([(-12.45, hy), (-12.45, hy+1.75), (-11, hy+1.75)], T, ochre)
    block(-12.3, hy+1.6, -1.4, T-.16, .18, .18, steel)
    # Inside: the table of the sound, desks round it.
    lathe(0, 0, [(1.7, .08), (1.6, .8), (2.4, .85), (2.4, 1), (0, 1)], wood, 12, False)
    solid(0, 0, .55, 4, 4, .95)
    face([(2.1*math.cos(math.tau*i/12), 2.1*math.sin(math.tau*i/12), 1.02) for i in range(12)], screen, (0, 0, 1))
    for a in (45, 225, 315):
        x, y = 7*math.cos(math.radians(a)), 7*math.sin(math.radians(a))
        desk(x, y, .08, 90-a, 3)
    lockers(-5.8, 5.8, .08, 135, 5)
    case(-4.6, -4.8, .08, 1.3, 1.3, 1.1, ivory, 45)
    fc.table(5.4, 1.4, .08, 1.8, .9, 90)
    for k in range(4):
        light(4.4*math.cos(math.pi/2*k), 4.4*math.sin(math.pi/2*k), H, 90*k)
    banner(out_[1][0]*.5, 10.7, H-.1, 0, 1.2, 3.2)
    point('door', 0, 9.8, .08)
    point('door.2', 0, -9.8, .08, 180)
    point('door.3', 9.8, 0, .08, 90)
    point('door.4', -9.8, 0, .08, 270)
    point('work.1', 4.1, 4.1, .08, 45)
    point('work.2', 4.1, -4.1, .08, 135)
    point('work.3', 0, 3.2, .08, 180)
    point('roof', -4, 0, T)


@piece('Storm shelter, 40 x 24 m: a long low hall with the hillside drawn up over its back; one walks up over the turf onto its roof, or in by any of five doors')
def stormshelter():
    H, X = 4.2, 19
    plinth(-X, -7, X, 7)
    hall(0, 0, 2*X, 14, 0, H, stone, lining,
         s=[door(-13, 2.4, 2.8, leaf=blue), door(0, 2.4, 2.8, leaf=blue), door(13, 2.4, 2.8, leaf=blue)]+[window(x, 4, 1.1, 1.5) for x in (-6.6, 6.6)],
         e=[door(-3.4, 2, 2.6, leaf=blue)], w_=[door(-3.4, 2, 2.6, leaf=blue)])
    slab(-X, -7, X, 7, H+.3, turf, .3, lining, stone, holes=[(-17, .6, -15.4, 6.2)])
    cope(-X, -7, X, 7, H+.3, h=.75, over=.5, gaps=[('n', -X, X), ('e', 5, 7), ('w', 5, 7)])
    # The bank behind it, grown over.
    fk.ramp(0, 16.6, -.1, H+.3, 180, 2*X-1, 9.7, turf, turf, deep=.4)
    for s in sides:
        face([(s*(X-.5), 16.6, -.4), (s*(X-.5), 6.9, -.4), (s*(X-.5), 6.9, H+.3)], stone_dry, (s, 0, 0))
        face([(s*(X-.5), 16.6, -.1), (s*(X-.5), 6.9, H+.3), (s*(X+1.6), 6.9, -.4), (s*(X+1.2), 15, -.4)], turf, (s, .2, .6))
        for y in (-5.8, 1, 5.4):
            pier(s*X, y, -1.5, H+.2, 90*s, 1.4, 1.6)
        lintel(s*(X), -3.4, 2.8, 3.4, 90*s, .7, 1.2)
    for x in (-19, -10, -3.4, 3.4, 10, 19):
        pier(x, -7, -1.5, H+.2, 180, 1.4, 1.8)
    for x in (-13, 0, 13):
        lintel(x, -7, 2.9, 4, 180, .8, 1.5)
    letters('STORM SHELTER', 0, -8.54, 3.3, .5, 180, white)
    rng = random.Random(4)
    for i in range(46):
        x, y = rng.uniform(-17.5, 17.5), rng.uniform(7.5, 16)
        bush(x, y, (16.6-y)/9.7*(H+.4)-.25, rng.uniform(.4, .8), ('grass', 'heather', 'grass', 'small')[i % 4], i)
    for i in range(16):
        bush(rng.uniform(-17.5, 17), rng.uniform(-5.6, -1.6), H+.24, rng.uniform(.35, .6), ('grass', 'heather')[i % 2], i)
    # The roof: hooded vents, a lantern of glass one can hide behind, the way down inside.
    for x in (-9, 9):
        box(x, .8, H+.95, 4, 2.4, 1.3, ivory, bevel=.12, hard=True)
        for k in sides:
            pane(x, .8+k*1.2, H+1, 3.2, .6, 90-90*k, lit)
    vent(2.4, 3, H+.3, 2, 1.6, 1.2)
    parapet(-17.2, .4, -15.2, 6.2, H+.3, stone, 1.05, .2, gaps=[('s', -17, -15.4)])
    stairs(-16.2, 6.2-.02, .08, H+.3, 180, steel, hand=ochre, step=grate)
    # Inside: benches, bunks, a kitchen: a town can sit out a storm in here.
    fk.wall((-9.6, 6.8), (-9.6, -6.8), .08, H-.1, lining, openings=[door(2.6, 1.8, 2.6)], t=.3)
    fk.wall((9.6, -6.8), (9.6, 6.8), .08, H-.1, lining, openings=[door(2.6, 1.8, 2.6)], t=.3)
    for x in (-6.4, -2, 2.4, 6.6):
        fc.table(x, 2.4, .08, 2.6, 1.1, 90)
    box(0, 6.2, .55, 7, .8, .95, wood, hard=True)
    for x in (-3.2, 3.2):
        block(x, -2.4, .08, H, .7, .7, stone)
    for i in range(4):
        cot(11.4+i*2.2, 5.4, .08, 0, (canvas, tarp, coral, canvas)[i])
        cot(11.4+i*2.2, -.4, .08, 0, (tarp, canvas, canvas, coral)[i])
    rack(-12, 6.2, .08, 180, 2.6, seed=5)
    lockers(-12, .6, .08, 0, 5)
    for x, y in ((-13.4, 3.6), (-11.4, 3.2)):
        case(x, y, .08, 1.2, 1.2, 1.1, ivory)
    strips([(x, y) for x in (-14, -5, 5, 14) for y in (-3.6, 3)], H-.05, 0, 2.6)
    point('door', 0, -6.8, .08, 180)
    point('door.2', -13, -6.8, .08, 180)
    point('door.3', 13, -6.8, .08, 180)
    point('door.4', X-.2, -3.4, .08, 90)
    point('door.5', -X+.2, -3.4, .08, 270)
    point('work.1', 0, 5, .08, 0)
    point('spawn', 14.6, -4, .08)
    point('roof', 0, 0, H+.3)


@piece('Battery court, 28 x 21 m: rows of cabinets under a roof of solar panels, walls round it, three ways in; one can go through it in a dozen lines')
def batteries():
    fk.footing(-14, -10.5, 14, 10.5, grit, tar, lip=.1)
    for a, b in (((14, 10.3), (2, 10.3)), ((-2, 10.3), (-14, 10.3)), ((-14, -10.3), (-9, -10.3)), ((-5, -10.3), (14, -10.3)), ((13.8, -10.5), (13.8, -2)), ((13.8, 2), (13.8, 10.5)), ((-13.8, 10.5), (-13.8, -10.5))):
        fk.wall(a, b, -.6, 2.9, stone, stone, t=.4)
        m = ((a[0]+b[0])/2, (a[1]+b[1])/2)
        w = max(abs(a[0]-b[0]), .7), max(abs(a[1]-b[1]), .7)
        box(*m, 2.36, *w, .16, ivory, bevel=.04)
    for a in sides:
        for b in sides:
            block(a*13.75, b*10.25, -.6, 2.7, .9, .9, stone, bevel=.06)
    for x, y in ((2, 10.3), (-2, 10.3), (-9, -10.3), (-5, -10.3), (13.8, -2), (13.8, 2)):
        block(x, y, -.6, 2.8, .8, .8, stone, bevel=.06)
        with fine():
            box(x, y, 2.95, .4, .4, .3, amber)
    for i, x in enumerate((-9.6, -4.8, 0, 4.8, 9.6)):
        for y in (-4.6, 3.4):
            if (i, y) == (2, 3.4):
                continue
            box(x, y, 1.02, 1.5, 5, 1.9, (ivory, ivory, blue)[i % 3], bevel=.05)
            solid(x, y, 1.02, 1.5, 5, 1.9)
            with fine():
                for k in range(4):
                    for q in sides:
                        box(x+q*.77, y-1.85+k*1.22, 1.1, .04, 1, 1.4, steel)
                        box(x+q*.8, y-1.85+k*1.22, 1.55, .03, .5, .12, screen if (k+i) % 3 else amber)
                for q in range(3):
                    bar((x-.4+q*.4, y-2.5, 2), (x-.4+q*.4, y-2.5, 3.5), .05, (rust, steel, orange)[q], 5)
    # The roof: panels on a slant.
    for x in (-12, -4, 4, 12):
        for y in (-7.8, 6.8):
            if (x, y) in ((-4, 6.8), (4, 6.8)):
                pass
            block(x, y, -.5, 3.6 if y < 0 else 5.2, .3, .3, steel)
        bar((x, -8.6, 3.55), (x, 7.6, 5.35), .14, steel, 5)
    t = math.degrees(math.atan2(1.8, 16.2))
    for i in range(6):
        for j in range(4):
            y = -6.6+j*4.05
            z = 3.55+(y+8.6)*1.8/16.2+.16
            box(-10.4+i*4.16, y, z, 4, 3.8, .1, glass, 0, t)
            with fine():
                box(-10.4+i*4.16, y, z, 4.1, .1, .12, ivory, 0, t)
    solid(0, -.5, 4.5, 25, 16.4, .2, 0, t)
    box(0, 4.6, 1.2, 3.4, 2.4, 2.2, orange, bevel=.08, hard=True)
    with fine():
        for k in range(5):
            box(-1.2+k*.6, 5.86, 1.2, .3, .1, 1.4, dark)
            lathe(-1.2+k*.6, 4.6, [(.12, 2.3), (.18, 2.5), (.12, 2.7), (.1, 3)], ivory, 8, False)
    desk(-12.6, 8.4, .08, 270, 2)
    reel(11.6, 8.4, .08, .9, 0)
    case(11.6, -8.6, .08, 1.3, 1.3, 1.1, blue)
    light(-7, 9.9, 2.2)
    light(7, -9.9, 2.2)
    point('work.1', 0, 7.2, .08, 180)
    point('work.2', -11.4, 8.4, .08, 270)


def _slatehouse(shut_, seed=0):
    H = 3.2
    plinth(-5, -4, 5, 4)
    if shut_:
        fk.block(0, 0, -1.5, H, 10, 8, stone)
        for y, t in ((4, 0), (-4, 180)):
            pane(2.4, y, 1.6, 1.8, 1.2, t, lit)
            pane(-2.6, y, 1.6, 1.8, 1.2, t, glass)
        box(.1, 4.06, 1.2, 1.2, .12, 2.3, blue)
    else:
        hall(0, 0, 10, 8, 0, H, stone, lining, n=[door(0, 1.6, leaf=blue), window(-3, 1.8, 1.2, 1), window(3, 1.8, 1.2, 1)],
             s=[door(2.6, 1.6, leaf=blue), window(-2.4, 2.2, 1.2, 1)], e=[window(0, 1.8, 1.2, 1)], w_=[window(1, 1.8, 1.2, 1)])
        slab(-5, -4, 5, 4, H+.2, wood, .2, lining)
        fk.wall((-.9, -3.8), (-.9, 3.8), .08, H-.1, lining, openings=[door(-1.6, 1.5)], t=.2)
        cot(-4, 2.4, .08, 0, tarp)
        cot(-2.2, 2.4, .08, 0, canvas)
        lockers(-4.4, -1, .08, 90, 3)
        fc.table(2.6, .6, .08, 1.8, 1)
        box(4.3, -2.8, .55, .8, 1.6, .95, steel, hard=True)
        light(-2.8, 0, H-.05)
        light(2.4, 0, H-.05)
        point('door', 0, 3.8, .08)
        point('door.2', 2.6, -3.8, .08, 180)
        point('work.1', 3, -2.6, .08, 90)
    under = pitched(-5, -4, 5, 4, H+.25, H+3.4, 'x', .5, slate, wood)
    for s in sides:
        gablewall(s*4.85, -4, 4, H, under, s, 'x', stone, lining, .3)
        pane(s*5.02, 0, H+1.1, 1.1, .9, 90*s, lit if (s > 0) != shut_ else glass)
        tier(s*5, 4, -1.5, H, .9, .9, .7, .7, stone)
        tier(s*5, -4, -1.5, H, .9, .9, .7, .7, stone)
    box(3.2, -1.2, H+3, .9, .9, 2.2, stone, bevel=.06)
    box(3.2, -1.2, H+4.2, 1.1, 1.1, .16, steel)
    lintel(0 if not shut_ else .1, 4, 2.55, 2.2, 0, .35, .7)
    bed(-4.4, 4.5, -1.6, 5.2, 0, .5, seed=seed)


@piece('House of Bell Sound, 10 x 8 m: stone under a steep blue roof; its two rooms are open, with a door on both sides')
def slatehouse():
    _slatehouse(False, 3)


@piece('House of Bell Sound, 10 x 8 m, locked')
def slatehouse_shut():
    _slatehouse(True, 7)


@piece('Way sign at Bell Sound')
def sign_bell():
    cp._sign((('DAVIT', 1), ('KELP', 1), ('BREAKERS', -1), ('SALT MARSH', -1)))


# ==== C7 Kelp and C8 Moraine: what a camp is made of ==========================================================

def cloth(at, nu, nv, color, name='awning'):
    """A cloth of nu x nv faces, both its sides; at(u, v) for u, v from 0 to 1."""
    with mark(name):
        for i in range(nu):
            for j in range(nv):
                q = [Vector(at(a/nu, b/nv)) for a, b in ((i, j), (i+1, j), (i+1, j+1), (i, j+1))]
                n = (q[2]-q[0]).cross(q[3]-q[1]).normalized()
                for k in sides:
                    face([p+n*.012*k for p in q], color, n*k)


def boulder(x, y, rx, ry, h, seed=0, color=granite_, cap=.0, n=2, hard=True, base=-1.5, lean=0.):
    """A glacier's boulder: a round thing the ice has cut flat on some sides. cap: how much snow lies on it (up to 1);
    n: how fine, 2 for small ones, 3 for those one stands beside."""
    import bmesh
    rng = random.Random(seed)
    planes = []
    for i in range(13):                                     # where the ice has cut it, and how far from the middle
        a, e = rng.uniform(0, math.tau), rng.uniform(-.25, 1.1)
        planes.append((Vector((math.cos(a)*math.cos(e), math.sin(a)*math.cos(e), math.sin(e))), rng.uniform(.68, .93)))
    planes.append((Vector((rng.uniform(-.2, .2), rng.uniform(-.2, .2), 1)).normalized(), .84))
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=n, radius=1)
    for v in bm.verts:
        d = v.co.normalized()
        r = min([1.]+[q/max(d.dot(m), .05) for m, q in planes])
        r *= 1+.018*math.sin(9*d.x+seed)*math.sin(8*d.y+2*seed)*(1 if n > 2 else 2)
        z = d.z*r
        v.co = Vector((x+rx*d.x*r*1.08+lean*z*h, y+ry*d.y*r*1.08, h*(z*.78+.3) if z > -.3 else base*min(1, (-z-.3)*4)))
    for f in bm.faces:
        q = [v.co.copy() for v in f.verts]
        m = f.calc_center_median()
        if max(v.z for v in q) < base*.9 or f.calc_area() < 1e-5:
            continue
        nn = (q[1]-q[0]).cross(q[2]-q[0]).normalized()
        if nn.dot(m-Vector((x+lean*m.z, y, h*.3))) < 0:
            nn = -nn
        white_ = cap and nn.z > 1.02-.45*cap-.05*math.sin(3*m.x+2*m.y)
        face(q, snow if white_ else granite_dark if color is granite_ and (nn.x*.7-nn.y*.5+.2*nn.z) < -.45 else color, nn)
    bm.free()
    if hard:
        for z0, z1, q in ((base, .5*h, 1.5), (.5*h, .78*h, 1.2), (.78*h, .93*h, .8)):
            solid(x+lean*(z0+z1)/2, y, (z0+z1)/2, rx*q, ry*q, z1-z0)


def outboard(x, y, z, turn=0, open_=False):
    """An outboard engine, clamped at z, its shaft hangs down 1.2 m."""
    def p(a, b):
        return off(x, y, turn, a, b)
    box(*p(0, -.12), z+.38, .5, .72, .56, ivory, turn, bevel=.12)
    with fine():
        box(*p(0, -.12), z+.16, .52, .74, .1, blue, turn)
        if open_:
            box(*p(0, -.62), z+.6, .5, .1, .6, ivory, turn, 30, bevel=.04)
            box(*p(0, -.12), z+.7, .34, .5, .16, steel, turn)
    box(*p(0, -.05), z-.4, .16, .34, .96, steel, turn)
    box(*p(0, -.15), z-.86, .34, .6, .05, steel, turn)
    a, b = p(0, .16), p(0, -.42)
    sk.tube([(*a, z-1.02), (*b, z-1.02)], .1, steel, 8)
    propeller(*p(0, -.5), z-1.02, .2, turn+180)


def rib(x, y, z, turn=0, long=5.2, engine=True, hard=True):
    """An open boat with orange tubes; its bow looks towards turn; z is its keel."""
    def p(a, b, c=0):
        return (*off(x, y, turn, a, b), z+c)
    L, W = long/2, .92
    side_ = [(-W, -L, .5), (-W, L*.25, .5), (-W*.82, L*.62, .56), (-W*.4, L*.9, .66), (0, L, .72)]
    for k in sides:
        sk.tube([p(-k*a, b, c) for a, b, c in side_], .25, orange, 9, smooth=True)
        with fine():
            sk.tube([p(-k*a*1.2, b, c+.12) for a, b, c in side_[:3]], .03, dark, 5)
            for a, b, c in side_[1:3]:
                sk.tube([p(-k*a, b-.12, c), p(-k*a, b+.12, c)], .265, dark, 9)
    face([p(-W, -L, .34), p(W, -L, .34), p(W*.8, L*.6, .4), p(0, L*.95, .5), p(-W*.8, L*.6, .4)], grate, (0, 0, 1))
    for k in sides:
        face([p(k*W, -L, .34), p(k*W*.8, L*.6, .4), p(0, L*.95, .5), p(0, -L, .0)], dark, (*off(0, 0, turn, k, 0), -.8))
    box(*p(0, -L+.1, .5), 1.5, .12, .5, steel, turn)
    box(*p(0, -.5, .72), .6, .62, .8, ivory, turn, bevel=.06)
    box(*p(0, -1.2, .6), .9, .5, .5, dark, turn, bevel=.06)
    with fine():
        box(*p(0, -.3, 1.2), .56, .05, .3, glass, turn, 20)
    if engine:
        outboard(*p(0, -L-.02), .72, turn)
    if hard:
        solid(*p(0, 0, .45), 2.2, long, .9, turn)


def kelpline(a, b, z, seed=0, long=1.5):
    """Kelp over a pole from a to b, close together: straps with a fold, each seen from both sides."""
    rng = random.Random(seed)
    a, b = Vector(a), Vector(b)
    go = (b-a).normalized()
    side = Vector((-go.y, go.x, 0))
    n = int((b-a).length/.27)
    a.z = b.z = z
    sk.tube([a-go*.25, b+go*.25], .06, wood, 6)
    for i in range(n):
        p = a+(b-a)*(i+.5)/n+go*rng.uniform(-.05, .05)
        w, h, k = rng.uniform(.1, .17), long*rng.uniform(.6, 1.05), rng.choice((-1, 1))
        c = rng.choice((kelp, kelp, kelp_dark))
        rows = [(w*.8, 0, .07*k), (w, h*.45, .1*k+rng.uniform(-.06, .06)), (w*.35, h, rng.uniform(-.1, .1))]
        tw = rng.uniform(-.12, .12)
        q = [[p+go*(s*ww+tw*j)+side*d+Vector((0, 0, .05-hh)) for s in sides] for j, (ww, hh, d) in enumerate(rows)]
        for u, v in zip(q, q[1:]):
            face([u[0], u[1], v[1], v[0]], c, side)
            face([u[0], u[1], v[1], v[0]], c, -side)


@piece('Repair tent of Kelp, 12 x 8 m: outboards on their stands under a blue tarpaulin, open to the shore track (+Y)')
def repairtent():
    slab(-6, -4, 6, 4, .1, wood, .5, steel)
    with fine():
        for i in range(29):
            box(-5.7+i*.41, 0, .102, .03, 7.96, .012, dark)
    top = lambda u, v: (-6.5+13*u, -4.4+9*v, 3.0+1.15*(1-abs(2*v-1)**1.4)+.5*v-.22*abs(math.sin(math.pi*2*u))*(.4+.6*abs(2*v-1)))
    cloth(top, 12, 8, tarp)
    for x in (-6.2, 0, 6.2):
        for y, z in ((-4.2, 3.02), (4.2, 3.5)):
            sk.tube([(x, y, -.6), (x, y, z)], .09, wood, 7)
            solid(x, y, z/2, .2, .2, z)
        with fine():
            for k, y in ((-1, -4.2), (1, 4.2)):
                bar((x, y, 3), (x+.4*(1 if x > 0 else -1 if x < 0 else 0), y+k*1.5, 0), .02, rope, 4)
        if x:
            sk.tube([(x, 0, .1), (x, 0, 4.36)], .09, wood, 7)
    solid(0, 0, 3.95, 12.4, 8.2, .2)
    sk.tube([(-6.4, 0, 4.36), (6.4, 0, 4.36)], .08, wood, 6)
    # Behind: shelves for a wall, two ways past them.
    for x, q in ((-3.9, 1), (3.9, 4)):
        rack(x, -3.3, .1, 0, 3, 2.2, seed=q)
    case(0, -3.5, .1, 1.9, 1, 1.15, blue)
    case(.2, -3.5, 1.25, 1.2, .8, .7, ivory)
    # In the middle: engines on trestles, one of them open, the point between them.
    for x, y, t, o in ((-3.6, .9, 200, True), (-1.9, 1.3, 170, False), (3.4, 1.1, 190, False)):
        for k in sides:
            boom((x+k*.45, y+.35, .1), (x+k*.1, y, 1.35), (.09, .09), (.09, .09), ochre)
            boom((x+k*.45, y-.35, .1), (x+k*.1, y, 1.35), (.09, .09), (.09, .09), ochre)
        box(x, y, 1.32, .8, .16, .1, wood)
        outboard(x, y+.05, 1.35, t, o)
        solid(x, y, .95, .9, .8, 1.7)
    fc.table(-4.6, -1.2, .1, 1.9, .9, 90, False)
    fc.table(4.7, -1, .1, 2.2, .9, 90, False)
    with fine():
        for i, (x, y, c) in enumerate(((-4.6, -1.7, rustred), (-4.5, -.8, steel), (4.7, -1.6, blue), (4.6, -.7, ochre), (4.8, -.2, steel))):
            box(x, y, .98, .5-.1*(i % 2), .34, .2, c, 20*i)
    for x in (-5.7, 5.7):
        for i in range(3):
            coil(x, 2.6-i*.7, 1.9, .3, 90 if x < 0 else 270, (rope, orange, rope)[i])
    case(5.2, 3.1, .1, 1, .8, .9, rustred)
    lathe(-5.3, 3.3, [(.3, .1), (.3, .98), (0, .98)], blue, 12, True, hard=True)
    for x in (-3, 3):
        light(x, 0, 4.1, 90, 1.6)
        with fine():
            lathe(x, 3.9, [(.05, 3.3), (.14, 3.2), (.14, 2.9), (.05, 2.84)], amber, 8)
    point('door', 1.2, 4, .1)
    point('door.2', -1.68, -3.6, .1, 180)
    point('door.3', 1.68, -3.6, .1, 180)
    point('work.1', -3.6, -.3, .1)
    point('work.2', 3.7, 2.3, .1, 180)
    point('work.3', -1.8, 2.7, .1, 180)
    point('capture', .8, 0, .1)


@piece('Scout post of Kelp: a stone deck on the rocks, 3 m up, with its glass towards the lake and the mast of the camp')
def scoutmast():
    Z = 3.1
    for x, y, a, b, h, q in ((-3.4, 1.6, 3, 2.4, 2.6, 1), (3.6, 1.2, 2.8, 2.6, 2.3, 5), (.4, 3.6, 3, 2.1, 2.2, 8), (-2.6, -2.8, 2.2, 1.8, 1.7, 11), (3.2, -2.6, 1.9, 1.7, 1.3, 14)):
        boulder(x, y, a, b, h, q, granite_)
    O = [(3.2*math.cos(math.radians(22.5+45*i)), 3.2*math.sin(math.radians(22.5+45*i))) for i in range(8)]
    prism([(a*.86, b*.86) for a, b in O], -1.5, Z-.3, stone)
    prism(O, Z-.3, Z, ivory, top=deck)
    solid(0, 0, (Z-1.5)/2, 5.7, 5.7, Z+1.5)
    rail([(O[i][0]*.96, O[i][1]*.96) for i in (6, 7, 0, 1, 2, 3, 4)], Z, blue)
    run = Z/SL
    stairs(-.0, -2.9-run, 0, Z, 0, stone, 1.8, hand=ochre, step=stone, shut=True)
    # The mast: a lattice of three legs, boxes, a lamp.
    c = (-1.5, 1.3)
    leg = [(c[0]+.42*math.cos(math.radians(a)), c[1]+.42*math.sin(math.radians(a))) for a in (90, 210, 330)]
    for i in range(3):
        a, b = leg[i], leg[(i+1) % 3]
        sk.tube([(*a, Z), (c[0]+(a[0]-c[0])*.5, c[1]+(a[1]-c[1])*.5, Z+11)], .05, steel, 5)
        with fine():
            for j in range(9):
                f0, f1 = 1-.5*j/9, 1-.5*(j+1)/9
                bar((c[0]+(a[0]-c[0])*f0, c[1]+(a[1]-c[1])*f0, Z+11*j/9), (c[0]+(b[0]-c[0])*f1, c[1]+(b[1]-c[1])*f1, Z+11*(j+1)/9), .025, steel, 4)
    solid(*c, Z+5.5, .8, .8, 11)
    for z, t in ((Z+6.4, 200), (Z+8, 60), (Z+9.4, 300)):
        q = off(*c, t, 0, .5)
        box(*q, z, .4, .24, 1.1, ivory, t, bevel=.04)
    lathe(*c, [(.12, Z+11), (.2, Z+11.2), (.2, Z+11.6), (0, Z+11.8)], amber, 8)
    # The glass.
    lathe(1.3, .9, [(.3, Z), (.24, Z+.2), (.16, Z+.3), (.14, Z+1.1)], blue, 10, hard=False)
    box(1.3, .9, Z+1.4, .9, 1.1, .42, ivory, 20, 4, bevel=.1)
    for k in sides:
        p = off(1.3, .9, 20, k*.24, .5)
        q = off(1.3, .9, 20, k*.24, .8)
        sk.tube([(*p, Z+1.42), (*q, Z+1.44)], .17, dark, 10)
    solid(1.3, .9, Z+.8, .9, 1, 1.6)
    case(-1.9, -.9, Z, .9, .7, .7, ochre)
    point('roof', .4, -.6, Z)
    point('post.1', 1.2, -.4, Z, 20)


@piece('Drying racks of Kelp, 13 x 6 m: three lines of straps on poles')
def kelpracks():
    for i, (y, x0, x1) in enumerate(((2.3, -6.4, 5.4), (0, -5.6, 6.4), (-2.3, -4.4, 6.2))):
        z = 2.5
        n = 3 if i < 2 else 3
        for j in range(n):
            x = x0+(x1-x0)*j/(n-1)
            for k in sides:
                sk.tube([(x, y+k*.75, -.4), (x, y-k*.1, z+.25)], .07, wood, 6)
            bar((x, y-.5, .7), (x, y+.5, .7), .05, wood, 5)
            solid(x, y, 1.2, .2, 1, 2.4)
        for j in range(n-1):
            a, b = x0+(x1-x0)*j/(n-1), x0+(x1-x0)*(j+1)/(n-1)
            kelpline((a+.3, y, 0), (b-.3, y, 0), z, i*7+j)
            solid((a+b)/2, y, 1.75, b-a-.4, .22, 1.5)


@piece('Table where the kelp is cut and packed, 3 m')
def kelptable():
    box(0, 0, .82, 3, 1.1, .08, wood)
    for x in (-1.3, 1.3):
        for k in sides:
            bar((x, k*.45, 0), (x, k*.3, .8), .05, wood, 5)
    solid(0, 0, .45, 3, 1.1, .9)
    kelpline((-1.2, .1, 0), (1.3, .1, 0), .96, 3, .5)
    rng = random.Random(4)
    for i, (x, y) in enumerate(((-2.1, .2), (2.2, -.1), (2.2, .9))):
        box(x, y, .26, .8, .6, .5, dark, 12*i, hard=True)
        for j in range(6):
            q = off(x, y, 12*i, rng.uniform(-.3, .3), rng.uniform(-.2, .2))
            box(*q, .53, .3, .2, .08, (kelp, kelp_dark)[j % 2], rng.uniform(0, 180), 20)


@piece('Boat shed of Kelp, 12 x 7 m, and its slip, 16 m along -Y down into the lake')
def kelpshed():
    fk.pit(-3.6, -21, 3.6, -5)
    slab(-6, -3.5, 6, 3.5, .08, indoor, 1.4, stone, stone)
    H = 3.7
    fk.wall((6, 3.3), (-6, 3.3), 0, H, ivory, lining, openings=[dict(at=1, w=4.4, lo=0, hi=3.2, leaf=None, frame=True, pane=None), door(-4, 1.5, leaf=blue)], t=.3)
    fk.wall((-6, -3.3), (6, -3.3), 0, H, ivory, lining, openings=[dict(at=0, w=4.6, lo=0, hi=3.2, leaf=None, frame=True, pane=None), window(-4, 1.8, 1.1, 1.1), window(4, 1.8, 1.1, 1.1)], t=.3)
    fk.wall((6, -3.3), (6, 3.3), 0, H, ivory, lining, openings=[door(0, 1.5, leaf=blue)], t=.3)
    fk.wall((-6, 3.3), (-6, -3.3), 0, H, ivory, lining, openings=[window(0, 2.6, 1.1, 1.1)], t=.3)
    under = pitched(-6.1, -3.4, 6.1, 3.4, H, 5.9, 'x', .6, slate, wood)
    for s in sides:
        gablewall(s*5.95, -3.4, 3.4, H, under, s, 'x', ivory, lining, .3)
        for y in (-3.4, 3.4):
            pier(s*6, y, -1.4, H-.1, 90*s, .8, .7)
    lamps(-6, 3.9, 3.4, 0, .5, .8)
    lamps(6, 3.9, 3.4, 0, .5, .8)
    box(-1, 3.6, 3.45, 5.2, .3, .5, blue)
    letters('KELP', -1, 3.76, 3.45, .4, 0, white)
    # The boat on its trailer, and what belongs to her.
    rib(-.9, -.3, .5, 180, 5.4)
    for k in sides:
        box(k*.6-.9, -.3, .42, .12, 5, .14, steel)
        for y in (-1.4, .4):
            sk.tube([(k*.8-.9, y, .3), (k*1.-.9, y, .3)], .26, dark, 10)
    bench(5.4, -2, .08, 270, 1.8)
    rack(-5.1, .9, .08, 90, 2.4, seed=2)
    for i in range(4):
        coil(-3.4-.5*i, -3.05, 1.9, .3, 0, (orange, rope, orange, ivory)[i])
    case(4.7, 2.3, .08, 1.1, .9, 1., orange)
    case(-4.6, -2.4, .08, 1.3, .9, 1.1, blue)
    strips([(-3, 0), (3, 0)], H-.2, 90, 2)
    # Down to the water.
    fk.ramp(0, -3.5, .08, -3.2, 180, 5, 17, tar, stone, deep=1.2)
    for k in sides:
        block(k*2.9, -12, -5.5, .0, .7, 1.2, stone)
        a = math.degrees(math.atan2(3.28, 17))
        box(k*2.75, -12, -1.4, .5, 17.3, .5, stone, 0, a)
        with fine():
            box(k*.8, -12, -1.52, .12, 17.2, .08, steel, 0, a)
        for y in (-9, -15, -20):
            bar((k*3.3, y, -5), (k*3.3, y, 1), .16, wood, 7)
            solid(k*3.3, y, -2, .3, .3, 6)
    point('door', -1, 3.2, .08)
    point('door.2', 1.35, -3.2, .08, 180)
    point('door.3', 5.9, 0, .08, 90)
    point('work.1', 4.4, -2, .08, 90)
    point('work.2', -3.2, .4, .08, 90)
    point('post.1', -3.2, 1.9, .08, 0)


@piece('Orange boat with an outboard, 5 m, afloat; the water is at 0')
def dinghy():
    rib(0, 0, -.3, 0, 5.2)


def _dome(color, trim_, seed=0):
    """A camp's dome tent, 5 x 4.4 m, its door towards +Y."""
    n, m, R, D, Hh = 16, 5, 2.5, 2.2, 2.3
    P = lambda i, j: (R*math.cos(math.tau*i/n)*math.cos(math.pi/2*j/m)**.7, D*math.sin(math.tau*i/n)*math.cos(math.pi/2*j/m)**.7, Hh*math.sin(math.pi/2*j/m)**.92)
    for j in range(m):
        for i in range(n):
            q = [P(i, j), P(i+1, j), P(i+1, j+1), P(i, j+1)] if j < m-1 else [P(i, j), P(i+1, j), (0, 0, Hh)]
            v = Vector(P(i+.5, j+.5))
            face(q, trim_ if j == 0 else color, Vector((v.x, v.y, v.z*1.1)))
    for a in (30, 75, 105, 150):
        i = a/360*n
        sk.tube([(P(i, j/2)[0]*1.01, P(i, j/2)[1]*1.01, P(i, j/2)[2]*1.01) for j in range(2*m)], .035, trim_, 5)
        i += n/2
        with fine():
            sk.tube([(P(i, j/2)[0]*1.01, P(i, j/2)[1]*1.01, P(i, j/2)[2]*1.01) for j in range(2*m)], .035, trim_, 5)
    # The door: a hood, lit inside.
    for k in sides:
        face([(k*.75, 2.75, 0), (k*.75, 1.6, 0), (k*.6, 1.4, 1.7), (k*.5, 2.75, 1.55)], color, (k, 0, .2))
        face([(k*.74, 2.75, 0), (k*.74, 1.6, 0), (k*.59, 1.4, 1.7), (k*.49, 2.75, 1.55)], color, (-k, 0, -.2))
    face([(-.5, 2.75, 1.55), (.5, 2.75, 1.55), (.6, 1.3, 1.75), (-.6, 1.3, 1.75)], trim_, (0, 0, 1))
    face([(-.72, 2.2, .02), (.72, 2.2, .02), (.55, 2.1, 1.6), (-.55, 2.1, 1.6)], lit, (0, 1, 0))
    with fine():
        for a in range(0, 360, 45):
            c, s = math.cos(math.radians(a+20)), math.sin(math.radians(a+20))
            bar((c*2.2, s*1.95, 1.2), (c*3.5, s*3.2, 0), .015, rope, 3)
    case(1.6, 2.7, 0, .7, .5, .5, (ochre, orange)[seed], 20)
    solid(0, 0, .8, 4.4, 3.4, 1.6)
    solid(0, 0, 1.85, 2.6, 2.2, .7)
    solid(0, 2.2, .8, 1.4, 1.1, 1.5)


@piece('Dome tent for two, cream, its lamp is on')
def dometent():
    _dome(tent_, tent_blue)


@piece('Dome tent for two, blue, its lamp is on')
def dometent_blue():
    _dome(tent_blue, tent_, 1)


@piece('Stores of a camp, 7 x 8 m: a hut on a stone foot with a flight to its roof, trucks unload in front of it (+Y)')
def camphut():
    H = 3.5
    plinth(-3.5, -4, 3.5, 4)
    hall(0, 0, 7, 8, 0, H-.3, stone, lining, n=[door(-.6, 2.4, 2.6), window(2.2, 1.2, 1., 1.2)], s=[door(1.4, 1.5, leaf=blue), window(-1.6, 1.6, 1, 1.2)], w_=[window(0, 2.4, 1, 1.2)])
    crown_wall(7, 8, H, .95, .4, gaps=[('e', 2.2, 3.8)])
    for a in sides:
        for b in sides:
            pier(a*3.5, b*4, -1.4, H, 0 if b > 0 else 180, 1.1, 1.)
    lamps(-3.5, 4, H, 0, .6, .8)
    lamps(3.5, 4, H, 0, .6, .8)
    box(0, 4.12, H-.42, 5.6, .16, .5, blue)
    # A canopy over the door, a kerb trucks back up to.
    boom((-2.6, 4.7, 2.95), (1.6, 4.7, 2.95), (1.1, .12), (1.1, .12), blue, .03)
    solid(-.5, 4.7, 2.95, 4.2, 1.1, .12)
    hx, hy = stairs(4.9, 3.-H/SL, 0, H, 0, steel, 1.5, hand=ochre, rails='r', step=grate)
    slab(3.3, hy, 5.7, hy+1.7, H, grate, .16, steel)
    rail([(5.65, hy), (5.65, hy+1.65), (3.7, hy+1.65)], H, ochre)
    block(5.5, hy+1.5, -1.4, H-.16, .16, .16, steel)
    fk.wall((-3.2, .4), (3.2, .4), .08, H-.4, lining, openings=[door(-1.9, 1.5)], t=.2)
    rack(-2.8, -1.4, .08, 90, 2.6, seed=1)
    rack(-1.8, -3.2, .08, 0, 2.4, seed=5)
    rack(-1.85, 2.55, .08, 90, 2., seed=3)
    desk(2.3, 2.6, .08, 90, 1.5)
    pallet_spot(1, .4, -.6)
    strips([(0, -2), (0, 2)], H-.36, 0, 2)
    vent(1.4, -2, H, 1.6, 1.3, .95)
    case(-2.2, .4, H, 1.4, .9, 1, ochre)
    mast(-2.4, -2.8, H, 5)
    point('door', -.6, 3.8, .08)
    point('door.2', 1.4, -3.8, .08, 180)
    point('bay', -.5, 9.35, 0)
    point('work.1', 1.2, 2.6, .08, 90)
    point('post.1', .6, 2.6, H)
    point('roof', 0, 0, H)


@piece('Kelp under the surface, 9 x 6 m, all of it leans with the current; the water is at 0')
def kelpbed():
    rng = random.Random(12)
    for i in range(46):
        x, y = rng.uniform(-4.4, 4.4), rng.uniform(-2.6, 2.6)
        a = math.radians(70+rng.uniform(-22, 22))
        go, sd = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
        L, w = rng.uniform(1.8, 3.6), rng.uniform(.12, .24)
        p = [Vector((x, y, -1.1)), Vector((x, y, -.6))+go*.4, Vector((x, y, -.3))+go*(L*.45)+sd*rng.uniform(-.3, .3), Vector((x, y, -.2))+go*(L*.8)+sd*rng.uniform(-.4, .4), Vector((x, y, -.24))+go*L]
        ws = (w*.5, w*.8, w, w*.8, .02)
        c = rng.choice((kelp, kelp_dark))
        for j in range(4):
            face([p[j]-sd*ws[j], p[j]+sd*ws[j], p[j+1]+sd*ws[j+1], p[j+1]-sd*ws[j+1]], c, (0, 0, 1))
    solid(0, 0, -2.4, .4, .4, .4)


@piece('Way sign at Kelp')
def sign_kelp():
    cp._sign((('LOW WHARF', 1), ('BEACON', 1), ('BELL SOUND', -1), ('DAVIT', -1)))


# ---- Moraine ------------------------------------------------------------------------------------------------

@piece('Boulder the glacier left, 12 x 10 m, 8 m high, snow on its back')
def granite():
    boulder(0, 0, 6, 5, 8, 3, cap=.7, n=3, lean=.04)
    boulder(-5.6, -3.4, 2.3, 2, 2.4, 9, cap=.7)
    boulder(4.9, 4.1, 2.6, 2, 2, 15, cap=.7)


@piece('Long boulder, 13 x 6 m, 5 m high')
def granite_long():
    boulder(0, 0, 6.5, 3.1, 5, 21, cap=.7, n=3)
    boulder(5.4, -2.6, 2, 1.7, 1.7, 26, cap=.7)


@piece('Low boulders, 6 m across: cover to crouch behind')
def granite_low():
    boulder(-1.1, 0, 2., 1.5, 1.5, 31, cap=.7)
    boulder(1.6, .5, 1.5, 1.2, 1.15, 35, cap=.7)
    boulder(.6, -1.4, .9, .8, .7, 38)


@piece('Boulder with a way up, 9 x 8 m: steps cut into it, boards and a windbreak on its back at 4 m')
def granite_steps():
    Z = 4.
    run = Z/SL
    boulder(1.7, 1.4, 4.6, 3.8, 4.15, 44, n=3, hard=False)
    boulder(-3.4, 2.7, 2.5, 2.2, 2.8, 47, cap=.7)
    solid(1.7, 1.4, 1.2, 6.4, 5.2, 5.5)
    slab(-1.2, -.9, 4.4, 3.8, Z, wood, .35, steel)
    with fine():
        for i in range(13):
            box(-1+i*.43, 1.45, Z+.002, .03, 4.66, .012, dark)
    stairs(0, -.9-run, 0, Z, 0, granite_, 1.7, hand=ochre, rails='l', step=granite_, shut=True)
    rail([(1.0, -.85), (4.35, -.85), (4.35, 1.)], Z, ochre)
    for x in (-1.1, 1.6, 4.3):
        bar((x, 3.7, Z), (x, 3.7, Z+1.9), .06, wood, 6)
    cloth(lambda u, v: (-1.1+5.4*u, 3.7-.12*math.sin(math.pi*v), Z+.1+1.6*v-.08*math.sin(math.pi*2*u)), 6, 3, tent_)
    solid(1.6, 3.7, Z+.9, 5.4, .16, 1.7)
    case(3.7, 2.9, Z, 1, .8, .8, orange)
    case(-.6, 3, Z, .8, .8, 1.1, blue)
    point('roof', 1.4, 1, Z)
    point('post.1', .6, 1.8, Z, 0)


def snowcat(x, y, z, turn=0, open_=False):
    """The camp's tracked carrier, 5.4 x 2.6 m; its nose looks towards turn."""
    def p(a, b, c=0):
        return (*off(x, y, turn, a, b), z+c)
    for k in sides:
        n = 14
        loop = []
        for i in range(n):
            t = math.tau*i/n
            c, s_ = math.cos(t), math.sin(t)
            loop.append(((2.1 if c > .05 else -2.1 if c < -.05 else 0)+c*.45, .5+s_*.46))
        w = .62
        for i in range(n):
            (b0, c0), (b1, c1) = loop[i], loop[(i+1) % n]
            o = off(0, 0, turn, 0, (c1-c0))
            face([p(k*1.02-w/2, b0, c0), p(k*1.02+w/2, b0, c0), p(k*1.02+w/2, b1, c1), p(k*1.02-w/2, b1, c1)], dark, (*o, -(b1-b0)))
        for q in sides:
            face([p(k*1.02+q*w/2, b, c) for b, c in loop], steel if q == k else dark, (*off(0, 0, turn, q, 0), 0))
        for b in (-2, -1, 0, 1, 2):
            a0, a1 = p(k*1.3, b, .46), p(k*1.4, b, .46)
            sk.tube([a0, a1], .34, ochre if abs(b) == 2 else steel, 10)
        with fine():
            for i in range(18):
                box(*p(k*1.02, -2.2+i*.26, .97), .66, .06, .05, steel, turn)
    box(*p(0, 0, 1.05), 2.3, 5, .5, orange, turn, bevel=.08)
    box(*p(0, -.6, 1.95), 2.2, 2.9, 1.5, orange, turn, bevel=.16)
    for k in sides:
        box(*p(k*1.1, .15, 2.15), .06, 1, .8, glass, turn)
        box(*p(k*1.1, -1.2, 2.15), .06, 1.2, .7, glass, turn)
    box(*p(0, .86, 2.15), 1.9, .06, .85, glass, turn)
    box(*p(0, 1.6, 1.5), 1.9, 1.4, .55, dark if open_ else orange, turn, bevel=.05)
    if open_:
        box(*p(0, 1.6, 1.8), 1.2, 1., .3, steel, turn, bevel=.04)
        box(*p(0, .95, 2.35), 1.9, .08, 1.3, orange, turn, -28)
        with fine():
            for i in range(4):
                lathe(*p(-.45+.3*i, 1.6)[:2], [(.09, z+1.9), (.09, z+2.08), (0, z+2.1)], brass, 8)
    box(*p(0, 2.95, .7), 2.7, .16, .9, ochre, turn, 12)
    for k in sides:
        bar(p(k*.7, 2.3, .8), p(k*.7, 2.9, .7), .07, steel, 6)
        box(*p(k*.7, 2.52, 1.35), .3, .08, .22, warm, turn)
    for i in (-.6, 0, .6):
        box(*p(i, .5, 2.82), .34, .14, .2, warm, turn)
    box(*p(0, -.9, 2.8), 1.7, 1.9, .12, steel, turn)
    box(*p(.2, -1, 3), 1, 1.1, .34, blue, turn, bevel=.05)
    solid(*p(0, 0, 1.2), 2.7, 5.4, 2.4, turn)


@piece('Snowcat, orange, with a blade, 6 m')
def snowcat_():
    snowcat(0, 0, 0)


@piece('Work tent of Moraine, 15 x 9 m: canvas over a steel frame, a snowcat with its engine open; open to the track (+Y)')
def worktent():
    E, R = 3.7, 5.6
    slab(-7.5, -4.5, 7.5, 4.5, .06, grate, .5, steel)
    for x in (-7.2, -2.4, 2.4, 7.2):
        for k in sides:
            sk.tube([(x, k*4.3, -.4), (x, k*4.3, E)], .1, steel, 8)
            solid(x, k*4.3, E/2, .24, .24, E)
            bar((x, k*4.3, E), (x, 0, R), .07, steel, 6)
        with fine():
            bar((x, -2.2, (E+R)/2), (x, 2.2, (E+R)/2), .04, steel, 5)
    for y, z in ((-4.3, E), (4.3, E), (0, R)):
        sk.tube([(-7.4, y, z), (7.4, y, z)], .07, steel, 6)
    for k in sides:
        cloth(lambda u, v, k=k: (-7.8+15.6*u, k*4.85*v, R+.12-(R-E)*v*1.1-.2*abs(math.sin(math.pi*3.1*u))*math.sin(math.pi*min(1, v*.9+.1))), 12, 4, tent_)
        a = math.degrees(math.atan2(R-E, 4.4))
        solid(0, k*2.3, (R+E)/2+.05, 15.2, math.hypot(4.7, R-E), .16, 0, -k*a)
    cloth(lambda u, v: (-7.7+15.4*u, 4.86, E+.02-.55*v*(1 if int(u*24) % 2 else .8)), 24, 1, tent_blue)
    # Behind and at the ends canvas to the ground, with three gaps to slip out by.
    for x0, x1 in ((-7.2, -2.2), (-.6, 5.2)):
        cloth(lambda u, v, a=x0, b=x1: (a+(b-a)*u, -4.4+.1*math.sin(9*u), .1+(E-.1)*v), 6, 3, tent_)
        solid((x0+x1)/2, -4.4, E/2, x1-x0, .14, E)
    for s in sides:
        y0, y1 = (-4.3, 1.4) if s < 0 else (-2.4, 4.3)
        cloth(lambda u, v, s=s: (s*7.4+.08*math.sin(8*u), y0+(y1-y0)*u, .1+(E-.1)*v), 5, 3, tent_)
        solid(s*7.4, (y0+y1)/2, E/2, .14, y1-y0, E)
        face([(s*7.42, -4.4, E), (s*7.42, 4.4, E), (s*7.42, 0, R)], tent_, (s, 0, 0))
        face([(s*7.38, -4.4, E), (s*7.38, 4.4, E), (s*7.38, 0, R)], tent_, (-s, 0, 0))
    snowcat(-4.5, .5, .06, 14, True)
    # What is being mended, and the point between it and the crates.
    fc.table(1.2, -3.2, .06, 2.4, 1, 0, False)
    with fine():
        for i, (x, c) in enumerate(((.4, rustred), (1, steel), (1.7, ochre), (2.1, blue))):
            box(x, -3.2+.1*(i % 2), .94, .42, .3, .22, c, 15*i)
    for k in sides:
        bar((3.4+k*.5, 1.5, .06), (3.4+k*.12, 1.5, 1), .06, ochre, 5)
    sk.tube([(2.8, 1.5, 1.1), (4, 1.5, 1.1)], .34, steel, 12)
    lathe(3.4, 1.5, [(.2, 1.3), (.3, 1.4), (.3, 1.7), (0, 1.8)], brass, 10)
    solid(3.4, 1.5, .85, 1.3, .8, 1.7)
    rack(6.2, -1.2, .06, 270, 3, seed=2)
    case(6.4, 3.2, .06, 1.2, 1.2, 1.1, blue)
    case(6.3, 3.1, 1.16, .9, .9, .7, ochre)
    case(-6.7, -3.3, .06, 1, 1.2, 1, orange)
    lathe(-1.6, -2.7, [(.32, .06), (.32, .95), (0, .97)], rustred, 12, True, hard=True)
    for x in (-4.6, 0, 4.6):
        light(x, 0, R-.34, 0, 2)
    with fine():
        for x in (-2.4, 2.4):
            lathe(x, 4, [(.05, 3.3), (.14, 3.2), (.14, 2.9), (.05, 2.84)], amber, 8)
    point('door', .6, 4.4, .06)
    point('door.2', -1.4, -4.4, .06, 180)
    point('door.3', 6.2, -4.4, .06, 180)
    point('work.1', -3.2, 3.9, .06, 215)
    point('work.2', 1.2, -2.1, .06, 180)
    point('work.3', 4.9, 1.4, .06, 270)
    point('capture', .9, .5, .06)


@piece('Scout dish of Moraine, 8 x 8 m: a deck on steel legs over its power house, the dish looks down the valley to Haven Lock')
def scoutdish():
    Z = 2.7
    block(0, .6, -1.4, Z-.25, 5.4, 4.6, stone, bevel=.06)
    box(0, 2.94, 1.1, 1.2, .1, 2.1, blue)
    pane(1.8, 2.92, 1.4, .9, .6, 0, lit)
    slab(-4, -3.6, 4, 4, Z, grate, .25, steel, blue)
    for a in sides:
        for b in (-3.4, 3.8):
            block(a*3.8, b, -1.4, Z-.25, .2, .2, steel)
    hx, hy = stairs(-3.1, -3.6-Z/SL, 0, Z, 0, steel, 1.5, hand=ochre, step=grate)
    rail([(-2.2, -3.55), (3.95, -3.55), (3.95, 3.95), (-3.95, 3.95), (-3.95, -3.55)], Z, ochre)
    lathe(.6, .8, [(1.1, Z), (1.1, Z+.35), (.7, Z+.45), (.5, Z+2.3), (.75, Z+2.4), (.75, Z+2.7)], ivory, 14, False, hard=True)
    for k in sides:
        box(.6+k*.95, .7, Z+3.3, .22, .8, 1.7, blue, bevel=.05)
    # The dish: a bowl round its axis, south and up.
    ax = Vector((-.12, -1, .42)).normalized()
    u = Vector((1, 0, 0))
    u = (u-ax*u.dot(ax)).normalized()
    v = ax.cross(u)
    o = Vector((.6, .55, Z+4.1))
    n, m, R = 24, 4, 3.
    P = lambda i, j, d=0: o+ax*(.95*(j/m)**2+d)+(u*math.cos(math.tau*i/n)+v*math.sin(math.tau*i/n))*R*j/m
    for i in range(n):
        for j in range(m):
            q = [P(i, j), P(i+1, j), P(i+1, j+1), P(i, j+1)] if j else [P(i, 0), P(i, 1), P(i+1, 1)]
            face(q, white, ax)
            q = [P(i, j, -.08), P(i+1, j, -.08), P(i+1, j+1, -.08), P(i, j+1, -.08)] if j else [P(i, 0, -.08), P(i, 1, -.08), P(i+1, 1, -.08)]
            face(q, ivory, -ax)
    sk.tube([P(i, m, -.04) for i in range(n+1)], .07, blue, 6)
    f = o+ax*2.5
    for i in (2, 10, 18):
        bar(P(i, m), f, .04, steel, 5)
    sk.tube([f-ax*.25, f+ax*.25], .2, ochre, 10)
    with fine():
        for i in range(0, n, 3):
            bar(P(i, m, -.1), o-ax*.5, .035, steel, 4)
    sk.tube([o-ax*.7, o], .4, steel, 12)
    solid(o.x, o.y-.4, o.z+.1, 4.6, 1.2, 4.2, 0, -20)
    case(-2.9, 2.9, Z, 1.2, .9, .9, orange)
    genset(-2.7, .3, Z, 90, 2)
    point('roof', 2.6, -2.2, Z)
    point('post.1', -1, -2.4, Z, 180)


@piece('Marker pole of the ice trail, 2.6 m: orange, with a band that shines')
def markerpole():
    lathe(0, 0, [(.05, -.4), (.05, 1.7)], orange, 6, False)
    lathe(0, 0, [(.055, 1.7), (.055, 2.05)], white, 6, False)
    lathe(0, 0, [(.05, 2.05), (.05, 2.6), (0, 2.62)], orange, 6, False)
    solid(0, 0, 1.2, .12, .12, 2.6)


@piece('Way sign at Moraine')
def sign_moraine():
    cp._sign((('SAILBANK', 1), ('HAVEN LOCK', 1), ('RIME BAY', -1)))


if __name__ == '__main__':
    want = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    for name in want or PIECES:
        make, text = PIECES[name]
        make()
        fk.export(name, text)
    fk.done()
