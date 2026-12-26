"""The cargo ships of the home leg (docs/INTERPLANETARY.md "The two cargo ships of the home leg"): the home lift
and the line freighter, each with the second level of detail beside it. On the paints and helpers of frontier_kit.

    blender -b --python art/tools/bpy/freighters.py -- [lift_rivet ...] [--look folder]

One unit is one metre. Here +Y is the nose, +X the right hand of who looks ahead, z 0 the floor of the hold; the file
has the nose on -Z as every ship's, so the game's X is minus this one. art/tools/freighters.mjs measures the result.
"""
import contextlib
import math
import random
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bmesh
import bpy
import frontier_kit as fk
import station_kit as sk
from frontier_kit import Matrix, Vector, bar, box, face, fine, lathe, paint, prism, shape, sides

ochre = paint('Rivet ochre', 'dc941a', tex='plate', span=9)
ochre2 = paint('Rivet ochre shade', 'c08019', tex='plate', span=9)
cobalt = paint('Rivet cobalt', '2a55b4', .8, .35, tex='plate', span=8)
navy = paint('Rivet navy', '1d3570', .8, .35, tex='plate', span=8)
graphite = paint('Rivet graphite', '78746f', tex='steel')
lining = paint('Hold lining', '908c85', tex='plate')
ribs = paint('Rivet grille', '86827c', tex='ribs')
tread = paint('Hold floor', 'a3a4a4', tex='tread')
dark = paint('Rivet recess', '1f2226', .75, .2)
chrome = paint('Piston steel', 'c4c6c6', .28, .9)
yellow = paint('Handrail yellow', 'e8a50f', .45, .05)
white = paint('Rivet white', 'ece6d8', .55)
amber = paint('Rivet amber lamp', 'ffab3d', .3, light=5)
strip = paint('Rivet strip lamp', 'fff0d8', .4, light=3)
red = paint('Port lamp', 'ff3020', .3, light=6)
green = paint('Starboard lamp', '38ff70', .3, light=6)
blue = paint('Engine core', '5fc8ff', .4, light=2.5)
screen = paint('Rivet screen', '6fd8e8', .3, light=1.4)
glass = paint('Rivet glass', '8fb4c4', .06, .1, alpha=.3)
hide = paint('Crew seat', 'a5551c', .7)

FAR = False
_parts, _empties = {}, []


# ---- nodes ---------------------------------------------------------------------------------------

@contextlib.contextmanager
def part(name, at, end, turn=None):
    """What is drawn inside is a node part.<name> with its origin at `at`, drawn where it rests; part.<name>.end is
    where that node goes: at `end`, turned by turn = (axis, degrees)."""
    old, sk.bm = sk.bm, bmesh.new()
    _parts['part.'+name] = (sk.bm, Vector(at))
    empty(f'part.{name}.end', end, turn)
    try:
        yield
    finally:
        sk.bm = old


def empty(name, at, turn=None):
    _empties.append((name, Vector(at), Matrix.Rotation(math.radians(turn[1]), 4, turn[0]) if turn else Matrix()))


def engine(n, x, y, z, down=True):
    """At an exhaust. It blows along the node's own +Z in the file, as the shuttles' do."""
    empty(f'engine.{n}', (x, y, z), ('X', 90) if down else None)


# ---- plated hulls -----------------------------------------------------------------------------------

def plated(a, b, c, d, nu, nv, color, out, lift=.09, gap=.045, base=graphite, seed=0, bolts=True):
    """The facet a b c d (a-b below, d-c above) in nu by nv plates over a base. color(i, j) or a finish; None: no plate."""
    a, b, c, d = (Vector(p) for p in (a, b, c, d))
    rnd = random.Random(seed)
    at = lambda u, v: (a*(1-u)+b*u)*(1-v)+(d*(1-u)+c*u)*v
    long, high = ((b-a).length+(c-d).length)/2, ((d-a).length+(c-b).length)/2
    face([a, b, c, d], base, out)
    gu, gv = gap/long, gap/high
    for j in range(nv):
        shift = [0]+[(i+rnd.uniform(-.22, .22))/nu for i in range(1, nu)]+[1]
        for i in range(nu):
            k = color(i, j) if callable(color) else color
            if not k:
                continue
            u0, u1, v0, v1 = shift[i]+gu, shift[i+1]-gu, j/nv+gv, (j+1)/nv-gv
            n = (at(u1, v0)-at(u0, v0)).cross(at(u0, v1)-at(u0, v0)).normalized()
            if n.dot(Vector(out)) < 0:
                n = -n
            if FAR:
                face([at(u0, v0)+n*lift, at(u1, v0)+n*lift, at(u1, v1)+n*lift, at(u0, v1)+n*lift], k, n)
                continue
            su, sv = min(.55/long, (u1-u0)*.3), min(.4/high, (v1-v0)*.3)     # a stepped corner on some
            q = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
            r = rnd.random()
            if r < .22:
                q = [(u0, v0), (u1, v0), (u1, v1-sv), (u1-su, v1-sv), (u1-su, v1), (u0, v1)]
            elif r < .44:
                q = [(u0, v0), (u1-su, v0), (u1-su, v0+sv), (u1, v0+sv), (u1, v1), (u0, v1)]
            m = (sum(p[0] for p in q)/len(q), sum(p[1] for p in q)/len(q))
            eu, ev = .05/long, .05/high
            top = [at(p[0]-math.copysign(eu, p[0]-m[0]), p[1]-math.copysign(ev, p[1]-m[1]))+n*lift for p in q]
            low = [at(*p) for p in q]
            face(top, k, n)
            for e in range(len(q)):
                f = (e+1) % len(q)
                side = (low[f]-low[e]).cross(n)
                mid = (low[e]+low[f])/2-at(*m)
                face([low[e], low[f], top[f], top[e]], k, side if side.dot(mid) > 0 else -side)
            if bolts and rnd.random() < .6:
                with fine():
                    for u, v in ((u0+5*eu, v0+5*ev), (u1-5*eu-(su if .22 <= r < .44 else 0), v0+5*ev)):
                        p = at(u, v)+n*lift
                        bar(p, p+n*.035, .075, graphite, 6)


def strake(p, q, w, out, color, lift=.105):
    """A painted stripe from p to q on a plate that looks along `out`."""
    p, q, n = Vector(p), Vector(q), Vector(out).normalized()
    s = (q-p).cross(n).normalized()*w/2
    face([p-s+n*lift, q-s+n*lift, q+s+n*lift, p+s+n*lift], color, n)


def lamp(x, y, z, size, color, turn=0):
    """A square lamp in its housing, on a wall that looks towards turn."""
    t = math.radians(turn)
    n = Vector((math.sin(t), math.cos(t), 0))
    box(x, y, z, size*1.5, .1, size*1.1, graphite, turn)
    p = Vector((x, y, z))+n*.05
    box(p.x, p.y, p.z, size*1.2, .06, size*.75, color, turn)


def emblem(x, y, z, size, turn):
    """The Compact's mark, a lintel over an arch, white on its cobalt plate."""
    t = math.radians(turn)
    n, s = Vector((math.sin(t), math.cos(t), 0)), Vector((-math.cos(t), math.sin(t), 0))
    at = lambda a, b, k: Vector((x, y, z))+s*a*size+Vector((0, 0, b*size))+n*k
    ring = lambda r, k: (r*math.cos(math.radians(k)), r*math.sin(math.radians(k))-.6)
    face([at(a, b, .02) for a, b in ((-1.3, -.95), (1.3, -.95), (1.3, .95), (-1.3, .95))], cobalt, n)
    face([at(a, b, .035) for a, b in ((-.95, .3), (.95, .3), (.95, .62), (-.95, .62))], white, n)
    for i in range(8):
        a, b = 180*i/8, 180*(i+1)/8
        face([at(*p, .035) for p in (ring(.42, a), ring(.74, a), ring(.74, b), ring(.42, b))], white, n)


# ---- the home lift ------------------------------------------------------------------------------------

# Half of the hull across, from the keel's middle over the chine to the roof's: at each station along the keel.
LIFT = [
    (-21.7, [(0, -1.15), (8.9, -1.15), (12.0, 2.6), (11.7, 5.2), (10.2, 10.8), (8.5, 12.55), (0, 12.9)]),
    (-19.0, [(0, -1.15), (9.1, -1.15), (12.3, 2.6), (12.0, 5.2), (10.4, 10.8), (8.5, 12.65), (0, 13.0)]),
    (-9.0, [(0, -1.15), (9.1, -1.15), (12.4, 2.6), (12.1, 5.2), (10.4, 10.8), (8.5, 12.65), (0, 13.0)]),
    (2.0, [(0, -1.15), (9.1, -1.15), (12.4, 2.6), (12.1, 5.2), (10.4, 10.8), (8.3, 12.65), (0, 13.0)]),
    (12.6, [(0, -1.1), (8.7, -1.1), (11.3, 2.6), (11.0, 5.2), (9.5, 10.6), (7.2, 12.3), (0, 12.7)]),
    (17.6, [(0, -.5), (6.9, -.5), (8.9, 2.6), (8.6, 4.7), (6.9, 7.6), (4.9, 8.7), (0, 9.0)]),
    (21.2, [(0, .9), (4.9, .9), (6.2, 2.6), (6.0, 3.8), (4.8, 5.1), (3.4, 5.6), (0, 5.7)]),
]
POD = dict(x=15.15, y0=-20.6, y1=4.2, z=8.5, w=2.5, h=3.9, cut=1.25)
LEAVES, LEAF = 5, 2.0            # the stern door: leaves that stack behind the lintel
GEAR = [(sx, y) for y in (9.0, -12.2) for sx in sides]


def lift():
    """Ship.lift: a flat ochre hull over a cobalt band, a hold right through to the stern, a cockpit on the roof, two
    engine pods held out at the sides, four legs that slide up into their housings."""
    lift_hull()
    lift_stern()
    lift_hold()
    lift_cockpit()
    for s in sides:
        lift_pod(s)
    for n, (s, y) in enumerate(GEAR):
        lift_leg(n+1, s, y)
    lift_door()


def lift_hull():
    row = {0: (1, 2, .6), 1: (1, 1, 1.4), 2: (1, 1, 1.4), 3: (1, 2, 1.), 4: (1, 1, 1.2), 5: (1, 3, 1.)}
    for k, ((y0, p), (y1, q)) in enumerate(zip(LIFT, LIFT[1:])):
        for i in range(6):
            for s in sides:
                rnd = random.Random(k*31+i*7+s)
                blot = {rnd.randrange(12), rnd.randrange(12)} if i in (3, 4, 5) and k in (0, 2, 3, 4) else set()

                def color(a, b):
                    if i == 0:
                        return graphite
                    if i in (1, 2):
                        return navy if i == 1 else cobalt
                    return cobalt if a*3+b in blot else ochre2 if rnd.random() < .16 else ochre
                a, b, c, d = ((s*p[i][0], y0, p[i][1]), (s*q[i][0], y1, q[i][1]), (s*q[i+1][0], y1, q[i+1][1]), (s*p[i+1][0], y0, p[i+1][1]))
                out = (s*(1 if i in (1, 2, 3) else .7 if i == 4 else 0), 0, {0: -1, 1: -.6, 2: 0, 3: .3, 4: .7, 5: 1}[i])
                if i == 3 and k == 5:
                    out = (s, .5, .5)
                plated(a, b, c, d, max(1, round((y1-y0)/3.2)), row[i][1], color, out, seed=k*100+i*10+s)
    # The nose: a thick graphite frame round a grille, a lamp bar over it, chin lamps.
    y, p = LIFT[-1]
    outline = [(x, z) for x, z in p[1:6]]+[(-x, z) for x, z in reversed(p[1:6])]
    n, mz = len(outline), 3.2
    ring = lambda k, yy: [Vector((x*k, yy, mz+(z-mz)*k)) for x, z in outline]
    rings = [ring(1.02, y-.1), ring(1., y+.55), ring(.9, y+.7), ring(.74, y+.7), ring(.72, y+.15)]
    for r in range(4):
        for i in range(n):
            j = (i+1) % n
            m = (rings[r][i]+rings[r][j]+rings[r+1][i]+rings[r+1][j])/4-Vector((0, 0, mz))
            face([rings[r][i], rings[r][j], rings[r+1][j], rings[r+1][i]], graphite,
                 (0, 1, 0) if r == 2 else Vector((m.x, 0, m.z))*(-1 if r == 3 else 1))
    face(rings[4], dark, (0, 1, 0))
    for i in range(6):
        z = 1.75+i*.5
        box(0, y+.42, z, 8.4-.35*abs(i-2)*1.6, .4, .16, ribs, tilt=22)
    for s in sides:
        box(s*2.4, y+.71, 5.05, 2.9, .06, .2, strip)
        box(s*4.4, y+.71, 1.55, .9, .08, .42, amber, roll=-s*18)
    # Twin white stripes over the roof and down the flank, the maker's sign from far off.
    for x in (-5.5, -3.9):
        for (y0, p), (y1, q) in zip(LIFT, LIFT[1:4]):
            f = lambda r: r[6][1]+(r[5][1]-r[6][1])*abs(x)/r[5][0]
            strake((x, y0, f(p)), (x, y1, f(q)), .95, (0, 0, 1), white, .115)
    for s in sides:                                          # and slanting down the shoulder, ahead of the pods
        for u in (.42, .59):
            for i, v0, v1 in ((2, .0, 1.), (3, 0., 1.), (4, 0., 1.)):
                lean = lambda v: u+(i-2+v)*.045
                q = [skin(3, i, s, a, v) for a, v in ((lean(v0), v0), (lean(v0)+.09, v0), (lean(v1)+.09, v1), (lean(v1), v1))]
                n = (q[1]-q[0]).cross(q[3]-q[0]).normalized()
                n = -n if n.x*s < 0 else n
                face([c+n*.115 for c in q], white, n)


def skin(k, i, s, u, v):
    """The point u along and v up the facet i of the hull between the stations k and k+1."""
    (y0, p), (y1, q) = LIFT[k], LIFT[k+1]
    at = lambda r, y, m: Vector((s*r[m][0], y, r[m][1]))
    return (at(p, y0, i)*(1-u)+at(q, y1, i)*u)*(1-v)+(at(p, y0, i+1)*(1-u)+at(q, y1, i+1)*u)*v


def lift_stern():
    y, p = LIFT[0]
    H = [(0, 0), (8, 0), (8, 2.6), (8, 5.2), (8, 10), (0, 10)]
    for s in sides:
        P = [(s*x, y, z) for x, z in p]
        h = [(s*x, y, z) for x, z in H]
        for poly in ([P[0], P[1], h[1], h[0]], [P[1], P[2], h[2], h[1]], [P[2], P[3], h[3], h[2]],
                     [P[3], P[4], h[4], h[3]], [P[4], P[5], P[6], h[5], h[4]]):
            face(poly, graphite, (0, -1, 0))
        for lo, hi in ((0, 10),):
            face([(s*8, y, lo), (s*8, y+.15, lo), (s*8, y+.15, hi), (s*8, y, hi)], graphite, (-s, 0, 0))
        # Plates on the frame, lamps in it: white below, amber above.
        for z0, z1, w0, w1 in ((.4, 4.6, 1.5, 2.6), (5.0, 9.6, 2.5, 1.6)):
            x = s*8.35
            shape([(x+s*a, yy, z) for yy in (y-.2, y-.02) for a, z in ((0, z0), (w0, z0), (w1, z1), (0, z1))],
                  [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], ochre)
        for z in (1.4, 3.6, 5.8, 8.0):
            box(s*8.17, y-.06, z, .2, .1, 1.3, strip if z < 7 else amber)
        box(s*6.4, y-.12, 10.38, 2.2, .16, .36, amber)
        for i in range(5):                                   # hazard bars on the sill
            box(s*(1.2+i*1.5), y-.03, -.55, .7, .06, .45, yellow)
    box(0, y-.1, 11.55, 15.6, .2, 1.25, ochre)
    for x in (-5.5, -3.9):
        face([(x-.47, y-.215, 10.95), (x+.47, y-.215, 10.95), (x+.47, y-.215, 12.15), (x-.47, y-.215, 12.15)], white, (0, -1, 0))
    if not FAR:
        fk.letters('BREAKWATER LIFT', 2.3, y-.2, 11.55, 1.0, 180, dark, .02)
    box(0, y-.1, 10.38, 9.6, .14, .3, dark)
    face([(-8, y, 10), (8, y, 10), (8, y+.15, 10), (-8, y+.15, 10)], graphite, (0, 0, -1))


def lift_hold():
    y0, y1 = -21.7, 12.
    # The floor: plates each side of a roller track that lies in it. Nothing stands above z 0.02.
    for s in sides:
        for a, b in zip([y0, *range(-18, 12, 6)], [*range(-18, 12, 6), 12.3]):
            face([(s*2.6, a, 0), (s*8.7, a, 0), (s*8.7, b, 0), (s*2.6, b, 0)], tread, (0, 0, 1))
        face([(s*2.6, -21, 0), (s*2.6, 11, 0), (s*2.6, 11, -.24), (s*2.6, -21, -.24)], graphite, (-s, 0, 0))
        box(s*2.3, -5, -.11, .3, 32, .22, yellow)
    face([(-2.6, -21, -.24), (2.6, -21, -.24), (2.6, 11, -.24), (-2.6, 11, -.24)], dark, (0, 0, 1))
    for a, b in ((y0, -21), (11, 12.3)):
        face([(-2.6, a, 0), (2.6, a, 0), (2.6, b, 0), (-2.6, b, 0)], tread, (0, 0, 1))
        e = b if b < 0 else a
        face([(-2.6, e, 0), (2.6, e, 0), (2.6, e, -.24), (-2.6, e, -.24)], graphite, (0, 1 if b < 0 else -1, 0))
    with fine():
        for i in range(62):
            for x in (-1.12, 1.12):
                y = -20.75+i*.51
                pts = [(x+a, y+.12*math.cos(math.radians(k)), -.12+.12*math.sin(math.radians(k))) for a in (-.98, .98) for k in (0, 45, 90, 135, 180)]
                for k in range(4):
                    f = face([pts[k], pts[k+1], pts[k+6], pts[k+5]], chrome, (0, math.cos(math.radians(k*45+22)), math.sin(math.radians(k*45+22))))
                    f.smooth = True
        box(0, -5, -.1, .24, 32, .2, graphite)
    # Painted: the heavy piece's outline, the three positions, their names (read from the stern).
    line = lambda a, b, c, d, k=yellow, z=.006: face([(a, c, z), (b, c, z), (b, d, z), (a, d, z)], k, (0, 0, 1))
    for s in sides:
        line(*sorted((s*6.0, s*6.15)), -17, 7)
        line(*sorted((s*7.7, s*7.85)), y0, 12, white)
        for c in (5, -5, -15):
            for e in (-4, 4):
                line(*sorted((s*3.0, s*6.0)), c+e-.07, c+e+.07, white)
    for y in (-17, 7):
        line(-6.15, -2.6, y-.08, y+.08)
        line(2.6, 6.15, y-.08, y+.08)
    if not FAR:
        for name, y in (('A1', 5), ('A2', -5), ('A3', -15)):
            flat(name, 4.6, y, 1.9, white)
        with fine():                                         # tie-down pots, flush
            for s in sides:
                for y in range(-19, 12, 3):
                    for x in (3.2, 6.75):
                        prism([(s*x+.24*math.cos(math.tau*k/8), y+.24*math.sin(math.tau*k/8)) for k in range(8)], 0, .008, dark)
                        box(s*x, y, .008, .3, .08, .02, yellow)
    # Walls: a skin with ribs before it, all of them outside the clear 16 by 10 m.
    slot = y0+1.5
    for s in sides:
        face([(s*8.3, y0+.15, 0), (s*8.3, slot, 0), (s*8.3, slot, 12.3), (s*8.3, y0+.15, 12.3)], dark, (-s, 0, 0))
        face([(s*8.3, slot, 0), (s*8.65, slot, 0), (s*8.65, slot, 10.5), (s*8.3, slot, 10.5)], graphite, (0, 1, 0))
        for a, b in zip([slot, *range(-15, 12, 5)], [*range(-15, 12, 5), 12.3]):
            face([(s*8.65, a, 0), (s*8.65, b, 0), (s*8.65, b, 10.5), (s*8.65, a, 10.5)], lining, (-s, 0, 0))
    face([(-8.3, y0+.15, 12.3), (8.3, y0+.15, 12.3), (8.3, slot, 12.3), (-8.3, slot, 12.3)], dark, (0, 0, -1))
    face([(-8.3, y0+.15, 10), (8.3, y0+.15, 10), (8.3, y0+.15, 12.3), (-8.3, y0+.15, 12.3)], dark, (0, 1, 0))
    face([(-8.3, slot, 10.5), (8.3, slot, 10.5), (8.3, slot, 12.3), (-8.3, slot, 12.3)], dark, (0, -1, 0))
    face([(-8.65, slot, 10.5), (8.65, slot, 10.5), (8.65, 12.3, 10.5), (-8.65, 12.3, 10.5)], graphite, (0, 0, -1))
    n = 11
    step = (12.0-(slot+.3))/(n-1)
    for i in range(n):
        y = slot+.3+i*step
        for s in sides:
            box(s*8.36, y, 5.25, .6, .55, 10.5, graphite)
            with fine():
                box(s*8.05, y, 1.6, .02, .3, 1.8, ochre)
                box(s*8.055, y, 6.6, .02, .12, 2.6, strip)
                box(s*8.05, y, 9.3, .02, .3, .3, amber)
        box(0, y, 10.29, 17.3, .5, .46, graphite)
        if i == n-1:
            break
        m, w = y+step/2, step-.6
        with fine():
            for s in sides:
                box(s*8.5, m, .55, .3, w, 1.1, ribs)
                box(s*8.42, m, 1.13, .5, w, .08, graphite)
                bar((s*8.12, m-w/2, 1.35), (s*8.12, m+w/2, 1.35), .045, yellow)
                if i % 3 == 0:                               # a net
                    for k in range(6):
                        box(s*8.3, m-w/2+w*(k+.5)/6, 4.0, .05, .07, 4.0, yellow)
                    for k in range(7):
                        box(s*8.27, m, 2.05+k*.65, .05, w, .07, yellow)
                elif i % 3 == 1:                             # lockers
                    for k in sides:
                        box(s*8.46, m+k*w*.24, 3.1, .36, w*.43, 2.9, ochre2 if k > 0 else cobalt, bevel=.05)
                        box(s*8.26, m+k*w*.24, 3.1, .05, .5, .1, dark)
                else:                                        # pipes and a cabinet
                    for k, r in ((0, .13), (.4, .09), (.7, .09)):
                        bar((s*8.42, m-w*.3+k, 1.2), (s*8.42, m-w*.3+k, 10.4), r, chrome if k else ochre2, 8)
                    box(s*8.45, m+w*.22, 2.6, .36, .9, 1.5, lining, bevel=.04)
                    box(s*8.26, m+w*.22, 2.9, .03, .5, .4, screen)
            for x in (-5.4, 0, 5.4):
                box(x, m, 10.42, 2.6 if x else 1.6, .5, .1, strip)
            for x in (-7.4, -7.0, 7.2):
                bar((x, m-step/2, 10.28), (x, m+step/2, 10.28), .1, chrome if x < 0 else ochre2, 6)
        if FAR:
            box(0, m, 10.42, 9, .5, .1, strip)
    # Ahead: the bulkhead with the crew's door, a ladder's hatch, screens.
    b = 12.3
    face([(-8.65, b, 0), (8.65, b, 0), (8.65, b, 10.5), (-8.65, b, 10.5)], lining, (0, -1, 0))
    for x in (-5.6, 5.6):
        box(x, b-.1, 5, .5, .2, 10, graphite)
    box(0, b-.1, 3.1, 11.0, .2, .3, graphite)
    box(0, b-.08, 1.45, 2.4, .14, 2.9, graphite)
    box(0, b-.16, 1.35, 1.5, .1, 2.3, ochre)
    with fine():
        box(0, b-.2, 1.9, .5, .06, .5, glass)
        for x in (-3.2, 3.2):
            box(x, b-.12, 1.5, 2.2, .2, 1.5, dark, bevel=.05)
            for k in (-.5, .5):
                box(x+k, b-.23, 1.65, .8, .03, .7, screen)
        for x in (-7.0, 7.0):
            box(x, b-.08, 5.2, 1.6, .12, 5, ribs)
        for x in (-4.6, 4.6):
            lamp(x, b-.2, 8.3, .8, strip, 180)
        for x in (-1.6, 1.6):
            lamp(x, b-.12, 2.6, .3, amber, 180)
    if not FAR:
        fk.letters('RIVET WORKS', 0, b-.02, 6.6, 1.5, 180, white, .02)
        fk.letters('MAX 12 x 24 x 8 m', 0, b-.02, 4.6, .8, 180, yellow, .02)


def flat(text, x, y, size, color, away=True):
    """Lettering on the floor, read by who looks to the nose, or (away False) to the stern."""
    before = set(sk.bm.verts)
    fk.letters(text, 0, 0, 0, size, 180, color, 0)
    for v in sk.bm.verts:
        if v not in before:
            v.co = Vector((x+v.co.x, y+v.co.z, .006)) if away else Vector((x-v.co.x, y-v.co.z, .006))
    for f in sk.bm.faces:
        if any(v not in before for v in f.verts):
            f.normal_update()
            if f.normal.z < 0:
                f.normal_flip()


def lift_cockpit():
    """On the roof over the bulkhead: two seats, glass all round."""
    F = 13.0
    low = [(3.3, 5.6), (3.5, 10.2), (1.9, 15.6)]             # where its foot meets the roof, half of it
    sill = [(2.7, 6.3), (2.9, 10.4), (1.5, 14.2)]
    head = [(2.2, 7.0), (2.3, 10.4), (1.2, 12.6)]
    ring = lambda half, z: [(x, y, z) for x, y in half]+[(-x, y, z) for x, y in reversed(half)]
    zs = (12.2, 13.85, 15.35)
    A, B, C = ring(low, zs[0]), ring(sill, zs[1]), ring(head, zs[2])
    A[2], A[3] = (1.9, 15.6, 10.2), (-1.9, 15.6, 10.2)
    n = len(A)
    outs = [(1, 0, .4), (1, .4, .4), (0, 1, .5), (-1, .4, .4), (-1, 0, .4), (0, -1, .3)]
    for i in range(n):
        j = (i+1) % n
        plated(A[i], A[j], B[j], B[i], 2 if i in (1, 3) else 1, 1, (lambda a, b, i=i: cobalt if i == 5 else ochre), outs[i], seed=700+i)
        inset = lambda p: Vector((p[0]*.95, 10+(p[1]-10)*.95, p[2]))
        face([inset(A[i])+Vector((0, 0, 1.0)), inset(A[j])+Vector((0, 0, 1.0)), inset(B[j]), inset(B[i])], dark, [-v for v in outs[i]])
        if i == 5:                                           # aft: no glass
            face([B[i], B[j], C[j], C[i]], ochre, outs[i])
            face([inset(B[i]), inset(B[j]), inset(C[j]), inset(C[i])], lining, (0, 1, 0))
        else:
            face([B[i], B[j], C[j], C[i]], glass, outs[i])
        bar(B[i], C[i], .13, graphite, 6)
        bar(B[i], B[j], .12, graphite, 6)
        bar(C[i], C[j], .12, graphite, 6)
        if i in (0, 4, 1, 3):                                # a post in the middle of the long panes
            bar((Vector(B[i])+Vector(B[j]))/2, (Vector(C[i])+Vector(C[j]))/2, .08, graphite, 6)
    top = [(x*.86, 10+(y-10)*.86) for x, y, _ in C]
    shape([Vector(c) for c in C]+[Vector((x, y, 15.62)) for x, y in top],
          [tuple(range(n)), tuple(range(n, 2*n))]+[(i, (i+1) % n, (i+1) % n+n, i+n) for i in range(n)], ochre)
    prism([(x*.94, 10+(y-10)*.94) for x, y, _ in B], F, F+.06, tread)
    for s in sides:                                          # seats, the console before them
        x = s*.85
        box(x, 10.55, F+.32, .62, .62, .18, hide, bevel=.05)
        box(x, 10.2, F+.85, .6, .16, 1.0, hide, tilt=8, bevel=.05)
        box(x, 10.5, F+.15, .3, .3, .25, graphite)
        box(x, 11.95, F+.55, 1.3, .5, .9, graphite, tilt=-18, bevel=.06)
        with fine():
            box(x, 11.78, F+.92, 1.0, .05, .42, screen, tilt=35)
    with fine():
        box(0, 6.75, F+.8, 3.4, .5, 1.4, graphite)
        for k in range(3):
            box(-1+k, 7.02, F+1.0, .7, .04, .5, screen)
    # On its roof: lamps, a low mast each side, the beacon. The envelope ends at 16.
    box(0, 9.6, 15.7, 1.5, 1.7, .16, graphite, bevel=.05)
    lathe(0, 9.6, [(.2, 15.75), (.2, 15.9), (.12, 15.97)], amber, 8)
    for s in sides:
        box(s*1.2, 11.7, 15.62, .6, .3, .22, strip)
        with fine():
            bar((s*2.0, 7.4, 15.3), (s*2.0, 7.4, 15.95), .03, dark, 5)
    # Aft of it on the roof: two coolers and a rail, the maker's roof rack.
    for y in (-14.5, -8.5):
        for x in (3.4,):
            box(x, y, 13.2, 4.0, 4.2, .9, graphite, bevel=.12)
            box(x, y, 13.68, 3.4, 3.6, .1, ribs)
    if not FAR:
        fk.rail([(7.6, -18), (7.6, 0)], 12.75, yellow, .9, 3, hard=False)
        with fine():
            for y in (-3.6, -1.2):
                box(3.2, y, 13.35, 3.2, 1.9, 1.1, cobalt, bevel=.08)
                for k in (-.9, .9):
                    box(3.2+k, y, 13.36, .22, 1.96, 1.14, yellow)


def lift_pod(s):
    x, y0, y1, zc, w, h, c = (POD[k] for k in ('x', 'y0', 'y1', 'z', 'w', 'h', 'cut'))
    oct8 = lambda k=1.: [(p*k, q*k) for p, q in ((w, -h+c), (w, h-c), (w-c, h), (c-w, h), (-w, h-c), (-w, c-h), (c-w, -h), (w-c, -h))]
    at = lambda p, y: (s*(x+p[0]), y, zc+p[1])
    stations = [(y0+.5, .97), (y0+3.2, 1.), (y0+8.6, 1.), (y1-8.6, 1.), (y1-3.2, 1.), (y1-.5, .97)]
    for k, ((a, ka), (b, kb)) in enumerate(zip(stations, stations[1:])):
        A, B = oct8(ka*.963), oct8(kb*.963)
        for i in range(8):
            j = (i+1) % 8
            m = ((A[i][0]+A[j][0])/2, (A[i][1]+A[j][1])/2)
            wide = i in (0, 4)
            tone = lambda u, v: cobalt if k in (1, 3) and i != 6 else graphite if i == 6 else ochre
            plated(at(A[i], a), at(B[i], b), at(B[j], b), at(A[j], a), 2 if k == 2 else 1, 2 if wide else 1, tone,
                   (s*m[0]/w, 0, m[1]/h), .08, seed=900+k*8+i, bolts=wide)
    for y, d in ((y0, -1), (y1, 1)):                         # the grille at each end in its thick frame
        o, q = oct8(.99), oct8(.8)
        e, f = y-d*.62, y
        ring = [at(p, yy) for yy, r in ((e, o), (f, oct8(.95)), (f, q), (f-d*.5, q)) for p in r]
        for r in range(3):
            for i in range(8):
                j = (i+1) % 8
                face([ring[r*8+i], ring[r*8+j], ring[r*8+8+j], ring[r*8+8+i]], graphite if r else ochre,
                     Vector(((ring[r*8+i][0]+ring[r*8+j][0])/2-s*x, 0, (ring[r*8+i][2]+ring[r*8+j][2])/2-zc))*(1 if r == 0 else -1 if r == 2 else 0)+Vector((0, d*(1 if r == 1 else .01), 0)))
        face([at(p, f-d*.45) for p in q], dark, (0, d, 0))
        for i in range(9 if not FAR else 5):
            n = 9 if not FAR else 5
            z = -h*.74+h*1.48*(i+.5)/n
            half = w*.8-max(0, abs(z)-(h-c)*.8)
            box(s*x, f-d*.22, zc+z, 2*half, .34, .2 if not FAR else .5, ribs, tilt=d*24)
        for k in sides:
            box(s*(x+k*(w-.42)), f+d*-.04, zc, .16, .1, 1.6, amber)
    # Three lift engines look down out of its belly.
    for i, y in enumerate((-17.5, -7.0, .9)):
        n = (0 if s > 0 else 3)+i
        z = zc-h
        lathe(s*x, y, [(1.62, z-.75), (1.72, z-.55), (1.72, z-.1), (1.5, z+.25)], graphite, 16)
        lathe(s*x, y, [(1.38, z-.77), (1.38, z-.755)], dark, 16)
        lathe(s*x, y, [(.95, z-.80), (.95, z-.775)], blue, 16)
        with fine():
            for k in range(6):
                a = math.tau*k/6
                box(s*x+1.15*math.cos(a), y+1.15*math.sin(a), z-.79, .5, .12, .06, chrome, turn=-math.degrees(a))
        engine(n, s*x, y, z-.85)
    # What holds it: a deep wing of the hull's own plates, pipes along it.
    a, b = -17.0, 1.2
    P = lambda px, y, z: (s*px, y, z)
    top = [P(9.9, a, 11.2), P(9.9, b, 11.2), P(13.0, b-.8, 10.3), P(13.0, a+.8, 10.3)]
    low = [P(10.9, a, 7.2), P(10.9, b, 7.2), P(13.0, b-.8, 7.0), P(13.0, a+.8, 7.0)]
    plated(top[0], top[1], top[2], top[3], 4, 1, lambda u, v: cobalt if u in (1, 2) else ochre, (0, 0, 1), seed=1200)
    face(low, graphite, (0, 0, -1))
    for i, j, d in ((1, 2, (0, 1, 0)), (3, 0, (0, -1, 0))):
        plated(low[i], low[j], top[j], top[i], 1, 1, ochre, d, seed=1210+i)
    with fine():
        for z, r in ((6.55, .16), (6.2, .1)):
            bar(P(12.6, a+1, z+.35), P(12.6, b-1, z+.35), r, chrome, 8)
    emblem(s*(x+w*.963+.085), -8.2, zc+.1, 1.35, 90*s)
    box(s*(x+w*.5), y1-1.6, zc+h*.963+.12, .5, .5, .16, green if s > 0 else red)
    empty('lamp.starboard' if s > 0 else 'lamp.port', (s*(x+w*.5), y1-1.6, zc+h*.963+.25))


def lift_leg(n, s, y):
    """Two pistons down to a foot; all of it slides up along them until the foot is under its housing."""
    r = math.radians(32)
    up = Vector((-s*math.sin(r), 0, math.cos(r)))
    foot = Vector((s*14.55, y, -1.42))
    P = lambda k, dy=0.: foot+up*k+Vector((0, dy, 0))
    m = P(5.0)
    box(*m, 2.1, 3.7, 3.3, ochre, roll=-32*s, bevel=.22)     # the housing, on the chine
    m = P(4.7)
    box(*m, 2.3, 2.2, 3.0, graphite, roll=-32*s, bevel=.12)
    q = P(5.0)+Vector((s*math.cos(r), 0, math.sin(r)))*1.1
    with fine():
        for k in sides:
            box(q.x, q.y+k*1.35, q.z, .1, .3, 2.2, yellow, roll=-32*s)
    travel = 2.05
    with part(f'gear.{n}', foot, foot+up*travel):
        for k in sides:
            bar(P(.1, k*.82), P(4.2, k*.82), .27, chrome, 10)
            bar(P(-.1, k*.82), P(1.1, k*.82), .4, ochre, 10)
        bar(P(.55, -1.0), P(.55, 1.0), .2, graphite, 8)
        with fine():
            bar(P(.3), P(3.6), .12, dark, 8)
            for k in sides:
                bar(P(1.15, k*.82), P(1.3, k*.82), .46, graphite, 10)
        box(foot.x, y, -1.5, 1.9, 2.4, .36, graphite, bevel=.08)
        fk.tier(foot.x, y, -2.0, -1.66, 2.9, 3.4, 2.4, 2.9, graphite, hard=False)
        for a in sides:
            box(foot.x+a*1.22, y, -1.8, .3, 1.6, .16, yellow, roll=-a*36)


def lift_door():
    """Five leaves, one behind the other, the lowest outermost: up they all stand behind the lintel."""
    for i in range(LEAVES):
        y, z, over = -21.42+i*.25, i*LEAF, (.06 if i < LEAVES-1 else 0)
        with part(f'door.{i+1}', (0, y, z), (0, y, 10.12)):
            box(0, y, z+LEAF/2+over/2, 16.4, .12, LEAF+over, cobalt)
            box(0, y-.07, z+.14, 16.0, .1, .26, yellow if i == 0 else graphite)
            box(0, y-.07, z+LEAF-.1, 16.0, .08, .16, graphite)
            with fine():
                for k in range(6):
                    x = -6.65+k*2.66
                    box(x, y-.075, z+1.06, 2.3, .07, 1.3, navy if (k+i) % 5 == 0 else cobalt, bevel=.03)
                    box(x, y+.075, z+1.0, 2.3, .06, 1.5, graphite)
                if i == 0:
                    for k in range(12):
                        box(-7.2+k*1.31, y-.125, z+.14, .5, .02, .26, dark)
            for x in (-5.5, -3.9):
                box(x, y-.115, z+1.08, .95, .02, 1.6, white)


SHIPS = {
    'lift_rivet': (lift, 'ship.lift.rivet',
                   'The home lift by Rivet Works, flown for the Breakwater Compact (docs/INTERPLANETARY.md). -Z forward, origin on the '
                   'floor of the hold. Nodes: part.door.1 to 5 (the stern, the lowest leaf first) and part.gear.1 to 4, each with '
                   'part.<name>.end where it goes; engine.0 to engine.5 at the lift engines, which blow along their own +Z; lamp.*'),
}
LAMPS = {'lift_rivet': dict(beacon=(0, 9.6, 15.95), nose=(0, 21.95, 5.0), belly=(0, -5, -1.3), stern=(0, -21.95, 10.4),
                            **{f'hold.{i+1}': (0, y, 9.6) for i, y in enumerate((7, -2, -11, -19))})}


# ---- files -------------------------------------------------------------------------------------------------

def build(key):
    """One level of detail as objects."""
    draw, _, _ = SHIPS[key]
    draw()
    for name, at in LAMPS[key].items():
        empty('lamp.'+name, at)
    objs, tris = [], 0
    for name, (bm, at) in [('body', (sk.bm, Vector()))]+list(_parts.items()):
        tag = bm.faces.layers.int.get('fine')
        if FAR and tag:
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[tag] == 1], context='FACES')
        bm.normal_update()
        fk._uv(bm)
        bmesh.ops.triangulate(bm, faces=list(bm.faces))
        bmesh.ops.translate(bm, verts=list(bm.verts), vec=-at)
        tris += len(bm.faces)
        o = fk._object(name, bm)
        o.location = at
        objs.append(o)
    for name, at, turn in _empties:
        o = bpy.data.objects.new(name, None)
        o.empty_display_size = .5
        o.matrix_world = Matrix.Translation(at) @ turn
        bpy.context.collection.objects.link(o)
        objs.append(o)
    bpy.context.view_layer.update()
    sk.bm.clear()
    for bm, _ in _parts.values():
        bm.free()
    _parts.clear()
    _empties.clear()
    fk._solids.clear()
    return objs, tris


def drop(objs):
    for o in objs:
        bpy.data.objects.remove(o)


def export(key, look=None):
    global FAR
    _, name, text = SHIPS[key]
    for FAR, end, more in ((True, '.lod1', ', from afar'), (False, '', '')):
        objs, tris = build(key)
        path = sk.art/f'ships/{key}{end}.glb'
        tex = fk._write(path, objs)
        fk._rows.append(dict(id=name+end, file=f'ships/{key}{end}.glb', tris=fk._count(path), license='CC0', source='tools/bpy/freighters.py',
                             description=text+more+'.', author='Space Adventure', pbr=True, textures=sorted(tex)))
        print(f'SHIP {name}{end}: {tris} triangles, {len(objs)} nodes')
        if look and (not end or '--far' in sys.argv):
            pictures(key, look, objs, end)
        drop(objs)
    fk._rows.reverse()


def pictures(key, folder, objs, end):
    """Quick looks by Eevee: for the maker's eye, not for the game's light."""
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE_NEXT'
    scene.eevee.taa_render_samples = 16
    scene.view_settings.view_transform = 'Standard'
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    if not scene.world:
        scene.world = bpy.data.worlds.new('w')
        scene.world.use_nodes = True
        scene.world.node_tree.nodes['Background'].inputs[0].default_value = (.45, .6, .8, 1)
        scene.world.node_tree.nodes['Background'].inputs[1].default_value = .7
        sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
        sun.data.energy, sun.rotation_euler = 3.2, (math.radians(48), 0, math.radians(35))
        scene.collection.objects.link(sun)
        cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
        cam.data.clip_end = 2000
        scene.collection.objects.link(cam)
        scene.camera = cam
    cam = scene.camera
    ends = {o.name[:-4]: o for o in objs if o.name.endswith('.end')}
    for name, eye, to, fov, moved in VIEWS[key.split('_')[0]]:
        rest = {}
        for o in objs:
            if o.name in ends and moved:
                rest[o] = o.matrix_world.copy()
                o.matrix_world = ends[o.name].matrix_world
        cam.location = eye
        cam.rotation_euler = (Vector(to)-Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
        cam.data.angle = math.radians(fov)
        scene.render.filepath = f'{folder}/{key}{end}-{name}.png'
        bpy.ops.render.render(write_still=True)
        for o, m in rest.items():
            o.matrix_world = m


VIEWS = {'lift': [
    ('1-ahead', (34, 40, 12), (0, 0, 5), 50, False),
    ('2-stern', (-30, -48, 14), (0, -6, 5), 48, False),
    ('3-open', (13, -44, 5), (0, -5, 5), 52, True),
    ('4-hold', (4, -20.5, 1.8), (-1, 8, 3.6), 80, True),
    ('5-out', (-4, 11, 1.8), (1, -22, 3.6), 80, True),
    ('6-below', (26, -30, -14), (0, -4, 3), 50, False),
    ('7-above', (-26, 22, 40), (0, 0, 6), 52, False),
    ('8-side', (80, 0, 6), (0, 0, 5), 34, False),
    ('9-cockpit', (7, 21, 19), (0, 10, 13), 45, False)]}

if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    look = args[args.index('--look')+1] if '--look' in args else None
    names = [a for a in args if a in SHIPS] or list(SHIPS)
    for key in names:
        export(key, look)
    fk.done()
