"""Reduce the approved TRELLIS.2 source (field/lantern.png, 512, seed 42).
blender -b -P art/tools/bpy/lantern_lily.py -- path/to/model.glb
Sample albedo before discarding UVs so the small plant needs no atlas.
"""
import json
from pathlib import Path
import sys
import bpy
import numpy as np

art = Path(__file__).resolve().parents[2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=sys.argv[-1])
obj = next(o for o in bpy.context.scene.objects if o.type == 'MESH')
mesh = obj.data
assert not mesh.validate() and len(mesh.materials) == 1
image = next(n.image for n in mesh.materials[0].node_tree.nodes
             if n.type == 'TEX_IMAGE' and n.image.colorspace_settings.name == 'sRGB')
w, h = image.size
pixels = np.empty(w*h*4, dtype=np.float32)
image.pixels.foreach_get(pixels)
pixels = pixels.reshape(h, w, 4)
uv = np.empty(len(mesh.loops)*2, dtype=np.float32)
mesh.uv_layers.active.data.foreach_get("uv", uv)
xy = (uv.reshape(-1, 2) * [w, h]).astype(int)
samples = pixels[xy[:, 1] % h, xy[:, 0] % w]
samples[:, 3] = 1
mesh.materials.clear()
mesh.uv_layers.remove(mesh.uv_layers.active)
bpy.context.view_layer.objects.active = obj
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
# Close tiny holes between reconstructed leaves and transfer the nearest
# surface colours onto a single lightweight voxel remesh.
from mathutils.kdtree import KDTree
tree = KDTree(len(mesh.loops))
for i, loop in enumerate(mesh.loops):
    tree.insert(mesh.vertices[loop.vertex_index].co, i)
tree.balance()
mesh.remesh_voxel_size = .029
bpy.ops.object.voxel_remesh()
mesh = obj.data
import bmesh
bm = bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.triangulate(bm, faces=list(bm.faces))
seen = set()
groups = []
for v in bm.verts:
    if v in seen:
        continue
    group = set()
    pending = [v]
    while pending:
        point = pending.pop()
        if point in seen:
            continue
        seen.add(point)
        group.add(point)
        pending.extend(edge.other_vert(point) for edge in point.link_edges)
    groups.append(group)
bmesh.ops.delete(bm, geom=list(seen - max(groups,key=len)), context='VERTS')
bm.to_mesh(mesh)
bm.free()
mod = obj.modifiers.new('Wetland silhouette', 'DECIMATE')
mod.ratio = 1250/len(mesh.polygons)
bpy.ops.object.modifier_apply(modifier=mod.name)
mesh.validate()
for layer in list(mesh.color_attributes):
    mesh.color_attributes.remove(layer)
colors = mesh.color_attributes.new(name="Color", type="FLOAT_COLOR", domain="POINT")
for v in mesh.vertices:
    _, index, _ = tree.find(v.co)
    colors.data[v.index].color = samples[index]
bottom = min(v.co.z for v in mesh.vertices)
for v in mesh.vertices:
    v.co.z -= bottom
obj.name = 'Lantern lily'
file = 'structs/lantern_lily.glb'
bpy.ops.export_scene.gltf(filepath=str(art/file), export_format='GLB',
    export_vertex_color='ACTIVE', export_materials='NONE')
manifest = art/'manifest.json'
doc = json.loads(manifest.read_text(encoding='utf8'))
key = 'struct.lantern.lily'
row = dict(id=key, file=file, tris=len(mesh.polygons), license='CC0',
    source='tools/bpy/lantern_lily.py', author='Space Adventure',
    description='Lantern wetlands lily from field/lantern.png via TRELLIS.2, reduced in Blender')
for i, asset in enumerate(doc['assets']):
    if asset['id'] == key:
        doc['assets'][i] = row
        break
else:
    doc['assets'].append(row)
manifest.write_text(json.dumps(doc, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
