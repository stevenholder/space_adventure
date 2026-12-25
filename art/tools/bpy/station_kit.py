"""Shared station mesh, surface and manifest helpers. Used by arrivals, salvage and fabrication."""
import json
import math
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
flat = set()  # finishes without worn panel edges: painted lettering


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


def plate(points, z, color):
    """One face that looks up, for paving and paint."""
    face = bm.faces.new([bm.verts.new((x, y, z)) for x, y in points])
    face.normal_update()
    if face.normal.z < 0:
        face.normal_flip()
    face.material_index = list(materials).index(color)


def strip(a, b, width, z, color, dash=0, gap=0):
    """A painted line from a to b, whole or dashed, in pieces that follow a round planet."""
    (ax, ay), (bx, by) = a, b
    length = math.hypot(bx-ax, by-ay)
    n = max(1, round((length+gap)/(dash+gap))) if dash else math.ceil(length/4)
    step = (length+gap)/n if dash else length/n
    ux, uy = (bx-ax)/length, (by-ay)/length
    for i in range(n):
        s, t, w = i*step, i*step+step-gap, width/2
        plate([(ax+ux*q-uy*e, ay+uy*q+ux*e) for q, e in ((s, -w), (t, -w), (t, w), (s, w))], z, color)


def circle(x, y, r, width, z, color, n=48, on=1.):
    """A painted ring, whole or broken."""
    for i in range(n):
        a, b = math.tau*i/n, math.tau*(i+on)/n
        plate([(x+q*math.cos(t), y+q*math.sin(t)) for q, t in
               ((r-width/2, a), (r+width/2, a), (r+width/2, b), (r-width/2, b))], z, color)


def stencil(text, x, y, size, z, color, turn=0):
    """Painted lettering, upright for whoever looks along +Y; turn is clockwise in degrees."""
    if 'stencil' not in bpy.data.fonts:
        bpy.data.fonts.load(str(art.parent/'client/godot/fonts/Staatliches-Regular.ttf')).name = 'stencil'
    curve = bpy.data.curves.new(text, 'FONT')
    curve.body, curve.size, curve.font, curve.resolution_u = text, size, bpy.data.fonts['stencil'], 1
    curve.align_x, curve.align_y = 'CENTER', 'CENTER'
    obj = bpy.data.objects.new(text, curve)
    mesh = obj.to_mesh()
    s, c = math.sin(math.radians(turn)), math.cos(math.radians(turn))
    points = [(x+p.co.x*c+p.co.y*s, y+p.co.y*c-p.co.x*s) for p in mesh.vertices]
    for face in mesh.polygons:
        try:
            plate([points[i] for i in face.vertices], z, color)
        except ValueError:
            pass  # a stroke that crosses itself in the font
    obj.to_mesh_clear()


def settle(x=0, y=0, radius=1500):
    """Bend a wide piece onto Haven, so that its floor stays at one height all over.
    x, y: where its middle is off the piece's origin."""
    for v in bm.verts:
        v.co.z -= ((v.co.x-x)**2+(v.co.y-y)**2)/(2*radius)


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


def solidify(key):
    """What was drawn so far as an object of that name, with the shader's panel distances; the next begins empty."""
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
        solid = list(materials)[face.material_index] in flat
        for loop, (x, y) in zip(face.loops, coords):
            loop[near].uv = (1, 1) if solid else (x-min(xs), y-min(ys))
            loop[far].uv = (1, 1) if solid else (max(xs)-x, max(ys)-y)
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
    return obj


def export(group, key, description, preview):
    obj = solidify(key)
    mesh = obj.data
    path = 'structs/' + group + '_' + key + '.glb'
    bpy.ops.export_scene.gltf(filepath=str(art/path), export_format='GLB',
                              use_selection=True, export_yup=True, export_animations=False)
    rows.append(dict(id='struct.'+group+'.'+key, file=path, tris=len(mesh.polygons),
                     license='CC0', source='tools/bpy/'+('arrivals' if group == 'lounge' else group)+'.py', description=description,
                     author='Space Adventure', pbr=True))
    models.append((obj, preview))
    print(group.upper(), key, len(mesh.polygons))


def finish_kit():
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


def tube(points, radius, material, n=10, smooth=False):
    """Sweep a round section along a planar run, with mitred joints."""
    path = [Vector(p) for p in points]
    axis = (path[1]-path[0]).normalized()
    u = axis.orthogonal().normalized()
    verts, faces = [], []
    for j, point in enumerate(path):
        tangent = (path[min(j+1,len(path)-1)]-path[max(0,j-1)]).normalized()
        u = axis.rotation_difference(tangent) @ u
        v = tangent.cross(u)
        axis = tangent
        for i in range(n):
            theta = math.tau*i/n
            verts.append(point+radius*(math.cos(theta)*u+math.sin(theta)*v))
            if j:
                a, b = j*n+i, j*n+(i+1)%n
                faces.append((a-n,b-n,b,a))
    faces += [tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))]
    shape(verts,faces,material,smooth=smooth)


def shaft(x,y,z,r,length,c,n=10):
    tube([(x,y-length/2,z),(x,y+length/2,z)],r,c,n)
