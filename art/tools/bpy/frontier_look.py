"""Pictures of the frontier's pieces in day light, to judge them by eye.

Blender 4.5 -b --python art/tools/bpy/frontier_look.py -- OUT.jpg [--az 35] [--el 22] [--size 1000]
    [--solids] [--cut Z] [--eye X,Y,Z --at X,Y,Z] [--fov 45] [--ev 0] ID [ID ...]
Pieces stand side by side, a 1.8 m figure beside them. az 0 looks at the front, el from above.
--solids draws the solids over them; --cut takes off all above Z, to look into a building.
--eye and --at (metres in Blender's frame) stand in or before the piece instead.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cycles_gpu import cycles_device

art = Path(__file__).resolve().parents[2]


def daylight(elevation=38, azimuth=215, strength=.2):
    """A sun and a sky; azimuth as `turn`: where the sun stands, clockwise from +Y."""
    sc = bpy.context.scene
    sc.world = sc.world or bpy.data.worlds.new('sky')
    sc.world.use_nodes = True
    nt = sc.world.node_tree
    sky = nt.nodes.new('ShaderNodeTexSky')
    sky.sky_type, sky.sun_elevation, sky.sun_rotation = 'NISHITA', math.radians(elevation), math.radians(azimuth)
    sky.sun_disc = True
    sky.sun_size = math.radians(1.2)
    bg = nt.nodes['Background']
    bg.inputs['Strength'].default_value = strength
    nt.links.new(sky.outputs[0], bg.inputs[0])
    sc.render.engine = 'CYCLES'
    cycles_device(sc)
    sc.cycles.samples = 48
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 5
    sc.cycles.transparent_max_bounces = 64      # leaves stand behind leaves
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.image_settings.quality = 88


def camera(eye, at, fov=45., clip=5000):
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    bpy.context.collection.objects.link(cam)
    cam.location = eye
    cam.rotation_mode = 'QUATERNION'
    cam.rotation_quaternion = (Vector(at)-Vector(eye)).to_track_quat('-Z', 'Y')
    cam.data.angle, cam.data.clip_end, cam.data.clip_start = math.radians(fov), clip, .05
    bpy.context.scene.camera = cam
    return cam


def shoot(out, w=1000, h=None):
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = w, h or round(w*.66)
    sc.render.filepath = str(Path(out).resolve())
    bpy.ops.render.render(write_still=True)


def bring(path):
    """The mesh objects of a glb, in Blender's frame as built."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    new = [o for o in bpy.data.objects if o not in before]
    return [o for o in new if o.type == 'MESH']


def plain(name, rgb, rough=.9, alpha=1.):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value, p.inputs['Roughness'].default_value = (*rgb, 1), rough
    p.inputs['Alpha'].default_value = alpha
    return m


def main():
    a = argparse.ArgumentParser()
    a.add_argument('out')
    a.add_argument('ids', nargs='+')
    a.add_argument('--az', type=float, default=35)
    a.add_argument('--el', type=float, default=22)
    a.add_argument('--size', type=int, default=1000)
    a.add_argument('--fov', type=float, default=40)
    a.add_argument('--ground', type=float, default=0, help='height of the ground; under -3 it is water')
    a.add_argument('--solids', action='store_true')
    a.add_argument('--cut', type=float)
    a.add_argument('--eye')
    a.add_argument('--at')
    a.add_argument('--ev', type=float, default=0, help='brighter by so many stops, for a look inside')
    o = a.parse_args(sys.argv[sys.argv.index('--')+1:])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    daylight()
    bpy.context.scene.view_settings.exposure = o.ev
    rows = {r['id']: r for r in json.loads((art/'manifest.json').read_text())['assets']}
    x, lo, hi = 0., Vector((1e9,)*3), Vector((-1e9,)*3)
    for i in o.ids:
        objs = bring(art/rows[i]['file'])
        pts = [q.matrix_world @ v.co for q in objs for v in q.data.vertices]
        l, h = Vector([min(p[k] for p in pts) for k in range(3)]), Vector([max(p[k] for p in pts) for k in range(3)])
        dx = Vector((x-l.x, 0, 0)) if len(o.ids) > 1 else Vector()
        x += h.x-l.x+max(1.5, .15*(h.x-l.x))
        for q in objs:
            q.location += dx
            if o.cut is not None:
                bpy.context.view_layer.objects.active = q
                import bmesh
                bm = bmesh.new()
                bm.from_mesh(q.data)
                bmesh.ops.bisect_plane(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:], plane_co=(0, 0, o.cut), plane_no=(0, 0, 1), clear_outer=True)
                bm.to_mesh(q.data)
        if o.solids:
            red, blue, G = plain('solid', (1, .1, .05), alpha=.3), plain('tread', (.05, .3, 1), alpha=.5), Matrix(((-1, 0, 0), (0, 0, 1), (0, 1, 0)))
            for s in json.loads((art/rows[i]['file'].replace('.glb', '.solids.json')).read_text())['solids']:
                bpy.ops.mesh.primitive_cube_add(size=2)
                c = bpy.context.object
                qx, qy, qz, qw = s['quat']
                r = G.transposed() @ Quaternion((qw, qx, qy, qz)).to_matrix() @ G
                c.matrix_world = Matrix.Translation(G.transposed() @ Vector(s['center'])+dx) @ r.to_4x4() @ Matrix.Diagonal((s['half'][0]+.01, s['half'][2]+.01, s['half'][1]+.01, 1))
                c.data.materials.append(blue if s['kind'] == 'tread' else red)
        lo = Vector(map(min, lo, l+dx))
        hi = Vector(map(max, hi, h+dx))
    bpy.ops.mesh.primitive_plane_add(size=4000, location=(0, 0, o.ground))
    bpy.context.object.data.materials.append(plain('ground', (.12, .105, .07) if o.ground > -3 else (.02, .16, .17)))
    if not o.eye:
        bpy.ops.mesh.primitive_cylinder_add(radius=.22, depth=1.8, location=(lo.x-.8, hi.y+.3, .9))
        bpy.context.object.data.materials.append(plain('figure', (.8, .25, .05)))
    lo.z = max(lo.z, o.ground)
    mid, r = (lo+hi)/2, (hi-lo).length/2
    if o.eye:
        camera([float(v) for v in o.eye.split(',')], [float(v) for v in o.at.split(',')], o.fov)
    else:
        az, el = math.radians(o.az), math.radians(o.el)
        far = r/math.sin(math.radians(o.fov)/2)*.92
        camera(mid+Vector((math.sin(az)*math.cos(el), math.cos(az)*math.cos(el), math.sin(el)))*far, mid, o.fov)
    shoot(o.out, o.size)


if __name__ == '__main__':
    main()
