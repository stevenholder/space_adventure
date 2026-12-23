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
                if ring >= 9:
                    color = tuple(min(1, c*1.43) for c in color)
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
                z = 1.667+.004*sin(pi*t)-.002*t + sign*edge*(.0027 if female else .0032)*(1-.94*t**3)*min(1, .42+5*t)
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
            weight = .002 if y > .085 and 1.548 < z < 1.68 else .14
        elif bone and bone.startswith(human.FINGER_BONES):
            weight = .16
        elif len(materials[v.index]) > 1 and not 1.00 < z < 1.07:
            weight = .017
        group.add([v.index], weight, 'REPLACE')
    dec = body.modifiers.new('Game mesh', 'DECIMATE')
    dec.ratio = 13300 / sum(len(f.vertices)-2 for f in mesh.polygons)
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


def portrait_normals(body):
    """Sample the sculpt before collapse, keeping opposite lip/lid surfaces apart."""
    from mathutils.kdtree import KDTree
    mesh = body.data
    tree = KDTree(len(mesh.vertices))
    normals = {}
    for v in mesh.vertices:
        if v.co.z > 1.50:
            tree.insert(v.co, v.index)
            normals[v.index] = v.normal.copy()
    tree.balance()

    def sample(v):
        x, y, z = v.co
        if z < 1.52:
            return v.normal
        detail = y > .11 and (abs(z-1.65) < .011 or abs(x) < .03 and 1.565 < z < 1.63)
        radius = .004 if detail else .011
        n = v.normal.copy() * .4
        for _, i, distance in tree.find_range(v.co, radius):
            if normals[i].dot(v.normal) > .12:
                n += normals[i] * (1-distance/radius)**2
        return n.normalized()
    return sample


def complexion(key):
    """Neutral albedo modulation in facial millimetres, tinted by the skin palette."""
    female = key.endswith('.f')
    z, x = np.mgrid[1510:1766:512j, -128:128:512j]
    x = abs(x)

    def wash(cx, cz, w, h):
        return np.exp(-((x-cx)/w)**2-((z-cz)/h)**2)

    cheek = wash(44, 1622, 22, 16)
    eye = wash(32, 1655, 21, 10)
    nose = wash(7, 1614, 12, 9)
    u = np.minimum(1, x/(25 if female else 29))
    dz = z - (1586 if female else 1581) - 4*u*u
    height = (1-u**2)**.7 * np.where(dz > 0, 6+2*wash(7, 1590, 4, 12), 6)
    lip = np.clip((height+1.6-abs(dz))/3.2, 0, 1)*(1-u**12)
    seam = np.exp(-(dz/1.35)**2)*(1-u**10)
    shade = 1-.21*eye-.13*wash(10, 1609, 6, 3)-.34*seam
    lip *= .81 if female else .54
    warmth = .095*cheek+.11*nose+.08*eye
    rgb = [1-.21*lip, 1-warmth-.59*lip, 1-.73*warmth-.45*lip]
    pixels = np.stack([*(shade*c for c in rgb), np.ones_like(x)], axis=-1)
    image = bpy.data.images.new(key, width=512, height=512, alpha=True)
    image.pixels.foreach_set(pixels.astype('f').ravel())
    image.filepath_raw = str(OUT / (key+'.png'))
    image.file_format = 'PNG'
    image.save()


def surfaces(obj, rig, sample=None):
    mesh = obj.data
    names = ['skin', 'linen', 'suit', 'elastic', 'amber', 'binding']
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
            n = sample(v) if sample else mesh.corner_normals[loop].vector
            key = name, i, tuple(n)
            if key not in seen:
                influences = sorted([(groups[g.group], g.weight) for g in v.groups
                                     if g.group in groups and g.weight > 0], key=lambda g: -g[1])[:4]
                total = sum(w for _, w in influences)
                assert total, (obj.name, v.co)
                seen[key] = surface.point(v.co, n, (1, 1, 1), [(b, w/total) for b, w in influences])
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
    sample = portrait_normals(body)
    complexion(key)
    pieces = reduce(body, rig)
    parts = {name: surfaces(obj, rig, sample if name == 'head' else None) for name, obj in pieces.items()}
    face(parts['head'], bpy.data.objects[key+' eyes'].data, pieces['head'], key.endswith('.f'))
    save(key, parts)
    hairstyles(key, pieces['head'], rig)


STYLES = ['waves', 'crop', 'high_bun', 'sweep', 'fade']
CENTER = Vector((0, .045, 1.661))


def knit_texture():
    style = 'knit'
    y, x = np.mgrid[:256, :512]
    noise = np.random.default_rng(51).random(x.shape)
    value = .61+.51*noise+.16*np.cos(y*2.4)+.10*np.sin(x*1.6)
    rgb = [value*c for c in (.047, .071, .104)]
    alpha = np.ones_like(value)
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


def band(surface, points, colors, uv, edge=None, feathered=False):
    rows, cols = points.shape[:2]
    up = np.gradient(points, axis=0)
    # Keep the rolled underside from casting a dark band on the hairline.
    up[1] = points[2]-points[1]
    across = np.roll(points, -1, axis=1)-np.roll(points, 1, axis=1)
    normals = np.cross(up, across)
    normals /= np.maximum(1e-10, np.linalg.norm(normals, axis=2, keepdims=True))

    def write(target, start, end):
        for j in range(start, end):
            for k in range(cols+1):
                i = k % cols
                a = target.point(points[j, i], normals[j, i], colors[j, i])
                target.vertices[a].append([k/cols, uv[j, i]*.5])
                if j > start and k:
                    target.quad(a-cols-2, a-1, a, a-cols-1)
    if edge is not None:
        write(edge, 1 if feathered else 0, 3)
    write(surface, 2 if edge is not None else 0, rows)


def groom_texture(style):
    """Top half covers the scalp, bottom half holds four tapered lock masks."""
    rng = np.random.default_rng(247)
    y, x = np.mgrid[:256, :512]
    noise = rng.random(x.shape)
    t = y/255
    a = 2*pi*x/512
    bend = {'waves': 13, 'sweep': 4, 'high_bun': 2}.get(style, 0)
    strand = x + bend*np.sin(9*t + 3*a) + (-.48 if style == 'sweep' else .035)*y
    # Separate broad comb lines, fine fibres, and light catching curved locks.
    field = rng.random(512)
    fine = field[np.floor(strand*2+.9*np.sin(13*t+8*a)).astype(int) % 512]
    group = .5+.5*np.sin(strand*.23 + 2*np.sin(5*a))
    value = (.16+.53*fine+.18*noise)*(.54+.46*group)
    alpha = np.ones_like(t)
    if style == 'crop':
        # Shade overlapping clumps, each with a soft centre and a dark rim.
        mass = np.zeros_like(t)
        for _ in range(550):
            cx, cy = rng.integers(512), rng.integers(256)
            r = rng.uniform(7, 16)
            dy, dx = np.mgrid[-16:17, -16:17]
            idx = ((cy+dy) % 256, (cx+dx) % 512)
            bump = np.maximum(0, 1-(dx*dx+dy*dy)/r**2)
            mass[idx] = np.maximum(mass[idx], bump*rng.uniform(.6, 1))
        value = (.19+.35*noise)*(.32+.84*mass)
        # Overlapping, irregular arcs rather than parallel lines on the curls.
        for _ in range(1250):
            cx, cy = rng.integers(512), rng.integers(256)
            r = rng.uniform(3, 11)
            angle = rng.uniform(0, 2*pi)+np.linspace(0, rng.uniform(2, 5), 40)
            u = (cx+r*np.cos(angle)).astype(int) % 512
            v = (cy+r*.76*np.sin(angle)).astype(int) % 256
            value[v, u] *= .36
            light = rng.uniform(.08, .32)
            value[(v+1) % 256, u] += light
            value[(v+2) % 256, u] += .5*light
        value = np.clip(value, .04, 1)
    if style == 'fade':
        # A little grain breaks up both the lined forehead and the taper.
        front = np.clip((np.cos(a)-.4)*6, 0, 1)
        density = np.clip((1-t)*3.45+front-.22, 0, 1)
        alpha = np.clip(density + (noise-.5)*.54, 0, 1)
        alpha[density >= 1] = 1
        value = .12+.76*noise**1.55
    elif style in ('high_bun', 'crop'):
        alpha = np.clip(((1-t)*255-22+8*(noise-.5)+4*(fine-.5)+2*np.sin(19*a))/15, 0, 1)
    # Each card follows the comb direction. Split the tip into strands of
    # varying lengths so the edge does not read as a row of triangular teeth.
    u = ((x % 128)-64)/64
    w = u+.047*np.sin(10*t+u*5)
    fibres = field[(x+3*np.sin(10*t+u*5)).astype(int) % 512]
    width = (.91-.38*t**2)*np.minimum(1, .06+t*5)
    mask = (np.abs(w) < width) & (t < .78+.21*fibres-.24*w*w) & (fibres > .035)
    card = (.23+.64*fibres+.12*noise)*(1-.63*w*w)*(.36+.54*np.sin(pi*t))
    if style == 'crop':
        card = value
    if style in ('waves', 'sweep'):
        # Follow the grain with broken highlights. Give each strip its own
        # mix of broad colour changes, narrow grooves and fine glints.
        card = np.empty_like(t)
        for strip in range(4):
            section = np.s_[:, strip*128:(strip+1)*128]
            along, across = t[section], u[section]
            phase = rng.uniform(0, 2*pi)
            grain = across+.09*np.sin(5*along+phase+across)+.03*np.sin(10*along+3*across)
            light = rng.uniform(.29, .56)+.075*np.sin(3*across+phase)
            colour = (.54+.018*(strip-1.5))+.145*np.exp(-((along-light)/.18)**2)
            for scale, amplitude in ((.16, .095), (.056, .05), (.022, .022)):
                knots = rng.uniform(-1, 1, 1+int(3/scale))
                colour += amplitude*np.interp(grain, np.linspace(-1.5, 1.5, len(knots)), knots)
            for _ in range(21):
                centre = rng.uniform(-1, 1)+rng.uniform(-.22, .22)*along
                stroke = (grain-centre)/rng.uniform(.023, .056)
                fade = (along-rng.uniform(.12, .88))/rng.uniform(.12, .36)
                colour += rng.uniform(-.095, .12)*np.exp(-stroke**2-fade**2)
            card[section] = (colour+.044*fibres[section])*(1-.15*across**2)
        card *= .62+.42*np.sin(2.72*t)+.08*t**2
        value = (.43+.14*group+.09*fine)*(.82+.18*np.cos(2*t))
        if style == 'sweep':
            card *= 1.31
            value *= 1.28+.26*t
        mask = np.ones_like(t)
        # A soft broken border at the temples, following the comb direction.
        root = (1-t)*255
        alpha = np.clip((root-23+6*(fine-.5)+2*np.sin(strand*.42)+2*np.sin(a*13))/14, 0, 1)
        alpha = alpha*alpha*(3-2*alpha)
        alpha[root < 23] = 0
    shade = np.vstack((card[::-1], value))
    opacity = np.vstack((mask[::-1], alpha))
    # Tangent-space relief lets individual curls and locks catch the rim
    # light without increasing the number of skinned triangles.
    height = shade.copy()
    if style == 'crop':
        height += np.vstack((mass[::-1], mass))*1.65
    for axis in (0, 1):
        height = (2*height+np.roll(height, 1, axis)+np.roll(height, -1, axis))/4
    dy, dx = np.gradient(height)
    slope = 1.45 if style == 'crop' else 1.8 if style == 'high_bun' else 1.1
    normal = np.stack([-dx*slope, dy*slope, np.ones_like(height)], axis=-1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    relief = bpy.data.images.new(style+' relief', width=512, height=512, alpha=False)
    relief.colorspace_settings.name = 'Non-Color'
    rgba = np.dstack((normal*.5+.5, np.ones_like(height)))
    relief.pixels.foreach_set(rgba.astype('f').ravel())
    relief.filepath_raw = str(OUT / (style+'-normal.png'))
    relief.file_format = 'PNG'
    relief.save()
    image = bpy.data.images.new(style, width=512, height=512, alpha=True)
    image.pixels.foreach_set(np.stack([shade]*3+[opacity], axis=-1).astype('f').ravel())
    image.filepath_raw = str(OUT / (style+'.png'))
    image.file_format = 'PNG'
    image.save()


def parted_locks(surface, center, style, rng):
    """Layer primary tufts, secondary curls and loose strands, in head-local mm."""
    waves = style == 'waves'
    # Each row gives a width and two joined cubic Beziers. Opposing handles
    # at the join keep the tips moving smoothly out of the main arc.
    if waves:
        front = [
            (29, (-30,76,63), (-15,108,123), (24,114,107), (41,103,73), (58,92,39), (93,68,47), (104,34,74)),
            (22, (-36,52,67), (-18,68,132), (26,100,126), (56,83,81), (86,66,36), (94,48,9), (108,29,36)),
            (16, (-28,78,51), (-6,114,115), (26,120,86), (33,111,56), (40,106,28), (64,98,17), (80,63,34)),
            (21, (-16,77,65), (-39,99,112), (-65,94,76), (-74,77,49), (-84,60,18), (-102,39,34), (-88,24,50)),
            (11, (-37,60,71), (-76,75,104), (-94,54,66), (-86,52,34), (-78,50,8), (-69,63,4), (-85,34,-9)),
        ]
    else:
        front = [
            (22, (-36,72,60), (-27,114,122), (4,115,77), (36,106,54), (68,98,28), (84,67,35), (107,35,56)),
            (23, (-35,47,69), (-11,77,134), (23,104,108), (56,81,80), (89,63,50), (99,27,27), (110,-7,52)),
            (12, (-30,82,56), (7,114,84), (34,111,42), (55,95,22), (76,79,2), (53,87,-24), (71,70,-54)),
            (13, (-19,82,58), (-42,97,98), (-74,70,65), (-79,49,41), (-84,28,17), (-78,11,16), (-71,-12,12)),
            (17, (3,82,77), (42,106,77), (64,92,58), (73,78,29), (82,64,0), (95,59,-17), (74,69,-51)),
        ]
    support = []
    variation = np.random.default_rng(273 if waves else 274)

    def lock(index, guide, steps, *, wisp=False):
        """Split a guide into overlapping leaves with independently tapered tips."""
        width, *controls = guide
        a, b, c, d, e, f, g = map(Vector, controls)
        tone = rng.uniform(.83, 1)
        phase = rng.uniform(0, 2*pi)
        # Offset, half width and length along the common parent curve.
        split = rng.uniform(-.21, .21)
        leaves = [(0, 1, 1)] if wisp else [
            (-.43+split, .65+split, rng.uniform(.78, .98)),
            (.45+split, .64-split, rng.uniform(.93, 1.0))]
        for leaf, (offset, span, length) in enumerate(leaves):
            strip = variation.integers(4)
            arch = variation.uniform(.72, 1.24)
            curl = variation.uniform(-.25, .25)
            lift = variation.uniform(-1.25, 3.2)
            roll = variation.uniform(-.25, .25)
            brush_width = variation.uniform(.71, .98)
            bend = rng.uniform(-.3, .3)
            # Let broad sections overlap through the back. Only their ends
            # should separate, with a tighter twist on the narrow tips.
            if index >= 8 and not wisp:
                curl *= .65
                span *= 1.12
                roll *= .55
            rear = waves and not wisp and (10 <= index <= 15 or 20 <= index <= 23)
            segments = 2 if wisp else 4
            for i in range(steps+1):
                t = i/steps
                u = t*length
                if u < .55:
                    h, j, k, l, s = a, b, c, d, u/.55
                else:
                    h, j, k, l, s = d, e, f, g, (u-.55)/.45
                r = 1-s
                p = r**3*h + 3*r*r*s*j + 3*r*s*s*k + s**3*l
                tangent = (r*r*(j-h)+2*r*s*(k-j)+s*s*(l-k)).normalized()
                radial = p.normalized()
                outward = radial.copy()
                if index < len(front):
                    outward.y += .52
                side = tangent.cross(outward).normalized()
                n = side.cross(tangent)
                twist = .17*sin(5*t+phase)+bend*t+roll*sin(pi*t)
                side = side*cos(twist)+n*sin(twist)
                n = side.cross(tangent)
                taper = (.32+.68*sin(pi*t**arch))*(1-.94*t**4)
                if rear:
                    taper += .22*sin(pi*t)**2 + .23*sin(pi*t**3)
                radius = width*taper*(1+.08*sin(8*t+phase+leaf*2))
                drift = offset*(.54+.46*sin(pi*t)) + bend*t*(1-.5*t)
                # Keep the roots together and let the ends independently
                # tuck under, lift or turn away from their neighbours.
                drift += curl*t*t*(1.3-.3*t)+.075*sin(pi*t)*sin(6*t+phase+leaf*2)
                p += width*drift*side + n*((leaf*1.9-1.2)*sin(pi*t)+lift*sin(pi*t**1.6))
                if not waves and index in (8, 9, 10):
                    p.x += 4*sin(pi*t)
                if not wisp and .12 < t < .8:
                    support.append((np.array(p)*.001, radius*.001))
                for col in range(segments+1):
                    x = 2*col/segments-1
                    q = p+radius*span*(x*side+(.21-.44*x*x)*n)
                    # Blend into the larger silhouette to avoid a bright pipe
                    # highlight around each small lock.
                    normal = (.58*radial+.42*n+.32*x*side).normalized()
                    tint = tone*(.99-.11*x*x)*(.54+.46*min(1, t*3.5))
                    v = surface.point(center+.001*q, normal, [tint]*3)
                    surface.vertices[v].append([(strip+.5+.49*brush_width*x)/4, .506+.49*t])
                    if i and col:
                        surface.quad(v-segments-2, v-segments-1, v, v-1)

    for index, guide in enumerate(front):
        lock(index, guide, 21)
    # Crown and temple layers travel on different arcs, with a few tips
    # curling back up and others tucked in behind the jaw.
    layers = [
        (22, (-30,52,81), (-15,56,128), (25,60,137), (55,55,94), (85,50,51), (93,28,54), (103,11,68)),
        (23, (-21,22,90), (6,33,129), (53,27,121), (72,5,79), (91,-17,37), (102,-39,59), (101,-64,35)),
        (18, (-19,53,74), (-47,67,116), (-86,49,94), (-91,24,56), (-98,-3,17), (-83,-24,28), (-76,-50,11)),
    ]
    if waves:
        layers[-1] = (18, (-11,54,88), (-41,59,112), (-79,45,89), (-88,21,51),
                      (-90,9,21), (-86,-22,33), (-68,-44,18))
    for i in range(10):
        if not waves and i >= 4:
            # On the short side comb the hair into the nape.
            a = (2.04, 2.46, 2.95, 3.39, 3.91, 4.4)[i-4]
            def back(r, da, z):
                return (r*sin(a+da), r*cos(a+da), z)
            length = 11*sin(i*2.4)+max(0, i-7)*13
            layers.append((32, back(29, -.62, 84), back(62, -.34, 130),
                back(98, -.26, 87), back(108, 0, 54), back(112, .26, 21),
                back(94, .28, length-32), back(58, .31, length-42)))
            continue
        angle = ((1.02, 1.44, 1.88, 2.32, 2.93, 3.29, 3.91, 4.27, 4.86, 5.21)
                 if waves else (1.05, 1.23, 1.55, 1.84))[i]
        drop = 56+12*sin(i*2.3)-37*min(0, cos(angle)) if waves else (49, 26, 41, 12)[i]
        z = rng.uniform(-7, 8)
        width = rng.uniform(21, 30)-9*min(0, cos(angle))
        if waves and 2 <= i <= 7:
            # Underlayer rolls in towards the neck under the longer waves.
            angle = (1.97, 2.40, 2.86, 3.31, 3.76, 4.21)[i-2]
            turn = (.18, -.16, -.23, .15, .19, -.14)[i-2]
            end = (-53, -71, -85, -72, -79, -56)[i-2]
            def nape(r, da, height):
                return (r*sin(angle+da), 1.12*r*cos(angle+da), height)
            layers.append((34, nape(54, -.28, 81), nape(97, -.23, 94),
                           nape(110, -.12, 53), nape(109, 0, 13),
                           nape(108, .12, -27), nape(94, turn, end+7),
                           nape(62, turn-.14, end)))
            continue
        turn = .21*sin(i*2.6+.6)*min(1, abs(sin(angle))+.22)
        def point(radius, da, height):
            a = angle-da if angle > pi else angle+da
            return (radius*sin(a), radius*cos(a)*(1+.15*max(0, -cos(a))), height+z)
        layers.append((width, point(72, -.3, 64), point(112, -.19, 64),
            point(115, .15+turn, 29), point(105, .14+turn, 10), point(91, .12+turn, -17),
            point(106, .21, -drop-3), point((110, 92, 103, 100, 90)[i % 5], .34-.5*turn, -drop+8*sin(i*3.7)+3)))
    for i, guide in enumerate(layers):
        steps = 12 if waves and 5 <= i <= 10 else 14
        lock(i+len(front), guide, steps if i >= 3 else 16)
    # The part curves back toward the crown. Cross the ends of the lifted
    # forelocks with lower layers that turn toward the occipital ridge.
    lock(24, (25, (-23,40,86), (-12,30,123), (22,-7,125), (49,-38,99),
              (69,-69,63), (82,-79,36), (70,-93,12)), 16)
    if waves:
        lock(25, (21, (-11,54,86), (-34,39,111), (-50,7,111), (-68,-24,85),
                  (-84,-52,55), (-78,-63,48), (-80,-74,28)), 16)
    else:
        lock(25, (21, (-14,54,87), (-42,42,117), (-65,7,113), (-75,-24,82),
                  (-84,-55,51), (-78,-63,48), (-72,-72,21)), 16)
    lock(26, (20, (-23,65,74), (-16,68,114), (17,49,123), (37,35,111),
              (57,21,99), (62,9,88), (75,-12,75)), 14)
    if waves:
        lock(27, (23, (-12,10,96), (-49,-18,116), (-48,-63,99), (-39,-87,77),
                  (-30,-111,51), (-39,-112,12), (-51,-106,-28)), 14)
    # Keep fine tips on selected contours. Intersecting wisps shimmer in motion.
    for i, guide in enumerate(front+layers):
        offset = Vector((rng.uniform(-6, 6), 4, rng.uniform(-6, 6)))
        path = [Vector(p)+offset*sin(j*pi/7) for j, p in enumerate(guide[1:])]
        path[-1] += Vector((2, 1, 5 if i % 2 else -6))
        width = rng.uniform(2, 4)
        if i in (2, 4, 6, 9, 12, 14):
            lock(i, (width, *path), 16, wisp=True)
    if waves:
        # Stagger the surface waves across the shorter, tucked underlayer.
        # The crest travels sideways before folding back at the neckline.
        rear = [
            (33, (14,-24,93), (73,-51,115), (96,-72,52), (78,-93,25),
             (60,-114,-2), (68,-96,-57), (98,-63,-46)),
            (35, (-19,-25,91), (19,-53,126), (67,-99,71), (45,-119,33),
             (23,-139,-5), (6,-126,-45), (54,-95,-68)),
            (32, (-34,-35,88), (-4,-74,116), (25,-124,53), (-9,-129,13),
             (-43,-134,-27), (-55,-96,-53), (-20,-90,-80)),
            (32, (-37,-21,83), (-72,-48,107), (-37,-105,61), (-64,-106,22),
             (-91,-107,-17), (-106,-68,-41), (-74,-65,-65)),
        ]
        for i, guide in enumerate(rear):
            lock(20+i, guide, 12)
        lock(18, (24, (-49,36,65), (-88,49,67), (-103,28,43), (-95,12,9),
                  (-87,-4,-25), (-112,-12,-38), (-91,-39,-61)), 12)
        lock(19, (18, (54,38,54), (91,52,57), (103,30,29), (91,7,6),
                  (79,-16,-17), (103,-34,-42), (76,-49,-61)), 12)
    else:
        lock(18, (15, (-36,71,52), (-23,105,103), (16,103,89), (31,108,54),
                  (46,113,19), (71,86,6), (91,68,14)), 12)
        # Comb the short side down from the part, leaving the ear exposed.
        lock(19, (19, (-16,80,59), (-37,96,91), (-62,81,72), (-75,58,40),
                  (-88,35,8), (-79,18,23), (-72,14,7)), 18)
        lock(20, (14, (-26,67,64), (-44,88,112), (-80,67,83), (-88,30,54),
                  (-97,7,27), (-83,-15,28), (-74,-30,6)), 17)
        lock(21, (9, (-39,73,59), (-14,108,80), (18,115,56), (39,107,36),
                  (60,99,16), (61,84,-4), (49,94,-24)), 18)
    # Fine strands cross the hairline and curl away from the main part.
    lock(1, (3, (-32,79,53), (-26,108,84), (4,114,62), (19,113,47),
             (34,112,32), (57,101,26), (69,82,14)), 18, wisp=True)
    lock(3, (3, (-22,80,62), (-41,92,72), (-62,83,53), (-68,74,31),
             (-74,64,11), (-76,59,6), (-70,66,-9)), 18, wisp=True)
    lock(2, (12, (-28,82,47), (-10,113,97), (15,119,84), (29,114,55),
             (47,105,32), (56,93,13), (73,80,9)), 18)
    if not waves:
        lock(19, (14, (-18,84,63), (-45,94,94), (-69,71,75), (-79,48,45),
                  (-89,25,15), (-78,12,23), (-71,4,2)), 15)
    # A narrow arc follows the part toward the back to hide the pole.
    lock(0, (11, (-25,65,77), (-23,49,115), (-13,34,119), (4,12,118),
             (21,-10,117), (32,-39,108), (48,-65,88)), 19, wisp=True)
    # Shorter independent arcs break up the pairs along the silhouette.
    if waves:
        lock(28, (15, (43, -9, 74), (87, -20, 92), (111, -39, 51), (97, -49, 15),
                  (83, -59, -21), (94, -69, -60), (74, -76, -69)), 13)
        lock(4, (5, (-27,76,68), (-3,113,104), (26,114,61), (42,107,44),
                 (58,100,27), (80,91,27), (92,68,52)), 18, wisp=True)
        lock(3, (4, (-40,73,67), (-70,79,86), (-102,52,42), (-85,56,9),
                 (-68,60,-24), (-78,48,-41), (-92,32,-30)), 16, wisp=True)
    else:
        lock(2, (6, (-26,82,63), (-11,113,89), (16,119,64), (35,110,47),
                 (54,101,30), (74,73,9), (66,70,-25)), 19, wisp=True)
        lock(5, (12, (-26,25,80), (-53,33,115), (-93,21,94), (-94,5,57),
                 (-95,-11,20), (-78,-22,26), (-73,-34,14)), 15)
    if waves:
        lock(2, (3.3, (-23,88,60), (-3,122,82), (16,118,64), (24,114,45),
                 (32,110,26), (47,107,14), (69,88,19)), 19, wisp=True)
        lock(4, (4, (-38,72,76), (-71,87,90), (-91,77,47), (-77,72,23),
                 (-63,67,-1), (-75,68,-25), (-83,55,-31)), 18, wisp=True)
    else:
        lock(7, (18, (-28,52,80), (-59,65,119), (-84,52,90), (-91,26,67),
                 (-98,0,44), (-93,-29,49), (-79,-46,14)), 16)
    if waves:
        # Loose ends trace the wave, then peel away across the tucked hair.
        lock(29, (4, (24,-80,65), (61,-103,54), (36,-138,21), (13,-139,-2),
                  (-10,-140,-25), (3,-116,-64), (32,-101,-72)), 16, wisp=True)
        lock(30, (5, (-27,-84,66), (-8,-121,50), (-26,-140,19), (-53,-124,-6),
                  (-80,-108,-31), (-68,-90,-58), (-31,-85,-71)), 16, wisp=True)
        lock(31, (3, (76,-52,54), (96,-82,29), (60,-103,4), (59,-107,-21),
                  (58,-111,-46), (83,-86,-60), (97,-61,-52)), 16, wisp=True)
    return support


def locks(surface, points, center, style, rng):
    """Layer curved hair cards along the fitted groom, sharing its material."""
    rows, cols = points.shape[:2]
    def sample(j, k):
        j = min(rows-1.001, max(1, j))
        k %= cols
        u, v = int(k), int(j)
        def row(i):
            return (1-k+u)*points[i, u]+(k-u)*points[i, (u+1) % cols]
        return Vector((1-j+v)*row(v)+(j-v)*row(v+1))

    counts = {'crop': 92, 'high_bun': 26}
    steps = 4 if style == 'crop' else 6
    for index in range(counts[style]):
        k = (index*.618034 % 1)*cols
        phase = rng.uniform(-pi, pi)
        width = rng.uniform(.006, .012)
        if style == 'crop':
            start = rng.uniform(2, rows-2)
            width = rng.uniform(.006, .009)
        else:
            start = 1.65
        path = []
        for i in range(steps+1):
            t = i/steps
            if style == 'crop':
                j = start+.7*t+.48*sin(5*t+phase)
                col = k+.48*cos(5*t+phase)
            else:
                j = start+4*t
                col = k+.5*sin(3*t+phase)
            p = sample(j, col)
            n = (p-center).normalized()
            lift = .009 if style == 'crop' else .0018
            p += n*(lift*sin(pi*t)-.001*cos(2*pi*t))
            path.append(p)
        for i, p in enumerate(path):
            t = i/steps
            n = (p-center).normalized()
            direction = path[min(steps,i+1)]-path[max(0,i-1)]
            side = direction.cross(n).normalized()
            for sign in (-1, 1):
                q = p+side*(sign*width*(1-.4*t))
                a = surface.point(q, (n+side*(sign*.18)).normalized(), [.95]*3)
                surface.vertices[a].append([((index % 4)+.5+.49*sign)/4, .506+.49*t])
            if i:
                surface.quad(a-3, a-2, a, a-1)


def groom(style, head, center, curves):
    n, rows = {'waves': (36, 11), 'sweep': (36, 11), 'crop': (36, 9),
               'high_bun': (36, 11), 'fade': (52, 13)}[style]
    angles = np.arange(n)*2*pi/n
    c = np.cos(angles)
    edges = .46*np.maximum(0, c)**1.33 + .66*np.minimum(0, c)
    if style == 'crop':
        edges += .018*np.cos(3*angles)+.026*np.sin(11*angles)
    if style == 'high_bun':
        edges += .05*np.maximum(0, c)**2+.04*np.sin(3*angles)+.015*np.cos(9*angles)
    if style == 'waves':
        edges -= .41*np.clip((.72-c)*4, 0, 1)*np.clip(1+c, .47, 1)
    if style in ('waves', 'sweep'):
        edges += .043*np.sin(3*angles+.8)*np.maximum(0, c)-.05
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
        if style in ('waves', 'sweep'):
            grid = radii+.39*(grid-radii)
            # Round the foundation under the elevated front locks.
            ridge = np.clip(rays[:, :, 2]*2-.5, 0, 1)*np.maximum(0, c)
            grid = np.maximum(grid, radii+ridge*.010)
        if style == 'waves':
            # Fill out the underside of the bob as it curves under the ears.
            grid = np.maximum(grid, radii+.009*(1-c*c)*np.clip(.6-rays[:, :, 2], 0, 1))
        if style == 'crop':
            grid = radii+np.clip(rays[:, :, 2]*1.8, .08, 1)*(grid-radii)
        grid = np.maximum(grid, radii)
        smooth = (np.roll(grid, 1, axis=1)+np.roll(grid, -1, axis=1)+2*grid)/4
        radii = np.maximum(radii, .35*grid+.65*smooth)
    if style == 'crop':
        radii[2:-1] += np.random.default_rng(52).uniform(0, .006, radii[2:-1].shape)
    radii[-1] = radii[-1].max()
    if style in ('waves', 'sweep'):
        # Stagger the ends of the locks and follow the off-centre part.
        for k, a in enumerate(angles):
            fringe = .002*sin(7*a)*max(0, cos(a))
            if style == 'waves':
                fringe -= max(0, .65-cos(a))*max(0, 1+cos(a))*(.009+.006*sin(9*a))
            for j in range(4):
                rays[j, k, 2] += fringe*(1-j/4)/radii[j, k]
    points = np.array(center)+rays*radii[:, :, None]
    # Roll the exposed edge back into the scalp.
    points = np.concatenate([points[:1]-rays[:1]*.008, points])
    rng = np.random.default_rng(926)
    shade = rng.uniform(.65, 1.0, points.shape[:2])
    if style in ('waves', 'sweep'):
        shade = .55+.45*shade
    shade[0] = .35
    uv = np.linspace(.01, .99, rows+2)[:, None]*np.ones(n)
    surface = Surface()
    if style in ('waves', 'sweep'):
        # Close gaps below raised locks. Each scalp ray picks up the smooth
        # falloff of nearby guide points, leaving a recess for contact shade.
        for p, width in parted_locks(surface, center, style, rng):
            projection = rays @ p
            dist2 = np.maximum(0, p @ p-projection**2)
            depth = projection-.005-dist2/(4*width)
            radii[2:] = np.maximum(radii[2:], depth[2:])
        # Keep the underlying scalp continuous across the off-centre part.
        x, y, z = np.moveaxis(rays, 2, 0)
        dome = .120+.006*y-.024*x*x-.008*y*y
        radii[:] = np.maximum(radii, dome*np.clip((z-.58)*6, 0, 1))
        crown = radii[6:]
        crown[:] = np.maximum(crown, .5*crown+.25*(np.roll(crown, 1, 1)+np.roll(crown, -1, 1)))
        crown[-1] = crown[-1].max()
        points[3:] = np.array(center)+rays[2:]*radii[2:, :, None]
    parts = {'hair': surface}
    # Keep the blended hairline separate from depth-writing locks. Compute
    # both sets of normals together to avoid a seam where they meet.
    if style != 'fade':
        parts['roots'] = Surface()
    band(surface, points, shade[:, :, None]*np.ones(3), uv, parts.get('roots'), style in ('waves', 'sweep'))
    if style in ('crop', 'high_bun'):
        locks(surface, points, center, style, rng)
    if style == 'high_bun':
        pole = Vector((0, -.36, .933)).normalized()
        tie = center+pole*.12
        knots = np.empty((9, 13, 3))
        for j, k in np.ndindex(knots.shape[:2]):
            a, lat = 2*pi*k/13, (j/8-.5)*(pi-.002)
            r = .034+.006*cos(4*a+lat*3)+.004*sin(3*a-lat*5)
            knots[j, k] = tie+Vector((r*sin(a)*cos(lat)+.008*sin(lat), r*cos(a)*cos(lat), .031*sin(lat)+.007*sin(2*a)*cos(lat)))
        band(surface, knots, rng.uniform(.72, 1., (9, 13, 1))*np.ones(3), np.linspace(.18, .99, 9)[:, None]*np.ones(13))
    return {'hair': parts}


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
            groom_texture(style)
            # Unsuffixed MakeHuman fallback has eyes 5 cm higher.
            for part in parts['hair'].values():
                for vertex in part.vertices:
                    vertex[0][1] += .05
            save(name, parts)
        center = Vector((0, -.015, 1.708))
        save(name+'@'+key.replace('player', 'ubc'), groom(style, vanguard, center, curves.get(style)))


knit_texture()
for key in ('char.player', 'char.player.f'):
    build(key)
