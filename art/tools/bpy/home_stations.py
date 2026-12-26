"""The freight piers of the home stations (docs/INTERPLANETARY.md "What is drawn"): struct.home.<piece>.

Blender 4.5 -b --python art/tools/bpy/home_stations.py -- [piece ...]      (all, or those named)

A pier's origin is on its floor, in its middle: at (X, 0, -87) of the station's frame, X +124 or -140.
In Blender +Y is the station's +Z: the shuttle's end is at +43, the freighter's at -43. `out(u)` is u metres
to the side that looks away from the station; Blender's X is the game's mirrored.
"""
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import frontier_compact as fc
import frontier_kit as fk
from frontier_kit import (Vector, bar, bay, block, box, door, face, fine, lathe, letters, paint, pipe, point,
                          prism, rail, sides, slab, solid, stairs, tier, wall, window)
from frontier_compact import (amber, blue, clear, dark, grate, indoor, ivory, lining, ochre, off, orange, screen,
                              shut, steel, warm, white, white_pipe)

fk.kit('home')
fk.SOURCE = 'home_stations.py'
PIECES = {}
globe = paint('Lamp globe', 'fff0d2', .3, light=5)
beacon = paint('Berth beacon', 'eef6ff', .3, light=9)
brass = paint('Harbour brass', 'c79a45', .35, .8)
hold = paint('Hold red', 'b03a2e', .5, .1)
hullplate = paint('Orbital hull', 'cfc6b2', tex='plate', span=6)
under = paint('Under hull', '59636b', tex='plate', span=8)
roofing = paint('Station roof', '8d959a', tex='plate', span=6)
lane = paint('Lane plate', '7a7f80', tex='tread')

W, D = 64., 83.             # the store's walls outside; the mouths' frames reach on to 86, where the ships begin
T = .8                      # its walls
LANE, CLEAR = 16., 10.      # the way of a cradle: this wide and this high from one end to the other
H = 13.8                    # under the roof, over the beams; the deck's air ends at 14
COLS = (38.5, 27.5, 16.5, 5.5, -5.5, -16.5, -27.5, -38.5)
HEAVY = (-38.5, -5.5)       # no column on the inner side between these: a heavy piece slides in there
BANKS = ((29., 'ARMOR'), (1., 'AMMO'), (-27., 'WEAPON'))    # their middles; two rows of four, 5 to each side
SLOTS = (14., 18., 22., 26.)
O = -1                      # Blender's X of the side away from the station: -1 for a pier at +X


def piece(text):
    def put(f):
        PIECES[f.__name__.rstrip('_')] = (f, text)
        return f
    return put


def out(u):
    return O*u


def aside(u=1):
    """The turn of what looks out, or for u < 0 towards the station."""
    return 90 if O*u > 0 else 270


# ---- parts ------------------------------------------------------------------------------------------

def rounded(x0, x1, z0, z1, r, n=5):
    """An outline (x, z) with its upper corners round, from the lower left up and over."""
    pts = [(x0, z0)]
    for cx, a0 in ((x0+r, 180), (x1-r, 90)):
        pts += [(cx+r*math.cos(math.radians(a0-90*i/n)), z1-r+r*math.sin(math.radians(a0-90*i/n))) for i in range(n+1)]
    return pts+[(x1, z0)]


def portal(y, deep, inner, outer, color, z0=0., hard=False):
    """A ring from floor to floor round a clear opening: inner and outer are (half width, height, radius)."""
    a, b = (rounded(-w, w, z0, h, r) for w, h, r in (inner, outer))
    n = len(a)
    pts = [(x, y+k*deep/2, z) for k in sides for ring in (a, b) for x, z in ring]
    faces = []
    for i in range(n-1):
        faces += [(i, i+1, n+i+1, n+i), (2*n+i, 2*n+i+1, 3*n+i+1, 3*n+i),       # the two flat sides
                  (i, i+1, 2*n+i+1, 2*n+i), (n+i, n+i+1, 3*n+i+1, 3*n+i)]        # round the hole and round the back
    for i in (0, n-1):
        faces.append((i, n+i, 3*n+i, 2*n+i))
    fk.shape(pts, faces, color)
    if hard:
        for k in sides:
            solid(k*(inner[0]+outer[0])/2, y, (z0+outer[1])/2, outer[0]-inner[0], deep, outer[1]-z0)
        solid(0, y, (inner[1]+outer[1])/2, 2*inner[0], deep, outer[1]-inner[1])


def globes(x, y, z, turn, s=1.):
    """The Compact's paired lamps, indoors: two white globes on brass arms."""
    px, py = off(x, y, turn, 0, .06)
    box(px, py, z, .3*s, .12, .5*s, brass, turn, bevel=.03)
    for k in sides:
        a, b = off(x, y, turn, 0, .3*s), off(x, y, turn, k*.34*s, .42*s)
        with fine():
            bar((x, y, z), (*a, z), .035*s, brass, 6)
            bar((*a, z), (*b, z-.02), .03*s, brass, 6)
        r = .2*s
        lathe(*b, [(r*math.sin(math.pi*i/8), z+.2*s-r*math.cos(math.pi*i/8)) for i in range(9)], globe, 12)
        with fine():
            lathe(*b, [(.09*s, z-.06*s), (.12*s, z+.03*s)], brass, 10)


def beam(a, b, deep, wide, color=steel, turn=None):
    """A girder of two flanges and a web between two points on one line."""
    a, b = Vector(a), Vector(b)
    m, v = (a+b)/2, b-a
    t, tilt = math.degrees(math.atan2(v.x, v.y)), math.degrees(math.atan2(v.z, math.hypot(v.x, v.y)))
    box(*m, wide*.3, v.length, deep*.9, color, t, tilt)
    for k in sides:
        box(m.x, m.y, m.z+k*(deep/2-.05), wide, v.length, .1, color, t, tilt)


def truss(a, b, deep, wide, bays, color=steel, r=.12):
    """A lattice girder between two points of one height: four chords and their braces."""
    a, b = Vector(a), Vector(b)
    v = b-a
    n = Vector((v.y, -v.x, 0)).normalized()*wide/2
    up = Vector((0, 0, deep/2))
    for i in sides:
        for j in sides:
            bar(a+n*i+up*j, b+n*i+up*j, r, color, 6)
    with fine():
        for k in range(bays):
            p, q = a+v*k/bays, a+v*(k+1)/bays
            f = 1 if k % 2 else -1
            for i in sides:
                bar(p+n*i-up*f, q+n*i+up*f, r*.65, color, 5)
            for j in sides:
                bar(p-n*f+up*j, q+n*f+up*j, r*.65, color, 5)
            for i in sides:
                bar(q+n*i-up, q+n*i+up, r*.65, color, 5)


def stripes(x0, x1, y0, y1, z=.012, step=1.2, a=ochre, b=dark):
    """A band of hazard paint, its slanted bars along the longer way."""
    long = x1-x0 > y1-y0
    lo, hi, w = (x0, x1, y1-y0) if long else (y0, y1, x1-x0)
    n = max(1, round((hi-lo)/step))
    s = (hi-lo)/n
    for i in range(n):
        for k, c in enumerate((a, b)):
            p, q = lo+s*(i+k/2), lo+s*(i+(k+1)/2)
            e, f = min(hi, p+w*.6), min(hi, q+w*.6)
            quad = [(p, 0), (q, 0), (f, w), (e, w)]
            face([(t, y0+v, z) if long else (x0+v, t, z) for t, v in quad], c, (0, 0, 1))


def lamp_row(xs, ys, z, turn=0, w=3.2):
    for x in xs:
        for y in ys:
            box(x, y, z-.09, w, .62, .16, steel, turn)
            box(x, y, z-.19, w-.2, .42, .05, warm, turn)


# ---- the store ----------------------------------------------------------------------------------------

def store(name, door_y=8.):
    """The hall itself: floor, walls, the arches over the lane, roof, and what holds it up."""
    x, y = W/2, D/2
    # The floor is the deck's (terrain/deck.go): drawn at 0, its solid is out of the way under it.
    for s in sides:
        box(s*(LANE/2+(x-LANE/2)/2), 0, -.35, x-LANE/2, D, .7, indoor)
    box(0, 0, -.35, LANE, D, .7, lane)
    solid(0, 0, -2.3, W, D, 1.6)
    prism([(-x, -y), (x, -y), (x, y), (-x, y)], -.95, -.7, blue)
    tier(0, 0, -4.2, -.95, W-9, D-9, W, D, under, hard=False)
    solid(0, 0, -3.7, W-5, D-5, 1.2)
    # Walls: windows high over the racks outside, one bay in two towards the station.
    glaze = [window(q, 7.4, 4., 6.2, pane=clear, bars=3) for q in (33, 22, 11, 0, -11, -22, -33)]
    inner = [window(q, 7.4, 3.2, 7., pane=clear, bars=3) for q in (33, 22, -11, -22, -33)]
    # as one looks at a wall from outside `at` runs to the right: with +Y on the east wall, against it on the west
    e, w = (inner, glaze) if O < 0 else (glaze, inner)
    way = door(door_y, 3., 3.2)
    if O < 0:
        e = e+[way]
    else:
        w = [dict(o, at=-o['at']) for o in w+[way]]
    gates = [bay(0, LANE, CLEAR)]
    fk.room(0, 0, W, D, 0, H, hullplate, lining, north=gates, south=gates, east=e, west=w, t=T, frame=steel)
    for k in sides:
        # a kick band inside, a cobalt one outside
        box(k*(x-T-.05), 0, .55, .12, D-2*T, 1.1, steel) if k*O > 0 else None
        for r in ((-x+1, -LANE/2-1.6), (LANE/2+1.6, x-1)):
            box(sum(r)/2, k*(y-T-.05), .55, r[1]-r[0], .12, 1.1, steel)
            box(sum(r)/2, k*(y+.03), 11.6, r[1]-r[0], .1, 1.3, blue)
        box(k*(x+.03), 0, 11.6, .1, D-2, 1.3, blue)
    # Columns and arches. Over the lane everything stays above CLEAR.
    cx = LANE/2+1.25
    for j, q in enumerate(COLS):
        for u in (1, -1):
            if u < 0 and HEAVY[0] < q < HEAVY[1]:
                continue
            block(out(u*cx), q, 0, 10.9, .9, .9, blue, bevel=.1)
            block(out(u*cx), q, 0, .5, 1.25, 1.25, steel, bevel=.06)
            with fine():
                box(out(u*cx), q, 1.9, .96, .96, .5, ochre)
                box(out(u*cx), q, 9.6, 1.1, 1.1, .16, steel)
        fk.shape([(a, q+k*.35, z) for k in sides for a, z in
                  ((-cx, 10.9), (-cx+1.5, 10.9), (-cx+3.4, 11.7), (cx-3.4, 11.7), (cx-1.5, 10.9), (cx, 10.9), (cx, 12.6), (-cx, 12.6))],
                 [tuple(range(8)), tuple(range(8, 16))]+[(i, (i+1) % 8, (i+1) % 8+8, i+8) for i in range(8)], blue, .06)
        for s in sides:
            beam((s*cx, q, 12.1), (s*(x-T), q, 12.1), 1., .5)
            # the haunch at the wall
            bx = s*(x-T)
            fk.shape([(bx-s*a, q+k*.2, z) for k in sides for a, z in ((0, 8.8), (.5, 8.8), (3., 11.6), (0, 11.6))],
                     [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], blue)
            block(bx-s*.2, q, 0, 8.8, .4, .7, blue, hard=False)
    # The heavy bay's girder carries what the two missing columns would.
    ends = (out(-cx), HEAVY[0]+.45, 11.75), (out(-cx), HEAVY[1]-.45, 11.75)
    truss(*ends, 1.7, .7, 11, ochre, .11)
    for s in sides:
        beam((s*cx, -y+T, 13.1), (s*cx, y-T, 13.1), .9, .5)
        for u in (15.5, 21.5, 27.):
            with fine():
                box(s*u, 0, 13.2, .18, D-2*T, .3, steel)
    # Roof: its lining is dark, its top the hull's. The solid ends over the deck's air.
    slab(-x, -y, x, y, H+.6, roofing, .6, under, blue)
    solid(0, 0, H+.65, W, D, .5)
    for k in sides:
        for a, b, w0, d0 in ((k*(x-.6), 0, 1.6, D+.8), (0, k*(y-.6), W+.8, 1.6)):
            box(a, b, H+1.1, w0, d0, 1.1, hullplate, bevel=.25)
            solid(a, b, H+1.1, w0, d0, 1.1)
    # Ribs outside, as buttresses on a quay wall.
    for s in sides:
        for q in COLS:
            fk.shape([(s*(x+a), q+k*b, z) for k in sides for a, b, z in
                      ((0, .75, -3.2), (.5, .75, -3.2), (1.7, .7, 0), (1.2, .6, 9), (.5, .55, 13.4), (0, .55, 13.4))],
                     [tuple(range(6)), tuple(range(6, 12))]+[(i, (i+1) % 6, (i+1) % 6+6, i+6) for i in range(6)], hullplate, .06)
            solid(s*(x+.7), q, 5., 1.6, 1.4, 16.4)
        for q in (-30, -14, 14, 30):
            with fine():
                pipe([(s*(x+.35), q-4, .6), (s*(x+.35), q+4, .6)], .16, white_pipe, 8)
    for f in sides:
        for s in sides:
            for u in (15.5, 23.5, 31.2):
                box(s*u, f*(y+.45), 5.1, 1.1, .9, 16.6, hullplate, bevel=.18)
                solid(s*u, f*(y+.45), 5.1, 1.1, .9, 16.6)


def mouth(f, title):
    """What stands round one end's opening, outside and in. f: +1 the shuttle's, -1 the freighter's."""
    y = f*D/2
    portal(y+f*.55, 1.1, (LANE/2, CLEAR, .001), (LANE/2+2.6, CLEAR+2.3, 2.2), blue)
    portal(y+f*1.12, .06, (LANE/2+.45, CLEAR+.45, .4), (LANE/2+.75, CLEAR+.75, .6), amber)
    portal(y-f*(T+.3), .5, (LANE/2, CLEAR, .001), (LANE/2+1.6, CLEAR+1.5, 1.5), blue)
    for k in sides:
        solid(k*(LANE/2+1.3), y+f*.55, 5.6, 2.6, 1.1, 12.)
        solid(k*(LANE/2+.8), y-f*(T+.3), 5.6, 1.6, .5, 11.2)
    solid(0, y+f*.55, CLEAR+1.1, LANE, 1.1, 2.2)
    turn = 0 if f > 0 else 180
    box(0, y+f*1.16, 13., 15., .2, 1.2, steel, turn, bevel=.05)
    letters(title, 0, y+f*1.27, 12.62, .95, turn, white)
    letters(title, 0, y-f*(T+.62), 12.1, .7, turn+180, white)
    # the seal's rubber and the sill in the floor
    portal(y+f*1.3, .3, (LANE/2+.02, CLEAR+.02, .1), (LANE/2+.4, CLEAR+.4, .4), dark)
    box(0, y+f*.7, -.4, LANE+5, 1.5, .8, steel)
    a, b = sorted((y-f*(T+1.5), y-f*(T+.6)))
    stripes(-LANE/2, LANE/2, a, b)


def shuttle_arms():
    """The two booms beside the shuttle, with their white beacons. The envelope, 18 m to each side, stays free."""
    for s in sides:
        x0 = s*25.5
        for z, d in ((-1.6, 1.8),):
            box(x0, 43+14, z, 5., 28, d, under, bevel=.3)
            solid(x0, 43+14, z, 5., 28, d)
        box(x0, 57, -.62, 5.2, 28.2, .2, blue)
        box(x0, 57, -.47, 4.4, 27.4, .1, grate)
        truss((x0, 43, -4.4), (x0, 69, -3.2), 1.6, 2.6, 8, steel, .14)
        rail([(x0-2.4, 44), (x0-2.4, 70.8), (x0+2.4, 70.8), (x0+2.4, 44)], -.42, ochre, every=2.4)
        for i in range(7):
            with fine():
                box(x0-s*2.62, 46+i*4, -.62, .1, 1.6, .22, amber)
        bx, by = x0, 69.2
        lathe(bx, by, [(1.1, -.5), (1.1, .3), (.85, .5), (.85, 1.)], steel, 12, False)
        lathe(bx, by, [(.7, 1.), (.8, 1.7), (.7, 2.5)], beacon, 14)
        lathe(bx, by, [(.95, 2.5), (.8, 2.8), (.2, 3.2), (.05, 4.2)], blue, 12, False)
        solid(bx, by, 1.4, 1.9, 1.9, 3.8)
        # rubber fenders towards the shuttle's stern
        for i in range(3):
            box(x0-s*2.75, 46.5+i*3.4, -1.7, .5, 1.1, 1.5, dark, bevel=.12)


def strut(x, y, dx, dy, z=4.):
    """The lattice that ties the pier to the station's hull."""
    a, b = Vector((x, y, z)), Vector((x+dx, y+dy, z))
    truss(a, b, 5., 4.4, 8, steel, .3)
    v = b-a
    turn = math.degrees(math.atan2(v.x, v.y))
    m = (a+b)/2
    for k in sides:
        px, py = off(0, 0, turn, k*.9, 0)
        pipe([tuple(a+Vector((px, py, -.6))), tuple(b+Vector((px, py, -.6)))], .55, white_pipe, 12)
    solid(*m, 5., v.length, 5.6, turn)
    for p in (a, b):
        box(*p, 6.4, 1.2, 7., hullplate, turn, bevel=.3)


def freighter_clamps():
    """Where Sounding is held: two arms 24 m off the hatch. They end where its side begins."""
    for s in sides:
        box(s*24, -46.4, 2.4, 4.2, 7., 3.2, steel, bevel=.25)
        solid(s*24, -46.4, 2.4, 4.2, 7., 3.2)
        box(s*24, -49.5, 2.4, 5.4, .9, 4.6, ochre, bevel=.15)
        box(s*24, -49.97, 2.4, 4.8, .1, 4., dark)
        for z in (1.2, 3.6):
            pipe([(s*24-1.2, -43.2, z), (s*24-1.2, -49, z)], .2, white_pipe, 8)


def _pier():
    store('Tidemark')
    mouth(1, 'OUTER QUAY')
    mouth(-1, 'SOUNDING')
    shuttle_arms()
    freighter_clamps()


@piece('Export pier of Tidemark Station, 64 x 86 m: the origin store with a lane 16 m wide and 10 m high from the lift shuttle to the freighter')
def tidemark_pier():
    global O
    O = -1
    _pier()
    strut(out(-31), 37, out(-14.5), 32)
    marks()


def marks():
    """Paint on the floor: the lane's edges, the banks, the hold, the heavy bay."""
    for s in sides:
        box(s*(LANE/2-.12), 0, .008, .16, D-2*T, .012, ochre)
    for zc, name in BANKS:
        for j in sides:
            for i, u in enumerate(SLOTS):
                frame_mark(out(u), zc+j*5, 2.8, 5.7, white)
        letters_floor(name, out(20), zc, 1.5, white)
    frame_mark(out(-20), 28, 20, 24, hold, .3)
    frame_mark(out(-20), -22, 13, 25, ochre, .3)
    letters_floor('HEAVY', out(-20), -7.4, 1.5, ochre)
    for q in (-29, -15):
        box(out(-10.4), q, .006, 20.8, .3, .012, steel)


def frame_mark(x, y, w, d, color, t=.12, z=.012):
    for a, b, p, q in ((0, d/2, w, t), (0, -d/2, w, t), (w/2, 0, t, d), (-w/2, 0, t, d)):
        face([(x+a+i*p/2, y+b+j*q/2, z) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))], color, (0, 0, 1))


def letters_floor(text, x, y, size, color, z=.014, turn=None):
    """Painted on the floor, upright for whoever stands in the lane."""
    turn = aside(1 if x*O > 0 else -1) if turn is None else turn
    curve = fk.bpy.data.curves.new(text, 'FONT')
    if 'stencil' not in fk.bpy.data.fonts:
        fk.bpy.data.fonts.load(str(fk.sk.art.parent/'client/godot/fonts/Staatliches-Regular.ttf')).name = 'stencil'
    curve.body, curve.size, curve.font, curve.resolution_u = text, size, fk.bpy.data.fonts['stencil'], 0
    curve.align_x, curve.align_y = 'CENTER', 'CENTER'
    mesh = fk.bpy.data.objects.new(text, curve).to_mesh()
    pts = [(*off(x, y, turn, p.co.x, p.co.y), z) for p in mesh.vertices]
    with fine():
        for f in mesh.polygons:
            try:
                face([pts[i] for i in f.vertices], color, (0, 0, 1))
            except ValueError:
                pass


# ---- what moves -----------------------------------------------------------------------------------------

@piece('Pier gate: one of the two leaves of a mouth. It slides 8.1 m aside')
def gate():
    """Its origin is on the sill in the middle of the mouth, its leaf reaches from there to +X of the game."""
    s = -1                                              # Blender's X
    w = LANE/2+.1
    box(s*w/2, 0, CLEAR/2, w, .36, CLEAR, shut, bevel=.04, hard=True)
    for z in (.5, 3.4, 6.6, 9.5):
        box(s*w/2, 0, z, w, .52, .5, steel, bevel=.05)
    for i in range(3):
        box(s*(.35+i*(w-.7)/2), 0, CLEAR/2, .4, .52, CLEAR, steel, bevel=.05)
    for k in sides:
        box(s*w/2, k*.2, 5., w-.6, .05, 1.1, blue)
        with fine():
            for i in range(5):
                box(s*(1+i*1.55), k*.24, 1.95, .5, .04, 1.3, ochre, roll=35)
            box(s*.62, k*.3, 5., .3, .16, 1.2, amber)


@piece('Crew door of a pier, shut: 3 x 3.2 m in a cobalt frame')
def crewdoor():
    """Its origin is on the floor in the middle of the wall; it looks at the station's side, its front."""
    box(0, 0, 1.6, 3., .3, 3.2, shut, hard=True)
    for k in sides:
        box(k*.75, 0, 1.75, 1.34, .38, 2.9, blue, bevel=.03)
        box(k*.75, 0, 2.3, .7, .42, .7, clear)
        for y in sides:
            box(k*1.68, y*.45, 1.7, .36, .12, 3.4, ochre)
    for y in sides:
        box(0, y*.45, 3.45, 3.9, .16, .5, blue, bevel=.04)
        box(0, y*.54, 3.45, 1.2, .06, .16, amber)


# ---- run --------------------------------------------------------------------------------------------------

def main():
    want = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    for key in want or PIECES:
        f, text = PIECES[key]
        f()
        fk.export(key, text)
    fk.done()


if __name__ == '__main__':
    main()
