"""Standalone, head-weighted Blender hairstyles. Dimensions are in metres."""
from math import sin, cos, pi
import numpy as np

import bpy
from mathutils import Matrix, Vector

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
        self.paths, self.radii = [], []
        self.rng = np.random.default_rng(124 + style)
        self.vertices, self.faces, self.uv = [], [], []
        self.body = body
        self.style = style
        self.name = ('Waves', 'Crop', 'High bun', 'Sweep')[style-1]

    def band(self, rings):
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
        self.band(rings)
        return rings

    def tuft(self, path, count, spread, radius):
        """Clump fine strands around a guide, letting the ends fan out."""
        rng = self.rng
        path = np.asarray(path)
        t = np.linspace(0, 1, len(path))[None, :, None]
        shape = (count, 1, 3)
        end = rng.normal(0, 1, shape)
        # A small fraction escape the common contour, especially at the tips.
        loose = rng.random((count, 1, 1)) < .029
        offsets = (rng.normal(0, 1, shape) * (1-t) +
                   rng.normal(0, 1, shape) * np.sin(np.pi*t) +
                   end * t**3 * .89)
        offsets += (.13 + loose*.44) * np.sin(rng.uniform(5, 12, shape)*t +
                                                rng.uniform(0, TAU, shape))
        strands = path[None, :, :] + spread * offsets * (.47+loose*(.51 if self.style == 1 else .21))
        widths = radius * rng.uniform(.66, 1.24, (count, 1, 1)) * (1-.91*t**3)
        self.paths.append(strands)
        self.radii.append(widths)

    def bob(self):
        rand = self.rng.uniform

        def sweep(points, width, count=110):
            # Catmull-Rom through the part, wave crests and turned ends.
            p = np.asarray(points)
            p = np.vstack((p[0], p, p[-1]))
            a, b, c, d = p[:-3], p[1:-2], p[2:-1], p[3:]
            t = np.arange(6)[:, None, None]/6
            path = b + .5*t*((c-a) + t*((2*a-5*b+4*c-d) + t*(3*(b-c)+d-a)))
            path = path.transpose(1,0,2).reshape(-1,3)
            self.tuft(path, count, width, .000205)

        # Layers behind the ears, turning back up at the nape.
        for j in range(62):
            a = 1.12 + (TAU-2.24)*j/61
            radial = Vector((sin(a), cos(a), 0))
            side = radial.cross(Z)
            def pt(r, d, h):
                return Vector((0, .041, h)) + radial*r + side*d
            end = rand(1.576,1.609) + .078*max(0,cos(a))
            curl = rand(-.035,.035)
            sweep([pt(.035,0,1.738), pt(.074,-.013,1.738),
                   pt(.098,curl,1.687), pt(rand(.083,.104),.005,1.642),
                   pt(.079,-curl,end), pt(rand(.078,.1),-.02,end+rand(.003,.024))], .0048)

        # Off-centre part. Sweep the long side across the brow, then tuck
        # both sides backwards in loose S shapes above the ears.
        for sign in (1,-1):
            for j in range(30):
                f = j/29
                y = .113 - .122*f
                peak = 1.776 - .033*f*f + .006*sin(12*f) + rand(-.003,.003)
                end = rand(1.615,1.665)
                x = rand(.067,.084)*sign
                sweep([(-.023,y,1.709), (-.012+.024*sign,y+.003,peak-.008-(.018 if sign<0 else 0)),
                       (.05*sign,y+.002,peak-.008-(.012 if sign<0 else 0)), (x,y+.009,rand(1.697,1.731)),
                       (.091*sign,y-.021,1.677), (.078*sign,max(-.03,y-.046),end-.009),
                       (rand(.082,.113)*sign,max(-.031,y-.042),end+rand(-.003,.018))],rand(.003,.006))

        for j in range(24):
            f = j/23
            y = rand(.127,.146)
            low = 1.717-.039*f+rand(-.006,.006)
            sweep([(rand(-.029,-.021),.109,1.721), (.001,y+.004,1.769-.036*f),
                   (.033,y+.009,1.754-.056*f), (.053,y,low+.005),
                   (rand(.066,.083),rand(.109,.132),low-.006), (rand(.087,.104),rand(.048,.089),low+rand(-.034,.013))],rand(.002,.004),85)

        # Looser, shorter layers framing the temples.
        for side in (-1,1):
            for j in range(21):
                y = rand(.076,.125)
                h = rand(1.64,1.685)
                sweep([(-.027,y-.006,1.722), (.03*side,y+.013,rand(1.741,1.757)),
                       (.062*side,y+.016,1.724), (.078*side,y,1.689),
                       (.076*side,y-.02,h+.009), (rand(.084,.107)*side,y-.058,h+.012)], .0026, 33)

        # Outer curls follow the sweep from the crown toward the nape.
        for side in (-1,1):
            for j in range(36):
                f = j/35
                y = .098 - .113*f
                x = side*(.098-.02*f*f)
                h = 1.655 - .021*f + .016*sin(17*f) + rand(-.013,.013)
                sweep([(.01*side,y,1.746), (.048*side,y+.008,1.757-.023*f),
                       (.83*x,y-.006,1.736-.019*f), (x,y-.026,1.701-.014*f),
                       (.91*x,y-.019,h), (rand(.86,1.08)*x,y-.023,h-.015),
                       (rand(.93,1.14)*x,y-.022,h+rand(-.018,.015))], rand(.0018,.0033),42)

        # Fine wisps cross the part and soften the edge of the fringe.
        for j in range(26):
            f = j/25
            y = rand(.107,.132)
            sweep([(-.028,y,1.721), (-.01,y+.017,1.761-.012*f),
                   (.023,y+.019,1.769-.018*f), (.054,y+.005,1.728-.032*f),
                   (.073,.109,1.693-.034*f), (.09,.076,1.706-.039*f)],.0022,27)

        # Comb over the crown into the back layers, varying the points where
        # the locks separate so no horizontal part shows from behind.
        for j in range(44):
            a = 2.02 + 2.25*j/43
            radial = Vector((sin(a), cos(a), 0))
            side = radial.cross(Z)
            def back(r, d, h):
                return Vector((0, .041, h)) + radial*r + side*d
            drift = rand(-.019,.019)
            sweep([back(-.024, .01, 1.74), back(.008, .003, rand(1.767,1.774)),
                   back(.061, drift, rand(1.754,1.765)), back(.092, .01, 1.719),
                   back(.104, -drift, rand(1.655,1.689)),
                   back(.094, .02, rand(1.597,1.642)), back(.082,.015,1.607)], .004, 69)

        # Cover the crown between the front part and the rear sweep on both fits.
        for j in range(32):
            f = j/31
            y = .014 + .093*f
            sweep([(-.029,y,1.729), (-.021,y+.009,1.765),
                   (.008,y+.015,1.78-.012*f), (.045,y+.017,1.766-.008*f),
                   (.075,y,1.728), (.08,y-.022,1.692)], .003, 40)

    def crop(self, rings):
        rand = self.rng.uniform
        for j in range(0,24,2):
            for k in range(0,96, 2 if j<15 else 4):
                p = rings[j][k]
                normal = (p-Vector((0,.04,1.665))).normalized()
                tangent = normal.cross(Z).normalized()
                up = tangent.cross(normal)
                phase = rand(0,TAU)
                length = min(.032, max(.002,(p.z-1.682)*.57))*rand(.48,1.22)
                turns = rand(1.05,1.86)
                path = []
                for i in range(22):
                    t = i/21
                    a = phase + turns*TAU*t
                    bend = .225*cos(a)*tangent + .205*sin(a)*up
                    path.append(p - .001*normal + length*(normal*(sin(t*2.14)*.83) + bend + .31*t*up))
                if length >= .006:
                    self.tuft(path, 37, min(.0038,.001+.14*length), .00021)

        # Closely clipped hair graduates into the longer curls at the temples.
        for row in rings[:14]:
            for p in row:
                if p.z > 1.718:
                    continue
                n = (p-Vector((0,.04,1.665))).normalized()
                up = n.cross(Z).cross(n)
                height = min(.012, max(.003, (p.z-1.66)*.24))
                # Stagger clipped roots around the grid of surface samples.
                p = p + up*rand(-.001,.004) + n.cross(up)*rand(-.002,.002)
                self.tuft([p-n*.001, p+n*.001, p+(up+.26*n)*height], 18,.003,.00016)

    def bun(self, rings):
        """Gather from the perimeter along the actual scalp, then wrap the knot."""
        rand = self.rng.uniform
        center = Vector((0, .045, 1.661))
        pole = Vector((0, -.36, .933)).normalized()
        tie = center + pole*.096
        across = Vector((1, 0, 0))
        along = pole.cross(across)
        for j in range(240):
            root = rings[0][int(j*96/240)]
            direction = (root-center).normalized()
            side = direction.cross(pole).normalized()
            bend = rand(-.011,.011)
            path = []
            for i in range(19):
                t = i/18
                radial = direction.slerp(pole,t)
                hit, p, normal, _ = self.body.ray_cast(center + radial*.22, -radial)
                assert hit
                lift = -.001 + .007*sin(pi*t) + .0015*sin(7*t+j*.39)
                path.append(p + normal*lift + side*bend*sin(pi*t))
            path.extend([tie, tie+pole*.02])
            self.tuft(path, 48, .004, .000135)

        # Offset the turns so the loops interleave and fall back under the tie.
        for j in range(122):
            phase = TAU*j/122
            r = rand(.027,.039)
            lift = rand(.043,.060)
            turns = rand(2.8,5.3)
            path = []
            for i in range(32):
                t = i/31
                angle = phase + turns*t
                radial = across*cos(angle) + along*sin(angle)
                path.append(tie + radial*(.007+r*abs(sin(2*pi*t))**.85)
                            + pole*(.004+lift*(.5-.5*cos(2*pi*t))+.006*sin(13*t+phase)))
            self.tuft(path, 76, .0038, .00015)

        # Loose tendrils above the ears.
        for side in (-1, 1):
            for j in range(4):
                length = rand(.046,.090)
                path = [Vector((side*(.060+.013*sin(pi*t)+.004*sin(8*t)), .103-.021*t,
                                1.694-t*length)) for t in np.linspace(0,1,22)]
                self.tuft(path, 6, .0023, .00009)

    def sweep(self, rings):
        """Low taper with an asymmetric lifted forelock brushed over the crown."""
        rand = self.rng.uniform
        for row in rings:
            for p in row:
                n = (p-Vector((0,.04,1.665))).normalized()
                back = Vector((0,-1,.38))
                tangent = (back - n*back.dot(n)).normalized()
                length = rand(.014,.032)
                if p.z < 1.681:
                    length *= .45
                p = p + n.cross(tangent)*rand(-.003,.003) + tangent*rand(-.002,.002)
                lift = min(.012, max(.002, (p.z-1.665)*.12))
                self.tuft([p-n*.001, p+n*lift*.87 + tangent*length*.34,
                           p+n*lift*.8 + tangent*length*.66, p-n*.0005 + tangent*length],
                          14, .0033, .00014)
        for j in range(163):
            f = (j+.5)/163
            root = rings[0][round((f-.5)*38)%96] + Z*rand(-.002,.002)
            x = root.x
            edge = abs(2*f-1)
            crest = 1.778 - .056*edge**1.7 + rand(-.008,.007)
            shift = .045*sin(pi*f) + .005*sin(37*f)
            path = []
            controls = [root - .002*Z, Vector((x+shift*.26, root.y-.009, crest-.032)),
                        Vector((x+shift*.59, root.y-.033, crest-.002)),
                        Vector((x*.77+shift, .058, crest+.003)),
                        Vector((x*.76+shift*.62, -.007, crest-.013)),
                        Vector((x*.65+shift*.49, -.051+.022*edge, 1.715-.021*edge)),
                        Vector((x*.54+shift*.31, -.044+.020*edge, rand(1.649,1.699)))]
            for i,(a,b) in enumerate(zip(controls,controls[1:])):
                before = controls[max(0,i-1)]
                after = controls[min(len(controls)-1,i+2)]
                for step in range(5):
                    t = step/5
                    path.append(a + .5*t*((b-before) + t*((2*before-5*a+4*b-after)
                                + t*(3*(a-b)+after-before))))
            self.tuft(path, 39, .0046, .000145)

    def strands(self, rig, name, base):
        curves = bpy.data.hair_curves.new(name + ' strands')
        sizes = [path.shape[1] for path in self.paths for _ in path]
        curves.add_curves(sizes)
        print(name, len(sizes), "strands")
        positions = np.concatenate([p.reshape(-1,3) for p in self.paths])
        radii = np.concatenate([r.ravel() for r in self.radii])
        curves.position_data.foreach_set('vector', positions.astype('f').ravel())
        widths = curves.attributes.new('radius', 'FLOAT', 'POINT')
        widths.data.foreach_set('value', radii.astype('f'))
        mat = bpy.data.materials.new(self.name + ' fibers')
        mat.diffuse_color = (*base,1)
        mat.use_nodes = True
        nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
        nodes.remove(nodes['Principled BSDF'])
        shader = nodes.new('ShaderNodeBsdfHairPrincipled')
        shader.parametrization = 'MELANIN'
        shader.inputs['Melanin'].default_value = (.68, .96, .81, .74)[self.style-1]
        shader.inputs['Melanin Redness'].default_value = (.4, .08, .27, .35)[self.style-1]
        shader.inputs['Roughness'].default_value = .51 if self.style == 2 else .4
        shader.inputs['Random Color'].default_value = .12 if self.style == 1 else .05
        link(shader.outputs[0], nodes['Material Output'].inputs['Surface'])
        curves.materials.append(mat)
        obj = bpy.data.objects.new(curves.name,curves)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = rig
        obj.parent_type = 'BONE'
        obj.parent_bone = 'head'
        bone = rig.data.bones['head']
        obj.matrix_parent_inverse = (bone.matrix_local @ Matrix.Translation((0,bone.length,0))).inverted()
        obj['strand_style'] = self.style
        self.visibility(obj)

    def attach(self, rig):
        name = self.name + ' · ' + self.body.name
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.vertices, [], self.faces)
        base = (.049,.016,.007) if self.style == 1 else (.009,.004,.002)
        mesh.materials.append(fiber(self.name, tuple(.45*c for c in base)))
        # Fade the scalp piece at its boundary. Bare skin has no hair pigment.
        mat = mesh.materials[0]
        nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
        split = nodes.new('ShaderNodeSeparateXYZ')
        split.location = (-600, -430)
        blend = nodes.new('ShaderNodeMapRange')
        blend.location = (-350, -430)
        blend.inputs['From Max'].default_value = .12 if self.style == 2 else .09
        link(next(node for node in nodes if node.type == 'TEX_COORD').outputs['UV'], split.inputs[0])
        link(split.outputs['Y'], blend.inputs[0])
        link(blend.outputs[0], nodes['Principled BSDF'].inputs['Alpha'])
        for face in mesh.polygons:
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
        self.visibility(obj)
        self.strands(rig, name, base)

    def visibility(self, obj):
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
    body.id_properties_ui('Hair').update(min=0, max=4, description='0 Bare scalp   1 Waves   2 Crop   3 High bun   4 Sweep')
    body.update_tag()
    bpy.context.view_layer.update()
    for choice in range(1,5):
        style = Style(body, choice)
        rings = style.scalp()
        if choice == 1:
            style.bob()
        elif choice == 2:
            style.crop(rings)
        elif choice == 3:
            style.bun(rings)
        else:
            style.sweep(rings)
        style.attach(rig)
