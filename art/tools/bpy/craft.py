"""What the crafts share (switchback.py, scout.py): the makers' coats and marks, the tools their
hulls are built with, the baking of paint, wear and lamp light, and the cut into nodes and clips.

A script does `from craft import *`, builds inside `with node(...)`, and ends with `finish_craft`.
Everything is written in the vehicle's frame, in metres: +X to the left of who looks ahead, +Y up,
+Z ahead, origin on the ground. `side()` mirrors what is built inside it. Arguments after `--`:
--maker default|switchback|rivet|lumen, --draft (flat colours, no bake), --fast (few samples),
--blend /absolute/file.blend.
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
MAKER = sys.argv[sys.argv.index('--maker') + 1] if '--maker' in sys.argv else 'default'
V = Vector

# What each maker paints another colour: finish by its role below, then colour, roughness, metal.
COATS = {
    'switchback': {},
    'default': {
        'Oxide red': ('dd7c1f', .48), 'Oxide red shade': ('b9641a', .52), 'Bone enamel': ('d6cfc2', .5),
        'Warm graphite': ('56534f', .6, .1), 'Coal': ('3b3937', .7), 'Umber panel': ('77716a', .66),
        'Umber rib': ('4f4b47', .62, .1), 'Tan leather': ('6b6863', .8), 'Tan leather seam': ('c96f1c', .7),
        'Olive canvas': ('8d877c', .8)},
    'rivet': {
        'Oxide red': ('dc9716', .46), 'Oxide red shade': ('b0740f', .5), 'Bone enamel': ('6f6963', .55, .15),
        'Warm graphite': ('4c4845', .58, .15), 'Coal': ('353230', .68), 'Umber panel': ('5d5a56', .62, .1),
        'Umber rib': ('3d3a38', .6, .15), 'Handrail amber': ('e8a50f', .42), 'Tan leather': ('c25a17', .62),
        'Tan leather seam': ('2f2b29', .75), 'Olive canvas': ('4d4a47', .6), 'Mark white': ('2b2826', .6)},
    'lumen': {
        'Oxide red': ('1b8a94', .36), 'Oxide red shade': ('156b73', .4), 'Bone enamel': ('dcd3c6', .3),
        'Warm graphite': ('7b7672', .5, .1), 'Coal': ('4a4745', .6), 'Umber panel': ('b8aea2', .5),
        'Umber rib': ('8b837b', .5, .05), 'Tread plate': ('6d6966', .45, .4), 'Handrail amber': ('1fa0a8', .36),
        'Tan leather': ('d8cfc3', .55), 'Tan leather seam': ('1b8a94', .5), 'Webbing orange': ('1b8a94', .7),
        'Olive canvas': ('d8cfc3', .4), 'Mark white': ('1b8a94', .4)},
}
# Who flies it: the swatch of docs/visual/FACTIONS.md. The default shuttle is nobody's.
OPERATOR = {'rivet': '2458b8', 'switchback': 'bc442b', 'lumen': '17664f'}.get(MAKER)


def coat(name, *look):
    return finish(name, *COATS[MAKER].get(name, look))



red = coat('Oxide red', '85301f', .5)
redder = coat('Oxide red shade', '6b271b', .55)
cream = coat('Bone enamel', 'c3aa92', .5)
graphite = coat('Warm graphite', '685c54', .6, .1)
coal = coat('Coal', '463e39', .7)
pitch = coat('Pitch', '1b1918', .85)
wall = coat('Umber panel', '5c4e46', .66)
rib = coat('Umber rib', '453b38', .62, .1)
tread = coat('Tread plate', '57504d', .42, .5)
grit = coat('Grip mat', '2f2b2a', .8)
steel = coat('Bright steel', 'b5b0a8', .3, .85)
handle = coat('Handrail amber', 'e8950f', .42)
tan = coat('Tan leather', 'a9662c', .62)
tanner = coat('Tan leather seam', '86491c', .7)
strap = coat('Webbing orange', 'e0651b', .8)
web = coat('Webbing black', '2c2827', .85)
olive = coat('Olive canvas', '6c6a42', .88)
white = coat('Mark white', 'fbf6ee', .5)
crate = coat('Freight case', '4b4542', .5, .1)
swatch = finish('Operator swatch', OPERATOR or '808080', .5)
paper = finish('Operator mark', 'f4efe6', .5)

# Lamps and screens: one small picture (paint_signals), one material. A lamp's face shows
# its whole cell, long side along u.
CELLS = ['amber', 'warm', 'cyan', 'ember', 'panel', 'buttons', 'aft', 'soft', 'green', 'port', 'spare']
lamps = {}
for cell in CELLS:
    lamps[cell] = finish('lamp ' + cell, {'cyan': '35d0ff', 'ember': 'ff4a1c', 'green': '9be04a'}.get(cell, 'ffab35'),
                         .4, light=2.5)
amber, warm, cyan, ember, panel = (lamps[c] for c in ('amber', 'warm', 'cyan', 'ember', 'panel'))
glass = finish('Canopy glass', '9fc4d6', .08)
if MAKER == 'lumen':        # its outside, in three values: the shell, the panels, the dark
    shell = finish('Lumen shell', 'a2aaae', .42)
    mid = finish('Lumen panel', '5d6970', .46, .05)
    slate = finish('Lumen frame', '3b444a', .5, .1)
    night = finish('Lumen recess', '1c2225', .6)
    lens = finish('Lumen lens', '141a20', .12)
dark = finish('Instrument glass', '05080b', .2)     # the client draws on it
tinted = finish('Tinted glass', '2a4a5c', .06)       # a canopy from outside
order = list(materials)

done = bm.faces.layers.int.new('done')     # mirrored already
spot = bm.faces.layers.int.new('spot')     # put in its place already
owner = bm.faces.layers.int.new('owner')   # 1 + index into nodes
book = bm.faces.layers.int.new('book')     # 0 outside, 1 cabin
nodes = []   # (name, pivot, parent)
leans = {}   # degrees a node's own +Z looks up from straight aft, at whom sits there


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


drawn = []       # corners of the marks: what lies under them reads left to right on both sides


def mountain(at, u, v, size, out, color=white, lift=.004):
    """The cooperative's mark: three peaks as one folded ribbon."""
    at, u, v = V(at), V(u), V(v)
    mark = [(-1, -.5), (-.55, .08), (-.42, -.06), (0, .6), (.3, .12), (.44, .3), (1, -.5),
            (.82, -.5), (.44, .02), (.27, -.2), (0, .24), (-.4, -.36), (-.56, -.16), (-.82, -.5)]
    pts, n = flat([at + (u * a + v * b) * size for a, b in mark], out)
    drawn.extend(pts)
    add([q + n * lift for q in pts], [tuple(range(len(pts)))], color)


def ink(at, up, size, out, shapes, color, lift=.004):
    """Flat drawings, `x` to the right of who looks at them, in units of `size`."""
    at, n = V(at), V(out).normalized()
    v = (V(up) - n * V(up).dot(n)).normalized()
    u = v.cross(n)
    for pts in shapes:
        pts, _ = flat([at + (u * a + v * b) * size + n * lift for a, b in pts], n)
        drawn.extend(pts)
        add(pts, [tuple(range(len(pts)))], color)


def bow(r0, r1, a0, a1, n=8, cx=0, cy=0):
    """Pieces of a ring between two angles, in degrees."""
    at = lambda r, k: (cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * k / n)))
    return [[at(r0, k), at(r1, k), at(r1, k + 1), at(r0, k + 1)] for k in range(n)]


slash = lambda x, w=.3, h=1., lean=.5, y=-.5: [(x, y), (x + w, y), (x + w + lean, y + h), (x + lean, y + h)]
EMBLEMS = {
    # Three slashes and two stepped blocks.
    'rivet': [slash(-1.05 + .36 * k, .2, .72, .28) for k in range(3)] +
             [[(.12, .02), (.5, .02), (.66, .4), (.28, .4)], [(.52, -.4), (.9, -.4), (1.06, -.02), (.68, -.02)]],
    # Three arcs, one over the other.
    'lumen': [q for r in (.3, .62, .94) for q in bow(r, r + .15, 28, 152, 8, 0, -.45)],
}


def emblem(at, up, size, out, lift=.004, color=white):
    """The maker's mark."""
    if MAKER == 'switchback':
        mountain(at, V(out).cross(V(up)), up, size, out, color, lift)
    ink(at, up, size, out, EMBLEMS.get(MAKER, ()), color, lift)


def letters(text, at, up, size, out, color=graphite, w=.17, lift=.004):
    """Stencil capitals; `at` is the middle, `size` their height."""
    runs = {
        'S': [[(.6, 1), (0, 1), (0, .5), (.6, .5), (.6, 0), (0, 0)]], 'D': [[(0, 0), (0, 1), (.42, 1), (.6, .8), (.6, .2), (.42, 0), (0, 0)]],
        '4': [[(.12, 1), (0, .35), (.6, .35)], [(.45, .7), (.45, 0)]], '1': [[(.12, .82), (.32, 1), (.32, 0)]], '-': [[(.1, .5), (.5, .5)]],
    }
    pen, shapes = 0, []
    for c in text:
        for run in runs[c]:
            for (x0, y0), (x1, y1) in zip(run, run[1:]):
                d = math.hypot(x1 - x0, y1 - y0)
                a, b = (x1 - x0) / d * w / 2, (y1 - y0) / d * w / 2
                x0, y0, x1, y1 = x0 - a * .98, y0 - b * .98, x1 + a * .98, y1 + b * .98
                shapes.append([(pen + x0 + b, y0 - a), (pen + x1 + b, y1 - a), (pen + x1 - b, y1 + a), (pen + x0 - b, y0 + a)])
        pen += .86
    pen -= .26
    ink(at, up, size, out, [[(x - pen / 2, y - .5) for x, y in q] for q in shapes], color, lift)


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


# ---- shells, bolts and lids -----------------------------------------------------------------
X = V((1, 0, 0))


def pad(at, size, color=tan, rot=None, bevel=.05):
    cube(at, size, color, bevel, rot, 2 if min(size) > .115 else 1, True)


def rect(z0, z1, y0, y1, c=0):
    """A flank panel between two stations and two heights, corners clipped by c."""
    if not c:
        return [(z0, y0), (z1, y0), (z1, y1), (z0, y1)]
    return [(z0 - c, y0), (z1 + c, y0), (z1, y0 + c), (z1, y1 - c), (z1 + c, y1), (z0 - c, y1), (z0, y1 - c), (z0, y0 + c)]


def bigbolt(p, out, r=.085, ring=coal, head=steel, h=1.):
    """A bolt one sees from across the field: a round washer and a hexagon head."""
    p, n = V(p), V(out).normalized()
    u = n.orthogonal().normalized()
    w = n.cross(u)
    loop = lambda r, up, m: [p + n * up * h + r * (math.cos(k * math.tau / m) * u + math.sin(k * math.tau / m) * w) for k in range(m)]
    rings([loop(r, 0, 8), loop(r, .025, 8)], ring, cap=ring)
    rings([loop(r * .64, .025, 6), loop(r * .54, .064, 6)], head, cap=head)


def roll(loops, color, ends=(None, None), smooth=True, bands=None):
    """A skin over closed loops of equal length. `bands` colours the gaps between loops."""
    m = len(loops[0])
    verts = [[bm.verts.new(p) for p in l] for l in loops]
    c0 = sum(loops[0], V()) / m
    c1 = sum(loops[1], V()) / m
    a, b, c = loops[0][0], loops[0][1], loops[1][1]
    n = (b - a).cross(c - b)
    if n.length < 1e-9 or abs(n.normalized().dot(((a + b) / 2 - c0).normalized())) < .05:
        n = (b - a).cross(c1 - c0)
    turned = n.dot((a + b) / 2 - c0) < 0
    for j in range(len(loops) - 1):
        for i in range(m):
            k = (i + 1) % m
            f = [verts[j][i], verts[j][k], verts[j + 1][k], verts[j + 1][i]]
            face = bm.faces.new(f[::-1] if turned else f)
            face.material_index = order.index((bands or {}).get(j, color))
            face.smooth = smooth
    for l, d, col in ((loops[0], c0 - c1, ends[0]), (loops[-1], c1 - c0 if len(loops) == 2 else sum(loops[-1], V()) / m - sum(loops[-2], V()) / m, ends[1])):
        if col:
            add(flat(l, d)[0], [tuple(range(m))], col)


def grid(rows, color, towards, smooth=True):
    """A skin over rows of points; color(j, i) or one name; its front looks to `towards` (a point) from outside."""
    verts = [[bm.verts.new(p) for p in r] for r in rows]
    for j in range(len(rows) - 1):
        for i in range(len(rows[0]) - 1):
            pts = [rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]]
            n = (pts[2] - pts[0]).cross(pts[3] - pts[1])
            if n.length < 1e-7:
                continue
            mid = sum(pts, V()) / 4
            f = [verts[j][i], verts[j][i + 1], verts[j + 1][i + 1], verts[j + 1][i]]
            face = bm.faces.new(f if n.dot(mid - V((towards[0], towards[1], mid.z))) > 0 else f[::-1])
            face.material_index = order.index(color(j, i) if callable(color) else color)
            face.smooth = smooth


def oval(cx, cy, w, h, z, n=20, p=3.):
    """A squircle across the ship."""
    f = lambda c: math.copysign(abs(c) ** (2 / p), c)
    return [V((cx + w / 2 * f(math.cos(math.tau * (k + .5) / n)), cy + h / 2 * f(math.sin(math.tau * (k + .5) / n)), z)) for k in range(n)]


def slab(pts, n, h0, h1, color, bevel=.03):
    """A prism on a polygon, from h0 to h1 along n."""
    m = len(pts)
    p = [q + n * h for h in (h0, h1) for q in pts]
    shape(p, [tuple(range(m)), tuple(range(m, 2 * m))] + [(i, (i + 1) % m, (i + 1) % m + m, i + m) for i in range(m)], color, bevel)


def ease_(t):
    t = min(1, max(0, t))
    return t * t * (3 - 2 * t)


def cuts(stops, seams, w=.028, d=.035):
    """Stops along a skin with a joint sunk at each of `seams`: (place, depth) and, between them, 'joint' or a number."""
    marks = sorted([(p, 0) for p in stops if all(abs(p - q) > w * 1.2 for q in seams)] + [(q, 1) for q in seams], reverse=stops[0] > stops[-1])
    down = -1 if stops[0] > stops[-1] else 1
    at, bands, n = [], [], 0
    for p, cut in marks:
        if at:
            bands.append(n)
        if cut:
            at += [(p - down * w, 0), (p - down * w * .55, d), (p + down * w * .55, d), (p + down * w, 0)]
            bands += ['joint'] * 3
            n += 1
        else:
            at.append((p, 0))
    return at, bands


def skin(rows, paint, centre, closed=False):
    """A shell over rows of points. paint(j, i) names the colour; joints stay flat, so the panels keep their own shading."""
    m = len(rows[0])
    verts = [[bm.verts.new(p) for p in r] for r in rows]
    for j in range(len(rows) - 1):
        for i in range(m if closed else m - 1):
            k = (i + 1) % m
            pts = [rows[j][i], rows[j][k], rows[j + 1][k], rows[j + 1][i]]
            n = (pts[2] - pts[0]).cross(pts[3] - pts[1])
            c = paint(j, i)
            if n.length < 1e-7 or c is None:
                continue
            mid_ = sum(pts, V()) / 4
            f = [verts[j][i], verts[j][k], verts[j + 1][k], verts[j + 1][i]]
            face = bm.faces.new(f if n.dot(mid_ - V((centre[0], centre[1], mid_.z))) > 0 else f[::-1])
            face.material_index = order.index(c)
            face.smooth = c != night


def drape(fn, us, vs, color, h=.012):
    """A patch that lies on a shell: fn(u, v, h) is the shell."""
    for u0, u1 in zip(us, us[1:]):
        for v0, v1 in zip(vs, vs[1:]):
            pts = [fn(u0, v0, h), fn(u1, v0, h), fn(u1, v1, h), fn(u0, v1, h)]
            quad(*pts, color, fn((u0 + u1) / 2, (v0 + v1) / 2, h + .1) - fn((u0 + u1) / 2, (v0 + v1) / 2, h))


def span(a, b, n=1):
    return [a + (b - a) * k / n for k in range(n + 1)]


def hatch(fn, u0, u1, v0, v1, color, nu=1, nv=1, w=.03):
    """A flush lid in its dark joint, a teal key at its corner."""
    a, b = math.copysign(w, u1 - u0), math.copysign(w * (1 if abs(v1 - v0) < 3 else 60), v1 - v0)     # v in metres or in degrees
    us, vs = [u0, *span(u0 + a, u1 - a, nu), u1], [v0, *span(v0 + b, v1 - b, nv), v1]
    drape(fn, us, vs[:2], night, .022)
    drape(fn, us, vs[-2:], night, .022)
    drape(fn, us[:2], vs[1:-1], night, .022)
    drape(fn, us[-2:], vs[1:-1], night, .022)
    drape(fn, us[1:-1], vs[1:-1], color, .024)
    drape(fn, [u0 + a * 1.8, u0 + a * 4], [v0 + b * 1.8, v0 + b * 4], red, .03)


def louvre(fn, u0, u1, v0, v1, n, nu=1, color=None):
    """Slats across a dark opening."""
    drape(fn, span(u0, u1, nu), span(v0, v1, 2), night, .01)
    for k in range(n):
        v = v0 + (v1 - v0) * (k + .5) / n
        e = (v1 - v0) / n * .22
        drape(fn, span(u0 + (u1 - u0) * .05, u1 - (u1 - u0) * .05, nu), [v - e, v + e], color or mid, .03)


def optic(at, n, r, eye=None):
    """A lens in its ring, flush with the shell."""
    n = V(n).normalized()
    u = n.orthogonal().normalized()
    w = n.cross(u)
    loop = lambda r, h, m=12: [V(at) + n * h + r * (math.cos(k * math.tau / m) * u + math.sin(k * math.tau / m) * w) for k in range(m)]
    rings([loop(r, 0), loop(r * .94, .022), loop(r * .74, .022), loop(r * .7, .006)], night)
    add(loop(r * .72, .008), [tuple(range(12))], lens)
    lamp(loop(r * .34, .01), eye or cyan, n, None, 0, .006)


# ---- finishing ------------------------------------------------------------------------------
TURN = Matrix(((-1, 0, 0), (0, 0, 1), (0, 1, 0)))    # vehicle to Blender; glTF then has the nose at -Z
FRAMES = 30
LAMPS = {order.index(n) for n in lamps.values()}
GLASS = order.index(glass)
TINT = order.index(tinted)
DARK = order.index(dark)


def cull(buried):
    """Drop small faces nobody can see: those `buried` names, and those inside another solid or under a plate."""
    dirs = []
    for i in range(20):
        h = (i + .5) / 20
        a = i * 2.39996
        r = math.sqrt(1 - h * h)
        dirs.append(V((r * math.cos(a), r * math.sin(a), h)))
    dead = [f for f in bm.faces if buried(f)]
    print('CULL', len(dead), 'against the shell')
    bmesh.ops.delete(bm, geom=dead, context='FACES')
    dead = []
    for part in range(1, len(nodes) + 1):
        faces = [f for f in bm.faces if f[owner] == part]
        bm.verts.index_update()
        verts = {}
        polys = [[verts.setdefault(v, len(verts)) for v in f.verts] for f in faces if f.material_index not in (GLASS, TINT)]
        tree = BVHTree.FromPolygons([v.co for v in verts], polys)
        for f in faces:
            if f.material_index in (GLASS, TINT) or f.calc_area() > .9:
                continue
            n = f.normal
            c = f.calc_center_median()
            if any(abs((v.co - c).dot(n)) > .002 for v in f.verts):
                continue        # a bent quad's middle may lie under its own triangles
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
        screen = names[cell] in ('buttons', 'aft', 'spare')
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
    C = lambda h: np.array([pow(b / 255, 2.2) for b in bytes.fromhex(h)], np.float32)
    def strip(edge, core, hard=.55):
        d = np.minimum(np.minimum(v, 1 - v) * 2, np.minimum(u, 1 - u) * 12)
        k = np.clip(d / hard, 0, 1)[..., None] ** .8
        return C(edge) * (1 - k) + C(core) * k
    def canvas(back):
        return np.ones((cell, cell, 3), np.float32) * C(back)
    def over(img, mask, color, a=1.):
        return img * (1 - mask * a) + C(color) * mask * a
    pics = {
        'amber': strip('e86a04', 'ffb347'), 'warm': strip('ff9a38', 'ffdfb4', .34),
        'cyan': strip('0c86d8', 'a5f0ff'), 'ember': strip('c22a06', 'ff7a3a'), 'soft': strip('b06018', 'ffb75e', .9),
        'green': strip('3c8a12', 'c8ff6a'),
        'port': strip('0a2030', '1c4a66'), 'spare': canvas('1a0f06'),
    }
    if MAKER == 'lumen':
        pics.update(port=canvas('8fe6fb'), amber=pics['cyan'], warm=strip('c9dde2', 'fffdf6', .34))
    for j in range(4):
        for i in range(4):          # a square lamp of sixteen cells
            pics['spare'] = over(pics['spare'], box(.05 + .235 * i, .05 + .235 * j, .245 + .235 * i, .245 + .235 * j), 'ffb347')
    p = canvas('12100f')
    for k in range(4):
        p = over(p, box(.08, .12 + k * .22, .92, .2 + k * .22), '5c3412')
    pics['panel'] = p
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


def bake(build, title, stuff, density, aside=(), turns=(), shows=None, shut=None, shade=((1.1, .42), (2.2, .25))):
    """Unwrap both books, bake them, and return the materials: outside, inside and `stuff`.

    density(name, y, ny, x, z, area) -> how many texels an island of the outside (name) gets, see unwrap.
    aside: nodes of the outside that move, baked where they neither shade nor light the rest.
    turns: nodes of the inside that move: the rest throws light on them, and they no shade on it.
    shows, shut: which faces of the outside show with the craft shut, and the pose they are baked in.
    shade: how far the wide shade reaches and how dark it gets, outside and inside.
    """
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
    throw['spare'] = throw['amber']
    if MAKER == 'lumen':
        throw.update(port=(.6, 2.6, 4), amber=(.7, 2.6, 3.2), warm=(4.2, 4, 3.6))
    for name, m in lamps.items():
        colors[order.index(m)] = throw.get(name, (.35, .45, .5))
    tint = bm.loops.layers.float_color.new('tint')
    surf = bm.loops.layers.float_color.new('surf')
    under = bm.loops.layers.float_color.new('under')
    cloth = {order.index(m) for m in (tan, tanner, strap, web, olive, white)}     # does not chip
    movers = [k for k, (n, _, _) in enumerate(nodes, 1) if n.startswith(turns)] if turns else []
    for f in bm.faces:
        for l in f.loops:
            l[under] = (1, 1, 1, 1) if shows and shows(f) or f[owner] in movers else (0, 0, 0, 1)
            l[tint] = (*colors[f.material_index], 1)
            l[surf] = (*surfaces[f.material_index], float(f.material_index not in cloth), 1)
    objects = []
    for b, name in enumerate(('outside', 'inside')):
        part = bm.copy()
        layer = part.faces.layers.int['book']
        bmesh.ops.delete(part, geom=[f for f in part.faces if f[layer] != b], context='FACES')
        part.faces.ensure_lookup_table()
        for f in part.faces:
            f.material_index = 1 if f.material_index in LAMPS or f.material_index == DARK else 2 if f.material_index in (GLASS, TINT) else 0
        mesh = bpy.data.meshes.new(name)
        part.to_mesh(mesh)
        part.free()
        obj = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(obj)
        objects.append(obj)
        unwrap(obj, b, density)
    # Copy the new coordinates back: both meshes keep the order of their faces.
    source = [iter(o.data.polygons) for o in objects]
    data = [o.data.uv_layers['UVMap'].data for o in objects]
    for f in bm.faces:
        p = next(source[f[book]])
        for l, i in zip(f.loops, p.loop_indices):
            l[bm.loops.layers.uv['UVMap']].uv = data[f[book]][i].uv
    outside, inside = objects
    # What moves outside bakes far from the hull, so neither shades or lights the other.
    pods = [k for k, (n, _, _) in enumerate(nodes, 1) if n.startswith(aside)] if aside else []
    mesh = outside.data
    for i in {i for p in mesh.polygons if mesh.attributes['owner'].data[p.index].value in pods for i in p.vertices}:
        mesh.vertices[i].co.x += math.copysign(40, mesh.vertices[i].co.x)
    # What moves inside, too. It comes back once, for the light that falls on it.
    away(inside, turns, 40)
    # Only one of the two is there while it bakes: shades and light are its own.
    books = []
    for b, obj in enumerate(objects):
        objects[1 - b].hide_render = True
        obj.hide_render = False
        books.append(Book(obj, b, build, back(inside, turns) if b else shut and shut(outside), shade[b]))
        books[b].look()
        books[b].shut_look()
    # The inside sees only itself. The outside also gets what the open craft lets out.
    books[1].light()
    outside.hide_render = False
    books[0].light()
    pictures = [book_.save() for book_ in books]
    for obj in objects:
        bpy.data.objects.remove(obj)
    return [shiny(title + ' hull', *pictures[0], 1.), shiny(title + ' cabin', *pictures[1], 1.), *stuff]


def unwrap(obj, b, density):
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
        for i in list(twin):        # a mark's shade must not show, mirrored, under the other one
            p = mesh.polygons[i]
            box = [[f(mesh.vertices[k].co[a] for k in p.vertices) for f in (min, max)] for a in range(3)]
            if any(abs((q - p.center).dot(p.normal)) < .12 and all(lo - .12 < q[a] < hi + .12 for a, (lo, hi) in enumerate(box)) for q in drawn if q.x < 0):
                del twin[i]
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
    names = [n for n, _, _ in nodes]
    layer = mesh.uv_layers['UVMap'].data
    for island in mesh_linked_uv_islands(mesh):
        polys = [mesh.polygons[i] for i in island]
        if polys[0].material_index or polys[0].index in twin:
            continue
        area = sum(p.area for p in polys) + 1e-9
        y = sum(p.center.y * p.area for p in polys) / area
        ny = sum(p.normal.y * p.area for p in polys) / area
        x, z = (sum(p.center[a] * p.area for p in polys) / area for a in (0, 2))
        k = density(names[mesh.attributes['owner'].data[polys[0].index].value - 1], b, V((x, y, z)), ny, area)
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

    def __init__(self, obj, b, build, pose, shade):
        self.obj, self.b, self.build, self.pose = obj, b, build, pose
        self.run, self.mode = workbench(obj, b, shade)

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
        """What the craft shows when shut is painted and lit in that pose; what moves inside is only lit in its place."""
        if not self.pose:
            return
        self.mode('mask')
        self.under = self.run('EMIT', 1) > .5
        if self.b:
            return
        with self.pose():
            self.mode('paint')
            self.base = np.where(self.under, self.run('EMIT', 48), self.base)
            self.mode('bare')
            self.bare = np.where(self.under, self.run('EMIT', 24), self.bare)

    def light(self):
        """What the lamps throw on it, times the paint without its wide shade."""
        self.mode('light')
        glow = self.run('DIFFUSE', 1500, pass_filter={'DIRECT', 'INDIRECT'})
        if self.under is not None:
            with self.pose():
                glow = np.where(self.under, self.run('DIFFUSE', 1500, pass_filter={'DIRECT', 'INDIRECT'}), glow)
        self.glow = 1 - np.exp(-glow * self.bare * GAIN[self.b])
        if self.b == 0:
            self.glow = self.glow.reshape(SIDE // 2, 2, SIDE // 2, 2, 3).mean((1, 3))

    def save(self):
        n = self.obj.name
        return [picture(n + k, px, self.build / (n + k + '.jpg'), q)
                for k, px, q in (('', self.base, 93), ('_orm', self.orm, 90), ('_glow', self.glow, 93))]


def away(obj, turns, far):
    """Take the moving parts out of the unwrapped cabin, `far` metres up."""
    if not turns:
        return
    mesh = obj.data
    names = [n for n, _, _ in nodes]
    for i in {i for p in mesh.polygons if names[mesh.attributes['owner'].data[p.index].value - 1].startswith(turns) for i in p.vertices}:
        mesh.vertices[i].co.y += far
    mesh.update()


def back(obj, turns):
    """A pose: the moving parts in their place."""
    @contextmanager
    def pose():
        away(obj, turns, -40)
        yield
        away(obj, turns, 40)
    return turns and pose


def workbench(obj, b, wide):
    """The material that paints `obj`, and how to switch and run it."""
    scene = bpy.context.scene
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    target = bpy.data.images.new('target', SIDE * 2, SIDE * 2, alpha=False, float_buffer=True)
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
        # Twice the size, a quarter of the samples: slanted edges come out smooth when it is halved.
        scene.cycles.samples = max(1, samples // (4 if '--fast' not in sys.argv else 64))
        scene.cycles.max_bounces = 6
        scene.cycles.diffuse_bounces = 5
        scene.cycles.use_adaptive_sampling = False
        scene.render.bake.margin = 12
        scene.render.bake.margin_type = 'EXTEND'
        bpy.ops.object.bake(type=kind, **kw)
        px = np.empty(SIDE * SIDE * 16, np.float32)
        target.pixels.foreach_get(px)
        return px.reshape(SIDE, 2, SIDE, 2, 4)[::-1, :, :, :, :3].mean((1, 3))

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
    shade = ramp_(ao(wide[0], samples=32), .0, .95, wide[1], 1)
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
    hi.inputs['B'].default_value = (.95, .78, .62, 1) if b or MAKER != 'lumen' else (.62, .72, .78, 1)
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
        lean = Matrix.Rotation(-math.radians(leans.get(name, 0)), 3, 'X')
        for v in part.verts:
            v.co = lean.inverted() @ (TURN @ v.co - origin)
        used = []
        for f in part.faces:
            s = slot(f.material_index, name)
            if s not in used:
                used.append(s)
            f.material_index = used.index(s)
        part.normal_update()        # turned above; a bent outline is cut by its normal
        bmesh.ops.triangulate(part, faces=list(part.faces))
        for layer in list(part.faces.layers.int):
            part.faces.layers.int.remove(layer)
        for layer in list(part.loops.layers.float_color):
            part.loops.layers.float_color.remove(layer)      # the bake's own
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
        obj.rotation_quaternion = lean.to_quaternion()
        objects[name] = obj
        print('NODE', name, len(mesh.polygons), 'triangles', len(used), 'materials')
    return objects


def ease(t):
    return t * t * (3 - 2 * t)


def clip(name, seconds, moves):
    """`moves`: object, axis in the vehicle's frame, degrees, from and to in seconds; or the degrees as a function of the time."""
    for obj, axis, degrees, *when in moves:
        obj.animation_data_create()
        action = bpy.data.actions.new(name + '.' + obj.name)
        obj.animation_data.action = action
        axis = TURN @ V(axis).normalized()
        for f in range(int(seconds * FRAMES) + 1):
            angle = degrees(f / FRAMES) if callable(degrees) else degrees * ease(min(1, max(0, (f / FRAMES - when[0]) / (when[1] - when[0]))))
            obj.rotation_quaternion = Matrix.Rotation(math.radians(angle), 3, axis).to_quaternion()
            obj.keyframe_insert('rotation_quaternion', frame=f)
        for c in action.fcurves:
            for key in c.keyframe_points:
                key.interpolation = 'LINEAR'
        track = obj.animation_data.nla_tracks.new()
        track.name = name
        track.strips.new(name, 0, action)
        obj.animation_data.action = None
        obj.rotation_quaternion = (1, 0, 0, 0)


def write_glb(key):
    path = art / ('ships/' + key + '.glb')
    bpy.context.scene.render.fps = FRAMES
    bpy.context.scene.frame_set(0)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', export_yup=True, export_animations=True,
                              export_animation_mode='NLA_TRACKS', export_force_sampling=True, export_optimize_animation_size=False,
                              export_extras=False, export_image_format='AUTO')
    return path


def write_row(row, after='ship.'):
    """Put the asset in the manifest, in its old place or after the last of its kind."""
    manifest = art / 'manifest.json'
    doc = json.loads(manifest.read_text(encoding='utf8'))
    ids = [r['id'] for r in doc['assets']]
    if row['id'] in ids:
        doc['assets'][ids.index(row['id'])] = row
    else:
        doc['assets'].insert(max(i for i, k in enumerate(ids) if k.startswith(after)) + 1, row)
    manifest.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + '\n', encoding='utf8')


def finish_craft(key, title, deliver, page_uv, density, cabin, buried=lambda f: False, **how):
    """Clean the mesh, bake it (or, with --draft, not), cut it into nodes and hand them to `deliver`.
    page_uv(layer) lays the pages on what the client draws on; cabin: names of the inside's nodes; `how` goes to bake."""
    bm.normal_update()
    bad = [f for f in bm.faces if f.calc_area() < 1e-8]
    bmesh.ops.delete(bm, geom=bad, context='FACES')
    cull(buried)
    uv = bm.loops.layers.uv.new('UVMap')
    lamp_uv(uv)
    page_uv(uv)
    build = art / 'build' / key
    build.mkdir(parents=True, exist_ok=True)
    signals = picture('signals', paint_signals(), build / 'signals.png')
    lit = shiny(title + ' signals', glow=signals, strength=1.7)
    lit.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.01, .01, .01, 1)
    clear = shiny(title + ' glass', alpha=.16)
    bubble = shiny(title + ' tinted glass', alpha=.42)
    bubble.use_backface_culling = True
    bubble.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.03, .07, .1, 1)
    bubble.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .06
    instrument = shiny(title + ' screen')
    instrument.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.002, .003, .004, 1)
    instrument.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .2
    if DRAFT:
        mats = {i: bpy.data.materials[n] for i, n in enumerate(order)}
        mats[-1], mats[-2], mats[-3], mats[DARK] = lit, clear, bubble, instrument
        deliver(split_nodes(mats, lambda i, n: -1 if i in LAMPS else -2 if i == GLASS else -3 if i == TINT else i))
    else:
        mats = bake(build, title, [lit, clear, instrument, bubble], density, **how)
        deliver(split_nodes(mats, lambda i, n: 2 if i in LAMPS else 3 if i == GLASS else 4 if i == DARK else 5 if i == TINT else int(n.startswith(cabin))))
    if '--blend' in sys.argv:
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=sys.argv[sys.argv.index('--blend') + 1])
