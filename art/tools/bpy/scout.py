"""The scout, a ship for one, and its makers (ship.scout*, docs/SCOUT.md "The model").

    LD_LIBRARY_PATH=/usr/lib/wsl/lib blender -b --factory-startup --python-exit-code 1 \
        --python art/tools/bpy/scout.py -- --maker rivet [--draft] [--fast] [--blend /absolute/Scout.blend]

--maker is default (nobody's: ship.scout), switchback, rivet or lumen. All four share the frame: the
eye, the seat and what the hands hold, the pivots, the clips and the box they stand in. A part a maker
shapes for itself is a function with the maker's name behind it (`nose_rivet`); `part('nose')` finds
it, or Switchback's, which is the approved picture (docs/art-direction/flight/hull-B.webp).

craft.py has the tools, the coats and the bake, and says in which frame everything is written.
"""
import math
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from craft import *  # noqa: E402,F403  (empties the scene)

KEY = 'scout' if MAKER == 'default' else 'scout_' + MAKER
UP, Z = V((0, 1, 0)), V((0, 0, 1))


def part(name):
    return globals().get(name + '_' + MAKER) or globals()[name]


# ---- what all four share (docs/SCOUT.md) ----------------------------------------------------
EYE = V((0, 2.15, .85))
JOINT = V((0, 1.25, EYE.z + .42))               # the stick turns here
GRIP = V((0, EYE.y - .52, EYE.z + .42))         # the right hand
FORE = V((.34, EYE.y - .52, EYE.z + .36))       # the left hand, on the lever
SCREEN = V((0, EYE.y - .42, EYE.z + .75))
PAGE_W, PAGE_H, LEAN = .72, .24, 20
HUD = V((0, EYE.y, EYE.z + .8))
HUD_W, HUD_H = .4, .24
HINGE = V((0, 2.46, 0))                         # the canopy's, at its rear edge
OPEN = 65
SILL = 1.8
FLOOR = .9                                      # where the soles of a seated body are, .05 under the contract's
DRUM = V((1.35, 1.85, 0))                       # an engine's axis; it runs from z -2.2 to -4.5
FRONT, BACK = -2.2, -4.5
NOSE_HIP, NOSE_ANKLE = V((0, .98, 2.42)), V((0, .13, 2.95))
HIP, ANKLE = V((1.16, 1.1, -1.15)), V((1.62, .13, -1.45))
TOP, FOOT = V((.905, 1.6, .9)), V((1.75, 0, .9))    # the ladder's ends when it is down
KNEE = V((.935, .69, .9))                       # its fold: two halves lie against each other


# ---- more tools -----------------------------------------------------------------------------

def bar(path, out, w, color, hi=.02, lo=.03, inner=None, chamfer=.012, caps=True, closed=False):
    """A bar along a path. `out`: the way its face looks, one vector or one for each point. `w` wide,
    the face `hi` over the path and the back, painted `inner`, `lo` under it."""
    path = [V(p) for p in path]
    n = len(path)
    outs = [V(o).normalized() for o in (out if isinstance(out, list) else [out] * n)]
    ws = w if isinstance(w, list) else [w] * n
    loops = []
    for i, p in enumerate(path):
        a = (p - path[i - 1]).normalized() if i or closed else None
        b = (path[(i + 1) % n] - p).normalized() if i + 1 < n or closed else None
        a, b = a or b, b or a
        o = outs[i]
        s = a.cross(o).normalized() + b.cross(o).normalized()
        s = s.normalized() / max(.4, s.length / 2)
        o = o - (a + b).normalized() * o.dot((a + b).normalized())
        o.normalize()
        h, c = ws[i] / 2, min(chamfer, ws[i] / 3)
        loops.append([p + s * x + o * y for x, y in ((-h, -lo), (h, -lo), (h, hi - c), (h - c, hi), (c - h, hi), (-h, hi - c))])
    m = 6
    for j in range(n if closed else n - 1):
        l0, l1 = loops[j], loops[(j + 1) % n]
        mid = sum(l0 + l1, V()) / 12
        for i in range(m):
            k = (i + 1) % m
            quad(l0[i], l0[k], l1[k], l1[i], inner if inner and i == 0 else color, (l0[i] + l0[k] + l1[k] + l1[i]) / 4 - mid)
    if caps and not closed:
        for l, d in ((loops[0], path[0] - path[1]), (loops[-1], path[-1] - path[-2])):
            add(flat(l, d)[0], [tuple(range(m))], color)


def beam(a, b, w, d, color, out=(0, 1, 0), chamfer=.014):
    """A straight member, `w` wide and `d` deep, its face to `out`."""
    bar([a, b], out, w, color, d / 2, d / 2, None, chamfer)


def table(rows, z):
    """Between the rows of a table that starts with its place and runs downward."""
    if z >= rows[0][0]:
        return rows[0][1:]
    for r0, r1 in zip(rows, rows[1:]):
        if z >= r1[0]:
            k = (z - r0[0]) / (r1[0] - r0[0])
            return tuple(a + (b - a) * k for a, b in zip(r0[1:], r1[1:]))
    return rows[-1][1:]


def ring_(c, r, z, n=16, turn_=.5):
    return [V((c.x + r * math.cos((k + turn_) * math.tau / n), c.y + r * math.sin((k + turn_) * math.tau / n), z)) for k in range(n)]


def turned(rows, color, n=16, ends=(None, None), smooth=True, c=DRUM):
    """A round of the engine: rows of (z, radius)."""
    roll([ring_(c, r, z, n) for z, r in rows], color, ends, smooth)


def arc_plate(a0, a1, z0, z1, r, color, t=.02, c=DRUM, n=4, bevel=.012):
    """A curved plate on the drum, from one angle to the other in degrees, 0 to the outside, 90 up."""
    at = lambda a, z, r: V((c.x + r * math.cos(math.radians(a)), c.y + r * math.sin(math.radians(a)), z))
    if z0 < z1:
        z0, z1 = z1, z0
    e = math.degrees(bevel / r) * (1 if a1 > a0 else -1)
    lo, hi = span(a0, a1, n), span(a0 + e, a1 - e, n)
    for i in range(n):
        quad(at(hi[i], z0 - bevel, r + t), at(hi[i + 1], z0 - bevel, r + t), at(hi[i + 1], z1 + bevel, r + t), at(hi[i], z1 + bevel, r + t),
             color, at((hi[i] + hi[i + 1]) / 2, 0, 1) - at(0, 0, 0))
        for z, zz, o in ((z0, z0 - bevel, 1), (z1, z1 + bevel, -1)):
            quad(at(lo[i], z, r), at(lo[i + 1], z, r), at(hi[i + 1], zz, r + t), at(hi[i], zz, r + t), color, (0, 0, o))
    for a, b, s in ((a0, hi[0], -1), (a1, hi[-1], 1)):
        m = math.radians(a + 90)
        quad(at(a, z0, r), at(a, z1, r), at(b, z1 + bevel, r + t), at(b, z0 - bevel, r + t), color,
             V((math.cos(m), math.sin(m), 0)) * s * (1 if a1 > a0 else -1))


# ---- the hull's lines -----------------------------------------------------------------------
# Half of a section, from the top to the belly: (0, T) (A, T) (W, S) (W, C) (B, D) (0, D).
LINES = [   # z, T, A, W, S, C, B, D
    (4.5, 1.14, .11, .22, 1.07, .97, .13, .90), (4.2, 1.23, .18, .34, 1.13, .95, .20, .86), (3.3, 1.45, .25, .55, 1.29, .97, .32, .79),
    (2.4, 1.74, .36, .73, 1.48, .98, .44, .76), (1.6, SILL, .53, .82, 1.58, .98, .52, .75), (.4, SILL, .60, .85, 1.61, .98, .55, .75),
    (-2.0, 1.76, .55, .83, 1.58, 1.0, .55, .78), (-3.6, 1.68, .42, .66, 1.5, 1.12, .4, .95)]
LINES_default = [
    (4.5, 1.11, .14, .22, 1.05, .97, .14, .91), (4.15, 1.23, .22, .36, 1.13, .94, .22, .86), (3.3, 1.46, .32, .56, 1.28, .95, .34, .79),
    (2.4, 1.74, .42, .73, 1.5, .95, .46, .75), *LINES[4:]]
LINES_rivet = [
    (4.45, 1.3, .3, .36, 1.24, .92, .3, .86), (4.2, 1.33, .32, .42, 1.26, .9, .34, .83), (3.3, 1.5, .4, .62, 1.38, .9, .46, .77),
    (2.4, 1.75, .48, .77, 1.58, .92, .56, .74), (1.6, SILL, .55, .83, 1.59, .92, .62, .74), (.4, SILL, .6, .85, 1.61, .92, .62, .74),
    (-2.0, 1.78, .6, .84, 1.64, .94, .62, .76), (-3.6, 1.72, .5, .7, 1.58, 1.02, .5, .88)]
LINES_lumen = [
    (4.5, 1.05, .01, .05, 1.03, .985, .03, .965), (4.44, 1.115, .04, .17, 1.07, .955, .12, .915), (4.25, 1.2, .09, .31, 1.13, .935, .23, .87),
    (3.85, 1.33, .15, .46, 1.22, .92, .34, .815), (3.3, 1.47, .23, .6, 1.33, .92, .43, .775), (2.4, 1.74, .37, .77, 1.56, .93, .54, .745),
    (1.6, SILL, .55, .85, 1.68, .93, .58, .74), (.4, SILL, .6, .86, 1.7, .93, .6, .74), (-1.0, 1.79, .58, .85, 1.68, .94, .58, .75),
    (-2.2, 1.76, .5, .78, 1.63, .98, .52, .78), (-3.0, 1.71, .4, .66, 1.56, 1.06, .42, .85), (-3.6, 1.62, .28, .46, 1.48, 1.18, .3, .98)]


def eased(rows, n=5):
    """The rows of a table on one curve, `n` pieces between two of them."""
    out = []
    for i in range(len(rows) - 1):
        a, b, c, d = (rows[max(0, min(len(rows) - 1, j))] for j in (i - 1, i, i + 1, i + 2))
        h = b[0] - c[0]
        for k in range(n):
            t = k / n
            f = ((1 + 2 * t) * (1 - t) ** 2, t * (1 - t) ** 2, t * t * (3 - 2 * t), t * t * (t - 1))
            row = [b[0] - h * t]
            for q in range(1, len(b)):
                m0, m1 = (0 if (y - x) * (w - y) <= 0 else (w - x) / (u - v) for x, y, w, u, v in ((a[q], b[q], c[q], a[0], c[0]), (b[q], c[q], d[q], b[0], d[0])))
                row.append(f[0] * b[q] + f[1] * h * m0 + f[2] * c[q] + f[3] * h * m1)
            out.append(tuple(row))
    return out + [rows[-1]]


LINES = globals().get('LINES_' + MAKER, LINES)
if MAKER == 'lumen':
    LINES = eased(LINES)


def section(z):
    t, a, w, s, c, b, d = table(LINES, z)
    return [V((0, t, z)), V((a, t, z)), V((w, s, z)), V((w, c, z)), V((b, d, z)), V((0, d, z))]


def heart(z):
    """The middle of a section: what looks away from it looks out."""
    s = section(z)
    return V((0, (s[2].y + s[3].y) / 2, z))


def hull(z, k, h=0.):
    """A point of the hull: k from 0 (the top) over 1, 2, 3, 4 (the corners) to 5 (the belly)."""
    s = section(z)
    if MAKER == 'lumen' and k > 1:      # one curve from the sill to the belly, the corners pull it
        a, b = s[2].lerp(s[3], .5), s[3].lerp(s[4], .5)
        t = (k - 1) * .75
        i = min(2, int(t))
        t -= i
        p, q, e = ((s[1], s[2], a), (a, s[3], b), (b, s[4], s[5]))[i]
        p = p.lerp(q, t).lerp(q.lerp(e, t), t)
        if h:
            d = .03
            n = (hull(z + d, k) - hull(z - d, k)).cross(hull(z, min(5, k + d)) - hull(z, max(1, k - d)))
            p = p + (n if n.dot(p - heart(z)) > 0 else -n).normalized() * h
        return p
    i = min(4, int(k))
    p = s[i].lerp(s[i + 1], k - i)
    if h:
        q = section(z - .05)
        d = (s[i + 1] - s[i]).normalized()
        n = d.cross(q[i] - s[i])
        n = n if n.dot(p - heart(z)) > 0 else -n
        p = p + n.normalized() * h
    return p


def panel_(pts, color, t=.035, lift=0., bevel=.014, inset=.008):
    """A plate on one facet of the hull, its corners as (z, k)."""
    p = [hull(*q) for q in pts]
    m = sum(p, V()) / len(p)
    plate(p, color, t, m - heart(m.z), bevel, inset, lift)
    return normal_of(p, m - heart(m.z))


# The hole for the cockpit is the foot of the canopy.
def foot_x(z):
    """Half the width of the canopy at its foot."""
    if z < .8:
        return .57 - .045 * ((.8 - max(0, z)) / .8) ** 2
    return .57 * max(0, 1 - ((z - .8) / 1.6) ** 2.4) ** .556


def tall(z):
    if z < .6:
        return .66 - .045 * ((.6 - z) / .6) ** 2
    return .66 * max(0, 1 - ((z - .6) / 1.8) ** 2.2) ** .588


ROUND = 2.2
def foot_x_rivet(z):
    """Wide to the front: its windscreen is flat."""
    return .57 - .045 * ((.8 - max(0, z)) / .8) ** 2 if z < .8 else .57 - .03 * (z - .8) if z < 1.6 else .546 - .3 * (z - 1.6)


def tall_rivet(z):
    return .63 + .03 * min(1, z / .7) if z < 1.6 else .66 * (2.4 - z) / .8


CUT = {     # a canopy of flat panes: angle, share of the width, share of the height
    'default': [(0, 1, 0), (36, .9, .58), (66, .5, .95), (90, 0, 1)],
    'rivet': [(0, 1, 0), (42, .86, .8), (62, .6, 1), (90, 0, 1)]}.get(MAKER)


def dome(z, a, h=0.):
    """A point of the canopy: a from 0 at its foot on the left over 90, the top, to 180."""
    w, t, y = part('foot_x')(z), part('tall')(z), table(LINES, z)[0]
    if CUT:
        b = min(a, 180 - a)
        (a0, x0, y0), (a1, x1, y1) = next((p, q) for p, q in zip(CUT, CUT[1:]) if b <= q[0])
        k = (b - a0) / (a1 - a0)
        p = V((w * (x0 + (x1 - x0) * k) * (1 if a <= 90 else -1), y + t * (y0 + (y1 - y0) * k), z))
    else:
        r = math.radians(a)
        f = lambda c: math.copysign(abs(c) ** (2 / ROUND), c)
        p = V((w * f(math.cos(r)), y + t * f(math.sin(r)), z))
    if h:
        p += dome_out(z, a) * h
    return p


def dome_out(z, a):
    z = min(2.36, max(.02, z))
    e, g = .015, 1.5
    a = min(180 - g, max(g, a))
    n = (dome(z + e, a) - dome(z - e, a)).cross(dome(z, a + g) - dome(z, a - g))
    n = n if n.dot(dome(z, a) - V((0, 1.75, 1.0))) > 0 else -n
    return n.normalized()


DOME_Z = [0, .3, .65, 1.0, 1.35, 1.65, 1.9, 2.1, 2.24, 2.33, 2.38, 2.4]


def stud(p, out, r):
    """A bolt with its head in scale: the shuttle's stand too tall on a small ship."""
    bigbolt(p, out, r, h=r / .085)


def belly(front, back):
    """Boards under the hull, behind the nose leg and round the vent."""
    with side():
        for z0, z1, k0, c in ((2.1, 1.72, 4.12, front), (1.0, .02, 4.12, front), (-.06, -1.1, 4.12, back), (-1.18, -2.3, 4.12, back)):
            n = panel_([(z0, k0), (z0, 4.9), (z1, 4.9), (z1, k0)], c, .014)
            bolts([hull(z, k, .014) for z in (z0 - .07, z1 + .07) for k in (4.2, 4.82)], n, .013, steel, .006)
        panel_([(1.64, 4.12), (1.64, 4.3), (1.08, 4.3), (1.08, 4.12)], back, .014)


def body():
    """The dark body under the plates, open where the cockpit, the nose leg and a vent are."""
    zs = sorted({r[0] for r in LINES} | set(DOME_Z) | {WELL_N[0], WELL_N[1]}, reverse=True)
    paint = [coal, graphite, graphite, coal, pitch]
    with side():
        for z0, z1 in zip(zs, zs[1:]):
            s0, s1 = section(z0), section(z1)
            for i in range(5):
                a, b, c, d = s0[i], s0[i + 1], s1[i + 1], s1[i]
                m = (a + b + c + d) / 4
                if i == 0 and z1 >= 0 and z0 <= 2.4:
                    a, d = V((part('foot_x')(z0), a.y, z0)), V((part('foot_x')(z1), d.y, z1))
                if i == 4 and z0 <= WELL_N[0] and z1 >= WELL_N[1]:
                    b, c = V((WELL_W, b.y, z0)), V((WELL_W, c.y, z1))
                pts = [p for j, p in enumerate((a, b, c, d)) if (p - (a, b, c, d)[j - 1]).length > 1e-4]
                if len(pts) > 2:
                    add(flat(pts, m - heart(m.z))[0], [tuple(range(len(pts)))], paint[i])
        for z, o in ((zs[0], 1), (zs[-1], -1)):
            s = section(z)
            add(flat(s, (0, 0, o))[0], [tuple(range(6))], graphite)


WELL_N = (3.8, 2.24)        # the nose leg folds away between these
WELL_W, WELL_T = .235, 1.12


def nose_well():
    z0, z1 = WELL_N
    y = lambda z: table(LINES, z)[6]
    zs = sorted({z0, z1} | {r[0] for r in LINES if z1 < r[0] < z0})
    with side():
        for a, b in zip(zs, zs[1:]):
            quad((WELL_W, y(a), a), (WELL_W, y(b), b), (WELL_W, WELL_T, b), (WELL_W, WELL_T, a), pitch, (-1, 0, 0))
    quad((-WELL_W, WELL_T, z0), (WELL_W, WELL_T, z0), (WELL_W, WELL_T, z1), (-WELL_W, WELL_T, z1), pitch, (0, -1, 0))
    for z, o in ((z0, -1), (z1, 1)):
        quad((-WELL_W, y(z), z), (WELL_W, y(z), z), (WELL_W, WELL_T, z), (-WELL_W, WELL_T, z), pitch, (0, 0, o))
    with side():
        bar([V((WELL_W + .02, y(z) - .004, z)) for z in (z0 + .02, *reversed(zs[1:-1]), z1 - .02)], (0, -1, 0), .05, coal, .02, .0)


def vent(at, w, l, frame=graphite):
    """A lift vent in a belly that looks down: slats over a glowing bed."""
    x, y, z = at
    rim([(x - w / 2, y, z - l / 2), (x + w / 2, y, z - l / 2), (x + w / 2, y, z + l / 2), (x - w / 2, y, z + l / 2)], .035, frame, .035, (0, -1, 0), .01, floor=pitch)
    n = 5
    for k in range(n):
        cube((x, y - .015, z - l / 2 + .035 + (l - .07) * (k + .5) / n), (w - .07, .014, .05), coal, 0, turn('X', 35))
    lamp([(x - w * .3, y - .006, z - .012), (x + w * .3, y - .006, z - .012), (x + w * .3, y - .006, z + .012), (x - w * .3, y - .006, z + .012)], cyan, (0, -1, 0), None, 0, .004)


LIFTS = [V((0, .73, 1.35)), V((1.2, .88, -3.08)), V((-1.2, .88, -3.08))]


# ---- Switchback: the approved picture -------------------------------------------------------

def nose():
    """A long wedge in bone and red over a dark keel, a slit of light on each cheek."""
    with side():
        # The top: bone at the tip, red behind it, a bone frame before the glass.
        panel_([(4.47, 0), (4.47, .96), (3.62, .96), (3.62, 0)], cream, .03)
        panel_([(4.44, 1.05), (4.44, 1.95), (3.98, 1.95), (3.74, 1.05)], cream, .03)
        panel_([(3.7, 1.05), (3.93, 1.95), (2.98, 1.95), (2.86, 1.05)], red, .03)
        panel_([(3.58, .32), (3.58, .96), (2.62, .96), (2.62, .42)], red, .03)
        panel_([(3.58, 0), (3.58, .26), (2.62, .36), (2.62, 0)], coal, .012)
        panel_([(2.82, 1.05), (2.94, 1.95), (2.5, 1.95), (2.3, 1.05)], cream, .035)
        # The cheek over the keel: bone, then red, then bone again.
        n = panel_([(4.46, 2.06), (4.46, 2.8), (3.86, 2.8), (3.7, 2.06)], cream, .03)
        lamp([hull(z, k) for z, k in ((4.34, 2.5), (4.34, 2.72), (3.93, 2.72), (3.93, 2.5))], cyan, n, coal, .016, .02, .03)
        panel_([(3.66, 2.06), (3.82, 2.8), (3.0, 2.8), (2.98, 2.06)], red, .03)
        bolts([hull(z, k, .03) for z, k in ((3.62, 2.2), (3.72, 2.68), (3.08, 2.2), (3.08, 2.68))], n, .016, redder, .008)
        panel_([(4.4, 3.1), (4.4, 3.9), (3.9, 3.9), (3.9, 3.1)], graphite, .02)
        panel_([(3.8, 3.1), (3.8, 3.9), (2.3, 3.9), (2.3, 3.1)], graphite, .03)
    for z in (3.42, 3.22, 3.02, 2.82):      # slats between the red
        cube(hull(z, 0) + V((0, .02, 0)), (.13, .02, .07), pitch, 0, turn('X', 16))
    grip(hull(3.72, .75, .03), hull(3.72, -.0, .03) - V((.12, 0, 0)), (0, 1, .2), .045, .014)
    cube((0, .96, 4.5), (.2, .06, .04), coal)
    # The canards.
    with side():
        fin_plate([(.5, 2.98), (.5, 2.02), (1.42, 1.92), (1.5, 1.98), (1.5, 2.2)], lambda x: 1.17 - .05 * (x - .5), lambda x: .10 - .04 * (x - .5), cream)
        plate([(x, 1.17 - .05 * (x - .5) + .048 - .02 * (x - .5), z) for x, z in ((.74, 2.7), (.74, 2.12), (1.3, 2.06), (1.3, 2.32))], red, .012, (0, 1, 0), .006)
        lamp([(1.504, 1.105, 1.99), (1.504, 1.105, 2.19), (1.504, 1.135, 2.19), (1.504, 1.135, 1.99)], cyan, X, coal, .006, .006)
        cube((.66, 1.17, 2.5), (.16, .15, .86), graphite, .03)


def fin_plate(outline, y, thick, color, rim_=None, edge=.05):
    """A wing's body on a convex outline of (x, z): its middle at y(x), thick(x) through, the edge thinned."""
    m = len(outline)
    c = V((sum(x for x, _ in outline) / m, 0, sum(z for _, z in outline) / m))
    at = lambda q, k, h: (lambda x, z: V((x, y(x) + h * thick(x) / 2, z)))(q[0] + (c.x - q[0]) * k, q[1] + (c.z - q[1]) * k)
    size = min((V((x, 0, z)) - c).length for x, z in outline)
    k = min(.4, edge / size)
    loops = [[at(q, k, -1) for q in outline], [at(q, 0, -.36) for q in outline], [at(q, 0, .36) for q in outline], [at(q, k, 1) for q in outline]]
    for l0, l1 in zip(loops, loops[1:]):
        for i in range(m):
            j = (i + 1) % m
            mid = (l0[i] + l0[j] + l1[i] + l1[j]) / 4
            d = V(((mid.x - c.x), 0, mid.z - c.z)).normalized() + V((0, 1.2 * (1 if l1 is loops[3] else -1 if l0 is loops[0] else 0), 0))
            quad(l0[i], l0[j], l1[j], l1[i], rim_ or color, d)
    add(flat(loops[0], (0, -1, 0))[0], [tuple(range(m))], color)
    add(flat(loops[3], (0, 1, 0))[0], [tuple(range(m))], color)


# The wing: an inner panel and a tip that droops.
WING = [(.78, -.35), (1.5, -.95), (2.65, -2.2), (3.785, -3.3), (3.785, -4.12), (2.65, -3.75), (1.5, -3.5), (.78, -3.5)]
WING_default = [(.78, -.55), (1.5, -1.0), (2.65, -1.95), (3.785, -2.95), (3.785, -3.6), (2.65, -3.72), (1.5, -3.6), (.78, -3.6)]
WING_rivet = [(.78, -.75), (1.5, -.95), (2.65, -1.75), (3.7, -2.6), (3.7, -3.95), (2.65, -3.7), (1.5, -3.45), (.78, -3.45)]
_x = [.78, 1.2, 1.7, 2.2, 2.65, 3.05, 3.4, 3.65, 3.785]
WING_lumen = [(x, -.42 - 2.95 * ((x - .78) / 3.005) ** 1.45) for x in _x] + [(x, -3.42 - .62 * math.sin(math.pi / 2 * ((x - .78) / 3.005) ** 1.3)) for x in _x[::-1]]
WING = globals().get('WING_' + MAKER, WING)
BREAK = 2.65


def wing_y(x):
    if MAKER == 'lumen':        # one curve, down to the tip
        t = (x - .78) / 3.005
        return 1.37 - .1 * t - .36 * t ** 3
    return 1.37 - .075 * (x - .78) if x < BREAK else 1.37 - .075 * (BREAK - .78) - .29 * (x - BREAK)


def wing_t(x):
    return .2 - .035 * (x - .78) if x < BREAK else .2 - .035 * (BREAK - .78) - .035 * (x - BREAK)


def on_wing(x, z, h=0., low=False):
    t = wing_t(x) / 2
    return V((x, wing_y(x) + (-t - h if low else t + h), z))


def wing_body(outline, color):
    """Both halves of a wing in one skin: `outline` as WING, its first and last corners at the body."""
    n = len(outline) // 2
    lead, trail = outline[:n], outline[n:][::-1]
    e = .07
    rows = []
    for (x, z), (xx, zz) in zip(lead, trail):
        t = wing_t(x) / 2
        y = wing_y(x)
        s = lambda k, h: V((x, y + h * t, z + (zz - z) * k))
        d = e / abs(zz - z)
        rows.append([s(0, .3), s(d * 1.6, 1), s(1 - d, 1), s(1, .3), s(1, -.3), s(1 - d, -1), s(d * 1.6, -1), s(0, -.3)])
    for r0, r1 in zip(rows, rows[1:]):
        mid = sum(r0 + r1, V()) / 16
        for i in range(8):
            j = (i + 1) % 8
            quad(r0[i], r0[j], r1[j], r1[i], color, (r0[i] + r0[j] + r1[j] + r1[i]) / 4 - mid)
    add(flat(rows[-1], X)[0], [tuple(range(8))], color)
    return rows


def wing_plate(pts, color, t=.022, lift=0., low=False, bevel=.01):
    plate([on_wing(x, z, 0, low) for x, z in pts], color, t, (0, -1 if low else 1, 0), bevel, .006, lift)


def edge_lamp(x0, x1, w=.028, back=.0, color=None):
    """A slit of light in the leading edge between two x."""
    def lead(x):
        for (a, z), (b, y) in zip(WING, WING[1:]):
            if a <= x <= b:
                return V((x, wing_y(x), z + (y - z) * (x - a) / (b - a)))
    a, b = lead(x0), lead(x1)
    n = (b - a).cross(UP)
    n = n if n.z > 0 else -n
    n.normalize()
    lamp([a - UP * w, b - UP * w, b + UP * w, a + UP * w], color or cyan, n, coal, .012, .02, .004)


def wing():
    """Bone along the edges, red between, a well of slats in the middle."""
    wing_body(WING, cream)
    wing_plate([(1.0, -.95), (1.62, -1.5), (1.62, -1.95), (1.0, -1.95)], graphite)
    wing_plate([(1.72, -1.62), (2.52, -2.42), (2.52, -3.52), (1.72, -3.32)], red, .024)
    wing_plate([(1.86, -2.2), (2.24, -2.6), (2.24, -3.28), (1.86, -3.18)], coal, .012, .024)
    for k in range(5):
        z = -2.62 - .125 * k
        wing_plate([(1.92, z), (2.18, z - .02), (2.18, z - .07), (1.92, z - .05)], pitch, .008, .036, bevel=.003)
    wing_plate([(2.78, -2.62), (3.42, -3.24), (3.42, -3.72), (2.78, -3.55)], red, .02)
    wing_plate([(3.48, -3.3), (3.72, -3.5), (3.72, -3.92), (3.48, -3.82)], redder, .02)
    cube(on_wing(2.38, -2.9, .035), (.09, .03, .12), handle, .01)
    wing_plate([(1.75, -3.44), (2.5, -3.62), (2.5, -3.7), (1.75, -3.5)], coal, .03)
    bolts([on_wing(x, z, .024) for x, z in ((1.8, -1.86), (2.45, -2.5), (2.45, -3.42), (1.8, -3.24))] + [on_wing(x, z, .02) for x, z in ((2.86, -2.8), (3.36, -3.3), (2.86, -3.5))], UP, .017, redder, .008)
    # Underneath: grey, with a red board to be known by from below.
    wing_plate([(1.62, -1.45), (2.52, -2.4), (2.52, -3.5), (1.62, -3.3)], graphite, .02, low=True)
    wing_plate([(2.8, -2.66), (3.62, -3.4), (3.62, -3.78), (2.8, -3.55)], red, .02, low=True)
    edge_lamp(1.95, 2.35)
    edge_lamp(3.3, 3.7)
    lamp([on_wing(3.785, z) + V((.0, -.045 + y, 0)) for z, y in ((-3.45, -.013), (-3.95, -.013), (-3.95, .013), (-3.45, .013))], ember, X, coal, .008, .01)


def sponson():
    """Under the wing's root: the main leg folds into it, a lift vent behind."""
    y0, y1 = .9, 1.3
    x0, x1 = .78, 1.58
    z0, z1 = -.82, -3.42
    wx0, wx1, wz0, wz1 = .95, 1.47, -.97, -2.66
    quad((x1, y0 + .1, z0 - .12), (x1, y1, z0 - .12), (x1, y1, z1 + .1), (x1, y0 + .1, z1 + .1), graphite, X)
    quad((x1 - .1, y0, z0 - .12), (x1, y0 + .1, z0 - .12), (x1, y0 + .1, z1 + .1), (x1 - .1, y0, z1 + .1), graphite, (1, -1, 0))
    add(flat([(x0, y0 + .12, z0), (x0, y1, z0), (x1, y1, z0 - .12), (x1, y0 + .1, z0 - .12), (x1 - .1, y0, z0 - .12), (x0, y0, z0 - .12)], (0, -.2, 1))[0], [(0, 1, 2, 3, 4, 5)], graphite)
    add(flat([(x0, y1, z1), (x1, y1, z1 + .1), (x1, y0 + .1, z1 + .1), (x1 - .1, y0, z1 + .1), (x0, y0, z1 + .1)], (0, 0, -1))[0], [(0, 1, 2, 3, 4)], graphite)
    b = lambda xa, xb, za, zb: quad((xa, y0, za), (xb, y0, za), (xb, y0, zb), (xa, y0, zb), graphite, (0, -1, 0))
    b(x0, x1 - .1, z0 - .12, wz0), b(x0, x1 - .1, wz1, z1 + .1), b(x0, wx0, wz0, wz1), b(wx1, x1 - .1, wz0, wz1)
    t = 1.25
    quad((wx0, y0, wz0), (wx0, y0, wz1), (wx0, t, wz1), (wx0, t, wz0), pitch, X)
    quad((wx1, y0, wz0), (wx1, y0, wz1), (wx1, t, wz1), (wx1, t, wz0), pitch, -X)
    quad((wx0, y0, wz0), (wx1, y0, wz0), (wx1, t, wz0), (wx0, t, wz0), pitch, -Z)
    quad((wx0, y0, wz1), (wx1, y0, wz1), (wx1, t, wz1), (wx0, t, wz1), pitch, Z)
    quad((wx0, t, wz0), (wx1, t, wz0), (wx1, t, wz1), (wx0, t, wz1), pitch, (0, -1, 0))
    plate([(x1, y0 + .14, -1.1), (x1, y1 - .06, -1.1), (x1, y1 - .06, -3.2), (x1, y0 + .14, -3.2)], coal, .02, X, .01)
    for k in range(4):
        cube((x1 + .02, y0 + .2 + .055 * k, -2.95), (.02, .022, .42), pitch)
    lamp([(x1, y0 + .2, -1.35), (x1, y0 + .2, -1.75), (x1, y0 + .26, -1.75), (x1, y0 + .26, -1.35)], amber, X, None, 0, .006, .02)
    vent((LIFTS[1].x, y0, LIFTS[1].z), .5, .5)


def flanks():
    """The red board with the mark, bone frames round it, and the bay the ladder hangs in."""
    belly(graphite, graphite)
    # Behind the ladder.
    n = panel_([(.56, 2.05), (.56, 2.86), (-.3, 2.86), (-.62, 2.3), (-.62, 2.05)], red, .045)
    m = V((.85, 1.33, .06)) + X * .046
    mountain(m, Z, UP, .27, X)
    bolts([V((.846, 0, 0)) + V((.046, y, z)) for z, y in ((.5, 1.54), (.5, 1.12), (-.24, 1.12), (-.5, 1.5))], X, .02, redder, .01)
    panel_([(.56, 3.06), (.56, 3.9), (-.75, 3.9), (-.75, 3.06)], graphite, .03)
    bar([hull(z, k, .02) for z, k in ((.6, 2.94), (-.34, 2.94), (-.7, 2.3), (-1.4, 2.25))], X, .07, cream, .03, .02)
    # The bay.
    panel_([(1.2, 2.04), (1.2, 2.96), (.62, 2.96), (.62, 2.04)], coal, .012)
    for z in (1.24, .59):
        bar([hull(z, 2.0, .005), hull(z, 3.0, .005)], X, .05, graphite, .03, .02)
    # Ahead of it: red under a bone sill that runs on from the nose.
    panel_([(2.44, 2.06), (2.44, 2.9), (1.3, 2.9), (1.3, 2.06)], red, .035)
    bolts([hull(z, k, .035) for z, k in ((2.36, 2.2), (2.36, 2.78), (1.38, 2.2), (1.38, 2.78))], X, .018, redder, .01)
    panel_([(2.44, 3.06), (2.44, 3.9), (1.22, 3.9), (1.22, 3.06)], graphite, .03)
    for a, b in ((2.26, 1.28), (1.22, .06)):
        panel_([(a, 1.04), (a, 1.96), (b, 1.96), (b, 1.04)], cream, .035)
    for z in (1.18, .62):
        cube(hull(z, 1.96, .03), (.07, .09, .06), coal, .01)
    grip(hull(.5, 1.5, .035), hull(.16, 1.5, .035), (.6, .8, 0), .06, .017)
    grip(hull(1.62, 1.5, .035), hull(1.3, 1.5, .035), (.6, .8, 0), .06, .017)
    # Behind the wing's root: bone into the tail.
    panel_([(-1.45, 2.05), (-1.45, 2.5), (-3.5, 2.5), (-3.5, 2.05)], coal, .03)
    panel_([(-.7, 1.06), (-.7, 1.9), (-2.2, 1.9), (-2.2, 1.06)], coal, .02)


SPINE = [(-.06, 2.37, .4), (-2.45, 2.08, .32)]      # z, height and half width of the spine's upper edge


def spine_at(z, k=1., y=None):
    (z0, y0, x0), (z1, y1, x1) = SPINE
    t = (z - z0) / (z1 - z0)
    return V(((x0 + (x1 - x0) * t) * k, (y0 + (y1 - y0) * t) if y is None else y, z))


def hoop(z, w, color, hi=.03, lo=.05, grow=.012, ks=None):
    """An arch behind the glass, in the canopy's own section."""
    ks = ks or [0, 14, 30, 48, 68, 90, 112, 132, 150, 166, 180]
    pts, outs = [], []
    for a in ks:
        p = dome(.02, a)
        pts.append(V((p.x, p.y, z)) + V((p.x, p.y - 1.9, 0)).normalized() * grow)
        outs.append(V((p.x * 1.3, p.y - 1.9, 0)) if 0 < a < 180 else V((p.x, 0, 0)))
    bar(pts, outs, w, color, hi, lo)


def spine():
    """An open truss behind the glass, a dark core with pipes inside it."""
    hoop(-.11, .16, cream)
    lo = lambda z: hull(z, 1.55, .02)
    n = V((1, .45, 0))
    zs = [-.12, -.95, -1.75, -2.45]
    with side():
        a, b = spine_at(-.1), spine_at(-2.45)
        beam(a, b, .2, .12, cream, (1, .9, 0))
        beam(lo(-.1), lo(-2.5), .2, .1, cream, (.8, .6, 0))
        for p, q in ((spine_at(-.14), lo(-.85)), (spine_at(-1.05), lo(-.8)), (spine_at(-1.1), lo(-1.8)), (spine_at(-2.0), lo(-1.75)), (spine_at(-2.4), lo(-2.42))):
            beam(p, q, .15, .09, cream, n)
        for p in (lo(-.83), lo(-1.78), spine_at(-1.07), spine_at(-2.0)):
            o = V((1, .55, 0)).normalized()
            bolts([p + o * .05 + V((0, 0, z)) for z in (-.09, 0, .09)], o, .017, graphite, .01)
        # To the hub of the engine.
        beam(spine_at(-1.55) + V((.02, -.05, 0)), V((1.24, 1.92, -2.2)), .15, .13, cream, (.3, 1, .3))
        beam(lo(-1.9), V((1.24, 1.8, -2.24)), .12, .12, graphite, (.3, 1, .3))
        # Pipes along the core.
        tube([(.36, 1.92, -.2), (.36, 1.92, -1.0), (.36, 1.84, -1.2), (.36, 1.84, -2.5)], .03, handle, 8, True)
        tube([(.37, 2.03, -.2), (.34, 2.0, -2.4)], .022, steel, 8, True)
        quad((.31, 1.72, -.05), (.31, 2.3, -.05), (.27, 2.02, -2.5), (.27, 1.72, -2.5), pitch, X)
        for z in (-.45, -.75, -1.3, -1.6, -2.15):
            cube((.315, 1.98 - .06 * -z * .3, z), (.05, .34, .05), coal)
    quad((-.31, 2.3, -.05), (.31, 2.3, -.05), (.27, 2.02, -2.5), (-.27, 2.02, -2.5), coal, UP)
    top = lambda x, z, h=0.: spine_at(z, 0) + V((x, .02 + h, 0))
    plate([top(-.26, -.24), top(.26, -.24), top(.24, -.95), top(-.24, -.95)], graphite, .05, UP, .015, 0, -.05)
    plate([top(-.24, -1.02), top(.24, -1.02), top(.22, -1.72), top(-.22, -1.72)], coal, .04, UP, .015, 0, -.05)
    plate([top(-.22, -1.8), top(.22, -1.8), top(.21, -2.42), top(-.21, -2.42)], graphite, .05, UP, .015, 0, -.05)
    for k in range(5):
        cube(top(0, -1.12 - .11 * k, .0), (.36, .02, .05), pitch, 0, turn('X', 8))
    cube(top(0, -.98, .015), (.2, .07, .1), handle, .02)
    cube(top(0, -.98, .055), (.12, .02, .05), coal)
    for z in (-.12, -2.45):
        beam(spine_at(z, -1), spine_at(z), .14, .1, cream, UP)
    # The tail between the engines.
    with side():
        quad((0, 2.1, -2.45), (.34, 2.1, -2.45), (.3, 1.74, -3.55), (0, 1.74, -3.55), graphite, UP)
        quad((.34, 2.1, -2.45), hull(-2.45, 1.6), hull(-3.55, 1.6), (.3, 1.74, -3.55), graphite, (1, .5, 0))
        quad((0, 2.1, -2.45), (.34, 2.1, -2.45), (.4, 1.7, -2.45), (0, 1.7, -2.45), coal, Z)
    plate([(-.24, 2.06, -2.55), (.24, 2.06, -2.55), (.2, 1.77, -3.42), (-.2, 1.77, -3.42)], red, .05, (0, 1, -.3), .015)
    tail()


def tail():
    """The stern between the drums: a dark frame, slats and a red lamp."""
    z = LINES[-1][0]
    s = section(z)
    pts = s[:5] + [V((-p.x, p.y, p.z)) for p in reversed(s[1:5])]
    pts = [p for i, p in enumerate(pts) if (p - pts[i - 1]).length > 1e-4]
    rim([p for p in pts if abs(p.x) > 1e-4], .07, graphite, .06, (0, 0, -1), .015, floor=pitch)
    for k in range(5):
        cube((0, 1.12 + .09 * k, z - .03), (.9 - .05 * k, .03, .05), coal, 0, turn('X', 25))
    lamp([(-.24, 1.61, z - .06), (.24, 1.61, z - .06), (.24, 1.65, z - .06), (-.24, 1.65, z - .06)], ember, (0, 0, -1), None, 0, .004)


def engine():
    """A drum in four rounds: a dark bell, an amber clamp, bone shells, a ribbed ring with light in it, and the nozzle."""
    c = DRUM
    turned([(-2.14, .13), (-2.24, .15), (-2.24, .24)], steel, 12)
    turned([(FRONT, .22), (-2.24, .30), (-2.32, .39), (-2.44, .44), (-2.52, .45)], graphite, 18, (graphite, None))
    for k in range(9):
        a = 40 * k + 20
        o = V((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))
        bar([V((c.x, c.y, z)) + o * r for z, r in ((-2.235, .29), (-2.32, .395), (-2.43, .445), (-2.5, .455))], [o * .2 + Z, o + Z, o + Z * .4, o], .05, coal, .022, .02)
    turned([(-2.5, .44), (-2.5, .475), (-2.62, .475), (-2.62, .44)], handle, 18, smooth=False)
    for a in (20, 90, 160):
        o = V((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))
        p = V((c.x, c.y, -2.56)) + o * .485
        cube(p, (.05, .13, .16), handle, .012, turn('Z', a))
        cube(p + o * .025, (.02, .06, .07), coal, 0, turn('Z', a))
    turned([(-2.6, .435), (-3.62, .435)], coal, 18)
    for a0, a1, col in ((-52, 14, cream), (18, 62, cream), (66, 114, cream), (118, 162, cream), (166, 232, cream), (236, 304, graphite)):
        arc_plate(a0, a1, -2.66, -3.2, .435, col, .03)
        arc_plate(a0, a1, -3.23, -3.56, .435, col, .03)
    for a in (40, -20, 140):
        arc_plate(a - 9, a + 9, -2.8, -3.05, .464, coal, .01, n=2)
    turned([(-3.58, .43), (-3.6, .465), (-3.68, .465), (-3.7, .43)], graphite, 18, smooth=False)
    turned([(-3.68, .425), (-4.02, .425)], pitch, 18)
    for k in range(12):
        a = 30 * k + 15
        if k % 3 != 0:
            arc_plate(a - 10, a + 10, -3.72, -3.98, .42, graphite, .035, n=2)
        else:
            o = V((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))
            u = V((-o.y, o.x, 0))
            p = V((c.x, c.y, 0)) + o * .43
            lamp([p + u * s * .028 + Z * z for s, z in ((-1, -3.74), (1, -3.74), (1, -3.96), (-1, -3.96))], cyan, o, coal, .01, .02)
    turned([(-4.0, .43), (-4.02, .47), (-4.2, .475), (-4.22, .455)], graphite, 18, smooth=False)
    turned([(-4.21, .455), (-4.24, .47), (-4.42, .455), (-4.5, .42), (-4.5, .37)], graphite, 18, smooth=False)
    nozzle(.37)
    # What it stands on: a saddle on the wing's root and a shoulder to the body.
    cube((c.x - .02, 1.42, -3.05), (.5, .16, 1.3), graphite, .04)
    cube((.87, 1.72, -2.95), (.22, .3, .95), graphite, .04)


def nozzle(r, deep=-4.18):
    """The mouth behind: a dark funnel, vanes and a ring that glows a little."""
    c = DRUM
    loops = [ring_(c, r, BACK, 18), ring_(c, r * .8, deep, 18)]
    for i in range(18):
        k = (i + 1) % 18
        m = (loops[0][i] + loops[0][k]) / 2
        quad(loops[0][i], loops[0][k], loops[1][k], loops[1][i], pitch, V((c.x - m.x, c.y - m.y, -.2)))
    add(flat(loops[1], (0, 0, -1))[0], [tuple(range(18))], pitch)
    for q in bow(r * .5, r * .62, 0, 360, 14, c.x, c.y):
        add(flat([(a, b, deep - .01) for a, b in q], (0, 0, -1))[0], [(0, 1, 2, 3)], cyan)
    for k in range(6):
        cube(V((c.x, c.y, deep - .06)), (r * 1.62, .022, .09), coal, 0, turn('Z', 30 * k)) if k < 3 else None
    turned([(deep - .02, .1), (deep - .1, .09), (deep - .18, .03)], graphite, 10, (None, graphite))


FIN_ROOT, FIN_UP = V((1.5, 2.27, 0)), V((.4, .917, 0))


def on_fin(k, z, h=0.):
    """k metres up the fin, h to its outside."""
    return FIN_ROOT + FIN_UP * k + V((FIN_UP.y, -FIN_UP.x, 0)) * h + Z * z


def fin_body(rows, color):
    """rows of (height, front, back, half its thickness)."""
    loops = []
    for k, a, b, t in rows:
        e = min(.09, (a - b) / 4)
        loops.append([on_fin(k, a), on_fin(k, a - e, t), on_fin(k, b + e * .6, t), on_fin(k, b), on_fin(k, b + e * .6, -t), on_fin(k, a - e, -t)])
    roll(loops, color, (None, color), False)


def fin():
    """Canted and swept, bone round a red board, a slit of light at its trailing edge."""
    fin_body([(0, -2.75, -3.95, .055), (.775, -3.62, -4.3, .035)], cream)
    cube(on_fin(.0, -3.35), (.2, .1, 1.3), graphite, .03, turn('Z', -23.6))
    for s in (1, -1):
        o = V((FIN_UP.y, -FIN_UP.x, 0)) * s
        h = lambda k: s * (.055 - .025 * k)
        plate([on_fin(k, z, h(k)) for k, z in ((.14, -3.08), (.62, -3.6), (.62, -3.95), (.14, -3.72))], red, .014, o, .006, 0)
        lamp([on_fin(k, z, h(k)) for k, z in ((.4, -3.9), (.4, -4.04), (.46, -4.06), (.46, -3.92))], cyan, o, coal, .012, .014, .0)
        plate([on_fin(k, z, h(k)) for k, z in ((.66, -3.62), (.75, -3.72), (.75, -4.2), (.66, -4.18))], redder, .012, o, .006, 0)


def leg_frame(hip, ankle):
    """Where a leg stands: a map of (across, down, out in front), its length."""
    d = (ankle - hip).normalized()
    if abs(hip.x) < 1e-6:
        n = V((0, d.z, -d.y))
    else:
        n = V((-d.y, d.x, 0)).normalized()
    n = (n - d * n.dot(d)).normalized()
    u = d.cross(n)
    return (lambda a, v, h=0.: hip + u * a + d * v + n * h), (ankle - hip).length, u, d, n


def aligned(u, d, n):
    """The turn that lays a cube's x, y, z along u, d, n."""
    m = Matrix((u, d, n)).transposed()
    return m if m.determinant() > 0 else Matrix((-u, d, n)).transposed()


def leg(hip, ankle):
    """A bright ram between two bone cheeks, a knee brace behind it."""
    at, L, u, d, n = leg_frame(hip, ankle)
    r = aligned(u, d, n)
    tube([at(-.13, 0), at(.13, 0)], .055, coal, 10, True)
    tube([at(0, .02), at(0, L * .5)], .07, graphite, 10, True)
    tube([at(0, L * .46), at(0, L * .52)], .08, handle, 10)
    tube([at(0, L * .5), at(0, L + .01)], .05, steel, 10, True)
    for s in (-1, 1):
        plate([at(s * .085, v, h) for v, h in ((-.05, .06), (-.05, -.07), (.16, -.09), (L * .52, -.055), (L * .52, .06), (.16, .085))], cream, .025, u * s, .008, 0, -.004)
        plate([at(s * .085, v, h) for v, h in ((-.05, .06), (-.05, -.07), (.16, -.09), (L * .52, -.055), (L * .52, .06), (.16, .085))], cream, .012, u * -s, .004, 0, .004)
        bolts([at(s * .106, .06, 0), at(s * .106, L * .44, 0)], u * s, .02, graphite, .012)
        beam(at(s * .06, L * .5, .05), at(s * .06, L * .74, .075), .03, .03, coal, n)
        beam(at(s * .06, L * .74, .075), at(s * .05, L * .97, .045), .03, .03, coal, n)
    cube(at(0, L * .74, .08), (.16, .05, .04), graphite, .01, r)
    cube(at(0, L * .8, -.0), (.11, .05, .11), coal, .01, r)


# ---- the doors of the gear ------------------------------------------------------------------
# Two leaves to a bay, hinged on its long sides. They are drawn shut and stand open at rest, as the gear is down.

NOSE_BAY, SIDE_BAY = (3.79, 2.25), (-.98, -2.65)
LEAVES = {      # hinge x, seam x, how far it opens; .0 is the left or the outer one
    'door.n.0': (.231, .003, 98, NOSE_BAY), 'door.n.1': (-.231, -.003, 98, NOSE_BAY),
    'door.l.0': (1.465, 1.213, 150, SIDE_BAY), 'door.l.1': (.955, 1.207, 96, SIDE_BAY)}


def belly_y(x, z):
    """How high the skin of the belly is there."""
    if z < 0:
        return .9
    lo, hi = 3.5, 5.
    for _ in range(24):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if hull(z, m).x > abs(x) else (lo, m)
    return hull(z, hi).y


def leaf_hinge(name):
    x, _, _, (z0, z1) = LEAVES[name]
    return V((x, belly_y(x, z0) + .004, z0)), V((x, belly_y(x, z1) + .004, z1))


def swing(name, k):
    """The turn of a leaf about its hinge, k from 0, shut, to 1, open."""
    a, b = leaf_hinge(name)
    x, seam, angle, _ = LEAVES[name]
    axis = (b - a).normalized()
    probe = Matrix.Rotation(.1, 3, axis) @ V((seam - x, 0, 0))
    return axis, angle * k * (1 if probe.y < 0 else -1)


def leaf(name):
    """One leaf: a skin in the line of the belly, a dark back with ribs, hinges, and its maker's face."""
    x0, x1, _, (z0, z1) = LEAVES[name]
    t = .016
    at = lambda k, z, h=0.: V((x0 + (x1 - x0) * k, belly_y(x0 + (x1 - x0) * k, z) - .008 - h, z))
    zs = [z0] + [z for z in sorted({r_[0] for r_ in LINES}, reverse=True) if z1 + .02 < z < z0 - .02] + [z1]
    ks = [0, .33, .66, 1]
    side_ = V((x1 - x0, 0, 0))
    face, rear = graphite if MAKER == 'rivet' else cream, graphite       # Lumen's change with its other shared parts
    for a, b in zip(zs, zs[1:]):
        for j, k in zip(ks, ks[1:]):
            quad(at(j, a), at(k, a), at(k, b), at(j, b), face, -UP)
            quad(at(j, a, -t), at(k, a, -t), at(k, b, -t), at(j, b, -t), rear, UP)
        for k, o in ((0, -side_), (1, side_)):
            quad(at(k, a), at(k, b), at(k, b, -t), at(k, a, -t), coal, o)
    for z, o in ((z0, Z), (z1, -Z)):
        for j, k in zip(ks, ks[1:]):
            quad(at(j, z), at(k, z), at(k, z, -t), at(j, z, -t), coal, o)
    n = 7
    for i in range(n):
        z = z0 + (z1 - z0) * (i + .5) / n
        cube(at(.5, z, -t - .003), (abs(x1 - x0) * .8, .008, .03), coal, .002)
    for i in (.12, .5, .88):
        z = z0 + (z1 - z0) * i
        cube(at(.05, z, -t - .001), (.04, .006, .09), steel, .002)       # thin: the shoe goes by a centimetre away

    def board(k0, k1, a, b, color, h=.006, cut=0., lift=0.):
        """A board on it from share k0 to k1, z a to b; `cut` takes its corners at the seam."""
        w = cut / abs(x1 - x0)
        pts = [(k0, a), (k1 - w, a), (k1, a - cut), (k1, b + cut), (k1 - w, b), (k0, b)] if cut else [(k0, a), (k1, a), (k1, b), (k0, b)]
        plate([at(k, z) for k, z in pts], color, h, -UP, .004, .003, lift)
    part('leaf_face')(at, board, z0, z1)


def halves(z0, z1):
    """The two flat stretches of a leaf: the nose's belly has a bend at z 3.3."""
    m = 3.3 if z0 > 0 else (z0 + z1) / 2
    return (z0 - .05, m + .03), (m - .03, z1 + .05)


def leaf_face(at, board, z0, z1):
    """Bone with a red board to a stretch, an amber catch at the seam."""
    for a, b in halves(z0, z1):
        board(.16, .84, a, b, red, cut=.05)
        bolts([at(k, z, .006) for k, z in ((.25, a - .05), (.25, b + .05), (.72, (a + b) / 2))], -UP, .011, redder, .004)
    board(.8, .97, (z0 + z1) / 2 + .06, (z0 + z1) / 2 - .06, handle, .009)


def leaf_face_default(at, board, z0, z1):
    """Bone, an orange line across, three slats behind it."""
    for a, b in halves(z0, z1):
        board(.1, .93, a, b, cream, cut=.03)
    a, b = halves(z0, z1)[0]
    board(.1, .93, b + .19, b + .09, red, .004, lift=.006)
    a, b = halves(z0, z1)[1]
    for k in range(3):
        board(.25, .75, a - .12 - .07 * k, a - .15 - .07 * k, pitch, .003, lift=.006)
    bolts([at(k, z, .006) for k in (.2, .83) for z in (z0 - .1, z1 + .1)], -UP, .011, graphite, .004)


def leaf_face_rivet(at, board, z0, z1):
    """Ochre plates with a step, held by bolts, on the dark frame."""
    for (a, b), low in zip(halves(z0, z1), (.62, .9)):
        board(.12, low, a, b, red, .008)
        if low < .9:
            board(low - .02, .9, a, (a + b) / 2, red, .008)
        for k, z in ((.22, a - .06), (.22, b + .06), (low - .1, b + .06), (.8, a - .06)):
            stud(at(k, z, .008), -UP, .02)


def leaf_face_lumen(at, board, z0, z1):
    """Smooth and grey: a dark joint round a light panel, a teal line along the seam."""
    for a, b in halves(z0, z1):
        board(.12, .8, a, b, night, .002)
        board(.14, .78, a - .008, b + .008, shell, .004)
    for a, b in halves(z0, z1):
        board(.88, .97, a, b, red, .004)


PAD = (.42, .6)


def pad_outline(k=1.):
    w, l, c = PAD[0] / 2 * k, PAD[1] / 2 * k, .11
    return [(-w + c, -l), (w - c, -l), (w, -l + c), (w, l - c), (w - c, l), (-w + c, l), (-w, l - c), (-w, -l + c)]


def foot(ankle):
    """A wide shoe with amber corners; the ankle's joint stands on it."""
    cx, cz = ankle.x, ankle.z
    o = part('pad_outline')
    ring = lambda k, y: [V((cx + x, y, cz + z)) for x, z in o(k)]
    loops = [ring(.95, 0), ring(1, .015), ring(1, .055), ring(.72, .1)]
    for j, (l0, l1) in enumerate(zip(loops, loops[1:])):
        for i in range(len(l0)):
            k = (i + 1) % len(l0)
            m = (l0[i] + l0[k]) / 2 - V((cx, 0, cz))
            corner = j == 2 and MAKER in ('switchback', 'rivet') and i % 2 == 1
            quad(l0[i], l0[k], l1[k], l1[i], handle if corner else graphite if j == 2 else coal, V((m.x, .2 if j == 2 else 0, m.z)))
    add(flat(loops[-1], UP)[0], [tuple(range(len(loops[0])))], graphite)
    add(flat(loops[0], -UP)[0], [tuple(range(len(loops[0])))], pitch)
    for s in (-1, 1):
        cube((cx + s * .062, .125, cz), (.03, .09, .13), graphite, .008)
    tube([(cx - .08, ankle.y, cz), (cx + .08, ankle.y, cz)], .028, steel, 8, True)


# ---- the canopy -----------------------------------------------------------------------------

def pane_(zs, as_, h=0.):
    """Glass between stations and angles of the dome."""
    rows = [[dome(z, a, h) for a in as_] for z in zs]
    grid(rows, tinted, (0, 1.7), True)
    grid([[dome(z, a, h - .012) for a in as_] for z in zs], glass, (0, 1.7), True)
    for f in list(bm.faces)[-(len(zs) - 1) * (len(as_) - 1):]:      # seen from within
        f.normal_flip()


def along(pts):
    return [dome(*p) for p in pts], [dome_out(*p) for p in pts]


def canopy():
    """One bubble in a dark frame: a bone hoop behind, a rail round its foot, a brace on each side."""
    fan = [0, 12, 26, 42, 58, 74, 90, 106, 122, 138, 154, 168, 180]
    pane_(DOME_Z, fan)
    canopy_foot(graphite)
    p, o = along([(.075, a) for a in fan])
    bar(p, o, .15, graphite, .022, .04, coal)
    with side():
        p, o = along([(z, a) for z, a in ((1.86, 6), (1.6, 17), (1.3, 28), (1.0, 38), (.7, 47), (.4, 55), (.12, 62))])
        bar(p, o, .055, graphite, .02, .03, coal)
        cube(dome(1.0, 38, .024), (.05, .03, .09), handle, .008)
        cube(dome(.62, 3, -.05), (.03, .05, .12), handle, .01)       # what one pulls it down by
    latch()


def canopy_foot(color, w=.07, hi=.02, lo=.04):
    """The rail all round the dome's foot."""
    zs = [.0, .3, .65, 1.0, 1.35, 1.65, 1.9, 2.1, 2.24, 2.33, 2.375]
    half = [dome(z, 0) for z in zs]
    path = half + [V((-p.x, p.y, p.z)) for p in reversed(half)]
    path = [p + V((0, w / 2 + .004, 0)) for p in path]
    outs = []
    for i, p in enumerate(path):
        t = path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]
        n = UP.cross(t)
        outs.append((n if n.dot(p - V((0, p.y, .9))) > 0 else -n).normalized())
    bar(path, outs, w, color, hi, lo, coal)


def latch():
    """At the hinge: two dark knuckles; the pin is the hull's."""
    with side():
        cube(HINGE + V((.2, -.045, .05)), (.09, .14, .1), coal, .012)


STRUT = V((.44, 1.55, -.02)), V((.44, 2.1, .105))        # the ram that holds it up: its foot in the hull, its head on the hoop


# ---- the ladder -----------------------------------------------------------------------------

def ladder_half(x, y0, y1, rungs, up):
    """Two amber rails with bone treads, hanging straight; `up` is where its end hooks on."""
    for s in (-1, 1):
        zz = TOP.z + s * .2
        rail([(x, y0, zz), (x, y1, zz)], .02, handle, 8)
        cube((x, (y0 + y1) / 2, zz), (.03, .1, .046), coal, .006)
    for y in rungs:
        cube((x, y, TOP.z), (.07, .022, .37), cream if MAKER == 'switchback' else graphite, .006)
        for s in (-1, 0, 1):
            cube((x, y + .0135, TOP.z + s * .11), (.052, .006, .07), grit)


def ladder():
    x = TOP.x
    ladder_half(x, KNEE.y + .02, TOP.y, [KNEE.y + d for d in (.17, .4, .63, .86)], 1)
    for s in (-1, 1):
        zz = TOP.z + s * .2
        rail([(x, TOP.y - .02, zz), (x, TOP.y + .15, zz), (x - .02, TOP.y + .19, zz), (x - .07, TOP.y + .2, zz)], .02, handle, 8)
        cube((KNEE.x, KNEE.y, zz + s * .012), (.1, .055, .03), coal, .008)
    tube([(x, TOP.y, TOP.z - .24), (x, TOP.y, TOP.z + .24)], .016, steel, 8, True)


def ladder_low():
    x = 2 * KNEE.x - TOP.x
    L = (V((FOOT.x, 0, 0)) - V((TOP.x, TOP.y, 0))).length - (TOP.y - KNEE.y)
    ladder_half(x, KNEE.y + .03, KNEE.y + L - .05, [KNEE.y + d for d in (.06, .29, .52, .75)], -1)
    for s in (-1, 1):
        cube((x, KNEE.y + L - .049, TOP.z + s * .2), (.07, .06, .075), coal, .012)


# ---- the cockpit ----------------------------------------------------------------------------

def inner(z):
    """Half of the cockpit's section, sill to floor."""
    k = min(1, table(LINES, z)[2] / .85)
    return [V((ledge(min(z, 1.62)).x, SILL - .04, z)), V((.485, 1.5, z)), V((.485, 1.2, z)), V((.42 * k, FLOOR, z)), V((0, FLOOR, z))]


BULK, TOE = .44, 2.06
LEDGE_Z = [1.62, 1.8, 1.95, 2.1, 2.22, 2.3, 2.36, 2.385]


def ledge(z):
    """The inner edge of the flat ring the canopy shuts on."""
    return V((max(0, part('foot_x')(z) - .055), table(LINES, z)[0] + .002, z))


def tub():
    """Floor, walls, the bulkhead behind the seat and the ledge round the opening."""
    zs = [BULK, .65, .85, 1.25, 1.6, 1.85, TOE]
    for f in (lambda v: v,):
        with side():
            for z0, z1 in zip(zs, zs[1:]):
                a, b = inner(z0), inner(z1)
                for i, c in enumerate((wall, wall, coal, coal)):
                    m = (a[i] + a[i + 1] + b[i] + b[i + 1]) / 4
                    quad(a[i], a[i + 1], b[i + 1], b[i], c, V((0, 1.45, m.z)) - m)
            # The ledge between the wall's top and the canopy's foot.
            rim_z = [.0, .3, .65, 1.0, 1.35, *LEDGE_Z]
            for z0, z1 in zip(rim_z, rim_z[1:]):
                w0, w1 = part('foot_x')(z0) + .004, part('foot_x')(z1) + .004
                i0, i1 = ledge(z0), ledge(z1)
                quad((w0, i0.y, z0), (w1, i1.y, z1), i1, i0, coal, UP)
                quad(i0, i1, i1 - UP * .05, i0 - UP * .05, coal, (-1, 0, 0))
    a = inner(BULK)
    pts = a[:4] + [V((-p.x, p.y, p.z)) for p in reversed(a[:4])]
    add(flat(pts, Z)[0], [tuple(range(8))], wall)
    a = inner(TOE)
    pts = a[:4] + [V((-p.x, p.y, p.z)) for p in reversed(a[:4])]
    add(flat(pts, -Z)[0], [tuple(range(8))], pitch)
    # Behind the seat: a shelf with two bottles and a case, a slot for each ram of the canopy, a lamp.
    y = SILL - .005
    quad((-.39, y, BULK), (.39, y, BULK), (.39, y, -.02), (-.39, y, -.02), coal, UP)
    with side():
        quad((.39, y, BULK), (.39, y, -.02), (.39, 1.5, -.02), (.39, 1.5, BULK), pitch, X)
        quad((.39, 1.5, BULK), (.39, 1.5, -.02), (.52, 1.5, -.02), (.52, 1.5, BULK), pitch, UP)
        quad((.52, y, BULK), (.52, y, -.02), (.52, 1.5, -.02), (.52, 1.5, BULK), pitch, -X)
        quad((.39, 1.76, BULK), (.52, 1.76, BULK), (.52, 1.5, BULK), (.39, 1.5, BULK), pitch, -Z)
        quad((.39, y, -.02), (.52, y, -.02), (.52, 1.5, -.02), (.39, 1.5, -.02), pitch, Z)
        for q, z in ((.055, .13), (.055, .26)):
            tube([(.02, y + q + .012, z), (.27, y + q + .012, z)], q, handle if z < .2 else steel, 12, True)
            tube([(.27, y + q + .012, z), (.31, y + q + .012, z)], .02, coal, 8, True)
            cube((.16, y + q + .01, z), (.03, 2 * q + .022, 2 * q + .012), web)
        plate([(x, v, BULK) for x, v in ((.24, 1.05), (.44, 1.2), (.44, 1.68), (.24, 1.68))], rib, .02, Z, .01)
        lamp([(x, v, BULK + .02) for x, v in ((.28, 1.62), (.4, 1.62), (.4, 1.64), (.28, 1.64))], amber, Z, coal, .008, .008)
    add(flat([dome(.0, a, -.03) for a in range(0, 181, 20)], Z)[0], [tuple(range(10))], rib)
    for k in range(4):
        cube((0, 2.06 + .035 * k, .006), (.5 - .05 * k, .014, .01), pitch)
    lamp([(x, v, .002) for x, v in ((-.13, 2.24), (.13, 2.24), (.13, 2.265), (-.13, 2.265))], warm, Z, coal, .01, .012, .002)
    # The floor.
    for k in range(5):
        for s in (-1, 1):
            plate([(s * x, FLOOR, z) for x, z in ((.05, 1.12 + .1 * k), (.26, 1.12 + .1 * k), (.26, 1.2 + .1 * k), (.05, 1.2 + .1 * k))], grit, .01, UP, .004, 0)
    with side():
        lamp([(x, FLOOR, z) for x, z in ((.3, 1.25), (.325, 1.25), (.325, 1.85), (.3, 1.85))], amber, UP, None, 0, .006)
        # The wall: a board with the maker's colour over the consoles, a light under the sill.
        P = lambda z, k, h=0.: (lambda s: s[int(k)].lerp(s[min(4, int(k) + 1)], k - int(k)))(inner(z))
        n = normal_of([P(.5, .1), P(.5, .9), P(1.2, .9), P(1.2, .1)], (-1, .3, 0))
        plate([P(.42, .1), P(.42, .9), P(1.0, .9), P(1.24, .5), P(1.24, .1)], red, .018, n, .008, 0)
        bolts([P(z, k) + n * .018 for z, k in ((.46, .2), (.46, .8), (.97, .8), (1.19, .2))], n, .011, steel, .006)
        emblem(P(.86, .5) + n * .018, UP, .07, n, .012)
        lamp([P(z, k) for z, k in ((1.36, .25), (1.36, .4), (1.5, .4), (1.5, .25))], cyan, n, coal, .012, .014)


def console(s):
    """A box along the wall; its top at 1.5 on the left, a hand lower on the right."""
    y = 1.5 if s > 0 else 1.46
    x0, x1, z0, z1 = .275, .5, .5, 1.5
    pts = [(z0, FLOOR), (z1 - .06, FLOOR), (z1, FLOOR + .12), (z1, y - .05), (z1 - .05, y), (z0, y)]
    add(flat([(s * x0, b, a) for a, b in pts], (-s, 0, 0))[0], [tuple(range(6))], graphite)
    for (a, b), (c, d) in zip(pts[1:], pts[2:]):
        quad((s * x0, b, a), (s * x1, b, a), (s * x1, d, c), (s * x0, d, c), graphite, (0, b + d - 2.5, 1) if d < y else UP)
    quad((s * x0, FLOOR, z0), (s * x1, FLOOR, z0), (s * x1, y, z0), (s * x0, y, z0), graphite, -Z)
    plate([(s * (x0 + .0), b, a) for a, b in ((z0 + .06, 1.06), (z1 - .1, 1.06), (z1 - .07, 1.12), (z1 - .07, 1.36), (z0 + .06, 1.36))], coal, .012, (-s, 0, 0), .005, 0)
    lamp([(s * x0, b, a) for a, b in ((.95, 1.41), (1.36, 1.41), (1.36, 1.425), (.95, 1.425))], amber, (-s, 0, 0), None, 0, .004)
    return y


def consoles():
    y = console(1)
    # The lever's gate: two slots and a scale.
    plate([(.29, y, .78), (.475, y, .78), (.475, y, 1.46), (.29, y, 1.46)], rib, .012, UP, .006, 0)
    plate([(FORE.x - .022, y, FORE.z - .16), (FORE.x + .022, y, FORE.z - .16), (FORE.x + .022, y, FORE.z + .16), (FORE.x - .022, y, FORE.z + .16)], pitch, .003, UP, .001, 0, .0125)
    for k in range(9):
        z = FORE.z - .14 + .035 * k
        ink((FORE.x + .085, y + .0125, z), Z, 1, UP, [[(-.022, -.004), (.022 if k % 4 else .03, -.004), (.022 if k % 4 else .03, .004), (-.022, .004)]], handle if k < 2 else paper, .001)
    for k in range(3):
        cube((.452, y + .022, 1.3 - .1 * k), (.05, .02, .055), coal, .004)
        cube((.452, y + .036, 1.3 - .1 * k), (.026, .02, .03), handle, .004, turn('X', 18))
    for z in (.86, .94):
        tube([(.448, y + .01, z), (.448, y + .035, z)], .02, coal, 10, True)
        tube([(.448, y + .035, z), (.448, y + .05, z)], .014, steel, 10, True)
    for x in (.3, .463):
        for z in (.8, 1.44):
            bolts([(x, y + .012, z)], UP, .008, steel, .004)
    pad((.388, y + .02, .62), (.2, .05, .24), bevel=.018)
    y = console(-1)
    plate([(-.29, y, .96), (-.475, y, .96), (-.475, y, 1.46), (-.29, y, 1.46)], rib, .012, UP, .006, 0)
    for i in range(3):
        for k in range(4):
            c = V((-.312 - .05 * i, y + .02, 1.4 - .055 * k))
            cube(c, (.042, .016, .036), coal, .004)
            if (i + k) % 3 == 0:
                lamp([c + V((a, .0085, b)) for a, b in ((-.012, -.006), (.012, -.006), (.012, .006), (-.012, .006))], (amber, cyan)[k % 2], UP, None, 0, .001)
    cube((-.452, y + .03, 1.18), (.044, .036, .11), coal, .008)
    cube((-.452, y + .056, 1.18), (.03, .03, .075), handle, .008, turn('X', -14))
    for k in range(3):
        tube([(-.32 - .06 * k, y + .01, 1.06), (-.32 - .06 * k, y + .04, 1.06)], .022, coal, 10, True)
        cube((-.32 - .06 * k, y + .047, 1.06), (.008, .016, .036), steel, 0, turn('Y', 35 * k - 30))
    tube([(-.32, y + .01, 1.15), (-.32, y + .045, 1.15)], .009, steel, 6)
    pad((-.388, y + .022, .72), (.2, .055, .42), bevel=.02)


def dash():
    """Three framed instruments under a brow, switches under them, the pane on its posts over it."""
    lean = turn('X', LEAN)
    o, u = lean @ V((0, 0, -1)), lean @ UP
    c = SCREEN - o * .012
    at = lambda x, y, h=0.: c + V((x, 0, 0)) + u * y + o * h
    trim = {'switchback': cream, 'default': cream, 'rivet': red, 'lumen': cream}[MAKER]
    # The body behind the glass, its corners cut, and arms down to the walls.
    face = [(-.5, .06), (-.43, .145), (-.17, .145), (-.12, .165), (.12, .165), (.17, .145), (.43, .145), (.5, .06), (.5, -.09), (.45, -.15), (-.45, -.15), (-.5, -.09)]
    body = [at(x, y, -.012) for x, y in face]
    rear = [p + V((0, -.05 if p.y > SCREEN.y else .04, .1)) for p in body]
    roll([rear, body], graphite, (None, graphite), False)
    # The frames: an octagon for the two outer ones, a ring for the one in the middle.
    e = .024
    for s in (-1, 1):
        cx, w, h = s * .252, .216, PAGE_H
        q = oct2(cx, 0, w + 2 * e, h + 2 * e, .036)
        inner_ = rim([at(x, y, -.012) for x, y in q], e, coal, .036, o, .008)
        bolts([at(cx + a * (w / 2 + .012), b * (h / 2 + .012), .02) for a in (-1, 1) for b in (-1, 1)], o, .007, steel, .003)
    R = .32 * PAGE_W / 2
    n = 32
    circle = lambda r, h: [at(r * math.cos((k + .5) * math.tau / n), r * math.sin((k + .5) * math.tau / n), h) for k in range(n)]
    rings([circle(R + .03, -.012), circle(R + .03, .026), circle(R + .022, .034), circle(R + .006, .034), circle(R + .001, .002)], graphite, smooth=False)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        bolts([at((R + .016) * math.cos(a), (R + .016) * math.sin(a), .034)], o, .006, steel, .003)
    # Guards over two switches, left and right of the round one, above the frames.
    for s in (-1, 1):
        cube(at(s * .142, .118, .012), (.05, .045, .045), coal, .008, lean)
        cube(at(s * .142, .122, .038), (.034, .05, .014), handle, .005, lean)
    # Under them: rockers in two trays.
    for s in (-1, 1):
        q = [at(s * x, y, -.012) for x, y in ((.12, -.146), (.4, -.146), (.37, -.225), (.15, -.225))]
        plate(q, graphite, .02, o, .006, 0)
        for k in range(3 if s > 0 else 2):
            p = at(s * (.19 + .065 * k), -.185, .008)
            cube(p, (.042, .05, .012), coal, .003, lean)
            cube(p + o * .01, (.027, .036, .018), handle, .004, turn('X', LEAN + (12 if k % 2 else -12)))
        lamp([at(s * x, y, .008) for x, y in ((.335, -.195), (.36, -.195), (.36, -.175), (.335, -.175))], (cyan, ember)[s > 0], o, None, 0, .003)
    # The brow, with a light under its lip.
    prof = [(-.55, .02), (-.46, .165), (-.19, .172), (-.13, .195), (.13, .195), (.19, .172), (.46, .165), (.55, .02)]
    outs = []
    pts = [at(x, y, .03) for x, y in prof]
    for i, p in enumerate(pts):
        t = pts[min(i + 1, 7)] - pts[max(i - 1, 0)]
        k = t.cross(o)
        outs.append(k if k.dot(p - at(0, -.1)) > 0 else -k)
    bar(pts, outs, .1, trim, .012, .012, coal, .008)
    lamp([at(x, .177, .02) - u * .0 for x in (-.1, .1)] + [at(x, .177, .004) for x in (.1, -.1)], warm, -u, None, 0, .002)
    # The shelf between the brow and the glass: it ends where the ledge begins.
    hood = [at(x, y, -.0) + u * .012 for x, y in prof[1:7]]
    front = [V((s * x, y, z)) for s, zz in ((-1, LEDGE_Z), (1, LEDGE_Z[::-1])) for x, y, z in [ledge(z) for z in zz]]
    front = [p for i, p in enumerate(front) if not i or (p - front[i - 1]).length > .01]
    m = len(front)
    path = []
    for i in range(m):
        t = i / (m - 1) * 5
        j = min(4, int(t))
        path.append(hood[j].lerp(hood[j + 1], t - j))
    for i in range(m - 1):
        quad(path[i], path[i + 1], front[i + 1], front[i], grit, UP)
    for s in (-1, 1):       # its cheeks, down to the wall
        a = [at(s * .46, .165, .0), at(s * .55, .02, .0), at(s * .5, -.09, .0)]
        b = [ledge(LEDGE_Z[0]) * V((s, 1, 1)), V((s * .53, 1.7, 1.66)), V((s * .56, 1.58, 1.62))]
        for i in range(2):
            quad(a[i], a[i + 1], b[i + 1], b[i], coal, (s * .3, .5, -.6))
    # Padded arms from the dash along the walls.
    with side():
        p = [at(.36, -.155, .035), at(.42, -.145, .035), V((.462, 1.565, 1.42)), V((.468, 1.56, 1.24)), V((.468, 1.56, 1.1))]
        bar(p, [V((-.2, .6, -1)), V((-.4, 1, -.6)), V((-.7, 1, 0)), V((-.7, 1, 0)), V((-.7, 1, 0))], .045, tan, .022, .012, tan, .018)
    # The pane's stand.
    w, h = HUD_W / 2, HUD_H / 2
    p = lambda x, y, z=.004: HUD + V((x, y, z))
    base = at(0, .195, 0).y
    cube((0, base + .012, HUD.z + .05), (.24, .035, .14), graphite, .01, turn('X', 8))
    lamp([(x, base + .031 + .0, HUD.z + .05 + z) for x, z in ((-.07, -.03), (.07, -.03), (.07, .03), (-.07, .03))], ember if MAKER != 'lumen' else cyan, UP, coal, .008, .004)
    for s in (-1, 1):
        if MAKER == 'lumen':
            rail([p(s * .09, base - HUD.y + .02, .04), p(s * .15, -h - .02), p(s * (w + .006), -h + .02), p(s * (w + .006), h * .5)], .006, cream, 8)
        else:
            t = .009 if MAKER == 'rivet' else .006
            cube(p(s * (w + t), 0), (t * 2, HUD_H, .014), graphite, .002)
            beam(p(s * (w + t), -h + .01), p(s * .11, base - HUD.y + .01, .04), .018, .018, graphite, -Z, .004)
            cube(p(s * (w + t), h - .012, .001), (t * 2 + .005, .024, .018), red, .002)
    cube(p(0, -h - .006), (HUD_W + .01, .01, .012), cream if MAKER == 'lumen' else graphite, .002)


def screen():
    lean = turn('X', LEAN)
    o, u = lean @ V((0, 0, -1)), lean @ UP
    at = lambda x, y: SCREEN + V((x, 0, 0)) + u * y
    for s in (-1, 1):
        add(flat([at(x, y) for x, y in oct2(s * .252, 0, .216, PAGE_H, .02)], o)[0], [tuple(range(8))], dark)
    r = .32 * PAGE_W / 2
    add(flat([at(r * math.cos(k * math.tau / 32), r * math.sin(k * math.tau / 32)) for k in range(32)], o)[0], [tuple(range(32))], dark)


def head_up():
    w, h = HUD_W / 2, HUD_H / 2
    add(flat([HUD + V((a * w, b * h, 0)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], (0, 0, -1))[0], [(0, 1, 2, 3)], glass)


def page_uv(layer):
    """One page over the three instruments, one over the pane, as the pilot reads them: +X is left."""
    for f in bm.faces:
        name = nodes[f[owner] - 1][0]
        if name not in ('screen.0', 'hud.0'):
            continue
        up, w, h, c = (turn('X', LEAN) @ UP, PAGE_W, PAGE_H, SCREEN) if name == 'screen.0' else (UP, HUD_W, HUD_H, HUD)
        for l in f.loops:
            d = l.vert.co - c
            l[layer].uv = (.5 - d.x / w, .5 + d.dot(up) / h)


def stalk(at_, y0, y1, r, head):
    """An upright grip with a waist for each finger, from y0 to y1 over its middle."""
    n = 12
    prof = [(y0, r * .98), (y0 + (y1 - y0) * .12, r * 1.04), (y0 + (y1 - y0) * .3, r * .95), (y0 + (y1 - y0) * .5, r * 1.02), (y0 + (y1 - y0) * .72, r * .95), (y0 + (y1 - y0) * .9, r * 1.03), (y1, r)]
    roll([[at_ + V((k_ * .92 * math.cos(k * math.tau / n), y, k_ * 1.08 * math.sin(k * math.tau / n))) for k in range(n)] for y, k_ in prof], head)


def knob(at_, rows, lean):
    """The moulded head of a grip, leaning ahead: rows of (height, width, length, forward). Gives its frame back."""
    m = turn('X', lean)
    at = lambda x, y, z: at_ + m @ V((x, y, z))
    k = {'rivet': 4.2, 'lumen': 2.3}.get(MAKER, 3.)
    c = cream if MAKER == 'lumen' else graphite
    roll([[at(p.x, y, p.y + f) for p in oval(0, 0, w, l, 0, 18, k)] for y, w, l, f in rows], c, (c, c))
    return m, at


def stick():
    """A boot, a shaft, the grip and over it a head with the trigger, a red button and a hat."""
    g = GRIP
    for y, r in ((.0, .05), (.026, .045), (.052, .04), (.078, .034)):
        tube([JOINT + UP * (y - .012), JOINT + UP * (y + .012)], r, web, 14, True)
    tube([JOINT, JOINT + UP * .27], .019, steel if MAKER != 'lumen' else cream, 10, True)
    tube([g + UP * -.115, g + UP * -.1], .03, graphite, 12, True)
    stalk(g, -.102, .062, .02, coal)
    m, at = knob(g + UP * .058, ((0, .036, .046, 0), (.008, .042, .054, .001), (.026, .049, .064, .003), (.05, .053, .068, .005), (.068, .05, .063, .005), (.079, .041, .05, .005), (.086, .024, .028, .005)), 14)
    aft = m @ -Z
    for x, y, r, c, t in ((-.0125, .058, .0085, redder, .009), (.0125, .058, .0095, steel, .006)):
        p = at(x, y, -.0285)
        tube([p - aft * .004, p + aft * .003], r + .003, coal, 12, True)
        tube([p, p + aft * t], r, c, 12, True)
    cube(at(.0125, .058, -.036), (.016, .004, .004), coal, 0, m)        # the hat's ridge
    cube(at(0, .032, -.0295), (.028, .011, .008), handle, .003, m)
    # The trigger, ahead of the first finger.
    cube(g + V((0, .05, .036)), (.014, .036, .012), handle, .003, turn('X', -14))


def throttle():
    """A slim carriage in the gate, a neck, an upright grip and a head with the thumb's switch."""
    f = FORE
    y = 1.5 + .0135
    cube((f.x, y + .012, f.z), (.036, .022, .1), graphite, .005)
    tube([(f.x, y + .01, f.z), (f.x, f.y - .09, f.z)], .016, steel if MAKER != 'lumen' else cream, 10, True)
    stalk(f, -.096, .062, .02, coal)
    m, at = knob(f + UP * .058, ((0, .036, .046, 0), (.008, .043, .058, .002), (.024, .05, .074, .006), (.036, .049, .074, .008), (.046, .041, .062, .008), (.052, .026, .042, .008)), 8)
    cube(at(-.0245, .025, -.004), (.006, .02, .03), handle, .0025, m)       # under the thumb
    cube(at(0, .0525, .008), (.018, .006, .034), red, .002, m)
    for k in (-1, 0, 1):
        cube(at(0, .056, .008 + .009 * k), (.016, .002, .003), coal, 0, m)


def pedestal():
    """The stick's post between the shins, and the pedals under the toes."""
    cube((0, 1.04, JOINT.z), (.1, .3, .15), graphite, .02)
    cube((0, 1.195, JOINT.z), (.12, .035, .15), coal, .008)
    tube([(0, 1.2, JOINT.z), (0, JOINT.y - .012, JOINT.z)], .056, coal, 16, True)
    for s in (-1, 1):
        bolts([(s * .048, 1.213, JOINT.z + z) for z in (-.062, .062)], UP, .007, steel, .004)
        cube((s * .051, 1.05, JOINT.z), (.006, .16, .09), redder)
    lamp([(x, 1.14 + y, JOINT.z - .075) for x, y in ((-.035, -.007), (.035, -.007), (.035, .007), (-.035, .007))], amber, (0, 0, -1), None, 0, .003)
    r = turn('X', 38)
    for s in (-1, 1):
        c = V((s * .16, 1.02, 1.6))
        cube(c, (.13, .2, .02), steel if MAKER != 'lumen' else mid, .006, r)
        for k in range(4):
            cube(c + r @ V((0, -.07 + .046 * k, -.013)), (.105, .018, .008), grit, 0, r)
        beam(c + V((0, -.03, .02)), (s * .16, FLOOR, 1.76), .03, .03, coal, UP)


LAP = [(.66, 1.345), (.78, 1.335), (.82, 1.322), (.86, 1.315), (.9, 1.315), (.94, 1.32), (.98, 1.326), (1.02, 1.331), (1.06, 1.338), (1.1, 1.343), (1.16, 1.35)]


def lap(x, z):
    """The top of the cushion: two hollows for the thighs of who sits with their feet at (0, FLOOR, .85). It lies
    between the two bodies of a player: a centimetre under the larger one, a centimetre and a half into the smaller."""
    d = abs(x) - (.09 + .1 * max(0, z - .86))
    y = next(a + (b - a) * (z - p) / (q - p) for (p, a), (q, b) in zip(LAP, LAP[1:]) if z <= q)
    y -= .004
    return y + min(.045, 6 * d * d) if d > 0 else y + min(.02, 5 * d * d) * min(1, max(.3, (z - .84) / .1))


def cushion():
    xs = [-.194, -.192, -.182, -.165, -.14, -.11, -.08, -.05, -.02]
    xs += [-x for x in reversed(xs)]
    under = 1.24
    seams = (.8, .9, 1.0)
    rows = [(.668, .05), (.67, .022), (.68, .005), *[(z, 0) for z in (.72, .76, .84, .87, .93, .96, 1.03, 1.06, 1.09)],
            *[(z + d, h) for z in seams for d, h in ((-.007, 0), (0, .006), (.007, 0))], (1.118, .005), (1.13, .022), (1.134, .05)]
    rows = [(rows[0][0], None)] + sorted(rows) + [(1.134, None)]
    edge = [min(i, len(xs) - 1 - i) for i in range(len(xs))]
    dip = [.05, .022, .005]
    pts = [[V((x, under if h is None else max(under, lap(x, z) - h - (dip[e] if e < 3 else 0)), z)) for x, e in zip(xs, edge)] for z, h in rows]
    pts = [[V((r_[0].x, under, r_[0].z)), *r_, V((r_[-1].x, under, r_[-1].z))] for r_ in pts]
    grid(pts, tan, (0, 1.26), True)


def seat():
    """Rails, a pan, an upright back with wings, a head rest and the straps; the back of who sits in it is at z .77."""
    lean = turn('X', -4)
    for s in (-1, 1):
        cube((s * .13, FLOOR + .03, .86), (.05, .06, .56), coal, .01)
    cube((0, 1.07, .84), (.3, .28, .38), coal, .03)
    cube((0, 1.22, .87), (.46, .05, .52), graphite, .02)
    cushion()
    for s in (-1, 1):
        pad((s * .225, 1.32, .88), (.05, .13, .42), bevel=.02)
    B = V((0, 1.36, .69))
    q = lambda x, y, z: B + lean @ V((x, y, z))
    pad(q(0, .29, 0), (.36, .54, .11), rot=lean, bevel=.035)
    for s in (-1, 1):
        pad(q(s * .2, .28, .025), (.085, .52, .14), rot=lean, bevel=.034)
        cube(q(s * .13, .3, .06), (.045, .44, .01), web, 0, lean)
        cube(q(s * .115, .08, .069), (.06, .04, .016), steel, .005, lean)
        tube([q(s * .07, .53, -.03), q(s * .07, .66, -.02)], .012, steel, 8, True)
        cube(q(s * .19, .3, -.09), (.04, .6, .05), coal, .01, lean)
    for y in (.18, .32, .46):
        cube(q(0, y, .056), (.2, .008, .006), tanner, 0, lean)
    pad(q(0, .74, -.0), (.25, .2, .09), rot=lean, bevel=.034)
    for s in (-1, 1):
        pad(q(s * .125, .74, .02), (.05, .17, .1), rot=lean, bevel=.022)
    cube(q(0, .29, -.08), (.42, .62, .06), graphite, .02, lean)
    cube(q(0, .3, -.115), (.26, .36, .03), coal, .01, lean)
    cube(q(0, .73, -.06), (.24, .2, .04), graphite, .015, lean)
    emblem(q(0, .73, -.082), lean @ UP, .06, lean @ V((0, 0, -1)), .001)
    for a, b in ((.95, 1.03), (1.03, 1.115)):
        plate([(x, lap(0, z), z) for x, z in ((-.025, a), (.025, a), (.025, b), (-.025, b))], strap, .006, UP, .002)
    cube((0, lap(0, 1.0) + .014, 1.0), (.07, .024, .06), steel, .008)


# ---- nobody's: the scout as it comes --------------------------------------------------------
# Off-white boards on a graphite frame, one orange line from the nose over the wing to the fins.

def bay(frame=graphite):
    """Where the ladder hangs, and the handles beside it."""
    panel_([(1.2, 2.04), (1.2, 2.96), (.62, 2.96), (.62, 2.04)], coal, .012)
    for z in (1.24, .59):
        bar([hull(z, 2.0, .005), hull(z, 3.0, .005)], X, .05, frame, .03, .02)
    for z in (1.18, .62):
        cube(hull(z, 1.96, .03), (.07, .09, .06), coal, .01)
    for a, b in ((.5, .16), (1.62, 1.3)):
        grip(hull(a, 1.5, .035), hull(b, 1.5, .035), (.6, .8, 0), .06, .017)


def canard(outline, color, board, lit=cyan):
    """A small wing ahead: y falls a little to its tip."""
    y, t = lambda x: 1.17 - .05 * (x - .5), lambda x: .1 - .04 * (x - .5)
    fin_plate(outline, y, t, color)
    c = V((sum(x for x, _ in outline) / len(outline), 0, sum(z for _, z in outline) / len(outline)))
    pts = [(c.x + (x - c.x) * .62 + .04, c.z + (z - c.z) * .62) for x, z in outline]
    plate([(x, y(x) + t(x) / 2 - .001, z) for x, z in pts], board, .012, UP, .006)
    x = max(x for x, _ in outline)
    zs = [z for q, z in outline if q > x - .02]
    a, b = max(zs) - .03, min(zs) + .03
    lamp([(x + .004, y(x) - .012, b), (x + .004, y(x) - .012, a), (x + .004, y(x) + .012, a), (x + .004, y(x) + .012, b)], lit, X, coal, .006, .004)
    cube((.66, 1.17, sum(z for q, z in outline if q < .6) / 2), (.16, .15, .86), graphite, .03)


def nose_default():
    """A graphite cap, one long bone hood, the orange line along the cheek."""
    with side():
        panel_([(4.46, 0), (4.46, .97), (4.06, .97), (4.06, 0)], graphite, .035)
        panel_([(4.46, 1.04), (4.46, 1.96), (4.06, 1.96), (4.06, 1.04)], graphite, .035)
        n = panel_([(4.46, 2.04), (4.46, 2.96), (4.06, 2.96), (4.06, 2.04)], graphite, .035)
        for z in (4.36, 4.2):
            lamp([hull(z, 2.2), hull(z, 2.8), hull(z - .05, 2.8), hull(z - .05, 2.2)], amber, n, coal, .01, .014, .035)
        panel_([(3.98, .3), (3.98, .97), (2.46, .97), (2.46, .3)], cream, .035)
        panel_([(3.98, 1.04), (3.98, 1.96), (3.1, 1.96), (3.1, 1.04)], cream, .035)
        panel_([(3.04, 1.04), (3.04, 1.96), (2.46, 1.96), (2.46, 1.04)], cream, .035)
        panel_([(3.98, 2.06), (3.98, 2.5), (2.5, 2.5), (2.5, 2.06)], red, .035)
        n = panel_([(3.98, 2.58), (3.98, 2.94), (2.5, 2.94), (2.5, 2.58)], cream, .035)
        panel_([(3.98, 3.1), (3.98, 3.9), (2.3, 3.9), (2.3, 3.1)], graphite, .025)
        canard([(.5, 2.82), (.5, 2.0), (1.4, 2.0), (1.5, 2.08), (1.5, 2.3)], cream, red)
    panel_([(3.98, .22), (3.98, 0), (2.46, 0), (2.46, .22)], coal, .015)
    panel_([(3.98, 0), (3.98, .22), (2.46, .22), (2.46, 0)], coal, .015) if False else None
    for k in range(6):
        z = 3.7 - .2 * k
        cube(hull(z, 0) + V((0, .018, 0)), (.1, .02, .1), pitch, 0, turn('X', 16))
    lamp([(-.1, 1.0, 4.5), (.1, 1.0, 4.5), (.1, 1.04, 4.5), (-.1, 1.04, 4.5)], amber, Z, coal, .012, .012)


def flanks_default():
    bay()
    belly(red, graphite)
    for a, b in ((2.4, 1.3), (.54, -.28)):
        panel_([(a, 2.06), (a, 2.5), (b, 2.5), (b, 2.06)], red, .035)
        panel_([(a, 2.58), (a, 2.94), (b, 2.94), (b, 2.58)], cream, .035)
    panel_([(-.36, 2.06), (-.36, 2.3), (-1.3, 2.3), (-1.3, 2.06)], red, .035)
    for a, b in ((2.38, 1.28), (1.2, .06), (-.08, -1.2), (-1.28, -2.3)):
        n = panel_([(a, 1.04), (a, 1.96), (b, 1.96), (b, 1.04)], cream, .035)
        bolts([hull(z, k, .035) for z in (a - .07, b + .07) for k in (1.14,)], n, .014, graphite, .008)
    panel_([(2.44, 3.06), (2.44, 3.9), (1.22, 3.9), (1.22, 3.06)], graphite, .03)
    panel_([(.56, 3.06), (.56, 3.9), (-.75, 3.9), (-.75, 3.06)], graphite, .03)
    panel_([(-1.45, 2.05), (-1.45, 2.5), (-3.5, 2.5), (-3.5, 2.05)], coal, .03)


def marks_default():
    for s in (1, -1):
        m = lambda v: V((v.x * s, v.y, v.z))
        n = normal_of([hull(3.4, 2.1), hull(3.4, 2.9), hull(2.8, 2.9)], X)
        letters('SD-41', m(hull(2.86, 2.77) + n * .037), UP, .07, m(n))
        if s > 0:
            o = normal_of([on_wing(2.0, -2.15), on_wing(2.4, -2.4), on_wing(2.0, -2.5)], UP)
            letters('41', on_wing(2.16, -2.35, .024), (Z - o * o.z).normalized(), .34, o)


def wing_default():
    """A clean swept board with a dark leading edge, an orange tip."""
    wing_body(WING, cream)
    wing_plate([(1.72, -1.5), (2.56, -2.18), (2.56, -2.95), (1.72, -2.75)], cream, .02)
    wing_plate([(1.72, -2.82), (2.56, -3.02), (2.56, -3.52), (1.72, -3.44)], graphite, .02)
    for k in range(4):
        z = -3.0 - .09 * k
        wing_plate([(1.84, z), (2.44, z - .13), (2.44, z - .17), (1.84, z - .04)], pitch, .006, .02, bevel=.002)
    wing_plate([(1.0, -1.0), (1.62, -1.4), (1.62, -2.0), (1.0, -2.0)], cream, .02)
    wing_plate([(2.74, -2.32), (3.1, -2.66), (3.1, -3.52), (2.74, -3.56)], cream, .02)
    wing_plate([(3.16, -2.72), (3.7, -3.16), (3.7, -3.46), (3.16, -3.52)], red, .02)
    for a, b in (((1.64, -1.34), (2.6, -2.12)), ((2.7, -2.2), (3.66, -3.04))):       # the dark lip
        wing_plate([a, b, (b[0], b[1] - .1), (a[0], a[1] - .1)], graphite, .014)
    wing_plate([(1.62, -1.5), (2.52, -2.25), (2.52, -3.45), (1.62, -3.35)], graphite, .02, low=True)
    wing_plate([(2.8, -2.45), (3.6, -3.16), (3.6, -3.42), (2.8, -3.48)], red, .02, low=True)
    edge_lamp(2.1, 2.45)
    edge_lamp(3.3, 3.65)
    lamp([on_wing(3.785, z) + V((0, -.045 + y, 0)) for z, y in ((-3.05, -.012), (-3.5, -.012), (-3.5, .012), (-3.05, .012))], amber, X, coal, .008, .01)


def spine_default():
    """Closed: a ridge that falls from the glass to the stern, gills in its shoulder."""
    hoop(-.09, .12, graphite)
    rows = [(-.14, .42, .52, 2.42), (-1.2, .4, .56, 2.34), (-2.4, .3, .5, 2.12), (-3.5, .16, .38, 1.76)]

    def ridge(z, k, h=0.):
        """k from 0, the middle, over 1, the edge of its top, and 2, its shoulder, to 3, its foot."""
        zz = max(-3.5, min(-.14, z))
        a, b, t = next(tuple(p + (q - p) * (zz - r0[0]) / (r1[0] - r0[0]) for p, q in zip(r0[1:], r1[1:])) for r0, r1 in zip(rows, rows[1:]) if zz >= r1[0])
        foot_ = table(LINES, z)[0]
        pts = [V((0, t, z)), V((a, t, z)), V((b, foot_ + (t - foot_) * .55, z)), V((b + .03, foot_ - .03, z))]
        i = min(2, int(k))
        p = pts[i].lerp(pts[i + 1], k - i)
        d = (pts[i + 1] - pts[i]).normalized()
        return p + V((-d.y, d.x, 0)) * h
    zs = [r_[0] for r_ in rows]
    with side():
        for z0, z1 in zip(zs, zs[1:]):
            for i in range(3):
                quad(ridge(z0, i), ridge(z0, i + 1), ridge(z1, i + 1), ridge(z1, i), graphite, (0, 1, 0) if i == 0 else (1, .3, 0))
        def board(z0, z1, k0, k1, c, t=.03, lift=0.):
            pts = [ridge(z0, k0), ridge(z0, k1), ridge(z1, k1), ridge(z1, k0)]
            plate(pts, c, t, (0, 1, 0) if k0 < 1 else (1, .3, 0), .012, .006, lift)
            return normal_of(pts, (0, 1, 0) if k0 < 1 else (1, .3, 0))
        board(-.22, -1.16, .42, .97, cream)
        board(-1.24, -2.36, .42, .97, cream)
        board(-2.44, -3.4, .42, .97, red)
        for z0, z1 in ((-.22, -1.16), (-1.24, -2.36)):
            board(z0, z1, 1.04, 1.96, cream)
        board(-.22, -2.36, 2.06, 2.8, cream)
        board(-2.44, -3.4, 1.04, 1.96, graphite)
        board(-2.44, -3.4, 2.06, 2.8, graphite)
        for k in range(3):
            z = -1.27 - .12 * k
            board(z, z - .07, 1.2, 1.8, pitch, .008, .03)
        add(flat([ridge(-.14, k) for k in range(4)] + [V((0, 1.75, -.14))], Z)[0], [tuple(range(5))], graphite)
        beam(ridge(-1.7, 1.5), V((1.02, 1.95, -2.56)), .17, .12, graphite, (.2, 1, .3))
        beam(hull(-1.95, 1.55, .02), V((1.02, 1.78, -2.6)), .12, .12, graphite, (.3, 1, .3))
    for z0, z1 in ((-.22, -1.16), (-1.24, -2.36)):
        t0, t1 = ridge(z0, 0).y, ridge(z1, 0).y
        plate([(-.14, t0, z0), (.14, t0, z0), (.14, t1, z1), (-.14, t1, z1)], coal, .02, UP, .01)
    lamp([ridge(z, 0) + V((x, .02, 0)) for x, z in ((-.035, -.4), (.035, -.4), (.035, -.9), (-.035, -.9))], amber, (0, 1, 0), coal, .012, .012)
    for k in range(5):
        cube(ridge(-1.45 - .15 * k, 0) + V((0, .024, 0)), (.2, .016, .06), pitch, 0, turn('X', 10))
    tube([ridge(-2.6, .3), ridge(-2.6, .3) + V((0, .42, -.06))], .009, steel, 6)
    tail()


def cowl(c, rows, color, n=8, ends=(None, None), turn_=.5, sq=1.):
    """An angular round of the engine: rows of (z, radius over the flats)."""
    k = 1 / math.cos(math.pi / n)
    roll([[V((c.x + (p.x - c.x) * sq, p.y, p.z)) for p in ring_(c, r_ * k, z, n, turn_)] for z, r_ in rows], color, ends, False)


def engine_default():
    """An eight-sided cowl: bone, an orange collar, bone, and a round graphite nozzle."""
    c = DRUM
    turned([(-2.14, .13), (-2.24, .15), (-2.3, .2)], steel, 12)
    cowl(c, [(-3.02, .44), (-3.0, .46), (-2.46, .46), (-2.24, .43), (FRONT, .4), (-2.3, .36)], cream)
    cowl(c, [(-2.21, .4), (-2.5, .3)], pitch)
    for f in list(bm.faces)[-8:]:
        f.normal_flip()
    add(flat(ring_(c, .36, -2.45, 8), Z)[0], [tuple(range(8))], pitch)
    turned([(-2.22, .1), (-2.3, .16), (-2.46, .18)], graphite, 12, (graphite, None))
    for k in range(8):
        a = 45 * k
        o = V((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))
        cube(V((c.x, c.y, -2.34)) + o * .27, (.22, .02, .1), graphite, 0, turn('Z', a))
    cowl(c, [(-3.0, .42), (-3.12, .42)], graphite)
    cowl(c, [(-3.08, .44), (-3.1, .468), (-3.3, .468), (-3.32, .44)], red)
    cowl(c, [(-3.3, .42), (-3.42, .42)], graphite)
    cowl(c, [(-3.38, .44), (-3.4, .46), (-3.9, .45), (-3.98, .42)], cream)
    turned([(-3.94, .4), (-4.1, .425), (-4.4, .42), (-4.5, .385), (-4.5, .35)], graphite, 20)
    for z in (-4.16, -4.28):
        turned([(z, .42), (z, .432), (z - .05, .432), (z - .05, .42)], coal, 20, smooth=False)
    nozzle(.35)
    for a, zz in ((0, -2.7), (45, -2.7), (135, -2.7), (180, -2.7), (45, -3.66), (0, -3.66), (135, -3.66)):
        o, u = V((math.cos(math.radians(a)), math.sin(math.radians(a)), 0)), V((-math.sin(math.radians(a)), math.cos(math.radians(a)), 0))
        p = V((c.x, c.y, zz)) + o * (.46 if zz > -3 else .454)
        l = .2 if zz > -3 else .15
        plate([p + u * x + Z * z for x, z in ((-.13, l), (.13, l), (.13, -l), (-.13, -l))], cream, .014, o, .008)
        if a == 0:
            lamp([p + u * x + Z * z + o * .014 for x, z in ((-.018, l * .6), (.018, l * .6), (.018, -l * .6), (-.018, -l * .6))], cyan, o, coal, .01, .01)
    cube((c.x - .02, 1.42, -3.05), (.5, .16, 1.3), graphite, .04)
    cube((.87, 1.72, -2.95), (.22, .3, .95), graphite, .04)


def fin_default():
    """Upright at the back, an orange head."""
    fin_body([(0, -2.95, -3.95, .055), (.5, -3.42, -4.12, .042)], cream)
    fin_body([(.5, -3.42, -4.12, .044), (.52, -3.44, -4.13, .044), (.778, -3.68, -4.22, .034)], red)
    cube(on_fin(.0, -3.45), (.2, .1, 1.1), graphite, .03, turn('Z', -23.6))
    for s in (1, -1):
        o = V((FIN_UP.y, -FIN_UP.x, 0)) * s
        h = lambda k: s * (.055 - .026 * k)
        plate([on_fin(k, z, h(k)) for k, z in ((.12, -3.16), (.44, -3.46), (.44, -3.9), (.12, -3.82))], cream, .012, o, .006)
        lamp([on_fin(k, z, h(k)) for k, z in ((.2, -3.86), (.42, -3.93), (.42, -3.97), (.2, -3.9))], cyan, o, coal, .01, .012)


def canopy_default():
    """Six flat panes, a bow over the dash, a hoop behind."""
    fan = [0, 36, 66, 90, 114, 144, 180]
    pane_(DOME_Z, fan)
    for f in list(bm.faces)[-2 * (len(DOME_Z) - 1) * 6:]:
        f.smooth = False
    canopy_foot(graphite)
    bent = [0, 18, 35, 37, 52, 65, 67, 90, 113, 115, 128, 143, 145, 162, 180]
    for z, w, hi in ((.075, .15, .022), (1.42, .06, .018)):
        p, o = along([(z, a) for a in bent])
        bar(p, o, w, graphite, hi, .035, coal)
    with side():        # the seams between the panes, thin
        p, o = along([(z, 66) for z in (1.42, 1.0, .6, .14)])
        bar(p, o, .03, graphite, .01, .014, coal)
        cube(dome(.62, 3, -.05), (.03, .05, .12), handle, .01)
        cube(dome(1.42, 20, .02), (.05, .03, .07), handle, .008)
    latch()


def leg_default(hip, ankle):
    """The ram behind one bone shield with an orange band."""
    at, L, u, d, n = leg_frame(hip, ankle)
    tube([at(-.12, 0), at(.12, 0)], .055, coal, 10, True)
    tube([at(0, .02, -.02), at(0, L * .62, -.02)], .062, graphite, 10, True)
    tube([at(0, L * .6, -.02), at(0, L + .01)], .048, steel, 10, True)
    pts = [at(a, v) for a, v in ((-.1, -.04), (.1, -.04), (.125, L * .3), (.085, L * .72), (-.085, L * .72), (-.125, L * .3))]
    slab(pts, n, .035, .075, graphite, .008)
    plate([p + n * .075 for p in pts], cream, .02, n, .012, .008)
    plate([at(a, v, .095) for a, v in ((-.112, L * .3), (.112, L * .3), (.1, L * .44), (-.1, L * .44))], red, .006, n, .003, .004)
    lamp([at(a, v, .095) for a, v in ((-.04, L * .58), (.04, L * .58), (.04, L * .62), (-.04, L * .62))], amber, n, coal, .008, .008)
    for s in (-1, 1):
        beam(at(s * .06, L * .3, -.02), at(s * .055, L * .96, -.01), .024, .024, steel, n)
        cube(at(s * .06, L * .3, -.02), (.05, .07, .06), coal, .008, aligned(u, d, n))


def pad_outline_default(k=1.):
    w, l = PAD[0] / 2 * k, PAD[1] / 2 * k
    return [(-w * .3, -l), (w * .3, -l), (w, -l * .5), (w, l * .5), (w * .3, l), (-w * .3, l), (-w, l * .5), (-w, -l * .5)]


# ---- Rivet Works ----------------------------------------------------------------------------
# Graphite boxes under ochre boards with a step in the corner, bolts one can count, square lamps.

def nose_rivet():
    """A blunt square front with a grille between two lamps, a slatted hump on the hood."""
    z = LINES[0][0]
    cube((0, 1.08, z - .02), (.56, .42, .1), graphite, .02)
    cube((0, 1.1, z + .03), (.24, .3, .03), pitch)
    for k in range(5):
        cube((0, .99 + .055 * k, z + .042), (.24, .022, .04), cream, 0, turn('X', 20))
    with side():
        cube((.195, 1.1, z + .02), (.13, .3, .06), cream, .012)
        for y in (1.03, 1.17):
            lamp([(.15, y - .045, z + .05), (.24, y - .045, z + .05), (.24, y + .045, z + .05), (.15, y + .045, z + .05)], lamps['spare'], Z, coal, .01, .012)
        cube((.1, .9, z + .02), (.05, .07, .08), steel, .01)
        rail([V((.1, .87 + .045 * math.cos(k * math.tau / 8), z + .02 + .035 * math.sin(k * math.tau / 8))) for k in range(8)], .012, handle)
        n = panel_([(4.36, 1.0 + .06), (4.36, 1.94), (3.3, 1.94), (3.3, 1.06)], graphite, .03)
        panel_([(4.3, .5), (4.3, .97), (3.9, .97), (3.9, .5)], red, .035)
        panel_([(3.84, .5), (3.84, .97), (2.5, .97), (2.5, .5)], red, .035)
        n = panel_([(4.34, 2.08), (4.34, 2.92), (3.0, 2.92), (3.0, 2.08)], graphite, .03)
        panel_([(4.2, 2.18), (4.2, 2.82), (3.5, 2.82), (3.3, 2.5), (3.3, 2.18)], red, .025, .03)
        for q in ((4.12, 2.3), (4.12, 2.7), (3.56, 2.7), (3.4, 2.3)):
            stud(hull(*q, .055), n, .028)
        lamp([hull(*q) for q in ((3.2, 2.25), (3.2, 2.7), (3.06, 2.7), (3.06, 2.25))], amber, n, coal, .015, .025, .03)
        n = panel_([(3.24, 1.06), (3.24, 1.94), (2.5, 1.94), (2.5, 1.06)], red, .035)
        for q in ((3.15, 1.2), (3.15, 1.8), (2.6, 1.8), (2.6, 1.2)):
            stud(hull(*q, .035), n, .028)
        panel_([(4.3, 3.1), (4.3, 3.9), (2.3, 3.9), (2.3, 3.1)], graphite, .03)
        canard([(.5, 2.86), (.5, 2.0), (1.5, 2.0), (1.5, 2.5), (1.2, 2.72)], graphite, red, amber)
        for x, zz in ((.86, 2.6), (.86, 2.14), (1.36, 2.12)):
            stud((x, 1.17 - .05 * (x - .5) + .05 - .02 * (x - .5) + .01, zz), UP, .024)
    # The hump.
    a, b = hull(4.2, 0), hull(2.6, 0)
    d = (b - a).normalized()
    m = turn('X', math.degrees(math.atan2(-(b.y - a.y), a.z - b.z)) * -1)
    c = (a + b) / 2
    cube(c + V((0, .02, 0)), (.32, .1, (b - a).length), graphite, .02, m)
    for k in range(7):
        cube(a.lerp(b, .3 + .09 * k) + V((0, .074, 0)), (.24, .016, .07), pitch, 0, m)
    cube(a.lerp(b, .1) + V((0, .075, 0)), (.2, .03, .14), handle, .008, m)


def flanks_rivet():
    bay(cream)
    belly(red, cream)
    # A long ochre board with a step out of its corner, bolted down.
    for (a, b), c in (((2.42, 1.32), red), ((.54, -.62), red)):
        panel_([(a, 2.04), (a, 2.96), (b, 2.96), (b, 2.04)], graphite, .025)
    panel_([(2.34, 2.12), (2.34, 2.88), (1.7, 2.88), (1.58, 2.7), (1.4, 2.7), (1.4, 2.12)], red, .025, .025)
    panel_([(.48, 2.12), (.48, 2.88), (-.3, 2.88), (-.4, 2.55), (-.56, 2.55), (-.56, 2.12)], red, .025, .025)
    for q in ((2.26, 2.22), (2.26, 2.78), (1.76, 2.78), (1.48, 2.22), (.4, 2.22), (.4, 2.78), (-.24, 2.78), (-.48, 2.22)):
        stud(hull(*q, .05), X, .028)
    for a, b in ((2.36, 1.28), (1.2, .06), (-.3, -1.2), (-1.28, -2.3)):
        panel_([(a, 1.05), (a, 1.95), (b, 1.95), (b, 1.05)], cream, .035)
        for z in (a - .1, b + .1):
            stud(hull(z, 1.82, .035), hull(z, 1.8, 1) - hull(z, 1.8), .024)
    for a, b in ((2.42, 1.26), (1.2, .1), (.04, -.72)):
        panel_([(a, 3.06), (a, 3.94), (b, 3.94), (b, 3.06)], coal, .03)
    panel_([(-1.45, 2.05), (-1.45, 2.5), (-3.5, 2.5), (-3.5, 2.05)], coal, .03)


def marks_rivet():
    for s in (1, -1):
        m = lambda v: V((v.x * s, v.y, v.z))
        emblem(m(hull(.1, 2.5, .051)), UP, .19, m(X), .002)
        emblem(m(on_wing(2.12, -2.62, .046)), Z, .2, UP, .002)


def wing_rivet():
    """A thick straight board, ochre blocks bolted on it, a square plate at its end."""
    wing_body(WING, graphite)
    for (x0, x1), zs in (((1.72, 2.56), (-2.3, -3.12)), ((2.74, 3.5), (-2.72, -3.4))):
        wing_plate([(x0, zs[0]), (x1, zs[0]), (x1, zs[1]), (x0 + .22, zs[1]), (x0 + .22, zs[1] + .2), (x0, zs[1] + .2)], red, .045)
        for x, z in ((x0 + .09, zs[0] - .09), (x1 - .09, zs[0] - .09), (x1 - .09, zs[1] + .09), (x0 + .09, zs[1] + .3)):
            stud(on_wing(x, z, .045), UP, .032)
    wing_plate([(1.0, -1.2), (1.62, -1.35), (1.62, -2.1), (1.0, -2.1)], cream, .03)
    wing_plate([(1.72, -1.5), (2.56, -2.0), (2.56, -2.22), (1.72, -2.22)], cream, .03)
    wing_plate([(1.0, -2.18), (1.62, -2.18), (1.62, -3.3), (1.0, -3.3)], coal, .02)
    wing_plate([(1.98, -3.18), (2.56, -3.18), (2.56, -3.58), (1.98, -3.48)], coal, .02)
    for k in range(3):
        wing_plate([(2.04, -3.24 - .08 * k), (2.5, -3.24 - .08 * k), (2.5, -3.28 - .08 * k), (2.04, -3.28 - .08 * k)], cream, .02, .02, bevel=.004)
    wing_plate([(1.62, -1.45), (2.52, -2.0), (2.52, -3.45), (1.62, -3.3)], coal, .02, low=True)
    wing_plate([(2.8, -2.25), (3.5, -2.8), (3.5, -3.7), (2.8, -3.55)], red, .02, low=True)
    # The end plate.
    y = wing_y(3.7)
    pts = [(3.7, y + .1, -2.5), (3.7, y - .1, -2.42), (3.7, y - .26, -2.6), (3.7, y - .26, -3.7), (3.7, y - .14, -4.12), (3.7, y + .1, -4.12)]
    slab([V(p) for p in pts], X, -.03, .05, cream, .012)
    plate([V((3.75, a + (.03 if a < y else -.03), b + (.06 if b < -3 else -.06))) for _, a, b in pts], red, .012, X, .006)
    for a, b in ((y + .03, -2.66), (y + .03, -3.96), (y - .17, -3.6), (y - .17, -2.74)):
        bolts([(3.762, a, b)], X, .022, steel, .014)
    lamp([V((3.762, y - .06 + v, z)) for z, v in ((-3.1, -.05), (-3.3, -.05), (-3.3, .05), (-3.1, .05))], lamps['spare'], X, coal, .012, .012)
    edge_lamp(2.0, 2.3, .036, color=amber)
    edge_lamp(3.1, 3.4, .036, color=amber)


def spine_rivet():
    """A square bolted trunk, slatted on its sides, with a bar of lamps behind the glass."""
    rows = [(-.04, 2.44, .5), (-1.9, 2.36, .47), (-2.5, 2.12, .44), (-3.5, 1.86, .38)]
    top = lambda z: table([(a, b, c) for a, b, c in rows], z)
    c = .1

    def trunk(z):
        y, w = top(z)
        f = table(LINES, z)[0] - .04
        return [V((-w, f, z)), V((-w, y - c, z)), V((-w + c, y, z)), V((w - c, y, z)), V((w, y - c, z)), V((w, f, z))]
    roll([trunk(z) for z, _, _ in rows], graphite, (graphite, graphite), False)
    for z in (-.1, -.98, -1.86):
        l = [p + V((p.x * .05, .025 if p.y > 2 else 0, 0)) for p in trunk(z)]
        roll([[V((p.x, p.y, q)) for p in l] for q in (z + .06, z - .06)], cream, (cream, cream), False)
        with side():
            stud(l[4] + V((0, -.09, 0)), X, .028)
            stud(l[4] + V((0, -.38, 0)), X, .028)
    with side():
        for z0, z1 in ((-.2, -.88), (-1.08, -1.76)):
            y, w = top((z0 + z1) / 2)
            f = lambda z, y_: V((top(z)[1], y_, z))
            plate([f(z0, 1.9), f(z1, 1.9), f(z1, 2.24), f(z0, 2.24)], coal, .012, X, .006)
            for k in range(5):
                cube((w + .02, 1.95 + .062 * k, (z0 + z1) / 2), (.045, .028, z0 - z1 - .06), cream, 0, turn('Z', 25))
        plate([V((top(z)[1], y_, z)) for z, y_ in ((-2.0, 1.85), (-2.0, 2.2), (-2.5, 1.98), (-3.3, 1.8), (-3.3, 1.78), (-2.6, 1.82))][:3] + [V((top(-2.5)[1], 1.85, -2.5))], red, .02, X, .01)
        beam(V((.44, 2.12, -1.72)), V((1.02, 1.95, -2.56)), .2, .2, graphite, (.2, 1, .3), .03)
        beam(V((.44, 2.12, -1.72)).lerp(V((1.02, 1.95, -2.56)), .35), V((.44, 2.12, -1.72)).lerp(V((1.02, 1.95, -2.56)), .6), .24, .24, red, (.2, 1, .3), .03)
        beam(hull(-1.95, 1.55, .02), V((1.02, 1.78, -2.6)), .14, .14, graphite, (.3, 1, .3))
        # Lamps on the first frame, beside the hinge.
        cube((.3, 2.44, -.12), (.2, .1, .1), coal, .012)
        for x in (.255, .345):
            lamp([(x - .036, 2.405, -.068), (x + .036, 2.405, -.068), (x + .036, 2.475, -.068), (x - .036, 2.475, -.068)], lamps['spare'], Z, None, 0, .006)
    for z0, z1 in ((-.2, -.88), (-1.08, -1.76)):
        y0, y1 = top(z0)[0], top(z1)[0]
        plate([(-.34, y0, z0), (.34, y0, z0), (.34, y1, z1), (-.16, y1, z1), (-.16, y1 + .004, z1 + .2), (-.34, y1 + .004, z1 + .2)], red, .03, UP, .012)
        for x, z, y in ((-.27, z0 - .08, y0), (.27, z0 - .08, y0), (.27, z1 + .08, y1)):
            stud((x, y + .028, z), UP, .028)
    y0, y1 = top(-2.5)[0], top(-3.4)[0]
    plate([(-.3, y0, -2.56), (.3, y0, -2.56), (.26, y1, -3.4), (-.26, y1, -3.4)], coal, .03, UP, .012)
    for k in range(5):
        z = -2.68 - .15 * k
        cube((0, top(z)[0] + .036, z), (.42, .02, .07), cream, 0, turn('X', -15))
    tail()


def engine_rivet():
    """A squared box in bolted sections with a slatted mouth; the nozzle is square too."""
    c = DRUM
    ring = lambda z, r_, k=.13: octagon(c.x, c.y, 2 * r_, 2 * r_, k, z)
    sec = lambda rows, col, ends=(None, None): roll([ring(z, r_) for z, r_ in rows], col, ends, False)
    sec([(-2.62, .43), (-2.6, .45), (-2.23, .45), (FRONT, .4), (-2.3, .36)], cream)
    add(flat(ring(-2.24, .39), Z)[0], [tuple(range(8))], pitch)
    for k in range(6):
        cube((c.x, c.y - .27 + .108 * k, -2.215), (.72 if 0 < k < 5 else .6, .04, .05), cream, 0, turn('X', 28))
    sec([(-2.6, .41), (-3.8, .41)], graphite)
    for z in (-2.72, -3.62):
        sec([(z, .4), (z, .452), (z - .1, .452), (z - .1, .4)], graphite)
    for a, col in ((0, red), (90, red), (180, red), (270, graphite)):
        m = turn('Z', a)
        at = lambda u, z, h=0.: c + m @ V((.41 + h, u, z))
        o = m @ X
        plate([at(-.27, -2.9), at(.27, -2.9), at(.27, -3.54), at(-.1, -3.54), at(-.1, -3.42), at(-.27, -3.42)], col, .035, o, .012)
        for u, z in ((-.2, -2.98), (.2, -2.98), (.2, -3.46), (-.2, -3.34)):
            stud(at(u, z, .034), o, .028)
        for u in (-.2, .2):
            stud(at(u, -2.42, .04), o, .024)
    sec([(-3.78, .4), (-3.8, .455), (-4.3, .455), (-4.5, .41), (-4.5, .36)], cream)
    for k in range(4):
        z = -3.9 - .1 * k
        for a in (0, 90, 180, 270):
            o = turn('Z', a) @ X
            cube(c + o * .456 + Z * z, (.02, .56, .04), coal, 0, turn('Z', a))
    loops = [ring(BACK, .36), ring(-4.2, .28)]
    for i in range(8):
        k = (i + 1) % 8
        m_ = (loops[0][i] + loops[0][k]) / 2
        quad(loops[0][i], loops[0][k], loops[1][k], loops[1][i], pitch, V((c.x - m_.x, c.y - m_.y, -.2)))
    add(flat(loops[1], (0, 0, -1))[0], [tuple(range(8))], pitch)
    for x in (-.14, 0, .14):
        cube((c.x + x, c.y, -4.36), (.025, .6, .2), coal)
    lamp([(c.x - .2, c.y - .2, -4.21), (c.x + .2, c.y - .2, -4.21), (c.x + .2, c.y + .2, -4.21), (c.x - .2, c.y + .2, -4.21)], ember, (0, 0, -1), None, 0, .004)
    cube((c.x - .02, 1.42, -3.05), (.6, .16, 1.3), graphite, .03)
    cube((.87, 1.72, -2.95), (.24, .34, 1.0), graphite, .03)


def fin_rivet():
    """A square board with a stepped back, bolted into a shoe."""
    fin_body([(0, -2.95, -4.0, .06), (.45, -3.2, -4.0, .055)], graphite)
    fin_body([(.45, -3.2, -4.28, .055), (.775, -3.38, -4.28, .045)], graphite)
    cube(on_fin(.02, -3.48), (.24, .13, 1.16), cream, .02, turn('Z', -23.6))
    for s in (1, -1):
        o = V((FIN_UP.y, -FIN_UP.x, 0)) * s
        h = lambda k: s * (.0605 - .012 * k)
        plate([on_fin(k, z, h(k)) for k, z in ((.12, -3.12), (.68, -3.44), (.68, -4.2), (.52, -4.2), (.52, -3.92), (.12, -3.92))], red, .016, o, .008)
        for k, z in ((.19, -3.24), (.19, -3.84), (.61, -4.1), (.61, -3.52)):
            bolts([on_fin(k, z, h(k) + s * .016)], o, .024, steel, .014)
        lamp([on_fin(k, z, h(k) + s * .016) for k, z in ((.32, -3.7), (.42, -3.7), (.42, -3.82), (.32, -3.82))], amber, o, coal, .012, .012)


def canopy_rivet():
    """A bolted frame of square section round flat panes."""
    fan = [0, 42, 62, 90, 118, 138, 180]
    zs = [0, .7, 1.6, 2.0, 2.4]
    pane_(zs, fan)
    for f in list(bm.faces)[-2 * 4 * 6:]:
        f.smooth = False
    canopy_foot(graphite, .08, .026, .045)
    bent = [0, 40, 44, 60, 64, 90, 116, 120, 136, 140, 180]
    for z, w in ((.08, .16), (1.6, .07)):
        p, o = along([(z, a) for a in bent])
        bar(p, o, w, graphite, .026, .035, coal, .008)
    with side():
        p, o = along([(z, 42) for z in (2.3, 2.0, 1.6, 1.2, .7, .1)])
        bar(p, o, .06, graphite, .024, .03, coal, .008)
        for q in ((.08, 20), (.08, 34), (.4, 42), (1.0, 42), (1.6, 20), (.4, 3), (1.0, 3)):
            stud(dome(*q, .026), dome_out(*q), .024)
        cube(dome(.62, 4, -.055), (.03, .05, .12), handle, .008)
    p, o = along([(z, 90) for z in (.1, .7, 1.58)])       # the beam overhead
    bar(p, o, .09, graphite, .02, .02, coal, .008)
    latch()


def leg_rivet(hip, ankle):
    """A square box with an ochre board on it, a ram on each side."""
    at, L, u, d, n = leg_frame(hip, ankle)
    tube([at(-.12, 0), at(.12, 0)], .055, coal, 8, True)
    slab([at(a, v) for a, v in ((-.075, -.05), (.075, -.05), (.075, L * .66), (-.075, L * .66))], n, -.06, .06, graphite, .012)
    slab([at(a, v) for a, v in ((-.05, L * .6), (.05, L * .6), (.05, L + .0), (-.05, L + .0))], n, -.04, .04, steel, .008)
    plate([at(a, v, .06) for a, v in ((-.062, .02), (.062, .02), (.062, L * .44), (.02, L * .56), (-.062, L * .56))], red, .018, n, .008)
    for v in (.07, L * .4):
        stud(at(0, v, .077), n, .028)
    for s in (-1, 1):
        tube([at(s * .108, .07), at(s * .108, L * .46)], .03, coal, 8, True)
        tube([at(s * .108, L * .44), at(s * .1, L * .93)], .02, steel, 8, True)
        cube(at(s * .1, L * .92), (.06, .05, .07), cream, .008, aligned(u, d, n))


def pad_outline_rivet(k=1.):
    w, l, c = PAD[0] / 2 * k, PAD[1] / 2 * k, .035
    return [(-w + c, -l), (w - c, -l), (w, -l + c), (w, l - c), (w - c, l), (-w + c, l), (-w, l - c), (-w, -l + c)]


# ---- Lumen Instruments ----------------------------------------------------------------------
# One light shell in fitted panels, grey below a teal ribbon, dark joints, lenses.

def wave(z):
    """Upper and lower edge of the ribbon as k: low at the nose, up on the shoulder behind the cockpit."""
    t = ease_((2.6 - z) / 3.2)
    half = .05 + .13 * min(1, max(0, (4.5 - z) / 1.6)) + .07 * math.sin(math.pi * t)
    c = 2.72 - .62 * t
    return c - half, c + half


def body_lumen():
    """The hull as one skin, its joints sunk, open over the cockpit and under the nose leg."""
    def edge_k(z, x):
        lo, hi = 3.5, 5.
        for _ in range(24):
            m_ = (lo + hi) / 2
            lo, hi = (m_, hi) if hull(z, m_).x > x else (lo, m_)
        return hi
    seams = [3.96, 3.05, 2.5, 1.26, .56, -.7, -1.9, -2.9]

    def piece(z0, z1, pit=False, well=False):
        stops = [z0] + [z for z in [4.47, 4.44, 4.38, 4.25, 4.1, 3.8, 3.6, 3.3, 2.8, 2.38, 2.33, 2.1, 1.9, 1.65, 1.35, 1.0, .65, .3, -.35, -1.2, -1.6, -2.3, -2.6, -3.2, -3.4] if z1 < z < z0] + [z1]
        at, bands = cuts(stops, [q for q in seams if z1 + .05 < q < z0 - .05], .012, .014)
        rows = []
        for z, dp in at:
            hi, lo = wave(z)
            k0 = min(1, foot_x(z) / max(1e-3, table(LINES, z)[1])) if pit else 0
            k1 = edge_k(z, WELL_W) if well else 5
            low = [lo + .12, max(lo + .3, 3.1), 3.5, 3.95, 4.4, 5]
            low = [lo + (k - lo) * (k1 - lo) / (5 - lo) for k in low]
            ks = [k0, (k0 + 1) / 2, 1, 1.03, 1.3, 1 + (hi - 1) * .55, 1 + (hi - 1) * .8, hi - .035, hi, lo, lo + .035, *low]
            rows.append([hull(z, k, -dp) if k > 1.001 else hull(z, k) - UP * dp for k in ks])
        def paint(j, i):
            if bands[j] == 'joint' or i in (2, 7, 9):
                return night
            if i == 8:
                return red
            z = (at[j][0] + at[j + 1][0]) / 2
            if i < 2:
                return shell if z > 3.96 or z < 0 else mid
            if i > 12:
                return slate
            return mid if i > 9 or -.7 < z < .56 and i < 5 or z > 3.96 and i > 5 else shell
        with side():
            skin(rows, paint, heart((z0 + z1) / 2))
    piece(4.5, WELL_N[0])
    piece(WELL_N[0], 2.4, well=True)
    piece(2.4, WELL_N[1], True, True)
    piece(WELL_N[1], 0, True)
    piece(0, LINES[-1][0])
    for z, o in ((4.5, 1), (LINES[-1][0], -1)):
        pts = [hull(z, k) for k in (0, 1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5)]
        pts += [V((-p.x, p.y, p.z)) for p in reversed(pts[1:-1])]
        add(flat(pts, (0, 0, o))[0], [tuple(range(len(pts)))], night)


def nose_lumen():
    """A line of light round the muzzle, one lens on each cheek, a scale, thin canards."""
    on = lambda z, k, h=0.: hull(z, k, h)
    with side():
        drape(on, span(4.36, 3.6, 5), [2.27, 2.37], night, .004)
        drape(on, span(4.33, 3.64, 5), [2.3, 2.34], cyan, .008)
        optic(on(3.4, 2.2, .004), hull(3.4, 2.2, 1) - hull(3.4, 2.2), .055)
        for k in range(12):
            drape(on, [3.2 - .035 * k, 3.19 - .035 * k], [2.1, 2.2 if k % 4 else 2.26], slate, .004)
        hatch(on, 3.86, 3.16, 1.35, 1.9, shell, 3, 2, .016)
        louvre(on, 2.98, 2.62, 1.45, 1.95, 4, 2)
        y, t = lambda x: 1.18 - .06 * (x - .5), lambda x: .085 - .045 * (x - .5)
        out = [(.5, 2.95), (.5, 2.02), (1.1, 1.93), (1.42, 1.93), (1.5, 1.98), (1.5, 2.06), (1.42, 2.2), (1.2, 2.45), (.85, 2.74)]
        fin_plate(out, y, t, shell)
        plate([(x, y(x) + t(x) / 2 - .001, z) for x, z in ((.78, 2.62), (.78, 2.12), (1.3, 2.04), (1.3, 2.22), (1.08, 2.42))], mid, .008, UP, .004)
        lamp([(1.503, y(1.5) + v, z) for z, v in ((1.985, -.008), (2.055, -.008), (2.055, .008), (1.985, .008))], cyan, X, None, 0, .003)
    lids = lambda z, x, h=0.: V((x, table(LINES, z)[0] + h, z))
    louvre(lids, 3.7, 3.2, -.1, .1, 5)


def flanks_lumen():
    on = lambda z, k, h=0.: hull(z, k, h)
    # The bay is a dark cup in the shell.
    drape(on, span(1.2, .62, 1), span(2.0, 3.0, 4), night, .01)
    for z in (1.24, .59):
        bar([hull(z, k, .002) for k in (1.98, 2.3, 2.7, 3.02)], [hull(z, k, 1) - hull(z, k) for k in (1.98, 2.3, 2.7, 3.02)], .04, slate, .026, .02)
    for z in (1.18, .62):
        cube(hull(z, 1.9, .03), (.07, .09, .06), slate, .01)
    for a, b in ((.5, .16), (1.62, 1.3)):
        grip(hull(a, 1.5, .0), hull(b, 1.5, .0), (.6, .8, 0), .06, .015)
    hatch(on, 2.36, 1.42, 2.95, 3.4, mid, 3, 1, .016)
    optic(on(2.3, 1.9, .004), hull(2.3, 1.9, 1) - hull(2.3, 1.9), .045)
    for k in range(14):
        drape(on, [1.98 - .035 * k, 1.97 - .035 * k], [2.0, 2.06 if k % 4 else 2.1], slate, .004)
    louvre(on, .4, -.1, 2.95, 3.3, 4, 1)
    drape(on, span(-.1, -.55, 2), [3.12, 3.2], night, .006)
    drape(on, span(-.13, -.52, 2), [3.145, 3.175], cyan, .01)


def marks_lumen():
    for s in (1, -1):
        m = lambda v: V((v.x * s, v.y, v.z))
        n = (hull(-.12, 1.6, 1) - hull(-.12, 1.6)).normalized()
        emblem(m(hull(-.12, 1.6, .012)), (V((0, 1, 0)) - m(n) * n.y).normalized(), .1, m(n), .002, white)


def wing_at(x, k, h=0., low=False):
    """A point of the wing by its share of the chord, 0 ahead."""
    n = len(WING) // 2
    lead, trail = WING[:n], WING[n:][::-1]
    i = max(i for i in range(n - 1) if lead[i][0] <= max(x, lead[0][0]))
    t = (x - lead[i][0]) / (lead[i + 1][0] - lead[i][0])
    a, b = (p[i][1] + (p[i + 1][1] - p[i][1]) * t for p in (lead, trail))
    return on_wing(x, a + (b - a) * k, h, low)


def wing_lumen():
    """A thin crescent that bends down to its tip: a shell with grey behind a dark joint, a teal tip."""
    wing_body(WING, shell)
    for f in list(bm.faces)[-(8 * 8 + 1):-1]:
        f.smooth = abs(f.normal.y) > .8 or abs(normal_of([v.co for v in f.verts], UP).y) > .8
    fn = lambda x, k, h=0.: wing_at(x, k, h)
    lo = lambda x, k, h=0.: wing_at(x, k, h, True)
    xs = [1.0, 1.2, 1.7, 2.2, 2.65, 3.05, 3.4]
    drape(fn, xs, [.62, .635], night, .004)
    drape(fn, xs, [.635, .9], mid, .004)
    drape(fn, [3.4, 3.415], [.12, .55, .9], night, .005)
    drape(fn, [3.415, 3.65, 3.74], [.16, .55, .86], red, .005)
    drape(fn, [2.2, 2.215], [.08, .3, .62], night, .004)
    hatch(fn, 1.75, 2.1, .24, .5, shell, 1, 1, .012)
    louvre(fn, 2.35, 2.95, .68, .86, 3, 2)
    for k in range(12):
        drape(fn, [2.4 + .05 * k, 2.41 + .05 * k], [.54, .585 if k % 4 else .56], slate, .004)
    optic(fn(3.0, .32, .003), UP, .05)
    drape(lo, xs, [.12, .4, .9], mid, .004)
    drape(lo, [3.4, 3.65, 3.74], [.16, .55, .86], red, .005)
    edge_lamp(1.75, 2.15, .016)
    edge_lamp(3.1, 3.38, .012)


def spine_lumen():
    """The line of the bubble runs on over the back and out between the engines."""
    zs = [-.03, -.1, -.5, -1.0, -1.5, -2.0, -2.5, -3.0, -3.3, -3.52]
    e = 2.3

    def back_(z, a, h=0.):
        t = min(1, max(0, -z / 3.6))
        f = table(LINES, z)[0] - .02
        w = (.535 * (1 - t ** 2.2) + .06) * (1 if t < .97 else .8)
        y = .665 * (1 - t ** 1.7) + .02
        q = lambda c: math.copysign(abs(c) ** (2 / e), c)
        r_ = math.radians(a)
        p = V((w * q(math.cos(r_)), f + y * q(math.sin(r_)), z))
        return p + V((math.cos(r_) * y, math.sin(r_) * w, 0)).normalized() * h if h else p
    fan = [0, 9, 20, 34, 50, 64, 78, 90]
    fan += [180 - a for a in fan[-2::-1]]
    at, bands = cuts(zs, [-.24, -1.24, -2.24], .014, .018)
    def paint(j, i):
        if bands[j] == 'joint':
            return night
        z = (at[j][0] + at[j + 1][0]) / 2
        if z > -.24:
            return slate
        m_ = min(i, len(fan) - 2 - i)
        return mid if m_ >= 5 and z < -1.24 or z < -2.24 else shell
    skin([[back_(z, a, -d_) for a in fan] for z, d_ in at], paint, (0, 1.6))
    add(flat([back_(-.03, a) for a in fan], Z)[0], [tuple(range(len(fan)))], night)
    add(flat([back_(-3.52, a) for a in fan], -Z)[0], [tuple(range(len(fan)))], night)
    fn = lambda z, a, h=0.: back_(z, a, h)
    louvre(fn, -1.4, -2.05, 74, 106, 6, 2)
    for a in (40, 60, 120, 140):
        lamp([fn(-.13 + b, a + c, .002) for b, c in ((.025, -5), (.025, 5), (-.025, 5), (-.025, -5))], cyan, fn(-.13, a, 1) - fn(-.13, a), None, 0, .004)
    # The instrument dome.
    y = back_(-.72, 90).y - .012
    disc = lambda r_, h: [V((r_ * math.cos(k * math.tau / 16), y + h, -.72 + r_ * math.sin(k * math.tau / 16))) for k in range(16)]
    roll([disc(.17, -.03), disc(.165, .02), disc(.14, .024)], slate, (None, slate), False)
    roll([disc(r_, h) for r_, h in ((.125, .02), (.12, .045), (.09, .08), (.05, .098), (.01, .103))], lens, (None, lens), True, {0: red})
    with side():
        hatch(fn, -.4, -1.1, 16, 46, shell, 3, 3, .014)
        # A blended arm to the engine.
        arm = []
        for t in (0, .25, .5, .75, 1):
            p = V((.4, 1.97, -2.0)).lerp(V((1.1, 1.87, -2.75)), t)
            r0 = .11 + .05 * (2 * t - 1) ** 2
            arm.append([p + V((0, r0 * math.cos(k * math.tau / 12), r0 * 2.6 * math.sin(k * math.tau / 12))) for k in range(12)])
        roll(arm, mid, (None, None), True)
        tube([(.3, back_(-2.4, 60).y - .02, -2.45), (.3, back_(-2.4, 60).y + .4, -2.55)], .008, steel, 6)
    z = LINES[-1][0]
    louvre(lambda x, v, h=0.: V((x, v, z - h)), -.24, .24, 1.16, 1.4, 4)
    lamp([(x, v, z) for x, v in ((-.2, 1.47), (.2, 1.47), (.2, 1.5), (-.2, 1.5))], ember, -Z, None, 0, .01)


def engine_lumen():
    """A pebble: a grey lip, a light body with a teal ring and a dark band of lights, a round nozzle."""
    c = DRUM
    n = 24
    rows = [(FRONT, .36), (-2.23, .4), (-2.32, .435), (-2.5, .462), (-2.8, .475), (-3.1, .478), (-3.4, .474), (-3.7, .46), (-3.95, .435), (-4.15, .405), (-4.32, .37)]
    r_at = lambda z: next(a + (b - a) * (z0 - z) / (z0 - z1) for (z0, a), (z1, b) in zip(rows, rows[1:]) if z >= z1) if z > rows[-1][0] else rows[-1][1]
    at, bands = cuts([z for z, _ in rows] + [-3.52, -3.6], [-2.62, -3.48, -3.84], .012, .016)
    loops = [ring_(c, r_at(z) - d_, z, n) for z, d_ in at]
    def paint(j, i):
        if bands[j] == 'joint':
            return night
        z = (at[j][0] + at[j + 1][0]) / 2
        return slate if z > -2.24 else mid if z > -2.62 else red if -3.62 < z < -3.48 else mid if z < -3.84 else shell
    skin(loops, paint, (c.x, c.y), True)
    # The mouth: a dark throat round a smooth cone.
    turned([(FRONT, .362), (-2.24, .33), (-2.5, .3)], night, n)
    for f in list(bm.faces)[-2 * n:]:
        f.normal_flip()
    add(flat(ring_(c, .31, -2.48, n), Z)[0], [tuple(range(n))], pitch)
    turned([(-2.12, .02), (-2.16, .08), (-2.28, .14), (-2.48, .17)], mid, 16, (mid, None))
    for k in range(10):
        a = 36 * k
        cube(V((c.x, c.y, -2.4)) + turn('Z', a) @ V((.24, 0, 0)), (.18, .014, .08), slate, 0, turn('Z', a))
    turned([(-4.28, .34), (-4.4, .355), (-4.48, .345), (-4.5, .33), (-4.5, .3)], slate, n)
    nozzle(.3)
    fn = lambda z, a, h=0.: V((c.x + (r_at(z) + h) * math.cos(math.radians(a)), c.y + (r_at(z) + h) * math.sin(math.radians(a)), z))
    for a in (-14, 194):
        drape(fn, span(-2.8, -3.3, 2), [a - 5, a + 5], night, .004)
        drape(fn, span(-2.83, -3.27, 2), [a - 2, a + 2], cyan, .008)
    hatch(fn, -2.76, -3.3, 22, 56, shell, 2, 3, .014)
    hatch(fn, -2.76, -3.3, 158, 124, shell, 2, 3, .014)
    louvre(fn, -3.94, -4.12, 30, 70, 4, 1)
    cube((c.x - .02, 1.42, -3.05), (.5, .14, 1.2), slate, .06, None, 2, True)
    cube((.84, 1.7, -2.9), (.3, .24, .9), slate, .06, None, 2, True)


def fin_lumen():
    """A curved blade, a dark joint and a teal tip."""
    rows = [(0, -2.72, -3.92, .05), (.06, -2.95, -3.92, .046), (.2, -3.2, -3.94, .042), (.38, -3.42, -4.0, .037), (.44, -3.48, -4.03, .036)]
    tip = [(.45, -3.49, -4.035, .036), (.56, -3.61, -4.1, .031), (.68, -3.77, -4.18, .026), (.76, -3.92, -4.24, .02), (.79, -4.04, -4.25, .012)]

    def blade(rows, color, cap=None):
        loops = []
        for k, a, b, t in rows:
            loops.append([on_fin(k, a + (b - a) * u, t * v) for u, v in ((0, 0), (.06, .55), (.22, .95), (.5, 1), (.85, .6), (1, 0), (.85, -.6), (.5, -1), (.22, -.95), (.06, -.55))])
        roll(loops, color, (None, cap), True)
    blade(rows, shell)
    blade([(.435, -3.48, -4.02, .031), (.455, -3.5, -4.03, .031)], night)
    blade(tip, red, red)
    for s in (1, -1):
        o = V((FIN_UP.y, -FIN_UP.x, 0)) * s
        lamp([on_fin(k, z, s * .034) for k, z in ((.24, -3.72), (.36, -3.78), (.36, -3.81), (.24, -3.75))], cyan, o, night, .008, .006, .004)


def canopy_lumen():
    """A bubble without a brace: a thin dark rail, a grey crown behind the pilot's head."""
    fan = [0, 9, 20, 32, 45, 58, 71, 84, 96, 109, 122, 135, 148, 160, 171, 180]
    pane_([.3, *DOME_Z[2:]], fan)
    canopy_foot(slate, .05, .016, .035)
    for h, c, flip in ((.012, slate, False), (-.024, night, True)):
        grid([[dome(z, a, h) for a in fan] for z in (.004, .15, .3)], c, (0, 1.7), True)
        if flip:
            for f in list(bm.faces)[-2 * (len(fan) - 1):]:
                f.normal_flip()
    p, o = along([(.315, a) for a in fan])
    bar(p, o, .045, night, .02, .03, night)
    p, o = along([(.16, a) for a in fan[1:-1]])
    bar(p, o, .03, red, .016, .0)
    with side():
        lamp([dome(.24 + b, 62 + a, .012) for b, a in ((.012, -9), (.012, 9), (-.012, 9), (-.012, -9))], cyan, dome_out(.24, 62), None, 0, .005)
        cube(dome(.62, 3, -.045), (.03, .05, .12), handle, .01)
    latch()


def leg_lumen(hip, ankle):
    """One smooth fairing over the ram, a teal cuff."""
    at, L, u, d, n = leg_frame(hip, ankle)
    tube([at(-.12, 0), at(.12, 0)], .055, night, 10, True)
    rows = []
    for v, w, h in ((-.05, .06, .04), (-.02, .1, .07), (L * .14, .115, .085), (L * .3, .11, .082), (L * .4, .1, .076), (L * .48, .095, .072), (L * .62, .078, .062), (L * .68, .06, .05)):
        rows.append([at(w * math.copysign(abs(math.cos(a)) ** .75, math.cos(a)), v, h * math.copysign(abs(math.sin(a)) ** .75, math.sin(a))) for a in [math.tau * (k + .5) / 14 for k in range(14)]])
    roll(rows, shell, (night, night), True, {0: slate, 1: slate, 4: red, 6: slate})
    tube([at(0, L * .64), at(0, L + .01)], .046, steel, 12, True)
    lamp([at(a, v, .087) for a, v in ((-.045, L * .2), (.045, L * .2), (.045, L * .25), (-.045, L * .25))], cyan, n, night, .008, .006)
    for s in (-1, 1):
        tube([at(s * .05, L * .5, -.05), at(s * .06, L * .96, -.02)], .014, steel, 8, True)


def pad_outline_lumen(k=1.):
    f = lambda c: math.copysign(abs(c) ** .6, c)
    return [(PAD[0] / 2 * k * f(math.sin(math.tau * (q + .5) / 16)), -PAD[1] / 2 * k * f(math.cos(math.tau * (q + .5) / 16))) for q in range(16)]


# ---- assembly -------------------------------------------------------------------------------
if __name__ == '__main__':
    with node('hull'):
        part('body')()
        nose_well()
        part('nose')()
        vent(LIFTS[0], .56, .5)
        with side():
            part('flanks')()
            part('wing')()
            part('sponson')()
            part('engine')()
            part('fin')()
        part('spine')()
        if MAKER != 'switchback':
            part('marks')()
    with node('canopy', HINGE):
        part('canopy')()
    with node('ladder', TOP):
        ladder()
    with node('ladder.low', KNEE, 'ladder'):
        ladder_low()
    with node('gear.n', NOSE_HIP):
        part('leg')(NOSE_HIP, NOSE_ANKLE)
    with node('foot.n', NOSE_ANKLE, 'gear.n'):
        foot(NOSE_ANKLE)
    for flip, name in ((False, 'l'), (True, 'r')):
        m = V((-1 if flip else 1, 1, 1))
        with node('gear.' + name, HIP * m):
            with placed((0, 0, 0), 0, flip):
                part('leg')(HIP, ANKLE)
        with node('foot.' + name, ANKLE * m, 'gear.' + name):
            with placed((0, 0, 0), 0, flip):
                foot(ANKLE)
    for name in LEAVES:
        for flip in ((False,) if '.n.' in name else (False, True)):
            a, b = leaf_hinge(name)
            m = V((-1 if flip else 1, 1, 1))
            with node(name.replace('.l.', '.r.') if flip else name, (a + b) / 2 * m):
                with placed((0, 0, 0), 0, flip):
                    before = set(bm.verts)
                    leaf(name)
                    axis, angle = swing(name, 1)
                    turn_ = Matrix.Rotation(math.radians(angle), 3, axis)
                    for v in set(bm.verts) - before:
                        v.co = a + turn_ @ (v.co - a)
    with node('strut', STRUT[0]):
        with side():
            tube([STRUT[0], STRUT[0].lerp(STRUT[1], .93)], .02, handle, 8, True)
    with node('strut.rod', STRUT[1], 'canopy'):
        with side():
            tube([STRUT[1], STRUT[1].lerp(STRUT[0], .93)], .011, steel, 8, True)
    with node('cockpit', cabin=True):
        tub()
        consoles()
        pedestal()
        dash()
        seat()
    with node('stick', JOINT, cabin=True):
        stick()
    with node('throttle', FORE, cabin=True):
        throttle()
    with node('screen.0', SCREEN, cabin=True):
        screen()
    with node('hud.0', HUD, cabin=True):
        head_up()
    leans['screen.0'] = LEAN

    if MAKER == 'lumen':        # the shared parts of its outside, in its own three values
        swap = {order.index(a): order.index(b) for a, b in ((cream, shell), (graphite, slate), (coal, night))}
        for f in bm.faces:
            if not f[book]:
                f.material_index = swap.get(f.material_index, f.material_index)

    for f in bm.faces:
        for v in f.verts:
            if not (-3.802 <= v.co.x <= 3.802 and -.001 <= v.co.y <= 3.001 and -4.502 <= v.co.z <= 4.525):
                raise SystemExit('SCOUT error: %s stands out of its box at %s' % (nodes[f[owner] - 1][0], v.co))


# ---- finishing ------------------------------------------------------------------------------
def density(name, b, at, ny, area):
    """The texels go to what is seen from near."""
    if name in ('stick', 'throttle'):
        return 3.
    if b:
        return .5 if at.y < 1.2 else 1.4 if at.z > 1.4 and at.y > 1.5 else 1.
    if name == 'canopy':
        return 1.8
    return .45 if ny < -.7 else .8 if area < .002 else 1.


def animate(o):
    """canopy: shut with the ladder folded, to open with it on the ground. gear: down to up."""
    down = math.degrees(math.atan2(FOOT.x - TOP.x, TOP.y - FOOT.y))
    aim = lambda v: math.degrees(math.atan2(v.z, v.y))              # about X, from straight up
    head = lambda k: HINGE + turn('X', -OPEN * k) @ (STRUT[1] - HINGE)
    rest = aim(STRUT[1] - STRUT[0])
    lift = lambda t: ease(min(1, max(0, t / 1.5)))
    clip('canopy', 2.4, [
        (o['canopy'], X, lambda t: -OPEN * lift(t)),
        (o['strut'], X, lambda t: aim(head(lift(t)) - STRUT[0]) - rest),
        (o['strut.rod'], X, lambda t: aim(head(lift(t)) - STRUT[0]) - rest + OPEN * lift(t)),
        (o['ladder'], Z, down, .5, 1.7), (o['ladder.low'], Z, -180, .9, 2.4)])
    # The leaves stand open, let the shoes by, and shut behind them.
    moves = [(o['gear.n'], X, -NOSE_UP, 0, FOLD), (o['foot.n'], X, NOSE_UP, 0, FOLD)]
    d0 = (ANKLE - HIP).normalized()
    d1 = V((.035, -.02, -1)).normalized()
    for name, s in (('l', 1), ('r', -1)):
        a, b = V((d0.x * s, d0.y, d0.z)), V((d1.x * s, d1.y, d1.z))
        axis, angle = a.cross(b).normalized(), math.degrees(a.angle(b))
        moves += [(o['gear.' + name], axis, angle, 0, FOLD), (o['foot.' + name], axis, -angle, 0, FOLD)]
    for name in LEAVES:
        axis, angle = swing(name, 1)
        moves.append((o[name], axis, -angle, SHUT, 2))
        if '.l.' in name:
            moves.append((o[name.replace('.l.', '.r.')], V((-axis.x, axis.y, axis.z)), angle, SHUT, 2))
    clip('gear', 2, moves)


NOSE_UP = math.degrees((NOSE_ANKLE - NOSE_HIP).angle(V((0, .01, 1))))
FOLD, SHUT = 1.5, 1.35      # seconds: the legs are up, the doors begin to shut


def deliver(objects):
    def empty(name, at, parent=None, aim=None):
        e = bpy.data.objects.new(name, None)
        bpy.context.collection.objects.link(e)
        if parent:
            e.parent = objects[parent]
        e.location = TURN @ (at - (dict((n, p) for n, p, _ in nodes)[parent] if parent else V()))
        if aim:
            e.rotation_mode = 'QUATERNION'
            e.rotation_quaternion = aim
        return e
    empty('seat.pilot', EYE)
    empty('grip.0', GRIP, 'stick')
    empty('fore.0', FORE, 'throttle')
    for i, s in enumerate((1, -1)):
        empty('engine.%d' % i, V((DRUM.x * s, DRUM.y, BACK)))
    for i, at in enumerate(LIFTS):
        empty('lift.%d' % i, at, aim=Matrix.Rotation(math.radians(90), 3, 'X').to_quaternion())
    animate(objects)
    path = write_glb(KEY)
    tris = sum(len(o.data.polygons) for o in objects.values())
    who = {'default': 'The scout as it comes, a ship for one, of no maker.',
           'switchback': 'The scout by the Switchback Cooperative, a ship for one.',
           'rivet': 'The scout by Rivet Works, a ship for one.',
           'lumen': 'The scout by Lumen Instruments, a ship for one.'}[MAKER]
    write_row(dict(id='ship.' + KEY.replace('_', '.'), file='ships/' + KEY + '.glb', tris=tris, license='CC0', source='tools/bpy/scout.py',
                   description=who + ' docs/SCOUT.md has the contract. -Z forward, origin on the ground. Modelled inside and out. Nodes: seat.pilot '
                               'at the eye, stick with grip.0, throttle with fore.0, screen.0 and hud.0 for the client to draw on, engine.0 and engine.1 '
                               'at the exhausts, lift.0 to lift.2 at the lift vents, +Z along the exhaust. Clips: canopy (shut with the ladder folded, '
                               'to open with it on the ground), gear (down to up, and the doors of its bays shut); they move different nodes. Paint and wear are baked.',
                   author='Space Adventure', pbr=True))
    print('SCOUT', MAKER, tris, 'triangles', path.stat().st_size // 1024, 'KB')


if __name__ == '__main__':
    finish_craft(KEY, 'Scout', deliver, page_uv, density, ('cockpit', 'stick', 'throttle'), aside=('ladder', 'door'), turns=('stick', 'throttle'),
                 shade=((.8, .45), (.7, .4)))
