"""Pictures of a whole place of the frontier: its site file, the kits' pieces, and its true ground.

Blender 4.5 -b --python art/tools/bpy/frontier_site.py -- SITE.json GROUND OUTDIR NAME=eyeE,eyeN,eyeH/atE,atN,atH[/fov[/sun elevation,azimuth]] ...
    [--size 1600x900] [--samples 48]
GROUND.h and GROUND.w: heights of land and of water over the node, 401 x 401 float32, every 2 m from
400 m west and south of it (art/tools/sites/heights.mjs writes them). Places and heights in metres east,
north and up. The far hills and the people (plain figures) are only for the picture.
"""
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from frontier_look import art, bring, camera, daylight, plain, shoot

args = sys.argv[sys.argv.index('--')+1:]
opt = {a[2:].split('=')[0]: a.split('=')[1] for a in args if a.startswith('--')}
SITE, GROUND, OUT, *views = [a for a in args if not a.startswith('--')]
R, STEP = 400, 2.
site = json.loads(Path(SITE).read_text())


def mesh(name, verts, faces, mat, color=None, smooth=True):
    m = bpy.data.meshes.new(name)
    m.from_pydata(verts, [], faces)
    if color is not None:
        a = m.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
        a.data.foreach_set('color', np.hstack([color, np.ones((len(color), 1))]).astype('f').ravel())
    m.polygons.foreach_set('use_smooth', [smooth]*len(m.polygons))
    m.materials.append(mat)
    o = bpy.data.objects.new(name, m)
    bpy.context.collection.objects.link(o)
    return o


def noise(x, y, f, seed=0):
    """Smooth noise in 0..1 over arrays."""
    x, y = x*f+seed*17.3, y*f+seed*9.1
    i, j = np.floor(x), np.floor(y)
    u, v = x-i, y-j
    u, v = u*u*(3-2*u), v*v*(3-2*v)
    r = lambda a, b: np.modf(np.sin(a*127.1+b*311.7+seed*74.7)*43758.5453)[0] % 1
    return (r(i, j)*(1-u)+r(i+1, j)*u)*(1-v)+(r(i, j+1)*(1-u)+r(i+1, j+1)*u)*v


def painted(name, bump=.25, rough=.95):
    m = plain(name, (1, 1, 1), rough)
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    c = nt.nodes.new('ShaderNodeVertexColor')
    c.layer_name = 'Col'
    n, b, mix = nt.nodes.new('ShaderNodeTexNoise'), nt.nodes.new('ShaderNodeBump'), nt.nodes.new('ShaderNodeMixRGB')
    n.inputs['Scale'].default_value, n.inputs['Detail'].default_value = 1.3, 8
    g = nt.nodes.new('ShaderNodeNewGeometry')
    nt.links.new(g.outputs['Position'], n.inputs['Vector'])
    b.inputs['Strength'].default_value = bump
    nt.links.new(n.outputs['Fac'], b.inputs['Height'])
    nt.links.new(b.outputs['Normal'], p.inputs['Normal'])
    mix.blend_type, mix.inputs['Fac'].default_value = 'OVERLAY', .55
    nt.links.new(c.outputs['Color'], mix.inputs['Color1'])
    nt.links.new(n.outputs['Fac'], mix.inputs['Color2'])
    nt.links.new(mix.outputs['Color'], p.inputs['Base Color'])
    return m


def land():
    raw = np.fromfile(GROUND+'.h', 'f4').reshape(401, 401).astype(float)
    n = 1201
    axis = np.linspace(-R, R, n)
    E, N = np.meshgrid(axis, axis)
    q = np.clip((axis+R)/STEP, 0, 399.999)
    i, f = q.astype(int), q % 1
    row = raw[i]*(1-f)[:, None]+raw[i+1]*f[:, None]
    H = row[:, i]*(1-f)+row[:, i+1]*f
    gy, gx = np.gradient(H, axis[1]-axis[0])
    slope = np.hypot(gx, gy)
    big, mid, small = noise(E, N, .018, 1), noise(E, N, .07, 2), noise(E, N, .6, 3)
    col = np.zeros((n, n, 3))+(.235, .165, .055)                     # gold grass
    col += ((big-.5)*.10+(mid-.5)*.06+(small-.5)*.05)[..., None]*(1, .95, .5)
    def lay(c, w):
        col[:] = col*(1-w[..., None])+np.array(c)*w[..., None]
    lay((.07, .10, .03), np.clip((noise(E, N, .03, 7)-.55)*4, 0, .8))
    lay((.20, .09, .26), np.clip((noise(E, N, .045, 5)-.66)*9, 0, .8)*np.clip((small-.25)*3, 0, 1))   # heather
    lay((.10, .095, .085), np.clip((slope-.5)*4, 0, 1))             # rock where it is steep
    H = H-np.clip((slope-.9)*1.5, 0, 1.2)*(noise(E, N, .23, 9))      # and it is broken there
    d = np.full((n, n), 1e9)
    links = json.loads((art.parent/'server/data/frontier/layouts.json').read_text()).get(site['id'], {}).get('links', {})
    ways = {frozenset((w['a'], w['b'])): w['type'] for w in json.loads((art.parent/'server/data/frontier/world.json').read_text())['edges']}
    net = [(dict(road=12, track=7).get(ways.get(frozenset((site['id'], to))), 2.5), pts) for to, pts in links.items()]
    roads = [(r['width'], r['points']) for r in site['roads']]+(net if site['id'] != 'C0' else [(13, [[-400, 0], [-124, 0]]), (13, [[124, 0], [146, 0], [198, -41], [214, -41]]), (13, [[332, -41], [400, -41]]), (3, [[0, 119], [0, 225], [29, 331]])])
    line = np.full((n, n), 1e9)
    for w, pts in roads:
        for a, b in zip(pts, pts[1:]):
            dx, dy = b[0]-a[0], b[1]-a[1]
            t = np.clip(((E-a[0])*dx+(N-a[1])*dy)/(dx*dx+dy*dy or 1), 0, 1)
            q = np.hypot(E-a[0]-dx*t, N-a[1]-dy*t)
            d = np.minimum(d, q-w/2)
            if w > 5:
                line = np.minimum(line, q)
    lay((.16, .13, .09), np.clip(1.4-d, 0, 1)*.9)
    lay((.085, .083, .08), np.clip(.5-d, 0, 1))
    lay((.55, .32, .04), (np.abs(line) < .34)*.8)
    if site['id'] == 'C0':
        lay((.13, .12, .10), (np.hypot(E, N) < 149)*np.clip(d, 0, 1)*.55*(mid > .35))
    v = np.dstack([-E, N, H]).reshape(-1, 3)
    k = np.arange((n-1)*(n-1))
    a = k//(n-1)*n+k % (n-1)
    faces = np.stack([a, a+n, a+n+1, a+1], 1)
    return mesh('land', v.tolist(), faces.tolist(), painted('land'), col.reshape(-1, 3))


def backdrop(sea):
    """Water to the horizon and hills round it."""
    w = plain('water', (.004, .10, .115), .06)
    nt = w.node_tree
    p = nt.nodes['Principled BSDF']
    n, b, g = nt.nodes.new('ShaderNodeTexNoise'), nt.nodes.new('ShaderNodeBump'), nt.nodes.new('ShaderNodeNewGeometry')
    n.inputs['Scale'].default_value, n.inputs['Detail'].default_value = .22, 5
    b.inputs['Strength'].default_value, b.inputs['Distance'].default_value = .22, 1
    nt.links.new(g.outputs['Position'], n.inputs['Vector'])
    nt.links.new(n.outputs['Fac'], b.inputs['Height'])
    nt.links.new(b.outputs['Normal'], p.inputs['Normal'])
    mesh('sea', [(-6000, -6000, sea), (6000, -6000, sea), (6000, 6000, sea), (-6000, 6000, sea)], [(0, 1, 2, 3)], w)
    na, nr = 360, 60
    A, Q = np.meshgrid(np.linspace(0, math.tau, na, False), np.linspace(0, 1, nr))
    r = 398*np.maximum(1, 1)+Q**1.6*5200
    # begin at the edge of the land there is
    edge = 398/np.maximum(np.abs(np.sin(A)), np.abs(np.cos(A)))
    r = edge+Q**1.6*5200
    X, Y = r*np.sin(A), r*np.cos(A)
    north = np.clip((np.cos(A)+.45)*1.3, 0, 1)
    h = Q**1.3*north*(520*noise(X, Y, .0011, 3)+240*noise(X, Y, .003, 4)+90*noise(X, Y, .009, 6)+40*noise(X, Y, .03, 8)*Q)
    h = h*np.clip(Q*3, 0, 1)-(1-north)*60*np.clip(Q*12, 0, 1)
    raw = np.fromfile(GROUND+'.h', 'f4').reshape(401, 401).astype(float)
    ie, jn = np.clip((X+R)/STEP, 0, 400).astype(int), np.clip((Y+R)/STEP, 0, 400).astype(int)
    h += raw[jn, ie]*np.clip(1-Q*4, 0, 1)
    snow, rocky = np.clip((h-330+60*noise(X, Y, .02, 2))/60, 0, 1)[..., None], np.clip((h-150)/160, 0, 1)[..., None]
    col = np.array((.25, .18, .06))*(1-rocky)+np.array((.13, .125, .12))*rocky
    col = col*(1-snow)+.8*snow
    v = np.dstack([-X, Y, h]).reshape(-1, 3)
    faces = [(j*na+i, j*na+(i+1) % na, (j+1)*na+(i+1) % na, (j+1)*na+i) for j in range(nr-1) for i in range(na)]
    mesh('hills', v.tolist(), faces, painted('hills'), col.reshape(-1, 3))


def stand():
    rows = {r['id']: r for r in json.loads((art/'manifest.json').read_text())['assets']}
    have = {}
    for p in site['put']:
        if p['id'] not in have:
            objs = bring(art/rows[p['id']]['file'])
            have[p['id']] = [(o.data, o.matrix_world.copy()) for o in objs]
            for o in objs:
                bpy.data.objects.remove(o)
        m = Matrix.Translation((-p['east'], p['north'], p['height'])) @ Matrix.Rotation(math.radians(p['yaw']), 4, 'Z')
        for data, w in have[p['id']]:
            o = bpy.data.objects.new(p['id'], data)
            o.matrix_world = m @ w
            bpy.context.collection.objects.link(o)
    print('SITE', len(site['put']), 'pieces of', len(have), 'kinds')


def folk():
    """Plain figures where people stand, for the scale."""
    skin = plain('skin', (.35, .2, .13))
    kinds = []
    for i, (top, legs) in enumerate((((.05, .1, .3), (.05, .05, .06)), ((.6, .22, .03), (.07, .07, .08)), ((.5, .45, .36), (.09, .07, .05)))):
        verts, faces, mats = [], [], []
        def box(x, y, z, w, d, h, m):
            k = len(verts)
            verts.extend((x+a*w/2, y+b*d/2, z+c*h/2) for c in (-1, 1) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)))
            for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
                faces.append([k+j for j in f])
                mats.append(m)
        for s in (-1, 1):
            box(s*.11, s*.12, .43, .17, .2, .86, 1)
            box(s*.29, -s*.08, 1.15, .12, .16, .62, 0)
        box(0, 0, 1.15, .44, .26, .62, 0)
        box(0, 0, 1.64, .2, .22, .26, 2)
        m = bpy.data.meshes.new(f'figure{i}')
        m.from_pydata(verts, [], faces)
        for c in (plain(f'top{i}', top), plain(f'legs{i}', legs), skin):
            m.materials.append(c)
        m.polygons.foreach_set('material_index', mats)
        kinds.append(m)
    k = 0
    for p in site['people']:
        ways = [[p['east'], p['north'], p['height']]]+p.get('route', [])
        for i, (e, n, h) in enumerate(ways[:4]):
            o = bpy.data.objects.new('figure', kinds[k % 3])
            o.location, o.rotation_euler = (-e, n, h+.1), (0, 0, k*2.1)
            bpy.context.collection.objects.link(o)
            k += 1


bpy.ops.wm.read_factory_settings(use_empty=True)
daylight(38, 215)
bpy.context.scene.cycles.samples = int(opt.get('samples', 48))
land()
backdrop(min((c['water'] for c in site['cut'] if 'water' in c), default=-200))
stand()
folk()
w, h = (int(v) for v in opt.get('size', '1600x900').split('x'))
sky = next(n for n in bpy.context.scene.world.node_tree.nodes if n.type == 'TEX_SKY')
for v in views:
    name, rest = v.split('=')
    eye, at, *more = rest.split('/')
    eye, at = ([float(x) for x in q.split(',')] for q in (eye, at))
    camera((-eye[0], eye[1], eye[2]), (-at[0], at[1], at[2]), float(more[0]) if more else 50, 12000)
    el, az = (float(x) for x in more[1].split(',')) if len(more) > 1 else (38, 215)
    sky.sun_elevation, sky.sun_rotation = math.radians(el), math.radians(az)
    bpy.context.scene.view_settings.exposure = float(opt.get('ev', 0))
    shoot(Path(OUT)/f'{name}.jpg', w, h)
    print('VIEW', name)
