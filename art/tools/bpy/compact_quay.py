"""Outer Quay, the launch yard of Lantern Reach (docs/visual/homes/launch): the dispatch hall with its hoist, the
landing deck on marine piles, what moves between them, and the haul road. struct.compact.quay_<piece>.

Blender 4.5 -b --python art/tools/bpy/compact_quay.py -- [piece ...]      (all, or those named)

One frame for all of it, the atlas's: V is +Y here, U is -X. Heights count from the ground under the hall's middle.
The other two homes' yards are this one in another make: league_yard.py puts its own finishes, names, walls, roof and legs in.
"""
import math
import sys
from pathlib import Path
from mathutils import Matrix
sys.path.insert(0, str(Path(__file__).resolve().parent))
import frontier_curve as cv
import frontier_compact as fc
from frontier_compact import *   # finishes, helpers, and the geometry of frontier_kit

fk.SOURCE = 'compact_quay.py'
PIECES = {}
F = fk.FLOOR        # the hall's floor
R = .33             # rollers: conveyor, platform at rest and ready beds are one height
T = 6.0             # the transfer plane: platform up, sill, bridge, hold, galleries
P = 4.0             # the landing deck; the shuttle's hold is 2 m over it on the gear
W, D = 36., 18.     # half the hall
N = 11.             # half the nave
EAVE, TOP = 10.2, 13.2      # the wings' roof at the outer wall and at the nave
SPRING, RISE = 10., 9.2     # the nave's arch
WALK = 17.          # the doors in the front, and the walks from them down to the deck
NAMES = dict(yard='OUTER QUAY', desk='DRY SEAL', first='COIL HOUSE')
FRONT = 17., 1.3    # the name over the hoist's mouth: height, size
ROAD_JOIN = 233.     # how far in the road reaches where a street meets it
ROAD_END = 12.4     # degrees of the ring on the side of IN where the haul road ends, past the city's street
RIBS = (-17.4, -10.4, -2.5, 4.5, 11.6, 17.4)
steelred = paint('Hold red', 'b23a2c', .5, .1)
roller = paint('Roller steel', '9aa0a3', .35, .8)


def piece(text):
    def put(f):
        PIECES[f.__name__.rstrip('_')] = (f, text)
        return f
    return put


def arch_at(a, grow=0.):
    a = math.radians(a)
    return (N+grow)*math.cos(a), SPRING+(RISE+grow)*math.sin(a)


def rib(y, w, inner, outer, color, a=0., b=180., n=16):
    """One arch across the nave, from inner to outer beyond the shell."""
    for i in range(n):
        p, q = a+(b-a)*i/n, a+(b-a)*(i+1)/n
        c = [arch_at(p, inner), arch_at(q, inner), arch_at(q, outer), arch_at(p, outer)]
        pts = [(x, y+s*w/2, z) for s in sides for x, z in c]
        fk.shape(pts, [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6)], color)


def lane_line(points, z, w=.14, color=white):
    with fine():
        for (ax, ay), (bx, by) in zip(points, points[1:]):
            t = math.degrees(math.atan2(bx-ax, by-ay))
            box((ax+bx)/2, (ay+by)/2, z+.006, w, math.hypot(bx-ax, by-ay)+w, .012, color, t)


def rollers(x0, x1, y0, y1, z=R):
    """A roller bed along X, its rollers at z."""
    m = (y0+y1)/2
    for y in (y0+.1, y1-.1):
        box((x0+x1)/2, y, (F+z)/2+.02, x1-x0, .2, z-F+.04, ochre, bevel=.02)
    box((x0+x1)/2, m, F+.06, x1-x0-.1, y1-y0-.4, .1, dark)
    n = max(2, round((x1-x0)/.42))
    with fine():
        for i in range(n):
            x = x0+(x1-x0)*(i+.5)/n
            fk.sk.tube([(x, y0+.2, z-.07), (x, y1-.2, z-.07)], .07, roller, 6)
        for i in range(max(2, round((x1-x0)/2.2))):
            box(x0+.8+i*2.2, y0+.02, (F+z)/2+.02, .5, .04, .1, warm)
    solid((x0+x1)/2, m, z/2, x1-x0, y1-y0, z)


def mesh_wall(a, b, z, h, color=ochre, frame=steel):
    """A fence of steel mesh: one sees through and does not get through."""
    a, b = Vector((*a, 0)), Vector((*b, 0))
    v, m = b-a, (a+b)/2
    t = math.degrees(math.atan2(v.x, v.y))
    n = max(1, round(v.length/2.4))
    for i in range(n+1):
        p = a+v*i/n
        box(p.x, p.y, z+h/2, .12, .12, h, color)
    for q in (.12, h-.06):
        box(m.x, m.y, z+q, .1, v.length, .12, color, t)
    with fine():
        for i in range(1, 6):
            box(m.x, m.y, z+h*i/6, .03, v.length, .03, frame, t)
        k = max(2, round(v.length/.5))
        for i in range(1, k):
            p = a+v*i/k
            box(p.x, p.y, z+h/2, .03, .03, h, frame)
    solid(m.x, m.y, z+h/2, .12, v.length, h, t)


def shell():
    """The nave's roof with its skylights, the cobalt ribs, and the wings' roofs."""
    lo = math.degrees(math.asin((TOP-.35-SPRING)/RISE))
    for a, b, c, i in ((lo, 40, ivory, lining), (40, 62, clear, None), (62, 118, ivory, lining), (118, 140, clear, None), (140, 180-lo, ivory, lining)):
        n = max(2, round((b-a)/9))
        for r, col, flip in ((0, c, True), (-.3, i, False)):
            if col:
                rings = [[(*(lambda p: (p[0], y, p[1]))(arch_at(a+(b-a)*k/n, r)),) for k in range(n+1)] for y in (-D, D)]
                cv.loft(rings, col, closed=False, flip=flip, over=True)
    for a in (40, 62, 118, 140):                      # the skylights' curbs
        x, z = arch_at(a, .02)
        box(x, 0, z, .34, 2*D, .4, steel, roll=0)
    with fine():
        for a, b in ((40, 62), (118, 140)):
            for k in range(1, 18):
                y = -D+2*D*k/18
                (ax, az), (bx, bz) = arch_at(a, .02), arch_at(b, .02)
                box((ax+bx)/2, y, (az+bz)/2+.12, math.hypot(bx-ax, bz-az), .1, .12, steel, 0, 0, math.degrees(math.atan2(az-bz, bx-ax)))
    for i in range(9):                                # what stops a body and a ship: chords of the arch
        a, b = lo+(180-2*lo)*i/9, lo+(180-2*lo)*(i+1)/9
        (ax, az), (bx, bz) = arch_at(a, -.2), arch_at(b, -.2)
        solid((ax+bx)/2, 0, (az+bz)/2, math.hypot(bx-ax, bz-az)+.2, 2*D, .4, 0, 0, math.degrees(math.atan2(az-bz, bx-ax)))
    for y in RIBS:
        end = abs(y) > 17
        rib(y, 1.1 if end else .8, -.75, .35, blue)
        if not end:
            for s in sides:
                block(s*(N-.35), y, -1.4, SPRING, .8, .9, stone, bevel=.06)
                box(s*(N-.35), y, .75, 1.0, 1.1, 1.4, grit, bevel=.05)
                box(s*(N-.35), y, SPRING-.2, 1.05, 1.15, .5, blue, bevel=.05)
    tilt = math.degrees(math.atan2(TOP-EAVE, W-N))
    long = math.hypot(W-N, TOP-EAVE)
    for s in sides:
        m, z = s*(W+N)/2, (EAVE+TOP)/2
        box(m, 0, z+.12, long+.3, 2*D+.8, .24, ivory, 0, 0, s*tilt, hard=True)
        box(m, 0, z-.06, long, 2*D-.6, .12, lining, 0, 0, s*tilt)
        for y in RIBS:                                # the ribs go on over the wings
            box(m, y, z+.36, long+.7, .55, .3, blue, 0, 0, s*tilt)
            box(m, y, z-.38, long-.4, .4, .55, steel, 0, 0, s*tilt)
        box(s*(N+.1), 0, SPRING-.1, .5, 2*D-.8, .5, steel, hard=True)
        box(s*(W+.12), 0, EAVE-.12, .5, 2*D+1, .55, blue, bevel=.08)


def gable(y, out, mouth):
    """An end wall of the nave under its arch; mouth: the opening (x, z0, z1), or None."""
    turn = 0 if out > 0 else 180
    n = 14
    pts = [arch_at(180*i/n, -.3) for i in range(n+1)]
    for q, c, look in ((y+out*.2, stone, out), (y-out*.2, lining, -out)):
        for i in range(n):                             # strips between the arch and its foot, cut round the mouth
            (bx, bz), (ax, az) = pts[i], pts[i+1]
            cuts = sorted({ax, bx, *([v for v in (-mouth[0], mouth[0]) if ax < v < bx] if mouth else [])})
            for u, v in zip(cuts, cuts[1:]):
                top = lambda x: az+(bz-az)*(x-ax)/(bx-ax)
                inside = mouth and abs((u+v)/2) < mouth[0]
                for z0, z1 in (((-1.4, mouth[1]), (mouth[2], None)) if inside else ((-1.4, None),)):
                    a, b = (z1, z1) if z1 is not None else (top(u), top(v))
                    if max(a, b) > z0+.02:
                        cv.face([(u, q, z0), (v, q, z0), (v, q, max(b, z0)), (u, q, max(a, z0))], c, (0, look, 0),
                                uv=[(u, z0), (v, z0), (v, max(b, z0)), (u, max(a, z0))])
    for s in sides:                                    # the seam with the wings
        block(s*N, y, -1.4, SPRING, 1.1, .56, stone, bevel=.05)
    if mouth:
        w, z0, z1 = mouth
        for s in sides:
            face([(s*w, y-.2, z0), (s*w, y+.2, z0), (s*w, y+.2, z1), (s*w, y-.2, z1)], stone, (-s, 0, 0))
            solid(s*(w+N)/2, y, (z1-1.4)/2, N-w, .4, z1+1.4)
        face([(-w, y-.2, z0), (w, y-.2, z0), (w, y+.2, z0), (-w, y+.2, z0)], stone, (0, 0, 1))
        face([(-w, y-.2, z1), (w, y-.2, z1), (w, y+.2, z1), (-w, y+.2, z1)], stone, (0, 0, -1))
        solid(0, y, (z0-1.4)/2, 2*w, .4, z0+1.4)
        solid(0, y, (z1+SPRING+RISE)/2-.2, 13, .4, SPRING+RISE-z1-.3)
    else:
        solid(0, y, 5.8, 2*N, .4, 14.4)
        solid(0, y, 15.4, 15.6, .4, 4.8)


def wings():
    """The outer walls, and what divides the wings."""
    south = lambda s: [bay(s*(28-(W+N)/2), 8, 5.4, shutter=shut), window(s*(15.4-(W+N)/2), 4, 1.6, 6.6, pane=clear, bars=3)]
    for s in sides:
        m = (W+N)/2
        a, b = sorted((s*N, s*W))
        fk.wall((a, -D+.2), (b, -D+.2), -1.4+1.4, EAVE, ivory, lining, south(s), .4)
        fk.wall((b, D-.2), (a, D-.2), 0, EAVE, ivory, lining,
                [dict(fk.door(-s*(WALK-m), 2.4, 2.8), lo=T, hi=T+2.8), window(-s*(24.2-m), 5, 1.5, T+1.1, pane=clear, bars=4), window(-s*(31.4-m), 5, 1.5, T+1.1, pane=clear, bars=4)], .4)
        side = [door(s*14.6, 2.0, leaf=blue)]+[window(s*q, 4, 1.5, T+1.1, pane=clear, bars=3) for q in (-13.6, -6.4, .8, 7.6)]
        if s > 0:
            fk.wall((W-.2, -D+.4), (W-.2, D-.4), 0, EAVE, ivory, lining, side, .4)
        else:
            fk.wall((-W+.2, D-.4), (-W+.2, -D+.4), 0, EAVE, ivory, lining, side, .4)
        for y in (-D, D):                             # the triangle under the roof
            for q, c, k in ((0, ivory, 1), (-.4, lining, -1)):
                o = 1 if y > 0 else -1
                face([(s*N, y+o*q, EAVE), (s*W, y+o*q, EAVE), (s*N, y+o*q, TOP)], c, (0, o*k, 0))
            solid(s*(N+5), y-math.copysign(.2, y), EAVE+.9, 10, .4, 1.8)
        for y in (-17.4, -10.4, -2.5, 4.5, 11.6, 17.4):
            pier(s*W, y, -1.4, EAVE-.2, 90*s, 1.2, 1.2)
        for x in (12.6, 20.6, 35.2):
            pier(s*x, -D, -1.4, EAVE-.2, 180, 1.1, 1.2)
        for x in (12.2, 20.6, 27.4, 35.2):
            pier(s*x, D, -1.4, EAVE-.2, 0, 1.1, 1.2)
        for k in sides:
            block(s*28+k*4.5, -D-.5, -1.4, 1.1, .4, .4, ochre)
        lintel(s*28, -D, 5.75, 10, 180, 1.3, 1.4)
        lintel(s*W, s and 14.6, 3, 3, 90*s, .6, 1.2)
        box(s*(WALK+2.4), D-.5, T+1.4, 2.3, .1, 2.76, blue)      # its leaf, open
        lintel(s*WALK, D, T+3.1, 3.6, 0, .6, 1.2)
        # The ways in from the ground, which falls away from the flat floor.
        fk.ramp(s*28, -D-3.6, -.46, F, 0, 9.4, 3.65, tar, stone, deep=1.0)
        turn = -90*s
        fk.ramp(s*(W+2.9), 14.6, -.66, F, turn, 2.4, 2.95, deck, stone, deep=1.0)


def shaft():
    """The hoist's shaft: guides, fence, sill. The platform and the gates are pieces of their own."""
    box(0, 2, .035, 16.6, 28.6, .02, dark)
    for a in sides:
        for y in (-12.2, 16.2):
            block(a*8.75, y, F, T+4.4, .5, .5, ochre, bevel=.04)
            with fine():
                box(a*8.45, y, T/2+2, .08, .18, T+4, roller)
                for k in range(9):
                    box(a*8.75, y, 1+k*1.1, .54, .54, .1, dark)
        box(a*8.75, 2, T+4.6, .5, 28.9, .4, ochre)
        solid(a*8.75, 2, T+4.6, .5, 28.9, .4)
        with fine():
            for y in (-5, 2, 9):
                bar((a*8.75, y, T+4.6), (a*(N-.4), y, T+4.9), .08, steel, 5)
    mesh_wall((-8.75, -12.5), (8.75, -12.5), F, 2.2)
    for s, gaps in ((1, ((-.9, 2.5),)), (-1, ((-7.7, -4.3), (-.7, 2.7), (6.3, 9.7)))):
        y = -12.2
        for a, b in (*gaps, (16.2, 0)):
            if a-y > .1:
                mesh_wall((s*8.75, y), (s*8.75, a), F, 2.2)
            y = b
    block(0, 17, F, T-.05, 17.4, 1.2, stone)                    # the sill V 16.4 to 18
    box(0, 17.2, T-.03, 17.4, 1.6, .06, grate)
    with fine():
        box(0, 16.36, T-.25, 16, .06, .3, ochre)
        for i in range(8):
            box(-7+2*i, 16.33, 3, .5, .06, 5, dark)


def ground():
    """The floor, the cart lane, the inspection desk, the red cage, the ready beds, the two rooms."""
    fk.slab(-W, -D, W, D, F, indoor, 1.5, grit, grit)
    # the cart's way: IN, desk, along the back of the shaft, OUT
    way = [(28, -17.4), (28, -3), (15, -3), (15, -15), (-21, -15), (-21, -3), (-28, -3), (-28, -17.4)]
    lane_line(way, F, .16, ochre)
    rollers(9.2, 18.8, -.7, 2.3)
    for i, y in enumerate((8, 1, -6)):
        rollers(-17.4, -9.2, y-1.5, y+1.5)
        point('stock.%d' % (i+1), -13.4, y+2.1, F, 180)
        with fine():
            letters_flat(str(i+1), -18.6, y, F, 1.4, ochre)
    # the red cage
    mesh_wall((10.4, 11), (18.6, 11), F, 2.6, steelred)
    mesh_wall((18.6, 3.8), (18.6, 11), F, 2.6, steelred)
    mesh_wall((12, 3.8), (18.6, 3.8), F, 2.6, steelred)
    with fine():
        letters('HOLD', 15.3, 3.72, 2.2, .7, 180, white)
    box(15.3, 3.76, 2.2, 2.4, .08, .9, steelred)
    case(17.2, 9.6, F, 1.4, 1.2, 1.1, blue)
    case(15.4, 9.8, F, 1.2, 1.2, 1.1, blue)
    case(17.4, 6.4, F, 1.2, 1.4, 1.0, ivory)
    # Dry seal (the clerk) and Dispatch
    for s, name in ((1, NAMES['desk']), (-1, 'DISPATCH')):
        x0, x1 = sorted((s*20.4, s*(W-.4)))
        m = (x0+x1)/2
        fk.wall((x0, 1.2), (x1, 1.2), F, T-.4-F, lining, openings=[door(s*(-5.6), 1.8, leaf=blue), window(s*(-1.2), 3.4, 1.5, 1.0), window(s*3.6, 3.4, 1.5, 1.0, pane=clear, bars=1)], t=.3)
        fk.wall((x1, 11), (x0, 11), F, T-.4-F, lining, openings=[door(s*(3.4), 1.8, leaf=blue)], t=.3)
        if s > 0:
            fk.wall((x0, 11), (x0, 1.2), F, T-.4-F, lining, openings=[window(0, 3, 1.5, 1.0, pane=clear, bars=1)], t=.3)
        else:
            fk.wall((x1, 1.2), (x1, 11), F, T-.4-F, lining, openings=[window(0, 3, 1.5, 1.0, pane=clear, bars=1)], t=.3)
        letters(name, m, 1.0, 3.6, .8, 180, blue)
    desk(24.6, 2.4, F, 180, 3.0)
    desk(-24.6, 2.4, F, 180, 3.0)
    rack(33.6, 9.6, F, 0, 3.0, seed=2)
    rack(-33.6, 9.6, F, 0, 3.0, seed=5)
    lockers(30, 10.5, F, 0, 5)
    lockers(-28, 10.5, F, 0, 5)
    table(27.8, 6.2, F, 2.4, 1.1)
    table(-30, 6, F, 2.4, 1.1)
    # the inspection desk at the end of the way in, out of the carts' reach
    desk(26, -.6, F, 180, 2.2)
    point('work.1', 24.6, 3.3, F, 180)
    point('work.2', 26, .3, F, 180)
    point('work.3', -24.6, 3.3, F, 180)
    point('work.4', -19.6, 1, F, 90)
    point('door', W-.6, 14.6, F, 90)
    point('door.2', -W+.6, 14.6, F, 270)


def letters_flat(text, x, y, z, size, color):
    """Painted on the floor, read from the lane (looking towards +Y)."""
    import bpy
    curve = bpy.data.curves.new(text, 'FONT')
    letters('', x, y, z, size, 0, color) if 'stencil' not in bpy.data.fonts else None
    curve.body, curve.size, curve.font, curve.resolution_u = text, size, bpy.data.fonts['stencil'], 0
    curve.align_x, curve.align_y = 'CENTER', 'CENTER'
    mesh = bpy.data.objects.new(text, curve).to_mesh()
    for f in mesh.polygons:
        try:
            face([(x+mesh.vertices[i].co.x, y+mesh.vertices[i].co.y, z+.014) for i in f.vertices], color, (0, 0, 1))
        except ValueError:
            pass


def upper():
    """The galleries at the height of the transfer plane: Observe over the way in, Control over the way out."""
    for s in sides:
        x0, x1 = sorted((s*(N+.4), s*(W-.4)))
        hole = sorted((s*22.3, s*31.6))
        slab(x0, 0, x1, D-.4, T, indoor, .3, lining, holes=[(hole[0], 15.7, hole[1], D-.4)])
        for x in (12.2, 20.4, 28, 35):                 # it stands on the rooms' walls and on posts
            if x != 28:
                block(s*x, .3, F, T-.3, .35, .35, steel)
        stairs(s*31.2, 16.65, F, T, -90*s, steel, 1.6, hand=ochre, rails='l' if s > 0 else 'r', step=grate)
        rail([(s*(N+.5), .1), (s*(N+.5), D-.5)], T, ochre)
        rail([(s*(N+.5), .1), (s*(W-.5), .1)], T, ochre)
        rail([(s*22.4, 15.6), (s*31.7, 15.6), (s*31.7, D-.5)], T, ochre)
        point('post.%d' % (1 if s > 0 else 2), s*12.6, 8, T, -90*s)
    # Observe: benches along the rail and a board
    for y in (3.4, 7.8, 12):
        bench(14, y, T, 90)
    bench(20, 2.4, T, 0)
    bench(28, 2.4, T, 0)
    # Control: a glass room over the shaft
    x0, x1, y0, y1 = -30., -13.6, 1.4, 11.6
    glazing((x0, y0), (x1, y0), T, T+3, rows=1)
    glazing((x1, y0), (x1, y1), T, T+3, rows=1)
    fk.wall((x1, y1), (x0, y1), T, 3, ivory, lining, [door(4, 1.8, leaf=blue)], .25)
    fk.wall((x0, y1), (x0, y0), T, 3, ivory, lining, t=.25)
    slab(x0-.3, y0-.3, x1+.3, y1+.3, T+3.25, ivory, .25, lining)
    desk(-14.8, 4.4, T, 90, 3)
    desk(-14.8, 8.4, T, 90, 3)
    lockers(-29.4, 6, T, 90, 5)
    table(-23, 6, T, 2.6, 1.2)
    point('work.5', -15.8, 6.4, T, 90)
    point('roof', 24, 15, T, 0)


@piece('Outer Quay, the dispatch hall of Lantern Reach: carts below, the hoist in the nave, galleries at 6 m on both sides')
def quay_hall():
    ground()
    shell()
    wings()
    gable(D-.2, 1, (8, T, 16))
    gable(-D+.2, -1, None)
    shaft()
    upper()
    box(0, -D-.03, 12.7, 13.5, .14, 3, blue, bevel=.04)
    letters(NAMES['yard'], 0, -D-.1, 12.65, 2.2, 180, white)
    letters(NAMES['yard'], 0, D+.02, *FRONT, 0, white)
    letters('IN', 28, -D-1.42, 6.4, 1.0, 180, white)
    letters('OUT', -28, -D-1.42, 6.4, 1.0, 180, white)
    strips([(s*x, y) for s in sides for x in (15.4, 28) for y in (-15, -7)], EAVE+.4, 0, 3)
    strips([(s*x, y) for s in sides for x in (24, 31) for y in (4.6, 8.4)], T-.32, 0, 2.4)
    strips([(s*x, y) for s in sides for x in (15.4,) for y in (4.6, 8.4, 14)], T-.32, 0, 2.4)


def legs():
    """What the landing deck stands on."""
    for x in (-30, -18, -6, 6, 18, 30):
        box(x, 65, P-1.15, 1.1, 68, .7, stone)
        for y in (34, 46, 58, 70, 82, 95):
            tier(x, y, -14, P-1.5, 1.7, 1.7, 1.4, 1.4, stone)
            box(x, y, P-1.65, 2.2, 2.2, .4, blue)
    for y in (34, 46, 58, 70, 82, 95):
        box(0, y, P-1.1, 70, .9, .6, stone)


@piece('Landing deck of Outer Quay, 72 x 70 m on marine piles, 4 m over the shore; its origin is the hall\'s')
def quay_pad():
    fk.pit(-37, 29, 37, 101)
    slab(-36, 30, 36, 100, P, tar, .8, stone, ivory)
    legs()
    for s in sides:
        rail([(s*8.4, 30.2), (s*(WALK-1.6), 30.2)], P, ochre)
        rail([(s*(WALK+1.6), 30.2), (s*31, 30.2)], P, ochre)
    rail([(33, 30.2), (35.8, 30.2), (35.8, 99.8), (-35.8, 99.8), (-35.8, 30.2), (-33, 30.2)], P, ochre)
    # the shuttle's stand: circle, centre line, its outline, the curtains on both sides
    with fine():
        for r, w, c in ((28, .4, ochre), (4, .4, white)):
            for i in range(48):
                a, b = math.tau*i/48, math.tau*(i+1)/48
                face([(q*math.cos(t), 64+q*math.sin(t), P+.012) for q, t in ((r, a), (r, b), (r+w, b), (r+w, a))], c, (0, 0, 1))
    lane_line([(0, 42), (0, 60)], P, .3)
    lane_line([(0, 68), (0, 96)], P, .3)
    for s in sides:
        box(s*27.5, 66, P+.01, 1.6, 56, .02, grate)
    for s in sides:
        for y in (36, 46, 56, 66, 76, 86, 96):
            block(s*34.6, y, P, P+1.0, .5, .5, stone)
            lamps(s*34.6, y, P+1.0, 0, .42, .8)
    for s in sides:                                   # down to the shore
        stairs(s*32, 23.25, -.5, P, 0, steel, 1.8, hand=ochre, step=grate)
    point('post.1', 22, 34, P, 180)
    point('post.2', -22, 50, P, 90)
    point('work.1', 30, 60, P, 270)


@piece('From the hall to the landing deck of Outer Quay: the fixed root of the bridge, its rails, a walk on each side; its origin is the hall\'s')
def quay_jetty():
    slab(-8.6, 18, 8.6, 30, T, grate, .14, steel, ochre)
    for s in sides:
        rail([(s*8.5, 18.1), (s*8.5, 29.9)], T, ochre)
        box(s*8.3, 24, T-.6, .5, 12, .8, blue)
        box(s*6.6, 24, P-.2, .5, 12, .4, steel, hard=True)      # the leaf's rails
        for y in (20, 28):
            tier(s*8.3, y, -1.6, T-1, 1.2, 1.2, .8, .8, stone)
            bar((s*8.3, y, 1.4), (s*6.6, y, P-.3), .12, steel, 5)
        # the walk: level before the door, then down to the deck
        slab(s*WALK-1.15, 17.55, s*WALK+1.15, 18, T, grate, .2, steel)
        slab(s*WALK-1.6, 18, s*WALK+1.6, 20, T, grate, .2, steel)
        tilt, long = math.degrees(math.atan2(T-P, 10.2)), math.hypot(T-P, 10.2)
        box(s*WALK, 25.1, (T+P)/2-.1/math.cos(math.radians(tilt)), 3.2, long, .2, grate, 0, -tilt, hard=True)
        for k in sides:
            rail([(s*WALK+k*1.55, 18.1, T), (s*WALK+k*1.55, 20, T), (s*WALK+k*1.55, 30, P)], 0, ochre)
        for y in (21, 29):
            block(s*WALK, y, -1.6, (T if y < 25 else P)-.4, .6, .6, stone)
            box(s*WALK, y, (T if y < 25 else P)-.45, 3, .4, .3, blue)


@piece('Platform of the hoist, 16 x 28 m, down; it rises 5.67 m')
def quay_platform():
    fk.part('hoist', 0, 0, T-R)
    box(0, 0, .19, 15.9, 27.9, .27, ochre, bevel=.03)
    n = 60
    with fine():
        for i in range(n):
            y = -13.6+27.2*(i+.5)/n
            for x in (-5.2, 0, 5.2):
                fk.sk.tube([(x-2.3, y, R-.055), (x+2.3, y, R-.055)], .055, roller, 6)
        for s in sides:
            for i in range(10):
                box(s*7.75, -12.6+2.8*i, R+.012, .24, .8, .02, warm)
    solid(0, 0, R/2, 15.9, 27.9, R)


@piece('Leaf of the bridge, 16 x 12 m, in under its root; it runs 12 m out')
def quay_leaf():
    fk.part('bridge', 0, 12, 0)
    box(0, 0, 1.62, 15.9, 12, .3, grate, bevel=.02)
    for s in sides:
        box(s*7.7, 0, 1.2, .4, 12, .55, ochre)
        for y in (-4.6, 4.6):
            box(s*6.6, y, .85, .4, 1.6, 1.3, ochre)
            for k in (-.5, .5):
                fk.sk.tube([(s*6.6-.16, y+k, .28), (s*6.6+.16, y+k, .28)], .28, dark, 10)
    for y in (-5.7, 0, 5.7):
        box(0, y, 1.2, 15, .3, .5, steel)
    with fine():
        for i in range(26):
            y = -5.8+11.6*(i+.5)/26
            fk.sk.tube([(-5.6, y, 1.76), (5.6, y, 1.76)], .055, roller, 6)
        for s in sides:
            for i in range(5):
                box(s*7.6, -4.8+2.4*i, 1.78, .5, .16, .02, warm)
    solid(0, 0, .885, 15.9, 12, 1.77)


@piece('Gate of the hoist\'s shaft, 3.4 m, shut; it rises 2.4 m')
def quay_gate():
    fk.part('gate', 0, 0, 2.4)
    for z in (.08, .75, 1.42, 2.1):
        box(0, 0, z, .12, 3.36, .14, ochre)
    for y in (-1.6, -.8, 0, .8, 1.6):
        box(0, y, 1.1, .1, .1, 2.1, ochre)
    with fine():
        for i in range(6):
            box(.07, -1.4+.56*i, 1.1, .02, .28, .3, dark if i % 2 else warm)
    solid(0, 0, 1.1, .14, 3.4, 2.2)


@piece('Storm door of the hoist\'s mouth, one leaf of two, 8 x 10 m, shut; it runs 8.2 m aside')
def quay_door():
    fk.part('door', 8.2, 0, 0)
    box(0, 0, 5, 8, .22, 10, blue, bevel=.03)
    with fine():
        for i in range(5):
            box(-3.2+1.6*i, 0, 5, .18, .4, 9.9, steel)
        for z in (.2, 3.4, 6.6, 9.8):
            box(0, 0, z, 8, .36, .22, steel)
    for i in range(4):
        box(-2.4+1.6*i, 0, 8.2, 1.2, .26, 2.6, clear)
    solid(0, 0, 5, 8, .3, 10)


def arc_road(a0, a1, r0, r1, z, color, n=6):
    """A stretch of the ring; it follows the ground, a sphere of 1500 m."""
    q = [(math.radians(a0+(a1-a0)*i/n)) for i in range(n+1)]
    for a, b in zip(q, q[1:]):
        pts = [(r*math.sin(t), r*math.cos(t)-242) for r, t in ((r0, a), (r0, b), (r1, b), (r1, a))]
        face([(x, y, z-(x*x+y*y)/3000) for x, y in pts], color, (0, 0, 1))


def road(inner=True, outer=True):
    # 4 degrees of the ring as it lies on the sphere: what stands 242 m out in the zone's plane goes round 3.95 of its own
    A = 2*math.cos(math.atan(242/1500))
    arc_road(-A-.01, A+.01, 237 if inner else ROAD_JOIN, 247 if outer else 250.2, .09, tar)
    with fine():
        for r in (241.72, 242.12):
            arc_road(-A, A, r, r+.16, .102, ochre)
        for r, on in ((237.35, inner), (246.5, outer)):
            if on:
                arc_road(-A, A, r, r+.14, .102, white)
    n = 6
    for r, on in ((236.85, inner), (247.15, outer)):
        for i in range(n if on else 0):
            t = math.radians(A*(2*(i+.5)/n-1))
            x, y = r*math.sin(t), r*math.cos(t)-242
            box(x, y, .03-(x*x+y*y)/3000, 242*math.radians(2*A)/n+.04, .3, .26, stone, math.degrees(t))
    solid(0, 0, -.6, 1, 1, 1)


@piece('Haul road round a home capital, 4 degrees of a ring of 242 m, 10 m wide; +Y is outwards')
def quay_road():
    road()


@piece('Haul road, open outwards: before the gates of a yard')
def quay_road_out():
    road(outer=False)


@piece('Haul road, open on both sides: where a street of the city meets it')
def quay_road_in():
    road(inner=False, outer=False)


def board(x, y, z, turn, lines, w, h=.62):
    """A board with a line of letters for each of its strips, on both sides."""
    n = len(lines)
    box(x, y, z+n*h/2, w, .1, n*h+.12, blue, turn, bevel=.02)
    for i, t in enumerate(lines):
        for k in (0, 180):
            letters(t, *(Vector((x, y, 0))+Matrix.Rotation(math.radians(turn+k), 4, 'Z') @ Vector((0, .06, 0))).xy, z+(n-1-i)*h+.12, h*.78, turn+k, white)


@piece('End of the haul road before Coil House: a barrier across it, and its board')
def quay_road_end():
    for x in (-3.4, 0, 3.4):
        block(x, 0, -.3, .95, 2.6, .7, stone, bevel=.08)
        box(x, 0, .74, 2.62, .72, .2, ochre)
    for x in (-5.4, 5.4):
        box(x, 0, 1.5, .16, .16, 3.6, steel)
    board(0, 0, 2.3, 0, [NAMES['first']], 11, 1.)
    with fine():
        for x in (-4.4, -2.4, 2.4, 4.4):
            box(x, 0, 1.0, .3, .3, .16, warm)
    for x in (-5.4, 5.4):
        solid(x, 0, 1.5, .16, .16, 3.6)


@piece('Way sign at the edge of Lantern Reach: Outer Quay one way, Coil House the other')
def quay_sign():
    for x in (-2.3, 2.3):
        box(x, 0, 1.75, .16, .16, 4.1, steel)
        solid(x, 0, 1.75, .16, .16, 4.1)
    board(0, 0, 2.35, 0, [NAMES['yard'], NAMES['first']], 4.4)
    lamps(0, 0, 3.72, 0, .3, .8)


def ground_at(x, y):
    """The ground round the yard is level to 290 m from the city's middle: a sphere of 1500 m."""
    return -(x*x+y*y)/3000


def beacon(x, y, z, h=1.5):
    """Amber on a post: this door or gate moves. It is lit whatever goes on; what goes on is the freight's to say."""
    box(x, y, z+h/2, .12, .12, h, steel)
    box(x, y, z+h+.06, .26, .26, .12, dark)
    lathe(x, y, [(.11, z+h+.12), (.11, z+h+.3), (.05, z+h+.38), (.01, z+h+.39)], amber, 10)


def lot_rack(x, y0, n, face_, name):
    """Racking for lots along a wall, n bays of 3.1 m, two decks: empty, the game puts the lots in."""
    s = math.copysign(1, x)
    long = 3.1*n
    for i in range(n+1):
        for d in (-.62, .62):
            box(x+d, y0+3.1*i, F+2.4, .12, .12, 4.8, blue)
        with fine():
            bar((x-.62, y0+3.1*i, F+.3), (x+.62, y0+3.1*i, F+2.1), .03, steel, 4)
            bar((x+.62, y0+3.1*i, F+2.4), (x-.62, y0+3.1*i, F+4.4), .03, steel, 4)
    for z in (.14, 2.3):
        for d in (-.62, .62):
            box(x+d, y0+long/2, F+z, .08, long, .16, ochre)
        box(x, y0+long/2, F+z+.06, 1.2, long, .04, grate)
    box(x-s*.62, y0+long/2, F+4.5, .1, long, .5, blue)
    with fine():
        for i in range(n):
            y = y0+3.1*(i+.5)
            letters(name+str(i+1), x-s*.68, y, F+4.5, .42, face_, white)
            letters_flat(name+str(i+1), x-s*2.1, y, F, .9, ochre)
            lane_line([(x-s*1.0, y-1.3), (x-s*3.1, y-1.3), (x-s*3.1, y+1.3), (x-s*1.0, y+1.3)], F, .1)
    solid(x, y0+long/2, F+2.4, 1.36, long+.1, 4.8)


def tool_bench(x, y, turn, w=3.6, seed=0):
    """A bench with its tool wall behind it, a vice, drawers and a lamp over it. One works on its front."""
    r = fk._turned(turn)

    def o(a, b, c, sx, sy, sz, color, bevel=0.):
        v = r @ Vector((a, b, 0))
        box(x+v.x, y+v.y, F+c, sx, sy, sz, color, turn, bevel=bevel)
    o(0, 0, .9, w, .8, .09, wood, .02)
    for k in sides:
        o(k*(w/2-.4), 0, .43, .7, .7, .84, blue, .03)
    o(0, -.42, 1.15, w, .06, 2.1, lining)
    o(0, -.1, 2.35, w-.4, .3, .1, steel)
    o(0, -.1, 2.28, w-.6, .2, .05, warm)
    with fine():
        for k in sides:
            for i in range(4):
                o(k*(w/2-.4), .36, .16+.2*i, .6, .03, .16, steel)
            o(k*(w/2-.1), -.25, 1.9, .06, .3, .9, steel)
        o(w*.3, .22, 1.05, .22, .34, .2, steel, .03)
        o(w*.3, .4, 1.1, .3, .08, .12, dark)
        o(-w*.18, .05, 1.0, .5, .3, .12, ochre, .02)
        o(-w*.34, 0, 1.06, .34, .4, .22, ivory, .02)
        for i in range(9):
            q = (i*7+seed*3) % 5
            o(-w/2+.3+i*(w-.6)/8, -.36, 1.5+.06*q, .05+.02*(q % 3), .05, .36+.08*(q % 2), (steel, ochre, dark, steel, orange)[q])
    v = r @ Vector((0, 0, 0))
    solid(x, y, F+.6, w, .86, 1.2, turn)
    v = r @ Vector((0, -.42, 0))
    solid(x+v.x, y+v.y, F+1.1, w, .08, 2.2, turn)
    v = r @ Vector((0, .8, 0))
    fk.glow(x+v.x, y+v.y, F+2.2, 'ffc98a', 6, 1.6)


def charger(x, y, n):
    """A charging post at the back wall and the bay before it, 3 x 4.6 m."""
    box(x, y, F+.85, .5, .36, 1.7, ivory, bevel=.05)
    box(x, y, F+1.8, .56, .42, .2, blue, bevel=.04)
    box(x, y+.19, F+1.35, .3, .02, .3, screen)
    with fine():
        fk.sk.tube([(x+.28, y, F+1.2), (x+.5, y+.2, F+.6), (x+.34, y+.3, F+.25), (x+.27, y+.1, F+.8)], .035, dark, 6)
        lane_line([(x-1.45, y+.4), (x-1.45, y+4.6), (x+1.45, y+4.6), (x+1.45, y+.4)], F, .12, white)
        letters_flat('C%d' % n, x+.8, y+4, F, .9, white)
    solid(x, y, F+.9, .56, .42, 1.8)
    fk.glow(x, y+.8, F+1.5, '9fe6f2', 3.5, .7)


def pallets(x, y, n, turn=0):
    """Empty pallets, one on the other."""
    for i in range(n):
        t = turn+(i*7 % 5)*1.6
        for k in (-.5, 0, .5):
            r = fk._turned(t) @ Vector((k, 0, 0))
            box(x+r.x, y+r.y, F+.15*i+.045, .12, 1.18, .09, wood, t)
        box(x, y, F+.15*i+.115, 1.2, 1.2, .045, wood, t)
    solid(x, y, F+.075*n, 1.2, 1.2, .15*n, turn)


@piece("What stands in Outer Quay's hall: lot racks, benches, chargers, floor marks, lamps; its origin is the hall's")
def quay_fit():
    # racks for the lots, five bays along each outer wall
    lot_rack(34.7, -16.6, 5, 270, 'A')
    lot_rack(-34.7, -16.6, 5, 90, 'B')
    # the workshop between the cart's two lanes, on the side of IN
    tool_bench(21.5, -9.6, 180, seed=1)
    tool_bench(21.5, -8.7, 0, seed=4)
    drums = ((24.6, -9.6, ochre), (24.7, -8.9, blue), (24.1, -9.25, steel))
    for x, y, c in drums:
        lathe(x, y, [(.0, F), (.3, F), (.3, F+.9), (.0, F+.9)], c, 14, False)
    solid(24.5, -9.2, F+.45, 1.1, 1.3, .9)
    charger(19.7, -17.2, 1)
    charger(23.6, -17.2, 2)
    # cover, 1.0 to 1.3 m, 6 to 9 m from the next: cases for the workshop, not lots
    case(18.3, -6.6, F, 1.6, 1.1, 1.15, ivory)
    case(24.6, -5.6, F, 1.3, 1.3, 1.2, blue, 12)
    pallets(31.2, -1.0, 8, 4)
    case(-24.5, -11.4, F, 1.3, 2.2, 1.15, blue)
    case(-24.5, -6.2, F, 1.4, 1.4, 1.25, ivory, 8)
    pallets(-31.2, -1.0, 7, 9)
    # the hoist's power, its spare rollers, a bench for them
    genset(-15.4, -11.4, F, 0, 3.6)
    case(-18.7, -8.8, F, 1.1, 1.6, 1.1, steel, 0)
    # behind the ready beds: banding; behind the cage: the check scale
    tool_bench(-15, 16.9, 180, 3.2, seed=2)
    pallets(-12.8, 12.6, 8)
    with fine():
        for i in range(3):
            fk.sk.tube([(-17.9, 12.4+i*.8, F+.35), (-17.4, 12.4+i*.8, F+.35)], .35, (steel, ochre, steel)[i], 14)
    solid(-17.65, 13.2, F+.35, .6, 2.4, .7)
    box(14.6, 14.2, F+.05, 2.6, 2.6, .1, ochre, bevel=.02)
    box(14.6, 14.2, F+.105, 2.3, 2.3, .02, grate)
    box(14.6, 15.8, F+.8, .16, .16, 1.6, steel)
    box(14.6, 15.72, F+1.55, .7, .12, .46, dark, bevel=.03)
    box(14.6, 15.65, F+1.55, .58, .02, .34, screen)
    solid(14.6, 14.2, F+.05, 2.6, 2.6, .1)
    solid(14.6, 15.8, F+.9, .7, .16, 1.8)
    case(17.8, 16.8, F, 1.0, 1.0, 1.0, blue)
    # at the back wall of the nave: lockers and the board with the three positions
    lockers(-6.2, -17.35, F, 0, 5)
    lockers(6.2, -17.35, F, 0, 5, ivory)
    box(0, -17.5, F+3.3, 6.4, .14, 1.5, blue, bevel=.03)
    for i in range(3):
        x = -2+2*i
        box(x, -17.41, F+3.2, 1.5, .04, .9, dark)
        with fine():
            letters(str(3-i), x, -17.38, F+3.2, .7, 0, white)
    # floor: arrows along the cart's way, the walkway to the stairs, the stop lines before the beds
    with fine():
        for x, y, t in ((28, -11, 0), (21, -3, 270), (15, -9, 180), (6, -15, 270), (-8, -15, 270), (-21, -9, 0), (-24.5, -3, 270), (-28, -11, 180)):
            r = fk._turned(t)
            for q in (((-.16, -1.1), (.16, -1.1), (.16, .3), (-.16, .3)), ((-.55, .3), (.55, .3), (0, 1.2))):
                face([(*(Vector((x, y))+(r @ Vector((*v, 0))).xy), F+.016) for v in q], white, (0, 0, 1))
        for s in sides:
            for y in (-1.6, .4, 2.4, 4.4, 6.4, 8.4, 10.4, 12.4):
                box(s*19.5, y, F+.008, 1.3, .5, .016, white)
            for a in range(9):
                box(s*(28-3.6+.9*a), -17.2, F+.008, .45, 1.0, .016, ochre, 30)
        lane_line([(8.95, -13.2), (-8.95, -13.2)], F, .25)
    # beacons at everything that moves
    for x, y, z in ((9.4, -12.3, F), (-9.4, -12.3, F), (9.4, 16.3, F), (-9.4, 16.3, F), (24.6, -17.4, F), (31.6, -17.4, F), (-24.6, -17.4, F), (-31.6, -17.4, F)):
        beacon(x, y, z, 2.5)
    for s in sides:
        beacon(s*8.7, 17.3, T, 1.4)
    # what lights it: warm over the hoist and the benches, paler in the wings
    for y in (-9, 2, 13):
        for s in sides:
            box(s*7.6, y, T+4.1, .7, .5, .3, dark, 0, 0, s*28)
            box(s*7.45, y, T+3.93, .56, .4, .06, warm, 0, 0, s*28)
        fk.glow(0, y, T+2.6, 'ffd7a0', 15, 2.2)
    for s in sides:
        for y in (-13, -5):
            fk.glow(s*27, y, 6.4, 'ffe3bd', 13, 1.7)
        fk.glow(s*28, 6, 4.2, 'ffe0b4', 8, 1.3)
        fk.glow(s*15, 8, 4.4, 'ffd7a0', 9, 1.3)
        fk.glow(s*19, 8, T+3, 'ffe3bd', 12, 1.2)
        fk.glow(s*28, -16.6, 4.6, 'ffab3d', 5, .8)


@piece("Apron of Outer Quay between the haul road and the hall, and on both sides of it: truck bays, kerbs, fence, masts; its origin is the hall's")
def quay_apron():
    X, Y = 50., 20.
    road_at = lambda x: math.sqrt(247.1**2-x*x)-268

    def lay(x0, x1, ys, color, up):
        for a, b in zip(ys, ys[1:]):
            lo = [a(x) if callable(a) else a for x in (x0, x1)]
            hi = [b(x) if callable(b) else b for x in (x0, x1)]
            pts = [(x0, lo[0]), (x1, lo[1]), (x1, hi[1]), (x0, hi[0])]
            face([(x, y, ground_at(x, y)+up) for x, y in pts], color, (0, 0, 1))
    xs = [-50, -46.5, -43, -39.5, -35.8]
    xs += [-35.8+71.6*i/18 for i in range(1, 18)]+[-x for x in xs[::-1]]
    for x0, x1 in zip(xs, xs[1:]):
        side = min(abs(x0), abs(x1)) > 35
        lay(x0, x1, [road_at, -18.3]+([-13, -8, -3, 2, 7, 12, 16, Y] if side else []), tar, .07)
    g = lambda x, y: ground_at(x, y)
    for s in sides:
        # kerb and fence, open to the shore at the front corner
        for i in range(9):
            y = -21.5+4.6*(i+.5)
            box(s*(X+.1), y, g(X, y)+.06, .3, 4.62, .34, stone)
            mesh_wall((s*(X+.1), y-2.3), (s*(X+.1), y+2.3), g(X, y)-.1, 2.6, blue)
        for i in range(2):
            x = X-5*(i+.5)
            box(s*x, Y+.1, g(x, Y)+.06, 5.02, .3, .34, stone)
            mesh_wall((s*(x-2.5), Y+.1), (s*(x+2.5), Y+.1), g(x, Y)-.1, 2.6, blue)
        # two bays where a truck waits, nose to the sea
        for k, x in enumerate((40.6, 45.4)):
            with fine():
                for a in sides:
                    for y in (-14.5, -11.5, -8.5, -5.5):
                        box(s*x+a*2.2, y, g(x, y)+.075, .16, 3.02, .02, ochre)
                box(s*x, -4, g(x, -4)+.075, 4.56, .16, .02, ochre)
                letters_flat('T%d' % (k+1+(2 if s < 0 else 0)), s*x, -17.4, g(x, -17.4)+.08, 1.5, ochre)
            block(s*x, -3.2, g(x, -3)-.3, g(x, -3)+.28, 2.6, .3, ochre)      # what its wheels stop at
        # masts at the corners, low walls for cover
        for y in (-18.6, 17.4):
            x = s*48.4
            z = g(x, y)
            block(x, y, z-.6, z+.9, .9, .9, stone, bevel=.06)
            box(x, y, z+5.6, .22, .22, 9.6, steel)
            solid(x, y, z+5.6, .22, .22, 9.6)
            box(x-s*.5, y, z+10.3, 1.7, .16, .16, steel)
            for k in (-.1, .75):
                box(x-s*(.3+k), y, z+10.12, .6, .5, .2, dark, 0, 0, s*18)
                box(x-s*(.32+k), y, z+10.0, .5, .4, .05, warm, 0, 0, s*18)
            fk.glow(x-s*2.5, y, z+8.6, 'ffe3bd', 22, 2.4)
        for x, y, t in ((14, -20.1, 90), (38.2, 5.2, 0), (43, 14.5, 90)):
            z = g(x, y)
            block(s*x, y, z-.3, z+1.05, .7, 2.6, stone, t, .08)
            box(s*x, y, z+.8, .73, 2.62, .16, ochre, t)
        for y in (-16.8,):
            fk.glow(s*28, -20.5, 4.6, 'ffd7a0', 9, 1.4)
            fk.glow(s*38.4, 14.6, 3, 'ffd7a0', 6, 1.2)
    # where the haul road ends, beyond the city's street
    a = math.radians(ROAD_END)
    for r in (238.3, 242, 245.7):
        x, y = r*math.sin(a), r*math.cos(a)-268
        z = g(x, y)
        block(x, y, z-.3, z+.95, 2.6, .7, stone, math.degrees(a)+90, bevel=.08)
        box(x, y, z+.72, 2.62, .72, .18, ochre, math.degrees(a)+90)
    solid(0, 0, -.9, 1, 1, 1)


def main(prefix='quay_', text=lambda t: t):
    """Make the pieces named on the command line, or all; prefix: what their names begin with here."""
    want = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    for name in PIECES:
        key = name.replace('quay_', prefix)
        if not want or key in want:
            make, what = PIECES[name]
            make()
            fk.export(key, text(what))
    fk.done()


if __name__ == '__main__':
    main()
