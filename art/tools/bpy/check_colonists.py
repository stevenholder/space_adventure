"""Check the packed Blender study independently of the generation process."""
from itertools import product

import bpy
from mathutils import Quaternion, Vector

scene = bpy.context.scene
bodies = [obj for obj in scene.objects if 'Hair' in obj]
assert len(bodies) == 2
assert not any(i.source == 'FILE' and not i.packed_file for i in bpy.data.images)
for body in bodies:
    assert len(body.parent.data.bones) == 61
    styles = [obj for obj in body.parent.children if 'style_id' in obj]
    assert sorted(obj['style_id'] for obj in styles) == [1, 2, 3, 4]
    strands = [obj for obj in body.parent.children if 'strand_style' in obj]
    assert sorted(obj['strand_style'] for obj in strands) == [1, 2, 3, 4]
    for obj in strands:
        assert obj.type == 'CURVES' and len(obj.data.curves) > 0
        assert obj.parent_type == 'BONE' and obj.parent_bone == 'head'
        assert 'radius' in obj.data.attributes
        assert all(f.driver.is_valid for f in obj.animation_data.drivers)
    for obj in styles:
        assert len(obj.vertex_groups) == 1
        assert all(obj.vertex_groups['head'].weight(v.index) == 1 for v in obj.data.vertices)
        assert all(f.driver.is_valid for f in obj.animation_data.drivers)


# Sample the visible area through each eyelid opening from straight ahead.
# A single horizontal scan would bias the result toward the outer corner.
for body in bodies:
    eyes = next(o for o in body.parent.children if o.name.endswith(' eyes'))
    mesh = eyes.data
    paint = mesh.color_attributes['Iris'].data
    for sign in (-1, 1):
        pupil = [v.co for v in mesh.vertices if v.co.x*sign > 0 and paint[v.index].color[0] < .004]
        center = sum(pupil, Vector()) / len(pupil)
        opening = []
        for row in range(-18, 19):
            for column in range(125):
                x = sign*(.01 + column*.00032)
                ray = ((x, .25, center.z + row*.0004), (0, -1, 0))
                hit, point, _, _ = eyes.ray_cast(*ray)
                skin, surface, _, _ = body.ray_cast(*ray)
                if hit and (not skin or point.y > surface.y):
                    opening.append(x)
        assert opening, (body.name, sign)
        offset = center.x - sum(opening)/len(opening)
        assert abs(offset) < .0008, (body.name, sign, offset)
        print('PASS horizontal pupil offset', body.name, sign, round(offset*1000, 2), 'mm')


for choices in product(range(5), repeat=2):
    for body, choice in zip(bodies, choices):
        body['Hair'] = choice
        body.update_tag()
    bpy.context.view_layer.update()
    for body in bodies:
        for obj in body.parent.children:
            style = obj.get('strand_style', obj.get('style_id'))
            if style is not None:
                assert obj.hide_viewport == obj.hide_render == (style != body['Hair'])
    print('PASS hair selection', choices)


# Verify that the curves' rigid bone parenting matches the deformed scalp.
for body in bodies:
    rig = body.parent
    bone = rig.pose.bones['head']
    original = bone.matrix_basis.copy()
    for style in range(1, 5):
        body['Hair'] = style
        body.update_tag()
        cap = next(o for o in rig.children if o.get('style_id') == style)
        hair = next(o for o in rig.children if o.get('strand_style') == style)
        for angle in (-.63, 0, .63):
            turn = Quaternion((0, 1, 0), angle).to_matrix().to_4x4()
            bone.matrix_basis = original @ turn
            bpy.context.view_layer.update()
            deps = bpy.context.evaluated_depsgraph_get()
            scalp = cap.evaluated_get(deps)
            strands = hair.evaluated_get(deps)
            error = max((scalp.matrix_world @ v.co -
                         strands.matrix_world @ cap.data.vertices[v.index].co).length
                        for v in scalp.data.vertices)
            assert error < 1e-5, (body.name, style, angle, error)
        print('PASS hair alignment', body.name, style)
    bone.matrix_basis = original
