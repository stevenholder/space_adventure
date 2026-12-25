"""weapon.sidearm, the Pocket Pulser in the neutral look: off-white panels, one orange band, graphite frame.

blender --factory-startup -b --python-exit-code 1 -P art/tools/bpy/pulser.py -- HD.glb OUT.glb

HD.glb is Tripo Studio model 01a2abc2-1ad2-721d-844f-64c73306a887 (not in git),
decoded with `gltf-transform dequantize`. Points below are the gun's frame of
tools/gen_weapon.py: metres, -Z forward, +Y up, the firing fist round `grip`.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake_item as bi  # noqa: E402

SCALE = 0.25             # the source is 1 unit long
AT = (0.049, -0.0515)    # up and back: its grip lands on the old grip, its bore on y 0.107
# The source is wider than the hands' pose allows round the grip (28 mm).
WIDE, SLIM = 0.90, 0.80
SLIM_FROM, SLIM_TO = 0.085, 0.060

COLLAR = -0.0930         # the slide's front, behind the orange band
SPLIT = 0.1020           # the slide's belly
REAR, REAR_BELLY = 0.0510, 0.0825   # the back plate goes with it
BASE = (-0.0320, 0.0220, 14.0)      # the magazine's floor plate: y and z on its cut, and the cut's slope

NODES = {
    "grip": (0, 0.03, 0), "fore": (0, -0.015, -0.02), "mag": (0, -0.040, 0.030),
    "muzzle": (0, 0.107, -0.1765), "socket.muzzle": (0, 0.107, -0.1765),
    "sight": (0, 0.1465, 0.019), "front": (0, 0.1465, -0.079),
    "socket.optic": (0, 0.1345, -0.030), "socket.mag": (0, -0.044, 0.030),
}


def b(p):
    """The gun's frame to Blender's."""
    return Vector((p[0], -p[2], p[1]))


def neutral(rgb, orm):
    """The neutral make's paint: bronze metal to graphite, the light panels to an off-white enamel that is no metal."""
    c = rgb[:, :3]
    top, low = c.max(1), c.min(1)
    sat = (top - low) / (top + 1e-6)
    warm = (c[:, 0] >= c[:, 2]) * (1 - np.clip((sat - 0.50) / 0.15, 0, 1))     # the orange band and the cyan lamps stay
    grey = top[:, None] * np.array([0.955, 0.975, 1.0], "f")
    paint = np.clip((top - 0.62) / 0.12, 0, 1) * (1 - np.clip((sat - 0.16) / 0.08, 0, 1))
    metal = warm * (1 - paint)
    c[:] = c * (1 - 0.85 * metal[:, None]) + grey * (0.85 * metal[:, None])
    c *= (1 - 0.22 * metal)[:, None]
    orm[:, 2] *= 1 - paint
    orm[:, 1] = np.maximum(orm[:, 1], 0.55 * paint)
    orm[:, 1] = np.maximum(orm[:, 1], 0.38)


def smooth(a, c, v):
    k = min(1.0, max(0.0, (v - a) / (c - a)))
    return k * k * (3 - 2 * k)


def solid(name, mat, size, at, tilt=0.0, bevel=0.0012):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    o.name = name
    o.data.transform(Matrix.Translation(b(at)) @ Matrix.Rotation(math.radians(tilt), 4, "X") @ Matrix.Diagonal((size[0], size[2], size[1], 1)))
    m = o.modifiers.new("b", "BEVEL")
    m.width, m.segments = bevel, 2
    bpy.ops.object.modifier_apply(modifier="b")
    o.data.materials.append(mat)
    return o


def plain(name, colour, metal, rough, glow=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*colour, 1)
    p.inputs["Metallic"].default_value, p.inputs["Roughness"].default_value = metal, rough
    if glow:
        p.inputs["Emission Color"].default_value = (*glow, 1)
        p.inputs["Emission Strength"].default_value = 1.0
    return m


def main():
    hd, out = sys.argv[-2:]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=hd)
    src = next(o for o in bpy.data.objects if o.type == "MESH")
    src.data.transform(src.matrix_world)
    src.parent, src.matrix_world = None, Matrix()
    for v in src.data.vertices:
        x, y, z = v.co
        up = z * SCALE + AT[0]
        wide = SLIM + (WIDE - SLIM) * smooth(SLIM_TO, SLIM_FROM, up)
        v.co = (-x * SCALE * wide, -(y * SCALE + AT[1]), up)

    slope = math.radians(BASE[2])
    base_at, base_no = b((0, BASE[0], BASE[1])), Vector((0, math.sin(slope), math.cos(slope)))
    planes = [(b((0, SPLIT, 0)), Vector((0, 0, 1))), (b((0, REAR_BELLY, 0)), Vector((0, 0, 1))),
              (b((0, 0, COLLAR)), Vector((0, 1, 0))), (b((0, 0, REAR)), Vector((0, 1, 0))), (base_at, base_no)]

    def in_slide(c):
        return (c.z > SPLIT and -c.y > COLLAR) or (c.z > REAR_BELLY and -c.y > REAR)

    def in_cell(c):
        return (c - base_at).dot(base_no) < 0

    slide = bi.light(src, "slide", in_slide, planes, 3400)
    cell = bi.light(src, "cell", in_cell, planes, 500)
    frame = bi.light(src, "frame", lambda c: not in_slide(c) and not in_cell(c), planes, 5600)
    parts = [frame, slide, cell]
    bi.unwrap(parts)
    bi.bake(src, parts, 2048, 0.0012, grade=neutral,
            glow=lambda c: ((c[:, 1] > 0.30) & (c[:, 2] > 0.30) & (c[:, 0] < 0.55 * c[:, 1])).astype("f"))
    for o in parts:
        bi.activate(o)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(50))
    bpy.data.objects.remove(src)

    # What shows when the slide is back and the magazine is out.
    steel = plain("steel", (0.30, 0.29, 0.28), 0.9, 0.35)
    dark = plain("dark", (0.022, 0.021, 0.020), 0.5, 0.55)
    lamp = plain("lamp", (0.02, 0.30, 0.30), 0.0, 0.4, glow=(0.05, 0.85, 0.80))
    bi_frame = [solid("rail", dark, (0.024, 0.012, 0.135), (0, SPLIT - 0.0075, -0.026)),
                solid("barrel", steel, (0.017, 0.017, 0.080), (0, 0.112, -0.062), bevel=0.005)]
    bi_slide = [solid("bolt", dark, (0.026, 0.013, 0.100), (0, SPLIT + 0.0095, -0.0005))]
    for s in (-1, 1):
        bi_slide.append(solid("rear", dark, (0.0036, 0.0070, 0.006), (s * 0.0052, 0.1430, 0.016), bevel=0.0006))
        bi_slide.append(solid("dot", lamp, (0.0017, 0.0017, 0.0008), (s * 0.0052, 0.1445, 0.0193), bevel=0.0002))
    bi_slide += [solid("post", dark, (0.0030, 0.0070, 0.006), (0, 0.1430, -0.079), bevel=0.0006),
                 solid("dot", lamp, (0.0016, 0.0016, 0.0008), (0, 0.1447, -0.0757), bevel=0.0002)]
    bi_cell = [solid("stack", steel, (0.0185, 0.074, 0.027), (0, 0.004, 0.023), tilt=-16, bevel=0.002)]
    bi_cell += [solid("window", lamp, (0.0192, 0.005, 0.012), (0, 0.004 + k * 0.013, 0.023 - k * 0.0037), tilt=-16, bevel=0.0005)
                for k in (-1, 0, 1, 2)]

    root = bpy.data.objects.new("weapon", None)
    bpy.context.collection.objects.link(root)
    for name, main_part, extra in (("body", frame, bi_frame), ("pulserSlide", slide, bi_slide), ("pulserCell", cell, bi_cell)):
        bi.activate(*extra, main_part)
        bpy.ops.object.join()
        main_part.name = main_part.data.name = name
        main_part.parent = root   # origin at the gun's: the client sets the moving parts' positions outright
    for name, at in NODES.items():
        e = bpy.data.objects.new(name, None)
        bpy.context.collection.objects.link(e)
        e.location, e.parent = b(at), root
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_image_format="JPEG", export_jpeg_quality=92,
                              export_apply=True, export_animations=False)
    print("PULSER", {o.name: bi.tris(o) for o in root.children if o.type == "MESH"}, os.path.getsize(out) // 1024, "KB")


main()
