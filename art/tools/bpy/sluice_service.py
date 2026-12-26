"""Tripo Studio field pump 01a2b139-b5d1-7489-9c1a-d0841446fe28.
Run gltf-transform dequantize on the original GLB, then
blender -b -P art/tools/bpy/sluice_service.py -- decoded.glb
"""
import bpy
import sys
import json
import math
from pathlib import Path

art = Path(__file__).resolve().parents[2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=sys.argv[-1])
obj = next(o for o in bpy.context.scene.objects if o.type == 'MESH')
bpy.context.view_layer.objects.active = obj
obj.rotation_euler.z += math.pi/2
obj.scale *= 2.2
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.remove_doubles(threshold=.00001)
bpy.ops.object.mode_set(mode='OBJECT')
mod = obj.modifiers.new('Field service', 'DECIMATE')
mod.ratio = 1440/len(obj.data.polygons)
bpy.ops.object.modifier_apply(modifier=mod.name)
obj.data.validate()
bottom = min(v.co.z for v in obj.data.vertices)
for v in obj.data.vertices:
    v.co.z -= bottom
for image in bpy.data.images:
    image.scale(512, 512)
obj.name = 'Service pump'
file = 'structs/sluice_service.glb'
bpy.ops.export_scene.gltf(filepath=str(art/file), export_format='GLB', export_image_format='JPEG')
manifest = art/'manifest.json'
doc = json.loads(manifest.read_text(encoding='utf8'))
key = 'struct.sluice.service'
row = dict(id=key, file=file, tris=len(obj.data.polygons),
    license='Tripo Studio output, redistribution confirmed by the owner', pbr=True,
    source='Tripo Studio HD v3.1, reduced in tools/bpy/sluice_service.py',
    description='Twin vessel field service pump and pressure dial')
for i, asset in enumerate(doc['assets']):
    if asset['id'] == key:
        doc['assets'][i] = row
        break
else:
    doc['assets'].append(row)
manifest.write_text(json.dumps(doc, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
