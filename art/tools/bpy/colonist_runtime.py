"""Reduce the packed Colonist studies in rest space. See tools/colonists.mjs."""
import json
from math import cos, pi, sin
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector, Matrix

sys.path.insert(0, str(Path(__file__).parent))
import human
import twist

OUT = Path(human.ART) / 'build'


def xyz(p):
    return [p[0], p[2], -p[1]]


class Surface:
    def __init__(self):
        self.vertices, self.indices = [], []

    def point(self, p, normal, color, weights=None):
        self.vertices.append([xyz(p), xyz(normal), list(color[:3]), weights or [('head', 1)]])
        return len(self.vertices)-1

    def quad(self, a, b, c, d):
        self.indices.extend([a, b, c, a, c, d])


def save(key, parts):
    print(key, {name: sum(len(s.indices)//3 for s in mats.values()) for name, mats in parts.items()})
    (OUT / (key+'.json')).write_text(json.dumps(parts, default=vars))


def face(parts, eyes, head, female):
    ball = parts['eye'] = Surface()
    paint = eyes.color_attributes['Iris'].data
    # Preserve the pupil, inner iris, limbal ring and parallel gaze of the study.
    for side in range(2):
        for j, ring in enumerate([0, 1, 3, 5, 8, 9, 13, 18, 26, 38]):
            for k in range(16):
                i = (side*58+ring)*128+8*k
                v = eyes.vertices[i]
                color = paint[i].color
                if ring in (3, 5):
                    color = tuple(min(1, c*2.4) for c in color)
                if ring == 3 and k == 2:
                    color = (.92, .87, .82)
                a = ball.point(v.co, v.normal, color)
                if j:
                    b = a+1 if k < 15 else a-15
                    ball.quad(a-16, b-16, b, a)
    brow = parts['brow'] = Surface()
    for sign in (-1, 1):
        for j in range(13):
            t = j/12
            x = sign*(.012+.041*t)
            for edge in (-1, 1):
                z = 1.667+.004*sin(pi*t)-.002*t + sign*edge*(.0027 if female else .0032)*(1-.94*t**3)
                hit, p, n, _ = head.ray_cast((x, .25, z), (0, -1, 0))
                assert hit
                a = brow.point(p+Vector((0, .0011, 0)), n, (.041, .018, .011))
            if j:
                brow.quad(a-3, a-2, a, a-1)


def reduce(body, rig):
    # Protect eyes, lips and binding edges. The waistband is cut after reduction.
    mesh = body.data
    materials = [set() for _ in mesh.vertices]
    for f in mesh.polygons:
        for i in f.vertices:
            materials[i].add(f.material_index)
    group = body.vertex_groups.new(name='_detail')
    for v, bone in zip(mesh.vertices, human.dominant_bones(body)):
        x, y, z = v.co
        weight = 1
        if z > 1.53:
            weight = .012 if y > .085 and 1.556 < z < 1.68 else .21
        elif bone and bone.startswith(human.FINGER_BONES):
            weight = .16
        elif len(materials[v.index]) > 1 and not 1.00 < z < 1.07:
            weight = .017
        group.add([v.index], weight, 'REPLACE')
    dec = body.modifiers.new('Game mesh', 'DECIMATE')
    dec.ratio = 7550 / sum(len(f.vertices)-2 for f in mesh.polygons)
    dec.vertex_group, dec.vertex_group_factor = group.name, .04
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.modifier_apply(modifier=dec.name)
    body.vertex_groups.remove(body.vertex_groups['_detail'])
    # Restore level waistband edges after reduction. Cut the same surface
    # so the shirt and shorts share vertices during bending and twists.
    for z in (1.014, 1.044, 1.052):
        human.bisect_chest(body, z)
    dominant = human.dominant_bones(body)
    female = human.ACTIVE['_id'].endswith('.f')
    for poly in body.data.polygons:
        if any(human.part_of(dominant[i]) not in ('torso', 'legs') for i in poly.vertices):
            continue
        x, _, z = poly.center
        if 1.014 <= z < 1.052:
            poly.material_index = 4 if z >= 1.044 else 3
        elif 1.052 <= z < 1.086:
            panel = (.098 if female else .114) + abs(z-1.16)*.21
            tape = (.064 if female else .076) + abs(z-1.16)*.19
            poly.material_index = 2 if abs(x) > panel else 4 if tape < x < tape+.009 else 1
        elif .98 < z < 1.014 and poly.material_index in (1, 3, 4):
            poly.material_index = 2
    # Use the same cap material and cuts as the first-person body builder.
    body.data.materials[2] = bpy.data.materials.get('suit') or bpy.data.materials.new('suit')
    pieces = human.split(body, rig)
    twist.add_rings(pieces['arms'], rig)
    for piece in pieces.values():
        twist.reweight(piece, rig)
    return pieces


def surfaces(obj, rig):
    mesh = obj.data
    names = ['skin', 'linen', 'suit', 'elastic', 'amber', 'binding']
    paint = mesh.color_attributes['Flush'].data
    groups = {g.index: g.name for g in obj.vertex_groups if g.name in rig.data.bones}
    result, seen = {}, {}
    mesh.calc_loop_triangles()
    for tri in mesh.loop_triangles:
        name = names[tri.material_index]
        if name == 'skin' and tri.center.z < .13:
            name = 'boot'  # coverage key for Scout boots
        surface = result.setdefault(name, Surface())
        for loop in tri.loops:
            i = mesh.loops[loop].vertex_index
            v = mesh.vertices[i]
            n = mesh.corner_normals[loop].vector
            key = name, i, tuple(n)
            if key not in seen:
                influences = sorted([(groups[g.group], g.weight) for g in v.groups
                                     if g.group in groups and g.weight > 0], key=lambda g: -g[1])[:4]
                total = sum(w for _, w in influences)
                assert total, (obj.name, v.co)
                color = paint[i].color if name == 'skin' else (1, 1, 1)

                seen[key] = surface.point(v.co, n, color, [(b, w/total) for b, w in influences])
            surface.indices.append(seen[key])
    return result


def build(key):
    body = bpy.data.objects[key+' • foundation']
    rig = body.parent
    rig.data.pose_position = 'REST'
    rig.matrix_world = Matrix.Identity(4)
    body.modifiers.clear()
    body.matrix_world = Matrix.Identity(4)
    bpy.context.view_layer.update()
    human.ACTIVE.clear()
    human.ACTIVE.update(human.VARIANTS[key], _id=key)
    pieces = reduce(body, rig)
    parts = {name: surfaces(obj, rig) for name, obj in pieces.items()}
    face(parts['head'], bpy.data.objects[key+' eyes'].data, pieces['head'], key.endswith('.f'))
    save(key, parts)
    hairstyles(key, pieces['head'], rig)


STYLES = ['waves', 'crop', 'high_bun', 'sweep', 'fade']
CENTER = Vector((0, .045, 1.661))


def texture(style):
    # A tile of grain for short hair, directional fibres on the longer cuts.
    rng = np.random.default_rng(51)
    y, x = np.mgrid[:256, :512]
    noise = rng.random(x.shape)
    coord = x + 6*np.sin(y*.046+x*.025) + y*(.54 if style == 'sweep' else .07)
    grain = rng.random(512)[coord.astype(int) % 512]
    value = .24+.76*noise if style in ('crop', 'fade') else .27+.48*grain+.25*noise
    alpha = np.ones_like(value)
    if style == 'fade':
        # UV height encodes density at the temples. The fade reveals actual
        # skin underneath, including the wearer's current palette selection.
        front = np.clip((np.cos(2*pi*x/512)-.36)*5, 0, 1)
        density = np.clip((255-y)/72+front-.19, .01, 1)
        alpha = np.clip(density + (noise-.5)*.33, 0, 1)
        alpha[density >= 1] = 1
    if style == 'knit':
        value = .61+.51*noise+.16*np.cos(y*2.4)+.10*np.sin(x*1.6)
        rgb = [value*c for c in (.047, .071, .104)]
    else:
        rgb = [value]*3
    image = bpy.data.images.new(style, width=512, height=256, alpha=True)
    image.pixels.foreach_set(np.stack([*rgb, alpha], axis=-1).astype('f').ravel())
    image.filepath_raw = str(OUT / (style+'.png'))
    image.file_format = 'PNG'
    image.save()


def envelope(curves, n, rows, edges):
    # Project the groom onto spherical bins. Retain the outermost fibres,
    # smoothing isolated ends without losing the swept part or wave volume.
    xyz = np.empty(len(curves.position_data)*3, 'f')
    curves.position_data.foreach_get('vector', xyz)
    points = xyz.reshape(-1, 3)-np.array(CENTER)
    r = np.linalg.norm(points, axis=1)
    k = np.rint(np.arctan2(points[:, 0], points[:, 1])*n/(2*pi)).astype(int) % n
    lat = np.arcsin(points[:, 2]/r)
    j = np.rint((lat-edges[k])/(pi/2-edges[k])*rows).astype(int)
    valid = j >= 0
    grid = np.zeros((rows+1, n))
    np.maximum.at(grid, (j[valid], k[valid]), r[valid])
    return grid


def band(surface, points, colors, uv):
    rows, cols = points.shape[:2]
    up = np.gradient(points, axis=0)
    across = np.roll(points, -1, axis=1)-np.roll(points, 1, axis=1)
    normals = np.cross(up, across)
    normals /= np.maximum(1e-10, np.linalg.norm(normals, axis=2, keepdims=True))
    for j in range(rows):
        for k in range(cols+1):
            i = k % cols
            a = surface.point(points[j, i], normals[j, i], colors[j, i])
            surface.vertices[a].append([k/cols, uv[j, i]])
            if j and k:
                surface.quad(a-cols-2, a-1, a, a-cols-1)


def locks(surface, points, center, style, rng):
    """Comb a few curved, tapered locks over the outline of the main groom."""
    # Each lock has five cross sections, with a highlight along the ridge.
    for k in ([-9, -6, -4, -2, 0, 2, 4, 6, 8, 11, 15, 19, 23, 26] if style == 'waves'
              else [-10, -7, -5, -3, -1, 1, 3, 5, 7, 10]):
        angle = 2*pi*k/points.shape[1]
        radial = Vector((sin(angle), cos(angle), 0))
        tangent = Vector((cos(angle), -sin(angle), 0))
        length = rng.uniform(.009, .021) if style == 'waves' else rng.uniform(.004, .012)
        width = rng.uniform(.008, .014)
        curl = rng.uniform(-.014, .014) if style == 'waves' else -.014
        for i in range(5):
            t = i/4
            row = max(1, 4-i)
            p = Vector(points[row, k])+tangent*(curl*sin(pi*t*1.35))
            if i == 4:
                p.z -= length
            outward = (p-center).normalized()
            p += outward*(-.005 if i == 0 else .002+.002*sin(pi*t))
            for j in (-1, 0, 1):
                q = p+tangent*(width*j*(1-.98*t**3))
                q += outward*((.003 if j == 0 else -.001)*(1-t))
                normal = (outward+tangent*(j*.55)).normalized()
                shade = (.96 if j == 0 else .53)*(1-.3*t)
                a = surface.point(q, normal, [shade]*3)
                surface.vertices[a].append([k/points.shape[1]+j*.018, .6-.45*t])
                if i and j > -1:
                    surface.quad(a-4, a-3, a, a-1)


def groom(style, head, center, curves):
    n = 40
    rows = {'waves': 14, 'sweep': 15, 'high_bun': 15}.get(style, 17)
    angles = np.arange(n)*2*pi/n
    c = np.cos(angles)
    edges = .46*np.maximum(0, c)**1.33 + .66*np.minimum(0, c)
    if style == 'waves':
        edges -= .29*np.clip((.68-c)*4, 0, 1)
    if style == 'fade':
        edges = np.interp(c, [-1, 0, .38, .49, .59, .7, 1], [-.55, .065, .035, .17, .55, .53, .47])
    grid = envelope(curves, n, rows, edges) if curves else None
    shape = (rows+1, n)
    radii = np.zeros(shape)
    rays = np.zeros((*shape, 3))
    for j, k in np.ndindex(shape):
        a = angles[k]
        lat = edges[k]+(pi/2-.001-edges[k])*j/rows
        direction = Vector((sin(a)*cos(lat), cos(a)*cos(lat), sin(lat)))
        rays[j, k] = direction
        hit, p, _, _ = head.ray_cast(center+.23*direction, -direction)
        assert hit, (style, j, k)
        r = (p-center).length
        if style == 'fade':
            density = min(1, .04 + j*.24 + max(0, c[k]-.42)*6)
            lift = .0013+.005*density**2*min(1, .15+j/3)
        else:
            lift = .002+.003*min(1, j/3)
        radii[j, k] = r+lift
    if grid is not None:
        if style == 'high_bun':
            grid = np.minimum(grid, radii+.004)
        grid = np.maximum(grid, radii)
        smooth = (np.roll(grid, 1, axis=1)+np.roll(grid, -1, axis=1)+2*grid)/4
        radii = np.maximum(radii, .35*grid+.65*smooth)
    radii[-1] = radii[-1].max()
    if style in ('waves', 'sweep'):
        # Stagger the ends of the locks and follow the off-centre part.
        for k, a in enumerate(angles):
            fringe = (.009*sin(3*a+.8)+.004*sin(11*a))*max(0, cos(a))
            if style == 'waves':
                fringe -= max(0, .65-cos(a))*(.009+.006*sin(9*a))
            for j in range(4):
                rays[j, k, 2] += fringe*(1-j/4)/radii[j, k]
    points = np.array(center)+rays*radii[:, :, None]
    # Roll the exposed edge back into the scalp.
    points = np.concatenate([np.array(center)+rays[:1]*.059, points])
    rng = np.random.default_rng(926)
    shade = rng.uniform(.65, 1.0, points.shape[:2])
    shade[0] = .35
    uv = np.linspace(.01, .99, rows+2)[:, None]*np.ones(n)
    surface = Surface()
    band(surface, points, shade[:, :, None]*np.ones(3), uv)
    if style in ('waves', 'sweep'):
        locks(surface, points, center, style, rng)
    if style == 'high_bun':
        pole = Vector((0, -.36, .933)).normalized()
        tie = center+pole*.126
        knots = np.empty((9, 13, 3))
        for j, k in np.ndindex(knots.shape[:2]):
            a, lat = 2*pi*k/13, (j/8-.5)*(pi-.002)
            r = .046+.003*cos(6*a+lat*3)
            knots[j, k] = tie+Vector((r*sin(a)*cos(lat), r*cos(a)*cos(lat), .036*sin(lat)))
        band(surface, knots, rng.uniform(.72, 1., (9, 13, 1))*np.ones(3), np.linspace(.01, .99, 9)[:, None]*np.ones(13))
    return {'hair': {'hair': surface}}


def hairstyles(key, head, rig):
    curves = {STYLES[o['strand_style']-1]: o.data for o in rig.children if 'strand_style' in o}
    female = key.endswith('.f')
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(Path(human.ART)/'chars'/('ubc_f.glb' if female else 'ubc.glb')))
    objects = set(bpy.context.scene.objects)-before
    vanguard = next(o for o in objects if o.type == 'MESH' and o.name.split('.')[0] == 'head')
    vanguard.modifiers.clear()
    bpy.context.view_layer.update()
    for style in STYLES:
        name = 'hair.'+style
        parts = groom(style, head, CENTER, curves.get(style))
        save(name+'@'+key, parts)
        if not female:
            texture(style)
            # Unsuffixed MakeHuman fallback has eyes 5 cm higher.
            for vertex in parts['hair']['hair'].vertices:
                vertex[0][1] += .05
            save(name, parts)
        center = Vector((0, -.015, 1.708))
        save(name+'@'+key.replace('player', 'ubc'), groom(style, vanguard, center, curves.get(style)))


texture('knit')
for key in ('char.player', 'char.player.f'):
    build(key)
