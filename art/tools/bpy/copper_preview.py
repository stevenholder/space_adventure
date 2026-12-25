"""Run in Blender with the cleaned review scene open, passing -- OUTPUT_DIR."""
import sys
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector

out = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
out.mkdir(parents=True, exist_ok=True)
models = sorted((o for o in bpy.context.scene.objects if o.name.startswith('Copper LOD')), key=lambda o:o.name)
assert len(models) == 3
# Preserve the review shader's linear values in glTF's roughness G and metallic B.
mat = models[0].active_material
mat.name='Rocks'
tree = mat.node_tree
bs = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
sep = bs.inputs['Roughness'].links[0].from_node
tex = sep.inputs[0].links[0].from_node
im = tex.image
a = np.empty(im.size[0]*im.size[1]*4, dtype=np.float32)
im.pixels.foreach_get(a)
px = a.reshape(-1,4)
px[:,1:3] = px[:,0:2].copy()
px[:,0] = 1
packed = bpy.data.images.new('CopperORM',width=im.size[0],height=im.size[1],is_data=True)
packed.pixels.foreach_set(a)
packed.pack()
tex.image = packed
# Blender's procedural bump cannot be exported as a tangent normal map.
tree.links.remove(bs.inputs['Normal'].links[0])
tree.links.new(sep.outputs[1],bs.inputs['Roughness'])
tree.links.new(sep.outputs[2],bs.inputs['Metallic'])
for i,(o,count) in enumerate(zip(models,[5000,2500,1000])):
    bpy.ops.object.select_all(action='DESELECT')
    o.hide_render = False
    o.hide_set(False)
    o.select_set(True)
    bpy.context.view_layer.objects.active=o
    o.data.calc_loop_triangles()
    assert len(o.data.loop_triangles)==count
    o.data.materials[0]=mat
    print(o.name,o.dimensions[:])
    dims=Vector(o.dimensions)
    # Match the original node's bounding envelope for a controlled comparison.
    scale=Vector((1.226/dims.x,1.181/dims.y,.950/dims.z))
    o.location=Vector((0,0,0))
    o.scale*=scale
    bpy.context.view_layer.update()
    pts=[o.matrix_world@v.co for v in o.data.vertices]
    o.location=Vector([-(min(v[j] for v in pts)+max(v[j] for v in pts))/2 for j in (0,1)]+[-min(v.z for v in pts)])
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    o.name='ore'
    print('Export',i,o.dimensions[:])
    bpy.ops.export_scene.gltf(filepath=str(out/f'copper-{i}.glb'),use_selection=True,export_format='GLB',export_animations=False,export_yup=True)
    o.name=f'exported{i}'
