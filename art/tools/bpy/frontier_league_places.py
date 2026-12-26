"""The Kiln League's kit for its ten places outside the capital: a landmark for each, and its works.
The words of the kit (walls, girders, belts, slashes) are frontier_league's.

Blender 4.5 -b --python art/tools/bpy/frontier_league_places.py -- [piece ...]     all of them without a name
"""
import contextlib
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import frontier_league as kit

globals().update({k: v for k, v in vars(kit).items() if not k.startswith('__')})
PIECES.clear()                                       # only what is made here

hull = P('Weathered hull', 'c9c4b6', tex='plate', metal=.45)
scorch = P('Scorched hull', '6b6259', tex='plate', metal=.5)
flint = P('Blue flint', '7f868c', tex='rock', bump=1.2)
sawn = P('Sawn flint', '9aa0a2', tex='concrete')
panel = P('Sun panel', '1d2c40', .25, .4)
slag = P('Cinder slag', '3f3c40', tex='rock', bump=1.6)
copper = P('Copper ore', '9a5236', tex='tarmac', span=3, bump=3.)
pitch = P('Pitched timber', '3a322e', tex='timber')
hothouse = P('Hothouse glass', 'cfe0d6', .2, .1, alpha=.35)
salt = P('Salt crust', 'ece6da', tex='tarmac', span=3, bump=2.)
# Dull colours: what is bright from the air is the salt.
brines = {k: P(f'Brine {k}', c, .3, 0.) for k, c in dict(green='5f8a7d', pale='88a596', olive='7d8a64', rust='8a5440', clay='a97b60', dry='bba58a').items()}
tankred = P('Header tank', 'cf5a22', tex='plate', metal=.3)
basalt = P('Basalt', '39343a', tex='rock', bump=1.8)
SL = math.tan(math.radians(fk.SLOPE))


# ---- words these places share ----------------------------------------------------------------------

def octagon(x, y, half, turn=0.):
    """Corners of an octagon whose flats are `half` from its middle, from the south-east flat's start round."""
    r = half/math.cos(math.pi/8)
    return [(x+r*math.cos(math.pi*(i-.5)/4), y+r*math.sin(math.pi*(i-.5)/4)) for i in range(8)]


def octa(x, y, half, z, h, out, inn, holes=None, t=.4, frame=None):
    """Eight walls. holes: {side: openings}, side 0 looks to +X, 2 to +Y, 4 to -X, 6 to -Y."""
    c = octagon(x, y, half-t/2)
    for i in range(8):
        fk.wall(c[i], c[(i+1) % 8], z, h, out, inn, (holes or {}).get(i, ()), t, frame)


def octafloor(x, y, half, z, color, t=.4, under=None, edge=None, holes=()):
    """Its floor: a rectangle that may have holes, and the two ends."""
    k = half*math.tan(math.pi/8)
    slab(x-half, y-k, x+half, y+k, z, color, t, under, edge, holes)
    for s in sides:
        prism([(x-half, y+s*k), (x+half, y+s*k), (x+k, y+s*half), (x-k, y+s*half)][::s], z-t, z, under or color, top=color)
        m = (half+k)/2
        for a, b in ((k, m), (m, half)):
            w = 2*(half-((a+b)/2-k))
            solid(x, y+s*(a+b)/2, z-t/2, w, b-a, t)


def octarail(x, y, half, z, color, h=1.1, t=.3, cap=None):
    c = octagon(x, y, half-t/2)
    for i in range(8):
        a, b = Vector((*c[i], 0)), Vector((*c[(i+1) % 8], 0))
        m, v = (a+b)/2, b-a
        turn = math.degrees(math.atan2(v.y, -v.x))
        box(m.x, m.y, z+h/2, v.length+.1, t, h, color, turn, hard=True)
        if cap:
            box(m.x, m.y, z+h+.05, v.length+.24, t+.16, .12, cap, turn)


def panels(x, y, z, n=3, w=1.6, d=2.6, tilt=18, turn=0):
    """Sun panels on a rack."""
    r = fk._turned(turn)
    for i in range(n):
        q = Vector((x, y, z))+r @ Vector(((i-(n-1)/2)*(w+.12), 0, .5))
        box(q.x, q.y, q.z, w, d, .08, panel, turn, tilt)
        with fine():
            box(q.x, q.y, q.z-.06, w+.08, d+.08, .06, cream, turn, tilt)
            box(q.x, q.y, q.z-.3, .1, .1, .6, dark, turn)
            for k in (-.25, .25):
                p = q+r @ Vector((0, k*d, .05+k*d*math.sin(math.radians(tilt))))
                box(p.x, p.y, p.z, w, .03, .02, cream, turn, tilt)


def flask(x, y, z, r, h, c=cream, bands=3, hard=True):
    """An upright tank with a domed head on short legs, a ladder and hoops."""
    lathe(x, y, [(r*.9, z+.5), (r, z+.75), (r, z+h-r*.5), (r*.8, z+h-r*.16), (r*.4, z+h), (0, z+h+.05)], c, 18, hard=False)
    if hard:
        fk.disc_solid(x, y, r, z, z+h, 8)
    for i in range(6):
        a = math.tau*(i+.5)/6
        with fine():
            box(x+r*.86*math.cos(a), y+r*.86*math.sin(a), z+.3, .3, .3, .9, dark)
    for i in range(bands):
        with fine():
            q = z+.9+(h-r*.6-1)*i/max(1, bands-1)
            lathe(x, y, [(r+.05, q), (r+.05, q+.18)], ochre if i == bands-1 else rust, 18, False)
    with fine():
        lathe(x, y, [(.3, z+h), (.3, z+h+.4)], dark, 10, False)
        for s in sides:
            beam((x+s*.24, y+r+.16, z), (x+s*.24, y+r+.16, z+h-r*.4), .05, .05, ochre)
        for i in range(int((h-r*.4)/.4)):
            box(x, y+r+.16, z+.3+i*.4, .5, .05, .05, ochre)


def lattice(x, y, z0, z1, w0, w1, n, c=iron, s=.24, c2=None):
    """A square tower that narrows: four legs, struts and one diagonal a side."""
    at = lambda i, a, b: Vector((x+a*(w0+(w1-w0)*i/n)/2, y+b*(w0+(w1-w0)*i/n)/2, z0+(z1-z0)*i/n))
    for i in range(n):
        col = c2 if c2 and i % 2 else c
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            beam(at(i, a, b), at(i+1, a, b), s, s, col)
        for k, ((a, b), (p, q)) in enumerate((((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1)))):
            with fine():
                beam(at(i+1, a, b), at(i+1, p, q), s*.6, s*.6, col)
                beam(at(i, a, b) if (i+k) % 2 else at(i, p, q), at(i+1, p, q) if (i+k) % 2 else at(i+1, a, b), s*.5, s*.5, col)


def dish(x, y, z, r, turn, tilt=20):
    d = fk._turned(turn, tilt) @ Vector((0, 1, 0))
    p = Vector((x, y, z))
    fk.sk.tube([p, p+d*.12], r, cream, 14)
    fk.sk.tube([p+d*.12, p+d*.16], r*.92, dark, 14)
    with fine():
        bar(p+d*.1, p+d*r*.8, .04, dark, 5)
        box(*(p-d*.3), .4, .5, .4, dark, turn, tilt)


def spool(x, y, z, r, w, turn=0, c=rust, hard=True):
    """A cable drum with cable on it."""
    d = fk._turned(turn) @ Vector((w/2, 0, 0))
    p = Vector((x, y, z+r))
    fk.sk.tube([p-d*.86, p+d*.86], r*.72, dark, 16)
    for s in sides:
        fk.sk.tube([p+d*s*.86, p+d*s], r, c, 18)
        fk.sk.tube([p+d*s, p+d*s*1.05], r*.2, dark, 10)
    with fine():
        for i in range(max(3, round(w*2.2))):
            q = p+d*(-.78+1.56*i/(max(3, round(w*2.2))-1))
            fk.sk.tube([q-d*.02, q+d*.02], r*.76, ochre if i % 4 == 0 else ink, 16)
    if hard:
        solid(x, y, z+r, w, 2*r*.9, 2*r, turn)


# ---- Hearth ----------------------------------------------------------------------------------------

@piece('Keep: a guard wing with a terrace over it and an eight-sided tower, a long red cloth down its front')
def keep():
    g, f = 4.2, 8.4
    footing(-15, -7.5, 3, 7.5, conc, slabs)
    tx, half = 8.8, 7.4
    k = half*math.tan(math.pi/8)
    prism([(p[0], p[1]) for p in octagon(tx, 0, half+.1)], -1.5, fk.FLOOR, conc, top=slabs)
    for a, b, w in ((0, k, 2*half), (k, (half+k)/2, half+k+1.6), ((half+k)/2, half, half+k-1.8)):
        for s in sides:
            solid(tx, s*(a+b)/2, -.71, w, b-a, 1.58)
    # The wing: a guard room, an armoury behind it.
    wall((2, 7.3), (-15, 7.3), 0, g, conc, pale, [door(5.2), window(-.4, 3, 1.1), window(-5.6, 2.2, 1.1)])
    wall((-15, -7.3), (2, -7.3), 0, g, conc, pale, [door(3.4), window(-4, 3, .9, 1.7)])
    wall((-14.8, 7.5), (-14.8, -7.5), 0, g, conc, pale, [window(3, 2.4, 1.1)])
    wall((-14.6, -1.2), (-6.4, -1.2), 0, g-.3, pale, pale, [door(1.5)], .3)
    wall((-6.4, -1.2), (-6.4, -7.1), 0, g-.3, pale, pale, [door(-.6)], .3)
    slab(-15.4, -7.9, 2.4, 7.9, g, slabs, .4, pale, iron)
    # Its upper floor, set back behind the terrace.
    wall((2, 1.8), (-15, 1.8), g, 3.8, cream, pale, [door(-5), door(3), window(-1, 3.4, 1.4, pane=lit, bars=3), window(6.2, 2.4, 1.3)])
    wall((-15, -7.3), (2, -7.3), g, 3.8, cream, pale, [window(-5, 3, 1), window(2.4, 3, 1, pane=lit, bars=2)])
    wall((-14.8, 2), (-14.8, -7.5), g, 3.8, cream, pale, [window(0, 3, 1.3)])
    slab(-15.4, -7.9, 2.4, 2.4, f, roof, .4, pale, iron)
    for x0, x1 in ((-15.4, 1.8),):                               # the armour leans in at its foot
        for z, h, y, d in ((.9, 2.2, 7.62, -14), ):
            for x in (-14.2, -7.4, 1.):
                box(x, y, z, 1.5, .5, h, cream, tilt=d)
    for x in (-15.05, ):
        for y in (-6.6, 0, 6.6):
            box(x-.12, y, 1.2, .5, 1.5, 2.8, cream, roll=10)
    parapet(-15.4, 2.4, 2.4, 7.9, g, cream, cap=iron, gaps=[('n', -5.7, -2.3), ('s', -15.4, 2.4), ('e', 2.4, 7.9)])
    run = (g-.02)/SL
    stairs(-4, 7.9+run, 0, g, 180, conc, 3.2, ochre, step=slabs, shut=True)
    for x in (-15.1, 2.):
        for y in (2.6, ):
            beam((x, y, g), (x, y+3.4, g+3.4), .24, .24, iron)
    box(-6.4, 4.2, g+3.62, 17.6, 4.2, .16, sail3, tilt=-4)       # an awning over the terrace
    for x in (-14.4, -9, -3.4, 1.4):
        with fine():
            beam((x, 6.1, g), (x, 6.1, g+3.5), .1, .1, dark)
    # The tower.
    octa(tx, 0, half, 0, g, conc, pale, {2: [door(1.6)], 6: [door(-1.6)], 4: [door(1.6)], 1: [window(0, 2.2, .8, 1.5)], 7: [window(0, 2.2, .8, 1.5)], 0: [window(0, 2.4, .8, 1.5)]})
    octafloor(tx, 0, half, g, wood, .4, pale, holes=[(tx+3.4, -2.4, tx+5.1, 2.9)])
    octa(tx, 0, half, g, f-g, cream, pale, {4: [door(-2.1)], 1: [window(0, 3, 1.1)], 3: [window(0, 3, 1.1)], 0: [window(0, 3, 1.1)], 5: [window(0, 2.4, 1.1, pane=lit, bars=2)], 7: [window(0, 2.4, 1.1, pane=lit, bars=2)]})
    octafloor(tx, 0, half, f, tread, .4, pale, holes=[(tx+3.4, -2.4, tx+5.1, 2.9)])
    octa(tx, 0, half-.15, f, 3.8, cream, pale, {i: [window(0, 4, 1.2, .95)] for i in (0, 1, 2, 3, 4)})
    octafloor(tx, 0, half+.1, f+4.1, roof, .5, pale)
    octarail(tx, 0, half+.1, f+4.1, cream, .9, cap=iron)
    c = octagon(tx, 0, half+.12)
    for i in range(8):                                           # sloped plates at the corners, a dark string course
        p = Vector((*c[i], 0))
        q = (p-Vector((tx, 0, 0))).normalized()
        a = math.degrees(math.atan2(q.x, q.y))
        beam((*(p+q*.55)[:2], -.3), (*(p-q*.05)[:2], g-.1), 1.1, .5, cream, a)
        beam((*(p+q*.1)[:2], g), (*(p-q*.45)[:2], f+4), .5, .3, rust, a)
        solid(p.x+q.x*.3, p.y+q.y*.3, 1.6, 1.1, .6, 3.2, a)
        d = Vector((*c[(i+1) % 8], 0))
        m, v = (p+d)/2, d-p
        box(m.x, m.y, f-.18, v.length+.1, .26, .34, iron, math.degrees(math.atan2(v.y, -v.x)))
        if i in (0, 1, 3, 4):
            with fine():
                box(m.x-(m.x-tx)*.05, m.y*.95, f+2.5, v.length*.8, .5, .12, iron, math.degrees(math.atan2(v.y, -v.x)))
    stairs(tx+4.25, 3.6, fk.FLOOR, g, 180, dark, 1.6, ochre, step=tread)
    stairs(tx+4.25, 3.6, g, f, 180, dark, 1.6, ochre, step=tread)
    for z in (g, f):
        rail([(tx+3.35, 3.5), (tx+3.35, -2.5)], z, ochre)
    lathe(tx, 0, [(3.4, f+4.1), (3.2, f+5.6), (2.2, f+6.3), (0, f+6.4)], cream, 8, False, hard=False)
    solid(tx, 0, f+5, 5.6, 5.6, 2)
    for i in range(6):
        a = math.tau*i/6
        with fine():
            box(tx+3.25*math.cos(a), 3.25*math.sin(a), f+4.9, 1.6, .1, .5, lit, 90-math.degrees(a))
    panels(tx-3.8, 3.8, f+4.1, 2, 1.4, 2, 20)
    mast(tx+4.4, -3.6, f+4.1, 7)
    mast(tx+3.4, -4.6, f+4.1, 5)
    # What stands on the wing: exhausts, panels, coolers.
    for i in range(4):
        fk.sk.tube([(-12.6+i*.9, -3, f), (-12.6+i*.9, -3, f+1.9)], .34, dark, 10)
        with fine():
            fk.sk.tube([(-12.6+i*.9, -3, f+1.5), (-12.6+i*.9, -3, f+1.65)], .4, ochre, 10)
    solid(-11.2, -3, f+.95, 3.6, .9, 1.9)
    panels(-6, -1.4, f, 3)
    unit(-2, -4.6, f, 2.4, 1.8, 1.3)
    unit(.6, -.4, f, 1.6, 1.4, 1.1, 90)
    parapet(-15.4, -7.9, 2.4, 2.4, f, cream, .6, cap=None)
    # Indoors.
    bench_(-12.6, 5.4, .08, 3, 0, 31)
    shelf(-14, 1.6, .08, 3.4, 90, 2.4, seed=32)
    for i in range(4):
        shelf(-13.4+i*2.1, -6.4, .08, 1.9, 0, 2.2, seed=40+i)
    box(-1.4, 3, .5, 2.6, 1.2, .1, wood)
    solid(-1.4, 3, .45, 2.6, 1.2, .9)
    for s in sides:
        box(-1.4+s, 3, .24, .16, 1, .5, dark)
    crate(1, -4.8, .08, 1.3)
    crate(-.4, -5.4, .08, 1.1, iron, 9)
    block(tx-1, -2.4, .08, 1, 3.4, 1.1, dark)                    # the watch desk by the place one takes
    with fine():
        for i in range(3):
            box(tx-2.1+i*1.1, -2.3, 1.35, .8, .1, .55, lit, tilt=-14)
    bench_(tx-3, -4.4, g, 3, 180, 33)
    shelf(tx-5.6, 2.2, g, 2.6, 90, 2.2, seed=34)
    bench_(-9.6, -6, g, 4, 180, 35)
    for i in range(3):                                           # bunks
        block(-13.6, .4-i*2.6, g, g+.55, 2, 1., sail2)
        block(-13.6, .4-i*2.6, g+1.5, g+1.65, 2, 1., wood, hard=False)
    crate(tx+1.6, 4.6, f, 1)
    glow(g-.4, (-10, 3), (-2, 3), (-10.6, -4.2), (tx-1, 0), drop=.4)
    glow(f-.4, (-10, -3), (-2, -3), (tx-1, 0), drop=.4)
    glow(f+3.6, (tx, 0), drop=.4)
    for x in (-9.4, 1.):
        lantern(x, 7.5, 3.2)
    lantern(tx-3.2, half, 3.3)
    lantern(tx+2.8, -half, 3.3, 180)
    lantern(-5, -7.5, 3.2, 180)
    letters('HEARTH', -11.6, 2.03, g+3.1, .8, 0, rust)
    point('door', -11.7, 8.3)
    point('door', tx-1.6, half+.9)
    point('door', tx-1.6, -half-.9, turn=180)
    point('door', -3.1, -8.3, turn=180)
    point('capture', tx-1, .6)
    point('post.0', -9, 6.6, g)
    point('post.1', tx, 5, f)
    point('post.2', -1, 6.6, g)
    point('work.0', -12.6, 4.2, 0, 0)
    point('work.1', tx-3, -3.2, g, 180)
    point('stock.0', -9.8, -4.8)
    point('stock.1', -.6, -3.6)
    point('spawn', -10.4, 3.4)


@piece('Recovery truss: a gate of leaning red girders over a road, a walk through its top and a stair inside')
def trussgate():
    z = 6.5
    for s in sides:
        for y in sides:
            beam((s*9, y*3.4, -.8), (s*8.4, y*1.7, z+3), .7, .7, iron)
            solid(s*8.85, y*2.9, 1.6, .8, 1.2, 3.4)
            solid(s*8.6, y*2.1, 5, .7, .8, 3.4)
            block(s*9, y*3.4, -1, .7, 1.7, 1.5, conc)
        for a, b in ((.6, 3.4), (3.4, 6)):
            k = lambda q: 3.4-1.7*(q+.8)/(z+3.8)
            for y in sides:
                beam((s*8.85, y*k(a), a), (s*8.6, -y*k(b), b), .28, .28, iron)
            beam((s*8.6, k(b), b), (s*8.6, -k(b), b), .3, .34, iron)
        block(s*11, 0, -1, 3.4, 3, 1.4, conc)                    # it holds the wall's end
        box(s*11, 0, 3.5, 3.1, 1.6, .2, ochre)
        lantern(s*8.2, 2.4, 5.6, 0, .7)
        lantern(s*8.2, -2.4, 5.6, 180, .7)
    slab(-8.4, -1.5, 8.4, 1.5, z, tread, .24, dark, iron)
    for y in sides:
        girder((-8.6, y*1.75, z+3), (8.6, y*1.75, z+3), 3.1, 9, .42)
        solid(0, y*1.75, z+.55, 16.8, .3, 1.1)
        box(0, y*1.62, z+.5, 16.4, .05, 1., rust)
    for x in (-6, -2, 2, 6):
        with fine():
            beam((x, -1.75, z+3), (x, 1.75, z+3), .26, .26, iron)
    with mark('sign'):
        for t in (0, 180):
            y = 2. if t == 0 else -2.
            box(0, y, z+1.5, 5.4, .1, 1.9, rust)
    run = z/SL
    slab(8.2, -1.5, 11.4, 1.5, z, tread, .24, dark, iron)        # the landing over the wall's end, the stair along it
    for y in sides:
        beam((11.2, y*1.35, 3.4), (11.2, y*1.35, z-.2), .22, .22, iron, hard=True)
    stairs(10.4, -1.5-run, 0, z, 0, dark, 1.6, ochre, step=tread)
    rail([(8.6, 1.45), (11.35, 1.45), (11.35, -1.45)], z, ochre)
    beam((11.2, -1.5-run*.5, -.4), (11.2, -1.5-run*.5, z*.45), .18, .18, iron)
    for s in sides:                                              # the leaves of the gate, slid back
        box(s*7.5, 0, 2.1, 1.1, .22, 3.8, red)
        solid(s*7.7, 0, 2.1, 1., .4, 3.8)
        with fine():
            for i in range(3):
                box(s*(7.15+i*.35), .13, 2.1, .08, .06, 3.7, dark)
    for x in (-5, 0, 5):
        box(x, 0, z-.3, 1.4, .4, .14, lamp)
    for s in sides:
        box(s*8.4, 0, z+3.5, .4, .4, .6, ember)
    point('post.0', -4, .6, z)
    point('post.1', 4, .6, z)
    point('roof', 0, 0, z)
    point('door', 10.4, -2.4-run, turn=180)


def _rampart(x0=-4., x1=4.):
    m, w = (x0+x1)/2, x1-x0
    shape([(x, y, z) for x in (x0, x1) for y, z in ((.85, -1.), (.85, .5), (.38, 1.2), (.24, 3.1), (-.24, 3.1), (-.45, .3), (-.45, -1.))],
          [tuple(range(7)), tuple(range(13, 6, -1))]+[(i, (i+1) % 7, 7+(i+1) % 7, 7+i) for i in range(7)], cream)
    solid(m, 0, 1.05, w, .8, 4.1)
    solid(m, .5, -.2, w, .7, 1.5)
    box(m, 0, 3.17, w, .62, .16, conc)
    for x in (x0+.35, m, x1-.35):
        with (fine() if x == m else contextlib.nullcontext()):
            beam((x, 1., -.4), (x, .36, 2.6), .42, .3, pale)
    with fine():
        for x in (m-2, m+2):
            box(x, .56, .84, .1, .5, .9, rust, tilt=0)
            box(x, .3, 2.4, 1.4, .05, .5, rust, tilt=5)
        box(m, .9, .1, w, .06, .5, iron)


@piece('Blast wall, eight metres: precast armour, full cover')
def rampart():
    _rampart()


@piece('Blast wall, eight metres, with a firing step and the way up to it')
def rampartwalk():
    _rampart()
    slab(-4, -2.1, 1., -.4, 1.75, tread, .16, dark, iron)
    for x in (-3.8, -1.4, .8):
        beam((x, -1.95, -.4), (x, -1.95, 1.6), .16, .16, iron, hard=True)
    stairs(1.+1.75/SL, -1.25, 0, 1.75, -90, dark, 1.5, ochre, 'l', step=tread)
    rail([(-3.95, -.5), (-3.95, -2.05), (1., -2.05)], 1.75, ochre)
    crate(-3, -1.2, 0, .9, iron, 5)
    point('post.0', -1.6, -1.1, 1.75)


@piece('Corner of the blast wall, with a lamp')
def rampartend():
    tier(0, 0, -1, 3.7, 2.8, 2.8, 2., 2., cream)
    box(0, 0, 3.78, 2.3, 2.3, .2, iron)
    for a in range(4):
        with fine():
            n = fk._turned(a*90) @ Vector((0, 1, 0))
            box(n.x*1.22, n.y*1.22, 1.2, 1.2, .1, .7, rust, a*90, -5)
    beam((0, 0, 3.8), (0, 0, 5.8), .18, .18, iron)
    for s in sides:
        box(s*.5, 0, 5.8, .7, .4, .24, dark)
        box(s*.5, 0, 5.66, .6, .32, .06, lamp)


@piece('Salvage: the hull of a broken transport, open at both ends; one walks through it')
def hulk():
    rng = random.Random(77)
    n, m, L, R = 18, 13, 24., 3.
    prof = lambda t: (R*(1 if t < .68 else math.cos((t-.68)/.32*1.25)**.8), .25*math.sin(t*2)+(0 if t < .68 else -(t-.68)*2.2))
    def at(i, j, k=1.):
        t = i/m
        r, dz = prof(t)
        a = math.tau*j/n-math.pi/2
        flat = .82 if math.sin(a) < 0 else 1.
        return Vector((-L/2+L*t, r*k*1.08*math.cos(a)+.6*t, 2.55+dz+r*k*flat*math.sin(a)))
    gone = {(i, j) for i in range(m) for j in range(n) if rng.random() < (.42 if 4 < j < 14 and i > 8 else .13)}
    gone |= {(i, j) for i in (4, 5) for j in range(1, 6)}        # the breach in its side
    gone |= {(i, j) for i in (6, 7) for j in range(7, 11)}
    for i in range(m):
        for j in range(n):
            if (i, j) in gone:
                continue
            q = [at(i, j), at(i+1, j), at(i+1, j+1), at(i, j+1)]
            mid = sum(q, Vector())/4
            out = mid-Vector((mid.x, .6*(i+.5)/m, 2.55))
            c = scorch if i < 2 or rng.random() < .16 else hull
            face(q, c, out)
            face([p-out.normalized()*.09 for p in q], dark, -out)
    for i in range(m+1):                                         # the ribs, bare where the skin is off
        with (fine() if i % 3 else contextlib.nullcontext()):
            pts = [at(i, j, .97) for j in range(n)]
            for a, b in zip(pts, pts[1:]+pts[:1]):
                beam(a, b, .13, .2, scorch if i % 4 else rust)
    with fine():
        for j in (2, 7, 9, 11, 16):
            for i in range(m):
                beam(at(i, j, .96), at(i+1, j, .96), .12, .12, scorch)
    box(-1, .3, .55, 20, 3.2, .16, tread)                        # the deck inside, and what one climbs to it
    solid(-1, .3, .3, 20, 3.4, .6)
    for x, t in ((-11.8, 90), (9.7, -90)):
        fk.ramp(x, .3, 0, .6, t, 2.4, 1.6, dark, deep=.4)
    fk.ramp(-3.2, 4.4, 0, .6, 180, 2.4, 2.5, rust, deep=.4)
    for s in sides:                                              # its sides: walls one hides behind
        for x0, x1 in (((-12, -4.8), (-1.2, 5)) if s > 0 else ((-12, 5),)):
            solid((x0+x1)/2, s*2.85+.25, 1.9, x1-x0, .5, 3.2)
            solid((x0+x1)/2, s*2.1+.25, 4.4, x1-x0, .5, 1.6, tilt=-s*45)
    solid(-3.5, .3, 5.4, 17, 2.2, .3)
    solid(8.2, 2.3, 1.6, 4.4, .5, 2.6, 14)
    solid(8.2, -1.6, 1.6, 4.4, .5, 2.6, -14)
    # A wing lies on the ground, the tail fin still stands.
    pts = [(-6, -3, .5), (2.4, -3, .5), (-3.4, -8.6, .2), (-7.8, -8.6, .2)]
    shape([(x, y, z+t) for t in (0, .55) for x, y, z in pts], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], hull)
    solid(-3.6, -5.6, .6, 6.4, 5.4, .8)
    with fine():
        for x in (-4.4, -1.8):
            box(x, -5.4, .95, .12, 5, .05, dark, 14)
        box(-6.6, -6, 1.02, 1.2, 3, .04, red, 16)
    pts = [(-12, .3, 5), (-7.4, .3, 5.4), (-10.6, .3, 9.2), (-12.6, .3, 9.2)]
    shape([(x, y+t, z) for t in (-.22, .22) for x, y, z in pts], [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], hull)
    box(-11.2, .3, 8.5, 1.8, .5, .5, red)
    for i, (x, y, w, d, t) in enumerate(((4, 5.2, 2.2, 1.3, 20), (7.6, 4.6, 1.4, 1, 70), (-9.6, 4.4, 1.8, 1.2, 120), (10.8, -2.8, 1.6, 1.1, 35))):
        box(x, y, .35, w, d, .12, hull if i % 2 else scorch, t, 14, 8)
    fk.sk.tube([(5, 4.4, .8), (7, 5.6, .8)], .7, scorch, 12)
    solid(6, 5, .7, 2.2, 1.5, 1.4, 59)
    litter(-11, 11, 3.4, 6.4, 0, 44, 22, (dark, rust, hull), (.12, .4))
    crate(3, -.3, .64, .9, iron, 12)
    crate(-10, -.9, .64, 1, wood, 6)
    bench_(-7, -.6, .64, 2.4, 180, 71)
    box(-2, .3, 5., 1.2, .4, .14, lamp)
    point('work.0', -7, .5, .6, 180)
    point('door', -14, .3, turn=270)
    point('door', -3.2, 5.4)


@piece('Crawler crane: tracks, a yellow house and a lattice boom with an engine on its hook')
def crawler():
    for s in sides:
        shape([(s*2.2+q*.45, y, z) for q in sides for y, z in ((-3.1, .55), (-2.6, .05), (2.6, .05), (3.1, .55), (2.7, 1.15), (-2.7, 1.15))],
              [(5, 4, 3, 2, 1, 0), (6, 7, 8, 9, 10, 11)]+[(i, (i+1) % 6, 6+(i+1) % 6, 6+i) for i in range(6)], ink)
        with fine():
            for i in range(5):
                fk.sk.tube([(s*2.2+s*.44, -2.2+i*1.1, .55), (s*2.2+s*.5, -2.2+i*1.1, .55)], .36, dark, 12)
            for i in range(13):
                box(s*2.2, -2.8+i*.47, 1.17, .96, .3, .08, dark)
        solid(s*2.2, 0, .6, .95, 6, 1.2)
    box(0, 0, .8, 3.6, 2.4, .5, dark)
    lathe(0, 0, [(1.2, 1.), (1.2, 1.4)], dark, 16, False)
    box(0, -.9, 2.5, 3.6, 5, 2.1, ochre, bevel=.12)
    solid(0, -.8, 1.9, 3.8, 5.2, 3.6)
    box(0, -3.5, 2.2, 3.9, .9, 1.7, rust, bevel=.1)
    slashes(0, -3.96, 2.3, .5, 180)
    box(-1.3, 1.9, 2.7, 1.2, 1.7, 2.2, ochre, bevel=.08)
    box(-1.3, 2.3, 3.05, 1.24, 1, 1.1, glass)
    box(-1.3, 2.78, 3., 1., .06, 1.2, glass)
    with fine():
        for i in range(5):
            box(1.82, -2.4+i*.6, 2.6, .06, .4, 1.3, dark)
        rail([(1.7, 1.4), (1.7, -3.2), (-1.7, -3.2), (-1.7, .8)], 3.55, dark, .8, hard=False)
        fk.sk.tube([(.9, -1.6, 3.5), (.9, -1.6, 4.4)], .14, dark, 8)
    a, b = Vector((.5, 1.4, 2.3)), Vector((.5, 11.4, 13.2))
    v = (b-a).normalized()
    up = Vector((0, -v.z, v.y))
    n = 11
    w = lambda t: .75*min(1, .35+t*4)*min(1, .3+(1-t)*4)
    p = [[a+(b-a)*i/n+Vector((q*w(i/n), 0, 0))+up*r*w(i/n) for q, r in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for i in range(n+1)]
    for i in range(n):
        for j in range(4):
            beam(p[i][j], p[i+1][j], .15, .15, ochre)
            with fine():
                beam(p[i][j], p[i+1][(j+1) % 4], .08, .08, ochre)
    fk.sk.tube([b-Vector((.3, 0, 0)), b+Vector((.3, 0, 0))], .42, dark, 12)
    c = Vector((.5, -2.2, 6.4))                                  # the mast that holds the boom
    for s in sides:
        beam((.5+s*.9, -2.8, 3.4), c, .14, .14, ochre)
        beam((.5+s*.9, -.4, 3.4), c, .12, .12, ochre)
    bar(c, b, .05, ink, 5)
    bar(c+Vector((.2, 0, 0)), b+Vector((.2, 0, 0)), .05, ink, 5)
    h = Vector((.5, 11.7, 0))
    for q in (-.16, .16):
        bar(h+Vector((q, 0, 13)), h+Vector((q, 0, 6.8)), .035, ink, 4)
    box(h.x, h.y, 6.5, .5, .6, .8, ochre)
    box(h.x, h.y, 6., .16, .3, .5, dark)
    for q in sides:
        with fine():
            bar(h+Vector((0, 0, 5.8)), h+Vector((q*1.1, 0, 4.7)), .035, ink, 4)
    engine(h.x, h.y, 3.6, 90, hard=True)
    point('work.0', -3.6, 2, 0, 0)


def engine(x, y, z, turn=0, s=1., hard=True):
    """A ship's engine: a ribbed barrel, a bell, pipes. Its axle lies along Y at turn 0."""
    d = fk._turned(turn) @ Vector((0, 1, 0))
    p = Vector((x, y, z+.95*s))
    for a, b, r, c in ((-1.3, -.9, .7, dark), (-.9, .3, .95, scorch), (.3, .7, .8, hull), (.7, 1., .55, dark)):
        fk.sk.tube([p+d*a*s, p+d*b*s], r*s, c, 16)
    fk.sk.tube([p+d*1.*s, p+d*1.5*s], .78*s, dark, 16)
    fk.sk.tube([p+d*1.5*s, p+d*1.52*s], .66*s, ink, 16)
    fk.sk.tube([p-d*1.3*s, p-d*1.34*s], .55*s, ink, 14)
    with fine():
        for k in (-.7, -.3, .1, .5):
            fk.sk.tube([p+d*(k-.05)*s, p+d*(k+.05)*s], 1.02*s, rust if k < 0 else ochre, 16)
        u = fk._turned(turn) @ Vector((1, 0, 0))
        for q in sides:
            pipe([p+u*q*.95*s-d*.8*s, p+u*q*1.1*s, p+u*q*.8*s+d*.9*s], .09*s, ochre if q > 0 else dark, 6)
    if hard:
        solid(p.x, p.y, p.z, 1.8*s, 2.9*s, 1.8*s, turn)


@piece('Engine on a cradle under work lamps, its tools beside it')
def enginestand():
    for y in (-.8, .8):
        for s in sides:
            beam((s*1., y, 0), (s*.6, y, .8), .14, .14, ochre)
        box(0, y, .16, 2.4, .2, .16, ochre)
        box(0, y, .74, 1.4, .24, .14, dark)
    box(0, 0, .12, .16, 2.6, .16, ochre)
    engine(0, 0, .55, 0)
    solid(0, 0, .4, 2.2, 2.2, .8)
    for x, y, t in ((-2.3, 1.7, -50), (2.4, -1.5, 130)):          # lamps on tripods
        for i in range(3):
            a = math.tau*i/3
            with fine():
                bar((x+.45*math.cos(a), y+.45*math.sin(a), 0), (x, y, 1.2), .03, dark, 5)
        bar((x, y, 1.1), (x, y, 2.), .03, dark, 5)
        n = fk._turned(t) @ Vector((0, 1, 0))
        box(x, y, 2.1, .7, .16, .4, dark, t, -12)
        box(x-n.x*-.1, y-n.y*-.1, 2.1, .6, .06, .32, lamp, t, -12)
    box(2.1, .8, .45, .7, 1., .8, red)                            # a tool chest
    solid(2.1, .8, .45, .7, 1, .9)
    with fine():
        for i in range(4):
            box(1.74, .8, .2+i*.19, .03, .9, .14, dark)
        for i in range(5):
            box(-1.9+i*.24, -1.8, .04, .08, .5, .05, (iron, dark, ochre)[i % 3], i*17)
        pipe([(2.4, .4, .1), (2.9, -.6, .05), (1.8, -1.9, .05), (.6, -1.2, .1)], .05, ink, 5)
    crate(-1.9, -.9, 0, .8, iron, 14)
    point('work.0', -1.5, .3, 0, 90)
    point('work.1', .2, 2.2, 0, 180)


@piece('Signal mast: a red and white lattice of thirty metres on a bunker, dishes on it')
def commast():
    block(0, 0, -1, 2.8, 6, 5.4, conc)
    tier(0, 0, 2.8, 3.3, 6.4, 5.8, 5.6, 5, cream, hard=False)
    for s in sides:
        beam((s*3., 2.9, -.3), (s*2.6, 2.6, 2.8), .7, .4, cream)
        beam((s*3., -2.9, -.3), (s*2.6, -2.6, 2.8), .7, .4, cream)
    box(0, 2.73, 1.2, 1.3, .1, 2.2, rust)
    lights((3, 2.7), (-3, 2.7), 1.9, .5, 2, .9)
    lattice(0, 0, 3.2, 26, 3., .8, 11, iron, .2, cream)
    solid(0, 0, 4.6, 2.6, 2.6, 2.8)
    beam((0, 0, 26), (0, 0, 31), .16, .16, dark)
    box(0, 0, 31, .3, .3, .5, ember)
    for z, w in ((13, 3.), (20, 2.2)):
        box(0, 0, z, w, w, .1, tread)
        with fine():
            rail([(-w/2, -w/2), (w/2, -w/2), (w/2, w/2), (-w/2, w/2), (-w/2, -w/2)], z, ochre, 1, hard=False)
    dish(1.4, .6, 14.4, 1.2, 60)
    dish(-1., .9, 18., .9, -30, 10)
    dish(.4, 1., 21.6, 1., 10, 5)
    for x, y, z in ((-.9, 0, 23), (.7, -.5, 24.4)):
        box(x, y, z, .35, .35, 1.9, cream)
    for a in range(3):
        t = math.tau*a/3+.5
        with fine():
            bar((.5*math.cos(t), .5*math.sin(t), 20), (3*math.cos(t), 2.6*math.sin(t), 3.2), .03, ink, 4)
    unit(-1.9, -1.6, 3.3, 1.4, 1.2, .9)
    lantern(-1.6, 2.7, 2.5)
    pipe([(3, -1, .8), (4, -1, .8), (4, -1, -.2)], .14, ochre, 7)
    point('work.0', 0, 3.8, 0, 180)


@piece('Fuel stand: three upright tanks on a plinth, a catwalk between their heads, a pump and its hose for trucks')
def fuelstand():
    block(0, -.6, -1, .35, 11.6, 6.4, conc)
    box(0, -.6, .37, 11.8, 6.6, .08, ochre)
    for i, x in enumerate((-3.7, 0, 3.7)):
        flask(x, -1.2, .35, 1.6, 5.4, (cream, cream, rust)[i])
        pipe([(x, .9, .9), (x, 1.7, .9)], .12, ochre, 7)
    pipe([(-4.6, 1.7, .9), (4.8, 1.7, .9)], .17, ochre, 8)
    slab(-5.4, -3.6, 5.4, -2.9, 5.2, tread, .12, dark)
    with fine():
        rail([(-5.4, -3.55), (5.4, -3.55)], 5.2, ochre, hard=False)
        for x in (-5.2, 5.2):
            beam((x, -3.3, .3), (x, -3.3, 5.1), .12, .12, dark)
    for x in (-5.7, 5.7):
        for y in (-3.6, 2.4):
            block(x, y, -.2, .95, .3, .3, ochre)
    for x in (-1.6, 1.6):                                        # the pumps
        block(x, 3.4, 0, 1.5, .8, .6, red)
        box(x, 3.72, 1.15, .56, .04, .4, lit)
        with fine():
            pipe([(x+.42, 3.4, 1.3), (x+.8, 3.5, .8), (x+.7, 3.6, .15), (x+.2, 4., .08)], .05, ink, 6)
    box(0, 3.4, 3.1, 5.6, 2.8, .16, roof, tilt=4)
    solid(0, 3.4, 3.1, 5.6, 2.8, .16)
    for x in (-2.5, 2.5):
        beam((x, 3.4, 0), (x, 3.4, 3), .16, .16, iron, hard=True)
    box(0, 3.4, 2.98, 1.4, .3, .1, lamp)
    letters('FUEL', 0, 4.82, 3.12, .34, 0, rust)
    point('work.0', 0, 4.3, 0, 180)


@piece('Yard lamp with twin arms, without a pennant')
def yardlamp():
    block(0, 0, -.6, .8, .8, .8, conc)
    beam((0, 0, .8), (0, 0, 6.2), .2, .2, dark, hard=True)
    beam((-1.5, 0, 6.), (1.5, 0, 6.2), .14, .14, dark)
    for s in sides:
        with fine():
            beam((0, 0, 5.2), (s*1., 0, 6.05), .08, .08, dark)
        box(s*1.4, 0, 5.72, .46, .46, .5, dark)
        box(s*1.4, 0, 5.6, .36, .5, .42, lamp)
    with fine():
        box(0, .16, 1.7, .3, .1, .44, ochre)


# ---- Auger -----------------------------------------------------------------------------------------

@piece('Slant hoist: a red frame that leans over its winding hall, skips on the long slope, a head house at the top')
def slanthoist():
    ax, az, foot, left = -6., 20.5, 25., -21.
    k = az/(foot-ax)                                            # how steep the long side is
    up = lambda x: (foot-x)*k
    h = 7.
    footing(-16, -9, 10, 9, conc, slabs)
    wall((10, 8.8), (-16, 8.8), 0, h, cream, pale, [bay(-8.4, shutter=rust), door(-1.6), window(4.4, 3, 1.4, pane=lit, bars=2), door(9.6)])
    wall((-16, -8.8), (10, -8.8), 0, h, cream, pale, [door(8), window(0, 4, 1.3), window(-8, 3, 1.3, pane=lit, bars=2)])
    wall((9.8, -9), (9.8, 9), 0, h, cream, pale, [door(-5.4), raised(window(3, 4, 1.4), 3.2)])
    wall((-15.8, 9), (-15.8, -9), 0, h, cream, pale, [raised(window(-4, 4, 1.4), 3.6), window(4, 3, 1.3)])
    ribs((10, 9), (-16, 9), .9, h, 2.6, cream, skip=[(1.6, 9), (9.6, 12), (15.4, 24)])
    skirt(-16, -9, 10, 9, .9, gaps=[('n', 2, 8.6), ('n', -2.8, -.2), ('n', -14, -11.2), ('e', -6.8, -4), ('s', 3.6, 6.4)])
    slab(-16.3, -9.3, 10.3, 9.3, h+.3, slabs, .4, pale, iron, holes=[(-9.2, -2.6, -2.8, 2.6), (-9.4, -8.3, -4.6, -6.5)])
    parapet(-16.3, -9.3, 10.3, 9.3, h+.3, cream, cap=iron, gaps=[('e', 2., 6.)])
    # The drum that winds the rope: it stands through the roof.
    for s in sides:
        tier(-6, s*2.9, 0, 5.4, 4.6, .8, 1.6, .7, iron)
        solid(-6, s*2.9, 2.5, 3.4, .8, 5)
    p, d = Vector((-6, 0, 5.2)), Vector((0, 1, 0))
    with fk.moving('turn', 'y', *p, 24, work=True):              # it winds while there is something to haul
        fk.sk.tube([p-d*2, p+d*2], 2.2, dark, 24)
        for s in sides:
            fk.sk.tube([p+d*s*2, p+d*s*2.3], 2.75, ochre, 28)
            fk.sk.tube([p+d*s*2.3, p+d*s*2.9], .5, dark, 12)
            for a in (0, 60, 120):
                box(p.x, s*2.33, p.z, .34, .1, 4.9, dark, roll=a)
        with fine():
            for i in range(17):
                fk.sk.tube([p+d*(-1.86+i*.23), p+d*(-1.76+i*.23)], 2.3, ink if i % 3 else rust, 24)
    solid(-6, 0, 5.2, 4.4, 4, 4.6)
    rail([(-9.4, -2.8), (-9.4, 2.8), (-2.6, 2.8), (-2.6, -2.8), (-9.4, -2.8)], h+.3, ochre)
    stairs(-9.4+(h+.22)/SL, -7.4, .08, h+.22, -90, dark, 1.6, ochre, step=tread)          # down from the roof
    rail([(-9.4, -6.4), (-4.5, -6.4), (-4.5, -8.4)], h+.3, ochre)
    block(-11.4, 0, 0, 1.9, 2.4, 3, leafy)                       # its engine
    fk.sk.tube([(-10.2, 0, 1.6), (-8.4, 0, 3.2)], .3, dark, 10)
    for q in (-.5, .5):                                          # the ropes up to the sheaves
        bar((-6, q, 7.5), (ax+1.6, q, az+1.4), .05, ink, 5)
    # The frames.
    for y in (-10.6, 10.6):
        o = 1 if y > 0 else -1
        for a, b, w in (((left, y, -.8), (ax, y, az+.6), 2.3), ((foot+.8, y, -.6), (ax, y, az+.6), 2.1)):
            beam(a, b, 1.3, w, red)
            for e in sides:                                      # its edges in steel
                v = (Vector(b)-Vector(a)).normalized()
                n = Vector((-v.z, 0, v.x))
                beam(Vector(a)+n*e*w/2, Vector(b)+n*e*w/2, 1.5, .3, iron)
        for x in (left, foot):
            block(x, y, -1.2, .9, 4.4, 2.6, conc)
            for j in range(5):                                   # one hides behind the feet
                t = (j+.5)/5*.34
                q = Vector((x, y, 0)).lerp(Vector((ax, y, az)), t)
                solid(q.x, y, q.z, 2.6 if x < 0 else 3.4, 1.3, az*.34/5+.1)
        for a, b in (((14.4, up(14.4)), (11.6, 0)), ((9.6, up(9.6)), (11.6, 0)), ((9.6, up(9.6)), (5.2, h+.3)), ((2.6, up(2.6)), (5.2, h+.3)), ((2.6, up(2.6)), (-1.4, h+.3)), ((-13, 11.6), (-9, h+.3)), ((-13, 11.6), (-6, 11.6)), ((-6, 11.6), (-1.6, up(-1.6)))):
            beam((a[0], y, a[1]), (b[0], y, b[1]-.3), .7, .75, iron, hard=False)
        solid(11.6, y, 1.4, 1, .9, 3)
        twin((-15.4, y+o*.1, h+1.2), (-11.2, y+o*.1, 13.4), .8, .3, .3)
        for t in (.3, .62, .9):                                  # its lamps
            q = Vector((foot, y+o*.8, 0)).lerp(Vector((ax, y+o*.8, az)), t)
            box(q.x, q.y, q.z, .5, .2, .3, lamp)
    for x in (18, -3.6):                                         # what holds the two apart
        beam((x, -10.6, up(x)-.9), (x, 10.6, up(x)-.9), .7, .8, iron)
    beam((-17.6, -10.6, 5), (-17.6, 10.6, 5), .5, .6, iron)
    # The slope: rails, two skips, steps beside them up to the roof.
    a = math.degrees(math.atan(k))
    long = math.hypot(foot-1-ax, az-k)
    m = Vector(((foot-1+ax)/2, -.6, up((foot-1+ax)/2)-.1))
    box(*m, long, 4.6, .34, dark, roll=a)
    solid(*m, long, 4.6, .34, roll=a)
    n = Vector((math.sin(math.radians(a)), 0, math.cos(math.radians(a))))
    for y in (-2.5, -1.3, .1, 1.3):
        box(*(m+Vector((0, y+.6, 0))+n*.28), long, .1, .16, tread, roll=a)
    with fine():
        for i in range(round(long/1.2)):
            q = m+Vector((-math.cos(math.radians(a)), 0, math.sin(math.radians(a))))*(i*1.2-long/2+.6)
            box(*(q+n*.2), .22, 4.4, .08, wood, roll=a)
    for x, y in ((19.6, -1.9), (3., .7)):
        q = Vector((x, y, up(x)))+n*1.
        box(*q, 2.9, 1.9, 1.5, rust, roll=a, hard=True)
        box(*(q+n*.8), 3.1, 2.1, .16, ochre, roll=a)
        heap(*(q+n*.7), 1.1, .6, ore, int(x), 8, .6)
    block(foot-.6, -.6, -1, 1.1, 2., 5, conc)
    top = h+.3
    x0 = 12.6+top/SL
    stairs(x0, 4., 0, top, -90, dark, 1.6, ochre, step=tread)
    slab(10.1, 3.1, 12.7, 4.9, top, tread, .2, dark)
    rail([(10.2, 4.85), (12.7, 4.85)], top, ochre)
    rail([(12.7, 3.15), (10.2, 3.15)], top, ochre)
    beam((12.5, 4., -.4), (12.5, 4., top-.2), .2, .2, iron, hard=True)
    # The head house.
    block(-10.6, 0, 12.6, 21.4, 12.4, 13, cream, hard=True)
    tier(-10.6, 0, 21.4, 22.6, 12.8, 13.4, 10.8, 11.2, roof, hard=False)
    tier(-10.6, 0, 11, 12.6, 9, 10, 12.4, 13, scorch, hard=False)
    ribs((-4.4, 6.5), (-16.8, 6.5), 12.8, 21.2, 2.5, rust)
    ribs((-16.8, -6.5), (-4.4, -6.5), 12.8, 21.2, 2.5, rust)
    ribs((-16.8, 6.5), (-16.8, -6.5), 12.8, 21.2, 2.6, rust)
    for a_, b_ in (((-5.6, 6.5), (-15.6, 6.5)), ((-15.6, -6.5), (-5.6, -6.5)), ((-16.8, 5), (-16.8, -5))):
        lights(a_, b_, 17.4, 1.5, 3, 2.2, dim=.3, seed=int(a_[0]*7))
    box(-3.6, 0, 20., 3, 7, 3.4, dark)                           # where the skips tip
    with fk.moving('turn', 'y', ax+1.6, 0, az+1.8, 28, work=True):
        for q in (-1.4, 1.4):                                    # the sheaves
            fk.sk.tube([(ax+1.6, q-.2, az+1.8), (ax+1.6, q+.2, az+1.8)], 1.9, ochre, 22)
            fk.sk.tube([(ax+1.6, q-.26, az+1.8), (ax+1.6, q+.26, az+1.8)], .4, dark, 10)
            for i in range(3):
                for k in sides:
                    box(ax+1.6, q+k*.22, az+1.8, .22, .06, 3.4, iron, roll=i*60)
    unit(-13, -3, 22.6, 2.6, 2, 1.5, hard=False)
    for x, y, r in ((-14.4, 3.2, 1.2), (-11.4, 4, .9)):
        lathe(x, y, [(r*.8, 22.6), (r, 23.4), (r*.9, 24.1), (r*.5, 24.7), (0, 24.9)], hull, 14, True)
    mast(-8.4, -3.6, 22.6, 8)
    with fine():
        rail([(-16.4, -6), (-16.4, 6), (-5, 6)], 22.6, ochre, 1., hard=False)
    for i, y in enumerate((-4, -1.6, .8)):                       # pipes down its back
        pipe([(-16.9, y, 14), (-17.8, y, 13), (-17.8, y, 1), (-16.2, y, .8)], .28, (dark, ochre, cream)[i], 8)
    # Under the drum: stock, benches, the desk of who runs it.
    for i, (x, y, t) in enumerate(((4.6, -5.6, 0), (4.6, -3, 0), (-13.6, -6.4, 90))):
        shelf(x, y, .08, 4.2, t, 2.8, seed=60+i)
    crate(8.2, -1, .08, 1.4)
    crate(8.2, .7, .08, 1.1, rust, 8)
    crate(8.2, -1, 1.48, 1.1, wood, 12)
    bench_(-12.6, 6, .08, 4, 0, 63)
    block(-1, 2., .08, 1.1, 3, 1, dark)
    with fine():
        for i in range(3):
            box(-2+i, 2.1, 1.35, .7, .1, .5, lit, tilt=-14)
    spool(7.6, 7.2, .08, .9, 1.2)
    glow(h-.1, (4, 3), (4, -4.4), (-1, 5.6), (-12, 4), (-12, -4), drop=.6)
    for x in (6.6, -.2, -10.6):
        lantern(x+1.8, 9, 3.5)
    lantern(3.4, -9, 3.4, 180)
    letters('AUGER', -13, 9.05, 5.7, 1.1, 0, rust)
    point('bay', 5.4, 5.4)
    point('door', -1.4, 9.8)
    point('door', -12.6, 9.8)
    point('door', 5, -9.8, turn=180)
    point('door', 10.8, -5.4, turn=90)
    for i, q in enumerate(((2.4, 5.4), (2.4, 3.6), (2.6, -.6), (.8, -.6))):
        point(f'stock.{i}', *q)
    point('capture', -1, 4)
    point('work.0', -12.6, 4.8, 0, 0)
    point('work.1', -1, .8, 0, 0)
    point('post.0', 6, 7.8, top)
    point('post.1', -12, -7.8, top, 180)
    point('roof', -13, 5, top)


@piece('Ore bins: two great steel funnels on legs, a lane for a truck under each, a deck round their mouths')
def orebins():
    for s in sides:
        x = s*8.4
        tier(x, 0, 6.4, 12.4, 2.6, 2.6, 13.4, 14, dark, hard=False)
        for z0, z1, w in ((6.4, 9, 5.4), (9, 12.4, 10.6), (12.4, 15, 13.6)):
            solid(x, 0, (z0+z1)/2, w, w, z1-z0)
        block(x, 0, 12.4, 15, 13.4, 14, rust, hard=False)
        for a in range(4):                                       # ribs down its slopes
            v = fk._turned(a*90) @ Vector((0, 1, 0))
            u = fk._turned(a*90) @ Vector((1, 0, 0))
            for q in (-.8, -.3, .3, .8):
                with (fine() if abs(q) < .5 else contextlib.nullcontext()):
                    c = Vector((x, 0, 0))
                    beam(c+v*7.05+u*q*6.8+Vector((0, 0, 12.4)), c+v*1.4+u*q*1.3+Vector((0, 0, 6.5)), .3, .3, iron, a*90)
                    beam(c+v*7.12+u*q*6.8+Vector((0, 0, 12.4)), c+v*7.12+u*q*6.8+Vector((0, 0, 15)), .24, .24, iron, a*90)
        for q in sides:                                          # its rim, and what lies in it
            box(x+q*6.95, 0, 15.3, .5, 14.4, .7, ochre)
            box(x, q*6.95, 15.3, 13.4, .5, .7, ochre)
        c = (earth, ore)[s > 0]
        box(x, 0, 15.03, 13.4, 13.4, .1, c)
        heap(x, 0, 14.9, 6.5, 2.9, c, 70+s, 15)
        heap(x+3.6*s, 3.4, 14.9, 3., 1.4, c, 75+s, 9)
        block(x, 0, 5.2, 6.5, 2.2, 2.2, iron, hard=False)        # the gate it drops through
        solid(x, 0, 5.8, 2.2, 2.2, 1.4)
        for q in (-1.5, 1.5):
            fk.sk.tube([(x+q, 0, 5.9), (x+q*.8, 0, 5.9)], .3, ochre, 10)
        for a in (-5.9, 5.9):
            for y in (-5.8, 5.8):
                beam((x+a, y, -.8), (x+a, y, 12.6), .7, .7, iron)
                solid(x+a, y, 3.4, .8, .8, 7)
                block(x+a, y, -.9, .7, 1.5, 1.5, conc)
            twin((x+a, -5.6, .8), (x+a, 5.6, 5), .8, .26, .26)
        for y in (-5.8, 5.8):
            twin((x-5.7, y, 6.2), (x+5.7, y, 11.4), .9, .3, .3)
            beam((x-5.9, y, 5.6), (x+5.9, y, 5.6), .4, .5, iron)
        box(x, 7.2, 13.8, 5, .1, 1.5, cream)
        letters(('ORE 2', 'ORE 1')[s > 0], x, 7.26, 13.8, 1.1, 0, rust)
    slab(-15.6, 6.4, 15.6, 8.2, 6., tread, .2, dark, iron)       # the deck, and the way up to it
    slab(-15.6, -8.2, 15.6, -6.4, 6., tread, .2, dark, iron)
    slab(-1.1, -6.4, 1.1, 6.4, 6., tread, .2, dark, iron)
    rail([(-15.55, 6.5), (-15.55, 8.15), (15.55, 8.15), (15.55, 6.5)], 6., ochre)
    rail([(15.55, -6.5), (15.55, -8.15), (-13.9, -8.15)], 6., ochre)
    for s in sides:
        rail([(s*1.05, -6.4), (s*1.05, 6.4)], 6., ochre)
        rail([(s*1.2, 6.45), (s*15.5, 6.45)], 6., ochre)
        rail([(s*1.2, -6.45), (s*15.5, -6.45)], 6., ochre)
    stairs(-14.75, -8.2-6./SL, 0, 6., 0, dark, 1.5, ochre, step=tread)
    for x in (-15, 0, 15):
        for y in (-7.9, 7.9):
            if (x, y) != (-15, -7.9):
                beam((x, y, -.6), (x, y, 5.8), .24, .24, iron, hard=True)
    for x in (-8.4, 8.4):                                        # paint and lamps on the lanes
        for y in (-4, 0, 4):
            box(x+3.8, y, .05, .2, 2.4, .02, ochre)
            box(x-3.8, y, .05, .2, 2.4, .02, ochre)
        box(x, 6.6, 5.6, 2.4, .3, .16, lamp)
        box(x, -6.6, 5.6, 2.4, .3, .16, lamp)
    heap(8.4, -2, 0, 1.1, .4, earth, 9, 8)
    litter(-12, 12, -7, 7, 0, 71, 26, (ore, earth), (.1, .3))
    block(0, 5.6, 0, 2.6, 2.2, 2, cream)                         # who opens the gates sits here
    lights((1.1, 6.62), (-1.1, 6.62), 1.3, .9, 1, 1.4)
    point('work.0', 0, 0, 6., 0)
    point('post.0', 5, 7.3, 6., 0)
    point('stock.0', 0, 9.6)


@piece('Long conveyor: sixty metres that climb from nine metres to seventeen on three trestles')
def beltlong():
    kit._belt(-32, 30, 9.4, 17.)
    a = math.atan2(7.6, 62)
    z = lambda x: 9.4+(x+32)*7.6/62
    for x, w in ((-20, 1.8), (-1, 2.2), (17, 2.6)):
        for s in sides:
            beam((x-w*.5, s*(1.5+z(x)*.12), -.8), (x, s*1.4, z(x)-.3), .42, .42, dark, hard=False)
            beam((x+w*.5, s*(1.5+z(x)*.12), -.8), (x, s*1.4, z(x)-.3), .42, .42, dark, hard=False)
            solid(x, s*(1.4+z(x)*.09), 2, 1.6, .8, 4.6)
            block(x, s*(1.5+z(x)*.12), -.8, .4, w+1, 1, conc)
        for i in range(1, 4):
            q = z(x)*i/4
            with fine():
                beam((x, -1.5-z(x)*.12*(1-i/4), q), (x, 1.5+z(x)*.12*(1-i/4), q), .24, .24, dark)
        beam((x, -1.4-z(x)*.1, .6), (x, 1.5, z(x)*.72), .2, .2, dark)
    for x in (-14, 2, 16):                                       # drive boxes, each with the wheel of its gear
        box(x, 1.9, z(x)+.8, 2.2, 1., 1.4, ochre, roll=-math.degrees(a))
        with fk.moving('turn', 'y', x, 0, z(x)+.8, 75, work=True):
            fk.sk.tube([(x, 2.4, z(x)+.8), (x, 2.56, z(x)+.8)], .62, dark, 16)
            for i in range(3):
                box(x, 2.58, z(x)+.8, .13, .05, 1.1, bone, roll=i*60)
    slabw = 62/math.cos(a)
    box(-1, -1.95, z(-1)-.1, slabw, .8, .1, tread, roll=-math.degrees(a))       # a gangway nobody but the fitters use
    with fine():
        rail([(-32, -2.3, z(-32)), (30, -2.3, z(30))], 0, ochre, hard=False)
    block(31.4, 0, 16.2, 21.4, 3.6, 4.6, cream, hard=False)         # the head
    solid(31.4, 0, 18.8, 3.6, 4.6, 5.2)
    lights((33.2, -2.3), (33.2, 2.3), 19, 1, 2, 1.4)
    lights((33, 2.3), (29.8, 2.3), 19, 1, 1, 1.8)
    tier(31.4, 0, 21.4, 22, 4, 5, 3, 4, iron, hard=False)
    tier(-31.6, 0, 9, 12.6, 3, 3.6, 3.6, 4.2, rust, hard=False)
    mast(31.4, 1, 22, 3)


@piece('Drum rack: eight great drums of cutting oil on a cradle, a step along them')
def drumrack():
    for y in (-1.7, 1.7):
        box(0, y, .55, 17, .3, .4, ochre)
        for x in (-8, -4, 0, 4, 8):
            block(x, y, -.2, .4, .5, .6, conc, hard=False)
    for i in range(8):
        x = -7.2+i*2.06
        c = (red, rust, red, iron, red, red, rust, iron)[i]
        fk.sk.tube([(x, -2.6, 1.72), (x, 2.6, 1.72)], .98, c, 18, smooth=True)
        for y in (-2.62, 2.6):
            fk.sk.tube([(x, y, 1.72), (x, y+.02, 1.72)], .84, dark if y < 0 else cream, 14)
        with fine():
            for y in (-2.4, -.9, .9, 2.4):
                fk.sk.tube([(x, y-.05, 1.72), (x, y+.05, 1.72)], 1.03, c, 18)
            fk.sk.tube([(x, 2.62, 1.2), (x, 2.8, 1.2)], .1, ochre, 8)
            box(x, 2.68, 2.1, .5, .02, .3, bone)
    solid(0, 0, 1.4, 16.6, 5.2, 2.6)
    for s in sides:
        beam((s*8.5, -1.9, 0), (s*8.5, -1.9, 2.8), .16, .16, ochre)
        beam((s*8.5, 1.9, 0), (s*8.5, 1.9, 2.8), .16, .16, ochre)
        beam((s*8.5, -1.9, 2.7), (s*8.5, 1.9, 2.7), .14, .14, ochre)
    with fine():
        rail([(-8.5, 3.3), (8.5, 3.3)], 0, ochre, .9, hard=False)
        for i in range(8):
            box(-7.2+i*2.06, 3.2, .1, 1.2, .6, .08, tread)
    point('work.0', 3, 4.2, 0, 180)


@piece('Haulers\' garage: two bays with pits between armoured shoulders, a workshop beside them, a roof to hold')
def haulgarage():
    h = 6.8
    footing(-14, -10, 14, 10, conc, slabs)
    wall((14, 9.8), (-14, 9.8), 0, h, cream, pale, [bay(-6.6, shutter=ochre), bay(3., shutter=ochre), door(10.4)])
    wall((-14, -9.8), (14, -9.8), 0, h, cream, pale, [door(-10), raised(window(-2, 6, 1.4), 3.4), door(9.6), raised(window(4.6, 4, 1.4), 3.4)])
    wall((13.8, -10), (13.8, 10), 0, h, cream, pale, [raised(window(-3, 5, 1.4), 3.4), raised(window(4, 4, 1.4), 3.4)])
    wall((-13.8, 10), (-13.8, -10), 0, h, cream, pale, [door(-5.6), raised(window(4, 4, 1.4), 3.4)])
    for s in sides:                                              # the shoulders: the roof comes down in slopes
        for y in (-8.4, -2.8, 2.8, 8.4):
            prism_side(s, y, h)
    for i, s in enumerate(sides):
        a = math.degrees(math.atan2(2.2, 5))
        box(s*11.8, 0, h+1.1, 5.5, 21, .3, cream, roll=s*a)
        solid(s*11.8, 0, h+1.1, 5.5, 21, .3, roll=s*a)
        with fine():
            for y in (-7, 0, 7):
                box(s*11.8, y, h+1.3, 5.5, .16, .1, rust, roll=s*a)
    top = h+2.3
    slab(-9.4, -10.5, 9.4, 10.5, top, slabs, .4, pale, iron)
    for y in (-9.8, 9.8):                                        # the gables over the walls
        for s in sides:
            face([(s*9.4, y+.2, h), (s*14, y+.2, h), (s*9.4, y+.2, h+2)], cream, (0, 1, 0))
            face([(s*9.4, y-.2, h), (s*14, y-.2, h), (s*9.4, y-.2, h+2)], cream, (0, -1, 0))
        block(0, y, h, h+1.92, 18.8, .4, red)
    parapet(-9.4, -10.5, 9.4, 10.5, top, cream, .9, cap=iron, gaps=[('s', 3.4, 5.4)])
    ribs((9.4, 10), (-9.4, 10), h, h+1.9, 1.6)
    run = top/SL
    slab(3.4, -12.6, 5.4, -10.5, top, tread, .2, dark)           # an outside stair along its back
    stairs(5.4+run, -11.6, 0, top, -90, dark, 1.6, ochre, step=tread)
    rail([(3.45, -10.6), (3.45, -12.55), (5.4, -12.55)], top, ochre)
    beam((3.7, -12.3, -.4), (3.7, -12.3, top-.2), .22, .22, iron, hard=True)
    beam((9.4, -12.3, -.4), (9.4, -12.3, top-3), .2, .2, iron, hard=True)
    # the workshop end, walled off: a door each way
    wall((-7.6, 9.6), (-7.6, -9.6), 0, h-.2, pale, pale, [door(-5), window(2, 4, 1.4), door(7.4)], .3)
    for x in (6.6, -3.):                                         # pits, planked over between the wheels
        box(x, 1.4, .1, 1.5, 9, .06, ink)
        with fine():
            for i in range(10):
                box(x, -2.6+i*.9, .14, 1.4, .3, .05, tread)
            for s in sides:
                box(x+s*.85, 1.4, .13, .16, 9.2, .08, ochre)
    girder((-7.2, -4, h-.2), (13.4, -4, h-.2), 1., 8, .26, dark)
    girder((-7.2, 5, h-.2), (13.4, 5, h-.2), 1., 8, .26, dark)
    box(6.6, -4, h-1.8, .8, 1, .9, ochre)                        # a hoist with an engine on it
    with fine():
        bar((6.6, -4, h-2.2), (6.6, -4, 3.9), .04, ink, 4)
    engine(6.6, -4, 2., 90, .8, hard=False)
    solid(6.6, -4, 2.8, 2.4, 1.5, 1.5)
    place(enginestand, 11.6, -2, .08)
    bench_(1.6, -8.4, .08, 4, 180, 81)
    shelf(-5, -8.9, .08, 3.4, 0, 2.6, seed=82)
    for i in range(4):                                           # wheels, stacked
        for j in range(2 if i % 2 else 3):
            fk.sk.tube([(12.6, 4.4+i*1.3-(1.3 if i > 2 else 0), .08+j*.5), (12.6, 4.4+i*1.3-(1.3 if i > 2 else 0), .5+j*.5)], .62, ink, 14)
    solid(12.6, 5.7, .75, 1.3, 3.9, 1.5)
    for x in (1.2, 2.):                                          # gas bottles
        lathe(x, 8.9, [(.24, .08), (.24, 1.3), (.1, 1.55), (.1, 1.7)], (ochre, red)[x > 1.5], 10, True)
    solid(1.6, 8.9, .8, 1.3, .5, 1.6)
    place(lambda: lathebed(False), -10.6, -2.6, .08, 0)
    place(drill, -12.8, -6, .08, 90)
    bench_(-10.6, 8.4, .08, 4, 0, 83)
    shelf(-13, 1.8, .08, 3.2, 90, 2.6, seed=84)
    crate(-9, -7.6, .08, 1.2)
    glow(h-.3, (6.6, 1), (-3, 1), (-10.6, 3), (-10.6, -4), (1.6, -7.4), drop=.7)
    roof_kit(-8.4, -8.6, 8.4, 9, top, 85, 5)
    panels(3, 5, top, 4, 1.5, 2.8, 16)
    for x in (10.2, 1.8, -10.4):
        lantern(x, 10, 5.2 if x > 0 else 3.4)
    lantern(-10, -10, 3.4, 180)
    letters('HAUL SHOP', 0, 10.12, h+.9, .8, 0, bone)
    point('bay', 6.6, 6.2)
    point('bay', -3, 6.2)
    point('door', -10.4, 10.8)
    point('door', -10, -10.8, turn=180)
    point('door', 9.6, -10.8, turn=180)
    point('door', -14.8, 5.6, turn=270)
    point('stock.0', 10.6, 6.8)
    point('stock.1', 10.6, 8.6)
    point('stock.2', -5.2, -6.4)
    point('work.0', 1.6, -7.2, 0, 180)
    point('work.1', -10.6, 7.2, 0, 0)
    point('work.2', -10.6, -1.6, 0, 180)
    point('post.0', 6, 9.6, top)
    point('post.1', -6, -9.6, top, 180)
    point('roof', 0, -4, top)


def prism_side(s, y, h):
    """A battered buttress on the side of the garage."""
    o = [(14., -.6), (16.4, -.6), (16.1, .9), (14.05, h+.1), (14., h+.1)]
    n = len(o)
    pts = [(s*x, y+q*.55, z) for q in sides for x, z in o]
    f = [tuple(range(n)), tuple(range(2*n-1, n-1, -1))]+[(i, (i+1) % n, n+(i+1) % n, n+i) for i in range(n)]
    shape(pts, f, red)
    solid(s*15.1, y, 1.2, 2, 1.1, 2.6)
    solid(s*14.4, y, 4, 1., 1.1, 3)


@piece('Scale house: clerks under a long roof between two weigh lanes, with a dial for each')
def scalehouse():
    footing(-7, -2.4, 7, 2.4, conc, slabs)
    h = 3.4
    wall((7, 2.25), (-7, 2.25), 0, h, cream, pale, [door(-4.6), window(0, 4, 1.3), window(5, 2.4, 1.3, pane=lit, bars=1)], .3)
    wall((-7, -2.25), (7, -2.25), 0, h, cream, pale, [door(-4.6), window(0, 4, 1.3), window(5, 2.4, 1.3, pane=lit, bars=1)], .3)
    wall((6.85, -2.4), (6.85, 2.4), 0, h, cream, pale, [window(0, 2.6, 1.3)], .3)
    wall((-6.85, 2.4), (-6.85, -2.4), 0, h, cream, pale, [window(0, 2.6, 1.3)], .3)
    skirt(-7, -2.4, 7, 2.4, .9, red, gaps=[('n', 3.4, 5.8), ('s', -5.8, -3.4)])
    slab(-13.6, -4.6, 13.6, 4.6, 4.5, roof, .3, pale, iron)
    for s in sides:
        box(0, s*4.7, 4.35, 27.4, .16, .5, iron)
        for x in (-13, 13):
            beam((x, s*4.2, -.6), (x, s*4.2, 4.3), .3, .3, iron, hard=True)
            block(x, s*4.2, -.6, .8, .8, .8, conc)
        for x in (-10.4, 10.4):                                  # benches and barriers under the ends of the roof
            box(x, s*3.6, .82, 4.6, .14, .3, ochre)
            for q in sides:
                block(x+q*2.1, s*3.6, -.2, .96, .16, .2, dark, hard=False)
            solid(x, s*3.6, .5, 4.6, .2, 1)
        with mark('sign'):                                       # the dial
            fk.sk.tube([(s*9.6, s*4.7, 6.), (s*9.6, s*5., 6.)], 1.35, bone, 22)
            fk.sk.tube([(s*9.6, s*4.6, 6.), (s*9.6, s*4.92, 6.)], 1.52, iron, 22)
            for i in range(9):
                t = math.radians(-120+i*30)
                box(s*9.6-1.1*math.sin(t), s*5.02, 6+1.1*math.cos(t), .08, .03, .32, ink, roll=-math.degrees(t))
            box(s*9.6-.3, s*5.04, 6.3, .1, .04, 1.1, iron, roll=45)
        beam((s*9.6, s*4.6, 4.5), (s*9.6, s*4.6, 5.), .3, .3, dark)
        block(s*12.6, s*3., 0, 1.1, .5, .5, ochre)               # a boom, up
    for s in sides:
        face([(-13.4, s*4.4, 4.8), (13.4, s*4.4, 4.8), (13.4, 0, 5.4), (-13.4, 0, 5.4)], roof, (0, s*.2, 1))
    panels(-4, 0, 5.1, 5, 1.5, 2.6, 7)
    unit(5, 0, 5.2, 2.2, 1.6, 1., hard=False)
    block(0, 1.4, .08, 1.05, 4.4, .7, wood)
    block(0, -1.4, .08, 1.05, 4.4, .7, wood)
    with fine():
        for s in sides:
            for x in (-1.4, .2, 1.5):
                box(x, s*1.35, 1.25, .6, .1, .4, lit if x > 0 else dark, 0 if s > 0 else 180)
        box(-5.6, 0, 2, 1.4, 3.6, .06, bone)
    shelf(-5.4, 0, .08, 2.6, 90, 2.2, seed=91)
    for x in (-10, 0, 10):
        box(x, 0, 4.1, 2.4, .3, .12, lamp)
    box(10.4, 0, .5, 2.4, .6, .1, wood)
    solid(10.4, 0, .3, 2.4, .6, .5)
    crate(-10.6, 0, 0, 1.2)
    crate(-9.2, .5, 0, 1., rust, 15)
    point('door', 4.6, 3.2)
    point('door', -4.6, -3.2, turn=180)
    point('work.0', 0, .4, 0, 0)
    point('work.1', 1.6, -.4, 0, 180)
    point('stock.0', -9, -1.8)


@piece('Weigh plate, let into a lane: a truck drives over it')
def scaleplate():
    box(0, 0, .02, 14, 4.4, .1, tread)
    solid(0, 0, -.08, 14, 4.4, .3)
    for s in sides:
        box(0, s*2.3, .03, 14.4, .2, .12, ochre)
        with fine():
            for i in range(9):
                box(-6.4+i*1.6, s*2.3, .096, .7, .2, .01, ink)
        for x in (-7.1, 7.1):
            box(x, s*2.7, .5, .2, .2, 1.1, ochre)
            box(x, s*2.7, 1.12, .24, .24, .16, lamp)
            solid(x, s*2.7, .5, .2, .2, 1.1)


@piece('Jib crane on a post, a net of crates on its hook')
def jib():
    block(0, 0, -.8, .5, 2, 2, conc)
    lathe(0, 0, [(.5, .5), (.42, 1), (.36, 6)], ochre, 12, hard=False)
    solid(0, 0, 3, .8, .8, 6)
    beam((0, -1.4, 6), (0, 7.4, 6.6), .5, .7, ochre)
    beam((0, .2, 3.6), (0, 3.4, 6), .3, .3, ochre)
    box(0, -1.6, 5.9, 1.2, 1.2, 1., rust)
    box(0, 6, 6., .7, .9, .5, dark)
    with fine():
        for q in (-.12, .12):
            bar((q, 6, 5.8), (q, 6, 3.6), .03, ink, 4)
        for s in sides:
            for t in sides:
                bar((0, 6, 3.4), (s*.8, 6+t*.8, 2.6), .025, ink, 4)
    box(0, 6, 3.5, .3, .3, .5, dark)
    crate(-.45, 5.6, 1.5, .95, wood, 4)
    crate(.5, 6.3, 1.5, 1., iron, -6)
    point('work.0', 1.6, .4, 0, 0)


# ---- Flint Row -------------------------------------------------------------------------------------

def slab_stone(x, y, z, w, d, h, turn=0., straps=2, c=sawn, hard=True):
    """A sawn block on two bearers, strapped."""
    r = fk._turned(turn)
    for q in (-.32, .32):
        p = r @ Vector((q*w, 0, 0))
        box(x+p.x, y+p.y, z+.09, .24, d*.96, .18, wood, turn)
    box(x, y, z+.18+h/2, w, d, h, c, turn, bevel=.03)
    with fine():
        for i in range(straps):
            p = r @ Vector((((i+.5)/straps-.5)*w*.8, 0, 0))
            box(x+p.x, y+p.y, z+.18+h/2, .1, d+.04, h+.04, ochre, turn)
    if hard:
        solid(x, y, z+(.18+h)/2, w, d, h+.18, turn)


def saw(x, y, z, seed=1, wet=True):
    """A gang saw: a block on its bed under a wheel as tall as two men."""
    block(x, y, z, z+.7, 3.2, 9.4, conc)
    for s in sides:
        box(x+s*1.2, y, z+.78, .16, 9.4, .16, tread)
    slab_stone(x, y+1.4, z+.76, 2.2, 4.6, 1.5, 0, 0, (sawn, flint)[seed % 2])
    for s in sides:                                              # the frame over it
        block(x+s*2.1, y-1.6, z, z+4.7, .5, .9, red)
        block(x+s*2.1, y+.2, z, z+4.7, .4, .5, red, hard=False)
    box(x, y-1.6, z+4.7, 4.9, 1.2, .6, ochre)
    box(x+1.2, y-1.6, z+3.7, 1.2, 1., 1.3, leafy)
    c = Vector((x-.3, y-.8, z+2.9))
    e = Vector((1, 0, 0))
    with fk.moving('turn', 'x', *c, 260, work=True):             # it cuts while the place has stone and room
        fk.sk.tube([c-e*.05, c+e*.05], 1.9, tread, 28)
        fk.sk.tube([c-e*.16, c+e*.16], .5, dark, 14)
        for i in range(3):
            for s in sides:
                box(c.x+s*.06, c.y, c.z, .03, .24, 3.3, iron, tilt=i*60)
        with fine():
            for i in range(22):
                t = math.tau*i/22
                box(c.x, c.y+1.93*math.cos(t), c.z+1.93*math.sin(t), .13, .2, .2, ink, tilt=math.degrees(t))
    with fine():
        fk.sk.tube([c+e*.2, Vector((x+.8, c.y, c.z))], .16, iron, 8)
        pipe([(x+1.9, y-1.2, z+4.4), (x+.2, y-1.2, z+5.3), (x-.3, y+.1, z+5.1)], .09, dark, 7)
    if wet:
        for i, (a, w) in enumerate(((-.5, .5), (0, .8), (.45, .4))):
            q = Vector((x-.3+a, y+.35, z+4.9))
            with fk.stocked('work', 1):
                face([q-e*w/2, q+e*w/2, q+e*w*.8+Vector((0, .5, -2.4)), q-e*w*.8+Vector((0, .5, -2.4))], foam, (0, 1, 0))
        box(x, y+5.1, z+.01, 4, 1.4, .03, water)


@piece('Saw shed: three red gables over two gang saws and a lane for a truck between them')
def sawshed():
    w, d, e, r = 19.2, 9., 6.6, 10.4
    footing(-w, -d, w, d, conc, slabs)
    wall((-w, -d+.2), (w, -d+.2), 0, e, red, pale, [door(-15.6), window(-8.4, 5, 1.4, bars=3), raised(door(1.9), 3.6), door(-2.6), window(8.6, 5, 1.4, pane=lit, bars=3), door(16)])
    wall((w-.2, -d), (w-.2, d), 0, e, red, pale, [door(-4.6), raised(window(2, 6, 1.6), 1.8)])
    wall((-w+.2, d), (-w+.2, -d), 0, e, red, pale, [raised(window(-2, 6, 1.6), 1.8), door(4.6)])
    skirt(-w, -d, w, d, .8, conc, gaps=[('s', -17, -14.2), ('s', -4, -1.2), ('s', 14.6, 17.4), ('e', -6, -3.2), ('w', -6, -3.2), ('n', -19, 19)])
    ribs((-w, -d), (w, -d), 1, e, 3.2, iron, skip=[(3, 5.2), (15, 18), (20, 22.2), (33.6, 36.8)])
    a = math.degrees(math.atan2(r-e, 6.4))
    long = math.hypot(r-e, 6.4)+.36
    for g in (-12.8, 0, 12.8):
        for s in sides:
            box(g+s*3.2, .4, (e+r)/2+.12, long, 2*d+2.4, .24, red, roll=s*a)
            solid(g+s*3.2, .4, (e+r)/2+.12, long, 2*d+2.4, .24, roll=s*a)
            with fine():
                for y in range(-9, 11, 2):
                    box(g+s*3.2, y+.1, (e+r)/2+.27, long, .12, .1, iron, roll=s*a)
            for y in (-d+.2, d-.3):                              # the gable: a truss, glass behind it
                beam((g+s*6.3, y, e), (g, y, r-.1), .34, .4, iron)
                beam((g+s*3.2, y, e), (g+s*3.2, y, (e+r)/2), .2, .2, iron)
            face([(g, -d+.1, e), (g+s*6.3, -d+.1, e), (g, -d+.1, r)], red, (0, -1, 0))
            face([(g, -d+.3, e), (g+s*6.3, -d+.3, e), (g, -d+.3, r)], pale, (0, 1, 0))
        box(g-2.6, .4, r-.1-2.6*(r-e)/6.4+.4, 2.2, 9, .14, glass, roll=-a)         # daylight in the north slope
        box(g, .4, r+.2, .7, 2*d+2.6, .24, iron)
        box(g, d-.3, e, 12.6, .5, .7, iron)
        box(g, d-.02, e+1.1, 5, .06, 1.1, cream)
    for i, g in enumerate((-12.8, 0, 12.8)):
        letters(str(i+1), g, d+.02, e+.7, .9, 0, iron)
    for x in (-6.4, 6.4):                                        # valleys and what carries them
        box(x, .4, e+.1, .9, 2*d+2.4, .3, dark)
        for y in (-3, 3, d-.4):
            block(x, y, 0, e, .5, .5, iron)
    for s in sides:
        block(s*(w-.3), d-.4, 0, e, .7, .7, iron)
    for x in (-6.4, 6.4):                                        # half walls: splash boards between the bays
        block(x, -6, 0, 3.2, .2, 5.4, pale)
        block(x, 5.6, 0, 1.5, .2, 4.2, ochre)
    saw(-13, 1, .08, 1)
    saw(12.8, 1, .08, 2)
    # A gallery along the back, a door onto it from outside, stairs down to the saws.
    top = 3.6
    slab(-6.2, -8.6, 14.9, -6.4, top, tread, .2, dark)
    rail([(6.6, -6.45), (-6.1, -6.45)], top, ochre)
    rail([(14.8, -6.45), (6.6, -6.45)], top, ochre)
    rail([(-6.1, -6.5), (-6.1, -8.5)], top, ochre)
    slab(.9, -11.1, 2.9, -8.8, top, tread, .2, dark)
    stairs(2.9+top/SL, -10.2, 0, top, -90, dark, 1.6, ochre, step=tread)
    rail([(.95, -9.1), (.95, -11.05), (2.9, -11.05)], top, ochre)
    for x in (1.1, 2.7):
        beam((x, -10.9, -.4), (x, -10.9, top-.2), .16, .16, iron, hard=True)
    for x in (-3, 9, 14.6):
        beam((x, -6.6, 0), (x, -6.6, top-.2), .2, .2, iron, hard=True)
    stairs(-6.2-(top-.08)/SL, -7.5, .08, top, 90, dark, 1.6, ochre, step=tread)
    girder((0, -5, e), (0, 8, e), .8, 8, .24, ochre)
    box(0, 2.6, e-1., 1, 1.1, .7, ochre)
    with fine():
        for q in (-.8, .8):
            bar((0, 2.6, e-1.2), (q, 2.6, 3.7), .04, ink, 4)
    shelf(-3.6, -5.6, .08, 3.4, 0, 2.6, seed=101)
    shelf(3.8, -5.6, .08, 3.4, 0, 2.6, seed=102)
    bench_(10.6, -5.4, .08, 4, 180, 103)
    crate(-17.6, 6.4, .08, 1.3)
    crate(17.4, 6.8, .08, 1.2, rust)
    slab_stone(-8.4, 4.4, .08, 1.4, 4, 1.1, 0, 2)
    slab_stone(17.6, -3.4+3, .08, 1.3, 3.2, 1., 0, 2)
    unit(-16.4, -6.6, .08, 2, 2, 2.2)
    glow(e-.4, (-12.8, 6), (-12.8, -3), (12.8, 6), (12.8, -3), (0, -2), (0, 6), drop=.5)
    for x in (-6.4, 6.4):
        lantern(x, d-.1, 4.4)
    for x in (-15.6, 16):
        lantern(x+1.6, -d, 3.4, 180)
    point('bay', 0, 4)
    point('door', -15.6, -d-.8, turn=180)
    point('door', -2.6, -d-.8, turn=180)
    point('door', 16, -d-.8, turn=180)
    point('door', w+.8, -4.6, turn=90)
    point('door', -w-.8, -4.6, turn=270)
    point('capture', 0, -2.4)
    point('stock.0', -3.6, -4.2)
    point('stock.1', 3.8, -4.2)
    point('stock.2', -8.4, 7.4)
    point('work.0', -10.2, 1.2, 0, -90)
    point('work.1', 10.2, 1.2, 0, 90)
    point('work.2', 10.6, -4.2, 0, 180)
    point('post.0', -4, -7.5, top)
    point('post.1', 8, -7.5, top)


@piece('Stone crane: an ochre A as tall as eight men, a sawn block on its cables')
def aframe():
    h = 25.
    for s in sides:
        box(0, s*5.4, .12, 36, .3, .24, tread, hard=True)        # the rails it walks on
        for i in range(12):
            box(-16.5+i*3, s*5.4, -.02, .34, 1.4, .14, wood)
        for q in sides:
            block(q*14.6, s*5.4, .1, 1.7, 4.4, 1.7, ochre)
            for k in (-1.4, 1.4):
                fk.sk.tube([(q*14.6+k, s*5.4-.5, .62), (q*14.6+k, s*5.4+.5, .62)], .48, dark, 14)
            block(q*13., s*5.4, 1.7, 3., 1.6, 1.3, rust, hard=False)
            a, b = Vector((q*13.6, s*5.2, 1.6)), Vector((q*1.5, s*1.6, h-1.4))
            n = 9
            u = Vector((0, 0, 1)).cross(b-a).normalized()
            v = (b-a).normalized().cross(u)
            c = [lambda t, i=i, j=j: a.lerp(b, t)+(u*i+v*j)*(1.05-.4*t) for i in sides for j in sides]
            for f in c:
                beam(f(0), f(1), .3, .3, ochre)
            for i in range(n):
                t, t1 = i/n, (i+1)/n
                for f, g in ((c[0], c[1]), (c[2], c[3]), (c[0], c[2]), (c[1], c[3])):
                    with (fine() if i % 2 else contextlib.nullcontext()):
                        beam(f(t), g(t1), .14, .14, ochre) if i % 2 else beam(g(t), f(t1), .14, .14, ochre)
            for i in range(6):
                p = a.lerp(b, (i+.5)/6)
                l = (b-a).length/6
                solid(p.x, p.y, p.z, 1.4, 1.4, l*.93, 0, 0, 0)
        for t in (.34, .64):                                     # ties across
            x = 13.6+(1.5-13.6)*t
            y = s*(5.2+(1.6-5.2)*t)
            z = 1.6+(h-3)*t
            if t > .5:
                beam((-x, y, z), (x, y, z), .34, .34, ochre)
    for q in sides:
        for t in (.3, .6):
            x, y, z = q*(13.6-12.1*t), 5.2-3.6*t, 1.6+(h-3)*t
            beam((x, -y, z), (x, y, z), .3, .3, ochre)
    block(0, 0, h-2, h+.4, 4.4, 5, ochre, hard=False)            # the crown: winch, cab, lamp
    tier(0, 0, h+.4, h+1.6, 3.4, 3.6, 2.4, 2.6, rust, hard=False)
    solid(0, 0, h-.4, 4.4, 5, 3.4)
    fk.sk.tube([(-1.2, 0, h-2.6), (1.2, 0, h-2.6)], .8, dark, 16)
    block(3.3, 0, h-3.6, h-1.4, 2, 2.2, cream, hard=False)
    lights((4.3, -1), (4.3, 1), h-3, 1.1, 1, 1.8)
    mast(0, 0, h+1.6, 4)
    for s in sides:
        box(s*2.3, 2.4, h-1.6, .5, .3, .4, lamp)
        box(s*2.3, -2.4, h-1.6, .5, .3, .4, lamp)
    for x in (-.5, .5):
        for y in (-.3, .3):
            bar((x, y, h-3), (x, y, 9.4), .05, ink, 5)
    box(0, 0, 9.1, 1.8, 1, .8, ochre)
    with fine():
        for s in sides:
            for y in sides:
                bar((0, 0, 8.8), (s*2.2, y*1.1, 6.9), .05, ink, 5)
    box(0, 0, 5.9, 6, 2.6, 2., sawn, bevel=.04)
    solid(0, 0, 5.9, 6, 2.6, 2)
    with fine():
        for s in sides:
            box(s*2.2, 0, 5.9, .14, 2.66, 2.06, ochre)
    slab_stone(-6, 0, 0, 5, 2.4, 1.7, 8)
    slab_stone(6.6, -.6, 0, 4.2, 2.2, 1.9, -5, c=flint)
    block(16.9, 0, 0, 2.7, 2.2, 2.6, cream)
    lights((18.02, -.9), (18.02, .9), 1.3, .9, 1, 1.4)
    point('work.0', -6, 2.6, 0, 180)
    point('work.1', 15, 1.4, 0, 90)
    point('stock.0', 9.8, .4)


@piece('Bridge slabs: a dozen long stones in two layers, strapped and numbered')
def slabstack():
    rng = random.Random(4)
    for k in range(2):
        for i in range(6-k):
            y = -3.6+i*1.42+k*.71
            l = 11-rng.random()*.9
            c = (sawn, pale, sawn, flint)[(i+k*3) % 4]
            for q in (-3.6, 0, 3.6):
                with fine():
                    box(q, y, .1+k*1.3, .24, 1.2, .2, wood)
            box(rng.uniform(-.2, .2), y, .75+k*1.3, l, 1.26, 1.1, c, bevel=.02)
    for q in (-3, 3):
        with fine():
            box(q, -.05, .75, .12, 8.5, 1.16, ochre)
            box(q, -.05, 2.05, .12, 7.1, 1.16, ochre)
    solid(0, -.05, .66, 11, 8.4, 1.32)
    solid(0, -.05, 1.98, 11, 7, 1.32)
    point('stock.0', 0, 5.2)


@piece('Blocks from the quarry: three on their bearers, one leaning')
def slabblocks():
    slab_stone(-1.5, .3, 0, 2.6, 1.9, 1.5, 4)
    slab_stone(1.7, -.2, 0, 2.2, 1.7, 1.2, -7, c=flint)
    slab_stone(1.6, -.2, 1.4, 1.8, 1.4, .7, 5, 1)
    litter(-3, 3, -1.8, 1.8, 0, 6, 12, (flint, sawn), (.1, .34))


@piece('Fork truck with a block on its tines')
def forktruck():
    block(0, -.4, .4, 1.25, 1.5, 2.6, ochre, hard=False)
    block(0, -1.5, .5, 1.7, 1.5, .8, dark, hard=False)
    for s in sides:
        for y in (.6, -1.2):
            fk.sk.tube([(s*.62, y, .46), (s*.95, y, .46)], .46, ink, 14)
        for y in (.5, -.95):
            beam((s*.65, y, 1.2), (s*.6, y*.8, 2.5), .09, .09, dark)
        box(s*.42, 1.15, 1.8, .14, .16, 3.2, iron)
        box(s*.42, 2., .5, .16, 1.6, .08, tread)
    box(0, -.15, 2.56, 1.5, 1.6, .1, ochre)
    box(0, -.5, 1.4, .6, .6, .3, ink)
    box(0, -.8, 1.75, .6, .14, .7, ink)
    slab_stone(0, 2.1, .5, 1.9, 1.3, .8, 0, 2, hard=False)
    solid(0, -.4, 1.2, 1.9, 3, 2.4)
    solid(0, 2, .9, 1.9, 1.5, 1.6)


def _bench(seed, bulge):
    rng = random.Random(seed)
    x = -6.
    while x < 5.9:                                               # sawn faces, each set back a little otherwise
        w = min(6-x, rng.choice((1.5, 2., 2.4, 3.)))
        if 6-x-w < .8:
            w = 6-x
        back = rng.uniform(0, .9)+bulge*math.cos((x+w/2)/6*math.pi/2)*-1
        top = 4.05-rng.choice((0, 0, 0, .5, 1.1))
        c = rng.choice((flint, flint, sawn))
        block(x+w/2, -1.8-back/2, -1., top, w-.04, 3.6-back, c)
        with fine():
            for i in range(int(w/.42)):                          # drill marks
                box(x+.3+i*.42, .01-back, top-.95, .07, .05, 1.8, dark)
        if top < 4:
            block(x+w/2, -2.9-back/2, top, 4.05, w-.04, 1.4, c, hard=False)
            solid(x+w/2, -2.9-back/2, (top+4.05)/2, w-.04, 1.4, 4.05-top)
        x += w
    face([(-6, -3.4, 4.06), (6, -3.4, 4.06), (6, -6.4, 4.06), (-6, -6.4, 4.06)], flint, (0, 0, 1))
    solid(0, -4.9, 3.9, 12, 3, .3)
    for i in range(3):
        a = rng.uniform(-5, 5)
        s = rng.uniform(.5, 1.1)
        box(a, rng.uniform(.8, 2), s*.3, s*1.3, s, s*.8, flint, rng.uniform(0, 90), rng.uniform(-12, 12))
    litter(-6, 6, .4, 2.6, 0, seed, 16, (flint, sawn), (.1, .4))


@piece('Quarry bench: twelve metres of sawn face, four metres high')
def terracecut():
    _bench(11, 0)


@piece('Quarry bench with a nose of stone left standing')
def terracenose():
    _bench(23, 1.6)


@piece('Steps cut into the quarry, one bench up')
def terracesteps():
    run = 4.05/math.tan(math.radians(33.))
    stairs(0, run/2, 0, 4.05, 180, flint, 3.4, None, step=sawn, shut=True, slope=33.)
    for s_ in sides:
        n = 4
        for i in range(n):                                       # the blocks beside it go up with it
            y = run/2-(i+.5)*run/n
            h = min(4.05, 4.05*(i+1.4)/n)
            block(s_*2.35, y, -1, h, 1.2, run/n-.03, (flint, sawn)[(i+(s_ > 0)) % 2])
        beam((s_*1.8, run/2, 1.1), (s_*1.8, -run/2, 5.1), .07, .07, ochre)
        with fine():
            for i in range(4):
                y = run/2-(i+.3)*run/4
                beam((s_*1.8, y, 4.05*(i+.3)/4), (s_*1.8, y, 4.05*(i+.3)/4+1.05), .06, .06, ochre)
    slab(-1.7, -run/2-3., 1.7, -run/2, 4.06, sawn, .4, flint)


@piece('Quarry floor, twelve by twelve metres: sawn stone, wedge holes, chips')
def flintfloor():
    rng = random.Random(8)
    ys = [-6, -2.6, .8, 3.4, 6]
    for j in range(4):
        x = -6.
        while x < 6:
            w = min(6-x, rng.choice((2.4, 3.6, 4.8)))
            w = 6-x if 6-x-w < 1.2 else w
            face([(x+.03, ys[j]+.03, .045), (x+w-.03, ys[j]+.03, .045), (x+w-.03, ys[j+1]-.03, .045), (x+.03, ys[j+1]-.03, .045)], (flint, sawn, flint)[rng.randrange(3)], (0, 0, 1))
            x += w
    face([(-6, -6, .03), (6, -6, .03), (6, 6, .03), (-6, 6, .03)], dark, (0, 0, 1))
    litter(-5.6, 5.6, -5.6, 5.6, .02, 31, 18, (flint, sawn), (.06, .22))
    solid(0, 0, -.11, 12, 12, .3)


def _home(turned):
    m = -1 if turned else 1
    z = .7
    for x in (-4, 0, 4):
        for y in (-2.4, 2.4):
            block(x, y, -1, z-.2, .5, .5, conc, hard=False)
    solid(0, 0, 0, 9.4, 6, 1)
    slab(-5, -3.2, 5, 3.2, z, wood, .3, dark, iron)
    wall((5, 3.05), (-5, 3.05), z, 2.9, cream, pale, [door(m*1.2), window(m*-2.6, 2.4, 1.2, pane=lit, bars=1)], .3)
    wall((-5, -3.05), (5, -3.05), z, 2.9, cream, pale, [window(-2.4, 1.8, 1.1), window(2.4, 1.8, 1.1, pane=lit, bars=1)], .3)
    wall((4.85, -3.2), (4.85, 3.2), z, 2.9, cream, pale, [window(0, 1.6, 1.1)], .3)
    wall((-4.85, 3.2), (-4.85, -3.2), z, 2.9, cream, pale, [], .3)
    for s in sides:                                              # a band and rounded corners
        box(0, s*3.24, z+.35, 10.1, .06, .5, rust) if s < 0 else None
        for q in sides:
            tier(s*4.95, q*3.15, z-.2, z+3.1, .5, .5, .5, .5, rust, turn=45, hard=False)
    tier(0, 0, z+2.9, z+3.5, 10.7, 7, 9.8, 6., roof, hard=False)
    solid(0, 0, z+3.2, 10.4, 6.6, .6)
    panels(m*2.2, 0, z+3.5, 2, 1.5, 2.6, 14)
    unit(m*-2.6, .4, z+3.5, 1.2, 1, .7, hard=False)
    x = -m*1.2
    slab(x-1.5, 3.2, x+1.5, 5., z, wood, .16, dark)              # the porch
    stairs(x, 5.+z/SL, 0, z, 180, dark, 1.6, None, step=wood)
    for q in (-1.4, 1.4):
        beam((x+q, 4.9, 0), (x+q, 4.9, z+2.7), .12, .12, iron, hard=True)
        rail([(x+q, 3.4), (x+q, 4.9)], z, ochre, .95, hard=False)
    box(x, 4.2, z+2.76, 3.4, 2.2, .12, rust, tilt=-6)
    lantern(x+1.2, 3.2, z+2.3)
    block(-3.9, -1.9, z, z+.55, 1.3, 2., (sail, sail2)[turned])
    block(3.6, -2.2, z, z+.95, 2, .9, wood)
    block(m*3., 1.4, z, z+.78, 1.4, .9, wood)
    shelf(m*-.2, -2.6, z, 1.8, 0, 2.1, seed=120+turned)
    glow(z+2.8, (0, 0), drop=.2, w=1.4)
    lathe(-m*5.9, -1.4, [(.7, .2), (.75, .4), (.75, 1.9), (.4, 2.3), (0, 2.4)], hull, 12, True)
    solid(-m*5.9, -1.4, 1.1, 1.3, 1.3, 2.2)
    with fine():
        pipe([(-m*5.9, -1.4, .5), (-m*5., -1.4, .5)], .08, dark, 6)
        for i in range(3):
            box(m*4.2-.5*i, 3.9, .35, .36, .36, .7, (soot, pale, soot)[i])
            face([(m*4.2-.5*i-.3, 3.9, .6), (m*4.2-.5*i+.3, 3.9, .6), (m*4.2-.5*i+.3, 3.9, 1.3), (m*4.2-.5*i-.3, 3.9, 1.3)], flame, (0, 1, 0))
    point('door', x, 4.2, z)
    point('work.0', 3.4, -1, z, 180)


@piece('Quarry home on short legs, a porch, sun panels')
def quarryhome():
    _home(0)


@piece('Quarry home, the other way round')
def quarryhome2():
    _home(1)


@piece('Coolant works: two tall flasks, a pump house, fat pipes to the saws')
def coolant():
    footing(-9.5, -9, 9.5, 9, conc, slabs)
    for i, y in enumerate((5., -4.)):
        flask(-4.6, y, .08, 3.6, 13.4-i*1.6, hull, 4)
    h = 4.6
    wall((9, 3.8), (1.4, 3.8), 0, h, cream, pale, [door(1.8), window(-1.8, 2, 1.2, pane=lit, bars=1)], .3)
    wall((1.4, -6.8), (9, -6.8), 0, h, cream, pale, [door(-1.6), raised(window(1.8, 2, 1), 1)], .3)
    wall((8.85, -7), (8.85, 4), 0, h, cream, pale, [raised(window(0, 5, 1), 1.6)], .3)
    wall((1.55, 4), (1.55, -7), 0, h, cream, pale, [raised(window(3, 2, 1), 1.6)], .3)
    slab(1, -7.4, 9.4, 4.4, h+.3, roof, .3, pale, iron)
    skirt(1.4, -7, 9, 4, .7, rust, gaps=[('n', 2, 4.8), ('s', 2.2, 5)])
    for y in (-4.4, .4):
        unit(5.2, y, h+.3, 4, 3.4, 1.7)
        lathe(5.2, y, [(1.4, h+2), (1.4, h+2.4), (0, h+2.45)], dark, 16, False)
        with fk.moving('turn', 'z', 5.2, y, 0, 130, work=True):
            for i in range(3):
                box(5.2, y, h+2.52, 2.5, .32, .06, ochre, i*60)
    for i, (y, z) in enumerate(((7., 3.3), (6.1, 3.1), (7.9, 3.2))):
        pipe([(-1.4, y-1, z+.6), (1, y, z), (9.8, y, z)], (.42, .3, .3)[i], (dark, ochre, cream)[i], 10)
        solid(4.6, y, z, 10.2, .7, .7)
    for x in (3, 8.4):
        beam((x, 7, 0), (x, 7, 2.8), .24, 2.4, iron)
    pipe([(-4.6, 0, 12), (-4.6, .5, 14.4), (-1, .5, 14.4), (3, .5, 8), (3, .5, h+.3)], .26, dark, 8)
    for y in (-4.2, -.4):                                        # pumps
        block(5.6, y, .08, 1., 2.6, 1.4, conc)
        fk.sk.tube([(4.6, y, 1.5), (6.4, y, 1.5)], .6, leafy, 14)
        fk.sk.tube([(6.4, y, 1.5), (7, y, 1.5)], .36, dark, 10)
        with fk.moving('turn', 'x', 0, y, 1.5, 240, work=True):
            fk.sk.tube([(4.4, y, 1.5), (4.52, y, 1.5)], .56, rust, 14)
            for i in range(2):
                box(4.38, y, 1.5, .05, .14, 1., ochre, tilt=i*90)
        solid(5.6, y, 1.4, 2.6, 1.2, 1.4)
    glow(h-.1, (5.2, -1.6), drop=.4)
    lantern(5, 3.9, 3.2)
    letters('COOLANT', 5.2, 4.04, 3.6, .6, 0, rust)
    point('door', 3.4, 4.6)
    point('door', 3.6, -7.8, turn=180)
    point('work.0', 3.4, -2.2, 0, -90)
    point('stock.0', 7.8, -6)


# ---- Anvil ------------------------------------------------------------------------------------------

@piece('Engine shed: an open hall for ship engines, two red arms leaning out over the yard with one on the hook')
def engineshed():
    w, d, h = 20.5, 7.5, 8.
    footing(-w, -d, w, d, conc, slabs)
    wall((-w, -d+.2), (w, -d+.2), 0, h, cream, pale, [door(-12), window(-4, 6, 1.6, 2, bars=3), window(6, 6, 1.6, 2, pane=lit, bars=3), door(15)])
    wall((w-.2, -d), (w-.2, d), 0, h, cream, pale, [door(-3), raised(window(3.4, 4, 1.5), 3)])
    wall((-w+.2, d), (-w+.2, -d), 0, h, cream, pale, [door(-2.4), raised(window(3.4, 4, 1.5), 3)])
    skirt(-w, -d, w, d, .9, conc, gaps=[('n', -w, w), ('s', -13.4, -10.6), ('s', 13.6, 16.4), ('e', -4.4, -1.6), ('w', 1, 3.8)])
    ribs((-w, -d), (w, -d), 1, h, 3.4, rust, skip=[(6.6, 10.4), (13, 20.6), (23, 30), (33.6, 37.4)])
    top = h+.3
    hole = (-8.6, -6.9, -3.6, -4.9)
    slab(-w-.4, -d-.4, w+.4, d+.6, top, slabs, .4, pale, iron, holes=[hole])
    parapet(-w-.4, -d-.4, w+.4, d+.6, top, cream, .9, cap=iron, gaps=[('w', -3, 0)])
    for x in (-w+.5, -4.4, 4.4, w-.5):                             # the open front: posts, a deep truss, panels behind it
        block(x, d-.2, 0, h, .7, .7, iron)
    solid(0, d+.2, h-1., 2*w, .5, 2)
    for i in range(6):
        a = -w+.4+i*(2*w-.8)/6
        b = a+(2*w-.8)/6
        box((a+b)/2, d+.05, h-1.05, b-a-.3, .16, 1.7, cream)
        twin((a+.6, d+.4, h-1.9), ((a+b)/2, d+.4, h-.1), .7, .24, .24, red)
        twin((b-.6, d+.4, h-1.9), ((a+b)/2, d+.4, h-.1), .7, .24, .24, red)
    for z in (h-2, h+.1):
        beam((-w, d+.4, z), (w, d+.4, z), .4, .34, iron)
    # The arms.
    for s_ in sides:
        x = s_*13.6
        block(x, 21.2, -1, 1., 4, 3.4, conc)
        block(x, 21.2, 1., 1.7, 2.6, 2.4, ochre)
        a, b, c = Vector((x, 21, 1.4)), Vector((x-s_*1.2, 9.4, 15.6)), Vector((x-s_*1.2, -4.6, 13.2))
        for q in sides:
            u = Vector((q*.9, 0, 0))
            beam(a+u, b+u, .6, 1.5, red)
            beam(b+u, c+u, .6, 1.3, red)
            for k in sides:
                n = Vector((0, .77, .63))
                beam(a+u+n*k*.7, b+u+n*k*.7, .74, .2, iron)
        for i in range(5):
            m = a.lerp(b, (i+.5)/5)
            box(*m, 1.4, 1., .5, iron)
            solid(m.x, m.y, m.z, 2.4, 2.4, (b.z-a.z)/5+.3)
        block(b.x, b.y, b.z-1., b.z+1., 2.9, 2.6, ochre, hard=False)
        fk.sk.tube([b-Vector((1.6, 0, 0)), b+Vector((1.6, 0, 0))], .8, dark, 16)
        block(c.x, c.y, top, c.z, 1.4, 1.6, iron)
        beam((c.x, 1, top), (c.x, 5.6, 14.6), .5, .5, iron)
        solid(c.x, 2, top+1, .6, 1.6, 2)
        lantern(x, 22, 2.8)
        for t in (.3, .6):
            m = a.lerp(b, t)
            box(m.x, m.y+1., m.z+.7, .6, .2, .34, lamp)
    beam((-12.4, 9.4, 15.6), (12.4, 9.4, 15.6), .8, 1., ochre)   # the bar between them, the trolley, the engine
    block(0, 9.4, 14.2, 15.3, 2.4, 1.5, dark, hard=False)
    for q in (-.9, .9):
        bar((q*.6, 9.4, 14.3), (q*.8, 9.4, 6.6), .05, ink, 5)
    box(0, 9.4, 6.5, 2.4, .4, .4, ochre)
    with fine():
        for q in sides:
            for k in sides:
                bar((q*1, 9.4, 6.4), (q*.8, 9.4+k*1, 5.5), .05, ink, 4)
    engine(0, 9.4, 3.4, 0, 1.15)
    for x in (-2., 2.):                                          # two more wait on their cradles beneath
        block(x*1.2, 15.6, 0, .7, 2, 3, ochre)
        engine(x*1.2, 15.6, .55, 0, 1.)
    # Indoors: a row under repair, benches, the stair up to the roof.
    stairs(-8.6+(top-.08)/SL, -5.9, .08, top, -90, dark, 1.6, ochre, step=tread)
    rail([(-8.6, -4.8), (-3.5, -4.8), (-3.5, -7)], top, ochre)
    for i, x in enumerate((-16, 16)):
        block(x, 2.6, .08, .75, 2.2, 3, ochre)
        engine(x, 2.6, .6, 0, 1.05)
        rail([(x-2, 5.2), (x+2, 5.2)], .08, ochre, .9)
        with fk.stocked('work', 1):                              # run in on its cradle: it glows, and its wheel turns
            fk.sk.tube([(x, 4.2, 1.6), (x, 4.21, 1.6)], .64, ember, 16)
        with fk.moving('turn', 'y', x, 0, 1.6, (170, -130)[i], work=True):
            fk.sk.tube([(x, 4.2, 1.6), (x, 4.32, 1.6)], .16, ochre, 10)
            for q in range(4):
                box(x, 4.25, 1.6, .15, .04, 1.24, iron, roll=q*45)
    block(0, 1, .08, 1.1, 3., 1.3, wood)
    with fine():
        for i in range(5):
            box(-1.2+i*.6, 1, 1.2, .3, .3, .2, (dark, rust, ochre, dark, leafy)[i])
    for i, x in enumerate((-17, -13.4)):
        shelf(x, -6.6, .08, 3.2, 0, 2.8, seed=140+i)
    shelf(8.6, -6.6, .08, 3.6, 0, 2.8, seed=143)
    bench_(18.6, -6.2, .08, 3, 180, 144)
    for x in (-16, 16):
        girder((x, -6.6, h-.2), (x, 6.6, h-.2), .9, 6, .24, ochre)
    glow(h-.2, (-16, 2), (16, 2), (0, 3), (-6, 0), (7, 0), (0, -4), drop=.6)
    roof_kit(-18, -3, -14, 5, top, 150, 2)
    panels(5, 0, top, 5, 1.6, 2.8, 16)
    unit(-3, 3, top, 2.6, 2, 1.4)
    unit(17.4, 2, top, 2.6, 2, 1.4)
    point('bay', -8., 3)
    point('bay', 8., 3)
    point('door', -12, -d-.8, turn=180)
    point('door', 15, -d-.8, turn=180)
    point('door', w+.8, -3, turn=90)
    point('door', -w-.8, 2.4, turn=270)
    point('capture', 0, -2.4)
    for i, x in enumerate((-17, -13.4, 8.6)):
        point(f'stock.{i}', x, -5.2)
    point('work.0', 0, 2.4, 0, 180)
    point('work.1', -13.4, 2.6, 0, 90)
    point('work.2', 13.4, 2.6, 0, -90)
    point('post.0', -10, 7.2, top)
    point('post.1', 10, 7.2, top)
    point('roof', 0, -5, top)


@piece('Forge hall: sooted walls, three stacks, a furnace mouth glowing in a red frame')
def forgehall():
    w, d, h = 16., 11., 7.
    footing(-w, -d, w, d, conc, slabs)
    wall((w, d-.2), (-w, d-.2), 0, h, scorch, soot, [bay(-8.4, shutter=ochre), bay(1.6, 5, 5, shutter=None), door(10.6)])
    wall((-w, -d+.2), (w, -d+.2), 0, h, scorch, soot, [door(-9), raised(window(1, 7, 1.4), 3), door(11)])
    wall((w-.2, -d), (w-.2, d), 0, h, scorch, soot, [door(-5), raised(window(3, 5, 1.4, pane=lit, bars=2), 3)])
    wall((-w+.2, d), (-w+.2, -d), 0, h, scorch, soot, [raised(window(0, 6, 1.4, pane=lit, bars=3), 3)])
    for y, s_ in ((d, 1), (-d, -1)):                              # skins that lean in
        for x in (-14.6, 14.6):
            block(x, y+s_*.5, -1, 1.2, 2.4, 1.2, conc)
            beam((x, y+s_*.7, .8), (x, y-s_*.1, h+.6), .9, .8, red)
    slab(-w-.3, -d-.3, w+.3, d+.3, h+.2, dark, .4, soot, iron)
    tier(0, -1, h+.2, h+3.4, 27, 17, 20, 11, roof)
    for i, x in enumerate((-11., -7., -3.)):
        k = 15.5-i*1.4
        lathe(x, -4.4, [(1.5, h), (1.3, h+3), (1.05, k), (1.25, k+.1), (1.25, k+.7), (.9, k+.7)], rust, 16, hard=True)
        with fine():
            for z in (h+4.6, k-1.4):
                lathe(x, -4.4, [(1.36, z), (1.36, z+.24)], ochre if z > 11 else dark, 16, False)
        fk.sk.tube([(x, -4.4, k+.3), (x, -4.4, k+.36)], .85, ember, 14)
    unit(6, 0, h+3.4, 4, 3, 1.5, hard=False)
    unit(1, 1.6, h+3.4, 2.4, 2, 1.2, hard=False)
    # The mouth: an A of red steel over the bay in the middle.
    for s_ in sides:
        beam((-1.6+s_*4.4, d+.5, -.5), (-1.6+s_*2.4, d+.5, h+2.6), 1., .9, red)
        solid(-1.6+s_*4., d+.5, 2.4, 1.4, .9, 5.8)
    beam((-4.6, d+.5, h+2.2), (1.4, d+.5, h+2.2), .9, 1., red)
    box(-1.6, d+.3, h-.3, 5.6, .3, 1.8, cream)
    letters('ANVIL', -1.6, d+.47, h-.3, 1.1, 0, rust)
    # The furnace, its crucible, the anvils.
    block(-1.6, -6.4, .08, 5.6, 7, 6, soot)
    box(-1.6, -3.39, 2.2, 3.4, .1, 2.8, ink)
    with fk.stocked('work', 1):                                  # the heat of it, and of the crucible: gone when nothing is forged
        box(-1.6, -3.38, 2.2, 3.4, .1, 2.8, ember)
        box(-1.6, -3.33, 1.6, 2.4, .1, 1.3, hot)
        fk.sk.tube([(2.9, -2, 1.36), (2.9, -2, 1.42)], .88, hot, 16)
    for s_ in sides:
        block(-1.6+s_*2.2, -3.2, .08, 4, .6, .7, rust, hard=False)
    box(-1.6, -3.2, 4, 5.2, .7, .7, rust)
    pipe([(-1.6, -6.4, 5.4), (-1.6, -6.4, 7.2)], 1.2, dark, 14)
    lathe(2.9, -2., [(.6, .1), (1.05, .5), (1.15, 1.6), (.95, 1.65), (.9, 1.4), (0, 1.35)], scorch, 16, True, hard=True)
    kit.hammering(-8.6, -1, .08, 0, 42)
    kit.hammering(-12, -1, .08, 20, 34)
    place(lambda: lathebed(False), 12.4, 3, .08, 90)
    place(drill, 14.6, -2, .08, 90)
    bench_(-12.6, 9.4, .08, 4, 0, 151)
    shelf(-15, 3, .08, 4, 90, 2.8, seed=152)
    shelf(12.4, -9.4, .08, 3.6, 0, 2.8, seed=153)
    for i in range(3):
        crate(-13.6+i*1.4, -8.6, .08, 1.2, (rust, wood, iron)[i], 5*i)
    girder((-15, 3.4, h-.3), (15, 3.4, h-.3), 1., 10, .26, ochre)
    box(6, 3.4, h-1.7, 1, 1.1, .8, ochre)
    glow(h-.3, (-10, 5), (8.4, 5), (10, -5), (-11, -5), drop=.6)
    lantern(4.4, d, 5)
    lantern(-9., d, 3.6)
    lantern(-7.4, -d, 3.5, 180)
    point('bay', 8.4, 7.2)
    point('door', -10.6, d+.8)
    point('door', -9, -d-.8, turn=180)
    point('door', 11, -d-.8, turn=180)
    point('door', w+.8, -5, turn=90)
    point('work.0', -8.6, .6, 0, 180)
    point('work.1', -1.6, -.6, 0, 180)
    point('work.2', 11, 3, 0, -90)
    point('stock.0', -13.4, 3)
    point('stock.1', 12.4, -8)


# ---- Sinter -----------------------------------------------------------------------------------------

@piece('Sinter hall: a flared black cooling stack at the end of a cream hall in red trusses')
def sinterhall():
    w0, w1, d, h = -9., 19., 8.6, 6.8
    footing(w0, -d, w1, d, conc, slabs)
    wall((w1, d-.2), (w0, d-.2), 0, h, cream, pale, [bay(-7, shutter=rust), door(1.2), window(7.4, 6, 1.8, 1.2, pane=lit, bars=4)])
    wall((w0, -d+.2), (w1, -d+.2), 0, h, cream, pale, [door(-10), raised(window(-1, 8, 1.4), 2.6), door(10)])
    wall((w1-.2, -d), (w1-.2, d), 0, h, cream, pale, [door(6.6), raised(window(-3, 5, 1.4), 2.6)])
    wall((w0+.2, d), (w0+.2, -d), 0, h, cream, pale, [])
    skirt(w0, -d, w1, d, .8, scorch, gaps=[('n', 9, 15), ('n', 2.4, 5.2), ('s', -6.4, -3.6), ('s', 13.6, 16.4), ('e', 5.2, 8)])
    top = h+.3
    slab(w0-.3, -d-.4, w1+.4, d+.4, top, slabs, .4, pale, iron)
    parapet(w0-.3, -d-.4, w1+.4, d+.4, top, cream, .9, cap=iron, gaps=[('e', 3, 6)])
    n = 5
    for i in range(n):                                           # the red triangles along the front, on their blocks
        a, b = w0+.6+i*(w1-w0-1.2)/n, w0+.6+(i+1)*(w1-w0-1.2)/n
        m = (a+b)/2
        for q in (a, b):
            beam((q, d+.7, h-1.6), (m, d+.5, h+.2), .5, .4, red)
    beam((w0, d+.7, h-1.7), (w1, d+.7, h-1.7), .5, .4, red)
    for x in (w0+.4, -.6, 7.8, w1-.4):
        beam((x, d+1.6, -.4), (x, d+.7, h-1.6), .55, .6, red)
        block(x, d+1.6, -1, .5, 1.4, 1.5, conc)
        solid(x, d+1.2, 2.6, .6, .9, 5)
    lights((w1+.02, -1), (w1+.02, -6), h-1.2, .8, 3, 1.2)
    # The stack.
    cx, r = w0-5.6, 5.9
    block(cx, 0, -1, 1.2, 13, 13.4, conc)
    lathe(cx, 0, [(r, 1.2), (r*.92, 4), (r*.78, 9), (r*.72, 13), (r*.76, 16.4), (r*.86, 20), (r*.8, 20), (r*.68, 17)], scorch, 24, True)
    fk.sk.tube([(cx, 0, 17.4), (cx, 0, 17.5)], r*.7, ink, 24)
    for z0, z1, q in ((1.2, 6, .93), (6, 12, .8), (12, 20, .78)):
        fk.disc_solid(cx, 0, r*q, z0, z1, 8)
    for z, q in ((4, .94), (8.6, .8), (16.6, .785)):
        lathe(cx, 0, [(r*q+.02, z), (r*q+.3, z+.1), (r*q+.3, z+.5), (r*q+.02, z+.6)], dark, 24, False)
    with fine():
        for i in range(16):                                      # ribs up its flank
            a = math.tau*i/16
            v = Vector((math.cos(a), math.sin(a), 0))
            for (p, q), (p1, q1) in (((1.2, 1.), (4, .92)), ((4, .92), (9, .78)), ((9, .78), (13, .72)), ((13, .72), (20, .86))):
                beam(Vector((cx, 0, p))+v*(r*q+.06), Vector((cx, 0, p1))+v*(r*q1+.06), .16, .16, rust)
        for i in range(12):
            a = math.tau*i/12
            box(cx+(r*.8+.3)*math.cos(a), (r*.8+.3)*math.sin(a), 9.4, .2, .2, .3, lamp)
    for i in range(6):                                           # it breathes at its foot
        a = math.radians(-60+i*24)+math.pi
        box(cx+r*.985*math.cos(a), r*.985*math.sin(a), 2.4, 1.6, .16, 1.1, ink, 90-math.degrees(a))
        with fk.stocked('work', 1):
            box(cx+r*.99*math.cos(a), r*.99*math.sin(a), 2.4, 1.6, .17, 1.1, ember, 90-math.degrees(a))
    pipe([(cx+4, 3, 8.4), (cx+7, 3, 9.6), (w0+6, 3, 9.6), (w0+6, 3, top)], .8, dark, 12)
    pipe([(cx+4, -3, 8.4), (cx+7, -3, 9.2), (w0+3, -3, 9.2), (w0+3, -3, top)], .6, rust, 12)
    solid(w0+4.4, 3, 8.6, 3.6, 1.6, 2.6)
    solid(w0+2.4, -3, 8.4, 2.2, 1.2, 2.4)
    # Its roof can be reached.
    slab(w1+.4, 3.2, w1+2.6, 5.4, top, tread, .2, dark)
    stairs(w1+1.7, 3.2-top/SL, 0, top, 0, dark, 1.6, ochre, step=tread)
    rail([(w1+2.55, 3.3), (w1+2.55, 5.35), (w1+.4, 5.35)], top, ochre)
    beam((w1+2.4, 5.2, -.5), (w1+2.4, 5.2, top-.2), .2, .2, iron, hard=True)
    unit(4, -4, top, 3, 2.4, 1.5)
    unit(9, -4, top, 3, 2.4, 1.5)
    panels(12, 3, top, 4, 1.6, 2.8, 16)
    # Indoors: the sinter bed, moulds, stock.
    block(1, -3.4, .08, 1.3, 14, 2.6, soot)
    with fk.stocked('work', 1):                                  # it glows while there is ore, and its grate goes on under it
        box(1, -3.4, 1.34, 13.4, 1.9, .1, ember)
    with fk.moving('step', 'x', 1.1, 0, 0, 14, work=True):
        for i in range(12):
            box(-5.6+i*1.1, -3.4, 1.37, .16, 2.1, .1, dark)
            box(-5.1+i*1.1, -3.4, 1.38, .34, .9, .08, slag, 20)
    for x in (-4, 1, 6):
        for q in sides:
            block(x, -3.4+q*1.5, .08, 3.2, .4, .4, iron, hard=False)
        box(x, -3.4, 3.2, .5, 3.4, .5, iron)
        box(x, -3.4, 2.6, 1.4, 1.6, .8, dark)
    shelf(16, -1, .08, 3.4, 90, 2.6, seed=161)
    shelf(-7.4, 4, .08, 3.6, 90, 2.6, seed=162)
    bench_(-3.6, 6.8, .08, 4, 0, 163)
    crate(17, 6, .08, 1.3)
    crate(17, 4.4, .08, 1.1, rust)
    glow(h-.2, (0, 3), (12, 2), (10, -5), (-6, 0), drop=.6)
    lantern(2.4, d+.1, 3.6)
    lantern(-6.6, -d, 3.6, 180)
    point('bay', 12, 4.6)
    point('door', 3.8, d+1.4)
    point('door', -5, -d-.8, turn=180)
    point('door', 15, -d-.8, turn=180)
    point('door', w1+.8, 6.6, turn=90)
    point('stock.0', 14.6, -1)
    point('stock.1', -6, 4)
    point('work.0', -3.6, 5.4, 0, 0)
    point('work.1', 1, -.8, 0, 180)
    point('post.0', 2, 7.6, top)
    point('post.1', 14, -7.6, top, 180)
    point('roof', 6, 2, top)


@piece('Relay bunker: eight sides of armour, a listening room on its roof, two dishes')
def relay():
    a, b, g, f = 8.6, 5.6, 4.4, 8.2
    prism([(p[0], p[1]) for p in octagon(0, 0, a+.2)], -1.2, fk.FLOOR, conc, top=slabs)
    k = a*math.tan(math.pi/8)
    for p, q, w in ((0, k, 2*a), (k, (a+k)/2, a+k+1.6), ((a+k)/2, a, a+k-1.8)):
        for s_ in sides:
            solid(0, s_*(p+q)/2, -.56, w, q-p, 1.28)
    octa(0, 0, a, 0, g, conc, pale, {2: [door(0)], 6: [door(1.6)], 4: [door(-1.4)], 1: [window(0, 2.6, .8, 1.6)], 3: [window(0, 2.6, .8, 1.6)], 7: [window(0, 2.6, .8, 1.6)], 0: [window(0, 3, .8, 1.6)]})
    octafloor(0, 0, a+.3, g, slabs, .4, pale, holes=[(-4.3, -2.6, -2.5, 2.4)])
    c = octagon(0, 0, a+.15)
    for i in range(8):                                           # the parapet, open where the stair comes up
        p, q = Vector((*c[i], 0)), Vector((*c[(i+1) % 8], 0))
        for p, q in ((p, q),) if i else ((p, Vector((p.x, -1.1, 0))), (Vector((q.x, 1.1, 0)), q)):
            m, v = (p+q)/2, q-p
            t = math.degrees(math.atan2(v.y, -v.x))
            box(m.x, m.y, g+.5, v.length+.1, .3, 1., cream, t, hard=True)
            box(m.x, m.y, g+1.05, v.length+.2, .46, .12, iron, t)
    c = octagon(0, 0, a+.1)
    for i in range(8):                                           # armour leaning on the corners, red between
        p = Vector((*c[i], 0))
        q = p.normalized()
        t = math.degrees(math.atan2(q.x, q.y))
        beam((*(p+q*1.1)[:2], -.6), (*(p-q*.1)[:2], g-.2), 1.5, .8, cream, t)
        solid(p.x+q.x*.55, p.y+q.y*.55, 1.5, 1.5, 1., 3.4, t)
        with fine():
            box(p.x+q.x*.9, p.y+q.y*.9, 1.1, .8, .1, .5, red, t, tilt=14)
    octa(0, 0, b, g, f-g, cream, pale, {0: [door(0)], 5: [door(0)], 1: [window(0, 2.6, 1.3)], 2: [window(0, 3, 1.3, pane=lit, bars=2)], 3: [window(0, 2.6, 1.3)], 4: [window(0, 2.6, 1.3)], 6: [window(0, 3, 1.3)], 7: [window(0, 2.6, 1.3, pane=lit, bars=2)]})
    octafloor(0, 0, b+.5, f, roof, .4, pale)
    c = octagon(0, 0, b+.52)
    for i in range(8):
        beam((*c[i], f-.2), (*c[(i+1) % 8], f-.2), .34, .3, iron)
    stairs(-3.4, -2.6+(g-fk.FLOOR)/SL, fk.FLOOR, g, 180, dark, 1.6, ochre, step=tread)
    rail([(-4.3, 2.5), (-2.4, 2.5), (-2.4, -2.4)], g, ochre)
    run = g/SL                                                   # and a stair outside
    slab(a, -1.1, a+2.2, 1.1, g, tread, .2, dark)
    stairs(a+1.3, -1.1-run, 0, g, 0, dark, 1.6, ochre, step=tread)
    rail([(a+2.15, -1), (a+2.15, 1.05), (a+.3, 1.05)], g, ochre)
    beam((a+2, 1, -.5), (a+2, 1, g-.2), .2, .2, iron, hard=True)
    # Dishes and mast.
    lattice(0, 0, f, f+7, 2.6, 1.2, 4, iron, .2, cream)
    solid(0, 0, f+3, 2, 2, 6)
    dish(1.2, 1., f+6.4, 2.6, -25, 28)
    dish(-1.4, -.6, f+4., 1.7, 150, 20)
    dish(-1., 1., f+7.6, 1.1, 60, 10)
    mast(0, 0, f+7, 6)
    unit(3.4, -2.4, f, 1.8, 1.4, 1)
    for i in range(3):
        block(-2.8+i*.8, -3.4, f, f+1.1, .6, .9, (dark, leafy, dark)[i])
    # Indoors.
    block(3, 1.6, .08, 1.1, 1.2, 4, dark)
    with fine():
        for i in range(3):
            box(3.1, .3+i*1.3, 1.45, .1, .9, .6, lit)
    shelf(1, -6.6, .08, 3.4, 0, 2.4, seed=171)
    shelf(4.8, -4.6, .08, 2.6, 45, 2.4, seed=172)
    block(.6, 3.6, .08, .85, 2.2, 1.1, wood)
    bench_(.6, 4.2, g, 3, 0, 173)
    block(2.6, -3, g, g+1.1, .9, 2., dark)
    glow(g-.3, (0, 0), (0, 4.8), (3, -4), drop=.5)
    glow(f-.3, (0, 1.4), drop=.4)
    lantern(1.6, a+.1, 3.4)
    lantern(-3.2, -a-.1, 3.4, 180)
    point('door', 0, a+.8)
    point('door', -1.6, -a-.8, turn=180)
    point('door', -a-.8, 1.4, turn=270)
    point('capture', 0, -2)
    point('stock.0', 1, -5.2)
    point('work.0', 1.6, 1.6, 0, 90)
    point('work.1', .6, 2.9, g, 0)
    point('post.0', 0, 7.3, g)
    point('post.1', 0, -7.3, g, 180)
    point('roof', 7.4, 0, g)


@piece('Blast screen: eight metres of pierced black plate between red posts, ten metres high')
def screen():
    for x in (-3.8, 3.8):
        beam((x, -.5, -.8), (x, 0, 10), .5, .7, red)
        beam((x, -3.4, -.6), (x, -.2, 6.4), .36, .36, iron)
        block(x, -.4, -1, .8, 1.2, 1.6, conc)
        block(x, -3.4, -1, .5, 1., 1.2, conc)
        solid(x, -.2, 5, .6, .8, 10.4)
    for i in range(4):
        z = 1.1+i*2.2
        box(0, -.42+.045*z+.1, z+1.05, 7.4, .12, 2.1, scorch, tilt=-2.6)
        with fine():
            box(0, -.42+.045*z+.2, z+2.12, 7.4, .16, .12, iron)
            for k in range(9):
                for j in (-.5, .5):
                    box(-3.2+k*.8+(j > 0)*.3, -.42+.045*(z+1)+.13+j*.05, z+1.05+j, .3, .06, .5, ink, tilt=-2.6)
    solid(0, -.1, 5.4, 7.6, .4, 9)
    block(0, -.3, -1, .9, 8, .9, conc)


@piece('Tower gate: two square towers, a truss bridge between them that one can cross, stairs behind')
def towergate():
    z, h = 6.2, 13.
    for s_ in sides:
        x = s_*10.4
        tier(x, 0, -1, z-.2, 7.4, 7.4, 6.6, 6.6, conc)
        slab(x-3.5, -3.5, x+3.5, 3.5, z, slabs, .3, pale, iron)
        for q in sides:                                          # an open fighting floor, a hooded one over it
            for y in sides:
                block(x+q*2.9, y*2.9, z, h-2.6, .6, .6, iron)
        parapet(x-3.5, -3.5, x+3.5, 3.5, z, cream, 1.1, cap=iron, gaps=[('w' if s_ > 0 else 'e', -1.4, 1.4)]+([('s', x-1.2, x+1.2)] if s_ > 0 else []))
        tier(x, 0, h-2.8, h-.2, 7.2, 7.2, 6., 6., cream, hard=False)
        solid(x, 0, h-1.5, 6.6, 6.6, 2.6)
        tier(x, 0, h-.2, h+.2, 6.6, 6.6, 6.2, 6.2, iron, hard=False)
        for y in sides:
            twin((x-2.2, y*3.7, .4), (x+2.2, y*3.42, z-1), 1.1, .5, .3, red)
            lights((x+y*2, y*3.4), (x-y*2, y*3.4), h-1.7, .7, 3, .9)
        block(x, -.4, h+.2, h+1.6, 2, 1.8, dark, hard=False)
        mast(x+s_*1.4, 1.4, h+.2, 5)
        box(x-s_*2.6, 3.3, h-3.1, .7, .5, .5, lamp)
        box(x-s_*2.6, -3.3, h-3.1, .7, .5, .5, lamp)
    slab(-7, -1.6, 7, 1.6, z, tread, .24, dark, iron)
    for y in sides:
        girder((-7.2, y*1.8, z+3), (7.2, y*1.8, z+3), 3.2, 6, .5, red)
        solid(0, y*1.8, z+.55, 14.2, .3, 1.1)
        box(0, y*1.68, z+.5, 13.8, .05, .9, rust)
        for x in (-4.6, 0, 4.6):
            box(x, y*1.4, z-.32, 1.5, .3, .14, lamp)
    for x in (-3.6, 0, 3.6):
        with fine():
            beam((x, -1.8, z+3), (x, 1.8, z+3), .28, .28, red)
    run = z/SL
    stairs(10.4, -3.5-run, 0, z, 0, dark, 1.7, ochre, step=tread)
    for s_ in sides:                                             # a boom on each side, raised
        block(s_*6.2, 4.4, -.4, 1.1, .6, .6, ochre)
        beam((s_*6.2, 4.4, 1.), (s_*5.4, 4.4, 5.6), .14, .14, bone)
        with fine():
            for i in range(4):
                t = .15+i*.22
                box(s_*(6.2-.8*t), 4.4, 1+4.6*t, .2, .2, .5, red)
    point('post.0', -10.4, 2.2, z)
    point('post.1', 10.4, 2.2, z)
    point('roof', 0, 0, z)
    point('door', 10.4, -4.4-run, turn=180)


# ---- Cinder Cut --------------------------------------------------------------------------------------

@piece('Crusher: a white chute that falls from a tall head house, silos behind, a working hall before it')
def crusher():
    w, y0, y1, h = 15., 2., 18.4, 7.6
    footing(-w, y0, w, y1, conc, slabs)
    wall((w, y1-.2), (-w, y1-.2), 0, h, cream, pale, [bay(-8.6, shutter=ochre), door(-1.6), window(4.6, 5, 1.5, pane=lit, bars=3), door(11)])
    wall((-w, y0+.2), (w, y0+.2), 0, h, cream, pale, [door(-12), door(11.4)])
    wall((w-.2, y0), (w-.2, y1), 0, h, cream, pale, [door(-4.6), raised(window(3, 5, 1.5), 3)])
    wall((-w+.2, y1), (-w+.2, y0), 0, h, cream, pale, [raised(window(-2, 6, 1.5, pane=lit, bars=3), 2.6)])
    skirt(-w, y0, w, y1, .9, conc, gaps=[('n', 5.2, 15), ('n', .2, 3), ('n', -12.4, -9.6), ('s', -13.4, -10.6), ('s', 10, 12.8), ('e', 4.2, 7)])
    ribs((w, y1), (-w, y1), 1, h, 3.75, rust, skip=[(2, 10.4), (11.5, 15), (16, 23.6), (24.6, 27.6)])
    top = h+.3
    slab(-w-.4, y0-.2, w+.4, y1+.4, top, slabs, .4, pale, iron, holes=[(-6.6, 3.2, -1.6, 5.2)])
    parapet(-w-.4, y0-.2, w+.4, y1+.4, top, cream, .9, cap=iron, gaps=[('s', -15.4, 15.4)])
    stairs(-6.6+(top-.08)/SL, 4.2, .08, top, -90, dark, 1.6, ochre, step=tread)
    rail([(-6.6, 5.3), (-1.5, 5.3), (-1.5, 3.1)], top, ochre)
    for i in range(4):                                           # red gables of steel along the front
        a = -w+.6+i*(2*w-1.2)/4
        b = a+(2*w-1.2)/4
        for q in (a, b):
            beam((q, y1+.7, h-1.8), ((a+b)/2, y1+.6, h+1.6), .55, .4, red)
        solid((a+b)/2, y1+.65, h-.2, b-a, .5, 1.6)
    beam((-w, y1+.7, h-1.9), (w, y1+.7, h-1.9), .5, .4, red)
    box(-1., y1+1., h-.2, 8.4, .16, 1.7, cream)
    letters('CINDER CUT', -1., y1+1.1, h-.2, 1.3, 0, rust)
    # The head house.
    block(7, -6, -1, 5.6, 12.4, 14, conc)
    block(7, -6, 5.6, 22, 11, 12.4, cream)
    for z in (5.6, 11, 16.4, 21.8):
        box(7, -6, z, 11.5, 12.9, .5, iron)
    ribs((12.5, .2), (1.5, .2), 8.4, 21.8, 2.75, roof)
    ribs((12.5, -12.2), (12.5, .2), 8.4, 21.8, 3.1, roof)
    for z in (12.4, 17.6):
        lights((12.5, .2), (1.5, .2), z, 1.5, 3, 1.8, seed=z)
        lights((12.52, -12.2), (12.52, .2), z, 1.5, 2, 1.8, seed=z+1)
    block(8.4, -7.2, 22, 27, 7, 8, dark)
    lights((11.9, -3.18), (4.9, -3.18), 23.4, 1.6, 3, 1.6)
    lights((11.92, -11.2), (11.92, -3.2), 23.4, 1.6, 3, 1.6)
    tier(8.4, -7.2, 27, 28, 7.8, 8.8, 5, 6, roof, hard=False)
    mast(10.6, -9.6, 28, 4)
    chimney(14, -14.6, -1, 25, .95, rust, 4)
    # The chute: from the head down over the yard, on a red truss.
    lo, hi = Vector((-14.6, -6, 6.2)), Vector((1.6, -6, 18.))
    a = math.degrees(math.atan2(hi.z-lo.z, hi.x-lo.x))
    long = (hi-lo).length
    m = (lo+hi)/2
    box(*m, long, 8.4, 3.8, cream, roll=-a, hard=True)
    up = Vector((-math.sin(math.radians(a)), 0, math.cos(math.radians(a))))
    along_ = (hi-lo).normalized()
    for q in range(7):                                           # its ribs, and a red edge
        p = lo+along_*(long*q/6)
        with (fine() if q % 2 else contextlib.nullcontext()):
            box(*p, .26, 8.7, 4.1, roof, roll=-a)
    for y in (-10.3, -1.7):
        for k in (-1.95, 1.95):
            p = m+up*k
            box(p.x, y, p.z, long+.4, .3, .4, iron, roll=-a)
        for f in (.2, .5, .8):
            p = lo+along_*(long*f)
            beam((p.x, y, -.6), (p.x, y, p.z-2.2), .6, .6, red)
            solid(p.x, y, (p.z-2.6)/2, .7, .7, p.z-2)
            block(p.x, y, -.8, .5, 1.3, 1.3, conc)
        q0, q1, q2 = (lo+along_*(long*f) for f in (.2, .5, .8))
        twin((q0.x, y, 1), (q1.x, y, q1.z-2.8), .8, .24, .24, red)
        twin((q1.x, y, 1.4), (q2.x, y, q2.z-3), .8, .24, .24, red)
    tier(-15.6, -6, 2.2, 6, 1.6, 2.4, 5, 7.6, rust)              # what does not pass falls into a skip
    block(-15.6, -6, 0, 1.3, 3, 4.2, ochre)
    heap(-15.6, -6, 1.1, 1.4, 1., copper, 81, 8)
    for i, (down, speed) in enumerate(((1.5, 190), (1.7, 240), (1.6, 215))):         # at rest it lies in the skip
        with fk.moving('step', 'z', down, 0, 0, -speed, work=True):
            for j in range(3):
                box(-15.6+(i-1)*.42, -6.5+j*.5, .5+j*.3, .24, .2, .18, (copper, earth)[j % 2], i*50+j*30, 20)
    # Silos, pipes, the belt that leaves for the bins.
    for i, x in enumerate((-12.4, -6.6, -.8)):
        k = 15.6+i*1.2
        lathe(x, -15.4, [(2.6, -1), (2.6, k), (1.2, k+1.6), (0, k+1.7)], (roof, cream, roof)[i], 18, True)
        fk.disc_solid(x, -15.4, 2.6, -1, k, 8)
        for z in (3, 8, 13):
            lathe(x, -15.4, [(2.62, z), (2.74, z), (2.74, z+.4), (2.62, z+.4)], iron, 18, False)
    beam((-12.4, -15.4, 17.6), (1.6, -11, 20.4), 1., 1., dark)
    pipe([(11, -12.4, 14), (11, -15, 14), (11, -15, .2)], .5, ochre, 10)
    place(lambda: kit._belt(12, 15.2, 6.2, 6.2), 0, 0, small=False)
    # Indoors: the jaws under the hopper, its flywheels, stock.
    block(-9.6, 11.4, .08, 1.1, 5, 4, conc)
    tier(-9.6, 11.4, 1.1, 3.4, 3.4, 2.6, 4, 3, dark)
    tier(-9.6, 11.4, 3.4, 5.4, 2, 2, 4.6, 4, ochre, hard=False)
    for s_ in sides:
        with fk.moving('turn', 'x', -9.6, 11.4, 2.2, 150, work=True):
            fk.sk.tube([(-9.6+s_*2.1, 11.4, 2.2), (-9.6+s_*2.6, 11.4, 2.2)], 1.3, rust, 18)
            for i in range(3):
                box(-9.6+s_*2.62, 11.4, 2.2, .06, .3, 2.4, ochre, tilt=i*60)
    heap(-9.6, 15, .08, 1.2, .7, copper, 82, 8)
    shelf(8.4, 3.2, .08, 3.4, 0, 2.8, seed=171)
    shelf(14, 14.4, .08, 4, 90, 2.8, seed=172)
    bench_(-2.4, 16.6, .08, 3.4, 0, 173)
    crate(13.6, 4., .08, 1.3)
    glow(h-.2, (-9, 8), (8.6, 12), (0, 11), (8, 6), drop=.6)
    lantern(3, y1, 3.6)
    lantern(-9.4, y1, 3.6)
    unit(-12, 12, top, 2.6, 2, 1.4)
    unit(10, 14, top, 3, 2.2, 1.5)
    unit(2, 9, top, 2.4, 2, 1.3)
    point('bay', 8.6, 13.4)
    point('door', 1.6, y1+1.5)
    point('door', -11, y1+1.5)
    point('door', -12, y0-.8, turn=180)
    point('door', w+.8, 5.6, turn=90)
    point('stock.0', 8.4, 4.8)
    point('stock.1', 12.6, 14.4)
    point('work.0', -6.4, 11.4, 0, -90)
    point('work.1', -2.4, 15.2, 0, 0)
    point('post.0', -8, 17, top)
    point('roof', 4, 12, top)


@piece('Ore bays: four concrete bays of sorted ore, the belt along their back')
def orebays():
    ores = (copper, earth, ore, slag)
    block(0, -6.4, -1, 5.6, 37, .8, conc)
    for i in range(5):
        x = -18+9*i
        shape([(x+k*.45, a, b) for k in sides for a, b in ((-6, -1), (6.6, -1), (6.6, 1.5), (4.6, 2.2), (-6, 5.6))],
              [tuple(range(5)), tuple(range(5, 10))]+[(j, (j+1) % 5, (j+1) % 5+5, j+5) for j in range(5)], conc)
        for a, b, z in ((-6, -2, 4.6), (-2, 2, 3.2), (2, 6.6, 1.9)):
            solid(x, (a+b)/2, z/2-.2, .9, b-a, z+.4)
        box(x, 6.68, .8, .7, .1, 1.4, ochre)
        beam((x, -8.6, -.6), (x, -6.9, 4.4), .7, .6, conc)       # buttresses behind
    for i in range(4):
        x = -13.5+9*i
        c = ores[i]
        heap(x, -2.6, 0, 4.4, 4.3-.5*(i % 3), c, 90+i, 13)
        heap(x+(1.6, -1.8, 1.2, -1.2)[i], 1.6, 0, 2.7, 1.7, c, 95+i, 10)
        for w, y, z in ((7, -3, 1.4), (4.6, -3.2, 2.8), (3.4, 1.4, .9)):
            solid(x, y, z/2, w, w*.8, z)
        tier(x, -7.4, 5.2, 6.4, 1., 1.6, 1.8, 2.2, rust)         # the spout over the wall
        box(x, -5.7, 5.2, 1.4, 1.8, .2, rust, tilt=-28)
        box(x, -5.94, 4.4, 2.4, .1, 1.3, cream)
        letters(str(i+1), x, -5.86, 4.4, 1.2, 0, rust)
        for k, (down, speed) in enumerate(((3.4, 330), (3.7, 415), (3.55, 370))):    # what comes off the belt; at rest it lies in the heap
            with fk.moving('step', 'z', down, 0, 0, -speed-7*i, work=True):
                for j in range(3):
                    q = (3*k+j)*2.4+i
                    box(x+.45*math.cos(q), -4.7+.2*math.sin(q), .5+j*.45, .26, .22, .22, c, j*40, 20)
        for k in range(3):
            face([(x-3.4+k*3, 7.6, .03), (x-2.6+k*3, 7.6, .03), (x-2.+k*3, 9, .03), (x-2.8+k*3, 9, .03)], ochre, (0, 0, 1))
    place(lambda: kit._belt(-20.2, 20.2, 6.2, 6.2), 0, -9, small=False)
    for x in (-18, -6, 6, 18):
        for q in sides:
            beam((x, -9+q*2.4, -.8), (x, -9+q*1.4, 5.8), .4, .4, iron, hard=True)
            block(x, -9+q*2.4, -.8, .5, 1., 1., conc)
        twin((x, -11, .8), (x, -7.6, 5.6), .5, .18, .18)
    rail([(-18, -6.4), (18, -6.4)], 5.6, ochre, hard=False)
    litter(-18, 18, 5, 10, 0, 91, 30, (copper, earth, ore), (.1, .34))
    for i in range(4):
        point(f'stock.{i}', -13.5+9*i, 8.4, turn=180)
    point('work.0', -4.5, 9.4, turn=180)


@piece('Scale house: weighed ore below, a long glazed room above that looks over road and belt')
def scalehall():
    w, d, h = 14., 7., 4.9
    footing(-w, -d, w, d, conc, slabs)
    wall((w, d-.2), (-w, d-.2), 0, h, conc, pale, [bay(-9, shutter=rust), door(-1.6), window(4.4, 4, 1.3), door(10.6)])
    wall((-w, -d+.2), (w, -d+.2), 0, h, conc, pale, [door(-10), window(-4.4, 4, 1.3), door(3.4), window(9.4, 4, 1.3)])
    wall((w-.2, -d), (w-.2, d), 0, h, conc, pale, [door(-4)])
    wall((-w+.2, d), (-w+.2, -d), 0, h, conc, pale, [window(-1.6, 4, 1.3), door(4)])
    f = h+.3
    slab(-w-.3, -d-.3, w+.3, d+1.8, f, slabs, .35, pale, iron, holes=[(-3.4, -6.4, 2.6, -4.4)])
    # Up: from the hall through the floor onto the terrace, from outside at the end.
    stairs(-3.4+(f-.08)/SL, -5.4, .08, f, -90, dark, 1.6, ochre, step=tread)
    rail([(-3.4, -4.3), (2.7, -4.3), (2.7, -6.5)], f, ochre)
    slab(-w-2.6, -5.6, -w-.3, -3.4, f, tread, .2, dark)
    stairs(-w-1.7, -3.4+f/SL, 0, f, 180, dark, 1.6, ochre, step=tread)
    rail([(-w-2.55, -3.5), (-w-2.55, -5.55), (-w-.4, -5.55)], f, ochre)
    beam((-w-2.4, -5.4, -.5), (-w-2.4, -5.4, f-.2), .2, .2, iron, hard=True)
    parapet(-w-.3, -d-.3, w+.3, d+1.8, f, conc, 1., cap=iron, gaps=[('w', -5.6, -3.4), ('w', -.6, d+1.8), ('e', -.6, d+1.8), ('n', -w-.3, w+.3)])
    # The room above: glass on every side, a roof that rises to the belt.
    y0, y1, a = -.6, d+1.6, 3.
    wall((w, y1-.15), (-w, y1-.15), f, a, pitch, pale, [window(-w+2.5+4.6*i, 3.9, 1.7, .8, bars=2) for i in range(6)], .3)
    wall((-w, y0+.15), (w, y0+.15), f, a, pitch, pale, [door(-8), window(-2.4, 3.6, 1.5, .9), window(3, 3.6, 1.5, .9), door(9)], .3)
    wall((w-.15, y0), (w-.15, y1), f, a, pitch, pale, [window(.4, 5, 1.7, .8, bars=2)], .3)
    wall((-w+.15, y1), (-w+.15, y0), f, a, pitch, pale, [window(-.4, 5, 1.7, .8, bars=2)], .3)
    rise = math.degrees(math.atan2(1.7, y1-y0))
    for s_ in sides:
        for n in sides:
            x = s_*(w-.15)+n*.15
            face([(x, y1, f+a), (x, y0, f+a), (x, y0, f+a+1.75)], pitch, (n, 0, 0))
    box(0, y0+.15, f+a+.9, 2*w, .3, 1.8, pitch)
    lights((-w, y0), (w, y0), f+a+.4, 1., 8, 2.6)
    long = math.hypot(1.7, y1-y0)+1.6
    box(0, (y0+y1)/2, f+a+1.02, 2*w+1.4, long, .26, roof, tilt=-rise, hard=True)
    with fine():
        for i in range(15):
            box(-w-.4+i*(2*w+.8)/14, (y0+y1)/2, f+a+1.2, .09, long, .12, roof, tilt=-rise)
    beam((-w-.7, y1+.7, f+a-.05), (w+.7, y1+.7, f+a-.05), .3, .36, iron)
    for i in range(7):                                           # red knees carry the front over the pavement
        x = -w+.4+i*(2*w-.8)/6
        beam((x, d-.1, h-1.6), (x, d+1.7, f-.1), .32, .36, red)
    box(4.4, y1+.06, f+.42, 6, .12, .7, cream)
    letters('SCALE HOUSE', 4.4, y1+.14, f+.42, .62, 0, rust)
    # Indoors: the beam of the scale, sacks and trays, the desks above.
    block(0, 1.6, .08, .5, 4.6, 3.2, tread)
    for s_ in sides:
        block(s_*2.6, 1.6, .08, 2.6, .5, .7, iron)
    beam((-2.6, 1.6, 2.6), (2.6, 1.6, 2.6), .4, .5, ochre)
    lathe(0, 1.96, [(.6, 2.3), (.6, 2.9)], cream, 14, False)
    crate(-.8, 1.6, .5, 1.)
    crate(.7, 1.8, .5, .9, rust, 12)
    for i, x in enumerate((-12.4, 7.4)):
        shelf(x, -5.8, .08, 2.8, 0, 2.6, seed=175+i)
    bench_(-7, 5.6, .08, 3.4, 0, 177)
    crate(12.6, -1, .08, 1.2)
    for i in range(4):                                           # desks along the glass
        x = -10+6.6*i
        block(x, 6.8, f, f+.78, 3.2, .9, wood)
        with fine():
            for k in sides:
                box(x+k*.7, 7, f+1.05, .9, .08, .5, ink)
                box(x+k*.7, 6.95, f+1.05, .8, .02, .4, lit)
    block(0, 1.6, f, f+1.9, 5, .6, leafy)
    glow(h-.1, (-7, 1), (6, 0), (0, 4), drop=.4, w=1.8)
    glow(f+a+.6, (-8, 4), (0, 4), (8, 4), drop=.6)
    lantern(3.2, d, 3.4)
    lantern(-9.2, d, 3.4)
    lantern(-8.6, -d, 3.4, 180)
    lantern(4.8, -d, 3.4, 180)
    point('bay', 9, 2.6)
    point('door', 1.6, d+.8)
    point('door', -10.6, d+.8)
    point('door', -10, -d-.8, turn=180)
    point('door', 3.4, -d-.8, turn=180)
    point('door', w+.8, -4, turn=90)
    point('capture', 0, -1.6)
    point('stock.0', 7.4, -4.4)
    point('stock.1', -12.4, -4.4)
    point('work.0', -7, 4.2)
    point('work.1', -3.4, 5.6, f)
    point('work.2', 9.8, 5.6, f)
    point('post.0', -6, -6.2, f, 180)
    point('post.1', 8, -6.2, f, 180)
    point('roof', -10, -4, f)


@piece('Sorting hall: three glazed red gables, a lantern along the ridge, picking belts under it')
def sorthall():
    w, d, e, r = 26., 13., 6.4, 12.
    footing(-w, -d, w, d, conc, slabs)
    wall((w, d-.2), (-w, d-.2), 0, e, pitch, pale, [door(-23.6), bay(-16), window(-8, 5, 2.6, 1., pane=lit, bars=4), bay(0), window(8, 5, 2.6, 1., pane=lit, bars=4), bay(16), door(23.6)])
    wall((-w, -d+.2), (w, -d+.2), 0, e, pitch, pale, [door(-20), window(-11, 8, 1.4, 2), door(-2), raised(door(8), 3.4), window(16, 8, 1.4, 2)])
    for s_ in sides:
        x = s_*(w-.2)
        a, b = ((x, -d), (x, d)) if s_ > 0 else ((x, d), (x, -d))
        wall(a, b, 0, e, pitch, pale, [door(-s_*5), raised(window(s_*4, 6, 1.4), 2)])
        for n in sides:
            face([(x+n*.2, -d, e), (x+n*.2, d, e), (x+n*.2, 0, r)], (cream if n == s_ else pale), (n, 0, 0))
        for k in range(4):
            solid(x, 0, e+(k+.5)*(r-e)/4, .4, 2*d*(1-(k+.5)/4), (r-e)/4)
        for n in sides:
            beam((x+s_*.4, n*d*1.02, e-.1), (x+s_*.4, 0, r+.1), .4, .6, iron)
        beam((x+s_*.4, 0, e), (x+s_*.4, 0, r), .4, .4, iron)
        beam((x+s_*.4, -d, e), (x+s_*.4, d, e), .4, .5, iron)
        for n in sides:
            twin((x+s_*.4, n*6.4, e+.2), (x+s_*.4, n*1., r-1), .8, .24, .24, iron)
    skirt(-w, -d, w, d, .9, conc, gaps=[('n', -25.2, -22), ('n', 22, 25.2), *(('n', x-3, x+3) for x in (-16, 0, 16)), ('s', -21.4, -18.6), ('s', -3.4, -.6), ('e', -6.4, -3.6), ('w', -6.4, -3.6)])
    ang, long = math.degrees(math.atan2(r-e, d)), math.hypot(r-e, d)
    for s_ in sides:                                             # the great roof, a gap for the lantern along its ridge
        f0 = .84
        m = Vector((0, s_*d*(1-f0/2)+s_*.4, e+(r-e)*f0/2-.05))
        box(*m, 2*w+1.6, long*f0+1.1, .28, dark, tilt=-s_*ang)
        solid(0, m.y, m.z, 2*w, long*f0+.8, .28, tilt=-s_*ang)
        with fine():
            for i in range(27):
                box(-w-.6+i*(2*w+1.2)/26, m.y, m.z+.2, .1, long*f0+1.1, .12, roof, tilt=-s_*ang)
        lights((s_*w, s_*2.06), (-s_*w, s_*2.06), r-1.1, 1.5, 13, 3.6, cols=3)
        box(0, s_*2, r-1.3, 2*w, .3, .5, iron)
    box(0, 0, r+.75, 2*w+1., 5.2, .3, roof, hard=True)
    for s_ in sides:
        box(s_*(w-.1), 0, r-.3, .3, 4, 2., cream)
    for g in (-16, 0, 16):                                       # the three gables
        p, q = 5.6, 11.4
        ga, gl = math.degrees(math.atan2(q-e, p)), math.hypot(q-e, p)
        for s_ in sides:
            box(g+s_*p/2, 7.6, (e+q)/2+.1, gl+.5, 13.4, .26, roof, roll=s_*ga)
            solid(g+s_*p/2, 9., (e+q)/2+.1, gl, 10, .26, roll=s_*ga)
            beam((g+s_*(p+.3), d+1.1, e-.2), (g, d+1.1, q+.1), .5, .7, iron)
            beam((g+s_*p*.5, d+.2, e+.2), (g+s_*p*.5, d+.2, (e+q)/2), .22, .3, iron)
            beam((g+s_*(p-.2), d+.9, 0), (g+s_*(p-.2), d+.9, e), .6, .6, iron)
            solid(g+s_*(p-.2), d+.9, e/2, .7, .7, e)
            block(g+s_*(p-.2), d+.9, -.8, .8, 1.2, 1.2, conc)
        face([(g-p+.4, d+.08, e), (g+p-.4, d+.08, e), (g, d+.08, q-.4)], lit, (0, 1, 0))
        face([(g-p+.4, d-.1, e), (g+p-.4, d-.1, e), (g, d-.1, q-.4)], lit, (0, -1, 0))
        solid(g, d, e+1.3, 6, .3, 2.6)
        beam((g, d+.2, e), (g, d+.2, q), .22, .3, iron)
        beam((g-p, d+.4, e-.1), (g+p, d+.4, e-.1), .4, .6, iron)
        beam((g-p*.55, d+.2, e+2.1), (g+p*.55, d+.2, e+2.1), .16, .3, iron)
        box(g, d+1.2, e+1.1, 2.2, .1, 1.5, cream)
        letters('CBA'[(g+16)//16], g, d+1.27, e+1.1, 1.4, 0, rust)
        lantern(g+3.4, d+.2, 5.4)
    # Two picking belts, the platform along the back, chutes from it.
    for y in (-6.1, -.9):
        block(-2, y, .5, 1., 34, 1.6, dark)
        for i in range(8):
            x = -17+i*4.4
            block(x, y, .08, .5, .4, 1.4, iron, hard=False)
            with fine():
                box(x+2.6, y+1.1, .7, 1.1, .5, 1.1, (ochre, rust, leafy)[i % 3])
        with fk.moving('step', 'x', 4.4, 0, 0, 45, work=True):   # out of the one mouth, into the other
            for i in range(8):
                heap(-20.4+4.4*i, y, .98, .62, .34, (copper, ore)[y > -3], 100, 7)
                heap(-18.2+4.4*i, y+.1, .98, .44, .22, earth, 101, 7)
        tier(-19.6, y, 1., 3.4, 1.4, 1.6, 2.8, 2.8, rust)
        tier(14.2, y, 1., 2.3, 1.6, 1.6, 2., 1.8, rust)
    f = 3.4
    slab(-12, -12.6, 14, -9.4, f, tread, .2, dark, iron)
    rail([(-11.9, -9.5), (13.9, -9.5), (13.9, -12.4)], f, ochre)
    stairs(-12-(f-.08)/SL, -11, .08, f, 90, dark, 1.6, ochre, step=tread)
    slab(6.8, -16.2, 9.2, -12.8, f, tread, .2, dark, iron)       # and a way out from it
    stairs(9.2+f/SL, -15.1, 0, f, -90, dark, 1.6, ochre, step=tread)
    rail([(9.15, -13.1), (9.15, -14.2)], f, ochre)
    rail([(6.85, -13.1), (6.85, -16.1), (9.2, -16.1)], f, ochre)
    for x, y in ((7, -16), (9, -16), (-11.8, -9.6), (-3, -9.6), (5, -9.6), (13.8, -9.6)):
        beam((x, y, 0), (x, y, f-.2), .22, .22, iron, hard=True)
    for i in range(3):
        block(-6+6*i, -12, f, f+1.1, 2.2, .8, (ochre, leafy, rust)[i])
    for x in (-13, 0, 13):                                       # the frame
        for y in ((-7.6, 8.6) if x else (-7.6,)):
            block(x, y, 0, e+2.6, .5, .5, iron)
        girder((x, -12.6, e), (x, 12.6, e), 1., 10, .28, iron)
    for i, x in enumerate((-23, 18, 23)):
        shelf(x, -11.6, .08, 4, 0, 3, seed=180+i)
    for i in range(5):
        crate(20.6+(i % 3)*1.5, -3+(i//3)*1.6, .08, 1.3, (wood, rust, wood, leafy, wood)[i], 4*i)
    bench_(23.6, 4.6, .08, 4, -90, 184)
    glow(e, (-16, 8), (0, 8), (16, 8), (-9, -4), (9, -4), (22, -6), (-22, -6), drop=.7)
    for x in (-16, 0, 16):
        point('bay', x, 9)
    for x in (-23.6, 23.6):
        point('door', x, d+.8)
    for x in (-20, -2):
        point('door', x, -d-.8, turn=180)
    point('door', w+.8, -5, turn=90)
    point('door', -w-.8, -5, turn=270)
    for i, x in enumerate((-23, 18, 23)):
        point(f'stock.{i}', x, -10)
    for i, (x, y, t) in enumerate(((-14, -4.3, 180), (-5, -4.3, 180), (4, -4.3, 180), (-10, -2.7, 0), (8, -2.7, 0))):
        point(f'work.{i}', x, y, 0, t)
    point('post.0', 10, -10.4, f)


def _cinder(two, m=1):
    """A house of black timber and cream boards, its gable to the street."""
    w, d = 4.2, 4.6
    h = 5.4 if two else 3.1
    z, p = .5, 3.
    footing(-w, -d, w, d, conc, wood)
    fk.block(0, d+1.4, -.6, z, 2*w+.4, 3.2, wood)
    wall((w, d-.15), (-w, d-.15), 0, h, cream, pale, [door(1.8), window(-1.7, 2.2, 1.3, 1., pane=lit, bars=2)], .3)
    wall((-w, -d+.15), (w, -d+.15), 0, h, cream, pale, [door(-2.4), window(1.6, 2, 1.2, 1.1)], .3)
    wall((w-.15, -d), (w-.15, d), 0, h, cream, pale, [window(-1, 2, 1.2, 1.1), window(2.4, 1.4, 1.2, 1.1, pane=lit, bars=1)], .3)
    wall((-w+.15, d), (-w+.15, -d), 0, h, cream, pale, [window(0, 2, 1.2, 1.1)], .3)
    if two:
        slab(-w, -d, w, d, 3., pale, .3, pale)
        lights((w, d+.01), (-w, d+.01), 3.5, 1.3, 2, 1.5, cols=2)
        lights((-w, -d-.01), (w, -d-.01), 3.5, 1.2, 2, 1.4, dim=.5, seed=4)
        lights((w+.01, -d), (w+.01, d), 3.5, 1.2, 2, 1.3, dim=.6, seed=5)
        solid(0, 0, (3+h)/2, 2*w-.6, 2*d-.6, h-3)
    for x in (-w, 0, w):                                         # timbers
        for y in (d, -d):
            if x or y > 0 and two or y < 0:
                box(x, y+math.copysign(.05, y), (h+(0 if x else 2.7))/2, .26, .2, h-(0 if x else 2.7), pitch)
    for y in (d, -d):
        box(0, y+math.copysign(.06, y), h-.1, 2*w+.3, .2, .3, pitch)
        if two:
            box(0, y+math.copysign(.06, y), 3., 2*w+.3, .2, .26, pitch)
    for s_ in sides:
        for y in (-d+.1, -1.6, 1.4, d-.1):
            box(s_*(w+.04), y, h/2, .16, .24, h, pitch)
    r = h+3.4
    ang, long = math.degrees(math.atan2(r-h, w)), math.hypot(r-h, w)+.9
    for y, n in ((d, 1), (-d, -1)):
        face([(-w, y, h), (w, y, h), (0, y, r)], cream, (0, n, 0))
        solid(0, y-n*.2, h+1, 2*w*.6, .3, 2)
        lights((n*1.3, y+n*.02), (-n*1.3, y+n*.02), h+.7, 1.1, 1, 1.1, cols=2)
        for s_ in sides:
            beam((s_*w*.62, y+n*.05, h), (s_*w*.1, y+n*.05, r-.6), .2, .2, pitch)
    for s_ in sides:
        q = s_*(w/2+.25)
        box(q, 0, (r+h)/2-.05, long, 2*d+1.4, .24, dark, roll=s_*ang, hard=True)
        for y in (-d-.7, d+.7):
            box(q, y, (r+h)/2-.08, long+.1, .16, .44, iron, roll=s_*ang)
        with fine():
            for i in range(10):
                box(q, -d-.4+i*(2*d+.8)/9, (r+h)/2+.1, long, .08, .1, roof, roll=s_*ang)
    box(0, 0, r+.12, .5, 2*d+1.5, .2, iron)
    block(m*2.4, -2.6, h, r+.6, .9, .9, soot, hard=False)
    tier(m*2.4, -2.6, r+.6, r+1.1, .7, .7, .5, .5, dark, hard=False)
    # The porch: posts, a red awning, planters, what they sit on.
    y1 = d+p-.2
    for x in (-w, -.6, w):
        beam((x, y1, z), (x, y1, 2.75), .16, .16, pitch, hard=True)
    cloth([(-w-.3, d, 3.2), (w+.3, d, 3.2), (w+.3, y1+.5, 2.62), (-w-.3, y1+.5, 2.62)], (sail, sail3, sail)[two], (0, 0, 1))
    with fine():
        for i in range(8):
            x0 = -w-.3+i*(2*w+.6)/8
            cloth([(x0, y1+.5, 2.62), (x0+(2*w+.6)/8, y1+.5, 2.62), (x0+(2*w+.6)/16, y1+.52, 2.3)], (sail, sail2)[i % 2], (0, 1, 0))
        rail([(-.5, y1), (w, y1)], z, pitch, .95, hard=False)
    solid(w/2-.2, y1, z+.5, w+.5, .1, 1)
    for x in (w-.8, .6):
        lathe(x, y1-.6, [(.34, z), (.44, z+.55)], wood, 10, False)
        solid(x, y1-.6, z+.3, .7, .7, .6)
        tuft(x, y1-.6, z+.5, .7, sage, 'bough', 3, int(x*10), .8)
        tuft(x, y1-.6, z+.5, .6, flame, 'lupin', 2, int(x*10)+1, .7)
    box(2.2, d+.8, z+.45, 1.7, .5, .08, wood)
    box(2.2, d+.56, z+.8, 1.7, .08, .5, wood)
    stairs(-1.8, d+3.+z/SL, 0, z, 180, pitch, 1.6, None, step=wood)
    lantern(-.8, d, 2.7)
    # Indoors.
    block(-2.8, -2, .08, .6, 1.4, 2.2, (sail, sail2)[two])
    block(1.8, 1.2, .08, .85, 1.6, 1., wood)
    block(3.4, -2.6, .08, 1., .8, 2., leafy)
    shelf(1., 3.9, .08, 1.8, 180, 2.1, seed=190+two)
    glow(2.9, (0, 0), drop=.3, w=1.2)
    point('door', -1.8, d+1.4, z)
    point('door', -2.4, -d-.8, turn=180)
    point('work.0', 1.8, 0, 0, 0)


@piece('Cinder house: one floor and a loft, black timber, a porch under red canvas')
def cinderhouse():
    _cinder(0)


@piece('Cinder house of two floors')
def cinderhouse2():
    _cinder(1, -1)


@piece('Hothouse: a vault of glass over three beds, open at both ends')
def glasshouse():
    w, d, k = 3.2, 6.6, 1.
    block(-w, 0, -.6, k, .3, 2*d, conc)
    block(w, 0, -.6, k, .3, 2*d, conc)
    n = 7
    arc = [(w*math.cos(math.pi*i/8), k+2.6*math.sin(math.pi*i/8)) for i in range(9)]
    for j in range(n+1):
        y = -d+2*d*j/n
        with (contextlib.nullcontext() if j in (0, n) else fine()):
            for (a, b), (c, e) in zip(arc, arc[1:]):
                beam((a, y, b), (c, y, e), .12, .12, bone if j not in (0, n) else red)
    for (a, b), (c, e) in zip(arc, arc[1:]):
        m = Vector(((a+c)/2, 0, (b+e)/2-k)).normalized()
        face([(a, -d, b), (a, d, b), (c, d, e), (c, -d, e)], hothouse, m)
    for a, b, e in ((-2.8, 1.9, .3), (2.8, 1.9, .3), (-1.9, 3., .3), (1.9, 3., .3)):
        solid(a, 0, b, .3 if abs(a) > 2 else 1.6, 2*d, 1.6 if abs(a) > 2 else .3)
    for i in (2, 4, 6):
        a, b = arc[i]
        beam((a, -d, b), (a, d, b), .1, .1, bone)
    for x in (-2.3, 2.3):
        block(x, 0, 0, .55, 1.1, 12, wood)
        box(x, 0, .57, .95, 11.8, .04, earth)
        for i in range(12):
            tuft(x, -5.6+i*1.02, .55, .9, (sage, straw)[i % 5 == 3], ('bough', 'reed')[i % 3 == 0], 2, i, .7)
    with fine():
        pipe([(0, -d, 3.3), (0, d, 3.3)], .06, dark, 6)
    point('work.0', 0, 1, 0, 90)


@piece('Garden beds of the row: earth between boards, canes, a water butt')
def beds():
    for i, x in enumerate((-3, 0, 3)):
        block(x, 0, -.2, .35, 1.7, 9, pitch)
        box(x, 0, .37, 1.5, 8.8, .04, earth)
        for j in range(8):
            tuft(x+(.3 if j % 2 else -.3), -3.9+j*1.1, .35, (.7, 1.3, .6)[i], (sage, sage, flame)[i], ('bough', 'reed', 'lupin')[i], 2, 10*i+j, .7)
    with fine():
        for j in range(5):
            beam((0, -4+j*2, .3), (0, -4+j*2, 2), .06, .06, wood)
        beam((0, -4, 1.9), (0, 4, 1.9), .05, .05, wood)
    lathe(4.6, -3.8, [(.5, 0), (.6, .6), (.5, 1.2)], dark, 12, False, hard=True)
    fk.sk.tube([(4.6, -3.8, 1.1), (4.6, -3.8, 1.14)], .46, water, 12)


@piece('Wheel loader: yellow, its bucket full')
def loader():
    for s_ in sides:
        for y in (1.7, -1.7):
            fk.sk.tube([(s_*.85, y, .85), (s_*1.5, y, .85)], .85, ink, 16)
            fk.sk.tube([(s_*1.5, y, .85), (s_*1.54, y, .85)], .42, ochre, 12)
    block(0, -2., .9, 2.3, 1.7, 2.6, ochre, hard=False)
    block(0, -.2, 1., 1.8, 1.8, 1.6, ochre, hard=False)
    block(0, -.3, 1.8, 3.5, 1.6, 1.6, dark, hard=False)
    for s_ in sides:
        box(s_*.81, -.3, 2.7, .04, 1.2, 1.2, glass)
        beam((s_*.7, .6, 1.9), (s_*.7, 3.1, 1.), .22, .4, ochre)
    box(0, .51, 2.7, 1.3, .04, 1.2, glass)
    box(0, -.3, 3.56, 1.8, 1.9, .14, ochre)
    block(0, 1.4, .7, 1.4, 1.2, 1.4, dark, hard=False)
    shape([(k*1.5, y, z) for k in sides for y, z in ((3., .2), (4.4, .25), (4.5, .4), (3.4, 1.5), (3., 1.3))],
          [tuple(range(5)), tuple(range(5, 10))]+[(j, (j+1) % 5, (j+1) % 5+5, j+5) for j in range(5)], dark)
    heap(0, 3.8, .7, 1.2, .8, copper, 85, 8, .6)
    with fine():
        pipe([(.5, -2.4, 2.3), (.5, -2.4, 3.2)], .09, dark, 7)
        box(0, -3.32, 1.6, 1.4, .06, .8, dark)
        for s_ in sides:
            box(s_*.5, .56, 3.44, .3, .1, .16, lamp)
    solid(0, -1, 1.5, 2.9, 5, 2.4)
    solid(0, -.3, 3, 1.7, 1.8, 1.2)
    solid(0, 3.4, .8, 3, 2.2, 1.4)


def _along(v, t):
    """The value of a row of values at t of 0 to 1, without corners."""
    k = min(len(v)-1.001, max(0, t*(len(v)-1)))
    i, f = int(k), k-int(k)
    return v[i]+(v[i+1]-v[i])*(f*f*(3-2*f))


def _slag(seed, w, low, high, back):
    """Two benches of black slag, tipped by many hands: `low` and `high` say how much of each there is along
    it (1: 3.8 m and 8.6 m), `back` how far its foot has crept away. 0 in `high`: only the lower one there."""
    rng = random.Random(seed)
    n = round(2*w/1.9)
    prof = [(.6, -3), (0, -.2), (-1.4, 3.4), (-1.8, 3.8), (-7.4, 4.1), (-8.2, 4.4), (-9.6, 8.), (-10.4, 8.4), (-17, 8.8), (-19.6, 4)]
    pts, tops = [], []
    for i in range(n+1):
        t, x = i/n, -w+2*w*i/n
        end = min(1., .22+min(i, n-i)*.3)                        # it runs out at both ends
        l, h, y0 = _along(low, t)*end*rng.uniform(.92, 1.08), _along(high, t)*end*rng.uniform(.9, 1.1), -_along(back, t)
        tops.append((x, y0, 3.8*l, 4.1*l+4.4*h))
        for j, (y, z) in enumerate(prof):
            up = z if z < 0 else z*l if j < 5 else 4.1*l+(z-4.1)*h if j < 9 else 4*(l+h)/2
            pts.append((x+(rng.uniform(-.5, .5) if 0 < i < n else 0), y+(y0 if j else y0*.6)+rng.uniform(-.55, .55), up+(rng.uniform(-.2, .2) if 2 < j < 9 else 0)))
    m = len(prof)
    for i in range(n):                                           # each face told which way it looks: the tops are no closed shell
        for j in range(m-1):
            q = [pts[k] for k in (i*m+j, (i+1)*m+j, (i+1)*m+j+1, i*m+j+1)]
            top = j in (3, 4, 7)
            for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):   # in threes: four are seldom in one plane
                face(t, ore if top and rng.random() < .16 else slag, (0, 0, 1) if top else (0, -1, .4) if j == 8 else (0, 1, .4))
    face(pts[:m], slag, (-1, 0, 0))
    face(pts[n*m:], slag, (1, 0, 0))
    for i in range(0, n-1, 2):                                   # its solids go up and down with it
        part = tops[i:i+3]
        x0, x1, y = part[0][0], part[-1][0], sum(q[1] for q in part)/len(part)
        for k, a, b in ((2, -1.2, -18.5), (3, -9.2, -17.5)):
            z = min(q[k] for q in part)-.1
            if z > (.5 if k == 2 else part[1][2]+.8):
                solid((x0+x1)/2, y+(a+b)/2, z/2-1, x1-x0, a-b, z+2)
    for i in range(round(w*.7)):                                 # what has come down
        a = rng.uniform(.4, 1.5)*rng.choice((.6, 1, 1))
        x = rng.uniform(-w+1, w-1)
        box(x, -_along(back, (x+w)/(2*w))*.6+rng.uniform(.5, 2.6), a*.25, a*1.3, a, a*.9, slag, rng.uniform(0, 90), rng.uniform(-15, 15), rng.uniform(-15, 15))
    litter(-w+1, w-1, -.6, 2.8, 0, seed, 24, (slag, ink, copper), (.12, .5))
    return lambda x: (-_along(back, (x+w)/(2*w))-2.6, 3.8*_along(low, (x+w)/(2*w)))


@piece('Slag bank: a high head and a tail that runs out, thirty-two metres')
def slagbank():
    foot = _slag(41, 16., (.7, 1.1, 1.05, .8, .7, .45), (.5, 1.25, 1.1, .55, .2, 0), (0, .6, 0, 1.4, 2.6, 3.4))
    with fine():
        for x in (-8.4, -5, -1):
            y, z = foot(x)
            beam((x, y, z-.6), (x+.1, y, z+1.1), .1, .1, ochre)


@piece('Slag bank, cut through on one side where the loaders eat it')
def slagbank2():
    _slag(57, 16., (.6, 1, .9, .35, .55, 1.05, .7), (.3, .8, .55, 0, .1, .95, .4), (1.2, 0, 1.6, 6.4, 3.4, .4, 1.6))


@piece('Slag cone, twenty metres: the newest tip, the highest')
def slagbank3():
    _slag(73, 10., (.5, 1.15, 1.35, 1.0, .55), (.2, 1.1, 1.75, .8, .1), (2.6, .6, 0, .9, 3))


@piece('Old slag, one low bench of twenty-six metres that has slumped')
def slagbank4():
    _slag(91, 13., (.4, .62, .5, .74, .6, .3), (0, .1, 0, .22, 0, 0), (2.4, .4, 1.8, 0, 1.2, 3))


# ---- Tongs -------------------------------------------------------------------------------------------

def wheel(x, y, z, r, w, turn=0., hub=red, n=22, lug=True):
    """A great tyre that stands: its axle along X, turned."""
    m = fk._turned(turn)
    o, d = Vector((x, y, z)), m @ Vector((1, 0, 0))
    f = m @ Vector((0, 1, 0))
    for q, k, c in ((w/2, 1., ink), (w/2+.02, .62, hub), (w/2+.05, .2, dark)):
        fk.sk.tube([o-d*q, o+d*q], r*k, c, n if k == 1. else 16)
    if lug:
        with fine():
            for i in range(n):
                a = math.tau*i/n
                p = o+f*math.cos(a)*r+Vector((0, 0, math.sin(a)*r))
                for s_ in sides:
                    v = d*s_*w*.27
                    box(*(p+v), w*.42, r*.1, r*.12, ink, turn, tilt=math.degrees(a)+90+8*s_)


@piece('Wheel gate: two red lattice towers beside the road and a great wheel hung between them')
def wheelgate():
    for s_ in sides:
        y = s_*9.6
        block(0, y, -1, .8, 4.4, 3.4, conc)
        for a in sides:
            for b in sides:
                beam((a*1.5, y+b*1.1, .8), (a*1.1, y+b*1.1, 13.4), .5, .5, iron)
        for z in (.9, 4.9, 8.9):
            for b in sides:
                beam((-1.4, y+b*1.1, z), (1.3, y+b*1.1, z+3.9), .26, .26, red)
                with fine():
                    beam((1.4, y+b*1.1, z), (-1.3, y+b*1.1, z+3.9), .26, .26, red)
            for a in sides:
                with fine():
                    beam((a*1.4, y-1.1, z), (a*1.3, y+1.1, z+3.9), .22, .22, red)
        solid(0, y, 6.8, 3.2, 2.6, 12.6)
        lantern(0, y-s_*1.2, 5.4, 180 if s_ > 0 else 0)
        block(0, y, 13.2, 14.4, 3.4, 3, ochre, hard=False)
    for a in sides:
        girder((a*1.2, -9.6, 14.2), (a*1.2, 9.6, 14.2), 2., 9, .5, red)
    solid(0, 0, 13.2, 3, 19, 2.4)
    for q in range(5):
        with fine():
            beam((-1.2, -8+4*q, 14.2), (1.2, -8+4*q, 14.2), .3, .3, iron)
    for s_ in sides:
        bar((0, s_*1.1, 12.2), (0, s_*.9, 9.8), .1, dark, 6)
    wheel(0, 0, 8.3, 2.5, 1.5)
    for s_ in sides:                                             # a mark in its hub that shows no owner
        for i in range(3):
            a, b = math.radians(90+120*i), math.radians(210+120*i)
            beam((s_*.85, 1.05*math.cos(a), 8.3+1.05*math.sin(a)), (s_*.85, 1.05*math.cos(b), 8.3+1.05*math.sin(b)), .14, .3, cream)
    solid(0, 0, 8.3, 1.6, 4.4, 4.4)
    for y in (-6, 0, 6):
        box(0, y, 12., .5, .5, .2, lamp)


@piece('Repair bay: a truck drives in at one end and out at the other, over a rack a fitter walks under')
def repairbay():
    w, d, e, h, k = 11., 15., 4.8, 8.2, 7.
    footing(-w, -d, w, d, conc, slabs)
    for s_, (a, b) in ((1, ((w, d-.2), (-w, d-.2))), (-1, ((-w, -d+.2), (w, -d+.2)))):
        wall(a, b, 0, 5.4, pitch, pale, [bay(-5.2, 5.8, 5.), bay(5.2, 5.8, 5.), ])
        y = s_*(d-.2)
        for n in sides:
            face([(-w, y+n*.2, 5.4), (w, y+n*.2, 5.4), (k, y+n*.2, h), (-k, y+n*.2, h)], cream if n == s_ else pale, (0, n, 0))
        solid(0, y, 6.7, 2*k+4, .4, 2.6)
        t = y+s_*.36                                             # the red triangles and the black arch
        for q in sides:
            beam((q*(w+.1), y+s_*.2, 0), (q*(w+.1), y+s_*.2, 5), .7, .7, dark)
            beam((q*(w+.1), y+s_*.2, 4.8), (q*k, y+s_*.2, h+.1), .7, .7, dark)
            beam((q*5.8, t, 5.6), (q*3.4, t, 7.8), .4, .3, red)
            beam((q*1., t, 5.6), (q*3.4, t, 7.8), .4, .3, red)
            solid(q*(w+.1), y+s_*.2, 2.5, .8, .8, 5)
        beam((-k, y+s_*.2, h+.1), (k, y+s_*.2, h+.1), .7, .6, dark)
        beam((-w, t, 5.5), (w, t, 5.5), .4, .4, red)
        block(0, y+s_*.5, 0, 1.1, 3., .8, ochre)
        lantern(0, y+s_*.3, 4.4, 0 if s_ > 0 else 180)
    wall((w-.2, -d), (w-.2, d), 0, e, cream, pale, [door(-10), window(-3, 5, 1.6, 1.2, pane=lit, bars=3), door(4), window(10, 4, 1.4)])
    wall((-w+.2, d), (-w+.2, -d), 0, e, cream, pale, [door(-10), window(-3, 5, 1.6, 1.2, pane=lit, bars=3), window(4, 4, 1.4), door(10)])
    skirt(-w, -d, w, d, .8, conc, gaps=[('n', -w, w), ('s', -w, w), ('e', -11.4, -8.6), ('e', 2.6, 5.4), ('w', -11.4, -8.6), ('w', 8.6, 11.4)])
    long, ang = math.hypot(w-k, h-e)+.5, math.degrees(math.atan2(h-e, w-k))
    for s_ in sides:                                             # shoulders with skylights, the flat top one can walk
        m = Vector((s_*(w+k)/2, 0, (e+h)/2+.12))
        box(*m, long, 2*d+.8, .28, roof, roll=s_*ang, hard=True)
        for y in (-10, -3.4, 3.4, 10):
            box(m.x, y, m.z+.17, long*.62, 3.2, .1, lit, roll=s_*ang)
        with fine():
            for i in range(10):
                box(m.x, -d+i*2*d/9, m.z+.2, long, .16, .14, dark, roll=s_*ang)
    slab(-k-.2, -d-.4, k+.2, d+.4, h+.3, slabs, .3, pale, dark)
    parapet(-k-.2, -d-.4, k+.2, d+.4, h+.3, cream, .9, cap=iron, gaps=[('e', -14, -11.6)])
    for x, y in ((-3, -6), (3, 1), (-3, 8)):
        unit(x, y, h+.3, 2.6, 2.2, 1.4)
    panels(3, 8, h+.3, 3, 1.6, 2.8, 16)
    top = h+.3
    slab(k+.2, -14., w+2.9, -11.6, top, tread, .2, dark, iron)
    stairs(w+1.9, -11.6+top/SL, 0, top, 180, dark, 1.6, ochre, step=tread)
    rail([(w+2.85, -11.7), (w+2.85, -13.95), (k+.3, -13.95)], top, ochre)
    rail([(k+.3, -11.65), (w+.9, -11.65)], top, ochre)
    for y in (-13.8, -11.8):
        beam((w+2.7, y, -.5), (w+2.7, y, top-.2), .24, .24, iron, hard=True)
    for y in (-9, -3, 3, 9):                                     # portal frames
        for q in sides:
            beam((q*(w-.6), y, 0), (q*(w-.6), y, e), .3, .4, iron)
            beam((q*(w-.6), y, e-.1), (q*k, y, h-.3), .3, .4, iron)
        with fine():
            beam((-k, y, h-.4), (k, y, h-.4), .3, .4, iron)
    # The rack: up, along, down; two plates on legs with a way between and below.
    z = 1.9
    for q in sides:
        x = 5.2+q*1.05
        slab(x-.5, -5, x+.5, 5, z, tread, .16, dark, ochre)
        for s_ in sides:
            run = 5.
            box(x, s_*(5+run/2), z/2-.07, 1., math.hypot(run, z), .16, tread, tilt=-s_*math.degrees(math.atan2(z, run)), hard=True)
        for y in (-4.7, 0, 4.7):
            block(x, y, .08, z-.16, .3, .3, ochre)
    for y in (-3, 1, 4):
        crate(8.4, y, .08, .8, rust, 8*y)
    for i, y in enumerate((-9, 9)):
        shelf(-9.9, y, .08, 4, 90, 3, seed=200+i)
    shelf(9.9, -2.4, .08, 4, -90, 3, seed=203)
    bench_(-9.4, 1, .08, 5, 90, 204)
    bench_(9.4, 9.4, .08, 3.4, -90, 205)
    engine(-1.2, -3.4, 1., 90, .7)
    block(-1.2, -3.4, .08, .7, 1.6, 1.6, ochre)
    p = Vector((-9.6, -4.4, 1.1))
    with fk.moving('turn', 'x', *p, 70, work=True):              # a wheel on the bench that tries it
        wheel(*p, 1., .7, 0, lug=False)
        for i in range(2):
            for s_ in sides:
                box(p.x+s_*.39, p.y, p.z, .05, .2, 1.5, bone, tilt=i*90)
    solid(-9.6, -4.4, 1, 1, 2, 2)
    girder((-5, -14, h-.4), (-5, 14, h-.4), .8, 10, .24, ochre)
    box(-5, 5, h-1.6, 1.1, 1., .8, ochre)
    with fine():
        bar((-5, 5, h-1.8), (-5, 5, 3.9), .04, ink, 4)
    glow(h-.1, (-4, -9), (4, -9), (-4, 0), (4, 0), (-4, 9), (4, 9), drop=.9)
    for x in (-5.2, 5.2):
        for y in (-12.6, 12.6):
            for q in sides:
                box(x+q*2.5, y, .1, .2, 4, .02, ochre)
    point('bay', -5.2, 8)
    point('bay', -5.2, -8, turn=180)
    point('door', w+.8, -10, turn=90)
    point('door', w+.8, 4, turn=90)
    point('door', -w-.8, 10, turn=270)
    point('door', -w-.8, -10, turn=270)
    point('capture', -5.2, 0)
    point('stock.0', -8.6, 9)
    point('stock.1', -8.6, -9)
    point('work.0', -7.8, 1, 0, -90)
    point('work.1', 7.8, 9.4, 0, 90)
    point('work.2', 5.2, 0, 0, 0)
    point('post.0', -4, 14.4, top)
    point('post.1', 4, -14.4, top, 180)
    point('roof', 0, 4, top)


@piece('Footbridge over a street, stairs down at both ends, red cloth hung from it')
def overwalk():
    z, k = 5.7, 8.
    slab(-k-2.2, -1.2, k+2.2, 1.2, z, tread, .24, dark, iron)
    for q in sides:
        s_ = q
        stairs(q*(k+1.2), s_*(1.2+z/SL), 0, z, 180 if s_ > 0 else 0, dark, 1.7, ochre, step=tread)
        rail([(q*(k+2.15), -s_*1.15), (q*(k+2.15), s_*1.1)], z, ochre)
        rail([(q*(k+.2), s_*1.15), (-q*(k+2.15), s_*1.15)], z, ochre)
        for y in (-1, 1):
            beam((q*(k+2), y, -.6), (q*(k+2), y, z-.2), .3, .3, iron, hard=True)
            beam((q*(k-.4), y, -.6), (q*(k-.4), y, z-.2), .3, .3, iron, hard=True)
        twin((q*(k-.4), 1.2, 3.6), (q*(k-3.4), 1.2, z-.4), .5, .16, .16, red)
        twin((q*(k-.4), -1.2, 3.6), (q*(k-3.4), -1.2, z-.4), .5, .16, .16, red)
    girder((-k, 1.24, z), (k, 1.24, z), .8, 8, .22, red)
    girder((-k, -1.24, z), (k, -1.24, z), .8, 8, .22, red)
    for x in (-4, 0, 4):
        box(x, 0, z-.32, 1.4, .3, .1, lamp)
    lathe(2.6, .7, [(.3, z), (.4, z+.5)], conc, 8, False)
    tuft(2.6, .7, z+.4, .8, sage, 'bough', 3, 3, .9)


@piece('Row of three gabled homes, white walls in black steel, cloth over their steps')
def rowhouse():
    w, d, h = 3.5, 4.8, 3.2
    footing(-3*w, -d, 3*w, d, conc, slabs)
    wall((3*w, d-.15), (-3*w, d-.15), 0, h, cream, pale, [o for i in (-1, 0, 1) for o in (door(7*i+1.4), window(7*i-1.4, 2., 1.3, 1., pane=lit if i else None, bars=1))], .3)
    wall((-3*w, -d+.15), (3*w, -d+.15), 0, h, cream, pale, [o for i in (-1, 0, 1) for o in (door(7*i-1.4), window(7*i+1.4, 1.8, 1.2, 1.1))], .3)
    wall((3*w-.15, -d), (3*w-.15, d), 0, h, cream, pale, [window(0, 2, 1.2, 1.1)], .3)
    wall((-3*w+.15, d), (-3*w+.15, -d), 0, h, cream, pale, [window(0, 2, 1.2, 1.1)], .3)
    r = h+2.3
    ang, long = math.degrees(math.atan2(r-h, w)), math.hypot(r-h, w)
    for i in (-1, 0, 1):
        g = i*2*w
        for s_ in sides:
            box(g+s_*w/2, 0, (h+r)/2+.12, long+.1, 2*d+.9, .24, (roof, dark)[i == 0], roll=s_*ang, hard=True)
            for y in (-d-.46, d+.46):
                box(g+s_*w/2, y, (h+r)/2+.05, long+.1, .16, .42, dark, roll=s_*ang)
        for y, n in ((d, 1), (-d, -1)):
            face([(g-w, y, h), (g+w, y, h), (g, y, r)], cream, (0, n, 0))
            solid(g, y-n*.2, h+.8, w, .3, 1.6)
        lights((g+.7, d+.02), (g-.7, d+.02), h+.5, .8, 1, 1.)
        box(g+1.4, 0, r-.9, 1.5, 3., .1, panel, roll=ang)
        x = g-1.4                                                # its step, its cloth
        block(x, d+1., -.5, .12, 2.6, 2., conc)
        cloth([(x-1.4, d, 2.9), (x+1.4, d, 2.9), (x+1.4, d+1.9, 2.45), (x-1.4, d+1.9, 2.45)], (sail, sail3, sail2)[i+1], (0, 0, 1))
        for q in (-1.3, 1.3):
            beam((x+q, d+1.85, 0), (x+q, d+1.85, 2.45), .09, .09, dark, hard=True)
        block(g+1.6, d+.5, -.2, .55, 2.2, .7, (rust, ochre, leafy)[i+1])
        for j in range(3):
            tuft(g+1+j*.6, d+.5, .5, .7, (sage, flame, sage)[(i+j) % 3], ('bough', 'lupin', 'bough')[(i+j) % 3], 2, 9*i+j, .8)
        lantern(x+1.05, d, 2.6)
        block(g-2.2, -2.4, .08, .6, 1.4, 2.2, (sail, sail2, sail3)[i+1])
        block(g+1.6, .4, .08, .85, 1.4, .9, wood)
        shelf(g+2.6, -1.6, .08, 1.8, 90, 2.1, seed=210+i)
        glow(h, (g, .6), drop=.35, w=1.2)
        point('door', x, d+.8)
    for x in (-w, w):
        block(x, 0, .08, h, .3, 2*d-.7, pale)
        beam((x, d+.1, 0), (x, d+.1, h), .24, .24, dark)
    for x in (-3*w, 3*w):
        for y in (-d, d):
            beam((x, y, 0), (x, y, h), .3, .3, dark)
    point('work.0', 1.6, -.6, 0, 0)


@piece('Tyres: a stack, two leaning, one flat with a jack in it')
def tyres():
    for i in range(3):
        lathe(-1.4, 0, [(.55, .6*i), (1.15, .6*i+.04), (1.25, .6*i+.3), (1.15, .6*i+.56), (.55, .6*i+.6)], ink, 16, False)
    fk.disc_solid(-1.4, 0, 1.2, 0, 1.8, 6)
    fk.sk.tube([(-1.4, 0, 1.79), (-1.4, 0, 1.82)], .56, dark, 14)
    wheel(1.1, -.3, 1.1, 1.1, .7, 80, ochre, lug=False)
    wheel(1.4, .8, 1.05, 1.1, .7, 74, rust, lug=False)
    solid(1.2, .2, 1.05, 2, 1.8, 2.1, -12)
    with fine():
        beam((2.6, -.8, 0), (2.6, -.8, .9), .12, .12, red)
        for i in range(3):
            a = math.tau*i/3
            beam((2.6+.35*math.cos(a), -.8+.35*math.sin(a), 0), (2.6, -.8, .7), .06, .06, red)


# ---- Rust Basin --------------------------------------------------------------------------------------

@piece('Pump hall: a black glass front in red Ms, tall stacks behind, yellow mains that leave for the ponds')
def pumphall():
    w, d, h, g = 21., 8.6, 7.4, 3.4
    footing(-w, -d, w, d, conc, slabs)
    wall((w, d-.2), (-w, d-.2), 0, g, conc, pale, [door(-17), window(-11.6, 5, 1.3), door(-6), window(0, 6, 1.3), door(6), window(11.6, 5, 1.3), door(17)])
    wall((-w, -d+.2), (w, -d+.2), 0, h, cream, pale, [door(-17.6), window(-8, 6, 1.4, 2.4, pane=lit, bars=3), door(0), window(8, 6, 1.4, 2.4, pane=lit, bars=3), door(17.6)])
    wall((w-.2, -d), (w-.2, d), 0, h, cream, pale, [bay(-2.6)])
    wall((-w+.2, d), (-w+.2, -d), 0, h, cream, pale, [bay(2.6)])
    # The front above: glass that leans back, Ms of red steel before it.
    y0, y1, z1 = d-.1, d-3.4, h+3.
    lean = math.degrees(math.atan2(y0-y1, z1-g))
    ln = math.hypot(y0-y1, z1-g)
    box(0, (y0+y1)/2, (g+z1)/2, 2*w-.4, .2, ln, glass, tilt=lean)
    solid(0, (y0+y1)/2, (g+z1)/2, 2*w-.4, .25, ln, tilt=lean)
    at = lambda x, t, o=.3: (x, y0+(y1-y0)*t+o*math.cos(math.radians(lean)), g+(z1-g)*t+o*math.sin(math.radians(lean)))
    with fine():
        for i in range(22):
            x = -w+.6+i*(2*w-1.2)/21
            beam(at(x, 0, .14), at(x, 1, .14), .1, .1, dark)
        for t in (.33, .66):
            beam(at(-w+.4, t, .14), at(w-.4, t, .14), .1, .1, dark)
    for i in range(6):                                           # lit rooms behind some panes
        x = -17.5+7*i
        with fine():
            face([at(x-1.5, .08, .16), at(x+1.5, .08, .16), at(x+1.5, .3, .16), at(x-1.5, .3, .16)], lit, (0, 1, .4))
    n = 4
    for i in range(n):
        a, b = -w+.6+i*(2*w-1.2)/n, -w+.6+(i+1)*(2*w-1.2)/n
        m = (a+b)/2
        beam(at(a, 0, .5), at(m, 1, .5), .7, .6, red)
        beam(at(b, 0, .5), at(m, 1, .5), .7, .6, red)
    for t in (0, 1):
        beam(at(-w-.3, t, .4), at(w+.3, t, .4), .6, .6, red)
    for s_ in sides:
        x = s_*(w-.2)
        for n_ in sides:
            face([(x+n_*.2, d, g), (x+n_*.2, d-.3, g), (x+n_*.2, y1, z1), (x+n_*.2, -d, z1), (x+n_*.2, -d, h)], cream if n_ == s_ else pale, (n_, 0, 0))
        solid(x, -1.6, h+1.4, .4, 13.6, 3)
        solid(x, 4, 5.4, .4, 4, 4.4)
    block(0, -d+.2, h, z1, 2*w, .4, cream)
    lights((-w, -d), (w, -d), h+.8, 1.3, 9, 3.4, cols=3, dim=.3, seed=22)
    slab(-w-.3, -d-.3, w+.3, y1+.3, z1+.2, slabs, .4, pale, iron)
    parapet(-w-.3, -d-.3, w+.3, y1+.3, z1+.2, cream, .9, cap=iron, gaps=[('w', -8.8, -6.4)])
    top = z1+.2
    slab(-w-2.6, -d-.2, -w-.3, -6.4, top, tread, .2, dark, iron)
    stairs(-w-1.6, -6.4+(top)/SL, 0, top, 180, dark, 1.6, ochre, step=tread)
    rail([(-w-2.55, -6.5), (-w-2.55, -d-.15), (-w-.3, -d-.15)], top, ochre)
    beam((-w-2.4, -d, -.5), (-w-2.4, -d, top-.2), .24, .24, iron, hard=True)
    for i, (x, k, r) in enumerate(((-14, 21, 1.5), (-10, 18, 1.5), (13, 20, 1.2))):
        chimney(x, -d-2.4, -1, k, r, dark if i < 2 else rust, 4)
    for x in (4, 7.6):
        flask(x, -d-2.6, 0, 1.7, 9, cream)
    # Three pumps, a gallery over them, the counter of what flows.
    for i, x in enumerate((-7, 0, 7)):
        block(x, -2.6, .08, .9, 5, 4.2, conc)
        lathe(x, -2.6, [(1.7, .9), (1.8, 1.6), (1.5, 2.2), (.9, 2.6), (.9, 4.4), (.4, 4.8)], (leafy, ochre, leafy)[i], 16, True)
        fk.disc_solid(x, -2.6, 1.7, .9, 4.6, 6)
        with fk.moving('turn', 'z', x, -2.6, 0, (150, -120, 135)[i], work=True):
            lathe(x, -2.6, [(.92, 3.7), (1.12, 3.7), (1.12, 3.95), (.92, 3.95)], rust, 16, False)
            for j in range(4):                                   # its flywheel, high enough to be seen from the gallery
                a = j*90
                box(x+1.*math.cos(math.radians(a)), -2.6+1.*math.sin(math.radians(a)), 3.84, .34, .3, .34, bone, a)
            box(x, -2.6, 4.84, 1.1, .2, .1, bone)
            box(x, -2.6, 4.84, .2, 1.1, .1, bone)
        pipe([(x, -1, 1.5), (x, 2.6, 1.5), (x, 2.6, .1)], .42, ochre, 12)
        solid(x, 1.6, .9, 1, 2.4, 1.8)
    f = 3.9
    slab(-w+.4, 4.4, w-.4, d-.6, f, tread, .2, dark, iron)
    slab(9.4, 2.6, 11.4, 4.4, f, tread, .2, dark, iron)
    rail([(-w+.5, 4.45), (9.45, 4.45), (9.45, 2.65), (11.4, 2.65)], f, ochre)
    rail([(11.4, 4.45), (w-.5, 4.45)], f, ochre)
    stairs(11.4+(f-.08)/SL, 3.5, .08, f, -90, dark, 1.6, ochre, step=tread)
    for x in (-14, -7, 0, 7, 14):
        beam((x, 4.6, 0), (x, 4.6, f-.2), .24, .24, iron, hard=True)
    for x in (-15, -5, 5):
        block(x, 6.4, f, f+1.1, 2.6, .8, leafy)
        with fine():
            box(x, 6., f+1.2, 2.2, .1, .5, lit, tilt=30)
    for i, x in enumerate((-16.4, 5.4)):
        shelf(x, -7.4, .08, 3.6, 0, 2.8, seed=220+i)
    for x in (-14, -5, 5, 14):
        girder((x, -8, z1-.2), (x, y1-.4, z1-.2), .8, 6, .26, iron)
    glow(z1-.2, (-14, -2), (-5, -2), (5, -2), (14, -2), drop=1.)
    # The mains: out of the wall, down over their blocks, on through mainbridge.
    for x in (-13.4, -9.6, 8.6, 12.4):
        pipe([(x, d-.4, 2.5), (x, d+3.4, 2.5), (x, d+5.2, 1.1), (x, d+8.6, 1.1)], .55, ochre, 12)
        block(x, d+2.6, -1, 1.9, 1.3, 1., conc)
        block(x, d+6.6, -1, .5, 1.5, 1.4, conc)
        solid(x, d+6.4, .9, 1.2, 5, 1.5)
        lathe(x, d+7, [(.75, 1.2), (.75, 1.9), (.2, 2.), (.2, 2.4), (.6, 2.45), (.6, 2.55)], rust, 12, False)
    for x in (17, -17, 6, -6):
        lantern(x+1.4, d, 3.)
    point('bay', 16.6, -2.6, turn=90)
    point('bay', -16.6, -2.6, turn=270)
    for x in (17, 6, -6, -17):
        point('door', x, d+.8)
    for x in (-17.6, 0, 17.6):
        point('door', x, -d-.8, turn=180)
    point('capture', 3.5, 2.6)
    point('stock.0', -16.4, -6)
    point('stock.1', 5.4, -6)
    point('work.0', -3.6, -1, 0, 90)
    point('work.1', -5, 5.4, f, 0)
    point('work.2', 3.6, -3, 0, 90)
    point('post.0', -9, 6.8, f, 0)
    point('post.1', 9, 6.8, f, 0)
    point('roof', 0, -3, top)


def _pond(c, shoal, seed, dry=0.):
    """Brine between bunds of salt and earth: shallow, one wades; the bunds are cover to crawl behind.
    c in the middle, shoal nearer the edge, then a crust of salt; dry: how far the crust has grown in."""
    rng = random.Random(seed)
    w, d = 12., 8.
    box(0, 0, .03, 2*w-1, 2*d-1, .06, brines[c])
    solid(0, 0, -.2, 2*w, 2*d, .5)
    n = 64
    for reach, rag, z, m in ((2.4+3*dry, 1.3, .066, brines[shoal]), (1.1+2.2*dry, .8, .074, salt)):
        edge, q = [], [rng.uniform(-1, 1) for _ in range(n)]
        q = [(q[i-1]+2*q[i]+q[(i+1) % n])/3 for i in range(n)]
        for i in range(n):                                       # round a rectangle with soft corners
            a = math.tau*i/n
            u, v = math.cos(a), math.sin(a)
            k = (abs(u)**5+abs(v)**5)**(-1/5)
            r = reach+rag*q[i]
            edge += [(k*u*(w-.4), k*v*(d-.4), z), (k*u*(w-.4-r), k*v*(d-.4-r), z)]
        corners = [(s_*(w-.4), t*(d-.4), z-.003) for s_ in sides for t in sides]
        shape(edge, [(2*i, 2*((i+1) % n), 2*((i+1) % n)+1, 2*i+1) for i in range(n)], m)
        for x, y, h in corners:                                  # behind the soft corners
            sx, sy = math.copysign(1, x), math.copysign(1, y)
            k = [(x, y, h), (x-3*sx, y, h), (x-1.6*sx, y-.9*sy, h), (x-.9*sx, y-1.6*sy, h), (x, y-3*sy, h)]
            face(k, m, (0, 0, 1))
    for s_ in sides:
        pts, n = [], 12
        for i in range(n+1):
            x = (w+1.1)*(2*i/n-1)
            q = rng.uniform(-.14, .14)
            pts += [(x, s_*d-1.1+q, -.1), (x, s_*d-.42+q, .72+rng.uniform(-.06, .06)), (x, s_*d+.42+q, .72+rng.uniform(-.06, .06)), (x, s_*d+1.1+q, -.1)]
        shape(pts, [(4*i+j, 4*i+4+j, 4*i+5+j, 4*i+1+j) for i in range(n) for j in range(3)], salt)
        solid(0, s_*d, .3, 2*w+1.6, 1.3, .8)
        pts, n = [], 8
        for i in range(n+1):
            y = -d+2*d*i/n
            q = rng.uniform(-.14, .14)
            pts += [(s_*w-1.1+q, y, -.1), (s_*w-.42+q, y, .72), (s_*w+.42+q, y, .72), (s_*w+1.1+q, y, -.1)]
        shape(pts, [(4*i+j, 4*i+1+j, 4*i+5+j, 4*i+4+j)[::-1] for i in range(n) for j in range(3)], salt)
        solid(s_*w, 0, .3, 1.3, 2*d, .8)
    for i in range(3+int(8*dry)):                                # a few crusts afloat
        x, y = rng.uniform(-w+4, w-4), rng.uniform(-d+4, d-4)
        r = rng.uniform(.4, 1.3)
        k = [(x+r*rng.uniform(.6, 1.2)*math.cos(math.tau*j/9), y+r*.6*rng.uniform(.6, 1.2)*math.sin(math.tau*j/9), .08+.003*i) for j in range(9)]
        face(k, (salt, brines[shoal])[i % 2], (0, 0, 1))
    block(w, 2, 0, 1.1, .3, 1.8, dark)                           # the gate to the next pond
    with fine():
        beam((w, 1.4, 1.1), (w, 1.4, 1.9), .08, .08, ochre)
        beam((w, 2.6, 1.1), (w, 2.6, 1.9), .08, .08, ochre)
        fk.sk.tube([(w-.04, 2, 1.8), (w+.04, 2, 1.8)], .32, ochre, 12)


@piece('Brine pond, grey green: twenty-four by sixteen metres between white bunds')
def pond():
    _pond('green', 'pale', 5)


@piece('Brine pond, brown red')
def pond2():
    _pond('rust', 'clay', 9, .15)


@piece('Brine pond, pale green, salt growing in from the edge')
def pond3():
    _pond('pale', 'dry', 13, .5)


@piece('Brine pond, olive')
def pond4():
    _pond('olive', 'pale', 17, .2)


@piece('Brine pond, clay, nearly dry')
def pond5():
    _pond('clay', 'dry', 21, .9)


@piece('Berm: a bank of earth and salt, higher than a man')
def berm():
    rng = random.Random(6)
    n, pts = 9, []
    for i in range(n+1):
        x = -8.4+16.8*i/n
        k = .3 if i in (0, n) else 1
        z = (2.5+rng.uniform(-.2, .25))*k
        q = rng.uniform(-.2, .2)
        pts += [(x, -2.9*(.6+.4*k)+q, -.8), (x, -1.7*k+q, z*.62), (x, -.55*k+q, z), (x, .55*k+q, z), (x, 1.8*k+q, z*.6), (x, 2.9*(.6+.4*k)+q, -.8)]
    face_ = [[(6*i+j, 6*i+6+j, 6*i+7+j, 6*i+1+j) for i in range(n)] for j in range(5)]
    shape(pts, [f for j in (0, 1, 3, 4) for f in face_[j]], earth)
    shape(pts, face_[2], salt)
    for w, h_ in ((4.4, .7), (3., 1.5), (1.6, 2.3)):
        solid(0, 0, h_/2-.2, 15, w, h_+.4)
    litter(-8, 8, 2, 3.4, 0, 6, 14, (earth, salt), (.12, .4))


@piece('Salt shed: a long roof on red frames over white heaps, open on both sides')
def saltshed():
    w, d, e, r = 15., 9., 5.6, 9.2
    footing(-w, -d, w, d, conc, conc)
    ang, long = math.degrees(math.atan2(r-e, d)), math.hypot(r-e, d)
    for s_ in sides:
        box(0, s_*(d/2+.3), (e+r)/2, 2*w+1.6, long+1.2, .24, (roof, cream)[s_ > 0], tilt=-s_*ang, hard=True)
        with fine():
            for i in range(16):
                box(-w-.6+i*(2*w+1.2)/15, s_*(d/2+.3), (e+r)/2+.18, .1, long+1.2, .12, roof, tilt=-s_*ang)
    box(0, 0, r+.2, 2*w+1.7, .7, .3, iron)
    for x in (-w+.4, -5, 5, w-.4):
        for s_ in sides:
            beam((x, s_*(d+.6), -.4), (x, s_*(d-.4), e+.1), .5, .7, red)
            solid(x, s_*d, e/2, .6, 1., e)
            beam((x, s_*(d-.4), e), (x, 0, r-.1), .36, .5, iron)
            block(x, s_*(d+.6), -1, .7, 1.2, 1.3, conc)
        beam((x, -d+.4, e), (x, d-.4, e), .3, .4, iron)
        beam((x, 0, e), (x, 0, r), .26, .26, iron)
    for x in (-w+.4, w-.4):
        for n in sides:
            face([(x+n*.12, -d, e), (x+n*.12, d, e), (x+n*.12, 0, r)], cream, (n, 0, 0))
    for x, y, q, k, i in ((-10.4, -1.9, 3.8, 3.6, 1), (-4.8, -2.2, 3.6, 3.3, 2), (9.4, -2, 4., 3.6, 3)):
        heap(x, y, .08, q, k, salt, 230+i, 14)
        for a, b in ((1.5, .9), (1., 2.), (.5, 3)):
            solid(x, y, b/2, q*a, q*a, b)
    for x in (-14.6, 14.6):
        block(x, -2, 0, 1.8, .4, 11, conc)
    block(0, -6.3, 0, 2.6, 25, .4, conc)                         # what the loader pushes against, and a way behind it
    heap(6.4, 4.6, .08, 1.2, .7, salt, 236, 9)
    place(kit.crates, 12.4, 5.4, .08, 20)
    shelf(-12.6, 6.6, .08, 3.4, 0, 2.6, seed=231)
    glow(e, (-8, 2), (0, 2), (8, 2), drop=.4)
    point('bay', 1, 2)
    point('door', -8, d+1)
    point('door', 0, -d-1, turn=180)
    point('door', 9, d+1)
    point('stock.0', -12.6, 5.2)
    point('work.0', -4, 2.6, 0, 180)


@piece('Header tanks: two orange tanks and a white ball, a stair round to a walk between them')
def headertank():
    block(0, 0, -1, .6, 24, 13, conc)
    for i, x in enumerate((-6, 5.6)):
        r, z = 5., 8.6+i*.8
        lathe(x, 0, [(r, .6), (r, z), (r-.6, z+.5), (0, z+1.1)], tankred, 28, True)
        fk.disc_solid(x, 0, r, .6, z+.6, 8)
        for q in (2.6, 5.2, z-.4):
            lathe(x, 0, [(r+.02, q), (r+.14, q), (r+.14, q+.24), (r+.02, q+.24)], rust, 28, False)
        with fine():
            for j in range(18):
                a = math.tau*j/18
                b = math.tau*(j+1)/18
                p, q = Vector((x+(r-.3)*math.cos(a), (r-.3)*math.sin(a), z+.2)), Vector((x+(r-.3)*math.cos(b), (r-.3)*math.sin(b), z+.2))
                beam(p, p+Vector((0, 0, 1.1)), .07, .07, ochre)
                beam(p+Vector((0, 0, 1.1)), q+Vector((0, 0, 1.1)), .07, .07, ochre)
            for j in range(14):
                box(x-r-.2, 1.6, 1.2+j*.55, .06, .6, .06, ochre)
            for k in (1.3, 1.9):
                beam((x-r-.2, k, .6), (x-r-.2, k, z+1), .07, .07, ochre)
    pipe([(-6, 5, 1.6), (-6, 6.1, 1.6), (5.6, 6.1, 1.6), (5.6, 5, 1.6)], .4, ochre, 12)
    pipe([(0, 6.1, 1.6), (0, 7.4, 1.6), (0, 7.4, -.5)], .5, ochre, 12)
    solid(0, 6.1, 1.2, 12.4, .9, 1.4)
    unit(0, -5, .6, 2.4, 1.6, 1.8)
    letters('1', -6, 5.02, 5.6, 2.4, 0, bone)
    letters('2', 5.6, 5.02, 5.6, 2.4, 0, bone)
    point('work.0', -2.6, 7.6, 0, 180)


@piece('Yellow main, twelve metres on low blocks: cover to lie behind')
def mainpipe():
    pipe([(-6, 0, .95), (6, 0, .95)], .55, ochre, 14)
    for x in (-4, 0, 4):
        block(x, 0, -.6, .5, 1., 1.5, conc)
        fk.sk.tube([(x+1.9, 0, .95), (x+2.1, 0, .95)], .7, rust, 14)
    solid(0, 0, .9, 12, 1.1, 1.3)


def _wheelvalve(x, y, z, r=.42):
    """A gate valve with its hand wheel."""
    lathe(x, y, [(.34, z-.3), (.34, z+.35), (.14, z+.4), (.08, z+1.)], rust, 10, False)
    with fine():
        for i in range(12):
            a, b = math.tau*i/12, math.tau*(i+1)/12
            bar((x+r*math.cos(a), y+r*math.sin(a), z+.95), (x+r*math.cos(b), y+r*math.sin(b), z+.95), .035, red, 5)
        for i in range(3):
            a = math.pi*i/3
            bar((x-r*math.cos(a), y-r*math.sin(a), z+.95), (x+r*math.cos(a), y+r*math.sin(a), z+.95), .025, red, 4)


def _blind(p, out, r):
    """A blind flange: where a main ends."""
    p, out = Vector(p), Vector(out)
    fk.sk.tube([p, p+out*.1], r*1.35, rust, 14)
    with fine():
        fk.sk.tube([p+out*.1, p+out*.16], r*.5, dark, 10)


def _saddle(x, y, turn=0):
    block(x, y, -.6, .5, 1. if turn == 0 else 1.5, 1.5 if turn == 0 else 1., conc)


@piece('Yellow main, short: five metres on one block')
def mainshort():
    pipe([(0, -2.5, .95), (0, 2.5, .95)], .55, ochre, 14)
    _saddle(0, 0, 90)
    solid(0, 0, .9, 1.1, 5., 1.3)


@piece('Yellow main, a quarter turn with arms of 2.4 metres')
def mainbend():
    pts = [(0, 2.4, .95), (0, 1.1, .95)]+[(1.1-1.1*math.cos(math.radians(a)), 1.1-1.1*math.sin(math.radians(a)), .95) for a in (22, 45, 68)]+[(1.1, 0, .95), (2.4, 0, .95)]
    pipe(pts, .55, ochre, 14)
    block(.5, .5, -.6, .5, 1.6, 1.6, conc)
    solid(0, 1.3, .9, 1.1, 2.2, 1.3)
    solid(1.3, 0, .9, 2.2, 1.1, 1.3)
    solid(.45, .45, .9, 1.2, 1.2, 1.3)


@piece('Yellow main over a footway: up, across under a red frame and down; one walks through')
def mainarch():
    y, z = 4.4, 3.5
    pts = [(0, 5.15, .95), (0, y, .95), (0, y-.02, z), (0, .02-y, z), (0, -y, .95), (0, -5.15, .95)]
    pts = [pts[0], (0, y+.4, .95), (0, y+.1, 1.05), (0, y, 1.35), (0, y, z-.4), (0, y-.1, z-.1), (0, y-.4, z), (0, .4-y, z), (0, .1-y, z-.1), (0, -y, z-.4), (0, -y, 1.35), (0, -y-.1, 1.05), (0, -y-.4, .95), pts[-1]]
    pipe(pts, .55, ochre, 14)
    for s_ in sides:
        block(0, s_*y, -.6, .34, 1.7, 1.5, conc)
        for q in sides:
            beam((q*.8, s_*(y-.1), .3), (q*.8, s_*(y-.1), z-.62), .2, .2, red)
        solid(0, s_*y, 1.6, 1.8, 1.2, 3.2)
        beam((-.95, s_*(y-.1), z-.72), (.95, s_*(y-.1), z-.72), .22, .22, red)
    for q in sides:
        beam((q*.8, y, z-.72), (q*.8, -y, z-.72), .16, .16, red)
    box(0, 0, z-.7, 1.4, .3, .1, lamp)
    solid(0, 0, z, 1.4, 2*y, 1.3)


def _tap():
    pipe([(0, -6.2, .95), (0, 6.2, .95)], .55, ochre, 14)
    for y in (-4.4, 4.4):
        _saddle(0, y, 90)
    lathe(0, 0, [(.72, .3), (.72, 1.6), (.3, 1.75)], rust, 14, False)
    pipe([(.4, 0, 1.25), (5.4, 0, 1.25), (5.9, 0, 1.15), (6.1, 0, .8)], .32, ochre, 12)
    _wheelvalve(2., 0, 1.3)
    block(3.6, 0, -.6, .92, .5, .8, conc)
    face([(6.0, -.2, .72), (6.0, .2, .72), (6.34, .34, .1), (6.34, -.34, .1)], brines['pale'], (1, 0, .4))
    with fine():
        lathe(6.4, 0, [(.9, .082), (.5, .1), (0, .1)], salt, 12, False)
    solid(0, 0, .9, 1.2, 12.4, 1.4)
    solid(3.2, 0, .9, 5.6, .7, 1.4)


@piece('Yellow main with a tap: its branch reaches over the bund of a pond and pours')
def maintap():
    _tap()


@piece('Yellow main with a tap, the last of its line: shut with a blind flange')
def maintapend():
    _tap()
    _blind((0, -6.2, .95), (0, -1, 0), .55)


@piece('Pipe bridge: two yellow mains over a road in a red truss, and into one')
def mainbridge():
    top, y0, y1, f = 6.35, 12.3, -8.7, 1.9
    for x in sides:
        q = x*f
        pipe([(q, 14.3, 1.1), (q, y0+.5, 1.1), (q, y0+.1, 1.25), (q, y0, 1.6), (q, y0, top-.5), (q, y0-.12, top-.12), (q, y0-.5, top), (q, y1+.5, top), (q, y1+.12, top-.12), (q, y1, top-.5), (q, y1, 1.6), (q, y1-.1, 1.1), (q, y1-.5, .95), (q, -10.9, .95)], .55, ochre, 14)
        block(q, y0+.9, -.6, .5, 1.3, 1.2, conc)
        solid(q, y0+.7, .95, 1.2, 3.2, 1.3)
        solid(q, y0, 3.6, 1.2, 1.2, 5.4)
        solid(q, y1-.9, .9, 1.2, 3., 1.3)
        solid(q, y1, 3.6, 1.2, 1.2, 5.4)
        girder((x*2.9, y0-.8, top+.55), (x*2.9, y1+.8, top+.55), 1.4, 10, .3, red)
    for y in (10.2, -7.0):                                       # its two portals, off the road
        for x in sides:
            beam((x*3.7, y, -.5), (x*2.9, y, top-.7), .5, .5, red)
            solid(x*3.3, y, 2.8, 1.1, .6, 5.6)
            block(x*3.7, y, -.7, .4, 1.2, 1.2, conc)
        beam((-3., y, top-.75), (3., y, top-.75), .5, .4, red)
        twin((-2.9, y, 2.6), (2.9, y, top-1.1), 1., .2, .2, iron)
    for i in range(9):
        y = y0-2.2-i*(y0-y1-4.4)/8
        beam((-2.9, y, top-.72), (2.9, y, top-.72), .2, .2, iron)
        with fine():
            beam((-2.9, y, top+.6), (2.9, y, top+.6), .14, .14, iron)
    for y in (4.6, 0., -4.6):
        box(0, y, top-.86, 1.6, .3, .1, lamp)
    solid(0, (y0+y1)/2, top, 6.2, y0-y1, 1.5)
    # The two meet: a red header, a valve on each, and one main goes on.
    pipe([(f+1.3, -10.9, .95), (-f-1.3, -10.9, .95)], .75, tankred, 16)
    for x in sides:
        _blind((x*(f+1.3), -10.9, .95), (x, 0, 0), .75)
    solid(0, -10.9, .85, 6.6, 1.5, 1.7)
    block(0, -10.9, -.6, .4, 4.4, 1.5, conc)
    for x in sides:
        _wheelvalve(x*f, -9.75, 1.35)
    pipe([(-f, -10.9, .95), (-f, -14.25, .95)], .55, ochre, 14)
    _saddle(-f, -13, 90)
    solid(-f, -12.6, .9, 1.1, 3.4, 1.3)


# ---- Scoria and Cuttings, the camps ---------------------------------------------------------------------

def _fin(seed, n, reach):
    """Slabs of basalt that lean the same way."""
    rng = random.Random(seed)
    for i in range(n):
        x = -reach+2*reach*(i+.5)/n+rng.uniform(-.4, .4)
        h = rng.uniform(.62, 1.)*(8.4-4.4*abs(x)/reach)
        w, d, y = rng.uniform(1.3, 2.1), rng.uniform(1.8, 3.2), rng.uniform(-1, 1)
        lean, turn = rng.uniform(12, 26), rng.uniform(-14, 14)
        r = fk._turned(turn, 0, lean)
        k = [(-.5, -.5), (.35, -.5), (.5, .1), (.2, .5), (-.4, .42)]
        pts = [Vector((x, y, -1))+r @ Vector((a*w*s_, b*d*s_, z)) for z, s_ in ((0, 1.15), (h*.7, .95), (h+1, .55)) for a, b in k]
        pts[10] += Vector((0, 0, -.6))
        m = len(k)
        shape(pts, [tuple(range(m-1, -1, -1)), tuple(2*m+j for j in range(m))]+[(q*m+j, q*m+(j+1) % m, (q+1)*m+(j+1) % m, (q+1)*m+j) for q in (0, 1) for j in range(m)], basalt)
        c = Vector((x, y, -1))+r @ Vector((0, 0, h*.5))
        solid(*c, w*.85, d*.85, h, turn, 0, lean)
    for i in range(8):
        s_ = rng.uniform(.4, 1.2)
        box(rng.uniform(-reach-1, reach+1), rng.uniform(1.4, 3.2)*rng.choice(sides), s_*.25, s_*1.3, s_*.9, s_*.8, basalt, rng.uniform(0, 90), rng.uniform(-20, 20))


@piece('Basalt fins: a black row that leans over the camp')
def basalt1():
    _fin(3, 8, 6.6)


@piece('Basalt fins, a short row')
def basalt2():
    _fin(12, 5, 3.8)


def _tent(w, d, h, cs, seed, patches=0, open_=None):
    """Canvas over a ridge, sides pulled down to pegs. open_: the bay of four whose upper canvas is rolled down."""
    rng = random.Random(seed)
    n = 4
    for s_ in sides:
        for i in range(n):
            y0, y1 = -d+2*d*i/n, -d+2*d*(i+1)/n
            sag = lambda y: h-.25*math.sin(math.pi*(y+d)/(2*d))
            c = cs[(i+(s_ > 0)) % len(cs)]
            if i == open_:
                bar((s_*w*.7, y0+.1, h*.54+.1), (s_*w*.7, y1-.1, h*.54+.1), .15, c, 8)
            else:
                cloth([(0, y0, sag(y0)), (0, y1, sag(y1)), (s_*w*.72, y1, h*.52), (s_*w*.72, y0, h*.52)], c, (s_, 0, 1))
            cloth([(s_*w*.72, y0, h*.52), (s_*w*.72, y1, h*.52), (s_*w, y1, .06), (s_*w, y0, .06)], c, (s_, 0, .3))
        for i in range(patches):
            y, k = rng.uniform(-d*.7, d*.7), rng.uniform(.5, .9)
            if open_ is not None:
                y = d*.45
            f = lambda t, yy: (s_*w*.72*t, yy, h-.12-(h*.48-.12)*t+.04)
            face([f(.3, y-k), f(.3, y+k), f(.75, y+k*.8), f(.75, y-k)], sail2 if cs[0] != sail2 else rust, (s_, 0, 1))
        a = math.degrees(math.atan2(h*.48, w*.72))
        gap = [(-d, d)] if open_ is None else [(-d, -d+d*open_/2), (-d+d*(open_+1)/2, d)]
        for y0, y1 in gap:
            if y1-y0 > .1:
                solid(s_*w*.36, (y0+y1)/2, h*.76, math.hypot(w*.72, h*.48), y1-y0, .12, roll=s_*a)
        solid(s_*w*.88, 0, h*.26, .3, 2*d, h*.5)
        with fine():
            for y in (-d, 0, d):
                bar((s_*w*.72, y, h*.52), (s_*(w+1.1), y+(y > 0)*.7-(y < 0)*.7, 0), .02, wood, 4)
    for y in (-d, d):
        beam((0, y, 0), (0, y, h+.25), .13, .13, wood, hard=True)
        with fine():
            bar((0, y, h+.1), (0, y*1.45, 0), .02, wood, 4)
    beam((0, -d, h-.05), (0, d, h-.05), .1, .1, wood)


@piece('Repair tent: patched red canvas rolled back over one bay, benches, a tyre on the floor')
def repairtent():
    _tent(4.6, 5., 4.2, (sail, sail, rust), 3, 2, 1)
    bench_(-2.6, -1.6, 0, 3.4, 90, 240)
    shelf(2.9, -2.8, 0, 3, -90, 1.9, seed=241)
    block(1.6, 1.6, 0, .9, 1.6, .9, red)
    lathe(-.6, .4, [(.5, 0), (1.05, .04), (1.15, .3), (1.05, .56), (.5, .6)], ink, 16, False)
    solid(-.6, .4, .3, 2, 2, .6)
    face([(-3, -4, .02), (3, -4, .02), (3, 4.6, .02), (-3, 4.6, .02)], tread, (0, 0, 1))
    box(0, 0, 3.6, .3, .3, .4, lamp)
    for i in range(3):
        crate(3.4, (2.4, 3.35, 2.8)[i], (0, 0, .85)[i], .85, (wood, leafy, rust)[i], 6*i)
    point('capture', .8, -1.2)
    point('stock.0', 1.6, -2.8, turn=0)
    point('work.0', -1., -1.8, 0, -90)


def _tentwalk(s_, far):
    """A steel walk beside the repair tent (its own middle and turn), on its side s_: from there one looks and
    fires through the rolled canvas at what the camp is taken by, and comes down by the tent's mouth.
    far(x, y, z): what leads up to its other end."""
    c, z, y0, y1 = s_*6.8, 4.7, -1.2, 5.3
    slab(c-.85, y0, c+.85, y1, z, tread, .2, dark, iron)
    stairs(c, y0-z/SL, 0, z, 0, dark, 1.6, ochre, step=tread)
    for y in (y0+.2, 2., y1-.2):
        for q in sides:
            beam((c+q*.7, y, -.5), (c+q*.7, y, z-.2), .2, .2, red, hard=True)
        block(c, y, -.6, .16, 2., .6, conc, hard=False)
    for a, b in ((y0+.2, 2.), (2., y1-.2)):
        with fine():
            for q in sides:
                twin((c+q*.7, a, .5), (c+q*.7, b, z-.5), .5, .1, .1, iron)
    i = -s_                                                      # the side towards the tent: plates to kneel behind
    rail([(c+i*.8, y0+.05), (c+i*.8, y1-.05)], z, ochre)
    for y in (.1, 3.4):
        box(c+i*.78, y, z+.5, .1, 1.7, 1., rust, hard=True)
    # What the walk is for: a jib that lifts wheels in and out through the roof.
    beam((c+i*.6, 1.7, z), (c+i*.6, 1.7, z+3.), .22, .22, ochre, hard=True)
    beam((c+i*.5, 1.7, z+2.9), (i*.4+c-c, -1.2, z+2.5), .2, .26, ochre)
    beam((c+i*.6, 1.7, z+1.4), (c*.45, .4, z+2.6), .12, .12, ochre)
    with fine():
        bar((0, -1.2, z+2.4), (0, -1.2, 4.75), .03, ink, 4)
        box(0, -1.2, 4.65, .2, .2, .3, ochre)
    lantern(c, y1-.1, z+1.9)
    far(c, y1, z)
    point('post.0', c, .9, z, -90*s_)


@piece('Gantry beside the repair tent, a stair at each end, a jib over the rolled canvas')
def tentgantry():
    def far(c, y, z):
        rail([(c-.8, -1.15), (c-.8, y-.05)], z, ochre)
        stairs(c, y+z/SL, 0, z, 180, dark, 1.6, ochre, step=tread)
    _tentwalk(-1, far)


@piece('Gantry beside the repair tent and a footbridge from it over the road, to the lookout\'s landing')
def tentbridge():
    def far(c, y, z):
        top, m, w = 6.4, y-.9, .9
        rail([(c+.8, -1.15), (c+.8, m-w)], z, ochre)
        rail([(c-.8, y-.05), (c+.8, y-.05)], z, ochre)
        x0 = c+.85+(top-z)/SL
        stairs(c+.85, m, z, top, 90, dark, 1.6, ochre, step=tread)
        slab(x0, m-w, 22.6, m+w, top, tread, .2, dark, iron)
        for q in sides:
            rail([(x0, m+q*(w-.05)), (22.55, m+q*(w-.05))], top, ochre)
            girder((x0, m+q*w, top-.05), (22.5, m+q*w, top-.05), .75, 7, .16, red)
        for x in (8.7, 17.6):                                    # clear of the road's seven metres
            t = top-.8 if x > x0 else z
            for q in sides:
                beam((x, m+q*1.5, -.5), (x, m+q*.95, t), .26, .26, red)
                solid(x, m+q*1.25, t/2, .3, .8, t)
                block(x, m+q*1.5, -.7, .3, .8, .8, conc)
            with fine():
                twin((x, m-1.2, 1.2), (x, m+1.2, t-.6), .6, .12, .12, iron)
        box(13.4, m, top-.84, 1.4, .3, .1, lamp)
        point('post.1', 15.8, m, top, 0)
    _tentwalk(1, far)


@piece('Bunk tent: cream canvas crossed with red, cots, a map table')
def bunktent():
    _tent(3.2, 3.8, 3., (sail2,), 7)
    for y in (-3.85, 3.85):
        beam((-2.3, y, 1.56), (0, y, 3.), .1, .24, red)
        beam((2.3, y, 1.56), (0, y, 3.), .1, .24, red)
    for s_ in sides:
        block(s_*1.9, -1.8, .1, .45, .8, 2., leafy)
        box(s_*1.9, -2.6, .5, .6, .4, .1, bone)
    block(-1.6, 1.6, 0, .8, 1., 1.6, wood)
    crate(1.9, 1.2, 0, .8, dark)
    crate(1.9, 2.2, 0, .7, leafy)
    face([(-2, -3.4, .02), (2, -3.4, .02), (2, 4.4, .02), (-2, 4.4, .02)], tread, (0, 0, 1))
    box(0, .4, 2.5, .24, .24, .32, lamp)
    point('work.0', -.6, 1.6, 0, -90)


@piece('Periscope: a mast of steel on three red legs, eyes at its top')
def periscope():
    face([(-3, -3, .03), (3, -3, .03), (3, 3, .03), (-3, 3, .03)], tread, (0, 0, 1))
    block(0, 0, 0, 1.6, 2.2, 1.8, cream)
    for i in range(4):
        a = math.radians(45+90*i)
        v = Vector((math.cos(a), math.sin(a), 0))
        beam(v*.8+Vector((0, 0, 1.5)), v*2.9+Vector((0, 0, .1)), .22, .3, red, hard=True)
        block(v.x*2.9, v.y*2.9, -.2, .14, .7, .7, dark, hard=False)
        block(v.x*.75, v.y*.75, 1.6, 2.9, .5, .5, (cream, dark)[i % 2], hard=False)
    lathe(0, 0, [(.62, 1.6), (.62, 4.4), (.46, 4.5), (.46, 7), (.32, 7.1), (.32, 8.9)], cream, 14, False)
    with fine():
        for z in (4.4, 7.):
            lathe(0, 0, [(.7, z-.1), (.7, z+.1)], iron, 14, False)
    solid(0, 0, 5, 1.1, 1.1, 7.6)
    block(0, 0, 8.9, 9.9, 1.3, 1., dark, hard=False)
    for s_ in sides:
        fk.sk.tube([(s_*.35, .5, 9.4), (s_*.35, .72, 9.4)], .24, glass, 12)
    box(0, -.4, 10.1, .1, .1, .5, ember)
    with fine():
        for q in (-1.4, 1.4):
            pipe([(q, -1, .2), (q*1.6, -2.6, .1)], .07, dark, 6)
    crate(2.6, .4, 0, .8, leafy)
    point('work.0', 0, 1.7, 0, 180)


@piece('Six-wheeled hauler up on yellow jacks, one wheel off')
def jackrig():
    z = .5
    block(0, -.6, 1.+z, 2.5+z, 2.4, 6.4, cream, hard=False)
    tier(0, 3.4, .9+z, 2.7+z, 2.4, 2.2, 2.2, 1.2, cream, dy=-.4, hard=False)
    box(0, 4.05, 2.1+z, 2., .12, .8, glass, tilt=24)
    box(0, -.6, .85+z, 2., 8, .4, dark)
    for s_ in sides:
        box(s_*1.22, 2.9, 2.1+z, .06, 1., .7, glass)
        beam((s_*1.24, -2.8, 1.2+z), (s_*1.24, -1.4, 2.3+z), .1, .2, red)
        beam((s_*1.24, 0, 1.2+z), (s_*1.24, -1.4, 2.3+z), .1, .2, red)
        for i, y in enumerate((2.9, -1.2, -3.)):
            if (s_, i) != (1, 0):
                wheel(s_*1.35, y, .72+z*.7, .72, .5, 0, ochre, 16, lug=False)
        beam((s_*1.1, .9, 0), (s_*1.1, .9, .9+z), .24, .24, ochre)
        block(s_*1.1, .9, 0, .16, .7, .7, ochre, hard=False)
    block(1.3, 3., 0, .7, .5, .5, ochre)
    lathe(3., 2.6, [(.35, 0), (.68, .03), (.72, .25), (.68, .47), (.35, .5)], ink, 16, False)
    for i in range(3):
        block(-.5+.5*i, -1.6-i*.7, 2.5+z, 3.1+z, .9, .8, (leafy, rust, wood)[i], hard=False)
    with fine():
        rail([(-1.1, -3.6), (-1.1, 1.8), (1.1, 1.8), (1.1, -3.6)], 2.5+z, dark, .35, hard=False)
        for s_ in sides:
            box(s_*.8, 4.5, 1.4+z, .4, .1, .3, lamp)
            box(s_*.9, -3.84, 1.5+z, .3, .06, .3, ember)
        bar((-.9, 1.6, 2.5+z), (-.9, 1.6, 4.6+z), .03, ink, 4)
    solid(0, .3, 1.7+z, 2.6, 8., 2.6)
    face([(1.8, 1.4, .02), (4.4, 1.4, .02), (4.4, 4.2, .02), (1.8, 4.2, .02)], tread, (0, 0, 1))
    point('work.0', 2.4, 3.4, 0, 270)


@piece('Camp fire in a ring of stones, chairs, a cool box')
def campfire():
    for i in range(9):
        a = math.tau*i/9
        box(.62*math.cos(a), .62*math.sin(a), .12, .34, .3, .28, basalt, math.degrees(a)*1.3, 10)
    heap(0, 0, 0, .42, .2, ember, 5, 7)
    solid(0, 0, .15, 1.2, 1.2, .3)
    for i in range(4):
        a = math.radians(30+75*i)
        x, y, t = 2.1*math.cos(a), 2.1*math.sin(a), -90-math.degrees(a)
        r = fk._turned(t)
        box(x, y, .45, .6, .55, .06, (sail3, sail2, leafy, sail)[i], t)
        b = r @ Vector((0, -.3, 0))
        box(x+b.x, y+b.y, .8, .6, .06, .6, (sail3, sail2, leafy, sail)[i], t, tilt=12)
        with fine():
            for p in sides:
                for q in sides:
                    v = r @ Vector((p*.26, q*.24, 0))
                    beam((x+v.x, y+v.y, 0), (x-v.x*.2, y+v.y, .44), .04, .04, dark)
        solid(x, y, .5, .7, .7, 1.)
    crate(2.8, -1.6, 0, .6, cream, 20)
    point('work.0', -1.5, -.6, 0, 60)


@piece('Battery: sun panels on a frame, two cabinets, a wind mast')
def battery():
    block(0, -1, -.2, .2, 5.4, 4.4, conc)
    panels(0, 1., .1, 3, 1.7, 2.6, 30)
    for x in (-1.4, 1.):
        block(x, -1.8, .2, 1.9, 1.8, 1.1, (cream, leafy)[x > 0])
        with fine():
            box(x, -1.22, 1.5, .5, .04, .14, lit)
    beam((2.6, -2.4, 0), (2.6, -2.4, 6.4), .14, .14, dark, hard=True)
    with fine():
        for i in range(3):
            a = math.tau*i/3+.4
            beam((2.6, -2.2, 6.3), (2.6+1.5*math.cos(a), -2.2, 6.3+1.5*math.sin(a)), .18, .05, bone)


@piece('Stone saw: a blade as tall as a house in a cream housing, red As, water over the cut, a crane arm beyond')
def stonesaw():
    face([(-7, -5, .03), (7, -5, .03), (7, 8, .03), (-7, 8, .03)], sawn, (0, 0, 1))
    for s_ in sides:                                             # the housing: two legs and a lintel
        x = s_*4.6
        tier(x, -1.4, -.6, 7.6, 2.6, 5., 2., 3.6, cream)
        block(x, -1.4, -.8, .8, 3.2, 5.6, conc)
        for q in sides:
            beam((x+q*1.1, 1.3, .8), (x, .8, 6.8), .4, .36, red)
        beam((x-.6, 1.2, 3.), (x+.6, 1.2, 3.), .3, .3, red)
    tier(0, -1.4, 7.2, 9.4, 11.6, 4.2, 9.6, 3., dark, hard=False)
    solid(0, -1.4, 8.3, 11, 3.8, 2.2)
    box(0, .75, 7.7, 11, .4, .5, iron)
    r, z = 3.3, 3.9                                              # the blade
    solid(0, -.5, z, 5.4, .2, 5.4)
    with fk.moving('turn', 'y', 0, 0, z, 110, work=True):        # it cuts while there is stone and room for more
        fk.sk.tube([(0, -.55, z), (0, -.4, z)], r, sawn, 40)
        for a in range(28):
            t = math.tau*a/28
            with fine():
                box(r*1.01*math.cos(t), -.475, z+r*1.01*math.sin(t), .3, .19, .2, dark, 0, 0, -math.degrees(t))
        for y0, y1, q, c in ((-1.2, .2, .8, red), (-.6, .3, .45, dark)):
            fk.sk.tube([(0, y0, z), (0, y1, z)], q, c, 18)
        for a in range(4):                                       # rust along its spokes
            box(0, -.39, z, .36, .04, 5.7, rust, roll=a*45)
            box(0, -.56, z, .36, .04, 5.7, rust, roll=a*45)
    block(0, -3, 0, 5.4, 3., 1.6, dark)
    for i in range(5):
        with fk.stocked('work', 1):
            cloth([(-1.6+.6*i, .1, 7.2), (-1.2+.6*i, .1, 7.2), (-1.1+.6*i, .2, 1.8), (-1.6+.6*i, .2, 1.8)], foam, (0, 1, 0))
    slab_stone(0, 2.4, .5, 2.2, 6.6, 1.5, 0, 0)                  # the block under it, its rails and wagon
    for q in sides:
        box(q*.8, 2., .1, .16, 12, .16, dark)
        box(q*1., 2.4, .36, .3, 6.4, .3, ochre)
    girder((-5, -1.4, 10.2), (13, -1.4, 10.2), 1., 9, .34, red)  # the arm that brings the next
    girder((-5, -2.4, 10.2), (13, -2.4, 10.2), 1., 9, .34, red)
    for y in (-1., -2.8):
        beam((12.4, y*1.6+.9, -.6), (12.4, y, 9.2), .4, .4, iron, hard=True)
    block(12.4, -1.9, -.8, .5, 1.4, 4.2, conc)
    solid(6, -1.9, 9.7, 13, 1.4, 1.2)
    box(9, -1.9, 9.2, 1.3, 1.4, .7, ochre)
    for q in (-.5, .5):
        bar((9+q*.6, -1.9, 9), (9+q, -1.9, 3.2), .045, ink, 5)
    slab_stone(9, -1.9, 1.7, 2.6, 1.8, 1.3, 0, 2)
    block(-7.6, 1.6, 0, 1.3, 1.2, .8, ochre)
    with fine():
        rail([(-3, 6.6), (3, 6.6)], 0, ochre, .9, hard=False)
        box(-7.6, 1.98, 1., .8, .06, .4, lit)
    lantern(4.6, 1.2, 5.6)
    lantern(-4.6, 1.2, 5.6)
    litter(-6, 6, 1, 7, 0, 250, 22, (sawn, flint), (.08, .3))
    point('work.0', -7.6, 2.7, 0, 180)
    point('work.1', 2.4, 3.4, 0, 90)


@piece('Lookout: an eight-sided cab on red legs, a stair up, a catwalk to the bank behind')
def lookout():
    z = 6.4
    for i in range(4):
        a, b = (1, 1, -1, -1)[i], (1, -1, 1, -1)[i]
        beam((a*3., b*3., -.6), (a*2., b*2., z-.2), .42, .42, red)
        solid(a*2.5, b*2.5, z/2, .8, .8, z)
        block(a*3., b*3., -.8, .5, 1.1, 1.1, conc)
    for q in sides:
        for z0, z1, k0, k1 in ((.6, 3.4, 2.9, 2.45), (3.4, 6., 2.45, 2.05)):
            beam((q*k0, -k0, z0), (q*k1, k1, z1), .2, .2, red)
            beam((-k0, q*k0, z0), (k1, q*k1, z1), .2, .2, red)
            with fine():
                beam((q*k0, k0, z0), (q*k1, -k1, z1), .2, .2, red)
                beam((k0, q*k0, z0), (-k1, q*k1, z1), .2, .2, red)
    octafloor(0, 0, 4.2, z, tread, .3, dark, iron)
    c = octagon(0, 0, 4.1)
    for i in range(8):                                           # railing but where the stair comes and the catwalk goes
        if i not in (4, 6):
            rail([c[i], c[(i+1) % 8]], z, ochre)
    h = 2.7
    octa(0, 0, 2.8, z, h, cream, pale, {i: [door(0, 1.4, 2.4)] if i in (4,) else [window(0, 1.7, 1.2, 1.)] for i in range(8)}, .24)
    prism(octagon(0, 0, 3.6), z+h, z+h+.2, dark, top=roof)
    solid(0, 0, z+h+.1, 6.8, 6.8, .24)
    lathe(0, 0, [(3.5, z+h+.2), (1.1, z+h+1.3), (0, z+h+1.4)], roof, 8, False, turn=22.5)
    mast(.6, .6, z+h+1.2, 3.4)
    dish(-1., -.6, z+h+1.4, .7, 200)
    run = z/SL
    slab(-6.4, -1.1, -4., 1.1, z, tread, .24, dark, iron)
    stairs(-5.4, 1.1+run, 0, z, 180, dark, 1.6, ochre, step=tread)
    rail([(-6.35, -1.05), (-4.1, -1.05)], z, ochre)                 # open to the footbridge, tentbridge
    beam((-6.2, -.9, -.4), (-6.2, -.9, z-.2), .22, .22, iron, hard=True)
    beam((-6.2, .9, -.4), (-6.2, .9, z-.2), .22, .22, iron, hard=True)
    slab(-1., -10.4, 1., -4., z, tread, .2, dark, red)           # the catwalk
    for q in sides:
        rail([(q*.95, -4.1), (q*.95, -10.3)], z, ochre)
        beam((q*.8, -9.8, -.6), (q*.8, -9.8, z-.2), .24, .24, iron, hard=True)
    rail([(-.95, -10.35), (.95, -10.35)], z, ochre)
    block(1.4, 1., z, z+.9, 1.4, .8, wood)
    crate(-1.2, 1.4, z, .7, leafy)
    box(0, 0, z+2.4, .4, .4, .2, lamp)
    block(1.4, -1.2, 0, 1.5, 1.6, 1.2, leafy)
    crate(-1., -1.4, 0, 1.)
    point('post.0', 0, 3.5, z)
    point('post.1', 3.5, 0, z, 90)
    point('work.0', 1., 0, z, 0)


@piece('Work canopy: patched canvas on red posts, tyres and tools under it')
def workcanopy():
    for x in (-3.6, 3.6):
        for y in (-2.4, 2.4):
            beam((x, y, 0), (x*.94, y*.96, 3.4 if y < 0 else 3.), .16, .16, red, hard=True)
    _canopy(7.8, 5.6, 2.9, (sail2, sail2, sail3), .6, .6)
    solid(0, 0, 3.2, 7.4, 5.2, .1, tilt=-6)
    bench_(-1.8, -1.6, 0, 3., 180, 260)
    shelf(1.8, -1.9, 0, 2.6, 0, 2.2, seed=261)
    place(tyres, 1.2, 1.2, 0, 10)
    face([(-3.4, -2.2, .02), (3.4, -2.2, .02), (3.4, 2.4, .02), (-3.4, 2.4, .02)], tread, (0, 0, 1))
    box(0, 0, 2.6, .24, .24, .34, lamp)
    point('stock.0', 1.8, -.8)
    point('work.0', -1.8, -.4, 0, 180)


@piece('Truck stand of a camp: steel mats, a stop block, a lamp on a pole, what waits to be loaded beside it')
def truckstand():
    for i in range(5):
        for x in (-1.45, 1.45):
            box(x, -4.4+2.2*i, .03, 2.8, 2.1, .06, tread if (i+(x > 0)) % 3 else iron)
    block(0, -5.9, -.2, .5, 3.6, .5, ochre)
    solid(0, 0, -.1, 5.8, 11, .24)
    for y in (-5.4, 5.2):
        for s_ in sides:
            block(s_*3.2, y, -.3, 1., .3, .3, (red, ochre)[y > 0])
    beam((-3.6, -5.6, 0), (-3.6, -5.6, 5.2), .16, .16, red, hard=True)
    beam((-3.6, -5.6, 5.1), (-1.6, -5., 5.1), .1, .1, red)
    box(-1.7, -5., 4.98, .5, .3, .12, lamp)
    slab(-7.4, -4.4, -4.6, 2.4, .16, pale, .16, dark)            # the boards of the goods
    place(kit.crates, -6., -2.8, .16, 90)
    place(kit.crates, -6.2, .8, .16, 10)
    point('bay', 0, 0, .06)
    point('door', -3.7, 4.2, 0, 270)
    point('door', 4.4, 0, 0, 90)
    point('stock.0', -4.1, -1.6, 0, 270)


# ---- where a yard ends -----------------------------------------------------------------------------------
# A yard is laid in square slabs, roads run as they like: what is between them is rolled gravel behind a kerb.
# All of it lies lower than a slab (.04), so a slab may cover its back.

gravel = P('Rolled slag gravel', '8a7461', tex='tarmac', span=3, bump=2.)
kerb = P('Kerb stones', 'a8a59c', tex='concrete')


def _gravel(x0, x1, y0, y1, seed, z=.018, flare=0., front=False, stones=16):
    """Gravel from y0 out to a ragged y1; flare: how much wider it is there."""
    rng = random.Random(seed)
    n = max(3, round((x1-x0)/1.1))
    at = lambda i, k: x0-flare*k+(x1-x0+2*flare*k)*i/n
    out = [rng.uniform(-.45, .25) if 0 < i < n else -.3 for i in range(n+1)]
    top = [(at(i, 0), y0+(rng.uniform(-.25, .45) if front else 0), z) for i in range(n+1)]+[(at(i, 1), y1+out[i]*(1 if y1 > y0 else -1), z) for i in range(n+1)]
    low = [(at(i, 1), y1+(out[i]+.35)*(1 if y1 > y0 else -1), -.05) for i in range(n+1)]
    for i in range(n):
        face([top[i], top[i+1], top[n+2+i], top[n+1+i]], gravel, (0, 0, 1))
        face([top[n+1+i], top[n+2+i], low[i+1], low[i]], gravel, (0, 1 if y1 > y0 else -1, 1))
    lo, hi = sorted((y0+(y1-y0)*.35, y1))
    litter(x0+.4, x1-.4, lo, hi, z-.02, seed, stones, (gravel, earth, slag), (.08, .26))


def _kerb(x0, x1, y, seed):
    """Stones laid flush: a wheel goes over them."""
    rng = random.Random(seed)
    x = x0
    while x < x1-.05:
        w = min(rng.choice((.9, 1., 1.1)), x1-x)
        with fine():
            box(x+w/2, y+rng.uniform(-.015, .015), -.005, w-.04, .3, .075, kerb, rng.uniform(-.8, .8))
        x += w


def _shoulder(w, d, seed, stones):
    _gravel(-w/2, w/2, .12, d, seed, flare=min(.5, d*.08), stones=stones)
    _kerb(-w/2, w/2, .15, seed)
    solid(0, d/2, -.13, w, d, .3)


@piece('Shoulder of a road, twelve by seven and a half metres: a flush kerb, rolled gravel behind it')
def shoulder():
    _shoulder(12, 7.5, 301, 28)


@piece('Shoulder of a road, twenty-four by seven and a half metres')
def shoulderlong():
    _shoulder(24, 7.5, 300, 56)


@piece('Shoulder of a road, six by seven and a half metres, for its bends')
def shoulderhalf():
    _shoulder(6, 7.5, 302, 14)


@piece('Shoulder of a road, narrow: six by two and a half metres')
def shoulderslim():
    _shoulder(6, 2.5, 303, 7)


@piece('Gravel lane through a yard, twelve by seven metres, kerbs along it')
def lane():
    for q in sides:
        _gravel(-6, 6, 0, q*3.5, 304+q, stones=12)
        _kerb(-6, 6, q*1.4, 306+q)
    solid(0, 0, -.13, 12, 7, .3)


@piece('Gravel lane through a yard, twenty-four by seven metres')
def lanelong():
    for q in sides:
        _gravel(-12, 12, 0, q*3.5, 312+q, stones=24)
        _kerb(-12, 12, q*1.4, 314+q)
    solid(0, 0, -.13, 24, 7, .3)


@piece('Gravel lane through a yard, six by seven metres')
def lanehalf():
    for q in sides:
        _gravel(-3, 3, 0, q*3.5, 308+q, stones=7)
        _kerb(-3, 3, q*1.4, 310+q)
    solid(0, 0, -.13, 6, 7, .3)


def _patch(r, seed):
    """Gravel in a corner where two roads part: round, ragged, lower than all the rest."""
    rng = random.Random(seed)
    n = 14
    q = [rng.uniform(.86, 1.08) for _ in range(n)]
    ring = lambda k, z: [(r*k*q[i]*math.cos(math.tau*i/n), r*k*q[i]*math.sin(math.tau*i/n), z) for i in range(n)]
    a, b = ring(1, .012), ring(1.1, -.05)
    for i in range(n):
        j = (i+1) % n
        face([(0, 0, .014), a[i], a[j]], gravel, (0, 0, 1))
        face([a[i], a[j], b[j], b[i]], gravel, (0, 0, 1))
    litter(-r*.6, r*.6, -r*.6, r*.6, 0, seed, round(r*5), (gravel, earth, slag), (.08, .26))
    solid(0, 0, -.14, r*1.6, r*1.6, .3)


@piece('Gravel in a corner between roads, five metres across')
def patch():
    _patch(2.6, 330)


@piece('Gravel in a corner between roads, three metres across')
def patchsmall():
    _patch(1.5, 331)


def _rim(w, seed):
    """The outer edge of a yard: a kerb that stands a hand high here and there, spoil and weeds against it."""
    rng = random.Random(seed)
    _gravel(-w/2, w/2, .1, 2.1, seed, z=.03, stones=round(w*1.6))
    x = -w/2
    while x < w/2-.05:
        k = min(rng.choice((1.4, 1.5, 1.6)), w/2-x)
        if rng.random() > .1:
            box(x+k/2, .02+rng.uniform(-.03, .03), .02, k-.05, .34, .22, kerb, rng.uniform(-1.2, 1.2), rng.uniform(-3, 3))
        x += k
    for i in range(round(w/6)):                                  # low banks of what was swept off the yard
        x = -w/2+w*(i+rng.uniform(.25, .75))/round(w/6)
        a = rng.uniform(1.4, 2.6)
        pts = [(x+a*math.cos(t)*rng.uniform(.8, 1.1), 1.1+.75*math.sin(t)*rng.uniform(.8, 1.1), 0) for t in (math.tau*j/9 for j in range(9))]
        shape(pts+[(x+rng.uniform(-.4, .4), 1.05, rng.uniform(.22, .4))], [(j, (j+1) % 9, 9) for j in range(9)], (earth, slag)[i % 2])
    for i in range(round(w/2.4)):
        tuft(rng.uniform(-w/2+.4, w/2-.4), rng.uniform(.6, 2.2), -.04, rng.uniform(.3, .7), *((straw, 'reed'), (sage, 'bough'), (straw, 'reed'))[i % 3], 2, seed+i)
    solid(0, .9, -.13, w, 2.2, .3)


@piece('Rim of a yard, twenty-four metres: kerb stones, spoil and weeds')
def rimlong():
    _rim(24, 320)


@piece('Rim of a yard, twelve metres')
def rim():
    _rim(12, 321)


@piece('Rim of a yard, six metres')
def rimhalf():
    _rim(6, 322)


@piece('Working yard, twelve by six metres')
def yardlong():
    for x in (-3, 3):
        face([(x-3, -3, .04), (x+3, -3, .04), (x+3, 3, .04), (x-3, 3, .04)], tar, (0, 0, 1))
    face([(-6, -.05, .046), (6, -.05, .046), (6, .05, .046), (-6, .05, .046)], dark, (0, 0, 1))
    solid(0, 0, -.11, 12, 6, .3)


@piece('Working yard, twenty-four by twelve metres')
def yardwide():
    for x in (-6, 6):
        face([(x-6, -6, .04), (x+6, -6, .04), (x+6, 6, .04), (x-6, 6, .04)], tar, (0, 0, 1))
    for i in (-2, 2):
        face([(-12, i-.05, .046), (12, i-.05, .046), (12, i+.05, .046), (-12, i+.05, .046)], dark, (0, 0, 1))
    face([(-11.9, -.2, .046), (11.9, -.2, .046), (11.9, .2, .046), (-11.9, .2, .046)], conc, (0, 0, 1))
    with fine():
        for k in range(24):
            box(-11.5+k, 0, .045, .7, .22, .02, dark)
    solid(0, 0, -.11, 24, 12, .3)


@piece('Working yard, twenty-four by six metres')
def yardstrip():
    for x in (-9, -3, 3, 9):
        face([(x-3, -3, .04), (x+3, -3, .04), (x+3, 3, .04), (x-3, 3, .04)], tar, (0, 0, 1))
    face([(-12, -.05, .046), (12, -.05, .046), (12, .05, .046), (-12, .05, .046)], dark, (0, 0, 1))
    solid(0, 0, -.11, 24, 6, .3)


if __name__ == '__main__':
    kit.main('tools/bpy/frontier_league_places.py')
