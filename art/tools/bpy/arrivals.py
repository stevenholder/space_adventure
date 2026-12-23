"""Station Study A • Blender 4.5 LTS. Run blender -b -t 4 --factory-startup
--python-exit-code 1 --python tools/bpy/arrivals.py [-- /absolute/kit.blend]
from art/. Units are metres. +Y faces the player after AssetRegistry.ModelFlip.
"""
import json
import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector

art = Path(__file__).resolve().parents[2]
bpy.ops.wm.read_factory_settings(use_empty=True)
materials = {}
models = []
rows = []


def finish(name, rgb, rough=.55, metal=0, light=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    shader = m.node_tree.nodes.get('Principled BSDF')
    col = [pow(b / 255, 2.2) for b in bytes.fromhex(rgb)] + [1]
    m.diffuse_color = col
    shader.inputs['Base Color'].default_value = col
    shader.inputs['Roughness'].default_value = rough
    shader.inputs['Metallic'].default_value = metal
    if light:
        shader.inputs['Emission Color'].default_value = col
        shader.inputs['Emission Strength'].default_value = light
    materials[name] = m
    return name


ivory = finish('Porcelain enamel', 'f2e5ca', .39, .12)
rim = finish('Aged aluminium', '9ea6a2', .34, .52)
steel = finish('Gunmetal', '465464', .42, .42)
ink = finish('Graphite gasket', '18212c', .78)
navy = finish('Marine powder coat', '20425a', .4, .16)
safety = finish('Tangerine enamel', 'fa701d', .32, .13)
brass = finish('Hoist ochre', 'e89a27', .45, .22)
leather = finish('Saddle cloth', 'e07036', .84)
piping = finish('Burnt leather', '833820', .74)
warm = finish('Porcelain light', 'ffe5b5', .3, light=2)
mint = finish('Status light', '87ffef', .28, light=1.7)
greens = [finish('Leaf %s' % i, c, .68) for i, c in enumerate(
    ['34623c', '63913b', '98b741', 'c4d65a', '3e804c'])]
bm = bmesh.new()


def shape(points, faces, color, bevel=0, cuts=1, smooth=False):
    vertices = [bm.verts.new(p) for p in points]
    polygons = [bm.faces.new([vertices[i] for i in f]) for f in faces]
    bmesh.ops.recalc_face_normals(bm, faces=polygons)
    for face in polygons:
        face.material_index = list(materials).index(color)
        face.smooth = smooth
    edges = set(e for p in polygons for e in p.edges)
    if bevel:
        # The operator's default profile is concave. A circular section makes
        # upholstery roll over at the edges and gives trim a broad highlight.
        result = bmesh.ops.bevel(bm, geom=list(edges)+vertices, offset=bevel, profile=.5,
                                 segments=cuts, affect='EDGES', clamp_overlap=True, material=list(materials).index(color))
        polygons += result['faces']
    for face in polygons:
        if face.is_valid:
            face.material_index = list(materials).index(color)
            face.smooth = smooth


def box(x, y, z, w, d, h, color, bevel=0, cuts=1, roll=0, tilt=0, soft=False):
    rot = Matrix.Rotation(math.radians(roll), 3, 'Y') @ Matrix.Rotation(math.radians(tilt), 3, 'X')
    points = [Vector((x,y,z))+rot @ Vector((a*w/2,b*d/2,c*h/2))
              for c in (-1,1) for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    shape(points, [(0,1,2,3),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],
          color, bevel, cuts, soft)


def frame(width, bottom, top, clip, y, depth, band, color):
    # A continuous, clipped pressure ring with a clear opening.
    def ring(inset, v):
        w, a, b, c = width/2-inset, bottom+inset, top-inset, clip-inset*.58
        return [(-w+c,v,a),(w-c,v,a),(w,v,a+c),(w,v,b-c),
                (w-c,v,b),(-w+c,v,b),(-w,v,b-c),(-w,v,a+c)]
    points = [p for u,v in [(0,y),(0,y+depth),(band,y+depth),(band,y)] for p in ring(u,v)]
    faces = []
    for j in range(4):
        for i in range(8):
            a, b, k = j*8, (j+1)%4*8, (i+1)%8
            faces.append((a+i,a+k,b+k,b+i))
    shape(points, faces, color)


def save(key, description, preview):
    bm.normal_update()
    # Distances in metres to opposite sides of each untriangulated panel.
    # The shader can wear the perimeter without outlining internal diagonals.
    near = bm.loops.layers.uv.new('Panel')
    far = bm.loops.layers.uv.new('Opposite')
    for face in bm.faces:
        tangent = max(face.edges, key=lambda edge: edge.calc_length())
        u = (tangent.verts[0].co - tangent.verts[1].co).normalized()
        v = face.normal.cross(u).normalized()
        coords = [(loop.vert.co.dot(u), loop.vert.co.dot(v)) for loop in face.loops]
        xs, ys = zip(*coords)
        for loop, (x, y) in zip(face.loops, coords):
            loop[near].uv = x-min(xs), y-min(ys)
            loop[far].uv = max(xs)-x, max(ys)-y
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    mesh = bpy.data.meshes.new(key)
    bm.to_mesh(mesh)
    bm.clear()
    for mat in materials.values():
        mesh.materials.append(mat)
    bpy.ops.object.select_all(action='DESELECT')
    obj = bpy.data.objects.new(key, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.material_slot_remove_unused()
    path = 'structs/lounge_' + key + '.glb'
    bpy.ops.export_scene.gltf(filepath=str(art/path), export_format='GLB',
                              use_selection=True, export_yup=True, export_animations=False)
    rows.append(dict(id='struct.lounge.'+key, file=path, tris=len(mesh.polygons),
                     license='CC0', source='tools/bpy/arrivals.py', description=description,
                     author='Space Adventure', pbr=True))
    models.append((obj, preview))
    print('LOUNGE', key, len(mesh.polygons))


# One metre upholstered suspension seat. Narrow seam around each pad.
box(0,0,.16,.988,.78,.29,ink,.036)
box(0,.03,.305,.996,1.06,.21,ivory,.046,2)
box(0,-.41,.81,.99,.18,1.02,navy,.045,2,tilt=8)
box(0,.065,.427,.976,.88,.075,piping,.031,2)
box(0,.078,.497,.973,.884,.202,leather,.093,3,soft=True)
box(0,-.307,.902,.977,.223,.86,piping,.081,2,tilt=8,soft=True)
box(0,-.254,.91,.956,.247,.831,leather,.112,3,tilt=8,soft=True)
box(0,-.134,.675,.91,.177,.203,leather,.074,3,tilt=9,soft=True)
box(0,.567,.3,.64,.018,.068,ink,.007)
box(0,.581,.3,.41,.016,.023,warm)
for side in [-1,1]:
    box(side*.432,.557,.3,.028,.022,.09,rim)
    box(side*.37,0,.068,.12,.92,.126,steel,.024)
    box(side*.404,-.117,.978,.012,.013,.49,piping,.005,tilt=8)
    box(side*.408,.121,.599,.009,.562,.005,piping)
    for j in range(3):
        box(side*(.292+j*.041),.565,.3,.018,.016,.071,safety,roll=-23)
save('seat','One metre lounge seat with upholstered pads and recessed toe light.',(-5,0,0))

box(0,0,.472,.24,1.17,.92,ivory,.084,3)
box(0,.052,.922,.226,.825,.086,ink,.034,2)
box(0,.593,.415,.16,.019,.355,steel,.008)
for z in [.32,.51]:
    box(0,.605,z,.113,.016,.054,safety)
save('arm','End cap and armrest for a bank of suspension seats.',(-4.35,0,0))

# A single four metre observation bay. Nest three extruded octagons.
frame(4,.26,4.98,.58,-.19,.41,.324,navy)
frame(3.82,.51,4.81,.49,.205,.145,.18,ivory)
frame(3.56,.663,4.628,.403,.345,.078,.082,steel)
frame(3.42,.738,4.555,.368,.414,.014,.036,brass)
box(0,.08,.26,3.996,.59,.51,navy,.028)
box(0,.162,.663,3.34,.65,.13,ink,.04)
box(0,.24,4.768,2.82,.502,.263,ink,.05)
box(0,.495,4.762,2.41,.027,.083,warm,.009)
for side in (-1,1):
    box(side*1.915,.32,2.63,.144,.23,3.66,ink,.028)
    box(side*1.92,.45,2.7,.076,.048,2.84,rim,.015)
    for z in (1.07,4.09):
        box(side*1.912,.39,z,.15,.22,.263,brass,.023)
        box(side*1.915,.51,z,.057,.031,.057,steel)
    box(side*1.552,.26,4.375,.09,.359,.676,brass,.02,roll=-side*45)
    for z in (1.29,3.86):
        box(side*1.84,.452,z,.23,.13,.14,steel,.025)
        for dx in (-.057,.057):
            box(side*1.84+dx,.523,z,.033,.027,.033,rim)
    box(side*1.725,.451,2.56,.041,.063,2.33,brass,.014)
    for j in range(6):
        box(side*1.822,.449,1.65+j*.349,.088,.025,.022,rim)
save('window','Four metre panoramic bay with nested seals, amber trim and reading light.',(0,0,0))

# Planter shell with removable top and lower vent.
box(0,0,.152,2.29,1.05,.294,ink,.067)
box(0,0,.524,2.454,1.207,.67,ivory,.082,2)
box(0,0,.86,2.493,1.241,.128,navy,.043)
box(0,0,.933,2.301,1.084,.055,ink,.025)
box(0,.605,.292,2.13,.022,.06,navy)
for i in range(3):
    box(-.938+i*.168,.61,.575,.095,.016,.304,safety,roll=-25)
for i in range(10):
    box(.327+.07*i,.607,.49,.03,.019,.19,steel,roll=-20)
save('planter','Hydroponic planter shell with recessed mesh bed.',(4,0,0))

# Veined leaves with a raised midrib, varied arch and two visible surfaces.
rng = random.Random(192)
for i in range(34):
    a = i*2.4
    direction = Vector((math.sin(a), math.cos(a), 0))
    across = Vector((-direction.y, direction.x, 0))
    base = direction*rng.uniform(0,.14)
    height = rng.uniform(.38,1.08)
    spread = rng.uniform(.22,.58)
    points = []
    for j in range(9):
        t = j/8
        center = base + direction*spread*t**1.38 + Vector((0,0,height*(1.92*t-1.25*t*t)))
        width = .003 + .086*math.sin(math.pi*t)**.78
        for k in (-1,0,1):
            points.append(center + across*k*width + Vector((0,0,.024 if k==0 else 0)))
    faces = [(q,q+1,q+4,q+3) for q in range(24) if q%3!=2]
    shape(points,faces,greens[i%5],smooth=True)
for mat in greens:
    materials[mat].use_backface_culling = False
save('foliage','Arched broadleaf cluster for planting in groups.',(4,0,.95))

# Repeated overhead truss with a diagonal web and two recessed fixtures.
box(0,1.91,4.73,.57,3.99,.417,ink,.045)
for side in [-1,1]:
    box(side*.244,1.984,4.706,.119,3.82,.283,steel,.032)
    box(side*.17,.717,4.033,.125,1.94,.19,brass,.024,tilt=41)
    box(side*.18,.794,3.92,.112,1.92,.064,ink,tilt=41)
    for i in range(6):
        box(side*.311,1.16+i*.451,4.71,.014,.048,.309,brass,tilt=(-1)**i*48)
box(0,.337,3.721,.495,.507,.681,steel,.055)
box(0,.585,3.748,.37,.086,.38,brass,.025)
for side in (-1,1):
    for y in (.9,1.98,3.24):
        box(side*.247,y,4.488,.19,.104,.21,rim,.024)
    box(side*.254,2.285,4.488,.082,3.2,.084,brass,.032,2)
for y in (1.85,3.18):
    box(0,y,4.497,.445,1.167,.127,ivory,.044)
    box(0,y,4.427,.327,1.08,.05,steel,.012)
    box(0,y,4.393,.246,.971,.035,warm)
save('rib','Overhead truss with diagonal braces and recessed light bars.',(7,0,0))

# Header and jambs leave 3 m clear between seals below the clipped corners.
box(0,0,4.133,4.56,.715,1.732,ivory,.082)
box(0,.37,3.91,3.958,.11,.83,navy,.045)
box(0,.436,4.3,3.66,.049,.047,safety)
box(0,.01,3.326,3.29,.89,.19,safety,.043)
box(0,-.397,3.91,3.958,.11,.83,ink,.042)
for s in (-1,1):
    box(s*1.898,0,1.765,.778,.695,3.53,ivory,.061)
    box(s*1.667,0,1.617,.312,.889,3.233,ink,.045)
    box(s*1.583,0,1.491,.174,.973,2.962,safety,.035)
    box(s*1.444,0,3.083,.19,.973,.647,safety,.029,roll=-s*45)
    box(s*1.974,.383,1.612,.363,.131,2.88,steel,.036)
    box(s*1.982,.455,1.648,.261,.054,1.955,ink,.021)
    box(s*1.982,.488,1.648,.074,.02,1.591,warm)
    box(s*1.949,0,.284,.657,.98,.56,navy,.042)
    for i in range(3):
        box(s*1.96,.46,2.836+i*.067,.178,.049,.029,brass)
    box(s*1.933,.448,.799,.268,.108,.203,ink,.027)
    box(s*1.933,.51,.799,.151,.019,.048,mint)
    for z in (1.08,2.34):
        box(s*1.68,.474,z,.246,.073,.084,steel,.014)
        box(s*1.68,.519,z,.071,.026,.037,rim)
    box(s*1.261,.456,3.243,.414,.104,.042,ink,.01)
save('portal','Salvage portal with low bumper, light strips and bevelled jambs.',(12,0,0))

# 3 m pressurised utility wall. Local plane y=0 coincides with deck partition.
box(0,.196,2.49,2.992,.108,4.98,ink)
box(0,.288,2.82,2.932,.143,2.699,ivory,.058)
box(0,.266,.694,2.953,.177,1.341,navy,.052)
box(0,.33,.197,2.98,.18,.254,ink,.041)
box(0,.328,1.295,2.932,.076,.067,safety)
box(0,.27,4.574,2.953,.18,.763,steel,.049)
box(0,.371,4.352,2.64,.048,.061,brass)
for i in range(16):
    box(-.898+.12*i,.37,4.677,.068,.058,.238,ink,roll=22)
for side in (-1,1):
    box(side*1.417,.357,2.826,.03,.032,2.301,rim)
    for z in (1.7,3.95):
        box(side*1.299,.355,z,.166,.05,.126,steel,.017)
        box(side*1.299,.383,z,.078,.022,.025,ink)
    for j in range(5):
        box(side*.921,.362,.558+j*.062,.75,.032,.029,ink)
save('liner','Service lining with corner transit locks and ventilation slots.',(16,0,0))

# Flush access covers, inset fasteners and pads. Top at z=0.
box(0,0,-.045,1.987,1.987,.09,steel,.019)
for s in (-1,1):
    for k in (-1,1):
        box(.844*s,.844*k,.001,.155,.076,.005,ink)
        box(.844*s,.844*k,.004,.104,.035,.004,rim)
        box(.844*s,.844*k,.006,.056,.013,.003,ink)
    box(.919*s,0,.001,.012,1.49,.004,ink)
    for i in range(3):
        box(.862*s,-.652+i*.055,.001,.057,.022,.005,rim)
save('deck','Two metre walkable access panel with inset fasteners.',(19,0,0))

# One turned shell with stepped end caps, bronze windings and cooling fins.
# Keep the hanging points at +/-0.96 m, under the hoist sling.
profile = [
    (-1.57,.16,steel),(-1.31,.16,rim),(-1.31,.39,ink),(-1.22,.49,steel),
    (-1.22,.62,rim),(-1.11,.72,navy),(-1.01,.72,brass),(-1.01,.75,safety),
    (-.91,.75,safety),(-.91,.66,ink),(-.72,.66,steel),(-.72,.51,rim),
    (-.54,.51,brass),(-.54,.58,ink),(.53,.58,navy),(.53,.53,rim),
    (.74,.53,brass),(.74,.68,steel),(.91,.68,navy),(.91,.75,ink),
    (1.01,.75,safety),(1.01,.68,steel),(1.25,.68,navy),(1.32,.59,rim),
    (1.32,.4,steel),(1.24,.4,ink),(1.24,.21,steel),(1.46,.21,brass)]
steps = 18
verts = [[bm.verts.new((x, radius*math.cos(i*math.tau/steps), radius*math.sin(i*math.tau/steps)))
          for i in range(steps)] for x,radius,_ in profile]
for j in range(1,len(profile)):
    for i in range(steps):
        a,b = verts[j-1],verts[j]
        face = bm.faces.new((a[i-1],a[i],b[i],b[i-1]))
        face.material_index = list(materials).index(profile[j][2])
for cap in (verts[0][::-1],verts[-1]):
    bm.faces.new(cap).material_index = list(materials).index(ink)
for i in range(16):
    a = i*math.tau/16
    box(0,.618*math.cos(a),.618*math.sin(a),1.045,.103,.051,steel,tilt=math.degrees(a))
    if i%2 == 0:
        box(1.33,.49*math.cos(a),.49*math.sin(a),.048,.083,.083,ink,tilt=math.degrees(a))
box(0,.651,.04,.674,.13,.335,ink,.024)
box(0,.727,.04,.595,.048,.25,brass,.018)
for i in range(5):
    box(.19-i*.095,.755,.04,.047,.014,.14,ink,roll=-18)
save('motor','Decommissioned induction motor with radial cooling fins and sling collars.',(0,4,1.5))

# Preserve unrelated records and keep the kit refresh idempotent.
manifest = art/'manifest.json'
doc = json.loads(manifest.read_text(encoding='utf8'))
doc['assets'] = [r for r in doc['assets'] if r['id'] not in {row['id'] for row in rows}] + rows
manifest.write_text(json.dumps(doc, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
for model, pos in models:
    model.location = pos
if '--' in sys.argv:
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(sys.argv[sys.argv.index('--')+1]).resolve()))
