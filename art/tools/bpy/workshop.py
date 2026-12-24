"""Blender 4.5 -b --python art/tools/bpy/workshop.py. SI, Godot coordinates."""
from pathlib import Path
import json
import math
import bpy
import numpy as np

ART = Path(__file__).resolve().parents[2]
bpy.ops.wm.read_factory_settings(use_empty=True)

# One packed sheet of smooth powder coat, grilles and milled access panels.
palette = ["16232d","344556","82939b","e0ddce","149097","de5121","ffb43b","10171d",
           "afb6b2","364855","156e79","ad3718","222b31","343839","faab39","788587"]
INK, STEEL, EDGE, IVORY, TEAL, RED, GOLD, BLACK, HATCH, VENT, SEA, RUST, GRILL, BED, STRIPE, RIB = range(16)
def coating():
    n = 256
    sheet = np.ones((4*n,4*n,4), np.float32)
    y,x = np.indices((n,n))
    rim = np.minimum.reduce([x,y,255-x,255-y])
    for k,h in enumerate(palette):
        p = sheet[k//4*n:(k//4+1)*n,k%4*n:(k%4+1)*n,:3]
        p[:] = np.array(list(bytes.fromhex(h))) / 255
        if k in (VENT,GRILL,BED,RIB):
            m = 19 if k != BED else 32
            slot = (rim>18) & (x<226) & (x>28) & (y%m < m*.58)
            p[slot] *= .29
            p[slot & (y%m == 0)] += .27
        if k == STRIPE:
            p[((x+y//2)%64) < 31] = [.08,.11,.14]
        if k in (HATCH,VENT,SEA,RUST,GRILL):
            p[(rim==11)|(rim==12)] *= .35
            p[rim==13] += .1
            for a in (22,233):
                for b in (22,233):
                    d = (x-a)**2+(y-b)**2
                    p[d<37] = [.06,.08,.09]
                    p[d<15] = [.49,.51,.51]
                    p[(d<10)&(abs(x-a)<2)] *= .22
    sheet = sheet[::2,::2].copy()
    n //= 2
    image = bpy.data.images.new("Haven enamel", width=4*n,height=4*n)
    image.pixels.foreach_set(sheet.clip(0,1).ravel())
    image.pack()
    mat = bpy.data.materials.new("Satin enamel")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = image
    bs = nodes.get("Principled BSDF")
    bs.inputs["Metallic"].default_value = .18
    bs.inputs["Roughness"].default_value = .57
    mat.node_tree.links.new(tex.outputs["Color"],bs.inputs["Base Color"])
    return mat

mat = coating()
vertices,faces,uvs = [],[],[]
def face(points,k):
    ids = []
    for x,y,z in points:
        ids.append(len(vertices))
        vertices.append((-x,z,y))
    faces.append(ids)
    a = np.array(points)
    norm = np.cross(a[1]-a[0],a[2]-a[0])
    axis = np.argmax(abs(norm))
    uv = a[:,[(2 if axis==0 else 0),(2 if axis==1 else 1)]]
    uv = (uv-uv.min(0))/np.maximum(np.ptp(uv,axis=0),.000001)
    uvs.extend((uv*.98+.01+[k%4,k//4])/4)

def box(x,y,z,w,h,d,k,c=0,side=None):
    # Chamfered armour in the horizontal plane.
    a,b=w/2,d/2
    pts = [(-a,-b),(a,-b),(a,b),(-a,b)] if not c else [
        (-a+c,-b),(a-c,-b),(a,-b+c),(a,b-c),(a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c)]
    bot,top = [[(x+i,j,z+l) for i,l in pts] for j in [y-h/2,y+h/2]]
    face(bot,k)
    face(top[::-1],k)
    for i in range(len(pts)):
        face([bot[i-1],top[i-1],top[i],bot[i]], side if side is not None else k)

def cyl(x,y,z,r,h,k,count=10):
    pts = [(x+r*math.cos(i*math.tau/count),z+r*math.sin(i*math.tau/count)) for i in range(count)]
    bot,top = [[(i,j,l) for i,l in pts] for j in [y-h/2,y+h/2]]
    face(bot,k)
    face(top[::-1],k)
    for i in range(count):
        face([bot[i-1],top[i-1],top[i],bot[i]],k)

def save(name,desc):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices,[],faces)
    mesh.materials.append(mat)
    layer=mesh.uv_layers.new()
    layer.data.foreach_set("uv",np.array(uvs,dtype=np.float32).ravel())
    mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(obj)
    obj.select_set(True)
    path = "props/"+name+".glb"
    bpy.ops.export_scene.gltf(filepath=str(ART/path),use_selection=True,export_format='GLB',export_yup=True)
    n = sum(len(f)-2 for f in faces)
    print(name,n)
    rows.append(dict(id="prop."+name,file=path,tris=n,license="CC0",source="tools/bpy/workshop.py",
                     description=desc,author="Space Adventure",source_url="tools/bpy/workshop.py",pbr=True))
    bpy.data.objects.remove(obj,do_unlink=True)
    vertices.clear()
    faces.clear()
    uvs.clear()

rows=[]
for hot in (False,True):
    paint = RED if hot else TEAL
    cover = RUST if hot else SEA
    enamel = STEEL if hot else IVORY
    name = "press" if hot else "fabricator"
    # Recessed kick, replaceable shoes and flush front service doors.
    box(0,.097,0,1.65,.14,.76,INK,.07)
    box(0,.18,0,1.76,.08,.84,STEEL,.055)
    box(0,.504,0,1.69,.575,.774,INK,.045)
    for s in (-1,1):
        for t in (-1,1):
            box(s*.705,.052,t*.333,.236,.104,.21,BLACK,.035)
            box(s*.765,.486,t*.365,.122,.61,.125,enamel,.02)
            box(s*.765,.307,t*.365,.129,.095,.132,paint)
        box(s*.853,.488,0,.057,.52,.6,paint,side=cover)
        box(s*.887,.51,0,.02,.29,.41,GRILL)
        box(s*.889,.705,0,.021,.045,.39,EDGE)
        box(0,.51,s*.395,1.39,.53,.036,STEEL)
        for i in (-1,1):
            box(i*.34,.51,s*.422,.646,.49,.024,cover if hot else HATCH)
            box(i*.34,.65,s*.449,.29,.058,.041,BLACK)
            box(i*.34,.663,s*.474,.233,.026,.018,EDGE)
            box(i*.34,.412,s*.445,.52,.18,.027,VENT if hot or i<0 else SEA)
    box(0,.8,0,1.825,.09,.903,BLACK,.06)
    box(0,.846,0,1.85,.042,.924,paint,.055)
    box(0,.883,0,1.84,.034,.92,EDGE,.053)
    save(name+"_base","Foundry cabinet with replaceable louvres." if hot else "Marine enamel fabrication cabinet with sealed drawers.")

    # Upper cassette. Bed centre and moving tool are the local origin.
    box(0,.024,0,1,.048,.745,INK,.055)
    box(0,.05,0,.85,.018,.595,BED,.028)
    for s in (-1,1):
        box(s*.448,.074,0,.083,.073,.67,STEEL,.02)
        box(s*.448,.115,0,.045,.011,.56,EDGE)
        box(s*.417,.34,-.286,.142,.595,.152,enamel,.022,cover)
        box(s*.417,.33,-.201,.081,.438,.025,BLACK)
        cyl(s*.417,.34,-.183,.024,.444,EDGE)
        box(s*.417,.133,-.224,.15,.088,.217,paint,.02)
        box(s*.417,.58,-.22,.154,.077,.224,paint,.022)
        box(s*.417,.175,.209,.078,.124,.167,paint,.015)
        box(s*.417,.242,.209,.092,.023,.18,STRIPE)
    if hot:
        box(0,.646,-.077,1.0,.156,.522,RED,.048,RUST)
        box(0,.573,-.046,.772,.045,.415,INK,.02)
        box(0,.632,.196,.644,.058,.025,STRIPE)
        for i in (-1,1):
            cyl(i*.19,.744,-.012,.105,.065,STEEL)
            cyl(i*.19,.785,-.012,.074,.032,EDGE)
            cyl(i*.19,.555,.048,.066,.065,INK)
    else:
        box(0,.64,-.247,1,.133,.22,IVORY,.035)
        box(0,.628,-.128,.78,.079,.025,INK)
        box(0,.642,-.105,.762,.022,.025,EDGE)
        for s in (-1,1):
            box(s*.414,.655,-.223,.145,.162,.26,TEAL,.018)
            box(s*.417,.65,-.082,.108,.098,.024,GRILL)
        for i in range(9):
            box((i-4)*.081,.714,-.25,.075,.022,.125,STEEL)
    save(name+"_bridge","Hydraulic stamping bridge with paired rams." if hot else "Twin rail microfabrication gantry and cable chain.")

    if hot:
        box(0,.101,0,.508,.102,.305,STEEL,.032)
        box(0,.042,0,.44,.081,.257,INK,.018)
        box(0,.085,.156,.385,.051,.014,STRIPE)
        for s in (-1,1):
            cyl(s*.19,.327,0,.044,.35,EDGE,14)
            cyl(s*.19,.162,0,.057,.045,RED)
    else:
        box(0,.235,-.098,.242,.138,.39,STEEL,.028)
        box(0,.229,.038,.211,.203,.204,IVORY,.031,SEA)
        box(0,.24,.142,.133,.085,.018,GRILL)
        for i in range(4):
            cyl(0,.072+i*.014,.04,.062,.009,EDGE,12)
        cyl(0,.089,.04,.049,.119,BLACK)
        cyl(0,.041,.04,.042,.038,GOLD)
        cyl(0,.017,.04,.024,.032,EDGE)
    save(name+"_tool","Replaceable hydraulic die." if hot else "Finned laser carriage with brass collet.")

# Shared control pod modelled face-on. The game sets its fixed installation angle.
box(0,0,-.044,.676,.438,.12,INK,.036)
box(0,.008,.014,.651,.406,.044,EDGE,.025)
box(0,.009,.033,.628,.384,.034,BLACK,.022)
for s in (-1,1):
    box(s*.335,0,-.007,.032,.36,.098,STEEL)
    box(s*.335,.114,.045,.033,.072,.015,GOLD)
    box(s*.239,-.167,.054,.082,.014,.01,EDGE)
save("work_console","Recessed status instrument with armoured rails and physical controls.")

manifest = ART/"manifest.json"
data = json.loads(manifest.read_text())
ids = {r["id"] for r in rows}
data["assets"] = [r for r in data["assets"] if r["id"] not in ids] + rows
manifest.write_bytes((json.dumps(data,indent=2,ensure_ascii=False)+"\n").encode())
