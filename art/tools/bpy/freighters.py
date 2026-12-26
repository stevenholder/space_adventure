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
deck_ = paint('Freighter deck', 'd6d6d3', tex='tread')
lit = paint('Lit room', 'ffd9a0', light=1.1, tex='rooms')
white_ = paint('Rivet hull white', 'e4dfd2', tex='plate', span=9)
pale = paint('Rivet hull shade', 'c9c4b8', tex='plate', span=9)
glass_ = paint('Rivet dark glass', '22323c', .1, .5)
hide = paint('Crew seat', 'a5551c', .7)

FAR = False
_parts, _empties = {}, []


# ---- nodes ---------------------------------------------------------------------------------------

@contextlib.contextmanager
def part(name, at, end=None, turn=None):
    """What is drawn inside is a node part.<name> with its origin at `at`, drawn where it rests; part.<name>.end is
    where that node goes, if it moves: at `end`, turned by turn = (axis, degrees)."""
    old, sk.bm = sk.bm, bmesh.new()
    _parts['part.'+name] = (sk.bm, Vector(at))
    if end:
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
    lift = lift*.4 if FAR else lift                          # there it has no edges: close to the base, or one sees under it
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
        face([(s*8, y0+.15, 0), (s*8.3, y0+.15, 0), (s*8.3, y0+.15, 10), (s*8, y0+.15, 10)], dark, (0, 1, 0))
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
        foot = lambda k: Vector(A[k]).lerp(Vector(B[k]), (F-A[k][2])/(B[k][2]-A[k][2]))      # where the wall passes the floor
        face([inset(foot(i)), inset(foot(j)), inset(B[j]), inset(B[i])], dark, [-v for v in outs[i]])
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
        o, q = oct8(.955), oct8(.8)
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
        y, z, over = -21.42+i*.25, i*LEAF, (.16 if i < LEAVES-1 else 0)
        with part(f'door.{i+1}', (0, y, z), (0, y, 10.12)):
            box(0, y, z+LEAF/2+over/2, 16.4, .2, LEAF+over, cobalt)
            box(0, y-.07, z+.14, 16.0, .1, .26, yellow if i == 0 else graphite)
            box(0, y-.07, z+LEAF-.1, 16.0, .08, .16, graphite)
            with fine():
                for k in range(6):
                    x = -6.65+k*2.66
                    box(x, y-.085, z+1.06, 2.3, .07, 1.3, navy if (k+i) % 5 == 0 else cobalt, bevel=.03)
                    box(x, y+.095, z+1.0, 2.3, .02, 1.5, graphite)
                if i == 0:
                    for k in range(12):
                        box(-7.2+k*1.31, y-.125, z+.14, .5, .02, .26, dark)
            for x in (-5.5, -3.9):
                box(x, y-.125, z+1.08, .95, .02, 1.6, white)


# ---- the line freighter -----------------------------------------------------------------------------------

# Half of the hull across: keel, chine, the lower jaw's lip, the navy belt (or the mouth between the jaws), the upper
# lip, the shoulder, the roof.
def plan(zb, cx, cz, w, lip, z0, z1, shoulder, rx, top):
    return [(0, zb), (cx, zb), (w-.25, cz), (w, z0), (w-lip, z0+.12), (w-lip, z1-.12), (w, z1), (w, shoulder), (rx, top-.2), (0, top)]


HULL = plan(-7.85, 10, -5.6, 13.85, .14, -.6, 2.7, 10.8, 10.6, 15.4)       # where it is plated
SPINE = [(0, -7.6), (9.4, -7.6), (12.45, -6.2), (12.45, -.6), (12.45, -.5), (12.45, 2.6), (12.45, 2.7), (12.45, 11.0), (10.2, 14.9), (0, 14.9)]
BOW = [(56, HULL), (72, HULL),
       (78, plan(-7.2, 8.6, -4.6, 12.6, .8, -.3, 2.4, 8.8, 9.2, 13.2)),
       (83.5, plan(-5.0, 6.0, -2.8, 9.4, 2.0, .1, 2.0, 6.4, 6.2, 9.8)),
       (87.4, plan(-2.2, 3.0, -1.2, 5.2, 2.6, .5, 1.7, 4.0, 3.2, 5.8))]
STERN = [(-56, HULL), (-72, HULL), (-78.5, plan(-7.6, 9.4, -5.2, 13.2, .14, -.6, 2.7, 10.0, 9.6, 14.6)),
         (-82.5, plan(-6.6, 8.6, -4.6, 12.0, .14, -.6, 2.7, 9.0, 8.8, 13.0))]
BAYS = [(18+9.5*i, 18+9.5*(i+1)) for i in range(4)]
OUT = [(0, 0, -1), (1, 0, -.6), (1, 0, 0), (0, 0, 1), (1, 0, 0), (0, 0, -1), (1, 0, 0), (.7, 0, .7), (0, 0, 1)]


def carrier():
    """Ship.carrier: a white hull plated at the nose, amidships and at the stern, between them a dark spine with rows of
    white tank modules; a hold right through it, a hatch in each side, the wheelhouse on the nose, four engines aft."""
    for k, (stations, tip) in enumerate(((BOW, 1), (STERN, -1))):
        for (y0, p), (y1, q) in zip(stations, stations[1:]):
            clad(y0, p, y1, q, k*50+abs(int(y1)), slant=.35*tip if abs(y1) > 72.5 else 0)
    for s in sides:
        clad(s*10.6, HULL, s*18, HULL, 90+s)
        for y in (s*18, s*56):                                 # where the plating ends, its thickness
            for i in range(9):
                for m in sides:
                    a, b = (Vector((m*HULL[j][0], y, HULL[j][1])) for j in (i, i+1))
                    c, d = (Vector((m*SPINE[j][0], y, SPINE[j][1])) for j in (i+1, i))
                    if (a-b).length > 1e-3 or (c-d).length > 1e-3:
                        face([a, b, c, d], graphite, (0, 1 if abs(y) == 56 and s < 0 or abs(y) == 18 and s > 0 else -1, 0))
    # Over and under the hatches.
    for i in (0, 1, 2, 7, 8):
        for s in sides:
            p = HULL
            plated((s*p[i][0], -10.6, p[i][1]), (s*p[i][0], 10.6, p[i][1]), (s*p[i+1][0], 10.6, p[i+1][1]), (s*p[i+1][0], -10.6, p[i+1][1]),
                   6, 2 if i in (0, 8) else 1, graphite if i == 0 else navy if i in (1, 2) else white_, (s*OUT[i][0], 0, OUT[i][2]), seed=300+i)
    for s in sides:
        carrier_spine(s)
        carrier_hatch(s)
    carrier_nose()
    carrier_drive()
    carrier_wheelhouse()
    carrier_hold()


def clad(y0, p, y1, q, seed, slant=0):
    lo, hi = (y0, p, y1, q) if y0 < y1 else (y1, q, y0, p), None
    y0, p, y1, q = lo
    n = max(1, round((y1-y0)/3.4))
    for i in range(9):
        for s in sides:
            if (Vector(p[i])-Vector(p[i+1])).length < 1e-3:
                continue
            color = graphite if i == 0 else navy if i in (1, 4) else dark if i in (3, 5) else white_
            rows = {0: 2, 1: 1, 2: 1, 6: 2, 7: 1, 8: 2}.get(i, 1)
            tone = color if color != white_ else (lambda a, b, r=random.Random(seed*13+i*5+s): pale if r.random() < .2 else white_)
            o = OUT[i]
            quad = ((s*p[i][0], y0, p[i][1]), (s*q[i][0], y1, q[i][1]), (s*q[i+1][0], y1, q[i+1][1]), (s*p[i+1][0], y0, p[i+1][1]))
            if i in (3, 5) or (i == 4 and p[4][0]+q[4][0] < p[3][0]+q[3][0]-.6):    # the mouth of the nose
                face(quad, dark, (s*o[0], slant if i == 4 else 0, o[2]))
            else:
                plated(*quad, n, rows, tone, (s*o[0], slant, o[2]), lift=.08, seed=seed*17+i*3+s, bolts=i in (2, 6, 7))


def tank(s, y0, y1, z0, z1, x0=12.45, x1=13.86, seed=0):
    """A white tank module that lies along the hull, with its straps and its port."""
    h = z1-z0
    prof = [(0, 0), (.55, .05), (.9, .17), (1, .34), (1, .66), (.9, .83), (.55, .95), (0, 1)]
    st = [(y0, .72), (y0+.35, .92), (y0+.9, 1.), (y1-.9, 1.), (y1-.35, .92), (y1, .72)]
    ring = [[Vector((s*(x0+(x1-x0)*a*k), y, z0+h/2+(b-.5)*h*(.5+.5*k))) for a, b in prof] for y, k in st]
    for u in range(len(st)-1):
        for i in range(len(prof)-1):
            a, b, c, d = ring[u][i], ring[u+1][i], ring[u+1][i+1], ring[u][i+1]
            m = (a+b+c+d)/4-Vector((s*x0, (y0+y1)/2, z0+h/2))
            f = face([a, b, c, d], pale if (seed+u) % 7 == 3 else white_, (m.x*3, m.y*(.6 if u in (0, 4) else .0), m.z))
            f.smooth = not FAR
    for r, d in ((ring[0], -1), (ring[-1], 1)):
        face(r, graphite, (0, d, 0))
    with fine():
        for y in (y0+(y1-y0)*.3, y0+(y1-y0)*.7):               # straps
            for i in range(1, len(prof)-2):
                a, b = (Vector((s*(x0+(x1-x0)*prof[j][0]+.045), y, z0+prof[j][1]*h)) for j in (i, i+1))
                f = face([a-Vector((0, .16, 0)), a+Vector((0, .16, 0)), b+Vector((0, .16, 0)), b-Vector((0, .16, 0))], graphite, (s, 0, prof[i][1]+prof[i+1][1]-1))
        y = (y0+y1)/2
        box(s*(x1+.02), y, z0+h*.5, .08, 1.5, h*.24, ribs if seed % 2 else pale)
        box(s*(x1+.04), y+1.25, z0+h*.5, .06, .3, .3, yellow)


def carrier_spine(s):
    for k in sides:
        for n, (a, b) in enumerate(BAYS):
            y0, y1 = sorted((k*a, k*b))
            for i in range(9):
                p, q = SPINE[i], SPINE[i+1]
                face([(s*p[0], y0, p[1]), (s*p[0], y1, p[1]), (s*q[0], y1, q[1]), (s*q[0], y0, q[1])], graphite, (s, 0, 1) if i == 7 else (s, 0, 0) if 2 < i < 7 else (s*OUT[i][0], 0, OUT[i][2]))
            seed = n*4+(k > 0)*2+(s > 0)
            tank(s, y0+.75, y1-.75, -6.7, -.7, seed=seed)
            tank(s, y0+.75, y1-.75, 3.0, 10.6, seed=seed+1)
            # The belt between them: navy plates, a lamp, a grille.
            plated((s*13.3, y0+.5, -.45), (s*13.3, y1-.5, -.45), (s*13.3, y1-.5, 2.7), (s*13.3, y0+.5, 2.7), 3, 1, navy, (s, 0, 0), seed=seed+400)
            face([(s*12.45, y0+.5, 2.7), (s*13.3, y0+.5, 2.7), (s*13.3, y1-.5, 2.7), (s*12.45, y1-.5, 2.7)], graphite, (0, 0, 1))
            face([(s*12.45, y0+.5, -.45), (s*13.3, y0+.5, -.45), (s*13.3, y1-.5, -.45), (s*12.45, y1-.5, -.45)], graphite, (0, 0, -1))
            # On the roof: a row of low modules each side of the keel's walk.
            m = (y0+y1)/2
            low = [(s*(6.1+u*3.1), m+v*3.9, 14.85) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            top = [(s*(6.1+u*2.3), m+v*3.3, 16.3) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            shape(low+top, [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], white_, 0 if FAR else .12)
            with fine():
                box(s*6.1, m, 16.32, 2.4, 3.0, .1, ribs)
                box(s*12.9, m, 11.35, .25, 8.0, .25, chrome)
        for y in [BAYS[0][0]+.45]+[b[0] for b in BAYS[1:]]+[BAYS[-1][1]-.45]:       # the frames between the bays
            y *= k
            for z0, z1, x in ((-6.9, -.5, 13.3), (-.5, 2.8, 13.78), (2.8, 10.9, 13.3)):
                box(s*(12.4+x)/2, y, (z0+z1)/2, x-12.4, .9, z1-z0, graphite)
            shape([(s*x, y+e, z) for e in (-.45, .45) for x, z in ((12.4, 10.9), (13.3, 10.9), (10.7, 15.5), (0, 15.5), (0, 14.8), (10.1, 14.8))],
                  [(0, 1, 2, 3, 4, 5), (6, 7, 8, 9, 10, 11)]+[(i, (i+1) % 6, (i+1) % 6+6, i+6) for i in (0, 1, 2, 4, 5)], graphite)
            box(s*13.8, y, 1.1, .1, .55, .8, amber)
            with fine():
                for x, e in ((13.42, -.22), (13.42, .22)):
                    bar((s*x, y+e, -6.6), (s*x, y+e, 10.7), .1, chrome if e > 0 else yellow, 6)
                box(s*13.34, y, 7.2, .1, .4, .5, amber)
    # Amidships: the maker's mark ahead of the hatch and behind it.
    emblem(s*13.945, 14.3, 6.8, 1.5, 90*s)
    emblem(s*13.945, -14.3, 6.8, 1.5, 90*s)
    # Double yellow bands at the nose and the stern.
    for y in (59.4, 62.0, -59.4, -62.0):
        for i in (1, 2, 6, 7, 8):
            p, q = HULL[i], HULL[i+1]
            n = Vector((s*(q[1]-p[1]), 0, p[0]-q[0])).normalized()
            n = -n if n.dot(Vector((s*OUT[i][0], 0, OUT[i][2]))) < 0 else n
            face([Vector((s*x, y+e, z))+n*(.095 if i != 6 else .092) for (x, z), e in ((p, -.6), (p, .6), (q, .6), (q, -.6))], yellow, n)


def carrier_hatch(s):
    """A way through the wall, 16 by 10 m, in an eight-sided frame; its two leaves slide along the keel into the wall."""
    face_ = lambda pts, k, n: face([Vector((s*x, y, z)) for x, y, z in pts], k, (s*n[0], n[1], n[2]))
    # Behind the frame a wall round the hole.
    x = 13.5
    for e in sides:
        face_([(x, e*8.02, -.7), (x, e*10.8, -.7), (x, e*10.8, 11.2), (x, e*8.02, 11.2)], graphite, (1, 0, 0))
        for a, b in ((12.35, 12.6), (13.4, 13.9)):               # the jambs, open between them for the leaf
            face_([(a, e*8.02, 0), (b, e*8.02, 0), (b, e*8.02, 10.04), (a, e*8.02, 10.04)], graphite, (0, -e, 0))
        for a, d in ((12.6, 1), (13.4, -1)):
            face_([(a, e*8.02, 0), (a, e*16.8, 0), (a, e*16.8, 10.3), (a, e*8.02, 10.3)], dark, (d, 0, 0))
        face_([(12.6, e*16.8, 0), (13.4, e*16.8, 0), (13.4, e*16.8, 10.3), (12.6, e*16.8, 10.3)], dark, (0, -e, 0))
    face_([(x, -8.02, 10.04), (x, 8.02, 10.04), (x, 8.02, 11.2), (x, -8.02, 11.2)], graphite, (1, 0, 0))
    face_([(x, -8.02, -.7), (x, 8.02, -.7), (x, 8.02, 0), (x, -8.02, 0)], graphite, (1, 0, 0))
    for a, d in ((12.6, 1), (13.4, -1)):                       # the leaf's slot over the way
        face_([(a, -8.02, 10.04), (a, 8.02, 10.04), (a, 8.02, 10.3), (a, -8.02, 10.3)], dark, (d, 0, 0))
    face_([(12.6, -16.8, 10.3), (13.4, -16.8, 10.3), (13.4, 16.8, 10.3), (12.6, 16.8, 10.3)], dark, (0, 0, -1))
    for a, b in ((12.35, 12.6), (13.4, 13.9)):
        face_([(a, -8.02, 10.04), (b, -8.02, 10.04), (b, 8.02, 10.04), (a, 8.02, 10.04)], graphite, (0, 0, -1))
    face_([(12.35, -8.02, 0), (13.9, -8.02, 0), (13.9, 8.02, 0), (12.35, 8.02, 0)], deck_, (0, 0, 1))
    # The frame, proud of the hull: white outside, a dark lip inside, lamps in its corners.
    outer = [(-10.4, .8), (-8.6, -1.4), (8.6, -1.4), (10.4, .8), (10.4, 9.8), (8.4, 12.1), (-8.4, 12.1), (-10.4, 9.8)]
    inner = [(-8.02, 0), (-8.02, 0), (8.02, 0), (8.02, 0), (8.02, 10.04), (8.02, 10.04), (-8.02, 10.04), (-8.02, 10.04)]
    for i in range(8):
        j = (i+1) % 8
        o, p = outer[i], outer[j]
        a, b = inner[i], inner[j]
        n = (0, (o[0]+p[0])/2, (o[1]+p[1])/2-5.3)
        face_([(13.45, *o), (13.45, *p), (13.93, *p), (13.93, *o)], graphite, n)
        lerp = lambda u, v, t: (u[0]+(v[0]-u[0])*t, u[1]+(v[1]-u[1])*t)
        o2, p2 = lerp(o, a, .62), lerp(p, b, .62)
        face_([(13.93, *o), (13.93, *p), (13.98, *p2), (13.98, *o2)], white_, (1, 0, 0))
        q = [(13.98, *o2), (13.98, *p2), (13.9, *b), (13.9, *a)]
        face_(q if a != b else q[:3], graphite, (1, 0, 0))
    box_ = lambda y, z, w, h, k: box(s*13.965, y, z, .05, w, h, k)
    for e in sides:
        box_(e*9.5, 5.2, .45, 1.5, amber)
        box_(e*9.3, 10.0, .5, .5, amber)
        box_(e*9.3, .5, .5, .5, amber)
        box_(e*4.5, 11.3, 2.2, .3, strip)
        box_(e*4, -.75, 3.4, .3, yellow)
    if not FAR:
        fk.letters('A - H   16 x 10', s*13.93, 0, 11.35, .7, 90*s, dark, .045)
    for n, e in ((1, 1), (2, -1)):
        x = 13.0
        with part(f"hatch.{'l' if s > 0 else 'r'}.{n}", (s*x, e*4.05, 0), (s*x, e*12.3, 0)):
            box(s*x, e*4.05, 5.06, .5, 8.1, 10.12, graphite)
            for z in (1.75, 5.05, 8.35):
                with fine():
                    for y in (2.2, 6.0):
                        box(s*(x+.29), e*y, z, .1, 3.4, 2.9, white_, bevel=.04)
                        box(s*(x-.28), e*y, z, .08, 3.2, 2.7, lining, bevel=.03)
            if FAR:
                box(s*(x+.29), e*4.1, 5.05, .1, 7.3, 9.6, white_)
            for k in (1, -1):
                box(s*(x+k*.31), e*.3, 5.05, .06, .3, 9.6, yellow)
                box(s*(x+k*.345), e*4.1, 5.05, .02, 7.2, .7, navy)
            with fine():
                lathe_x(s, x+.34, e*6.0, 8.35, [(.75, 0), (.75, .05), (.5, .05)], graphite, 12)
                lathe_x(s, x+.34, e*6.0, 8.35, [(.5, .03)], glass_, 12)


def lathe_x(s, x, y, z, profile, color, n=12):
    """Rings round an axis across the ship, x outwards from the middle; the last ring is closed."""
    ring = lambda r, d: [(s*(x+d), y+r*math.cos(math.tau*k/n), z+r*math.sin(math.tau*k/n)) for k in range(n)]
    for (r0, a), (r1, b) in zip(profile, profile[1:]):
        A, B = ring(r0, a), ring(r1, b)
        for k in range(n):
            j = (k+1) % n
            m = Vector((0, math.cos(math.tau*(k+.5)/n), math.sin(math.tau*(k+.5)/n)))
            face([A[k], A[j], B[j], B[k]], color, m if r0 == r1 else (s, 0, 0))
    face(ring(*profile[-1]), color, (s, 0, 0))


def bell(x, y, z, profile, color, n=20, inside=False):
    """Rings round an axis along the keel: (radius, y)."""
    at = lambda r, d, k: Vector((x+r*math.cos(math.tau*k/n), y+d, z+r*math.sin(math.tau*k/n)))
    for (r0, a), (r1, b) in zip(profile, profile[1:]):
        for k in range(n):
            q = [at(r0, a, k), at(r0, a, k+1), at(r1, b, k+1), at(r1, b, k)]
            m = Vector((math.cos(math.tau*(k+.5)/n), 0, math.sin(math.tau*(k+.5)/n)))
            if abs(r0-r1) > abs(a-b)*3:
                m = Vector((0, -1, 0))
            elif inside:
                m = -m
            f = face(q, color, m)
            f.smooth = not FAR


def carrier_nose():
    """Between the jaws a dark throat with lamps; the tip closed; dark glass on the brow under the wheelhouse."""
    y, p = BOW[-1]
    for s in sides:
        P = [Vector((s*x, y, z)) for x, z in p]
        face([P[0], P[1], P[2], P[3], P[4], Vector((0, y, p[4][1]))], graphite, (0, 1, 0))
        face([Vector((0, y, p[5][1])), P[5], P[6], P[7], P[8], P[9]], graphite, (0, 1, 0))
        face([Vector((0, y, p[4][1])), P[4], P[5], Vector((0, y, p[5][1]))], dark, (0, 1, 0))
        box(s*1.3, y+.12, 3.6, 1.5, .3, .5, strip)
        box(s*1.8, y+.12, -.6, .9, .3, .35, amber)
        for (y0, a), (y1, b) in zip(BOW[1:4], BOW[2:]):         # lamps in the mouth, navy lips over and under it
            for t in (.3, .75):
                x = a[4][0]+(b[4][0]-a[4][0])*t
                z = (a[4][1]+a[5][1])/2+((b[4][1]+b[5][1])-(a[4][1]+a[5][1]))/2*t
                box(s*(x+.02), y0+(y1-y0)*t, z, .5, .9, .16, amber if t < .5 else strip, turn=s*18)
        # The windows of the brow: on the roof's slope at the nose, over the plates.
        for k, u0, u1 in ((1, .30, .88),):
            for i, v0, v1 in ((7, .15, .9), (8, .08, .47), (8, .53, .92)):
                at = lambda u, v: brow(k, i, s, u, v)
                q = [at(u0, v0), at(u1, v0), at(u1, v1), at(u0, v1)]
                n = (q[1]-q[0]).cross(q[3]-q[0]).normalized()
                n = -n if n.z < 0 else n
                face([c+n*.12 for c in q], glass_, n)
                with fine():
                    for a, b in zip(q, q[1:]+q[:1]):
                        bar(a+n*.12, b+n*.12, .09, graphite, 5)
        if not FAR:
            fk.letters('SOUNDING', s*13.85, 67.6, 6.9, 2.5, 90*s, navy, .1)
            fk.letters('BREAKWATER LINE', s*13.85, -67.2, 6.9, 1.5, 90*s, navy, .1)
        for z, (y0, y1) in ((8.9, (57, 58.6)), (-3.2, (64, 70))):      # a door, a vent
            box(s*13.95, (y0+y1)/2, z, .05, y1-y0, 2.2, graphite if z > 0 else ribs)
        for yy in (57.8, 71.0, -57.8, -71.0):                  # lamps along the belt
            box(s*13.8, yy, 1.05, .1, 1.1, .4, amber)


def brow(k, i, s, u, v):
    (y0, p), (y1, q) = BOW[k], BOW[k+1]
    at = lambda r, y, m: Vector((s*r[m][0], y, r[m][1]))
    return (at(p, y0, i)*(1-u)+at(q, y1, i)*u)*(1-v)+(at(p, y0, i+1)*(1-u)+at(q, y1, i+1)*u)*v


def carrier_drive():
    y, p = STERN[-1]
    for s in sides:
        face([(s*x, y, z) for x, z in p[:4]+p[6:]], graphite, (0, -1, 0))
        for n, z in enumerate((7.9, -1.4)):
            x = s*5.6
            seg = 12 if FAR else 20
            bell(x, y, z, [(3.3, .6), (3.3, -.9), (3.75, -1.3), (3.75, -2.1), (3.45, -2.4), (3.95, -5.2), (3.95, -5.4)], graphite, seg)
            bell(x, y, z, [(3.95, -5.4), (3.7, -5.4)], yellow, seg)
            bell(x, y, z, [(3.7, -5.4), (3.0, -2.2), (2.2, -1.6)], dark, seg, inside=True)
            bell(x, y, z, [(2.2, -1.6), (0.02, -1.62)], blue, seg)
            with fine():
                for k in range(8):
                    a = math.tau*(k+.5)/8
                    c = Vector((x+3.62*math.cos(a), y, z+3.62*math.sin(a)))
                    bar(c+Vector((0, .1, 0)), c+Vector((.3*math.cos(a), -4.9, .3*math.sin(a))), .11, chrome, 6)
            engine((0 if s > 0 else 2)+n, x, y-5.45, z, down=False)
        for z, x in ((3.2, 10.6), (3.2, 1.3)):
            box(s*x, y-.35, z, 1.2, .8, 1.6, graphite, bevel=.1)
            box(s*x, y-.78, z, .7, .06, .9, amber)
        # Vents on the shoulder and small thrusters that push it sideways.
        for k in range(3):
            box(s*13.72, -75.6+k*1.5, 6.3, .3, 1.0, 5.0, ribs)
        for y1 in (-69.8, 57.8):
            box(s*13.9, y1, -3.4, .1, 1.9, 1.9, graphite)
            with fine():
                for a in sides:
                    for b in sides:
                        box(s*13.95, y1+a*.42, -3.4+b*.42, .05, .55, .55, dark)
        empty('lamp.stern.'+('l' if s > 0 else 'r'), (s*10.6, y-.9, 3.2))


def carrier_wheelhouse():
    """On the roof over the bridge: a foot, a deck with windows all round that lean out, masts to 20 m."""
    a, b = 60.5, 75.0
    foot = [(5.2, a+1), (5.2, b-3.4), (3.2, b-1.2)]
    ring = lambda half, z, k=1.: [Vector((x*k, 68+(y-68)*k, z)) for x, y in half]+[Vector((-x*k, 68+(y-68)*k, z)) for x, y in reversed(half)]
    deck = [(6.6, a), (7.2, a+2), (7.2, b-3.2), (4.2, b)]
    n = 8
    F, G = ring([(4.6, a+1)]+foot, 14.6), ring([(4.6, a+1)]+foot, 16.2)
    for lo, hi, k in ((F, G, white_), (G, ring(deck, 16.5), navy), (ring(deck, 16.5), ring(deck, 17.05, 1.01), white_)):
        for i in range(n):
            j = (i+1) % n
            m = (lo[i]+lo[j])/2-Vector((0, 68, 0))
            face([lo[i], lo[j], hi[j], hi[i]], k, (m.x, m.y, -8 if k == navy else 0))
    B, C = ring(deck, 17.05, 1.01), ring(deck, 18.55, 1.05)
    inner = ring(deck, 16.52, .985)
    face(inner, deck_, (0, 0, 1))
    for i in range(n):
        j = (i+1) % n
        m = (B[i]+B[j])/2-Vector((0, 68, 17))
        face([inner[i], inner[j], B[j]*.985+Vector((0, .015*68, .015*17.05)), B[i]*.985+Vector((0, .015*68, .015*17.05))], lining, (-m.x, -m.y, 0))
        face([B[i], B[j], C[j], C[i]], glass, (m.x, m.y, 0))
        bar(B[i], C[i], .11, graphite, 6)
        bar(B[i], B[j], .09, graphite, 6)
        c = max(1, round((B[j]-B[i]).length/2.1))
        with fine():
            for k in range(1, c):
                bar(B[i].lerp(B[j], k/c), C[i].lerp(C[j], k/c), .06, graphite, 5)
    D, E = ring(deck, 18.55, 1.09), ring(deck, 18.95, 1.05)
    face(D, lining, (0, 0, -1))
    for x in (-3.2, 0, 3.2):
        for y in (63.5, 67.5):
            box(x, y, 18.53, .4, 2.0, .06, strip)
    face(E, pale, (0, 0, 1))
    for i in range(n):
        j = (i+1) % n
        m = (D[i]+D[j])/2-Vector((0, 68, 0))
        face([D[i], D[j], E[j], E[i]], white_, (m.x, m.y, 0))
    with fine():
        for i in range(n):
            j = (i+1) % n
            m = (D[i]+D[j])/2-Vector((0, 68, 18))
            u = (D[j]-D[i]).normalized()
            for k in range(1, 4):
                c = D[i].lerp(D[j], k/4)
                box(c.x, c.y, 18.5, .35, .35, .1, strip)
    # Two seats, a console right across, charts behind.
    for s in sides:
        x = s*1.1
        box(x, 71.0, 16.98, .62, .62, .18, hide, bevel=.05)
        box(x, 70.65, 17.45, .6, .16, .95, hide, tilt=8, bevel=.05)
        box(x, 71.0, 16.72, .3, .3, .36, graphite)
        with fine():
            box(x, 72.35, 17.42, 1.3, .05, .42, screen, tilt=35)
            box(s*3.0, 72.1, 17.42, 1.1, .05, .42, screen, tilt=35)
            box(s*4.6, 66.4, 17.1, 1.0, 3.4, 1.1, graphite, bevel=.05)
            box(s*4.6, 66.4, 17.68, .8, 3.0, .05, screen)
    box(0, 72.6, 16.95, 7.4, .7, .85, graphite, tilt=-12, bevel=.05)
    box(0, 63.2, 17.5, 5.0, .5, 1.9, lining)
    # The roof: radar, beacons, masts; nothing over 20.
    lathe(0, 66.0, [(.5, 18.95), (.5, 19.1), (.28, 19.15), (.28, 19.35)], graphite, 8)
    box(0, 66.0, 19.45, 3.6, .3, .3, pale, turn=25)
    for s in sides:
        bar((s*3.0, 62.6, 18.9), (s*3.0, 62.6, 19.8), .07, graphite, 6)
        lathe(s*3.0, 62.6, [(.13, 19.75), (.13, 19.92), (.05, 19.97)], red, 6)
        box(s*4.4, 72.6, 19.05, .9, .4, .3, strip)
        with fine():
            bar((s*4.6, 65, 18.9), (s*4.6, 65, 19.95), .03, dark, 5)
            bar((s*2.4, 62.6, 19.5), (s*3.6, 62.6, 19.5), .04, graphite, 5)
    lathe(0, 70.5, [(.24, 18.95), (.24, 19.2), (.12, 19.3)], amber, 8)
    # Aft of it, on the roof: a dome on its foot, coolers, the walk with its rail.
    lathe(0, 57.6, [(.9, 15.3), (.9, 16.2), (1.35, 16.6), (1.5, 17.2), (1.25, 17.9), (.6, 18.35), (0, 18.45)], white_, 8 if FAR else 14)
    for y in (0, -13, 13):
        for s in sides:
            box(s*5.6, y, 15.7, 4.6, 5.6, .8, graphite, bevel=.12)
            box(s*5.6, y, 16.13, 4.0, 5.0, .1, ribs)
    for y in (-66, -61):
        for s in sides:
            box(s*5.4, y, 15.8, 5.4, 3.4, 1.1, pale, bevel=.15)
            box(s*5.4, y, 16.38, 4.4, 2.4, .1, ribs)
    if not FAR:
        for s in sides:
            fk.rail([(s*1.6, -70), (s*1.6, 56)], 15.35, yellow, 1.0, 4.2, hard=False)


def carrier_hold():
    X, Z, T = 12.35, 10.8, 14.2
    # The floor, all at z 0; paint on it.
    ys = [-72.3, *range(-68, 72, 8), 72.3]
    for a, b in zip(ys, ys[1:]):
        for x0, x1 in ((-X, 0), (0, X)):
            face([(x0, a, 0), (x1, a, 0), (x1, b, 0), (x0, b, 0)], deck_, (0, 0, 1))
    line = lambda a, b, c, d, k=yellow, z=.006: face([(a, c, z), (b, c, z), (b, d, z), (a, d, z)], k, (0, 0, 1))
    for i, letter in enumerate('ABCDEFGH'):
        y = (64, -64, 48, -48, 32, -32, 16, -16)[i]
        for s in sides:
            line(-11.9, 11.9, y+s*5.92-.08, y+s*5.92+.08)
            line(*sorted((s*11.74, s*11.9)), y-5.84, y+5.84)
            line(*sorted((s*3.95, s*4.05)), y-5.84, y+5.84, white)
        if not FAR:
            for n, x in ((1, 8), (2, 0), (3, -8)):             # the game's X is minus ours
                flat(f'{letter}{n}', x, y, 2.0, white, away=y > 0)
    for r0, r1, k in ((7.35, 7.6, yellow), (6.6, 6.75, white)):  # the middle: the turning circle, always empty
        for i in range(48):
            a, b = math.tau*i/48, math.tau*(i+1)/48
            face([(r*math.sin(t), r*math.cos(t), .007) for r, t in ((r0, a), (r1, a), (r1, b), (r0, b))], k, (0, 0, 1))
    with fine():
        for i in range(12):
            a = math.tau*(i+.5)/12
            prism([(7.0*math.sin(a)+.14*math.cos(math.tau*k/6), 7.0*math.cos(a)+.14*math.sin(math.tau*k/6)) for k in range(6)], 0, .02, amber)
        for s in sides:
            for y in range(-70, 71, 4):
                if abs(y) > 8.5:
                    for x in (6.0, 11.0):
                        prism([(s*x+.22*math.cos(math.tau*k/8), y+.22*math.sin(math.tau*k/8)) for k in range(8)], 0, .008, dark)
                        box(s*x, y, .008, .28, .08, .02, yellow)
    # Walls, the slope over them, the ceiling; the hatches are left out.
    for s in sides:
        for a, b in ((-72.3, -8.02), (8.02, 72.3)):
            for c, d in zip([a+(b-a)*i/8 for i in range(8)], [a+(b-a)*(i+1)/8 for i in range(8)]):
                face([(s*X, c, 0), (s*X, d, 0), (s*X, d, 10.04), (s*X, c, 10.04)], lining, (-s, 0, 0))
        for c, d in zip(range(-72, 72, 12), range(-60, 73, 12)):
            face([(s*X, c, 10.04), (s*X, d, 10.04), (s*X, d, Z), (s*X, c, Z)], lining, (-s, 0, 0))
            face([(s*X, c, Z), (s*X, d, Z), (s*9.9, d, T), (s*9.9, c, T)], lining, (-s, 0, -.7))
    for c, d in zip(range(-72, 72, 12), range(-60, 73, 12)):
        face([(-9.9, c, T), (9.9, c, T), (9.9, d, T), (-9.9, d, T)], graphite, (0, 0, -1))
    # Columns every 8 m, navy, before the wall and round over the ceiling; between them what a hold needs.
    cols = [y for y in range(-72, 73, 8) if y]
    for y in cols:
        yy = max(-71.8, min(71.8, y)) if abs(y) != 8 else math.copysign(8.62, y)
        for s in sides:
            box(s*12.2, yy, 5.4, .3, 1.1, 10.8, navy)
            shape([(s*x, yy+e, z) for e in (-.4, .4) for x, z in ((12.35, 10.6), (12.05, 10.6), (9.7, 13.9), (9.9, 14.2))],
                  [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6)], navy)
            box(s*12.045, yy, 6.3, .02, .14, 3.0, strip)
            with fine():
                box(s*12.045, yy, .7, .02, .9, 1.2, yellow)
                box(s*12.045, yy, 3.4, .02, .3, .45, amber)
        box(0, yy, 13.95, 19.8, .7, .5, graphite)
    for i, (a, b) in enumerate(zip(range(-72, 72, 8), range(-64, 73, 8))):
        m = (a+b)/2
        for x in (-6.5, 0, 6.5):
            box(x, m, 14.12, .6, 3.4, .12, strip)
        with fine():
            for x, r in ((-9.0, .16), (-8.5, .1), (9.0, .16)):
                bar((x, a, 13.75), (x, b, 13.75), r, chrome if abs(x) < 9 else yellow, 6)
        if abs(m) < 9:
            continue
        for s in sides:
            kind = (i+(s > 0)) % 3
            with fine():
                box(s*12.24, m, .5, .2, 6.7, 1.0, ribs)
                bar((s*12.12, a+.6, 1.2), (s*12.12, b-.6, 1.2), .045, yellow)
                if kind == 0:                                  # two lit rooms behind glass
                    for k in sides:
                        box(s*12.3, m+k*1.7, 7.3, .1, 2.9, 1.9, graphite)
                        box(s*12.22, m+k*1.7, 7.3, .08, 2.5, 1.5, lit)
                    lamp(s*12.24, m, 9.3, .7, strip, -90*s)
                    box(s*12.24, m+1.9, 3.3, .2, 1.5, 2.4, pale, bevel=.04)
                    box(s*12.12, m+1.9, 3.7, .03, .8, .5, screen)
                    for k, r in ((-2.4, .1), (-2.0, .1), (-1.4, .1)):
                        bar((s*12.22, m+k, 1.2), (s*12.22, m+k, 6.1), r, chrome, 6)
                elif kind == 1:                                # a net over lockers
                    for k in range(8):
                        box(s*12.16, m-3+k*6/7, 3.6, .05, .07, 4.0, yellow)
                    for k in range(7):
                        box(s*12.13, m, 1.7+k*.63, .05, 6.2, .07, yellow)
                    box(s*12.28, m, 3.6, .12, 5.8, 3.6, cobalt)
                    box(s*12.25, m, 7.9, .14, 5.8, 2.6, ribs)
                else:                                          # a pressure door with its lamps
                    box(s*12.26, m, 1.5, .16, 2.4, 3.0, white_, bevel=.05)
                    box(s*12.16, m, 1.4, .1, 1.6, 2.4, pale, bevel=.05)
                    box(s*12.1, m, 1.9, .04, .5, .5, glass_)
                    for k in sides:
                        lamp(s*12.22, m+k*1.7, 2.6, .3, amber, -90*s)
                    for k in range(3):
                        bar((s*12.2, a+.6, 5.0+k*.5), (s*12.2, b-.6, 5.0+k*.5), .13, chrome if k else yellow, 6)
                    box(s*12.25, m, 8.0, .14, 5.4, 1.6, navy)
            if FAR and kind == 0:
                box(s*12.24, m, 7.3, .1, 5.8, 1.5, lit)
    # A gallery along each side, over the 10 m that stay clear.
    for s in sides:
        box(s*11.4, 0, 10.2, 1.7, 144, .16, tread)
        with fine():
            for y in range(-68, 69, 4):
                shape([(s*x, y+e, z) for e in (-.06, .06) for x, z in ((12.3, 10.12), (10.6, 10.12), (12.3, 10.05))],
                      [(0, 1, 2), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)], yellow)
        if not FAR:
            fk.rail([(s*10.6, -71.8), (s*10.6, 71.8)], 10.28, yellow, 1.1, 4, hard=False)
        box(s*10.05, 0, 12.3, .3, 143, .35, graphite)          # the rail of the cranes
    for y in (-40, 40):                                        # two gantries, stowed
        for k in sides:
            box(0, y+k*1.0, 12.75, 19.6, .55, 1.2, yellow)
            with fine():
                for x in range(-8, 9, 2):
                    box(x, y+k*1.29, 12.75, .12, .04, 1.1, graphite)
        for s in sides:
            box(s*9.4, y, 12.7, 1.1, 3.4, .8, yellow, bevel=.08)
            box(s*9.4, y, 12.25, .7, 2.6, .5, graphite)
        x = 4.0 if y > 0 else -3.0
        box(x, y, 12.2, 2.2, 2.8, 1.0, yellow, bevel=.1)
        box(x, y, 11.45, 1.4, 1.6, .7, graphite, bevel=.08)
        with fine():
            for a in sides:
                bar((x+a*.4, y, 10.6), (x+a*.4, y, 11.3), .05, dark, 5)
            box(x, y, 10.5, 1.1, .5, .5, yellow, bevel=.05)
            box(x, y+1.45, 11.9, .8, .06, .3, amber)
    # The bulkheads: the bridge's ahead, the drive's aft.
    for d, b in ((1, 72.3), (-1, -72.3)):
        face([(-X, b, 0), (X, b, 0), (X, b, Z), (9.9, b, T), (-9.9, b, T), (-X, b, Z)], lining, (0, -d, 0))
        k = lambda x, z, w, h, c, deep=.1, up=0.: box(x, b-d*(deep/2+up), z, w, deep, h, c)
        for x in (-6.2, 6.2):
            k(x, 7, .6, 14, navy, .2)
        oct_ = [(-1.7, 0), (1.7, 0), (2.3, .7), (2.3, 3.0), (1.5, 3.8), (-1.5, 3.8), (-2.3, 3.0), (-2.3, .7)]
        shape([(x, b-d*e, z) for e in (0, .18) for x, z in oct_],
              [tuple(range(8)), tuple(range(8, 16))]+[(i, (i+1) % 8, (i+1) % 8+8, i+8) for i in range(8)], white_)
        k(0, 1.55, 2.2, 2.7, pale, .06, .18)
        with fine():
            k(0, 2.1, .6, .6, glass_, .03, .24)
            for x in sides:
                lamp(x*3.0, b-d*.06, 2.7, .4, amber, 180 if d > 0 else 0)
                k(x*9.2, 1.5, 3.4, 2.4, ribs, .16)
                k(x*4.6, 1.6, 1.4, 1.6, dark, .14)
                k(x*4.6, 1.75, 1.1, .8, screen, .03, .14)
                lamp(x*9.2, b-d*.06, 8.6, .9, strip, 180 if d > 0 else 0)
        k(0, 7.4, 11, 2.1, graphite, .12)
        for x in (-3.6, 0, 3.6):
            k(x, 7.4, 3.2, 1.6, lit if d > 0 else blue, .05, .12)
        if not FAR:
            fk.letters('SOUNDING' if d > 0 else 'DRIVE', 0, b, 10.9, 1.3, 180 if d > 0 else 0, white, .03)
            fk.letters('MAX 24 x 12 x 8 m', 0, b, 5.4, .6, 180 if d > 0 else 0, yellow, .03)


SHIPS = {
    'lift_rivet': (lift, 'ship.lift.rivet',
                   'The home lift by Rivet Works, flown for the Breakwater Compact (docs/INTERPLANETARY.md). -Z forward, origin on the '
                   'floor of the hold. Nodes: part.door.1 to 5 (the stern, the lowest leaf first) and part.gear.1 to 4, each with '
                   'part.<name>.end where it goes; engine.0 to engine.5 at the lift engines, which blow along their own +Z; lamp.*'),
    'carrier_rivet': (carrier, 'ship.carrier.rivet',
                      'The line freighter Sounding by Rivet Works, flown for the Breakwater Compact (docs/INTERPLANETARY.md). -Z forward, '
                      'origin on the floor of the hold. Nodes: part.hatch.l.1 and 2 (-X in the game), part.hatch.r.1 and 2 (+X), the leaf '
                      'towards the nose first, each with part.<name>.end where it goes; engine.0 to engine.3 at the exhausts, which blow '
                      'along their own +Z; lamp.*'),
}
LAMPS = {'lift_rivet': dict(beacon=(0, 9.6, 15.95), nose=(0, 21.95, 5.0), belly=(0, -5, -1.3), stern=(0, -21.95, 10.4),
                            **{f'hold.{i+1}': (0, y, 9.6) for i, y in enumerate((7, -2, -11, -19))}),
         'carrier_rivet': dict(beacon=(0, 70.5, 19.3), nose=(0, 87.7, 3.6), belly=(0, 0, -8.0), port=(-13.95, 70, 1.05), starboard=(13.95, 70, 1.05),
                               **{f'hold.{i+1}': (0, y, 9.6) for i, y in enumerate((64, 48, 32, 16, 0, -16, -32, -48, -64))})}


# ---- files -------------------------------------------------------------------------------------------------

def build(draw, lamps):
    """One level of detail as objects."""
    draw()
    for name, at in lamps.items():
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
    draw, name, text = SHIPS[key]
    write(draw, name, f'ships/{key}', text, LAMPS[key], look, VIEWS[key.split('_')[0]])


def write(draw, name, file, text, lamps={}, look=None, views=(), source='freighters.py'):
    """The two levels of detail of what draw() draws, as art/<file>.glb and .lod1.glb, with their rows."""
    global FAR
    for FAR, end, more in ((True, '.lod1', ', from afar'), (False, '', '')):
        objs, tris = build(draw, lamps)
        path = sk.art/f'{file}{end}.glb'
        tex = fk._write(path, objs)
        fk._rows.append(dict(id=name+end, file=f'{file}{end}.glb', tris=fk._count(path), license='CC0', source='tools/bpy/'+source,
                             description=text+more+'.', author='Space Adventure', pbr=True, textures=sorted(tex)))
        print(f'BUILT {name}{end}: {tris} triangles, {len(objs)} nodes')
        if look and (not end or '--far' in sys.argv):
            pictures(Path(file).name, look, objs, end, views)
        drop(objs)
    fk._rows.reverse()


def pictures(key, folder, objs, end, views):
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
    for name, eye, to, fov, moved in views:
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
    ('9-cockpit', (7, 21, 19), (0, 10, 13), 45, False)],
    'carrier': [
    ('1-ahead', (70, 130, 26), (0, 22, 4), 48, False),
    ('2-stern', (60, -140, 34), (0, -25, 4), 44, False),
    ('3-hatch', (40, -14, 9), (12, 1, 5), 60, True),
    ('4-hold', (6, -70, 1.8), (-1, 10, 4.5), 75, False),
    ('5-middle', (-9, -14, 1.8), (6, 8, 4.0), 80, True),
    ('6-shut', (45, 24, 5), (12, 0, 4), 50, False),
    ('7-above', (-70, 60, 95), (0, 5, 0), 55, False),
    ('8-side', (260, 0, 10), (0, 0, 5), 38, False),
    ('9-wheelhouse', (20, 96, 26), (0, 70, 15), 46, False)]}

if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    look = args[args.index('--look')+1] if '--look' in args else None
    names = [a for a in args if a in SHIPS] or list(SHIPS)
    for key in names:
        export(key, look)
    fk.done()
