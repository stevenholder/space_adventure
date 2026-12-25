"""Third-person motion from the Universal Animation Library (Phase 27).

UAL1 + UAL2 [Standard] (art/vendor/ual1, ual2; CC0, Quaternius) ship 86
clips on a UE-mannequin skeleton whose 53 non-leaf bones carry the same
names as every body human.py builds (MakeHuman's game_engine rig and the
UBC bodies). human.py `third_person` asks this module for each clip; the
first-person `fp_*` set and the seated clips are still posed there.

Retarget, per output frame, in armature space (both rigs at the origin,
front +Y, Z up; the pack faces -Y, so its samples are turned by TURN):
  1. each source bone's turn from ITS rest, `S @ Rs^-1`, is applied to the
     target bone's rest first lined up with the source's rest (`A`: the
     bone's direction onto the source's, and for forearms, hands and
     fingers the knuckle row onto the source's too -- the pack rests in a
     T-pose, our bodies in MakeHuman's A-pose with the forearms forward,
     and a plain swing of that much leaves the palm facing the wrong way);
  2. the pelvis moves by the source's pelvis offset from rest scaled by
     the leg-length ratio `k`;
  3. feet: the lowest of heel, ball and toe tip of both feet is lifted off
     its rest height by exactly k x the source's lift (so a planted foot
     stays on the ground whatever the limb proportions);
  4. a layered clip keeps the legs and pelvis from a UAL clip and takes
     everything from spine_01 up from a fixed pose: spine_01 holds its
     pose's ARMATURE-space turn (the pelvis swivels under a still chest,
     no popping at the waist), optionally flinched by the source chest's
     turn from where it settles (`flinch`, the hit clips: UAL's start
     flinched and recover), and every bone above it keeps the pose's local
     turn.
The Root bone never moves (the server moves the body: in-place clips
only); a looping clip's pelvis drift is taken out and its last key is its
first. Every bone gets a rotation and a location key on every frame, so
each clip keys the same tracks as every other (QA-STATUS "Jumpy arms").
"""
import math
import os

import bpy
from mathutils import Matrix, Quaternion, Vector

ART = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PACKS = (
    os.path.join(ART, "vendor", "ual1", "Universal Animation Library[Standard]", "Unreal-Godot", "UAL1_Standard.glb"),
    os.path.join(ART, "vendor", "ual2", "Universal Animation Library 2[Standard]", "Unreal-Godot", "UAL2_Standard.glb"),
)
FPS = 30
TURN = Matrix.Rotation(math.pi, 4, "Z")          # the pack faces -Y; this project +Y
RENAME = {"head": "Head", "Root": "root"}       # ours -> the pack's
LOWER = {"Root", "pelvis"} | {f"{b}_{s}" for b in ("thigh", "calf", "foot", "ball") for s in ("l", "r")}
UPPER_ROOT = "spine_01"
HEEL_BACK = 0.045                               # m: the heel's back edge behind the ankle, at rest on the ground


def _contacts(R, toe):
    """Where a foot meets the ground, each as (bone, point in that bone's
    rest frame, rest height): heel, ball and toe tip of both feet."""
    out = []
    for s in "lr":
        a = R["foot_" + s].translation
        heel = Vector((a.x, a.y - HEEL_BACK, 0.0))
        out += [("foot_" + s, R["foot_" + s].inverted() @ heel, heel.z),
                ("ball_" + s, Vector(), R["ball_" + s].translation.z),
                ("ball_" + s, R["ball_" + s].inverted() @ toe[s], toe[s].z)]
    return out


def lift(W, contacts):
    """How far the lowest point of either foot is off its rest height."""
    return min((W[b] @ p).z - z0 for b, p, z0 in contacts)


def _twisted(name):
    """Bones whose rest twist is lined up by the knuckle row as well."""
    return name.startswith(("lowerarm_", "hand_", "index_", "middle_", "ring_", "pinky_"))


def _frame(d, across):
    """Rotation whose Y is `d` and whose X is `across` made square to it."""
    y = d.normalized()
    x = (across - y * across.dot(y)).normalized()
    z = x.cross(y)
    return Matrix((x, y, z)).transposed().to_quaternion()


class Library:
    """Both packs imported into the current scene; every datablock the
    import made is tracked so close() leaves the scene as it was."""

    def __init__(self):
        sc = bpy.context.scene
        keep = (sc.render.fps, sc.render.fps_base, sc.frame_start, sc.frame_end, sc.frame_current)
        sc.render.fps, sc.render.fps_base = FPS, 1.0
        kinds = ("objects", "meshes", "materials", "images", "armatures", "actions", "textures", "collections", "cameras", "lights")
        before = {k: set(getattr(bpy.data, k)) for k in kinds}
        self.clips = {}
        for path in PACKS:
            had = set(bpy.data.actions)
            objs = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=path)
            arm = next(o for o in bpy.data.objects if o not in objs and o.type == "ARMATURE")
            arm.animation_data_create()
            for t in list(arm.animation_data.nla_tracks):
                arm.animation_data.nla_tracks.remove(t)
            for a in bpy.data.actions:
                if a not in had:
                    self.clips.setdefault(a.name.split(".")[0], (arm, a))
            for o in bpy.data.objects:
                if o not in objs:
                    o.hide_viewport = o.hide_render = o.type != "ARMATURE"
        self._made = {k: [d for d in getattr(bpy.data, k) if d not in before[k]] for k in kinds}
        # One mannequin: every clip is retargeted from the same rest.
        arms = list({id(a): a for a, _ in self.clips.values()}.values())
        for b in arms[0].data.bones:
            for other in arms[1:]:
                d = other.matrix_world @ other.data.bones[b.name].matrix_local - arms[0].matrix_world @ b.matrix_local
                if max(abs(x) for row in d for x in row) > 1e-3:
                    raise SystemExit(f"UAL packs disagree on the rest of {b.name}")
        self._keep = keep

    def length(self, clip):
        arm, act = self.clips[clip]
        f0, f1 = act.frame_range
        return (f1 - f0) / FPS

    def sample(self, clip, t):
        """{our bone: armature-space Matrix, our frame} at t seconds into clip."""
        arm, act = self.clips[clip]
        if arm.animation_data.action != act:
            arm.animation_data.action = act
        f = act.frame_range[0] + t * FPS
        bpy.context.scene.frame_set(int(math.floor(f)), subframe=f - math.floor(f))
        W = TURN @ arm.matrix_world
        out = {}
        for p in arm.pose.bones:
            ours = {v: k for k, v in RENAME.items()}.get(p.name, p.name)
            out[ours] = W @ p.matrix
        return out

    def rest(self, clip):
        arm, _ = self.clips[clip]
        W = TURN @ arm.matrix_world
        return {({v: k for k, v in RENAME.items()}.get(b.name, b.name)): W @ b.matrix_local for b in arm.data.bones}

    def close(self):
        for k in ("objects", "actions", "meshes", "armatures", "materials", "textures", "images", "cameras", "lights", "collections"):
            coll = getattr(bpy.data, k)
            for d in self._made.get(k, []):
                try:
                    coll.remove(d)
                except (ReferenceError, RuntimeError):
                    pass
        sc = bpy.context.scene
        sc.render.fps, sc.render.fps_base, sc.frame_start, sc.frame_end, cur = self._keep
        sc.frame_set(cur)


class Retarget:
    """One target rig at rest; turns library samples into its bone keys."""

    def __init__(self, lib, rig, ref="Idle_Loop"):
        self.lib, self.rig = lib, rig
        db = rig.data.bones
        # A shipped body's forearm twist bones carry skin, not motion.
        moving = [b for b in db if "_twist_" not in b.name]
        depth = lambda b: 0 if b.parent is None else 1 + depth(b.parent)
        self.order = [b.name for b in sorted(moving, key=depth)]
        self.parent = {b.name: b.parent.name if b.parent else None for b in moving}
        self.R = {b.name: b.matrix_local.copy() for b in moving}
        self.Rq = {n: m.to_quaternion() for n, m in self.R.items()}
        self.rel = {n: (self.R[p].inverted() @ self.R[n]) if p else self.R[n].copy() for n, p in self.parent.items()}
        Rs = lib.rest(ref)
        missing = [n for n in self.order if n not in Rs]
        if missing:
            raise SystemExit(f"UAL retarget: the pack lacks {missing}")
        self.Rs = Rs
        self.Rsq_inv = {n: Rs[n].to_quaternion().inverted() for n in self.order}
        # The target's rest lined up with the source's rest (module doc, 1).
        across_t = {s: self.R["index_01_" + s].translation - self.R["pinky_01_" + s].translation for s in "lr"}
        across_s = {s: Rs["index_01_" + s].translation - Rs["pinky_01_" + s].translation for s in "lr"}
        self.M = {}
        for n in self.order:
            dt, ds = self.R[n].col[1].xyz, Rs[n].col[1].xyz
            if _twisted(n):
                s = n[-1]
                A = _frame(ds, across_s[s]) @ _frame(dt, across_t[s]).inverted()
            else:
                A = dt.rotation_difference(ds)
            self.M[n] = A @ self.Rq[n]
        # Leg length (hip joint to ankle), target over source.
        leg = lambda m: (m["thigh_l"].translation - m["foot_l"].translation).length
        self.k = leg(self.R) / leg(Rs)
        self.contacts_t = _contacts(self.R, {s: db["ball_" + s].tail_local for s in "lr"})
        self.contacts_s = _contacts(Rs, {s: Rs["ball_leaf_" + s].translation for s in "lr"})

    # ---- poses as {bone: (Quaternion basis, Vector location)} ------------------
    def from_source(self, S):
        """World rotations and pelvis position for a full-body sample."""
        Wq = {}
        for n in self.order:
            if n == "Root":
                Wq[n] = self.Rq[n].copy()
            else:
                Wq[n] = S[n].to_quaternion() @ self.Rsq_inv[n] @ self.M[n]
        P = self.R["pelvis"].translation + (S["pelvis"].translation - self.Rs["pelvis"].translation) * self.k
        return Wq, P

    def basis(self, Wq, P):
        """Local (basis) rotations from world ones; the pelvis placed at P."""
        out = {}
        for n in self.order:
            p = self.parent[n]
            frame = (Wq[p] @ self.Rq[p].inverted() @ self.Rq[n]) if p else self.Rq[n]
            out[n] = [frame.inverted() @ Wq[n], Vector()]
        # Root is at rest, so the pelvis's parent space is its rest frame.
        out["pelvis"][1] = self.Rq["pelvis"].inverted() @ (P - self.R["pelvis"].translation)
        return out

    def fk(self, B):
        """Armature-space matrices of a basis pose."""
        W = {}
        for n in self.order:
            q, loc = B[n]
            local = self.rel[n] @ Matrix.Translation(loc) @ q.to_matrix().to_4x4()
            p = self.parent[n]
            W[n] = (W[p] @ local) if p else local
        return W

    def world_q(self, B):
        return {n: m.to_quaternion() for n, m in self.fk(B).items()}

    def capture(self):
        """The rig's current pose (human.py posed it) as a basis pose."""
        return {n: [self.rig.pose.bones[n].matrix_basis.to_quaternion(), self.rig.pose.bones[n].matrix_basis.to_translation()]
                for n in self.order}

    # ---- one output frame ----------------------------------------------------------
    def frame(self, S, upper=None, flinch=None, settled=None):
        """S: the leg (or whole-body) source sample. upper: a basis pose for
        spine_01 and above; flinch: turn that pose by the source chest's turn
        from where it settles (`settled`, the source's last frame: UAL's hit
        clips start flinched and recover)."""
        Wq, P = self.from_source(S)
        if upper is not None:
            Uw = self.world_q(upper)
            D = Quaternion()
            if flinch:
                D = S["spine_03"].to_quaternion() @ settled["spine_03"].to_quaternion().inverted()
            for n in self.order:
                if n in LOWER:
                    continue
                if n == UPPER_ROOT:
                    Wq[n] = D @ Uw[n]
                else:
                    p = self.parent[n]
                    Wq[n] = Wq[p] @ self.Rq[p].inverted() @ self.Rq[n] @ upper[n][0]
        B = self.basis(Wq, P)
        # Feet (module doc, 3).
        P = P + Vector((0, 0, self.k * lift(S, self.contacts_s) - lift(self.fk(B), self.contacts_t)))
        return self.basis(Wq, P)

    def stance_speed(self, frames):
        """Median speed (m/s) of the planted foot (the lower ball, within
        5 cm of the ground on two frames running) sliding back under a
        gait: the ground speed its feet keep pace with."""
        balls = [{s: m["ball_" + s].translation for s in "lr"} for m in map(self.fk, frames)]
        v = []
        for a, b in zip(balls, balls[1:]):
            s = min("lr", key=lambda s: a[s].z)
            if a[s].z < 0.05 and b[s].z < 0.05:
                v.append((a[s].y - b[s].y) * FPS)
        return sorted(v)[len(v) // 2]

    # ---- an action -------------------------------------------------------------------
    def bake(self, name, frames, loop):
        """frames: basis poses, one per 1/FPS s, first at time 0. A loop's
        pelvis drift comes out and its last key is its first."""
        if loop:
            n = len(frames) - 1
            drift = frames[n]["pelvis"][1] - frames[0]["pelvis"][1]
            for i, B in enumerate(frames):
                B["pelvis"][1] = B["pelvis"][1] - drift * (i / n)
            frames[n] = {b: [q.copy(), v.copy()] for b, (q, v) in frames[0].items()}
        rig = self.rig
        act = bpy.data.actions.new(name)
        act.use_fake_user = True
        rig.animation_data_create()
        rig.animation_data.action = act
        prev = {}
        for p in rig.pose.bones:
            p.rotation_mode = "QUATERNION"
        for i, B in enumerate(frames):
            for n in self.order:
                q, loc = B[n]
                q = q.normalized()
                if n in prev:
                    q.make_compatible(prev[n])
                prev[n] = q
                pb = rig.pose.bones[n]
                pb.rotation_quaternion = q
                pb.location = loc
                pb.keyframe_insert("rotation_quaternion", frame=i)
                pb.keyframe_insert("location", frame=i)
        for fc in act.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
        rig.animation_data.action = None
        for p in rig.pose.bones:
            p.matrix_basis = Matrix.Identity(4)
        return act


def blend(a, b, s):
    """Basis poses a -> b by s (0..1), bone by bone."""
    return {n: [a[n][0].slerp(b[n][0], s) if a[n][0].dot(b[n][0]) >= 0 else a[n][0].slerp(-b[n][0], s),
                a[n][1].lerp(b[n][1], s)] for n in a}


def frames_for(seconds):
    return max(1, round(seconds * FPS))
