"""The landmarks of the crossings between the Assembly and the Concord (docs/FRONTIER.md): Fir Saddle, Reed Gate and
Salt Marsh; struct.common.<piece> too.
Blender 4.5 -b --python art/tools/bpy/crossings_west.py -- [piece ...]
"""
import math
import random
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from crossings_league import *   # noqa: F403  the field kit, gabled, horizontal, flights
import frontier_common as common

fk.SOURCE = 'crossings_west.py'
PIECES = {}


def piece(text, name=None, **more):
    def put(f):
        PIECES[name or f.__name__.rstrip('_')] = (f, text, more)
        return f
    return put


bark = paint('Fir bark', '8a6e55', tex='bark', span=2)
bark2 = paint('Fir bark, mossy', '767a55', tex='bark', span=2)
cut = paint('Cut timber', 'c99a61', tex='plaster')
shingle = paint('Fir shingles', '6a6358', tex='ribs')
whitewood = paint('White boards', 'dcdacf', tex='ribs')
pipe = fk.pipe
slip = paint('Tarred timber', '4b4540', tex='timber')
reed = paint('Reed', '7f8a3f', .9)
reed2 = paint('Reed, dry', 'b59a55', .9)
plume = paint('Reed flower', '9a78b4', .9)
foam = paint('White water', 'e6efec', .5)
crane = paint('Crane yellow', 'd9a01f', tex='plate', metal=.2)
cage = paint('Crab pot net', '56706a', tex='cloth')


def lumber(a, b, r, c=bark, n=9, hard=False):
    """A log from a to b, its ends sawn."""
    a, b = Vector(a), Vector(b)
    d = (b-a).normalized()
    u = d.cross(Vector((0, 0, 1)) if abs(d.z) < .9 else Vector((1, 0, 0))).normalized()
    v = d.cross(u)
    p = lambda m, i: m+(u*math.cos(math.tau*i/n)+v*math.sin(math.tau*i/n))*r
    for i in range(n):
        face([p(a, i), p(a, i+1), p(b, i+1), p(b, i)], c, u*math.cos(math.tau*(i+.5)/n)+v*math.sin(math.tau*(i+.5)/n))
    face([p(a, i) for i in range(n)], cut, -d), face([p(b, i) for i in range(n)], cut, d)
    if hard:
        m, w = (a+b)/2, b-a
        solid(*m, 2*r*.9, w.length, 2*r*.9, math.degrees(math.atan2(w.x, w.y)), math.degrees(math.atan2(w.z, math.hypot(w.x, w.y))))


def logwall(a, b, z0, h, openings=(), r=.17, t=.3):
    """A wall of round logs from a to b (its outside to the right of the way), lined with boards; openings as fk.wall takes them."""
    fk.wall(a, b, z0, h, slip, plank, openings, t)
    a, b = Vector((*a, 0)), Vector((*b, 0))
    d, long = (b-a).normalized(), (b-a).length
    out = Vector((d.y, -d.x, 0))
    n = round(h/(2*r))
    for i in range(n):
        z = z0+h*(i+.5)/n
        u, gaps = -.25, sorted((long/2+o['at']-o['w']/2-.14, long/2+o['at']+o['w']/2+.14) for o in openings if o['lo']+z0-.1 < z < o['hi']+z0+.16)
        for g0, g1 in gaps+[(long+.25, 0)]:
            if g0-u > .1:
                p, q = a+d*u+out*(t/2+.02), a+d*g0+out*(t/2+.02)
                lumber((p.x, p.y, z), (q.x, q.y, z), h/n/2, bark if (i*7+round(u*3)) % 5 else bark2, 7)
            u = g1


def stack(long, rows, r, seed, base):
    """Logs on one another, along X."""
    rng = random.Random(seed)
    step = r*1.78
    for k in range(rows):
        n = base-k
        for i in range(n):
            y, z, j = (i-(n-1)/2)*2*r*1.02, r+.16+k*step, rng.uniform(-.35, .35)
            q = r*rng.uniform(.9, 1.02)
            lumber((-long/2+j, y, z), (long/2+j, y+rng.uniform(-.04, .04), z), q, bark if rng.random() < .75 else bark2)
        solid(0, 0, .16+r*.1+k*step+step/2, long+.4, n*2*r, step+.1)
    for x in (-long*.32, long*.32):
        box(x, 0, .08, .3, base*2*r+.6, .2, log)
        for s in sides:
            lumber((x, s*(base*r+.12), -.4), (x, s*(base*r+.12), rows*step*.7), .1, bark, 6)


@piece('A stack of fir logs, 11 m long and 3.6 m high, between stakes: full cover')
def log_stack():
    stack(11, 5, .42, 5, 7)


@piece('A low stack of logs, 8 m long and 1.6 m high')
def log_stack_low():
    stack(8, 2, .42, 8, 4)


@piece('Log crib at the edge of a road, 8 m: a guard of 1 m over the road, a wall of 3 m down the bank')
def log_crib():
    for i in range(11):
        z = .82-.36*i
        lumber((-4.05, .03*i, z), (4.05, .03*i, z), .19, bark2 if i % 4 == 1 else bark, 8)
    for x in (-3.2, 0, 3.2):
        box(x, .34, -.9, .34, .3, 4.2, log, 0, -4)
        with fine():
            for z in (.7, -.4, -1.6):
                box(x, .36, z, .42, .34, .14, iron, 0, -4)
        lumber((x+.5, -2., -.5), (x+.5, .4, -.5), .16, bark, 7)
    solid(0, .1, -1.1, 8.1, .5, 4.3)


@piece('Timber bridge of Fir Saddle, 16 m long, 7 m clear: a deck of split logs on five stringers, log kerbs, cribs at both ends')
def log_bridge():
    rng = random.Random(12)
    for i in range(40):
        y = -8+.4*(i+.5)
        box(rng.uniform(-.08, .08), y, -.11+rng.uniform(-.015, .015), 8.6+rng.uniform(-.2, .2), .38, .22, plank if rng.random() < .7 else cut, rng.uniform(-.6, .6))
    solid(0, 0, -.12, 8.4, 16.2, .24)
    for x in (-3.4, -1.7, 0, 1.7, 3.4):
        lumber((x, -8.6, -.55), (x, 8.6, -.55), .33, bark, 10)
    solid(0, 0, -.6, 7.4, 16, .6)
    for s in sides:
        lumber((s*3.95, -8.4, .26), (s*3.95, 8.4, .26), .25, bark, 9), lumber((s*3.95, -7.9, .72), (s*3.95, 7.9, .72), .21, bark2, 9)
        solid(s*3.95, 0, .46, .46, 16.6, .92)
        for y in (-7.6, -3.8, 0, 3.8, 7.6):
            box(s*4.26, y, .1, .26, .34, 2.1, log)
            with fine():
                box(s*4.27, y, .7, .32, .4, .12, iron)
        # the crib that carries this end, and its wings
        for i in range(9):
            z = -1.05-.52*i
            lumber((-4.6, s*8.1, z), (4.6, s*8.1, z), .27, bark if i % 3 else bark2, 8)
            for k in (-4.2, 0, 4.2):
                lumber((k, s*7.7, z-.26), (k, s*10.4, z-.26), .24, bark, 7)
        solid(0, s*9.2, -3.2, 9, 2.6, 4.9)
        box(0, s*9.4, -.14, 7.6, 3., .24, plank, 0, 0, hard=True)
        c = Vector((0, s*12., -.46))
        box(*c, 7.4, 3., .22, plank, 0, -s*12, hard=True)


@piece('Fire lookout of Fir Saddle: a glazed cabin on log legs over a log store, 11 m high; stairs outside and through the hatch')
def log_lookout():
    T = 4.2
    # The store between the legs.
    slab(-5.2, -4.2, 5.2, 4.2, fk.FLOOR, plank, 1.3, old, old)
    W = dict(z0=0, h=T-.34)
    logwall((5., 4.), (-5., 4.), openings=[door(2.6, leaf=plank), window(-1.6, 1.6)], **W)
    logwall((-5., -4.), (5., -4.), openings=[window(2.6, 1.4, 1.4, .8)], **W)
    logwall((5., -4.), (5., 4.), openings=[door(1.6, leaf=plank)], **W)
    logwall((-5., 4.), (-5., -4.), openings=[window(-1.2, 1.4)], **W)
    slab(-6.2, -5.6, 6.2, 5.6, T, plank, .3, plank, log, holes=[(-.7, -3.6, 3.1, -2.1)])
    for sx in sides:                                                                      # legs that lean, and their braces
        for sy in sides:
            lumber((sx*6.7, sy*6., -1.6), (sx*5.8, sy*5.2, T-.3), .26, bark, 8, hard=True)
        lumber((sx*6.5, -5.8, .3), (sx*5.95, 5.3, T-.6), .13, bark, 6), lumber((sx*6.5, 5.8, .3), (sx*5.95, -5.3, T-.6), .13, bark, 6)
    for sy in sides:
        lumber((-6.3, sy*5.3, T-.45), (6.3, sy*5.3, T-.45), .2, bark, 8)
        with fine():
            for i in range(9):
                lumber((-5.6+1.4*i, sy*5.3, T-.35), (-5.6+1.4*i, sy*6., T-.35), .1, bark, 6)
    # The way up inside, under the hatch.
    stairs(-2.95, -2.85, .08, T, 90, log, w=1.3, hand=ochre, step=plank)
    fk.rail([(-.7, -2.05), (3.1, -2.05)], T, log)
    # The cabin: windows on every side, a stove, the range finder, bunks.
    a, b, H = 4.3, 4., 2.9
    glass_ = dict(sill=1.05, h=1.15)
    fk.room(0, 0, 2*a, 2*b, T, H, whitewood, plank, north=[window(-2.7, 2.2, **glass_), window(0, 2.2, **glass_), door(2.9, w=1.4, leaf=plank)],
            south=[window(-2.7, 2.2, **glass_), window(0, 2.2, **glass_), window(2.7, 2.2, **glass_)],
            east=[window(-2.4, 2.2, **glass_), window(.4, 2.2, **glass_), window(2.8, 1.4, **glass_)], west=[window(-2.4, 2.2, **glass_), door(1.6, w=1.4, leaf=plank)], t=.2)
    fk.tier(0, 0, T+H, T+H+.2, 11., 10.4, 11., 10.4, shingle)
    fk.tier(0, 0, T+H+.2, T+H+2.3, 11., 10.4, 1.6, 1.4, shingle, hard=False)
    solid(0, 0, T+H+.7, 7.4, 7., 1.), solid(0, 0, T+H+1.6, 3.6, 3.4, 1.)
    with fine():
        for i in range(4):
            q = Vector(((-1, -1), (1, -1), (1, 1), (-1, 1))[i])
            bar((q.x*5.5, q.y*5.2, T+H+.22), (q.x*.8, q.y*.7, T+H+2.32), .09, slip, 6)
    lathe(0, 0, [(.7, T+H+2.2), (.7, T+H+2.6), (.25, T+H+2.9), (.05, T+H+5.2)], iron, 10)
    lathe(-2.9, 2.6, [(.3, T), (.3, T+.8), (.09, T+.9), (.09, T+H+2.6)], iron, 8)
    solid(-2.9, 2.6, T+.45, .6, .6, .9)
    fk.block(.2, 1.3, T, T+.95, 1.1, 1.1, log)
    lathe(.2, 1.3, [(.42, T+.95), (.42, T+1.05), (.12, T+1.06), (.1, T+1.4), (0, T+1.42)], ochre, 14)
    desk(-2.4, -3.3, 180, 2.2, z0=T-.02, screens=1)
    # The balcony and the stair up along its left side.
    y1 = -2.2
    stairs(-7.0, y1+T/math.tan(math.radians(34)), 0, T, 180, log, w=1.4, hand=log, step=plank)
    slab(-7.75, -5.6, -6.2, y1, T, plank, .2, plank, log)
    lumber((-7.5, -5.3, -1.2), (-7.5, -5.3, T-.2), .16, bark, 7, hard=True), lumber((-7.5, y1-.2, -1.2), (-7.5, y1-.2, T-.2), .16, bark, 7, hard=True)
    fk.rail([(-6.2, y1+.05), (-6.2, 5.55), (6.15, 5.55), (6.15, -5.55), (-7.7, -5.55), (-7.7, y1)], T, log)
    # The store: racks of saws, the map table where the place is held, sacks.
    fk.block(1.9, .9, .08, 1., 2.6, 1.4, log)
    box(1.9, .9, 1.04, 2.8, 1.6, .08, cut), box(1.9, .9, 1.09, 2.2, 1.1, .02, paper)
    rack(4.2, -1.6, 90, 3., 21), rack(-1.8, -.6, 0, 2.6, 22), cabinet(-4.4, 3.2, 270, 1.2, 1.9, c=drab)
    with fine():
        for x in (-3.4, 2.2):
            box(x, 1.6, T-.42, 1.3, .16, .08, lamp)
        box(0, 0, T+H-.1, 1.4, .3, .08, lamp)
        box(5.9, 4.95, T+1.5, .3, .3, .5, amber)
        letters('FIR SADDLE', 1.2, 4.42, T-.72, .5, 0, white)
    fk.point('door', -2.6, 4.2, .08)
    fk.point('door.2', 5.2, 1.6, .08, 90)
    fk.point('capture', 1.6, 2.4, .08)
    fk.point('work.1', .2, 2.4, T, 180)
    fk.point('post.1', 4.9, 4.8, T)
    fk.point('post.2', -5.2, 4.8, T, 300)
    fk.point('roof', 5.2, -4.8, T)


@piece('Saw house of Fir Saddle, 24 by 14 m: a bay for a log truck, the saw and its carriage, the stores with their counter')
def saw_house():
    gabled(24, 14, 5.4, 8.6, slip, shingle, front=[bay(6.4), door(-8.6, leaf=plank), window(-3.4, 3.)], back=[door(8, leaf=plank), window(0, 3.4), window(-7, 3.4)],
           left=[window(0, 3.4)], right=[dict(at=1., w=5., lo=0, hi=3.6, frame=True, pane=None)], floor=old)
    # `at` runs right as seen from outside: the bay is at x -6.4 of the front, the logs come in at the right end (-X).
    with fine():
        for i in range(9):                                                                # logs along the front, open at its window
            z = .5+.36*i
            lumber((-3.3, 7.1, z), (1.6 if .9 < z < 2.7 else 7.7, 7.1, z), .16, bark, 6)
            if .9 < z < 2.7:
                lumber((5.2, 7.1, z), (7.7, 7.1, z), .16, bark, 6)
    # The saw: a long bed with rollers, the blade, a log on it.
    x0, x1, y = -11., .6, -3.4
    for k in sides:
        box((x0+x1)/2, y+k*.7, .82, x1-x0, .16, .2, iron)
    for i in range(8):
        x = x0+.4+(x1-x0-.8)*i/7
        bar((x, y-.7, .86), (x, y+.7, .86), .09, metal, 7)
        for k in sides:
            box(x, y+k*.7, .4, .12, .12, .7, iron)
    solid((x0+x1)/2, y, .5, x1-x0, 1.5, .9)
    lumber((-10.6, y, 1.34), (-4.3, y, 1.34), .4, bark, 10, hard=True)
    fk.block(-3.4, y-1.5, .08, 1.7, 1.4, 1.1, crane, bevel=.05)
    m = Vector((-3.4, y-.1, 1.25))
    for i in range(24):
        p, q = (Vector((.95*math.cos(math.tau*(i+k)/24), 0, .95*math.sin(math.tau*(i+k)/24)))*(1 if (i+k) % 2 else .93) for k in (0, 1))
        for o in sides:
            face([m+Vector((0, o*.012, 0)), m+p+Vector((0, o*.012, 0)), m+q+Vector((0, o*.012, 0))], plate, (0, o, 0))
    for i in range(5):
        box(-1.4+.2*(i % 2), y, .98+.09*i, 3.4, 1.1-.1*(i % 3), .07, cut)
    # Stores: the counter by the bay, racks, a wall with the saws on it.
    fk.block(-.6, 2.4, .08, 3.4, .22, 7.6, plank)
    fk.block(6.2, -2., .08, 3.4, 7., .22, plank)
    fk.block(4.6, 3., .08, 1.12, 4., .7, log), box(4.6, 3., 1.16, 4.3, .95, .08, cut)
    for x, yy, q, n in ((10.9, 1.4, 90, 31), (7.4, -1.3, 0, 32), (3.4, -1.3, 0, 33), (10.9, -4.4, 90, 34)):
        rack(x, yy, q, 3., n)
    cabinet(10.4, 6.1, 180, 1.4, 2.), desk(5.6, -6.1, 180, 2.6, screens=1)
    with fine():
        for x in (-6.4, 3.4, 8.6):
            box(x, 1., 5.1, 1.8, .24, .1, lamp)
        for i in range(4):
            box(.2+.9*i, -1.86, 2.1, .7, .04, .16, plate, 0, 0, 14)
        letters('FIR SADDLE TIMBER', 3.4, 7.24, 4.4, .72, 0, white)
    fk.point('bay', -6.4, 7.05, .08)
    fk.point('door', 8.6, 7.05, .08)
    fk.point('door.2', 8, -7.05, .08, 180)
    fk.point('door.3', -12.05, -1., .08, 270)
    fk.point('stock.1', -2.4, 4.4, .08, 90)
    fk.point('stock.2', -2.4, 1., .08, 90)
    fk.point('work.1', 4.6, 2.2, .08)
    fk.point('work.2', -2.6, -1.8, .08, 180)


# ==== Reed Gate ========================================================================================================

def piles(xs, ys, z0, z1, r=.5):
    for x in xs:
        for y in ys:
            lathe(x, y, [(r, z0), (r, z1-.5), (r*1.5, z1-.3), (r*1.5, z1)], concrete, 10)
            solid(x, y, (z0+z1)/2, r*1.8, r*1.8, z1-z0)
            with fine():
                lathe(x, y, [(r+.02, -7.6), (r+.02, -6.4)], moss, 10)


@piece('Freight deck on piles, 16 by 16 m, its floor 7 m over the water')
def deck_piles():
    box(0, 0, -.3, 16.06, 16.06, .6, deckc)
    solid(0, 0, -.3, 16.06, 16.06, .6)
    for y in (-4, 4):
        box(0, y, -.95, 16, .8, .7, concrete)
    piles((-4, 4), (-4, 4), -11, -1.2)
    with fine():
        for s in sides:
            beam((-4, s*4, -2.), (4, s*4, -6.), .16, .16, iron), beam((4, s*4, -2.), (-4, s*4, -6.), .16, .16, iron)
            beam((s*4, -4, -2.), (s*4, 4, -6.), .16, .16, iron)
        for x in (-7.96, 0):
            box(x, 0, .004, .07, 16, .01, dark)


@piece('Edge of the freight deck, 16 m: a kerb, a rail and two lamps')
def deck_rail():
    box(0, 0, .12, 16, .4, .3, concrete)
    solid(0, 0, .12, 16, .4, .3)
    fk.rail([(-8, 0), (8, 0)], .2, ochre, h=1.)
    for x in (-7.8, 0.2):
        box(x, .02, 1.6, .14, .14, 3.2, iron)
        box(x, -.4, 3.2, .16, 1., .1, iron)
        with fine():
            box(x, -.6, 3.13, .2, .5, .05, lamp)


@piece('Edge of the freight deck where a stair goes down: a kerb and a rail with a gap of 3 m in the middle')
def deck_rail_gate():
    for s in sides:
        box(s*4.8, 0, .12, 6.4, .4, .3, concrete)
        solid(s*4.8, 0, .12, 6.4, .4, .3)
        fk.rail([(s*8, 0), (s*1.62, 0)], .2, ochre, h=1.)
        box(s*1.7, .02, 1.3, .16, .16, 2.6, iron), box(s*1.7, .02, 2.7, .3, .3, .3, lamp)


def lane(open_):
    """16 m of the causeway, 12 m clear. open_: no parapet on its right side (+X), where the freight deck joins."""
    w = 6.65
    box(.02 if open_ else 0, 0, -.25, 2*w+.04, 16.03, .5, deckc)
    solid(0, 0, -.25, 2*w+.04, 16.03, .5)
    for x in (-5, -1.7, 1.7, 5):
        box(x, 0, -.95, .7, 16, .9, concrete)
    box(0, 0, -1.75, 13.6, 1.5, .8, concrete, hard=True)
    piles((-4.6, 0, 4.6), (0,), -13.5, -2.1, .55)
    with fine():
        for i in range(3):
            for s in (-.12, .12):
                box(s, -5.3+5.3*i, .006, .1, 3., .012, ochre)
        for s in sides:
            box(s*5.6, 0, .006, .14, 16, .012, line)
        for y in (-7.99,):
            box(0, y, .005, 13., .1, .012, dark)
    for s in ((-1,) if open_ else sides):
        fk.tier(s*6.32, 0, 0, 1.05, .66, 16.02, .4, 16.02, concrete, dx=s*.1, hard=False)
        solid(s*6.36, 0, .52, .5, 16.02, 1.05)
        with fine():
            pipe([(s*6.95, -8, .3), (s*6.95, 8, .3)], .1, iron, 6)
            for y in (-5.4, 2.6):
                box(s*6.05, y, .62, .1, 1.1, .22, lamp)
                box(s*6.08, y, .62, .1, 1.3, .36, iron)
        solid(s*6.95, 0, .3, .2, 16, .2)


@piece('Causeway of Reed Gate on piles, 16 m, 12 m clear between parapets')
def viaduct_low():
    lane(False)


@piece('Causeway of Reed Gate, 16 m, without a parapet where the freight deck joins')
def viaduct_open():
    lane(True)


@piece('Freight hall of Reed Gate, 44 by 21 m: two bays, the counter, a gallery along the back with its own way in')
def reed_hall():
    a, b, M = 22., 10.5, 3.5
    hall(44, 21, eave=6.6, top=9.4, inset=3.2, front=[bay(-11, shutter=shut), bay(-2.6, shutter=shut), door(5.2, leaf=metal), window(9.6, 3.2), window(15.6, 3.2)],
         back=[door(-16, leaf=metal), window(-9, 3.2, 1.3), window(0, 3.2, 1.3), window(9, 3.2, 1.3)],
         left=[window(4, 3.), dict(at=-8., w=1.6, lo=M, hi=M+2.4, frame=True, pane=None)], right=[window(-4, 3.), door(2.4, leaf=metal)], name='REED GATE')
    # `at` runs right as seen from outside: the bays are at x 11 and 2.6 of the front, the door at -5.2.
    slab(-6., -b+.35, a-.35, -5.6, M, tread, .22, metal)                                   # the gallery at the back, from the left end
    for x in (-5.7, .4, 6.4, 12.4, 18.4):
        fk.block(x, -5.8, .08, M-.2, .22, .22, iron)
    fk.rail([(a-.4, -5.65), (-5.95, -5.65), (-5.95, -8.5)], M, ochre)
    stairs(-6.-M/math.tan(math.radians(34)), -9.3, .08, M, 90, metal, w=1.4, hand=ochre, step=tread)
    slab(a, -b+.6, a+2.2, -6.4, M, tread, .16, metal)                                      # outside: a landing and its stair
    stairs(a+1.3, -6.4+M/math.tan(math.radians(34)), 0, M, 180, metal, w=1.5, hand=ochre, step=tread)
    fk.rail([(a+.2, -b+.65), (a+2.15, -b+.65), (a+2.15, -6.4)], M, ochre)
    for y in (-b+.8, -6.6):
        fk.block(a+2., y, 0, M-.14, .16, .16, iron)
    # The dispatcher's room at the right end; its walls do not reach the roof.
    fk.wall((-8., 10.2), (-8., -.6), .08, 3.2, inside, prefab2, [door(-2.2, h=2.4), window(2.6, 2.4)], .2)
    fk.wall((-8., -.6), (-21.7, -.6), .08, 3.2, inside, prefab2, [door(-4.2, h=2.4)], .2)
    fk.block(-14.6, 5., .08, 1., 3.4, 1.7, dark)
    box(-14.6, 5., 1.05, 3.6, 1.9, .08, metal), box(-14.6, 5., 1.1, 3., 1.3, .02, paper)
    desk(-14.6, 9.5, 180, 3.4, screens=3), desk(-20.9, 5.6, 90, 3., screens=2)
    cabinet(-20.6, .1, 0, 1.2, 2.), cabinet(-19.3, .1, 0, 1.2, 1.8, c=pale), rack(-10.6, .4, 0, 3., 41)
    # The floor: the counter between the bays, racks, stacks of freight.
    fk.block(6.8, 3.4, .08, 1.12, .8, 4.2, drab), box(6.8, 3.4, 1.16, 1., 4.5, .08, plank)
    for x, y, q, n in ((20.8, 4., 90, 42), (20.8, -.4, 90, 43), (15.4, -3.4, 0, 44), (9., -3.4, 0, 45), (2., -3.4, 0, 46), (-3.4, -3.4, 0, 47)):
        rack(x, y, q, 3.6, n)
    for x, y, z, c in ((-5.6, 3.4, 0, olive), (-5.6, 5.1, 0, pale), (-5.6, 4.2, 1.24, drab), (17.2, 7.6, 0, pale), (17.2, 5.9, 0, drab)):
        box(x, y, .08+z+.6, 1.9, 1.5, 1.2, c, bevel=.03, hard=True)
    fk.block(2.6, -8.9, M, M+1.2, 1.8, 1.4, drab, bevel=.04), fk.block(12.6, -8.9, M, M+1.9, 2.6, 1.3, olive, bevel=.04)
    with fine():
        for x in (-14.6, -2, 6.8, 14.6):
            box(x, 1., 6.2, 2.4, .3, .1, lamp)
        for x in (-14, 12):
            box(x, -9.9, 6., 1.8, .2, .1, lamp)
    # On the roof: skylights, the air plant, tanks at the end.
    for x in (-6, 2, 10):
        box(x, 2., 9.66, 4.6, 5.4, .18, glass), box(x, 2., 9.6, 5., 5.8, .2, iron)
    fk.block(-13., -2., 9.5, 11., 4.4, 3.4, prefab2, bevel=.05)
    with fine():
        for k in sides:
            lathe(-13.+k*1.1, -2., [(.8, 11.), (.8, 11.25), (.66, 11.25)], iron, 12)
        pipe([(-13, -3.8, 10.2), (-18.5, -3.8, 10.), (-22.6, -3.8, 6.4), (-22.6, -3.8, .4)], .22, plate, 8)
    for y in (-8.6, -5.2):
        lathe(-24.2, y, [(1.3, .1), (1.4, .4), (1.4, 3.4), (.9, 4.1), (0, 4.3)], plate, 14, hard=False)
        solid(-24.2, y, 2.1, 2.5, 2.5, 4.2)
    fk.point('bay', 11, b+.05, .08)
    fk.point('bay.2', 2.6, b+.05, .08)
    fk.point('door', -5.2, b+.05, .08)
    fk.point('door.2', -16, -b-.05, .08, 180)
    fk.point('door.3', -a-.05, -2.4, .08, 270)
    fk.point('door.4', a+.05, -8., M, 90)
    fk.point('stock.1', 15.4, -1.8, .08)
    fk.point('stock.2', 9., -1.8, .08)
    fk.point('work.1', 7.8, 3.4, .08, 270)
    fk.point('work.2', -14.6, 8.4, .08)
    fk.point('post.1', -3., -6.4, M)
    fk.point('post.2', a+1.4, -7.4, M, 90)


@piece('Jib crane of Reed Gate: a yellow tower crane 24 m high whose arm reaches 22 m, a crate on its hook')
def jib_crane():
    fk.tier(0, 0, 0, 2.2, 6.4, 6.4, 5., 5., concrete)
    lathe(0, 0, [(1.7, 2.2), (1.5, 2.6), (1.4, 12.4), (1.9, 13.), (2.4, 13.2), (2.4, 13.8)], crane, 16)
    fk.disc_solid(0, 0, 1.5, 2.2, 12.6, 8), fk.disc_solid(0, 0, 2.4, 12.6, 13.8, 8)
    with fine():
        for z in (5, 8, 11):
            lathe(0, 0, [(1.62, z), (1.62, z+.3)], iron, 16)
        for i in range(24):                                                               # its ladder
            box(-1.62, 0, 2.8+.42*i, .06, .5, .05, iron)
    ring_ = [(2.9*math.sin(math.tau*i/12), 2.9*math.cos(math.tau*i/12)) for i in range(13)]
    prism(ring_[:-1], 12.5, 12.62, tread)
    fk.rail(ring_, 12.62, ochre, hard=False)
    # The machine house, the cab, the arm.
    box(0, -1.4, 15.6, 3.6, 6.6, 3.6, crane, bevel=.12, hard=True)
    box(0, -5.4, 15.2, 3.2, 2., 2.4, concrete, hard=True)
    box(2.4, 2.2, 14.9, 1.7, 2.4, 2.3, crane, bevel=.08, hard=True)
    box(2.4, 3.42, 15.1, 1.4, .06, 1.3, glass), box(3.27, 2.4, 15.1, .06, 1.7, 1.3, glass)
    foot, tip, top = Vector((0, 1.8, 16.4)), Vector((0, 22., 21.6)), Vector((0, -1.6, 23.4))
    for s in sides:
        beam(foot+Vector((s*1., 0, -.6)), tip+Vector((s*.35, 0, -.3)), .28, .34, crane), beam(foot+Vector((s*1., 0, 1.)), tip+Vector((s*.35, 0, .3)), .22, .26, crane)
        beam((s*1.3, -3.4, 17.4), top+Vector((s*.3, 0, 0)), .3, .3, crane), beam((s*1.3, 1., 17.4), top+Vector((s*.3, 0, 0)), .3, .3, crane)
        for i in range(10):
            p = lambda t, k: foot+Vector((s*1., 0, k))+(tip+Vector((s*.35, 0, .3 if k > 0 else -.3))-foot-Vector((s*1., 0, k)))*t
            with fine():
                beam(p(i/10, -.6), p((i+.5)/10, 1.), .1, .1, crane), beam(p((i+.5)/10, 1.), p((i+1)/10, -.6), .1, .1, crane)
        bar(top+Vector((s*.3, 0, 0)), tip+Vector((s*.3, -.4, .4)), .05, wire, 5), bar(top+Vector((s*.3, 0, 0)), foot+(tip-foot)*.55+Vector((s*.6, 0, .7)), .05, wire, 5)
        bar(top+Vector((s*.3, 0, 0)), (s*1.3, -5.6, 16.4), .05, wire, 5)
    solid(*((foot+tip)/2), 1.6, (tip-foot).length, 1.4, 0, math.degrees(math.atan2(tip.z-foot.z, tip.y-foot.y)))
    lathe(tip.x, tip.y, [(.4, 21.2), (.4, 21.9)], iron, 10)
    bar(tip, (tip.x, tip.y, 7.6), .04, wire, 5)
    box(tip.x, tip.y, 7.4, .5, .3, .7, red)
    with fine():
        for sx in sides:
            for sy in sides:
                bar((tip.x, tip.y, 7.1), (tip.x+sx*1.1, tip.y+sy*.9, 5.7), .025, wire, 4)
        box(0, -1.4, 17.5, .5, .5, .3, amber)
        letters('REED', 0, 1.93, 15.7, .9, 0, dark)
    box(tip.x, tip.y, 4.8, 2.4, 2., 1.8, pale, bevel=.04, hard=True)
    fk.point('work.1', 3.6, 3.9, 0, 0)


@piece('Stair from the freight deck down to the reed walk, 5 m in three flights; its top is 0 and lies towards -Y')
def deck_stair():
    D, H = 5., 5./3
    flights(0, .1, 6.4, -D, 0, 3, wide=3.4, up=180, w=1.4, land=plank)
    slab(-1.7, 4.4, 1.7, 10.4, -D, plank, .2, log)
    for sx in sides:
        for y in (.3, 6.2):
            fk.block(sx*1.85, y, -12, -.15 if y < 1 else -H-.1, .24, .24, log)
        fk.block(sx*1.6, 10.2, -12, -D-.1, .24, .24, log)
        fk.rail([(sx*1.68, .1), (sx*1.68, 2.)], 0, ochre), fk.rail([(sx*1.68, .1), (sx*1.68, 2.)], -2*H, ochre), fk.rail([(sx*1.68, 4.5), (sx*1.68, 6.35)], -H, ochre)
        fk.rail([(sx*1.65, 10.35), (sx*1.65, 6.6)], -D, log)
    fk.rail([(-1.65, 6.35), (1.65, 6.35)], -H, ochre), fk.rail([(-1.65, .15), (1.65, .15)], -2*H, ochre), fk.rail([(-1.65, 2.), (-.05, 2.)], 0, ochre)


@piece('Reed walk, 12 m of boards on piles, 2.2 m clear between ropes; its deck is 0')
def boardwalk_long():
    boards(2.5, -6, 6, pitch=.42, seed=8)
    for x in (-.95, .95):
        box(x, 0, -.2, .2, 12, .26, log)
    solid(0, 0, -.12, 2.55, 12.06, .24)
    for y in (-5.7, 0, 5.7):
        box(0, y, -.42, 2.9, .24, .2, log)
        for s in sides:
            lumber((s*1.32, y, -8.6), (s*1.32, y, 1.12), .13, bark, 7)
            solid(s*1.32, y, -3.7, .24, .24, 9.6)
    for s in sides:
        for y0, y1 in ((-5.7, 0), (0, 5.7)):
            for z in (1., .55):
                pts = [(s*1.32, y0+(y1-y0)*i/4, z-.16*math.sin(math.pi*i/4)) for i in range(5)]
                for p, q in zip(pts, pts[1:]):
                    bar(p, q, .035, rope, 5)
        solid(s*1.34, 0, .5, .1, 12, 1.)
    with fine():
        box(1.32, 0, 1.24, .22, .22, .24, amber)


@piece('A turn of the reed walk: a platform of boards, 3.4 m, on four piles')
def boardwalk_joint():
    boards(3.4, -1.7, 1.7, pitch=.42, seed=9)
    solid(0, 0, -.12, 3.4, 3.4, .24)
    for x in sides:
        box(x*1.3, 0, -.2, .2, 3.4, .26, log)
        for y in sides:
            lumber((x*1.62, y*1.62, -8.6), (x*1.62, y*1.62, 1.15), .15, bark, 7)
            solid(x*1.62, y*1.62, -3.7, .26, .26, 9.6)


def blades(seed, n, spread, tall, c1, c2, flowers=0.):
    rng = random.Random(seed)
    for i in range(n):
        r, a = spread*math.sqrt(rng.random()), rng.uniform(0, math.tau)
        x, y, h, d = r*math.sin(a), r*math.cos(a)*.7, tall*rng.uniform(.62, 1.05)*(1-.25*(r/spread)**2), rng.uniform(0, math.tau)
        u, lean, w = Vector((math.cos(d), math.sin(d), 0)), Vector((-math.sin(d), math.cos(d), 0))*rng.uniform(.05, .55), rng.uniform(.035, .06)
        c = c2 if rng.random() < .4 else c1
        p0, p1, p2 = Vector((x, y, -.4)), Vector((x, y, h*.62))+lean*.35, Vector((x, y, h))+lean
        for o in sides:
            face([p0-u*w, p0+u*w, p1+u*w*.8, p1-u*w*.8], c, lean*o+Vector((0, 0, .1))), face([p1-u*w*.8, p1+u*w*.8, p2], c, lean*o+Vector((0, 0, .1)))
        if rng.random() < flowers:
            q = p2+Vector((0, 0, .12))
            for k in range(3):
                e = Vector((math.cos(k*2.1), math.sin(k*2.1), 0))
                face([p2-e*.035-Vector((0, 0, .28)), p2+e*.035-Vector((0, 0, .28)), q], plume, e.cross(Vector((0, 0, 1))))
    solid(0, 0, -.3, .4, .4, .3)


@piece('Reeds in shallow water, a stand of 6 m, 2.6 m high: hides whoever stoops in it, stops nothing')
def reeds():
    blades(61, 230, 3., 2.7, reed, reed2)


@piece('Reeds with purple flowers, a stand of 5 m, 2 m high')
def reeds_flower():
    blades(62, 200, 2.6, 2.1, reed, reed, .5)


# ==== Salt Marsh ===========================================================================================================

@piece('Tide hut of Salt Marsh: a white cabin on tarred piles beside the levee, its gauge and wind mast 15 m high; the levee is 0')
def tide_hut():
    F, D = 1.1, -3.2                                                                       # its floor, the lower walk
    a, b = 4., 3.3
    slab(-6.4, -5.4, 6.4, 4.8, F, plank, .24, plank, log, holes=[(-1.9, -2.7, 2.7, -1.3)])
    for x in (-5.8, 0, 5.8):
        for y in (-4.9, 0., 4.3):
            if (x, y) != (0, 0.):
                lumber((x, y, -8), (x, y, F-.3), .24, slip, 9, hard=True)
    for y in (-4.9, 0., 4.3):
        box(0, y, F-.42, 12.8, .3, .34, slip)
    with fine():
        for s in sides:
            lumber((s*5.8, -4.9, -2.6), (s*5.8, 4.3, F-.6), .12, slip, 6), lumber((s*5.8, 4.3, -2.6), (s*5.8, -4.9, F-.6), .12, slip, 6)
    # From the levee over a gangway, a stair at the back down to the marsh, a hatch inside.
    fk.ramp(2.8, 9.6, -.02, F, 180, 2.4, 4.9, plank, log, deep=.24)
    for s in sides:
        fk.rail([(2.8+s*1.2, 9.5, 0.), (2.8+s*1.2, 4.8, F)], 0, log)
    yb = -5.4
    run = (F-D)/math.tan(math.radians(34))
    slab(4.6, yb-1.7, 6.4, yb, F, plank, .2, plank, log)
    stairs(4.6-run, yb-.85, D, F, 90, log, w=1.4, hand=log, step=plank)
    slab(4.6-run-3., yb-1.8, 4.6-run+.05, yb+.1, D, plank, .2, log)
    for x in (4.6-run-2.8, 4.6-run-.2, 6.2):
        lumber((x, yb-1.6, -8), (x, yb-1.6, (D if x < 4 else F)-.2), .17, slip, 7, hard=True)
    fk.rail([(6.35, yb), (6.35, yb-1.65), (4.65, yb-1.65)], F, log)
    fk.rail([(6.35, yb), (6.35, 4.75), (4.05, 4.75)], F, log), fk.rail([(1.55, 4.75), (-6.35, 4.75), (-6.35, -5.35), (4.6, -5.35)], F, log)
    fk.room(0, 0, 2*a, 2*b, F, 3.1, whitewood, plank, north=[door(-2.4, w=1.4, leaf=plank), window(1.4, 2.)], south=[window(2.2, 1.6), door(-2.9, w=1.4, leaf=plank)],
            east=[window(.6, 2.2)], west=[window(-.6, 2.2)], t=.18)
    ladder_foot = 2.7-(F-D)/math.tan(math.radians(34))
    slab(ladder_foot-2.2, -2.9, ladder_foot+.1, -1.1, D, plank, .2, log)
    stairs(ladder_foot, -2., D, F, 90, log, w=1.2, hand=log, step=plank)
    slab(ladder_foot-2.2, -6.9, ladder_foot-.6, -2.9, D, plank, .2, log)
    lumber((ladder_foot-2., -1.3, -8), (ladder_foot-2., -1.3, D-.2), .15, slip, 7, hard=True)
    fk.rail([(-1.9, -1.25), (2.7, -1.25)], F, log)
    # The roof: a shallow gable, sun panels, the wind mast.
    for s in sides:
        m = Vector((0, s*2.05, F+3.1+.55))
        box(*m, 9.2, 4.3, .14, tinroof, 0, -s*15, hard=True)
        with fine():
            box(-1.2, s*2.1, F+3.78, 3.2, 2., .06, glass, 0, -s*15) if s < 0 else None
    for s in sides:
        x = s*(a-.1)
        face([(x, -b, F+3.1), (x, b, F+3.1), (x, 0, F+3.98)], whitewood, (s, 0, 0)), face([(x-s*.12, -b, F+3.1), (x-s*.12, b, F+3.1), (x-s*.12, 0, F+3.98)], plank, (-s, 0, 0))
    lattice(-3., -1.9, F+3.2, F+11.2, .9, .4, 5, iron, .07)
    solid(-3., -1.9, F+5.4, .8, .8, 4.4)
    for i in range(3):
        d = Vector((math.cos(i*2.1), math.sin(i*2.1), 0))
        bar(Vector((-3, -1.9, F+11.7)), Vector((-3, -1.9, F+11.7))+d*.9, .03, iron, 5)
        lathe(-3+d.x*.95, -1.9+d.y*.95, [(.05, F+11.55), (.2, F+11.62), (.2, F+11.8)], white, 8)
    bar((-3, -1.9, F+11.2), (-3, -1.9, F+12.6), .05, iron, 6), box(-3, -1.5, F+12.4, .05, 1.3, .3, red)
    # The tide gauge in the water, the stores of the keeper inside.
    box(-7.6, -2.4, 0., .5, .24, 11., white, hard=True)
    with fine():
        for i in range(20):
            box(-7.6, -2.27, -5.+.5*i, .5 if i % 4 == 0 else .28, .03, .14, dark if i % 2 else red)
        box(0, 4.9, F+2.6, .3, .2, .3, amber), box(0, .3, F+2.95, 1.4, .24, .08, lamp)
        box(2.8, 3.36, F+2.65, .8, .14, .1, lamp)
        letters('SALT MARSH', -.9, 3.31, F+2.62, .46, 0, dark)
    fk.wall((-.6, -1.1), (-.6, 1.2), F, 2.4, plank, plank, (), .14)
    fk.block(-2.4, 1.9, F, F+.92, 1.9, 1., log), box(-2.4, 1.9, F+.96, 2.1, 1.2, .06, cut), box(-2.4, 1.9, F+1., 1.5, .8, .02, paper)
    desk(3.2, .95, 90, 2.2, z0=F-.02, screens=2), cabinet(.4, 2.75, 180, 1.1, 1.9, z0=F, c=pale), rack(-3.2, -.6, 90, 1.8, 51, z0=F)
    fk.point('door', 2.4, 3.35, F)
    fk.point('door.2', -2.9, -3.35, F, 180)
    fk.point('capture', -1.8, .6, F)
    fk.point('work.1', 2.4, .95, F, 90)
    fk.point('post.1', -5.2, 3.8, F)
    fk.point('post.2', 5.4, -4.4, F, 180)
    fk.point('roof', -5.2, -4.4, F)


@piece('Sluice of Salt Marsh: three pipes through the levee in a headwall of tarred timber, 15 m, with gates and a walk over them; the levee is 0')
def sluice():
    a = 7.6
    box(0, 0, -3.1, 2*a, 1., 6., concrete, hard=True)
    for i in range(12):
        x = -a+.6+(2*a-1.2)*i/11
        box(x, .62, -2.9, .42, .36, 6.4, slip)
    for z in (-.35, -2.9, -4.9):
        box(0, .84, z, 2*a+.4, .22, .3, log)
    n, r = 18, 1.
    for k, x in enumerate((-4.6, 0, 4.6)):
        z = -3.2
        p = lambda i, y, d: (x+d*math.sin(math.tau*i/n), y, z+d*math.cos(math.tau*i/n))
        for i in range(n):
            o = (math.sin(math.tau*(i+.5)/n), 0, math.cos(math.tau*(i+.5)/n))
            face([p(i, .5, r+.16), p(i+1, .5, r+.16), p(i+1, 3.4, r+.16), p(i, 3.4, r+.16)], rusty, o)
            face([p(i, .7, r), p(i+1, .7, r), p(i+1, 3.4, r), p(i, 3.4, r)], dark, (-o[0], 0, -o[2]))
            face([p(i, 3.4, r), p(i+1, 3.4, r), p(i+1, 3.4, r+.16), p(i, 3.4, r+.16)], rusty, (0, 1, 0))
            with fine():
                face([p(i, 1.9, r+.26), p(i+1, 1.9, r+.26), p(i+1, 2.2, r+.26), p(i, 2.2, r+.26)], iron, o)
        face([p(i, .72, r) for i in range(n)], black, (0, 1, 0))
        solid(x, 2., z, 2.1, 2.9, 2.1)
        with fine():
            for q in (-.6, -.2, .2, .6):                                                  # the grating
                bar((x+q, 3.38, z-.86), (x+q, 3.38, z+.86), .035, iron, 5)
        # what runs out of it
        w = (.75, .6, .75)[k]
        flow = [(3.2, z-.35), (3.9, z-.6), (4.4, z-1.15), (4.6, z-1.9)]
        for (y0, z0), (y1, z1) in zip(flow, flow[1:]):
            face([(x-w, y0, z0), (x+w, y0, z0), (x+w*1.05, y1, z1), (x-w*1.05, y1, z1)], foam, (0, 1, .6)), face([(x-w, y0, z0), (x+w, y0, z0), (x+w*1.05, y1, z1), (x-w*1.05, y1, z1)], foam, (0, -1, -.6))
        # its gate: a frame, a spindle, the wheel
        for s in sides:
            box(x+s*.8, .1, .9, .16, .16, 2., slip, hard=True)
        box(x, .1, 1.9, 2.1, .24, .24, slip)
        bar((x, .1, -.4), (x, .1, 2.5), .06, metal, 7)
        c = Vector((x, .1, 2.15))
        for i in range(12):
            u, v = (Vector((.5*math.sin(math.tau*(i+q)/12), .5*math.cos(math.tau*(i+q)/12), 0)) for q in (0, 1))
            bar(c+u, c+v, .045, red, 5)
            if i % 3 == 0:
                bar(c, c+u, .03, red, 4)
    slab(-a-.6, -1.9, a+.6, .9, .02, plank, .2, log)
    fk.rail([(-a-.55, .85), (a+.55, .85)], .02, log)
    for s in sides:                                                                        # wings into the bank
        box(s*(a+2.1), -1.1, -2.6, 5., .8, 5., concrete, s*32, hard=True)
    fk.block(6.6, -1.4, .02, 1.5, 1., .7, pale, bevel=.03)
    with fine():
        box(6.6, -1.03, 1.1, .6, .04, .4, screen)
    fk.point('work.1', 4.6, -1., .02)


@piece('Crab pots stacked by the walk, 4 m, with their floats')
def crab_pots():
    rng = random.Random(77)
    for x, y, z in ((-1.5, 0, 0), (-.5, .05, 0), (.5, -.05, 0), (1.5, .1, 0), (-1., 0, .52), (0, .05, .52), (1.05, 0, .52), (-.5, 0, 1.04), (.6, .05, 1.04)):
        t = rng.uniform(-6, 6)
        box(x, y, z+.26, .86, .74, .42, cage, t)
        for zz in (.03, .49):
            box(x, y, z+zz, .94, .84, .06, log, t)
        r = fk._turned(t)
        with fine():
            for sx in sides:
                for sy in sides:
                    p = r @ Vector((sx*.44, sy*.39, 0))
                    box(x+p.x, y+p.y, z+.26, .06, .06, .5, log, t)
    solid(0, 0, .5, 3.9, .95, 1.), solid(0, 0, 1.25, 2.2, .9, .6)
    for i, c in enumerate((red, white, ochre, red, white)):
        lathe(-1.7+.7*i, .85+.12*(i % 2), [(0, .02), (.17, .12), (.17, .3), (.05, .42), (.05, .52)], c, 8)


@piece('A skiff, 5 m, drawn up on the mud, its oars in it')
def skiff():
    st = [(-2.5, .55, .5, .1), (-1.4, .85, .62, 0), (0, .95, .6, 0), (1.4, .7, .66, .04), (2.6, .04, .86, .3)]
    for (x0, w0, h0, k0), (x1, w1, h1, k1) in zip(st, st[1:]):
        for s in sides:
            for o, c in ((0, whitewood), (.05, plank)):
                a, b, c_, d = (x0, s*(w0-o), h0), (x1, s*max(0, w1-o), h1), (x1, s*max(0, w1*.6-o), k1+o), (x0, s*(w0*.6-o), k0+o)
                face([a, b, c_, d], c, (0, s if o == 0 else -s, 0))
            face([(x0, s*w0, h0), (x1, s*w1, h1), (x1, s*max(0, w1-.07), h1), (x0, s*(w0-.07), h0)], slip, (0, 0, 1))
        face([(x0, -w0*.6, k0+.05), (x1, -w1*.6, k1+.05), (x1, w1*.6, k1+.05), (x0, w0*.6, k0+.05)], plank, (0, 0, 1))
        face([(x0, -w0*.6, k0), (x1, -w1*.6, k1), (x1, w1*.6, k1), (x0, w0*.6, k0)], whitewood, (0, 0, -1))
    for o in sides:
        face([(-2.5+.0, -.55, .5), (-2.5, .55, .5), (-2.5, .33, .1), (-2.5, -.33, .1)], whitewood, (o, 0, 0))
    for x in (-1.5, .2):
        box(x, 0, .42, .28, 1.5, .05, plank)
    for s in sides:
        bar((-2., s*.3, .5), (1.6, s*.45, .56), .03, log, 5)
    solid(-.2, 0, .3, 4.4, 1.5, .6)


if __name__ == '__main__':
    common.build(PIECES)
