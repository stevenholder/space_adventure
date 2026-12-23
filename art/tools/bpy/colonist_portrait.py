"""Rest-space sculpt and groom for the two Blender studies, lineup V2 A and B."""
from math import sin, cos, exp, pi
from random import Random

import bpy
from mathutils import Vector


def face(head, eyes, female):
    """Sculpt around the eyes and mouth, keeping the ocular meshes together."""
    mesh = head.data
    paint = mesh.color_attributes.new(name='Flush', type='FLOAT_COLOR', domain='POINT')
    eye = .0306 if female else .0292
    lip = 1.588 if female else 1.583
    for v in mesh.vertices:
        x, y, z = v.co
        if z < 1.54:
            paint.data[v.index].color = (1, 1, 1, 1)
            continue
        u = abs(x)
        sign = 1 if x > 0 else -1

        def spot(cx, cz, w, h):
            return exp(-((u - cx) / w)**2 - ((z - cz) / h)**2)

        front = min(1, max(0, (y - .065) / .038))
        cheek = spot(.044, 1.622, .027, .022) * front
        corner = spot(.025, lip, .016, .012) * front
        nose = spot(.012, 1.613, .015, .010) * front
        lid = spot(eye, 1.65, .021, .012) * front
        # Upper helix sits just below the brow. Keep the lobe near the nose base.
        ear = spot(.079, 1.644, .013, .032) * exp(-((y-.046)/.031)**2)
        jaw = spot(.05, 1.582, .03, .026) * front
        chin = spot(0, 1.557, .034, .016) * front
        ridge = spot(.022, 1.674, .040, .012) * front
        v.co.x += sign * (.001 * cheek - (.004 if female else .001)*jaw - .002*ear
                          + (.003 if female else .006)*corner + (.0004 if female else .0028)*nose)
        v.co.z += ((.002 if female else .004)*corner + .001*cheek + .007*ear
                   + (z - 1.65)*.11*lid + .0008*lid*(u-eye)/.014)
        v.co.y += (.001*cheek - .001*corner - .002*ridge + .003*chin
                   - .002*nose + .002*spot(0, lip, .022, .010)*front)
        # Define the vermilion border, with a shallow cupid's bow and a
        # rounder lower lip. Use rest coordinates so the tint follows the smile.
        dz = z - lip
        height = (.0058 + .0018*exp(-((u-.006)/.004)**2)) if dz > 0 else .008
        radius = (u/.024)**2 + (dz/height)**2
        lips = front * max(0, min(1, (1.32-radius)*1.65))
        blush = .22*cheek + .20*nose + .19*lid + .12*ear
        paint.data[v.index].color = (1-.18*lips, 1-blush-.51*lips, 1-blush-.36*lips, 1)

    mat = head.material_slots[0].material
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    bsdf = nodes['Principled BSDF']
    bsdf.inputs['Subsurface Weight'].default_value = .075
    bsdf.inputs['Subsurface Scale'].default_value = .003
    base = bsdf.inputs['Base Color']
    attr = nodes.new('ShaderNodeVertexColor')
    attr.layer_name = paint.name
    mix = nodes.new('ShaderNodeMixRGB')
    mix.blend_type = 'MULTIPLY'
    mix.inputs[0].default_value = 1
    mix.inputs[1].default_value = base.default_value
    link(attr.outputs['Color'], mix.inputs[2])
    link(mix.outputs[0], base)
    iris = eyes.material_slots[2].material.node_tree
    shader = iris.nodes['Principled BSDF']
    shader.inputs['Roughness'].default_value = .18
    shader.inputs['Coat Weight'].default_value = .45
    color = shader.inputs['Base Color']
    tint = iris.nodes.new('ShaderNodeMixRGB')
    tint.blend_type = 'MULTIPLY'
    tint.inputs[0].default_value = 1
    tint.inputs[2].default_value = (.68, .31, .17, 1) if female else (.52, .38, .27, 1)
    iris.links.new(color.links[0].from_socket, tint.inputs[1])
    iris.links.new(tint.outputs[0], color)
    mesh.update()


class FaceDetails:
    """Build tapered tubes in a transported local frame, weighted to the head."""
    def __init__(self, female, material):
        self.rng = Random(31)
        self.verts, self.faces, self.shades = [], [], []
        base = (.052, .017, .008) if female else (.012, .006, .004)
        self.materials = [material('Chestnut' if female else 'Espresso',
                                   tuple(c * gain for c in base)) for gain in (.52, .85, 1.2, 1.85)]
        for m in self.materials:
            shader = m.node_tree.nodes['Principled BSDF']
            shader.inputs['Roughness'].default_value = .60 if female else .7
            shader.inputs['Specular IOR Level'].default_value = .18 if female else .11
        self.materials.append(material('Freckles', (.40, .158, .078)))
        self.materials.append(material('Lash', (.019, .007, .004)))

    def tube(self, points, radius, shade, sides=6):
        path = list(map(Vector, points))
        start = len(self.verts)
        for j, p in enumerate(path):
            axis = (path[min(j + 1, len(path) - 1)] - path[max(j - 1, 0)]).normalized()
            across = axis.orthogonal().normalized() if j == 0 else axis.cross(up).normalized()
            up = across.cross(axis).normalized()
            r = radius * (.035 + sin(pi * j / (len(path) - 1)) ** .55)
            for k in range(sides):
                a = k * 2 * pi / sides
                self.verts.append(p + r * (cos(a) * across + sin(a) * up))
                if j:
                    v = start + j * sides + k
                    w = start + j * sides + (k + 1) % sides
                    self.faces.append((v - sides, v, w, w - sides))
                    self.shades.append(shade)

    def details(self, head, female):
        def surface(x, z):
            hit, point, _, _ = head.ray_cast((x, .25, z), (0, -1, 0))
            assert hit, (x, z)
            return point
        if female:
            for _ in range(180):
                x = self.rng.uniform(-.056, .056)
                z = self.rng.gauss(1.626, .0063)
                p = surface(x, z)
                r = self.rng.uniform(.00020, .00072)
                self.tube([p + Vector((0, 0, r*i)) for i in (-1, 0, 1)], r, 4)
        eye = .0306 if female else .0292
        for sign in (-1, 1):
            # Build brows from overlapping strokes. Keep them separate from scalp hair.
            for row in range(13):
                line = []
                thick = .0026 if female else .0031
                start = .010 + self.rng.uniform(0, .003) + .003*abs(row/6-1)**2
                end = .052 + self.rng.uniform(-.002, .002)
                for j in range(21):
                    t = j/20
                    x = sign * (start*(1-t) + end*t)
                    z = (1.667 + .004*sin(pi*t) - .002*t
                         + thick*(row/6-1)*(1-t**3) + .0002*sin(5*t+row))
                    line.append(surface(x, z))
                self.tube(line, .00050, self.rng.choice((0, 1, 2)))
            lid = []
            for i in range(21):
                t = i/20
                x = sign * (eye - .014 + .029*t)
                z = 1.6485 + (.0066 if female else .0053)*sin(t*pi) + .0015*t
                p = surface(x, z)
                lid.append((x, p.y+.00035, z))
            self.tube(lid, .00082 if female else .00055, 5)

    def bind(self, rig, name):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.verts, [], self.faces)
        for mat in self.materials:
            mesh.materials.append(mat)
        for face, idx in zip(mesh.polygons, self.shades):
            face.material_index = idx
            face.use_smooth = True
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = rig
        obj.vertex_groups.new(name='head').add(list(range(len(self.verts))), 1, 'REPLACE')
        obj.modifiers.new('Pose', 'ARMATURE').object = rig


def refine(rig, body, eyes, female, material):
    face(body, eyes, female)
    bpy.context.view_layer.update()
    groom = FaceDetails(female, material)
    groom.details(body, female)
    groom.bind(rig, 'Face accents')
