"""The placeable stations, the chest and the dropped bag in the neutral look (docs/visual/ITEM_SET.md), and the picture of a dock site.

blender --factory-startup -b --python-exit-code 1 -P art/tools/bpy/machines.py -- OUT_DIR [prop.id ...]

`icon.bench`, `icon.forge`, `icon.dock` and `icon.site` are models for a picture
only, made outside art/ and then drawn with icon.py (yaw 55, pitch 20; the dock
235, 24): the bench and the forge with the working head and screen the client
bolts on (art/icons/structure.bench.png, structure.forge.png), the dock with a
rover on it (structure.dock.png), and the kit a dock is carried as (site.dock.png).

Metres, base at the origin, +Y up, front -Z (seen from the front, +X is on the
left). Each fits its box in server/internal/sim/props.go PropBoxes. The kit's
paint is made for things one holds: a machine is built S times smaller, painted
and baked, and scaled up, so its wear, dirt and rounded edges are S times larger.
"""
import json
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake_item as bi  # noqa: E402
import parts  # noqa: E402
from parts import b, cut  # noqa: E402

parts.PATCHY = True
# At a machine's size a texel is 3 to 4 mm: the hand-held grain would only be noise.
parts.PAINTS.update({k: (*v[:5], 260, v[6]) for k, v in parts.PAINTS.items()})
parts.PAINTS.update({
    "brick": ((0.235, 0.105, 0.062), (0.36, 0.22, 0.15), 0.0, 0.92, 0.88, 300, 0.30),
    "soot": ((0.018, 0.015, 0.014), (0.05, 0.042, 0.038), 0.0, 0.95, 0.90, 300, 0.20),
    "wood": ((0.225, 0.130, 0.066), (0.33, 0.215, 0.125), 0.0, 0.70, 0.62, 300, 0.12),
    "wood2": ((0.185, 0.102, 0.050), (0.29, 0.185, 0.105), 0.0, 0.72, 0.62, 300, 0.12),
    "ore": ((0.150, 0.082, 0.052), (0.27, 0.165, 0.110), 0.1, 0.88, 0.75, 300, 0.40),
    "copper": ((0.43, 0.185, 0.090), (0.62, 0.33, 0.19), 0.9, 0.42, 0.30, 260, 0.04),
    "canvas": ((0.150, 0.142, 0.105), (0.27, 0.255, 0.200), 0.0, 0.92, 0.88, 900, 0.35),
    "strap": ((0.040, 0.040, 0.038), (0.10, 0.10, 0.095), 0.0, 0.85, 0.80, 900, 0.30),
    "leather": ((0.115, 0.058, 0.028), (0.23, 0.135, 0.075), 0.0, 0.62, 0.55, 700, 0.25),
})
parts.LAMPS.update({"ember": (1.0, 0.16, 0.012), "molten": (1.0, 0.44, 0.07), "lit": (0.045, 0.19, 0.19)})

S = 7.0      # set by main() for each item


def P(p):
    return tuple(v / S for v in p)


# ---- the kit's shapes, in real metres ----------------------------------------

def box(mat, size, at, bevel=0.007, turn=(0, 0, 0), taper=1.0):
    if bevel < 0.014:       # one chamfer; the kit gives a wide one two
        bevel = min(bevel, 0.0011 * S)
    return parts.box(mat, P(size), P(at), bevel / S, turn, taper)


def slab(mat, outline, width, x=0.0, bevel=0.007, taper=1.0):
    return parts.slab(mat, [P(p) for p in outline], width / S, x / S, bevel / S, 0, taper)


def lathe(mat, profile, at=(0, 0, 0), axis="y", sides=24, squash=(1.0, 1.0), closed=False):
    return parts.lathe(mat, [P(p) for p in profile], P(at), axis, sides, squash, closed)


def rod(mat, a0, a1, r, at, axis, c=0.004, sides=12):
    return parts.rod(mat, a0 / S, a1 / S, r / S, P(at), axis, c / S, sides)


def stud(mat, a0, a1, r, at, axis, sides=6):
    """A plain rod whose foot (a0) is buried: no face there, no chamfer."""
    return lathe(mat, [(a0, r), (a1, r), (a1, 0)], at, axis, sides)


def bolt(at, axis, out, r=0.012):
    """A hexagon head standing `out` (+1 or -1) along an axis."""
    h = r * 0.8 * out
    return lathe("steel", [(-0.002 * out, r), (h * 0.7, r), (h, r * 0.75), (h, 0)], at, axis, 6)


def bolts(points, axis, out, r=0.012):
    return [bolt(p, axis, out, r) for p in points]


def pipe(mat, points, r, bend=0.06, sides=12, steps=4):
    """A bent pipe through the points, its corners rounded by `bend`."""
    pts = [Vector(p) for p in points]
    path = [pts[0]]
    for p, q, s in zip(pts, pts[1:], pts[2:]):
        k = min(bend, (p - q).length * 0.49, (s - q).length * 0.49)
        a, c = q + (p - q).normalized() * k, q + (s - q).normalized() * k
        path += [(1 - t) ** 2 * a + 2 * t * (1 - t) * q + t * t * c for t in (i / steps for i in range(steps + 1))]
    path.append(pts[-1])
    bm = bmesh.new()
    d = (path[1] - path[0]).normalized()
    n = d.orthogonal().normalized()
    rings = []
    for i, p in enumerate(path):
        e = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        n = (n - e * n.dot(e)).normalized()
        m = e.cross(n)
        rings.append([bm.verts.new(b(tuple((p + r * (math.cos(a) * n + math.sin(a) * m)) / S))) for a in (2 * math.pi * (j + 0.5) / sides for j in range(sides))])
    for u, v in zip(rings, rings[1:]):
        for j in range(sides):
            bm.faces.new((u[j], u[(j + 1) % sides], v[(j + 1) % sides], v[j]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1][::-1])
    return mesh(bm, mat)


def mesh(bm, mat):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("part")
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("part", me)
    bpy.context.collection.objects.link(o)
    bi.activate(o)
    return parts.finish("part", mat)


def lump(mat, at, r, seed, squash=(1, 1, 1), rough=0.28, detail=1):
    """A broken rock."""
    rnd = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=1)
    for v in bm.verts:
        k = r * (1 - rough * rnd.random())
        v.co = b(tuple((at[i] + c * k * squash[i]) / S for i, c in enumerate((v.co.x, v.co.y, v.co.z))))
    return mesh(bm, mat)


def flange(at, axis, r, w=0.022, n=5, mat="steel"):
    """A bolted pipe joint."""
    i = "xyz".index(axis)
    t = [rod(mat, -w, w, r, at, axis, 0.004, 12)]
    for k in range(n):
        a = 2 * math.pi * k / n
        p = list(at)
        p[(i + 1) % 3] += r * 0.80 * math.cos(a)
        p[(i + 2) % 3] += r * 0.80 * math.sin(a)
        p[i] -= w
        t += [lathe("graphite", [(-0.006, 0), (-0.006, r * 0.14), (2 * w + 0.006, r * 0.14), (2 * w + 0.006, 0)], p, axis, 5)]
    return t


def wheel(at, axis, r, mat="orange", tube=0.011, spokes=4):
    """A valve handwheel."""
    ring = [(tube * math.sin(a), r + tube * math.cos(a)) for a in (2 * math.pi * k / 6 for k in range(6))]
    t = [lathe(mat, ring, at, axis, 20, closed=True), rod("steel", -tube * 1.6, tube * 1.6, tube * 2, at, axis, 0.003, 10)]
    i = "xyz".index(axis)
    for k in range(spokes):
        a = 2 * math.pi * k / spokes + 0.4
        p = list(at)
        p[(i + 1) % 3] += r * math.cos(a)
        p[(i + 2) % 3] += r * math.sin(a)
        t.append(pipe(mat, [at, p], tube * 0.7, sides=6))
    return t


def louvres(at, w, h, n, face=-1, mat="graphite"):
    """A framed grille on a front (face -1) or a back: slats over a dark opening."""
    x, y, z = at
    t = [box("dark", (w, h, 0.010), (x, y, z), 0.002)]
    for s in (-1, 1):
        t += [box(mat, (0.022, h + 0.04, 0.030), (x + s * (w / 2 + 0.008), y, z + face * 0.008), 0.004), box(mat, (w + 0.03, 0.022, 0.030), (x, y + s * (h / 2 + 0.008), z + face * 0.008), 0.004)]
    for k in range(n):
        t.append(box(mat, (w, h / n * 0.62, 0.006), (x, y + h / 2 - h * (k + 0.5) / n, z + face * 0.012), 0.0015, turn=(-face * 32, 0, 0)))
    return t


def end_plate(mat, x, y, z, h, d, s, head=0.011):
    """A bolted service plate on an end wall: its middle on the wall at x, h high and d deep, facing s."""
    t = [box(mat, (0.022, h, d), (x + s * 0.004, y, z), 0.007)]
    return t + bolts([(x + s * 0.015, y + p * (h / 2 - 0.035), z + q * (d / 2 - 0.035)) for p in (-1, 1) for q in (-1, 1)], "x", s, head)


def curve(points, n=4):
    """A smooth line through the points."""
    v = [Vector(p) for p in points]
    v = [2 * v[0] - v[1]] + v + [2 * v[-1] - v[-2]]
    out = []
    for p, q, u, w in zip(v, v[1:], v[2:], v[3:]):
        out += [tuple(0.5 * (2 * q + (u - p) * t + (2 * p - 5 * q + 4 * u - w) * t * t + (3 * q - p - 3 * u + w) * t ** 3)) for t in (i / n for i in range(n))]
    return out + [tuple(points[-1])]


# ---- the stations -------------------------------------------------------------

def smelter():
    """Placeable smelter (structure.smelter): a banded shaft furnace on a skid, an ore hopper over it, a glowing tap that runs
    into two ingot moulds, a blower with its wind pipe and a flue. Base at the origin, up +Y, faces -Z; 1.8 x 1.2 m, 1.5 m tall."""
    cx, cz = 0.33, 0.08
    t = []
    for z in (-0.50, 0.50):
        t.append(box("graphite", (1.76, 0.10, 0.12), (0, 0.055, z), 0.010))
    for x in (-0.80, -0.30, 0.20, 0.80):
        t.append(box("graphite", (0.10, 0.08, 1.10), (x, 0.060, 0), 0.008))
    t += [box("steel", (1.70, 0.018, 1.08), (0, 0.108, 0), 0.004)]
    # the furnace: refractory seen at the foot, a white jacket between steel bands
    t += [lathe("graphite", [(0.11, 0), (0.11, 0.40), (0.17, 0.42), (0.20, 0.42), (0.20, 0)], (cx, 0, cz), sides=36),
          lathe("brick", [(0.19, 0.38), (0.36, 0.40), (0.36, 0)], (cx, 0, cz), sides=36),
          lathe("graphite", [(0.35, 0.40), (0.36, 0.435), (0.41, 0.435), (0.42, 0.42), (0.42, 0)], (cx, 0, cz), sides=36),
          lathe("enamel", [(0.41, 0.405), (0.88, 0.405), (0.96, 0.34), (0.96, 0)], (cx, 0, cz), sides=36),
          lathe("graphite", [(0.655, 0.41), (0.66, 0.428), (0.70, 0.428), (0.705, 0.41)], (cx, 0, cz), sides=36),
          lathe("graphite", [(0.94, 0.33), (0.94, 0.375), (0.985, 0.375), (1.00, 0.36), (1.00, 0.24), (1.10, 0.20), (1.10, 0)], (cx, 0, cz), sides=36)]
    for k in range(18):
        a = 2 * math.pi * (k + 0.5) / 18
        t.append(stud("steel", 0.980, 1.000, 0.014, (cx + 0.350 * math.cos(a), 0, cz + 0.350 * math.sin(a)), "y"))
    for k in range(6):       # staves over the jacket's seams
        a = 2 * math.pi * k / 6 + math.radians(30)
        t.append(box("graphite", (0.050, 0.50, 0.022), (cx + 0.408 * math.sin(a), 0.63, cz + 0.408 * math.cos(a)), 0.005, turn=(0, math.degrees(a), 0)))
    # hopper: a hollow funnel full of ore
    hop = box("enamel", (0.70, 0.30, 0.70), (cx, 1.255, cz), 0.006, taper=0.52)
    cut([hop], [box("dark", (0.66, 0.31, 0.66), (cx, 1.285, cz), 0, taper=0.50)])
    t.append(hop)
    for s in (-1, 1):
        t += [box("orange", (0.76, 0.055, 0.045), (cx, 1.415, cz + s * 0.355), 0.008), box("orange", (0.045, 0.055, 0.67), (cx + s * 0.355, 1.415, cz), 0.008)]
        for q in (-1, 1):      # the corner ribs and their struts
            t.append(pipe("graphite", [(cx + s * 0.335, 1.38, cz + q * 0.335), (cx + s * 0.190, 1.11, cz + q * 0.190)], 0.018, sides=6))
    rnd = random.Random(4)
    for k in range(46):
        a, d = rnd.random() * 6.28, 0.29 * math.sqrt(rnd.random())
        t.append(lump("ore", (cx + d * math.cos(a), 1.355 + 0.10 * (1 - d / 0.29) + rnd.random() * 0.02, cz + d * math.sin(a)), 0.055 + 0.030 * rnd.random(), k))
    t.append(box("dark", (0.60, 0.02, 0.60), (cx, 1.335, cz), 0))
    # wind pipe round the belly, and its four tuyeres
    ring = [(0.265 + 0.040 * math.sin(a), 0.482 + 0.040 * math.cos(a)) for a in (2 * math.pi * k / 8 for k in range(8))]
    t.append(lathe("steel", ring, (cx, 0, cz), sides=32, closed=True))
    # the tap in front: a steel block, its mouth and runner full of metal, two moulds
    fz = cz - 0.40
    tap = box("graphite", (0.30, 0.26, 0.16), (cx, 0.47, fz - 0.010), 0.014)
    cut([tap], [box("dark", (0.15, 0.13, 0.12), (cx, 0.45, fz - 0.070), 0.01)])
    t += [tap, box("molten", (0.145, 0.125, 0.006), (cx, 0.45, fz - 0.016), 0)]
    t += bolts([(cx + s * 0.115, 0.47 + q * 0.095, fz - 0.090) for s in (-1, 1) for q in (-1, 1)], "z", -1, 0.014)
    z0, z1 = fz - 0.005, -0.500
    t.append(slab("graphite", [(z0, 0.395), (z0, 0.340), (z1, 0.265), (z1, 0.320)], 0.20, cx, 0.006))
    for s in (-1, 1):
        t.append(slab("graphite", [(z0 - 0.08, 0.425), (z0 - 0.08, 0.330), (z1, 0.265), (z1, 0.360)], 0.030, cx + s * 0.095, 0.006))
    t.append(slab("molten", [(z0, 0.404), (z0, 0.380), (z1 - 0.006, 0.310), (z1 - 0.006, 0.329)], 0.135, cx, 0.003))
    t += [box("molten", (0.110, 0.140, 0.014), (cx, 0.262, z1 - 0.006), 0.004)]
    mould = box("steel", (0.62, 0.115, 0.19), (cx, 0.172, z1 + 0.002), 0.010)
    cut([mould], [box("dark", (0.165, 0.08, 0.115), (cx + s * 0.195, 0.215, z1), 0.004, taper=0.8) for s in (-1, 0, 1)])
    t.append(mould)
    t += [box(m, (0.155, 0.02, 0.105), (cx + s * 0.195, 0.196, z1), 0) for s, m in ((-1, "ember"), (0, "molten"), (1, "ember"))]
    # a sight port over the tap, three slots of fire
    door = box("graphite", (0.24, 0.17, 0.05), (cx, 0.800, cz - 0.405), 0.012)
    cut([door], [box("dark", (0.036, 0.105, 0.10), (cx + s * 0.058, 0.800, cz - 0.43), 0.008) for s in (-1, 0, 1)])
    t += [door, box("ember", (0.170, 0.110, 0.006), (cx, 0.800, cz - 0.416), 0)]
    # blower and controls on the other side
    bx = -0.57
    t += [box("enamel", (0.52, 0.46, 0.62), (bx, 0.350, 0.10), 0.016), box("graphite", (0.545, 0.05, 0.645), (bx, 0.145, 0.10), 0.010), box("graphite", (0.545, 0.035, 0.645), (bx, 0.590, 0.10), 0.010)]
    t += louvres((bx, 0.320, -0.214), 0.38, 0.22, 6)
    t += bolts([(bx + s * 0.235, y, -0.212) for s in (-1, 1) for y in (0.20, 0.50)], "z", -1, 0.011)
    t += louvres((bx, 0.36, 0.413), 0.36, 0.24, 5, 1)
    t += end_plate("enamel", bx - 0.26, 0.365, 0.10, 0.32, 0.46, -1) + [box("graphite", (0.014, 0.022, 0.30), (bx - 0.278, y, 0.10), 0.004) for y in (0.32, 0.365, 0.41)]
    fan = (bx, 0.850, 0.14)       # a snail blower, its throat to the furnace
    t += [rod("enamel", -0.115, 0.115, 0.225, fan, "z", 0.018, 32), rod("graphite", -0.128, -0.108, 0.240, fan, "z", 0.005, 32), rod("graphite", 0.108, 0.128, 0.240, fan, "z", 0.005, 32),
          lathe("steel", [(-0.125, 0.125), (-0.150, 0.150), (-0.158, 0.150), (-0.158, 0.120), (-0.125, 0.105)], fan, "z", 24, closed=True), rod("dark", -0.126, -0.132, 0.120, fan, "z", 0.001, 24),
          rod("steel", -0.120, -0.165, 0.038, fan, "z", 0.010, 12), box("graphite", (0.36, 0.05, 0.22), (bx, 0.628, 0.14), 0.008), box("graphite", (0.24, 0.10, 0.16), (bx, 0.665, 0.14), 0.008)]
    for k in range(6):
        a = 2 * math.pi * k / 6
        t.append(box("steel", (0.020, 0.090, 0.006), (bx + 0.078 * math.sin(a), 0.850 + 0.078 * math.cos(a), 0.14 - 0.140), 0.002, turn=(0, 25, -math.degrees(a))))
    t += [pipe("steel", [(bx + 0.13, 0.99, 0.14), (bx + 0.40, 0.99, 0.14), (bx + 0.40, 0.265, 0.18), (cx - 0.44, 0.265, 0.18)], 0.062, 0.13, 14)] + flange((bx + 0.40, 0.62, 0.163), "y", 0.092)
    t += [pipe("graphite", [(cx + 0.18, 1.02, cz + 0.20), (cx + 0.18, 1.02, 0.50), (-0.02, 1.02, 0.50), (-0.02, 1.44, 0.50)], 0.055, 0.10, 12),
          lathe("graphite", [(1.43, 0.045), (1.43, 0.085), (1.47, 0.085), (1.50, 0.03), (1.50, 0)], (-0.02, 0, 0.50), sides=14)]
    # control box on a post
    t += [box("graphite", (0.05, 0.30, 0.04), (-0.20, 0.27, -0.40), 0.006)]
    t += [box("graphite", (0.20, 0.17, 0.07), (-0.20, 0.50, -0.40), 0.010, turn=(-18, 0, 0)), box("cyan", (0.13, 0.055, 0.006), (-0.20, 0.535, -0.442), 0.001, turn=(-18, 0, 0))]
    t += [rod(m, 0, -0.016, 0.013, (-0.20 + x, 0.462, -0.422), "z", 0.003, 10) for x, m in ((-0.05, "orange"), (0, "steel"), (0.05, "steel"))]
    return t, {}


def chemplant():
    """Placeable chem plant (structure.chemplant): a domed white tank, a stirred cone-bottomed reactor and a ringed column on one skid,
    joined by flanged pipes, with sight glasses, a valve row and an orange handwheel. Base at the origin, up +Y, faces -Z; 1.8 x 1.2 m, 1.5 m tall."""
    t = []
    for z in (-0.52, 0.52):
        t.append(box("graphite", (1.76, 0.10, 0.10), (0, 0.055, z), 0.010))
    for x in (-0.82, -0.28, 0.24, 0.82):
        t.append(box("graphite", (0.09, 0.08, 1.10), (x, 0.060, 0), 0.008))
    tray = box("steel", (1.66, 0.035, 1.02), (0, 0.115, 0), 0.005)
    cut([tray], [box("dark", (1.60, 0.04, 0.96), (0, 0.128, 0), 0)])
    t.append(tray)
    # 1. the storage tank, viewer's left
    ax, az, r = 0.52, 0.16, 0.335
    dome = [(1.18 + 0.20 * math.sin(a), r * math.cos(a)) for a in (math.radians(k * 15) for k in range(7))]
    t += [lathe("enamel", [(0.28, 0), (0.25, 0.16), (0.30, 0.27), (0.37, r)] + dome[:-1] + [(1.38, 0)], (ax, 0, az), sides=28)]
    for y in (0.42, 0.80, 1.17):
        t.append(lathe("graphite", [(y - 0.020, r - 0.005), (y - 0.016, r + 0.012), (y + 0.016, r + 0.012), (y + 0.020, r - 0.005)], (ax, 0, az), sides=28))
    for k in range(4):
        a = math.radians(45 + 90 * k)
        x, z = ax + 0.29 * math.sin(a), az + 0.29 * math.cos(a)
        t += [box("graphite", (0.06, 0.36, 0.06), (x, 0.28, z), 0.006), box("steel", (0.12, 0.02, 0.12), (x, 0.13, z), 0.004)]
    t += [rod("graphite", 1.35, 1.42, 0.085, (ax, 0, az), "y", 0.008, 18), rod("steel", 1.41, 1.435, 0.105, (ax, 0, az), "y", 0.005, 18)]
    # its sight glass, a lit tube between two cocks
    gx, gz = ax + 0.10, az - r - 0.040
    t += [rod("cyan", 0.52, 0.92, 0.016, (gx, 0, gz), "y", 0.002, 10), rod("dark", 0.92, 1.08, 0.016, (gx, 0, gz), "y", 0.002, 10)]
    t += [box("steel", (0.055, 0.045, 0.09), (gx, y, gz + 0.015), 0.008) for y in (0.50, 1.10)]
    t += [box("graphite", (0.012, 0.60, 0.012), (gx + s * 0.032, 0.80, gz), 0.003) for s in (-1, 1)]
    # name plate
    t += [box("graphite", (0.17, 0.17, 0.012), (ax - 0.12, 0.985, az - 0.319), 0.003, turn=(0, 20, 0)), box("orange", (0.092, 0.092, 0.010), (ax - 0.123, 0.985, az - 0.327), 0.002, turn=(0, 20, 45))]
    # 2. the column, middle, at the back
    bx, bz, r = -0.04, 0.32, 0.135
    t += [lathe("steel", [(0.12, 0), (0.12, 0.17), (0.16, 0.17), (0.17, r), (1.36, r), (1.44, 0.07), (1.45, 0)], (bx, 0, bz), sides=18)]
    for y in (0.36, 0.60, 0.84, 1.08, 1.32):
        t += [lathe("graphite", [(y - 0.022, r - 0.005), (y - 0.022, r + 0.035), (y + 0.022, r + 0.035), (y + 0.022, r - 0.005)], (bx, 0, bz), sides=18)]
        t += [stud("steel", y + 0.020, y + 0.036, 0.012, (bx + (r + 0.020) * math.cos(a), 0, bz + (r + 0.020) * math.sin(a)), "y") for a in (k * math.pi / 2.5 + 0.3 for k in range(5))]
    # 3. the reactor, viewer's right: cone bottom, copper belly, stirring motor
    cx, cz, r = -0.56, 0.10, 0.275
    t += [lathe("copper", [(0.40, 0), (0.40, 0.06), (0.62, r), (0.66, r), (0.66, 0)], (cx, 0, cz), sides=26),
          lathe("enamel", [(0.67, r + 0.012), (0.98, r + 0.012), (0.98, 0)], (cx, 0, cz), sides=26),
          lathe("graphite", [(0.645, r), (0.650, r + 0.035), (0.690, r + 0.035), (0.695, r)], (cx, 0, cz), sides=26),
          lathe("graphite", [(0.955, r), (0.955, r + 0.040), (1.005, r + 0.040), (1.005, r), (1.06, 0.20), (1.085, 0.10), (1.085, 0)], (cx, 0, cz), sides=26)]
    t += [stud("steel", 1.000, 1.020, 0.014, (cx + (r + 0.020) * math.cos(a), 0, cz + (r + 0.020) * math.sin(a)), "y") for a in (k * math.pi / 5 for k in range(10))]
    t += [rod("steel", 1.08, 1.13, 0.095, (cx, 0, cz), "y", 0.006, 18), rod("graphite", 1.12, 1.20, 0.060, (cx, 0, cz), "y", 0.006, 16), rod("enamel", 1.19, 1.42, 0.092, (cx, 0, cz), "y", 0.014, 20), rod("graphite", 1.415, 1.45, 0.080, (cx, 0, cz), "y", 0.012, 20),
          box("graphite", (0.075, 0.10, 0.06), (cx, 1.30, cz - 0.10), 0.010)]
    t += [box("graphite", (0.014, 0.16, 0.022), (cx + 0.092 * math.cos(a), 1.30, cz + 0.092 * math.sin(a)), 0.003, turn=(0, 90 - math.degrees(a), 0)) for a in (k * math.pi / 4 + 0.26 for k in range(8))]
    for k in range(3):
        a = math.radians(90 + 120 * k)
        x, z = cx + (r + 0.01) * math.cos(a), cz + (r + 0.01) * math.sin(a)
        t += [box("graphite", (0.055, 0.62, 0.055), (x, 0.42, z), 0.006), box("steel", (0.11, 0.02, 0.11), (x, 0.13, z), 0.004)]
    port = (cx, 0.825, cz - r - 0.012)      # a round window on what boils
    t += [rod("graphite", 0.02, -0.028, 0.080, port, "z", 0.006, 20), rod("cyan", -0.020, -0.031, 0.052, port, "z", 0.001, 18)]
    t += [bolt((port[0] + 0.066 * math.cos(a), port[1] + 0.066 * math.sin(a), port[2] - 0.028), "z", -1, 0.009) for a in (k * math.pi / 3 for k in range(6))]
    # pipes: tank top -> column top -> reactor lid; reactor foot and tank foot -> valve row
    t += [pipe("steel", [(ax, 1.42, az), (ax, 1.46, az), (ax - 0.25, 1.46, az + 0.08), (bx + 0.03, 1.46, bz), (bx + 0.01, 1.40, bz)], 0.030, 0.05, 10, 3)]
    t += [pipe("copper", [(bx - 0.10, 1.20, bz), (bx - 0.27, 1.20, bz), (cx + 0.16, 1.20, cz + 0.12), (cx + 0.15, 1.02, cz + 0.10)], 0.030, 0.07, 12)] + flange((bx - 0.165, 1.20, bz), "x", 0.055)
    row = -0.44
    t += [pipe("steel", [(cx, 0.42, cz), (cx, 0.30, cz), (cx, 0.30, row), (ax, 0.30, row), (ax, 0.30, az - 0.15), (ax, 0.33, az - 0.06)], 0.038, 0.09, 12, 3)]
    t += flange((cx, 0.30, -0.20), "z", 0.068) + flange((ax, 0.30, -0.16), "z", 0.068)
    for x in (-0.30, 0.28):
        t += [rod("graphite", -0.055, 0.055, 0.062, (x, 0.30, row), "x", 0.014, 14), rod("graphite", 0.30, 0.40, 0.032, (x, 0, row), "y", 0.005, 12)]
    t += flange((-0.215, 0.30, row), "x", 0.066) + flange((0.195, 0.30, row), "x", 0.066)
    t += [rod("steel", 0.39, 0.46, 0.012, (0.28, 0, row), "y", 0.002, 8)] + wheel((0.28, 0.455, row), "y", 0.095)
    t += [rod("steel", 0.39, 0.42, 0.018, (-0.30, 0, row), "y", 0.002, 8), box("steel", (0.17, 0.018, 0.034), (-0.36, 0.425, row), 0.005)]
    t += [box("graphite", (0.05, 0.20, 0.05), (x, 0.20, row), 0.006) for x in (-0.13, 0.12)]
    # the control board between the tanks
    t += [box("graphite", (0.05, 0.62, 0.05), (-0.02, 0.42, -0.16), 0.006), box("enamel", (0.30, 0.34, 0.10), (-0.02, 0.80, -0.19), 0.014), box("graphite", (0.24, 0.13, 0.02), (-0.02, 0.865, -0.236), 0.006),
          box("cyan", (0.20, 0.09, 0.006), (-0.02, 0.865, -0.2475), 0.001)]
    for x in (-0.09, -0.02, 0.05):
        t += [rod("steel", 0, -0.020, 0.028, (x, 0.715, -0.237), "z", 0.004, 10), rod("dark", -0.018, -0.0215, 0.020, (x, 0.715, -0.237), "z", 0, 10), box("orange", (0.004, 0.016, 0.002), (x + 0.004, 0.721, -0.2595), 0, turn=(0, 0, -30))]
    return t, {}


def assembler():
    """Placeable assembler (structure.assembler): two jointed arms hang from a gantry over a roller bed with a part-built unit on it;
    part bins, a cable chain, a pendant with a screen. Base at the origin, up +Y, faces -Z; 2 x 1 m, 0.95 m tall."""
    t = [box("graphite", (1.92, 0.07, 0.92), (0, 0.045, 0), 0.012), box("graphite", (1.84, 0.20, 0.84), (0, 0.17, 0), 0.012)]
    top = 0.40
    t += [box("graphite", (1.92, 0.030, 0.94), (0, 0.270, 0), 0.008)]
    # the bed: two rails and the rollers between
    for z in (-0.36, 0.16):
        t += [box("enamel", (1.90, 0.115, 0.055), (0, 0.345, z), 0.010), box("steel", (1.88, 0.012, 0.030), (0, 0.406, z), 0.003)]
        t += bolts([(-0.84 + 0.24 * k, 0.345, z - 0.028) for k in range(8)], "z", -1, 0.011)
    t += [lathe("steel", [(-0.34, 0.034), (0.14, 0.034)], (-0.90 + 0.09 * k, 0.360, 0), "z", 12) for k in range(21)]
    for s in (-1, 1):
        t += end_plate("enamel", s * 0.920, 0.170, -0.06, 0.150, 0.56, s) + [box("graphite", (0.014, 0.018, 0.34), (s * 0.937, y, -0.06), 0.004) for y in (0.140, 0.170, 0.200)]
        t += [box("enamel", (0.80, 0.150, 0.022), (s * 0.44, 0.170, 0.424), 0.008)]
    # front: bins of parts between two service panels
    for x in (-0.66, 0.66):
        t += [box("enamel", (0.50, 0.155, 0.022), (x, 0.170, -0.428), 0.008), box("graphite", (0.18, 0.030, 0.014), (x, 0.195, -0.442), 0.004)]
        t += bolts([(x + s * 0.22, 0.170 + q * 0.05, -0.439) for s in (-1, 1) for q in (-1, 1)], "z", -1, 0.009)
    for k, m in enumerate(("steel", "copper", "steel")):
        x = -0.25 + 0.25 * k
        t += [slab("graphite", [(-0.425, 0.090), (-0.425, 0.250), (-0.450, 0.250), (-0.495, 0.200), (-0.495, 0.090)], 0.225, x, 0.006), slab("dark", [(-0.430, 0.2515), (-0.449, 0.2515), (-0.490, 0.206), (-0.430, 0.206)], 0.190, x, 0.001)]
        t += [rod(m, -0.030, 0.030, 0.017, (x - 0.065 + 0.044 * i, 0.226 + 0.007 * (i % 2), -0.460), "xzx"[k], 0.004, 8) for i in range(4)]
    # gantry: two end frames and a beam at the back, a cable chain on it
    bz, by = 0.33, 0.845
    for s in (-1, 1):
        t += [slab("enamel", [(0.16, 0.28), (0.24, 0.80), (0.27, 0.92), (0.43, 0.92), (0.45, 0.80), (0.45, 0.28)], 0.085, s * 0.905, 0.012)]
        t += [slab("graphite", [(0.235, 0.36), (0.280, 0.74), (0.400, 0.74), (0.400, 0.36)], 0.100, s * 0.905, 0.006)]
        t += bolts([(s * 0.955, y, z) for y, z in ((0.40, 0.26), (0.40, 0.375), (0.70, 0.30), (0.70, 0.375))], "x", s, 0.012)
        t += [box("steel", (0.12, 0.022, 0.34), (s * 0.905, 0.295, 0.31), 0.005)]
    t += [box("graphite", (1.74, 0.125, 0.105), (0, by, bz), 0.010), box("steel", (1.72, 0.020, 0.016), (0, by + 0.036, bz - 0.058), 0.004), box("steel", (1.72, 0.020, 0.016), (0, by - 0.036, bz - 0.058), 0.004),
          box("enamel", (1.60, 0.060, 0.010), (0, by, bz + 0.056), 0.004)]
    t += [box("rubber", (0.066, 0.034, 0.075), (-0.80 + 0.074 * k, 0.925, bz + 0.01), 0.006) for k in range(13)]
    # two arms: shoulder, upper arm, elbow, forearm, wrist, tool
    def arm(x, elbow, wrist, tool):
        sz, sy = 0.200, 0.835
        (ey, ez), (wy, wz) = elbow, wrist
        r = [box("orange" if tool == "grip" else "enamel", (0.200, 0.150, 0.050), (x, by, bz - 0.082), 0.012), box("graphite", (0.130, 0.110, 0.070), (x, sy, 0.225), 0.010)]
        r += bolts([(x + s * 0.080, by + q * 0.052, bz - 0.107) for s in (-1, 1) for q in (-1, 1)], "z", -1, 0.010)

        def limb(p, q, w, mat, x):      # a link between two joints, waisted
            (y0, z0), (y1, z1) = p, q
            n = math.hypot(y1 - y0, z1 - z0)
            uy, uz = (y1 - y0) / n, (z1 - z0) / n
            out = [(0, w), (0.25 * n, w * 0.72), (n * 0.8, w * 0.62), (n, w * 0.70), (n, -w * 0.70), (n * 0.8, -w * 0.62), (0.25 * n, -w * 0.72), (0, -w)]
            return slab(mat, [(z0 + uz * u - uy * v, y0 + uy * u + uz * v) for u, v in out], 0.062, x, 0.010)
        r += [limb((sy, sz), (ey, ez), 0.062, "enamel", x), limb((ey, ez), (wy, wz), 0.048, "enamel", x + 0.066)]
        for (y, z), rad, x0, x1 in (((sy, sz), 0.066, -0.050, 0.050), ((ey, ez), 0.056, -0.046, 0.112), ((wy, wz), 0.040, 0.020, 0.112)):
            r += [rod("graphite", x + x0, x + x1, rad, (0, y, z), "x", 0.008, 20), rod("steel", x + x0 - 0.007, x + x1 + 0.007, rad * 0.48, (0, y, z), "x", 0.004, 12)]
        tx = x + 0.066
        r += [rod("graphite", wy - 0.010, wy - 0.075, 0.034, (tx, 0, wz), "y", 0.005, 14), rod("steel", wy - 0.070, wy - 0.088, 0.042, (tx, 0, wz), "y", 0.004, 14)]
        if tool == "grip":
            r += [box("graphite", (0.120, 0.022, 0.045), (tx, wy - 0.096, wz), 0.005)] + [box("steel", (0.016, 0.075, 0.036), (tx + s * 0.047, wy - 0.140, wz), 0.004) for s in (-1, 1)]
        else:
            r += [rod("steel", wy - 0.085, wy - 0.125, 0.020, (tx, 0, wz), "y", 0.006, 12), rod("copper", wy - 0.120, wy - 0.150, 0.009, (tx, 0, wz), "y", 0.004, 8), rod("cyan", wy - 0.149, wy - 0.156, 0.007, (tx, 0, wz), "y", 0.001, 8)]
        r.append(pipe("rubber", [(x - 0.055, sy + 0.05, 0.22), (x - 0.060, ey + 0.09, ez + 0.02), (x - 0.02, ey + 0.055, ez - 0.03), (x + 0.066, wy + 0.055, wz + 0.05)], 0.010, 0.05, 6, 3))
        return r
    t += arm(0.30, (0.800, -0.055), (0.670, -0.165), "grip") + arm(-0.36, (0.720, -0.030), (0.690, -0.200), "weld")
    # what they build: a pallet, a housing open at the top, its core lit
    t += [box("graphite", (0.62, 0.022, 0.36), (0.02, 0.408, -0.12), 0.005)]
    shell = box("enamel", (0.44, 0.095, 0.24), (0.0, 0.466, -0.13), 0.016)
    cut([shell], [box("dark", (0.34, 0.08, 0.16), (0.0, 0.500, -0.13), 0.010)])
    t += [shell, rod("copper", -0.120, 0.060, 0.036, (0, 0.488, -0.13), "x", 0.006, 14), rod("cyan", 0.062, 0.120, 0.026, (0, 0.488, -0.13), "x", 0.004, 12)]
    t += bolts([(s * 0.195, 0.513, -0.13 + q * 0.10) for s in (-1, 1) for q in (-1, 1)], "y", 1, 0.010)
    # the next one waits, bare, by the end of the bed; a pendant with a screen by the other
    t += [box("steel", (0.24, 0.060, 0.22), (0.70, 0.430, -0.13), 0.012), box("graphite", (0.16, 0.030, 0.14), (0.70, 0.470, -0.13), 0.008), rod("copper", 0.480, 0.510, 0.040, (0.70, 0, -0.13), "y", 0.006, 14)]
    t += [pipe("graphite", [(-0.905, 0.30, -0.30), (-0.905, 0.62, -0.30), (-0.86, 0.66, -0.32)], 0.018, 0.05, 8), box("graphite", (0.20, 0.145, 0.035), (-0.82, 0.710, -0.33), 0.010, turn=(-20, 0, 0)), box("cyan", (0.155, 0.085, 0.004), (-0.82, 0.724, -0.3525), 0.001, turn=(-20, 0, 0)),
          box("orange", (0.030, 0.018, 0.008), (-0.875, 0.660, -0.329), 0.003, turn=(-20, 0, 0))]
    return t, {}


def fabricator():
    """Placeable fabricator (structure.fabricator): a closed cutting cell. A white cabinet with a sloped front whose wide opening shows the lit
    chamber, a cutting head on its rail and a part on the bed; bar stock feeds in at one end, a chute drops parts at the other.
    Base at the origin, up +Y, faces -Z; 2 x 1 m, 0.95 m tall."""
    side = [(-0.44, 0.10), (-0.44, 0.44), (-0.22, 0.90), (-0.18, 0.925), (0.40, 0.925), (0.44, 0.89), (0.44, 0.10)]
    body = slab("enamel", side, 1.36, 0.10, 0.014)
    hole = slab("steel", [(-0.60, 0.40), (-0.60, 0.99), (-0.30, 0.86), (-0.235, 0.82), (0.26, 0.82), (0.26, 0.40)], 0.98, 0.17, 0.010)
    cut([body], [hole])
    t = [box("graphite", (1.88, 0.09, 0.86), (0, 0.055, 0), 0.012), body]
    # the opening's frame, along the slope
    dz, dy = 0.22, 0.46
    n = math.hypot(dz, dy)

    def on(u, v):      # a point u up the slope and v out of it, as (z, y)
        return (-0.44 + dz / n * u - dy / n * v, 0.44 + dy / n * u + dz / n * v)
    for x in (-0.335, 0.675):
        t.append(slab("graphite", [on(-0.045, -0.02), on(-0.045, 0.022), on(n - 0.06, 0.022), on(n - 0.06, -0.02)], 0.040, x, 0.006))
    t += [slab("graphite", [on(-0.050, -0.02), on(-0.050, 0.024), on(-0.008, 0.024), on(-0.008, -0.02)], 1.05, 0.17, 0.006),
          slab("graphite", [on(n - 0.085, -0.02), on(n - 0.085, 0.026), on(n - 0.045, 0.026), on(n - 0.045, -0.02)], 1.05, 0.17, 0.006)]
    a, h = on(n - 0.065, 0.060), on(n - 0.065, 0.020)      # an orange bar to pull the hood
    t += [rod("orange", -0.13, 0.47, 0.014, (0, a[1], a[0]), "x", 0.004, 10)] + [pipe("steel", [(x, a[1], a[0]), (x, h[1], h[0])], 0.010, sides=8) for x in (-0.10, 0.44)]
    t += [box("lit", (0.95, 0.36, 0.006), (0.17, 0.630, 0.256), 0), box("lit", (0.95, 0.006, 0.40), (0.17, 0.817, 0.04), 0)] + [box("graphite", (0.020, 0.36, 0.012), (0.17 + 0.235 * k, 0.630, 0.250), 0.003) for k in (-1, 0, 1)]
    # the chamber: slotted bed, a rail, the head and its beam, the part it cuts
    t += [box("steel", (0.96, 0.035, 0.62), (0.17, 0.425, -0.05), 0.004)] + [box("dark", (0.94, 0.004, 0.014), (0.17, 0.4435, -0.28 + 0.075 * k), 0) for k in range(7)]
    t += [box("graphite", (0.97, 0.070, 0.060), (0.17, 0.725, 0.03), 0.006), box("steel", (0.97, 0.016, 0.012), (0.17, 0.745, -0.005), 0.003), box("steel", (0.97, 0.016, 0.012), (0.17, 0.705, -0.005), 0.003),
          box("cyan", (0.90, 0.016, 0.016), (0.17, 0.806, -0.10), 0.002), box("cyan", (0.90, 0.016, 0.012), (0.17, 0.780, 0.252), 0.002)]
    hx = 0.27
    t += [box("graphite", (0.17, 0.150, 0.090), (hx, 0.725, -0.045), 0.012), box("enamel", (0.13, 0.110, 0.020), (hx, 0.735, -0.096), 0.006), rod("steel", 0.655, 0.600, 0.038, (hx, 0, -0.05), "y", 0.006, 16), rod("copper", 0.605, 0.560, 0.022, (hx, 0, -0.05), "y", 0.010, 14),
          rod("cyan", 0.562, 0.470, 0.0045, (hx, 0, -0.05), "y", 0.001, 6)]
    gear = lathe("steel", [(0.445, 0), (0.445, 0.125), (0.470, 0.125), (0.470, 0)], (0.17, 0, -0.10), sides=24)
    cut([gear], [box("dark", (0.034, 0.06, 0.05), (0.17 + 0.128 * math.sin(q), 0.458, -0.10 + 0.128 * math.cos(q)), 0.002, turn=(0, math.degrees(q), 0)) for q in (2 * math.pi * k / 10 for k in range(10))]
        + [rod("dark", 0.40, 0.50, 0.034, (0.17, 0, -0.10), "y", 0.001, 12)])
    t += [gear, rod("graphite", 0.468, 0.484, 0.060, (0.17, 0, -0.10), "y", 0.004, 16), rod("dark", 0.483, 0.4855, 0.034, (0.17, 0, -0.10), "y", 0.0005, 12)]
    t += [box("steel", (0.13, 0.026, 0.10), (0.53, 0.456, -0.20), 0.004, turn=(0, 12, 0)), box("steel", (0.13, 0.026, 0.10), (0.525, 0.482, -0.195), 0.004, turn=(0, 5, 0))]
    # front: two drawers and a grille
    for x in (0.57, 0.17):
        t += [box("enamel", (0.375, 0.215, 0.024), (x, 0.255, -0.448), 0.010), box("dark", (0.20, 0.036, 0.004), (x, 0.312, -0.461), 0.001), box("graphite", (0.20, 0.014, 0.026), (x, 0.333, -0.470), 0.004)]
        t += bolts([(x + s * 0.165, 0.255 + q * 0.085, -0.460) for s in (-1, 1) for q in (-1, 1)], "z", -1, 0.009)
    t += louvres((-0.275, 0.255, -0.447), 0.32, 0.17, 5)
    t += louvres((0.17, 0.45, 0.447), 1.00, 0.36, 7, 1)
    # roof: a cooling fan and a ribbed cover
    t += [box("graphite", (0.38, 0.018, 0.40), (0.48, 0.930, 0.14), 0.006), lathe("steel", [(0.932, 0.150), (0.946, 0.150), (0.946, 0.128), (0.932, 0.128)], (0.48, 0, 0.14), sides=24, closed=True), rod("dark", 0.930, 0.9405, 0.128, (0.48, 0, 0.14), "y", 0.0005, 24), rod("steel", 0.935, 0.948, 0.034, (0.48, 0, 0.14), "y", 0.004, 12)]
    t += [box("steel", (0.018, 0.006, 0.250), (0.48, 0.9445, 0.14), 0.001, turn=(0, 60 * k, 0)) for k in range(3)]
    t += [box("graphite", (0.50, 0.014, 0.030), (-0.10, 0.930, -0.02 + 0.062 * k), 0.004) for k in range(7)]
    # viewer's left: bar stock on a cradle, pushed into the cell
    t += [box("graphite", (0.040, 0.46, 0.62), (0.795, 0.325, 0.0), 0.008), box("graphite", (0.17, 0.040, 0.62), (0.880, 0.440, 0.0), 0.008), box("graphite", (0.030, 0.150, 0.62), (0.955, 0.50, 0.0), 0.008)]
    t += [box("graphite", (0.035, 0.34, 0.050), (0.930, 0.26, z), 0.006) for z in (-0.26, 0.26)]
    for i, (z, y, m) in enumerate(((-0.22, 0.485, "steel"), (-0.13, 0.485, "copper"), (-0.04, 0.485, "steel"), (0.05, 0.485, "steel"), (-0.175, 0.558, "steel"), (-0.085, 0.558, "copper"))):
        t.append(rod(m, 0.74, 0.985 - 0.02 * (i % 3), 0.040, (0, y, z), "x", 0.005, 14))
    t += [box("graphite", (0.055, 0.24, 0.58), (0.765, 0.56, -0.04), 0.010)]
    # viewer's right: the control pillar and, under it, the chute with a finished part
    t += [slab("graphite", [(-0.40, 0.10), (-0.40, 0.60), (-0.30, 0.90), (0.40, 0.90), (0.40, 0.10)], 0.36, -0.755, 0.014)]
    p = lambda u, v: (-0.40 + 0.316 * u - 0.949 * v, 0.60 + 0.949 * u + 0.316 * v)
    t += [slab("enamel", [p(0.02, -0.005), p(0.02, 0.012), p(0.295, 0.012), p(0.295, -0.005)], 0.31, -0.755, 0.006), slab("dark", [p(0.105, 0), p(0.105, 0.016), p(0.275, 0.016), p(0.275, 0)], 0.265, -0.755, 0.003),
          slab("cyan", [p(0.225, 0), p(0.225, 0.0185), p(0.255, 0.0185), p(0.255, 0)], 0.225, -0.755, 0.001), slab("cyan", [p(0.125, 0), p(0.125, 0.0185), p(0.205, 0.0185), p(0.205, 0)], 0.10, -0.6925, 0.001)]
    t += [slab("cyan", [p(0.130 + 0.03 * k, 0), p(0.130 + 0.03 * k, 0.0185), p(0.142 + 0.03 * k, 0.0185), p(0.142 + 0.03 * k, 0)], 0.10, -0.8175, 0.001) for k in range(3)]
    for k, m in enumerate(("steel", "steel", "orange")):
        z, y = p(0.060, 0.010)
        t.append(rod(m, 0.006, -0.014, 0.021, (-0.670 - 0.085 * k, y, z), "z", 0.005, 14))
    t += end_plate("enamel", -0.935, 0.42, 0.06, 0.52, 0.56, -1) + [box("graphite", (0.016, 0.024, 0.36), (-0.953, 0.30 + 0.055 * k, 0.06), 0.004) for k in range(5)]
    t += [box("enamel", (0.27, 0.014, 0.50), (-0.755, 0.901, 0.06), 0.006)] + bolts([(-0.755 + s * 0.105, 0.908, 0.06 + q * 0.22) for s in (-1, 1) for q in (-1, 1)], "y", 1, 0.011)
    bay = box("graphite", (0.31, 0.30, 0.07), (-0.755, 0.355, -0.415), 0.010)
    cut([bay], [box("dark", (0.245, 0.225, 0.10), (-0.755, 0.365, -0.425), 0.008)])
    t += [bay, slab("steel", [(-0.375, 0.440), (-0.375, 0.420), (-0.490, 0.250), (-0.490, 0.270)], 0.240, -0.755, 0.003), box("steel", (0.245, 0.055, 0.014), (-0.755, 0.272, -0.488), 0.004)]
    t += [rod("copper", -0.055, 0.055, 0.030, (-0.755, 0.318, -0.452), "x", 0.006, 14)]
    return t, {}


def bench():
    """The workbench (structure.bench, npc.workbench): a thick plank top at 0.9 m on a steel frame, drawers, a shelf with a tool box and
    stock, an orange vise at the front and a rack of hand tools along the back. The client sets the working head and its screen on the top
    (BasicBench.cs), so that stays clear. Base at the origin, up +Y, faces -Z; 2 x 1 m, the rack 1.5 m tall."""
    t = []
    widths = (0.20, 0.185, 0.205, 0.19, 0.18)
    z = -0.480
    for k, w in enumerate(widths):
        t.append(box(("wood", "wood2", "wood", "wood2", "wood")[k], (1.93, 0.072, w - 0.006), (0, 0.862 + 0.001 * (k % 2), z + w / 2), 0.007))
        z += w
    t += [box("steel", (1.95, 0.060, 0.012), (0, 0.858, -0.485), 0.004)] + [box("steel", (0.012, 0.078, 0.97), (s * 0.972, 0.858, 0), 0.004) for s in (-1, 1)]
    t += bolts([(x, 0.858, -0.491) for x in (-0.9, -0.45, 0, 0.3, 0.9)], "z", -1, 0.011)
    for sx in (-1, 1):
        for sz in (-1, 1):
            t += [box("graphite", (0.085, 0.80, 0.085), (sx * 0.895, 0.425, sz * 0.405), 0.010), box("rubber", (0.115, 0.030, 0.115), (sx * 0.895, 0.016, sz * 0.405), 0.006)]
        t += [box("graphite", (0.050, 0.060, 0.74), (sx * 0.895, 0.785, 0), 0.006), box("graphite", (0.050, 0.060, 0.74), (sx * 0.895, 0.200, 0), 0.006)]
    for sz in (-1, 1):
        t += [box("graphite", (1.72, 0.065, 0.045), (0, 0.785, sz * 0.415), 0.006), box("graphite", (1.72, 0.050, 0.045), (0, 0.200, sz * 0.415), 0.006)]
    # drawers, viewer's left
    t += [box("graphite", (0.68, 0.54, 0.80), (0.515, 0.485, 0.010), 0.008)]
    y = 0.735
    for h in (0.105, 0.105, 0.135, 0.165):
        y -= h / 2
        t += [box("enamel", (0.615, h - 0.012, 0.030), (0.515, y, -0.394), 0.008), box("dark", (0.26, 0.030, 0.004), (0.515, y + 0.004, -0.410), 0.001), box("steel", (0.27, 0.012, 0.028), (0.515, y + 0.022, -0.418), 0.004)]
        y -= h / 2
    # shelf, viewer's right: tool box, bar stock, a coil of wire, two canisters
    t += [box("steel", (1.06, 0.022, 0.80), (-0.33, 0.232, 0), 0.005)]
    t += [box("graphite", (0.40, 0.190, 0.22), (-0.62, 0.340, -0.22), 0.012), box("enamel", (0.41, 0.050, 0.23), (-0.62, 0.455, -0.22), 0.014), pipe("steel", [(-0.74, 0.475, -0.22), (-0.74, 0.535, -0.22), (-0.50, 0.535, -0.22), (-0.50, 0.475, -0.22)], 0.011, 0.03, 8)]
    t += [box("steel", (0.045, 0.060, 0.012), (-0.62 + s * 0.12, 0.430, -0.338), 0.004) for s in (-1, 1)]
    coil = [(0.052 * math.sin(a), 0.105 + 0.045 * math.cos(a)) for a in (2 * math.pi * k / 8 for k in range(8))]
    t += [lathe("copper", coil, (-0.24, 0.300, -0.21), "y", 22, closed=True), rod("graphite", 0.243, 0.252, 0.165, (-0.24, 0, -0.21), "y", 0.003, 22), rod("graphite", 0.348, 0.357, 0.165, (-0.24, 0, -0.21), "y", 0.003, 22), rod("graphite", 0.25, 0.35, 0.050, (-0.24, 0, -0.21), "y", 0.002, 14)]
    t += [rod("steel", -0.80, 0.12, 0.022, (0, 0.268 + 0.040 * (k == 1), 0.14 + 0.024 * k), "x", 0.004, 8) for k in range(3)]
    for x in (-0.72, -0.56):
        t += [rod("enamel", 0.243, 0.500, 0.070, (x, 0, 0.27), "y", 0.018, 18), rod("graphite", 0.498, 0.530, 0.030, (x, 0, 0.27), "y", 0.005, 12)]
    # the vise at the front edge
    vx = 0.56
    t += [lathe("graphite", [(0.897, 0), (0.897, 0.078), (0.915, 0.078), (0.922, 0.060), (0.922, 0)], (vx, 0, -0.350), sides=20), box("orange", (0.105, 0.075, 0.150), (vx, 0.955, -0.335), 0.012), box("orange", (0.155, 0.050, 0.040), (vx, 1.000, -0.375), 0.008),
          box("orange", (0.155, 0.095, 0.040), (vx, 0.978, -0.468), 0.010), box("steel", (0.150, 0.036, 0.010), (vx, 1.010, -0.398), 0.002), box("steel", (0.150, 0.036, 0.010), (vx, 1.010, -0.444), 0.002),
          rod("steel", -0.330, -0.520, 0.018, (vx, 0.957, 0), "z", 0.003, 12), rod("graphite", -0.498, -0.526, 0.026, (vx, 0.957, 0), "z", 0.004, 12), rod("steel", -0.095, 0.095, 0.008, (vx, 0.957, -0.513), "x", 0.002, 8)]
    t += [rod("steel", s * 0.092, s * 0.104, 0.014, (vx, 0.957, -0.513), "x", 0.004, 8) for s in (-1, 1)]
    # the rack: a slotted white board between two posts, tools on hooks
    rz = 0.462
    board = box("enamel", (1.84, 0.46, 0.016), (0, 1.235, rz), 0.004)
    cut([board], [box("dark", (0.060, 0.014, 0.05), (-0.80 + 0.16 * i, 1.065 + 0.17 * j, rz), 0) for i in range(11) for j in range(3)])
    t += [board, box("graphite", (1.90, 0.038, 0.040), (0, 1.480, rz), 0.006), box("graphite", (1.90, 0.030, 0.034), (0, 1.000, rz), 0.006)] + [box("graphite", (0.050, 0.60, 0.044), (s * 0.935, 1.195, rz), 0.006) for s in (-1, 1)]
    f = rz - 0.028
    hook = lambda x, y: rod("steel", rz - 0.005, f - 0.022, 0.008, (x, y, 0), "z", 0.002, 6)

    def shape(mat, outline, x, y, thick, tip=0):      # a flat tool cut to its front view, hung at (x, y)
        c, s = math.cos(math.radians(tip)), math.sin(math.radians(tip))
        bm = bmesh.new()
        front, back = [[bm.verts.new(b(P((x + u * c - v * s, y + u * s + v * c, f + d * thick / 2)))) for u, v in outline] for d in (-1, 1)]
        for ring in (front, back):
            bm.faces.new(ring)
        for i in range(len(outline)):
            j = (i + 1) % len(outline)
            bm.faces.new((front[i], front[j], back[j], back[i]))
        return mesh(bm, mat)
    # hammer
    t += [hook(0.80, 1.385), rod("wood", 1.090, 1.385, 0.017, (0.80, 0, f), "y", 0.005, 8), box("steel", (0.150, 0.050, 0.045), (0.80, 1.395, f), 0.010), box("steel", (0.030, 0.062, 0.057), (0.737, 1.395, f), 0.008)]
    # two spanners
    jaw = [(-0.020, 0.0), (-0.020, 0.24), (-0.044, 0.265), (-0.044, 0.315), (-0.018, 0.330), (-0.018, 0.285), (0.018, 0.285), (0.018, 0.330), (0.044, 0.315), (0.044, 0.265), (0.020, 0.24), (0.020, 0.0), (0.012, -0.022), (-0.012, -0.022)]
    t += [shape("steel", [(u * k, v * k) for u, v in jaw], x, y, 0.018) for x, y, k in ((0.62, 1.090, 1.0), (0.52, 1.150, 0.80))] + [hook(0.62, 1.365), hook(0.52, 1.375)]
    # screwdrivers
    for x, m in ((0.40, "rubber"), (0.33, "graphite"), (0.26, "rubber")):
        t += [rod(m, 1.290, 1.395, 0.020, (x, 0, f), "y", 0.007, 8), rod("steel", 1.130, 1.292, 0.007, (x, 0, f), "y", 0.002, 6)]
    t += [box("graphite", (0.24, 0.018, 0.050), (0.33, 1.282, f), 0.004)]
    # hand saw
    t += [shape("steel", [(-0.25, 0.020), (-0.25, 0.060), (0.10, 0.120), (0.10, 0.0)], -0.08, 1.225, 0.006), shape("wood", [(0.085, -0.015), (0.085, 0.130), (0.130, 0.145), (0.195, 0.120), (0.175, 0.060), (0.200, -0.005), (0.150, -0.030)], -0.08, 1.225, 0.028), hook(-0.18, 1.300)]
    # pliers, a square, a second hammer
    t += [shape("steel", [(-0.012, 0), (-0.024, 0.055), (-0.010, 0.120), (0.010, 0.120), (0.024, 0.055), (0.012, 0)], -0.46, 1.265, 0.022), pipe("rubber", [(-0.466, 1.275, f), (-0.505, 1.210, f), (-0.495, 1.120, f)], 0.012, 0.05, 6), pipe("rubber", [(-0.454, 1.275, f), (-0.415, 1.210, f), (-0.425, 1.120, f)], 0.012, 0.05, 6), hook(-0.46, 1.395)]
    t += [shape("steel", [(0, 0), (0, 0.29), (0.036, 0.29), (0.036, 0.036), (0.19, 0.036), (0.19, 0)], -0.80, 1.100, 0.010), hook(-0.782, 1.400)]
    return t, {}


def forge():
    """The forge (structure.forge, npc.forge): a brick hearth full of embers under a steel work top at 0.9 m, an anvil on its stump and
    tongs at the front, a blower and a flue. The client sets the press and its screen on the top (BasicBench.cs), so that stays clear.
    Base at the origin, up +Y, faces -Z; 1.8 x 1.2 m, 1.5 m to the cap of the flue."""
    hx = 0.36
    t = [box("graphite", (1.76, 0.08, 0.98), (0, 0.045, 0.09), 0.012)]
    # the hearth block: brick courses round an arched mouth, a steel frame over the corners
    core = box("soot", (0.94, 0.72, 0.84), (hx, 0.44, 0.12), 0.006)
    hole = slab("dark", [(-0.40, 0.250), (0.30, 0.250), (0.30, 0.640), (-0.40, 0.640)], 0.60, hx, 0.02)
    cut([core], [hole])
    t.append(core)
    rnd = random.Random(2)
    y = 0.090
    for row in range(8):       # front face, half-bond, left open where the mouth is
        h = 0.086
        off = 0.0 if row % 2 else 0.095
        x = hx - 0.47 - off
        while x < hx + 0.47:
            x0, x1 = max(x, hx - 0.47), min(x + 0.186, hx + 0.47)
            x += 0.192
            if y + h > 0.255 and y < 0.60:
                if x0 < hx + 0.29 and x1 > hx - 0.29:
                    if x0 < hx - 0.29 - 0.02:
                        x1 = hx - 0.29
                    elif x1 > hx + 0.29 + 0.02:
                        x0 = hx + 0.29
                    else:
                        continue
            if x1 - x0 > 0.02:
                t.append(box("brick", (x1 - x0 - 0.008, h - 0.008, 0.070), ((x0 + x1) / 2, y + h / 2, -0.318 - rnd.random() * 0.008), 0.006))
        y += h + 0.002
    for k in range(7):         # the arch
        a = math.radians(-66 + 22 * k)
        t.append(box("brick", (0.108, 0.120, 0.090), (hx + 0.300 * math.sin(a), 0.405 + 0.225 * math.cos(a), -0.330), 0.008, turn=(0, 0, -math.degrees(a) * 0.92)))
    for row in range(8):       # the end wall, in the same courses
        z = -0.300 - (0.0 if row % 2 else 0.100)
        while z < 0.54:
            z0, z1 = max(z, -0.300), min(z + 0.200, 0.545)
            z += 0.206
            if z1 - z0 > 0.02:
                t.append(box("brick", (0.030, 0.078, z1 - z0 - 0.006), (hx + 0.478 + rnd.random() * 0.005, 0.133 + 0.088 * row, (z0 + z1) / 2), 0.006))
    t += [box("enamel", (0.80, 0.58, 0.022), (hx, 0.44, 0.545), 0.008)] + bolts([(hx + s * 0.36, 0.44 + q * 0.25, 0.556) for s in (-1, 1) for q in (-1, 1)], "z", 1, 0.013) + [box("graphite", (0.56, 0.024, 0.014), (hx, 0.36 + 0.08 * k, 0.558), 0.004) for k in range(3)]
    t += [box("steel", (0.045, 0.74, 0.045), (hx + s * 0.475, 0.450, -0.335), 0.006) for s in (-1, 1)]
    # fire: a bed of coals, lit from below
    t += [box("ember", (0.56, 0.020, 0.52), (hx, 0.270, 0.0), 0), box("ember", (0.50, 0.20, 0.006), (hx, 0.36, 0.292), 0)]
    for k in range(30):
        x, z = hx + (rnd.random() - 0.5) * 0.50, -0.27 + rnd.random() * 0.46
        t.append(lump("ember" if k % 3 == 0 else "soot", (x, 0.292 + 0.05 * rnd.random() * (0.5 + z), z), 0.036 + 0.022 * rnd.random(), k))
    t += [box("steel", (0.62, 0.045, 0.060), (hx, 0.232, -0.385), 0.008), pipe("steel", [(hx + 0.06, 0.300, -0.42), (hx - 0.02, 0.325, -0.05)], 0.013, sides=8), box("molten", (0.030, 0.026, 0.10), (hx - 0.022, 0.327, -0.06), 0.004)]
    # work top over all of it
    t += [box("graphite", (1.78, 0.045, 0.95), (0, 0.838, 0.09), 0.008), box("steel", (1.76, 0.040, 0.93), (0, 0.880, 0.09), 0.010)]
    t += bolts([(x, 0.838, -0.385) for x in (-0.80, -0.40, 0.0, 0.40, 0.80)], "z", -1, 0.013)
    # the other half: a white cabinet with the blower
    cx = -0.50
    t += [box("enamel", (0.755, 0.735, 0.80), (-0.4825, 0.447, 0.140), 0.014)]
    t += louvres((cx - 0.02, 0.420, 0.547), 0.44, 0.34, 6, 1)
    fan = (-0.862, 0.44, 0.16)
    t += [rod("graphite", 0.03, -0.012, 0.20, fan, "x", 0.006, 24), rod("dark", -0.005, -0.014, 0.165, fan, "x", 0.001, 24), rod("steel", -0.005, -0.022, 0.045, fan, "x", 0.006, 12)]
    t += [box("steel", (0.008, 0.330, 0.012), (fan[0] - 0.016, 0.44, 0.16), 0.002, turn=(45 * k, 0, 0)) for k in range(4)]
    t += [box("graphite", (0.66, 0.035, 0.030), (cx, 0.735, -0.268), 0.006)]
    # anvil on a stump, front right
    ax, az = -0.50, -0.445
    t += [box("wood", (0.40, 0.44, 0.255), (ax, 0.240, az), 0.022), box("steel", (0.412, 0.045, 0.267), (ax, 0.140, az), 0.006), box("steel", (0.412, 0.045, 0.267), (ax, 0.390, az), 0.006)]
    prof = [(-0.150, 0.460), (-0.150, 0.500), (-0.075, 0.540), (-0.065, 0.585), (-0.130, 0.635), (-0.215, 0.660), (-0.215, 0.730), (0.150, 0.730), (0.160, 0.712), (0.235, 0.708), (0.320, 0.722), (0.322, 0.712), (0.240, 0.655), (0.150, 0.625), (0.070, 0.585), (0.080, 0.540), (0.150, 0.500), (0.150, 0.460)]
    bm = bmesh.new()       # the anvil's side view, its horn pinched to a point
    front, back = [], []
    for u, v in prof:
        w = 0.115 if v < 0.53 else 0.070 if v < 0.60 else 0.064
        w *= 1.0 if u < 0.16 else max(0.12, 1.0 - (u - 0.16) / 0.17)
        front.append(bm.verts.new(b(P((ax + u, v, az - w)))))
        back.append(bm.verts.new(b(P((ax + u, v, az + w)))))
    bm.faces.new(front)
    bm.faces.new(back)
    for i in range(len(prof)):
        j = (i + 1) % len(prof)
        bm.faces.new((front[i], front[j], back[j], back[i]))
    o = mesh(bm, "steel")
    m = o.modifiers.new("b", "BEVEL")
    m.width, m.segments, m.limit_method, m.angle_limit = 0.006 / S, 1, "ANGLE", math.radians(35)
    bpy.ops.object.modifier_apply(modifier="b")
    t.append(o)
    t += [rod("wood", -0.15, 0.17, 0.014, (0, 0.757, az - 0.010), "x", 0.004, 8)]
    t[-1].data.transform(Matrix.Translation(b(P((ax, 0, 0)))))
    t += [box("graphite", (0.055, 0.055, 0.125), (ax - 0.150, 0.758, az - 0.010), 0.010)]
    # tongs on a bar at the hearth's edge
    for k in range(2):
        x = hx + 0.375 + 0.055 * k
        t += [pipe("graphite", [(x - 0.012, 0.720, -0.395), (x + 0.012, 0.430, -0.395), (x - 0.010, 0.355, -0.395)], 0.0085, 0.05, 6), pipe("graphite", [(x + 0.012, 0.720, -0.395), (x - 0.012, 0.430, -0.395), (x + 0.010, 0.355, -0.395)], 0.0085, 0.05, 6), rod("steel", -0.383, -0.412, 0.014, (x, 0.500 if k else 0.480, 0), "z", 0.003, 8)]
    t += [box("steel", (0.17, 0.020, 0.040), (hx + 0.40, 0.725, -0.385), 0.004)]
    # flue: a hood off the hearth's back, a white stack with an orange band, a cap
    sx, sz = -0.50, 0.405
    t += [box("graphite", (0.36, 0.10, 0.26), (sx, 0.945, sz), 0.012), lathe("graphite", [(0.99, 0.165), (1.06, 0.125), (1.06, 0)], (sx, 0, sz), sides=24), rod("enamel", 1.02, 1.40, 0.112, (sx, 0, sz), "y", 0.006, 24), rod("orange", 1.175, 1.245, 0.121, (sx, 0, sz), "y", 0.006, 24),
          rod("graphite", 1.385, 1.42, 0.124, (sx, 0, sz), "y", 0.005, 24), lathe("graphite", [(1.465, 0), (1.465, 0.155), (1.475, 0.165), (1.525, 0.05), (1.53, 0)], (sx, 0, sz), sides=24)]
    t += [box("steel", (0.018, 0.075, 0.018), (sx + 0.095 * math.cos(a), 1.44, sz + 0.095 * math.sin(a)), 0.002) for a in (math.pi / 4 + k * math.pi / 2 for k in range(4))] + [rod("soot", 1.415, 1.424, 0.090, (sx, 0, sz), "y", 0.001, 20)]
    return t, {}


def chest():
    """The chest (structure.chest) and the bank terminal (npc.bank): a white field chest in a graphite frame, orange latch, rope handles,
    a lit lock. Base at the origin, up +Y, latch faces -Z; 1.5 x 0.8 m, 0.75 m tall. Nodes `chest` (the body) and `lid`, whose origin is
    on its hinge at the back, [0, 0.47, 0.36]: turn it about X to open."""
    w, d, seam = 1.40, 0.72, 0.470
    t = [box("enamel", (w, 0.385, d), (0, 0.268, 0), 0.016), box("graphite", (w + 0.03, 0.055, d + 0.03), (0, 0.088, 0), 0.012), box("graphite", (w + 0.03, 0.045, d + 0.03), (0, seam - 0.026, 0), 0.010)]
    t += [box("rubber", (0.20, 0.062, 0.14), (sx * 0.56, 0.032, sz * 0.27), 0.012) for sx in (-1, 1) for sz in (-1, 1)]
    for sx in (-1, 1):
        for sz in (-1, 1):
            t += [box("graphite", (0.085, 0.380, 0.085), (sx * (w / 2 - 0.022), 0.270, sz * (d / 2 - 0.022)), 0.014)]
            t += [bolt((sx * (w / 2 - 0.022), y, sz * (d / 2 + 0.0205)), "z", sz, 0.013) for y in (0.150, 0.390)]
        # end: a recessed plate and a rope handle
        t += [box("graphite", (0.020, 0.200, 0.400), (sx * (w / 2 + 0.004), 0.270, 0), 0.008), box("dark", (0.006, 0.120, 0.260), (sx * (w / 2 + 0.0135), 0.262, 0), 0.002),
              pipe("orange", [(sx * (w / 2 + 0.008), 0.325, -0.125), (sx * (w / 2 + 0.040), 0.300, -0.115), (sx * (w / 2 + 0.040), 0.235, 0), (sx * (w / 2 + 0.040), 0.300, 0.115), (sx * (w / 2 + 0.008), 0.325, 0.125)], 0.015, 0.07, 8)]
        t += [box("steel", (0.028, 0.055, 0.045), (sx * (w / 2 + 0.018), 0.330, s * 0.130), 0.006) for s in (-1, 1)]
        # front: a pressed panel each side of the lock, two ribs in it
        t += [box("enamel", (0.40, 0.215, 0.018), (sx * 0.405, 0.268, -d / 2 - 0.004), 0.008)]
        t += [box("graphite", (0.300, 0.020, 0.012), (sx * 0.405, 0.268 + q * 0.045, -d / 2 - 0.016), 0.004) for q in (-1, 0, 1)]
        t += [box("enamel", (0.40, 0.215, 0.018), (sx * 0.405, 0.268, d / 2 + 0.004), 0.008)]
    t += [box("graphite", (0.055, 0.350, 0.030), (sx * 0.165, 0.268, -d / 2 - 0.006), 0.008) for sx in (-1, 1)]
    t += [box("graphite", (0.255, 0.250, 0.030), (0, 0.300, -d / 2 - 0.008), 0.012), box("dark", (0.150, 0.070, 0.006), (0, 0.255, -d / 2 - 0.0225), 0.002), box("cyan", (0.110, 0.018, 0.006), (0, 0.272, -d / 2 - 0.0245), 0.001)]
    t += [box("steel", (0.018, 0.018, 0.010), (-0.038 + 0.038 * k, 0.240, -d / 2 - 0.0255), 0.003) for k in range(3)]
    t += [box("steel", (0.12, 0.080, 0.022), (s * 0.40, seam - 0.035, d / 2 + 0.018), 0.005) for s in (-1, 1)]
    # lid: a shallow lid with sloped front and back
    L = [box("graphite", (w + 0.03, 0.055, d + 0.03), (0, seam + 0.030, 0), 0.012)]
    prof = [(-d / 2, seam + 0.05), (-d / 2, seam + 0.120), (-d / 2 + 0.115, seam + 0.245), (d / 2 - 0.115, seam + 0.245), (d / 2, seam + 0.120), (d / 2, seam + 0.05)]
    L += [slab("enamel", prof, w, 0, 0.014)]
    rib = [(z * 1.035, y + (0.016 if y > seam + 0.06 else 0)) for z, y in prof]
    L += [slab("graphite", rib, 0.075, x, 0.010) for x in (-w / 2 + 0.030, -0.30, 0.30, w / 2 - 0.030)]
    L += [box("graphite", (0.44, 0.016, 0.34), (0, seam + 0.247, 0), 0.006)] + [box("rubber", (0.40, 0.012, 0.030), (0, seam + 0.257, -0.125 + 0.0625 * k), 0.004) for k in range(5)]
    for s in (-1, 1):
        L += [bolt((x, seam + 0.261, s * 0.215), "y", 1, 0.013) for x in (-w / 2 + 0.030, -0.30, 0.30, w / 2 - 0.030)]
        L += [slab("enamel", [(z * 0.80, y - 0.026 if y > seam + 0.2 else y + 0.012) for z, y in prof], 0.016, s * (w / 2 + 0.008), 0.006)]
        L += [bolt((s * (w / 2 + 0.014), seam + 0.095, q * 0.235), "x", s, 0.012) for q in (-1, 1)] + [box("graphite", (0.014, 0.020, 0.26), (s * (w / 2 + 0.018), seam + y, 0), 0.004) for y in (0.115, 0.150, 0.185)]
        L += [rod("steel", s * 0.40 - 0.075, s * 0.40 + 0.075, 0.019, (0, seam, d / 2 + 0.026), "x", 0.004, 12)]
    # the latch hangs over the seam
    L += [box("orange", (0.135, 0.150, 0.026), (0, seam - 0.018, -d / 2 - 0.036), 0.010), box("steel", (0.150, 0.045, 0.045), (0, seam + 0.050, -d / 2 - 0.028), 0.008), box("dark", (0.085, 0.030, 0.004), (0, seam - 0.052, -d / 2 - 0.0495), 0.001)]
    return {"chest": (t, (0, 0, 0)), "lid": (L, (0, seam, 0.36))}, {}


# ---- the bag --------------------------------------------------------------------

def pillow(mat, size, at, puff=0.32, turn=0, seed=1, creases=0.010, sag=0.0, cuts=9):
    """A stuffed sewn shape: a box whose sides swell, folds pressed into it."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    a = math.radians(turn)
    for v in bm.verts:
        c = v.co.copy()
        n = c.normalized()
        ball = Vector([math.copysign(abs(k) ** 0.72, k) for k in n])
        p = c.lerp(ball * 1.12, puff + 0.22)
        p = Vector((p.x * size[0] / 2, p.y * size[1] / 2, p.z * size[2] / 2))
        w = noise.noise(Vector((p.x * 9, p.y * 22, p.z * 9)) + Vector((seed * 7.3, 0, 0)))
        f = noise.noise(Vector((p.x * 26, p.y * 40, p.z * 26)) + Vector((0, seed * 3.1, 0)))
        p += n * (w * creases * 1.6 + f * creases * 0.6)
        low = (1 - c.y) / 2
        p.x *= 1 + sag * low
        p.z *= 1 + sag * low
        q = Vector((p.x, p.y * math.cos(a) - p.z * math.sin(a), p.y * math.sin(a) + p.z * math.cos(a)))
        v.co = b(P((at[0] + q.x, at[1] + q.y, at[2] + q.z)))
    return mesh(bm, mat)


def band(mat, points, w, thick, n=(0, 0, 1)):
    """A strap: a flat ribbon through the points, `n` the way its face looks."""
    pts = [Vector(p) for p in points]
    bm = bmesh.new()
    rings = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        face = Vector(n[i] if isinstance(n[0], (tuple, list)) else n)
        face = (face - d * face.dot(d)).normalized()
        s = d.cross(face)
        rings.append([bm.verts.new(b(P(p + s * u * w / 2 + face * v * thick / 2))) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    for u, v in zip(rings, rings[1:]):
        for j in range(4):
            bm.faces.new((u[j], u[(j + 1) % 4], v[(j + 1) % 4], v[j]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1][::-1])
    return mesh(bm, mat)


def bag():
    """The bag a body drops (bag.body): a stuffed canvas pack slumped on the ground, a rolled mat strapped on top, a flap with two buckled
    leather straps, side pouches, a front pocket. Base at the origin, up +Y, faces -Z; 0.44 x 0.34 m, 0.5 m tall."""
    body = [pillow("canvas", (0.300, 0.385, 0.215), (0, 0.186, 0.020), 0.50, -4, 1, 0.011, 0.10),
            pillow("canvas", (0.318, 0.165, 0.240), (0, 0.318, 0.014), 0.52, -4, 5, 0.007),                               # the flap over its mouth
            pillow("canvas", (0.212, 0.160, 0.095), (0, 0.112, -0.098), 0.44, -3, 3, 0.006, 0.05, 6),                      # front pocket and its lid
            pillow("canvas", (0.222, 0.062, 0.106), (0, 0.176, -0.098), 0.46, -3, 8, 0.003, 0, 6)]
    tree = BVHTree.FromPolygons(*skin(body))

    def on(p, c, out):
        """The pack's skin on the line from outside through p to c, `out` proud of it (all in item metres)."""
        p, c = Vector(b(P(p))), Vector(b(P(c)))
        d = (c - p).normalized()
        hit = tree.ray_cast(c - d * 1.0, d)[0]
        q = (hit - d * out / S) * S
        return (q.x, q.z, -q.y)
    t = body
    for s in (-1, 1):
        t += [pillow("canvas", (0.088, 0.180, 0.150), (s * 0.170, 0.100, 0.005), 0.46, 0, 11 + s, 0.006, 0.06, 6), pillow("leather", (0.090, 0.046, 0.158), (s * 0.170, 0.180, 0.004), 0.46, 0, 14 + s, 0.002, 0, 6)]
        x, c = s * 0.074, (s * 0.074, 0.290, 0.030)
        line = [on((x, c[1] + math.sin(a), c[2] - math.cos(a)), c, 0.003) for a in (math.radians(k) for k in range(72, -29, -9))]
        t.append(band("leather", line, 0.027, 0.007, [(0, p[1] - c[1], p[2] - c[2]) for p in line]))
        p = line[8]
        t += [box("steel", (0.042, 0.032, 0.008), (x, p[1], p[2] - 0.003), 0.003, turn=(6, 0, 0)), box("leather", (0.026, 0.016, 0.009), (x, p[1], p[2] - 0.0045), 0.002, turn=(6, 0, 0))]
        # shoulder straps, hanging behind it
        t += [band("strap", curve([(s * 0.070, 0.372, 0.080), (s * 0.090, 0.352, 0.132), (s * 0.112, 0.240, 0.158), (s * 0.122, 0.110, 0.154), (s * 0.118, 0.040, 0.105)]), 0.046, 0.012, (0, 0.25, 1))]
    # the mat: a roll on top, its layers at the ends
    y, z, r = 0.430, 0.012, 0.062
    t += [lathe("strap", [(-0.200, 0), (-0.200, r - 0.010), (-0.193, r - 0.001), (-0.130, r + 0.002), (-0.105, r - 0.002), (-0.080, r + 0.002), (0, r + 0.003), (0.080, r + 0.002), (0.105, r - 0.002), (0.130, r + 0.002), (0.193, r - 0.001), (0.200, r - 0.010), (0.200, 0)], (0, y, z), "x", 24)]
    for s in (-1, 1):
        for q, m in ((0.045, "canvas"), (0.033, "strap"), (0.021, "canvas"), (0.009, "strap")):
            t.append(rod(m, s * 0.196, s * (0.2015 + 0.0012 * (0.045 - q) / 0.012), q, (0, y, z), "x", 0, 18))
        ring = [(s * 0.105 + u, r + v) for u, v in ((-0.014, -0.004), (-0.014, 0.004), (0.014, 0.004), (0.014, -0.004))]
        t += [lathe("orange", ring, (0, y, z), "x", 24, closed=True), box("steel", (0.038, 0.030, 0.010), (s * 0.105, y + 0.014, z - r - 0.002), 0.003, turn=(12, 0, 0))]
    t += [band("strap", curve([(-0.042, 0.375, 0.090), (-0.036, 0.415, 0.112), (0, 0.432, 0.120), (0.036, 0.415, 0.112), (0.042, 0.375, 0.090)], 3), 0.022, 0.008, (0, 0.3, 1))]
    for o in t:                # it rests on the ground: nothing under it
        for v in o.data.vertices:
            v.co.z = max(v.co.z, 0.0)
    return t, {}


def skin(objs):
    """The vertices and faces of several objects as one."""
    verts, faces = [], []
    for o in objs:
        n = len(verts)
        verts += [v.co.copy() for v in o.data.vertices]
        faces += [[n + i for i in p.vertices] for p in o.data.polygons]
    return verts, faces


# ---- the dock site's picture --------------------------------------------------------

def site():
    """For the icon of site.dock only, never shipped as a model: the dock as it is carried, a strapped kit on a pallet:
    pad plates, the folded gantry and the lamp."""
    t = [box("wood", (1.50, 0.040, 0.16), (0, 0.150, z), 0.008) for z in (-0.42, -0.21, 0, 0.21, 0.42)]
    t += [box("wood", (0.12, 0.100, 0.98), (x, 0.080, 0), 0.010) for x in (-0.62, 0, 0.62)]
    y = 0.190
    for k in range(4):         # pad plates with cut corners
        w, d = 1.36 - 0.02 * (k % 2), 0.92
        t += [box("graphite" if k % 2 else "enamel", (w, 0.055, d), (0.01 * (-1) ** k, y, 0), 0.012)]
        t += [box("steel", (0.10, 0.030, 0.020), (sx * 0.50, y, -d / 2 - 0.004), 0.004) for sx in (-1, 0, 1)] if k % 2 == 0 else []
        y += 0.064
    # folded gantry: two lattice booms side by side
    for z in (-0.20, 0.16):
        for dy, dz in ((0, -0.085), (0, 0.085), (0.15, -0.085), (0.15, 0.085)):
            t.append(box("orange" if z < 0 else "enamel", (1.44, 0.034, 0.034), (0, y + 0.02 + dy, z + dz), 0.006))
        for k in range(8):
            x0, x1 = -0.70 + 0.175 * k, -0.70 + 0.175 * (k + 1)
            for dz in (-0.085, 0.085):
                t.append(pipe("graphite", [(x0, y + (0.03 if k % 2 else 0.16), z + dz), (x1, y + (0.16 if k % 2 else 0.03), z + dz)], 0.011, sides=6))
    # the lamp, straps, a cable drum
    t += [rod("graphite", y + 0.17, y + 0.23, 0.11, (-0.42, 0, -0.02), "y", 0.010, 20), rod("cyan", y + 0.23, y + 0.34, 0.075, (-0.42, 0, -0.02), "y", 0.030, 20), rod("graphite", y + 0.335, y + 0.36, 0.085, (-0.42, 0, -0.02), "y", 0.006, 20)]
    for k in range(5):
        r = 0.165 if k % 2 else 0.150
        t += [lathe("copper", [(0.022 * math.sin(a), r + 0.022 * math.cos(a)) for a in (math.pi * j / 3 for j in range(6))], (0.34, y + 0.215 + 0.036 * k, -0.02), "y", 24, closed=True)]
    t += [band("strap", [(0.34 + s * 0.100, y + 0.20, -0.02), (0.34 + s * 0.100, y + 0.392, -0.02), (0.34 + s * 0.195, y + 0.392, -0.02), (0.34 + s * 0.195, y + 0.20, -0.02)], 0.05, 0.010, [(-s, 0, 0), (-s, 1, 0), (s, 1, 0), (s, 0, 0)]) for s in (-1, 1)]
    top = y + 0.196
    for x in (-0.14, 0.62):
        t += [band("strap", [(x, 0.13, -0.500), (x, y - 0.03, -0.492), (x, top, -0.300), (x, top, 0.265), (x, y - 0.03, 0.492), (x, 0.13, 0.500)], 0.070, 0.012, [(0, 0, -1), (0, 0.2, -1), (0, 1, -0.4), (0, 1, 0.4), (0, 0.2, 1), (0, 0, 1)]), box("steel", (0.095, 0.060, 0.022), (x, y - 0.075, -0.505), 0.006)]
    return t, {}


def dressed(item):
    """A bench or a forge as the client draws it (client/godot/Game/BasicBench.cs, whose +Z is our -Z): the cabinet with bridge, head and screen."""
    hot = item == "icon.forge"
    side = 1 if hot else -1
    kit, lamp = ("press", "ember") if hot else ("fabricator", "cyan")

    def load(name, at, turn=(0, 0)):
        bpy.ops.object.select_all(action="DESELECT")
        bpy.ops.import_scene.gltf(filepath=os.path.join(PROPS, name + ".glb"))
        for o in bpy.context.selected_objects:
            if o.parent is None:
                o.matrix_world = Matrix.Translation(b(at)) @ Matrix.Rotation(math.radians(turn[1]), 4, "Z") @ Matrix.Rotation(math.radians(turn[0]), 4, "X") @ o.matrix_world

    def flat(name, size, at, colour, glow=0.0):
        o = parts.box("dark", size, at, 0)
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        q = m.node_tree.nodes["Principled BSDF"]
        q.inputs["Base Color"].default_value = q.inputs["Emission Color"].default_value = (*colour, 1)
        q.inputs["Emission Strength"].default_value = glow
        o.data.materials[0] = m
        return o
    load("prop_forge" if hot else "prop_bench", (0, 0, 0))
    bed = (side * 0.32, 0.9, 0)
    load(kit + "_bridge", bed)
    load(kit + "_tool", (bed[0] - (0 if hot else 0.12), 0.9 + (0.31 if hot else 0.36), 0))
    light = parts.LAMPS[lamp]
    for i in (-1, 1):
        flat("rail", (0.017, 0.006, 0.48), (bed[0] + i * 0.448, 1.021, 0), light, 1)
        flat("rail", (0.015, 0.295, 0.009), (bed[0] + i * 0.372, 1.243, 0.203), light, 1)
    flat("rail", (0.72, 0.013, 0.009), (bed[0], 0.924, -0.375), light, 1)
    x = -side * 0.549
    flat("foot", (0.525, 0.078, 0.51), (x, 0.939, 0), (0.009, 0.022, 0.040))
    flat("foot", (0.396, 0.165, 0.17), (x, 1.007, 0.074), (0.138, 0.209, 0.250))
    tilt = (44, side * 12)
    load("work_console", (x, 1.105, 0), tilt)
    turn = Matrix.Translation(b((x, 1.105, 0))) @ Matrix.Rotation(math.radians(tilt[1]), 4, "Z") @ Matrix.Rotation(math.radians(tilt[0]), 4, "X")
    for size, at, colour, glow in (((0.606, 0.343, 0.009), (0, 0.01, -0.052), (0.002, 0.007, 0.013), 0), ((0.40, 0.040, 0.004), (0, 0.075, -0.058), (0.8, 0.8, 0.8), 1),
                                   ((0.53, 0.028, 0.004), (0, -0.016, -0.058), light, 1), ((0.26, 0.030, 0.004), (0, -0.095, -0.058), light, 1)):
        flat("screen", size, at, colour, glow).data.transform(turn)


def docked(item):
    """The dock with a rover on its pad: bare, it is a thin disc in a small picture. The rover is drawn too large, for the same reason."""
    bpy.ops.import_scene.gltf(filepath=os.path.join(PROPS, "dock.glb"))
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.import_scene.gltf(filepath=os.path.join(os.path.dirname(PROPS), "vehicles", "buggy.neutral.v2.glb"))
    for o in bpy.context.selected_objects:
        if o.parent is None:
            o.matrix_world = Matrix.Translation((0, 0.5, 0.25)) @ Matrix.Rotation(math.radians(180), 4, "Z") @ Matrix.Scale(1.25, 4) @ o.matrix_world


PROPS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "props")
ITEMS = {"prop.smelter": smelter, "prop.chemplant": chemplant, "prop.assembler": assembler, "prop.fabricator": fabricator, "prop.bench": bench,
         "prop.forge": forge, "prop.chest": chest, "prop.bag": bag, "icon.site": site}
PICTURES = {"icon.bench": dressed, "icon.forge": dressed, "icon.dock": docked}
SCALE = {"prop.bag": 3.0, "prop.chest": 6.0}


def main():
    """parts.build() for things that are larger than a hand: the scale, and a model of several objects."""
    global S
    args = sys.argv[sys.argv.index("--") + 1:]
    for item in args[1:] or [i for i in ITEMS if i.startswith("prop.")]:
        S = SCALE.get(item, 7.0)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        out = os.path.abspath(os.path.join(args[0], item.replace(".", "_") + ".glb"))
        if item in PICTURES:
            PICTURES[item](item)
            bpy.ops.export_scene.gltf(filepath=out, export_format="GLB")
            continue
        made, nodes = ITEMS[item]()
        objs = []
        for name, (group, _) in (made.items() if isinstance(made, dict) else [(item, (made, None))]):
            bi.activate(*group)
            bpy.ops.object.join()
            o = bpy.context.object
            o.name = o.data.name = name
            bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
            o.modifiers.new("tri", "TRIANGULATE")
            bpy.ops.object.modifier_apply(modifier="tri")
            objs.append(o)
        bi.unwrap(objs, 0.003)
        parts.bake(objs, 1024)
        foot = min(v.co.z for o in objs for v in o.data.vertices)      # it stands on the ground
        for o in objs:
            o.data.transform(Matrix.Scale(S, 4) @ Matrix.Translation((0, 0, -foot)))
            origin = b(made[o.name][1]) if isinstance(made, dict) else Vector()
            o.data.transform(Matrix.Translation(-origin))
            o.location = origin
        for name, at in nodes.items():
            e = bpy.data.objects.new(name, None)
            bpy.context.collection.objects.link(e)
            e.location, e.parent = b(at), objs[0]
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_image_format="JPEG", export_jpeg_quality=90,
                                  export_apply=True, export_animations=False)
        lo, hi = [[f(b_[i] for o in objs for b_ in [o.matrix_world @ v.co for v in o.data.vertices]) for i in range(3)] for f in (min, max)]
        print("SIZE", item, f"x {lo[0]:.3f}..{hi[0]:.3f} y {lo[2]:.3f}..{hi[2]:.3f} z {-hi[1]:.3f}..{-lo[1]:.3f}", sum(map(bi.tris, objs)), "tris")
        print("ITEM", json.dumps(dict(id=item, file=out, tris=sum(map(bi.tris, objs)), source="tools/bpy/" + os.path.basename(__file__),
                                      description=" ".join((ITEMS[item].__doc__ or "").split()))))


if __name__ == "__main__":
    main()
