"""Compare player GLBs or a saved previous sculpt with the close mesh in clay."""
import sys,gzip,struct,math
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector,Matrix
root=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(root/'art/tools/bpy'))
from colonist_sculpt import read_glb,unit
from shutil import copyfile
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
if not args:
    args=['BCD','Portrait,Back,Front,Palm,Features,Fingers,Profile,Thumb,LeftBack,LeftPalm,LeftThumb']
compare_faces='--before' in args
out=root/('art/build/face-review' if compare_faces else 'art/build/anatomy')
if '--out' in args:
    out=Path(args[args.index('--out')+1]).resolve()
out.mkdir(exist_ok=True,parents=True)
before=Path(args[args.index('--before')+1]) if compare_faces else None
if args[1]!='Lineup':
    gallery=root/'test/body-review'
    if compare_faces:
        html=(gallery/'faces.html').read_text(encoding='utf-8')
        views=set(args[1].split(','))
        if {'Nose','Ear','Bridge','FarEar'}<=views:
            study,title='detail','Noses &amp; ears'
            if 'Rim' in views:
                study,title='rim','Nostril contours'
            if {'Lips','Corner','Rim','Mouth'}<=views:
                study,title='lips','Lips &amp; mouth corners'
                if {'Jaw','Chin','Lower'}<=views:
                    study,title='jaw','Jawlines &amp; chins'
            html=html.replace('data-study="portrait"',f'data-study="{study}"').replace(
                'Cheekbones &amp; eyelids',title)
        (out/'Review.html').write_text(html,encoding='utf-8')
    else:
        copyfile(gallery/'sculpt.html',out/'Review.html')
def read(name,heavy,husky=False,old=False):
    parts,bn,matrices=read_glb(root/f'art/chars/{name}.glb')
    surfaces={}
    directory=before if old else root/'client/godot/Game'
    with gzip.open(directory/f'{name}.sculpt.gz','rb') as f:
        def array(h,w,dt):
            return np.frombuffer(f.read(h*w*np.dtype(dt).itemsize),dt).reshape(h,w)
        def skin(key):
            count,n,nt=struct.unpack('<iii',f.read(12))
            a,tri=parts[key,'skin']
            pos=array(2*n,3,'<f4')
            norm=array(2*n,3,'<i2')/32767
            joints=array(n,4,'u1')
            weights=array(n,4,'<u2')/65535
            if key=='head':uv=array(n,2,'<f4')
            indices=array(nt//3,3,'<i4')[:,[0,2,1]]
            mix=lambda x:x[:n]*(1-heavy)+x[n:]*heavy
            surfaces[key]=[(a['POSITION'],tri,a['NORMAL']),
                           (np.vstack([a['POSITION'],mix(pos)]),indices,np.vstack([a['NORMAL'],unit(mix(norm))]))]
        def feature(key,legacy=False):
            a,t=parts['head',key]
            if legacy:
                surfaces[key]=[a['POSITION'],a['NORMAL'],t,a['COLOR_0']]
            else:
                n0,count,ni=struct.unpack('<iii',f.read(12))
                pts=array(count,3,'<f4')
                normal=unit(array(count,3,'<i2')/32767.)
                f.read(count*12)
                faces=array(ni//3,3,'<i4')[:,[0,2,1]]-n0
                source=array(count,1,'<i4').ravel()
                surfaces[key]=[pts,normal,faces,a['COLOR_0'][source]]
        skin('head')
        skin('arms')
        # Earlier bakes either have no feature patches or share a single
        # male face. The saved comparison must reflect that original state.
        legacy=old and not f.peek(1)
        for key in ('eye','brow'):
            feature(key,legacy)
        if husky and (not old or f.peek(1)):
            skin('head')
            for key in ('eye','brow'):
                feature(key)
    if not old:
        if compare_faces:
            _,original,_,_=read(name,heavy,husky,True)
            surfaces['head'][0]=original['head'][1]
        for key in ['eye','brow']:
            a,tri=parts['head',key]
            current=original[key] if compare_faces else [a['POSITION'],a['NORMAL'],tri,a['COLOR_0']]
            surfaces[key]=[current,surfaces[key]]
    return parts,surfaces,bn,matrices

bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene;r=s.render;r.engine='CYCLES';s.cycles.samples=10;s.cycles.use_denoising=True;s.cycles.max_bounces=2
s.world=bpy.data.worlds.new('Studio')
s.world.color=(.28,.325,.4)
s.view_settings.view_transform='AgX'
s.view_settings.look='AgX - Medium High Contrast'
r.resolution_percentage=100;r.resolution_x=1200;r.resolution_y=580;r.image_settings.file_format='PNG'
def add(name,data):
    ob=bpy.data.objects.new(name,data);s.collection.objects.link(ob);return ob
cam=add('Comparison',bpy.data.cameras.new('Comparison'));s.camera=cam
cam.data.type='ORTHO';cam.data.ortho_scale=2.1;cam.location=(0,-4,0);cam.rotation_euler=(math.pi/2,0,0)
for loc,energy,size,color in [((-2.6,-1.5,2.3),214,2.2,(1,.87,.75)),((2,-1,1),38,2.5,(.8,.87,1)),((.5,1.8,2.5),230,2,(1,.95,.84))]:
    lamp=bpy.data.lights.new('Area','AREA');lamp.energy=energy;lamp.shape='DISK';lamp.size=size;lamp.color=color
    obj=add('Studio',lamp);obj.location=loc;obj.rotation_euler=(-Vector(loc)).to_track_quat('-Z','Y').to_euler()
def material(n,col,rough=.55):
    m=bpy.data.materials.new(n);m.diffuse_color=(*col,1);m.roughness=rough;return m
skin=material('Ochre',(.54,.374,.26));eye=material('Eyes',(.7,.588,.49),.35);brow=material('Brows',(.37,.242,.16))
bg=material('Slate',(.029,.052,.076));bg.use_nodes=True
ns=bg.node_tree; em=ns.nodes.new('ShaderNodeEmission');em.inputs[0].default_value=(.026,.046,.068,1);ns.links.new(em.outputs[0],ns.nodes.get('Material Output').inputs[0])
bpy.ops.mesh.primitive_plane_add(size=6,location=(0,2.3,0),rotation=(math.pi/2,0,0));bpy.context.object.data.materials.append(bg)
def text(msg,loc):
    font=bpy.data.curves.new('Label','FONT');font.body=msg;font.size=.034;font.align_x='CENTER';font.align_y='CENTER'
    ob=add('Label',font);ob.location=loc;ob.rotation_euler=(math.pi/2,0,0);font.materials.append(eye)
    return ob

iris=material('Clay iris',(.16,.087,.051),.34)
pupil=material('Pupil',(.035,.021,.012),.30)
# Each side has an independent view layer. This keeps camera and lights in
# identical positions and prevents shadows from crossing between faces.
panels={}
for side,label in [(-1,'Before'),(1,'After')]:
    col=bpy.data.collections.new(label)
    s.collection.children.link(col)
    panels[side]=col
s.view_layers[0].name='Before'
s.view_layers.new('After')
s.view_layers['Before'].layer_collection.children['After'].exclude=True
s.view_layers['After'].layer_collection.children['Before'].exclude=True

def isolate(obj,side):
    panels[side].objects.link(obj)
    s.collection.objects.unlink(obj)

def compare():
    s.use_nodes=True
    nodes=s.node_tree.nodes
    nodes.clear()
    link=s.node_tree.links.new
    blend=nodes.new('CompositorNodeMixRGB')
    for side in [-1,1]:
        src=nodes.new('CompositorNodeRLayers')
        src.layer=panels[side].name
        shift=nodes.new('CompositorNodeTranslate')
        shift.inputs[1].default_value=side*r.resolution_x/4
        link(src.outputs[0],shift.inputs[0])
        frame=nodes.new('CompositorNodeAlphaOver')
        link(src.outputs[0],frame.inputs[1])
        link(shift.outputs[0],frame.inputs[2])
        link(frame.outputs[0],blend.inputs[1 if side==-1 else 2])
    split=nodes.new('CompositorNodeBoxMask')
    split.x=.75
    split.y=.5
    split.mask_width=.5
    split.mask_height=1
    link(split.outputs[0],blend.inputs[0])
    final=nodes.new('CompositorNodeComposite')
    link(blend.outputs[0],final.inputs[0])

def model(name,v,tri,norm,origin,rot,scale,side,mat,colors=None):
    x=((v-origin)@rot.T)*scale
    good=(v[:,0]*np.sign(origin[0])>.31) if name=='arms' else np.ones(len(v),bool)
    faces=tri[good[tri].all(1)]
    verts,idx=np.unique(faces.ravel(),return_inverse=True)
    if not len(verts):return
    if np.linalg.det(rot)<0:idx=idx.reshape(-1,3)[:,::-1]
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata((x[verts]+[0,0,-.035]).tolist(),[],idx.reshape(-1,3).tolist())
    mesh.update()
    for poly in mesh.polygons:poly.use_smooth=True
    mesh.normals_split_custom_set_from_vertices((norm[verts]@rot.T).tolist())
    obj=add(name,mesh);mesh.materials.append(mat)
    if colors is not None:
        # Use the same existing iris rings and pupil on both sides.
        mesh.materials.append(iris);mesh.materials.append(pupil)
        # Keep the clay rings uniform. Isolated baked catchlights in the
        # source colours would otherwise read as white triangles in clay.
        spokes=len(colors)//20
        for face,ring in zip(mesh.polygons,(faces//spokes%10).min(1)):
            face.material_index=2 if ring==0 else (1 if ring<4 else 0)
    isolate(obj,side)
    return obj
def render(tag,view,parts,surfaces,bn,matrices):
    keep=set(s.objects)
    female=tag=='C'
    angles={'Front':0.,'Portrait':.67,'Profile':1.53,'Features':0,'Eyes':.045,'Mouth':-.32,
            'Lips':0.,'Corner':1.04,'Jaw':0.,'Chin':1.47,'Lower':-.82,
            'Nose':.26,'Rim':-.20,'Bridge':-1.24,'Ear':1.22,'FarEar':-1.77}
    head=view in angles
    key='head' if head else 'arms'
    if head:
        origin=np.array([0,1.645,-.059])
        scale=3.57
        rot=np.array(Matrix.Rotation(angles[view],3,'Z'))@np.array([[1,0,0],[0,0,1],[0,1,0]])
        if view=='Features':origin=np.array([0,1.618,-.114]);scale=5.75
        if view=='Eyes':origin=np.array([0,1.654,-.142]);scale=8.89
        if view=='Mouth':origin=np.array([0,1.584,-.15]);scale=11.05
        if view=='Lips':
            origin=np.array([0,1.581+.004*female,-.15])
            scale=13.35
        if view=='Corner':
            origin=np.array([-.014,1.582+.004*female,-.15+.003*female])
            scale=15.2
        if view in ('Jaw','Chin','Lower'):
            origin=np.array([0,1.570+.003*female,-.104])
            scale=6.93
            if view=='Lower':
                origin=np.array([.003,1.568+.003*female,-.098])
                scale=6.49
                rot=np.array(Matrix.Rotation(-.22,3,'X'))@rot
        if view in ('Nose','Bridge'):
            origin=np.array([0,1.623+.003*female,-.15])
            scale=10.9
            if view=='Nose':
                rot=np.array(Matrix.Rotation(-.24,3,'X'))@rot
        if view=='Rim':
            origin=np.array([0,1.611+.005*female,-.158+.004*female])
            scale=17.3
            rot=np.array(Matrix.Rotation(-.50,3,'X'))@rot
        if view in ('Ear','FarEar'):
            origin=np.array([-.075 if view=='Ear' else .075,1.634,-.045])
            scale=11.3
    else:
        left=view.startswith('Left')
        hand='_l' if left else '_r'
        b=lambda k:matrices[bn.index(k+hand),:3,3]
        m=b('middle_01')-b('hand')
        y=unit(m)
        z=unit(np.cross(b('pinky_01')-b('index_01'),y))*(-1 if left else 1)
        x=unit(np.cross(y,z))
        scale=4.08 if female else 3.88
        origin=b('hand')+m-.016*z-.003*x
        angle={'Back':0,'Palm':math.pi,'Thumb':1.03,'Fingers':.08,'LeftBack':0,'LeftPalm':math.pi,'LeftThumb':-1.03}[view]
        if view=='Fingers':
            origin=b('middle_02')-.005*x-.009*z
            scale=6.15 if female else 5.40
        rot=np.array(Matrix.Rotation(angle,3,'Z'))@np.array([x,-z,y])
    bpy.ops.mesh.primitive_plane_add(size=1,location=(0,-.87,.492),rotation=(math.pi/2,0,0))
    strip=bpy.context.object;strip.scale=(2.5,.145,1);strip.data.materials.append(bg);strip.visible_shadow=False
    for side in [-1,1]:
        model(key,*surfaces[key][int(side>0)],origin,rot,scale,side,skin)
        if head:
            for name,mat in [('eye',eye),('brow',brow)]:
                verts,norms,t,colors=surfaces[name][int(side>0)]
                model(name,verts,t,norms,origin,rot,scale,side,mat,colors if name=="eye" and view!="Features" else None)
        label=text(('CURRENT' if side<0 else 'REFINED')+'    /    '+{'B':'ATHLETIC','C':'CURVY','D':'HUSKY'}[tag],(0,-1,.468))
        isolate(label,side)
    r.filepath=str(out/(tag+view+'.png'));bpy.ops.render.render(write_still=True)
    for o in set(s.objects)-keep:
        data=o.data
        bpy.data.objects.remove(o,do_unlink=True)
        if isinstance(data,bpy.types.Mesh):bpy.data.meshes.remove(data)
def lineup():
    # Keep each portrait under the same lights, even on a wide sheet.
    col=bpy.data.collections.new('Middle')
    s.collection.children.link(col)
    panels[0]=col
    s.view_layers.new(col.name)
    for layer in s.view_layers:
        for group in panels.values():
            layer.layer_collection.children[group.name].exclude=layer.name!=group.name
    cam.data.ortho_scale=3.15
    r.resolution_x=r.resolution_y*3
    rot=np.array([[1,0,0],[0,0,1],[0,1,0]])
    for side,(tag,label,mass) in enumerate([('B','ATHLETIC',.08),('C','CURVY',.49),('D','HUSKY',.60)],-1):
        data=read('player_f' if tag=='C' else 'player',mass,tag=='D')[1]
        settings=(np.array([0,1.645,-.059]),rot,3.57,side)
        model('head',*data['head'][1],*settings,skin)
        for key,mat in [('eye',eye),('brow',brow)]:
            v,n,f,colors=data[key][1]
            model(key,v,f,n,*settings,mat,colors if key=='eye' else None)
        isolate(text(tag+'    /    '+label,(0,-1,.468)),side)
    s.use_nodes=True
    nodes=s.node_tree.nodes
    nodes.clear()
    link=s.node_tree.links.new
    for side in [0,-1,1]:
        src=nodes.new('CompositorNodeRLayers')
        src.layer=panels[side].name
        if side==0:
            image=src.outputs[0]
            continue
        shift=nodes.new('CompositorNodeTranslate')
        shift.inputs[1].default_value=side*r.resolution_y
        link(src.outputs[0],shift.inputs[0])
        mask=nodes.new('CompositorNodeBoxMask')
        mask.x=.5+side/3
        mask.y=.5
        mask.mask_width=1/3
        mask.mask_height=1
        mix=nodes.new('CompositorNodeMixRGB')
        link(mask.outputs[0],mix.inputs[0])
        link(image,mix.inputs[1])
        link(shift.outputs[0],mix.inputs[2])
        image=mix.outputs[0]
    link(image,nodes.new('CompositorNodeComposite').inputs[0])
    r.filepath=str(out/'Lineup.png')
    bpy.ops.render.render(write_still=True)

if 'draft' in args:
    r.resolution_x=1400;r.resolution_y=700;s.cycles.samples=8
else:
    r.resolution_x=1920;r.resolution_y=960;s.cycles.samples=14
if args[1]!='Lineup':
    compare()
    for tag in args[0]:
        data=read('player_f' if tag=='C' else 'player',dict(B=.08,C=.49,D=.60)[tag],tag=='D')
        for view in args[1].split(','):render(tag,view,*data)
if args[1]=='Lineup' or '--lineup' in args:
    lineup()
