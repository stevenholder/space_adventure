"""What stands in the small places of the frontier and beside its roads (docs/FRONTIER.md): struct.wild.<piece>.
Caves with a short way in, dig heads, crops, porches and wash lines, hulls one walks into, bunkers in a slope,
masts and dishes, water and shade. (struct.field.* was taken: that is the landing fields' furniture.)

Blender 4.5 -b --python art/tools/bpy/frontier_wild.py -- [piece ...]     all of them without a name
"""
import contextlib
import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import frontier_kit as fk
import station_kit as sk
from frontier_curve import card
from frontier_kit import (bar, bay, block, box, door, face, fine, lathe, letters, mark, pipe, prism, rail, shape,
                          sides, slab, solid, stairs, tier, window)
from mathutils import Vector, noise

fk.kit('wild')
P = fk.paint
grey = P('Hill stone', '8f8c85', tex='rock', bump=1.4)
basalt = P('Basalt', '6f7278', tex='tarmac', bump=2.2, span=4)
redrock = P('Red bedrock', 'c06a44', tex='rock', bump=1.5)
mossy = P('Mossed stone', '707a58', tex='rock', bump=1.4)
inside = P('Cave wall', '6b6660', tex='rock', bump=1.6)
redin = P('Red cave wall', '8c4a32', tex='rock', bump=1.6)
ice = P('Blue ice', '8cc3de', .22, .0, light=.05)
# The vault's ice from the foot to the crown. Hardly any light of its own: more, and its walls go flat.
vault = [P('Vault ice, '+k, c, .35, tex='rock', span=7, bump=1.2, light=e) for k, c, e in (
    ('foot', '35789a', .05), ('low', '4a8fb0', .06), ('middle', '62a6c4', .08), ('high', '84bfd6', .1), ('crown', 'abd6e6', .13))]
snow = P('Packed snow', 'eef3f6', .9)
# In the sun a finish shows its own colour and its light on top: pale and bright together end in white.
quartz = P('Blue quartz', '1f7fbe', .15, light=.12)
quartzt = P('Blue quartz, tip', '58b4e2', .15, light=.3)
amberq = P('Amber quartz', 'b4560f', .15, light=.12)
amberqt = P('Amber quartz, tip', 'e89a35', .15, light=.3)
TIP = {quartz: quartzt, amberq: amberqt, ice: P('Blue ice, tip', 'c3e3ef', .22, light=.05)}
DIM = {ice: P('Blue ice, shaded side', '6aa9c9', .22, light=.04)}      # every second side: in the shade all look alike
copper = P('Copper stain', '4f8f74', tex='rock', bump=1.)
soil = P('Turned soil', '6a5138', tex='tarmac', span=3, bump=2.5)
gravel = P('Spoil gravel', '8d867b', tex='tarmac', span=3, bump=3.)
ore = P('Dark ore', '56494a', tex='tarmac', span=2, bump=3.)
wood = P('Weathered timber', 'a98760', tex='timber')
plank = P('Silvered planks', 'b7ab98', tex='timber')
log = P('Log bark', '6e5641', tex='timber', span=1.4, bump=1.6)
steel = P('Field steel', '5d6265', tex='steel')
dark = P('Field graphite', '34383c', tex='steel')
rust = P('Rusted plate', '8a5338', tex='steel', metal=.5)
rusty = P('Rusted ribs', '9a5c3c', tex='ribs', metal=.4)
white = P('Field enamel', 'd9d3c5', tex='plate', metal=.2)
hullw = P('Hull ceramic', 'cdc8bc', tex='plate', metal=.25, bump=1.3)
hullin = P('Hull inside', '55564f', tex='ribs', metal=.5)
orange = P('Survey orange', 'd4692a', tex='plate', metal=.2)
red = P('Hoist red', 'ab3a28', tex='steel', metal=.3)
yellow = P('Rail yellow', 'dfa32c', .55, .1)
tin = P('Tin roofing', 'a7a9a6', tex='ribs', metal=.5)
grate = P('Field grating', '73767a', tex='tread')
conc = P('Bunker concrete', 'a39d92', tex='concrete')
wash = P('Limewash', 'e4dccb', tex='plaster')
walling = P('Field stone', 'a09a8e', tex='slabs', span=2.4, bump=1.8)
canvas = P('Raw sailcloth', 'dccfae', tex='cloth')
canvas2 = P('Ochre sailcloth', 'd08c3c', tex='cloth')
canvas3 = P('Red sailcloth', 'b5472f', tex='cloth')
canvas4 = P('Blue sailcloth', '3c5fa0', tex='cloth')
cloth = P('Washed linen', 'ece6da', tex='cloth')
net = P('Field netting', '6c7257', tex='cloth')
bone = P('Old bone', 'ddd2b8', .75)
rubber = P('Tyre rubber', '26282a', .95)
cell = P('Solar cells', '1c3566', .18, .4)
cellpale = P('Cell seams', '93a7c4', .4, .3)
glass = P('Field glass', '9fc8c4', .08, .1, alpha=.3)
film = P('Tunnel film', 'e6eee4', .4, alpha=.38)
screen = P('Field screen', '6fd0c8', .3, light=1.3)
lamp = P('Field lamp', 'ffcf86', .4, light=5)
alarm = P('Mast light', 'ff4430', .4, light=5)
fire = P('Oven fire', 'ff7a22', .5, light=3)
water = P('Still water', '2f6c72', .05, .1)
violet = P('Sail crop', 'b06ae0', .85, tex='sprigs', span=1, card=True)
green = P('Kitchen green', 'cfe08a', .85, tex='sprigs', span=1, card=True)
gold = P('Fibre crop', 'ffdf8a', .85, tex='sprigs', span=1, card=True)
fruit = P('Market fruit', 'd5622c', .6)
fruit2 = P('Market plums', '7a4a9c', .6)
ink = P('Stencil ink', '2a2d30', .8)
bonew = P('Stencil cream', 'ece4d0', .7)
fk.FRAME['color'] = dark

FACTION = dict(                                         # walls, trim, roof, porch, cloth
    c=(wash, P('Cobalt trim', '2d4f96', tex='plate', metal=.2), tin, plank, canvas4),
    l=(P('Kiln brick', 'b9825c', tex='slabs', span=2, bump=1.6), P('Vermilion trim', 'a63822', tex='plate', metal=.3), rusty, wood, canvas3),
    a=(P('Shell plaster', 'e8e6da', tex='shell'), P('Jade trim', '3f8a72', tex='plate', metal=.1), P('Moss roof', '7f8d5a', tex='leaves'), wood, canvas),
    p=(orange, white, white, grate, canvas2))

PIECES, _named = {}, {}


def piece(text, *turns):
    """A piece. turns: (suffix, argument ...) makes one piece of each."""
    def keep(f):
        for t in turns or (('',),):
            PIECES[f.__name__+t[0]] = ((lambda f=f, a=t[1:]: f(*a)), text)
        return f
    return keep


def point(name, x, y, z=0., turn=0.):
    k = _named[name] = _named.get(name, 0)+1
    if name in ('stock', 'work', 'post'):
        name = f'{name}.{k}'
    elif k > 1:
        name = f'{name}.{k}'
    fk.point(name, x, y, z, turn)


# ==== rock ================================================================================================

def rock(x, y, z0, long, deep, tall, seed, c=grey, n=11, step=.9, solids=True, top=.3, rough=.42):
    """A stump of rock with broken sides, its foot at z0 (in the ground); top: how much narrower it is there."""
    rng = random.Random(seed)
    if min(long, deep) > 3.2:                           # a large one has edges of its own size
        n, step = max(n, 17), min(step, .62)
    m = max(2, round(tall/step))
    lean = (rng.uniform(-.12, .12), rng.uniform(-.12, .12))
    fold = lambda j, z, k, h: noise.noise(Vector((k*math.cos(math.tau*j/n)+seed*3.7, k*math.sin(math.tau*j/n), z*h)))
    at = lambda j, z: fold(j, z, 1.9, .33)+.45*fold(j, z+31, 4.6, .9)
    rings, mean = [], []
    for i in range(m+1):
        t = i/m
        k = 1.08-top*t**1.6-.16*t**7
        w = [k*(1+rough*at(j, z0+tall*t)+.09*rng.uniform(-1, 1)) for j in range(n)]
        mean.append(min(w))
        rings.append([Vector((x+long/2*(math.cos(math.tau*(j+.3*(i % 2))/n)*w[j]+lean[0]*t), y+deep/2*(math.sin(math.tau*(j+.3*(i % 2))/n)*w[j]+lean[1]*t),
                              z0+tall*t+(rng.uniform(-.24, .24)*step if 0 < i else 0)+(.9*step*at(j, 77) if i == m else 0))) for j in range(n)])
    pts = [p for r in rings for p in r]
    faces = []
    for i in range(m):
        for j in range(n):
            a, b, d, e = i*n+j, i*n+(j+1) % n, (i+1)*n+(j+1) % n, (i+1)*n+j
            faces += [(a, b, d), (a, d, e)] if (i+j) % 2 else [(a, b, e), (b, d, e)]
    pts.append(sum(rings[-1], Vector())/n+Vector((0, 0, .3*step)))
    faces += [(m*n+j, m*n+(j+1) % n, len(pts)-1) for j in range(n)]
    faces.append(tuple(range(n))[::-1])
    shape(pts, faces, c)
    if solids:
        q = max(1, round(tall/2.4))
        for i in range(q):
            t, h = (i+.5)/q, tall/q
            k = 1.5*min(mean[int(i*m/q):int((i+1)*m/q)+1])
            solid(x+long/2*lean[0]*t, y+deep/2*lean[1]*t, z0+h*(i+.5), long/2*k, deep/2*k, h)


def column(x, y, z1, r, c, lean=(0, 0), z0=-1., cap=0., turn=0.):
    """A six-sided basalt column whose head is off by lean."""
    n = 6
    a = [Vector((x+r*math.cos(math.tau*(i/n)+turn), y+r*math.sin(math.tau*(i/n)+turn), z0)) for i in range(n)]
    b = [p+Vector((lean[0], lean[1], z1-z0+cap*math.cos(math.tau*i/n+turn*3))) for i, p in enumerate(a)]
    for i in range(n):
        j = (i+1) % n
        face([a[i], a[j], b[j], b[i]], c, (a[i]+a[j])/2-Vector((x, y, z0)))
    face(b, c, (0, 0, 1))


def arch(p, side, hw, h, n, seed, low=0., rough=.0, out=1.):
    """A ring of points from the right foot over the crown to the left one: nearly upright sides."""
    res = []
    for i in range(n+1):
        a = math.pi*i/n
        cx, sz = math.cos(a), math.sin(a)
        r = 1+rough*abs(noise.noise(Vector((seed+cx*2.2, sz*2.2, p.y*.37+p.x*.21))))*out*2
        u, v = hw*math.copysign(abs(cx)**.55, cx)*r, h*abs(sz)**.7*r
        res.append(p+side*u+Vector((0, 0, v if 0 < i < n else low)))
    return res


def cave(line, c, inner, seed, wall=1.6, roof=1.8, shut=True, n=11, hard=True, smooth=False, stops=None):
    """A tunnel through rock. line: (x, y, half width, height) from the mouth inwards; its floor is the ground.
    The solids stand where the lining begins, so a body never sees through it.
    inner: a finish, or a list of them from the foot to the crown. stops: a simpler line for the solids."""
    P3 = [Vector((q[0], q[1], 0)) for q in line]
    go = [(P3[min(i+1, len(P3)-1)]-P3[max(i-1, 0)]).normalized() for i in range(len(P3))]
    side = [Vector((g.y, -g.x, 0)) for g in go]
    ins = [arch(p, s, q[2], q[3], n, seed, -.4, .10) for p, s, q in zip(P3, side, line)]
    outs = [arch(p, s, q[2]+wall, q[3]+roof, n, seed+5, -1.6, .20) for p, s, q in zip(P3, side, line)]

    def skin(rings, col, sign):
        for i in range(len(rings)-1):
            m = (P3[i]+P3[i+1])/2+Vector((0, 0, line[i][3]*.35))
            for j in range(n):
                q = [rings[i][j], rings[i][j+1], rings[i+1][j+1], rings[i+1][j]]
                o = (sum(q, Vector())/4-m)*sign

                def hue(*v):                            # bands that rise and sink along the wall
                    if not isinstance(col, list):
                        return col
                    p = sum(v, Vector())/3
                    return col[max(0, min(len(col)-1, int((p.z/line[i][3]+.45*noise.noise(p*.23+Vector((seed, 0, 0))))*len(col))))]
                for t in (((q[0], q[1], q[2]), (q[0], q[2], q[3])) if (i+j) % 2 else ((q[0], q[1], q[3]), (q[1], q[2], q[3]))):
                    face(list(t), hue(*t), o).smooth = smooth and sign > 0
    skin(ins, inner, -1)
    skin(outs, c, 1)
    for k in ([0] if shut else [0, -1]):
        d = -go[0] if k == 0 else go[-1]
        for j in range(n):
            face([ins[k][j], ins[k][j+1], outs[k][j+1]], c, d+Vector((0, 0, .2)))
            face([ins[k][j], outs[k][j+1], outs[k][j]], c, d+Vector((0, 0, .2)))
    for i in range(2 if hard else 0):                   # fallen from the lip
        for k in sides:
            p = P3[0]-go[0]*(.2+.7*i)+side[0]*k*(line[0][2]+wall*(.75-.2*i))
            rock(p.x, p.y, -.4, wall*(1.5-.45*i), wall*(1.3-.3*i), (1.5-.7*i)*wall+.4, seed*5+i*2+k, c, 10, .5)
    for j in (3, 5, 7, 8) if hard else ():              # and what hangs over it, so the mouth has no straight edge
        p, r = outs[0][j], random.Random(seed*7+j)
        rock(p.x, p.y, p.z-.95-.3*r.random(), wall*r.uniform(1.5, 2.1), wall*r.uniform(.9, 1.4), r.uniform(1.4, 2.2), seed*3+j, c, 10, .5, False)
    if shut:
        e = P3[-1]
        for rings, col, d, far in ((ins, inner, -go[-1], .5), (outs, c, go[-1], wall)):
            mid = e+go[-1]*far+Vector((0, 0, line[-1][3]*.45))
            for j in range(n+1):
                face([rings[-1][j], rings[-1][(j+1) % (n+1)], mid], col, d)
    if not hard:
        return
    if stops:
        line = stops
        P3 = [Vector((q[0], q[1], 0)) for q in line]
        go = [(P3[min(i+1, len(P3)-1)]-P3[max(i-1, 0)]).normalized() for i in range(len(P3))]
        side = [Vector((g.y, -g.x, 0)) for g in go]
    for i in range(len(P3)-1):
        a, b, hw, h = P3[i], P3[i+1], (line[i][2]+line[i+1][2])/2, min(line[i][3], line[i+1][3])
        v = b-a
        turn = math.degrees(math.atan2(v.x, v.y))
        s = Vector((v.y, -v.x, 0)).normalized()
        for k in sides:                                 # as the wall runs, not as the middle does
            p, q = a+side[i]*k*(line[i][2]+wall/2+.05), b+side[i+1]*k*(line[i+1][2]+wall/2+.05)
            w = q-p
            solid(*((p+q)/2)[:2], h/2-.4, wall, w.length+.3, h+1.6, math.degrees(math.atan2(w.x, w.y)))
        solid(*((a+b)/2)[:2], h+roof/2+.1, 2*hw+.6, v.length+.3, roof*.9, turn)
    if shut:
        g = go[-1]
        p = P3[-1]+g*(.35+wall/2)
        solid(p.x, p.y, line[-1][3]/2, 2*line[-1][2]+wall, wall, line[-1][3]+1, math.degrees(math.atan2(g.x, g.y)))


def crystal(x, y, z, h, r, c, lean=(0, 0), turn=0.):
    n = 5
    a = [Vector((x+r*math.cos(math.tau*i/n+turn), y+r*math.sin(math.tau*i/n+turn), z)) for i in range(n)]
    d = Vector((lean[0], lean[1], h*.72))
    b = [p+d+(p-Vector((x, y, z)))*.12 for p in a]
    tip = Vector((x+lean[0]*1.3, y+lean[1]*1.3, z+h))
    for i in range(n):
        j = (i+1) % n
        o = (a[i]+a[j])/2-Vector((x, y, z))
        face([a[i], a[j], b[j], b[i]], DIM.get(c, c) if i % 2 else c, o)
        face([b[i], b[j], tip], TIP.get(c, c), o+Vector((0, 0, r)))


def cluster(x, y, z, size, c, seed, n=7):
    rng = random.Random(seed)
    for i in range(n):
        a, k = math.tau*i/n+rng.random(), rng.uniform(.5, 1) if i else 1.25
        l = .5*size*k*(.35 if i == 0 else 1)
        crystal(x+.28*size*math.cos(a)*(i > 0), y+.28*size*math.sin(a)*(i > 0), z-.15, size*k, size*.11*k+.03, c, (l*.8*math.cos(a), l*.8*math.sin(a)), a)


# ==== small things all of them use ==========================================================================

def case(x, y, z, w, d, h, c, turn=0., hard=True):
    box(x, y, z+h/2, w, d, h, c, turn, bevel=.03)
    with fine():
        for q in (.08, h-.08):
            box(x, y, z+q, w+.03, d+.03, .06, dark, turn)
    if hard:
        solid(x, y, z+h/2, w, d, h, turn)


def drum(x, y, z, c, r=.29, h=.88, hard=True):
    lathe(x, y, [(r, z), (r, z+h), (r-.03, z+h+.02), (.001, z+h)], c, 10)
    with fine():
        for q in (.3, .58):
            fk.city.hoop(x, y, z+h*q, r+.012, .05, .03, dark, 10)
    if hard:
        solid(x, y, z+h/2, 2*r*.9, 2*r*.9, h)


def sheet(corners, c, sag=.25, n=5):
    """A cloth between four corners (counter-clockwise), hanging in its middle, seen from both sides."""
    a, b, d, e = (Vector(p) for p in corners)
    at = lambda u, v: (a*(1-u)+b*u)*(1-v)+(e*(1-u)+d*u)*v-Vector((0, 0, sag*4*(u*(1-u)+v*(1-v))*.5))
    for i in range(n):
        for j in range(n):
            q = [at(i/n, j/n), at((i+1)/n, j/n), at((i+1)/n, (j+1)/n), at(i/n, (j+1)/n)]
            face(q, c, (0, 0, 1)).smooth = True
            face([p-Vector((0, 0, .02)) for p in q], c, (0, 0, -1)).smooth = True


def post(x, y, z1, c=wood, w=.16, hard=True, z0=0.):
    box(x, y, (z0+z1)/2-.15, w, w, z1-z0+.3, c, hard=False)
    if hard:
        solid(x, y, (z0+z1)/2, w, w, z1-z0)


def table(x, y, w=1.8, d=.8, h=.85, c=wood, turn=0.):
    r = fk._turned(turn)
    box(x, y, h-.04, w, d, .08, c, turn)
    for a in sides:
        for b in sides:
            p = r @ Vector((a*(w/2-.1), b*(d/2-.1), 0))
            box(x+p.x, y+p.y, h/2-.04, .09, .09, h-.08, c, turn)
    solid(x, y, h/2, w, d, h, turn)


def solarpanel(x, y, z, w, d, tilt, turn=0., c=cell):
    box(x, y, z, w, d, .07, steel, turn, tilt)
    r = fk._turned(turn, tilt)
    u, v, n = r @ Vector((1, 0, 0)), r @ Vector((0, 1, 0)), r @ Vector((0, 0, 1))
    m = Vector((x, y, z))+n*.045
    face([m+u*(a*(w/2-.05))+v*(b*(d/2-.05)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], c, n)
    with fine():
        for i in range(1, round(w)):
            q = m+u*(-w/2+w*i/round(w))+n*.006
            face([q-u*.012-v*(d/2-.06), q+u*.012-v*(d/2-.06), q+u*.012+v*(d/2-.06), q-u*.012+v*(d/2-.06)], cellpale, n)


def gable(x0, y0, x1, y1, z, rise, over, c, end, t=.14, hard=True, along='x', ends=None):
    """A pitched roof over the walls x0..x1, y0..y1, its ridge along X (or Y), with its gable walls."""
    if along == 'y':
        w, l = (x1-x0)/2, (y1-y0)
    else:
        w, l = (y1-y0)/2, (x1-x0)
    mx, my = (x0+x1)/2, (y0+y1)/2
    a = math.atan2(rise, w)
    long = (w+over)/math.cos(a)
    for s in sides:
        q = (w+over)/2
        zz = z+rise*(1-q/w)+t/2/math.cos(a)
        if along == 'x':
            box(mx, my+s*q, zz, l+2*over, long, t, c, tilt=-s*math.degrees(a), hard=hard)
        else:
            box(mx+s*q, my, zz, long, l+2*over, t, c, roll=s*math.degrees(a), hard=hard)
        for k in (0, 1):
            f = s*(l/2-.02-.24*k)
            pts = [(mx+f, y0, z), (mx+f, y1, z), (mx+f, my, z+rise)] if along == 'x' else [(x0, my+f, z), (x1, my+f, z), (mx, my+f, z+rise)]
            face(pts, end if not k else (ends or end), ((s, 0, 0) if along == 'x' else (0, s, 0)) if not k else ((-s, 0, 0) if along == 'x' else (0, -s, 0)))
        m = (mx+s*(l/2-.15), my) if along == 'x' else (mx, my+s*(l/2-.15))
        if hard:
            solid(*m, z+rise*.3, *((.25, w*1.1) if along == 'x' else (w*1.1, .25)), rise*.6)
    with fine():
        if along == 'x':
            box(mx, my, z+rise+t+.02, l+2*over, .3, .06, dark)
        else:
            box(mx, my, z+rise+t+.02, .3, l+2*over, .06, dark)


def tyre(x, y, z, r, w, turn=0., flat=False, c=rubber):
    """A wheel: its axle lies along X turned by turn, or upright when flat."""
    prof = ((.55, -.5), (.92, -.5), (1, -.32), (1, .32), (.92, .5), (.55, .5))
    n = 12
    m = fk._turned(turn)
    rings = []
    for q, k in prof:
        ring = []
        for i in range(n):
            a = math.tau*i/n
            p = Vector((q*r*math.cos(a), q*r*math.sin(a), k*w)) if flat else m @ Vector((k*w, q*r*math.cos(a), q*r*math.sin(a)))
            ring.append(Vector((x, y, z))+p)
        rings.append(ring)
    mid = Vector((x, y, z))
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i+1) % n
            o = (a[i]+a[j]+b[i]+b[j])/4-mid
            face([a[i], a[j], b[j], b[i]], c, o)
    ax = Vector((0, 0, 1)) if flat else m @ Vector((1, 0, 0))
    for s, ring in ((-1, rings[0]), (1, rings[-1])):
        face([p-ax*s*w*.18 for p in ring], steel, ax*s)


def guy(a, b):
    bar(a, b, .025, dark, 4)


# ==== caves and stones ========================================================================================

@piece('Cave under basalt columns, 15 m deep, with a quartz seam at its end')
def cave_basalt():
    line = [(0, 7, 3.4, 4.6), (0, 3.4, 2.8, 3.8), (.9, -.4, 2.5, 3.4), (2.6, -3.8, 2.9, 3.9), (3.2, -6.8, 2.4, 3.2)]
    cave(line, basalt, inside, 3, 1.5, 1.5)
    rng = random.Random(5)
    for i in range(62):                                 # the columns lean over the mouth and climb to the back
        k = i/61
        s = sides[i % 2]
        y = 7.7-13.2*k+rng.uniform(-.4, .4)
        off = 4.7+1.9*rng.random()+(1.2 if y < 2 else 0)
        x = s*off+(0 if y > 2 else (2-y)*.32)
        h = 4.2+3.6*rng.random()+2.2*math.sin(math.pi*min(1, k*1.3))
        column(x, y, h, .62+.2*rng.random(), basalt, (-s*(.5+.3*rng.random()), .9*rng.random()), cap=.3, turn=rng.random())
    for i in range(26):
        x, y = rng.uniform(-3.8, 5.6), rng.uniform(-7.6, 6.2)
        column(x*(.9), y, 6.9+1.7*rng.random()-.1*abs(x), .66, basalt, (.5*rng.uniform(-1, 1), .8), z0=4.9, cap=.35, turn=rng.random())
    for s in sides:
        for i in range(5):
            solid(s*5.9+(0 if i < 2 else (i-1)*1.1), 6.3-3*i, 2.6, 2.4, 3, 7.2)
    for i, (x, y, z, t) in enumerate(((1.6, -6.6, .1, 1.7), (4.4, -6.2, .2, 1.3), (4.9, -3.6, .6, 1.1), (3.2, -7.4, 1.7, 1.2))):
        cluster(x, y, z, t, quartz, 7+i, 6)
    for x, y, l in ((-4.8, 9.4, 1.9), (4.6, 9.7, 1.5), (6.4, 8.6, 1.2)):
        rock(x, y, -.5, l, l*.8, l*.75, round(l*10), basalt, 8, .6)
    point('stock', 2.9, -5, 0)
    point('work', 2.4, -4.4, 0, 200)
    point('door', 0, 7.2, 0)


@piece('Cave in red beds: a wide shelter that runs back into a chamber with two ways out')
def cave_red():
    cave([(0, 6.4, 5., 4.2), (0, 3, 4., 3.6), (-.6, 0, 2.6, 3.1), (-2.6, -3, 2.2, 3.), (-5.6, -5.2, 2., 3.), (-8.6, -6.4, 2.2, 3.4)], redrock, redin, 11, 1.7, 1.7, shut=False, n=12)
    for x, y, l, d, h, s in ((-7.4, 3.4, 5, 7, 6.6, 1), (7.4, 3, 5.4, 8, 7.6, 2), (4.8, -3.6, 8, 7, 8.4, 3), (.8, -7.8, 8, 4, 6.4, 5)):
        rock(x, y, -1.2, l, d, h+1.2, s, redrock, 13, .8, top=.22)
    rock(0, 1.4, 4.9, 10.5, 9, 3.4, 9, redrock, 14, .7, solids=False)
    solid(0, 1.4, 6.2, 7, 6.4, 2.4)
    for i, (x, y, z, t) in enumerate(((3, 1.2, 0, .9), (3.6, .4, .3, .7))):
        cluster(x, y, z, t, amberq, 20+i, 5)
    for i in range(3):                                  # somebody has been here
        lathe(-2.4+.5*i, 2.2, [(.05, .0), (.2, .12), (.13, .34), (.09, .4)], redin, 8)
    point('stock', -2.8, 3, 0)
    point('work', 1.6, 2.2, 0, 90)
    point('door', 0, 6.6, 0)
    point('door', -8.8, -6.5, 0, 248)


@piece('Hollow under mossy boulders: low, with a crack to leave by')
def cave_moss():
    cave([(0, 5, 2.4, 3.2), (.3, 2, 2.1, 2.9), (0, -1, 2.5, 3.2), (-1.4, -3.8, 1.5, 2.8), (-2.4, -6.4, 1.3, 2.7)], mossy, inside, 21, 1.5, 1.3, shut=False)
    for x, y, l, d, h, s in ((-5, 2.4, 5, 5.4, 4.6, 1), (5.2, 1.6, 5.4, 6.4, 5.6, 2), (3.6, -4.2, 6.6, 5, 5, 3), (-5.8, -2.6, 4.6, 5, 3.8, 4)):
        rock(x, y, -1, l, d, h+1, s+30, mossy, 11, .9)
    rock(.4, 1, 4., 6.4, 7, 2.6, 41, mossy, 11, .8, solids=False)
    solid(.4, 1, 5, 4.4, 5, 1.8)
    for i, (x, y, z) in enumerate(((-5, 2.4, 4.3), (5.4, 1.4, 5.3), (3.6, -4, 4.7), (-5.6, -2.4, 3.6), (.6, 1.6, 6.), (-.8, -.6, 6.1), (1.6, -.4, 6.), (-4, 3.4, 4), (4.4, 2.8, 5))):
        fk.shrub(x, y, z, .7+.25*(i % 3), ('leaf', 'small', 'grass')[i % 3], i+3)
    for i in range(9):
        a = i*2.4
        fk.shrub(6.2*math.cos(a), 5.4*math.sin(a)-.6, .05, .5+.2*(i % 3), ('leaf', 'small', 'grass')[i % 3], i)
    cluster(1.6, -1.8, 0, .9, quartz, 3, 6)
    point('stock', 1.2, -.4, 0)
    point('work', -.6, -1.2, 0, 90)
    point('door', 0, 5.2, 0)


@piece('The Blue Vault: a hall of glacier ice, 30 m through')
def cave_ice():
    line = [(0, 15, 6.4, 7.6), (.4, 10, 5.4, 6.4), (0, 5, 5.8, 7.4), (-1, 0, 6.6, 8.6), (-1.6, -5, 6, 7.6), (-.4, -10, 4.8, 6.2), (1.4, -15, 4.2, 5.2)]
    fine_ = [tuple(a+(b-a)*k/3 for a, b in zip(p, q)) for p, q in zip(line, line[1:]) for k in range(3)]+[line[-1]]
    cave([(x, y, w+.6*math.sin(i*1.9)**2, h+.7*math.sin(i*2.3)**2) if 0 < i < 18 else (x, y, w, h) for i, (x, y, w, h) in enumerate(fine_)],
         snow, vault, 31, 2.4, 2.2, shut=False, n=20, smooth=True, stops=line)
    for x, y, l, d, h, s in ((-10.4, 11, 7, 9, 7, 1), (10.6, 9, 8, 10, 8.4, 2), (-12.4, -3, 7, 13, 8, 3), (9.6, -5, 7, 13, 9, 4), (8.4, -14.4, 7, 6, 6, 5), (-7.6, -14, 6, 6, 5.4, 6)):
        rock(x*1.13, y, -1.5, l, d, h+1.5, 50+s, snow, 11, 1.3, rough=.3)   # clear of the lining
    for i, (x, y, h) in enumerate(((4.6, 1, 2.6), (3.9, -1.2, 1.7), (-6.4, 2.4, 2.2), (-6., -4.6, 3), (3.4, -7.2, 1.9), (-4.6, 8.2, 1.6))):
        crystal(x, y, -.1, h, .42+.08*h, ice, (.2, .1*h), i)
        solid(x, y, h/2, .8, .8, h)
    for i in range(12):                                 # what hangs from the roof
        a = i*2.4
        x, y = 3.6*math.cos(a)-.6, -14+2.4*i
        z = 6.4 if abs(y) < 8 else 5.2
        lathe(x*.7, y, [(.02, z-1.3-.5*math.sin(i)), (.2, z)], ice, 6)
    point('stock', 3.6, 3.4, 0)
    point('work', -4.6, -1.4, 0, 250)
    point('door', 0, 15.4, 0)
    point('door', 1.8, -15.6, 0, 160)


@piece('An outcrop, twelve metres long and five high', ('', grey, 2), ('_moss', mossy, 7), ('_red', redrock, 12), ('_basalt', basalt, 17))
def outcrop(c, s):
    rock(0, 0, -1.2, 9.6, 5.4, 5.8, s, c, 13, .9)
    rock(4.6, 1.2, -1.2, 5.6, 4.4, 4, s+1, c, 10, .8)
    rock(-4.8, .6, -1.2, 5, 4, 3.3, s+2, c, 10, .8)
    with fine():
        rock(1.6, 3.6, -.6, 2.6, 2, 1.9, s+3, c, 8, .6)
    if c in (mossy, grey):
        for i in range(6):
            fk.shrub(-5+2.1*i, 3.2+.4*math.sin(i*4), .05, .4+.15*(i % 3), ('grass', 'small', 'leaf')[i % 3], i)


@piece('Boulders to crouch behind', ('', grey, 3), ('_moss', mossy, 8), ('_red', redrock, 13), ('_ice', ice, 18))
def stones(c, s):
    for i, (x, y, l, d, h) in enumerate(((0, 0, 2.9, 2.2, 1.7), (2.2, .7, 1.7, 1.5, 1.05), (-2, .8, 1.9, 1.4, 1.25), (.6, -1.8, 1.2, 1.1, .7))):
        rock(x, y, -.5, l, d, h+.5, s*7+i, c, 8, .55, solids=i < 3)


@piece('Seam of quartz in broken rock', ('_blue', quartz, grey), ('_amber', amberq, redrock))
def seam(c, r):
    rock(0, -.5, -.6, 3.6, 2.2, 2.2, 4, r, 9, .6)
    rock(1.9, .3, -.5, 1.9, 1.6, 1.3, 5, r, 8, .5)
    for i, (x, y, z, t) in enumerate(((-.5, .55, 0, 1.5), (.8, .8, 0, 1.1), (-1.5, .4, .1, .9), (.1, -.2, 1.4, 1.1))):
        cluster(x, y, z, t, c, 30+i, 7)


@piece('Spires of ice, up to seven metres')
def spires():
    for i, (x, y, h) in enumerate(((0, 0, 7), (2, .8, 4.6), (-1.9, .5, 5.2), (.8, -1.9, 3.4), (-2.6, -1.4, 2.4), (3.4, -.8, 2.2))):
        crystal(x, y, -.4, h, .5+.13*h, ice if i % 2 else snow, (.12*h*math.sin(i*3), .1*h*math.cos(i*2)), i)
        solid(x, y, h*.3, .8+.18*h, .8+.18*h, h*.75)


@piece('Drift of snow, nine metres')
def drift():
    n = 14
    rows = [[Vector((r*4.6*math.cos(math.tau*i/n)*(1+.12*math.sin(i*2.3)), r*2.6*math.sin(math.tau*i/n)*(1+.15*math.cos(i*1.7)), z)) for i in range(n)] for r, z in ((1, -.4), (.8, .25), (.5, .75), (.2, .98))]
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            j = (i+1) % n
            face([a[i], a[j], b[j], b[i]], snow, (a[i]+b[j])/2+Vector((0, 0, 2))).smooth = True
    face(rows[-1], snow, (0, 0, 1)).smooth = True
    solid(0, 0, .1, 6.6, 3.4, .5)
    solid(0, 0, .5, 3.8, 1.9, .6)


@piece('Fallen giant: a hollow trunk one can walk through, eleven metres')
def log_hollow():
    n = 12
    def ring(y, r, w=0):
        return [Vector((r*(1+w*math.sin(i*2.9))*math.cos(math.tau*i/n), y, 1.35+r*(1+w*math.sin(i*2.9))*math.sin(math.tau*i/n)*1.0)) for i in range(n)]
    ys = [(-5.6, 1.62), (-3, 1.72), (0, 1.8), (3, 1.9), (5.4, 2.1)]
    for col, k, s in ((log, 1, 1), (P('Rotten heartwood', '7d5b3c', tex='timber', span=1.2), .86, -1)):
        rows = [ring(y, r*k, .05 if s > 0 else .02) for y, r in ys]
        for a, b in zip(rows, rows[1:]):
            for i in range(n):
                j = (i+1) % n
                q = [a[i], a[j], b[j], b[i]]
                m = sum(q, Vector())/4
                face(q, col, Vector((m.x, 0, m.z-1.35))*s)
    for y, r, d in ((ys[0][0], ys[0][1], -1), (ys[-1][0], ys[-1][1], 1)):
        a, b = ring(y, r, .05), ring(y, r*.86, .02)
        for i in range(n):
            j = (i+1) % n
            face([a[i], a[j], b[j], b[i]], wood, (0, d, 0))
    for i in range(9):                                  # roots in the air
        a = math.tau*i/9
        p = Vector((1.9*math.cos(a), 5.3, 1.35+1.9*math.sin(a)))
        bar(p, p+Vector((1.5*math.cos(a+.3), 1.1+.4*math.sin(i*3), 1.5*math.sin(a+.3))), .2-.01*i, log, 5)
    for s in sides:
        solid(s*1.7, 0, 1.4, .35, 11, 2.2)
        solid(s*1.15, 0, 2.95, 1.3, 11, .3, roll=s*32)
    solid(0, 0, 3.2, 1.2, 11, .3)
    solid(0, 0, -.25, 2.6, 11, .3)
    for i in range(8):
        fk.shrub(sides[i % 2]*(1.9+.3*math.sin(i)), -4.6+1.3*i, .0, .45, ('leaf', 'grass', 'small')[i % 3], i)
    with fine():
        for i in range(7):
            fk.shrub(.5*math.sin(i*2), -4+1.4*i, 3.2, .3, 'small', i+4)
    point('door', 0, 5.9, 0)
    point('door', 0, -5.9, 0, 180)


@piece('The bones of something large: a spine and ribs one walks under, 16 m')
def bones():
    for i in range(9):
        y = -5.6+1.45*i
        r = 2.9*math.sin(math.pi*(i+1.6)/11.4)+.4
        z = 3.3*math.sin(math.pi*(i+2.2)/12.4)
        rock(0, y, z-.3, .8, .9, .62, i+60, bone, 7, .4, solids=False)
        box(0, y-.1, z+.55, .16, .5, .7, bone, tilt=-20)
        for s in sides:
            if (i, s) in ((3, 1), (6, -1)):
                continue
            q = [Vector((s*.2, y, z)), Vector((s*r*.72, y+.2, z*.96)), Vector((s*r, y+.35, z*.5)), Vector((s*r*.88, y+.35, -.3))]
            sk.tube(q, .17-.008*i, bone, 6, smooth=True)
            solid(s*r*.95, y+.33, z*.35, .34, .34, z*.9)
    solid(0, 0, 3.4, .7, 9, .5)
    rock(0, 9.6, -.5, 2.6, 3.8, 2.3, 71, bone, 10, .6, top=.45)      # the skull
    for s in sides:
        lathe(s*.82, 10.5, [(.36, .78), (.36, .8)], ink, 8)
        sk.tube([Vector((s*.9, 8.6, 1.5)), Vector((s*2.1, 7.7, 2.4)), Vector((s*2.5, 8.9, 3.4))], .15, bone, 6, smooth=True)
    for i in range(6):
        rock(.1*math.sin(i*5), -6.8-.85*i, -.2, .55-.05*i, .6, .55-.05*i, 80+i, bone, 6, .3, solids=False)
    point('stock', 0, 1, 0)


@piece('Nest of a large flier: woven driftwood and four eggs')
def nest():
    rng = random.Random(3)
    for i in range(64):
        a, z = math.tau*i/64*7, .1+.9*(i/64)
        r = 2.1+.3*z
        p = Vector((r*math.cos(a), r*math.sin(a), z))
        d = Vector((-math.sin(a), math.cos(a), rng.uniform(-.2, .25)))*rng.uniform(.9, 1.5)
        bar(p-d*.8, p+d*.8, .06+.05*rng.random(), log if i % 3 else plank, 4)
    fk.disc_solid(0, 0, 2.4, 0, .95, 10, 1.7)
    for i, (x, y) in enumerate(((-.5, .2), (.45, .35), (.1, -.55), (-.6, -.55))):
        lathe(x, y, [(.02, .02), (.26, .16), (.33, .42), (.24, .72), (.02, .9)], bone, 9, True)
        solid(x, y, .4, .5, .5, .8)


@piece('Towers of a burrowing colony, up to four metres, warm inside')
def hive():
    for i, (x, y, h) in enumerate(((0, 0, 4.2), (1.9, .5, 2.7), (-1.6, .9, 3.1), (.6, -1.8, 1.9), (-2.2, -1.2, 1.4))):
        rock(x, y, -.4, .9+.4*h, .9+.36*h, h+.4, 90+i, soil, 9, .6, top=.62, rough=.5)
        with fine():
            for k in range(4):
                a = k*1.7+i
                q = .32*(.9+.4*h)*(1-.2*k)
                lathe(x+q*math.cos(a), y+q*math.sin(a), [(.11, .5+.18*h*k), (.11, .53+.18*h*k)], fire, 6)


@piece('Reeds at the edge of water, five metres')
def reeds():
    rng = random.Random(8)
    for i in range(26):
        x, y = rng.uniform(-2.4, 2.4), rng.uniform(-.9, .9)
        h = rng.uniform(1.1, 1.9)
        a = rng.random()*math.pi
        card((x, y, -.1), (.1*math.sin(i), .1*math.cos(i), h), (.62*math.cos(a), .62*math.sin(a), 0), 'reed', green, .1)
    solid(0, 0, -.5, 3, 1, .2)


@piece('Lick of pale salt, worn hollow by tongues')
def salt():
    rock(0, 0, -.4, 2.4, 1.9, 1.5, 6, snow, 9, .5, top=.2)
    rock(1.7, -.5, -.3, 1.1, 1, .8, 9, snow, 8, .4, solids=False)
    rock(-1.6, .3, -.3, 1.3, 1, .7, 10, bone, 8, .4, solids=False)


# ==== curiosities by the way =================================================================================

@piece('Way shrine: a stone niche with a lamp, tokens and ribbons')
def shrine():
    tier(0, 0, -.4, .35, 2.2, 1.8, 2, 1.6, walling)
    tier(0, -.35, .35, 2.3, 1.3, .8, 1.05, .7, walling)
    for s in sides:
        box(s*.5, .22, 1.05, .24, .44, 1.4, walling)
    tier(0, -.1, 1.75, 2.6, 1.7, 1.5, .5, .5, walling, hard=False)
    box(0, .1, .42, .7, .5, .16, wood)
    lathe(0, .15, [(.09, .5), (.13, .62), (.1, .8), (.03, .86)], lamp, 8)
    with fine():
        for i in range(5):
            lathe(-.25+.13*i, .42, [(.04, .36), (.05, .44), (.02, .5)], (yellow, fruit, bonew)[i % 3], 6)
        for i in range(8):
            a = -1+2*i/7
            box(a, .5+.1*math.sin(i*4), 2.05-.16*(i % 3), .07, .02, .7, (canvas3, canvas4, canvas2, cloth)[i % 4], roll=8*math.sin(i*3))
        bar((-1.15, .5, 2.4), (1.15, .5, 2.4), .02, dark, 4)
    for s in sides:
        post(s*1.15, .5, 2.4, w=.08)


@piece('Cairn with a marker pole')
def cairn():
    rng = random.Random(2)
    for i in range(16):
        t = i/16
        a, r = i*2.4, .62*(1-t)**.8
        rock(r*math.cos(a), r*math.sin(a), 1.35*t-.15, .62-.25*t, .52-.2*t, .36, 100+i, grey, 6, .3, solids=False)
    solid(0, 0, .55, 1, 1, 1.1)
    bar((0, 0, .8), (.08, 0, 3.1), .04, wood, 5)
    face([(.08, .02, 3), (.75, .1, 2.85), (.08, .02, 2.65)], canvas2, (0, 1, 0))
    face([(.08, .0, 3), (.75, .08, 2.85), (.08, .0, 2.65)], canvas2, (0, -1, 0))


@piece('Standing stone, four metres, cut with lines nobody reads')
def menhir():
    tier(0, 0, -.8, 4.2, 1.5, .8, 1, .55, basalt, dx=.22, dy=.1)
    with fine():
        for i in range(5):
            box(.02*i, .4-.021*i, 1+.55*i, .7-.08*i, .06, .05, quartz, roll=(-1)**i*14)
    rock(.9, .3, -.3, .9, .7, .7, 3, basalt, 7, .3, solids=False)


@piece('War walker, dead on its knees since before the settlers')
def walker():
    tier(0, 0, 2.3, 5.4, 3.6, 4.6, 3., 3.6, rust)
    tier(0, 1.4, 3., 4.6, 2.4, 2.4, 1.5, 1.4, steel, dy=.8)
    lathe(0, 3.2, [(.42, 3.5), (.42, 3.55)], ink, 10)
    box(0, 2.98, 3.8, 1.7, .5, .34, dark)
    for s in sides:
        tier(s*2.3, -.3, 2.6, 4.4, 1.1, 2, .9, 1.6, steel)
        tier(s*2.6, 1.5, -.4, 3, 1., 1.3, .85, 1.1, rust, dy=-1.1)
        tier(s*2.6, 1.8, -.5, .5, 1.7, 2.6, 1.2, 1.9, steel)
        tier(s*2.2, -3., -.4, 2.7, .9, 1.2, .8, 1., rust, dy=1.2)
        tier(s*2.2, -3.5, -.5, .4, 1.6, 2.2, 1.1, 1.6, steel)
        pipe([(s*1.4, -1.6, 4.9), (s*1.9, -2.6, 4.2), (s*1.7, -3, 2.6)], .12, dark, 6)
    bar((1.1, .3, 5), (1.9, 5.3, 4.1), .22, dark, 8)
    bar((-1.1, .3, 5), (-1.6, 2.6, 4.4), .22, dark, 8)
    lathe(0, -.6, [(.9, 5.3), (.9, 5.7), (.6, 5.9), (.001, 5.9)], steel, 10)
    bar((.4, -.8, 5.8), (.9, -1.2, 8.2), .04, dark, 4)
    with fine():
        for i in range(9):
            fk.shrub(-1.3+.33*i, -.4+.9*math.sin(i*2.1), 5.35, .3, ('small', 'grass')[i % 2], i)
        for i in range(8):
            card((-1.7+.5*i, 2.4 if i % 2 else 2.31, 2.6+.2*(i % 3)), (0, -.05, -1.1-.3*(i % 2)), (.5, 0, 0), 'ivy', green)
    for i in range(6):
        a = i*1.05
        rock(3.9*math.cos(a), 3.6*math.sin(a), -.3, 1.2, .9, .7+.2*(i % 3), i, grey, 7, .4, solids=False)
    point('stock', 0, 0, 0)


@piece('Two graves with a hull plate for a stone')
def graves():
    for s in sides:
        tier(s*1.1, 0, -.2, .35, 1.1, 2.2, .7, 1.8, gravel, hard=False)
        box(s*1.1, -1.2, .6, .8, .1, 1.3, rust if s > 0 else hullw, tilt=6, roll=s*4)
        solid(s*1.1, -1.2, .5, .8, .15, 1.1)
    with fine():
        lathe(1.1, .9, [(.12, .3), (.16, .42), (.05, .5)], fruit, 7)
        fk.shrub(-1.1, .8, .25, .22, 'heather', 2)


# ==== digging ================================================================================================

@piece('Hoist over a shaft: a red frame, 17 m, its cage waiting at the bank')
def headframe():
    slab(-4, -4, 4, 4, .1, conc, 1.4, holes=[(-1.5, -1.5, 1.5, 1.5)])
    slab(-1.45, -1.45, 1.45, 1.45, .1, grate, .2)       # the cage's floor
    for x in sides:
        for y0, y1 in ((-3, -.7), (3, .7)):
            bar((x*2.8, y0, .1), (x*1.1, y1, 14.4), .24, red, 6)
            solid(x*2.75, y0*.985, 1.2, .6, .6, 2.4)
        bar((x*2.4, 9, .1), (x*.95, .4, 14), .26, red, 6)      # the back stays
        solid(x*2.35, 8.7, 1.1, .7, .8, 2.2)
        tier(x*2.4, 9, -.5, .5, 1.5, 1.5, 1.1, 1.1, conc)
        for z in (3.4, 6.6, 9.6, 12.2):
            k = 2.8-1.7*z/14.4
            q = 3-2.3*z/14.4
            bar((x*k, -q, z), (x*k, q, z), .11, red, 5)
            if x > 0:
                for s in sides:
                    bar((-k, s*q, z), (k, s*q, z), .11, red, 5)
        with fine():
            for i, (z0, z1) in enumerate(((3.4, 6.6), (6.6, 9.6), (9.6, 12.2))):
                a, b = 2.8-1.7*z0/14.4, 2.8-1.7*z1/14.4
                c, d = 3-2.3*z0/14.4, 3-2.3*z1/14.4
                bar((x*a, -c, z0), (x*b, d, z1), .07, red, 4)
                bar((-a, x*c, z0), (b, x*d, z1), .07, red, 4)
    slab(-2, -1.8, 2, 1.8, 14.5, grate, .2, red)
    for x in (-.45, .45):
        fk.city.hoop(0, 0, 0, .1, .1, .1, dark, 6)
        n = 20
        for k, r0, r1 in ((0, 1.65, 1.85),):
            for i in range(n):
                a, b = math.tau*i/n, math.tau*(i+1)/n
                for r, s in ((r1, 1), (r0, -1)):
                    face([(x-.1, r*math.cos(a), 16+r*math.sin(a)), (x+.1, r*math.cos(a), 16+r*math.sin(a)), (x+.1, r*math.cos(b), 16+r*math.sin(b)), (x-.1, r*math.cos(b), 16+r*math.sin(b))], dark, (0, s*math.cos(a), s*math.sin(a)))
                for s in sides:
                    face([(x+s*.1, r0*math.cos(a), 16+r0*math.sin(a)), (x+s*.1, r1*math.cos(a), 16+r1*math.sin(a)), (x+s*.1, r1*math.cos(b), 16+r1*math.sin(b)), (x+s*.1, r0*math.cos(b), 16+r0*math.sin(b))], red, (s, 0, 0))
        for i in range(6):
            a = math.tau*i/6
            bar((x, 0, 16), (x, 1.7*math.cos(a), 16+1.7*math.sin(a)), .05, dark, 4)
        bar((x, -1.7, 16), (x, -.1, 3.2), .03, dark, 4)
        bar((x, 1.6, 16.6), (x*.8, 13, 2), .03, dark, 4)
    bar((-1.4, 0, 16), (1.4, 0, 16), .14, steel, 8)
    for x in sides:
        tier(x*1., 0, 14.5, 16, .5, 1.6, .3, .6, red, hard=False)
        block(x*1.42, 0, .1, 3, .1, 2.8, steel)
        rail([(x*1.75, -1.7), (x*1.75, 1.7)], 14.5, yellow, hard=False)
    slab(-1.5, -1.45, 1.5, 1.45, 3.1, steel, .14)
    with fine():
        box(0, 0, 2.9, .5, .5, .1, lamp)
        box(-2.9, 2.9, 1.2, .5, .2, .7, yellow)
    lathe(0, 0, [(.12, 17.9), (.12, 18.1), (.001, 18.2)], alarm, 8)
    point('work', 0, 2.2, .1, 180)
    point('door', 0, -1.6, .1, 180)


@piece('Winch house of a hoist: an open shed round a drum of rope')
def winch():
    slab(-3, -2.6, 3, 2.6, .1, conc, 1.)
    for x in sides:
        for y in sides:
            post(x*2.8, y*2.4, 3.3, steel, .18)
    box(0, 0, 3.55, 6.6, 5.8, .14, rusty, tilt=6, hard=True)
    for x in sides:
        fk.city.hoop(0, 0, 0, .05, .05, .05, dark, 6)
        block(x*1.35, 0, .1, 1.5, .25, 1.5, red)
    n = 14
    for i in range(n):
        a, b = math.tau*i/n, math.tau*(i+1)/n
        face([(-1.2, .85*math.cos(a), 1.35+.85*math.sin(a)), (1.2, .85*math.cos(a), 1.35+.85*math.sin(a)), (1.2, .85*math.cos(b), 1.35+.85*math.sin(b)), (-1.2, .85*math.cos(b), 1.35+.85*math.sin(b))], dark, (0, math.cos(a), math.sin(a)))
        for x in sides:
            face([(x*1.2, 0, 1.35), (x*1.2, 1.15*math.cos(a), 1.35+1.15*math.sin(a)), (x*1.2, 1.15*math.cos(b), 1.35+1.15*math.sin(b))], red, (x, 0, 0))
    solid(0, 0, 1.3, 2.6, 2, 2.3)
    case(2.3, -1.4, .1, .8, .7, 1.5, white)
    with fine():
        box(2.3, -1.03, 1.2, .5, .04, .3, screen)
    point('work', 2.2, -.4, .1, 180)


@piece('Drift into a hill: a timbered way in, 12 m, with rails and a face to work', ('', grey, inside), ('_red', redrock, redin), ('_moss', mossy, inside))
def drift_mine(c, inn):
    line = [(0, 5, 2.2, 3.7), (0, 2, 2.1, 3.5), (0, -1.5, 2.1, 3.5), (-.6, -4.6, 2.7, 3.8), (-1, -6.6, 2.4, 3.2)]
    cave(line, c, inn, 14, 1.6, 1.6)
    for x, y, l, d, h, s in ((-6, 2.6, 6, 6, 6, 1), (6, 2, 6.4, 7, 7.2, 2), (5, -5, 6, 6.6, 6, 3), (-6.6, -4.4, 5, 6.4, 5.4, 4)):
        rock(x, y, -1.2, l, d, h+1.2, s+110, c, 12, .9, top=.25)
    rock(0, -.8, 4.9, 8, 9, 3.2, 121, c, 12, .8, solids=False)
    solid(0, -.8, 6, 5.6, 6.4, 2.2)
    for i, y in enumerate((5.2, 2.4, -.4, -3)):
        for s in sides:
            box(s*1.75-(.4 if y < -2 else 0), y, 1.55, .3, .3, 3.1, wood)
            solid(s*1.85-(.4 if y < -2 else 0), y, 1.5, .3, .3, 3)
        box(-(.4 if y < -2 else 0), y, 3.2, 4.4, .34, .34, wood)
        with fine():
            box(.9, y-.24, 2.95, .2, .16, .2, lamp)
    for s in sides:
        box(s*.42, .6, .07, .08, 12, .12, steel)
    with fine():
        for i in range(13):
            box(0, 6.2-i, .02, 1.3, .18, .08, wood)
    rock(-2.6, -6.4, -.2, 1.6, 1.4, 1.2, 9, ore, 8, .4, solids=False)
    cluster(-1.6, -7.2, .9, .7, amberq, 4, 5)
    cluster(-.2, -7.2, 1.6, .5, amberq, 5, 5)
    tier(0, -2, .3, 1.15, .95, 1.5, 1.25, 1.9, rust)
    solid(0, -2, .3, .9, 1.4, .5)
    prism([(-.55, -2.85), (.55, -2.85), (.55, -1.15), (-.55, -1.15)], 1.05, 1.22, ore)
    point('work', -1.4, -5.2, 0, 200)
    point('door', .0, 5.6, 0)


@piece('Ore bin on legs: a truck backs in under it')
def orebin():
    for x in sides:
        for y in sides:
            block(x*3, y*2.2, -.4, 5, .34, .34, steel)
        bar((x*3, -2.2, .4), (x*3, 2.2, 4.6), .08, steel, 5)
        bar((x*3, 2.2, .4), (x*3, -2.2, 4.6), .08, steel, 5)
    a = [(-3.2, -2.4, 5.6), (3.2, -2.4, 5.6), (3.2, 2.4, 5.6), (-3.2, 2.4, 5.6)]
    b = [(-.9, -.8, 4.6), (.9, -.8, 4.6), (.9, .8, 4.6), (-.9, .8, 4.6)]
    for i in range(4):
        j = (i+1) % 4
        face([b[i], b[j], a[j], a[i]], rust, (Vector(b[i])+Vector(b[j])).xy.to_3d()-Vector((0, 0, 3)))
    face(b, dark, (0, 0, -1))
    fk.room(0, 0, 6.4, 4.8, 5.6, 2.4, rust, rust, t=.16)
    solid(0, 0, 5.4, 6.4, 4.8, .5)
    rock(0, 0, 6.6, 6, 4.6, 1.8, 12, ore, 10, .5, solids=False, top=.7)
    with fine():
        for i in range(7):
            box(-3+i, 2.45, 6.8, .12, .14, 2.4, steel)
            box(-3+i, -2.45, 6.8, .12, .14, 2.4, steel)
        box(0, 2.6, 5.3, 1.6, .3, .2, lamp)
        letters('ORE', 0, 2.42, 6.9, 1.1, 0, bonew)
    point('stock', 0, 0, 0)


@piece('Belt that climbs from the ground to the lip of a bin, 14 m long and 7 high')
def belt():
    turn, L = 0, 14.
    a, b = Vector((0, -7, 1)), Vector((0, 7, 7.9))
    tilt = math.degrees(math.atan2(6.9, 14))
    m = (a+b)/2
    box(*m, 1.3, (b-a).length, .22, steel, tilt=tilt)
    box(m.x, m.y, m.z+.16, .95, (b-a).length, .1, rubber, tilt=tilt)
    for s in sides:
        box(s*.68, m.y, m.z+.2, .08, (b-a).length, .3, yellow, tilt=tilt)
    solid(m.x, m.y+1.4, m.z+.75, 1.4, (b-a).length-3.2, .5, tilt=tilt)
    for y, h in ((-4.6, 2.1), (0, 4.3), (4.8, 6.6)):
        for s in sides:
            bar((s*1.1, y, 0), (s*.55, y, h), .09, steel, 5)
            solid(s*1.05, y, 1, .3, .3, 2)
        bar((-.9, y, h*.4), (.9, y, h*.4), .06, steel, 4)
    tier(0, -7.2, .6, 2., 1.2, 1.2, 2.2, 2.1, rust, hard=False)
    block(0, -7.2, 0, 1.2, 1.4, 1.4, dark)
    with fine():
        for i in range(11):
            t = (i+.4)/11
            p = a+(b-a)*t
            rock(p.x+.1*math.sin(i*4), p.y, p.z+.12, .5, .5, .32, i, ore, 6, .3, solids=False)


@piece('Drill rig on tracks, its mast up, 9 m')
def drillrig():
    for s in sides:
        tier(s*1.25, 0, 0, .95, .55, 4.2, .55, 3.5, rubber, hard=False)
        solid(s*1.25, 0, .45, .6, 4, .9)
        with fine():
            for i in range(5):
                lathe(s*1.25, 0, [(.0, 0), (.01, .01)], dark, 4)
                box(s*1.54, -1.4+.7*i, .45, .06, .4, .4, steel, roll=0)
    block(0, -.3, .6, 1.2, 2., 3.6, yellow)
    tier(0, -1.1, 1.2, 2.3, 1.9, 1.7, 1.7, 1.5, orange)
    tier(.55, .55, 1.2, 2.9, .9, 1.3, .8, 1., white)
    box(.55, 1.12, 2.3, .7, .06, .7, glass)
    for x in sides:
        for y in (2, 2.5):
            bar((x*.28, y, .2), (x*.28, y, 9), .06, red, 5)
    with fine():
        for i in range(10):
            z = .6+.85*i
            bar((-.28, 2, z), (.28, 2, z+.8), .035, red, 4)
            bar((-.28, 2.5, z+.8), (.28, 2.5, z), .035, red, 4)
    bar((0, 2.25, -.2), (0, 2.25, 6.4), .1, steel, 8)
    box(0, 2.25, 6.2, .6, .7, .9, yellow)
    bar((0, .4, 1.6), (0, 2, 5), .1, steel, 6)
    solid(0, 2.25, 4, .7, .7, 8)
    lathe(0, 2.25, [(.9, -.02), (.75, .18), (.2, .3)], gravel, 9)
    box(-.6, -2, 1.6, .5, .2, .5, dark)
    point('work', 1.8, 2, 0, 270)


@piece('Racks of drill cores under an awning, with a table to log them', ('', gravel, canvas2), ('_ice', ice, canvas))
def cores(c, roofing):
    for k in range(2):
        y = -1.1+1.3*k
        for x in (-1.4, 0, 1.4):
            box(x, y, .35, .1, .8, .7, wood)
        solid(0, y, .5, 3.2, .8, 1)
        for i in range(5):
            r = .07 if c == gravel else .11
            sk.tube([Vector((-1.55, y-.32+.16*i, .78)), Vector((1.55, y-.32+.16*i, .78))], r, c if i % 3 else copper if c == gravel else ice, 6, smooth=True)
    table(0, 1.7, 2.2, .7)
    with fine():
        box(-.6, 1.7, 1.02, .5, .35, .3, screen, tilt=-15)
        box(.5, 1.7, .9, .8, .4, .06, wood)
        bar((.2, 1.7, .97), (.85, 1.7, .97), .05, copper, 6)
    for x in sides:
        for y in (-1.9, 2.3):
            post(x*2, y, 2.5 if y < 0 else 2.9, w=.1)
    sheet([(-2.1, -2, 2.5), (2.1, -2, 2.5), (2.1, 2.4, 2.9), (-2.1, 2.4, 2.9)], roofing, .22, 4)
    point('work', .1, 2.6, 0, 180)


@piece('Heap of grey spoil, eleven metres across')
def tailings():
    rock(0, 0, -.8, 10, 8.6, 4.3, 33, gravel, 14, 1.1, top=.75, rough=.3)
    rock(3.8, 2.4, -.6, 5, 4.4, 2.6, 34, gravel, 11, .8, top=.7, rough=.3)
    with fine():
        for i in range(8):
            a = i*.8
            rock(5.4*math.cos(a), 4.6*math.sin(a), -.2, .8, .7, .6, i, gravel, 6, .3, solids=False)


# ==== growing ================================================================================================

def _bed(w, d, rows, c, cellname, h, seed, every=.62, wide=.62):
    rng = random.Random(seed)
    for i in range(rows):
        y = -d/2+(i+.5)*d/rows
        tier(0, y, -.3, .16, w, d/rows*.86, w-.2, d/rows*.4, soil, hard=False)
        n = round(w/every)
        for k in range(n):
            x = -w/2+(k+.5)*w/n+rng.uniform(-.1, .1)
            a = rng.random()*math.pi
            u = Vector((math.cos(a), math.sin(a), 0))*wide*rng.uniform(.8, 1.15)
            up = Vector((rng.uniform(-.12, .12), rng.uniform(-.12, .12), h*rng.uniform(.8, 1.15)))
            card((x, y, .06), up, u, cellname, c, .12)
            card((x, y, .06), up*.94, Vector((-u.y, u.x, 0)), cellname, c, .12)
    solid(0, 0, -.45, w-1, d-1, .2)


@piece('Bed of violet sail crop, 9 x 6 m')
def crop_sail():
    _bed(9, 6, 5, violet, 'lupin', 1.25, 1, .6, .8)


@piece('Bed of gold fibre, 9 x 6 m')
def crop_fibre():
    _bed(9, 6, 5, gold, 'reed', 1.7, 2, .55, .75)


@piece('Kitchen garden, 5 x 4 m, in a border of planks')
def garden():
    _bed(4.6, 3.6, 4, green, 'salad', .5, 3, .55, .6)
    for y in sides:
        box(0, y*1.95, .1, 5, .08, .5, plank)
    for x in sides:
        box(x*2.45, 0, .1, .08, 3.9, .5, plank)
    with fine():
        for i in range(5):
            bar((-2+i, 1.3, 0), (-2+i, 1.3, 1.5), .02, wood, 4)
            card((-2+i, 1.33, .1), (0, 0, 1.3), (.5, 0, 0), 'ivy', green)


@piece('Growing tunnel, 6 x 14 m, open at both ends, benches of seedlings along it')
def tunnel():
    n, r, L = 9, 3., 14.
    ring = lambda y, k=1.: [Vector((k*r*math.cos(math.pi*i/n), y, k*(3.3*math.sin(math.pi*i/n)**.8 if 0 < i < n else 0))) for i in range(n+1)]
    for j in range(8):
        y = -L/2+L*j/7
        q = ring(y)
        with fine():
            for a, b in zip(q, q[1:]):
                bar(a, b, .045, white, 4)
    q0, q1 = ring(-L/2), ring(L/2)
    for i in range(n):
        face([q0[i], q0[i+1], q1[i+1], q1[i]], film, (q0[i]+q0[i+1])/2+Vector((0, L/2, 0)))
    for s in sides:
        for y in (-3.55, 3.55):
            solid(s*2.95, y, .9, .16, 6.9, 1.8)
        solid(s*2.2, 0, 2.6, 1.3, L, .12, roll=s*48)
        block(s*2., 0, 0, .75, 1.1, 12, plank)
        for i in range(17):
            y = -5.6+.7*i
            card((s*(2+.2*math.sin(i*3)), y, .72), (0, 0, .5+.3*(i % 3)), (.6, 0, 0), ('salad', 'fern', 'lupin')[(i//4) % 3], green if (i//4) % 3 < 2 else violet)
            card((s*2, y, .72), (0, 0, .5+.2*(i % 3)), (0, .6, 0), ('salad', 'fern', 'lupin')[(i//4) % 3], green if (i//4) % 3 < 2 else violet)
    solid(0, 0, 3.35, 2.4, L, .1)
    with fine():
        bar((-0, -6.5, 3.05), (0, 6.5, 3.05), .04, steel, 5)
        for i in range(4):
            box(0, -4.8+3.2*i, 2.95, .9, .12, .06, lamp)
    point('door', 0, 7.1, 0)
    point('door', 0, -7.1, 0, 180)
    point('work', .6, 2, 0, 90)
    point('work', -.6, -3, 0, 270)


@piece('Crop dryer: a warm drum on a brick hearth, nine metres with its flue')
def dryer():
    block(0, 0, -.4, 1.1, 4.4, 4.4, walling)
    lathe(0, 0, [(1.9, 1.1), (1.9, 1.4), (1.8, 1.4), (1.8, 5.4), (1.9, 5.4), (1.9, 5.8), (.7, 6.9), (.7, 7.6), (.95, 7.6), (.95, 7.75), (.001, 8.1)], steel, 16)
    fk.disc_solid(0, 0, 1.9, 1.1, 6, 12)
    for i in range(12):
        a = math.tau*i/12
        box(1.84*math.sin(a), 1.84*math.cos(a), 3.4, .62, .06, 3.3, fire if i % 3 else rust, 360*i/12)
    with fine():
        for z in (1.8, 3.4, 5):
            fk.city.hoop(0, 0, z, 1.95, .16, .08, dark, 16)
    tier(0, 2.6, 0, 1.4, 1.4, 1., 1.2, .8, dark)
    box(0, 3.12, .7, .7, .06, .5, fire)
    pipe([(1.5, 0, 6.2), (2.8, 0, 6.2), (2.8, 0, 9)], .2, dark, 8)
    bar((2.8, 0, 0), (2.8, 0, 6.2), .06, steel, 5)
    point('work', 1.5, 3.3, 0, 200)


@piece('Header tank: a round pool of water behind a stone wall, with a sluice')
def header():
    fk.disc_solid(0, 0, 4.4, -.4, 1.5, 16, 3.9)
    n = 20
    for i in range(n):
        a, b = math.tau*i/n, math.tau*(i+1)/n
        q = lambda r, t, z: (r*math.cos(t), r*math.sin(t), z)
        face([q(4.5, a, -.4), q(4.5, b, -.4), q(4.35, b, 1.5), q(4.35, a, 1.5)], walling, q(1, (a+b)/2, 0))
        face([q(3.9, a, .8), q(3.9, b, .8), q(3.9, b, 1.5), q(3.9, a, 1.5)], walling, q(-1, (a+b)/2, 0))
        face([q(3.9, a, 1.5), q(3.9, b, 1.5), q(4.35, b, 1.5), q(4.35, a, 1.5)], conc, (0, 0, 1))
    face([(3.92*math.cos(math.tau*i/n), 3.92*math.sin(math.tau*i/n), 1.2) for i in range(n)], water, (0, 0, 1))
    solid(0, 0, .5, 5.4, 5.4, 1.2)
    box(0, 4.7, 1, 1.5, .9, 1.3, steel, hard=True)
    box(0, 4.9, 1.9, 1.1, .08, .9, rust)
    bar((0, 4.9, 1.6), (0, 4.9, 2.9), .05, steel, 5)
    fk.city.hoop(0, 4.9, 2.9, .3, .05, .05, red, 10)
    pipe([(3.2, 2.8, 1.3), (4.2, 3.7, 1.7), (4.8, 4.2, .2), (6.2, 5.4, .2)], .16, steel, 8)
    point('work', 1.4, 5, 0, 220)


@piece('Loading barn: a roof on posts, 12 x 8 m, high enough for a truck')
def barn():
    for x in (-5.8, 0, 5.8):
        for y in sides:
            block(x, y*3.8, -.4, 4.9, .3, .3, wood)
        bar((x, -3.8, 3.8), (x, 3.8, 3.8 if 0 else 5.), .06, steel, 4)
    for y in sides:
        box(0, y*3.8, 5.02, 12.4, .26, .3, wood)
        with fine():
            for x in (-5.8, 0, 5.8):
                for s in sides:
                    if abs(x+s) < 6:
                        bar((x, y*3.8, 3.9), (x+s*1.1, y*3.8, 4.9), .07, wood, 4)
    gable(-6, -3.9, 6, 3.9, 5.15, 1.7, .6, tin, plank)
    slab(-6, -4, 6, 4, .04, soil, .5)
    for i, (x, z) in enumerate(((-5, 0), (-3.7, 0), (-4.4, 1.05))):
        box(x, -2.9, .04+z+.5, 1.2, 1.4, 1., canvas2 if i % 2 else canvas)
        solid(x, -2.9, .04+z+.5, 1.2, 1.4, 1.)
    with fine():
        for x in (-3, 3):
            box(x, 0, 4.7, 1.2, .2, .08, lamp)
    point('stock', -4.2, -.8, .04)
    point('stock', -4.2, .8, .04)
    point('work', -2.7, -2.6, .04, 270)


@piece('Bales and baskets of the harvest', ('_sail', violet, 'lupin', canvas), ('_fibre', gold, 'reed', canvas2))
def harvest(c, cellname, wrap):
    for i, (x, y, z, t) in enumerate(((-1.2, 0, 0, 4), (.1, .1, 0, -3), (-.5, 0, .82, 8))):
        box(x, y, z+.4, 1.2, 1., .8, wrap, t, bevel=.08)
        solid(x, y, z+.4, 1.2, 1., .8, t)
        with fine():
            for k in (-.3, .3):
                box(x+k, y, z+.4, .05, 1.04, .84, dark, t)
    for i in range(2):
        x = 1.35+.95*i
        lathe(x, -.1, [(.3, 0), (.42, .55), (.4, .55), (.3, .1)], wood, 9)
        solid(x, -.1, .28, .7, .7, .56)
        for k in range(4):
            a = k*1.6
            card((x+.12*math.cos(a), -.1+.12*math.sin(a), .35), (.2*math.cos(a), .2*math.sin(a), .75), (.5*math.sin(a), -.5*math.cos(a), 0), cellname, c, .2)


@piece('Fence of posts and wire, 8 m')
def fence():
    for i in range(5):
        x = -4+2*i
        box(x, 0, .55, .12, .12, 1.4, wood, roll=3*math.sin(i*5))
    with fine():
        for z in (.4, .75, 1.1):
            bar((-4, 0, z), (4, 0, z), .012, dark, 3)
    solid(0, 0, .55, 8, .1, 1.1)


@piece('Dry stone wall, 6 m: low cover')
def drywall():
    rng = random.Random(4)
    for j in range(3):
        x = -3.05
        while x < 2.8:
            w = rng.uniform(.55, 1.1)
            w = min(w, 3.05-x)
            box(x+w/2, rng.uniform(-.05, .05), .15+.36*j, w-.04, .62-.07*j, .36, walling if rng.random() < .7 else grey, rng.uniform(-3, 3), bevel=.05)
            x += w
    solid(0, 0, .5, 6.1, .55, 1.2)
    with fine():
        for i in range(5):
            fk.shrub(-2.6+1.3*i, .45*(-1)**i, 0, .28, ('grass', 'small')[i % 2], i)


@piece('Ridge tractor: a cab between two long tracks')
def tractor():
    for s in sides:
        tier(s*1.05, 0, 0, 1., .6, 3.9, .6, 3., rubber, hard=False)
        solid(s*1.05, 0, .5, .65, 3.7, 1.)
        box(s*1.05, 0, 1.06, .72, 3.2, .1, yellow)
    tier(0, .9, .6, 1.7, 1.4, 1.9, 1.2, 1.6, yellow)
    tier(0, -.6, .6, 2.7, 1.5, 1.4, 1.3, 1.2, white)
    for y, t in ((.03, 0), (-1.22, 180)):
        box(0, y, 2.1, 1.1, .06, .8, glass, t)
    box(0, -.6, 2.78, 1.6, 1.6, .1, yellow)
    bar((.5, 1.3, 1.6), (.5, 1.3, 2.5), .06, dark, 6)
    box(0, -1.9, .55, 2.6, .7, .16, steel)
    with fine():
        for i in range(6):
            box(-1.1+.44*i, -2.1, .25, .08, .3, .6, steel, tilt=20)
        for s in sides:
            box(s*.45, 1.86, 1.3, .25, .06, .18, lamp)


# ==== living =================================================================================================

def _home(col, w, d, porch, seed, enter=True):
    """A gabled house, w x d, with a porch along its front."""
    wall, trim, top, floor, awn = col
    fk.footing(-w/2, -d/2, w/2, d/2, walling, plank)
    dx = w*.2
    pane = None
    fk.room(0, 0, w, d, 0, 2.9, wall, wash, t=.26, frame=trim,
            north=[door(-dx, leaf=trim if enter else None), window(w*.22, 1.5, 1.)],
            south=[window(0, 1.5, 1., pane=glass)], east=[window(0, 1.2, .9, sill=1.2, pane=glass)], west=[])
    gable(-w/2, -d/2, w/2, d/2, 2.9, d*.24, .45, top, wall, ends=wash)
    slab(-w/2, -d/2, w/2, d/2, 2.94, plank, .08)
    slab(-w/2, d/2, w/2, d/2+porch, .06, floor, .9)
    for i in range(4):
        x = -w/2+.2+(w-.4)*i/3
        if abs(x-dx) > .9:
            post(x, d/2+porch-.15, 2.35, trim, .13)
    m = d/2+porch/2+.1
    box(0, m, 2.6, w+.5, porch+.55, .08, top, tilt=-9, hard=True)
    with fine():
        box(dx+1.1, d/2+.1, 2.1, .2, .16, .28, lamp)
        for i in range(6):
            card((-w/2+.4+.5*i, d/2+porch-.1, 2.36), (0, .02, -.7-.2*(i % 2)), (.5, 0, 0), 'ivy', green)
    x = -w*.24                                          # a bench under the eaves
    box(x, d/2+.4, .5, 1.9, .5, .08, wood)
    for s in sides:
        box(x+s*.8, d/2+.4, .27, .1, .44, .42, wood)
    solid(x, d/2+.4, .3, 1.9, .5, .5)
    pipe([(w*.32, -d*.18, 2.9), (w*.32, -d*.18, 2.9+d*.24+1.1)], .16, dark, 8)
    # Inside: a bed, a table, a stove.
    box(-w/2+1.35, -d/2+.85, .42, 2., .95, .16, awn)
    box(-w/2+1.35, -d/2+.85, .25, 2.05, 1., .3, wood, hard=True)
    table(w*.12, -d/2+1.15, 1.4, .7)
    block(w*.32, -d*.18-.1, .08, 1., .7, .6, dark)
    with fine():
        box(w*.32, -d*.18+.23, .6, .36, .04, .24, fire)
        lathe(w*.12, -d/2+1.15, [(.05, .86), (.12, .95), (.1, 1.1)], bone, 7)
        box(w/2-.35, .3, 1.6, .3, 1.6, .06, wood)
        for i in range(4):
            box(w/2-.35, -.3+.4*i, 1.75, .18, .16, .22, (fruit, bone, awn, yellow)[i])
    point('door', dx, d/2+.1, .08)
    point('work', dx*.3, -d*.02, .08, 180)
    point('post', x+1.6, d/2+1, .06)


@piece('Cottage with a porch, 8 x 6 m: one room, a stove, a bed', ('_c', 'c'), ('_l', 'l'), ('_a', 'a'))
def cottage(k):
    _home(FACTION[k], 8, 6, 2, 1)


@piece('Longhouse for a crew or for travellers, 13 x 6 m, a porch along all of it', ('_c', 'c'), ('_l', 'l'), ('_a', 'a'))
def bunkhouse(k):
    wall, trim, top, floor, awn = FACTION[k]
    w, d, porch = 13, 6, 2.4
    fk.footing(-w/2, -d/2, w/2, d/2, walling, plank)
    fk.room(0, 0, w, d, 0, 3., wall, wash, t=.26, frame=trim,
            north=[door(0, leaf=trim), window(-4.2, 1.6, 1.), window(4.2, 1.6, 1.)], south=[door(4.4, leaf=trim), window(-4, 1.5, 1., pane=glass), window(0, 1.5, 1.)],
            east=[window(0, 1.4, 1., pane=glass)], west=[window(0, 1.4, 1., pane=glass)])
    gable(-w/2, -d/2, w/2, d/2, 3., 1.5, .5, top, wall, ends=wash)
    slab(-w/2, -d/2, w/2, d/2, 3.04, plank, .08)
    slab(-w/2, d/2, w/2, d/2+porch, .06, floor, .9)
    for i in range(6):
        x = -w/2+.2+(w-.4)*i/5
        post(x, d/2+porch-.15, 2.4, trim, .13)
    box(0, d/2+porch/2+.1, 2.68, w+.5, porch+.55, .08, top, tilt=-8, hard=True)
    for x in (-3.8, 3.8):
        box(x, d/2+.4, .5, 2.6, .5, .08, wood)
        box(x, d/2+.4, .27, 2.3, .4, .42, wood)
        solid(x, d/2+.4, .3, 2.6, .5, .5)
    for x in (-5.2, -2.8, 2.6):                         # two bunks one over the other
        for z in (.45, 1.5):
            box(x, -1.9, z, 2., .95, .12, awn)
        for s in sides:
            box(x+s*1.02, -1.9, .95, .08, .95, 1.74, wood)
        solid(x, -1.9, .9, 2.1, 1., 1.7)
    table(-3, 1.2, 2.6, .8)
    pipe([(5.6, .6, .8), (5.6, .6, 5.4)], .16, dark, 8)
    block(5.6, .6, .08, 1., .8, .8, dark)
    with fine():
        box(5.18, .6, .6, .04, .4, .26, fire)
        for x in (-4, 0, 4):
            box(x, 0, 2.86, .8, .16, .06, lamp)
            box(x+1.4, d/2+.1, 2.15, .2, .16, .28, lamp)
    point('door', 0, d/2+.1, .08)
    point('door', 4.4, -d/2-.1, .08, 180)
    point('work', -3, 2.1, .08, 180)
    point('post', 1.6, d/2+1.4, .06)


@piece('Bakehouse: an oven with a tall chimney under a roof, open to the yard')
def bakehouse():
    fk.footing(-4.5, -3.5, 4.5, 3.5, walling, walling)
    fk.wall((-4.4, -3.4), (4.4, -3.4), 0, 3.1, wash, wash, [door(-3, leaf=wood)], t=.26)
    fk.wall((-4.37, 3.4), (-4.37, -3.27), 0, 3.1, wash, wash, [window(0, 1.6, 1.)], t=.26)
    fk.wall((4.37, -3.27), (4.37, 3.4), 0, 3.1, wash, wash, t=.26)
    for x in (-1.6, 1.5):
        post(x, 3.35, 3.1, wood, .2)
    box(0, 3.35, 3.05, 8.6, .22, .24, wood)
    gable(-4.5, -3.5, 4.5, 3.5, 3.1, 1.6, .5, tin, wash)
    tier(2.3, -1.6, .08, 2.3, 3.2, 3., 2.6, 2.4, walling)
    lathe(2.3, -.12, [(.0, 0), (.001, .001)], ink, 4)
    box(2.3, -.13, 1.15, 1.1, .1, .8, ink)
    box(2.3, -.1, 1., .9, .1, .4, fire)
    box(2.3, .25, .72, 1.5, .7, .12, conc, hard=True)
    tier(2.3, -2.2, 2.2, 8.2, 1.6, 1.4, .9, .9, wash)
    box(2.3, -2.2, 8.3, 1.2, 1.2, .16, walling)
    table(-1.4, .3, 2.6, 1.)
    table(-3.6, -1., .8, 2.4)
    with fine():
        for i in range(7):
            lathe(-2.4+.34*i, .3+.2*math.sin(i*2), [(.05, .85), (.15, .9), (.12, 1.), (.02, 1.04)], canvas2, 7)
        for i in range(5):
            lathe(-3.6, -2+.45*i, [(.05, .85), (.15, .9), (.12, 1.), (.02, 1.04)], canvas2, 7)
        box(0, 3.2, 2.7, .24, .2, .3, lamp)
    sheet([(-4.4, 3.5, 2.8), (-4.4, 5.6, 2.3), (1.4, 5.6, 2.3), (1.4, 3.5, 2.8)][::-1], canvas2, .1, 4)
    for x in (-4.3, 1.3):
        post(x, 5.5, 2.3, wood, .1)
    for i in range(3):
        drum(3.9, 1.2+.7*i, .08, wood, .28, .7)
    point('door', -3, 3.5, .08)
    point('door', -3, -3.6, .08, 180)
    point('work', 2.3, 1.1, .08, 180)
    point('work', -1.4, 1.3, .08, 180)


@piece('Wash place: two lines of linen, stone tubs and a pump')
def washing():
    rng = random.Random(5)
    for y in (-1.6, .4):
        for x in sides:
            post(x*3.6, y, 2.2, wood, .12)
            box(x*3.6, y, 2.15, .1, .9, .09, wood)
        for o in (-.35, .35):
            with fine():
                bar((-3.6, y+o, 2.15), (3.6, y+o, 2.1), .012, dark, 3)
            x = -3.2
            while x < 2.6:
                w, h = rng.uniform(.6, 1.3), rng.uniform(.8, 1.35)
                c = rng.choice([cloth, cloth, canvas2, canvas4, cloth, canvas3])
                a = rng.uniform(-.12, .12)
                q = [(x, y+o, 2.12), (x+w, y+o, 2.12), (x+w, y+o+a, 2.12-h), (x, y+o+a*1.3, 2.12-h)]
                face(q, c, (0, 1, 0))
                face([(p[0], p[1]-.015, p[2]) for p in q], c, (0, -1, 0))
                x += w+rng.uniform(.1, .5)
    for i, x in enumerate((-1.3, .5)):
        block(x, 2.4, 0, .8, 1.5, 1., walling)
        box(x, 2.4, .8, 1.2, .72, .03, water)
        with fine():
            for s in sides:
                box(x+s*.68, 2.4, .84, .14, 1., .1, conc)
                box(x, 2.4+s*.43, .84, 1.5, .14, .1, conc)
    bar((2, 2.4, 0), (2, 2.4, 1.3), .07, steel, 7)
    bar((2, 2.4, 1.1), (1.5, 2.4, 1.05), .04, steel, 5)
    bar((2, 2.4, 1.3), (2.6, 2.4, 1.6), .035, wood, 5)
    solid(2, 2.4, .7, .25, .25, 1.4)
    lathe(3, 2.2, [(.25, 0), (.36, .42), (.34, .42), (.24, .08)], wood, 9)
    point('work', -.4, 3.4, 0, 180)


@piece('Covered well with a windlass')
def well():
    fk.disc_solid(0, 0, 1.15, -.2, .95, 10)
    lathe(0, 0, [(1.2, -.2), (1.12, .95), (.8, .95), (.8, .5)], walling, 14)
    lathe(0, 0, [(.001, .52), (.81, .5)], water, 14)
    for s in sides:
        post(s*1.25, 0, 2.5, wood, .16)
    gable(-1.4, -1., 1.4, 1., 2.4, .8, .25, tin, plank, hard=False)
    bar((-1.2, 0, 1.7), (1.2, 0, 1.7), .1, wood, 7)
    bar((1.2, 0, 1.7), (1.6, 0, 1.7), .03, steel, 5)
    bar((1.6, 0, 1.7), (1.6, .3, 1.5), .03, steel, 5)
    bar((0, 0, 1.7), (0, 0, 1.2), .015, dark, 4)
    lathe(0, 0, [(.13, .95), (.17, 1.25), (.15, 1.25)], wood, 8)
    solid(0, 0, 2.8, 2.8, 1.6, .7)
    point('work', 0, 1.9, 0, 180)


@piece('Fire place: a ring of stones and three logs to sit on')
def campfire():
    for i in range(9):
        a = math.tau*i/9
        rock(.62*math.cos(a), .62*math.sin(a), -.12, .36, .3, .34, i, grey, 6, .2, solids=False)
    for i in range(5):
        a = math.tau*i/5
        bar((.4*math.cos(a), .4*math.sin(a), .05), (.05*math.cos(a), .05*math.sin(a), .5), .05, log, 5)
        crystal(.12*math.cos(a), .12*math.sin(a), .05, .45+.12*(i % 2), .09, fire, (.05*math.cos(a), .05*math.sin(a)), a)
    solid(0, 0, .15, 1.1, 1.1, .4)
    for a in (20, 140, 260):
        r = math.radians(a)
        p = Vector((2.1*math.sin(r), 2.1*math.cos(r), .25))
        s = Vector((math.cos(r), -math.sin(r), 0))
        sk.tube([p-s*.95, p+s*.95], .24, log, 8, smooth=True)
        solid(*p, 1.9, .42, .46, a)
    with fine():
        for s in sides:
            bar((s*.75, 0, 0), (0, 0, 1.4), .025, steel, 4)
        lathe(0, 0, [(.02, .75), (.17, .8), (.19, 1.), (.17, 1.)], dark, 8)
    point('work', 2.3, .4, 0, 270)


@piece('Market table under a sail: fruit, cloth and jars', ('_c', canvas4), ('_l', canvas3), ('_a', canvas2))
def stall(c):
    table(0, .2, 3., 1.)
    for x in sides:
        post(x*1.6, .8, 2.3, wood, .09)
        post(x*1.6, -1.7, 2.7, wood, .09)
    sheet([(-1.8, -1.9, 2.75), (1.8, -1.9, 2.75), (1.8, 1.2, 2.2), (-1.8, 1.2, 2.2)], c, .15, 4)
    box(0, -1.65, .5, 2.6, .5, 1., plank, hard=True)
    with fine():
        for k, x in enumerate((-1.1, -.35, .4, 1.1)):
            box(x, .2, .92, .62, .7, .14, plank, tilt=8)
            for i in range(9):
                p = (x-.2+.2*(i % 3), .0+.2*(i//3), 1.02)
                if k == 2:
                    lathe(p[0], p[1], [(.05, .95), (.07, 1.05), (.04, 1.15)], bone, 6)
                else:
                    box(*p, .14, .14, .12, (fruit, fruit2, bone, yellow)[k], i*20, bevel=.03)
        for i in range(3):
            box(-.9+.9*i, -1.65, 1.1, .6, .4, .2, (canvas4, canvas2, canvas3)[i])
    point('work', .2, -.85, 0)


@piece('Woodpile between stakes')
def woodpile():
    rng = random.Random(1)
    for j in range(5):
        for i in range(9-j % 2):
            x, z = -1.2+.3*i+.15*(j % 2), .15+.26*j
            sk.tube([Vector((x, -.45+rng.uniform(-.06, .06), z)), Vector((x, .45, z))], .145, log if rng.random() < .7 else wood, 6)
    for x in sides:
        post(x*1.45, 0, 1.6, wood, .1)
    solid(0, 0, .68, 2.8, .9, 1.36)
    box(2.2, .2, .22, .5, .5, .5, log)
    solid(2.2, .2, .22, .5, .5, .5)
    bar((2.2, .2, .45), (2.5, .5, 1.05), .025, wood, 5)


@piece('Stores by a door: sacks, a chest, two drums and a jar')
def stores():
    case(-1, 0, 0, 1.1, .7, .7, orange, 6)
    drum(.2, -.1, 0, rust)
    drum(.85, .15, 0, steel)
    for i, (x, z) in enumerate(((-1.2, .7), (-.75, .7))):
        box(x, 0, z+.16, .5, .6, .32, canvas, 10*i, bevel=.1)
    lathe(1.5, -.05, [(.16, 0), (.27, .2), (.24, .5), (.14, .6), (.16, .68)], redrock, 9)


# ==== the road's trades =======================================================================================

@piece('Solar canopy, 14 x 10 m: a truck stands in its shade')
def solarroof():
    for x in sides:
        for y in sides:
            tier(x*5.4, y*3.6, -.5, .9, 1., 1., .8, .8, conc)
            block(x*5.4, y*3.6, .9, 5, .4, .4, steel)
            for a in sides:
                bar((x*5.4, y*3.6, 3.8), (x*5.4+a*1.4, y*3.6, 5.1), .09, steel, 5)
    for y in (-3.6, 0, 3.6):
        box(0, y, 5.2+.045*y, 14, .22, .3, steel)
    with fine():
        for x in (-6, -3, 0, 3, 6):
            box(x, 0, 5.42, .14, 9.8, .16, steel, tilt=2.6)
    for i in range(4):
        for j in range(3):
            solarpanel(-5.25+3.5*i, -3.3+3.3*j, 5.55+.045*(-3.3+3.3*j), 3.35, 3.15, 2.6)
    solid(0, 0, 5.4, 14, 10, .4, tilt=2.6)
    with fine():
        for x in (-3, 3):
            for y in (-2, 2):
                box(x, y, 5.05, 1.5, .24, .1, lamp)
    slab(-7, -5, 7, 5, .04, conc, .6)
    with fine():
        for s in sides:
            face([(s*1.9-.07, -4.6, .046), (s*1.9+.07, -4.6, .046), (s*1.9+.07, 4.6, .046), (s*1.9-.07, 4.6, .046)], yellow, (0, 0, 1))
    point('work', 3, 0, .04, 90)
    point('stock', -4, -1, .04)


@piece('Pump island: two hoses, a price board and a lamp')
def pump():
    slab(-1.7, -.6, 1.7, .6, .16, conc, .6)
    for x in sides:
        block(x*.9, 0, .16, 1.75, .7, .5, white, bevel=.04)
        box(x*.9, .26, 1.4, .5, .03, .34, screen)
        box(x*.9, .0, 1.85, .76, .56, .18, orange)
        with fine():
            sk.tube([Vector((x*1.28, .1, 1.3)), Vector((x*1.62, .2, .6)), Vector((x*1.5, .2, .35)), Vector((x*1.3, .25, .9))], .035, rubber, 6, smooth=True)
            box(x*1.29, .22, 1.05, .1, .2, .3, dark)
    post(0, 0, 3.6, steel, .12, z0=.16)
    box(0, 0, 3.3, 1.5, .14, .8, dark)
    letters('FUEL', 0, .08, 3.3, .5, 0, bonew)
    letters('FUEL', 0, -.08, 3.3, .5, 180, bonew)
    box(0, 0, 3.75, 1.2, .3, .08, lamp)
    point('work', .2, 1.2, 0, 180)


@piece('Fuel tank on a cradle, seven metres, with a ladder', ('', white, orange), ('_rust', rust, steel))
def fueltank(c, trim):
    n = 12
    ring = lambda y, r: [Vector((r*math.cos(math.tau*i/n), y, 1.75+r*math.sin(math.tau*i/n))) for i in range(n)]
    rows = [ring(-3.4, .8), ring(-3.1, 1.25), ring(-1.1, 1.25), ring(1.1, 1.25), ring(3.1, 1.25), ring(3.4, .8)]
    for k, (a, b) in enumerate(zip(rows, rows[1:])):
        for i in range(n):
            j = (i+1) % n
            m = (a[i]+a[j]+b[i]+b[j])/4
            face([a[i], a[j], b[j], b[i]], trim if k == 2 else c, Vector((m.x, m.y*.1, m.z-1.75))).smooth = True
    face(rows[0], c, (0, -1, 0))
    face(rows[-1], c, (0, 1, 0))
    solid(0, 0, 1.75, 2., 6.8, 2.1)
    solid(0, 0, 1.75, 1.4, 6.6, 2.5)
    for y in (-2.2, 2.2):
        block(0, y, -.4, .9, 2.2, .5, conc)
    with fine():
        for s in sides:
            bar((1.35, .2*s, 0), (1.35, .2*s, 3.3), .03, steel, 4)
        for i in range(9):
            bar((1.35, -.2, .3+.33*i), (1.35, .2, .3+.33*i), .02, steel, 4)
        lathe(0, 0, [(.35, 2.95), (.35, 3.15), (.001, 3.2)], steel, 9)
    pipe([(0, 3.4, 1.2), (0, 3.9, 1.2), (0, 3.9, .3), (0, 4.6, .3)], .09, dark, 7)


@piece('Tyre rack under a tarpaulin, and a tyre on the ground')
def tyres():
    for x in (-1.9, 0, 1.9):
        for y in sides:
            box(x, y*.45, 1.2, .08, .08, 2.4, yellow)
    for z in (.35, 1.45):
        for y in sides:
            box(0, y*.32, z, 3.9, .08, .08, yellow)
        for i in range(7):
            tyre(-1.6+.53*i, 0, z+.5, .52, .34)
    solid(0, 0, 1.2, 4, 1.05, 2.4)
    sheet([(-2.1, -.7, 2.45), (2.1, -.7, 2.45), (2.1, .7, 2.35), (-2.1, .7, 2.35)], net, .05, 3)
    tyre(2.8, .5, .17, .52, .34, flat=True)
    tyre(2.86, .46, .5, .5, .32, flat=True)
    solid(2.8, .5, .33, .9, .9, .66)


@piece('Solar bank: three tilted tables, eight metres')
def solar():
    for i in range(3):
        x = -2.75+2.75*i
        solarpanel(x, 0, 1.25, 2.6, 2.2, 32, 180)
        for s in sides:
            bar((x+s*.9, .7, 0), (x+s*.9, .7, .85), .05, steel, 5)
            bar((x+s*.9, -.75, 0), (x+s*.9, -.75, 1.7), .05, steel, 5)
    solid(0, 0, 1.2, 8, 2, .3, tilt=-32)
    solid(0, -.7, .8, 7.8, .2, 1.6)
    case(4.4, -.5, 0, .5, .6, 1.1, white)


@piece('Field cabin, 8 x 3.6 m, on skids: a desk, a bunk, a stove', ('_c', 'c'), ('_l', 'l'), ('_a', 'a'), ('_p', 'p'))
def cabin(k):
    wall, trim, top, floor, awn = FACTION[k]
    skin = {'c': white, 'l': P('Sand panel', 'd3bf97', tex='plate', metal=.2), 'a': P('Sage panel', 'c6cfb8', tex='plate', metal=.1), 'p': orange}[k]
    slab(-4, -1.8, 4, 1.8, .12, grate, .5, edge=dark)
    fk.room(0, 0, 8, 3.6, .0, 2.85, skin, wash, t=.18, frame=dark,
            north=[door(-2.4, w=1.5, h=2.5, leaf=trim), window(.4, 2., 1., pane=None), window(2.9, 1.2, 1., pane=glass)], south=[window(-1, 2.2, .9, pane=glass)],
            east=[window(0, 1.4, .9, pane=glass)], west=[])
    slab(-4.1, -1.9, 4.1, 1.9, 3.02, top if k == 'p' else white, .2, wash, dark)
    for z in (.55, 2.75):
        with fine():
            for s in sides:
                box(0, s*1.8, z, 8.02, .05, .12, trim)
                box(s*4., 0, z, .05, 3.62, .12, trim)
    box(1.6, .3, 3.3, 1.4, 1., .55, steel, hard=True)
    solarpanel(-1.6, 0, 3.35, 2.6, 2., 12)
    with fine():
        lathe(1.6, .3, [(.35, 3.58), (.35, 3.64)], dark, 10)
        bar((3.6, -1.4, 3), (3.6, -1.4, 5.4), .03, dark, 5)
        bar((3.6, -1.4, 5), (3.6, -.9, 5.2), .02, dark, 4)
        box(2.4, 1.86, 2.75, .5, .14, .12, lamp)
        for s in sides:
            box(3.2, s*1.2, -.1, 1.3, .3, .3, steel)
    box(2.4, 2.35, .0, 1.7, 1., .12, grate, hard=True)
    table(-.6, -1.2, 2., .7)
    box(-2.9, -1.1, .5, 1.9, .9, .2, awn)
    box(-2.9, -1.1, .28, 1.95, .95, .3, steel, hard=True)
    with fine():
        for i in range(2):
            box(-1.1+.8*i, -1.4, 1.2, .6, .06, .42, screen)
        for i in range(3):
            box(3.6, -1+.7*i, 1.7, .35, .5, .5, (orange, white, dark)[i])
        box(0, 0, 2.78, 1.4, .16, .05, lamp)
    point('door', 2.4, 1.9, .12)
    point('work', -.6, -.35, .12, 180)
    point('post', 0, 3, 0)


@piece('Work bench with tools under a tarpaulin')
def workbench():
    table(0, -.4, 2.6, .8, .95, steel)
    for x in sides:
        post(x*1.8, -1.3, 2.9, wood, .1)
        post(x*1.8, 1.3, 2.5, wood, .1)
    sheet([(-2, -1.5, 2.95), (2, -1.5, 2.95), (2, 1.5, 2.45), (-2, 1.5, 2.45)], canvas2, .25, 4)
    box(0, -1.25, 1.6, 2.8, .06, 1.2, plank)
    solid(0, -1.25, 1.2, 2.8, .1, 2)
    with fine():
        for i in range(7):
            box(-1.1+.36*i, -1.2, 1.6+.2*math.sin(i*2), .07, .05, .5+.15*(i % 3), (steel, dark, yellow)[i % 3], roll=5*math.sin(i))
        box(-.7, -.4, 1.12, .5, .4, .3, dark, 12)
        box(.6, -.35, 1.05, .6, .3, .16, red)
        lathe(.1, -.4, [(.1, .96), (.1, 1.2), (.04, 1.24)], yellow, 8)
        box(0, 0, 2.5, .3, .14, .1, lamp)
    case(1.2, .7, 0, .7, .5, .9, red)
    drum(-1.3, .8, 0, rust)
    point('work', 0, .45, 0, 180)


def _rover(z, wheels, c):
    tier(0, 0, .55+z, 1.15+z, 2., 4.5, 2.05, 4.3, c, hard=False)
    tier(0, -.35, 1.15+z, 1.95+z, 1.95, 2.8, 1.5, 1.9, dark, hard=False)
    tier(0, -.35, 1.93+z, 2.05+z, 1.6, 2., 1.5, 1.9, c, hard=False)
    tier(0, 1.7, 1.12+z, 1.35+z, 1.7, 1.2, 1.5, 1., c, hard=False)
    box(0, 2.32, .75+z, 1.9, .16, .3, dark)
    solid(0, 0, .85+z, 2.05, 4.5, .7)
    solid(0, -.35, 1.6+z, 1.8, 2.4, .9)
    for i, (x, y) in enumerate(((-1.05, 1.45), (1.05, 1.45), (-1.05, -1.45), (1.05, -1.45))):
        if i in wheels:
            tyre(x, y, .5+(z if z else 0), .5, .36)
        else:
            lathe(x*.92, y, [(.14, .4+z), (.14, .62+z)], steel, 8)
    solid(0, 0, .4, 1.9, 3.6, .7)
    with fine():
        for s in sides:
            box(s*.7, 2.27, 1.+z, .3, .06, .14, lamp)
            box(s*.8, -2.18, 1.+z, .2, .06, .12, alarm)
            box(s*.62, -.35, 2.12+z, .06, 1.9, .08, steel)
        box(0, -.5, 2.24+z, 1.1, 1., .18, canvas2)


@piece('Rover on stands, one wheel off, its tools beside it')
def rover_jacked():
    _rover(.18, (0, 2, 3), white)
    tyre(2.1, 1.7, .18, .5, .36, flat=True)
    for y in (1, 2):
        bar((.9, y*.9, 0), (.9, y*.9, .72), .07, yellow, 5)
    case(1.9, .3, 0, .6, .4, .6, red, 15)
    with fine():
        lathe(1.5, 1.2, [(.3, .0), (.3, .02)], ink, 9)
    point('work', 2.3, 1., 0, 270)


@piece('Rover at rest, dusty, with a load on its roof', ('', white), ('_red', orange))
def rover(c):
    _rover(0, (0, 1, 2, 3), c)


# ==== watching the road =======================================================================================

@piece('Scanner gate over a road of 12 m')
def scanner():
    for s in sides:
        tier(s*8, 0, -.5, 1., 1.6, 1.8, 1.3, 1.5, conc)
        tier(s*8, 0, 1, 6.4, 1., 1.2, .8, .9, white)
        with fine():
            box(s*7.48, 0, 2.6, .06, .5, 2.4, screen)
            box(s*8, .64, 1.5, .5, .06, .7, dark)
    box(0, 0, 6.7, 17.2, 1., .8, white, hard=True)
    box(0, 0, 7.16, 17., .7, .14, orange)
    with fine():
        for i in range(6):
            box(-5+2*i, 0, 6.24, 1., .4, .12, lamp if i % 2 else dark)
        for t in (0, 180):
            letters('STOP FOR SCAN', 0, (.51 if t == 0 else -.51), 6.7, .62, t, ink)
    for s in sides:
        lathe(s*8, 0, [(.12, 7.1), (.12, 7.35), (.001, 7.4)], alarm, 7)


@piece('Barrier arm across half a road, raised a little')
def boom():
    block(0, 0, -.3, 1.1, .5, .6, yellow)
    a, b = Vector((0, .0, 1.05)), Vector((-6.4, 0, 2.5))
    n = 8
    for i in range(n):
        p, q = a+(b-a)*i/n, a+(b-a)*(i+1)/n
        bar(p, q, .07, (red, bonew)[i % 2], 6)
    box(.6, 0, .95, .7, .3, .4, dark)
    lathe(-.0, 0, [(.1, 1.1), (.1, 1.28), (.001, 1.32)], alarm, 7)


@piece('Broad awning on four masts, 10 x 7 m, a search table under it', ('', canvas2), ('_c', canvas4), ('_l', canvas3), ('_a', canvas))
def awning(c):
    for x in sides:
        for y in sides:
            bar((x*4.7, y*3.3, 0), (x*4.3, y*3., 3.6), .09, steel, 6)
            solid(x*4.6, y*3.2, 1.4, .3, .3, 2.8)
            with fine():
                bar((x*6., y*4.3, 0), (x*4.3, y*3., 3.6), .015, dark, 3)
    top = Vector((0, 0, 4.6))
    k = [Vector((-4.6, -3.2, 3.5)), Vector((4.6, -3.2, 3.5)), Vector((4.6, 3.2, 3.5)), Vector((-4.6, 3.2, 3.5))]
    for i in range(4):
        a, b = k[i], k[(i+1) % 4]
        for q in range(4):
            for r in range(4):
                f = lambda u, v: (a*(1-u)+b*u)*(1-v)+top*v-Vector((0, 0, .5*math.sin(math.pi*v)*(1-.0)+.35*math.sin(math.pi*u)*(1-v)))
                p = [f(q/4, r/4), f((q+1)/4, r/4), f((q+1)/4, (r+1)/4), f(q/4, (r+1)/4)]
                p = p if r < 3 else p[:3]
                face(p, c, (0, 0, 1)).smooth = True
                face([v-Vector((0, 0, .02)) for v in p], c, (0, 0, -1)).smooth = True
    bar((0, 0, 0), (0, 0, 4.7), .08, steel, 6)
    solid(0, 0, 1.5, .2, .2, 3)
    table(-1.9, 0, 2.2, .8)
    case(2.2, -1.2, 0, 1.2, .8, .8, orange, 4)
    case(2.3, -1.2, .8, .9, .7, .6, net, -6)
    with fine():
        box(-2.3, 0, 1., .5, .4, .28, screen, tilt=-15)
        box(-1.5, .05, .92, .6, .4, .14, dark, 10)
        box(0, 0, 3.4, .4, .4, .16, lamp)
    point('work', -1.9, 1., 0, 180)
    point('stock', 2.2, .8, 0)


@piece('Basket wall filled with stone, 4 m: low cover')
def gabion():
    for i in range(4):
        rock(-1.5+i, 0, -.3, 1.15, 1.05, 1.42, 200+i, grey, 9, .4, solids=False, top=.08, rough=.12)
        with fine():
            for s in sides:
                box(-2+i, s*.5, .55, .05, .05, 1.15, steel)
    with fine():
        for s in sides:
            for z in (.1, .6, 1.1):
                box(0, s*.52, z, 4.05, .04, .04, steel)
    solid(0, 0, .5, 4, 1., 1.2)


@piece('Basket wall in two courses, 4 m: full cover')
def gabion_high():
    gabion()
    fk._solids.pop()
    for i in range(3):
        rock(-1+i, 0, 1., 1.15, .95, 1.05, 210+i, grey, 9, .4, solids=False, top=.08, rough=.12)
    with fine():
        for s in sides:
            for z in (1.3, 2.):
                box(0, s*.47, z, 3.1, .04, .04, steel)
    solid(0, 0, .5, 4, 1., 1.2)
    solid(0, 0, 1.55, 3.1, .9, 1.)


@piece('Lookout post on stilts: a hut 4 m up with a ladder stair')
def watchtower():
    for x in sides:
        for y in sides:
            bar((x*2.1, y*2.1, -.3), (x*1.7, y*1.7, 4), .14, wood, 6)
            solid(x*2., y*2., 1.6, .32, .32, 3.4)
    with fine():
        for s in sides:
            bar((-2, s*2, .5), (1.8, s*1.8, 3.4), .06, wood, 4)
            if s < 0:
                bar((s*2, -2, .5), (s*1.8, 1.8, 3.4), .06, wood, 4)
    slab(-2.2, -2.2, 2.2, 2.2, 4.1, plank, .2)
    slab(2.2, -.07, 4., 2., 4.1, plank, .2)             # begins where the stairs end, and is wide enough to pass their rail
    stairs(3.1, -6.15, 0, 4.1, 0, wood, w=1.5, hand=wood, step=plank)
    # The slope that carries the feet goes .2 m on over the deck: who comes up slowly or round the corner
    # steps down onto it, and not against its edge.
    solid(3.1, -.07+.1+.12*math.sin(math.radians(34)), 4.1+.1*math.tan(math.radians(34))-.12*math.cos(math.radians(34)), 1.52, .2/math.cos(math.radians(34)), .24, 0, 34, kind='tread')
    for a, b, h in (((-2.1, -2.1), (2.1, -2.1), 0), ((-2.1, 2.1), (-2.1, -2.1), 0), ((2.1, 2.1), (-2.1, 2.1), 0), ((2.1, -2.1), (2.1, -.07), 0)):
        fk.wall(a, b, 4.1, 1.1, plank, plank, t=.14)
    rail([(4., -.07), (4., 2.), (2.2, 2.)], 4.1, wood)
    for x in sides:
        for y in sides:
            box(x*2.05, y*2.05, 5.4, .14, .14, 2.7, wood)
    gable(-2.2, -2.2, 2.2, 2.2, 6.6, .9, .4, tin, plank)
    with fine():
        box(0, 0, 6.4, .3, .3, .12, lamp)
        bar((-1.4, 1.2, 4.1), (-1.4, 1.2, 5.3), .04, dark, 5)
        box(-1.4, 1.3, 5.4, .3, .6, .2, dark)
    point('post', 0, 1.2, 4.1)


# ==== signals =================================================================================================

@piece('Lattice mast, 28 m, on four guys, a dish and a light at its head')
def mast():
    block(0, 0, -.5, .5, 2., 2., conc)
    q = [(.55*math.cos(a), .55*math.sin(a)) for a in (math.pi/2, math.pi/2+math.tau/3, math.pi/2+2*math.tau/3)]
    for x, y in q:
        bar((x, y, .5), (x*.55, y*.55, 27), .07, red, 5)
    k = lambda z: 1-.45*z/27
    with fine():
        for i in range(17):
            z = .8+1.55*i
            for j in range(3):
                a, b = q[j], q[(j+1) % 3]
                bar((a[0]*k(z), a[1]*k(z), z), (b[0]*k(z+1.5), b[1]*k(z+1.5), z+1.5), .03, red if i//3 % 2 else white, 4)
    solid(0, 0, 4, 1.1, 1.1, 8)
    solid(0, 0, 17, .8, .8, 18)
    for i in range(4):
        a = math.tau*(i+.5)/4
        e = (11*math.cos(a), 11*math.sin(a))
        guy((*e, .6), (.3*math.cos(a), .3*math.sin(a), 22))
        guy((*e, .6), (.4*math.cos(a), .4*math.sin(a), 12))
        tier(*e, -.4, .8, 1.1, 1.1, .7, .7, conc)
    for z, t in ((18, 40), (21, 220), (14.5, 130)):
        r = fk._turned(t)
        for s in (0,):
            m = r @ Vector((0, .7, 0))
            n = 10
            c = Vector((m.x, m.y, z))
            d, u = r @ Vector((0, 1, 0)), r @ Vector((1, 0, 0))
            ring = [c+d*.35+u*(.8*math.cos(math.tau*i/n))+Vector((0, 0, .8*math.sin(math.tau*i/n))) for i in range(n)]
            for i in range(n):
                face([c, ring[i], ring[(i+1) % n]], white, d)
                face([c-d*.02, ring[i]-d*.02, ring[(i+1) % n]-d*.02], white, -d)
    for z in (27.2, 13):
        lathe(0, 0, [(.18, z), (.18, z+.3), (.001, z+.4)], alarm, 7)
    bar((0, 0, 27), (0, 0, 29.6), .04, dark, 4)
    point('work', 0, 1.8, 0, 180)


@piece('Dish on a turning mount, five metres across')
def dish():
    block(0, 0, -.5, .6, 2.6, 2.6, conc)
    lathe(0, 0, [(.8, .6), (.55, 1.2), (.5, 2.6), (.75, 2.7), (.75, 3)], white, 12, hard=True)
    box(0, 0, 3.4, 1.7, 1., .9, steel, hard=True)
    r = fk._turned(0, 38)
    n, rows = 16, []
    c = Vector((0, .9, 4.3))
    for q in (0, .35, .7, 1):
        rows.append([c+r @ Vector((2.6*q*math.cos(math.tau*i/n), .75*q*q, 2.6*q*math.sin(math.tau*i/n))) for i in range(n)])
    d = r @ Vector((0, 1, 0))
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            j = (i+1) % n
            f = [a[i], a[j], b[j], b[i]] if a is not rows[0] else [a[0], b[j], b[i]]
            face(f, white, d).smooth = True
            face([p-d*.05 for p in f], steel, -d).smooth = True
    tip = c+d*2.2
    for i in (0, 5, 11):
        bar(rows[-1][i], tip, .035, steel, 4)
    lathe(tip.x, tip.y, [(.18, tip.z-.2), (.18, tip.z+.2)], dark, 8)
    solid(0, 1.2, 4.9, 4.2, 1., 3.2, tilt=38)
    with fine():
        box(0, -.52, 3.4, .9, .04, .4, orange)
    point('work', 1.9, -.6, 0, 280)


@piece('Battery shelter: a low concrete room with cells along its walls')
def battery():
    fk.footing(-2.6, -2.2, 2.6, 2.2, conc, conc)
    fk.room(0, 0, 5.2, 4.4, 0, 2.8, conc, conc, t=.3, north=[door(0, leaf=orange)], east=[window(0, 1.2, .5, sill=2.)], west=[window(0, 1.2, .5, sill=2.)])
    slab(-2.8, -2.4, 2.8, 2.4, 3.05, conc, .25)
    for s in sides:
        for i in range(3):
            case(s*1.95, -1.4+1.05*i, .08, .7, .9, 1.7, white)
            with fine():
                box(s*1.58, -1.4+1.05*i, 1.3, .04, .4, .2, screen)
    with fine():
        for i in range(3):
            lathe(-1.4+1.4*i, 0, [(.3, 3.05), (.3, 3.3), (.42, 3.35), (.1, 3.6)], steel, 9)
        box(0, 0, 2.7, .9, .16, .06, lamp)
    pipe([(2.6, -1, 1.6), (3.1, -1, 1.6), (3.1, -1, .1)], .08, dark, 6)
    point('door', 0, 2.3, .08)
    point('work', 0, -.6, .08, 90)


@piece('Weather gauge: a small mast with cups, a vane and a rain glass')
def gauge():
    for i in range(3):
        a = math.tau*i/3
        bar((1.1*math.cos(a), 1.1*math.sin(a), 0), (0, 0, 2), .04, steel, 5)
    bar((0, 0, 0), (0, 0, 5.2), .05, white, 6)
    solid(0, 0, 1.2, 1, 1, 2.4)
    for i in range(3):
        a = math.tau*i/3
        p = (.55*math.cos(a), .55*math.sin(a), 5.2)
        bar((0, 0, 5.2), p, .02, dark, 4)
        lathe(p[0], p[1], [(.02, 5.08), (.13, 5.16), (.13, 5.26)], orange, 7)
    box(.1, .3, 4.4, .04, .9, .24, orange)
    case(0, .1, 1.5, .5, .35, .6, white, hard=False)
    lathe(.8, .3, [(.1, 0), (.1, 1.2), (.16, 1.5)], steel, 8)


@piece('Line of wind flags between two poles, nine metres')
def flags():
    for x in sides:
        bar((x*4.5, 0, -.2), (x*4.7, 0, 5.2 if x < 0 else 4.3), .06, wood, 5)
        solid(x*4.5, 0, 1.2, .2, .2, 2.6)
    a, b = Vector((-4.7, 0, 5.1)), Vector((4.7, 0, 4.2))
    at = lambda t: a+(b-a)*t-Vector((0, 0, 1.1*4*t*(1-t)))
    for i in range(12):
        with fine():
            bar(at(i/12), at((i+1)/12), .012, dark, 3)
        t = (i+.5)/12
        p, q = at(t-.03), at(t+.03)
        c = (canvas3, canvas2, cloth, canvas4)[i % 4]
        w = Vector((.0, .22+.1*math.sin(i*2), 0))
        f = [p, q, q+w-Vector((-.05, 0, .62)), p+w-Vector((.05, 0, .5))]
        face(f, c, (0, 1, 0))
        face([v-Vector((0, .01, 0)) for v in f], c, (0, -1, 0))


# ==== dug in ==================================================================================================

@piece('Lookout dug into a hill: a slit over the road, a bent way in from the side', ('', grey), ('_red', redrock), ('_moss', mossy))
def bunker(c):
    fk.footing(-4.6, -3, 4.6, 3, conc, conc)
    fk.wall((4.35, 2.75), (-4.35, 2.75), 0, 2.9, conc, conc, [window(-1.9, 2.8, .9, sill=1.2), window(1.9, 2.8, .9, sill=1.2)], t=.5)
    fk.wall((-4.35, -2.75), (4.35, -2.75), 0, 2.9, conc, conc, t=.5)
    fk.wall((-4.35, 3.), (-4.35, -3.), 0, 2.9, conc, conc, t=.5)
    fk.wall((4.35, -3), (4.35, 3), 0, 2.9, conc, conc, [door(-1.6, leaf=orange)], t=.5)
    slab(-4.6, -3, 4.6, 3.6, 3.3, conc, .4)
    tier(0, 3.35, 2.9, 3.5, 9.6, 1.2, 9.2, .6, conc, hard=False)
    fk.wall((6.9, -3), (6.9, 1.4), 0, 2.6, conc, conc, t=.4)              # the dogleg
    fk.wall((4.6, -3.2), (7.1, -3.2), 0, 2.6, conc, conc, t=.4)
    slab(4.6, -3.4, 7.1, -.1, 2.9, conc, .3)
    for x, y, l, d, h, s in ((-6.8, .2, 5, 8, 4.2, 1), (-1, -5.2, 12, 4.2, 5.2, 2), (9.6, -1.4, 4.4, 7, 4, 3), (6, -5.6, 6, 3.4, 4.6, 4)):
        rock(x, y, -1, l, d, h+1, 130+s, c, 12, .9, top=.4)
    rock(0, -.9, 2.9, 9.4, 4.8, 1.7, 141, c, 13, .6, solids=False, top=.6)
    solid(0, -1, 3.6, 6.8, 3.2, 1.)
    for i in range(12):
        fk.shrub(-7+1.25*i, (-.6 if 1 < i < 10 else 2.6)+.5*math.sin(i*4), 4.2 if 1 < i < 10 else .1, .4+.12*(i % 3), ('grass', 'heather', 'small')[i % 3], i)
    bar((2.6, -1, 3.2), (2.6, -1, 5.6), .09, steel, 7)
    box(2.6, -.9, 5.7, .4, .5, .4, dark)
    table(-1.9, 1.9, 2.4, .6, .8, steel)
    case(-3.6, -1.9, .08, 1.1, .8, 1., net)
    case(-2.4, -2., .08, 1., .8, .7, orange)
    box(1.4, -2., .5, 2., .8, .2, canvas)
    box(1.4, -2., .3, 2.05, .85, .3, steel, hard=True)
    with fine():
        box(-1.9, 1.9, .95, .6, .4, .28, screen, 180, tilt=-15)
        box(0, 0, 2.82, 1.2, .16, .06, lamp)
        box(6., .2, 2.4, .4, .2, .16, lamp)
        letters('KEEP LOW', 3.4, 3.02, 2.2, .3, 0, ink)
    point('door', 5.8, .6, 0)
    point('post', 1.9, 2., .08)
    point('post', -.2, 2., .08)
    point('stock', -.6, -1.2, .08)


@piece('Dugout: logs and turf over a pit of one room, open to the front and the side')
def dugout():
    for a, b, o in (((2.6, 2), (-2.6, 2), [window(-1.2, 2., .9), door(1.4)]), ((-2.6, -2), (2.6, -2), []), ((-2.6, 2.1), (-2.6, -2.1), [door(-.4)]), ((2.6, -2.1), (2.6, 2.1), [])):
        fk.wall(a, b, 0, 2.7, log, plank, o, t=.3, frame=wood)
    slab(-3.1, -2.6, 3.1, 2.8, 3., plank, .3, edge=log)
    rock(0, -.3, 2.7, 6.6, 5.6, 1.3, 151, soil, 13, .5, solids=False, top=.5, rough=.2)
    for i in range(14):
        a = i*2.4
        fk.shrub(2.4*math.cos(a)*(.3+.06*i), -.3+2.1*math.sin(a)*(.3+.05*i), 3.4, .5, ('grass', 'small', 'grass', 'heather')[i % 4], i)
    rock(3.8, -.6, -.8, 2.6, 5.4, 2.8, 152, soil, 10, .7, top=.5)
    rock(0, -3.4, -.8, 7, 2.6, 3., 153, soil, 11, .7, top=.5)
    case(1.6, -1.3, 0, 1.2, .8, .8, net)
    box(-1.4, -1.45, .4, 1.9, .8, .2, canvas)
    box(-1.4, -1.45, .2, 1.95, .8, .3, wood, hard=True)
    with fine():
        box(.2, 0, 2.55, .24, .24, .2, lamp)
    point('door', -1.4, 2.2, 0)
    point('door', -2.8, .4, 0, 270)
    point('post', .9, 1.2, 0)
    point('stock', .4, -1, 0)


@piece('Blind of planks and netting to watch animals from, open at the back')
def hide():
    slab(-2.4, -1.5, 2.4, 1.5, .1, plank, .4)
    fk.wall((2.35, 1.4), (-2.35, 1.4), .1, 2.3, plank, plank, [window(0, 3.4, .5, sill=1.15)], t=.12)
    for s in sides:
        a, b = (s*2.32, -s*1.4), (s*2.32, s*1.4)
        fk.wall(a, b, .1, 2.3, plank, plank, t=.12)
    box(0, .1, 2.6, 5.2, 3.6, .1, plank, tilt=-6, hard=True)
    box(0, .1, .55, 3.6, .4, .08, wood)
    solid(0, .1, .35, 3.6, .4, .45)
    for s in sides:
        box(s*1.4, .1, .32, .1, .36, .42, wood)
    sheet([(-3.1, .6, 2.8), (3.1, .6, 2.8), (3.6, 2.9, .3), (-3.6, 2.9, .3)], net, -.2, 5) if False else None
    for i in range(14):
        a = -3+.46*i
        fk.shrub(a, 1.75+.25*math.sin(i*3), 0, .55, ('grass', 'leaf', 'small')[i % 3], i)
        if i % 2:
            fk.shrub(a, .4*math.sin(i*2), 2.75, .5, ('small', 'grass')[i % 2], i)
    with fine():
        lathe(1.5, 1.1, [(.05, 1.25), (.05, 1.5)], dark, 6)
        bar((1.5, .9, 1.45), (1.5, 1.35, 1.5), .06, dark, 7)
    point('door', 0, -1.7, .1, 180)
    point('work', .4, -.5, .1)


# ==== wrecks ==================================================================================================

def hull(rows, n, out, inn, skip=lambda j, i: False, foot=-14., rib=dark, thick=.16, hard=True, x=0., tail=False):
    """A shell lying on the ground, along Y. rows: (y, half width, height of its middle, half height). n plates round
    it, from the right foot over the crown to the left one. skip(row, plate) leaves a hole there."""
    def ring(q, k=0.):
        y, w, m, h = q
        res = []
        for i in range(n+1):
            a = math.radians(foot+(180-2*foot)*i/n)
            res.append(Vector((x+(w-k)*math.copysign(abs(math.cos(a))**.82, math.cos(a)), y, m+(h-k)*math.copysign(abs(math.sin(a))**.82, math.sin(a)))))
        return res
    outs, ins = [ring(q) for q in rows], [ring(q, thick) for q in rows]
    for j in range(len(rows)-1):
        mid = Vector((x, (rows[j][0]+rows[j+1][0])/2, (rows[j][2]+rows[j+1][2])/2))
        for i in range(n):
            if skip(j, i):
                continue
            q = [outs[j][i], outs[j][i+1], outs[j+1][i+1], outs[j+1][i]]
            m = sum(q, Vector())/4
            o = Vector((m.x-mid.x, 0, m.z-mid.z))
            f = face(q, out if callable(out) is False else out(j, i), o)
            f.smooth = True
            p = [ins[j][i], ins[j][i+1], ins[j+1][i+1], ins[j+1][i]]
            face(p, inn, -o)
            for (a, b, c, d), other in (((outs[j][i], outs[j+1][i], ins[j+1][i], ins[j][i]), i == 0 or skip(j, i-1)), ((outs[j][i+1], outs[j+1][i+1], ins[j+1][i+1], ins[j][i+1]), i == n-1 or skip(j, i+1)),
                                        ((outs[j][i], outs[j][i+1], ins[j][i+1], ins[j][i]), j == 0 or skip(j-1, i)), ((outs[j+1][i], outs[j+1][i+1], ins[j+1][i+1], ins[j+1][i]), j == len(rows)-2 or skip(j+1, i))):
                if other:                               # a torn edge has a thickness
                    face([a, b, c, d], dark, (a+b)/2-m)
            if hard:
                v, u = (q[2]+q[3])/2-(q[0]+q[1])/2, (q[1]+q[2])/2-(q[0]+q[3])/2
                solid(m.x-o.normalized().x*thick/2, m.y, m.z-o.normalized().z*thick/2, u.length+.05, abs(v.y)+.02, thick+.1, roll=math.degrees(math.atan2(-u.z, u.x)))
    with fine():
        for j, q in enumerate(rows):
            r = ring(q, thick+.07)
            for i in range(n):
                if not (skip(min(j, len(rows)-2), i) and skip(max(j-1, 0), i)) or (i+j) % 3:
                    bar(r[i], r[i+1], .08, rib, 4)
    return outs


@piece('Lander broken open: its nose, and a torn hold one walks through', ('', hullw, orange), ('_old', rusty, rust))
def lander(c, trim):
    rng = random.Random(7)
    torn = {(j, i) for j in range(6) for i in range(10) if rng.random() < (.2 if j > 1 else .1) and i not in (0, 9)}
    torn |= {(2, 0), (2, 1), (2, 2), (5, 3), (5, 4), (5, 5), (4, 4), (5, 6), (0, 4)}
    rows = [(-10, 2.7, 1.5, 2.4), (-7, 2.9, 1.6, 2.6), (-4, 3, 1.6, 2.7), (-1.4, 3, 1.6, 2.7), (1.4, 3, 1.6, 2.7), (4, 2.9, 1.6, 2.6), (6.4, 2.6, 1.5, 2.4)]
    hull(rows, 10, lambda j, i: trim if j == 3 and i in (2, 3, 6, 7) else c, hullin, lambda j, i: (j, i) in torn)
    nose = [(6.4, 2.6, 1.5, 2.4), (8.4, 2.2, 1.3, 2.), (10.2, 1.5, 1., 1.45), (11.4, .6, .75, .6)]
    hull(nose, 10, lambda j, i: glass if j == 1 and 2 < i < 7 else c, hullin, foot=-40)
    slab(-9.4, -1.9, 0, 0, -.2, dark, .1) if False else None
    for y in (-8, -3, 5):
        box(rng.uniform(-1, 1), y, .12, 1.9, 1.4, .1, steel, rng.uniform(-30, 30))
    case(-1.7, -5.4, 0, 1.3, .9, .9, orange, 8)
    case(-1.8, 2.8, 0, 1.2, .9, 1.1, net, -10)
    case(1.6, 4.2, 0, .9, .9, .7, white, 24)
    with fine():
        for i in range(5):
            sk.tube([Vector((1.6-.7*i, -8+3*i, 3.9)), Vector((1.4-.6*i, -7.6+3*i, 2.9-.2*i)), Vector((1.7-.7*i, -7.2+3*i, 2.3))], .035, red if i % 2 else dark, 5)
        box(0, 6., 3.4, .5, .2, .14, lamp)
    for i in range(7):                                  # the furrow it ploughed
        s = sides[i % 2]
        rock(s*(3.4+.4*rng.random()), -8+3*i, -.4, 2.1, 2.6, 1., 160+i, soil, 8, .4, solids=False, top=.6)
    point('door', 0, -10.3, 0, 180)
    point('stock', -.4, 1.4, 0)
    point('work', .6, 3.2, 0, 60)


@piece('Ribs and skin of a hold, 12 m, open at both ends', ('', hullw), ('_rust', rusty))
def hold(c):
    rng = random.Random(3)
    torn = {(j, i) for j in range(4) for i in range(9) if rng.random() < .34 and i not in (0,)}
    rows = [(-6, 3.1, 1.7, 2.9), (-3, 3.3, 1.8, 3.1), (0, 3.3, 1.8, 3.1), (3, 3.3, 1.8, 3.1), (6, 3.1, 1.6, 2.8)]
    hull(rows, 9, c, hullin, lambda j, i: (j, i) in torn)
    for k in range(2):
        q = 7.6+1.6*k
        r = [Vector(((3-.5*k)*math.cos(a), q, 1.6+(2.8-.5*k)*math.sin(a))) for a in (math.pi*i/9-.25 for i in range(7-2*k))]
        for a, b in zip(r, r[1:]):
            bar(a, b, .09, dark, 5)
    case(1.9, -3.6, 0, 1.2, 1., 1., orange, 12)
    case(1.7, -2.2, 0, 1., 1., .7, net, -8)
    box(-1.2, 2, .1, 2.2, 1.6, .1, c, 20, roll=4)
    point('door', 0, 6.2, 0)
    point('door', 0, -6.2, 0, 180)
    point('stock', 0, -1, 0)


@piece('Sheared tail, its fin nine metres up', ('', hullw, orange), ('_rust', rusty, rust))
def tail(c, trim):
    rows = [(-3.4, 2.1, 1.3, 1.9), (-.6, 1.9, 1.5, 1.7), (2, 1.4, 1.8, 1.3), (4, .6, 2.1, .6)]
    hull(rows, 9, c, hullin, lambda j, i: (j, i) in {(0, 3), (0, 6)}, foot=-30)
    pts = [(-.12, -1.6, 2.9), (-.12, 2.4, 2.9), (-.06, 4.8, 8.8), (-.06, 3.2, 9.1), (.12, -1.6, 2.9), (.12, 2.4, 2.9), (.06, 4.8, 8.8), (.06, 3.2, 9.1)]
    pts = [(x+(z-2.9)*.12, y, z) for x, y, z in pts]
    shape(pts, [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], c)
    face([(x+(.02 if x > .4 else 0), y, z) for x, y, z in (pts[7], pts[6], (pts[5][0]*.4+pts[6][0]*.6, 3.84, 6.44), (pts[4][0]*.4+pts[7][0]*.6, 1.28, 6.62))], trim, (1, 0, 0))
    face([(x-.02, y, z) for x, y, z in (pts[3], pts[2], (pts[1][0]*.4+pts[2][0]*.6, 3.84, 6.44), (pts[0][0]*.4+pts[3][0]*.6, 1.28, 6.62))], trim, (-1, 0, 0))
    solid(.4, 2.2, 5.9, .4, 3., 6., roll=7)
    for s in sides:
        box(s*2.9, 1.6, 1.9-.5*s, 3.4, 1.7, .2, c, s*14, roll=s*14+8, hard=True)
    for i in range(5):
        rock(2.2*math.cos(i*1.3), -3.6+2*math.sin(i*2), -.3, 1.4, 1.2, .8, 170+i, soil, 7, .4, solids=False)


@piece('Engine torn from its wing', ('', hullw), ('_rust', rusty))
def engine(c):
    n = 14
    def ring(y, r):
        return [Vector((r*math.cos(math.tau*i/n), y, 1.35+r*math.sin(math.tau*i/n))) for i in range(n)]
    prof = [(-2.4, .75, dark), (-1.6, 1.15, c), (.6, 1.5, c), (2., 1.45, orange if c == hullw else rust), (2.2, 1.3, steel), (1.4, 1.15, dark), (.9, 1.1, dark)]
    rows = [ring(y, r) for y, r, _ in prof]
    for k, (a, b) in enumerate(zip(rows, rows[1:])):
        for i in range(n):
            j = (i+1) % n
            m = (a[i]+b[j])/2
            o = Vector((m.x, 0, m.z-1.35))*(1 if k < 4 else -1)+(Vector((0, 3, 0)) if k == 3 else Vector())
            face([a[i], a[j], b[j], b[i]], prof[k+1][2], o).smooth = True
    face(rows[-1], ink, (0, 1, 0))
    face(rows[0], ink, (0, -1, 0))
    with fine():
        for i in range(10):
            a = math.tau*i/10
            box(.6*math.cos(a), 1.05, 1.35+.6*math.sin(a), 1., .05, .2, steel, roll=-math.degrees(a), tilt=0)
        for i in range(6):
            pipe([(1.3*math.cos(i), -1.4+.4*i, 1.35+1.3*math.sin(i)), (1.6*math.cos(i+.4), -1+.4*i, 1.35+1.4*math.sin(i+.4))], .05, dark, 5)
    solid(0, -.1, 1.35, 2.2, 4.4, 2.6)
    for s in sides:
        rock(s*1.5, .4*s, -.4, 1.2, 3., .9, 180+s, soil, 8, .4, solids=False)


@piece('Wing on the ground, eleven metres, propped by a boulder', ('', hullw, orange), ('_rust', rusty, rust))
def wing(c, trim):
    pts = [(-5.6, -1.9, .1), (5.4, -.9, 1.5), (5.4, .9, 1.55), (-5.6, 1.9, .15), (-5.6, -1.7, .55), (5.4, -.8, 1.72), (5.4, .8, 1.75), (-5.6, 1.7, .6)]
    shape(pts, [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], c)
    solid(0, 0, .95, 11, 2.7, .35, roll=-7)
    a = [Vector(pts[i]) for i in (4, 5, 6, 7)]
    q = lambda u, v: (a[0]*(1-u)+a[1]*u)*(1-v)+(a[3]*(1-u)+a[2]*u)*v+Vector((0, 0, .02))
    face([q(.72, 0), q(.86, 0), q(.86, 1), q(.72, 1)], trim, (0, 0, 1))
    with fine():
        for i in range(5):
            bar(q(0, .2*i), q(0, .2*i)+Vector((-.7-.2*(i % 3), .1, .1*i-.1)), .05, dark, 4)
        for i in range(3):
            pipe([tuple(q(.1+.2*i, 1.)), tuple(q(.15+.2*i, 1.)+Vector((0, .4, -.3)))], .04, red, 5)
    rock(4., 0, -.5, 2., 1.7, 1.9, 188, grey, 8, .5)


@piece('Spilled freight: burst cases, plates and cable')
def scatter():
    case(0, 0, 0, 1.6, 1.1, 1., orange, 14)
    case(1.9, .8, 0, 1.2, .8, .8, net, -32)
    case(-1.8, -.6, 0, 1.1, .9, .7, white, 50)
    box(-1.2, 1.5, .12, 1.8, 1.1, .08, hullw, 25, tilt=5)
    box(.9, -1.6, .2, 1.4, .9, .08, rust, -20, tilt=14)
    box(-.6, -1.9, .35, .9, .9, .5, steel, 33, tilt=20)
    with fine():
        for i in range(10):
            box(2.6*math.sin(i*2.1), 2.1*math.cos(i*3.3), .08, .3, .2, .14, (steel, rust, orange, white)[i % 4], i*40)
        sk.tube([Vector((-2.4, .2, .05)), Vector((-1.4, .9, .07)), Vector((-.4, 1., .05)), Vector((.8, 1.7, .07)), Vector((2.2, 1.6, .05))], .04, dark, 5)
    point('stock', 1.2, -.6, 0)


@piece('Tripod hoist with a case on its hook')
def tripod():
    for i in range(3):
        a = math.tau*i/3+.5
        bar((2.1*math.cos(a), 2.1*math.sin(a), -.1), (0, 0, 5.2), .09, yellow, 6)
        solid(1.9*math.cos(a), 1.9*math.sin(a), 1., .3, .3, 2.2)
    lathe(0, 0, [(.25, 5), (.25, 5.3), (.001, 5.4)], dark, 8)
    bar((0, 0, 5), (0, 0, 2.4), .025, dark, 4)
    case(0, 0, 1.5, 1., .8, .8, orange, 20)
    with fine():
        for s in sides:
            bar((s*.4, 0, 2.3), (0, 0, 2.8), .015, dark, 3)
        box(1.55, .85, 1.3, .4, .3, .4, red)


@piece('Tracked crawler, dead in its tracks', ('', white, orange), ('_ice', orange, snow))
def crawler(c, top):
    for s in sides:
        for y in (-2.3, 2.1):
            tier(s*1.4, y, -.1, 1.15, .8, 3.4, .8, 2.4, rubber, hard=False)
        solid(s*1.4, 0, .5, .9, 7.4, 1.2)
    tier(0, -.4, .7, 1.3, 2.6, 7., 2.7, 7., dark)
    tier(0, 2.2, 1.3, 3.1, 2.6, 2.2, 2.2, 1.7, c)
    box(0, 3.24, 2.4, 1.9, .06, .8, ink, tilt=-14)
    tier(0, -1.8, 1.3, 3.3, 2.6, 4.6, 2.4, 4.4, c)
    box(0, -1.8, 3.38, 2.5, 4.5, .18, top)
    box(1.32, -1.2, 2.2, .06, 1., 1.4, ink)
    with fine():
        for s in sides:
            for i in range(4):
                box(s*1.35, -3.4+1.1*i, 2.5, .08, .6, .5, ink)
            box(s*.8, 3.38, 1.6, .3, .06, .2, bonew)
        bar((-.8, -3.4, 3.4), (-.9, -3.6, 5.6), .03, dark, 4)
        box(.3, -1, 3.6, 1.1, 1.3, .3, canvas2, 8)
    if top == snow:
        rock(-1.9, 0, -.5, 2.4, 7, 1.4, 190, snow, 10, .5, solids=False, top=.7, rough=.2)
        rock(0, 4.2, -.5, 4, 2.4, 1.3, 191, snow, 10, .5, solids=False, top=.7, rough=.2)


# ==== the expeditions ===========================================================================================

@piece('Ice lab: two orange halls on legs, stairs up to them, a white dome on the roof')
def icelab():
    top = 3.2
    for x, y in ((-8.4, -2), (-8.4, 2), (-2.8, -2), (-2.8, 2), (2.8, -2), (2.8, 2), (8.4, -2), (8.4, 2)):
        k = .2 if y > 0 else -1.1
        bar((x, y+k, 0), (x, y*.8, top), .22, dark, 6)
        block(x, y+k, -.4, .3, 1.3, 1.3, steel)
        solid(x, y+k*.6, 1.5, .5, .8, 3)
    slab(-10, -2.6, 10, 2.6, top+.1, grate, .4, dark, orange)
    fk.room(0, 0, 20, 5.2, top, 3.1, orange, wash, t=.24, north=[door(-1.4, leaf=white), window(5, 3.6, 1.1), window(-6, 3.6, 1.1)], south=[window(5, 3.6, 1.1, pane=glass), window(0, 2, 1.1, pane=glass), window(-6, 3.6, 1.1)],
            east=[window(0, 3.4, 1.4, pane=glass)], west=[window(0, 3.4, 1.4, pane=glass)])
    slab(-10.2, -2.8, 10.2, 2.8, top+3.35, snow, .25, wash, orange)
    fk.wall((2.2, -2.4), (2.2, 2.4), top+.1, 3., wash, wash, [door(-1.2, frame=False)], t=.14)
    with fine():
        for y in sides:
            for z in (.5, 2.6):
                box(0, y*2.62, top+z, 20.02, .06, .16, white)
        box(0, 0, top+3., 3, .2, .06, lamp)
        box(6, 0, top+3., 3, .2, .06, lamp)
        box(-6, 0, top+3., 3, .2, .06, lamp)
    slab(-1.2, 2.6, 4, 4.4, top+.1, grate, .16, dark)
    stairs(4+5., 3.5, 0, top+.1, 270, steel, hand=yellow, step=grate)
    rail([(-1.2, 2.7), (-1.2, 4.35), (4, 4.35)], top+.1, yellow)
    for x in (-1, 3.8):
        block(x, 4.2, 0, top-.1, .16, .16, steel)
    lathe(-6, 0, [(1.5, top+3.3), (1.5, top+3.7), (1.75, top+4.3), (1.6, top+5.2), (1, top+5.9), (.001, top+6.1)], snow, 14, hard=True)
    for x in (4.2, 6.4):
        solarpanel(x, -.4, top+3.95, 2., 2.4, 30, 180)
    bar((8.8, 1.6, top+3.3), (8.8, 1.6, top+7.6), .05, dark, 5)
    table(6, -1.6, 4, .8, .9)
    fk._solids.pop()
    solid(6, -1.6, top+.55, 4, .8, .9)
    for i in range(4):
        case(-8.9, -1.7+1.1*i, top+.1, 1., .9, 1.6, white)
    with fine():
        for i in range(3):
            box(-5+1.4*i, -2.1, top+1.3, .9, .06, .5, screen)
    point('door', 1.4, 2.8, top+.1)
    point('work', 6, -.6, top+.1, 180)
    point('work', -4, -1.2, top+.1, 180)
    point('stock', -7.6, .8, top+.1)
    # Tables are made on the ground: this one was lifted by its solid; draw it there too.
    box(6, -1.6, top+.98, 4, .8, .08, white)


@piece('Weather mast of the pole: 24 m, great cups turning at its head, four braces')
def cupmast():
    block(0, 0, -.6, 1., 4, 4, conc)
    k = lambda z: 1.3-.85*z/21
    for x in sides:
        for y in sides:
            bar((x*1.3, y*1.3, 1), (x*.45, y*.45, 21), .13, dark, 6)
    with fine():
        for i in range(10):
            z, w = 1+2*i, 2.
            for s in sides:
                bar((-k(z), s*k(z), z), (k(z+w), s*k(z+w), z+w), .05, dark, 4)
                bar((s*k(z), k(z), z), (s*k(z+w), -k(z+w), z+w), .05, dark, 4)
    solid(0, 0, 5, 2.4, 2.4, 9)
    solid(0, 0, 15, 1.4, 1.4, 12)
    slab(-1.5, -1.5, 1.5, 1.5, 9, grate, .16, orange)
    slab(-1.1, -1.1, 1.1, 1.1, 21, grate, .2, orange)
    lathe(0, 0, [(.3, 21), (.3, 22.6), (.6, 22.7), (.6, 23.1), (.001, 23.3)], orange, 10)
    for i in range(3):
        a = math.tau*i/3
        p = Vector((3.*math.cos(a), 3.*math.sin(a), 22.9))
        bar((0, 0, 22.9), p, .09, steel, 6)
        t = Vector((-math.sin(a), math.cos(a), 0))
        n = 10
        rows = []
        for q, d in ((1.05, 0), (.9, .5), (.5, .85), (.1, .98)):
            rows.append([p+Vector((math.cos(a), math.sin(a), 0))*q*math.cos(math.tau*j/n)+Vector((0, 0, q*math.sin(math.tau*j/n)))+t*d for j in range(n)])
        for u, v in zip(rows, rows[1:]):
            for j in range(n):
                m = [u[j], u[(j+1) % n], v[(j+1) % n], v[j]]
                o = sum(m, Vector())/4-p
                face(m, orange, o).smooth = True
                face([w-o*.03 for w in m], white, -o).smooth = True
    for i in range(4):
        a = math.tau*(i+.5)/4
        e = (12*math.cos(a), 12*math.sin(a))
        bar((*e, .7), (.4*math.cos(a), .4*math.sin(a), 18), .04, dark, 4)
        tier(*e, -.5, 1., 1.9, 1.9, 1.1, 1.1, conc)
    for z in (21.1, 9.1):
        for s in sides:
            lathe(s*1., s*1., [(.14, z), (.14, z+.25), (.001, z+.3)], alarm, 7)


@piece('Core drill: a red frame of four legs, 14 m, over its string')
def coredrill():
    slab(-3.4, -3.4, 3.4, 3.4, .3, grate, .5, dark, dark, holes=[(-.4, -.4, .4, .4)])
    slab(-1.2, 3.4, 1.2, 4.4, .15, grate, .3, dark)
    for x in sides:
        for y in sides:
            bar((x*3.2, y*3.2, .3), (x*.4, y*.4, 14), .2, red, 6)
            solid(x*3., y*3., 1.4, .6, .6, 2.4)
    with fine():
        for z0, z1 in ((3, 6), (6, 9), (9, 11.6)):
            a, b = 3.2-2.8*z0/14, 3.2-2.8*z1/14
            for s in sides:
                bar((-a, s*a, z0), (b, s*b, z1), .07, red, 4)
                bar((s*a, -a, z0), (s*b, b, z1), .07, red, 4)
                bar((-b, s*b, z1), (b, s*b, z1), .08, red, 4)
                bar((s*b, -b, z1), (s*b, b, z1), .08, red, 4)
    lathe(0, 0, [(.7, 13.6), (.7, 14.2), (.001, 14.5)], dark, 10)
    bar((0, 0, -.5), (0, 0, 10), .13, steel, 8)
    box(0, 0, 8.4, 1., .8, 1.2, yellow)
    lathe(0, 0, [(.36, .3), (.36, 1.1), (.2, 1.3)], yellow, 10)
    solid(0, 0, 1.2, .8, .8, 2.2)
    rail([(-3.3, 3.3), (-3.3, -3.3), (3.3, -3.3), (3.3, 3.3)], .3, yellow)
    case(-2.3, -1.6, .3, .8, 1.2, 1.3, white)
    with fine():
        box(-1.88, -1.6, 1.2, .04, .6, .4, screen)
        for s in sides:
            box(s*1.6, s*1.6, 7, .5, .3, .2, lamp)
    point('work', -1., 1., .3, 135)


@piece('Arched tent for stores, 7 x 11 m, a door at each end')
def quonset():
    n, r, L = 10, 3.5, 11.
    ring = lambda y, k=0.: [Vector(((r-k)*math.cos(math.pi*i/n), y, (3.9-k)*math.sin(math.pi*i/n)**.85 if 0 < i < n else -.1)) for i in range(n+1)]
    a, b, c, d = ring(-L/2), ring(L/2), ring(-L/2, .08), ring(L/2, .08)
    for i in range(n):
        o = (a[i]+a[i+1])/2+Vector((0, L/2, 0))
        face([a[i], a[i+1], b[i+1], b[i]], canvas, o).smooth = True
        face([c[i], c[i+1], d[i+1], d[i]], canvas, -o).smooth = True
    with fine():
        for j in range(6):
            q = ring(-L/2+L*j/5, .1)
            for u, v in zip(q, q[1:]):
                bar(u, v, .05, steel, 4)
    for s in sides:
        solid(s*3.4, 0, 1., .2, L, 2.)
        solid(s*2.75, 0, 2.7, 1.9, L, .14, roll=s*52)
        solid(s*1., 0, 3.75, 2.2, L, .14, roll=s*12)
        y = s*L/2                                       # the ends, with a way through
        for q in (ring(y), ring(y-s*.06)):
            f = Vector((0, 1 if q[0].y*s > L/2-.01 else -1, 0))*s
            for i in range(n):
                lo, hi = (q[i], q[i+1]) if q[i].x > q[i+1].x else (q[i+1], q[i])
                if lo.x <= .85 and hi.x >= -.85:
                    face([hi, lo, (min(lo.x, .85), lo.y, 2.6), (max(hi.x, -.85), lo.y, 2.6)], canvas, f)
                if lo.x > .85:
                    z = max(hi.x, .85)
                    face([lo, hi, (z, lo.y, -.1), (lo.x, lo.y, -.1)][:4], canvas, f) if hi.x >= .85 else face([lo, hi, (.85, lo.y, 2.6), (.85, lo.y, -.1), (lo.x, lo.y, -.1)], canvas, f)
                if hi.x < -.85:
                    face([lo, hi, (hi.x, lo.y, -.1), (lo.x, lo.y, -.1)], canvas, f) if lo.x <= -.85 else face([lo, hi, (hi.x, lo.y, -.1), (-.85, lo.y, -.1), (-.85, lo.y, 2.6)], canvas, f)
        for k in sides:
            solid(k*2.1, y, 1.2, 2.4, .14, 2.4)
            box(k*.93, y, 1.3, .14, .2, 2.7, orange)
        solid(0, y, 3.2, 3.4, .14, 1.1)
        box(0, y, 2.68, 2, .2, .14, orange)
    for s in sides:
        for i in range(3):
            x, y = s*2.5, -3.4+3.4*i
            for z in (.5, 1.2):
                box(x, y, z, 1., 2.4, .06, wood)
                with fine():
                    for k in range(3):
                        box(x, y-.8+.8*k, z+.24, .8, .6, .4, (white, orange, net, ice)[(i+k) % 4])
            for k in sides:
                box(x, y+k*1.2, .8, 1., .08, 1.6, wood)
            solid(x, y, .8, 1.05, 2.5, 1.6)
    with fine():
        for y in (-3, 0, 3):
            box(0, y, 3.6, .9, .16, .08, lamp)
    point('door', 0, 5.6, 0)
    point('door', 0, -5.6, 0, 180)
    point('stock', 0, 0, 0)
    point('work', .7, 2, 0, 90)


@piece('Snow tractor with a blade and a lit cab')
def snowcat():
    for s in sides:
        tier(s*1.5, 0, -.05, 1.1, 1., 4.8, 1., 3.8, rubber, hard=False)
        solid(s*1.5, 0, .5, 1., 4.6, 1.1)
    tier(0, 0, .6, 1.5, 2.1, 4.6, 2.1, 4.4, red)
    tier(0, .7, 1.5, 3.1, 2.3, 2.2, 1.9, 1.7, red)
    box(0, 1.75, 2.4, 1.7, .08, .8, lamp, tilt=-13)
    for s in sides:
        box(s*1.08, .7, 2.4, .06, 1.2, .7, glass, roll=-s*7)
    tier(0, -1.4, 1.5, 1.8, 2.4, 1.9, 2.4, 1.9, dark)
    case(0, -1.4, 1.8, 1.6, 1.3, .7, orange)
    box(0, 3., .75, 4., .16, 1.1, yellow, tilt=12, hard=True)
    for s in sides:
        bar((s*.8, 1.9, .7), (s*.8, 2.9, .6), .09, dark, 5)
        with fine():
            box(s*.7, 1.2, 3.3, .3, .2, .2, lamp)


@piece('Radar in a snow berm: a white ball of 11 m over a bunker with an orange door')
def radome():
    fk.footing(-6, -5, 6, 5, conc, conc)
    fk.room(0, 0, 12, 10, 0, 3.8, conc, conc, t=.6, north=[door(0, 2., 2.7, leaf=orange), window(-4, 2.2, .6, sill=1.3), window(4, 2.2, .6, sill=1.3)], south=[door(3.6, leaf=orange)])
    slab(-6, -5, 6, 5, 4.2, conc, .4)
    fk.wall((-1.2, -4.7), (-1.2, 1), 0, 3.8, conc, conc, [door(1.4, frame=False)], t=.3)
    for s in sides:
        tier(s*8, 0, -.6, 4., 5, 13, 1.6, 10, snow, dx=-s*1.2)
        tier(s*3.8, 5.7, 2.9, 4.3, 5, 1.6, 4.6, .8, snow, hard=False)
        tier(s*2.1, 6.3, -.4, 3.2, .7, 3., .6, 1.2, conc, dy=-.9)
        tier(s*4.6, 6.4, -.6, 1.1, 4.2, 2.8, 3.8, .8, snow, dy=-.6, hard=False)
        solid(s*4.4, 6.2, .3, 3.8, 1.8, 1.4)
    for x in (-4.7, 1.2):
        tier(x+1.2 if x < 0 else x-1, -6.6, -.6, 3.6, 4.2 if x < 0 else 2., 3.6, 3.6 if x < 0 else 1.6, 1.2, snow, dy=1)
    lathe(0, -.4, [(3.9, 4.2), (3.9, 5.), (3.6, 5.)], steel, 18, hard=True)
    n, rows, R, m = 15, [], 5.4, 9.2
    for k in range(9):
        t = math.radians(-51+141*k/8)
        rows.append([Vector((R*math.cos(t)*math.cos(math.tau*(i+.5*(k % 2))/n), -.4+R*math.cos(t)*math.sin(math.tau*(i+.5*(k % 2))/n), m+R*math.sin(t))) for i in range(n)] if k < 8 else [Vector((0, -.4, m+R))])
    for k in range(8):
        a, b = rows[k], rows[k+1]
        for i in range(n):
            j = (i+1) % n
            o = lambda q: sum(q, Vector())/len(q)-Vector((0, -.4, m))
            if k == 7:
                q = [a[i], a[j], b[0]]
                face(q, white, o(q))
                continue
            for q in ([a[i], a[j], b[i if k % 2 == 0 else j]], [b[i], b[j], a[j if k % 2 == 0 else i]]):
                face(q, white, o(q))
                with fine():
                    bar(q[0], q[1], .035, steel, 3)
                    bar(q[1], q[2], .035, steel, 3)
    fk.disc_solid(0, -.4, 5., 5.4, 13, 10)
    with fine():
        box(0, 5.2, 3.2, 1.6, .3, .2, lamp)
        for x in (-3.6, 3):
            box(x, 0, 3.7, 1.6, .2, .06, lamp)
        for i in range(4):
            box(-5.35, -2.7+1.5*i, 1.6, .06, 1., .7, screen)
    case(-4.9, 3.2, .08, 1.4, 1., 1.3, white)
    table(-4.7, -1, 1.2, 4., .9, steel)
    for i in range(3):
        case(4.7, -.6+1.5*i, .08, 1., 1.1, 1.9, dark)
    box(2.4, -4., .5, 2.2, .9, .2, canvas)
    box(2.4, -4., .3, 2.25, .95, .3, steel, hard=True)
    point('door', 0, 5.2, .08)
    point('door', 3.6, -5.2, .08, 180)
    point('work', -3.4, -.6, .08, 270)
    point('post', 3.2, 2.8, .08)
    point('stock', 1.6, 0, .08)


@piece('Boardwalk over water, 8 x 3 m on piles, its deck level with the shore')
def pier():
    slab(-4, -1.5, 4, 1.5, .1, plank, .2, edge=wood)
    for x in (-3.2, 3.2):
        for y in sides:
            sk.tube([Vector((x, y*1.35, -5)), Vector((x, y*1.35, .9))], .15, log, 7)
            solid(x, y*1.4, -.1, .28, .24, 2.)
        box(x, 0, -.25, .2, 3., .2, wood)
    with fine():
        for i in range(8):
            face([(-3.99+i, -1.5, .104), (-3.96+i, -1.5, .104), (-3.96+i, 1.5, .104), (-3.99+i, 1.5, .104)], dark, (0, 0, 1))


@piece('Deck of a rig, 12 x 12 m of plate on four steel piles, level with the shore')
def rigdeck():
    slab(-6, -6, 6, 6, .12, grate, .5, dark, yellow)
    for x in sides:
        for y in sides:
            sk.tube([Vector((x*4.4, y*4.4, -9)), Vector((x*4.4, y*4.4, -.3))], .5, rust, 10, smooth=True)
            solid(x*4.4, y*4.4, -4.6, .9, .9, 8.6)
        with fine():
            bar((x*4.4, -4.4, -4.6), (x*4.4, 4.4, -.8), .16, rust, 6)
            bar((-4.4, x*4.4, -.8), (4.4, x*4.4, -4.6), .16, rust, 6)


@piece('Red gantry over the sea: a truss of 24 m with its winch, a grab on its rope')
def gantry():
    for s in sides:
        for y in (-10, -5):
            block(s*2.4, y, .12, 7, .5, .5, red)
        bar((s*2.4, -10, .5), (s*2.4, -5, 6.6), .12, red, 5)
        for z in (7.2, 9.4):
            box(s*1.4, 2, z, .3, 25, .3, red)
        with fine():
            for i in range(12):
                y = -10+2.05*i
                bar((s*1.4, y, 7.2 if i % 2 else 9.4), (s*1.4, y+2.05, 9.4 if i % 2 else 7.2), .09, red, 4)
    solid(0, 2, 8.3, 3.2, 25, 2.5)
    with fine():
        for i in range(9):
            for z in (7.2, 9.4):
                bar((-1.4, -10+3*i, z), (1.4, -10+3*i, z), .08, red, 4)
    for y in (-10, -5):
        box(0, y, 7, 5.4, .5, .5, red)
    n = 14
    for i in range(n):
        a, b = math.tau*i/n, math.tau*(i+1)/n
        q = lambda x, r, t: (x, -7.5+r*math.cos(t), 1.6+r*math.sin(t))
        face([q(-1.2, 1., a), q(1.2, 1., a), q(1.2, 1., b), q(-1.2, 1., b)], dark, (0, math.cos(a), math.sin(a)))
        for s in sides:
            face([q(s*1.2, 0, a), q(s*1.2, 1.4, a), q(s*1.2, 1.4, b)], yellow, (s, 0, 0))
            face([q(s*1.24, 0, a), q(s*1.24, 1.4, a), q(s*1.24, 1.4, b)], yellow, (-s, 0, 0)) if False else None
    solid(0, -7.5, 1.5, 2.8, 2.8, 2.8)
    box(0, 11, 6.7, 2., 2., .9, yellow)
    for s in (-.3, .3):
        bar((s, 11, 6.4), (s, 11, -1.4), .03, dark, 4)
    tier(0, 11, -2.6, -1.4, 1., 1., 1.9, 1.7, rust, hard=False)


@piece('Sunken tug: a rusted hull on the reef, its wheelhouse aslant')
def tug():
    t = math.radians(13)
    def at(x, y, z):                                    # she lies over on her right side, bow up
        x, z = x*math.cos(t)+z*math.sin(t), -x*math.sin(t)+z*math.cos(t)
        return Vector((x, y, z-.6+.11*y))
    rows = []
    for y, w in ((-9, 2.6), (-6, 3.1), (0, 3.2), (5, 2.6), (8, 1.4), (9.6, .15)):
        bulge = .5 if y < 6 else 1.
        rows.append([at(-w, y, 2.4+bulge*.6), at(-w*.92, y, .6), at(-w*.35, y, -1.1), at(w*.35, y, -1.1), at(w*.92, y, .6), at(w, y, 2.4+bulge*.6)])
    for a, b in zip(rows, rows[1:]):
        for i in range(5):
            m = (a[i]+a[i+1]+b[i]+b[i+1])/4
            c = (a[2]+a[3]+b[2]+b[3])/4+Vector((0, 0, 1.6))
            if (rows.index(a), i) != (2, 0):
                face([a[i], a[i+1], b[i+1], b[i]], rusty if i in (0, 4) else rust, m-c)
        face([a[0]-Vector((0, 0, .5)), a[5]-Vector((0, 0, .5)), b[5]-Vector((0, 0, .5)), b[0]-Vector((0, 0, .5))], rust, (0, 0, 1))
    face(rows[0], rust, (0, -1, 0))
    tilt = 6.3
    solid(.4, -.6, .4, 5.8, 15.4, 3.2, tilt=tilt, roll=13)
    solid(.3, 7.6, 1.5, 2., 4, 3, tilt=tilt, roll=13)
    for (x, y, z, w, d, h, c) in ((0, 1.6, 3.9, 3.6, 4.4, 2.6, hullw), (0, 2., 6.2, 2.8, 2.8, 2., hullw), (0, 2., 7.3, 3.2, 3.2, .2, rust), (0, -4.6, 3.3, 1.6, 1.6, 1.2, steel)):
        p = at(x, y, z-.6)
        box(*p, w, d, h, c, tilt=tilt, roll=13, hard=True)
    p = at(0, 3.45, 5.8)
    box(*p, 2.2, .06, .8, ink, tilt=tilt, roll=13)
    bar(at(0, 1, 6.8), at(0, .6, 10.4), .08, dark, 5)
    bar(at(-.9, .8, 9), at(.9, .8, 9), .04, dark, 4)
    lathe(*at(0, -1.2, 0).xy, [(.5, 3.2), (.42, 5.4)], rust, 9)
    for i in range(4):
        a = math.tau*i/4
        c = at(0, -9.6, -.2)
        box(c.x+.7*math.cos(a), c.y, c.z+.7*math.sin(a), 1.2, .12, .5, copper, roll=-math.degrees(a), tilt=0)
    with fine():
        for i in range(14):
            q = at(sides[i % 2]*3.1, -8+1.15*i, 2.2)
            card(q, (0, 0, -1.4-.5*(i % 3)), (0, .9, 0), 'ivy', green)
    point('stock', 5.2, -2, 0)


@piece('Glass dome of a field laboratory, 12 m across, jade ribs and beds of samples')
def glassdome():
    R, n = 6., 16
    jade = FACTION['a'][1]
    gap = 0
    lathe(0, 0, [(R+.2, -.3), (R+.2, .06)], conc, 24)
    lathe(0, 0, [(.001, .061), (R+.2, .06)], conc, 24)
    solid(0, 0, -.1, 9, 9, .32)
    pts = lambda i, k: Vector((R*math.cos(math.radians(k))*math.sin(math.tau*i/n), R*math.cos(math.radians(k))*math.cos(math.tau*i/n), .06+.8+4.6*math.sin(math.radians(k))))
    for i in range(n):
        a, b = math.tau*(i-.5)/n, math.tau*(i+.5)/n
        front = i in (0, 8)
        for j in range(4):
            q = [pts(i-.5, 22*j), pts(i+.5, 22*j), pts(i+.5, 22*(j+1)), pts(i-.5, 22*(j+1))]
            if front and j == 0:
                continue
            face(q, glass, sum(q, Vector())/4)
        if not front:
            t = 360*i/n
            r = R*math.cos(math.pi/n)
            box(r*math.sin(math.tau*i/n), r*math.cos(math.tau*i/n), .45, 2*R*math.sin(math.pi/n)+.02, .3, .9, white, t)
            solid(r*math.sin(math.tau*i/n), r*math.cos(math.tau*i/n), 1.1, 2*R*math.sin(math.pi/n), .3, 2.2, t)
        with fine():
            for j in range(4):
                bar(pts(i+.5, 22*j), pts(i+.5, 22*(j+1)), .08, jade, 5)
    for s in sides:
        y = s*(R-.2)
        for x in sides:
            box(x*.98, y, 1.35, .24, .7, 2.7, jade)
            solid(x*.98, y, 1.35, .24, .5, 2.7)
        box(0, y, 2.75, 2.2, .7, .24, jade)
    fk.disc_solid(0, 0, 4.6, 3.6, 4., 12)
    with fine():
        lathe(0, 0, [(.5, 5.4), (.7, 5.5), (.6, 5.75), (.001, 5.9)], jade, 10)
    for s in sides:
        block(s*3.3, 0, .06, .75, 1.2, 5., white)
        for i in range(9):
            card((s*3.3, -2.1+.52*i, .74), (0, 0, .6+.3*(i % 3)), (.7, 0, 0), ('fern', 'salad', 'reed')[i % 3], green)
            card((s*3.3, -2.1+.52*i, .74), (0, 0, .6+.3*(i % 3)), (0, .7, 0), ('fern', 'salad', 'reed')[i % 3], green)
    lathe(0, 0, [(1., .06), (1., .8), (.85, .8), (.85, .6), (.001, .6)], white, 14, hard=False)
    lathe(0, 0, [(.001, .7), (.86, .7)], water, 14)
    solid(0, 0, .45, 1.6, 1.6, .8)
    point('door', 0, 6., .06)
    point('door', 0, -6., .06, 180)
    point('work', 1.9, .6, .06, 90)
    point('work', -1.9, -.8, .06, 270)


@piece('Intake pipes: two that run down to the water with grates at their ends, nine metres')
def intake():
    for s in sides:
        pipe([(s*.8, -4.4, 1.3), (s*.8, -.6, 1.2), (s*.8, 2.4, .2), (s*.8, 4.6, -1.)], .5, steel, 12)
        solid(s*.8, -2.4, 1.2, 1., 4.2, 1.)
        solid(s*.8, 1.2, .6, 1., 3.4, 1., tilt=-20)
        for y in (-3.6, -1.):
            block(s*.8, y, -.6, .8, 1.2, .5, conc)


@piece('Small shuttle on its skids, wings folded up, a hose to its flank')
def plane():
    rows = [(-5.4, .5, 1.7, .45), (-4, 1.1, 1.7, .85), (-1, 1.35, 1.7, 1.05), (2.4, 1.25, 1.7, 1.), (4.6, .85, 1.55, .7), (6., .2, 1.4, .2)]
    hull(rows, 12, lambda j, i: ink if j == 3 and 3 < i < 8 else orange if j == 0 else white, hullin, foot=-89.9, hard=False)
    solid(0, 0, 1.7, 2.3, 9.4, 1.8)
    for s in sides:
        pts = [(s*1.1, -3.6, 1.5), (s*1.1, .8, 1.5), (s*4.6, -3.2, 1.8), (s*4.6, -4.6, 1.8)]
        lo = [(x, y, z-.12) for x, y, z in pts]
        face(pts, white, (0, 0, 1))
        face(lo, white, (0, 0, -1))
        for i in range(4):
            j = (i+1) % 4
            face([pts[i], pts[j], lo[j], lo[i]], orange, (Vector(pts[i])+Vector(pts[j]))/2-Vector((s*2.6, -2.6, 1.6)))
        solid(s*2.7, -2.6, 1.6, 3.4, 2.4, .2)
        f = [(s*1., -4.8, 2.1), (s*1., -2.8, 2.1), (s*2., -4.6, 4.4), (s*2., -5.5, 4.4)]
        face(f, white, (s, 0, 0))
        face([(x-s*.09, y, z) for x, y, z in f], orange, (-s, 0, 0))
        for y in (-2.4, 2.):
            bar((s*.6, y, .9), (s*1.1, y, .1), .08, dark, 5)
        box(s*1.1, -.2, .08, .22, 6., .12, dark)
        lathe(s*.6, -5.4, [(.001, 0), (.002, .001)], ink, 4)
    solid(0, -4.6, 3., 3.6, 1.6, 2.4)
    with fine():
        sk.tube([Vector((1.3, .5, 1.4)), Vector((2.6, 1., .1)), Vector((4., 1.6, .08)), Vector((5.4, 1.2, .1))], .05, rubber, 6, smooth=True)
        letters('SD-14', 1.36, .6, 1.9, .5, 90, ink)
    point('work', 2.6, 1.8, 0, 240)


@piece('Hangar, 16 x 12 m: an arch of ribbed sheet, open to the field, a door behind')
def hangar():
    n, r, L = 10, 8., 12.
    ring = lambda y, k=0.: [Vector(((r-k)*math.cos(math.pi*i/n), y, .1+(6.6-k)*math.sin(math.pi*i/n)**.8 if 0 < i < n else -.2)) for i in range(n+1)]
    a, b, c, d = ring(-L/2), ring(L/2), ring(-L/2, .16), ring(L/2, .16)
    for i in range(n):
        o = (a[i]+a[i+1])/2+Vector((0, L/2, 0))
        face([a[i], a[i+1], b[i+1], b[i]], tin, o)
        face([c[i], c[i+1], d[i+1], d[i]], hullin, -o)
        face([b[i], b[i+1], d[i+1], d[i]], orange, (0, 1, 0))
        m, v = (a[i]+a[i+1])/2, a[i+1]-a[i]
        solid(m.x, 0, m.z, v.length+.05, L, .25, roll=math.degrees(math.atan2(-v.z, v.x)))
    with fine():
        for j in range(5):
            q = ring(-L/2+.2+(L-.4)*j/4, .2)
            for u, v in zip(q, q[1:]):
                bar(u, v, .1, steel, 4)
    slab(-8, -6, 8, 6, .08, conc, .7)
    fk.wall((-7.4, -5.8), (7.4, -5.8), 0, 3.4, tin, hullin, [door(-4, leaf=orange), window(2, 3, 1.)], t=.2)
    for i in range(n):
        u, v = a[i]+Vector((0, .2, 0)), a[i+1]+Vector((0, .2, 0))
        if max(u.z, v.z) > 3.5:
            face([u, v, (v.x, v.y, 3.4), (u.x, u.y, 3.4)], tin, (0, -1, 0))
            face([u+Vector((0, .1, 0)), v+Vector((0, .1, 0)), (v.x, v.y+.1, 3.4), (u.x, u.y+.1, 3.4)], hullin, (0, 1, 0))
    solid(0, -5.8, 4.8, 11, .3, 2.8)
    for i in range(3):
        case(-6.2, -4+2*i, .08, 1.2, 1.4, 1.2+.4*(i % 2), (orange, net, white)[i])
    block(-2.2, -4.4, .08, 2.8, .2, 2.6, plank)
    block(2.8, -2.9, .08, 2.4, 2.6, .2, plank)
    table(5.6, -4.8, 2.6, .9, .95, steel)
    drum(6.4, 0, .08, red)
    drum(6.5, .8, .08, rust)
    with fine():
        for x in (-3, 3):
            for y in (-3, 3):
                box(x, y, 5.6 if 1 else 0, 1.4, .3, .1, lamp)
    point('stock', 0, 1., .08)
    point('door', 6.4, 5.8, .08)
    point('door', -4, -6., .08, 180)
    point('work', 5.6, -3.6, .08, 180)
    point('stock', -4.4, -3, .08)


@piece('Small house of a fishing shore, on stilts, painted once', ('_rose', 'c98576'), ('_teal', '5f9a93'), ('_straw', 'd3b26a'))
def stilthouse(rgb):
    c = P('Painted planks '+rgb, rgb, tex='timber')
    for x in (-2.8, 0, 2.8):
        for y in (-2, 2):
            block(x, y, -1., 1.2, .24, .24, log)
    slab(-3.4, -2.6, 3.4, 4.2, 1.3, plank, .16)
    fk.room(0, 0, 6.4, 5, 1.3, 2.8, c, wash, t=.18, frame=bonew, north=[door(-1.4, leaf=bonew), window(1.4, 1.5, 1.)], south=[window(0, 1.5, 1., pane=glass)], east=[window(0, 1.2, .9, pane=glass)])
    gable(-3.2, -2.5, 3.2, 2.5, 4.1, 1.3, .45, tin, c, ends=wash)
    slab(-3.2, -2.5, 3.2, 2.5, 4.14, plank, .08)
    stairs(1.4, 4.2+1.3/math.tan(math.radians(34)), 0, 1.3, 180, wood, step=plank, hand=wood)
    rail([(-3.4, 2.5), (-3.4, 4.1), (.5, 4.1)], 1.3, wood)
    rail([(2.3, 4.1), (3.4, 4.1), (3.4, 2.5)], 1.3, wood)
    box(-2, -1.8, 1.7, 1.9, .9, .3, canvas4)
    solid(-2, -1.8, 1.6, 2., .9, .5)
    with fine():
        box(2.2, 2.6, 3.6, .2, .16, .28, lamp)
        for i in range(4):
            lathe(-2.6+.5*i, 3.8, [(.02, 1.3), (.16, 1.4), (.13, 1.62), (.03, 1.7)], (fruit, yellow)[i % 2], 7)
    point('door', 1.4, 2.7, 1.3)
    point('work', .6, -.6, 1.3, 180)


@piece('Drying rack with the catch on it, and boxes of ice')
def fishrack():
    for x in (-2, 0, 2):
        for s in sides:
            bar((x, s*.9, 0), (x, 0, 2.1), .06, wood, 5)
    solid(0, 0, 1., 4.2, .5, 2.)
    for z, y in ((2.05, 0), (1.3, .35), (1.3, -.35)):
        bar((-2.3, y, z), (2.3, y, z), .04, wood, 5)
        with fine():
            for i in range(11):
                x = -2.05+.41*i
                shape([(x-.07, y, z-.05), (x+.07, y, z-.05), (x, y+.04, z-.5), (x, y-.04, z-.5), (x-.1, y, z-.62), (x+.1, y, z-.62)], [(0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3), (2, 4, 5), (3, 4, 5)], steel if i % 3 else fruit)
    for i in range(2):
        case(3.2, -.5+1.1*i, 0, .9, .8, .5, plank)
        box(3.2, -.5+1.1*i, .52, .75, .65, .06, ice)


@piece('Board on two posts at a way in: what kind of place this is', ('_service', 'SERVICE', orange), ('_checkpoint', 'CHECKPOINT', white), ('_farm', 'FARM', yellow), ('_mine', 'MINE', rust), ('_radio', 'RADIO', white), ('_research', 'RESEARCH', orange), ('_hamlet', 'REST', yellow))
def sign(text, c):
    wide = .55+.27*len(text)
    for s in sides:
        post(s*(wide/2-.2), 0, 2.5, wood, .12, z0=-.4)
    box(0, .09, 2.05, wide, .06, .62, dark)
    with fine():
        box(0, .125, 2.33, wide-.08, .02, .05, c)
        box(0, .125, 1.77, wide-.08, .02, .05, c)
    letters(text, 0, .125, 2.05, .36, 0, c)
    solid(0, .05, 1.2, wide, .3, 2.4)


signblue, signgreen, signred = P('Compact sign', '2c4a86'), P('Assembly sign', '2f6b4a'), P('League sign', '9a3527')
NODES = json.loads((sk.art.parent/'server/data/frontier/world.json').read_text(encoding='utf8'))['nodes']


@piece('Finger of a signpost: it points to the front, at the place it names', *[('_'+n['id'].lower(), n['name'].upper(), {'C': signblue, 'L': signred, 'A': signgreen}.get(n['id'][0], dark)) for n in NODES])
def to(text, c):
    long = .4+.115*len(text)
    rise = .17
    outline = [(.05, -rise), (long, -rise), (long+.2, 0), (long, rise), (.05, rise)]
    left, right = [Vector((-.025, y, z)) for y, z in outline], [Vector((.025, y, z)) for y, z in outline]
    face(left, c, (-1, 0, 0))
    face(right, c, (1, 0, 0))
    for i in range(5):
        j = (i+1) % 5
        m = (left[i]+left[j])/2
        face([left[i], left[j], right[j], right[i]], bonew, Vector((0, m.y-long/2, m.z*6)))
    letters(text, .026, .05+long/2, 0, .26, 90, bonew, .006)
    letters(text, -.026, .05+long/2, 0, .26, -90, bonew, .006)
    solid(0, .1+long/2, 0, .06, long, .34)


@piece('Post of a signpost, 3 m; its fingers hang at 2.8, 2.4 and 2.0')
def signpost():
    post(0, 0, 3.05, wood, .11, z0=-.5)
    with fine():
        box(0, 0, 3.08, .3, .3, .06, steel)


@piece('Marker post at the edge of a road: a stake with a band that shines')
def marker():
    post(0, 0, 1.05, white, .11, z0=-.4)
    box(0, 0, .86, .125, .125, .14, orange)


@piece('Head of a drain under a road: a wall, its wings and a grate')
def drain():
    block(0, 0, -1.2, .38, 2.6, .3, conc)
    box(0, .16, -.1, 1.1, .02, .7, dark)
    with fine():
        for i in range(5):
            box(-.44+.22*i, .19, -.1, .04, .03, .74, steel)
    for s in sides:
        block(s*1.45, .45, -1.2, .12, .22, 1.2, conc)
    slab(-1.3, .15, 1.3, 1.4, -.42, conc, .5)


def main():
    want = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    for name in PIECES:
        if want and not any(name == w or name.startswith(w+'_') for w in want):
            continue
        build, text = PIECES[name]
        _named.clear()
        build()
        fk.export(name, text)
    fk.done()


if __name__ == '__main__':
    main()
