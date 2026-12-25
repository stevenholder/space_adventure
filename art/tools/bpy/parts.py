"""Hard-surface parts in the neutral paint (docs/visual/ITEM_SET.md), and the bake of an item built from them.

Points are the gun's frame: metres, -Z forward, +Y up; `b` turns one into Blender's.
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

import bake_item as bi

ATLAS = 1024
PAINTS = {   # colour, worn colour, metal, roughness, worn roughness, bump size (1/m), bump depth
    "enamel": ((0.60, 0.60, 0.57), (0.17, 0.175, 0.18), 0.0, 0.50, 0.42, 900, 0.03),
    "graphite": ((0.066, 0.069, 0.074), (0.33, 0.34, 0.35), 0.75, 0.50, 0.34, 1400, 0.05),
    "steel": ((0.150, 0.152, 0.155), (0.50, 0.50, 0.50), 0.95, 0.36, 0.26, 700, 0.03),
    "orange": ((0.62, 0.17, 0.018), (0.22, 0.20, 0.18), 0.0, 0.48, 0.42, 900, 0.03),
    "rubber": ((0.020, 0.021, 0.022), (0.055, 0.056, 0.058), 0.0, 0.80, 0.70, 1500, 0.55),
    "dark": ((0.007, 0.007, 0.008), (0.010, 0.010, 0.011), 0.2, 0.75, 0.75, 900, 0.0),
}
PATCHY = False     # a large item: chips gather in patches, not one even speckle
LAMPS = {"cyan": (0.05, 0.85, 0.80), "red": (1.0, 0.07, 0.03)}


def b(p):
    return Vector((p[0], -p[2], p[1]))


# ---- paint: worn edges, dirt in the corners, a fine grain ----------------

def paint(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t, p = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    if name in LAMPS:
        m["glow"] = True
        for out, value in (("colour", (*LAMPS[name], 1)), ("orm", (1, 0.35, 0, 1))):
            c = t.nodes.new("ShaderNodeRGB")
            c.outputs[0].default_value, c.name = value, out
        return m
    base, worn, metal, rough, worn_rough, grain, depth = PAINTS[name]

    def node(kind, **inputs):
        n = t.nodes.new(kind)
        for k, v in inputs.items():
            n.inputs[k].default_value = v
        return n

    def math_(op, a, c, clamp=True):
        n = t.nodes.new("ShaderNodeMath")
        n.operation, n.use_clamp = op, clamp
        for i, v in enumerate((a, c)):
            if hasattr(v, "is_output"):
                t.links.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[0]

    def noise(scale, detail=4.0):
        n = node("ShaderNodeTexNoise", Scale=scale, Detail=detail)
        t.links.new(t.nodes["at"].outputs["Object"], n.inputs["Vector"])
        return n.outputs["Fac"]

    t.nodes.new("ShaderNodeTexCoord").name = "at"
    geo = t.nodes.new("ShaderNodeNewGeometry")
    round_ = node("ShaderNodeBevel", Radius=0.0007)
    round_.samples = 8
    dot = t.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    t.links.new(round_.outputs[0], dot.inputs[0])
    t.links.new(geo.outputs["Normal"], dot.inputs[1])
    ao = node("ShaderNodeAmbientOcclusion", Distance=0.006)
    ao.samples, ao.only_local = 16, True
    # An edge is where the rounded normal leaves the flat one; corners inward are dirt, not wear.
    edge = math_("MULTIPLY", math_("SUBTRACT", 1.0, dot.outputs["Value"]), 7.0)
    edge = math_("MULTIPLY", edge, math_("GREATER_THAN", ao.outputs["AO"], 0.72))
    ragged = math_("MULTIPLY", math_("SUBTRACT", noise(260), 0.40), 7.0)
    wear = math_("MULTIPLY", edge, ragged)
    chips = math_("MULTIPLY", math_("SUBTRACT", noise(170, 6.0), 0.665), 26.0)
    if PATCHY:
        chips = math_("MULTIPLY", chips, math_("MULTIPLY", math_("SUBTRACT", noise(22, 2.0), 0.56), 12.0))
    wear = math_("MAXIMUM", wear, chips if name in ("enamel", "orange") else 0.0)

    tint = node("ShaderNodeMix")
    tint.data_type = "RGBA"
    tint.inputs["A"].default_value, tint.inputs["B"].default_value = (*base, 1), (*worn, 1)
    t.links.new(wear, tint.inputs["Factor"])
    dirt = math_("MULTIPLY_ADD", ao.outputs["AO"], 0.75)
    dirt.node.inputs[2].default_value = 0.25
    cloud = math_("MULTIPLY_ADD", noise(45), 0.30, clamp=False)
    cloud.node.inputs[2].default_value = 0.85
    shade = t.nodes.new("ShaderNodeVectorMath")
    shade.operation, shade.name = "SCALE", "colour"
    t.links.new(tint.outputs["Result"], shade.inputs[0])
    t.links.new(math_("MULTIPLY", dirt, cloud, clamp=False), shade.inputs["Scale"])

    r = t.nodes.new("ShaderNodeMix")
    r.inputs["A"].default_value, r.inputs["B"].default_value = rough, worn_rough
    t.links.new(wear, r.inputs["Factor"])
    metalness = t.nodes.new("ShaderNodeMix")
    metalness.inputs["A"].default_value, metalness.inputs["B"].default_value = metal, max(metal, 0.7) if metal or name in ("enamel", "orange") else 0.0
    t.links.new(wear, metalness.inputs["Factor"])
    orm = t.nodes.new("ShaderNodeCombineColor")
    orm.name = "orm"
    t.links.new(ao.outputs["AO"], orm.inputs[0])
    t.links.new(math_("MULTIPLY", r.outputs["Result"], cloud, clamp=False), orm.inputs[1])
    t.links.new(metalness.outputs["Result"], orm.inputs[2])
    if depth:
        bump = node("ShaderNodeBump", Strength=depth, Distance=0.0006)
        t.links.new(noise(grain, 2.0), bump.inputs["Height"])
        t.links.new(round_.outputs[0], bump.inputs["Normal"])
        t.links.new(bump.outputs[0], p.inputs["Normal"])
    return m


# ---- shapes ----------------------------------------------------------------

def finish(name, mat, bevel=0.0, segments=0):
    o = bpy.context.object
    o.name = name
    if bevel:
        m = o.modifiers.new("b", "BEVEL")
        m.width, m.segments, m.limit_method, m.angle_limit = bevel, segments or (2 if bevel >= 0.0012 else 1), "ANGLE", math.radians(40)
        bpy.ops.object.modifier_apply(modifier="b")
    o.data.materials.append(paint(mat))
    return o


def box(mat, size, at, bevel=0.0010, turn=(0, 0, 0), taper=1.0):
    """`turn` in degrees about the gun's x, y, z; `taper` scales x and z of the bottom face."""
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    for v in o.data.vertices:
        k = taper if v.co.z < 0 else 1.0
        v.co = (v.co.x * size[0] * k, v.co.y * size[2] * k, v.co.z * size[1])
    rot = Matrix.Rotation(math.radians(turn[0]), 4, "X") @ Matrix.Rotation(math.radians(turn[1]), 4, "Z") @ Matrix.Rotation(-math.radians(turn[2]), 4, "Y")
    o.data.transform(Matrix.Translation(b(at)) @ rot)
    return finish("box", mat, min(bevel, min(size) * 0.45))


def slab(mat, outline, width, x=0.0, bevel=0.0015, segments=0, taper=1.0):
    """A plate cut to a side view: (z, y) points, `width` thick across x, its edges bevelled. `taper` narrows its bottom."""
    lo, hi = min(p[1] for p in outline), max(p[1] for p in outline)
    bm = bmesh.new()
    sides = []
    for s in (-0.5, 0.5):
        sides.append([bm.verts.new(b((x + s * width * (taper + (1 - taper) * (y - lo) / (hi - lo)), y, z))) for z, y in outline])
    n = len(outline)
    bm.faces.new(sides[0])
    bm.faces.new(sides[1][::-1])
    for i in range(n):
        bm.faces.new((sides[0][i], sides[0][(i + 1) % n], sides[1][(i + 1) % n], sides[1][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("slab")
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("slab", me)
    bpy.context.collection.objects.link(o)
    bi.activate(o)
    return finish("slab", mat, min(bevel, width * 0.45), segments)


def lathe(mat, profile, at=(0, 0, 0), axis="z", sides=32, squash=(1.0, 1.0), closed=True):
    """A turned part: (along, radius) points round `axis` through `at`. Closed: the profile is a ring of wall
    (a tube); open: a rod whose first and last points may sit on the axis."""
    bm = bmesh.new()
    rings = []
    for along, r in profile:
        if r < 1e-7:
            rings.append([bm.verts.new((0, 0, along))])
            continue
        rings.append([bm.verts.new((r * math.cos(2 * math.pi * (i + 0.5) / sides) * squash[0],
                                    r * math.sin(2 * math.pi * (i + 0.5) / sides) * squash[1], along)) for i in range(sides)])
    pairs = list(zip(rings, rings[1:] + ([rings[0]] if closed else [])))
    for p, q in (pairs if closed else pairs[:len(rings) - 1]):
        for i in range(sides):
            j = (i + 1) % sides
            f = [p[i % len(p)], p[j % len(p)], q[j % len(q)], q[i % len(q)]]
            f = list(dict.fromkeys(f))
            if len(f) > 2:
                bm.faces.new(f)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("lathe")
    bm.to_mesh(me)
    bm.free()
    # local z -> the gun's axis: z (back), x (right) or y (up)
    turn = {"z": Matrix.Rotation(math.radians(90), 4, "X"), "x": Matrix.Rotation(math.radians(90), 4, "Y"), "y": Matrix()}[axis]
    me.transform(Matrix.Translation(b(at)) @ turn)
    o = bpy.data.objects.new("lathe", me)
    bpy.context.collection.objects.link(o)
    bi.activate(o)
    return finish("lathe", mat)


def tube(mat, z0, z1, outer, inner, y=0.0, c=0.0008, **k):
    """A chamfered pipe along the bore from z0 (back) to z1 (front)."""
    s = 1 if z1 > z0 else -1
    return lathe(mat, [(z0, outer - c), (z0 + s * c, outer), (z1 - s * c, outer), (z1, outer - c), (z1, inner), (z0, inner)], at=(0, y, 0), **k)


def rod(mat, a0, a1, r, at, axis, c=0.0005, sides=12):
    s = 1 if a1 > a0 else -1
    return lathe(mat, [(a0, 0), (a0, r - c), (a0 + s * c, r), (a1 - s * c, r), (a1, r - c), (a1, 0)], at=at, axis=axis, sides=sides, closed=False)


def screw(at, side, r=0.0022):
    """A socket-head screw proud of a side face (x) by half a millimetre."""
    head = [(side * -0.0008, r), (side * 0.0004, r), (side * 0.0007, r - 0.0004), (side * 0.0007, 0)]
    return [lathe("steel", head, at=at, axis="x", sides=10, closed=False),
            lathe("dark", [(side * 0.0007, r * 0.5), (side * 0.0009, r * 0.5), (side * 0.0009, 0)], at=at, axis="x", sides=6, closed=False)]


def cut(objs, cutters):
    """Take the cutters out of each object; the cut walls are dark."""
    for o in objs:
        for c in cutters:
            m = o.modifiers.new("cut", "BOOLEAN")
            m.object, m.operation, m.solver = c, "DIFFERENCE", "EXACT"
            m.material_mode = "TRANSFER"
            bi.activate(o)
            bpy.ops.object.modifier_apply(modifier="cut")
    for c in cutters:
        bpy.data.objects.remove(c)
    return objs


def lens(o):
    """Make a shape a coated front lens: only its faces that look ahead stay, and they are drawn from the front only."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.normal_update()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.y < 0.5], context="FACES")   # ahead is Blender's +Y
    bm.to_mesh(o.data)
    bm.free()
    m = bpy.data.materials.get("lens") or bpy.data.materials.new("lens")
    m.use_nodes, m.use_backface_culling = True, True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (0.035, 0.12, 0.20, 1)
    p.inputs["Metallic"].default_value, p.inputs["Roughness"].default_value = 0.6, 0.12
    o.data.materials[0] = m
    return o


# ---- bake --------------------------------------------------------------------

def bake(objs, atlas=ATLAS):
    """The painted objects' own materials onto one atlas; a lens keeps its own surface."""
    sc = bpy.context.scene
    sc.render.engine, sc.cycles.samples = "CYCLES", 24
    sc.render.bake.use_selected_to_active = False
    mats = list({m for o in objs for m in o.data.materials if m.name != "lens"})
    done = bpy.data.materials.new("baked")
    done.use_nodes = True
    t, p = done.node_tree, done.node_tree.nodes["Principled BSDF"]
    spare = bpy.data.images.new("spare", 8, 8)
    out = {}
    lens_mat = bpy.data.materials.get("lens")
    if lens_mat:
        lens_mat.node_tree.nodes.active = n = lens_mat.node_tree.nodes.new("ShaderNodeTexImage")
        n.image = spare
    for name, data in (("colour", False), ("orm", True), ("glow", False), ("normal", True)):
        size = atlas // 2 if name == "glow" else atlas
        if name == "glow" and not any(m.get("glow") for m in mats):
            continue
        sc.render.bake.margin = 1 if name == "glow" else 8     # a lamp must not run onto its neighbour
        img = bpy.data.images.new(name, size, size, alpha=False)
        img.colorspace_settings.name = "Non-Color" if data else "sRGB"
        for m in mats:
            nt = m.node_tree
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = img
            nt.nodes.active = tex
            surface = nt.nodes["Material Output"].inputs["Surface"]
            if name == "normal":
                nt.links.new(nt.nodes["Principled BSDF"].outputs[0], surface)
                continue
            e = nt.nodes.new("ShaderNodeEmission")
            nt.links.new(e.outputs[0], surface)
            if name != "glow" or m.get("glow"):
                nt.links.new(nt.nodes["orm" if name == "orm" else "colour"].outputs[0], e.inputs["Color"])
            else:
                e.inputs["Color"].default_value = (0, 0, 0, 1)
        for i, o in enumerate(objs):
            bi.activate(o)
            sc.render.bake.use_clear = i == 0
            bpy.ops.object.bake(type="NORMAL" if name == "normal" else "EMIT")
        img.pack()
        out[name] = t.nodes.new("ShaderNodeTexImage")
        out[name].image = img
    t.links.new(out["colour"].outputs["Color"], p.inputs["Base Color"])
    sep = t.nodes.new("ShaderNodeSeparateColor")
    t.links.new(out["orm"].outputs["Color"], sep.inputs[0])
    t.links.new(sep.outputs["Green"], p.inputs["Roughness"])
    t.links.new(sep.outputs["Blue"], p.inputs["Metallic"])
    nm = t.nodes.new("ShaderNodeNormalMap")
    t.links.new(out["normal"].outputs["Color"], nm.inputs["Color"])
    t.links.new(nm.outputs[0], p.inputs["Normal"])
    if "glow" in out:
        t.links.new(out["glow"].outputs["Color"], p.inputs["Emission Color"])
        p.inputs["Emission Strength"].default_value = 1.0
    for o in objs:
        for i, m in enumerate(o.data.materials):
            if m.name != "lens":
                o.data.materials[i] = done


# ---- a script of items --------------------------------------------------------

def build(items, script, atlas=ATLAS, margin=0.003, views=None):
    """`-- OUT_DIR [id ...]`: make each item (id -> function giving its parts and {node: point}) and print its manifest row.
    The function's docstring is the row's description; `atlas` is one size, or {id: size};
    `margin` the room between the atlas's islands (more, where a lamp shines on its neighbour); `views` {id: "yaw pitch"} the
    icon's camera, printed for tools/items.sh, which runs this."""
    args = sys.argv[sys.argv.index("--") + 1:]
    for item in args[1:] or items:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        made, nodes = items[item]()
        bi.activate(*made)
        bpy.ops.object.join()
        o = bpy.context.object
        o.name = o.data.name = item
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
        o.modifiers.new("tri", "TRIANGULATE")
        bpy.ops.object.modifier_apply(modifier="tri")
        bi.unwrap([o], margin)
        bake([o], atlas.get(item, ATLAS) if isinstance(atlas, dict) else atlas)
        for name, at in nodes.items():
            e = bpy.data.objects.new(name, None)
            bpy.context.collection.objects.link(e)
            e.location, e.parent = b(at), o
        bpy.ops.object.select_all(action="SELECT")
        out = os.path.abspath(os.path.join(args[0], item.replace(".", "_") + ".glb"))
        bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_image_format="JPEG", export_jpeg_quality=90,
                                  export_apply=True, export_animations=False)
        if item in (views or {}):
            print("VIEW", views[item])
        print("ITEM", json.dumps(dict(id=item, file=out, tris=bi.tris(o), source="tools/bpy/" + os.path.basename(script),
                                      description=" ".join((items[item].__doc__ or "").split()))))
