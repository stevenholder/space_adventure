"""Everything a player body does besides standing, running, fighting and dying,
added to the SHIPPED files: the jump, crouch, slide, roll, climb, what the hands
do (throw, use, reach, work), lying incapacitated, dragging, and the emotes
(docs/MOVES.md "3. Clips" lists the names).

The motion is the Universal Animation Library's (tools/bpy/ual.py), cut, timed
and put on the ground here. `<clip>_armed<class>` is the clip's legs under the
still upper body of that body's own `idle_armed<class>`. No clip travels: the
server moves the body. Dragging has no library clip and is composed below.

The bodies' meshes are swapped after human.py bakes the other clips
(tools/colonists.mjs), so this works on the finished file: it adds these clips
(or replaces them) and leaves everything else as it was. Run from art/ after a
player body is rebuilt:

  blender -b --python-exit-code 1 --python tools/bpy/moves.py [-- chars/player.glb ...]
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
CROUCH_SPEED = 2.0      # m/s (MOVES.md 4): the walk's cycle is timed for its feet to keep this pace
CROUCH_LEAN = 20        # degrees an armed body bends at the waist, its chest still upright
CROUCH_RISE = 0.6       # of the way up from the library's crouched back, empty-handed
ROLL = (0.05, 1.12)     # s of Roll: pushing off .. up in a crouch
ROLL_HOP = 0.15         # of the height its dive has over the ground
MOVE_SECS = 0.7         # the server's roll and climb: 14 ticks
CLIMB_UP = 8 / 14       # of the climb the server lifts the feet; the rest it moves them forward...
CLIMB_FAR = 0.6         # ...this far (m), while the library's climber rises and goes evenly
DRAG_SPEED = 1.6        # m/s, backward
DRAG_STEP = 0.45        # of the walk's foot lift and roll
HOLD_AT = (0.20, 0.42, 0.46)    # m: the wrists of the one who drags, a palm over the shoulders held: to each side, ahead, up
DRAG_HOLD = 1.0         # m: the server keeps the held body this far off (MOVES.md 6), its shoulders in those hands
JAB = (0.0, 0.13, 0.0)           # m from the right shoulder's joint: in, ahead, up; where the left hand uses a thing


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


def put(glb, rt, name, frames, fps, still=1e-5):
    """One clip: the moving bones' keys, and for every other channel the first key of `idle`.
    A channel that changes less than `still` gets one key."""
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
            if max(abs(a - b) for r in rows for a, b in zip(r, rows[0])) < still:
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


def turned(rt, B, bone, axis, deg):
    """The pose with `bone`, and all it carries, turned about an armature axis (+x bends back)."""
    W, p = rt.world_q(B), rt.parent[bone]
    out = {n: [q.copy(), v.copy()] for n, (q, v) in B.items()}
    out[bone][0] = (W[p] @ rt.Rq[p].inverted() @ rt.Rq[bone]).inverted() @ Quaternion(axis, math.radians(deg)) @ W[bone]
    return out


def reach(rt, B, chain, to, pole):
    """Two-bone IK: the end of `chain` at `to`, its middle toward `pole`."""
    up, low, end = chain
    W = rt.fk(B)
    a, b, c = (W[n].translation for n in chain)
    l1, l2 = (b - a).length, (c - b).length
    d = to - a
    if d.length > 0.985 * (l1 + l2):
        d = d.normalized() * 0.985 * (l1 + l2)
    along, side = d.normalized(), Vector(pole)
    side = (side - along * side.dot(along)).normalized()
    x = (l1 * l1 - l2 * l2 + d.length_squared) / (2 * d.length)
    knee = a + along * x + side * math.sqrt(max(0.0, l1 * l1 - x * x))
    for bone, tip, want in ((up, low, knee), (low, end, a + d)):
        W = rt.fk(B)
        q = (W[tip].translation - W[bone].translation).rotation_difference(want - W[bone].translation)
        B = turned(rt, B, bone, q.axis, math.degrees(q.angle))
    return B


def moved(rt, B, by):
    out = {n: [q.copy(), v.copy()] for n, (q, v) in B.items()}
    out["pelvis"][1] = out["pelvis"][1] + rt.Rq["pelvis"].inverted() @ Vector(by)
    return out


class Skin:
    """The body as drawn, to lay it on the ground by."""

    def __init__(self, rig, rt):
        self.rig, self.rt = rig, rt
        self.meshes = [o for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers)]

    def span(self, B):
        """(lowest, highest) z of the pose."""
        for n in self.rt.order:
            p = self.rig.pose.bones[n]
            p.rotation_mode = "QUATERNION"
            p.rotation_quaternion, p.location = B[n]
        dg = bpy.context.evaluated_depsgraph_get()
        z = []
        for o in self.meshes:
            m = o.evaluated_get(dg).data
            row = (o.matrix_world @ v.co for v in m.vertices)
            z += [v.z for v in row]
        return min(z), max(z)

    def laid(self, B, hop=0.0):
        """The pose on the ground, whatever touches it first; `hop`: how much of its height over it stays."""
        low = self.span(B)[0]
        return moved(self.rt, B, (0, 0, -low + (hop * low if low > 0 else 0)))


def closed(frames, over):
    """A piece of a longer clip as a loop: its last `over` frames ease into its first."""
    n = len(frames) - 1
    for i in range(n - over, n + 1):
        w = (i - n + over) / over
        frames[i] = ual.blend(frames[i], frames[0], w * w * (3 - 2 * w))
    return frames


def lying(rt, lib, breath=0.0):
    """On the back, head to -Y (behind the way it faces), arms beside it."""
    B = rt.frame(lib.sample("LayToIdle", 0.0))
    B = turned(rt, B, "spine_02", (1, 0, 0), -breath)
    B = turned(rt, B, "neck_01", (1, 0, 0), breath)
    return B


def dragged(rt, lib, skin, u):
    """Pulled by the shoulders: the back off the ground, head and arms hanging, the legs trailing."""
    a = 2 * math.pi * u
    B = lying(rt, lib)
    B = turned(rt, B, "pelvis", (0, 1, 0), 3 * math.sin(a))
    for bone, deg in (("spine_01", 12), ("spine_02", 10), ("spine_03", 6), ("neck_01", 4), ("head", 10)):
        B = turned(rt, B, bone, (1, 0, 0), -deg if not bone.startswith(("neck", "head")) else deg)
    B = turned(rt, B, "head", (0, 0, 1), 8 * math.sin(a + 0.6))
    for s, sx in (("l", -1), ("r", 1)):
        B = turned(rt, B, "thigh_" + s, (0, 0, 1), 3 * math.sin(a - 0.8) + 2 * sx)
        B = turned(rt, B, "thigh_" + s, (1, 0, 0), 5 + 1.5 * math.sin(a + sx))
        B = turned(rt, B, "calf_" + s, (1, 0, 0), -7)
    B = skin.laid(B)
    W = rt.fk(B)
    B = moved(rt, B, (0, HOLD_AT[1] - DRAG_HOLD - (W["upperarm_l"].translation.y + W["upperarm_r"].translation.y) / 2, 0))
    W = rt.fk(B)
    for s, sx in (("l", -1), ("r", 1)):
        S = W["upperarm_" + s].translation
        at = Vector((S.x + sx * (0.13 + 0.02 * math.sin(a + sx)), S.y + 0.44, 0.095))
        B = reach(rt, B, ("upperarm_" + s, "lowerarm_" + s, "hand_" + s), at, (sx, 0, -0.5))
    return skin.laid(B)


def bend(rt, S):
    """How much further than the least this body bends for its arms to reach HOLD_AT (0 .. 1)."""
    for i in range(21):
        W = rt.fk(dragging(rt, S, i / 20))
        off = max((W["hand_" + s].translation - Vector((sx * HOLD_AT[0], *HOLD_AT[1:]))).length for s, sx in (("l", -1), ("r", 1)))
        if off < 0.03:
            break
    print(f"MOVES drag: bent {i / 20:.2f}, hands {off * 100:.1f} cm off the hold")
    return i / 20


def dragging(rt, S, deep, sway=0.0):
    """Bent over what the hands hold at HOLD_AT, on the legs of the sample S with the knees bent."""
    B = rt.frame(S)
    W, feet, flat = rt.fk(B), {}, {}
    for s in "lr":      # short, low steps: a reversed walk kicks its heels up behind
        at, rest = W["foot_" + s].translation, rt.R["foot_" + s].translation.z
        feet[s] = Vector((at.x, at.y, rest + (at.z - rest) * DRAG_STEP))
        flat[s] = rt.Rq["foot_" + s].slerp(W["foot_" + s].to_quaternion(), DRAG_STEP)
    B = moved(rt, B, (0, -0.16, -0.15 - 0.15 * deep))
    B = turned(rt, B, "pelvis", (1, 0, 0), -24 - 14 * deep)
    for s in "lr":
        B = reach(rt, B, ("thigh_" + s, "calf_" + s, "foot_" + s), feet[s], (0, 1, 0))
        q = flat[s] @ rt.world_q(B)["foot_" + s].inverted()
        B = turned(rt, B, "foot_" + s, q.axis, math.degrees(q.angle))
    for bone, deg in (("spine_01", 8), ("spine_02", 12), ("spine_03", 10 + 8 * deep + sway), ("neck_01", -14), ("head", -12)):
        B = turned(rt, B, bone, (1, 0, 0), -deg)
    for s, sx in (("l", -1), ("r", 1)):
        x, y, z = HOLD_AT
        B = reach(rt, B, ("upperarm_" + s, "lowerarm_" + s, "hand_" + s), Vector((sx * x, y, z)), (sx * 0.7, -0.6, 0.2))
    return grounded(rt, B)


def use(rt, frames, fps):
    """The library only holds the thing out: bring it to the other shoulder, press, and back."""
    out, n = [], len(frames) - 1
    for i, B in enumerate(frames):
        u, W = i / n, rt.fk(B)
        w = max(0.0, min(1.0, (u - 0.08) / 0.27, (0.95 - u) / 0.27))
        w = w * w * (3 - 2 * w)
        press = 0.05 * (1 - min(1.0, max(0.0, abs(u - 0.5) - 0.06) / 0.08))
        x, y, z = JAB
        S = W["upperarm_r"].translation
        to = W["hand_l"].translation.lerp(Vector((S.x - x, S.y + y + 0.05 - press, S.z + z)), w)
        out.append(reach(rt, B, ("upperarm_l", "lowerarm_l", "hand_l"), to, (-1, 0.1, -0.6)))
    return out, fps


def clips(glb, rt, lib, skin):
    """{name: (frames, fps)} and, per clip with armed holds, the maker of its frames for a hold."""
    def times(clip, a=0.0, b=None, secs=None, fps=20):
        b = lib.length(clip) if b is None else b
        n = max(1, round((secs or b - a) * fps))
        return [lib.sample(clip, a + (b - a) * i / n) for i in range(n + 1)], n / (secs or b - a)

    def plain(clip, **k):
        S, fps = times(clip, **k)
        return [rt.frame(s) for s in S], fps

    def loop(clip, **k):
        frames, fps = plain(clip, **k)
        frames[-1] = frames[0]
        return frames, fps

    out, idle = {}, rt.frame(lib.sample("Idle_Loop", 0.0))

    # Moves.
    S, fps = times("Slide_Loop", fps=8)
    out["slide"] = ([skin.laid(rt.frame(s)) for s in S], fps)
    out["slide"][0][-1] = out["slide"][0][0]
    S, fps = times("Roll", *ROLL, secs=MOVE_SECS, fps=FPS)
    out["roll"] = ([skin.laid(rt.frame(s), ROLL_HOP) for s in S], fps)
    S, fps = times("ClimbUp_1m", secs=MOVE_SECS, fps=FPS)
    frames, n = [], len(S) - 1
    for i, s in enumerate(S):
        u = i / n
        far = CLIMB_FAR * (max(0.0, (u - 0.3) / 0.7) - max(0.0, (u - CLIMB_UP) / (1 - CLIMB_UP)))
        B = moved(rt, rt.frame(s), (0, far, u - min(1.0, u / CLIMB_UP)))
        w = max(0.0, (u - 0.75) / 0.25)
        frames.append(ual.blend(B, idle, w * w * (3 - 2 * w)))
    out["climb"] = (frames, fps)

    # What the hands do, over still legs: the client lays the upper body over the gait.
    def hands(clip, a, b, secs, spine=1.0):
        S, fps = times(clip, a, b, secs)
        frames = []
        for i, s in enumerate(S):
            up = rt.frame(s)
            for bone in ("spine_01", "spine_02", "spine_03"):
                up[bone][0] = idle[bone][0].slerp(up[bone][0], spine)
            t = secs * i / (len(S) - 1)
            up = ual.blend(idle, up, min(1.0, t / 0.1, (secs - t) / 0.15))
            frames.append(rt.frame(lib.sample("Idle_Loop", t), up))
        return frames, fps
    out["act_throw"] = hands("OverhandThrow", 0.12, 1.2, 0.9, 0.6)
    out["act_use"] = use(rt, *hands("Consume", 0.0, 1.33, 1.2))
    out["act_reach"] = hands("Interact", 0.1, 1.7, 0.8)
    out["work_kneel"] = plain("Fixing_Kneeling", a=1.04, b=3.64, fps=12)
    closed(out["work_kneel"][0], 5)
    out["work_swing"] = loop("TreeChopping_Loop")

    # Down, and the one who drags.
    n = 24
    out["incap"] = ([skin.laid(lying(rt, lib, 1.5 * math.sin(2 * math.pi * i / n))) for i in range(n + 1)], n / 3.6)
    n = 12
    print(f"MOVES dragged: shoulders {rt.fk(dragged(rt, lib, skin, 0))['upperarm_l'].translation.z:.2f} m up")
    out["dragged"] = ([dragged(rt, lib, skin, i / n) for i in range(n + 1)], n / 1.2)
    n, deep = 24, bend(rt, lib.sample("Idle_Loop", 0.0))
    out["drag_idle"] = ([dragging(rt, lib.sample("Idle_Loop", lib.length("Idle_Loop") * i / n), deep, 2 * math.sin(2 * math.pi * i / n)) for i in range(n + 1)], n / lib.length("Idle_Loop"))
    out["drag_idle"][0][-1] = out["drag_idle"][0][0]
    out["drag"] = gait(rt, lib, "Walk_Loop", lambda s: dragging(rt, s, deep), DRAG_SPEED, back=True)

    # Emotes.
    out["emote_dance"] = loop("Dance_Loop")
    out["emote_yes"] = plain("Yes", fps=15)
    out["emote_no"] = plain("Idle_No_Loop", fps=15)
    out["emote_fold_arms"] = loop("Idle_FoldArms_Loop", fps=8)
    out["emote_talk"] = loop("Idle_Talking_Loop", fps=15)
    out["emote_phone"] = loop("Idle_TalkingPhone_Loop", fps=12)

    # Crouched, for every hold.
    def crouched(s, stand):
        if stand is None:       # the library creeps with its nose at its knees
            B = rt.frame(s)
            return rt.frame(s, ual.blend(B, idle, CROUCH_RISE))
        B = rt.frame(s, stand)
        B = turned(rt, B, "spine_01", (1, 0, 0), -CROUCH_LEAN)
        return turned(rt, B, "spine_02", (1, 0, 0), CROUCH_LEAN)

    def held(name, make):
        for k in (None,) + CLASSES:
            stand = upper_of(glb, rt, "idle" if k is None else "idle_armed" + k) if k is not None else None
            out[name + ("" if k is None else "_armed" + k)] = make(stand)

    def crouch_idle(stand):
        S, fps = times("Crouch_Idle_Loop", fps=6)
        frames = [crouched(s, stand) for s in S]
        frames[-1] = frames[0]
        return frames, fps
    held("crouch_idle", crouch_idle)
    held("crouch_walk", lambda stand: gait(rt, lib, "Crouch_Fwd_Loop", lambda s: crouched(s, stand), CROUCH_SPEED))
    return out


def gait(rt, lib, clip, pose, speed, back=False):
    """A walking loop, timed for its planted foot to slide back at `speed`."""
    L, n = lib.length(clip), ual.frames_for(lib.length(clip))
    natural = rt.stance_speed([rt.frame(lib.sample(clip, L * i / n)) for i in range(n + 1)])
    secs = L * natural / speed
    m = max(12, round(secs * 20))
    frames = [pose(lib.sample(clip, L * (1 - i / m if back else i / m))) for i in range(m + 1)]
    frames[-1] = frames[0]
    print(f"MOVES {clip}: feet at {natural:.2f} m/s, {secs:.2f} s a cycle for {speed} m/s, planted foot {slide(rt, frames, m / secs, back):.2f} m/s")
    return frames, m / secs


def slide(rt, frames, fps, back):
    """Median speed of the lower ball over the ground, the way the body goes positive."""
    balls = [{s: m["ball_" + s].translation for s in "lr"} for m in map(rt.fk, frames)]
    v = []
    for a, b in zip(balls, balls[1:]):
        s = min("lr", key=lambda s: a[s].z)
        if s == min("lr", key=lambda s: b[s].z):
            v.append((a[s].y - b[s].y) * fps * (-1 if back else 1))
    return sorted(v)[len(v) // 2]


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
        print(f"MOVES {path}: idle baked again is {off[0]:.2f} degrees off at most ({off[1]}), pelvis {(mine['pelvis'][1] - theirs['pelvis'][1]).length * 1000:.1f} mm")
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
        skin = Skin(rig, rt)
        more = clips(glb, rt, lib, skin)
        glb.drop(names + list(more))
        for hold in (None,) + CLASSES:
            stand = upper_of(glb, rt, "idle" if hold is None else "idle_armed" + hold)
            for name, (samples, fps) in sources.items():
                frames = [rt.frame(S, None if hold is None else stand) for S in samples]
                if name == "land":
                    frames = [grounded(rt, ual.blend(stand, B, LAND_DEPTH)) for B in frames]
                if name == "fall":
                    frames[-1] = frames[0]
                put(glb, rt, name + ("" if hold is None else "_armed" + hold), frames, fps)
        for name, (frames, fps) in more.items():
            low, top = zip(*(skin.span(B) for B in frames[::3]))
            print(f"MOVES   {name}: {(len(frames) - 1) / fps:.2f} s, {len(frames)} keys, skin {min(low):+.3f}..{max(low):+.3f} m over the ground, {max(top):.2f} m high")
            put(glb, rt, name, frames, fps, 2e-3)
        size = os.path.getsize(path)
        glb.save()
        print(f"MOVES {path}: {len(names) + len(more)} clips, {(os.path.getsize(path) - size) / 1024:+.0f} kB")
    finally:
        lib.close()


for f in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else None) or [os.path.join(os.path.dirname(os.path.dirname(HERE)), b) for b in BODIES]:
    body(f)
