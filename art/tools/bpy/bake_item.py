"""Bake a detailed source mesh onto a light item: one atlas, colour, normal, ORM and glow.

The way from a generated model (Tripo Studio, about 400k triangles) to a thing
one holds: tools/bpy/pulser.py is the first user. All in Blender's frame.
"""
import math

import bmesh
import bpy
import numpy as np


def activate(*objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[-1]


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def light(source, name, keep, planes, target):
    """The faces of `source` whose centre passes `keep`, cut clean along `planes` (point, normal), at about `target` tris."""
    o = source.copy()
    o.data = source.data.copy()
    o.name = name
    bpy.context.collection.objects.link(o)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
    for at, normal in planes:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=at, plane_no=normal, dist=1e-6)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not keep(f.calc_center_median())], context="FACES")
    bm.to_mesh(o.data)
    bm.free()
    activate(o)
    n = tris(o)
    if n > target:
        m = o.modifiers.new("d", "DECIMATE")
        m.ratio = target / n
        m.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier="d")
    return o


def unwrap(objs, margin=0.004):
    """One atlas over every object."""
    activate(*objs)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=margin, area_weight=0.3)
    bpy.ops.object.mode_set(mode="OBJECT")


def _source_image(mat, socket):
    """The image that ends in a Principled input, and the channel of it that is read (None = colour)."""
    link = mat.node_tree.nodes["Principled BSDF"].inputs[socket].links[0]
    if link.from_node.type == "SEPARATE_COLOR":
        return link.from_node.inputs[0].links[0].from_node, link.from_socket.name
    n = link.from_node
    while n.type != "TEX_IMAGE":
        n = next(i for i in n.inputs if i.links).links[0].from_node
    return n, None


def bake(source, objs, size, reach, glow=None, grade=None):
    """Colour, ORM and normal of `source` onto the objects' atlas; `glow(rgb)` picks the lamps' mask off the colour,
    `grade(rgb, orm, at)` changes both in place, `at` = the source point behind each texel. Returns the material, set on every object."""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 4
    sc.render.bake.use_selected_to_active = True
    sc.render.bake.cage_extrusion = reach
    sc.render.bake.max_ray_distance = reach * 2.5
    sc.render.bake.margin = 12
    src = source.data.materials[0]
    nt = src.node_tree
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    surface = out.inputs["Surface"].links[0].from_socket
    colour, _ = _source_image(src, "Base Color")
    rough, rc = _source_image(src, "Roughness")
    metal, mc = _source_image(src, "Metallic")

    mat = bpy.data.materials.new("baked")
    mat.use_nodes = True
    t = mat.node_tree
    images = {}
    for o in objs:
        o.data.materials.clear()
        o.data.materials.append(mat)
        o.data.polygons.foreach_set("material_index", [0] * len(o.data.polygons))

    def run(name, kind, data, deep=False):
        img = bpy.data.images.new(name, size, size, alpha=False, float_buffer=deep)
        img.colorspace_settings.name = "Non-Color" if data else "sRGB"
        node = t.nodes.new("ShaderNodeTexImage")
        node.image = img
        t.nodes.active = node
        for i, o in enumerate(objs):
            activate(source, o)
            sc.render.bake.use_clear = i == 0
            bpy.ops.object.bake(type=kind)
        images[name] = node
        return img

    emit = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(emit.outputs[0], out.inputs["Surface"])
    nt.links.new(colour.outputs["Color"], emit.inputs["Color"])
    base = run("colour", "EMIT", False)
    mix = nt.nodes.new("ShaderNodeCombineColor")
    mix.inputs[0].default_value = 1.0
    for img, ch, slot in ((rough, rc, 1), (metal, mc, 2)):
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(img.outputs["Color"], sep.inputs[0])
        nt.links.new(sep.outputs[ch or "Red"], mix.inputs[slot])
    nt.links.new(mix.outputs[0], emit.inputs["Color"])
    run("orm", "EMIT", True)
    if grade:     # light cannot be negative: the point is baked 1 m off
        geo, off = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeVectorMath")
        off.inputs[1].default_value = (1, 1, 1)
        nt.links.new(geo.outputs["Position"], off.inputs[0])
        nt.links.new(off.outputs[0], emit.inputs["Color"])
        at = np.array(run("at", "EMIT", True, True).pixels[:], "f").reshape(-1, 4)[:, :3] - 1
    nt.links.new(surface, out.inputs["Surface"])
    run("normal", "NORMAL", True)

    p = t.nodes["Principled BSDF"]
    t.links.new(images["colour"].outputs["Color"], p.inputs["Base Color"])
    sep = t.nodes.new("ShaderNodeSeparateColor")
    t.links.new(images["orm"].outputs["Color"], sep.inputs[0])
    t.links.new(sep.outputs["Green"], p.inputs["Roughness"])
    t.links.new(sep.outputs["Blue"], p.inputs["Metallic"])
    nm = t.nodes.new("ShaderNodeNormalMap")
    t.links.new(images["normal"].outputs["Color"], nm.inputs["Color"])
    t.links.new(nm.outputs[0], p.inputs["Normal"])
    if grade:
        orm = images["orm"].image
        rgb, m = (np.array(i.pixels[:], "f").reshape(-1, 4) for i in (base, orm))
        grade(rgb, m, at)
        for i, a in ((base, rgb), (orm, m)):
            i.pixels = np.clip(a, 0, 1).ravel().tolist()
    if glow:
        px = np.array(base.pixels[:], "f").reshape(-1, 4)
        lamp = px.copy()
        lamp[:, :3] *= glow(px[:, :3])[:, None]
        img = bpy.data.images.new("glow", size, size, alpha=False)
        img.pixels = lamp.ravel().tolist()
        img.scale(size // 4, size // 4)
        node = t.nodes.new("ShaderNodeTexImage")
        node.image = img
        t.links.new(node.outputs["Color"], p.inputs["Emission Color"])
        p.inputs["Emission Strength"].default_value = 1.0
    for img in bpy.data.images:
        if img.name.split(".")[0] in ("colour", "orm", "normal", "glow"):
            img.pack()
    return mat
