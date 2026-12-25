"""The crafting components in the neutral look (docs/visual/ITEM_SET.md), built from parts.py, painted and baked, no source file.

ICON_VIEW="128 24" art/tools/items.sh components props prop.component.motor ...

They lie on the fabricator's tray, long side across it (X). The front is the model's -Z:
the client turns every model half round (Frame.ModelFlip), so it looks at the operator.
Each is drawn in the parts kit's frame: z runs to the operator's right, +y is up,
the front is -x; `lay` turns it, scales it and sets its base on the origin. The
gun parts repeat the shapes of guns.py, so they belong to the rifle; the vehicle
parts those of the neutral buggy and shuttle.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake_item as bi  # noqa: E402
import guns  # noqa: E402  (its import also sets the chips to gather in patches)
import parts  # noqa: E402
from guns import both  # noqa: E402
from parts import b, box, build, cut, lathe, paint, rod, screw, slab, tube  # noqa: E402

parts.PAINTS.update({     # the bright metals keep some colour of their own: a full metal is black where nothing reflects
    "alloy": ((0.27, 0.275, 0.28), (0.55, 0.55, 0.55), 0.60, 0.42, 0.30, 700, 0.04),
    "honed": ((0.52, 0.53, 0.54), (0.70, 0.70, 0.70), 0.60, 0.28, 0.20, 700, 0.02),
    "ground": ((0.80, 0.81, 0.82), (0.88, 0.88, 0.88), 0.20, 0.30, 0.24, 700, 0.02),
    "copper": ((0.42, 0.15, 0.055), (0.62, 0.30, 0.16), 0.60, 0.36, 0.28, 700, 0.03),
    "brass": ((0.36, 0.25, 0.085), (0.62, 0.48, 0.22), 0.60, 0.34, 0.26, 700, 0.03),
    "glass": ((0.008, 0.040, 0.062), (0.03, 0.09, 0.12), 0.1, 0.07, 0.16, 900, 0.0),
    "board": ((0.010, 0.070, 0.052), (0.05, 0.12, 0.09), 0.0, 0.42, 0.40, 900, 0.0),
    "strap": ((0.225, 0.190, 0.130), (0.30, 0.26, 0.19), 0.0, 0.88, 0.85, 420, 0.9),
    "web": ((0.050, 0.053, 0.058), (0.10, 0.105, 0.11), 0.0, 0.88, 0.85, 420, 0.9),
})


# ---- shapes the kit does not have ----------------------------------------------

def move(objs, m):
    """Turn or move parts by a matrix in Blender's frame."""
    for o in objs:
        o.data.transform(m)
    return objs


def about(axis, degrees, at=(0, 0, 0)):
    """A turn about the kit's x, y or z through a point."""
    d = {"x": (1, 0, 0), "y": (0, 0, 1), "z": (0, -1, 0)}[axis]
    return Matrix.Translation(b(at)) @ Matrix.Rotation(math.radians(degrees), 4, d) @ Matrix.Translation(-b(at))


def lay(objs, scale=1.0):
    """Onto the tray: z becomes -X, the front (-x) looks to -Z, the base stands on the origin. Whatever is not in the list goes."""
    for o in [o for o in bpy.data.objects if o not in objs]:
        bpy.data.objects.remove(o)
    move(objs, Matrix.Scale(scale, 4) @ Matrix.Rotation(math.radians(-90), 4, "Z"))
    pts = [v.co for o in objs for v in o.data.vertices]
    lo, hi = [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]
    return move(objs, Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))), {}


def mesh(mat, name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    bi.activate(o)
    return parts.finish(name, mat)


def curve(pts, n=6, closed=False):
    """A smooth line through the points, n steps from each to the next."""
    p = [Vector(q) for q in pts]
    out, last = [], len(p) if closed else len(p) - 1
    for i in range(last):
        a, c, d, e = (p[(i + k) % len(p)] if closed else p[min(max(i + k, 0), len(p) - 1)] for k in (-1, 0, 1, 2))
        for k in range(n):
            t = k / n
            out.append(0.5 * (2 * c + (d - a) * t + (2 * a - 5 * c + 4 * d - e) * t * t + (3 * c - a - 3 * d + e) * t ** 3))
    return out if closed else out + [p[-1]]


def sweep(mat, path, section, side, closed=False, ends=None):
    """A section of (across, out) points carried along a path; `side` is the direction `across` keeps to.
    `ends` = another paint for the two ends. Leaves (length, girth) on the points for `cloth`."""
    n, m, side = len(path), len(section), Vector(side)
    verts, faces = [], []
    for i, p in enumerate(path):
        q0 = path[(i - 1) % n] if closed or i else p
        q1 = path[(i + 1) % n] if closed or i < n - 1 else p
        t = (q1 - q0).normalized()
        s = (side - t * side.dot(t)).normalized()
        o = t.cross(s)
        verts += [b(p + s * u + o * v) for u, v in section]
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        faces += [(i * m + k, i * m + (k + 1) % m, j * m + (k + 1) % m, j * m + k) for k in range(m)]
    if not closed:
        faces += [tuple(range(m)), tuple(range((n - 1) * m, n * m))]
    o = mesh(mat, "sweep", verts, faces)
    run = [0.0]
    for p, q in zip(path, path[1:]):
        run.append(run[-1] + (q - p).length)
    girth = [0.0]
    for p, q in zip(section, section[1:]):
        girth.append(girth[-1] + math.dist(p, q))
    at = o.data.attributes.new("cloth", "FLOAT_VECTOR", "POINT").data
    for i in range(n):
        for k in range(m):
            at[i * m + k].vector = (run[i], girth[k], 0)
    if ends:
        o.data.materials.append(paint(ends))
        for f in list(o.data.polygons)[-2:]:
            f.material_index = 1
    return o


def ring(r, sides=8):
    return [(r * math.cos(2 * math.pi * k / sides), r * math.sin(2 * math.pi * k / sides)) for k in range(sides)]


def flat(w, t, c=0.0012):
    """A strap's section, its corners cut."""
    w, t = w / 2, t / 2
    return [(-w, -t + c), (-w + c, -t), (w - c, -t), (w, -t + c), (w, t - c), (w - c, t), (-w + c, t), (-w, t - c)]


def pipe(mat, pts, r, side=(1, 0, 0), sides=8, n=5, closed=False):
    return sweep(mat, curve(pts, n, closed) if n > 1 else [Vector(p) for p in pts], ring(r, sides), side, closed)


def spring(mat, at, axis, length, r, wire, turns, sides=5, steps=10):
    """A coil spring from `at` along `axis` (a direction)."""
    ax = Vector(axis).normalized()
    u = ax.orthogonal().normalized()
    v = ax.cross(u)
    n = turns * steps
    path = [Vector(at) + ax * length * k / n + (u * math.cos(2 * math.pi * k / steps) + v * math.sin(2 * math.pi * k / steps)) * r for k in range(n + 1)]
    return sweep(mat, path, ring(wire, sides), ax)


def along(mat, outline, z0, z1, bevel=0.0015, segments=0):
    """A bar whose section is (x, y) points, from z0 to z1."""
    o = slab(mat, outline, abs(z1 - z0), x=0, bevel=bevel, segments=segments)
    return move([o], Matrix.Translation(b((0, 0, (z0 + z1) / 2))) @ about("y", 90))[0]


def bend(objs, r, step=0.016):
    """Wrap parts round a standing cylinder of radius r behind them, their middle foremost."""
    for o in objs:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        ys = [v.co.y for v in bm.verts]
        k = math.ceil(min(ys) / step)
        while k * step < max(ys):
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, k * step, 0), plane_no=(0, 1, 0), dist=1e-5)
            k += 1
        for v in bm.verts:
            a, q = v.co.y / r, r - v.co.x
            v.co.x, v.co.y = r - q * math.cos(a), q * math.sin(a)
        bm.to_mesh(o.data)
        bm.free()
    return objs


def gear(mat, at, r, teeth, width, hole=0.0, spokes=0, bevel=0.0, spin=0.0):
    """A toothed wheel about an x axis: r is the pitch radius; `spokes` cuts windows in its web."""
    m = 2 * r / teeth
    pts = []
    for k in range(teeth):
        a = 2 * math.pi * (k + spin) / teeth
        pts += [(q, a + d * 2 * math.pi / teeth) for q, d in ((r - m * 1.1, -0.30), (r + m * 0.9, -0.14), (r + m * 0.9, 0.14), (r - m * 1.1, 0.30))]
    o = slab(mat, [(at[2] + q * math.sin(a), at[1] + q * math.cos(a)) for q, a in pts], width, x=at[0], bevel=bevel)
    cuts = []
    if hole:
        cuts.append(rod("dark", at[0] - 1, at[0] + 1, hole, (0, at[1], at[2]), "x", sides=16))
    for k in range(spokes):
        a0, a1 = (2 * math.pi * (k + s) / spokes for s in (0.13, 0.87))
        i, u = r * 0.36, r - m * 2.3
        w = [(u, a0 + (a1 - a0) * t / 4) for t in range(5)] + [(i, a1 - (a1 - a0) * 0.12), (i, a0 + (a1 - a0) * 0.12)]
        cuts.append(slab("dark", [(at[2] + q * math.sin(a), at[1] + q * math.cos(a)) for q, a in w], 1, bevel=0.0))
    return cut([o], cuts)[0]


def bolt(at, side, r=0.004, h=0.003, mat="steel", axis="x"):
    """A hexagon head standing on a face."""
    return rod(mat, -side * 0.001, side * h, r, at, axis, 0.0007, 6)


def cloth(name, colour, quilt=0.0):
    """A woven paint; `quilt` = the size of its stitched diamonds. For a `sweep`, it follows the cloth."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t, p = m.node_tree, m.node_tree.nodes["Principled BSDF"]

    def math_(op, *args):
        n = t.nodes.new("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate(args):
            if hasattr(v, "is_output"):
                t.links.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[0]
    at = t.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    sep, on = t.nodes.new("ShaderNodeSeparateXYZ"), t.nodes.new("ShaderNodeAttribute")
    on.attribute_name = "cloth"
    t.links.new(on.outputs["Vector"], sep.inputs[0])
    u, v = sep.outputs["X"], sep.outputs["Y"]
    wave = lambda c, period: math_("ABSOLUTE", math_("SINE", math_("MULTIPLY", c, math.pi / period)))
    noise = t.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 35, 5
    t.links.new(at, noise.inputs["Vector"])
    weave = math_("MULTIPLY", wave(u, 0.0032), wave(v, 0.0032))
    height, seam = math_("MULTIPLY", weave, 0.0005), 1.0
    if quilt:
        d = math_("MULTIPLY", wave(math_("ADD", u, v), quilt), wave(math_("SUBTRACT", u, v), quilt))
        height = math_("ADD", height, math_("MULTIPLY", math_("POWER", d, 0.45), 0.0075))
        seam = math_("ADD", 0.45, math_("MULTIPLY", 0.55, math_("MINIMUM", 1.0, math_("MULTIPLY", d, 5.0))))
    ao = t.nodes.new("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value, ao.samples, ao.only_local = 0.02, 16, True
    shade = math_("MULTIPLY", math_("MULTIPLY", math_("ADD", 0.70, math_("MULTIPLY", 0.30, weave)), seam),
                  math_("MULTIPLY", math_("ADD", 0.30, math_("MULTIPLY", ao.outputs["AO"], 0.70)), math_("ADD", 0.70, math_("MULTIPLY", noise.outputs["Fac"], 0.60))))
    c = t.nodes.new("ShaderNodeVectorMath")
    c.operation, c.name = "SCALE", "colour"
    c.inputs[0].default_value = colour
    t.links.new(shade, c.inputs["Scale"])
    orm = t.nodes.new("ShaderNodeCombineColor")
    orm.name = "orm"
    t.links.new(ao.outputs["AO"], orm.inputs[0])
    orm.inputs[1].default_value = 0.92
    bump = t.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 1.0
    t.links.new(height, bump.inputs["Height"])
    t.links.new(bump.outputs[0], p.inputs["Normal"])


# ---- the gun's parts --------------------------------------------------------------

def receiver():
    """The body of a gun, stripped: the rifle's white shells on graphite, its rail and trigger, an open bolt, an orange band where the barrel screws in. 394 mm long on the tray, base at the origin."""
    t = guns.trigger() + guns.rail(-0.150, 0.010, 0.2025)
    upper = slab("graphite", [(-0.186, 0.140), (-0.186, 0.190), (-0.176, 0.1955), (0.052, 0.1955), (0.094, 0.182), (0.100, 0.172), (0.100, 0.136), (0.080, 0.128), (-0.060, 0.128)], 0.0385, bevel=0.0030)
    lower = slab("graphite", [(-0.170, 0.150), (-0.170, 0.084), (-0.164, 0.076), (-0.080, 0.076), (-0.070, 0.108), (0.040, 0.110), (0.066, 0.118), (0.096, 0.132), (0.096, 0.150)], 0.0360, bevel=0.0028)
    cut([lower], [box("dark", (0.0260, 0.10, 0.0640), (0, 0.070, -0.124), 0.0020)])          # the magazine well, open
    port = [(-0.112, 0.1580), (-0.106, 0.1800), (-0.044, 0.1800), (-0.038, 0.1720), (-0.038, 0.1580)]
    cut([upper], [slab("dark", port, 0.0170, x=s * 0.0190, bevel=0.0012) for s in (-1, 1)])
    t += [upper, lower]
    t += [rod("steel", -0.108, -0.041, 0.0100, (0, 0.1690, 0), "z", 0.0010, 14), box("honed", (0.0225, 0.0060, 0.0200), (0, 0.1690, -0.0540), 0.0010)]

    def side(s):
        shell = slab("enamel", [(-0.183, 0.150), (-0.183, 0.183), (-0.174, 0.1905), (0.030, 0.1905), (0.044, 0.182), (0.068, 0.180), (0.076, 0.170), (0.070, 0.158), (-0.050, 0.148), (-0.066, 0.142), (-0.170, 0.142)], 0.0060, x=s * 0.0200, bevel=0.0018)
        cut([shell], [slab("dark", [(-0.117, 0.1530), (-0.110, 0.1845), (-0.042, 0.1845), (-0.033, 0.1740), (-0.033, 0.1530)], 0.05, x=s * 0.0200, bevel=0.0010),
                      slab("dark", [(-0.006, 0.1640), (-0.001, 0.1770), (0.005, 0.1770), (0.000, 0.1640)], 0.0050, x=s * 0.0235, bevel=0.0006),
                      slab("dark", [(0.008, 0.1640), (0.013, 0.1770), (0.019, 0.1770), (0.014, 0.1640)], 0.0050, x=s * 0.0235, bevel=0.0006)])
        plate = slab("enamel", [(-0.166, 0.088), (-0.166, 0.134), (-0.078, 0.134), (-0.072, 0.118), (-0.084, 0.082), (-0.160, 0.082)], 0.0050, x=s * 0.0190, bevel=0.0016)
        cut([plate], [slab("dark", [(-0.148 + k * 0.014, 0.0960), (-0.140 + k * 0.014, 0.1210), (-0.134 + k * 0.014, 0.1210), (-0.142 + k * 0.014, 0.0960)], 0.0060, x=s * 0.0215, bevel=0.0010) for k in range(2)])
        r = [shell, plate, rod("steel", s * 0.0170, s * 0.0215, 0.0075, (0, 0.1370, -0.0020), "x", 0.0010, 14),
             slab("steel", [(-0.0050, 0.1395), (-0.0045, 0.1345), (0.0200, 0.1330), (0.0200, 0.1380)], 0.0030, x=s * 0.0222, bevel=0.0010),
             rod("steel", s * 0.0170, s * 0.0205, 0.0048, (0, 0.1440, 0.0820), "x", 0.0008, 12)]
        for z, y in ((-0.1740, 0.1580), (0.0590, 0.1690)):
            r += screw((s * 0.0230, y, z), s, 0.0028)[:1]
        for z, y in ((-0.1580, 0.1270), (-0.0860, 0.0900)):
            r += screw((s * 0.0215, y, z), s, 0.0026)[:1]
        return r
    t += both(side)
    t += [slab("orange", [(-0.2000, 0.1240), (-0.2000, 0.1890), (-0.1960, 0.1960), (-0.1870, 0.1960), (-0.1830, 0.1890), (-0.1830, 0.1240), (-0.1870, 0.1200), (-0.1960, 0.1200)], 0.0440, bevel=0.0040)]
    t += both(lambda s: screw((s * 0.0220, 0.1840, -0.1915), s, 0.0030)[:1] + screw((s * 0.0220, 0.1310, -0.1915), s, 0.0030)[:1])
    t += [tube("steel", -0.198, -0.212, 0.0195, 0.0125, guns.BORE, 0.0014, sides=20), tube("steel", 0.098, 0.108, 0.0150, 0.0100, guns.BORE, 0.0010, sides=16), rod("dark", 0.099, 0.1010, 0.0105, (0, guns.BORE, 0), "z", sides=16), rod("dark", -0.199, -0.2010, 0.0130, (0, guns.BORE, 0), "z", sides=16)]
    return lay(t, 0.394 / 0.320)


def barrel():
    """A cooled gun barrel: fluted steel in a white slotted sleeve, an orange gas ring, the rifle's notched muzzle, a lugged breech with its nut. 445 mm long, base at the origin."""
    y = guns.BORE
    nut = lathe("graphite", [(0.166, 0.031), (0.163, 0.036), (0.135, 0.036), (0.132, 0.031), (0.132, 0.018), (0.166, 0.018)], at=(0, y, 0), sides=16)
    cut([nut], [box("dark", (0.0070, 0.0100, 0.0180), (0.0375 * math.sin(a), y + 0.0375 * math.cos(a), 0.158), 0.0010, turn=(0, 0, -math.degrees(a))) for a in (k * math.pi / 3 for k in range(6))])
    t = [nut, tube("steel", 0.206, 0.130, 0.0200, 0.0110, y, 0.0012, sides=18)]
    for k in range(6):                                                      # locking lugs
        a = (k + 0.5) * math.pi / 3
        t.append(box("steel", (0.0130, 0.0100, 0.0160), (0.0200 * math.sin(a), y + 0.0200 * math.cos(a), 0.2140), 0.0011, turn=(0, 0, -math.degrees(a))))
    t += [tube("steel", 0.2225, 0.2030, 0.0180, 0.0110, y, 0.0012, sides=14), rod("dark", 0.2100, 0.2090, 0.0112, (0, y, 0), "z", sides=16)]
    sleeve = tube("enamel", 0.124, -0.050, 0.0345, 0.0290, y, 0.0022, sides=22)
    cut([sleeve], [box("dark", (0.0120, 0.0200, 0.0620), (0.0350 * math.sin(a), y + 0.0350 * math.cos(a), z), 0.0011, turn=(0, 0, -math.degrees(a)))
                   for a in ((k + 0.5) * math.pi / 3 for k in range(6)) for z in (0.078, -0.004)])
    t += [sleeve, tube("graphite", 0.136, 0.120, 0.0372, 0.0200, y, 0.0020, sides=24), tube("orange", -0.046, -0.062, 0.0378, 0.0180, y, 0.0022, sides=24)]
    t += [lathe("graphite", [(0.120, 0.0200)] + [q for k in range(7) for q in ((0.110 - k * 0.0220, 0.0262), (0.100 - k * 0.0220, 0.0215))] + [(-0.048, 0.0200)], at=(0, y, 0), sides=14, closed=False)]   # cooling ribs under the sleeve
    fluted = tube("steel", -0.055, -0.196, 0.0205, 0.0110, y, 0.0010, sides=18)
    cut([fluted], [box("dark", (0.0066, 0.0090, 0.0780), (0.0232 * math.sin(a), y + 0.0232 * math.cos(a), -0.1270), 0.0011, turn=(0, 0, -math.degrees(a))) for a in ((k + 0.5) * math.pi / 3 for k in range(6))])
    t += [fluted, tube("graphite", -0.172, -0.184, 0.0260, 0.0180, y, 0.0016, sides=20)]
    block = slab("graphite", [(-0.058, y + 0.024), (-0.058, y + 0.040), (-0.064, y + 0.045), (-0.084, y + 0.045), (-0.092, y + 0.036), (-0.092, y + 0.016)], 0.0200, bevel=0.0020)
    t += [block, rod("steel", -0.060, 0.128, 0.0050, (0, y + 0.0400, 0), "z", 0.0008, 10)]                                                  # gas block and tube
    t += both(lambda s: screw((s * 0.0100, y + 0.0360, -0.0720), s, 0.0034))
    muzzle, throat, _ = guns.crown(-0.184, -0.2225, 0.0310, bore=0.0120, slots=6)
    return lay(t + [muzzle, throat])             # no lamp: there is no charge in it yet


def stock():
    """The rifle's shoulder stock off the gun: graphite spine, white cheek, ribbed rubber pad, a catch, an orange collar and the notched steel tube it slides on. 335 mm long, base at the origin."""
    frame = slab("graphite", [(0.086, 0.170), (0.110, 0.170), (0.206, 0.170), (0.212, 0.160), (0.212, 0.074), (0.204, 0.066), (0.186, 0.068), (0.150, 0.110), (0.112, 0.122), (0.086, 0.128)], 0.0320, bevel=0.0040)
    cut([frame], [slab("dark", [(0.138, 0.1310), (0.196, 0.1310), (0.196, 0.0850), (0.187, 0.0870), (0.158, 0.1180)], 0.10, bevel=0.0030)])
    cheek = slab("enamel", [(0.104, 0.1400), (0.108, 0.1690), (0.118, 0.1770), (0.200, 0.1770), (0.206, 0.1700), (0.206, 0.1400)], 0.0400, bevel=0.0060, segments=3)
    pad = slab("rubber", [(0.2095, 0.1720), (0.2130, 0.1780), (0.2230, 0.1760), (0.2250, 0.1680), (0.2250, 0.0720), (0.2220, 0.0620), (0.2130, 0.0600), (0.2095, 0.0660)], 0.0410, bevel=0.0040, segments=3)
    cut([pad], [box("dark", (0.10, 0.0036, 0.0060), (0, 0.078 + k * 0.0105, 0.2255), 0.0008) for k in range(9)])
    y = 0.1500
    rail = tube("steel", 0.110, -0.006, 0.0135, 0.0095, y, 0.0012, sides=24)
    cut([rail], [box("dark", (0.0090, 0.0080, 0.0080), (0, y - 0.0130, 0.004 + k * 0.0160), 0.0010) for k in range(5)])
    t = [frame, cheek, pad, rail, tube("orange", 0.092, 0.078, 0.0190, 0.0130, y, 0.0018, sides=24), rod("dark", 0.002, 0.003, 0.0098, (0, y, 0), "z", sides=16),
         tube("graphite", -0.0095, 0.0060, 0.0152, 0.0095, y, 0.0014, sides=24), box("steel", (0.0060, 0.0050, 0.0780), (0, y + 0.0135, 0.0420), 0.0012)]
    t += [slab("steel", [(0.096, 0.1300), (0.128, 0.1240), (0.136, 0.1160), (0.131, 0.1110), (0.121, 0.1160), (0.096, 0.1200)], 0.0180, bevel=0.0020)]
    t += both(lambda s: screw((s * 0.0200, 0.1500, 0.1160), s, 0.0028) + screw((s * 0.0200, 0.1500, 0.1950), s, 0.0028)
              + [slab("graphite", [(0.134, 0.1500), (0.139, 0.1620), (0.180, 0.1620), (0.175, 0.1500)], 0.0024, x=s * 0.0198, bevel=0.0008), rod("steel", s * 0.0150, s * 0.0180, 0.0042, (0, 0.1210, 0.2010 - 0.0010), "x", 0.0006, 12)])
    return lay(t, 0.335 / 0.2345)


def grip():
    """What a hand closes on: the rifle's rubber pistol grip and trigger under a low open frame, its return spring lying bare between two slide rails, a hammer at the back, white cheeks and an orange catch. 281 mm long, base at the origin."""
    t = guns.pistol_grip() + guns.trigger()
    frame = slab("graphite", [(-0.092, 0.1100), (-0.092, 0.1280), (-0.088, 0.1310), (0.050, 0.1310), (0.060, 0.1360), (0.076, 0.1330), (0.082, 0.1240), (0.066, 0.1120), (0.046, 0.1080)], 0.0280, bevel=0.0022)
    cut([frame], [box("dark", (0.0190, 0.0300, 0.1180), (0, 0.1330, -0.0230), 0.0010)])
    t += [frame, rod("steel", -0.084, 0.038, 0.0030, (0, 0.1280, 0), "z", 0.0004, 8), spring("honed", (0, 0.1280, -0.082), (0, 0, 1), 0.082, 0.0074, 0.0015, 9),
          rod("alloy", 0.000, 0.034, 0.0086, (0, 0.1280, 0), "z", 0.0012, 14), rod("alloy", -0.082, -0.090, 0.0086, (0, 0.1280, 0), "z", 0.0012, 14),
          slab("steel", [(0.040, 0.1240), (0.044, 0.1420), (0.052, 0.1520), (0.062, 0.1520), (0.064, 0.1470), (0.056, 0.1430), (0.053, 0.1240)], 0.0090, bevel=0.0012)]
    t += both(lambda s: [slab("enamel", [(0.034, 0.1130), (0.034, 0.1270), (0.056, 0.1300), (0.072, 0.1290), (0.074, 0.1230), (0.062, 0.1130)], 0.0040, x=s * 0.0145, bevel=0.0011),
                         slab("enamel", [(-0.089, 0.1130), (-0.089, 0.1240), (0.012, 0.1240), (0.024, 0.1130)], 0.0036, x=s * 0.0143, bevel=0.0010),
                         box("steel", (0.0040, 0.0036, 0.1100), (s * 0.0125, 0.1330, -0.0250), 0.0008),
                         slab("orange", [(0.026, 0.1160), (0.026, 0.1230), (0.031, 0.1255), (0.050, 0.1225), (0.050, 0.1170)], 0.0044, x=s * 0.0178, bevel=0.0011)]
              + screw((s * 0.0161, 0.1185, -0.0800), s, 0.0028) + screw((s * 0.0161, 0.1185, 0.0060), s, 0.0028) + screw((s * 0.0195, 0.1200, 0.0310), s, 0.0020)[:1])
    return lay(t, 0.281 / 0.174)


def emitter():
    """What makes a pulse rifle one: a big coated lens in an orange collar, a lit discharge tube in an open cage, a finned power cell behind. 287 mm long, base at the origin."""
    t = [lathe("orange", [(-0.1435, 0.0470), (-0.1410, 0.0505), (-0.1240, 0.0505), (-0.1215, 0.0480), (-0.1215, 0.0400), (-0.1435, 0.0420)], sides=24),
         lathe("glass", [(-0.1420, 0), (-0.1410, 0.0120), (-0.1370, 0.0240), (-0.1310, 0.0330), (-0.1240, 0.0370), (-0.1200, 0.0370), (-0.1200, 0)], sides=26, closed=False),
         tube("cyan", -0.1330, -0.1240, 0.0415, 0.0360, 0, 0.0004, sides=20)]
    front = tube("enamel", -0.1220, -0.0700, 0.0470, 0.0300, 0, 0.0024, sides=28)
    cut([front], [box("dark", (0.0120, 0.0100, 0.0300), (0.0490 * math.sin(a), 0.0490 * math.cos(a), -0.0960), 0.0011, turn=(0, 0, -math.degrees(a))) for a in ((k + 0.5) * math.pi / 3 for k in range(6))])
    t += [front, tube("graphite", -0.0720, -0.0580, 0.0500, 0.0200, 0, 0.0020, sides=24), tube("graphite", 0.0240, 0.0380, 0.0500, 0.0200, 0, 0.0020, sides=24)]
    t += [rod("cyan", -0.0590, 0.0250, 0.0165, (0, 0, 0), "z", sides=16)]                      # the tube, held by three rings
    t += [tube("steel", z, z + 0.0055, 0.0240, 0.0160, 0, 0.0010, sides=14) for z in (-0.0400, -0.0190, 0.0020)]
    for k in range(4):
        a = (k + 0.5) * math.pi / 2
        t.append(rod("steel", -0.0600, 0.0260, 0.0055, (0.0410 * math.sin(a), 0.0410 * math.cos(a), 0), "z", 0.0006, 8))
    ribs = [q for k in range(4) for q in ((0.0430 + k * 0.0140, 0.0400), (0.0450 + k * 0.0140, 0.0485), (0.0500 + k * 0.0140, 0.0485))]
    t += [lathe("graphite", [(0.0380, 0.0410)] + ribs + [(0.0980, 0.0410), (0.0980, 0)], sides=24, closed=False),
          lathe("enamel", [(0.0960, 0.0450), (0.0985, 0.0475), (0.1160, 0.0475), (0.1230, 0.0400), (0.1230, 0.0150), (0.0960, 0.0150)], sides=24),
          tube("steel", 0.1435, 0.1220, 0.0190, 0.0130, 0, 0.0014, sides=20), rod("dark", 0.1300, 0.1330, 0.0135, (0, 0, 0), "z", sides=14)]
    t += [rod("brass", 0.1320, 0.1400, 0.0022, (0.0065 * math.sin(a), 0.0065 * math.cos(a), 0), "z", 0.0004, 6) for a in (k * 2 * math.pi / 3 for k in range(3))]
    for z in (-0.0650, 0.0310):                                                                  # feet
        t += [along("graphite", [(-0.0400, -0.0560), (0.0400, -0.0560), (0.0400, -0.0480), (0.0260, -0.0320), (-0.0260, -0.0320), (-0.0400, -0.0480)], z - 0.0080, z + 0.0080, 0.0018)]
        t += both(lambda s: [bolt((s * 0.0330, -0.0490, z), 1, 0.0040, 0.0030, axis="y")])
    t += [pipe("rubber", [(-0.0220, 0.0380, 0.1060), (-0.0260, 0.0455, 0.0930), (-0.0260, 0.0455, 0.0400), (-0.0260, 0.0440, -0.0200), (-0.0240, 0.0400, -0.0720)], 0.0042, side=(1, 0, 0), sides=6, n=3)]
    return lay(t)


def magazine():
    """An empty box magazine like the rifle's: white sides open on the coil spring, an orange follower between the feed lips, a rubber foot. 204 mm high, base at the origin."""
    h, d, w = 0.092, 0.047, 0.058
    core = slab("graphite", [(-d, h), (d, h), (d, -h + 0.006), (-d, -h + 0.006)], w - 0.006, bevel=0.0050)
    slot = [(-0.021, -0.062), (-0.021, 0.070), (0.021, 0.070), (0.021, -0.062)]
    cut([core], [slab("dark", slot, 1, bevel=0.0040), box("dark", (w - 0.018, 0.05, 2 * d - 0.014), (0, h, 0), 0.0030)])
    foot = slab("rubber", [(-d - 0.006, -h + 0.020), (d + 0.006, -h + 0.020), (d + 0.006, -h + 0.002), (d + 0.002, -h), (-d - 0.002, -h), (-d - 0.006, -h + 0.002)], w + 0.006, bevel=0.0040, segments=2)
    t = [core, foot, box("dark", (0.0020, 0.150, 0.050), (0, 0.004, 0), 0)]
    t += [slab("orange", [(-0.030, 0.076), (-0.030, 0.094), (-0.020, 0.106), (0.026, 0.106), (0.034, 0.098), (0.034, 0.076)], w - 0.022, bevel=0.0040, segments=2),
          slab("orange", [(-0.0195, 0.060), (-0.0195, 0.076), (0.0195, 0.076), (0.0195, 0.060)], w - 0.014, bevel=0.0016)]

    def side(s):
        skin = slab("enamel", [(-d + 0.004, 0.066), (-d + 0.004, -0.066), (-d + 0.010, -0.072), (d - 0.004, -0.072), (d - 0.004, 0.078), (-d + 0.016, 0.078)], 0.0046, x=s * (w / 2 - 0.0020), bevel=0.0014)
        cut([skin], [slab("dark", [(z * 1.12, y * 1.06) for z, y in slot], 0.05, x=s * w / 2, bevel=0.0030)])
        r = [skin]
        # the spring as a flat zigzag of wire, as in a real box magazine
        r.append(sweep("honed", [Vector((s * 0.0190, -0.060 + 0.0032 * k, 0.0165 * math.cos(math.pi * k / 4))) for k in range(38)], ring(0.0026, 5), (1, 0, 0)))
        lip = slab("steel", [(-d + 0.006, h - 0.004), (-d + 0.010, h + 0.012), (d - 0.026, h + 0.012), (d - 0.018, h - 0.004)], 0.0036, x=s * (w / 2 - 0.0075), bevel=0.0010)
        r += [lip, slab("dark", [(d - 0.0150, 0.050), (d - 0.0150, 0.056), (d - 0.0080, 0.056), (d - 0.0080, 0.050)], 0.0012, x=s * (w / 2 + 0.0002), bevel=0.0002)]
        for y in (-0.050, -0.025, 0.0, 0.025):
            r.append(slab("graphite", [(d - 0.0160, y - 0.0040), (d - 0.0160, y + 0.0040), (d - 0.0075, y + 0.0040), (d - 0.0075, y - 0.0040)], 0.0022, x=s * (w / 2), bevel=0.0007))
        for z, y in ((-d + 0.0110, -0.0620), (-d + 0.0125, 0.0600)):
            r += screw((s * (w / 2 + 0.0003), y, z), s, 0.0034)
        return r + [slab("graphite", [(-0.030, -h + 0.007), (-0.030, -h + 0.014), (0.030, -h + 0.014), (0.030, -h + 0.007)], 0.0024, x=s * (w / 2 + 0.0030), bevel=0.0008)]
    for z in (-1, 1):       # ribs down the narrow sides
        t += [box("graphite", (0.0050, 0.1300, 0.0050), (x, 0.0050, z * d), 0.0011) for x in (-0.0150, 0.0, 0.0150)]
        t += [box("steel", (0.0260, 0.0100, 0.0040), (0, 0.0800, z * d), 0.0011)]
    return lay(t + both(side))


def edge():
    """Cutting edges for a blade or a cutter: three straight ground steel segments, holed along the back and bolted to a graphite carrier, the middle one set higher with one bolt still to come, an orange clamp across one end. 402 mm long, base at the origin."""
    t = [along("graphite", [(-0.0180, 0.0), (0.0180, 0.0), (0.0180, 0.0100), (0.0120, 0.0160), (-0.0120, 0.0160), (-0.0180, 0.0100)], -0.2010, 0.2010, 0.0018)]
    back = slab("graphite", [(-0.1960, 0.0120), (-0.1960, 0.0500), (-0.1900, 0.0560), (0.1900, 0.0560), (0.1960, 0.0500), (0.1960, 0.0120)], 0.0080, x=0.0085, bevel=0.0016)
    t.append(back)
    for k in range(3):
        z, y, h = (k - 1) * 0.1260, 0.0170 + (0.0120 if k == 1 else 0), 0.0036        # centre, foot, half thickness
        a, c, lean = z - 0.0640, z + 0.0560, 0.0140
        blank = slab("alloy", [(a, y), (a + lean / 2, y + 0.0420), (c + lean / 2, y + 0.0420), (c, y)], 2 * h, bevel=0.0009)
        holes = [(z + d, y + 0.0165) for d in (-0.0380, 0.0380)]
        cut([blank], [rod("dark", -1, 1, 0.0062, (0, q, p), "x", sides=14) for p, q in holes] + [box("dark", (0.0016, 0.0050, 0.0360), (-h, y + 0.0165, z), 0.0004)])
        v = [b(p) for u in (a + lean / 2 + 0.0007, c + lean / 2 - 0.0007) for p in ((-h, y + 0.0415, u), (h, y + 0.0415, u), (0.0004, y + 0.0850, u + lean / 2), (-0.0004, y + 0.0850, u + lean / 2))]
        t += [blank, mesh("ground", "bevel", v, [(0, 1, 2, 3), (4, 5, 6, 7)] + [(m, (m + 1) % 4, 4 + (m + 1) % 4, 4 + m) for m in range(4)])]
        t += [bolt((-h, q, p), -1, 0.0090, 0.0050) for p, q in holes[:1 if k == 1 else 2]]
    # the clamp: a jaw over the end of the row, its screw and wing
    t += [slab("orange", [(0.1500, 0.0040), (0.1500, 0.0530), (0.1550, 0.0580), (0.1840, 0.0580), (0.1890, 0.0530), (0.1890, 0.0040)], 0.0100, x=-0.0160, bevel=0.0024),
          rod("steel", -0.0200, -0.0300, 0.0085, (0, 0.0335, 0.1695), "x", 0.0012, 14), box("graphite", (0.0070, 0.0110, 0.0360), (-0.0300, 0.0335, 0.1695), 0.0022, turn=(28, 0, 0))]
    for s in (-1, 1):
        t += [along("graphite", [(-0.0200, 0.0), (0.0200, 0.0), (0.0200, 0.0140), (0.0160, 0.0220), (-0.0160, 0.0220), (-0.0200, 0.0140)], s * 0.1960 - 0.0050, s * 0.1960 + 0.0050, 0.0014)]
        t += screw((-0.0200, 0.0080, s * 0.1960), -1, 0.0032)
    return lay(t)


# ---- the armour's parts ---------------------------------------------------------

def plating():
    """The hard part of an armour: a white breast plate in two halves over a steel belly of three overlapping lames, a dark liner behind, webbing buckled at the shoulders, an orange centre catch. 329 mm wide, base at the origin."""
    mirror = lambda half: half + [(-z, y) for z, y in half[::-1]]
    t = []
    for s in (-1, 1):       # each half: a pectoral with a raised field
        half = [(0.004, 0.066), (0.060, 0.062), (0.122, 0.078), (0.158, 0.104), (0.168, 0.140), (0.152, 0.176), (0.094, 0.184), (0.066, 0.160), (0.004, 0.152)]
        t.append(slab("enamel", [(s * z, y) for z, y in half], 0.0120, x=-0.0020, bevel=0.0030))
        t.append(slab("enamel", [(s * z, y) for z, y in ((0.034, 0.082), (0.060, 0.078), (0.112, 0.092), (0.138, 0.112), (0.142, 0.132), (0.070, 0.140), (0.034, 0.134))], 0.0070, x=-0.0090, bevel=0.0026))
        cut([t[-1]], [slab("dark", [(s * (0.092 + k * 0.014), 0.104), (s * (0.100 + k * 0.014), 0.124), (s * (0.107 + k * 0.014), 0.124), (s * (0.099 + k * 0.014), 0.104)], 0.0060, x=-0.0130, bevel=0.0008) for k in range(2)])
        t += [slab("web", [(s * 0.106, 0.146), (s * 0.106, 0.206), (s * 0.142, 0.206), (s * 0.142, 0.146)], 0.0050, x=-0.0095, bevel=0.0011),
              slab("graphite", [(s * 0.101, 0.158), (s * 0.101, 0.180), (s * 0.147, 0.180), (s * 0.147, 0.158)], 0.0080, x=-0.0125, bevel=0.0011),
              slab("steel", [(s * 0.110, 0.1655), (s * 0.110, 0.1725), (s * 0.138, 0.1725), (s * 0.138, 0.1655)], 0.0070, x=-0.0150, bevel=0.0010)]
        for z, y in ((0.154, 0.112), (0.050, 0.1470), (0.050, 0.0700)):
            t += screw((-0.0082, y, s * z), -1, 0.0040)
        t += [rod("honed", 0.0060 + k * 0.003, -0.0060 + k * 0.003, 0.0040, (0, y, s * z), "x", 0.0010, 8) for k, (z, y) in enumerate(((0.100, 0.0520), (0.088, 0.0310), (0.074, 0.0110)))]
    t += [slab("rubber", mirror([(-0.060, 0.058), (-0.118, 0.074), (-0.152, 0.104), (-0.161, 0.140), (-0.146, 0.170), (-0.092, 0.178), (-0.062, 0.154)]), 0.0100, x=0.0090, bevel=0.0024)]
    for k, (y0, y1, w) in enumerate(((0.042, 0.076, 0.116), (0.021, 0.055, 0.104), (0.0, 0.034, 0.090))):       # each lame tucks under the one above
        t.append(slab("steel", mirror([(-w * 0.70, y0), (-w, y0 + 0.007), (-w - 0.005, y1), (-w * 0.6, y1)]), 0.0060, x=0.0010 + k * 0.0032, bevel=0.0016))
    t += [slab("orange", [(-0.018, 0.0920), (-0.025, 0.1160), (-0.016, 0.1260), (0.016, 0.1260), (0.025, 0.1160), (0.018, 0.0920)], 0.0090, x=-0.0095, bevel=0.0018),
          slab("graphite", [(-0.011, 0.0980), (-0.015, 0.1130), (-0.010, 0.1190), (0.010, 0.1190), (0.015, 0.1130), (0.011, 0.0980)], 0.0060, x=-0.0135, bevel=0.0010)]
    for s in (-1, 1):       # what the wearer feels: raised pads on the liner
        t += [slab("web", [(s * z, y) for z, y in pts], 0.0080, x=0.0140, bevel=0.0030) for pts in
              (((0.006, 0.106), (0.006, 0.146), (0.058, 0.146), (0.090, 0.164), (0.090, 0.106)), ((0.006, 0.066), (0.006, 0.099), (0.132, 0.099), (0.114, 0.082), (0.060, 0.066)), ((0.098, 0.106), (0.098, 0.168), (0.140, 0.162), (0.152, 0.138), (0.144, 0.106)))]
    return lay(bend(t, 0.300, 0.050))


def padding():
    """The soft part of an armour: a thick quilted pad folded in three, dark piping on its edges, held by a strap with an orange buckle. 232 mm wide, base at the origin."""
    cloth("quilt", (0.36, 0.29, 0.19), 0.030)
    cloth("piping", (0.060, 0.056, 0.052))
    r, lift = 0.0275, 0.0535
    path = [(0, 0.026, 0.088), (0, 0.026, 0.040), (0, 0.026, -0.040), (0, 0.026, -0.082)]
    fold = lambda y, s: [(0, y + r * (1 - math.cos(a)), s * (0.082 + 0.026 * math.sin(a))) for a in (math.pi * k / 9 for k in range(1, 9))]
    path += fold(0.026, -1) + [(0, 0.026 + lift, z) for z in (-0.082, -0.030, 0.030, 0.082)] + fold(0.026 + lift, 1)
    path += [(0, 0.026 + 2 * lift, z) for z in (0.082, 0.030, -0.030, -0.088)]
    path = [Vector(p) for p in path]
    w, h, c = 0.0560, 0.0250, 0.0120
    section = [(-w, -h + c), (-w + c * 0.35, -h + c * 0.3), (-w + c, -h), (0, -h - 0.0016), (w - c, -h), (w - c * 0.35, -h + c * 0.3), (w, -h + c),
               (w, h - c), (w - c * 0.35, h - c * 0.3), (w - c, h), (0, h + 0.0016), (-w + c, h), (-w + c * 0.35, h - c * 0.3), (-w, h - c)]
    section = section[9:] + section[:9]         # its seam on a small corner at the back
    pad = sweep("quilt", path, section, (1, 0, 0), ends="strap")
    t = [pad]
    for s in (-1, 1):       # the seam round the edge, front and back
        t.append(sweep("piping", [p + Vector((s * (w + 0.0004), 0, 0.0025 * (1 if k == 0 else -1) if k in (0, len(path) - 1) else 0)) for k, p in enumerate(path)], ring(0.0038, 6), (1, 0, 0)))
    top, out = 0.026 + 2 * lift + h + 0.0010, w + 0.0050
    loop = [(-out + 0.008, -0.0005, 0), (-out, 0.010, 0), (-out, top - 0.010, 0), (-out + 0.010, top + 0.0015, 0), (0, top + 0.0030, 0), (out - 0.010, top + 0.0015, 0), (out, top - 0.010, 0), (out, 0.010, 0), (out - 0.008, -0.0005, 0)]
    for z in (-0.050, 0.050):
        t.append(sweep("web", [Vector((x, y, z)) for x, y, _ in loop], flat(0.0240, 0.0044), (0, 0, 1), closed=True))
        t += [box("orange" if z < 0 else "graphite", (0.0090, 0.0300, 0.0360), (-out - 0.0020, 0.100, z), 0.0024), box("dark", (0.0100, 0.0060, 0.0260), (-out - 0.0030, 0.1070, z), 0.0010),
              box("steel", (0.0110, 0.0060, 0.0270), (-out - 0.0030, 0.0940, z), 0.0016)]
    return lay(t, 0.232 / 0.268)


def harness():
    """Webbing that armour and packs hang from: a waist belt, two padded shoulder loops, a chest strap with an orange buckle, on a steel rod frame with a graphite back plate. 237 mm wide, 214 mm high, base at the origin."""
    belt = [(-0.052 * math.cos(a), 0.034, 0.106 * math.sin(a)) for a in (2 * math.pi * k / 24 for k in range(24))]
    t = [sweep("strap", [Vector(p) for p in belt], flat(0.036, 0.0070), (0, 1, 0), closed=True)]
    for s in (-1, 1):
        over = [(-0.047, 0.030, s * 0.046), (-0.054, 0.080, s * 0.050), (-0.050, 0.140, s * 0.056), (-0.030, 0.188, s * 0.060), (0.0, 0.203, s * 0.060), (0.030, 0.188, s * 0.056), (0.046, 0.140, s * 0.046), (0.050, 0.080, s * 0.036), (0.049, 0.030, s * 0.030)]
        line = curve(over, 4)
        t += [sweep("strap", line, flat(0.026, 0.0060), (0, 0, 1)), sweep("rubber", line[7:22], flat(0.038, 0.0130, 0.0040), (0, 0, 1))]
        t += [box("graphite", (0.0110, 0.0130, 0.0330), (-0.0545, 0.0700, s * 0.0490), 0.0024), box("steel", (0.0130, 0.0040, 0.0230), (-0.0550, 0.0700, s * 0.0490), 0.0010)]
        t += [box("graphite", (0.0110, 0.0420, 0.0100), (-0.0360, 0.0340, s * 0.0800), 0.0022, turn=(0, s * 34, 0))]
        # hip pouch loops and side rings
        t += [pipe("steel", [(-0.004 + 0.013 * math.cos(a), 0.014 + 0.013 * math.sin(a), s * 0.1130) for a in (2 * math.pi * k / 12 for k in range(12))], 0.0026, side=(0, 0, 1), sides=6, n=1, closed=True)]
        t += [pipe("steel", [(0.056, 0.012, s * 0.050), (0.056, 0.100, s * 0.050), (0.055, 0.168, s * 0.044), (0.055, 0.182, s * 0.026), (0.055, 0.184, 0)], 0.0050, side=(1, 0, 0), sides=8, n=4)]
    t += [sweep("strap", curve([(-0.0560, 0.118, -0.056), (-0.0610, 0.116, -0.028), (-0.0620, 0.116, 0), (-0.0610, 0.116, 0.028), (-0.0560, 0.118, 0.056)], 3), flat(0.0190, 0.0050), (0, 1, 0))]
    t += [slab("orange", [(-0.021, 0.1040), (-0.024, 0.1080), (-0.024, 0.1240), (-0.021, 0.1280), (0.021, 0.1280), (0.024, 0.1240), (0.024, 0.1080), (0.021, 0.1040)], 0.0120, x=-0.0650, bevel=0.0026),
          slab("graphite", [(-0.014, 0.1100), (-0.014, 0.1220), (0.014, 0.1220), (0.014, 0.1100)], 0.0040, x=-0.0710, bevel=0.0012)]
    t += [slab("graphite", [(-0.026, 0.0170), (-0.031, 0.0230), (-0.031, 0.0450), (-0.026, 0.0510), (0.026, 0.0510), (0.031, 0.0450), (0.031, 0.0230), (0.026, 0.0170)], 0.0130, x=-0.0580, bevel=0.0026),
          slab("steel", [(-0.017, 0.0260), (-0.017, 0.0420), (0.017, 0.0420), (0.017, 0.0260)], 0.0050, x=-0.0645, bevel=0.0014)]
    plate = slab("graphite", [(-0.040, 0.060), (-0.046, 0.070), (-0.040, 0.158), (-0.030, 0.168), (0.030, 0.168), (0.040, 0.158), (0.046, 0.070), (0.040, 0.060)], 0.0070, x=0.0590, bevel=0.0022)
    cut([plate], [slab("dark", [(-0.026, y), (-0.026, y + 0.014), (0.026, y + 0.014), (0.026, y)], 0.05, x=0.0590, bevel=0.0030) for y in (0.078, 0.102, 0.126)])
    t += [plate, slab("enamel", [(-0.024, 0.146), (-0.024, 0.161), (0.024, 0.161), (0.024, 0.146)], 0.0040, x=0.0540, bevel=0.0012), slab("enamel", [(-0.024, 0.146), (-0.024, 0.161), (0.024, 0.161), (0.024, 0.146)], 0.0040, x=0.0640, bevel=0.0012)]
    t += [rod("steel", -0.050, 0.050, 0.0045, (0.056, 0.0130, 0), "z", 0.0006, 8)]
    return lay(t)


def visor():
    """A helmet's window: one curved pane of coated dark glass in a white casing, graphite brow and pivots, an orange catch, a thin lit read-out. 329 mm wide, base at the origin."""
    mirror = lambda half: half + [(-z, y) for z, y in half[::-1]]
    casing = slab("enamel", mirror([(-0.026, 0.026), (-0.060, 0.004), (-0.150, 0.008), (-0.196, 0.036), (-0.204, 0.078), (-0.180, 0.106), (-0.060, 0.118)]), 0.0200, bevel=0.0040)
    pane = mirror([(-0.020, 0.042), (-0.056, 0.020), (-0.140, 0.022), (-0.170, 0.042), (-0.176, 0.070), (-0.160, 0.088), (-0.060, 0.098)])
    cut([casing], [slab("dark", pane, 0.2, bevel=0.0020)])
    t = [casing, slab("glass", [(z * 1.035, 0.060 + (y - 0.060) * 1.08) for z, y in pane], 0.0070, x=0.0045, bevel=0.0010), slab("glass", pane, 0.0110, x=-0.0010, bevel=0.0036, segments=2)]
    t += [slab("graphite", mirror([(-0.040, 0.1080), (-0.150, 0.0990), (-0.172, 0.1000), (-0.150, 0.1220), (-0.060, 0.1320)]), 0.0170, x=-0.0040, bevel=0.0030),
          slab("cyan", [(-0.030, 0.1155), (-0.027, 0.1205), (0.027, 0.1205), (0.030, 0.1155)], 0.0016, x=-0.0126, bevel=0.0004)]
    for s in (-1, 1):
        t += [slab("cyan", [(s * 0.082, 0.0340), (s * 0.082, 0.0362), (s * 0.128, 0.0362), (s * 0.128, 0.0340)], 0.0010, x=-0.0066, bevel=0.0002),
              slab("cyan", [(s * 0.082, 0.0395), (s * 0.082, 0.0417), (s * 0.106, 0.0417), (s * 0.106, 0.0395)], 0.0010, x=-0.0066, bevel=0.0002)]
        t += [rod("graphite", 0.012, -0.0160, 0.0240, (0, 0.0580, s * 0.190), "x", 0.0024, 18), rod("steel", -0.0150, -0.0190, 0.0130, (0, 0.0580, s * 0.190), "x", 0.0014, 12)]
        for z, y in ((s * 0.120, 0.0150), (s * 0.052, 0.0110)):
            t += screw((-0.0102, y, z), -1, 0.0032)
    t += [slab("orange", [(-0.018, 0.0200), (-0.022, 0.0270), (-0.012, 0.0360), (0.012, 0.0360), (0.022, 0.0270), (0.018, 0.0200)], 0.0160, x=-0.0040, bevel=0.0020)]
    return lay(bend(t, 0.200, 0.024), 0.329 / 0.350)


# ---- what turns -------------------------------------------------------------------

def drillhead():
    """A drill's bit: three honed helical blades with hard teeth round a steel cone, a white skirt, an orange lock ring, a toothed drive gear below. 204 mm across, 219 mm high, base at the origin."""
    base = move([gear("graphite", (0, 0, 0), 0.0935, 18, 0.0280, spin=0.5, bevel=0.0011)], Matrix.Translation(b((0, 0.0140, 0))) @ about("z", 90))
    t = base + [lathe("graphite", [(0.020, 0.0740), (0.034, 0.0740), (0.036, 0.0720), (0.036, 0)], axis="y", sides=30, closed=False),
                lathe("orange", [(0.034, 0.0660), (0.036, 0.0760), (0.046, 0.0760), (0.049, 0.0720), (0.049, 0.0600), (0.034, 0.0600)], axis="y", sides=30)]
    skirt = lathe("enamel", [(0.047, 0.0690), (0.049, 0.0715), (0.066, 0.0690), (0.070, 0.0640), (0.070, 0.0400), (0.047, 0.0400)], axis="y", sides=30)
    cut([skirt], [box("dark", (0.0160, 0.0120, 0.0200), (0.0700 * math.sin(a), 0.0580, 0.0700 * math.cos(a)), 0.0016, turn=(0, 90 - math.degrees(a), 0)) for a in (k * math.pi / 4 for k in range(8))])
    cone = lambda y: 0.0560 * (1 - ((y - 0.066) / 0.150)) ** 0.85 + 0.0030 if y < 0.2155 else 0.0
    t += [skirt, lathe("alloy", [(0.060, 0.0560)] + [(y, cone(y)) for y in (0.066, 0.090, 0.115, 0.140, 0.165, 0.190, 0.208)] + [(0.2190, 0)], axis="y", sides=26, closed=False)]
    for k in range(3):
        v, n = [], 30
        for i in range(n + 1):
            u = i / n
            y, a = 0.074 + 0.134 * u, 2 * math.pi * (k / 3 + 0.80 * u)
            q, reach = cone(y), (0.0270 * (1 - u) ** 0.6 + 0.0035) * min(1.0, 0.25 + u * 6)      # it rises out of the skirt
            at = lambda q, h: b((q * math.sin(a), h, q * math.cos(a)))
            v += [at(q - 0.004, y - 0.011 * (1 - u) - 0.004), at(q + reach, y - 0.0016), at(q + reach, y + 0.0016), at(q - 0.004, y + 0.005)]
            if i % 5 == 4 and i < 26:                                      # hard teeth let into the rim
                t.append(box("steel", (0.0150, 0.0085, 0.0130), ((q + reach - 0.0050) * math.sin(a), y, (q + reach - 0.0050) * math.cos(a)), 0.0010, turn=(0, 90 - math.degrees(a), 0)))
        f = [(i * 4 + j, i * 4 + (j + 1) % 4, i * 4 + 4 + (j + 1) % 4, i * 4 + 4 + j) for i in range(n) for j in range(4)]
        t.append(mesh("ground", "blade", v, f + [(0, 1, 2, 3), tuple(range(n * 4, n * 4 + 4))]))
    for k in range(6):
        a = k * math.pi / 3
        t.append(bolt((0.0840 * math.sin(a), 0.0280, 0.0840 * math.cos(a)), 1, 0.0050, 0.0036, axis="y"))
    return lay(t)


def motor():
    """An electric motor: finned graphite barrel, white end bells with the copper windings behind their slots, a keyed steel shaft, a terminal box with an orange cap, a bolted foot. 274 mm long, base at the origin."""
    t = [rod("graphite", -0.052, 0.070, 0.0580, (0, 0, 0), "z", 0.0010, 24)]
    for k in range(24):
        a = 2 * math.pi * (k + 0.5) / 24
        if math.cos(a) < -0.80:
            continue
        t.append(box("graphite", (0.0042, 0.0170, 0.1120), (0.0620 * math.sin(a), 0.0620 * math.cos(a), 0.0090), 0.0011, turn=(0, 0, -math.degrees(a))))
    bell = lathe("enamel", [(-0.050, 0.0660), (-0.053, 0.0690), (-0.072, 0.0690), (-0.092, 0.0560), (-0.098, 0.0400), (-0.098, 0.0200), (-0.088, 0.0200), (-0.084, 0.0500), (-0.066, 0.0600), (-0.050, 0.0600)], sides=28)
    cut([bell], [box("dark", (0.0170, 0.0400, 0.0500), (0.0440 * math.sin(a), 0.0440 * math.cos(a), -0.098), 0.0011, turn=(0, 0, -math.degrees(a))) for a in (k * math.pi / 3 for k in range(6))])
    t += [bell] + [lathe("copper", [(-0.052, 0.0520), (-0.068, 0.0550), (-0.080, 0.0470), (-0.082, 0.0300), (-0.070, 0.0240), (-0.052, 0.0240)], sides=24)]
    t += [lathe("graphite", [(-0.080, 0.0260), (-0.104, 0.0260), (-0.108, 0.0220), (-0.108, 0.0120), (-0.080, 0.0120)], sides=24), rod("steel", -0.070, -0.160, 0.0135, (0, 0, 0), "z", 0.0018, 20), box("honed", (0.0060, 0.0060, 0.0340), (0, 0.0130, -0.138), 0.0010),
          rod("steel", -0.107, -0.112, 0.0180, (0, 0, 0), "z", 0.0010, 20)]
    back = lathe("enamel", [(0.066, 0.0660), (0.069, 0.0690), (0.096, 0.0690), (0.108, 0.0600), (0.108, 0), (0.066, 0)], sides=28, closed=False)
    cut([back], [box("dark", (0.0060, 0.0340, 0.0300), (0.0350 * math.sin(a), 0.0350 * math.cos(a), 0.1150), 0.0011, turn=(0, 0, -math.degrees(a))) for a in (k * math.pi / 5 for k in range(10))])
    t += [back, rod("graphite", 0.100, 0.1100, 0.0110, (0, 0, 0), "z", 0.0010, 14)]
    t += [along("graphite", [(-0.0780, -0.0800), (0.0780, -0.0800), (0.0780, -0.0720), (0.0480, -0.0660), (0.0360, -0.0480), (-0.0360, -0.0480), (-0.0480, -0.0660), (-0.0780, -0.0720)], -0.040, 0.058, 0.0020)]
    t += [bolt((s * 0.0660, -0.0740, z), 1, 0.0060, 0.0060, axis="y") for s in (-1, 1) for z in (-0.026, 0.044)]
    t += [box("graphite", (0.0520, 0.0300, 0.0640), (0, 0.0740, 0.0160), 0.0030), box("enamel", (0.0560, 0.0070, 0.0680), (0, 0.0900, 0.0160), 0.0022),
          rod("orange", -0.0160, -0.0290, 0.0110, (0, 0.0760, 0), "z", 0.0016, 16), rod("dark", -0.0288, -0.0295, 0.0060, (0, 0.0760, 0), "z", 0.0001, 10)]
    t += [bolt((s * 0.0200, 0.0930, z), 1, 0.0036, 0.0024, axis="y") for s in (-1, 1) for z in (-0.010, 0.042)]
    return lay(t, 0.274 / 0.270)


def engine():
    """A small V-four for a rover or a ship: finned cylinders under white covers, pulleys and a belt in front, steel exhausts down both sides, an orange air filter, a lit power cell in the V. 285 mm wide, base at the origin."""
    t = [slab("graphite", [(-0.060, 0.012), (-0.074, 0.034), (-0.074, 0.062), (-0.046, 0.094), (0.046, 0.094), (0.074, 0.062), (0.074, 0.034), (0.060, 0.012)], 0.150, x=0.006, bevel=0.0040),
         slab("steel", [(-0.052, 0.0), (-0.060, 0.016), (0.060, 0.016), (0.052, 0.0)], 0.130, x=0.006, bevel=0.0030)]
    for s in (-1, 1):
        lean = about("x", s * 40, (0, 0.050, 0))
        bank = []
        for x in (-0.034, 0.046):
            fins = [q for k in range(4) for q in ((0.092 + k * 0.0140, 0.0350), (0.0975 + k * 0.0140, 0.0275))]
            bank.append(lathe("alloy", [(0.080, 0.0285)] + fins + [(0.150, 0.0285)], at=(x, 0, 0), axis="y", sides=16, closed=False))
        bank += [box("graphite", (0.156, 0.0160, 0.0660), (0.006, 0.1540, 0), 0.0011), box("enamel", (0.150, 0.0220, 0.0540), (0.006, 0.1720, 0), 0.0070),
                 box("graphite", (0.120, 0.0050, 0.0120), (0.006, 0.1835, 0), 0.0011)] + [box("graphite", (0.0040, 0.0200, 0.0560), (x, 0.1735, 0), 0.0011) for x in (-0.040, 0.052)]
        t += move(bank, lean)
        for x in (-0.034, 0.046):
            t.append(pipe("alloy", [(x, 0.118, s * 0.092), (x, 0.108, s * 0.114), (x, 0.078, s * 0.126), (x + 0.004, 0.044, s * 0.124)], 0.0110, side=(1, 0, 0), sides=7, n=3))
        t += [box("enamel", (0.1160, 0.0300, 0.0060), (0.006, 0.0480, s * 0.0755), 0.0011)] + [rod("steel", s * 0.0775, s * 0.0815, 0.0040, (x, y, 0), "z", 0.0008, 6) for x in (-0.044, 0.056) for y in (0.0480,)]
        t += [rod("alloy", -0.052, 0.090, 0.0150, (0, 0.0350, s * 0.1220), "x", 0.0030, 14), rod("dark", -0.0525, -0.0500, 0.0105, (0, 0.0350, s * 0.1220), "x", 0.0, 8)]
    t += [rod("alloy", 0.078, 0.0900, 0.0400, (0, 0.0480, 0), "x", 0.0030, 14)]         # flywheel cover
    # induction in the V: the cell, and the filter on it
    t += [box("graphite", (0.110, 0.0500, 0.0480), (0.006, 0.1130, 0), 0.0040), box("cyan", (0.0020, 0.0060, 0.0260), (-0.0495, 0.1230, 0), 0.0004),
          rod("orange", 0.1370, 0.1660, 0.0420, (0.006, 0, 0), "y", 0.0040, 20), rod("graphite", 0.1650, 0.1720, 0.0440, (0.006, 0, 0), "y", 0.0020, 20), bolt((0.006, 0.1720, 0), 1, 0.0070, 0.0060, axis="y")]
    cut([t[-3]], [box("dark", (0.0060, 0.0180, 0.0060), (0.006 + 0.0425 * math.sin(a), 0.1515, 0.0425 * math.cos(a)), 0, turn=(0, 90 - math.degrees(a), 0)) for a in (k * math.pi / 5 for k in range(10))])
    # pulleys and belt
    wheel = lambda y, z, r: [lathe("graphite", [(-0.068, 0), (-0.068, r * 0.9), (-0.072, r), (-0.075, r), (-0.079, r * 0.93), (-0.085, r * 0.93), (-0.089, r), (-0.092, r), (-0.094, r * 0.86), (-0.088, r * 0.72), (-0.088, r * 0.36), (-0.095, r * 0.30), (-0.095, 0)], at=(0, y, z), axis="x", sides=14, closed=False)]
    t += wheel(0.0480, 0, 0.0360) + wheel(0.1020, 0, 0.0220)
    belt = [(-0.082, 0.0480 - 0.0355 * math.cos(math.radians(d)), 0.0355 * math.sin(math.radians(d))) for d in range(-105, 106, 21)] + [(-0.082, 0.1020 + 0.0220 * math.cos(math.radians(d)), 0.0220 * math.sin(math.radians(d))) for d in range(75, -76, -25)]
    t += [sweep("rubber", [Vector(p) for p in belt], flat(0.0080, 0.0050, 0.0010), (1, 0, 0), closed=True)]
    return lay(t)


def machinecore():
    """The clockwork of a machine: a train of steel and brass gears in front of a white housing, on a circuit base with one lit processor and an orange coupling. 254 mm wide, base at the origin."""
    t = [slab("graphite", [(-0.127, 0.004), (-0.123, 0.0), (0.123, 0.0), (0.127, 0.004), (0.127, 0.022), (0.123, 0.026), (-0.123, 0.026), (-0.127, 0.022)], 0.186, bevel=0.0024),
         box("board", (0.090, 0.0030, 0.234), (-0.040, 0.0270, 0), 0.0006)]
    back = slab("enamel", [(-0.112, 0.024), (-0.112, 0.150), (-0.082, 0.184), (0.050, 0.184), (0.112, 0.124), (0.112, 0.024)], 0.0460, x=0.0560, bevel=0.0050)
    frame = slab("graphite", [(-0.106, 0.026), (-0.106, 0.146), (-0.079, 0.177), (0.047, 0.177), (0.106, 0.120), (0.106, 0.026)], 0.0100, x=0.0310, bevel=0.0018)
    t += [back, frame]
    cut([back], [box("dark", (0.0120, 0.0060, 0.0900), (0.0800, 0.070 + k * 0.016, -0.010), 0.0011) for k in range(4)])
    big, mid, small = (0.0, 0.1020, -0.0350), (0.0, 0.0705, 0.0672), (0.0, 0.1390, 0.0500)
    t += [gear("steel", (0.0100, *big[1:]), 0.0700, 24, 0.0150, 0.0, 5), gear("brass", (0.0100, *mid[1:]), 0.0375, 13, 0.0150, 0.0, 0, spin=0.36)]
    t += [gear("steel", (-0.0100, *big[1:]), 0.0300, 12, 0.0140, bevel=0.0)]
    d = math.dist(big[1:], small[1:])
    t += [gear("brass", (-0.0100, *small[1:]), d - 0.0300, round(12 * (d - 0.0300) / 0.0300), 0.0120, 0.0, 5, spin=0.2)]
    for (x, y, z), r, m in ((big, 0.0125, "orange"), (mid, 0.0100, "graphite"), (small, 0.0090, "graphite")):
        t += [rod("steel", 0.0300, -0.0290, r * 0.62, (0, y, z), "x", 0.0010, 12), rod(m, -0.0150, -0.0240, r, (0, y, z), "x", 0.0016, 6 if m == "orange" else 14)]
    # the processor and its parts
    t += [box("graphite", (0.0400, 0.0090, 0.0440), (-0.0580, 0.0320, 0.0100), 0.0014), box("cyan", (0.0220, 0.0012, 0.0260), (-0.0580, 0.0366, 0.0100), 0.0003)]
    t += [box("brass", (0.0480, 0.0026, 0.0030), (-0.0580, 0.0290, 0.0100 + z), 0.0003) for z in (-0.016, -0.008, 0.0, 0.008, 0.016)]
    t += [rod("steel", 0.0280, 0.0440, 0.0075, (-0.0640, 0, z), "y", 0.0010, 12) for z in (0.052, 0.072)] + [box("dark", (0.0180, 0.0070, 0.0240), (-0.0560, 0.0310, 0.0980), 0.0008), box("dark", (0.0300, 0.0080, 0.0200), (-0.0580, 0.0315, -0.0420), 0.0010), box("brass", (0.0200, 0.0100, 0.0220), (-0.0600, 0.0320, -0.0900), 0.0014)]
    t += [bolt((x, 0.0250, z), 1, 0.0050, 0.0040, axis="y") for x in (-0.0885,) for z in (-0.118, 0.118)]
    for z, y in ((-0.096, 0.140), (-0.096, 0.040), (0.040, 0.168), (0.096, 0.044)):
        t += [bolt((0.0260, y, z), -1, 0.0050, 0.0040), bolt((0.0790, y - 0.004, z), 1, 0.0050, 0.0036)]
    return lay(t)


# ---- the vehicles' and machines' parts ------------------------------------------------

def tyre(at, axis):
    """One of the buggy's wheels, 166 mm: lugged rubber, a dark dished hub, a bright rim, five nuts, an orange axle nut."""
    r = 0.0800
    t = [lathe("rubber", [(-0.0270, 0.0480), (-0.0370, 0.0560), (-0.0400, 0.0670), (-0.0340, 0.0780), (0.0340, 0.0780), (0.0400, 0.0670), (0.0370, 0.0560), (0.0270, 0.0480)], axis="x", sides=20),
         lathe("graphite", [(-0.0280, 0.0440), (-0.0180, 0.0400), (-0.0150, 0.0240), (-0.0260, 0.0200), (-0.0270, 0)], axis="x", sides=18, closed=False),
         lathe("alloy", [(-0.0260, 0.0490), (-0.0340, 0.0500), (-0.0345, 0.0465), (-0.0260, 0.0430)], axis="x", sides=20),
         lathe("graphite", [(0.0270, 0.0490), (0.0200, 0.0400), (0.0200, 0)], axis="x", sides=16, closed=False),
         rod("orange", -0.0260, -0.0320, 0.0110, (0, 0, 0), "x", 0.0016, 6)]
    n = 11
    for k in range(n * 2):
        a, s = math.pi * k / n, 1 if k % 2 else -1
        t.append(box("rubber", (0.0360, 0.0085, 0.0200), (s * 0.0190, r * math.cos(a), r * math.sin(a)), 0, turn=(math.degrees(a), 0, 0)))
    t += [rod("honed", -0.0150, -0.0230, 0.0042, (0, 0.0310 * math.cos(a), 0.0310 * math.sin(a)), "x", 0, 6) for a in (k * 2 * math.pi / 5 for k in range(5))]
    if axis == "y":
        move(t, about("z", -90))
    elif at[0] > 0:
        move(t, about("y", 180))        # the far one shows its hub to the back
    return move(t, Matrix.Translation(b(at)))


def wheels():
    """A set of four rover wheels: chunky lugged tyres on dark dished hubs, as on the buggy; two stand, two are stacked; bright rims, orange axle nuts. 331 mm wide, base at the origin."""
    t = tyre((0, 0.0405, -0.0830), "y") + tyre((0, 0.1215, -0.0830), "y") + tyre((-0.0420, 0.0830, 0.0830), "x") + tyre((0.0420, 0.0830, 0.0830), "x")
    return lay(t)


def chassis():
    """A rover's rolling frame without its wheels: graphite rails round a dark floor, wishbones to four steel hubs, orange coil springs like the buggy's, a white battery box. 422 mm long, base at the origin."""
    t = [slab("graphite", [(-0.150, 0.0100), (-0.150, 0.0150), (0.150, 0.0150), (0.150, 0.0100)], 0.100, bevel=0.0010)]
    for s in (-1, 1):
        t.append(pipe("graphite", [(s * 0.022, 0.046, -0.200), (s * 0.034, 0.036, -0.160), (s * 0.056, 0.018, -0.092), (s * 0.058, 0.016, 0.092), (s * 0.044, 0.034, 0.160), (s * 0.040, 0.040, 0.200)], 0.0115, side=(0, 1, 0), sides=8, n=3))
        for z in (-0.138, 0.138):
            q = 1 if z > 0 else -1
            for dz in (-0.022, 0.026):                                      # lower wishbone
                t.append(pipe("alloy", [(s * 0.040, 0.022, z + q * dz), (s * 0.094, 0.026, z)], 0.0056, side=(0, 1, 0), sides=6, n=1))
            t += [rod("graphite", s * 0.0880, s * 0.1060, 0.0300, (0, 0.0320, z), "x", 0.0030, 16), rod("alloy", s * 0.1040, s * 0.1160, 0.0200, (0, 0.0320, z), "x", 0.0016, 12), rod("steel", s * 0.1150, s * 0.1240, 0.0062, (0, 0.0320, z), "x", 0.0010, 8)]
            top, foot = Vector((s * 0.040, 0.0680, z)), Vector((s * 0.086, 0.0300, z))
            t += [spring("orange", foot + (top - foot) * 0.12, top - foot, 0.046, 0.0125, 0.0034, 4, 5, 8), pipe("steel", [foot, top], 0.0050, side=(0, 0, 1), sides=7, n=1)]
    t += [box("graphite", (0.096, 0.0110, 0.0200), (0, 0.0640, z), 0.0011) for z in (-0.138, 0.138)] + [box("graphite", (0.0110, 0.0300, 0.0160), (s * 0.034, 0.0480, z), 0.0011) for s in (-1, 1) for z in (-0.138, 0.138)]
    t += [pipe("graphite", [(-0.056, 0.017, z), (0.056, 0.017, z)], 0.0070, side=(0, 1, 0), sides=8, n=1) for z in (-0.092, 0.092)]
    t += [rod("graphite", -0.046, 0.046, 0.0080, (0, 0.0400, 0.2020), "x", 0.0010, 10), box("graphite", (0.060, 0.0230, 0.0120), (0, 0.0460, -0.2050), 0.0030)]
    case = box("enamel", (0.0780, 0.0360, 0.1180), (0, 0.0330, -0.0140), 0.0050)
    cut([case], [box("dark", (0.0060, 0.20, 0.0660), (x, 0.0330 + 0.1150, -0.0140), 0.0010) for x in (-0.020, -0.008, 0.004)])
    t += [case, box("graphite", (0.0820, 0.0130, 0.0100), (0, 0.0240, -0.0560), 0.0016), box("graphite", (0.0820, 0.0130, 0.0100), (0, 0.0240, 0.0280), 0.0016), box("cyan", (0.0040, 0.0010, 0.0300), (0.0240, 0.0513, -0.0140), 0.0002)]
    t += [rod("steel", 0.050, 0.165, 0.0062, (0, 0.0300, 0), "z", 0.0008, 10), rod("graphite", 0.052, 0.090, 0.0190, (0, 0.0320, 0), "z", 0.0030, 18), box("graphite", (0.040, 0.0360, 0.0380), (0, 0.0330, 0.1400), 0.0070)]
    return lay(t)


def frame():
    """The iron base a bench or a machine stands on: welded square tube with crossed rods, gussets, levelling feet, a drilled plate at one end and an orange corner clamp. 422 mm long, base at the origin."""
    t, y, w = [], 0.030, 0.0260
    t += [box("graphite", (w, w, 0.416), (s * 0.104, y, 0), 0.0024) for s in (-1, 1)] + [box("graphite", (0.190, w - 0.0010, w), (0, y, z), 0.0024) for z in (-0.197, 0.090, 0.197)]
    for s in (-1, 1):       # the crossed rods, one over the other
        t.append(pipe("alloy", [(-0.098, y + s * 0.0040, -0.188 if s > 0 else 0.080), (0.098, y + s * 0.0040, 0.080 if s > 0 else -0.188)], 0.0068, side=(0, 1, 0), sides=8, n=1))
    t += [rod("alloy", y - 0.0120, y + 0.0120, 0.0190, (0, 0, -0.054), "y", 0.0016, 14)]
    for s in (-1, 1):
        for q, z in ((-1, -0.197), (1, 0.197)):
            t += [rod("steel", 0.0060, 0.0220, 0.0050, (s * 0.104, 0, z), "y", 0.0004, 8), rod("rubber", 0.0, 0.0075, 0.0170, (s * 0.104, 0, z), "y", 0.0016, 14), bolt((s * 0.104, y + w / 2, z), 1, 0.0062, 0.0048, axis="y")]
            tri = [(s * 0.0950, z - q * 0.0090), (s * 0.0950, z - q * 0.0480), (s * 0.0880, z - q * 0.0500), (s * 0.0500, z - q * 0.0130), (s * 0.0520, z - q * 0.0090)]
            if q < 0:
                t.append(move([slab("alloy", tri, 0.0050, bevel=0.0010)], Matrix.Translation(b((0, y + 0.0080, 0))) @ about("x", 90) @ about("y", 90))[0])
    plate = box("enamel", (0.1900, 0.0050, 0.1000), (0, y + w / 2 + 0.0020, 0.1440), 0.0014)
    cut([plate], [rod("dark", 0, 0.1, 0.0170, (0, 0, 0.1440), "y", sides=18)] + [box("dark", (0.0100, 0.10, 0.0440), (x, y, 0.1440), 0.0040) for x in (-0.055, 0.055)])
    t += [plate, box("dark", (0.180, 0.0040, 0.0900), (0, y - 0.0060, 0.1440), 0)]
    t += [bolt((x, y + w / 2 + 0.0045, z), 1, 0.0050, 0.0036, axis="y") for x in (-0.082, 0.082) for z in (0.104, 0.184)]
    t += [box("orange", (0.0340, 0.0340, 0.0280), (-0.104, y, -0.054), 0.0030), bolt((-0.1205, y, -0.054), -1, 0.0060, 0.0050)]
    return lay(t)


def hull():
    """A section of a ship's hull as on the shuttle: white shell plates over graphite ribs that stand out at one end, an orange band on the shoulder, two ports, a dark floor. 422 mm long, base at the origin."""
    line = [(-0.1080, 0.0), (-0.1080, 0.0560), (-0.0640, 0.1060), (0.0640, 0.1060), (0.1080, 0.0560), (0.1080, 0.0)]

    def shell(q0, q1, grow, thick, mat, z0, z1, bevel=0.0016):
        """One plate over the side from q0 to q1 of the section."""
        (x0, y0), (x1, y1) = q0, q1
        n = math.hypot(x1 - x0, y1 - y0)
        nx, ny = -(y1 - y0) / n, (x1 - x0) / n
        return along(mat, [(x0 + nx * grow, y0 + ny * grow), (x1 + nx * grow, y1 + ny * grow), (x1 + nx * (grow + thick), y1 + ny * (grow + thick)), (x0 + nx * (grow + thick), y0 + ny * (grow + thick))], z0, z1, bevel)
    mix = lambda p, q, k: (p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k)
    t = [slab("graphite", [(-0.205, 0.0), (-0.205, 0.0120), (0.205, 0.0120), (0.205, 0.0)], 0.2120, bevel=0.0020)]
    inner = [(x * 0.80, max(0.0, y - 0.0160)) for x, y in line]
    for z in (-0.204, -0.158, 0.0, 0.204):      # ribs
        t.append(along("graphite", line + inner[::-1], z - 0.0065, z + 0.0065, 0.0016))
    t += [pipe("steel", [(x, y, -0.208), (x, y, 0.200)], 0.0042, side=(0, 1, 0), sides=6, n=1) for x, y in ((-0.0900, 0.0620), (0.0900, 0.0620), (-0.030, 0.0960), (0.030, 0.0960), (-0.0950, 0.0300), (0.0950, 0.0300))]
    for i in range(5):
        p, q = line[i], line[i + 1]
        t.append(shell(p, q, -0.0050, 0.0040, "graphite", -0.150, 0.2050, 0))        # the inner skin
        for k, (z0, z1) in enumerate(((-0.146, 0.0), (0.003, 0.2100))):
            if i in (1, 3):
                t += [shell(mix(p, q, 0.02), mix(p, q, 0.98), 0.0, 0.0070, "orange" if k else "enamel", z0, z1)]
            elif i == 2:
                t += [shell(mix(p, q, 0.01), mix(p, q, 0.485), 0.0, 0.0070, "enamel", z0, z1), shell(mix(p, q, 0.515), mix(p, q, 0.99), 0.0, 0.0070, "enamel", z0, z1)]
            else:
                t += [shell(mix(p, q, 0.06), mix(p, q, 0.97), 0.0, 0.0070, "enamel", z0, z1)]
    walls = [o for o in t if o.data.materials[0].name == "enamel"]
    for o, z in ((walls[0], -0.075), (walls[1], 0.075)):
        hole = [(z - 0.034, 0.0230), (z - 0.034, 0.0400), (z - 0.026, 0.0470), (z + 0.026, 0.0470), (z + 0.034, 0.0400), (z + 0.034, 0.0230), (z + 0.026, 0.0160), (z - 0.026, 0.0160)]
        cut([o], [slab("dark", hole, 0.03, x=-0.112, bevel=0.0)])
        t += [slab("glass", hole, 0.0040, x=-0.1085, bevel=0.0010)]
    t += [slab("dark", [(-0.150, 0.012), (-0.150, 0.050), (0.205, 0.050), (0.205, 0.012)], 0.0030, x=-0.1040, bevel=0)]
    for z in (-0.138, -0.010, 0.013, 0.200):
        for y in (0.010, 0.0480):
            t += screw((-0.1152, y, z), -1, 0.0034)
        t += [rod("steel", 0.1120, 0.1142, 0.0036, (x, 0, z), "y", 0.0008, 6) for x in (-0.054, 0.054)]
    t += [box("graphite", (0.0360, 0.0050, 0.0620), (0.0, 0.1140, 0.1060), 0.0016)] + [box("dark", (0.0040, 0.0060, 0.0500), (x, 0.1144, 0.1060), 0.0005) for x in (-0.010, 0.0, 0.010)]
    return lay(t)


def avionics():
    """A ship's flight computer: a graphite rack box with two handles, a coated display with a lit horizon, knobs and an orange guarded switch in front, circuit cards standing between white ribs on top. 306 mm wide, base at the origin."""
    body = box("graphite", (0.170, 0.0760, 0.262), (0.010, 0.0440, 0), 0.0036)
    cut([body], [box("dark", (0.1300, 0.0500, 0.2300), (0.0150, 0.0800, 0), 0.0020)])
    t = [body] + [box("rubber", (0.0260, 0.0080, 0.0260), (x, 0.0035, z), 0.0020) for x in (-0.050, 0.070) for z in (-0.105, 0.105)]
    face = slab("enamel", [(-0.153, 0.0140), (-0.147, 0.0080), (0.147, 0.0080), (0.153, 0.0140), (0.153, 0.0880), (0.147, 0.0940), (-0.147, 0.0940), (-0.153, 0.0880)], 0.0090, x=-0.0800, bevel=0.0022)
    show = [(-0.104, 0.0230), (-0.104, 0.0790), (-0.098, 0.0850), (0.018, 0.0850), (0.024, 0.0790), (0.024, 0.0230), (0.018, 0.0170), (-0.098, 0.0170)]
    cut([face], [slab("dark", show, 0.0100, x=-0.0850, bevel=0.0010)])
    rim = slab("graphite", [(-0.040 + (z + 0.040) * 1.09, 0.051 + (y - 0.051) * 1.12) for z, y in show], 0.0080, x=-0.0860, bevel=0.0018)
    cut([rim], [slab("dark", show, 0.05, x=-0.0850, bevel=0.0)])
    t += [face, rim, slab("glass", show, 0.0050, x=-0.0840, bevel=0.0010)]
    lit = lambda pts: slab("cyan", pts, 0.0012, x=-0.0867, bevel=0.0)
    t += [lit([(-0.092, 0.0420), (-0.092, 0.0444), (-0.056, 0.0504), (-0.056, 0.0480)]), lit([(-0.024, 0.0533), (-0.024, 0.0557), (0.012, 0.0617), (0.012, 0.0593)]), lit([(-0.050, 0.0430), (-0.040, 0.0530), (-0.030, 0.0430), (-0.030, 0.0400), (-0.040, 0.0495), (-0.050, 0.0400)])]
    t += [lit([(-0.040 - w, y), (-0.040 - w, y + 0.0020), (-0.040 + w, y + 0.0020), (-0.040 + w, y)]) for w, y in ((0.012, 0.0660), (0.007, 0.0730), (0.012, 0.0300), (0.007, 0.0235))]
    for z in (0.050, 0.084):
        t += [rod("graphite", -0.0835, -0.0990, 0.0125, (0, 0.0340, z), "x", 0.0016, 16), box("enamel", (0.0020, 0.0100, 0.0026), (-0.0992, 0.0390, z), 0.0004)]
    t += [box("cyan", (0.0020, 0.0040, 0.0140), (-0.0848, 0.0760, 0.044 + k * 0.0200), 0.0004) for k in range(2)] + [box("graphite", (0.0030, 0.0080, 0.0140), (-0.0850, 0.0630, 0.044 + k * 0.0200), 0.0010) for k in range(2)]
    t += [box("orange", (0.0120, 0.0220, 0.0170), (-0.0890, 0.0700, 0.0890), 0.0024)]
    for s in (-1, 1):
        t += [pipe("steel", [(-0.0800, 0.0220, s * 0.1230), (-0.1040, 0.0220, s * 0.1230), (-0.1080, 0.0300, s * 0.1230), (-0.1080, 0.0720, s * 0.1230), (-0.1040, 0.0800, s * 0.1230), (-0.0800, 0.0800, s * 0.1230)], 0.0048, side=(0, 0, 1), sides=7, n=2)]
        for y in (0.0170, 0.0850):
            t += screw((-0.0845, y, s * 0.1430), -1, 0.0036)
    for k in range(6):                                                              # cards, with their chips
        z = -0.0875 + k * 0.0350
        t += [box("board", (0.1240, 0.0720, 0.0026), (0.0150, 0.0760, z), 0.0004), box("brass", (0.0900, 0.0050, 0.0036), (0.0150, 0.1100, z), 0.0004)]
        t += [box("dark", (0.0220, 0.0180, 0.0050), (x, 0.0980 - 0.004 * (k % 2), z - 0.0030), 0.0008) for x in (-0.022, 0.012, 0.048)]
    t += [box("enamel", (0.0130, 0.0100, 0.2360), (x, 0.0860, 0), 0.0020) for x in (-0.0500, 0.0800)]
    return lay(t)


def panel():
    """A wall panel for benches and machines: a flat white sheet with cut corners over a graphite casing, louvres, a pull handle, six bolts, an orange quarter-turn latch. 329 mm wide, 160 mm high, base at the origin."""
    casing = slab("graphite", [(-0.1560, 0.0), (-0.1560, 0.1540), (0.1560, 0.1540), (0.1560, 0.0)], 0.0240, x=0.0060, bevel=0.0030)
    sheet = slab("enamel", [(-0.1645, 0.0180), (-0.1645, 0.1460), (-0.1505, 0.1600), (0.1505, 0.1600), (0.1645, 0.1460), (0.1645, 0.0180), (0.1505, 0.0040), (-0.1505, 0.0040)], 0.0090, x=-0.0100, bevel=0.0020)
    vent = [(-0.1200, 0.0320), (-0.1200, 0.1280), (-0.0100, 0.1280), (-0.0100, 0.0320)]
    door = [(0.0150, 0.0320), (0.0150, 0.1200), (0.0230, 0.1280), (0.1240, 0.1280), (0.1240, 0.0400), (0.1160, 0.0320)]
    cut([sheet], [slab("dark", vent, 0.10, bevel=0.0020)])
    gap = slab("dark", [(0.0695 + (z - 0.0695) * 1.05, 0.080 + (y - 0.080) * 1.06) for z, y in door], 0.0060, x=-0.0145, bevel=0.0005)
    cut([sheet], [gap])
    t = [casing, sheet, slab("enamel", door, 0.0060, x=-0.0135, bevel=0.0014)]
    for k in range(6):
        t.append(box("graphite", (0.0140, 0.0032, 0.1110), (-0.0085, 0.0410 + k * 0.0156, -0.0650), 0.0008, turn=(0, 0, 32)))
    t += [pipe("steel", [(-0.0150, 0.0560, 0.0420), (-0.0300, 0.0560, 0.0420), (-0.0340, 0.0610, 0.0420), (-0.0340, 0.0990, 0.0420), (-0.0300, 0.1040, 0.0420), (-0.0150, 0.1040, 0.0420)], 0.0050, side=(0, 0, 1), sides=8, n=2)]
    t += [rod("graphite", -0.0150, -0.0200, 0.0150, (0, 0.0800, 0.0980), "x", 0.0012, 18), box("orange", (0.0080, 0.0230, 0.0080), (-0.0225, 0.0800, 0.0980), 0.0018, turn=(32, 0, 0))]
    for z in (-0.1420, 0.0025, 0.1420):
        t += [bolt((-0.0143, y, z), -1, 0.0062, 0.0044) for y in (0.0210, 0.1440)]
    t += [box("steel", (0.0140, 0.0220, 0.0100), (-0.0100, y, 0.1290), 0.0016) for y in (0.0520, 0.1100)]
    # behind: two channels, their bolts and the latch's box
    t += [box("steel", (0.0060, 0.0180, 0.2800), (0.0200, y, 0), 0.0011) for y in (0.0300, 0.1250)] + [box("steel", (0.0050, 0.0800, 0.0180), (0.0195, 0.0775, -0.060), 0.0011), box("graphite", (0.0100, 0.0460, 0.0520), (0.0210, 0.0775, 0.0980), 0.0020)]
    t += [bolt((0.0225, y, z), 1, 0.0050, 0.0034) for y in (0.0300, 0.1250) for z in (-0.120, 0.120)]
    return lay(t)


ITEMS = {"prop.component." + f.__name__: f for f in (receiver, barrel, stock, grip, emitter, magazine, edge, plating, padding, harness, visor, drillhead, motor, engine, machinecore, wheels, chassis, hull, frame, panel, avionics)}

if __name__ == "__main__":
    build(ITEMS, __file__, 512)
