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
from parts import b, bake, box, cut, lathe, rod, tube  # noqa: E402

SCALE = 0.25             # the source is 1 unit long
AT = (0.049, -0.0515)    # up and back: its grip lands on the old grip, its bore on y 0.107
# The source is wider than the hands' pose allows round the grip (28 mm).
WIDE, SLIM = 0.90, 0.80
SLIM_FROM, SLIM_TO = 0.085, 0.060

COLLAR = -0.0930         # the slide's front, behind the orange band
CROWN = -0.1525          # ahead of here the muzzle is a turned ring, ours: the source's leans
SPLIT = 0.1020           # the slide's belly
REAR, REAR_BELLY = 0.0510, 0.0825   # the back plate goes with it
BASE = (-0.0320, 0.0220, 14.0)      # the magazine's floor plate: y and z on its cut, and the cut's slope

NODES = {
    "grip": (0, 0.03, 0), "fore": (0, -0.015, -0.02), "mag": (0, -0.040, 0.030),
    "muzzle": (0, 0.107, -0.1765), "socket.muzzle": (0, 0.107, -0.1765),
    "sight": (0, 0.1465, 0.019), "front": (0, 0.1465, -0.079),
    "socket.optic": (0, 0.1345, -0.030), "socket.mag": (0, -0.044, 0.030),
}


def soft(v, size, n=7):
    """A box blur over the square atlas."""
    v = v.reshape(size, size)
    for axis in (0, 1):
        v = sum(np.roll(v, d, axis) for d in range(-n, n + 1)) / (2 * n + 1)
    return v.ravel()


def neutral(rgb, orm, at):
    """The neutral make's paint: bronze metal to graphite, every light panel of the receiver and the grip to one off-white enamel."""
    c = rgb[:, :3]
    top, low = c.max(1), c.min(1)
    sat = (top - low) / (top + 1e-6)
    keep = np.clip((sat - 0.50) / 0.15, 0, 1)                    # the orange band and the cyan lamps
    size = int(len(top) ** 0.5)
    body = soft(top * (1 - keep), size)
    ahead, up = at[:, 1], at[:, 2]
    receiver = (ahead < 0.104) & ((ahead > -REAR) | (up < REAR_BELLY)) & (up > 0.066)
    white = np.clip((soft(np.where(sat < 0.2, top, 0), size) - 0.50) / 0.1, 0, 1)
    enamel = np.where(receiver, np.clip((body - 0.46) / 0.06, 0, 1), white) * (1 - keep) * np.clip((top - 0.26) / 0.12, 0, 1)
    flat = 0.80 * (0.72 + 0.28 * np.clip(top / np.maximum(body, 0.2), 0, 1.15))      # the wear stays, faint
    metal = (1 - keep) * (1 - enamel)
    grey = 0.72 * top[:, None] * np.array([0.975, 0.988, 1.0], "f")
    paint = flat[:, None] * np.array([1.0, 0.995, 0.965], "f")
    c[:] = c * keep[:, None] + grey * metal[:, None] + paint * enamel[:, None]
    orm[:, 2] *= 1 - enamel
    orm[:, 1] = np.maximum(orm[:, 1], 0.40) * (1 - enamel) + 0.52 * enamel


def smooth(a, c, v):
    k = min(1.0, max(0.0, (v - a) / (c - a)))
    return k * k * (3 - 2 * k)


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
              (b((0, 0, COLLAR)), Vector((0, 1, 0))), (b((0, 0, REAR)), Vector((0, 1, 0))), (base_at, base_no),
              (b((0, 0, CROWN)), Vector((0, 1, 0)))]

    def in_slide(c):
        return (c.z > SPLIT and -c.y > COLLAR) or (c.z > REAR_BELLY and -c.y > REAR)

    def in_cell(c):
        return (c - base_at).dot(base_no) < 0

    slide = bi.light(src, "slide", in_slide, planes, 3400)
    cell = bi.light(src, "cell", in_cell, planes, 500)
    frame = bi.light(src, "frame", lambda c: not in_slide(c) and not in_cell(c) and -c.y > CROWN, planes, 5600)
    parts = [frame, slide, cell]
    bi.unwrap(parts)
    bi.bake(src, parts, 2048, 0.0012, grade=neutral,
            glow=lambda c: ((c[:, 1] > 0.30) & (c[:, 2] > 0.30) & (c[:, 0] < 0.55 * c[:, 1])).astype("f"))
    for o in parts:
        bi.activate(o)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(50))
    bpy.data.objects.remove(src)

    # Built, not generated: the crown, the sights, and what shows when the slide is back and the magazine is out.
    y = NODES["muzzle"][1]
    crown = lathe("steel", [(CROWN + 0.004, 0.0205), (CROWN, 0.0215), (CROWN - 0.004, 0.0215), (CROWN - 0.006, 0.0232), (-0.1745, 0.0232),
                            (-0.1765, 0.0214), (-0.1765, 0.0168), (-0.1740, 0.0150), (-0.1500, 0.0150), (-0.1500, 0.0200)], at=(0, y, 0), sides=40)
    cut([crown], [box("dark", (0.0062, 0.0070, 0.0110), (0.0250 * math.sin(a), y + 0.0250 * math.cos(a), -0.1690), 0.0012, turn=(0, 0, -math.degrees(a)))
                  for a in (math.pi / 8 + n * math.pi / 4 for n in range(8))])
    built = {frame: [crown, rod("dark", -0.1290, -0.1310, 0.0160, (0, y, 0), "z", sides=24),
                     tube("cyan", -0.1300, -0.1316, 0.0098, 0.0078, y, 0.0002, sides=24), rod("steel", -0.1300, -0.1350, 0.0050, (0, y, 0), "z", 0.0012, 16),
                     tube("graphite", -0.0960, -0.1530, 0.0176, 0.0150, y, sides=24),
                     box("graphite", (0.024, 0.012, 0.135), (0, SPLIT - 0.0075, -0.026)),
                     tube("steel", -0.022, -0.102, 0.0092, 0.0050, 0.112, 0.0010, sides=24), tube("graphite", -0.022, -0.036, 0.0104, 0.0060, 0.112, sides=24)],
             slide: [box("graphite", (0.026, 0.013, 0.100), (0, SPLIT + 0.0095, -0.0005))],
             cell: [box("graphite", (0.0185, 0.074, 0.027), (0, 0.004, 0.023), 0.0024, turn=(-16, 0, 0)),
                    box("steel", (0.0150, 0.010, 0.0235), (0, 0.038, 0.0133), 0.0020, turn=(-16, 0, 0))]}
    line = NODES["sight"][1]
    built[slide] += [box("graphite", (0.0178, 0.0050, 0.0130), (0, line - 0.0078, 0.0140), 0.0014),
                     box("graphite", (0.0110, 0.0050, 0.0150), (0, line - 0.0078, -0.0780), 0.0014),
                     box("graphite", (0.0032, 0.0074, 0.0085), (0, line - 0.0037, -0.0785), 0.0007),
                     rod("cyan", -0.0746, -0.0739, 0.0010, (0, line - 0.0021, 0), "z", 0.0001)]
    for s in (-1, 1):
        built[slide] += [box("graphite", (0.0048, 0.0074, 0.0100), (s * 0.0060, line - 0.0037, 0.0140), 0.0009),
                         rod("cyan", 0.0186, 0.0193, 0.0010, (s * 0.0060, line - 0.0021, 0), "z", 0.0001)]
        built[cell] += [box("enamel", (0.0012, 0.056, 0.0170), (s * 0.0093, 0.006, 0.0224), 0.0005, turn=(-16, 0, 0))]
        built[cell] += [box("cyan", (0.0010, 0.0052, 0.0110), (s * 0.0098, 0.006 + n * 0.012, 0.0224 - n * 0.0034), 0.0003, turn=(-16, 0, 0)) for n in (-1.5, -0.5, 0.5, 1.5)]
    extras = []
    for part, more in built.items():
        bi.activate(*more)
        bpy.ops.object.join()
        o = bpy.context.object
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
        o.modifiers.new("tri", "TRIANGULATE")
        bpy.ops.object.modifier_apply(modifier="tri")
        extras.append(o)
    bi.unwrap(extras, 0.003)
    bake(extras, 1024)

    root = bpy.data.objects.new("weapon", None)
    bpy.context.collection.objects.link(root)
    for name, main_part, extra in zip(("body", "pulserSlide", "pulserCell"), parts, extras):
        bi.activate(extra, main_part)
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
