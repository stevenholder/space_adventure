"""Where the Compact's yards and streets end (art/tools/sites/edges.mjs): kerbs of long pale stones laid to a line,
a drain behind them, shore shingle, and heath along the outer rims. All of it is flat enough to drive over and lies
lower than a slab, so that a slab may cover its back. struct.compact.<piece>, and <piece>_snow where snow lies.

Blender 4.5 -b --python art/tools/bpy/frontier_compact_edges.py -- [piece ...]      (all, or those named)
"""
import math
import random
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from frontier_compact import box, face, fine, fk, grate, grit, paint, rock, sides, solid, stone
from frontier_curve import card

fk.SOURCE = 'frontier_compact_edges.py'
PIECES = {}
ground = {'': paint('Shore shingle', 'b3a68c', .95, tex='gravel'),
          '_snow': paint('Trodden snow', 'dfe6ea', .9, tex='tarmac', span=3)}
shingle = ground['']
pale = paint('Kerb granite', 'cfc7b6', .85, tex='concrete', span=5)
heath = paint('Heath sprigs', 'e6cf84', .85, tex='sprigs', span=1, card=True)
violet = paint('Heather sprigs', 'c39be0', .85, tex='sprigs', span=1, card=True)
pebbles = (stone, grit, pale, rock)


def piece(text):
    def put(f):
        PIECES[f.__name__] = (f, text)
        return f
    return put


def bed(x0, x1, y0, y1, seed, z=.02, flare=0., stones=16):
    """Shingle from y0 out to an edge at y1 that runs like a tide line; flare: how much wider it is there."""
    rng = random.Random(seed)
    n = max(4, round((x1-x0)/.9))
    s, a = (1 if y1 > y0 else -1), rng.uniform(0, 6)
    at = lambda i, k: x0-flare*k+(x1-x0+2*flare*k)*i/n
    out = [y1+s*(.22*math.sin(1.1*at(i, 0)+a)+rng.uniform(-.16, .1)-.1) if 0 < i < n else y1-s*.2 for i in range(n+1)]
    for i in range(n):
        p, q = (at(i, 0), y0, z), (at(i+1, 0), y0, z)
        r, t = (at(i+1, 1), out[i+1], z), (at(i, 1), out[i], z)
        face([p, q, r, t], shingle, (0, 0, 1))
        face([t, r, (r[0], r[1]+s*.4, -.06), (t[0], t[1]+s*.4, -.06)], shingle, (0, s, 1))
    strew(x0+.3, x1-.3, *sorted((y0+(y1-y0)*.3, y1)), z, seed, stones)


def strew(x0, x1, y0, y1, z, seed, n, size=(.07, .2)):
    rng = random.Random(seed+1)
    for _ in range(n):
        a = rng.uniform(*size)
        with fine():
            box(rng.uniform(x0, x1), rng.uniform(y0, y1), z+a*.12, a*rng.uniform(1, 1.7), a, a*.5, rng.choice(pebbles), rng.uniform(0, 180), bevel=.02)


def line(x0, x1, y, drain=True, up=.03):
    """Long stones to a line, a grated drain behind them."""
    n = max(1, round((x1-x0)/2))
    w = (x1-x0)/n
    for i in range(n):
        box(x0+w*(i+.5), y, up-.1, w-.03, .32, .2, pale)
    if drain:
        with fine():
            face([(x0, y+.17, .03), (x1, y+.17, .03), (x1, y+.45, .03), (x0, y+.45, .03)], grate, (0, 0, 1))
            for i in range(n+1):
                box(x0+w*i+(.06 if i == 0 else -.06 if i == n else 0), y+.31, .032, .12, .3, .012, pale)


def tuft(x, y, h, c, cell, seed):
    rng = random.Random(seed)
    for i in range(2):
        a = math.pi*(i+rng.uniform(-.2, .2))/2
        card((x, y, -.03), (.2*h*math.cos(a+1.57), .2*h*math.sin(a+1.57), h), (h*math.cos(a), h*math.sin(a), 0), cell, c, .1)


def shoulder_(w, d, seed, stones):
    bed(-w/2, w/2, .1, d, seed, flare=min(.5, d*.08), stones=stones)
    line(-w/2, w/2, .16)
    solid(0, d/2, -.13, w, d, .3)


@piece('Shoulder of a road, twelve by seven and a half metres: a flush kerb, a drain, shingle behind it')
def shoulder():
    shoulder_(12, 7.5, 501, 30)


@piece('Shoulder of a road, twenty-four by seven and a half metres')
def shoulderlong():
    shoulder_(24, 7.5, 500, 58)


@piece('Shoulder of a road, six by seven and a half metres, for its bends')
def shoulderhalf():
    shoulder_(6, 7.5, 502, 15)


@piece('Shoulder of a road, narrow: six by two and a half metres')
def shoulderslim():
    shoulder_(6, 2.5, 503, 7)


def lane_(w, seed):
    for q in sides:
        bed(-w/2, w/2, 0, q*3.5, seed+q, stones=round(w))
        line(-w/2, w/2, q*1.5, drain=False)
    solid(0, 0, -.13, w, 7, .3)


@piece('Shingle lane through a yard, twelve by seven metres, a kerb along each side')
def lane():
    lane_(12, 512)


@piece('Shingle lane through a yard, twenty-four by seven metres')
def lanelong():
    lane_(24, 515)


@piece('Shingle lane through a yard, six by seven metres')
def lanehalf():
    lane_(6, 518)


def patch_(r, seed):
    rng = random.Random(seed)
    n = 16
    q = [1+.07*math.sin(3*math.tau*i/n+seed)+rng.uniform(-.05, .05) for i in range(n)]
    ring = lambda k, z: [(r*k*q[i]*math.cos(math.tau*i/n), r*k*q[i]*math.sin(math.tau*i/n), z) for i in range(n)]
    a, b = ring(1, .014), ring(1.12, -.06)
    for i in range(n):
        j = (i+1) % n
        face([(0, 0, .016), a[i], a[j]], shingle, (0, 0, 1))
        face([a[i], a[j], b[j], b[i]], shingle, (0, 0, 1))
    strew(-r*.6, r*.6, -r*.6, r*.6, 0, seed, round(r*5))
    solid(0, 0, -.14, r*1.6, r*1.6, .3)


@piece('Shingle in a corner between roads, five metres across')
def patch():
    patch_(2.6, 530)


@piece('Shingle in a corner between roads, three metres across')
def patchsmall():
    patch_(1.5, 531)


def rim_(w, seed):
    """The outer edge of a yard: a kerb a hand high, shingle and heath against it."""
    rng = random.Random(seed)
    bed(-w/2, w/2, .1, 2.2, seed, z=.03, stones=round(w*1.4))
    line(-w/2, w/2, .02, drain=False, up=.12)
    for i in range(round(w/2)):
        x, y = rng.uniform(-w/2+.4, w/2-.4), rng.uniform(.6, 2.1)
        tuft(x, y, rng.uniform(.3, .6), (heath, violet, heath)[i % 3], ('reed', 'bough')[i % 3 == 1], seed+i)
    for i in range(round(w/6)):
        x = -w/2+w*(i+rng.uniform(.2, .8))/round(w/6)
        a = rng.uniform(.35, .6)
        box(x, 1.4, a*.12, a*1.5, a, a*.6, rock, rng.uniform(0, 180), rng.uniform(-8, 8), bevel=.08)
    solid(0, .9, -.13, w, 2.2, .3)


@piece('Rim of a yard, twenty-four metres: a kerb, shingle and heath')
def rimlong():
    rim_(24, 540)


@piece('Rim of a yard, twelve metres')
def rim():
    rim_(12, 541)


@piece('Rim of a yard, six metres')
def rimhalf():
    rim_(6, 542)


if __name__ == '__main__':
    want = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    for name in want or [k+s for k in PIECES for s in ground]:
        plain = name.removesuffix('_snow')
        make, text = PIECES[plain]
        shingle = ground[name[len(plain):]]
        make()
        fk.export(name, text+(', in snow' if name != plain else ''))
    fk.done()
