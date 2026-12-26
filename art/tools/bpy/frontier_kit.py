"""The builder of the frontier's three kits (docs/FRONTIER.md "The building kit"), on top of
station_kit and city_kit: every helper makes the mesh AND its solids, so nobody types a collider.

    import frontier_kit as fk
    fk.kit('compact')
    wall = fk.paint('Harbour concrete', 'cfc6b4', tex='concrete')
    fk.room(0, 0, 12, 8, 0, 4, wall, south=[fk.door(0)], north=[fk.window(-3, 2)])
    fk.point('door', 0, 4.2, turn=0)
    fk.export('shed', 'Net shed')
    fk.done()

One unit is one metre. In Blender +Y is the front, so +X is on the LEFT of whoever stands before
it; `turn` is clockwise from above, 0 = +Y, 90 = +X. The game has the front on +Z and X
mirrored: export() does that for the solids and the points, as the client does for the mesh.
A wall runs a -> b with its outer face on the RIGHT: go round a building counterclockwise.
"""
import contextlib
import json
import math
import struct as pack

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

import city_kit as city
import station_kit as sk

DOOR, BAY = (1.6, 2.6), (5.6, 4.8)      # clear openings; the least is 1.4 x 2.4 and 5.0 x 4.6
STOREY, FLOOR = 4.0, .08                # a ground floor's top: a body steps 0.15 onto a box
SLOPE = 34.                             # stairs; the most is 35
sides = (-1, 1)
G = Matrix(((-1, 0, 0), (0, 0, 1), (0, 1, 0)))   # Blender -> the game's frame
_kit, _solids, _points, _pits, _marks, _paints, _rows = '', [], [], [], {}, {}, []
_empties, _part = [], ''   # what is only a place in the file: lamps, the end of a part's way
_fine = 0
SOURCE = None   # the script that makes the pieces, where it is not frontier_<kit>.py


def kit(name):
    global _kit
    _kit = name


ALIAS = {}            # finish -> finish: export() paints a whole piece again, for one shape in several liveries


# ---- finishes ----------------------------------------------------------------------------------

SPAN = dict(concrete=4, plate=4, steel=4, ribs=2, tarmac=8, slabs=4, tread=1, cloth=2, timber=2, leaves=2, shell=4, rooms=4, plaster=4, rock=6, bark=1.5, gravel=2.4)


def paint(name, rgb, rough=.8, metal=0., light=0., tex=None, span=None, alpha=1., bump=1., card=False):
    """A finish. tex: a sheet of frontier_tex, tinted by rgb. Roughness and metal then come from
    the sheet, times these (so 1 and 1 is as drawn). alpha < 1 is glass one sees through.
    card: cut-out leaves from frontier_sprigs (frontier_curve.card)."""
    if name in sk.materials:
        return name
    if tex and not card:
        rough, metal = (1. if rough == .8 else rough), (1. if metal == 0. else metal)
    sk.finish(name, rgb, rough, metal, light)
    m = sk.materials[name]
    m.use_backface_culling = True
    nt, p = m.node_tree, m.node_tree.nodes['Principled BSDF']
    p.inputs['Alpha'].default_value = alpha
    _paints[name] = dict(rgb=list(m.diffuse_color[:3]), rough=rough, metal=metal, light=light, tex=tex,
                         span=span or SPAN.get(tex, 4), alpha=alpha, bump=bump, card=card)
    if tex and not card:                                          # only for the pictures: export() writes its own
        def sheet(end, data):
            n = nt.nodes.new('ShaderNodeTexImage')
            n.image = bpy.data.images.load(str(sk.art/f'tex/frontier_{tex}{end}.jpg'), check_existing=True)
            n.image.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
            return n.outputs['Color']
        mix = nt.nodes.new('ShaderNodeMix')
        mix.data_type, mix.blend_type = 'RGBA', 'MULTIPLY'
        mix.inputs['Factor'].default_value = 1
        nt.links.new(sheet('', False), mix.inputs[6])
        mix.inputs[7].default_value = m.diffuse_color
        nt.links.new(mix.outputs[2], p.inputs['Base Color'])
        if light:
            nt.links.new(mix.outputs[2], p.inputs['Emission Color'])
        sep = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(sheet('_r', True), sep.inputs[0])
        for out, k, to in (('Green', rough, 'Roughness'), ('Blue', metal, 'Metallic')):
            mul = nt.nodes.new('ShaderNodeMath')
            mul.operation = 'MULTIPLY'
            mul.inputs[1].default_value = k
            nt.links.new(sep.outputs[out], mul.inputs[0])
            nt.links.new(mul.outputs[0], p.inputs[to])
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nm.inputs['Strength'].default_value = bump
        nt.links.new(sheet('_n', True), nm.inputs['Color'])
        nt.links.new(nm.outputs[0], p.inputs['Normal'])
    if card:
        n = nt.nodes.new('ShaderNodeTexImage')
        n.image = bpy.data.images.load(str(sk.art/f'tex/frontier_{tex}.png'), check_existing=True)
        nt.links.new(n.outputs['Color'], p.inputs['Base Color'])
        nt.links.new(n.outputs['Alpha'], p.inputs['Alpha'])
    return name


# ---- solids, points, layers ----------------------------------------------------------------------

def _turned(turn=0., tilt=0., roll=0.):
    """Clockwise from above by turn, then the front raised by tilt, the right side lowered by roll."""
    r = math.radians
    return Matrix.Rotation(r(-turn), 3, 'Z') @ Matrix.Rotation(r(tilt), 3, 'X') @ Matrix.Rotation(r(roll), 3, 'Y')


def solid(x, y, z, w, d, h, turn=0., tilt=0., roll=0., kind='box'):
    """Only the solid: middle, size, and how it is turned."""
    q = (G @ _turned(turn, tilt, roll) @ G.transposed()).to_quaternion()
    c = G @ Vector((x, y, z))
    _solids.append(dict(kind=kind, center=[round(v, 4) for v in c], half=[round(v/2, 4) for v in (w, h, d)],
                        quat=[round(v, 6) for v in (q.x, q.y, q.z, q.w)]))


def point(name, x, y, z=0., turn=0.):
    """door, bay, stock.N, post.N, work.N, capture, spawn, roof: where the feet are and where one looks."""
    c = G @ Vector((x, y, z))
    _points.append(dict(name=name, pos=[round(v, 3) for v in c], yaw=round(-turn % 360, 2)))


def pit(x0, y0, x1, y1):
    """No ground under this part: water or a gorge. For the checker only."""
    _pits.append([round(v, 3) for v in (-x1, y0, -x0, y1)])


@contextlib.contextmanager
def mark(name):
    """What is drawn inside changes with the owner: a node of its own, mark.<name>."""
    old, sk.bm = sk.bm, _marks.setdefault(name, bmesh.new())
    try:
        yield
    finally:
        sk.bm = old


@contextlib.contextmanager
def moving(how, axis, x, y, z, much, work=False):
    """What is drawn inside moves in the client (KitMoves.cs), so it must have no solid. how: 'turn', much degrees a
    second round the axis through x y z; 'swing', much degrees to and fro; 'step', much centimetres a second along the
    axis and back again after x metres, for things in a row on a belt. work: only while its place has work (KitMoves.cs)."""
    hard = len(_solids)
    with mark(('work_' if work else 'go_')+'_'.join([how, axis]+[f'{v:g}' for v in (round(x, 3), round(y, 3), round(z, 3), much)])):
        yield
    if len(_solids) > hard:
        raise ValueError(f'{how} at {x} {y} {z}: what moves has a solid, and the server would leave it where it is')


def part(name, x=0., y=0., z=0.):
    """The whole piece is a part that moves, and x y z is the end of its way from where it stands. Its node is
    part.<name>, with an empty part.<name>.end; the client gives it a node of its own (KitTown.cs)."""
    global _part
    _part = name
    _empties.append((f'part.{name}.end', x, y, z))


def glow(x, y, z, color='ffcf94', reach=9., power=1.):
    """A lamp that lights what is round it, without a shadow. The lamp itself is drawn beside it."""
    _empties.append((f'light_{len(_empties)}_{color}_{reach:g}_{power:g}', x, y, z))


@contextlib.contextmanager
def stocked(good, n):
    """What is drawn inside is the n-th case (from 1) of what the place has in store: 'supply', 'raw', or 'work' for what
    lies there while the place works. The client shows as many as the server says there are (KitMoves.cs), so it has no
    solid: give what holds them one."""
    hard = len(_solids)
    with mark(f'stock_{good}_{n}'):
        yield
    if len(_solids) > hard:
        raise ValueError(f'{good} {n}: a case that comes and goes has a solid, and the server would leave it there')


@contextlib.contextmanager
def fine():
    """What is drawn inside is left out of lod1: bolts, rails, furniture, frames."""
    global _fine
    bm = sk.bm
    tag = bm.faces.layers.int.get('fine') or bm.faces.layers.int.new('fine')
    outer = _fine

    def seal(v):                                       # a new face has 0: say what it was made as
        for f in bm.faces:
            if not f[tag]:
                f[tag] = v
    seal(1 if outer else 2)
    _fine = 1
    try:
        yield
    finally:
        _fine = outer
        seal(1)


# ---- shapes ----------------------------------------------------------------------------------------

def face(points, color, out=None):
    """One face; `out` is about where it looks."""
    f = sk.bm.faces.new([sk.bm.verts.new(p) for p in points])
    f.normal_update()
    if out is not None and f.normal.dot(Vector(out)) < 0:
        f.normal_flip()
    f.material_index = list(sk.materials).index(color)
    return f


def shape(points, faces, color, bevel=0., cuts=1):
    sk.shape(points, faces, color, bevel, cuts)


def box(x, y, z, w, d, h, color, turn=0., tilt=0., roll=0., bevel=0., cuts=1, hard=False, kind='box'):
    """A box by its MIDDLE. hard: with its solid."""
    r, c = _turned(turn, tilt, roll), Vector((x, y, z))
    pts = [c+r @ Vector((a*w/2, b*d/2, e*h/2)) for e in sides for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    sk.shape(pts, [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],
             color, bevel, cuts)
    if hard:
        solid(x, y, z, w, d, h, turn, tilt, roll, kind)


def block(x, y, z0, z1, w, d, color, turn=0., bevel=0., hard=True):
    """A box that stands from z0 to z1, with its solid."""
    box(x, y, (z0+z1)/2, w, d, z1-z0, color, turn, bevel=bevel, hard=hard)


def tier(x, y, z0, z1, w0, d0, w1, d1, color, dx=0., dy=0., turn=0., bevel=0., hard=True):
    """A block with battered walls: size w0 d0 at the foot, w1 d1 at the top, which is off by dx dy.
    Its solid is as wide as halfway up."""
    r = _turned(turn)
    pts = [Vector((x, y, 0))+r @ Vector((a*w0/2, b*d0/2, z0)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    pts += [Vector((x, y, 0))+r @ Vector((dx+a*w1/2, dy+b*d1/2, z1)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    sk.shape(pts, [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], color, bevel)
    if hard:
        n = max(1, round(max(abs(w0-w1), abs(d0-d1), 2*abs(dx), 2*abs(dy))/.8))
        for i in range(n):                           # in courses, where the batter is big
            t, h = (i+.5)/n, (z1-z0)/n
            m = r @ Vector((dx*t, dy*t, 0))
            solid(x+m.x, y+m.y, z0+h*(i+.5), w0+(w1-w0)*t, d0+(d1-d0)*t, h, turn)


def prism(points, z0, z1, color, bevel=0., top=None):
    """A flat outline (x, y) raised from z0 to z1. No solid. top: another finish for its lid."""
    n = len(points)
    pts = [(x, y, z) for z in (z0, z1) for x, y in points]
    walls = [(j, (j+1) % n, (j+1) % n+n, j+n) for j in range(n)]
    if top:
        sk.shape(pts, walls, color)
        face([(x, y, z1) for x, y in points], top, (0, 0, 1))
    else:
        sk.shape(pts, [tuple(range(n)), tuple(range(n, 2*n))]+walls, color, bevel)


def bar(a, b, r, color, n=6):
    """A round bar or pipe."""
    city.bar(a, b, r, color, n)


def pipe(points, r, color, n=8, hard=False):
    """A pipe through points, with a flange at each end. hard: solids for its straight lengths."""
    sk.tube(points, r, color, n, smooth=True)
    for a, b in ((points[0], points[1]), (points[-1], points[-2])):
        a, b = Vector(a), Vector(b)
        sk.tube([a, a+(b-a).normalized()*r*.35], r*1.35, color, n)
    if hard:
        for a, b in zip(points, points[1:]):
            a, b = Vector(a), Vector(b)
            v = b-a
            flat = math.hypot(v.x, v.y)
            solid(*((a+b)/2), 2*r, v.length+(r if len(points) > 2 else 0), 2*r,
                  math.degrees(math.atan2(v.x, v.y)) if flat > 1e-4 else 0, math.degrees(math.atan2(v.z, flat)))


def lathe(x, y, profile, color, n=16, smooth=True, hard=False, turn=0.):
    """(radius, z) from the bottom up. hard: solids for a round thing, n/4 boxes per course (8 and up is round)."""
    city.lathe(x, y, profile, color, n, smooth, turn)
    if hard:
        for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
            if z1-z0 > .05:
                disc_solid(x, y, max(r0, r1), z0, z1, max(6, n//2*2 if n < 12 else 12))


def disc_solid(x, y, r, z0, z1, n=12, inner=0.):
    """Boxes that fill a round plan: across it, or a ring from inner to r."""
    r2 = r*math.cos(math.pi/n)
    if inner <= 0:
        for i in range(n//2):
            solid(x, y, (z0+z1)/2, 2*r*math.sin(math.pi/n), 2*r2, z1-z0, 360*i/n)
        return
    for i in range(n):
        a = math.tau*i/n
        m = (inner*math.cos(math.pi/n)+r2)/2
        solid(x+m*math.sin(a), y+m*math.cos(a), (z0+z1)/2, 2*r*math.sin(math.pi/n), r2-inner*math.cos(math.pi/n), z1-z0, 360*i/n)


# ---- walls -------------------------------------------------------------------------------------------

def door(at, w=DOOR[0], h=DOOR[1], leaf=None, frame=True):
    """A way through on foot, its middle `at` metres from the middle of the wall. leaf: the finish of
    a sliding leaf that stands open beside it, inside."""
    return dict(at=at, w=w, lo=0., hi=h, leaf=leaf, frame=frame, pane=None)


def bay(at, w=BAY[0], h=BAY[1], shutter=None):
    """A way in for trucks. shutter: the finish of the rolled-up door."""
    return dict(at=at, w=w, lo=0., hi=h, shutter=shutter, frame=True, pane=None)


def window(at, w=2., h=1.2, sill=1.1, pane=None, bars=0):
    """Open: one can shoot through. With a pane (a finish) it is shut and solid; bars: mullions."""
    return dict(at=at, w=w, lo=sill, hi=sill+h, frame=True, pane=pane, bars=bars)


FRAME = dict(color=None, glow=None)   # what frames are made of; a kit sets it once


def wall(a, b, z0, h, out, inn=None, openings=(), t=.4, frame=None, hard=True):
    """A wall from a to b (its middle line), outer face on the right. inn: the finish inside."""
    a, b = Vector((*a, 0)), Vector((*b, 0))
    long = (b-a).length
    u = (b-a)/long
    v = Vector((u.y, -u.x, 0))                        # outwards
    turn = math.degrees(math.atan2(v.x, v.y))
    inn, frame = inn or out, frame or FRAME['color']
    mid = (a+b)/2

    def at(s, q, z):
        p = mid+u*s+v*q
        return (p.x, p.y, z0+z)

    cuts = sorted({-long/2, long/2, *(o['at']+k*o['w']/2 for o in openings for k in sides)})
    for o in openings:
        if o['at']-o['w']/2 < -long/2-1e-6 or o['at']+o['w']/2 > long/2+1e-6 or o['hi'] > h+1e-6:
            raise ValueError(f"opening {o} is outside a wall of {long:.2f} x {h}")
    rects = []
    for s, e in zip(cuts, cuts[1:]):
        if e-s < 1e-6:
            continue
        holes = sorted((o['lo'], o['hi']) for o in openings if abs(o['at']-(s+e)/2) < o['w']/2)
        lo = 0.
        for p, q in holes+[(h, h)]:
            if p-lo > 1e-6:
                rects.append([s, e, lo, p])
            lo = q
    whole = []                                         # full pieces side by side are one
    for r in rects:
        if whole and whole[-1][2:] == r[2:] and abs(whole[-1][1]-r[0]) < 1e-6:
            whole[-1][1] = r[1]
        else:
            whole.append(r)
    for s, e, lo, hi in whole:
        for q, c in ((t/2, out), (-t/2, inn)):
            face([at(s, q, lo), at(e, q, lo), at(e, q, hi), at(s, q, hi)], c, v*q)
        if hard:
            m = at((s+e)/2, 0, (lo+hi)/2)
            solid(*m, e-s, t, hi-lo, turn)
    ends = [((-long/2, 0, -long/2, h), -u), ((long/2, 0, long/2, h), u)]
    if not any(o['lo'] <= 0 and abs(abs(o['at'])+o['w']/2-long/2) < 1e-6 for o in openings):
        for (s, lo, _, hi), n in ends:
            face([at(s, -t/2, lo), at(s, t/2, lo), at(s, t/2, hi), at(s, -t/2, hi)], out, n)
    face([at(-long/2, -t/2, h), at(long/2, -t/2, h), at(long/2, t/2, h), at(-long/2, t/2, h)], out, (0, 0, 1))
    for o in openings:
        s, e, lo, hi = o['at']-o['w']/2, o['at']+o['w']/2, o['lo'], o['hi']
        for x, n in ((s, u), (e, -u)):
            face([at(x, -t/2, lo), at(x, t/2, lo), at(x, t/2, hi), at(x, -t/2, hi)], out, n)
        face([at(s, -t/2, hi), at(e, -t/2, hi), at(e, t/2, hi), at(s, t/2, hi)], out, (0, 0, -1))
        if lo > 0:
            face([at(s, -t/2, lo), at(e, -t/2, lo), at(e, t/2, lo), at(s, t/2, lo)], out, (0, 0, 1))
        with fine():
            _trim(o, at, turn, t, frame, lo)
        if o['pane']:
            box(*at(o['at'], 0, (lo+hi)/2), e-s, .06, hi-lo, o['pane'], turn, hard=hard)
            with fine():
                for i in range(o.get('bars', 0)):
                    box(*at(s+(e-s)*(i+1)/(o['bars']+1), 0, (lo+hi)/2), .08, .14, hi-lo, frame or out, turn)
        if o.get('leaf'):
            box(*at(o['at']+o['w']-.05, -t/2-.09, hi/2), o['w']-.05, .1, hi-.04, o['leaf'], turn)
        if o.get('shutter'):
            box(*at(o['at'], -t/2-.32, hi+.05), o['w']+.3, .55, .55, o['shutter'], turn, bevel=.12)


def _trim(o, at, turn, t, frame, lo):
    """The frame of an opening: proud of both faces, never in the clear way."""
    if not frame or not o['frame']:
        return
    w, hi, k = o['w'], o['hi'], .14 if o['hi']-lo < 3 else .3
    for q in sides:
        box(*at(o['at']+q*(w/2+k/2), 0, (lo+hi)/2), k, t+.12, hi-lo, frame, turn)
    box(*at(o['at'], 0, hi+k/2), w+2*k, t+.16, k, frame, turn)
    if lo > 0:
        box(*at(o['at'], 0, lo-.05), w+2*k, t+.2, .1, frame, turn)
    elif FRAME['glow']:
        box(*at(o['at'], t/2+.14, hi+k+.09), w*.7, .16, .1, FRAME['glow'], turn)


def room(x, y, w, d, z0, h, out, inn=None, north=(), south=(), east=(), west=(), t=.4, frame=None, skip=''):
    """Four walls whose OUTER faces are w by d. north is +Y (the front), east +X. Each takes openings
    whose `at` runs to the right as one looks at that wall from outside. skip: 'n', 's', 'e', 'w'."""
    a, b, k = w/2-t/2, d/2-t/2, t/2
    runs = dict(s=((-a-k, -b), (a+k, -b), south), n=((a+k, b), (-a-k, b), north),
                e=((a, -b+k), (a, b-k), east), w=((-a, b-k), (-a, -b+k), west))
    for key, (p, q, holes) in runs.items():
        if key not in skip:
            wall((x+p[0], y+p[1]), (x+q[0], y+q[1]), z0, h, out, inn, holes, t, frame)


# ---- floors, roofs -----------------------------------------------------------------------------------

def slab(x0, y0, x1, y1, top, color, t=.3, under=None, edge=None, holes=()):
    """A floor whose top is at `top`, with holes (x0, y0, x1, y1). under: its ceiling's finish."""
    xs = sorted({x0, x1, *(min(max(v, x0), x1) for h in holes for v in (h[0], h[2]))})
    ys = sorted({y0, y1, *(min(max(v, y0), y1) for h in holes for v in (h[1], h[3]))})
    nx, ny = len(xs)-1, len(ys)-1

    def open_(i, j):
        if not (0 <= i < nx and 0 <= j < ny):
            return True
        x, y = (xs[i]+xs[i+1])/2, (ys[j]+ys[j+1])/2
        return any(h[0] < x < h[2] and h[1] < y < h[3] for h in holes)
    done = set()
    edge, under = edge or color, under or color
    for j in range(ny):
        for i in range(nx):
            if open_(i, j):
                continue
            for di, dj, p, q in ((-1, 0, (0, 0), (0, 1)), (1, 0, (1, 0), (1, 1)), (0, -1, (0, 0), (1, 0)), (0, 1, (0, 1), (1, 1))):
                if open_(i+di, j+dj):
                    (ax, ay), (bx, by) = [(xs[i+m[0]], ys[j+m[1]]) for m in (p, q)]
                    face([(ax, ay, top-t), (bx, by, top-t), (bx, by, top), (ax, ay, top)], edge, (di, dj, 0))
            if (i, j) in done:
                continue
            e = i
            while e+1 < nx and not open_(e+1, j) and (e+1, j) not in done:
                e += 1
            f = j
            while f+1 < ny and all(not open_(k, f+1) and (k, f+1) not in done for k in range(i, e+1)):
                f += 1
            done |= {(k, m) for k in range(i, e+1) for m in range(j, f+1)}
            ax, bx, ay, by = xs[i], xs[e+1], ys[j], ys[f+1]
            face([(ax, ay, top), (bx, ay, top), (bx, by, top), (ax, by, top)], color, (0, 0, 1))
            face([(ax, ay, top-t), (bx, ay, top-t), (bx, by, top-t), (ax, by, top-t)], under, (0, 0, -1))
            solid((ax+bx)/2, (ay+by)/2, top-t/2, bx-ax, by-ay, t)


def footing(x0, y0, x1, y1, color, floor=None, deep=1.5, lip=.0):
    """The ground floor of a building and what it stands on: it reaches down for uneven ground."""
    slab(x0-lip, y0-lip, x1+lip, y1+lip, FLOOR, floor or color, deep, color, color)


def parapet(x0, y0, x1, y1, z, color, h=1.1, t=.3, cap=None, gaps=()):
    """A low wall round a roof: cover. gaps: (side, from, to) with side n, s, e or w, in metres along X or Y."""
    runs = dict(s=(x0, x1, lambda p, q: ((p, y0+t/2), (q, y0+t/2))), n=(x0, x1, lambda p, q: ((q, y1-t/2), (p, y1-t/2))),
                e=(y0+t, y1-t, lambda p, q: ((x1-t/2, p), (x1-t/2, q))), w=(y0+t, y1-t, lambda p, q: ((x0+t/2, q), (x0+t/2, p))))
    for key, (lo, hi, line) in runs.items():
        for g0, g1 in sorted((g[1], g[2]) for g in gaps if g[0] == key)+[(hi, hi)]:
            if g0-lo > .05:
                a, b = line(lo, g0)
                wall(a, b, z, h, color, t=t, frame=None)
                if cap:
                    m = (Vector((*a, 0))+Vector((*b, 0)))/2
                    with fine():
                        box(m.x, m.y, z+h+.05, *((g0-lo, t+.14) if key in 'ns' else (t+.14, g0-lo)), .1, cap)
            lo = g1


def rail(points, z, color, h=1.1, every=2., hard=True, posts=None):
    """A railing through plan points at floor height z, or through (x, y, z) points for a slope."""
    pts = [Vector((p[0], p[1], p[2] if len(p) > 2 else z)) for p in points]
    up = Vector((0, 0, 1))
    with fine():
        for i, (a, b) in enumerate(zip(pts, pts[1:])):
            n = max(1, round((b-a).length/every))
            for k in range(0 if i == 0 else 1, n+1):
                p = a+(b-a)*k/n
                box(p.x, p.y, p.z+h/2, .08, .08, h, posts or color)
            v, flat = b-a, math.hypot(b.x-a.x, b.y-a.y)
            turn, tilt = math.degrees(math.atan2(v.x, v.y)), math.degrees(math.atan2(v.z, flat))
            for q, s in ((h-.05, .1), (h*.52, .06)):
                box(*((a+b)/2+up*q), s, v.length+s, s, color, turn, tilt)
    if hard:
        for a, b in zip(pts, pts[1:]):
            v, flat = b-a, math.hypot(b.x-a.x, b.y-a.y)
            solid(*((a+b)/2+up*h/2), .1, v.length, h*math.cos(math.atan2(v.z, flat)),
                  math.degrees(math.atan2(v.x, v.y)), math.degrees(math.atan2(v.z, flat)))


def stairs(x, y, z0, z1, turn, color, w=DOOR[0], hand=None, rails='lr', shut=False, step=None, slope=SLOPE):
    """A flight from (x, y), the middle of its foot, up towards `turn`. Returns (x, y) of its head,
    where a floor or a landing at z1 begins. hand: the railing's finish; rails: which sides, l and r
    going up; shut: filled to the ground."""
    rise = z1-z0
    run = rise/math.tan(math.radians(slope))
    r = _turned(turn)
    go, side = r @ Vector((0, 1, 0)), r @ Vector((1, 0, 0))
    foot = Vector((x, y, z0))
    n = math.ceil(rise/.19)
    d, h = run/n, rise/n
    with (contextlib.nullcontext() if shut else fine()):
        for i in range(n):
            top = z0+h*(i+1)
            low = z0 if shut else top-max(.07, h*.6)
            p = foot+go*(d*(i+.5))
            box(p.x, p.y, (top+low)/2, w, d+(0 if shut else .04), top-low, step or color, turn)
    if not shut:
        for k in sides:
            p = foot+go*run/2+side*k*(w/2+.05)
            box(p.x, p.y, (z0+z1)/2-.02, .1, math.hypot(run, rise), .34, color, turn, slope)
    long = math.hypot(run, rise)
    parts = math.ceil(long/3.8)                       # the server looks for treads 3 m around
    thick, n_ = .24, Vector((0, 0, 1))*math.cos(math.radians(slope))-go*math.sin(math.radians(slope))
    for i in range(parts):
        p = foot+(go*run+Vector((0, 0, rise)))*(i+.5)/parts-n_*thick/2
        solid(*p, w+.02, long/parts, thick, turn, slope, kind='tread')
    if shut:
        for i in range(1, max(2, round(run/1.2))):
            m = max(2, round(run/1.2))
            p = foot+go*run*(i+.5)/m
            top = rise*i/m-.3
            if top > .2:
                solid(p.x, p.y, z0+top/2, w, run/m, top, turn)
    for key, k in (('l', -1), ('r', 1)):
        if key in rails:
            p = foot+side*k*(w/2+.06)
            q = p+go*run+Vector((0, 0, rise))
            rail([tuple(p), tuple(q)], 0, hand or color)
    head = foot+go*run
    p = head+go*.14                                   # a lip, so that a floor may begin a hand further on
    box(p.x, p.y, z1-.06, w, .3, .1, step or color, turn, hard=True)
    return head.x, head.y


def ramp(x, y, z0, z1, turn, w, long, color, side=None, deep=1.5):
    """A drivable slope from (x, y), the middle of its foot; its box is one, a vehicle stands on it."""
    r = _turned(turn)
    go, s = r @ Vector((0, 1, 0)), r @ Vector((1, 0, 0))
    f = Vector((x, y, 0))
    a = [f+s*k*w/2 for k in sides]
    b = [p+go*long for p in a]
    pts = [Vector((p.x, p.y, z)) for p, z in zip(a+b[::-1], (z0, z0, z1, z1))]
    low = [Vector((p.x, p.y, min(z0, z1)-deep)) for p in pts]
    face(pts, color, (0, 0, 1))
    for i in range(4):
        j = (i+1) % 4
        face([low[i], low[j], pts[j], pts[i]], side or color, (pts[i]+pts[j])/2-sum(pts, Vector())/4)
    tilt = math.atan2(z1-z0, long)
    n = Vector((0, 0, 1))*math.cos(tilt)-go*math.sin(tilt)
    m = f+go*long/2+Vector((0, 0, (z0+z1)/2))-n*.3
    solid(*m, w, math.hypot(long, z1-z0), .6, turn, math.degrees(tilt))
    if deep > .8:
        solid(*(f+go*long*.5)[:2], min(z0, z1)-deep/2-.05, w, long, deep-.1, turn)


def letters(text, x, y, z, size, turn, color, out=.02):
    """Painted lettering on a wall that looks towards turn, its middle at x y z."""
    if 'stencil' not in bpy.data.fonts:
        bpy.data.fonts.load(str(sk.art.parent/'client/godot/fonts/Staatliches-Regular.ttf')).name = 'stencil'
    curve = bpy.data.curves.new(text, 'FONT')
    curve.body, curve.size, curve.font, curve.resolution_u = text, size, bpy.data.fonts['stencil'], 0
    curve.align_x, curve.align_y = 'CENTER', 'CENTER'
    mesh = bpy.data.objects.new(text, curve).to_mesh()
    r = _turned(turn)
    n, s = r @ Vector((0, 1, 0)), r @ Vector((-1, 0, 0))   # it reads from outside
    pts = [Vector((x, y, z))+n*out+s*p.co.x+Vector((0, 0, p.co.y)) for p in mesh.vertices]
    with fine():
        for f in mesh.polygons:
            try:
                face([pts[i] for i in f.vertices], color, n)
            except ValueError:
                pass                                  # a stroke that crosses itself in the font


# ---- greenery: tufts on crossed cards, one sheet for all ---------------------------------------------------

TUFT = dict(leaf=(0, .5), small=(.5, .5), grass=(0, 0), heather=(.5, 0))
FOLIAGE = 'Foliage'


def _foliage():
    if FOLIAGE not in sk.materials:
        sk.finish(FOLIAGE, 'ffffff', .85)
        m = sk.materials[FOLIAGE]
        m.surface_render_method = 'DITHERED'
        _paints[FOLIAGE] = dict(rgb=[1, 1, 1], rough=.85, metal=0, light=0, tex=None, span=0, alpha=1, bump=1)
    return FOLIAGE


def card(at, size, normal, kind, spin=0., out=None, w=1.):
    """One tuft: a square with alpha, its middle at `at`. out: the way its light falls (else its normal)."""
    bm = sk.bm
    uv = bm.loops.layers.uv.get('UVMap') or bm.loops.layers.uv.new('UVMap')
    lay = bm.loops.layers.float_vector.get('soft') or bm.loops.layers.float_vector.new('soft')
    n = Vector(normal).normalized()
    u = Vector((0, 0, 1)).cross(n)
    u = u.normalized() if u.length > .05 else Vector((1, 0, 0))
    v = n.cross(u)                                     # its front looks along n: the game turns the light of a back
    c, s = math.cos(spin), math.sin(spin)
    u, v = u*c+v*s, v*c-u*s
    f = face([Vector(at)+u*(a*size*w/2)+v*(b*size/2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], _foliage())
    x, y = TUFT[kind]
    for l, (a, b) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        l[uv].uv = (x+.004+a*.492, y+.004+b*.492)
        l[lay] = Vector(out or normal).normalized()


def _dots(n, seed):
    """n directions, evenly over a ball."""
    for i in range(n):
        z = 1-2*(i+.5)/n
        a = i*2.399963+seed
        r = math.sqrt(1-z*z)
        yield Vector((r*math.cos(a), r*math.sin(a), z))


def crown(x, y, z, r, h, n, size, kind='leaf', seed=0):
    """A ball of tufts, its middle at x y z."""
    for i, d in enumerate(_dots(n, seed)):
        if d.z < -.75:
            continue
        k = .72+.28*math.sin(i*7.3+seed)
        p = Vector((x+d.x*r*k, y+d.y*r*k, z+d.z*h*k))
        lean = (d+Vector((math.sin(i*3.1), math.cos(i*4.7), math.sin(i*1.7)))*.55)
        card(p-d*size*.3, size*(.8+.25*math.sin(i*5.7)**2), lean, kind, i*1.3, d+Vector((0, 0, .5)))


def shrub(x, y, z, r, kind='small', seed=0):
    """A bush, or a stand of grass or heather, on the ground at z: 5 to 14 tufts."""
    if kind in ('grass', 'heather'):
        for i in range(3):
            a = math.pi*(i+.3*seed)/3
            card((x, y, z+r*.95), 2*r, (math.cos(a), math.sin(a), .12), kind, 0, (math.cos(a)*.3, math.sin(a)*.3, 1))
    else:
        crown(x, y, z+r*.5, r*.75, r*.6, 14, r*1.25, kind, seed)


def tree(x, y, z, h, bark, kind='leaf', seed=0, wide=.36, n=120, tall=.62, hard=True):
    """A broad tree h metres high: a bent trunk, three limbs, a crown of tufts."""
    r = h*wide
    lean = Vector((math.sin(seed*2.1), math.cos(seed*1.3), 0))*h*.05
    fork = Vector((x, y, z+h*.38))+lean
    sk.tube([Vector((x, y, z-.3)), Vector((x, y, z+h*.18))+lean*.3, fork], h*.028+.03, bark, 7, smooth=True)
    top = Vector((x, y, z+h*(1-tall/2)))+lean
    parts = 5
    for i in range(parts):
        a = math.tau*i/parts+seed
        q = top+Vector((math.cos(a)*r*.55, math.sin(a)*r*.55, h*tall*(.1 if i % 2 else -.14)))
        if i < 4:
            sk.tube([fork-Vector((0, 0, h*.05)), (fork+q)/2+Vector((0, 0, -.1*r)), q], h*.012+.015, bark, 5, smooth=True)
        crown(q.x, q.y, q.z, r*.58, h*tall*.36, round(n/(parts+1)), h*.17, kind, seed+i)
    crown(top.x, top.y, top.z+h*tall*.22, r*.55, h*tall*.3, round(n/(parts+1)), h*.17, kind, seed+9)
    if hard:
        solid(x+lean.x*.3, y+lean.y*.3, z+h*.2, h*.06+.08, h*.06+.08, h*.4+.6)


# ---- export --------------------------------------------------------------------------------------------

def _uv(bm):
    """Sheets are laid in metres: across a wall and up it; from above for floors. What is curved
    (frontier_curve) brings its own metres along, in the layer 'metres'."""
    uv = bm.loops.layers.uv.get('UVMap') or bm.loops.layers.uv.new('UVMap')
    own, laid = bm.loops.layers.uv.get('metres'), bm.faces.layers.int.get('laid')
    names = list(sk.materials)
    for f in bm.faces:
        if names[f.material_index] == FOLIAGE:
            continue
        n, k = f.normal, _paints.get(names[f.material_index], {}).get('span', 4)
        if laid and f[laid]:
            for l in f.loops:
                l[uv].uv = l[own].uv/k
            continue
        if abs(n.z) > .8:
            u, v = Vector((1, 0, 0)), Vector((0, 1, 0))
        else:
            u = Vector((-n.y, n.x, 0)).normalized()
            v = Vector((0, 0, 1))
        for l in f.loops:
            l[uv].uv = (l.vert.co.dot(u)/k, l.vert.co.dot(v)/k)
    if own:
        bm.loops.layers.uv.remove(own)
        for e in bm.edges:                           # round buildings are smooth but for their real edges
            if len(e.link_faces) == 2 and e.calc_face_angle(0) > .62:
                e.smooth = False


def _object(name, bm):
    look = bm.verts.layers.float_vector.get('look')   # which way leaves are lit from, not their own face
    if look:
        bm.verts.index_update()
        lit = [tuple(v[look]) for v in bm.verts]
        bm.verts.layers.float_vector.remove(look)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    if look:
        mesh.normals_split_custom_set_from_vertices(lit)   # 0 0 0 keeps the normal it has
    soft = mesh.attributes.get('soft')
    if soft:                                           # tufts take their light as the crown they are in
        mesh.normals_split_custom_set([Vector(v.vector) for v in soft.data])
        mesh.attributes.remove(mesh.attributes['soft'])
    for m in sk.materials.values():
        mesh.materials.append(m)
    o = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(o)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.material_slot_remove_unused()
    return o


def _write(path, objs):
    """The glb, its materials pointing at the shared sheets in art/tex."""
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True, export_yup=True,
                              export_animations=False, export_image_format='NONE', export_extras=False)
    raw = path.read_bytes()
    n = pack.unpack_from('<I', raw, 12)[0]
    doc, rest = json.loads(raw[20:20+n]), raw[20+n:]
    images, used = [], {}
    for m in doc.get('materials', []):
        p = _paints.get(m['name'])
        if not p:
            continue
        pbr = m['pbrMetallicRoughness'] = dict(baseColorFactor=[round(c, 4) for c in p['rgb']]+[p['alpha']],
                                               metallicFactor=p['metal'], roughnessFactor=p['rough'])
        m.pop('extensions', None)
        if p['light']:
            peak = p['light']
            m['emissiveFactor'] = [round(c, 4) for c in p['rgb']]
            m['extensions'] = {'KHR_materials_emissive_strength': {'emissiveStrength': peak}}
        if p['alpha'] < 1:
            m['alphaMode'] = 'BLEND'
            m['doubleSided'] = True
        if m['name'] == FOLIAGE:
            used['foliage'] = len(images)
            images.append('../tex/frontier_foliage.png')
            pbr['baseColorTexture'] = {'index': used['foliage']}
            m.update(alphaMode='MASK', alphaCutoff=.4, doubleSided=True)
        elif p['tex'] and p['card']:
            m.update(alphaMode='MASK', alphaCutoff=.4)
            m.pop('doubleSided', None)
            if p['tex'] not in used:
                used[p['tex']] = len(images)
                images.append(f"../tex/frontier_{p['tex']}.png")
            pbr['baseColorTexture'] = {'index': used[p['tex']]}
        elif p['tex']:
            if p['tex'] not in used:
                used[p['tex']] = len(images)
                images += [f"../tex/frontier_{p['tex']}{e}.jpg" for e in ('', '_n', '_r')]
            i = used[p['tex']]
            if p['light']:
                m['emissiveTexture'] = {'index': i}
            pbr['baseColorTexture'] = {'index': i}
            pbr['metallicRoughnessTexture'] = {'index': i+2}
            m['normalTexture'] = {'index': i+1, 'scale': p['bump']}
            m['occlusionTexture'] = {'index': i+2}
    ext = {e for m in doc.get('materials', []) for e in m.get('extensions', {})}
    doc.pop('extensionsUsed', None)
    if ext:
        doc['extensionsUsed'] = sorted(ext)
    if images:
        doc['images'] = [{'uri': i, 'mimeType': 'image/png' if i.endswith('png') else 'image/jpeg'} for i in images]
        doc['samplers'] = [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 10497, 'wrapT': 10497}]
        doc['textures'] = [{'sampler': 0, 'source': i} for i in range(len(images))]
    js = json.dumps(doc, separators=(',', ':')).encode()
    js += b' '*(-len(js) % 4)
    path.write_bytes(raw[:8]+pack.pack('<III', 20+len(js)+len(rest), len(js), 0x4E4F534A)+js+rest)
    return [i[3:] for i in images]


def _count(path):
    raw = path.read_bytes()
    doc = json.loads(raw[20:20+pack.unpack_from('<I', raw, 12)[0]])
    return sum(doc['accessors'][p['indices']]['count'] for m in doc['meshes'] for p in m['primitives'])//3


def _row(key, file, tris, tex, text, **more):
    row = dict(id=f'struct.{_kit}.{key}', file=file, tris=tris, license='CC0', source='tools/bpy/'+(SOURCE or f'frontier_{_kit}.py'),
               description=text, author='Space Adventure', pbr=True, **more)
    if tex:
        row['textures'] = sorted(tex)
    _rows.append(row)


def export(key, text, lod=None):
    """Write art/structs/<kit>_<key>.glb, its solids and, over 2,000 triangles, <key>.lod1; start anew."""
    objs, tris = [], 0
    global _part
    if any(k.startswith(('stock_raw', 'stock_supply')) for k in _marks) and not all(k.startswith(('stock_', 'go_', 'work_')) for k in _marks):
        raise ValueError(f'{key}: a piece shows whose it is or what is in store, not both (KitFlags.cs)')
    for name, bm in [('part.'+_part if _part else 'body', sk.bm)]+[(k if k.startswith(('go_', 'work_', 'stock_')) else 'mark.'+k, b) for k, b in _marks.items()]:
        if not bm.faces:
            continue
        bm.normal_update()
        if ALIAS:
            names = list(sk.materials)
            swap = {names.index(a): names.index(b) for a, b in ALIAS.items() if a in names}
            for f in bm.faces:
                f.material_index = swap.get(f.material_index, f.material_index)
        _uv(bm)
        bmesh.ops.triangulate(bm, faces=list(bm.faces))
        tris += len(bm.faces)
        objs.append(_object(name, bm))
    file = f'structs/{_kit}_{key}'
    marks = []
    for name, *at in _empties:
        o = bpy.data.objects.new(name, None)
        o.location = at
        bpy.context.collection.objects.link(o)
        marks.append(o)
    _row(key, file+'.glb', tris, _write(sk.art/(file+'.glb'), objs+marks), text)
    for o in marks:
        bpy.data.objects.remove(o)
    doc = dict(id=f'struct.{_kit}.{key}', solids=list(_solids), points=list(_points))
    keys = ('solids', 'points')
    if _pits:
        doc['pits'], keys = list(_pits), keys+('pits',)
    lines = [' "id": '+json.dumps(doc['id'])]
    for k in keys:
        lines.append(f' "{k}": ['+(',\n  '.join(['']+[json.dumps(r) for r in doc[k]])[1:] if doc[k] else '')+(']' if not doc[k] else '\n ]'))
    (sk.art/(file+'.solids.json')).write_text('{\n'+',\n'.join(lines)+'\n}\n')
    if tris > 2000:
        less = []
        for o in objs:
            name, o.name = o.name, 'full.'+o.name
            bm = bmesh.new()
            bm.from_mesh(o.data)
            tag = bm.faces.layers.int.get('fine')
            if tag:
                bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[tag] == 1], context='FACES')
            if len(bm.faces):
                mesh = o.data.copy()
                bm.to_mesh(mesh)
                c = bpy.data.objects.new(name, mesh)
                bpy.context.collection.objects.link(c)
                less.append(c)
            bm.free()
        have, goal = sum(len(o.data.polygons) for o in less), lod or tris*.24
        if have > goal:
            for o in less:
                if o.name.startswith('mark.emblem'):
                    continue                             # a square stays a square
                bpy.context.view_layer.objects.active = o
                m = o.modifiers.new('d', 'DECIMATE')
                m.ratio = goal/have
                bpy.ops.object.modifier_apply(modifier='d')
        far = sk.art/(file+'.lod1.glb')
        tex = _write(far, less)
        few = _count(far)                            # the export drops what the decimation flattened
        _row(key+'.lod1', file+'.lod1.glb', few, tex, text+', from afar')
        for o in less:
            bpy.data.objects.remove(o)
        print(f'KIT {_kit}.{key}: {tris} triangles, lod1 {few}, {len(_solids)} solids, {len(_points)} points')
    else:
        print(f'KIT {_kit}.{key}: {tris} triangles, {len(_solids)} solids, {len(_points)} points')
    for o in objs:
        bpy.data.objects.remove(o)
    sk.bm.clear()
    for bm in _marks.values():
        bm.free()
    _marks.clear()
    _solids.clear()
    _points.clear()
    _pits.clear()
    _empties.clear()
    _part = ''


def done():
    """The rows into art/manifest.json: known ids where they stand, new ones at the end."""
    manifest = sk.art/'manifest.json'
    doc = json.loads(manifest.read_text(encoding='utf8'))
    new = {r['id']: r for r in _rows}
    old = [new.pop(r['id'], r) for r in doc['assets']]
    doc['assets'] = old+[r for r in _rows if r['id'] in new]
    manifest.write_text(json.dumps(doc, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    _rows.clear()
