"""The hand weapons (docs/visual/ITEM_SET.md): work gear in real steel, two of them powered. No source file.

ICON_VIEW="45 38" art/tools/items.sh melee items melee.dagger melee.sword ...     (a long thing fills its icon from corner to corner)

Frame: blade or haft along -Z out of the fist, edge +Y, `grip` = the origin, `muzzle` = the tip,
`fore` = a two-hander's second hand. The bodies' contact holds were solved on a 41 mm hilt (one hand)
and a 43 mm one (two hands): R1 and R2 are what the fingers close on, whatever the item.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake_item as bi  # noqa: E402
import parts  # noqa: E402
from parts import b, box, build, cut, lathe, paint, rod, screw, slab, tube  # noqa: E402

R1, R2 = 0.0202, 0.0215
SPACING = 0.18        # grip to fore: human.py's MELEE_SPACING
parts.PATCHY = True
parts.PAINTS.update({
    "oxide": ((0.040, 0.042, 0.046), (0.36, 0.36, 0.36), 0.70, 0.52, 0.32, 1100, 0.04),    # blackened blade steel
    "edge": ((0.55, 0.55, 0.54), (0.88, 0.88, 0.86), 0.95, 0.34, 0.20, 900, 0.03),         # fresh off the grinder
    # Held steel stands in shade with nothing to reflect: little metal and a light colour, or it is black at the eye.
    "ground": ((0.58, 0.58, 0.57), (0.86, 0.86, 0.84), 0.20, 0.38, 0.24, 900, 0.03),       # a bevel off the belt
    "flat": ((0.38, 0.385, 0.39), (0.62, 0.62, 0.61), 0.20, 0.46, 0.32, 900, 0.04),        # the milled face behind it
    "hull": ((0.60, 0.60, 0.57), (0.13, 0.135, 0.14), 0.01, 0.50, 0.42, 900, 0.03),        # the enamel after a hard life
    "tape": ((0.030, 0.031, 0.033), (0.085, 0.084, 0.080), 0.0, 0.86, 0.80, 2200, 0.50),   # friction tape
})


def scuffed(name):
    """The paint `name` with scratches down the blade in patches; `edge` and `ground` have the grinder's marks across it, `hull` big chips."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = paint(name)
    t = m.node_tree
    tint = next(n for n in t.nodes if n.type == "MIX" and n.data_type == "RGBA")
    wear = tint.inputs["Factor"].links[0].from_socket
    users = [link.to_socket for link in wear.links]

    def node(kind, op=None, **inputs):
        n = t.nodes.new(kind)
        if op:
            n.operation, n.use_clamp = op, True
        for k, v in inputs.items():
            n.inputs[k].default_value = v
        return n

    def noise(stretch, scale):
        v = t.nodes.new("ShaderNodeVectorMath")
        v.operation = "MULTIPLY"
        v.inputs[1].default_value = stretch
        t.links.new(t.nodes["at"].outputs["Object"], v.inputs[0])
        n = node("ShaderNodeTexNoise", Scale=scale, Detail=3.0)
        t.links.new(v.outputs[0], n.inputs["Vector"])
        return n.outputs["Fac"]

    def ramp(value, low, gain):
        a = node("ShaderNodeMath", "SUBTRACT")
        t.links.new(value, a.inputs[0])
        a.inputs[1].default_value = low
        g = node("ShaderNodeMath", "MULTIPLY")
        t.links.new(a.outputs[0], g.inputs[0])
        g.inputs[1].default_value = gain
        return g.outputs[0]

    def two(op, p, q):
        n = node("ShaderNodeMath", op)
        t.links.new(p, n.inputs[0])
        t.links.new(q, n.inputs[1])
        return n.outputs[0]
    if name in ("ground", "flat"):
        t.nodes["orm"].inputs[2].links[0].from_node.inputs["B"].default_value = 0.35
    if name in ("edge", "ground"):
        worn = two("MAXIMUM", wear, ramp(noise((1, 1, 0.05), 2200), 0.40, 2.2))
    else:         # Blender's Y runs down the blade
        worn = two("MAXIMUM", wear, two("MULTIPLY", ramp(noise((1, 0.05, 1), 520), 0.60, 5.0), ramp(noise((1, 0.5, 1), 30), 0.50, 5.0)))
    if name == "hull":
        worn = two("MAXIMUM", worn, two("MULTIPLY", ramp(noise((1, 0.6, 1), 120), 0.57, 22.0), ramp(noise((1, 1, 1), 25), 0.44, 8.0)))
    for s in users:
        t.links.new(worn, s)
    return m


parts.paint = lambda name: scuffed(name) if name in ("oxide", "edge", "ground", "flat", "steel", "hull") else paint(name)     # the kit's own shapes too


# ---- shapes a blade needs ----------------------------------------------------

def mesh(name, bm, mats):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(parts.paint(m))
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    bi.activate(o)
    return o


def forged(rows, mats, chamfer=0.0):
    """Steel as a sheet of side-view lines from back to edge: each row is [(z, y, half thickness)], every row as long
    as the next; `mats[i]` paints from row i to i+1, a line where the paint changes is a hard grind line."""
    if chamfer:
        def ends(row):
            out = [row[0][:2] + (max(row[0][2] - chamfer, 0.0002),)]
            for p, q in ((row[0], row[1]), (row[-1], row[-2])):
                n = math.hypot(q[0] - p[0], q[1] - p[1])
                out.append(tuple(p[i] + (q[i] - p[i]) * min(chamfer / n, 0.45) for i in range(3)))
            return [out[0], out[1], *row[1:-1], out[2], row[-1][:2] + (max(row[-1][2] - chamfer, 0.0002),)]
        rows = [ends(r) for r in rows]
    bm, n, names = bmesh.new(), len(rows[0]), list(dict.fromkeys(mats))
    side = [[[bm.verts.new(b((s * h, y, z))) for z, y, h in row] for row in rows] for s in (-1, 1)]

    def face(vs, m):
        bm.faces.new(vs).material_index = names.index(m)
    for g in side:
        for i, m in enumerate(mats):
            for k in range(n - 1):
                face((g[i][k], g[i][k + 1], g[i + 1][k + 1], g[i + 1][k]), m)
    p, q = side
    for i, m in ((0, mats[0]), (-1, mats[-1])):
        for k in range(n - 1):
            face((p[i][k], p[i][k + 1], q[i][k + 1], q[i][k]), m)
    for i, m in enumerate(mats):
        for k in (0, -1):
            face((p[i][k], p[i + 1][k], q[i + 1][k], q[i][k]), m)
    for g in side:
        for i in range(1, len(mats)):
            if mats[i] != mats[i - 1]:
                for k in range(n - 1):
                    bm.edges.get((g[i][k], g[i][k + 1])).smooth = False
    return mesh("forged", bm, names)


def curve(points, n):
    """`n` points along a smooth line through `points`, evenly spaced."""
    fine, m = [], 24
    pts = [points[0], *points, points[-1]]
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1:i + 3]
        for k in range(m):
            t = k / m
            fine.append(tuple(0.5 * (2 * d1 + (d2 - d0) * t + (2 * d0 - 5 * d1 + 4 * d2 - d3) * t * t + (3 * d1 - d0 - 3 * d2 + d3) * t ** 3)
                              for d0, d1, d2, d3 in zip(p0, p1, p2, p3)))
    fine.append(tuple(points[-1]))
    run = [0.0]
    for p, q in zip(fine, fine[1:]):
        run.append(run[-1] + math.dist(p, q))
    out, j = [], 0
    for k in range(n):
        want = run[-1] * k / (n - 1)
        while j < len(run) - 2 and run[j + 1] < want:
            j += 1
        f = (want - run[j]) / max(run[j + 1] - run[j], 1e-12)
        out.append(tuple(a + (c - a) * min(max(f, 0), 1) for a, c in zip(fine[j], fine[j + 1])))
    return out


def inset(line, d):
    """A side-view line moved `d` to its right as it runs (from an edge into the steel when it runs from the hilt to the tip)."""
    out = []
    for i, p in enumerate(line):
        dirs = [(Vector(q) - Vector(r)).normalized() for r, q in ((line[i - 1], p) if i else (None, None), (p, line[i + 1]) if i + 1 < len(line) else (None, None)) if r]
        m = sum(dirs, Vector((0, 0))).normalized()
        k = d / max(m.dot(dirs[0]), 0.5)
        out.append((p[0] - m.y * k, p[1] + m.x * k))
    return out


def at_h(line, h):
    return [(z, y, h(z) if callable(h) else h) for z, y in line]


def haft(mat, stations, sides=24, power=2.3):
    """A handle along z: (z, half width x, half height y, centre y) stations of a rounded section, closed at both ends."""
    bm, rings = bmesh.new(), []
    for z, rx, ry, *c in stations:
        ring = []
        for i in range(sides):
            a = 2 * math.pi * (i + 0.5) / sides
            x, y = math.cos(a), math.sin(a)
            ring.append(bm.verts.new(b((rx * math.copysign(abs(x) ** (2 / power), x), (c[0] if c else 0) + ry * math.copysign(abs(y) ** (2 / power), y), z))))
        rings.append(ring)
    for p, q in zip(rings, rings[1:]):
        for i in range(sides):
            bm.faces.new((p[i], p[(i + 1) % sides], q[(i + 1) % sides], q[i]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    return mesh("haft", bm, [mat])


def ribbed(z0, z1, r, pitch=0.0125, deep=0.0014, flare=0.0):
    """A rubber sleeve with moulded rings from z0 (front) to z1 (back)."""
    n = round((z1 - z0) / pitch)
    step = (z1 - z0) / n
    st = [(z0, r - 0.0030, r - 0.0030)]
    for k in range(n):
        z, e = z0 + k * step, r + flare * (k / (n - 1)) ** 3
        st += [(z + step * u, e - d, e - d) for u, d in ((0.10, deep if k else 0.0015), (0.22, 0), (0.80, 0), (0.92, deep))]
    return haft("rubber", st + [(z1, st[-1][1] - 0.0010, st[-1][2] - 0.0010)], 20, 2.15)


def wrap(z0, z1, r, pitch=0.0150, thick=0.0011, squash=(1.0, 1.0), sides=20):
    """Tape wound from z0 back to z1, each turn over the last: a raised lip, then flat down to the turn below."""
    turns = (z1 - z0) / pitch - 1.15
    n = int(turns * sides)
    bm, prev = bmesh.new(), None
    for k in range(n + 1):
        a, z = 2 * math.pi * k / sides, z0 + pitch * k / sides
        lap = r - thick + 0.0004 * math.sin(k * 0.61) * math.sin(k * 0.143)      # wound by hand
        ring = [bm.verts.new(b((e * math.cos(a) * squash[0], e * math.sin(a) * squash[1], z + u * pitch)))
                for u, e in ((0.0, lap - 0.0010), (0.0, lap + thick * 0.75), (0.07, lap + thick), (0.95, lap + thick * 0.55), (1.15, lap - 0.0010))]
        if prev:
            for i in range(len(ring)):
                j = (i + 1) % len(ring)
                bm.faces.new((prev[i], prev[j], ring[j], ring[i]))
        else:
            bm.faces.new(ring)
        prev = ring
    bm.faces.new(prev)
    return mesh("wrap", bm, ["tape"])


def pipe(mat, points, r, n=14, sides=8):
    """A cable or a bent bar through `points` (x, y, z)."""
    line = [b(p) for p in curve(points, n)]
    bm, rings, up = bmesh.new(), [], None
    for i, p in enumerate(line):
        d = (line[min(i + 1, n - 1)] - line[max(i - 1, 0)]).normalized()
        up = (up - d * up.dot(d)).normalized() if up else d.orthogonal().normalized()
        side = d.cross(up)
        rings.append([bm.verts.new(p + r * (math.cos(a) * up + math.sin(a) * side)) for a in (2 * math.pi * (j + 0.5) / sides for j in range(sides))])
    for p, q in zip(rings, rings[1:]):
        for i in range(sides):
            bm.faces.new((p[i], p[(i + 1) % sides], q[(i + 1) % sides], q[i]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    return mesh("pipe", bm, [mat])


def crisp(made):
    """Cut the meshes apart where two paints meet, so each gets its own island and the line between them stays sharp in the atlas."""
    for o in made:
        if len(o.data.materials) > 1:
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bmesh.ops.split_edges(bm, edges=[e for e in bm.edges if len({f.material_index for f in e.link_faces}) > 1])
            bm.to_mesh(o.data)
            bm.free()
    return made


def both(make):
    return make(-1) + make(1)


def bolt(at, side, r=0.0060):
    """A hex bolt on a washer, standing out of a side face."""
    x = at[0]
    return [lathe("steel", [(-0.001 * side, r * 1.45), (side * 0.0010, r * 1.45), (side * 0.0014, r * 1.35), (side * 0.0014, 0)], at=at, axis="x", sides=16, closed=False),
            lathe("steel", [(0, r), (side * r * 0.75, r), (side * r * 0.92, r * 0.84), (side * r * 0.92, 0)], at=(x + side * 0.0013, at[1], at[2]), axis="x", sides=6, closed=False)]


# ---- the six -------------------------------------------------------------------

def shiv():
    """Shiv: 1-handed blade, 0.38 m. A strip torn off a hull, its paint and rivet holes still on it, one side ground to an edge, the end bound in friction tape under a hose clamp. Blade along -Z, edge +Y; nodes `grip` (origin), `muzzle` (tip)."""
    edge = [(-0.066, 0.0185), (-0.100, 0.0200), (-0.140, 0.0215), (-0.180, 0.0215), (-0.215, 0.0222), (-0.250, 0.0215), (-0.2620, 0.0185), (-0.2860, 0.0050), (-0.3100, -0.0080), (-0.3281, -0.0185)]
    spine = [(-0.066, -0.0165), (-0.100, -0.0180), (-0.1420, -0.0175), (-0.1500, -0.0145), (-0.1900, -0.0150), (-0.1980, -0.0190), (-0.2350, -0.0195), (-0.2430, -0.0175), (-0.2800, -0.0185), (-0.3160, -0.0205)]     # torn, not cut
    burnt, grind = inset(edge, 0.0165), inset(edge, 0.0125)
    burnt[-1], burnt[-2], grind[-1], grind[-2] = (-0.3140, -0.0195), (-0.3010, -0.0165), (-0.3175, -0.0193), (-0.3040, -0.0140)
    grind = [(z, y + 0.0010 * math.sin(i * 2.4)) for i, (z, y) in enumerate(grind)]
    blade = forged([at_h(spine, 0.0017), at_h([(z, y + 0.0010) for z, y in spine], 0.0025), at_h(burnt, 0.0025), at_h(grind, 0.0024), at_h(edge, 0.0003)], ["hull", "hull", "oxide", "edge"], 0.0008)
    holes = [rod("dark", -0.02, 0.02, 0.0036, (0, -0.0055, z), "x", 0, 16) for z in (-0.118, -0.158)]
    nicks = [slab("edge", [(z - 0.0022, y + 0.004), (z, y - 0.0022), (z + 0.0030, y + 0.004)], 0.02, bevel=0.0001) for z, y in ((-0.176, 0.0215), (-0.187, 0.0216), (-0.236, 0.0219))]
    cut([blade], holes + nicks)
    t = [blade, slab("steel", [(-0.080, 0.0150), (-0.080, -0.0130), (0.0490, -0.0130), (0.0519, -0.0100), (0.0519, 0.0100), (0.0460, 0.0145)], 0.0046, bevel=0.0010)]
    cut([t[-1]], [rod("dark", -0.02, 0.02, 0.0030, (0, 0, 0.0455), "x", 0, 12)])
    # the hull's own stripe, and a rivet left in its hole
    t += both(lambda s: [slab("graphite", [(-0.0880, -0.0165), (-0.0960, 0.0030), (-0.1040, 0.0030), (-0.0960, -0.0165)], 0.0006, x=s * 0.0025, bevel=0.0001)])
    t += both(lambda s: [lathe("steel", [(0, 0.0048), (s * 0.0012, 0.0042), (s * 0.0018, 0.0020), (s * 0.0018, 0)], at=(s * 0.0024, -0.0055, -0.200), axis="x", sides=14, closed=False)])
    t += [haft("rubber", [(-0.0740, 0.0120, 0.0170), (-0.0720, 0.0165, 0.0195), (-0.066, 0.0175, 0.0200), (-0.050, 0.0182, 0.0182), (0.0440, 0.0184, 0.0190), (0.0475, 0.0160, 0.0168)], 20),
          wrap(-0.0660, 0.0480, 0.0198, 0.0140, squash=(0.97, 1.02))]
    # hose clamp: a band, its screw box
    t += [tube("orange", -0.0560, -0.0670, 0.0212, 0.0190, 0, 0.0005, sides=28), box("steel", (0.0100, 0.0070, 0.0130), (0.0, -0.0238, -0.0615), 0.0014),
          rod("steel", -0.0100, 0.0110, 0.0030, (0, -0.0240, -0.0615), "x", 0.0006, 12)]
    cut([t[-1]], [box("dark", (0.0030, 0.0010, 0.0100), (0.0110, -0.0240, -0.0615), 0)])
    return crisp(t), dict(grip=(0, 0, 0), muzzle=(0, 0, -0.3281))


def cutlass():
    """Cutlass: 1-handed machete, 0.95 m. Broad milled blade that widens to the front, a wide ground bevel, a dark fuller under the spine, a saw on its back, rubber handle, an orange knuckle bow. Blade along -Z, edge +Y; nodes `grip` (origin), `muzzle` (tip)."""
    edge = curve([(-0.112, 0.0190), (-0.150, 0.0205), (-0.300, 0.0310), (-0.480, 0.0520), (-0.620, 0.0720), (-0.710, 0.0790), (-0.775, 0.0650), (-0.8170, 0.0260), (-0.8332, -0.0130)], 34)
    spine = curve([(-0.112, -0.0190), (-0.300, -0.0230), (-0.600, -0.0260), (-0.740, -0.0260), (-0.790, -0.0250), (-0.8240, -0.0215)], 34)
    grind = inset(edge, 0.0225)
    grind[-1], grind[-2] = (-0.8200, -0.0165), (-0.8110, -0.0080)

    def h(z):
        return 0.0029 - 0.0009 * max(0, (-z - 0.40) / 0.43)
    blade = forged([at_h(spine, lambda z: h(z) - 0.0009), at_h([(z, y + 0.0012) for z, y in spine], h), at_h(grind, h), at_h(edge, 0.0003)], ["flat", "flat", "ground"], 0.0008)

    def back(z):
        return -0.0190 - 0.0040 * min(1, (-z - 0.112) / 0.188) - 0.0030 * max(0, min(1, (-z - 0.3) / 0.3))
    teeth = [slab("flat", [(z - 0.0075, back(z) - 0.004), (z - 0.0003, back(z) + 0.0062), (z + 0.0020, back(z) - 0.004)], 0.02, bevel=0.0001) for z in (-0.232 - 0.0105 * k for k in range(17))]
    cut([blade], teeth + [rod("dark", -0.02, 0.02, 0.0060, (0, 0.0020, -0.755), "x", 0, 20)])
    cut([blade], [slab("oxide", [(-0.200, -0.0085), (-0.206, -0.0055), (-0.560, -0.0045), (-0.570, -0.0080), (-0.560, -0.0115), (-0.206, -0.0115)], 0.0040, x=s * 0.0040, bevel=0.0008) for s in (-1, 1)]
        + [slab("oxide", [(z, -0.0170), (z - 0.0120, 0.0110), (z - 0.0190, 0.0110), (z - 0.0070, -0.0170)], 0.0040, x=s * 0.0038, bevel=0.0006) for s in (-1, 1) for z in (-0.600, -0.622, -0.644)])
    t = [blade]
    # moulded handle, a beak at the end so it stays in the hand
    st = [(-0.104, 0.0125, 0.0165, 0.0), (-0.101, 0.0160, 0.0205, 0.0), (-0.090, 0.0180, 0.0215, 0.0), (-0.070, 0.0192, 0.0200, 0.0), (-0.045, 0.0198, 0.0198, 0.0), (0.045, 0.0198, 0.0198, 0.0),
          (0.066, 0.0194, 0.0205, 0.001), (0.084, 0.0190, 0.0245, 0.0045), (0.100, 0.0180, 0.0275, 0.0075), (0.112, 0.0155, 0.0260, 0.0095), (0.1168, 0.0110, 0.0200, 0.0100)]
    grip = haft("rubber", st, 28, 2.5)
    cut([grip], [tube("rubber", z - 0.0011, z + 0.0011, 0.030, 0.0188, 0, 0, sides=28) for z in (-0.052 + 0.0088 * k for k in range(13))])
    t.append(grip)
    t += both(lambda s: [lathe("steel", [(0, 0.0052), (s * 0.0010, 0.0048), (s * 0.0014, 0.0030), (s * 0.0014, 0)], at=(s * 0.0180, y, z), axis="x", sides=16, closed=False) for z, y in ((-0.082, 0), (0.0800, 0.0030))])
    # guard plate and the bow over the knuckles
    plate = slab("graphite", [(-0.1040, -0.0300), (-0.1090, -0.0360), (-0.1150, -0.0300), (-0.1170, 0.0600), (-0.1110, 0.0720), (-0.1050, 0.0660)], 0.0420, bevel=0.0020)
    t.append(plate)
    bow = [(-0.1100, 0.0620), (-0.0980, 0.0705), (-0.0600, 0.0720), (0.0400, 0.0680), (0.0820, 0.0600), (0.1000, 0.0450), (0.1060, 0.0300)]
    outer = curve(bow, 16)
    inner = inset(outer, -0.0044)
    strap = slab("orange", outer + inner[::-1], 0.0200, bevel=0.0012)
    cut([strap], [box("dark", (0.0060, 0.05, 0.0200), (0, 0.070, z), 0.0020) for z in (-0.050, -0.018, 0.014)])
    t.append(strap)
    t += both(lambda s: screw((s * 0.0210, 0.0500, -0.1110), s, 0.0024) + screw((s * 0.0210, -0.0270, -0.1105), s, 0.0024))
    t.append(slab("steel", [(-0.108, 0.0230), (-0.134, 0.0210), (-0.140, 0.0160), (-0.140, -0.0160), (-0.134, -0.0210), (-0.108, -0.0230)], 0.0120, bevel=0.0024))
    return crisp(t), dict(grip=(0, 0, 0), muzzle=(0, 0, -0.8332))



def hatchet():
    """Hatchet: 1-handed axe, 0.62 m. Forged bearded head with a hammer poll, orange cheeks with a slot through them and a wide ground bevel, wedged on a white glass-fibre haft, rubber grip. Haft along -Z, edge +Y; nodes `grip` (origin), `muzzle` (tip)."""
    n = 15

    def row(z0, z1, y, h, bulge=0.0):
        return [(z0 + (z1 - z0) * k / (n - 1), y + bulge * (1 - (2 * k / (n - 1) - 1) ** 2), h) for k in range(n)]
    edge = curve([(-0.4800, 0.1200), (-0.4780, 0.1260), (-0.4550, 0.1370), (-0.4150, 0.1410), (-0.3660, 0.1350), (-0.3300, 0.1230), (-0.3260, 0.1150)], n)
    grind = curve([(-0.4740, 0.0850), (-0.4720, 0.0890), (-0.4530, 0.0980), (-0.4150, 0.1010), (-0.3780, 0.0960), (-0.3520, 0.0890), (-0.3490, 0.0830)], n)
    head = forged([row(-0.4640, -0.4000, -0.0500, 0.0130), row(-0.4670, -0.3970, -0.0475, 0.0155), row(-0.4670, -0.3970, -0.0370, 0.0155), row(-0.4600, -0.4040, -0.0330, 0.0105),
                   row(-0.4600, -0.4040, -0.0270, 0.0105), row(-0.4640, -0.4000, -0.0210, 0.0185), row(-0.4650, -0.3980, 0.0, 0.0215), row(-0.4640, -0.3990, 0.0210, 0.0180), row(-0.4620, -0.4000, 0.0430, 0.0105),
                   row(-0.4640, -0.3900, 0.0600, 0.0086), at_h(grind, 0.0074), at_h(edge, 0.0003)],
                  ["ground", "ground", "oxide", "oxide", "oxide", "flat", "flat", "flat", "orange", "orange", "ground"], 0.0016)
    cut([head], [slab("dark", [(-0.4480, 0.0450), (-0.4530, 0.0520), (-0.4550, 0.0760), (-0.4500, 0.0810), (-0.4020, 0.0790), (-0.3960, 0.0730), (-0.4060, 0.0500), (-0.4120, 0.0450)], 0.05, bevel=0.0012)])
    t = [head]
    t.append(haft("enamel", [(-0.4775, 0.0100, 0.0150), (-0.4755, 0.0120, 0.0170), (-0.4000, 0.0125, 0.0175), (-0.3300, 0.0125, 0.0170), (-0.2200, 0.0122, 0.0165), (-0.1400, 0.0135, 0.0170), (-0.1000, 0.0150, 0.0172), (-0.0900, 0.0140, 0.0140), (0.0500, 0.0140, 0.0140)], 24))
    t.append(slab("steel", [(-0.4800, 0.0110), (-0.4800, -0.0110), (-0.4600, -0.0090), (-0.4600, 0.0090)], 0.0038, bevel=0.0006))
    # a dark inlay down each cheek of the haft, notched every inch
    t += both(lambda s: [slab("graphite", [(-0.1220, -0.0040), (-0.1220, 0.0040), (-0.3300, 0.0050), (-0.3380, 0.0), (-0.3300, -0.0050)], 0.0030, x=s * 0.0122, bevel=0.0008)]
              + [box("enamel", (0.0010, 0.0050, 0.0016), (s * 0.0137, 0, -0.1600 - k * 0.0254), 0.0003) for k in range(7)])
    # grip: ribbed where the fingers lie, flared and hooked at the end
    grip = haft("rubber", [(-0.1040, 0.0145, 0.0170), (-0.1010, 0.0180, 0.0200), (-0.0900, 0.0192, 0.0205), (-0.0600, 0.0200, 0.0202), (0.0480, 0.0200, 0.0202), (0.0750, 0.0195, 0.0215, -0.0010), (0.1000, 0.0195, 0.0260, -0.0045),
                           (0.1200, 0.0200, 0.0310, -0.0085), (0.1330, 0.0190, 0.0310, -0.0100), (0.1400, 0.0140, 0.0240, -0.0100)], 28, 2.4)
    cut([grip], [tube("rubber", z - 0.0012, z + 0.0012, 0.030, 0.0187, 0, 0, sides=28) for z in (-0.058 + 0.0098 * k for k in range(12))] + [rod("dark", -0.05, 0.05, 0.0048, (0, -0.0170, 0.1180), "x", 0, 16)])
    t.append(grip)
    t += [haft("steel", [(-0.3850, 0.0140, 0.0190), (-0.3830, 0.0158, 0.0208), (-0.3560, 0.0158, 0.0208), (-0.3540, 0.0140, 0.0190)], 24)]
    t += both(lambda s: screw((s * 0.0156, 0.0, -0.3695), s, 0.0030))
    t += [haft("graphite", [(-0.3990, 0.0150, 0.0200), (-0.3970, 0.0172, 0.0222), (-0.3880, 0.0160, 0.0210), (-0.3860, 0.0140, 0.0190)], 24)]
    return crisp(t), dict(grip=(0, 0, 0), muzzle=(0, 0, -0.4800))


def greatsword():
    """Greatsword: 2-handed powered blade, 1.45 m. A salvage yard's plate cutter: slotted graphite spine, a lit channel behind the steel edge, white root covers, orange clamp, power cell in the pommel. Blade along -Z, edge +Y; nodes `grip` (origin), `fore` (0, 0, 0.18), `muzzle` (tip)."""
    edge = [(-0.150, 0.060), (-0.350, 0.060), (-0.550, 0.060), (-0.750, 0.060), (-0.950, 0.060), (-1.0700, 0.060), (-1.1250, 0.0095), (-1.1687, -0.0305)]
    spine = [(-0.150, -0.058), (-0.350, -0.058), (-0.550, -0.058), (-0.750, -0.058), (-0.950, -0.058), (-1.0400, -0.058), (-1.1000, -0.058), (-1.1400, -0.058)]

    def line(d):
        r = inset(edge, d)
        r[-1] = (-1.1687 + 0.90 * d, -0.0305 - 0.66 * d)     # the lines end on the clipped tip
        return r
    f = 0.62
    rows = [at_h(spine, 0.0050), at_h([(z, y + 0.003) for z, y in spine], 0.0078), at_h(line(0.0290 * f + 0.012), 0.0078), at_h(line(0.0280 * f + 0.0095), 0.0046), at_h(line(0.0215), 0.0046), at_h(line(0.0190), 0.0068), at_h(line(0), 0.0003)]
    blade = forged(rows, ["graphite", "graphite", "graphite", "cyan", "steel", "edge"], 0)
    slots = [slab("dark", [(z, -0.044), (z - 0.010, -0.018), (z - 0.010, -0.004), (z - 0.002, 0.004), (z - 0.108, 0.004), (z - 0.120, -0.010), (z - 0.120, -0.034), (z - 0.108, -0.044)], 0.05, bevel=0.0012) for z in (-0.500, -0.655, -0.810, -0.965)]
    cut([blade], slots)
    t = [blade]

    def side(s):
        cover = slab("enamel", [(-0.160, -0.0520), (-0.160, 0.0240), (-0.440, 0.0240), (-0.470, 0.0060), (-0.482, -0.0520)], 0.0050, x=s * 0.0098, bevel=0.0018)
        cut([cover], [slab("dark", [(-0.215 - k * 0.022, -0.036), (-0.224 - k * 0.022, 0.006), (-0.233 - k * 0.022, 0.006), (-0.224 - k * 0.022, -0.036)], 0.02, x=s * 0.0125, bevel=0.0010) for k in range(5)])
        r = [cover, slab("graphite", [(-0.350, -0.0360), (-0.350, 0.0080), (-0.430, 0.0080), (-0.448, -0.0040), (-0.452, -0.0360)], 0.0020, x=s * 0.0124, bevel=0.0008),
             slab("cyan", [(-0.362, 0.0000), (-0.362, -0.0040), (-0.412, -0.0040), (-0.412, 0.0000)], 0.0010, x=s * 0.0136, bevel=0.0003)]
        for z, y in ((-0.176, 0.0150), (-0.176, -0.0430), (-0.452, -0.0440), (-0.432, 0.0160), (-0.338, 0.0160), (-0.338, -0.0440)):
            r += screw((s * 0.0123, y, z), s, 0.0032)
        for z in (-0.6375, -0.7925, -0.9475):
            r += [slab("graphite", [(z + 0.012, -0.050), (z + 0.006, 0.010), (z - 0.006, 0.010), (z - 0.000, -0.050)], 0.0030, x=s * 0.0085, bevel=0.0009)] + screw((s * 0.0100, -0.0440, z + 0.0045), s, 0.0026)
        return r
    t += both(side)
    # housing: the blade's root, wide enough to stop a hand
    house = slab("graphite", [(-0.0760, -0.0300), (-0.0860, -0.0680), (-0.1100, -0.0760), (-0.1640, -0.0760), (-0.1740, -0.0660), (-0.1740, 0.0640), (-0.1640, 0.0760), (-0.1180, 0.0760), (-0.0900, 0.0560), (-0.0760, 0.0300)], 0.0440, bevel=0.0050, segments=3)
    cut([house], [slab("dark", [(-0.092 - k * 0.0095, 0.034), (-0.097 - k * 0.0095, 0.052), (-0.101 - k * 0.0095, 0.052), (-0.096 - k * 0.0095, 0.034)], 0.012, x=s * 0.0220, bevel=0.0008) for s in (-1, 1) for k in range(5)])
    t.append(house)
    t += both(lambda s: [slab("enamel", [(-0.0880, -0.0560), (-0.0880, 0.0230), (-0.0980, 0.0270), (-0.1440, 0.0270), (-0.1440, -0.0660), (-0.1080, -0.0660)], 0.0040, x=s * 0.0232, bevel=0.0014),
                         slab("graphite", [(-0.0980, -0.0400), (-0.0980, -0.0100), (-0.1340, -0.0100), (-0.1340, -0.0400)], 0.0020, x=s * 0.0250, bevel=0.0008)]
              + [box("cyan", (0.0010, 0.0180, 0.0040), (s * 0.0262, -0.0250, -0.1060 - k * 0.0100), 0.0003) for k in range(3)]
              + screw((s * 0.0252, 0.0170, -0.1350), s, 0.0030) + screw((s * 0.0252, -0.0570, -0.1350), s, 0.0030) + screw((s * 0.0252, 0.0160, -0.0980), s, 0.0030))
    band = slab("orange", [(-0.1500, -0.0790), (-0.1500, 0.0790), (-0.1530, 0.0820), (-0.1650, 0.0820), (-0.1680, 0.0790), (-0.1680, -0.0790), (-0.1650, -0.0820), (-0.1530, -0.0820)], 0.0500, bevel=0.0040)
    t += [band] + both(lambda s: bolt((s * 0.0250, 0.0520, -0.1590), s, 0.0042) + bolt((s * 0.0250, -0.0520, -0.1590), s, 0.0042))
    # grip: two sleeves and a collar between the hands
    t += [ribbed(-0.0720, 0.0800, R2, flare=0.0008), ribbed(0.1000, 0.2330, R2, flare=0.0010), haft("graphite", [(-0.0780, 0.0170, 0.0170), (0.2400, 0.0170, 0.0170)], 20),
          tube("steel", 0.0780, 0.1020, 0.0236, 0.0150, 0, 0.0014, sides=28), tube("graphite", -0.0700, -0.0780, 0.0270, 0.0150, 0, 0.0020, sides=28)]
    t += [lathe("graphite", [(0.2320, 0), (0.2320, 0.0230), (0.2345, 0.0262), (0.2470, 0.0262), (0.2485, 0.0236), (0.2560, 0.0236), (0.2575, 0.0262), (0.2690, 0.0262), (0.2715, 0.0240), (0.2715, 0)], sides=32, closed=False),
          tube("cyan", 0.2488, 0.2557, 0.0246, 0.0200, 0, 0.0004, sides=28), lathe("steel", [(0.2700, 0), (0.2700, 0.0215), (0.2790, 0.0215), (0.2813, 0.0190), (0.2813, 0.0100), (0.2790, 0.0085), (0.2790, 0)], sides=28, closed=False)]
    return crisp(t), dict(grip=(0, 0, 0), muzzle=(0, 0, -1.1687), fore=(0, 0, SPACING))


def cleaver():
    """Cleaver: 2-handed double-bitted axe, 1.10 m. Two bits cut from hull plate, paint still on, bolted through a steel clamp to a graphite haft with a taped grip. Haft along -Z, edges +Y and -Y; nodes `grip` (origin), `fore` (0, 0, 0.18), `muzzle` (tip)."""
    n = 15

    def bit(s, drop):
        def line(points):
            return curve([(z, s * y) for z, y in points], n)
        def edge(d):
            return line([(-0.5180 + (z + 0.5180) * (1 - 5.0 * d), y - d - (drop if z > -0.5 else 0)) for z, y in
                         ((-0.6582, 0.1500), (-0.6500, 0.1580), (-0.6000, 0.1740), (-0.5200, 0.1810), (-0.4400, 0.1760), (-0.3850, 0.1620), (-0.3780, 0.1540))])
        rows = [at_h(line([(-0.5800, 0.0200), (-0.5000, 0.0200), (-0.4200, 0.0200)]), 0.0048), at_h(line([(-0.5850, 0.0750), (-0.5000, 0.0720), (-0.4150, 0.0750)]), 0.0048),
                at_h(edge(0.0320), 0.0048), at_h(edge(0.0270), 0.0047), at_h(edge(0), 0.0003)]
        o = forged(rows, ["hull", "hull", "oxide", "ground"], 0.0010)
        cut([o], [rod("dark", -0.03, 0.03, 0.0130, (0, s * 0.1100, -0.5000), "x", 0, 24)] + [rod("dark", -0.03, 0.03, 0.0070, (0, s * 0.1080, z), "x", 0, 16) for z in (-0.5400, -0.4600)])
        return o
    t = [bit(1, 0), bit(-1, 0.004)]

    def side(s):
        plate = slab("graphite", [(-0.5900, -0.0480), (-0.5900, 0.0480), (-0.5700, 0.0760), (-0.5340, 0.0820), (-0.5180, 0.0660), (-0.4820, 0.0660), (-0.4660, 0.0820), (-0.4300, 0.0760), (-0.4100, 0.0480),
                                  (-0.4100, -0.0480), (-0.4300, -0.0760), (-0.4660, -0.0820), (-0.4820, -0.0660), (-0.5180, -0.0660), (-0.5340, -0.0820), (-0.5700, -0.0760)], 0.0070, x=s * 0.0084, bevel=0.0020)
        r = [plate, slab("steel", [(-0.5950, -0.0190), (-0.5950, 0.0190), (-0.5870, 0.0240), (-0.4130, 0.0240), (-0.4000, 0.0180), (-0.4000, -0.0180), (-0.4130, -0.0240), (-0.5870, -0.0240)], 0.0120, x=s * 0.0150, bevel=0.0040, segments=3)]
        for z in (-0.5520, -0.4480):
            for y in (-0.0600, 0.0600):
                r += bolt((s * 0.0119, y, z), s, 0.0078)
        for z in (-0.5600, -0.5000, -0.4400):
            r += bolt((s * 0.0210, 0, z), s, 0.0056)
        return r
    t += both(side)
    t += [box("steel", (0.0300, 0.0420, 0.0120), (0, 0, -0.5950), 0.0030)]
    # haft
    t += [haft("graphite", [(-0.4100, 0.0165, 0.0190), (-0.4020, 0.0185, 0.0225), (-0.3820, 0.0185, 0.0225), (-0.3760, 0.0160, 0.0195), (-0.1500, 0.0160, 0.0195), (-0.1100, 0.0185, 0.0195), (0.3700, 0.0190, 0.0190), (0.4100, 0.0190, 0.0190)], 24),
          haft("rubber", [(-0.3700, 0.0165, 0.0200), (-0.3670, 0.0190, 0.0228), (-0.2900, 0.0190, 0.0228), (-0.2870, 0.0165, 0.0200)], 24)]
    cut([t[-1]], [tube("rubber", z - 0.0014, z + 0.0014, 0.032, 0.0185, 0, 0, sides=24) for z in (-0.3520, -0.3400, -0.3280, -0.3160, -0.3040)])
    t += [wrap(-0.0900, 0.3600, R2, 0.0225, 0.0012), haft("orange", [(-0.1120, 0.0200, 0.0210), (-0.1100, 0.0226, 0.0232), (-0.0880, 0.0226, 0.0232), (-0.0860, 0.0200, 0.0210)], 24)]
    t += both(lambda s: screw((s * 0.0224, 0, -0.0990), s, 0.0034))
    t += [lathe("steel", [(0.3420, 0.0180), (0.3420, 0.0225), (0.3440, 0.0240), (0.3900, 0.0245), (0.4150, 0.0290), (0.4340, 0.0290), (0.4418, 0.0230), (0.4418, 0)], sides=28, closed=False)]
    cut([t[-1]], [rod("dark", -0.05, 0.05, 0.0065, (0, 0, 0.4180), "x", 0, 18)])
    return crisp(t), dict(grip=(0, 0, 0), muzzle=(0, 0, -0.6582), fore=(0, 0, SPACING))


def maul():
    """Maul: 2-handed powered hammer, 1.20 m. A pile driver's head on a haft: eight-sided steel faces, a lit drive ring behind each, white housing, orange collar, power lead up the haft. Haft along -Z, faces +Y and -Y; nodes `grip` (origin), `fore` (0, 0, 0.18), `muzzle` (tip)."""
    c = -0.5000
    t = []
    for s in (-1, 1):
        def ring(profile, mat, sides=8, closed=False):
            return lathe(mat, [(s * y, r) for y, r in profile], at=(0, 0, c), axis="y", sides=sides, closed=closed)
        t += [ring([(0.0600, 0), (0.0600, 0.0640), (0.0640, 0.0690), (0.0780, 0.0690), (0.0820, 0.0650), (0.0820, 0)], "graphite"),
              ring([(0.0810, 0), (0.0810, 0.0500), (0.1090, 0.0500), (0.1090, 0)], "cyan", 16),
              ring([(0.1080, 0), (0.1080, 0.0640), (0.1130, 0.0700), (0.1290, 0.0700), (0.1310, 0.0680), (0.1350, 0.0680), (0.1370, 0.0700), (0.1760, 0.0700), (0.1760, 0)], "steel"),
              ring([(0.1755, 0), (0.1755, 0.0700), (0.1840, 0.0690), (0.1960, 0.0590), (0.1980, 0.0550), (0.1980, 0)], "edge")]
        for k in range(8):       # ribs that carry the blow over the lit ring
            a = (k + 0.5) * math.pi / 4
            t.append(box("graphite", (0.0110, 0.0300, 0.0110), (0.0560 * math.cos(a), s * 0.0950, c + 0.0560 * math.sin(a)), 0.0020, turn=(0, -math.degrees(a), 0)))
    house = slab("graphite", [(c - 0.0720, -0.0620), (c - 0.0720, 0.0620), (c + 0.0720, 0.0620), (c + 0.0720, -0.0620)], 0.1120, bevel=0.0100, segments=3)
    t.append(house)

    def side(s):
        shell = slab("enamel", [(c - 0.0660, -0.0500), (c - 0.0660, 0.0500), (c - 0.0560, 0.0580), (c + 0.0560, 0.0580), (c + 0.0660, 0.0500), (c + 0.0660, -0.0500), (c + 0.0560, -0.0580), (c - 0.0560, -0.0580)], 0.0080, x=s * 0.0570, bevel=0.0024)
        cut([shell], [slab("dark", [(c - 0.0460, y - 0.0045), (c - 0.0500, y), (c - 0.0460, y + 0.0045), (c - 0.0060, y + 0.0045), (c - 0.0020, y), (c - 0.0060, y - 0.0045)], 0.0120, x=s * 0.0610, bevel=0.0012) for y in (-0.034, -0.017, 0, 0.017, 0.034)])
        r = [shell, slab("graphite", [(c + 0.0080, -0.0360), (c + 0.0080, 0.0360), (c + 0.0440, 0.0360), (c + 0.0500, 0.0300), (c + 0.0500, -0.0300), (c + 0.0440, -0.0360)], 0.0030, x=s * 0.0612, bevel=0.0010)]
        r += [slab("cyan", [(c + 0.0170, y - 0.0050), (c + 0.0170, y + 0.0050), (c + 0.0410, y + 0.0050), (c + 0.0410, y - 0.0050)], 0.0012, x=s * 0.0628, bevel=0.0004) for y in (-0.0180, 0, 0.0180)]
        for z in (c - 0.0560, c + 0.0560):
            for y in (-0.0460, 0.0460):
                r += screw((s * 0.0610, y, z), s, 0.0042)
        return r
    t += both(side)
    t += [box("steel", (0.0800, 0.0760, 0.0180), (0, 0, c - 0.0780), 0.0050), box("graphite", (0.0460, 0.0460, 0.0140), (0, 0, c - 0.0880), 0.0040)]
    t += [rod("steel", c - 0.0930, c - 0.0940, 0.0110, (0, 0, 0), "z", 0.0002, 6)]
    # neck: a socket, the orange collar, the haft
    t += [lathe("graphite", [(c + 0.0650, 0), (c + 0.0650, 0.0440), (c + 0.0760, 0.0440), (c + 0.0860, 0.0340), (c + 0.1500, 0.0300), (c + 0.1530, 0.0270), (c + 0.1530, 0)], sides=8, closed=False),
          tube("orange", c + 0.1080, c + 0.1330, 0.0370, 0.0250, 0, 0.0022, sides=28)]
    t += both(lambda s: bolt((s * 0.0360, 0, c + 0.1205), s, 0.0050))
    t += [haft("graphite", [(c + 0.1400, 0.0190, 0.0190), (0.5700, 0.0190, 0.0190)], 18, 2.0)]
    t += [pipe("rubber", [(0, -0.0480, c + 0.0660), (0, -0.0500, c + 0.0900), (0, -0.0430, c + 0.1400), (0, -0.0290, c + 0.1850), (0, -0.0240, c + 0.2300), (0, -0.0235, -0.1500), (0, -0.0205, -0.1000)], 0.0046, 18)]
    t += [tube("steel", z, z + 0.0100, 0.0215, 0.0185, 0, 0.0008, sides=18) for z in (-0.2500, -0.1700)] + [box("steel", (0.0120, 0.0100, 0.0100), (0, -0.0245, z + 0.0050), 0.0024) for z in (-0.2500, -0.1700)]
    t += [ribbed(-0.1050, 0.0800, R2, 0.0185), ribbed(0.1000, 0.3100, R2, 0.0190, flare=0.0010), tube("steel", 0.0780, 0.1020, 0.0232, 0.0180, 0, 0.0014, sides=28)]
    t += [tube("graphite", 0.3080, 0.3260, 0.0245, 0.0180, 0, 0.0020, sides=28)]
    t += [lathe("graphite", [(0.5150, 0.0180), (0.5150, 0.0220), (0.5180, 0.0260), (0.5480, 0.0260), (0.5500, 0.0240), (0.5570, 0.0240), (0.5590, 0.0270), (0.5920, 0.0290), (0.6000, 0.0270), (0.6060, 0.0200), (0.6060, 0)], sides=28, closed=False),
          tube("cyan", 0.5503, 0.5567, 0.0248, 0.0200, 0, 0.0004, sides=28)]
    return crisp(t), dict(grip=(0, 0, 0), muzzle=(0, 0, -0.5940), fore=(0, 0, SPACING))


ITEMS = {"melee.dagger": shiv, "melee.sword": cutlass, "melee.axe": hatchet, "melee.greatsword": greatsword, "melee.greataxe": cleaver, "melee.hammer": maul}

if __name__ == "__main__":
    build(ITEMS, __file__)
