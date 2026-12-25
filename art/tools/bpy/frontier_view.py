"""Pictures of a frontier kit's pieces, and of a whole site laid out from its JSON, in daylight.

  blender -b --python art/tools/bpy/frontier_view.py -- sheet OUT.jpg ID [ID ...]
  blender -b --python art/tools/bpy/frontier_view.py -- piece OUT.jpg ID X Y Z  AT_X AT_Y AT_Z [lens]

X, Y and Z are metres in Blender's axes round the piece.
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
