"""Rest-space sculpt and groom for the two Blender studies, lineup V2 A and B."""
from math import sin, cos, exp, pi, asin
from random import Random

import bpy
from mathutils import Vector


def face(head, female):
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
                   - (z - 1.65)*.03*lid + .0008*lid*(u-eye)/.014)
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
    mesh.update()


def gaze(eyes, female, material):
    """Build smooth eyes from the rig's socket bounds, with parallel visual axes."""
    verts, faces, colors = [], [], []
    eye = material('Hazel' if female else 'Umber', (.6, .54, .47))
    shader = eye.node_tree.nodes['Principled BSDF']
    shader.inputs['Roughness'].default_value = .23
    shader.inputs['Coat Weight'].default_value = .34
    shader.inputs['Coat Roughness'].default_value = .12
    attr = eye.node_tree.nodes.new('ShaderNodeVertexColor')
    attr.layer_name = 'Iris'
    eye.node_tree.links.new(attr.outputs['Color'], shader.inputs['Base Color'])
    iris = (.109, .075, .035) if female else (.079, .039, .019)
    segments = 128
    for side in (-1, 1):
        old = [v.co for v in eyes.data.vertices if v.co.x*side > 0]
        center = Vector([(max(axis)+min(axis))/2 for axis in zip(*old)])
        radius = max(v.z for v in old) - center.z
        # The nasal bridge covers more of the socket than the outer corner.
        # Shift the iris centre towards the temple without rotating the gaze.
        offset = (.00097 if female else .00172)*side
        start = len(verts)
        rng = Random(89+side)
        fibers = [rng.uniform(.56, 1.42) for _ in range(segments)]
        rings = [(.00001, 0), (.00253, 0), (.00274, .49), (.003, .83),
                 (.0036, 1.26), (.0044, 1.04), (.00545, .7), (.00587, .28),
                 (.00619, .19), (.00648, -1)]
        angles = [asin(r/radius) for r, _ in rings]
        rim = angles[-1]
        angles.extend(rim + (pi-.001-rim)*i/48 for i in range(1, 49))
        for j, angle in enumerate(angles):
            r = radius*sin(angle)
            gain = rings[j][1] if j < len(rings) else -1
            for k in range(segments):
                theta = k*2*pi/segments
                x = r*cos(theta)
                z = r*sin(theta)
                # Keep the outer globe seated against the lids.
                shift = max(0, min(1, (1.52-angle)/.9))
                verts.append(center + Vector((x+shift*offset, radius*cos(angle), z+.00020*shift)))
                if gain == 0:
                    color = (.003, .002, .002)
                elif gain > 0:
                    ray = fibers[k]*rng.uniform(.78, 1.24)
                    color = tuple(c*gain*ray*(1-.35*sin(theta)) for c in iris)
                else:
                    shade = 1-.25*min(1,abs(x)/radius)-.2*max(0,sin(theta))
                    color = tuple(c*shade for c in (.66, .61, .55))
                colors.append((*color, 1))
                if j:
                    a = start+j*segments+k
                    b = start+j*segments+(k+1)%segments
                    faces.append((a-segments, b-segments, b, a))
        faces.append(tuple(reversed(range(start, start+segments))))
        faces.append(tuple(range(len(verts)-segments, len(verts))))
    mesh = bpy.data.meshes.new('Eyes')
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(eye)
    paint = mesh.color_attributes.new(name='Iris', type='FLOAT_COLOR', domain='POINT')
    for item, value in zip(paint.data, colors):
        item.color = value
    for poly in mesh.polygons:
        poly.use_smooth = True
    eyes.data = mesh
    eyes.vertex_groups.clear()
    eyes.vertex_groups.new(name='head').add(list(range(len(verts))), 1, 'REPLACE')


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
                z = 1.6485 + (.0061 if female else .0047)*sin(t*pi) + .0015*t
                p = surface(x, z)
                lid.append((x, p.y+.00035, z))
            self.tube(lid, .00052 if female else .00034, 5)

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
    face(body, female)
    gaze(eyes, female, material)
    bpy.context.view_layer.update()
    groom = FaceDetails(female, material)
    groom.details(body, female)
    groom.bind(rig, 'Face accents')
