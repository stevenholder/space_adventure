"""The bags' pictures of the armor, from the finished models of char.player.

blender --factory-startup -b --python-exit-code 1 -P art/tools/bpy/armor_icon.py -- [asset id...]

A worn piece is spread out over a body: two gloves a metre and a half apart
fill a picture badly. Here the piece is posed for the picture only -- arms
down, the pair side by side -- and handed to icon.py, which has the one light
and camera of the whole set.
"""
import json
import math
import os
import subprocess
import sys
import tempfile

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.dirname(os.path.dirname(HERE))
# (yaw, pitch) of icon.py's camera: 90 is square on the front, 0 the wearer's left, -90 the back.
VIEW = {"helmet": (48, 8), "suit": (66, 6), "plate": (62, 8), "legs": (62, 6), "gloves": (90, 0), "boots": (38, 20), "pack": (-58, 14)}


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    rig.animation_data_clear()
    for b in rig.pose.bones:
        b.matrix_basis.identity()
    bpy.context.view_layer.update()
    return rig, [o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == rig]


def aim(rig, bone, to):
    """Turn a bone, and what hangs on it, to point along `to`."""
    b = rig.pose.bones[bone]
    turn = (b.tail - b.head).rotation_difference(Vector(to)).to_matrix().to_4x4()
    b.matrix = Matrix.Translation(b.head) @ turn @ Matrix.Translation(-b.head) @ b.matrix
    bpy.context.view_layer.update()


def freeze(meshes):
    """The posed meshes as plain ones, by name."""
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for o in meshes:
        m = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
        m.transform(o.matrix_world)
        out[o.name] = m
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    return out


def pose(asset, path):
    kind = "pack" if asset.startswith("pack.") else asset.split(".")[1]
    rig, meshes = load(path)
    ends = {s: rig.pose.bones["hand_" + s].matrix.copy() for s in "lr"}
    if kind == "suit":
        for s, x in (("l", -1), ("r", 1)):
            aim(rig, "upperarm_" + s, (0.20 * x, 0.02, -1))
            aim(rig, "lowerarm_" + s, (0.02 * x, 0.28, -1))
    got = freeze(meshes)
    side = lambda n, s: n.split("__")[0].endswith("_" + s)
    if kind == "gloves":
        # Fingers up; the left shows its back, the right stands behind it and shows its palm side.
        for s, x in (("l", -1), ("r", 1)):
            m = ends[s]
            up = (m.to_3x3() @ Vector((0, 1, 0))).normalized()
            out = Vector((x * 0.8, 0, 0.6))
            out = (out - up * out.dot(up)).normalized()
            basis = Matrix((up.cross(out), out, up)).to_4x4()                # up to Z, the back of the hand to +Y
            tilt = Matrix.Rotation(math.radians(-9 * x), 4, "Y") @ Matrix.Rotation(math.radians(16 * x), 4, "Z")
            at = Matrix.Translation((0.082 * x, 0, 0)) @ tilt @ basis @ Matrix.Translation(-m.translation)
            for n in got:
                if side(n, s):
                    got[n].transform(at)
    elif kind == "boots":
        for s, x in (("l", -1), ("r", 1)):
            mine = [n for n in got if side(n, s)]
            xs = [v.co.x for n in mine for v in got[n].vertices]
            at = Matrix.Translation((x * 0.085, 0.10 * (x < 0) - 0.05, 0)) @ Matrix.Rotation(math.radians(-7 * x), 4, "Z") @ Matrix.Translation((-(min(xs) + max(xs)) / 2, 0, 0))
            for n in mine:
                got[n].transform(at)
    elif kind == "legs":
        # Closed up from the belt down, so the parts fill the square.
        floor = None
        for row in (lambda n: n.startswith("pelvis"), lambda n: n.startswith("thigh"), lambda n: "knee" in n, lambda n: n.startswith("calf") and "knee" not in n):
            zs = [v.co.z for n in got if row(n) for v in got[n].vertices]
            down = 0 if floor is None else floor - 0.006 - max(zs)
            floor = min(zs) + down
            for n in got:
                if row(n):
                    x = 0.05 * (side(n, "r") - side(n, "l"))
                    got[n].transform(Matrix.Translation((x, 0, down)))
    elif kind == "suit":
        for n in got:
            if n.startswith("lowerarm"):
                got[n].transform(Matrix.Translation((0.06 * (side(n, "l") - side(n, "r")), 0, 0.10)))
    for n, m in got.items():
        bpy.context.scene.collection.objects.link(bpy.data.objects.new(n, m))
    return VIEW[kind]


rows = json.load(open(os.path.join(ART, "manifest.json")))["assets"]
want = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
rows = {a["id"]: a["file"] for a in rows if (a["id"].startswith("armor.") or a["id"] == "pack.scout") and "@" not in a["id"]}
for asset in want or sorted(rows):
    yaw, pitch = pose(asset, os.path.join(ART, rows[asset].replace(".glb", ".char.player.glb")))
    with tempfile.TemporaryDirectory() as tmp:
        glb = os.path.join(tmp, "posed.glb")
        bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB")
        subprocess.run([bpy.app.binary_path, "--factory-startup", "-b", "--python-exit-code", "1", "-P", os.path.join(HERE, "icon.py"), "--",
                        glb, os.path.join(ART, "icons", asset + ".png"), str(yaw), str(pitch)], check=True)
    print("icon", asset)
