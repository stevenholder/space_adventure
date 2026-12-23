"""Blender 4.5 + MPFB. From art/: blender -b -P tools/bpy/colonist_study.py"""
import math
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))
import human
import colonist_portrait
import colonist_hair

ART = Path(human.ART)
OUT = ART / 'build'
OUT.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def material(name, color, fabric=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color, 1)
    nodes = m.node_tree.nodes
    shader = nodes['Principled BSDF']
    shader.inputs['Base Color'].default_value = m.diffuse_color
    shader.inputs['Roughness'].default_value = .78 if fabric else .64
    if fabric:
        shader.inputs['Sheen Weight'].default_value = .18
        noise = nodes.new('ShaderNodeTexNoise')
        noise.location = (-650, 0)
        noise.inputs['Scale'].default_value = 420
        bump = nodes.new('ShaderNodeBump')
        bump.location = (-350, 0)
        bump.inputs['Distance'].default_value = .0006
        bump.inputs['Strength'].default_value = .45
        link = m.node_tree.links.new
        link(noise.outputs['Fac'], bump.inputs['Height'])
        link(bump.outputs['Normal'], shader.inputs['Normal'])
    return m


skin = material('Warm skin', (.80, .57, .42))
linen = material('Oatmeal jersey', (.76, .62, .45), True)
slate = material('Slate knit', (.044, .068, .099), True)
charcoal = material('Graphite elastic', (.017, .026, .039), True)
gold = material('Amber tape', (.94, .235, .017), True)
binding = material('Rib binding', (.32, .25, .19), True)


def cut(bm, field, values):
    """Trace contours in rest space, interpolating the skin weights at each cut."""
    layer = bm.verts.layers.float.new(field.__name__)
    for v in bm.verts:
        v[layer] = field(v.co)
    for level in values:
        distances = {v: v[layer] - level for v in bm.verts}
        split = {}
        for edge in list(bm.edges):
            a, b = edge.verts
            u, v = distances[a], distances[b]
            if (u < 0) == (v < 0):
                continue
            faces = list(edge.link_faces)
            _, point = bmesh.utils.edge_split(edge, a, u / (u - v))
            for face in faces:
                split.setdefault(face, []).append(point)
        for face, pair in split.items():
            if len(pair) == 2:
                bmesh.utils.face_split(face, *pair)
    return layer


def garment(obj, female):
    bpy.context.view_layer.objects.active = obj
    # Keep the continuous MakeHuman head and neck. Only replace the helper eyes.
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if human.ACTIVE['_eyeball'][v.index]],
                     context='VERTS')
    bm.to_mesh(obj.data)
    bm.free()
    finish = obj.modifiers.new('Finish', 'SUBSURF')
    finish.levels = 1
    bpy.ops.object.modifier_apply(modifier=finish.name)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    # Relax cloth across the chest and seat before tracing the pattern.
    for _ in range(3):
        bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts
            if .77 < v.co.z < 1.43 and abs(v.co.x) < .18],
            factor=.42, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    width = .142 if female else .162

    def opening(p):
        # Curved shoulder straps and deeper neckline at the front.
        x, y, z = p
        arm = width - abs(x) + max(0, 1.44 - z) * .11
        collar = math.hypot(x, (y - .012) * (.74 if y > .012 else 1.03)) - .084
        return min(max(arm, min(1.292 - z, .198 - abs(x))), max(collar, 1.39 - z), 1.503 - z)

    def panel(p):
        return abs(p.x) - (.098 if female else .114) - abs(p.z - 1.16) * .21

    def stripe(p):
        return p.x - (.064 if female else .076) - abs(p.z - 1.16) * .19

    def hem(p):
        return p.z + .06 * abs(p.x)

    cut(bm, lambda p: p.z, [1.014, 1.043, 1.047, 1.052])
    leg = cut(bm, hem, [.752, .766, .77])
    neck = cut(bm, opening, [0, .012])
    side = cut(bm, panel, [-.003, 0])
    tape = cut(bm, stripe, [0, .009])
    for m in (skin, linen, slate, charcoal, gold, binding):
        obj.data.materials.append(m)
    for f in bm.faces:
        p = f.calc_center_median()
        def value(layer):
            return sum(v[layer] for v in f.verts) / len(f.verts)
        z = p.z
        index = 0
        if abs(p.x) < .235 and value(leg) > .752 and z < 1.052:
            index = 3 if z > 1.014 or value(leg) < .766 or value(side) > 0 else 2
            if 1.043 < z < 1.047 or (.766 < value(leg) < .77 and p.x > 0):
                index = 4
        elif z >= 1.052 and value(neck) > 0 and abs(p.x) < .215:
            index = 5 if value(neck) < .012 else 2 if value(side) > 0 else 1
            if -.003 < value(side) < 0 and value(neck) >= .012:
                index = 5
            if 0 < value(tape) < .009 and value(neck) >= .012:
                index = 4
        f.material_index = index
        f.smooth = True
    bm.normal_update()
    for v in bm.verts:
        ids = {f.material_index for f in v.link_faces}
        if 0 not in ids:
            z = v.co.z
            # Shallow tension folds where jersey tucks into the elastic.
            fold = .002 * math.sin(130 * z + 22 * v.co.x) * math.exp(-((z - 1.105) / .055)**2)
            v.co += v.normal * (.005 + fold)
    bm.to_mesh(obj.data)
    bm.free()


def load(relative):
    before = set(scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(ART / relative))
    return [o for o in scene.objects if o not in before]


def colonist(female, offset):
    key = 'char.player.f' if female else 'char.player'
    human.ACTIVE.clear()
    human.ACTIVE.update(human.VARIANTS[key])
    human.ACTIVE['_id'] = key
    body, source, _ = human.make_human(decimate=False)
    body.parent = None
    bpy.data.objects.remove(source, do_unlink=True)
    garment(body, female)
    objects = load('chars/player_f.glb' if female else 'chars/player.glb')
    rig = next(o for o in objects if o.type == 'ARMATURE')
    head = next(o for o in objects if o.name.split('.')[0] == 'head' and o.type == 'MESH')
    for o in objects:
        if o not in (head, rig):
            bpy.data.objects.remove(o, do_unlink=True)
    tint = (.76, .427, .276) if female else (.265, .124, .065)
    dermis = material('Complexion', tuple(a * b for a, b in zip((.85, .67, .54), tint)))
    body.material_slots[0].material = dermis
    # Keep the original eye bounds to locate the sockets.
    bm = bmesh.new()
    bm.from_mesh(head.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index < 2], context='FACES')
    bm.to_mesh(head.data)
    bm.free()
    head.name = key + ' eyes'
    # Ray casts for brows, freckles and curls must sample the rest surface.
    rig.data.pose_position = "REST"
    bpy.context.view_layer.update()
    colonist_portrait.refine(rig, body, head, female, material)
    body.name = key + ' • foundation'
    colonist_hair.hairstyles(rig, body, female)
    rig.data.pose_position = "POSE"
    body.parent = rig
    body.modifiers.new('Pose', 'ARMATURE').object = rig

    rig.animation_data.use_nla = False
    rig.animation_data.action = None
    for bone in rig.pose.bones:
        bone.matrix_basis = human.Matrix.Identity(4)
    human.update()
    human.arms_down(rig)
    for side, sign in [('l', -1), ('r', 1)]:
        human.aim(rig, 'upperarm_' + side, (.25 * sign, .02, -1))
    rig.rotation_mode = 'XYZ'
    rig.rotation_euler.z = .26 if female else -.14
    rig.location.x = offset
    rig.name = key + ' • study'
    print(body.name, len(body.data.polygons))


colonist(True, .42)
colonist(False, -.42)
scene.frame_set(2)
bpy.ops.mesh.primitive_plane_add(size=200)
bpy.context.object.data.materials.append(material('Deck', (.19, .26, .34)))


def aim(o, at):
    o.rotation_euler = (Vector(at) - o.location).to_track_quat('-Z', 'Y').to_euler()


for pos, color, power, size in [
        ((2.6, 2.3, 3.5), (1, .81, .64), 260, 2.2),
        ((-2, 2, 2), (.64, .8, 1), 75, 2),
        ((-1, -1, 2.8), (1, .88, .68), 205, 1.8)]:
    bpy.ops.object.light_add(type='AREA', location=pos)
    light = bpy.context.object
    light.data.energy, light.data.color, light.data.size = power, color, size
    aim(light, (0, 0, 1))
# Small near-camera softbox gives a consistent reflection in the corneas.
bpy.ops.object.light_add(type='AREA', location=(.66, 2.3, 2.15))
catchlight = bpy.context.object
aim(catchlight, (0, 0, 1.65))
catchlight.data.shape = 'DISK'
catchlight.data.size = .24
catchlight.data.energy = 13
catchlight.data.diffuse_factor = 0
scene.world = bpy.data.worlds.new('Studio')
scene.world.color = (.15, .19, .25)
bpy.ops.object.camera_add(location=(0, 6, 1.12))
scene.camera = bpy.context.object
aim(scene.camera, (0, 0, .92))
scene.camera.data.type = 'ORTHO'
scene.camera.data.ortho_scale = 2.04
scene.render.engine = 'CYCLES'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.cycles.samples = 16
scene.cycles.use_denoising = True
scene.render.resolution_x = 1380
scene.render.resolution_y = 1536
scene.render.filepath = str(OUT / 'pair.png')
for o in scene.objects:
    if o.type == 'ARMATURE':
        o.hide_set(True)
    if o.type == 'MESH':
        assert o.data.validate(verbose=True) is False, o.name
        print(o.name, 'triangles', sum(len(p.vertices) - 2 for p in o.data.polygons))
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.region_3d.view_perspective = 'CAMERA'
            space.overlay.show_overlays = False
            space.shading.color_type = 'MATERIAL'
bpy.ops.object.select_all(action='DESELECT')
active = scene.objects['char.player.f • foundation']
active.select_set(True)
bpy.context.view_layer.objects.active = active
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'colonists.blend'), compress=True)
bpy.ops.render.render(write_still=True)

for o in scene.objects:
    if o.type == 'ARMATURE':
        o.rotation_euler.z += math.pi
scene.render.filepath = str(OUT / 'pair-back.png')
bpy.ops.render.render(write_still=True)


# Bring the rigs closer only for the portrait plate, after saving the full scene.
for o in scene.objects:
    if o.type == 'ARMATURE':
        o.rotation_euler.z -= math.pi
        o.location.x *= .45
scene.camera.location = (0, 5, 1.634)
aim(scene.camera, (0, 0, 1.634))
scene.camera.data.ortho_scale = .765
scene.cycles.samples = 32
scene.render.resolution_x = 1728
scene.render.resolution_y = 930
scene.render.filepath = str(OUT / 'portraits.png')
bpy.ops.render.render(write_still=True)


# Exercise the wardrobe on both heads. Check visibility in viewport and render.
bodies = [o for o in scene.objects if 'Hair' in o]
assert len(bodies) == 2
for plate, choices in [('swapped', (2, 1)), ('styles', (3, 4)), ('styles-swapped', (4, 3)),
                       ('bare', (0, 0)), ('profile', (0, 0))]:
    for body in bodies:
        body['Hair'] = choices[0 if '.f ' in body.name else 1]
        body.update_tag()
        if plate in ('bare', 'profile'):
            body.parent.rotation_euler.z = 0 if plate == 'bare' else math.pi/2
    bpy.context.view_layer.update()
    for body in bodies:
        styles = [o for o in body.parent.children if 'style_id' in o]
        assert sorted(o['style_id'] for o in styles) == [1, 2, 3, 4]
        for obj in styles:
            assert obj.hide_viewport == obj.hide_render == (obj['style_id'] != body['Hair'])
    scene.cycles.samples = 32 if any(choices) else 16
    scene.camera.location.z = 1.664 if plate.startswith('styles') else 1.634
    scene.render.filepath = str(OUT / (plate + '.png'))
    bpy.ops.render.render(write_still=True)
