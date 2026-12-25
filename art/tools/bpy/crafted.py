"""The fourteen crafted parts in the neutral look (docs/visual/ITEM_SET.md): built, painted and baked, no source file.

art/tools/items.sh crafted items mat.gear ...

Metres, base at the origin, +Y up; the broad side looks to -X, where the icon's
camera stands. `supplies.py` borrows the swept shapes and the materials.
"""
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake_item as bi  # noqa: E402
import parts  # noqa: E402
from parts import b, box, build, cut, finish, lathe, rod, screw, slab, tube  # noqa: E402

parts.PAINTS.update({
    "copper": ((0.52, 0.175, 0.070), (0.78, 0.36, 0.19), 1.0, 0.36, 0.24, 900, 0.03),
    "brass": ((0.50, 0.33, 0.10), (0.72, 0.54, 0.24), 1.0, 0.34, 0.24, 900, 0.02),
    "iron": ((0.085, 0.080, 0.077), (0.46, 0.44, 0.42), 0.85, 0.52, 0.30, 420, 0.25),
    "bright": ((0.42, 0.42, 0.42), (0.62, 0.62, 0.62), 1.0, 0.27, 0.20, 1600, 0.05),
    "leather": ((0.150, 0.062, 0.024), (0.33, 0.175, 0.080), 0.0, 0.60, 0.48, 520, 0.45),
    "suede": ((0.30, 0.180, 0.095), (0.42, 0.28, 0.17), 0.0, 0.85, 0.75, 900, 0.5),
    "board": ((0.010, 0.085, 0.050), (0.05, 0.17, 0.11), 0.0, 0.42, 0.36, 900, 0.02),
    "thread": ((0.40, 0.42, 0.43), (0.62, 0.63, 0.62), 0.0, 0.70, 0.60, 1500, 0.4),
})
VIEWS = {"mat.wiring": "38 42", "mat.blade": "38 58", "mat.gear": "38 42", "mat.circuit": "38 48", "mat.casing": "38 46", "mat.weave": "38 40",
        "mat.strap": "38 34", "mat.rod": "50 24", "mat.tube": "38 24"}


# ---- shapes the kit has not -----------------------------------------------------

def place(objs, at=(0, 0, 0), turn=(0, 0, 0)):
    """Turn parts about the origin (degrees about x, then y, then z), then move them."""
    r = [Matrix.Rotation(math.radians(a), 4, k) for a, k in zip(turn, "XYZ")]
    game = Matrix.Translation(at) @ r[2] @ r[1] @ r[0]
    to = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    for o in objs:
        o.data.transform(to @ game @ to.inverted())
    return objs


def rest(objs, centre=False):
    """Set the item on the ground, centred over the origin (`centre`: about the origin in height too)."""
    v = [p.co for o in objs for p in o.data.vertices]
    lo, hi = [min(p[i] for p in v) for i in range(3)], [max(p[i] for p in v) for i in range(3)]
    return place(objs, (-(lo[0] + hi[0]) / 2, -(lo[2] + hi[2]) / 2 if centre else -lo[2], (lo[1] + hi[1]) / 2))


def loft(mat, rings, closed=False, bevel=0.0):
    """A skin over rings of points (each with as many points), its two ends capped."""
    bm = bmesh.new()
    rows = [[bm.verts.new(b(p)) for p in ring] for ring in rings]
    n = len(rows[0])
    for p, q in zip(rows, rows[1:] + (rows[:1] if closed else [])):
        for i in range(n):
            bm.faces.new((p[i], p[(i + 1) % n], q[(i + 1) % n], q[i]))
    if not closed:
        bm.faces.new(rows[0])
        bm.faces.new(rows[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("loft")
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("loft", me)
    bpy.context.collection.objects.link(o)
    bi.activate(o)
    return finish("loft", mat, bevel)


def sweep(mat, path, section, up=None, closed=False, scale=None):
    """A section, (side, up) points, drawn along a path. `up` holds it level (one vector, or one a point); without it the section does not twist."""
    path = [Vector(p) for p in path]
    n = len(path)
    rings, last = [], None
    for i, p in enumerate(path):
        t = (path[(i + 1) % n] - path[i - 1]) if closed or 0 < i < n - 1 else (path[1] - path[0] if i == 0 else path[-1] - path[-2])
        t.normalize()
        u = Vector(up[i] if up and hasattr(up[0], "__len__") else up) if up else last or (Vector((0, 1, 0)) if abs(t.y) < 0.9 else Vector((1, 0, 0)))
        u = (u - t * u.dot(t)).normalized()
        last, side, k = u, t.cross(u), scale(i / (n - 1)) if scale else 1.0
        rings.append([p + side * a * k + u * c * k for a, c in section])
    return loft(mat, rings, closed)


def ball(r, sides=8):
    return [(r * math.cos(2 * math.pi * (i + 0.5) / sides), r * math.sin(2 * math.pi * (i + 0.5) / sides)) for i in range(sides)]


def flat(w, h, c=None):
    """A band's section: `w` wide, `h` thick, its corners taken off."""
    w, h, c = w / 2, h / 2, min(w, h) * 0.18 if c is None else c
    if not c:
        return [(-w, -h), (w, -h), (w, h), (-w, h)]
    return [(-w + c, -h), (w - c, -h), (w, -h + c), (w, h - c), (w - c, h), (-w + c, h), (-w, h - c), (-w, -h + c)]


def wire(mat, path, r, sides=8, **k):
    return sweep(mat, path, ball(r, sides), **k)


def hoop(mat, big, small, at=(0, 0, 0), axis="y", seg=32, sides=8, section=None):
    """A ring of round wire, or of another section."""
    p = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        u, v = big * math.cos(a), big * math.sin(a)
        p.append(tuple(c + d for c, d in zip(at, {"y": (u, 0, v), "x": (0, u, v), "z": (u, v, 0)}[axis])))
    up = {"y": (0, 1, 0), "x": (1, 0, 0), "z": (0, 0, 1)}[axis]
    return sweep(mat, p, section or ball(small, sides), up=up, closed=True)


def curve(points, n=8):
    """A smooth line through points (Catmull-Rom)."""
    p = [Vector(q) for q in points]
    p = [p[0] * 2 - p[1]] + p + [p[-1] * 2 - p[-2]]
    out = []
    for i in range(1, len(p) - 2):
        for k in range(n):
            t = k / n
            out.append(0.5 * (2 * p[i] + (p[i + 1] - p[i - 1]) * t + (2 * p[i - 1] - 5 * p[i] + 4 * p[i + 1] - p[i + 2]) * t * t
                              + (3 * p[i] - p[i - 1] - 3 * p[i + 1] + p[i + 2]) * t ** 3))
    return out + [p[-2]]


def bolt(at, axis, s=1, r=0.0040):
    """A hex bolt head proud of a face that looks along `axis`; a big one has a washer."""
    washer = [rod("steel", 0, s * r * 0.22, r * 1.35, at, axis, r * 0.08, 12)] if r > 0.0032 else []
    return washer + [rod("steel", 0, s * r * 0.95, r, at, axis, r * 0.16, 6)]


def stuff(name, ramp, scale=60, rough=0.5, metal=0.0, along=None, bump=None, glow=False, dirt=True, stretch=(1, 1, 1), detail=3.0, mix=1.0, facet=0.0, tip=0.0):
    """A material of its own that bakes like a paint: `ramp` = (place, colour) read by a noise, or by the height from along[0] to along[1] with
    `mix` of noise in it. `glow` lights it with its own colour; `bump` = (1/m, depth);
    `facet` = how much a cut face's own direction shifts its colour, `tip` = how much the mesh's `tip` value does."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t, p = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    if glow:
        m["glow"] = True
    at, size, noise = t.nodes.new("ShaderNodeTexCoord"), t.nodes.new("ShaderNodeVectorMath"), t.nodes.new("ShaderNodeTexNoise")
    size.operation = "MULTIPLY"
    size.inputs[1].default_value = stretch
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = scale, detail
    t.links.new(at.outputs["Object"], size.inputs[0])
    t.links.new(size.outputs[0], noise.inputs["Vector"])
    value = noise.outputs["Fac"]
    if along:
        cut_, reach, add = t.nodes.new("ShaderNodeSeparateXYZ"), t.nodes.new("ShaderNodeMapRange"), t.nodes.new("ShaderNodeMath")
        t.links.new(at.outputs["Object"], cut_.inputs[0])
        t.links.new(cut_.outputs["Z"], reach.inputs["Value"])
        reach.inputs["From Min"].default_value, reach.inputs["From Max"].default_value = along
        half = t.nodes.new("ShaderNodeMath")
        half.operation, half.inputs[1].default_value, half.inputs[2].default_value = "MULTIPLY_ADD", mix, -mix / 2
        t.links.new(value, half.inputs[0])
        t.links.new(reach.outputs[0], add.inputs[0])
        t.links.new(half.outputs[0], add.inputs[1])
        value = add.outputs[0]
    if facet:
        face, lean, more = t.nodes.new("ShaderNodeNewGeometry"), t.nodes.new("ShaderNodeVectorMath"), t.nodes.new("ShaderNodeMath")
        lean.operation, lean.inputs[1].default_value = "DOT_PRODUCT", (-0.95, -0.15, 0.55)
        more.operation, more.inputs[1].default_value = "MULTIPLY_ADD", facet
        t.links.new(face.outputs["True Normal"], lean.inputs[0])
        t.links.new(lean.outputs["Value"], more.inputs[0])
        t.links.new(value, more.inputs[2])
        value = more.outputs[0]
    if tip:
        own, more = t.nodes.new("ShaderNodeAttribute"), t.nodes.new("ShaderNodeMath")
        own.attribute_name, more.operation, more.inputs[1].default_value = "tip", "MULTIPLY_ADD", tip
        t.links.new(own.outputs["Fac"], more.inputs[0])
        t.links.new(value, more.inputs[2])
        value = more.outputs[0]
    c = t.nodes.new("ShaderNodeValToRGB")
    while len(c.color_ramp.elements) < len(ramp):
        c.color_ramp.elements.new(0.5)
    for e, (x, rgb) in zip(c.color_ramp.elements, ramp):
        e.position, e.color = x, (*rgb, 1)
    t.links.new(value, c.inputs[0])
    shade, orm = t.nodes.new("ShaderNodeVectorMath"), t.nodes.new("ShaderNodeCombineColor")
    shade.operation, shade.name, orm.name = "SCALE", "colour", "orm"
    t.links.new(c.outputs[0], shade.inputs[0])
    shade.inputs["Scale"].default_value = 1.0
    orm.inputs[0].default_value, orm.inputs[1].default_value, orm.inputs[2].default_value = 1.0, rough, metal
    if dirt:
        ao, low = t.nodes.new("ShaderNodeAmbientOcclusion"), t.nodes.new("ShaderNodeMath")
        ao.samples, ao.only_local = 16, True
        ao.inputs["Distance"].default_value = 0.006
        low.operation, low.inputs[1].default_value, low.inputs[2].default_value = "MULTIPLY_ADD", 0.7, 0.3
        t.links.new(ao.outputs["AO"], low.inputs[0])
        t.links.new(low.outputs[0], shade.inputs["Scale"])
        t.links.new(ao.outputs["AO"], orm.inputs[0])
    if bump:
        bm, grain = t.nodes.new("ShaderNodeBump"), t.nodes.new("ShaderNodeTexNoise")
        grain.inputs["Scale"].default_value, bm.inputs["Strength"].default_value, bm.inputs["Distance"].default_value = bump[0], bump[1], 0.0010
        t.links.new(size.outputs[0], grain.inputs["Vector"])
        t.links.new(grain.outputs["Fac"], bm.inputs["Height"])
        t.links.new(bm.outputs[0], p.inputs["Normal"])
    return name


def glass(tint=(0.75, 0.90, 0.95), alpha=0.20, rough=0.06):
    """See-through, one-sided, never baked: parts.bake() leaves the material named `lens` as it is. One kind an item."""
    m = bpy.data.materials.new("lens")
    m.use_nodes, m.use_backface_culling, m.surface_render_method = True, True, "BLENDED"
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value, p.inputs["Alpha"].default_value = (*tint, 1), alpha
    p.inputs["Roughness"].default_value, p.inputs["Metallic"].default_value = rough, 0.0
    return "lens"


def cog(teeth, root, tip, turn=0.0):
    """The side view of a gear."""
    p, step = [], 2 * math.pi / teeth
    for k in range(teeth):
        for f, r in ((-0.30, root), (-0.235, root + (tip - root) * 0.45), (-0.125, tip), (0.125, tip), (0.235, root + (tip - root) * 0.45), (0.30, root)):
            a = (k + f) * step + turn
            p.append((r * math.cos(a), r * math.sin(a)))
    return p


def around(n, r, start=0.0):
    """n points (z, y) and their angle on a circle."""
    return [(r * math.cos(a), r * math.sin(a), a) for a in (start + 2 * math.pi * k / n for k in range(n))]


# ---- the fourteen -----------------------------------------------------------------

def wiring():
    """Wiring: a hank of drawn copper, six turns tied three times, its two ends in black sleeves; lies flat, 13 cm wide."""
    rnd = random.Random(4)
    pack = [(0, 0)] + [(math.cos(a), math.sin(a)) for a in (0.3 + k * 2 * math.pi / 5 for k in range(5))]
    order = [1, 2, 0, 3, 4, 5]
    big, r, seg = 0.044, 0.0039, 21
    turns = [(pack[i][0] * 0.0079 + rnd.uniform(-0.0008, 0.0008), pack[i][1] * 0.0074 + rnd.uniform(-0.0006, 0.0006)) for i in order]
    path = []
    for k in range(len(turns) * seg + 1):
        i, f = divmod(k / seg, 1.0)
        p, q = turns[min(int(i), 5)], turns[min(int(i) + 1, 5)]
        f = f * f * (3 - 2 * f)
        u, v, a = p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f, 2 * math.pi * k / seg
        path.append(((big + u) * math.cos(a), v, (big + u) * math.sin(a) * 0.86))
    p0, p1 = Vector(path[0]), Vector(path[-1])
    head = curve([p0 + Vector((0.017, 0.006, -0.044)), p0 + Vector((0.013, 0.006, -0.030)), p0 + Vector((0.004, 0.002, -0.013)), p0], 5)
    tail = curve([p1, p1 + Vector((0.005, 0.003, 0.014)), p1 + Vector((0.018, 0.009, 0.026)), p1 + Vector((0.034, 0.010, 0.031))], 5)
    t = [wire("copper", head[:-1] + path + tail[1:], r, 11)]
    t += [wire("rubber", head[4:12], 0.0054, 11), wire("rubber", tail[5:13], 0.0054, 11)]
    for a, mat in ((math.radians(150), "orange"), (math.radians(262), "rubber"), (math.radians(40), "rubber")):
        at = (big * math.cos(a), 0, big * 0.86 * math.sin(a))
        band = sweep(mat, [(0.0128 * math.cos(q), 0, 0.0123 * math.sin(q)) for q in (2 * math.pi * k / 16 for k in range(16))], flat(0.0024, 0.0100, 0), up=(0, 1, 0), closed=True)
        knot = [box(mat, (0.0050, 0.0110, 0.0070), (0.0136, 0, 0), 0.0012), box(mat, (0.0100, 0.0070, 0.0020), (0.0170, 0, 0.0030), 0.0006, turn=(0, 20, 0))]
        t += place(place([band] + knot, turn=(90, 0, 0)), at, (0, -math.degrees(math.atan2(0.86 * math.sin(a), math.cos(a))), 0))
    return rest(t), {}


def blade():
    """Blade blank: a broad forged blade still black from the fire, its edge ground bright in a wavy line, a drilled tang with the smith's tag; lies flat, 21 cm long."""
    rows = []      # z, spine, edge, grind line, thickness
    for i in range(17):
        f = i / 16
        z = 0.036 - f * 0.146
        tip = max(0.0, (f - 0.62) / 0.38)
        edge = -0.0270 - 0.0040 * math.sin(f * math.pi * 0.85) + 0.0475 * tip ** 2.2
        spine = 0.0230 - 0.0020 * math.sin(f * math.pi) - 0.0010 * tip
        rows.append((z, spine, edge, edge + (spine - edge) * (0.40 + 0.045 * math.sin(f * 21)), 0.0074 - 0.0030 * f))
    dark = loft("iron", [[(h * 0.5, s - 0.0016, z), (h * 0.34, s, z), (-h * 0.34, s, z), (-h * 0.5, s - 0.0016, z), (-h * 0.5, g, z), (h * 0.5, g, z)] for z, s, e, g, h in rows])
    edge = loft("bright", [[(h * 0.49, g + 0.0002, z), (-h * 0.49, g + 0.0002, z), (-0.0003, e, z), (0.0003, e, z)] for z, s, e, g, h in rows])
    cut([dark], [slab("graphite", [(0.024, 0.0095), (0.020, 0.0135), (-0.040, 0.0135), (-0.048, 0.0115), (-0.040, 0.0095), (0.020, 0.0055)], 0.0040, x=s * 0.0042, bevel=0.0012) for s in (-1, 1)])
    tang = slab("iron", [(0.038, 0.0210), (0.043, 0.0110), (0.092, 0.0085), (0.098, 0.0040), (0.098, -0.0050), (0.092, -0.0095), (0.043, -0.0130), (0.038, -0.0250), (0.030, -0.0250), (0.030, 0.0210)], 0.0066, bevel=0.0012)
    cut([tang], [rod("dark", -0.02, 0.02, 0.0036, (0, -0.001, z), "x", sides=14) for z in (0.056, 0.072, 0.087)])
    t = [dark, edge, tang]
    t += [wire("steel", curve([(-0.0060, 0.0120, 0.094), (-0.0060, 0.004, 0.089), (0, -0.001, 0.087), (0.0036, 0.006, 0.091), (-0.0010, 0.014, 0.096), (-0.0060, 0.012, 0.094)], 4), 0.0009, 5)]
    tag = slab("orange", [(-0.019, 0.0120), (0.012, 0.0120), (0.020, 0.0050), (0.020, -0.0050), (0.012, -0.0120), (-0.019, -0.0120)], 0.0022, bevel=0.0007)
    cut([tag], [rod("dark", -0.02, 0.02, 0.0024, (0, 0, 0.0130), "x", sides=10)])
    marks = [box("dark", (0.0004, 0.0020, 0.016 - 0.005 * k), (-0.0011, 0.0055 - 0.0055 * k, -0.005 - 0.0025 * k), 0) for k in range(3)]
    t += place([tag] + marks, (-0.0060, 0.0240, 0.1010), (-62, 0, 0))
    return rest(place(t, turn=(0, 0, -90))), {}


def core():
    """Power core: a reactor in a box. A glowing heart behind two round ports, white corner guards, a copper coolant line, a carrying lever; 13 cm."""
    h = 0.050
    body = box("graphite", (0.100, 0.100, 0.100), (0, h, 0), 0.0070)
    cut([body], [rod("dark", -0.08, -0.0200, 0.0315, (0, h, 0), axis, sides=24) for axis in ("x", "z")])
    t = [body]
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                t.append(slab("enamel", [(sz * 0.0415 + u * 0.0120, h + sy * 0.0415 + v * 0.0120) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))], 0.0240, x=sx * 0.0415, bevel=0.0036, segments=1))
    for axis in ("x", "z"):
        t.append(lathe("steel", [(-0.0470, 0.0375), (-0.0525, 0.0375), (-0.0545, 0.0355), (-0.0545, 0.0325), (-0.0520, 0.0305), (-0.0470, 0.0305)], at=(0, h, 0), axis=axis, sides=24))
        for k in range(4):
            u, v = 0.0425 * math.cos(k * math.pi / 2), 0.0425 * math.sin(k * math.pi / 2)
            t += bolt((-0.0500, h + u, v) if axis == "x" else (v, h + u, -0.0500), axis, -1, 0.0026)
    for turn in (0, -90):          # the two closed sides: a panel with cooling slots
        panel = box("enamel", (0.0040, 0.0560, 0.0480), (0.0510, h, 0), 0.0012)
        cut([panel], [box("dark", (0.02, 0.0050, 0.0320), (0.0560, h - 0.0140 + 0.0140 * k, 0), 0) for k in range(3)])
        t += place([panel] + [w for y in (-1, 1) for w in bolt((0.0525, h + y * 0.0235, 0), "x", 1, 0.0026)], turn=(0, turn, 0))
    # the heart, seen through either port: a lit dome in a copper coil, four steel vanes and a hub over it
    for axis, turn in (("x", 0), ("z", -90)):
        dome = [lathe("cyan", [(-0.0230, 0.0262), (-0.0290, 0.0235), (-0.0335, 0.0170), (-0.0355, 0.0085), (-0.0360, 0)], axis="x", sides=24, closed=False),
                lathe("copper", [(-0.0220, 0.0318)] + [q for k in range(2) for q in ((-0.0255 - k * 0.0085, 0.0275), (-0.0300 - k * 0.0085, 0.0275), (-0.0315 - k * 0.0085, 0.0300))] + [(-0.0440, 0.0318)], axis="x", sides=20),
                rod("steel", -0.0340, -0.0410, 0.0068, (0, 0, 0), "x", 0.0014, 12), rod("orange", -0.0405, -0.0425, 0.0034, (0, 0, 0), "x", 0.0006, 8)]
        dome += [w for k in range(4) for w in place([slab("graphite", [(-0.0021, 0.0050), (0.0021, 0.0050), (0.0021, 0.0300), (-0.0021, 0.0300)], 0.0060, x=-0.0355, bevel=0)], turn=(45 + 90 * k, 0, 0))]
        t += place(dome, (0, h, 0), (0, turn, 0))
    # the coolant line over the lid, a lever and the circuit's cover
    top = 2 * h
    pipe = curve([(0.032, top - 0.004, 0.016), (0.032, top + 0.010, 0.016), (0.025, top + 0.0135, 0.010), (0.024, top + 0.0135, -0.010), (0.032, top + 0.010, -0.016), (0.032, top - 0.004, -0.016)], 5)
    t += [wire("copper", pipe, 0.0042, 8)]
    t += [rod("steel", top - 0.001, top + 0.0060, 0.0066, (0.032, 0, z), "y", 0.0010, 6) for z in (-0.016, 0.016)]
    t += [box("graphite", (0.0300, 0.0060, 0.0600), (-0.004, top + 0.0010, 0), 0.0020)]
    for z in (-0.027, 0.027):
        t += [box("graphite", (0.0140, 0.0200, 0.0070), (-0.004, top + 0.0100, z), 0.0022)] + bolt((-0.004, top + 0.0150, z + math.copysign(0.0035, z)), "z", math.copysign(1, z), 0.0030)
    t += [rod("orange", -0.0235, 0.0235, 0.0056, (-0.004, top + 0.0150, 0), "z", 0.0012, 16)]
    for sx in (-1, 1):
        for sz in (-1, 1):
            t.append(rod("rubber", -0.0045, 0.0010, 0.0100, (sx * 0.036, 0, sz * 0.036), "y", 0.0012, 8))
    return rest(t), {}


def focus():
    """Focus crystal: a violet crystal cut to true facets, held by three steel claws on a small turned mount; stands 11 cm high."""
    gem = stuff("gem", [(0.0, (0.055, 0.030, 0.34)), (0.45, (0.20, 0.13, 0.66)), (0.78, (0.50, 0.44, 0.90)), (1.0, (0.86, 0.86, 1.0))], along=(0.018, 0.122), scale=38, rough=0.10, mix=0.45, dirt=False, facet=0.26)
    hexa = lambda y, r, k=0.0: [(r * math.cos(math.radians(60 * i + 10)) + k, y, r * math.sin(math.radians(60 * i + 10))) for i in range(6)]
    t = [loft(gem, [hexa(0.0290, 0.0060), hexa(0.0480, 0.0225), hexa(0.0800, 0.0205), hexa(0.1000, 0.0110), hexa(0.1110, 0.0012, 0.0015)])]
    t += [lathe("graphite", [(0, 0), (0, 0.0290), (0.0015, 0.0305), (0.0065, 0.0305), (0.0085, 0.0285), (0.0095, 0.0235), (0.0095, 0)], axis="y", sides=36, closed=False),
          lathe("orange", [(0.0088, 0.0200), (0.0088, 0.0252), (0.0105, 0.0262), (0.0130, 0.0262), (0.0145, 0.0250), (0.0145, 0.0200)], axis="y", sides=36),
          lathe("enamel", [(0.0140, 0), (0.0140, 0.0225), (0.0165, 0.0235), (0.0215, 0.0195), (0.0245, 0.0130), (0.0245, 0)], axis="y", sides=32, closed=False),
          lathe("steel", [(0.0240, 0), (0.0240, 0.0110), (0.0270, 0.0110), (0.0330, 0.0070), (0.0330, 0)], axis="y", sides=20, closed=False)]
    cut([t[1]], [box("dark", (0.0040, 0.0030, 0.0100), (0.0310 * math.cos(a), 0.0040, 0.0310 * math.sin(a)), 0.0008, turn=(0, 90 - math.degrees(a), 0)) for a in (2 * math.pi * k / 12 for k in range(12))])
    for k in range(3):
        claw = curve([(-0.0150, 0.0190, 0), (-0.0212, 0.0300, 0), (-0.0246, 0.0440, 0), (-0.0238, 0.0540, 0), (-0.0194, 0.0620, 0)], 4)
        arm = sweep("steel", claw, flat(0.0068, 0.0034), up=[(-1, 0.4, 0)] * len(claw), scale=lambda f: 1.15 - 0.45 * f)
        t += place([arm], turn=(0, 50 + 120 * k, 0))
    return rest(t), {}


def rods():
    """Iron rod: five drawn rods with bright cut ends, one of them threaded, held by an orange strap and a wire; 16 cm long."""
    r = 0.0086
    at = [(-2 * r, r), (0, r), (2 * r, r), (-r, r * 2.75), (r, r * 2.75)]
    ends = [(-0.074, 0.078), (-0.082, 0.070), (-0.069, 0.082), (-0.080, 0.074), (-0.072, 0.079)]
    t = []
    for i, ((x, y), (z0, z1)) in enumerate(zip(at, ends)):
        t.append(rod("iron", z0 + 0.0040, z1 - 0.0040, r - 0.0002, (x, y, 0), "z", 0.0003, 16))
        t += [rod("bright", z0, z0 + 0.0060, r - 0.0004, (x, y, 0), "z", 0.0018, 16), rod("bright", z1 - 0.0060, z1, r - 0.0004, (x, y, 0), "z", 0.0018, 16)]
        if i == 3:
            thread = []
            for k in range(8):
                z = z0 + 0.004 + k * 0.0034
                thread += [(z, r - 0.0010), (z + 0.0017, r + 0.0005)]
            t.append(lathe("steel", [(z0 + 0.0035, 0)] + thread + [(z0 + 0.032, 0)], at=(x, y, 0), axis="z", sides=16, closed=False))

    def hull(gap, z):
        p = []
        for k in range(30):
            d = (math.cos(2 * math.pi * k / 30), math.sin(2 * math.pi * k / 30))
            c = max(at, key=lambda q: q[0] * d[0] + q[1] * d[1])
            p.append((c[0] + d[0] * (r + gap), c[1] + d[1] * (r + gap), z))
        return p
    t.append(sweep("orange", hull(0.0010, -0.028), flat(0.0021, 0.0150, 0), up=(0, 0, 1), closed=True))
    top = r * 2.75 + r
    t += [box("steel", (0.0170, 0.0052, 0.0185), (0, top + 0.0020, -0.028), 0.0014), box("graphite", (0.0100, 0.0040, 0.0120), (0, top + 0.0052, -0.028), 0.0012)]
    for z in (0.0400, 0.0440):
        t.append(sweep("steel", hull(0.0010, z), ball(0.0015, 6), up=(0, 0, 1), closed=True))
    t += [wire("steel", curve([(0.004, top + 0.001, 0.040), (0.001, top + 0.0040, 0.042), (-0.003, top + 0.0045, 0.045), (-0.008, top + 0.0070, 0.046), (-0.012, top + 0.0100, 0.043)], 3), 0.0014, 6),
          wire("steel", curve([(-0.002, top + 0.001, 0.044), (0.001, top + 0.0045, 0.042), (0.005, top + 0.0040, 0.045), (0.009, top + 0.0060, 0.049)], 3), 0.0014, 6)]
    return rest(t), {}


def gear():
    """Gear: a cut steel wheel of eighteen teeth with a pinion on its hub, spoke holes and an orange web; lies flat, 11 cm across."""
    wheel = slab("steel", cog(18, 0.0450, 0.0555), 0.0160, bevel=0.0011, segments=1)
    cut([wheel], [lathe("orange", [(s * 0.0045, 0.0195), (s * 0.0045, 0.0375), (s * 0.0120, 0.0395), (s * 0.0120, 0.0175)], axis="x", sides=36) for s in (-1, 1)])
    cut([wheel], [rod("dark", -0.03, 0.03, 0.0068, (0, y, z), "x", sides=14) for z, y, a in around(6, 0.0285)])
    hub = lathe("steel", [(-0.0150, 0), (-0.0150, 0.0165), (-0.0140, 0.0175), (0.0100, 0.0175), (0.0100, 0)], axis="x", sides=24, closed=False)
    pinion = slab("steel", cog(10, 0.0165, 0.0245, 0.1), 0.0160, x=-0.0200, bevel=0.0010, segments=1)
    cap = lathe("steel", [(-0.0275, 0), (-0.0275, 0.0140), (-0.0300, 0.0140), (-0.0310, 0.0130), (-0.0310, 0)], axis="x", sides=24, closed=False)
    t = [wheel, hub, pinion, cap]
    cut([hub, pinion, cap], [rod("dark", -0.05, 0.03, 0.0082, (0, 0, 0), "x", sides=20)])
    cut([hub, pinion, cap], [box("dark", (0.10, 0.0040, 0.0044), (0, 0.0092, 0), 0.0003)])
    t.append(rod("bright", -0.0086, -0.0078, 0.0016, (0, 0.0425, 0.0050), "x", 0.0002, 8))           # the timing mark
    return rest(place(t, turn=(0, 0, -90))), {}


def spring():
    """Spring: a stiff coil of iron wire, closed and ground flat at both ends, an orange dab on one turn; stands 11 cm high."""
    r, big, turns, seg = 0.0052, 0.0270, 6.5, 20
    n = int(turns * seg)
    path, y = [], r
    for k in range(n + 1):
        f = k / seg
        a = 2 * math.pi * f
        path.append((big * math.cos(a), y, big * math.sin(a)))
        ease = min(1.0, max(0.0, f - 0.65) / 0.6, max(0.0, turns - 0.65 - f) / 0.6)
        y += (2.02 * r + ease * 0.0085) / seg
    t = [wire("steel", path, r, 12)]
    top = y - 2.02 * r / seg
    cut(t, [box("bright", (0.2, 0.02, 0.2), (0, -0.0100 + r * 0.80, 0), 0), box("bright", (0.2, 0.02, 0.2), (0, top + 0.0100 + r * 0.15, 0), 0)])
    t.append(wire("orange", path[int(3.05 * seg):int(3.62 * seg)], r + 0.0003, 12))
    return rest(t), {}


def cooled_tube():
    """Cooled tube: a steel tube in a white jacket, blue coolant showing in its windows, bolted flanges and two hose nipples; 20 cm long."""
    y = 0.0300
    blue = stuff("coolant", [(0.0, (0.010, 0.10, 0.26)), (0.55, (0.035, 0.30, 0.55)), (1.0, (0.35, 0.68, 0.85))], scale=70, rough=0.12, dirt=False, stretch=(1, 0.4, 1))
    jacket = tube("enamel", 0.0560, -0.0560, 0.0245, 0.0205, y, 0.0014, sides=30)
    cut([jacket], [w for a in range(4) for w in place([slab("graphite", [(z + u, v) for u, v in ((-0.0190, -0.0065), (-0.0165, -0.0095), (0.0165, -0.0095), (0.0190, -0.0065), (0.0190, 0.0065), (0.0165, 0.0095), (-0.0165, 0.0095), (-0.0190, 0.0065))], 0.0200, x=0.0265, bevel=0) for z in (-0.0265, 0.0265)], (0, y, 0), (0, 0, 45 + 90 * a))])
    t = [jacket, rod(blue, 0.0560, -0.0560, 0.0202, (0, y, 0), "z", sides=24),
         tube("steel", 0.0030, -0.0030, 0.0258, 0.0200, y, 0.0010, sides=30)]
    for s in (-1, 1):
        t += [lathe("graphite", [(s * 0.0530, 0.0130), (s * 0.0530, 0.0268), (s * 0.0545, 0.0290), (s * 0.0620, 0.0290), (s * 0.0635, 0.0275), (s * 0.0635, 0.0190), (s * 0.0735, 0.0172), (s * 0.0735, 0.0130)], at=(0, y, 0), sides=22),
              tube("orange" if s < 0 else "steel", s * 0.0745, s * 0.0800, 0.0166, 0.0135, y, 0.0009, sides=20),
              lathe("steel", [(s * 0.0600, 0.0140)] + [q for k in range(5) for q in ((s * (0.0835 + k * 0.0032), 0.0138), (s * (0.0851 + k * 0.0032), 0.0150))] + [(s * 0.1000, 0.0136), (s * 0.1000, 0.0104), (s * 0.0880, 0.0104)], at=(0, y, 0), sides=18, closed=False),
              rod("dark", s * 0.0900, s * 0.0890, 0.0106, (0, y, 0), "z", sides=16)]
        for k in range(5):
            a = k * 2 * math.pi / 5 + math.pi / 5
            t += bolt((0.0238 * math.sin(a), y + 0.0238 * math.cos(a), s * 0.0632), "z", s, 0.0031)
        t += [rod("graphite", y + 0.0220, y + 0.0310, 0.0098, (0, 0, s * 0.0460), "y", 0.0012, 6),
              lathe("copper", [(y + 0.0300, 0.0070), (y + 0.0330, 0.0070)] + [q for k in range(3) for q in ((y + 0.0340 + k * 0.0045, 0.0074), (y + 0.0378 + k * 0.0045, 0.0056))] + [(y + 0.0480, 0.0052), (y + 0.0480, 0.0034), (y + 0.0300, 0.0034)],
                    at=(0, 0, s * 0.0460), axis="y", sides=9),
              rod("dark", y + 0.0400, y + 0.0405, 0.0036, (0, 0, s * 0.0460), "y", 0.0001, 10)]
    return rest(t), {}


def lens():
    """Lens: glass ground round a violet focus crystal, in a knurled steel ring with an orange band, on its two feet; stands 12 cm high."""
    y = 0.056
    clear = glass((0.45, 0.74, 0.92), 0.17, 0.03)
    gem = stuff("gem", [(0.0, (0.10, 0.06, 0.42)), (0.6, (0.42, 0.34, 0.88)), (1.0, (0.88, 0.88, 1.0))], along=(y - 0.020, y + 0.020), scale=60, rough=0.10, mix=0.5, dirt=False, facet=0.30)
    dome = [(math.sqrt(1 - (r / 0.0435) ** 2 * 0.86), r) for r in (0.0434, 0.0340, 0.0220)]
    face = [(0.0032 + 0.0300 * (h - dome[0][0]), r) for h, r in dome] + [(0.0032 + 0.0300 * (1 - dome[0][0]), 0)]
    t = [lathe(clear, [(-x, r) for x, r in face][::-1] + face, at=(0, y, 0), axis="x", sides=36, closed=False)]
    t += [lathe(gem, [(-0.0150, 0), (-0.0135, 0.0060), (-0.0010, 0.0185), (0.0010, 0.0185), (0.0135, 0.0060), (0.0150, 0)], at=(0, y, 0), axis="x", sides=6, closed=False)]
    ring = lathe("graphite", [(-0.0090, 0.0425), (-0.0100, 0.0440), (-0.0100, 0.0500), (-0.0085, 0.0525), (0.0085, 0.0525), (0.0100, 0.0500), (0.0100, 0.0440), (0.0090, 0.0425)], at=(0, y, 0), axis="x", sides=40)
    cut([ring], [box("dark", (0.0100, 0.0030, 0.0045), (0.0025, y + 0.0528 * math.sin(a), 0.0528 * math.cos(a)), 0.0006, turn=(math.degrees(-a) + 90, 0, 0)) for a in (2 * math.pi * k / 26 for k in range(26))])
    t += [ring, lathe("steel", [(-0.0095, 0.0418), (-0.0118, 0.0432), (-0.0118, 0.0470), (-0.0095, 0.0482)], at=(0, y, 0), axis="x", sides=40),
          lathe("orange", [(-0.0082, 0.0510), (-0.0082, 0.0538), (-0.0072, 0.0546), (-0.0050, 0.0546), (-0.0040, 0.0538), (-0.0040, 0.0510)], at=(0, y, 0), axis="x", sides=40)]
    for k in range(3):      # clips that hold the glass
        a = math.pi / 2 + k * 2 * math.pi / 3
        clip = [box("steel", (0.0026, 0.0130, 0.0080), (-0.0120, 0.0432, 0), 0.0008)] + screw((-0.0133, 0.0450, 0), -1, 0.0020)
        t += place(clip, (0, y, 0), (math.degrees(a) - 90, 0, 0))
    for s in (-1, 1):
        t += [slab("graphite", [(s * 0.0150, 0.0), (s * 0.0400, 0.0), (s * 0.0420, 0.0040), (s * 0.0370, 0.0220), (s * 0.0330, 0.0230), (s * 0.0200, 0.0110)], 0.0220, bevel=0.0024)]
        t += bolt((-0.0110, 0.0090, s * 0.0305), "x", -1, 0.0034)
    t += [box("rubber", (0.0240, 0.0040, 0.0700), (0, 0.0015, 0), 0.0012)]
    return rest(t), {}


def circuit():
    """Circuit: a green polymer board with copper tracks, chips, a wound choke and a row of brass contacts; lies flat, 13 cm wide."""
    rnd = random.Random(9)
    w, d, y = 0.090, 0.120, 0.0060         # x, z, the board's top
    board = slab("board", [(-w / 2 + 0.008, 0), (-w / 2, 0.008), (-w / 2, d - 0.012), (-w / 2 + 0.006, d - 0.006), (w / 2 - 0.006, d - 0.006), (w / 2, d - 0.012), (w / 2, 0.020), (w / 2 - 0.012, 0.020), (w / 2 - 0.012, 0)], 0.0034, bevel=0.0006)
    place([board], turn=(0, 0, -90))      # its x is up now, its long side along x
    v = [p.co for p in board.data.vertices]
    place([board], (-(min(p.x for p in v) + max(p.x for p in v)) / 2, y - max(p.z for p in v), 0))
    lx, lz = d - 0.006, w                  # the board now: lx along x, lz along z
    t = [board]
    holes = [(sx * (lx / 2 - 0.0070), sz * (lz / 2 - 0.0110)) for sx in (-1, 1) for sz in (-1, 1)]
    cut([board], [rod("dark", -0.02, 0.02, 0.0024, (x, 0, z), "y", sides=14) for x, z in holes])
    t += [lathe("brass", [(y - 0.0002, 0.0025), (y - 0.0002, 0.0044), (y + 0.0005, 0.0042), (y + 0.0005, 0.0025)], at=(x, 0, z), axis="y", sides=12) for x, z in holes]

    def track(points, r=0.0011):
        return sweep("copper", [(x, y + 0.0002, z) for x, z in points], [(-r, -0.0004), (r, -0.0004), (r * 0.7, 0.0005), (-r * 0.7, 0.0005)], up=(0, 1, 0))

    def chip(x, z, w, d, h, legs, mat="graphite"):
        r = [box(mat, (w, h, d), (x, y + 0.0010 + h / 2, z), 0.0009), rod("enamel", y + 0.0010 + h, y + 0.0013 + h, 0.0012, (x - w * 0.36, 0, z - d * 0.32), "y", 0.0001, 8)]
        for s in (-1, 1):
            for k in range(legs):
                r.append(box("bright", (0.0016, 0.0022, 0.0044), (x + (k - (legs - 1) / 2) * w * 0.86 / max(legs - 1, 1), y + 0.0010, z + s * (d / 2 + 0.0010)), 0))
        return r
    t += chip(-0.004, -0.004, 0.0330, 0.0290, 0.0060, 7) + [box("enamel", (0.0220, 0.0010, 0.0180), (-0.004, y + 0.0072, -0.004), 0.0004), box("orange", (0.0220, 0.0004, 0.0036), (-0.004, y + 0.0078, 0.0010), 0.0001)]
    t += chip(-0.040, 0.0220, 0.0140, 0.0110, 0.0034, 4) + chip(-0.040, -0.004, 0.0140, 0.0110, 0.0034, 4) + chip(0.012, 0.0310, 0.0190, 0.0090, 0.0034, 5)
    for x, z in ((0.030, -0.028), (0.0425, -0.022), (0.030, -0.0145)):                   # tall capacitors
        t += [rod("steel", y, y + 0.0160, 0.0054, (x, 0, z), "y", 0.0010, 14), rod("graphite", y - 0.0003, y + 0.0120, 0.0058, (x, 0, z), "y", 0.0004, 14)]
    choke = [hoop("graphite", 0.0075, 0.0030, (0, 0, 0), "y", 16, 6)]
    for z, x, a in around(12, 0.0075):
        choke += place([hoop("copper", 0.0040, 0.0011, axis="z", seg=7, sides=4)], (x, 0, z), (0, math.degrees(a), 0))
    t += place(choke, (0.038, y + 0.0050, 0.0080))
    for i in range(6):                                                                   # small ones: resistors
        x, z = -0.048 + i * 0.0075, -0.0290
        t += [box("enamel", (0.0030, 0.0020, 0.0062), (x, y + 0.0011, z), 0), box("dark", (0.0032, 0.0021, 0.0030), (x, y + 0.0012, z), 0)]
    for k in range(9):                                                                   # the contacts on the long side
        t.append(box("brass", (0.0062, 0.0040, 0.0100), (-0.0300 + k * 0.0086, y - 0.0016, -lz / 2 + 0.0052), 0.0004))
    for k in range(5):                                                                   # tracks, 45 degree corners
        x = -0.0156 + k * 0.0048
        t.append(track([(x, 0.0110), (x, 0.0170 + k * 0.0012), (x + 0.006, 0.0230 + k * 0.0012), (x + 0.006 + 0.006, 0.0230 + k * 0.0012)] if k > 2 else [(x, 0.0110), (x, 0.0220 - k * 0.0025), (x - 0.0040, 0.0260 - k * 0.0025), (-0.0330, 0.0260 - k * 0.0025)], 0.0009))
        t.append(track([(x, -0.0190), (x, -0.0300 - k * 0.0002), (x + 0.0030, -0.0330), (x + 0.0030, -0.0350)], 0.0009))
    t += [track([(0.0125, -0.008 + k * 0.0045), (0.0200, -0.008 + k * 0.0045), (0.0250, -0.0130 + k * 0.0045), (0.0300, -0.0130 + k * 0.0045)], 0.0009) for k in range(3)]
    t += [track([(-0.0205, -0.010 + k * 0.0040), (-0.0330, -0.010 + k * 0.0040)], 0.0009) for k in range(4)]
    t += [track([(-0.052, 0.0360), (0.030, 0.0385), (0.050, 0.0240), (0.050, 0.0120), (0.046, 0.0080)], 0.0014), track([(0.036, -0.0330), (0.052, -0.0280), (0.052, 0.0040)], 0.0014)]
    return rest(t), {}


def powercell():
    """Power cell: cell powder sealed in a copper can with one steel terminal, a white jacket with a lit charge gauge and an orange band, a black foot; stands 13 cm high."""
    t = [lathe("copper", [(0.0040, 0), (0.0040, 0.0285), (0.0900, 0.0285), (0.0910, 0.0268), (0.0935, 0.0268), (0.0945, 0.0285), (0.1060, 0.0285), (0.1100, 0.0262), (0.1100, 0.0210), (0.1080, 0.0195), (0.1080, 0)], axis="y", sides=32, closed=False),
         lathe("graphite", [(0, 0), (0, 0.0285), (0.0020, 0.0308), (0.0150, 0.0308), (0.0165, 0.0290), (0.0165, 0)], axis="y", sides=32, closed=False),
         lathe("orange", [(0.0800, 0.0280), (0.0800, 0.0312), (0.0812, 0.0320), (0.0868, 0.0320), (0.0880, 0.0312), (0.0880, 0.0280)], axis="y", sides=32),
         lathe("rubber", [(0.1070, 0.0160), (0.1105, 0.0160), (0.1120, 0.0145), (0.1120, 0)], axis="y", sides=24, closed=False),
         lathe("bright", [(0.1110, 0.0100), (0.1195, 0.0100), (0.1215, 0.0082), (0.1215, 0)], axis="y", sides=20, closed=False)]
    jacket = lathe("enamel", [(0.0180, 0.0280), (0.0180, 0.0298), (0.0192, 0.0310), (0.0772, 0.0310), (0.0785, 0.0298), (0.0785, 0.0280)], axis="y", sides=32)
    a0 = math.radians(218)         # the gauge looks where the icon's camera is
    front = lambda o, more=0.0: place(o, turn=(0, -math.degrees(a0 + more), 0))
    cut([jacket], front([box("dark", (0.0100, 0.0480, 0.0190), (0.0312, 0.0480, 0), 0.0030)]))
    t.append(jacket)
    t += front([box("dark", (0.0030, 0.0480, 0.0190), (0.0277, 0.0480, 0), 0)] + [box("cyan" if k < 4 else "graphite", (0.0024, 0.0072, 0.0130), (0.0290, 0.0288 + k * 0.0096, 0), 0.0008) for k in range(5)])
    for more in (0.95, -0.95, math.pi):      # ribs pressed in the jacket, and a plus sign over the band
        t += front([box("graphite", (0.0030, 0.0460, 0.0070), (0.0306, 0.0480, 0), 0.0012)] + [w for y in (0.0310, 0.0650) for w in bolt((0.0320, y, 0), "x", 1, 0.0020)], more)
    t += front([box("bright", (0.0020, 0.0024, 0.0085), (0.0284, 0.1000, 0), 0.0004), box("bright", (0.0020, 0.0085, 0.0024), (0.0284, 0.1000, 0), 0.0004)])
    return rest(t), {}


def casing():
    """Casing: one half of a moulded white shell, open: ribs, screw posts and an orange seal, sorted parts lying in it; 15 cm long."""
    outline = [(-0.074, 0.030), (-0.062, 0.043), (0.034, 0.043), (0.048, 0.034), (0.074, 0.034), (0.080, 0.026), (0.080, -0.012), (0.070, -0.022), (0.052, -0.022), (0.044, -0.030), (0.036, -0.046), (-0.004, -0.046), (-0.014, -0.030), (-0.024, -0.022), (-0.062, -0.022), (-0.074, -0.010)]

    def inset(d):
        r, n = [], len(outline)
        for i in range(n):
            p, q, s = (Vector(outline[(i + k) % n]) for k in (-1, 0, 1))
            u, v = (q - p).normalized(), (s - q).normalized()
            m = (Vector((u.y, -u.x)) + Vector((v.y, -v.x)))
            m = m / max(m.length_squared / 2, 1e-6)
            r.append(tuple(q + m * d))
        return r
    shell = slab("enamel", outline, 0.0360, bevel=0.0045, segments=2)
    lip = cut([shell], [slab("graphite", inset(0.0050), 0.0360, x=-0.0070, bevel=0.0020)])
    t = lip
    ring = inset(0.0026)
    t.append(sweep("orange", [(-0.0182, y, z) for z, y in ring], flat(0.0022, 0.0022), up=(1, 0, 0), closed=True))
    floor = 0.0110
    for z, y in ((-0.062, 0.031), (0.040, 0.026), (0.068, -0.010), (-0.062, -0.011), (0.028, -0.036), (0.004, -0.036)):
        t += [lathe("graphite", [(floor + 0.001, 0), (floor + 0.001, 0.0062), (-0.0120, 0.0052), (-0.0130, 0.0044), (-0.0130, 0.0)], at=(0, y, z), axis="x", sides=12, closed=False),
              lathe("brass", [(-0.0128, 0.0036), (-0.0140, 0.0034), (-0.0140, 0.0018), (-0.0125, 0.0018)], at=(0, y, z), axis="x", sides=10), rod("dark", -0.0128, -0.0132, 0.0019, (0, y, z), "x", 0.0001, 10)]
    for z in (-0.036, -0.022, -0.008):
        t.append(box("graphite", (0.0120, 0.0560, 0.0024), (0.0055, 0.0100, z), 0.0006))
    t.append(box("graphite", (0.0120, 0.0024, 0.0560), (0.0055, 0.0000, 0.046), 0.0006))
    # the parts it is moulded over: a gear, a spring, a contact block
    wheel = slab("steel", cog(12, 0.0135, 0.0180), 0.0070, x=0, bevel=0.0007)
    cut([wheel], [rod("dark", -0.02, 0.02, 0.0045, (0, 0, 0), "x", sides=16)])
    t += place([wheel, lathe("brass", [(-0.0060, 0.0040), (-0.0060, 0.0072), (0.0100, 0.0072), (0.0100, 0.0040)], axis="x", sides=18), rod("steel", -0.0085, 0.0100, 0.0040, (0, 0, 0), "x", 0.0010, 14)], (-0.0030, 0.0160, 0.0200))
    coil = [(-0.0010 + 0.0064 * math.cos(a), -0.0085 * 0 + 0.0064 * math.sin(a), -0.0400 + a / (2 * math.pi) * 0.0056) for a in (2 * math.pi * k / 10 for k in range(66))]
    t += place([wire("bright", coil, 0.0015, 5), rod("steel", -0.047, 0.002, 0.0030, (-0.0010, 0, 0), "z", 0.0006, 8)], (-0.0010, 0.0120, -0.0085))
    t += [box("copper", (0.0110, 0.0120, 0.0160), (0.0010, 0.0160, 0.0620), 0.0014), box("graphite", (0.0140, 0.0080, 0.0100), (-0.0010, 0.0160, 0.0620), 0.0012)]
    return rest(place(t, turn=(0, 0, -90))), {}


def strap():
    """Strap: a rolled strip of cut leather, stitched along both edges, punched, with a steel buckle and an orange keeper; 12 cm wide."""
    w, thick = 0.0300, 0.0034
    path = []
    a, r = 0.0, 0.0110
    while r < 0.0365:
        path.append((r * math.cos(a), 0, r * math.sin(a)))
        r += (thick + 0.0007) / 20
        a += 2 * math.pi / 20
    p, q = Vector(path[-1]), Vector(path[-2])
    way = (p - q).normalized()
    out = way.cross(Vector((0, 1, 0)))
    if out.dot(p) < 0:
        out = -out
    tail = [p + way * d + out * h for d, h in ((0.012, -0.0005), (0.024, 0.0030), (0.038, 0.0080), (0.052, 0.0110), (0.064, 0.0115))]
    line = [Vector(v) for v in path[:-1]] + curve([path[-2], p] + tail, 4)[4:]
    t = [sweep("leather", line, flat(w, thick, 0.0006), up=[tuple(v) for v in normals(line)])]
    n = normals(line)
    # stitches on the outer turn and the tail
    step, run, last = 0.0070, 0.0, len(line) - 1
    start = len(path) - 21
    for i in range(start, last):
        u, v = line[i], line[i + 1]
        d = (v - u).normalized()
        while run < (v - u).length:
            m = u + d * run + n[i] * (thick / 2 + 0.0002)
            for s in (-1, 1):
                k = m + Vector((0, s * (w / 2 - 0.0036), 0))
                t.append(loft("suede", [[k + d * e + Vector((0, y, 0)) + n[i] * h for y, h in ((-0.0007, 0), (0.0007, 0), (0, 0.0007))] for e in (-0.0019, 0.0019)]))
            run += step
        run -= (v - u).length
    # the buckle at the free end
    end, d = line[-1], (line[-1] - line[-3]).normalized()
    yaw = math.degrees(math.atan2(-d.x, -d.z))                 # local -Z to d
    frame = [(-0.0205, -0.004), (0.0205, -0.004), (0.0225, -0.008), (0.0225, -0.026), (0.0190, -0.031), (-0.0190, -0.031), (-0.0225, -0.026), (-0.0225, -0.008)]
    buckle = [sweep("steel", [(0, y, z) for y, z in frame], flat(0.0046, 0.0046, 0.0012), up=(1, 0, 0), closed=True),
              rod("steel", -0.0215, 0.0215, 0.0020, (0, 0, -0.0060), "y", 0.0004, 10),
              sweep("bright", curve([(0.0000, 0, -0.0060), (0.0040, 0, -0.0120), (0.0048, 0, -0.0220), (0.0030, 0, -0.0325)], 4), flat(0.0036, 0.0024), up=(1, 0, 0)),
              box("leather", (0.0078, w * 0.96, 0.0200), (0, 0, 0.0030), 0.0014)]
    buckle += [w_ for y in (-0.0080, 0.0080) for s in (-1, 1) for w_ in [rod("steel", s * 0.0036, s * 0.0052, 0.0028, (0, y, 0.0060), "x", 0.0007, 10)]]
    t += place(buckle, tuple(end), (0, yaw, 0))
    i = last - 8
    d = (line[i + 1] - line[i - 1]).normalized()
    keeper = box("orange", (0.0082, w + 0.0050, 0.0100), (0, 0, 0), 0.0016)
    cut([keeper], [box("orange", (0.0046, w + 0.0008, 0.03), (0, 0, 0), 0.0003)])
    t += place([keeper], tuple(line[i]), (0, math.degrees(math.atan2(-d.x, -d.z)), 0))
    return rest(t), {}


def normals(line):
    """The outward side of a level line that winds round the origin."""
    r = []
    for i in range(len(line)):
        d = line[min(i + 1, len(line) - 1)] - line[max(i - 1, 0)]
        n = d.cross(Vector((0, 1, 0))).normalized()
        r.append(n if not r and n.dot(line[i]) > 0 or r and n.dot(r[-1]) > 0 else -n)
    return r


def weave():
    """Fabric weave: leather bands and polymer thread woven one over the other, the cloth half rolled up, its end frayed, an orange tie; 14 cm wide."""
    # one repeat of the weave as a picture: two bands by two, colour and height
    n, band = 128, 0.0125
    u, v = np.meshgrid((np.arange(n * 2) + 0.5) / n, (np.arange(n * 2) + 0.5) / n)
    over = (np.floor(u) + np.floor(v)) % 2 == 0                # the leather is on top
    fu, fv = u % 1 - 0.5, v % 1 - 0.5
    a, c = np.where(over, fu, fv), np.where(over, fv, fu)       # across the upper band, along it
    high = np.cos(math.pi * c * 0.92) * (1 - np.abs(2 * a) ** 6) * 0.8
    lines = np.where(over, 0.5, 0.5 + 0.5 * np.sin(fv * 2 * math.pi * 6))
    high += np.where(over, 0, lines * 0.16)
    shade = (0.35 + 0.65 * np.clip(high * 1.5, 0, 1)) * np.where(over, 1.0, 0.72 + 0.28 * lines)
    rgb = np.where(over[..., None], np.array((0.215, 0.090, 0.034)), np.array((0.43, 0.45, 0.45))) * shade[..., None]
    img = bpy.data.images.new("weave", n * 2, n * 2, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(np.concatenate([rgb, high[..., None]], axis=2).astype(np.float32).ravel())
    m = bpy.data.materials.new("cloth")
    m.use_nodes = True
    t_, p = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    at, tex, colour, orm, bump = (t_.nodes.new("ShaderNode" + k) for k in ("Attribute", "TexImage", "VectorMath", "CombineColor", "Bump"))
    at.attribute_name, tex.image, colour.operation, colour.name, orm.name = "cloth", img, "SCALE", "colour", "orm"
    ao = t_.nodes.new("ShaderNodeAmbientOcclusion")
    ao.only_local, ao.inputs["Distance"].default_value = True, 0.012
    for i, x in enumerate((1.0, 0.68, 0.0)):
        orm.inputs[i].default_value = x
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 1.0, 0.0016
    for x, y in ((at.outputs["Vector"], tex.inputs["Vector"]), (tex.outputs["Color"], colour.inputs[0]), (ao.outputs["AO"], colour.inputs["Scale"]), (tex.outputs["Alpha"], bump.inputs["Height"]), (bump.outputs[0], p.inputs["Normal"])):
        t_.links.new(x, y)

    # the cloth's middle line, (z, y): flat with a soft wave, then rolled
    line = [Vector((0.075 - 0.0042 * k, 0.0022 + 0.0030 * (1 - math.cos(k * 0.52)) * (1 - k / 26))) for k in range(26)]
    big, a = 0.0235, 0.0
    foot = Vector((line[-1].x - 0.003, 0.0022))
    while a < 5.1 * math.pi:
        r = big - 0.0046 * a / (2 * math.pi)
        line.append(foot + Vector((-r * math.sin(a), big - r * math.cos(a))))
        a += math.pi / 11
    run = [0.0]
    for i in range(1, len(line)):
        run.append(run[-1] + (line[i] - line[i - 1]).length)
    half, thick, cols = 0.0500, 0.0036, 6
    bm = bmesh.new()
    tag = bm.verts.layers.float_vector.new("cloth")
    skins = {}
    for i, q in enumerate(line):
        d = (line[min(i + 1, len(line) - 1)] - line[max(i - 1, 0)]).normalized()
        up = Vector((d.y, -d.x))
        for s in (-1, 1):
            for k in range(cols + 1):
                x = (k / cols * 2 - 1) * half
                at_ = q + up * s * thick / 2 * (0.55 if k in (0, cols) else 1.0)
                w = bm.verts.new(b((x, at_.y, at_.x)))
                w[tag] = (x / (2 * band), run[i] / (2 * band) + (0.5 if s < 0 else 0.0), 0)
                skins[i, s, k] = w
    for i in range(len(line) - 1):
        for k in range(cols):
            for s in (-1, 1):
                bm.faces.new([skins[c] for c in ((i, s, k), (i + 1, s, k), (i + 1, s, k + 1), (i, s, k + 1))])
        for k in (0, cols):
            bm.faces.new([skins[c] for c in ((i, -1, k), (i + 1, -1, k), (i + 1, 1, k), (i, 1, k))])
    for i in (0, len(line) - 1):
        for k in range(cols):
            bm.faces.new([skins[c] for c in ((i, -1, k), (i, -1, k + 1), (i, 1, k + 1), (i, 1, k))])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("cloth")
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("cloth", me)
    bpy.context.collection.objects.link(o)
    bi.activate(o)
    t = [finish("cloth", "cloth")]
    rnd = random.Random(5)
    for k in range(26):         # the frayed end
        x = -half + 0.0025 + k * (2 * half - 0.005) / 25
        long_, bend = rnd.uniform(0.006, 0.014), rnd.uniform(-0.003, 0.003)
        lead = (k // 3) % 2
        t.append(wire("suede" if lead else "thread", [(x, 0.0022, 0.0740), (x + bend * 0.3, 0.0022 + rnd.uniform(0, 0.001), 0.0750 + long_ * 0.5), (x + bend, 0.0012, 0.0750 + long_)], 0.0012, 4))
    ring = [(0.0, foot.y + big - q * math.cos(c), foot.x - q * math.sin(c)) for c, q in ((c, big + 0.0032 - 0.0046 * c / (2 * math.pi)) for c in (2 * math.pi * (k + 0.5) / 24 for k in range(24)))]
    for x in (-0.030, 0.030):
        t += place([sweep("orange", ring, flat(0.0022, 0.0090, 0), up=(1, 0, 0), closed=True), box("steel", (0.0120, 0.0110, 0.0030), (0, big * 1.72, foot.x + big * 0.74), 0.0008, turn=(43, 0, 0))], (x, 0, 0))
    return rest(t), {}


ITEMS = {"mat.wiring": wiring, "mat.blade": blade, "mat.core": core, "mat.focus": focus, "mat.rod": rods, "mat.gear": gear, "mat.spring": spring,
         "mat.tube": cooled_tube, "mat.lens": lens, "mat.circuit": circuit, "mat.powercell": powercell, "mat.casing": casing, "mat.strap": strap, "mat.weave": weave}

if __name__ == "__main__":
    build(ITEMS, __file__, 512, margin=0.009, views=VIEWS)
