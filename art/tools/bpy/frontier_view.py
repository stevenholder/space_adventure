"""Pictures of a frontier kit's pieces, and of a whole site laid out from its JSON, in daylight.

  blender -b --python art/tools/bpy/frontier_view.py -- sheet OUT.jpg ID [ID ...]
  blender -b --python art/tools/bpy/frontier_view.py -- piece OUT.jpg ID X Y Z  AT_X AT_Y AT_Z [lens]

  blender -b --python art/tools/bpy/frontier_view.py -- site ID GROUND [OUT.jpg E N H  TO_E TO_N TO_H LENS] ...

X, Y and Z are metres in Blender's axes round the piece; E, N and H metres east and north of the
site's node and over it. GROUND: what art/tools/sites/heights.mjs wrote for the site (its <out>).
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


def skinned(name, sheets, size, tint=(1, 1, 1), rough=.95, wear=None):
    """Ground of the game's own sheets (art/tex/ground_*), mixed in patches; wear: a sheet that the vertices' W lays on."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    new, p = (lambda k: t.nodes.new('ShaderNode'+k)), t.nodes['Principled BSDF']
    p.inputs['Roughness'].default_value, p.inputs['Specular IOR Level'].default_value = rough, .2
    geo, at = new('NewGeometry'), new('VectorMath')
    at.operation = 'SCALE'
    at.inputs[3].default_value = 1/size
    t.links.new(geo.outputs['Position'], at.inputs[0])

    def sheet(n, end='', data=False):
        q = new('TexImage')
        q.image = bpy.data.images.load(str(ART/f'tex/ground_{n}{end}.webp'), check_existing=True)
        q.image.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
        q.projection, q.projection_blend = 'BOX', .3
        t.links.new(at.outputs[0], q.inputs[0])
        return q.outputs[0]

    def mix(a, b, f, kind='MIX'):
        q = new('Mix')
        q.data_type, q.blend_type = 'RGBA', kind
        for k, v in ((0, f), (6, a), (7, b)):
            if isinstance(v, (int, float, tuple)):
                q.inputs[k].default_value = v
            else:
                t.links.new(v, q.inputs[k])
        return q.outputs[2]

    def patches(scale, lo, hi):
        n, r = new('TexNoise'), new('MapRange')
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value = scale, 6
        t.links.new(geo.outputs['Position'], n.inputs[0])
        t.links.new(n.outputs[0], r.inputs[0])
        r.inputs[1].default_value, r.inputs[2].default_value = lo, hi
        return r.outputs[0]
    c = sheet(sheets[0])
    for k, s in enumerate(sheets[1:]):
        c = mix(c, sheet(s), patches(.06+.05*k, .5, .62))
    c = mix(c, (*tint, 1), 1., 'MULTIPLY')
    c = mix(c, (.55, .62, .5, 1), patches(.012, .45, .7), 'MULTIPLY')
    if wear:
        w = new('VertexColor')
        w.layer_name = 'W'
        c = mix(c, sheet(wear), w.outputs[0])
    t.links.new(c, p.inputs['Base Color'])
    bump = new('Bump')
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = .6, .06
    t.links.new(sheet(sheets[0], '_d', True), bump.inputs['Height'])
    t.links.new(bump.outputs[0], p.inputs['Normal'])
    return m


def person(dress):
    """A plain figure 1.75 m high, to judge size and life by; the game has bodies."""
    name = 'figure '+dress
    if name not in _have:
        top, legs = {'guard': ((.03, .10, .16), (.03, .04, .06)), 'work': ((.62, .30, .06), (.06, .07, .08)), 'lab': ((.72, .70, .60), (.05, .09, .09)), 'town': ((.05, .24, .18), (.09, .07, .05))}[dress]
        parts = []
        for col, (x, y, z), (a, b, c) in ((legs, (-.09, 0, .43), (.085, .1, .43)), (legs, (.09, 0, .43), (.085, .1, .43)), (top, (0, 0, 1.16), (.2, .125, .32)), (top, (-.25, .03, 1.1), (.055, .07, .3)),
                                           (top, (.25, .03, 1.1), (.055, .07, .3)), ((.32, .18, .11), (0, .01, 1.62), (.095, .11, .13)), ((.05, .03, .02), (0, -.02, 1.69), (.1, .115, .09))):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, location=(x, y, z), scale=(a*1.1, b*1.1, c*1.05))
            o = bpy.context.object
            bpy.ops.object.shade_smooth()
            o.data.materials.append(paint(f'{name} {len(parts)}', col, rough=.8))
            bpy.context.view_layer.update()
            parts.append((o.data, o.matrix_world.copy()))
            bpy.data.objects.remove(o)
        _have[name] = parts
    return name


def city(id, path, eyes=()):
    """A site as its JSON lays it out, on its true ground, with what the world grows and builds round it. The game's
    (east, height, north) is Blender's (-x, z, y)."""
    import numpy as np
    from mathutils import Matrix
    root = ART.parent
    sys.path.insert(0, str(root/'art/tools/sites'))
    import layout
    doc = json.loads((root/f'server/data/frontier/sites/{id}.json').read_text(encoding='utf8'))
    fine, wet = (np.fromfile(f'{path}.{k}', 'f4').reshape(401, 401) for k in 'hw')
    far = np.fromfile(path+'.far', 'f4').reshape(601, 601, 2)
    around = json.loads(Path(path+'.json').read_text())

    def look(z, r, step, e, n):
        m = len(z)
        x, y = np.clip((np.asarray(e, float)+r)/step, 0, m-1.001), np.clip((np.asarray(n, float)+r)/step, 0, m-1.001)
        i, j = x.astype(int), y.astype(int)
        u, v = x-i, y-j
        return z[j, i]*(1-u)*(1-v)+z[j, i+1]*u*(1-v)+z[j+1, i]*(1-u)*v+z[j+1, i+1]*u*v

    def high(e, n):
        near = np.maximum(np.abs(e), np.abs(n)) < 399
        return np.where(near, look(fine, 400, 2, e, n), look(far[..., 0], 1200, 4, e, n))
    lines = [(w['width'], w['points'], w['kind']) for w in around['Ways']]+[(r['width'], r['points'], 'site') for r in doc['roads']]

    def ways(e, n, r):
        """How far from the edge of a way, for arrays."""
        d = np.full(np.shape(e), 99.)
        for w, pts, _ in lines:
            for a, b in zip(pts, pts[1:]):
                if min(a[0], b[0]) > r or max(a[0], b[0]) < -r or min(a[1], b[1]) > r or max(a[1], b[1]) < -r:
                    continue
                x, y = b[0]-a[0], b[1]-a[1]
                q = np.clip(((e-a[0])*x+(n-a[1])*y)/(x*x+y*y or 1), 0, 1)
                d = np.minimum(d, np.hypot(e-a[0]-x*q, n-a[1]-y*q)-w/2)
        return d
    dry = around['Wet'] < .5
    grass = skinned('grass', ('steppe', 'moss') if dry else ('moss', 'litter'), 5, (1.05, 1, .8) if dry else (.62, .74, .52), wear='gravel')
    stone = skinned('stone', ('rock', 'cliff'), 9, (.85, .85, .82), .9)
    for r, step, k in ((400, 1., 1), (1200, 4., 4)):
        ax = np.arange(-r, r+.1, step)
        n = len(ax)
        ee, nn = np.meshgrid(ax, ax)
        z = look(fine, 400, 2, ee, nn) if k == 1 else far[..., 0]
        d = np.hypot(*np.gradient(z, step))
        a = (np.arange(n-1)[:, None]*n+np.arange(n-1)).ravel()
        if k > 1:
            a = a[np.maximum(np.abs(ee[:-1, :-1]+2), np.abs(nn[:-1, :-1]+2)).ravel() > 400]
        quads = np.stack([a, a+n, a+n+1, a+1], -1).astype('i4')
        m = bpy.data.meshes.new('land')
        m.vertices.add(n*n)
        m.vertices.foreach_set('co', np.stack([-ee, nn, z], -1).astype('f4').ravel())
        m.loops.add(4*len(quads))
        m.loops.foreach_set('vertex_index', quads.ravel())
        m.polygons.add(len(quads))
        m.polygons.foreach_set('loop_start', np.arange(len(quads), dtype='i4')*4)
        m.polygons.foreach_set('material_index', (d.ravel()[a] > .8).astype('i4'))
        m.polygons.foreach_set('use_smooth', np.ones(len(quads), bool))
        m.materials.append(grass)
        m.materials.append(stone)
        worn = np.clip(1-ways(ee, nn, r)/2.4, 0, 1) if k == 1 else np.zeros((n, n))
        c = m.color_attributes.new('W', 'FLOAT_COLOR', 'POINT')
        c.data.foreach_set('color', np.repeat(worn.ravel()[:, None], 4, 1).astype('f4').ravel())
        m.update(calc_edges=True)
        bpy.context.collection.objects.link(bpy.data.objects.new('land', m))
    river = bpy.data.materials.new('river')
    river.use_nodes = True
    p = river.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value, p.inputs['Roughness'].default_value = (.018, .06, .055, 1), .08
    bump, noise = river.node_tree.nodes.new('ShaderNodeBump'), river.node_tree.nodes.new('ShaderNodeTexNoise')
    geo = river.node_tree.nodes.new('ShaderNodeNewGeometry')
    river.node_tree.links.new(geo.outputs['Position'], noise.inputs[0])
    noise.inputs['Scale'].default_value, noise.inputs['Detail'].default_value = 1.4, 6
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = .35, .2
    river.node_tree.links.new(noise.outputs[0], bump.inputs['Height'])
    river.node_tree.links.new(bump.outputs[0], p.inputs['Normal'])
    for w, r, step in ((wet, 400, 2), (far[..., 1], 1200, 4)):
        j, i = np.nonzero(w > -98)
        ok = (j < len(w)-1) & (i < len(w)-1)
        if step == 4:
            ok &= np.maximum(np.abs(i*4-1200+2), np.abs(j*4-1200+2)) > 400
        verts, faces = [], []
        for y, x in zip(j[ok].tolist(), i[ok].tolist()):
            k = len(verts)
            verts += [(r-(x+a)*step, (y+b)*step-r, float(w[y+b, x+a] if w[y+b, x+a] > -98 else w[y, x])) for a, b in ((0, 0), (0, 1), (1, 1), (1, 0))]
            faces.append((k, k+1, k+2, k+3))
        if faces:
            mesh('water', verts, faces, [river])
    tar = skinned('tar', ('asphalt',), 6, (3.2, 3.1, 3), .85)
    dirt = skinned('dirt', ('gravel', 'litter'), 4, (.8, .74, .62))
    for z, (wide, points, kind) in enumerate(lines):        # z: two of them on one ground are black where they are one plane
        line = []
        for a, b in zip(points, points[1:]):
            a, b = np.array(a), np.array(b)
            k = max(1, int(np.hypot(*(b-a)[:2])/2.5))
            line += [a+(b-a)*q/k for q in range(k)]
        line.append(np.array(points[-1]))
        verts, faces, m = [], [], 5
        for k, q in enumerate(line):
            d = (line[min(k+1, len(line)-1)]-line[max(k-1, 0)])[:2]
            if np.allclose(line[0][:2], line[-1][:2]) and k in (0, len(line)-1):
                d = (line[1]-line[-2])[:2]
            d = d/(np.hypot(*d) or 1)
            for i in range(m):
                e, n = q[:2]+np.array((d[1], -d[0]))*wide*(i/(m-1)-.5)
                verts.append((-e, n, float(high(e, n))+(.05 if wide > 6 else .03)+z*.0007))
            if k and abs(float(high(*q[:2]))-q[2]) < 1.2:       # not where it is a bridge
                b = len(verts)-2*m
                faces += [(b+i, b+i+1, b+m+i+1, b+m+i) for i in range(m-1)]
        if faces:
            mesh('way', verts, faces, [tar if wide > 9 else dirt])
    deck = paint('deck', (.3, .29, .27), (.24, .24, .22), .4, .8)
    for b in around['Bridges'] or ():                           # the world's own; the game draws a model there
        a, c = (Vector((-q[0], q[1], q[2])) for q in (b['a'], b['b']))
        side = (c-a).cross(Vector((0, 0, 1))).normalized()*b['width']/2
        mesh('deck', [tuple(v+s-Vector((0, 0, h))) for h in (0, .8) for v, s in ((a, -side), (a, side), (c, side), (c, -side))], [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], [deck], smooth=False)
    turned = lambda e, n, h, yaw: Matrix.Translation((-e, n, h)) @ Matrix.Rotation(math.radians(yaw), 4, 'Z')
    floor = lambda q: q['height'] if 'height' in q else float(high(q['east'], q['north']))
    for q in doc['put']:
        list(stand(q['id'], turned(q['east'], q['north'], floor(q), q.get('yaw', 0))))
    for q in doc['people']:
        role = q['def'].split('.')[-1]
        if not q['def'].startswith('npc.haven') and role not in ('quartermaster', 'dispatcher'):
            continue
        yaw = q.get('yaw', 0)
        if q.get('route'):
            yaw = math.degrees(math.atan2(q['route'][0][0]-q['east'], q['route'][0][1]-q['north']))
        f = person('guard' if role in ('guard', 'sentry') else 'lab' if role in ('analyst', 'botanist', 'sampler', 'surveyor', 'medic') else 'town' if role in ('grower', 'ranger', 'runner', 'courier', 'trader', 'steward') else 'work')
        list(stand(f, turned(q['east'], q['north'], floor(q), yaw)))
    for k, e, n, h, yaw, size in around['Plants']:
        list(stand(k, turned(e, n, h, yaw*360/256) @ Matrix.Scale(size, 4)))
    # The low green that the client sows round the eye: not on ways nor under what is built.
    site, rng = layout.Site(doc), np.random.default_rng(3)
    for x, y in eyes:
        r = 75*np.sqrt(rng.uniform(0, 1, 9000))**1.25
        a = rng.uniform(0, math.tau, 9000)
        e, n = x+r*np.sin(a), y+r*np.cos(a)
        ok = (ways(e, n, 400) > .3) & (look(wet, 400, 2, e, n) < look(fine, 400, 2, e, n)-.3)
        for e, n in zip(e[ok].tolist(), n[ok].tolist()):
            h = float(high(e, n))
            if next(site.grid.hits(layout.upright(e, n, h-.1, h+.5, .3, .3), 0), None):
                continue
            q = rng.random()
            k = ('fern' if q < .14 else 'bush' if q < .19 else 'flower' if q < .22 else 'grass.green') if not dry else ('flower' if q < .1 else 'scrub' if q < .14 else 'grass.gold')
            list(stand('veg.'+k, turned(e, n, h-.03, rng.uniform(0, 360)) @ Matrix.Scale(rng.uniform(.75, 1.35), 4)))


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
        n = [[float(v) for v in shots[k+1:k+8]] for k in range(0, len(shots), 8)]
        # sown where an eye is near the ground: under it, and a little ahead
        city(id, path, [(a+(d-a)*q, b+(e-b)*q) for a, b, c, d, e, *_ in n if c < 25 for q in (.12,)])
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
