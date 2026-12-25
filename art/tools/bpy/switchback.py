"""Utility shuttle of the Switchback Cooperative (ship.shuttle, docs/SHUTTLE.md "The model").

    LD_LIBRARY_PATH=/usr/lib/wsl/lib blender -b --factory-startup --python-exit-code 1 \
        --python art/tools/bpy/switchback.py [-- --draft] [-- --blend /absolute/Shuttle.blend]

Everything here is written in the vehicle's frame, in metres: +X to the left of who looks
ahead, +Y up, +Z ahead, origin on the ground. `side()` mirrors what is built inside it.

One mesh is built for the outside and one for the cabin. Each is unwrapped into an atlas,
baked (paint, wear, contact shade; the cabin also gets the light of its own lamps) and only
then cut into the nodes the client moves. --draft skips the bake and paints flat colours.
"""
import json
import math
import sys
from contextlib import contextmanager
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import tessellate_polygon

sys.path.insert(0, str(Path(__file__).resolve().parent))
from station_kit import art, bm, finish, materials, shape, tube  # noqa: E402  (empties the scene)
from cycles_gpu import cycles_device  # noqa: E402

DRAFT = '--draft' in sys.argv
V = Vector

red = finish('Oxide red', '85301f', .5)
redder = finish('Oxide red shade', '6b271b', .55)
cream = finish('Bone enamel', 'c3aa92', .5)
graphite = finish('Warm graphite', '685c54', .6, .1)
coal = finish('Coal', '463e39', .7)
pitch = finish('Pitch', '1b1918', .85)
wall = finish('Umber panel', '5c4e46', .66)
rib = finish('Umber rib', '453b38', .62, .1)
tread = finish('Tread plate', '57504d', .42, .5)
grit = finish('Grip mat', '2f2b2a', .8)
steel = finish('Bright steel', 'b5b0a8', .3, .85)
handle = finish('Handrail amber', 'e8950f', .42)
tan = finish('Tan leather', 'a9662c', .62)
tanner = finish('Tan leather seam', '86491c', .7)
strap = finish('Webbing orange', 'e0651b', .8)
web = finish('Webbing black', '2c2827', .85)
olive = finish('Olive canvas', '6c6a42', .88)
white = finish('Mark white', 'fbf6ee', .5)
crate = finish('Freight case', '4b4542', .5, .1)

# Lamps and screens: one small picture (paint_signals), one material. A lamp's face shows
# its whole cell, long side along u.
CELLS = ['amber', 'warm', 'cyan', 'ember', 'panel', 'horizon', 'chart', 'gauge',
         'gauge2', 'craft', 'buttons', 'aft', 'soft', 'green', 'port', 'spare']
lamps = {}
for cell in CELLS:
    lamps[cell] = finish('lamp ' + cell, {'cyan': '35d0ff', 'ember': 'ff4a1c', 'green': '9be04a'}.get(cell, 'ffab35'),
                         .4, light=2.5)
amber, warm, cyan, ember, panel = (lamps[c] for c in ('amber', 'warm', 'cyan', 'ember', 'panel'))
glass = finish('Canopy glass', '9fc4d6', .08)
order = list(materials)

done = bm.faces.layers.int.new('done')     # mirrored already
spot = bm.faces.layers.int.new('spot')     # put in its place already
owner = bm.faces.layers.int.new('owner')   # 1 + index into nodes
book = bm.faces.layers.int.new('book')     # 0 outside, 1 cabin
nodes = []   # (name, pivot, parent)


# ---- building -------------------------------------------------------------------------------

def add(points, faces, color, smooth=False):
    """Faces exactly as wound."""
    verts = [bm.verts.new(p) for p in points]
    index = order.index(color)
    for f in faces:
        face = bm.faces.new([verts[i] for i in f])
        face.material_index = index
        face.smooth = smooth


@contextmanager
def side():
    for f in bm.faces:
        f[done] = 1
    yield
    fresh = [f for f in bm.faces if not f[done]]
    geom = bmesh.ops.duplicate(bm, geom=fresh)['geom']
    for v in geom:
        if isinstance(v, bmesh.types.BMVert):
            v.co.x = -v.co.x
    bmesh.ops.reverse_faces(bm, faces=[f for f in geom if isinstance(f, bmesh.types.BMFace)])
    for f in bm.faces:
        f[done] = 1


@contextmanager
def placed(at, yaw=0, flip=False):
    """What is built inside was drawn round the origin: turn it and set it down at `at`."""
    for f in bm.faces:
        f[spot] = 1
    yield
    fresh = [f for f in bm.faces if not f[spot]]
    rot, at = turn('Y', yaw), V(at)
    for v in {v for f in fresh for v in f.verts}:
        if flip:
            v.co.x = -v.co.x
        v.co = rot @ v.co + at
    if flip:
        bmesh.ops.reverse_faces(bm, faces=fresh)


@contextmanager
def node(name, pivot=(0, 0, 0), parent=None, cabin=False):
    assert all(f[owner] for f in bm.faces)
    yield
    nodes.append((name, V(pivot), parent))
    for f in bm.faces:
        if not f[owner]:
            f[owner], f[book] = len(nodes), int(cabin)


def normal_of(points, out):
    n = V()
    for i, p in enumerate(points):
        q = points[(i + 1) % len(points)]
        n += (p - points[0]).cross(q - points[0])
    n.normalize()
    return n if n.dot(V(out)) > 0 else -n


def flat(points, out):
    """Points wound counter-clockwise about their normal, which looks along `out`."""
    points = [V(p) for p in points]
    n = normal_of(points, out)
    area = V()
    for i, p in enumerate(points):
        area += (p - points[0]).cross(points[(i + 1) % len(points)] - points[0])
    return (points if area.dot(n) > 0 else points[::-1]), n


def shrink(points, n, d):
    """Move every edge of a counter-clockwise polygon inward by d."""
    if not d:
        return list(points)
    out = []
    for i, p in enumerate(points):
        a = (p - points[i - 1]).normalized()
        b = (points[(i + 1) % len(points)] - p).normalized()
        na, nb = n.cross(a), n.cross(b)
        k = max(.25, 1 + na.dot(nb))
        out.append(p + (na + nb) * (d / k))
    return out


def rings(loops, color, cap=None, smooth=False):
    """Join loops of equal length, first to last."""
    m = len(loops[0])
    faces = [(j * m + i, j * m + (i + 1) % m, (j + 1) * m + (i + 1) % m, (j + 1) * m + i)
             for j in range(len(loops) - 1) for i in range(m)]
    pts = [p for loop in loops for p in loop]
    add(pts, faces, color, smooth)
    if cap:
        add(loops[-1], [tuple(range(m))], cap)


def plate(points, color, t=.05, out=(1, 0, 0), bevel=.018, inset=.012, lift=0):
    """An armour plate on a flat polygon. It has no underside."""
    pts, n = flat(points, out)
    base = [p + n * lift for p in shrink(pts, n, inset)]
    top = [p + n * (lift + t) for p in shrink(pts, n, inset + bevel)]
    rings([base, [p + n * (t - bevel) for p in base], top] if t > bevel * 1.01 else [base, top], color, cap=color)


def rim(points, width, color, t=.05, out=(1, 0, 0), bevel=.014, lift=0, floor=None):
    """A frame along a closed polygon, `width` wide inward. `floor` closes it with a colour."""
    pts, n = flat(points, out)
    inner = shrink(pts, n, width)
    up = n * lift
    rings([[p + up for p in pts],
           [p + up + n * (t - bevel) for p in pts],
           [p + up + n * t for p in shrink(pts, n, bevel)],
           [p + up + n * t for p in shrink(pts, n, width - bevel)],
           [p + up + n * (t - bevel) for p in inner],
           [p + up for p in inner]], color)
    if floor:
        add([p + up + n * .004 for p in inner], [tuple(range(len(inner)))], floor)
    return inner


def around(outer, inner, color, out):
    """The flat between two polygons with the same number of corners, in the same order."""
    outer, inner = [V(p) for p in outer], [V(p) for p in inner]
    n = normal_of(outer, out)
    m = len(outer)
    for i in range(m):
        k = (i + 1) % m
        f = [outer[i], outer[k], inner[k], inner[i]]
        f = [p for j, p in enumerate(f) if (p - f[j - 1]).length > 1e-5]
        if len(f) > 2:
            add(flat(f, n)[0], [tuple(range(len(f)))], color)


def stroke(path, width, color, t=.07, out=(1, 0, 0), bevel=.018, lift=0):
    """A flat brace of constant width along an open path."""
    path = [V(p) for p in path]
    n = V(out).normalized()
    left, right = [], []
    for i, p in enumerate(path):
        a = (p - path[i - 1]).normalized() if i else None
        b = (path[i + 1] - p).normalized() if i + 1 < len(path) else None
        na = n.cross(a or b).normalized()
        nb = n.cross(b or a).normalized()
        off = (na + nb) * (width / 2 / max(.3, 1 + na.dot(nb)))
        left.append(p + off)
        right.append(p - off)
    plate(right + left[::-1], color, t, out, bevel, 0, lift)


def quad(a, b, c, d, color, out):
    pts, _ = flat([a, b, c, d], out)
    add(pts, [(0, 1, 2, 3)], color)


def tri(a, b, c, color, out):
    pts, _ = flat([a, b, c], out)
    add(pts, [(0, 1, 2)], color)


def turn(axis, degrees):
    return Matrix.Rotation(math.radians(degrees), 3, axis)


def cube(at, size, color, bevel=0, rot=None, cuts=1, soft=False):
    at, half = V(at), V(size) / 2
    if max(size) < .21 or min(size) < .03:
        bevel = 0       # nobody sees it
    rot = rot or Matrix.Identity(3)
    pts = [at + rot @ V((a * half.x, b * half.y, c * half.z))
           for c in (-1, 1) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    shape(pts, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],
          color, bevel, cuts, soft)


def octagon(cx, cy, w, h, clip, z):
    w, h = w / 2, h / 2
    return [V((cx + a, cy + b, z)) for a, b in
            [(-w + clip, -h), (w - clip, -h), (w, -h + clip), (w, h - clip),
             (w - clip, h), (-w + clip, h), (-w, h - clip), (-w, -h + clip)]]


def onto(points2, fn):
    return [fn(*p) for p in points2]


def oct2(cu, cv, w, h, clip):
    return [(p.x, p.y) for p in octagon(cu, cv, w, h, clip, 0)]


def bolts(points, out, r=.028, color=graphite, t=.018):
    for p in points:
        n = V(out).normalized()
        u = n.orthogonal().normalized()
        w = n.cross(u)
        a = [V(p) + r * (math.cos(k * math.tau / 5) * u + math.sin(k * math.tau / 5) * w) for k in range(5)]
        rings([a, [q + n * t for q in a]], color, cap=color)


def lamp(points, color=amber, out=(1, 0, 0), frame=coal, border=.035, t=.03, lift=0):
    """A lit pane in a dark bezel."""
    if frame and border < .016:
        pts, n = flat(points, out)
        inner = shrink(pts, n, border)
        t = .006
        around([p + n * (lift + t * .45) for p in pts], [p + n * (lift + t * .45) for p in inner], frame, n)
    elif frame:
        inner = rim(points, border, frame, t, out, .01, lift)
    else:
        inner, _ = flat(points, out)
    _, n = flat(points, out)
    add([p + n * (lift + t * .45) for p in inner], [tuple(range(len(inner)))], color)


def mountain(at, u, v, size, out, color=white, lift=.004):
    """The cooperative's mark: three peaks as one folded ribbon."""
    at, u, v = V(at), V(u), V(v)
    mark = [(-1, -.5), (-.55, .08), (-.42, -.06), (0, .6), (.3, .12), (.44, .3), (1, -.5),
            (.82, -.5), (.44, .02), (.27, -.2), (0, .24), (-.4, -.36), (-.56, -.16), (-.82, -.5)]
    pts, n = flat([at + (u * a + v * b) * size for a, b in mark], out)
    add([q + n * lift for q in pts], [tuple(range(len(pts)))], color)


def rail(points, r=.035, color=handle, n=6):
    tube(points, r, color, n, True)


def grip(a, b, out, reach=.11, r=.034, color=handle):
    """A grab handle between two feet, standing off the wall."""
    a, b, o = V(a), V(b), V(out).normalized() * reach
    d = (b - a).normalized() * min(.09, (b - a).length / 4)
    rail([a, a + o * .75, a + o + d, b + o - d, b + o * .75, b], r, color)
    for p in (a, b):
        n = o.normalized()
        u = n.orthogonal().normalized()
        w = n.cross(u)
        ring = [p + .055 * (math.cos(k * math.tau / 6) * u + math.sin(k * math.tau / 6) * w) for k in range(6)]
        rings([ring, [q + n * .03 for q in ring]], coal, cap=coal)


# ---- the hull's lines -----------------------------------------------------------------------
BELLY, CHINE, SHOULDER, ROOF = (2.0, .85), (2.75, 1.5), (2.75, 3.75), (1.9, 4.75)
FORE = 2.3          # the main section begins here and runs aft
AFT = -7.86
FLOOR = 1.4


def side_x(z):
    pts = [(FORE, 2.75), (6.3, 2.3), (7.55, 1.86), (7.96, 1.4)]
    if z <= FORE:
        return 2.75
    for (a, x), (b, y) in zip(pts, pts[1:]):
        if z <= b:
            return x + (y - x) * (z - a) / (b - a)
    return pts[-1][1]


def flank(z, y):
    return V((side_x(z), y, z))


def slope(z, k):
    """The chamfer between shoulder and roof, k from 0 to 1."""
    return V((SHOULDER[0] + (ROOF[0] - SHOULDER[0]) * k, SHOULDER[1] + (ROOF[1] - SHOULDER[1]) * k, z))


SLOPE = V((1, .85, 0)).normalized()
# Greenhouse corners. Q lies in the plane of the other three, so the side window is flat.
WF, WB, WR = V((2.04, 2.42, 6.15)), V((2.68, 2.46, 2.95)), V((1.44, 4.1, 4.5))
_n = (WB - WF).cross(WR - WF)
WQ = V((0, 4.36, 2.95))
WQ.x = WF.x - (_n.y * (WQ.y - WF.y) + _n.z * (WQ.z - WF.z)) / _n.x
SIDEWAYS = _n.normalized() if _n.x > 0 else -_n.normalized()
AHEAD = (V((1, 0, 0)).cross(WR - V((WR.x, WF.y, WF.z)))).normalized()
AHEAD = AHEAD if AHEAD.z > 0 else -AHEAD


def pane(z, y):
    """A point of the greenhouse's side plane."""
    return V((WF.x - (_n.y * (y - WF.y) + _n.z * (z - WF.z)) / _n.x, y, z))



# ---- outside --------------------------------------------------------------------------------
WELLS = [(3.22, 5.66), (-6.86, -4.42)]      # where the legs fold away, z
LEGS = [4.1, -5.3]
WELL_TOP = 1.3


def hull_shell():
    with side():
        # Main section: flank, chamfer, half the roof.
        quad((*CHINE, FORE), (*SHOULDER, FORE), (*SHOULDER, AFT), (*CHINE, AFT), graphite, (1, 0, 0))
        quad((*SHOULDER, FORE), (*ROOF, FORE), (*ROOF, AFT), (*SHOULDER, AFT), graphite, SLOPE)
        quad((0, ROOF[1], FORE), (*ROOF, FORE), (*ROOF, AFT), (0, ROOF[1], AFT), coal, (0, 1, 0))
        # Lower tub ahead of it.
        tub = [(FORE, 2.0, .85, 1.5, 2.46), (6.3, 1.75, .9, 1.35, 2.3), (7.55, 1.3, .98, 1.28, 2.1), (7.96, 1.05, 1.08, 1.32, 1.95)]
        for (z0, b0, y0, c0, t0), (z1, b1, y1, c1, t1) in zip(tub, tub[1:]):
            x0, x1 = side_x(z0), side_x(z1)
            quad((x0, c0, z0), (x0, t0, z0), (x1, t1, z1), (x1, c1, z1), graphite, (1, 0, .2))
            if z0 > 6:
                quad((b0, y0, z0), (x0, c0, z0), (x1, c1, z1), (b1, y1, z1), graphite, (1, -1, 0))
                quad((0, y0, z0), (b0, y0, z0), (b1, y1, z1), (0, y1, z1), graphite, (0, -1, 0))
                quad((0, t0, z0), (x0, t0, z0), (x1, t1, z1), (0, t1, z1), graphite, (0, 1, 0))
        z, b, y, c, t = tub[-1]
        add([V((0, y, z)), V((b, y, z)), V((side_x(z), c, z)), V((side_x(z), t, z)), V((0, t, z))], [(0, 1, 2, 3, 4)], graphite)
        # Belly and lower chamfer, with the wells left out.
        spans = [(6.3, WELLS[0][1]), (WELLS[0][0], FORE), (FORE, WELLS[1][1]), (WELLS[1][0], AFT)]

        def low(z):
            k = max(0, (z - FORE) / (6.3 - FORE))
            return V((2.0 - .25 * k, .85 + .05 * k, z)), V((side_x(z), 1.5 - .15 * k, z))
        for z0, z1 in spans:
            (b0, c0), (b1, c1) = low(z0), low(z1)
            quad(b0, c0, c1, b1, graphite, (1, -1, 0))
            quad((0, b0.y, z0), b0, b1, (0, b1.y, z1), coal, (0, -1, 0))
        for z1, z0 in WELLS:
            z0, z1 = max(z0, z1), min(z0, z1)
            for z, face in ((z0, -1), (z1, 1)):
                b, c = low(z)
                add(flat([V((0, b.y, z)), b, c, V((side_x(z), WELL_TOP + .22, z)), V((2.04, WELL_TOP + .22, z)), V((2.04, WELL_TOP, z)), V((0, WELL_TOP, z))],
                         (0, 0, face))[0], [tuple(range(7))], pitch)
            quad((0, WELL_TOP, z0), (side_x(z0), WELL_TOP, z0), (side_x(z1), WELL_TOP, z1), (0, WELL_TOP, z1), pitch, (0, -1, 0))
            # Edge of the opening under the flank.
            (_, c0), (_, c1) = low(z0), low(z1)
            quad(c0, c1, (c1.x, WELL_TOP, z1), (c0.x, WELL_TOP, z0), pitch, (1, 0, 0))
            for z, out in ((z0, 1), (z1, -1)):      # its ends, past the chamfer
                b, c = low(z)
                tri(c, (c.x, WELL_TOP, z), b.lerp(c, (WELL_TOP - b.y) / (c.y - b.y)), pitch, (0, 0, out))
            stroke([c0 + V((-.02, -.02, 0)), c1 + V((-.02, -.02, 0))], .16, coal, .07, (1, -.1, 0))
        # The greenhouse behind and beside the glass.
        add(flat([WB, V((*SHOULDER, FORE)), WQ], (1, .4, .4))[0], [(0, 1, 2)], coal)
        add(flat([WB, V((2.75, 2.46, FORE)), V((*SHOULDER, FORE))], (1, 0, .2))[0], [(0, 1, 2)], coal)
        add(flat([WQ, V((*SHOULDER, FORE)), V((*ROOF, FORE))], (1, 1, 1))[0], [(0, 1, 2)], coal)
        quad((0, WQ.y, WQ.z), WQ, (*ROOF, FORE), (0, ROOF[1], FORE), coal, (0, 1, .5))
        quad((0, WR.y, WR.z), WR, WQ, (0, WQ.y, WQ.z), coal, (0, 1, .2))
        # Ledge from the tub's top edge to the foot of the glass.
        e6 = V((side_x(6.3), 2.3, 6.3))
        quad(V((2.75, 2.46, FORE)), WB, WF, e6, cream, (.5, 1, 0))
        quad((0, WF.y, WF.z), WF, e6, (0, 2.3, 6.3), coal, (0, 1, .4))


def glazing(sign, frame):
    """Glass with a frame on the side `sign` looks to: 1 outside, -1 inside."""
    wind = [V((-WF.x, WF.y, WF.z)), WF, WR, V((-WR.x, WR.y, WR.z))]
    n = AHEAD * sign
    inner = rim(wind, .13, frame, .07, n, .015)
    rim(inner, .07, coal, .045, n, .012)
    if sign > 0:
        pts, _ = flat(wind, n)
        add(shrink(pts, n, .19), [(0, 1, 2, 3)], glass)
    with side():
        window = onto([(5.78, 2.56), (3.5, 2.56), (3.14, 3.04), (3.55, 4.03), (4.49, 4.03)], pane)
        outer = [WF, pane(3.55, WF.y + (WB.y - WF.y) * .82), WB, WQ, WR]
        around(outer, window, frame, SIDEWAYS * sign)
        rim(window, .1, coal, .05, SIDEWAYS * sign, .012)
        if sign > 0:
            pts, _ = flat(window, SIDEWAYS)
            add(shrink(pts, SIDEWAYS, .07), [tuple(range(5))], glass)


def nose():
    # Hood: bone middle, red flanks, all as heavy plates.
    def hood(x, z):
        return V((x, 2.3 - (z - 6.3) * .16 if z < 7.55 else 2.1 - (z - 7.55) * .366, z))
    plate([hood(-.62, 6.42), hood(.62, 6.42), hood(.78, 7.5), hood(-.78, 7.5)], cream, .1, (0, 1, .2), .03)
    plate([hood(-.6, 7.56), hood(.6, 7.56), hood(.52, 7.94), hood(-.52, 7.94)], cream, .08, (0, 1, .4), .025)
    cube((0, 2.33, 6.4), (1.5, .1, .2), coal, .025, turn('X', 14))
    for k in range(4):
        cube((0, 2.42 - .02 * k, 6.52 + .07 * k), (.7, .02, .035), pitch)
    with side():
        plate([hood(.68, 6.4), hood(2.2, 6.4), hood(1.78, 7.5), hood(.84, 7.5)], red, .09, (0, 1, .2), .03)
        plate([hood(.64, 7.57), hood(1.74, 7.57), hood(1.33, 7.93), hood(.56, 7.93)], redder, .07, (0, 1, .4), .025)
        # Lamps in a deep graphite bumper.
        cube((1.0, 1.52, 7.88), (.92, .74, .26), graphite, .08)
        cube((1.0, 1.5, 7.985), (.6, .36, .1), coal, .04)
        lamp([(.76, 1.38, 8.03), (1.24, 1.38, 8.03), (1.24, 1.63, 8.03), (.76, 1.63, 8.03)], amber, (0, 0, 1), steel, .025, .02)
        # The corner plate and its red cheek with the running light.
        a, b = V((side_x(7.55), 1.36, 7.55)), V((side_x(7.96), 1.4, 7.96))
        plate([a, b, V((b.x, 1.9, b.z)), V((a.x, 2.04, a.z))], graphite, .06, (1, 0, 1), .02)
        n = (flank(7.5, 1) - flank(6.4, 1)).cross(V((0, 1, 0)))
        n = n if n.x > 0 else -n
        plate(onto([(7.5, 1.36), (7.5, 2.05), (6.36, 2.24), (6.36, 1.4)], flank), red, .07, n, .025)
        lamp(onto([(7.32, 1.68), (7.38, 1.78), (7.32, 1.88), (6.66, 1.96), (6.6, 1.86), (6.66, 1.76)], flank), cyan, n, coal, .045, .05, .07)
        # Tow eye.
        cube((.78, 1.08, 7.92), (.2, .2, .26), steel, .03)
        ring = [V((.78, .84 + .15 * math.cos(k * math.tau / 10), 8.0 - .02 + .0 + .13 * math.sin(k * math.tau / 10) - .05)) for k in range(9)]
        rail(ring, .035, handle)
    cube((0, 1.52, 7.92), (1.14, .64, .18), graphite, .05)
    cube((0, 1.6, 8.0), (.78, .17, .06), coal, .025)
    lamp([(-.33, 1.555, 8.02), (.33, 1.555, 8.02), (.33, 1.645, 8.02), (-.33, 1.645, 8.02)], cyan, (0, 0, 1), None)
    for k in range(3):
        cube((0, 1.3 + .045 * k, 8.01), (.7 - .1 * k, .02, .02), pitch)
    tube([(-.55, 1.08, 7.9), (.55, 1.08, 7.9)], .11, coal, 10)
    cube((0, 1.13, 7.72), (2.0, .16, .5), graphite, .05)


def visor():
    """The bone brow over the windscreen, and the roof step behind it."""
    a, b = 4.78, 2.98
    y0, y1 = 4.13, 4.4
    pts = [V((-1.5, y0, a)), V((1.5, y0, a)), V((1.86, y1 - .06, 3.55)), V((1.8, y1, b)), V((-1.8, y1, b)), V((-1.86, y1 - .06, 3.55))]
    n = normal_of(pts, (0, 1, 0))
    under = [p - n * .02 for p in pts]
    top = [p + n * .12 for p in pts]
    crown = [V((p.x * .86, p.y + (.32 if p.z > 4 else .25), p.z - (.2 if p.z > 4 else 0))) for p in pts]
    m = V((0, 4.2, 3.8))
    loops = [under, top, crown]
    for l0, l1 in zip(loops, loops[1:]):
        for i in range(6):
            k = (i + 1) % 6
            quad(l0[i], l0[k], l1[k], l1[i], cream, (l0[i] + l0[k]) / 2 - m + V((0, .1, 0)))
    add(flat(crown, (0, 1, 0))[0], [tuple(range(6))], cream)
    add(flat(under, (0, -1, 0))[0], [tuple(range(6))], coal)
    cube((0, 4.19, 4.79), (2.3, .15, .1), coal, .03)
    lamp([(-1.02, 4.15, 4.84), (1.02, 4.15, 4.84), (1.02, 4.23, 4.84), (-1.02, 4.23, 4.84)], cyan, (0, 0, 1), None)
    h = lambda z: 4.455 + (4.55 - z) * .135
    plate([(-.72, h(4.3), 4.3), (.72, h(4.3), 4.3), (.86, h(3.5), 3.5), (-.86, h(3.5), 3.5)], red, .07, (0, 1, .2), .025)
    with side():
        plate([(.98, h(4.25), 4.25), (1.2, h(4.25), 4.25), (1.36, h(3.6), 3.6), (1.02, h(3.6), 3.6)], coal, .04, (0, 1, .2), .02)


def truss():
    """Bone bracing over the step between cockpit and hold, dark between its members."""
    S, E = V((*SHOULDER, FORE)), V((*ROOF, FORE))
    low = V((2.75, 2.46, FORE))
    n1 = normal_of([WB, S, WQ], (1, .4, .4))
    n2 = normal_of([WQ, S, E], (1, 1, 1))
    m = WB.lerp(WQ, .56)
    for corners, n in (((WB, S, m), n1), ((m, S, WQ), n1), ((WQ, S, E), n2)):
        rim([p + n * .0 for p in corners], .13, cream, .12, n, .025)
    plate([WB, low, S], cream, .1, (1, 0, .2), .025, 0)
    stroke([WB + V((0, .06, 0)), WQ], .22, cream, .16, n1, .03, .0)
    # The hoop where the hold begins.
    stroke([V((*SHOULDER, FORE - .12)), V((*ROOF, FORE - .12))], .34, cream, .1, SLOPE, .03)
    stroke([flank(FORE - .13, 1.72), flank(FORE - .13, 3.8)], .3, cream, .1, (1, 0, 0), .03)
    # Belt along the ledge and down to the chin.
    nf = V((.1125, 0, 1)).cross(V((0, 1, 0)))
    nf = nf if nf.x > 0 else -nf
    stroke([flank(2.35, 2.36), flank(5.2, 2.2), flank(6.02, 1.4)], .34, cream, .1, nf, .03)
    bolts([flank(z, y) + nf.normalized() * .1 for z, y in ((5.15, 2.18), (4.2, 2.26), (3.2, 2.32), (5.85, 1.62))], nf)
    # Red cheek with the mark.
    red_pts = [(5.68, 1.46), (5.02, 2.06), (2.55, 2.16), (2.55, 1.46)]
    plate(onto(red_pts, flank), red, .06, nf, .02)
    ahead = (flank(4, 1) - flank(3, 1)).normalized()
    mountain(flank(3.85, 1.8) + nf.normalized() * .06, ahead, (0, 1, 0), .6, nf)
    bolts([flank(z, y) + nf.normalized() * .06 for z, y in ((5.4, 1.53), (2.65, 1.55), (2.65, 2.07), (4.95, 1.98))], nf, .022, redder)
    # Small vent in the upper face, as on the picture.
    c = (S + E + WQ) / 3
    lamp([c + V((.0, .0, .0)) + d for d in (V((.12, -.1, -.02)), V((-.02, .02, -.13)), V((-.14, .1, .0)), V((0, -.02, .12)))], panel, n2, coal, .03, .02)


def flanks():
    X = V((1, 0, 0))
    f = flank
    # Skirt armour along the bottom.
    for z0, z1 in ((2.2, .45), (.35, -1.75), (-1.85, -4.1)):
        plate(onto([(z0, 1.52), (z1, 1.52), (z1, 1.7), (z0, 1.7)], f), coal, .05, X)
        plate([V((2.05, .9, z0)), V((2.05, .9, z1)), V((2.72, 1.47, z1)), V((2.72, 1.47, z0))], graphite, .06, (1, -1.1, 0), .025)
    for z in (1.3, -.9, -3.0, -7.3):
        a, b = V((2.24, 1.055, 0)), V((2.5, 1.28, 0))
        lamp([a + V((0, 0, z - .22)), a + V((0, 0, z + .22)), b + V((0, 0, z + .22)), b + V((0, 0, z - .22))],
             amber, (1, -1.1, 0), coal, .05, .04, .06)
    # The big cargo door: a bone octagon, ribbed red leaf, amber lamps and handles.
    door = onto(oct2(0, 2.68, 3.5, 2.06, .4), f)
    inner = rim(door, .19, cream, .15, X, .035)
    rim(inner, .05, coal, .1, X, .012, floor=red)
    pts, _ = flat(inner, X)
    leaf = shrink(pts, X, .1)
    plate(leaf, red, .045, X, .02)
    for k in range(6):
        y = 1.98 + .27 * k
        w = 2.66 if .1 < k / 5 < .9 else 2.3
        cube((2.81, y, 0), (.075, .085, w), redder, .026)
    for y, up in ((3.61, 1), (1.76, -1)):
        lamp(onto([(-.5, y - .1), (.5, y - .1), (.62, y), (.5, y + .1), (-.5, y + .1), (-.62, y)], f), amber, X, coal, .045, .06, .13)
    for z in (1.62, -1.62):
        grip(f(z * .905, 2.2) + X * .14, f(z * .905, 3.2) + X * .14, X, .13, .042)
    bolts([f(z, y) + X * .15 for z in (-1.6, 1.6) for y in (2.05, 3.35)] + [f(z, y) + X * .15 for z in (-1.15, 1.15) for y in (1.75, 3.61)], X, .03, steel)
    # Portholes: four small lit boxes in a riveted red wall.
    for i, z in enumerate((-2.42, -3.12, -3.82, -4.52)):
        hole = oct2(z, 2.75, .54, .48, .11)
        wide = [(z + a * .323, 2.75 + b * .32) for a, b in ((-1, -1), (1, -1), (1, -1), (1, 1), (1, 1), (-1, 1), (-1, 1), (-1, -1))]
        around([f(*q) + X * .045 for q in wide], [f(*q) + X * .045 for q in hole], red, X)
        inner = rim(onto(hole, f), .06, coal, .085, X, .02, floor=pitch)
        lamp(onto([(z - .15, 2.71), (z + .15, 2.71), (z + .15, 2.83), (z - .15, 2.83)], f), amber, X, graphite, .02, .03, .005)
        plate(onto([(z + .335, 1.84), (z - .335, 1.84), (z - .335, 2.4), (z + .335, 2.4)] if i < 2 else
                   [(z + .335, 2.38), (z - .335, 2.38), (z - .335, 2.4), (z + .335, 2.4)], f), red, .045, X, .012, .006)
        plate(onto([(z + .335, 3.1), (z - .335, 3.1), (z - .335, 3.68), (z + .335, 3.68)], f), red, .045, X, .012, .006)
    bolts([f(z, y) + X * .045 for z in (-2.16, -2.86, -3.56, -4.26) for y in (3.17, 3.61)], X, .02, redder)
    # Red beside the door, front and back, and up to the aft block.
    plate(onto([(2.0, 1.76), (1.78, 1.76), (1.78, 3.68), (2.0, 3.68)], f), red, .045, X)
    plate(onto([(-1.8, 1.84), (-2.06, 1.84), (-2.06, 3.68), (-1.8, 3.68)], f), red, .045, X)
    plate(onto([(-4.9, 2.42), (-6.1, 2.42), (-6.1, 3.68), (-4.9, 3.68)], f), red, .045, X)
    # Bone line that climbs over the rear leg.
    stroke(onto([(-1.8, 1.76), (-3.55, 1.76), (-4.15, 2.3), (-5.9, 2.3), (-6.22, 2.62)], f), .15, cream, .1, X, .03)
    plate(onto([(-4.02, 1.55), (-4.3, 2.16), (-6.2, 2.16), (-6.2, 1.55)], f), coal, .05, X)
    plate(onto([(-4.5, 1.7), (-4.62, 2.05), (-5.95, 2.05), (-5.95, 1.7)], f), graphite, .06, X, .03, 0, .05)
    # Aft block: graphite wall with pressed octagons, hinges and long lamps.
    plate(onto([(-6.28, 1.56), (-7.84, 1.56), (-7.84, 3.72), (-6.28, 3.72)], f), graphite, .05, X, .03)
    for y in (1.98, 2.5, 3.02, 3.46):
        h = .42 if y < 3.3 else .3
        plate(onto(oct2(-7.06, y, .82, h, .12), f), coal, .035, X, .03, 0, .05)
    for z in (-6.48, -7.66):
        for a, b in ((1.95, 2.5), (2.56, 3.4)):
            lamp(onto([(z - .055, a), (z + .055, a), (z + .055, b), (z - .055, b)], f), amber, X, coal, .02, .03, .05)
    for y in (2.15, 3.3):
        cube((2.77, y, -6.28), (.14, .24, .3), graphite, .03)
        tube([(2.81, y - .15, -6.26), (2.81, y + .15, -6.26)], .045, steel, 6)
    for z in (-6.75, -7.06, -7.37):
        lamp(onto([(z - .12, 1.63), (z + .12, 1.63), (z + .12, 1.7), (z - .12, 1.7)], f), amber, X, None, 0, .04, .05)
    # The chamfer: red and bone shells in turn, on past the pods.
    for z0, z1, c, k0, k1 in ((1.98, .35, red, .06, .94), (.27, -1.85, cream, .1, .94), (-1.93, -2.75, red, .06, .94),
                              (-2.83, -4.6, cream, .1, .94), (-7.12, -7.68, red, .06, .94)):
        plate([slope(z0, k0), slope(z1, k0), slope(z1, k1), slope(z0, k1)], c, .1, SLOPE, .035)
    for z0, z1 in ((1.8, .6), (-.1, -1.5)):
        plate([slope(z0, .3), slope(z1, .3), slope(z1, .72), slope(z0, .72)], red if z0 > 1 else cream, .03, SLOPE, .02, 0, .1)
    # Eaves: a coal gutter under the chamfer.
    tube([(2.78, 3.75, 2.1), (2.78, 3.75, -6.2)], .055, coal, 6)


PIVOT = V((2.94, 4.2, -5.9))        # the shaft's end, in the pod's inner wall
POD = 3.8                           # middle of the pod, clear of all that stands out from the flank


def nacelle():
    """Twin intake pod, high at the rear. The client tilts it about the shaft until the
    exhausts point down, so every side of it is finished and none comes near the hull."""
    cx, cy = POD, PIVOT.y
    def ring(z, w, h, c, dy=0):
        return octagon(cx, cy + dy, w, h, c, z)
    def loft(rows, color):
        loops = [ring(*r) for r in rows]
        for l0, l1 in zip(loops, loops[1:]):
            for i in range(8):
                k = (i + 1) % 8
                mid = (l0[i] + l0[k]) / 2 - V((cx, cy, l0[i].z))
                quad(l0[i], l0[k], l1[k], l1[i], color, mid + V((0, 0, (l1[0].z - l0[0].z) * -.001)))
        return loops
    # Bone heads fore and aft, red and graphite between.
    loft([(-2.62, 1.6, 1.12, .3), (-2.76, 1.78, 1.3, .36), (-4.35, 1.78, 1.3, .36), (-4.45, 1.6, 1.12, .3)], cream)
    loft([(-4.4, 1.6, 1.12, .3), (-6.4, 1.6, 1.12, .3)], graphite)
    loft([(-6.32, 1.6, 1.12, .3), (-6.42, 1.78, 1.3, .36), (-7.5, 1.78, 1.3, .36), (-7.72, 1.6, 1.12, .3)], cream)
    top, out = cy + .56, cx + .8
    plate([(cx - .48, top, -4.52), (cx + .48, top, -4.52), (cx + .48, top, -6.3), (cx - .48, top, -6.3)], red, .08, (0, 1, 0), .03)
    plate([(out, cy - .2, -4.52), (out, cy + .24, -4.52), (out, cy + .24, -6.3), (out, cy - .2, -6.3)], red, .08, (1, 0, 0), .03)
    corner = V((1, 1, 0))
    plate([(cx + .53, top - .03, -4.55), (out - .03, cy + .29, -4.55), (out - .03, cy + .29, -6.27), (cx + .53, top - .03, -6.27)], redder, .06, corner, .02)
    lamp([(out, cy - .06, -5.0), (out, cy + .1, -5.0), (out, cy + .1, -5.62), (out, cy - .06, -5.62)], cyan, (1, 0, 0), coal, .045, .05, .08)
    # Its underside looks ahead when it is tilted, its inner side is seen over the hull.
    low, back = cy - .56, cx - .8
    plate([(cx - .48, low, -4.52), (cx + .48, low, -4.52), (cx + .48, low, -6.3), (cx - .48, low, -6.3)], red, .08, (0, -1, 0), .03)
    lamp([(cx - .3, low, -4.72), (cx + .3, low, -4.72), (cx + .3, low, -4.84), (cx - .3, low, -4.84)], amber, (0, -1, 0), coal, .04, .04, .08)
    for z in (-3.1, -3.55, -4.0, -6.75, -7.2):
        cube((cx, cy - .655, z), (.72, .05, .18), coal)
    plate([(back, cy - .2, -4.52), (back, cy + .24, -4.52), (back, cy + .24, -5.36), (back, cy - .2, -5.36)], red, .05, (-1, 0, 0), .02)
    drum(back + .02, PIVOT.x, .42, graphite)
    for z in (-3.1, -3.55, -4.0, -6.75, -7.2):
        cube((cx, cy + .655, z), (.72, .05, .18), coal, .015)
    plate([(cx + .05, cy + .65, -2.85), (cx + .5, cy + .65, -2.85), (cx + .5, cy + .65, -2.98), (cx + .05, cy + .65, -2.98)], red, .03, (0, 1, 0), .01)
    # Mouths: two octagons each end. A bone web between them, slats inside.
    for z, face in ((-2.62, 1), (-7.72, -1)):
        o = V((0, 0, face))
        outer = octagon(cx, cy, 1.6, 1.12, .3, z)
        add(flat(outer, o)[0], [tuple(range(8))], graphite)
        for s in (-1, 1):
            mouth = octagon(cx + s * .39, cy, .74, .84, .2, z)
            rim(mouth, .085, cream, .1, o, .03)
            deep = shrink(flat(mouth, o)[0], o, .085)
            rim(deep, .05, coal, .06, o, .012, floor=pitch)
            for k in range(5):
                cube((cx + s * .39, cy - .24 + k * .12, z + face * .03), (.5 if 0 < k < 4 else .42, .035, .07), graphite, 0, turn('X', 28 * face))
            v = [(cx + s * .39 + s * .335, cy - .17, z), (cx + s * .39 + s * .335, cy + .17, z),
                 (cx + s * .39 + s * .29, cy + .17, z), (cx + s * .39 + s * .29, cy - .17, z)]
            lamp(v, amber, o, None, 0, .02, .09)
            h = [(cx + s * .39 - .16, cy + .385, z), (cx + s * .39 + .16, cy + .385, z), (cx + s * .39 + .16, cy + .34, z), (cx + s * .39 - .16, cy + .34, z)]
            lamp(h, amber, o, None, 0, .02, .09)


def drum(x0, x1, r, color, n=14):
    """A round of the pivot, from x0 to its face at x1."""
    loop = lambda x, r: [V((x, PIVOT.y + r * math.cos(k * math.tau / n), PIVOT.z + r * math.sin(k * math.tau / n))) for k in range(n)]
    edge = .02 if x1 > x0 else -.02
    loops = [loop(x0, r), loop(x1 - edge, r), loop(x1, r - .02)]
    for l0, l1 in zip(loops, loops[1:]):
        for i in range(n):
            k = (i + 1) % n
            quad(l0[i], l0[k], l1[k], l1[i], color, (l0[i] + l0[k]) / 2 - V((l0[i].x, PIVOT.y, PIVOT.z)) + V((edge * .01, 0, 0)))
    add(flat(loops[-1], (edge, 0, 0))[0], [tuple(range(n))], color)


def pylon():
    """What carries the pod: a stepped shoulder on the chamfer, a bearing and the shaft."""
    _, y, z = PIVOT
    cube((2.36, y - .02, z), (.72, .74, 2.3), graphite, .07)
    cube((2.46, y, z), (.72, .9, 1.3), coal, .08)
    drum(2.8, 2.87, .5, steel)
    drum(2.86, 3.1, .3, handle)


def roof():
    y = ROOF[1]
    # Spine plates and the rack with its load.
    plate([(-1.6, y, 2.1), (1.6, y, 2.1), (1.6, y, 1.2), (-1.6, y, 1.2)], graphite, .1, (0, 1, 0), .03)
    cube((0, y + .1, -1.35), (3.1, .14, 4.9), graphite, .04)
    for z in [1.0 - .47 * k for k in range(11)]:
        cube((0, y + .185, z), (2.7, .05, .1), coal, .012)
    plate([(-1.7, y, -4.0), (1.7, y, -4.0), (1.7, y, -5.6), (-1.7, y, -5.6)], graphite, .1, (0, 1, 0), .03)
    plate([(-1.7, y, -5.7), (1.7, y, -5.7), (1.7, y, -7.2), (-1.7, y, -7.2)], coal, .1, (0, 1, 0), .03)
    plate([(-.62, y + .1, -4.2), (.62, y + .1, -4.2), (.62, y + .1, -5.4), (-.62, y + .1, -5.4)], red, .06, (0, 1, 0), .02)
    for k in range(5):
        cube((0, y + .13, -5.95 - .24 * k), (2.2, .07, .09), pitch, .012)
    with side():
        x = 1.48
        for a, b in ((1.95, 1.2), (.95, -1.55), (-1.75, -3.75)):
            hi = y + (.34 if a > 1.5 else .56)
            rail([(x, y + .12, a), (x, hi - .08, a), (x, hi, a - .08), (x, hi, b + .08), (x, hi - .08, b), (x, y + .12, b)], .042)
            for z in ([] if a > 1.5 else [a - (a - b) / 3, b + (a - b) / 3]):
                tube([(x, y + .12, z), (x, hi, z)], .036, handle, 6)
        for z in (.95, -1.55, -1.75, -3.75):
            cube((x, y + .18, z), (.13, .1, .13), coal, .02)
    # Canvas roll.
    prof = octagon(0, 0, 1.15, 1.7, .36, 0)
    loops = []
    base = y + .22
    for z, k in ((.25, .8), (.12, .97), (-.35, 1), (-1.2, 1), (-1.42, .97), (-1.55, .8)):
        loops.append([V((p.y * k, base + .5 + p.x * k * .86, z)) for p in prof])
    pts = [p for l in loops for p in l]
    faces = [tuple(range(8)), tuple(range(len(pts) - 8, len(pts)))]
    for j in range(len(loops) - 1):
        for i in range(8):
            a, b = j * 8 + i, j * 8 + (i + 1) % 8
            faces.append((a, b, b + 8, a + 8))
    shape(pts, faces, olive, .03, 1, False)
    for z in (-.12, -1.12):
        loop = [V((p.y * 1.025, base + .5 + p.x * .9, 0)) for p in prof]
        for i in range(8):
            a, b = loop[i], loop[(i + 1) % 8]
            m = (a + b) / 2
            d = (b - a)
            ang = math.degrees(math.atan2(d.y, d.x))
            cube((m.x, m.y, z), (d.length + .02, .035, .12), tan, 0, turn('Z', ang))
    cube((0, base + .52, .27), (.8, .4, .1), olive, .03)
    cube((.86, base + .42, -.62), (.1, .34, .42), olive, .03)
    cube((-.86, base + .42, -.62), (.1, .34, .42), olive, .03)
    # Two hard cases behind it.
    cube((0, base + .43, -2.6), (2.0, .84, 1.75), crate, .1)
    cube((0, base + .62, -2.6), (2.05, .07, 1.8), graphite, .02)
    for s in (-1, 1):
        for z in (-2.12, -3.08):
            cube((s * 1.03, base + .6, z), (.06, .3, .16), handle, .02)
            cube((s * 1.05, base + .47, z), (.06, .12, .2), handle, .02)
        for z in (-1.75, -3.45):
            cube((s * .72, base + .43, z), (.16, .86, .1), graphite, .025)
        cube((s * .55, base + .6, -3.5), (.16, .3, .06), handle, .02)


def aft_ring():
    Z, O = AFT, V((0, 0, -1))
    # Contour of the hull, the wide octagon inside it, and the frame of the opening itself.
    out = [(BELLY[0], BELLY[1]), CHINE, SHOULDER, ROOF]
    contour = [V((x, y, Z)) for x, y in out] + [V((-x, y, Z)) for x, y in reversed(out)]
    mouth = [(1.74, 1.12), (2.02, 1.42), (2.02, 3.62), (1.4, 4.34)]
    wide = [V((x, y, Z)) for x, y in mouth] + [V((-x, y, Z)) for x, y in reversed(mouth)]
    around(contour, wide, graphite, O)
    back = [V((x, y, -7.7)) for x, y in mouth] + [V((-x, y, -7.7)) for x, y in reversed(mouth)]
    m = V((0, 2.7, 0))
    for i in range(8):
        k = (i + 1) % 8
        mid = (wide[i] + wide[k]) / 2
        quad(wide[i], wide[k], back[k], back[i], coal, (m.x - mid.x, m.y - mid.y, 0))
    # The seat the closed ramp lies in: 3.44 wide, up to 4.11.
    seat = [V((1.72, 1.12, -7.7)), V((1.72, 1.3, -7.7)), V((1.72, 4.0, -7.7)), V((1.4, 4.12, -7.7))]
    seat = [V((1.72, 1.12, -7.7)), V((1.72, 1.42, -7.7)), V((1.72, 4.11, -7.7)), V((.9, 4.11, -7.7))]
    seat += [V((-p.x, p.y, p.z)) for p in reversed(seat)]
    around(back, seat, cream, O)
    quad((-1.72, 4.11, -7.7), (1.72, 4.11, -7.7), (1.72, 4.11, -7.3), (-1.72, 4.11, -7.3), coal, (0, -1, 0))
    with side():
        quad((1.72, 1.12, -7.7), (1.72, 4.11, -7.7), (1.72, 4.11, -7.3), (1.72, 1.12, -7.3), coal, (-1, 0, 0))
        # Rim armour: graphite cheeks, red shoulders.
        stroke([V((2.38, 1.35, Z)), V((2.38, 3.62, Z)), V((1.62, 4.55, Z)), V((.7, 4.55, Z))], .6, graphite, .1, O, .04)
        plate([V((2.02, .9, Z)), V((2.7, 1.5, Z)), V((2.7, 1.9, Z)), V((2.1, 1.35, Z)), V((1.76, 1.05, Z))], coal, .08, O, .02, .012, .02)
        for a, b, w in ((2.2, 3.35, .13), (1.62, 1.98, .11)):
            x = 2.4
            lamp([(x - w, a, Z), (x + w, a, Z), (x + w, b, Z), (x - w, b, Z)], amber, O, coal, .06, .04, .1)
        for y in (2.08, 3.5):
            cube((2.4, y, Z - .1), (.4, .09, .07), coal, .02)
        lamp([(1.42, 4.6, Z), (1.02, 4.6, Z), (1.02, 4.5, Z), (1.42, 4.5, Z)], amber, O, coal, .03, .03, .1)
        # The bone post at the edge, with its handle.
        plate([V((1.735, 1.5, -7.7)), V((1.99, 1.5, -7.7)), V((1.99, 3.62, -7.7)), V((1.735, 3.9, -7.7))], cream, .05, O, .015)
        grip((1.87, 2.25, -7.75), (1.87, 3.3, -7.75), O, .1, .038)
        bolts([V((1.79, y, -7.75)) for y in (1.7, 2.05, 3.45)], O, .022, steel)
        # Shoulder shells wrap the edge above the pods' roots.
        for z0, z1 in ((-7.74, -8.0),):
            a, b = V((*SHOULDER, 0)), V((*ROOF, 0))
            p = [a + (b - a) * .18, a + (b - a) * .98]
            for q0, q1, c in ((p[0], p[1], red),):
                o = SLOPE * .1
                shape([q + V((0, 0, z)) + d for z in (z0, z1) for q, d in ((q0, -o), (q1, -o), (q1, o), (q0, o))],
                      [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], c, .03)
    cube((0, 4.74, -7.87), (2.0, .2, .26), cream, .04)
    with side():
        cube((1.45, 4.74, -7.87), (.92, .2, .26), red, .04)
    cube((0, 4.56, Z - .08), (1.5, .16, .1), coal, .04)
    lamp([(-.56, 4.52, Z - .135), (.56, 4.52, Z - .135), (.56, 4.6, Z - .135), (-.56, 4.6, Z - .135)], cyan, O, None, 0, .005)
    # Sill under the ramp's hinge.
    quad((-1.74, 1.12, Z), (1.74, 1.12, Z), (1.74, 1.12, -7.62), (-1.74, 1.12, -7.62), coal, (0, 1, 0))
    quad((-1.74, 1.12, -7.62), (1.74, 1.12, -7.62), (1.74, 1.4, -7.62), (-1.74, 1.4, -7.62), coal, O)
    plate([(-1.5, .9, Z), (1.5, .9, Z), (1.5, 1.08, Z), (-1.5, 1.08, Z)], coal, .06, O)
    for x in (-.8, 0, .8):
        lamp([(x - .2, .95, Z), (x + .2, .95, Z), (x + .2, 1.02, Z), (x - .2, 1.02, Z)], amber, O, None, 0, .02, .06)


def underside():
    for z0, z1 in ((2.9, .9), (.7, -1.4), (-1.6, -4.1)):
        plate([(-1.8, .85, z0), (1.8, .85, z0), (1.8, .85, z1), (-1.8, .85, z1)], coal, .05, (0, -1, 0), .02)
        plate([(-.7, .8, z0 - .2), (.7, .8, z0 - .2), (.7, .8, z1 + .2), (-.7, .8, z1 + .2)], graphite, .05, (0, -1, 0), .02)
    with side():
        tube([(1.2, .82, 2.8), (1.2, .82, -4.0)], .06, steel, 6)


# ---- moving parts ---------------------------------------------------------------------------
TILT = math.atan2(1.4, 4.2)
MAIN = 2.69                         # the ramp's first leaf; the rest is the lip
REACH = math.hypot(1.4, 4.2) - MAIN
LIFT = .09                          # the lip's hinge stands this far over the deck


def on_ramp(x, up, along):
    """Ramp coordinates: x across, `up` off the walking surface, `along` from the hinge."""
    return V((x, 1.4 - math.sin(TILT) * along + math.cos(TILT) * up,
              -7.6 - math.cos(TILT) * along - math.sin(TILT) * up))


LEAN = Matrix.Rotation(-TILT, 3, 'X')
UP = on_ramp(0, 1, 0) - on_ramp(0, 0, 0)


def ramp_cube(x, up, along, size, color, bevel=0):
    cube(on_ramp(x, up, along), size, color, bevel, Matrix.Rotation(-TILT, 3, 'X'))


def tread_rows(first, last, n, half):
    step = (last - first) / n
    for k in range(n):
        a, b = first + step * k + .035, first + step * (k + 1) - .035
        pts = [(-half + .07, a), (half - .07, a), (half, a + .06), (half, b - .06), (half - .07, b), (-half + .07, b), (-half, b - .06), (-half, a + .06)]
        plate([on_ramp(x, 0, s) for x, s in pts], grit, .012, UP, .012, 0, .001)


def ramp():
    t = .13
    a, b = .0, MAIN
    corner = lambda x, u, s: on_ramp(x, u, s)
    w = 1.7
    shape([corner(x, u, s) for s in (a, b) for x, u in ((-w, -t), (w, -t), (w, 0), (-w, 0))],
          [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], tread, .012)
    tread_rows(.1, MAIN - .04, 7, 1.18)
    with side():
        # Edge light strips and curbs.
        for s0, s1 in ((.18, .78), (.98, 1.58), (1.78, 2.38)):
            lamp([on_ramp(1.3, 0, s0), on_ramp(1.42, 0, s0), on_ramp(1.42, 0, s1), on_ramp(1.3, 0, s1)], amber, UP, coal, .025, .02)
        ramp_cube(1.64, .02, MAIN / 2, (.12, .06, MAIN - .02), graphite, .015)
        for s in (.12, 1.35, 2.5):
            ramp_cube(1.64, -.02, s, (.15, .12, .2), coal, .02)
        # Knuckles of the lip.
        ramp_cube(1.52, .05, MAIN - .07, (.1, .11, .13), steel, .015)
    # Outer face. Shut, this is the ship's stern: a pressed octagon between long lamps.
    dn = -UP
    face = lambda pts: [on_ramp(x, -t, s) for x, s in pts]
    plate(face([(-1.66, .05), (1.66, .05), (1.66, 2.2), (1.2, 2.64), (-1.2, 2.64), (-1.66, 2.2)]), graphite, .05, dn, .03, 0)
    ring = face([(-.86, .22), (.86, .22), (1.08, .44), (1.08, 2.02), (.72, 2.44), (-.72, 2.44), (-1.08, 2.02), (-1.08, .44)])
    rim([p + dn * .05 for p in ring], .09, coal, .05, dn, .02)
    for i, s in enumerate((.62, 1.12, 1.62, 2.1)):
        half = .86 if i < 3 else .7
        pts = [(-half + .12, s - .2), (half - .12, s - .2), (half, s - .08), (half, s + .08), (half - .12, s + .2), (-half + .12, s + .2), (-half, s + .08), (-half, s - .08)]
        plate([p + dn * .05 for p in face(pts)], coal, .035, dn, .03, 0)
    with side():
        for s0, s1 in ((.3, .95), (1.02, 2.1)):
            lamp([p + dn * .05 for p in face([(1.28, s0), (1.42, s0), (1.42, s1), (1.28, s1)])], amber, dn, coal, .03, .03)
        cube(on_ramp(1.2, -t - .06, 2.42), (.3, .06, .08), steel, .015, Matrix.Rotation(-TILT, 3, 'X'))
    lamp([p + dn * .05 for p in face([(-.3, .1), (.3, .1), (.3, .17), (-.3, .17)])], amber, dn, None, 0, .02)


def lip():
    # A wedge: its walking side carries the ramp's line to the ground, its underside lies on it.
    w, s0, s1 = 1.7, MAIN, MAIN + REACH
    def under(s):
        y = on_ramp(0, 0, s).y
        return -min(.1, max(.008, y / math.cos(TILT)))
    ks = [s0 + .008, s0 + REACH * .72, s1]
    pts, faces = [], []
    for s in ks:
        for x, u in ((-w, under(s)), (w, under(s)), (w, 0), (-w, 0)):
            pts.append(on_ramp(x, u, s))
    faces = [(0, 1, 2, 3), (8, 9, 10, 11)]
    for j in (0, 4):
        for i in range(4):
            k = (i + 1) % 4
            faces.append((j + i, j + k, j + k + 4, j + i + 4))
    shape(pts, faces, tread)
    tread_rows(MAIN + .04, MAIN + REACH - .3, 3, 1.18)
    # Hazard bar at the foot.
    z0, z1 = MAIN + REACH - .24, MAIN + REACH - .1
    add(flat([on_ramp(x, .004, s) for x, s in ((-1.5, z0), (1.5, z0), (1.5, z1), (-1.5, z1))], UP)[0], [(0, 1, 2, 3)], coal)
    for k in range(9):
        x = -1.4 + k * .33
        add(flat([on_ramp(x + a, .008, s) for a, s in ((0, z0), (.17, z0), (.24, z1), (.07, z1))], UP)[0], [(0, 1, 2, 3)], handle)
    # Its underside is the cabin's aft wall in flight.
    dn = -UP
    low = lambda pts: [on_ramp(x, under(s), s) for x, s in pts]
    for s in (MAIN + .42, MAIN + .92):
        plate(low([(-.98, s - .2), (.98, s - .2), (1.1, s - .08), (1.1, s + .08), (.98, s + .2), (-.98, s + .2), (-1.1, s + .08), (-1.1, s - .08)]), coal, .02, dn, .012, 0)
    lamp(low([(-.5, MAIN + .08), (.5, MAIN + .08), (.5, MAIN + .15), (-.5, MAIN + .15)]), cyan, dn, None, 0, .02)
    with side():
        lamp(low([(1.3, MAIN + .2), (1.4, MAIN + .2), (1.4, MAIN + 1.1), (1.3, MAIN + 1.1)]), amber, dn, None, 0, .02)
        for a, b in ((.12, .68), (.86, 1.42)):
            lamp([on_ramp(1.3, 0, MAIN + a), on_ramp(1.42, 0, MAIN + a), on_ramp(1.42, 0, MAIN + b), on_ramp(1.3, 0, MAIN + b)], amber, UP, coal, .025, .02)
        ramp_cube(1.52, .05, MAIN + .07, (.1, .11, .13), steel, .015)


def ramp_rail(s):
    """Rails stand on the first leaf and fold flat on it before it closes."""
    x = 1.6 * s
    h = .95
    posts = (.22, 1.25, 2.28)
    top = lambda a, u=h: on_ramp(x, 0, a) + V((0, u, 0))
    rail([top(posts[0], .04), top(posts[0], h - .1), top(posts[0] + .08, h), top(posts[2] - .1, h), top(posts[2], h - .12), top(posts[2], .04)], .036)
    tube([top(posts[1], .04), top(posts[1])], .032, handle, 8)
    for a in posts:
        cube(top(a, .07), (.1, .1, .12), steel, .02)


HIP = (2.4, 1.12)
ANKLE = (3.14, .36)
SHIN = V((ANKLE[0] - HIP[0], ANKLE[1] - HIP[1], 0))


def leg(z, lean):
    """Bone frame with two hydraulic struts. `lean` tips it toward the ship's end."""
    d = SHIN.normalized()
    n = V((-d.y, d.x, 0))            # outward and up
    n = n if n.x > 0 else -n
    L = SHIN.length
    at = lambda u, v, h=0: V((HIP[0], HIP[1], z)) + d * v + V((0, 0, u + lean * .34 * v / L)) + n * h
    outer = [at(-.7, -.1), at(.7, -.1), at(.92, L * .55), at(1.0, L + .1), at(-1.0, L + .1), at(-.92, L * .55)]
    inner = [at(-.38, .1), at(.38, .1), at(.54, L * .55), at(.6, L - .04), at(-.6, L - .04), at(-.54, L * .55)]
    for sign, h in ((1, .13), (-1, .13)):
        around([p + n * sign * h for p in outer], [p + n * sign * h for p in inner], cream, n * sign)
    c = at(0, L / 2)
    for i in range(6):
        k = (i + 1) % 6
        for loop, sgn in ((outer, 1), (inner, -1)):
            mid = (loop[i] + loop[k]) / 2 - c
            quad(loop[i] - n * .13, loop[k] - n * .13, loop[k] + n * .13, loop[i] + n * .13, cream, mid * sgn)
    # A raised web on the frame, for the light to catch.
    for s in (-1, 1):
        stroke([at(s * .56, .02, .13), at(s * .74, L * .55, .13), at(s * .8, L, .13)], .2, cream, .04, n, .02)
        bolts([at(s * .56, .03, .17), at(s * .79, L * .95, .17)], n, .055, graphite, .03)
        # Struts lean with the frame: amber collars, bright rod.
        a, b = at(s * .18, -.02, .03), at(s * .23, L + .05, .03)
        e = b - a
        tube([a, a + e * .34], .1, handle, 10, True)
        tube([a + e * .3, a + e * .78], .064, steel, 10, True)
        tube([a + e * .72, b], .112, handle, 10, True)
        tube([a + e * .33, a + e * .37], .118, coal, 10)
        tube([a + e * .7, a + e * .74], .126, coal, 10)
    cube(at(0, -.02), (.3, .3, 1.24), coal, .05, turn('Z', math.degrees(math.atan2(d.y, d.x))))


def foot(z, lean):
    cx, cz = ANKLE[0] + .06, z + lean * .34
    w, l = 1.4, 2.3
    def ring(k, y, c=.42):
        a, b = w / 2 * k[0], l / 2 * k[1]
        return [V((cx + x, y, cz + q)) for x, q in ((-a + c, -b), (a - c, -b), (a, -b + c), (a, b - c), (a - c, b), (-a + c, b), (-a, b - c), (-a, -b + c))]
    loops = [ring((.96, .96), .0), ring((1, 1), .06), ring((1, 1), .16), ring((.8, .84), .24, .34), ring((.78, .82), .3, .33)]
    m = V((cx, 0, cz))
    for j, (l0, l1) in enumerate(zip(loops, loops[1:])):
        for i in range(8):
            k = (i + 1) % 8
            mid = (l0[i] + l0[k]) / 2 - m
            quad(l0[i], l0[k], l1[k], l1[i], coal if j != 2 else graphite, V((mid.x, .2 if j == 2 else 0, mid.z)))
    add(flat(loops[-1], (0, 1, 0))[0], [tuple(range(8))], graphite)
    add(flat(loops[0], (0, -1, 0))[0], [tuple(range(8))], pitch)
    cube((cx - .02, .34, cz), (.6, .16, 1.9), coal, .04)
    # Lamp and hazard bars on the slanted top, all round.
    for (nx, nz, half, run) in ((1, 0, w / 2, .5), (0, 1, l / 2, .22), (0, -1, l / 2, .22)):
        n = V((nx, .9 if nx else .55, nz)).normalized()
        u = V((nz, 0, -nx)) if nx == 0 else V((0, 0, 1))
        a, b = V((cx + nx * w / 2, .165, cz + nz * l / 2)), V((cx + nx * w / 2 * .8, .24, cz + nz * l / 2 * .84))
        n = normal_of([a - u, a + u, b + u, b - u], (nx, 1, nz))
        p = lambda t, k: a + (b - a) * k + u * t
        if nx:
            lamp([p(-.62, .2), p(-.12, .2), p(-.12, .8), p(-.62, .8)], amber, n, None, 0, .02)
            for k in range(3):
                t = .1 + k * .19
                add([q + n * .006 for q in flat([p(t, .12), p(t + .11, .12), p(t + .16, .88), p(t + .05, .88)], n)[0]], [(0, 1, 2, 3)], handle)
        else:
            for k in range(3):
                t = -.26 + k * .19
                add([q + n * .006 for q in flat([p(t, .12), p(t + .11, .12), p(t + .16, .88), p(t + .05, .88)], n)[0]], [(0, 1, 2, 3)], handle)


# ---- cabin ----------------------------------------------------------------------------------
IN = [(2.0, FLOOR), (2.0, 3.3), (1.2, 4.2)]     # half of the cabin's section
END, FRONT = -7.3, 3.0
RIBS = [END + (FRONT - END) / 7 * k for k in range(8)]
INWARD = V((-(4.2 - 3.3), -.8, 0)).normalized()  # off the sloping panel, into the cabin
GATE = [(1.2, FLOOR), (1.2, 3.2), (.76, 3.66)]   # opening to the cockpit


def section(half, z):
    return [V((x, y, z)) for x, y in half] + [V((-x, y, z)) for x, y in reversed(half)]


def arch(half, z0, z1, depth, color, bevel=.03):
    """A rib that follows a section, `depth` proud of it, open at the floor."""
    outer = [V((x, y, 0)) for x, y in half] + [V((-x, y, 0)) for x, y in reversed(half)]
    n = V((0, 0, 1))
    ext = [V((outer[0].x, FLOOR - 1, 0))] + outer[1:-1] + [V((outer[-1].x, FLOOR - 1, 0))]
    pts, _ = flat(ext, n)
    def inset(d):
        ring = shrink(pts, n, d)
        ring = [p for p in ring]
        out = []
        for p in ring:
            q = p.copy()
            if q.y < FLOOR:
                q.y = FLOOR
            out.append(q)
        return sorted(out, key=lambda p: math.atan2(p.x, p.y - 2.2))
    a, b, c = inset(0), inset(depth - bevel), inset(depth)
    m = V((0, 2.6, 0))
    rows = [(a, z0), (b, z0), (c, z0 + bevel), (c, z1 - bevel), (b, z1), (a, z1)]
    for r, ((l0, w0), (l1, w1)) in enumerate(zip(rows, rows[1:])):
        for i in range(5):
            q = [l0[i] + n * w0, l0[i + 1] + n * w0, l1[i + 1] + n * w1, l1[i] + n * w1]
            mid = (l0[i] + l0[i + 1]) / 2
            want = {0: V((0, 0, -1)), 4: V((0, 0, 1))}.get(r, m - mid)
            pts4, _ = flat(q, want)
            add(pts4, [(0, 1, 2, 3)], color)


def liner():
    # Floor, walls, slopes and ceiling, all looking in.
    quad((-2, FLOOR, -7.62), (2, FLOOR, -7.62), (2, FLOOR, FRONT + .1), (-2, FLOOR, FRONT + .1), coal, (0, 1, 0))
    quad((-1.2, 4.2, END), (1.2, 4.2, END), (1.2, 4.2, FRONT), (-1.2, 4.2, FRONT), rib, (0, -1, 0))
    with side():
        quad((2, FLOOR, END), (2, 3.3, END), (2, 3.3, FRONT), (2, FLOOR, FRONT), rib, (-1, 0, 0))
        quad((2, 3.3, END), (1.2, 4.2, END), (1.2, 4.2, FRONT), (2, 3.3, FRONT), rib, INWARD)
        for z0, z1 in zip(RIBS, RIBS[1:]):
            a, b, m = z0 + .16, z1 - .16, (z0 + z1) / 2
            # Wall panels, pressed twice.
            for y0, y1 in ((1.5, 2.28), (2.36, 3.22)):
                plate([(2, y0, a), (2, y1, a), (2, y1, b), (2, y0, b)], wall, .035, (-1, 0, 0), .02)
                plate([(1.965, y0 + .1, a + .12), (1.965, y1 - .1, a + .12), (1.965, y1 - .1, b - .12), (1.965, y0 + .1, b - .12)], wall, .02, (-1, 0, 0), .015)
            # The sloping panel with its lamp.
            c = lambda k, z: V((2 - .8 * k, 3.3 + .9 * k, z))
            plate([c(.06, a), c(.94, a), c(.94, b), c(.06, b)], wall, .035, INWARD, .02)
            lamp([c(.32, m - .3), c(.68, m - .3), c(.68, m + .3), c(.32, m + .3)], warm, INWARD, rib, .075, .045, .03)
            # Ceiling: a large light, vents beside it.
            quad((1.15, 4.17, a), (.62, 4.17, a), (.62, 4.17, b), (1.15, 4.17, b), wall, (0, -1, 0))
            for k in range(4):
                cube((.88, 4.16, m - .21 + .14 * k), (.34, .03, .05), pitch)
        # Raceways along the walls.
        for y in (3.29,):
            tube([(1.95, y, END + .1), (1.95, y, FRONT - .1)], .035, coal, 6)
    for z0, z1 in zip(RIBS, RIBS[1:]):
        m = (z0 + z1) / 2
        plate([(-.6, 4.2, m - .42), (.6, 4.2, m - .42), (.6, 4.2, m + .42), (-.6, 4.2, m + .42)], wall, .05, (0, -1, 0), .03)
        lamp([(-.5, 4.15, m - .2), (.5, 4.15, m - .2), (.5, 4.15, m + .2), (-.5, 4.15, m + .2)], warm, (0, -1, 0), rib, .05, .03)
    for z in RIBS[1:-1]:
        arch(IN, z - .1, z + .1, .1, rib)
        with side():
            lamp([(1.9, 2.9, z - .035), (1.9, 3.2, z - .035), (1.9, 3.2, z + .035), (1.9, 2.9, z + .035)], amber, (-1, 0, 0), coal, .012, .015)


def stern():
    """Inside of the stern: the octagon round the opening, and its forward face."""
    hole = [(1.695, FLOOR), (1.695, 3.42), (1.02, 4.09)]
    around(section(IN, END), section(hole, END), wall, (0, 0, 1))
    pocket = [(1.72, 1.12), (1.72, 4.11), (1.0, 4.11)]
    around(section(pocket, END - .02), section([(1.695, 1.12)] + hole[1:], END - .02), coal, (0, 0, -1))
    h0, h1 = section(hole, END - .02), section(hole, END)
    for i in range(5):
        quad(h0[i], h0[i + 1], h1[i + 1], h1[i], coal, V((0, 2.6, 0)) - V((h0[i].x + h0[i + 1].x, h0[i].y + h0[i + 1].y, 0)) / 2)
    arch(IN, END, END + .16, .12, rib)
    with side():
        n = V((0, 0, 1))
        plate([(1.72, 1.5, END), (1.88, 1.5, END), (1.88, 3.26, END), (1.72, 3.36, END)], cream, .17, n, .02)
        lamp([(1.905, 2.9, END + .17), (1.975, 2.9, END + .17), (1.975, 3.2, END + .17), (1.905, 3.2, END + .17)], amber, n, coal, .012, .02)
        grip((1.79, 1.95, END + .17), (1.79, 2.95, END + .17), n, .1, .034)
        lamp([(1.2, 3.86, END), (1.5, 3.55, END), (1.56, 3.62, END), (1.26, 3.93, END)], amber, n, None, 0, .03, .01)
    lamp([(-.4, 4.09, END + .16), (.4, 4.09, END + .16), (.4, 4.18, END + .16), (-.4, 4.18, END + .16)], cyan, (0, 0, 1), coal, .012, .02)


def deck():
    y = FLOOR
    up = (0, 1, 0)
    # Aisle mats, flush: the collider is the floor itself.
    n = 14
    z0, z1 = -7.5, 2.75
    step = (z1 - z0) / n
    for k in range(n):
        a, b = z0 + k * step + .03, z0 + (k + 1) * step - .03
        pts = [(-.7, a), (.7, a), (.76, a + .06), (.76, b - .06), (.7, b), (-.7, b), (-.76, b - .06), (-.76, a + .06)]
        plate([(x, y, z) for x, z in pts], tread if k % 2 else grit, .012, up, .012, 0)
    with side():
        plate([(.8, y, -7.55), (1.08, y, -7.55), (1.08, y, 2.8), (.8, y, 2.8)], graphite, .01, up, .01, 0)
        for k in range(12):
            z = -7.1 + .86 * k
            if z > 2.6:
                break
            lamp([(.83, y, z - .28), (.93, y, z - .28), (.93, y, z + .28), (.83, y, z + .28)], amber, up, coal, .015, .008, .01)
            # Tie-down ring in its cup.
            zz = z + .43
            cup = [V((a, y + .014, zz + b)) for a, b in ((.955, -.065), (1.065, -.065), (1.065, .065), (.955, .065))]
            hole = shrink(flat(cup, up)[0], V(up), .022)
            around(flat(cup, up)[0], hole, steel, up)
            add(hole, [(0, 1, 2, 3)], pitch)
            cube((1.01, y + .016, zz), (.02, .012, .08), steel)


def bulkhead():
    for z, face in ((FRONT, -1), (FRONT + .16, 1)):
        o = V((0, 0, face))
        body = IN if face < 0 else [(1.95, FLOOR), (2.62, 2.44), (1.72, 4.24)]
        around(section(body, z), section(GATE, z), wall, o)
        # Bone portal, stepped, with tall lamps.
        for w0, w1, t, c in ((0, .17, .1, cream), (.17, .25, .06, rib)):
            band = [(1.2 + w0, 1.2 + w1), (FLOOR, FLOOR)]
            g0 = [(1.2 + w0, FLOOR), (1.2 + w0, 3.2 + w0 * .4), (.76 + w0 * .4, 3.66 + w0)]
            g1 = [(1.2 + w1, FLOOR), (1.2 + w1, 3.2 + w1 * .4), (.76 + w1 * .4, 3.66 + w1)]
            a, b = section(g0, z), section(g1, z)
            a2, b2 = [p + o * t for p in a], [p + o * t for p in b]
            around(b2, a2, c, o)
            for i in range(5):
                mid = (b[i] + b[i + 1]) / 2 - V((0, 2.4, z))
                quad(b[i], b[i + 1], b2[i + 1], b2[i], c, mid)
                quad(a[i], a[i + 1], a2[i + 1], a2[i], c, -mid)
        with side():
            lamp([(1.25, 1.95, z), (1.32, 1.95, z), (1.32, 3.0, z), (1.25, 3.0, z)], amber, o, coal, .012, .02, .1)
            bolts([V((1.285, y, z)) + o * .1 for y in (1.6, 1.8, 3.12)], o, .018, steel)
        lamp([(-.34, 3.68, z), (.34, 3.68, z), (.34, 3.8, z), (-.34, 3.8, z)], cyan, o, coal, .03, .03, .1)
        # Red locker to the left, a service panel to the right.
        door = [(1.5, 1.5), (1.9, 1.5), (1.96, 1.58), (1.96, 3.1), (1.86, 3.24), (1.52, 3.24), (1.48, 3.2), (1.48, 1.52)]
        door = [V((x, y, z)) for x, y in door]
        rim([p + (p - V((1.72, 2.37, z))) * .05 for p in door], .05, cream, .05, o, .012)
        plate(door, red, .04, o, .015, .02)
        for y0, y1 in ((2.86, 3.14), (2.5, 2.76), (2.12, 2.4)):
            plate([V((x, y, z)) for x, y in ((1.56, y0), (1.88, y0), (1.88, y1), (1.56, y1))], redder, .02, o, .02, 0, .04)
        for k in range(5):
            cube((1.72, 1.68 + .06 * k, z + face * .05), (.26, .025, .02), pitch)
        grip(V((1.56, 2.2, z)) + o * .04, V((1.56, 2.75, z)) + o * .04, o, .09, .026)
        plate([V((x, y, z)) for x, y in ((-1.5, 1.6), (-1.93, 1.6), (-1.93, 2.5), (-1.5, 2.5))], rib, .05, o, .02)
        plate([V((x, y, z)) for x, y in ((-1.54, 2.62), (-1.9, 2.62), (-1.9, 3.1), (-1.54, 3.1))], graphite, .06, o, .02)
        lamp([(-1.62, 2.72, z), (-1.82, 2.72, z), (-1.82, 2.98, z), (-1.62, 2.98, z)], lamps['buttons'], o, coal, .02, .02, .06)
        bolts([V((x, y, z)) + o * .05 for x in (-1.55, -1.88) for y in (1.65, 2.45)], o, .018, steel)
    # The reveal of the opening.
    a, b = section(GATE, FRONT), section(GATE, FRONT + .16)
    for i in range(5):
        quad(a[i], a[i + 1], b[i + 1], b[i], cream, V((0, 2.4, FRONT)) - (a[i] + a[i + 1]) / 2)


def crew_gate():
    """Two low leaves: whoever sits behind them still sees the windscreen."""
    z = 2.86
    with side():
        rail([(1.17, FLOOR + .12, z), (1.17, FLOOR + .84, z), (1.09, FLOOR + .92, z), (.12, FLOOR + .92, z), (.04, FLOOR + .84, z), (.04, FLOOR + .12, z), (1.17, FLOOR + .12, z)], .03)
        cube((.6, FLOOR + .52, z), (.98, .62, .035), red, .015)
        for s in (-1, 1):
            plate([(.18, FLOOR + .66, z + s * .017), (1.02, FLOOR + .66, z + s * .017), (1.02, FLOOR + .78, z + s * .017), (.18, FLOOR + .78, z + s * .017)], redder, .012, (0, 0, s), .008)
            for k in range(3):
                x = .26 + .28 * k
                pts = [(x, .28), (x + .14, .28), (x + .24, .42), (x + .1, .42)]
                add(flat([(a, FLOOR + b, z + s * .0215) for a, b in pts], (0, 0, s))[0], [(0, 1, 2, 3)], handle)
        for y in (.3, .74):
            cube((1.19, FLOOR + y, z), (.06, .12, .1), steel, .015)
    cube((0, FLOOR + .62, z), (.1, .14, .09), coal, .02)


def pad(at, size, color=tan, rot=None, bevel=.05):
    cube(at, size, color, bevel, rot, 2 if min(size) > .115 else 1, True)


def bench_seat():
    """Drawn facing +Z with the eye over the origin's floor; hips .45 up."""
    lean = turn('X', -7)
    pad((0, .39, -.06), (.8, .13, .6))
    pad((0, .8, -.345), (.74, .7, .13), rot=lean)
    pad((0, 1.24, -.4), (.5, .24, .12), rot=lean)
    for x in (-.24, .24):
        cube((x, .455, -.06), (.02, .012, .5), tanner)
        cube((x, .8, -.278), (.02, .62, .012), tanner, 0, lean)
    cube((0, .3, -.08), (.78, .07, .56), graphite, .02)
    cube((0, .78, -.44), (.72, .96, .06), graphite, .02, lean)
    for x in (-.4, .4):
        cube((x, .42, -.3), (.05, .3, .26), graphite, .02)
        cube((x * 1.02, .44, -.28), (.03, .12, .12), steel, .015)
    # Webbing: two belts from the shoulders to a buckle on the cushion.
    for s in (-1, 1):
        cube((s * .15, .92, -.262), (.05, .52, .014), web, 0, lean @ turn('Z', s * 7))
        cube((s * .125, .74, -.236), (.075, .05, .02), steel, .006, lean)
        cube((s * .21, .47, -.12), (.05, .012, .3), web, 0, turn('Y', s * 24))
    cube((0, .56, -.225), (.1, .1, .04), steel, .015, lean)
    cube((0, .555, -.2), (.045, .045, .02), handle, .006, lean)


def bench():
    for z in (-5.2, -4.3, -3.4, -2.5, -1.6, -.7):
        with placed((1.45, FLOOR, z), -90):
            bench_seat()
    # One beam carries the row, on splayed feet.
    cube((1.56, FLOOR + .22, -2.95), (.16, .09, 5.4), graphite, .02)
    for z in (-5.62, -4.75, -3.85, -2.95, -2.05, -1.15, -.28):
        cube((1.6, FLOOR + .11, z), (.44, .2, .07), graphite, .02)
        cube((1.36, FLOOR + .03, z), (.16, .05, .14), coal, .015)


def lockers():
    prof = [(1.98, 3.16), (1.5, 3.16), (1.4, 3.27), (1.4, 3.5), (1.5, 3.7), (1.66, 3.68)]
    n = 5
    z0, z1 = -5.7, -.95
    step = (z1 - z0) / n
    for k in range(n):
        a, b = z0 + k * step + .012, z0 + (k + 1) * step - .012
        pts = [V((x, y, z)) for z in (a, b) for x, y in prof]
        shape(pts, [tuple(range(6)), tuple(range(6, 12))] + [(i, (i + 1) % 6, (i + 1) % 6 + 6, i + 6) for i in range(6)], cream, .02)
        m = (a + b) / 2
        cube((1.39, 3.36, m), (.04, .11, .16), coal, .015)
        cube((1.37, 3.36, m), (.03, .035, .1), graphite, .008)
        lamp([(1.6, 3.16, m - .22), (1.7, 3.16, m - .22), (1.7, 3.16, m + .22), (1.6, 3.16, m + .22)], amber, (0, -1, 0), coal, .012, .02)
    # First aid at the forward end.
    cube((1.62, 3.4, -.62), (.42, .44, .52), red, .05)
    for y in (3.24, 3.56):
        cube((1.6, y, -.62), (.45, .05, .54), redder, .012)
    for w, h in ((.06, .22), (.22, .06)):
        cube((1.4, 3.4, -.62), (.02, h, w), white)
        cube((1.62, 3.4, -.352), (w, h, .02), white)


def rack():
    """Shelf, brackets and rails of the freight side. The cases are nodes of their own."""
    z0, z1 = -6.0, 1.5
    m, l = (z0 + z1) / 2, z1 - z0
    cube((-1.5, 2.52, m), (.98, .05, l), graphite, .012)
    cube((-.985, 2.52, m), (.07, .14, l), cream, .02)
    bolts([V((-.95, 2.52, z0 + .3 + .69 * k)) for k in range(11)], (1, 0, 0), .024, steel)
    for z in (z0, z1):
        s = 1 if z > 0 else -1
        pts = [(-1.98, 2.2), (-1.02, 2.44), (-.95, 2.46), (-.95, 2.6), (-1.98, 2.6)]
        plate([V((x, y, z)) for x, y in pts], cream, .06, (0, 0, s), .02, 0)
        plate([V((x, y, z)) for x, y in pts], cream, .02, (0, 0, -s), .01, 0)
        cube((-1.94, 2.4, z), (.12, 2.0, .16), cream, .03)
    for z in (-3.5, -1.0):
        cube((-1.95, 2.4, z), (.08, 1.96, .14), cream, .02)
        cube((-1.5, 2.46, z), (.9, .08, .1), graphite, .015)
    cube((-1.93, 3.44, m), (.09, .1, l), cream, .02, turn('Z', 0))
    cube((-1.5, FLOOR + .015, m), (.96, .03, l), graphite, .01)
    cube((-.985, FLOOR + .03, m), (.05, .06, l), coal, .015)


CASES = [(-4.75, 0), (-2.25, 0), (.25, 0), (-4.75, 1), (-2.25, 1), (.25, 1)]


def case(k):
    z, tier = CASES[k]
    w, h, l = .92, (.96, .8)[tier], (2.28, 2.1)[tier] - (.0, .14, .06)[k % 3]
    y = (FLOOR + .035, 2.548)[tier]
    x = -1.475
    c = y + h / 2
    face = x + w / 2
    cube((x, c, z), (w, h, l), crate, .085)
    cube((x, y + h * .6, z), (w + .035, .11, l + .035), cream, .02)
    # Pressed corners and a lid seam.
    for s in (-1, 1):
        for zz in (z + s * (l / 2 - .2), ):
            cube((face, y + h * .27, zz), (.05, h * .36, .2), graphite, .02)
            cube((face, y + h * .83, zz), (.05, h * .18, .2), graphite, .02)
        cube((x, y + h * .3, z + s * l / 2), (w * .6, h * .3, .04), graphite, .015)
    cube((face - .01, y + h * .3, z), (.05, h * .3, l * .3), graphite, .02)
    cube((face + .02, y + h * .6, z), (.06, .2, .12), handle, .015)
    cube((face + .05, y + h * .6 - .02, z), (.03, .07, .07), coal, .01)
    # Two straps: floor or shelf eye, up the face, over the lid, to the wall.
    for s in (-1, 1):
        zz = z + s * l * .27
        cube((face + .035, y + h * .5 - .02, zz), (.014, h - .1, .085), strap)
        cube((face - .02, y + h - .035, zz), (.15, .014, .085), strap, 0, turn('Z', -45))
        cube((x - .02, y + h + .012, zz), (w - .1, .014, .085), strap)
        cube((face + .05, y + h * .42, zz), (.03, .19, .13), steel, .012)
        cube((face + .07, y + h * .42, zz), (.025, .09, .085), strap, .006)
        cube((face + .06, y + h * .42 + .07, zz), (.045, .025, .11), steel, .006)
        cube((face + .035, y + .02, zz), (.03, .05, .11), steel, .01)
        cube((x - w / 2 + .1, y + h + .03, zz), (.09, .03, .1), steel, .01)


# ---- cockpit --------------------------------------------------------------------------------

def cockpit():
    up = (0, 1, 0)
    y = FLOOR
    zf = 5.98
    quad((-2.0, y, FRONT + .1), (2.0, y, FRONT + .1), (1.8, y, zf), (-1.8, y, zf), coal, up)
    for k in range(9):
        plate([(-.62, y, 3.24 + k * .17), (.62, y, 3.24 + k * .17), (.62, y, 3.37 + k * .17), (-.62, y, 3.37 + k * .17)], grit, .012, up, .012, 0)
    quad((0, WQ.y - .03, WQ.z), WQ, WR, (0, WR.y - .03, WR.z), rib, (0, -1, 0))
    quad((0, WQ.y - .03, WQ.z), (-WQ.x, WQ.y, WQ.z), (-WR.x, WR.y, WR.z), (0, WR.y - .03, WR.z), rib, (0, -1, 0))
    quad((-1.8, y, zf), (1.8, y, zf), WF, (-WF.x, WF.y, WF.z), pitch, (0, 0, -1))
    with side():
        a, c, d = V((1.97, y, FRONT + .1)), WF, WB
        w = (d - a).cross(c - a)
        b = V((a.x - (w.z * (zf - a.z)) / w.x, y, zf))      # one plane, so that panels lie on it
        quad(a, b, c, d, wall, (-1, 0, 0))
        n = normal_of([a, b, c, d], (-1, 0, 0))
        def P(z, h):
            k = (z - a.z) / (b.z - a.z)
            lo, hi = a.lerp(b, k), d.lerp(c, k)
            return lo.lerp(hi, h)
        plate([P(3.5, .12), P(4.95, .12), P(4.95, .84), P(3.5, .84)], red, .05, n, .02)
        plate([P(3.3, .9), P(5.9, .9), P(5.9, .99), P(3.3, .99)], coal, .06, n, .02)
        ahead = (P(5, .5) - P(4, .5)).normalized()
        mountain(P(3.95, .56) + n * .05, ahead, up, .22, n)
        grip(P(4.25, .34) + n * .05, P(4.85, .34) + n * .05, n, .1, .03)
        lamp([(1.02, y, 3.4), (1.1, y, 3.4), (1.1, y, 4.0), (1.02, y, 4.0)], amber, up, coal, .012, .008, .004)
        for z in (3.45, 4.2, 4.95):
            lamp([(.68, y, z - .24), (.76, y, z - .24), (.76, y, z + .24), (.68, y, z + .24)], amber, up, coal, .012, .008, .004)
        # Overhead: red switch banks, tilted to the crew.
        o = V((0, -1, -.45)).normalized()
        e = V((0, .45, -1)).normalized()
        base = V((.98, 4.02, 4.02))
        sw = lambda x, k: base + V((x, 0, 0)) + e * k
        plate([sw(-.42, -.18), sw(.42, -.18), sw(.42, .18), sw(-.42, .18)], red, .05, o, .015, 0)
        for k in range(6):
            x = -.32 + .128 * k
            lamp([sw(x - .04, .1), sw(x + .04, .1), sw(x + .04, .13), sw(x - .04, .13)], amber, o, None, 0, .01, .05)
            if (k < 3):
                cube(sw(x, 0) + o * .07, (.05, .05, .08), handle, .01)
            else:
                tube([sw(x, .02) + o * .05, sw(x, -.02) + o * .13], .014, steel, 6)
        plate([(.28, 4.02, 4.16), (.5, 4.02, 4.16), (.5, 4.07, 3.86), (.28, 4.07, 3.86)], coal, .04, o, .01)
        lamp([(.55, 4.17, 3.3), (1.15, 4.17, 3.3), (1.15, 4.17, 3.5), (.55, 4.17, 3.5)], warm, (0, -1, 0), coal, .03, .06)
    # Mirror screen: the hold, seen from here.
    cube((0, 3.72, 4.5), (.7, .4, .09), coal, .035, turn('X', -10))
    cube((0, 3.97, 4.5), (.14, .2, .07), coal, .02)
    with placed((0, 3.72, 4.5)):
        r = turn('X', -10)
        pts = [r @ V((x, yy, -.047)) for x, yy in ((-.3, -.15), (.3, -.15), (.3, .15), (-.3, .15))]
        add(flat(pts, (0, 0, -1))[0], [(0, 1, 2, 3)], lamps['aft'])


def dash():
    # Shelf under the glass.
    with side():
        quad((0, 2.36, 5.42), (1.9, 2.36, 5.42), WF + V((0, -.02, 0)), (0, 2.4, 6.15), coal, (0, 1, 0))
        quad((1.9, 2.36, 5.42), (1.92, 1.98, 5.42), (1.9, 1.98, 6.0), WF, coal, (1, 0, 0))
    cube((0, 1.86, 5.6), (3.62, .92, .3), coal, .03)
    cube((0, 2.24, 5.5), (3.78, .26, .36), graphite, .05)
    for s in (-1, 1):
        cx = s * .85
        lean = turn('X', 20)
        f = V((0, 0, -1))
        o = lean @ f
        u = lean @ V((0, 1, 0))
        c = V((cx, 2.2, 5.24))
        cube(c - o * .09, (1.34, .42, .2), graphite, .04, lean)
        cube(c + u * .235 - o * .05, (1.42, .06, .34), coal, .02, lean)
        lamp([c + u * .185 + V((x, 0, 0)) + u * h for x, h in ((-.16, -.008), (.16, -.008), (.16, .008), (-.16, .008))], amber, o, None, 0, .014, .01)
        def screen(x, w, h, cell, dy=-.015):
            p = [c + V((x + a * w / 2, 0, 0)) + u * (dy + b * h / 2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            lamp(p, lamps[cell], o, coal, .012, .018, .01)
        # As the pilot reads them, left to right: +X is left.
        for x, w, cell in ((.46, .24, 'chart'), (.215, .23, 'gauge'), (0, .22, 'horizon'), (-.215, .23, 'gauge2'), (-.46, .24, 'craft')):
            screen(x, w, .27 if cell in ('chart', 'craft') else .23, cell)
        for x in (.625, -.625):
            screen(x, .06, .25, 'buttons')
        # Yoke with the red hub.
        h = V((cx, 2.02, 4.98))
        tube([(cx, 1.72, 5.5), (cx, 1.95, 5.12), h], .045, coal, 8)
        cube(h, (.3, .17, .08), graphite, .025, lean)
        cube(h + o * .045, (.17, .13, .02), red, .01, lean)
        mountain(h + o * .057, V((1, 0, 0)), u, .055, o, lift=.001)
        for t in (-1, 1):
            rail([h + V((t * .12, 0, 0)), h + V((t * .24, .0, 0)), h + V((t * .3, .07, -.02)), h + V((t * .29, .2, -.05))], .024, graphite, 8)
            cube(h + V((t * .287, .225, -.055)), (.05, .05, .05), handle, .012, lean)
            v = [h + o * .043 + V((t * .115 + a, 0, 0)) + u * b for a, b in ((-.012, -.05), (.012, -.05), (.012, .05), (-.012, .05))]
            lamp(v, amber, o, None, 0, .004)
    # Pedestal between the seats.
    cube((0, 1.66, 5.2), (.36, .56, .72), graphite, .04)
    cube((0, 1.95, 5.14), (.32, .06, .6), coal, .02, turn('X', 10))
    for s in (-1, 1):
        for k in range(2):
            cube((s * .07, 2.0 - k * .02, 5.28 - k * .15), (.07, .06, .09), handle, .015, turn('X', 25))
        tube([(s * .06, 1.96, 4.98), (s * .06, 2.08, 4.94)], .016, steel, 6)
        cube((s * .06, 2.1, 4.935), (.045, .05, .04), coal, .012)
        cube((s * .186, 1.7, 5.05), (.015, .3, .3), redder, .008)
    lamp([(-.1, 1.84, 4.84), (.1, 1.84, 4.84), (.1, 1.87, 4.84), (-.1, 1.87, 4.84)], amber, (0, 0, -1), None, 0, .004)


def crew_seat():
    """Faces +Z. The eye of who sits in it is 1.25 over the origin, at z 0."""
    lean = turn('X', -9)
    pad((0, .39, .02), (.56, .15, .6), bevel=.06)
    for s in (-1, 1):
        pad((s * .27, .43, .02), (.1, .14, .56), bevel=.04)
        pad((s * .25, .82, -.29), (.12, .66, .16), rot=lean, bevel=.045)
        pad((s * .37, .66, -.02), (.09, .07, .4), bevel=.03)
        cube((s * .37, .58, -.12), (.07, .12, .3), graphite, .02)
    pad((0, .82, -.32), (.5, .74, .14), rot=lean, bevel=.05)
    pad((0, 1.29, -.38), (.42, .28, .14), rot=lean, bevel=.05)
    cube((0, .8, -.42), (.58, .82, .09), graphite, .035, lean)
    cube((0, .72, -.475), (.38, .5, .04), coal, .02, lean)
    pad((0, 1.29, -.44), (.4, .27, .06), rot=lean, bevel=.025)
    n = lean @ V((0, 0, -1))
    mountain(V((0, 1.29, -.44)) + n * .031, (1, 0, 0), lean @ V((0, 1, 0)), .1, n, lift=.002)
    cube((0, .27, 0), (.56, .12, .6), graphite, .03)
    cube((0, .12, 0), (.34, .24, .42), coal, .03)
    cube((0, .025, 0), (.6, .05, .7), graphite, .015)
    for s in (-1, 1):
        cube((s * .13, .96, -.236), (.05, .5, .014), web, 0, lean)
        cube((s * .11, .78, -.216), (.075, .05, .02), steel, .006, lean)


def crew_seats():
    for s in (-1, 1):
        with placed((s * .85, FLOOR, 4.27)):
            crew_seat()


# ---- assembly -------------------------------------------------------------------------------
with node('hull'):
    hull_shell()
    glazing(1, cream)
    nose()
    visor()
    with side():
        truss()
        flanks()
        pylon()
    roof()
    aft_ring()
    underside()
HINGE = (0, 1.4, -7.6)
FOLD = on_ramp(0, LIFT, MAIN)
with node('ramp', HINGE):
    ramp()
with node('lip', FOLD, 'ramp'):
    lip()
for s, name in ((1, 'rail.l'), (-1, 'rail.r')):
    with node(name, on_ramp(1.6 * s, .05, 0), 'ramp'):
        ramp_rail(s)
for flip, name in ((False, 'l'), (True, 'r')):
    m = -1 if flip else 1
    with node('nacelle.' + name, (PIVOT.x * m, PIVOT.y, PIVOT.z)):
        with placed((0, 0, 0), 0, flip):
            nacelle()
    with node('gear.' + name, (HIP[0] * m, HIP[1], 0)):
        with placed((0, 0, 0), 0, flip):
            for z, lean in zip(LEGS, (1, -1)):
                leg(z, lean)
    with node('foot.' + name, (ANKLE[0] * m, ANKLE[1], 0), 'gear.' + name):
        with placed((0, 0, 0), 0, flip):
            for z, lean in zip(LEGS, (1, -1)):
                foot(z, lean)
with node('cabin', cabin=True):
    liner()
    stern()
    deck()
    bulkhead()
    crew_gate()
    bench()
    lockers()
    rack()
    cockpit()
    glazing(-1, cream)
    dash()
    crew_seats()
for k in range(6):
    z, tier = CASES[k]
    with node('case.%d' % k, (-1.475, (FLOOR + .035, 2.548)[tier], z), cabin=True):
        case(k)
def tilt_room():
    """Nothing but the shaft may stand between a pod's inner wall and its outer one, within its sweep."""
    pods = {k for k, (n, _, _) in enumerate(nodes, 1) if n.startswith('nacelle')}
    swept = {v for f in bm.faces if f[owner] in pods for v in f.verts}
    inner = min(abs(v.co.x) for v in swept)
    away = lambda v: math.hypot(v.co.y - PIVOT.y, v.co.z - PIVOT.z)
    reach, low = max(map(away, swept)), PIVOT.y - max(away(v) for v in swept if v.co.z < PIVOT.z)
    for f in bm.faces:
        for v in f.verts if f[owner] not in pods else ():
            if v.co.y > low and abs(v.co.x) > inner - .02 and .31 < away(v) < reach:
                raise SystemExit('SHUTTLE error: node %s reaches into the pod at %s' % (nodes[f[owner] - 1][0], v.co))
    print('SHUTTLE pods: inner wall %.2f, lowest while turning %.2f, upright %.2f' % (
        inner, low, PIVOT.y - max(PIVOT.z - v.co.z for v in swept)))


tilt_room()
ENGINES = [V((s * (POD + t * .39), PIVOT.y, -7.78)) for s in (1, -1) for t in (1, -1)]


# ---- finishing ------------------------------------------------------------------------------
TURN = Matrix(((-1, 0, 0), (0, 0, 1), (0, 1, 0)))    # vehicle to Blender; glTF then has the nose at -Z
FRAMES = 30
LAMPS = {order.index(n) for n in lamps.values()}
GLASS = order.index(glass)


def cull():
    """Drop small faces nobody can see: those inside another solid or under a plate."""
    dirs = []
    for i in range(20):
        h = (i + .5) / 20
        a = i * 2.39996
        r = math.sqrt(1 - h * h)
        dirs.append(V((r * math.cos(a), r * math.sin(a), h)))
    dead = []
    for part in range(1, len(nodes) + 1):
        faces = [f for f in bm.faces if f[owner] == part]
        bm.verts.index_update()
        verts = {}
        polys = [[verts.setdefault(v, len(verts)) for v in f.verts] for f in faces if f.material_index != GLASS]
        tree = BVHTree.FromPolygons([v.co for v in verts], polys)
        for f in faces:
            if f.material_index == GLASS or f.calc_area() > .9:
                continue
            n = f.normal
            c = f.calc_center_median()
            spin = V((0, 0, 1)).rotation_difference(n)
            pts = [c]
            for v in f.verts:
                pts += [c.lerp(v.co, .93), c.lerp(v.co, .5)]
            seen = False
            for p in pts:
                p = p + n * .0008
                for d in dirs:
                    d = spin @ d
                    _, hn, _, dist = tree.ray_cast(p, d)
                    if hn is None or (hn.dot(d) < 0 and dist > .002):
                        seen = True
                        break
                if seen:
                    break
            if not seen:
                dead.append(f)
    print('CULL', len(dead), 'of', len(bm.faces))
    bmesh.ops.delete(bm, geom=dead, context='FACES')


def lamp_uv(layer):
    """Show each lamp its cell of the signals picture."""
    names = [n for n in lamps]
    for f in bm.faces:
        if f.material_index not in LAMPS:
            continue
        cell = names.index(order[f.material_index].removeprefix('lamp '))
        n = f.normal
        up = V((0, 1, 0)) if abs(n.y) < .8 else V((0, 0, 1))
        up = (up - n * up.dot(n)).normalized()
        right = up.cross(n)
        pts = [(l.vert.co.dot(right), l.vert.co.dot(up)) for l in f.loops]
        xs, ys = zip(*pts)
        w, h = max(xs) - min(xs), max(ys) - min(ys)
        screen = names[cell] in ('horizon', 'chart', 'gauge', 'gauge2', 'craft', 'buttons', 'aft')
        col, row = cell % 4, cell // 4
        for l, (x, y) in zip(f.loops, pts):
            u, v = (x - min(xs)) / max(w, 1e-6), (y - min(ys)) / max(h, 1e-6)
            if h > w and not screen:
                u, v = v, u
            l[layer].uv = ((col + .03 + .94 * u) / 4, 1 - (row + 1 - .03 - .94 * v) / 4)


def paint_signals(size=512):
    """The lamps and the cockpit's screens, drawn here."""
    cell = size // 4
    out = np.zeros((size, size, 3), np.float32)
    v, u = np.mgrid[0:cell, 0:cell] / (cell - 1)
    v = 1 - v                                          # v up, row 0 is the top
    soft = lambda d, w=.012: np.clip(.5 - d / w, 0, 1)[..., None]
    def seg(x0, y0, x1, y1, r=.012):
        dx, dy = x1 - x0, y1 - y0
        t = np.clip(((u - x0) * dx + (v - y0) * dy) / (dx * dx + dy * dy + 1e-9), 0, 1)
        return soft(np.hypot(u - x0 - t * dx, v - y0 - t * dy) - r)
    def box(x0, y0, x1, y1):
        return soft(np.maximum(np.maximum(x0 - u, u - x1), np.maximum(y0 - v, v - y1)))
    disc = lambda x, y, r: soft(np.hypot(u - x, v - y) - r)
    ring = lambda x, y, r, w=.01: soft(np.abs(np.hypot(u - x, v - y) - r) - w)
    C = lambda h: np.array([pow(b / 255, 2.2) for b in bytes.fromhex(h)], np.float32)
    def strip(edge, core, hard=.55):
        d = np.minimum(np.minimum(v, 1 - v) * 2, np.minimum(u, 1 - u) * 12)
        k = np.clip(d / hard, 0, 1)[..., None] ** .8
        return C(edge) * (1 - k) + C(core) * k
    def canvas(back):
        return np.ones((cell, cell, 3), np.float32) * C(back)
    def over(img, mask, color, a=1.):
        return img * (1 - mask * a) + C(color) * mask * a
    def gauge(angle, red_from):
        g = canvas('0c1114')
        g = over(g, disc(.5, .5, .47), '141b1f')
        g = over(g, ring(.5, .5, .46, .012), '8d9693')
        for k in range(21):
            a = math.radians(225 - k * 13.5)
            r = .34 if k % 5 == 0 else .385
            g = over(g, seg(.5 + r * math.cos(a), .5 + r * math.sin(a), .5 + .42 * math.cos(a), .5 + .42 * math.sin(a), .008), 'ff7a2a' if k >= red_from else 'eef2ea')
        a = math.radians(angle)
        g = over(g, seg(.5 - .08 * math.cos(a), .5 - .08 * math.sin(a), .5 + .33 * math.cos(a), .5 + .33 * math.sin(a), .014), 'fff6e2')
        return over(g, disc(.5, .5, .05), 'ffab35')
    pics = {
        'amber': strip('e86a04', 'ffb347'), 'warm': strip('ff9a38', 'ffdfb4', .34),
        'cyan': strip('0c86d8', 'a5f0ff'), 'ember': strip('c22a06', 'ff7a3a'), 'soft': strip('b06018', 'ffb75e', .9),
        'green': strip('3c8a12', 'c8ff6a'), 'gauge': gauge(140, 17), 'gauge2': gauge(70, 18),
        'port': strip('0a2030', '1c4a66'), 'spare': canvas('000000'),
    }
    p = canvas('12100f')
    for k in range(4):
        p = over(p, box(.08, .12 + k * .22, .92, .2 + k * .22), '5c3412')
    pics['panel'] = p
    h = canvas('0c1114')
    inside = disc(.5, .5, .47)
    tilt = v - .5 - (u - .5) * .06
    sky = np.where((tilt > 0)[..., None], C('3a93e0'), C('b0632a'))
    h = h * (1 - inside) + sky * inside
    h = over(h, seg(.04, .472, .96, .528, .008) * inside, 'ffffff')
    for k, w in ((.12, .1), (.22, .15), (-.12, .1), (-.22, .15)):
        h = over(h, seg(.5 - w, .5 + k - w * .06, .5 + w, .5 + k + w * .06, .006), 'ffffff')
    for a, b in (((.22, .5), (.38, .5)), ((.62, .5), (.78, .5)), ((.42, .44), (.5, .52)), ((.5, .52), (.58, .44))):
        h = over(h, seg(*a, *b, .014), 'ffc02e')
    pics['horizon'] = over(h, ring(.5, .5, .465, .012), '98a09c')
    c = canvas('0b1a20')
    rng = np.random.default_rng(376)
    field = sum(np.sin((u * a + v * b) * 9 + p) for a, b, p in rng.uniform(-1.2, 1.2, (5, 3)) * (1, 1, 3))
    for level in (-1.6, -.8, 0, .8, 1.6):
        c = over(c, soft(np.abs(field - level) / 9 - .006, .012), '2f6d78', .8)
    for k in (.25, .5, .75):
        c = over(c, seg(k, 0, k, 1, .002), '24434c', .7)
        c = over(c, seg(0, k, 1, k, .002), '24434c', .7)
    for a, b in (((.5, .66), (.4, .4)), ((.4, .4), (.5, .47)), ((.5, .47), (.6, .4)), ((.6, .4), (.5, .66))):
        c = over(c, seg(*a, *b, .022), 'ff9b2e')
    pics['chart'] = c
    s = canvas('0b1a20')
    line = [(.1, .42), (.2, .56), (.34, .62), (.42, .72), (.86, .72), (.9, .5), (.82, .42), (.1, .42)]
    for a, b in zip(line, line[1:]):
        s = over(s, seg(*a, *b, .012), 'a9e8ee')
    for x in (.3, .72):
        s = over(s, seg(x, .42, x - .05, .3, .012), 'a9e8ee')
        s = over(s, seg(x - .12, .29, x + .04, .29, .012), 'a9e8ee')
    for a, b in (((.46, .47), (.46, .66)), ((.62, .47), (.62, .66)), ((.46, .66), (.62, .66)), ((.46, .47), (.62, .47))):
        s = over(s, seg(*a, *b, .008), 'a9e8ee')
    s = over(s, box(.58, .1, .88, .15), 'ffb02e')
    s = over(s, box(.58, .19, .8, .24), 'ffb02e')
    pics['craft'] = s
    b = canvas('141110')
    for k in range(3):
        b = over(b, box(.16, .1 + k * .3, .84, .3 + k * .3), ('ffb02e', 'ffb02e', '5a3410')[k])
    pics['buttons'] = b
    # The rear camera: rows of lamps running to a bright opening.
    r = canvas('241812')
    r = over(r, box(.38, .34, .62, .62), '7fbbe8')
    r = over(r, box(.38, .34, .62, .42), 'c9a878')
    for k in range(5):
        t = .12 + .22 * (k / 4) ** .7
        for sgn in (-1, 1):
            r = over(r, seg(.5 + sgn * (.44 - t * .95), t * .9 + .02, .5 + sgn * (.40 - t * .95), t * .9 + .07, .014), 'ffb040')
        r = over(r, seg(.5 - .3 * (1 - k / 5), .95 - .06 * k, .5 + .3 * (1 - k / 5), .95 - .06 * k, .016), 'ffcf8a')
    for sgn, col in ((-1, 'c7792c'), (1, '6d6258')):
        for k in range(3):
            x = .5 + sgn * (.42 - .1 * k)
            r = over(r, box(x - .035, .3 + .03 * k, x + .035, .52 - .01 * k), col)
    pics['aft'] = r
    for i, name in enumerate(lamps):
        y, x = i // 4 * cell, i % 4 * cell
        out[y:y + cell, x:x + cell] = pics[name]
    return np.clip(out, 0, 1)


def picture(name, rgb, path, quality=92):
    """A linear-light array, first row on top, saved with the sRGB curve, or raw where it is roughness and metal."""
    h, w, _ = rgb.shape
    data = 'orm' in name
    img = bpy.data.images.new(name, w, h, alpha=False)
    if data:
        img.colorspace_settings.name = 'Non-Color'
        enc = rgb
    else:
        enc = np.where(rgb <= .0031308, rgb * 12.92, 1.055 * np.maximum(rgb, 1e-9) ** (1 / 2.4) - .055)
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = np.clip(enc, 0, 1)[::-1]
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = str(path)
    img.file_format = 'PNG' if path.suffix == '.png' else 'JPEG'
    img.save(quality=quality)
    bpy.data.images.remove(img)
    img = bpy.data.images.load(str(path))
    img.name = name
    if data:
        img.colorspace_settings.name = 'Non-Color'
    return img


def shiny(name, base=None, orm=None, glow=None, strength=1., alpha=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    tree = m.node_tree
    p = tree.nodes['Principled BSDF']
    def tex(img):
        t = tree.nodes.new('ShaderNodeTexImage')
        t.image = img
        return t.outputs['Color']
    if base:
        tree.links.new(tex(base), p.inputs['Base Color'])
    if orm:
        split = tree.nodes.new('ShaderNodeSeparateColor')
        tree.links.new(tex(orm), split.inputs['Color'])
        tree.links.new(split.outputs['Green'], p.inputs['Roughness'])
        tree.links.new(split.outputs['Blue'], p.inputs['Metallic'])
    if glow:
        tree.links.new(tex(glow), p.inputs['Emission Color'])
        p.inputs['Emission Strength'].default_value = strength
    if alpha is not None:
        p.inputs['Base Color'].default_value = (.32, .5, .6, 1)
        p.inputs['Alpha'].default_value = alpha
        p.inputs['Roughness'].default_value = .12
        m.surface_render_method = 'BLENDED'
    m.use_backface_culling = alpha is None
    return m


def bake():
    """Unwrap both books, bake them, and return the four materials."""
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    cycles_device(scene)
    scene.world = bpy.data.worlds.new('dark')
    scene.world.use_nodes = True
    scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0
    colors, surfaces = {}, {}
    for i, name in enumerate(order):
        p = bpy.data.materials[name].node_tree.nodes['Principled BSDF'].inputs
        colors[i] = tuple(p['Base Color'].default_value)[:3]
        surfaces[i] = (p['Roughness'].default_value, p['Metallic'].default_value)
    # What the lamps throw, by cell: the bake's light, not the picture on them.
    throw = {'warm': (5, 3.7, 2.4), 'amber': (5, 2.6, .8), 'cyan': (.6, 2.6, 4), 'panel': (.1, .06, .02), 'aft': (.5, .4, .3)}
    for name, m in lamps.items():
        colors[order.index(m)] = throw.get(name, (.35, .45, .5))
    tint = bm.loops.layers.float_color.new('tint')
    surf = bm.loops.layers.float_color.new('surf')
    under = bm.loops.layers.float_color.new('under')
    cloth = {order.index(m) for m in (tan, tanner, strap, web, olive, white)}     # does not chip
    lip_ = [n for n, _, _ in nodes].index('lip') + 1
    for f in bm.faces:
        for l in f.loops:
            l[under] = (1, 1, 1, 1) if f[owner] == lip_ and f.normal.dot(UP) < -.3 else (0, 0, 0, 1)
            l[tint] = (*colors[f.material_index], 1)
            l[surf] = (*surfaces[f.material_index], float(f.material_index not in cloth), 1)
    objects = []
    for b, name in enumerate(('outside', 'inside')):
        part = bm.copy()
        layer = part.faces.layers.int['book']
        bmesh.ops.delete(part, geom=[f for f in part.faces if f[layer] != b], context='FACES')
        part.faces.ensure_lookup_table()
        for f in part.faces:
            f.material_index = 1 if f.material_index in LAMPS else 2 if f.material_index == GLASS else 0
        mesh = bpy.data.meshes.new(name)
        part.to_mesh(mesh)
        part.free()
        obj = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(obj)
        objects.append(obj)
        unwrap(obj, b)
    # Copy the new coordinates back: both meshes keep the order of their faces.
    source = [iter(o.data.polygons) for o in objects]
    data = [o.data.uv_layers['UVMap'].data for o in objects]
    for f in bm.faces:
        p = next(source[f[book]])
        for l, i in zip(f.loops, p.loop_indices):
            l[uv].uv = data[f[book]][i].uv
    outside, inside = objects
    # The pods tilt: they bake far from the hull, so neither shades or lights the other.
    pods = [k for k, (n, _, _) in enumerate(nodes, 1) if n.startswith('nacelle')]
    mesh = outside.data
    for i in {i for p in mesh.polygons if mesh.attributes['owner'].data[p.index].value in pods for i in p.vertices}:
        mesh.vertices[i].co.x += math.copysign(40, mesh.vertices[i].co.x)
    # Only one of the two is there while it bakes: shades and light are its own.
    books = []
    for b, obj in enumerate(objects):
        objects[1 - b].hide_render = True
        obj.hide_render = False
        books.append(Book(obj, b))
        books[b].look()
        if b == 0:
            books[0].shut_look()
    # The cabin sees only itself. The outside also gets what the open stern lets out.
    books[1].light()
    outside.hide_render = False
    books[0].light()
    pictures = [book_.save() for book_ in books]
    for obj in objects:
        bpy.data.objects.remove(obj)
    base = [shiny('Shuttle hull', *pictures[0], 1.), shiny('Shuttle cabin', *pictures[1], 1.)]
    return [*base, lit, clear]


def unwrap(obj, b):
    from bpy_extras.mesh_utils import mesh_linked_uv_islands
    mesh = obj.data
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    # What is the same to the left and the right shares its texels, on the outside.
    twin = {}
    if b == 0:
        key = lambda p, m: tuple(sorted((round(m * mesh.vertices[i].co.x, 3) + 0., round(mesh.vertices[i].co.y, 3), round(mesh.vertices[i].co.z, 3)) for i in p.vertices))
        left = {key(p, 1): p.index for p in mesh.polygons if p.center.x > 1e-3 and not p.material_index}
        twin = {p.index: left[key(p, -1)] for p in mesh.polygons if p.center.x < -1e-3 and not p.material_index and key(p, -1) in left}
        print('BAKE', len(twin), 'faces share texels with their mirror image')
    for p in mesh.polygons:
        p.select = p.material_index == 0 and p.index not in twin
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    bpy.ops.uv.smart_project(angle_limit=math.radians(55), island_margin=0, scale_to_bounds=False)
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode='OBJECT')
    # Give the texels to what is seen from near.
    layer = mesh.uv_layers['UVMap'].data
    for island in mesh_linked_uv_islands(mesh):
        polys = [mesh.polygons[i] for i in island]
        if polys[0].material_index or polys[0].index in twin:
            continue
        area = sum(p.area for p in polys) + 1e-9
        y = sum(p.center.y * p.area for p in polys) / area
        ny = sum(p.normal.y * p.area for p in polys) / area
        k = 1.
        if b == 0:
            pod = y > 3.4 and abs(sum(p.center.x * p.area for p in polys) / area) > 2.85
            k = 1. if pod else .3 if ny < -.7 else .55 if y > 4.7 and ny > .7 else 1.
        else:
            z = sum(p.center.z * p.area for p in polys) / area
            k = .45 if ny < -.9 and y < 3 else .75 if y > 4.05 else 1.
            if abs(sum(p.center.x * p.area for p in polys) / area) > 1.93 and y < 2.4:
                k *= .6
            if z > 3 and y < 2:
                k *= .7
            if ny > -.5 and sum(p.center.x * p.area for p in polys) / area < -1.8:
                k *= .5         # behind the freight
        if area < .004:
            k *= .8
        if len(polys) < 3 and area > 2.5:
            k *= .4             # bare hull, mostly behind plates
        c = sum((layer[i].uv for p in polys for i in p.loop_indices), Vector((0, 0))) / sum(len(p.loop_indices) for p in polys)
        for p in polys:
            for i in p.loop_indices:
                layer[i].uv = c + (layer[i].uv - c) * k
    for p in mesh.polygons:
        p.select = p.material_index == 0 and p.index not in twin
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method='FRACTION', margin=.0012, shape_method='CONVEX')
    bpy.ops.object.mode_set(mode='OBJECT')
    layer = mesh.uv_layers['UVMap'].data
    used = 0
    for i, j in twin.items():
        p, q = mesh.polygons[i], mesh.polygons[j]
        for l in p.loop_indices:
            at = mesh.vertices[mesh.loops[l].vertex_index].co
            at = V((-at.x, at.y, at.z))
            layer[l].uv = layer[min(q.loop_indices, key=lambda k: (mesh.vertices[mesh.loops[k].vertex_index].co - at).length_squared)].uv
    for p in mesh.polygons:
        if p.material_index == 0 and p.index not in twin:
            q = [layer[i].uv for i in p.loop_indices]
            used += abs(sum(q[i - 1].x * q[i].y - q[i].x * q[i - 1].y for i in range(len(q)))) / 2
    square = sum(p.area for p in mesh.polygons if p.material_index == 0 and p.index not in twin)
    print('BAKE', obj.name, 'square metres %.0f, atlas used %.2f, %.0f texels a metre' % (square, used, math.sqrt(used / square) * SIDE))


SIDE = 2048


class Book:
    """One unwrapped half of the craft on its way to pictures."""

    def __init__(self, obj, b):
        self.obj, self.b = obj, b
        self.run, self.mode = workbench(obj, b)

    def look(self):
        self.mode('paint')
        self.base = self.run('EMIT', 48)
        self.mode('orm')
        orm = self.run('EMIT', 8)
        self.orm = orm.reshape(SIDE // 2, 2, SIDE // 2, 2, 3).mean((1, 3))
        self.mode('bare')
        self.bare = self.run('EMIT', 24)
        self.under = None

    def shut_look(self):
        """The lip's underside is the wall one looks at with the ramp shut: painted and lit there."""
        self.mode('mask')
        self.under = self.run('EMIT', 1) > .5
        with shut(self.obj):
            self.mode('paint')
            self.base = np.where(self.under, self.run('EMIT', 48), self.base)
            self.mode('bare')
            self.bare = np.where(self.under, self.run('EMIT', 24), self.bare)

    def light(self):
        """What the lamps throw on it, times the paint without its wide shade."""
        self.mode('light')
        glow = self.run('DIFFUSE', 1500, pass_filter={'DIRECT', 'INDIRECT'})
        if self.under is not None:
            with shut(self.obj):
                glow = np.where(self.under, self.run('DIFFUSE', 1500, pass_filter={'DIRECT', 'INDIRECT'}), glow)
        self.glow = 1 - np.exp(-glow * self.bare * GAIN[self.b])
        if self.b == 0:
            self.glow = self.glow.reshape(SIDE // 2, 2, SIDE // 2, 2, 3).mean((1, 3))

    def save(self):
        n = self.obj.name
        return [picture(n + k, px, build / (n + k + '.jpg'), q)
                for k, px, q in (('', self.base, 93), ('_orm', self.orm, 90), ('_glow', self.glow, 93))]


@contextmanager
def shut(obj):
    """Fold the lip and raise the ramp in the unwrapped mesh, for as long as the block runs."""
    mesh = obj.data
    names = [n for n, _, _ in nodes]
    part = {}
    for p in mesh.polygons:
        for i in p.vertices:
            part[i] = names[mesh.attributes['owner'].data[p.index].value - 1]
    keep = {i: mesh.vertices[i].co.copy() for i, n in part.items() if n in ('ramp', 'lip', 'rail.l', 'rail.r')}
    raise_, fold = turn('X', 90 + math.degrees(TILT)), turn('X', 180)
    for i, co in keep.items():
        if part[i] == 'lip':
            co = fold @ (co - FOLD) + FOLD
        if part[i].startswith('rail'):
            continue        # they lie flat under the lip
        mesh.vertices[i].co = raise_ @ (co - V(HINGE)) + V(HINGE)
    mesh.update()
    yield
    for i, co in keep.items():
        mesh.vertices[i].co = co
    mesh.update()


def workbench(obj, b):
    """The material that paints `obj`, and how to switch and run it."""
    scene = bpy.context.scene
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    target = bpy.data.images.new('target', SIDE, SIDE, alpha=False, float_buffer=True)
    target.colorspace_settings.name = 'Non-Color'
    trash = bpy.data.images.new('trash', 8, 8)
    mats = [bpy.data.materials.new('bake%d' % i) for i in range(3)]
    for m, img in zip(mats, (target, trash, trash)):
        m.use_nodes = True
        t = m.node_tree.nodes.new('ShaderNodeTexImage')
        t.image = img
        t.select = True
        m.node_tree.nodes.active = t
        obj.data.materials.append(m)

    def run(kind, samples, **kw):
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        scene.cycles.samples = samples if '--fast' not in sys.argv else max(1, samples // 16)
        scene.cycles.max_bounces = 6
        scene.cycles.diffuse_bounces = 5
        scene.cycles.use_adaptive_sampling = False
        scene.render.bake.margin = 6
        scene.render.bake.margin_type = 'EXTEND'
        bpy.ops.object.bake(type=kind, **kw)
        px = np.empty(SIDE * SIDE * 4, np.float32)
        target.pixels.foreach_get(px)
        return px.reshape(SIDE, SIDE, 4)[::-1, :, :3].copy()

    # Lamps: seen by the light bake, dark in the others.
    for m, on in zip(mats[1:], (1, 0)):
        nt = m.node_tree
        nt.nodes.remove(nt.nodes['Principled BSDF'])
        out = nt.nodes['Material Output']
        if on:
            e = nt.nodes.new('ShaderNodeEmission')
            a = nt.nodes.new('ShaderNodeVertexColor')
            a.layer_name = 'tint'
            nt.links.new(a.outputs['Color'], e.inputs['Color'])
            nt.links.new(e.outputs[0], out.inputs['Surface'])
        else:
            nt.links.new(nt.nodes.new('ShaderNodeBsdfTransparent').outputs[0], out.inputs['Surface'])

    nt = mats[0].node_tree
    nt.nodes.remove(nt.nodes['Principled BSDF'])
    out = nt.nodes['Material Output']
    N = lambda kind, **kw: _node(nt, kind, **kw)
    L = nt.links.new
    def math_(op, a, c=None, clamp=False):
        n = N('ShaderNodeMath', operation=op, use_clamp=clamp)
        for s, v in zip(n.inputs, (a, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                s.default_value = v
            else:
                L(v, s)
        return n.outputs[0]
    def noise(scale, detail=4, rough=.55, seed=0):
        n = N('ShaderNodeTexNoise')
        n.noise_dimensions = '3D'
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        m = N('ShaderNodeVectorMath', operation='ADD')
        m.inputs[1].default_value = (seed * 7.3, seed * 3.1, seed * 5.7)
        both = N('ShaderNodeVectorMath', operation='ABSOLUTE' if b == 0 else 'ADD')
        L(N('ShaderNodeTexCoord').outputs['Object'], both.inputs[0])
        L(both.outputs[0], m.inputs[0])
        L(m.outputs[0], n.inputs['Vector'])
        return n.outputs['Fac']
    def ramp_(v, lo, hi, a=0., c=1.):
        n = N('ShaderNodeMapRange')
        n.interpolation_type = 'SMOOTHSTEP'
        for s, x in zip(n.inputs, (0, lo, hi, a, c)):
            s.default_value = x
        L(v, n.inputs['Value'])
        return n.outputs['Result']
    def ao(distance, inside=False, samples=24):
        n = N('ShaderNodeAmbientOcclusion', inside=inside, samples=samples)
        n.inputs['Distance'].default_value = distance
        return n.outputs['AO']
    tint = N('ShaderNodeVertexColor')
    tint.layer_name = 'tint'
    surf = N('ShaderNodeVertexColor')
    surf.layer_name = 'surf'

    kinds = N('ShaderNodeSeparateColor')
    L(surf.outputs['Color'], kinds.inputs[0])
    # Paint: broad fade, fine grain, dust in the corners, bare bright edges.
    # Where a rounded edge would turn away from the flat face, and nothing stands close.
    turned = N('ShaderNodeVectorMath', operation='DOT_PRODUCT')
    L(N('ShaderNodeBevel', samples=12).outputs[0], turned.inputs[0])
    L(N('ShaderNodeNewGeometry').outputs['Normal'], turned.inputs[1])
    edge = math_('SUBTRACT', 1, ramp_(turned.outputs['Value'], .8, .985))
    edge = math_('MULTIPLY', edge, ramp_(ao(.08), .55, .9))
    edge = math_('MULTIPLY', edge, ramp_(noise(9, 5, .65, 1), .3, .6, .4, 1))
    edge = math_('MULTIPLY', edge, math_('ADD', math_('MULTIPLY', kinds.outputs[2], .8), .2))
    broad = ramp_(noise(.7, 4, .5, 2), .25, .75, .9, 1.07)
    grain = ramp_(noise(26, 2, .6, 3), .2, .8, .95, 1.04)
    dirt = math_('SUBTRACT', 1, ramp_(ao(.16), .35, .95))
    dirt = math_('MULTIPLY', dirt, ramp_(noise(5, 4, .6, 4), .2, .7, .6, 1))
    shade = ramp_(ao(1.1 if b == 0 else 2.2, samples=32), .0, .95, .42 if b == 0 else .25, 1)
    bare = N('ShaderNodeValue')          # 1 takes the wide shade off again
    bare.outputs[0].default_value = 0
    shade = math_('MAXIMUM', shade, bare.outputs[0])
    chips = math_('MULTIPLY', ramp_(noise(34, 4, .75, 5), .66, .7), ramp_(noise(2.1, 3, .6, 6), .52, .62))
    k = math_('MULTIPLY', math_('MULTIPLY', broad, grain), shade)
    k = math_('MULTIPLY', k, math_('SUBTRACT', 1, math_('MULTIPLY', dirt, .5)))
    k = math_('MULTIPLY', k, math_('SUBTRACT', 1, math_('MULTIPLY', chips, .2)))
    mul = N('ShaderNodeVectorMath', operation='SCALE')
    L(tint.outputs['Color'], mul.inputs[0])
    L(k, mul.inputs['Scale'])
    # An edge is the paint's own colour, much lighter, a little warm.
    hi = N('ShaderNodeMix', data_type='RGBA', blend_type='MIX')
    hi.inputs['Factor'].default_value = .3
    L(tint.outputs['Color'], hi.inputs['A'])
    hi.inputs['B'].default_value = (.95, .78, .62, 1)
    mix = N('ShaderNodeMix', data_type='RGBA', blend_type='MIX')
    L(math_('MULTIPLY', math_('MULTIPLY', edge, .8), shade), mix.inputs['Factor'])
    L(mul.outputs[0], mix.inputs['A'])
    L(hi.outputs['Result'], mix.inputs['B'])
    e = N('ShaderNodeEmission')
    L(mix.outputs['Result'], e.inputs['Color'])
    # Roughness and metal: green and blue, as glTF wants them.
    rgb = N('ShaderNodeCombineColor')
    rough = math_('ADD', kinds.outputs[0], ramp_(noise(3, 4, .55, 7), .25, .75, -.06, .07))
    L(math_('ADD', rough, math_('MULTIPLY', dirt, .2), True), rgb.inputs[1])
    L(kinds.outputs[1], rgb.inputs[2])
    rgb.inputs[0].default_value = 1
    mask = N('ShaderNodeVertexColor')
    mask.layer_name = 'under'
    diffuse = N('ShaderNodeBsdfDiffuse')
    L(tint.outputs['Color'], diffuse.inputs['Color'])

    def mode(name):
        bare.outputs[0].default_value = float(name == 'bare')
        if name == 'light':
            L(diffuse.outputs[0], out.inputs['Surface'])
            return
        L({'orm': rgb.outputs[0], 'mask': mask.outputs['Color']}.get(name, mix.outputs['Result']), e.inputs['Color'])
        L(e.outputs[0], out.inputs['Surface'])
    return run, mode


GAIN = (5., 5.)


def _node(tree, kind, **kw):
    n = tree.nodes.new(kind)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def split_nodes(mats, slot):
    """Cut the mesh into the nodes the client moves, each with its pivot at its origin."""
    objects = {}
    bm.verts.index_update()
    for k, (name, pivot, parent) in enumerate(nodes, 1):
        part = bm.copy()
        own = part.faces.layers.int['owner']
        bmesh.ops.delete(part, geom=[f for f in part.faces if f[own] != k], context='FACES')
        origin = TURN @ pivot
        for v in part.verts:
            v.co = TURN @ v.co - origin
        used = []
        for f in part.faces:
            s = slot(f.material_index, name)
            if s not in used:
                used.append(s)
            f.material_index = used.index(s)
        bmesh.ops.triangulate(part, faces=list(part.faces))
        for layer in list(part.faces.layers.int):
            part.faces.layers.int.remove(layer)
        mesh = bpy.data.meshes.new(name)
        part.to_mesh(mesh)
        part.free()
        for s in used:
            mesh.materials.append(mats[s])
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.location = origin
        if parent:
            obj.parent = objects[parent]
            obj.location = origin - TURN @ dict((n, p) for n, p, _ in nodes)[parent]
        obj.rotation_mode = 'QUATERNION'
        objects[name] = obj
        print('NODE', name, len(mesh.polygons), 'triangles', len(used), 'materials')
    return objects


def ease(t):
    return t * t * (3 - 2 * t)


def clip(name, seconds, moves):
    """`moves`: object, axis in the vehicle's frame, degrees, from and to in seconds."""
    for obj, axis, degrees, t0, t1 in moves:
        obj.animation_data_create()
        action = bpy.data.actions.new(name + '.' + obj.name)
        obj.animation_data.action = action
        axis = TURN @ V(axis).normalized()
        for f in range(int(seconds * FRAMES) + 1):
            k = ease(min(1, max(0, (f / FRAMES - t0) / (t1 - t0))))
            obj.rotation_quaternion = Matrix.Rotation(math.radians(degrees) * k, 3, axis).to_quaternion()
            obj.keyframe_insert('rotation_quaternion', frame=f)
        for c in action.fcurves:
            for key in c.keyframe_points:
                key.interpolation = 'LINEAR'
        track = obj.animation_data.nla_tracks.new()
        track.name = name
        track.strips.new(name, 0, action)
        obj.animation_data.action = None
        obj.rotation_quaternion = (1, 0, 0, 0)


def animate(o):
    long = on_ramp(0, 0, 1) - on_ramp(0, 0, 0)
    clip('ramp', 3, [
        (o['rail.l'], long, -90, 0, .75), (o['rail.r'], long, 90, 0, .75),
        (o['lip'], (1, 0, 0), 180, .35, 1.6),
        (o['ramp'], (1, 0, 0), 90 + math.degrees(TILT), 1.0, 3)])
    fold = 180 + math.degrees(math.atan2(SHIN.y, SHIN.x))
    clip('gear', 2.5, [
        (o['gear.l'], (0, 0, 1), -fold, 0, 2.5), (o['foot.l'], (0, 0, 1), fold, 0, 2.5),
        (o['gear.r'], (0, 0, 1), fold, 0, 2.5), (o['foot.r'], (0, 0, 1), -fold, 0, 2.5)])


def deliver(objects):
    for i, at in enumerate(ENGINES):
        e = bpy.data.objects.new('engine.%d' % i, None)
        bpy.context.collection.objects.link(e)
        pod = 'nacelle.' + 'lr'[i // 2]
        e.parent = objects[pod]     # unturned, as the ship: -Z ahead, exhaust along +Z
        e.location = TURN @ (at - dict((n, p) for n, p, _ in nodes)[pod])
    animate(objects)
    path = art / 'ships/shuttle.glb'
    bpy.context.scene.render.fps = FRAMES
    bpy.context.scene.frame_set(0)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', export_yup=True, export_animations=True,
                              export_animation_mode='NLA_TRACKS', export_force_sampling=True, export_optimize_animation_size=False,
                              export_extras=False, export_image_format='AUTO')
    tris = sum(len(o.data.polygons) for o in objects.values())
    row = dict(id='ship.shuttle', file='ships/shuttle.glb', tris=tris, license='CC0', source='tools/bpy/switchback.py',
               description='Utility shuttle of the Switchback Cooperative, flown by a crew (docs/SHUTTLE.md). -Z forward, origin on the '
                           'ground. Modelled inside and out. Nodes: case.0 to case.5 (freight, lower tier first, from the ramp forward), '
                           'engine.0 to engine.3 at the exhausts, in nacelle.l and nacelle.r, which the client turns +90 degrees '
                           'about their own X to point them down. Clips: ramp (down to shut), gear (down to up); they move different nodes. '
                           'Paint, wear and the light of the cabin lamps are baked.',
               author='Space Adventure', pbr=True)
    manifest = art / 'manifest.json'
    doc = json.loads(manifest.read_text(encoding='utf8'))
    ids = [r['id'] for r in doc['assets']]
    if row['id'] in ids:
        doc['assets'][ids.index(row['id'])] = row
    else:
        doc['assets'].insert(ids.index('ship.v1') + 1, row)
    manifest.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('SHUTTLE', tris, 'triangles', path.stat().st_size // 1024, 'KB')


bm.normal_update()
bad = [f for f in bm.faces if f.calc_area() < 1e-8]
bmesh.ops.delete(bm, geom=bad, context='FACES')
cull()
uv = bm.loops.layers.uv.new('UVMap')
lamp_uv(uv)
build = art / 'build/shuttle'
build.mkdir(parents=True, exist_ok=True)
signals = picture('signals', paint_signals(), build / 'signals.png')
lit = shiny('Shuttle signals', glow=signals, strength=1.7)
lit.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.01, .01, .01, 1)
clear = shiny('Shuttle glass', alpha=.16)
if DRAFT:
    mats = {i: bpy.data.materials[n] for i, n in enumerate(order)}
    mats[-1], mats[-2] = lit, clear
    deliver(split_nodes(mats, lambda i, n: -1 if i in LAMPS else -2 if i == GLASS else i))
else:
    deliver(split_nodes(bake(), lambda i, n: 2 if i in LAMPS else 3 if i == GLASS else int(n == 'cabin' or n.startswith('case'))))
if '--blend' in sys.argv:
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=sys.argv[sys.argv.index('--blend') + 1])
