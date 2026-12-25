import bpy,pathlib
import sys
p=pathlib.Path(sys.argv[sys.argv.index('--')+1]).resolve()
p.mkdir(parents=True,exist_ok=False)
s=bpy.context.scene
for c in bpy.data.collections:
 if not c.name.startswith('V4 '):continue
 rig=next(o for o in c.objects if o.type=='ARMATURE')
 bpy.ops.object.select_all(action='DESELECT')
 for o in c.objects:
  o.hide_set(False);o.select_set(True)
  if o.type=='MESH' and len(o.data.vertices)>5000:
   mat=o.active_material
   for n in list(mat.node_tree.nodes):
    if n.type in ['BUMP','SEPARATE_COLOR'] or (n.type=='TEX_IMAGE' and 'coat' not in n.image.name):mat.node_tree.nodes.remove(n)
   bs=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
   bs.inputs['Roughness'].default_value=.76
   bs.inputs['Metallic'].default_value=0
 bpy.context.view_layer.objects.active=rig
 for i in [1,96,192]:
  s.frame_set(i);print('ROOT',c.name,i,list(rig.location))
 s.frame_set(1)
 bpy.ops.export_scene.gltf(filepath=str(p/(c.name[3:]+'.glb')),use_selection=True,export_animation_mode='SCENE',export_frame_range=True,export_force_sampling=True,export_image_format='JPEG',export_jpeg_quality=94,export_all_influences=False)
