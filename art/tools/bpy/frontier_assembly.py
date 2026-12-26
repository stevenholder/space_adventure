"""The Canopy Assembly's building kit for the frontier: struct.assembly.<piece> (docs/FRONTIER.md).
Blender 4.5 -b --python art/tools/bpy/frontier_assembly.py [-- piece ...]

White shells in bands, jade ribs, ochre railings, glass, running water and planting.
+Y is the front, turn is clockwise from above (frontier_kit). The buildings are in assembly_works.py
and assembly_town.py, what stands between them in assembly_small.py.
"""
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import city_kit as city
import frontier_kit as fk
import station_kit as sk
from frontier_curve import (Opening, face, loft, card, arc, round_rect, rect, round_, crescent, clip, along, bezier, turned,
                            grow, inside, at, heading, nearest, length, skirt, cap, lay, floor, wall, ribbon, vault)
from frontier_kit import box, block, bar, pipe, lathe, solid, point, stairs, rail, fine, mark, letters, sides, FLOOR, SLOPE
from mathutils import Matrix, Vector

fk.kit('assembly')
shell = fk.paint('Rain shell', 'e2dccf', tex='shell')
shade = fk.paint('Shell underside', 'b4afa2', tex='shell')
stone = fk.paint('Rain concrete', 'a9a69b', tex='concrete')
pave = fk.paint('Pale paving', 'b3aea1', tex='slabs')
slate = fk.paint('Lab floor', 'a3a8a2', tex='slabs')
jade = fk.paint('Assembly jade', '1f6b55', .8, tex='shell')
frame = fk.paint('Graphite frame', '3a4448', tex='steel')
metal = fk.paint('Brushed steel', 'a9b2b4', tex='steel')
ochre = fk.paint('Rail ochre', 'dc8f1f', .5, .15)
deck = fk.paint('Walkway plate', '7a807f', tex='tread')
wood = fk.paint('Oiled decking', 'bb8a5b', tex='timber')
plaster = fk.paint('Lab wall', 'd9d3c6', tex='plaster')
ceil = fk.paint('Lab ceiling', 'ebe6da', tex='concrete')
soil = fk.paint('Compost', '45362a', .96)
moss = fk.paint('Roof moss', '62803c', tex='leaves')
leaf = [fk.paint('Leaf %d' % i, c, tex='leaves', span=3) for i, c in enumerate(['33502c', '42602f', '54702f', '2f4a30'])]
sprig = fk.paint('Sprigs', 'd8dccf', .85, tex='sprigs', span=1, card=True)
needle = fk.paint('Fir sprigs', 'a9b8a0', .9, tex='sprigs', span=1, card=True)
bloom = fk.paint('Lupin', '8468c4', .8)
fire = fk.paint('Fire orchid', 'e0693f', .8)
canvas = fk.paint('Market canvas', 'eddcb8', tex='cloth')
warm = fk.paint('Honey light', 'ffc270', .4, light=2.4)
strip = fk.paint('Ceiling light', 'ffe9c8', .4, light=5)
cool = fk.paint('Grow light', 'dccbff', .4, light=1.8)
screen = fk.paint('Status light', '7fe8d2', .3, light=1.5)
glass = fk.paint('Clear glazing', 'a6d6cb', .08, alpha=.2)
water = fk.paint('Channel water', '2d6a68', .06, alpha=.86)
stream = fk.paint('Running water', '2d6a68', .06, alpha=.86)   # along a piece's front: it moves (KitMoves.cs)
glow = fk.paint('Lit rooms', 'b98f5e', .2, light=.75)
fk.FRAME.update(color=frame, glow=warm)

rng = random.Random(5)
PIECES = {}


def piece(text, top=14000):
    """Registers a function as the piece of its name; top is its budget in triangles."""
    def add(f):
        PIECES[f.__name__.strip('_')] = (f, text, top)
        return f
    return add


def way(turn):
    """Which way a turn looks: x, y."""
    return math.sin(math.radians(turn)), math.cos(math.radians(turn))


def polar(x, y, r, a):
    """A place at radius r and angle a (counter-clockwise from +X), and the turn that looks outwards there."""
    t = math.radians(a)
    return x+r*math.cos(t), y+r*math.sin(t), 90-a


# ---- what the buildings share ------------------------------------------------------------------

def lip(poly, z, up=.72, out=.62, part=None, c=shell):
    """The white band at a floor's edge: it stands out and ends in a low parapet."""
    k = out/.62
    skirt(poly, [(0, z-.42), (.42*k, z-.42), (.62*k, z-.2), (.62*k, z+up-.18), (.5*k, z+up), (-.02, z+up), (-.02, z)],
          [shade, c, c, c, c, c], part, start=z-1)


def parapet(poly, z, h=1.1, t=.35, gaps=()):
    """What one stands behind on a roof: the inner face of the lip and its solids. gaps: Openings of full height."""
    wall(grow(poly, .12), z, z+h, t, shell, shell, [Opening(g.x, g.y, g.w, z, z+h) for g in gaps])


def rib(poly, s, wide, z0, z1, out=.72, c=jade):
    """A jade panel that climbs over the bands."""
    skirt(poly, [(out-.02, z0), (out, z1-.3), (out-.3, z1), (-.2, z1)], c, (s-wide/2, s+wide/2))
    n = heading(poly, s)
    for k in sides:
        p = Vector(at(poly, s+k*wide/2))
        v = Vector(n)
        i, o = p-v*.2, p+v*out
        face([(*i, z0), (*o, z0), (*o, z1-.3), (*(o-v*.3), z1), (*i, z1)], c, (-n[1]*k, n[0]*k, 0),
             uv=[(-.2, z0), (out, z0), (out, z1-.3), (out-.3, z1), (-.2, z1)])


def base(poly, z=0., deep=1.6, high=.42, out=.16, part=None):
    skirt(poly, [(out, z-deep), (out, z+high-.1), (0, z+high)], stone, part, start=-deep)


def plant(x, y, z, r, kind='fern', n=3, tall=None, c=None):
    """Crossed sprigs: fern, lupin, reed, salad, bough. r: half their width."""
    t = rng.uniform(0, 180)
    tall = tall or r*(1.9 if kind in ('fern', 'lupin', 'reed') else 1.5)*rng.uniform(.85, 1.15)
    for i in range(n):
        a = math.radians(t+180*i/n)
        d = Vector((math.cos(a), math.sin(a), 0))
        out = Vector((-d.y, d.x, 0))
        lean = out*rng.uniform(-.25, .25)*tall
        card((x, y, z), Vector((0, 0, tall))+lean, d*2*r, kind, c or sprig, lit=(out.x*.3, out.y*.3, 1))


def tuft(x, y, z, r, c=None, flat=1.):
    """A shrub: boughs that cross, and one that lies over them."""
    up = r*rng.uniform(1.2, 1.7)*flat
    plant(x, y, z-.1*r, r*1.1, 'bough', 3, up, c)
    a = rng.uniform(0, math.tau)
    d = Vector((math.cos(a), math.sin(a), .12))
    e = Vector((-d.y, d.x, .1))
    card(Vector((x, y, z+up*.62))-d*r, d*2*r, e*2*r, 'bough', c or sprig, lit=(0, 0, 1))


def hedge(path, z, r, every=None, flat=1.):
    p = [Vector(q) for q in path]
    for a, b in zip(p, p[1:]):
        n = max(1, round((b-a).length/(every or r*1.5)))
        for i in range(n):
            q = a.lerp(b, (i+rng.uniform(.3, .7))/n)
            tuft(q.x+rng.uniform(-.15, .15)*r, q.y+rng.uniform(-.15, .15)*r, z, r*rng.uniform(.7, 1.12), flat=flat)


def lamps(poly, z, inset, every, size=(1.8, .22)):
    """Strips of light under a ceiling, along an outline."""
    line = grow(poly, -inset)
    n = max(1, round(length(line)/every))
    with fine():
        for i in range(n):
            s = length(line)*(i+.5)/n
            x, y = at(line, s)
            hx, hy = heading(line, s)
            t, w = Vector((-hy, hx))*size[0]/2, Vector((hx, hy))*size[1]/2
            p = Vector((x, y))
            face([(*(p-t-w), z), (*(p+t-w), z), (*(p+t+w), z), (*(p-t+w), z)], strip, (0, 0, -1))


def storey(poly, z, h=4., gaps=(), sill=1.1, head=3.1, windows='glass', inner=plaster, outer=shell, thick=.35):
    """The outer walls of one floor, with a ribbon of windows between the gaps given."""
    more = ribbon(poly, z+sill, z+head, gaps, windows) if windows else []
    wall(poly, z, z+h, thick, outer, inner, list(gaps)+more, glass, frame)
    with fine():
        for g in gaps:
            if g.kind == 'gap' and g.z1-g.z0 < 3:
                s = nearest(poly, g.x, g.y)
                x, y = at(poly, s)
                n = heading(poly, s)
                turn = math.degrees(math.atan2(*n))
                box(x+n[0]*.55, y+n[1]*.55, g.z1+.22, g.w+.8, 1.3, .22, jade, turn, bevel=.05)
                box(x+n[0]*.5, y+n[1]*.5, g.z1+.1, g.w*.7, .16, .05, warm, turn)


def flight(x, y, z0, z1, turn, hand=ochre, c=stone, w=1.6, rails='lr'):
    """Stairs, and the hole that the floor above needs over them: (x, y, w, d) turned by turn."""
    head = stairs(x, y, z0, z1, turn, c, w, hand, rails)
    run = math.dist((x, y), head)
    d = way(turn)
    a = .36*run if z1-z0 > 3.5 else 0
    m = (a+run)/2
    return (x+d[0]*m, y+d[1]*m, w+.34, run-a), head


def well(hole, z, turn, c=ochre):
    """The railing round a stair hole: open where the stairs arrive."""
    x, y, w, d = hole
    a, b, f, e = (Vector(p) for p in turned(x, y, w+.1, d, turn))
    rail([tuple(e), tuple(a), tuple(b), tuple(f)], z, c)


def spot(name, x, y, z, turn=0.):
    """A point; the second one of a kind is door.2."""
    n = sum(p['name'].split('.')[0] == name for p in fk._points)
    point(f'{name}.{n+1}' if n else name, x, y, z, turn)


def entry(poly, o, z, out=.0):
    """The door point of an opening in an outline: in its middle, looking out."""
    s = nearest(poly, o.x, o.y)
    (x, y), n = at(poly, s), heading(poly, s)
    spot('door', x+n[0]*out, y+n[1]*out, z, math.degrees(math.atan2(*n)))


# ---- furniture -----------------------------------------------------------------------------------

class Set:
    """A place to build furniture on, turned."""
    def __init__(self, x, y, z, turn=0.):
        self.o, self.z, self.turn = Vector((x, y)), z, turn
        a = math.radians(turn)
        self.u, self.v = Vector((math.cos(a), -math.sin(a))), Vector((math.sin(a), math.cos(a)))

    def at(self, a, b):
        return self.o+self.u*a+self.v*b

    def box(self, a, b, h, w, d, t, c, bevel=0., tilt=0., roll=0.):
        p = self.at(a, b)
        box(p.x, p.y, self.z+h, w, d, t, c, self.turn, tilt, roll, bevel)

    def solid(self, a, b, z0, z1, w, d):
        p = self.at(a, b)
        solid(p.x, p.y, self.z+(z0+z1)/2, w, d, z1-z0, self.turn)


def counter(x, y, z, w, turn=0., d=.9, things=3, high=1.0):
    """A lab bench, closed to the floor: low cover. Things to work with stand on it."""
    s = Set(x, y, z, turn)
    with fine():
        s.box(0, 0, high/2-.02, w-.12, d-.14, high-.06, shell)
        s.box(0, 0, high, w, d, .06, metal)
        for i in range(things):
            a, k = (i+.5)/things*w-w/2, (i+round(w*7)) % 5
            if k == 0:
                s.box(a, -.1, high+.32, .62, .05, .42, frame)
                s.box(a, -.07, high+.32, .56, .02, .36, screen)
            elif k == 1:
                s.box(a, 0, high+.07, .6, .24, .08, frame)
                for j in range(3):
                    s.box(a+j*.18-.18, 0, high+.2, .1, .1, .2, (screen, metal, bloom)[j])
            elif k == 2:
                s.box(a, 0, high+.18, .46, .44, .3, metal, .04)
                s.box(a, .05, high+.42, .22, .26, .2, shell, .04)
            elif k == 3:
                s.box(a, 0, high+.09, .55, .38, .14, jade)
                p = s.at(a, 0)
                plant(p.x, p.y, s.z+high+.14, .26, 'salad', 2, .36)
            else:
                s.box(a, 0, high+.04, .34, .26, .03, warm)
    s.solid(0, 0, 0, high+.1, w, d)


def rack(x, y, z, w, turn=0., high=2.1, d=.8, shelves=3, crop=True):
    """Shelves of seedlings under violet light, or of sample cases: full cover."""
    s = Set(x, y, z, turn)
    step = (high-.35)/shelves
    with fine():
        for k in sides:
            s.box(k*(w/2-.04), 0, high/2, .08, d, high, frame)
        s.box(0, 0, high-.03, w-.1, d, .06, shell)
        for i in range(shelves):
            h = .28+i*step
            s.box(0, 0, h, w-.16, d-.04, .12, shell)
            if crop:
                p = [s.at(a, b) for a, b in ((-w/2+.2, -.06), (w/2-.2, -.06), (w/2-.2, .06), (-w/2+.2, .06))]
                face([(*q, s.z+h+step-.07) for q in p], cool, (0, 0, -1))
            n = max(2, round(w/.62))
            for k in range(n):
                a = (k+.5)/n*(w-.3)-(w-.3)/2
                if crop:
                    p = s.at(a, 0)
                    for t in (0, 1):
                        q = s.u if t else s.v
                        card((p.x, p.y, s.z+h+.05), (0, 0, min(step-.16, .42)), (q.x*.55, q.y*.55, 0), 'salad', sprig)
                else:
                    s.box(a, 0, h+.06+step*.33, .46, d-.2, step*.66, (jade, shell, metal, shell)[(i*3+k) % 4])
    s.solid(0, 0, 0, high, w, d)


def cases(x, y, z, turn=0., wide=1.25, high=1.1, c=shell, n=None):
    """Sample cases strapped on a pallet: cover."""
    s = Set(x, y, z, turn)
    n = n or max(1, round(high/.55))
    h = (high-.14)/n
    with fine():
        s.box(0, 0, .07, wide, wide, .14, wood)
        for i in range(n):
            s.box(0, 0, .14+h*(i+.5), wide-.1, wide-.1, h-.05, c, .05)
        s.box(0, 0, .14+(high-.14)/2, wide-.05, .12, high-.16, ochre)
        s.box(0, 0, .14+(high-.14)/2, .12, wide-.05, high-.16, frame)
    s.solid(0, 0, 0, high, wide, wide)


def console(x, y, z, turn=0., w=2.):
    """A sloped desk with screens; one stands on its front."""
    s = Set(x, y, z, turn)
    with fine():
        s.box(0, -.1, .45, w, .6, .9, shell, .05)
        s.box(0, .02, .98, w-.06, .7, .06, frame, tilt=-18)
        s.box(0, -.32, 1.32, w-.2, .06, .5, frame)
        s.box(0, -.28, 1.32, w-.3, .02, .42, screen)
    s.solid(0, -.1, 0, 1.1, w, .7)


def pump(x, y, z, turn=0., k=1.):
    """A water pump on its bed, 3.4 m long: full cover."""
    s = Set(x, y, z, turn)
    s.box(0, 0, .18, 3.6*k, 1.9*k, .36, stone)
    p = s.at(-.75*k, 0)
    sk.tube([(*s.at(-.95*k, -.0), s.z+1.05*k+.1), (*s.at(-.1*k, 0), s.z+1.05*k+.1)], .82*k, jade, 14, smooth=True)
    sk.tube([(*s.at(-.1*k, 0), s.z+1.05*k+.1), (*s.at(.35*k, 0), s.z+1.05*k+.1)], .34*k, metal, 10, smooth=True)
    sk.tube([(*s.at(.35*k, 0), s.z+1.05*k+.1), (*s.at(1.6*k, 0), s.z+1.05*k+.1)], .6*k, shell, 12, smooth=True)
    with fine():
        for i in range(4):
            a = (.55+i*.28)*k
            sk.tube([(*s.at(a, 0), s.z+1.05*k+.1), (*s.at(a+.08, 0), s.z+1.05*k+.1)], .66*k, metal, 12)
        s.box(.9*k, 0, 1.85*k, .5*k, .4*k, .3*k, ochre, .04)
    lathe(p.x, p.y, [(.42*k, s.z+1.5*k), (.42*k, s.z+2.3*k), (.55*k, s.z+2.3*k), (.55*k, s.z+2.42*k)], metal, 10)
    s.solid(0, 0, 0, .36, 3.6*k, 1.9*k)
    s.solid(-.55*k, 0, .36, 2.0*k, 1.6*k, 1.6*k)
    s.solid(1.*k, 0, .36, 1.8*k, 1.3*k, 1.25*k)


# ---- marks ---------------------------------------------------------------------------------------

def moon(x, y, z, s, turn=0., c=shell):
    """The Assembly's sign: a closed ring round a dot."""
    f = Vector((*way(turn), 0))
    r = Vector((f.y, -f.x, 0))
    o = Vector((x, y, z))

    def p(q, a):
        return o+r*(q*s*math.cos(a))+Vector((0, 0, q*s*math.sin(a)))
    n = 20
    for i in range(n):
        a, b = math.tau*i/n, math.tau*(i+1)/n
        face([p(1.3, a), p(1.7, a), p(1.7, b), p(1.3, b)], c, f)
    face([p(.6, math.tau*i/12) for i in range(12)], c, f)


def plaque(x, y, z, s, turn=0.):
    """The owner's plaque."""
    d = way(turn)
    with mark('plaque'):
        box(x+d[0]*.06, y+d[1]*.06, z, 4.4*s, .12, 4.4*s, jade, turn)
        moon(x+d[0]*.14, y+d[1]*.14, z, s, turn)


def dish(x, y, z, r, turn=0., up=40):
    """A survey dish on a mast."""
    d = Vector((*way(turn), math.tan(math.radians(up)))).normalized()
    bar((x, y, z), (x, y, z+r*1.1), .12*r, metal, 6)
    with fk.moving('turn', 'z', x, y, 0, 5):
        _bowl(x, y, z, r, d)


def _bowl(x, y, z, r, d):
    o = Vector((x, y, z+r*1.1))
    a = d.orthogonal().normalized()
    b = d.cross(a)
    rings = [[tuple(o+d*(r*.45*q*q)+(a*math.cos(math.tau*i/14)+b*math.sin(math.tau*i/14))*(r*q)) for i in range(14)] for q in (.12, .6, 1)]
    loft(rings, shell, flip=False)
    loft(rings, metal, flip=True)
    bar(tuple(o), tuple(o+d*r*.95), .035*r, frame, 4)


def mast(x, y, z, h, n=3):
    bar((x, y, z), (x, y, z+h), .07, metal, 5)
    with fine():
        for i in range(n):
            box(x, y, z+h*(.55+.15*i), .9-.2*i, .06, .06, metal, 40*i)
        box(x, y, z+h, .16, .16, .16, warm)


def vent(x, y, z, turn=0., w=1.8, d=1.4, h=1.):
    """Plant on a roof: low cover."""
    s = Set(x, y, z, turn)
    s.box(0, 0, h/2, w, d, h, metal, .06)
    with fine():
        for i in range(3):
            s.box(0, d/2+.02, h*(.3+.2*i), w-.3, .04, .06, frame)
    s.solid(0, 0, 0, h, w, d)


for part in ('works', 'town', 'small', 'site', 'field', 'places'):
    path = Path(__file__).parent/f'assembly_{part}.py'
    if path.exists():
        exec(compile(path.read_text(encoding='utf8'), str(path), 'exec'))

if __name__ == '__main__':
    want = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    for key in want or PIECES:
        make, text, top = PIECES[key]
        rng.seed(key)
        make()
        n = sum(len(f.verts)-2 for f in sk.bm.faces)
        if n > top:
            print(f'OVER {key}: {n} triangles of {top}')
        fk.export(key, text)
    fk.done()
