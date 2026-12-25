"""The jump, fall and landing of the player bodies, added to the SHIPPED files.

The Universal Animation Library's jump clips (tools/bpy/ual.py), for every hold:
`jump` (from take-off, as long as a jump on level ground hangs), `fall` (a loop)
and `land`, plain and as `<clip>_armed<class>`: the clip's legs under the still
upper body of that body's own `idle_armed<class>`.

The bodies' meshes are swapped after human.py bakes the other clips
(tools/colonists.mjs), so this works on the finished file: it adds these clips
(or replaces them) and leaves everything else as it was. Run from art/ after a
player body is rebuilt:

  blender -b --python-exit-code 1 --python tools/bpy/air.py [-- chars/player.glb ...]
"""
import json
import math
import os
import struct
import sys

import bpy
from mathutils import Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ual  # noqa: E402

BODIES = ("chars/player.glb", "chars/player_f.glb", "chars/ubc.glb", "chars/ubc_f.glb")
CLASSES = ("", "_pistol", "_melee", "_melee2h")
FPS = 30
JUMP = (0.07, 1.0)      # s of Jump_Start: the feet leave the ground .. ready to land (GDD "M1": 0.92 s in the air)
FALL_FPS = 10           # Jump_Loop only sways
LAND = (0.03, 0.87)     # s of Jump_Land: touch-down .. up again...
LAND_SECS = 0.45        # ...in this long
LAND_DEPTH = 0.45       # of its half-metre squat: the server's body does not crouch


class Glb:
    def __init__(self, path):
        raw = open(path, "rb").read()
        n = struct.unpack_from("<I", raw, 12)[0]
        self.path, self.json = path, json.loads(raw[20:20 + n])
        self.bin = bytearray(raw[28 + n:28 + n + self.json["buffers"][0]["byteLength"]])
        self.nodes = self.json["nodes"]

    def rows(self, i):
        a = self.json["accessors"][i]
        v = self.json["bufferViews"][a["bufferView"]]
        n = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[a["type"]]
        at, step = v.get("byteOffset", 0) + a.get("byteOffset", 0), v.get("byteStride", 4 * n)
        assert a["componentType"] == 5126, "float keys only"
        return [struct.unpack_from(f"<{n}f", self.bin, at + r * step) for r in range(a["count"])]

    def add(self, rows, kind):
        while len(self.bin) % 4:
            self.bin.append(0)
        at = len(self.bin)
        for r in rows:
            self.bin += struct.pack(f"<{len(r)}f", *r)
        self.json["bufferViews"].append({"buffer": 0, "byteOffset": at, "byteLength": len(self.bin) - at})
        acc = {"bufferView": len(self.json["bufferViews"]) - 1, "componentType": 5126, "count": len(rows), "type": kind}
        if kind == "SCALAR":
            acc["min"], acc["max"] = [rows[0][0]], [rows[-1][0]]
        self.json["accessors"].append(acc)
        return len(self.json["accessors"]) - 1

    def clip(self, name):
        return next(a for a in self.json["animations"] if a["name"] == name)

    def key(self, name, bone, path, at=0):
        clip = self.clip(name)
        for c in clip["channels"]:
            if c["target"]["path"] == path and self.nodes[c["target"]["node"]]["name"] == bone:
                return self.rows(clip["samplers"][c["sampler"]]["output"])[at]
        raise KeyError((name, bone, path))

    def drop(self, names):
        """Removes these clips and the keys only they used."""
        self.json["animations"] = [a for a in self.json["animations"] if a["name"] not in names]

    def compact(self):
        """Leaves out buffer views nothing points at (a replaced clip's keys)."""
        used_acc = set()
        for m in self.json.get("meshes", []):
            for p in m["primitives"]:
                used_acc |= set(p["attributes"].values()) | ({p["indices"]} if "indices" in p else set())
                for t in p.get("targets", []):
                    used_acc |= set(t.values())
        used_acc |= {s["inverseBindMatrices"] for s in self.json.get("skins", []) if "inverseBindMatrices" in s}
        for a in self.json["animations"]:
            for s in a["samplers"]:
                used_acc |= {s["input"], s["output"]}
        images = [i for i in self.json.get("images", []) if "bufferView" in i]
        used_view = {self.json["accessors"][i]["bufferView"] for i in used_acc} | {i["bufferView"] for i in images}
        out, view_at, views = bytearray(), {}, []
        for i, v in enumerate(self.json["bufferViews"]):
            if i not in used_view:
                continue
            while len(out) % 4:
                out.append(0)
            at = v.get("byteOffset", 0)
            view_at[i] = len(views)
            views.append({**v, "byteOffset": len(out)})
            out += self.bin[at:at + v["byteLength"]]
        acc_at, accs = {}, []
        for i, a in enumerate(self.json["accessors"]):
            if i in used_acc:
                acc_at[i] = len(accs)
                accs.append({**a, "bufferView": view_at[a["bufferView"]]})
        for m in self.json.get("meshes", []):
            for p in m["primitives"]:
                p["attributes"] = {k: acc_at[v] for k, v in p["attributes"].items()}
                if "indices" in p:
                    p["indices"] = acc_at[p["indices"]]
                if "targets" in p:
                    p["targets"] = [{k: acc_at[v] for k, v in t.items()} for t in p["targets"]]
        for s in self.json.get("skins", []):
            if "inverseBindMatrices" in s:
                s["inverseBindMatrices"] = acc_at[s["inverseBindMatrices"]]
        for a in self.json["animations"]:
            for s in a["samplers"]:
                s["input"], s["output"] = acc_at[s["input"]], acc_at[s["output"]]
        for i in images:
            i["bufferView"] = view_at[i["bufferView"]]
        self.json["accessors"], self.json["bufferViews"], self.bin = accs, views, out

    def save(self):
        self.compact()
        self.json["buffers"][0]["byteLength"] = len(self.bin)
        text = json.dumps(self.json, separators=(",", ":"), ensure_ascii=False).encode()
        text += b" " * (-len(text) % 4)
        data = bytes(self.bin) + b"\0" * (-len(self.bin) % 4)
        with open(self.path, "wb") as f:
            f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(data)))
            f.write(struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(data), b"BIN\0") + data)


def local(rt, B, n):
    """Bone n of a basis pose as its glTF node's (translation, rotation xyzw)."""
    q, loc = B[n]
    t = rt.rel[n].translation + rt.rel[n].to_quaternion() @ loc
    r = rt.rel[n].to_quaternion() @ q
    return tuple(t), (r.x, r.y, r.z, r.w)


def upper_of(glb, rt, clip):
    """The first frame of one of the body's own clips as a basis pose."""
    out = {}
    for n in rt.order:
        if n == "Root":
            out[n] = [Quaternion(), Vector()]
            continue
        x, y, z, w = glb.key(clip, n, "rotation")
        inv = rt.rel[n].to_quaternion().inverted()
        out[n] = [inv @ Quaternion((w, x, y, z)), inv @ (Vector(glb.key(clip, n, "translation")) - rt.rel[n].translation)]
    return out


def grounded(rt, B):
    """The pose moved so that its lowest foot is on the ground."""
    B["pelvis"][1] = B["pelvis"][1] - rt.Rq["pelvis"].inverted() @ Vector((0, 0, ual.lift(rt.fk(B), rt.contacts_t)))
    return B


def put(glb, rt, name, frames, fps):
    """One clip: the moving bones' keys, and for every other channel the first key of `idle`."""
    ref = glb.clip("idle")
    times = glb.add([(i / fps,) for i in range(len(frames))], "SCALAR")
    ends = glb.add([(0.0,), ((len(frames) - 1) / fps,)], "SCALAR")
    held, clip = {}, {"name": name, "channels": [], "samplers": []}
    for c in ref["channels"]:
        bone, path = glb.nodes[c["target"]["node"]]["name"], c["target"]["path"]
        rows = None
        if bone in rt.parent and bone != "Root" and path in ("rotation", "translation"):
            rows = [local(rt, B, bone)[path == "rotation"] for B in frames]
            if path == "rotation":
                for i in range(1, len(rows)):
                    if sum(a * b for a, b in zip(rows[i], rows[i - 1])) < 0:
                        rows[i] = tuple(-a for a in rows[i])
            if max(abs(a - b) for r in rows for a, b in zip(r, rows[0])) < 1e-5:
                rows = [rows[0]]
        else:
            rows = [glb.key("idle", bone, path)]
        if len(rows) == 1:
            k = (path, tuple(round(x, 6) for x in rows[0]))
            if k not in held:
                held[k] = glb.add(rows * 2, "VEC4" if path == "rotation" else "VEC3")
            sampler = {"input": ends, "output": held[k], "interpolation": "LINEAR"}
        else:
            sampler = {"input": times, "output": glb.add(rows, "VEC4" if path == "rotation" else "VEC3"), "interpolation": "LINEAR"}
        clip["samplers"].append(sampler)
        clip["channels"].append({"sampler": len(clip["samplers"]) - 1, "target": dict(c["target"])})
    glb.json["animations"].append(clip)


def body(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    rig.animation_data_clear()
    glb, lib = Glb(path), ual.Library()
    try:
        rt = ual.Retarget(lib, rig)
        # The file's own idle, baked again: the same pose, or the bones have moved under the library.
        mine, theirs = rt.frame(lib.sample("Idle_Loop", 0.0)), upper_of(glb, rt, "idle")
        off = max((math.degrees(2 * math.acos(min(1.0, abs(mine[n][0].normalized().dot(theirs[n][0].normalized()))))), n) for n in rt.order)
        print(f"AIR {path}: idle baked again is {off[0]:.2f} degrees off at most ({off[1]}), pelvis {(mine['pelvis'][1] - theirs['pelvis'][1]).length * 1000:.1f} mm")
        if off[0] > 2.0:
            raise SystemExit(f"{path}: the retarget no longer matches the shipped clips")

        def sampled(clip, a, b, n):
            return [lib.sample(clip, a + (b - a) * i / n) for i in range(n + 1)]
        sources = {
            "jump": (sampled("Jump_Start", *JUMP, round((JUMP[1] - JUMP[0]) * FPS)), FPS),
            "fall": (sampled("Jump_Loop", 0.0, lib.length("Jump_Loop"), round(lib.length("Jump_Loop") * FALL_FPS)), FALL_FPS),
            "land": (sampled("Jump_Land", *LAND, round(LAND_SECS * FPS)), FPS),
        }
        names = [c + s for c in sources for s in ("",) + tuple("_armed" + k for k in CLASSES)]
        glb.drop(names)
        for hold in (None,) + CLASSES:
            stand = upper_of(glb, rt, "idle" if hold is None else "idle_armed" + hold)
            for name, (samples, fps) in sources.items():
                frames = [rt.frame(S, None if hold is None else stand) for S in samples]
                if name == "land":
                    frames = [grounded(rt, ual.blend(stand, B, LAND_DEPTH)) for B in frames]
                if name == "fall":
                    frames[-1] = frames[0]
                put(glb, rt, name + ("" if hold is None else "_armed" + hold), frames, fps)
        size = os.path.getsize(path)
        glb.save()
        print(f"AIR {path}: {len(names)} clips, {(os.path.getsize(path) - size) / 1024:+.0f} kB")
    finally:
        lib.close()


for f in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else None) or [os.path.join(os.path.dirname(os.path.dirname(HERE)), b) for b in BODIES]:
    body(f)
