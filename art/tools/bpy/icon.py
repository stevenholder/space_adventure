"""An item's picture for the bags: 256 px, clear background, one light and one camera for the whole set.

blender --factory-startup -b --python-exit-code 1 -P art/tools/bpy/icon.py -- MODEL.glb art/icons/<item id>.png [yaw] [pitch] [stops]

Stops: more light for a dark item that would vanish against the bag.
tools/gen_icons.py draws vertex colours only; an item with textures comes here.
"""
import math
import sys

import bpy
from mathutils import Vector

SIZE, FILL = 256, 0.94

args = sys.argv[sys.argv.index("--") + 1:]
yaw, pitch = math.radians(float(args[2]) if len(args) > 2 else 38), math.radians(float(args[3]) if len(args) > 3 else 16)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=args[0])
s = bpy.context.scene
bpy.context.view_layer.update()
pts = [o.matrix_world @ v.co for o in s.objects if o.type == "MESH" for v in o.data.vertices]

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
s.collection.objects.link(cam)
s.camera = cam
# A gun points ahead (+Y here): seen from its left front, so it points left.
look = Vector((math.cos(yaw) * math.cos(pitch), -math.sin(yaw) * math.cos(pitch), -math.sin(pitch)))
turn = look.to_track_quat("-Z", "Y")
seen = [turn.inverted() @ p for p in pts]
lo, hi = [min(p[i] for p in seen) for i in range(3)], [max(p[i] for p in seen) for i in range(3)]
cam.rotation_euler = turn.to_euler()
cam.location = turn @ Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, hi[2] + 1))
cam.data.type, cam.data.clip_end = "ORTHO", 20
cam.data.ortho_scale = max(hi[0] - lo[0], hi[1] - lo[1]) / FILL


def sun(strength, x, y, colour, angle=12):
    o = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    o.data.energy, o.data.color, o.data.angle = strength, colour, math.radians(angle)
    o.rotation_euler = (turn.to_matrix() @ Vector((-x, -y, -1))).to_track_quat("-Z", "Y").to_euler()
    s.collection.objects.link(o)


sun(3.4, -0.7, 1.1, (1.0, 0.95, 0.88))      # key, upper left
sun(1.0, 1.3, 0.1, (0.75, 0.86, 1.0), 40)   # cool fill
w = bpy.data.worlds.new("w")
s.world, w.use_nodes = w, True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.62, 0.68, 0.76, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.8
s.render.engine, s.cycles.samples, s.cycles.use_denoising = "CYCLES", 96, False
s.render.film_transparent = True
s.render.resolution_x = s.render.resolution_y = SIZE
s.view_settings.view_transform = "Standard"
s.view_settings.exposure = float(args[4]) if len(args) > 4 else 0
s.render.image_settings.color_mode = "RGBA"
s.render.filepath = args[1]
bpy.ops.render.render(write_still=True)
