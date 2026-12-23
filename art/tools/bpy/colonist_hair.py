"""Standalone, head-weighted Blender hairstyles. Dimensions are in metres."""
from math import sin, cos, pi
from random import Random

import bpy
from mathutils import Vector, geometry

TAU = 2*pi
Z = Vector((0, 0, 1))


def fiber(name, color):
    """Fine streaks follow each lock's longitudinal UVs, including at bends."""
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    shader = nodes['Principled BSDF']
    shader.inputs['Roughness'].default_value = .63
    shader.inputs['Specular IOR Level'].default_value = .105
    shader.inputs['Anisotropic'].default_value = .18
    uv = nodes.new('ShaderNodeTexCoord')
    uv.location = (-1050, 0)
    scale = nodes.new('ShaderNodeVectorMath')
    scale.location = (-850, 0)
    scale.operation = 'MULTIPLY'
    scale.inputs[1].default_value = (95, 3, 1)
    noise = nodes.new('ShaderNodeTexNoise')
    noise.location = (-650, 0)
    noise.inputs['Scale'].default_value = 1
    noise.inputs['Detail'].default_value = 2
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.location = (-390, 0)
    for stop, pos, gain in zip(ramp.color_ramp.elements, (.29, .71), (.28, 1.86)):
        stop.position = pos
        stop.color = (*(v*gain for v in color), 1)
    link(uv.outputs['UV'], scale.inputs[0])
    link(scale.outputs[0], noise.inputs['Vector'])
    link(noise.outputs['Fac'], ramp.inputs[0])
    link(ramp.outputs[0], shader.inputs['Base Color'])
    return mat


class Style:
    def __init__(self, body, style):
        self.rng = Random(124 + style)
        self.vertices, self.faces, self.shades, self.uv = [], [], [], []
        self.body = body
        self.style = style
        self.name = 'Waves' if style == 1 else 'Crop'

    def band(self, rings, shade):
        n = len(rings[0])
        base = len(self.vertices)
        for i, ring in enumerate(rings):
            self.vertices.extend(ring)
            self.uv.extend((k/n, i/(len(rings)-1)) for k in range(n))
            if i:
                for k in range(n):
                    a = base+i*n+k
                    b = base+i*n+(k+1)%n
                    self.faces.append((a-n, a, b, b-n))
                    self.shades.append(shade)

    def lock(self, points, width, depth, shade, sides=8, twist=0):
        """Transport a flattened section down the centreline and taper the tip."""
        rings = []
        for j, point in enumerate(points):
            t = j/(len(points)-1)
            axis = (points[min(j+1, len(points)-1)] - points[max(j-1, 0)]).normalized()
            if j == 0:
                normal = (point - Vector((0, .042, 1.658))).normalized()
                if normal.cross(axis).length < .01:
                    normal = axis.orthogonal()
            wide = axis.cross(normal).normalized()
            normal = wide.cross(axis).normalized()
            radius = (.016 + sin(pi*(.17+.83*t))**.68) * (1-.30*t)
            ring = []
            for k in range(sides):
                a = TAU*k/sides + twist*t
                ring.append(point + radius*(width*cos(a)*wide + depth*sin(a)*normal))
            rings.append(ring)
        self.band(rings, shade)

    def scalp(self):
        # Sample the actual rest skull, staying above the ears. The cap belongs
        # to the hairstyle, including its short sides and the edge at the nape.
        rings = []
        for j in range(25):
            ring = []
            for k in range(96):
                a = TAU*k/96
                c = cos(a)
                edge = 1.662 + (.049*c**1.33 if c > 0 else .075*c)
                if 0 < c < .62:
                    edge -= .013*sin(pi*c/.62)**3
                edge += .0013*sin(17*a) + .0011*sin(33*a)
                if self.style == 1:
                    edge += .012*max(0,c)
                lat = (edge-1.661)/.105
                lat += (pi/2-.001-lat)*j/24
                radial = Vector((sin(a)*cos(lat), cos(a)*cos(lat), sin(lat)))
                hit, p, normal, _ = self.body.ray_cast(Vector((0, .045, 1.661)) + radial*.22, -radial)
                assert hit
                rise = min(1, j/4)
                ring.append(p + normal*(.00055+rise*(.003 if self.style == 1 else .0013)))
            rings.append(ring)
        self.band(rings, 0)
        return rings

    def bob(self):
        rand = self.rng.uniform

        def sweep(controls, width):
            path = []
            for i in range(0, len(controls)-1, 3):
                segment = geometry.interpolate_bezier(*[Vector(p) for p in controls[i:i+4]], 13)
                path.extend(segment[1:] if i else segment)
            # Fair out the join between the two Bezier spans.
            for _ in range(3):
                path = [path[0]] + [(a + 2*b + c)*.25 for a,b,c in zip(path,path[1:],path[2:])] + [path[-1]]
            self.lock(path, width, width*.54, self.rng.choice((1, 1, 2, 2)), 12, rand(-.7,.7))
            # A few smaller loose strands lift away from each broad wave.
            for k in range(4):
                a = rand(0, TAU)
                shift = Vector((cos(a), sin(a), rand(-.3, .6)))
                fine = [p + shift*width*(.22+.62*sin(pi*j/len(path))) for j,p in enumerate(path)]
                self.lock(fine, rand(.00032, .0016), .00046, self.rng.randrange(1, 5), 4)

        for j in range(34):
            a = 1.11 + (TAU-2.22)*j/33
            radial = Vector((sin(a), cos(a), 0))
            side = radial.cross(Z)
            def pt(r, d, h):
                return Vector((0, .041, h)) + radial*r + side*d
            end = rand(1.569,1.604) + .069*max(0, cos(a))
            curl = rand(.012, .034)
            sweep([pt(.051,.016,1.741), pt(.106,-.03,1.732), pt(.103,-.024,1.685),
                   pt(.092,.002,1.661), pt(.070,curl,1.63), pt(.089,.039,end-.003),
                   pt(rand(.078,.106),.006,end+.009)], rand(.013,.022))
        for sign in (1,-1):
            for j in range(16):
                y = .124 - j*.011
                peak = rand(1.77,1.798) - .020*(j/16)**2
                end = rand(1.61,1.657)
                sweep([(-.029,y,1.717), (-.033+.020*sign,y+.008,peak-.004),
                       (.052*sign,y+.029,peak-.004), (.075*sign,y+.012,rand(1.706,1.731)),
                       (.104*sign,y-.006,1.690), (.067*sign,y-.041,end-.013),
                       (rand(.076,.107)*sign,y-.021,end-.002)], rand(.009,.018))
        for j in range(9):
            f = j/8
            sweep([(-.032,.124,1.708), (-.017,.167,1.796-.04*f),
                   (.042,.167,1.778-.059*f), (.057,.135,1.734-.042*f),
                   (.071,.118,1.69-.025*f), (.084,.116,1.685-.053*f),
                   (.093,.083,1.697-.064*f)], rand(.007,.012))

        # Soft second wave above the ears and through the part.
        for sign in (-1,1):
            for j in range(12):
                f = j/11
                y = .116-.115*f
                h = rand(1.638,1.683)
                sweep([(-.028,y,1.725), (.028*sign,y+.04,1.79), (.072*sign,y+.03,1.746),
                       (.086*sign,y,1.701), (.104*sign,y-.04,1.638), (.071*sign,y-.057,h-.043),
                       (rand(.093,.11)*sign,y-.062,h-.013)],rand(.005,.010))
        # Break up the part and fringe with lighter, loosely draped wisps.
        for sign in (-1,1):
            for j in range(10):
                h = rand(1.625,1.682)
                sweep([(-.031,.122,1.711), (-.028+.012*sign,.158,rand(1.73,1.776)),
                       (.025*sign,.154,1.736), (.056*sign,.12,rand(1.685,1.719)),
                       (.075*sign,.111,1.666), (.090*sign,.098,h-.011),
                       (.093*sign,.067,h-.012)],rand(.002,.006))

    def crop(self, rings):
        rand = self.rng.uniform
        for j in range(1, 24):
            for k in range(0,96, 1 if j<14 else 2):
                p = rings[j][k]
                length = max(.001, min(.026, (p.z-1.688)*.58))
                length *= rand(.48,1.46)
                normal = (p-Vector((0,.04,1.665))).normalized()
                tangent = normal.cross(Z).normalized()
                up = tangent.cross(normal)
                phase = rand(0,TAU)
                path = []
                if length < .003:
                    continue
                for i in range(15):
                    t = i/14
                    a = phase + (1.5 + .37*sin(k))*TAU*t
                    bend = .145*cos(a)*tangent + .14*sin(a)*up
                    path.append(p - .001*normal + length*(normal*(sin(t*2.35)*.82) + bend + .39*t*up))
                r = min(.0055, .001+.20*length)
                self.lock(path, r, r*.76, self.rng.randrange(1, 5), 6)

    def attach(self, rig):
        name = self.name + ' · ' + self.body.name
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.vertices, [], self.faces)
        base = (.049,.016,.007) if self.style == 1 else (.009,.004,.002)
        for gain in (.45, .68, 1, 1.35, 1.78):
            mesh.materials.append(fiber(self.name, tuple(gain*c for c in base)))
        # Fade the scalp piece at its boundary. Bare skin has no hair pigment.
        mat = mesh.materials[0]
        nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
        split = nodes.new('ShaderNodeSeparateXYZ')
        split.location = (-600, -430)
        blend = nodes.new('ShaderNodeMapRange')
        blend.location = (-350, -430)
        blend.inputs['From Max'].default_value = .25 if self.style == 2 else .09
        link(next(node for node in nodes if node.type == 'TEX_COORD').outputs['UV'], split.inputs[0])
        link(split.outputs['Y'], blend.inputs[0])
        link(blend.outputs[0], nodes['Principled BSDF'].inputs['Alpha'])
        for face, idx in zip(mesh.polygons, self.shades):
            face.material_index = idx
            face.use_smooth = True
        layer = mesh.uv_layers.new(name='Flow')
        for loop in mesh.loops:
            u,v = self.uv[loop.vertex_index]
            if loop.index % 4 >= 2 and u == 0:
                u = 1
            layer.data[loop.index].uv = (u,v)
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = rig
        obj['style_id'] = self.style
        obj.vertex_groups.new(name='head').add(list(range(len(self.vertices))), 1, 'REPLACE')
        obj.modifiers.new('Pose', 'ARMATURE').object = rig
        for prop in ('hide_viewport','hide_render'):
            driver = obj.driver_add(prop).driver
            # Simple expression runs without enabling Python auto-execution.
            driver.type = 'SCRIPTED'
            var = driver.variables.new()
            var.name = 'style'
            var.targets[0].id = self.body
            var.targets[0].data_path = '["Hair"]'
            driver.expression = f'abs(style - {self.style}) > 0.5'


def hairstyles(rig, body, female):
    body['Hair'] = 1 if female else 2
    body.id_properties_ui('Hair').update(min=0, max=2, description='0 Bare scalp   1 Waves   2 Crop')
    body.update_tag()
    bpy.context.view_layer.update()
    for choice in (1,2):
        style = Style(body, choice)
        rings = style.scalp()
        if choice == 1:
            style.bob()
        else:
            style.crop(rings)
        style.attach(rig)
