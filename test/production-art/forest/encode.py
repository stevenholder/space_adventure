import bpy,pathlib,json
p=pathlib.Path(__file__).resolve().parent
def movie(label,folder,w,h,frames):
 out=p/folder
 bpy.ops.wm.read_factory_settings(use_empty=True)
 s=bpy.context.scene;se=s.sequence_editor_create()
 s.view_settings.view_transform='Standard';s.render.resolution_x=w;s.render.resolution_y=h;s.render.resolution_percentage=100;s.render.fps=24
 s.render.image_settings.file_format='FFMPEG';ff=s.render.ffmpeg;ff.format='MPEG4';ff.codec='H264';ff.constant_rate_factor='HIGH';ff.ffmpeg_preset='REALTIME';ff.audio_codec='NONE'
 s.render.filepath=str(p/(label+'.mp4'));s.render.use_file_extension=False

 s.frame_start=1;s.frame_end=len(frames)
 st=se.strips.new_image(label,str(out/('C%04d.jpg'%frames[0])),1,1)
 for i in frames[1:]:st.elements.append('C%04d.jpg'%i)
 st.frame_final_duration=len(frames);bpy.ops.render.render(animation=True)

import sys,time
for tag in sys.argv[sys.argv.index('--')+1:]:
 bpy.ops.wm.read_factory_settings(use_empty=True)
 w,h=(2560,1440) if tag=='Compare' or tag.endswith('1440') else (3840,2160)
 movie('Forest-'+tag,'frames'+tag,w,h,list(range(480)))
 bpy.ops.wm.read_factory_settings(use_empty=True)
 t=bpy.context.scene.sequence_editor_create().strips.new_movie('Test',str(p/('Forest-'+tag+'.mp4')),1,1)
 print(t.elements[0].orig_width,t.elements[0].orig_height)
 assert t.elements[0].orig_width==w and t.elements[0].orig_height==h
 print('VALIDATED',tag,t.frame_duration,t.fps,flush=True)
 assert t.frame_duration==480 and t.fps==24
