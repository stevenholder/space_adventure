"""Twist bones for the arms (forearm pronation/supination, upper-arm roll).

The game skins by linear blend (glTF, Godot). With one bone per segment the
whole roll of a hand about the forearm -- up to ~170 degrees from the A-pose
rest on a rifle's support hand (measured, tools/bpy/twist.py's caller notes)
-- landed on the single ring of wrist vertices blended lowerarm/hand, and a
ring blended between two frames turned T apart shrinks to cos(T/2) of its
radius: the candy-wrapper wrist. Same at the shoulder for the humerus's roll.

Here, per arm, UE-mannequin style:
  lowerarm_twist_01/02/03_X  children of lowerarm_X, on the forearm's line
      at 1/3, 2/3 and 3/3 of the way elbow -> wrist, lowerarm's own
      orientation. At run time (client ArmTwist.cs) each takes that share of
      the hand's twist about the forearm axis: neighbours are T/3 apart, so a
      ring blended between them keeps cos(T/6) of its radius (97 % at 90, 87 %
      at 170 degrees) instead of cos(T/2), and _03 at the wrist turns with
      the hand, so the wrist ring (_03 / hand) only bends, never twists.
  upperarm_twist_01_X  child of upperarm_X near the shoulder; it counter-turns
      by UPPER_SHARE of the upper arm's twist (relative to the clavicle), so
      the deltoid does not spin with the humerus.
Weights: forearm vertices move from lowerarm onto the twist bones by where
they sit along the bone (hat functions on 0, 1/3, 2/3, 1; past the wrist
all on _03); shoulder-end upper-arm vertices onto upperarm_twist_01 by 1 at the
shoulder fading to 0 at mid upper arm. Total weight is kept and no vertex
ends with more than MAX_INFLUENCES. The bones are appended after the rig's
53, carry no keys of their own, and with no driver (rest) they deform
exactly as before: they sit still in their parent's frame.
"""
import math

import bpy
from mathutils import Quaternion, Vector

SIDES = ("r", "l")
LOWER = ("lowerarm_twist_01_{}", "lowerarm_twist_02_{}", "lowerarm_twist_03_{}")
LOWER_AT = (1.0 / 3.0, 2.0 / 3.0, 1.0)     # along elbow -> wrist; also each bone's share of the hand's twist
UPPER = "upperarm_twist_01_{}"
UPPER_AT = 0.05                              # along shoulder -> elbow (on the axis: where does not change a pure twist)
UPPER_FADE = 0.5                             # its weight: 1 at the shoulder, 0 from here on
UPPER_SHARE = -0.5                           # of the upper arm's own twist (counter-turn)
MAX_INFLUENCES = 4                           # glTF JOINTS_0 / WEIGHTS_0
NAMES = tuple(n.format(s) for s in SIDES for n in LOWER + (UPPER,))


def has(rig):
    return all(n in rig.data.bones for n in NAMES)


def add_bones(rig):
    """Append the twist bones (idempotent). Rest pose only; no keys."""
    if has(rig):
        return
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = rig.data.edit_bones
    for s in SIDES:
        lo, ha, up = eb["lowerarm_" + s], eb["hand_" + s], eb["upperarm_" + s]
        E, W = lo.head.copy(), ha.head.copy()
        for name, at in zip(LOWER, LOWER_AT):
            b = eb.new(name.format(s))
            b.head = E.lerp(W, at)
            b.tail = b.head + (W - E) * 0.2
            b.align_roll(lo.z_axis)
            b.parent = lo
            b.use_connect = False
            b.use_deform = True
        S, El = up.head.copy(), eb["lowerarm_" + s].head.copy()
        b = eb.new(UPPER.format(s))
        b.head = S.lerp(El, UPPER_AT)
        b.tail = b.head + (El - S) * 0.2
        b.align_roll(up.z_axis)
        b.parent = up
        b.use_connect = False
        b.use_deform = True
    bpy.ops.object.mode_set(mode="OBJECT")


def add_rings(h, rig, at=(0.5,), side_bones=("lowerarm_{}",)):
    """Cut extra rings round each forearm, perpendicular to it, at fractions
    `at` elbow -> wrist (positions on the existing surface: the rest shape
    does not move; weights and UVs are interpolated along the cut edges).
    The Colonist's head-weighted decimation leaves its forearm one long
    facet from just past the elbow to just short of the wrist: nothing for
    the twist bones to turn but the two ends. Returns triangles added."""
    import bmesh
    before = sum(len(p.vertices) - 2 for p in h.data.polygons)
    names = {g.index: g.name for g in h.vertex_groups}
    bm = bmesh.new()
    bm.from_mesh(h.data)
    deform = bm.verts.layers.deform.active
    for s in SIDES:
        E, W = _segment(rig, "lowerarm_" + s, "hand_" + s)
        d = W - E
        ok = {b.format(s) for b in side_bones}

        def mine(v):
            ws = v[deform]
            if not ws:
                return False
            g, w = max(ws.items(), key=lambda gw: gw[1])
            return names.get(g) in ok and ((v.co - E) - d * _along(v.co, E, W)).length < 0.08
        for t in at:
            faces = [f for f in bm.faces if all(mine(v) for v in f.verts)]
            geom = faces + list({e for f in faces for e in f.edges}) + list({v for f in faces for v in f.verts})
            bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=E + d * t, plane_no=d.normalized())
    _no_ngons(bm)
    bm.to_mesh(h.data)
    bm.free()
    h.data.update()
    return sum(len(p.vertices) - 2 for p in h.data.polygons) - before


CUFF = 0.97   # glove from here on, elbow 0 .. wrist 1


def clean_cuff(obj, rig, at=CUFF, band=(0.8, 1.2)):
    """The suit/glove line round each wrist cut as a straight ring at `at`
    along the forearm, suit before it and glove after. By dominant bone the
    line zigzagged over long decimated triangles; while the wrist folded
    shut (no twist bones) the zigzag hid in the fold, turned full it read as
    teeth of sleeve biting into the glove (or glove into sleeve). The cut is
    on the existing surface (weights and UVs interpolated); only suit/glove
    faces near the axis in `band` are cut or recoloured. Returns triangles
    added."""
    import bmesh
    mats = [m.name if m else "" for m in obj.data.materials]
    if "suit" not in mats or "glove" not in mats:
        return 0
    suit, glove = mats.index("suit"), mats.index("glove")
    before = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    for s in SIDES:
        E, W = _segment(rig, "lowerarm_" + s, "hand_" + s)
        d = W - E

        def near(c):
            t = _along(c, E, W)
            return band[0] <= t <= band[1] and ((c - E) - d * t).length < 0.07

        faces = [f for f in bm.faces if f.material_index in (suit, glove) and all(near(v.co) for v in f.verts)]
        geom = faces + list({e for f in faces for e in f.edges}) + list({v for f in faces for v in f.verts})
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=E + d * at, plane_no=d.normalized())
        for f in bm.faces:
            if f.material_index in (suit, glove) and all(near(v.co) for v in f.verts):
                f.material_index = glove if _along(f.calc_center_median(), E, W) > at else suit
    _no_ngons(bm)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return sum(len(p.vertices) - 2 for p in obj.data.polygons) - before


def _no_ngons(bm):
    """Arms pass 4: a bisect through a triangle/quad leaves 5-gons; the glTF
    exporter then printed "Tangent space can only be computed for tris/quads,
    aborting" for the Colonist `arms` primitive (since the anatomy pass) and
    shipped it without tangents. Split every face over four corners."""
    import bmesh
    big = [f for f in bm.faces if len(f.verts) > 4]
    if big:
        bmesh.ops.triangulate(bm, faces=big)


def _segment(rig, a, b):
    bones = rig.data.bones
    return bones[a].head_local.copy(), bones[b].head_local.copy()


def _along(p, A, B):
    d = B - A
    return (p - A).dot(d) / d.length_squared


def _lower_split(t):
    """Fractions of a vertex's lowerarm weight: (lowerarm, _01, _02, _03),
    hat functions on (0,) + LOWER_AT; past the wrist all on _03."""
    nodes = (0.0,) + LOWER_AT
    out = [0.0] * len(nodes)
    if t <= 0.0:
        out[0] = 1.0
        return out
    for i in range(len(nodes) - 1):
        a, b = nodes[i], nodes[i + 1]
        if t <= b:
            x = (t - a) / (b - a)
            out[i], out[i + 1] = 1.0 - x, x
            return out
    out[-1] = 1.0
    return out


def reweight(obj, rig):
    """Move this mesh's lowerarm/upperarm weights onto the twist bones by
    position (mesh in the rig's rest frame, as every body and armor piece is
    when built). Returns {side: (vertices touched lower, upper)}."""
    if obj.type != "MESH":
        return {}
    vg = obj.vertex_groups
    stats = {}
    to_world = obj.matrix_world
    for s in SIDES:
        if "lowerarm_" + s not in vg and "upperarm_" + s not in vg:
            continue
        E, W = _segment(rig, "lowerarm_" + s, "hand_" + s)
        S, El = _segment(rig, "upperarm_" + s, "lowerarm_" + s)
        names = ["lowerarm_" + s] + [n.format(s) for n in LOWER] + ["upperarm_" + s, UPPER.format(s)]
        for n in names:
            if n not in vg:
                vg.new(name=n)
        g_lo, g_up, g_ut = vg[names[0]], vg[names[-2]], vg[names[-1]]
        g_lower = [vg[n] for n in names[:-2]]
        nl = nu = 0
        for v in obj.data.vertices:
            p = to_world @ v.co
            ws = {g.group: g.weight for g in v.groups}
            w = ws.get(g_lo.index, 0.0)
            if w > 0.0:
                fs = _lower_split(_along(p, E, W))
                if fs[0] < 1.0:
                    nl += 1
                    for g, f in zip(g_lower, fs):
                        if f > 0.0:
                            g.add([v.index], w * f, "REPLACE")
                        elif g.index in ws or g is g_lo:
                            g.remove([v.index])
            w = ws.get(g_up.index, 0.0)
            if w > 0.0:
                f = max(0.0, min(1.0, 1.0 - _along(p, S, El) / UPPER_FADE))
                if f > 0.0:
                    nu += 1
                    g_ut.add([v.index], w * f, "REPLACE")
                    if f < 1.0:
                        g_up.add([v.index], w * (1.0 - f), "REPLACE")
                    else:
                        g_up.remove([v.index])
        stats[s] = (nl, nu)
    limit(obj)
    return stats


def limit(obj, most=MAX_INFLUENCES):
    """At most `most` bone influences a vertex (smallest dropped), the rest
    renormalised to the vertex's previous total. Vertex groups whose names
    start with "_" are not bones (human.py) and are left alone."""
    vg = obj.vertex_groups
    bone = {g.index for g in vg if not g.name.startswith("_")}
    for v in obj.data.vertices:
        gs = [(g.group, g.weight) for g in v.groups if g.group in bone and g.weight > 0.0]
        if len(gs) <= most:
            continue
        total = sum(w for _, w in gs)
        gs.sort(key=lambda gw: -gw[1])
        keep, drop = gs[:most], gs[most:]
        k = total / sum(w for _, w in keep)
        for gi, w in keep:
            vg[gi].add([v.index], w * k, "REPLACE")
        for gi, _ in drop:
            vg[gi].remove([v.index])


def influences(obj):
    """Histogram {count: vertices} of bone influences (weight > 0)."""
    bone = {g.index for g in obj.vertex_groups if not g.name.startswith("_")}
    out = {}
    for v in obj.data.vertices:
        n = sum(1 for g in v.groups if g.group in bone and g.weight > 0.0)
        out[n] = out.get(n, 0) + 1
    return out


# ---- the twist the client's ArmTwist.cs puts on these bones (Blender previews) ----
def twist_angle(q, axis):
    """Signed twist (radians, -pi..pi) of rotation q about unit `axis`."""
    v = Vector((q.x, q.y, q.z))
    t = 2.0 * math.atan2(v.dot(axis), q.w)
    return (t + math.pi) % (2.0 * math.pi) - math.pi


def pose(rig):
    """Set the twist bones from the current pose as the game's driver does
    (rest-relative, parent frames). For deformation checks in Blender only:
    the shipped clips carry no twist keys."""
    if not has(rig):
        return
    P, B = rig.pose.bones, rig.data.bones
    bpy.context.view_layer.update()

    def local_delta(child):
        b = B[child]
        rest = (b.parent.matrix_local.inverted() @ b.matrix_local).to_quaternion()
        now = (P[child].parent.matrix.inverted() @ P[child].matrix).to_quaternion()
        return now @ rest.inverted(), rest

    for s in SIDES:
        D, _ = local_delta("hand_" + s)
        lo = B["lowerarm_" + s]
        a = (lo.matrix_local.inverted().to_3x3() @ (B["hand_" + s].head_local - lo.head_local)).normalized()
        T = twist_angle(D, a)
        for name, share in zip(LOWER, LOWER_AT):
            n = name.format(s)
            a_t = (B[n].matrix_local.inverted().to_3x3() @ (B["hand_" + s].head_local - lo.head_local)).normalized()
            P[n].rotation_mode = "QUATERNION"
            P[n].rotation_quaternion = Quaternion(a_t, share * T)
        D, rest_u = local_delta("upperarm_" + s)
        up = B["upperarm_" + s]
        a_u = (up.matrix_local.inverted().to_3x3() @ (B["lowerarm_" + s].head_local - up.head_local)).normalized()
        a_c = rest_u @ a_u
        T = twist_angle(D, a_c)
        n = UPPER.format(s)
        a_t = (B[n].matrix_local.inverted().to_3x3() @ (B["lowerarm_" + s].head_local - up.head_local)).normalized()
        P[n].rotation_mode = "QUATERNION"
        P[n].rotation_quaternion = Quaternion(a_t, UPPER_SHARE * T)
    bpy.context.view_layer.update()
