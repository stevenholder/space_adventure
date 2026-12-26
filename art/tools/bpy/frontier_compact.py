"""The Breakwater Compact's building kit (docs/FRONTIER.md, docs/visual/FACTIONS.md): battered pale
concrete and ivory plate, cobalt lintels, paired amber lamps, storm shutters. struct.compact.<piece>.

Blender 4.5 -b --python art/tools/bpy/frontier_compact.py -- [piece ...]      (all, or those named)
"""
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import frontier_kit as fk
from frontier_kit import (Vector, bar, bay, block, box, door, face, fine, lathe, letters, mark, paint, parapet,
                          pipe, point, prism, rail, ramp, sides, slab, solid, stairs, tier, wall, window)

fk.kit('compact')
stone = paint('Harbour concrete', 'bdb3a1', tex='concrete')
foam = paint('Falling water', 'dff2f0', .3, alpha=.72)
sea = paint('Pool water', '1f8f96', .08, .1)
grit = paint('Footing concrete', '8f8a80', tex='concrete')
ivory = paint('Ivory plate', 'ddd2bb', tex='plate')
lining = paint('Ivory lining', 'd6cebb', tex='plaster')
deck = paint('Deck slabs', '8f897d', tex='slabs')
flags = paint('Street slabs', '7d7a73', tex='slabs')
indoor = paint('Indoor floor', '8e8a83', .62, tex='slabs')
blue = paint('Coastguard cobalt', '2a5cc0', .8, .35, tex='plate', span=8)
flag = paint('Cobalt canvas', '2350ad', tex='cloth')
canvas = paint('Pale canvas', 'e6dcc6', tex='cloth')
steel = paint('Harbour steel', '4b5359', tex='steel')
dark = paint('Dark recess', '272d33', .7, .2)
shut = paint('Storm shutter', '7f878a', tex='ribs')
grate = paint('Catwalk plate', '62676a', tex='tread')
ochre = paint('Rescue ochre', 'dc9a26', .45, .1)
orange = paint('Rescue orange', 'dd5f1f', .5, .05)
amber = paint('Beacon amber', 'ffab3d', .3, light=6)
warm = paint('Room light', 'ffdca8', .4, light=3)
lit = paint('Lit window', 'ffd9a0', light=1.1, tex='rooms')
bark = paint('Bark', '7a6857', tex='bark')
glass = paint('Night glass', '1f313c', .12, .5)
clear = paint('Clear glass', '9fc0c4', .08, .1, alpha=.28)
screen = paint('Screen', '6fd8e8', .3, light=1.6)
white = paint('Marking white', 'eee8da', .7)
wood = paint('Bench timber', 'b27c4a', tex='timber')
soil = paint('Planter soil', '4a3a2b', .95)
green = paint('Hedge green', '6f8a3c', tex='leaves')
gold = paint('Hedge gold', 'b39a3f', tex='leaves')
violet = paint('Sail heather', '8f62b8', tex='leaves')
rust = paint('Pipe ochre', 'b8843a', .55, .3)
white_pipe = paint('Pipe ivory', 'd8d1c0', .5, .3)
tar = paint('Road tar', '6b6d6e', tex='tarmac')
rock = paint('Quay rock', '6d6a66', tex='concrete', span=7)
fk.FRAME.update(color=steel, glow=amber)
PIECES = {}


def piece(text):
    def put(f):
        PIECES[f.__name__.rstrip('_')] = (f, text)
        return f
    return put


def off(x, y, turn, a, b):
    """The point a to the side and b ahead of (x, y) for whoever looks towards turn. a is to the RIGHT."""
    t = math.radians(turn)
    return x+b*math.sin(t)+a*math.cos(t), y+b*math.cos(t)-a*math.sin(t)


def flip(o):
    return {**o, 'at': -o['at']}


def hall(x, y, w, d, z, h, out=ivory, inn=lining, n=(), s=(), e=(), w_=(), t=.4, skip=''):
    """fk.room with each opening's `at` as a coordinate from the room's middle: X on n and s, Y on e and w."""
    fk.room(x, y, w, d, z, h, out, inn, [flip(o) for o in n], s, e, [flip(o) for o in w_], t, skip=skip)


# ---- what makes it Compact -------------------------------------------------------------------------

def lamps(x, y, z, turn=0, s=1., gap=1.1):
    """The paired amber lanterns, on their own blocks."""
    for k in sides:
        px, py = off(x, y, turn, k*gap*s, 0)
        box(px, py, z+.14*s, 1.05*s, 1.05*s, .28*s, steel, turn)
        box(px, py, z+.85*s, .78*s, .78*s, 1.15*s, amber, turn)
        box(px, py, z+1.52*s, 1.1*s, 1.1*s, .2*s, steel, turn, bevel=.04*s)
        with fine():
            for a in sides:
                for b in sides:
                    qx, qy = off(px, py, turn, a*.42*s, b*.42*s)
                    box(qx, qy, z+.85*s, .1*s, .1*s, 1.15*s, steel, turn)
                qx, qy = off(px, py, turn, a*.43*s, 0)
                box(qx, qy, z+.85*s, .05*s, .84*s, .08*s, steel, turn)
                qx, qy = off(px, py, turn, 0, a*.43*s)
                box(qx, qy, z+.85*s, .84*s, .05*s, .08*s, steel, turn)


def arch(x, y, z, s, turn, color=white):
    """The Compact's mark, flat on a wall: a solid lintel over an arch."""
    def f(pts):
        face([(*off(x, y, turn, a*s, .0), z+b*s) for a, b in pts], color, (math.sin(math.radians(turn)), math.cos(math.radians(turn)), 0))
    f([(-1, .55), (1, .55), (1, .9), (-1, .9)])
    for k in sides:
        f([(k, .45), (k, -.8), (k*.62, -.8), (k*.62, .0), (k*.3, .45)])


def banner(x, y, z, turn, w=1.6, h=5., name='banner'):
    """Cobalt canvas from a yard at height z, its foot cut to a point; it hangs .25 before (x, y)."""
    with fine():
        px, py = off(x, y, turn, 0, .2)
        box(px, py, z+.05, w+.3, .5, .14, steel, turn)
    with mark(name):
        t = math.radians(turn)
        o = (math.sin(t), math.cos(t), 0)
        for q, c in ((.3, flag),):
            pts = [(-w/2, 0), (w/2, 0), (w/2, -h+w*.4), (0, -h), (-w/2, -h+w*.4)]
            for side in sides:
                face([(*off(x, y, turn, a, q+side*.015), z+b) for a, b in pts], c, tuple(side*v for v in o))
        px, py = off(x, y, turn, 0, .33)
        arch(px, py, z-w*.85, w*.3, turn)
        for i in range(2):
            face([(*off(x, y, turn, a, .33), z+b) for a, b in
                  [(-w*.3, -h+w*(.95+.28*i)), (0, -h+w*(.62+.28*i)), (w*.3, -h+w*(.95+.28*i)), (w*.3, -h+w*(1.07+.28*i)), (0, -h+w*(.74+.28*i)), (-w*.3, -h+w*(1.07+.28*i))]], white, o)


def lintel(x, y, z, w, turn, h=.7, d=.5, light=True):
    """The heavy cobalt lintel over a way in."""
    px, py = off(x, y, turn, 0, d/2)
    box(px, py, z+h/2, w, d, h, blue, turn, bevel=.07)
    with fine():
        for k in sides:
            qx, qy = off(px, py, turn, k*(w/2-.18), .03)
            box(qx, qy, z+h/2, .22, d+.06, h+.1, steel, turn)
        if light:
            qx, qy = off(px, py, turn, 0, 0)
            box(qx, qy, z-.03, w*.6, .22, .08, amber, turn)


def cope(x0, y0, x1, y1, z, color=ivory, h=.9, over=.45, gaps=()):
    """The chamfered storm eave round a roof: leans out, then in. Its solid is the parapet inside.
    gaps: (side n s e w, from, to), in metres along X or Y, where one steps over it."""
    rings = [(0, z-.25), (over, z+.25), (over, z+h-.3), (over-.3, z+h), (-.35, z+h), (-.35, z)]
    for key, sx, sy, lo, hi in (('s', 0, -1, x0, x1), ('n', 0, 1, x0, x1), ('w', -1, 0, y0, y1), ('e', 1, 0, y0, y1)):
        def p(q, zz, s, end):
            s += end*q                                 # the corners are mitred
            return (s, (y0-q if sy < 0 else y1+q), zz) if sy else ((x0-q if sx < 0 else x1+q), s, zz)
        at, last = lo, 0
        for g0, g1 in sorted((g[1], g[2]) for g in gaps if g[0] == key)+[(hi, hi)]:
            ea, eb = (-1 if at == lo else 0), (1 if g0 == hi else 0)
            if g0-at > .05:
                for (a, za), (b, zb) in zip(rings, rings[1:]):
                    out = (sx, sy, .2) if zb > za and b >= a else (sx, sy, .8) if a > 0 and b > 0 else (0, 0, 1) if za == zb else (-sx, -sy, 0)
                    face([p(a, za, at, ea), p(a, za, g0, eb), p(b, zb, g0, eb), p(b, zb, at, ea)], color, out)
                for s, e, k in ((at, ea, -1), (g0, eb, 1)):
                    if not e:
                        face([p(q, zz, s, 0) for q, zz in rings], color, (abs(sy)*k, abs(sx)*k, 0))
                m, w = (at+g0)/2, g0-at+(over if ea else 0)+(over if eb else 0)
                solid(*((m, y0 if sy < 0 else y1) if sy else (x0 if sx < 0 else x1, m)), z+h/2, *((w, .7) if sy else (.7, w)), h)
            at = g1


def pier(x, y, z0, z1, turn=0, w=1.2, d=1.3, color=stone, hard=True):
    """A buttress that leans back into its wall; (x, y) is on the wall, it stands out by d at the foot."""
    r = [(-w/2, 0), (w/2, 0), (w/2, d), (-w/2, d)]
    q = [(-w*.42, 0), (w*.42, 0), (w*.42, d*.32), (-w*.42, d*.32)]
    pts = [(*off(x, y, turn, a, b), z0) for a, b in r]+[(*off(x, y, turn, a, b), z1) for a, b in q]
    fk.shape(pts, [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], color, .05)
    if hard:
        px, py = off(x, y, turn, 0, d*.33)
        solid(px, py, (z0+z1)/2, w, d*.66, z1-z0, turn)
        px, py = off(x, y, turn, 0, d*.45)
        solid(px, py, z0+(z1-z0)*.2, w, d*.9, (z1-z0)*.4, turn)


def glazing(a, b, z0, z1, every=1.6, rows=1, pane=clear, back=None, hard=True):
    """A curtain of glass in steel between two plan points."""
    a, b = Vector((*a, 0)), Vector((*b, 0))
    u, m, long = (b-a).normalized(), (a+b)/2, (b-a).length
    turn = math.degrees(math.atan2(u.y, -u.x))
    box(m.x, m.y, (z0+z1)/2, long, .06, z1-z0, pane, turn)
    if hard:
        solid(m.x, m.y, (z0+z1)/2, long, .12, z1-z0, turn)
    n = max(1, round(long/every))
    with fine():
        for i in range(n+1):
            p = a+u*long*i/n
            box(p.x, p.y, (z0+z1)/2, .12, .24, z1-z0, steel, turn)
        for j in range(rows+1):
            box(m.x, m.y, z0+(z1-z0)*j/rows, long, .2, .12, steel, turn)


def pane(x, y, z, w, h, turn, color=glass, sill=True, deep=.12):
    """A shut window on a solid wall: glass behind a steel frame that stands proud."""
    face([(*off(x, y, turn, a*w/2, .03), z+b*h/2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], color,
         (math.sin(math.radians(turn)), math.cos(math.radians(turn)), 0))
    with fine():
        for a, b, p, q in ((0, h/2, w+.2, .12), (0, -h/2, w+.2, .12), (-w/2, 0, .12, h), (w/2, 0, .12, h)):
            px, py = off(x, y, turn, a, deep/2)
            box(px, py, z+b, p, deep, q, steel, turn)
        if w > 1.9:
            px, py = off(x, y, turn, 0, .05)
            box(px, py, z, .08, .08, h, steel, turn)


def panes(a, b, z, h, turn, n, w, seed=0, share=3):
    """A row of n shut windows between two plan points, some lit."""
    for i in range(n):
        t = (i+.5)/n
        pane(a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t, z, w, h, turn, lit if (i*7+seed*5+3) % 5 < share-1 else glass)


# ---- greenery -----------------------------------------------------------------------------------------

def bush(x, y, z, r, kind='small', seed=0):
    fk.shrub(x, y, z, r, kind, seed)


def bed(x0, y0, x1, y1, z, h=.55, color=stone, seed=0, hard=True, tall=.8):
    """A planter: concrete rim, soil, and clumps of hedge, gold grass and heather."""
    x, y, w, d = (x0+x1)/2, (y0+y1)/2, x1-x0, y1-y0
    for cx, cy, a, b in ((x, y0+.09, w, .18), (x, y1-.09, w, .18), (x0+.09, y, .18, d-.36), (x1-.09, y, .18, d-.36)):
        box(cx, cy, z+h/2, a, b, h, color)
    face([(x0+.1, y0+.1, z+h-.08), (x1-.1, y0+.1, z+h-.08), (x1-.1, y1-.1, z+h-.08), (x0+.1, y1-.1, z+h-.08)], soil, (0, 0, 1))
    if hard:
        solid(x, y, z+h/2, w, d, h)
    n = max(2, round(max(w, d)/.95))
    m = max(1, round(min(w, d)/1.2))
    for i in range(n):
        for j in range(m):
            k = i*3+j*5+seed
            a, b = (i+.5+.2*math.sin(k*2.3))/n, (j+.5+.2*math.cos(k*3.1))/m
            px, py = (x0+w*a, y0+d*b) if w >= d else (x0+w*b, y0+d*a)
            kind = ('small', 'grass', 'leaf', 'heather', 'small', 'grass', 'heather')[k % 7]
            bush(px, py, z+h-.12, (.5+.16*((k*53) % 7)/7)*tall, kind, k)


# ---- furniture: every piece is cover --------------------------------------------------------------------

def case(x, y, z, w, d, h, color=ivory, turn=0, hard=True):
    box(x, y, z+h/2, w-.04, d-.04, h-.04, color, turn, bevel=.03)
    with fine():
        for q in (.04, h-.04):
            box(x, y, z+q, w, d, .08, steel, turn)
        for a in sides:
            px, py = off(x, y, turn, a*(w/2-.06), 0)
            box(px, py, z+h/2, .12, d, h, steel, turn)
    if hard:
        solid(x, y, z+h/2, w, d, h, turn)


def desk(x, y, z, turn=0, w=1.8, console=True):
    """One works on the side that `turn` looks away from; the screens stand towards turn."""
    box(x, y, z+.74, w, .8, .07, lining, turn)
    for k in sides:
        px, py = off(x, y, turn, k*(w/2-.08), 0)
        box(px, py, z+.36, .08, .7, .72, steel, turn)
    px, py = off(x, y, turn, 0, .33)
    box(px, py, z+.4, w-.2, .05, .6, steel, turn)
    if console:
        n = max(1, int(w/.85))
        with fine():
            for i in range(n):
                px, py = off(x, y, turn, (i-(n-1)/2)*.8, .2)
                box(px, py, z+1.1, .7, .06, .46, dark, turn)
                qx, qy = off(px, py, turn, 0, -.04)
                box(qx, qy, z+1.1, .62, .02, .38, screen, turn)
                box(px, py, z+.83, .1, .1, .14, steel, turn)
    solid(x, y, z+.4, w, .8, .8, turn)


def rack(x, y, z, turn=0, w=2.7, h=2.3, load=3, seed=0):
    """Steel shelving with cases: full cover."""
    for k in sides:
        for j in sides:
            px, py = off(x, y, turn, k*(w/2-.05), j*.48)
            box(px, py, z+h/2, .1, .1, h, steel, turn)
    for i in range(3):
        box(x, y, z+.15+i*(h-.2)/2, w, 1.06, .08, ochre if i < 2 else steel, turn)
    with fine():
        for i in range(2):
            for j in range(load):
                k = (i*5+j*3+seed) % 7
                if k == 4:
                    continue
                cw, ch = w/load*.8, .5+.09*k % .4
                px, py = off(x, y, turn, (j-(load-1)/2)*w/load, 0)
                box(px, py, z+.19+i*(h-.2)/2+ch/2, cw, .8, ch, (ivory, blue, orange, lining, steel, ivory, ochre)[k], turn, bevel=.03)
    solid(x, y, z+h/2, w, 1.1, h, turn)


def lockers(x, y, z, turn=0, n=4, color=blue):
    w = n*.6
    box(x, y, z+1, w, .55, 2, color, turn)
    with fine():
        for i in range(n):
            px, py = off(x, y, turn, (i-(n-1)/2)*.6, .285)
            box(px, py, z+1, .54, .03, 1.86, lining if i % 2 else color, turn)
            qx, qy = off(px, py, turn, .2, .03)
            box(qx, qy, z+1.05, .04, .04, .2, steel, turn)
    solid(x, y, z+1, w, .55, 2, turn)


def bench(x, y, z, turn=0, w=2.4):
    box(x, y, z+.44, w, .5, .1, wood, turn)
    for k in sides:
        px, py = off(x, y, turn, k*(w/2-.25), 0)
        box(px, py, z+.2, .14, .44, .4, steel, turn)
    solid(x, y, z+.25, w, .5, .5, turn)


def table(x, y, z, w=1.8, d=.9, turn=0, seats=True):
    box(x, y, z+.74, w, d, .07, wood, turn)
    box(x, y, z+.37, .3, .3, .72, steel, turn)
    solid(x, y, z+.4, w, d, .8, turn)
    if seats:
        with fine():
            for k in sides:
                for i in sides:
                    px, py = off(x, y, turn, i*w*.25, k*(d/2+.35))
                    box(px, py, z+.42, .42, .42, .08, blue, turn)
                    box(px, py, z+.2, .1, .1, .4, steel, turn)


def cot(x, y, z, turn=0, color=canvas, med=False):
    """A bed, its head towards turn."""
    box(x, y, z+.42, 1, 2.1, .18, color, turn, bevel=.05)
    box(x, y, z+.26, .96, 2.04, .12, steel, turn)
    with fine():
        px, py = off(x, y, turn, 0, .8)
        box(px, py, z+.56, .7, .36, .12, white, turn, bevel=.04)
        px, py = off(x, y, turn, 0, -.3)
        box(px, py, z+.52, 1.02, 1.3, .05, blue, turn)
        for a in sides:
            for b in sides:
                px, py = off(x, y, turn, a*.42, b*.95)
                box(px, py, z+.12, .08, .08, .24, steel, turn)
        if med:
            px, py = off(x, y, turn, .75, .8)
            box(px, py, z+.9, .08, .08, 1.8, steel, turn)
            box(px, py, z+1.4, .5, .1, .38, dark, turn)
            qx, qy = off(px, py, turn, 0, -.06)
            box(qx, qy, z+1.4, .44, .02, .32, screen, turn)
    solid(x, y, z+.3, 1, 2.1, .6, turn)


def light(x, y, z, turn=0, w=2.4):
    """A strip under a ceiling at z."""
    with fine():
        box(x, y, z-.08, w, .34, .12, steel, turn)
        box(x, y, z-.16, w-.16, .22, .05, warm, turn)


def vent(x, y, z, w=1.8, d=1.4, h=1.1, turn=0):
    """Roof plant: cover up there."""
    box(x, y, z+h/2, w, d, h, ivory, turn, bevel=.06)
    with fine():
        for k in range(4):
            px, py = off(x, y, turn, 0, d/2+.01)
            box(px, py, z+.2+k*(h-.35)/4, w*.8, .06, .1, steel, turn, tilt=-20)
        lathe(x, y, [(min(w, d)*.32, z+h), (min(w, d)*.32, z+h+.15)], dark, 10, False)
    solid(x, y, z+h/2, w, d, h, turn)


def mast(x, y, z, h=6., dish=True):
    bar((x, y, z), (x, y, z+h), .09, steel, 6)
    with fine():
        for i in range(3):
            q = z+h*(.45+.2*i)
            bar((x-.7+.18*i, y, q), (x+.7-.18*i, y, q), .04, steel, 4)
        box(x, y, z+h+.1, .2, .2, .25, amber)
        if dish:
            lathe(x+.5, y, [(.0, z+h*.4), (.35, z+h*.4+.08), (.55, z+h*.4+.3)], ivory, 10)


def pump(x, y, z, turn=0, s=1.):
    """A big pump: motor, volute, two flanged pipes. 3.2 x 1.6."""
    def o(a, b, c):
        px, py = off(x, y, turn, a*s, b*s)
        return px, py, z+c*s
    box(*o(0, 0, .15), 3.2*s, 1.5*s, .3*s, steel, turn)
    a, b = Vector(o(-1.4, 0, .95)), Vector(o(.25, 0, .95))
    fk.sk.tube([a, b], .52*s, blue, 14, smooth=True)
    with fine():
        for i in range(5):
            c = a+(b-a)*(.15+.17*i)
            fk.sk.tube([c, c+(b-a).normalized()*.05*s], .58*s, steel, 14)
        box(*o(-.6, 0, 1.55), .7*s, .5*s, .3*s, steel, turn)
    fk.sk.tube([Vector(o(.35, 0, .95)), Vector(o(1.15, 0, .95))], .72*s, ivory, 16, smooth=True)
    fk.sk.tube([Vector(o(.25, 0, .95)), Vector(o(.35, 0, .95))], .8*s, ochre, 16)
    pipe([o(.75, 0, 1.5), o(.75, 0, 2.6)], .28*s, white_pipe, 10)
    pipe([o(1.1, 0, .95), o(1.75, 0, .95)], .34*s, white_pipe, 10)
    px, py, _ = o(0, 0, 0)
    solid(px, py, z+.8*s, 3.2*s, 1.5*s, 1.6*s, turn)


def genset(x, y, z, turn=0, w=3.4):
    """A generator in its housing, full cover."""
    box(x, y, z+1.05, w, 1.6, 1.9, ivory, turn, bevel=.08)
    box(x, y, z+.1, w+.2, 1.7, .2, steel, turn)
    px, py = off(x, y, turn, 0, 0)
    box(px, py, z+1.7, w+.03, 1.63, .24, blue, turn)
    with fine():
        for k in sides:
            px, py = off(x, y, turn, w*.2, k*.82)
            for i in range(6):
                box(px, py, z+.5+i*.16, w*.42, .05, .08, steel, turn, tilt=20*k)
            px, py = off(x, y, turn, -w*.28, k*.82)
            box(px, py, z+1, .8, .05, .5, dark, turn)
            box(px, py, z+1.05, .5, .08, .2, screen, turn)
        px, py = off(x, y, turn, w*.3, 0)
        lathe(px, py, [(.16, z+2), (.16, z+2.9)], steel, 8)
    solid(x, y, z+1, w, 1.6, 2, turn)


def plinth(x0, y0, x1, y1, floor=indoor, lip=.35):
    """The footing: a floor at 0.08 and a grit kerb that reaches down."""
    fk.footing(x0, y0, x1, y1, grit, floor, lip=lip)


def shutter(x, y, z, w, h, turn):
    """A storm shutter, closed, on a wall."""
    box(*off(x, y, turn, 0, .06), z+h/2, w, .12, h, shut, turn)
    with fine():
        for k in sides:
            px, py = off(x, y, turn, k*(w/2+.08), .1)
            box(px, py, z+h/2, .16, .24, h+.1, steel, turn)
        px, py = off(x, y, turn, 0, .14)
        box(px, py, z+h+.12, w+.4, .34, .3, steel, turn, bevel=.05)


# ==== homes ============================================================================================

@piece('Terrace house for one family: living room below, bedroom and a sun terrace above')
def home():
    plinth(-6, -5, 6, 5)
    hall(0, 0, 12, 10, 0, 4, stone, lining,
         n=[door(3.2, leaf=blue), window(-2.2, 4.4, 1.9, .9, pane=clear, bars=2)],
         s=[door(-1.6, leaf=blue), window(4, 1.8), window(1.6, 2.4, 1, 1.6, pane=clear, bars=1)],
         e=[window(-2, 1.8), window(2.4, 1.8, pane=clear)], w_=[window(3.1, 1.6)])
    slab(-6, -5, 6, 5, 4.2, deck, .3, lining, stone, holes=[(-5.6, -3.2, -3.9, 2.6)])
    hx, hy = stairs(-4.75, 3.1, fk.FLOOR, 4.2, 180, steel, hand=ochre, rails='l', step=wood)
    rail([(-3.9, -2.9), (-3.9, 2.6), (-5.5, 2.6)], 4.2, ochre)
    # Above: set back, ivory plate; the terrace before it.
    hall(-.6, -1.3, 10.8, 7.4, 4.2, 3.8, ivory, lining,
         n=[door(1.8, leaf=blue), window(-1.6, 3.2, 1.9, .7, pane=clear, bars=1)],
         s=[window(2.8, 2.2, 1.4, 1, pane=clear), window(-2, 1.6)], e=[window(-1, 2)], w_=[window(1.5, 1.6, pane=clear)])
    slab(-6, -5, 4.8, 2.4, 8.3, deck, .3, lining, ivory)
    cope(-6, -5, 4.8, 2.4, 8.3)
    parapet(-6, 2.4, 6, 5, 4.2, stone, cap=ivory, t=.3, gaps=[('s', -6, 6)])
    parapet(4.8, -5, 6, 2.4, 4.2, stone, cap=ivory, t=.3, gaps=[('n', 4.8, 6), ('w', -5, 2.4)])
    for x in (-5.5, .4, 5.5):
        pier(x, 5, -1.5, 4.7, 0, 1, 1.0)
        pier(x-(x == .4)*.55, -5, -1.5, 4.7, 180, 1, .9)
    lintel(3.2, 5.05, 2.95, 2.8, 0, .6, .9)
    lintel(-1.6, -5.05, 2.85, 2.6, 180, .5, .6)
    box(-.6, 2.45, 7.75, 10.9, .2, .5, blue)
    bed(-5.4, 3.5, -.6, 4.6, 4.2, seed=2)
    bed(.6, 3.6, 5.6, 4.6, 4.2, seed=5)
    bed(-4.8, -4, 1.2, -1.4, 8.3, .5, seed=1, tall=1.1)
    vent(3.2, -3.4, 8.3, 1.5, 1.2, 1)
    # The living room, and upstairs.
    with fine():
        for x, y in ((0, 1.5), (0, -2.5)):
            light(x, y, 3.9)
            light(x+.8, y-.9, 8)
        box(1.9, -4.4, .56, 5.6, .7, .9, blue, bevel=.02)
        box(1.9, -4.4, 1.04, 5.7, .76, .06, lining)
        box(4.6, -4.62, 2.5, 1.6, .32, .7, ivory)
        for i in range(3):
            box(.2+i*.5, -4.4, 1.2, .16, .16, .26, (orange, ochre, steel)[i])
        box(2.6, 1.4, .12, 3.6, 3, .05, flag)
    solid(1.9, -4.4, .55, 5.6, .7, 1)
    table(2.7, -1.5, .08, 2, .9)
    box(4.9, 1.6, .5, .9, 2.6, .42, blue, bevel=.08)
    box(5.3, 1.6, .85, .3, 2.6, .7, blue, bevel=.08)
    solid(5, 1.6, .5, .9, 2.6, .84)
    rack(1.2, 4, .08, 0, 1.4, 2.2, 2, 3)
    cot(3.4, -3.6, 4.2, 180)
    cot(.6, -3.6, 4.2, 180)
    lockers(-2.6, -4.4, 4.2, 0, 3)
    desk(3.9, .9, 4.2, 90, 1.6)
    point('door', 3.2, 4.8, .08)
    point('door.2', -1.6, -4.8, .08, 180)
    point('work.1', 1.9, -3.4, .08, 180)
    point('post.1', 3, 4.2-.9, 4.2)
    point('spawn', -.6, 1.6, .08)


@piece('Stepped corner house over a workshop front, shut')
def villa():
    fk.block(0, 0, -1.5, 4, 16, 11, stone)
    tier(0, 0, -1.5, .5, 16.8, 11.8, 16.5, 11.5, grit)
    slab(-8, -5.5, 8, 5.5, 4.3, deck, .3, stone, stone)
    parapet(-8, -5.5, 8, 5.5, 4.3, stone, cap=ivory)
    fk.block(-1.5, -1, 4.3, 8, 12.2, 8.6, ivory)
    slab(-7.6, -5.3, 4.6, 3.3, 8.3, deck, .3, ivory, ivory)
    cope(-7.6, -5.3, 4.6, 3.3, 8.3)
    fk.block(-3.6, -2.2, 8.3, 11.6, 6.6, 5, ivory)
    slab(-6.9, -4.7, -.3, .3, 11.9, deck, .3, ivory)
    cope(-6.9, -4.7, -.3, .3, 11.9, h=.7, over=.35)
    for x in (-7.4, -2.4, 2.6, 7.4):
        pier(x, 5.5, -1.5, 5.2, 0, 1.1, 1.1)
        pier(x, -5.5, -1.5, 5.2, 180, 1.1, .9)
    shutter(-4.9, 5.5, 0, 3.4, 3.1, 0)
    pane(.1, 5.5, 2.1, 3.2, 1.9, 0, lit)
    box(5, 5.6, 1.25, 1.5, .1, 2.5, blue)
    lintel(5, 5.5, 2.75, 2.6, 0)
    lintel(-4.9, 5.5, 3.35, 4, 0, .5, .8)
    panes((-7.4, 3.3), (4.4, 3.3), 6.4, 1.5, 0, 4, 2.1, 1)
    panes((-7.4, -5.3), (4.4, -5.3), 6.4, 1.4, 180, 4, 1.7, 2)
    panes((-7, -5.5), (7, -5.5), 2.3, 1.3, 180, 4, 1.8, 3)
    panes((-6.9, .3), (-.3, .3), 10, 1.4, 0, 2, 2.2, 4)
    for s in sides:
        panes((s*8, -4.5), (s*8, 4.5), 2.3, 1.3, 90*s, 2, 1.8, 5+s)
    panes((4.6, -4.4), (4.6, 2.4), 6.4, 1.4, 90, 2, 1.8, 3)
    panes((-7.6, -4.4), (-7.6, 2.4), 6.4, 1.4, 270, 2, 1.8, 6)
    box(-1.5, 3.36, 7.75, 12.3, .16, .45, blue)
    bed(-7, 4, 1.6, 5.1, 4.3, seed=4)
    bed(5.2, -4.6, 7.4, 3.4, 4.3, seed=7, tall=1.2)
    bed(.6, -4.8, 4, 2.6, 8.3, .5, seed=3, tall=1.2)
    vent(-5.4, -3.2, 11.9, 1.6, 1.3, 1)
    mast(-1.6, -3.6, 11.9, 4)


@piece('Terrace flats, four storeys with planted balconies, shut')
def flats():
    W, D = 22, 12
    fk.block(0, 0, -1.5, 16, W, D, stone)
    tier(0, 0, -1.5, .6, W+.8, D+.8, W+.5, D+.5, grit)
    slab(-W/2, -D/2, W/2, D/2, 16.3, deck, .3, stone)
    cope(-W/2, -D/2, W/2, D/2, 16.3)
    for x in (-10.4, -3.7, 3.7, 10.4):
        for s in sides:
            pier(x, s*D/2, -1.5, 16.2, 0 if s > 0 else 180, 1.2, 1.5)
    for j in range(4):
        z = 4*j
        for s in sides:
            t = 0 if s > 0 else 180
            for i, x in enumerate((-7.05, 0, 7.05)):
                if j == 0 and i == 1 and s > 0:
                    glazing((x+1.6, D/2+.02), (x-1.6, D/2+.02), 0, 2.9, 1.1, 1, lit, hard=False)
                    lintel(x, D/2, 2.95, 4.6, 0, .8, 1.2)
                    continue
                if j:
                    box(x, s*(D/2+.75), z+.02, 5.4, 1.5, .24, stone, hard=True)
                    box(x, s*(D/2+1.42), z+.62, 5.4, .16, 1, (ivory, blue, ivory)[(i+j) % 3], hard=True)
                    with fine():
                        for k in range(4):
                            bush(x-1.8+k*1.2, s*(D/2+1.15), z+.95, .4, ('small', 'heather', 'grass', 'leaf')[(k+i+j) % 4], k+j)
                pane(x-1.1, s*D/2, z+1.45, 2.4, 2.3, t, lit if (i*3+j*5+s) % 4 < 2 else glass)
                pane(x+1.5, s*D/2, z+1.65, 1.6, 1.5, t, lit if (i+j*3+s) % 5 < 2 else glass)
    for s in sides:
        for j in range(4):
            panes((s*W/2, -4.4), (s*W/2, 4.4), 4*j+2.2, 1.6, 90*s, 2, 1.7, j+s*2)
        banner(s*(W/2+.05), 0, 14.8, 90*s, 1.6, 6)
    fk.block(4.5, -1, 16.3, 19.3, 6, 6, ivory)
    slab(1.5, -4, 7.5, 2, 19.5, deck, .2, ivory)
    cope(1.5, -4, 7.5, 2, 19.5, h=.6, over=.3)
    bed(-9.6, -4.6, .4, -1.6, 16.3, seed=2, tall=1.4)
    bed(-9.6, 2, .4, 4.6, 16.3, seed=8, tall=1.2)
    vent(9.2, 2.6, 16.3)
    mast(9.3, -4, 16.3, 5)


@piece('Row of three shops with rooms over them; the middle one is open')
def row():
    plinth(-10.5, -5, 10.5, 5)
    # Left and right are solid; the shop between them is entered from both streets.
    for s in sides:
        fk.block(s*7, 0, -1.5, 4, 7, 10, stone)
        glazing((s*7+2.6, 5.03), (s*7-2.6, 5.03), .5, 2.9, 1.3, 1, lit, hard=False)
        box(s*7, 5.1, .3, 5.6, .3, .5, blue)
        panes((s*7-3, -5), (s*7+3, -5), 2.2, 1.4, 180, 2, 1.6, s)
        panes((s*10.5, -4), (s*10.5, 4), 2.2, 1.4, 90*s, 2, 1.8, s)
    fk.wall((-3.5, -4.8), (3.5, -4.8), 0, 4, stone, lining, [door(-1.9, leaf=blue), window(1.4, 2)])
    fk.wall((3.5, 4.8), (-3.5, 4.8), 0, 4, stone, lining, [door(1.9, 1.8, leaf=blue), window(-1.2, 3, 1.7, 1)])
    slab(-10.5, -5, 10.5, 5, 4.3, deck, .3, lining, stone)
    fk.block(-5.4, -.9, 4.3, 7.9, 9.8, 7.5, ivory)
    slab(-10.5, -4.7, -.5, 2.9, 8.2, deck, .3, ivory)
    cope(-10.5, -4.7, -.5, 2.9, 8.2)
    fk.block(5.4, -1.4, 4.3, 11.4, 9.8, 6.5, ivory)
    slab(.5, -4.7, 10.5, 1.9, 11.7, deck, .3, ivory)
    cope(.5, -4.7, 10.5, 1.9, 11.7)
    parapet(-10.5, -5, 10.5, 5, 4.3, stone, cap=ivory)
    panes((-10, 2.9), (-1, 2.9), 6.2, 1.5, 0, 3, 2, 1)
    panes((1, 1.9), (10, 1.9), 6.2, 1.5, 0, 3, 2, 2)
    panes((1, 1.9), (10, 1.9), 9.8, 1.5, 0, 3, 2, 4)
    panes((-10, -4.7), (-1, -4.7), 6.2, 1.4, 180, 3, 1.7, 3)
    for z in (6.2, 9.8):
        panes((1, -4.7), (10, -4.7), z, 1.4, 180, 3, 1.7, int(z))
        panes((10.3, -4), (10.3, 1.4), z, 1.4, 90, 2, 1.6, int(z))
    for x in (-10, -3.5, 3.5, 10):
        pier(x, 5, -1.5, 4.9, 0, .9, .9)
        pier(x, -5, -1.5, 4.9, 180, .9, .8)
    for i, x in enumerate((-7, 0, 7)):     # awnings
        with mark('awning'):
            for k in range(6):
                a, b = x-2.7+k*.9, x-1.8+k*.9
                face([(a, 5.05, 3.75), (b, 5.05, 3.75), (b, 6.9, 3.05), (a, 6.9, 3.05)], (flag, canvas)[(k+i) % 2], (0, .3, 1))
                face([(a, 6.9, 3.05), (b, 6.9, 3.05), (b, 6.9, 2.8), (a, 6.9, 2.8)], (flag, canvas)[(k+i) % 2], (0, 1, 0))
        with fine():
            for s in sides:
                bar((x+s*2.6, 5, 2.9), (x+s*2.6, 6.85, 3.02), .035, steel, 5)
    bed(-9.8, 3.4, -.8, 4.5, 4.3, seed=3)
    bed(1.4, 2.6, 9.8, 4.5, 4.3, seed=6)
    bed(-9.4, -3.8, -4, .4, 8.2, .5, seed=9, tall=1.2)
    vent(8.6, -3.2, 11.7)
    vent(3, -3, 11.7, 1.4, 1.2, .9)
    # The shop: a counter, racks of goods, a store behind.
    fk.wall((3.4, -1.6), (-1.2, -1.6), .08, 3.9, lining, t=.2)
    box(.4, .6, .55, 3.4, .7, .95, wood)
    solid(.4, .6, .55, 3.4, .7, .95)
    rack(2.4, -1.1, .08, 0, 1.9, 2.3, 2, 1)
    rack(-3, 1.6, .08, 90, 2.4, 2.1, 3, 4)
    rack(2.2, -3.2, .08, 0, 2.2, 2.3, 2, 2)
    light(0, 2, 3.95)
    light(0, -3.2, 3.95)
    point('door', -1.9, 4.8, .08)
    point('door.2', -1.9, -4.8, .08, 180)
    point('work.1', .3, -.4, .08)
    point('stock.1', -.6, -3.4, .08)


# ==== work ===============================================================================================

def crown_wall(w, d, z, h=.9, over=.45, color=ivory, x=0, y=0, floor=deck, holes=(), gaps=()):
    """A flat roof with the storm eave round it; its top is z."""
    slab(x-w/2, y-d/2, x+w/2, y+d/2, z, floor, .3, lining, stone, holes)
    cope(x-w/2, y-d/2, x+w/2, y+d/2, z, color, h, over, gaps)


def gate_front(x, y, turn, w=5.6, h=4.8):
    """What stands round a truck bay: two buttresses, the lintel, guards for the wheels."""
    for k in sides:
        px, py = off(x, y, turn, k*(w/2+.95), 0)
        pier(px, py, -1.5, h+1.6, turn, 1.3, 1.4)
        px, py = off(x, y, turn, k*(w/2+.42), .55)
        block(px, py, 0, 1.1, .3, .3, ochre, turn)
    lintel(x, y, h+.35, w+3.4, turn, 1.1, 1.5)


def strips(points, z, turn=0, w=2.4):
    for x, y in points:
        light(x, y, z, turn, w)


def pallet_spot(n, x, y, z=fk.FLOOR, turn=0):
    """A painted square where a pallet of supplies stands."""
    with fine():
        for a, b, w, d in ((0, .75, 1.6, .08), (0, -.75, 1.6, .08), (.76, 0, .08, 1.5), (-.76, 0, .08, 1.5)):
            px, py = off(x, y, turn, a, b)
            box(px, py, z+.008, w, d, .012, ochre, turn)
    point('stock.%d' % n, x, y, z, turn)


def girder(a, b, z, color=ochre):
    """An overhead crane beam with its trolley and hook."""
    a, b = Vector((*a, z)), Vector((*b, z))
    m, v = (a+b)/2, b-a
    turn = math.degrees(math.atan2(v.x, v.y))
    for q in (.28, -.28):
        box(m.x, m.y, z+q, .5, v.length, .1, color, turn)
    box(m.x, m.y, z, .14, v.length, .5, color, turn)
    c = a+v*.36
    with fine():
        box(c.x, c.y, z-.42, .9, .8, .4, steel, turn)
        bar((c.x, c.y, z-.6), (c.x, c.y, z-1.9), .03, dark, 5)
        box(c.x, c.y, z-2, .26, .16, .34, ochre, turn)


@piece('Rescue garage: two truck bays, a workshop with an overhead crane, offices on two floors, a way to the roof')
def garage():
    H = 8.0
    plinth(-15, -10, 15, 10)
    hall(0, 0, 30, 20, 0, H, stone, lining,
         n=[bay(-9.6, shutter=shut), bay(-1.2, shutter=shut), door(8.2, 1.8, leaf=blue), window(12, 2.4, 1.3, 1.1, pane=clear, bars=1)],
         s=[door(-12.6, leaf=blue), window(-5, 3, 1.2, 5), window(1, 3, 1.2, 5), window(10, 3, 1.2, 5)],
         e=[door(-6, leaf=blue), window(2, 2.4), window(6.5, 1.8)], w_=[window(-1, 2.6), window(5, 2.6, 1, 5.2)])
    for x, w in ((10, 3), (-9.6, 4.4), (-1.2, 4.4)):
        pane(x, 10, 6.4, w, 1.3, 0, lit)
    crown_wall(30, 20, H+.3, 1.25, .75, holes=[(7.2, -5.2, 9.2, 1.2)])
    gate_front(-9.6, 10, 0)
    gate_front(-1.2, 10, 0)
    lintel(8.2, 10, 3, 3.2, 0, .7, 1.2)
    for x in (-14.3, 5, 14.3):
        pier(x, 10, -1.5, H+.2, 0, 1.3, 1.5)
        pier(x, -10, -1.5, H+.2, 180, 1.3, 1.3)
    for s in sides:
        for y in (-9, 0.4, 9):
            pier(s*15, y, -1.5, H+.2, 90*s, 1.2, 1.2)
    with mark('sign'):
        box(-5.4, 10.35, 7.35, 1.9, .12, 1.7, blue, bevel=.04)
        arch(-5.4, 10.43, 7.4, .7, 0)
    letters('RESCUE GARAGE', 9.8, 10.02, 5.2, .9, 0, blue)
    lamps(-14, 9, H+1.2, 0, .8)
    lamps(14, 9, H+1.2, 0, .8)
    # The offices: x 5..15 on two floors, behind a wall with two ways through on each.
    fk.wall((4.9, -9.6), (4.9, 9.6), .08, 4, lining, openings=[door(5.6, 1.8, 2.6), door(-3, 1.6, 2.6), window(1.2, 3, 1.2, 1.1)], t=.3)
    fk.wall((4.9, -9.6), (4.9, 9.6), 4.3, 3.7, lining, openings=[door(-7.9, 1.6, 2.6), window(-2, 3.4, 1.3, 1), window(4.6, 3.4, 1.3, 1)], t=.3)
    slab(5.05, -9.6, 14.6, 9.6, 4.2, indoor, .25, lining, holes=[(12.6, -.7, 14.4, 5.6)])
    # Up to the gallery from the hall, and round its back; from the offices to the roof.
    stairs(3.9, -.4, fk.FLOOR, 4.2, 180, steel, hand=ochre, rails='r', step=grate)
    slab(-14.6, -9.6, 4.75, -7.9, 4.2, grate, .16, steel)
    slab(3, -7.9, 4.75, -6.4, 4.2, grate, .16, steel)
    rail([(3, -6.4), (3, -7.9), (-14.6, -7.9)], 4.2, ochre)
    for x in (-10, -5, 0):
        box(x, -8, 2.1, .16, .16, 4, steel, hard=True)
    stairs(13.5, 6.1, fk.FLOOR, 4.2, 180, steel, hand=ochre, rails='r', step=grate)
    rail([(12.6, .4), (12.6, 5.6), (14.5, 5.6)], 4.2, ochre)
    hx, hy = stairs(8.2, -5.2, 4.2, H+.3, 0, steel, hand=ochre, rails='lr', step=grate)
    # The hall at work.
    girder((-14.4, 2.6), (4.6, 2.6), 7.2)
    strips([(-9.6, 5), (-1.2, 5), (-9.6, -3), (-1.2, -3)], H-.1)
    strips([(9.8, 7), (9.8, -3)], 3.95)
    strips([(9.8, 7), (9.8, -7)], H-.1)
    for i, y in enumerate((-4.5, -1.2)):
        rack(-13.9, y, .08, 90, seed=i)
    lockers(-9.4, -7.5, .08, 0, 5)
    desk(-13.9, 4.2, .08, 270, 2.6, False)
    genset(-5.4, -4.2, .08, 90, 3)
    case(-5.4, -.4, .08, 1.3, 1.3, 1.2, orange)
    case(-5.4, 1.2, .08, 1.2, 1.4, 2.0, ivory)
    case(-5.4, 5.6, .08, 1, 2.4, 1.3, blue)
    pallet_spot(1, .9, -6.2)
    pallet_spot(2, -1.2, -6.2)
    pallet_spot(3, -3.2, -6.2)
    # A rover up on the lift at the back of the left bay.
    for k in sides:
        block(-9.6+k*1.9, -4, .08, 2.6, .5, .6, ochre)
        box(-9.6+k*1.1, -4, 1.5, 1.2, .4, .16, steel)
    box(-9.6, -4, 1.85, 1.9, 3.6, .5, ivory, bevel=.12, hard=True)
    box(-9.6, -4.4, 2.4, 1.7, 1.7, .8, glass, bevel=.15)
    with fine():
        for a in sides:
            for b in sides:
                fk.sk.tube([(-9.6+a*.95, -4+b*1.25, 1.6), (-9.6+a*1.3, -4+b*1.25, 1.6)], .45, dark, 12)
        for x in (-12.6, -6.6, -4.2, 1.8):
            box(x, 5.4, .09, .12, 8.4, .012, ochre)
    desk(8, 5, .08, 0, 2.4)
    case(9.8, -3.2, .08, 1.2, 1.2, 2, ivory)
    desk(8, 1.2, .08, 0, 2.4)
    table(10.5, -6.6, .08, 2.6, 1.1)
    bench(14.1, -3, .08, 90)
    lockers(12, -9.2, .08, 0, 4)
    rack(6, -7.6, .08, 90, 2.6)
    for y in (7.6, 2.6):
        desk(6.6, y, 4.2, 270, 2)
    cot(11.4, -8.3, 4.2, 180)
    cot(13.4, -8.3, 4.2, 180)
    lockers(12.4, -4.6, 4.2, 0, 4)
    vent(-10, -5, H+.3, 3, 2)
    vent(-4, -5, H+.3, 3, 2)
    vent(-9, 4, H+.3, 1.6, 1.6, 1.4)
    mast(13, -8.6, H+.3, 6)
    fk.parapet(6.9, -6, 9.5, 1.7, H+.3, stone, h=1, t=.2, gaps=[('n', 7.2, 9.2)])
    point('bay', -9.6, 4.6, .08)
    point('bay.2', -1.2, 4.6, .08)
    point('door', 8.2, 9.8, .08)
    point('door.2', -12.6, -9.8, .08, 180)
    point('door.3', 14.8, -6, .08, 90)
    point('work.1', -12.6, 4.2, .08, 270)
    point('work.2', 8, 3.9, .08)
    point('work.3', -7.2, -5.4, .08, 0)
    point('post.1', 5, 11.8)
    point('post.2', -12, -8.8, 4.2)
    point('capture', -1.2, -2.6, .08)
    point('spawn', 10.6, -2, 4.2)
    point('roof', 0, 2, H+.3)



@piece('Exchange store: racks of freight behind one truck bay, a loft over the packing benches, a flight to the roof')
def store():
    H = 7.0
    plinth(-13, -8, 13, 8)
    hall(0, 0, 26, 16, 0, H, stone, lining,
         n=[bay(-5, shutter=shut), door(9.6, 1.8, leaf=blue), window(4, 3, 1.2, 1.1)],
         s=[door(-10, leaf=blue), window(-3, 2.6, 1.2, 4.2), window(4, 2.6, 1.2, 4.2), window(8.6, 2.6)],
         e=[window(3, 2.4)], w_=[door(-2, leaf=blue), window(4, 2, 1, 4.4)])
    crown_wall(26, 16, H+.3, 1.25, .75, gaps=[('e', -5.4, -3.6)])
    gate_front(-5, 8, 0)
    lintel(9.6, 8, 3, 3, 0, .7, 1.2)
    lintel(-13, -2, 2.9, 2.8, 270, .6, .9)
    for x in (-12.3, 1.2, 7, 12.3):
        pier(x, 8, -1.5, H+.2, 0, 1.2, 1.3)
    for x in (-12.3, -6.5, .5, 12.3):
        pier(x, -8, -1.5, H+.2, 180, 1.2, 1.2)
    pane(-5, 8, 6.3, 4.4, .9, 0, lit)
    pane(4, 8, 5.4, 2.6, 1.6, 0, glass)
    pane(9.6, 8, 5.4, 2.6, 1.6, 0, lit)
    banner(1.2, 8.7, 6.6, 0, 1.3, 4.4)
    fk.wall((1.2, 1.4), (1.2, 7.6), .08, H-.1, lining, t=.25)
    fk.wall((1.2, -6.2), (1.2, -1.6), .08, 3, lining, t=.25)
    slab(4.4, -7.6, 12.6, -1.2, 4.0, grate, .16, steel)
    rail([(4.4, -2.9), (4.4, -7.6)], 4.0, ochre)
    rail([(6.3, -1.2), (12.6, -1.2)], 4.0, ochre)
    stairs(5.3, 4.7, fk.FLOOR, 4.0, 180, steel, hand=ochre, step=grate)
    for x in (6.6, 12.3):
        block(x, -1.4, .08, 3.84, .2, .2, steel)
    hx, hy = stairs(13.95, 7.4, 0, H+.3, 180, steel, hand=ochre, rails='l', step=grate)
    slab(12.9, hy-1.9, 14.8, hy, H+.3, grate, .16, steel)
    rail([(14.75, hy), (14.75, hy-1.85), (13.4, hy-1.85)], H+.3, ochre)
    for y in (hy-.2, hy-1.7, 1.5):
        block(14.6, y, -1.5, H+.1 if y < 1 else 3.6, .16, .16, steel)
    for i, (x, y) in enumerate(((-10.4, 5.2), (-10.4, 1.9), (-2.2, -6.9), (-5.4, -6.9))):
        rack(x, y, .08, 90 if i < 2 else 0, seed=i)
    for i, x in enumerate((7.4, 10.6)):
        rack(x, -4.6, .08, 0, seed=i+5)
    case(-.4, -.6, .08, 1.2, 1.2, 2, ivory)
    case(-9.4, -3.7, .08, 1.3, 1.2, 1.1, orange)
    case(-8, -3.6, .08, 1.1, 1.3, 1.9, blue)
    desk(9.4, 1.8, .08, 0, 2.6)
    table(10.6, 5, .08, 2.2, 1)
    case(8.4, -3, 4, 1.4, 1.2, 1.2, ivory)
    case(6.6, -6.4, 4, 1.4, 1.4, 1.8, blue)
    for i in range(3):
        pallet_spot(i+1, -.9-1.9*i, -4.6)
    strips([(-5, 3.6), (-5, -3.4), (7, 5), (8.6, -4.6)], H-.05)
    strips([(8.6, -4.6)], 3.8)
    vent(-7, -3, H+.3, 2.6, 1.8)
    vent(-2.6, -3, H+.3, 2.6, 1.8)
    vent(4, 3.6, H+.3, 1.6, 1.4, 1.5)
    pipe([(-11, 5, H+.6), (2, 5, H+.6), (2, 5, H+.3)], .16, white_pipe)
    mast(11, 5.6, H+.3, 5)
    point('bay', -5, 2.9, .08)
    point('door', 9.6, 7.8, .08)
    point('door.2', -10, -7.8, .08, 180)
    point('door.3', -12.8, -2, .08, 270)
    point('work.1', 9.4, .8, .08)
    point('work.2', -8.6, 5.2, .08, 270)
    point('post.1', 2.6, 9.6)
    point('capture', 3.2, -4, .08)
    point('roof', 0, 1, H+.3)


@piece('Port exchange: the market hall under its glass dome, a gallery round the trading floor, a freight store behind')
def market():
    H, R = 8.0, 10.2
    plinth(-20, -17, 20, 17)
    hall(0, 0, 40, 34, 0, H, stone, lining,
         n=[door(-2.4, 2.4, 3.4), door(2.4, 2.4, 3.4), window(-13, 5, 2.4, .9, pane=clear, bars=3), window(13, 5, 2.4, .9, pane=clear, bars=3)],
         s=[bay(12, shutter=shut), door(-12, 2, leaf=blue), window(-2, 3, 1.2, 5)],
         e=[door(6, 2.2, 3), window(-4, 3), window(12, 3)], w_=[door(2, 2.4, 3), window(-10, 3), window(10, 3, 1.4)])
    hole = 7.0
    crown_wall(40, 34, H+.3, 1.25, .75, holes=[(-hole, -hole, hole, hole), (-19.4, -8.8, -17.4, -2.6)])
    fk.city.hoop(0, 0, H+.65, R+.3, 1.4, .7, stone, 32, flat=True)
    fk.city.hoop(0, 0, H+1.2, R+.1, .8, .5, ivory, 32, flat=True)
    fk.disc_solid(0, 0, R+1, H+.3, H+1.5, 16, R-.6)
    # The dome: panes between ribs.
    n, rows = 24, 6
    ring = [[Vector((R*math.cos(q*math.pi/2/rows)*math.sin(math.tau*i/n), R*math.cos(q*math.pi/2/rows)*math.cos(math.tau*i/n),
                     H+1.4+.86*R*math.sin(q*math.pi/2/rows))) for i in range(n)] for q in range(rows)]
    top = Vector((0, 0, H+1.4+.86*R))
    for q in range(rows):
        for i in range(n):
            j = (i+1) % n
            pts = [ring[q][i], ring[q][j]]+([ring[q+1][j], ring[q+1][i]] if q < rows-1 else [top])
            face(pts, clear, sum(pts, Vector())/len(pts)-Vector((0, 0, H)))
    for i in range(0, n, 2):
        for q in range(rows-1):
            bar(ring[q][i], ring[q+1][i], .1, steel, 4)
    with fine():
        for i in range(1, n, 2):
            for q in range(rows-2):
                bar(ring[q][i], ring[q+1][i], .06, steel, 4)
        for q in range(1, rows):
            for i in range(n):
                bar(ring[q][i], ring[q][(i+1) % n], .06, steel, 4)
    lathe(0, 0, [(1.7, top.z-.35), (1.5, top.z+.3), (.2, top.z+.7), (.1, top.z+2.6)], blue, 12, False)
    for k in range(6):
        z0, z1 = H+1.5+.86*R*math.sin(k*math.pi/12), H+1.5+.86*R*math.sin((k+1)*math.pi/12)
        fk.disc_solid(0, 0, R*math.cos(k*math.pi/12), z0, z1, 12, max(.5, R*math.cos((k+1)*math.pi/12)-.4))
    # The front: a deep porch under a cobalt lintel, banners, lamps.
    for x in (-6.6, 6.6):
        tier(x, 18.6, -1.5, H+2.4, 3, 3.6, 2.2, 2.6, stone, bevel=.1)
        lamps(x, 18.6, H+2.4, 0, 1.05, .8)
        banner(x, 20, H-.2, 0, 1.6, 5.6)
    box(0, 18.8, H-1, 11, 2.6, 1.7, blue, bevel=.12, hard=True)
    letters('PORT EXCHANGE', 0, 20.12, H-1, 1.15, 0, white)
    for x in (-19.2, -10, 10, 19.2):
        pier(x, 17, -1.5, H+.2, 0, 1.3, 1.5)
    for x in (-19.2, -7, 3, 19.2):
        pier(x, -17, -1.5, H+.2, 180, 1.3, 1.4)
    for s in sides:
        for y in (-16.2, -7, 16.2):
            pier(s*20, y, -1.5, H+.2, 90*s, 1.3, 1.4)
        panes((s*20, -14), (s*20, 15), 6.4, 1.3, 90*s, 6, 2.6, s)
        for x in (13,):
            pane(s*x, 17, 6.4, 5, 1.3, 0, lit)
    gate_front(12, -17, 180)
    lintel(20, 6, 3.4, 3.8, 90, .8, 1.4)
    lintel(-20, 2, 3.4, 3.8, 270, .8, 1.4)
    # The store in the south-east: x 4..20, y -17..-5, two floors tall, one door and a hatch to the floor.
    fk.wall((4, -5), (19.6, -5), .08, H-.1, lining, openings=[door(-5.6, 1.8), window(1.5, 3.4, 1.1, 1.1, pane=clear)], t=.3)
    fk.wall((4, -16.6), (4, -5.15), .08, H-.1, lining, openings=[door(3.2, 1.6)], t=.3)
    # The gallery round the floor at 4 m, two flights to it and one on to the roof.
    slab(-19.6, 9.4, 19.6, 13, 4.2, deck, .25, lining)
    slab(-19.6, -16.6, -16, 9.4, 4.2, deck, .25, lining, holes=[])
    slab(-16, -16.6, 3.85, -13, 4.2, deck, .25, lining)
    slab(16, -4.85, 19.6, 9.4, 4.2, deck, .25, lining)
    rail([(-9, 9.4), (9, 9.4)], 4.2, ochre)
    rail([(-16, 9.4), (-10.7, 9.4)], 4.2, ochre)
    rail([(10.7, 9.4), (16, 9.4), (16, -4.8)], 4.2, ochre)
    rail([(-16, 9.4), (-16, -13), (3.8, -13)], 4.2, ochre)
    rail([(-19.6, 13), (19.6, 13)], 4.2, ochre)
    for x in (-15.8, -9, 9, 15.8):
        for y in (9.6,):
            block(x, y, .08, 3.95, .5, .5, stone)
    for y in (-13.2, -6, 2):
        block(-16.2, y, .08, 3.95, .5, .5, stone)
    stairs(-9.85, 3.4, fk.FLOOR, 4.2, 0, steel, hand=ochre, step=grate)
    stairs(9.85, 3.4, fk.FLOOR, 4.2, 0, steel, hand=ochre, step=grate)
    stairs(-18.4, -8.8, 4.2, H+.3, 0, steel, hand=ochre, step=grate)
    fk.parapet(-19.7, -9, -17.1, -2.6, H+.3, stone, h=1, t=.2, gaps=[('n', -19.3, -17.5)])
    # Six stalls and the exchange's board.
    for i in range(6):
        a = 360*i/6+30
        x, y = off(0, 0, a, 0, 5.2)
        _counter(x, y, .08, a+180, i)
    lathe(0, 0, [(1.5, .08), (1.5, .6), (1.3, .6), (1.3, .5)], stone, 12, False)
    fk.disc_solid(0, 0, 1.5, .08, .6, 8)
    fk.tree(0, 0, .5, 5.4, bark, 'leaf', 2, n=90, hard=False)
    solid(0, 0, 2, .4, .4, 3)
    with fine():
        box(-4, -12.9, 6, 7, .2, 2, dark)
        for i in range(4):
            for j in range(3):
                box(-6.6+i*1.75, -12.76, 5.4+j*.6, 1.5, .04, .42, screen if (i+j) % 3 else lit)
    for x in (-11, -5):
        desk(x, -10.6, .08, 180, 3)
    for x, y, t in ((-6.2, 10.4, 90), (6.2, 10.4, 90), (-14.4, 1.2, 90), (-1.4, 13, 0)):    # boards with the day's sailings
        case(x, y, .08, 3, .4, 2.6, blue, t)
        for k in sides:
            qx, qy = off(x, y, t+90-90*k, 0, .22)
            box(qx, qy, 1.75, 2.4, .04, .9, screen, t)
    bench(-13.6, -3, .08, 90)
    bench(-13.6, 5.6, .08, 90)
    bench(13, 7.4, .08, 0)
    for i, x in enumerate((-12, -4, 4, 12)):
        table(x, 11.2, 4.2, 1.8, .9)
    rack(17.6, 14.9, .08, 0, seed=2)
    rack(7, -10.4, .08, 90, 2.7, seed=5)
    rack(-17.6, 14.9, .08, 0, seed=4)
    table(-12.4, 14.9, .08, 2, .9)
    table(12.4, 14.9, .08, 2, .9)
    for i, (x, y) in enumerate(((18.7, -14), (18.7, -10.4), (5, -11.6), (5, -14.6))):
        rack(x, y, .08, 90, 2.7, seed=i)
    case(8, -7.2, .08, 1.2, 1.2, 2, ivory)
    for i in range(4):
        pallet_spot(i+1, 9.6+1.9*i, -6.6)
    strips([(-14, -5), (14, 2), (-14, 5), (8, 15), (-8, 15), (12, -8), (12, -14), (-6, -9.4)], H-.05, w=3)
    strips([(-18, -8), (-18, 4), (18, 2), (-8, -14.8), (-10, 11), (10, 11)], 3.95)
    for x in (-15, 14):
        vent(x, 11, H+.3, 3, 2, 1.2)
    vent(12, -12, H+.3, 3, 2)
    vent(6, -13, H+.3, 2, 2)
    bed(-17, -15.6, -8, -13, H+.3, seed=1, tall=1.2)
    bed(-6.4, -15.6, 1.6, -13, H+.3, seed=6, tall=1.2)
    bed(16.6, -4, 18.8, 8, H+.3, seed=3, tall=1.2)
    point('bay', 12, -11.8, .08, 180)
    point('door', -2.4, 16.8, .08)
    point('door.2', 2.4, 16.8, .08)
    point('door.3', 19.8, 6, .08, 90)
    point('door.4', -19.8, 2, .08, 270)
    point('door.5', -12, -16.8, .08, 180)
    for i in range(6):
        x, y = off(0, 0, 360*i/6+30, 0, 6.6)
        point('work.%d' % (i+1), x, y, .08, 360*i/6+210)
    point('work.7', -5, -11.8, .08, 0)
    point('post.1', 0, 11.4, 4.2)
    point('post.2', 8.6, 19.5)
    point('capture', 2.6, -2, .08)
    point('spawn', -12, 7.6, .08)
    point('roof', 14, 4, H+.3)


GOODS = (orange, green, ochre, violet, gold, rust)


def _counter(x, y, z, turn, seed=0, w=3.):
    """A market counter with its goods and a striped awning; the seller stands behind (away from turn)."""
    box(x, y, z+.45, w, .9, .9, wood, turn)
    solid(x, y, z+.45, w, .9, .9, turn)
    with fine():
        for i in range(6):
            for j in range(2):
                px, py = off(x, y, turn, (i-2.5)*w/6.2, (j-.5)*.42)
                k = (i*5+j*3+seed) % 6
                box(px, py, z+.95, w/6.6, .38, .1, wood, turn, tilt=-8)
                for q in range(3):
                    qx, qy = off(px, py, turn, (q-1)*.12, .06*(-1)**q)
                    lathe(qx, qy, [(.0, z+.98), (.075, z+1.04), (.06, z+1.12), (0, z+1.15)], GOODS[k], 5)
    for k in sides:
        for j in sides:
            px, py = off(x, y, turn, k*(w/2+.1), j*.95)
            box(px, py, z+1.3, .09, .09, 2.6 if j < 0 else 2.3, steel, turn)
    with mark('awning'):
        t = math.radians(turn)
        o = Vector((math.sin(t), math.cos(t), 0))
        for i in range(6):
            a, b = -w/2-.3+i*(w+.6)/6, -w/2-.3+(i+1)*(w+.6)/6
            c = (flag, canvas)[(i+seed) % 2]
            for up in sides:
                face([(*off(x, y, turn, a, -1.2), z+2.65+up*.01), (*off(x, y, turn, b, -1.2), z+2.65+up*.01), (*off(x, y, turn, b, 1.35), z+2.2+up*.01), (*off(x, y, turn, a, 1.35), z+2.2+up*.01)], c, (0, 0, up))
                face([(*off(x, y, turn, a, 1.35+up*.01), z+2.2), (*off(x, y, turn, b, 1.35+up*.01), z+2.2), (*off(x, y, turn, b, 1.35+up*.01), z+1.95), (*off(x, y, turn, a, 1.35+up*.01), z+1.95)], c, o*up)
    with fine():
        px, py = off(x, y, turn, 0, .3)
        box(px, py, z+2.05, .22, .22, .3, amber, turn)


@piece('Market stall under a striped awning')
def stall():
    _counter(0, 0, 0, 0, 2, 3.2)
    case(-1, -1.5, 0, .8, .6, .6, wood)
    case(.9, -1.5, 0, .9, .6, .9, wood)
    point('work.1', 0, -.95, 0)


@piece('Desalination works: four pumps on the floor, a control gallery over them, two stills beside, a truck bay')
def desal():
    H = 8.0
    plinth(-16, -11, 16, 11)
    hall(0, 0, 32, 22, 0, H, stone, lining,
         n=[bay(-10.6, shutter=shut), door(4, 1.8, leaf=blue), window(9, 5, 3.4, 1.1, pane=clear, bars=3)],
         s=[door(-13, leaf=blue), window(-3, 4, 1.4, 5), window(5, 4, 1.4, 5)],
         e=[door(-7, leaf=blue), window(3, 4, 1.4, 5)], w_=[window(3, 3), window(-5, 3, 1.2, 5)])
    crown_wall(32, 22, H+.3, 1.25, .75, holes=[(13.2, 1.6, 15.2, 8)])
    gate_front(-10.6, 11, 0)
    lintel(4, 11, 3, 3, 0, .7, 1.2)
    letters('DESALINATION', -1.7, 11.02, 6.6, .85, 0, blue)
    for x in (-15.3, -4.8, 1.4, 6.1, 15.3):
        pier(x, 11, -1.5, H+.2, 0, 1.3, 1.4)
    for x in (-15.3, -8, 1, 15.3):
        pier(x, -11, -1.5, H+.2, 180, 1.3, 1.3)
    for s in sides:
        for y in (-10.3, -1.5 if s > 0 else 0, 10.3):
            pier(s*16, y, -1.5, H+.2, 90*s, 1.2, 1.2)
    # Two stills against the back wall, with their pipes down the wall and over the roof.
    for i, (x, h) in enumerate(((9.4, 19), (13.6, 15))):
        lathe(x, -13.6, [(2.1, -1.5), (2.1, .8), (1.75, .8), (1.75, h-2.4), (1.2, h-1), (1.2, h), (.5, h+.4)], (ivory, stone)[i], 18, hard=True)
        with fine():
            for z in range(4, int(h)-2, 3):
                lathe(x, -13.6, [(1.86, z), (1.86, z+.24)], steel, 18, False)
            lathe(x, -13.6, [(2.5, h-3), (2.5, h-2.88)], grate, 18, False)
            for k in range(10):
                t = math.tau*k/10
                bar((x+2.45*math.cos(t), -13.6+2.45*math.sin(t), h-2.9), (x+2.45*math.cos(t), -13.6+2.45*math.sin(t), h-1.9), .035, ochre, 4)
            city_hoop(x, -13.6, h-1.9, 2.45, .07, ochre, 18)
        pipe([(x+1, -12.2, h-4), (x+1, -9.5, h-4), (x+1, -9.5, H+.3)], .3, rust)
        box(x, -13.6, h+.75, .3, .3, .5, amber)
    pipe([(11, -13.6, 5.2), (12, -13.6, 5.2)], .4, white_pipe)
    for i, y in enumerate((-4.2, -5.4, -6.6)):
        pipe([(-13+i, y, H+.3), (-13+i, y, H+1.1), (10.4 if i else 14.6, y, H+1.1), (10.4 if i else 14.6, y, H+.3)], .24, (white_pipe, rust, white_pipe)[i], hard=i == 1)
    # The pumps, their mains, and the wall that keeps the noise from the bay.
    for i, y in enumerate((-8, -4.6, -1.2, 2.2)):
        pump(-1.6, y, .08, 180 if i % 2 else 0)
        pipe([(.8, y, 1.03), (3, y, 1.03), (3, y, .3)], .3, white_pipe)
    pipe([(3, -9.6, .55), (3, 5, .55)], .42, rust, 12, True)
    fk.wall((-6.6, -4.6), (-6.6, 10.6), .08, 4.0, lining, openings=[door(-6.5, 1.8), window(1.6, 3.2, 1.2, 1.1)], t=.3)
    # Control: a glazed gallery at 4 m along the front and the east side.
    slab(-6.45, 5.2, 15.6, 10.6, 4.2, grate, .2, steel)
    slab(9.6, -10.6, 15.6, 5.2, 4.2, grate, .2, steel)
    rail([(9.6, 3.1), (9.6, -10.6)], 4.2, ochre)
    rail([(-6.4, 5.2), (7.7, 5.2)], 4.2, ochre)
    rail([(-6.4, 5.2), (-6.4, 10.6)], 4.2, ochre)
    for x, y in ((-6.2, 5.5), (2, 5.5), (9.8, 5.5), (9.8, -2.6), (9.8, -10.2)):
        block(x, y, .08, 4, .24, .24, steel)
    stairs(8.65, -.9, fk.FLOOR, 4.2, 0, steel, hand=ochre, step=grate)
    fk.wall((10, 4.2), (10, 10.5), 4.2, 3.7, lining, openings=[door(-1.9, 1.5), window(1.7, 2.4, 1.3, 1.1)], t=.2)
    stairs(14.2, 8.1, 4.2, H+.3, 180, steel, hand=ochre, step=grate, rails='r')
    fk.parapet(13, 1.4, 15.4, 8.2, H+.3, stone, h=1, t=.2, gaps=[('s', 13.4, 15)])
    for x in (-3.6, -.4, 2.8):
        desk(x, 6.2, 4.2, 180, 2.6)
    lockers(4.6, 10.2, 4.2, 180, 4)
    desk(12, 9.8, 4.2, 0, 2.4)
    case(14.4, -6, 4.2, 1.2, 2, 1.3, blue)
    rack(-14.8, -6.4, .08, 90, seed=3)
    rack(-14.8, -3, .08, 90, seed=6)
    case(-7.7, -7.5, .08, 1.2, 1.6, 1.9, ivory)
    genset(13.2, -8.9, .08, 0, 3)
    case(8.2, -6.7, .08, 1.3, 1.8, 2, blue)
    case(-5.5, 3.4, .08, 1.3, 1.4, 2, ivory)
    rack(12.6, -1.6, .08, 90, 2.4, seed=1)
    lockers(14.9, 2.6, .08, 270, 4)
    table(11.4, 7.6, .08, 2.2, 1)
    for i in range(4):
        pallet_spot(i+1, -13.6+1.9*i, -9.2 if i else -8.9)
    strips([(-11, 6), (-11, -4), (0, 0), (0, -7)], H-.05, w=3)
    strips([(2, 8), (12.6, -5)], 3.95)
    vent(-10, 3, H+.3, 3, 2)
    vent(-4, 3, H+.3, 2, 2, 1.5)
    vent(3, 3, H+.3, 3, 2)
    point('bay', -10.6, 5.6, .08)
    point('door', 4, 10.8, .08)
    point('door.2', -13, -10.8, .08, 180)
    point('door.3', 15.8, -7, .08, 90)
    point('work.1', -.4, 7.1, 4.2, 180)
    point('work.2', .9, .5, .08, 270)
    point('work.3', .9, -6.3, .08, 270)
    point('post.1', 7.6, 12.6)
    point('post.2', 11.2, -4, 4.2)
    point('capture', 6, -5, .08)
    point('roof', 4, -1, H+.3)


def city_hoop(x, y, z, r, q, color, n):
    fk.city.hoop(x, y, z, r, q, q, color, n, flat=True)


@piece('Fresh water tank, 15 m across, with a flight of stairs to its roof')
def tank():
    R, H = 7.5, 10.
    lathe(0, 0, [(R+.7, -1.5), (R+.7, .5), (R+.2, .5)], grit, 28, False)
    lathe(0, 0, [(R, .4), (R, H)], ivory, 28)
    lathe(0, 0, [(R+.03, 6.4), (R+.03, 7.4)], blue, 28)
    lathe(0, 0, [(R, H), (R*.62, H+.75), (R*.25, H+1.05), (0, H+1.1)], stone, 28)
    fk.disc_solid(0, 0, R+.1, -1.5, H+.05, 16)
    fk.disc_solid(0, 0, R*.62, H, H+.55, 12)
    with fine():
        for z in (2.4, 4.4, 8.4):
            lathe(0, 0, [(R+.07, z), (R+.07, z+.16)], steel, 28, False)
        for i in range(14):
            a = math.tau*(i+.5)/14
            box((R+.1)*math.sin(a), (R+.1)*math.cos(a), H/2, .3, .16, H-.4, steel, math.degrees(a))
        lathe(0, 0, [(.7, H+1), (.7, H+1.6), (.9, H+1.6), (.9, H+1.75)], steel, 10, False)
    arch(*off(0, 0, 0, 0, R+.12), 5.2, 1.5, 0, blue)
    # A ring to walk on, and the way up to it.
    n = 28
    for i in range(n):
        a, b = math.tau*i/n, math.tau*(i+1)/n
        p = [(r*math.sin(t), r*math.cos(t), H+.08) for r, t in ((R-.1, a), (R+1.3, a), (R+1.3, b), (R-.1, b))]
        face(p, grate, (0, 0, 1))
        face([(x, y, z-.1) for x, y, z in p], steel, (0, 0, -1))
    fk.disc_solid(0, 0, R+1.35, H-.1, H+.08, 16, R-.5)
    ring = [((R+1.2)*math.sin(math.tau*i/20), (R+1.2)*math.cos(math.tau*i/20)) for i in range(21)]
    rail(ring[4:], H+.08, ochre, every=2.8)
    rail(ring[:3], H+.08, ochre, every=2.8)
    x = R+2.35
    top = H+.08
    ax, ay = stairs(x, -11.2, 0, top/2, 0, steel, hand=ochre, step=grate)
    slab(x-.8, ay, x+.8, ay+1.7, top/2, grate, .16, steel)
    rail([(x-.86, ay), (x-.86, ay+1.7)], top/2, ochre)
    rail([(x+.86, ay), (x+.86, ay+1.7)], top/2, ochre)
    bx, by = stairs(x, ay+1.7, top/2, top, 0, steel, hand=ochre, step=grate)
    slab(5.2, by, x+.85, by+1.9, top, grate, .16, steel)
    rail([(x+.82, by), (x+.82, by+1.85), (3.4, by+1.85)], top, ochre)
    for yy, zz in ((ay+.8, top/2), (by+1, top), (by-3, top/2+1.6)):
        block(x+.7, yy, -1.5, zz-.2, .18, .18, steel)
    pipe([(0, R-.4, 1.2), (0, R+2.2, 1.2), (0, R+2.2, -.5)], .42, rust, 10, True)
    point('roof', 0, -R-.5, top)


@piece('Pipe bridge, 8 m; one walks and drives a cart under it')
def pipes():
    for x in (-3.6, 3.6):
        for y in (-1, 1):
            block(x, y, -1, 3.9, .22, .22, steel)
        block(x, 0, -1, .25, .8, 2.8, grit)
        box(x, 0, 3.4, .2, 2.6, .24, steel)
        box(x, 0, 4.0, .2, 2.6, .2, steel)
    for i, (y, z, r, c) in enumerate(((-.8, 3.8, .28, white_pipe), (0, 3.86, .34, rust), (.85, 3.76, .24, white_pipe), (-.4, 4.32, .2, ivory), (.5, 4.36, .26, rust))):
        fk.sk.tube([(-4, y, z), (4, y, z)], r, c, 10, smooth=True)
        with fine():
            for x in (-3.9, 0, 3.9):
                fk.sk.tube([(x-.06, y, z), (x+.06, y, z)], r*1.3, steel, 10)
    solid(0, 0, 3.95, 8, 2.4, 1)


@piece('Clinic: reception and treatment below, a ward and its terrace above, an ambulance bay, a flight on to the roof')
def clinic():
    H = 8.0
    plinth(-15, -9, 15, 9)
    hall(-10, 0, 10, 18, 0, H, stone, lining,
         n=[bay(0, shutter=shut)], s=[door(-1.6, leaf=blue), window(2.2, 2, 1.2, 5)],
         e=[door(3.6, 1.8, 2.6), door(-5.4, 1.6, 2.6)], w_=[window(3, 2.6, 1.2, 5), window(-3, 2.6, 1.2, 1.2)])
    hall(5, 0, 20, 18, 0, 4, stone, lining, skip='w',
         n=[door(-4.4, 2.2, 2.8, leaf=blue), window(1, 4.4, 2, .8, pane=clear, bars=2), window(6.8, 2.6)],
         s=[door(6.4, leaf=blue), window(-1, 2.6), window(-6, 2)], e=[door(1.4, leaf=blue), window(5.4, 2.4)])
    slab(-5, -9, 15, 9, 4.2, deck, .25, lining, stone, holes=[(12.6, -7.7, 14.4, -1.6)])
    hall(5, -2.5, 20, 13, 4.2, 3.8, ivory, lining, skip='w',
         n=[door(-4, 1.8, leaf=blue), door(7, leaf=blue), window(1.6, 5, 1.7, .9, pane=clear, bars=3)],
         s=[window(-6, 3), window(0, 3), window(6, 3)], e=[window(3.4, 2.4)])
    slab(-5.2, -9, 15, 4, H+.3, deck, .3, lining, stone)
    slab(-15, -9, -5.2, 9, H+.3, deck, .3, lining, stone)
    cope(-5.2, -9, 15, 4, H+.3, gaps=[('w', -9, 4)])
    cope(-15, -9, -5.2, 9, H+.3, gaps=[('e', -9, 4), ('e', 5.6, 7.4)])
    parapet(-5, 4, 15, 9, 4.2, stone, cap=ivory, gaps=[('s', -5, 15), ('w', 4, 9)])
    stairs(.95, 6.5, 4.2, H+.3, 270, steel, hand=ochre, step=grate)
    stairs(13.5, -1.2, fk.FLOOR, 4.2, 180, steel, hand=ochre, rails='r', step=grate)
    rail([(12.6, -7.6), (12.6, -1.6), (14.5, -1.6)], 4.2, ochre)
    gate_front(-10, 9, 0)
    lintel(.6, 9, 3.05, 4, 0, .8, 1.7)
    pane(-10, 9, 6.5, 4.4, 1.2, 0, lit)
    for x in (-14.4, -5.1, 3.7, 8.7, 14.4):
        pier(x, 9, -1.5, H+.2 if x < -5 else 4.9, 0, 1.2, 1.3)
    for x in (-14.4, -5.4, 8.4, 14.4):
        pier(x, -9, -1.5, H+.2, 180, 1.2, 1.2)
    for y in (-8.4, 0, 8.4):
        pier(-15, y, -1.5, H+.2, 270, 1.2, 1.2)
    box(5.2, 4.1, 7.55, 20, .3, .55, blue)
    # The mark of the house, whoever holds the town: a pale cross on cobalt over the bay.
    box(-5.1, 9.5, 6.3, 2, .2, 2, blue, bevel=.04)
    box(-5.1, 9.65, 6.3, 1.4, .1, .4, white)
    box(-5.1, 9.65, 6.3, .4, .1, 1.4, white)
    letters('CLINIC', 6, 9.02, 3.35, .9, 0, blue)
    lamps(-14, 8, H+1.2, 0, .7)
    bed(6, 7.6, 14.4, 8.6, 4.2, seed=3)
    bed(9, 4.5, 14.4, 5.4, 4.2, seed=8)
    # Inside: partitions make four rooms and two ways round.
    fk.wall((1.2, -8.6), (1.2, 2), .08, 3.8, lining, openings=[door(2.2, 1.8, 2.6)], t=.25)
    fk.wall((1.3, -.6), (10.6, -.6), .08, 3.8, lining, openings=[door(2.6, 1.8, 2.6), window(-2, 3, 1.1, 1.2, pane=clear)], t=.25)
    box(3.4, 5, .58, 3.4, .9, 1, blue, bevel=.05, hard=True)
    box(3.4, 5, 1.12, 3.6, 1.1, .08, lining)
    desk(3.4, 3.6, .08, 0, 2.4)
    for x in (8.4, 11.2):
        bench(x, 7.9, .08)
        bench(x, 2.4, .08)
    case(7.4, 4.8, .08, .5, 3, 2.1, lining)
    for x in (3, 5.4, 7.8):
        cot(x, -7.2, .08, 180, med=True)
    lockers(9.9, -8.3, .08, 0, 2, ivory)
    case(5.6, -3.4, .08, 2.6, .8, 1, lining)
    lockers(-2.4, -8.3, .08, 0, 6, ivory)
    case(-2, -3.4, .08, 1.1, 2.2, 1.1, ivory)
    lockers(-.6, 1.6, .08, 0, 4)
    rack(-14, -4, .08, 90, 2.7, seed=1)
    rack(-14, .6, .08, 90, 2.7, seed=2)
    case(-7, -1.2, .08, 1.2, 1.2, 1.9, orange)
    genset(-8.8, -5.6, .08, 0, 3)
    for i in range(3):
        pallet_spot(i+1, -6.4, 7.6-0*i, .08) if i == 0 else pallet_spot(i+1, -13.6, 4.1+1.8*(i-1), .08)
    for i, x in enumerate((-2.6, .4, 3.4, 6.4, 9.4)):
        cot(x, -7.4, 4.2, 180, med=i % 2 == 0)
    for x in (-1.1, 4.9):
        case(x, -6.8, 4.2, .12, 3, 2, canvas)
    lockers(-3, -.4, 4.2, 90, 4, ivory)
    desk(3.6, -1.4, 4.2, 0, 2.6)
    case(8.8, -.6, 4.2, .6, 2.4, 2.1, lining)
    strips([(-10, 4), (-10, -4)], H-.05)
    strips([(3, 6.4), (9, 6.4), (5, -4.6), (9, -4.6), (-2.2, -4), (-2, 5)], 3.9)
    strips([(-1, -4), (5, -4), (10.6, -4)], 7.95)
    vent(-12, -5, H+.3, 3, 2)
    vent(-8, -5, H+.3, 2, 2)
    vent(1, -5, H+.3, 3, 2, 1.5)
    vent(8, -4, H+.3, 3, 2)
    mast(13, -7, H+.3, 5)
    point('bay', -10, 4, .08)
    point('door', .6, 8.8, .08)
    point('door.2', -11.6, -8.8, .08, 180)
    point('door.3', 11.4, -8.8, .08, 180)
    point('door.4', 14.8, 1.4, .08, 90)
    point('work.1', 3.4, 2.6, .08)
    point('work.2', 4.2, -5.4, .08, 180)
    point('work.3', 3.6, -2.5, 4.2, 0)
    point('post.1', 3.2, 11)
    point('capture', -1.6, .2, .08)
    point('spawn', 11, -6, 4.2)
    point('roof', -10, 0, H+.3)


def lifeboat(x, y, z, turn=0, tilt=0., s=1.):
    """A rescue boat 11 x 3.8 m, bow towards turn; z is its keel. Orange hull, white house, radar."""
    r = fk._turned(turn, tilt)
    o = Vector((x, y, z))

    def p(a, b, c):
        return o+r @ Vector((a*s, b*s, c*s))
    # Hull: sections from the stern to the stem: (y, half width at the deck, at the chine, keel, deck)
    sec = [(-5.5, 1.6, 1.35, .25, 1.75), (-3, 1.85, 1.55, .1, 1.75), (0, 1.9, 1.55, .05, 1.8), (2.6, 1.65, 1.15, .15, 1.95), (4.4, .95, .5, .5, 2.15), (5.5, .08, .05, 1.1, 2.35)]
    for (y0, a0, c0, k0, d0), (y1, a1, c1, k1, d1) in zip(sec, sec[1:]):
        for k in sides:
            n = r @ Vector((k, .15, 0))
            m0, m1 = (d0+k0)/2, (d1+k1)/2
            face([p(k*a0, y0, d0), p(k*a1, y1, d1), p(k*a1*.99, y1, m1+.1), p(k*a0*.99, y0, m0+.1)], orange, n)
            face([p(k*a0*.99, y0, m0+.1), p(k*a1*.99, y1, m1+.1), p(k*c1, y1, k1+.35), p(k*c0, y0, k0+.35)], white, n)
            face([p(k*c0, y0, k0+.35), p(k*c1, y1, k1+.35), p(0, y1, k1), p(0, y0, k0)], blue, r @ Vector((k*.3, 0, -1)))
        face([p(-a0, y0, d0-.15), p(a0, y0, d0-.15), p(a1, y1, d1-.15), p(-a1, y1, d1-.15)], grate, r @ Vector((0, 0, 1)))
        for k in sides:
            fk.sk.tube([p(k*a0, y0, d0), p(k*a1, y1, d1)], .1*s, dark, 6)
    y0, a, c, k, d = sec[0]
    face([p(-a, y0, d), p(a, y0, d), p(c, y0, k+.35), p(0, y0, k), p(-c, y0, k+.35)], orange, r @ Vector((0, -1, 0)))

    def b(a, bb, c, w, dd, h, color, lean=0):
        q = p(a, bb, c)
        box(*q, w*s, dd*s, h*s, color, turn, tilt+lean, bevel=.05*s)
    b(0, -.4, 2.4, 2.5, 4, 1.5, white)
    b(0, -.3, 2.65, 2.54, 3.4, .6, glass)
    b(0, 1.62, 2.6, 2.2, .12, .7, glass, -20)
    b(0, -.8, 3.35, 2.1, 2.4, .5, orange)
    b(0, 3, 1.95, 1.2, 1.2, .3, white)
    b(0, -4, 1.9, 1.8, 1.3, .6, ivory)
    with fine():
        bar(p(0, -1.4, 3.5), p(0, -1.4, 5.2), .06*s, steel, 6)
        bar(p(-.7, -1.4, 4.6), p(.7, -1.4, 4.6), .05*s, white, 5)
        b(0, -1.4, 5.25, .22, .22, .25, amber)
        for k in sides:
            q = [p(k*1.6, -5, 2.6), p(k*1.75, -2.6, 2.6), p(k*1.7, 1.6, 2.65), p(k*.9, 4, 2.95), p(0, 5.2, 3.1)]
            for i, j in zip(q, q[1:]):
                bar(i, j, .035*s, white, 4)
                bar(i, i-(r @ Vector((0, 0, .8*s))), .03*s, white, 4)
            b(k*1.28, .4, 2.05, .08, .7, .7, ochre)
    q = p(0, -.3, 1)
    solid(*q, 3.6*s, 9.6*s, 1.8*s, turn, tilt)
    q = p(0, -.4, 2.6)
    solid(*q, 2.4*s, 3.8*s, 1.9*s, turn, tilt)


@piece('Lifeboat, 11 m, afloat; its keel is .9 under the water')
def lifeboat_():
    lifeboat(0, 0, -.9)


@piece('Rescue slips: a boat hall over two slipways, a workshop and truck bay on the land side, a quay at the water. Front is the water; floor 9 m over it')
def slips():
    H = 9.0
    W = -9.0                                             # the water
    LOW = -7.0
    fk.pit(-14, -1, 14, 33)
    # The land half: a floor. The water half: fingers between two slipways.
    fk.slab(-12, -13, 12, -1, .08, indoor, 1.6, stone, stone)
    fing = ((-12, -9.6), (-2.2, 2.2), (9.6, 12))
    for a, b in fing:
        block((a+b)/2, 6, -12, 0, b-a, 14, stone)
        fk.slab(a, -1, b, 13, .08, indoor, .08, stone, stone)
    block(0, -7, -12, -1.5, 24, 12, grit)
    long = 30
    for x, w in ((-5.9, 7.4), (5.9, 7.4)):
        fk.ramp(x, -1, .08, -10.9, 0, w, long, tar, stone, deep=1.2)
        with fine():
            for k in sides:                               # rails for the cradle
                for q in (0,):
                    g = math.degrees(math.atan2(10.98, long))
                    box(x+k*1.5, -1+long/2, (.08-10.9)/2+.06, .16, math.hypot(long, 10.98), .12, steel, 0, -g)
    # Beyond the hall the fingers step down to a quay just over the water.
    for a, b in fing:
        block((a+b)/2, 26.5, -12, LOW, b-a, 7, stone)
        block((a+b)/2, 18, -12, LOW-1, b-a, 10, stone)
    ex, ey = stairs(0, 23.7, LOW, .08, 180, stone, 2.4, hand=ochre, step=stone, shut=True)
    for a, b in (fing[0], fing[2]):
        block((a+b)/2, 14.5, LOW-1, 0, b-a, 3, stone)
        block((a+b)/2, 19.5, LOW-1, LOW, b-a, 7, stone)
    with fine():
        for x in (-10.8, 0, 10.8):
            for y in (27, 29.4):
                lathe(x-.7, y, [(.2, LOW), (.17, LOW+.4), (.28, LOW+.5), (.28, LOW+.6)], steel, 8, False)
            for z in (LOW-.6, W+.6):
                box(x, 30.05, z, 2, .2, .5, dark)
    for x in (-10.8, 10.8):
        bar((x, 29.4, LOW), (x, 29.4, LOW+4.2), .09, steel, 6)
        box(x, 29.4, LOW+4.3, .4, .4, .5, amber)
        rail([(x-1.1, 15.8), (x+1.1, 15.8)], .02, ochre)
    # The hall.
    hall(0, 0, 24, 26, 0, H, stone, lining, skip='n',
         s=[bay(6, shutter=shut), door(-3, 1.8, leaf=blue), window(-8.6, 3, 1.2, 1.1)],
         e=[door(-9.6, 1.8, leaf=blue), window(-4, 3, 1.2, 1.1), window(5, 5, 1.8, 1.4)],
         w_=[door(-5, 1.8, leaf=blue), window(5, 5, 1.8, 1.4), window(-10, 2.4)])
    for a, b in ((-12, -9.8), (-2.2, -1.5), (1.5, 2.2), (9.8, 12)):
        tier((a+b)/2, 12.4, -.2, H, b-a, 1.8, b-a, 1.2, stone, bevel=.08)
    box(0, 12.6, H-.9, 24.4, 1.5, 1.9, blue, bevel=.1, hard=True)
    letters('RESCUE SLIPS', 0, 13.37, H-.9, 1.25, 0, white)
    crown_wall(24, 26, H+.3, 1.25, .75, holes=[(-3.4, 0, 3.4, 8)])
    # A lantern in the roof lights the boats.
    for k in sides:
        glazing((k*3.4, 0) if k > 0 else (k*3.4, 8), (k*3.4, 8) if k > 0 else (k*3.4, 0), H+.3, H+1.7)
    glazing((-3.4, 0), (3.4, 0), H+.3, H+1.7)
    glazing((3.4, 8), (-3.4, 8), H+.3, H+1.7)
    slab(-3.8, -.4, 3.8, 8.4, H+2, ivory, .3, lining)
    for x in (-10.8, 0, 10.8):
        lamps(x, 12.4, H+1.2, 0, .75) if x else None
    for s in sides:
        for y in (-12.4, -1, 11.4):
            pier(s*12, y, -12 if y > -2 else -1.5, H+.2, 90*s, 1.2, 1.3)
    gate_front(6, -13, 180)
    for x in (-11.4, -5.6, .4, 11.4):
        pier(x, -13, -1.5, H+.2, 180, 1.2, 1.3)
    pane(6, -13, 7.2, 4.4, 1, 180, lit)
    panes((-11, -13), (-1, -13), 6.4, 1.3, 180, 3, 2.4, 2)
    # Boats: one up on its cradle, one half way down.
    g = -math.degrees(math.atan2(10.98, long))
    for x, y in ((-5.9, 5.5), (5.9, 18)):
        z = .08-10.98*(y+1)/long
        for q in (-2.6, 2.4):
            box(x, y+q, z-math.tan(math.radians(-g))*q+.3, 3.4, .5, .5, ochre, 0, g)
        lifeboat(x, y, z+.55, 0, g)
    # The workshop, and a gallery at 5 m over it: two flights, a way to the roof.
    fk.wall((-1.4, -12.6), (-1.4, -5.2), .08, 4.6, lining, openings=[door(-1.6, 1.8, 2.6)], t=.25)
    slab(-11.6, -12.6, -1.2, -5.2, 5, deck, .25, lining, holes=[(-11.6, -5.9, -9.5, -5.2)])
    slab(-1.2, -12.6, 11.6, -10.9, 5, grate, .16, steel, holes=[(2.6, -12.6, 9.4, -10.9)])
    slab(-1.2, -7, 11.6, -5.2, 5, grate, .16, steel)
    slab(9.8, -10.9, 11.6, -7, 5, grate, .16, steel)
    rail([(-9.4, -5.2), (10.1, -5.2)], 5, ochre)
    rail([(-1.2, -10.8), (2.5, -10.8), (2.5, -12.5)], 5, ochre)
    rail([(9.5, -12.5), (9.5, -10.9), (9.7, -10.9), (9.7, -7), (-1.2, -7)], 5, ochre)
    stairs(-10.5, 1.2, .08, 5, 180, steel, hand=ochre, step=grate)
    stairs(11, 1.85, .08, 5, 180, steel, w=1.4, hand=ochre, rails='r', step=grate)
    for x in (4, 9.7):
        block(x, -5.4, .08, 4.84, .2, .2, steel)
    rack(-8.8, -11.8, .08, 0, seed=1)
    rack(-5.8, -11.8, .08, 0, seed=4)
    desk(-5.6, -7.4, .08, 0, 2.6)
    case(-3, -4, .08, 1.3, 1.8, 2, blue)
    fk.wall((0, -4.6), (0, -.2), .08, 2.8, lining, t=.3)
    case(1.6, -3.6, .08, 1.1, 1.1, 1.1, ivory)
    case(-8, -8.2, .08, 1.2, 1.3, 2, ivory)
    genset(1.2, -8.8, .08, 90, 3.4)
    rack(11, -6.2, .08, 90, 2.7, seed=3)
    case(1.4, 3.4, .08, 1.2, 2.4, 1.2, orange)
    fk.wall((0, 0), (0, 7.4), .08, 2.8, lining, openings=[window(0, 2, 1.1, 1.1)], t=.3)
    lockers(-.45, 1.4, .08, 90, 4)
    for i in range(3):
        pallet_spot(i+1, 3+1.8*i, -3)
    desk(-4, -11.8, 5, 0, 2.4)
    table(-6.4, -7.4, 5, 2.2, 1)
    lockers(-8.4, -12.2, 5, 0, 4)
    case(5, -6.4, 5, 1.6, .8, 1.2, ivory)
    girder((-11.4, 4), (11.4, 4), H-.8)
    strips([(-6, -9), (6, -9), (-6, 1), (6, 1), (-6, 9), (6, 9)], H-.05, w=3)
    strips([(-6, -8)], 4.7)
    strips([(6, -6.2)], 4.8)
    vent(-8, -8, H+.3, 3, 2)
    vent(8, -8, H+.3, 3, 2, 1.5)
    mast(0, -9, H+.3, 6)
    point('bay', 6, -8, .08, 180)
    point('door', -3, -12.8, .08, 180)
    point('door.2', 11.8, -9.6, .08, 90)
    point('door.3', -11.8, -5, .08, 270)
    point('work.1', -5.6, -8.3, .08)
    point('work.2', 1.2, 5.4, .08, 90)
    point('work.3', 0, 27, LOW, 0)
    point('post.1', 0, 11, .08)
    point('post.2', 7.6, -6.2, 5)
    point('capture', -4.6, -3.2, .08)


def raked(a, b, z0, z1, lean, every=1.5, back=lit):
    """Glass that leans out by `lean` at its head, in steel, between two plan points; outside on the right."""
    a, b = Vector((*a, z0)), Vector((*b, z0))
    u = (b-a).normalized()
    v = Vector((u.y, -u.x, 0))
    up = v*lean+Vector((0, 0, z1-z0))
    for k in sides:
        face([a+v*.02*k, b+v*.02*k, b+up+v*.02*k, a+up+v*.02*k], clear, v*k)
    n = max(1, round((b-a).length/every))
    for i in range(n+1):
        p = a+(b-a)*i/n
        bar(p, p+up, .07, steel, 4)
    with fine():
        bar(a+up*.5, b+up*.5, .04, steel, 4)
    m = (a+b)/2+up/2
    turn = math.degrees(math.atan2(v.x, v.y))
    solid(*m, (b-a).length, .16, z1-z0, turn, -math.degrees(math.atan2(lean, z1-z0)))


@piece('Pilot house: a boat store and crew rooms below, the control cabin hung out over the front at 8 m')
def pilot():
    H, F = 7.7, 8.0
    plinth(-9, -7, 9, 7)
    hall(0, 0, 18, 14, 0, H, stone, lining,
         n=[bay(-4.6, 5.2, shutter=shut), door(4.6, 1.8, leaf=blue)],
         s=[door(-6, leaf=blue), window(4, 2.4), window(-1.5, 2, 1.2, 4.8)],
         e=[door(-4.6, leaf=blue), window(2, 2.4)], w_=[window(0, 3, 1.2, 4.8)])
    gate_front(-4.6, 7, 0, 5.2)
    lintel(4.6, 7, 3, 3.2, 0, .7, 1.2)
    fk.wall((-.6, -6.6), (-.6, 6.6), .08, H-.1, lining, openings=[door(-3.4, 1.8, 2.6), window(2, 3, 5.4, 1.1, pane=clear)], t=.3)
    slab(-.45, -6.6, 8.6, 6.6, 4, indoor, .25, lining, holes=[(6.8, -2.15, 8.5, 3.4)])
    stairs(7.65, 3.6, fk.FLOOR, 4, 180, steel, hand=ochre, rails='r', step=grate)
    rail([(6.8, -2.1), (6.8, 3.4), (8.5, 3.4)], 4, ochre)
    slab(-9, -7, 9, 7, F, deck, .3, lining, stone, holes=[(.2, -5.8, 1.9, 0)])
    hx, hy = stairs(1.05, -.2, 4, F, 180, steel, hand=ochre, step=grate)
    cope(-9, -7, 9, 7, F, gaps=[('n', -7, 7), ('e', -6.6, -4.8)])
    rail([(.1, -5.6), (.1, .1)], F, ochre)
    rail([(2, -5.6), (2, .1), (.1, .1)], F, ochre)
    # The way up outside.
    sx = 9.95
    hx, hy = stairs(sx, 7.1, 0, F, 180, steel, hand=ochre, rails='l', step=grate)
    slab(8.9, hy-1.9, sx+.85, hy, F, grate, .16, steel)
    rail([(sx+.8, hy), (sx+.8, hy-1.85), (9.4, hy-1.85)], F, ochre)
    for y in (hy-.2, hy-1.7):
        block(sx+.65, y, -1.5, F-.2, .18, .18, steel)
    # The cabin: 14 x 10, four metres past the wall below, on raking struts.
    slab(-7, 1.4, 7, 11, F, indoor, .5, steel, steel)
    for x in (-6.4, 0, 6.4):
        box(x, 9, F-.75, .5, 4.4, .5, steel)
        a, b = Vector((x, 7, 4.6)), Vector((x, 10.6, F-.8))
        bar(a, b, .24, steel, 6)
    tier(0, 11.1, F-1.3, F-.1, 13.6, .3, 14, .5, ivory, bevel=.06)
    Z0, Z1 = F+1, F+3
    for a, b, lean in (((7, 11), (-7, 11), .7), ((-7, 11), (-7, 4), .5), ((7, 4), (7, 11), .5)):
        fk.wall(a, b, F, 1, ivory, lining, t=.3)
        raked(a, b, Z0, Z1, lean)
    fk.wall((-7, 4), (-7, 1.5), F, 3, ivory, lining, t=.3)
    fk.wall((7, 1.5), (7, 4), F, 3, ivory, lining, t=.3)
    fk.wall((-7.15, 1.5), (7.15, 1.5), F, 3, ivory, lining, openings=[door(-4.6, 1.6), door(4.8, 1.6), window(0, 3.4, 1.1, 1.2, pane=clear, bars=1)], t=.3)
    slab(-7.9, 1.2, 7.9, 12.1, Z1+.35, deck, .4, lining, ivory)
    cope(-7.6, 1.5, 7.6, 11.8, Z1+.35, h=.7, over=.5)
    box(0, 12.35, Z1+.35, 15.6, .2, .4, blue)
    for i, x in enumerate((-4.4, 0, 4.4)):
        desk(x, 9.9, F, 0, 3.2)
    table(0, 5.6, F, 3, 1.4)
    case(1.6, 3, F, 1.6, .7, 2, steel)
    strips([(-3.4, 8), (3.4, 8), (0, 4)], Z1-.05)
    mast(-5, 4, Z1+.35, 8)
    mast(4, 6, Z1+.35, 5, False)
    lamps(0, 3, Z1+1.3, 0, .8)
    vent(0, 8, Z1+.35, 3, 2, 1)
    # Pipework and piers, as heavy as the drawing.
    pipe([(-9.7, 4, -.5), (-9.7, 4, 6), (-9.7, -3, 6), (-9.7, -3, F+1), (-8.2, -3, F+1), (-8.2, -3, F)], .34, rust, 10, True)
    pipe([(-9.6, 5.1, -.5), (-9.6, 5.1, 7), (-9.6, -4, 7)], .2, white_pipe, 8)
    for x in (-8.5, -.4, 8.5):
        pier(x, 7, -1.5, H-.6, 0, 1.2, 1.4)
        pier(x, -7, -1.5, H+.1, 180, 1.2, 1.3)
    for y in (-6.4, .8):
        pier(-9, y, -1.5, H+.1, 270, 1.2, 1.2)
    letters('PILOT HOUSE', 4.6, 7.02, 5.2, .8, 0, blue)
    rack(-8.2, -2.6, .08, 90, seed=2)
    case(-7.9, 2.4, .08, 1.2, 1.4, 1.2, orange)
    case(-2, -4.9, .08, 1.4, 1.3, 2, blue)
    for i in range(3):
        pallet_spot(i+1, -1.7, 1.2+1.8*i)
    desk(3.4, 1, .08, 0, 2.2)
    lockers(3, -6.3, .08, 0, 5)
    case(4.4, -2.6, .08, 1.2, .8, 2.1, ivory)
    bench(.2, 4.6, .08, 90)
    for x in (4, 6):
        cot(x, -5.4, 4, 180)
    table(3.4, 4, 4, 1.8, .9)
    strips([(-4.8, 3), (-4.8, -3)], H-.05)
    strips([(3.4, 3), (3.4, -4)], 3.75)
    strips([(4.4, 3), (4.4, -4)], H-.05)
    vent(-5, -4, F, 2.6, 1.8)
    point('bay', -4.6, 2, .08)
    point('door', 4.6, 6.8, .08)
    point('door.2', -6, -6.8, .08, 180)
    point('door.3', 8.8, -4.6, .08, 90)
    for i, x in enumerate((-4.4, 0, 4.4)):
        point('work.%d' % (i+1), x, 8.9, F)
    point('post.1', 1.6, 8.8)
    point('post.2', 6, -3, F)
    point('capture', 4, -.6, .08)
    point('spawn', 4.6, -3, 4)
    point('roof', -5, -1, F)


def beacon_tower(x, y, z0, z1, w=5., turn=0, s=1.5, flags=(0,), name='banner'):
    """The Compact's tower: battered, a recess of steel up its face, a neck, the paired lamps."""
    h = z1-z0
    tier(x, y, z0, z0+h*.82, w*1.25, w*1.25, w*.86, w*.86, stone, turn=turn, bevel=.12)
    tier(x, y, z0+h*.82, z0+h*.88, w*1.08, w*1.08, w*1.08, w*1.08, ivory, turn=turn, bevel=.08)
    tier(x, y, z0+h*.88, z1, w*.72, w*.72, w*.66, w*.66, stone, turn=turn, bevel=.08)
    box(x, y, z1+.12, w*.95, w*.95, .3, steel, turn)
    lamps(x, y, z1+.27, turn, s, w*.27/s)
    for t in range(0, 360, 90):
        q0, q1 = w*.6, w*.45
        px, py = off(x, y, turn+t, 0, (q0+q1)/2-.02)
        g = math.degrees(math.atan2(q0-q1, h*.7))
        if t in flags:
            px, py = off(x, y, turn+t, 0, w*.525)
            banner(px, py, z0+h*.8, turn+t, w*.36, h*.42, name)
        else:
            box(px, py, z0+h*.45, w*.24, .3, h*.62, steel, turn+t, tilt=g)
        with fine():
            for i in range(3):
                qx, qy = off(x, y, turn+t, 0, w*.545)
                box(qx, qy, z0+h*.85+0*i, w*.5, .08, h*.02, amber if t in (0, 180) else steel, turn+t)


@piece('Beacon powerhouse: the generators of the harbour lights under their tower, 26 m')
def beacon():
    H = 6.6
    plinth(-9, -7, 9, 7)
    hall(0, 0, 18, 14, 0, H, stone, lining,
         n=[bay(-4, shutter=shut), door(4.4, 1.8, leaf=blue)], s=[door(-6, leaf=blue), window(-1, 2.6, 1.2, 4)],
         e=[door(3.4, leaf=blue)], w_=[window(1.6, 3, 1.2, 4), window(-3.6, 2)])
    gate_front(-4, 7, 0)
    lintel(4.4, 7, 3, 3.2, 0, .7, 1.2)
    crown_wall(18, 14, H+.3, 1.1, .6, holes=[], gaps=[('w', -5.6, -3.8)])
    beacon_tower(5.6, -3.4, -1.5, 26, 5.4, 0, 1.7, (0, 270))
    fk.solid(5.6, -3.4, 3.3, 6.2, 6.2, 6.6)
    box(5.6, -3.4, 3.3, 6.2, 6.4, 6.5, lining)
    hx, hy = stairs(-9.95, 6, 0, H+.3, 180, steel, hand=ochre, rails='r', step=grate)
    slab(-10.8, hy-1.9, -8.9, hy, H+.3, grate, .16, steel)
    rail([(-10.75, hy), (-10.75, hy-1.85), (-9.4, hy-1.85)], H+.3, ochre)
    for y in (hy-.2, hy-1.7):
        block(-10.6, y, -1.5, H+.1, .18, .18, steel)
    for x in (-8.4, 1.2, 8.4):
        pier(x, 7, -1.5, H+.1, 0, 1.2, 1.3)
    for x in (-8.4, .6):
        pier(x, -7, -1.5, H+.1, 180, 1.2, 1.2)
    letters('BEACONS', 4.6, 7.02, 5, 1, 0, blue)
    genset(-1.6, -4.4, .08, 90, 3.6)
    genset(-5, -3.6, .08, 90, 3)
    rack(-7.9, 3.6, .08, 90, seed=3)
    case(1.4, 2.4, .08, .8, 3.4, 2.1, steel)
    desk(4.4, 1.4, .08, 0, 2.6)
    lockers(8.3, .8, .08, 90, 2)
    pallet_spot(1, .2, 5.2)
    pallet_spot(2, 0, -.6)
    pipe([(-1.6, -5.6, 2), (-1.6, -5.6, 5), (2.4, -5.6, 5)], .2, rust)
    pipe([(-5, -4.6, 2), (-5, -4.6, 5.4), (2.4, -4.6, 5.4)], .2, white_pipe)
    strips([(-4, 3), (-4, -4), (4, 3.6)], H-.05)
    vent(-4, 1, H+.3, 3, 2)
    vent(-3, -4.4, H+.3, 2, 2, 1.5)
    point('bay', -4, 2.2, .08)
    point('door', 4.4, 6.8, .08)
    point('door.2', -6, -6.8, .08, 180)
    point('door.3', 8.8, 3.4, .08, 90)
    point('work.1', 4.4, .5, .08)
    point('work.2', -3.3, -3.4, .08, 90)
    point('post.1', 1.4, 9)
    point('capture', -2.4, .6, .08)
    point('roof', -2, 4, H+.3)


@piece('Gate beacons: twin towers over the road, 18 m clear between them, a walk across at 11 m with a flight up each side')
def portal():
    F, X = 11.0, 12.0
    for s in sides:
        beacon_tower(s*X, 0, -1.5, 21, 5.2, 0, 1.7, (0, 180))
        with fine():
            for k in sides:
                box(s*(X-3.4), k*2.4, .55, .3, .3, 1.1, ochre)
    # The lintel is the walk: two deep beams, a floor, a roof of plate over the middle.
    slab(-X-5.2, -1.6, X+5.2, 1.6, F, grate, .3, steel, holes=[(-X-2.5, -1.6, -X+2.5, 1.6), (X-2.5, -1.6, X+2.5, 1.6)])
    for s in sides:                                      # round each tower on its land side
        slab(s*X-2.9, -4.7, s*X+2.9, -1.6, F, grate, .3, steel, holes=[(s*X-2.4, -2.9, s*X+2.4, -1.6)])
        slab(min(s*(X+2.5), s*(X+5.2)), -4.7, max(s*(X+2.5), s*(X+5.2)), -1.6, F, grate, .3, steel)
        slab(min(s*(X-2.5), s*(X-4.4)), -4.7, max(s*(X-2.5), s*(X-4.4)), -1.6, F, grate, .3, steel)
        rail([(s*(X-4.4), -1.6), (s*(X-4.4), -4.65), (s*(X+5.15), -4.65), (s*(X+5.15), -1.5)], F, ochre)
        for x in (X-3.4, X+4.4):
            a, b = Vector((s*x, -4.4, F-.4)), Vector((s*(X+(1.8 if x > X else -1.8)), -2.4, F-4))
            bar(a, b, .16, steel, 5)
    for k in sides:
        box(0, k*1.55, F-.75, 2*X-4.6, .5, 1.5, ivory, bevel=.06, hard=True)
        box(0, k*1.62, F+.5, 2*X-4.6, .24, 1., stone, bevel=.04, hard=True) if k > 0 else None
        box(0, k*1.84, F-.75, 2*X-6, .1, .6, blue)
    rail([(-X+4.4, -1.55), (X-4.4, -1.55)], F, ochre)
    with fine():
        for x in (-6, 0, 6):
            box(x, 0, F-.36, 1.4, .5, .12, warm)
    for s in sides:
        # Two flights with a landing between, on the side away from the road.
        x = s*(X+4.3)
        ay = 0
        run = (F/2)/math.tan(math.radians(fk.SLOPE))
        y0 = 1.6+2*run+1.8
        ax, ay = stairs(x, y0, 0, F/2, 180, steel, hand=ochre, step=grate)
        slab(x-.8, ay-1.8, x+.8, ay, F/2, grate, .16, steel)
        for k in sides:
            rail([(x+k*.86, ay), (x+k*.86, ay-1.8)], F/2, ochre)
        stairs(x, ay-1.8, F/2, F, 180, steel, hand=ochre, step=grate)
        for y in (ay-.2, ay-1.6):
            for k in sides:
                block(x+k*.7, y, -1.5, F/2-.2, .16, .16, steel)
        block(x+s*.7, 1.3, -1.5, F-.3, .2, .2, steel)
        block(x+s*.7, -4.4, -1.5, F-.3, .2, .2, steel)
    case(-3, .7, F, 1.8, .7, 1.2, ivory)
    case(4, -.7, F, 1.8, .7, 1.2, ivory)
    point('post.1', 0, 0, F)
    point('post.2', -8.2, 3.4)
    point('post.3', 8.2, 3.4)
    point('roof', -2, 0, F)


# ==== the landmarks ==========================================================================================

@piece('Terminal: arrivals under a raking glass front, a gallery over the desks, a freight door behind')
def terminal():
    F, B = 10.2, 6.4                                      # the eave in front, the roof behind
    plinth(-18, -9, 18, 9)
    hall(0, 0, 36, 18, 0, B, stone, lining, skip='n',
         s=[bay(12.6, shutter=shut), door(-11, 2, 2.8, leaf=blue), door(0, 2, 2.8, leaf=blue), window(-5.5, 5, 2, 1.2, pane=clear, bars=3)],
         e=[door(1.6, 2, 2.8, leaf=blue)], w_=[door(1.6, 2, 2.8, leaf=blue)])
    # The front: glass 9 m tall, behind concrete frames that lean out and knee over the roof.
    fk.wall((18, 8.8), (-18, 8.8), 0, 3.4, steel, steel, openings=[door(-9, 3.4, 2.9), door(9, 3.4, 2.9), window(-14.6, 5.4, 2.2, .7, pane=clear, bars=3), window(14.6, 5.4, 2.2, .7, pane=clear, bars=3),
                                                                  window(-3, 5, 2.2, .7, pane=clear, bars=3), window(3, 5, 2.2, .7, pane=clear, bars=3)], t=.3)
    raked((18, 8.8), (-18, 8.8), 3.4, F-.6, 1.6, 2)
    for s in sides:                                       # the cheeks that follow the slope
        x = s*17.8
        for k in sides:
            face([(x+k*.2, -8.8, B), (x+k*.2, 8.8, B), (x+k*.2, 10.2, F-.2), (x+k*.2, 2, F-.2)], stone if k == s else lining, (k, 0, 0))
        solid(x, 4, (B+F)/2, .4, 9.6, F-B)
        solid(x, -5, B+.9, .4, 7, 1.8)
    pts = [(-9.3, B), (2, F), (11.4, F), (11.4, F-.45), (2, F-.45), (-9.3, B-.45)]
    for (y0, z0), (y1, z1), c, n in ((pts[0], pts[1], deck, 1), (pts[1], pts[2], deck, 1), (pts[2], pts[3], ivory, 0), (pts[4], pts[3], lining, -1), (pts[5], pts[4], lining, -1), (pts[0], pts[5], ivory, -2)):
        out = (0, 1, 0) if n == 0 else (0, -1, 0) if n == -2 else (0, 0, n)
        face([(-18.6, y0, z0), (18.6, y0, z0), (18.6, y1, z1), (-18.6, y1, z1)], c, out)
    for s in sides:
        face([(s*18.6, y, z) for y, z in pts], ivory, (s, 0, 0))
    g = math.degrees(math.atan2(F-B, 11.3))
    solid(0, -3.65, (B+F)/2-.23, 37.2, math.hypot(11.3, F-B), .45, 0, g)
    solid(0, 6.7, F-.225, 37.2, 9.4, .45)
    for x in (-18.4, -6.2, 6.2, 18.4):                      # the frames
        w = 1.3
        prof = [(12.2, -1.5), (13.6, -1.5), (14.2, 6.4), (12.6, F+1.3), (1.6, F+1.3), (-9.8, B+1.2), (-10.8, B-.6), (-10.4, -1.5), (-9.2, -1.5), (-9.3, B), (2, F), (11, F), (12.6, 6.2)]
        P = [[(x+k*w/2, y, z) for y, z in prof] for k in sides]
        quads = [(0, 1, 2, 12), (12, 2, 3, 11), (11, 3, 4, 10), (10, 4, 5, 9), (9, 5, 6, 8), (8, 6, 7)]
        for i, k in enumerate(sides):
            for q in quads:
                face([P[i][j] for j in q], stone, (k, 0, 0))
        n = len(prof)
        c = Vector((x, 2, 2))
        for a, b in ((0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 7), (7, 8), (8, 9), (9, 10), (10, 11), (11, 12), (12, 0)):
            (ya, za), (yb, zb) = prof[a], prof[b]
            face([P[0][a], P[1][a], P[1][b], P[0][b]], stone, (0, -(zb-za), yb-ya) if a < 7 and False else (0, zb-za, -(yb-ya)))
        solid(x, 13.1, 2.4, w, 1.6, 7.8)
        solid(x, 13.1, 8.6, w, 2, 4.6)
        solid(x, 6.6, F+.65, w, 10, 1.3)
        solid(x, -9.9, 2.4, w, 1.3, 7.8)
        solid(x, -3.8, (B+F)/2+.62, w, 11.8, 1.2, 0, g)
    box(0, 11.5, F-.1, 37.2, .3, .9, blue)
    with fine():
        box(0, 11.68, F-.58, 34, .1, .1, amber)
    letters('HAVEN LOCK', 0, 11.67, F-.05, .8, 0, white)
    lamps(-17, 9, F+1.3, 0, .8)
    lamps(17, 9, F+1.3, 0, .8)
    gate_front(12.6, -9, 180)
    # Within: the desks under a gallery at the back, the freight room apart.
    slab(-17.6, -8.6, 8.3, -3, 3.6, deck, .25, lining, holes=[])
    fk.wall((8.4, .2), (17.6, .2), .08, 6.2, lining, openings=[door(-2.4, 1.8, 2.6), window(2, 3, 1.1, 1.1, pane=clear)], t=.3)
    fk.wall((8.4, -8.6), (8.4, .05), .08, 6.2, lining, openings=[door(2.6, 1.6, 2.5)], t=.3)
    rail([(-16, -3), (8.3, -3)], 3.6, ochre)
    stairs(-10.7, -2.1, .08, 3.6, 270, steel, hand=ochre, rails='lr', step=grate)
    slab(-17.6, -3, -15.95, -1.2, 3.6, deck, .25, lining)
    rail([(-15.9, -3), (-15.9, -2.95)], 3.6, ochre)
    rail([(-17.5, -1.2), (-15.9, -1.2)], 3.6, ochre)
    for x in (-13, -5, 2):
        block(x, -3.2, .08, 3.35, .4, .4, stone)
    for x in (-8, -1.6, 5):
        desk(x, -4.4, .08, 180, 3)
        case(x, -7.9, .08, 2.6, .6, 2, blue) if x != -1.6 else None
    for x in (-13, 0, 13):
        lathe(x, 3.4, [(1.4, .08), (1.4, .65), (1.2, .65), (1.2, .5)], stone, 10, False)
        fk.disc_solid(x, 3.4, 1.4, .08, .65, 8)
        fk.tree(x, 3.4, .5, 4.6, bark, 'leaf', int(x)+20, n=60, hard=False)
        solid(x, 3.4, 1.6, .4, .4, 2.4)
    for x in (-6.2, 6.2):
        case(x, 4.4, .08, .5, 4, 2.3, blue)
        for k in sides:
            box(x+k*.27, 4.4, 1.5, .04, 3.4, 1, screen)
        bench(x-1.5, 3.8, .08, 90)
        bench(x+1.5, 3.8, .08, 90)
    case(-15.6, 5.6, .08, 1.4, 2, 2, ivory)
    case(15.8, 5.6, .08, 1.4, 2, 2, ivory)
    for x in (-13, -8, -3, 3):
        table(x, -6, 3.6, 1.8, .9)
    rack(16.9, -5.2, .08, 90, seed=1)
    for i in range(3):
        pallet_spot(i+1, 9.6+0*i, -6.6) if i == 0 else pallet_spot(i+1, 9.8+1.8*(i-1), -4.4)
    strips([(-12, 1), (-4, 1), (4, 1), (12, 1), (-9, 6), (0, 7), (9, 6)], F-1.6, w=3)
    strips([(-12, -6), (-4, -6), (4, -6)], 3.35)
    strips([(13, -6)], B-.3)
    point('bay', 12.6, -4.4, .08, 180)
    for i, (x, y, t) in enumerate(((-9, 8.6, 0), (9, 8.6, 0), (-11, -8.8, 180), (0, -8.8, 180), (17.8, 1.6, 90), (-17.8, 1.6, 270))):
        point('door' if not i else 'door.%d' % (i+1), x, y, .08, t)
    for i, x in enumerate((-8, -1.6, 5)):
        point('work.%d' % (i+1), x, -5.4, .08, 0)
    point('post.1', -3, 10.6)
    point('post.2', 4, -3.8, 3.6)
    point('spawn', -13, -7.6, 3.6)
    point('capture', -2, 1, .08)


@piece('The Citadel: a great hall under twin towers, offices on two floors, a store with a truck bay, terraces above')
def citadel():
    H, G = 9.0, 4.4
    plinth(-22, -15, 22, 15)
    hall(0, 0, 44, 30, 0, H, stone, lining,
         n=[door(-2.2, 2.6, 3.8), door(2.2, 2.6, 3.8), window(-14.6, 6, 2.4, 1, pane=clear, bars=3), window(14.6, 6, 2.4, 1, pane=clear, bars=3)],
         s=[bay(-15, shutter=shut), door(15.6, 1.8, leaf=blue), window(6, 4, 1.4, 5.2)],
         e=[door(6, 2, 3, leaf=blue), window(-3, 3)], w_=[door(8, 2, 3, leaf=blue), window(1, 3)])
    crown_wall(44, 30, H+.3, 1.25, .75, holes=[(9.2, -11.2, 10.9, -5)], gaps=[])
    # The upper house: set back, 24 x 16 and one storey more, with a terrace all round it.
    U = H+.3
    hall(0, -4, 24, 14, U, 4.6, ivory, lining,
         n=[door(-6, 1.8, 2.6), door(6, 1.8, 2.6), window(0, 6, 2, .9, pane=clear, bars=3)],
         e=[door(-1, 1.8, 2.6)], w_=[door(-1, 1.8, 2.6)], s=[window(-6, 5, 1.6, 1, pane=clear, bars=2), window(5, 5, 1.6, 1, pane=clear, bars=2)])
    slab(-12, -11, 12, 3, U+4.9, deck, .3, lining, stone)
    cope(-12, -11, 12, 3, U+4.9)
    # Twin towers with a slot of glass between them.
    T = 40.
    for s in sides:
        tier(s*5.2, -6.6, U+4.6, T-6, 7, 8, 5.6, 6.6, stone, bevel=.2)
        tier(s*5.2, -6.6, T-6, T-4.6, 6.6, 7.6, 6.6, 7.6, ivory, bevel=.12)
        tier(s*5.2, -7, T-4.6, T, 4.6, 5.4, 4, 4.8, stone, bevel=.15)
        for k in sides:
            tier(s*5.2+k*2.6, -3.2, U+4.6, T-9-3*(k == s), 1.3, 1.6, 1, .9, ivory, bevel=.08)
        lamps(s*5.2, -7, T, 0, 1.6, .85)
        banner(s*5.2, -2.45, T-12, 0, 2.2, 12.)
        for i in range(6):
            pane(s*8.55-s*.07*i, -6.6, U+8+3.2*i, 3.4, 1.3, 90*s, lit if i % 3 else glass)
            pane(s*5.2, -10.55+.09*i, U+8+3.2*i, 3, 1.3, 180, glass if i % 3 else lit)
    box(0, -7, (U+4.6+T-9)/2, 5, 4.6, T-9-U-4.6, glass, hard=True)
    with fine():
        for i in range(9):
            box(0, -4.6, U+6+2.1*i, 4.6, .3, .2, steel)
        for x in (-1.2, 0, 1.2):
            box(x, -4.62, (U+4.6+T-9)/2, .16, .3, T-9-U-4.6, steel)
    box(0, -7, T-8.4, 5, 5.4, 1.4, ivory, bevel=.1)
    mast(0, -7, T-7.7, 13)
    # The front: four great piers, the lintel, banners between.
    for x in (-10.4, -5.4, 5.4, 10.4):
        tier(x, 16, -1.5, H+3, 2.2, 3.4, 1.5, 1.6, stone, bevel=.12)
    box(0, 16.4, H-1.6, 9.4, 2.4, 1.9, blue, bevel=.14, hard=True)
    letters('HAVEN LOCK', 0, 17.62, H-1.6, 1.15, 0, white)
    with fine():
        box(0, 16.4, H-2.62, 6, .4, .14, amber)
    for s in sides:
        banner(s*7.9, 15.05, H-.4, 0, 2.3, 6.4)
        lamps(s*5.4, 16, H+3, 0, 1, .75)
        for x in (18, 21.2):
            pier(s*x, 15, -1.5, H+.2, 0, 1.4, 1.6)
        for y in (-14.2, -7, 0+3.4, 14.2):
            pier(s*22, y, -1.5, H+.2, 90*s, 1.4, 1.5)
        panes((s*22, -12), (s*22, 12), 7, 1.4, 90*s, 5, 2.8, s)
        pane(s*14.6, 15, 6.7, 6, 1.5, 0, lit)
        lintel(s*22, 7+s*-1, 3.4, 3.6, 90*s, .8, 1.3)
    for x in (-21.2, -9.6, 2.6, 9.6, 21.2):
        pier(x, -15, -1.5, H+.2, 180, 1.4, 1.4)
    gate_front(-15, -15, 180)
    pane(-15, -15, 7.2, 5, 1.2, 180, lit)
    # Great hall x -8..8, y -4..14; wings each side; store in the back left.
    for s in sides:
        fk.wall((s*8.4, -14.6 if s > 0 else -4), (s*8.4, 14.6), .08, G-.25, lining, openings=[door(9.4-(5.3 if s < 0 else 0), 2, 2.8), door(1.4-(5.3 if s < 0 else 0), 1.8, 2.8)], t=.35)
        for y in (-1, 5, 11):
            block(s*6.6, y, .08, H, .9, .9, stone)
        slab(min(s*8.2, s*21.6), -3.9 if s < 0 else -14.6, max(s*8.2, s*21.6), 14.6, G, deck, .25, lining,
             holes=[(12.6, -4.95, 14.3, 1.05)] if s > 0 else [(-14.3, 1.3, -12.6, 7.25)])
        rail([(s*8.2, 14.4), (s*8.2, -3.8)], G, ochre)
    slab(-8.2, -14.6, 8.2, -3.9, G, deck, .25, lining)
    rail([(-8.2, -3.9), (8.2, -3.9)], G, ochre)
    fk.wall((-21.6, -4), (-8.4, -4), .08, H-.1, lining, openings=[door(4.4, 1.8, 2.6)], t=.35)
    fk.wall((-8.4, -14.6), (-8.4, -4.2), .08, H-.1, lining, openings=[door(2, 1.8, 2.6)], t=.35)
    fk.wall((-8.2, -5), (8.2, -5), .08, G-.3, lining, openings=[door(-5.6, 1.8, 2.8), door(5.6, 1.8, 2.8)], t=.35)
    stairs(13.45, 1.55, .08, G, 180, steel, hand=ochre, step=grate)
    stairs(-13.45, .75, .08, G, 0, steel, hand=ochre, step=grate)
    stairs(10.05, -12.2+.0, G, U, 0, steel, hand=ochre, step=grate)
    rail([(12.6, -4.6), (12.6, 1.1), (14.3, 1.1), (14.3, -4.6)], G, ochre)
    rail([(-12.6, 7.1), (-12.6, 1.3), (-14.3, 1.3), (-14.3, 7.1)], G, ochre)
    # What is in it: a seat of government that is also a rescue headquarters.
    lathe(0, 6.4, [(3.2, .08), (3.2, .5), (2.9, .5), (2.9, .4)], stone, 16, False)
    fk.disc_solid(0, 6.4, 3.2, .08, .5, 10)
    tier(0, 6.4, .4, 3.6, 1.7, 1.7, 1, 1, stone, bevel=.1)
    lamps(0, 6.4, 3.6, 0, .8, .5)
    for s in sides:
        bench(s*4.6, 1.8, .08, 0)
        bench(s*4.6, 11, .08, 0)
    box(0, -2.9, .6, 7, 1.1, 1.05, blue, bevel=.06, hard=True)
    box(0, -2.9, 1.16, 7.2, 1.3, .08, lining)
    with mark('sign'):
        box(0, -4.75, 2.5, 3, .1, 2.4, blue)
        arch(0, -4.69, 2.55, .9, 0)
    for x in (-4, 0, 4):
        desk(x, -9, .08, 0, 2.6)
        lockers(x, -14.2, .08, 0, 4)
    for y in (4.6, 9, 12.6):
        desk(18.6, y, .08, 90, 2.4) if y != 4.6 else case(18, 3, .08, 2, .8, 2, ivory)
    case(11.2, 9.6, .08, .9, 3, 2.1, ivory)
    table(18, -2, .08, 2.6, 1.2)
    for i, y in enumerate((-8, -11)):
        rack(20.8, y, .08, 90, seed=i)
        rack(12, y, .08, 90, seed=i+4)
    for x, y in ((-18, 12), (-18, 2)):
        table(x, y, .08, 2.6, 1.2)
    case(-11, 10, .08, .9, 3, 2.1, blue)
    for i, (x, y) in enumerate(((-20.9, -12.6), (-20.9, -9.6), (-20.9, -6.6))):
        rack(x, y, .08, 90, seed=i)
    case(-10, -11.6, .08, 1.3, 1.8, 2, orange)
    for i in range(4):
        pallet_spot(i+1, -18.6+1.9*i, -5.4) if i < 3 else pallet_spot(4, -10, -13.7)
    for x in (-5, 0, 5):
        desk(x, -12, G, 0, 2.6)
        table(x, -7.4, G, 2.2, 1)
    for s in sides:
        for y in (3, 11.6):
            desk(s*18.6, y, G, 90*s, 2.4)
        cot(s*20, 7.4, G, 90*s)
        lockers(s*17, 14.2, G, 0, 5)
    table(0, -4, U, 5, 2)
    for x in (-9, 9):
        desk(x, -8.6, U, 180, 3)
    case(-3.6, .6, U, 2.4, .7, 2, ivory)
    case(3.6, .6, U, 2.4, .7, 2, ivory)
    strips([(0, 1), (0, 10), (-4, 5.6), (4, 5.6), (-15, -8), (-15, -12)], H-.1, w=3.4)
    strips([(-15, 0), (-15, 10), (15, 6), (15, -8), (0, -8), (0, -12), (17, 12)], G-.28)
    strips([(-15, 5), (15, 5), (0, -9), (15, -8)], H-.1)
    strips([(-5, -4), (5, -4)], U+4.5)
    for s in sides:
        bed(min(s*13.6, s*20.6), 11, max(s*13.6, s*20.6), 13.6, U, seed=2+s, tall=1.3)
        bed(min(s*18.6, s*20.8), -10, max(s*18.6, s*20.8), 8, U, seed=5+s, tall=1.3)
        bed(min(s*1.2, s*9), 11.6, max(s*1.2, s*9), 13.8, U, seed=8+s, tall=1.1)
    vent(-15, -11.6, U, 3, 2)
    vent(15.4, -11.6, U, 3, 2)
    point('bay', -15, -9.8, .08, 180)
    for i, (x, y, t) in enumerate(((-2.2, 14.8, 0), (2.2, 14.8, 0), (21.8, 6, 90), (-21.8, 8, 270), (15.6, -14.8, 180))):
        point('door' if not i else 'door.%d' % (i+1), x, y, .08, t)
    for i, x in enumerate((-4, 0, 4)):
        point('work.%d' % (i+1), x, -10, .08)
    point('work.4', 5, -13, G)
    point('post.1', -3.6, 18.2)
    point('post.2', 3.6, 18.2)
    point('post.3', 0, 9.6, U)
    point('capture', 0, .6, .08)
    point('spawn', 17.4, -8, G)
    point('roof', 12, 8, U)


@piece('Council rotunda, 24 m across, a glazed drum under a wide roof; shut')
def rotunda():
    R = 12.
    lathe(0, 0, [(R+1.2, -1.5), (R+1.2, .4), (R-.4, .4)], grit, 32, False)
    lathe(0, 0, [(R-.6, .3), (R-.6, 3.6), (R+.4, 3.8), (R+.4, 4.6), (R-1.2, 4.6)], ivory, 32, False)
    lathe(0, 0, [(R-1.5, 4.6), (R-1.5, 7.6)], lit, 32, False)
    lathe(0, 0, [(R-1.5, 7.5), (R+1.3, 7.9), (R+1.4, 8.5), (R+.6, 9), (R*.55, 9.7), (R*.5, 9.7)], ivory, 32, False)
    lathe(0, 0, [(R*.5, 9.6), (R*.5, 10.8), (R*.56, 11), (R*.56, 11.4), (0, 12.1)], stone, 24, False)
    lathe(0, 0, [(R-.55, 2.8), (R-.55, 3.45)], blue, 32, False)
    fk.disc_solid(0, 0, R+1.1, -1.5, .4, 16)
    fk.disc_solid(0, 0, R-.5, .4, 4.6, 16)
    fk.disc_solid(0, 0, R-1.4, 4.6, 7.6, 16)
    fk.disc_solid(0, 0, R+1.2, 7.7, 9, 16)
    fk.disc_solid(0, 0, R*.54, 9, 11.4, 12)
    for i in range(24):
        a = 15*i
        with fine():
            px, py = off(0, 0, a, 0, R-1.45)
            box(px, py, 6.1, .2, .3, 3, steel, a)
        if i % 3 == 1:
            px, py = off(0, 0, a, 0, R-.6)
            pier(px, py, -.2, 4.4, a, 1.2, 1.4)
        elif i % 3 == 2:
            px, py = off(0, 0, a+7.5, 0, R-.6)
            pane(px, py, 1.9, 3.6, 1.5, a+7.5, glass if i % 2 else lit)
    door_ = off(0, 0, 0, 0, R-.45)
    box(door_[0], door_[1], 1.7, 3, .3, 2.6, steel, hard=True)
    box(door_[0], door_[1]+.1, 1.65, 2.4, .3, 2.4, lit)
    lintel(door_[0], door_[1]-.1, 3.1, 4.4, 0, .9, 1.8)
    for i in range(5):
        a = 72*i
        px, py = off(0, 0, a+180, 0, R*.5+.05)
        pane(px, py, 10.2, 3, .7, a+180, lit)
    mast(0, 0, 12, 6)


@piece('Harbour tower: watch rooms over a steel recess, 30 m, the lamps on its head; shut')
def tower():
    beacon_tower(0, 0, -1.5, 27, 7.4, 0, 2., (0, 90, 270))
    box(0, 0, 19.6, 9.6, 9.6, .5, steel, hard=True)
    for (a, b) in (((4.4, 4.4), (-4.4, 4.4)), ((-4.4, 4.4), (-4.4, -4.4)), ((-4.4, -4.4), (4.4, -4.4)), ((4.4, -4.4), (4.4, 4.4))):
        raked(a, b, 19.9, 22.2, .5, 1.5)
    box(0, 0, 21, 8.4, 8.4, 2.2, lit)
    box(0, 0, 22.5, 10.8, 10.8, .6, ivory, bevel=.1, hard=True)
    box(0, 4.75, 1.5, 2.2, .4, 3, steel)
    lintel(0, 4.5, 3.1, 3.4, 0, .7, 1.3)
    ring = [(-5, -5), (5, -5), (5, 5), (-5, 5), (-5, -5)]
    mast(3.6, 3.6, 22.8, 7)
    mast(-3.6, -3.6, 22.8, 5, False)


@piece('Storm gate: the road over three gates, 118 x 26 m, a tower at each corner, a machine walk under the deck. The deck is at 0, the water 9 m under it; its front looks up the inlet')
def lock():
    L, W, D = 59., 6.5, 13.                               # half length, half the road, half the breadth
    SEA, BED = -9., -21.
    fk.pit(-L, -D-6, L, D+6)
    # Abutments, and four piers with three gates between them.
    for s in sides:
        tier(s*51.5, 0, BED, -.4, 15, 25.4, 15, 24, stone, bevel=.2)
    P = (-36, -12, 12, 36)
    for x in P:
        tier(x, 0, BED, -4.9, 5, 27, 4.5, 24, stone, bevel=.2)
        box(x, 3.4, -3, 4.4, 16.2, 3.8, stone, hard=True)     # the machine walk goes through
        box(x, -11, -3, 4.4, 1.6, 3.8, stone, hard=True)
        for k in sides:
            tier(x, k*13, BED, -2.4, 4.4, 3.4, 3.2, 1, stone, bevel=.15)
    # The deck: road, two walks behind kerbs.
    fk.slab(-L, -W, L, W, 0, tar, 1.1, grit, stone)
    for k in sides:
        a, b = sorted((k*W, k*(W+3.2)))
        fk.slab(-L, a, L, b, .14, grate, .5, steel, stone)
        for a, b in ((-L, L),) if k > 0 else ((-L, -32.8), (-31.1, 31.1), (32.8, L)):
            rail([(a, k*(W+3.1)), (b, k*(W+3.1))], .14, ochre, every=3)
        rail([(-L, k*(W+.12)), (-7, k*(W+.12))], .14, ochre, every=3)
        rail([(7, k*(W+.12)), (L, k*(W+.12))], .14, ochre, every=3)
        box(0, k*(W+3), -1, 2*L, .5, 1.6, ivory)
        box(0, k*(W+3.27), -.9, 2*L, .06, .5, blue)
        with fine():
            for i in range(24):
                box(-L+2.4+i*4.93, k*(W+2.6), .16, .8, .16, .04, warm)
    with fine():
        for i in range(19):
            box(-54+i*6, 0, .012, 3, .16, .015, ochre)
        for k in sides:
            box(0, k*(W-.5), .012, 2*L, .16, .015, white)
    # Machine houses on the piers, outside the walks: cover along the bridge.
    for x in P:
        for k in sides:
            if k > 0:
                box(x, k*11.6, 1.2, 3.8, 2.6, 2.6, ivory, bevel=.1, hard=True)
                box(x, k*11.6, 2.62, 4.2, 3, .3, steel)
                box(x, k*11.6, -.7, 4.2, 3, 1.4, stone, hard=True)
                pane(x, k*11.6+1.3, 1.4, 1.8, .9, 0, lit)
    # Towers.
    for s in sides:
        for k in sides:
            x, y = s*47, k*14.2
            tier(x, y, BED, 8, 9.4, 9.4, 6.4, 6.4, stone, bevel=.25)
            tier(x, y, 8, 9.2, 7.4, 7.4, 7.4, 7.4, ivory, bevel=.14)
            tier(x, y, 9.2, 17, 5.2, 5.2, 4.4, 4.4, stone, bevel=.2)
            box(x, y, 17.2, 6, 6, .4, steel)
            lamps(x, y, 17.4, 0, 2.1, .72)
            t = 0 if k > 0 else 180
            g = math.degrees(math.atan2(1.5, 28.6))
            for q in (0, 1):
                qx, qy = off(x, y, t+(0 if q == 0 else -90*s*k), 0, 3.95)
                if q == 0:
                    box(qx, qy, -1.5, 3.4, .25, 7, blue, t, tilt=g)
            qx, qy = off(x, y, t, 0, 4.16)
            with mark('sign'):
                arch(qx, qy, .4, 1.1, t)
            for i in range(2):
                px, py = off(x, y, 90*s, 0, 2.55-.1*i)
                pane(px, py, 11.2+3*i, 2, 1.3, 90*s, lit)
                px, py = off(x, y, t, 0, 2.55-.1*i)
                pane(px, py, 11.2+3*i, 2, 1.3, t, lit)
    # Three gates, ribbed steel, the sea coming over their sills to the south.
    for x in (-24, 0, 24):
        box(x, -3, (BED-3)/2, 19.8, 1.2, -3-BED, steel, hard=True)
        with fine():
            for i in range(9):
                box(x-8.8+2.2*i, -3.8, (BED-3)/2, .4, .5, -3-BED, dark)
        for z in (-4, -7, -10):
            box(x, -3.85, z, 19.6, .6, .5, steel)
        for i in range(5):                                  # the falls
            a = x-7.6+3.8*i
            with mark('water'):
                w = 1.5
                pts = [(-4.2, -5.6), (-5.1, -6.2), (-5.9, -7.4), (-6.3, -9.4)]
                for (y0, z0), (y1, z1) in zip(pts, pts[1:]):
                    face([(a-w, y0, z0), (a+w, y0, z0), (a+w*1.1, y1, z1), (a-w*1.1, y1, z1)], foam, (0, -1, .3))
                face([(a-w*1.3, -6, SEA+.06), (a+w*1.3, -6, SEA+.06), (a+w*1.7, -10.5, SEA+.05), (a-w*1.7, -10.5, SEA+.05)], foam, (0, 0, 1))
            box(a, -4, -5.4, 3.3, .8, .3, dark)
    # The machine walk under the deck, on the south side: from end to end, past the gate drums.
    F = -4.6
    fk.slab(-44, -9.6, 44, -5.4, F, grate, .25, steel)
    for a, b in ((-44, -23.9), (-22.1, 22.1), (23.9, 44)):
        rail([(a, -9.5), (b, -9.5)], F, ochre, every=3)
    for x in (-24, 0, 24):
        fk.sk.tube([Vector((x-5, -4.2, F+1.1)), Vector((x+5, -4.2, F+1.1))], .9, ochre, 14, smooth=True)
        solid(x, -4.4, F+1, 10.4, 1.9, 2)
        genset(x+7.4, -6.2, F, 0, 2.6)
        case(x-7.6, -8.6, F, 1.6, 1.1, 1.2, ivory)
        light(x-5, -7.4, -1.15)
        light(x+5, -7.4, -1.15)
    for s in sides:
        # Down from the walk: a flight on the south face, outside the rail.
        stairs(s*24, -10.7, F, .14, 90*s, steel, hand=ochre, step=grate)
        fk.slab(min(s*22, s*24), -11.55, max(s*22, s*24), -9.6, F, grate, .2, steel)
        rail([(s*24, -11.5), (s*22.1, -11.5), (s*22.1, -9.6)], F, ochre)
        fk.slab(min(s*31, s*32.8), -11.55, max(s*31, s*32.8), -9.7, .14, grate, .2, steel)
        rail([(s*31.1, -11.5), (s*32.75, -11.5), (s*32.75, -9.7)], .14, ochre)
    point('post.1', -40, 8, .14)
    point('post.2', 40, 8, .14, 180)
    point('work.1', -12, -7.4, F, 0)
    point('work.2', 12, -7.4, F, 0)
    point('capture', 0, 0, 0)


# ==== streets, walls, the harbour ============================================================================

def ring(r0, r1, a0, a1, z0, z1, color, side=None, n=4, hard=True, top=None):
    """A piece of a ring round (0, 0), from r0 to r1 and between two angles (degrees clockwise from +Y)."""
    A = [math.radians(a0+(a1-a0)*i/n) for i in range(n+1)]
    def p(r, a, z): return (r*math.sin(a), r*math.cos(a), z)
    side = side or color
    for a, b in zip(A, A[1:]):
        m = ((a+b)/2)
        o = Vector((math.sin(m), math.cos(m), 0))
        face([p(r0, a, z1), p(r1, a, z1), p(r1, b, z1), p(r0, b, z1)], top or color, (0, 0, 1))
        face([p(r0, a, z0), p(r1, a, z0), p(r1, b, z0), p(r0, b, z0)], side, (0, 0, -1))
        face([p(r1, a, z0), p(r1, b, z0), p(r1, b, z1), p(r1, a, z1)], side, o)
        face([p(r0, a, z0), p(r0, b, z0), p(r0, b, z1), p(r0, a, z1)], side, -o)
        if hard:
            c = Vector((0, 0, (z0+z1)/2))+o*(r0+r1)/2*math.cos((b-a)/2)
            solid(*c, 2*r1*math.sin((b-a)/2), (r1-r0), z1-z0, math.degrees(m))
    for a, k in ((A[0], -1), (A[-1], 1)):
        face([p(r0, a, z0), p(r1, a, z0), p(r1, a, z1), p(r0, a, z1)], side, (k*math.cos(a), -k*math.sin(a), 0))


RING = 96.                                               # the middle of the arcade round the landing
ARC = 11.25


def _arc(stair):
    """One of 32 segments of the arcade that closes the landing; the middle of the ring is at y = +RING,
    so its shops look to +Y. Its roof is a walk with planters."""
    H, t = 5.0, 4.
    def at(r, a):                                        # r from the ring's middle; a along it
        q = math.radians(a)
        return -r*math.sin(q), RING-r*math.cos(q)
    def band(r0, r1, z0, z1, c, a0=-ARC/2, a1=ARC/2, n=4, hard=True, top=None):
        A = [a0+(a1-a0)*i/n for i in range(n+1)]
        for a, b in zip(A, A[1:]):
            P = [at(r0, a), at(r1, a), at(r1, b), at(r0, b)]
            m = Vector((*at(1, (a+b)/2), 0))-Vector((0, RING, 0))
            face([(*q, z1) for q in P], top or c, (0, 0, 1))
            face([(*q, z0) for q in P], c, (0, 0, -1))
            face([(*P[1], z0), (*P[2], z0), (*P[2], z1), (*P[1], z1)], c, m)
            face([(*P[0], z0), (*P[3], z0), (*P[3], z1), (*P[0], z1)], c, -m)
            for u, v, k in ((0, 1, a), (3, 2, b)):
                if k in (a0, a1):
                    face([(*P[u], z0), (*P[v], z0), (*P[v], z1), (*P[u], z1)], c, (-1 if k == a1 else 1, 0, 0))
            if hard:
                x, y = at((r0+r1)/2, (a+b)/2)
                solid(x, y, (z0+z1)/2, 2*r1*math.sin(math.radians(b-a)/2), r1-r0, z1-z0, (a+b)/2)
    way = 2.2                                            # the passage through the steps' segment, degrees
    if stair:
        band(94.6, 100, -1, H, stone, way, ARC/2, 2, top=deck)
        band(94.6, 100, -1, H, stone, -ARC/2, -way, 2, top=deck)
        band(94.6, 100, H-1, H, stone, -way, way, 2, top=deck)
    else:
        band(94.6, 100, -1, H, stone, top=deck)
    if not stair:
        band(92.2, 94.7, H-.7, H, stone, top=deck)
    else:
        band(92.2, 94.7, H-.7, H, stone, -way, ARC/2, 3, top=deck)
    band(91.9, 92.2, H-.9, H+.9, ivory, *((-way, ARC/2, 3) if stair else (-ARC/2, ARC/2, 4)))
    band(91.84, 91.9, H-.75, H-.2, blue, *((-way, ARC/2, 3) if stair else (-ARC/2, ARC/2, 4)), hard=False)
    band(99.7, 100.3, H-.6, H+1, ivory)
    band(91.6, 100, -1, .12, flags, hard=True)
    for i in range(4):
        a = ARC*((i+.5)/4-.5)
        turn = a
        x, y = at(94.6, a)
        if not (stair and abs(a) < 3):
            pane(x, y, 1.75, 3.2, 2.5, turn, lit if i % 2 else glass)
        elif not stair:
            pass
        x, y = at(100.05, a)
        if i in (0, 3):
            pane(x, y, 3.2, 2.6, 1.1, 180+turn, lit if i else glass)
    for a in (-ARC/2, 0, ARC/2):
        if a and stair and a < 0 or (stair and not a):
            continue
        x, y = at(92.5, a*.985)
        block(x, y, 0, H-.7, .7, .7, stone, a)
        x, y = at(100, a*.98)
        pier(x, y, -1.5, H+.3, 180+a, 1.2, 1.2)
    if stair:
        x, y = at(93.2, -way-.35)
        # up along the front, to the walk
        x1, y1 = at(93.3, -way)
        run = (H-.08)/math.tan(math.radians(fk.SLOPE))
        g = 90-(way+1.5)
        u = Vector((math.sin(math.radians(-90-way-2)), 0, 0))
        stairs(x1+run, y1+.5, .08, H, 270, stone, hand=ochre, step=stone, shut=True, w=1.7)
        for k in sides:
            x, y = at(94.55, k*way)
            block(x, y, 0, H-1, .5, .5, steel, k*way, hard=False)
        x, y = at(94.6, 0)
        lintel(x, y, H-1.75, 7.4, 0, .75, .5)
    # On the roof: planters, so that the walk is a place to be and a place to fight from.
    for i in range(3):
        a = ARC*((i+.5)/3-.5)
        if stair and i == 0:
            continue
        x, y = at(98.4, a)
        block(x, y, H, H+.6, 4.4, 1.6, ivory, a)
        for k in range(5):
            px, py = off(x, y, a, (k-2)*.85, .2*(-1)**k)
            bush(px, py, H+.5, .62, ('heather', 'grass', 'leaf', 'heather', 'small')[(k+i) % 5], i*5+k)
    with fine():
        for i in range(4):
            a = ARC*((i+.5)/4-.5)
            if stair and a < 0:
                continue
            x, y = at(93.3, a)
            box(x, y, H-.78, 1.6, .3, .1, warm, a)
        for a in (-3.4, 3.4):
            if stair and a < 0:
                continue
            x, y = at(91.8, a)
            banner(x, y, H-.3, a, 1.1, 3.) if a > 0 else None


@piece('Arcade segment, 11.25 degrees of a ring of 96 m: shops under a walk with planters')
def arc():
    _arc(False)


@piece('Arcade segment with a way through and steps to the walk on its roof')
def arc_steps():
    _arc(True)


@piece('Paving, 16 x 16 m')
def paving():
    fk.slab(-8, -8, 8, 8, .08, flags, .6, stone, stone)
    with fine():
        for a, b, w, d in ((0, 7.9, 16, .2), (7.9, 0, .2, 16)):
            box(a, b, .083, w, d, .01, stone)


@piece('Paving, 8 x 8 m')
def paving_small():
    fk.slab(-4, -4, 4, 4, .08, flags, .6, stone, stone)


@piece('Harbour floor for trucks, 16 x 16 m, with ochre lines')
def yard():
    fk.slab(-8, -8, 8, 8, .08, tar, .6, stone, stone)
    with fine():
        for x in (-7.8, 7.8):
            box(x, 0, .086, .16, 16, .012, ochre)


@piece('Pavement, 8 x 3 m, its kerb and light to +Y')
def walk():
    fk.slab(-4, -1.5, 4, 1.2, .13, deck, .6, stone, stone)
    fk.slab(-4, 1.2, 4, 1.5, .14, ivory, .6, stone, ivory)
    with fine():
        for x in (-2, 2):
            box(x, 1.03, .135, .9, .14, .03, warm)


def _walk(r0, r1, kerb):
    ring(r0, r1, -3.75, 3.75, -.5, .13, deck, stone, 3)
    k = (r1, r1+.3) if kerb > 0 else (r0-.3, r0)
    ring(*k, -3.75, 3.75, -.5, .14, ivory, ivory, 3)
    with fine():
        for a in (-2.5, 0, 2.5):
            r = r1-.18 if kerb > 0 else r0+.18
            box(r*math.sin(math.radians(a)), r*math.cos(math.radians(a)), .135, .9, .14, .03, warm, a)
    # Round its own middle: a piece is flat, and 120 m from its origin it would hang 1.5 m over the round ground.
    mid = (r0+r1)/2
    for v in fk.sk.bm.verts:
        v.co.y -= mid
    for q in fk._solids:
        q['center'] = [round(c+d, 4) for c, d in zip(q['center'], fk.G @ Vector((0, -mid, 0)))]


@piece('Pavement inside the loop road, 7.5 degrees, 122.6 m from the middle of the ring')
def walk_in():
    _walk(121., 124.2, 1)


@piece('Pavement outside the loop road, 7.5 degrees, 139.4 m from the middle of the ring')
def walk_out():
    _walk(137.8, 141., -1)


@piece('Terrace wall, 12 m long and 4 m high; the deck behind it is 7 m deep. Its foot is at 0')
def terrace():
    tier(0, -3.4, -1.5, 3.4, 12, 7.8, 12, 7.2, stone)
    fk.slab(-6, -7.4, 6, .35, 4.08, deck, .7, stone, ivory)
    for x in (-5, 0, 5):
        pier(x, .28, -1.5, 3.4, 0, 1.1, .9)
    with fine():
        box(0, .37, 3.72, 12, .06, .3, blue)
    fk.wall((6, .15), (-6, .15), 4.08, .85, ivory, t=.35)
    bed(-5.6, -1.5, -.4, -.3, 4.08, .55, seed=1)
    bed(.4, -1.5, 5.6, -.3, 4.08, .55, seed=6)


@piece('Terrace steps, 12 m long and 4 m high, with a flight 4 m wide')
def terrace_steps():
    for s in sides:
        tier(s*4.2, -3.4, -1.5, 3.4, 3.6, 7.8, 3.6, 7.2, stone)
        fk.slab(min(s*2.4, s*6), -7.4, max(s*2.4, s*6), .35, 4.08, deck, .7, stone, ivory)
        fk.wall((s*4.2+1.8, .15), (s*4.2-1.8, .15), 4.08, .85, ivory, t=.35)
        rail([(s*2.35, .3), (s*2.35, -5.6)], 4.08, ochre)
        pier(s*5, .28, -1.5, 3.4, 0, 1.1, .9)
        block(s*2.75, 1, -1, 1.2, .7, 1.2, ivory)
        box(s*2.75, 1, 1.45, .5, .5, .5, amber)
        box(s*2.75, 1, 1.75, .66, .66, .12, steel)
        bed(min(s*3, s*5.6), -1.5, max(s*3, s*5.6), -.3, 4.08, .55, seed=3+s)
    x, y = stairs(0, .5, 0, 4.08, 180, stone, 4., hand=ochre, step=stone, shut=True)
    fk.slab(-2.4, -7.4, 2.4, y, 4.08, deck, .7, stone, ivory)
    block(0, (y-7.4)/2, -1.5, 3.4, 4.8, 7.4+y, stone)


@piece('Terrace corner, 7 x 7 m; walls to +X and +Y')
def terrace_corner():
    tier(-3.4, -3.4, -1.5, 3.4, 7.8, 7.8, 7.2, 7.2, stone, dx=0)
    fk.slab(-7.4, -7.4, .35, .35, 4.08, deck, .7, stone, ivory)
    fk.wall((.35, .15), (-7.4, .15), 4.08, .85, ivory, t=.35)
    fk.wall((.15, -7.4), (.15, 0), 4.08, .85, ivory, t=.35)
    fk.tree(-3, -3, 4.1, 4.4, bark, 'leaf', 5, n=70)
    lathe(-3, -3, [(1.2, 4.08), (1.2, 4.6), (1, 4.6), (1, 4.5)], stone, 10, False)
    fk.disc_solid(-3, -3, 1.2, 4.08, 4.6, 8)


@piece('Quay, 12 x 8 m, its wall goes 11 m down into the basin at +Y')
def quay():
    tier(0, -.2, -12, -.6, 12, 8.8, 12, 7.8, stone)
    fk.slab(-6, -4, 6, 4, .08, deck, .7, stone, ivory)
    for x in (-5, 0, 5):
        pier(x, 3.9, -12, -.6, 0, 1.4, 1.2)
    with fine():
        for x in (-2.5, 2.5):
            box(x, 4.3, -6.5, .36, .3, 5, wood)
        box(0, 4.03, -.27, 12, .06, .4, blue)
    rail([(-6, 3.8), (6, 3.8)], .08, ochre)


@piece('Quay steps, 12 x 8 m: a flight down to the landing stages 7 m lower')
def quay_steps():
    L = -7.
    tier(0, -2.4, -12, -.6, 12, 4.2, 12, 3.6, stone)
    fk.slab(-6, -4, 6, -.6, .08, deck, .7, stone, ivory)
    block(0, 1.7, -12, L-.05, 12, 4.6, stone)
    fk.slab(-6, -.6, 6, 4, L, deck, .3, stone, ivory)
    fk.pit(-6, -.6, 6, 9)
    # Two flights along the wall, a landing half way.
    x, y = stairs(-4.1, .4, L, L/2, 90, stone, 1.8, hand=ochre, rails='l', step=stone, shut=True)
    fk.slab(x, -.6, 6, 3.4, L/2, deck, .3, stone, ivory)
    block((x+6)/2, 1.4, L, L/2-.3, 6-x, 4, stone)
    rail([(x, 3.3), (5.9, 3.3), (5.9, -.5)], L/2, ochre)
    a, b = stairs(x+.05, 2.3, L/2, .08, 270, steel, 1.6, hand=ochre, step=grate)
    fk.slab(-6, -.6, a, 3.2, .08, grate, .2, steel)
    rail([(a, 3.15), (-5.95, 3.15), (-5.95, -.5)], .08, ochre)
    rail([(a, -.55), (6, -.55)], .08, ochre)
    block(-5.8, 3, L, -.1, .24, .24, steel)
    point('work.1', -2.4, 3.65, L)


@piece('Landing stage, 16 x 6 m on piles, its deck 2 m over the water and 7 m under the quay')
def stage():
    L = -7.
    fk.pit(-9, -4, 9, 4)
    fk.slab(-8, -3, 8, 3, L, deck, .7, stone, ivory)
    for x in (-6.4, 0, 6.4):
        for y in (-2.3, 2.3):
            block(x, y, -13, L-.6, .8, .8, stone)
    with fine():
        for x in (-7, 7):
            for y in (-2.6, 2.6):
                lathe(x, y, [(.2, L), (.17, L+.4), (.28, L+.5), (.28, L+.62)], steel, 8, False)
        for x in (-4, 4):
            for s in sides:
                box(x, s*3.1, L-.7, .5, .3, 1.5, dark)
    bar((0, -2.7, L), (0, -2.7, L+4), .08, steel, 6)
    box(0, -2.7, L+4.1, .42, .42, .5, amber)
    box(0, -2.7, L+4.42, .56, .56, .12, steel)
    solid(0, -2.7, L+2, .2, .2, 4)


@piece('Harbour crane, 17 m, on four legs one drives between')
def crane():
    for a in sides:
        for b in sides:
            block(a*3.2, b*3.2, -1, .6, 1.4, 1.4, grit)
            tier(a*3.2, b*3.2, .6, 6.6, .8, .8, .7, .7, ochre, -a*.8, -b*.8)
    for z, w in ((3.4, 5.8), (6.6, 5.2)):
        for s in sides:
            box(0, s*w/2, z, w, .35, .4, ochre)
            box(s*w/2, 0, z, .35, w, .4, ochre)
    box(0, 0, 6.95, 5.6, 5.6, .4, steel, hard=True)
    lathe(0, 0, [(1.6, 7.1), (1.6, 7.9)], steel, 14, False)
    box(0, -1.2, 9.3, 3.4, 5, 2.8, ochre, bevel=.12, hard=True)
    box(0, -3.4, 9.2, 3.8, 1.6, 2.2, steel, bevel=.1)
    box(1.2, 1.9, 9, 1.5, 1.6, 2, ivory, bevel=.1)
    box(1.2, 2.3, 9.3, 1.56, 1.2, 1, glass)
    foot, tip = Vector((-.5, 1.2, 9.6)), Vector((-.5, 15.5, 17))
    for a in sides:
        for z in (0, 1.3):
            bar(foot+Vector((a*.8, 0, z)), tip+Vector((a*.3, 0, z*.2)), .13, ochre, 5)
    with fine():
        for i in range(9):
            p, q = foot+(tip-foot)*(i/9), foot+(tip-foot)*((i+1)/9)
            for a in sides:
                w0, w1 = .8-.5*i/9, .8-.5*(i+1)/9
                bar(p+Vector((a*w0, 0, 0)), q+Vector((a*w1, 0, 1.3-1.04*(i+1)/9)), .06, ochre, 4)
            bar(p+Vector((-(.8-.5*i/9), 0, 0)), p+Vector((.8-.5*i/9, 0, 0)), .06, ochre, 4)
        apex = Vector((-.5, -1.8, 14.2))
        for a in sides:
            bar((a*1-.5, -.6, 10.6), apex, .12, ochre, 5)
            bar(apex, tip+Vector((a*.2, -.6, .3)), .04, dark, 4)
            bar(apex, (a*1-.5, -3.6, 10.4), .05, dark, 4)
        bar(tip, tip-Vector((0, 0, 9)), .04, dark, 4)
        box(tip.x, tip.y, tip.z-9.4, .5, .3, .9, ochre)
    solid(-.5, 8.3, 13.6, 1.6, 15.6, 1.4, 0, math.degrees(math.atan2(7.4, 14.3)))
    bar((2.9, -2.2, .4), (2.3, -1.9, 6.8), .06, steel, 4)


@piece('Street lamp, 6 m, one amber lantern on an arm')
def lamp():
    block(0, 0, -.6, .5, .6, .6, stone)
    bar((0, 0, .4), (0, 0, 5.8), .1, steel, 6)
    bar((0, 0, 5.6), (0, 1.5, 5.9), .07, steel, 5)
    box(0, 1.5, 5.55, .5, .5, .55, amber)
    box(0, 1.5, 5.87, .7, .7, .12, steel)
    box(0, 1.5, 5.24, .56, .56, .08, steel)
    solid(0, 0, 3, .24, .24, 5.6)


@piece('Paired lantern on a concrete post, 4 m')
def lantern():
    tier(0, 0, -.6, 2.9, 1.3, 1, .8, .7, stone, bevel=.06)
    lamps(0, 0, 2.9, 0, .55, .72)
    box(0, .47, 1.7, .5, .12, 1.4, blue)


@piece('Banner pole, 8 m')
def flagpole():
    block(0, 0, -.6, .7, 1, 1, stone)
    bar((0, 0, .6), (0, 0, 8.4), .1, steel, 6)
    bar((0, 0, 7.8), (1.9, 0, 7.8), .06, steel, 5)
    solid(0, 0, 4, .24, .24, 8)
    with mark('banner'):
        for s in sides:
            face([(x, s*.015, z) for x, z in ((.2, 7.7), (1.8, 7.7), (1.8, 3.6), (1, 2.9), (.2, 3.6))], flag, (0, s, 0))
            arch(1, s*.03, 6.5, .5, 90-90*s)


@piece('Planter with a bench along it, 5 x 1.8 m')
def planter():
    bed(-2.5, -.9, 2.5, .5, 0, .8, seed=4, tall=1.2)
    box(0, .86, .46, 4.4, .56, .12, wood)
    for x in (-1.9, 0, 1.9):
        box(x, .8, .2, .3, .5, .42, stone)
    solid(0, .8, .26, 4.4, .6, .52)
    with fine():
        box(0, 1.1, .36, 4, .05, .06, warm)


@piece('Planter with a tree, 3 m across')
def planter_tree():
    lathe(0, 0, [(1.7, -.3), (1.6, .6), (1.3, .6), (1.3, .5)], stone, 10, False)
    fk.disc_solid(0, 0, 1.65, -.3, .6, 8)
    face([(1.3*math.cos(i*.785), 1.3*math.sin(i*.785), .5) for i in range(8)], soil, (0, 0, 1))
    fk.tree(0, 0, .4, 5.6, bark, 'leaf', 9, n=90, hard=False)
    solid(0, 0, 2, .4, .4, 3)
    for i in range(5):
        bush(math.cos(i*1.26), math.sin(i*1.26), .45, .5, ('heather', 'grass')[i % 2], i)


@piece('Tidal garden pool, 10 x 5 m, with heather round it')
def pool():
    for x, y, w, d in ((0, 2.3, 10, .4), (0, -2.3, 10, .4), (4.8, 0, .4, 4.2), (-4.8, 0, .4, 4.2)):
        block(x, y, -.6, .55, w, d, ivory)
    box(0, 0, .2, 9.2, 4.2, .36, sea, hard=True)
    for i in range(9):
        a = i*.7
        bush(4*math.cos(a), 1.7*math.sin(a), .35, .55, ('heather', 'grass', 'small')[i % 3], i)
    tier(0, 0, .2, 2.2, 1, 1, .5, .5, stone, bevel=.05)


@piece('Railing, 8 m, on a kerb')
def railing():
    block(0, 0, -.6, .3, 8, .4, stone)
    rail([(-4, 0), (4, 0)], .3, ochre, h=.95, hard=False)
    solid(0, 0, .75, 8, .12, 1)


@piece('Low wall with a cap, 4 m')
def lowwall():
    tier(0, 0, -.6, 1., 4, .7, 4, .45, stone)
    box(0, 0, 1.06, 4, .6, .14, ivory)


@piece('Way sign: two arrow boards on a post')
def sign():
    bar((0, 0, -.4), (0, 0, 3.4), .07, steel, 6)
    solid(0, 0, 1.6, .16, .16, 3.4)
    for i, (text, s) in enumerate((('HARBOUR', 1), ('TERRACES', -1), ('CLINIC', 1))):
        z = 3.1-.5*i
        pts = [(-1.1, -.2), (.8, -.2), (1.1, 0), (.8, .2), (-1.1, .2)]
        for k in sides:
            face([(s*x+s*.35, k*.09, z+y) for x, y in pts], (blue, blue, ivory)[i], (0, k, 0))
            letters(text, s*.3, k*.09, z, .3, 90-90*k, white if i < 2 else blue)
        box(s*.35, 0, z, 1.6, .16, .36, steel)


@piece('Container, 6 x 2.5 x 2.6 m, cobalt')
def container():
    _container(blue)


@piece('Container, ivory')
def container_pale():
    _container(ivory)


def _container(c):
    box(0, 0, 1.38, 5.9, 2.4, 2.4, c, bevel=.04)
    with fine():
        for x in (-2.95, 2.95):
            for y in (-1.18, 1.18):
                box(x, y, 1.35, .16, .16, 2.6, steel)
        for z in (.12, 2.6):
            for y in (-1.18, 1.18):
                box(0, y, z, 6, .16, .16, steel)
        for i in range(8):
            for s in sides:
                box(-2.5+i*.71, s*1.21, 1.36, .28, .06, 2.2, c)
        for y in (-.5, .5):
            bar((3.0, y, .2), (3.0, y, 2.5), .03, steel, 4)
    solid(0, 0, 1.33, 6, 2.5, 2.66)


@piece('Hand cart with cases')
def cart():
    box(0, 0, .42, 1.1, 1.9, .1, steel)
    for a in sides:
        for b in sides:
            fk.sk.tube([(a*.5, b*.65, .2), (a*.62, b*.65, .2)], .2, dark, 10)
    case(0, .35, .47, 1, 1, .7, ivory, hard=False)
    case(0, -.55, .47, .9, .7, .5, blue, hard=False)
    bar((-.4, -.95, .45), (-.4, -1.3, 1.1), .03, ochre, 4)
    bar((.4, -.95, .45), (.4, -1.3, 1.1), .03, ochre, 4)
    bar((-.4, -1.3, 1.1), (.4, -1.3, 1.1), .03, ochre, 4)
    solid(0, 0, .6, 1.1, 1.9, 1.15)


@piece('Hauler at rest: an ivory cab, eight wheels, cases on its bed')
def truck():
    _truck()
    for i, (y, c) in enumerate(((.6, ivory), (-1.2, blue), (-3, ivory))):
        case(0, y, 1.46, 2.3, 1.6, 1.15, c, hard=False)


def _truck():
    box(0, -.3, 1.05, 2.1, 7.4, .35, steel)
    box(0, 2.95, 2.15, 2.5, 1.9, 2.1, ivory, bevel=.16)
    box(0, 3.0, 2.62, 2.54, 1.3, .7, glass, bevel=.05)
    box(0, 3.86, 2.6, 2.1, .14, .8, glass, tilt=0)
    box(0, 3.95, 1.25, 2.5, .35, .6, steel, bevel=.05)
    box(0, 2.6, 3.3, 2.2, .9, .2, steel)
    with fine():
        for x in (-.8, .8):
            box(x, 4.1, 1.7, .4, .1, .25, warm)
            box(x*.8, 2.6, 3.45, .5, .3, .16, amber)
        box(0, 3.92, 1.95, 1.7, .08, .3, dark)
    for y in (3, .4, -1.3, -3):
        for s in sides:
            fk.sk.tube([(s*.85, y, .62), (s*1.38, y, .62)], .62, dark, 14)
            with fine():
                fk.sk.tube([(s*1.38, y, .62), (s*1.42, y, .62)], .3, steel, 10)
    box(0, -1.2, 1.35, 2.5, 5.8, .22, steel)
    solid(0, -.1, 1.5, 2.6, 8, 2.4)


@piece('Checkpoint: a guard house and a bar across half the road')
def checkpoint():
    hall(0, 0, 3.4, 3.4, 0, 3, stone, lining, n=[window(0, 2, 1.2, 1.1)], s=[door(0)], e=[window(0, 2, 1.2, 1.1)], w_=[window(0, 2, 1.2, 1.1)], t=.3)
    fk.footing(-1.7, -1.7, 1.7, 1.7, grit, indoor, deep=.8)
    slab(-2.2, -2.2, 2.2, 2.2, 3.35, deck, .35, lining, ivory)
    box(0, 2.22, 3.15, 4.4, .1, .35, blue)
    block(3, 1.2, -.5, 1.2, .5, .6, ochre)
    box(6, 1.2, 1.05, 6.2, .14, .16, white)
    solid(6, 1.2, 1.05, 6.2, .14, .16)
    with fine():
        for i in range(4):
            box(4+i*1.5, 1.2, 1.05, .6, .15, .17, blue)
    light(0, 0, 3)
    point('post.1', 0, .6, .08)


@piece('Bollards, four with chains, 6 m')
def bollards():
    for i in range(4):
        x = -3+i*2
        tier(x, 0, -.4, .9, .5, .5, .34, .34, stone, bevel=.04)
        with fine():
            box(x, 0, .96, .24, .24, .1, amber)
            if i < 3:
                for q, z in ((.5, .62), (1, .5), (1.5, .62)):
                    bar((x+q-.5, 0, z+.12 if q != 1 else .62), (x+q, 0, z), .025, dark, 4)


@piece('Service hall of the landing: five open counters under one roof, 34 m')
def services():
    H = 5.
    fk.footing(-17, -4.4, 17, 4.4, grit, deck, lip=.2)
    fk.wall((-17, -4.2), (17, -4.2), 0, H, stone, lining, openings=[door(-10), door(10)], t=.4)
    for s in sides:
        fk.wall((s*16.8, s*-4), (s*16.8, s*2.6), 0, H, stone, lining, t=.4)
    slab(-17.6, -4.8, 17.6, 5, H+.3, deck, .4, lining, stone)
    cope(-17.6, -4.8, 17.6, 5, H+.3, h=.9)
    box(0, 5.1, H+.1, 35.4, .3, .8, blue)
    for i in range(6):
        x = -16.6+i*6.64
        tier(x, 4.2, -.6, H, 1, 1.1, .8, .8, stone, bevel=.06)
        if 0 < i < 5:
            fk.wall((x, -4), (x, -.8), .08, H-.2, lining, t=.25)
    for i, (name, c) in enumerate((('DISPATCH', blue), ('FORGE', orange), ('WORKBENCH', ochre), ('BANK', ivory), ('SUPPLY', blue))):
        x = -13.28+i*6.64
        clerk = i in (0, 4)                 # forge, workbench and bank are things of their own: they stand free in their bays
        if clerk:
            box(x, 1.7, .55, 4, .9, .94, stone, bevel=.05, hard=True)
            box(x, 1.7, 1.06, 4.2, 1.1, .1, lining)
        rack(x-1.4, -3.4, .08, 0, 2.6, seed=i)
        case(x+1.5, -3.4, .08, 1.4, .9, 1.7+.2*(i % 2), c)
        letters(name, x, 5.27, H+.1, .62, 0, white)
        light(x, 1.4, H-.12)
        if clerk:
            with fine():
                for k, at in enumerate((-1.75, 1.15)):      # at the ends: one sees who stands behind it
                    box(x+at, 1.75, 1.3-.06*k, .5, .4, .36-.12*k, (blue, ivory, ochre)[(k+i) % 3], bevel=.03)
                box(x+1.75, 1.6, 1.35, .5, .06, .36, screen)
        else:
            box(x, .7, .09, 3.6, 2.4, .02, dark)
            with fine():
                for s in (-1.75, 1.75):
                    box(x+s, .7, .105, .1, 2.4, .012, ochre)
    for x in (-10, 0, 10):
        vent(x, -1, H+.3, 2.6, 1.8)


@piece('Landing pad, 26 m across, with its circle and lights')
def pad():
    lathe(0, 0, [(13.4, -.5), (13.4, .02), (13, .1), (0, .1)], tar, 36, False)
    fk.disc_solid(0, 0, 13.2, -.5, .1, 16)
    with fine():
        for r, w, c in ((12, .3, ochre), (6.4, .3, ochre)):
            for i in range(36):
                a, b = math.tau*i/36, math.tau*(i+1)/36
                face([(r*math.cos(a), r*math.sin(a), .112), (r*math.cos(b), r*math.sin(b), .112), ((r+w)*math.cos(b), (r+w)*math.sin(b), .112), ((r+w)*math.cos(a), (r+w)*math.sin(a), .112)], c, (0, 0, 1))
        for i in range(12):
            a = math.tau*i/12
            box(12.75*math.cos(a), 12.75*math.sin(a), .13, .4, .4, .08, amber, 0)
    for x, y, w, d in ((0, 1.6, 5, .7), (-1.7, -1, .7, 3.4), (1.7, -1, .7, 3.4)):
        box(x, y, .112, w, d, .012, white)


@piece('Shelter of the shuttle stop, 8 m')
def stop():
    fk.footing(-4, -1.6, 4, 1.6, grit, deck, deep=.8)
    fk.wall((-4, -1.4), (4, -1.4), 0, 3, stone, lining, openings=[window(0, 5, 1.1, 1.3, pane=clear, bars=3)], t=.3)
    for s in sides:
        glazing((s*3.9, -1.2*s), (s*3.9, .9*s), .1, 2.8) if s > 0 else glazing((-3.9, .9), (-3.9, -1.2), .1, 2.8)
        tier(s*3.7, 1.2, -.5, 3, .5, .6, .4, .4, stone)
    slab(-4.6, -2, 4.6, 2.2, 3.35, deck, .35, lining, ivory)
    box(0, 2.25, 3.15, 9.2, .12, .4, blue)
    letters('HAVEN LOCK', 0, 2.32, 3.15, .34, 0, white)
    bench(-1.8, -.8, .08)
    bench(1.8, -.8, .08)
    light(0, .4, 3)


@piece('Memorial: a mooring block with the arch in bronze, a round step about it')
def memorial():
    lathe(0, 0, [(6, -.4), (6, .22), (5, .22), (5, .4), (4, .4), (4, .58), (0, .58)], stone, 28, False)
    fk.disc_solid(0, 0, 6, -.4, .22, 14)
    fk.disc_solid(0, 0, 5, .2, .4, 14)
    fk.disc_solid(0, 0, 4, .4, .54, 14)
    tier(0, 0, .5, 2.4, 3, 3, 2.4, 2.4, stone, bevel=.1)
    for s in sides:
        box(s*1, 0, 4.4, .7, .9, 4, rust, bevel=.08, hard=True)
        fk.shape([(s*.65, y, z) for y in (-.45, .45) for z in (5.2, 6.4)]+[(s*.15, y, z) for y in (-.45, .45) for z in (6.0, 6.4)],
                 [(0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5), (0, 1, 3, 2), (4, 5, 7, 6)], rust)
    box(0, 0, 6.9, 3.4, 1.2, .9, rust, bevel=.1, hard=True)
    lamps(0, 0, 7.35, 0, .55, .7)
    for i in range(4):
        x, y = off(0, 0, 45+90*i, 0, 4.9)
        bench(x, y, .22, 45+90*i, 2.2)


@piece('Rescue cutter, 32 m: a cobalt hull with ivory works. Its waterline is at 0')
def cutter():
    sec = [(-16, 3.4, 2.6, -1.4, 2.4), (-10, 4, 3.2, -2, 2.4), (0, 4.1, 3.2, -2.2, 2.5), (7, 3.7, 2.4, -2, 3.1), (12, 2.3, 1, -1.4, 3.8), (16.5, .15, .08, .6, 4.5)]
    for (y0, a0, c0, k0, d0), (y1, a1, c1, k1, d1) in zip(sec, sec[1:]):
        for k in sides:
            n = (k, .15, 0)
            face([(k*a0, y0, d0), (k*a1, y1, d1), (k*a1*.98, y1, d1-.7), (k*a0*.98, y0, d0-.7)], ivory, n)
            face([(k*a0*.98, y0, d0-.7), (k*a1*.98, y1, d1-.7), (k*c1, y1, k1+.8), (k*c0, y0, k0+.8)], blue, n)
            face([(k*c0, y0, k0+.8), (k*c1, y1, k1+.8), (0, y1, k1), (0, y0, k0)], dark, (k*.3, 0, -1))
            with fine():
                bar((k*a0*.97, y0, d0+1), (k*a1*.97, y1, d1+1), .05, white, 4)
                bar((k*a0*.97, y0, d0+.5), (k*a1*.97, y1, d1+.5), .04, white, 4)
                for i in range(3):
                    q = i/3
                    p = Vector((k*a0, y0, d0)).lerp(Vector((k*a1, y1, d1)), q)*1
                    bar((p.x*.97, p.y, p.z), (p.x*.97, p.y, p.z+1), .04, white, 4)
        face([(-a0, y0, d0-.05), (a0, y0, d0-.05), (a1, y1, d1-.05), (-a1, y1, d1-.05)], grate, (0, 0, 1))
        m = (y0+y1)/2
        solid(0, m, ((k0+k1)/2+(d0+d1)/2)/2, max(.6, (a0+a1)*.95), y1-y0, (d0+d1)/2-(k0+k1)/2, 0, math.degrees(math.atan2(d1-d0, y1-y0)))
    y, a, c, k, d = sec[0]
    face([(-a, y, d), (a, y, d), (c, y, k+.8), (0, y, k), (-c, y, k+.8)], blue, (0, -1, 0))
    box(0, .6, 3.9, 6, 11, 2.8, ivory, bevel=.2, hard=True)
    box(0, 1.4, 6.5, 5, 7, 2.4, ivory, bevel=.2, hard=True)
    box(0, 2.6, 8.9, 4.4, 4, 2.4, ivory, bevel=.2, hard=True)
    box(0, 2.9, 9.2, 4.6, 3.8, 1, glass, bevel=.08)
    box(0, 2.4, 10.25, 5, 4.6, .3, orange)
    box(0, 1.4, 7.75, 5.6, 7.6, .16, white)
    box(0, .6, 5.35, 6.6, 11.6, .16, white)
    for s in sides:
        panes((s*3.02, -4), (s*3.02, 5.6), 4.1, .7, 90*s, 6, 1, s)
        panes((s*2.52, -1.6), (s*2.52, 4.4), 6.7, .8, 90*s, 4, 1.1, s)
        for y in (-2.6,):
            box(s*3.3, y, 6.1, 1, 3.4, .9, orange, bevel=.2)
    box(0, -1.2, 8.8, 1.8, 1.8, 2.6, blue, bevel=.12)
    with fine():
        for a in sides:
            bar((a*.7, .8, 10.4), (0, .8, 14.6), .07, steel, 5)
        bar((0, .8, 10.4), (0, .8, 16.4), .08, steel, 5)
        for z, w in ((12.2, 2.4), (13.6, 1.6)):
            bar((-w/2, .8, z), (w/2, .8, z), .05, white, 4)
        box(0, .8, 14.8, 2, .3, .3, white)
        box(0, .8, 16.5, .3, .3, .35, amber)
        for i in range(24):
            q, r = math.tau*i/24, math.tau*(i+1)/24
            face([(3*math.cos(q), -10.6+3*math.sin(q), 2.42), (3*math.cos(r), -10.6+3*math.sin(r), 2.42), (2.7*math.cos(r), -10.6+2.7*math.sin(r), 2.42), (2.7*math.cos(q), -10.6+2.7*math.sin(q), 2.42)], ochre, (0, 0, 1))
        box(0, 10, 3.9, 1.6, 1.6, .9, steel, bevel=.1)
        bar((0, 10, 4.4), (0, 12.4, 5), .12, steel, 6)


@piece('Mooring buoy with a lamp')
def buoy():
    lathe(0, 0, [(0, -1), (.9, -.6), (1, .2), (.7, .5), (0, .5)], orange, 12)
    for i in range(3):
        a = i*2.094
        bar((.6*math.cos(a), .6*math.sin(a), .4), (0, 0, 2.2), .05, steel, 4)
    box(0, 0, 2.3, .3, .3, .4, amber)
    solid(0, 0, 0, 1.6, 1.6, 1.2)


@piece('Quay rocks, a group 9 m across')
def rocks():
    import random
    rng = random.Random(4)
    for x, y, r, h in ((0, 0, 2.6, 3.2), (3.1, .8, 1.7, 1.9), (-2.9, -.7, 2, 2.3), (.6, 2.6, 1.3, 1.2), (-1.4, 2.4, 1, .8), (2, -2.2, 1.4, 1.3)):
        n = 9
        rows = []
        for z, q in ((-1.4, 1.05), (.1*h, 1), (.5*h, .82), (.85*h, .5)):
            rows.append([(x+r*q*rng.uniform(.78, 1.15)*math.cos(math.tau*i/n), y+r*q*rng.uniform(.78, 1.15)*math.sin(math.tau*i/n), z+rng.uniform(-.12, .12)*h) for i in range(n)])
        top = (x+rng.uniform(-.3, .3), y, h)
        for a, b in zip(rows, rows[1:]):
            for i in range(n):
                j = (i+1) % n
                o = Vector((math.cos(math.tau*(i+.5)/n), math.sin(math.tau*(i+.5)/n), .3))
                face([a[i], a[j], b[j]], rock, o)
                face([a[i], b[j], b[i]], rock, o)
        for i in range(n):
            face([rows[-1][i], rows[-1][(i+1) % n], top], rock, (0, 0, 1))
        solid(x, y, h*.36-.6, r*1.5, r*1.5, h*.72+1.2)
    for i in range(4):
        bush(-3.6+i*2.3, -2.6+.4*(i % 2), -.05, .5, ('heather', 'grass')[i % 2], i)


# ==== green ==============================================================================================

@piece('Street tree, 7 m')
def tree():
    fk.tree(0, 0, 0, 7, bark, 'leaf', 1, n=130)


@piece('Young tree, 4.5 m')
def sapling():
    fk.tree(0, 0, 0, 4.6, bark, 'small', 3, wide=.3, n=80, tall=.7)


def _grove(trees, seed):
    for i, (x, y, h, kind) in enumerate(trees):
        fk.tree(x, y, 0, h, bark, kind, seed+i, wide=.42, n=95, tall=.66)
    for i in range(26):
        a, r = i*2.4+seed, 5.4*math.sqrt((i+.5)/26)
        x, y = r*math.cos(a), r*math.sin(a)
        bush(x, y, -.15, .75+.35*math.sin(i*5+seed)**2, ('leaf', 'small', 'heather', 'grass', 'leaf', 'small', 'grass')[(i+seed) % 7], i)


@piece('Grove, 11 m across: three trees over shrubs and gold grass')
def grove():
    _grove(((-2.4, -1.2, 7.4, 'leaf'), (2.6, -.6, 6.2, 'leaf'), (.3, 2.7, 5.2, 'small')), 1)


@piece('Grove of low trees, 11 m across, with heather')
def grove_low():
    _grove(((-2.6, 1.6, 5., 'small'), (1.8, -2, 5.8, 'leaf')), 4)


@piece('Shrubs and gold grass, a patch 6 m across')
def shrubs():
    for i in range(24):
        a, r = i*2.4, 2.9*math.sqrt((i+.5)/24)
        bush(r*math.cos(a), r*math.sin(a), -.12, .6+.35*math.sin(i*5)**2, ('leaf', 'grass', 'small', 'leaf', 'heather', 'small', 'grass')[i % 7], i)
    solid(0, 0, -.6, 1, 1, 1)


@piece('Heather, gold grass and low shrubs, a patch 4 m across')
def heath():
    for i in range(22):
        a, r = i*2.4, 2*math.sqrt((i+.5)/22)
        bush(r*math.cos(a), r*math.sin(a), -.08, .42+.2*math.sin(i*5)**2, ('heather', 'grass', 'heather', 'small', 'grass')[i % 5], i)
    solid(0, 0, -.6, 1, 1, 1)


if __name__ == '__main__':
    want = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    for name in want or PIECES:
        make, text = PIECES[name]
        make()
        fk.export(name, text)
    fk.done()
