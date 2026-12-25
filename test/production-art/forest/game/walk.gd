extends Node3D

var cam=Camera3D.new()
var trees=[]
var textures={}
var materials={}
var mode="preview"
var run_id=""
var frame=-1
var output=ProjectSettings.globalize_path("res://../")
var report=[]
var changes=[]
var change_at=-50
var marker=Label.new()
var hud=Label.new()
var bar=Label.new()
var vp
var last=0
var world
var shots=[0,140,216,266,303,346,399,457]
const N=480
const T=[29999,12000,4000]
func load_model(file):
 var doc=GLTFDocument.new()
 var state=GLTFState.new()
 var err=doc.append_from_file("res://"+file+".glb",state)
 assert(err==OK)
 return doc.generate_scene(state)
func image_map(key):
 if not textures.has(key):
  var im=Image.load_from_file(ProjectSettings.globalize_path("res://"+key+".png"))
  im.generate_mipmaps(key=="Normal")
  textures[key]=ImageTexture.create_from_image(im)
 return textures[key]
func place(obj,v,y):
 obj.position=Vector3(v[0],y,-v[1])
 obj.rotation.y=v[4]
 obj.scale=Vector3.ONE*v[3]
 add_child(obj)
var cell_size=14.0
var size_id=50
var multi=true
var meshsets=[]
var shaders=[]
var cells={}
var rng=RandomNumberGenerator.new()
var active=0
var tris=0
var counts=[]
var buffer_writes=0
func lane(z):
 return 1.55*sin(z*.19)+.64*cos(z*.31)
func slope(x,z):
 return 3.15*sin(z*.106-.07*x-.29)+1.42*sin(.114*x+.053*z)+.64*cos(.23*x+.13*z)+.13*sin(x*.53+z*.32)+smoothstep(36.,110.,abs(z))*(7.+4.*sin(.087*x)+3.*sin(.21*x+.1*z))
func hills(x,z):
 var d=Vector2((x+1.)*.55,z+9.6).length()
 return lerp(-3.78,slope(x,z),smoothstep(2.7,6.8,d))
func ground(x,z):
 return hills(x,z)+(.036*sin(x*1.41-z*1.54)+.024*cos(z*2.15+x))*smoothstep(2.4,4.,Vector2((x+1.)*.55,z+9.6).length())
func branch(st,a,b,r,end):
 var axis=(b-a).normalized()
 var u=axis.cross(Vector3.UP).normalized()
 var v=axis.cross(u)
 for i in 7:
  var p=u*cos(i*TAU/7)+v*sin(i*TAU/7)
  var q=u*cos((i+1)*TAU/7)+v*sin((i+1)*TAU/7)
  for t in [a+p*r,b+p*end,a+q*r,a+q*r,b+p*end,b+q*end]:
   st.set_color(Color("482a23").lerp(Color("996348"),.5+p.y*.46))
   st.add_vertex(t)
  for t in [b,b+q*end,b+p*end]:
   st.set_color(Color("e8ac67"))
   st.add_vertex(t)
func deadwood():
 var st=SurfaceTool.new()
 st.begin(Mesh.PRIMITIVE_TRIANGLES)
 var a=Vector3(-.86,.08,.01)
 var b=Vector3(.03,.07,.14)
 var c=Vector3(.64,.055,-.08)
 branch(st,a,b,.094,.067)
 branch(st,b,c,.068,.043)
 branch(st,c,Vector3(1.,.19,-.1),.045,.017)
 branch(st,b,Vector3(.33,.19,.51),.046,.021)
 branch(st,a.lerp(b,.44),Vector3(-.35,.25,-.21),.047,.022)
 st.generate_normals()
 var mesh=st.commit()
 var mat=StandardMaterial3D.new()
 mat.vertex_color_use_as_albedo=true
 mat.cull_mode=BaseMaterial3D.CULL_DISABLED
 mesh.surface_set_material(0,mat)
 return mesh
func make_land():
 rng.seed=2027
 var land=load_model("Land")
 add_child(land)
 for o in land.find_children("*","MeshInstance3D",true,false):
  if not (o.name.begins_with("Distant") or o.name.begins_with("Tilted") or o.name.begins_with("Sphere") or o.name.begins_with("Ice")):
   o.hide()
  else:
   o.scale*=2.8
   o.position*=2.8
   o.position.y-=1.5
 var st=SurfaceTool.new()
 st.begin(Mesh.PRIMITIVE_TRIANGLES)
 const W=420
 for j in W+1:
  for i in W+1:
   var x=(i-W*.5)*.58
   var z=(j-W*.5)*.58-28.
   st.set_color(Color(shade.get_pixel(i,j).r,0.,0.))
   st.add_vertex(Vector3(x,ground(x,z),z))
   if i*j>0:
    var k=j*(W+1)+i
    for m in [k-W-2,k-W-1,k,k-W-2,k,k-1]:st.add_index(m)
 st.generate_normals()
 var floor_mesh=MeshInstance3D.new()
 floor_mesh.mesh=st.commit()
 var sand=ShaderMaterial.new()
 sand.shader=load("res://ground.gdshader")
 sand.set_shader_parameter("tone",Color("b58660"))
 floor_mesh.material_override=sand
 add_child(floor_mesh)
 var plants=load_model("Plant")
 var rock=load_model("Ore")
 for n in 35:
  var z=rng.randf_range(-48.,19.)
  var x=lane(z)+rng.randf_range(2.2,19.)*(-1 if n%2 else 1)
  if n<6:
   z=10.-n*6.
   x=lane(z)+(2.6 if n%2 else -2.4)
  for j in rng.randi_range(2,5):
   var px=x+rng.randf_range(-.85,.85)
   var pz=z+rng.randf_range(-1.,1.)
   var ore=j==0 and n%3==1
   var k=rng.randf_range(.53,1.1) if not ore else rng.randf_range(1.05,1.65)
   place((rock if ore else plants).duplicate(),[px,-pz,0.,k,rng.randf_range(0.,TAU)],ground(px,pz)-(.17 if ore else .068)*k)
 plants.free()
 rock.free()
 var tuft=SurfaceTool.new()
 tuft.begin(Mesh.PRIMITIVE_TRIANGLES)
 for j in 8:
  var dir=Vector3(cos(j*2.4),0,sin(j*2.4))
  var tip=dir*rng.randf_range(.06,.23)+Vector3.UP*rng.randf_range(.10,.32)
  var w=dir.cross(Vector3.UP)*.012
  for v in [-w,w,tip]:
   tuft.set_color(Color("e2b065") if v==tip else Color("885230"))
   tuft.add_vertex(v)
 tuft.generate_normals()
 var turf=tuft.commit()
 var straw=StandardMaterial3D.new()
 straw.vertex_color_use_as_albedo=true
 straw.cull_mode=BaseMaterial3D.CULL_DISABLED
 turf.surface_set_material(0,straw)
 var peb=SphereMesh.new()
 peb.radial_segments=6
 peb.rings=2
 var stone=StandardMaterial3D.new()
 stone.albedo_color=Color("70605a")
 peb.material=stone
 var wood=deadwood()
 for kind in 3:
  var mm=MultiMesh.new()
  mm.transform_format=MultiMesh.TRANSFORM_3D
  mm.mesh=turf if kind==0 else (peb if kind==1 else wood)
  mm.instance_count=33000 if kind==0 else (4600 if kind==1 else 150)
  for n in mm.instance_count:
   var z=rng.randf_range(-57.,23.)
   var x=rng.randf_range(-31.,31.)
   var k=rng.randf_range(.42,1.25) if kind==0 else rng.randf_range(.02,.27)
   if kind==0:k*=.95+.42*sin(x*1.2+z*.6)+.45*cos(z*.47-x*.68)
   if kind==2:
    k=rng.randf_range(.37,1.22)
    if n<7:
     z=12.-n*5.
     x=lane(z)+(1.62 if n%2 else -1.65)
   if abs(x-lane(z))<1.22:k*=.14
   var b=Basis(Vector3.UP,rng.randf_range(0.,6.28)).scaled(Vector3(k,k if kind!=1 else k*.34,k))
   if kind==2:
    var norm=Vector3(ground(x-.5,z)-ground(x+.5,z),1.,ground(x,z-.5)-ground(x,z+.5)).normalized()
    b=Basis(Quaternion(Vector3.UP,norm))*b
   mm.set_instance_transform(n,Transform3D(b,Vector3(x,ground(x,z)-.025,z)))
  var inst=MultiMeshInstance3D.new()
  inst.multimesh=mm
  add_child(inst)
func shadow_shape():
 var st=SurfaceTool.new()
 st.begin(Mesh.PRIMITIVE_TRIANGLES)
 for q in JSON.parse_string(FileAccess.get_file_as_string("res://shadow.json")):
  var c=Vector3(q[0],q[1],q[2])
  for i in 6:
   var a=Vector3(cos(i*PI/3),0,sin(i*PI/3))*q[3]
   var b=Vector3(cos((i+1)*PI/3),0,sin((i+1)*PI/3))*q[3]
   for v in [a,b,Vector3.UP*.049,b,a,Vector3.DOWN*.057]:st.add_vertex(c+v)
 for j in 3:
  var stem=[Vector3(0,0,0),Vector3(-.025,.19,.048),Vector3(0,.35,-.015),Vector3(0,.53,-.052)]
  for i in 6:
   var a=Vector3(cos(i*PI/3),0,sin(i*PI/3))*.073
   var b=Vector3(cos((i+1)*PI/3),0,sin((i+1)*PI/3))*.073
   for v in [stem[j]+a,stem[j]+b,stem[j+1]+a,stem[j]+b,stem[j+1]+b,stem[j+1]+a]:st.add_vertex(v)
 st.generate_normals()
 var mesh=st.commit()
 var mat=ShaderMaterial.new()
 mat.shader=load('res://tree.gdshader')
 mat.set_shader_parameter("tier",2)
 mat.set_shader_parameter("kind",0)
 mat.set_shader_parameter("tint",Color.WHITE)
 mat.set_shader_parameter("batched",true)
 shaders.append(mat)
 mesh.surface_set_material(0,mat)
 return mesh
func make_trees():
 for l in 3:
  var obj=load_model("Tree"+str(l))
  var parts=[]
  for mi in obj.find_children("*","MeshInstance3D",true,false):
   var mesh=mi.mesh
   var kind=0
   if "Braid" in mi.name:kind=1
   if "Blades" in mi.name:kind=2
   if "Clusters" in mi.name:kind=3
   for j in mesh.get_surface_count():
    var orig=mesh.surface_get_material(j)
    var mat=ShaderMaterial.new()
    mat.shader=load("res://tree.gdshader")
    mat.set_shader_parameter("tint",orig.albedo_color)
    mat.set_shader_parameter("rough",orig.roughness)
    mat.set_shader_parameter("kind",kind)
    mat.set_shader_parameter("tier",l)
    mat.set_shader_parameter("batched",multi)
    mat.set_shader_parameter("offset",mi.position)
    if kind:mat.set_shader_parameter("paint",image_map(["","Bark","Leaves","Emerald"][kind]))
    if kind==1:mat.set_shader_parameter("barknormal",image_map("Normal"))
    if kind==3:mat.set_shader_parameter("gold",image_map("Golden"))
    shaders.append(mat)
    mesh.surface_set_material(j,mat)
   parts.append(mesh)
  meshsets.append(parts)
  obj.free()
 meshsets[2].append(shadow_shape())
 rng.seed=31337
 var spots=[Vector2(-4.8,-19.),Vector2(4.2,-23.),Vector2(6.,-26.),Vector2(-3.,-28.),Vector2(-3.8,-23.),Vector2(-3.55,-2.),Vector2(3.7,3.),Vector2(-6.1,-11.),Vector2(2.6,-17.)]
 var centers=[Vector2(6.,-28.),Vector2(-6.,-21.),Vector2(-10.,-46.)]
 for i in 29:centers.append(Vector2(rng.randf_range(-39.,39.),rng.randf_range(-84.,17.)))
 var attempts=0
 while spots.size()<size_id and attempts<40000:
  attempts+=1
  var q=Vector2(rng.randf_range(-42.,42.),rng.randf_range(-88.,20.))
  if rng.randf()<.81:q=centers[rng.randi_range(0,31)]+Vector2(rng.randfn(0.,5.),rng.randfn(0.,6.))
  if abs(q.x)>42 or q.y< -88 or q.y>20 or abs(q.x-lane(q.y))<2.55:continue
  if q.distance_to(Vector2(2.,11.))<8.6 or q.distance_to(Vector2(-7.,-33.))<7.:continue
  var clear=true
  for other in spots:
   if other.distance_squared_to(q)<7.4:
    clear=false
    break
  if clear and Vector2((q.x+1.)*.6,q.y+9.6).length()>3.0:spots.append(q)
 assert(spots.size()==size_id)
 rng.seed=416
 for p in spots:
  var k=rng.randf_range(4.0,5.9)
  var xf=Transform3D(Basis(Vector3.UP,rng.randf_range(-PI,PI)).scaled(Vector3.ONE*k),Vector3(p.x,ground(p.x,p.y)-.205,p.y))
  var gold=1.0 if rng.randf()<.35 else 0.0
  var cell=Vector2i(floor(p.x/cell_size+.5),floor(p.y/cell_size+.5))
  if not cells.has(cell):cells[cell]=[[],[],[[],[],[]]]
  var ones=[]
  if not multi:
   for l in 3:
    var root=Node3D.new()
    root.transform=xf
    add_child(root)
    for mesh in meshsets[l]:
     var inst=MeshInstance3D.new()
     inst.mesh=mesh
     inst.set_instance_shader_parameter("variant",gold)
     root.add_child(inst)
    root.hide()
    ones.append(root)
  cells[cell][0].append(trees.size())
  trees.append([xf,gold,ones,p,-1])
 if multi:
  for c in cells.values():
   for l in 3:
    var group=[]
    for mesh in meshsets[l]:
     var mm=MultiMesh.new()
     mm.transform_format=MultiMesh.TRANSFORM_3D
     mm.use_custom_data=true
     mm.mesh=mesh
     mm.instance_count=c[0].size()
     mm.visible_instance_count=0
     var inst=MultiMeshInstance3D.new()
     inst.multimesh=mm
     inst.visible=false
     inst.extra_cull_margin=.85
     if l==2:inst.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY if mesh==meshsets[2][-1] else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
     add_child(inst)
     group.append(inst)
    c[1].append(group)

var shade=Image.create(421,421,false,Image.FORMAT_RF)
var players=[]
func make_herd():
 for id in ["Copper","Umber","Sand","Russet","Calf"]:
  var animal=load_model(id)
  animal.position=Vector3(-.79,-3.79,-12.1)
  add_child(animal)
  var player=animal.find_children("*","AnimationPlayer",true,false)[0]
  player.play(id+" V4 rig")
  player.pause()
  print(id," ",player.get_animation_list()," ",player.current_animation_length)
  players.append(player)
func make_litter():
 rng.seed=4256
 var st=SurfaceTool.new()
 st.begin(Mesh.PRIMITIVE_TRIANGLES)
 for tr in trees:
  var p=tr[3]
  var ix=roundi(p.x/.58)+210
  var iz=roundi((p.y+28.)/.58)+210
  for i in range(ix-7,ix+8):
   for j in range(iz-7,iz+8):
    var amount=1.-smoothstep(.6,3.82,p.distance_to(Vector2((i-210)*.58,(j-210)*.58-28.)))
    shade.set_pixel(i,j,Color(max(amount,shade.get_pixel(i,j).r),0.,0.))
  if abs(p.x)>32. or p.y< -55.:continue
  for k in 100:
   var q=p+Vector2.from_angle(rng.randf()*TAU)*rng.randf_range(.48,3.35)
   var a=Vector2.from_angle(rng.randf()*TAU)*rng.randf_range(.04,.16)
   var b=a.orthogonal()*.39
   var tone=[Color("964323"),Color("ca8836"),Color("693620"),Color("afa343")][k%4]
   for v in [a,b,-a,-a,-b,a]:
    var u=q+v
    st.set_color(tone if v==a or v==-a else tone.darkened(.33))
    st.add_vertex(Vector3(u.x,ground(u.x,u.y)+(.046 if v==a or v==-a else .021),u.y))
 st.generate_normals()
 var leaves=MeshInstance3D.new()
 leaves.mesh=st.commit()
 var mat=StandardMaterial3D.new()
 mat.vertex_color_use_as_albedo=true
 mat.cull_mode=BaseMaterial3D.CULL_DISABLED
 leaves.material_override=mat
 leaves.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
 add_child(leaves)
func _ready():
 if OS.get_cmdline_user_args().size():mode=OS.get_cmdline_user_args()[0]
 run_id=mode
 if "wide" in run_id:cell_size=18.0
 mode=mode.split("-")[0]
 size_id=int(run_id.split("-")[1]) if "-" in run_id else 50
 multi=mode!="single"
 DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
 var target=Vector2i(3840,2160) if "2160" in run_id else Vector2i(2560,1440)
 get_window().content_scale_size=target
 get_window().content_scale_aspect=Window.CONTENT_SCALE_ASPECT_IGNORE
 get_window().content_scale_mode=Window.CONTENT_SCALE_MODE_VIEWPORT
 vp=get_viewport().get_viewport_rid()
 RenderingServer.viewport_set_measure_render_time(vp,true)
 get_viewport().use_taa=true
 get_viewport().msaa_3d=Viewport.MSAA_DISABLED
 var sun=DirectionalLight3D.new()
 sun.light_energy=1.1
 sun.light_color=Color("fff0d5")
 sun.shadow_enabled=true
 sun.directional_shadow_max_distance=30
 sun.shadow_normal_bias=.55
 add_child(sun)
 sun.look_at(Vector3(.8,-1,-.6))
 var env=Environment.new()
 env.background_mode=Environment.BG_SKY
 var sky=Sky.new()
 var sky_mat=ProceduralSkyMaterial.new()
 sky_mat.sky_top_color=Color("4074ad")
 sky_mat.sky_horizon_color=Color("a3bed7")
 sky_mat.sky_curve=.46
 sky.sky_material=sky_mat
 env.sky=sky
 env.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
 env.ambient_light_color=Color("d3e1fa")
 env.ambient_light_energy=.43
 env.tonemap_mode=Environment.TONE_MAPPER_ACES
 env.tonemap_exposure=.78
 env.background_energy_multiplier=.36
 env.fog_enabled=true
 env.fog_density=.006
 env.fog_light_color=Color("bdcfe8")
 env.ssao_enabled=true
 env.ssao_radius=.55
 env.ssao_intensity=2.0
 cam.environment=env
 cam.fov=66
 cam.near=.035
 add_child(cam)
 env.tonemap_white=5.5
 make_trees()
 make_litter()
 make_land()
 make_herd()
 assert(textures.size()==5)
 print("SHARED ",textures.keys(),"  ",RenderingServer.get_video_adapter_name()," ",get_viewport().get_visible_rect().size)
 var panel=ColorRect.new()
 panel.color=Color(.03,.065,.091,.84)
 var ui=get_viewport().get_visible_rect().size.x/1440.0
 panel.scale=Vector2.ONE*ui
 panel.position=Vector2(24,24)*ui
 panel.size=Vector2(433,83)
 add_child(panel)
 for label in [hud,bar,marker]:
  label.add_theme_font_size_override("font_size",roundi(18*ui))
  add_child(label)
 marker.position=Vector2(41,118)
 marker.add_theme_color_override("font_outline_color",Color("101e2b"))
 marker.add_theme_constant_override("outline_size",6)
 hud.position=Vector2(42,35)*ui
 bar.position=Vector2(42,68)*ui
 bar.modulate=Color("ffcc86")
 var dot=ColorRect.new()
 dot.position=Vector2(get_viewport().get_visible_rect().size)*.5-Vector2(2,2)
 dot.size=Vector2(4,4)
 dot.color=Color(1,1,1,.78)
 add_child(dot)
 update_world(0)
 RenderingServer.frame_post_draw.connect(post)
 frame=-90 if mode in ["multi","single"] else -8
func update_world(i):
 var t=i/24.0
 for player in players:player.seek(clamp((t-10.8)*.87,0.,7.958),true)
 var z=16.-1.72*min(t,10.)-3.44*(1.-pow(1.-clamp((t-10.)/4.,0.,1.),2))
 var x=lane(z)
 x=lerp(x,-.27,smoothstep(8.,14.,t))
 var h=hills(x,z)
 cam.position=Vector3(x+.014*sin(5.3*t),h+1.61+.017*sin(t*10.6),z)
 var yaw=.23*sin(t*.64)+.57*exp(-pow((t-9.7)/1.9,2))-.48*exp(-pow((t-15.8)/1.65,2))
 yaw=lerp(yaw,-.043+.11*sin((t-12.)*.82),smoothstep(7.5,11.,t))
 var pitch=atan((hills(lane(z-5.),z-5.)-h)/5.)
 cam.rotation=Vector3(.66*pitch-.04+.09*sin(t*.87)-.18*exp(-pow((t-6.)/1.2,2)),yaw,0)
 cam.fov=66.-14.*smoothstep(9.,14.,t)
 cam.rotation.x=lerp(cam.rotation.x,-.178,smoothstep(8.,11.,t))
 var direction=Vector2(-sin(yaw),-cos(yaw))
 var eye=Vector2(cam.position.x,cam.position.z)
 for mat in shaders:
  mat.set_shader_parameter("eye",eye)
  mat.set_shader_parameter("elapsed",t)
  mat.set_shader_parameter("viewer",cam.position)
  mat.set_shader_parameter("phase",fmod(i*.61803399,1.0))
 counts=[0,0,0]
 active=0
 tris=0
 for c in cells.values():
  var lists=[[],[],[]]
  for idx in c[0]:
   var tree=trees[idx]
   var d=eye.distance_to(tree[3])
   var k=0 if d<6.2 else (1 if d<12.4 else 2)
   if k!=tree[4]:
    if tree[4]>=0:changes.append([i,idx,tree[4],k])
    tree[4]=k
   counts[k]+=1
   var vis=[d<=6.60,d>=5.80 and d<=12.94,d>=11.86]
   var delta2=tree[3]-eye
   var depth=delta2.dot(direction)
   var margin=9.5
   var skip=depth< -margin or abs(delta2.cross(direction))>max(0.,depth)*1.30+margin
   if (vis[0] and vis[1]) or (vis[1] and vis[2]):active+=1
   for l in 3:
    if not multi:tree[2][l].visible=vis[l] and not skip
    if vis[l] and not skip:
     tris+=T[l]
     lists[l].append(idx)
  if multi:
   for l in 3:
    if lists[l]==c[2][l]:continue
    c[2][l]=lists[l]
    for inst in c[1][l]:
     var mm=inst.multimesh
     inst.visible=not lists[l].is_empty()
     for n in lists[l].size():
      var tr=trees[lists[l][n]]
      mm.set_instance_transform(n,tr[0])
      mm.set_instance_custom_data(n,Color(tr[1],0,0))
     mm.visible_instance_count=lists[l].size()
     buffer_writes+=lists[l].size()
 hud.text="LARCH RIDGE     /     %d TREES     /     %04.1f s"%[size_id,t]
 bar.text="L0  %d      L1  %d      L2  %d      Fading  %d"%[counts[0],counts[1],counts[2],active]
func _process(_dt):
 if frame>=0 and frame<(shots.size() if mode=="preview" else N):
  update_world(shots[frame] if mode=="preview" else frame)
func post():
 if frame>=(shots.size() if mode=="preview" else N):return
 if frame==0:print("TARGET ",get_viewport().get_texture().get_size())
 if frame>=0:
  if mode in ["preview","movie"]:
   var file=("preview"+str(size_id)+"-" if mode=="preview" else "frames"+run_id.substr(6)+"/C")+("%04d.jpg"%frame)
   get_viewport().get_texture().get_image().save_jpg(output+file,.956)
  else:
   report.append([frame,(Time.get_ticks_usec()-last)*.001,RenderingServer.viewport_get_measured_render_time_gpu(vp),RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME),active,tris,counts])
 last=Time.get_ticks_usec()
 frame+=1
 if frame>=(shots.size() if mode=="preview" else N):
  var file=FileAccess.open(output+run_id+".json",FileAccess.WRITE)
  file.store_string(JSON.stringify({"pixels":[get_viewport().get_visible_rect().size.x,get_viewport().get_visible_rect().size.y],"changes":changes,"samples":report,"gpu":RenderingServer.get_video_adapter_name(),"vram":RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TEXTURE_MEM_USED),"writes":buffer_writes,"cells":cells.size(),"width":cell_size,"positions":trees.map(func(tr):return [tr[3].x,tr[3].y,tr[1]])}))
  file.close()
  get_tree().quit()
