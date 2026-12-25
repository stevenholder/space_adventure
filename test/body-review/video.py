import bpy,time
from pathlib import Path
import sys
root=Path(sys.argv[-1])
s=bpy.context.scene;r=s.render;r.resolution_percentage=100;r.resolution_x=1800;r.resolution_y=900
r.fps=24;r.fps_base=1;r.image_settings.file_format='FFMPEG'
r.ffmpeg.format='MPEG4';r.ffmpeg.codec='H264';r.ffmpeg.constant_rate_factor='HIGH';r.ffmpeg.ffmpeg_preset='GOOD';r.ffmpeg.audio_codec='NONE'
s.view_settings.view_transform='Standard';s.view_settings.look='None'
seq=s.sequence_editor_create()
import sys
for mode in ['Clay','Purple']:
    for strip in list(seq.strips):seq.strips.remove(strip)
    names=[mode+'%03d.png'%i for i in range(240)]
    strip=seq.strips.new_image(mode,str(root/'capture'/names[0]),1,1)
    for nm in names[1:]:strip.elements.append(nm)
    strip.frame_final_duration=len(names)
    s.frame_start=1;s.frame_end=len(names);r.filepath=str(root/'Review'/(mode+'.mp4'))
    bpy.ops.render.render(animation=True)
    check=seq.strips.new_movie(mode,r.filepath,3,len(names)+10)
    assert check.frame_duration==240 and check.elements[0].orig_width==1800
    print('VERIFY',mode,check.frame_duration,check.elements[0].orig_width,check.elements[0].orig_height,flush=True)
    seq.strips.remove(check)
