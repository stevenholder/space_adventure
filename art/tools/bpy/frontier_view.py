"""Pictures of a frontier kit's pieces, and of a whole site laid out from its JSON, in daylight.

  blender -b --python art/tools/bpy/frontier_view.py -- sheet OUT.jpg ID [ID ...]
  blender -b --python art/tools/bpy/frontier_view.py -- piece OUT.jpg ID X Y Z  AT_X AT_Y AT_Z [lens]

  blender -b --python art/tools/bpy/frontier_view.py -- site ID GROUND [OUT.jpg E N H  TO_E TO_N TO_H LENS] ...

X, Y and Z are metres in Blender's axes round the piece; E, N and H metres east and north of the
site's node and over it. GROUND: the ground round the node as float32 pairs (height, water; under
-900 for none) every 2 m, 1201 x 1201, rows from south to north; `-` for a flat one. Outside the site
the kit's own evergreens stand in for the wild forest.
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cycles_gpu import cycles_device

ART = Path(__file__).resolve().parents[2]
MANIFEST = {r['id']: r for r in json.loads((ART/'manifest.json').read_text(encoding='utf8'))['assets']}


_have = {}


def leafy(m):
    """Leaves let light through; Cycles would show a card black from behind the sun."""
    if not m or 'prigs' not in m.name or m.get('leafy'):
        return
    m['leafy'] = 1
    t = m.node_tree
    tex = next(n for n in t.nodes if n.type == 'TEX_IMAGE')
    out = next(n for n in t.nodes if n.type == 'OUTPUT_MATERIAL')
    tint = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
    col = tint.inputs['Base Color'].links[0].from_socket if tint.inputs['Base Color'].is_linked else tex.outputs[0]
    a, b, c = (t.nodes.new('ShaderNode'+k) for k in ('BsdfDiffuse', 'BsdfTranslucent', 'AddShader'))
    for n in (a, b):
        t.links.new(col, n.inputs[0])
    t.links.new(a.outputs[0], c.inputs[0])
    t.links.new(b.outputs[0], c.inputs[1])
    cut, clear, mix = (t.nodes.new('ShaderNode'+k) for k in ('Math', 'BsdfTransparent', 'MixShader'))
    cut.operation = 'GREATER_THAN'
    cut.inputs[1].default_value = .4
    t.links.new(tex.outputs[1], cut.inputs[0])
    t.links.new(cut.outputs[0], mix.inputs[0])
    t.links.new(clear.outputs[0], mix.inputs[1])
    t.links.new(c.outputs[0], mix.inputs[2])
    t.links.new(mix.outputs[0], out.inputs[0])


def model(id):
    """The meshes of an asset, once, hidden; as (mesh, matrix)."""
    if id in _have:
        return _have[id]
    before = set(bpy.data.objects)
    row = MANIFEST.get(id)
    path = ART/row['file'] if row else None
    out = []
    if path and path.exists():
        bpy.ops.import_scene.gltf(filepath=str(path))
        bpy.context.view_layer.update()
        for o in set(bpy.data.objects)-before:
            if o.type == 'MESH':
                for m in o.data.materials:
                    leafy(m)
                out.append((o.data, o.matrix_world.copy()))
        for o in set(bpy.data.objects)-before:
            bpy.data.objects.remove(o)
    _have[id] = out
    return out


def stand(id, matrix):
    for mesh, m in model(id):
        o = bpy.data.objects.new(id, mesh)
        bpy.context.collection.objects.link(o)
        o.matrix_world = matrix @ m
        yield o


def light(sun=(50, 0, 140), strength=4.2, sky=1.):
    sc = bpy.context.scene
    w = bpy.data.worlds.new('day')
    sc.world = w
    w.use_nodes = True
    n = w.node_tree
    bg = n.nodes['Background']
    s = n.nodes.new('ShaderNodeTexSky')
    s.sky_type = 'NISHITA'
    s.sun_elevation, s.sun_rotation = math.radians(90-sun[0]), math.radians(sun[2])
    s.sun_disc = False
    n.links.new(s.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = sky*.16
    l = bpy.data.lights.new('sun', 'SUN')
    l.energy, l.angle, l.color = strength, math.radians(.8), (1, .92, .8)
    o = bpy.data.objects.new('sun', l)
    o.rotation_euler = [math.radians(a) for a in sun]
    bpy.context.collection.objects.link(o)


def camera(at, to, lens=32):
    c = bpy.data.cameras.new('eye')
    c.lens, c.clip_end = lens, 20000
    o = bpy.data.objects.new('eye', c)
    bpy.context.collection.objects.link(o)
    o.location = at
    o.rotation_euler = (Vector(to)-Vector(at)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = o
    return o


def setup(w, h, samples=48):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    cycles_device(sc)
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces, sc.cycles.diffuse_bounces, sc.cycles.transparent_max_bounces = 8, 6, 24
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.image_settings.quality = 90


def shoot(path):
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def ground(size=400, color=(.12, .15, .08, 1)):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, -.02))
    m = bpy.data.materials.new('ground')
    m.use_nodes = True
    m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = color
    m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .9
    bpy.context.object.data.materials.append(m)


def paint(name, a, b=None, scale=.2, rough=.95):
    """A mottled finish for ground and roads."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    p = t.nodes['Principled BSDF']
    p.inputs['Roughness'].default_value = rough
    p.inputs['Specular IOR Level'].default_value = .2
    geo, noise, mix = (t.nodes.new('ShaderNode'+k) for k in ('NewGeometry', 'TexNoise', 'Mix'))
    noise.inputs['Scale'].default_value, noise.inputs['Detail'].default_value = scale, 8
    mix.data_type = 'RGBA'
    mix.inputs[6].default_value, mix.inputs[7].default_value = (*a, 1), (*(b or a), 1)
    t.links.new(geo.outputs['Position'], noise.inputs['Vector'])
    ramp = t.nodes.new('ShaderNodeMapRange')
    ramp.inputs[1].default_value, ramp.inputs[2].default_value = .4, .62
    t.links.new(noise.outputs['Fac'], ramp.inputs[0])
    t.links.new(ramp.outputs[0], mix.inputs[0])
    t.links.new(mix.outputs[2], p.inputs['Base Color'])
    return m


def mesh(name, verts, faces, mats, index=None, smooth=True):
    m = bpy.data.meshes.new(name)
    m.from_pydata(verts, [], faces)
    for x in mats:
        m.materials.append(x)
    if index is not None:
        m.polygons.foreach_set('material_index', index)
    m.polygons.foreach_set('use_smooth', [smooth]*len(m.polygons))
    o = bpy.data.objects.new(name, m)
    bpy.context.collection.objects.link(o)
    return o


def city(id, path):
    """A site as its JSON lays it out, on its ground. The game's (east, height, north) is Blender's (-x, z, y)."""
    import numpy as np
    from mathutils import Matrix
    root = ART.parent
    doc = json.loads((root/f'server/data/frontier/sites/{id}.json').read_text(encoding='utf8'))
    N, STEP, R = 1201, 2., 1200.
    if path == '-':
        g = np.zeros((N, N, 2), 'f')
        g[..., 1] = -999
    else:
        g = np.fromfile(path, 'f4').reshape(N, N, 2).copy()

    def high(e, n):
        x, y = np.clip((np.asarray(e)+R)/STEP, 0, N-1.001), np.clip((np.asarray(n)+R)/STEP, 0, N-1.001)
        i, j = x.astype(int), y.astype(int)
        u, v, z = x-i, y-j, g[..., 0]
        return z[j, i]*(1-u)*(1-v)+z[j, i+1]*u*(1-v)+z[j+1, i]*(1-u)*v+z[j+1, i+1]*u*v
    grass, stone = paint('grass', (.055, .085, .025), (.10, .115, .04)), paint('rock', (.16, .15, .13), (.27, .25, .22), .35)
    slope = np.hypot(*np.gradient(g[..., 0], STEP))
    for lo, hi, k in ((300, 900, 1), (0, 1200, 4)):                # fine in the middle, coarse round it
        ix = np.arange(lo, hi+1, k)
        n = len(ix)
        ee, nn = np.meshgrid(ix*STEP-R, ix*STEP-R)
        z = g[np.ix_(ix, ix)][..., 0]
        verts = np.stack([-ee, nn, z], -1).reshape(-1, 3)
        a = (np.arange(n-1)[:, None]*n+np.arange(n-1)).ravel()
        keep = np.ones(len(a), bool)
        if k > 1:
            c = np.stack([ee[:-1, :-1].ravel()+k, nn[:-1, :-1].ravel()+k], -1)
            keep = np.abs(c).max(1) > 600
        a = a[keep]
        quads = np.stack([a, a+n, a+n+1, a+1], -1)
        steep = slope[np.ix_(ix, ix)][:-1, :-1].ravel()[keep] > .85
        mesh('ground', verts.tolist(), quads.tolist(), [grass, stone], steep.astype(int).tolist())
    w = g[..., 1]
    j, i = np.nonzero(w > -900)
    if len(j):
        look = bpy.data.materials.new('river')
        look.use_nodes = True
        p = look.node_tree.nodes['Principled BSDF']
        p.inputs['Base Color'].default_value, p.inputs['Roughness'].default_value = (.018, .065, .062, 1), .1
        bump, noise = look.node_tree.nodes.new('ShaderNodeBump'), look.node_tree.nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value, noise.inputs['Detail'].default_value = 45, 6
        bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = .5, .3
        look.node_tree.links.new(noise.outputs[0], bump.inputs['Height'])
        look.node_tree.links.new(bump.outputs[0], p.inputs['Normal'])
        ok = (j < N-1) & (i < N-1)
        j, i = j[ok], i[ok]
        verts, faces = [], []
        for y, x in zip(j.tolist(), i.tolist()):
            k, h = len(verts), float(w[y, x])
            for dx, dy in ((0, 0), (0, 1), (1, 1), (1, 0)):
                verts.append((-(x+dx)*STEP+R, (y+dy)*STEP-R, h))
            faces.append((k, k+1, k+2, k+3))
        mesh('water', verts, faces, [look])
    road, path_ = paint('road', (.10, .10, .095), (.15, .145, .135), .15), paint('path', (.30, .26, .19), (.36, .33, .26), .5)
    wild = []
    for r in doc['roads']:
        pts = [(np.array(a[:2]), np.array(b[:2])) for a, b in zip(r['points'], r['points'][1:])]
        line = [a+(b-a)*k/max(1, int(np.hypot(*(b-a))/2.5)) for a, b in pts for k in range(max(1, int(np.hypot(*(b-a))/2.5)))]+[pts[-1][1]]
        verts, faces = [], []
        m = 5
        for k, q in enumerate(line):
            d = line[min(k+1, len(line)-1)]-line[max(k-1, 0)]
            if np.allclose(line[0], line[-1]) and k in (0, len(line)-1):
                d = line[1]-line[-2]
            d = d/np.hypot(*d)
            for i in range(m):
                e, n = q+np.array((d[1], -d[0]))*r['width']*(i/(m-1)-.5)
                verts.append((-e, n, float(high(e, n))+(.05 if r['width'] > 5 else .08)))
            if k:
                b = len(verts)-2*m
                if abs(verts[b+2][2]-verts[b+m+2][2]) < 1.4 and abs(verts[b][2]-verts[b+4][2]) < 1.5:
                    faces += [(b+i, b+i+1, b+m+i+1, b+m+i) for i in range(m-1)]
        mesh('way', verts, faces, [road if r['width'] > 5 else path_])
    for p in doc['put']:
        h = p['height'] if 'height' in p else float(high(p['east'], p['north']))
        list(stand(p['id'], Matrix.Translation((-p['east'], p['north'], h)) @ Matrix.Rotation(math.radians(p.get('yaw', 0)), 4, 'Z')))
    rng = np.random.default_rng(3)
    for e, n in rng.uniform(-1150, 1150, (16000, 2)):
        r = math.hypot(e, n)
        x, y = int((e+R)/STEP), int((n+R)/STEP)
        if r > 350 and slope[y, x] < 1. and w[y, x] < -900 and w[max(0, y-5):y+6, max(0, x-5):x+6].max() < -900 and not (abs(n) < 14 and e < 0) and not (abs(n-40) < 60 and 0 < e < 700):
            k = ('fir_a', 'fir_a', 'fir_b', 'fir_c')[rng.integers(4)]
            list(stand('struct.assembly.'+k, Matrix.Translation((-e, n, float(high(e, n)))) @ Matrix.Rotation(rng.uniform(0, 6.28), 4, 'Z') @ Matrix.Scale(rng.uniform(.8, 1.2), 4)))


def haze(start, depth, color=(.62, .72, .80), most=.8):
    """The air: what is far goes pale."""
    sc = bpy.context.scene
    bpy.context.view_layer.use_pass_mist = True
    sc.world.mist_settings.start, sc.world.mist_settings.depth, sc.world.mist_settings.falloff = start, depth, 'LINEAR'
    sc.use_nodes = True
    t = sc.node_tree
    t.nodes.clear()
    a, k, mix, out = (t.nodes.new('CompositorNode'+n) for n in ('RLayers', 'Math', 'MixRGB', 'Composite'))
    k.operation = 'MULTIPLY'
    k.inputs[1].default_value = most
    mix.inputs[2].default_value = (*color, 1)
    t.links.new(a.outputs['Mist'], k.inputs[0])
    t.links.new(k.outputs[0], mix.inputs[0])
    t.links.new(a.outputs['Image'], mix.inputs[1])
    t.links.new(mix.outputs[0], out.inputs[0])


def main():
    argv = sys.argv[sys.argv.index('--')+1:]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    from mathutils import Matrix
    if argv[0] == 'piece':
        out, id, *n = argv[1:]
        n = [float(v) for v in n]
        setup(1280, 800)
        light()
        ground()
        list(stand(id, Matrix()))
        camera(n[:3], n[3:6], n[6] if len(n) > 6 else 30)
        shoot(out)
    elif argv[0] == 'site':
        id, path, shots = argv[1], argv[2], argv[3:]
        setup(1600, 900, 64)
        light((58, 0, 130), 4.6, 1.1)
        city(id, path)
        haze(260, 2600, (.55, .68, .82), .55)
        for k in range(0, len(shots), 8):
            e, n, h, a, b, c, lens = (float(v) for v in shots[k+1:k+8])
            camera((-e, n, h), (-a, b, c), lens)
            shoot(shots[k])
            print('SITE', shots[k])
    elif argv[0] == 'sheet':
        # Each piece twice, in front and from behind above, in one picture for each piece.
        out = Path(argv[1])
        setup(960, 640, 32)
        light()
        ground()
        for id in argv[2:]:
            got = list(stand(id, Matrix()))
            if not got:
                print('MISSING', id)
                continue
            pts = [o.matrix_world @ Vector(c) for o in got for c in o.bound_box]
            lo = Vector([min(p[i] for p in pts) for i in range(3)])
            hi = Vector([max(p[i] for p in pts) for i in range(3)])
            mid, size = (lo+hi)/2, max((hi-lo).length, 2)
            for k, d in enumerate(((.5, 1, .42), (-.75, -.8, .75))):
                camera(mid+Vector(d).normalized()*size*1.18, mid, 36)
                shoot(out.parent/f'{out.stem}_{id.split(".")[-1]}_{k}.jpg')
            for o in got:
                bpy.data.objects.remove(o)


if __name__ == '__main__':
    main()
