"""The Kiln League's building kit (docs/FRONTIER.md "The building kit"): vermilion twin diagonals,
sawtooth roofs, ochre rails and pipes, cream armour over dark steel, and furnace light.

Blender 4.5 -b --python art/tools/bpy/frontier_league.py -- [piece ...]     all of them without a name
"""
import contextlib
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import frontier_kit as fk
from frontier_curve import card
from frontier_kit import (box, block, tier, prism, bar, pipe, lathe, slab, parapet,
                          rail, stairs, solid, fine, mark, face, shape, letters, door, bay, window, sides)
from mathutils import Quaternion, Vector, noise

fk.kit('league')
P = fk.paint
red = P('Vermilion plate', 'a63822', tex='plate', metal=.4)
rib = P('Vermilion sheet', '9c3522', tex='ribs', metal=.4)
iron = P('Vermilion steel', 'a43320', tex='steel', metal=.35)
rust = P('Burnt iron', '6e3526', tex='steel', metal=.5)
cream = P('Sand enamel', 'd9ccb0', tex='plate', metal=.3)
roof = P('Pale roofing', 'c3baa6', tex='ribs', metal=.3)
conc = P('Kiln concrete', 'b3a28c', tex='concrete')
pale = P('Limewashed concrete', 'd6c6a6', tex='concrete')
dark = P('Yard steel', '4b4a4b', tex='steel', metal=.7)
ochre = P('Hoist ochre', 'dc9a26', tex='steel', metal=.2)
tread = P('Chequer plate', '77736e', tex='tread', metal=.7)
slabs = P('Yard slabs', 'a48d74', tex='slabs')
tar = P('Haul road', '6a6059', tex='tarmac')
soot = P('Sooted brick', '7d5a45', tex='concrete')
wood = P('Pattern pine', 'b1814f', tex='timber')
sail = P('Red canvas', 'c2492f', tex='cloth')
sail2 = P('Raw canvas', 'e3d3b0', tex='cloth')
sail3 = P('Saffron canvas', 'e2a040', tex='cloth')
ore = P('Iron ore', '5a4b4c', tex='tarmac', span=3, bump=3.)
earth = P('Red spoil', 'a55c38', tex='tarmac', span=4, bump=3.)
cliff = P('Red cliff', 'c96a42', tex='rock', bump=1.5)
leafy = P('Machine green', '7c8a70', tex='steel', metal=.3)
sage = P('Dry sage', 'dcd29c', .85, tex='sprigs', span=1, card=True)
straw = P('Dry grass', 'f2cf8e', .85, tex='sprigs', span=1, card=True)
flame = P('Fire bush', 'ff7a3c', .85, tex='sprigs', span=1, card=True)
moss = P('Machine garden', '7f8a4e', tex='concrete')
fire = P('Firelit brick', '9c4a1c', tex='concrete', light=.7)
ink = P('Graphite gasket', '20242a', .8)
bone = P('Stencil bone', 'e8dcc0', .7)
glass = P('Smoked glass', '27343b', .12, .3)
lit = P('Lamp-lit glass', 'ffbe6a', light=1., tex='rooms')
lamp = P('Yard lamp', 'ffc672', .3, light=6)
hot = P('Molten iron', 'ff7a14', .4, light=1.1)
ember = P('Hearth glow', 'f04a08', .6, light=1.)
water = P('Quench water', '2f6a70', .06, .1)
foam = P('Falling water', 'd4e6e4', .35, alpha=.8)
fk.FRAME['color'] = dark


# ---- the League's vocabulary ----------------------------------------------------------------------

_named = {}


def point(name, x, y, z=0., turn=0.):
    """fk.point; the second of a kind is door.2."""
    k = _named[name] = _named.get(name, 0)+1
    fk.point(name if k == 1 else f'{name}.{k}', x, y, z, turn)


_ends = set()                                        # where walls along Y meet one across their end


def footing(x0, y0, x1, y1, color, floor=None, corners=()):
    _ends.clear()
    _ends.update((y0, y1, *corners))
    fk.footing(x0, y0, x1, y1, color, floor)


def wall(a, b, z0, h, out, inn=None, openings=(), t=.4, frame=None, hard=True):
    """fk.wall, but a wall along Y stops short of the walls across its ends: two faces never coincide."""
    if abs(a[0]-b[0]) < 1e-6:
        s = 1 if b[1] > a[1] else -1
        p, q = (t if a[1] in _ends else 0), (t if b[1] in _ends else 0)
        a, b = (a[0], a[1]+s*p), (b[0], b[1]-s*q)
        openings = [{**o, 'at': o['at']-(p-q)/2} for o in openings]
    fk.wall(a, b, z0, h, out, inn, openings, t, frame, hard)


def beam(a, b, w, h, c=iron, turn=0., hard=False):
    """A box girder from a to b, w wide and h deep. turn: which way an upright one looks."""
    a, b = Vector(a), Vector(b)
    v = b-a
    flat = math.hypot(v.x, v.y)
    if flat > 1e-4:
        turn = math.degrees(math.atan2(v.x, v.y))
    box(*((a+b)/2), w, v.length, h, c, turn, math.degrees(math.atan2(v.z, flat)), hard=hard)


def twin(a, b, gap=.9, w=.35, h=.35, c=iron, hard=False):
    """The League's mark in steel: two diagonals side by side, in the upright plane through a and b."""
    a, b = Vector(a), Vector(b)
    v = (b-a).normalized()
    flat = Vector((v.x, v.y, 0)).normalized()
    side = flat*-v.z+Vector((0, 0, 1))*math.hypot(v.x, v.y)
    k = gap/2/max(.3, abs(side.dot(flat)))              # pushed along the flat, so that the feet stay level
    for s in sides:
        beam(a+flat*s*k, b+flat*s*k, w, h, c, hard=hard)


def girder(a, b, drop, n, s=.45, c=iron, start=0, web=.6, up=(0, 0, 1), webs=sides):
    """A truss: a top chord from a to b, a bottom one drop below it (square to it), posts and twin webs."""
    a, b = Vector(a), Vector(b)
    v = (b-a).normalized()
    side = v.cross(Vector(up)).normalized()
    down = v.cross(side).normalized()*drop
    if down.z > 0:
        down = -down
    beam(a, b, s, s, c)
    beam(a+down, b+down, s, s, c)
    for i in range(n+1):
        p = a+(b-a)*i/n
        with (contextlib.nullcontext() if i in (0, n) else fine()):
            beam(p, p+down, s*web, s*web, c, math.degrees(math.atan2(v.x, v.y)))
        if i < n:
            q = a+(b-a)*(i+1)/n
            p, q = (p+down, q) if (i+start) % 2 else (p, q+down)
            d, off = (q-p).normalized(), v*s*.75
            for k in webs:
                with (contextlib.nullcontext() if k > 0 else fine()):
                    beam(p+v*s*.8+off*k, q-v*s*.8+off*k, s*web*.8, s*web*.8, c)


def square(h):
    return [(-h, -h), (h, -h), (h, h), (-h, h)]


def slashes(x, y, z, s, turn=0, c=bone, back=None):
    """Twin rising slashes, on whatever looks towards turn: only the square that they stand in. The client
    draws the owner's emblem in it (client/godot/Game/KitMarks.cs), so that it changes hands with the place."""
    r = fk._turned(turn)
    n, u = r @ Vector((0, 1, 0)), r @ Vector((-1, 0, 0))
    o = Vector((x, y, z))
    if back:
        box(*(o-n*.06), s*2.7, .12, s*2.5, back, turn)
    with mark('emblem'):
        face([o+n*.03+u*p+Vector((0, 0, q)) for p, q in square(1.2*s)], c, n)


def lantern(x, y, z, turn=0, reach=.5):
    """A caged lamp on a bracket."""
    n = fk._turned(turn) @ Vector((0, 1, 0))
    p = Vector((x, y, z))
    with fine():
        beam(p, p+n*reach, .07, .07, dark)
        q = p+n*reach
        box(q.x, q.y, z-.08, .34, .34, .08, dark, turn)
        box(q.x, q.y, z-.62, .3, .3, .06, dark, turn)
        for a in sides:
            for b in sides:
                box(q.x+a*.13, q.y+b*.13, z-.35, .035, .035, .5, dark)
    box(q.x, q.y, z-.35, .2, .2, .42, lamp, turn)


def glow(z, *spots, w=2.4, turn=0, drop=.7):
    """Work lamps that hang from a ceiling at z."""
    for x, y in spots:
        box(x, y, z-drop, w, .42, .12, dark, turn)
        box(x, y, z-drop-.09, w-.16, .28, .07, lamp, turn)
        with fine():
            r = fk._turned(turn) @ Vector((w/2-.3, 0, 0))
            for k in sides:
                bar((x+k*r.x, y+k*r.y, z), (x+k*r.x, y+k*r.y, z-drop), .025, ink, 4)


def ribs(a, b, z0, z1, every=2., c=red, skip=(), out=.12, w=.16):
    """Upright ribs on the outside of a wall from a to b (outer face on the right). skip: (from, to) along it."""
    a, b = Vector((*a, 0)), Vector((*b, 0))
    v = (b-a).normalized()
    n = Vector((v.y, -v.x, 0))
    long = (b-a).length
    k = max(1, round(long/every))
    with fine():
        for i in range(k+1):
            s = long*i/k
            if any(p < s < q for p, q in skip):
                continue
            p = a+v*s+n*out/2
            box(p.x, p.y, (z0+z1)/2, w, out, z1-z0, c, math.degrees(math.atan2(n.x, n.y)))


def lights(a, b, z, h, n, w, c=lit, cols=2, rows=2, out=.03, dim=0, seed=1):
    """A row of n shut windows with glazing bars on a wall from a to b (outer face on the right)."""
    a, b = Vector((*a, 0)), Vector((*b, 0))
    v = (b-a).normalized()
    m = Vector((v.y, -v.x, 0))
    turn = math.degrees(math.atan2(m.x, m.y))
    rng = random.Random(seed)
    for i in range(n):
        p = a+(b-a)*(i+.5)/n+m*out
        q = c if rng.random() >= dim else glass
        face([p+v*s*w/2+Vector((0, 0, z+t*h)) for s, t in ((-1, 0), (1, 0), (1, 1), (-1, 1))], q, m)
        with fine():
            o = p+m*.05
            for j in range(cols+1):
                s = p+m*.04+v*w*(j/cols-.5)
                box(s.x, s.y, z+h/2, .09 if j in (0, cols) else .05, .1, h+.1, dark, turn)
            for j in range(rows+1):
                box(o.x, o.y, z+h*j/rows, w, .1, .09 if j in (0, rows) else .05, dark, turn)


def chimney(x, y, z0, z1, r, c=rust, bands=4, tip=True, hard=True):
    lathe(x, y, [(r*1.35, z0), (r*1.3, z0+(z1-z0)*.08), (r*1.02, z0+(z1-z0)*.12), (r*.84, z1)], c, 14)
    if hard:
        fk.disc_solid(x, y, r*1.15, z0, z1, 8)
    for i in range(bands):
        z = z0+(z1-z0)*(.3+.68*i/max(1, bands-1))
        q = r*(1.02-.18*(z-z0)/(z1-z0))
        with (fine() if i % 2 else contextlib.nullcontext()):
            lathe(x, y, [(q+.16, z), (q+.16, z+.5)], iron if i == bands-1 else dark, 14, False)
    if tip:
        lathe(x, y, [(r*.74, z1), (r*.74, z1+.05)], ink, 10, False)


def unit(x, y, z, w=1.8, d=1.4, h=1.1, turn=0, c=cream, hard=True):
    """A cooling unit or a switch box on a roof: cover."""
    box(x, y, z+h/2+.12, w, d, h, c, turn, bevel=.06, hard=False)
    if hard:
        solid(x, y, z+(h+.2)/2, w, d, h+.2, turn)
    with fine():
        lathe(x, y, [(min(w, d)*.36, z+h+.12), (min(w, d)*.36, z+h+.24)], dark, 10, False)
        n = fk._turned(turn) @ Vector((0, 1, 0))
        for i in range(4):
            box(x+n.x*d/2, y+n.y*d/2, z+.35+i*.2, w*.8, .06, .07, dark, turn)


def mast(x, y, z, h, c=dark):
    with fine():
        beam((x, y, z), (x, y, z+h), .14, .14, c)
        for k in (.55, .72, .88):
            box(x, y, z+h*k, 1.1*(1.2-k), .06, .06, c)
        box(x, y, z+h, .1, .1, .3, ember)


def saw(x0, x1, y0, y1, z, teeth, up=3.6, face_=lit, c=roof, gable=red, hang=.5, t=.22, stop=True, seam=2., bar_=1.6):
    """A sawtooth roof over walls that end at z: each tooth rises towards +X and is glazed there.
    One can walk its slopes."""
    k, mid, deep = (x1-x0)/teeth, (y0+y1)/2, y1-y0
    long, ang = math.hypot(k, up), math.degrees(math.atan2(up, k))
    for i in range(teeth):
        x = x0+i*k
        box(x+k/2, mid, z+up/2+.05, long+.1, deep+2*hang, t, c, roll=-ang)
        solid(x+k/2, mid, z+up/2+.05, long, deep, t, roll=-ang)
        with fine():
            for j in range(round(deep/seam)+1):       # standing seams, and the red edge of the gables
                y = y0-hang+(deep+2*hang)*j/round(deep/seam)
                box(x+k/2, y, z+up/2+.2, long, .08, .12, c, roll=-ang)
        for s in sides:
            box(x+k/2, mid+s*(deep/2+hang+.06), z+up/2+.02, long+.2, .14, .5, iron, roll=-ang)
        # the glazed upright, set in
        e = x+k-.16
        solid(e, mid, z+up/2, .16, deep, up)
        face([(e, y0, z+.5), (e, y1, z+.5), (e, y1, z+up-.25), (e, y0, z+up-.25)], face_, (1, 0, 0))
        face([(e-.05, y0, z+.5), (e-.05, y1, z+.5), (e-.05, y1, z+up-.25), (e-.05, y0, z+up-.25)], face_, (-1, 0, 0))
        box(e, mid, z+.25, .24, deep, .5, iron)
        box(e, mid, z+up-.12, .24, deep+2*hang, .26, iron)
        with fine():
            for j in range(round(deep/bar_)+1):
                box(e, y0+deep*j/round(deep/bar_), z+up/2, .12, .08, up-.5, dark)
            box(e, mid, z+up*.52, .12, deep, .07, dark)
        if stop:
            for y, n in ((y0+.2, -1), (y1-.2, 1)):    # the gables
                for q, m in ((n*.2, n), (-n*.2, -n)):
                    face([(x, y+q, z), (x+k, y+q, z), (x+k, y+q, z+up)], gable, (0, m, 0))
                for a, b in ((.25, .5), (.5, .75), (.75, 1.)):
                    solid(x+k*(a+b)/2, y, z+up*a/2, k*.25, .4, up*a)
        box(x+.15, mid, z-.12, .5, deep, .3, dark)     # the valley beam


def skirt(x0, y0, x1, y1, z=1.2, c=conc, gaps=()):
    """A concrete foot round a building, proud of its walls. gaps: (side, from, to) in X or Y."""
    runs = dict(s=(x0, x1), n=(x0, x1), e=(y0, y1), w=(y0, y1))
    for key, (lo, hi) in runs.items():
        for a, b in sorted((g[1], g[2]) for g in gaps if g[0] == key)+[(hi, hi)]:
            if a-lo > .1:
                m = (lo+a)/2
                x, y, w, d = ((m, y1+.08, a-lo, .16) if key == 'n' else (m, y0-.08, a-lo, .16) if key == 's' else
                              (x1+.08, m, .16, a-lo) if key == 'e' else (x0-.08, m, .16, a-lo))
                box(x, y, z/2-.1, w, d, z+.2, c)
            lo = b


def raised(o, lo):
    """An opening of an upper floor."""
    return {**o, 'lo': o['lo']+lo, 'hi': o['hi']+lo}


def cloth(points, c, out=(0, 0, 1)):
    """Canvas, seen from both sides."""
    f = [Vector(p) for p in points]
    n = (f[1]-f[0]).cross(f[2]-f[0]).normalized()*.012
    if n.dot(Vector(out)) < 0:
        n = -n
    face([p+n for p in f], c, n)
    face([p-n for p in f], c, -n)


def crate(x, y, z, s=1.1, c=wood, turn=0, hard=True):
    box(x, y, z+s/2, s, s, s, c, turn, hard=hard)
    with fine():
        for k in sides:
            box(x, y, z+s/2+k*s*.42, s+.06, s+.06, s*.12, dark if c != wood else rust, turn)


def heap(x, y, z, r, h, c=ore, seed=1, n=9, squash=1.):
    """A pile, rough all over."""
    rng = random.Random(seed)
    rings, pts, faces = 4, [], []
    for i in range(rings):
        f = i/rings
        for j in range(n):
            a = math.tau*(j+.5*(i % 2))/n
            q = r*(1-f)**.9*(1+rng.uniform(-.13, .13))
            pts.append((x+q*math.cos(a), y+q*squash*math.sin(a), z+(h*f*(1+rng.uniform(-.12, .12)) if i else -.15)))
    pts.append((x+rng.uniform(-.1, .1)*r, y, z+h))
    for i in range(rings-1):
        for j in range(n):
            a, b = i*n+j, i*n+(j+1) % n
            c0, d0 = a+n, b+n
            k = (j if i % 2 == 0 else (j+1) % n)+(i+1)*n
            if i % 2 == 0:
                faces += [(a, b, c0), (b, d0, c0)]
            else:
                faces += [(a, b, d0), (a, d0, c0)]
    top = (rings-1)*n
    faces += [(top+j, top+(j+1) % n, len(pts)-1) for j in range(n)]
    shape(pts, faces, c)


PIECES = {}


def place(build, x, y, z=0., turn=0., small=True):
    """One small piece of the kit as furniture of another. small: gone from afar."""
    r, kept, n, points_, named = fk._turned(turn), set(fk.sk.bm.verts), len(fk._solids), len(fk._points), dict(_named)
    with fine() if small else contextlib.nullcontext():
        build()
    for v in fk.sk.bm.verts:
        if v not in kept:
            v.co = r @ v.co+Vector((x, y, z))
    q = (fk.G @ r @ fk.G.transposed()).to_quaternion()
    for s in fk._solids[n:]:
        c, o = q @ Vector(s['center'])+fk.G @ Vector((x, y, z)), q @ Quaternion([s['quat'][i] for i in (3, 0, 1, 2)])
        s.update(center=[round(v, 4) for v in c], quat=[round(v, 6) for v in (o.x, o.y, o.z, o.w)])
    del fk._points[points_:]
    _named.clear()
    _named.update(named)


def piece(text):
    def keep(f):
        PIECES[f.__name__] = (f, text)
        return f
    return keep


# ---- landmarks ------------------------------------------------------------------------------------

@piece('Foundry: a casting hall with an open mouth, its ladle over the pour, a melt tower and a control block')
def foundry():
    x0, x1, y0, y1, h = -10, 24, -20, 20, 15
    cx = (x0+x1)/2
    footing(-24, -20, 24, 20, conc, slabs, [2])
    # Hall. The mouth is as high as the crane needs it.
    mouth = dict(at=0, w=18, lo=0., hi=11.4, frame=False, pane=None)
    wall((x1-.2, y1-.2), (x0+.2, y1-.2), 0, h, red, fire, [mouth], .5)
    wall((x0, y0+.2), (x1, y0+.2), 0, h, red, fire, [door(9.5)], .5)
    wall((x1-.2, y0), (x1-.2, y1), 0, h, red, fire, [door(9, 2.4, 2.8)], .5)
    wall((x0+.2, y1), (x0+.2, y0), 0, h, red, fire,
         [door(-13), raised(window(-14.5, 3, 1.4), 4), raised(window(-10, 3, 1.4), 4), raised(door(-5), 4)], .5)
    ribs((x1, y0), (x1, y1), 1.2, h, 2, skip=[(26, 32)])
    ribs((x0, y0), (x1, y0), 1.2, h, 2, skip=[(25, 28)])
    skirt(x0, y0, x1, y1, gaps=[('n', cx-9.4, cx+9.4), ('s', 25, 28), ('e', 7.6, 10.4), ('s', 15.4, 17.7)])
    lights((x1, y0), (x1, y0+24), 6, 4.6, 5, 3.2, cols=3, rows=4, dim=.2)
    lights((x0, y0), (x1, y0), 7, 4.6, 7, 3.2, cols=3, rows=4, dim=.2, seed=4)
    # The portal round the mouth, and twin braces up to it.
    for s in sides:
        beam((cx+s*9.7, y1+.3, 0), (cx+s*9.7, y1+.3, 12.6), 1.5, 1.3, iron)
        solid(cx+s*9.7, y1+.3, 6, 1.5, 1.3, 12)
        twin((cx+s*15.6, y1+.35, .3), (cx+s*10.8, y1+.35, 11.6), 1.5, .5, .5)
        block(cx+s*9.7, y1+.4, -.8, .9, 2.4, 2, conc)
        lantern(cx+s*9.7, y1+.9, 5.2, 0, .5)
    girder((cx-10.2, y1+.35, 13.9), (cx+10.2, y1+.35, 13.9), 1.9, 8, .5)
    box(cx, y1+.5, 11.75, 18.6, .8, .5, ochre)
    with fine():
        for i in range(12):
            box(cx-8.5+i*1.55, y1+.92, 11.75, .7, .04, .5, ink, roll=0)
    slashes(cx, y1+.5, 16.7, 1.7, 0, bone, rust)
    # Roof: three facets with a lantern along the middle; the gables follow them.
    prof = [(x0-.4, h), (x0+7, h+4.4), (x1-7, h+4.4), (x1+.4, h)]
    for (ax, az), (bx, bz) in zip(prof, prof[1:]):
        w = math.hypot(bx-ax, bz-az)
        ang = -math.degrees(math.atan2(bz-az, bx-ax))
        box((ax+bx)/2, 0, (az+bz)/2+.12, w+.12, 41.2, .3, roof, roll=ang, hard=True)
        with fine():
            for j in range(14):
                box((ax+bx)/2, -20.4+j*3.14, (az+bz)/2+.32, w, .14, .14, cream, roll=ang)
        for s in sides:
            box((ax+bx)/2, s*20.7, (az+bz)/2, w+.2, .3, .8, iron, roll=ang)
    for s in sides:
        for q in (s, -s):
            face([(p[0], s*19.75+q*.25, p[1]) for p in prof], red if q == s else fire, (0, q, 0))
        solid(cx, s*19.75, h+2.1, 20, .5, 4.2)
    for s in sides:
        box(cx+s*4, 0, h+6, .3, 32, 3, iron, hard=True)
        with fine():
            for j in range(9):
                box(cx+s*4.1, -16+j*4, h+6, .3, .3, 3.1, dark)
        face([(cx+s*4.17, -15.6, h+5.1), (cx+s*4.17, 15.6, h+5.1), (cx+s*4.17, 15.6, h+7.1), (cx+s*4.17, -15.6, h+7.1)], lit, (s, 0, 0))
        box(cx, s*16, h+6, 8, .3, 3, cream)
    prism([(cx-4.8, -16.8), (cx+4.8, -16.8), (cx+4.8, 16.8), (cx-4.8, 16.8)], h+7.4, h+7.8, cream)
    solid(cx, 0, h+7.6, 9.6, 33.6, .4)
    for y in (-11, 0, 11):
        tier(cx, y, h+7.8, h+9.4, 3, 3, 2, 2, dark, hard=False)
    # Inside: roof trusses, the crane with the ladle, the furnace and its runners.
    for y in (-13, -4.5, 4, 12.5):
        girder((x0+.5, y, 14.7), (x1-.5, y, 14.7), 1.5, 10, .3, dark)
    for s in sides:
        beam((cx+s*15.8, -19.4, 11.6), (cx+s*15.8, 19.4, 11.6), .5, .7, ochre)
        for y in (-16, -8, 0, 8, 16):
            beam((cx+s*16.2, y, 0), (cx+s*16.2, y, 14.4), .5, .5, dark)
            solid(cx+s*16.2, y, 2, .5, .5, 4)
    for q in (9, 11.4):
        beam((cx-15.8, q, 12.3), (cx+15.8, q, 12.3), .5, .8, ochre)
    box(cx-1, 10.2, 13, 3, 3.2, 1, ochre)
    for s in sides:
        bar((cx-1+s*1.5, 10.2, 12.4), (cx-1+s*1.5, 10.2, 8.6), .06, dark, 5)
        beam((cx-1+s*1.75, 10.2, 8.7), (cx-1+s*1.75, 10.2, 5.6), .22, .5, dark)
    beam((cx-3, 10.2, 8.7), (cx+1, 10.2, 8.7), .4, .5, ochre)
    lathe(cx-1, 10.2, [(.7, 4.2), (1.25, 4.5), (1.6, 7.3), (1.75, 7.35), (1.75, 7.6)], dark, 16)
    lathe(cx-1, 10.2, [(1.6, 7.5), (1.6, 7.54)], ink, 14, False)
    for z in (5.2, 6.5):
        lathe(cx-1, 10.2, [(1.62, z), (1.68, z+.25)], rust, 16, False)
    solid(cx-1, 10.2, 5.9, 3, 3, 3.4)
    lathe(cx, -11, [(5.2, 0), (5.2, 1.6), (4.4, 2.2), (4.6, 5), (3.4, 9), (2.2, 11), (2.2, 15)], soot, 18, hard=True)
    for z, r in ((2.2, 4.9), (4.6, 5), (7, 4.35), (10.4, 2.8)):
        lathe(cx, -11, [(r, z), (r, z+.45)], iron, 18, False)
    lathe(cx, -11, [(4.75, 2.9), (4.86, 4.2)], ember, 18, False)
    for a in (-60, 60, 120, 180, 240):
        s, c = math.sin(math.radians(a)), math.cos(math.radians(a))
        with fine():
            pipe([(cx+4.4*s, -11+4.4*c, 5.6), (cx+5.8*s, -11+5.8*c, 5.6), (cx+5.8*s, -11+5.8*c, 1)], .28, ochre, 7)
    beam((cx, -6.6, 2.5), (cx, -5, 2.1), 1.1, .4, dark)
    with fk.stocked('work', 1):                            # the metal runs while the capital works
        lathe(cx-1, 10.2, [(1.45, 7.62), (1.45, 7.66)], hot, 14, False)
        beam((cx, -6.6, 2.72), (cx, -4.9, 2.32), .7, .1, hot)
        beam((cx, -4.75, 2.4), (cx, -4.6, .9), .55, .22, hot)
    for x, y, w, d in ((cx, 0, 1.6, 10.4), (cx-6, 1, 10.4, 1.6), (cx+6, 1, 10.4, 1.6)):      # runners: low cover
        w0, d0 = (w, d) if w < d else (w-1.8, d)
        off = 0 if w < d else (-.9 if x < cx else .9)
        block(x+off, y, 0, .92, w0, d0, soot)
        box(x+off, y, .93, w0-.7, d0-.7, .06, dark)
        with fk.stocked('work', 1):
            box(x+off, y, .96, w0-.7, d0-.7, .12, hot)
    for i in range(3):
        for s in sides:
            y, x = 5.6+i*3.4, cx+s*(5+(i % 2)*1.6)
            if s > 0 and i:                                # a truck stands here
                continue
            block(x, y, 0, 1.2+.8*(i % 2), 2.2, 1.7, rust)
            with fk.stocked('work', 1):
                box(x, y, 1.23+.8*(i % 2), 1.5, 1, .06, ember if (i+s) % 3 else hot)
    for x in (-6.4, 20.6):                                 # reheating hearths against the back wall
        block(x, -18.2, 0, 3.6, 5.2, 2.6, soot)
        box(x, -16.86, 1.7, 3.8, .1, 2.2, ember)
        with fine():
            for i in range(5):
                box(x-1.6+i*.8, -16.78, 1.7, .12, .12, 2.3, dark)
            box(x, -16.8, 3, 4.6, .3, .3, iron)
    # The gallery round three walls, two stairs, and the way through to the control room.
    g = 4
    slab(21.1, -19.5, 23.5, 4.07, g, tread, .2, dark)
    slab(x0+.5, -19.5, 21.1, -17.1, g, tread, .2, dark)
    slab(x0+.5, -17.1, x0+2.9, 8.07, g, tread, .2, dark)
    stairs(22.3, 10, fk.FLOOR, g, 180, dark, hand=ochre, step=tread)
    stairs(x0+1.7, 14, fk.FLOOR, g, 180, dark, hand=ochre, step=tread)
    rail([(21.15, 4), (21.15, -17.15), (x0+2.95, -17.15), (x0+2.95, 8)], g, ochre)
    for x, y in ((21.2, -8), (21.2, 2), (x0+2.8, -8), (x0+2.8, 6), (0, -17.2), (14, -17.2)):
        beam((x, y, 0), (x, y, g-.2), .22, .22, dark, hard=True)
    # Control block, two floors and a roof one can hold.
    a0, a1, b0, b1 = -24, -10, 2, 20
    wall((a1, b1-.2), (a0, b1-.2), 0, 8.4, cream, pale, [door(0), window(4.4, 2.4, pane=lit, bars=1), raised(window(-4, 2.8, 1.4), 4), raised(window(4, 2.8, 1.4), 4)])
    wall((a0+.2, b1), (a0+.2, b0), 0, 8.4, cream, pale, [door(5), raised(window(5, 2.8, 1.4), 4), raised(window(-1, 2.8, 1.4), 4)])
    wall((a0, b0+.2), (a1, b0+.2), 0, 8.4, cream, pale, [])
    holes = [(-23.6, 8.05, -21.7, 14.2)], [(-21.1, 8.05, -19.2, 14.2)]
    slab(a0+.4, b0+.4, a1-.05, b1-.4, 4, slabs, .3, pale, holes=holes[0])
    slab(a0, b0, a1, b1, 8.4, slabs, .4, pale, holes=holes[1])
    stairs(-22.65, 14, fk.FLOOR, 4, 180, dark, hand=ochre, step=tread)
    stairs(-20.15, 14.52, 4, 8.4, 180, dark, hand=ochre, step=tread)
    rail([(-21.6, 14.2), (-21.6, 8.1)], 4, ochre)
    rail([(-23.5, 14.25), (-21.6, 14.25)], 4, ochre)
    rail([(-19.1, 8.1), (-19.1, 14.3), (-21.2, 14.3), (-21.2, 8.1)], 8.4, ochre)
    parapet(a0, b0, a1, b1, 8.4, cream, cap=iron, gaps=[('s', a0, a1), ('e', b0, b1)])
    for y in (5.5, 9, 12.5, 16):                       # the panel wall and the operators' desks
        block(-11.6, y, 4, 4.95, .9, 2.2, dark)
        with fine():
            box(-11.75, y, 5.05, .7, 1.8, .08, lit, roll=-14)
            box(-10.65, y, 4.7, .1, 1.6, 1, ink)
    block(-17, 3.1, 4, 6.1, 6, .8, ochre)
    with fine():
        for i in range(8):
            box(-19.4+i*.7, 3.55, 5.5, .4, .06, .3, lit if i % 3 else ember)
    block(-13.4, 6, 0, 1.9, 3.6, .9, dark)             # lockers and a bench below
    block(-17, 16.4, 0, .95, 4, 1.2, wood)
    unit(-13, 16, 8.4, 2.4, 1.8, 1.7)
    unit(-22, 5, 8.4, 2, 2, 1.6)
    unit(-14, 6, 8.4, 1.6, 3, 1.7, c=dark)
    # The melt tower: shut, with the charging hoist up its side.
    c0, c1, d0, d1 = -24, -10, -20, 2
    block(-17, -9, -1.4, 26, 14, 22, red)
    skirt(c0, d0, c1, d1, 1.6)
    for a, b in (((c0, d1), (c0, d0)), ((c0, d0), (c1, d0))):
        ribs(a, b, 1.6, 26, 2)
    ribs((c1, b0), (c0, b0), 9.6, 26, 2)
    lights((c0, d1-2), (c0, d0+2), 8, 3, 4, 2.6, cols=2, rows=3, dim=.3)
    lights((c0, d1-2), (c0, d0+2), 15, 3, 4, 2.6, cols=2, rows=3, dim=.5, seed=5)
    lights((c1-1, b0), (c0+1, b0), 13, 4, 3, 2.6, cols=2, rows=4, dim=.2, seed=6)
    tier(-17, -9, 26, 28.4, 15, 23, 11, 19, roof, hard=False)
    solid(-17, -9, 27.2, 13, 21, 2.4)
    block(-18.6, -13, 28.4, 36, 8, 9, red)
    ribs((-22.6, -8.5), (-22.6, -17.5), 28.4, 36, 1.5)
    ribs((-14.6, -8.5), (-22.6, -8.5), 28.4, 36, 1.5)
    lights((-14.6, -8.5), (-22.6, -8.5), 31, 3, 2, 2.4, cols=2, rows=3)
    tier(-18.6, -13, 36, 37.4, 9, 10, 6, 7, roof, hard=False)
    with mark('sign'):
        box(-18.6, -8.3, 34.8, 8.6, .2, 1.4, bone)
    for x, y, z in ((-21, -16, 37), (-16.5, -11, 37), (-12.5, -3, 28.2)):
        mast(x, y, z, 7)
    for x, y, t in ((-13, -14, 39), (-13, -18, 36)):
        chimney(x, y, 28, t, 1, bands=3, hard=False)
    for z in (9, 17, 25):
        box(-17, -9, z, 14.5, 22.5, .5, iron)
    twin((-23, 2.25, 9.6), (-12, 2.25, 25), 1.6, .5, .5)
    for i, (y, r) in enumerate(((-16, .5), (-13.6, .35), (-12.4, .35))):       # pipes from the ground to the roof
        pipe([(c0-.7, y, -.4), (c0-.7, y, 20+2*i), (c0+.2, y, 20+2*i)], r, ochre if i else dark, 8)
        solid(c0-.7, y, 5, 2*r, 2*r, 10)
    pipe([(x1+.9, -18, -.3), (x1+.9, -18, 12), (x1+.9, 4, 12), (x1+.9, 4, 14.5), (x1-.6, 4, 14.5)], .45, ochre, 8)
    pipe([(x1+.9, -16.6, -.3), (x1+.9, -16.6, 5), (x1+.9, 6, 5), (x1+.9, 6, -.3)], .28, dark, 7)
    for s in (-12, -4, 4):
        twin((x1+.5, s-3.2, .3), (x1+.5, s+3.2, h-.5), 1, .3, .3)
    for x, y, t in ((-17, 20, 0), (x1, 12.2, 90), (-24, 9.5, 270), (18.5, -20, 180)):
        lantern(x, y, 3.8, t)
    letters('FOUNDRY LINE', -17, 20.05, 7.3, 1.1, 0, rust)
    point('bay', 12.8, 13.4)
    point('door', 16.5, -21, turn=180)
    point('door', 25, 9, turn=90)
    point('door', -17, 21)
    point('door', -25, 6, turn=270)
    point('capture', 2, 14)
    for i, (x, y) in enumerate(((20, 14), (20, 12), (-7.5, 17.4), (18.5, 17))):
        point(f'stock.{i}', x, y)
    for i, (x, y, z, t) in enumerate(((20, 0, 0, 270), (-5, 3, 0, 90), (-12.6, 9, 4, 90), (4, -18.3, 4, 0))):
        point(f'work.{i}', x, y, z, t)
    for i, (x, y, z, t) in enumerate(((-16, 21.5, 0, 0), (22, 21.5, 0, 0), (-17, 18, 8.4, 0))):
        point(f'post.{i}', x, y, z, t)
    point('roof', -16, 11, 8.4)


@piece('Ore lift: a red truss that carries skips up out of the rift, a head house over a truck lane')
def lift():
    # The foot stands 26 m below the head's ground; the lane for trucks runs across at y 36.
    k, y0, z0, y1 = .632, -46, -24.5, 33
    at = lambda y: z0+(y-y0)*k
    n = Vector((0, -k, 1)).normalized()
    for s in sides:
        girder((s*4.2, y0, at(y0)+1.6), (s*4.2, y1, at(y1)+1.6), 4.4, 14, .62, iron, up=(0, 0, 1))
    for i in range(15):
        y = y0+(y1-y0)*i/14
        for off, w in ((1.6, .4), (-2.1, .4)):
            beam((-4.2, y-n.y*0, at(y)+off), (4.2, y, at(y)+off), w, w, iron)
        if i < 14 and i % 2 == 0:
            q = y+(y1-y0)/14
            with fine():
                beam((-4.1, y, at(y)-2.1), (4.1, q, at(q)-2.1), .2, .2, iron)
                beam((4.1, y, at(y)-2.1), (-4.1, q, at(q)-2.1), .2, .2, iron)
    tilt = math.degrees(math.atan(k))
    long = (y1-y0)/math.cos(math.radians(tilt))
    mid = ((y0+y1)/2, at((y0+y1)/2))
    box(0, mid[0], mid[1]+.9, 6.2, long, .3, dark, tilt=tilt)
    for i in range(8):
        solid(0, y0+(y1-y0)*(i+.5)/8, at(y0+(y1-y0)*(i+.5)/8)+.3, 9, long/8, 3.6, tilt=tilt)
    for s in sides:
        for t in (1.05, 2.35):
            box(s*t, mid[0], mid[1]+1.12, .14, long, .2, rust, tilt=tilt)
        box(s*3.1, mid[0], mid[1]+1.45, .16, long, 1, ochre, tilt=tilt)
    for s in sides:                                     # skips: full ones go up, empty ones come down
        for i in range(9):
            y = y0+4.4+i*8.3+(0 if s < 0 else 4)
            if y > y1-3:
                continue
            z = at(y)+1.2
            box(s*1.7, y, z+.95, 1.9, 3.1, 1.3, red if (i+s) % 3 else ochre, tilt=tilt, bevel=.08)
            with fine():
                for q in sides:
                    box(s*1.7, y+q*1.05, z+.95+q*1.05*k, 2.04, .16, 1.4, dark, tilt=tilt)
                    box(s*1.7, y+q*.9, z+.22+q*.9*k, 1.5, .5, .4, ink, tilt=tilt)
            if s < 0:
                with fine():
                    heap(s*1.7, y, z+1.5, 1.05, .8, ore, i, 7, 1.4)
            else:
                box(s*1.7, y, z+1.62, 1.5, 2.6, .06, ink, tilt=tilt)
    # The stairs beside it: from the rift to the yard, and on to the head house.
    x = 6.1
    a = stairs(x, -49.4, -26, 0, 0, dark, 1.8, ochre, step=tread, slope=tilt)
    b = a[1]+3
    slab(4.9, -53.4, 9, -49.38, -26, slabs, 1.2, conc)
    slab(x-1, a[1]-.02, x+4.2, b, 0, tread, .25, dark)
    rail([(x-1, a[1]), (x-1, b)], 0, ochre)
    rail([(x+1.1, a[1]), (x+4.2, a[1])], 0, ochre)
    e = stairs(x, b, 0, 22, 0, dark, 1.8, ochre, step=tread, slope=tilt)
    for y in (-40, -30, -20, 6, 16, 25):                 # brackets that carry the stairs
        z = -26+(y+49.4)*k if y < 0 else (y-b)*k
        beam((4.3, y, z-.5), (7.2, y, z-.3), .25, .25, dark)
        with fine():
            beam((4.3, y, z-2), (7.1, y, z-.4), .18, .18, dark)
    # Bents: concrete below, red above.
    for y, foot in ((-34, -27.5), (-18, -27.5), (14, -1.5)):
        top = at(y)-3
        cap = max(foot+2.5, top-6 if y < 0 else foot+2.2)
        for s in sides:
            tier(s*5, y, foot, cap, 3, 3, 2.2, 2.2, conc)
            beam((s*5, y, cap), (s*4.2, y, top+.8), .7, .7, iron, hard=True)
        beam((-5, y, cap+.4), (5, y, cap+.4), .5, .6, iron)
        if top-cap > 2.5:
            twin((-4.6, y, cap+.6), (4.2, y, top), .9, .3, .3)
    # Foot: the loading station.
    block(-1.4, -51, -27.5, -19.5, 12.4, 5, cream, bevel=.5)
    tier(-1.4, -51, -19.5, -17.6, 12.8, 5.4, 9, 3.2, roof, hard=False)
    block(-7.4, -46, -27.5, -21, 3.2, 8, cream, bevel=.3)
    lights((-9.05, -42.5), (-9.05, -49.5), -24, 1.4, 2, 1.8)
    lantern(-7.4, -42, -21.8, 0)
    lantern(4.8, -50.6, -22.4, 90, .7)
    box(-1.4, -48.4, -21.8, 11, .4, 1.2, iron)
    lights((3.8, -48.5), (-6, -48.5), -20.9, 1, 3, 2.4)
    tier(0, -49, -22, -18.4, 3.4, 3.4, 6, 5, rust)
    slashes(0, -48.35, -18.6, .8, 0, bone, rust)
    # Head house: cream armour, open towards the rift.
    f, x_ = 22, 8.
    pts = [(27, f), (53, f), (53, f+7.4), (47.5, f+12.4), (31, f+12.4), (24.6, f+8.4), (24.6, f+5)]
    slab(-x_, 28, x_, 53, f, tread, .5, dark, iron, holes=[(-3.7, 28, 3.7, 35), (-1.7, 38.5, 1.7, 41.5), (x-1, 28, x+1, e[1])])
    for s in sides:
        for q, c in ((s*x_, cream), (s*(x_-.5), fire)):
            face([(q, y, z) for y, z in pts], c, (s if q == s*x_ else -s, 0, 0))
        rim = pts+[pts[0]]
        for (p, a_), (q, b_) in zip(rim, rim[1:]):
            beam((s*(x_-.2), p, a_), (s*(x_-.2), q, b_), .7, .5, iron if a_ < f+.1 and b_ < f+.1 else cream)
        for c_, d_, w, h in (((33.6, f+3.7, 13.2, 7.4), (47.5, f+3.7, 11, 7.4), (41.1, f+5, 1.8, 4.8), (39.4, f+9.9, 16.6, 5)) if s > 0 else
                              ((40, f+3.7, 26, 7.4), (39.4, f+9.9, 16.6, 5))):
            solid(s*(x_-.25), c_, d_, .5, w, h)
        lights((s*x_, 34 if s > 0 else 51), (s*x_, 51 if s > 0 else 34), f+4.2, 2, 5, 2.4, cols=2, rows=2, dim=.2)
        box(s*(x_+.12), 41, f+2.1, .24, 20, .5, iron)
        with fine():
            for i in range(6):
                box(s*(x_+.1), 31+i*4, f+8.2, .2, .22, 6, cream)
            for i in range(3):
                box(s*(x_+.3), 34+i*5, f+9, .6, 2, 1.6, dark, bevel=.1)
    for (p, a_), (q, b_) in zip(pts[2:], pts[3:6]):       # roof facets
        v = math.hypot(q-p, b_-a_)
        box(0, (p+q)/2, (a_+b_)/2, 2*x_+.6, v+.3, .4, cream if abs(b_-a_) > .1 else roof,
            tilt=-math.degrees(math.atan2(b_-a_, p-q)) if q < p else 90, hard=True)
    wall((x_-.4, 53), (-x_+.4, 53), f, 7.4, cream, fire, [door(-5.4), window(0, 4, 1.6), window(4.8, 2, 1.6, pane=lit, bars=1)], .4)
    box(0, 39.4, f+13, 6, 12, 1, dark, bevel=.2)
    for y in (35, 39.4, 43.8):
        tier(0, y, f+13.5, f+14.6, 2.6, 2.4, 1.8, 1.6, cream, hard=False)
    box(0, 25, f+8.3, 13.6, .5, 1, ochre)
    face([(-6.6, 29.5, f+8.8), (6.6, 29.5, f+8.8), (6.6, 30.4, f+11.6), (-6.6, 30.4, f+11.6)], ember, (0, -1, 0))
    for s in sides:
        box(s*6.2, 26.2, f+7, .5, .5, .7, lamp)
    slashes(0, 53.25, f+9.6, 1.4, 0, iron, None)
    slab(-6.4, 52.98, 6.4, 55.4, f, tread, .25, dark)      # the lookout
    rail([(6.3, 53.3), (6.3, 55.3), (-6.3, 55.3), (-6.3, 53.3)], f, ochre)
    for s in sides:
        beam((s*4, 53, f-2.2), (s*4, 55.2, f-.3), .25, .25, iron)
        with fk.moving('turn', 'x', 0, 42.5, f+4.4, 26*s, work=True):
            lathe_x(s*1.7, 42.5, f+4.4, 2.4, .7, ochre)    # the sheaves: one skip up, one down
        block(s*5.4, 45, f, f+1.7, 2, 3, dark)
        box(s*5.4, 45, f+2, 1.2, 1.8, .6, ochre)
    beam((-5, 42.5, f+4.4), (5, 42.5, f+4.4), .4, .4, dark)
    for s in sides:
        beam((s*3.2, 42.5, f), (s*3.2, 42.5, f+4.6), .5, .8, iron, hard=True)
    rail([(-3.8, 35.1), (3.8, 35.1)], f, ochre)
    rail([(-3.8, 28.2), (-3.8, 35.1)], f, ochre)
    rail([(3.8, 28.2), (3.8, 35.1)], f, ochre)
    rail([(-1.8, 38.4), (1.8, 38.4), (1.8, 41.6), (-1.8, 41.6), (-1.8, 38.4)], f, ochre)
    block(-6.2, 50, f, f+1.1, 2, 3.6, dark)
    with fine():
        box(-6, 50, f+1.2, 1, 3, .1, lit, roll=12)
    rail([(-x_+.4, 28.1), (-3.8, 28.1)], f, ochre)
    rail([(x-1.05, 28.1), (x-1.05, e[1])], f, ochre)
    # The hopper over the lane, and the legs.
    tier(0, 36.5, 9.5, 21.5, 2.6, 2.6, 8, 7, rust)
    box(0, 36.5, 20.6, 8.6, 7.6, .7, iron)
    box(0, 36.5, 14.5, 5.9, 5.4, .4, iron)
    box(0, 36.5, 8.6, 2.2, 2.2, 1.8, dark, hard=True)
    box(0, 36.5, 7.5, 2.7, 2.7, .3, ochre)
    with fine():
        for s in sides:
            box(s*1.5, 36.5, 7.3, .3, .3, .4, lamp)
    for y in (30, 49):
        for s in sides:
            tier(s*6.3, y, -1.5, 21.4, 2.8, 3.4, 1.8, 2.4, conc)
        for z in (7.8, 14.8):
            beam((-6, y, z), (6, y, z), .6, .7, iron)
        twin((-5, y, 15.2), (5, y, 21), .9, .35, .35)
        if y > 40:
            twin((5, y, 8.2), (-5, y, 14.4), .9, .35, .35)
    for s in sides:
        twin((s*6.3, 32, 9), (s*6.3, 47, 20.6), 1.3, .4, .4)
        beam((s*6.3, 31, 8), (s*6.3, 48, 8), .5, .6, iron)
        pipe([(s*8.2, 48, -.4), (s*8.2, 48, 18), (s*8.2, 44, 21.4)], .3, ochre, 8)
    with fine():
        for x in (-10, 10):                               # the lane's height gauge and stripes
            for q in (32.4, 40.6):
                beam((x, q, 0), (x, q, 5.6), .2, .2, ochre)
            beam((x, 32.4, 5.6), (x, 40.6, 5.6), .2, .2, ochre)
    # The stair tower on the ground side: six flights.
    r = 22/6
    fly, low, high = r/math.tan(math.radians(fk.SLOPE)), 42., 42.+r/math.tan(math.radians(fk.SLOPE))
    for i in range(6):
        z, up = i*r, i % 2 == 0
        px = 9.6 if up else 11.6
        stairs(px, low if up else high, z+(fk.FLOOR if i == 0 else 0), z+r, 0 if up else 180, dark, 1.6, ochre, step=tread)
        if i < 5:
            q = high if up else low-1.8
            slab(8.7, q, 12.5, q+1.8, z+r, tread, .2, dark)
            rail([(8.7, q+(1.8 if up else 0)), (12.5, q+(1.8 if up else 0)), (12.5, q+(0 if up else 1.8))], z+r, ochre)
    slab(x_, low-1.8, 12.5, low, 22, tread, .25, dark)
    rail([(x_, low-1.75), (12.45, low-1.75), (12.45, low)], 22, ochre)
    for qx in (8.6, 12.6):
        for qy in (low-1.9, high+1.9):
            beam((qx, qy, -.6), (qx, qy, 23.4), .28, .28, iron, hard=True)
    point('bay', 0, 36.5, turn=90)
    point('door', 9.6, 40, turn=180)
    point('door', 6.1, -51.2, -26, 180)
    for i, (px, py) in enumerate(((-4, 44), (-2, 44), (0, 44), (2, 44))):
        point(f'stock.{i}', px, py)
    point('work.0', -4.6, 50, f, 270)
    point('work.1', 3, 43, 0, 180)
    point('work.2', 7.8, -51.6, -26, 270)
    point('post.0', 0, 54.4, f)
    point('post.1', 9, 34, 0, 90)
    point('capture', 0, 47, f)
    point('roof', 0, 47, f)


def lathe_x(x, y, z, r, w, c, n=20):
    """A wheel whose axle runs along X."""
    pts = [(x+s*w/2, y+q*math.sin(math.tau*i/n), z+q*math.cos(math.tau*i/n)) for s, q in ((-1, r), (1, r), (1, r*.8), (-1, r*.8)) for i in range(n)]
    faces = [(a*n+i, a*n+(i+1) % n, (a+1) % 4*n+(i+1) % n, (a+1) % 4*n+i) for a in range(4) for i in range(n)]
    shape(pts, faces, c)
    with fine():
        for i in range(4):
            a = math.pi*i/4
            beam((x, y-r*.85*math.sin(a), z-r*.85*math.cos(a)), (x, y+r*.85*math.sin(a), z+r*.85*math.cos(a)), w*.4, .2, c, 0)


def sag(x, radius=5000):
    """How far the ground of the planet falls away beside a long flat thing."""
    return -x*x/(2*radius)


@piece('Truss viaduct: a road deck of 112 m over the rift, and a maintenance walk among its girders')
def viaduct():
    bays, long = 8, 112
    b = long/bays
    for i in range(bays):
        x = -long/2+b*(i+.5)
        z = (sag(x-b/2)+sag(x+b/2))/2
        block(x, 0, z-.7, z, b+.02, 14, tar)                                     # carriageway, clear 12 m
        for s in sides:
            block(x, s*9.7, z-.5, z+.18, b+.02, 5.4, slabs)                       # walks
            box(x, s*7.1, z+.1, b, .35, .5, conc)
            box(x, s*12.3, z-.3, b, .3, 1.1, iron)
            for k in sides:
                box(x+k*b*.25, s*5.9, z+.012, b*.42, .16, .02, ochre)
        with fine():
            for k in sides:
                box(x+k*3.5, 0, z+.012, 3, .18, .02, bone)
        if i in (0, bays-1):
            solid(x, 0, -4, b, 26, .1)
    # Barrier between road and walk: low cover, with gaps to step through.
    for i in range(bays):
        x = -long/2+b*(i+.5)
        for s in sides:
            z = sag(x)
            block(x, s*7.15, z, z+1.1, 9.5, .4, conc)
            with fine():
                box(x, s*7.15, z+1.18, 9.5, .5, .12, ochre)
                for k in (-1, 0, 1):
                    box(x+k*3, s*6.93, z+.7, .5, .06, .16, lamp if k == 0 else ochre)
    for s in sides:
        for i in range(bays*2):
            x0 = -long/2+i*7
            for a, c in (((x0, 43), (46, 49)) if x0 == 42 else ((x0, -46), (-43, x0+7)) if x0 == -49 else ((x0, x0+7),)) if s > 0 else ((x0, x0+7),):
                rail([(a, s*12.2), (c, s*12.2)], sag(x0+3.5)+.18, ochre, every=1.75)
        with fine():
            for i in range(28):
                x = -long/2+2+i*4
                face([(x-1.9, s*12.2, sag(x)+.3), (x+1.9, s*12.2, sag(x)+.3), (x+1.9, s*12.2, sag(x)+.8), (x-1.9, s*12.2, sag(x)+.8)], dark, (0, s, 0))
    # Girders below, twin webs.
    for s in sides:
        girder((-long/2, s*8.4, -.9), (long/2, s*8.4, -.9), 7.6, 8, .85, iron, start=0 if s > 0 else 1)
        beam((-long/2, s*11.8, -.7), (long/2, s*11.8, -.7), .35, .7, iron)
        for i in range(17):
            x = -long/2+i*7
            beam((x, s*8.4, -2.6), (x, s*12.1, -.6), .28, .28, iron)
        pipe([(-long/2, s*9.6, -2.2), (long/2, s*9.6, -2.2)], .35, ochre if s > 0 else dark, 8)
        pipe([(-long/2, s*10.5, -2.1), (long/2, s*10.5, -2.1)], .2, dark, 6)
    for i in range(17):
        x = -long/2+i*7
        beam((x, -8.4, -1.1), (x, 8.4, -1.1), .5, .7, iron)
        if i % 2 == 0:
            beam((x, -8.4, -8.5), (x, 8.4, -8.5), .5, .5, iron)
            if i < 16:
                with fine():
                    beam((x, -8.2, -8.5), (x+14, 8.2, -8.5), .25, .25, iron)
                    beam((x, 8.2, -8.5), (x+14, -8.2, -8.5), .25, .25, iron)
    # The maintenance walk, 5.6 m down, with a deck to fight over in the middle.
    w = -5.6
    slab(-49, -1.3, 49, 1.3, w, tread, .25, dark)
    slab(-6, -7.4, 6, -1.3, w, tread, .25, dark)
    slab(-6, 1.3, 6, 7.4, w, tread, .25, dark)
    for s in sides:
        rail([(-31.7 if s > 0 else -49, s*1.25), (-6, s*1.25), (-6, s*7.3), (6, s*7.3), (6, s*1.25), (31.7 if s > 0 else 49, s*1.25)], w, ochre)
        rail([(s*34.8, 1.25), (s*49, 1.25)], w, ochre)
    for i in range(14):
        x = -45.5+i*7
        for s in sides:
            with fine():
                beam((x, s*1.2, w), (x, s*1.2, -.8), .12, .12, dark)
    unit(-3.6, 4.6, w, 2.4, 1.6, 1.8, c=ochre)
    unit(3.4, -4.6, w, 2.4, 1.6, 1.8, c=dark)
    block(0, 5.6, w, w+1.1, 2.2, 1.2, wood)
    # Down to it: a flight along each end of the north walk (a kiosk covers the hatch), then across.
    for s in sides:
        x = s*50
        run = (.1-w)/math.tan(math.radians(fk.SLOPE))
        # outside the walk's railing, on brackets
        stairs(s*(43-run), 14, w, .1, 90*s, dark, 1.8, ochre, step=tread)
        slab(min(s*43, s*46), 12.2, max(s*43, s*46), 15.1, .18, tread, .25, dark)
        rail([(s*43, 15), (s*46, 15), (s*46, 12.4)], .18, ochre)
        lo, hi = sorted((s*(43-run), s*(43-run-3)))
        slab(lo, 1.3, hi, 15.1, w, tread, .25, dark)
        rail([(s*(43-run-3), 1.3), (s*(43-run-3), 15), (s*(43-run), 15)], w, ochre)
        rail([(s*(43-run), 13), (s*(43-run), 1.3)], w, ochre)
        for k in (43, 46):
            beam((s*k, 8.4, -3.6), (s*k, 15, -.1), .3, .3, iron)
        beam((s*(43-run-1.5), 8.4, -8.4), (s*(43-run-1.5), 15, w-.2), .3, .3, iron)
    # Piers.
    for x in (-42, -14, 14, 42):
        deep = -52 if abs(x) < 20 else -44
        tier(x, 0, deep, -10.2, 9, 24, 5, 18.6, conc)
        box(x, 0, -9.7, 6.4, 20, 1.2, conc, bevel=.2, hard=True)
        for s in sides:
            box(x, s*8.4, -8.9, 1.8, 1.6, .7, dark)
            with fine():
                box(x, s*9.6, -20, 5.9, .4, 12, conc)
    for s in sides:                                                                 # abutments
        block(s*56.6, 0, -13, -.75, 5, 25, conc)
        # The portals: two leaning frames, a gate one drives under.
        for k in sides:
            beam((s*54, k*13.1, -1), (s*44, k*13.1, 12.6), 1., 1., iron)
            beam((s*50.4, k*13.1, -1), (s*40.4, k*13.1, 12.6), 1., 1., iron)
            for t in (.25, .5, .75, .95):
                p = Vector((s*54, k*13.1, -1)).lerp(Vector((s*44, k*13.1, 12.6)), t)
                beam(p, p+Vector((-s*3.6, 0, 0)), .5, .4, iron)
            beam((s*30, k*13.1, -1), (s*41.6, k*13.1, 12.2), .6, .6, iron)
            beam((s*20, k*13.1, -.7), (s*30, k*13.1, .2), .5, .5, iron)
            for t in range(3):                                                  # solids of the frame up to a man's reach
                z = .6+t*1.4
                solid(s*(54-(z+1)*10/13.6), k*13.1, z, 1.7, 1, 1.4)
                solid(s*(50.4-(z+1)*10/13.6), k*13.1, z, 1.7, 1, 1.4)
            lantern(s*49.6, k*12.6, 5.4, 0 if k < 0 else 180, .7)
        beam((s*44, -13.6, 12.6), (s*44, 13.6, 12.6), 1.1, 1.3, iron)
        beam((s*40.4, -13.6, 12.6), (s*40.4, 13.6, 12.6), .8, 1, iron)
        with fine():
            for k in range(6):
                y = -10.5+k*4.2
                beam((s*44, y-2.1, 12.6), (s*40.4, y+2.1, 12.6), .3, .3, iron)
        for k in sides:
            twin((s*47, k*12.6, 8.6), (s*44.6, k*7, 12.2), .7, .3, .3)
            box(s*44, k*9, 13.8, .5, .5, 1.1, ember)
        slashes(s*44.62, 0, 12.9, 1.5, 90*s, bone, rust)
    for x in (-28, 0, 28):
        for s in sides:
            z = sag(x)
            beam((x, s*11.9, z), (x, s*11.9, z+5.4), .22, .22, dark)
            beam((x, s*11.9, z+5.3), (x, s*10.3, z+5.7), .16, .16, dark)
            lantern(x, s*10.4, z+5.75, 0 if s < 0 else 180, .1)
    point('capture', 0, 0)
    point('post.0', -47, 9.6, .18, 270)
    point('post.1', 47, 9.6, .18, 90)
    point('post.2', 0, -5, w, 180)
    point('work.0', 2.6, 5.4, w, 0)
    point('door', -44.5, 13.6, .18, 180)
    point('door', 44.5, 13.6, .18, 180)


# ---- work buildings --------------------------------------------------------------------------------

def braces(a, b, z0, z1, n, out=.3, gap=.9, w=.3, first=0):
    """Twin diagonals, n of them, rising by turns along a wall from a to b (outer face on the right)."""
    a, b = Vector((*a, 0)), Vector((*b, 0))
    v = b-a
    m = Vector((v.y, -v.x, 0)).normalized()*out
    for i in range(n):
        p, q = a+v*(i+.12)/n+m, a+v*(i+.88)/n+m
        if (i+first) % 2:
            p, q = q, p
        twin((p.x, p.y, z0), (q.x, q.y, z1), gap, w, w)


def roof_kit(x0, y0, x1, y1, z, seed=1, n=4, tall=True):
    """What stands on a flat roof, and is cover there: units, a tank, ducts, a mast."""
    rng = random.Random(seed)
    for i in range(n):
        x, y = rng.uniform(x0+1.4, x1-1.4), rng.uniform(y0+1.2, y1-1.2)
        k = i % 3
        if k == 0:
            unit(x, y, z, 2, 1.5, 1.2, rng.choice((0, 90)))
        elif k == 1:
            box(x, y, z+.55, 1.1, 1.1, 1.1, dark, hard=True)
            lathe(x, y, [(.62, z+1.1), (.62, z+1.3), (.2, z+1.7)], dark, 10, False)
        else:
            lathe(x, y, [(.95, z+.3), (.95, z+2), (.5, z+2.4), (0, z+2.5)], cream, 12, hard=True)
            box(x, y, z+.15, 1.6, 1.6, .3, dark)
    if tall:
        mast(x1-.7, y0+.7, z, 5)


def bench_(x, y, z, w=3., turn=0, seed=1):
    """A work bench with a vice and what lies about on it."""
    rng = random.Random(seed)
    r = fk._turned(turn)
    box(x, y, z+.88, w, 1, .1, wood, turn)
    solid(x, y, z+.47, w, 1, .94, turn)
    for s in sides:
        q = Vector((x, y, 0))+r @ Vector((s*(w/2-.2), 0, 0))
        box(q.x, q.y, z+.42, .14, .9, .84, dark, turn)
    with fine():
        box(x, y, z+.25, w-.4, .8, .06, wood, turn)
        for i in range(4):
            q = Vector((x, y, 0))+r @ Vector((rng.uniform(-.42, .42)*w, rng.uniform(-.3, .3), 0))
            box(q.x, q.y, z+1.03, rng.uniform(.2, .5), rng.uniform(.15, .35), rng.uniform(.1, .3), rng.choice((iron, dark, ochre, wood)), turn+rng.uniform(-30, 30))


def shelf(x, y, z, w=3.6, turn=0, h=2.6, seed=1):
    """Shelves full of patterns, sacks and boxes: full cover."""
    rng = random.Random(seed)
    r = fk._turned(turn)
    solid(x, y, z+h/2, w, .9, h, turn)
    for s in sides:
        q = Vector((x, y, 0))+r @ Vector((s*(w/2-.05), 0, 0))
        box(q.x, q.y, z+h/2, .1, .9, h, dark, turn)
    for i in range(4):
        box(x, y, z+.12+i*(h-.2)/3, w, .9, .07, dark, turn)
        if i < 3:
            for j in range(4):
                b = rng.uniform(.4, .62)
                q = Vector((x, y, 0))+r @ Vector(((j-1.5)*w/4.3, rng.uniform(-.1, .1), 0))
                with (fine() if j % 2 else contextlib.nullcontext()):
                    box(q.x, q.y, z+.16+i*(h-.2)/3+b/2, rng.uniform(.5, .78), .7, b, rng.choice((wood, wood, rust, iron, sail2, ochre)), turn)


@piece('Pattern shop: a sawtooth hall with a truck door, two floors behind it and a roof to hold')
def shop():
    footing(-12, -10, 12, 10, conc, slabs)
    h = 6.4
    wall((12, 9.8), (-12, 9.8), 0, h, red, pale, [bay(4.5, shutter=dark), door(-4), window(-8.4, 3, 1.5, pane=lit, bars=2)])
    wall((11.8, -3.6), (11.8, 10), 0, h, red, pale, [door(3.6), window(-2.6, 4, 1.4)])
    wall((-11.8, 10), (-11.8, -3.6), 0, h, red, pale, [window(-2, 3, 1.4), window(3, 3, 1.4, pane=lit, bars=2)])
    ribs((11.8, 9.8), (-11.8, 9.8), 3, h, 1.5, skip=[(.6, 6), (12.6, 20)], out=.1+.2)
    skirt(-12, -4, 12, 10, .9, gaps=[('n', -7.8, -1.2), ('n', 3, 5), ('e', 5.6, 8)])
    saw(-12, 12, -4, 10, h, 3, 3.4)
    braces((12, -4), (12, 10), .2, h, 2)
    braces((-12, 10), (-12, -4), .2, h, 2)
    girder((-11.6, 3, h-.1), (11.6, 3, h-.1), .9, 9, .24, dark)
    # Behind: stores below, the drawing room above, a flat roof.
    wall((-12, -9.8), (12, -9.8), 0, 8.4, cream, pale, [door(6.5), window(-1, 2.4, 1.2, pane=lit, bars=1), raised(window(-7, 3, 1.4), 4), raised(window(0, 3, 1.4), 4), raised(window(7, 3, 1.4), 4)])
    wall((11.8, -10), (11.8, -3.6), 0, 8.4, cream, pale, [raised(window(0, 2.4, 1.4), 4)])
    wall((-11.8, -3.6), (-11.8, -10), 0, 8.4, cream, pale, [raised(window(0, 2.4, 1.4), 4)])
    wall((11.6, -3.8), (-11.6, -3.8), 0, 8.4, cream, pale, [door(-7.6), door(2, 2.2), raised(window(-6, 4, 1.4), 4), raised(door(1.5), 4)])
    slab(-11.6, -9.6, 11.6, -4, 4, wood, .3, pale, holes=[(-10.4, -9.6, -4.4, -7.9)])
    slab(-12, -10, 12, -3.6, 8.4, slabs, .4, pale, holes=[(-10.7, -7.7, -4.2, -5.9)])
    stairs(-4.4, -8.75, fk.FLOOR, 4, 270, dark, hand=ochre, step=wood)
    stairs(-4.1, -6.8, 4, 8.4, 270, dark, hand=ochre, step=tread)
    rail([(-10.3, -7.85), (-4.35, -7.85), (-4.35, -9.5)], 4, ochre)
    rail([(-10.6, -7.8), (-4.1, -7.8), (-4.1, -5.8), (-10.6, -5.8)], 8.4, ochre)
    parapet(-12, -10, 12, -3.6, 8.4, cream, cap=iron, gaps=[('n', -12, 12)])
    slab(-3.4, -3.6, .6, -1.6, 4, tread, .2, dark)      # a balcony over the shop floor
    rail([(-3.35, -3.5), (-3.35, -1.65), (.55, -1.65), (.55, -3.5)], 4, ochre)
    for x in (-3.2, .4):
        beam((x, -1.8, 0), (x, -1.8, 3.8), .16, .16, dark, hard=True)
    unit(4, -7, 8.4)
    unit(8.6, -8.4, 8.4, turn=90)
    chimney(10.6, -5, 8.4, 14, .5, rust, 2)
    bench_(7.6, 3, .08, 3.4, 90)
    bench_(2.6, 5.4, .08, 3)
    bench_(5, -.6, .08, 3, seed=3)
    shelf(-10.9, 1.4, .08, 4, 90)
    shelf(-7.6, -2.9, .08, 3.6, 0, seed=5)
    shelf(4.5, -9.1, 4, 3.6, 0, 2.2, seed=6)
    bench_(5.4, -6.4, 4, 3.6, seed=7)
    bench_(9.6, -7.4, .08, 3, 90, seed=8)
    crate(-1, -8.8, .08, 1.3)
    crate(.5, -9, .08, 1)
    pipe([(12.35, 8.9, -.3), (12.35, 8.9, 5.6), (12.35, -9, 5.6), (12.35, -9, 9)], .22, ochre, 7)
    pipe([(-12.35, -9, -.3), (-12.35, -9, 7.2), (-12.35, -4.4, 7.2)], .3, dark, 7)
    lantern(1.6, 10, 3.6)
    lantern(7.2, 10, 3.6)
    lantern(-7.9, -10, 3.4, 180)
    lantern(12, 7, 3.4, 90)
    slashes(-4.5, 10.05, 6.05, .6, 0, bone)
    letters('PATTERN SHOP', 7.4, 10.05, 5.2, .9, 0, bone)
    place(lambda: lathebed(False), 0, .8, .08, 90)
    hammering(10.3, .6, .08, 90, 38)
    place(drill, 9.8, -2.7, .08)
    glow(5.6, (-6, 2), (6, 2), (0, 6.5), drop=.6)
    glow(3.7, (-7, -6), (6, -7), drop=.3)
    glow(8, (-7, -5), (4, -8), drop=.4)
    point('bay', -4.5, 6)
    point('door', 4, 10.8)
    point('door', 12.8, 6.8, turn=90)
    point('door', 6.5, -10.8, turn=180)
    for i, p in enumerate(((-9, 6.8), (-9, 5.2), (-7.4, -1), (-5.8, -1))):
        point(f'stock.{i}', *p)
    point('work.0', 6.3, 3, 0, 90)
    point('work.1', 2.6, 4.3, 0, 0)
    point('work.2', 5.4, -5.5, 4, 180)
    point('post.0', 9.6, 11, 0, 0)
    point('post.1', 0, -5, 8.4, 0)
    point('capture', 2.4, 1.8)
    point('roof', 1, -6, 8.4)


@piece('Pattern loft: a workshop below, a drawing floor above, a roof yard and an outside stair')
def loft():
    footing(-10, -8, 10, 8, conc, slabs)
    wall((10, 7.8), (-10, 7.8), 0, 5, conc, pale, [bay(-4.5, 5.2, 4.65), door(4), window(7.6, 2.4, 1.2, pane=lit, bars=1)])
    wall((9.8, -8), (9.8, 8), 0, 5, conc, pale, [window(-3, 3, 1.3)])
    wall((-9.8, 8), (-9.8, -8), 0, 5, conc, pale, [door(3), window(-3, 3, 1.3)])
    wall((-10, -7.8), (10, -7.8), 0, 5, conc, pale, [door(-6), window(1, 3, 1.3, pane=lit, bars=2), window(6, 3, 1.3)])
    slab(-10.3, -8.3, 10.3, 8.3, 5.2, wood, .4, pale, iron, holes=[(-1.9, -7.4, 5.9, -5.5)])
    z = 5.2
    wall((10, 7.8), (-10, 7.8), z, 3.8, red, pale, [window(-6, 4, 1.7, .9), window(0, 4, 1.7, .9, pane=lit, bars=3), window(6, 4, 1.7, .9)])
    wall((9.8, -8), (9.8, 8), z, 3.8, red, pale, [door(-5), window(2, 4, 1.7, .9)])
    wall((-9.8, 8), (-9.8, -8), z, 3.8, red, pale, [window(-3, 4, 1.7, .9), window(3, 4, 1.7, .9, pane=lit, bars=3)])
    wall((-10, -7.8), (10, -7.8), z, 3.8, red, pale, [window(-6, 4, 1.7, .9, pane=lit, bars=3), window(6, 4, 1.7, .9)])
    ribs((10, 8), (-10, 8), z, 9, 4)
    ribs((-10, -8), (10, -8), z, 9, 4)
    slab(-10.4, -8.4, 10.4, 8.4, 9.4, slabs, .4, pale, iron)
    parapet(-10.4, -8.4, 10.4, 8.4, 9.4, cream, cap=iron, gaps=[('e', 3.4, 5.6)])
    stairs(-1.7, -6.45, fk.FLOOR, z, 90, dark, hand=ochre, step=wood)
    rail([(5.85, -5.45), (-1.95, -5.45), (-1.95, -7.5)], z, ochre)
    # Outside: from the yard to the drawing floor, and from there to the roof.
    slab(10, -6, 13.6, -3.6, z, tread, .2, dark)
    slab(10.4, 3.4, 13.6, 5.6, 9.4, tread, .2, dark)
    q = stairs(12.6, -3.6, z, 9.4, 0, dark, hand=ochre, step=tread, slope=31.)
    rail([(11.7, 3.5), (10.5, 3.5)], 9.4, ochre)
    rail([(10.5, 5.55), (13.5, 5.55), (13.5, 3.5)], 9.4, ochre)
    run = z/math.tan(math.radians(fk.SLOPE))
    stairs(12.6, -6-run, 0, z, 0, dark, hand=ochre, step=tread)
    rail([(13.55, -6), (13.55, -3.6)], z, ochre)
    rail([(10.1, -6), (11.7, -6)], z, ochre)
    rail([(11.7, -3.65), (10.1, -3.65)], z, ochre)
    for x, y in ((13.4, -5.8), (13.4, 5.4), (13.4, 3.6)):
        beam((x, y, -.6), (x, y, z-.2 if y < 0 else 9.2), .2, .2, iron, hard=True)
    twin((13.4, 3.6, .4), (13.4, -3.6, 5), .7, .2, .2)
    braces((-10, 8), (-10, -8), .3, 5, 2)
    bench_(-4, 2, .08, 3.6)
    bench_(-7.6, -5.8, .08, 3, seed=2)
    shelf(6.6, -3.4, .08, 4, 90, seed=3)
    shelf(-1, 5.8, .08, 3, 90, seed=4)
    bench_(-5, 3, z, 4, seed=5)
    bench_(-5, -2, z, 4, seed=6)
    bench_(4, 4.6, z, 4, seed=7)
    shelf(6.4, -1.4, z, 3.6, 90, 2.2, seed=8)
    roof_kit(-9, -7, 5, 6, 9.4, 3, 4)
    box(-4, 3, 11.2, 4.6, 3, .14, sail, tilt=9)            # a canvas over the roof yard
    for x in (-6.2, -1.8):
        for y in (1.6, 4.4):
            with fine():
                beam((x, y, 9.4), (x, y, 11+(y-3)*.16), .08, .08, dark)
    lantern(-4, 8, 3.6)
    lantern(-1.2, 8, 3.6)
    lantern(-6, -8, 3.4, 180)
    slashes(9, 8.1, 8, .5)
    letters('LOFT', -8.6, 8.05, 3.9, .8, 0, rust)
    place(lambda: lathebed(False), -8.6, 3.4, .08, 90)
    hammering(2.4, -3.2, .08, 0, 36)
    glow(4.8, (-5, 0), (5, 1), (4, -6.5), drop=.4)
    glow(9, (-5, -3), (-5, 4), (5, 2), drop=.6)
    point('bay', 4.5, 4.6)
    point('door', -4, 8.8)
    point('door', -10.8, -3, turn=270)
    point('door', -6, -8.8, turn=180)
    point('door', 12.6, -14.2, turn=180)
    point('stock.0', 8, 5)
    point('stock.1', 8, 3.2)
    point('work.0', -4, .9, 0, 0)
    point('work.1', -5, 1.9, z, 0)
    point('work.2', 4, 3.5, z, 0)
    point('post.0', -2.6, 9)
    point('capture', 1, 0)
    point('roof', 6, 2, 9.4)


@piece('Warehouse: a dock for trucks, stacked goods, an office over the stock')
def store():
    footing(-10, -8, 10, 8, conc, slabs)
    h = 6.6
    wall((10, 7.8), (-10, 7.8), 0, h, cream, pale, [bay(-4.5, shutter=rust), door(3.6), window(7, 2.6, 1.3, pane=lit, bars=1)])
    wall((9.8, -8), (9.8, 8), 0, h, cream, pale, [door(-5.6), raised(window(3, 4, 1.4), 3)])
    wall((-9.8, 8), (-9.8, -8), 0, h, cream, pale, [raised(window(-3, 4, 1.4), 3), raised(window(4.6, 3, 1.3), 3.4)])
    wall((-10, -7.8), (10, -7.8), 0, h, cream, pale, [door(2), raised(window(-6, 3, 1.3), 3.4)])
    ribs((10, 8), (-10, 8), .9, h, 2.5, cream, skip=[(1.4, 9), (12, 15)])
    skirt(-10, -8, 10, 8, .9, gaps=[('n', 1.2, 7.8), ('n', -4.8, -2.4), ('e', -6.8, -4.4), ('s', .8, 3.2)])
    a = math.degrees(math.atan2(2.6, 10.3))
    for s in sides:                                          # a low gable one can walk on
        box(s*5.15, 0, h+1.45, 10.75, 17, .26, roof, roll=s*a)
        solid(s*5.15, 0, h+1.45, 10.75, 17, .26, roll=s*a)
        with fine():
            for j in range(9):
                box(s*5.15, -8.4+j*2.1, h+1.62, 10.7, .1, .12, roof, roll=s*a)
        for y in sides:
            box(s*5.15, y*8.5, h+1.4, 10.8, .16, .5, iron, roll=s*a)
            for q in sides:
                face([(0, y*7.8+q*.2, h), (s*10, y*7.8+q*.2, h), (0, y*7.8+q*.2, h+2.6)], red if q == y else pale, (0, q, 0))
            solid(s*3, y*7.8, h+.7, 6, .4, 1.4)
    box(0, 0, h+3, 2.4, 11, .9, roof)
    for s in sides:
        face([(s*1.22, -5, h+2.8), (s*1.22, 5, h+2.8), (s*1.22, 5, h+3.3), (s*1.22, -5, h+3.3)], lit, (s, 0, 0))
    girder((-9.6, 0, h-.1), (9.6, 0, h-.1), .8, 8, .22, dark)
    g = 3.4
    slab(-9.6, -7.6, -3.6, 1.4, g, tread, .2, dark)            # the clerk's floor
    stairs(-8.6, 1.42+(g-.08)/math.tan(math.radians(fk.SLOPE)), fk.FLOOR, g, 180, dark, hand=ochre, step=tread)
    rail([(-7.7, 1.35), (-3.65, 1.35), (-3.65, -7.5)], g, ochre)
    for y in (-7, -2.8, 1.2):
        beam((-3.75, y, 0), (-3.75, y, g-.2), .2, .2, dark, hard=True)
    bench_(-6.4, -6.4, g, 3, seed=2)
    shelf(-9, -3.4, g, 3.6, 90, 2, seed=3)
    for i, (x, y, t) in enumerate(((3.4, -3, 90), (7, -1.4, 90), (-6.6, -3.4, 0))):
        shelf(x, y, .08, 4.2, t, 3 if i < 2 else 2.6, seed=10+i)
    for i, (x, y, s) in enumerate(((-1.2, -6, 1.5), (-.9, -4.4, 1.2), (-1.2, -6, 1.2), (8.6, 4, 1.4), (8.7, 5.6, 1.1))):
        crate(x, y, .08+(1.5 if i == 2 else 0), s, (wood, rust, wood, wood, ochre)[i], i*7)
    braces((10, -8), (10, 8), .3, 3.2, 2, .3, .7, .24)
    lantern(-1.7, 8, 3.6)
    lantern(-5.4, 8, 3.6)
    lantern(10, -4.2, 3.4, 90)
    lantern(3.2, -8, 3.4, 180)
    q = stairs(11.4, -3.4, 0, h+.2, 0, dark, hand=ochre, step=tread)
    slab(9.9, q[1], 12.3, q[1]+1.7, h+.2, tread, .2, dark)
    rail([(12.25, q[1]), (12.25, q[1]+1.65), (10.1, q[1]+1.65)], h+.2, ochre)
    beam((12.1, q[1]+1.5, -.6), (12.1, q[1]+1.5, h), .2, .2, dark, hard=True)
    shelf(.2, -2.6, .08, 3.2, 0, 2.6, seed=14)
    letters('DEPOT', 4.5, 8.05, 6, .8, 0, rust)
    slashes(-7, 8.08, 5.4, .55, 0, bone, rust)
    place(crates, .4, 6, .08)
    glow(6, (4.5, 3), (6, -5), (-6.6, 4.4), drop=.7)
    glow(3.2, (-6.4, -3.4), drop=.2)
    point('bay', 4.5, 4.4)
    point('door', -3.6, 8.8)
    point('door', 10.8, -5.6, turn=90)
    point('door', 2, -8.8, turn=180)
    for i, p in enumerate(((8.4, 1.6), (5.2, -5.6), (6.8, -5.6), (.8, 1), (.8, -1))):
        point(f'stock.{i}', *p)
    point('work.0', -6.4, -5.3, g, 180)
    point('work.1', 1, 3, 0, 0)
    point('post.0', -7, 9)
    point('post.1', -4.4, -1, g, 90)
    point('capture', 2.4, 1.8)
    point('roof', 3, 0, h+2)


@piece('Rolling mill: a sawtooth hall of 72 m, three stands on a roller line, two cranes, offices and a gallery')
def mill():
    footing(-36, -16, 36, 16, conc, slabs)
    h, x0 = 9.2, -28
    bays, doors = (-20, 12), (24,)
    wall((36, 15.8), (-36, 15.8), 0, h, red, soot,
         [bay(-20, 6.4, 5.4, shutter=dark), bay(12, 6.4, 5.4, shutter=dark), door(-4, 2, 2.7), door(32)]+
         [raised(window(x, 5, 2, pane=lit, bars=2), 5) for x in (-28, -8, 0, 24)], .4)
    wall((-36, -15.8), (36, -15.8), 0, h, red, soot,
         [bay(22, 6.4, 5.4, shutter=dark), door(-4, 2, 2.7), door(-32)]+[raised(window(x, 5, 2, pane=lit, bars=2), 5) for x in (-20, -10, 2, 12, 31)], .4)
    wall((35.8, -16), (35.8, 16), 0, h, red, soot, [door(-9, 2.4, 2.8), raised(window(0, 6, 2, pane=lit, bars=5), 5)], .4)
    wall((-35.8, 16), (-35.8, -16), 0, h, cream, pale, [door(8), window(-8, 3, 1.4), raised(window(-8, 3, 1.4), 4.2), raised(window(0, 3, 1.4), 4.2), raised(window(8, 3, 1.4), 4.2)], .4)
    ribs((36, 16), (-28, 16), 1.2, h, 4, skip=[(12, 20), (44, 52)])
    ribs((-28, -16), (36, -16), 1.2, h, 4, skip=[(46, 54)])
    ribs((36, -16), (36, 16), 1.2, h, 4)
    skirt(-36, -16, 36, 16, 1.2, gaps=[('n', 16.2, 23.8), ('n', -15.8, -8.2), ('n', 2.8, 5.2), ('n', -33.2, -30.8), ('s', 18.2, 25.8), ('s', -5.2, -2.8),
                                       ('s', -33.2, -30.8), ('e', -10.6, -7.4), ('w', -9.2, -6.8)])
    saw(x0, 36, -16, 16, h, 8, 4, seam=8, bar_=4)
    for x in range(-28, 37, 8):                              # columns and trusses under each valley
        for s in sides:
            if not (x == 20 and s > 0) and not (x == -12 and s > 0) and not (x == 20 and s < 0):
                beam((x, s*15.3, 0), (x, s*15.3, h-.2), .45, .45, dark)
                solid(x, s*15.2, 2, .5, .6, 4)
        if x < 36:
            girder((x+.3, -15.4, h-.35), (x+.3, 15.4, h-.35), 1.1, 6, .24, dark, webs=(0,))
    braces((36, -6), (36, 16), .3, h-.6, 3, .35, 1.1, .32)
    for a, b in ((36, 26), (6, -4), (-20, -28)):
        braces((a, 16), (b, 16), .3 if a != 36 else .3, h-.4, 1, .35, 1.1, .32, first=a == 6)
    for a, b in ((-28, -20), (-16, -6), (4, 14)):
        braces((a, -16), (b, -16), .3, h-.4, 1, .35, 1.1, .32)
    # Crane rails and two cranes.
    for s in sides:
        beam((x0+.5, s*14.4, 7), (35.4, s*14.4, 7), .4, .5, ochre)
    for x, y in ((-10, 5), (26, -4)):
        for q in (0, 1.7):
            beam((x+q, -14.3, 7.6), (x+q, 14.3, 7.6), .35, .7, ochre)
        box(x+.85, y, 8.1, 2.4, 2, .6, dark)
        with fine():
            bar((x+.85, y, 7.8), (x+.85, y, 5.2), .05, ink, 4)
            box(x+.85, y, 5, .5, .5, .5, ochre)
            box(x+.85, y, 4.6, .16, .5, .4, dark)
        box(x+.85, -13, 6.7, 1.8, 1.8, 1.3, cream)
    # The line: rollers, red-hot plate, three stands.
    y = 1.5
    for a, b in ((-22, -9.6), (-7.6, 3), (5, 15), (17, 31)):
        for s in sides:
            box((a+b)/2, y+s*1.35, .5, b-a, .3, .84, dark)
        solid((a+b)/2, y, .46, b-a, 3, .92)
        with fine():
            for i in range(int((b-a)/2)):
                bar((a+1+i*2, y-1.3, .72), (a+1+i*2, y+1.3, .72), .2, ochre if i % 3 == 0 else dark, 5)
        box((a+b)/2, y, .4, b-a, 2.4, .1, ink)
    box(-3, y, .97, 8, 1.7, .14, rust)
    box(10, y, .96, 8.6, 1.7, .1, rust)
    with fk.stocked('work', 1):                                  # the plate is hot while the mill has work
        box(-3, y, .98, 8.02, 1.72, .14, hot)
        box(10, y, .97, 8.62, 1.72, .1, ember)
        box(-22.42, y, 1.5, .1, 2.8, 1.4, hot)
    with fk.moving('step', 'x', 2, 0, 0, 60, work=True):         # and runs through the stands, scale on it
        for a, n, z in ((-6.7, 3, 1.055), (6., 3, 1.025)):
            for i in range(n):
                box(a+i*2, y+.2*(i % 2), z, .3, 1.3, .012, soot)
                box(a+.8+i*2, y-.3, z, .16, .7, .012, dark)
    box(22.4, y, .95, 6, 1.7, .08, rust)
    for i, x in enumerate((-8.6, 4, 16)):
        for s in sides:
            block(x, y+s*2.1, 0, 4.4, 2, 1.1, iron)
            box(x, y+s*2.1, 4.7, 1.4, .9, .6, dark)
            lathe(x, y+s*2.1, [(.35, 5), (.35, 5.8)], ochre, 10, False)
        block(x, y, 3.3, 4.4, 1.7, 3.2, iron)
        for z, r in ((.72, .28), (1.32, .28), (2.1, .34), (2.8, .28)):
            if z not in (1.32, 2.1):
                bar((x, y-1.6, z), (x, y+1.6, z), r, dark, 10)
                continue
            with fk.moving('turn', 'y', x, 0, z, -120 if z < 2 else 100, work=True):
                bar((x, y-1.6, z), (x, y+1.6, z), r, dark, 12)
                for a in (0, 90):                                # keys that show it turns
                    box(x, y, z, .09, 3.1, 2*r+.03, iron, roll=a)
        block(x, y-4.6, 0, 1.9, 2.4, 2.6, cream)                 # its motor
        with fk.moving('turn', 'y', x, 0, 1.2, -120, work=True):  # and the flywheel between them
            bar((x, y-3.3, 1.2), (x, y-2.6, 1.2), .25, ochre, 8)
            fk.sk.tube([(x, y-3.1, 1.2), (x, y-2.86, 1.2)], .92, rust, 18)
            for a in (0, 60, 120):
                box(x, y-2.98, 1.2, .16, .3, 1.7, ochre, roll=a)
        with fine():
            for j in range(5):
                box(x, y-5.7+j*.45, 1.95, 2, .12, .14, dark)
        box(x+1.02, y+2.1, 2.6, .06, .5, .5, lit)
    block(-25, y, 0, 4.6, 5, 6.4, soot)                          # the reheating furnace at its head
    box(-22.46, y, 1.5, .1, 2.8, 1.4, ink)
    box(-22.4, y, 2.5, .3, 3.6, .4, iron)
    for q in (-1.6, 1.6):
        lathe(-25, y+q, [(.8, 4.6), (.7, h+1)], rust, 10, False)
    for x, q in ((29, -8), (29, -10.4), (31.6, -9.2), (-14, -9), (-11, -9)):       # coils
        coil(x, q, .08, 1.05, 1.7)
    for x, q, n in ((-17, 11.5, 3), (3, 11.8, 2), (27, 11, 4)):
        for i in range(n):
            box(x, q, .28+i*.36, 5.4-i*.3, 2, .3, (rust, dark)[i % 2])
        solid(x, q, .08+n*.18, 5.4, 2, n*.36+.1)
    # Offices at the west end, a gallery along the back, a way up to the roof.
    wall((x0, -15.6), (x0, 15.6), 0, h, cream, pale, [door(-9), door(9, 2.4), raised(door(-13), 4.2), raised(window(-4, 5, 1.6), 4.2), raised(window(5, 5, 1.6, pane=lit, bars=3), 4.2)], .3)
    slab(-35.6, -15.6, x0-.15, 15.6, 4.2, wood, .3, pale, holes=[(-30.3, 1.4, -28.4, 7.7)])
    slab(-36, -16, x0+.2, 16, h, slabs, .4, pale, iron, holes=[(-32.8, 1, -30.9, 8.6)])
    stairs(-29.35, 7.6, fk.FLOOR, 4.2, 180, dark, hand=ochre, step=wood)
    stairs(-31.85, 8.55, 4.2, h, 180, dark, hand=ochre, step=tread)
    rail([(-30.35, 1.5), (-30.35, 7.75), (-28.4, 7.75)], 4.2, ochre)
    rail([(-30.8, 1), (-30.8, 8.7), (-32.9, 8.7), (-32.9, 1)], h, ochre)
    parapet(-36, -16, x0+.2, 16, h, cream, cap=iron, gaps=[('e', -16, 16)])
    wall((-35.6, -6), (x0-.2, -6), 4.2, 4.6, pale, pale, [door(2)], .25)
    wall((-35.6, -6), (x0-.2, -6), 0, 3.9, pale, pale, [door(-2)], .25)
    for i, (x, q) in enumerate(((-33, 12), (-31, -10), (-33.6, -2))):
        bench_(x, q, 4.2, 3, 90*(i % 2), seed=20+i)
    shelf(-35, 5, 4.2, 4, 90, 2.4, seed=30)
    shelf(-35, 2, .08, 4, 90, 2.4, seed=31)
    bench_(-32, 12.6, .08, 4, seed=33)
    slab(x0+.15, -15.6, 14, -13.2, 4.2, tread, .2, dark)
    stairs(14.02+4.12/math.tan(math.radians(fk.SLOPE)), -14.4, fk.FLOOR, 4.2, 270, dark, hand=ochre, step=tread)
    rail([(x0+.2, -13.25), (14, -13.25)], 4.2, ochre)
    for x in range(-24, 15, 8):
        beam((x+3, -13.4, 0), (x+3, -13.4, 4), .2, .2, dark, hard=True)
    roof_kit(-35, -15, -29, 0, h, 5, 3)
    for x in (-34, -30.6):
        chimney(x, 13.4, h, h+9, .6, rust, 3)
    pipe([(36.7, -14, -.3), (36.7, -14, 8.2), (36.7, 14, 8.2), (36.7, 14, -.3)], .35, ochre, 8)
    pipe([(-18, -16.8, -.3), (-18, -16.8, 7.8), (12, -16.8, 7.8), (12, -16.8, -.3)], .3, ochre, 8)
    pipe([(-18, -16.6, 7), (12, -16.6, 7)], .18, dark, 6)
    for x, q, t in ((16.2, 16, 0), (-8, 16, 0), (2.4, 16, 0), (-33.6, 16, 0), (-2.4, -16, 180), (18, -16, 180), (36, -7.2, 90)):
        lantern(x, q, 3.8 if abs(x) not in (16.2, 8) else 6, t)
    letters('ROLLING MILL', -2, 16.05, 8.2, 1.3, 0, bone)
    slashes(-32, 16.05, 7.4, 1, 0, bone, rust)
    place(lambda: lathebed(False), 0, -9.2, .08)
    place(lambda: lathebed(False), 6, -9.2, .08)
    hammering(-22, -9.6, .08, 0, 40)
    for x in (-20, -4, 12, 28):
        glow(8, (x, 8), (x, -7), w=3.4, drop=1)
    glow(3.9, (-32, 11), (-32, -11), (-32.4, -3), drop=.35)
    glow(8.8, (-32, 11), (-32, -11), (-32, -2), drop=.5)
    for i, x in enumerate((20, -12)):
        point('bay', x, 11.6 if i == 0 else 12)
    point('bay', 22, -11.6, turn=180)
    for x, q, t in ((4, 17, 0), (-32, 17, 0), (-4, -17, 180), (-32, -17, 180), (37, -9, 90), (-37, -8, 270)):
        point('door', x, q, turn=t)
    for i, p in enumerate(((23, 9), (23, 7.4), (-15, 8.6), (-13.4, 8.6), (24.6, -9), (24.6, -11))):
        point(f'stock.{i}', *p)
    for i, (x, q, z, t) in enumerate(((-6.6, 4.4, 0, 180), (6, 4.4, 0, 180), (18, 4.4, 0, 180), (-33, 10.6, 4.2, 0), (-20.6, 4.4, 0, 180))):
        point(f'work.{i}', x, q, z, t)
    for i, (x, q, z, t) in enumerate(((8, 17.4, 0, 0), (-24, 17.4, 0, 0), (0, -14.4, 4.2, 0), (-32, -10, h, 0))):
        point(f'post.{i}', x, q, z, t)
    point('capture', 0, 7)
    point('roof', -29.4, 4, h)


def coil(x, y, z, r, w, c=dark, turn=0, hard=True):
    """A coil of strip, lying on its side, its axle along Y (turn 0)."""
    d = fk._turned(turn) @ Vector((0, w/2, 0))
    p = Vector((x, y, z+r))
    fk.sk.tube([p-d, p+d], r, c, 11)
    for s in sides:
        fk.sk.tube([p+d*s, p+d*s*1.01], r*.42, ink, 7)
    with fine():
        for s in (-.5, .5):
            fk.sk.tube([p+d*(s-.06), p+d*(s+.06)], r*1.03, ochre, 11)
    if hard:
        solid(x, y, z+r, 2*r*.92, w, 2*r, turn)


@piece('Weigh house: a truck scale under a red frame, clerks above, a bridge over the lane')
def weigh():
    footing(-12, -9, 12, -1, conc, slabs)
    z = 4.2
    wall((12, -1.2), (-12, -1.2), 0, 8.4, cream, pale, [door(0), window(-5, 4, 1.4), window(6, 4, 1.4, pane=lit, bars=2), raised(window(-6, 4, 1.6, 1.), z), raised(window(6, 4, 1.6, 1.), z), raised(door(0), z)])
    wall((-12, -8.8), (12, -8.8), 0, 8.4, cream, pale, [door(-8), window(0, 2.4, 1.2, pane=lit, bars=1), raised(window(-5, 3, 1.4), z), raised(window(5, 3, 1.4), z)])
    wall((11.8, -9), (11.8, -1), 0, 8.4, cream, pale, [door(-1.4), raised(window(0, 3, 1.4), z)])
    wall((-11.8, -1), (-11.8, -9), 0, 8.4, cream, pale, [window(0, 3, 1.4), raised(window(0, 3, 1.4), z)])
    skirt(-12, -9, 12, -1, .9, c=red, gaps=[('n', -1.2, 1.2), ('s', -9.2, -6.8), ('e', -7.6, -5.2)])
    slab(-11.6, -8.6, 11.6, -1.4, z, wood, .3, pale, holes=[(1.6, -8.6, 8, -6.7)])
    slab(-12.2, -9.2, 12.2, -.8, 8.4, slabs, .4, pale, iron, holes=[(1.2, -6.5, 8, -4.6)])
    stairs(1.8, -7.65, fk.FLOOR, z, 90, dark, hand=ochre, step=wood)
    stairs(1.6, -5.55, z, 8.4, 90, dark, hand=ochre, step=tread)
    rail([(8, -6.65), (1.65, -6.65), (1.65, -8.5)], z, ochre)
    rail([(8, -6.6), (1.1, -6.6), (1.1, -4.5), (8, -4.5)], 8.4, ochre)
    parapet(-12.2, -9.2, 12.2, -.8, 8.4, cream, cap=iron, gaps=[('n', -6.4, 6.4)])
    # The scale and the frame over it: a roof at the height of the house's.
    slab(-6.4, .2, 6.4, 7.8, .1, tread, .5, dark, ochre)
    with fine():
        for i in range(16):
            for q in (.45, 7.55):
                box(-6+i*.8, q, .115, .5, .4, .02, ochre)
    for x in (-7.4, 7.4):
        for y in (-.4, 8.6):
            if y > 0:
                beam((x, y, -.8), (x, y, 7.9), .6, .6, iron)
                solid(x, y, 2.5, .6, .6, 5)
                block(x, y, -1, .7, 1.2, 1.2, conc)
        beam((x, -.8, 7.6), (x, 9.2, 7.6), .5, .7, iron)
    for q in (.2, 8.6):
        girder((-7.4, q, 8.1), (7.4, q, 8.1), 1.3, 7, .34)
    twin((-7.4, 8.65, 1), (-3.6, 8.65, 6.7), .9, .3, .3)
    twin((7.4, 8.65, 1), (3.6, 8.65, 6.7), .9, .3, .3)
    slab(-8, -.8, 8, 9.2, 8.5, tread, .3, dark, iron)
    parapet(-8, -.8, 8, 9.2, 8.5, red, cap=ochre, gaps=[('s', -8, 8)])
    unit(-4, 4, 8.5, 2.4, 1.8, 1.6)
    block(4.4, 6, 8.5, 9.6, 2.6, 1.2, wood)
    # The dial: the weight, large enough to read from the road.
    with mark('sign'):
        fk.sk.tube([(0, 9.3, 10.6), (0, 9.7, 10.6)], 2.1, bone, 24)
        fk.sk.tube([(0, 9.2, 10.6), (0, 9.62, 10.6)], 2.35, iron, 24)
        for i in range(9):
            a = math.radians(-120+i*30)
            box(-1.7*math.sin(a), 9.72, 10.6+1.7*math.cos(a), .12, .04, .5, ink, roll=-math.degrees(a))
        box(-.5, 9.75, 11.1, .16, .05, 1.7, iron, roll=45)
    for s in sides:                                            # booms, up
        block(s*9.4, 8.8, 0, 1.2, .7, .7, ochre)
        beam((s*9.4, 8.8, 1.1), (s*9.4, 7.2, 5.9), .16, .16, bone)
        with fine():
            for i in range(3):
                beam((s*9.4, 8.6-i*.5, 1.7+i*1.5), (s*9.4, 8.36-i*.5, 2.4+i*1.5), .18, .18, red)
        block(s*7.4, .4, 0, 1.3, .5, 1, dark)
        box(s*7.4, .95, 1.2, .4, .06, .5, lit)
    bench_(-6, -2.6, z, 5, seed=4)
    bench_(5.4, -2.6, z, 4, seed=5)
    shelf(-10.9, -5, z, 4, 90, 2.4, seed=6)
    shelf(-5, -8, .08, 4, 0, 2.6, seed=7)
    bench_(-7, -3, .08, 4, seed=8)
    block(4.6, -3.2, 0, 1.1, 4, .8, wood)
    crate(9.6, -3, .08, 1.3)
    lantern(1.4, -1, 3.4)
    lantern(-9.4, -9, 3.4, 180)
    for x in (-5, 5):
        box(x, 4, 8.1, 1.2, .4, .16, lamp)
    letters('WEIGH HOUSE', -8.4, -.95, 7.4, .9, 0, rust)
    glow(3.9, (-6, -5), (5, -4), drop=.35)
    glow(8, (-6, -4.6), (8.6, -4), drop=.5)
    point('bay', 0, 4, turn=90)
    point('door', 0, -.2)
    point('door', -8, -9.8, turn=180)
    point('door', 12.8, -6.4, turn=90)
    point('stock.0', -9.8, -7)
    point('stock.1', -8.2, -7)
    point('work.0', -6, -3.7, z, 0)
    point('work.1', 4.6, -4.2, 0, 0)
    point('work.2', 5.4, -3.7, z, 0)
    point('post.0', -9.8, 7.4, 0, 0)
    point('post.1', 0, 7.8, 8.5, 0)
    point('capture', 0, -3)
    point('roof', -2, 2, 8.5)


@piece('Scrap exchange: four bays of scrap under a sawtooth roof, a trading gallery and a counting house')
def exchange():
    footing(-20, -12, 20, 12, conc, tar, [4])
    h = 8.4
    # Bays open to the front; a wall behind with ways through.
    wall((-12, -11.8), (20, -11.8), 0, h, rib, soot, [door(-8), door(8.6), raised(window(-12, 4, 1.6), 4), raised(window(-2, 4, 1.6), 4), raised(window(12, 4, 1.6), 4)])
    wall((19.8, -12), (19.8, 4), 0, h, rib, soot, [door(5.4), raised(window(-2, 4, 1.6), 4)])
    saw(-12, 20, -12, 9, h, 4, 3.6)
    for x in (-12, -4, 4, 12, 20):
        for y in (8.6,) if x > -12 else ():
            beam((x-.2, y, 0), (x-.2, y, h), .6, .6, iron)
            solid(x-.2, y, 2.5, .6, .6, 5)
            block(x-.2, y, -.6, .8, 1.1, 1.1, conc)
        girder((x-.2, -11.6, h-.1), (x-.2, 8.8, h-.1), 1.2, 7, .3, iron if x > -12 else dark)
    girder((-12, 8.8, h-.1), (20, 8.8, h-.1), 1.2, 12, .34)
    for x in (-4, 4, 12):
        block(x, -5.4, 0, 3, .6, 8.8, conc)
        with fine():
            box(x, -5.4, 3.05, .66, 8.8, .12, ochre)
            for i in range(4):
                box(x, -1.05, .5+i*.7, .64, .12, .3, ochre)
    for i, (x, c) in enumerate(((-8, rust), (0, dark), (8, ochre), (16, iron))):
        heap(x, -7.6, .05, 3.1, 2.5, (ore, rust, ore, dark)[i], i+3, 9, .8)
        for a, b, q in ((3, 2.6, 1.5), (4.4, 2, 1.1), (3.4, 1.4, .7)):
            solid(x, -7.9, q/2, a, a*.75, q)
        rng = random.Random(i)
        for j in range(12):                                   # beams and plate that stick out
            a, r = rng.uniform(0, 6.28), rng.uniform(.4, 2.6)
            p = Vector((x+r*math.cos(a), -7.6+r*.75*math.sin(a), max(.3, 2.3-r*.8)))
            with (fine() if j % 3 else contextlib.nullcontext()):
                d = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(.1, .8))).normalized()*rng.uniform(.6, 1.6)
                beam(p-d*.5, p+d, rng.uniform(.12, .5), rng.uniform(.05, .16), rng.choice((c, rust, dark, iron, ochre)))
    # The gallery over the back of the bays, where the bidders stand.
    g = 4.2
    slab(-12, -11.6, 19.6, -9.6, g, tread, .2, dark)
    rail([(-11.9, -9.65), (13, -9.65)], g, ochre)
    stairs(18.6, -9.6+g/math.tan(math.radians(fk.SLOPE)), .08, g, 180, dark, hand=ochre, step=tread)
    rail([(13, -9.65), (17.7, -9.65)], g, ochre)
    # Counting house.
    wall((-12, 3.8), (-20, 3.8), 0, 8.4, cream, pale, [door(1.6), raised(window(0, 4, 1.6, 1.), g)])
    wall((-19.8, 4), (-19.8, -12), 0, 8.4, cream, pale, [window(-3, 3, 1.4), raised(window(-3, 3, 1.4), g), raised(window(4, 3, 1.4, pane=lit, bars=2), g)])
    wall((-20, -11.8), (-12, -11.8), 0, 8.4, cream, pale, [door(-1)])
    wall((-12.2, -11.6), (-12.2, 3.6), 0, 8.4, cream, pale, [door(5), window(0, 3, 1.4), raised(window(2.4, 5, 1.6, 1.), g), raised(door(-6.4), g)], .4)
    slab(-19.6, -11.6, -12.4, 3.6, g, wood, .3, pale, holes=[(-19.5, -6.1, -17.6, .1)])
    slab(-20.2, -12.2, -11.9, 4.2, 8.4, slabs, .4, pale, iron, holes=[(-17, -6.22, -15.1, .1)])
    stairs(-18.55, 0, fk.FLOOR, g, 180, dark, hand=ochre, step=wood)
    stairs(-16.05, 0, g, 8.4, 180, dark, hand=ochre, step=tread)
    rail([(-17.5, -6.1), (-17.5, .15), (-19.5, .15)], g, ochre)
    rail([(-15, -6.2), (-15, .2), (-17.1, .2), (-17.1, -6.2)], 8.4, ochre)
    parapet(-20.2, -12.2, -11.9, 4.2, 8.4, cream, cap=iron)
    skirt(-20, -12, -12, 4, .9, c=red, gaps=[('n', -18.8, -16.4), ('s', -18.2, -15.8)])
    unit(-18, 2.4, 8.4)
    mast(-19.4, -11.4, 8.4, 6)
    bench_(-14.4, 2.2, .08, 3, seed=3)
    bench_(-14, .6, g, 3, 90, seed=4)
    shelf(-13.2, -9.6, .08, 3, 90, 2.4, seed=5)
    block(-14, 4.9, 0, 1.1, 3, .9, wood)
    # A grab that runs along the front.
    beam((-11, 5, 7.2), (19.4, 5, 7.2), .4, .6, ochre)
    box(6, 5, 6.7, 1.8, 1.4, .8, cream)
    with fine():
        bar((6, 5, 6.4), (6, 5, 4.6), .07, ink, 5)
    lathe(6, 5, [(.3, 4.6), (.9, 4.2), (1.2, 3.4), (.2, 2.6)], ochre, 8, False)
    braces((20, -12), (20, 4), .3, h, 2, .3, 1, .3)
    lantern(-17.6, 4, 3.5)
    for x in (-4.2, 11.8):
        lantern(x, 8.9, 5.5)
    letters('SCRAP EXCHANGE', 4, 9.4, 7.2, 1.2, 0, bone)
    slashes(-13.4, 4.05, 7.2, .6, 0, bone, rust)
    glow(7.2, (-8, 1), (0, 1), (8, 1), (16, 1), (0, -8), (16, -8), drop=.4)
    glow(3.9, (-16, 2.6), (-14.6, -8), drop=.35)
    glow(8, (-16, 2.6), (-14, -8), drop=.4)
    for x in (0, 8):
        point('bay', x, 4)
    point('door', -17.6, 4.8)
    point('door', -17, -12.8, turn=180)
    point('door', -4, -12.8, turn=180)
    point('door', 12.6, -12.8, turn=180)
    point('door', 20.8, -2, turn=90)
    for i, p in enumerate(((16, 2), (16, .4), (17.6, 2), (-8, 1))):
        point(f'stock.{i}', *p)
    point('work.0', -14, 5.8, 0, 180)
    point('work.1', 0, -2, 0, 180)
    point('work.2', 8, -2, 0, 180)
    point('work.3', -13, .6, g, 90)
    point('post.0', -10, 9.6)
    point('post.1', -16, 3, 8.4, 0)
    point('capture', 4, 2)
    point('roof', -14, -9, 8.4)


@piece('Pump house: the quench pumps, a pipe hall with a catwalk and fans on the roof')
def pump():
    footing(-8, -6, 8, 6, conc, slabs)
    h = 6.4
    wall((8, 5.8), (-8, 5.8), 0, h, cream, pale, [bay(-3.4, 5.4, 4.7, shutter=ochre), door(4.6)])
    wall((7.8, -6), (7.8, 6), 0, h, cream, pale, [door(-3), raised(window(2, 3, 1.4), 3)])
    wall((-7.8, 6), (-7.8, -6), 0, h, cream, pale, [raised(window(0, 4, 1.4), 3)])
    wall((-8, -5.8), (8, -5.8), 0, h, cream, pale, [door(4), raised(window(-4, 3, 1.4, pane=lit, bars=2), 3)])
    skirt(-8, -6, 8, 6, 1, c=red, gaps=[('n', .4, 6.4), ('n', -5.8, -3.4), ('e', -4.2, -1.8), ('s', 2.8, 5.2)])
    g = 3.2
    slab(-8.2, -6.2, 8.2, 6.2, h+.3, slabs, .4, pale, iron, holes=[(-7.4, -4.4, -5.4, 1.19)])
    parapet(-8.2, -6.2, 8.2, 6.2, h+.3, cream, cap=iron)
    slab(-7.6, -5.6, 1, -4.2, g, tread, .2, dark)
    slab(-7.6, -4.2, -5.3, -4.0, g, tread, .2, dark)
    run = (g-.08)/math.tan(math.radians(fk.SLOPE))
    stairs(1+run, -4.9, .08, g, 270, dark, 1.4, ochre, step=tread)
    stairs(-6.4, -4, g, h+.3, 0, dark, 1.6, ochre, step=tread)
    rail([(-5.4, -4.15), (1, -4.15)], g, ochre)
    rail([(-5.3, 1.2), (-5.3, -4.5), (-7.5, -4.5)], h+.3, ochre)
    for i in range(3):                                         # the pumps
        x = -4.4+i*2.5
        block(x, -1, 0, .5, 2, 3.4, conc)
        fk.sk.tube([(x, -2.2, 1.25), (x, -.4, 1.25)], .7, (ochre, red, ochre)[i], 14)
        fk.sk.tube([(x, -.4, 1.2), (x, .5, 1.2)], .5, dark, 12)
        solid(x, -1, 1.2, 1.5, 3, 1.5)
        pipe([(x, .3, 1.2), (x, 1.2, 1.2), (x, 1.2, 4.6), (x, 5, 4.6)], .24, ochre, 8)
        with fine():
            lathe(x, 1.2, [(.4, 2.6), (.4, 2.75)], iron, 10, False)
    pipe([(-6.8, 3.4, 4.6), (6.6, 3.4, 4.6)], .4, ochre, 8)
    block(6.9, 2.4, 0, 2.1, .8, 3, dark)
    with fine():
        for i in range(4):
            box(6.47, 1.4+i*.7, 1.5, .06, .4, .4, lit if i % 2 else ember)
    for x in (-1, 4.4):
        lathe(x, 1.6, [(1.9, h+.3), (1.7, h+1.4), (1.95, h+2.2)], cream, 16, hard=True)
        lathe(x, 1.6, [(1.7, h+2.2), (1.7, h+2.24)], ink, 16, False)
        with fk.moving('turn', 'z', x, 1.6, 0, 110, work=True):
            for i in range(3):
                box(x, 1.6, h+2.3, 3.3, .3, .06, ochre, i*60)
    for y, r in ((-3.6, .4), (-2.5, .3), (4.4, .4)):
        pipe([(-8.6, y, -.4), (-8.6, y, 3.6), (-7.9, y, 3.6)], r, ochre, 8)
    lantern(-4.6, 6, 3.4)
    lantern(.2, 6, 3.6)
    lantern(8, -4.6, 3.4, 90)
    letters('QUENCH 2', 3.4, 6.05, 5.6, .7, 0, rust)
    glow(6.2, (-3, -2.6), (4.4, 2), (-4.4, 2.6), drop=.5)
    point('bay', 3.4, 2.4)
    point('door', -4.6, 6.8)
    point('door', 8.8, -3, turn=90)
    point('door', 4, -6.8, turn=180)
    point('stock.0', 5, -3.6)
    point('work.0', 5.6, 2.4, 0, 90)
    point('work.1', -2.2, 1.6, 0, 180)
    point('post.0', 7, 5, h+.3, 0)
    point('capture', 1, 2.4)
    point('roof', 6, -4, h+.3)

# ---- civic buildings and homes ---------------------------------------------------------------------

@piece('Union hall: broad steps, a meeting floor under a sawtooth lantern, a balcony on three sides')
def hall():
    footing(-18, -14, 18, 14, conc, slabs)
    h = 8.8
    wall((18, 13.8), (-18, 13.8), 0, h, pale, pale, [door(0, 3.2, 3.2), door(-4.6, 2, 2.8), door(4.6, 2, 2.8)]+
         [raised(window(x, 3, 3, pane=lit, bars=2), 3.4) for x in (-13, -8.6, 0, 8.6, 13)])
    wall((-18, -13.8), (18, -13.8), 0, h, pale, pale, [door(-13), door(13)]+[raised(window(x, 3, 2.4, pane=lit, bars=2), 4) for x in (-8, 8)])
    wall((17.8, -14), (17.8, 14), 0, h, pale, pale, [door(-4)]+[raised(window(x, 3, 1.5), 4) for x in (-8, 2, 8)])
    wall((-17.8, 14), (-17.8, -14), 0, h, pale, pale, [door(-4)]+[raised(window(x, 3, 1.5), 4) for x in (-8, 2, 8)])
    skirt(-18, -14, 18, 14, 1.1, c=red, gaps=[('n', -6, 6), ('s', -14.2, -11.8), ('s', 11.8, 14.2), ('e', -5.2, -2.8), ('w', 2.8, 5.2)])
    # A roof one can hold round a glazed lantern.
    slab(-18.5, -14.5, 18.5, 14.5, h+.4, slabs, .4, pale, iron, holes=[(-9, -5, 9, 5), (-16.6, -12.2, -9, -10.3)])
    parapet(-18.5, -14.5, 18.5, 14.5, h+.4, pale, cap=iron)
    wall((9, 5), (-9, 5), h+.4, 1.2, red, pale, [], .3)
    wall((-9, -5), (9, -5), h+.4, 1.2, red, pale, [], .3)
    saw(-9, 9, -5, 5, h+1.6, 3, 3)
    wall((9, -5), (9, 5), h+.4, 1.2, red, pale, [], .3)
    wall((-9, 5), (-9, -5), h+.4, 1.2, red, pale, [], .3)
    # The front: four piers, the red A over the door, banners.
    for s in sides:
        for x in (6.4, 16.8):
            tier(s*x, 14.5, 0, h+1.9, 1.8, 1.8, 1.4, 1.2, conc)
        twin((s*8.4, 14.7, .4), (s*2.4, 14.7, 10.8), 1.1, .5, .5)
        with mark('banner'):
            cloth([(s*11.6-.9, 14.35, 8.3), (s*11.6+.9, 14.35, 8.3), (s*11.6+.9, 14.35, 3.6), (s*11.6, 14.35, 3), (s*11.6-.9, 14.35, 3.6)], sail)
        slashes(s*11.6, 14.4, 6, .55)
    beam((-7.2, 14.7, 10.6), (7.2, 14.7, 10.6), .7, 1, iron)
    box(0, 14.8, 11.9, 5, .8, 2.6, rust, bevel=.1)
    slashes(0, 15.22, 11.9, 1, 0, bone)
    letters('UNION', 0, 14.05, 8.2, 1.2, 0, rust)
    prism([(-6.4, 14), (6.4, 14), (6.4, 16.4), (-6.4, 16.4)], 3.7, 3.95, cream)
    solid(0, 15.2, 3.8, 12.8, 2.4, .25)
    # Balcony, its stairs, and on to the roof.
    g = 4.2
    slab(-17.6, -13.6, -13.2, 13.6, g, wood, .3, pale, holes=[(-17.6, 2.4, -15.8, 8.6)])
    slab(13.2, -13.6, 17.6, 13.6, g, wood, .3, pale, holes=[(15.8, 2.4, 17.6, 8.6)])
    slab(-13.2, 9.6, 13.2, 13.6, g, wood, .3, pale)
    slab(-13.2, -13.6, -7.4, -9.8, g, wood, .3, pale)
    rail([(-7.45, -13.5), (-7.45, -9.85), (-13.15, -9.85), (-13.15, 9.55), (13.15, 9.55), (13.15, -13.5)], g, ochre)
    for s in sides:
        stairs(s*16.7, 8.5, fk.FLOOR, g, 180, dark, hand=ochre, step=wood)
        rail([(s*15.75, 2.4), (s*15.75, 8.65), (s*17.5, 8.65)], g, ochre)
        for y in (-9, -2, 4, 9.6):
            beam((s*13.3, y, 0), (s*13.3, y, g-.3), .34, .34, iron, hard=True)
        for y in (-5, 5):
            beam((s*9, y, 0), (s*9, y, h), .5, .5, iron)
            solid(s*9, y, 2.2, .5, .5, 4.4)
    stairs(-9.2, -11.25, g, h+.4, 270, dark, hand=ochre, step=tread)
    rail([(-8.9, -10.2), (-16.6, -10.2)], h+.4, ochre)
    rail([(-8.9, -10.2), (-8.9, -12.3), (-16.6, -12.3)], h+.4, ochre)
    # The floor: a platform, benches, a map table.
    block(0, -11, 0, .7, 12, 4, wood)
    block(0, -10.4, .7, 1.9, 2.4, .8, wood)
    for x in (-4.4, 4.4):
        block(x, -8.8, 0, .5, 2.2, .4, wood)
        block(x, -8.4, 0, .29, 2.2, .4, wood)
    box(0, -13.3, 4.6, 7, .16, 3.8, sail)
    slashes(0, -13.18, 4.6, 1.2)
    for i in range(4):
        for s in sides:
            block(s*4.6, -5+i*3.2, 0, .5, 6, .55, wood)
            box(s*4.6, -5.3+i*3.2, .8, 6, .1, .6, wood)
    for x in (-15.5, 15.5):
        bench_(x, -8, .08, 3, 90, seed=int(x))
        block(x, 12.4, 0, 1.9, 2.4, 1, dark)
    for x in (-6, 6):
        with fine():
            bar((x, 0, h+4), (x, 0, 6.4), .03, ink, 4)
        box(x, 0, 6.2, 1.6, 1.6, .24, lamp)
    for x, y, t in ((2.6, 14, 0), (-2.6, 14, 0), (-13, -14, 180), (13, -14, 180), (18, -2, 90), (-18, 2, 270)):
        lantern(x, y, 3.3, t)
    unit(12, -8, h+.4, 2.4, 1.6, 1.4)
    unit(14, 6, h+.4, 2, 1.6, 1.4, 90)
    unit(-14, 9, h+.4, 2.4, 1.6, 1.4)
    for x, y, t in ((0, 15, 0), (4.6, 15, 0), (-4.6, 15, 0), (-13, -15, 180), (13, -15, 180), (19, -4, 90), (-19, 4, 270)):
        point('door', x, y, turn=t)
    point('capture', 0, 0)
    point('spawn', 0, 6)
    point('work.0', 0, -11.6, .7, 0)
    for i, (x, y) in enumerate(((3, -6.2), (-5, -3), (5.4, .2), (-3.4, 3.4))):
        point(f'work.{i+1}', x, y, 0, 180)
    point('post.0', 2.6, 16)
    point('post.1', -2.6, 16)
    point('post.2', 0, 11, g)
    point('stock.0', 11, -12)
    point('stock.1', 9.4, -12)
    point('roof', 0, 10, h+.4)


@piece('Canteen: a kitchen and long tables, open to the street under an awning')
def mess():
    footing(-10, -6, 10, 6, conc, slabs)
    h = 4.2
    wall((10, 5.8), (-10, 5.8), 0, h, pale, pale, [door(-1, 2.4, 2.8), window(-6, 5, 1.7), window(5, 6, 1.7)])
    wall((9.8, -6), (9.8, 6), 0, h, pale, pale, [door(2.6), window(-2.4, 2.4, 1.2, pane=lit, bars=1)])
    wall((-9.8, 6), (-9.8, -6), 0, h, pale, pale, [window(0, 4, 1.5)])
    wall((-10, -5.8), (10, -5.8), 0, h, pale, pale, [door(-7), window(3, 3, 1.2, pane=lit, bars=2)])
    skirt(-10, -6, 10, 6, .9, c=red, gaps=[('n', -.4, 2.4), ('e', 1.4, 3.8), ('s', -8.2, -5.8)])
    slab(-10.4, -6.4, 10.4, 6.4, h+.3, slabs, .3, pale, iron, holes=[(-8.55, -5.6, -1.9, -3.8)])
    parapet(-10.4, -6.4, 10.4, 6.4, h+.3, pale, cap=iron)
    stairs(-2, -4.7, fk.FLOOR, h+.3, 270, dark, hand=ochre, step=tread)
    rail([(-8.5, -3.75), (-1.85, -3.75), (-1.85, -5.7)], h+.3, ochre)
    with mark('awning'):
        for i in range(8):
            x = -8.75+i*2.5
            pts = [(x-1.25, 6, 3.6), (x+1.25, 6, 3.6), (x+1.25, 9, 2.75), (x-1.25, 9, 2.75)]
            cloth(pts, sail if i % 2 else sail2)
            cloth([(x-1.25, 9, 2.75), (x+1.25, 9, 2.75), (x+1.25, 9, 2.4), (x-1.25, 9, 2.4)], sail if i % 2 else sail2)
    for x in (-9.8, -3.4, 3.4, 9.8):
        beam((x, 8.8, 0), (x, 8.8, 2.8), .1, .1, dark, hard=True)
    block(6.4, -2.4, 0, 1.1, 1, 6, wood)                       # the counter, the kitchen behind it
    block(9, -2.6, 0, .95, 1.2, 5, dark)
    box(9, -3.4, 1, .8, 1.4, .08, ember)
    lathe(9, -1.8, [(.4, 1), (.45, 1.5)], cream, 10, False)
    box(9, -3.4, 2.9, 1.3, 2, .9, dark)
    pipe([(9, -3.4, 3.3), (9, -3.4, 6.8)], .3, dark, 8)
    for x in (-7, -2.6, 2):                                     # tables
        block(x, 1.4, .72, .82, 1.1, 5, wood)
        for k in sides:
            block(x+k*1, 1.4, 0, .46, .4, 5, wood)
            box(x, 1.4+k*2, .36, .8, .12, .72, dark)
    for x in (-6.4, -2.2, 6.4):
        block(x, 7.8, .72, .8, 1.6, .8, wood)
        box(x, 7.8, .36, .16, .16, .72, dark)
        lantern(x, 6, 3.1)
    lantern(-7, -6, 3.2, 180)
    unit(5, -3, h+.3, 2.2, 1.6)
    lathe(7.4, 3.4, [(1.2, h+.6), (1.2, h+2.6), (.5, h+3)], ochre, 12, hard=True)
    letters('SHIFT KITCHEN', -5.4, 6.02, 3.75, .5, 0, rust)
    for x, y, t in ((1, 7, 0), (10.8, 2.6, 90), (-7, -6.8, 180)):
        point('door', x, y, turn=t)
    point('work.0', 7.7, -1.4, 0, 270)
    point('work.1', 7.8, -3.6, 0, 90)
    point('work.2', -4.8, 1, 0, 90)
    point('work.3', -.4, 2.2, 0, 90)
    point('post.0', 3.4, 7.4)
    point('stock.0', 8, 3.8)
    point('capture', -4.6, -2)
    point('roof', 0, 3, h+.3)


def facade(a, b, floors, h, n, seed, first=0, balconies=True, w=1.5):
    """Windows, sills, balconies and washing on the wall of a block of homes, from a to b (outer face on the right)."""
    rng = random.Random(seed)
    a, b = Vector((*a, 0)), Vector((*b, 0))
    v = (b-a).normalized()
    m = Vector((v.y, -v.x, 0))
    t = math.degrees(math.atan2(m.x, m.y))
    for f in range(first, floors):
        for i in range(n):
            p = a+(b-a)*(i+.5)/n
            z = f*h+1.15
            c = lit if rng.random() < .45 else glass
            q = p+m*.03
            face([q+v*k*w/2+Vector((0, 0, z+j*1.5)) for k, j in ((-1, 0), (1, 0), (1, 1), (-1, 1))], c, m)
            with fine():
                for k, j, ww, hh in ((0, 1.56, w+.3, .12), (0, -.06, w+.4, .14), (0, .75, .07, 1.5), (-.5, .75, .1, 1.5), (.5, .75, .1, 1.5)):
                    s = p+m*.08+v*k*w
                    box(s.x, s.y, z+j, ww, .16, hh, dark if ww < .2 else iron if j > 1 else conc, t)
            if balconies and rng.random() < .4 and f > 0:
                o = p+m*.62
                box(o.x, o.y, z-1.05, w+1.1, 1.25, .16, conc, t)
                with fine():
                    e = p+m*1.2
                    for zz in (.45, 1.):
                        box(e.x, e.y, z-1.05+zz, w+1.1, .07, .07, ochre, t)
                    for k in (-1, -.33, .33, 1):
                        s = e+v*k*(w+1)/2
                        box(s.x, s.y, z-.5, .07, .07, 1.05, ochre, t)
                    if rng.random() < .7:
                        s = e+v*rng.uniform(-.5, .5)+m*.05
                        face([s+v*k*.5+Vector((0, 0, z-.05-j)) for k, j in ((-1, 0), (1, 0), (1, .85), (-1, .85))], rng.choice((sail, sail2, sail3)), m)
            elif rng.random() < .3:
                s = p+m*.3+v*(w*.9)
                with fine():
                    box(s.x, s.y, z-.2, .8, .5, .6, cream, t)
                    box(s.x+m.x*.26, s.y+m.y*.26, z-.2, .6, .04, .44, dark, t)


def service(x, y, z0, z1, turn, c=ochre):
    """Risers up a facade."""
    r = fk._turned(turn)
    n, u = r @ Vector((0, 1, 0)), r @ Vector((-1, 0, 0))
    for i, (k, rad) in enumerate(((0, .14), (.36, .09))):
        p = Vector((x, y, 0))+n*.22+u*k
        with (contextlib.nullcontext() if i == 0 else fine()):
            pipe([(p.x, p.y, z0), (p.x, p.y, z1)], rad, c if i == 0 else dark, 6)


@piece('Shift housing: three floors of rooms round one stair, all of them open, with a roof to hold')
def flats():
    footing(-10, -6.4, 10, 6.4, conc, slabs)
    h, n = 3.4, 3
    top = h*n
    # Rooms left and right of a stair hall; a door in front and one behind.
    front = [door(0, 1.8, 2.5)]+[window(x, 1.5, 1.5, 1.15) for x in (-7.4, 7.4)]+[window(x, 1.5, 1.5, 1.15, pane=lit, bars=1) for x in (-4, 4)]
    for f in range(1, n):
        front += [raised(window(x, 1.5, 1.5, 1.15), f*h) for x in ((-7.4, 4) if f == 1 else (-4, 7.4))]
        front += [raised(window(x, 1.5, 1.5, 1.15, pane=(lit, glass)[f % 2], bars=1), f*h) for x in ((-4, 7.4) if f == 1 else (-7.4, 4))]
        front += [raised(window(0, 1.5, 1.5, 1.15), f*h)]
    wall((10, 6.2), (-10, 6.2), 0, top, pale, pale, front)
    back = [door(6, 1.6, 2.5), window(-6, 1.5, 1.5, 1.15)]+[raised(window(x, 1.5, 1.5, 1.15, pane=(glass if (f+x) % 2 else lit) if x > 0 else None, bars=1), f*h) for f in range(1, n) for x in (-7, 7)]
    wall((-10, -6.2), (10, -6.2), 0, top, pale, pale, back)
    side = lambda q: [raised(window(q, 1.5, 1.5, 1.15), f*h) for f in range(n)]
    wall((9.8, -6.4), (9.8, 6.4), 0, top, pale, pale, side(2))
    wall((-9.8, 6.4), (-9.8, -6.4), 0, top, pale, pale, side(2))
    skirt(-10, -6.4, 10, 6.4, .8, c=red, gaps=[('n', -1.2, 1.2), ('s', 5, 7)])
    # The stair hall is 3.7 wide: two flights a floor, a landing at the back.
    x0, x1 = -1.85, 1.85
    for f in range(n):
        z = f*h
        for s in (x0-.1, x1+.1):
            wall((s, -6), (s, 6), z+(.08 if f == 0 else 0), h-.3-(.08 if f == 0 else 0), pale, pale, [door(4.2, 1.5, 2.4), door(-3.9, 1.4, 2.4)], .2, frame=None)
        run = h/2/math.tan(math.radians(fk.SLOPE))
        base = z+(.08 if f == 0 else 0)
        stairs(.95, 2.2, base, z+h/2, 180, conc, 1.6, rails='', step=conc)
        y = 2.2-(z+h/2-base)/math.tan(math.radians(fk.SLOPE))
        slab(x0, y-1.7, x1, y, z+h/2, slabs, .22, pale, conc)
        stairs(-.95, y, z+h/2, z+h, 0, conc, 1.6, rails='', step=conc)
        with fine():
            for k, (p, q) in enumerate((((0, 2.2, base), (0, y, z+h/2)), ((0, y, z+h/2), (0, y+run, z+h)))):
                beam((p[0], p[1], p[2]+1), (q[0], q[1], q[2]+1), .06, .08, ochre)
        head = y+run
        # the floor above, with the flights' well
        roof_ = f == n-1
        slab(-9.6 if not roof_ else -10.3, -6 if not roof_ else -6.7, 9.6 if not roof_ else 10.3, 6 if not roof_ else 6.7, z+h, slabs if roof_ else wood, .3, pale, iron if roof_ else pale,
             holes=[(x0, y-1.7, x1, head)])
        if roof_:
            rail([(x1, head+.05), (x0+1.75, head+.05)], z+h, ochre)
        else:
            rail([(x0, y-1.75), (x1, y-1.75)], z+h, ochre)
    # A hood over the stair on the roof.
    wall((x1+.15, y-2), (x1+.15, head), top, 2.7, red, pale, [], .3)
    wall((x0-.15, head), (x0-.15, y-2), top, 2.7, red, pale, [], .3)
    wall((x0-.3, y-1.85), (x1+.3, y-1.85), top, 2.7, red, pale, [window(0, 1.4, 1)], .3)
    slab(x0-.6, y-2.3, x1+.6, head+.4, top+2.9, roof, .2, pale, iron)
    parapet(-10.3, -6.7, 10.3, 6.7, top, pale, .95, .3, iron)
    # Between the rooms.
    for f in range(n):
        z = f*h+(.08 if f == 0 else 0)
        for s in sides:
            k = 1 if (f+s) % 2 else -1
            wall((s*9.6, -.1), (s*1.95, -.1), z, h-.3-(z-f*h), pale, pale, [door(k*2.4, 1.4, 2.4)], .2, frame=None)
            rng = random.Random(f*7+s)
            block(s*8.6, 4.6 if k > 0 else 2, z, z+.55, 1.9, .95, (sail, sail2, sail3)[f % 3])       # bed, table, locker
            box(s*9.3, 4.6 if k > 0 else 2, z+.7, .4, .9, .3, wood)
            block(s*4.2, 1.2, z, z+.78, 1.3, .8, wood)
            block(s*(9.2 if k < 0 else 2.5), -3.2, z, z+1.9, .6, 1.8, (dark, wood, iron)[f])
            block(s*6.4, -5.5, z, z+.92, 2.4, .7, dark)
            with fine():
                box(s*6.4, -5.5, z+1, .6, .5, .12, ember if s > 0 else cream)
                box(s*4.2, 1.2, z+.86, .3, .3, .2, ochre)
        box(0, 5.2, f*h+h-.42, 1.2, .24, .1, lamp)
        for k in sides:
            for y_ in (3.4, -3):
                glow(z+h-.3-(z-f*h), (k*5.6, y_), w=1.4, drop=.16)
    facade((6, 6.4), (10, 6.4), 0, h, 1, 1)
    rng = random.Random(4)
    for x, f in ((-7.4, 1), (7.4, 2), (4, 1), (-4, 2)):        # balconies under the open windows
        z = f*h
        box(-x, 7, z+.02, 2.8, 1.25, .18, conc)
        with fine():
            for q in (.55, 1.05):
                box(-x, 7.6, z+q, 2.8, .07, .07, ochre)
            for k in (-1.35, -.45, .45, 1.35):
                box(-x+k, 7.6, z+.55, .07, .07, 1.05, ochre)
            cloth([(-x-.9, 7.68, z+1.05), (-x+.2, 7.68, z+1.05), (-x+.2, 7.68, z+.1), (-x-.9, 7.68, z+.1)], rng.choice((sail, sail2, sail3)))
    prism([(-1.7, 6.4), (1.7, 6.4), (1.7, 8), (-1.7, 8)], 2.8, 3, iron)
    solid(0, 7.2, 2.9, 3.4, 1.6, .2)
    for x in (-9, 9.2):
        service(x, 6.4, -.2, top, 0)
        service(x, -6.4, -.2, top, 180)
    service(10, -4, -.2, top, 90)
    unit(6, 3, top, 2, 1.5)
    unit(-7.6, -3, top, 2, 1.5, turn=90)
    lathe(7, -3.6, [(1.1, top+.8), (1.1, top+2.8), (.4, top+3.3)], ochre, 12, hard=True)
    box(7, -3.6, top+.4, 1.8, 1.8, .8, dark, hard=True)
    mast(-9.4, 5.6, top, 4)
    with fine():                                               # washing on the roof
        for x in (-6.4, -1.9):
            beam((x-2, 4.6, top), (x-2, 4.6, top+2), .08, .08, dark)
        box(-6.1, 4.6, top+1.95, 4.6, .03, .03, ink)
        for i in range(4):
            x = -7.7+i*1.1
            cloth([(x, 4.6, top+1.95), (x+.8, 4.6, top+1.95), (x+.8, 4.6, top+.95), (x, 4.6, top+.95)], (sail2, sail, sail3, sail2)[i])
    lantern(1.6, 6.4, 2.7)
    lantern(6-1.4, -6.4, 2.9, 180)
    point('door', 0, 7.4)
    point('door', 6, -7.2, turn=180)
    point('spawn', 0, 5)
    point('work.0', 4.2, 2.3, 0, 180)
    point('work.1', -6.4, -4.4, h, 180)
    point('work.2', 4.2, 2.3, 2*h, 180)
    point('post.0', -4, 3, top)
    point('capture', 0, 4)
    point('roof', 3, 4, top)


@piece('Shift housing: a tower of six floors, shut above its open ground floor')
def flatstower():
    w, d, h, n = 13, 12, 3.4, 6
    footing(-w/2, -d/2, w/2, d/2, conc, slabs)
    wall((w/2, d/2-.2), (-w/2, d/2-.2), 0, h, conc, pale, [door(-2, 2, 2.6), window(3, 3, 1.4)])
    wall((-w/2, -d/2+.2), (w/2, -d/2+.2), 0, h, conc, pale, [door(3), window(-2, 3, 1.4)])
    wall((w/2-.2, -d/2), (w/2-.2, d/2), 0, h, conc, pale, [window(0, 3, 1.4)])
    wall((-w/2+.2, d/2), (-w/2+.2, -d/2), 0, h, conc, pale, [door(2)])
    block(0, 0, h, n*h, w, d, pale)
    box(0, 0, h-.05, w+.3, d+.3, .3, iron)
    box(0, 0, 3*h, w+.16, d+.16, .24, conc)
    for a, b, k in (((w/2, d/2), (-w/2, d/2), 4), ((-w/2, -d/2), (w/2, -d/2), 4), ((w/2, -d/2), (w/2, d/2), 3), ((-w/2, d/2), (-w/2, -d/2), 3)):
        facade(a, b, n, h, k, 11*k+int(a[0]), 1)
    z = n*h
    slab(-w/2-.3, -d/2-.3, w/2+.3, d/2+.3, z+.3, slabs, .3, conc, iron)
    parapet(-w/2-.3, -d/2-.3, w/2+.3, d/2+.3, z+.3, pale, .9, .3, iron)
    block(-3, -2, z+.3, z+3, 4, 4, red)
    box(-3, -2, z+3.1, 4.6, 4.6, .24, roof)
    lathe(3, 2, [(1.6, z+1.6), (1.6, z+4.2), (.3, z+5)], ochre, 14, hard=False)
    for a in sides:
        for b in sides:
            beam((3+a, 2+b, z+.3), (3+a, 2+b, z+1.7), .16, .16, dark)
    unit(3.4, -3.6, z+.3)
    mast(-5.6, 4.8, z+.3, 6)
    block(0, -1.6, 0, h-.1, 3.2, 3.4, conc)                     # the lift shaft
    box(0, .14, 1.2, 1.4, .06, 2.3, ochre)
    block(-4.4, -3.4, 0, .95, 1, 3, wood)
    block(4.6, 3.6, 0, 1.6, 2.4, .8, dark)
    box(0, 3, h-.4, 1.6, .3, .1, lamp)
    service(w/2-.7, d/2, -.2, z, 0)
    service(-w/2+.7, -d/2, -.2, z, 180)
    service(w/2, 4.6, -.2, z, 90)
    lantern(3.4, d/2, 2.9)
    lantern(1.6, -d/2, 2.9, 180)
    for x, y, t in ((2, d/2+1, 0), (3, -d/2-1, 180), (-w/2-1, -2, 270)):
        point('door', x, y, turn=t)
    point('work.0', -3, 2.6, 0, 0)
    point('post.0', 0, d/2+1.6)


@piece('Shift housing: a long block over an arcade of small shops, a passage through its middle')
def flatslong():
    w, d, h, n = 28, 10, 3.4, 3
    footing(-w/2, -d/2, w/2, d/2, conc, slabs)
    # Ground floor: shops left and right of a passage.
    for s in sides:
        m = s*8.25
        wall((m+5.75, 2.8), (m-5.75, 2.8), 0, h, conc, pale, [door(-4.2, 1.8, 2.6), window(1.4, 4.4, 1.7)])
        wall((m-5.75, -d/2+.2), (m+5.75, -d/2+.2), 0, h, conc, pale, [door(3 if s > 0 else -3), window(-2 if s > 0 else 2, 2.4, 1.2, pane=lit, bars=1)])
        x = s*(w/2-.2)
        wall(*(((x, -d/2), (x, 3)) if s > 0 else ((x, 3), (x, -d/2))), 0, h, conc, pale, [window(0, 2, 1.3)])
        x = s*2.7
        wall(*(((x, 3), (x, -d/2)) if s > 0 else ((x, -d/2), (x, 3))), 0, h, conc, pale, [door(0)])
        for k in range(5):
            x = s*(2.7+k*2.77)
            beam((x, 4.7, -.4), (x, 4.7, h), .5, .5, iron)
            solid(x, 4.7, 1.6, .5, .5, 3.4)
        block(s*8, -.6, 0, 1.05, 5, .8, wood)
        shelf(s*8, -4.1, .08, 4.4, 0, 2.6, seed=40+s)
        crate(m-4.4, 1.6, .08, 1)
        with mark('awning'):
            for i in range(4):
                x = m-4.2+i*2.8
                cloth([(x-1.4, 5, 3.2), (x+1.4, 5, 3.2), (x+1.4, 6.9, 2.6), (x-1.4, 6.9, 2.6)], (sail, sail2)[i % 2] if s > 0 else (sail3, sail2)[i % 2])
        lantern(s*5.4, 5, 2.5)
        box(s*8, 0, h-.42, 1.8, .3, .1, lamp)
    block(0, 0, h, n*h, w, d, pale)
    box(0, 0, h-.05, w+.3, d+.3, .3, iron)
    for s in sides:
        box(s*7, 0, n*h/2+h/2, .5, d+.3, n*h-h, red)
    facade((w/2, d/2), (-w/2, d/2), n, h, 9, 21, 1)
    facade((-w/2, -d/2), (w/2, -d/2), n, h, 9, 22, 1)
    facade((w/2, -d/2), (w/2, d/2), n, h, 3, 23, 1)
    facade((-w/2, d/2), (-w/2, -d/2), n, h, 3, 24, 1)
    z = n*h
    slab(-w/2-.3, -d/2-.3, w/2+.3, d/2+.3, z+.3, slabs, .3, conc, iron)
    parapet(-w/2-.3, -d/2-.3, w/2+.3, d/2+.3, z+.3, pale, .8, .3, iron)
    for x in (-9, 8):
        block(x, 0, z+.3, z+2.4, 3.4, 3.4, red)
        box(x, 0, z+2.5, 4, 4, .2, roof)
    unit(-3, 2, z+.3)
    unit(2, -2.6, z+.3, turn=90)
    lathe(12, 2, [(1, z+.4), (1, z+2.6), (.3, z+3)], ochre, 12)
    mast(-13, -4, z+.3, 5)
    for x in (-13.2, 0, 13.2):
        service(x, -d/2, -.2, z, 180)
    for s in sides:
        point('door', s*8.25+4.2, 3.8)
        point('door', s*8.25+3*s, -d/2-1, turn=180)
        point('work.' + ('0' if s > 0 else '1'), s*8, -1.8, 0, 0)
    point('post.0', 0, 5.8)
    point('post.1', 0, -5.8, 0, 180)


@piece('Arrivals hall: tall glass between leaning red frames, wings of cream roof, a mezzanine for those who wait')
def terminal():
    footing(-16, -13, 16, 13, conc, slabs)
    h = 9
    n = 6
    for i in range(n):                                         # glass front, with two ways in
        x = -13.35+i*5.34
        if i in (1, 4):
            for s in sides:
                box(x+s*1.95, 11, h/2, 1.4, .1, h, lit)
                solid(x+s*1.95, 11, h/2, 1.4, .2, h)
            box(x, 11, h/2+1.6, 2.6, .1, h-3.2, lit)
            solid(x, 11, h/2+1.6, 2.6, .2, h-3.2)
            box(x, 11, 3.25, 5.2, .3, .24, dark)
        else:
            box(x, 11, h/2, 5.2, .1, h, lit)
            solid(x, 11, h/2, 5.3, .2, h)
            box(x, 11, 3.25, 5.2, .3, .16, dark)
        with fine():
            for k in (-1.33, 0, 1.33):
                box(x+k, 11, h/2 if (i not in (1, 4) or k) else h/2+1.6, .09, .2, h if (i not in (1, 4) or k) else h-3.2, dark)
            for z in (5.2, 7.2):
                box(x, 11, z, 5.2, .2, .09, dark)
    for i in range(n+1):
        x = -16+i*5.34
        beam((x, 11.4, 0), (x, 11.4, h+.4), .6, .8, iron)
        solid(x, 11.4, 3, .6, .8, 6)
        if i % 2 == 0:
            twin((x, 12.2, .2), (x, 17.4, h+2.6), .9, .45, .45)
            solid(x, 12.7, 1.1, .5, 2.2, 2.2)
    wall((-16, -12.8), (16, -12.8), 0, h, cream, pale, [door(-8, 2.4, 2.8), door(11), raised(window(0, 6, 1.8, pane=lit, bars=5), 4.4)])
    for s in sides:
        x = s*15.8
        wall(*(((x, -13), (x, 11)) if s > 0 else ((x, 11), (x, -13))), 0, h, cream, pale, [door(5*s, 2, 2.8), raised(window(-4*s, 5, 2, pane=lit, bars=3), 4.6), window(-5*s, 4, 1.5)])
    # The roof: three wings, each lifted at the front.
    for i, x in enumerate((-10.8, 0, 10.8)):
        w = 11.4 if i == 1 else 11
        z = h+(1.2 if i == 1 else .3)
        a = math.degrees(math.atan2(3.4, 33))
        box(x, 2.4, z+1.5, w, 33.2, .45, cream, tilt=a)
        solid(x, 2.4, z+1.5, w, 33.2, .45, tilt=a)
        box(x, 18.8, z+3.1, w+.3, .5, .9, iron)
        with fine():
            for k in range(5):
                box(x-w/2+.7+k*(w-1.4)/4, 2.4, z+1.78, .14, 33, .16, roof, tilt=a)
            for k in range(3):
                box(x-3+k*3, 15.6, z+2.5, 1.6, .5, .1, lamp)
        for s in sides:
            box(x+s*(w/2-.1), 2.4, z+1.3, .3, 33, .8, iron, tilt=a)
        box(x, 11, z+.95, w-.4, .3, 2.3, red)
        box(x, -12.6, z-.1, w-.4, .3, 1.2, red)
        solid(x, 11, z+.9, w, .4, 2.4)
    for s in sides:
        box(s*15.7, -1, h+.4, .3, 23.6, 1.6, red, tilt=5.9)
        solid(s*15.7, -1, h+.4, .4, 23.6, 1.6)
    # Inside: a mezzanine at the back, two stairs, counters, benches.
    g = 4.2
    slab(-15.6, -12.6, 15.6, -5.6, g, wood, .3, cream)
    rail([(-9, -5.65), (9, -5.65)], g, ochre)
    for s in sides:
        stairs(s*12.6, -5.6+(g-.08)/math.tan(math.radians(fk.SLOPE)), .08, g, 180, dark, 2.4, ochre, step=wood)
        rail([(s*9, -5.65), (s*11.35, -5.65)], g, ochre)
        rail([(s*13.85, -5.65), (s*15.5, -5.65)], g, ochre)
        block(s*4.6, -6.2, 0, 1.1, 5, .9, wood)
        box(s*4.6, -5.7, .6, 4.8, .06, .7, red)
        box(s*4.6, -12.2, 2.6, 5, .1, 1.4, ink)
        with fine():
            for k in range(4):
                box(s*4.6, -12.12, 2.15+k*.3, 4.2, .04, .1, lit)
        for y in (1, 5):
            block(s*6.4, y, 0, .48, 4, .7, wood)
            box(s*6.4, y, .8, 4, .12, .6, wood)
        beam((s*9, -5.8, 0), (s*9, -5.8, g-.3), .4, .4, iron, hard=True)
        beam((s*8, 0, 0), (s*8, 0, h+.6), .5, .5, iron)
        solid(s*8, 0, 2.5, .5, .5, 5)
        block(s*13.6, 8.6, 0, .8, 2, 2, conc)
        with fine():
            for i in range(5):
                tuft(s*13.6+.6*math.cos(i*1.26), 8.6+.6*math.sin(i*1.26), .7, 1.1, *((flame, 'lupin'), (sage, 'bough'))[i % 2], 3, i)
    for x in (-7, 7):
        bench_(x, -9, g, 3, seed=int(x+20))
    slashes(0, 19.08, h+4.4, .55)
    slashes(0, 11.2, h+1.7, .9)
    for x, y, t in ((-8, 13, 0), (8, 13, 0), (-8, -13.8, 180), (11, -13.8, 180), (17, 4, 90), (-17, 4, 270)):
        point('door', x, y, turn=t)
    point('capture', 0, 2)
    point('spawn', 0, 6)
    point('work.0', 4.6, -7.4, 0, 0)
    point('work.1', -4.6, -7.4, 0, 0)
    point('work.2', 6.4, 2, 0, 0)
    point('post.0', 3, 13.6)
    point('post.1', -3, 13.6)
    point('post.2', 0, -7, g)
    point('stock.0', 14, -11)


@piece('Signal tower: cabins hung in a braced red frame, open below, a lookout at the first deck')
def tower():
    footing(-8, -6, 8, 6, conc, slabs)
    for s in sides:
        for k in sides:
            tier(s*7.4, k*5.4, -1, 40, 1.5, 1.5, 1.1, 1.1, iron, hard=False)
            solid(s*7.4, k*5.4, 5, 1.5, 1.5, 10)
            block(s*7.4, k*5.4, -1, 1.1, 2.4, 2.4, conc)
    g = 5.6
    zs = [g, 13.6, 21.6, 29.6, 37.6]
    for i, z in enumerate(zs):
        for k in sides:
            beam((-7.4, k*5.6, z-.3), (7.4, k*5.6, z-.3), .5, .7, iron)
            beam((k*7.6, -5.4, z-.3), (k*7.6, 5.4, z-.3), .5, .7, iron)
            if i < 4:
                a = 1 if i % 2 else -1
                twin((-7*a, k*5.9, z), (7*a, k*5.9, z+7.4), 1.1, .34, .34)
                twin((k*7.9, -5*a, z), (k*7.9, 5*a, z+7.4), 1, .3, .3)
    slab(-8.6, -6.6, 8.6, 6.6, g, tread, .3, dark, iron, holes=[(-6.1, -5.6, 2, -3.8)])
    stairs(2.05, -4.7, fk.FLOOR, g, 270, dark, hand=ochre, step=tread)
    rail([(2.05, -5.6), (2.05, -3.75), (-6.1, -3.75)], g, ochre)
    parapet(-8.6, -6.6, 8.6, 6.6, g, cream, 1.1, .2, ochre)
    for i, (z, w, d, c) in enumerate(((9, 12, 9, cream), (17, 11, 8.6, red), (25, 12, 9, cream), (32.4, 11, 8.6, red))):
        block(0, 0, z, z+(4.6 if i else 4), w, d, c, bevel=.2)
        for a, b, k in (((w/2, d/2), (-w/2, d/2), 4), ((-w/2, -d/2), (w/2, -d/2), 4), ((w/2, -d/2), (w/2, d/2), 3), ((-w/2, d/2), (-w/2, -d/2), 3)):
            lights(a, b, z+1.3, 1.9, k, 1.9, dim=.3, seed=i*7+k)
        box(0, 0, z+(4.6 if i else 4)+.1, w+.8, d+.8, .24, roof)
    block(0, 1.6, 0, 3.4, 6, 4, cream, bevel=.1)
    lights((3, 3.6), (-3, 3.6), 1.1, 1.4, 2, 2)
    tier(0, 0, 37.6, 39.4, 17, 13, 15, 11, cream, hard=False)
    solid(0, 0, 38.5, 16, 12, 1.8)
    for k in sides:
        with mark('sign'):
            box(0, k*6.2, 42.4, 6.6, .3, 5.4, rust)
        slashes(0, k*6.36, 42.4, 2, 0 if k > 0 else 180)
    box(0, 0, 41, .8, 12, 3, dark)
    mast(6, 3, 39.4, 11)
    mast(-6, -3, 39.4, 8)
    for x in (-6.6, 6.6):
        box(x, 0, 39.9, .7, .7, 1, ember)
    lathe(5, -2.6, [(.3, 39.4), (.3, 41), (1.7, 42), (1.8, 42.1)], cream, 14)
    for x, y, t in ((3, 3.6, 0), (-3, 3.6, 0)):
        lantern(x, y, 3.2, t)
    for s in sides:
        box(s*5, 0, 5.1, 1.2, 1.2, .14, lamp)
    for x, y, t in ((0, 7, 0), (0, -7, 180), (9, 0, 90), (-9, 0, 270)):
        point('door', x, y, turn=t)
    point('post.0', 5, 3, g, 0)
    point('post.1', -5, 3, g, 0)
    point('capture', 5.4, 0)
    point('roof', 0, 4, g)


@piece('Arcade: sixteen metres of the landing ground\'s ring, small stores under a leaning roof')
def arcade():
    # Curved a little, to the 98 m of the ring; the front looks out, the niches in.
    block(0, .4, -2, 5, 16.4, 3.6, pale)
    box(0, 2.35, 1, 16.4, .5, 6, conc, tilt=-6)
    solid(0, 2.3, 1, 16.4, .7, 6)
    slab(-8.2, -2.6, 8.2, 2.7, 5.4, slabs, .4, pale, iron)
    wall((8.2, 2.5), (-8.2, 2.5), 5.4, 1.3, cream, cream, [], .35)
    box(0, 2.5, 6.75, 16.4, .5, .12, iron)
    rail([(-8.1, -2.5), (8.1, -2.5)], 5.4, ochre)
    for i in range(3):
        x = -5.4+i*5.4
        box(x, -1.44, 1.7, 4, .1, 3.4, ink)
        if i % 2 == 0:
            box(x, -1.55, 2.6, 3.8, .2, 1.8, rib)
            block(x-1, -2, 0, 1, 1.4, .8, wood)
        else:
            box(x, -1.52, 1.7, 3.6, .1, 3.2, lit)
            with fine():
                for k in (-1.2, -.4, .4, 1.2):
                    box(x+k, -1.6, 1.7, .09, .1, 3.2, dark)
                box(x, -1.6, 2.4, 3.6, .1, .09, dark)
        with mark('awning'):
            cloth([(x-2, -1.45, 3.9), (x+2, -1.45, 3.9), (x+2, -3.2, 3.2), (x-2, -3.2, 3.2)], (sail, sail2, sail3)[i])
        lantern(x+2.5, -1.4, 3.5, 180, .4)
    for x in (-8.1, -2.7, 2.7, 8.1):
        beam((x, -2.2, -.6), (x, -2.2, 5.1), .5, .6, iron)
        beam((x, 3.3, -1.5), (x, 2.4, 6.6), .7, .6, iron)
    for x in (-5.4, 5.4):
        slashes(x, 2.86, 2.4, 1.1)
    with fine():
        for i in range(8):
            box(-7+i*2, 2.66, 4.6, 1, .08, .5, lit if i % 3 else glass)
    for x in (-8.1, -2.7, 2.7, 8.1):
        solid(x, -2.2, 2.2, .5, .6, 5.4)
    point('work.0', -4.4, -2.9, 0, 180)

# ---- works in the open ------------------------------------------------------------------------------

@piece('Cooling basin: a round quench tank with a rim to walk, a weir and its fall of 4 m')
def basin():
    r, top, wet = 17., 4.6, 3.95
    n = 36
    for i in range(n):
        a, b = math.tau*i/n, math.tau*(i+1)/n
        if i in (8, 9):                                        # the weir, at +Y
            z = wet-.25
        else:
            z = top
        for q, m, z0 in ((r, 1, -3), (r-1.5, -1, 2)):
            face([(q*math.cos(a), q*math.sin(a), z0), (q*math.cos(b), q*math.sin(b), z0), (q*math.cos(b), q*math.sin(b), z), (q*math.cos(a), q*math.sin(a), z)],
                 pale, (m*math.cos(a), m*math.sin(a), 0))
        face([(r*math.cos(a), r*math.sin(a), z), (r*math.cos(b), r*math.sin(b), z), ((r-1.5)*math.cos(b), (r-1.5)*math.sin(b), z), ((r-1.5)*math.cos(a), (r-1.5)*math.sin(a), z)],
             conc if z < top else slabs, (0, 0, 1))
        if i in (8, 9):
            for t in ((a,) if i == 8 else (b,)):
                face([((r-q)*math.cos(t), (r-q)*math.sin(t), h) for q, h in ((0, z), (1.5, z), (1.5, top), (0, top))], pale, (1 if i == 9 else -1, 0, 0))
        if i % 3 == 0 and i not in (8, 9):
            m = (a+b)/2
            box((r+.2)*math.cos(m), (r+.2)*math.sin(m), .6, 1.1, .8, 7.2, conc, 90-math.degrees(m))
    fk.city.hoop(0, 0, 3.6, r+.06, .16, .5, red, 36, flat=True)
    fk.disc_solid(0, 0, r, -3, top, 24, r-1.5)
    fk.disc_solid(0, 0, r-1.4, 0, 3.05, 12)
    shape([((r-1.45)*math.cos(math.tau*i/n), (r-1.45)*math.sin(math.tau*i/n), wet) for i in range(n)], [tuple(range(n))], water)
    with fine():                                               # light on the water where the inflow falls in
        for i in range(3):
            fk.city.hoop(3, -8, wet+.012+i*.004, 1.4+i*1.5, .16, .005, foam, 18, flat=True)
    gone = (84-90, 96-90)
    for q, skip in ((r-.15, 1), (r-1.4, 0)):
        pts = []
        for i in range(n+1):
            t = math.tau*(i+9)/n
            if i in (0, n):
                t += (.22 if i == 0 else -.22)
            pts.append((q*math.cos(t), q*math.sin(t)))
        if skip:                                               # a gap where the stairs come up, at -X
            k = 9
            rail(pts[:k], top, ochre, every=3, hard=False)
            rail(pts[k+1:], top, ochre, every=3, hard=False)
        else:
            rail(pts, top, ochre, every=3, hard=False)
    for i in range(12):
        t = math.tau*(i+.5)/12+math.pi/2
        if 0 < i < 11 and i not in (2, 3):
            solid((r-.15)*math.cos(t), (r-.15)*math.sin(t), top+.55, 8.6, .1, 1.1, 90-math.degrees(t))
    run = (top)/math.tan(math.radians(fk.SLOPE))
    a = math.tau*17.5/n+math.pi/2-math.pi/2
    stairs(-r-.9, -run-.4, 0, top, 0, dark, 1.6, ochre, step=tread)
    slab(-r-1.8, -.4, -r+.3, 1.6, top, tread, .2, dark)
    rail([(-r-1.75, -.4), (-r-1.75, 1.55), (-r+.2, 1.55)], top, ochre)
    beam((-r-1.6, 1.4, -.6), (-r-1.6, 1.4, top-.2), .2, .2, dark, hard=True)
    # The weir and what falls over it.
    w = 2.5
    for s in sides:
        box(s*(w+.25), r+.7, wet-.3, .4, 2.6, 1.3, conc)
    box(0, r+.6, wet-.6, 2*w+.5, 2.4, .5, conc)
    prof = [(r-1.6, wet+.01), (r+1.6, wet-.1), (r+2.3, wet-.6), (r+2.7, wet-1.8), (r+2.9, wet-4)]
    for k in range(4):
        x0, x1 = -w+k*w/2+.04, -w+(k+1)*w/2-.04
        d = (0, .16, .05, .2)[k]
        for (p, z), (q, y) in zip(prof, prof[1:]):
            face([(x0, p+d, z), (x1, p+d, z), (x1, q+d, y), (x0, q+d, y)], foam if p > r else water, (0, .5, 1))
    with fine():
        for i in range(6):
            heap(-2+i*.8, r+3+.2*(i % 2), wet-4.1, .5, .3, foam, i, 6)
    # Inflow and the walkway over the middle.
    pipe([(r+1.4, -8, -.5), (r+1.4, -8, top+1.2), (5, -8, top+1.2), (3, -8, top+.4)], .5, ochre, 9)
    solid(r+1.4, -8, 2.5, 1, 1, 6)
    with fine():
        lathe(3, -8, [(.5, wet), (.36, top+.3)], foam, 8)
    slab(-.9, -r+1.4, .9, 1.4, top, tread, .2, dark)
    slab(-2.2, 1.4, 2.2, 5, top, tread, .2, dark)
    rail([(-.85, -r+1.5), (-.85, 1.45), (-2.15, 1.45), (-2.15, 4.95), (2.15, 4.95), (2.15, 1.45), (.85, 1.45), (.85, -r+1.5)], top, ochre)
    for x, y in ((0, -5), (0, 3.2)):
        beam((x, y, 2), (x, y, top-.2), .5, .5, conc)
    box(0, 3.4, top+.8, 1.6, 1.6, 1.6, ochre, bevel=.1, hard=True)
    lathe(0, 3.4, [(.3, 1.5), (.3, top)], dark, 8)
    for a in (30, 150, 210, 330):
        t = math.radians(a)
        with fine():
            beam(((r-.75)*math.cos(t), (r-.75)*math.sin(t), top), ((r-.75)*math.cos(t), (r-.75)*math.sin(t), top+3.4), .12, .12, dark)
        box((r-.75)*math.cos(t), (r-.75)*math.sin(t), top+3.4, .4, .4, .36, lamp)
    point('door', -r-.9, -run-1.6, turn=180)
    point('work.0', 0, 1.9, top, 0)
    point('post.0', -r+1.7, 5, top, 270)
    point('roof', 0, 2, top)


@piece('Fan cooler: two draught stacks over a louvred box, a catwalk round them')
def cooler():
    for x in (-4.5, 4.5):
        block(x, 0, -.8, 6, 8.4, 8, cream, bevel=.12)
        for s in sides:
            for i in range(6):
                with (fine() if i % 2 else contextlib.nullcontext()):
                    box(x, s*4.05, 1.1+i*.75, 7.2, .3, .1, dark, tilt=s*-30)
        lathe(x, 0, [(3.6, 6), (3.1, 7.6), (3.5, 10)], pale, 20)
        fk.disc_solid(x, 0, 3.5, 6, 10, 8)
        lathe(x, 0, [(3.3, 9.4), (3.3, 9.44)], ink, 20, False)
        fk.city.hoop(x, 0, 9.9, 3.6, .2, .35, red, 20, flat=True)
        with fine():
            for i in range(4):
                box(x, 0, 9.6, 6.6, .3, .1, ochre, i*45)
    box(0, 0, 6.05, 18, 8.6, .22, tread)
    rail([(-8.9, -4.2), (8.9, -4.2), (8.9, 4.2), (-8.9, 4.2), (-8.9, -4.2)], 6.15, ochre)
    stairs(9.75, -4.4, 0, 6.1, 0, dark, 1.4, ochre, step=tread)
    for y in (-2, 0, 2):
        pipe([(-9.6, y, -.3), (-9.6, y, 3), (-8.6, y, 3)], .4, ochre, 8)


@piece('Three stacks on one breeching, 38 m')
def stacks():
    block(0, 0, -1, 5, 20, 7, soot)
    box(0, 0, 5.2, 20.6, 7.6, .5, iron)
    for x in (-6.6, 0, 6.6):
        chimney(x, 0, 5, 38-abs(x-1)*.5, 2., rust if x else soot, 5)
        for s in sides:
            pane_ = [(x-1.6, s*3.53, 1), (x+1.6, s*3.53, 1), (x+1.6, s*3.53, 3.4), (x-1.6, s*3.53, 3.4)]
            face(pane_, ember, (0, s, 0))
            with fine():
                for i in range(6):
                    box(x-1.5+i*.6, s*3.6, 2.2, .14, .16, 2.6, dark)
                box(x, s*3.6, 3.6, 4, .3, .3, iron)
    for s in sides:
        beam((-6.6, s*1.9, 20), (6.6, s*1.9, 20), .3, .4, iron)
        beam((-6.6, s*1.8, 29), (6.6, s*1.8, 29), .3, .4, iron)
        twin((-5, s*1.9, 20.6), (-1.6, s*1.8, 28.6), .6, .2, .2)
        twin((5, s*1.9, 20.6), (1.6, s*1.8, 28.6), .6, .2, .2)
    for z in (12, 24, 33):
        for x in (-6.6, 0, 6.6):
            fk.city.hoop(x, 0, z, 2.5, .8, .1, tread, 14, flat=True)
            with fine():
                fk.city.hoop(x, 0, z+1, 2.86, .07, .07, ochre, 14, flat=True)
    pipe([(10.8, -2, -.4), (10.8, -2, 4), (10.8, 2, 4), (10.8, 2, -.4)], .5, ochre, 8)
    for x in (-6.6, 0, 6.6):
        box(x, 0, 38.6-abs(x-1)*.5, .3, .3, .8, ember)


@piece('Blast stove: a banked furnace with its hot ring, bell and skip hoist')
def stove():
    lathe(0, 0, [(5.2, -1), (5, 2.4)], conc, 16, False, hard=True)
    lathe(0, 0, [(4.2, 2.4), (4.7, 6.5), (3.2, 13), (2.4, 19), (2.4, 20)], rust, 18, hard=True)
    lathe(0, 0, [(4.42, 3.4), (4.6, 5)], ember, 18, False)
    for z, r in ((3, 4.6), (5.2, 4.8), (7.4, 4.75), (10.6, 4), (13, 3.5), (16, 3)):
        lathe(0, 0, [(r, z), (r, z+.4)], iron, 18, False)
    fk.city.hoop(0, 0, 8.4, 5.6, .8, .8, ochre, 20, flat=True)
    for i in range(6):
        a = math.tau*(i+.5)/6
        with fine():
            pipe([(5.5*math.cos(a), 5.5*math.sin(a), 8.2), (5.3*math.cos(a), 5.3*math.sin(a), 5.6), (4.5*math.cos(a), 4.5*math.sin(a), 5)], .22, ochre, 6)
    for i in range(4):
        a = math.tau*(i+.5)/4
        beam((6*math.cos(a), 6*math.sin(a), -.6), (3.1*math.cos(a), 3.1*math.sin(a), 19.4), .5, .5, iron)
        solid(5.7*math.cos(a), 5.7*math.sin(a), 1.5, .8, .8, 3)
    fk.city.hoop(0, 0, 14, 4.1, 1.4, .14, tread, 18, flat=True)
    with fine():
        for z in (.55, 1.05):
            fk.city.hoop(0, 0, 14+z, 4.7, .07, .07, ochre, 18, flat=True)
    lathe(0, 0, [(3.6, 20), (3.6, 20.4), (1.6, 23), (1.6, 24.4)], cream, 14, False)
    for s in sides:
        pipe([(s*1.4, 0, 21), (s*2.6, 0, 26), (0, 0, 28.6), (0, -.4, 28.8)], .45, rust, 8)
    girder((0, 6.4, .6), (0, 2.4, 22), 1.6, 9, .3, iron)
    girder((1.6, 6.4, .6), (1.6, 2.4, 22), 1.6, 9, .3, iron)
    box(.8, 5.2, 7.2, 1.3, 1.7, 1.4, ochre, tilt=100)
    block(4.6, 4.6, 0, 1.1, 2.4, 2, slabs)
    mast(0, 0, 24.4, 5)


@piece('Covered conveyor, twelve metres of it at 6 m: a truck passes below')
def belt():
    _belt(-6, 6, 6.2, 6.2)
    for s in sides:
        beam((-6, s*2.4, -.8), (-6, s*1.4, 5.8), .4, .4, iron, hard=True)
        block(-6, s*2.5, -.8, .5, 1.1, 1.1, conc)
    beam((-6, -2, 2.6), (-6, 2, 2.6), .25, .3, iron)
    twin((-6, -2, .6), (-6, 1.6, 5.6), .5, .16, .16)


def _belt(x0, x1, z0, z1):
    long, a = math.hypot(x1-x0, z1-z0), math.degrees(math.atan2(z1-z0, x1-x0))
    m, z = (x0+x1)/2, (z0+z1)/2
    up = Vector((-math.sin(math.radians(a)), 0, math.cos(math.radians(a))))
    at = lambda q, y=0: tuple(Vector((m, y, z))+up*q)
    box(*at(-.1), long, 2.7, .3, dark, roll=-a)
    solid(*at(1.15), long, 3, 2.7, roll=-a)
    for s in sides:
        box(*at(.75, s*1.35), long, .12, 1.5, rib, roll=-a)
        box(*at(1.75, s*1.36), long, .06, .6, lit, roll=-a)
        for q in (-.15, 2.1):
            box(*at(q, s*1.42), long+.06, .24, .24, iron, roll=-a)
        n = round(long/2)
        with fine():
            for i in range(n+1):
                p = Vector(at(1, s*1.43))+Vector((math.cos(math.radians(a)), 0, math.sin(math.radians(a))))*(i/n-.5)*long
                box(*p, .14, .16, 2.2, iron, roll=-a)
        w = math.hypot(1.6, .5)
        for k in (0,):
            c0, c1 = Vector(at(2.2, s*1.6)), Vector(at(2.75, 0))
            d = Vector((math.cos(math.radians(a)), 0, math.sin(math.radians(a))))*long/2
            face([c0-d, c0+d, c1+d, c1-d], roof, (0, s, 2))
    box(*at(-.5, .9), long, .14, .14, ochre, roll=-a)


@piece('Covered conveyor on a truss, a span of 24 metres over a road')
def beltspan():
    _belt(-12, 12, 6.2, 6.2)
    for s in sides:
        girder((-12, s*1.75, 8.9), (12, s*1.75, 8.9), 3.2, 8, .3, iron, start=0 if s > 0 else 1)
        for x in (-12, 11.4):
            beam((x, s*2.6, -.8), (x, s*1.6, 5.6), .45, .45, iron, hard=True)
            block(x, s*2.7, -.8, .5, 1.2, 1.2, conc)
        box(0, s*1.95, 7.3, 7, .1, 1.5, rust)
        slashes(-2, s*2.02, 7.3, .5, 0 if s > 0 else 180)
        slashes(2, s*2.02, 7.3, .5, 0 if s > 0 else 180)
    for i in range(9):
        with fine():
            beam((-12+3*i, -1.75, 8.9), (-12+3*i, 1.75, 8.9), .2, .2, iron)
    solid(0, 0, 7.3, 24, 3.8, 3.4)


@piece('Covered conveyor that climbs from the ground to 6 m')
def beltrise():
    _belt(-6, 6, .7, 6.2)
    block(-6.4, 0, -.8, 1.6, 2.6, 3.4, conc)
    tier(-7, 0, 1.6, 3.2, 1.8, 2.2, 3, 3.2, rust)
    for s in sides:
        beam((1, s*2, -.8), (1, s*1.4, 3.4), .3, .3, iron, hard=True)


@piece('Transfer house: belts meet in it, 11 m')
def transfer():
    for a in sides:
        for b in sides:
            beam((a*2.5, b*2.5, -.8), (a*2.5, b*2.5, 5), .5, .5, iron, hard=True)
    for k in sides:
        twin((-2.4, k*2.5, .4), (2.4, k*2.5, 4.6), .7, .2, .2)
        twin((k*2.5, 2.4, .4), (k*2.5, -2.4, 4.6), .7, .2, .2)
    block(0, 0, 5, 10.4, 6, 6, red)
    ribs((3, 3), (-3, 3), 5, 10.4, 1.5)
    ribs((-3, -3), (3, -3), 5, 10.4, 1.5)
    for a, b in (((3, -3), (3, 3)), ((-3, 3), (-3, -3)), ((3, 3), (-3, 3))):
        lights(a, b, 8.6, 1.2, 2, 1.8)
    tier(0, 0, 10.4, 11.4, 6.8, 6.8, 4.6, 4.6, roof, hard=False)
    tier(0, 0, 2.4, 5, 1.2, 1.2, 3.4, 3.4, rust)
    heap(0, 0, 0, 2, 1.6, ore, 4)
    for i, (down, speed) in enumerate(((1.7, 260), (1.85, 330), (1.75, 290))):       # what falls onto it; at rest it lies in the heap
        with fk.moving('step', 'z', down, 0, 0, -speed, work=True):
            for j in range(3):
                a = (i*3+j)*2.4
                box(.42*math.cos(a)*(j+1)/3, .42*math.sin(a)*(j+1)/3, .65+j*.2, .2, .17, .15, (ore, earth)[j % 2], a*40, 20)
    solid(0, 0, .5, 2.6, 2.6, 1)
    unit(1.6, 1.6, 11, 1.2, 1.2, .8, hard=False)


@piece('Pipe rack, twelve metres: a truck passes below')
def pipes():
    for s in sides:
        beam((-6, s*1.7, -.8), (-6, s*1.7, 6.6), .3, .3, iron, hard=True)
        block(-6, s*1.7, -.8, .35, .8, .8, conc)
    for z in (5.3, 6.4):
        beam((-6, -1.9, z), (-6, 1.9, z), .26, .26, iron)
    for y, z, r, c in ((-1.1, 5.75, .34, ochre), (0, 5.65, .24, dark), (1.05, 5.7, .28, ochre), (-.7, 6.75, .22, cream), (.6, 6.85, .32, rust)):
        fk.sk.tube([(-6, y, z), (6, y, z)], r, c, 9, smooth=True)
        with fine():
            for x in (-5.4, 0, 5.4):
                fk.sk.tube([(x-.07, y, z), (x+.07, y, z)], r*1.35, c, 9)
    solid(0, 0, 6.2, 12, 3, 1.6)


@piece('Pipe riser: where a rack comes down to the ground')
def pipesend():
    for s in sides:
        beam((-1.5, s*1.7, -.8), (-1.5, s*1.7, 6.6), .3, .3, iron, hard=True)
    for z in (5.3, 6.4):
        beam((-1.5, -1.9, z), (-1.5, 1.9, z), .26, .26, iron)
    for y, z, r, c in ((-1.1, 5.75, .34, ochre), (0, 5.65, .24, dark), (1.05, 5.7, .28, ochre), (-.7, 6.75, .22, cream), (.6, 6.85, .32, rust)):
        x = .4+(z-5.6)*.9
        pipe([(-1.5, y, z), (x, y, z), (x, y, -.4)], r, c, 9)
    block(.9, 0, -.4, .3, 2.4, 3.4, conc)
    solid(.8, 0, 2.6, 1.6, 2.8, 5)
    for y in (-1.1, 1.05):
        with fine():
            lathe_x(1, y, 1.6, .4, .1, red, 10)


@piece('Yard wall, eight metres')
def wall8():
    block(0, 0, -1, 2.9, 8, .4, conc)
    box(0, 0, 2.95, 8, .56, .14, ochre)
    for x in (-3.9, 0, 3.9):
        block(x, 0, -1, 3.3, .5, .7, iron)
        beam((x, -1.2, -.2), (x, -.3, 2.4), .24, .24, iron)
    for x in (-1.95, 1.95):
        box(x, 0, 1.4, 3.2, .48, 1.7, pale)


@piece('Retaining wall, eight metres long and four high, a railing on top')
def retain():
    tier(0, -.5, -1.2, 3.95, 8.02, 1.8, 8.02, 1., conc, dy=-.4)
    box(0, -.9, 4., 8.02, 1.3, .24, pale)
    solid(0, -.9, 4, 8, 1.3, .24)
    for x in (-3, 1):
        beam((x, .62, -.8), (x, -.25, 3.8), .5, .5, iron)
    with fine():
        for x in (-1, 3):
            pipe([(x, .1, 1), (x, .75, .9)], .16, dark, 7)
            box(x, .32, .1, .5, .04, 1.6, rust, tilt=-9)
    rail([(-4, -.5), (4, -.5)], 4.12, ochre)


@piece('Retaining corner, four metres high')
def retainend():
    tier(0, 0, -1.2, 4.12, 2.6, 2.6, 2, 2, conc)
    box(0, 0, 4.2, 2.3, 2.3, .22, pale)
    box(0, 0, 4.9, .5, .5, 1.2, iron)
    box(0, 0, 5.7, .34, .34, .4, lamp)


@piece('Broad steps up a terrace of four metres')
def steps():
    run = 4/math.tan(math.radians(33.))
    stairs(0, run/2, 0, 4, 180, conc, 4.2, ochre, step=slabs, shut=True, slope=33.)
    for s in sides:
        tier(s*2.7, 0, -1.2, 4.1, 1, run+.6, 1, run+.6, pale, hard=False)
        solid(s*2.7, 0, 1.5, 1, run+.6, 5.2)
        box(s*2.7, 0, 4.18, 1.2, run+.8, .18, iron)
        box(s*2.7, run/2-.4, 5, .16, .16, 1.6, dark)
        box(s*2.7, run/2-.4, 5.9, .36, .36, .44, lamp)
    slab(-2.1, -run/2-1, 2.1, -run/2, 4, slabs, .5, conc)


@piece('Road edge: a striped steel barrier, eight metres')
def guard():
    for x in (-3, 0, 3):
        block(x, 0, -.6, 1, .24, .34, dark, hard=False)
    for i in range(8):
        box(-3.5+i, .2, .78, 1, .12, .42, ochre if i % 2 else ink)
    bar((-4, .2, .3), (4, .2, .3), .06, dark, 6)
    solid(0, .16, .55, 8, .3, 1.1)


@piece('Yard lamp with twin arms')
def lamppost():
    block(0, 0, -1.4, .9, .8, .8, conc)
    beam((0, 0, .9), (0, 0, 7), .2, .2, iron)
    solid(0, 0, 3, .3, .3, 6)
    for s in sides:
        beam((0, 0, 5.8), (s*1.7, 0, 6.9), .1, .1, iron)
        beam((0, 0, 7), (s*1.9, 0, 7), .1, .12, dark)
        box(s*1.7, 0, 6.8, .5, .4, .14, dark)
        box(s*1.7, 0, 6.5, .3, .3, .46, lamp)
        with fine():
            for a in (-.17, .17):
                box(s*1.7+a, 0, 6.5, .03, .36, .5, dark)
    with mark('banner'):
        cloth([(.18, 0, 5.4), (.95, 0, 5.4), (.95, 0, 3.3), (.565, 0, 3), (.18, 0, 3.3)], sail)
        for q in sides:
            for i in sides:
                m = .565+i*.13
                face([(m-.15*q*1, q*.02, 4.1), (m-.05*q, q*.02, 4.1), (m+.15*q, q*.02, 4.7), (m+.05*q, q*.02, 4.7)], bone, (0, q, 0))


@piece('Floodlight mast, sixteen metres')
def flood():
    block(0, 0, -.6, 1.1, 1.6, 1.6, conc)
    for a in sides:
        for b in sides:
            beam((a*.5, b*.5, 1), (a*.22, b*.22, 15), .12, .12, iron)
    with fine():
        for i in range(7):
            z = 1.4+i*2
            k = .5-.28*(z-1)/14
            q = .5-.28*(z+1)/14
            for s in sides:
                beam((-k, s*k, z), (q, s*q, z+2), .07, .07, iron)
                beam((s*k, -k, z), (s*q, q, z+2), .07, .07, iron)
    solid(0, 0, 4, 1, 1, 8)
    box(0, 0, 15.1, 2.6, 2.6, .2, dark)
    for t in range(4):
        r = fk._turned(90*t)
        for k in (-.6, .6):
            p = r @ Vector((k, 1.25, 0))
            box(p.x, p.y, 15.7, .9, .3, .7, dark, 90*t, tilt=-20)
            q = r @ Vector((k, 1.44, 0))
            box(q.x, q.y, 15.62, .76, .06, .56, lamp, 90*t, tilt=-20)


def produce(x, y, z, c, seed=1, w=.9, d=.6):
    """A tray of round things."""
    box(x, y, z+.1, w, d, .2, wood)
    rng = random.Random(seed)
    with fine():
        for i in range(4):
            for j in range(2):
                p, q = x+(i-1.5)*w*.23, y+(j-.5)*d*.42
                r = .1+rng.uniform(-.01, .02)
                lathe(p, q, [(0, z+.16), (r, z+.24), (r*.8, z+.33), (0, z+.37)], c, 6)


def _canopy(w, d, z, cs, dip=.5, back=.5):
    """A swagged cloth roof on four poles, higher behind."""
    n = 6
    for i in range(n):
        for j in range(3):
            def h(a, b):
                return z+back*b-dip*math.sin(math.pi*a)*(.35+.4*math.sin(math.pi*b))*.6
            a0, a1, b0, b1 = i/n, (i+1)/n, j/3, (j+1)/3
            cloth([((a-.5)*w, (.5-b)*d, h(a, b)) for a, b in ((a0, b0), (a1, b0), (a1, b1), (a0, b1))], cs[(i//(n//len(cs) if len(cs) < 4 else 1)) % len(cs)])
        a0, a1 = i/n, (i+1)/n
        cloth([((a0-.5)*w, d/2, h(a0, 0)), ((a1-.5)*w, d/2, h(a1, 0)), ((a1-.5)*w, d/2, h(a1, 0)-.28), ((a0-.5)*w, d/2, h(a0, 0)-.34)], cs[(i//(n//len(cs) if len(cs) < 4 else 1)) % len(cs)], (0, 1, 0))


@piece('Market stall: fruit under a red awning')
def stall():
    with mark('awning'):
        _canopy(5, 3.6, 2.9, (sail, sail2, sail))
    for a in sides:
        beam((a*2.4, 1.7, 0), (a*2.4, 1.7, 2.9), .09, .09, dark, hard=True)
        beam((a*2.4, -1.7, 0), (a*2.4, -1.7, 3.4), .09, .09, dark, hard=True)
    solid(0, .9, .5, 4.4, 1, 1)
    box(0, .9, .8, 4.4, 1, .08, wood)
    box(0, 1.38, .4, 4.4, .06, .8, red)
    for i, c in enumerate((sail, sail3, moss, red)):
        produce(-1.6+i*1.06, 1, .86, c, i)
    for i in range(3):
        crate(-1.7+i*1.2, -1.2, 0, .8 if i != 1 else .6, (wood, ochre, wood)[i], 10*i)
        produce(-1.7+i*1.2, -1.2, (.8, .6, .8)[i], (moss, sail3, sail)[i], i+5, .7, .6)
    box(0, 1.5, 2.5, .24, .24, .36, lamp)
    with fine():
        bar((0, 1.5, 2.7), (0, 1.5, 3), .02, ink, 4)
    point('work.0', 0, -.1, 0, 0)


@piece('Market stall: tools and parts under a saffron awning')
def stalltools():
    with mark('awning'):
        _canopy(4.4, 3.4, 2.8, (sail3, sail2))
    for a in sides:
        beam((a*2.1, 1.6, 0), (a*2.1, 1.6, 2.8), .09, .09, dark, hard=True)
        beam((a*2.1, -1.6, 0), (a*2.1, -1.6, 3.3), .09, .09, dark, hard=True)
    bench_(0, .8, 0, 3.8, seed=9)
    box(0, -1.5, 1.7, 3.9, .08, 1.6, wood)
    solid(0, -1.5, 1.3, 4, .2, 2.6)
    rng = random.Random(2)
    with fine():
        for i in range(12):
            x, z = -1.7+(i % 6)*.68, 1.3+(i//6)*.75
            box(x, -1.43, z, rng.uniform(.08, .3), .08, rng.uniform(.3, .55), rng.choice((dark, iron, ochre, rust)), roll=rng.uniform(-30, 30))
    crate(-1.5, -.7, 0, .7, iron)
    box(1.4, 1.4, 2.4, .24, .24, .36, lamp)
    point('work.0', 0, -.4, 0, 0)


@piece('Checkpoint: a booth, a boom and blocks across half a road')
def checkpoint():
    footing(-1.6, -1.6, 1.6, 1.6, conc, slabs)
    wall((1.6, 1.45), (-1.6, 1.45), 0, 2.9, cream, pale, [window(0, 2, 1.2, 1.1)], .3)
    wall((-1.6, -1.45), (1.6, -1.45), 0, 2.9, cream, pale, [door(0, 1.4, 2.4)], .3)
    wall((1.45, -1.6), (1.45, 1.6), 0, 2.9, cream, pale, [window(0, 1.8, 1.2, 1.1)], .3)
    wall((-1.45, 1.6), (-1.45, -1.6), 0, 2.9, cream, pale, [window(0, 1.8, 1.2, 1.1, pane=lit)], .3)
    skirt(-1.6, -1.6, 1.6, 1.6, .9, c=red, gaps=[('s', -.9, .9)])
    slab(-2.1, -2.1, 2.1, 2.1, 3.1, roof, .24, pale, iron)
    unit(0, 0, 3.1, 1.2, 1, .7)
    slashes(0, 1.62, .62, .32)
    block(3.1, 1.2, -.3, 1.2, .6, .6, ochre)
    up = Vector((2.6, 0, 6))                                   # the boom, up
    beam(Vector((3.1, 1.2, 1)), Vector((3.1, 1.2, 1))+up, .16, .16, bone)
    with fine():
        for i in range(4):
            beam(Vector((3.1, 1.2, 1))+up*(.12+i*.23), Vector((3.1, 1.2, 1))+up*(.23+i*.23), .18, .18, red)
    box(5.7, 1.2, 7.1, .3, .3, .3, lamp)
    for x, y in ((-3.6, 1), (-3.6, -2)):
        tier(x, y, -.3, 1.1, 1.1, 2.4, .6, 2.2, conc)
    point('post.0', 2.4, 2.6)
    point('work.0', 0, 0)


@piece('City gate: the name over the road between twin diagonals')
def portal():
    for s in sides:
        beam((s*8.4, 0, -.8), (s*7.2, 0, 8.6), .9, .9, iron)
        beam((s*10.8, 0, -.8), (s*9.6, 0, 8.6), .7, .7, iron)
        solid(s*8, 0, 2.5, 1.2, .9, 5)
        solid(s*10.4, 0, 2.5, 1, .8, 5)
        for t in (.2, .45, .7):
            p = Vector((s*8.4, 0, -.8)).lerp(Vector((s*7.2, 0, 8.6)), t)
            beam(p, p+Vector((s*2.4, 0, 0)), .3, .3, iron)
        block(s*9.4, 0, -1, .8, 4.6, 2, conc)
        lantern(s*7.4, 0, 5.4, 0, .8)
    girder((-9.6, 0, 9), (9.6, 0, 9), 2, 10, .45)
    with mark('sign'):
        box(0, 0, 10.4, 13, .5, 1.9, rust)
    for t in (0, 180):
        letters('RED TRESTLE', 0, .3 if t == 0 else -.3, 10.4, 1.7, t, bone)
    for s in sides:
        box(s*9.6, 0, 9.7, .4, .4, .8, ember)


@piece('Road sign with arms')
def sign():
    block(0, 0, -.4, .4, .6, .6, conc, hard=False)
    beam((0, 0, .3), (0, 0, 3.6), .14, .14, iron)
    solid(0, 0, 1.6, .2, .2, 3.2)
    with mark('sign'):
        for i, (z, t) in enumerate(((3.2, 0), (2.7, 0), (2.2, 90))):
            box(.5 if t == 0 else 0, 0 if t == 0 else .5, z, 1.7, .08, .42, (rust, red, rust)[i], t)
            with fine():
                r = fk._turned(t)
                for q in sides:
                    n = r @ Vector((0, q*.05, 0))
                    box(.5*(t == 0)+n.x, .5*(t != 0)+n.y, z, 1.1, .02, .1, bone, t)


@piece('Truck hoppers: three bins on red legs over a lane, a deck round them')
def hopper():
    for x in (-5.4, 0, 5.4):
        tier(x, 0, 7.4, 12.4, 1.6, 1.6, 5, 5.6, (red, cream, red)[int(x/5.4)+1])
        box(x, 0, 12.6, 5.3, 6, .5, iron)
        heap(x, 0, 12.4, 2.2, 1.4, (ore, earth, ore)[int(x/5.4)+1], int(x)+9)
        box(x, 0, 6.9, 1.8, 1.8, 1, dark, hard=True)
        box(x, 0, 6.35, 2.1, 2.1, .2, ochre)
        slashes(x, 2.05, 10, .7) if x == 0 else None
    for x in (-8.1, -2.7, 2.7, 8.1):
        for s in sides:
            beam((x, s*3.7, -.8), (x, s*2.9, 12), .45, .45, iron)
            solid(x, s*3.6, 2.4, .5, .6, 5.4)
            block(x, s*3.75, -.8, .5, 1, 1, conc)
        beam((x, -3.3, 5.9), (x, 3.3, 5.9), .35, .4, iron)
    for s in sides:
        for a, b in ((-8.1, -2.7), (8.1, 2.7)):
            twin((a, s*3.6, .8), (b, s*3.3, 5.6), .7, .22, .22)
    slab(-8.8, 3, 8.8, 4.8, 6, tread, .2, dark)
    slab(-8.8, -4.8, 8.8, -3, 6, tread, .2, dark)
    slab(7.4, -3, 8.8, 3, 6, tread, .2, dark)
    rail([(-8.75, 4.75), (8.75, 4.75), (8.75, -4.75), (-8.75, -4.75), (-8.75, -3.1)], 6, ochre)
    run = 6/math.tan(math.radians(fk.SLOPE))
    stairs(-8.8-run, 4, 0, 6, 90, dark, 1.5, ochre, step=tread)
    point('work.0', 0, 4.1, 6, 180)
    point('post.0', 6, 4.1, 6, 0)
    for i in range(3):
        point(f'stock.{i}', -6+i*2, 7)


@piece('Two silos and their feed')
def silo():
    for s in sides:
        lathe(s*3, 0, [(2.7, -.6), (2.7, 9.6), (2.1, 10.8), (.5, 11.5), (0, 11.5)], cream, 18, hard=True)
        for z in (1.2, 3.6, 6, 8.4):
            with fine():
                lathe(s*3, 0, [(2.76, z), (2.76, z+.16)], dark, 18, False)
        lathe(s*3, 0, [(2.79, 6.4), (2.79, 7.6)], red, 18, False)
        pipe([(s*3, 0, 11.4), (s*3, 0, 12.6), (0, 0, 12.6)], .3, ochre, 8)
    beam((0, 0, -.6), (0, 0, 13), .5, .5, iron)
    with fine():
        for i in range(24):
            box(0, 2.1, .4+i*.45, .5, .05, .05, ochre)
        for s in sides:
            beam((s*.27, 2.1, 0), (s*.27, 2.1, 12), .06, .06, ochre)
    slab(-3, -.7, 3, .7, 11.6, tread, .12, dark)


@piece('Gas holder: a sphere on legs with a stair round it')
def gas():
    r, z = 5.6, 7.4
    n = 9
    lathe(0, 0, [(r*math.sin(math.pi*i/n), z-r*math.cos(math.pi*i/n)) for i in range(n+1)], cream, 20)
    fk.disc_solid(0, 0, r*.95, z-3, z+3, 8)
    fk.disc_solid(0, 0, r*.62, z-5.3, z+5.3, 8)
    for q in (-2.8, 0, 2.8):
        k = math.sqrt(r*r-q*q)
        fk.city.hoop(0, 0, z+q, k+.03, .12, .2, rust if q else red, 24, flat=True)
    for i in range(8):
        a = math.tau*i/8
        beam((r*1.02*math.cos(a), r*1.02*math.sin(a), -.8), (r*.96*math.cos(a), r*.96*math.sin(a), z), .36, .36, iron)
        solid(r*1.02*math.cos(a), r*1.02*math.sin(a), 1.5, .4, .4, 3.4)
        with fine():
            b = a+math.tau/8
            beam((r*math.cos(a), r*math.sin(a), .6), (r*math.cos(b), r*math.sin(b), 4), .08, .08, dark)
    with fine():
        for i in range(26):
            f = i/25
            a, h = math.radians(-40+230*f), 1+f*(z+r-1)
            k = math.sqrt(max(.4, r*r-(h-z)**2))+.6 if h > z else r+.6
            box(k*math.cos(a), k*math.sin(a), h, 1.1, .5, .07, tread, -math.degrees(a))
            box((k+.5)*math.cos(a), (k+.5)*math.sin(a), h+.5, .05, .05, 1, ochre)
    fk.city.hoop(0, 0, z+r*.94, 1.8, .07, .07, ochre, 14, flat=True)
    box(0, 0, z+r+.4, .8, .8, .8, ochre)
    mast(0, 0, z+r, 3)


@piece('Fuel tank on a cradle')
def tank():
    fk.sk.tube([(-3.4, 0, 2.2), (3.4, 0, 2.2)], 1.45, cream, 16, smooth=True)
    for s in sides:
        fk.sk.tube([(s*3.4, 0, 2.2), (s*3.8, 0, 2.2)], 1.1, cream, 16)
        block(s*2.2, 0, -.4, 1.1, .7, 2.4, conc)
        with fine():
            fk.sk.tube([(s*2.2-.12, 0, 2.2), (s*2.2+.12, 0, 2.2)], 1.5, red, 16)
    solid(0, 0, 2.2, 7.4, 2.6, 2.9)
    pipe([(1, 0, 3.4), (1, 0, 4.1), (1, 2, 4.1), (1, 2, -.2)], .16, ochre, 7)
    letters('FUEL', 0, 1.47, 2.3, .8, 0, rust)


@piece('Gantry crane: a span of 24 m on two rails')
def gantry():
    z = 10
    for s in sides:
        for y in (-3, 3):
            beam((s*12, y, .7), (s*12, y*.35, z), .6, .6, iron)
            block(s*12, y, .06, .9, .8, 1.8, ochre)
            solid(s*12, y*.9, 2.6, .8, .8, 4.6)
        beam((s*12, -2.4, 3), (s*12, 2.4, 3), .35, .4, iron)
        beam((s*12, -1.9, 6), (s*12, 1.9, 6), .3, .35, iron)
        box(s*12, 0, .1, .3, 16, .16, dark)
        twin((s*11.7, 0, 5.4), (s*8.6, 0, z), .7, .28, .28)
    for y in (-1.1, 1.1):
        girder((-14, y, z+1.6), (14, y, z+1.6), 1.6, 14, .34, webs=(1,))
    box(3, 0, z+2.1, 2.6, 3, .8, ochre)
    box(3, 1, z+2.9, 1.4, 1, .8, cream)
    block(-10.4, 0, z-3, z-.6, 1.8, 2, cream)
    lights((-9.5, -1), (-9.5, 1), z-2.2, 1, 1, 1.5)
    with fine():
        for q in (-.3, .3):
            bar((3, q, z), (3, q, 5.4), .04, ink, 4)
        rail([(-13.8, 1.5), (13.8, 1.5)], z+1.7, ochre, every=3.4, hard=False)
    box(3, 0, 5.2, .7, .9, .6, ochre)
    beam((1, 0, 4.7), (5, 0, 4.7), .24, .3, dark)
    for q in sides:
        with fine():
            bar((3+q*1.9, 0, 4.6), (3+q*1.5, 0, 3.7), .03, ink, 4)
    box(3, 0, 3.4, 5, .9, .5, rust)
    solid(3, 0, 3.4, 5, .9, .5)
    slashes(0, 1.35, z+.9, .6)


@piece('Crates and drums under a net: cover, and stock')
def crates():
    crate(-1, -.3, 0, 1.4)
    crate(.45, -.4, 0, 1.2, iron, 8)
    crate(-.5, -.35, 1.4, 1.1, wood, 15)
    crate(1.6, .6, 0, .9, ochre, -12)
    for x, y, c in ((-1.4, 1, rust), (-.7, 1.1, red), (1.5, -.7, dark)):
        lathe(x, y, [(.32, 0), (.34, .45), (.32, .9)], c, 10, False)
        solid(x, y, .45, .6, .6, .9)


@piece('Coils of strip on chocks')
def coils():
    for i, x in enumerate((-2.2, 0, 2.2)):
        coil(x, 0, .1, 1, 1.6, (dark, rust, dark)[i])
        box(x, 0, .08, 1.9, 1.2, .16, wood)
    coil(-1.1, 0, 1.86, .95, 1.5, dark)
    coil(1.1, 0, 1.86, .95, 1.5, rust)


@piece('Stacked girders and billets')
def beams():
    for j in range(3):
        for s in (-1.8, 1.8):
            box(s, 0, .07+j*.64, .2, 2.2, .14, wood)
        for i in range(4-j % 2):
            y = -.8+i*.54+(j % 2)*.27
            c = (iron, rust, dark)[(i+j) % 3]
            for z, w, h in ((.17, .4, .06), (.38, .07, .36), (.58, .4, .06)):
                box(0, y, j*.64+z, 6, w, h, c)
    solid(0, 0, .95, 6, 2.2, 1.9)


@piece('Freight box, six metres')
def freight():
    box(0, 0, 1.4, 6, 2.5, 2.6, red, hard=True)
    ribs((3, -1.25), (3, 1.25), .2, 2.6, .5, out=.08, w=.1)
    ribs((-3, 1.25), (-3, -1.25), .2, 2.6, .5, out=.08, w=.1)
    for s in sides:
        with fine():
            for i in range(11):
                box(-2.75+i*.55, s*1.28, 1.4, .2, .07, 2.3, red)
        for x in (-2.95, 2.95):
            box(x, s*1.2, 1.4, .18, .18, 2.8, dark)
    slashes(1.6, 1.33, 1.5, .5)
    letters('KL 07', -1.2, 1.33, 1.8, .6, 0, bone)


@piece('Open freight box with ore in it')
def skip():
    box(0, 0, .85, 5, 2.4, 1.5, rust, hard=True)
    for s in sides:
        box(0, s*1.24, 1.55, 5.2, .16, .2, ochre)
        box(s*2.54, 0, 1.55, .16, 2.6, .2, ochre)
        with fine():
            for i in range(6):
                box(-2.2+i*.88, s*1.25, .85, .16, .12, 1.4, dark)
    heap(0, 0, 1.45, 2, .8, ore, 6, 9, .5)


@piece('Ore wagon on a length of rail')
def cart():
    _rails(-3, 3)
    tier(0, 0, .75, 1.95, 2.2, 1.2, 3.1, 1.9, red)
    box(0, 0, 1.98, 3.2, 2, .12, dark)
    heap(0, 0, 1.9, 1.45, .7, ore, 2, 9, .6)
    box(0, 0, .6, 2.9, 1, .24, dark)
    for x in (-.85, .85):
        for s in sides:
            fk.sk.tube([(x, s*.62, .42), (x, s*.76, .42)], .32, dark, 12)
        with fine():
            box(x, 0, 1.4, .14, 2, 1.2, dark)


def _rails(x0, x1):
    for i in range(round((x1-x0)/.75)):
        with fine():
            box(x0+.375+i*.75, 0, .02, .24, 1.9, .1, wood)
    for s in sides:
        box((x0+x1)/2, s*.69, .11, x1-x0, .08, .1, dark)


@piece('Mine rails, eight metres')
def rails():
    _rails(-4, 4)
    solid(0, 0, -.05, 2.2, 8, .2)


@piece('Mine portal: timber and red steel in the rock, rails out of the dark')
def adit():
    for s in sides:
        tier(s*4.6, -1, -1, 6.4, 4.4, 5, 3.4, 4, conc)
        beam((s*2.4, 1.7, -.4), (s*2, 1.7, 4.4), .5, .5, iron, hard=True)
        beam((s*2.4, 0, -.4), (s*2, 0, 4.4), .4, .4, wood)
        lantern(s*2.4, 1.9, 3.6, 0)
    box(0, 1.7, 4.6, 5, .6, .7, iron)
    block(0, -1, 4.9, 7, 13, 4.4, conc)
    box(0, 1.35, 7, 13.4, .5, .3, ochre)
    box(0, -2.4, 2.3, 4.6, .1, 5, ink)
    solid(0, -2.6, 2.3, 4.6, .3, 5)
    slashes(0, 1.32, 5.9, .7)
    for i in range(8):
        box(0, -2+i*.75, .03, 1.9, .24, .1, wood)
    for s in sides:
        box(s*.69, .7, .11, .08, 6, .1, dark)
    point('door', 0, 4)


@piece('Digger: a tracked face shovel at rest')
def digger():
    for s in sides:
        pts = [(-2.9, .5), (-2.5, .05), (2.5, .05), (2.9, .5), (2.7, 1.1), (-2.7, 1.1)]
        shape([(s*1.6+k*.4, y, z) for k in sides for y, z in pts], [tuple(range(6)), tuple(range(6, 12))]+[(j, (j+1) % 6, (j+1) % 6+6, j+6) for j in range(6)], dark)
        with fine():
            for i in range(9):
                box(s*1.6, -2.4+i*.6, 1.12, .9, .34, .07, ink)
                box(s*1.6, -2.4+i*.6, .03, .9, .34, .07, ink)
            for y in (-1.8, -.6, .6, 1.8):
                fk.sk.tube([(s*2.01, y, .55), (s*2.06, y, .55)], .36, ochre, 10)
    solid(0, 0, .6, 4, 5.8, 1.2)
    lathe(0, 0, [(1.1, 1), (1.1, 1.5)], dark, 14, False)
    box(0, -1, 2.35, 3.2, 3.8, 1.6, ochre, bevel=.12)
    box(.55, -2.5, 2.5, 2, 1.2, 2, dark, bevel=.1)
    solid(0, -1, 2.4, 3.2, 4, 2)
    box(-1, .9, 2.8, 1.2, 1.7, 2.2, ochre, bevel=.1)
    solid(-1, .9, 2.8, 1.2, 1.7, 2.2)
    for x, y, w, d in ((-1, 1.77, .96, .04), (-1.62, .9, .04, 1.3), (-.38, .9, .04, 1.3)):
        box(x, y, 3.2, w, d, 1.1, glass)
    beam((.35, .7, 2.4), (.35, 3.6, 6), .5, .8, ochre)
    beam((.35, 3.6, 6), (.35, 6.6, 5.2), .46, .7, ochre)
    beam((.35, 6.3, 5.6), (.35, 7.1, 1.7), .36, .5, ochre)
    beam((.35, 1.7, 2.2), (.35, 3.2, 4.8), .2, .2, dark)
    beam((.35, 4.2, 6.4), (.35, 6.4, 6), .18, .18, dark)
    shape([(.35+k*.8, y, z) for k in sides for y, z in ((6.7, 2), (7.5, 1.9), (7.7, .7), (6.6, .15), (5.9, .5), (6.2, 1.2))],
          [tuple(range(6)), tuple(range(6, 12))]+[(j, (j+1) % 6, (j+1) % 6+6, j+6) for j in range(6)], dark)
    with fine():
        for i in range(5):
            beam((-.3+i*.32, 6, .5), (-.3+i*.32, 5.5, .2), .12, .12, cream)
        rail([(-1.5, -2.8), (1.5, -2.8)], 3.15, ochre, .8, hard=False)
        for k in (-1.4, -.6):
            box(k, 1.5, 4, .3, .2, .2, lamp)
    pipe([(1.2, -2, 3.1), (1.2, -2, 4.1)], .1, dark, 7)
    solid(.35, 6.7, 1.1, 1.6, 1.8, 2.2)


@piece('Flat trailer with sheeted freight')
def trailer():
    box(0, 0, 1.15, 2.6, 8, .24, dark)
    solid(0, 0, .75, 2.6, 8, 1.2)
    for y in (-3, -1.8, 2.8):
        for s in sides:
            fk.sk.tube([(s*1.02, y, .55), (s*1.4, y, .55)], .55, ink, 12)
            with fine():
                fk.sk.tube([(s*1.4, y, .55), (s*1.43, y, .55)], .26, ochre, 10)
    for y, h, c in ((-2.5, 1.5, sail2), (0, 1.8, sail3), (2.5, 1.3, sail2)):
        tier(0, y, 1.27, 1.27+h, 2.4, 2.3, 2, 1.9, c)
        with fine():
            for k in (-.5, .5):
                box(0, y+k, 1.3+h/2, 2.3, .08, h+.04, dark)
    beam((0, 4, 1), (0, 5.6, .7), .24, .2, dark)
    box(0, -4.02, 1, 2.4, .06, .16, ember)


@piece('Planter with fire bush, and a seat round it')
def planter():
    prism([(1.5*math.cos(math.tau*(i+.5)/8), 1.5*math.sin(math.tau*(i+.5)/8)) for i in range(8)], -.3, .5, conc)
    prism([(1.1*math.cos(math.tau*(i+.5)/8), 1.1*math.sin(math.tau*(i+.5)/8)) for i in range(8)], .5, .85, pale, top=earth)
    solid(0, 0, .1, 2.6, 2.6, .8)
    solid(0, 0, .6, 2, 2, .5)
    rng = random.Random(5)
    for i in range(9):
        a, r = rng.uniform(0, 6.28), rng.uniform(.1, .7)
        tuft(r*math.cos(a), r*math.sin(a), .72, rng.uniform(.6, 1.), *((flame, 'lupin'), (sage, 'bough'), (flame, 'lupin'), (straw, 'reed'))[i % 4], 3, i)


def tuft(x, y, z, h, c=sage, cell='bough', n=3, seed=1, w=1.):
    """Sprigs that stand crossed on one root."""
    rng = random.Random(seed)
    for i in range(n):
        a = math.pi*(i+rng.uniform(-.2, .2))/n
        k = h*rng.uniform(.85, 1.15)
        card((x, y, z), (.25*k*math.cos(a+1.57), .25*k*math.sin(a+1.57), k), (w*k*math.cos(a), w*k*math.sin(a), 0), cell, c, .1)


@piece('Dry brush of the high basin')
def brush():
    rng = random.Random(8)
    for i in range(10):
        a, r = rng.uniform(0, 6.28), rng.uniform(0, 1.3)
        tuft(r*math.cos(a), r*math.sin(a), -.1, rng.uniform(.8, 1.5), *((sage, 'bough'), (straw, 'reed'), (sage, 'bough'), (flame, 'lupin'))[i % 4], 3, i)
    solid(0, 0, .2, .5, .5, .5)


@piece('A thorn tree that lives on cooling water')
def tree():
    rng = random.Random(3)
    fk.sk.tube([(0, 0, -.4), (.18, .1, 1.3), (-.1, .25, 2.6)], .17, wood, 7, smooth=True)
    solid(0, .1, 1.3, .4, .4, 2.6)
    for i in range(5):                                         # flat crowns, one over the other, as a thorn grows
        a = math.tau*i/5
        e = Vector((1.5*math.cos(a), .2+1.5*math.sin(a), 3.3+.9*(i % 2)))
        fk.sk.tube([(-.1, .25, 2.4), tuple((e+Vector((0, 0, 2.2)))/2), tuple(e)], .06, wood, 5, smooth=True)
        for k in range(8):
            b = math.tau*k/8+rng.uniform(-.3, .3)
            d = Vector((math.cos(b), math.sin(b), rng.uniform(.15, .6) if k % 2 else rng.uniform(.8, 1.5)))
            t = Vector((-math.sin(b), math.cos(b), 0))
            card(e-d*.25, d*rng.uniform(1.2, 1.7), t*rng.uniform(1.3, 1.8), 'bough', sage, .15, (d.x, d.y, 1.4))


@piece('Concrete road block')
def block3():
    tier(0, 0, -.2, 1.1, 3, 1, 3, .45, conc)
    box(0, 0, .85, 3.02, .72, .14, ochre)


@piece('Bench of pine on concrete feet')
def seat():
    for s in sides:
        block(s*.9, 0, -.2, .42, .3, .5, conc)
    box(0, 0, .47, 2.4, .56, .09, wood)
    solid(0, 0, .3, 2.4, .56, .5)


@piece('Pile of ore, seven metres across')
def orepile():
    heap(0, 0, 0, 3.6, 2.5, ore, 3, 12)
    heap(2.2, 1.4, 0, 1.9, 1.2, ore, 5, 9)
    rng = random.Random(4)
    with fine():
        for i in range(12):
            a, r = rng.uniform(0, 6.28), rng.uniform(3, 4.3)
            box(r*math.cos(a), r*math.sin(a), .1, *(rng.uniform(.2, .5) for _ in range(3)), ore, rng.uniform(0, 90), 20)
    for w, h in ((6, .8), (4.2, 1.5), (2.2, 2.2)):
        solid(0, 0, h/2, w, w, h)


@piece('Heap of red spoil, twelve metres across')
def spoil():
    heap(0, 0, 0, 6.4, 4.4, earth, 7, 14)
    heap(-3.6, 2.6, 0, 3.4, 2, earth, 9, 10)
    for w, h in ((10.6, 1.3), (7.6, 2.6), (4.4, 3.8)):
        solid(0, 0, h/2, w, w, h)


@piece('Scrap heap')
def scrap():
    heap(0, 0, 0, 3.4, 1.9, rust, 5, 10)
    rng = random.Random(12)
    for i in range(46):
        a, r = rng.uniform(0, 6.28), rng.uniform(0, 3)
        p = Vector((r*math.cos(a), r*math.sin(a), max(.2, 1.9*(1-r/3.5)+rng.uniform(0, .25))))
        c = rng.choice((rust, dark, iron, dark, ochre, cream, rust))
        with (fine() if i % 4 else contextlib.nullcontext()):
            if i % 5 == 0:
                d = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-.2, .7))).normalized()
                fk.sk.tube([p-d*rng.uniform(.4, 1), p+d*rng.uniform(.4, 1.1)], rng.uniform(.06, .22), c, 7)
            else:
                box(*p, rng.uniform(.3, 1.4), rng.uniform(.2, .9), rng.uniform(.04, .3), c, rng.uniform(0, 180), rng.uniform(-50, 50), rng.uniform(-40, 40))
    for w, h in ((5.2, .8), (3.4, 1.4), (1.8, 1.9)):
        solid(0, 0, h/2, w, w, h)


@piece('Engine lathe')
def lathebed(run=True):
    for x in (-1.5, 1.4):
        block(x, 0, 0, .75, .8, .75, leafy, hard=False)
    box(0, 0, .85, 4, .6, .22, dark)
    box(-1.55, 0, 1.3, .95, .85, .9, leafy, bevel=.06)
    solid(0, 0, .85, 4, .9, 1.7)
    # Inside other pieces it stands still: a moving part does not follow place().
    with (fk.moving('turn', 'x', 0, 0, 1.38, 260, work=True) if run else contextlib.nullcontext()):
        fk.sk.tube([(-1.08, 0, 1.38), (-.9, 0, 1.38)], .33, dark, 14)
        fk.sk.tube([(-.9, 0, 1.38), (1.3, 0, 1.38)], .1, cream, 10)
        if run:
            for i in range(2):
                box(-.88, 0, 1.38, .08, .16, .6, ochre, tilt=i*90)
            box(.1, 0, 1.47, 2.3, .05, .05, rust)
    box(1.55, 0, 1.2, .5, .4, .6, leafy, bevel=.04)
    box(.1, .1, 1.1, .7, .9, .26, ochre)
    with fine():
        lathe_x(.52, .5, 1.05, .16, .05, dark, 10)
        for i in range(4):
            box(-1.9+i*.24, .45, 1.45, .08, .05, .2, (iron, dark, ochre, dark)[i])
        box(-1.55, .44, 1.12, .5, .03, .16, bone)
        box(0, 0, .5, 1.8, .5, .06, dark)


def hammering(x, y, z, turn, speed):
    """A power hammer that goes up and falls while its place works, with something hot under it."""
    place(lambda: hammer(False), x, y, z, turn)
    q = Vector((x, y, 0))+fk._turned(turn) @ Vector((0, .5, 0))
    with fk.moving('step', 'z', .42, 0, 0, speed, work=True):
        box(q.x, q.y, z+1.77, .5, .5, 1.28, dark, turn)
    with fk.stocked('work', 1):
        box(q.x, q.y, z+1.05, .5, .24, .12, hot, turn)


@piece('Power hammer')
def hammer(ram=True):
    block(0, 0, 0, .5, 1.6, 1.8, conc)
    box(0, -.45, 1.7, .9, .8, 2.4, leafy, bevel=.06)
    box(0, .1, 2.7, .8, 1.4, .7, leafy, bevel=.06)
    if ram:
        box(0, .5, 1.9, .5, .5, 1, dark)
        box(0, .5, 1.05, .5, .24, .12, hot)
    box(0, .5, .75, .8, .8, .5, dark)
    solid(0, 0, 1.6, 1.2, 1.8, 3.2)
    with fine():
        lathe_x(.6, -.3, 2.8, .55, .12, ochre, 14)
        beam((-.5, .7, .3), (.5, .7, .3), .06, .06, ochre)


@piece('Column drill')
def drill():
    block(0, 0, 0, .3, 1, 1.2, dark)
    fk.sk.tube([(0, -.3, .3), (0, -.3, 2.5)], .15, cream, 10)
    box(0, .15, 1, .8, .8, .12, dark)
    box(0, .1, 2.3, .55, 1.2, .55, leafy, bevel=.05)
    fk.sk.tube([(0, .4, 2.1), (0, .4, 1.4)], .07, dark, 8)
    solid(0, 0, 1.3, .9, 1.1, 2.6)
    with fine():
        lathe_x(.36, .3, 2.2, .24, .05, ochre, 10)


@piece('Small workshop shed, open to the front, a door behind')
def shed():
    footing(-4, -3, 4, 3, conc, slabs)
    wall((-4, -2.85), (4, -2.85), 0, 3.4, rib, pale, [door(2)], .3)
    wall((3.85, -3), (3.85, 3), 0, 3.4, rib, pale, [window(0, 2, 1.2)], .3)
    wall((-3.85, 3), (-3.85, -3), 0, 3.4, rib, pale, [], .3)
    for x in (-3.8, 0, 3.8):
        beam((x, 2.8, 0), (x, 2.8, 4.2), .24, .24, iron, hard=True)
    box(0, .2, 4., 9, 7.4, .2, roof, tilt=6.5)
    solid(0, .2, 4., 9, 7.4, .2, tilt=6.5)
    box(0, 3.9, 4.35, 9.1, .14, .4, iron)
    for s in sides:
        face([(s*3.86, -3, 3.4), (s*3.86, 3, 3.4), (s*3.86, 3, 4.24), (s*3.86, -3, 3.55)], rib, (s, 0, 0))
        solid(s*3.85, 1, 3.6, .3, 4, .5)
    bench_(-1.6, -2, .08, 3.4, seed=14)
    shelf(-3.2, .6, .08, 2.6, 90, 2.4, seed=15)
    crate(3, 1.6, .08, 1)
    box(0, 2.6, 3.9, 1, .3, .14, lamp)
    point('door', 2, -3.8, turn=180)
    point('door', -2, 3.8)
    point('work.0', -1.6, -1, 0, 180)
    point('stock.0', 2, .4)


@piece('Passengers\' shelter beside a pad: open in front, benches along a glazed back')
def shelter():
    block(0, 0, -.6, .1, 8, 3.4, conc)
    face([(-4, -1.7, .105), (4, -1.7, .105), (4, 1.7, .105), (-4, 1.7, .105)], slabs, (0, 0, 1))
    block(0, -1.5, .1, 1., 7.7, .24, pale)
    for x in (-2.55, 0, 2.55):
        box(x, -1.5, 1.85, 2.4, .1, 1.7, glass)
    for x in (-3.85, -1.28, 1.28, 3.85):
        beam((x, -1.5, .1), (x, -1.5, 3.1), .2, .2, iron, hard=True)
    solid(0, -1.5, 1.9, 7.7, .24, 1.8)
    for s in sides:
        twin((s*3.85, -1.3, .3), (s*3.85, 1.3, 2.9), .7, .16, .16)
        solid(s*3.85, 0, 1.5, .2, 2.4, 2.8)
        box(s*2, -.95, .55, 3, .5, .08, wood)
        for x in (.8, 3.2):
            block(s*x, -.95, .1, .52, .2, .4, conc)
        solid(s*2, -.95, .33, 3, .5, .5)
    box(0, .1, 3.25, 8.8, 4.2, .18, roof, tilt=6, hard=True)
    box(0, 2.2, 3.42, 8.8, .14, .36, iron)
    box(0, -1.9, 3.03, 8.8, .12, .24, ochre)
    slashes(3.1, 2.28, 3.42, .13)
    for x in (-2, 2):
        box(x, .5, 3.16, 1.1, .24, .1, lamp)
    point('spawn', 0, .6)


@piece('Clerks\' cabin: a room over a store, an outside stair')
def cabin():
    footing(-4, -3, 4, 3, conc, slabs)
    wall((4, 2.85), (-4, 2.85), 0, 3.4, conc, pale, [door(-1.6), window(1.8, 2, 1.2)], .3)
    wall((-4, -2.85), (4, -2.85), 0, 3.4, conc, pale, [door(-2)], .3)
    wall((3.85, -3), (3.85, 3), 0, 3.4, conc, pale, [window(0, 2, 1.2, pane=lit, bars=1)], .3)
    wall((-3.85, 3), (-3.85, -3), 0, 3.4, conc, pale, [], .3)
    slab(-4.4, -3.4, 4.4, 3.4, 3.6, wood, .24, pale, iron)
    wall((4.2, 3.05), (-4.2, 3.05), 3.6, 2.9, cream, pale, [window(-1.8, 2.4, 1.4), window(1.8, 2.4, 1.4, pane=lit, bars=2)], .3)
    wall((-4.2, -3.05), (4.2, -3.05), 3.6, 2.9, cream, pale, [window(0, 3, 1.4)], .3)
    wall((4.05, -2.9), (4.05, 2.9), 3.6, 2.9, cream, pale, [door(-1.4)], .3)
    wall((-4.05, 2.9), (-4.05, -2.9), 3.6, 2.9, cream, pale, [window(0, 2, 1.4)], .3)
    slab(-4.6, -3.6, 4.6, 3.6, 6.8, roof, .3, pale, iron)
    slab(4.4, -2.4, 6.2, -.4, 3.6, tread, .2, dark)
    stairs(5.3, -2.4-3.6/math.tan(math.radians(fk.SLOPE)), 0, 3.6, 0, dark, 1.5, ochre, step=tread)
    rail([(6.15, -2.4), (6.15, -.45), (4.5, -.45)], 3.6, ochre)
    beam((6, -.6, -.5), (6, -.6, 3.4), .16, .16, iron, hard=True)
    unit(-2, 0, 6.8)
    mast(3.4, 2.4, 6.8, 4)
    bench_(-1, 1.8, 3.6, 3, seed=17)
    shelf(-3.2, .4, .08, 3, 90, 2.4, seed=18)
    lantern(3, 3, 2.9)
    service(-3.4, 3, -.2, 6.6, 0)
    glow(3.4, (0, 0), drop=.3, w=1.6)
    glow(6.5, (0, 0), drop=.4, w=1.6)
    point('door', 1.6, 3.8)
    point('door', 5.3, -8.6, turn=180)
    point('work.0', -1, .8, 3.6, 0)
    point('post.0', 5.4, -1.2, 3.6, 90)


@piece('Square: the first ladle on its plinth, tipping')
def monument():
    prism([(5*math.cos(math.tau*(i+.5)/8), 5*math.sin(math.tau*(i+.5)/8)) for i in range(8)], -.6, .3, conc, top=slabs)
    prism([(3.9*math.cos(math.tau*(i+.5)/8), 3.9*math.sin(math.tau*(i+.5)/8)) for i in range(8)], .3, .75, pale, top=slabs)
    solid(0, 0, -.1, 8.6, 8.6, .8)
    solid(0, 0, .35, 6.8, 6.8, .8)
    for s in sides:
        beam((s*3.2, -1, .6), (s*2.5, 0, 6), .6, .7, iron)
        beam((s*3.2, 1, .6), (s*2.5, 0, 6), .6, .7, iron)
        solid(s*3.1, 0, 2, .9, 2, 2.8)
        box(s*2.6, 0, 6.2, .7, .9, .9, dark)
    a = math.radians(28)
    prof = [(0, 0), (1.15, 0), (1.5, .4), (1.95, 3.2), (2.1, 3.25), (2.1, 3.6)]
    n = 18
    c = Vector((0, 0, 6.1))
    pts = []
    for r, z in prof[1:]:
        for i in range(n):
            q = Vector((r*math.cos(math.tau*i/n), r*math.sin(math.tau*i/n), z-2.1))
            pts.append(c+Vector((q.x, q.y*math.cos(a)+q.z*math.sin(a), q.z*math.cos(a)-q.y*math.sin(a))))
    k = len(prof)-1
    shape(pts, [tuple(range(n))]+[(j*n+i, j*n+(i+1) % n, (j+1)*n+(i+1) % n, (j+1)*n+i) for j in range(k-1) for i in range(n)]+[tuple(range((k-1)*n, k*n))], dark)
    top = [c+Vector((1.85*math.cos(math.tau*i/n), 1.85*math.sin(math.tau*i/n)*math.cos(a)+1.53*math.sin(a), 1.53*math.cos(a)-1.85*math.sin(math.tau*i/n)*math.sin(a))) for i in range(n)]
    face(top, hot, (0, .5, 1))
    face([(-.35, 2.75, 6.2), (.35, 2.75, 6.2), (.28, 3.3, 5), (-.28, 3.3, 5)], hot, (0, 1, .3))
    face([(-.28, 3.3, 5), (.28, 3.3, 5), (.22, 3.5, .8), (-.22, 3.5, .8)], hot, (0, 1, 0))
    solid(0, 0, 6, 4, 4, 3.4)
    box(0, 4.1, .9, 2.4, .5, 1, rust, tilt=20)
    slashes(0, 4.45, 1, .34)
    for i in range(4):
        t = math.tau*(i+.5)/4
        box(4.3*math.cos(t), 4.3*math.sin(t), .8, .34, .34, 1, dark)
        box(4.3*math.cos(t), 4.3*math.sin(t), 1.45, .3, .3, .34, lamp)


@piece('Landing pad, thirteen metres in radius, painted slabs with lamps')
def pad():
    n = 40
    prism([(13*math.cos(math.tau*i/n), 13*math.sin(math.tau*i/n)) for i in range(n)], -.9, .12, conc, top=slabs)
    fk.disc_solid(0, 0, 13, -.9, .12, 12)
    ring = lambda r, w, c, on=1., z=.135: [face([(q*math.cos(t), q*math.sin(t), z) for q, t in ((r-w/2, math.tau*i/n), (r+w/2, math.tau*i/n), (r+w/2, math.tau*(i+on)/n), (r-w/2, math.tau*(i+on)/n))], c, (0, 0, 1)) for i in range(n)]
    ring(12.4, .8, ochre)
    ring(9.6, .3, bone, .6)
    with mark('emblem'):
        face([(x, y, .135) for x, y in square(5.6)], bone, (0, 0, 1))
    for i in range(12):
        a = math.tau*(i+.5)/12
        box(12.4*math.cos(a), 12.4*math.sin(a), .18, .36, .36, .14, lamp)


@piece('Slab path, four by four metres')
def path():
    face([(-2, -2, .05), (2, -2, .05), (2, 2, .05), (-2, 2, .05)], slabs, (0, 0, 1))
    for s in sides:
        face([(s*1.92-.08, -2, .06), (s*1.92+.08, -2, .06), (s*1.92+.08, 2, .06), (s*1.92-.08, 2, .06)], conc, (0, 0, 1))
    solid(0, 0, -.1, 4, 4, .3)


@piece('Square paving, twelve by twelve metres')
def paving():
    for i in range(3):
        for j in range(3):
            face([(-6+i*4, -6+j*4, .05), (-2+i*4, -6+j*4, .05), (-2+i*4, -2+j*4, .05), (-6+i*4, -2+j*4, .05)], slabs, (0, 0, 1))
    for i in (-6, -2, 2):
        face([(i-.06, -6, .058), (i+.06, -6, .058), (i+.06, 6, .058), (i-.06, 6, .058)], rust, (0, 0, 1))
        face([(-6, i-.06, .058), (-6, i+.06, .058), (6, i+.06, .058), (6, i-.06, .058)], rust, (0, 0, 1))
    solid(0, 0, -.1, 12, 12, .3)


@piece('Working yard, twelve by twelve metres: rolled slag with a drain and a painted edge')
def yard():
    face([(-6, -6, .04), (6, -6, .04), (6, 6, .04), (-6, 6, .04)], tar, (0, 0, 1))
    for i in (-2, 2):
        face([(-6, i-.05, .046), (6, i-.05, .046), (6, i+.05, .046), (-6, i+.05, .046)], dark, (0, 0, 1))
    face([(-5.9, -.2, .046), (5.9, -.2, .046), (5.9, .2, .046), (-5.9, .2, .046)], conc, (0, 0, 1))
    with fine():
        for k in range(12):
            box(-5.5+k, 0, .045, .7, .22, .02, dark)
        for a in (-1, 1):
            face([(a*5.8-.07, -6, .046), (a*5.8+.07, -6, .046), (a*5.8+.07, -1.2, .046), (a*5.8-.07, -1.2, .046)], ochre, (0, 0, 1))
    solid(0, 0, -.11, 12, 12, .3)


@piece('Working yard, six by six metres')
def yardhalf():
    face([(-3, -3, .04), (3, -3, .04), (3, 3, .04), (-3, 3, .04)], tar, (0, 0, 1))
    face([(-3, -.05, .046), (3, -.05, .046), (3, .05, .046), (-3, .05, .046)], dark, (0, 0, 1))
    solid(0, 0, -.11, 6, 6, .3)


@piece('Working yard, twenty-four by twenty-four metres')
def yardbig():
    for x in (-6, 6):
        for y in (-6, 6):
            face([(x-6, y-6, .04), (x+6, y-6, .04), (x+6, y+6, .04), (x-6, y+6, .04)], tar, (0, 0, 1))
            for i in (-2, 2):
                face([(x-6, y+i-.05, .046), (x+6, y+i-.05, .046), (x+6, y+i+.05, .046), (x-6, y+i+.05, .046)], dark, (0, 0, 1))
        face([(x-5.9, -.2, .046), (x+5.9, -.2, .046), (x+5.9, .2, .046), (x-5.9, .2, .046)], conc, (0, 0, 1))
    with fine():
        for k in range(24):
            box(-11.5+k, 0, .045, .7, .22, .02, dark)
    solid(0, 0, -.11, 24, 24, .3)


def litter(x0, x1, y0, y1, z, seed, n=26, c=(earth, ore, cliff), size=(.1, .45)):
    """Stones that lie about."""
    rng = random.Random(seed)
    for i in range(n):
        a = rng.uniform(*size)
        with (fine() if a < .3 else contextlib.nullcontext()):
            box(rng.uniform(x0, x1), rng.uniform(y0, y1), z+a*.2, a*rng.uniform(.8, 1.6), a, a*.7, rng.choice(c), rng.uniform(0, 180), rng.uniform(-14, 14), rng.uniform(-14, 14), bevel=.03)


def scree(w, d, seed, c=earth, n=22, top=.05):
    """A patch of loose ground with a ragged edge, thinner towards it."""
    rng = random.Random(seed)
    a = [math.tau*i/n for i in range(n)]
    k = [rng.uniform(.8, 1.) for _ in a]
    sq = lambda t: 1/max(abs(math.cos(t)), abs(math.sin(t)))**.62
    ring = lambda f, z: [(w/2*math.cos(t)*q*f*sq(t)*.84, d/2*math.sin(t)*q*f*sq(t)*.84, z) for t, q in zip(a, k)]
    pts = ring(1, -.06)+ring(.86, top)+[(0, 0, top+.03)]
    shape(pts, [(i, (i+1) % n, n+(i+1) % n, n+i) for i in range(n)]+[(n+i, n+(i+1) % n, 2*n) for i in range(n)], c)


def drystone(x0, x1, y, h, seed, t=.55):
    """A wall of picked stone, courses broken, a gap fallen out of it."""
    rng = random.Random(seed)
    z = 0
    while z < h-.1:
        k = rng.uniform(.24, .34)
        x = x0+rng.uniform(0, .3)
        while x < x1-.2:
            w = rng.uniform(.45, .95)
            if z < h-.4 or rng.random() > .3:
                box(x+w/2, y+rng.uniform(-.04, .04), z+k/2, w-.03, t*rng.uniform(.88, 1.06), k-.02, rng.choice((cliff, cliff, earth, soot)), rng.uniform(-4, 4), bevel=.03)
            x += w
        z += k
    solid((x0+x1)/2, y, h/2-.05, x1-x0, t, h-.1)


@piece('Verge: loose ground with a dry-stone wall, boulders and brush; low cover along a street')
def verge():
    scree(13, 7.6, 2)
    drystone(-5.4, -.4, .3, 1.05, 4)
    drystone(1.6, 5., -.5, .9, 9)
    for x, y, l, d, h, k in ((.6, -1.4, 1.7, 1.3, 1., 61), (-4, -2, 1.2, 1., .7, 62), (4.4, 1.7, 1.5, 1.2, .9, 63)):
        mass(x, y, -.4, l, d, h+.4, k, 9, .4)
    litter(-5.6, 5.6, -3, 3, .04, 11, 34)
    rng = random.Random(21)
    for i in range(15):
        tuft(rng.uniform(-5.4, 5.4), rng.choice((-1, 1))*rng.uniform(.9, 2.9), -.05, rng.uniform(.5, 1.2), *((sage, 'bough'), (straw, 'reed'), (straw, 'reed'), (flame, 'lupin'))[i % 4], 3, i)


@piece('Verge with stock: pipe lengths on bearers, stone cages, drums and spares left beside a street')
def vergestock():
    scree(13, 7.6, 5, ore)
    for x in (-4.9, -3.3):                                       # cages of stone, one on another
        block(x, 1.5, 0, 1.0, 1.55, 1., soot)
    block(-4.2, 1.5, 1.0, 1.95, 1.55, .95, soot)
    for x, z in ((-4.9, 0), (-3.3, 0), (-4.2, 1.)):
        with fine():
            for i in range(5):
                for s in sides:
                    box(x-.68+i*.34, 1.5+s*.5, z+.5, .03, .02, .98, dark)
            for k in (.02, .34, .66, .98):
                for s in sides:
                    box(x, 1.5+s*.51, z+k, 1.56, .02, .03, dark)
    for s in (-1.2, 2.6):
        box(s+.4, -1.3, .1, .22, 2.6, .2, wood)
    for j in range(3):
        for i in range(4-j):
            y = -2.2+.29*j+i*.6
            fk.sk.tube([(-2.2, y, .48+j*.51), (4.4, y, .48+j*.51)], .28, (rust, dark, iron, rust)[(i+j) % 4], 9, smooth=True)
            with fine():
                for x in (-2.21, 4.41):
                    fk.sk.tube([(x-.01, y, .48+j*.51), (x+.01, y, .48+j*.51)], .22, ink, 9)
    solid(1.1, -1.3, .75, 6.6, 2.3, 1.5)
    for x, y, c in ((-.9, 1.6, rust), (-.2, 1.9, red), (-.4, 1.2, dark), (5, 1.6, ochre)):
        lathe(x, y, [(.3, 0), (.32, .45), (.3, .9)], c, 10, False)
    solid(-.5, 1.6, .45, 1.2, 1., .9)
    for x, y, z, t in ((2.6, 1.9, .16, 0), (2.7, 1.8, .46, 0), (3.6, 2.2, .16, 0)):     # worn tyres
        fk.sk.tube([(x, y, z-.14), (x, y, z+.14)], .55, ink, 14)
        with fine():
            fk.sk.tube([(x, y, z+.14), (x, y, z+.15)], .3, dark, 12)
    solid(2.9, 1.9, .3, 1.6, 1.1, .6)
    litter(-5.6, 5.6, -3, 3, .04, 12, 24, (ore, earth, rust))
    for i, (x, y) in enumerate(((-5.3, -1), (-3.4, -2.3), (5.2, -.6), (.8, 2.7), (-1.8, 2.8))):
        tuft(x, y, -.05, .8+.1*i, *((straw, 'reed'), (sage, 'bough'))[i % 2], 3, i)


@piece('Track, twelve metres: two ruts, a gravel crown, stones thrown to its sides')
def ruts():
    scree(16, 8.4, 7, earth, 26, .03)
    rng = random.Random(3)
    for k in sides:
        q = [(-6.6+i*1.1, k*1.05+rng.uniform(-.07, .07), rng.uniform(.2, .3)*(.3 if i in (0, 12) else 1)) for i in range(13)]
        for (x, y, w), (x1, y1, w1) in zip(q, q[1:]):
            face([(x, y-w, .075), (x1, y1-w1, .075), (x1, y1+w1, .075), (x, y+w, .075)], ore, (0, 0, 1))
    solid(0, 0, -.12, 12, 4, .3)
    litter(-6, 6, -.4, .4, .06, 5, 16, (ore, earth))
    litter(-6, 6, 1.9, 2.9, .03, 6, 14)
    litter(-6, 6, -2.9, -1.9, .03, 8, 14)
    for i in range(6):
        tuft(rng.uniform(-5.6, 5.6), rng.choice((-1, 1))*rng.uniform(2.1, 2.8), -.05, rng.uniform(.4, .8), straw, 'reed', 2, i)


@piece('Kerb, eight metres')
def kerb():
    box(0, 0, -.05, 8.02, .34, .3, pale)
    for x in (-3, 1):
        box(x, 0, .102, .9, .3, .01, ochre)
    solid(0, 0, -.05, 8, .34, .3)


def mass(x, y, z0, long, deep, tall, seed, n=16, step=.8, solids=True):
    """A stump of red rock in level beds: hard ones stand out, soft ones are eaten back, gullies run down it."""
    rng = random.Random(seed)
    m = max(3, round(tall/step))
    beds, last = [], 0.
    for i in range(m+1):
        last = rng.uniform(.0, .07) if last <= 0 else rng.uniform(-.08, -.01)
        beds.append(last)
    at = lambda j, z: noise.noise(Vector((2.1*math.cos(math.tau*j/n)+seed, 2.1*math.sin(math.tau*j/n), z*.22)))
    lean = (rng.uniform(-.1, .1), rng.uniform(-.1, .1))
    pts, mean = [], []
    for i in range(m+1):
        t = i/m
        z = z0+tall*t
        k = (1.12-.42*t**.8-.12*t**6)*(1+beds[i])
        ring = [k*(1+.42*at(j, z)+.1*noise.noise(Vector((j*1.7, z*.9, seed)))) for j in range(n)]
        mean.append(min(ring))
        for j, w in enumerate(ring):
            a = math.tau*(j+.3*(i % 2))/n
            pts.append((x+long/2*(math.cos(a)*w+lean[0]*t), y+deep/2*(math.sin(a)*w+lean[1]*t), z+(.22*step*at(j*3, z+9) if 0 < i else 0)+(.9*step*at(j, 77) if i == m else 0)))
    faces = [tuple(range(n))[::-1]]
    for i in range(m):
        for j in range(n):
            a, b, c, d = i*n+j, i*n+(j+1) % n, (i+1)*n+(j+1) % n, (i+1)*n+j
            faces += [(a, b, c), (a, c, d)] if (i+j) % 2 else [(a, b, d), (b, c, d)]
    top = [Vector(p) for p in pts[-n:]]
    pts.append(tuple(sum(top, Vector())/n+Vector((0, 0, .25*step))))
    faces += [(m*n+j, m*n+(j+1) % n, len(pts)-1) for j in range(n)]
    shape(pts, faces, cliff)
    if solids:
        q = max(1, round(tall/2.2))
        for i in range(q):
            t, h = (i+.5)/q, tall/q
            k = 1.55*sorted(mean[int(i*m/q):int((i+1)*m/q)+1])[0]
            solid(x+long/2*lean[0]*t, y+deep/2*lean[1]*t, z0+h*(i+.5), long/2*k, deep/2*k, h)


@piece('Red outcrop, thirteen metres long')
def crag():
    mass(0, 0, -2.5, 12.5, 6.5, 7, 3)
    with fine():
        mass(5, 1.8, -2.5, 6, 4.4, 4.4, 8, 11)
        mass(-5.2, 1.6, -2.5, 5, 4, 3.6, 5, 10)


@piece('High red outcrop, ten metres over its foot')
def cragtall():
    mass(0, 0, -4, 12, 8.4, 14, 21, 18, 1.)
    mass(4.6, -1, -4, 8, 6.4, 8, 33, 12, 1.)
    with fine():
        mass(-5, 1.6, -4, 7, 6, 6.4, 12, 12, 1.)


@piece('Cliff of red beds, thirty metres long and fourteen high: canyon walls are built of it')
def bluff():
    mass(0, 0, -7, 24, 10, 14, 51, 22, 1.1)
    mass(9.5, 1.4, -7, 15, 9, 11.6, 64, 14, 1.1)
    mass(-9.5, .8, -7, 15, 10, 12.6, 72, 14, 1.1)
    with fine():
        mass(3, 4.6, -7, 12, 5, 7, 83, 12, 1.1)
        mass(-6, 5, -7, 9, 5, 5, 85, 10, 1.1)


@piece('Fallen red boulders')
def boulders():
    for i, (x, y, l, d, h) in enumerate(((0, 0, 3, 2.3, 1.9), (2.3, .8, 1.7, 1.4, 1.1), (-2.1, .9, 1.9, 1.3, 1.), (.7, -2., 1.3, 1.1, .8))):
        mass(x, y, -.5, l, d, h+.5, 40+i, 9, .5)


def main(source=None):
    want = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    for name in want or PIECES:
        build, text = PIECES[name]
        _named.clear()
        build()
        fk.export(name, text)
    for row in fk._rows if source else ():
        row['source'] = source
    fk.done()


# ---- colours: what changes with the owner (docs/FRONTIER-WAR.md) ------------------------------------

flag = P('Banner red', 'b8321c', .92)
bone2 = P('Banner white', 'efe6d2', .92)


def longcloth(o, w, h, n=Vector((0, 1, 0))):
    """A long red cloth with the slashes on both of its sides, hanging from the middle of its top."""
    u = Vector((n.y, -n.x, 0))
    q = [o-u*w/2, o+u*w/2, o+n*.12+u*w/2-Vector((0, 0, h)), o+n*.12-Vector((0, 0, h-w*.4)), o+n*.12-u*w/2-Vector((0, 0, h))]
    m = [o+n*.22-u*w/2-Vector((0, 0, h*.5)), o+n*.22+u*w/2-Vector((0, 0, h*.5))]        # it bellies out a little
    for f in ((q[0], q[1], m[1], m[0]), (m[0], m[1], q[2], q[3]), (m[0], q[3], q[4])):
        cloth(f, flag, n)
    for side in sides:
        for i in sides:
            k, s = i*.22*w, w*.36
            p = [(k-.6*s, -.9*s), (k-.15*s, -.9*s), (k+.6*s, .9*s), (k+.15*s, .9*s)]
            face([o+n*(.13+side*.13)-u*side*a+Vector((0, 0, b-h*.42)) for a, b in p], bone2, n*side)


@piece('Banner: a tall pole with a long red cloth from its arm; whose place this is')
def banner():
    block(0, 0, -.6, .5, 1., 1., conc)
    beam((0, 0, .4), (0, 0, 8.4), .16, .16, dark)
    solid(0, 0, 4, .2, .2, 8)
    box(0, 0, 8.45, .26, .26, .26, ochre)
    beam((-.1, 0, 7.9), (2.1, 0, 7.9), .1, .1, dark)
    with fine():
        beam((0, 0, 7.1), (1., 0, 7.9), .06, .06, dark)
    longcloth(Vector((1.15, 0, 7.84)), 1.6, 5.2)


@piece('Banner to hang on a wall, eight metres long; whose place this is')
def banner_long():
    beam((-1.8, .3, 0), (1.8, .3, 0), .12, .12, dark)
    for s in sides:
        beam((s*1.6, 0, 0), (s*1.6, .3, 0), .1, .1, dark)
    longcloth(Vector((0, .3, 0)), 3.1, 8.)
    solid(0, .15, 0, 3.6, .3, .12)


if __name__ == '__main__':
    main()
