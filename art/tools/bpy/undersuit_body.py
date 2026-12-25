"""The undersuit as worn (GDD "Undersuits"): the player body's own skin from
wrist to neck to sole, lifted a hair, with the body's weights, so no pose and
no body build can push the body through it.

blender --factory-startup -b --python-exit-code 1 -P art/tools/bpy/undersuit_body.py -- char.player art/chars/player.glb art/armor/undersuit.char.player.glb

One garment for every pattern: the client paints it with the three materials of
the item's own model (tools/bpy/undersuits.py): "undersuit" on the cloth,
"undersuit_trim" on piping, collar and cuffs, "undersuit_sock" on the feet. UVs are metres of cloth
over TILE, one island a panel, upright. Meshes are named after the body's
parts, so the client can hide what a first-person view must not see.
"""
import math
import json
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from undersuits import TILE

LIFT, TRIM_LIFT = 0.0015, 0.0011    # cloth over skin, trim over cloth
PIPING = 0.0035                     # half its width
CUFF, COLLAR = 0.030, 0.026
LEVEL = 1.25                        # where the body parts chest and torso
TRIS = 9000
PARTS = ["chest", "torso", "legs", "arms", "feet"]
# faces, by the number in the `zone` layer
TRUNK, ARM, LEG, FOOT = range(4)


def cut(bm, f):
    """Splits every face the line f = 0 crosses, along it."""
    v = {x: f(x.co) for x in bm.verts}
    for e in list(bm.edges):
        a, c = e.verts
        if v[a] * v[c] >= 0:
            continue
        t = v[a] / (v[a] - v[c])
        if t < 0.04 or t > 0.96:            # no slivers: the near end is on the line
            v[a if t < 0.5 else c] = 0.0
            continue
        _, n = bmesh.utils.edge_split(e, a, t)
        v[n] = 0.0
    for face in list(bm.faces):
        on = [x for x in face.verts if v[x] == 0.0]
        if len(on) == 2 and not any(set(e.verts) == set(on) for e in face.edges):
            bmesh.utils.face_split(face, *on)


def main(body, src, out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=src)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    rig.animation_data_clear()
    for p in rig.pose.bones:
        p.matrix_basis = Matrix()
    bone = {b.name: b.head_local.copy() for b in rig.data.bones}
    keep = []
    for o in list(bpy.data.objects):
        if o.type == "MESH":
            if o.name in ("chest", "torso", "legs", "arms", "head"):
                layer = o.data.attributes.new("part", "INT", "FACE")
                n = 0 if o.name == "head" else PARTS.index(o.name)
                layer.data.foreach_set("value", [n] * len(o.data.polygons))
                while o.data.uv_layers:
                    o.data.uv_layers.remove(o.data.uv_layers[0])
                if o.name == "head":       # its neck only, and no eyes
                    o.data.attributes.new("neck", "INT", "FACE").data.foreach_set("value", [1] * len(o.data.polygons))
                keep.append(o)
            else:
                bpy.data.objects.remove(o)
    bpy.context.view_layer.objects.active = keep[0]
    for o in keep:
        o.select_set(True)
    bpy.ops.object.join()
    o = keep[0]
    o.data.materials.clear()
    bm = bmesh.new()
    bm.from_mesh(o.data)
    part, neck = bm.faces.layers.int["part"], bm.faces.layers.int["neck"]
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    # The body's trunk is closed with a level cap where a first-person view cuts
    # it: put back on the garment's torso at the end.
    level = [f for f in bm.faces if f[part] == 1 and all(abs(v.co.z - LEVEL) < 2e-3 for v in f.verts)]
    lid = [[tuple(v.co) for v in f.verts] for f in level]
    lid_weights = {tuple(v.co): dict(v[bm.verts.layers.deform.active]) for f in level for v in f.verts}
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary])
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(o.data)

    # --- one clean skin round all of it: no hems, no lids, no folds
    skin = BVHTree.FromBMesh(bm)
    of = [f[part] for f in bm.faces]
    head = BVHTree.FromPolygons([v.co.copy() for v in bm.verts], [[v.index for v in f.verts] for f in bm.faces if f[neck]])
    worn = o
    o = worn.copy()
    o.data = worn.data.copy()
    bpy.context.collection.objects.link(o)
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o

    def mod(kind, **k):
        m = o.modifiers.new(kind, kind)
        for a, v in k.items():
            setattr(m, a, v)
        bpy.ops.object.modifier_apply(modifier=m.name)

    for m in list(o.modifiers):
        o.modifiers.remove(m)
    mod("REMESH", mode="VOXEL", voxel_size=0.004)
    mod("SMOOTH", factor=0.5, iterations=6)
    trunk = o.vertex_groups.new(name="trunk")
    for v in o.data.vertices:       # the underclothes, ironed out
        x, _, z = v.co
        trunk.add([v.index], max(0.0, min(1.0, (z - 0.55) / 0.06, (1.44 - z) / 0.05, (0.25 - abs(x)) / 0.05)), "REPLACE")
    mod("SMOOTH", factor=0.5, iterations=60, vertex_group="trunk")
    o.vertex_groups.clear()
    bm.free()
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z > 1.62], context="VERTS")      # the head, down to the neck
    bm.to_mesh(o.data)
    mod("DECIMATE", ratio=TRIS / len(o.data.polygons) / 2)
    for g in worn.vertex_groups:
        o.vertex_groups.new(name=g.name)
    mod("DATA_TRANSFER", object=worn, use_vert_data=True, data_types_verts={"VGROUP_WEIGHTS"}, vert_mapping="POLYINTERP_NEAREST",
        layers_vgroup_select_src="ALL", layers_vgroup_select_dst="NAME")
    bpy.data.objects.remove(worn)
    m = o.modifiers.new("Armature", "ARMATURE")
    m.object = rig
    bm.free()
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    part = bm.faces.layers.int.get("part") or bm.faces.layers.int.new("part")
    for f in bm.faces:
        f[part] = of[skin.find_nearest(f.calc_center_median())[2]]
    print("SKIN", len(bm.faces), "odd edges", sum(len(e.link_faces) != 2 for e in bm.edges))

    # --- where it ends: a tilted ring round the neck, a square cut at each wrist
    nk = bone["neck_01"]
    collar = lambda p: (p.z - (nk.z + 0.018)) + 0.42 * (p.y - nk.y)
    arm = {}
    for side, s in (("l", -1), ("r", 1)):
        S, E, W = bone["upperarm_" + side], bone["lowerarm_" + side], bone["hand_" + side]
        arm[1 if W.x > 0 else -1] = (S, E, W, (E - S).cross(W - E).normalized())
    sgn = lambda x: 1 if x > 0 else -1

    def wrist(p):       # past the wrist: > 0
        S, E, W, _ = arm[sgn(p.x)]
        d = (W - E).normalized()
        return (p - W).dot(d) + 0.006

    is_arm = lambda f: f[part] == 3
    cut(bm, collar)
    # Only the arms have wrists: a cut plane also runs through a hip.
    cut(bm, lambda p: wrist(p) if abs(p.x) > 0.34 else -1.0)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if (is_arm(f) and abs(f.calc_center_median().x) > 0.34 and wrist(f.calc_center_median()) > 0)
                               or (abs(f.calc_center_median().x) < 0.14 and f.calc_center_median().z > 1.42 and f[part] == 0 and collar(f.calc_center_median()) > 0)],
                     context="FACES")
    # bits of the head left inside the neck
    seen, islands = set(), []
    for f in bm.faces:
        if f in seen:
            continue
        stack, isl = [f], []
        seen.add(f)
        while stack:
            g = stack.pop()
            isl.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h not in seen:
                        seen.add(h)
                        stack.append(h)
        islands.append(isl)
    islands.sort(key=len)
    print("islands", [len(i) for i in islands])
    bmesh.ops.delete(bm, geom=[f for i in islands[:-1] for f in i], context="FACES")

    ankle = max(bone["foot_l"].z, bone["foot_r"].z) + 0.035
    # --- zones and the seam line of each
    groin = lambda p: p.z - (0.785 + 0.85 * abs(p.x))
    shoulder = lambda p: (p - arm[sgn(p.x)][0]).dot((arm[sgn(p.x)][1] - arm[sgn(p.x)][0]).normalized()) - 0.035
    cut(bm, lambda p: groin(p) if abs(p.x) < 0.30 and 0.7 < p.z < 1.1 else (1 if p.z > 0.9 else -1))
    cut(bm, lambda p: p.z - ankle if p.z < 0.3 else 1)
    cut(bm, lambda p: p.z - LEVEL if abs(p.x) < 0.26 else 1)
    cut(bm, lambda p: shoulder(p) if p.z > 1.2 and abs(p.x) > 0.12 else 1)
    zone = bm.faces.layers.int.new("zone")
    for f in bm.faces:
        c = f.calc_center_median()
        f[zone] = ARM if is_arm(f) and shoulder(c) > 0 else FOOT if c.z < ankle and abs(c.x) < 0.3 else LEG if groin(c) < 0 and c.z < 1.1 and not is_arm(f) else TRUNK
        f[part] = {FOOT: 4, ARM: 3, LEG: 2}.get(f[zone], 0 if c.z > LEVEL else 1)
    # the trunk's side seam runs through its widest points
    side = {}
    for v in bm.verts:
        if 0.80 < v.co.z < 1.40 and all(f[zone] == TRUNK for f in v.link_faces):
            side.setdefault(int(v.co.z / 0.04), []).append((abs(v.co.x), v.co.y))
    line = sorted((k * 0.04 + 0.02, sum(y for _, y in t) / len(t)) for k, t in
                  ((k, sorted(s, reverse=True)[:max(3, len(s) // 6)]) for k, s in side.items()))
    line = [(z, sum(y for zz, y in line if abs(zz - z) < 0.15) / sum(1 for zz, _ in line if abs(zz - z) < 0.15)) for z, _ in line]

    def along(table, z):
        if z <= table[0][0]:
            return table[0][1]
        for (z0, y0), (z1, y1) in zip(table, table[1:]):
            if z <= z1:
                return y0 + (y1 - y0) * (z - z0) / (z1 - z0)
        return table[-1][1]

    hip = along(line, 0.86)
    leg = sorted([(0.0, bone["foot_l"].y - 0.004), (bone["foot_l"].z, bone["foot_l"].y - 0.004), (bone["calf_l"].z, bone["calf_l"].y + 0.002), (0.80, hip)] + [(z, y) for z, y in line if z > 0.86])
    fields = {TRUNK: lambda p: p.y - along(line, p.z), LEG: lambda p: p.y - along(leg, p.z), FOOT: lambda p: 1.0,
              ARM: lambda p: (p - arm[sgn(p.x)][0]).dot(arm[sgn(p.x)][3])}
    pipe = bm.faces.layers.int.new("pipe")
    for z in (TRUNK, LEG, ARM):
        for off in (-PIPING, PIPING):
            cut_in(bm, z, zone, lambda p: fields[z](p) - off)
    chart = bm.faces.layers.int.new("chart")
    for f in bm.faces:
        c, z = f.calc_center_median(), f[zone]
        d = fields[z](c)
        f[pipe] = int(z != FOOT and abs(d) < PIPING and not (z == TRUNK and c.z > 1.36))
        half = 0 if z == FOOT else 1 if d > 0 else 2
        f[chart] = z * 10 + half + (100 if z != TRUNK and c.x > 0 else 0) + (1000 if f[pipe] else 0)
    # cuffs and collar: a line round, trim beyond it
    cut_in(bm, ARM, zone, lambda p: wrist(p) + CUFF)
    cut_in(bm, TRUNK, zone, lambda p: collar(p) + COLLAR)
    trim = bm.faces.layers.int.new("trim")
    for f in bm.faces:
        c = f.calc_center_median()
        band = (f[zone] == ARM and wrist(c) > -CUFF) or (f[zone] == TRUNK and c.z > 1.40 and abs(c.x) < 0.14 and collar(c) > -COLLAR)
        if band:
            f[chart] += 2000
        f[trim] = int(band or f[pipe] or f[zone] == FOOT)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])

    # --- lift it off the skin; close each end with a rolled edge
    bm.normal_update()
    normal = {v: v.normal.copy() for v in bm.verts}
    for v in bm.verts:
        n = sum(1 for f in v.link_faces if f[trim]) / max(1, len(v.link_faces))
        v.co += normal[v] * (LIFT + (TRIM_LIFT if n == 1 or (n > 0.4 and any(f[chart] >= 2000 for f in v.link_faces)) else 0))
        # the neck and the hands are the only skin that still draws: stay clear of it
        at, up, _, _ = head.find_nearest(v.co)
        gap = (v.co - at).dot(up)
        if gap < 0.003 and (v.co - at).length < 0.03 and (v.co - at - up * gap).length < 0.002:     # over it, not beside its edge
            v.co += up * (0.003 - gap)
    rim = [e for e in bm.edges if e.is_boundary]
    got = bmesh.ops.extrude_edge_only(bm, edges=rim)
    for v in got["geom"]:
        if isinstance(v, bmesh.types.BMVert):
            v.co -= sum((e.other_vert(v).normal for e in v.link_edges), Vector()).normalized() * 0.004
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    for f in bm.faces:
        for e in f.edges:
            if len(e.link_faces) == 2:
                e.seam = e.link_faces[0][chart] != e.link_faces[1][chart]
        f.smooth = True
        f.material_index = 2 if f[zone] == FOOT else f[trim]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    for name in ("undersuit", "undersuit_trim", "undersuit_sock"):
        m = bpy.data.materials.new(name)
        o.data.materials.append(m)
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.2, 0.2, 0.2, 1)

    # --- cloth: unwrap each panel, turn it upright, scale it to metres
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    o.data.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    bm = bmesh.new()
    bm.from_mesh(o.data)
    uv, chart, zone = bm.loops.layers.uv.active, bm.faces.layers.int["chart"], bm.faces.layers.int["zone"]
    groups = {}
    for f in bm.faces:
        groups.setdefault(f[chart], []).append(f)

    def up(p, z):       # height on the trunk and legs, back towards the shoulder on an arm
        if z != ARM:
            return p.z
        S, E, W, _ = arm[sgn(p.x)]
        return -(p - S).dot((W - S).normalized())

    for key, faces in groups.items():
        # islands of a chart apart (two cuffs of one arm), each its own frame
        todo = set(faces)
        while todo:
            f = todo.pop()
            isl, stack = [f], [f]
            while stack:
                g = stack.pop()
                for e in g.edges:
                    if e.seam:
                        continue
                    for h in e.link_faces:
                        if h in todo:
                            todo.discard(h)
                            isl.append(h)
                            stack.append(h)
            sxx = sxy = syy = sxh = syh = area2 = area3 = 0
            L = [(l[uv].uv, up(l.vert.co, f[zone])) for f in isl for l in f.loops]
            mu = sum((u for u, _ in L), Vector((0, 0))) / len(L)
            mh = sum(h for _, h in L) / len(L)
            for u, h in L:
                x, y, k = u.x - mu.x, u.y - mu.y, h - mh
                sxx += x * x; sxy += x * y; syy += y * y; sxh += x * k; syh += y * k
            det = sxx * syy - sxy * sxy
            if abs(det) < 1e-16:
                continue
            g = Vector(((sxh * syy - syh * sxy) / det, (syh * sxx - sxh * sxy) / det))
            for f in isl:
                a, b, c = (l[uv].uv for l in f.loops)
                area2 += (b - a).cross(c - a) / 2
                area3 += f.calc_area()
            k = math.sqrt(area3 / max(1e-12, abs(area2))) / TILE
            t = math.pi / 2 - math.atan2(g.y, g.x)
            co, si, flip = math.cos(t), math.sin(t), -1 if area2 < 0 else 1
            for f in isl:
                for l in f.loops:
                    d = l[uv].uv - mu
                    l[uv].uv = (flip * (co * d.x - si * d.y) * k, (si * d.x + co * d.y) * k + mh / TILE)
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()
    # Parts apart, with the whole garment's normals: no line where they meet.
    nrm = [v.normal.copy() for v in o.data.vertices]
    where = {}
    for v, n in zip(o.data.vertices, nrm):
        where[tuple(round(c, 6) for c in v.co)] = n
    parts = [f.value for f in o.data.attributes["part"].data]
    made = []
    for i, name in enumerate(PARTS):
        c = o.copy()
        c.data = o.data.copy()
        c.name = c.data.name = name + "__under"
        bpy.context.collection.objects.link(c)
        bm = bmesh.new()
        bm.from_mesh(c.data)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[f for f, p in zip(bm.faces, parts) if p != i], context="FACES")
        if name == "torso":
            made_of = {}
            for tri in lid:
                f = bm.faces.new([made_of.setdefault(p, None) or made_of.update({p: bm.verts.new(p)}) or made_of[p] for p in tri])
                for l in f.loops:
                    l[bm.loops.layers.uv.active].uv = (l.vert.co.x / TILE, l.vert.co.y / TILE)
            for p, v in made_of.items():
                for g, w in lid_weights[p].items():
                    v[bm.verts.layers.deform.active][g] = w
        bm.to_mesh(c.data)
        bm.free()
        for a in ("part", "neck", "zone", "pipe", "chart", "trim"):
            if a in c.data.attributes:
                c.data.attributes.remove(c.data.attributes[a])
        c.data.normals_split_custom_set_from_vertices([where.get(tuple(round(x, 6) for x in v.co), Vector((0, 0, 1))) for v in c.data.vertices])
        made.append(c)
    bpy.data.objects.remove(o)
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    for c in made:
        c.select_set(True)
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_yup=True, export_animations=False,
                              export_skins=True, export_def_bones=False, export_texcoords=True, export_normals=True, export_tangents=True,
                              export_materials="EXPORT")
    tris = sum(len(c.data.polygons) for c in made)
    print("UNDERSUIT", body, tris, {c.name: len(c.data.polygons) for c in made})
    # The manifest row (item_rows.py): it covers all the body wears and every bare part but head and hands.
    art = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
    wearer = next(a for a in json.load(open(os.path.join(art, "manifest.json")))["assets"] if a["id"] == body)
    covers = [f"{m}/{n}" for m in ("arms", "chest", "torso", "legs") for n in wearer["surfaces"][m] if (m, n) != ("arms", "skin")]
    print("ITEM", json.dumps({"id": "undersuit@" + body, "file": os.path.abspath(out), "tris": tris, "source": "tools/bpy/undersuit_body.py",
                              "description": f"The undersuit as {body} wears it: a second skin from wrists to neck to soles. An undersuit item gives it its cloth.",
                              "arms": True, "covers": covers}))


def cut_in(bm, z, zone, f):
    """cut(), on the faces of one zone only."""
    sub = [x for x in bm.faces if x[zone] == z]
    mine = {v for x in sub for v in x.verts}
    val = {v: f(v.co) for v in mine}
    for e in {e for x in sub for e in x.edges}:
        a, c = e.verts
        if val[a] * val[c] >= 0:
            continue
        t = val[a] / (val[a] - val[c])
        if t < 0.03 or t > 0.97:
            val[a if t < 0.5 else c] = 0.0
            continue
        _, n = bmesh.utils.edge_split(e, a, t)
        val[n] = 0.0
    for x in [x for x in bm.faces if x[zone] == z]:
        on = [v for v in x.verts if val.get(v) == 0.0]
        if len(on) == 2 and not any(set(e.verts) == set(on) for e in x.edges):
            bmesh.utils.face_split(x, *on)
    bmesh.ops.triangulate(bm, faces=[x for x in bm.faces if len(x.verts) > 3])


if __name__ == "__main__":
    main(*sys.argv[sys.argv.index("--") + 1:])
