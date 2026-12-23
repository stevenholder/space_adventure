"""Rest-space sculpt and groom for the two Blender studies, lineup V2 A and B."""
from math import sin, cos, exp, pi, sqrt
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
        u = abs(x)
        sign = 1 if x > 0 else -1

        def spot(cx, cz, w, h):
            return exp(-((u - cx) / w)**2 - ((z - cz) / h)**2)

        front = min(1, max(0, (y - .065) / .038))
        cheek = spot(.044, 1.624, .026, .021) * front
        corner = spot(.027, lip, .015, .014) * front
        lips = spot(0, lip, .025, .009) * front
        nose = spot(.012, 1.613, .014, .009) * front
        lid = spot(eye, 1.65, .021, .012) * front
        jaw = spot(.05, 1.578, .03, .026) * front
        v.co.x += sign * (.0024 * cheek - .005 * jaw + (.003 if female else .007) * corner
                          + (.0004 if female else .0028) * nose)
        v.co.z += ((.0012 if female else .003) * corner + .0025 * cheek
                   - (z - 1.65) * .08 * lid + .00065 * lid * (u - eye) / .014)
        v.co.y += .0024 * cheek - .0025 * corner - .0007 * nose
        blush = .22 * cheek + .20 * nose + .14 * lid
        # Graduate short hair into the temple without a separate helmet-shaped cap.
        height = 1.633 + .064 * max(0, min(1, (y - .054) / .063))
        fade = min(1, max(0, (z - height + .008) / .034))
        fade = fade * fade * (3 - 2 * fade)
        if z < 1.66 and u > .063 and .004 < y < .073:
            fade = 0
        dye = 1 - (.96 if female else .98) * fade
        paint.data[v.index].color = ((1 - .20 * lips) * dye, (1 - blush - .44 * lips) * dye,
                                     (1 - blush - .34 * lips) * dye, 1)

    mat = head.material_slots[1].material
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
    link(base.links[0].from_socket, mix.inputs[1])
    link(attr.outputs['Color'], mix.inputs[2])
    link(mix.outputs[0], base)
    iris = head.material_slots[2].material.node_tree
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


class Groom:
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
        self.materials.append(material('Freckles', (.33, .105, .047)))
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

    def wave(self, controls, radius):
        """A curved centre lock with smaller ridges following its flow."""
        a, b, c, d = map(Vector, controls)
        path = []
        swing = self.rng.uniform(-.012, .012)
        for i in range(21):
            t = i / 20
            p = a*(1-t)**3 + b*3*t*(1-t)**2 + c*3*t*t*(1-t) + d*t**3
            path.append(p + Vector((swing*sin(2*pi*t), swing*sin(pi*t), swing*sin(3*pi*t))))
        self.tube(path, radius, self.rng.choice([0, 1, 1, 2]), 9)
        for n in range(7):
            line = []
            phase = n * 2 * pi / 7
            for i, p in enumerate(path):
                t = i / 20
                angle = phase + 2*t
                delta = Vector((cos(angle), sin(angle), cos(angle + .8)))
                line.append(p + delta * radius * (.95 * sin(t*pi)**.55 + .1*t))
            self.tube(line, radius * self.rng.uniform(.075, .21), self.rng.randrange(4), 4)

    def waves(self):
        # Asymmetric part, temple waves and a turned-out nape.
        rand = self.rng.uniform
        for j in range(46):
            a = 1.12 + j * (2*pi - 2.24) / 45
            x, y = sin(a), cos(a)
            h = rand(1.57, 1.635) + .034 * max(y, 0)
            self.wave([(.042*x, .04+.064*y, 1.749),
                       (.132*x+.032*y, .04+.15*y-.032*x, 1.686),
                       (.066*x-.037*y, .04+.08*y+.037*x, h+.016),
                       (.110*x+.032*y, .04+.118*y, h+.010)], rand(.011, .019))
        for sign in (-1, 1):
            for j in range(16):
                f = j / 15
                y = .111 - .16*f
                lift = rand(.0, .022)
                self.wave([(-.033, y, 1.725-.014*f),
                           (-.029 + sign*.05, y+.038, 1.817+lift-.03*f),
                           (sign*.096, y+.041, 1.707+lift-.04*f),
                           (sign*rand(.086, .113), y-.014, rand(1.64, 1.704))], rand(.011, .016))
        for j in range(14):
            y = .122 - j*.011
            self.wave([(-.035, y, 1.733), (-.020, y+.023, 1.807),
                       (.053, y+.01, 1.784), (.090, y-.034, 1.701)], rand(.011, .016))
        for j in range(10):
            f = j / 10
            self.wave([(-.036, .126, 1.705),
                       (.006, .169, 1.786-.032*f),
                       (.054, .126+.03*f, 1.694-.023*f),
                       (.107, .085+.04*f, 1.711-.052*f)], rand(.005, .009))

        for sign in (-1, 1):
            for j in range(15):
                y = rand(.042, .116)
                h = rand(1.59, 1.65)
                points = []
                for i in range(25):
                    t = i / 24
                    x = .064 + .033*sin(2.1*t) + .015*sin(7*t+j*.3)
                    points.append((sign*x, y-.047*t, 1.735 - (1.735-h)*t))
                self.tube(points, rand(.00036, .0017), self.rng.randrange(4), 5)

    def coils(self, head):
        rand = self.rng.uniform
        for j in range(540):
            angle = j * 2.4
            r = sqrt(j / 540)
            x, y = .066*r*sin(angle), .084*r*cos(angle)
            z = 1.778 - .043*r**3 + rand(-.007, .007)
            phase = rand(0, 2*pi)
            path = []
            for i in range(17):
                t = i / 16
                a = phase + 10*t
                path.append((x*(.86+.2*t) + .0036*cos(a),
                             .044 + y*(.88+.18*t) + .004*sin(a),
                             z - .023*(1-t) + .004*sin(a)))
            self.tube(path, rand(.0032, .0052), self.rng.randrange(3), 5)

        for j in range(270):
            a = j * 2.4
            r = rand(.74, .99)
            x, y = .068*r*sin(a), .085*r*cos(a)
            z = 1.76 - .05*r*r + rand(-.004, .004)
            self.tube([(x*(1+.08*sin(t*pi/12))+.003*sin(t), .044 + y*(1+.08*sin(t*pi/12))+.003*cos(t),
                        z + .012*cos(t*pi/12)) for t in range(13)], .0045, self.rng.randrange(3))

        # Root short coils directly on the scalp, down to the temple fade.
        for j in range(860):
            a = 2.4 * j
            bottom = 1.676 + .043 * max(0, cos(a))**2
            z = rand(bottom, 1.746)
            direction = Vector((sin(a), cos(a), 0))
            hit, p, normal, _ = head.ray_cast(Vector((0, .04, z)) + .2*direction, -direction)
            if not hit:
                continue
            tangent = Vector((cos(a), -sin(a), 0))
            size = min(1, .24 + (z - bottom) / .022)
            path = []
            for i in range(10):
                curl = tangent * (.003*cos(i*.81)) + Vector((0, 0, .003*sin(i*.81)))
                path.append(p + size * (normal * (.001*i) + curl))
            self.tube(path, size * .0034, self.rng.randrange(3), 5)

    def details(self, head, female):
        def surface(x, z):
            hit, point, _, _ = head.ray_cast((x, .25, z), (0, -1, 0))
            assert hit, (x, z)
            return point
        if female:
            for _ in range(180):
                x = self.rng.uniform(-.056, .056)
                z = self.rng.gauss(1.628, .0056)
                p = surface(x, z)
                r = self.rng.uniform(.00020, .00086)
                self.tube([p + Vector((0, 0, r*i)) for i in (-1, 0, 1)], r, 4)
        for sign in (-1, 1):
            line = []
            for j in range(17):
                t = j/16
                x = sign * (.012 + t*.042)
                z = 1.668 + .0025*sin(pi*t) - .002*t
                line.append(surface(x, z))
            self.tube(line, .0018, 0)
            if female:
                lid = []
                for i in range(17):
                    t = i/16
                    x = sign * (.017 + .030*t)
                    z = 1.649 + .005*sin(t*pi) + .001*t
                    p = surface(x, z)
                    lid.append((x, p.y+.0004, z))
                self.tube(lid, .00082, 5)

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


def refine(rig, head, female, material):
    face(head, female)
    bpy.context.view_layer.update()
    groom = Groom(female, material)
    groom.details(head, female)
    groom.bind(rig, 'Face accents')
    groom.verts, groom.faces, groom.shades = [], [], []
    if female:
        groom.waves()
    else:
        groom.coils(head)
    groom.bind(rig, 'Waves' if female else 'Coils')
