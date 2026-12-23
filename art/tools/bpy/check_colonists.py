"""Check the packed Blender study independently of the generation process."""
from itertools import product

import bpy

scene = bpy.context.scene
bodies = [obj for obj in scene.objects if 'Hair' in obj]
assert len(bodies) == 2
assert not any(i.source == 'FILE' and not i.packed_file for i in bpy.data.images)
for body in bodies:
    assert len(body.parent.data.bones) == 61
    styles = [obj for obj in body.parent.children if 'style_id' in obj]
    assert sorted(obj['style_id'] for obj in styles) == [1, 2]
    for obj in styles:
        assert len(obj.vertex_groups) == 1
        assert all(obj.vertex_groups['head'].weight(v.index) == 1 for v in obj.data.vertices)
        assert all(f.driver.is_valid for f in obj.animation_data.drivers)

for choices in product(range(3), repeat=2):
    for body, choice in zip(bodies, choices):
        body['Hair'] = choice
        body.update_tag()
    bpy.context.view_layer.update()
    for body in bodies:
        for obj in body.parent.children:
            if 'style_id' in obj:
                assert obj.hide_viewport == obj.hide_render == (obj['style_id'] != body['Hair'])
    print('PASS hair selection', choices)
